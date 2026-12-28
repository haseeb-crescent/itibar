"""Probe 4c: Theme-Level Chain-Disjoint Verbatim Clique Neptune Detector (Open 80% Split ONLY).

Why Probes 4 & 4b's global book-space NMF had tiny Delta-AUC (+0.00 to +0.05) on hidden books:
  Big surviving books share the same 5 mega-book receivers (Ahmad, Bayhaqi, Nasa'i, Muslim, Ibn Hibban),
  so global book co-occurrence cannot distinguish a hidden book from general canonical fame.

The Sharper Physical Observable — Chain-Disjoint Verbatim Clique Excess:
  Inside any theme g, a hidden/lost book L whose receivers carry independent-looking chains creates
  a DENSE CLIQUE of strictly chain-disjoint (below Companion), distinct-author primary books that
  are ALL mutually near-verbatim (Dice >= 0.78, ExactTract >= 6, rare_bg_bits >= 20)!
  - Under honest pre-160 AH oral branching (8-10%/hop loss), strictly chain-disjoint books rarely
    match at Dice >= 0.78 & ExactTract >= 6 (only ~1-5% of pairs).
  - When a hidden book L sits behind k >= 3 chain-disjoint receivers in theme g, those k books form
    a sudden verbatim clique!

Stage 1 (Mandatory Surviving-Book Hiding Benchmark):
  Hide each of 4 real early books (Malik, Abd al-Razzaq, Ibn Abi Shayba, al-Tayalisi), sever its
  author from chains (testing BOTH:
    (A) Relabelled/Uncredited regime: receivers' chains below Companion severed, simulating Musnad al-Rabi'-style borrowing;
    (B) Author-Erased regime: ONLY the hidden author's rawi_id deleted from chains, keeping all other narrators intact!).
  Measure EXACT UNHIDDEN vs HIDDEN Theme ROC-AUC (TRUE DELTA-AUC!) using the theme's max chain-disjoint
  verbatim clique size / mean clique weight!

Stage 2 (Real Unmodified Open Corpus Scan):
  Rank every open theme by unexplained chain-disjoint verbatim clique size (strictly primary, distinct-author,
  non-Quranic, length >= 12 words, ZERO shared narrator below Companion!), inspect the top 20 unexplained
  cliques, and test whether they cluster by era, region, Companion, or lost 2nd-century teacher!
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    longest_verbatim_tract,
)
from hunt.firewall.lib.vault import CACHE_DIR
from hunt.firewall.probes.probe_3_conduit_matrix_425 import classify_books, non_quran


def fast_dice(c1: Counter, n1: int, c2: Counter, n2: int) -> float:
    if n1 == 0 or n2 == 0 or 2.0 * min(n1, n2) / (n1 + n2) < 0.75:
        return 0.0
    if len(c1) > len(c2):
        c1, c2 = c2, c1
    inter = 0
    for w, v1 in c1.items():
        v2 = c2.get(w)
        if v2:
            inter += v1 if v1 < v2 else v2
    return 2.0 * inter / (n1 + n2)


def score_theme_disjoint_cliques(
    by_g: dict[int, list[tuple]],
    book_info: dict[int, dict],
    exclude_bids: set[int] | None = None,
    sever_rawis_mode: str = "none",  # "none" | "author_only" | "full_chain"
    hide_rawis: set[int] | None = None,
) -> dict[int, dict]:
    """For each open theme g, compute the maximum strictly-chain-disjoint near-verbatim clique score."""
    excl = exclude_bids or set()
    h_rawis = hide_rawis or set()
    out = {}

    for gid, items in by_g.items():
        # Filter to primary books not in excl; keep 1 longest text per book (with union of its chains? No, keep up to 2 texts!)
        reps = []
        by_b = defaultdict(list)
        for it in items:
            if it[1] in excl:
                continue
            by_b[it[1]].append(it)
        if len(by_b) < 2:
            continue
        for bid, blist in by_b.items():
            blist.sort(key=lambda x: -len(x[3]))
            it = blist[0]
            rset = it[6]
            if h_rawis and (rset & h_rawis):
                if sever_rawis_mode == "full_chain":
                    rset = {-1000000 - bid}
                elif sever_rawis_mode == "author_only":
                    rset = rset - h_rawis
            reps.append((it[0], bid, it[2], it[3], it[4], it[5], rset, it[7]))

        m = len(reps)
        # Build adjacency of strictly chain-disjoint, distinct-author, near-verbatim pairs (Dice>=0.78, ExTract>=6)
        adj = defaultdict(set)
        edge_weights = {}
        n_disj_pairs = 0
        for i in range(m):
            _, b1, _, nq1, wc1, rbg1, rs1, cb1 = reps[i]
            au1 = book_info[b1]["author_no"]
            n1 = len(nq1)
            for j in range(i + 1, m):
                _, b2, _, nq2, wc2, rbg2, rs2, cb2 = reps[j]
                if au1 == book_info[b2]["author_no"] or cb1 == b2 or cb2 == b1:
                    continue
                if rs1 & rs2:
                    continue
                n_disj_pairs += 1
                if len(rbg1 & rbg2) < 2:
                    continue
                d = fast_dice(wc1, n1, wc2, len(nq2))
                if d >= 0.78:
                    tr = longest_verbatim_tract(nq1, nq2, allow_gap=0)
                    if tr >= 6:
                        adj[i].add(j)
                        adj[j].add(i)
                        edge_weights[(i, j)] = d

        if not adj:
            out[gid] = {"n_books": m, "n_disj_pairs": n_disj_pairs, "n_verb_edges": 0, "max_deg": 0, "clique_size": 1, "clique_books": [], "mean_dice": 0.0}
            continue

        # Greedy max clique size (exact enough for small degree graphs!) + total disjoint verbatim edges
        best_clique = []
        for u in sorted(adj, key=lambda x: -len(adj[x])):
            clq = [u]
            cands = sorted(adj[u], key=lambda x: -len(adj[x]))
            for v in cands:
                if all(v in adj[w] for w in clq):
                    clq.append(v)
            if len(clq) > len(best_clique):
                best_clique = clq

        clq_bids = [reps[idx][1] for idx in best_clique]
        clq_dices = [
            edge_weights.get((min(u, v), max(u, v)), 0.0)
            for a_i, u in enumerate(best_clique) for v in best_clique[a_i + 1 :]
        ]
        out[gid] = {
            "n_books": m,
            "n_disj_pairs": n_disj_pairs,
            "n_verb_edges": len(edge_weights),
            "max_deg": max(len(v) for v in adj.values()),
            "clique_size": len(best_clique),
            "clique_books": clq_bids,
            "mean_dice": float(np.mean(clq_dices)) if clq_dices else 0.0,
            "sample_text": " ".join(reps[best_clique[0]][3][:22]) if best_clique else "",
        }
    return out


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

    tdf = con.execute(
        """
        SELECT t.version_id, t.group_id, t.book_id, t.no_inbook,
               t.tok_cmp, t.tok_quran, t.chains, t.attrib_chains, t.copy_book
        FROM texts_open t
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 12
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
        if len(nq) < 10:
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
        wc = Counter(nq)
        rbg = {(nq[k], nq[k + 1]) for k in range(len(nq) - 1) if bg_surprisal(nq[k], nq[k + 1], model) >= 7.0}
        by_g[int(r.group_id)].append((int(r.version_id), bid, int(r.no_inbook) if pd.notna(r.no_inbook) else -1,
                                      nq, wc, rbg, rset, int(r.copy_book) if pd.notna(r.copy_book) else -1))
    del tdf, sid_rawis
    print(f"Prepared {sum(len(v) for v in by_g.values()):,} primary len>=12 texts across {len(by_g):,} open themes in {time.time()-t0:.1f}s")

    # Baseline (real unmodified open split)
    base_res = score_theme_disjoint_cliques(by_g, book_info)

    print("\n==========================================================================")
    print("STAGE 1: HIDING-BOOK VALIDATION — THEME-LEVEL CHAIN-DISJOINT CLIQUE SCORE")
    print("==========================================================================")
    for label, hide_bids, extra_rawis in [
        ("Malik's Muwatta' (179)", {8, 25, 26, 46}, {6659}),
        ("Abd al-Razzaq (211)", {61}, set()),
        ("Ibn Abi Shayba (235)", {62}, set()),
        ("al-Tayalisi (204)", {29}, set()),
    ]:
        hide_rawis = extra_rawis | {book_info[b]["compiler_rawi"] for b in hide_bids if b in book_info and book_info[b]["compiler_rawi"] > 0}
        # Evaluate on multi-book themes (>=4 primary books) where the hidden book has >=2 receivers citing it
        gt_themes = set()
        for gid, items in by_g.items():
            n_rec = sum(1 for it in items if it[1] not in hide_bids and (it[6] & hide_rawis))
            if any(it[1] in hide_bids for it in items) and n_rec >= 2:
                gt_themes.add(gid)

        # Compare UNHIDDEN vs HIDDEN (author_only) vs HIDDEN (full_chain relabelled)
        res_auth = score_theme_disjoint_cliques(by_g, book_info, exclude_bids=hide_bids, sever_rawis_mode="author_only", hide_rawis=hide_rawis)
        res_full = score_theme_disjoint_cliques(by_g, book_info, exclude_bids=hide_bids, sever_rawis_mode="full_chain", hide_rawis=hide_rawis)

        eval_gids = sorted(g for g, d in base_res.items() if d["n_books"] >= 4 and g in res_full)
        y = np.array([1 if g in gt_themes else 0 for g in eval_gids], dtype=int)

        def eval_auc(res_dict):
            s = np.array([res_dict[g]["clique_size"] + 0.05 * res_dict[g]["n_verb_edges"] for g in eval_gids], dtype=float)
            p_clq3_pos = float(np.mean([res_dict[g]["clique_size"] >= 3 for g in eval_gids if g in gt_themes]))
            p_clq3_neg = float(np.mean([res_dict[g]["clique_size"] >= 3 for g in eval_gids if g not in gt_themes]))
            return roc_auc_score(y, s), p_clq3_pos, p_clq3_neg

        auc0, p0p, p0n = eval_auc(base_res)
        aucA, pAp, pAn = eval_auc(res_auth)
        aucF, pFp, pFn = eval_auc(res_full)
        print(f"  {label:24s} (gt={int(y.sum()):3d}/{len(y):4d}):")
        print(f"    UNHIDDEN baseline:        AUC={auc0:.3f} | P(clique>=3): pos={100*p0p:4.1f}% vs neg={100*p0n:4.1f}%")
        print(f"    HIDDEN (author-only del): AUC={aucA:.3f} (dAUC={aucA-auc0:+.3f}) | P(clique>=3): pos={100*pAp:4.1f}% vs neg={100*pAn:4.1f}%")
        print(f"    HIDDEN (uncredited copy): AUC={aucF:.3f} (dAUC={aucF-auc0:+.3f}) | P(clique>=3): pos={100*pFp:4.1f}% vs neg={100*pFn:4.1f}%")

    print("\n==========================================================================")
    print("STAGE 2: TOP 20 REAL UNEXPLAINED CHAIN-DISJOINT VERBATIM CLIQUES (OPEN 80%)")
    print("==========================================================================")
    rows = []
    for gid, d in base_res.items():
        if d["clique_size"] >= 3:
            bnames = [f"{book_info[b]['name'][:20]}({book_info[b]['year']})" for b in d["clique_books"]]
            min_yr = min(book_info[b]["year"] for b in d["clique_books"])
            has_rabi = 56 in d["clique_books"]
            rows.append({
                "group_id": gid, "clique_size": d["clique_size"], "n_verb_edges": d["n_verb_edges"],
                "mean_dice": d["mean_dice"], "min_yr": min_yr, "has_rabi": has_rabi,
                "books": ", ".join(bnames), "sample": d["sample_text"],
            })
    cdf = pd.DataFrame(rows).sort_values(["clique_size", "n_verb_edges", "mean_dice"], ascending=False)
    print(f"Total open themes (len>=12) with chain-disjoint verbatim clique >= 3 primary books: {len(cdf)} / {len(base_res)} ({100*len(cdf)/max(1,len(base_res)):.2f}%)")
    if len(cdf):
        print(f"  Of which involve Musnad al-Rabi' (book 56): {cdf['has_rabi'].sum()}")
        print(f"  Of which do NOT involve book 56: {(~cdf['has_rabi']).sum()}")
        print("\nTop 20 real unexplained chain-disjoint verbatim cliques:")
        for r in cdf.head(20).itertuples(index=False):
            tag = "[RABI]" if r.has_rabi else "[SUNNI]"
            print(f"  {tag:7s} clq={r.clique_size} edges={r.n_verb_edges:2d} dice={r.mean_dice:.3f} minYr={r.min_yr:3d} gid={r.group_id:5d} | {r.books}")
            print(f"          {r.sample}")
        cdf.to_parquet(CACHE_DIR / "neptune_cliques_open.parquet", index=False)

    print(f"\nCompleted Probe 4c in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
