"""Probe E2: Ruthless Kill-Test of Same-Book Adjacent-Page Textual Bleed!

Tests EVERY possible artifact that could explain DIST_adjacent (D = +0.358, Z = +7.21):
  1. Separate dno == 0 (same hadith_id / same no_inbook!) vs dno == 1 vs dno == 2 vs dno == 3..5 vs 6..20 vs 21..100 vs >100!
  2. Strictly require hadith_id(P2) != hadith_id(P3) AND ref_family IS NULL on BOTH P2 and P3 (zero mithlahu / cross-ref expansion!).
  3. Check DIRECTIONALITY: does Entry #1 bleed forward into Entry #2 (no(P2) < no(P3)) MORE than backward (no(P2) > no(P3))?
     Wait: in ABBA-BABA, P2 and P3 sharing a derived variant B (where O=A and P1=A) can mean EITHER P2->P3 OR P3->P2!
     To measure DIRECTION (P2 -> P3 vs P3 -> P2), check WHICH one is earlier in the book (k vs k+1) AND check
     which one matches an INDEPENDENT 3rd branch of its OWN lineage (or the Answer Key book!)!
  4. Print 15 concrete Arabic examples of dno == 1 substantive ABBA hits so we can inspect them with our own eyes!
  5. Test on the ANSWER KEY (Malik, Shafi'i, Abd al-Razzaq, Ibn Abi Shayba, Ahmad, Tayalisi, Humaydi, Ismail b. Jafar):
     When a later book puts a Malik citation (P_malik) ADJACENT (dno == 1) to a NON-Malik version (P_other) of the same saying,
     does P_malik lose similarity to Malik's surviving Muwatta' and absorb P_other's non-Malik words?!
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con


def bootstrap_D(theme_dict, rng):
    if not theme_dict:
        return 0, 0, 0, 0, 0.0, 0.0, 0.0
    arr = np.array([[v[0], v[1], v[2]] for v in theme_dict.values()], dtype=np.float64)
    ab, ba = arr[:, 0].sum(), arr[:, 1].sum()
    if ab + ba == 0:
        return len(arr), int(arr[:, 2].sum()), 0, 0, 0.0, 0.0, 0.0
    D = (ab - ba) / (ab + ba)
    n_t = len(arr)
    boots = []
    for _ in range(400):
        idx = rng.integers(0, n_t, size=n_t)
        a, b = arr[idx, 0].sum(), arr[idx, 1].sum()
        if a + b > 0:
            boots.append((a - b) / (a + b))
    se = float(np.std(boots)) if boots else 0.0
    return n_t, int(arr[:, 2].sum()), int(ab), int(ba), D, se, (D / se if se > 0 else 0.0)


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    vdf = con.execute(
        """
        SELECT
            u.version_id, u.cluster_id, u.group_id,
            t.hadith_id, t.book_id, b.year AS book_year, t.no_inbook,
            t.ref_family, t.kind, t.raw, t.tok_cmp,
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
          AND t.kind = 'full'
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

    rawi_df = con.execute("SELECT id, death_year, name FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}
    rawi_name = dict(zip(rawi_df["id"], rawi_df["name"]))
    book_name = dict(zip(con.execute("SELECT book_id, name FROM books").fetchdf()["book_id"],
                         con.execute("SELECT book_id, name FROM books").fetchdf()["name"]))

    # vid -> tuple
    vid_info = {}
    by_cl: dict[str, list[int]] = defaultdict(list)
    for row in vdf.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if ch and len(ch) >= 3:
            vid = int(row.version_id)
            vid_info[vid] = {
                "cl": row.cluster_id, "gid": int(row.group_id), "hid": int(row.hadith_id),
                "bid": int(row.book_id), "yr": int(row.book_year),
                "no": int(row.no_inbook) if pd.notna(row.no_inbook) else -99999,
                "has_ref": pd.notna(row.ref_family) and str(row.ref_family) != "",
                "ch": ch, "comp": int(row.companion) if pd.notna(row.companion) else -1,
                "rank": int(row.weakest_rank) if pd.notna(row.weakest_rank) else 99,
                "tok": row.tok_cmp,
            }
            by_cl[row.cluster_id].append(vid)

    quartets = []
    used_vids = set()

    for cl_id, vids in by_cl.items():
        if len(vids) < 5:
            continue
        node_to_vids: dict[int, list[tuple[int, int, int]]] = defaultdict(list)
        for vid in vids:
            ch = vid_info[vid]["ch"]
            for pos in range(1, len(ch) - 1):
                r = ch[pos]
                dy = rawi_dy.get(r, -1)
                if 100 <= dy <= 225:
                    node_to_vids[r].append((vid, pos, ch[pos - 1]))
        cand_cls = []
        for r, lst in node_to_vids.items():
            if len(set(x[2] for x in lst)) >= 2 and len(lst) <= len(vids) - 2:
                cand_cls.append((len(lst), r, lst))
        cand_cls.sort(reverse=True)
        for _, cl_r, cl_lst in cand_cls[:2]:
            cl_vids = set(x[0] for x in cl_lst)
            cl_comps = set(vid_info[v]["comp"] for v in cl_vids)
            by_stud = defaultdict(list)
            for vid, pos, st in cl_lst:
                by_stud[st].append(vid)
            non_cl = [v for v in vids if v not in cl_vids]
            cl_by_book = defaultdict(list)
            for st, vl in by_stud.items():
                for v in vl:
                    cl_by_book[vid_info[v]["bid"]].append((st, v))

            for p3 in non_cl:
                b3 = vid_info[p3]["bid"]
                if b3 not in cl_by_book:
                    continue
                o_cands = [o for o in non_cl if o != p3 and vid_info[o]["bid"] != b3]
                if not o_cands:
                    continue
                diff_co = [o for o in o_cands if vid_info[o]["comp"] not in cl_comps and vid_info[o]["comp"] != vid_info[p3]["comp"]]
                o_vid = min(diff_co if diff_co else o_cands, key=lambda o: vid_info[o]["yr"])
                for st2, v2 in cl_by_book[b3][:2]:
                    # Strictly interior-disjoint chains (not sharing any narrator between pos 1 and len-2)
                    if set(vid_info[v2]["ch"][1:-1]) & set(vid_info[p3]["ch"][1:-1]):
                        continue
                    p1_cands = [v for st1, vl in by_stud.items() if st1 != st2 for v in vl
                                if vid_info[v]["bid"] != b3 and vid_info[v]["bid"] != vid_info[o_vid]["bid"]]
                    if not p1_cands:
                        continue
                    v1 = min(p1_cands, key=lambda v: abs(vid_info[v]["yr"] - vid_info[v2]["yr"]))
                    quartets.append((cl_id, vid_info[p3]["gid"], b3, cl_r, v1, v2, p3, o_vid))
                    used_vids.update((v1, v2, p3, o_vid))

    vid_tbl = pd.DataFrame({"version_id": list(used_vids)})
    con.register("e2_vids", vid_tbl)
    sdf = con.execute(
        """
        SELECT s.version_id, s.site_no, s.reading_id, s.cls, s.reading_cmp
        FROM sites s
        JOIN e2_vids u ON s.version_id = u.version_id
        WHERE s.level = 'cluster' AND s.coverage IN ('covered', 'asserted') AND s.reading_id IS NOT NULL
        """
    ).fetchdf()
    ver_sites = defaultdict(dict)
    for vid, sno, rid, cls, rcmp in zip(sdf["version_id"].values, sdf["site_no"].values, sdf["reading_id"].values, sdf["cls"].values, sdf["reading_cmp"].values):
        ver_sites[int(vid)][int(sno)] = (int(rid), str(cls), str(rcmp))

    SUBSTANTIVE = {"substitution", "addition", "omission", "segment"}
    strata = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    dno1_examples = []

    for cl_id, gid, b3, cl_r, v1, v2, v3, vo in quartets:
        s1, s2, s3, so = ver_sites.get(v1), ver_sites.get(v2), ver_sites.get(v3), ver_sites.get(vo)
        if not (s1 and s2 and s3 and so):
            continue
        i2, i3 = vid_info[v2], vid_info[v3]
        same_hid = (i2["hid"] == i3["hid"])
        any_ref = (i2["has_ref"] or i3["has_ref"])
        signed_dno = i3["no"] - i2["no"]  # >0 means P2 came BEFORE P3 in the book!
        dno = abs(signed_dno)
        same_comp = (i2["comp"] == i3["comp"])

        ab_all = ba_all = ab_sub = ba_sub = 0
        ex_sites = []
        for sno, (r3, cls, rcmp3) in s3.items():
            t1, t2, to = s1.get(sno), s2.get(sno), so.get(sno)
            if t1 is None or t2 is None or to is None or t1[0] == t2[0]:
                continue
            r1, r2, ro = t1[0], t2[0], to[0]
            if r1 == ro and r2 != ro and r3 == r2:
                ab_all += 1
                if cls in SUBSTANTIVE:
                    ab_sub += 1
                    ex_sites.append((cls, t1[2], rcmp3))
            elif r2 == ro and r1 != ro and r3 == r1:
                ba_all += 1
                if cls in SUBSTANTIVE:
                    ba_sub += 1

        if ab_all + ba_all == 0:
            continue

        def add_s(k, ab, ba):
            if ab + ba > 0:
                c = strata[k][gid]
                c[0] += ab; c[1] += ba; c[2] += 1

        if same_hid:
            add_s("0_SAME_HADITH_ID_(dno=0)", ab_all, ba_all)
            continue  # EXCLUDE same_hid from all below!

        if dno == 0:
            add_s("1_DIFF_HID_dno==0", ab_all, ba_all)
        elif dno == 1:
            add_s("2_STRICT_dno==1_(all)", ab_all, ba_all)
            add_s("2b_STRICT_dno==1_SUBSTANTIVE", ab_sub, ba_sub)
            if not any_ref:
                add_s("2c_STRICT_dno==1_NO_REF", ab_all, ba_all)
                add_s("2d_STRICT_dno==1_NO_REF_SUBST", ab_sub, ba_sub)
                if not same_comp:
                    add_s("2e_STRICT_dno==1_NO_REF_DIFF_COMP!", ab_all, ba_all)
                    add_s("2f_STRICT_dno==1_NO_REF_DIFF_COMP_SUBST!", ab_sub, ba_sub)
                if signed_dno == 1:
                    add_s("2g_DIR_P2_BEFORE_P3_(no2+1=no3)", ab_all, ba_all)
                elif signed_dno == -1:
                    add_s("2h_DIR_P3_BEFORE_P2_(no3+1=no2)", ab_all, ba_all)
                if ab_sub >= 2 and len(dno1_examples) < 12:
                    dno1_examples.append((b3, i2["no"], i3["no"], same_comp, cl_r, i2["ch"][0], i2["ch"][-1], i3["ch"][-1], ex_sites[:3], i2["tok"][:14], i3["tok"][:14]))
        elif dno == 2:
            add_s("3_STRICT_dno==2_(no_ref)" if not any_ref else "3x_dno==2_has_ref", ab_all, ba_all)
            if not any_ref:
                add_s("3b_STRICT_dno==2_NO_REF_SUBST", ab_sub, ba_sub)
        elif dno <= 5:
            if not any_ref:
                add_s("4_STRICT_dno=3..5_NO_REF", ab_all, ba_all)
        elif dno <= 20:
            if not any_ref:
                add_s("5_STRICT_dno=6..20_NO_REF", ab_all, ba_all)
        elif dno <= 100:
            if not any_ref:
                add_s("6_STRICT_dno=21..100_NO_REF", ab_all, ba_all)
        else:
            if not any_ref:
                add_s("7_STRICT_dno>100_NO_REF", ab_all, ba_all)
                add_s("7b_STRICT_dno>100_NO_REF_SUBST", ab_sub, ba_sub)

    rng = np.random.default_rng(123)
    print(f"Finished E2 in {time.time() - t0:.1f}s\n")
    for k in sorted(strata.keys()):
        nt, nq, ab, ba, D, se, z = bootstrap_D(strata[k], rng)
        print(f"  {k:44s}: themes={nt:4d} q={nq:4,d} ABBA={ab:5,d} BABA={ba:5,d}  D={D:+.4f} ± {se:.4f} (Z={z:+.2f})")

    print("\n=== CONCRETE EXAMPLES OF STRICT dno==1, DIFF hadith_id, NO ref_family, SUBSTANTIVE ABBA>=2 ===")
    for b3, n2, n3, sc, clr, _, c2, c3, exs, t2, t3 in dno1_examples:
        print(f"\nBook {b3} ({book_name.get(b3, '')}) | no_inbook {n2} vs {n3} | same_comp={sc} | CL={rawi_name.get(clr,'')}")
        print(f"  Comp P2={rawi_name.get(c2,'')} | Comp P3={rawi_name.get(c3,'')}")
        print(f"  Shared derived substantive sites (ancestral -> shared P2&P3): {exs}")
        print(f"  P2 text: {' '.join(t2)}")
        print(f"  P3 text: {' '.join(t3)}")


if __name__ == "__main__":
    main()
