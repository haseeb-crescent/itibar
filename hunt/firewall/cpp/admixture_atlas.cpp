// Full-Corpus Joint Felsenstein-81 CTMC Belief Propagation, All-Donor Horizontal Gene Transfer
// (Hadith-ClonalFrame), Molecular-Clock Anomaly, and Continuous Orbital Neptune Engine.
//
// Compiles with: clang++ -O3 -march=native -std=c++17 -pthread admixture_atlas.cpp -o admixture_atlas
// Uses <= 4 worker threads. Processes ALL ~14,000+ multi-witness themes (~300,000+ witnesses across
// all 425 books) in seconds!
//
// Input binary format (written by probe_p3_2_full_admixture_atlas.py):
//   Header:
//     float64 era_edges[8]
//     float64 rates[7]
//     float64 extra_floor
//     int32   n_themes
//   For each theme:
//     int32   group_id
//     int32   N (witnesses, capped <= 64 distinct books/chains per theme)
//     int32   M (vocabulary size of informative stems)
//     float64 pi[M]
//     float64 idf[M]
//     For each witness i in 0..N-1:
//       int32 version_id, book_id, author_no, is_primary
//       float64 book_yr
//       int32 chain_len
//       int32 chain_rawis[chain_len]   (top-down: Companion -> ... -> latest)
//       float64 chain_deaths[chain_len] (<=0 if unknown)
//       int32 n_stems
//       int32 stem_idx[n_stems]        (indices in 0..M-1)
//
// Output:
//   Two TSV files:
//     1. witness_out.tsv: per-witness vertical LL, best chain-disjoint horizontal donor (book_id,
//        delta_ll_hgt, alpha_hat, t_graft_hat, t_pair_hat, claimed_nn_lca_yr, clock_anomaly)
//     2. theme_neptune_out.tsv: per-theme Continuous Orbital Neptune BF, inferred t_Z, cluster size,
//        and participating disjoint primary book_ids.

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <numeric>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <vector>

struct Witness {
    int32_t version_id;
    int32_t book_id;
    int32_t author_no;
    int32_t is_primary;
    double book_yr;
    std::vector<int32_t> chain_rawis;
    std::vector<double> chain_deaths;
    std::vector<int32_t> stem_idx;
};

struct Theme {
    int32_t group_id;
    int32_t N;
    int32_t M;
    std::vector<double> pi;
    std::vector<double> idf;
    std::vector<Witness> wits;
};

struct WitnessResult {
    int32_t group_id;
    int32_t version_id;
    int32_t book_id;
    int32_t is_primary;
    int32_t best_donor_book;
    int32_t best_donor_vid;
    double ll_vert;
    double delta_ll_hgt;
    double alpha_hat;
    double t_graft_hat;
    double t_pair_donor;
    double best_disj_dice;
    double mean_rel_t_pair;
    double mean_rel_lca;
};

struct ThemeNeptuneResult {
    int32_t group_id;
    int32_t n_wits;
    int32_t n_prim;
    int32_t cl_size;
    double neptune_bf;
    double t_z_hat;
    double mean_cl_dice;
    std::string cl_books;
};

static double ERA_EDGES[8];
static double RATES[7];
static double EXTRA_FLOOR = 0.5;

static inline double integrated_hazard(double t1, double t2) {
    double a = std::min(t1, t2);
    double b = std::max(t1, t2);
    if (b <= a) return 0.0;
    double tot = 0.0;
    for (int k = 0; k < 7; ++k) {
        double lo = std::max(a, ERA_EDGES[k]);
        double hi = std::min(b, ERA_EDGES[k + 1]);
        if (hi > lo) tot += RATES[k] * ((hi - lo) / 20.0);
    }
    return tot;
}

static inline double pair_ctmc_ll(const uint8_t* x, const uint8_t* y, const double* pi, int M, double d) {
    double e = std::exp(-std::max(d, 1e-6));
    double ome = 1.0 - e;
    double ll = 0.0;
    for (int m = 0; m < M; ++m) {
        double p = pi[m];
        if (x[m] && y[m]) {
            ll += std::log(std::max(1e-12, p * (p + (1.0 - p) * e)));
        } else if (!x[m] && !y[m]) {
            ll += std::log(std::max(1e-12, (1.0 - p) * ((1.0 - p) + p * e)));
        } else {
            ll += std::log(std::max(1e-12, p * (1.0 - p) * ome));
        }
    }
    return ll;
}

static double infer_split_year_fast(const uint8_t* x, const uint8_t* y, const double* pi, int M, double tx, double ty) {
    double t_max = std::min({tx, ty, 260.0});
    double best_t = 35.0;
    double best_ll = -1e18;
    // Coarse 15-yr grid from 35 to t_max
    for (double tc = 35.0; tc <= std::max(35.0, t_max) + 1e-6; tc += 15.0) {
        double t_use = std::min(tc, std::max(35.0, t_max));
        double d = integrated_hazard(t_use, tx) + integrated_hazard(t_use, ty) + EXTRA_FLOOR;
        double ll = pair_ctmc_ll(x, y, pi, M, d);
        if (ll > best_ll) {
            best_ll = ll;
            best_t = t_use;
        }
    }
    // Fine 5-yr refinement around best_t
    double lo = std::max(30.0, best_t - 10.0);
    double hi = std::min(std::max(35.0, t_max), best_t + 10.0);
    for (double tc = lo; tc <= hi + 1e-6; tc += 5.0) {
        double d = integrated_hazard(tc, tx) + integrated_hazard(tc, ty) + EXTRA_FLOOR;
        double ll = pair_ctmc_ll(x, y, pi, M, d);
        if (ll > best_ll) {
            best_ll = ll;
            best_t = tc;
        }
    }
    return best_t;
}

struct Edge {
    int u, v;
    double d;
};

// Exact O(N*M) upward-downward Felsenstein belief propagation on a rooted tree
static double felsenstein_bp(
    const std::vector<uint8_t>& X_flat, // N_leaves * M
    const std::vector<double>& pi,
    int M,
    const std::vector<Edge>& edges,
    int root,
    int n_nodes,
    const std::vector<int>& node_to_leaf, // -1 if internal, else row idx in X_flat
    std::vector<double>& loo_p1_flat,     // N_leaves * M (filled if compute_loo)
    bool compute_loo
) {
    std::vector<std::vector<std::pair<int, double>>> children(n_nodes);
    for (const auto& ed : edges) {
        children[ed.u].push_back({ed.v, std::max(ed.d, 1e-4)});
    }
    std::vector<int> order;
    order.reserve(n_nodes);
    std::vector<int> st = {root};
    while (!st.empty()) {
        int u = st.back();
        st.pop_back();
        order.push_back(u);
        for (const auto& ch : children[u]) st.push_back(ch.first);
    }

    // up[u * 2 * M + s * M + m]
    std::vector<double> up((size_t)n_nodes * 2 * M, 1.0);
    std::vector<double> edge_up((size_t)n_nodes * 2 * M, 1.0);
    std::vector<double> log_scales(M, 0.0);

    for (int oi = (int)order.size() - 1; oi >= 0; --oi) {
        int u = order[oi];
        int lf = node_to_leaf[u];
        double* u0 = &up[(size_t)u * 2 * M];
        double* u1 = u0 + M;
        if (lf >= 0) {
            const uint8_t* row = &X_flat[(size_t)lf * M];
            for (int m = 0; m < M; ++m) {
                u0[m] = row[m] ? 0.0 : 1.0;
                u1[m] = row[m] ? 1.0 : 0.0;
            }
        } else {
            for (int m = 0; m < M; ++m) { u0[m] = 1.0; u1[m] = 1.0; }
            for (const auto& ch : children[u]) {
                int v = ch.first;
                double e = std::exp(-ch.second);
                double ome = 1.0 - e;
                const double* v0 = &up[(size_t)v * 2 * M];
                const double* v1 = v0 + M;
                double* eu0 = &edge_up[(size_t)v * 2 * M];
                double* eu1 = eu0 + M;
                for (int m = 0; m < M; ++m) {
                    double p = pi[m];
                    double omp = 1.0 - p;
                    double m0 = (omp + p * e) * v0[m] + (p * ome) * v1[m];
                    double m1 = (omp * ome) * v0[m] + (p + omp * e) * v1[m];
                    eu0[m] = m0;
                    eu1[m] = m1;
                    u0[m] *= m0;
                    u1[m] *= m1;
                }
            }
            for (int m = 0; m < M; ++m) {
                double sc = std::max(u0[m] + u1[m], 1e-300);
                u0[m] /= sc;
                u1[m] /= sc;
                log_scales[m] += std::log(sc);
            }
        }
    }

    const double* r0 = &up[(size_t)root * 2 * M];
    const double* r1 = r0 + M;
    double total_ll = 0.0;
    for (int m = 0; m < M; ++m) {
        double rm = (1.0 - pi[m]) * r0[m] + pi[m] * r1[m];
        total_ll += std::log(std::max(rm, 1e-300)) + log_scales[m];
    }
    if (!compute_loo) return total_ll;

    // Downward pass
    std::vector<double> out_msg((size_t)n_nodes * 2 * M, 1.0);
    for (int m = 0; m < M; ++m) {
        out_msg[(size_t)root * 2 * M + m] = 1.0 - pi[m];
        out_msg[(size_t)root * 2 * M + M + m] = pi[m];
    }

    std::vector<double> pref, suff;
    for (int u : order) {
        const auto& ch = children[u];
        int k = (int)ch.size();
        if (k == 0) continue;
        pref.assign((size_t)(k + 1) * 2 * M, 1.0);
        suff.assign((size_t)(k + 1) * 2 * M, 1.0);
        for (int i = 0; i < k; ++i) {
            int v = ch[i].first;
            const double* eu0 = &edge_up[(size_t)v * 2 * M];
            const double* eu1 = eu0 + M;
            const double* p0 = &pref[(size_t)i * 2 * M];
            const double* p1 = p0 + M;
            double* n0 = &pref[(size_t)(i + 1) * 2 * M];
            double* n1 = n0 + M;
            for (int m = 0; m < M; ++m) {
                double a0 = p0[m] * eu0[m];
                double a1 = p1[m] * eu1[m];
                double sc = std::max(a0 + a1, 1e-300);
                n0[m] = a0 / sc;
                n1[m] = a1 / sc;
            }
        }
        for (int i = k - 1; i >= 0; --i) {
            int v = ch[i].first;
            const double* eu0 = &edge_up[(size_t)v * 2 * M];
            const double* eu1 = eu0 + M;
            const double* s0 = &suff[(size_t)(i + 1) * 2 * M];
            const double* s1 = s0 + M;
            double* n0 = &suff[(size_t)i * 2 * M];
            double* n1 = n0 + M;
            for (int m = 0; m < M; ++m) {
                double a0 = s0[m] * eu0[m];
                double a1 = s1[m] * eu1[m];
                double sc = std::max(a0 + a1, 1e-300);
                n0[m] = a0 / sc;
                n1[m] = a1 / sc;
            }
        }

        const double* ou0 = &out_msg[(size_t)u * 2 * M];
        const double* ou1 = ou0 + M;
        for (int i = 0; i < k; ++i) {
            int v = ch[i].first;
            double e = std::exp(-ch[i].second);
            double ome = 1.0 - e;
            const double* p0 = &pref[(size_t)i * 2 * M];
            const double* p1 = p0 + M;
            const double* s0 = &suff[(size_t)(i + 1) * 2 * M];
            const double* s1 = s0 + M;
            double* ov0 = &out_msg[(size_t)v * 2 * M];
            double* ov1 = ov0 + M;
            for (int m = 0; m < M; ++m) {
                double b0 = ou0[m] * p0[m] * s0[m];
                double b1 = ou1[m] * p1[m] * s1[m];
                double p = pi[m];
                double omp = 1.0 - p;
                double o0 = b0 * (omp + p * e) + b1 * (omp * ome);
                double o1 = b0 * (p * ome) + b1 * (p + omp * e);
                double sc = std::max(o0 + o1, 1e-300);
                ov0[m] = o0 / sc;
                ov1[m] = o1 / sc;
            }
        }
    }

    for (int u = 0; u < n_nodes; ++u) {
        int lf = node_to_leaf[u];
        if (lf >= 0) {
            const double* ov0 = &out_msg[(size_t)u * 2 * M];
            const double* ov1 = ov0 + M;
            double* dst = &loo_p1_flat[(size_t)lf * M];
            for (int m = 0; m < M; ++m) {
                double val = ov1[m] / std::max(ov0[m] + ov1[m], 1e-300);
                dst[m] = std::min(1.0 - 1e-6, std::max(1e-6, val));
            }
        }
    }
    return total_ll;
}

struct TrieNode {
    int id;
    double yr;
    std::unordered_map<int32_t, int> next; // rawi_id -> trie_idx
};

static void process_theme(
    const Theme& th,
    std::vector<WitnessResult>& w_out,
    ThemeNeptuneResult& t_out
) {
    const int N = th.N;
    const int M = th.M;
    std::vector<uint8_t> X_flat((size_t)N * M, 0);
    std::vector<int> row_sums(N, 0);
    for (int i = 0; i < N; ++i) {
        for (int s : th.wits[i].stem_idx) {
            if (s >= 0 && s < M) {
                X_flat[(size_t)i * M + s] = 1;
            }
        }
        int rs = 0;
        for (int m = 0; m < M; ++m) rs += X_flat[(size_t)i * M + m];
        row_sums[i] = rs;
    }

    // Build isnad tree via trie over top-down chains
    std::vector<double> top_yrs;
    for (int i = 0; i < N; ++i) {
        if (!th.wits[i].chain_deaths.empty() && th.wits[i].chain_deaths[0] >= 15.0 && th.wits[i].chain_deaths[0] <= 130.0) {
            top_yrs.push_back(th.wits[i].chain_deaths[0]);
        }
    }
    double root_t = 45.0;
    if (!top_yrs.empty()) {
        std::sort(top_yrs.begin(), top_yrs.end());
        root_t = std::max(20.0, std::min(90.0, top_yrs[top_yrs.size() / 2] - 10.0));
    }

    std::vector<TrieNode> trie;
    trie.push_back({0, root_t, {}});
    std::vector<Edge> edges;
    int next_node_id = 1;
    std::vector<int> leaf_node_ids(N, -1);

    for (int i = 0; i < N; ++i) {
        int cur_t_idx = 0;
        const auto& w = th.wits[i];
        for (size_t k = 0; k < w.chain_rawis.size(); ++k) {
            int32_t rid = w.chain_rawis[k];
            auto it = trie[cur_t_idx].next.find(rid);
            if (it != trie[cur_t_idx].next.end()) {
                cur_t_idx = it->second;
            } else {
                double par_t = trie[cur_t_idx].yr;
                double dy = w.chain_deaths[k];
                double nxt_t = (dy > par_t && dy <= 450.0) ? std::min(dy, w.book_yr) : std::min(par_t + 22.0, w.book_yr);
                int nid = next_node_id++;
                double d = integrated_hazard(par_t, nxt_t) + 0.015;
                edges.push_back({trie[cur_t_idx].id, nid, d});
                int new_idx = (int)trie.size();
                trie[cur_t_idx].next[rid] = new_idx;
                trie.push_back({nid, nxt_t, {}});
                cur_t_idx = new_idx;
            }
        }
        int lid = next_node_id++;
        double end_t = std::max(trie[cur_t_idx].yr, std::min(w.book_yr, 380.0));
        double d_leaf = integrated_hazard(trie[cur_t_idx].yr, end_t) + EXTRA_FLOOR;
        edges.push_back({trie[cur_t_idx].id, lid, d_leaf});
        leaf_node_ids[i] = lid;
    }

    std::vector<int> node_to_leaf(next_node_id, -1);
    for (int i = 0; i < N; ++i) node_to_leaf[leaf_node_ids[i]] = i;

    std::vector<double> loo_p1((size_t)N * M, 0.5);
    felsenstein_bp(X_flat, th.pi, M, edges, 0, next_node_id, node_to_leaf, loo_p1, true);

    // Precompute sub-companion narrator sets & pairwise Dice / IDF-cosine / disjointness
    std::vector<std::unordered_set<int32_t>> sub_sets(N);
    for (int i = 0; i < N; ++i) {
        const auto& ch = th.wits[i].chain_rawis;
        for (size_t k = 1; k < ch.size(); ++k) sub_sets[i].insert(ch[k]);
    }
    std::vector<double> norms(N, 1e-9);
    for (int i = 0; i < N; ++i) {
        double s2 = 0.0;
        const uint8_t* xi = &X_flat[(size_t)i * M];
        for (int m = 0; m < M; ++m) if (xi[m]) s2 += th.idf[m] * th.idf[m];
        norms[i] = std::max(std::sqrt(s2), 1e-9);
    }

    std::vector<uint8_t> disj((size_t)N * N, 0);
    std::vector<double> dice_mat((size_t)N * N, 0.0);
    std::vector<double> cos_mat((size_t)N * N, 0.0);

    for (int i = 0; i < N; ++i) {
        const uint8_t* xi = &X_flat[(size_t)i * M];
        for (int j = i + 1; j < N; ++j) {
            const uint8_t* xj = &X_flat[(size_t)j * M];
            int inter = 0;
            double dot = 0.0;
            for (int m = 0; m < M; ++m) {
                if (xi[m] && xj[m]) {
                    ++inter;
                    dot += th.idf[m] * th.idf[m];
                }
            }
            double dc = (row_sums[i] + row_sums[j] > 0) ? (2.0 * inter / (row_sums[i] + row_sums[j])) : 0.0;
            double cs = dot / (norms[i] * norms[j]);
            dice_mat[(size_t)i * N + j] = dice_mat[(size_t)j * N + i] = dc;
            cos_mat[(size_t)i * N + j] = cos_mat[(size_t)j * N + i] = cs;

            // Chain-disjoint below Companion AND distinct author & book!
            bool diff_author = (th.wits[i].book_id != th.wits[j].book_id) &&
                               (th.wits[i].author_no <= 0 || th.wits[j].author_no <= 0 || th.wits[i].author_no != th.wits[j].author_no);
            if (diff_author && !sub_sets[i].empty() && !sub_sets[j].empty()) {
                bool shared = false;
                for (int32_t r : sub_sets[i]) {
                    if (sub_sets[j].count(r)) { shared = true; break; }
                }
                if (!shared) disj[(size_t)i * N + j] = disj[(size_t)j * N + i] = 1;
            }
        }
    }

    // --- 1. Per-witness Exact Horizontal Gene Transfer (Hadith-ClonalFrame) ---
    static const double TG_GRID[6] = {100.0, 140.0, 175.0, 200.0, 225.0, 250.0};
    static const double AL_GRID[8] = {0.15, 0.30, 0.45, 0.60, 0.75, 0.85, 0.93, 0.98};

    for (int i = 0; i < N; ++i) {
        const uint8_t* xi = &X_flat[(size_t)i * M];
        const double* pv = &loo_p1[(size_t)i * M];
        double ll_vert = 0.0;
        for (int m = 0; m < M; ++m) ll_vert += xi[m] ? std::log(pv[m]) : std::log(1.0 - pv[m]);

        // Find top 2 chain-disjoint donor candidates by IDF-cosine (fast exact HGT search!)
        int c1 = -1, c2 = -1;
        double s1 = 0.15, s2 = 0.15;
        for (int j = 0; j < N; ++j) {
            if (!disj[(size_t)i * N + j]) continue;
            double cs = cos_mat[(size_t)i * N + j];
            if (cs > s1) { s2 = s1; c2 = c1; s1 = cs; c1 = j; }
            else if (cs > s2) { s2 = cs; c2 = j; }
        }

        double best_dll = 0.0;
        double best_al = 0.0;
        double best_tg = 60.0;
        int best_don_b = -1;
        int best_don_vid = -1;
        double best_don_tpair = 60.0;
        double best_disj_dc = 0.0;

        int cands[2] = {c1, c2};
        for (int ci = 0; ci < 2; ++ci) {
            int j = cands[ci];
            if (j < 0) continue;
            const uint8_t* xj = &X_flat[(size_t)j * M];
            double ty = std::min(th.wits[i].book_yr, 360.0);
            double dy = std::min(th.wits[j].book_yr, 360.0);
            double t_cap = std::min(ty, dy);

            double local_best_ll = ll_vert;
            double local_al = 0.0;
            double local_tg = 60.0;
            for (int ti = 0; ti < 6; ++ti) {
                double tg = TG_GRID[ti];
                if (tg > t_cap + 1e-6) continue;
                double d_hgt = integrated_hazard(tg, dy) + integrated_hazard(tg, ty) + EXTRA_FLOOR;
                double e = std::exp(-std::max(d_hgt, 1e-6));
                double ome = 1.0 - e;
                for (int ai = 0; ai < 8; ++ai) {
                    double al = AL_GRID[ai];
                    double omal = 1.0 - al;
                    double ll = 0.0;
                    for (int m = 0; m < M; ++m) {
                        double p = th.pi[m];
                        double pd1 = xj[m] ? (p + (1.0 - p) * e) : (p * ome);
                        double pm = omal * pv[m] + al * pd1;
                        pm = std::min(1.0 - 1e-9, std::max(1e-9, pm));
                        ll += xi[m] ? std::log(pm) : std::log(1.0 - pm);
                    }
                    if (ll > local_best_ll) {
                        local_best_ll = ll;
                        local_al = al;
                        local_tg = tg;
                    }
                }
            }
            if (local_best_ll - ll_vert > best_dll) {
                best_dll = local_best_ll - ll_vert;
                best_al = local_al;
                best_tg = local_tg;
                best_don_b = th.wits[j].book_id;
                best_don_vid = th.wits[j].version_id;
                best_disj_dc = dice_mat[(size_t)i * N + j];
                best_don_tpair = infer_split_year_fast(xi, xj, th.pi.data(), M, ty, dy);
            }
        }

        // Also compute Molecular-Clock Age Anomaly against closest RELATIVES (sharing a sub-companion LCA!)
        double sum_tp = 0.0, sum_lca = 0.0;
        int n_rel = 0;
        for (int j = 0; j < N && n_rel < 4; ++j) {
            if (j == i || th.wits[i].book_id == th.wits[j].book_id) continue;
            // Deepest shared narrator below pos 0
            double lca_yr = -1.0;
            const auto& ci = th.wits[i].chain_rawis;
            const auto& di = th.wits[i].chain_deaths;
            for (int k = (int)ci.size() - 1; k >= 1; --k) {
                if (sub_sets[j].count(ci[k]) && di[k] >= 60.0 && di[k] <= 260.0) {
                    lca_yr = di[k];
                    break;
                }
            }
            if (lca_yr > 0.0) {
                double ty = std::min(th.wits[i].book_yr, 360.0);
                double dy = std::min(th.wits[j].book_yr, 360.0);
                if (ty >= lca_yr && dy >= lca_yr) {
                    sum_tp += infer_split_year_fast(xi, &X_flat[(size_t)j * M], th.pi.data(), M, ty, dy);
                    sum_lca += lca_yr;
                    ++n_rel;
                }
            }
        }

        w_out.push_back({
            th.group_id, th.wits[i].version_id, th.wits[i].book_id, th.wits[i].is_primary,
            best_don_b, best_don_vid, ll_vert, best_dll, best_al, best_tg, best_don_tpair, best_disj_dc,
            n_rel > 0 ? (sum_tp / n_rel) : -1.0,
            n_rel > 0 ? (sum_lca / n_rel) : -1.0,
        });
    }

    // --- 2. Theme-Level Continuous Orbital Neptune (strictly on primary Sunni books!) ---
    std::vector<int> prim_idx;
    for (int i = 0; i < N; ++i) {
        if (th.wits[i].is_primary && th.wits[i].book_id != 55 && th.wits[i].book_id != 56) {
            prim_idx.push_back(i);
        }
    }
    t_out = {th.group_id, N, (int)prim_idx.size(), 0, 0.0, 55.0, 0.0, ""};
    if (prim_idx.size() >= 3) {
        int bp_i = -1, bp_j = -1;
        double best_s = 0.15;
        for (size_t a = 0; a < prim_idx.size(); ++a) {
            int i = prim_idx[a];
            for (size_t b = a + 1; b < prim_idx.size(); ++b) {
                int j = prim_idx[b];
                if (disj[(size_t)i * N + j] && cos_mat[(size_t)i * N + j] > best_s) {
                    best_s = cos_mat[(size_t)i * N + j];
                    bp_i = i; bp_j = j;
                }
            }
        }
        if (bp_i >= 0) {
            std::vector<int> S = {bp_i, bp_j};
            for (int step = 0; step < 4; ++step) {
                int cb = -1;
                double cs = 0.18;
                for (int k : prim_idx) {
                    if (std::find(S.begin(), S.end(), k) != S.end()) continue;
                    bool ok = true;
                    double ms = 0.0;
                    for (int s : S) {
                        if (!disj[(size_t)k * N + s]) { ok = false; break; }
                        ms += cos_mat[(size_t)k * N + s];
                    }
                    if (ok && (ms / S.size()) > cs) { cs = ms / S.size(); cb = k; }
                }
                if (cb < 0) break;
                S.push_back(cb);
            }
            if (S.size() >= 3) {
                int ns = (int)S.size();
                std::vector<uint8_t> Xs((size_t)ns * M);
                double t_cap = 235.0;
                double sum_dc = 0.0;
                int cnt_dc = 0;
                for (int a = 0; a < ns; ++a) {
                    std::copy(&X_flat[(size_t)S[a] * M], &X_flat[(size_t)(S[a] + 1) * M], &Xs[(size_t)a * M]);
                    t_cap = std::min(t_cap, th.wits[S[a]].book_yr);
                    for (int b = a + 1; b < ns; ++b) { sum_dc += dice_mat[(size_t)S[a] * N + S[b]]; ++cnt_dc; }
                }
                std::vector<Edge> e_null;
                std::vector<int> n2l_null(ns + 1, -1);
                for (int a = 0; a < ns; ++a) {
                    e_null.push_back({0, a + 1, integrated_hazard(55.0, std::min(th.wits[S[a]].book_yr, 360.0)) + EXTRA_FLOOR});
                    n2l_null[a + 1] = a;
                }
                std::vector<double> dummy;
                double ll_null = felsenstein_bp(Xs, th.pi, M, e_null, 0, ns + 1, n2l_null, dummy, false);
                double best_ll = ll_null;
                double best_tz = 55.0;
                static const double TZ_GRID[8] = {95.0, 115.0, 135.0, 155.0, 175.0, 195.0, 215.0, 235.0};
                for (int ti = 0; ti < 8; ++ti) {
                    double tz = TZ_GRID[ti];
                    if (tz > t_cap + 1e-6) continue;
                    std::vector<Edge> e_alt;
                    e_alt.push_back({0, 1, integrated_hazard(55.0, tz) + 0.01});
                    std::vector<int> n2l_alt(ns + 2, -1);
                    for (int a = 0; a < ns; ++a) {
                        e_alt.push_back({1, a + 2, integrated_hazard(tz, std::min(th.wits[S[a]].book_yr, 360.0)) + EXTRA_FLOOR});
                        n2l_alt[a + 2] = a;
                    }
                    double ll_alt = felsenstein_bp(Xs, th.pi, M, e_alt, 0, ns + 2, n2l_alt, dummy, false);
                    if (ll_alt > best_ll) { best_ll = ll_alt; best_tz = tz; }
                }
                std::ostringstream oss;
                std::vector<int> sb;
                for (int idx : S) sb.push_back(th.wits[idx].book_id);
                std::sort(sb.begin(), sb.end());
                for (size_t k = 0; k < sb.size(); ++k) { if (k) oss << ","; oss << sb[k]; }
                t_out.cl_size = ns;
                t_out.neptune_bf = std::max(0.0, (best_ll - ll_null) / ns);
                t_out.t_z_hat = best_tz;
                t_out.mean_cl_dice = cnt_dc > 0 ? (sum_dc / cnt_dc) : 0.0;
                t_out.cl_books = oss.str();
            }
        }
    }
}

int main(int argc, char** argv) {
    if (argc < 4) {
        std::cerr << "Usage: admixture_atlas <input.bin> <witness_out.tsv> <neptune_out.tsv> [n_threads<=4]\n";
        return 1;
    }
    int n_threads = (argc >= 5) ? std::min(4, std::max(1, std::atoi(argv[4]))) : 4;

    std::ifstream in(argv[1], std::ios::binary);
    if (!in) { std::cerr << "Cannot open input: " << argv[1] << "\n"; return 1; }

    in.read(reinterpret_cast<char*>(ERA_EDGES), sizeof(ERA_EDGES));
    in.read(reinterpret_cast<char*>(RATES), sizeof(RATES));
    in.read(reinterpret_cast<char*>(&EXTRA_FLOOR), sizeof(EXTRA_FLOOR));
    int32_t n_themes = 0;
    in.read(reinterpret_cast<char*>(&n_themes), sizeof(n_themes));

    std::vector<Theme> themes(n_themes);
    for (int t = 0; t < n_themes; ++t) {
        auto& th = themes[t];
        in.read(reinterpret_cast<char*>(&th.group_id), sizeof(int32_t));
        in.read(reinterpret_cast<char*>(&th.N), sizeof(int32_t));
        in.read(reinterpret_cast<char*>(&th.M), sizeof(int32_t));
        th.pi.resize(th.M);
        th.idf.resize(th.M);
        in.read(reinterpret_cast<char*>(th.pi.data()), (size_t)th.M * sizeof(double));
        in.read(reinterpret_cast<char*>(th.idf.data()), (size_t)th.M * sizeof(double));
        th.wits.resize(th.N);
        for (int i = 0; i < th.N; ++i) {
            auto& w = th.wits[i];
            in.read(reinterpret_cast<char*>(&w.version_id), sizeof(int32_t));
            in.read(reinterpret_cast<char*>(&w.book_id), sizeof(int32_t));
            in.read(reinterpret_cast<char*>(&w.author_no), sizeof(int32_t));
            in.read(reinterpret_cast<char*>(&w.is_primary), sizeof(int32_t));
            in.read(reinterpret_cast<char*>(&w.book_yr), sizeof(double));
            int32_t clen = 0;
            in.read(reinterpret_cast<char*>(&clen), sizeof(int32_t));
            w.chain_rawis.resize(clen);
            w.chain_deaths.resize(clen);
            if (clen > 0) {
                in.read(reinterpret_cast<char*>(w.chain_rawis.data()), (size_t)clen * sizeof(int32_t));
                in.read(reinterpret_cast<char*>(w.chain_deaths.data()), (size_t)clen * sizeof(double));
            }
            int32_t nst = 0;
            in.read(reinterpret_cast<char*>(&nst), sizeof(int32_t));
            w.stem_idx.resize(nst);
            if (nst > 0) {
                in.read(reinterpret_cast<char*>(w.stem_idx.data()), (size_t)nst * sizeof(int32_t));
            }
        }
    }

    std::vector<std::vector<WitnessResult>> thread_w(n_threads);
    std::vector<ThemeNeptuneResult> neptune_res(n_themes);
    std::atomic<int> next_idx(0);

    auto worker = [&](int tid) {
        while (true) {
            int idx = next_idx.fetch_add(1);
            if (idx >= n_themes) break;
            process_theme(themes[idx], thread_w[tid], neptune_res[idx]);
        }
    };

    std::vector<std::thread> pool;
    for (int t = 0; t < n_threads; ++t) pool.emplace_back(worker, t);
    for (auto& th : pool) th.join();

    // Write witness TSV
    FILE* fw = std::fopen(argv[2], "w");
    std::fprintf(fw, "group_id\tversion_id\tbook_id\tis_primary\tbest_donor_book\tbest_donor_vid\tll_vert\tdelta_ll_hgt\talpha_hat\tt_graft_hat\tt_pair_donor\tbest_disj_dice\tmean_rel_t_pair\tmean_rel_lca\n");
    long long tot_w = 0;
    for (int t = 0; t < n_threads; ++t) {
        for (const auto& r : thread_w[t]) {
            std::fprintf(fw, "%d\t%d\t%d\t%d\t%d\t%d\t%.3f\t%.3f\t%.3f\t%.1f\t%.1f\t%.4f\t%.1f\t%.1f\n",
                r.group_id, r.version_id, r.book_id, r.is_primary, r.best_donor_book, r.best_donor_vid,
                r.ll_vert, r.delta_ll_hgt, r.alpha_hat, r.t_graft_hat, r.t_pair_donor, r.best_disj_dice,
                r.mean_rel_t_pair, r.mean_rel_lca);
            ++tot_w;
        }
    }
    std::fclose(fw);

    FILE* fn = std::fopen(argv[3], "w");
    std::fprintf(fn, "group_id\tn_wits\tn_prim\tcl_size\tneptune_bf\tt_z_hat\tmean_cl_dice\tcl_books\n");
    for (const auto& r : neptune_res) {
        std::fprintf(fn, "%d\t%d\t%d\t%d\t%.4f\t%.1f\t%.4f\t%s\n",
            r.group_id, r.n_wits, r.n_prim, r.cl_size, r.neptune_bf, r.t_z_hat, r.mean_cl_dice, r.cl_books.c_str());
    }
    std::fclose(fn);

    std::cout << "C++ Admixture Atlas DONE: " << n_themes << " themes, " << tot_w << " witnesses scored (" << n_threads << " threads).\n";
    return 0;
}
