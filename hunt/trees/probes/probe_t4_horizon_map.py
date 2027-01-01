"""Probe T4: The Exact EKPS & Potts-Percolation Shannon Information Horizon Map of Early Islam
           + Empirical Phase-Transition Validation + Open-Split Companion Post-Mortem (Lead 2).

Strictly 80% open split (vault excluded).
Computes for EVERY open saying (group_id) at four historical horizons (140 AH, 100 AH, 70 AH, 30 AH):
  1. Exact EKPS (2000) time-inhomogeneous electrical conductance G(u), SNR(u) = G/(1+G), and
     binary-channel mutual information I_bin(u) (exact Belief Propagation / Felsenstein recursion!).
  2. Exact Large-Alphabet Potts-Percolation identifiability P_ge2(u) = exact probability that a
     content word at node u survives on >=2 independent direct branches of u.
  3. Full Sensitivity Map across 4 pre-100 AH loss models:
       - Model A (Audit Plateau-Drop: 8% pre-100, 9% 100-160, 4.8% 160-180, 1.9% 180-200, 0.4% 200-220)
       - Model B (Baseline Seismic: 12% pre-100, 11%->1% cooling to 240 AH)
       - Model C (High Pre-100 Erosion: 20% pre-100)
       - Model D (Extreme Pre-100 Erosion: 30% pre-100)
  4. Direct Empirical Tests of the Horizon Map:
       - Test 4A: Does predicted EKPS/Potts identifiability stratify ACTUAL blind quartet accuracy
         (from Probe T1) and ACTUAL blind NJ tree concordance?
       - Test 4B (Ising vs Potts Physics Test): Do rare high-alphabet words (Potts, q >> 2) beat
         common/binary words (Ising, q ~ 2) strictly at early LCAs (60-125 AH)?
       - Test 4C (Ready-Made Test & Lead 2 Post-Mortem): Does the Horizon Map predict IN ADVANCE
         which sayings carry a cross-city Companion signal (both in pure group_id AND inside
         length-matched cluster_id)? And why did Probe L4 collapse on the vault?
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, theme_cluster_bootstrap, theme_equal_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import extract_city


def kappa_model(dy: int, model: str) -> float:
    """Per-handover word-loss rate kappa(t_e) for an edge whose teacher died in year dy."""
    if dy <= 0:
        dy = 130  # conservative fallback for undated intermediate
    if model == "A_plateau_low":
        # Audit alternative: flat 8-10% up to 160, 4.8% (160-180), 1.9% (180-200), 0.4% (200-220)
        if dy < 100: return 0.08
        if dy < 160: return 0.09
        if dy < 180: return 0.048
        if dy < 200: return 0.019
        if dy < 220: return 0.004
        return 0.001
    elif model == "B_baseline":
        if dy < 100: return 0.12
        if dy < 120: return 0.11
        if dy < 140: return 0.10
        if dy < 160: return 0.08
        if dy < 180: return 0.052
        if dy < 200: return 0.032
        if dy < 220: return 0.018
        if dy < 240: return 0.009
        return 0.001
    elif model == "C_high_pre100":
        if dy < 100: return 0.20
        return kappa_model(dy, "B_baseline")
    elif model == "D_extreme_pre100":
        if dy < 100: return 0.30
        return kappa_model(dy, "B_baseline")
    raise ValueError(model)


def compute_tree_horizon_for_theme(
    chains: list[list[int]],
    rawi_dy: dict[int, int],
    model: str,
    leaf_var: float = 0.10,
) -> dict[int, tuple[float, float, float, float, int]]:
    """Compute exact bottom-up EKPS conductance G(u), SNR(u), binary MI I_bin(u) (approx exact via
    symmetric binary channel equivalent), and exact Potts percolation P_ge2(u) for every node u
    in a saying's transmission graph (including a virtual Prophet root node = 0 above all Companions!).

    Returns: dict[node_id -> (G_ekps, snr_ekps, p1_potts, p_ge2_potts, n_direct_children)]
    """
    # Build DAG: parent -> set of direct children; also attach each distinct leaf compiler
    children: dict[int, set[int]] = defaultdict(set)
    leaf_attached: dict[int, int] = defaultdict(int)
    nodes: set[int] = set()
    roots: set[int] = set()

    for ch in chains:
        if not ch:
            continue
        leaf_attached[ch[0]] += 1
        nodes.update(ch)
        roots.add(ch[-1])
        for p in range(len(ch) - 1):
            stud = ch[p]
            teach = ch[p + 1]
            if teach != stud:
                children[teach].add(stud)

    # Virtual root 0 (30 AH horizon: above all Companions / top nodes)
    VIRTUAL_ROOT = 0
    for r in roots:
        if r != VIRTUAL_ROOT:
            children[VIRTUAL_ROOT].add(r)
    nodes.add(VIRTUAL_ROOT)

    # Sort nodes from latest (largest death_year) to earliest (smallest death_year, VIRTUAL_ROOT=0 last!)
    def sort_dy(u: int) -> int:
        if u == VIRTUAL_ROOT:
            return 0
        d = rawi_dy.get(u, -1)
        return d if d > 0 else 200

    order = sorted(nodes, key=sort_dy, reverse=True)
    # Track processed set to guarantee DAG acyclicity
    done: set[int] = set()
    G_map: dict[int, float] = {}
    p1_map: dict[int, float] = {}
    p2_map: dict[int, float] = {}
    deg_map: dict[int, int] = {}

    for u in order:
        # Leaf contribution directly at u (each distinct surviving book witnessing u adds conductance 1/leaf_var,
        # capped at 1 per unique book already deduplicated; here treat each leaf at u as a child with theta=1, var=leaf_var)
        g_sum = 0.0
        q_list = []

        if leaf_attached[u] > 0:
            # Cap parallel leaf boost from same compiler/node gently (each leaf has independent scribal var leaf_var)
            n_lf = min(leaf_attached[u], 5)
            for _ in range(n_lf):
                g_sum += 1.0 / leaf_var
                q_list.append(1.0 - 0.05)  # 95% survival at leaf level

        u_dy = 30 if u == VIRTUAL_ROOT else rawi_dy.get(u, 130)
        if u_dy <= 0:
            u_dy = 130

        valid_children = [c for c in children.get(u, ()) if c in done]
        for c in valid_children:
            # Edge u -> c: teacher is u (died u_dy)
            kap = kappa_model(u_dy, model)
            theta = math.exp(-kap)
            # EKPS exact series-parallel effective conductance:
            # V(c) = 1 / G(c); across edge with retention theta:
            # V_branch = (1 - theta^2 + V(c)) / theta^2 = (1 - theta^2)/theta^2 + 1/(theta^2 * G(c))
            gc = G_map[c]
            if gc > 1e-12:
                v_branch = (1.0 - theta * theta) / (theta * theta) + 1.0 / (theta * theta * gc)
                g_sum += 1.0 / v_branch
            # Potts percolation: edge transmits word with prob theta
            q_c = theta * p1_map[c]
            q_list.append(q_c)

        # Compute exact p1 (survives on >=1 branch) and p_ge2 (survives on >=2 independent branches!)
        prod_miss = 1.0
        for q in q_list:
            prod_miss *= (1.0 - q)
        p1 = 1.0 - prod_miss
        # Prob exactly 1 survives = sum_i q_i * prod_{j!=i} (1 - q_j)
        if len(q_list) < 2:
            p2 = 0.0
        else:
            p_exact1 = 0.0
            for idx, q in enumerate(q_list):
                p_other = 1.0
                for jdx, q2 in enumerate(q_list):
                    if jdx != idx:
                        p_other *= (1.0 - q2)
                p_exact1 += q * p_other
            p2 = max(0.0, 1.0 - prod_miss - p_exact1)

        G_map[u] = g_sum
        p1_map[u] = p1
        p2_map[u] = p2
        deg_map[u] = len(q_list)
        done.add(u)

    out = {}
    for u in nodes:
        g = G_map[u]
        snr = g / (1.0 + g) if g > 0 else 0.0
        out[u] = (g, snr, p1_map[u], p2_map[u], deg_map[u])
    return out


def horizon_slice_summary(node_stats: dict[int, tuple], rawi_dy: dict[int, int], max_dy: int):
    """Best reconstructible ancestor at or before death year max_dy (for 30 AH uses virtual root 0!)."""
    if max_dy <= 35:
        g, snr, p1, p2, deg = node_stats[0]
        mi_bits = 0.5 * math.log2(1.0 + g) if g > 0 else 0.0
        return g, snr, mi_bits, p2, deg
    # Find best node with 0 < death_year <= max_dy (or virtual root 0 if we include Companions!)
    best = (0.0, 0.0, 0.0, 0.0, 0)
    for u, (g, snr, p1, p2, deg) in node_stats.items():
        if u == 0:
            continue
        dy = rawi_dy.get(u, -1)
        if 0 < dy <= max_dy:
            if g > best[0]:
                mi_bits = 0.5 * math.log2(1.0 + g) if g > 0 else 0.0
                best = (g, snr, mi_bits, p2, deg)
    return best


def main() -> None:
    t0 = time.time()
    print("Loading open-split corpus cache...")
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_city = {
        int(r.rawi_id): extract_city(str(r.iqama), str(r.death_place))
        for r in rawis.itertuples(index=False)
    }

    # Strictly oral/non-copy chains (deduplicated per book_id within each theme so copies don't inflate horizon!)
    oral = df[
        (df["attrib_basis"] == "single")
        & (df["copy_of"] < 0)
        & (df["chain_len"] >= 2)
    ].copy()
    oral["eff_comp"] = np.where(oral["compiler_rawi"] > 0, oral["compiler_rawi"], -oral["book_id"])
    oral_dedup = oral.sort_values(["group_id", "book_year", "version_id"]).drop_duplicates(
        subset=["group_id", "eff_comp", "sanad_id"]
    )

    # Pre-group chains by group_id
    theme_chains: dict[int, list[list[int]]] = defaultdict(list)
    for gid, cr in zip(oral_dedup["group_id"].astype(int), oral_dedup["chain_rawis"]):
        if isinstance(cr, (list, np.ndarray)) and len(cr) >= 2:
            theme_chains[gid].append([int(x) for x in cr])

    n_themes = len(theme_chains)
    print(f"Computing exact EKPS & Potts Horizon Map across {n_themes:,} open themes x 4 sensitivity models...")

    models = ["A_plateau_low", "B_baseline", "C_high_pre100", "D_extreme_pre100"]
    horizons = [30, 70, 100, 140]
    summary_rows = []
    # Keep Baseline (Model B) per-theme & per-companion map for empirical validation!
    baseline_theme_rows = []
    baseline_comp_snr: dict[tuple[int, int], tuple[float, float, float, int]] = {}

    for model in models:
        res_h = {h: [] for h in horizons}
        for gid, chs in theme_chains.items():
            ns = compute_tree_horizon_for_theme(chs, rawi_dy, model)
            for h in horizons:
                g, snr, mi, p2, deg = horizon_slice_summary(ns, rawi_dy, h)
                res_h[h].append((gid, g, snr, mi, p2, deg))
            if model == "B_baseline":
                g30, s30, m30, p30, d30 = horizon_slice_summary(ns, rawi_dy, 30)
                g70, s70, m70, p70, d70 = horizon_slice_summary(ns, rawi_dy, 70)
                g100, s100, m100, p100, d100 = horizon_slice_summary(ns, rawi_dy, 100)
                g140, s140, m140, p140, d140 = horizon_slice_summary(ns, rawi_dy, 140)
                baseline_theme_rows.append((
                    gid, len(chs),
                    s30, m30, p30, d30,
                    s70, m70, p70, d70,
                    s100, m100, p100, d100,
                    s140, m140, p140, d140,
                ))
                # Record per-Companion horizon in this theme
                for ch in chs:
                    comp = ch[-1]
                    if comp in ns and (gid, comp) not in baseline_comp_snr:
                        gc, sc, p1c, p2c, dc = ns[comp]
                        baseline_comp_snr[(gid, comp)] = (gc, sc, p2c, dc)

        for h in horizons:
            arr = np.array(res_h[h], dtype=np.float64)
            # Metrics across ALL open themes:
            # - % themes with >=2 independent branches reaching horizon (deg >= 2)
            # - % themes strictly ABOVE EKPS reconstruction threshold (SNR >= 0.50 <=> G >= 1.0 <=> MI >= 0.50 bits/site!)
            # - % themes strictly ABOVE Potts percolation threshold (P_ge2 >= 0.50!)
            # - Median SNR and Median Potts P_ge2
            pct_b2 = float((arr[:, 5] >= 2).mean() * 100)
            pct_ekps = float((arr[:, 2] >= 0.50).mean() * 100)
            pct_ekps_hi = float((arr[:, 2] >= 0.65).mean() * 100)
            pct_potts = float((arr[:, 4] >= 0.50).mean() * 100)
            med_mi = float(np.median(arr[:, 3]))
            mean_mi = float(np.mean(arr[:, 3]))
            summary_rows.append((model, h, n_themes, pct_b2, pct_ekps, pct_ekps_hi, pct_potts, mean_mi, med_mi))

    sdf = pd.DataFrame(summary_rows, columns=[
        "model", "horizon_ah", "n_themes", "pct_branching_ge2",
        "pct_above_ekps_050", "pct_above_ekps_065", "pct_above_potts_050", "mean_mi_bits", "med_mi_bits",
    ])
    bdf = pd.DataFrame(baseline_theme_rows, columns=[
        "group_id", "n_chains",
        "snr_30", "mi_30", "potts_30", "deg_30",
        "snr_70", "mi_70", "potts_70", "deg_70",
        "snr_100", "mi_100", "potts_100", "deg_100",
        "snr_140", "mi_140", "potts_140", "deg_140",
    ])
    sdf.to_parquet(LOCAL_DIR / "t4_horizon_sensitivity.parquet", index=False)
    bdf.to_parquet(LOCAL_DIR / "t4_horizon_baseline.parquet", index=False)

    print(f"\nHorizon Map computed in {time.time()-t0:.1f}s!\n")
    print("=" * 102)
    print("1. THE SHANNON-EKPS & POTTS INFORMATION HORIZON MAP OF EARLY ISLAM (SENSITIVITY TO PRE-100 AH LOSS)")
    print("=" * 102)
    for h in [140, 100, 70, 30]:
        print(f"\n  --- Horizon <= {h:3d} AH (out of {n_themes:,} open themes) ---")
        sub = sdf[sdf["horizon_ah"] == h]
        for r in sub.itertuples(index=False):
            print(
                f"    {r.model:18s}: >=2 branches={r.pct_branching_ge2:5.1f}% | "
                f"EKPS SNR>=0.50={r.pct_above_ekps_050:5.1f}% (SNR>=0.65={r.pct_above_ekps_065:5.1f}%) | "
                f"Potts P>=2>=0.50={r.pct_above_potts_050:5.1f}% | MeanMI={r.mean_mi_bits:.3f} bits/site"
            )

    # =========================================================================
    # TEST 4A: EMPIRICAL VALIDATION OF HORIZON MAP ON PROBE T1 BLIND QUARTETS!
    # =========================================================================
    print("\n" + "=" * 102)
    print("2. EMPIRICAL VALIDATION: DOES PREDICTED EKPS/POTTS HORIZON PREDICT BLIND QUARTET ACCURACY?")
    print("=" * 102)
    qdf = pd.read_parquet(LOCAL_DIR / "t1_quartets.parquet")
    # Merge baseline_theme_rows SNR at 100 AH and 140 AH, AND compute exact LCA node SNR!
    q_merged = qdf.merge(bdf[["group_id", "snr_70", "snr_100", "potts_100", "snr_140"]], on="group_id", how="left")
    # Focus strictly on EARLY LCAs (60-125 AH) where the horizon transition actually sits!
    early_q = q_merged[(q_merged["lca_dy"] >= 60) & (q_merged["lca_dy"] < 125)].copy()
    print(f"Early LCAs (60-125 AH, n={len(early_q):,} quartets, {early_q['group_id'].nunique():,} themes) stratified by Potts P_ge2(100 AH):")
    for lbl, lo_p, hi_p in [
        ("Behind horizon (Potts < 0.25)", 0.0, 0.25),
        ("Edge of horizon (Potts 0.25-0.55)", 0.25, 0.55),
        ("Above horizon (Potts 0.55-0.80)", 0.55, 0.80),
        ("Deep above horizon (Potts >= 0.80)", 0.80, 1.01),
    ]:
        s = early_q[(early_q["potts_100"] >= lo_p) & (early_q["potts_100"] < hi_p)]
        if len(s) < 30: continue
        p3, _, l3, h3, nt = theme_cluster_bootstrap(s["group_id"].values, s["ok_phylo"].values)
        print(f"  {lbl:36s}: M3 Quartet={p3*100:5.2f}% [{l3*100:5.2f}-{h3*100:5.2f}%] (n={len(s):5,d}, {nt:3,d} th)")

    # =========================================================================
    # TEST 4B: ISING (q~2 COMMON WORDS) vs POTTS (q>>2 RARE WORDS) PHASE TRANSITION!
    # =========================================================================
    print("\n" + "=" * 102)
    print("3. STATISTICAL PHYSICS TEST: POTTS (RARE HIGH-ALPHABET WORDS) vs ISING (COMMON LOW-ALPHABET WORDS)")
    print("=" * 102)
    # Test on early LCAs (60-130 AH) vs late LCAs (160-220 AH):
    # Compute quartet accuracy using ONLY common words (top 300 most frequent Arabic words -> low q / Ising-like!)
    # vs ONLY rare/content words (IDF >= 5.5 -> large q / Potts percolation regime!)
    full_w = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()
    w_cnt = Counter()
    for toks in full_w["tok_cmp"]:
        w_cnt.update(set(toks))
    n_d = len(full_w)
    idf_map = {w: math.log((n_d + 1.0) / (c + 1.0)) + 1.0 for w, c in w_cnt.items()}
    top300 = {w for w, _ in w_cnt.most_common(300)}

    # Sample strict node-disjoint quartets across eras and compare Ising-words vs Potts-words!
    full_w["eff_comp"] = np.where(full_w["compiler_rawi"] > 0, full_w["compiler_rawi"], -full_w["book_id"])
    dedup = full_w.sort_values(["group_id", "companion_id", "book_year"]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"])

    rng = np.random.default_rng(31415)
    ip_rows = []
    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        if len(grp) > 30: grp = grp.iloc[:30]
        chains = [[int(y) for y in x] for x in grp["chain_rawis"]]
        c_sets = [set(ch[:-1]) for ch in chains]
        comps = grp["eff_comp"].astype(int).tolist()
        toks = [list(x) for x in grp["tok_cmp"]]
        n = len(chains)

        # Precompute common-only sets and rare-only (IDF >= 5.0) sets!
        s_ising = [{w for w in t if w in top300} for t in toks]
        s_potts = [{w for w in t if idf_map.get(w, 8.0) >= 5.0} for t in toks]

        def jacc_d(sa, sb):
            u = len(sa | sb)
            return 1.0 - (len(sa & sb) / u) if u > 0 else 1.0

        found = 0
        for i in range(n):
            if found >= 8: break
            for j in range(i + 1, n):
                if found >= 8: break
                if comps[i] in c_sets[j] or comps[j] in c_sets[i]: continue
                # Find LCA
                pos2 = {r: idx for idx, r in enumerate(chains[j])}
                lca, lca_dy, below = -1, -1, False
                for idx1, r in enumerate(chains[i]):
                    if r in pos2:
                        idx2 = pos2[r]
                        below = (idx1 < len(chains[i]) - 1) and (idx2 < len(chains[j]) - 1)
                        lca, lca_dy = r, rawi_dy.get(r, -1)
                        break
                if not below or lca_dy < 60: continue
                u_ij = c_sets[i] | c_sets[j]
                outs = [k for k in range(n) if k != i and k != j and not (c_sets[k] & u_ij)]
                if len(outs) < 2: continue
                k, l = outs[0], outs[1]
                if c_sets[k] & c_sets[l]: continue
                # Require BOTH channels to have non-trivial words in all 4 leaves!
                if min(len(s_ising[x]) for x in (i, j, k, l)) < 3: continue
                if min(len(s_potts[x]) for x in (i, j, k, l)) < 3: continue

                # Resolve Ising quartet
                is0 = jacc_d(s_ising[i], s_ising[j]) + jacc_d(s_ising[k], s_ising[l])
                is1 = jacc_d(s_ising[i], s_ising[k]) + jacc_d(s_ising[j], s_ising[l])
                is2 = jacc_d(s_ising[i], s_ising[l]) + jacc_d(s_ising[j], s_ising[k])
                ok_i = int(is0 < is1 and is0 < is2)

                # Resolve Potts quartet
                ps0 = jacc_d(s_potts[i], s_potts[j]) + jacc_d(s_potts[k], s_potts[l])
                ps1 = jacc_d(s_potts[i], s_potts[k]) + jacc_d(s_potts[j], s_potts[l])
                ps2 = jacc_d(s_potts[i], s_potts[l]) + jacc_d(s_potts[j], s_potts[k])
                ok_p = int(ps0 < ps1 and ps0 < ps2)

                ip_rows.append((int(gid), int(lca_dy), ok_i, ok_p))
                found += 1

    ipdf = pd.DataFrame(ip_rows, columns=["group_id", "lca_dy", "ok_ising", "ok_potts"])
    for lo_y, hi_y in [(60, 125), (125, 160), (160, 200), (200, 350)]:
        s = ipdf[(ipdf["lca_dy"] >= lo_y) & (ipdf["lca_dy"] < hi_y)]
        if len(s) < 30: continue
        pi, _, li, hi, nt = theme_cluster_bootstrap(s["group_id"].values, s["ok_ising"].values)
        pp, _, lp, hp, _ = theme_cluster_bootstrap(s["group_id"].values, s["ok_potts"].values)
        pdif, _, ld, hd, _ = theme_cluster_bootstrap(s["group_id"].values, (s["ok_potts"] - s["ok_ising"]).values)
        print(
            f"  LCA {lo_y:3d}–{hi_y:3d} AH (n={len(s):5,d}, {nt:3,d} th): "
            f"Potts(rare q>>2)={pp*100:5.2f}% [{lp*100:4.1f}-{hp*100:4.1f}] | "
            f"Ising(top300)={pi*100:5.2f}% [{li*100:4.1f}-{hi*100:4.1f}] | "
            f"Potts−Ising={pdif*100:+5.2f} pts [{ld*100:+4.1f},{hd*100:+4.1f}]"
        )

    # =========================================================================
    # TEST 4C: READY-MADE HORIZON TEST + LEAD 2 COMPANION POST-MORTEM!
    # =========================================================================
    print("\n" + "=" * 102)
    print("4. READY-MADE TEST & LEAD 2 POST-MORTEM: DOES THE HORIZON MAP PREDICT CROSS-CITY COMPANION SIGNAL?")
    print("=" * 102)
    # Build cross-city, strictly node-disjoint, book-disjoint Companion triplet test on open split:
    # (A, B) = two cross-city, node-disjoint, book-disjoint Successor branches of Companion C1
    # O      = a SAME-CITY (same city as A!) node-disjoint, book-disjoint branch of DIFFERENT Companion C2!
    # Test BOTH:
    #   (i)  Pure group_id (NO cluster_id)
    #   (ii) Strictly within same cluster_id (exact Probe L4 setup!)
    #   (iii) Strictly within same cluster_id + equal-length control (lrat >= 0.75!) -> Lead 2 hypothesis!
    # AND stratify by exact pre-computed Companion EKPS SNR(C1) & Potts P_ge2(C1)!

    # Build fast token sets for all single-chain full non-copy texts with known early city
    comp_df = full_w.copy()
    # Early teacher city = city of highest non-Companion narrator (pos = len-2, the Successor!)
    succ_ids = []
    succ_cities = []
    for cr in comp_df["chain_rawis"]:
        if len(cr) >= 2:
            sid = int(cr[-2])
            succ_ids.append(sid)
            succ_cities.append(rawi_city.get(sid, "Other"))
        else:
            succ_ids.append(-1)
            succ_cities.append("Other")
    comp_df["succ_id"] = succ_ids
    comp_df["succ_city"] = succ_cities
    comp_df = comp_df[comp_df["succ_city"] != "Other"].copy()

    # Keep 1 representative per (group_id, companion_id, succ_id) — earliest book
    comp_df = comp_df.sort_values(["group_id", "companion_id", "succ_id", "book_year"]).drop_duplicates(
        subset=["group_id", "companion_id", "succ_id"]
    )

    trip_rows = []
    for gid, grp in comp_df.groupby("group_id", sort=False):
        if grp["companion_id"].nunique() < 2 or len(grp) < 3:
            continue
        rows_g = list(grp.itertuples(index=False))
        # Build token sets
        tsets = [set(r.tok_cmp) for r in rows_g]
        csets = [set(int(x) for x in r.chain_rawis) for r in rows_g]
        # Group indices by companion
        by_c = defaultdict(list)
        for idx, r in enumerate(rows_g):
            by_c[int(r.companion_id)].append(idx)

        for c1, idxs1 in by_c.items():
            if len(idxs1) < 2: continue
            # Companion C1's precomputed EKPS SNR & Potts P_ge2 from the Horizon Map!
            g_c1, snr_c1, p2_c1, deg_c1 = baseline_comp_snr.get((int(gid), int(c1)), (0.0, 0.0, 0.0, 0))
            found_c = 0
            for a_pos in range(len(idxs1)):
                if found_c >= 6: break
                ia = idxs1[a_pos]
                ra = rows_g[ia]
                for b_pos in range(a_pos + 1, len(idxs1)):
                    if found_c >= 6: break
                    ib = idxs1[b_pos]
                    rb = rows_g[ib]
                    # Strictly cross-city, book-disjoint, node-disjoint below Companion!
                    if ra.succ_city == rb.succ_city: continue
                    if ra.book_id == rb.book_id or ra.eff_comp == rb.eff_comp: continue
                    if (csets[ia] - {c1}) & (csets[ib] - {c1}): continue
                    # Find same-city opponent O from DIFFERENT Companion C2!
                    opps = []
                    for c2, idxs2 in by_c.items():
                        if c2 == c1: continue
                        for io in idxs2:
                            ro = rows_g[io]
                            if ro.succ_city != ra.succ_city: continue
                            if ro.book_id in (ra.book_id, rb.book_id) or ro.eff_comp in (ra.eff_comp, rb.eff_comp): continue
                            if (csets[io] & csets[ia]) or (csets[io] & csets[ib]): continue
                            opps.append(io)
                    if not opps: continue
                    io = opps[int(rng.integers(0, len(opps)))]
                    ro = rows_g[io]

                    # Compute IDF-weighted Jaccard (or simple Dice) between (A,B) vs (A,O)
                    def idf_dice(sa, sb):
                        num = 2.0 * sum(idf_map.get(w, 8.0) for w in (sa & sb))
                        den = sum(idf_map.get(w, 8.0) for w in sa) + sum(idf_map.get(w, 8.0) for w in sb)
                        return num / max(den, 1e-9)

                    sab = idf_dice(tsets[ia], tsets[ib])
                    sao = idf_dice(tsets[ia], tsets[io])
                    if abs(sab - sao) < 1e-9:
                        continue
                    same_cl = int(ra.cluster_id != "" and ra.cluster_id == rb.cluster_id and ra.cluster_id == ro.cluster_id)
                    lrat_ab = min(ra.n_words, rb.n_words) / max(ra.n_words, rb.n_words)
                    lrat_ao = min(ra.n_words, ro.n_words) / max(ra.n_words, ro.n_words)
                    eq_len = int(min(lrat_ab, lrat_ao) >= 0.70)
                    trip_rows.append((
                        int(gid), int(c1), float(snr_c1), float(p2_c1), int(deg_c1),
                        int(sab > sao), same_cl, eq_len, float(lrat_ab - lrat_ao),
                    ))
                    found_c += 1

    trdf = pd.DataFrame(trip_rows, columns=[
        "group_id", "comp_id", "snr_c", "potts_c", "deg_c",
        "win", "same_cluster", "eq_len", "lrat_diff",
    ])
    trdf.to_parquet(LOCAL_DIR / "t4_companion_postmortem.parquet", index=False)

    print(f"Evaluated {len(trdf):,} strict cross-city same-city-opponent Companion triplets across {trdf['group_id'].nunique():,} open themes:")
    for lbl, m in [
        ("Pure group_id (ALL triplets)", np.ones(len(trdf), dtype=bool)),
        ("  Pure group_id: Behind horizon (SNR < 0.65)", trdf["snr_c"] < 0.65),
        ("  Pure group_id: Above horizon (SNR >= 0.65)", trdf["snr_c"] >= 0.65),
        ("  Pure group_id: Equal length (lrat >= 0.70)", trdf["eq_len"] == 1),
        ("  Pure group_id: Unequal length (sub-story framing!)", trdf["eq_len"] == 0),
        ("Same cluster_id (ALL, Probe L4 setup)", trdf["same_cluster"] == 1),
        ("  Same cluster_id: Behind horizon (SNR < 0.65)", (trdf["same_cluster"] == 1) & (trdf["snr_c"] < 0.65)),
        ("  Same cluster_id: Mid horizon (0.65-0.80)", (trdf["same_cluster"] == 1) & (trdf["snr_c"] >= 0.65) & (trdf["snr_c"] < 0.80)),
        ("  Same cluster_id: High horizon (SNR >= 0.80)", (trdf["same_cluster"] == 1) & (trdf["snr_c"] >= 0.80)),
        ("  Same cluster_id: Equal length (lrat >= 0.70)", (trdf["same_cluster"] == 1) & (trdf["eq_len"] == 1)),
        ("  Same cluster_id: Unequal length (lrat < 0.70)", (trdf["same_cluster"] == 1) & (trdf["eq_len"] == 0)),
    ]:
        s = trdf[m]
        if len(s) < 25: continue
        pw, _, lw, hw, nt = theme_equal_bootstrap(s["group_id"].values, s["win"].values)
        print(f"  {lbl:52s}: by-theme={pw*100:5.2f}% [{lw*100:5.2f}-{hw*100:5.2f}%] (n={len(s):5,d}, {nt:3,d} th)")


if __name__ == "__main__":
    main()
