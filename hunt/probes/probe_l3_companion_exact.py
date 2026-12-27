"""Probe L3: Apples-to-Apples (Exact 50.0% Null!) Cross-City, Node-Disjoint, Book-Disjoint Companion Horizon Test.

Fixes the pooling asymmetry caught by L2's shuffled null:
  Instead of comparing (1 Successor A vs 1 Successor B) against (A vs POOLED all successors of Comp 2),
  we compare strictly symmetric triplets (S1a, S1b, S2) where:
    - S1a and S1b are two DISTINCT immediate Successor students of Companion C1 (living in DIFFERENT CITIES,
      with STRICTLY NODE-DISJOINT and BOOK-DISJOINT subtrees below C1!),
    - S2 is ONE SINGLE immediate Successor student of a DIFFERENT Companion C2 in the EXACT SAME `cluster_id`,
      ALSO node-disjoint and book-disjoint from S1a and S1b, and with each Successor represented by a
      SYMMETRIC 1-leaf (earliest book) OR symmetric size-matched consensus!
    - Under shuffled Companion labels (within cluster_id), symmetry GUARANTEES exact 50.0% null!

Tests BOTH:
  - ALL words (`tok_cmp`)
  - PROPHETIC DIRECT SPEECH ONLY (`tok_seg == 'quoted'`, 0% Companion framing!)
  - COMPANION FRAME ONLY (`tok_seg == 'frame'`)
  - SAME-GENDER Companions only (eliminating Aisha vs male pronoun/verb artifacts!)
  - ALL-TRUSTED chains only (`weakest_rank <= 4`)
  - Stratified by our exact Evans-Kenyon-Peres-Schulman (2000) Electrical-Network SNR(C)!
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

    def evaluate(shuffle_mode: bool = False):
        rng = np.random.default_rng(2026)
        out = []
        for cl_id, items in by_cl.items():
            if len(items) < 4:
                continue
            snrs = compute_ekps_tree_snr([(x[0], x[3], x[4]) for x in items], rawi_dy)
            oral_items = [x for x in items if x[8] and rawi_tab.get(x[3][-1], -1) == 1]
            if len(oral_items) < 3:
                continue

            # Build per-successor records FIRST (each successor is one independent transmission branch!)
            # key = (comp_id, succ_id) -> list of items
            by_cs = defaultdict(list)
            for x in oral_items:
                by_cs[(x[3][-1], x[3][-2])].append(x)

            # Build compact successor branch objects
            branches = []
            for (cid, sid), lst in by_cs.items():
                nodes = set(n for x in lst for n in x[3][:-1])
                books = set(x[2] for x in lst)
                bag_all = consensus_bag([x[5] for x in lst])
                ql = [x[6] for x in lst if len(x[6]) >= 4]
                fl = [x[7] for x in lst if len(x[7]) >= 4]
                bag_q = consensus_bag(ql) if ql else set()
                bag_f = consensus_bag(fl) if fl else set()
                # Also earliest single leaf (for strict 1-leaf symmetry check!)
                e_item = min(lst, key=lambda x: x[4])
                leaf_all = set(e_item[5])
                leaf_q = set(e_item[6]) if len(e_item[6]) >= 4 else set()
                has_tr = any(x[9] <= 4 for x in lst)
                branches.append({
                    "comp": cid, "succ": sid, "city": rawi_city.get(sid, ""),
                    "nodes": nodes, "books": books, "n_leaf": len(lst),
                    "bag_all": bag_all, "bag_q": bag_q, "bag_f": bag_f,
                    "leaf_all": leaf_all, "leaf_q": leaf_q,
                    "trusted": has_tr, "fem": cid in female_ids,
                })

            if shuffle_mode:
                # Permute which Companion ID each Successor branch belongs to! (100% symmetric null!)
                comp_labels = [b["comp"] for b in branches]
                rng.shuffle(comp_labels)
                for b, clbl in zip(branches, comp_labels):
                    b["comp"] = clbl

            by_c = defaultdict(list)
            for b in branches:
                by_c[b["comp"]].append(b)
            if len(by_c) < 2:
                continue

            gid = items[0][1]
            for c1, blist in by_c.items():
                if len(blist) < 2 or c1 not in snrs:
                    continue
                snr_c = snrs[c1][0]
                other_branches = [b for oc, obl in by_c.items() if oc != c1 for b in obl]
                if not other_branches:
                    continue

                for i1 in range(len(blist)):
                    b1 = blist[i1]
                    for i2 in range(i1 + 1, len(blist)):
                        b2 = blist[i2]
                        # Strict cross-city + node-disjoint + book-disjoint between b1 and b2!
                        if not (b1["city"] and b2["city"] and b1["city"] != b2["city"]):
                            continue
                        if (b1["nodes"] & b2["nodes"]) or (b1["books"] & b2["books"]):
                            continue

                        # Pick ONE symmetric other-companion branch b3 that is ALSO node-disjoint & book-disjoint
                        # from b1 and b2 (and ideally cross-city from BOTH!)
                        valid_o = [
                            bo for bo in other_branches
                            if not (bo["nodes"] & b1["nodes"]) and not (bo["nodes"] & b2["nodes"])
                            and not (bo["books"] & b1["books"]) and not (bo["books"] & b2["books"])
                        ]
                        if not valid_o:
                            continue
                        # Match n_leaf closest to average of b1, b2 (eliminates consensus-size bias!)
                        target_nl = 0.5 * (b1["n_leaf"] + b2["n_leaf"])
                        b3 = min(valid_o, key=lambda bo: abs(bo["n_leaf"] - target_nl))

                        # Symmetric comparison: Jaccard(b1, b2) vs Jaccard(b1, b3) [or 0.5*(J(b1,b3)+J(b2,b3))]
                        # Wait: to be 100.00% symmetric under permutation of (b1, b2, b3), compare J(b1, b2) vs J(b1, b3)!
                        # (Averaging J(b1,b3)+J(b2,b3) reduces variance of diff, which still has exact 50% median,
                        #  but single pair J(b1,b2) vs J(b1,b3) is 100% mathematically symmetric even in variance!)
                        s_cons = jaccard_set(b1["bag_all"], b2["bag_all"])
                        d_cons = jaccard_set(b1["bag_all"], b3["bag_all"])
                        s_leaf = jaccard_set(b1["leaf_all"], b2["leaf_all"])
                        d_leaf = jaccard_set(b1["leaf_all"], b3["leaf_all"])

                        if b1["bag_q"] and b2["bag_q"] and b3["bag_q"]:
                            s_q = jaccard_set(b1["bag_q"], b2["bag_q"])
                            d_q = jaccard_set(b1["bag_q"], b3["bag_q"])
                        else:
                            s_q = d_q = np.nan

                        if b1["bag_f"] and b2["bag_f"] and b3["bag_f"]:
                            s_f = jaccard_set(b1["bag_f"], b2["bag_f"])
                            d_f = jaccard_set(b1["bag_f"], b3["bag_f"])
                        else:
                            s_f = d_f = np.nan

                        same_gen = int(b1["fem"] == b3["fem"])
                        all_tr = int(b1["trusted"] and b2["trusted"] and b3["trusted"])
                        out.append((gid, c1, snr_c, same_gen, all_tr, s_cons, d_cons, s_leaf, d_leaf, s_q, d_q, s_f, d_f))
        return pd.DataFrame(out, columns=["gid", "comp", "snr", "same_gen", "trusted", "s_cons", "d_cons", "s_leaf", "d_leaf", "s_q", "d_q", "s_f", "d_f"])

    real_df = evaluate(False)
    shuf_df = evaluate(True)
    print(f"Finished L3 (STRICT Cross-City + Node-Disjoint + Book-Disjoint Symmetric Triplets) in {time.time() - t0:.1f}s\n")

    def show(df_in, cs, cd, label):
        sub = df_in[df_in[cs].notna() & df_in[cd].notna()]
        # Exclude exact ties so win share is strictly symmetric around 50%!
        nt = sub[sub[cs] != sub[cd]]
        if len(nt) < 20:
            print(f"  {label:56s}: too few (n={len(nt)})")
            return
        gwin = nt.groupby("gid").apply(lambda g: (g[cs] > g[cd]).mean(), include_groups=False)
        se = gwin.std() / math.sqrt(len(gwin))
        z = (gwin.mean() - 0.5) / se if se > 0 else 0.0
        print(f"  {label:56s}: themes={len(gwin):4d} triplets={len(nt):5,d} win={gwin.mean()*100:5.2f}% ± {1.96*se*100:4.2f}% (Z={z:+.2f})")

    print("=== SYMMETRIC APPLES-TO-APPLES TEST (REAL vs SHUFFLED NULL — EXACT 50.0% BASELINE!) ===")
    show(real_df, "s_cons", "d_cons", "REAL: All words (consensus, Cross+NodeDisj+BookDisj)")
    show(shuf_df, "s_cons", "d_cons", "NULL: Shuffled Companion (All words, consensus)")
    show(real_df, "s_leaf", "d_leaf", "REAL: All words (1-leaf earliest book, symmetric)")
    show(shuf_df, "s_leaf", "d_leaf", "NULL: Shuffled Companion (1-leaf)")
    show(real_df[real_df["same_gen"] == 1], "s_cons", "d_cons", "REAL: SAME-GENDER Companions only (All words)")
    show(real_df[real_df["trusted"] == 1], "s_cons", "d_cons", "REAL: ALL-TRUSTED chains only (rank <= 4)")
    show(real_df, "s_q", "d_q", "REAL: PROPHETIC QUOTED SPEECH ONLY (0% framing!)")
    show(shuf_df, "s_q", "d_q", "NULL: Shuffled Companion (QUOTED SPEECH ONLY)")
    show(real_df, "s_f", "d_f", "REAL: COMPANION NARRATIVE FRAME ONLY")
    show(shuf_df, "s_f", "d_f", "NULL: Shuffled Companion (FRAME ONLY)")

    print("\n=== STRATIFIED BY EKPS INFORMATION HORIZON SNR(C) ===")
    for lo, hi in [(0.0, 0.50), (0.50, 0.65), (0.65, 0.80), (0.80, 1.01)]:
        s = real_df[(real_df["snr"] >= lo) & (real_df["snr"] < hi)]
        show(s, "s_cons", "d_cons", f"  EKPS SNR [{lo:.2f}, {hi:.2f}) — ALL words")
        show(s, "s_q", "d_q", f"  EKPS SNR [{lo:.2f}, {hi:.2f}) — QUOTED SPEECH ONLY")


if __name__ == "__main__":
    main()
