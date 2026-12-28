"""Probe 1: Full Five-Community Cross-Sectarian Firewall Map (Open Split & Open Halves ONLY).

Maps textual crossings using our Rajani-calibrated non-mandatory surprisal engine (0/4,803 FP):
  - Communities: Sunni (423 itibar books), Imami (5 OpenITI books + Sulaym),
                 Isma'ili (Da'a'im + Idah), Zaydi (Amali Ahmad + Ahkam al-Hadi + Musnad Zayd [book 55]),
                 Ibadi (Musnad al-Rabi' [book 56] + Mudawwana Abu Ghanim [200 AH] + Jami' Ibn Baraka [362 AH]).
  - Strictly operates on:
      * 80% Open Split of itibar (vault group_ids excluded!)
      * 50% Open Half of every external book (section holdouts excluded, except Idah benchmark!)

Outputs cached in hunt/local/firewall_cache/:
  - ext_x_ext_matches_open.parquet  (all strict cross-book external <-> external hits)
  - ext_x_itibar_matches_open.parquet (all strict external <-> 425-book itibar hits, with top Sunni books & chains)
"""
from __future__ import annotations

import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    score_pair,
    word_surprisal,
)
from hunt.firewall.lib.vault import CACHE_DIR


def non_quran(toks, qmask) -> list[str]:
    if qmask is None:
        return list(toks)
    return [toks[i] for i in range(len(toks)) if i >= len(qmask) or not qmask[i]]


def is_strict_hit(sc: dict) -> bool:
    """Calibrated zero-FP threshold (0/4,803 on Kitab al-Salat null; passes Rajani 2021)."""
    return (
        sc["rare_bg_bits"] >= 30.0
        and sc["max_tract"] >= 4
        and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40)
    )


def run_ext_vs_ext(ext_open: pd.DataFrame, model: dict) -> pd.DataFrame:
    """All-pairs external <-> external matching across the 13 open-half external books."""
    print("\n==========================================================================")
    print("PART A: EXTERNAL <-> EXTERNAL ALL-PAIRS MATRIX (IMAMI / ISMAILI / ZAYDI / IBADI)")
    print("==========================================================================")
    books = sorted(ext_open["book_key"].unique())
    by_book = {bk: ext_open[ext_open["book_key"] == bk].reset_index(drop=True) for bk in books}

    # Build one inverted index per external book (rare bigrams >= 7.5 bits)
    idxs = {}
    toks_map = {}
    for bk, df in by_book.items():
        bg_idx = defaultdict(list)
        tlist = [list(x) for x in df["non_quran_tokens"]]
        toks_map[bk] = tlist
        for i, toks in enumerate(tlist):
            seen = set()
            for k in range(len(toks) - 1):
                bg = (toks[k], toks[k + 1])
                if bg not in seen and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                    seen.add(bg)
                    bg_idx[bg].append(i)
        idxs[bk] = {k: v for k, v in bg_idx.items() if len(v) <= 250}

    all_hits = []
    counts = np.zeros((len(books), len(books)), dtype=int)
    for bi, bA in enumerate(books):
        dfA = by_book[bA]
        tA_list = toks_map[bA]
        commA = str(dfA["community"].iloc[0])
        for bj, bB in enumerate(books):
            if bi == bj:
                continue
            dfB = by_book[bB]
            idxB = idxs[bB]
            tB_list = toks_map[bB]
            commB = str(dfB["community"].iloc[0])
            # Skip same-author Abu Ghanim Sughra <-> Kubra self-overlap in matrix logging? No, keep all for sanity check!
            n_hits = 0
            for i, toks in enumerate(tA_list):
                if len(toks) < 6:
                    continue
                cands = Counter()
                for k in range(len(toks) - 1):
                    lst = idxB.get((toks[k], toks[k + 1]))
                    if lst:
                        for j in lst:
                            cands[j] += 1
                if not cands:
                    continue
                best_sc = None
                best_j = -1
                for j, cnt in cands.most_common(12):
                    if cnt < 2:
                        continue
                    sc = score_pair(toks, tB_list[j], model)
                    comp = sc["rare_bg_bits"] + 0.5 * sc["nonmand_bits"] + 4.0 * sc["max_tract"]
                    if best_sc is None or comp > best_sc["_comp"]:
                        sc["_comp"] = comp
                        best_sc = sc
                        best_j = j
                if best_sc is not None and is_strict_hit(best_sc):
                    n_hits += 1
                    rA = dfA.iloc[i]
                    rB = dfB.iloc[best_j]
                    all_hits.append({
                        "src_book": bA, "src_comm": commA, "src_idx": int(rA["report_idx"]),
                        "src_sec": str(rA["section_title"]), "src_isnad": str(rA["isnad_text"])[:300],
                        "src_raw": str(rA["raw_text"])[:300], "src_n": len(toks),
                        "tgt_book": bB, "tgt_comm": commB, "tgt_idx": int(rB["report_idx"]),
                        "tgt_sec": str(rB["section_title"]), "tgt_isnad": str(rB["isnad_text"])[:300],
                        "tgt_raw": str(rB["raw_text"])[:300], "tgt_n": len(tB_list[best_j]),
                        **{k: v for k, v in best_sc.items() if k != "_comp"},
                    })
            counts[bi, bj] = n_hits

    # Print compact matrix
    hdr = f"{'Source (Open n)':26s} " + " ".join(f"{b[:6]:>6s}" for b in books)
    print(hdr)
    print("-" * len(hdr))
    for bi, bA in enumerate(books):
        nA = len(by_book[bA])
        row_s = " ".join(f"{counts[bi, bj]:6d}" if bi != bj else "     -" for bj in range(len(books)))
        print(f"{bA[:18]:18s}({nA:5d}) {row_s}")

    hits_df = pd.DataFrame(all_hits)
    hits_df.to_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet", index=False)
    print(f"\nSaved {len(hits_df):,} external <-> external strict hits.")
    return hits_df


def run_ext_vs_itibar(ext_open: pd.DataFrame, model: dict) -> pd.DataFrame:
    """Two-stage exact retrieval: match all open external reports against ALL 425 open-split itibar books!"""
    t0 = time.time()
    print("\n==========================================================================")
    print("PART B: EXTERNAL (IMAMI / ISMAILI / ZAYDI / IBADI) <-> ALL 425 ITIBAR BOOKS")
    print("==========================================================================")
    con = get_con(4)
    print("Loading open-split itibar texts (non-Quranic tokens, len >= 6)...")
    it_df = con.execute(
        """
        SELECT
            t.version_id, t.group_id, t.book_id, b.name AS book_name, b.year AS book_year,
            t.no_inbook, t.tok_cmp, t.tok_quran, t.companions,
            CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                 WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END AS sanad_id
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    # Keep best (longest) text per (group_id, book_id) to speed up Stage 2 while retaining 100% of all 425 books!
    # Wait: keep up to 2 distinct versions per (group_id, book_id) for books with multiple recensions/chains (especially early books <= 261)
    print(f"Loaded {len(it_df):,} open itibar full texts across {it_df['book_id'].nunique()} books, {it_df['group_id'].nunique():,} themes.")

    # Build Stage-1 theme-level rare-bigram index AND Stage-2 per-theme text pool
    gid_bg_idx: dict[tuple[str, str], list[int]] = defaultdict(list)
    theme_texts: dict[int, list[tuple]] = defaultdict(list)

    # Deduplicate exact identical token lists within (group_id, book_id) while preserving distinct versions!
    seen_gb_sig = set()
    gid_bgs_seen: dict[int, set[tuple[str, str]]] = defaultdict(set)

    for r in it_df.itertuples(index=False):
        gid = int(r.group_id)
        bid = int(r.book_id)
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5:
            continue
        sig = (gid, bid, len(nq), nq[0], nq[-1], nq[len(nq) // 2])
        if sig in seen_gb_sig:
            continue
        seen_gb_sig.add(sig)
        byr = int(r.book_year) if pd.notna(r.book_year) else 999
        no_ib = int(r.no_inbook) if pd.notna(r.no_inbook) else -1
        sid = int(r.sanad_id) if pd.notna(r.sanad_id) else -1
        comps = list(r.companions) if r.companions is not None else []
        theme_texts[gid].append((int(r.version_id), bid, str(r.book_name), byr, no_ib, sid, comps, nq))

        gb_set = gid_bgs_seen[gid]
        for k in range(len(nq) - 1):
            bg = (nq[k], nq[k + 1])
            if bg not in gb_set and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                gb_set.add(bg)
                gid_bg_idx[bg].append(gid)

    # Prune overly broad bigrams
    gid_bg_idx = {k: v for k, v in gid_bg_idx.items() if len(v) <= 250}
    del gid_bgs_seen, seen_gb_sig, it_df
    print(f"Stage-1 theme inverted index ready in {time.time()-t0:.1f}s ({len(gid_bg_idx):,} rare bigrams across {len(theme_texts):,} themes)")

    # Run all open external reports through Stage 1 -> Stage 2!
    matches = []
    t1 = time.time()
    n_ext = len(ext_open)
    for idx_r, row in enumerate(ext_open.itertuples(index=False)):
        toks = list(row.non_quran_tokens)
        if len(toks) < 6:
            continue
        cand_gids = Counter()
        for k in range(len(toks) - 1):
            lst = gid_bg_idx.get((toks[k], toks[k + 1]))
            if lst:
                for g in lst:
                    cand_gids[g] += 1
        if not cand_gids:
            continue

        # Take top 8 candidate themes with >=2 shared rare bigrams
        best_sc = None
        best_item = None
        best_gid = -1
        # Also track best EARLY (<=265 AH) Sunni book match in the winning theme!
        best_early_sc = None
        best_early_item = None

        top_gids = [g for g, c in cand_gids.most_common(8) if c >= 2]
        if not top_gids:
            continue

        for g in top_gids:
            # Fast pre-filter inside theme: check rare bigram count before full DP tract
            t_set = {(toks[k], toks[k + 1]) for k in range(len(toks) - 1)}
            scored_in_theme = []
            for item in theme_texts[g]:
                it_toks = item[7]
                ov = 0
                for k in range(len(it_toks) - 1):
                    if (it_toks[k], it_toks[k + 1]) in t_set:
                        ov += 1
                if ov >= 2:
                    scored_in_theme.append((ov, item))
            scored_in_theme.sort(key=lambda x: -x[0])
            # Score top 20 texts in this theme (plus top 8 early <=265 AH texts!)
            pool = [it for _, it in scored_in_theme[:20]]
            early_pool = [it for _, it in scored_in_theme if it[3] <= 265][:8]
            seen_v = {it[0] for it in pool}
            for it in early_pool:
                if it[0] not in seen_v:
                    pool.append(it)
                    seen_v.add(it[0])

            for item in pool:
                sc = score_pair(toks, item[7], model)
                comp = sc["rare_bg_bits"] + 0.5 * sc["nonmand_bits"] + 4.0 * sc["max_tract"]
                if best_sc is None or comp > best_sc["_comp"]:
                    sc["_comp"] = comp
                    best_sc = sc
                    best_item = item
                    best_gid = g
                if item[3] <= 265 and item[1] not in (55, 56):
                    if best_early_sc is None or comp > best_early_sc["_comp"]:
                        sc_e = dict(sc)
                        sc_e["_comp"] = comp
                        best_early_sc = sc_e
                        best_early_item = item

        if best_sc is not None and is_strict_hit(best_sc):
            matches.append({
                "ext_book": str(row.book_key),
                "ext_comm": str(row.community),
                "ext_death": int(row.death_ah),
                "ext_idx": int(row.report_idx),
                "ext_sec": str(row.section_title),
                "ext_isnad": str(row.isnad_text)[:350],
                "ext_raw": str(row.raw_text)[:350],
                "ext_n": len(toks),
                "group_id": best_gid,
                "best_vid": best_item[0],
                "best_book_id": best_item[1],
                "best_book_name": best_item[2],
                "best_book_year": best_item[3],
                "best_no_inbook": best_item[4],
                "best_sanad_id": best_item[5],
                "best_companions": ",".join(best_item[6]),
                "best_matn": " ".join(best_item[7][:40]),
                "early_book_id": best_early_item[1] if best_early_item else -1,
                "early_book_name": best_early_item[2] if best_early_item else "",
                "early_book_year": best_early_item[3] if best_early_item else -1,
                "early_dice": best_early_sc["dice"] if best_early_sc else 0.0,
                "early_rare_bg_bits": best_early_sc["rare_bg_bits"] if best_early_sc else 0.0,
                **{k: v for k, v in best_sc.items() if k != "_comp"},
            })
        if (idx_r + 1) % 5000 == 0:
            print(f"  processed {idx_r+1:,}/{n_ext:,} external open reports ({len(matches):,} strict hits so far, {time.time()-t1:.1f}s)")

    mdf = pd.DataFrame(matches)
    mdf.to_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet", index=False)
    print(f"\nFinished matching {n_ext:,} external open reports against 425 itibar books in {time.time()-t1:.1f}s -> {len(mdf):,} strict hits!")

    # Summary by external book
    print("\n=== SUMMARY OF EXTERNAL (OPEN HALF) <-> ITIBAR (OPEN 80%) STRICT HITS ===")
    print(f"{'External Book':24s} {'Comm':11s} {'OpenN':>6s} {'Hits':>6s} {'Rate%':>6s} {'HiVerb':>6s} {'MedBits':>7s} {'MedTract':>8s} {'Top Early Sunni Book (<=265 AH)':36s}")
    print("-" * 120)
    for bk in sorted(ext_open["book_key"].unique()):
        n_bk = int((ext_open["book_key"] == bk).sum())
        comm = str(ext_open[ext_open["book_key"] == bk]["community"].iloc[0])
        sub = mdf[mdf["ext_book"] == bk]
        n_h = len(sub)
        hi = int(((sub["scont"] >= 0.65) & (sub["max_tract"] >= 6)).sum()) if n_h else 0
        mb = float(sub["rare_bg_bits"].median()) if n_h else 0.0
        mt = float(sub["exact_tract"].median()) if n_h else 0.0
        if n_h:
            esub = sub[sub["early_book_id"] > 0]
            top_e = esub["early_book_name"].value_counts().head(1)
            top_s = f"{top_e.index[0][:28]} ({int(top_e.iloc[0])})" if len(top_e) else "-"
        else:
            top_s = "-"
        print(f"{bk:24s} {comm:11s} {n_bk:6d} {n_h:6d} {100*n_h/max(1,n_bk):5.2f}% {hi:6d} {mb:7.1f} {mt:8.1f} {top_s}")

    return mdf


def main() -> None:
    t0 = time.time()
    model = build_or_load_surprisal_model()
    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext_open = ext[~ext["is_holdout"]].reset_index(drop=True)
    print(f"Loaded {len(ext_open):,} OPEN-HALF external reports across {ext_open['book_key'].nunique()} books (locked holdout strictly excluded!).")

    run_ext_vs_ext(ext_open, model)
    run_ext_vs_itibar(ext_open, model)
    print(f"\nProbe 1 total elapsed: {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
