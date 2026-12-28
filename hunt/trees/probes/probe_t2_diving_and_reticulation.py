"""Probe T2:
  Part A: Direct Blind Phylogenetic Test of Juynboll's "Diving Strand" (Ghawṣ) Hypothesis
          vs. Traditional Independent Corroboration (Mutābaʿa).
  Part B: Population-Genetics Linkage Disequilibrium (LD) Decay & Four-Gamete Recombination
          Test on 21M Aligned Variant Sites (out/sites.parquet) — Testing Chimeric Blending (Talfīq)!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, get_con, theme_cluster_bootstrap, theme_equal_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    resolve_quartet_from_dist,
)


def compute_clade_intrusion(D: np.ndarray, cl_indices: list[int], d_idx: int) -> dict:
    """Measure whether bypass witness d_idx sits OUTSIDE Common Link clade cl_indices
    (traditional independent line) or INTRUDES INSIDE cl_indices as a sister to one specific
    student S* of the Common Link (diving / borrowing!).

    Metrics:
      1. min_to_cl: min_{i in CL} D[d, i]
      2. med_to_cl: median_{i in CL} D[d, i]
      3. med_within_cl: median_{i<j in CL} D[i, j]
      4. intrude_ratio: (med_within_cl - min_to_cl)  (>0 means d is CLOSER to some student S* than CL's own students are to each other!)
      5. asym_z: (med_to_cl - min_to_cl) / max(med_to_cl, 1e-6) (how sharply d picks ONE favorite student S* over the other students of CL!)
      6. quartet_intrusion_rate: across all pairs (i, j) in CL and an extra student k in CL (or outgroup),
         Wait: with 3+ students (s1, s2, s3) in CL, if d is genuinely outside CL, then for every triple
         (s_a, s_b, s_c) in CL, d should be closer to NONE of them preferentially — and in the quartet
         (s_best, d | s_other1, s_other2) we can directly compute the Buneman margin!
    """
    dists_to_cl = [D[d_idx, i] for i in cl_indices]
    within = []
    for a in range(len(cl_indices)):
        for b in range(a + 1, len(cl_indices)):
            within.append(D[cl_indices[a], cl_indices[b]])
    min_d = float(min(dists_to_cl))
    med_d = float(np.median(dists_to_cl))
    max_d = float(max(dists_to_cl))
    med_w = float(np.median(within))
    best_pos = int(np.argmin(dists_to_cl))
    best_s = cl_indices[best_pos]

    # Sharp intrusion indicator:
    # 1. d is strictly closer to best_s than median within-CL distance
    # 2. AND d is substantially closer to best_s than to the OTHER students of CL!
    other_d = [D[d_idx, i] for i in cl_indices if i != best_s]
    second_d = float(min(other_d))
    gap_to_second = second_d - min_d
    # Also check: in the 4-leaf quartet (best_s, d, other_1, other_2), does Buneman pair (best_s, d)?
    # Note: for a TRUE outgroup d, best_s is just the argmin among m students, so by selection bias alone
    # best_s will look slightly closer! That's why we MUST compare against:
    #   (a) OUTGROUP-ROOTED QUARTET ((S1, S2) | (D, O)) with an independent different-Companion outgroup O (ZERO argmin bias!), AND
    #   (b) Calibrate exact intrusion score against GUARANTEED DIFFERENT-COMPANION OUTGROUP & PLANTED 100% DIVE in the EXACT SAME CL clade!
    return {
        "min_d": min_d,
        "second_d": second_d,
        "med_d": med_d,
        "med_w": med_w,
        "intrude_margin": med_w - min_d,
        "gap_to_second": gap_to_second,
        "closer_than_siblings": int(min_d < med_w),
        "sharp_dive_flag": int((min_d < med_w - 0.05) and (gap_to_second > 0.08) and (min_d < 0.35)),
        "best_student_idx": best_s,
    }


def run_part_a_diving(df: pd.DataFrame, rawi_dy: dict[int, int]) -> None:
    print("=" * 86)
    print("PART A: DIRECT BLIND PHYLOGENETIC TEST OF JUYNBOLL'S DIVING STRAND (GHAWS) HYPOTHESIS")
    print("=" * 86)
    t0 = time.time()

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()

    # Open-split IDF
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(work)
    for toks in work["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2:
            df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    # Group by group_id (theme!) so we have BOTH same-companion bypasses AND different-companion outgroups!
    rng = np.random.default_rng(2026)

    # Tables to collect:
    # 1. Outgroup-rooted quartets: ((S1_of_CL, S2_of_CL) | (D_bypass, O_diff_comp)) — ZERO selection bias!
    oq_rows = []
    # 2. Clade-intrusion calibrated against: (a) REAL Bypass D, (b) Different-Companion Outgroup O, (c) Planted 100% Dive (2nd book of same student S1!)
    intr_rows = []

    for gid, tgrp in work.groupby("group_id", sort=False):
        if len(tgrp) < 5:
            continue
        # Deduplicate by (companion_id, eff_comp) keeping earliest book
        tgrp_dedup = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if len(tgrp_dedup) < 5:
            continue

        # Organize by companion
        by_comp = {}
        for comp_id, cgrp in tgrp_dedup.groupby("companion_id", sort=False):
            if len(cgrp) > 45:
                cgrp = cgrp.iloc[:45]
            by_comp[int(comp_id)] = cgrp

        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4:
                continue
            chains = [[int(y) for y in x] for x in cgrp["chain_rawis"]]
            n = len(chains)
            # Find candidate Common Links (narrators below Companion with >=3 distinct direct students in this companion!)
            # Direct student of narrator r in chain ch: ch[pos - 1] where ch[pos] == r (pos >= 1)
            cl_students: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                # Exclude top element ch[-1] (Companion) and pos=0 (lowest book compiler)
                for pos in range(1, len(ch) - 1):
                    r = ch[pos]
                    stud = ch[pos - 1]
                    cl_students[r][stud].append(idx)

            # Pick the best Common Link(s) in this (gid, comp_id): >=3 distinct direct students,
            # and strictly prefer the LOWEST (most specific / latest death year) CL that has >=3 students & >=1 bypassing strand!
            cand_cls = []
            for r, smap in cl_students.items():
                if len(smap) >= 3:
                    dy = rawi_dy.get(r, -1)
                    if 70 <= dy <= 250:
                        cand_cls.append((r, dy, smap))
            if not cand_cls:
                continue
            # Sort by death year descending (lowest/most-recent CL first) — take up to 2 per (gid, comp_id)
            cand_cls.sort(key=lambda x: (-len(x[2]), -x[1]))

            # Gather different-companion outgroups in same theme (disjoint books!)
            other_comp_rows = []
            for oc, ogrp in by_comp.items():
                if oc != comp_id:
                    for row in ogrp.itertuples(index=False):
                        other_comp_rows.append(row)

            # Compute M3 distance matrix ONCE for this companion + up to 3 other-companion outgroups
            c_rows = list(cgrp.itertuples(index=False))
            sel_out = []
            if other_comp_rows:
                c_books = set(r.book_id for r in c_rows)
                c_comps = set(r.eff_comp for r in c_rows)
                clean_out = [r for r in other_comp_rows if r.book_id not in c_books and r.eff_comp not in c_comps]
                if clean_out:
                    if len(clean_out) > 3:
                        sel_out = [clean_out[i] for i in rng.choice(len(clean_out), size=3, replace=False)]
                    else:
                        sel_out = clean_out

            all_rows = c_rows + sel_out
            toks_all = [list(r.tok_cmp) for r in all_rows]
            _, _, D3 = pairwise_dists(toks_all, idf_uni, idf_bi, idf_st)
            c_sets = [set(int(y) for y in r.chain_rawis[:-1]) for r in c_rows]

            tested_cls = 0
            for (cl_rawi, cl_dy, smap) in cand_cls:
                if tested_cls >= 2:
                    break
                # Pick 1 representative witness per direct student of CL (preferring all_trusted / earliest)
                cl_reps = []
                planted_dive_idx = None
                all_cl_nodes = set()
                for stud, idxs in smap.items():
                    cl_reps.append(idxs[0])
                    if planted_dive_idx is None and len(idxs) >= 2:
                        # A second independent book descending from the EXACT SAME student of CL!
                        # Verify they don't share compiler
                        if c_rows[idxs[1]].eff_comp != c_rows[idxs[0]].eff_comp:
                            planted_dive_idx = idxs[1]
                    for ix in idxs:
                        all_cl_nodes.update(c_sets[ix])

                # Also collect strictly disjoint student reps (no compiler of one on chain of another)
                if len(cl_reps) < 3:
                    continue
                if len(cl_reps) > 8:
                    cl_reps = cl_reps[:8]

                # Find ALL bypassing strands D in the SAME companion that DO NOT contain cl_rawi
                # AND do not contain ANY descendant of cl_rawi (strictly disjoint below the split above CL!)
                # Wait: D may share CL's teacher (above CL!), that's the EXACT definition of a bypass/dive!
                # So D must NOT contain cl_rawi and must NOT share any narrator whose death_year > cl_dy with cl_reps!
                cl_descendants = {cl_rawi}
                for ix in cl_reps:
                    ch = chains[ix]
                    if cl_rawi in ch:
                        pos_cl = ch.index(cl_rawi)
                        cl_descendants.update(ch[: pos_cl + 1])

                bypasses = []
                for idx in range(n):
                    if cl_rawi in c_sets[idx]:
                        continue
                    if c_sets[idx] & cl_descendants:
                        continue
                    # Ensure D doesn't share compiler with cl_reps
                    if c_rows[idx].eff_comp in {c_rows[x].eff_comp for x in cl_reps}:
                        continue
                    bypasses.append(idx)

                if not bypasses:
                    continue
                tested_cls += 1

                # Classify each bypass D:
                # 1. Is D a LONE bypass or does D share a bypass-branch narrator with another bypass?
                # 2. Where does D meet CL's chain? (At CL's direct teacher = "shallow dive / 1-hop bypass" vs Companion = "deep bypass"!)
                # Find CL's ancestors above cl_rawi
                cl_ancestors = set()
                for ix in cl_reps:
                    ch = chains[ix]
                    if cl_rawi in ch:
                        pos_cl = ch.index(cl_rawi)
                        cl_ancestors.update(ch[pos_cl + 1 : -1])

                for b_idx in bypasses[:6]:
                    brow = c_rows[b_idx]
                    b_set = c_sets[b_idx]
                    meets_cl_teacher = int(bool(b_set & cl_ancestors))
                    # Count how many OTHER bypasses share a narrator below Companion with b_idx
                    n_peer_byp = sum(1 for ob in bypasses if ob != b_idx and bool(b_set & c_sets[ob]))
                    is_lone = int(n_peer_byp == 0)
                    b_accused = int(brow.has_liar or brow.has_matruk)
                    b_trusted = int(brow.all_trusted)
                    b_unknown = int(brow.has_unknown and not (brow.has_liar or brow.has_matruk))

                    # (A) Clade-Intrusion Score on REAL Bypass D
                    res_d = compute_clade_intrusion(D3, cl_reps, b_idx)
                    intr_rows.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy), len(cl_reps),
                        "REAL_BYPASS", is_lone, meets_cl_teacher,
                        b_trusted, b_unknown, b_accused, int(brow.book_year),
                        res_d["min_d"], res_d["second_d"], res_d["med_d"], res_d["med_w"],
                        res_d["intrude_margin"], res_d["gap_to_second"],
                        res_d["closer_than_siblings"], res_d["sharp_dive_flag"],
                    ))

                    # (B) Outgroup-Rooted Unbiased Quartet: ((S1, S2) | (D, O))!
                    # ZERO argmin selection bias! Pick up to 3 pairs (S1, S2) from cl_reps and 1 other-companion O!
                    if sel_out:
                        o_idx = len(c_rows)  # first clean other-companion outgroup
                        pairs_s = [(cl_reps[a], cl_reps[b]) for a in range(len(cl_reps)) for b in range(a + 1, len(cl_reps))]
                        if len(pairs_s) > 3:
                            pairs_s = [pairs_s[x] for x in rng.choice(len(pairs_s), size=3, replace=False)]
                        for (s1, s2) in pairs_s:
                            w, margin, dlt = resolve_quartet_from_dist(D3, s1, s2, b_idx, o_idx)
                            # w == 0 => (s1, s2) | (D, O)  --> D is OUTSIDE CL clade (Traditional / Independent!)
                            # w in (1, 2) => (s1, D) or (s2, D) --> D INTRUDES inside CL clade (Dive / Borrowing!)
                            # Wait: also check if O itself is noisy! Check the margin!
                            oq_rows.append((
                                int(gid), int(comp_id), int(cl_rawi), int(cl_dy),
                                "REAL_BYPASS", is_lone, meets_cl_teacher,
                                b_trusted, b_unknown, b_accused, int(brow.book_year),
                                int(w == 0), int(w != 0), float(margin), float(dlt),
                            ))

                # Also record the TWO EXACT CONTROLS on the EXACT SAME CL clade!
                # Control 1: Different-Companion Outgroup O (guaranteed NOT a same-companion dive!)
                if sel_out:
                    o_idx = len(c_rows)
                    res_o = compute_clade_intrusion(D3, cl_reps, o_idx)
                    intr_rows.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy), len(cl_reps),
                        "CTRL_DIFF_COMP_OUTGROUP", -1, 0, -1, -1, -1, int(sel_out[0].book_year),
                        res_o["min_d"], res_o["second_d"], res_o["med_d"], res_o["med_w"],
                        res_o["intrude_margin"], res_o["gap_to_second"],
                        res_o["closer_than_siblings"], res_o["sharp_dive_flag"],
                    ))
                # Control 2: Planted 100% Dive (2nd book of one of CL's own students!)
                if planted_dive_idx is not None:
                    res_p = compute_clade_intrusion(D3, cl_reps, planted_dive_idx)
                    intr_rows.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy), len(cl_reps),
                        "CTRL_PLANTED_100PCT_DIVE", -1, 1, -1, -1, -1, int(c_rows[planted_dive_idx].book_year),
                        res_p["min_d"], res_p["second_d"], res_p["med_d"], res_p["med_w"],
                        res_p["intrude_margin"], res_p["gap_to_second"],
                        res_p["closer_than_siblings"], res_p["sharp_dive_flag"],
                    ))
                    if sel_out:
                        o_idx = len(c_rows)
                        # Pick S1 = the student whose 2nd book is planted_dive_idx, and S2 = another student of CL
                        s1 = cl_reps[0]
                        # Find exact matching student
                        for rep in cl_reps:
                            if rep != planted_dive_idx:
                                # Check if they share direct student of cl_rawi
                                c_rep = chains[rep]
                                c_pd = chains[planted_dive_idx]
                                if cl_rawi in c_rep and cl_rawi in c_pd:
                                    pr = c_rep.index(cl_rawi)
                                    pp = c_pd.index(cl_rawi)
                                    if pr >= 1 and pp >= 1 and c_rep[pr - 1] == c_pd[pp - 1]:
                                        s1 = rep
                                        break
                        other_reps = [r for r in cl_reps if r != s1]
                        if other_reps:
                            s2 = other_reps[0]
                            w, margin, dlt = resolve_quartet_from_dist(D3, s1, s2, planted_dive_idx, o_idx)
                            oq_rows.append((
                                int(gid), int(comp_id), int(cl_rawi), int(cl_dy),
                                "CTRL_PLANTED_100PCT_DIVE", -1, 1, -1, -1, -1, int(c_rows[planted_dive_idx].book_year),
                                int(w == 0), int(w != 0), float(margin), float(dlt),
                            ))

    idf = pd.DataFrame(intr_rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy", "n_cl_students",
        "kind", "is_lone", "meets_cl_teacher",
        "b_trusted", "b_unknown", "b_accused", "book_year",
        "min_d", "second_d", "med_d", "med_w",
        "intrude_margin", "gap_to_second", "closer_than_siblings", "sharp_dive_flag",
    ])
    oqdf = pd.DataFrame(oq_rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy",
        "kind", "is_lone", "meets_cl_teacher",
        "b_trusted", "b_unknown", "b_accused", "book_year",
        "outside_cl", "intrudes_cl", "margin", "delta",
    ])
    idf.to_parquet(LOCAL_DIR / "t2_clade_intrusion.parquet", index=False)
    oqdf.to_parquet(LOCAL_DIR / "t2_outgroup_quartets.parquet", index=False)

    print(f"Part A finished in {time.time()-t0:.1f}s! Clade-intrusion records={len(idf):,}, Outgroup quartets={len(oqdf):,}\n")

    print("--- 1. CLADE-INTRUSION CALIBRATION (REAL BYPASS vs DIFF-COMPANION OUTGROUP vs PLANTED 100% DIVE) ---")
    for k in ["CTRL_DIFF_COMP_OUTGROUP", "REAL_BYPASS", "CTRL_PLANTED_100PCT_DIVE"]:
        s = idf[idf["kind"] == k]
        if len(s) < 10:
            continue
        p_c, _, l_c, h_c, nt = theme_cluster_bootstrap(s["group_id"].values, s["closer_than_siblings"].values)
        p_s, _, l_s, h_s, _ = theme_cluster_bootstrap(s["group_id"].values, s["sharp_dive_flag"].values)
        p_m, _, l_m, h_m, _ = theme_cluster_bootstrap(s["group_id"].values, s["intrude_margin"].values)
        p_g, _, l_g, h_g, _ = theme_cluster_bootstrap(s["group_id"].values, s["gap_to_second"].values)
        print(
            f"  {k:26s} (n={len(s):5,d}, {nt:4,d} th): "
            f"CloserThanSibs={p_c*100:5.1f}% [{l_c*100:4.1f}-{h_c*100:4.1f}] | "
            f"SharpDive={p_s*100:5.1f}% [{l_s*100:4.1f}-{h_s*100:4.1f}] | "
            f"IntrMargin={p_m:+.4f} | Gap2nd={p_g:.4f}"
        )

    # Stratify REAL_BYPASS by: Lone vs Corroborated, Meets CL Teacher vs Companion, Critic Rating, Book Era, CL Era!
    rb = idf[idf["kind"] == "REAL_BYPASS"]
    print("\n--- 2. REAL BYPASS STRATIFICATION (WHO DIVES AND WHO IS INDEPENDENT?) ---")
    strata = [
        ("Lone bypass (single strand / gharib)", rb["is_lone"] == 1),
        ("Corroborated bypass (>=2 strands)", rb["is_lone"] == 0),
        ("Shallow bypass (meets CL's teacher)", rb["meets_cl_teacher"] == 1),
        ("Deep bypass (only shares Companion)", rb["meets_cl_teacher"] == 0),
        ("Bypass chain: All-Trusted (rank 1-4)", rb["b_trusted"] == 1),
        ("Bypass chain: Unknown (rank 6-7)", rb["b_unknown"] == 1),
        ("Bypass chain: Accused Liar/Matruk", rb["b_accused"] == 1),
        ("Early book (<= 261 AH)", rb["book_year"] <= 261),
        ("Mid book (262-360 AH)", (rb["book_year"] > 261) & (rb["book_year"] <= 360)),
        ("Late book (> 360 AH)", rb["book_year"] > 360),
        ("CL died 70-130 AH", (rb["cl_dy"] >= 70) & (rb["cl_dy"] < 130)),
        ("CL died 130-165 AH", (rb["cl_dy"] >= 130) & (rb["cl_dy"] < 165)),
        ("CL died 165-210 AH", (rb["cl_dy"] >= 165) & (rb["cl_dy"] <= 210)),
    ]
    for lbl, m in strata:
        s = rb[m]
        if len(s) < 20:
            continue
        p_c, _, l_c, h_c, nt = theme_cluster_bootstrap(s["group_id"].values, s["closer_than_siblings"].values)
        p_s, _, l_s, h_s, _ = theme_cluster_bootstrap(s["group_id"].values, s["sharp_dive_flag"].values)
        p_m, _, _, _, _ = theme_cluster_bootstrap(s["group_id"].values, s["intrude_margin"].values)
        print(
            f"  {lbl:38s} (n={len(s):5,d}, {nt:4,d} th): "
            f"CloserSib={p_c*100:5.1f}% [{l_c*100:4.1f}-{h_c*100:4.1f}] | "
            f"SharpDive={p_s*100:5.1f}% [{l_s*100:4.1f}-{h_s*100:4.1f}] | "
            f"Margin={p_m:+.4f}"
        )

    print("\n--- 3. OUTGROUP-ROOTED QUARTET ((S1, S2) | (D, O_diff_comp)) — ZERO SELECTION BIAS! ---")
    print("  (If D is genuinely independent of CL, words group (S1,S2)|(D,O) >> 33.3%; if D copied from S1, (S1,S2) collapses!)")
    for k in ["REAL_BYPASS", "CTRL_PLANTED_100PCT_DIVE"]:
        s = oqdf[oqdf["kind"] == k]
        if len(s) < 15:
            continue
        p_out, _, l_out, h_out, nt = theme_cluster_bootstrap(s["group_id"].values, s["outside_cl"].values)
        # Also top clarity half
        med_m = s["margin"].median()
        sc = s[s["margin"] >= med_m]
        p_c, _, l_c, h_c, ntc = theme_cluster_bootstrap(sc["group_id"].values, sc["outside_cl"].values)
        print(f"  {k:26s}: D-outside-CL = {p_out*100:5.2f}% [{l_out*100:5.2f}-{h_out*100:5.2f}%] (n={len(s):5,d}, {nt:4,d} th) | Top-half clarity: {p_c*100:5.2f}% [{l_c*100:5.2f}-{h_c*100:5.2f}%]")

    rbq = oqdf[oqdf["kind"] == "REAL_BYPASS"]
    for lbl, m in [
        ("Lone bypass", rbq["is_lone"] == 1),
        ("Corroborated bypass", rbq["is_lone"] == 0),
        ("Shallow (meets CL teacher)", rbq["meets_cl_teacher"] == 1),
        ("Deep (only Companion)", rbq["meets_cl_teacher"] == 0),
        ("All-Trusted bypass", rbq["b_trusted"] == 1),
        ("Accused Liar/Matruk bypass", rbq["b_accused"] == 1),
        ("CL died 70-130 AH", (rbq["cl_dy"] >= 70) & (rbq["cl_dy"] < 130)),
        ("CL died 130-165 AH", (rbq["cl_dy"] >= 130) & (rbq["cl_dy"] < 165)),
        ("CL died 165-210 AH", (rbq["cl_dy"] >= 165) & (rbq["cl_dy"] <= 210)),
    ]:
        s = rbq[m]
        if len(s) < 20:
            continue
        p_out, _, l_out, h_out, nt = theme_cluster_bootstrap(s["group_id"].values, s["outside_cl"].values)
        print(f"    {lbl:28s}: D-outside-CL = {p_out*100:5.2f}% [{l_out*100:5.2f}-{h_out*100:5.2f}%] (n={len(s):5,d}, {nt:3,d} th)")


def run_part_b_four_gamete() -> None:
    print("\n" + "=" * 86)
    print("PART B: FOUR-GAMETE RECOMBINATION & LINKAGE DISEQUILIBRIUM (LD) DECAY ON 21M ALIGNED SITES")
    print("=" * 86)
    t0 = time.time()
    con = get_con(4)

    # Pull informative variant sites for open-split clusters (strictly open themes, non-copy full texts!)
    # Select clusters with 8..60 witnesses and >=6 informative sites (where top 2 alleles each appear >=2 times!)
    print("Loading aligned variant sites from out/sites.parquet (strictly 80% open split)...")
    s_df = con.execute(
        """
        WITH open_v AS (
            SELECT
                t.version_id,
                t.group_id,
                t.book_id,
                t.attrib_basis,
                u.cluster_id
            FROM texts_open t
            JOIN units_open u ON t.version_id = u.version_id
            WHERE t.kind = 'full'
              AND COALESCE(t.copy_of, -1) < 0
        ),
        good_clusters AS (
            SELECT cluster_id, MIN(group_id) AS group_id, COUNT(DISTINCT version_id) AS nv
            FROM open_v
            GROUP BY cluster_id
            HAVING nv BETWEEN 8 AND 60
            LIMIT 1500
        )
        SELECT
            gc.group_id,
            s.cluster_id,
            s.site_no,
            s.col_from,
            s.version_id,
            s.reading_id,
            ov.attrib_basis
        FROM sites s
        JOIN good_clusters gc ON s.cluster_id = gc.cluster_id
        JOIN open_v ov ON s.version_id = ov.version_id AND s.cluster_id = ov.cluster_id
        WHERE s.n_readings >= 2
        """
    ).fetchdf()
    print(f"Loaded {len(s_df):,} aligned site-witness rows across {s_df['cluster_id'].nunique():,} open clusters in {time.time()-t0:.1f}s")

    # For each cluster, test ALL pairs of informative sites (top-2 alleles each >=2 witnesses):
    # Compute:
    #   - 4-gamete incompatibility (all 4 combinations (0,0),(0,1),(1,0),(1,1) exist!)
    #   - Linkage Disequilibrium r^2 = D^2 / (p1*(1-p1)*p2*(1-p2))
    #   - Physical separation in alignment columns: dcol = |col_2 - col_1|
    # Compare: Single-chain-only witnesses vs Including Multi-Chain (attrib_basis != 'single') witnesses!
    pair_records = []
    # Also test per-witness chimeric breakpoint score (first-half vs second-half neighbor mismatch!)
    witness_chimera = []

    for (gid, cid), cgrp in s_df.groupby(["group_id", "cluster_id"], sort=False):
        # Pivot site_no x version_id -> reading_id (keep single-chain witnesses first)
        single_vids = set(cgrp[cgrp["attrib_basis"] == "single"]["version_id"].unique())
        multi_vids = set(cgrp[cgrp["attrib_basis"] != "single"]["version_id"].unique())
        if len(single_vids) < 6:
            continue

        # Build informative binary sites on single-chain witnesses (top-2 alleles each >=2)
        site_info = []
        for (sno, cfrom), sg in cgrp[cgrp["version_id"].isin(single_vids)].groupby(["site_no", "col_from"], sort=False):
            vc = sg["reading_id"].value_counts()
            if len(vc) < 2 or int(vc.iloc[1]) < 2:
                continue
            a0, a1 = int(vc.index[0]), int(vc.index[1])
            amap = {}
            for r in sg.itertuples(index=False):
                if pd.isna(r.reading_id):
                    continue
                rid = int(r.reading_id)
                if rid == a0:
                    amap[int(r.version_id)] = 0
                elif rid == a1:
                    amap[int(r.version_id)] = 1
            if len(amap) >= 6:
                site_info.append((int(cfrom), amap))

        if len(site_info) < 4:
            continue
        site_info.sort(key=lambda x: x[0])
        if len(site_info) > 35:
            # Evenly subsample 35 sites along text
            idxs = np.linspace(0, len(site_info) - 1, 35, dtype=int)
            site_info = [site_info[i] for i in idxs]

        # Compute LD r^2 and 4-gamete test across site pairs
        for i in range(len(site_info)):
            col1, m1 = site_info[i]
            for j in range(i + 1, len(site_info)):
                col2, m2 = site_info[j]
                shared = set(m1.keys()) & set(m2.keys())
                if len(shared) < 6:
                    continue
                c00 = c01 = c10 = c11 = 0
                for v in shared:
                    a, b = m1[v], m2[v]
                    if a == 0 and b == 0:
                        c00 += 1
                    elif a == 0 and b == 1:
                        c01 += 1
                    elif a == 1 and b == 0:
                        c10 += 1
                    else:
                        c11 += 1
                tot = c00 + c01 + c10 + c11
                p1 = (c10 + c11) / tot
                p2 = (c01 + c11) / tot
                denom = p1 * (1.0 - p1) * p2 * (1.0 - p2)
                if denom < 1e-6:
                    continue
                D_ld = (c11 / tot) - p1 * p2
                r2 = (D_ld * D_ld) / denom
                four_g = int(c00 > 0 and c01 > 0 and c10 > 0 and c11 > 0)
                pair_records.append((int(gid), int(col2 - col1), float(r2), four_g))

        # Chimeric breakpoint test: split sites into 1st half vs 2nd half!
        # For each witness v (both single-chain and multi-chain), check whether its nearest
        # neighbor on the 1st half is DIFFERENT from its nearest neighbor on the 2nd half,
        # AND compute chimeric gain = (sim_first(v, best1) + sim_second(v, best2)) / 2 - sim_full(v, best_full)!
        if len(site_info) >= 8:
            mid = len(site_info) // 2
            # Build full allele map including multi-chain witnesses
            full_sites = []
            for (sno, cfrom), sg in cgrp.groupby(["site_no", "col_from"], sort=False):
                vc = sg["reading_id"].value_counts()
                if len(vc) >= 2 and int(vc.iloc[1]) >= 2:
                    amap = {int(r.version_id): int(r.reading_id) for r in sg.itertuples(index=False) if not pd.isna(r.reading_id)}
                    full_sites.append((int(cfrom), amap))
            full_sites.sort(key=lambda x: x[0])
            if len(full_sites) >= 8:
                fmid = len(full_sites) // 2
                h1 = full_sites[:fmid]
                h2 = full_sites[fmid:]
                all_v = sorted(single_vids | multi_vids)
                for v in all_v:
                    best_full = -1.0
                    best_h1 = -1.0
                    best_h2 = -1.0
                    for u in all_v:
                        if u == v:
                            continue
                        m1 = t1 = m2 = t2 = 0
                        for _, am in h1:
                            if v in am and u in am:
                                t1 += 1
                                if am[v] == am[u]:
                                    m1 += 1
                        for _, am in h2:
                            if v in am and u in am:
                                t2 += 1
                                if am[v] == am[u]:
                                    m2 += 1
                        if t1 >= 3 and t2 >= 3:
                            s1 = m1 / t1
                            s2 = m2 / t2
                            sf = (m1 + m2) / (t1 + t2)
                            if sf > best_full:
                                best_full = sf
                            if s1 > best_h1:
                                best_h1 = s1
                            if s2 > best_h2:
                                best_h2 = s2
                    if best_full >= 0:
                        chim_gain = 0.5 * (best_h1 + best_h2) - best_full
                        witness_chimera.append((int(gid), int(v), int(v in multi_vids), float(chim_gain), float(best_full)))

    pdf = pd.DataFrame(pair_records, columns=["group_id", "dcol", "r2", "four_gamete"])
    wdf = pd.DataFrame(witness_chimera, columns=["group_id", "version_id", "is_multi", "chimera_gain", "best_full_sim"])
    pdf.to_parquet(LOCAL_DIR / "t2_ld_four_gamete.parquet", index=False)
    wdf.to_parquet(LOCAL_DIR / "t2_chimera.parquet", index=False)

    print(f"Evaluated {len(pdf):,} informative site pairs across {pdf['group_id'].nunique():,} open themes!\n")
    print("--- 1. LINKAGE DISEQUILIBRIUM (r^2) & FOUR-GAMETE INCOMPATIBILITY vs WORD DISTANCE ---")
    print("  (If r^2 DECAYS and 4-gamete RISES with word distance, texts undergo physical recombination/chimeric stitching!)")
    for lo_d, hi_d in [(1, 4), (4, 8), (8, 15), (15, 30), (30, 60), (60, 150), (150, 1000)]:
        s = pdf[(pdf["dcol"] >= lo_d) & (pdf["dcol"] < hi_d)]
        if len(s) < 50:
            continue
        p_r2, _, l_r2, h_r2, nt = theme_cluster_bootstrap(s["group_id"].values, s["r2"].values)
        p_4g, _, l_4g, h_4g, _ = theme_cluster_bootstrap(s["group_id"].values, s["four_gamete"].values)
        print(
            f"  Distance {lo_d:3d}–{hi_d:3d} cols (n={len(s):6,d}, {nt:3,d} th): "
            f"LD r^2 = {p_r2:.4f} [{l_r2:.4f}-{h_r2:.4f}] | "
            f"4-Gamete Incompat = {p_4g*100:5.2f}% [{l_4g*100:5.2f}-{h_4g*100:5.2f}%]"
        )

    print("\n--- 2. CHIMERIC BREAKPOINT TEST: SINGLE-CHAIN vs EXPLICIT MULTI-CHAIN (TAHWIL) WITNESSES ---")
    if len(wdf) > 0:
        for lbl, m in [
            ("Single-chain witnesses", wdf["is_multi"] == 0),
            ("Explicit multi-chain (tahwil) witnesses", wdf["is_multi"] == 1),
        ]:
            s = wdf[m]
            if len(s) < 20:
                continue
            p_g, _, l_g, h_g, nt = theme_cluster_bootstrap(s["group_id"].values, s["chimera_gain"].values)
            p_hi, _, l_hi, h_hi, _ = theme_cluster_bootstrap(s["group_id"].values, (s["chimera_gain"] >= 0.15).values)
            print(
                f"  {lbl:40s} (n={len(s):5,d}, {nt:3,d} th): "
                f"ChimeraGain={p_g:+.4f} [{l_g:+.4f}-{h_g:+.4f}] | StrongChimera(>=0.15)={p_hi*100:5.2f}% [{l_hi*100:4.2f}-{h_hi*100:4.2f}%]"
            )


def main() -> None:
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    run_part_a_diving(df, rawi_dy)
    run_part_b_four_gamete()


if __name__ == "__main__":
    main()
