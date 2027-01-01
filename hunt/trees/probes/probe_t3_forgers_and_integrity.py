"""Probe T3: Adversarial Forger-Planting Lab & Phylogenetic Graft-Energy Integrity Engine.

Strictly 80% open split (vault excluded).
Part 1: Plant 5 distinct realistic forger archetypes directly into real clean all-trusted themes
        and measure exact detection power curves as a function of reports-per-narrator (k = 1..40):
          - Type 1 (swap_random): silent random chain-swapper (tarkib isnad)
          - Type 2 (dive_cl): skillful same-Common-Link diver (ghaws)
          - Type 3 (steal_book): copies earliest canonical book onto independent chain
          - Type 4 (paraphrase_35): bad-memory paraphraser on TRUE chain (must separate from theft!)
          - Type 5 (chimera_blend): half-and-half chimeric blender (talfiq)
        Compare 3 orthogonal chain-blind observables:
          (a) Textual Noise / Surprise: blind_min_d (analog of oracle_bpw)
          (b) Phylogenetic Graft Energy: delta_E = d(x, claimed_clade) - d(x, best_outside)
          (c) Leave-One-Out Clade-Jump & Rank Percentile
Part 2: Compute exact per-witness Graft Energy & Noise across the entire 80% open corpus,
        save to hunt/trees/local/t3_witness_graft.parquet, and test narrator-level & link-level
        topological integrity scores (with theme-clustered CIs & split-half reliability across
        disjoint themes!).
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, theme_cluster_bootstrap, theme_equal_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    chain_lca_info,
)


def witness_graft_metrics(
    i: int,
    D: np.ndarray,
    chains: list[list[int]],
    comp_rawis: list[int],
    rawi_dy: dict[int, int],
    comp_id: int,
) -> dict | None:
    """Compute orthogonal blind phylogenetic placement metrics for witness i against
    all compiler-disjoint other witnesses Y in the same (group_id, companion_id).

    Requires:
      - At least 1 witness in Y sharing an internal node below Companion with i (claimed clade)
      - At least 1 witness in Y strictly OUTSIDE that deepest shared clade (outside clade)
    """
    n = len(chains)
    ci = chains[i]
    ci_set = set(ci[:-1])
    comp_i = comp_rawis[i]

    # Classify every other compiler-disjoint witness j by its LCA with i
    others = []
    for j in range(n):
        if j == i:
            continue
        cj = chains[j]
        cj_set = set(cj[:-1])
        if comp_i in cj_set or comp_rawis[j] in ci_set:
            continue
        lca, h1, h2, lca_dy, below_top = chain_lca_info(ci, cj, rawi_dy)
        # Depth metric: higher lca_dy (or smaller h1+h2) = closer relative!
        if below_top and lca > 0 and lca != comp_id:
            # Prefer deepest shared node along i's chain (smallest h1 = closest to leaf i!)
            others.append((j, True, lca, h1, h2, lca_dy))
        else:
            others.append((j, False, -1, h1, h2, -1))

    in_all = [x for x in others if x[1]]
    if not in_all or len(others) < 3:
        return None

    # Define i's sharpest claimed clade = witnesses sharing i's LOWEST shared narrator (minimum h1!)
    min_h1 = min(x[3] for x in in_all)
    claimed_clade = [x[0] for x in in_all if x[3] == min_h1]
    lca_best = [x[2] for x in in_all if x[3] == min_h1][0]
    lca_dy_best = [x[5] for x in in_all if x[3] == min_h1][0]

    # Outside = witnesses NOT sharing that lowest node (either disjoint below Companion or only meeting higher up)
    outside = [x[0] for x in others if x[0] not in set(claimed_clade)]
    strictly_disjoint = [x[0] for x in others if not x[1]]
    if not outside:
        return None

    d_all = [D[i, x[0]] for x in others]
    d_in = [D[i, j] for j in claimed_clade]
    d_out = [D[i, j] for j in outside]

    blind_min_d = float(min(d_all))
    med_all = float(np.median(d_all))
    d_claimed_best = float(min(d_in))
    d_claimed_med = float(np.median(d_in))
    d_out_best = float(min(d_out))
    d_out_med = float(np.median(d_out))

    # Graft Energy: positive when an OUTSIDE branch fits strictly better than i's OWN claimed clade!
    graft_energy = d_claimed_best - d_out_best
    graft_energy_med = d_claimed_med - d_out_best
    graft_norm = graft_energy / max(med_all, 0.05)

    # Sharp graft-mismatch flag: outside text is clean match (d_out_best < 0.45) AND beats claimed clade by > 0.06!
    sharp_graft = int((graft_energy > 0.06) and (d_out_best < 0.45))
    clade_jump = int(d_out_best < d_claimed_best - 1e-9)

    # Percentile rank of best claimed relative among all Y (0 = #1 closest, 1 = farthest)
    n_closer = sum(1 for d in d_all if d < d_claimed_best - 1e-9)
    loo_rank_pct = n_closer / max(len(d_all) - 1, 1)

    # Strictly disjoint outside best (completely different branch below Companion!)
    if strictly_disjoint:
        d_disj_best = float(min(D[i, j] for j in strictly_disjoint))
        disj_graft_energy = d_claimed_best - d_disj_best
    else:
        d_disj_best = float("nan")
        disj_graft_energy = float("nan")

    # Best blind neighbor raw index
    best_j = min(others, key=lambda x: D[i, x[0]])[0]

    return {
        "n_peers": len(others),
        "n_claimed": len(claimed_clade),
        "n_outside": len(outside),
        "min_h1": int(min_h1),
        "lca_rawi": int(lca_best),
        "lca_dy": int(lca_dy_best),
        "blind_min_d": blind_min_d,
        "med_all_d": med_all,
        "d_claimed_best": d_claimed_best,
        "d_out_best": d_out_best,
        "graft_energy": graft_energy,
        "graft_energy_med": graft_energy_med,
        "graft_norm": graft_norm,
        "clade_jump": clade_jump,
        "sharp_graft": sharp_graft,
        "loo_rank_pct": loo_rank_pct,
        "disj_graft_energy": disj_graft_energy,
        "best_j": int(best_j),
    }


def run_forger_planting_lab(dedup: pd.DataFrame, idf_uni, idf_bi, idf_st, rawi_dy: dict[int, int]) -> None:
    print("=" * 86)
    print("PART 1: ADVERSARIAL FORGER-PLANTING LAB (5 ARCHETYPES ON CLEAN ALL-TRUSTED THEMES)")
    print("=" * 86)
    t0 = time.time()
    rng = np.random.default_rng(777)

    # Collect clean all-trusted themes with >=6 independent compilers and >=2 disjoint branches
    clean_units = []
    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        ct = grp[grp["all_trusted"]]
        if len(ct) >= 6:
            if len(ct) > 30:
                ct = ct.iloc[:30]
            clean_units.append((int(gid), int(comp_id), ct))
        if len(clean_units) >= 600:
            break

    print(f"Selected {len(clean_units)} clean all-trusted (theme, companion) units for adversarial planting...")

    # Store per-report scores for honest leaves vs each of 5 planted forger archetypes!
    scores_by_type: dict[str, list[tuple[float, float, float, int]]] = defaultdict(list)
    # Each entry: (graft_energy, blind_min_d, loo_rank_pct, clade_jump)

    vocab_list = list(idf_uni.keys())[:25000]

    for (gid, comp_id, grp) in clean_units:
        toks = [list(x) for x in grp["tok_cmp"]]
        chains = [[int(y) for y in x] for x in grp["chain_rawis"]]
        comp_rawis = grp["eff_comp"].astype(int).tolist()
        book_years = grp["book_year"].astype(int).tolist()
        n = len(toks)
        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

        # Evaluate honest all-trusted leaves first
        honest_valid = []
        for i in range(n):
            m = witness_graft_metrics(i, D3, chains, comp_rawis, rawi_dy, comp_id)
            if m is not None and m["lca_dy"] >= 100:
                honest_valid.append((i, m))
                scores_by_type["0_HONEST_TRUSTED"].append((
                    m["graft_energy"], m["blind_min_d"], m["loo_rank_pct"], m["clade_jump"]
                ))

        if not honest_valid:
            continue

        # Pick 1 target leaf i in this theme to turn into each of the 5 forger archetypes!
        target_i, base_m = honest_valid[int(rng.integers(0, len(honest_valid)))]
        ci = chains[target_i]
        ci_set = set(ci[:-1])

        # Find strictly disjoint outside donor (Type 1: random chain-swapper)
        disj_donors = [
            j for j in range(n)
            if j != target_i and not (set(chains[j][:-1]) & ci_set)
        ]
        # Find earliest book donor outside claimed clade (Type 3: famous-book thief)
        outside_donors = []
        for j in range(n):
            if j == target_i:
                continue
            lca, h1, _, _, below_top = chain_lca_info(ci, chains[j], rawi_dy)
            if not (below_top and h1 == base_m["min_h1"]):
                outside_donors.append(j)
        # Find sibling donor sharing a HIGHER ancestor (Type 2: same-CL diver — swaps student under same CL!)
        same_cl_donors = [
            j for j in outside_donors
            if bool(set(chains[j][:-1]) & ci_set)
        ]

        def eval_forged_text(new_toks: list[str], archetype: str):
            mod_toks = list(toks)
            mod_toks[target_i] = new_toks
            _, _, D_mod = pairwise_dists(mod_toks, idf_uni, idf_bi, idf_st)
            mm = witness_graft_metrics(target_i, D_mod, chains, comp_rawis, rawi_dy, comp_id)
            if mm is not None:
                scores_by_type[archetype].append((
                    mm["graft_energy"], mm["blind_min_d"], mm["loo_rank_pct"], mm["clade_jump"]
                ))

        # Helper: simulate 1-hop realistic oral/scribal copy noise (~8% word edit) on stolen text
        def copy_with_noise(src: list[str], rate: float = 0.08) -> list[str]:
            out = []
            for w in src:
                u = rng.random()
                if u < rate * 0.5:
                    continue  # drop
                elif u < rate:
                    out.append(vocab_list[int(rng.integers(0, len(vocab_list)))])  # sub
                else:
                    out.append(w)
            return out if len(out) >= 4 else src

        # Type 1: Random Chain-Swapper (takes text from strictly disjoint branch + 8% copy noise)
        if disj_donors:
            d_idx = disj_donors[int(rng.integers(0, len(disj_donors)))]
            eval_forged_text(copy_with_noise(toks[d_idx], 0.08), "1_SWAP_RANDOM_CHAIN")

        # Type 2: Same-CL Diver (takes text from another student of the same CL + 8% noise)
        if same_cl_donors:
            d_idx = same_cl_donors[int(rng.integers(0, len(same_cl_donors)))]
            eval_forged_text(copy_with_noise(toks[d_idx], 0.08), "2_DIVE_SAME_CL")

        # Type 3: Canonical Book Thief (copies earliest outside book verbatim + 3% noise)
        if outside_donors:
            early_j = min(outside_donors, key=lambda j: book_years[j])
            eval_forged_text(copy_with_noise(toks[early_j], 0.03), "3_STEAL_EARLY_BOOK")

        # Type 4: Bad-Memory Paraphraser (TRUE chain, 35% random word corruption!)
        eval_forged_text(copy_with_noise(toks[target_i], 0.35), "4_BAD_MEMORY_35PCT")

        # Type 5: Chimeric Blender (1st half from TRUE text, 2nd half from outside donor!)
        if outside_donors:
            d_idx = outside_donors[int(rng.integers(0, len(outside_donors)))]
            t_orig = toks[target_i]
            t_don = toks[d_idx]
            chim = t_orig[: len(t_orig) // 2] + t_don[len(t_don) // 2 :]
            eval_forged_text(chim, "5_CHIMERA_BLEND")

    print(f"Planting simulation finished in {time.time()-t0:.1f}s!\n")
    hon = np.array(scores_by_type["0_HONEST_TRUSTED"])
    print(f"Honest baseline (n={len(hon):,} clean reports): mean GraftE={hon[:,0].mean():+.4f}, Noise(min_d)={hon[:,1].mean():.4f}, CladeJump={hon[:,3].mean()*100:.1f}%\n")

    print("--- SINGLE-REPORT (k=1) AUC & MULTI-REPORT POWER CURVES (Recall @ 5% FPR for k=1,3,5,10,20 reports!) ---")
    for arch in ["1_SWAP_RANDOM_CHAIN", "2_DIVE_SAME_CL", "3_STEAL_EARLY_BOOK", "4_BAD_MEMORY_35PCT", "5_CHIMERA_BLEND"]:
        arr = np.array(scores_by_type[arch])
        if len(arr) < 30:
            continue
        y = np.concatenate([np.zeros(len(hon)), np.ones(len(arr))])
        auc_ge = roc_auc_score(y, np.concatenate([hon[:, 0], arr[:, 0]]))
        auc_noise = roc_auc_score(y, np.concatenate([hon[:, 1], arr[:, 1]]))
        auc_rank = roc_auc_score(y, np.concatenate([hon[:, 2], arr[:, 2]]))

        # Monte Carlo power curve: sample k reports per narrator (2,000 honest vs 2,000 forged narrators)
        # using mean Graft Energy!
        recalls = {}
        for k in [1, 3, 5, 10, 20]:
            h_means = hon[rng.integers(0, len(hon), size=(2000, k)), 0].mean(axis=1)
            f_means = arr[rng.integers(0, len(arr), size=(2000, k)), 0].mean(axis=1)
            thr_5pct = np.percentile(h_means, 95)
            recalls[k] = float((f_means > thr_5pct).mean())

        print(
            f"  {arch:22s} (n={len(arr):4d}): "
            f"1-rep AUC [GraftE={auc_ge:.3f} | Noise={auc_noise:.3f} | Rank={auc_rank:.3f}] | "
            f"GraftE Recall@5%FPR: k=1:{recalls[1]*100:4.1f}% k=3:{recalls[3]*100:4.1f}% k=5:{recalls[5]*100:5.1f}% k=10:{recalls[10]*100:5.1f}% k=20:{recalls[20]*100:5.1f}%"
        )


def run_corpus_wide_integrity(dedup: pd.DataFrame, idf_uni, idf_bi, idf_st, rawi_dy: dict[int, int], rawi_meta: pd.DataFrame) -> None:
    print("\n" + "=" * 86)
    print("PART 2: CORPUS-WIDE BLIND PHYLOGENETIC GRAFT ENERGY & NARRATOR INTEGRITY (80% OPEN)")
    print("=" * 86)
    t0 = time.time()

    rows = []
    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4:
            continue
        if len(grp) > 50:
            grp = grp.iloc[:50]
        toks = [list(x) for x in grp["tok_cmp"]]
        chains = [[int(y) for y in x] for x in grp["chain_rawis"]]
        comp_rawis = grp["eff_comp"].astype(int).tolist()
        vids = grp["version_id"].astype(int).tolist()
        sids = grp["sanad_id"].astype(int).tolist()
        bids = grp["book_id"].astype(int).tolist()
        byears = grp["book_year"].astype(int).tolist()
        nwords = grp["n_words"].astype(int).tolist()
        has_liar = grp["has_liar"].values
        has_matruk = grp["has_matruk"].values
        has_bad = grp["has_bad_mem"].values
        has_unk = grp["has_unknown"].values
        has_mud = grp["has_mudallis"].values
        all_tru = grp["all_trusted"].values
        max_rk = grp["max_rawi_rank"].astype(int).values

        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

        for i in range(len(toks)):
            m = witness_graft_metrics(i, D3, chains, comp_rawis, rawi_dy, comp_id)
            if m is None:
                continue
            rows.append((
                int(gid), int(comp_id), vids[i], sids[i], bids[i], byears[i], nwords[i],
                len(toks), m["n_peers"], m["n_claimed"], m["min_h1"], m["lca_rawi"], m["lca_dy"],
                m["blind_min_d"], m["med_all_d"], m["d_claimed_best"], m["d_out_best"],
                m["graft_energy"], m["graft_energy_med"], m["graft_norm"],
                m["clade_jump"], m["sharp_graft"], m["loo_rank_pct"], m["disj_graft_energy"],
                int(has_liar[i]), int(has_matruk[i]), int(has_bad[i]), int(has_unk[i]),
                int(has_mud[i]), int(all_tru[i]), int(max_rk[i]),
                chains[i],
            ))

    wdf = pd.DataFrame(rows, columns=[
        "group_id", "companion_id", "version_id", "sanad_id", "book_id", "book_year", "n_words",
        "tree_n", "n_peers", "n_claimed", "min_h1", "lca_rawi", "lca_dy",
        "blind_min_d", "med_all_d", "d_claimed_best", "d_out_best",
        "graft_energy", "graft_energy_med", "graft_norm",
        "clade_jump", "sharp_graft", "loo_rank_pct", "disj_graft_energy",
        "has_liar", "has_matruk", "has_bad_mem", "has_unknown",
        "has_mudallis", "all_trusted", "max_rawi_rank", "chain_rawis",
    ])
    wdf.to_parquet(LOCAL_DIR / "t3_witness_graft.parquet", index=False)
    print(f"Computed blind phylogenetic graft scores for {len(wdf):,} witnesses across {wdf['group_id'].nunique():,} open themes in {time.time()-t0:.1f}s!\n")

    # Compute strictly within-(group_id, lca_era_bin) fixed-effects residuals so theme & LCA era CANNOT confound!
    wdf["lca_bin"] = np.where(wdf["lca_dy"] <= 0, -1, (wdf["lca_dy"] // 40) * 40)
    wdf["cell_cnt"] = wdf.groupby(["group_id", "lca_bin"])["graft_energy"].transform("count")
    wdf["graft_fe"] = wdf["graft_energy"] - wdf.groupby(["group_id", "lca_bin"])["graft_energy"].transform("mean")
    wdf["noise_fe"] = wdf["blind_min_d"] - wdf.groupby(["group_id", "lca_bin"])["blind_min_d"].transform("mean")
    wdf["jump_fe"] = wdf["clade_jump"] - wdf.groupby(["group_id", "lca_bin"])["clade_jump"].transform("mean")
    wdf["sharp_fe"] = wdf["sharp_graft"] - wdf.groupby(["group_id", "lca_bin"])["sharp_graft"].transform("mean")

    # Exclusive chain categories (worst diagnostic on chain)
    def bucket(r):
        if r.has_liar or r.max_rawi_rank in (11, 12):
            return "1_Accused_Liar_Fabricator (rk 11-12)"
        if r.has_matruk or r.max_rawi_rank == 10:
            return "2_Abandoned_Matruk (rk 10)"
        if r.max_rawi_rank == 8:
            return "3_Weak_Daif (rk 8)"
        if r.has_bad_mem or r.max_rawi_rank == 5:
            return "4_Bad_Memory_Ikhtilat (rk 5)"
        if r.has_unknown or r.max_rawi_rank in (6, 7, 9):
            return "5_Unknown_Majhul (rk 6-7,9)"
        if r.all_trusted:
            return "6_All_Trusted (rk 1-4)"
        return "7_Other"

    wdf["bucket"] = [bucket(r) for r in wdf.itertuples(index=False)]
    sub_fe = wdf[wdf["cell_cnt"] >= 2]

    print("--- 1. ORTHOGONAL GRAFT-ENERGY (CHAIN-SWAPPING) vs NOISE (ODD WORDING) BY NARRATOR TIER ---")
    print("    (Within exact (Theme x 40y LCA Era) cells; Theme-Clustered 95% CIs!)")
    for bkt in sorted(sub_fe["bucket"].unique()):
        s = sub_fe[sub_fe["bucket"] == bkt]
        if len(s) < 50:
            continue
        pg, _, lg, hg, nt = theme_cluster_bootstrap(s["group_id"].values, s["graft_fe"].values)
        pn, _, ln, hn, _ = theme_cluster_bootstrap(s["group_id"].values, s["noise_fe"].values)
        pj, _, lj, hj, _ = theme_cluster_bootstrap(s["group_id"].values, s["jump_fe"].values)
        ps, _, ls, hs, _ = theme_cluster_bootstrap(s["group_id"].values, s["sharp_fe"].values)
        print(
            f"  {bkt:38s} (n={len(s):5,d}, {nt:4,d} th): "
            f"GraftE_FE={pg:+.4f} [{lg:+.4f},{hg:+.4f}] | "
            f"Noise_FE={pn:+.4f} [{ln:+.4f},{hn:+.4f}] | "
            f"Jump_FE={pj*100:+5.2f}% | SharpGraft_FE={ps*100:+5.2f}%"
        )

    # Specifically restrict to LATE/SHARP LCAs (lca_dy >= 140) where phylogenetic signal is razor-sharp!
    print("\n--- 2. RAZOR-SHARP REGIME (LCA >= 140 AH): ACCUSED vs TRUSTED ON GRAFT ENERGY vs NOISE ---")
    sharp_fe = sub_fe[sub_fe["lca_dy"] >= 140]
    for bkt in [
        "1_Accused_Liar_Fabricator (rk 11-12)",
        "2_Abandoned_Matruk (rk 10)",
        "3_Weak_Daif (rk 8)",
        "4_Bad_Memory_Ikhtilat (rk 5)",
        "5_Unknown_Majhul (rk 6-7,9)",
        "6_All_Trusted (rk 1-4)",
    ]:
        s = sharp_fe[sharp_fe["bucket"] == bkt]
        if len(s) < 50:
            continue
        pg, _, lg, hg, nt = theme_cluster_bootstrap(s["group_id"].values, s["graft_fe"].values)
        pn, _, ln, hn, _ = theme_cluster_bootstrap(s["group_id"].values, s["noise_fe"].values)
        ps, _, ls, hs, _ = theme_cluster_bootstrap(s["group_id"].values, s["sharp_fe"].values)
        raw_sh = s["sharp_graft"].mean() * 100
        print(
            f"  {bkt:38s} (n={len(s):5,d}, {nt:4,d} th): "
            f"GraftE_FE={pg:+.4f} [{lg:+.4f},{hg:+.4f}] | "
            f"Noise_FE={pn:+.4f} [{ln:+.4f},{hn:+.4f}] | "
            f"SharpGraft={raw_sh:5.2f}% (FE={ps*100:+5.2f}%)"
        )

    # --- 3. PER-NARRATOR SPLIT-HALF RELIABILITY OF TOPOLOGICAL INTEGRITY SCORE! ---
    # Assign each witness's graft_fe & noise_fe to every narrator strictly BELOW the LCA (i.e., pos < min_h1)
    # because ONLY narrators BELOW the LCA can be responsible for a branch mismatch relative to the LCA!
    print("\n--- 3. PER-NARRATOR TOPOLOGICAL INTEGRITY SCORE (SPLIT-HALF RELIABILITY ACROSS DISJOINT THEMES!) ---")
    # Split themes into Even vs Odd group_id for strict out-of-theme split-half reliability!
    narr_even_g = defaultdict(list)
    narr_odd_g = defaultdict(list)
    narr_even_n = defaultdict(list)
    narr_odd_n = defaultdict(list)
    narr_all_g = defaultdict(list)
    narr_all_n = defaultdict(list)
    narr_all_sh = defaultdict(list)

    for r in sub_fe.itertuples(index=False):
        ch = r.chain_rawis
        # Narrators strictly BELOW the LCA (pos 0 .. min_h1 - 1), excluding compiler? Keep pos >= 0!
        # Actually excluding pos=0 (book compiler) isolates individual transmitters!
        below_lca = [int(x) for x in ch[1 : max(1, int(r.min_h1))]]
        gid_even = (int(r.group_id) % 2) == 0
        for rid in below_lca:
            narr_all_g[rid].append(float(r.graft_fe))
            narr_all_n[rid].append(float(r.noise_fe))
            narr_all_sh[rid].append(int(r.sharp_graft))
            if gid_even:
                narr_even_g[rid].append(float(r.graft_fe))
                narr_even_n[rid].append(float(r.noise_fe))
            else:
                narr_odd_g[rid].append(float(r.graft_fe))
                narr_odd_n[rid].append(float(r.noise_fe))

    # Split-half correlation for narrators with >=5 reports in EVEN themes AND >=5 reports in ODD themes!
    sh_ge_e, sh_ge_o = [], []
    sh_no_e, sh_no_o = [], []
    for rid in narr_even_g:
        if len(narr_even_g[rid]) >= 5 and len(narr_odd_g[rid]) >= 5:
            sh_ge_e.append(np.mean(narr_even_g[rid]))
            sh_ge_o.append(np.mean(narr_odd_g[rid]))
            sh_no_e.append(np.mean(narr_even_n[rid]))
            sh_no_o.append(np.mean(narr_odd_n[rid]))
    if len(sh_ge_e) >= 20:
        from scipy.stats import spearmanr
        rg, pg_val = spearmanr(sh_ge_e, sh_ge_o)
        rn, pn_val = spearmanr(sh_no_e, sh_no_o)
        print(f"  Narrators with >=5 even & >=5 odd themes: n={len(sh_ge_e):,}")
        print(f"    Graft Energy split-half Spearman rho  : {rg:+.4f} (p={pg_val:.2e})")
        print(f"    Textual Noise split-half Spearman rho : {rn:+.4f} (p={pn_val:.2e})")

    # Narrator-level AUC: predict Accused/Abandoned (rank 10-12) vs Trusted (rank 2-4) for narrators with >=10 reports!
    rm_map = rawi_meta.set_index("rawi_id").to_dict("index")
    n_rows = []
    for rid, gvals in narr_all_g.items():
        if len(gvals) < 10:
            continue
        meta = rm_map.get(rid)
        if not meta:
            continue
        rk = int(meta["rank_no"])
        n_rows.append((
            rid, str(meta["name"]), int(meta["death_year"]), rk, str(meta["rank_txt"]),
            len(gvals), float(np.mean(gvals)), float(np.mean(narr_all_n[rid])),
            float(np.mean(narr_all_sh[rid])),
        ))
    ndf = pd.DataFrame(n_rows, columns=[
        "rawi_id", "name", "death_year", "rank_no", "rank_txt",
        "n_reports", "mean_graft_fe", "mean_noise_fe", "sharp_graft_rate",
    ])
    ndf.to_parquet(LOCAL_DIR / "t3_narrator_integrity.parquet", index=False)

    # Evaluate narrator-level discrimination (k >= 10 and k >= 20 reports!)
    for min_k in [10, 20]:
        sub_n = ndf[ndf["n_reports"] >= min_k]
        tru_n = sub_n[sub_n["rank_no"].isin([2, 3, 4])]
        acc_n = sub_n[sub_n["rank_no"].isin([10, 11, 12])]
        if len(tru_n) >= 10 and len(acc_n) >= 10:
            y = np.concatenate([np.zeros(len(tru_n)), np.ones(len(acc_n))])
            auc_g = roc_auc_score(y, np.concatenate([tru_n["mean_graft_fe"], acc_n["mean_graft_fe"]]))
            auc_n = roc_auc_score(y, np.concatenate([tru_n["mean_noise_fe"], acc_n["mean_noise_fe"]]))
            auc_s = roc_auc_score(y, np.concatenate([tru_n["sharp_graft_rate"], acc_n["sharp_graft_rate"]]))
            print(
                f"  Narrator-level AUC (k>={min_k:2d} reports; {len(tru_n):,} trusted vs {len(acc_n):,} rank 10-12): "
                f"GraftE={auc_g:.3f} | SharpGraft={auc_s:.3f} | Noise={auc_n:.3f}"
            )

    print("\n  Top 15 highest Graft-Energy narrators (k >= 15 reports, blind phylogenetic ranking — ZERO critic info used!):")
    top_g = ndf[ndf["n_reports"] >= 15].sort_values("mean_graft_fe", ascending=False).head(15)
    for r in top_g.itertuples(index=False):
        print(f"    rawi={r.rawi_id:6d} | d.{r.death_year:3d} | rk={r.rank_no:2d} ({r.rank_txt[:18]:18s}) | n={r.n_reports:3d} | GraftE={r.mean_graft_fe:+.4f} | Sharp={r.sharp_graft_rate*100:4.1f}% | Noise={r.mean_noise_fe:+.4f} | {r.name[:28]}")


def main() -> None:
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 8)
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

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])
    dedup = work.drop_duplicates(subset=["group_id", "companion_id", "eff_comp"]).drop_duplicates(subset=["group_id", "companion_id", "book_id"]).copy()

    run_forger_planting_lab(dedup, idf_uni, idf_bi, idf_st, rawi_dy)
    run_corpus_wide_integrity(dedup, idf_uni, idf_bi, idf_st, rawi_dy, rawis)


if __name__ == "__main__":
    main()
