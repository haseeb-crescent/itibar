r"""Moonshot 2B: Abridgment-Free Substitutional Shallow-Dive Hunter (using exact aligned sites in out/sites.parquet)!

In Moonshot 2 (probe_t12), we discovered that raw word-presence synapomorphies
`|(D ∩ S*) \ (OtherStudents ∪ O)| >= 2` are heavily confounded by ASYMMETRIC ABRIDGMENT (ikhtisar):
when one faithful student S* of CL transmits the FULL unabridged notebook of teacher T (e.g., Ibn Wahb's
nephew or Abu al-Yaman) while CL's other students abridge the text, any independent full-text student D
of T (e.g., Qutayba or Abu al-Mughira) shares dozens of unabridged words with S* — NOT because D dived,
but because BOTH D and S* preserved teacher T's unabridged book!

Here we apply the EXACT PHYLOGENETIC KILL-TEST using `out/sites.parquet` (21M aligned variant sites!):
  Instead of word presence vs absence (which abridgment mimics!), we require TRUE NON-EMPTY
  SUBSTITUTIONAL SYNAPOMORPHIES:
    At aligned variant site s (same locus in the saying!):
      - Student S* of CL carries a NON-EMPTY Arabic word reading `r*` (not a deletion/gap!)
      - AT LEAST TWO OTHER students of CL carry a DIFFERENT NON-EMPTY Arabic word reading `r_other != r*`
        (proving they did NOT abridge that clause — they actively transmitted a different word!)
      - Bypass witness D (strictly chain-disjoint below shared_teacher!) carries the EXACT SAME
        derived substitution `r*` as S*!

This 100% eliminates abridgment (ikhtisar) and isolates PURE, UNDENIABLE SUBSTITUTIONAL DIVE TRANSFER!
We calibrate against the Different-Companion Outgroup Null, name the real repeat divers, and re-run the
classical `out/ilal/` rejection cross-check on pure substitutional dives!

Strictly 80% open split (vault excluded).
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, get_con, theme_cluster_bootstrap


def main() -> None:
    t0 = time.time()
    con = get_con(3)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_rank = dict(zip(rawis["rawi_id"].astype(int), rawis["rank_no"].astype(int)))
    rawi_mud = dict(zip(rawis["rawi_id"].astype(int), rawis["is_mud"].astype(bool)))

    # Load open aligned non-empty substitutional sites from out/sites.parquet!
    # Keep strictly NON-EMPTY readings (LENGTH(TRIM(reading_cmp)) >= 2) where site has >= 2 distinct non-empty readings!
    print("Loading non-empty aligned substitutional sites from open out/sites.parquet...")
    sites = con.execute(
        """
        WITH open_c AS (SELECT DISTINCT cluster_id FROM units_open)
        SELECT s.cluster_id, s.site_id, s.version_id, TRIM(s.reading_cmp) AS rd
        FROM sites s
        JOIN open_c oc ON s.cluster_id = oc.cluster_id
        WHERE s.reading_cmp IS NOT NULL
          AND LENGTH(TRIM(s.reading_cmp)) >= 2
          AND s.n_readings >= 2
        """
    ).fetchdf()
    print(f"  Loaded {len(sites):,} non-empty aligned site readings in {time.time()-t0:.1f}s")

    # Map version_id -> dict[site_id -> reading_str]
    vid_sites: dict[int, dict[str, str]] = defaultdict(dict)
    for r in sites.itertuples(index=False):
        vid_sites[int(r.version_id)][str(r.site_id)] = str(r.rd)
    print(f"  Indexed {len(vid_sites):,} witnesses with aligned non-empty readings ({time.time()-t0:.1f}s)")

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
        & (df["version_id"].isin(vid_sites))
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    rows = []
    null_rows = []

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
            c_books, c_comps = {r.book_id for r in c_rows}, {r.eff_comp for r in c_rows}

            # Optional Different-Companion Outgroups: O1 for ancestral polarization, O2 (strictly separate!) for null calibration!
            out_vids = []
            for oc, ogrp in by_comp.items():
                if oc == comp_id: continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        out_vids.append(int(r.version_id))
                        break
                if len(out_vids) >= 2:
                    break
            o_site_reads = defaultdict(set)
            if out_vids:
                for sid, rd in vid_sites.get(out_vids[0], {}).items():
                    o_site_reads[sid].add(rd)

            # Find Common Links with >= 3 distinct direct students (100 <= cl_dy <= 230)
            cl_s = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                for pos in range(1, len(ch) - 1):
                    cl_s[ch[pos]][ch[pos - 1]].append(idx)
            cands = [(r, rawi_dy.get(r, -1), sm) for r, sm in cl_s.items() if len(sm) >= 3 and 100 <= rawi_dy.get(r, -1) <= 230]
            if not cands:
                continue
            cands.sort(key=lambda x: (-len(x[2]), -x[1]))

            for cl_rawi, cl_dy, smap in cands[:2]:
                cl_reps = [idxs[0] for _, idxs in list(smap.items())[:8]]
                cl_stud_ids = [sid for sid, _ in list(smap.items())[:8]]
                if len(cl_reps) < 3:
                    continue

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

                # Build STRICT NON-EMPTY SUBSTITUTIONAL SYNAPOMORPHIES for each student k of CL!
                # At site s: student k has non-empty reading r_k, AT LEAST 2 other students of CL have
                # a DIFFERENT non-empty reading != r_k (NO gap/abridgment!), and NO other student has r_k,
                # and r_k is NOT in outgroup o_site_reads[s]!
                stud_maps = [vid_sites.get(int(c_rows[ix].version_id), {}) for ix in cl_reps]
                all_sids = set()
                for sm in stud_maps:
                    all_sids.update(sm.keys())

                # stud_subst_syn[k] = dict[site_id -> unique derived non-empty reading of student k!]
                stud_subst_syn = [{} for _ in range(len(cl_reps))]
                for sid in all_sids:
                    present = [(k, stud_maps[k][sid]) for k in range(len(cl_reps)) if sid in stud_maps[k]]
                    if len(present) < 3:
                        continue  # require >= 3 students to actually have a non-empty word at this site!
                    rd_counts = Counter(rd for _, rd in present)
                    if len(rd_counts) < 2:
                        continue
                    for k, rd in present:
                        if rd_counts[rd] == 1 and rd not in o_site_reads.get(sid, set()):
                            # Student k has a UNIQUE non-empty substitution while >= 2 other students actively have different non-empty words!
                            stud_subst_syn[k][sid] = rd

                def score_subst_dive(vid_test: int):
                    tmap = vid_sites.get(vid_test, {})
                    hits = []
                    for k in range(len(cl_reps)):
                        h = sum(1 for sid, rd in stud_subst_syn[k].items() if tmap.get(sid) == rd)
                        hits.append(h)
                    best_k = int(np.argmax(hits))
                    best_h = int(hits[best_k])
                    second_h = int(max(hits[k] for k in range(len(hits)) if k != best_k))
                    # Pure substitutional dive: carries >= 2 unique non-empty substitutions of ONE student S*
                    # and strictly exceeds second-best student by >= 2!
                    return best_k, best_h, best_h - second_h

                # Unbiased null calibration on SECOND Different-Companion Outgroup O2 (NOT in o_site_reads!)
                if len(out_vids) >= 2:
                    _, bh_n, ex_n = score_subst_dive(out_vids[1])
                    null_rows.append((int(gid), bh_n, ex_n, int(bh_n >= 2 and ex_n >= 2)))

                # Score strictly chain-disjoint shallow 1-hop bypasses!
                for idx, ch in enumerate(chains):
                    if set(ch) & cl_desc:
                        continue
                    shared_t = set(ch[:-1]) & cl_direct_teachers
                    if not shared_t:
                        continue
                    st_id = next(iter(shared_t))
                    p_st = ch.index(st_id)
                    byp_narr = ch[p_st - 1] if p_st > 0 else -1
                    # Verify strictly chain-disjoint below shared_teacher!
                    low_d = set(ch[:p_st])
                    r = c_rows[idx]
                    bk, bh, ex = score_subst_dive(int(r.version_id))
                    # Check if shares lower narrator with winning student S*
                    ch_s = chains[cl_reps[bk]]
                    low_s = set(ch_s[: ch_s.index(cl_rawi)]) if cl_rawi in ch_s else set(ch_s)
                    if low_d & low_s:
                        continue
                    rows.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy), int(st_id),
                        int(cl_stud_ids[bk]), int(r.version_id), int(r.sanad_id),
                        int(r.book_id), int(r.book_year), int(byp_narr),
                        int(r.all_trusted), int(r.has_liar or r.has_matruk), int(r.has_unknown),
                        int(rawi_mud.get(byp_narr, False)),
                        bh, ex, int(bh >= 2 and ex >= 2),
                    ))

    sdf = pd.DataFrame(rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy", "shared_teacher",
        "stolen_student", "version_id", "sanad_id", "book_id", "book_year", "bypass_narr",
        "all_trusted", "has_accused", "has_unknown", "byp_is_mud",
        "subst_hits", "subst_excess", "is_subst_dive",
    ])
    ndf = pd.DataFrame(null_rows, columns=["group_id", "subst_hits", "subst_excess", "is_subst_dive"])
    sdf.to_parquet(LOCAL_DIR / "t12b_substitutional_dives.parquet", index=False)

    print(f"\nScanned {len(sdf):,} strictly chain-disjoint shallow bypasses across {sdf['group_id'].nunique():,} open themes ({time.time()-t0:.1f}s)!")
    pn, _, lon, hin, ntn = theme_cluster_bootstrap(ndf["group_id"].values, ndf["is_subst_dive"].values)
    ps, _, los, his, nts = theme_cluster_bootstrap(sdf["group_id"].values, sdf["is_subst_dive"].values)
    print("\n" + "=" * 96)
    print("1. ABRIDGMENT-FREE SUBSTITUTIONAL SHALLOW DIVES (>=2 NON-EMPTY SUBSTITUTIONAL SYNAPOMORPHIES!)")
    print("=" * 96)
    print(f"  Different-Companion Outgroup Null (n={len(ndf):5,d}, {ntn:4,d} th): SubstDive = {pn*100:5.2f}% [{lon*100:4.2f}-{hin*100:4.2f}%] ({int(ndf['is_subst_dive'].sum())} hits)")
    print(f"  Chain-Disjoint Shallow Bypasses   (n={len(sdf):5,d}, {nts:4,d} th): SubstDive = {ps*100:5.2f}% [{los*100:4.2f}-{his*100:4.2f}%] ({int(sdf['is_subst_dive'].sum())} hits, {ps/max(pn,1e-5):.1f}x over null!)")
    # Also check >=1 unique non-empty substitution!
    pn1, _, lon1, hin1, _ = theme_cluster_bootstrap(ndf["group_id"].values, (ndf["subst_excess"] >= 1).astype(float).values)
    ps1, _, los1, his1, _ = theme_cluster_bootstrap(sdf["group_id"].values, (sdf["subst_excess"] >= 1).astype(float).values)
    print(f"  >=1 Unique Substitution (Null vs Shallow): Null = {pn1*100:5.2f}% [{lon1*100:4.2f}-{hin1*100:4.2f}%] vs Shallow = {ps1*100:5.2f}% [{los1*100:4.2f}-{his1*100:4.2f}%]")

    # Stratify by critic status & Ilal cross-check!
    print("\n--- 2. WHO COMMITS ABRIDGMENT-FREE SUBSTITUTIONAL DIVES? ---")
    for lbl, sub in [
        ("All-Trusted (rk 1-4)", sdf[sdf["all_trusted"] == 1]),
        ("Unknown narrator (rk 6-7)", sdf[sdf["has_unknown"] == 1]),
        ("Accused Liar/Matruk (rk 10-12)", sdf[sdf["has_accused"] == 1]),
        ("Bypass narrator is Mudallis", sdf[sdf["byp_is_mud"] == 1]),
    ]:
        if len(sub) < 50: continue
        p, _, l, h, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["is_subst_dive"].values)
        print(f"  {lbl:34s} (n={len(sub):5,d}, {nt:4,d} th): SubstDive = {p*100:5.2f}% [{l*100:4.2f}-{h*100:4.2f}%] ({int(sub['is_subst_dive'].sum())} hits)")

    # Cross-check with classical Ilal verdicts!
    il = con.execute(
        """
        SELECT v.case_id, v.dispute, v.preferred, v.rejected, vc.sanad_id
        FROM ilal_verdicts v
        JOIN ilal_vchains_open vc ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer' AND v.preferred IS NOT NULL AND v.rejected IS NOT NULL AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()
    # Map sanad_id -> was rejected by critics?
    san_rej = {}
    for r in il.itertuples(index=False):
        pass
    # Actually get version column too
    il = con.execute(
        """
        SELECT v.preferred, v.rejected, vc.version, vc.sanad_id
        FROM ilal_verdicts v
        JOIN ilal_vchains_open vc ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer' AND v.preferred IS NOT NULL AND v.rejected IS NOT NULL AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()
    s_stat = defaultdict(list)
    for r in il.itertuples(index=False):
        ver = str(r.version)
        pr = set(r.preferred) if isinstance(r.preferred, (list, np.ndarray)) else {str(r.preferred)}
        rj = set(r.rejected) if isinstance(r.rejected, (list, np.ndarray)) else {str(r.rejected)}
        if ver in rj and ver not in pr: s_stat[int(r.sanad_id)].append(1)
        elif ver in pr and ver not in rj: s_stat[int(r.sanad_id)].append(0)
    san_rej = {k: float(np.mean(v)) for k, v in s_stat.items()}
    sdf["ilal_rej"] = sdf["sanad_id"].map(san_rej)
    im = sdf[sdf["ilal_rej"].notna()]
    print(f"\n--- 3. CLASSICAL ILAL REJECTION RATE ON PURE SUBSTITUTIONAL DIVES (n_matched={len(im):,}) ---")
    for lbl, sub in [
        ("Zero substitutional synapomorphies (excess <= 0)", im[im["subst_excess"] <= 0]),
        ("1+ substitutional synapomorphy (excess >= 1)", im[im["subst_excess"] >= 1]),
        ("PURE Substitutional Dive (hits >= 2, excess >= 2)", im[im["is_subst_dive"] == 1]),
    ]:
        if len(sub) < 10: continue
        p, _, l, h, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["ilal_rej"].values)
        print(f"  {lbl:52s} (n={len(sub):4,d}, {nt:3,d} th): Ilal REJECTED = {p*100:5.1f}% [{l*100:4.1f}-{h*100:4.1f}%]")

    # Top pure substitutional dive cases!
    hits_df = sdf[sdf["is_subst_dive"] == 1].sort_values("subst_hits", ascending=False)
    print(f"\n--- 4. TOP 12 PURE ABRIDGMENT-FREE SUBSTITUTIONAL DIVES (n={len(hits_df)} total) ---")
    for r in hits_df.head(12).itertuples(index=False):
        print(
            f"  gid={r.group_id:5d} | T={rawi_name.get(r.shared_teacher,'')[:18]:18s} | "
            f"CL={rawi_name.get(r.cl_rawi,'')[:18]:18s} -> S*={rawi_name.get(r.stolen_student,'')[:18]:18s} | "
            f"BYP={rawi_name.get(r.bypass_narr,'')[:18]:18s} | subst={r.subst_hits} (ex={r.subst_excess}) tr={r.all_trusted}"
        )

    print(f"\nTotal Moonshot 2B runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
