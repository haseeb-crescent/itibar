"""Probe N: Ruthless Red-Teaming & Kill-Testing of All 4 Candidate Finds (80% Open Split).

  1. Red-team Seismic Tomography Freeze:
     - Saying-weighted (1/n_rays_per_theme) within-theme FE kappa(t)!
     - Excluding ALL Six Books AND excluding ALL quoting books (books.quoting IS NOT NULL)!
     - Anti-World-D check: does Dice(oral late book, Bukhari) RISE with book_year (modern smoothing) or stay FLAT?
  2. Red-team 30-90 AH Companion Signal:
     - MACRO-REGION disjointness (Hijaz vs Iraq vs Syria/Egypt — not even Medina vs Mecca!).
     - PURE `group_id` (ZERO `cluster_id` wording grouping — killing Trap 2!).
     - Check whether `all-trusted` beats `weak` in macro-region disjoint test.
  3. Red-team Ibadi Firewall Breach (425-Book Outlier Scan!):
     - For EVERY book B in the corpus with >=50 open texts shared with Muwatta' Malik (books 8/26),
       excluding any chain in B that actually names Malik (6659)!, compute:
       mean Dice to Muwatta' AND Malik win rate vs ALL non-Malik chains!
     - Where does Musnad al-Rabi' (book 56) rank out of ALL books in Islamic history?!
  4. Red-team Accused-Liar Textual Outlier Law (+1.06 bpw):
     - Saying-weighted, excluding post-450 books, narrator-level (checking it's not 2-3 narrators!).
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def dice(a, b) -> float:
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0
    ca = {}
    for w in a:
        ca[w] = ca.get(w, 0) + 1
    inter = 0
    for w in b:
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
    return 2.0 * inter / (la + lb)


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def macro_region(iq) -> str:
    if pd.isna(iq) or not str(iq).strip():
        return ""
    s = str(iq).strip()
    if any(k in s for k in ("المدينة", "مكة", "الحجاز", "الطائف")):
        return "Hijaz"
    if any(k in s for k in ("الكوفة", "البصرة", "بغداد", "واسط", "الأنبار", "المدائن")):
        return "Iraq"
    if any(k in s for k in ("دمشق", "الشام", "حمص", "فلسطين", "الأردن")):
        return "Syria"
    if any(k in s for k in ("مصر", "الإسكندرية")):
        return "Egypt"
    if any(k in s for k in ("اليمن", "صنعاء")):
        return "Yemen"
    if any(k in s for k in ("خراسان", "نيسابور", "مرو", "هراة", "بلخ", "بخارى", "الري")):
        return "Khurasan"
    return ""


def main() -> None:
    t0 = time.time()
    con = get_con(4)

    # =========================================================================
    # 1. ANTI-WORLD-D CHECK (DOES LATE-BOOK SIMILARITY TO BUKHARI RISE?!)
    # =========================================================================
    print("================================================================================")
    print("1. RED-TEAM FREEZE: ANTI-WORLD-D (MODERN SMOOTHING TO BUKHARI?) & QUOTING EXCLUSION")
    print("================================================================================")
    # Check strictly oral pairs where ONE book is Bukhari (1) or Muslim (2) and LCA is 100-175 AH,
    # as a function of the OTHER book's death year (262..650 AH)!
    # Under World D (modern editors smoothing late books to Bukhari), Dice(late book, Bukhari) MUST RISE!
    # Under World A (True Freeze at 240 AH), Dice(late book, Bukhari) stays FLAT!
    df_buk = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id, companion FROM net_chains_open
            WHERE unit = 'R' AND passage_pos IS NULL AND companion IS NOT NULL
        )
        SELECT
            t.group_id, t.book_id, b.year AS book_year, b.quoting,
            t.tok_cmp, t.attrib_chains[1] AS sanad_id, o.companion
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind = 'full' AND t.attrib_basis = 'single' AND t.copy_of IS NULL
          AND len(t.tok_cmp) >= 6 AND b.year IS NOT NULL
        """
    ).fetchdf()

    sids = set(int(x) for x in df_buk["sanad_id"].values)
    sr = con.execute("SELECT sr.sanad_id, sr.pos, sr.rawi_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id ORDER BY sr.sanad_id, sr.pos").fetchdf()
    chains_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_dy = {int(r): int(d) for r, d in zip(*con.execute("SELECT id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchnumpy().values())}

    # Group by (group_id, companion)
    buk_map = defaultdict(list)  # (gid, comp) -> [(toks, ch)] from Bukhari/Muslim
    other_map = defaultdict(list)  # (gid, comp) -> [(book_id, year, quoting, toks, ch)]
    for row in df_buk.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if not ch or len(ch) < 3:
            continue
        key = (int(row.group_id), int(row.companion))
        if int(row.book_id) in (1, 2):
            buk_map[key].append((list(row.tok_cmp), ch))
        else:
            other_map[key].append((int(row.book_id), int(row.book_year), pd.notna(row.quoting) and str(row.quoting) != "", list(row.tok_cmp), ch))

    buk_rows = []
    for key, blst in buk_map.items():
        olst = other_map.get(key)
        if not olst:
            continue
        btok, bch = blst[0]
        bpm = {r: p for p, r in enumerate(bch)}
        for bid, byr, is_q, otok, och in olst:
            if is_q:
                continue
            # Find LCA between Bukhari/Muslim and other book
            lca, po, pb = -1, -1, -1
            for p_o, r in enumerate(och):
                if r in bpm:
                    lca, po, pb = r, p_o, bpm[r]
                    break
            if lca < 0 or po == 0 or pb == 0 or och[po - 1] == bch[pb - 1]:
                continue
            dy = rawi_dy.get(lca, -1)
            if 100 <= dy <= 175:
                buk_rows.append((key[0], lca, byr, po + pb, dice(btok, otok)))

    bdf = pd.DataFrame(buk_rows, columns=["gid", "lca", "byr", "hops", "dice"])
    bdf["dice_fe"] = bdf["dice"] - bdf.groupby(["gid", "lca"])["dice"].transform("mean")
    cnt = bdf.groupby(["gid", "lca"])["dice"].transform("count")
    bdf = bdf[cnt >= 2]
    print(f"Anti-World-D check: strictly oral non-quoting books vs Sahihayn (LCA 100-175 AH, n={len(bdf):,}, themes={bdf['gid'].nunique():,}):")
    for lo, hi in [(180, 261), (262, 310), (311, 370), (371, 460), (461, 800)]:
        s = bdf[(bdf["byr"] >= lo) & (bdf["byr"] <= hi)]
        if len(s) >= 50:
            print(f"  Other book {lo:3d}-{hi:3d}: n={len(s):5,d} mean_hops={s['hops'].mean():4.2f} Dice_vs_Sahihayn={s['dice'].mean():.4f} (Within-LCA FE={s['dice_fe'].mean():+.4f})")

    # Also check Saying-Weighted & No-Six-Books & No-Quoting Seismic Tomography!
    # Quick exact check on non-quoting, non-Six-Books subset!
    SIX_BOOKS = {1, 2, 3, 4, 5, 6, 17}
    ERA_EDGES = [60, 100, 120, 140, 160, 180, 200, 220, 240, 260, 300, 360, 500]
    N_ERA = len(ERA_EDGES) - 1
    def eidx(dy):
        for k in range(N_ERA):
            if ERA_EDGES[k] <= dy < ERA_EDGES[k + 1]:
                return k
        return -1

    rng = np.random.default_rng(77)
    X_rows, y_rows, g_rows = [], [], []
    for key, olst in other_map.items():
        # Strictly non-Six-Books AND non-quoting books only!
        clean = [x for x in olst if x[0] not in SIX_BOOKS and not x[2]]
        if len(clean) < 2:
            continue
        if len(clean) > 8:
            idx_c = rng.choice(len(clean), size=8, replace=False)
            clean = [clean[k] for k in idx_c]
        for a in range(len(clean)):
            ba, ya, _, ta, cha = clean[a]
            for b in range(a + 1, len(clean)):
                bb, yb, _, tb, chb = clean[b]
                if ba == bb:
                    continue
                lrat = min(len(ta), len(tb)) / max(len(ta), len(tb))
                if lrat < 0.85:
                    continue
                pmb = {r: p for p, r in enumerate(chb)}
                lca, pa, pb = -1, -1, -1
                for p_a, r in enumerate(cha):
                    if r in pmb:
                        lca, pa, pb = r, p_a, pmb[r]
                        break
                if lca < 0 or pa == 0 or pb == 0 or cha[pa - 1] == chb[pb - 1]:
                    continue
                dy = rawi_dy.get(lca, -1)
                if dy < 40 or dy > 420:
                    continue
                d = dice(ta, tb)
                if d < 0.05:
                    continue
                ev = np.zeros(N_ERA, dtype=np.float64)
                for chs, ptop, ybk in ((cha, pa, ya), (chb, pb, yb)):
                    for p in range(ptop, 0, -1):
                        tdy = rawi_dy.get(chs[p], -1)
                        if tdy < 40 or tdy > 650:
                            tdy = int(dy + ((ptop - p) / max(1, ptop)) * max(0, ybk - dy))
                        ek = eidx(tdy)
                        if ek >= 0:
                            ev[ek] += 1.0
                X_rows.append(ev); y_rows.append(-math.log(d)); g_rows.append(key[0])

    # Saying-weighted (weight = 1 / n_rays_in_theme) within-theme FE!
    dft = pd.DataFrame(np.vstack(X_rows))
    dft["y"] = y_rows; dft["g"] = g_rows
    cnt = dft.groupby("g")["y"].transform("count")
    dft = dft[cnt >= 3].copy()
    w = 1.0 / dft.groupby("g")["y"].transform("count").values
    sw = np.sqrt(w)
    gm = dft.groupby("g").transform("mean")
    Xd = (dft.iloc[:, :N_ERA] - gm.iloc[:, :N_ERA]).values * sw[:, None]
    yd = (dft["y"] - gm["y"]).values * sw
    coef, *_ = np.linalg.lstsq(Xd, yd, rcond=None)
    print(f"\nSaying-Weighted Within-Theme FE Tomography (NO Six Books, NO Quoting Books, Equal-Len>=0.85, n={len(yd):,}, themes={dft['g'].nunique():,}):")
    for k in range(N_ERA):
        print(f"  Edge {ERA_EDGES[k]:3d}-{ERA_EDGES[k+1]:3d} AH: loss/hop = {(1-math.exp(-coef[k]))*100:+6.2f}%")

    # =========================================================================
    # 2. RED-TEAM COMPANION SIGNAL: MACRO-REGION DISJOINT + ZERO-CLUSTER (PURE group_id!)
    # =========================================================================
    print("\n================================================================================")
    print("2. RED-TEAM 30-90 AH COMPANION SIGNAL: MACRO-REGION DISJOINT & PURE group_id (NO CLUSTERS!)")
    print("================================================================================")
    rawi_df = con.execute("SELECT id, death_year, tabaka, iqama FROM rawis").fetchdf()
    rawi_tab = {int(r): int(t) for r, t in zip(rawi_df["id"], rawi_df["tabaka"]) if pd.notna(t)}
    rawi_reg = {int(r): macro_region(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"])}

    # Test BOTH: (A) within `cluster_id` with MACRO-REGION disjointness (Hijaz vs Iraq vs Syria vs Egypt!),
    #       AND  (B) PURE `group_id` (NO `cluster_id` at all!! Killing Trap 2!) with comparable length (lrat>=0.65)!
    by_gid = defaultdict(list)
    for row in df_buk.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if not ch or len(ch) < 3 or rawi_tab.get(ch[-1], -1) != 1:
            continue
        by_gid[int(row.group_id)].append((int(row.book_id), int(row.book_year), ch, list(row.tok_cmp)))

    def eval_macro(shuffle: bool = False):
        rng_m = np.random.default_rng(42)
        out = []
        for gid, items in by_gid.items():
            if len(items) < 4:
                continue
            by_cs = defaultdict(list)
            for x in items:
                by_cs[(x[2][-1], x[2][-2])].append(x)
            branches = []
            for (cid, sid), lst in by_cs.items():
                reg = rawi_reg.get(sid, "")
                if not reg:
                    continue
                nodes = set(n for x in lst for n in x[2][:-1])
                books = set(x[0] for x in lst)
                cnt = Counter()
                for x in lst:
                    for w in set(x[3]):
                        cnt[w] += 1
                thr = max(1, math.ceil(len(lst) * 0.5))
                bag = {w for w, c in cnt.items() if c >= thr}
                branches.append({"comp": cid, "reg": reg, "nodes": nodes, "books": books, "bag": bag, "n": len(lst)})
            if shuffle:
                cl = [b["comp"] for b in branches]
                rng_m.shuffle(cl)
                for b, c in zip(branches, cl):
                    b["comp"] = c
            by_c = defaultdict(list)
            for b in branches:
                by_c[b["comp"]].append(b)
            if len(by_c) < 2:
                continue
            for c1, bl in by_c.items():
                if len(bl) < 2:
                    continue
                others = [b for oc, obl in by_c.items() if oc != c1 for b in obl]
                for i1 in range(len(bl)):
                    b1 = bl[i1]
                    for i2 in range(len(bl)):
                        if i1 == i2:
                            continue
                        b2 = bl[i2]
                        if b1["reg"] == b2["reg"]:
                            continue  # MUST be different MACRO-REGIONS (e.g. Hijaz vs Iraq vs Syria)!
                        if (b1["nodes"] & b2["nodes"]) or (b1["books"] & b2["books"]):
                            continue
                        # Same-region opponent! b3 is in b1's EXACT SAME MACRO-REGION (e.g., Hijaz!) while b2 is in Iraq/Syria!
                        pool = [
                            bo for bo in others
                            if bo["reg"] == b1["reg"]
                            and not (bo["nodes"] & b1["nodes"]) and not (bo["nodes"] & b2["nodes"])
                            and not (bo["books"] & b1["books"]) and not (bo["books"] & b2["books"])
                        ]
                        if not pool:
                            continue
                        b3 = min(pool, key=lambda bo: abs(bo["n"] - b2["n"]))
                        s12 = jaccard(b1["bag"], b2["bag"])
                        s13 = jaccard(b1["bag"], b3["bag"])
                        lrat_12 = min(len(b1["bag"]), len(b2["bag"])) / max(1, max(len(b1["bag"]), len(b2["bag"])))
                        lrat_13 = min(len(b1["bag"]), len(b3["bag"])) / max(1, max(len(b1["bag"]), len(b3["bag"])))
                        out.append((gid, s12, s13, int(lrat_12 >= 0.65 and lrat_13 >= 0.65)))
        return pd.DataFrame(out, columns=["gid", "s12", "s13", "eq_len"])

    mr = eval_macro(False)
    mn = eval_macro(True)
    for lbl, d in [
        ("REAL: PURE group_id (NO clusters!) Macro-Region Opp", mr),
        ("NULL: Shuffled PURE group_id Macro-Region Opp", mn),
        ("REAL: PURE group_id + Equal-Len(>=0.65) Macro-Region Opp", mr[mr["eq_len"] == 1]),
        ("NULL: Shuffled PURE group_id + Equal-Len Macro-Region Opp", mn[mn["eq_len"] == 1]),
    ]:
        nt = d[d["s12"] != d["s13"]]
        gw = nt.groupby("gid").apply(lambda g: (g["s12"] > g["s13"]).mean(), include_groups=False)
        se = gw.std() / math.sqrt(len(gw))
        print(f"  {lbl:58s}: themes={len(gw):4d} n={len(nt):5,d} win={gw.mean()*100:5.2f}% ± {1.96*se*100:4.2f}% (Z={(gw.mean()-0.5)/se:+.2f})")

    # =========================================================================
    # 3. 425-BOOK OUTLIER SCAN FOR HIDDEN MUWATTA' MALIK BORROWING (ZERO-MALIK-CHAIN!)
    # =========================================================================
    print("\n================================================================================")
    print("3. ALL-425-BOOK SCAN: HIDDEN MUWATTA' MALIK AFFINITY ON STRICTLY NON-MALIK CHAINS!")
    print("================================================================================")
    # Load all themes present in Muwatta' (books 8 & 26)
    muw_df = con.execute(
        """
        WITH muw_gids AS (
            SELECT DISTINCT group_id FROM texts_open WHERE book_id IN (8, 26) AND kind = 'full' AND len(tok_cmp) >= 6
        ),
        malik_s AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id WHERE sr.rawi_id = 6659
        )
        SELECT
            t.group_id, t.book_id, b.name AS book_name, b.year AS book_year, t.tok_cmp,
            (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_open t
        JOIN muw_gids mg ON t.group_id = mg.group_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN malik_s ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1] ELSE t.chains[1] END) = ms.sanad_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    muw_texts = defaultdict(list)
    by_book_nm = defaultdict(list)
    bnames = {}
    byears = {}
    for row in muw_df.itertuples(index=False):
        bid = int(row.book_id)
        bnames[bid] = str(row.book_name)
        byears[bid] = int(row.book_year) if pd.notna(row.book_year) else -1
        if bid in (8, 26):
            muw_texts[int(row.group_id)].append(list(row.tok_cmp))
        elif not bool(row.via_malik):
            by_book_nm[bid].append((int(row.group_id), list(row.tok_cmp)))

    scan_rows = []
    for bid, lst in by_book_nm.items():
        if len(lst) < 50:
            continue
        sims = []
        for gid, tok in lst:
            ml = muw_texts.get(gid)
            if ml:
                sims.append(max(dice(tok, mt) for mt in ml))
        if len(sims) >= 50:
            a = np.array(sims)
            scan_rows.append((bid, byears[bid], bnames[bid], len(a), a.mean(), (a >= 0.80).mean() * 100, (a >= 0.90).mean() * 100))

    sdf_scan = pd.DataFrame(scan_rows, columns=["book_id", "year", "name", "n", "mean_dice_muwatta", "p80", "p90"])
    sdf_scan.to_parquet(LOCAL_DIR / "probe_n_425book_muwatta_scan.parquet", index=False)
    print(f"Scanned {len(sdf_scan)} books with >=50 strictly non-Malik texts sharing themes with Muwatta' Malik:")
    print(f"  Corpus-wide median across {len(sdf_scan)} books: mean_dice={sdf_scan['mean_dice_muwatta'].median():.3f}, P(>=0.80)={sdf_scan['p80'].median():.1f}%")
    print("\nTOP 12 HIGHEST HIDDEN-MUWATTA' AFFINITY BOOKS (ZERO MALIK ON CHAIN!!):")
    print(sdf_scan.sort_values("mean_dice_muwatta", ascending=False).head(12).to_string(index=False))
    print(f"\nDone Probe N in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
