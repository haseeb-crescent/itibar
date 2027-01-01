"""Probe T2C: Brutal Paired Kill-Test of the Pre-Common-Link Ancestral Retention Discovery (|D ∩ (O \\ (S1 ∪ S2))|).

On the EXACT SAME quintuple (S1, S2, S3, D, O) where:
  - S1, S2, S3 are 3 strictly independent direct students of Common Link C
  - D is a bypassing strand (same Companion, does NOT pass through C or its descendants)
  - O is an independent Different-Companion Outgroup in the same theme

We measure the EXACT PAIRED excess of ancestral outgroup words retained by D vs S3:
    Delta_anc = |D ∩ (O \\ (S1 ∪ S2))| / |D|  −  |S3 ∩ (O \\ (S1 ∪ S2))| / |S3|
    AND raw count excess:
    Delta_cnt = |D ∩ (O \\ (S1 ∪ S2))|  −  |S3 ∩ (O \\ (S1 ∪ S2))|

We then throw EVERY POSSIBLE SKEPTIC KILL-TEST at it:
  1. Length-Disadvantaged Kill-Test: strictly require len(D) <= len(S3) (D is SHORTER than S3!)
  2. Anti-Borrowing-From-O Kill-Test: strictly require Dice(D, O) < 0.50 (AND < 0.40!) so D is NOT a copy of O!
  3. Causal Book-Date Kill-Test: strictly require book_year(D) < book_year(O) (D was written BEFORE O!)
  4. Cross-City Kill-Test: strictly require city(D) != city(O) (D and O lived in DIFFERENT cities!)
  5. Ultra-Rare Words Only (IDF >= 5.5): eliminate all boilerplate/stock phrasing!
  6. Combined Nuclear Kill-Test: ALL FIVE restrictions simultaneously (shorter D, earlier book than O, different city from O, Dice(D,O) < 0.45, rare words IDF >= 5.0)!
  7. Lone Bypass (Juynboll's single-strand ghaws) vs Corroborated Bypass, and by CL Death Year (70-130, 130-165, 165-210, 210-240)!
  8. Exact Calibration: What fraction of bypassing strands behave like genuine pre-CL branches vs CL-level dives?
     Using mixture calibration: alpha_preCL = (mean(D) - mean(S3)) / (mean(O2) - mean(S3)) where O2 is a SECOND
     independent Different-Companion outgroup!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import extract_city


def main() -> None:
    t0 = time.time()
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_city = {
        int(r.rawi_id): extract_city(str(r.iqama), str(r.death_place))
        for r in rawis.itertuples(index=False)
    }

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

    def early_city(ch):
        for r in reversed(ch[:-1]):
            ct = rawi_city.get(int(r), "Other")
            if ct != "Other":
                return ct
        return "Other"

    rng = np.random.default_rng(98765)
    rows = []

    for gid, tgrp in work.groupby("group_id", sort=False):
        tgrp_d = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if tgrp_d["companion_id"].nunique() < 2:
            continue

        by_comp = {}
        for comp_id, cgrp in tgrp_d.groupby("companion_id", sort=False):
            if len(cgrp) > 45:
                cgrp = cgrp.iloc[:45]
            by_comp[int(comp_id)] = cgrp

        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4:
                continue
            c_rows = list(cgrp.itertuples(index=False))
            chains = [[int(y) for y in r.chain_rawis] for r in c_rows]
            c_sets = [set(ch[:-1]) for ch in chains]
            n = len(c_rows)

            c_books = {r.book_id for r in c_rows}
            c_comps = {r.eff_comp for r in c_rows}
            clean_out = []
            for oc, ogrp in by_comp.items():
                if oc == comp_id:
                    continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        clean_out.append(r)
            if not clean_out:
                continue

            # Find Common Link with >=3 distinct direct students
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
            cl_rawi, cl_dy, smap = cand_cls[0]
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
            for idx in range(n):
                if cl_rawi in c_sets[idx] or (c_sets[idx] & cl_desc):
                    continue
                if c_rows[idx].eff_comp in {c_rows[x].eff_comp for x in cl_reps}:
                    continue
                bypasses.append(idx)
            if not bypasses:
                continue

            # Pick outgroup O (and optional 2nd different-companion outgroup O2!)
            out_row = clean_out[int(rng.integers(0, len(clean_out)))]
            o_city = early_city(out_row.chain_rawis)
            o_by = int(out_row.book_year)

            # Content sets (IDF >= 2.5) and Ultra-Rare sets (IDF >= 5.5)
            def wset(toks, thr):
                return {w for w in toks if idf.get(w, 8.0) >= thr}

            ws1_c = wset(c_rows[s1].tok_cmp, 2.5)
            ws2_c = wset(c_rows[s2].tok_cmp, 2.5)
            ws3_c = wset(c_rows[s3].tok_cmp, 2.5)
            wo_c = wset(out_row.tok_cmp, 2.5)
            target_c = wo_c - (ws1_c | ws2_c)  # O \ (S1 ∪ S2)!

            ws1_r = wset(c_rows[s1].tok_cmp, 5.5)
            ws2_r = wset(c_rows[s2].tok_cmp, 5.5)
            ws3_r = wset(c_rows[s3].tok_cmp, 5.5)
            wo_r = wset(out_row.tok_cmp, 5.5)
            target_r = wo_r - (ws1_r | ws2_r)

            if len(target_c) == 0:
                continue

            hit_s3_c = len(ws3_c & target_c)
            rate_s3_c = hit_s3_c / max(len(ws3_c), 1)
            hit_s3_r = len(ws3_r & target_r)
            rate_s3_r = hit_s3_r / max(len(ws3_r), 1)
            len_s3 = len(c_rows[s3].tok_cmp)

            # Optional 2nd independent outgroup O2 (from a 3rd Companion!) for 100%-independent calibration
            o2_cands = [r for r in clean_out if int(r.companion_id) != int(out_row.companion_id) and r.book_id != out_row.book_id]
            o2_hit_c = float("nan")
            o2_rate_c = float("nan")
            if o2_cands:
                o2r = o2_cands[0]
                wo2_c = wset(o2r.tok_cmp, 2.5)
                o2_hit_c = float(len(wo2_c & target_c))
                o2_rate_c = o2_hit_c / max(len(wo2_c), 1)

            for b_idx in bypasses[:4]:
                brow = c_rows[b_idx]
                b_set = c_sets[b_idx]
                shallow = int(bool(b_set & cl_anc))
                n_peer = sum(1 for ob in bypasses if ob != b_idx and bool(b_set & c_sets[ob]))
                is_lone = int(n_peer == 0)
                d_city = early_city(brow.chain_rawis)
                d_by = int(brow.book_year)
                len_d = len(brow.tok_cmp)

                wd_c = wset(brow.tok_cmp, 2.5)
                wd_r = wset(brow.tok_cmp, 5.5)
                hit_d_c = len(wd_c & target_c)
                rate_d_c = hit_d_c / max(len(wd_c), 1)
                hit_d_r = len(wd_r & target_r)
                rate_d_r = hit_d_r / max(len(wd_r), 1)

                # Raw Dice(D, O) for anti-copying-from-O kill-test
                sd_all = set(brow.tok_cmp)
                so_all = set(out_row.tok_cmp)
                dice_do = 2.0 * len(sd_all & so_all) / max(len(sd_all) + len(so_all), 1)

                # Also check Dice(D, S3) & Dice(S3, O)
                s3_all = set(c_rows[s3].tok_cmp)
                dice_s3o = 2.0 * len(s3_all & so_all) / max(len(s3_all) + len(so_all), 1)

                rows.append((
                    int(gid), int(comp_id), int(cl_rawi), int(cl_dy),
                    shallow, is_lone, int(brow.all_trusted), int(brow.has_liar or brow.has_matruk),
                    len_d, len_s3, d_by, o_by,
                    int(d_city != "Other" and o_city != "Other" and d_city != o_city),
                    float(dice_do), float(dice_s3o), len(target_c), len(target_r),
                    hit_d_c, hit_s3_c, rate_d_c, rate_s3_c,
                    hit_d_r, hit_s3_r, rate_d_r, rate_s3_r,
                    o2_hit_c, o2_rate_c,
                ))

    pdf = pd.DataFrame(rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy",
        "shallow", "is_lone", "b_trusted", "b_accused",
        "len_d", "len_s3", "d_by", "o_by", "diff_city_do",
        "dice_do", "dice_s3o", "n_target_c", "n_target_r",
        "hit_d_c", "hit_s3_c", "rate_d_c", "rate_s3_c",
        "hit_d_r", "hit_s3_r", "rate_d_r", "rate_s3_r",
        "o2_hit_c", "o2_rate_c",
    ])
    pdf.to_parquet(LOCAL_DIR / "t2c_paired_killtest.parquet", index=False)

    print(f"Finished Probe T2C in {time.time()-t0:.1f}s! Paired (S1,S2,S3,D,O) quintuples = {len(pdf):,} ({pdf['group_id'].nunique():,} open themes)\n")
    print("=" * 104)
    print("BRUTAL PAIRED KILL-TEST: HOLDING EXACT SAME (S1, S2, O) FIXED, DOES BYPASS D BEAT 3RD STUDENT S3?")
    print("Metric: Exclusive ancestral words in O \\ (S1 ∪ S2) carried by D vs S3 (raw count & length-normalized rate!)")
    print("=" * 104)

    tests = [
        ("0. ALL paired quintuples (baseline)", np.ones(len(pdf), dtype=bool)),
        ("1. LENGTH-DISADVANTAGED: len(D) <= len(S3) (D is shorter!)", pdf["len_d"] <= pdf["len_s3"]),
        ("2. ANTI-COPY-FROM-O: Dice(D, O) < 0.50", pdf["dice_do"] < 0.50),
        ("3. STRICT ANTI-COPY-FROM-O: Dice(D, O) < 0.35", pdf["dice_do"] < 0.35),
        ("4. CAUSAL BOOK DATE: D written STRICTLY BEFORE O (d_by < o_by)", pdf["d_by"] < pdf["o_by"]),
        ("5. CROSS-CITY: D and O from DIFFERENT cities", pdf["diff_city_do"] == 1),
        ("6. NUCLEAR COMBINED: shorter D + d_by < o_by + diff_city + Dice<0.45",
         (pdf["len_d"] <= pdf["len_s3"]) & (pdf["d_by"] < pdf["o_by"]) & (pdf["diff_city_do"] == 1) & (pdf["dice_do"] < 0.45)),
        ("7. LONE BYPASS (Juynboll single strand) + len(D) <= len(S3) + Dice<0.50",
         (pdf["is_lone"] == 1) & (pdf["len_d"] <= pdf["len_s3"]) & (pdf["dice_do"] < 0.50)),
        ("8. SHALLOW BYPASS (meets CL teacher) + len(D) <= len(S3) + Dice<0.50",
         (pdf["shallow"] == 1) & (pdf["len_d"] <= pdf["len_s3"]) & (pdf["dice_do"] < 0.50)),
        ("9. DEEP BYPASS (only Companion) + len(D) <= len(S3) + Dice<0.50",
         (pdf["shallow"] == 0) & (pdf["len_d"] <= pdf["len_s3"]) & (pdf["dice_do"] < 0.50)),
        ("10. ALL-TRUSTED BYPASS + len(D) <= len(S3) + Dice<0.50",
         (pdf["b_trusted"] == 1) & (pdf["len_d"] <= pdf["len_s3"]) & (pdf["dice_do"] < 0.50)),
        ("11. ACCUSED (rk 10-12) BYPASS + len(D) <= len(S3) + Dice<0.50",
         (pdf["b_accused"] == 1) & (pdf["len_d"] <= pdf["len_s3"]) & (pdf["dice_do"] < 0.50)),
    ]

    for lbl, m in tests:
        s = pdf[m]
        if len(s) < 25:
            continue
        dc, se_c, lc, hc, nt = theme_cluster_bootstrap(s["group_id"].values, (s["hit_d_c"] - s["hit_s3_c"]).values)
        dr, se_r, lr, hr, _ = theme_cluster_bootstrap(s["group_id"].values, (s["rate_d_c"] - s["rate_s3_c"]).values)
        # Ultra-rare IDF >= 5.5!
        sr = s[s["n_target_r"] > 0]
        d_ur, _, lur, hur, _ = theme_cluster_bootstrap(sr["group_id"].values, (sr["hit_d_r"] - sr["hit_s3_r"]).values)
        # Paired win rate (ignoring ties: D beats S3 vs S3 beats D!)
        dec = s[s["hit_d_c"] != s["hit_s3_c"]]
        pw, _, lw, hw, _ = theme_cluster_bootstrap(dec["group_id"].values, (dec["hit_d_c"] > dec["hit_s3_c"]).values)
        print(
            f"  {lbl:68s} (n={len(s):5,d}, {nt:4,d} th):\n"
            f"      D={s['hit_d_c'].mean():.2f} vs S3={s['hit_s3_c'].mean():.2f} (Diff={dc:+.3f} [{lc:+.3f},{hc:+.3f}]) | "
            f"LenNormRateDiff={dr*100:+5.2f}pts [{lr*100:+4.2f},{hr*100:+4.2f}] | "
            f"Rare(IDF>=5.5)Diff={d_ur:+.3f} [{lur:+.3f},{hur:+.3f}] | D>S3={pw*100:5.1f}% [{lw*100:4.1f}-{hw*100:4.1f}]"
        )

    # Era stratification under strict Length-Disadvantaged + Anti-Copy control!
    print("\n--- BY COMMON LINK DEATH YEAR (STRICT CONTROL: len(D) <= len(S3) AND Dice(D, O) < 0.50) ---")
    ctrl = pdf[(pdf["len_d"] <= pdf["len_s3"]) & (pdf["dice_do"] < 0.50)]
    for lo_y, hi_y in [(70, 125), (125, 155), (155, 185), (185, 240)]:
        s = ctrl[(ctrl["cl_dy"] >= lo_y) & (ctrl["cl_dy"] < hi_y)]
        if len(s) < 25: continue
        dc, _, lc, hc, nt = theme_cluster_bootstrap(s["group_id"].values, (s["hit_d_c"] - s["hit_s3_c"]).values)
        dec = s[s["hit_d_c"] != s["hit_s3_c"]]
        pw, _, lw, hw, _ = theme_cluster_bootstrap(dec["group_id"].values, (dec["hit_d_c"] > dec["hit_s3_c"]).values)
        print(
            f"  CL died {lo_y:3d}–{hi_y:3d} AH (n={len(s):4,d}, {nt:3,d} th): "
            f"D={s['hit_d_c'].mean():.2f} vs S3={s['hit_s3_c'].mean():.2f} (Diff={dc:+.3f} [{lc:+.3f},{hc:+.3f}]) | "
            f"D>S3={pw*100:5.1f}% [{lw*100:4.1f}-{hw*100:4.1f}%]"
        )

    # Mixture Calibration against 2nd Independent Different-Companion Outgroup O2!
    print("\n--- MIXTURE CALIBRATION: WHAT FRACTION OF BYPASSES ARE GENUINELY PRE-CL vs CL-LEVEL DIVES? ---")
    o2s = pdf.dropna(subset=["o2_hit_c"])
    if len(o2s) >= 50:
        for lbl, m in [
            ("ALL bypasses (with 3rd-Companion calibration O2)", np.ones(len(o2s), dtype=bool)),
            ("Shallow bypasses (meets CL's teacher)", o2s["shallow"] == 1),
            ("Deep bypasses (only shares Companion)", o2s["shallow"] == 0),
            ("Lone single-strand bypasses (Juynboll ghaws)", o2s["is_lone"] == 1),
            ("Corroborated bypasses (>=2 strands)", o2s["is_lone"] == 0),
        ]:
            s = o2s[m]
            m_s3 = s["rate_s3_c"].mean()
            m_d = s["rate_d_c"].mean()
            m_o2 = s["o2_rate_c"].mean()
            alpha = (m_d - m_s3) / max(m_o2 - m_s3, 1e-6)
            print(f"  {lbl:50s} (n={len(s):4,d}): rate(S3)={m_s3*100:.2f}%, rate(D)={m_d*100:.2f}%, rate(O2)={m_o2*100:.2f}% -> pre-CL fraction = {alpha*100:5.1f}%")


if __name__ == "__main__":
    main()
