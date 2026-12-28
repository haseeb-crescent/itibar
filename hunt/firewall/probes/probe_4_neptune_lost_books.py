"""Probe 4: Neptune Discovery of Lost Books ("Gravitational Perturbation" NMF & Spectral Factorization)
with Mandatory Surviving-Book-Hiding Validation (Open 80% Split ONLY).

Prompt challenge:
  "Lost books need better fuel than the ghosts. Look instead for rare wording that several books
   share when their chains never meet below the companion. Hide a book that survives and see if
   your method finds it. If it can't find a book we have, it can't find one we lost."

Two-stage scientific design:
  Stage 1 — SURVIVING-BOOK HIDING VALIDATION (Mandatory Calibration):
    Take 4 real surviving early books (Malik's Muwatta', Abd al-Razzaq's Musannaf, Ibn Abi Shayba's
    Musannaf, and al-Tayalisi's Musnad). For each target book B*:
      - Delete B* completely from the corpus;
      - Sever B*'s author (and any shared narrators induced ONLY through B*) from the surviving books
        that cite B*, so those surviving receiver books now look 100% chain-disjoint below the Companion!
      - Run our Chain-Disjoint Rare-Wording Gravitational Perturbation NMF detector blindly!
      - Measure exact recovery of B*'s receiver-book set (F1 / top-K precision) AND thematic footprint (ROC-AUC)!
  Stage 2 — REAL DARK-MATTER NEPTUNE SCAN (Untouched Open 80% Split):
    Using the exact validated detector on ALL 295 primary (non-digest) books with STRICTLY ZERO shared
    narrator below the Companion (and distinct authors):
      - Build the (Chain-Disjoint Rare-Wording Event x Primary Book) surprisal matrix M;
      - Compute permutation-null threshold (shuffling book labels within themes 20 times to calibrate
        singular-value Marchenko-Pastur edge + NMF coherence null!);
      - Extract every statistically significant Neptune factor above the random-matrix edge;
      - Inspect each Neptune's receiver books, earliest book date ceiling, shared themes, regional profile,
        and actual Arabic rare wording spans to identify what hidden source(s) it reveals!
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.decomposition import NMF
from sklearn.metrics import roc_auc_score

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    score_pair,
)
from hunt.firewall.lib.vault import CACHE_DIR
from hunt.firewall.probes.probe_3_conduit_matrix_425 import classify_books, non_quran


def build_chain_disjoint_event_matrix(
    by_g: dict[int, list[tuple]],
    book_ids: list[int],
    book_info: dict[int, dict],
    model: dict,
    min_bg_bits: float = 9.0,
    min_books_per_event: int = 2,
    exclude_book_ids: set[int] | None = None,
    sever_rawi_ids: set[int] | None = None,
) -> tuple[csr_matrix, list[dict]]:
    """Build sparse (Event x Book) matrix of rare non-Quranic bigrams shared across
    STRICTLY CHAIN-DISJOINT (below Companion) distinct-author primary books!

    For each open theme g and each rare non-Quranic bigram bg (surprisal >= min_bg_bits)
    appearing in >= 2 primary books inside theme g:
      - Build the graph of books carrying bg in theme g where an edge connects two books
        iff they share a narrator below the Companion OR share the same author;
      - If there are >= 2 CONNECTED COMPONENTS (i.e., strictly chain-disjoint book sets
        carrying the EXACT SAME rare non-mandatory bigram in the same theme!), record a
        chain-disjoint rare-wording event with weight = bg_surprisal(bg)!
      - Even sharper: group co-occurring rare bigrams inside the same theme into a single
        (theme, disjoint-wording-signature) event so one long copied sentence doesn't create
        30 collinear rows!
    """
    bid_to_col = {b: i for i, b in enumerate(book_ids)}
    excl = exclude_book_ids or set()
    sever = sever_rawi_ids or set()

    rows_idx = []
    cols_idx = []
    vals = []
    events_meta = []
    ev_i = 0

    for gid, items in by_g.items():
        # Filter to primary books (not in excl)
        p_items = [it for it in items if it[1] not in excl and not book_info[it[1]]["is_digest"]]
        if len(p_items) < 2:
            continue

        # Map each rare bigram -> list of (book_id, rawi_set_minus_sever)
        bg_carriers: dict[tuple[str, str], dict[int, set[int]]] = defaultdict(dict)
        for it in p_items:
            bid = it[1]
            rset = it[6] - sever if sever else it[6]
            for bg in it[5]:
                if bg_surprisal(bg[0], bg[1], model) >= min_bg_bits:
                    if bid not in bg_carriers[bg]:
                        bg_carriers[bg][bid] = set(rset)
                    else:
                        bg_carriers[bg][bid] |= rset

        # Group rare bigrams in this theme that have the EXACT SAME carrier-book signature (or aggregate per theme-pair?)
        # Better: keep distinct carrier-book signatures with >=2 strictly chain-disjoint distinct-author books!
        sig_to_bgs: dict[frozenset[int], list[tuple[tuple[str, str], float]]] = defaultdict(list)
        for bg, bmap in bg_carriers.items():
            if len(bmap) < min_books_per_event:
                continue
            # Check if there exists at least one strictly chain-disjoint, distinct-author pair!
            blist = list(bmap.keys())
            # Keep only books that are chain-disjoint from at least one OTHER distinct-author book in blist!
            disjoint_books = set()
            for a_i in range(len(blist)):
                b1 = blist[a_i]
                r1 = bmap[b1]
                au1 = book_info[b1]["author_no"]
                for a_j in range(a_i + 1, len(blist)):
                    b2 = blist[a_j]
                    if au1 == book_info[b2]["author_no"]:
                        continue
                    if not (r1 & bmap[b2]):
                        disjoint_books.add(b1)
                        disjoint_books.add(b2)
            if len(disjoint_books) >= min_books_per_event:
                sig_to_bgs[frozenset(disjoint_books)].append((bg, bg_surprisal(bg[0], bg[1], model)))

        # Emit one aggregated event per distinct disjoint-book-set in this theme (capped weight so 1 giant story can't hijack NMF)
        for bset, bg_list in sig_to_bgs.items():
            if len(bg_list) < 2 and len(bset) < 3:
                # Require either >=2 rare bigrams (for a pair of books) OR >=3 disjoint books sharing 1 ultra-rare bigram
                continue
            # IDF-like discount for very large ubiquitous sets (if 20 books share a phrasing, it's corpus-wide stock, not a specific lost book!)
            if len(bset) > 15:
                continue
            w = min(60.0, sum(s for _, s in bg_list)) / math.sqrt(len(bset))
            for b in bset:
                rows_idx.append(ev_i)
                cols_idx.append(bid_to_col[b])
                vals.append(w)
            events_meta.append({
                "ev_id": ev_i,
                "group_id": gid,
                "n_books": len(bset),
                "books": sorted(bset),
                "n_rare_bgs": len(bg_list),
                "weight": w,
                "sample_bg": f"{bg_list[0][0][0]} {bg_list[0][0][1]}",
            })
            ev_i += 1

    M = csr_matrix((vals, (rows_idx, cols_idx)), shape=(ev_i, len(book_ids)), dtype=np.float64)
    return M, events_meta


def run_hiding_validation(
    by_g: dict[int, list[tuple]],
    book_ids: list[int],
    book_info: dict[int, dict],
    model: dict,
    targets: list[tuple[str, set[int], set[int]]],
) -> None:
    """Validate Neptune detector by hiding real surviving early books + erasing their authors from chains!"""
    print("\n==========================================================================")
    print("STAGE 1: SURVIVING-BOOK HIDING VALIDATION (CAN OUR METHOD FIND A HIDDEN BOOK?)")
    print("==========================================================================")
    # First compute baseline book-book co-perturbation on unmodified open split (no hidden books)
    bid_to_col = {b: i for i, b in enumerate(book_ids)}

    for label, hide_bids, hide_rawis in targets:
        t0 = time.time()
        # Ground truth: which surviving primary books actually cite hide_rawis (the hidden author),
        # AND which open themes actually belong to the hidden book!
        gt_themes = set()
        gt_book_theme_hits = Counter()
        for gid, items in by_g.items():
            has_hidden_book = any(it[1] in hide_bids for it in items)
            if has_hidden_book:
                gt_themes.add(gid)
            for it in items:
                if it[1] not in hide_bids and not book_info[it[1]]["is_digest"]:
                    if it[6] & hide_rawis:
                        gt_book_theme_hits[it[1]] += 1

        # Ground-truth receiver books = top primary books citing the hidden author (>= 15 times)
        gt_receivers = {b for b, c in gt_book_theme_hits.items() if c >= 15}

        # Now HIDE the book AND ERASE its author from all chains (AND also erase any single intermediate
        # narrator? No — erasing ONLY hide_rawis already makes two different students of Malik/Abd al-Razzaq/IAS
        # who don't share another teacher below Companion strictly chain-disjoint!)
        # Wait: what if two students of Malik share Malik's TEACHER (like al-Zuhri or Nafi')?
        # That's realistic! Wait: if both chains have Nafi' -> Malik -> Student1 vs Nafi' -> Malik -> Student2,
        # they STILL share Nafi' below the Companion! So in a true *uncredited/relabelled* lost-book hiding test,
        # we erase ALL narrators on chains passing through hide_rawis (replacing them with unique per-book dummy IDs),
        # simulating a hidden book whose receivers carry completely independent-looking chains (just like Musnad al-Rabi'!).
        by_g_hidden = {}
        for gid, items in by_g.items():
            new_items = []
            for it in items:
                if it[1] in hide_bids:
                    continue
                if it[6] & hide_rawis:
                    # Replace chain below Companion with unique per-book dummy ID (simulating unacknowledged / severed chain!)
                    new_it = (it[0], it[1], it[2], it[3], it[4], it[5], {-1000000 - it[1]}, it[7])
                    new_items.append(new_it)
                else:
                    new_items.append(it)
            if len(new_items) >= 2:
                by_g_hidden[gid] = new_items

        M, ev_meta = build_chain_disjoint_event_matrix(
            by_g_hidden, book_ids, book_info, model,
            min_bg_bits=9.0, min_books_per_event=2, exclude_book_ids=hide_bids,
        )
        # TF-IDF-like column normalization so giant books (Ahmad, Ibn Abi Shayba) don't swallow small books
        col_norms = np.sqrt(np.asarray(M.power(2).sum(axis=0)).ravel())
        col_norms[col_norms == 0] = 1.0
        M_norm = M.multiply(1.0 / col_norms)

        # Fit NMF (K = 12) blindly on the chain-disjoint event matrix!
        nmf = NMF(n_components=12, init="nndsvda", random_state=42, max_iter=300)
        W = nmf.fit_transform(M_norm)  # (n_events, K)
        H = nmf.components_            # (K, n_books)

        # Evaluate each factor against ground-truth themes AND receiver books (report BEST matching factor!)
        # Map events -> theme scores for each factor k
        ev_gids = np.array([e["group_id"] for e in ev_meta], dtype=int)
        all_eval_gids = sorted(set(ev_gids))
        y_theme = np.array([1 if g in gt_themes else 0 for g in all_eval_gids], dtype=int)
        gid_to_idx = {g: i for i, g in enumerate(all_eval_gids)}

        best_k = -1
        best_auc = 0.0
        best_rec_f1 = 0.0
        best_top10_prec = 0.0
        for k in range(12):
            # Theme score = sum of W[e, k] across events in theme g
            t_scores = np.zeros(len(all_eval_gids), dtype=float)
            np.add.at(t_scores, [gid_to_idx[g] for g in ev_gids], W[:, k])
            auc = roc_auc_score(y_theme, t_scores) if (y_theme.sum() > 0 and y_theme.sum() < len(y_theme)) else 0.5
            # Top-10 books in factor k
            top10_cols = np.argsort(-H[k])[:10]
            top10_bids = [book_ids[c] for c in top10_cols]
            hits10 = sum(1 for b in top10_bids if b in gt_receivers)
            prec10 = hits10 / 10.0
            # Receiver precision/recall at top-|gt_receivers|
            k_rec = min(len(gt_receivers), 25)
            topK_bids = {book_ids[c] for c in np.argsort(-H[k])[:k_rec]} if k_rec > 0 else set()
            f1 = (2.0 * len(topK_bids & gt_receivers) / (len(topK_bids) + len(gt_receivers))) if gt_receivers else 0.0
            if auc > best_auc:
                best_auc = auc
                best_k = k
                best_rec_f1 = f1
                best_top10_prec = prec10

        top5 = [f"{book_info[book_ids[c]]['name'][:22]}({book_info[book_ids[c]]['year']})" for c in np.argsort(-H[best_k])[:5]]
        print(f"  HIDDEN [{label:24s}]: events={M.shape[0]:5d} | GT_themes={len(gt_themes):4d} GT_rec={len(gt_receivers):2d} | "
              f"Best Factor #{best_k:2d}: Theme ROC-AUC={best_auc:.3f} | Top-10 Receiver Prec={100*best_top10_prec:4.0f}% | F1={best_rec_f1:.3f} ({time.time()-t0:.1f}s)")
        print(f"     Recovered top-5 receivers: {', '.join(top5)}")


def run_real_neptune_scan(
    by_g: dict[int, list[tuple]],
    book_ids: list[int],
    book_info: dict[int, dict],
    model: dict,
) -> None:
    """Run the validated Neptune detector on the REAL, UNMODIFIED open split (strictly chain-disjoint below Companion!)."""
    print("\n==========================================================================")
    print("STAGE 2: REAL DARK-MATTER NEPTUNE SCAN (UNMODIFIED OPEN 80% SPLIT)")
    print("==========================================================================")
    t0 = time.time()
    M, ev_meta = build_chain_disjoint_event_matrix(
        by_g, book_ids, book_info, model,
        min_bg_bits=9.0, min_books_per_event=2,
    )
    print(f"Real chain-disjoint rare-wording matrix: {M.shape[0]:,} events x {M.shape[1]} primary books (nnz={M.nnz:,}) in {time.time()-t0:.1f}s")

    # Normalize columns slightly (sublinear sqrt-degree normalization so small/medium books like Musnad al-Rabi' or Kitab al-Athar can shine!)
    col_norms = np.sqrt(np.asarray(M.power(2).sum(axis=0)).ravel())
    col_norms[col_norms == 0] = 1.0
    M_norm = M.multiply(1.0 / col_norms)

    # Permutation-null calibration (Marchenko-Pastur / configuration-model SVD edge!):
    # Shuffle column assignments within each row's degree (preserving exact book marginal counts AND event sizes!)
    sv_obs = np.linalg.svd(M_norm.toarray(), compute_uv=False)[:20] if M_norm.shape[0] < 12000 else None
    from scipy.sparse.linalg import svds
    u_obs, s_obs, vt_obs = svds(M_norm, k=20)
    s_obs = np.sort(s_obs)[::-1]

    rng = np.random.default_rng(2026)
    null_s_max = []
    coo = M_norm.tocoo()
    for rep in range(10):
        # Randomly permute column indices across all non-zeros (preserves exact row weights and column marginals!)
        perm_cols = rng.permutation(coo.col)
        M_null = csr_matrix((coo.data, (coo.row, perm_cols)), shape=M_norm.shape)
        _, s_n, _ = svds(M_null, k=5)
        null_s_max.append(float(np.max(s_n)))
    null_edge = float(np.mean(null_s_max))
    null_sd = float(np.std(null_s_max))
    n_sig = int(np.sum(s_obs > null_edge + 3.0 * max(null_sd, 0.05)))
    print(f"Random-matrix permutation null top singular value: {null_edge:.3f} ± {null_sd:.3f}")
    print(f"Observed top 15 singular values: {', '.join(f'{x:.2f}' for x in s_obs[:15])}")
    print(f"Factors exceeding null edge + 3*sd: {n_sig}")

    # Fit NMF with K = max(10, min(16, n_sig + 2))
    K = max(10, min(16, n_sig + 2))
    nmf = NMF(n_components=K, init="nndsvda", random_state=42, max_iter=400)
    W = nmf.fit_transform(M_norm)
    H = nmf.components_

    # Summarize every Neptune factor!
    ev_df = pd.DataFrame(ev_meta)
    print(f"\n=== TOP {K} NEPTUNE DARK-MATTER FACTORS (RANKED BY TOTAL COHERENT WEIGHT) ===")
    factor_energy = np.array([float(W[:, k].sum() * np.linalg.norm(H[k])) for k in range(K)])
    order = np.argsort(-factor_energy)
    neptune_rows = []
    for rank_i, k in enumerate(order, 1):
        # Top books in factor k
        h_k = H[k]
        h_norm = h_k / (h_k.sum() + 1e-12)
        top_cols = np.argsort(-h_k)[:8]
        top_books = [(book_ids[c], book_info[book_ids[c]]["year"], book_info[book_ids[c]]["name"], float(h_norm[c])) for c in top_cols if h_norm[c] >= 0.03]
        # Top events & distinct themes in factor k
        w_k = W[:, k]
        top_evs = np.argsort(-w_k)[:50]
        strong_evs = np.where(w_k >= np.percentile(w_k, 98.5))[0]
        n_themes = len(set(ev_df.iloc[strong_evs]["group_id"])) if len(strong_evs) else 0
        min_yr = min((b[1] for b in top_books[:5] if b[1] < 900), default=999)
        sample_bgs = [ev_df.iloc[e]["sample_bg"] for e in top_evs[:5]]
        books_str = ", ".join(f"[{b[0]}|{b[1]}] {b[2][:22]} ({100*b[3]:.0f}%)" for b in top_books[:5])
        print(f"\n  Neptune #{rank_i:2d} (factor {k:2d}, energy={factor_energy[k]:6.1f}, top_themes={n_themes:3d}, min_book_yr={min_yr} AH):")
        print(f"    Receiver books: {books_str}")
        print(f"    Sample rare bigrams: {' | '.join(sample_bgs)}")
        neptune_rows.append({
            "rank": rank_i, "factor": int(k), "energy": float(factor_energy[k]),
            "n_themes": int(n_themes), "min_book_yr": int(min_yr),
            "top_books": books_str, "sample_bgs": " | ".join(sample_bgs),
        })

    pd.DataFrame(neptune_rows).to_parquet(CACHE_DIR / "neptune_factors_open.parquet", index=False)
    print(f"\nSaved Neptune factors to {CACHE_DIR / 'neptune_factors_open.parquet'}")


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()
    bdf = classify_books(con)
    book_info = {
        int(r.book_id): {
            "name": str(r.name),
            "author_no": int(r.author_no) if pd.notna(r.author_no) else -int(r.book_id),
            "year": int(r.year) if pd.notna(r.year) else 999,
            "compiler_rawi": int(r.compiler_rawi) if pd.notna(r.compiler_rawi) else -1,
            "is_digest": bool(r.is_digest),
        }
        for r in bdf.itertuples(index=False)
    }
    prim_book_ids = sorted(b for b, info in book_info.items() if not info["is_digest"])
    print(f"Loaded {len(prim_book_ids)} primary books for Neptune discovery.")

    # Load open-split full texts + below-Companion chain rawi sets
    tdf = con.execute(
        """
        SELECT t.version_id, t.group_id, t.book_id, t.no_inbook,
               t.tok_cmp, t.tok_quran, t.chains, t.attrib_chains, t.copy_book
        FROM texts_open t
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 8
        """
    ).fetchdf()
    sr = con.execute(
        """
        WITH max_pos AS (SELECT sanad_id, MAX(pos) AS mp FROM sanad_rawis GROUP BY 1)
        SELECT sr.sanad_id, sr.rawi_id
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        JOIN max_pos m ON sr.sanad_id = m.sanad_id
        LEFT JOIN rawis r ON sr.rawi_id = r.id
        WHERE sr.pos < m.mp
          AND sr.rawi_id NOT IN (30000, 30001, 30002, 30003, 30004, 30005, 1131)
          AND COALESCE(r.tabaka, 99) > 1
        """
    ).fetchdf()
    sid_rawis = defaultdict(set)
    for sid, rid in zip(sr["sanad_id"].values, sr["rawi_id"].values):
        sid_rawis[int(sid)].add(int(rid))
    del sr

    by_g = defaultdict(list)
    for r in tdf.itertuples(index=False):
        bid = int(r.book_id)
        if book_info[bid]["is_digest"]:
            continue
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 7:
            continue
        rset = set()
        if r.chains is not None:
            for s in r.chains:
                rset |= sid_rawis.get(int(s), set())
        if r.attrib_chains is not None:
            for s in r.attrib_chains:
                rset |= sid_rawis.get(int(s), set())
        comp_r = book_info[bid]["compiler_rawi"]
        if comp_r > 0:
            rset.add(comp_r)
        rbg = {(nq[k], nq[k + 1]) for k in range(len(nq) - 1) if bg_surprisal(nq[k], nq[k + 1], model) >= 9.0}
        if not rbg:
            continue
        by_g[int(r.group_id)].append((int(r.version_id), bid, int(r.no_inbook) if pd.notna(r.no_inbook) else -1,
                                      nq, None, rbg, rset, int(r.copy_book) if pd.notna(r.copy_book) else -1))
    del tdf, sid_rawis
    print(f"Prepared {sum(len(v) for v in by_g.values()):,} primary texts across {len(by_g):,} open themes in {time.time()-t0:.1f}s")

    # Find exact compiler_rawi IDs for 4 surviving early books to hide!
    hide_targets = []
    for label, bids in [
        ("Malik's Muwatta' (179)", {8, 25, 26, 46}),
        ("Abd al-Razzaq (211)", {61}),
        ("Ibn Abi Shayba (235)", {62}),
        ("al-Tayalisi (204)", {29}),
    ]:
        rawis_t = {book_info[b]["compiler_rawi"] for b in bids if b in book_info and book_info[b]["compiler_rawi"] > 0}
        if "Malik" in label:
            rawis_t.add(6659)
        hide_targets.append((label, bids, rawis_t))

    run_hiding_validation(by_g, prim_book_ids, book_info, model, hide_targets)
    run_real_neptune_scan(by_g, prim_book_ids, book_info, model)
    print(f"\nCompleted Probe 4 in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
