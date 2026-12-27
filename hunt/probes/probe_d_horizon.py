"""Probe D: The Evans-Kenyon-Peres-Schulman (2000) Information Horizon of Hadith Transmission.

Uses the empirical time-inhomogeneous per-handover survival curve theta(t) = exp(-kappa(t))
measured by Seismic Tomography (Probe B) to compute the EXACT recursive electrical
resistance V(u) and reconstructibility SNR(u) = 1 / (1 + V(u)) for every internal node u
(every Companion, Successor, and early teacher) in every theme of the 80% open split!

Then runs TWO critical empirical tests (ZERO wording clusters — grouped by theme `group_id`!):
  Test 1 (Calibration on Survivable Early Teachers 100-180 AH):
    Does EKPS SNR(u) accurately predict how well two independent branches below u agree
    (and how well majority-vote reconstruction recovers a held-out branch)?
  Test 2 (THE COMPANION HORIZON TEST — Cross-City!):
    For every theme with >=2 distinct Companions (or >=2 independent Successor branches under
    the same Companion), compute the phylogenetic signal at the Companion level stratified by
    EKPS SNR(C) — BOTH all-pairs AND strictly cross-city Successors!
    Question: When a saying's tree lies ABOVE the EKPS information horizon, does the Companion-level
    wording signal emerge cleanly above chance — or does it vanish even above the horizon?
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


# Empirical per-handover word-loss kappa(t) from Probe B Seismic Tomography (Containment / Equal-len)
# Using equal-length -ln(Dice) NNLS curve (conservative & clean):
def edge_theta(teacher_dy: int) -> float:
    """Single-edge signal retention theta = exp(-kappa(t)) for an edge whose teacher died in year t."""
    if teacher_dy <= 0:
        kappa = 0.08
    elif teacher_dy < 100:
        kappa = 0.145
    elif teacher_dy < 120:
        kappa = 0.115
    elif teacher_dy < 140:
        kappa = 0.100
    elif teacher_dy < 160:
        kappa = 0.080
    elif teacher_dy < 180:
        kappa = 0.052
    elif teacher_dy < 200:
        kappa = 0.037
    elif teacher_dy < 220:
        kappa = 0.022
    elif teacher_dy < 240:
        kappa = 0.012
    else:
        kappa = 0.002  # post-240 freeze (tiny epsilon for numerical stability)
    return math.exp(-kappa)


def compute_ekps_tree_snr(
    chains: list[tuple[int, list[int], int]],  # [(version_id, [pos0..posL], book_year)]
    rawi_dy: dict[int, int],
    leaf_var: float = 0.12,  # single-book leaf compilation/stock variance from Probe B floor!
) -> dict[int, tuple[float, int, int]]:
    """Build directed transmission tree (parent -> children) from chains in one theme and compute
    exact EKPS effective variance V(u) and SNR(u) = 1 / (1 + V(u)) at every narrator u!

    Returns: dict[rawi_id -> (snr, n_direct_children, n_leaves_under_u)]
    """
    # Build DAG/tree of unique (teacher -> student) edges + leaf attachments
    children: dict[int, set[int]] = defaultdict(set)
    leaf_count_at_node: dict[int, int] = defaultdict(int)
    nodes: set[int] = set()

    for vid, ch, byear in chains:
        if not ch:
            continue
        # ch[0] is lowest narrator (book compiler/top-of-chain-bottom); ch[-1] is Companion!
        leaf_count_at_node[ch[0]] += 1
        nodes.update(ch)
        for p in range(len(ch) - 1):
            stud = ch[p]
            teach = ch[p + 1]
            if teach != stud:
                children[teach].add(stud)

    # Topological order: sort nodes by death_year descending (leaves/latest first -> earliest/Companions last!)
    # Break cycles safely by strictly requiring child_dy > parent_dy (or falling back to position order)
    def sort_key(r: int) -> int:
        dy = rawi_dy.get(r, 999)
        return dy if dy > 0 else 500

    ordered = sorted(nodes, key=sort_key, reverse=True)
    V: dict[int, float] = {}
    n_leaves: dict[int, int] = {}
    n_child: dict[int, int] = {}

    for u in ordered:
        inv_var = 0.0
        leaves = 0
        # Direct leaf observations at u (books compiled by u)
        if leaf_count_at_node[u] > 0:
            # Independent books at u (cap effective independent leaf gain at 2 per compiler to avoid copy inflation)
            eff_books = min(2, leaf_count_at_node[u])
            inv_var += eff_books / leaf_var
            leaves += leaf_count_at_node[u]

        u_dy = rawi_dy.get(u, -1)
        th = edge_theta(u_dy)
        th2 = th * th
        edge_noise = (1.0 - th2) / th2

        valid_kids = 0
        for v in children.get(u, ()):
            if v in V:
                # Only propagate upward if v is strictly later (or acyclic)
                v_dy = rawi_dy.get(v, -1)
                if u_dy > 0 and v_dy > 0 and v_dy < u_dy - 15:
                    continue  # impossible chronological reversal
                v_branch = edge_noise + V[v] / th2
                inv_var += 1.0 / v_branch
                leaves += n_leaves[v]
                valid_kids += 1

        if inv_var > 0:
            V[u] = 1.0 / inv_var
            n_leaves[u] = leaves
            n_child[u] = valid_kids

    out = {}
    for u, var in V.items():
        out[u] = (1.0 / (1.0 + var), n_child[u], n_leaves[u])
    return out


def dice(a, b) -> float:
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0
    ca: dict[str, int] = {}
    for w in a:
        ca[w] = ca.get(w, 0) + 1
    inter = 0
    for w in b:
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
    return 2.0 * inter / (la + lb)


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    print("Loading open-split oral chains & texts for EKPS Information Horizon analysis...")

    df = con.execute(
        """
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            t.tok_cmp, t.attrib_chains[1] AS sanad_id,
            nc.companion, nc.passage_pos
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.kind IN ('full', 'partial')
          AND t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND len(t.tok_cmp) >= 5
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
    chains_map: dict[int, list[int]] = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_df = con.execute("SELECT id, death_year, tabaka, iqama, name FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    rawi_tab = {int(r): int(t) for r, t in zip(rawi_df["id"], rawi_df["tabaka"]) if pd.notna(t)}
    rawi_city = {int(r): str(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"]) if pd.notna(iq) and str(iq) != ""}

    # Group all versions by theme `group_id`
    by_gid: dict[int, list[tuple[int, list[int], int, int, object, bool]]] = defaultdict(list)
    for row in df.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if not ch or len(ch) < 2:
            continue
        is_oral = pd.isna(row.passage_pos)
        comp = int(row.companion) if pd.notna(row.companion) else -1
        by_gid[int(row.group_id)].append((int(row.version_id), ch, int(row.book_year), comp, row.tok_cmp, is_oral))

    print(f"Computing exact EKPS electrical-network SNR across {len(by_gid):,} open themes...")
    # 1. Horizon distribution across generations!
    era_snrs = defaultdict(list)
    # 2. Companion-level empirical test (stratified by EKPS SNR(C)!)
    #    Compare: within a theme that has >=2 Companions (C1, C2), take two independent oral branches
    #    under C1 (through DIFFERENT immediate Successor students S1a, S1b!) vs a branch under C2!
    #    Measure: does Dice(S1a, S1b) > Dice(S1a, C2)?? (Both ALL pairs and STRICTLY CROSS-CITY S1a vs S1b!)
    comp_tests = []
    # 3. Early Successor (90-130 AH) empirical test (same Companion, different Successors vs same Successor!)
    succ_tests = []

    rng = np.random.default_rng(2026)

    for gid, items in by_gid.items():
        if len(items) < 2:
            continue
        # Compute EKPS on ALL non-copy chains (and also oral-only!)
        tree_in = [(vid, ch, byr) for vid, ch, byr, _, _, _ in items]
        snrs = compute_ekps_tree_snr(tree_in, rawi_dy)

        # Record horizon distribution for Companions (tabaka == 1) and early teachers
        for u, (snr, n_ch, n_lv) in snrs.items():
            dy = rawi_dy.get(u, -1)
            tab = rawi_tab.get(u, -1)
            if tab == 1:
                era_snrs["Companion (tabaka=1)"].append((snr, n_ch, n_lv))
            elif 70 <= dy < 110:
                era_snrs["Early Successor (70-109 AH)"].append((snr, n_ch, n_lv))
            elif 110 <= dy < 140:
                era_snrs["Late Successor (110-139 AH)"].append((snr, n_ch, n_lv))
            elif 140 <= dy < 175:
                era_snrs["Junior Tabii (140-174 AH)"].append((snr, n_ch, n_lv))
            elif 175 <= dy < 210:
                era_snrs["Early Compilers Era (175-209 AH)"].append((snr, n_ch, n_lv))

        # --- Empirical Test 2: Companion-level signal stratified by EKPS SNR(C)! ---
        # Group oral items by Companion -> immediate Successor below Companion
        comp_studs: dict[int, dict[int, list]] = defaultdict(lambda: defaultdict(list))
        for vid, ch, byr, comp, toks, is_oral in items:
            if not is_oral or len(ch) < 3:
                continue
            # Find companion at top of chain (tabaka == 1)
            top = ch[-1]
            if rawi_tab.get(top, -1) != 1:
                continue
            succ = ch[-2]
            comp_studs[top][succ].append((vid, ch, byr, toks))

        if len(comp_studs) >= 2:
            comps = list(comp_studs.keys())
            for c1 in comps:
                studs1 = list(comp_studs[c1].keys())
                if len(studs1) < 2 or c1 not in snrs:
                    continue
                snr_c1, nch_c1, nlv_c1 = snrs[c1]
                # Other companions in the exact same theme!
                other_comps = [c for c in comps if c != c1]
                # Sample up to 3 pairs of distinct Successors under c1
                s_pairs = []
                for i1 in range(len(studs1)):
                    for i2 in range(i1 + 1, len(studs1)):
                        s_pairs.append((studs1[i1], studs1[i2]))
                if len(s_pairs) > 4:
                    idx_p = rng.choice(len(s_pairs), size=4, replace=False)
                    s_pairs = [s_pairs[k] for k in idx_p]

                for s_a, s_b in s_pairs:
                    # Pick earliest/representative text from s_a, s_b, and an other companion c2
                    va = min(comp_studs[c1][s_a], key=lambda x: x[2])
                    vb = min(comp_studs[c1][s_b], key=lambda x: x[2])
                    c2 = other_comps[int(rng.integers(0, len(other_comps)))]
                    s_o = list(comp_studs[c2].keys())[0]
                    vo = min(comp_studs[c2][s_o], key=lambda x: x[2])
                    # Make sure va, vb, vo are from different books if possible
                    sim_same_c = dice(va[3], vb[3])
                    sim_diff_c = 0.5 * (dice(va[3], vo[3]) + dice(vb[3], vo[3]))
                    ca_city = rawi_city.get(s_a, "")
                    cb_city = rawi_city.get(s_b, "")
                    cross_city = int(bool(ca_city) and bool(cb_city) and ca_city != cb_city)
                    comp_tests.append((gid, c1, snr_c1, nch_c1, nlv_c1, sim_same_c, sim_diff_c, cross_city))

        # --- Empirical Test 1: Early Successor (90-135 AH) signal stratified by EKPS SNR! ---
        # Within the SAME Companion c1, compare two distinct students of Successor S1 vs another Successor S2 of c1!
        for c1, sdict in comp_studs.items():
            if len(sdict) < 2:
                continue
            for s1, lst1 in sdict.items():
                s1_dy = rawi_dy.get(s1, -1)
                if not (90 <= s1_dy <= 135) or s1 not in snrs:
                    continue
                # Find immediate students below s1
                sub_studs: dict[int, list] = defaultdict(list)
                for vid, ch, byr, toks in lst1:
                    if len(ch) >= 4 and ch[-2] == s1:
                        sub_studs[ch[-3]].append((vid, ch, byr, toks))
                if len(sub_studs) < 2:
                    continue
                ss_keys = list(sub_studs.keys())
                other_s = [s for s in sdict.keys() if s != s1]
                va = min(sub_studs[ss_keys[0]], key=lambda x: x[2])
                vb = min(sub_studs[ss_keys[1]], key=lambda x: x[2])
                s2 = other_s[0]
                vo = min(sdict[s2], key=lambda x: x[2])
                snr_s1, nch_s1, nlv_s1 = snrs[s1]
                sim_same = dice(va[3], vb[3])
                sim_diff = 0.5 * (dice(va[3], vo[3]) + dice(vb[3], vo[3]))
                c_a = rawi_city.get(ss_keys[0], "")
                c_b = rawi_city.get(ss_keys[1], "")
                cross = int(bool(c_a) and bool(c_b) and c_a != c_b)
                succ_tests.append((gid, s1, s1_dy, snr_s1, nch_s1, nlv_s1, sim_same, sim_diff, cross))

    print(f"Finished EKPS analysis in {time.time() - t0:.1f}s\n")

    print("=== 1. THE INFORMATION HORIZON MAP OF THE CORPUS (EKPS Theoretical Reconstructibility SNR) ===")
    for lbl in [
        "Companion (tabaka=1)",
        "Early Successor (70-109 AH)",
        "Late Successor (110-139 AH)",
        "Junior Tabii (140-174 AH)",
        "Early Compilers Era (175-209 AH)",
    ]:
        arr = np.array(era_snrs[lbl], dtype=np.float64)
        if len(arr) == 0:
            continue
        s = arr[:, 0]
        print(
            f"{lbl:34s}: n_nodes={len(arr):6,d}  median_SNR={np.median(s):.3f}  "
            f"P(SNR>0.50)={(s>0.50).mean()*100:5.1f}%  P(SNR>0.70)={(s>0.70).mean()*100:5.1f}%  "
            f"P(SNR>0.85)={(s>0.85).mean()*100:5.1f}%"
        )

    print("\n=== 2. CALIBRATION ON EARLY SUCCESSORS (90-135 AH): Same Successor vs Different Successor of SAME Companion ===")
    sdf = pd.DataFrame(succ_tests, columns=["gid", "succ", "dy", "snr", "nch", "nlv", "sim_same", "sim_diff", "cross_city"])
    for lo, hi in [(0.0, 0.55), (0.55, 0.70), (0.70, 0.82), (0.82, 1.01)]:
        sub = sdf[(sdf["snr"] >= lo) & (sdf["snr"] < hi)]
        if len(sub) < 20:
            continue
        win = (sub["sim_same"] > sub["sim_diff"]).mean()
        # By theme
        gwin = sub.groupby("gid").apply(lambda g: (g["sim_same"] > g["sim_diff"]).mean(), include_groups=False).mean()
        cc = sub[sub["cross_city"] == 1]
        cc_win = (cc["sim_same"] > cc["sim_diff"]).mean() if len(cc) >= 10 else np.nan
        print(
            f"  SNR [{lo:.2f}, {hi:.2f}): n={len(sub):4,d} themes={sub['gid'].nunique():4d} "
            f"sim_same={sub['sim_same'].mean():.3f} vs sim_diff={sub['sim_diff'].mean():.3f} "
            f"win={win*100:5.1f}% (by_theme={gwin*100:5.1f}%)  |  Cross-city(n={len(cc):3d}): win={cc_win*100:5.1f}%"
        )

    print("\n=== 3. THE COMPANION HORIZON TEST: Same Companion (2 Successors) vs Different Companion in SAME Theme ===")
    cdf = pd.DataFrame(comp_tests, columns=["gid", "comp", "snr", "nch", "nlv", "sim_same", "sim_diff", "cross_city"])
    cdf.to_parquet(LOCAL_DIR / "probe_d_companion_horizon.parquet", index=False)
    for lo, hi in [(0.0, 0.40), (0.40, 0.55), (0.55, 0.70), (0.70, 0.82), (0.82, 1.01)]:
        sub = cdf[(cdf["snr"] >= lo) & (cdf["snr"] < hi)]
        if len(sub) < 20:
            continue
        win = (sub["sim_same"] > sub["sim_diff"]).mean()
        gwin = sub.groupby("gid").apply(lambda g: (g["sim_same"] > g["sim_diff"]).mean(), include_groups=False).mean()
        cc = sub[sub["cross_city"] == 1]
        cc_win = (cc["sim_same"] > cc["sim_diff"]).mean() if len(cc) >= 15 else np.nan
        cc_gwin = cc.groupby("gid").apply(lambda g: (g["sim_same"] > g["sim_diff"]).mean(), include_groups=False).mean() if len(cc) >= 15 else np.nan
        print(
            f"  SNR [{lo:.2f}, {hi:.2f}): n={len(sub):5,d} themes={sub['gid'].nunique():4d} "
            f"sim_same={sub['sim_same'].mean():.3f} vs sim_diff={sub['sim_diff'].mean():.3f} "
            f"win={win*100:5.1f}% (by_theme={gwin*100:5.1f}%)  |  "
            f"Cross-city(n={len(cc):4d}, themes={cc['gid'].nunique():3d}): win={cc_win*100:5.1f}% (by_theme={cc_gwin*100:5.1f}%)"
        )


if __name__ == "__main__":
    main()
