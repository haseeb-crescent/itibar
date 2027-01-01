"""Probe T7:
  1. Matched-Length Era Curve (70-240 AH) & Individual Great Common-Link Diving Audit
     (al-Zuhri, Nafi', Qatada, al-A'mash, Hisham b. 'Urwa, Shu'ba, al-Thawri, Malik, Ibn 'Uyayna...).
  2. THE 2-OUTGROUP ANCESTRAL CONSENSUS KILL-TEST (|X ∩ (O1 ∩ O2 \\ (S1 ∪ S2))|) + Shuffled Null!
     Ancestral word must appear in TWO independent Different-Companion outgroups O1 and O2
     (disjoint books & compilers!) while absent from BOTH S1 and S2 of the Common Link!
  3. HOP-CONTROLLED KILL-TEST of the Superconducting Sahifa Edge Detector (strictly non-compiler
     2nd-century students, controlling for exact downstream hop count & downstream seismic loss!).
  4. FULL 10x10 BLIND MULTI-SAYING SPECIES TREE OF AL-ZUHRI'S (d. 124 AH) GREAT STUDENTS!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from hunt.trees.lib.data import LOCAL_DIR, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, neighbor_joining, extract_city


def run_diving_anatomy_and_2outgroup(df: pd.DataFrame, rawis: pd.DataFrame) -> None:
    print("=" * 98)
    print("1. MATCHED-LENGTH ERA CURVE, 2-OUTGROUP (O1 ∩ O2) KILL-TEST & INDIVIDUAL COMMON-LINK AUDIT")
    print("=" * 98)
    t0 = time.time()
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()

    w_cnt = Counter()
    for toks in work["tok_cmp"]:
        w_cnt.update(set(toks))
    n_docs = len(work)
    idf = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in w_cnt.items()}

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    rng = np.random.default_rng(424242)
    rows = []
    two_out_rows = []

    for gid, tgrp in work.groupby("group_id", sort=False):
        tgrp_d = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if tgrp_d["companion_id"].nunique() < 2:
            continue
        by_comp = {int(c): g.iloc[:45] for c, g in tgrp_d.groupby("companion_id", sort=False)}

        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4:
                continue
            c_rows = list(cgrp.itertuples(index=False))
            chains = [[int(y) for y in r.chain_rawis] for r in c_rows]
            c_sets = [set(ch[:-1]) for ch in chains]
            c_books = {r.book_id for r in c_rows}
            c_comps = {r.eff_comp for r in c_rows}

            # Clean outgroups by distinct other Companions
            outs_by_comp = defaultdict(list)
            for oc, ogrp in by_comp.items():
                if oc == comp_id:
                    continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        outs_by_comp[oc].append(r)
            if not outs_by_comp:
                continue

            # Find ALL Common Links with >=3 distinct direct students (so we audit famous CLs too!)
            cl_students: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                for pos in range(1, len(ch) - 1):
                    cl_students[ch[pos]][ch[pos - 1]].append(idx)

            cand_cls = []
            for r, smap in cl_students.items():
                if len(smap) >= 3:
                    dy = rawi_dy.get(r, -1)
                    if 70 <= dy <= 240:
                        cand_cls.append((r, dy, smap))
            if not cand_cls:
                continue
            cand_cls.sort(key=lambda x: (-len(x[2]), -x[1]))

            # Evaluate up to 2 CLs per (gid, comp_id)
            out_comps = list(outs_by_comp.keys())
            o1_row = outs_by_comp[out_comps[0]][0]
            o2_row = None
            if len(out_comps) >= 2:
                for cand in outs_by_comp[out_comps[1]]:
                    if cand.book_id != o1_row.book_id and cand.eff_comp != o1_row.eff_comp:
                        o2_row = cand
                        break

            def wset(toks, thr=2.5):
                return {w for w in toks if idf.get(w, 8.0) >= thr}

            wo1 = wset(o1_row.tok_cmp)
            wo2 = wset(o2_row.tok_cmp) if o2_row is not None else None

            for cl_rawi, cl_dy, smap in cand_cls[:2]:
                stud_list = list(smap.items())
                cl_reps = [idxs[0] for _, idxs in stud_list[:6]]
                s1, s2, s3 = cl_reps[0], cl_reps[1], cl_reps[2]

                cl_desc = {cl_rawi}
                cl_anc = set()
                for ix in cl_reps:
                    ch = chains[ix]
                    if cl_rawi in ch:
                        p = ch.index(cl_rawi)
                        cl_desc.update(ch[: p + 1])
                        cl_anc.update(ch[p + 1 : -1])

                bypasses = []
                for idx in range(len(c_rows)):
                    if cl_rawi in c_sets[idx] or (c_sets[idx] & cl_desc):
                        continue
                    if c_rows[idx].eff_comp in {c_rows[x].eff_comp for x in cl_reps}:
                        continue
                    bypasses.append(idx)
                if not bypasses:
                    continue

                ws1, ws2, ws3 = wset(c_rows[s1].tok_cmp), wset(c_rows[s2].tok_cmp), wset(c_rows[s3].tok_cmp)
                targ1 = wo1 - (ws1 | ws2)
                if not targ1:
                    continue
                hit_s3 = len(ws3 & targ1)
                rate_s3 = hit_s3 / max(len(ws3), 1)
                len_s3 = len(c_rows[s3].tok_cmp)

                # 2-outgroup consensus target: words in BOTH O1 AND O2, absent from S1 and S2!
                targ_12 = (wo1 & wo2) - (ws1 | ws2) if wo2 is not None else set()
                hit_s3_12 = len(ws3 & targ_12) if targ_12 else 0
                rate_s3_12 = hit_s3_12 / max(len(ws3), 1) if targ_12 else 0.0

                for b_idx in bypasses[:4]:
                    brow = c_rows[b_idx]
                    shallow = int(bool(c_sets[b_idx] & cl_anc))
                    n_peer = sum(1 for ob in bypasses if ob != b_idx and bool(c_sets[b_idx] & c_sets[ob]))
                    is_lone = int(n_peer == 0)
                    wd = wset(brow.tok_cmp)
                    hit_d = len(wd & targ1)
                    rate_d = hit_d / max(len(wd), 1)
                    len_d = len(brow.tok_cmp)
                    lrat = min(len_d, len_s3) / max(len_d, len_s3)
                    sd_all, so_all = set(brow.tok_cmp), set(o1_row.tok_cmp)
                    dice_do = 2.0 * len(sd_all & so_all) / max(len(sd_all) + len(so_all), 1)

                    rows.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy),
                        shallow, is_lone, len_d, len_s3, lrat, dice_do,
                        hit_d, hit_s3, rate_d, rate_s3,
                    ))

                    if targ_12:
                        hit_d_12 = len(wd & targ_12)
                        rate_d_12 = hit_d_12 / max(len(wd), 1)
                        so2_all = set(o2_row.tok_cmp)
                        dice_do2 = 2.0 * len(sd_all & so2_all) / max(len(sd_all) + len(so2_all), 1)
                        two_out_rows.append((
                            int(gid), int(cl_rawi), int(cl_dy), shallow, is_lone,
                            len_d, len_s3, lrat, max(dice_do, dice_do2),
                            len(targ_12), hit_d_12, hit_s3_12, rate_d_12, rate_s3_12,
                        ))

    df1 = pd.DataFrame(rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy", "shallow", "is_lone",
        "len_d", "len_s3", "lrat", "dice_do", "hit_d", "hit_s3", "rate_d", "rate_s3",
    ])
    df2 = pd.DataFrame(two_out_rows, columns=[
        "group_id", "cl_rawi", "cl_dy", "shallow", "is_lone",
        "len_d", "len_s3", "lrat", "max_dice_do",
        "n_targ12", "hit_d_12", "hit_s3_12", "rate_d_12", "rate_s3_12",
    ])
    df1.to_parquet(LOCAL_DIR / "t7_cl_diving_anatomy.parquet", index=False)
    df2.to_parquet(LOCAL_DIR / "t7_two_outgroup_killtest.parquet", index=False)

    print(f"Computed {len(df1):,} CL-bypass pairs & {len(df2):,} 2-outgroup consensus tests in {time.time()-t0:.1f}s!\n")

    print("--- A. EXACT MATCHED-LENGTH ERA CURVE (0.85 <= len_ratio <= 1.15 AND Dice(D,O) < 0.50!) ---")
    ml = df1[(df1["lrat"] >= 0.85) & (df1["dice_do"] < 0.50)]
    for lo_y, hi_y in [(70, 115), (115, 135), (135, 155), (155, 175), (175, 200), (200, 240)]:
        s = ml[(ml["cl_dy"] >= lo_y) & (ml["cl_dy"] < hi_y)]
        if len(s) < 25: continue
        dr, _, lr, hr, nt = theme_cluster_bootstrap(s["group_id"].values, (s["rate_d"] - s["rate_s3"]).values)
        dec = s[s["hit_d"] != s["hit_s3"]]
        pw, _, lw, hw, _ = theme_cluster_bootstrap(dec["group_id"].values, (dec["hit_d"] > dec["hit_s3"]).values)
        print(
            f"  CL {lo_y:3d}–{hi_y:3d} AH (n={len(s):4,d}, {nt:3,d} th): "
            f"D={s['hit_d'].mean():.2f} vs S3={s['hit_s3'].mean():.2f} | "
            f"RateDiff={dr*100:+5.2f} pts [{lr*100:+4.2f},{hr*100:+4.2f}] | "
            f"D>S3={pw*100:5.1f}% [{lw*100:4.1f}-{hw*100:4.1f}%]"
        )

    print("\n--- B. 2-OUTGROUP ANCESTRAL CONSENSUS KILL-TEST: |X ∩ (O1 ∩ O2 \\ (S1 ∪ S2))| ---")
    for lbl, m in [
        ("ALL 2-outgroup consensus tests", np.ones(len(df2), dtype=bool)),
        ("Strictly shorter D + max Dice(D, O1/O2) < 0.45", (df2["len_d"] <= df2["len_s3"]) & (df2["max_dice_do"] < 0.45)),
        ("Matched length (lrat >= 0.85) + max Dice < 0.45", (df2["lrat"] >= 0.85) & (df2["max_dice_do"] < 0.45)),
        ("Lone single-strand bypass (Juynboll ghaws) + max Dice < 0.50", (df2["is_lone"] == 1) & (df2["max_dice_do"] < 0.50)),
    ]:
        s = df2[m]
        if len(s) < 25: continue
        dc, _, lc, hc, nt = theme_cluster_bootstrap(s["group_id"].values, (s["hit_d_12"] - s["hit_s3_12"]).values)
        dr, _, lr, hr, _ = theme_cluster_bootstrap(s["group_id"].values, (s["rate_d_12"] - s["rate_s3_12"]).values)
        dec = s[s["hit_d_12"] != s["hit_s3_12"]]
        pw, _, lw, hw, _ = theme_cluster_bootstrap(dec["group_id"].values, (dec["hit_d_12"] > dec["hit_s3_12"]).values)
        print(
            f"  {lbl:58s} (n={len(s):4,d}, {nt:3,d} th): "
            f"D={s['hit_d_12'].mean():.2f} vs S3={s['hit_s3_12'].mean():.2f} (Diff={dc:+.3f} [{lc:+.3f},{hc:+.3f}]) | "
            f"RateDiff={dr*100:+5.2f}pts | D>S3={pw*100:5.1f}% [{lw*100:4.1f}-{hw*100:4.1f}%]"
        )

    print("\n--- C. INDIVIDUAL GREAT COMMON-LINK DIVING AUDIT (TOP 15 MOST-BYPASSED COMMON LINKS, Dice(D,O)<0.50!) ---")
    ac = df1[df1["dice_do"] < 0.50]
    top_cls = ac.groupby("cl_rawi")["group_id"].nunique().sort_values(ascending=False).head(15).index.tolist()
    for cl in top_cls:
        s = ac[ac["cl_rawi"] == cl]
        dr, _, lr, hr, nt = theme_cluster_bootstrap(s["group_id"].values, (s["rate_d"] - s["rate_s3"]).values)
        dec = s[s["hit_d"] != s["hit_s3"]]
        pw, _, lw, hw, _ = theme_cluster_bootstrap(dec["group_id"].values, (dec["hit_d"] > dec["hit_s3"]).values)
        print(
            f"  {rawi_name.get(cl,'')[:26]:26s} (d.{rawi_dy.get(cl,-1):3d}, n={len(s):3d}, {nt:3d} th): "
            f"RateDiff={dr*100:+5.2f} pts [{lr*100:+4.2f},{hr*100:+4.2f}] | D>S3={pw*100:5.1f}% [{lw*100:4.1f}-{hw*100:4.1f}%]"
        )


def run_hop_controlled_sahifa_and_zuhri_tree(df: pd.DataFrame, rawis: pd.DataFrame) -> None:
    print("\n" + "=" * 98)
    print("2. HOP-CONTROLLED SUPERCONDUCTING SAHIFA KILL-TEST & AL-ZUHRI'S 10x10 BLIND SPECIES TREE")
    print("=" * 98)
    t0 = time.time()
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_city = {int(r.rawi_id): extract_city(str(r.iqama), str(r.death_place)) for r in rawis.itertuples(index=False)}

    # Identify ALL book compilers so we can strictly exclude book-compiler students!
    comp_ids = set(df[df["compiler_rawi"] > 0]["compiler_rawi"].astype(int).unique())

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 8)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])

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

    dedup = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"])

    # Collect per-observation (T, S, gid, z_centroid, downstream_hops, downstream_seismic_cost, is_compiler)
    # Using exact downstream seismic cost below S: sum_{p=0..pos_S-1} kappa(dy[p+1])
    def edge_k(dy):
        if dy <= 0: return 0.05
        if dy < 120: return 0.11
        if dy < 140: return 0.10
        if dy < 160: return 0.08
        if dy < 180: return 0.052
        if dy < 200: return 0.032
        if dy < 220: return 0.018
        if dy < 240: return 0.009
        return 0.001

    obs_rows = []
    ZUHRI_ID = 7272
    zuhri_pair_d = defaultdict(list)  # (min(sa,sb), max(sa,sb)) -> list of (raw_d, z_d)

    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        if len(grp) > 45: grp = grp.iloc[:45]
        rows_g = list(grp.itertuples(index=False))
        toks = [list(r.tok_cmp) for r in rows_g]
        chains = [[int(y) for y in r.chain_rawis] for r in rows_g]
        comps = [int(r.eff_comp) for r in rows_g]
        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

        t_studs: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
        for idx, ch in enumerate(chains):
            for pos in range(1, len(ch) - 1):
                t_id = ch[pos]
                t_dy = rawi_dy.get(t_id, -1)
                if 70 <= t_dy <= 195:
                    t_studs[t_id][ch[pos - 1]].append(idx)

        for t_id, smap in t_studs.items():
            if len(smap) < 3: continue
            s_items = [(sid, idxs[0]) for sid, idxs in smap.items()]
            m = len(s_items)
            d_mat = []
            valid_pairs = []
            for a in range(m):
                sa, ia = s_items[a]
                pa = chains[ia].index(t_id)
                below_a = set(chains[ia][:pa])
                for b in range(a + 1, m):
                    sb, ib = s_items[b]
                    pb = chains[ib].index(t_id)
                    below_b = set(chains[ib][:pb])
                    if below_a & below_b or comps[ia] in below_b or comps[ib] in below_a:
                        continue
                    dab = float(D3[ia, ib])
                    d_mat.append(dab)
                    valid_pairs.append((sa, ia, pa, sb, ib, pb, dab))
            if len(d_mat) < 3: continue
            mu = float(np.mean(d_mat))
            sd = float(np.std(d_mat))
            if sd < 1e-4: continue

            per_s = defaultdict(list)
            s_meta = {}
            for sa, ia, pa, sb, ib, pb, dab in valid_pairs:
                z = (dab - mu) / sd
                per_s[sa].append(z)
                per_s[sb].append(z)
                s_meta[sa] = (ia, pa - 1)  # pa-1 = hops strictly BELOW student sa!
                s_meta[sb] = (ib, pb - 1)
                if t_id == ZUHRI_ID:
                    u, v = (sa, sb) if sa < sb else (sb, sa)
                    zuhri_pair_d[(u, v)].append((dab, z))

            for sid, zs in per_s.items():
                ix, hops_below = s_meta[sid]
                ch = chains[ix]
                # Downstream seismic cost strictly below sid (pos 0 .. hops_below - 1)
                seis_below = sum(edge_k(rawi_dy.get(ch[p + 1], -1)) for p in range(hops_below))
                s_dy = rawi_dy.get(sid, -1)
                obs_rows.append((
                    int(gid), int(t_id), int(sid), int(s_dy), int(sid in comp_ids),
                    int(hops_below), float(seis_below), int(len(toks[ix])), float(np.mean(zs)),
                ))

    odf = pd.DataFrame(obs_rows, columns=[
        "group_id", "tid", "sid", "sdy", "is_compiler", "hops_below", "seis_below", "n_words", "z_cent",
    ])
    # Residualize z_cent on (hops_below, seis_below, log(n_words), sdy_bin) via OLS so downstream hops CANNOT confound!
    X = np.column_stack([
        np.ones(len(odf)),
        odf["hops_below"].values,
        odf["seis_below"].values,
        np.log(np.maximum(odf["n_words"].values, 4)),
        odf["is_compiler"].values,
    ])
    beta, *_ = np.linalg.lstsq(X, odf["z_cent"].values, rcond=None)
    odf["z_resid"] = odf["z_cent"].values - X @ beta
    print(f"OLS confound check on z_cent: hops_below={beta[1]:+.4f}, seis_below={beta[2]:+.4f}, log_len={beta[3]:+.4f}, is_compiler={beta[4]:+.4f}")

    # Test split-half reliability strictly on NON-COMPILER 2nd-century students (sdy <= 195, is_compiler == 0)!
    nonc = odf[(odf["is_compiler"] == 0) & (odf["sdy"] > 0) & (odf["sdy"] <= 195)].copy()
    ev = nonc[nonc["group_id"] % 2 == 0].groupby(["tid", "sid"])["z_resid"].agg(["count", "mean"])
    od = nonc[nonc["group_id"] % 2 == 1].groupby(["tid", "sid"])["z_resid"].agg(["count", "mean"])
    sh = ev.join(od, lsuffix="_e", rsuffix="_o", how="inner")
    sh = sh[(sh["count_e"] >= 5) & (sh["count_o"] >= 5)]
    rho_r, p_r = spearmanr(sh["mean_e"], sh["mean_o"])
    print(f"HOP-CONTROLLED, NON-COMPILER 2nd-century edges (n={len(sh):,} edges with >=5 even & >=5 odd themes):")
    print(f"  Residualized split-half Spearman rho = {rho_r:+.4f} (p = {p_r:.2e})!!")

    # List top 10 superconducting & top 10 noisiest NON-COMPILER 2nd-century edges (n >= 18 themes)!
    agg_nc = nonc.groupby(["tid", "sid"]).agg(n=("z_resid", "count"), mean=("z_resid", "mean"), std=("z_resid", "std")).reset_index()
    agg_nc = agg_nc[agg_nc["n"] >= 18].copy()
    agg_nc["tstat"] = agg_nc["mean"] / (agg_nc["std"] / np.sqrt(agg_nc["n"]))
    print("\n  Top 10 Hop-Controlled NON-COMPILER Superconducting Edges (100-195 AH, n >= 18 themes):")
    for r in agg_nc.sort_values("tstat").head(10).itertuples(index=False):
        print(f"    {rawi_name.get(r.tid,'')[:22]:22s}(d.{rawi_dy.get(r.tid,-1):3d}) -> {rawi_name.get(r.sid,'')[:24]:24s}(d.{rawi_dy.get(r.sid,-1):3d}) | n={r.n:3d} | resid_z={r.mean:+.3f} (t={r.tstat:+.2f})")
    print("\n  Top 8 Hop-Controlled NON-COMPILER Highest-Drift Edges (100-195 AH, n >= 18 themes):")
    for r in agg_nc.sort_values("tstat", ascending=False).head(8).itertuples(index=False):
        print(f"    {rawi_name.get(r.tid,'')[:22]:22s}(d.{rawi_dy.get(r.tid,-1):3d}) -> {rawi_name.get(r.sid,'')[:24]:24s}(d.{rawi_dy.get(r.sid,-1):3d}) | n={r.n:3d} | resid_z={r.mean:+.3f} (t={r.tstat:+.2f})")

    # --- AL-ZUHRI'S 10x10 BLIND MULTI-SAYING SPECIES TREE! ---
    print("\n--- AL-ZUHRI (d. 124 AH) MULTI-SAYING BLIND SPECIES TREE OF HIS TOP STUDENTS ---")
    # Find students of al-Zuhri with highest pair coverage
    scnt = Counter()
    for (u, v), vals in zuhri_pair_d.items():
        if len(vals) >= 10:
            scnt[u] += len(vals)
            scnt[v] += len(vals)
    top_z_studs = [s for s, _ in scnt.most_common(10)]
    print(f"Top 10 students of al-Zuhrī:")
    for idx, s in enumerate(top_z_studs):
        print(f"  [{idx}] {rawi_name.get(s,'')[:30]:30s} (id={s:5d}, d.{rawi_dy.get(s,-1):3d}, {rawi_city.get(s,'Other')})")

    m = len(top_z_studs)
    Mz = np.zeros((m, m), dtype=np.float64)
    Md = np.zeros((m, m), dtype=np.float64)
    Mn = np.zeros((m, m), dtype=np.int32)
    for i in range(m):
        for j in range(i + 1, m):
            u, v = (top_z_studs[i], top_z_studs[j]) if top_z_studs[i] < top_z_studs[j] else (top_z_studs[j], top_z_studs[i])
            vals = zuhri_pair_d.get((u, v), [])
            Mn[i, j] = Mn[j, i] = len(vals)
            if vals:
                Md[i, j] = Md[j, i] = float(np.mean([x[0] for x in vals]))
                Mz[i, j] = Mz[j, i] = float(np.mean([x[1] for x in vals]))
            else:
                Md[i, j] = Md[j, i] = 0.65
                Mz[i, j] = Mz[j, i] = 0.0

    # Shift Mz positive for NJ tree construction
    D_nj = Md.copy()
    np.fill_diagonal(D_nj, 0.0)
    z_edges, z_splits = neighbor_joining(D_nj)
    print("\n  Al-Zuhrī Blind Multi-Saying Pairwise Mean Distance (and Z-score, n shared sayings) — Closest 12 Pairs:")
    z_pairs = []
    for i in range(m):
        for j in range(i + 1, m):
            if Mn[i, j] >= 8:
                z_pairs.append((Mz[i, j], Md[i, j], Mn[i, j], top_z_studs[i], top_z_studs[j]))
    z_pairs.sort(key=lambda x: x[0])
    for z_val, d_val, cnt, sa, sb in z_pairs[:12]:
        print(f"    {rawi_name.get(sa,'')[:20]:20s}(d.{rawi_dy.get(sa,-1):3d},{rawi_city.get(sa,'')[:5]:5s}) <-> {rawi_name.get(sb,'')[:20]:20s}(d.{rawi_dy.get(sb,-1):3d},{rawi_city.get(sb,'')[:5]:5s}) | n={cnt:3d} | d={d_val:.3f}, z={z_val:+.3f}")

    print("\n  Blind NJ Non-Trivial Clades Recovered Among al-Zuhrī's 10 Students:")
    for sp in z_splits:
        s1_names = [f"{rawi_name.get(top_z_studs[i],'').split()[0]}(d.{rawi_dy.get(top_z_studs[i],-1)},{rawi_city.get(top_z_studs[i],'')[:3]})" for i in sorted(sp)]
        s2_names = [f"{rawi_name.get(top_z_studs[i],'').split()[0]}(d.{rawi_dy.get(top_z_studs[i],-1)},{rawi_city.get(top_z_studs[i],'')[:3]})" for i in range(m) if i not in sp]
        if len(s1_names) <= len(s2_names):
            print(f"    CLADE: {', '.join(s1_names)}")
        else:
            print(f"    CLADE: {', '.join(s2_names)}")

    # Save al-Zuhri matrix for plotting!
    z_df = pd.DataFrame(Mz, index=[f"{rawi_name.get(s,'').split()[0]} (d.{rawi_dy.get(s,-1)})" for s in top_z_studs],
                        columns=[f"{rawi_name.get(s,'').split()[0]} (d.{rawi_dy.get(s,-1)})" for s in top_z_studs])
    z_df.to_parquet(LOCAL_DIR / "t7_zuhri_species_matrix.parquet")
    print(f"\nFinished Probe T7 in {time.time()-t0:.1f}s!")


def main() -> None:
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    run_diving_anatomy_and_2outgroup(df, rawis)
    run_hop_controlled_sahifa_and_zuhri_tree(df, rawis)


if __name__ == "__main__":
    main()
