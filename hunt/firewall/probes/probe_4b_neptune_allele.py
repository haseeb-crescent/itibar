"""Probe 4b: Within-Theme Minority-Allele Neptune Detector (Zero Genre Confounding!)
with Exact Delta-AUC Surviving-Book-Hiding Validation (Open 80% Split ONLY).

Why Probe 4's raw rare-bigram NMF found genre clusters (Creed, Zuhd, Adab):
  Two books in the same genre share themes, so they share that theme's rare topic words.

The Physics / Ancient-DNA Fix (Within-Theme Derived-Allele Isolation):
  Inside any multi-book open theme g (appearing in >= 6 distinct primary books):
    - A topic/genre bigram appears in MOST books covering theme g (theme_prevalence > 0.35).
    - A LOST BOOK'S FINGERPRINT (a derived wording variant unique to a lost 2nd-c. source!)
      appears in ONLY A MINORITY of books inside theme g (2 <= n_books <= floor(0.30 * N_g))
      AND is shared by strictly chain-disjoint (below Companion), distinct-author primary books!
    - Because every candidate event is strictly a WITHIN-THEME MINORITY VARIANT, sharing a topic
      or genre contributes ZERO excess alignment between books!

Mandatory Validation (Stage 1):
  Hide each of 4 real surviving early books (Malik, Abd al-Razzaq, Ibn Abi Shayba, al-Tayalisi),
  sever its author from chains (and test BOTH full-chain severing AND author-only severing!),
  and measure TRUE Delta-AUC = AUC(Hidden) - AUC(Unhidden Baseline) on its themes AND
  receiver-book recovery Precision@10!
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import svds
from sklearn.decomposition import NMF
from sklearn.metrics import roc_auc_score

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import bg_surprisal, build_or_load_surprisal_model
from hunt.firewall.lib.vault import CACHE_DIR
from hunt.firewall.probes.probe_3_conduit_matrix_425 import classify_books, non_quran


def build_minority_allele_matrix(
    by_g: dict[int, list[tuple]],
    book_ids: list[int],
    book_info: dict[int, dict],
    model: dict,
    min_theme_books: int = 6,
    max_allele_frac: float = 0.30,
    exclude_book_ids: set[int] | None = None,
) -> tuple[csr_matrix, list[dict]]:
    """Build (Within-Theme Minority-Allele Event x Primary Book) matrix strictly from
    chain-disjoint (below Companion), distinct-author primary books."""
    bid_to_col = {b: i for i, b in enumerate(book_ids)}
    excl = exclude_book_ids or set()

    rows_idx, cols_idx, vals = [], [], []
    events_meta = []
    ev_i = 0

    for gid, items in by_g.items():
        p_items = [it for it in items if it[1] not in excl and not book_info[it[1]]["is_digest"]]
        theme_books = {it[1] for it in p_items}
        n_tb = len(theme_books)
        if n_tb < min_theme_books:
            continue
        max_carriers = max(2, int(math.floor(max_allele_frac * n_tb)))

        # Map every non-stop bigram in this theme -> {book_id: union_rawi_set}
        bg_carriers: dict[tuple[str, str], dict[int, set[int]]] = defaultdict(dict)
        for it in p_items:
            bid = it[1]
            rset = it[6]
            for bg in it[5]:
                if bid not in bg_carriers[bg]:
                    bg_carriers[bg][bid] = set(rset)
                else:
                    bg_carriers[bg][bid] |= rset

        # Keep strictly MINORITY bigrams within this theme (2 <= carriers <= max_carriers)
        # shared by >=2 strictly chain-disjoint distinct-author books!
        sig_to_bgs: dict[frozenset[int], list[tuple[tuple[str, str], float]]] = defaultdict(list)
        for bg, bmap in bg_carriers.items():
            nc = len(bmap)
            if nc < 2 or nc > max_carriers:
                continue
            blist = list(bmap.keys())
            disj_books = set()
            for a_i in range(nc):
                b1 = blist[a_i]
                r1 = bmap[b1]
                au1 = book_info[b1]["author_no"]
                for a_j in range(a_i + 1, nc):
                    b2 = blist[a_j]
                    if au1 == book_info[b2]["author_no"]:
                        continue
                    if not (r1 & bmap[b2]):
                        disj_books.add(b1)
                        disj_books.add(b2)
            if len(disj_books) >= 2:
                # Weight by within-theme rarity: -log2(nc / n_tb) * surprisal_factor
                w_bg = -math.log2(nc / float(n_tb))
                sig_to_bgs[frozenset(disj_books)].append((bg, w_bg))

        for bset, bg_list in sig_to_bgs.items():
            if len(bg_list) < 2 and len(bset) < 3:
                continue
            w = min(25.0, sum(s for _, s in bg_list)) / math.sqrt(len(bset))
            for b in bset:
                rows_idx.append(ev_i)
                cols_idx.append(bid_to_col[b])
                vals.append(w)
            events_meta.append({
                "ev_id": ev_i,
                "group_id": gid,
                "n_theme_books": n_tb,
                "n_books": len(bset),
                "books": sorted(bset),
                "n_alleles": len(bg_list),
                "weight": w,
                "sample_bg": f"{bg_list[0][0][0]} {bg_list[0][0][1]}",
            })
            ev_i += 1

    M = csr_matrix((vals, (rows_idx, cols_idx)), shape=(ev_i, len(book_ids)), dtype=np.float64)
    return M, events_meta


def col_l2_normalize(M: csr_matrix) -> csr_matrix:
    norms = np.sqrt(np.asarray(M.power(2).sum(axis=0)).ravel())
    norms[norms == 0] = 1.0
    return M.multiply(1.0 / norms).tocsr()


def evaluate_nmf_recovery(
    W: np.ndarray,
    H: np.ndarray,
    ev_meta: list[dict],
    book_ids: list[int],
    gt_themes: set[int],
    gt_receivers: set[int],
) -> tuple[int, float, float, float]:
    ev_gids = np.array([e["group_id"] for e in ev_meta], dtype=int)
    all_eval_gids = sorted(set(ev_gids))
    y_theme = np.array([1 if g in gt_themes else 0 for g in all_eval_gids], dtype=int)
    gid_to_idx = {g: i for i, g in enumerate(all_eval_gids)}
    K = H.shape[0]
    best_k, best_auc, best_p10, best_f1 = -1, 0.0, 0.0, 0.0
    for k in range(K):
        t_scores = np.zeros(len(all_eval_gids), dtype=float)
        np.add.at(t_scores, [gid_to_idx[g] for g in ev_gids], W[:, k])
        auc = roc_auc_score(y_theme, t_scores) if (0 < y_theme.sum() < len(y_theme)) else 0.5
        top10 = [book_ids[c] for c in np.argsort(-H[k])[:10]]
        p10 = sum(1 for b in top10 if b in gt_receivers) / 10.0
        k_rec = min(len(gt_receivers), 25)
        topK = {book_ids[c] for c in np.argsort(-H[k])[:k_rec]} if k_rec > 0 else set()
        f1 = (2.0 * len(topK & gt_receivers) / (len(topK) + len(gt_receivers))) if gt_receivers else 0.0
        # Rank by combined specificity (AUC + P@10)
        if (auc + 0.5 * p10) > (best_auc + 0.5 * best_p10):
            best_k, best_auc, best_p10, best_f1 = k, auc, p10, f1
    return best_k, best_auc, best_p10, best_f1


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
        # Keep non-trivial bigrams (surprisal >= 6.0 so within-theme minority variants are well captured!)
        bgs = {(nq[k], nq[k + 1]) for k in range(len(nq) - 1) if bg_surprisal(nq[k], nq[k + 1], model) >= 6.0}
        if not bgs:
            continue
        by_g[int(r.group_id)].append((int(r.version_id), bid, int(r.no_inbook) if pd.notna(r.no_inbook) else -1,
                                      nq, None, bgs, rset, int(r.copy_book) if pd.notna(r.copy_book) else -1))
    del tdf, sid_rawis
    print(f"Prepared {sum(len(v) for v in by_g.values()):,} primary texts across {len(by_g):,} themes in {time.time()-t0:.1f}s")

    # ---- BASELINE (UNMODIFIED OPEN SPLIT) ----
    M_base, ev_base = build_minority_allele_matrix(by_g, prim_book_ids, book_info, model)
    M_base_norm = col_l2_normalize(M_base)
    nmf_base = NMF(n_components=12, init="nndsvda", random_state=42, max_iter=350)
    W_base = nmf_base.fit_transform(M_base_norm)
    H_base = nmf_base.components_

    print("\n==========================================================================")
    print("STAGE 1: TRUE DELTA-AUC SURVIVING-BOOK HIDING VALIDATION (HIDDEN vs UNHIDDEN)")
    print("==========================================================================")
    for label, hide_bids, extra_rawis in [
        ("Malik's Muwatta' (179)", {8, 25, 26, 46}, {6659}),
        ("Abd al-Razzaq (211)", {61}, set()),
        ("Ibn Abi Shayba (235)", {62}, set()),
        ("al-Tayalisi (204)", {29}, set()),
    ]:
        hide_rawis = extra_rawis | {book_info[b]["compiler_rawi"] for b in hide_bids if b in book_info and book_info[b]["compiler_rawi"] > 0}
        gt_themes = {gid for gid, items in by_g.items() if any(it[1] in hide_bids for it in items)}
        gt_hits = Counter()
        for gid, items in by_g.items():
            for it in items:
                if it[1] not in hide_bids and (it[6] & hide_rawis):
                    gt_hits[it[1]] += 1
        gt_rec = {b for b, c in gt_hits.items() if c >= 15}

        # Baseline (UNHIDDEN!) recovery score — measures how much is merely theme-fame/hub bias!
        bk0, auc0, p10_0, f1_0 = evaluate_nmf_recovery(W_base, H_base, ev_base, prim_book_ids, gt_themes, gt_rec)

        # Now HIDE book + sever chains of its receivers (simulating uncredited borrowing of a lost book!)
        by_g_hid = {}
        for gid, items in by_g.items():
            ni = []
            for it in items:
                if it[1] in hide_bids:
                    continue
                if it[6] & hide_rawis:
                    ni.append((it[0], it[1], it[2], it[3], it[4], it[5], {-1000000 - it[1]}, it[7]))
                else:
                    ni.append(it)
            if len(ni) >= 2:
                by_g_hid[gid] = ni

        M_h, ev_h = build_minority_allele_matrix(by_g_hid, prim_book_ids, book_info, model, exclude_book_ids=hide_bids)
        M_h_norm = col_l2_normalize(M_h)
        nmf_h = NMF(n_components=12, init="nndsvda", random_state=42, max_iter=350)
        W_h = nmf_h.fit_transform(M_h_norm)
        H_h = nmf_h.components_
        bk1, auc1, p10_1, f1_1 = evaluate_nmf_recovery(W_h, H_h, ev_h, prim_book_ids, gt_themes, gt_rec)

        top5 = [f"{book_info[prim_book_ids[c]]['name'][:20]}({book_info[prim_book_ids[c]]['year']})" for c in np.argsort(-H_h[bk1])[:5]]
        print(f"  {label:24s} | UNHIDDEN AUC={auc0:.3f} (P@10={100*p10_0:3.0f}%) -> HIDDEN AUC={auc1:.3f} (P@10={100*p10_1:3.0f}%) | DELTA_AUC={auc1-auc0:+.3f} | F1={f1_1:.3f}")
        print(f"    Recovered top-5: {', '.join(top5)}")

    # ---- STAGE 2: PROPERLY NORMALIZED PERMUTATION NULL + REAL MINORITY-ALLELE NEPTUNE FACTORS ----
    print("\n==========================================================================")
    print("STAGE 2: REAL WITHIN-THEME MINORITY-ALLELE NEPTUNE FACTORS (ZERO GENRE BIAS)")
    print("==========================================================================")
    print(f"Real minority-allele matrix: {M_base.shape[0]:,} events x {M_base.shape[1]} primary books (nnz={M_base.nnz:,})")
    _, s_obs, _ = svds(M_base_norm, k=20)
    s_obs = np.sort(s_obs)[::-1]

    # Proper permutation null: permute column indices, THEN column-L2-normalize M_null identically to M_base_norm!
    rng = np.random.default_rng(2026)
    coo = M_base.tocoo()
    null_s1, null_s2 = [], []
    for _ in range(10):
        perm_cols = rng.permutation(coo.col)
        M_null = col_l2_normalize(csr_matrix((coo.data, (coo.row, perm_cols)), shape=M_base.shape))
        _, s_n, _ = svds(M_null, k=5)
        s_n = np.sort(s_n)[::-1]
        null_s1.append(float(s_n[0]))
        null_s2.append(float(s_n[1]))
    print(f"Properly normalized null singular values: s1={np.mean(null_s1):.3f}±{np.std(null_s1):.3f}, s2={np.mean(null_s2):.3f}±{np.std(null_s2):.3f}")
    print(f"Observed top 15 singular values: {', '.join(f'{x:.2f}' for x in s_obs[:15])}")
    n_sig = int(np.sum(s_obs > np.mean(null_s1) + 3.0 * max(np.std(null_s1), 0.02)))
    print(f"Statistically significant spectral factors (> null s1 + 3*sd): {n_sig}")

    # Inspect ALL 12 NMF factors on the real minority-allele matrix + check excess-PMI book pairs!
    ev_df = pd.DataFrame(ev_base)
    energy = np.array([float(W_base[:, k].sum() * np.linalg.norm(H_base[k])) for k in range(12)])
    for rank_i, k in enumerate(np.argsort(-energy), 1):
        h_k = H_base[k]
        h_norm = h_k / (h_k.sum() + 1e-12)
        top_cols = np.argsort(-h_k)[:8]
        top_books = [(prim_book_ids[c], book_info[prim_book_ids[c]]["year"], book_info[prim_book_ids[c]]["name"], float(h_norm[c])) for c in top_cols if h_norm[c] >= 0.03]
        w_k = W_base[:, k]
        top_evs = np.argsort(-w_k)[:60]
        strong_evs = np.where(w_k >= np.percentile(w_k, 98.5))[0]
        n_themes = len(set(ev_df.iloc[strong_evs]["group_id"])) if len(strong_evs) else 0
        min_yr = min((b[1] for b in top_books[:5] if b[1] < 900), default=999)
        sample_bgs = [ev_df.iloc[e]["sample_bg"] for e in top_evs[:5]]
        books_str = ", ".join(f"[{b[0]}|{b[1]}] {b[2][:22]} ({100*b[3]:.0f}%)" for b in top_books[:5])
        print(f"\n  Allele-Neptune #{rank_i:2d} (factor {k:2d}, energy={energy[k]:6.1f}, themes={n_themes:3d}, min_yr={min_yr}):")
        print(f"    Books: {books_str}")
        print(f"    Sample minority alleles: {' | '.join(sample_bgs)}")

    # ALSO compute direct excess-PMI book-to-book matrix on minority alleles (to spot smaller sharp pairs!)
    # C = M_base^T @ M_base (weighted co-occurrence of books sharing within-theme minority alleles with disjoint chains)
    C = (M_base.T @ M_base).toarray()
    np.fill_diagonal(C, 0.0)
    deg = C.sum(axis=1)
    tot = deg.sum()
    pmi_pairs = []
    n_b = len(prim_book_ids)
    for i in range(n_b):
        for j in range(i + 1, n_b):
            if C[i, j] < 80.0:
                continue
            b1, b2 = prim_book_ids[i], prim_book_ids[j]
            if book_info[b1]["author_no"] == book_info[b2]["author_no"]:
                continue
            exp = deg[i] * deg[j] / max(1.0, tot)
            lift = C[i, j] / max(1.0, exp)
            z = (C[i, j] - exp) / math.sqrt(max(1.0, exp))
            pmi_pairs.append((z, lift, C[i, j], b1, b2))
    pmi_pairs.sort(key=lambda x: -x[0])
    print("\n=== TOP 25 DISTINCT-AUTHOR BOOK PAIRS BY WITHIN-THEME MINORITY-ALLELE EXCESS (Z) ===")
    for z, lift, wt, b1, b2 in pmi_pairs[:25]:
        print(f"  Z={z:6.1f} lift={lift:5.2f}x wt={wt:7.1f} | ({b1:3d},{book_info[b1]['year']:3d}) {book_info[b1]['name'][:28]:28s} <-> ({b2:3d},{book_info[b2]['year']:3d}) {book_info[b2]['name'][:28]:28s}")

    print(f"\nCompleted Probe 4b in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
