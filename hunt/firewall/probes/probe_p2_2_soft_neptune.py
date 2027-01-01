"""Pillar 2: 'Soft Neptune' — Hunting Eroded Pre-160 AH Oral Lost Books.

Phase 1's verbatim clique detector (Dice >= 0.78, ExactTract >= 6) catches post-freeze uncredited
copying (179-235 AH), but collapses if a lost 115-150 AH source underwent 2-3 hops of pre-160 AH
oral retelling (eroding Dice to ~0.45-0.58 and shattering 6-word tracts).

Here we:
  1. Build a brutal hiding-book + oral-erosion torture benchmark: hide 4 surviving early books
     (Muwatta', al-Tayalisi, 'Abd al-Razzaq, Ibn Abi Shayba), sever downstream chains, AND pass
     receivers through k = 0, 1, 2, 3 hops of calibrated pre-160 AH oral stem-erosion.
  2. Race 4 detectors head-to-head across k = 0, 1, 2, 3:
       - D0: Phase 1 Hard Verbatim Clique (Dice >= 0.78)
       - D1: Continuous Felsenstein Orbital Neptune (exact CTMC latent-ancestor Bayes Factor dLL_Neptune)
       - D2: Rare Stem-Triplet Hypergraph Cohesion (unordered rare stem triplets across >=3 disjoint books)
       - D3: Spectral Residual Gravity (leading eigenvalue excess on chain-disjoint IDF-stem affinity graph)
  3. Apply the validated Soft-Neptune detectors to the REAL unmodified 425-book Sunni corpus (open split)
     and test whether any coherent hidden pre-160 AH multi-book source emerges (book-tuple clustering
     vs permutation null!).
"""
from __future__ import annotations

import itertools
import json
import math
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.linalg import eigvalsh
from sklearn.metrics import roc_auc_score

from itibar.text.normalize import stem as ar_stem

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import MANDATORY_STOP, build_or_load_surprisal_model, word_surprisal
from hunt.firewall.lib.vault import CACHE_DIR
from hunt.firewall.probes.probe_p2_1_ctmc_phylo_hgt import (
    ERA_EDGES,
    extract_content_stems,
    felsenstein_tree_loglik_and_loo,
    integrated_hazard,
    pair_ctmc_loglik,
    site_prior_pi,
)


def simulate_oral_hops(
    x_row: np.ndarray,
    pi: np.ndarray,
    k_hops: int,
    rng: np.random.Generator,
    hop_loss: float = 0.11,
) -> np.ndarray:
    """Apply k independent pre-160 AH oral hand-over hops to a binary stem vector.

    Calibrated to Step Zero's pre-160 AH loss rate (~9-11% per hop) under stationary F81 CTMC:
      P(keep 1) = pi + (1 - pi) * exp(-d_hop), P(gain 1 from 0) = pi * (1 - exp(-d_hop)).
    Preserves mean length while realistically eroding verbatim overlap & shattering long tracts!
    """
    if k_hops <= 0:
        return x_row.copy()
    d_total = k_hops * (-math.log(1.0 - hop_loss))
    e = math.exp(-d_total)
    p_one = np.where(x_row == 1, pi + (1.0 - pi) * e, pi * (1.0 - e))
    return (rng.random(len(x_row)) < p_one).astype(np.int8)


def score_theme_neptune_detectors(
    X: np.ndarray,
    pi: np.ndarray,
    idf_vec: np.ndarray,
    disjoint_mask: np.ndarray,
    book_yrs: np.ndarray,
    rates: np.ndarray,
    extra_floor: float,
) -> dict[str, float]:
    """Compute all 4 Neptune detectors on one theme's N x M binary stem matrix.

    disjoint_mask[i, j] == True iff witnesses i and j share ZERO narrators below the Companion
    (and come from distinct primary books).
    """
    N, M = X.shape
    if N < 3 or M < 5 or not np.any(disjoint_mask):
        return {"d0_hard_clique": 0.0, "d1_ctmc_neptune_bf": 0.0, "d1_t_z": 60.0, "d2_triplet_score": 0.0, "d3_spectral_grav": 0.0}

    # Precompute pairwise Dice & IDF-weighted cosine strictly on disjoint pairs
    row_sums = X.sum(axis=1).astype(np.float64)
    inter = (X @ X.T).astype(np.float64)
    denom = np.maximum(row_sums[:, None] + row_sums[None, :], 1.0)
    dice_mat = (2.0 * inter) / denom

    # IDF-weighted cosine
    W = X * idf_vec[None, :]
    norms = np.maximum(np.linalg.norm(W, axis=1), 1e-9)
    cos_mat = (W @ W.T) / (norms[:, None] * norms[None, :])

    # --- D0: Hard Verbatim Clique (max disjoint subset size with all pairwise Dice >= 0.72) ---
    # (Using stem Dice >= 0.72 which corresponds to ~0.78 word Dice)
    adj_hard = disjoint_mask & (dice_mat >= 0.72)
    # Count disjoint edges / max triangle-forming degree
    hard_deg = adj_hard.sum(axis=1)
    # Check if a 3-clique exists
    has_tri = 0.0
    max_hard = float(np.max(hard_deg))
    if max_hard >= 2:
        for i in range(N):
            nbrs = np.where(adj_hard[i])[0]
            if len(nbrs) >= 2:
                sub = adj_hard[np.ix_(nbrs, nbrs)]
                if np.any(sub):
                    has_tri = 1.0
                    # Estimate max clique size greedily
                    clq = [i]
                    for j in nbrs:
                        if all(adj_hard[j, c] for c in clq):
                            clq.append(int(j))
                    if len(clq) > max_hard:
                        max_hard = float(len(clq))
    d0_score = float(has_tri * max_hard + 0.1 * np.max(dice_mat * disjoint_mask))

    # --- D3: Spectral Residual Gravity (leading eigenvalue of disjoint IDF-cosine matrix, normalized by sqrt(N)) ---
    A_spec = np.where(disjoint_mask, np.maximum(cos_mat - 0.18, 0.0), 0.0)
    np.fill_diagonal(A_spec, 0.0)
    eigs = eigvalsh(A_spec)
    d3_spec = float(eigs[-1]) if len(eigs) > 0 else 0.0

    # --- D2: Rare Stem-Triplet Hypergraph Cohesion ---
    # Find top rare stems (IDF >= 5.0) shared by >= 3 mutually disjoint witnesses!
    rare_cols = np.where(idf_vec >= 4.5)[0]
    d2_score = 0.0
    if len(rare_cols) >= 3:
        # For each rare stem, record which witnesses have it; check pairwise disjoint subsets of size >= 3
        # Fast proxy: for each pair of witnesses (i, j) with disjoint_mask[i,j], find 3rd witness k mutually disjoint
        # and count shared rare stems (s >= 3 => C(s, 3) rare triplets!)
        X_rare = X[:, rare_cols]
        w_rare = idf_vec[rare_cols]
        # Only inspect top 12 witnesses by disjoint degree to stay super fast
        deg_d = disjoint_mask.sum(axis=1)
        top_idx = np.argsort(-deg_d)[: min(N, 14)]
        best_tri_bits = 0.0
        for a_pos in range(len(top_idx)):
            i = top_idx[a_pos]
            for b_pos in range(a_pos + 1, len(top_idx)):
                j = top_idx[b_pos]
                if not disjoint_mask[i, j]:
                    continue
                sh_ij = X_rare[i] & X_rare[j]
                if sh_ij.sum() < 3:
                    continue
                for c_pos in range(b_pos + 1, len(top_idx)):
                    k = top_idx[c_pos]
                    if not (disjoint_mask[i, k] and disjoint_mask[j, k]):
                        continue
                    sh_ijk = sh_ij & X_rare[k]
                    cnt = int(sh_ijk.sum())
                    if cnt >= 3:
                        bits_sum = float(np.sum(w_rare[sh_ijk == 1]))
                        if bits_sum > best_tri_bits:
                            best_tri_bits = bits_sum
        d2_score = best_tri_bits

    # --- D1: Continuous Felsenstein Orbital Neptune (Latent Ancestor Node Z at unknown t_Z in [95, 225]) ---
    # Greedily select the tightest mutually chain-disjoint subset S (size 3..6) using disjoint cosine
    # and compute exact Felsenstein Bayes Factor: max_{t_Z} log P(X_S | star via Z(t_Z)) - log P(X_S | star via Companion(55 AH))!
    best_pair = None
    best_sim = -1.0
    for i in range(N):
        for j in range(i + 1, N):
            if disjoint_mask[i, j] and cos_mat[i, j] > best_sim:
                best_sim = float(cos_mat[i, j])
                best_pair = (i, j)

    d1_bf = 0.0
    best_tz = 55.0
    if best_pair is not None and best_sim > 0.15:
        S = [best_pair[0], best_pair[1]]
        # Add up to 4 more mutually chain-disjoint witnesses maximizing mean cosine to S
        for _ in range(4):
            cand_best = None
            cand_sim = 0.18
            for k in range(N):
                if k in S:
                    continue
                if all(disjoint_mask[k, s] for s in S):
                    ms = float(np.mean([cos_mat[k, s] for s in S]))
                    if ms > cand_sim:
                        cand_sim = ms
                        cand_best = k
            if cand_best is None:
                break
            S.append(cand_best)

        if len(S) >= 3:
            X_S = X[S]
            yrs_S = book_yrs[S]
            t_root = 55.0
            t_cap = float(min(np.min(yrs_S), 235.0))
            # Null star tree directly from root (55 AH) -> each witness in S
            n_s = len(S)
            edges_null = [
                (0, i + 1, integrated_hazard(t_root, float(yrs_S[i]), rates) + extra_floor)
                for i in range(n_s)
            ]
            leaf_map = {i + 1: i for i in range(n_s)}
            ll_null, _ = felsenstein_tree_loglik_and_loo(X_S, pi, edges_null, 0, n_s + 1, leaf_map)

            # Alternative orbital tree: root (55) -> Latent Ancestor Z(t_Z) -> leaves in S
            best_ll = ll_null
            if t_cap >= 95.0:
                for tz in (95.0, 115.0, 135.0, 155.0, 175.0, 195.0, 215.0, 235.0):
                    if tz > t_cap:
                        continue
                    d_rz = integrated_hazard(t_root, tz, rates) + 0.01
                    edges_alt = [(0, 1, d_rz)] + [
                        (1, i + 2, integrated_hazard(tz, float(yrs_S[i]), rates) + extra_floor)
                        for i in range(n_s)
                    ]
                    leaf_map_alt = {i + 2: i for i in range(n_s)}
                    ll_alt, _ = felsenstein_tree_loglik_and_loo(X_S, pi, edges_alt, 0, n_s + 2, leaf_map_alt)
                    if ll_alt > best_ll:
                        best_ll = ll_alt
                        best_tz = tz
            # Normalize BF per witness in S so larger clusters don't trivially inflate
            d1_bf = max(0.0, (best_ll - ll_null) / n_s)

    return {
        "d0_hard_clique": round(d0_score, 4),
        "d1_ctmc_neptune_bf": round(d1_bf, 4),
        "d1_t_z": round(best_tz, 1),
        "d2_triplet_score": round(d2_score, 4),
        "d3_spectral_grav": round(d3_spec, 4),
    }


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    # Load Pillar 1 calibrated CTMC cooling rates
    p1 = json.loads((CACHE_DIR / "p2_1_ctmc_phylo_open.json").read_text(encoding="utf-8"))
    rates = np.array(p1["learned_rates"], dtype=np.float64)
    extra_floor = float(p1["extra_floor"])

    # Stem DF table
    stem_df = Counter()
    wb = model["word_bits"]
    wdf = model["word_df"]
    n_themes_total = model["n_themes"]
    for w, c in wdf.items():
        if wb.get(w, 0.0) >= 2.5:
            st = ar_stem(w)
            if len(st) >= 2:
                stem_df[st] += c

    # Identify primary Sunni books (<= 450 AH, excluding digests/books 55 & 56)
    books_df = con.execute("SELECT book_id, name, year, genre, quoting FROM books").fetchdf()
    # Keep non-digest primary books (quoting = 0 or early <= 360 AH)
    primary_books = set(
        books_df[
            (~books_df["book_id"].isin([55, 56]))
            & (books_df["year"].notna())
            & (books_df["year"] <= 420)
            & (books_df["quoting"].isna() | (books_df["quoting"].astype(str).str.strip() == ""))
        ]["book_id"].astype(int).tolist()
    )
    book_name_map = {int(r.book_id): str(r.name) for r in books_df.itertuples(index=False)}
    book_year_map = {int(r.book_id): float(r.year) for r in books_df.itertuples(index=False) if pd.notna(r.year)}

    # Load 1,500 rich open themes (>= 5 distinct primary books, len 12..65)
    print("\nLoading rich open-split primary-book themes for Soft Neptune benchmark & real scan...")
    df = con.execute(
        """
        WITH prim_books AS (
            SELECT book_id, year
            FROM books
            WHERE book_id NOT IN (55, 56) AND year IS NOT NULL AND year <= 420
              AND (quoting IS NULL OR TRIM(CAST(quoting AS VARCHAR)) = '')
        ),
        rich_themes AS (
            SELECT t.group_id
            FROM texts_open t
            JOIN prim_books pb ON t.book_id = pb.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 12 AND 65 AND len(t.chains) >= 1
            GROUP BY t.group_id
            HAVING COUNT(DISTINCT t.book_id) >= 5
            ORDER BY hash(t.group_id)
            LIMIT 1600
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, pb.year AS book_yr, t.tok_cmp, t.tok_quran,
                   t.chains[1] AS sanad_id
            FROM texts_open t
            JOIN rich_themes rt ON t.group_id = rt.group_id
            JOIN prim_books pb ON t.book_id = pb.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 12 AND 65 AND len(t.chains) >= 1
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
    print(f"Loaded {len(df):,} rows across {df['group_id'].nunique():,} open primary themes in {time.time()-t0:.1f}s")

    # Target books & their author rawi_ids for the Hiding-Book + Oral-Erosion Torture Benchmark
    # Malik (6739, books 10,11), al-Tayalisi (3293, book 26), Abd al-Razzaq (4872, book 34), Ibn Abi Shayba (4358, book 40)
    # Let's look up exact compiler_rawi from books table!
    target_specs = con.execute(
        """
        SELECT book_id, name, year, compiler_rawi
        FROM books
        WHERE book_id IN (8, 25, 26, 29, 34, 61, 62)
        """
    ).fetchdf()
    print("Hiding benchmark target books:")
    print(target_specs.to_string(index=False))

    hidden_targets = [
        ("Muwatta' (179 AH)", {8, 25, 26}, 6659),
        ("al-Tayalisi (204 AH)", {29}, 3585),
        ("Abd al-Razzaq (211 AH)", {61, 132, 247}, 4533),
        ("Ibn Abi Shayba (235 AH)", {34, 62, 168, 411}, 5049),
    ]

    # Pre-package each theme cleanly
    themes_data = []
    for gid, grp in df.groupby("group_id"):
        # Keep 1 witness per book (preferring earliest/longest), up to 18 books per theme
        by_book = {}
        for r in grp.itertuples(index=False):
            bid = int(r.book_id)
            if bid not in by_book or len(r.tok_cmp) > len(by_book[bid].tok_cmp):
                by_book[bid] = r
        rows = sorted(by_book.values(), key=lambda r: (float(r.book_yr), int(r.book_id)))[:18]
        if len(rows) < 5:
            continue
        stems_list = [extract_content_stems(list(r.tok_cmp), r.tok_quran, model) for r in rows]
        vocab = sorted({w for s in stems_list for w in s})
        if len(vocab) < 8:
            continue
        v_idx = {w: i for i, w in enumerate(vocab)}
        pi = np.array([site_prior_pi(w, stem_df, n_themes_total) for w in vocab], dtype=np.float64)
        idf_vec = np.array([-math.log2((stem_df.get(w, 1) + 0.5) / (n_themes_total + 1.0)) for w in vocab], dtype=np.float64)
        X = np.zeros((len(rows), len(vocab)), dtype=np.int8)
        for i, s in enumerate(stems_list):
            for w in s:
                X[i, v_idx[w]] = 1

        chains = [list(r.rawis_topdown) for r in rows]
        # Sub-companion narrator sets: drop top node (Companion at pos 0 in top-down)
        sub_sets = [set(ch[1:]) if len(ch) > 1 else set() for ch in chains]
        b_ids = [int(r.book_id) for r in rows]
        b_yrs = np.array([float(r.book_yr) for r in rows], dtype=np.float64)

        N = len(rows)
        disj = np.zeros((N, N), dtype=bool)
        for i in range(N):
            for j in range(i + 1, N):
                if b_ids[i] != b_ids[j] and sub_sets[i] and sub_sets[j] and sub_sets[i].isdisjoint(sub_sets[j]):
                    disj[i, j] = disj[j, i] = True

        themes_data.append({
            "gid": int(gid),
            "X": X,
            "pi": pi,
            "idf": idf_vec,
            "vocab": vocab,
            "chains": chains,
            "sub_sets": sub_sets,
            "book_ids": b_ids,
            "book_yrs": b_yrs,
            "disj": disj,
        })

    print(f"Prepared {len(themes_data):,} multi-book themes for Soft Neptune torture benchmark & real scan.")

    # -----------------------------------------------------------------------
    # PART A: Hiding-Book + Oral-Erosion Torture Benchmark (k = 0, 1, 2, 3 hops)
    # -----------------------------------------------------------------------
    print("\n=== PART A: Hiding-Book + Pre-160 AH Oral-Erosion Benchmark (k = 0, 1, 2, 3 hops) ===")
    rng = np.random.default_rng(2026)
    bench_results = {}

    for label, hide_bids, author_rid in hidden_targets:
        # Identify positive themes (>=3 distinct books naming author_rid in their chain, NOT in hide_bids)
        # and negative themes (0 books naming author_rid and 0 books in hide_bids)
        pos_themes = []
        neg_themes = []
        for td in themes_data:
            # Exclude the hidden book itself
            keep_idx = [i for i, bid in enumerate(td["book_ids"]) if bid not in hide_bids]
            if len(keep_idx) < 4:
                continue
            receivers = [i for i in keep_idx if author_rid in td["chains"][i]]
            if len(receivers) >= 3:
                pos_themes.append((td, keep_idx, receivers))
            elif len(receivers) == 0 and not any(bid in hide_bids for bid in td["book_ids"]):
                neg_themes.append((td, keep_idx))

        neg_sub = neg_themes[: min(len(neg_themes), 250)]
        pos_sub = pos_themes[: min(len(pos_themes), 250)]
        print(f"\nTarget: {label} (author_rawi={author_rid}) | pos={len(pos_sub)}, neg={len(neg_sub)}")
        if len(pos_sub) < 15:
            continue

        # Score negatives once (unmodified)
        neg_scores = []
        for td, keep_idx in neg_sub:
            k_arr = np.array(keep_idx)
            sc = score_theme_neptune_detectors(
                td["X"][k_arr], td["pi"], td["idf"], td["disj"][np.ix_(k_arr, k_arr)],
                td["book_yrs"][k_arr], rates, extra_floor,
            )
            neg_scores.append(sc)

        # Also score unmodified positives (baseline WITHOUT severing chains -> tests no-hiding leakage)
        pos_unmod = []
        for td, keep_idx, _ in pos_sub:
            k_arr = np.array(keep_idx)
            sc = score_theme_neptune_detectors(
                td["X"][k_arr], td["pi"], td["idf"], td["disj"][np.ix_(k_arr, k_arr)],
                td["book_yrs"][k_arr], rates, extra_floor,
            )
            pos_unmod.append(sc)

        target_res = {"n_pos": len(pos_sub), "n_neg": len(neg_sub), "hops": {}}

        for k_hops in (0, 1, 2, 3):
            pos_severed = []
            emp_dices = []
            for td, keep_idx, receivers in pos_sub:
                k_arr = np.array(keep_idx)
                pos_map = {orig_i: new_i for new_i, orig_i in enumerate(keep_idx)}
                rec_new = [pos_map[r] for r in receivers]

                X_mod = td["X"][k_arr].copy()
                disj_mod = td["disj"][np.ix_(k_arr, k_arr)].copy()

                # Sever receiver chains (so they appear chain-disjoint below Companion — uncredited!)
                for a in range(len(rec_new)):
                    for b in range(a + 1, len(rec_new)):
                        disj_mod[rec_new[a], rec_new[b]] = True
                        disj_mod[rec_new[b], rec_new[a]] = True

                # Apply k_hops of pre-160 AH oral retelling to each severed receiver!
                if k_hops > 0:
                    for rn in rec_new:
                        X_mod[rn] = simulate_oral_hops(X_mod[rn], td["pi"], k_hops, rng, hop_loss=0.11)

                # Track actual pairwise stem Dice among severed receivers after oral erosion
                for a in range(len(rec_new)):
                    for b in range(a + 1, len(rec_new)):
                        xa, xb = X_mod[rec_new[a]], X_mod[rec_new[b]]
                        den = int(xa.sum() + xb.sum())
                        if den > 0:
                            emp_dices.append(2.0 * int(np.sum(xa & xb)) / den)

                sc = score_theme_neptune_detectors(
                    X_mod, td["pi"], td["idf"], disj_mod, td["book_yrs"][k_arr], rates, extra_floor,
                )
                pos_severed.append(sc)

            mean_dice = float(np.mean(emp_dices)) if emp_dices else 0.0
            row_metrics = {"mean_receiver_stem_dice": round(mean_dice, 3)}
            y_true = [0] * len(neg_scores) + [1] * len(pos_severed)
            msg = f"  k={k_hops} hops (stemDice={mean_dice:.3f}):"
            for det in ("d0_hard_clique", "d1_ctmc_neptune_bf", "d2_triplet_score", "d3_spectral_grav"):
                auc_base = float(roc_auc_score(y_true, [s[det] for s in neg_scores] + [s[det] for s in pos_unmod]))
                auc_hid = float(roc_auc_score(y_true, [s[det] for s in neg_scores] + [s[det] for s in pos_severed]))
                d_auc = auc_hid - auc_base
                row_metrics[det] = {"auc_base": round(auc_base, 3), "auc_hidden": round(auc_hid, 3), "dAUC": round(d_auc, 3)}
                msg += f" | {det[:2]}:{auc_hid:.3f}({d_auc:+.3f})"
            print(msg)
            target_res["hops"][str(k_hops)] = row_metrics
        bench_results[label] = target_res

    # -----------------------------------------------------------------------
    # PART B: Real Unmodified 425-Book Sunni Corpus Soft-Neptune Scan!
    # -----------------------------------------------------------------------
    print("\n=== PART B: Real Unmodified Sunni Corpus Soft-Neptune Scan (1,600 Rich Open Themes) ===")
    real_rows = []
    pair_counts_top = Counter()
    pair_counts_all = Counter()

    for td in themes_data:
        sc = score_theme_neptune_detectors(
            td["X"], td["pi"], td["idf"], td["disj"], td["book_yrs"], rates, extra_floor
        )
        # Also record which chain-disjoint book pairs exist in this theme
        N = len(td["book_ids"])
        # Find best disjoint pair & subset for inspection
        row_sums = td["X"].sum(axis=1).astype(np.float64)
        inter = (td["X"] @ td["X"].T).astype(np.float64)
        dice_mat = (2.0 * inter) / np.maximum(row_sums[:, None] + row_sums[None, :], 1.0)
        W = td["X"] * td["idf"][None, :]
        norms = np.maximum(np.linalg.norm(W, axis=1), 1e-9)
        cos_mat = (W @ W.T) / (norms[:, None] * norms[None, :])

        # Extract tightest disjoint cluster of >=3 books if d1_ctmc_neptune_bf > 0
        cl_books = []
        if sc["d1_ctmc_neptune_bf"] >= 1.0:
            best_p, best_s = None, -1.0
            for i in range(N):
                for j in range(i + 1, N):
                    if td["disj"][i, j] and cos_mat[i, j] > best_s:
                        best_s = float(cos_mat[i, j])
                        best_p = (i, j)
            if best_p is not None:
                S = [best_p[0], best_p[1]]
                for _ in range(4):
                    cb, cs = None, 0.18
                    for k in range(N):
                        if k not in S and all(td["disj"][k, s] for s in S):
                            ms = float(np.mean([cos_mat[k, s] for s in S]))
                            if ms > cs:
                                cs, cb = ms, k
                    if cb is None:
                        break
                    S.append(cb)
                cl_books = sorted([td["book_ids"][i] for i in S])

        for i in range(N):
            for j in range(i + 1, N):
                if td["disj"][i, j]:
                    bp = tuple(sorted((td["book_ids"][i], td["book_ids"][j])))
                    pair_counts_all[bp] += 1

        real_rows.append({
            "gid": td["gid"],
            "n_books": N,
            "n_disj_pairs": int(td["disj"].sum() // 2),
            "cl_books": cl_books,
            **sc,
        })

    real_df = pd.DataFrame(real_rows)
    # Count which book pairs recur inside high Soft-Neptune themes (top 5% of D1 CTMC BF, >= 3.0)
    bf_thresh = max(3.0, float(np.percentile(real_df["d1_ctmc_neptune_bf"], 95)))
    high_df = real_df[real_df["d1_ctmc_neptune_bf"] >= bf_thresh].sort_values("d1_ctmc_neptune_bf", ascending=False)
    print(f"Real Sunni Themes with high Soft-Neptune CTMC BF (>= {bf_thresh:.2f}): {len(high_df)} / {len(real_df)} ({100*len(high_df)/len(real_df):.2f}%)")
    print(f"  Percentiles of D1 CTMC Neptune BF: p50={np.percentile(real_df['d1_ctmc_neptune_bf'],50):.2f}, p90={np.percentile(real_df['d1_ctmc_neptune_bf'],90):.2f}, p95={np.percentile(real_df['d1_ctmc_neptune_bf'],95):.2f}, p99={np.percentile(real_df['d1_ctmc_neptune_bf'],99):.2f}, max={real_df['d1_ctmc_neptune_bf'].max():.2f}")

    for r in high_df.itertuples(index=False):
        cbs = r.cl_books
        for a, b in itertools.combinations(cbs, 2):
            pair_counts_top[(a, b)] += 1

    # Compute excess Z-score of book-pair recurrence inside high Soft-Neptune clusters vs overall disjoint pair rate!
    tot_top_pairs = sum(pair_counts_top.values())
    tot_all_pairs = max(1, sum(pair_counts_all.values()))
    pair_z = []
    for bp, c_top in pair_counts_top.items():
        if c_top < 3:
            continue
        p_exp = pair_counts_all[bp] / tot_all_pairs
        exp = p_exp * tot_top_pairs
        z = (c_top - exp) / math.sqrt(max(exp, 0.5))
        pair_z.append((z, c_top, round(exp, 2), bp[0], bp[1], book_name_map.get(bp[0], ""), book_name_map.get(bp[1], "")))
    pair_z.sort(reverse=True)

    print("\nTop recurring chain-disjoint Sunni book pairs inside Soft-Neptune high-BF themes:")
    for z, c_top, exp, b1, b2, n1, n2 in pair_z[:15]:
        print(f"  Z={z:+6.2f} | obs={c_top:3d} vs exp={exp:5.2f} | [{b1}] {n1[:28]} <-> [{b2}] {n2[:28]}")

    # Print top 10 individual Soft-Neptune themes with sample text
    top_gids = high_df.head(12)["gid"].tolist()
    if top_gids:
        con.register("tg_tbl", pd.DataFrame({"group_id": top_gids}))
        g_txt = con.execute(
            """
            SELECT group_id, ANY_VALUE(cmp_text) AS sample_text
            FROM texts_open
            WHERE group_id IN (SELECT group_id FROM tg_tbl) AND kind = 'full'
            GROUP BY group_id
            """
        ).fetchdf().set_index("group_id")["sample_text"].to_dict()
        print("\nTop 10 Highest Soft-Neptune Themes in Real Unmodified Sunni Corpus:")
        for r in high_df.head(10).itertuples(index=False):
            bnames = ", ".join(book_name_map.get(b, str(b))[:18] for b in r.cl_books[:4])
            stxt = str(g_txt.get(r.gid, ""))[:95]
            print(f"  gid={r.gid:6d} | BF={r.d1_ctmc_neptune_bf:5.2f} t_Z={r.d1_t_z:5.1f} | D2={r.d2_triplet_score:5.1f} | D3={r.d3_spectral_grav:4.2f} | [{bnames}] | {stxt}")

    real_df.to_parquet(CACHE_DIR / "p2_2_soft_neptune_real_open.parquet", index=False)
    out = {
        "benchmark": bench_results,
        "real_summary": {
            "n_themes": int(len(real_df)),
            "bf_p50": round(float(np.percentile(real_df["d1_ctmc_neptune_bf"], 50)), 3),
            "bf_p95": round(float(np.percentile(real_df["d1_ctmc_neptune_bf"], 95)), 3),
            "bf_p99": round(float(np.percentile(real_df["d1_ctmc_neptune_bf"], 99)), 3),
            "bf_max": round(float(real_df["d1_ctmc_neptune_bf"].max()), 3),
            "top_book_pairs": [
                {"z": round(z, 2), "obs": c_top, "exp": exp, "b1": b1, "b2": b2, "n1": n1, "n2": n2}
                for z, c_top, exp, b1, b2, n1, n2 in pair_z[:15]
            ],
        },
    }
    (CACHE_DIR / "p2_2_soft_neptune_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 2 Soft-Neptune results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
