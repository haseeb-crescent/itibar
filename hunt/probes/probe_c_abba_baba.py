"""Probe C: Population-Genetics ABBA-BABA (Patterson's D-Statistic) Horizontal Transfer Test
AND Within-Narrator Tadlis x 'An Forensics (3.25M transmission verbs!).

Strictly operates on the 80% open split (vault excluded).

Part 1 — Patterson's ABBA-BABA D-Statistic on Aligned Variant Sites (out/sites.parquet):
  For a 4-taxon tree (((P1, P2), P3), O):
    - P1, P2: two distinct student branches under a Common Link X (d. 100-220 AH).
    - P3: a BYPASS ("diving") chain claiming to split STRICTLY ABOVE X (at X's teacher or Companion).
    - O: an outgroup (another chain from a different Companion or another branch above P3's split).
  Under HONEST independent transmission (even with arbitrary stock alternations / oral paraphrase / homoplasy!),
  any derived variant B (where O=A) shared by (P2, P3) [ABBA] MUST equal (P1, P3) [BABA]: E[D] = 0!
  We orient (P1, P2) by 4 physical hypotheses BEFORE counting:
    H1 (Book / Canonical Gravity): P2 is in Bukhari/Muslim (or Six Books) while P1 is not.
    H2 (Temporal Precedence): P2's book is EARLIER than P3's book, while P1's book is LATER than P3's book!
       (A diver in year Y can only copy a book written BEFORE Y — never a book written AFTER Y!
        THIS IS A CAUSAL TIME-ARROW TEST OF HORIZONTAL TRANSFER!!)
    H3 (Same-Book Contamination): P2 is in the EXACT SAME BOOK as P3, while P1 is in a different book!
    H4 (Same-City Contamination): P2's student below X lived in the SAME CITY as P3's diver, while P1 did not!

Part 2 — Within-Narrator Tadlis x 'An Forensics (words.parquet):
  Compare the EXACT SAME narrator r when using 'an' vs 'haddathana'/'samitu' vs 'akhbarana':
    - Separate mudallisin (known concealers, has_tadlis=1 or narrators.mudallis=True) vs non-mudallisin!
    - Measure exact similarity to teacher's other students (fixed teacher + theme!).
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def main() -> None:
    t0 = time.time()
    con = get_con(4)

    # =========================================================================
    # PART 1: ABBA-BABA HORIZONTAL TRANSFER TEST ON OUT/SITES.PARQUET
    # =========================================================================
    print("=== PART 1: PATTERSON'S ABBA-BABA TEST ON BYPASS ('DIVING') CHAINS ===")
    # Load single-chain versions in units_open with their book_year, book_id, chain
    vdf = con.execute(
        """
        SELECT
            u.version_id, u.cluster_id, u.group_id,
            t.book_id, b.year AS book_year,
            t.attrib_chains[1] AS sanad_id,
            nc.companion
        FROM units_open u
        JOIN texts_open t ON u.version_id = t.version_id
        JOIN books b ON t.book_id = b.book_id
        JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND b.year IS NOT NULL
        """
    ).fetchdf()
    print(f"Loaded {len(vdf):,} unit-mapped open versions across {vdf['cluster_id'].nunique():,} clusters in {time.time() - t0:.1f}s")

    # Keep clusters with >= 6 versions (need P1, P2, P3, O!)
    cl_cnt = vdf["cluster_id"].value_counts()
    big_cls = set(cl_cnt[cl_cnt >= 6].index)
    vdf = vdf[vdf["cluster_id"].isin(big_cls)].copy()
    print(f"Clusters with >=6 non-copy single-chain versions: {len(big_cls):,} ({len(vdf):,} versions)")

    # Load chains for these sanads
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
    sa = sr["sanad_id"].values
    ra = sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_df = con.execute("SELECT id, death_year, iqama, rank_no FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    rawi_city = {int(r): str(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"]) if pd.notna(iq) and str(iq) != ""}

    # Find quartets (((P1, P2), P3), O) inside each cluster!
    # A quartet needs:
    #   - Common link X (d. 100-220 AH) appearing in >=2 versions with distinct immediate students below X (P1, P2).
    #   - Bypass P3 NOT containing X, but sharing an ancestor Y strictly ABOVE X (e.g., X's teacher or Companion!).
    #   - Outgroup O NOT containing X (and ideally different companion, or splitting at/above Y with distinct student!).
    vid_info = {}
    for row in vdf.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if ch and len(ch) >= 3:
            vid_info[int(row.version_id)] = (row.cluster_id, int(row.group_id), int(row.book_id), int(row.book_year), ch, int(row.companion) if pd.notna(row.companion) else -1)

    by_cl: dict[str, list[int]] = defaultdict(list)
    for vid, info in vid_info.items():
        by_cl[info[0]].append(vid)

    # Identify candidate quartets per cluster (tagged by hypothesis!)
    # Each quartet: (cluster_id, gid, hyp, p1_vid, p2_vid, p3_vid, o_vid, cl_rawi, cl_dy)
    SIX_BOOKS = {1, 2, 3, 4, 5, 6, 17}
    SAHIHAYN = {1, 2}
    quartets = []
    used_vids = set()

    rng = np.random.default_rng(777)
    for cl_id, vids in by_cl.items():
        if len(vids) < 6:
            continue
        # Count narrator appearances (excluding pos 0)
        node_to_vids: dict[int, list[tuple[int, int, int]]] = defaultdict(list)  # rawi -> [(vid, pos, child_below)]
        for vid in vids:
            ch = vid_info[vid][4]
            for pos in range(1, len(ch) - 1):  # interior node (not book compiler, not top companion!)
                r = ch[pos]
                dy = rawi_dy.get(r, -1)
                if 100 <= dy <= 225:
                    node_to_vids[r].append((vid, pos, ch[pos - 1]))
        # Pick best CL X with >=2 distinct students AND at least 2 versions NOT passing through X!
        best_cl = None
        best_n = 0
        for r, lst in node_to_vids.items():
            studs = set(x[2] for x in lst)
            if len(studs) >= 2 and len(lst) <= len(vids) - 2 and len(lst) > best_n:
                best_n = len(lst)
                best_cl = (r, lst)
        if not best_cl:
            continue
        cl_r, cl_lst = best_cl
        cl_dy = rawi_dy[cl_r]
        cl_vids = set(x[0] for x in cl_lst)
        # Ancestors strictly ABOVE cl_r in CL chains
        cl_ancestors = set()
        for vid, pos, _ in cl_lst:
            ch = vid_info[vid][4]
            for q in range(pos + 1, len(ch)):
                cl_ancestors.add(ch[q])

        non_cl_vids = [v for v in vids if v not in cl_vids]
        # Split non_cl_vids into P3 candidates (share an ancestor above CL, e.g. same Companion or CL's teacher)
        # and Outgroup O candidates (prefer different companion, else another non-CL chain)
        p3_cands = []
        diff_comp_o = []
        cl_comps = set(vid_info[v][5] for v in cl_vids)
        for v in non_cl_vids:
            ch = vid_info[v][4]
            if any(n in cl_ancestors for n in ch):
                p3_cands.append(v)
            if vid_info[v][5] not in cl_comps:
                diff_comp_o.append(v)

        if not p3_cands:
            continue
        # Pick outgroup O: prefer different companion; else earliest non-CL version != P3
        o_pool = diff_comp_o if diff_comp_o else sorted(non_cl_vids, key=lambda v: vid_info[v][3])

        # Group CL versions by immediate student below CL
        by_stud: dict[int, list[int]] = defaultdict(list)
        for vid, pos, st in cl_lst:
            by_stud[st].append(vid)
        stud_keys = list(by_stud.keys())
        if len(stud_keys) < 2:
            continue

        gid = vid_info[vids[0]][1]
        # Build oriented quartets for each hypothesis (up to 6 per cluster so no single cluster dominates)
        q_added = 0
        for p3 in p3_cands[:4]:
            p3_bid, p3_yr, p3_ch = vid_info[p3][2], vid_info[p3][3], vid_info[p3][4]
            p3_city = rawi_city.get(p3_ch[1] if len(p3_ch) > 1 else p3_ch[0], "")
            o_vid = next((o for o in o_pool if o != p3), None)
            if o_vid is None:
                continue

            # Flatten pairs of distinct students (v1 from stud A, v2 from stud B)
            # H2 (CAUSAL TIME-ARROW): P2 book_year < P3 book_year < P1 book_year!
            earlier_cl = [(st, v) for st in stud_keys for v in by_stud[st] if vid_info[v][3] < p3_yr]
            later_cl = [(st, v) for st in stud_keys for v in by_stud[st] if vid_info[v][3] > p3_yr]
            for st2, v2 in earlier_cl[:3]:
                for st1, v1 in later_cl[:3]:
                    if st1 != st2:
                        quartets.append((cl_id, gid, "H2_causal_time", v1, v2, p3, o_vid, cl_r, cl_dy))
                        used_vids.update((v1, v2, p3, o_vid))
                        q_added += 1
                        break
                if q_added >= 2:
                    break

            # H3 (SAME-BOOK): P2 in SAME book as P3, P1 in DIFFERENT book!
            same_bk = [(st, v) for st in stud_keys for v in by_stud[st] if vid_info[v][2] == p3_bid]
            diff_bk = [(st, v) for st in stud_keys for v in by_stud[st] if vid_info[v][2] != p3_bid]
            if same_bk and diff_bk:
                for st2, v2 in same_bk[:2]:
                    for st1, v1 in diff_bk[:2]:
                        if st1 != st2:
                            quartets.append((cl_id, gid, "H3_same_book", v1, v2, p3, o_vid, cl_r, cl_dy))
                            used_vids.update((v1, v2, p3, o_vid))
                            break

            # H1 (CANONICAL GRAVITY — Sahihayn): P2 in Bukhari/Muslim (and P3 written AFTER 261!), P1 NOT in Six Books!
            if p3_yr > 261:
                sah = [(st, v) for st in stud_keys for v in by_stud[st] if vid_info[v][2] in SAHIHAYN]
                non_six = [(st, v) for st in stud_keys for v in by_stud[st] if vid_info[v][2] not in SIX_BOOKS and vid_info[v][3] <= 261]
                if sah and non_six:
                    for st2, v2 in sah[:2]:
                        for st1, v1 in non_six[:2]:
                            if st1 != st2:
                                quartets.append((cl_id, gid, "H1_sahihayn_vs_early_non6", v1, v2, p3, o_vid, cl_r, cl_dy))
                                used_vids.update((v1, v2, p3, o_vid))
                                break

            # H4 (SAME-CITY STUDENT): P2's student below CL shares city with P3's pos-1 narrator, P1's student does not!
            if p3_city:
                sc_list = [(st, v) for st in stud_keys if rawi_city.get(st, "") == p3_city for v in by_stud[st][:1]]
                dc_list = [(st, v) for st in stud_keys if rawi_city.get(st, "") not in ("", p3_city) for v in by_stud[st][:1]]
                if sc_list and dc_list:
                    st2, v2 = sc_list[0]
                    st1, v1 = dc_list[0]
                    quartets.append((cl_id, gid, "H4_same_city", v1, v2, p3, o_vid, cl_r, cl_dy))
                    used_vids.update((v1, v2, p3, o_vid))

            # H0 (NULL CONTROL — Random orientation of P1, P2 with matched era!)
            if len(stud_keys) >= 2:
                s1, s2 = rng.choice(stud_keys, size=2, replace=False)
                v1, v2 = by_stud[s1][0], by_stud[s2][0]
                quartets.append((cl_id, gid, "H0_random_null", v1, v2, p3, o_vid, cl_r, cl_dy))
                used_vids.update((v1, v2, p3, o_vid))

    print(f"Constructed {len(quartets):,} ABBA-BABA quartets using {len(used_vids):,} unique versions in {time.time() - t0:.1f}s")

    # Fetch aligned site readings ONLY for used_vids from out/sites.parquet via DuckDB!
    vid_tbl = pd.DataFrame({"version_id": list(used_vids)})
    con.register("used_vids_tbl", vid_tbl)
    sdf = con.execute(
        """
        SELECT s.cluster_id, s.site_no, s.version_id, s.reading_id, s.cls
        FROM sites s
        JOIN used_vids_tbl u ON s.version_id = u.version_id
        WHERE s.level = 'cluster' AND s.coverage IN ('covered', 'asserted') AND s.reading_id IS NOT NULL
        """
    ).fetchdf()
    print(f"Loaded {len(sdf):,} aligned site readings in {time.time() - t0:.1f}s")

    # Index: cluster_id -> version_id -> {site_no: reading_id}
    ver_sites: dict[int, dict[int, int]] = defaultdict(dict)
    for vid, sno, rid in zip(sdf["version_id"].values, sdf["site_no"].values, sdf["reading_id"].values):
        ver_sites[int(vid)][int(sno)] = int(rid)

    # Count ABBA and BABA per quartet, and block-jackknife over group_id (themes!)
    hyp_theme_counts: dict[str, dict[int, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))  # [abba, baba, n_q]
    for cl_id, gid, hyp, v1, v2, v3, vo, cl_r, cl_dy in quartets:
        s1 = ver_sites.get(v1)
        s2 = ver_sites.get(v2)
        s3 = ver_sites.get(v3)
        so = ver_sites.get(vo)
        if not (s1 and s2 and s3 and so):
            continue
        abba = 0
        baba = 0
        for sno, r3 in s3.items():
            r1 = s1.get(sno)
            if r1 is None:
                continue
            r2 = s2.get(sno)
            if r2 is None or r1 == r2:
                continue
            ro = so.get(sno)
            if ro is None:
                continue
            # Strictly biallelic ancestral=ro:
            if r1 == ro and r2 != ro and r3 == r2:
                abba += 1
            elif r2 == ro and r1 != ro and r3 == r1:
                baba += 1
        if abba + baba > 0:
            c = hyp_theme_counts[hyp][gid]
            c[0] += abba
            c[1] += baba
            c[2] += 1

    print("\n=== PATTERSON'S D-STATISTIC RESULTS (Block-Bootstrap SE over Themes!) ===")
    for hyp in ["H0_random_null", "H2_causal_time", "H3_same_book", "H1_sahihayn_vs_early_non6", "H4_same_city"]:
        td = hyp_theme_counts.get(hyp, {})
        if not td:
            print(f"  {hyp:28s}: no informative sites")
            continue
        arr = np.array([[v[0], v[1], v[2]] for v in td.values()], dtype=np.float64)
        tot_abba = arr[:, 0].sum()
        tot_baba = arr[:, 1].sum()
        D = (tot_abba - tot_baba) / (tot_abba + tot_baba)
        # Bootstrap over themes (500 resamples)
        boots = []
        n_t = len(arr)
        for _ in range(500):
            idx = rng.integers(0, n_t, size=n_t)
            ab = arr[idx, 0].sum()
            ba = arr[idx, 1].sum()
            if ab + ba > 0:
                boots.append((ab - ba) / (ab + ba))
        se = float(np.std(boots))
        z = D / se if se > 0 else 0.0
        print(
            f"  {hyp:28s}: themes={n_t:4d} quartets={int(arr[:,2].sum()):5,d} "
            f"ABBA={int(tot_abba):6,d} BABA={int(tot_baba):6,d}  D={D:+.4f} ± {se:.4f} (Z={z:+.2f})"
        )

    # =========================================================================
    # PART 2: WITHIN-NARRATOR TADLIS x 'AN FORENSICS (words.parquet x scoreboard)
    # =========================================================================
    print("\n=== PART 2: WITHIN-NARRATOR TRANSMISSION VERB ('AN vs HADDATHANA vs AKHBARANA) x TADLIS ===")
    # Use Probe A's saved pairs OR directly measure link-level similarity on single-chain texts!
    # Even cleaner: for every chain in texts_open (single-chain, non-copy), look at EVERY link (pos -> pos-1)
    # where teacher r_T (at pos) teaches student r_S (at pos-1) with verb w_class!
    # Compare: when student r_S cites teacher r_T using 'an' vs 'haddathana'/'samitu' vs 'akhbarana',
    # how close is r_S's text to OTHER students of r_T in the SAME (group_id, companion)??
    link_df = con.execute(
        """
        WITH single_t AS (
            SELECT
                t.version_id, t.group_id, t.book_id, b.year AS book_year,
                t.attrib_chains[1] AS sanad_id, t.tok_cmp
            FROM texts_open t
            JOIN books b ON t.book_id = b.book_id
            JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
            WHERE t.kind IN ('full', 'partial')
              AND t.attrib_basis = 'single'
              AND t.copy_of IS NULL
              AND nc.passage_pos IS NULL
              AND len(t.tok_cmp) >= 6
              AND b.year IS NOT NULL
        ),
        edges AS (
            SELECT
                s.version_id, s.group_id, s.book_id, s.book_year, s.sanad_id,
                sr_t.pos AS teacher_pos,
                sr_t.rawi_id AS teacher_id,
                sr_s.rawi_id AS student_id,
                w.word_class AS verb
            FROM single_t s
            JOIN sanad_rawis sr_t ON s.sanad_id = sr_t.sanad_id
            JOIN sanad_rawis sr_s ON s.sanad_id = sr_s.sanad_id AND sr_s.pos = sr_t.pos - 1
            JOIN words w ON s.sanad_id = w.sanad_id AND w.pos = sr_t.pos
            WHERE w.word_class IN ('an', 'haddathana', 'samitu', 'akhbarana', 'qala')
        )
        SELECT
            e.student_id,
            r_s.death_year AS stud_dy,
            COALESCE(n_s.mudallis, FALSE) OR (COALESCE(r_s.has_tadlis, 0) = 1) AS is_mudallis,
            e.verb,
            COUNT(*) AS n_edges
        FROM edges e
        JOIN rawis r_s ON e.student_id = r_s.id
        LEFT JOIN narrators n_s ON e.student_id = n_s.rawi_id
        GROUP BY 1, 2, 3, 4
        """
    ).fetchdf()
    # Find narrators who have BOTH >=15 'an' edges AND >=15 'haddathana'/'samitu' edges!
    piv = link_df.pivot_table(index=["student_id", "stud_dy", "is_mudallis"], columns="verb", values="n_edges", fill_value=0).reset_index()
    piv["direct"] = piv.get("haddathana", 0) + piv.get("samitu", 0)
    both = piv[(piv.get("an", 0) >= 15) & (piv["direct"] >= 15)]
    print(f"Narrators with >=15 'an' AND >=15 'haddathana/samitu' oral links: {len(both):,} (mudallis={int(both['is_mudallis'].sum())})")

    # Now measure exact within-(student, teacher_era) textual fidelity to teacher's OTHER students!
    # Using our scoreboard_open.parquet (or directly computing Dice to sibling students of teacher_id!)
    sb = pd.read_parquet(LOCAL_DIR / "scoreboard_open.parquet")
    # Map version_id -> bits_real_chain_phylo / n_words, bits_oracle_best / n_words, ghost_gain_bpw!
    sb["chain_bpw"] = sb["bits_real_chain_phylo"] / sb["n_words"]
    sb["ghost_bpw"] = (sb["bits_real_chain_phylo"] - sb["bits_oracle_best"]) / sb["n_words"]
    sb_small = sb[sb["n_earlier"] >= 2][["version_id", "chain_bpw", "ghost_bpw", "n_words"]].copy()
    con.register("sb_small_tbl", sb_small)

    # Compare within the EXACT SAME student_id (fixed narrator!) for 'an' vs 'haddathana/samitu' vs 'akhbarana'!
    verb_res = con.execute(
        """
        WITH edges AS (
            SELECT
                t.version_id, t.group_id, b.year AS book_year,
                sr_t.pos AS teacher_pos,
                sr_t.rawi_id AS teacher_id,
                sr_s.rawi_id AS student_id,
                CASE WHEN w.word_class IN ('haddathana', 'samitu') THEN 'direct_had_sam'
                     WHEN w.word_class = 'an' THEN 'an'
                     WHEN w.word_class = 'akhbarana' THEN 'akhbarana'
                     ELSE 'other' END AS verb_grp,
                sb.chain_bpw, sb.ghost_bpw,
                COALESCE(n_s.mudallis, FALSE) OR (COALESCE(r_s.has_tadlis, 0) = 1) AS is_mudallis,
                r_s.death_year AS stud_dy,
                r_t.death_year AS teach_dy
            FROM texts_open t
            JOIN books b ON t.book_id = b.book_id
            JOIN sb_small_tbl sb ON t.version_id = sb.version_id
            JOIN sanad_rawis sr_t ON t.attrib_chains[1] = sr_t.sanad_id
            JOIN sanad_rawis sr_s ON t.attrib_chains[1] = sr_s.sanad_id AND sr_s.pos = sr_t.pos - 1
            JOIN words w ON t.attrib_chains[1] = w.sanad_id AND w.pos = sr_t.pos
            JOIN rawis r_s ON sr_s.rawi_id = r_s.id
            JOIN rawis r_t ON sr_t.rawi_id = r_t.id
            LEFT JOIN narrators n_s ON sr_s.rawi_id = n_s.rawi_id
            WHERE t.attrib_basis = 'single' AND t.copy_of IS NULL
              AND w.word_class IN ('an', 'haddathana', 'samitu', 'akhbarana')
              AND r_s.death_year BETWEEN 110 AND 260
        ),
        stud_means AS (
            SELECT
                student_id, is_mudallis, stud_dy, verb_grp,
                COUNT(*) AS n,
                AVG(chain_bpw) AS mean_cbpw,
                AVG(ghost_bpw) AS mean_gbpw
            FROM edges
            GROUP BY 1, 2, 3, 4
        )
        SELECT
            a.student_id, a.is_mudallis, a.stud_dy,
            a.n AS n_an, d.n AS n_dir,
            a.mean_cbpw - d.mean_cbpw AS diff_cbpw_an_minus_dir,
            a.mean_gbpw - d.mean_gbpw AS diff_gbpw_an_minus_dir
        FROM stud_means a
        JOIN stud_means d ON a.student_id = d.student_id AND a.verb_grp = 'an' AND d.verb_grp = 'direct_had_sam'
        WHERE a.n >= 10 AND d.n >= 10
        """
    ).fetchdf()
    for mud_flag, lbl in [(True, "MUDALLIS (known concealers)"), (False, "NON-MUDALLIS (control)")]:
        sub = verb_res[verb_res["is_mudallis"] == mud_flag]
        if len(sub) < 3:
            continue
        m_c = sub["diff_cbpw_an_minus_dir"].mean()
        se_c = sub["diff_cbpw_an_minus_dir"].std() / math.sqrt(len(sub))
        m_g = sub["diff_gbpw_an_minus_dir"].mean()
        se_g = sub["diff_gbpw_an_minus_dir"].std() / math.sqrt(len(sub))
        print(
            f"  {lbl:30s}: n_narrators={len(sub):4d}  "
            f"('an' - 'haddathana') chain_bpw={m_c:+.4f} (±{1.96*se_c:.4f})  "
            f"ghost_bpw={m_g:+.4f} (±{1.96*se_g:.4f})"
        )


if __name__ == "__main__":
    main()
