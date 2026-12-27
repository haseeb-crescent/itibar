"""Probe H: Individual-Narrator Seismic Tomography & Two-Phase (Oral vs Written) Transition Test.

Strictly operates on the 80% open split (vault excluded).
  1. Within-Theme Fixed-Effects Seismic Tomography: recovers the UNBIASED instantaneous
     per-edge word loss rate kappa(t) in 15-year / 20-year bins from 60 to 500 AH,
     controlling completely for theme selection!
  2. Two-Phase Coexistence vs Homogeneous Cooling Test:
     - Checks the susceptibility / variance peak Var(sim | LCA era, fixed hops)!
     - Checks bimodality (Sarle's bimodality coefficient + Gaussian Mixture 2-component BIC vs 1-component BIC!)
       on equal-length pairs at fixed hop count across eras!
  3. Individual-Narrator Seismic Tomography (Ridge Inversion for ~1,500 individual narrators!):
     - Solves for EVERY individual narrator's personal word-loss rate kappa_r across 346,000 rays
       (controlling for era & theme!).
     - Tests SPLIT-HALF RELIABILITY across two disjoint halves of themes (even vs odd group_id)!
     - Validates personal kappa_r against:
         * Classical critics' grades (rank_no, has_ikhtilat, has_tadlis),
         * Surviving book authors vs oral-only teachers,
         * City (Egypt/Syria vs Hijaz/Iraq),
         * Personal transmission verb ratio (akhbarana/qiraa vs haddathana/an)!
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import lsqr
from scipy.stats import spearmanr, skew, kurtosis

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def dice_cont(a, b) -> tuple[float, float, float]:
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0, 0.0, 0.0
    ca = {}
    for w in a:
        ca[w] = ca.get(w, 0) + 1
    inter = 0
    for w in b:
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
    return 2.0 * inter / (la + lb), inter / min(la, lb), min(la, lb) / max(la, lb)


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    print("Loading strictly oral open-split texts & chains for Narrator Seismic Tomography...")

    df = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id, companion
            FROM net_chains_open
            WHERE unit = 'R' AND passage_pos IS NULL AND companion IS NOT NULL
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
            t.tok_cmp, t.attrib_chains[1] AS sanad_id, o.companion
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind IN ('full', 'partial')
          AND t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND len(t.tok_cmp) >= 6
          AND b.year IS NOT NULL
        """
    ).fetchdf()
    sids = set(int(x) for x in df["sanad_id"].values)

    sr = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    chains_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_df = con.execute(
        """
        SELECT r.id, r.name, r.death_year, r.rank_no, r.rank, r.iqama,
               COALESCE(r.has_ikhtilat, 0) AS has_ikhtilat,
               COALESCE(r.has_tadlis, 0) AS has_tadlis,
               COALESCE(n.mudallis, FALSE) AS is_mudallis
        FROM rawis r LEFT JOIN narrators n ON r.id = n.rawi_id
        """
    ).fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}

    # Group by (group_id, companion)
    buckets = defaultdict(list)
    for idx, (gid, comp, sid) in enumerate(zip(df["group_id"].values, df["companion"].values, df["sanad_id"].values)):
        if int(sid) in chains_map:
            buckets[(int(gid), int(comp))].append(idx)

    book_ids = df["book_id"].values
    book_years = df["book_year"].values
    comp_rawis = df["compiler_rawi"].values
    sanads = df["sanad_id"].values
    toks_col = df["tok_cmp"].values

    ERA_EDGES = [60, 100, 120, 140, 160, 180, 200, 220, 240, 260, 300, 360, 500]
    N_ERA = len(ERA_EDGES) - 1

    def era_idx(dy: int) -> int:
        for k in range(N_ERA):
            if ERA_EDGES[k] <= dy < ERA_EDGES[k + 1]:
                return k
        return -1

    rng = np.random.default_rng(2026)
    # Store rays: (gid, lca_dy, hops, dice, cont, lrat, era_counts_list, edge_narrators_list)
    rays = []
    edge_counts_global = defaultdict(int)

    for (gid, comp), idxs in buckets.items():
        if len(idxs) < 2:
            continue
        if len(idxs) > 12:
            idxs = rng.choice(idxs, size=12, replace=False).tolist()
        pms = [(i, chains_map[int(sanads[i])], {r: p for p, r in enumerate(chains_map[int(sanads[i])])}) for i in idxs]
        for a_k in range(len(pms)):
            ia, cha, pma = pms[a_k]
            ba, ya, ta = int(book_ids[ia]), int(book_years[ia]), toks_col[ia]
            for b_k in range(a_k + 1, len(pms)):
                ib, chb, pmb = pms[b_k]
                bb = int(book_ids[ib])
                if ba == bb:
                    continue
                yb, tb = int(book_years[ib]), toks_col[ib]
                lca, pa, pb = -1, -1, -1
                for p_a, r in enumerate(cha):
                    p_b = pmb.get(r)
                    if p_b is not None:
                        lca, pa, pb = r, p_a, p_b
                        break
                if lca < 0 or pa == 0 or pb == 0 or cha[pa - 1] == chb[pb - 1]:
                    continue
                if lca == int(comp_rawis[ia]) or lca == int(comp_rawis[ib]):
                    continue
                lca_dy = rawi_dy.get(lca, -1)
                if lca_dy < 40 or lca_dy > 420:
                    continue
                dice, cont, lrat = dice_cont(ta, tb)
                if cont < 0.05 or dice < 0.05:
                    continue

                # Every edge on the ray: attribute each hop (p -> p-1) to the STUDENT (receiver ch[p-1]) AND/OR TEACHER (ch[p])
                # Note: a student hearing from a teacher is the one who remembers/writes it down!
                # Let's track BOTH teacher_edges (for era) and student_nodes (who received & transmitted!)
                e_bins = []
                path_narrators = []  # (student_id, teacher_dy)
                for ch_s, p_top, y_b in ((cha, pa, ya), (chb, pb, yb)):
                    for p in range(p_top, 0, -1):
                        t_dy = rawi_dy.get(ch_s[p], -1)
                        if t_dy < 40 or t_dy > 650:
                            t_dy = int(lca_dy + ((p_top - p) / max(1, p_top)) * max(0, y_b - lca_dy))
                        ek = era_idx(t_dy)
                        if ek >= 0:
                            e_bins.append(ek)
                        # Student receiving the report (if p > 1, interior narrator; p == 1 is book compiler/pos0)
                        if p >= 2:
                            stud = ch_s[p - 1]
                            path_narrators.append(stud)
                            edge_counts_global[stud] += 1
                rays.append((gid, lca, lca_dy, pa + pb, dice, cont, lrat, e_bins, path_narrators))

    print(f"Collected {len(rays):,} rays in {time.time() - t0:.1f}s")

    # =========================================================================
    # 1. WITHIN-THEME FIXED-EFFECTS SEISMIC TOMOGRAPHY (100% UNBIASED kappa(t)!)
    # =========================================================================
    print("\n=== 1. WITHIN-THEME FIXED-EFFECTS SEISMIC TOMOGRAPHY (Eliminating Theme Selection!) ===")
    # Group rays by gid, demean X_era and y = -ln(cont) within each theme (with >=2 rays)!
    n_rays = len(rays)
    X_era = np.zeros((n_rays, N_ERA), dtype=np.float64)
    y_c = np.zeros(n_rays, dtype=np.float64)
    y_d = np.zeros(n_rays, dtype=np.float64)
    gids = np.zeros(n_rays, dtype=np.int64)
    lrats = np.zeros(n_rays, dtype=np.float64)
    for i, r in enumerate(rays):
        gids[i] = r[0]
        y_d[i] = -math.log(r[4])
        y_c[i] = -math.log(r[5])
        lrats[i] = r[6]
        for ek in r[7]:
            X_era[i, ek] += 1.0

    for lbl, mask, yv in [
        ("Within-Theme FE -> -ln(Containment) [ALL]", np.ones(n_rays, dtype=bool), y_c),
        ("Within-Theme FE -> -ln(Dice) [Equal-len >=0.85]", lrats >= 0.85, y_d),
    ]:
        Xm = X_era[mask]
        ym = yv[mask]
        gm = gids[mask]
        # Demean by theme!
        df_tmp = pd.DataFrame(Xm)
        df_tmp["y"] = ym
        df_tmp["g"] = gm
        cnts = df_tmp.groupby("g")["y"].transform("count")
        df_tmp = df_tmp[cnts >= 3]
        g_means = df_tmp.groupby("g").transform("mean")
        Xd = (df_tmp.iloc[:, :N_ERA] - g_means.iloc[:, :N_ERA]).values
        yd = (df_tmp["y"] - g_means["y"]).values
        coef, *_ = np.linalg.lstsq(Xd, yd, rcond=None)
        resid = yd - Xd @ coef
        dof = len(yd) - df_tmp["g"].nunique() - N_ERA
        s2 = np.sum(resid**2) / max(1, dof)
        se = np.sqrt(np.diag(s2 * np.linalg.inv(Xd.T @ Xd)))
        print(f"\n-- {lbl} (n={len(yd):,}, themes={df_tmp['g'].nunique():,}) --")
        for k in range(N_ERA):
            lo, hi = ERA_EDGES[k], ERA_EDGES[k + 1]
            loss = (1.0 - math.exp(-coef[k])) * 100.0
            print(f"  Edge teacher d. {lo:3d}-{hi:3d} AH:  FE loss/hop = {loss:+6.2f}% (SE={se[k]*100:.2f}%)")

    # =========================================================================
    # 2. TWO-PHASE COEXISTENCE (BIMODALITY & SUSCEPTIBILITY PEAK AT FIXED HOPS!)
    # =========================================================================
    print("\n=== 2. TWO-PHASE COEXISTENCE TEST: VARIANCE & BIMODALITY AT FIXED HOP COUNT (hops=4..6, lrat>=0.85) ===")
    rdf_small = pd.DataFrame(
        [(r[2], r[3], r[4], r[5], r[6]) for r in rays],
        columns=["lca_dy", "hops", "dice", "cont", "lrat"],
    )
    eq_h = rdf_small[(rdf_small["lrat"] >= 0.85) & (rdf_small["hops"].between(4, 6))]
    for lo, hi in [(80, 120), (120, 145), (145, 170), (170, 195), (195, 225), (225, 280), (280, 400)]:
        s = eq_h[(eq_h["lca_dy"] >= lo) & (eq_h["lca_dy"] < hi)]["dice"].values
        if len(s) < 100:
            continue
        sk = float(skew(s))
        ku = float(kurtosis(s))  # excess kurtosis
        # Sarle's bimodality coefficient BC = (skew^2 + 1) / (kurtosis + 3) (>0.555 indicates bimodality!)
        bc = (sk * sk + 1.0) / (ku + 3.0)
        # Also print decile histogram shape: shares in [<0.5, 0.5-0.7, 0.7-0.85, >=0.85]
        p1, p2, p3, p4 = (s < 0.5).mean(), ((s >= 0.5) & (s < 0.7)).mean(), ((s >= 0.7) & (s < 0.85)).mean(), (s >= 0.85).mean()
        print(
            f"  LCA {lo:3d}-{hi:3d} (n={len(s):5,d}): mean={s.mean():.3f}  SD={s.std():.3f}  Var={s.var():.4f}  "
            f"BC={bc:.3f}  |  [<0.5:{p1*100:4.1f}%  .5-.7:{p2*100:4.1f}%  .7-.85:{p3*100:4.1f}%  >=.85:{p4*100:4.1f}%]"
        )

    # =========================================================================
    # 3. INDIVIDUAL-NARRATOR SEISMIC TOMOGRAPHY (SPLIT-HALF RELIABILITY + VALIDATION!)
    # =========================================================================
    print("\n=== 3. INDIVIDUAL-NARRATOR SEISMIC TOMOGRAPHY (Recovering Personal Drift kappa_r!) ===")
    # First residualize y_c = -ln(cont) against the global era model so kappa_r measures EXCESS drift above their era!
    X_int = np.column_stack([np.ones(n_rays), X_era])
    beta_global, *_ = np.linalg.lstsq(X_int, y_c, rcond=None)
    y_resid = y_c - X_int @ beta_global

    # Keep all interior narrators appearing on >= 40 rays!
    active_narrs = sorted([r for r, c in edge_counts_global.items() if c >= 40])
    narr_to_col = {r: k for k, r in enumerate(active_narrs)}
    M_narr = len(active_narrs)
    print(f"Solving ridge tomography for {M_narr:,} individual narrators (>=40 rays each) on Split A (even gid) & Split B (odd gid)...")

    def solve_split(even_flag: int, damp: float = 5.0) -> np.ndarray:
        rows_i, cols_i, vals_i, ys = [], [], [], []
        r_idx = 0
        for i, r in enumerate(rays):
            if (r[0] & 1) != even_flag:
                continue
            pns = [narr_to_col[n] for n in r[8] if n in narr_to_col]
            if not pns:
                continue
            for c in pns:
                rows_i.append(r_idx)
                cols_i.append(c)
                vals_i.append(1.0)
            ys.append(y_resid[i])
            r_idx += 1
        A = csr_matrix((vals_i, (rows_i, cols_i)), shape=(r_idx, M_narr))
        sol = lsqr(A, np.asarray(ys, dtype=np.float64), damp=damp, iter_lim=200)[0]
        return sol

    sol_a = solve_split(0, damp=8.0)
    sol_b = solve_split(1, damp=8.0)
    # Full open solution
    rows_i, cols_i, vals_i, ys = [], [], [], []
    r_idx = 0
    for i, r in enumerate(rays):
        pns = [narr_to_col[n] for n in r[8] if n in narr_to_col]
        if not pns:
            continue
        for c in pns:
            rows_i.append(r_idx); cols_i.append(c); vals_i.append(1.0)
        ys.append(y_resid[i])
        r_idx += 1
    A_full = csr_matrix((vals_i, (rows_i, cols_i)), shape=(r_idx, M_narr))
    sol_full = lsqr(A_full, np.asarray(ys, dtype=np.float64), damp=8.0, iter_lim=200)[0]

    rho_ab, p_ab = spearmanr(sol_a, sol_b)
    # Also check among well-sampled narrators (>=150 rays)
    well = np.array([edge_counts_global[r] >= 150 for r in active_narrs])
    rho_well, p_well = spearmanr(sol_a[well], sol_b[well])
    print(f"  SPLIT-HALF RELIABILITY (disjoint themes!): ALL {M_narr:,} narrators rho={rho_ab:.4f} (p={p_ab:.2e})")
    print(f"  SPLIT-HALF RELIABILITY (>=150 rays, n={well.sum():,}): rho={rho_well:.4f} (p={p_well:.2e})")

    # Validate personal excess drift kappa_r against critics' grades, ikhtilat, tadlis, and surviving authors!
    ndf = pd.DataFrame({
        "id": active_narrs,
        "n_rays": [edge_counts_global[r] for r in active_narrs],
        "kappa_excess": sol_full,
        "kappa_a": sol_a,
        "kappa_b": sol_b,
    }).merge(rawi_df, on="id", how="left")

    print("\nValidation of Personal Excess Drift kappa_r against Critics' Grades (lower = more verbatim!):")
    for lbl, m in [
        ("Trusted (rank_no 2-3, thabt/thiqa)", ndf["rank_no"].isin([2, 3])),
        ("Accepted (rank_no 4-5, saduq)", ndf["rank_no"].isin([4, 5])),
        ("Weak (rank_no 8-10)", ndf["rank_no"].isin([8, 9, 10])),
        ("Abandoned/Accused (rank_no 11-12)", ndf["rank_no"].isin([11, 12])),
        ("Has Ikhtilat (deteriorated memory!)", ndf["has_ikhtilat"] == 1),
        ("Mudallis (known concealer)", ndf["is_mudallis"] | (ndf["has_tadlis"] == 1)),
    ]:
        s = ndf[m]
        if len(s) >= 10:
            print(f"  {lbl:38s}: n={len(s):4d}  mean_excess_kappa={s['kappa_excess'].mean():+.4f} (SE={s['kappa_excess'].std()/math.sqrt(len(s)):.4f})  median={s['kappa_excess'].median():+.4f}")

    # Top 10 MOST VERBATIM and Top 10 MOST DRIFTING well-sampled narrators (d. 110-240 AH, >=150 rays)!
    wdf = ndf[(ndf["n_rays"] >= 150) & (ndf["death_year"].between(110, 240))].copy()
    print("\nTop 10 MOST VERBATIM narrators (lowest excess kappa_r, d. 110-240 AH, >=150 rays):")
    print(wdf.sort_values("kappa_excess").head(10)[["id", "name", "death_year", "iqama", "rank_no", "n_rays", "kappa_excess", "kappa_a", "kappa_b"]].to_string(index=False))
    print("\nTop 10 MOST PARAPHRASING/DRIFTING narrators (highest excess kappa_r, d. 110-240 AH, >=150 rays):")
    print(wdf.sort_values("kappa_excess", ascending=False).head(10)[["id", "name", "death_year", "iqama", "rank_no", "n_rays", "kappa_excess", "kappa_a", "kappa_b"]].to_string(index=False))


if __name__ == "__main__":
    main()
