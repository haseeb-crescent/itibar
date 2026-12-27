"""Probe E: Deep Dissection of our Top 4 Discoveries on the 80% Open Split.

  1. Dissecting the Z=+7.12 Same-Book ABBA-BABA Introgression (D = +0.350):
     - By proximity in book (|no_inbook_P2 - no_inbook_P3|: adjacent <=2, near 3..20, medium 21..100, far >100)
     - By variant class (function/stock/spelling vs substantive content/rare non-stock variants!)
     - By chain relation (same Companion bypass vs DIFFERENT Companion!)
     - By chain critic grade (both trusted vs weak/unknown)
     - By individual book & book era (Bukhari, Muslim, Ahmad, Ibn Abi Shayba, Tabarani, etc.)
  2. Within-Theme Fixed-Effects Seismic Tomography (eliminating all theme selection -> testing the -1.45% dip at 300-360 AH!).
  3. True Ghosts vs Length-Abridgement Ghosts in Scoreboard v2 (who are the TRUE equal-length ghosts?).
  4. Same-Cluster Cross-City Companion Horizon Test (killing multi-story theme confounding!).
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.optimize import nnls

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def bootstrap_D(theme_dict: dict[int, list[int]], rng: np.random.Generator) -> tuple[int, int, int, int, float, float, float]:
    if not theme_dict:
        return 0, 0, 0, 0, 0.0, 0.0, 0.0
    arr = np.array([[v[0], v[1], v[2]] for v in theme_dict.values()], dtype=np.float64)
    abba = arr[:, 0].sum()
    baba = arr[:, 1].sum()
    if abba + baba == 0:
        return len(arr), int(arr[:, 2].sum()), 0, 0, 0.0, 0.0, 0.0
    D = (abba - baba) / (abba + baba)
    n_t = len(arr)
    boots = []
    for _ in range(400):
        idx = rng.integers(0, n_t, size=n_t)
        a, b = arr[idx, 0].sum(), arr[idx, 1].sum()
        if a + b > 0:
            boots.append((a - b) / (a + b))
    se = float(np.std(boots)) if boots else 0.0
    z = D / se if se > 0 else 0.0
    return n_t, int(arr[:, 2].sum()), int(abba), int(baba), D, se, z


def run_part1_same_book_dissection(con) -> None:
    print("================================================================================")
    print("1. DISSECTING SAME-BOOK ABBA-BABA INTROGRESSION (D = +0.350, Z = +7.12)")
    print("================================================================================")
    t0 = time.time()
    vdf = con.execute(
        """
        SELECT
            u.version_id, u.cluster_id, u.group_id,
            t.book_id, b.year AS book_year, t.no_inbook,
            t.attrib_chains[1] AS sanad_id,
            c.weakest_rank_no_full AS weakest_rank,
            nc.companion
        FROM units_open u
        JOIN texts_open t ON u.version_id = t.version_id
        JOIN books b ON t.book_id = b.book_id
        JOIN chains_open c ON t.attrib_chains[1] = c.sanad_id
        JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND b.year IS NOT NULL
        """
    ).fetchdf()
    cl_cnt = vdf["cluster_id"].value_counts()
    vdf = vdf[vdf["cluster_id"].isin(set(cl_cnt[cl_cnt >= 5].index))].copy()

    sids = set(int(x) for x in vdf["sanad_id"].values)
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

    rawi_df = con.execute("SELECT id, death_year FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    books_df = con.execute("SELECT book_id, name, year FROM books").fetchdf()
    book_name = dict(zip(books_df["book_id"], books_df["name"]))

    # vid -> (cl_id, gid, book_id, book_year, no_inbook, chain, companion, weakest_rank)
    vid_info = {}
    by_cl: dict[str, list[int]] = defaultdict(list)
    for row in vdf.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if ch and len(ch) >= 3:
            vid = int(row.version_id)
            vid_info[vid] = (
                row.cluster_id, int(row.group_id), int(row.book_id), int(row.book_year),
                int(row.no_inbook) if pd.notna(row.no_inbook) else -99999,
                ch,
                int(row.companion) if pd.notna(row.companion) else -1,
                int(row.weakest_rank) if pd.notna(row.weakest_rank) else 99,
            )
            by_cl[row.cluster_id].append(vid)

    # Build ALL H3_same_book quartets (((P1, P2), P3), O) where:
    # - P1, P2 share a Common Link X (d. 100-225) through DIFFERENT immediate students below X.
    # - P2 and P3 are in the EXACT SAME BOOK B, while P1 is in a DIFFERENT BOOK B' (and O is NOT in book B!).
    # - P3 does NOT pass through X! We include BOTH:
    #     (a) P3 same Companion as X (bypass/dive around X), AND
    #     (b) P3 DIFFERENT Companion from X (totally independent prophetic line!!).
    # - Crucially, O is ALSO in a different book from B (preventing any outgroup book bleed!).
    quartets = []
    used_vids = set()

    for cl_id, vids in by_cl.items():
        if len(vids) < 5:
            continue
        node_to_vids: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
        for vid in vids:
            ch = vid_info[vid][5]
            for pos in range(1, len(ch) - 1):
                r = ch[pos]
                dy = rawi_dy.get(r, -1)
                if 100 <= dy <= 225:
                    node_to_vids[r].append((vid, pos, ch[pos - 1]))
        # Check EVERY qualifying CL in the cluster (pick up to 2 best CLs)
        cand_cls = []
        for r, lst in node_to_vids.items():
            studs = set(x[2] for x in lst)
            if len(studs) >= 2 and len(lst) <= len(vids) - 2:
                cand_cls.append((len(lst), r, lst))
        cand_cls.sort(reverse=True)
        for _, cl_r, cl_lst in cand_cls[:2]:
            cl_vids = set(x[0] for x in cl_lst)
            cl_comps = set(vid_info[v][6] for v in cl_vids)
            by_stud: dict[int, list[int]] = defaultdict(list)
            for vid, pos, st in cl_lst:
                by_stud[st].append(vid)
            non_cl = [v for v in vids if v not in cl_vids]
            # Index CL versions by book_id
            cl_by_book: dict[int, list[tuple[int, int]]] = defaultdict(list)
            for st, vl in by_stud.items():
                for v in vl:
                    cl_by_book[vid_info[v][2]].append((st, v))

            for p3 in non_cl:
                b3 = vid_info[p3][2]
                if b3 not in cl_by_book:
                    continue
                # Find an outgroup O NOT in cl_vids AND NOT in book b3!
                o_cands = [o for o in non_cl if o != p3 and vid_info[o][2] != b3]
                if not o_cands:
                    continue
                # Prefer different companion outgroup, else earliest book
                diff_co = [o for o in o_cands if vid_info[o][6] not in cl_comps and vid_info[o][6] != vid_info[p3][6]]
                o_vid = min(diff_co if diff_co else o_cands, key=lambda o: vid_info[o][3])

                # Pair each same-book P2 with a different-student, different-book P1 (match book era within 60y if possible!)
                for st2, v2 in cl_by_book[b3][:2]:
                    # Exclude if P2 and P3 actually share ANY narrator below pos 0 (except maybe top Companion)!
                    set2 = set(vid_info[v2][5][1:-1])
                    set3 = set(vid_info[p3][5][1:-1])
                    if set2 & set3:
                        continue  # share an interior narrator -> not independent chains!
                    # Pick P1 from another student of CL in a DIFFERENT book (prefer similar book year to b3!)
                    p1_cands = [v for st1, vl in by_stud.items() if st1 != st2 for v in vl if vid_info[v][2] != b3 and vid_info[v][2] != vid_info[o_vid][2]]
                    if not p1_cands:
                        continue
                    v1 = min(p1_cands, key=lambda v: abs(vid_info[v][3] - vid_info[v2][3]))
                    same_comp = int(vid_info[p3][6] in cl_comps)
                    dno = abs(vid_info[v2][4] - vid_info[p3][4])
                    trusted = int(vid_info[v2][7] <= 4 and vid_info[p3][7] <= 4)
                    weak_p3 = int(vid_info[p3][7] >= 7)
                    gid = vid_info[p3][1]
                    quartets.append((cl_id, gid, b3, vid_info[p3][3], dno, same_comp, trusted, weak_p3, v1, v2, p3, o_vid))
                    used_vids.update((v1, v2, p3, o_vid))

    print(f"Built {len(quartets):,} strictly interior-disjoint same-book quartets ({len(used_vids):,} versions) in {time.time() - t0:.1f}s")

    vid_tbl = pd.DataFrame({"version_id": list(used_vids)})
    con.register("sb_vids_e", vid_tbl)
    sdf = con.execute(
        """
        SELECT s.version_id, s.site_no, s.reading_id, s.cls, s.weight
        FROM sites s
        JOIN sb_vids_e u ON s.version_id = u.version_id
        WHERE s.level = 'cluster' AND s.coverage IN ('covered', 'asserted') AND s.reading_id IS NOT NULL
        """
    ).fetchdf()
    # Map version_id -> {site_no: (reading_id, cls, weight)}
    ver_sites: dict[int, dict[int, tuple[int, str, float]]] = defaultdict(dict)
    for vid, sno, rid, cls, wt in zip(sdf["version_id"].values, sdf["site_no"].values, sdf["reading_id"].values, sdf["cls"].values, sdf["weight"].values):
        ver_sites[int(vid)][int(sno)] = (int(rid), str(cls), float(wt) if pd.notna(wt) else 1.0)

    # Stratify counts!
    strata = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    book_counts = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))

    STYLISTIC = {"function_word", "spelling", "prophet_title", "order"}
    SUBSTANTIVE = {"substitution", "addition", "omission", "segment"}

    for cl_id, gid, b3, yr3, dno, same_comp, trusted, weak_p3, v1, v2, v3, vo in quartets:
        s1, s2, s3, so = ver_sites.get(v1), ver_sites.get(v2), ver_sites.get(v3), ver_sites.get(vo)
        if not (s1 and s2 and s3 and so):
            continue
        ab_all = ba_all = 0
        ab_sty = ba_sty = 0
        ab_sub = ba_sub = 0
        for sno, (r3, cls, wt) in s3.items():
            t1 = s1.get(sno)
            if t1 is None:
                continue
            t2 = s2.get(sno)
            if t2 is None or t1[0] == t2[0]:
                continue
            to = so.get(sno)
            if to is None:
                continue
            r1, r2, ro = t1[0], t2[0], to[0]
            if r1 == ro and r2 != ro and r3 == r2:
                ab_all += 1
                if cls in STYLISTIC:
                    ab_sty += 1
                elif cls in SUBSTANTIVE:
                    ab_sub += 1
            elif r2 == ro and r1 != ro and r3 == r1:
                ba_all += 1
                if cls in STYLISTIC:
                    ba_sty += 1
                elif cls in SUBSTANTIVE:
                    ba_sub += 1

        if ab_all + ba_all == 0:
            continue

        def add_s(key: str, ab: int, ba: int) -> None:
            if ab + ba > 0:
                c = strata[key][gid]
                c[0] += ab; c[1] += ba; c[2] += 1

        add_s("ALL_strictly_disjoint", ab_all, ba_all)
        add_s("CLS_stylistic_(func/spell/title)", ab_sty, ba_sty)
        add_s("CLS_substantive_(sub/add/omit)", ab_sub, ba_sub)

        if dno <= 2:
            add_s("DIST_adjacent_(<=2)", ab_all, ba_all)
            add_s("DIST_adjacent_SUBSTANTIVE", ab_sub, ba_sub)
        elif dno <= 20:
            add_s("DIST_near_(3-20)", ab_all, ba_all)
        elif dno <= 100:
            add_s("DIST_medium_(21-100)", ab_all, ba_all)
        else:
            add_s("DIST_far_(>100_diff_chapters!)", ab_all, ba_all)
            add_s("DIST_far_SUBSTANTIVE", ab_sub, ba_sub)

        add_s("COMP_same_companion_(bypass)" if same_comp else "COMP_DIFFERENT_companion!!", ab_all, ba_all)
        if not same_comp:
            add_s("COMP_DIFF_&_FAR(>100)" if dno > 100 else "COMP_DIFF_&_NEAR(<=20)", ab_all, ba_all)
        if trusted:
            add_s("GRADE_both_trusted(<=4)", ab_all, ba_all)
        if weak_p3:
            add_s("GRADE_P3_weak_or_unk(>=7)", ab_all, ba_all)

        if yr3 <= 241:
            add_s("ERA_early_books(<=241)", ab_all, ba_all)
        elif yr3 <= 280:
            add_s("ERA_classic_books(242-280)", ab_all, ba_all)
        elif yr3 <= 360:
            add_s("ERA_middle_books(281-360)", ab_all, ba_all)
        else:
            add_s("ERA_late_books(361+)", ab_all, ba_all)

        bc = book_counts[b3][gid]
        bc[0] += ab_all; bc[1] += ba_all; bc[2] += 1

    rng = np.random.default_rng(42)
    order = [
        "ALL_strictly_disjoint",
        "CLS_stylistic_(func/spell/title)",
        "CLS_substantive_(sub/add/omit)",
        "DIST_adjacent_(<=2)",
        "DIST_adjacent_SUBSTANTIVE",
        "DIST_near_(3-20)",
        "DIST_medium_(21-100)",
        "DIST_far_(>100_diff_chapters!)",
        "DIST_far_SUBSTANTIVE",
        "COMP_same_companion_(bypass)",
        "COMP_DIFFERENT_companion!!",
        "COMP_DIFF_&_NEAR(<=20)",
        "COMP_DIFF_&_FAR(>100)",
        "GRADE_both_trusted(<=4)",
        "GRADE_P3_weak_or_unk(>=7)",
        "ERA_early_books(<=241)",
        "ERA_classic_books(242-280)",
        "ERA_middle_books(281-360)",
        "ERA_late_books(361+)",
    ]
    for k in order:
        nt, nq, ab, ba, D, se, z = bootstrap_D(strata[k], rng)
        print(f"  {k:34s}: themes={nt:4d} q={nq:5,d} ABBA={ab:5,d} BABA={ba:5,d}  D={D:+.4f} ± {se:.4f} (Z={z:+.2f})")

    print("\n--- Per-Book Same-Book Bleed (books with >=40 informative sites) ---")
    brows = []
    for bid, td in book_counts.items():
        nt, nq, ab, ba, D, se, z = bootstrap_D(td, rng)
        if ab + ba >= 40:
            brows.append((bid, book_name.get(bid, ""), nt, ab, ba, D, se, z))
    brows.sort(key=lambda x: x[3] + x[4], reverse=True)
    for bid, nm, nt, ab, ba, D, se, z in brows[:20]:
        print(f"  book {bid:3d} {nm[:34]:34s}: themes={nt:3d} ABBA={ab:4d} BABA={ba:4d}  D={D:+.3f} ± {se:.3f} (Z={z:+.2f})")


def run_part2_fe_tomography() -> None:
    print("\n================================================================================")
    print("2. WITHIN-THEME FIXED-EFFECTS SEISMIC TOMOGRAPHY (Checking the 300-360 AH dip!)")
    print("================================================================================")
    # Re-use probe_a_pairs.parquet? No, we need the edge vectors! Let's run quick check directly on probe_a_pairs
    # Wait: Probe B didn't save X, let's check why 300-360 AH was negative in Probe B!
    # Look at probe_a_pairs.parquet for pairs involving books 300-450 AH vs <300 AH, WITHIN FIXED THEME!
    pdf = pd.read_parquet(LOCAL_DIR / "probe_a_pairs.parquet")
    # Check within-theme FE of sim_u on max_y (book era) at fixed LCA 100-150 & 150-200!
    for llo, lhi in [(100, 150), (150, 200), (200, 250)]:
        sub = pdf[(pdf["lca_dy"] >= llo) & (pdf["lca_dy"] < lhi)].copy()
        sub["sim_fe"] = sub["sim_u"] - sub.groupby(["gid", "lca"])["sim_u"].transform("mean")
        sub["hops_fe"] = sub["hops"] - sub.groupby(["gid", "lca"])["hops"].transform("mean")
        cnt = sub.groupby(["gid", "lca"])["sim_u"].transform("count")
        sub = sub[cnt >= 3]
        print(f"-- Within-(Theme, Exact LCA) FE for LCA {llo}-{lhi} (n={len(sub):,}) --")
        for blo, bhi in [(150, 261), (262, 310), (311, 370), (371, 460), (461, 650)]:
            s = sub[(sub["max_y"] >= blo) & (sub["max_y"] <= bhi)]
            if len(s) >= 50:
                print(f"  max_book_yr {blo}-{bhi}: n={len(s):5,d} delta_hops={s['hops_fe'].mean():+.2f} delta_sim={s['sim_fe'].mean():+.4f}")


def run_part3_true_ghosts() -> None:
    print("\n================================================================================")
    print("3. DISSECTING V2 GHOSTS: LENGTH-ABRIDGEMENT GHOSTS vs TRUE EQUAL-LENGTH GHOSTS!")
    print("================================================================================")
    sb = pd.read_parquet(LOCAL_DIR / "scoreboard_v2_open.parquet")
    len_arr = sb["n_words"].values
    by_arr = sb["book_year"].values
    bid_arr = sb["book_id"].values

    has = sb[(sb["n_earlier"] >= 2) & (sb["copy_of"] < 0) & (sb["n_words"] >= 10)].copy()
    has["ghost_bpw"] = (has["bits_real_chain_phylo"] - has["bits_oracle_best"]) / has["n_words"]
    has["cref_len"] = np.where(has["chain_ref"] >= 0, len_arr[np.maximum(has["chain_ref"], 0)], 0)
    has["oref_len"] = np.where(has["oracle_ref"] >= 0, len_arr[np.maximum(has["oracle_ref"], 0)], 0)
    has["cref_lrat"] = np.minimum(has["n_words"], has["cref_len"]) / np.maximum(1, np.maximum(has["n_words"], has["cref_len"]))
    has["oref_lrat"] = np.minimum(has["n_words"], has["oref_len"]) / np.maximum(1, np.maximum(has["n_words"], has["oref_len"]))
    has["is_ghost"] = (has["oracle_ref"] != has["chain_ref"]) & (has["ghost_bpw"] >= 2.0)

    sg = has[has["is_ghost"]]
    print(f"Strong ghosts (>=2.0 bpw gain, >=10 words): {len(sg):,} / {len(has):,} ({len(sg)/len(has)*100:.2f}%)")
    print(f"  Mean len ratio with chain_ref : {sg['cref_lrat'].mean():.3f} (median {sg['cref_lrat'].median():.3f})")
    print(f"  Mean len ratio with oracle_ref: {sg['oref_lrat'].mean():.3f} (median {sg['oref_lrat'].median():.3f})")
    print(f"  Fraction where chain_ref was SEVERELY shorter/longer (cref_lrat < 0.65): {(sg['cref_lrat'] < 0.65).mean()*100:.1f}%")

    # Now isolate TRUE GHOSTS where chain_ref HAS comparable length (cref_lrat >= 0.75)!!
    eq_has = has[has["cref_lrat"] >= 0.75]
    true_g = eq_has[eq_has["is_ghost"]]
    print(f"\nTRUE EQUAL-LENGTH GHOSTS (cref_lrat >= 0.75, gain >= 2.0 bpw): {len(true_g):,} / {len(eq_has):,} ({len(true_g)/len(eq_has)*100:.2f}%)")
    print(f"  Share where oracle shares NO chain ancestor: {(true_g['oracle_lca_rawi'] < 0).mean()*100:.1f}%")
    print(f"  Median chain_lca_dy={true_g[true_g['chain_lca_dy']>0]['chain_lca_dy'].median():.0f} vs oracle_lca_dy={true_g[true_g['oracle_lca_dy']>0]['oracle_lca_dy'].median():.0f}")
    # Check by chain_lca_dy
    for label, m in [
        ("No chain LCA", eq_has["chain_lca_rawi"] < 0),
        ("LCA <100", (eq_has["chain_lca_dy"] > 0) & (eq_has["chain_lca_dy"] < 100)),
        ("LCA 100-149", (eq_has["chain_lca_dy"] >= 100) & (eq_has["chain_lca_dy"] < 150)),
        ("LCA 150-199", (eq_has["chain_lca_dy"] >= 150) & (eq_has["chain_lca_dy"] < 200)),
        ("LCA 200-249", (eq_has["chain_lca_dy"] >= 200) & (eq_has["chain_lca_dy"] < 250)),
        ("LCA 250+", eq_has["chain_lca_dy"] >= 250),
    ]:
        s = eq_has[m]
        if len(s) >= 50:
            print(f"  {label:14s}: n={len(s):6,d} true_ghost_rate={s['is_ghost'].mean()*100:5.2f}% mean_ghost_bpw={s['ghost_bpw'].mean():+.3f}")


def main() -> None:
    con = get_con(4)
    run_part1_same_book_dissection(con)
    run_part2_fe_tomography()
    run_part3_true_ghosts()


if __name__ == "__main__":
    main()
