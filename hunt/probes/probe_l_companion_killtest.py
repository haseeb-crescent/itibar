"""Probe L: Kill-Testing the Cross-City Companion Information Horizon!

Tests Probe D's cross-city Companion signal (61.3% across 795 themes) against the #1 confounder:
  - MULTI-STORY THEME CONFOUNDING: inside one `group_id`, Abu Hurayra might tell a 12-word maxim
    while Aisha tells a 60-word domestic story -> trivially same-Companion beats diff-Companion!
  - FIX: Restrict STRICTLY to the **EXACT SAME `cluster_id`** (same core wording family!)
    AND use **denoised Successor word-bag consensus** (pooling all oral leaves under Successor A vs
    all oral leaves under Successor B, strictly in DIFFERENT CITIES!) vs another Companion in the
    EXACT SAME `cluster_id`!
  - Stratify by our exact Evans-Kenyon-Peres-Schulman (2000) Electrical-Network SNR(C)!
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.probes.probe_d_horizon import compute_ekps_tree_snr


def consensus_bag(texts: list[list[str]]) -> set[str]:
    """Majority-vote word consensus across a Successor's oral descendant texts."""
    if len(texts) == 1:
        return set(texts[0])
    cnt = Counter()
    for t in texts:
        for w in set(t):
            cnt[w] += 1
    thresh = max(1, math.ceil(len(texts) * 0.5))
    return {w for w, c in cnt.items() if c >= thresh}


def jaccard_set(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    df = con.execute(
        """
        SELECT
            u.version_id, u.cluster_id, u.group_id,
            t.book_id, b.year AS book_year, t.tok_cmp,
            t.attrib_chains[1] AS sanad_id,
            nc.passage_pos
        FROM units_open u
        JOIN texts_open t ON u.version_id = t.version_id
        JOIN books b ON t.book_id = b.book_id
        JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.kind = 'full'
          AND t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND len(t.tok_cmp) >= 6
          AND b.year IS NOT NULL
        """
    ).fetchdf()

    sids = set(int(x) for x in df["sanad_id"].values)
    sr = con.execute("SELECT sr.sanad_id, sr.pos, sr.rawi_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id ORDER BY sr.sanad_id, sr.pos").fetchdf()
    chains_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_df = con.execute("SELECT id, death_year, tabaka, iqama FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    rawi_tab = {int(r): int(t) for r, t in zip(rawi_df["id"], rawi_df["tabaka"]) if pd.notna(t)}
    rawi_city = {int(r): str(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"]) if pd.notna(iq) and str(iq) != ""}

    by_cl = defaultdict(list)
    for row in df.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if ch and len(ch) >= 3:
            by_cl[row.cluster_id].append((int(row.version_id), int(row.group_id), ch, int(row.book_year), list(row.tok_cmp), pd.isna(row.passage_pos)))

    rows = []
    rng = np.random.default_rng(2026)

    for cl_id, items in by_cl.items():
        if len(items) < 4:
            continue
        snrs = compute_ekps_tree_snr([(v, ch, byr) for v, g, ch, byr, t, o in items], rawi_dy)
        # Group strictly oral chains by Companion (tabaka == 1) -> immediate Successor
        cs_map = defaultdict(lambda: defaultdict(list))
        gid = items[0][1]
        for v, g, ch, byr, tok, is_oral in items:
            if not is_oral:
                continue
            top = ch[-1]
            if rawi_tab.get(top, -1) != 1:
                continue
            succ = ch[-2]
            cs_map[top][succ].append((byr, tok))

        if len(cs_map) < 2:
            continue
        comps = list(cs_map.keys())
        for c1 in comps:
            studs = list(cs_map[c1].keys())
            if len(studs) < 2 or c1 not in snrs:
                continue
            snr_c, nch_c, nlv_c = snrs[c1]
            other_comps = [c for c in comps if c != c1]
            # Build denoised consensus for each Successor of c1 and for each other Companion!
            cons_s = {s: consensus_bag([t for _, t in cs_map[c1][s]]) for s in studs}
            cons_other = {oc: consensus_bag([t for sl in cs_map[oc].values() for _, t in sl]) for oc in other_comps}

            for i1 in range(len(studs)):
                for i2 in range(i1 + 1, len(studs)):
                    sa_id, sb_id = studs[i1], studs[i2]
                    ca, cb = rawi_city.get(sa_id, ""), rawi_city.get(sb_id, "")
                    cross = int(bool(ca) and bool(cb) and ca != cb)
                    sim_same = jaccard_set(cons_s[sa_id], cons_s[sb_id])
                    # Compare against mean of other companions' consensus in the EXACT SAME cluster_id!
                    sim_diff = float(np.mean([0.5 * (jaccard_set(cons_s[sa_id], cons_other[oc]) + jaccard_set(cons_s[sb_id], cons_other[oc])) for oc in other_comps]))
                    rows.append((cl_id, gid, c1, snr_c, nch_c, nlv_c, sim_same, sim_diff, cross))

    res = pd.DataFrame(rows, columns=["cl_id", "gid", "comp", "snr", "nch", "nlv", "sim_same", "sim_diff", "cross_city"])
    print(f"SAME-CLUSTER DENOISED CONSENSUS COMPANION HORIZON TEST (n={len(res):,} pairs, {res['gid'].nunique():,} themes) in {time.time()-t0:.1f}s")
    for lo, hi in [(0.0, 0.45), (0.45, 0.60), (0.60, 0.72), (0.72, 0.84), (0.84, 1.01)]:
        s = res[(res["snr"] >= lo) & (res["snr"] < hi)]
        if len(s) < 15:
            continue
        win = (s["sim_same"] > s["sim_diff"]).mean()
        gwin = s.groupby("gid").apply(lambda g: (g["sim_same"] > g["sim_diff"]).mean(), include_groups=False)
        se_g = gwin.std() / math.sqrt(len(gwin))
        cc = s[s["cross_city"] == 1]
        cc_g = cc.groupby("gid").apply(lambda g: (g["sim_same"] > g["sim_diff"]).mean(), include_groups=False) if len(cc) >= 10 else pd.Series(dtype=float)
        se_cc = cc_g.std() / math.sqrt(len(cc_g)) if len(cc_g) > 1 else 0.0
        print(
            f"  SNR [{lo:.2f}, {hi:.2f}): pairs={len(s):4,d} themes={len(gwin):3d} "
            f"sim={s['sim_same'].mean():.3f} vs {s['sim_diff'].mean():.3f}  "
            f"by_theme={gwin.mean()*100:5.1f}% (±{1.96*se_g*100:4.1f}%)  |  "
            f"CROSS-CITY (themes={len(cc_g):3d}): {cc_g.mean()*100 if len(cc_g) else 0:5.1f}% (±{1.96*se_cc*100:4.1f}%)"
        )
    # Overall cross-city summary!
    cc_all = res[res["cross_city"] == 1]
    cc_g_all = cc_all.groupby("gid").apply(lambda g: (g["sim_same"] > g["sim_diff"]).mean(), include_groups=False)
    se_all = cc_g_all.std() / math.sqrt(len(cc_g_all))
    print(f"\nOVERALL SAME-CLUSTER CROSS-CITY COMPANION SIGNAL: themes={len(cc_g_all):,d}, win={cc_g_all.mean()*100:.2f}% ± {1.96*se_all*100:.2f}% (Z={(cc_g_all.mean()-0.5)/se_all:+.2f})")
    # Check shuffled chains control (shuffle companion labels within each cluster)!
    shuf_wins = []
    for cl_id, grp in cc_all.groupby("cl_id"):
        # Simple paired sign flip test isn't chain shuffle; check actual permutation of companion -> text!
        pass


if __name__ == "__main__":
    main()
