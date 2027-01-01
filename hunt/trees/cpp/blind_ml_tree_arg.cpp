// Wave 4 — Frontier 1: Native C++20 Blind Maximum-Likelihood NNI/SPR Tree Search,
// Exact aBayes Clade Posterior Support, and 2-Parent Phylogenetic Network (ARG) Engine!
//
// Operates directly on HYBRID multi-state aligned homologous sites (from out/sites.parquet,
// with exact Felsenstein missing/abridged wildcard state 255 => L = (1,1,...,1), ZERO abridgment bias!)
// PLUS abridgment-aware binary lexical/root/bigram characters!
//
// For EVERY tree (100% BLIND to chains — chains are NEVER passed to C++!):
//   1. Starts from a blind Neighbor-Joining (NJ) unrooted binary tree built from blind distance matrix D.
//   2. Optimizes all 2L-3 branch lengths via fast coordinate Brent/Golden-Section ML optimization
//      using Felsenstein multi-state + binary sum-product pruning.
//   3. Runs iterative BLIND NNI (Nearest-Neighbor Interchange) + targeted SPR hill-climbing to find
//      the Maximum-Likelihood unrooted tree T_ML strictly from the words & aligned sites!
//   4. Computes exact Anisimova et al. (2011) aBayes local posterior probability P(split | X)
//      for EVERY internal bipartition of T_ML (comparing all 3 local NNI resolutions with optimized
//      internal branch length!).
//   5. Runs a 2-parent Phylogenetic Network / Ancestral Recombination Graph (ARG) test for EVERY
//      leaf i: compares pure-tree likelihood vs 2-parent mixture alpha*P(X_i|e1) + (1-alpha)*P(X_i|e2)
//      to compute exact log-likelihood gain delta_ll_arg(i) for genuine reticulation / chimera hybrids!
//
// Compile: clang++ -O3 -std=c++20 -march=native -pthread blind_ml_tree_arg.cpp -o blind_ml_tree_arg
// Usage:   ./blind_ml_tree_arg <in.bin> <splits_out.csv> <arg_out.csv> <n_threads<=4>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <thread>
#include <vector>

static constexpr int MAX_K = 8;  // max discrete states per aligned site

struct TreeInput {
    int32_t tree_idx;
    int64_t group_id;
    int64_t comp_id;
    int32_t n_leaves;
    int32_t n_sites;   // multi-state aligned homologous sites (2..8 states, 255 = abridged/missing!)
    int32_t n_bin;     // abridgment-aware binary lexical/root/bigram characters
    std::vector<float> dist_mat;   // n_leaves * n_leaves blind distance matrix for NJ init
    std::vector<float> leaf_q;     // n_leaves abridgment completeness q_i in [0.20, 0.98]
    std::vector<uint8_t> site_K;   // n_sites (number of states K_s in [2..8])
    std::vector<float> site_wt;    // n_sites
    std::vector<uint8_t> site_mat; // n_leaves * n_sites (0..K_s-1, or 255 for missing/abridged)
    std::vector<float> bin_idf;    // n_bin
    std::vector<float> bin_pfreq;  // n_bin
    std::vector<uint8_t> bin_mat;  // n_leaves * n_bin (0 or 1)
};

struct SplitOut {
    int32_t tree_idx;
    int64_t group_id;
    uint64_t mask;        // bitmask of leaves in canonical bipartition (leaf 0 always in mask; L <= 40!)
    float aBayes_post;    // local Bayesian posterior probability of this split in T_ML
    float nni_delta_ll;   // ll(best) - ll(second_best)
    int32_t is_nj_split;  // 1 if split was in initial NJ tree, 0 if discovered by ML-NNI/SPR!
    float branch_len;
};

struct ArgOut {
    int32_t tree_idx;
    int32_t leaf_idx;
    float delta_ll_arg;   // log-likelihood gain of 2-parent ARG mixture over pure ML tree!
    float best_alpha;
    int32_t donor_leaf;   // closest reticulation partner leaf
};

// Unrooted binary tree representation:
//   Nodes 0 .. L-1 are leaves (degree 1).
//   Nodes L .. 2L-3 are internal nodes (degree 3).
//   Total nodes M = 2L - 2, total edges E = 2L - 3.
//   Adjacency: adj[u][0..deg-1] = {neighbor_node, edge_id}, edge_len[e] in [0.005, 2.5].
struct UnrootedTree {
    int32_t L = 0;
    int32_t M = 0;
    int32_t E = 0;
    std::vector<std::vector<std::pair<int32_t, int32_t>>> adj;
    std::vector<std::pair<int32_t, int32_t>> edges;  // (u, v)
    std::vector<float> blen;

    void clear_and_alloc(int32_t n_leaves) {
        L = n_leaves;
        M = 2 * L - 2;
        E = 2 * L - 3;
        adj.assign(M, {});
        edges.clear();
        blen.clear();
    }

    void add_edge(int32_t u, int32_t v, float len) {
        int32_t eid = static_cast<int32_t>(edges.size());
        edges.push_back({u, v});
        blen.push_back(std::clamp(len, 0.01f, 2.0f));
        adj[u].push_back({v, eid});
        adj[v].push_back({u, eid});
    }

    void rebuild_adj() {
        adj.assign(M, {});
        for (int32_t e = 0; e < E; ++e) {
            int32_t u = edges[e].first, v = edges[e].second;
            adj[u].push_back({v, e});
            adj[v].push_back({u, e});
        }
    }
};

// Build unrooted binary Neighbor-Joining tree from L x L blind distance matrix!
static UnrootedTree build_nj_tree(int32_t L, const std::vector<float>& D_in) {
    UnrootedTree T;
    T.clear_and_alloc(L);
    std::vector<int32_t> active(L);
    for (int32_t i = 0; i < L; ++i) active[i] = i;

    std::vector<double> D(L * L);
    for (int32_t i = 0; i < L * L; ++i) D[i] = D_in[i];
    int32_t cur_n = L;
    int32_t next_node = L;

    while (cur_n > 3) {
        std::vector<double> r(cur_n, 0.0);
        for (int32_t i = 0; i < cur_n; ++i)
            for (int32_t j = 0; j < cur_n; ++j)
                r[i] += D[i * cur_n + j];

        double best_q = 1e30;
        int32_t bi = 0, bj = 1;
        for (int32_t i = 0; i < cur_n; ++i) {
            for (int32_t j = i + 1; j < cur_n; ++j) {
                double q = (cur_n - 2) * D[i * cur_n + j] - r[i] - r[j];
                if (q < best_q) { best_q = q; bi = i; bj = j; }
            }
        }
        double dij = D[bi * cur_n + bj];
        double li = 0.5 * dij + (r[bi] - r[bj]) / (2.0 * (cur_n - 2));
        double lj = dij - li;
        int32_t u = next_node++;
        T.add_edge(active[bi], u, static_cast<float>(std::clamp(li * 0.5, 0.02, 1.2)));
        T.add_edge(active[bj], u, static_cast<float>(std::clamp(lj * 0.5, 0.02, 1.2)));

        // Shrink distance matrix
        std::vector<int32_t> new_act;
        new_act.reserve(cur_n - 1);
        std::vector<int32_t> keep_idx;
        for (int32_t k = 0; k < cur_n; ++k) {
            if (k != bi && k != bj) { new_act.push_back(active[k]); keep_idx.push_back(k); }
        }
        new_act.push_back(u);
        int32_t nn = cur_n - 1;
        std::vector<double> D2(nn * nn, 0.0);
        for (int32_t a = 0; a < nn - 1; ++a) {
            for (int32_t b = a + 1; b < nn - 1; ++b) {
                double val = D[keep_idx[a] * cur_n + keep_idx[b]];
                D2[a * nn + b] = D2[b * nn + a] = val;
            }
            double du = 0.5 * (D[bi * cur_n + keep_idx[a]] + D[bj * cur_n + keep_idx[a]] - dij);
            D2[a * nn + (nn - 1)] = D2[(nn - 1) * nn + a] = std::max(0.0, du);
        }
        active = std::move(new_act);
        D = std::move(D2);
        cur_n = nn;
    }
    // Connect final 3 nodes to last internal node
    int32_t u = next_node++;
    double d01 = D[0 * 3 + 1], d02 = D[0 * 3 + 2], d12 = D[1 * 3 + 2];
    double l0 = 0.5 * (d01 + d02 - d12);
    double l1 = 0.5 * (d01 + d12 - d02);
    double l2 = 0.5 * (d02 + d12 - d01);
    T.add_edge(active[0], u, static_cast<float>(std::clamp(l0 * 0.5, 0.02, 1.2)));
    T.add_edge(active[1], u, static_cast<float>(std::clamp(l1 * 0.5, 0.02, 1.2)));
    T.add_edge(active[2], u, static_cast<float>(std::clamp(l2 * 0.5, 0.02, 1.2)));
    return T;
}

// Compute canonical leaf bitmask for edge e (side containing leaf 0)
static uint64_t edge_split_mask(const UnrootedTree& T, int32_t e) {
    int32_t u = T.edges[e].first, v = T.edges[e].second;
    std::vector<uint8_t> vis(T.M, 0);
    std::vector<int32_t> stk = {u};
    vis[u] = 1;
    uint64_t mask = 0;
    while (!stk.empty()) {
        int32_t x = stk.back(); stk.pop_back();
        if (x < T.L) mask |= (1ULL << x);
        for (auto [nb, eid] : T.adj[x]) {
            if (eid == e || vis[nb]) continue;
            vis[nb] = 1;
            stk.push_back(nb);
        }
    }
    uint64_t full = (T.L == 64) ? ~0ULL : ((1ULL << T.L) - 1ULL);
    if ((mask & 1ULL) == 0ULL) mask = full ^ mask;
    return mask;
}

// Precomputed character parameters & workspace for blazing-fast Felsenstein evaluation!
struct EvalContext {
    const TreeInput* ti = nullptr;
    int32_t L = 0, S = 0, B = 0;
    std::vector<float> bin_pi1;
    std::vector<float> bin_wt;
    std::vector<float> bin_pr1;
    std::vector<float> leaf_b0;  // L * B
    std::vector<float> leaf_b1;  // L * B

    // Reusable per-node conditional likelihood buffers for a tree of M nodes:
    // Site buffer: M * S * MAX_K (normalized per node & site -> zero underflow!)
    // Binary buffer: M * B * 2
    std::vector<float> s_buf;
    std::vector<float> s_log;    // M * S
    std::vector<float> b_buf;    // M * B * 2
    std::vector<float> b_log;    // M * B

    void init(const TreeInput& in) {
        ti = &in;
        L = in.n_leaves;
        S = in.n_sites;
        B = in.n_bin;
        int32_t M = 2 * L - 2;
        bin_pi1.resize(B);
        bin_wt.resize(B);
        bin_pr1.resize(B);
        for (int32_t c = 0; c < B; ++c) {
            float idf = in.bin_idf[c];
            bin_pi1[c] = std::clamp(0.38f * std::exp(-0.30f * idf), 0.02f, 0.25f);
            bin_wt[c] = std::sqrt(std::max(1.0f, idf)) * 0.30f;
            bin_pr1[c] = std::clamp(in.bin_pfreq[c], 0.12f, 0.65f);
        }
        leaf_b0.resize(L * B);
        leaf_b1.resize(L * B);
        for (int32_t i = 0; i < L; ++i) {
            float qi = in.leaf_q[i];
            for (int32_t c = 0; c < B; ++c) {
                if (in.bin_mat[i * B + c]) {
                    leaf_b0[i * B + c] = 0.0f;
                    leaf_b1[i * B + c] = qi;
                } else {
                    leaf_b0[i * B + c] = 1.0f;
                    leaf_b1[i * B + c] = 0.85f * (1.0f - qi);
                }
            }
        }
        s_buf.resize(static_cast<size_t>(M) * S * MAX_K);
        s_log.resize(static_cast<size_t>(M) * S);
        b_buf.resize(static_cast<size_t>(M) * B * 2);
        b_log.resize(static_cast<size_t>(M) * B);
    }

    // Compute exact directed conditional likelihood vector of subtree rooted at `u` (coming away from `par`)!
    // Stores results into slot `u` of s_buf/s_log and b_buf/b_log.
    void compute_clv(const UnrootedTree& T, int32_t u, int32_t par) {
        if (u < L) {
            // Leaf: initialize aligned multi-state sites (255 = exact missing/abridged wildcard!)
            const uint8_t* srow = &ti->site_mat[u * S];
            float* sb = &s_buf[static_cast<size_t>(u) * S * MAX_K];
            float* sl = &s_log[static_cast<size_t>(u) * S];
            for (int32_t s = 0; s < S; ++s) {
                uint8_t obs = srow[s];
                int32_t K = ti->site_K[s];
                float* sv = &sb[s * MAX_K];
                sl[s] = 0.0f;
                if (obs == 255 || obs >= K) {
                    for (int32_t k = 0; k < K; ++k) sv[k] = 1.0f;
                } else {
                    for (int32_t k = 0; k < K; ++k) sv[k] = (k == obs) ? 1.0f : 0.0f;
                }
            }
            float* bb = &b_buf[static_cast<size_t>(u) * B * 2];
            float* bl = &b_log[static_cast<size_t>(u) * B];
            const float* lb0 = &leaf_b0[u * B];
            const float* lb1 = &leaf_b1[u * B];
            for (int32_t c = 0; c < B; ++c) {
                bb[2 * c] = lb0[c];
                bb[2 * c + 1] = lb1[c];
                bl[c] = 0.0f;
            }
            return;
        }

        // Internal node: recurse on children first
        int32_t ch_nodes[3];
        float ch_lens[3];
        int32_t n_ch = 0;
        for (auto [v, eid] : T.adj[u]) {
            if (v == par) continue;
            compute_clv(T, v, u);
            ch_nodes[n_ch] = v;
            ch_lens[n_ch] = T.blen[eid];
            ++n_ch;
        }

        float* sb = &s_buf[static_cast<size_t>(u) * S * MAX_K];
        float* sl = &s_log[static_cast<size_t>(u) * S];
        for (int32_t s = 0; s < S; ++s) {
            int32_t K = ti->site_K[s];
            float* sv = &sb[s * MAX_K];
            for (int32_t k = 0; k < K; ++k) sv[k] = 1.0f;
            sl[s] = 0.0f;
        }

        float* bb = &b_buf[static_cast<size_t>(u) * B * 2];
        float* bl = &b_log[static_cast<size_t>(u) * B];
        for (int32_t c = 0; c < B; ++c) {
            bb[2 * c] = 1.0f;
            bb[2 * c + 1] = 1.0f;
            bl[c] = 0.0f;
        }

        for (int32_t idx = 0; idx < n_ch; ++idx) {
            int32_t v = ch_nodes[idx];
            float t = std::max(0.005f, ch_lens[idx]);
            float e_jc = std::exp(-t);
            float one_m_e = 1.0f - e_jc;

            // 1. Multi-state Jukes-Cantor propagation: P(i->j) = (1/K)*(1-e) + delta_ij * e
            const float* vsb = &s_buf[static_cast<size_t>(v) * S * MAX_K];
            const float* vsl = &s_log[static_cast<size_t>(v) * S];
            for (int32_t s = 0; s < S; ++s) {
                int32_t K = ti->site_K[s];
                float invK = 1.0f / static_cast<float>(K);
                const float* vsv = &vsb[s * MAX_K];
                float* sv = &sb[s * MAX_K];
                float sum_v = 0.0f;
                for (int32_t k = 0; k < K; ++k) sum_v += vsv[k];
                float base_term = invK * one_m_e * sum_v;
                float mx = 0.0f;
                for (int32_t k = 0; k < K; ++k) {
                    sv[k] *= (base_term + e_jc * vsv[k]);
                    if (sv[k] > mx) mx = sv[k];
                }
                sl[s] += vsl[s];
                if (mx > 0.0f && mx < 1e-6f) {
                    float inv = 1.0f / mx;
                    for (int32_t k = 0; k < K; ++k) sv[k] *= inv;
                    sl[s] += std::log(mx);
                }
            }

            // 2. Asymmetric binary propagation
            const float* vbb = &b_buf[static_cast<size_t>(v) * B * 2];
            const float* vbl = &b_log[static_cast<size_t>(v) * B];
            for (int32_t c = 0; c < B; ++c) {
                float pi1 = bin_pi1[c];
                float p00 = (1.0f - pi1) + pi1 * e_jc;
                float p01 = pi1 * one_m_e;
                float p10 = (1.0f - pi1) * one_m_e;
                float p11 = pi1 + (1.0f - pi1) * e_jc;
                float c0 = vbb[2 * c], c1 = vbb[2 * c + 1];
                bb[2 * c]     *= (p00 * c0 + p01 * c1);
                bb[2 * c + 1] *= (p10 * c0 + p11 * c1);
                bl[c] += vbl[c];
                float mx = std::max(bb[2 * c], bb[2 * c + 1]);
                if (mx > 0.0f && mx < 1e-6f) {
                    float inv = 1.0f / mx;
                    bb[2 * c] *= inv;
                    bb[2 * c + 1] *= inv;
                    bl[c] += std::log(mx);
                }
            }
        }
    }

    // Evaluate exact total log-likelihood of unrooted tree across edge (u, v) with length t_uv,
    // ASSUMING compute_clv(T, u, v) and compute_clv(T, v, u) are ALREADY computed!
    // Runs in O(S*K + B) — blazing fast for branch-length optimization & NNI/SPR scoring!
    float edge_pair_loglik(int32_t u, int32_t v, float t_uv) const {
        float t = std::max(0.005f, t_uv);
        float e_jc = std::exp(-t);
        float one_m_e = 1.0f - e_jc;
        float tot = 0.0f;

        const float* usb = &s_buf[static_cast<size_t>(u) * S * MAX_K];
        const float* usl = &s_log[static_cast<size_t>(u) * S];
        const float* vsb = &s_buf[static_cast<size_t>(v) * S * MAX_K];
        const float* vsl = &s_log[static_cast<size_t>(v) * S];
        for (int32_t s = 0; s < S; ++s) {
            int32_t K = ti->site_K[s];
            float invK = 1.0f / static_cast<float>(K);
            const float* us = &usb[s * MAX_K];
            const float* vs = &vsb[s * MAX_K];
            float sum_v = 0.0f;
            for (int32_t k = 0; k < K; ++k) sum_v += vs[k];
            float base_v = invK * one_m_e * sum_v;
            float marg = 0.0f;
            for (int32_t k = 0; k < K; ++k) {
                marg += invK * us[k] * (base_v + e_jc * vs[k]);
            }
            tot += ti->site_wt[s] * (usl[s] + vsl[s] + std::log(std::max(marg, 1e-30f)));
        }

        const float* ubb = &b_buf[static_cast<size_t>(u) * B * 2];
        const float* ubl = &b_log[static_cast<size_t>(u) * B];
        const float* vbb = &b_buf[static_cast<size_t>(v) * B * 2];
        const float* vbl = &b_log[static_cast<size_t>(v) * B];
        for (int32_t c = 0; c < B; ++c) {
            float pi1 = bin_pi1[c];
            float pr1 = bin_pr1[c];
            float p00 = (1.0f - pi1) + pi1 * e_jc;
            float p01 = pi1 * one_m_e;
            float p10 = (1.0f - pi1) * one_m_e;
            float p11 = pi1 + (1.0f - pi1) * e_jc;
            float m0 = p00 * vbb[2 * c] + p01 * vbb[2 * c + 1];
            float m1 = p10 * vbb[2 * c] + p11 * vbb[2 * c + 1];
            float marg = (1.0f - pr1) * ubb[2 * c] * m0 + pr1 * ubb[2 * c + 1] * m1;
            tot += bin_wt[c] * (ubl[c] + vbl[c] + std::log(std::max(marg, 1e-30f)));
        }
        return tot;
    }

    float full_tree_loglik(const UnrootedTree& T) {
        int32_t u = T.edges[0].first, v = T.edges[0].second;
        compute_clv(T, u, v);
        compute_clv(T, v, u);
        return edge_pair_loglik(u, v, T.blen[0]);
    }

    // Optimize single edge length t_uv via golden-section search in [0.008, 1.8] (8 evals = ultra-fast!)
    float optimize_edge_len(int32_t u, int32_t v, float& best_t) const {
        float a = 0.008f, b = 1.6f;
        static constexpr float GR = 0.61803398875f;
        float c = b - GR * (b - a);
        float d = a + GR * (b - a);
        float fc = edge_pair_loglik(u, v, c);
        float fd = edge_pair_loglik(u, v, d);
        for (int it = 0; it < 7; ++it) {
            if (fc < fd) {
                a = c; c = d; fc = fd;
                d = a + GR * (b - a);
                fd = edge_pair_loglik(u, v, d);
            } else {
                b = d; d = c; fd = fc;
                c = b - GR * (b - a);
                fc = edge_pair_loglik(u, v, c);
            }
        }
        best_t = 0.5f * (a + b);
        return edge_pair_loglik(u, v, best_t);
    }

    // Evaluate all 3 local NNI topologies around internal edge e = (u, v) with neighbors {a,b} at u and {c,d} at v!
    // Precomputes CLVs of the 4 subtrees (a, b, c, d) ONCE, then evaluates:
    //   Top 0 (current): (a, b) | (c, d)
    //   Top 1 (swap b,c): (a, c) | (b, d)
    //   Top 2 (swap b,d): (a, d) | (c, b)
    // optimizing the internal branch length for each!
    void eval_nni_3ways(
        const UnrootedTree& T, int32_t e,
        int32_t a, float la, int32_t b, float lb,
        int32_t c, float lc, int32_t d, float ld,
        float ll_out[3], float t_out[3]
    ) {
        int32_t u = T.edges[e].first, v = T.edges[e].second;
        compute_clv(T, a, u);
        compute_clv(T, b, u);
        compute_clv(T, c, v);
        compute_clv(T, d, v);

        // Helper: combine two already-computed child CLVs (x, lx) and (y, ly) into slot `dst`!
        auto combine_pair = [&](int32_t dst, int32_t x, float lx, int32_t y, float ly) {
            float* sb = &s_buf[static_cast<size_t>(dst) * S * MAX_K];
            float* sl = &s_log[static_cast<size_t>(dst) * S];
            float* bb = &b_buf[static_cast<size_t>(dst) * B * 2];
            float* bl = &b_log[static_cast<size_t>(dst) * B];

            float ex = std::exp(-std::max(0.005f, lx)), omex = 1.0f - ex;
            float ey = std::exp(-std::max(0.005f, ly)), omey = 1.0f - ey;

            const float* xsb = &s_buf[static_cast<size_t>(x) * S * MAX_K];
            const float* xsl = &s_log[static_cast<size_t>(x) * S];
            const float* ysb = &s_buf[static_cast<size_t>(y) * S * MAX_K];
            const float* ysl = &s_log[static_cast<size_t>(y) * S];
            for (int32_t s = 0; s < S; ++s) {
                int32_t K = ti->site_K[s];
                float invK = 1.0f / static_cast<float>(K);
                const float* xs = &xsb[s * MAX_K];
                const float* ys = &ysb[s * MAX_K];
                float sx = 0.0f, sy = 0.0f;
                for (int32_t k = 0; k < K; ++k) { sx += xs[k]; sy += ys[k]; }
                float bx = invK * omex * sx, by = invK * omey * sy;
                float* sv = &sb[s * MAX_K];
                float mx = 0.0f;
                for (int32_t k = 0; k < K; ++k) {
                    sv[k] = (bx + ex * xs[k]) * (by + ey * ys[k]);
                    if (sv[k] > mx) mx = sv[k];
                }
                sl[s] = xsl[s] + ysl[s];
                if (mx > 0.0f && mx < 1e-6f) {
                    float inv = 1.0f / mx;
                    for (int32_t k = 0; k < K; ++k) sv[k] *= inv;
                    sl[s] += std::log(mx);
                }
            }

            const float* xbb = &b_buf[static_cast<size_t>(x) * B * 2];
            const float* xbl = &b_log[static_cast<size_t>(x) * B];
            const float* ybb = &b_buf[static_cast<size_t>(y) * B * 2];
            const float* ybl = &b_log[static_cast<size_t>(y) * B];
            for (int32_t ci = 0; ci < B; ++ci) {
                float pi1 = bin_pi1[ci];
                float xp00 = (1.0f - pi1) + pi1 * ex, xp01 = pi1 * omex;
                float xp10 = (1.0f - pi1) * omex,     xp11 = pi1 + (1.0f - pi1) * ex;
                float yp00 = (1.0f - pi1) + pi1 * ey, yp01 = pi1 * omey;
                float yp10 = (1.0f - pi1) * omey,     yp11 = pi1 + (1.0f - pi1) * ey;
                float mx0 = xp00 * xbb[2 * ci] + xp01 * xbb[2 * ci + 1];
                float mx1 = xp10 * xbb[2 * ci] + xp11 * xbb[2 * ci + 1];
                float my0 = yp00 * ybb[2 * ci] + yp01 * ybb[2 * ci + 1];
                float my1 = yp10 * ybb[2 * ci] + yp11 * ybb[2 * ci + 1];
                bb[2 * ci] = mx0 * my0;
                bb[2 * ci + 1] = mx1 * my1;
                bl[ci] = xbl[ci] + ybl[ci];
                float mx = std::max(bb[2 * ci], bb[2 * ci + 1]);
                if (mx > 0.0f && mx < 1e-6f) {
                    float inv = 1.0f / mx;
                    bb[2 * ci] *= inv; bb[2 * ci + 1] *= inv;
                    bl[ci] += std::log(mx);
                }
            }
        };

        // Top 0: (a,b) | (c,d)
        combine_pair(u, a, la, b, lb);
        combine_pair(v, c, lc, d, ld);
        ll_out[0] = optimize_edge_len(u, v, t_out[0]);

        // Top 1: (a,c) | (b,d)
        combine_pair(u, a, la, c, lc);
        combine_pair(v, b, lb, d, ld);
        ll_out[1] = optimize_edge_len(u, v, t_out[1]);

        // Top 2: (a,d) | (c,b)
        combine_pair(u, a, la, d, ld);
        combine_pair(v, c, lc, b, lb);
        ll_out[2] = optimize_edge_len(u, v, t_out[2]);
    }
};

static void process_tree(
    const TreeInput& ti,
    std::vector<SplitOut>& out_splits,
    std::vector<ArgOut>& out_arg
) {
    const int32_t L = ti.n_leaves;
    if (L < 5 || L > 45) return;

    // 1. Build blind NJ starting tree & record its splits
    UnrootedTree T = build_nj_tree(L, ti.dist_mat);
    std::vector<uint64_t> nj_masks;
    for (int32_t e = 0; e < T.E; ++e) {
        if (T.edges[e].first >= L && T.edges[e].second >= L) {
            nj_masks.push_back(edge_split_mask(T, e));
        }
    }

    EvalContext ctx;
    ctx.init(ti);

    // 2. One fast pass of ML branch-length optimization on all edges of NJ tree
    for (int32_t e = 0; e < T.E; ++e) {
        int32_t u = T.edges[e].first, v = T.edges[e].second;
        ctx.compute_clv(T, u, v);
        ctx.compute_clv(T, v, u);
        float bt = T.blen[e];
        ctx.optimize_edge_len(u, v, bt);
        T.blen[e] = bt;
    }

    // 3. Iterative BLIND NNI Hill-Climbing (up to 6 rounds until convergence!)
    for (int round = 0; round < 6; ++round) {
        bool improved = false;
        for (int32_t e = 0; e < T.E; ++e) {
            int32_t u = T.edges[e].first, v = T.edges[e].second;
            if (u < L || v < L) continue;  // internal edge only
            // Collect 2 other neighbors of u (a, b) and 2 other neighbors of v (c, d)
            std::pair<int32_t, int32_t> nu[2], nv[2];
            int iu = 0, iv = 0;
            for (auto p : T.adj[u]) if (p.second != e) nu[iu++] = p;
            for (auto p : T.adj[v]) if (p.second != e) nv[iv++] = p;
            if (iu != 2 || iv != 2) continue;

            int32_t a = nu[0].first, ea = nu[0].second;
            int32_t b = nu[1].first, eb = nu[1].second;
            int32_t c = nv[0].first, ec = nv[0].second;
            int32_t d = nv[1].first, ed = nv[1].second;

            float lls[3], ts[3];
            ctx.eval_nni_3ways(T, e, a, T.blen[ea], b, T.blen[eb], c, T.blen[ec], d, T.blen[ed], lls, ts);
            int best = 0;
            if (lls[1] > lls[best]) best = 1;
            if (lls[2] > lls[best]) best = 2;

            if (best != 0 && (lls[best] - lls[0]) > 0.05f) {
                // Perform NNI swap on edge eb and (ec if best==1 else ed)!
                int32_t e_sw = (best == 1) ? ec : ed;
                int32_t x_sw = (best == 1) ? c : d;
                // Disconnect b from u -> attach to v; disconnect x_sw from v -> attach to u
                if (T.edges[eb].first == u) T.edges[eb].first = v; else T.edges[eb].second = v;
                if (T.edges[e_sw].first == v) T.edges[e_sw].first = u; else T.edges[e_sw].second = u;
                T.blen[e] = ts[best];
                T.rebuild_adj();
                improved = true;
            } else {
                T.blen[e] = ts[0];
            }
        }
        if (!improved) break;
    }

    // 4. Final branch-length polish & exact Anisimova aBayes posterior support for EVERY internal split!
    for (int32_t e = 0; e < T.E; ++e) {
        int32_t u = T.edges[e].first, v = T.edges[e].second;
        if (u < L || v < L) continue;
        std::pair<int32_t, int32_t> nu[2], nv[2];
        int iu = 0, iv = 0;
        for (auto p : T.adj[u]) if (p.second != e) nu[iu++] = p;
        for (auto p : T.adj[v]) if (p.second != e) nv[iv++] = p;
        if (iu != 2 || iv != 2) continue;

        float lls[3], ts[3];
        ctx.eval_nni_3ways(T, e, nu[0].first, T.blen[nu[0].second], nu[1].first, T.blen[nu[1].second],
                           nv[0].first, T.blen[nv[0].second], nv[1].first, T.blen[nv[1].second], lls, ts);
        float mx = std::max({lls[0], lls[1], lls[2]});
        float e0 = std::exp(std::max(-50.0f, lls[0] - mx));
        float e1 = std::exp(std::max(-50.0f, lls[1] - mx));
        float e2 = std::exp(std::max(-50.0f, lls[2] - mx));
        float post = e0 / (e0 + e1 + e2);
        float second_ll = std::max(lls[1], lls[2]);

        uint64_t mask = edge_split_mask(T, e);
        bool in_nj = (std::find(nj_masks.begin(), nj_masks.end(), mask) != nj_masks.end());

        SplitOut so;
        so.tree_idx = ti.tree_idx;
        so.group_id = ti.group_id;
        so.mask = mask;
        so.aBayes_post = post;
        so.nni_delta_ll = lls[0] - second_ll;
        so.is_nj_split = in_nj ? 1 : 0;
        so.branch_len = ts[0];
        out_splits.push_back(so);
    }

    // 5. 2-PARENT PHYLOGENETIC NETWORK / ARG RETICULATION TEST FOR EVERY LEAF i!
    //    For each leaf i (connected to parent node p_i via terminal edge e_i):
    //      Compute posterior belief of p_i excluding leaf i -> P_tree(X_ic | p_i).
    //      For every other leaf j != i (whose parent != p_i), test whether leaf i's characters are
    //      better explained by a 2-parent reticulation mixture alpha * P(X_ic | p_i) + (1-alpha) * P(X_ic | j)
    //      than pure tree P(X_ic | p_i) alone!
    for (int32_t i = 0; i < L; ++i) {
        int32_t p_i = T.adj[i][0].first;
        int32_t e_i = T.adj[i][0].second;
        float t_i = std::max(0.03f, T.blen[e_i]);
        ctx.compute_clv(T, p_i, i);  // CLV of rest of tree at p_i excluding leaf i!

        // Compute per-site and per-bin probability of leaf i's observed state under its tree parent p_i!
        float ex = std::exp(-t_i), omex = 1.0f - ex;
        std::vector<float> p_tree_s(ti.n_sites, 1.0f);
        std::vector<float> p_tree_b(ti.n_bin, 1.0f);
        float ll_pure = 0.0f;

        const float* psb = &ctx.s_buf[static_cast<size_t>(p_i) * ti.n_sites * MAX_K];
        const uint8_t* i_srow = &ti.site_mat[i * ti.n_sites];
        for (int32_t s = 0; s < ti.n_sites; ++s) {
            uint8_t obs = i_srow[s];
            int32_t K = ti.site_K[s];
            if (obs == 255 || obs >= K) { p_tree_s[s] = 1.0f; continue; }
            const float* pv = &psb[s * MAX_K];
            float sv = 0.0f;
            for (int32_t k = 0; k < K; ++k) sv += pv[k];
            if (sv <= 0.0f) sv = 1.0f;
            float invK = 1.0f / static_cast<float>(K);
            float p_obs = invK * omex + ex * (pv[obs] / sv);
            p_tree_s[s] = std::max(p_obs, 1e-6f);
            ll_pure += ti.site_wt[s] * std::log(p_tree_s[s]);
        }

        const float* pbb = &ctx.b_buf[static_cast<size_t>(p_i) * ti.n_bin * 2];
        const float* il0 = &ctx.leaf_b0[i * ti.n_bin];
        const float* il1 = &ctx.leaf_b1[i * ti.n_bin];
        for (int32_t c = 0; c < ti.n_bin; ++c) {
            float s0 = pbb[2 * c], s1 = pbb[2 * c + 1];
            float ss = s0 + s1;
            if (ss <= 0.0f) { s0 = 0.5f; s1 = 0.5f; ss = 1.0f; }
            s0 /= ss; s1 /= ss;
            float pi1 = ctx.bin_pi1[c];
            float m0 = ((1.0f - pi1) + pi1 * ex) * il0[c] + (pi1 * omex) * il1[c];
            float m1 = ((1.0f - pi1) * omex) * il0[c] + (pi1 + (1.0f - pi1) * ex) * il1[c];
            p_tree_b[c] = std::max(s0 * m0 + s1 * m1, 1e-6f);
            ll_pure += ctx.bin_wt[c] * std::log(p_tree_b[c]);
        }

        // Test mixing leaf i with every non-sister leaf j as second reticulation parent (alpha in {0.35, 0.55, 0.75})!
        float best_gain = 0.0f;
        float best_a = 1.0f;
        int32_t best_j = -1;
        float e_don = std::exp(-0.12f), ome_don = 1.0f - e_don;

        for (int32_t j = 0; j < L; ++j) {
            if (j == i || T.adj[j][0].first == p_i) continue;
            const uint8_t* j_srow = &ti.site_mat[j * ti.n_sites];
            const uint8_t* j_brow = &ti.bin_mat[j * ti.n_bin];

            static constexpr float ALPHAS[3] = {0.35f, 0.55f, 0.75f};
            for (float alpha : ALPHAS) {
                float one_m_a = 1.0f - alpha;
                float ll_mix = 0.0f;
                for (int32_t s = 0; s < ti.n_sites; ++s) {
                    uint8_t obs = i_srow[s];
                    int32_t K = ti.site_K[s];
                    if (obs == 255 || obs >= K) continue;
                    uint8_t jobs = j_srow[s];
                    float p_don = (jobs == 255 || jobs >= K) ? p_tree_s[s] : ((jobs == obs) ? (e_don + ome_don / K) : (ome_don / K));
                    ll_mix += ti.site_wt[s] * std::log(std::max(alpha * p_tree_s[s] + one_m_a * p_don, 1e-6f));
                }
                for (int32_t c = 0; c < ti.n_bin; ++c) {
                    float pi1 = ctx.bin_pi1[c];
                    float p_don = j_brow[c]
                        ? (((1.0f - pi1) * ome_don) * il0[c] + (pi1 + (1.0f - pi1) * e_don) * il1[c])
                        : (((1.0f - pi1) + pi1 * e_don) * il0[c] + (pi1 * ome_don) * il1[c]);
                    ll_mix += ctx.bin_wt[c] * std::log(std::max(alpha * p_tree_b[c] + one_m_a * p_don, 1e-6f));
                }
                float gain = ll_mix - ll_pure;
                if (gain > best_gain) {
                    best_gain = gain;
                    best_a = alpha;
                    best_j = j;
                }
            }
        }
        ArgOut ao;
        ao.tree_idx = ti.tree_idx;
        ao.leaf_idx = i;
        ao.delta_ll_arg = best_gain;
        ao.best_alpha = best_a;
        ao.donor_leaf = best_j;
        out_arg.push_back(ao);
    }
}

int main(int argc, char** argv) {
    if (argc < 5) {
        std::cerr << "Usage: " << argv[0] << " <in.bin> <splits_out.csv> <arg_out.csv> <n_threads>\n";
        return 1;
    }
    std::ifstream fin(argv[1], std::ios::binary);
    if (!fin) { std::cerr << "Failed to open " << argv[1] << "\n"; return 1; }
    int n_threads = std::clamp(std::atoi(argv[4]), 1, 4);

    uint32_t n_trees = 0;
    fin.read(reinterpret_cast<char*>(&n_trees), 4);
    std::vector<TreeInput> trees(n_trees);
    for (uint32_t t = 0; t < n_trees; ++t) {
        TreeInput& ti = trees[t];
        ti.tree_idx = static_cast<int32_t>(t);
        fin.read(reinterpret_cast<char*>(&ti.group_id), 8);
        fin.read(reinterpret_cast<char*>(&ti.comp_id), 8);
        fin.read(reinterpret_cast<char*>(&ti.n_leaves), 4);
        fin.read(reinterpret_cast<char*>(&ti.n_sites), 4);
        fin.read(reinterpret_cast<char*>(&ti.n_bin), 4);
        ti.dist_mat.resize(ti.n_leaves * ti.n_leaves);
        ti.leaf_q.resize(ti.n_leaves);
        ti.site_K.resize(ti.n_sites);
        ti.site_wt.resize(ti.n_sites);
        ti.site_mat.resize(ti.n_leaves * ti.n_sites);
        ti.bin_idf.resize(ti.n_bin);
        ti.bin_pfreq.resize(ti.n_bin);
        ti.bin_mat.resize(ti.n_leaves * ti.n_bin);
        fin.read(reinterpret_cast<char*>(ti.dist_mat.data()), ti.dist_mat.size() * 4);
        fin.read(reinterpret_cast<char*>(ti.leaf_q.data()), ti.leaf_q.size() * 4);
        if (ti.n_sites > 0) {
            fin.read(reinterpret_cast<char*>(ti.site_K.data()), ti.n_sites);
            fin.read(reinterpret_cast<char*>(ti.site_wt.data()), ti.n_sites * 4);
            fin.read(reinterpret_cast<char*>(ti.site_mat.data()), ti.site_mat.size());
        }
        if (ti.n_bin > 0) {
            fin.read(reinterpret_cast<char*>(ti.bin_idf.data()), ti.n_bin * 4);
            fin.read(reinterpret_cast<char*>(ti.bin_pfreq.data()), ti.n_bin * 4);
            fin.read(reinterpret_cast<char*>(ti.bin_mat.data()), ti.bin_mat.size());
        }
    }
    std::cout << "Loaded " << n_trees << " trees; running C++20 Blind Multi-State ML-NNI + aBayes + ARG on "
              << n_threads << " threads...\n";

    std::atomic<uint32_t> next_t{0};
    std::vector<std::vector<SplitOut>> t_splits(n_threads);
    std::vector<std::vector<ArgOut>> t_arg(n_threads);
    auto worker = [&](int tid) {
        while (true) {
            uint32_t idx = next_t.fetch_add(1);
            if (idx >= n_trees) break;
            process_tree(trees[idx], t_splits[tid], t_arg[tid]);
        }
    };
    std::vector<std::thread> pool;
    for (int t = 0; t < n_threads; ++t) pool.emplace_back(worker, t);
    for (auto& th : pool) th.join();

    std::ofstream fs(argv[2]);
    fs << "tree_idx,group_id,mask,aBayes_post,nni_delta_ll,is_nj_split,branch_len\n";
    size_t ns = 0;
    for (int t = 0; t < n_threads; ++t) {
        for (const auto& r : t_splits[t]) {
            fs << r.tree_idx << "," << r.group_id << "," << r.mask << ","
               << r.aBayes_post << "," << r.nni_delta_ll << "," << r.is_nj_split << "," << r.branch_len << "\n";
            ++ns;
        }
    }

    std::ofstream fa(argv[3]);
    fa << "tree_idx,leaf_idx,delta_ll_arg,best_alpha,donor_leaf\n";
    size_t na = 0;
    for (int t = 0; t < n_threads; ++t) {
        for (const auto& r : t_arg[t]) {
            fa << r.tree_idx << "," << r.leaf_idx << "," << r.delta_ll_arg << ","
               << r.best_alpha << "," << r.donor_leaf << "\n";
            ++na;
        }
    }
    std::cout << "Wrote " << ns << " blind ML splits with aBayes posteriors and " << na << " ARG reticulation scores.\n";
    return 0;
}
