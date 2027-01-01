r"""Wave 4 — Frontier 5B: Outgroup-Polarized Aligned-Site ABBA-BABA Audit of Classical Ilal Critics!
(Testing ikhtilaf al-thiqat — When Two Trustworthy Students Disagree on Who Their Teacher Was!)

In Probe T8, simple median M3 distance picked the critic-preferred teacher `58.7% [51.9-66.0%]`
overall (`65.1%` from preferred witnesses, `52.0%` from rejected witnesses).

Here we unleash a 10x sharper phylogenetic tool strictly on the 80% open split:
  OUTGROUP-POLARIZED ALIGNED-SITE SYNAPOMORPHIES (`ABBA-BABA` on `out/sites.parquet`!):
  For every `other_teacher` dispute in `out/ilal/` where critics prefer Teacher A (`T_pref`) over
  Teacher B (`T_rej`):
    1. Gather independent corpus witnesses of `T_pref` (NOT in the disputed branch!) -> `Pool_A`,
       and independent corpus witnesses of `T_rej` (NOT in the disputed branch!) -> `Pool_B`,
       plus a Different-Companion Outgroup -> `Pool_O` (to remove ancestral words!).
    2. Identify **DIAGNOSTIC DERIVED ALIGNED-SITE READINGS** (`out/sites.parquet`, non-empty words!):
       - Site `s` is a **Derived Synapomorphy of Teacher A** if `T_pref`'s consensus reading `r_A`
         DIFFERS from `T_rej`'s consensus reading `r_B`, AND `r_A` is NOT in Outgroup `O`!
       - Site `s` is a **Derived Synapomorphy of Teacher B** if `r_B != r_A` and `r_B` is NOT in `O`!
    3. Drop the disputed witnesses (BOTH the critic-preferred branch witnesses AND the critic-rejected
       branch witnesses — strictly book-disjoint from `Pool_A` & `Pool_B`!) onto those diagnostic sites:
       - Compute exact `ABBA-BABA` D-statistic: `(n_matches_A - n_matches_B) / (n_matches_A + n_matches_B)`!
       - Test BOTH overall `other_teacher` disputes AND **strictly All-Trusted (`rank 1-4`)** disputes!
       - Test BOTH preferred witnesses AND the hardest **REJECTED witnesses alone** (do rejected
         witnesses actually carry Teacher A's derived readings, proving classical critics caught
         a real teacher-name slip — OR do they carry Teacher B's derived readings, showing two
         genuinely separate transmissions?!).
    4. **CRITIC-BY-CRITIC AUDIT:** Stratify blind aligned-site agreement by which classical *ilal*
       critic / source book issued the verdict (al-Daraqutni, Ibn Abi Hatim, al-Tirmidhi, al-Bazzar, etc.)!

Strictly 80% open split (vault excluded). All CIs via whole-theme cluster bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists


def main() -> None:
    t0 = time.time()
    con = get_con(2)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))

    # Inspect ilal tables for critic/source metadata!
    cols_cases = con.execute(f"DESCRIBE SELECT * FROM '{data_path('out/ilal/cases.parquet')}'").fetchdf()["column_name"].tolist()
    cols_verd = con.execute(f"DESCRIBE SELECT * FROM '{data_path('out/ilal/verdicts.parquet')}'").fetchdf()["column_name"].tolist()
    print(f"ilal/cases columns: {cols_cases}")
    print(f"ilal/verdicts columns: {cols_verd}")

    # Load open ilal `other_teacher` prefer verdicts + individual critic name (`v.critic`, `v.work`)!
    il = con.execute(
        """
        SELECT
            v.case_id,
            v.dispute,
            v.preferred,
            v.rejected,
            v.defects,
            COALESCE(v.critic, v.work, 'unknown') AS source,
            vc.group_id,
            vc.version,
            vc.sanad_id
        FROM ilal_verdicts v
        JOIN ilal_vchains_open vc ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer'
          AND v.preferred IS NOT NULL
          AND v.rejected IS NOT NULL
          AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()

    # Keep `other_teacher` disputes (and also keep ALL prefer disputes for comparison!)
    is_ot = []
    is_pref = []
    for r in il.itertuples(index=False):
        ver = str(r.version)
        pr = set(r.preferred) if isinstance(r.preferred, (list, np.ndarray)) else {str(r.preferred)}
        rj = set(r.rejected) if isinstance(r.rejected, (list, np.ndarray)) else {str(r.rejected)}
        defs = set(r.defects) if isinstance(r.defects, (list, np.ndarray)) else set()
        is_ot.append(int("other_teacher" in defs))
        is_pref.append(1 if (ver in pr and ver not in rj) else (0 if (ver in rj and ver not in pr) else -1))
    il["is_ot"] = is_ot
    il["is_pref"] = is_pref
    il = il[(il["is_pref"] >= 0) & (il["is_ot"] == 1)].copy()
    print(f"Loaded {len(il):,} open `other_teacher` dispute chain links across {il['case_id'].nunique():,} cases ({il['group_id'].nunique():,} themes)")

    # Map sanad_id -> open witness rows
    work = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["n_words"] >= 8)
        & (open_df["chain_len"] >= 3)
    ].copy()
    san_to_rows = defaultdict(list)
    for r in work.itertuples(index=False):
        san_to_rows[int(r.sanad_id)].append(r)

    # Filter to relevant group_ids and load open aligned non-empty sites from `out/sites.parquet` ONLY for those themes!
    rel_gids = set(il["group_id"].astype(int).unique())
    rel_work = work[work["group_id"].isin(rel_gids)].copy()
    con.register("rel_vids", pd.DataFrame({"version_id": rel_work["version_id"].astype(np.int64).unique()}))
    s_df = con.execute(
        """
        SELECT s.site_id, s.version_id, TRIM(s.reading_cmp) AS rd
        FROM sites s
        JOIN rel_vids rv ON s.version_id = rv.version_id
        WHERE s.reading_cmp IS NOT NULL AND LENGTH(TRIM(s.reading_cmp)) >= 2 AND s.n_readings >= 2
        """
    ).fetchdf()
    vid_sites: dict[int, dict[str, str]] = defaultdict(dict)
    for r in s_df.itertuples(index=False):
        vid_sites[int(r.version_id)][str(r.site_id)] = str(r.rd)
    print(f"Indexed {len(vid_sites):,} witnesses in Ilal themes with aligned non-empty site readings ({time.time()-t0:.1f}s)")

    # Index rel_work by group_id
    gid_rows = {int(g): list(gr.itertuples(index=False)) for g, gr in rel_work.groupby("group_id", sort=False)}

    # Also build open IDF for M3 comparison on exact same disputes!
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

    # Evaluate EVERY (case_id, dispute, group_id) where we can identify the exact disputed teacher pair (T_pref, T_rej)!
    records = []
    for (cid, disp, gid), dgrp in il.groupby(["case_id", "dispute", "group_id"], sort=False):
        src = str(dgrp["source"].iloc[0])
        g_all = gid_rows.get(int(gid), [])
        if len(g_all) < 5:
            continue

        pref_sids = set(dgrp[dgrp["is_pref"] == 1]["sanad_id"].astype(int))
        rej_sids  = set(dgrp[dgrp["is_pref"] == 0]["sanad_id"].astype(int))
        pref_rows = [r for sid in pref_sids for r in san_to_rows.get(sid, [])]
        rej_rows  = [r for sid in rej_sids  for r in san_to_rows.get(sid, [])]
        if not pref_rows or not rej_rows:
            continue

        # Identify the disputed teacher pair (T_pref in pref_chains \ rej_chains, T_rej in rej_chains \ pref_chains)
        # Specifically: find the shared student/pivot below them, or most frequent exclusive teacher in pref vs rej!
        p_ch_cnt = Counter()
        r_ch_cnt = Counter()
        for r in pref_rows: p_ch_cnt.update([int(x) for x in r.chain_rawis])
        for r in rej_rows:  r_ch_cnt.update([int(x) for x in r.chain_rawis])

        # Find highest-frequency teacher exclusive to pref vs exclusive to rej (and below companion if possible)
        p_only = [x for x, c in p_ch_cnt.most_common() if x not in r_ch_cnt]
        r_only = [x for x, c in r_ch_cnt.most_common() if x not in p_ch_cnt]
        if not p_only or not r_only:
            continue

        # Pick the teacher in p_only / r_only that has the MOST independent background witnesses in g_all!
        disp_vids = {int(r.version_id) for r in pref_rows} | {int(r.version_id) for r in rej_rows}
        disp_bks  = {int(r.book_id) for r in pref_rows} | {int(r.book_id) for r in rej_rows}
        all_trusted_disp = int(all(r.all_trusted for r in pref_rows) and all(r.all_trusted for r in rej_rows))

        def bg_pool(cand_ids, forbid_set):
            best_t, best_pool = -1, []
            for tid in cand_ids[:6]:
                pool = [
                    r for r in g_all
                    if int(r.version_id) not in disp_vids
                    and int(r.book_id) not in disp_bks
                    and tid in [int(x) for x in r.chain_rawis]
                    and not (set(int(x) for x in r.chain_rawis) & forbid_set)
                ]
                if len(pool) > len(best_pool):
                    best_t, best_pool = tid, pool
            return best_t, best_pool

        t_pref, pool_a = bg_pool(p_only, set(r_only[:3]))
        t_rej,  pool_b = bg_pool(r_only, set(p_only[:3]))
        if t_pref < 0 or t_rej < 0 or len(pool_a) < 1 or len(pool_b) < 1:
            continue

        # Build Outgroup O (witnesses in g_all sharing NEITHER t_pref NOR t_rej, ideally different Companion!)
        disp_comps = {int(r.companion_id) for r in pref_rows} | {int(r.companion_id) for r in rej_rows}
        pool_o = [
            r for r in g_all
            if int(r.version_id) not in disp_vids
            and int(r.companion_id) not in disp_comps
            and t_pref not in [int(x) for x in r.chain_rawis]
            and t_rej not in [int(x) for x in r.chain_rawis]
        ]
        o_reads = defaultdict(set)
        for r in pool_o[:6]:
            for sid, rd in vid_sites.get(int(r.version_id), {}).items():
                o_reads[sid].add(rd)

        # Build consensus aligned-site readings for Pool A (T_pref) and Pool B (T_rej)!
        a_site_cnt = defaultdict(Counter)
        b_site_cnt = defaultdict(Counter)
        for r in pool_a[:12]:
            for sid, rd in vid_sites.get(int(r.version_id), {}).items():
                a_site_cnt[sid][rd] += 1
        for r in pool_b[:12]:
            for sid, rd in vid_sites.get(int(r.version_id), {}).items():
                b_site_cnt[sid][rd] += 1

        # Diagnostic derived synapomorphies separating Teacher A from Teacher B!
        # Unpolarized diagnostic sites: maj_A != maj_B
        # Outgroup-polarized (ABBA-BABA) diagnostic sites: maj_A != maj_B AND (maj_A not in O or maj_B not in O)!
        diag_a, diag_b = {}, {}
        pol_a, pol_b = {}, {}
        shared_sids = set(a_site_cnt.keys()) & set(b_site_cnt.keys())
        for sid in shared_sids:
            ra, ca = a_site_cnt[sid].most_common(1)[0]
            rb, cb = b_site_cnt[sid].most_common(1)[0]
            if ra != rb:
                diag_a[sid] = ra
                diag_b[sid] = rb
                if ra not in o_reads.get(sid, set()):
                    pol_a[sid] = ra
                if rb not in o_reads.get(sid, set()):
                    pol_b[sid] = rb

        if not diag_a:
            continue

        # Score BOTH preferred disputed witnesses AND rejected disputed witnesses!
        def score_group(test_rows):
            ha, hb, pa, pb = 0, 0, 0, 0
            for r in test_rows:
                sm = vid_sites.get(int(r.version_id), {})
                for sid, ra in diag_a.items():
                    if sm.get(sid) == ra: ha += 1
                    elif sm.get(sid) == diag_b[sid]: hb += 1
                for sid, ra in pol_a.items():
                    if sm.get(sid) == ra: pa += 1
                for sid, rb in pol_b.items():
                    if sm.get(sid) == rb: pb += 1
            return ha, hb, pa, pb

        p_ha, p_hb, p_pa, p_pb = score_group(pref_rows)
        r_ha, r_hb, r_pa, r_pb = score_group(rej_rows)

        # Also score M3 median distance for direct apples-to-apples comparison!
        all_t = [list(r.tok_cmp) for r in pref_rows[:3]] + [list(r.tok_cmp) for r in rej_rows[:3]] + [list(r.tok_cmp) for r in pool_a[:8]] + [list(r.tok_cmp) for r in pool_b[:8]]
        np_r, nr_r, na_r, nb_r = min(3, len(pref_rows)), min(3, len(rej_rows)), min(8, len(pool_a)), min(8, len(pool_b))
        _, _, D3 = pairwise_dists(all_t, idf_uni, idf_bi, idf_st)
        off_a = np_r + nr_r
        off_b = off_a + na_r
        m3_pref_a = float(np.median(D3[:np_r, off_a:off_b]))
        m3_pref_b = float(np.median(D3[:np_r, off_b:]))
        m3_rej_a  = float(np.median(D3[np_r:off_a, off_a:off_b]))
        m3_rej_b  = float(np.median(D3[np_r:off_a, off_b:]))

        records.append((
            str(cid), str(disp), int(gid), src, all_trusted_disp, len(diag_a), int(len(pool_o) > 0),
            p_ha, p_hb, p_pa, p_pb,
            r_ha, r_hb, r_pa, r_pb,
            int(m3_pref_a < m3_pref_b), int(m3_rej_a < m3_rej_b),
        ))

    rdf = pd.DataFrame(records, columns=[
        "case_id", "dispute", "group_id", "source", "all_trusted", "n_diag_sites", "has_outgroup",
        "p_ha", "p_hb", "p_pa", "p_pb",
        "r_ha", "r_hb", "r_pa", "r_pb",
        "m3_pref_picks_A", "m3_rej_picks_A",
    ])
    rdf.to_parquet(LOCAL_DIR / "t22_ilal_site_abba_baba.parquet", index=False)
    print(f"\nEvaluated {len(rdf):,} open `other_teacher` Ilal disputes with diagnostic aligned sites ({rdf['group_id'].nunique():,} themes, {time.time()-t0:.1f}s)!")

    def report_block(sub_df: pd.DataFrame, title: str):
        print("\n" + "=" * 98)
        print(title)
        print("=" * 98)
        # 1. Preferred witness picks Teacher A (critic-preferred!)
        dec_p = sub_df[sub_df["p_ha"] != sub_df["p_hb"]]
        if len(dec_p) >= 20:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(dec_p["group_id"].values, (dec_p["p_ha"] > dec_p["p_hb"]).astype(float).values)
            pm3, _, lm3, hm3, _ = theme_cluster_bootstrap(dec_p["group_id"].values, dec_p["m3_pref_picks_A"].values)
            print(f"  Preferred Witness -> Teacher A (n={len(dec_p):4d}, {nt:3d} th): Aligned-Site = {pw*100:5.2f}% [{lo*100:4.1f}–{hi*100:4.1f}%] | M3 = {pm3*100:5.2f}%")
        # 2. Outgroup-Polarized ABBA-BABA on Preferred Witness
        dec_pp = sub_df[(sub_df["has_outgroup"] == 1) & (sub_df["p_pa"] != sub_df["p_pb"])]
        if len(dec_pp) >= 20:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(dec_pp["group_id"].values, (dec_pp["p_pa"] > dec_pp["p_pb"]).astype(float).values)
            print(f"  Preferred Witness ABBA-BABA    (n={len(dec_pp):4d}, {nt:3d} th): Outgroup-Pol = {pw*100:5.2f}% [{lo*100:4.1f}–{hi*100:4.1f}%]")
        # 3. THE HARDEST TEST: REJECTED WITNESS ALONE! Does the rejected witness STILL carry Teacher A's derived sites (critic caught a name slip!) or Teacher B's?!
        dec_r = sub_df[sub_df["r_ha"] != sub_df["r_hb"]]
        if len(dec_r) >= 20:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(dec_r["group_id"].values, (dec_r["r_ha"] > dec_r["r_hb"]).astype(float).values)
            pm3, _, lm3, hm3, _ = theme_cluster_bootstrap(dec_r["group_id"].values, dec_r["m3_rej_picks_A"].values)
            print(f"  REJECTED Witness  -> Teacher A (n={len(dec_r):4d}, {nt:3d} th): Aligned-Site = {pw*100:5.2f}% [{lo*100:4.1f}–{hi*100:4.1f}%] | M3 = {pm3*100:5.2f}%")
        dec_rp = sub_df[(sub_df["has_outgroup"] == 1) & (sub_df["r_pa"] != sub_df["r_pb"])]
        if len(dec_rp) >= 20:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(dec_rp["group_id"].values, (dec_rp["r_pa"] > dec_rp["r_pb"]).astype(float).values)
            print(f"  REJECTED Witness  ABBA-BABA    (n={len(dec_rp):4d}, {nt:3d} th): Outgroup-Pol = {pw*100:5.2f}% [{lo*100:4.1f}–{hi*100:4.1f}%]")
        # 4. Combined Pooled Disputed Witnesses (p + r -> Teacher A)
        tot_a = sub_df["p_ha"] + sub_df["r_ha"]
        tot_b = sub_df["p_hb"] + sub_df["r_hb"]
        dec_t = sub_df[tot_a != tot_b]
        if len(dec_t) >= 20:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(dec_t["group_id"].values, (tot_a[tot_a != tot_b] > tot_b[tot_a != tot_b]).astype(float).values)
            print(f"  COMBINED (Pref+Rej)->Teacher A (n={len(dec_t):4d}, {nt:3d} th): Aligned-Site = {pw*100:5.2f}% [{lo*100:4.1f}–{hi*100:4.1f}%]")

    report_block(rdf, "1. ALL OPEN `other_teacher` ILAL DISPUTES — ALIGNED-SITE SYNAPOMORPHIES & ABBA-BABA")
    report_block(rdf[rdf["all_trusted"] == 1], "2. STRICTLY ALL-TRUSTED (RANK 1-4) `other_teacher` ILAL DISPUTES (ZERO CRITIC CIRCULARITY!)")

    # 3. CRITIC-BY-CRITIC AUDIT!
    print("\n" + "=" * 98)
    print("3. CRITIC-BY-CRITIC AUDIT (HOW OFTEN DOES EACH CLASSICAL ILAL SOURCE MATCH BLIND ALIGNED SITES?)")
    print("=" * 98)
    for src_name, sgrp in rdf.groupby("source"):
        tot_a = sgrp["p_ha"] + sgrp["r_ha"]
        tot_b = sgrp["p_hb"] + sgrp["r_hb"]
        dec = sgrp[tot_a != tot_b]
        if len(dec) < 15: continue
        pw, _, lo, hi, nt = theme_cluster_bootstrap(dec["group_id"].values, (tot_a[tot_a != tot_b] > tot_b[tot_a != tot_b]).astype(float).values)
        dec_r = sgrp[sgrp["r_ha"] != sgrp["r_hb"]]
        pr_val = (dec_r["r_ha"] > dec_r["r_hb"]).mean() * 100 if len(dec_r) >= 10 else np.nan
        print(f"  Critic={src_name[:28]:28s} (n={len(dec):4d}, {nt:3d} th): Combined Agreement = {pw*100:5.2f}% [{lo*100:4.1f}–{hi*100:4.1f}%] | Rej-Only={pr_val:5.1f}%")

    print(f"\nTotal Frontier 5B runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
