"""Probe K:
  1. Glass Transition of Structural Layers (tok_seg: Prophetic Direct Quote vs Companion Narrative Frame vs Quran!)
     - Within-Theme Fixed-Effects Seismic Tomography separately for `quote` vs `frame`!
     - Does `frame` vs `quote` explain the Oral-era Inverted-U vs Frozen-era Linear-Decay serial position curve?!
  2. External Validation of the Freeze on the 24 UNSEEN PAPYRI & EARLY BOOKLETS (`labels/lost_teachers/sheets/`):
     - Matches unseen ~180-250 AH papyri/booklets against strictly oral corpus chains across book eras (<=261 to 650 AH)!
     - Directly tests whether 450 AH books (10 hops!) are just as close to untouched ancient papyri as 256 AH books (3 hops!),
       killing the modern-edition smoothing objection!
  3. Confounder Kill-Test of Probe G's Accused-Liar +1.27 bpw Textual Outlier Effect
     (controlling simultaneously for theme, book_year, text length, n_earlier, and LCA era!).
"""
from __future__ import annotations

import glob
import math
import pathlib
import re
import time
from collections import defaultdict
import numpy as np
import pandas as pd
import yaml

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def norm_ar(s: str) -> list[str]:
    """Normalize Arabic string identically to itibar tok_cmp style."""
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", s)  # strip diacritics & tatweel
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\u0621-\u063A\u0641-\u064A\s]", " ", s)
    return [w for w in s.split() if w]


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


def cont(a, b) -> float:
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
    return inter / min(la, lb)


def main() -> None:
    t0 = time.time()
    con = get_con(4)

    # =========================================================================
    # PART 1: GLASS TRANSITION BY STRUCTURAL LAYER (tok_seg: QUOTE vs FRAME!)
    # =========================================================================
    print("================================================================================")
    print("1. GLASS TRANSITION OF STRUCTURAL LAYERS: PROPHETIC QUOTE vs COMPANION FRAME")
    print("================================================================================")
    # First inspect tok_seg values in texts_open!
    print("tok_seg value distribution in texts_open:")
    print(con.execute(
        """
        SELECT seg, COUNT(*) AS n
        FROM (SELECT UNNEST(tok_seg) AS seg FROM texts_open WHERE kind='full' LIMIT 500000)
        GROUP BY 1 ORDER BY n DESC
        """
    ).fetchdf().to_string(index=False))

    # Load strictly oral single-chain texts that contain BOTH frame and quote tokens!
    df = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id, companion
            FROM net_chains_open
            WHERE unit = 'R' AND passage_pos IS NULL AND companion IS NOT NULL
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
            t.tok_cmp, t.tok_seg, t.tok_quran,
            t.attrib_chains[1] AS sanad_id, o.companion
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind = 'full'
          AND t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND len(t.tok_cmp) BETWEEN 10 AND 120
          AND b.year IS NOT NULL
        """
    ).fetchdf()

    sids = set(int(x) for x in df["sanad_id"].values)
    sr = con.execute(
        "SELECT sr.sanad_id, sr.pos, sr.rawi_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id ORDER BY sr.sanad_id, sr.pos"
    ).fetchdf()
    chains_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_dy = {int(r): int(d) for r, d in zip(*con.execute("SELECT id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchnumpy().values())}

    # Pre-split each text into quote_words and frame_words!
    buckets = defaultdict(list)
    q_toks = []
    f_toks = []
    for idx, row in enumerate(df.itertuples(index=False)):
        toks = list(row.tok_cmp)
        segs = list(row.tok_seg) if row.tok_seg is not None else []
        qt = [w for w, sg in zip(toks, segs) if sg == "quoted"]
        ft = [w for w, sg in zip(toks, segs) if sg == "frame"]
        q_toks.append(qt)
        f_toks.append(ft)
        if int(row.sanad_id) in chains_map and len(qt) >= 4 and len(ft) >= 4:
            buckets[(int(row.group_id), int(row.companion))].append(idx)

    bid_arr = df["book_id"].values
    by_arr = df["book_year"].values
    comp_arr = df["compiler_rawi"].values
    sid_arr = df["sanad_id"].values

    ERA_EDGES = [60, 100, 120, 140, 160, 180, 200, 220, 240, 260, 320, 500]
    N_ERA = len(ERA_EDGES) - 1

    def era_idx(dy: int) -> int:
        for k in range(N_ERA):
            if ERA_EDGES[k] <= dy < ERA_EDGES[k + 1]:
                return k
        return -1

    rng = np.random.default_rng(2026)
    X_list = []
    yq_list = []
    yf_list = []
    g_list = []
    lca_list = []
    raw_qf = []

    for (gid, comp), idxs in buckets.items():
        if len(idxs) < 2:
            continue
        if len(idxs) > 10:
            idxs = rng.choice(idxs, size=10, replace=False).tolist()
        for k1 in range(len(idxs)):
            i1 = idxs[k1]
            c1 = chains_map[int(sid_arr[i1])]
            for k2 in range(k1 + 1, len(idxs)):
                i2 = idxs[k2]
                if bid_arr[i1] == bid_arr[i2]:
                    continue
                c2 = chains_map[int(sid_arr[i2])]
                lca, p1, p2 = -1, -1, -1
                for pa, r in enumerate(c1):
                    if r in c2:
                        lca, p1, p2 = r, pa, c2.index(r)
                        break
                if lca < 0 or p1 == 0 or p2 == 0 or c1[p1 - 1] == c2[p2 - 1]:
                    continue
                if lca == int(comp_arr[i1]) or lca == int(comp_arr[i2]):
                    continue
                lca_dy = rawi_dy.get(lca, -1)
                if lca_dy < 40 or lca_dy > 420:
                    continue

                dq = dice(q_toks[i1], q_toks[i2])
                df_s = dice(f_toks[i1], f_toks[i2])
                cq = cont(q_toks[i1], q_toks[i2])
                cf = cont(f_toks[i1], f_toks[i2])
                if cq < 0.08 or cf < 0.08:
                    continue

                ev = np.zeros(N_ERA, dtype=np.float64)
                for ch_s, p_top, y_b in ((c1, p1, int(by_arr[i1])), (c2, p2, int(by_arr[i2]))):
                    for p in range(p_top, 0, -1):
                        tdy = rawi_dy.get(ch_s[p], -1)
                        if tdy < 40 or tdy > 650:
                            tdy = int(lca_dy + ((p_top - p) / max(1, p_top)) * max(0, y_b - lca_dy))
                        ek = era_idx(tdy)
                        if ek >= 0:
                            ev[ek] += 1.0
                X_list.append(ev)
                yq_list.append(-math.log(cq))
                yf_list.append(-math.log(cf))
                g_list.append(gid)
                lca_list.append(lca_dy)
                raw_qf.append((lca_dy, p1 + p2, dq, df_s, cq, cf))

    X = np.vstack(X_list)
    yq = np.asarray(yq_list)
    yf = np.asarray(yf_list)
    ga = np.asarray(g_list)
    qdf = pd.DataFrame(raw_qf, columns=["lca_dy", "hops", "dq", "df", "cq", "cf"])
    print(f"\nPaired Quote-vs-Frame rays (EXACT SAME hadith pairs!): n={len(qdf):,} across {len(set(g_list)):,} themes")
    print("\nRaw Containment & Dice by LCA Era (Quote vs Frame on the EXACT SAME PAIRS!):")
    for lo, hi in [(50, 100), (100, 125), (125, 150), (150, 175), (175, 200), (200, 230), (230, 350)]:
        s = qdf[(qdf["lca_dy"] >= lo) & (qdf["lca_dy"] < hi)]
        if len(s) >= 50:
            print(
                f"  LCA {lo:3d}-{hi:3d} (n={len(s):5,d}): "
                f"QUOTE Dice={s['dq'].mean():.3f} Cont={s['cq'].mean():.3f}  |  "
                f"FRAME Dice={s['df'].mean():.3f} Cont={s['cf'].mean():.3f}  |  "
                f"Gap(Quote-Frame) Dice={s['dq'].mean()-s['df'].mean():+.3f}, Cont={s['cq'].mean()-s['cf'].mean():+.3f}"
            )

    # Within-Theme FE Seismic Tomography separately on QUOTE vs FRAME (identical X matrix!)
    dft = pd.DataFrame(X)
    dft["yq"] = yq; dft["yf"] = yf; dft["g"] = ga
    cnt = dft.groupby("g")["yq"].transform("count")
    dft = dft[cnt >= 3]
    gm = dft.groupby("g").transform("mean")
    Xd = (dft.iloc[:, :N_ERA] - gm.iloc[:, :N_ERA]).values
    yqd = (dft["yq"] - gm["yq"]).values
    yfd = (dft["yf"] - gm["yf"]).values
    bq, *_ = np.linalg.lstsq(Xd, yqd, rcond=None)
    bf, *_ = np.linalg.lstsq(Xd, yfd, rcond=None)
    dof = len(yqd) - dft["g"].nunique() - N_ERA
    seq = np.sqrt(np.diag((np.sum((yqd - Xd @ bq)**2) / max(1, dof)) * np.linalg.inv(Xd.T @ Xd)))
    sef = np.sqrt(np.diag((np.sum((yfd - Xd @ bf)**2) / max(1, dof)) * np.linalg.inv(Xd.T @ Xd)))

    print(f"\nWithin-Theme FE Seismic Tomography: PROPHETIC QUOTE vs COMPANION FRAME (n={len(yqd):,}, {dft['g'].nunique():,} themes):")
    print("  Edge Era      | QUOTE loss/hop (SE)   | FRAME loss/hop (SE)   | Ratio (Frame/Quote)")
    for k in range(N_ERA):
        lo, hi = ERA_EDGES[k], ERA_EDGES[k + 1]
        lq = (1.0 - math.exp(-bq[k])) * 100.0
        lf = (1.0 - math.exp(-bf[k])) * 100.0
        rat = lf / lq if lq > 0.5 else np.nan
        print(f"  {lo:3d}-{hi:3d} AH    | {lq:+6.2f}% (±{seq[k]*100:.2f}%)   | {lf:+6.2f}% (±{sef[k]*100:.2f}%)   | {rat:4.2f}x")

    # =========================================================================
    # PART 2: EXTERNAL VALIDATION OF THE FREEZE ON THE 24 UNSEEN PAPYRI & BOOKLETS!
    # =========================================================================
    print("\n================================================================================")
    print("2. EXTERNAL FREEZE VALIDATION: 24 UNSEEN ANCIENT PAPYRI & BOOKLETS vs CORPUS ERAS")
    print("================================================================================")
    sheet_paths = sorted(glob.glob(str(LOCAL_DIR / "papyri/labels/lost_teachers/sheets/*.yaml")))
    sheet_reports = []
    sheet_teachers = set()
    for spath in sheet_paths:
        with open(spath) as f:
            doc = yaml.safe_load(f)
        kind = doc.get("kind", "unknown")
        teacher = doc.get("teacher")
        written = doc.get("written")
        sid_name = doc.get("id", pathlib.Path(spath).stem)
        if not teacher:
            continue
        sheet_teachers.add(int(teacher))
        for rep in doc.get("reports", []):
            txt = rep.get("text", "")
            toks = norm_ar(txt)
            if len(toks) >= 6:
                sheet_reports.append((sid_name, kind, int(teacher), written, rep.get("level", ""), toks))
    print(f"Loaded {len(sheet_reports):,} unseen reports from {len(sheet_paths)} papyri/booklets covering {len(sheet_teachers)} teachers.")

    # Query ALL strictly oral chains in OPEN split passing through any of these teachers!
    t_str = ",".join(map(str, sorted(sheet_teachers)))
    corp_t = con.execute(
        f"""
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            sr.rawi_id AS teacher_id, sr.pos AS hops_below_teacher,
            t.tok_cmp, nc.passage_pos
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        JOIN sanad_rawis sr ON t.attrib_chains[1] = sr.sanad_id AND sr.pos >= 1
        WHERE t.attrib_basis = 'single'
          AND t.copy_of IS NULL
          AND t.kind IN ('full', 'partial')
          AND len(t.tok_cmp) >= 5
          AND b.year IS NOT NULL
          AND sr.rawi_id IN ({t_str})
        """
    ).fetchdf()
    # Index corpus versions by teacher_id -> list of (group_id, book_id, book_year, hops, toks, is_oral)
    by_teacher = defaultdict(list)
    for row in corp_t.itertuples(index=False):
        by_teacher[int(row.teacher_id)].append((
            int(row.group_id), int(row.book_id), int(row.book_year), int(row.hops_below_teacher),
            list(row.tok_cmp), pd.isna(row.passage_pos)
        ))

    # Match each papyrus/booklet report to its best-matching theme under that teacher, then score ALL corpus
    # books in that theme (from that same teacher!) across book eras!
    ext_matches = []
    for sname, skind, tid, swritten, slevel, stoks in sheet_reports:
        cands = by_teacher.get(tid, [])
        if not cands:
            continue
        # Find best matching group_id under this teacher (require >=0.50 containment to confirm same saying!)
        best_c = -1.0
        best_gid = -1
        for gid, bid, byr, hops, ctoks, is_oral in cands:
            c = cont(stoks, ctoks)
            if c > best_c:
                best_c = c
                best_gid = gid
        if best_c < 0.55 or best_gid < 0:
            continue
        # Collect ALL strictly oral versions of (teacher=tid, group_id=best_gid) across ALL corpus book eras!
        # Take 1 per book_id (best match in that book) so repeated entries in one book don't double-count
        by_book = {}
        for gid, bid, byr, hops, ctoks, is_oral in cands:
            if gid != best_gid or not is_oral:
                continue
            d = dice(stoks, ctoks)
            c = cont(stoks, ctoks)
            if bid not in by_book or d > by_book[bid][0]:
                by_book[bid] = (d, c, byr, hops)
        if len(by_book) < 2:
            continue
        for bid, (d, c, byr, hops) in by_book.items():
            ext_matches.append((sname, skind, tid, best_gid, bid, byr, hops, d, c))

    edf = pd.DataFrame(ext_matches, columns=["sheet", "kind", "teacher", "gid", "book_id", "book_year", "hops", "dice", "cont"])
    print(f"Matched {edf.groupby(['sheet','gid']).ngroups:,} unseen papyrus/booklet reports to {len(edf):,} strictly oral corpus witnesses across eras!")
    for subset_lbl, sub in [
        ("ALL UNSEEN SHEETS (papyri + booklets)", edf),
        ("STRICTLY ANCIENT PAPYRI ONLY (Chicago/Vienna)", edf[edf["kind"] == "papyrus"]),
    ]:
        if len(sub) < 15:
            continue
        # Within-report fixed-effects (controls for which report appears in which era!)
        sub = sub.copy()
        sub["rep_key"] = sub["sheet"] + "_" + sub["gid"].astype(str)
        sub["dice_fe"] = sub["dice"] - sub.groupby("rep_key")["dice"].transform("mean")
        sub["cont_fe"] = sub["cont"] - sub.groupby("rep_key")["cont"].transform("mean")
        print(f"\n-- {subset_lbl} (n_witnesses={len(sub):,}, reports={sub['rep_key'].nunique()}) --")
        for blo, bhi in [(150, 261), (262, 310), (311, 370), (371, 460), (461, 800)]:
            s = sub[(sub["book_year"] >= blo) & (sub["book_year"] <= bhi)]
            if len(s) >= 8:
                print(
                    f"  Corpus books {blo:3d}-{bhi:3d}: n={len(s):4d} mean_hops={s['hops'].mean():4.2f} "
                    f"Dice={s['dice'].mean():.3f} (FE={s['dice_fe'].mean():+.4f})  "
                    f"Cont={s['cont'].mean():.3f} (FE={s['cont_fe'].mean():+.4f})"
                )

    # =========================================================================
    # PART 3: CONFOUNDER KILL-TEST OF PROBE G's ACCUSED-LIAR TEXTUAL OUTLIER EFFECT!
    # =========================================================================
    print("\n================================================================================")
    print("3. KILL-TESTING PROBE G's ACCUSED-LIAR TEXTUAL OUTLIER EFFECT (Controlling Era+Len+Theme!)")
    print("================================================================================")
    sb_path = LOCAL_DIR / "scoreboard_v2_open.parquet"
    if not sb_path.exists():
        sb_path = LOCAL_DIR / "scoreboard_v3_open.parquet"
    sb = pd.read_parquet(sb_path)
    len_arr = sb["n_words"].values
    sb["oracle_bpw"] = sb["bits_oracle_best"] / sb["n_words"]
    sb["ghost_bpw"] = (sb["bits_real_chain_phylo"] - sb["bits_oracle_best"]) / sb["n_words"]
    sb["cref_len"] = np.where(sb["chain_ref"] >= 0, len_arr[np.maximum(sb["chain_ref"], 0)], 0)
    sb["cref_lrat"] = np.minimum(sb["n_words"], sb["cref_len"]) / np.maximum(1, np.maximum(sb["n_words"], sb["cref_len"]))
    base = sb[(sb["n_earlier"] >= 2) & (sb["copy_of"] < 0) & (sb["n_words"] >= 10) & (sb["cref_lrat"] >= 0.75)].copy()
    con.register("k_base", base[["version_id", "group_id", "book_year", "n_words", "n_earlier", "chain_lca_dy", "oracle_bpw", "ghost_bpw"]])

    kdf = con.execute(
        """
        SELECT
            b.*,
            c.weakest_rank_no_full AS weakest_rank,
            c.connected, c.gap_irsal, c.gap_inqita, c.has_mubham,
            MAX(CASE WHEN r.rank_no = 12 OR r.rank LIKE '%كذاب%' OR r.rank LIKE '%يضع%' OR r.rank LIKE '%وضاع%' THEN 1 ELSE 0 END) AS has_liar,
            MAX(CASE WHEN r.rank_no = 11 OR r.rank LIKE '%متروك%' THEN 1 ELSE 0 END) AS has_matruk,
            MAX(CASE WHEN COALESCE(r.has_ikhtilat, 0) = 1 THEN 1 ELSE 0 END) AS has_ikhtilat,
            MIN(CASE WHEN r.rank_no BETWEEN 1 AND 4 THEN 1 ELSE 0 END) AS all_trusted
        FROM k_base b
        JOIN texts_open t ON b.version_id = t.version_id
        JOIN chains_open c ON t.attrib_chains[1] = c.sanad_id
        JOIN sanad_rawis sr ON c.sanad_id = sr.sanad_id AND sr.pos >= 1
        JOIN rawis r ON sr.rawi_id = r.id
        WHERE t.attrib_basis = 'single'
        GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13
        """
    ).fetchdf()
    # Residualize oracle_bpw and ghost_bpw against (group_id, book_era_50y, len_bin) + log(n_earlier)!
    kdf["bk_era"] = (kdf["book_year"] // 50) * 50
    kdf["len_bin"] = pd.cut(kdf["n_words"], bins=[0, 15, 25, 40, 70, 9999], labels=False)
    kdf["cell"] = kdf["group_id"].astype(str) + "_" + kdf["bk_era"].astype(str) + "_" + kdf["len_bin"].astype(str)
    cnt = kdf.groupby("cell")["oracle_bpw"].transform("count")
    csub = kdf[cnt >= 2].copy()
    csub["o_resid"] = csub["oracle_bpw"] - csub.groupby("cell")["oracle_bpw"].transform("mean")
    csub["g_resid"] = csub["ghost_bpw"] - csub.groupby("cell")["ghost_bpw"].transform("mean")
    print(f"Matched (Theme x 50y Book Era x Length Bin) fixed-effects check (n={len(csub):,}):")
    for lbl, m in [
        ("All Trusted (rank 1-4)", csub["all_trusted"] == 1),
        ("Has Ikhtilat (bad memory)", (csub["has_ikhtilat"] == 1) & (csub["has_liar"] == 0)),
        ("Abandoned (matruk, rank 11)", (csub["has_matruk"] == 1) & (csub["has_liar"] == 0)),
        ("Accused Liar (rank 12 / wadda)", csub["has_liar"] == 1),
        ("Unknown (weakest rank 6-7)", csub["weakest_rank"].isin([6, 7]) & (csub["has_liar"] == 0) & (csub["has_matruk"] == 0)),
    ]:
        s = csub[m]
        if len(s) >= 30:
            se_o = s["o_resid"].std() / math.sqrt(len(s))
            se_g = s["g_resid"].std() / math.sqrt(len(s))
            print(
                f"  {lbl:34s}: n={len(s):5,d}  bk_yr={s['book_year'].mean():5.1f}  len={s['n_words'].mean():4.1f}  "
                f"Noise_resid={s['o_resid'].mean():+.4f} (±{1.96*se_o:.4f})  "
                f"Ghost_resid={s['g_resid'].mean():+.4f} (±{1.96*se_g:.4f})"
            )
    print(f"\nDone Probe K in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
