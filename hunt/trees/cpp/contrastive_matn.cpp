// Native C++20 Multi-Threaded Contrastive Sparse Neural Encoder (128-dim, InfoNCE Loss, Adagrad SGD)
// for Arabic Hadith Matn + CAMeL Roots + Lemmas + Hadith-BLOSUM Synonyms + Bigrams.
//
// Model:
//   Each witness document x is a weighted sparse bag of feature IDs {(f_k, w_k)}.
//   Embedding: h(x) = sum_k w_k * E[f_k]  (128-dim),  z(x) = h(x) / ||h(x)||_2
//   Loss on positive pair (a, p) with hard negatives {n_1, ..., n_K}:
//     L = -log( exp(z(a)·z(p) / tau) / (exp(z(a)·z(p) / tau) + sum_j exp(z(a)·z(n_j) / tau)) )
//   Updated with exact analytical gradients via Hogwild-safe lock-free Adagrad on <= 4 threads!
//
// Compile: clang++ -O3 -std=c++20 -march=native -pthread contrastive_matn.cpp -o contrastive_matn
// Usage:   ./contrastive_matn <docs.bin> <pairs.bin> <emb_out.bin> <n_epochs> <lr> <tau> <n_threads<=4>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <random>
#include <string>
#include <thread>
#include <vector>

static constexpr int DIM = 128;

struct SparseDoc {
    uint32_t offset;
    uint32_t len;
};

struct TrainExample {
    int32_t anchor;
    int32_t pos;
    int32_t negs[6];  // up to 6 hard + in-batch negatives (-1 if unused)
};

int main(int argc, char** argv) {
    if (argc < 8) {
        std::cerr << "Usage: " << argv[0]
                  << " <docs.bin> <pairs.bin> <emb_out.bin> <n_epochs> <lr> <tau> <n_threads>\n";
        return 1;
    }
    std::string docs_path = argv[1];
    std::string pairs_path = argv[2];
    std::string out_path = argv[3];
    int n_epochs = std::atoi(argv[4]);
    float lr = std::atof(argv[5]);
    float tau = std::atof(argv[6]);
    int n_threads = std::clamp(std::atoi(argv[7]), 1, 4);

    // Load docs binary:
    //   uint32 n_docs, uint32 vocab_size, uint64 total_nnz
    //   SparseDoc[n_docs] (offset, len)
    //   uint32 feat_ids[total_nnz], float feat_wts[total_nnz]
    std::ifstream fd(docs_path, std::ios::binary);
    if (!fd) { std::cerr << "Cannot open " << docs_path << "\n"; return 1; }
    uint32_t n_docs = 0, vocab_size = 0;
    uint64_t total_nnz = 0;
    fd.read(reinterpret_cast<char*>(&n_docs), 4);
    fd.read(reinterpret_cast<char*>(&vocab_size), 4);
    fd.read(reinterpret_cast<char*>(&total_nnz), 8);
    std::vector<SparseDoc> docs(n_docs);
    fd.read(reinterpret_cast<char*>(docs.data()), n_docs * sizeof(SparseDoc));
    std::vector<uint32_t> feat_ids(total_nnz);
    std::vector<float> feat_wts(total_nnz);
    fd.read(reinterpret_cast<char*>(feat_ids.data()), total_nnz * sizeof(uint32_t));
    fd.read(reinterpret_cast<char*>(feat_wts.data()), total_nnz * sizeof(float));

    // Load training triplets/InfoNCE examples:
    //   uint32 n_examples
    //   TrainExample[n_examples]
    std::ifstream fp(pairs_path, std::ios::binary);
    if (!fp) { std::cerr << "Cannot open " << pairs_path << "\n"; return 1; }
    uint32_t n_ex = 0;
    fp.read(reinterpret_cast<char*>(&n_ex), 4);
    std::vector<TrainExample> examples(n_ex);
    fp.read(reinterpret_cast<char*>(examples.data()), n_ex * sizeof(TrainExample));

    std::cout << "Loaded " << n_docs << " docs (vocab=" << vocab_size << ", nnz=" << total_nnz
              << ") and " << n_ex << " contrastive examples. Training " << n_epochs
              << " epochs (DIM=" << DIM << ", lr=" << lr << ", tau=" << tau
              << ", threads=" << n_threads << ")...\n";

    // Initialize embedding table E[vocab_size * DIM] ~ N(0, 1/sqrt(DIM)) and Adagrad accumulator G[vocab_size]
    // Using scalar per-feature Adagrad accumulator (saves 128x memory & faster cache locality!)
    std::vector<float> E(static_cast<size_t>(vocab_size) * DIM);
    std::vector<float> G(vocab_size, 0.1f);
    std::mt19937 rng_init(42);
    std::normal_distribution<float> nd(0.0f, 1.0f / std::sqrt(static_cast<float>(DIM)));
    for (size_t i = 0; i < E.size(); ++i) E[i] = nd(rng_init);

    auto encode_doc = [&](int32_t doc_id, float* out_h, float* out_z, float& out_norm) {
        const auto& d = docs[doc_id];
        for (int k = 0; k < DIM; ++k) out_h[k] = 0.0f;
        for (uint32_t idx = d.offset; idx < d.offset + d.len; ++idx) {
            uint32_t fid = feat_ids[idx];
            float w = feat_wts[idx];
            const float* ev = &E[static_cast<size_t>(fid) * DIM];
            for (int k = 0; k < DIM; ++k) out_h[k] += w * ev[k];
        }
        float sq = 1e-12f;
        for (int k = 0; k < DIM; ++k) sq += out_h[k] * out_h[k];
        out_norm = std::sqrt(sq);
        float inv = 1.0f / out_norm;
        for (int k = 0; k < DIM; ++k) out_z[k] = out_h[k] * inv;
    };

    // Backprop gradient dL/dz through L2-normalization:
    //   dL/dh = (1 / ||h||) * (g_z - (g_z · z) * z)
    auto apply_doc_grad = [&](int32_t doc_id, const float* g_z, const float* z, float norm, float cur_lr) {
        float dot_gz = 0.0f;
        for (int k = 0; k < DIM; ++k) dot_gz += g_z[k] * z[k];
        float inv_n = 1.0f / norm;
        float g_h[DIM];
        float g_sq = 0.0f;
        for (int k = 0; k < DIM; ++k) {
            g_h[k] = inv_n * (g_z[k] - dot_gz * z[k]);
            g_sq += g_h[k] * g_h[k];
        }
        const auto& d = docs[doc_id];
        for (uint32_t idx = d.offset; idx < d.offset + d.len; ++idx) {
            uint32_t fid = feat_ids[idx];
            float w = feat_wts[idx];
            G[fid] += (w * w * g_sq) / static_cast<float>(DIM);
            float step = (cur_lr * w) / std::sqrt(G[fid]);
            float* ev = &E[static_cast<size_t>(fid) * DIM];
            for (int k = 0; k < DIM; ++k) {
                ev[k] -= step * g_h[k];
            }
        }
    };

    std::vector<uint32_t> order(n_ex);
    for (uint32_t i = 0; i < n_ex; ++i) order[i] = i;

    for (int ep = 0; ep < n_epochs; ++ep) {
        std::mt19937 rng_shuf(1000 + ep);
        std::shuffle(order.begin(), order.end(), rng_shuf);
        float cur_lr = lr * (1.0f - 0.65f * (static_cast<float>(ep) / std::max(1, n_epochs)));
        std::atomic<uint32_t> cursor{0};
        std::vector<double> t_loss(n_threads, 0.0);
        std::vector<uint64_t> t_cnt(n_threads, 0);
        std::vector<uint64_t> t_acc(n_threads, 0);

        auto worker = [&](int tid) {
            std::mt19937 trng(7777 + ep * 17 + tid * 997);
            float ha[DIM], za[DIM], hp[DIM], zp[DIM];
            float hn[8][DIM], zn[8][DIM];
            float norm_a, norm_p, norm_n[8];
            float g_za[DIM], g_zp[DIM], g_zn[DIM];
            int32_t neg_ids[8];

            while (true) {
                uint32_t start = cursor.fetch_add(256);
                if (start >= n_ex) break;
                uint32_t end = std::min(start + 256, n_ex);

                for (uint32_t pos_o = start; pos_o < end; ++pos_o) {
                    const auto& ex = examples[order[pos_o]];
                    encode_doc(ex.anchor, ha, za, norm_a);
                    encode_doc(ex.pos, hp, zp, norm_p);

                    int n_neg = 0;
                    for (int j = 0; j < 6; ++j) {
                        if (ex.negs[j] >= 0) neg_ids[n_neg++] = ex.negs[j];
                    }
                    // Add 2 random corpus negatives for global uniformity!
                    for (int r = 0; r < 2; ++r) {
                        int32_t rn = static_cast<int32_t>(trng() % n_docs);
                        if (rn != ex.anchor && rn != ex.pos) neg_ids[n_neg++] = rn;
                    }
                    for (int j = 0; j < n_neg; ++j) {
                        encode_doc(neg_ids[j], hn[j], zn[j], norm_n[j]);
                    }

                    // Cosine logits / tau
                    float inv_tau = 1.0f / tau;
                    float sim_p = 0.0f;
                    for (int k = 0; k < DIM; ++k) sim_p += za[k] * zp[k];
                    float logits[9];
                    logits[0] = sim_p * inv_tau;
                    float mx = logits[0];
                    bool win = true;
                    for (int j = 0; j < n_neg; ++j) {
                        float sj = 0.0f;
                        for (int k = 0; k < DIM; ++k) sj += za[k] * zn[j][k];
                        logits[j + 1] = sj * inv_tau;
                        if (logits[j + 1] >= logits[0]) win = false;
                        if (logits[j + 1] > mx) mx = logits[j + 1];
                    }
                    float probs[9];
                    float sum_e = 0.0f;
                    for (int j = 0; j <= n_neg; ++j) {
                        probs[j] = std::exp(std::max(-50.0f, logits[j] - mx));
                        sum_e += probs[j];
                    }
                    for (int j = 0; j <= n_neg; ++j) probs[j] /= sum_e;

                    t_loss[tid] += -std::log(std::max(probs[0], 1e-12f));
                    t_cnt[tid] += 1;
                    if (win) t_acc[tid] += 1;

                    // Gradients: dL/d(sim_p) = (probs[0] - 1) / tau; dL/d(sim_nj) = probs[j+1] / tau
                    float coeff_p = (probs[0] - 1.0f) * inv_tau;
                    for (int k = 0; k < DIM; ++k) {
                        g_za[k] = coeff_p * zp[k];
                        g_zp[k] = coeff_p * za[k];
                    }
                    for (int j = 0; j < n_neg; ++j) {
                        float cj = probs[j + 1] * inv_tau;
                        for (int k = 0; k < DIM; ++k) {
                            g_za[k] += cj * zn[j][k];
                            g_zn[k] = cj * za[k];
                        }
                        apply_doc_grad(neg_ids[j], g_zn, zn[j], norm_n[j], cur_lr);
                    }
                    apply_doc_grad(ex.anchor, g_za, za, norm_a, cur_lr);
                    apply_doc_grad(ex.pos, g_zp, zp, norm_p, cur_lr);
                }
            }
        };

        std::vector<std::thread> pool;
        for (int t = 0; t < n_threads; ++t) pool.emplace_back(worker, t);
        for (auto& th : pool) th.join();

        double tot_l = 0.0; uint64_t tot_c = 0, tot_a = 0;
        for (int t = 0; t < n_threads; ++t) { tot_l += t_loss[t]; tot_c += t_cnt[t]; tot_a += t_acc[t]; }
        std::cout << "  Epoch " << (ep + 1) << "/" << n_epochs
                  << " | InfoNCE loss = " << (tot_l / std::max<uint64_t>(tot_c, 1))
                  << " | Top-1 Hard-Neg Acc = " << (100.0 * tot_a / std::max<uint64_t>(tot_c, 1)) << "%\n";
    }

    // Encode ALL n_docs into final L2-normalized 128-dim float32 embeddings and write binary!
    std::vector<float> Z_out(static_cast<size_t>(n_docs) * DIM);
    std::atomic<uint32_t> enc_cur{0};
    auto enc_worker = [&]() {
        float h[DIM], norm;
        while (true) {
            uint32_t start = enc_cur.fetch_add(1024);
            if (start >= n_docs) break;
            uint32_t end = std::min(start + 1024, n_docs);
            for (uint32_t d = start; d < end; ++d) {
                encode_doc(static_cast<int32_t>(d), h, &Z_out[static_cast<size_t>(d) * DIM], norm);
            }
        }
    };
    std::vector<std::thread> epool;
    for (int t = 0; t < n_threads; ++t) epool.emplace_back(enc_worker);
    for (auto& th : epool) th.join();

    std::ofstream fout(out_path, std::ios::binary);
    uint32_t dim_u = DIM;
    fout.write(reinterpret_cast<char*>(&n_docs), 4);
    fout.write(reinterpret_cast<char*>(&dim_u), 4);
    fout.write(reinterpret_cast<char*>(Z_out.data()), Z_out.size() * sizeof(float));
    std::cout << "Saved L2-normalized " << n_docs << " x " << DIM << " embeddings to " << out_path << "!\n";
    return 0;
}
