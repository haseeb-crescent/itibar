"""Moonshot 6: Forensic Autopsy of High-Graft Trusted Narrators + Full 425 x 425 All-Books
Silent-Borrowing / Harmonization Radar!

Two deep investigations strictly on the 80% open split (vault excluded):

Part A — Forensic Autopsy of Top High-GraftE Rank 1-4 (Trusted) Narrators:
  In Probe T3, our 99%-accurate forger detector (GraftE) stayed quiet on almost all trusted
  narrators — EXCEPT for a handful of late-3rd-century rank 1-4 narrators who spiked!
  (e.g., Safwan b. Salih d.238, Muhammad b. 'Abd al-Salam d.286, Ibrahim b. Muhammad b. Nuh d.295, etc.)
  Here we crack those top 15 trusted narrators wide open:
    - Which exact books carry their high-GraftE reports?
    - Which exact donor book / donor branch do their texts jump into?
    - Is it ONE late compiler harmonizing texts to canonical books (e.g., al-Tabarani / al-Bayhaqi /
      Ibn 'Asakir copying a famous book's wording onto a rare regional chain), OR is it a genuine
      chain-swapping narrator?!

Part B — THE FULL 425 x 425 ALL-BOOKS SILENT-BORROWING / HARMONIZATION RADAR:
  In Wave 1-2 we caught ONE massive sectarian bridge by hand: Musnad al-Rabi' (Ibadi) <-> Muwatta' Malik!
  Now scan EVERY pair of books (B1, B2) across ALL 425 books in the corpus (open split)!
  STRICT ZERO-CHAIN-OVERLAP RULE:
    In every open theme g, compare witness w1 in Book B1 and witness w2 in Book B2 ONLY when:
      1. w1 and w2 share ZERO narrators below the Companion (strictly chain-disjoint below Companion!),
      2. Even better: ALSO run a **DIFFERENT-COMPANION** cross-book check (ZERO shared narrators including Companion!)
         to catch compilers literally pasting text across completely unrelated chains!!
    Standardize M3 distance within each theme (z-score < 0 = anomalously close given ZERO chain overlap!),
    and compute the exact z-score & t-statistic for every book pair (B1, B2) with n_themes >= 8!
  Which book pairs in Islamic history are secretly borrowing/harmonizing texts behind disjoint chains?!

Strictly 80% open split (vault excluded).
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, get_con
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_rank = dict(zip(rawis["rawi_id"].astype(int), rawis["rank_no"].astype(int)))
    books = con.execute("SELECT book_id, name, year FROM books").fetchdf().set_index("book_id")
    bname = books["name"].to_dict()
    byear = books["year"].to_dict()

    # ==============================================================================================
    # PART A: FORENSIC AUTOPSY OF TOP HIGH-GRAFTE RANK 1-4 (TRUSTED) NARRATORS!
    # ==============================================================================================
    print("=" * 98)
    print("PART A: FORENSIC AUTOPSY OF TOP HIGH-GRAFTE TRUSTED (RANK 1-4) NARRATORS")
    print("=" * 98)
    t3 = pd.read_parquet(LOCAL_DIR / "t3_witness_graft.parquet")
    t11 = pd.read_parquet(LOCAL_DIR / "t11_bayesian_spr_leaves.parquet")
    # Merge witness chain + book + text metadata
    vid_meta = open_df.set_index("version_id")[["book_id", "book_year", "chain_rawis", "n_words", "tok_cmp"]]

    # Compute narrator-level mean GraftE among strictly rank 1-4 narrators (appearing in >= 15 themes!)
    # Use graft_fe (within-theme & LCA-era fixed effect!)
    t3_tr = t3[t3["all_trusted"] == 1].copy()
    # Map each witness to its chain narrators
    narr_grafts = defaultdict(list)
    narr_books = defaultdict(Counter)
    narr_vids = defaultdict(list)
    vid_to_ch = {}
    for vid, ch in zip(open_df["version_id"], open_df["chain_rawis"]):
        if isinstance(ch, (list, np.ndarray)):
            vid_to_ch[int(vid)] = [int(x) for x in ch]
    vid_to_bk = dict(zip(open_df["version_id"].astype(int), open_df["book_id"].astype(int)))

    # Also merge t11 Bayesian SPR log_bf_graft by version_id!
    t3_tr = t3_tr.merge(t11[["version_id", "log_bf_graft", "max_spr_lr", "post_true_edge"]], on="version_id", how="left")

    # Compute theme fixed effect for graft_energy
    t3_tr["g_fe"] = t3_tr["graft_energy"] - t3_tr.groupby("group_id")["graft_energy"].transform("mean")

    for r in t3_tr.itertuples(index=False):
        vid = int(r.version_id)
        ch = vid_to_ch.get(vid, [])
        bk = vid_to_bk.get(vid, -1)
        for rid in ch[:-1]:  # exclude companion
            if 1 <= rawi_rank.get(rid, 99) <= 4:
                narr_grafts[rid].append((float(r.graft_energy), float(r.g_fe), int(r.group_id), vid, bk, float(r.max_spr_lr) if pd.notna(r.max_spr_lr) else np.nan))
                narr_books[rid][bk] += 1

    # Rank trusted narrators with >= 15 distinct themes by mean graft_e!
    cand_narrs = []
    for rid, lst in narr_grafts.items():
        gids = {x[2] for x in lst}
        if len(gids) < 15:
            continue
        arr_g = np.array([x[0] for x in lst])
        arr_fe = np.array([x[1] for x in lst])
        arr_lr = np.array([x[5] for x in lst if not np.isnan(x[5])])
        top_bk, top_bk_cnt = narr_books[rid].most_common(1)[0]
        top_bk_share = top_bk_cnt / len(lst)
        cand_narrs.append((
            rid, rawi_dy.get(rid, -1), rawi_rank.get(rid, -1), len(lst), len(gids),
            float(arr_g.mean()), float(arr_fe.mean()), float((arr_g > 0.25).mean()),
            float(arr_lr.mean()) if len(arr_lr) else np.nan,
            top_bk, top_bk_share,
        ))
    ndf = pd.DataFrame(cand_narrs, columns=[
        "rawi_id", "dy", "rank", "n_rep", "n_th", "mean_graft", "mean_g_fe", "frac_gt025",
        "mean_bayes_lr", "top_book", "top_book_share",
    ]).sort_values("mean_graft", ascending=False)

    print(f"Evaluated {len(ndf):,} trusted (rank 1-4) narrators with >= 15 open themes.")
    print("Top 15 highest-GraftE TRUSTED (rank 1-4) narrators — checking BOOK CONCENTRATION & BAYESIAN SPR:")
    for r in ndf.head(15).itertuples(index=False):
        bn = str(bname.get(r.top_book, ""))[:26]
        print(
            f"  rawi={r.rawi_id:5d} (d.{r.dy:3d},rk={r.rank}) {rawi_name.get(r.rawi_id,'')[:24]:24s} | "
            f"n={r.n_rep:3d} ({r.n_th:3d}th) | GraftE={r.mean_graft:+.3f} (FE={r.mean_g_fe:+.3f}) | "
            f"BayesLR={r.mean_bayes_lr:+5.2f} | top_bk={r.top_book:3d} ({r.top_book_share*100:4.0f}% {bn})"
        )

    # Check specifically WHICH books dominate the top 15 trusted high-GraftE narrators, AND check
    # what DONOR books their highest-GraftE texts jump into!
    top10_rids = set(ndf.head(10)["rawi_id"].values)
    # Build quick lookup for open IDF
    work = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["book_year"] > 0)
        & (open_df["n_words"] >= 8)
        & (open_df["chain_len"] >= 3)
        & (open_df["companion_id"] > 0)
    ].copy()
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

    # Autopsy donor books for top 5 trusted high-GraftE narrators!
    print("\n--- DONOR-BOOK AUTOPSY OF TOP 5 HIGH-GRAFTE TRUSTED NARRATORS ---")
    grp_lookup = {int(g): gr for g, gr in work.groupby("group_id", sort=False)}
    for r in ndf.head(5).itertuples(index=False):
        rid = int(r.rawi_id)
        high_cases = [x for x in narr_grafts[rid] if x[0] > 0.15]
        high_cases.sort(key=lambda x: -x[0])
        donor_books = Counter()
        host_books = Counter()
        exact_zero = 0
        for g_val, _, gid, vid, bk, _ in high_cases[:30]:
            host_books[bk] += 1
            ggrp = grp_lookup.get(gid)
            if ggrp is None or len(ggrp) < 4: continue
            sub = ggrp.drop_duplicates(subset=["book_id"])
            if vid not in set(sub["version_id"]): continue
            srows = list(sub.itertuples(index=False))
            t_idx = [i for i, sr in enumerate(srows) if int(sr.version_id) == vid][0]
            toks_l = [list(sr.tok_cmp) for sr in srows]
            _, _, D3 = pairwise_dists(toks_l, idf_uni, idf_bi, idf_st)
            ch_t = set(vid_to_ch.get(vid, [])[:-1])
            # Find nearest NON-sibling witness (different immediate teacher!)
            best_d, best_bk = 9.0, -1
            for j, sr in enumerate(srows):
                if j == t_idx or int(sr.book_id) == bk: continue
                ch_j = set(vid_to_ch.get(int(sr.version_id), [])[:-1])
                if len(ch_t & ch_j) == 0 and D3[t_idx, j] < best_d:
                    best_d = float(D3[t_idx, j])
                    best_bk = int(sr.book_id)
            if best_bk >= 0:
                donor_books[best_bk] += 1
                if best_d < 0.08:
                    exact_zero += 1
        h_str = [(b, str(bname.get(b, ""))[:18], c) for b, c in host_books.most_common(2)]
        d_str = [(b, str(bname.get(b, ""))[:18], c) for b, c in donor_books.most_common(3)]
        print(f"  {rawi_name.get(rid,'')[:24]:24s} (d.{r.dy}): n_high={len(high_cases):2d} (near-exact d<0.08: {exact_zero})")
        print(f"    Host books : {h_str}")
        print(f"    Donor books: {d_str}")

    # ==============================================================================================
    # PART B: THE FULL 425 x 425 ALL-BOOKS SILENT-BORROWING / HARMONIZATION RADAR!
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("PART B: FULL 425 x 425 ALL-BOOKS SILENT-BORROWING / HARMONIZATION RADAR (ZERO CHAIN OVERLAP!)")
    print("=" * 98)
    # Deduplicate to 1 witness per (group_id, book_id) — wait: keep up to 2 per book if different companions!
    # For EVERY open theme group_id with >= 5 distinct books:
    #   Compare every book pair (B1, B2) whose witnesses share ZERO narrators below Companion (Mode 1: Same-Companion Disjoint!)
    #   AND ALSO Mode 2: DIFFERENT Companion (ZERO shared narrators AT ALL — pure cross-chain text harmonization!)
    # Standardize M3 distance within each theme `group_id` across all chain-disjoint pairs!
    work_b = work.sort_values(["group_id", "book_id", "connected", "version_id"], ascending=[True, True, False, True]).drop_duplicates(
        subset=["group_id", "book_id"]
    )
    print(f"Scanning {len(work_b):,} book-level witnesses across {work_b['group_id'].nunique():,} open themes (unique books={work_b['book_id'].nunique()})...")

    # Mode 1: STRICTLY CHAIN-DISJOINT BELOW COMPANION (all pairs with zero shared non-companion narrator!)
    disj_sum_z = defaultdict(float)
    disj_sum_z2 = defaultdict(float)
    disj_sum_d = defaultdict(float)
    disj_near_exact = defaultdict(int)  # M3 dist < 0.15 despite ZERO shared narrator!
    disj_n = defaultdict(int)

    # Mode 2: DIFFERENT COMPANION TOO (ZERO shared narrator INCLUDING Companion!)
    diffc_sum_z = defaultdict(float)
    diffc_sum_z2 = defaultdict(float)
    diffc_sum_d = defaultdict(float)
    diffc_near_exact = defaultdict(int)
    diffc_n = defaultdict(int)

    for gid, grp in work_b.groupby("group_id", sort=False):
        if len(grp) < 5:
            continue
        if len(grp) > 60:
            grp = grp.iloc[:60]
        rows = list(grp.itertuples(index=False))
        m = len(rows)
        toks = [list(r.tok_cmp) for r in rows]
        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        c_sets = [set(int(x) for x in r.chain_rawis[:-1]) for r in rows]
        comps = [int(r.companion_id) for r in rows]
        bks = [int(r.book_id) for r in rows]
        efcs = [int(r.compiler_rawi) if r.compiler_rawi > 0 else -int(r.book_id) for r in rows]

        # Collect all strictly chain-disjoint (below companion) & compiler-disjoint distances in this theme
        disj_pairs = []
        for a in range(m):
            for b in range(a + 1, m):
                if efcs[a] == efcs[b]:
                    continue
                if len(c_sets[a] & c_sets[b]) == 0:
                    disj_pairs.append((a, b, float(D3[a, b])))
        if len(disj_pairs) < 5:
            continue
        dvals = np.array([x[2] for x in disj_pairs], dtype=np.float64)
        mu = float(dvals.mean())
        sd = float(dvals.std())
        if sd < 0.02:
            continue

        for a, b, dval in disj_pairs:
            b1, b2 = (bks[a], bks[b]) if bks[a] < bks[b] else (bks[b], bks[a])
            key = (b1, b2)
            z = (dval - mu) / sd
            disj_sum_z[key] += z
            disj_sum_z2[key] += z * z
            disj_sum_d[key] += dval
            disj_n[key] += 1
            if dval < 0.15:
                disj_near_exact[key] += 1
            if comps[a] != comps[b]:
                diffc_sum_z[key] += z
                diffc_sum_z2[key] += z * z
                diffc_sum_d[key] += dval
                diffc_n[key] += 1
                if dval < 0.15:
                    diffc_near_exact[key] += 1

    # Compile full book-pair radar table!
    radar_rows = []
    for (b1, b2), cnt in disj_n.items():
        if cnt < 10:
            continue
        mz = disj_sum_z[(b1, b2)] / cnt
        vz = max(0.05, disj_sum_z2[(b1, b2)] / cnt - mz * mz)
        tstat = -mz / math.sqrt(vz / cnt)
        md = disj_sum_d[(b1, b2)] / cnt
        ne = disj_near_exact[(b1, b2)]

        c_dc = diffc_n.get((b1, b2), 0)
        if c_dc >= 5:
            mz_dc = diffc_sum_z[(b1, b2)] / c_dc
            vz_dc = max(0.05, diffc_sum_z2[(b1, b2)] / c_dc - mz_dc * mz_dc)
            t_dc = -mz_dc / math.sqrt(vz_dc / c_dc)
            ne_dc = diffc_near_exact[(b1, b2)]
        else:
            mz_dc, t_dc, ne_dc = np.nan, np.nan, 0

        radar_rows.append((
            b1, b2, int(byear.get(b1, -1)), int(byear.get(b2, -1)),
            cnt, -mz, tstat, md, ne, ne / cnt,
            c_dc, -mz_dc if not np.isnan(mz_dc) else np.nan, t_dc, ne_dc,
        ))
    rdf = pd.DataFrame(radar_rows, columns=[
        "b1", "b2", "y1", "y2", "n_disj", "aff_z", "tstat", "mean_d", "n_near_exact", "frac_near_exact",
        "n_diffc", "aff_z_diffc", "tstat_diffc", "n_near_exact_diffc",
    ])
    rdf.to_parquet(LOCAL_DIR / "t16_book_425_radar.parquet", index=False)
    print(f"Computed 425x425 silent-borrowing radar across {len(rdf):,} book pairs (n_disj >= 10) in {time.time()-t0:.1f}s!")

    print("\n--- TOP 25 ANOMALOUSLY CLOSE BOOK PAIRS WITH ZERO SHARED NARRATOR BELOW COMPANION (n >= 15, by aff_z & tstat) ---")
    sub15 = rdf[rdf["n_disj"] >= 15].copy()
    sub15["score"] = sub15["aff_z"] * np.minimum(np.sqrt(sub15["n_disj"]), 10.0)
    for r in sub15.nlargest(25, "tstat").itertuples(index=False):
        n1 = str(bname.get(r.b1, ""))[:26]
        n2 = str(bname.get(r.b2, ""))[:26]
        print(
            f"  n={r.n_disj:4d} | t={r.tstat:+6.2f} aff={r.aff_z:+.3f} d={r.mean_d:.3f} exact={r.n_near_exact:3d} ({r.frac_near_exact*100:4.1f}%) | "
            f"[{r.b1:3d} d.{r.y1:3d}] {n1:26s} <-> [{r.b2:3d} d.{r.y2:3d}] {n2:26s}"
        )

    print("\n--- TOP 20 NUCLEAR SILENT-BORROWING BRIDGES: HIGHEST NEAR-EXACT COPY RATE (d < 0.15) DESPITE ZERO SHARED NARRATOR! ---")
    sub_ne = rdf[(rdf["n_disj"] >= 15) & (rdf["n_near_exact"] >= 5)].copy()
    for r in sub_ne.nlargest(20, "frac_near_exact").itertuples(index=False):
        n1 = str(bname.get(r.b1, ""))[:26]
        n2 = str(bname.get(r.b2, ""))[:26]
        print(
            f"  exact={r.n_near_exact:3d}/{r.n_disj:4d} ({r.frac_near_exact*100:5.1f}%) | t={r.tstat:+6.2f} aff={r.aff_z:+.3f} | "
            f"[{r.b1:3d} d.{r.y1:3d}] {n1:26s} <-> [{r.b2:3d} d.{r.y2:3d}] {n2:26s}"
        )

    print("\n--- TOP 15 DIFFERENT-COMPANION BOOK BRIDGES (ZERO SHARED NARRATOR INCLUDING COMPANION!! n_diffc >= 10) ---")
    sub_dc = rdf[rdf["n_diffc"] >= 10].copy()
    for r in sub_dc.nlargest(15, "tstat_diffc").itertuples(index=False):
        n1 = str(bname.get(r.b1, ""))[:26]
        n2 = str(bname.get(r.b2, ""))[:26]
        print(
            f"  n_dc={r.n_diffc:4d} | t_dc={r.tstat_diffc:+6.2f} aff_dc={r.aff_z_diffc:+.3f} exact_dc={r.n_near_exact_diffc:3d} | "
            f"[{r.b1:3d} d.{r.y1:3d}] {n1:26s} <-> [{r.b2:3d} d.{r.y2:3d}] {n2:26s}"
        )

    print(f"\nTotal Moonshot 6 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
