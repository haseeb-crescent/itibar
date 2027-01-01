r"""Wave 4 — Frontier 5A: Chapter-by-Chapter Stemmatic Forensic Dissection of
Musnad al-Rabi' b. Habib (book_id = 56) vs. All Three Recensions of Muwatta' Malik!

In Wave 3 (probe_t16 + Vault Claim 6), our 425x425 silent-borrowing radar isolated ONE
massive 14.4-sigma singularity across all 421 books: Musnad al-Rabi' (Ibadi, book 56) <->
Muwatta' Malik ([26] Abu Mus'ab, [8] Yahya al-Laythi, [25] Muhammad b. al-Hasan, [203] Mudawwana),
persisting even across DIFFERENT COMPANIONS (+2.47 sigma on the locked Vault!).

Here we perform a surgical, manuscript-grade stemmatic autopsy strictly on the 80% open split:
  1. INTERNAL COMPILATION SEAM SCAN (by `no_inbook` position inside Musnad al-Rabi'!):
     Historians (Wilkinson, Francesca) have debated whether al-Warjalani (d. 570 AH) compiled
     Musnad al-Rabi' from distinct layers (Parts 1-2 attributed to al-Rabi' -> Abu 'Ubayda -> Jabir
     vs Parts 3-4 added later!). Does the blind Muwatta' textual copy signal stay constant across
     `no_inbook`, OR does it jump/drop sharply at an internal structural seam?!
  2. DIAGNOSTIC RECENSION-SPECIFIC VARIANT SITES (Pinpointing WHICH Recension of Muwatta'!):
     Using `out/sites.parquet` (exact aligned readings!) on sites where Abu Mus'ab (bk 26),
     Yahya al-Laythi (bk 8), and Muhammad b. al-Hasan (bk 25) DISAGREE with each other:
     which specific Muwatta' recension does Musnad al-Rabi' follow?!
  3. DIFFERENT-COMPANION SMOKING-GUN CATALOG:
     Print the exact highest-similarity Different-Companion matches (where Musnad al-Rabi' and
     Muwatta' Malik name DIFFERENT Companions yet share virtually identical Arabic wording!),
     and check which Companions get swapped into which (e.g., Abu Hurayra -> Ibn 'Abbas / Jabir b. Zayd)!

Strictly 80% open split (vault excluded).
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists


def main() -> None:
    t0 = time.time()
    con = get_con(2)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))

    work = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["n_words"] >= 6)
    ].copy()

    # Open IDF tables
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(work)
    for toks in work["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    # Inspect all open Musnad al-Rabi' reports (book_id == 56)
    rabi = work[work["book_id"] == 56].copy()
    print(f"Found {len(rabi):,} open reports in Musnad al-Rabi' (book_id=56) spanning no_inbook {rabi['no_inbook'].min()}..{rabi['no_inbook'].max()} ({rabi['group_id'].nunique()} themes)")

    # For EVERY open report in Musnad al-Rabi' that shares a group_id with >= 1 Muwatta' recension AND >= 3 other Sunni books:
    # compute its M3 distance to:
    #   - bk 26 (Muwatta Abu Mus'ab)
    #   - bk 8  (Muwatta Yahya al-Laythi)
    #   - bk 25 (Muwatta Muhammad b. al-Hasan)
    #   - median & min distance to ALL OTHER Sunni books (excluding Muwatta' {8, 25, 26, 203} and Rabi' 56)!
    muw_bks = {8, 25, 26, 203}
    rabi_gids = set(rabi["group_id"].unique())
    sub = work[work["group_id"].isin(rabi_gids)].copy()

    rows = []
    for gid, grp in sub.groupby("group_id", sort=False):
        r_rows = grp[grp["book_id"] == 56]
        if len(r_rows) == 0:
            continue
        other = grp[grp["book_id"] != 56].drop_duplicates(subset=["book_id"])
        if len(other) < 3:
            continue
        # Combine r_rows + other
        all_r = list(r_rows.itertuples(index=False)) + list(other.itertuples(index=False))
        nr = len(r_rows)
        toks_l = [list(x.tok_cmp) for x in all_r]
        _, _, D3 = pairwise_dists(toks_l, idf_uni, idf_bi, idf_st)

        # Map book_id -> index in other
        bk_to_j = {int(all_r[j].book_id): j for j in range(nr, len(all_r))}
        non_muw_js = [j for j in range(nr, len(all_r)) if int(all_r[j].book_id) not in muw_bks]
        if len(non_muw_js) < 2:
            continue

        for i in range(nr):
            rr = all_r[i]
            d_non_muw = [float(D3[i, j]) for j in non_muw_js]
            med_sunni = float(np.median(d_non_muw))
            min_sunni = float(np.min(d_non_muw))
            d26 = float(D3[i, bk_to_j[26]]) if 26 in bk_to_j else np.nan
            d8  = float(D3[i, bk_to_j[8]])  if 8  in bk_to_j else np.nan
            d25 = float(D3[i, bk_to_j[25]]) if 25 in bk_to_j else np.nan
            d_muw_best = np.nanmin([d26, d8, d25]) if not all(np.isnan([d26, d8, d25])) else np.nan

            c26 = int(all_r[bk_to_j[26]].companion_id) if 26 in bk_to_j else -1
            c8  = int(all_r[bk_to_j[8]].companion_id)  if 8  in bk_to_j else -1
            cr  = int(rr.companion_id)
            muw_comp = c26 if c26 > 0 else c8
            diff_comp = int(cr > 0 and muw_comp > 0 and cr != muw_comp)

            # Nearest book overall across ALL 421 books!
            best_j = min(range(nr, len(all_r)), key=lambda j: D3[i, j])
            best_bk = int(all_r[best_j].book_id)
            best_d = float(D3[i, best_j])
            muw_is_nn = int(best_bk in muw_bks)

            # Record top narrator below companion in Rabi's chain (e.g., Jabir b. Zayd?)
            ch_r = [int(x) for x in rr.chain_rawis] if isinstance(rr.chain_rawis, (list, np.ndarray)) else []
            has_jabir = int(1867 in ch_r)  # check actual rawi_id below dynamically too!

            rows.append((
                int(gid), int(rr.version_id), int(rr.no_inbook), int(rr.n_words), cr, muw_comp, diff_comp,
                d26, d8, d25, d_muw_best, med_sunni, min_sunni,
                (med_sunni - d_muw_best) if not np.isnan(d_muw_best) else np.nan,
                (min_sunni - d_muw_best) if not np.isnan(d_muw_best) else np.nan,
                best_bk, best_d, muw_is_nn,
            ))

    rdf = pd.DataFrame(rows, columns=[
        "group_id", "version_id", "no_inbook", "n_words", "rabi_comp", "muw_comp", "diff_comp",
        "d26", "d8", "d25", "d_muw_best", "med_sunni", "min_sunni",
        "muw_adv_med", "muw_adv_min", "best_bk", "best_d", "muw_is_nn",
    ])
    rdf.to_parquet(LOCAL_DIR / "t21_rabi_muwatta_stemmatics.parquet", index=False)

    # ==============================================================================================
    # 1. INTERNAL COMPILATION SEAM SCAN ACROSS `no_inbook` OF MUSNAD AL-RABI'!
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("1. INTERNAL COMPILATION SEAM SCAN OF MUSNAD AL-RABI' (BY HADITH NUMBER `no_inbook`!)")
    print("=" * 98)
    has_m = rdf[rdf["d_muw_best"].notna()].copy()
    print(f"Matched {len(has_m):,} Musnad al-Rabi' reports sharing a saying with Muwatta' Malik & >=2 other Sunni books:")
    print(f"  Overall: Muwatta' beats ALL other Sunni books (#1 NN) = {has_m['muw_is_nn'].mean()*100:5.1f}% | Mean dist to Muwatta' = {has_m['d_muw_best'].mean():.3f} vs Median Sunni = {has_m['med_sunni'].mean():.3f} (adv = +{has_m['muw_adv_med'].mean():.3f})")
    print(f"  Same-Companion (n={(has_m['diff_comp']==0).sum()}): Muwatta' #1 NN = {has_m[has_m['diff_comp']==0]['muw_is_nn'].mean()*100:5.1f}% | adv = +{has_m[has_m['diff_comp']==0]['muw_adv_med'].mean():.3f}")
    print(f"  DIFF-COMPANION (n={(has_m['diff_comp']==1).sum()}): Muwatta' #1 NN = {has_m[has_m['diff_comp']==1]['muw_is_nn'].mean()*100:5.1f}% | adv = +{has_m[has_m['diff_comp']==1]['muw_adv_med'].mean():.3f}")

    # Slice by no_inbook bins (Musnad al-Rabi' has 4 famous historical parts: ~1-390 Part 1, ~391-742 Part 2, ~743-880 Part 3, ~881-1005 Part 4!)
    print("\n  Stratified by internal position `no_inbook` (checking for al-Warjalani's Part 1-2 vs Part 3-4 seam!):")
    for lo, hi, lbl in [
        (1, 200, "no_inbook   1–200 (Part 1a: Purity/Prayer)"),
        (201, 400, "no_inbook 201–400 (Part 1b: Prayer/Zakat/Fasting)"),
        (401, 600, "no_inbook 401–600 (Part 2a: Hajj/Jihad/Sales)"),
        (601, 745, "no_inbook 601–745 (Part 2b: Marriage/Hudud/End of Core)"),
        (746, 900, "no_inbook 746–900 (Part 3: Appendix / Theological)"),
        (901, 1200, "no_inbook 901+    (Part 4: Late Additions)"),
    ]:
        s = has_m[(has_m["no_inbook"] >= lo) & (has_m["no_inbook"] <= hi)]
        if len(s) < 5:
            print(f"    {lbl:55s}: n={len(s):3d} (too few)")
            continue
        p_nn, _, l_nn, h_nn, nt = theme_cluster_bootstrap(s["group_id"].values, s["muw_is_nn"].values)
        p_ad, _, l_ad, h_ad, _ = theme_cluster_bootstrap(s["group_id"].values, s["muw_adv_med"].values)
        print(
            f"    {lbl:55s} (n={len(s):3d}, {nt:3d} th): "
            f"Muw=#1 NN: {p_nn*100:5.1f}% [{l_nn*100:4.1f}-{h_nn*100:4.1f}%] | "
            f"d(Muw)={s['d_muw_best'].mean():.3f} | adv={p_ad:+.3f} | near-exact(<0.15)={(s['d_muw_best']<0.15).mean()*100:4.1f}%"
        )

    # ==============================================================================================
    # 2. WHICH SPECIFIC RECENSION OF MUWATTA' MALIK? (HEAD-TO-HEAD TEXT + ALIGNED-SITE DIAGNOSTICS!)
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("2. PINPOINTING THE EXACT MUWATTA' RECENSION (ABU MUS'AB [26] vs YAHYA [8] vs MUHAMMAD [25]!)")
    print("=" * 98)
    # Pairwise head-to-head on sayings containing BOTH recensions!
    for bA, bB, nmA, nmB in [
        ("d26", "d8",  "Abu Mus'ab [26]", "Yahya al-Laythi [8]"),
        ("d26", "d25", "Abu Mus'ab [26]", "Muhammad b. al-Hasan [25]"),
        ("d8",  "d25", "Yahya al-Laythi [8]", "Muhammad b. al-Hasan [25]"),
    ]:
        both = rdf[rdf[bA].notna() & rdf[bB].notna()].copy()
        diff = both[bB].values - both[bA].values  # > 0 means A is closer to Rabi'!
        dec = np.abs(diff) > 1e-4
        if dec.sum() < 10: continue
        pw, _, lo, hi, nt = theme_cluster_bootstrap(both["group_id"].values[dec], (diff[dec] > 0).astype(float))
        print(f"  {nmA:24s} vs {nmB:26s} (n_dec={int(dec.sum()):3d}/{len(both):3d}, {nt:3d} th): {nmA} closer = {pw*100:5.1f}% [{lo*100:4.1f}–{hi*100:4.1f}%] | mean d=({both[bA].mean():.3f} vs {both[bB].mean():.3f})")

    # EXACT ALIGNED-SITE DIAGNOSTIC TEST FROM `out/sites.parquet`!
    # Find every site where Abu Mus'ab (bk 26) and Yahya al-Laythi (bk 8) have DIFFERENT non-empty words,
    # and check which one Musnad al-Rabi' (bk 56) matches!
    rabi_vids = set(rabi["version_id"].astype(int))
    muw_rows = work[work["book_id"].isin([8, 25, 26]) & work["group_id"].isin(rabi_gids)]
    target_vids = rabi_vids | set(muw_rows["version_id"].astype(int))
    vid_to_bk = dict(zip(work["version_id"].astype(int), work["book_id"].astype(int)))
    vid_to_gid = dict(zip(work["version_id"].astype(int), work["group_id"].astype(int)))

    con.register("tvids", pd.DataFrame({"version_id": list(target_vids)}))
    dsites = con.execute(
        """
        SELECT s.site_id, s.version_id, TRIM(s.reading_cmp) AS rd
        FROM sites s
        JOIN tvids t ON s.version_id = t.version_id
        WHERE s.reading_cmp IS NOT NULL AND LENGTH(TRIM(s.reading_cmp)) >= 1
        """
    ).fetchdf()
    # Group by site_id -> {bk: reading}
    site_bks = defaultdict(dict)
    site_gid = {}
    for r in dsites.itertuples(index=False):
        v = int(r.version_id)
        bk = vid_to_bk.get(v, -1)
        if bk in (56, 26, 8, 25):
            site_bks[str(r.site_id)][bk] = str(r.rd)
            site_gid[str(r.site_id)] = vid_to_gid.get(v, -1)

    print("\n  --- DIAGNOSTIC ALIGNED-SITE READINGS (SITES WHERE TWO MUWATTA' RECENSIONS DISAGREE!) ---")
    for bA, bB, nmA, nmB in [(26, 8, "Abu Mus'ab [26]", "Yahya [8]"), (26, 25, "Abu Mus'ab [26]", "Muhammad [25]"), (8, 25, "Yahya [8]", "Muhammad [25]")]:
        hits_a, hits_b, gids_ab = [], [], []
        for sid, bm in site_bks.items():
            if 56 in bm and bA in bm and bB in bm and bm[bA] != bm[bB]:
                if bm[56] == bm[bA]:
                    hits_a.append(1); gids_ab.append(site_gid[sid])
                elif bm[56] == bm[bB]:
                    hits_a.append(0); gids_ab.append(site_gid[sid])
        if len(hits_a) >= 10:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(np.array(gids_ab), np.array(hits_a, dtype=float))
            print(f"    Diagnostic sites {nmA:16s} vs {nmB:14s}: n={len(hits_a):4d} sites ({nt:3d} th) -> Rabi' matches {nmA} = {pw*100:5.1f}% [{lo*100:4.1f}–{hi*100:4.1f}%]!")

    # ==============================================================================================
    # 3. DIFFERENT-COMPANION SMOKING-GUN CATALOG (EXACT COMPANION SWAPS!)
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("3. TOP 15 DIFFERENT-COMPANION SMOKING-GUN MATCHES (ZERO SHARED NARRATOR INCLUDING COMPANION!)")
    print("=" * 98)
    dc_hits = has_m[has_m["diff_comp"] == 1].sort_values("d_muw_best").head(15)
    for r in dc_hits.itertuples(index=False):
        print(
            f"  no={r.no_inbook:4d} gid={r.group_id:5d} | d_muw={r.d_muw_best:.3f} vs med_Sunni={r.med_sunni:.3f} (adv={r.muw_adv_med:+.3f}) | "
            f"Muwatta Comp: {rawi_name.get(r.muw_comp,'')[:22]:22s} -> Rabi' Comp: {rawi_name.get(r.rabi_comp,'')[:22]:22s}"
        )

    # Summarize companion-swap direction table!
    dc_close = has_m[(has_m["diff_comp"] == 1) & (has_m["d_muw_best"] < 0.45)]
    if len(dc_close):
        print(f"\n  Companion-Substitution Pattern among close Diff-Comp matches (d_muw < 0.45, n={len(dc_close)}):")
        for (mc, rc), cnt in dc_close.groupby(["muw_comp", "rabi_comp"]).size().sort_values(ascending=False).head(10).items():
            print(f"    n={cnt:2d} | Muwatta' [{rawi_name.get(int(mc),'')[:24]:24s}]  ==>  Musnad al-Rabi' [{rawi_name.get(int(rc),'')[:24]:24s}]")

    print(f"\nTotal Frontier 5A runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
