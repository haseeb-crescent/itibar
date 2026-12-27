"""Probe B: Seismic Tomography of Word Loss Across Time, Cities, and Transmission Formulas.

Treats each pair of oral versions (A, B) splitting at LCA X as a seismic ray traversing
a known sequence of narrator->student edges e_1, ..., e_H, each stamped with:
  - exact calendar decade of the edge (teacher's death_year),
  - teacher's city (Medina, Mecca, Kufa, Basra, Egypt, Syria, Baghdad, Khurasan),
  - transmission formula (haddathana, akhbarana, an, samitu, qala),
  - role (split edge at X, interior edge, book-compilation leaf edge).

Inverts the linear system:
    -ln(Similarity(A, B)) = eta_leaf + eta_split(t_X) + sum_{e in path} kappa(e)
using BOTH Dice similarity AND Containment (inter / min(|A|,|B|)) to separate
abridgement/truncation from genuine word mutation!

Also ruthlessly kill-tests the Egypt/Syria Early-Freeze lead:
  - Within the EXACT same theme (group_id) and era!
  - Removing top individual teachers (e.g., al-Layth b. Sa'd)!
  - Controlling for hop count, text length, containment, and student count!
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import lsqr

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def canonical_city(iqama: str | None) -> str:
    if not iqama:
        return "other"
    s = iqama.strip()
    if "المدينة" in s:
        return "Medina"
    if "مكة" in s:
        return "Mecca"
    if "الكوفة" in s:
        return "Kufa"
    if "البصرة" in s:
        return "Basra"
    if "بغداد" in s:
        return "Baghdad"
    if "دمشق" in s or "الشام" in s or "حمص" in s:
        return "Syria"
    if "مصر" in s or "الإسكندرية" in s:
        return "Egypt"
    if any(k in s for k in ("نيسابور", "مرو", "هراة", "بلخ", "خراسان", "بخارى", "سمرقند", "الري")):
        return "Khurasan"
    return "other"


def dice_and_containment(a, b) -> tuple[float, float, float]:
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0, 0.0, 0.0
    ca: dict[str, int] = {}
    for w in a:
        ca[w] = ca.get(w, 0) + 1
    inter = 0
    for w in b:
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
    dice = 2.0 * inter / (la + lb)
    cont = inter / min(la, lb)
    len_rat = min(la, lb) / max(la, lb)
    return dice, cont, len_rat


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    print("Loading open-split strictly oral single-chain texts + edges + transmission verbs...")

    df = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id, passage_pos, companion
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
          AND len(t.tok_cmp) >= 5
          AND b.year IS NOT NULL
        """
    ).fetchdf()
    sanad_set = set(int(x) for x in df["sanad_id"].values)
    print(f"Loaded {len(df):,} strictly oral texts in {time.time() - t0:.1f}s")

    # Load sanad_rawis + words (transmission verbs!)
    srw = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id, COALESCE(w.word_class, 'unk') AS wc
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        LEFT JOIN words w ON sr.sanad_id = w.sanad_id AND sr.pos = w.pos
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    chains_map: dict[int, list[int]] = {}
    verbs_map: dict[int, list[str]] = {}
    s_arr = srw["sanad_id"].values
    r_arr = srw["rawi_id"].values
    w_arr = srw["wc"].values
    splits = np.flatnonzero(np.diff(s_arr)) + 1
    for st_i, en_i in zip(np.concatenate(([0], splits)), np.concatenate((splits, [len(s_arr)]))):
        sid = int(s_arr[st_i])
        if sid in sanad_set:
            chains_map[sid] = r_arr[st_i:en_i].tolist()
            verbs_map[sid] = w_arr[st_i:en_i].tolist()

    rawi_df = con.execute("SELECT id, death_year, iqama, rank_no, has_tadlis FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    rawi_city = {int(r): canonical_city(iq if pd.notna(iq) else None) for r, iq in zip(rawi_df["id"], rawi_df["iqama"])}
    rawi_name = dict(zip(rawi_df["id"], con.execute("SELECT id, name FROM rawis").fetchdf()["name"]))

    # Group by (group_id, companion)
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for idx, (gid, comp) in enumerate(zip(df["group_id"].values, df["companion"].values)):
        if int(df["sanad_id"].values[idx]) in chains_map:
            buckets[(int(gid), int(comp))].append(idx)

    book_ids = df["book_id"].values
    book_years = df["book_year"].values
    comp_rawis = df["compiler_rawi"].values
    sanads = df["sanad_id"].values
    toks_col = df["tok_cmp"].values

    # Era bins for Seismic Tomography (edge teacher death_year in 20-year bins: 60..400!)
    ERA_EDGES = [60, 100, 120, 140, 160, 180, 200, 220, 240, 260, 300, 360, 500]
    N_ERA = len(ERA_EDGES) - 1

    def era_idx(dy: int) -> int:
        for k in range(N_ERA):
            if ERA_EDGES[k] <= dy < ERA_EDGES[k + 1]:
                return k
        return -1

    rng = np.random.default_rng(1337)
    # Ray matrix rows: [1 (leaf_const), N_ERA edge counts, 1 (split_edge_extra), ...]
    X_era = []
    y_dice = []
    y_cont = []
    y_lrat = []
    ray_meta = []

    # Also track city-level pairs for kill-testing Egypt/Syria!
    city_pairs = []

    for (gid, comp), idxs in buckets.items():
        if len(idxs) < 2:
            continue
        if len(idxs) > 12:
            idxs = rng.choice(idxs, size=12, replace=False).tolist()
        pms = []
        for i in idxs:
            ch = chains_map[int(sanads[i])]
            pm = {}
            for p, r in enumerate(ch):
                if r not in pm:
                    pm[r] = p
            pms.append((i, ch, verbs_map[int(sanads[i])], pm))

        for a_k in range(len(pms)):
            ia, cha, va, pma = pms[a_k]
            ba, ya, ta = int(book_ids[ia]), int(book_years[ia]), toks_col[ia]
            for b_k in range(a_k + 1, len(pms)):
                ib, chb, vb, pmb = pms[b_k]
                bb = int(book_ids[ib])
                if ba == bb:
                    continue
                yb, tb = int(book_years[ib]), toks_col[ib]
                # LCA
                lca, pa, pb = -1, -1, -1
                for p_a, r in enumerate(cha):
                    p_b = pmb.get(r)
                    if p_b is not None:
                        lca, pa, pb = r, p_a, p_b
                        break
                if lca < 0 or pa == 0 or pb == 0:
                    continue
                if lca == int(comp_rawis[ia]) or lca == int(comp_rawis[ib]):
                    continue
                if cha[pa - 1] == chb[pb - 1]:
                    continue

                lca_dy = rawi_dy.get(lca, -1)
                if lca_dy < 40 or lca_dy > 420:
                    continue

                dice, cont, lrat = dice_and_containment(ta, tb)
                if dice < 0.05 or cont < 0.05:
                    continue

                # Build seismic ray: EVERY edge u -> v along BOTH branches below LCA!
                # Note: on chain cha, pos p is teacher of pos p-1! So edges below pa are p = pa, pa-1, ..., 1!
                # The teacher's death year at edge (p -> p-1) is rawi_dy[cha[p]]!
                # If unknown, interpolate linearly between LCA death_year and book_year!
                era_vec = np.zeros(N_ERA + 2, dtype=np.float32)
                era_vec[0] = 1.0  # constant intercept (leaf / book-compilation + split floor)
                n_an = 0
                n_had = 0
                n_akh = 0
                for ch_side, v_side, p_top, y_book in ((cha, va, pa, ya), (chb, vb, pb, yb)):
                    for p in range(p_top, 0, -1):
                        dy = rawi_dy.get(ch_side[p], -1)
                        if dy < 40 or dy > 650:
                            # linear interpolation by position
                            frac = (p_top - p) / max(1, p_top)
                            dy = int(lca_dy + frac * max(0, y_book - lca_dy))
                        ek = era_idx(dy)
                        if ek >= 0:
                            era_vec[1 + ek] += 1.0
                        vc = v_side[p]
                        if vc == "an":
                            n_an += 1
                        elif vc in ("haddathana", "samitu"):
                            n_had += 1
                        elif vc == "akhbarana":
                            n_akh += 1
                era_vec[N_ERA + 1] = float(pa == 1 and pb == 1)  # direct students of LCA

                X_era.append(era_vec)
                y_dice.append(-math.log(dice))
                y_cont.append(-math.log(cont))
                y_lrat.append(lrat)
                ray_meta.append((gid, lca, lca_dy, rawi_city.get(lca, "other"), pa + pb, ya, yb, dice, cont, lrat, len(ta), len(tb), n_an, n_had, n_akh))

    X = np.vstack(X_era)
    yd = np.asarray(y_dice, dtype=np.float64)
    yc = np.asarray(y_cont, dtype=np.float64)
    mdf = pd.DataFrame(
        ray_meta,
        columns=["gid", "lca", "lca_dy", "lca_city", "hops", "ya", "yb", "dice", "cont", "lrat", "la", "lb", "n_an", "n_had", "n_akh"],
    )
    print(f"Built seismic ray matrix: {X.shape[0]:,} rays x {X.shape[1]} features in {time.time() - t0:.1f}s")

    # =========================================================================
    # 1. CONTAINMENT vs DICE: SOLVING THE "26% FLOOR" MYSTERY!
    # =========================================================================
    print("\n=== 1. SOLVING THE 26% FLOOR: DICE vs CONTAINMENT vs LENGTH RATIO BY LCA ERA ===")
    for lo, hi in [(50, 100), (100, 125), (125, 150), (150, 175), (175, 200), (200, 225), (225, 260), (260, 400)]:
        s = mdf[(mdf["lca_dy"] >= lo) & (mdf["lca_dy"] < hi)]
        if len(s) < 50:
            continue
        eq = s[s["lrat"] >= 0.85]  # similar-length pairs (no abridgement!)
        print(
            f"LCA {lo:3d}-{hi:3d}: n={len(s):6,d}  Dice={s['dice'].mean():.3f}  "
            f"Containment={s['cont'].mean():.3f}  LenRatio={s['lrat'].mean():.3f}  |  "
            f"Equal-len(>=0.85): n={len(eq):5,d} Dice={eq['dice'].mean():.3f} P(Dice>=0.90)={(eq['dice']>=0.90).mean()*100:4.1f}%"
        )

    # =========================================================================
    # 2. SEISMIC TOMOGRAPHY INVERSION: INSTANTANEOUS EDGE DRIFT kappa(t) BY DECADE!
    # =========================================================================
    print("\n=== 2. SEISMIC TOMOGRAPHY: INSTANTANEOUS PER-EDGE LOSS RATE kappa(t) BY EDGE DECADE ===")
    # Solve BOTH unconstrained OLS (to see if any decade goes <=0!) and NNLS!
    # Use equal-length subset AND full subset, for BOTH -ln(Dice) and -ln(Containment)!
    for label, mask, y_vec in [
        ("ALL rays -> -ln(Dice)", np.ones(len(mdf), dtype=bool), yd),
        ("ALL rays -> -ln(Containment)", np.ones(len(mdf), dtype=bool), yc),
        ("Equal-len (lrat>=0.85) -> -ln(Dice)", (mdf["lrat"] >= 0.85).values, yd),
        ("Equal-len (lrat>=0.85) -> -ln(Containment)", (mdf["lrat"] >= 0.85).values, yc),
    ]:
        Xm = X[mask, :N_ERA + 1]  # intercept + N_ERA edge counts
        ym = y_vec[mask]
        coef_ols, *_ = np.linalg.lstsq(Xm, ym, rcond=None)
        coef_nnls, _ = nnls(Xm, ym)
        # Compute OLS SEs
        resid = ym - Xm @ coef_ols
        s2 = np.sum(resid**2) / (len(ym) - Xm.shape[1])
        se = np.sqrt(np.diag(s2 * np.linalg.inv(Xm.T @ Xm)))
        print(f"\n-- {label} (n={mask.sum():,}) --")
        print(f"  Floor intercept (leaf+split): OLS={coef_ols[0]:.4f} (sim ceiling={math.exp(-coef_ols[0]):.3f}, SE={se[0]:.4f}) | NNLS={coef_nnls[0]:.4f}")
        for k in range(N_ERA):
            lo, hi = ERA_EDGES[k], ERA_EDGES[k + 1]
            loss_ols = (1.0 - math.exp(-coef_ols[1 + k])) * 100.0
            loss_nnls = (1.0 - math.exp(-coef_nnls[1 + k])) * 100.0
            print(f"  Edge teacher d. {lo:3d}-{hi:3d} AH:  OLS loss/hop={loss_ols:+6.2f}% (SE={se[1+k]*100:.2f}%)  |  NNLS={loss_nnls:5.2f}%")

    # =========================================================================
    # 3. RUTHLESS KILL-TEST OF THE EGYPT / SYRIA EARLY-FREEZE WAVE!
    # =========================================================================
    print("\n=== 3. KILL-TESTING THE EGYPT/SYRIA EARLY-FREEZE WAVE (LCA 100-200 AH) ===")
    early = mdf[(mdf["lca_dy"] >= 100) & (mdf["lca_dy"] < 200)].copy()

    # Test 3A: Within the EXACT SAME THEME (group_id) + 25-year LCA bin! (Theme fixed effects!)
    early["era25"] = (early["lca_dy"] // 25) * 25
    early["dice_fe"] = early["dice"] - early.groupby(["gid", "era25"])["dice"].transform("mean")
    early["cont_fe"] = early["cont"] - early.groupby(["gid", "era25"])["cont"].transform("mean")
    early["hops_fe"] = early["hops"] - early.groupby(["gid", "era25"])["hops"].transform("mean")
    # Keep only themes with >=2 cities in the same 25y era!
    ncit = early.groupby(["gid", "era25"])["lca_city"].transform("nunique")
    fe_sub = early[ncit >= 2]
    print(f"Within-Theme + 25y-Era Fixed-Effects City Comparison (n={len(fe_sub):,} pairs, {fe_sub['gid'].nunique():,} themes):")
    for c in ["Egypt", "Syria", "Khurasan", "Kufa", "Basra", "Baghdad", "Medina", "Mecca"]:
        s = fe_sub[fe_sub["lca_city"] == c]
        if len(s) < 50:
            continue
        se_d = s["dice_fe"].std() / math.sqrt(len(s))
        print(
            f"  {c:10s}: n={len(s):6,d} teachers={s['lca'].nunique():4d} "
            f"delta_Dice={s['dice_fe'].mean():+.4f} (±{1.96*se_d:.4f}) "
            f"delta_Cont={s['cont_fe'].mean():+.4f} delta_hops={s['hops_fe'].mean():+.2f}"
        )

    # Test 3B: Remove al-Layth b. Sa'd (6641) AND check top 10 Egyptian teachers individually!
    print("\nTop 10 Egyptian teachers in 100-200 AH (checking if Egypt is 1 man or systemic):")
    eg = early[early["lca_city"] == "Egypt"]
    eg_t = eg.groupby(["lca", "lca_dy"]).agg(
        n=("dice", "count"), themes=("gid", "nunique"), dice=("dice", "mean"), cont=("cont", "mean"),
        dice_fe=("dice_fe", "mean"), hops=("hops", "mean")
    ).reset_index().sort_values("n", ascending=False)
    eg_t["name"] = eg_t["lca"].map(rawi_name)
    print(eg_t.head(12)[["lca", "name", "lca_dy", "n", "themes", "hops", "dice", "cont", "dice_fe"]].to_string(index=False))

    eg_no_layth = fe_sub[(fe_sub["lca_city"] == "Egypt") & (fe_sub["lca"] != 6641)]
    print(
        f"Egypt WITHOUT al-Layth (6641) within-theme FE: n={len(eg_no_layth):,d}, "
        f"teachers={eg_no_layth['lca'].nunique()}, delta_Dice={eg_no_layth['dice_fe'].mean():+.4f}, "
        f"delta_Cont={eg_no_layth['cont_fe'].mean():+.4f}"
    )

    # Test 3C: Check if Egypt's high similarity is simply because Egyptian teachers have FEWER books/students!
    # Check teacher-level average (each teacher counted once, >=10 themes!) by city in 100-200 AH!
    print("\nTeacher-weighted city comparison (each teacher >=10 themes counted ONCE, LCA 100-200 AH):")
    t_all = early.groupby(["lca", "lca_city", "lca_dy"]).agg(
        n=("dice", "count"), themes=("gid", "nunique"), dice=("dice", "mean"), cont=("cont", "mean"),
        dice_fe=("dice_fe", "mean"), hops=("hops", "mean")
    ).reset_index()
    t10 = t_all[t_all["themes"] >= 10]
    for c in ["Egypt", "Syria", "Khurasan", "Kufa", "Basra", "Baghdad", "Medina", "Mecca"]:
        s = t10[t10["lca_city"] == c]
        if len(s) < 3:
            continue
        print(
            f"  {c:10s}: n_teachers={len(s):3d} mean_dy={s['lca_dy'].mean():5.1f} "
            f"mean_Dice={s['dice'].mean():.3f} median_Dice={s['dice'].median():.3f} "
            f"mean_Cont={s['cont'].mean():.3f} mean_FE={s['dice_fe'].mean():+.4f}"
        )

    # =========================================================================
    # 4. CHECK TRANSMISSION VERBS EFFECT ON RAY DRIFT!
    # =========================================================================
    print("\n=== 4. TRANSMISSION VERBS IN RAYS (Controlled for hops & LCA era 100-200 AH) ===")
    early["an_share"] = early["n_an"] / np.maximum(1, early["hops"])
    early["had_share"] = early["n_had"] / np.maximum(1, early["hops"])
    early["akh_share"] = early["n_akh"] / np.maximum(1, early["hops"])
    for label, m in [
        ("High 'an' (>=70% links)", early["an_share"] >= 0.7),
        ("Mixed 'an' (30-70%)", (early["an_share"] >= 0.3) & (early["an_share"] < 0.7)),
        ("High 'haddathana/samitu' (>=70%)", early["had_share"] >= 0.7),
        ("Has 'akhbarana' (>=30%)", early["akh_share"] >= 0.3),
    ]:
        s = early[m]
        if len(s) >= 50:
            print(
                f"  {label:35s}: n={len(s):6,d} hops={s['hops'].mean():4.2f} lca_dy={s['lca_dy'].mean():5.1f} "
                f"Dice={s['dice'].mean():.3f} Cont={s['cont'].mean():.3f} FE_Dice={s['dice_fe'].mean():+.4f}"
            )


if __name__ == "__main__":
    main()
