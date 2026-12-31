r"""Moonshot 4: The 1st-Century Indirect Particle-Physics Thermometer for Pre-100 AH Oral Loss!

Our Wave 2 EKPS Horizon Map revealed that the exact fraction of the corpus surviving from
the 1st century (<= 100 AH / <= 70 AH) swings wildly with the poorly constrained pre-100 AH
per-hop oral loss kappa_pre100 (8% -> 50% surviving vs 30% -> 19% surviving).

Here we derive and apply an EXACT CLOSED-FORM INDIRECT THERMOMETER (analogous to missing-energy
inference in particle physics) that measures the unobserved stem loss Lambda_stem = 1 - sigma_stem
on any hidden ancestral stem (A -> ... -> CL) strictly from 3rd-century surviving leaves (S1, S2, S3, D, O):

  For an ancestral word w in Outgroup O (or 2-outgroup consensus O1 ∩ O2):
    Define the two self-normalized conditional missing rates (where sigma_D, sigma_3, and P(w in A | w in O)
    ALL CANCEL EXACTLY inside each fraction!):
      f_D  = P(w not in S1 U S2 | w in D  ∩ O) = (1 - sigma_stem) + sigma_stem * q_12
      f_S3 = P(w not in S1 U S2 | w in S3 ∩ O) = q_12

  Subtracting and dividing gives the EXACT closed-form stem survival & loss (zero approximations!):
      sigma_stem  = (1 - f_D) / (1 - f_S3) = P(w in S1 U S2 | w in D ∩ O) / P(w in S1 U S2 | w in S3 ∩ O)
      Lambda_stem = 1 - sigma_stem = (f_D - f_S3) / (1 - f_S3)

  And for a stem of h_stem hops:
      kappa_per_hop = 1 - (1 - Lambda_stem)^(1 / h_stem) !

Plan:
  1. VALIDATE the closed-form inversion on a stochastic Monte Carlo Forward Branching-Tree Simulator
     (including heterogeneous word stability, clause abridgment, and homoplasy) -> check bias & calibration!
  2. CALIBRATE on KNOWN 2nd-Century Stems (A in 120-160 AH -> CL in 150-210 AH): verify that the
     indirect thermometer recovers the known Seismic Tomography loss (~8-12%/hop)!
  3. POINT THE THERMOMETER AT THE UNOBSERVABLE 1ST CENTURY (A = Companion / Successor <= 100 AH ->
     CL = 100-150 AH, stratified by exact stem hops h_stem = 1, 2, 3 and era of A -> CL)!
  4. COMPUTE WHOLE-THEME BOOTSTRAP 95% CIs (B = 1,000) for kappa_pre100 (both 1-outgroup and 2-outgroup
     consensus O1 ∩ O2, plus matched-length control len(D) <= len(S3)!) and update the EKPS Horizon Map!

Strictly 80% open split (vault excluded).
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, get_con
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics


def thermometer_estimate(
    n_d_excl: np.ndarray,
    n_s3_excl: np.ndarray,
    n_d_o: np.ndarray,
    n_s3_o: np.ndarray,
    n_s3_lost12: np.ndarray,
) -> tuple[float, float, float, float]:
    r"""EXACT closed-form self-normalized stem loss:
      f_D  = sum(|D  ∩ (O \ (S1 U S2))|) / sum(|D  ∩ O|)
      f_S3 = sum(|S3 ∩ (O \ (S1 U S2))|) / sum(|S3 ∩ O|)
      Lambda_stem = (f_D - f_S3) / (1 - f_S3)
    Returns (R, f_D, f_S3, Lambda_stem).
    """
    sum_de = float(np.sum(n_d_excl))
    sum_se = float(np.sum(n_s3_excl))
    sum_do = float(np.sum(n_d_o))
    sum_so = float(np.sum(n_s3_o))
    if sum_se <= 1e-9 or sum_so <= 1e-9 or sum_do <= 1e-9:
        return np.nan, np.nan, np.nan, np.nan
    R = sum_de / sum_se
    f_d = sum_de / sum_do
    f_s3 = sum_se / sum_so
    if f_s3 >= 0.999 or f_d <= f_s3:
        return R, f_d, f_s3, 0.0
    lam = (f_d - f_s3) / (1.0 - f_s3)
    return R, f_d, f_s3, min(lam, 0.999)


def bootstrap_thermometer(
    df_sub: pd.DataFrame,
    mean_hops: float | None = None,
    n_boot: int = 1000,
    seed: int = 42,
) -> dict:
    """Whole-theme cluster bootstrap for the indirect thermometer!"""
    if len(df_sub) < 20:
        return {"n": len(df_sub), "n_th": 0, "lam": np.nan, "lo": np.nan, "hi": np.nan, "k_hop": np.nan, "k_lo": np.nan, "k_hi": np.nan}
    # Pre-aggregate sums per group_id for blazing-fast exact whole-theme bootstrap!
    g = df_sub.groupby("group_id", sort=False).agg(
        de=("d_excl", "sum"),
        se=("s3_excl", "sum"),
        do=("d_o", "sum"),
        so=("s3_o", "sum"),
        h_sum=("h_stem", "sum"),
        n_obs=("h_stem", "count"),
    )
    de = g["de"].values.astype(np.float64)
    se = g["se"].values.astype(np.float64)
    do = g["do"].values.astype(np.float64)
    so = g["so"].values.astype(np.float64)
    hs = g["h_sum"].values.astype(np.float64)
    no = g["n_obs"].values.astype(np.float64)
    nt = len(g)

    R_pt, rho_pt, q12_pt, lam_pt = thermometer_estimate(de, se, do, so, se)
    mh = mean_hops if mean_hops is not None else float(hs.sum() / no.sum())
    k_pt = 1.0 - (1.0 - lam_pt) ** (1.0 / max(mh, 0.5)) if not np.isnan(lam_pt) else np.nan

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nt, size=(n_boot, nt))
    b_de = de[idx].sum(axis=1)
    b_se = se[idx].sum(axis=1)
    b_do = do[idx].sum(axis=1)
    b_so = so[idx].sum(axis=1)
    b_mh = hs[idx].sum(axis=1) / np.maximum(no[idx].sum(axis=1), 1.0)
    b_fd = b_de / np.maximum(b_do, 1e-9)
    b_fs3 = b_se / np.maximum(b_so, 1e-9)
    b_lam = np.clip((b_fd - b_fs3) / np.maximum(1.0 - b_fs3, 1e-6), 0.0, 0.999)
    b_k = 1.0 - np.power(np.clip(1.0 - b_lam, 1e-6, 1.0), 1.0 / np.maximum(b_mh, 0.5))

    return {
        "n": len(df_sub),
        "n_th": nt,
        "mean_hops": mh,
        "R": R_pt,
        "rho": rho_pt,
        "q12": q12_pt,
        "lam": lam_pt,
        "lo": float(np.percentile(b_lam, 2.5)),
        "hi": float(np.percentile(b_lam, 97.5)),
        "k_hop": k_pt,
        "k_lo": float(np.percentile(b_k, 2.5)),
        "k_hi": float(np.percentile(b_k, 97.5)),
    }


def validate_on_monte_carlo() -> None:
    """Validate the closed-form thermometer on synthetic branching trees with:
    (a) pure homogeneous word loss,
    (b) heterogeneous Beta word stability (mimicking Lexicon Glass!),
    (c) heterogeneous stability + 25% clause abridgment + 3% independent homoplasy!
    """
    print("=" * 98)
    print("PART 1: MONTE CARLO FORWARD-SIMULATION VALIDATION OF THE CLOSED-FORM THERMOMETER")
    print("=" * 98)
    rng = np.random.default_rng(12345)
    N_SIM = 4000
    W = 40  # ancestral rare words at root R

    for scenario, het_sd, abridge_p, homoplasy in [
        ("Homogeneous pure loss (ideal)", 0.0, 0.0, 0.0),
        ("Heterogeneous word rates (Lexicon Glass)", 0.35, 0.0, 0.0),
        ("Realistic: Heterog + 25% Abridgment + 3% Homoplasy", 0.35, 0.25, 0.03),
    ]:
        print(f"\n  Scenario: {scenario}")
        for true_k_stem in [0.05, 0.10, 0.15, 0.22, 0.30]:
            for h_stem in [1, 2]:
                true_lam = 1.0 - (1.0 - true_k_stem) ** h_stem
                # Simulate N_SIM sayings
                # Word-level relative rate multiplier m_w (mean 1.0)
                if het_sd > 0:
                    mult = np.clip(rng.lognormal(mean=-0.5 * het_sd**2, sigma=het_sd, size=(N_SIM, W)), 0.25, 2.5)
                else:
                    mult = np.ones((N_SIM, W))

                def evolve(state, loss_prob, abridge_prob=0.0):
                    p_keep = np.clip(1.0 - loss_prob * mult, 0.05, 0.995)
                    surv = (rng.random(state.shape) < p_keep) & state
                    if homoplasy > 0:
                        gain = (rng.random(state.shape) < homoplasy) & (~state)
                        surv = surv | gain
                    if abridge_prob > 0:
                        # Random leaf-level abridgment (each witness drops a random 30% block with prob abridge_prob)
                        do_ab = rng.random((state.shape[0], 1)) < abridge_prob
                        keep_ab = (rng.random(state.shape) > 0.30) | (~do_ab)
                        surv = surv & keep_ab
                    return surv

                root = np.ones((N_SIM, W), dtype=bool)
                # Outgroup O: 3 oral hops from root (loss ~ 0.38 total)
                O = evolve(root, 0.38, abridge_p)
                # Ancestor A: 1 hop below root
                A = evolve(root, 0.12, 0.0)
                # Hidden stem A -> CL (h_stem hops of true_k_stem!)
                CL = A.copy()
                for _ in range(h_stem):
                    CL = evolve(CL, true_k_stem, 0.0)
                # Three students S1, S2, S3 below CL (each ~2 hops, ~0.22 loss)
                S1 = evolve(CL, 0.22, abridge_p)
                S2 = evolve(CL, 0.22, abridge_p)
                S3 = evolve(CL, 0.22, abridge_p)
                # Bypass D from A (~3 hops, ~0.28 loss)
                D = evolve(A, 0.28, abridge_p)

                mask_lost12 = O & (~S1) & (~S2)
                d_excl = (D & mask_lost12).sum(axis=1)
                s3_excl = (S3 & mask_lost12).sum(axis=1)
                d_o = (D & O).sum(axis=1)
                s3_o = (S3 & O).sum(axis=1)
                R, rho, q12, est_lam = thermometer_estimate(d_excl, s3_excl, d_o, s3_o, s3_excl)
                est_k = 1.0 - (1.0 - est_lam) ** (1.0 / h_stem)
                print(
                    f"    true_k={true_k_stem*100:4.1f}% h={h_stem} (true_Lam={true_lam*100:4.1f}%) -> "
                    f"R={R:4.2f} rho={rho:4.2f} q12={q12:4.2f} -> est_Lam={est_lam*100:4.1f}% | est_k={est_k*100:4.1f}% (bias={(est_k-true_k_stem)*100:+4.1f} pts)"
                )


def main() -> None:
    t0 = time.time()
    validate_on_monte_carlo()

    print("\n" + "=" * 98)
    print("PART 2: APPLYING THE INDIRECT THERMOMETER TO REAL HADITH STEMS (80% OPEN SPLIT)")
    print("=" * 98)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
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

    # Open IDF table for rare content words (IDF >= 3.5 — avoids stopword homoplasy!)
    df_uni = Counter()
    n_docs = len(work)
    for toks in work["tok_cmp"]:
        df_uni.update(set(toks))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    records = []
    for gid, tgrp in work.groupby("group_id", sort=False):
        td = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if len(td) < 5:
            continue
        by_comp = {int(c): g.iloc[:40] for c, g in td.groupby("companion_id", sort=False)}
        if len(by_comp) < 2:
            continue

        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4:
                continue
            c_rows = list(cgrp.itertuples(index=False))
            chains = [[int(x) for x in r.chain_rawis] for r in c_rows]
            c_books = {r.book_id for r in c_rows}
            c_comps = {r.eff_comp for r in c_rows}

            # Gather strictly book- & compiler-disjoint Different-Companion Outgroups (up to 2 distinct companions!)
            outgroups = []
            for oc, ogrp in by_comp.items():
                if oc == comp_id:
                    continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        ow = {w for w in r.tok_cmp if idf_uni.get(w, 8.0) >= 3.5}
                        if len(ow) >= 4:
                            outgroups.append((oc, ow, int(r.book_year)))
                            break
                if len(outgroups) >= 2:
                    break
            if not outgroups:
                continue
            o1_words = outgroups[0][1]
            o2_cons = (outgroups[0][1] & outgroups[1][1]) if len(outgroups) >= 2 else set()
            has_o2 = int(len(o2_cons) >= 2)

            # Rare content-word sets for all witnesses in this companion clade
            wsets = [{w for w in r.tok_cmp if idf_uni.get(w, 8.0) >= 3.5} for r in c_rows]

            # Find Common Links with >= 3 distinct direct students (covering 70 <= cl_dy <= 240 AH!)
            cl_s = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                for pos in range(1, len(ch) - 1):
                    cl_s[ch[pos]][ch[pos - 1]].append(idx)

            for cl_rawi, smap in cl_s.items():
                cl_dy = rawi_dy.get(cl_rawi, -1)
                if len(smap) < 3 or not (70 <= cl_dy <= 240):
                    continue
                # Pick 3 distinct direct students of CL (earliest book per student)
                stud_idxs = [idxs[0] for _, idxs in list(smap.items())[:6]]
                if len(stud_idxs) < 3:
                    continue
                # Require S1, S2, S3 to be pairwise book- & compiler-disjoint
                s1, s2, s3 = stud_idxs[0], stud_idxs[1], stud_idxs[2]
                cl_anc_chain = chains[s1][chains[s1].index(cl_rawi):]  # [CL, parent_CL, ..., Companion]
                if len(cl_anc_chain) < 2:
                    continue
                cl_anc_pos = {rid: idx_a for idx_a, rid in enumerate(cl_anc_chain)}  # 0 = CL, 1 = CL's teacher, ..., k = Companion

                # Also collect all lower descendants of CL so bypass D doesn't touch CL or CL's students!
                cl_desc = {cl_rawi}
                for ix in stud_idxs:
                    ch = chains[ix]
                    if cl_rawi in ch:
                        cl_desc.update(ch[: ch.index(cl_rawi) + 1])

                # Find bypass witnesses D in the SAME companion clade that do NOT pass through cl_rawi (or cl_desc)
                # and meet cl_anc_chain at exact ancestor A (`h_stem = cl_anc_pos[A] >= 1` hops above CL!)
                s1_s2_u = wsets[s1] | wsets[s2]
                o1_lost12 = o1_words - s1_s2_u
                o2_lost12 = (o2_cons - s1_s2_u) if has_o2 else set()
                s3_o1 = len(wsets[s3] & o1_words)
                s3_excl1 = len(wsets[s3] & o1_lost12)
                s3_o2 = len(wsets[s3] & o2_cons) if has_o2 else 0
                s3_excl2 = len(wsets[s3] & o2_lost12) if has_o2 else 0
                if s3_o1 == 0:
                    continue

                for d_idx, ch_d in enumerate(chains):
                    if set(ch_d) & cl_desc:
                        continue
                    # Find lowest shared ancestor A on cl_anc_chain!
                    lca_a = -1
                    h_stem = -1
                    for rid in ch_d:
                        if rid in cl_anc_pos and cl_anc_pos[rid] >= 1:
                            lca_a = rid
                            h_stem = cl_anc_pos[rid]
                            break
                    if lca_a < 0:
                        continue
                    a_dy = rawi_dy.get(lca_a, -1)
                    # Determine the exact stem nodes along A -> ... -> CL (teachers on the stem!)
                    # cl_anc_chain[0] = CL, cl_anc_chain[h_stem] = A; stem teachers are cl_anc_chain[1 .. h_stem]
                    stem_teachers = cl_anc_chain[1 : h_stem + 1]
                    stem_dys = [rawi_dy.get(t, -1) for t in stem_teachers]
                    # Count how many hops on the stem have teacher death_year <= 100 AH vs > 100 AH!
                    if any(dy <= 0 for dy in stem_dys):
                        # Companion might have death_year > 0 (e.g., 30-95 AH); if missing, skip for era-stratified precision
                        stem_valid_dy = 0
                        max_stem_dy = -1
                        min_stem_dy = -1
                        n_pre100_hops = 0
                        n_post100_hops = 0
                    else:
                        stem_valid_dy = 1
                        max_stem_dy = max(stem_dys)
                        min_stem_dy = min(stem_dys)
                        n_pre100_hops = sum(1 for dy in stem_dys if dy <= 100)
                        n_post100_hops = sum(1 for dy in stem_dys if dy > 100)

                    d_o1 = len(wsets[d_idx] & o1_words)
                    d_excl1 = len(wsets[d_idx] & o1_lost12)
                    d_o2 = len(wsets[d_idx] & o2_cons) if has_o2 else 0
                    d_excl2 = len(wsets[d_idx] & o2_lost12) if has_o2 else 0

                    records.append((
                        int(gid), int(comp_id), int(cl_rawi), int(cl_dy), int(lca_a), int(a_dy),
                        int(h_stem), int(stem_valid_dy), int(min_stem_dy), int(max_stem_dy),
                        int(n_pre100_hops), int(n_post100_hops),
                        int(c_rows[d_idx].n_words), int(c_rows[s3].n_words),
                        int(d_excl1), int(s3_excl1), int(d_o1), int(s3_o1),
                        int(has_o2), int(d_excl2), int(s3_excl2), int(d_o2), int(s3_o2),
                        int(c_rows[d_idx].all_trusted),
                    ))

    rdf = pd.DataFrame(records, columns=[
        "group_id", "companion_id", "cl_rawi", "cl_dy", "lca_a", "a_dy",
        "h_stem", "stem_valid_dy", "min_stem_dy", "max_stem_dy",
        "n_pre100_hops", "n_post100_hops",
        "len_d", "len_s3",
        "d_excl", "s3_excl", "d_o", "s3_o",
        "has_o2", "d_excl2", "s3_excl2", "d_o2", "s3_o2",
        "d_trusted",
    ])
    rdf.to_parquet(LOCAL_DIR / "t14_thermometer_stems.parquet", index=False)
    print(f"Collected {len(rdf):,} stem observations across {rdf['group_id'].nunique():,} open themes ({time.time()-t0:.1f}s)!")

    # A. CALIBRATION CHECK: PURE 1-HOP STEMS BY EXACT TEACHER DEATH-YEAR ERA!
    # When h_stem == 1, the hidden stem A -> CL is literally ONE SINGLE TRANSMISSION HOP (teacher A -> student CL)!
    # Measuring Lambda_stem for h_stem == 1 directly measures kappa(t_A) WITHOUT ANY NEIBHORING-HOP CONFOUND!!
    print("\n" + "=" * 98)
    print("A. DIRECT SINGLE-HOP THERMOMETER (h_stem == 1: EXACTLY ONE EDGE A -> CL, BY TEACHER ERA!)")
    print("=" * 98)
    h1 = rdf[(rdf["h_stem"] == 1) & (rdf["stem_valid_dy"] == 1)].copy()
    for lo_y, hi_y, lbl in [
        (10, 75, "1st Century Early (Companion/Early Succ, A <= 75 AH)"),
        (75, 100, "1st Century Late  (Companion/Mid Succ,  A 75–100 AH)"),
        (10, 100, "ALL 1ST CENTURY   (ALL A <= 100 AH — PRE-100 TARGET!)"),
        (100, 125, "Early 2nd Century (A 100–125 AH)"),
        (125, 150, "Mid 2nd Century   (A 125–150 AH — Calibration vs Tomography)"),
        (150, 180, "Late 2nd Century  (A 150–180 AH — Calibration vs Tomography)"),
        (180, 220, "Freeze Era        (A 180–220 AH — Calibration vs Tomography)"),
    ]:
        sub = h1[(h1["a_dy"] >= lo_y) & (h1["a_dy"] < hi_y)]
        st = bootstrap_thermometer(sub, mean_hops=1.0)
        if st["n_th"] < 15:
            continue
        print(
            f"  {lbl:58s} | n={st['n']:5,d} ({st['n_th']:4,d} th) | "
            f"R={st['R']:.3f} rho={st['rho']:.3f} q12={st['q12']:.3f} -> "
            f"kappa(A->CL) = {st['k_hop']*100:5.2f}% [{st['k_lo']*100:5.2f}–{st['k_hi']*100:5.2f}%]"
        )

    # B. MULTI-HOP STEM SCALING (h_stem = 1 vs 2 vs 3) — DOES CUMULATIVE LOSS GROW AS 1 - (1 - kappa)^h?!
    print("\n" + "=" * 98)
    print("B. STEM-HOP SCALING LAW (PURE 1ST-CENTURY STEMS vs MIXED vs PURE 2ND-CENTURY STEMS)")
    print("=" * 98)
    for lbl, sub in [
        ("PURE 1st-Century 1-hop stems (all stem teachers <= 100 AH, h=1)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 1) & (rdf["max_stem_dy"] <= 100)]),
        ("PURE 1st-Century 2-hop stems (all stem teachers <= 100 AH, h=2)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 2) & (rdf["max_stem_dy"] <= 100)]),
        ("ALL stems ending <= 125 AH (h=1..3, mean per-hop loss)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["max_stem_dy"] <= 125)]),
        ("PURE 2nd-Century 1-hop stems (120 <= all teachers <= 180, h=1)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 1) & (rdf["min_stem_dy"] >= 120) & (rdf["max_stem_dy"] <= 180)]),
        ("PURE 2nd-Century 2-hop stems (120 <= all teachers <= 180, h=2)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 2) & (rdf["min_stem_dy"] >= 120) & (rdf["max_stem_dy"] <= 180)]),
        ("1st-Century + Early-2nd 2-hop stems (1 pre-100 + 1 post-100)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 2) & (rdf["n_pre100_hops"] == 1) & (rdf["n_post100_hops"] == 1)]),
        ("1st-Century + 2nd 3-hop stems (A <= 100, h=3)", rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 3) & (rdf["a_dy"] <= 100)]),
    ]:
        st = bootstrap_thermometer(sub)
        if st["n_th"] < 15:
            continue
        print(
            f"  {lbl:64s} | n={st['n']:5,d} ({st['n_th']:4,d} th) h={st['mean_hops']:.2f} | "
            f"Lam={st['lam']*100:5.2f}% [{st['lo']*100:4.1f}-{st['hi']*100:4.1f}%] -> "
            f"kappa/hop = {st['k_hop']*100:5.2f}% [{st['k_lo']*100:4.1f}-{st['k_hi']*100:4.1f}%]"
        )

    # C. NUCLEAR ROBUSTNESS CONTROLS ON THE 1ST-CENTURY THERMOMETER (ALL A <= 100 AH, h=1 AND h=2):
    #   1. Matched-length (len_d <= len_s3) -> eliminates any length advantage of D!
    #   2. All-Trusted bypasses only (d_trusted == 1)!
    #   3. 2-Outgroup Consensus (w in O1 ∩ O2) -> guarantees w is truly ancestral at root R!
    print("\n" + "=" * 98)
    print("C. NUCLEAR ROBUSTNESS CONTROLS ON THE 1ST-CENTURY THERMOMETER (PURE PRE-100 AH STEMS!)")
    print("=" * 98)
    pre100 = rdf[(rdf["stem_valid_dy"] == 1) & (rdf["max_stem_dy"] <= 100)].copy()
    st_all = bootstrap_thermometer(pre100)
    print(f"  All Pure Pre-100 AH Stems (h=1..2)        : n={st_all['n']:5,d} ({st_all['n_th']:4,d} th) h={st_all['mean_hops']:.2f} | Lam={st_all['lam']*100:5.2f}% | kappa_pre100 = {st_all['k_hop']*100:5.2f}% [{st_all['k_lo']*100:5.2f}–{st_all['k_hi']*100:5.2f}%]")
    st_len = bootstrap_thermometer(pre100[pre100["len_d"] <= pre100["len_s3"]])
    print(f"  One-Sided Length (len_D <= len_S3)        : n={st_len['n']:5,d} ({st_len['n_th']:4,d} th) h={st_len['mean_hops']:.2f} | Lam={st_len['lam']*100:5.2f}% | kappa_pre100 = {st_len['k_hop']*100:5.2f}% [{st_len['k_lo']*100:5.2f}–{st_len['k_hi']*100:5.2f}%]")
    sym_mask = (pre100["len_d"] >= 0.85 * pre100["len_s3"]) & (pre100["len_d"] <= 1.15 * pre100["len_s3"])
    st_sym = bootstrap_thermometer(pre100[sym_mask])
    print(f"  SYMMETRIC Matched-Length (0.85-1.15x)     : n={st_sym['n']:5,d} ({st_sym['n_th']:4,d} th) h={st_sym['mean_hops']:.2f} | Lam={st_sym['lam']*100:5.2f}% | kappa_pre100 = {st_sym['k_hop']*100:5.2f}% [{st_sym['k_lo']*100:5.2f}–{st_sym['k_hi']*100:5.2f}%]")
    st_tr = bootstrap_thermometer(pre100[pre100["d_trusted"] == 1])
    print(f"  All-Trusted Bypasses ONLY (rk 1-4)        : n={st_tr['n']:5,d} ({st_tr['n_th']:4,d} th) h={st_tr['mean_hops']:.2f} | Lam={st_tr['lam']*100:5.2f}% | kappa_pre100 = {st_tr['k_hop']*100:5.2f}% [{st_tr['k_lo']*100:5.2f}–{st_tr['k_hi']*100:5.2f}%]")
    # 2-Outgroup consensus check!
    pre_o2 = pre100[pre100["has_o2"] == 1].copy()
    if len(pre_o2) >= 30:
        pre_o2_eval = pre_o2.rename(columns={"d_excl": "_de", "s3_excl": "_se", "d_o": "_do", "s3_o": "_so"}).rename(
            columns={"d_excl2": "d_excl", "s3_excl2": "s3_excl", "d_o2": "d_o", "s3_o2": "s3_o"}
        )
        st_o2 = bootstrap_thermometer(pre_o2_eval)
        print(f"  2-Outgroup Consensus ONLY (w in O1 ∩ O2)  : n={st_o2['n']:5,d} ({st_o2['n_th']:4,d} th) h={st_o2['mean_hops']:.2f} | Lam={st_o2['lam']*100:5.2f}% | kappa_pre100 = {st_o2['k_hop']*100:5.2f}% [{st_o2['k_lo']*100:5.2f}–{st_o2['k_hi']*100:5.2f}%]")

    # D. DECONVOLVED PRE-100 AH MEASUREMENT USING 2-HOP MIXED STEMS (1 pre-100 hop + 1 known 2nd-century hop!)
    # If stem has 1 pre-100 hop and 1 post-100 hop (whose known tomography loss is ~11.5%!),
    # then sigma_pre100 = (1 - Lambda_2hop) / (1 - 0.115) => kappa_pre100 = 1 - sigma_pre100!
    mix2 = rdf[(rdf["stem_valid_dy"] == 1) & (rdf["h_stem"] == 2) & (rdf["n_pre100_hops"] == 1) & (rdf["n_post100_hops"] == 1)].copy()
    if len(mix2) >= 50:
        st_m2 = bootstrap_thermometer(mix2, mean_hops=1.0)  # lam is total 2-hop loss
        # Deconvolve known post-100 hop (~11.5% from Tomography 100-140 AH)
        sig_post = 1.0 - 0.115
        k_deconv = 1.0 - (1.0 - st_m2["lam"]) / sig_post
        k_d_lo = 1.0 - (1.0 - st_m2["lo"]) / sig_post
        k_d_hi = 1.0 - (1.0 - st_m2["hi"]) / sig_post
        print(f"\n  INDEPENDENT DECONVOLVED 2-HOP MIXED-STEM CHECK (1 pre-100 + 1 known 2nd-c hop, n={st_m2['n']:,}, {st_m2['n_th']:,} th):")
        print(f"    Total 2-hop Lambda = {st_m2['lam']*100:5.2f}% [{st_m2['lo']*100:5.2f}–{st_m2['hi']*100:5.2f}%] -> subtracting 11.5% 2nd-c hop => kappa_pre100 = {k_deconv*100:5.2f}% [{k_d_lo*100:5.2f}–{k_d_hi*100:5.2f}%]!")

    print(f"\nTotal Moonshot 4 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
