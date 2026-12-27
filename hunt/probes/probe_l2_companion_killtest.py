"""Probe L2: Ruthless Kill-Test of the Z=+8.66 Same-Cluster Cross-City Companion Signal!

Attacks Probe L from EVERY possible angle:
  1. STRICT NODE-DISJOINTNESS below the Companion (zero shared narrators anywhere in the two subtrees!)
     AND STRICT BOOK-DISJOINTNESS (zero shared books between Successor A's subtree and Successor B's subtree!)
  2. STRUCTURAL LAYER SPLIT: Test SEPARATELY on:
     - ALL words (`tok_cmp`)
     - PROPHETIC DIRECT QUOTE ONLY (`tok_seg == 'quoted'`, stripping 100% of Companion narrative framing!)
     - COMPANION NARRATIVE FRAME ONLY (`tok_seg == 'frame'`)
  3. SHUFFLED-COMPANION NULL CONTROL inside each cluster_id (must collapse to 50.0%!)
  4. STRATIFIED BY EKPS ELECTRICAL-NETWORK SNR(C) (testing whether signal turns on above the EKPS horizon!)
  5. STRATIFIED BY CHAIN CRITIC GRADE (all-trusted chains only!) AND excluding `group_id` where companions differ by gender (Aisha vs male companions) to kill grammatical gender artifacts!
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
    if not texts:
        return set()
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
            t.book_id, b.year AS book_year, t.tok_cmp, t.tok_seg,
            t.attrib_chains[1] AS sanad_id,
            c.weakest_rank_no_full AS weakest_rank,
            nc.passage_pos
        FROM units_open u
        JOIN texts_open t ON u.version_id = t.version_id
        JOIN books b ON t.book_id = b.book_id
        JOIN chains_open c ON t.attrib_chains[1] = c.sanad_id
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

    rawi_df = con.execute("SELECT id, death_year, tabaka, iqama, name FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    rawi_tab = {int(r): int(t) for r, t in zip(rawi_df["id"], rawi_df["tabaka"]) if pd.notna(t)}
    rawi_city = {int(r): str(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"]) if pd.notna(iq) and str(iq) != ""}
    # Female companions rough check (to test male-only control!)
    female_ids = {
        int(r) for r, nm in zip(rawi_df["id"], rawi_df["name"])
        if pd.notna(nm) and any(k in str(nm) for k in ("بنت", "أم ", "عائشة", "فاطمة", "حفصة", "أسماء", "ميمونة", "زينب", "صفية", "جويرية"))
    }

    by_cl = defaultdict(list)
    for row in df.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if not ch or len(ch) < 3:
            continue
        toks = list(row.tok_cmp)
        segs = list(row.tok_seg) if row.tok_seg is not None else []
        qt = [w for w, sg in zip(toks, segs) if sg == "quoted"]
        ft = [w for w, sg in zip(toks, segs) if sg == "frame"]
        by_cl[row.cluster_id].append((
            int(row.version_id), int(row.group_id), int(row.book_id), ch, int(row.book_year),
            toks, qt, ft, pd.isna(row.passage_pos), int(row.weakest_rank) if pd.notna(row.weakest_rank) else 99
        ))

    def evaluate(shuffle_comp: bool = False):
        rng = np.random.default_rng(42)
        out = []
        for cl_id, items in by_cl.items():
            if len(items) < 4:
                continue
            snrs = compute_ekps_tree_snr([(x[0], x[3], x[4]) for x in items], rawi_dy)
            oral_items = [x for x in items if x[8] and rawi_tab.get(x[3][-1], -1) == 1]
            if len(oral_items) < 3:
                continue
            # Optionally shuffle (companion, successor) labels across oral_items within this cluster!
            if shuffle_comp:
                labels = [(x[3][-1], x[3][-2], x[3]) for x in oral_items]
                perm = rng.permutation(len(oral_items))
                cs_map = defaultdict(lambda: defaultdict(list))
                for idx_i, x in enumerate(oral_items):
                    c_lbl, s_lbl, ch_lbl = labels[perm[idx_i]]
                    cs_map[c_lbl][s_lbl].append((x[2], ch_lbl, x[5], x[6], x[7], x[9]))
            else:
                cs_map = defaultdict(lambda: defaultdict(list))
                for x in oral_items:
                    cs_map[x[3][-1]][x[3][-2]].append((x[2], x[3], x[5], x[6], x[7], x[9]))

            if len(cs_map) < 2:
                continue
            comps = list(cs_map.keys())
            gid = items[0][1]

            for c1 in comps:
                studs = list(cs_map[c1].keys())
                if len(studs) < 2 or c1 not in snrs:
                    continue
                snr_c = snrs[c1][0]
                other_comps = [c for c in comps if c != c1]
                # Precompute subtree nodes, books, and bags per successor
                s_data = {}
                for s in studs:
                    lst = cs_map[c1][s]
                    nodes = set(n for _, ch, _, _, _, _ in lst for n in ch[:-1])  # all narrators BELOW Companion
                    books = set(b for b, _, _, _, _, _ in lst)
                    bag_all = consensus_bag([t for _, _, t, _, _, _ in lst])
                    q_list = [q for _, _, _, q, _, _ in lst if len(q) >= 4]
                    f_list = [f for _, _, _, _, f, _ in lst if len(f) >= 4]
                    bag_q = consensus_bag(q_list) if q_list else set()
                    bag_f = consensus_bag(f_list) if f_list else set()
                    has_trusted = any(rk <= 4 for _, _, _, _, _, rk in lst)
                    s_data[s] = (nodes, books, bag_all, bag_q, bag_f, has_trusted)

                o_data = {}
                for oc in other_comps:
                    lst = [item for sl in cs_map[oc].values() for item in sl]
                    bag_all = consensus_bag([t for _, _, t, _, _, _ in lst])
                    q_list = [q for _, _, _, q, _, _ in lst if len(q) >= 4]
                    f_list = [f for _, _, _, _, f, _ in lst if len(f) >= 4]
                    o_data[oc] = (bag_all, consensus_bag(q_list) if q_list else set(), consensus_bag(f_list) if f_list else set(), oc in female_ids)

                c1_fem = (c1 in female_ids)
                for i1 in range(len(studs)):
                    for i2 in range(i1 + 1, len(studs)):
                        sa_id, sb_id = studs[i1], studs[i2]
                        na, ba, alla, qa, fa, ta = s_data[sa_id]
                        nb, bb, allb, qb, fb, tb = s_data[sb_id]
                        ca, cb = rawi_city.get(sa_id, ""), rawi_city.get(sb_id, "")
                        cross_city = int(bool(ca) and bool(cb) and ca != cb)
                        node_disj = int(len(na & nb) == 0)
                        book_disj = int(len(ba & bb) == 0)
                        both_trusted = int(ta and tb)

                        # Compare against male-matched companions if c1 is male
                        s_all = jaccard_set(alla, allb)
                        d_all = float(np.mean([0.5 * (jaccard_set(alla, o_data[oc][0]) + jaccard_set(allb, o_data[oc][0])) for oc in other_comps]))

                        # Same-gender other companions only!
                        sg_others = [oc for oc in other_comps if o_data[oc][3] == c1_fem]
                        d_all_sg = float(np.mean([0.5 * (jaccard_set(alla, o_data[oc][0]) + jaccard_set(allb, o_data[oc][0])) for oc in sg_others])) if sg_others else np.nan

                        # QUOTED ONLY (Prophetic direct speech!)
                        q_others = [oc for oc in other_comps if o_data[oc][1]]
                        if qa and qb and q_others:
                            s_q = jaccard_set(qa, qb)
                            d_q = float(np.mean([0.5 * (jaccard_set(qa, o_data[oc][1]) + jaccard_set(qb, o_data[oc][1])) for oc in q_others]))
                        else:
                            s_q = d_q = np.nan

                        # FRAME ONLY (Companion narrative framing!)
                        f_others = [oc for oc in other_comps if o_data[oc][2]]
                        if fa and fb and f_others:
                            s_f = jaccard_set(fa, fb)
                            d_f = float(np.mean([0.5 * (jaccard_set(fa, o_data[oc][2]) + jaccard_set(fb, o_data[oc][2])) for oc in f_others]))
                        else:
                            s_f = d_f = np.nan

                        out.append((gid, c1, snr_c, cross_city, node_disj, book_disj, both_trusted, s_all, d_all, d_all_sg, s_q, d_q, s_f, d_f))
        return pd.DataFrame(out, columns=["gid", "comp", "snr", "cross_city", "node_disj", "book_disj", "trusted", "s_all", "d_all", "d_all_sg", "s_q", "d_q", "s_f", "d_f"])

    real_df = evaluate(False)
    shuf_df = evaluate(True)
    print(f"Finished L2 in {time.time() - t0:.1f}s\n")

    def summarize(df_in, col_s, col_d, label):
        sub = df_in[df_in[col_s].notna() & df_in[col_d].notna()]
        if len(sub) < 20:
            print(f"  {label:54s}: too few (n={len(sub)})")
            return
        gwin = sub.groupby("gid").apply(lambda g: (g[col_s] > g[col_d]).mean(), include_groups=False)
        se = gwin.std() / math.sqrt(len(gwin))
        z = (gwin.mean() - 0.5) / se if se > 0 else 0.0
        print(f"  {label:54s}: themes={len(gwin):4d} pairs={len(sub):5,d} win={gwin.mean()*100:5.2f}% ± {1.96*se*100:4.2f}% (Z={z:+.2f})")

    print("=== RUTHLESS KILL-TEST LADDER (ALL WITHIN EXACT SAME cluster_id!) ===")
    summarize(real_df[real_df["cross_city"] == 1], "s_all", "d_all", "1. Cross-city (all oral)")
    summarize(real_df[(real_df["cross_city"] == 1) & (real_df["node_disj"] == 1)], "s_all", "d_all", "2. + Strictly NODE-DISJOINT subtrees below Comp")
    strict = real_df[(real_df["cross_city"] == 1) & (real_df["node_disj"] == 1) & (real_df["book_disj"] == 1)]
    summarize(strict, "s_all", "d_all", "3. + Strictly BOOK-DISJOINT subtrees too!")
    summarize(strict[strict["trusted"] == 1], "s_all", "d_all", "4. + Both branches TRUSTED (rank<=4)!")
    summarize(strict, "s_all", "d_all_sg", "5. + SAME-GENDER Companions only (no Aisha artifact!)")
    summarize(strict, "s_q", "d_q", "6. STRICT (Cross+NodeDisj+BookDisj) QUOTED SPEECH ONLY!")
    summarize(strict, "s_f", "d_f", "7. STRICT (Cross+NodeDisj+BookDisj) FRAME ONLY!")
    strict_shuf = shuf_df[(shuf_df["cross_city"] == 1) & (shuf_df["node_disj"] == 1) & (shuf_df["book_disj"] == 1)]
    summarize(strict_shuf, "s_all", "d_all", "8. NULL CONTROL: Shuffled Companion labels (ALL)")
    summarize(strict_shuf, "s_q", "d_q", "9. NULL CONTROL: Shuffled Companion labels (QUOTED)")

    print("\n=== STRICT (Cross-City + Node-Disjoint + Book-Disjoint) STRATIFIED BY EKPS SNR(C) ===")
    for lo, hi in [(0.0, 0.50), (0.50, 0.65), (0.65, 0.80), (0.80, 1.01)]:
        s = strict[(strict["snr"] >= lo) & (strict["snr"] < hi)]
        summarize(s, "s_all", "d_all", f"  EKPS SNR [{lo:.2f}, {hi:.2f}) — ALL words")
        summarize(s, "s_q", "d_q", f"  EKPS SNR [{lo:.2f}, {hi:.2f}) — QUOTED ONLY")


if __name__ == "__main__":
    main()
