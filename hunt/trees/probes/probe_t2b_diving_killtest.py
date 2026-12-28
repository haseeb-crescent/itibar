"""Probe T2B: The Brutal Mathematical Kill-Test of the Juynboll Diving-Strand Discovery.

Tests TWO independent, noise-immune phylogenetic invariants on Common Link clades (S1, S2 of CL)
+ Bypass Strand D + Different-Companion Outgroup O:

  1. Exact 6-Way Calibrated Outgroup Quartet Comparison on the SAME Common Links:
     - REAL_BYPASS_DEEP (only shares Companion with CL)
     - REAL_BYPASS_SHALLOW (meets CL's direct teacher, 1 hop above CL)
     - CTRL_3RD_STUDENT_CLEAN (actual 3rd student S3 of CL — clean CL-level dive!)
     - CTRL_3RD_STUDENT_NOISY_30 (S3 + 30% random word corruption — tests Long-Branch Attraction!)
     - CTRL_3RD_STUDENT_NOISY_50 (S3 + 50% random word corruption — extreme LBA!)
     - CTRL_PLANTED_STUDENT_DIVE (2nd book of S1 — student-level dive!)

  2. THE NOISE-IMMUNE `AABB` ANCESTRAL-RETENTION TEST (100% immune to Long-Branch Attraction!):
     Count rare/content words (and bigrams) present in:
       - AABB: present in (D AND O), ABSENT from (S1 AND S2)  [ancestral state lost on stem -> CL!]
       - ABAB: present in (S1 AND O), ABSENT from (S2 AND D)
       - BAAB: present in (S2 AND O), ABSENT from (S1 AND D)
     Key theorem:
       - If D is a CL-level dive (3rd student of CL), adding arbitrary noise/paraphrasing to D
         can ONLY REDUCE AABB (so AABB <= mean(ABAB, BAAB), ratio <= 1.0, excess <= 0)!
       - ONLY if D genuinely branched ABOVE the Common Link (before CL's stem mutations/losses)
         can D preserve ancestral words shared with the different-Companion outgroup O that
         BOTH students S1 and S2 of CL lack -> AABB >> mean(ABAB, BAAB)!
       - We verify this theorem directly on CTRL_3RD_STUDENT_CLEAN, NOISY_30, NOISY_50, and
         PLANTED_STUDENT_DIVE, then measure REAL_BYPASS (deep, shallow, lone, corroborated,
         trusted, accused, and by CL death year)!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, theme_cluster_bootstrap, theme_equal_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    resolve_quartet_from_dist,
)


def aabb_counts(toks_s1: list[str], toks_s2: list[str], toks_d: list[str], toks_o: list[str], idf_uni: dict[str, float]):
    """Compute exact site-pattern counts (unweighted & IDF-weighted) on (S1, S2, D, O).
    Uses clitic-stripped stems AND exact unigrams/bigrams to maximize ancestral sensitivity.
    """
    # Use content tokens (IDF >= 2.5, excluding ultra-stop words like من/في/عن/ان/قال/الله)
    s1 = {w for w in toks_s1 if idf_uni.get(w, 8.0) >= 2.5}
    s2 = {w for w in toks_s2 if idf_uni.get(w, 8.0) >= 2.5}
    sd = {w for w in toks_d if idf_uni.get(w, 8.0) >= 2.5}
    so = {w for w in toks_o if idf_uni.get(w, 8.0) >= 2.5}

    # AABB: in D and O, absent from S1 and S2 (ancestral retention bypassing CL!)
    aabb = (sd & so) - (s1 | s2)
    # ABAB: in S1 and O, absent from S2 and D
    abab = (s1 & so) - (s2 | sd)
    # BAAB: in S2 and O, absent from S1 and D
    baab = (s2 & so) - (s1 | sd)
    # BBAA: in S1 and S2, absent from D and O (derived CL innovation!)
    bbaa = (s1 & s2) - (sd | so)
    # BABA: in S1 and D, absent from S2 and O (S1-D dive innovation!)
    baba = (s1 & sd) - (s2 | so)
    # ABBA: in S2 and D, absent from S1 and O (S2-D dive innovation!)
    abba = (s2 & sd) - (s1 | so)

    w_aabb = sum(idf_uni.get(w, 8.0) for w in aabb)
    w_abab = sum(idf_uni.get(w, 8.0) for w in abab)
    w_baab = sum(idf_uni.get(w, 8.0) for w in baab)
    w_bbaa = sum(idf_uni.get(w, 8.0) for w in bbaa)
    w_baba = sum(idf_uni.get(w, 8.0) for w in baba)
    w_abba = sum(idf_uni.get(w, 8.0) for w in abba)

    return (
        len(aabb), len(abab), len(baab), len(bbaa), len(baba), len(abba),
        w_aabb, w_abab, w_baab, w_bbaa, w_baba, w_abba,
    )


def main() -> None:
    t0 = time.time()
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))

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
        if len(tl) >= 2:
            df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}
    vocab_list = list(idf_uni.keys())[:25000]

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    rng = np.random.default_rng(20261227)

    def corrupt(src: list[str], rate: float) -> list[str]:
        out = []
        for w in src:
            u = rng.random()
            if u < rate * 0.5:
                continue
            elif u < rate:
                out.append(vocab_list[int(rng.integers(0, len(vocab_list)))])
            else:
                out.append(w)
        return out if len(out) >= 4 else src

    rows = []
    for gid, tgrp in work.groupby("group_id", sort=False):
        tgrp_d = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        # Need at least 2 distinct Companions so we have a clean different-Companion outgroup O!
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

            # Find clean different-Companion outgroups (disjoint book & compiler!)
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
            out_row = clean_out[int(rng.integers(0, len(clean_out)))]
            o_toks = list(out_row.tok_cmp)

            # Find Common Links with >=3 distinct direct students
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

            # Take top 1 CL per (gid, comp_id) for clean, non-redundant theme statistics!
            cl_rawi, cl_dy, smap = cand_cls[0]
            stud_list = list(smap.items())
            cl_reps = [idxs[0] for _, idxs in stud_list[:6]]
            planted_dive_pair = None
            for _, idxs in stud_list:
                if len(idxs) >= 2 and c_rows[idxs[0]].eff_comp != c_rows[idxs[1]].eff_comp:
                    planted_dive_pair = (idxs[0], idxs[1])
                    break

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

            # Evaluate a quartet (s1_toks, s2_toks, x_toks, o_toks) with BOTH M3 quartet AND noise-immune AABB!
            def eval_quad(kind: str, s1_t: list[str], s2_t: list[str], x_t: list[str],
                          is_lone: int, shallow: int, b_trusted: int, b_accused: int):
                _, _, Dq = pairwise_dists([s1_t, s2_t, x_t, o_toks], idf_uni, idf_bi, idf_st)
                w, margin, dlt = resolve_quartet_from_dist(Dq, 0, 1, 2, 3)
                c_aabb, c_abab, c_baab, c_bbaa, c_baba, c_abba, w_aabb, w_abab, w_baab, w_bbaa, w_baba, w_abba = aabb_counts(
                    s1_t, s2_t, x_t, o_toks, idf_uni
                )
                rows.append((
                    int(gid), int(comp_id), int(cl_rawi), int(cl_dy), kind,
                    is_lone, shallow, b_trusted, b_accused,
                    int(w == 0), float(margin), float(Dq[2, 3]), float(0.5 * (Dq[0, 3] + Dq[1, 3])),
                    c_aabb, c_abab, c_baab, c_bbaa, c_baba, c_abba,
                    w_aabb, w_abab, w_baab, w_bbaa, w_baba, w_abba,
                ))

            # Pick canonical pair (s1, s2) from CL's students (and s3 = 3rd distinct student!)
            s1, s2, s3 = cl_reps[0], cl_reps[1], cl_reps[2]
            t_s1, t_s2, t_s3 = list(c_rows[s1].tok_cmp), list(c_rows[s2].tok_cmp), list(c_rows[s3].tok_cmp)

            # 1. REAL BYPASSES (up to 4 per CL)
            for b_idx in bypasses[:4]:
                brow = c_rows[b_idx]
                b_set = c_sets[b_idx]
                shallow = int(bool(b_set & cl_anc))
                n_peer = sum(1 for ob in bypasses if ob != b_idx and bool(b_set & c_sets[ob]))
                is_lone = int(n_peer == 0)
                k_lbl = "1_REAL_BYPASS_SHALLOW" if shallow else "2_REAL_BYPASS_DEEP"
                eval_quad(k_lbl, t_s1, t_s2, list(brow.tok_cmp), is_lone, shallow,
                          int(brow.all_trusted), int(brow.has_liar or brow.has_matruk))

            # 2. CTRL: ACTUAL 3RD STUDENT OF CL (clean CL-level dive!)
            eval_quad("3_CTRL_3RD_STUDENT_CLEAN", t_s1, t_s2, t_s3, -1, 1, -1, -1)
            # 3. CTRL: NOISY 3RD STUDENT (+30% corruption -> tests LBA!)
            eval_quad("4_CTRL_3RD_STUDENT_NOISY30", t_s1, t_s2, corrupt(t_s3, 0.30), -1, 1, -1, -1)
            # 4. CTRL: EXTREME NOISY 3RD STUDENT (+50% corruption -> extreme LBA!)
            eval_quad("5_CTRL_3RD_STUDENT_NOISY50", t_s1, t_s2, corrupt(t_s3, 0.50), -1, 1, -1, -1)
            # 5. CTRL: PLANTED STUDENT-LEVEL DIVE (2nd book of s1!)
            if planted_dive_pair is not None:
                pa, pb = planted_dive_pair
                other_s = [r for r in cl_reps if r != pa][0]
                eval_quad("6_CTRL_PLANTED_STUD_DIVE", list(c_rows[pa].tok_cmp), list(c_rows[other_s].tok_cmp),
                          list(c_rows[pb].tok_cmp), -1, 1, -1, -1)

    res = pd.DataFrame(rows, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy", "kind",
        "is_lone", "shallow", "b_trusted", "b_accused",
        "outside_cl", "margin", "d_xo", "d_so_mean",
        "c_aabb", "c_abab", "c_baab", "c_bbaa", "c_baba", "c_abba",
        "w_aabb", "w_abab", "w_baab", "w_bbaa", "w_baba", "w_abba",
    ])
    res.to_parquet(LOCAL_DIR / "t2b_diving_killtest.parquet", index=False)

    print(f"Finished Probe T2B in {time.time()-t0:.1f}s! Rows={len(res):,}, Themes={res['group_id'].nunique():,}\n")
    print("=" * 98)
    print("THE NOISE-IMMUNE DIVING KILL-TEST: REAL BYPASS vs 3RD STUDENT (CLEAN, +30% NOISE, +50% NOISE) vs DIVE")
    print("=" * 98)
    print("Metric 1: Outgroup Quartet `((S1,S2)|(X,O))` (can be nudged up by LBA when X is noisy — watch NOISY30/50!)")
    print("Metric 2: NOISE-IMMUNE `AABB / (AABB + ABAB + BAAB)` = share of ancestral X-O words vs S1-O and S2-O!")
    print("          Null (star/3rd student) = 33.3%; adding noise to X PUSHES THIS DOWN (<33.3%), NEVER UP!")
    print("          ONLY branching strictly BEFORE the Common Link can push AABB_share >> 33.3%!\n")

    for k in sorted(res["kind"].unique()):
        s = res[res["kind"] == k]
        p_q, _, l_q, h_q, nt = theme_cluster_bootstrap(s["group_id"].values, s["outside_cl"].values)

        # Unweighted AABB share = sum(c_aabb) / sum(c_aabb + c_abab + c_baab) via ratio bootstrap across themes!
        tot_anc = s["c_aabb"].values + s["c_abab"].values + s["c_baab"].values
        m_anc = tot_anc > 0
        s_anc = s[m_anc]
        p_aabb, _, l_aabb, h_aabb, nt_a = theme_cluster_bootstrap(
            s_anc["group_id"].values,
            s_anc["c_aabb"].values / tot_anc[m_anc],
            weights=tot_anc[m_anc],
        )
        # IDF-weighted AABB share!
        wtot_anc = s["w_aabb"].values + s["w_abab"].values + s["w_baab"].values
        mw = wtot_anc > 0
        s_w = s[mw]
        p_wa, _, l_wa, h_wa, _ = theme_cluster_bootstrap(
            s_w["group_id"].values,
            s_w["w_aabb"].values / wtot_anc[mw],
            weights=wtot_anc[mw],
        )
        # Derived BBAA share = sum(c_bbaa) / sum(c_bbaa + c_baba + c_abba)
        tot_der = s["c_bbaa"].values + s["c_baba"].values + s["c_abba"].values
        md = tot_der > 0
        s_d = s[md]
        p_bbaa, _, l_bbaa, h_bbaa, _ = theme_cluster_bootstrap(
            s_d["group_id"].values,
            s_d["c_bbaa"].values / tot_der[md],
            weights=tot_der[md],
        )

        # Also check Patterson-style D_anc = (AABB - mean(ABAB, BAAB)) / (AABB + mean(ABAB, BAAB))
        sum_aabb = int(s["c_aabb"].sum())
        sum_alt = 0.5 * (int(s["c_abab"].sum()) + int(s["c_baab"].sum()))
        ratio = sum_aabb / max(sum_alt, 1.0)
        print(
            f"  {k:28s} (n={len(s):5,d}, {nt:4,d} th): "
            f"Quartet={p_q*100:5.1f}% [{l_q*100:4.1f}-{h_q*100:4.1f}] | "
            f"AABB_share={p_aabb*100:5.2f}% [{l_aabb*100:5.2f}-{h_aabb*100:5.2f}] (IDF:{p_wa*100:5.2f}%, {ratio:.2f}x) | "
            f"BBAA_share={p_bbaa*100:5.1f}% | AABB={sum_aabb:,}"
        )

    # Now stratify REAL BYPASS (both shallow & deep combined and separately) by Lone, Critic Rating, and CL Era on NOISE-IMMUNE AABB_share!
    print("\n--- NOISE-IMMUNE AABB ANCESTRAL RETENTION BY SUBGROUP (REAL BYPASSES, NULL <= 33.3%!) ---")
    rb = res[res["kind"].isin(["1_REAL_BYPASS_SHALLOW", "2_REAL_BYPASS_DEEP"])]
    for lbl, m in [
        ("ALL Real Bypasses", np.ones(len(rb), dtype=bool)),
        ("  Deep bypass (only Companion)", rb["shallow"] == 0),
        ("  Shallow bypass (CL's teacher)", rb["shallow"] == 1),
        ("  Lone bypass (single strand)", rb["is_lone"] == 1),
        ("  Corroborated bypass (>=2)", rb["is_lone"] == 0),
        ("  All-Trusted bypass (rk 1-4)", rb["b_trusted"] == 1),
        ("  Accused Liar/Matruk bypass", rb["b_accused"] == 1),
        ("  CL died 70-130 AH", (rb["cl_dy"] >= 70) & (rb["cl_dy"] < 130)),
        ("  CL died 130-165 AH", (rb["cl_dy"] >= 130) & (rb["cl_dy"] < 165)),
        ("  CL died 165-210 AH", (rb["cl_dy"] >= 165) & (rb["cl_dy"] <= 210)),
        ("  CL died 210-240 AH", (rb["cl_dy"] > 210) & (rb["cl_dy"] <= 240)),
    ]:
        s = rb[m]
        tot_anc = s["c_aabb"].values + s["c_abab"].values + s["c_baab"].values
        ma = tot_anc > 0
        if ma.sum() < 20:
            continue
        sa = s[ma]
        p_a, _, l_a, h_a, nt = theme_cluster_bootstrap(
            sa["group_id"].values, sa["c_aabb"].values / tot_anc[ma], weights=tot_anc[ma]
        )
        p_q, _, l_q, h_q, _ = theme_cluster_bootstrap(s["group_id"].values, s["outside_cl"].values)
        sum_aabb = int(s["c_aabb"].sum())
        sum_alt = 0.5 * (int(s["c_abab"].sum()) + int(s["c_baab"].sum()))
        print(
            f"  {lbl:34s} (n={len(s):5,d}, {nt:4,d} th): "
            f"AABB_share={p_a*100:5.2f}% [{l_a*100:5.2f}-{h_a*100:5.2f}] ({sum_aabb/max(sum_alt,1):.2f}x) | "
            f"Quartet={p_q*100:5.1f}% [{l_q*100:4.1f}-{h_q*100:4.1f}]"
        )


if __name__ == "__main__":
    main()
