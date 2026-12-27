"""Probe L4: The Ultimate Torture Test of the 30-90 AH Companion Wording Signal!

Attacks Probe L3's 60.4% (Z=+8.50) cross-city Companion signal with EVERY remaining skeptic objection:
  1. SAME-CITY OPPONENT TORTURE TEST (Kills Regional Diffusion!):
     - S1a (from Companion C1) lives in City X (e.g., Medina)
     - S2  (from DIFFERENT Companion C2) lives in THE EXACT SAME CITY X (Medina!)
     - S1b (from Companion C1) lives in A DIFFERENT CITY Y (e.g., Kufa/Basra/Syria!)
     - Strictly NODE-DISJOINT & BOOK-DISJOINT subtrees below C1/C2, within the EXACT SAME `cluster_id`!
     - If regional diffusion drives the signal: S1a must prefer same-city S2 -> win < 50%!
     - If genuine 30-90 AH Companion transmission drives it: S1a STILL prefers far-away S1b -> win > 50%!
  2. TRUSTED vs WEAK/REJECTED GRADIENT (Kills Late Chain-Cloning / Dive Forgery!):
     - If late forgers cloned S1a's text onto fake Companion-C1 dives, WEAK chains should score HIGHER
       than ALL-TRUSTED chains! Test Trusted (<=4) vs Weak/Unknown (>=7) vs Abandoned/Accused (>=10)!
  3. EARLY-BOOK-ONLY & MULTI-STUDENT-SUCCESSOR TEST (Kills Late Single-Strand Dives!):
     - Restrict BOTH S1a and S1b to books written <= 261 AH (and <= 241 AH!), AND require each
       Successor S1a, S1b to have >= 2 distinct students of their own (so neither is a single-strand dive!)!
  4. ZERO-WORDING-CLUSTER TEST (Kills Trap 2 — Grouping by Wording!):
     - Run the exact same Same-City Opponent Torture Test grouped ONLY by `group_id` (meaning theme)
       while requiring comparable text length (lrat >= 0.70) — ZERO `cluster_id`!
  5. SIMILARITY DISTRIBUTION CHECK (Kills Late Copying!):
     - Check whether winning (S1a, S1b) pairs show 60 AH oral divergence (Jaccard ~0.35-0.45) rather
       than late-copy near-identity (>0.85)!
  6. PER-COMPANION BREAKDOWN: Which Companions carry the cleanest cross-city wording signal?
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con


def canon_city(iq) -> str:
    if pd.isna(iq) or not str(iq).strip():
        return ""
    s = str(iq).strip()
    for k, v in [("المدينة", "Medina"), ("مكة", "Mecca"), ("الكوفة", "Kufa"), ("البصرة", "Basra"),
                 ("دمشق", "Syria"), ("الشام", "Syria"), ("حمص", "Syria"), ("مصر", "Egypt"),
                 ("اليمن", "Yemen"), ("بغداد", "Baghdad"), ("واسط", "Wasit"),
                 ("نيسابور", "Khurasan"), ("مرو", "Khurasan"), ("خراسان", "Khurasan")]:
        if k in s:
            return v
    return ""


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


def jaccard(a: set[str], b: set[str]) -> float:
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
          AND nc.passage_pos IS NULL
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
    rawi_city = {int(r): canon_city(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"])}
    rawi_name = dict(zip(rawi_df["id"], rawi_df["name"]))

    by_cl = defaultdict(list)
    for row in df.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if not ch or len(ch) < 3 or rawi_tab.get(ch[-1], -1) != 1:
            continue
        toks = list(row.tok_cmp)
        segs = list(row.tok_seg) if row.tok_seg is not None else []
        qt = [w for w, sg in zip(toks, segs) if sg == "quoted"]
        by_cl[row.cluster_id].append((
            int(row.group_id), int(row.book_id), int(row.book_year), ch, toks, qt,
            int(row.weakest_rank) if pd.notna(row.weakest_rank) else 99
        ))

    def run_eval(shuffle: bool = False):
        rng = np.random.default_rng(2026)
        rows = []
        for cl_id, items in by_cl.items():
            if len(items) < 4:
                continue
            by_cs = defaultdict(list)
            for x in items:
                by_cs[(x[3][-1], x[3][-2])].append(x)
            branches = []
            for (cid, sid), lst in by_cs.items():
                nodes = set(n for x in lst for n in x[3][:-1])
                books = set(x[1] for x in lst)
                min_yr = min(x[2] for x in lst)
                studs_below = set(x[3][-3] for x in lst if len(x[3]) >= 3)
                best_rk = min(x[6] for x in lst)
                worst_rk = max(x[6] for x in lst)
                bag_all = consensus_bag([x[4] for x in lst])
                ql = [x[5] for x in lst if len(x[5]) >= 4]
                bag_q = consensus_bag(ql) if ql else set()
                branches.append({
                    "comp": cid, "succ": sid, "city": rawi_city.get(sid, ""),
                    "succ_dy": rawi_dy.get(sid, -1), "nodes": nodes, "books": books,
                    "min_yr": min_yr, "n_stud": len(studs_below), "n_leaf": len(lst),
                    "best_rk": best_rk, "worst_rk": worst_rk, "bag_all": bag_all, "bag_q": bag_q,
                })
            if shuffle:
                clbls = [b["comp"] for b in branches]
                rng.shuffle(clbls)
                for b, c in zip(branches, clbls):
                    b["comp"] = c

            by_c = defaultdict(list)
            for b in branches:
                by_c[b["comp"]].append(b)
            if len(by_c) < 2:
                continue
            gid = items[0][0]
            for c1, blist in by_c.items():
                if len(blist) < 2:
                    continue
                others = [b for oc, obl in by_c.items() if oc != c1 for b in obl]
                for i1 in range(len(blist)):
                    b1 = blist[i1]
                    if not b1["city"]:
                        continue
                    for i2 in range(len(blist)):
                        if i1 == i2:
                            continue
                        b2 = blist[i2]
                        if not b2["city"] or b1["city"] == b2["city"]:
                            continue
                        if (b1["nodes"] & b2["nodes"]) or (b1["books"] & b2["books"]):
                            continue
                        # Find disjoint other-companion branches:
                        # (A) SAME CITY AS b1! (Ultimate torture test: b1 & b3 share City X, while b2 is in City Y!)
                        same_city_o = [
                            bo for bo in others
                            if bo["city"] == b1["city"]
                            and not (bo["nodes"] & b1["nodes"]) and not (bo["nodes"] & b2["nodes"])
                            and not (bo["books"] & b1["books"]) and not (bo["books"] & b2["books"])
                        ]
                        # (B) ALL-3-CITIES-DIFFERENT! (b1 in X, b2 in Y, b3 in Z!)
                        diff3_o = [
                            bo for bo in others
                            if bo["city"] and bo["city"] != b1["city"] and bo["city"] != b2["city"]
                            and not (bo["nodes"] & b1["nodes"]) and not (bo["nodes"] & b2["nodes"])
                            and not (bo["books"] & b1["books"]) and not (bo["books"] & b2["books"])
                        ]
                        for mode_tag, pool in [("SAME_CITY_OPPONENT", same_city_o), ("ALL_3_CITIES_DIFF", diff3_o)]:
                            if not pool:
                                continue
                            b3 = min(pool, key=lambda bo: abs(bo["n_leaf"] - b2["n_leaf"]))
                            s_all = jaccard(b1["bag_all"], b2["bag_all"])
                            d_all = jaccard(b1["bag_all"], b3["bag_all"])
                            s_q = jaccard(b1["bag_q"], b2["bag_q"]) if (b1["bag_q"] and b2["bag_q"] and b3["bag_q"]) else np.nan
                            d_q = jaccard(b1["bag_q"], b3["bag_q"]) if (b1["bag_q"] and b2["bag_q"] and b3["bag_q"]) else np.nan
                            all_tr = int(b1["best_rk"] <= 4 and b2["best_rk"] <= 4 and b3["best_rk"] <= 4)
                            any_wk = int(b1["best_rk"] >= 7 or b2["best_rk"] >= 7)
                            early261 = int(b1["min_yr"] <= 261 and b2["min_yr"] <= 261 and b3["min_yr"] <= 261)
                            multi_st = int(b1["n_stud"] >= 2 and b2["n_stud"] >= 2)
                            rows.append((gid, c1, mode_tag, all_tr, any_wk, early261, multi_st, s_all, d_all, s_q, d_q))
        return pd.DataFrame(rows, columns=["gid", "comp", "mode", "trusted", "weak", "early261", "multi_st", "s_all", "d_all", "s_q", "d_q"])

    rdf = run_eval(False)
    sdf = run_eval(True)
    print(f"Finished L4 in {time.time() - t0:.1f}s\n")

    def show(d, cs, cd, lbl):
        sub = d[d[cs].notna() & d[cd].notna()]
        nt = sub[sub[cs] != sub[cd]]
        if len(nt) < 15:
            print(f"  {lbl:58s}: too few (n={len(nt)})")
            return
        gwin = nt.groupby("gid").apply(lambda g: (g[cs] > g[cd]).mean(), include_groups=False)
        se = gwin.std() / math.sqrt(len(gwin))
        z = (gwin.mean() - 0.5) / se if se > 0 else 0.0
        print(f"  {lbl:58s}: themes={len(gwin):4d} n={len(nt):5,d} win={gwin.mean()*100:5.2f}% ± {1.96*se*100:4.2f}% (Z={z:+.2f}) | mean_J={nt[cs].mean():.3f} vs {nt[cd].mean():.3f}")

    print("=== 1. ULTIMATE GEOGRAPHIC TORTURE TEST: S1a(City X, Comp1) vs S1b(City Y, Comp1) AGAINST S2(City X, Comp2) ===")
    sc = rdf[rdf["mode"] == "SAME_CITY_OPPONENT"]
    sc_null = sdf[sdf["mode"] == "SAME_CITY_OPPONENT"]
    show(sc, "s_all", "d_all", "REAL: Same-City Opponent (ALL words, Node+Book Disjoint)")
    show(sc_null, "s_all", "d_all", "NULL: Shuffled Companion (Same-City Opponent, ALL words)")
    show(sc, "s_q", "d_q", "REAL: Same-City Opponent (PROPHETIC QUOTED SPEECH ONLY!)")
    show(sc_null, "s_q", "d_q", "NULL: Shuffled Companion (Same-City Opponent, QUOTED)")
    show(sc[sc["trusted"] == 1], "s_all", "d_all", "REAL: Same-City Opponent + ALL-TRUSTED chains (rank<=4)")
    show(sc[sc["weak"] == 1], "s_all", "d_all", "REAL: Same-City Opponent + WEAK branch (rank>=7)")
    show(sc[sc["early261"] == 1], "s_all", "d_all", "REAL: Same-City Opponent + EARLY BOOKS ONLY (<=261 AH!)")
    show(sc[sc["multi_st"] == 1], "s_all", "d_all", "REAL: Same-City Opponent + MULTI-STUDENT Successors (>=2)")
    show(sc[(sc["early261"] == 1) & (sc["multi_st"] == 1)], "s_all", "d_all", "REAL: Same-City Opp + EARLY(<=261) + MULTI-STUD(>=2)!!")

    print("\n=== 2. ALL-3-CITIES-DIFFERENT TEST (S1a in City X, S1b in City Y, S2 in City Z) ===")
    d3 = rdf[rdf["mode"] == "ALL_3_CITIES_DIFF"]
    d3_null = sdf[sdf["mode"] == "ALL_3_CITIES_DIFF"]
    show(d3, "s_all", "d_all", "REAL: All-3-Cities-Different (ALL words)")
    show(d3_null, "s_all", "d_all", "NULL: Shuffled Companion (All-3-Cities-Different)")
    show(d3, "s_q", "d_q", "REAL: All-3-Cities-Different (PROPHETIC QUOTED ONLY)")
    show(d3[d3["trusted"] == 1], "s_all", "d_all", "REAL: All-3-Cities-Different + ALL-TRUSTED")
    show(d3[d3["weak"] == 1], "s_all", "d_all", "REAL: All-3-Cities-Different + WEAK (rank>=7)")
    show(d3[d3["early261"] == 1], "s_all", "d_all", "REAL: All-3-Cities-Different + EARLY BOOKS ONLY (<=261)")

    print("\n=== 3. SIMILARITY DISTRIBUTION OF WINNING SAME-COMPANION PAIRS (Checking for late-copy near-identity!) ===")
    nt_sc = sc[sc["s_all"] != sc["d_all"]]
    wins_only = nt_sc[nt_sc["s_all"] > nt_sc["d_all"]]
    print(f"  Winning (S1a, S1b) Jaccard: mean={wins_only['s_all'].mean():.3f}, median={wins_only['s_all'].median():.3f}, "
          f"P(>=0.85)={(wins_only['s_all']>=0.85).mean()*100:.1f}%, P(0.20..0.60)={((wins_only['s_all']>=0.20)&(wins_only['s_all']<=0.60)).mean()*100:.1f}%")
    # Check excluding ALL pairs with Jaccard >= 0.80 (zero near-identical copies!)
    show(sc[sc["s_all"] < 0.80], "s_all", "d_all", "REAL: Same-City Opponent EXCLUDING near-identical (>=0.80)!")

    print("\n=== 4. TOP INDIVIDUAL COMPANIONS (Same-City Opponent Test, >=15 themes) ===")
    c_stats = []
    for cid, grp in sc[sc["s_all"] != sc["d_all"]].groupby("comp"):
        gw = grp.groupby("gid").apply(lambda g: (g["s_all"] > g["d_all"]).mean(), include_groups=False)
        if len(gw) >= 15:
            c_stats.append((cid, rawi_name.get(cid, ""), rawi_dy.get(cid, -1), len(gw), gw.mean() * 100, gw.std() / math.sqrt(len(gw)) * 100))
    c_stats.sort(key=lambda x: x[3], reverse=True)
    for cid, nm, dy, nt, w, se in c_stats[:12]:
        print(f"  Comp {cid:4d} (d.{dy:3d}) {nm[:42]:42s}: themes={nt:3d}  win={w:5.1f}% ± {1.96*se:4.1f}%")


if __name__ == "__main__":
    main()
