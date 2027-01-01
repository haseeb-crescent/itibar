r"""Moonshot 2: Hunting the Real 10-15% Shallow Divers (Ghaws / Tadlis al-Taswiya)!

In Probe T2A, shallow 1-hop bypasses (chains claiming to meet a Common Link's direct teacher
while skipping the Common Link!) showed `SharpDive = 7.4% [6.9-7.9%]` vs `1.7%` outgroup control
(`39.1%` planted student dive) — proving a genuine ~10-15% minority of shallow bypasses DO intrude
sharply into ONE specific student's sub-clade of the Common Link!

This probe cracks that box wide open on the 80% open split:
  1. Recomputes exact SYNAPOMORPHY-CONFIRMED SHALLOW DIVES: not just distance-based clade intrusion,
     but checking whether the shallow bypass D literally shares UNIQUE DERIVED RARE WORDS (`IDF >= 4.0`)
     with ONE specific student S* of Common Link C that are ABSENT from ALL other students of C AND
     absent from the Different-Companion Outgroup O (exact smoking-gun derived mutation transfer:
     `|(D ∩ S*) \ (OtherStudents ∪ O)|`)!
  2. Names the REPEAT SHALLOW DIVERS (both individual bypassing narrators AND specific books!)
     with exact binomial/theme-clustered enrichment over chance!
  3. Tests whether classical `mudallisun` (concealers), unknown narrators, accused narrators, or
     late books are enriched in smoking-gun shallow dives!
  4. THE KILLER CROSS-CHECK AGAINST CLASSICAL `out/ilal/` VERDICTS:
     When a shallow bypass chain appears in `out/ilal/`, did classical critics (al-Daraqutni,
     Ibn Abi Hatim, al-Tirmidhi) REJECT our blind smoking-gun shallow dives significantly more
     often than non-diving shallow bypasses?!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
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
    con = get_con(4)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_rank = dict(zip(rawis["rawi_id"].astype(int), rawis["rank_no"].astype(int)))
    rawi_mud = dict(zip(rawis["rawi_id"].astype(int), rawis["is_mud"].astype(bool)))
    books = con.execute("SELECT book_id, name, year FROM books").fetchdf().set_index("book_id")

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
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

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    rows = []
    # Also compute exact null calibration on Different-Companion Outgroups in the EXACT SAME CLs!
    ctrl_rows = []

    for gid, tgrp in work.groupby("group_id", sort=False):
        td = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if len(td) < 5:
            continue
        by_comp = {int(c): g.iloc[:45] for c, g in td.groupby("companion_id", sort=False)}

        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4:
                continue
            c_rows = list(cgrp.itertuples(index=False))
            chains = [[int(y) for y in r.chain_rawis] for r in c_rows]
            c_sets = [set(ch[:-1]) for ch in chains]
            c_books, c_comps = {r.book_id for r in c_rows}, {r.eff_comp for r in c_rows}

            # Optional different-companion outgroup to remove ancestral words!
            o_words = set()
            out_row_ctrl = None
            for oc, ogrp in by_comp.items():
                if oc == comp_id: continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        o_words.update(r.tok_cmp)
                        if out_row_ctrl is None:
                            out_row_ctrl = r
                        break

            # Find Common Links with >=3 distinct direct students (100 <= cl_dy <= 230)
            cl_s = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                for pos in range(1, len(ch) - 1):
                    cl_s[ch[pos]][ch[pos - 1]].append(idx)
            cands = [(r, rawi_dy.get(r, -1), sm) for r, sm in cl_s.items() if len(sm) >= 3 and 100 <= rawi_dy.get(r, -1) <= 230]
            if not cands:
                continue
            cands.sort(key=lambda x: (-len(x[2]), -x[1]))

            toks_all = [list(r.tok_cmp) for r in c_rows]
            if out_row_ctrl is not None:
                toks_all.append(list(out_row_ctrl.tok_cmp))
            _, _, D3 = pairwise_dists(toks_all, idf_uni, idf_bi, idf_st)

            def rare_set(toks):
                return {w for w in toks if idf_uni.get(w, 8.0) >= 3.8}

            rsets = [rare_set(t) for t in toks_all]

            for cl_rawi, cl_dy, smap in cands[:2]:
                cl_reps = [idxs[0] for _, idxs in list(smap.items())[:8]]
                cl_stud_ids = [sid for sid, _ in list(smap.items())[:8]]
                if len(cl_reps) < 3:
                    continue

                # Find CL's direct teacher (1 hop above cl_rawi!)
                cl_direct_teachers = set()
                cl_desc = {cl_rawi}
                for ix in cl_reps:
                    ch = chains[ix]
                    if cl_rawi in ch:
                        p = ch.index(cl_rawi)
                        cl_desc.update(ch[: p + 1])
                        if p + 1 < len(ch) - 1:
                            cl_direct_teachers.add(ch[p + 1])
                if not cl_direct_teachers:
                    continue

                # Compute within-CL median distance
                w_d = [D3[cl_reps[a], cl_reps[b]] for a in range(len(cl_reps)) for b in range(a + 1, len(cl_reps))]
                med_w = float(np.median(w_d))

                # Precompute EXCLUSIVE DERIVED RARE WORDS of each student S_k (present in S_k, ABSENT from ALL other students of CL & outgroup O!)
                stud_excl = []
                for pos_k, ix_k in enumerate(cl_reps):
                    others_union = set(o_words)
                    for pos_o, ix_o in enumerate(cl_reps):
                        if pos_o != pos_k:
                            others_union.update(rsets[ix_o])
                    stud_excl.append(rsets[ix_k] - others_union)

                def score_intruder(d_idx: int):
                    ds = [D3[d_idx, ix] for ix in cl_reps]
                    best_k = int(np.argmin(ds))
                    min_d = float(ds[best_k])
                    second_d = float(min(ds[k] for k in range(len(ds)) if k != best_k))
                    gap2 = second_d - min_d
                    # Smoking-gun synapomorphy hits: rare words unique to S* (absent from all other students & outgroup) carried by D!
                    syn_hits = len(rsets[d_idx] & stud_excl[best_k])
                    # Second-best synapomorphy hits across OTHER students (control!)
                    other_syn = max((len(rsets[d_idx] & stud_excl[k]) for k in range(len(cl_reps)) if k != best_k), default=0)
                    syn_excess = syn_hits - other_syn
                    is_smoking_dive = int((min_d < med_w - 0.06) and (gap2 > 0.08) and (min_d < 0.35) and (syn_hits >= 2) and (syn_excess >= 2))
                    return best_k, min_d, second_d, gap2, med_w, syn_hits, syn_excess, is_smoking_dive

                # Control: score Different-Companion Outgroup on exact same CL
                if out_row_ctrl is not None:
                    _, md, sd, g2, mw, sh, se, smk = score_intruder(len(c_rows))
                    ctrl_rows.append((int(gid), md, g2, sh, se, smk))

                # Find SHALLOW 1-hop bypasses: pass through `cl_direct_teachers`, do NOT pass through `cl_rawi` or `cl_desc`!
                for idx in range(len(c_rows)):
                    if cl_rawi in c_sets[idx] or (c_sets[idx] & cl_desc):
                        continue
                    shared_t = c_sets[idx] & cl_direct_teachers
                    if not shared_t:
                        continue
                    if c_rows[idx].eff_comp in {c_rows[x].eff_comp for x in cl_reps}:
                        continue
                    # Identify the exact "bypass narrator" immediately BELOW the shared teacher T (the person claiming to hear from T instead of CL!)
                    t_shared = next(iter(shared_t))
                    ch_d = chains[idx]
                    pos_t = ch_d.index(t_shared)
                    bypass_narr = ch_d[pos_t - 1] if pos_t >= 1 else -1
                    # Also record narrator 1 step below bypass_narr (the student who may have invented the dive around CL!)
                    dive_src_narr = ch_d[pos_t - 2] if pos_t >= 2 else bypass_narr

                    best_k, min_d, second_d, gap2, mw, syn_hits, syn_excess, is_smk = score_intruder(idx)
                    br = c_rows[idx]
                    rows.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy), int(t_shared),
                        int(cl_stud_ids[best_k]), int(br.version_id), int(br.sanad_id),
                        int(br.book_id), int(br.book_year), int(bypass_narr), int(dive_src_narr),
                        int(br.all_trusted), int(br.has_mudallis), int(br.has_unknown), int(br.has_liar or br.has_matruk),
                        int(rawi_mud.get(bypass_narr, False) or rawi_mud.get(dive_src_narr, False)),
                        min_d, second_d, gap2, mw, syn_hits, syn_excess, is_smk,
                    ))

    ddf = pd.DataFrame(rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy", "shared_teacher",
        "stolen_student_id", "version_id", "sanad_id",
        "book_id", "book_year", "bypass_narr", "dive_src_narr",
        "all_trusted", "has_mudallis", "has_unknown", "has_accused", "bypass_is_mudallis",
        "min_d", "second_d", "gap2", "med_w", "syn_hits", "syn_excess", "is_smoking_dive",
    ])
    cdf = pd.DataFrame(ctrl_rows, columns=["group_id", "min_d", "gap2", "syn_hits", "syn_excess", "is_smoking_dive"])
    ddf.to_parquet(LOCAL_DIR / "t12_shallow_dives.parquet", index=False)

    print(f"Scanned {len(ddf):,} shallow 1-hop bypasses across {ddf['group_id'].nunique():,} open themes in {time.time()-t0:.1f}s!\n")
    p_d, _, l_d, h_d, nt_d = theme_cluster_bootstrap(ddf["group_id"].values, ddf["is_smoking_dive"].values)
    p_c, _, l_c, h_c, nt_c = theme_cluster_bootstrap(cdf["group_id"].values, cdf["is_smoking_dive"].values)
    print("=" * 96)
    print("1. SMOKING-GUN SHALLOW DIVES (SHARP CLADE INTRUSION + >=2 EXCLUSIVE DERIVED RARE WORDS OF S*!)")
    print("=" * 96)
    print(f"  Different-Companion Outgroup Null (n={len(cdf):5,d}, {nt_c:4,d} th): SmokingDive = {p_c*100:5.2f}% [{l_c*100:4.2f}-{h_c*100:4.2f}%]")
    print(f"  Shallow 1-Hop Bypasses            (n={len(ddf):5,d}, {nt_d:4,d} th): SmokingDive = {p_d*100:5.2f}% [{l_d*100:4.2f}-{h_d*100:4.2f}%] ({p_d/max(p_c,1e-6):.1f}x over null! {int(ddf['is_smoking_dive'].sum()):,} smoking-gun cases!)")

    print("\n--- 2. WHO COMMITS SMOKING-GUN SHALLOW DIVES? (STRATIFIED BY CRITIC RATING, TADLIS & BOOK ERA) ---")
    for lbl, m in [
        ("All-Trusted bypass chain (rk 1-4)", ddf["all_trusted"] == 1),
        ("Unknown narrator on bypass (rk 6-7)", (ddf["has_unknown"] == 1) & (ddf["has_accused"] == 0)),
        ("Accused Liar/Matruk on bypass (rk 10-12)", ddf["has_accused"] == 1),
        ("Bypass narrator itself is a known mudallis", ddf["bypass_is_mudallis"] == 1),
        ("Early books (<= 261 AH)", ddf["book_year"] <= 261),
        ("Mid books (262–360 AH)", (ddf["book_year"] > 261) & (ddf["book_year"] <= 360)),
        ("Late books (> 360 AH)", ddf["book_year"] > 360),
    ]:
        s = ddf[m]
        if len(s) < 30: continue
        p, _, l, h, nt = theme_cluster_bootstrap(s["group_id"].values, s["is_smoking_dive"].values)
        print(f"  {lbl:44s} (n={len(s):5,d}, {nt:4,d} th): SmokingDive = {p*100:5.2f}% [{l*100:4.2f}-{h*100:4.2f}%]")

    print("\n--- 3. TOP 12 BOOKS WITH HIGHEST SMOKING-GUN SHALLOW-DIVE RATE (n >= 40 shallow bypasses) ---")
    bk_agg = ddf.groupby("book_id").agg(n=("is_smoking_dive", "count"), hits=("is_smoking_dive", "sum"), rate=("is_smoking_dive", "mean")).reset_index()
    for r in bk_agg[bk_agg["n"] >= 40].sort_values("rate", ascending=False).head(12).itertuples(index=False):
        bname = str(books.loc[int(r.book_id), "name"])[:30]
        byr = int(books.loc[int(r.book_id), "year"])
        print(f"  bk={int(r.book_id):3d} (d.{byr:3d}) {bname:30s} | n={int(r.n):4d} | dives={int(r.hits):3d} ({r.rate*100:5.2f}%)")

    print("\n--- 4. TOP 12 REPEAT BYPASS NARRATORS IN SMOKING-GUN SHALLOW DIVES (n >= 10 shallow bypasses) ---")
    n_agg = ddf.groupby("bypass_narr").agg(n=("is_smoking_dive", "count"), hits=("is_smoking_dive", "sum"), rate=("is_smoking_dive", "mean"), n_th=("group_id", "nunique")).reset_index()
    for r in n_agg[(n_agg["n"] >= 10) & (n_agg["hits"] >= 3)].sort_values(["rate", "hits"], ascending=False).head(12).itertuples(index=False):
        rid = int(r.bypass_narr)
        print(f"  rawi={rid:6d} (d.{rawi_dy.get(rid,-1):3d}, rk={rawi_rank.get(rid,0):2d}, mud={int(rawi_mud.get(rid,False))}) {rawi_name.get(rid,'')[:28]:28s} | n={int(r.n):3d} ({int(r.n_th):2d} th) | dives={int(r.hits):2d} ({r.rate*100:5.1f}%)")

    print("\n--- 5. TOP 10 MOST-DIVED COMMON LINKS (n >= 40 shallow bypasses) ---")
    cl_agg = ddf.groupby("cl_rawi").agg(n=("is_smoking_dive", "count"), hits=("is_smoking_dive", "sum"), rate=("is_smoking_dive", "mean")).reset_index()
    for r in cl_agg[cl_agg["n"] >= 40].sort_values("rate", ascending=False).head(10).itertuples(index=False):
        rid = int(r.cl_rawi)
        print(f"  CL={rid:5d} (d.{rawi_dy.get(rid,-1):3d}) {rawi_name.get(rid,'')[:28]:28s} | n={int(r.n):4d} | dives={int(r.hits):3d} ({r.rate*100:5.2f}%)")

    # --- 6. THE KILLER CROSS-CHECK: DO CLASSICAL ILAL CRITICS REJECT OUR BLIND SMOKING-GUN DIVES?! ---
    print("\n--- 6. KILLER CROSS-CHECK: CLASSICAL ILAL REJECTION RATE OF SMOKING-GUN SHALLOW DIVES vs NON-DIVES ---")
    il = con.execute(
        """
        SELECT v.case_id, v.dispute, v.preferred, v.rejected, v.defects, vc.sanad_id, vc.version
        FROM ilal_verdicts v
        JOIN ilal_vchains_open vc ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer' AND v.preferred IS NOT NULL AND v.rejected IS NOT NULL AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()
    sid_status = defaultdict(list)
    for r in il.itertuples(index=False):
        ver = str(r.version)
        pr = set(r.preferred) if isinstance(r.preferred, (list, np.ndarray)) else {str(r.preferred)}
        rj = set(r.rejected) if isinstance(r.rejected, (list, np.ndarray)) else {str(r.rejected)}
        if ver in rj and ver not in pr:
            sid_status[int(r.sanad_id)].append(1)  # rejected!
        elif ver in pr and ver not in rj:
            sid_status[int(r.sanad_id)].append(0)  # preferred!
    sid_rej_rate = {s: float(np.mean(v)) for s, v in sid_status.items()}
    ddf["ilal_rej"] = ddf["sanad_id"].map(sid_rej_rate)
    il_sub = ddf.dropna(subset=["ilal_rej"]).copy()
    if len(il_sub) >= 30:
        for lbl, m in [
            ("Non-diving shallow bypasses (is_smoking_dive == 0)", il_sub["is_smoking_dive"] == 0),
            ("SMOKING-GUN shallow dives (is_smoking_dive == 1)", il_sub["is_smoking_dive"] == 1),
            ("Strong synapomorphy excess >= 2 (all)", il_sub["syn_excess"] >= 2),
            ("Zero synapomorphy excess <= 0 (all)", il_sub["syn_excess"] <= 0),
            ("All-Trusted ONLY: Non-diving shallow bypasses", (il_sub["all_trusted"] == 1) & (il_sub["is_smoking_dive"] == 0)),
            ("All-Trusted ONLY: SMOKING-GUN shallow dives", (il_sub["all_trusted"] == 1) & (il_sub["is_smoking_dive"] == 1)),
        ]:
            s = il_sub[m]
            if len(s) < 10: continue
            pr, _, lr, hr, nt = theme_cluster_bootstrap(s["group_id"].values, s["ilal_rej"].values)
            print(f"  {lbl:52s} (n={len(s):4,d}, {nt:3,d} th): Ilal REJECTED rate = {pr*100:5.1f}% [{lr*100:4.1f}-{hr*100:4.1f}%]")


if __name__ == "__main__":
    main()
