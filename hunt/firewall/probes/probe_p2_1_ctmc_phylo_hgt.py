"""Pillar 1: Joint Probabilistic Generative CTMC Phylogeny, Horizontal Gene Transfer (Hadith-ClonalFrame),
Radiocarbon Split-Year Dating, and Continuous-Time Orbital Neptune Inference.

First-principles generative model:
  - Asymmetric binary Felsenstein-81 Continuous-Time Markov Chain (CTMC) on informative non-Quranic stems
    with empirically calibrated time-inhomogeneous cooling hazard lambda(t) (learned strictly on open split).
  - Exact two-pass upward-downward belief propagation on claimed isnad trees (zero MCMC variance).
  - Exact Horizontal Gene Transfer (HGT) admixture likelihood: vertical tree posterior vs horizontal donor
    grafting at inferred continuous split year t_graft in [60, 260] AH.
  - Radiocarbon split-year dating of:
      (1) Held-out real itibar pairs with known LCA death years (calibration validation)
      (2) Planted horizontal smugglers at k=0, 1, 2 hops of erosion
      (3) Musnad al-Rabi' Core vs Muwatta' (exact continuous grafting year & HGT Bayes Factor)
      (4) Cross-wall bridges: Pre-148 Ja'far/al-Baqir vs Late-Sunni Reverse (>285) vs Qum-Qayrawan al-Halabi!

All calibration strictly on 80% open itibar split & 50% open external splits.
"""
from __future__ import annotations

import json
import math
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import spearmanr, mannwhitneyu

from itibar.text.normalize import stem as ar_stem

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import MANDATORY_STOP, build_or_load_surprisal_model, word_surprisal
from hunt.firewall.lib.vault import CACHE_DIR


# ---------------------------------------------------------------------------
# 1. Time-Inhomogeneous Cooling Hazard Lambda(t) & Exact Binary Felsenstein-81 CTMC
# ---------------------------------------------------------------------------

ERA_EDGES = np.array([0.0, 100.0, 140.0, 160.0, 180.0, 200.0, 220.0, 400.0])


def integrated_hazard(t1: float, t2: float, rates: np.ndarray) -> float:
    """Integrate piecewise-constant mutation hazard lambda(t) from t1 to t2 (per decade units)."""
    a, b = (t1, t2) if t1 <= t2 else (t2, t1)
    if b <= a:
        return 0.0
    total = 0.0
    for k in range(len(rates)):
        lo = max(a, ERA_EDGES[k])
        hi = min(b, ERA_EDGES[k + 1])
        if hi > lo:
            total += rates[k] * ((hi - lo) / 20.0)  # rate per 20-year generation
    return float(total)


def pair_ctmc_loglik(x: np.ndarray, y: np.ndarray, pi: np.ndarray, d: float) -> float:
    """Exact joint log-likelihood log P(x, y | d) under reversible binary Felsenstein-81 CTMC.

    x, y: binary arrays of shape (M,)
    pi: stationary presence prob per site of shape (M,)
    d: total evolutionary distance between x and y (= Lambda(t*, t_x) + Lambda(t*, t_y))
    """
    e = math.exp(-max(d, 1e-6))
    one_m_e = 1.0 - e
    # Stationary root prob P(root=1) = pi, P(root=0) = 1 - pi
    # Reversible F81 joint probs:
    # P(1, 1) = pi * (pi + (1-pi)*e)
    # P(0, 0) = (1-pi) * ((1-pi) + pi*e)
    # P(1, 0) = P(0, 1) = pi * (1-pi) * (1-e)
    p11 = np.clip(pi * (pi + (1.0 - pi) * e), 1e-12, 1.0)
    p00 = np.clip((1.0 - pi) * ((1.0 - pi) + pi * e), 1e-12, 1.0)
    p10 = np.clip(pi * (1.0 - pi) * one_m_e, 1e-12, 1.0)

    both1 = (x == 1) & (y == 1)
    both0 = (x == 0) & (y == 0)
    diff = x != y
    ll = np.sum(np.log(p11[both1])) + np.sum(np.log(p00[both0])) + np.sum(np.log(p10[diff]))
    return float(ll)


def cond_ctmc_prob1(parent_p1: np.ndarray, pi: np.ndarray, d: float) -> np.ndarray:
    """Given P(ancestor=1) = parent_p1, return P(descendant=1) after distance d."""
    e = math.exp(-max(d, 1e-6))
    return np.clip(parent_p1 * (pi + (1.0 - pi) * e) + (1.0 - parent_p1) * (pi * (1.0 - e)), 1e-9, 1.0 - 1e-9)


def infer_split_year(
    x: np.ndarray,
    y: np.ndarray,
    pi: np.ndarray,
    t_x: float,
    t_y: float,
    rates: np.ndarray,
    extra_floor: float = 0.05,
    t_grid: np.ndarray | None = None,
) -> tuple[float, float, float]:
    """MLE split year t* <= min(t_x, t_y) maximizing exact F81 CTMC log-likelihood.

    Returns (t_hat, best_ll, best_d).
    """
    t_max = min(t_x, t_y, 260.0)
    if t_grid is None:
        t_grid = np.linspace(30.0, max(35.0, t_max), 47)
    else:
        t_grid = t_grid[t_grid <= t_max]
        if len(t_grid) == 0:
            t_grid = np.array([max(30.0, t_max)])

    best_t = float(t_grid[0])
    best_ll = -1e18
    best_d = 1.0
    for t_cand in t_grid:
        d = integrated_hazard(float(t_cand), t_x, rates) + integrated_hazard(float(t_cand), t_y, rates) + extra_floor
        ll = pair_ctmc_loglik(x, y, pi, d)
        if ll > best_ll:
            best_ll = ll
            best_t = float(t_cand)
            best_d = d
    return best_t, best_ll, best_d


# ---------------------------------------------------------------------------
# 2. Exact Vectorized Two-Pass Felsenstein Belief Propagation on General Trees
# ---------------------------------------------------------------------------

def felsenstein_tree_loglik_and_loo(
    X: np.ndarray,
    pi: np.ndarray,
    edges: list[tuple[int, int, float]],
    root: int,
    n_nodes: int,
    leaf_to_row: dict[int, int],
) -> tuple[float, dict[int, np.ndarray]]:
    """Exact O(N * M) upward-downward Felsenstein message passing on a rooted tree.

    Args:
      X: (N_leaves, M) binary matrix
      pi: (M,) site stationary probabilities
      edges: list of (parent_node, child_node, dist_d)
      root: root node id
      n_nodes: total nodes (internal + leaves)
      leaf_to_row: maps leaf node id -> row index in X

    Returns:
      total_ll: exact marginal log P(X | T)
      loo_p1: dict mapping leaf node id -> P(x_leaf = 1 | X_{-leaf}, T) of shape (M,)
    """
    M = X.shape[1]
    children: dict[int, list[tuple[int, float]]] = defaultdict(list)
    parent_of: dict[int, tuple[int, float]] = {}
    for u, v, d in edges:
        children[u].append((v, max(d, 1e-4)))
        parent_of[v] = (u, max(d, 1e-4))

    # Topological order via iterative DFS
    order = []
    stack = [root]
    while stack:
        u = stack.pop()
        order.append(u)
        for v, _ in children[u]:
            stack.append(v)

    # Upward pass: msg_up[u] has shape (2, M) = P(subtree_u | state_u = s), normalized per site to avoid underflow
    # edge_up[v] = message from v to its parent u: P(subtree_v | state_u = s)
    up = np.ones((n_nodes, 2, M), dtype=np.float64)
    edge_up = np.ones((n_nodes, 2, M), dtype=np.float64)
    log_scales = np.zeros(M, dtype=np.float64)

    for u in reversed(order):
        if u in leaf_to_row:
            row = X[leaf_to_row[u]]
            up[u, 0, :] = (1.0 - row)
            up[u, 1, :] = row
        else:
            acc = np.ones((2, M), dtype=np.float64)
            for v, d in children[u]:
                e = math.exp(-d)
                # Transition matrix T[s_parent, s_child]
                # T[0, 0] = (1-pi) + pi*e,  T[0, 1] = pi*(1-e)
                # T[1, 0] = (1-pi)*(1-e),   T[1, 1] = pi + (1-pi)*e
                m0 = ((1.0 - pi) + pi * e) * up[v, 0] + (pi * (1.0 - e)) * up[v, 1]
                m1 = ((1.0 - pi) * (1.0 - e)) * up[v, 0] + (pi + (1.0 - pi) * e) * up[v, 1]
                edge_up[v, 0] = m0
                edge_up[v, 1] = m1
                acc[0] *= m0
                acc[1] *= m1
            sc = np.maximum(acc[0] + acc[1], 1e-300)
            up[u] = acc / sc
            log_scales += np.log(sc)

    # Exact marginal log-likelihood at root
    root_marg = (1.0 - pi) * up[root, 0] + pi * up[root, 1]
    total_ll = float(np.sum(np.log(np.maximum(root_marg, 1e-300)) + log_scales))

    # Downward pass: out_msg[u] = P(X outside subtree_u, state_u = s) up to per-site constant
    out_msg = np.ones((n_nodes, 2, M), dtype=np.float64)
    out_msg[root, 0] = 1.0 - pi
    out_msg[root, 1] = pi

    for u in order:
        ch = children[u]
        if not ch:
            continue
        k = len(ch)
        # Prefix-suffix products of edge_up messages from children so we never divide by zero!
        pref = np.ones((k + 1, 2, M), dtype=np.float64)
        suff = np.ones((k + 1, 2, M), dtype=np.float64)
        for i in range(k):
            v, _ = ch[i]
            pref[i + 1] = pref[i] * edge_up[v]
            sc = np.maximum(pref[i + 1, 0] + pref[i + 1, 1], 1e-300)
            pref[i + 1] /= sc
        for i in range(k - 1, -1, -1):
            v, _ = ch[i]
            suff[i] = suff[i + 1] * edge_up[v]
            sc = np.maximum(suff[i, 0] + suff[i, 1], 1e-300)
            suff[i] /= sc

        for i, (v, d) in enumerate(ch):
            # Belief at u excluding child v
            bel_u = out_msg[u] * pref[i] * suff[i + 1]
            # Propagate forward down edge u -> v: sum_{s_u} bel_u[s_u] * T[s_u, s_v]
            e = math.exp(-d)
            o0 = bel_u[0] * ((1.0 - pi) + pi * e) + bel_u[1] * ((1.0 - pi) * (1.0 - e))
            o1 = bel_u[0] * (pi * (1.0 - e)) + bel_u[1] * (pi + (1.0 - pi) * e)
            sc = np.maximum(o0 + o1, 1e-300)
            out_msg[v, 0] = o0 / sc
            out_msg[v, 1] = o1 / sc

    loo_p1 = {}
    for leaf_id in leaf_to_row:
        p1 = out_msg[leaf_id, 1] / np.maximum(out_msg[leaf_id, 0] + out_msg[leaf_id, 1], 1e-300)
        loo_p1[leaf_id] = np.clip(p1, 1e-6, 1.0 - 1e-6)
    return total_ll, loo_p1


def build_isnad_tree_for_witnesses(
    witness_chains: list[list[int]],
    witness_book_years: list[float],
    rawi_death: dict[int, float],
    rates: np.ndarray,
    extra_leaf_floor: float = 0.04,
) -> tuple[list[tuple[int, int, float]], int, int, dict[int, int]]:
    """Construct a rooted phylogenetic tree from claimed isnad chains (root = Prophet/Companion top).

    Each chain is ordered [earliest_ancestor, ..., latest_transmitter] (top-down).
    Shared prefixes merge into shared internal nodes; leaves attach to their final transmitter.
    """
    # Map prefix tuple -> (node_id, node_time)
    root = 0
    # Estimate root time from earliest narrator death years (typically Companion ~55 AH)
    top_years = []
    for ch in witness_chains:
        if ch:
            dy = rawi_death.get(ch[0])
            if dy and 15 <= dy <= 130:
                top_years.append(dy)
    root_t = float(np.median(top_years) - 10.0) if top_years else 45.0
    root_t = max(20.0, min(root_t, 90.0))

    prefix_to_node: dict[tuple[int, ...], tuple[int, float]] = {(): (root, root_t)}
    edges: list[tuple[int, int, float]] = []
    next_id = 1
    leaf_to_row: dict[int, int] = {}

    for row_i, (ch, book_yr) in enumerate(zip(witness_chains, witness_book_years)):
        cur_node = root
        cur_t = root_t
        pref: tuple[int, ...] = ()
        for rid in ch:
            pref = pref + (rid,)
            if pref in prefix_to_node:
                cur_node, cur_t = prefix_to_node[pref]
            else:
                dy = rawi_death.get(rid)
                if dy is None or dy <= cur_t:
                    nxt_t = min(cur_t + 22.0, book_yr)
                else:
                    nxt_t = min(float(dy), book_yr)
                nxt_node = next_id
                next_id += 1
                d = integrated_hazard(cur_t, nxt_t, rates) + 0.015  # tiny per-hop baseline
                edges.append((cur_node, nxt_node, d))
                prefix_to_node[pref] = (nxt_node, nxt_t)
                cur_node, cur_t = nxt_node, nxt_t

        # Attach witness leaf
        leaf_id = next_id
        next_id += 1
        end_t = max(cur_t, min(float(book_yr), 380.0))
        d_leaf = integrated_hazard(cur_t, end_t, rates) + extra_leaf_floor
        edges.append((cur_node, leaf_id, d_leaf))
        leaf_to_row[leaf_id] = row_i

    return edges, root, next_id, leaf_to_row


# ---------------------------------------------------------------------------
# 3. Stem/Vocabulary Utilities & Calibration of Cooling Hazard lambda(t)
# ---------------------------------------------------------------------------

def extract_content_stems(toks: list[str], qmask, model: dict, min_bits: float = 2.5) -> set[str]:
    out = set()
    n = len(toks)
    for i in range(n):
        if qmask is not None and i < len(qmask) and qmask[i]:
            continue
        w = toks[i]
        if len(w) <= 1 or w in MANDATORY_STOP:
            continue
        if word_surprisal(w, model) >= min_bits:
            st = ar_stem(w)
            if len(st) >= 2:
                out.add(st)
    return out


def site_prior_pi(stem_w: str, stem_df: dict[str, int], n_themes: int) -> float:
    """Calibrated background convergence probability pi_w for a content stem inside a theme.

    Because witnesses share the same topic/saying, background convergence is higher than corpus-wide DF,
    scaled monotonically with global stem rarity (clamped to [0.025, 0.35]).
    """
    df = stem_df.get(stem_w, 1)
    # Empirical topic-conditional convergence prior
    p = 0.02 + 0.30 * math.pow((df + 1.0) / (n_themes + 10.0), 0.38)
    return float(min(0.35, max(0.025, p)))


def calibrate_cooling_rates(con, model: dict, rawi_death: dict[int, float]) -> tuple[np.ndarray, float, dict[str, int], int, dict]:
    """Fit piecewise-constant cooling rates lambda(t) strictly on open-split real itibar pairs."""
    print("\n=== Step 1: Calibrating CTMC Cooling Hazard lambda(t) on Open Split ===")
    t0 = time.time()

    # Build stem DF across open themes
    stem_df = Counter()
    wb = model["word_bits"]
    wdf = model["word_df"]
    n_themes = model["n_themes"]
    for w, c in wdf.items():
        if wb.get(w, 0.0) >= 2.5:
            st = ar_stem(w)
            if len(st) >= 2:
                stem_df[st] += c

    # Sample open multi-witness themes with clear chains for exact pairwise LCA calibration
    df = con.execute(
        """
        WITH good_themes AS (
            SELECT group_id
            FROM texts_open
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 12 AND 55 AND book_id NOT IN (55, 56)
            GROUP BY group_id
            HAVING COUNT(DISTINCT book_id) >= 4
            ORDER BY hash(group_id)
            LIMIT 900
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran, b.year AS book_yr,
                   t.chains[1] AS sanad_id
            FROM texts_open t
            JOIN good_themes g ON t.group_id = g.group_id
            JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 12 AND 55
              AND t.book_id NOT IN (55, 56) AND b.year IS NOT NULL AND b.year <= 380
              AND len(t.chains) >= 1
        ),
        c_rawis AS (
            SELECT st.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM sub_t st
            JOIN sanad_rawis sr ON st.sanad_id = sr.sanad_id
            GROUP BY st.version_id
        )
        SELECT st.group_id, st.version_id, st.book_id, st.book_yr, st.tok_cmp, st.tok_quran, cr.rawis_topdown
        FROM sub_t st
        JOIN c_rawis cr ON st.version_id = cr.version_id
        """
    ).fetchdf()

    # Collect (x_vec, y_vec, pi_vec, t_lca, t_x, t_y) pairs split 70/30 by theme into train/val
    train_pairs = []
    val_pairs = []

    for gid, grp in df.groupby("group_id"):
        rows = list(grp.itertuples(index=False))
        if len(rows) < 4:
            continue
        # Cap per theme at 18 witnesses (distinct books first)
        seen_b = set()
        kept = []
        for r in rows:
            if r.book_id not in seen_b:
                seen_b.add(r.book_id)
                kept.append(r)
            if len(kept) >= 16:
                break
        if len(kept) < 4:
            continue

        stems_list = [extract_content_stems(r.tok_cmp, r.tok_quran, model) for r in kept]
        vocab = sorted({w for s in stems_list for w in s})
        if len(vocab) < 8:
            continue
        v_idx = {w: i for i, w in enumerate(vocab)}
        pi = np.array([site_prior_pi(w, stem_df, n_themes) for w in vocab], dtype=np.float64)
        X = np.zeros((len(kept), len(vocab)), dtype=np.int8)
        for i, s in enumerate(stems_list):
            for w in s:
                X[i, v_idx[w]] = 1

        chains = [list(r.rawis_topdown) for r in kept]
        is_val = (int(gid) % 10) >= 7
        bucket = val_pairs if is_val else train_pairs

        # Sample up to 15 pairs per theme covering diverse LCA death years
        n_k = len(kept)
        added = 0
        for i in range(n_k):
            for j in range(i + 1, n_k):
                if kept[i].book_id == kept[j].book_id:
                    continue
                # Find lowest common ancestor (deepest shared narrator in top-down chain)
                set_j = set(chains[j])
                lca_yr = None
                for rid in reversed(chains[i]):
                    if rid in set_j:
                        dy = rawi_death.get(rid)
                        if dy is not None and 30 <= dy <= 280:
                            lca_yr = float(dy)
                            break
                if lca_yr is None:
                    continue
                t_x = float(min(kept[i].book_yr, 360))
                t_y = float(min(kept[j].book_yr, 360))
                if t_x < lca_yr or t_y < lca_yr:
                    continue
                bucket.append((X[i], X[j], pi, lca_yr, t_x, t_y, int(gid)))
                added += 1
                if added >= 14:
                    break
            if added >= 14:
                break

    print(f"Collected {len(train_pairs):,} train pairs & {len(val_pairs):,} held-out open val pairs in {time.time()-t0:.1f}s")

    # Pre-compute segment durations per pair for ultra-fast L-BFGS optimization!
    def seg_durations(t_lca: float, t_x: float, t_y: float) -> np.ndarray:
        seg = np.zeros(len(ERA_EDGES) - 1, dtype=np.float64)
        for end_t in (t_x, t_y):
            for k in range(len(seg)):
                lo = max(t_lca, ERA_EDGES[k])
                hi = min(end_t, ERA_EDGES[k + 1])
                if hi > lo:
                    seg[k] += (hi - lo) / 20.0
        return seg

    train_segs = np.array([seg_durations(p[3], p[4], p[5]) for p in train_pairs])

    # Vectorize pair log-likelihood by pre-packing counts? Even faster: sum over train_pairs directly (only ~5k pairs)
    # Parameterize rates = exp(theta[:7]) + floor, extra_floor = exp(theta[7])
    def neg_ll(theta: np.ndarray) -> float:
        rates = np.exp(np.clip(theta[:7], -6.0, 2.0))
        floor = float(np.exp(np.clip(theta[7], -5.0, 0.5)))
        ds = train_segs @ rates + floor
        total = 0.0
        # Slight smoothness regularization on adjacent era rates
        reg = 2.0 * float(np.sum(np.diff(theta[:7]) ** 2))
        for idx, (x, y, pi, _, _, _, _) in enumerate(train_pairs):
            total -= pair_ctmc_loglik(x, y, pi, float(ds[idx]))
        return total / len(train_pairs) + 0.01 * reg

    # Subsample 2,500 train pairs for crisp fast L-BFGS convergence
    rng = np.random.default_rng(42)
    if len(train_pairs) > 2500:
        idx_sub = rng.choice(len(train_pairs), 2500, replace=False)
        train_pairs_opt = [train_pairs[i] for i in idx_sub]
        train_segs_opt = train_segs[idx_sub]
    else:
        train_pairs_opt = train_pairs
        train_segs_opt = train_segs

    def neg_ll_sub(theta: np.ndarray) -> float:
        rates = np.exp(np.clip(theta[:7], -6.0, 2.0))
        floor = float(np.exp(np.clip(theta[7], -5.0, 0.5)))
        ds = train_segs_opt @ rates + floor
        total = 0.0
        for idx, (x, y, pi, _, _, _, _) in enumerate(train_pairs_opt):
            total -= pair_ctmc_loglik(x, y, pi, float(ds[idx]))
        reg = 0.05 * float(np.sum(np.diff(theta[:7]) ** 2))
        return total / len(train_pairs_opt) + reg

    init_theta = np.log(np.array([0.35, 0.28, 0.20, 0.14, 0.08, 0.03, 0.015, 0.08]))
    res = minimize(neg_ll_sub, init_theta, method="L-BFGS-B", options={"maxiter": 60})
    rates = np.exp(np.clip(res.x[:7], -6.0, 2.0))
    extra_floor = float(np.exp(np.clip(res.x[7], -5.0, 0.5)))

    print("Learned CTMC Cooling Hazard lambda(t) (evolutionary units per 20-yr generation):")
    for k in range(len(rates)):
        p_loss = 1.0 - math.exp(-rates[k])
        print(f"  Era [{int(ERA_EDGES[k]):3d}, {int(ERA_EDGES[k+1]):3d}) AH: lambda = {rates[k]:.4f}  (1-gen retention loss ~ {100*p_loss:.1f}%)")
    print(f"  Baseline leaf floor d0 = {extra_floor:.4f}")

    # Validate radiocarbon dating strictly on held-out val_pairs (unseen themes!)
    true_ts, pred_ts, val_gids = [], [], []
    t_grid = np.linspace(30.0, 260.0, 47)
    for x, y, pi, t_lca, t_x, t_y, gid in val_pairs[:1800]:
        t_hat, _, _ = infer_split_year(x, y, pi, t_x, t_y, rates, extra_floor, t_grid)
        true_ts.append(t_lca)
        pred_ts.append(t_hat)
        val_gids.append(gid)

    true_arr = np.array(true_ts)
    pred_arr = np.array(pred_ts)
    rho, pval = spearmanr(true_arr, pred_arr)
    mae = float(np.mean(np.abs(true_arr - pred_arr)))
    med_ae = float(np.median(np.abs(true_arr - pred_arr)))
    # Check mean inferred t_hat by true LCA era bin
    era_bins = [(50, 100), (100, 140), (140, 180), (180, 220), (220, 270)]
    bin_stats = {}
    print(f"\nHeld-Out Open Radiocarbon Clock Validation (n={len(true_arr):,} pairs across {len(set(val_gids))} unseen themes):")
    print(f"  Spearman rho(true_LCA, text_inferred_t*) = {rho:+.4f} (p={pval:.2e}), MAE = {mae:.1f} yrs, MedAE = {med_ae:.1f} yrs")
    for lo, hi in era_bins:
        m = (true_arr >= lo) & (true_arr < hi)
        if m.sum() >= 10:
            print(f"    True LCA [{lo:3d}-{hi:3d}) AH (n={m.sum():4d}): mean inferred t* = {pred_arr[m].mean():5.1f} AH (median {np.median(pred_arr[m]):5.1f})")
            bin_stats[f"{lo}-{hi}"] = {"n": int(m.sum()), "mean_t_hat": round(float(pred_arr[m].mean()), 1), "med_t_hat": round(float(np.median(pred_arr[m])), 1)}

    val_summary = {
        "n_val_pairs": int(len(true_arr)),
        "n_val_themes": int(len(set(val_gids))),
        "spearman_rho": round(float(rho), 4),
        "mae_years": round(mae, 1),
        "med_ae_years": round(med_ae, 1),
        "era_bins": bin_stats,
    }
    return rates, extra_floor, dict(stem_df), n_themes, val_summary


# ---------------------------------------------------------------------------
# 4. Joint Tree + HGT (Hadith-ClonalFrame) on Musnad al-Rabi' & Planted Smugglers
# ---------------------------------------------------------------------------

def run_hgt_rabi_and_smugglers(
    con,
    model: dict,
    rawi_death: dict[int, float],
    rates: np.ndarray,
    extra_floor: float,
    stem_df: dict[str, int],
    n_themes: int,
) -> dict:
    """Run exact two-pass Felsenstein HGT inference on:
      (a) Musnad al-Rabi' Core (no <= 750) vs Muwatta' (Yahya + Abu Mus'ab)
      (b) Negative control: Basran al-Tayalisi (d. 204, book 26) vs Muwatta'
      (c) Planted horizontal smugglers (k = 0, 1, 2 simulated oral hops from Muwatta')
    """
    print("\n=== Step 2: Exact Two-Pass Felsenstein HGT (Hadith-ClonalFrame) on Musnad al-Rabi' & Controls ===")
    # Load all open themes containing Musnad al-Rabi' (56) and Muwatta' (10, 11) + other Sunni witnesses
    df = con.execute(
        """
        WITH target_themes AS (
            SELECT DISTINCT group_id
            FROM texts_open
            WHERE kind = 'full' AND book_id = 56
            INTERSECT
            SELECT DISTINCT group_id
            FROM texts_open
            WHERE kind = 'full' AND book_id IN (8, 26)
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, t.no_inbook AS hadith_no, t.tok_cmp, t.tok_quran,
                   CASE WHEN t.book_id = 56 THEN 220 ELSE b.year END AS book_yr,
                   CASE WHEN len(t.chains) >= 1 THEN t.chains[1] ELSE NULL END AS sanad_id
            FROM texts_open t
            JOIN target_themes g ON t.group_id = g.group_id
            JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) >= 8
              AND (t.book_id = 56 OR (b.year IS NOT NULL AND b.year <= 380))
        ),
        c_rawis AS (
            SELECT st.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM sub_t st
            JOIN sanad_rawis sr ON st.sanad_id = sr.sanad_id
            WHERE st.sanad_id IS NOT NULL
            GROUP BY st.version_id
        )
        SELECT st.group_id, st.version_id, st.book_id, st.hadith_no, st.book_yr, st.tok_cmp, st.tok_quran, cr.rawis_topdown
        FROM sub_t st
        LEFT JOIN c_rawis cr ON st.version_id = cr.version_id
        """
    ).fetchdf()

    rabi_results = []
    tayalisi_results = []
    planted_h0_results = []  # k=0 verbatim copy
    planted_h2_results = []  # k=2 oral erosion (~18% stem flip)
    rng = np.random.default_rng(123)
    alpha_grid = np.linspace(0.0, 0.98, 20)
    t_graft_grid = np.array([93.0, 120.0, 145.0, 165.0, 185.0, 205.0, 225.0, 245.0])

    for gid, grp in df.groupby("group_id"):
        rows = list(grp.itertuples(index=False))
        def _parse_no(v):
            try:
                return int(str(v).strip())
            except Exception:
                return 0
        rabi_rows = [r for r in rows if r.book_id == 56 and _parse_no(r.hadith_no) <= 750]
        muw_rows = [r for r in rows if r.book_id in (8, 26)]
        other_rows = [r for r in rows if r.book_id not in (8, 26, 56)]
        if not rabi_rows or not muw_rows or len(other_rows) < 2:
            continue

        # Keep up to 16 distinct non-Rabi witnesses + 1 Muwatta' + 1 Rabi'
        seen_b = set()
        kept = [muw_rows[0]]
        seen_b.add(muw_rows[0].book_id)
        for r in other_rows:
            if r.book_id not in seen_b and r.rawis_topdown is not None:
                seen_b.add(r.book_id)
                kept.append(r)
            if len(kept) >= 16:
                break
        rabi_r = rabi_rows[0]
        kept.append(rabi_r)
        rabi_idx = len(kept) - 1
        muw_idx = 0

        stems_list = [extract_content_stems(r.tok_cmp, r.tok_quran, model) for r in kept]
        vocab = sorted({w for s in stems_list for w in s})
        if len(vocab) < 8:
            continue
        v_idx = {w: i for i, w in enumerate(vocab)}
        pi = np.array([site_prior_pi(w, stem_df, n_themes) for w in vocab], dtype=np.float64)
        X = np.zeros((len(kept), len(vocab)), dtype=np.int8)
        for i, s in enumerate(stems_list):
            for w in s:
                X[i, v_idx[w]] = 1

        chains = [list(r.rawis_topdown) if r.rawis_topdown is not None else [] for r in kept]
        book_yrs = [float(r.book_yr) if r.book_yr is not None else 250.0 for r in kept]

        edges, root, n_nodes, leaf_to_row = build_isnad_tree_for_witnesses(
            chains, book_yrs, rawi_death, rates, extra_floor
        )
        row_to_leaf = {row_i: lid for lid, row_i in leaf_to_row.items()}
        _, loo_p1 = felsenstein_tree_loglik_and_loo(X, pi, edges, root, n_nodes, leaf_to_row)

        def score_hgt(target_x: np.ndarray, p_vert1: np.ndarray, donor_x: np.ndarray, donor_yr: float, target_yr: float):
            ll_vert = float(np.sum(np.where(target_x == 1, np.log(p_vert1), np.log(1.0 - p_vert1))))
            best_ll = ll_vert
            best_alpha = 0.0
            best_tg = 93.0
            for tg in t_graft_grid:
                if tg > min(donor_yr, target_yr):
                    continue
                d_hgt = integrated_hazard(tg, donor_yr, rates) + integrated_hazard(tg, target_yr, rates) + extra_floor
                p_don1 = cond_ctmc_prob1(donor_x.astype(np.float64), pi, d_hgt)
                for alpha in alpha_grid[1:]:
                    p_mix1 = (1.0 - alpha) * p_vert1 + alpha * p_don1
                    ll = float(np.sum(np.where(target_x == 1, np.log(p_mix1), np.log(1.0 - p_mix1))))
                    if ll > best_ll:
                        best_ll = ll
                        best_alpha = float(alpha)
                        best_tg = float(tg)
            # Also direct pairwise radiocarbon split year between target & Muwatta'
            t_pair, _, _ = infer_split_year(target_x, donor_x, pi, target_yr, donor_yr, rates, extra_floor)
            return {
                "gid": int(gid),
                "delta_ll": round(best_ll - ll_vert, 3),
                "alpha_hat": round(best_alpha, 3),
                "t_graft_hat": round(best_tg, 1),
                "t_pair_hat": round(t_pair, 1),
            }

        # 1) Score Musnad al-Rabi' Core against Muwatta'
        p_vert_rabi = loo_p1[row_to_leaf[rabi_idx]]
        rabi_res = score_hgt(X[rabi_idx], p_vert_rabi, X[muw_idx], 179.0, 220.0)
        rabi_results.append(rabi_res)

        # 2) Score Basran al-Tayalisi (book 29) if present in this exact theme (and not via Malik=6659!)
        for idx_k, r in enumerate(kept):
            if r.book_id == 29 and idx_k not in (muw_idx, rabi_idx):
                if 6659 not in chains[idx_k]:
                    p_vert_tay = loo_p1[row_to_leaf[idx_k]]
                    tayalisi_results.append(score_hgt(X[idx_k], p_vert_tay, X[muw_idx], 179.0, 204.0))
                break

        # 3) Planted horizontal smugglers on Rabi's chain (k=0 verbatim and k=2 eroded ~20% drop)
        planted_h0_results.append(score_hgt(X[muw_idx], p_vert_rabi, X[muw_idx], 179.0, 220.0))
        x_eroded = X[muw_idx].copy()
        ones = np.where(x_eroded == 1)[0]
        zeros = np.where(x_eroded == 0)[0]
        # 2 hops of pre-160 oral erosion: ~20% drops + proportional insertions
        n_drop = max(1, int(0.20 * len(ones)))
        if len(ones) > n_drop:
            x_eroded[rng.choice(ones, n_drop, replace=False)] = 0
        if len(zeros) > 0:
            n_add = min(len(zeros), max(1, int(0.08 * len(ones))))
            x_eroded[rng.choice(zeros, n_add, replace=False)] = 1
        planted_h2_results.append(score_hgt(x_eroded, p_vert_rabi, X[muw_idx], 179.0, 220.0))

    def summarize(label: str, res_list: list[dict]) -> dict:
        df_r = pd.DataFrame(res_list)
        if df_r.empty:
            return {}
        d_ll = df_r["delta_ll"].values
        tot_bf = float(np.sum(d_ll))
        pct_gt2 = float(100.0 * np.mean(d_ll >= 2.0))
        pct_gt5 = float(100.0 * np.mean(d_ll >= 5.0))
        med_alpha = float(np.median(df_r["alpha_hat"]))
        mean_alpha = float(np.mean(df_r["alpha_hat"]))
        hgt_sub = df_r[df_r["delta_ll"] >= 2.0]
        med_tg = float(np.median(hgt_sub["t_graft_hat"])) if len(hgt_sub) > 0 else float("nan")
        med_tpair = float(np.median(df_r["t_pair_hat"]))
        mean_tpair = float(np.mean(df_r["t_pair_hat"]))
        print(
            f"  {label:32s} n={len(df_r):3d} | sum(dLL)={tot_bf:+8.1f} | dLL>=2: {pct_gt2:5.1f}% | dLL>=5: {pct_gt5:5.1f}% "
            f"| mean_alpha={mean_alpha:.2f} | med_t_graft(HGT)={med_tg:5.1f} | med_t_pair={med_tpair:5.1f} (mean {mean_tpair:5.1f})"
        )
        return {
            "n": int(len(df_r)),
            "sum_delta_ll": round(tot_bf, 1),
            "pct_dll_ge2": round(pct_gt2, 1),
            "pct_dll_ge5": round(pct_gt5, 1),
            "mean_alpha": round(mean_alpha, 3),
            "med_t_graft_hgt": round(med_tg, 1) if not math.isnan(med_tg) else None,
            "med_t_pair": round(med_tpair, 1),
            "mean_t_pair": round(mean_tpair, 1),
        }

    s_rabi = summarize("Musnad al-Rabi' Core (no<=750)", rabi_results)
    s_tay = summarize("Control: Basran al-Tayalisi", tayalisi_results)
    s_p0 = summarize("Planted Smuggler (k=0 hops)", planted_h0_results)
    s_p2 = summarize("Planted Smuggler (k=2 oral)", planted_h2_results)

    # Save per-theme Rabi' HGT posteriors
    pd.DataFrame(rabi_results).to_parquet(CACHE_DIR / "p2_ctmc_rabi_hgt_open.parquet", index=False)

    # AUC separating planted k=2 oral smuggler from real Basran al-Tayalisi
    from sklearn.metrics import roc_auc_score
    if tayalisi_results and planted_h2_results:
        y_true = [0] * len(tayalisi_results) + [1] * len(planted_h2_results)
        y_score = [r["delta_ll"] for r in tayalisi_results] + [r["delta_ll"] for r in planted_h2_results]
        auc_k2 = float(roc_auc_score(y_true, y_score))
        y_score0 = [r["delta_ll"] for r in tayalisi_results] + [r["delta_ll"] for r in planted_h0_results]
        auc_k0 = float(roc_auc_score(y_true, y_score0))
        print(f"  HGT Detector Validation AUC (vs Basran control): k=0 verbatim = {auc_k0:.4f}, k=2 oral-eroded = {auc_k2:.4f}")
    else:
        auc_k0 = auc_k2 = float("nan")

    return {
        "rabi_core": s_rabi,
        "tayalisi_ctrl": s_tay,
        "planted_k0": s_p0,
        "planted_k2": s_p2,
        "hgt_auc_k0": round(auc_k0, 4),
        "hgt_auc_k2": round(auc_k2, 4),
    }


# ---------------------------------------------------------------------------
# 5. Radiocarbon Split-Year Dating of Cross-Wall Shi'i / Isma'ili / Sunni Bridges!
# ---------------------------------------------------------------------------

def run_cross_wall_radiocarbon_dating(
    con,
    model: dict,
    rates: np.ndarray,
    extra_floor: float,
    stem_df: dict[str, int],
    n_themes: int,
) -> dict:
    """Point the Sunni-calibrated CTMC molecular clock at cross-sectarian bridges (open splits only!):
      1. Early Sunni (<=285 AH) Ja'far/al-Baqir <-> Imami (expected: OLD, pre-148 AH!)
      2. Early Sunni (<=285 AH) non-Ahl-al-Bayt <-> Imami
      3. Late Sunni (>285 AH, absent in early Sunni) <-> Imami (expected: YOUNG, post-freeze reverse uptake!)
      4. Qum (al-Kafi) <-> Qayrawan (al-Idah / Da'a'im) via al-Halabi / Zurara (d. ~148 AH)
         -> Tests whether Kufan Shi'i written usul look YOUNGER (earlier freeze!) than Sunni 148 AH!
    """
    print("\n=== Step 3: Radiocarbon Split-Year Dating of Cross-Wall Bridges (Open Splits Only) ===")
    ext_df = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext_open = ext_df[~ext_df["is_holdout"]].set_index(["book_key", "report_idx"])

    # Load open ext x itibar matches and ext x ext matches
    m_it = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    m_ee = pd.read_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet")

    # Fetch matched itibar versions + death years + whether Ja'far (2163) / al-Baqir (7187) in chain
    vids = sorted(set(m_it["best_vid"].astype(int).tolist()))
    if not vids:
        return {}
    con.register("vids_tbl", pd.DataFrame({"version_id": vids}))
    it_meta = con.execute(
        """
        WITH earliest AS (
            SELECT t.group_id, MIN(b.year) AS earliest_sunni_yr
            FROM texts_open t JOIN books b ON t.book_id = b.book_id
            WHERE t.book_id NOT IN (55, 56) AND b.year IS NOT NULL
            GROUP BY t.group_id
        ),
        jafar_v AS (
            SELECT t.version_id,
                   MAX(CASE WHEN sr.rawi_id IN (2163, 7187) THEN 1 ELSE 0 END) AS has_jafar_baqir
            FROM texts_open t
            JOIN vids_tbl v ON t.version_id = v.version_id
            JOIN sanad_rawis sr ON sr.sanad_id = t.chains[1]
            WHERE len(t.chains) >= 1
            GROUP BY t.version_id
        )
        SELECT t.version_id, t.group_id, t.book_id, b.year AS book_yr, t.tok_cmp, t.tok_quran,
               e.earliest_sunni_yr, COALESCE(j.has_jafar_baqir, 0) AS has_jafar_baqir
        FROM texts_open t
        JOIN vids_tbl v ON t.version_id = v.version_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN earliest e ON t.group_id = e.group_id
        LEFT JOIN jafar_v j ON t.version_id = j.version_id
        """
    ).fetchdf().set_index("version_id")

    def date_stem_pair(st_a: set[str], st_b: set[str], t_a: float, t_b: float) -> float | None:
        vocab = sorted(st_a | st_b)
        if len(vocab) < 6:
            return None
        pi = np.array([site_prior_pi(w, stem_df, n_themes) for w in vocab], dtype=np.float64)
        xa = np.array([1 if w in st_a else 0 for w in vocab], dtype=np.int8)
        xb = np.array([1 if w in st_b else 0 for w in vocab], dtype=np.int8)
        t_hat, _, _ = infer_split_year(xa, xb, pi, t_a, t_b, rates, extra_floor)
        return t_hat

    buckets: dict[str, list[float]] = defaultdict(list)

    # 1-3: Imami <-> Sunni matches
    imami_keys = {"kafi", "faqih", "mahasin", "basair", "qurb"}
    sub_im = m_it[m_it["ext_book"].isin(imami_keys) & (~m_it["best_book_id"].isin([55, 56]))]
    for row in sub_im.itertuples(index=False):
        vid = int(row.best_vid)
        if vid not in it_meta.index:
            continue
        im_r = it_meta.loc[vid]
        key = (row.ext_book, int(row.ext_idx))
        if key not in ext_open.index:
            continue
        er = ext_open.loc[key]
        st_ext = extract_content_stems(list(er.non_quran_tokens), None, model)
        st_it = extract_content_stems(list(im_r.tok_cmp), im_r.tok_quran, model)
        t_hat = date_stem_pair(st_ext, st_it, float(er.death_ah), float(im_r.book_yr or 300.0))
        if t_hat is None:
            continue
        early_yr = float(im_r.earliest_sunni_yr or 999.0)
        bk_yr = float(im_r.book_yr or 999.0)
        if bk_yr <= 285 and int(im_r.has_jafar_baqir) == 1:
            buckets["Early Sunni (<=285) via Ja'far/al-Baqir <-> Imami"].append(t_hat)
        elif bk_yr <= 285:
            buckets["Early Sunni (<=285) non-Ahl-al-Bayt <-> Imami"].append(t_hat)
        elif early_yr > 285 and bk_yr > 285:
            buckets["Late Sunni (>285, zero early Sunni) <-> Imami"].append(t_hat)

    # 4: Qum (al-Kafi) <-> Qayrawan (Idah & Da'a'im)
    qum_qay = m_ee[
        ((m_ee["src_book"] == "kafi") & (m_ee["tgt_book"].isin(["idah", "dacaim"])))
        | ((m_ee["tgt_book"] == "kafi") & (m_ee["src_book"].isin(["idah", "dacaim"])))
    ]
    for row in qum_qay.itertuples(index=False):
        ka = (row.src_book, int(row.src_idx))
        kb = (row.tgt_book, int(row.tgt_idx))
        if ka not in ext_open.index or kb not in ext_open.index:
            continue
        ra = ext_open.loc[ka]
        rb = ext_open.loc[kb]
        st_a = extract_content_stems(list(ra.non_quran_tokens), None, model)
        st_b = extract_content_stems(list(rb.non_quran_tokens), None, model)
        t_hat = date_stem_pair(st_a, st_b, float(ra.death_ah), float(rb.death_ah))
        if t_hat is not None:
            if "idah" in (row.src_book, row.tgt_book):
                buckets["Qum (al-Kafi 329) <-> Qayrawan (al-Idah 363)"].append(t_hat)
            else:
                buckets["Qum (al-Kafi 329) <-> Qayrawan (Da'a'im 363)"].append(t_hat)

    # 5: Zaydi Amali Ahmad (247) <-> Sunni (<=285)
    sub_z = m_it[(m_it["ext_book"] == "amali_ahmad") & (~m_it["best_book_id"].isin([55, 56]))]
    for row in sub_z.itertuples(index=False):
        vid = int(row.best_vid)
        if vid not in it_meta.index:
            continue
        im_r = it_meta.loc[vid]
        if float(im_r.book_yr or 999) > 285:
            continue
        key = (row.ext_book, int(row.ext_idx))
        if key not in ext_open.index:
            continue
        er = ext_open.loc[key]
        st_ext = extract_content_stems(list(er.non_quran_tokens), None, model)
        st_it = extract_content_stems(list(im_r.tok_cmp), im_r.tok_quran, model)
        t_hat = date_stem_pair(st_ext, st_it, float(er.death_ah), float(im_r.book_yr))
        if t_hat is not None:
            buckets["Zaydi Amali Ahmad (247) <-> Early Sunni (<=285)"].append(t_hat)

    summary = {}
    for label, vals in buckets.items():
        arr = np.array(vals)
        if len(arr) == 0:
            continue
        q25, q50, q75 = np.percentile(arr, [25, 50, 75])
        print(f"  {label:52s} n={len(arr):4d} | mean={arr.mean():5.1f} AH | med={q50:5.1f} [IQR {q25:5.1f}-{q75:5.1f}]")
        summary[label] = {
            "n": int(len(arr)),
            "mean_t_hat": round(float(arr.mean()), 1),
            "med_t_hat": round(float(q50), 1),
            "iqr": [round(float(q25), 1), round(float(q75), 1)],
        }

    # Mann-Whitney U tests on key hypotheses
    k_early = "Early Sunni (<=285) via Ja'far/al-Baqir <-> Imami"
    k_late = "Late Sunni (>285, zero early Sunni) <-> Imami"
    k_qq = "Qum (al-Kafi 329) <-> Qayrawan (al-Idah 363)"
    if buckets.get(k_early) and buckets.get(k_late):
        _, p_el = mannwhitneyu(buckets[k_late], buckets[k_early], alternative="greater")
        print(f"  -> Test: Late Sunni Reverse younger than Pre-148 Ja'far/al-Baqir? p = {p_el:.3e}")
        summary["p_late_younger_than_jafar"] = float(p_el)
    if buckets.get(k_early) and buckets.get(k_qq):
        _, p_qq = mannwhitneyu(buckets[k_qq], buckets[k_early], alternative="greater")
        print(f"  -> Test: Qum-Qayrawan (al-Idah, d.148 usul) looks younger/more frozen than Sunni Ja'far? p = {p_qq:.3e}")
        summary["p_qum_qayrawan_more_frozen_than_sunni_jafar"] = float(p_qq)

    return summary


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    # Load rawi death years (rawis primary key is `id`)
    rdf = con.execute("SELECT id AS rawi_id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchdf()
    rawi_death = {int(r.rawi_id): float(r.death_year) for r in rdf.itertuples(index=False)}

    rates, extra_floor, stem_df, n_themes, val_summary = calibrate_cooling_rates(con, model, rawi_death)
    hgt_summary = run_hgt_rabi_and_smugglers(con, model, rawi_death, rates, extra_floor, stem_df, n_themes)
    radio_summary = run_cross_wall_radiocarbon_dating(con, model, rates, extra_floor, stem_df, n_themes)

    out = {
        "era_edges": ERA_EDGES.tolist(),
        "learned_rates": [round(float(x), 5) for x in rates],
        "extra_floor": round(float(extra_floor), 5),
        "clock_validation": val_summary,
        "hgt_rabi_and_smugglers": hgt_summary,
        "cross_wall_radiocarbon": radio_summary,
    }
    out_path = CACHE_DIR / "p2_1_ctmc_phylo_open.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 1 results to {out_path} in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
