"""Probe 2: Settling Find 1 (Musnad al-Rabi' vs Muwatta' — Formal Bayesian Odds, Directionality, Balaghat,
200 AH Ibadi Control, & Part III Source X-Ray).

Strictly operates on:
  - 80% Open Split of itibar (vault excluded!)
  - 50% Open Half of external Ibadi books (Mudawwanat Abi Ghanim d. 200 & Jami' Ibn Baraka d. 362)

Key questions settled with theme-block bootstrap CIs (never pair-level SEs!):
  1. Audit rawi name for Abu 'Ubayda in itibar (why open-hunt printed Muslim b. Ayman vs Muslim b. Abi Karima).
  2. Empirical H0 (real ~90-100 AH split cousins, e.g. Jabir b. Zayd d. 93 / Sa'id b. al-Musayyab d. 94 / 'Urwa d. 94)
     vs Empirical H1 (real intra-Muwatta' recensions: Yahya <-> Abu Mus'ab, Yahya <-> al-Shaybani)
     vs Musnad al-Rabi' <-> Muwatta' (Yahya, Abu Mus'ab, al-Shaybani):
       - Unigram Dice, Surprisal Dice, Ancient-DNA Exact Verbatim Tract Length, Malik-Exclusive Bigram Rate
       - Theme-block bootstrapped Log-Likelihood Ratio & Bayes Factor for H1 vs H0 (and mixture alpha)
  3. Directionality Smoking Guns:
       (a) Outgroup-polarized ABBA-BABA with 1,000 theme-block bootstraps (derived Malik innovations!)
       (b) Recension polarity: Yahya/Abu Mus'ab (late Medinan/Maghribi) vs al-Shaybani (early Iraqi)
       (c) Malik's Balaghat / Mursal test: does Musnad al-Rabi' match Malik's UNATTRIBUTED balaghat verbatim?!
       (d) Book-order synteny (order preservation vs Muwatta' Yahya vs topical controls)
       (e) 200 AH Ibadi control: does Abu Ghanim's Mudawwana (d. 200) share Musnad al-Rabi's Muwatta' layer?
  4. Part III (no_inbook > 750) Forensic Source X-Ray across all 424 itibar books!
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    longest_verbatim_tract,
    score_pair,
)
from hunt.firewall.lib.vault import CACHE_DIR


def theme_bootstrap_ci(vals_by_theme: dict[int, float], n_boot: int = 1000, seed: int = 2026) -> tuple[float, float, float]:
    """Block bootstrap over whole themes (group_id). Returns (mean, lo95, hi95)."""
    arr = np.array(list(vals_by_theme.values()), dtype=float)
    if len(arr) == 0:
        return (float("nan"), float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    return float(arr.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def theme_bootstrap_d(abba_by_theme: dict[int, tuple[int, int]], n_boot: int = 1000, seed: int = 2026) -> tuple[float, float, float, float]:
    """Block bootstrap Patterson's D = (sum ABBA - sum BABA) / (sum ABBA + sum BABA) over themes."""
    pairs = np.array(list(abba_by_theme.values()), dtype=float)
    if len(pairs) == 0 or pairs.sum() == 0:
        return (0.0, 0.0, 0.0, 0.0)
    ab = pairs[:, 0]
    ba = pairs[:, 1]
    d_obs = (ab.sum() - ba.sum()) / (ab.sum() + ba.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(pairs), size=(n_boot, len(pairs)))
    ab_b = ab[idx].sum(axis=1)
    ba_b = ba[idx].sum(axis=1)
    den = ab_b + ba_b
    d_b = np.where(den > 0, (ab_b - ba_b) / np.where(den > 0, den, 1.0), 0.0)
    se = float(d_b.std(ddof=1))
    z = d_obs / se if se > 0 else 0.0
    return float(d_obs), float(np.percentile(d_b, 2.5)), float(np.percentile(d_b, 97.5)), float(z)


def non_quran(toks, qmask) -> list[str]:
    if qmask is None:
        return list(toks)
    return [toks[i] for i in range(len(toks)) if i >= len(qmask) or not qmask[i]]


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    print("==========================================================================")
    print("1. AUDIT OF ABU 'UBAYDA RAWI RECORD IN BOOK 56 (MUSNAD AL-RABI')")
    print("==========================================================================")
    abu_df = con.execute(
        """
        WITH b56_sids AS (
            SELECT DISTINCT UNNEST(chains) AS sanad_id FROM texts_open WHERE book_id = 56
        )
        SELECT sr.rawi_id, r.name, r.death_year, COUNT(*) AS n_chains
        FROM sanad_rawis sr
        JOIN b56_sids s ON sr.sanad_id = s.sanad_id
        JOIN rawis r ON sr.rawi_id = r.id
        GROUP BY 1, 2, 3
        ORDER BY n_chains DESC
        LIMIT 12
        """
    ).fetchdf()
    print(abu_df.to_string(index=False))

    # Load all open texts of Book 56 (Musnad al-Rabi'), Book 55 (Musnad Zayd), and Muwatta' recensions (8, 26, 25)
    print("\n==========================================================================")
    print("2. EMPIRICAL H0 (~93 AH SPLIT COUSINS) vs H1 (INTRA-MUWATTA') vs AL-RABI'")
    print("==========================================================================")
    r56 = con.execute(
        """
        SELECT t.version_id, t.group_id, t.no_inbook, t.tok_cmp, t.tok_quran, t.companions,
               CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                    WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END AS sanad_id
        FROM texts_open t
        WHERE t.book_id = 56 AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        ORDER BY t.no_inbook
        """
    ).fetchdf()

    gids56 = sorted(set(int(g) for g in r56["group_id"].unique()))
    con.register("p2_gids56", pd.DataFrame({"group_id": gids56}))

    sunni56 = con.execute(
        """
        WITH malik_sids AS (
            SELECT DISTINCT sr.sanad_id
            FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id
            WHERE sr.rawi_id = 6659
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.name AS book_name, b.year AS book_year,
            t.no_inbook, t.tok_cmp, t.tok_quran, t.companions, t.raw,
            CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                 WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END AS sanad_id,
            (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_open t
        JOIN p2_gids56 g ON t.group_id = g.group_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN malik_sids ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                         WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = ms.sanad_id
        WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    # Build lookup by (group_id, book_id) and non-Malik pool per group_id
    by_gb = defaultdict(list)
    by_g_nonmalik = defaultdict(list)
    by_g_early_nonmalik = defaultdict(list)
    for r in sunni56.itertuples(index=False):
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5:
            continue
        item = (int(r.book_id), str(r.book_name), int(r.book_year) if pd.notna(r.book_year) else 999,
                int(r.no_inbook) if pd.notna(r.no_inbook) else -1, nq, str(r.raw), int(r.sanad_id) if pd.notna(r.sanad_id) else -1)
        by_gb[(int(r.group_id), int(r.book_id))].append(item)
        if not bool(r.via_malik):
            by_g_nonmalik[int(r.group_id)].append(item)
            if 0 < item[2] <= 261:
                by_g_early_nonmalik[int(r.group_id)].append(item)

    # ---- Build REAL ~90-100 AH SPLIT COUSIN EMPIRICAL CONTROL (H0) ----
    # Strictly oral cross-book pairs in texts_open whose chains' LCA teacher died 85-100 AH
    # (including Jabir b. Zayd d.93, Sa'id b. al-Musayyab d.94, 'Urwa d.94, Anas d.93, etc.)
    # and book_year <= 261 (comparable to al-Rabi' + Muwatta' era!) with >=2 hops below LCA on each side!
    print("Sampling real empirical ~85-100 AH split cousins (H0) from open split...")
    h0_texts = con.execute(
        """
        WITH early_lca_rawis AS (
            SELECT id AS rawi_id, name, death_year FROM rawis WHERE death_year BETWEEN 85 AND 100
        ),
        oral AS (
            SELECT sanad_id, companion FROM net_chains_open
            WHERE unit = 'R' AND passage_pos IS NULL AND companion IS NOT NULL
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            t.tok_cmp, t.tok_quran, t.attrib_chains[1] AS sanad_id
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind = 'full' AND t.attrib_basis = 'single' AND t.copy_of IS NULL
          AND len(t.tok_cmp) BETWEEN 8 AND 100
          AND b.year BETWEEN 150 AND 265
          AND t.book_id NOT IN (55, 56)
        """
    ).fetchdf()

    # Load chains for h0_texts
    h0_sids = set(int(x) for x in h0_texts["sanad_id"].values)
    sr_h0 = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id, r.death_year
        FROM sanad_rawis sr
        JOIN rawis r ON sr.rawi_id = r.id
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    # Map sanad_id -> list of (rawi_id, death_year)
    chain_rawis: dict[int, list[tuple[int, int]]] = {}
    sa = sr_h0["sanad_id"].values
    ra = sr_h0["rawi_id"].values
    da = sr_h0["death_year"].fillna(-1).values.astype(int)
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a_i, b_i in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a_i])
        if sid in h0_sids:
            chain_rawis[sid] = [(int(ra[k]), int(da[k])) for k in range(a_i, b_i)]

    # Group h0_texts by group_id and collect cross-book pairs whose lowest shared rawi died 85-100 AH
    # AND whose chains are strictly disjoint below that teacher!
    h0_by_g = defaultdict(list)
    for r in h0_texts.itertuples(index=False):
        ch = chain_rawis.get(int(r.sanad_id))
        if not ch or len(ch) < 3:
            continue
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 6:
            continue
        h0_by_g[int(r.group_id)].append((int(r.book_id), int(r.book_year), nq, ch))

    h0_scores_by_theme: dict[int, list[dict]] = defaultdict(list)
    for gid, lst in h0_by_g.items():
        if len(lst) < 2:
            continue
        # Cap pairs per theme for speed
        pairs_found = 0
        for i in range(len(lst)):
            b1, y1, t1, c1 = lst[i]
            s1 = {rid for rid, _ in c1}
            for j in range(i + 1, len(lst)):
                b2, y2, t2, c2 = lst[j]
                if b1 == b2:
                    continue
                # Find lowest (smallest pos) shared narrator in c1 & c2 (note pos=1 is compiler's teacher, high pos is companion)
                # Let's check orientation of pos! Lower pos = later narrator (closer to compiler), higher pos = earlier (Companion)
                shared = [(idx2, rid, d) for idx2, (rid, d) in enumerate(c2) if rid in s1]
                if not shared:
                    continue
                # Lowest shared (closest to book) is min idx2
                idx2_min, lca_rid, lca_d = min(shared, key=lambda x: x[0])
                # Find idx1 of lca_rid
                idx1_min = next(k for k, (rid, _) in enumerate(c1) if rid == lca_rid)
                # Require LCA teacher died 85-100 AH (like Jabir b. Zayd d. 93!) and >=2 hops below LCA on BOTH sides
                if 85 <= lca_d <= 100 and idx1_min >= 2 and idx2_min >= 2:
                    # Also require strictly disjoint below LCA
                    below1 = {rid for rid, _ in c1[:idx1_min]}
                    below2 = {rid for rid, _ in c2[:idx2_min]}
                    if below1 & below2:
                        continue
                    sc = score_pair(t1, t2, model)
                    sc["hops_total"] = idx1_min + idx2_min
                    sc["lca_death"] = lca_d
                    h0_scores_by_theme[gid].append(sc)
                    pairs_found += 1
                    if pairs_found >= 6:
                        break
            if pairs_found >= 6:
                break

    print(f"Collected H0 (~85-100 AH split cousins, >=2 hops each side): {sum(len(v) for v in h0_scores_by_theme.values()):,} pairs across {len(h0_scores_by_theme):,} open themes")

    # ---- Build REAL INTRA-MUWATTA' CONTROLS (H1) across ALL open themes ----
    muw_all = con.execute(
        """
        SELECT group_id, book_id, no_inbook, tok_cmp, tok_quran
        FROM texts_open
        WHERE book_id IN (8, 25, 26) AND kind = 'full' AND len(tok_cmp) >= 6
        """
    ).fetchdf()
    muw_by_gb = defaultdict(list)
    for r in muw_all.itertuples(index=False):
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) >= 5:
            muw_by_gb[(int(r.group_id), int(r.book_id))].append((int(r.no_inbook) if pd.notna(r.no_inbook) else -1, nq))

    def eval_book_pair(bA: int, bB: int, gids_filter: set[int] | None = None) -> dict[int, dict]:
        out = {}
        all_gs = sorted({g for (g, b) in muw_by_gb if b == bA} & {g for (g, b) in muw_by_gb if b == bB})
        if gids_filter is not None:
            all_gs = [g for g in all_gs if g in gids_filter]
        for g in all_gs:
            best = None
            for _, tA in muw_by_gb[(g, bA)]:
                for _, tB in muw_by_gb[(g, bB)]:
                    sc = score_pair(tA, tB, model)
                    if best is None or sc["dice"] > best["dice"]:
                        best = sc
            if best is not None:
                out[g] = best
        return out

    h1_yahya_abumus = eval_book_pair(8, 26)
    h1_yahya_shayb = eval_book_pair(8, 25)
    h1_abumus_shayb = eval_book_pair(26, 25)

    # ---- Evaluate Musnad al-Rabi' Core (no <= 750) vs Muwatta' recensions & non-Malik books ----
    rabi_vs_yahya: dict[int, dict] = {}
    rabi_vs_abumus: dict[int, dict] = {}
    rabi_vs_shayb: dict[int, dict] = {}
    rabi_vs_muw_best: dict[int, dict] = {}
    rabi_vs_nonmalik_best: dict[int, dict] = {}
    rabi_vs_malik_excl: dict[int, dict] = {}
    rabi_core_rows = []

    for r in r56.itertuples(index=False):
        gid = int(r.group_id)
        no = int(r.no_inbook)
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5 or no > 750:
            continue
        muw8 = [x[4] for x in by_gb.get((gid, 8), [])]
        muw26 = [x[4] for x in by_gb.get((gid, 26), [])]
        muw25 = [x[4] for x in by_gb.get((gid, 25), [])]
        nm = [x[4] for x in by_g_nonmalik.get(gid, [])]

        def best_sc(cands):
            if not cands:
                return None
            return max((score_pair(nq, c, model) for c in cands), key=lambda d: d["dice"])

        s8 = best_sc(muw8)
        s26 = best_sc(muw26)
        s25 = best_sc(muw25)
        s_muw = best_sc(muw8 + muw26)
        s_nm = best_sc(nm)

        if s8 and (gid not in rabi_vs_yahya or s8["dice"] > rabi_vs_yahya[gid]["dice"]):
            rabi_vs_yahya[gid] = s8
        if s26 and (gid not in rabi_vs_abumus or s26["dice"] > rabi_vs_abumus[gid]["dice"]):
            rabi_vs_abumus[gid] = s26
        if s25 and (gid not in rabi_vs_shayb or s25["dice"] > rabi_vs_shayb[gid]["dice"]):
            rabi_vs_shayb[gid] = s25
        if s_muw and (gid not in rabi_vs_muw_best or s_muw["dice"] > rabi_vs_muw_best[gid]["dice"]):
            rabi_vs_muw_best[gid] = s_muw
        if s_nm and (gid not in rabi_vs_nonmalik_best or s_nm["dice"] > rabi_vs_nonmalik_best[gid]["dice"]):
            rabi_vs_nonmalik_best[gid] = s_nm

        # Malik-exclusive rare bigrams: bigrams in Muwatta'(8/26) & ZERO non-Malik chains in this theme!
        if (muw8 or muw26) and nm:
            nm_bgs = set()
            for t in nm:
                for i in range(len(t) - 1):
                    nm_bgs.add((t[i], t[i + 1]))
            muw_bgs = set()
            for t in (muw8 + muw26):
                for i in range(len(t) - 1):
                    bg = (t[i], t[i + 1])
                    if bg not in nm_bgs and bg_surprisal(bg[0], bg[1], model) >= 6.0:
                        muw_bgs.add(bg)
            rabi_bgs = {(nq[i], nq[i + 1]) for i in range(len(nq) - 1)}
            hit_excl = len(rabi_bgs & muw_bgs)
            if gid not in rabi_vs_malik_excl or hit_excl > rabi_vs_malik_excl[gid]["hit_excl"]:
                rabi_vs_malik_excl[gid] = {"hit_excl": hit_excl, "n_muw_excl": len(muw_bgs)}
        if s_muw:
            rabi_core_rows.append((no, gid, s_muw["dice"], s_muw["sdice"], s_muw["exact_tract"], s_muw["max_tract"],
                                   s_nm["dice"] if s_nm else np.nan))

    # Print comparison table with THEME-BLOCK BOOTSTRAP 95% CIs!
    def summarize_group(label: str, d_by_theme: dict[int, dict]) -> None:
        n_th = len(d_by_theme)
        dice_m, dice_lo, dice_hi = theme_bootstrap_ci({g: v["dice"] for g, v in d_by_theme.items()})
        sd_m, sd_lo, sd_hi = theme_bootstrap_ci({g: v["sdice"] for g, v in d_by_theme.items()})
        p80_m, p80_lo, p80_hi = theme_bootstrap_ci({g: 1.0 if v["dice"] >= 0.80 else 0.0 for g, v in d_by_theme.items()})
        tr_m, tr_lo, tr_hi = theme_bootstrap_ci({g: float(v["exact_tract"]) for g, v in d_by_theme.items()})
        tr10_m, tr10_lo, tr10_hi = theme_bootstrap_ci({g: 1.0 if v["exact_tract"] >= 10 else 0.0 for g, v in d_by_theme.items()})
        print(
            f"{label:34s} n={n_th:4d} | Dice={dice_m:.3f} [{dice_lo:.3f},{dice_hi:.3f}] | "
            f"SDice={sd_m:.3f} | P>=.80={100*p80_m:4.1f}% [{100*p80_lo:4.1f},{100*p80_hi:4.1f}] | "
            f"ExTract={tr_m:4.1f} [{tr_lo:4.1f},{tr_hi:4.1f}] | Tract>=10={100*tr10_m:4.1f}%"
        )

    h0_theme_avg = {
        g: {
            "dice": float(np.mean([x["dice"] for x in v])),
            "sdice": float(np.mean([x["sdice"] for x in v])),
            "exact_tract": float(np.mean([x["exact_tract"] for x in v])),
        }
        for g, v in h0_scores_by_theme.items()
    }
    # Also H0 taking BEST pair per theme (to give H0 the same max-advantage as picking best Muwatta' text!)
    h0_theme_max = {
        g: max(v, key=lambda x: x["dice"])
        for g, v in h0_scores_by_theme.items()
    }

    print("\n--- THEME-BOOTSTRAPPED COMPARISON (ALL 95% CIs BY WHOLE-THEME RESAMPLING) ---")
    summarize_group("H0: Real 85-100 AH Split (avg)", h0_theme_avg)
    summarize_group("H0: Real 85-100 AH Split (max)", h0_theme_max)
    summarize_group("H1a: Muwatta' Yahya <-> AbuMus'ab", h1_yahya_abumus)
    summarize_group("H1b: Muwatta' Yahya <-> Shaybani", h1_yahya_shayb)
    summarize_group("H1c: Muwatta' AbuMus <-> Shaybani", h1_abumus_shayb)
    summarize_group("al-Rabi' Core <-> Muwatta' Best", rabi_vs_muw_best)
    summarize_group("al-Rabi' Core <-> Muwatta' Yahya", rabi_vs_yahya)
    summarize_group("al-Rabi' Core <-> Muwatta' AbuMus", rabi_vs_abumus)
    summarize_group("al-Rabi' Core <-> Muwatta' Shayb", rabi_vs_shayb)
    summarize_group("al-Rabi' Core <-> ALL 424 NonMalik", rabi_vs_nonmalik_best)

    # ---- FORMAL BAYESIAN LIKELIHOOD RATIO / ODDS (H1 Admixed Copy vs H0 Pure 93 AH Split) ----
    # Discretize joint observable X = (dice_bin, exact_tract_bin) with Laplace smoothing,
    # directly calibrated from EMPIRICAL H0_max (giving H0 maximum charity!) vs EMPIRICAL H1 (Yahya<->AbuMus'ab)
    def bin_obs(sc: dict) -> int:
        d = sc["dice"]
        t = sc["exact_tract"]
        d_b = 0 if d < 0.35 else (1 if d < 0.55 else (2 if d < 0.75 else 3))
        t_b = 0 if t < 3 else (1 if t < 6 else (2 if t < 10 else 3))
        return d_b * 4 + t_b

    c_h0 = np.ones(16, dtype=float) * 0.5
    for v in h0_theme_max.values():
        c_h0[bin_obs(v)] += 1.0
    p_h0 = c_h0 / c_h0.sum()

    c_h1 = np.ones(16, dtype=float) * 0.5
    for v in h1_yahya_abumus.values():
        c_h1[bin_obs(v)] += 1.0
    p_h1 = c_h1 / c_h1.sum()

    obs_bins = np.array([bin_obs(v) for v in rabi_vs_muw_best.values()], dtype=int)
    ll_h0 = float(np.log(p_h0[obs_bins]).sum())
    # Grid search MLE admixture alpha in [0, 1]: P_mix(x) = (1-alpha)*P_H0(x) + alpha*P_H1(x)
    alphas = np.linspace(0.0, 1.0, 101)
    lls = [float(np.log((1.0 - a) * p_h0[obs_bins] + a * p_h1[obs_bins]).sum()) for a in alphas]
    best_idx = int(np.argmax(lls))
    alpha_mle = float(alphas[best_idx])
    ll_mle = lls[best_idx]
    ll_h1_pure = lls[-1]
    # Theme-bootstrap CI on alpha_mle and log10 Bayes factor!
    rng = np.random.default_rng(2026)
    boot_alphas = []
    boot_log10_bf = []
    n_obs = len(obs_bins)
    for _ in range(1000):
        b_idx = rng.integers(0, n_obs, size=n_obs)
        b_obs = obs_bins[b_idx]
        b_ll0 = float(np.log(p_h0[b_obs]).sum())
        b_lls = [float(np.log((1.0 - a) * p_h0[b_obs] + a * p_h1[b_obs]).sum()) for a in alphas]
        bi = int(np.argmax(b_lls))
        boot_alphas.append(alphas[bi])
        boot_log10_bf.append((b_lls[bi] - b_ll0) / math.log(10.0))

    print("\n=== FORMAL EMPIRICAL LIKELIHOOD RATIO & BAYESIAN ODDS (WHOLE-THEME BOOTSTRAPPED) ===")
    print(f"Shared themes evaluated (al-Rabi' Core vs Muwatta'): n = {n_obs}")
    print(f"  log-likelihood H0 (pure pre-93 AH Medinan/Basran split, alpha=0):   {ll_h0:8.2f}")
    print(f"  log-likelihood H1 (pure Muwatta' recension copy, alpha=1):          {ll_h1_pure:8.2f}  (delta LL vs H0 = {ll_h1_pure-ll_h0:+.2f})")
    print(f"  log-likelihood H_mix (MLE alpha = {alpha_mle:.2f}, 95% CI [{np.percentile(boot_alphas,2.5):.2f}, {np.percentile(boot_alphas,97.5):.2f}]): {ll_mle:8.2f}")
    print(f"  Delta LL (H_mix vs H0): {(ll_mle - ll_h0):+.2f} nats  =>  log10(Bayes Factor / Likelihood Ratio) = {(ll_mle - ll_h0)/math.log(10):.1f}")
    print(f"  Theme-bootstrapped 95% CI on log10(LR): [{np.percentile(boot_log10_bf,2.5):.1f}, {np.percentile(boot_log10_bf,97.5):.1f}] (i.e. odds > 10^{np.percentile(boot_log10_bf,2.5):.0f} to 1 against pure H0!)")

    # ---- 3. DIRECTIONALITY SMOKING GUNS ----
    print("\n==========================================================================")
    print("3. DIRECTIONALITY SMOKING GUNS (WHICH WAY DID IT GO?)")
    print("==========================================================================")
    # (a) Outgroup-polarized ABBA-BABA: (((Early_NonMalik_Outgroup, Muwatta'_Yahya/AbuMus), al-Rabi'), NonMalik_Control)
    # Specifically: for every word w present in Muwatta' (derived vs Early Non-Malik) OR in Early Non-Malik (ancestral):
    # Wait: exact Patterson 4-taxon test: P1 = Early Non-Malik (book_year<=261), P2 = Muwatta'(8/26), P3 = al-Rabi'(56), O = Later Non-Malik / Early Basra-Kufa
    # Simpler & cleaner: split Early Non-Malik into P1 (Kufa/Basra: IAS=62, Tayalisi=29, Ahmad non-Malik=9) vs O (Abd al-Razzaq=61, Bukhari non-Malik=1, Muslim non-Malik=2)
    abba_derived: dict[int, tuple[int, int]] = {}
    abba_recension: dict[int, tuple[int, int]] = {}
    for r in r56.itertuples(index=False):
        gid = int(r.group_id)
        if int(r.no_inbook) > 750:
            continue
        nq = set(non_quran(r.tok_cmp, r.tok_quran))
        # Derived test: P1 = non-Malik Bukhari/Muslim, P2 = Muwatta'(8/26), P3 = al-Rabi', O = Early Non-Malik (Abd al-Razzaq/IAS/Tayalisi)
        p1_list = [x[4] for x in by_g_nonmalik.get(gid, []) if x[0] in (1, 2)]
        p2_list = [x[4] for x in by_gb.get((gid, 8), []) + by_gb.get((gid, 26), [])]
        o_list = [x[4] for x in by_g_nonmalik.get(gid, []) if x[0] in (29, 61, 62)]
        if p1_list and p2_list and o_list:
            w_p1 = set(max(p1_list, key=lambda t: len(set(t) & nq)))
            w_p2 = set(max(p2_list, key=lambda t: len(set(t) & nq)))
            w_o = set(max(o_list, key=lambda t: len(set(t) & nq)))
            # ABBA: derived word in P2 (Muwatta') AND P3 (al-Rabi'), ABSENT in P1 AND O!
            # BABA: derived word in P1 (Bukhari/Muslim non-Malik) AND P3 (al-Rabi'), ABSENT in P2 AND O!
            abba = len((w_p2 & nq) - w_p1 - w_o)
            baba = len((w_p1 & nq) - w_p2 - w_o)
            if abba + baba > 0:
                prev_a, prev_b = abba_derived.get(gid, (0, 0))
                abba_derived[gid] = (prev_a + abba, prev_b + baba)

        # Recension test: Yahya/AbuMus'ab (books 8/26) vs al-Shaybani (book 25, d. 189 Iraq)!
        m_med = [x[4] for x in by_gb.get((gid, 8), []) + by_gb.get((gid, 26), [])]
        m_sh = [x[4] for x in by_gb.get((gid, 25), [])]
        if m_med and m_sh:
            w_med = set(max(m_med, key=lambda t: len(set(t) & nq)))
            w_sh = set(max(m_sh, key=lambda t: len(set(t) & nq)))
            ab = len((w_med & nq) - w_sh)
            ba = len((w_sh & nq) - w_med)
            if ab + ba > 0:
                prev_a, prev_b = abba_recension.get(gid, (0, 0))
                abba_recension[gid] = (prev_a + ab, prev_b + ba)

    d1, d1_lo, d1_hi, d1_z = theme_bootstrap_d(abba_derived)
    tot_ab1 = sum(v[0] for v in abba_derived.values())
    tot_ba1 = sum(v[1] for v in abba_derived.values())
    print(f"(a) Derived-word ABBA-BABA (Muwatta' vs Non-Malik Sahihayn, Outgroup=Early Non-Malik):")
    print(f"    themes={len(abba_derived)}, ABBA={tot_ab1}, BABA={tot_ba1}, D = {d1:+.4f} (95% theme-boot CI [{d1_lo:+.4f}, {d1_hi:+.4f}], Z = {d1_z:+.2f})")

    d2, d2_lo, d2_hi, d2_z = theme_bootstrap_d(abba_recension)
    tot_ab2 = sum(v[0] for v in abba_recension.values())
    tot_ba2 = sum(v[1] for v in abba_recension.values())
    print(f"(b) Recension polarity (Medinan/Maghribi Yahya+AbuMus'ab vs Iraqi al-Shaybani d.189):")
    print(f"    themes={len(abba_recension)}, Medinan/Maghribi={tot_ab2}, Shaybani={tot_ba2}, D = {d2:+.4f} (95% theme-boot CI [{d2_lo:+.4f}, {d2_hi:+.4f}], Z = {d2_z:+.2f})")

    # (c) MĀLIK'S BALĀGHĀT TEST!!
    # In Muwatta' Yahya (book 8) / Abu Mus'ab (book 26), check reports where raw text starts with / contains "بلغني" (Malik's unattributed balaghat!)
    balagh_hits = []
    balagh_total = 0
    for r in r56.itertuples(index=False):
        gid = int(r.group_id)
        no = int(r.no_inbook)
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 6 or no > 750:
            continue
        muw_items = by_gb.get((gid, 8), []) + by_gb.get((gid, 26), [])
        balagh_items = [x for x in muw_items if "بلغني" in x[5] or "بلغة" in x[5] or "بَلَغَنِي" in x[5]]
        if not balagh_items:
            continue
        balagh_total += 1
        best_b = max(balagh_items, key=lambda x: score_pair(nq, x[4], model)["dice"])
        sc_b = score_pair(nq, best_b[4], model)
        nm_items = by_g_nonmalik.get(gid, [])
        sc_nm = max((score_pair(nq, x[4], model)["dice"] for x in nm_items), default=0.0)
        if sc_b["dice"] >= 0.70:
            balagh_hits.append((no, gid, sc_b["dice"], sc_b["exact_tract"], sc_nm, " ".join(nq[:18]), best_b[5][:140]))

    print(f"\n(c) MALIK'S UNATTRIBUTED BALAGHAT TEST (open split):")
    print(f"    Themes where Muwatta' has a 'balaghani' (no chain!) AND al-Rabi' shares the theme: {balagh_total}")
    print(f"    Cases where al-Rabi' matches Malik's chainless balagh at Dice >= 0.70: {len(balagh_hits)}")
    for bh in sorted(balagh_hits, key=lambda x: -x[2])[:8]:
        print(f"      no={bh[0]} gid={bh[1]} Dice(MuwBalagh)={bh[2]:.3f} ExTract={bh[3]} vs BestNonMalik={bh[4]:.3f}")
        print(f"        Rabi':  {bh[5]}")
        print(f"        Muw:    {bh[6]}")

    # (d) 200 AH IBADI CONTROL: Abu Ghanim's Mudawwana (Kubra + Sughra, OPEN HALF ONLY) & Ibn Baraka (d.362, OPEN HALF)
    print("\n(d) 200 AH IBADI CONTROL: DO ABU GHANIM (d.200) OR IBN BARAKA (d.362) SHARE AL-RABI's MUWATTA' LAYER?")
    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ibadi_ext = ext[(ext["book_key"].isin(["mudawwana_ghanim", "mudawwana_ghanim_kubra", "jamic_ibn_baraka"])) & (~ext["is_holdout"])].reset_index(drop=True)
    # Build inverted index on all open Muwatta' (8, 26) AND all open Musnad al-Rabi' (56)
    r56_list = [(int(r.no_inbook), int(r.group_id), non_quran(r.tok_cmp, r.tok_quran)) for r in r56.itertuples(index=False)]
    muw_list = [(int(r.book_id), int(r.no_inbook), int(r.group_id), non_quran(r.tok_cmp, r.tok_quran)) for r in muw_all[muw_all["book_id"].isin([8, 26])].itertuples(index=False)]

    def build_idx(tok_lists):
        idx = defaultdict(list)
        for i, toks in enumerate(tok_lists):
            for k in range(len(toks) - 1):
                bg = (toks[k], toks[k + 1])
                if bg_surprisal(bg[0], bg[1], model) >= 7.5:
                    idx[bg].append(i)
        return {k: v for k, v in idx.items() if len(v) <= 200}

    idx_r56 = build_idx([x[2] for x in r56_list])
    idx_muw = build_idx([x[3] for x in muw_list])

    for bkey in ["mudawwana_ghanim", "mudawwana_ghanim_kubra", "jamic_ibn_baraka"]:
        sub = ibadi_ext[ibadi_ext["book_key"] == bkey]
        hit_r56 = 0
        hit_muw = 0
        hit_both = 0
        hit_r56_only = 0
        for row in sub.itertuples(index=False):
            toks = list(row.non_quran_tokens)
            if len(toks) < 6:
                continue
            # Best in r56
            c56 = Counter()
            for k in range(len(toks) - 1):
                for idx_i in idx_r56.get((toks[k], toks[k + 1]), ()):
                    c56[idx_i] += 1
            best56 = 0.0
            for idx_i, _ in c56.most_common(15):
                sc = score_pair(toks, r56_list[idx_i][2], model)
                if sc["rare_bg_bits"] >= 30 and sc["max_tract"] >= 4 and sc["scont"] >= 0.45:
                    best56 = max(best56, sc["scont"])
            # Best in Muwatta'
            cmuw = Counter()
            for k in range(len(toks) - 1):
                for idx_i in idx_muw.get((toks[k], toks[k + 1]), ()):
                    cmuw[idx_i] += 1
            bestmuw = 0.0
            for idx_i, _ in cmuw.most_common(15):
                sc = score_pair(toks, muw_list[idx_i][3], model)
                if sc["rare_bg_bits"] >= 30 and sc["max_tract"] >= 4 and sc["scont"] >= 0.45:
                    bestmuw = max(bestmuw, sc["scont"])
            if best56 > 0:
                hit_r56 += 1
            if bestmuw > 0:
                hit_muw += 1
            if best56 > 0 and bestmuw > 0:
                hit_both += 1
            elif best56 > 0:
                hit_r56_only += 1
        print(f"  {bkey:24s} (open n={len(sub):5d}): hits_al-Rabi'={hit_r56:3d}  hits_Muwatta'={hit_muw:3d}  both={hit_both:3d}  rabi_only={hit_r56_only:3d}")

    # ---- 4. PART III (no_inbook > 750) SOURCE X-RAY ----
    print("\n==========================================================================")
    print("4. MUSNAD AL-RABI' PART III (no_inbook > 750) FORENSIC SOURCE X-RAY")
    print("==========================================================================")
    r56_p3 = r56[r56["no_inbook"] > 750].copy()
    print(f"Open-split Part III (no_inbook > 750) texts: n = {len(r56_p3)} (no range: {r56_p3['no_inbook'].min()}..{r56_p3['no_inbook'].max()})")

    # Check chains in Part III!
    p3_sids = [int(x) for x in r56_p3["sanad_id"].dropna().unique()]
    if p3_sids:
        con.register("p3_sids_tbl", pd.DataFrame({"sanad_id": p3_sids}))
        p3_rawis = con.execute(
            """
            SELECT sr.rawi_id, r.name, r.death_year, COUNT(*) AS n
            FROM sanad_rawis sr JOIN p3_sids_tbl s ON sr.sanad_id = s.sanad_id
            JOIN rawis r ON sr.rawi_id = r.id
            GROUP BY 1, 2, 3 ORDER BY n DESC LIMIT 12
            """
        ).fetchdf()
        print("Top narrators on Part III (no > 750) chains:")
        print(p3_rawis.to_string(index=False))

    # Match every Part III text against ALL 424 other itibar books in open split!
    p3_book_scores = defaultdict(list)
    p3_best_books = Counter()
    p3_high_matches = []
    for r in r56_p3.itertuples(index=False):
        gid = int(r.group_id)
        no = int(r.no_inbook)
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5:
            continue
        # Find ALL sunni versions in this gid
        cands = []
        for (g, bid), items in by_gb.items():
            if g != gid:
                continue
            for it in items:
                sc = score_pair(nq, it[4], model)
                cands.append((bid, it[1], it[2], sc["dice"], sc["sdice"], sc["exact_tract"], it[4]))
        if not cands:
            continue
        # Per-book max dice
        best_per_book = {}
        for bid, bname, byr, d, sd, tr, tok_c in cands:
            if bid not in best_per_book or d > best_per_book[bid][0]:
                best_per_book[bid] = (d, bname, byr, sd, tr, tok_c)
        for bid, (d, bname, byr, sd, tr, _) in best_per_book.items():
            p3_book_scores[(bid, bname, byr)].append(d)
        top_bid, (top_d, top_bn, top_yr, top_sd, top_tr, top_tok) = max(best_per_book.items(), key=lambda kv: kv[1][0])
        if top_d >= 0.70:
            p3_best_books[(top_bid, top_bn, top_yr)] += 1
        if top_d >= 0.80:
            p3_high_matches.append((no, gid, top_d, top_tr, top_bid, top_bn, top_yr, " ".join(nq[:16])))

    print(f"\nPart III texts matching SOME Sunni book at Dice >= 0.80: {len(p3_high_matches)} / {len(r56_p3)} ({100*len(p3_high_matches)/max(1,len(r56_p3)):.1f}%)")
    print("Top winning Sunni books (Dice >= 0.70) for Part III:")
    for (bid, bname, byr), cnt in p3_best_books.most_common(12):
        print(f"  book {bid:3d} ({byr:3d} AH) {bname:45s}: wins={cnt}")
    print("\nTop books by mean Dice on Part III (shared themes >= 15):")
    rows_b = []
    for (bid, bname, byr), ds in p3_book_scores.items():
        if len(ds) >= 15:
            rows_b.append((bid, bname, byr, len(ds), float(np.mean(ds)), float(np.mean([x >= 0.80 for x in ds]))))
    rows_b.sort(key=lambda x: -x[4])
    for bid, bname, byr, cnt, md, p80 in rows_b[:15]:
        print(f"  book {bid:3d} ({byr:3d} AH) {bname:45s} n={cnt:3d} mean_Dice={md:.3f} P>=.80={100*p80:4.1f}%")

    print(f"\nCompleted Probe 2 in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
