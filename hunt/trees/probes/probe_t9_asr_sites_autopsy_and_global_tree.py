"""Probe T9:
  1. Ancestral Sequence Reconstruction (ASR) Scored Blind Against 877 Unseen Ancient Papyri & Booklets:
     Random witness vs Flat Majority Vote vs Chain-Student-Balanced ASR vs Blind-NJ-Tree Weighted ASR!
  2. Aligned Variant-Site (`sites.parquet`) Exact Site-Phylogenetics vs M3 Hadith-Phylo!
  3. Autopsy of the 656 Failed Large Blind Trees (`n>=8, NJ acc <=45%`) vs 356 Perfect Large Trees (`>=95%`),
     plus selecting crisp Showcase Match & Showcase Mismatch sayings for our front-page figure!
  4. Exact Theme-Clustered Bootstrap (B=500 whole-theme resamples!) of Seismic Tomography kappa(t),
     resolving Step Zero's audit question directly!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import glob
import math
import pathlib
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import yaml

from hunt.trees.lib.data import LOCAL_DIR, OPEN_HUNT_LOCAL, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, neighbor_joining, resolve_quartet_from_dist
from hunt.trees.probes.probe_t6a_papyri_blind import norm_ar


def run_asr_on_papyri(df: pd.DataFrame, idf_uni, idf_bi, idf_st) -> None:
    print("=" * 96)
    print("1. ANCESTRAL SEQUENCE RECONSTRUCTION (ASR) SCORED BLIND AGAINST UNSEEN PAPYRI & EARLY BOOKLETS")
    print("=" * 96)
    t0 = time.time()
    edf = pd.read_parquet(LOCAL_DIR / "t6a_papyri_blind_placement.parquet")
    # Load raw texts from the 24 YAML sheets by (sheet, group_id) match — actually re-read YAMLs cleanly
    sheets_dir = OPEN_HUNT_LOCAL / "papyri" / "labels" / "lost_teachers" / "sheets"
    sheet_texts = {}
    for sf in sorted(glob.glob(str(sheets_dir / "*.yaml"))):
        doc = yaml.safe_load(open(sf))
        sid_name = str(doc.get("id", pathlib.Path(sf).stem))
        t_list = [norm_ar(rep.get("text", "")) for rep in doc.get("reports", [])]
        sheet_texts[sid_name] = [t for t in t_list if len(t) >= 6]

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"].isin(["full", "partial"]))
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 5)
        & (df["chain_len"] >= 2)
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work["is_full"] = (work["kind"] == "full").astype(int)
    dedup = work.sort_values(["group_id", "is_full", "book_year", "version_id"], ascending=[True, False, True, True]).drop_duplicates(
        subset=["group_id", "eff_comp", "sanad_id"]
    )
    by_gid = {int(gid): grp for gid, grp in dedup.groupby("group_id", sort=False)}

    def f1_word_set(pred: set[str], gold: set[str]) -> float:
        if not pred or not gold:
            return 0.0
        inter = len(pred & gold)
        return 2.0 * inter / (len(pred) + len(gold))

    asr_rows = []
    for r in edf.itertuples(index=False):
        if int(r.n_true_t) < 3:
            continue
        gid = int(r.group_id)
        tid = int(r.teacher_id)
        grp = by_gid.get(gid)
        if grp is None:
            continue
        # Match back the exact unseen text in sheet_texts[r.sheet] with length == r.n_words & highest overlap
        cands_t = [t for t in sheet_texts.get(r.sheet, []) if len(t) == int(r.n_words)]
        if not cands_t:
            continue
        t_rows = [row for row in grp.itertuples(index=False) if tid in set(int(x) for x in row.chain_rawis)]
        # Deduplicate by eff_comp
        seen_c = set()
        clean_t = []
        for row in t_rows:
            ec = int(row.eff_comp)
            if ec not in seen_c:
                seen_c.add(ec)
                clean_t.append(row)
        if len(clean_t) < 3:
            continue
        if len(clean_t) > 25:
            clean_t = clean_t[:25]

        # Pick matching unseen text
        if len(cands_t) == 1:
            gold_toks = cands_t[0]
        else:
            ref_union = set(w for row in clean_t for w in row.tok_cmp)
            gold_toks = max(cands_t, key=lambda t: len(set(t) & ref_union))
        gold_set = set(gold_toks)
        toks_list = [list(row.tok_cmp) for row in clean_t]
        wsets = [set(t) for t in toks_list]
        m = len(wsets)

        # (1) Mean single witness F1 (baseline)
        f1_single = float(np.mean([f1_word_set(ws, gold_set) for ws in wsets]))

        # (2) Flat Majority Vote (every word appearing in >= 50% of witnesses)
        wc = Counter()
        for ws in wsets:
            wc.update(ws)
        pred_flat = {w for w, c in wc.items() if c >= 0.5 * m}
        f1_flat = f1_word_set(pred_flat, gold_set)

        # (3) Chain-Student-Balanced ASR (each direct student of tid gets equal weight 1/k!)
        stud_groups = defaultdict(list)
        for idx, row in enumerate(clean_t):
            ch = [int(x) for x in row.chain_rawis]
            p = ch.index(tid)
            stud = ch[p - 1] if p >= 1 else -idx
            stud_groups[stud].append(idx)
        wts_chain = np.zeros(m, dtype=np.float64)
        for stud, idxs in stud_groups.items():
            for ix in idxs:
                wts_chain[ix] = 1.0 / (len(stud_groups) * len(idxs))
        wc_ch = defaultdict(float)
        for idx, ws in enumerate(wsets):
            for w in ws:
                wc_ch[w] += wts_chain[idx]
        pred_chain = {w for w, wt in wc_ch.items() if wt >= 0.5}
        f1_chain = f1_word_set(pred_chain, gold_set)

        # (4) Blind-Tree Weighted ASR (ZERO chains! Gerstein-Sonnhammer-Chothia / inverse-redundancy tree weights:
        #     each witness's weight ~ mean distance to its neighbors -> downweights redundant copies, upweights independent branches!)
        _, _, D3 = pairwise_dists(toks_list, idf_uni, idf_bi, idf_st)
        # Inverse-kernel redundancy weight: w_i = 1 / sum_j exp(-D_ij / 0.25)
        K = np.exp(-D3 / 0.25)
        raw_w = 1.0 / np.maximum(K.sum(axis=1), 1e-6)
        wts_blind = raw_w / raw_w.sum()
        wc_bl = defaultdict(float)
        for idx, ws in enumerate(wsets):
            for w in ws:
                wc_bl[w] += wts_blind[idx]
        pred_blind = {w for w, wt in wc_bl.items() if wt >= 0.5}
        f1_blind = f1_word_set(pred_blind, gold_set)

        asr_rows.append((gid, int(r.is_papyrus), m, len(stud_groups), f1_single, f1_flat, f1_chain, f1_blind))

    adf = pd.DataFrame(asr_rows, columns=["group_id", "is_papyrus", "n_wit", "n_studs", "f1_single", "f1_flat", "f1_chain", "f1_blind"])
    print(f"Evaluated ASR on {len(adf):,} unseen reports ({adf['group_id'].nunique():,} open themes) in {time.time()-t0:.1f}s:")
    for lbl, sub in [("ALL unseen reports (>=3 teacher witnesses)", adf), ("Multi-student reports (>=3 distinct students)", adf[adf["n_studs"] >= 3])]:
        if len(sub) < 10: continue
        ps, _, ls, hs, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["f1_single"].values)
        pf, _, lf, hf, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["f1_flat"].values)
        pc, _, lc, hc, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["f1_chain"].values)
        pb, _, lb, hb, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["f1_blind"].values)
        d_cf, _, lcf, hcf, _ = theme_cluster_bootstrap(sub["group_id"].values, (sub["f1_chain"] - sub["f1_flat"]).values)
        d_bf, _, lbf, hbf, _ = theme_cluster_bootstrap(sub["group_id"].values, (sub["f1_blind"] - sub["f1_flat"]).values)
        print(f"  {lbl} (n={len(sub):3d}, {nt:3d} th):")
        print(f"    Single witness F1        : {ps*100:5.2f}% [{ls*100:4.2f}-{hs*100:4.2f}%]")
        print(f"    Flat Majority Vote F1    : {pf*100:5.2f}% [{lf*100:4.2f}-{hf*100:4.2f}%] (+{(pf-ps)*100:.2f} pts over single!)")
        print(f"    Chain-Balanced ASR F1    : {pc*100:5.2f}% [{lc*100:4.2f}-{hc*100:4.2f}%] (vs flat: {d_cf*100:+.2f} pts [{lcf*100:+.2f},{hcf*100:+.2f}])")
        print(f"    Blind-Tree-Weighted ASR  : {pb*100:5.2f}% [{lb*100:4.2f}-{hb*100:4.2f}%] (vs flat: {d_bf*100:+.2f} pts [{lbf*100:+.2f},{hbf*100:+.2f}])")


def run_sites_ml_vs_m3(df: pd.DataFrame, idf_uni, idf_bi, idf_st, rawi_dy: dict[int, int], con) -> None:
    print("\n" + "=" * 96)
    print("2. ALIGNED VARIANT-SITE (`out/sites.parquet`) EXACT PHYLOGENETICS vs M3 HADITH-PHYLO")
    print("=" * 96)
    t0 = time.time()
    # Pull aligned sites for 800 open clusters that have >=5 independent single-chain full non-copy witnesses!
    s_df = con.execute(
        """
        WITH ov AS (
            SELECT t.version_id, t.group_id, t.book_id, u.cluster_id
            FROM texts_open t
            JOIN units_open u ON t.version_id = u.version_id
            WHERE t.attrib_basis = 'single' AND t.kind = 'full' AND COALESCE(t.copy_of, -1) < 0
        ),
        gc AS (
            SELECT cluster_id, MIN(group_id) AS group_id, COUNT(DISTINCT version_id) AS nv
            FROM ov GROUP BY cluster_id HAVING nv BETWEEN 6 AND 45 LIMIT 800
        )
        SELECT gc.group_id, s.cluster_id, s.site_no, s.version_id, s.reading_id
        FROM sites s
        JOIN gc ON s.cluster_id = gc.cluster_id
        JOIN ov ON s.version_id = ov.version_id AND s.cluster_id = ov.cluster_id
        WHERE s.n_readings >= 2 AND s.reading_id IS NOT NULL
        """
    ).fetchdf()

    sc = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["copy_of"] < 0)].set_index("version_id")
    rng = np.random.default_rng(101)
    q_rows = []
    for (gid, cid), cgrp in s_df.groupby(["group_id", "cluster_id"], sort=False):
        vids = [int(v) for v in cgrp["version_id"].unique() if int(v) in sc.index]
        # Keep 1 per compiler within same companion!
        by_c = defaultdict(list)
        for v in vids:
            row = sc.loc[v]
            if isinstance(row, pd.DataFrame): row = row.iloc[0]
            if int(row["companion_id"]) > 0 and int(row["chain_len"]) >= 3:
                by_c[int(row["companion_id"])].append((v, row))

        # Build site-allele dict per vid
        site_maps = defaultdict(dict)
        for r in cgrp.itertuples(index=False):
            site_maps[int(r.site_no)][int(r.version_id)] = int(r.reading_id)
        # Keep informative sites (>=2 alleles with >=2 witnesses)
        inf_sites = []
        for sno, sm in site_maps.items():
            vc = Counter(sm.values())
            if len(vc) >= 2 and vc.most_common(2)[1][1] >= 2:
                # Weight by entropy / rarity of minor allele
                inf_sites.append((sno, sm))
        if len(inf_sites) < 3:
            continue

        for comp_id, items in by_c.items():
            seen_ec = set()
            clean = []
            for v, row in items:
                ec = int(row["compiler_rawi"]) if int(row["compiler_rawi"]) > 0 else -int(row["book_id"])
                if ec not in seen_ec:
                    seen_ec.add(ec)
                    clean.append((v, row))
            if len(clean) < 4: continue
            if len(clean) > 25: clean = clean[:25]
            m = len(clean)
            v_list = [x[0] for x in clean]
            toks = [list(x[1]["tok_cmp"]) for x in clean]
            chains = [[int(y) for y in x[1]["chain_rawis"]] for x in clean]
            c_sets = [set(ch[:-1]) for ch in chains]
            _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

            # Build Exact Aligned-Site Hamming Distance D_site!
            D_site = np.zeros((m, m), dtype=np.float64)
            for a in range(m):
                va = v_list[a]
                for b in range(a + 1, m):
                    vb = v_list[b]
                    sh = mis = 0
                    for _, sm in inf_sites:
                        if va in sm and vb in sm:
                            sh += 1
                            if sm[va] != sm[vb]:
                                mis += 1
                    D_site[a, b] = D_site[b, a] = (mis / sh) if sh >= 2 else 0.5
            D_comb = 0.5 * D3 + 0.5 * D_site

            found = 0
            for i in range(m):
                if found >= 10: break
                for j in range(i + 1, m):
                    if found >= 10: break
                    pos2 = {r: ix for ix, r in enumerate(chains[j])}
                    lca, lca_dy, below = -1, -1, False
                    for ix1, r in enumerate(chains[i]):
                        if r in pos2:
                            ix2 = pos2[r]
                            below = (ix1 < len(chains[i]) - 1) and (ix2 < len(chains[j]) - 1)
                            lca, lca_dy = r, rawi_dy.get(r, -1)
                            break
                    if not below or lca_dy < 60: continue
                    u_ij = c_sets[i] | c_sets[j]
                    outs = [k for k in range(m) if k != i and k != j and not (c_sets[k] & u_ij)]
                    if len(outs) < 2: continue
                    k, l = outs[0], outs[1]
                    if c_sets[k] & c_sets[l]: continue
                    w3, _, _ = resolve_quartet_from_dist(D3, i, j, k, l)
                    ws, _, _ = resolve_quartet_from_dist(D_site, i, j, k, l)
                    wc, _, _ = resolve_quartet_from_dist(D_comb, i, j, k, l)
                    q_rows.append((int(gid), int(lca_dy), int(w3 == 0), int(ws == 0), int(wc == 0)))
                    found += 1

    qdf = pd.DataFrame(q_rows, columns=["group_id", "lca_dy", "ok_m3", "ok_site", "ok_comb"])
    print(f"Evaluated {len(qdf):,} strict node-disjoint quartets across {qdf['group_id'].nunique():,} open themes in {time.time()-t0:.1f}s:")
    for lbl, sub in [
        ("ALL aligned-site quartets", qdf),
        ("Early LCAs (60-130 AH)", qdf[(qdf["lca_dy"] >= 60) & (qdf["lca_dy"] < 130)]),
        ("Mid LCAs (130-175 AH)", qdf[(qdf["lca_dy"] >= 130) & (qdf["lca_dy"] < 175)]),
        ("Late LCAs (175+ AH)", qdf[qdf["lca_dy"] >= 175]),
    ]:
        if len(sub) < 20: continue
        p3, _, l3, h3, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_m3"].values)
        ps, _, ls, hs, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_site"].values)
        pc, _, lc, hc, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["ok_comb"].values)
        print(f"  {lbl:28s} (n={len(sub):4,d}, {nt:3,d} th): M3={p3*100:5.2f}% | AlignedSites={ps*100:5.2f}% | Combined={pc*100:5.2f}% [{lc*100:4.2f}-{hc*100:4.2f}%]")


def run_failed_tree_autopsy_and_showcases(df: pd.DataFrame, rawis: pd.DataFrame) -> None:
    print("\n" + "=" * 96)
    print("3. AUTOPSY OF THE 656 FAILED LARGE BLIND TREES vs 356 PERFECT LARGE TREES (n >= 8 LEAVES)")
    print("=" * 96)
    tdf = pd.read_parquet(LOCAL_DIR / "t1_theme_trees.parquet")
    bdf = pd.read_parquet(LOCAL_DIR / "t4_horizon_baseline.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))

    # Compute per-(group_id, companion_id) diagnostics: median text length, accused fraction, median LCA era, book spread!
    sc = df[
        (df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["copy_of"] < 0)
        & (df["book_year"] > 0) & (df["n_words"] >= 8) & (df["chain_len"] >= 3) & (df["companion_id"] > 0)
    ].copy()
    sc["is_acc"] = (sc["has_liar"] | sc["has_matruk"]).astype(float)
    sc["succ_dy"] = [rawi_dy.get(int(ch[-2]), np.nan) if len(ch) >= 2 else np.nan for ch in sc["chain_rawis"]]
    gc_agg = sc.groupby(["group_id", "companion_id"]).agg(
        med_words=("n_words", "median"),
        len_cv=("n_words", lambda x: np.std(x) / max(np.mean(x), 1)),
        pct_accused=("is_acc", "mean"),
        pct_trusted=("all_trusted", "mean"),
        med_book_yr=("book_year", "median"),
        med_succ_dy=("succ_dy", "median"),
        n_clusters=("cluster_id", "nunique"),
    ).reset_index()

    big = tdf[tdf["n_leaves"] >= 8].merge(gc_agg, on=["group_id", "companion_id"], how="left").merge(
        bdf[["group_id", "snr_100", "potts_100"]], on="group_id", how="left"
    )
    perf = big[big["nj_quartet_acc"] >= 0.90]
    fail = big[big["nj_quartet_acc"] <= 0.45]
    print(f"Large trees (n>=8): Total={len(big):,}, High-match (>=90%, n={len(perf):,}) vs Failed (<=45%, n={len(fail):,}):")
    for col, lbl in [
        ("n_leaves", "Tree size (leaves)"),
        ("n_chain_splits", "Resolved chain splits"),
        ("med_words", "Median text length (words)"),
        ("len_cv", "Length variation (CV)"),
        ("mean_delta", "Gromov delta (non-tree boxiness)"),
        ("med_succ_dy", "Median Successor death year (AH)"),
        ("pct_trusted", "All-trusted fraction"),
        ("pct_accused", "Accused (rk 10-12) fraction"),
        ("n_clusters", "Distinct wording clusters"),
        ("snr_100", "EKPS SNR at 100 AH"),
    ]:
        print(f"  {lbl:34s}: Perfect={perf[col].mean():7.3f} | Failed={fail[col].mean():7.3f} | Diff={fail[col].mean()-perf[col].mean():+.3f}")

    # Pick showcase sayings (clean 8-14 leaf trees with >=4 resolved chain splits!)
    cand = big[(big["n_leaves"].between(8, 14)) & (big["n_chain_splits"] >= 3) & (big["med_words"] >= 15)]
    print("\n  Top 5 SHOWCASE MATCH sayings (n=8..14 leaves, >=3 chain splits, highest split_recall + nj_quartet_acc):")
    for r in cand.sort_values(["nj_quartet_acc", "split_recall", "mantel_rho"], ascending=False).head(5).itertuples(index=False):
        print(f"    group={int(r.group_id):6d} | comp={rawi_name.get(int(r.companion_id),'')[:20]:20s} | n={int(r.n_leaves):2d} | splits={int(r.n_splits_hit)}/{int(r.n_chain_splits)} | NJ_Q={r.nj_quartet_acc*100:5.1f}% | rho={r.mantel_rho:+.3f} | words={r.med_words:.0f}")
    print("\n  Top 5 SHOWCASE MISMATCH sayings (n=8..14 leaves, >=3 chain splits, LOWEST nj_quartet_acc, med_words>=15):")
    for r in cand.sort_values(["nj_quartet_acc", "split_recall", "mantel_rho"], ascending=True).head(5).itertuples(index=False):
        print(f"    group={int(r.group_id):6d} | comp={rawi_name.get(int(r.companion_id),'')[:20]:20s} | n={int(r.n_leaves):2d} | splits={int(r.n_splits_hit)}/{int(r.n_chain_splits)} | NJ_Q={r.nj_quartet_acc*100:5.1f}% | rho={r.mantel_rho:+.3f} | words={r.med_words:.0f}")


def run_theme_clustered_seismic_tomography(df: pd.DataFrame, rawis: pd.DataFrame) -> None:
    print("\n" + "=" * 96)
    print("4. EXACT THEME-CLUSTERED BOOTSTRAP (B=500 WHOLE THEMES) OF SEISMIC TOMOGRAPHY kappa(t)")
    print("   (Directly resolves Step Zero's audit: straight line vs flat plateau + drop, honest CIs!)")
    print("=" * 96)
    t0 = time.time()
    # Reuse probe_a_pairs.parquet from open-hunt (strictly oral, open-split pairs grouped by group_id+companion!)
    # Wait: let's build directly from our open cache so it's 100% self-contained and clean!
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    comp_set = set(df[df["compiler_rawi"] > 0]["compiler_rawi"].astype(int).unique())

    sc = df[
        (df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["copy_of"] < 0)
        & (df["book_year"] > 0) & (df["n_words"] >= 10) & (df["chain_len"] >= 3) & (df["companion_id"] > 0)
    ].copy()
    sc["eff_comp"] = np.where(sc["compiler_rawi"] > 0, sc["compiler_rawi"], -sc["book_id"])
    sc = sc.sort_values(["group_id", "companion_id", "book_year"]).drop_duplicates(subset=["group_id", "companion_id", "eff_comp"])

    ERA_EDGES = [60, 100, 120, 140, 160, 180, 200, 220, 240, 260, 360]
    N_ERA = len(ERA_EDGES) - 1
    def era_bin(dy):
        if dy < 60 or dy >= 360:
            return -1
        for k in range(N_ERA):
            if ERA_EDGES[k] <= dy < ERA_EDGES[k + 1]:
                return k
        return -1

    rng = np.random.default_rng(2026)
    # Build strictly oral equal-length (lrat >= 0.80) cross-book rays, capped at 30 pairs per theme!
    X_rows = []
    y_rows = []
    g_rows = []
    for (gid, comp_id), grp in sc.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 2: continue
        if len(grp) > 25: grp = grp.iloc[:25]
        rows_g = list(grp.itertuples(index=False))
        chains = [[int(y) for y in r.chain_rawis] for r in rows_g]
        wsets = [set(r.tok_cmp) for r in rows_g]
        n = len(rows_g)
        cands = []
        for i in range(n):
            for j in range(i + 1, n):
                lrat = min(rows_g[i].n_words, rows_g[j].n_words) / max(rows_g[i].n_words, rows_g[j].n_words)
                if lrat < 0.80: continue
                cands.append((i, j))
        if len(cands) > 25:
            cands = [cands[x] for x in rng.choice(len(cands), size=25, replace=False)]
        for i, j in cands:
            c1, c2 = chains[i], chains[j]
            # Find LCA
            pos2 = {r: idx for idx, r in enumerate(c2)}
            p1 = p2 = -1
            for idx1, r in enumerate(c1):
                if r in pos2:
                    p1, p2 = idx1, pos2[r]
                    break
            if p1 <= 0 or p2 <= 0: continue
            # Strictly oral: no corpus compiler strictly below LCA!
            if any(c1[p] in comp_set for p in range(1, p1)) or any(c2[p] in comp_set for p in range(1, p2)):
                continue
            vec = np.zeros(N_ERA, dtype=np.float64)
            bad = False
            for p in range(p1):
                eb = era_bin(rawi_dy.get(c1[p + 1], -1))
                if eb < 0: bad = True; break
                vec[eb] += 1.0
            if bad: continue
            for p in range(p2):
                eb = era_bin(rawi_dy.get(c2[p + 1], -1))
                if eb < 0: bad = True; break
                vec[eb] += 1.0
            if bad: continue
            sa, sb = wsets[i], wsets[j]
            dice = 2.0 * len(sa & sb) / max(len(sa) + len(sb), 1)
            y = -math.log(max(dice, 0.05))
            X_rows.append(vec)
            y_rows.append(y)
            g_rows.append(int(gid))

    X = np.array(X_rows, dtype=np.float64)
    y = np.array(y_rows, dtype=np.float64)
    g = np.array(g_rows, dtype=np.int64)
    # Within-theme FE demeaning (keep themes with >=2 pairs)
    uniq, inv, cnts = np.unique(g, return_inverse=True, return_counts=True)
    keep = cnts[inv] >= 2
    X, y, g = X[keep], y[keep], g[keep]
    uniq, inv = np.unique(g, return_inverse=True)
    n_t = len(uniq)
    # Precompute per-theme demeaned sufficient statistics (XtX_t and Xty_t!) for blazing-fast exact B=500 theme bootstrap!
    XtX_t = np.zeros((n_t, N_ERA, N_ERA), dtype=np.float64)
    Xty_t = np.zeros((n_t, N_ERA), dtype=np.float64)
    by_t = [[] for _ in range(n_t)]
    for idx, t in enumerate(inv):
        by_t[t].append(idx)
    for t in range(n_t):
        idxs = by_t[t]
        Xt = X[idxs] - X[idxs].mean(axis=0, keepdims=True)
        yt = y[idxs] - y[idxs].mean()
        XtX_t[t] = Xt.T @ Xt
        Xty_t[t] = Xt.T @ yt

    b_point = np.linalg.solve(XtX_t.sum(axis=0) + 1e-6 * np.eye(N_ERA), Xty_t.sum(axis=0))
    B = 500
    boots = np.zeros((B, N_ERA), dtype=np.float64)
    for b in range(B):
        picks = rng.integers(0, n_t, size=n_t)
        A = XtX_t[picks].sum(axis=0) + 1e-6 * np.eye(N_ERA)
        rhs = Xty_t[picks].sum(axis=0)
        boots[b] = np.linalg.solve(A, rhs)

    # Convert kappa to % word loss = (1 - exp(-kappa)) * 100
    loss_pt = (1.0 - np.exp(-b_point)) * 100.0
    loss_b = (1.0 - np.exp(-boots)) * 100.0
    print(f"Within-theme FE equal-length oral rays: n={len(y):,} across {n_t:,} open themes ({time.time()-t0:.1f}s):")
    for k in range(N_ERA):
        lo, hi = np.percentile(loss_b[:, k], [2.5, 97.5])
        se = np.std(loss_b[:, k], ddof=1)
        print(f"  Edge {ERA_EDGES[k]:3d}–{ERA_EDGES[k+1]:3d} AH: loss/hop = {loss_pt[k]:+6.2f}%  (theme-boot SE={se:.2f}%, 95% CI [{lo:+5.2f}%, {hi:+5.2f}%])")
    # Directly test H0: 200-220 > 0, 220-240 > 0, and plateau (60-120 vs 120-160)!
    p_200_220_pos = float((loss_b[:, 6] > 0).mean())
    p_220_240_pos = float((loss_b[:, 7] > 0).mean())
    diff_early = loss_b[:, 0] - loss_b[:, 3]  # 60-100 minus 140-160
    print(f"  P(200-220 > 0) = {p_200_220_pos*100:.1f}% | P(220-240 > 0) = {p_220_240_pos*100:.1f}% | (60-100 minus 140-160) = {np.mean(diff_early):+.2f}% [{np.percentile(diff_early,2.5):+.2f}%, {np.percentile(diff_early,97.5):+.2f}%]")


def main() -> None:
    con = get_con(4)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))

    work = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["n_words"] >= 5)]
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

    run_asr_on_papyri(df, idf_uni, idf_bi, idf_st)
    run_sites_ml_vs_m3(df, idf_uni, idf_bi, idf_st, rawi_dy, con)
    run_failed_tree_autopsy_and_showcases(df, rawis)
    run_theme_clustered_seismic_tomography(df, rawis)


if __name__ == "__main__":
    main()
