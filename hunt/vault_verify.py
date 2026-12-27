"""One-shot pre-registered verification of Claims 1, 2, and 3 on the locked 20% Vault!

Requires HUNT_ALLOW_VAULT=1. Must ONLY be executed AFTER hunt/VAULT_LOG.md and this script
are committed to git. Writes complete JSON results to hunt/local/vault_results.json.
"""
from __future__ import annotations

import json
import math
import subprocess
import struct
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_vault_con
from hunt.lib.vault import LOCAL_DIR, WORKTREE_ROOT, assert_vault_unlocked
from hunt.compressor.prepare_data import export_stream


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


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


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


def consensus_bag(texts: list[list[str]]) -> set[str]:
    if not texts:
        return set()
    if len(texts) == 1:
        return set(texts[0])
    cnt = Counter()
    for t in texts:
        for w in set(t):
            cnt[w] += 1
    thr = max(1, math.ceil(len(texts) * 0.5))
    return {w for w, c in cnt.items() if c >= thr}


def verify_claim1(con) -> dict:
    print("\n================================================================================")
    print("VAULT CHECK — CLAIM 1: IBADI FIREWALL BREACH (MUSNAD AL-RABI' vs MUWATTA' MALIK)")
    print("================================================================================")
    muw_df = con.execute(
        """
        WITH muw_gids AS (
            SELECT DISTINCT group_id FROM texts_vault WHERE book_id IN (8, 26) AND kind = 'full' AND len(tok_cmp) >= 6
        ),
        malik_s AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_vault c ON sr.sanad_id = c.sanad_id WHERE sr.rawi_id = 6659
        )
        SELECT
            t.group_id, t.book_id, b.name AS book_name, b.year AS book_year, t.no_inbook, t.tok_cmp,
            (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_vault t
        JOIN muw_gids mg ON t.group_id = mg.group_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN malik_s ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1] ELSE t.chains[1] END) = ms.sanad_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    muw_by_g = defaultdict(list)
    nm_by_g = defaultdict(list)
    by_book_nm = defaultdict(list)
    bnames = {}
    for row in muw_df.itertuples(index=False):
        bid = int(row.book_id)
        bnames[bid] = str(row.book_name)
        if bid in (8, 26):
            muw_by_g[int(row.group_id)].append(list(row.tok_cmp))
        elif not bool(row.via_malik):
            if bid not in (55, 56):
                nm_by_g[int(row.group_id)].append((bid, list(row.tok_cmp)))
            by_book_nm[bid].append((int(row.group_id), int(row.no_inbook) if pd.notna(row.no_inbook) else -1, list(row.tok_cmp)))

    # 1A. All-books outlier scan on Vault (>=20 shared non-Malik texts)
    scan = []
    for bid, lst in by_book_nm.items():
        if len(lst) < 20:
            continue
        sims = [max(dice(tok, mt) for mt in muw_by_g[g]) for g, _, tok in lst if g in muw_by_g]
        if len(sims) >= 20:
            a = np.array(sims)
            scan.append((bid, bnames[bid], len(a), float(a.mean()), float((a >= 0.80).mean() * 100)))
    scan.sort(key=lambda x: x[3], reverse=True)
    corp_med = float(np.median([x[3] for x in scan]))
    rabi_rank = next((i + 1 for i, x in enumerate(scan) if x[0] == 56), -1)
    rabi_entry = next((x for x in scan if x[0] == 56), None)
    print(f"Vault non-Malik books with >=20 Muwatta'-shared texts: {len(scan)} | Corpus median Dice = {corp_med:.4f}")
    print("Top 5 Vault non-Malik books by Dice to Muwatta':")
    for rank_i, row in enumerate(scan[:5], 1):
        print(f"  #{rank_i}: book {row[0]:3d} {row[1][:34]:34s} n={row[2]:3d} mean_Dice={row[3]:.4f} P(>=0.80)={row[4]:5.1f}%")

    # 1B. Head-to-head Malik vs ALL 424 non-Malik books for Musnad al-Rabi' (56) and Basran control al-Tayalisi (29)
    def h2h(bid_target: int):
        wins_m = wins_nm = 0
        sm_all, snm_all = [], []
        for g, no, tok in by_book_nm.get(bid_target, []):
            ml = muw_by_g.get(g)
            nml = [t for b, t in nm_by_g.get(g, []) if b != bid_target]
            if not ml or not nml:
                continue
            sm = max(dice(tok, mt) for mt in ml)
            snm = max(dice(tok, nt) for nt in nml)
            sm_all.append(sm); snm_all.append(snm)
            if sm > snm + 0.01:
                wins_m += 1
            elif snm > sm + 0.01:
                wins_nm += 1
        return len(sm_all), float(np.mean(sm_all)), float(np.mean(snm_all)), wins_m, wins_nm, wins_m / max(1, wins_m + wins_nm) * 100

    n56, sm56, snm56, wm56, wnm56, wr56 = h2h(56)
    n29, sm29, snm29, wm29, wnm29, wr29 = h2h(29)
    print(f"Vault H2H Musnad al-Rabi' (n={n56}): Muwatta'={sm56:.4f} vs Best-of-424-NonMalik={snm56:.4f} | Malik wins {wm56}/{wm56+wnm56} ({wr56:.1f}%)")
    print(f"Vault H2H Basran Tayalisi (n={n29}): Muwatta'={sm29:.4f} vs Best-of-424-NonMalik={snm29:.4f} | Malik wins {wm29}/{wm29+wnm29} ({wr29:.1f}%)")

    # 1C. Core (no <= 750) vs Appendix (no > 750) of Musnad al-Rabi' + Musnad Zayd (55)
    r56_all = con.execute("SELECT group_id, no_inbook, tok_cmp FROM texts_vault WHERE book_id = 56 AND kind='full' AND len(tok_cmp)>=6").fetchdf()
    core_s = [max(dice(list(r.tok_cmp), mt) for mt in muw_by_g[int(r.group_id)]) for r in r56_all.itertuples(index=False) if int(r.no_inbook) <= 750 and int(r.group_id) in muw_by_g]
    app_s = [max(dice(list(r.tok_cmp), mt) for mt in muw_by_g[int(r.group_id)]) for r in r56_all.itertuples(index=False) if int(r.no_inbook) > 750 and int(r.group_id) in muw_by_g]
    core_ov = sum(1 for r in r56_all.itertuples(index=False) if int(r.no_inbook) <= 750 and int(r.group_id) in muw_by_g) / max(1, (r56_all["no_inbook"] <= 750).sum()) * 100
    app_ov = sum(1 for r in r56_all.itertuples(index=False) if int(r.no_inbook) > 750 and int(r.group_id) in muw_by_g) / max(1, (r56_all["no_inbook"] > 750).sum()) * 100

    z55 = [max(dice(tok, mt) for mt in muw_by_g[g]) for g, _, tok in by_book_nm.get(55, []) if g in muw_by_g]
    z55_mean = float(np.mean(z55)) if z55 else 0.0
    z55_p80 = float(np.mean(np.array(z55) >= 0.80) * 100) if z55 else 0.0
    print(f"Vault Core (no<=750): overlap={core_ov:.1f}%, n_shared={len(core_s)}, mean_Dice={np.mean(core_s):.4f} | "
          f"Appendix (no>750): overlap={app_ov:.1f}%, n_shared={len(app_s)}, mean_Dice={np.mean(app_s) if app_s else 0:.4f}")
    print(f"Vault Musnad Zayd (55) control (n={len(z55)}): mean_Dice={z55_mean:.4f}, P(>=0.80)={z55_p80:.1f}%")

    c1_pass = (
        rabi_entry is not None
        and rabi_entry[3] >= 0.52
        and (rabi_entry[3] - corp_med) >= 0.18
        and rabi_rank == 1
        and wr56 >= 30.0
        and wr29 < 5.0
        and (np.mean(core_s) > (np.mean(app_s) if app_s else 0.0))
        and z55_p80 < 10.0
    )
    print(f"==> CLAIM 1 VAULT VERDICT: {'SURVIVED' if c1_pass else 'FALSIFIED'}")
    return {
        "verdict": "SURVIVED" if c1_pass else "FALSIFIED",
        "rabi_rank": rabi_rank, "n_books_scanned": len(scan), "corpus_median_dice": corp_med,
        "rabi_n": rabi_entry[2] if rabi_entry else 0, "rabi_mean_dice": rabi_entry[3] if rabi_entry else 0.0,
        "rabi_p80": rabi_entry[4] if rabi_entry else 0.0,
        "h2h_rabi_n": n56, "h2h_rabi_malik_win_pct": wr56, "h2h_tayalisi_n": n29, "h2h_tayalisi_malik_win_pct": wr29,
        "core_overlap_pct": core_ov, "core_dice": float(np.mean(core_s)),
        "app_overlap_pct": app_ov, "app_n_shared": len(app_s), "app_dice": float(np.mean(app_s)) if app_s else 0.0,
        "zayd_n": len(z55), "zayd_mean_dice": z55_mean, "zayd_p80": z55_p80,
    }


def verify_claim2(con) -> dict:
    print("\n================================================================================")
    print("VAULT CHECK — CLAIM 2: 30-90 AH CROSS-CITY COMPANION WORDING SIGNAL")
    print("================================================================================")
    df = con.execute(
        """
        SELECT
            u.version_id, u.cluster_id, u.group_id,
            t.book_id, b.year AS book_year, t.tok_cmp, t.tok_seg,
            t.attrib_chains[1] AS sanad_id,
            c.weakest_rank_no_full AS weakest_rank
        FROM units_vault u
        JOIN texts_vault t ON u.version_id = t.version_id
        JOIN books b ON t.book_id = b.book_id
        JOIN chains_vault c ON t.attrib_chains[1] = c.sanad_id
        JOIN net_chains_vault nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.kind = 'full' AND t.attrib_basis = 'single' AND t.copy_of IS NULL
          AND nc.passage_pos IS NULL AND len(t.tok_cmp) >= 6 AND b.year IS NOT NULL
        """
    ).fetchdf()
    # Also load pure group_id texts (without units_vault!)
    df_gid = con.execute(
        """
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year, t.tok_cmp,
            t.attrib_chains[1] AS sanad_id
        FROM texts_vault t
        JOIN books b ON t.book_id = b.book_id
        JOIN net_chains_vault nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.kind = 'full' AND t.attrib_basis = 'single' AND t.copy_of IS NULL
          AND nc.passage_pos IS NULL AND len(t.tok_cmp) >= 6 AND b.year IS NOT NULL
        """
    ).fetchdf()

    sr = con.execute("SELECT sr.sanad_id, sr.pos, sr.rawi_id FROM sanad_rawis sr JOIN chains_vault c ON sr.sanad_id = c.sanad_id ORDER BY sr.sanad_id, sr.pos").fetchdf()
    chains_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        chains_map[int(sa[a])] = ra[a:b].tolist()

    rawi_df = con.execute("SELECT id, tabaka, iqama FROM rawis").fetchdf()
    rawi_tab = {int(r): int(t) for r, t in zip(rawi_df["id"], rawi_df["tabaka"]) if pd.notna(t)}
    rawi_city = {int(r): canon_city(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"])}
    rawi_reg = {int(r): macro_region(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"])}

    # Test 2A: Same-City Opponent within cluster_id
    by_cl = defaultdict(list)
    for row in df.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if ch and len(ch) >= 3 and rawi_tab.get(ch[-1], -1) == 1:
            by_cl[row.cluster_id].append((int(row.group_id), int(row.book_id), ch, list(row.tok_cmp)))

    def eval_cl(shuffle: bool):
        rng = np.random.default_rng(2026)
        rows = []
        for cl_id, items in by_cl.items():
            by_cs = defaultdict(list)
            for x in items:
                by_cs[(x[2][-1], x[2][-2])].append(x)
            branches = []
            for (cid, sid), lst in by_cs.items():
                city = rawi_city.get(sid, "")
                if not city:
                    continue
                branches.append({
                    "comp": cid, "city": city,
                    "nodes": set(n for x in lst for n in x[2][:-1]),
                    "books": set(x[1] for x in lst),
                    "bag": consensus_bag([x[3] for x in lst]),
                    "n": len(lst),
                })
            if shuffle:
                cl = [b["comp"] for b in branches]
                rng.shuffle(cl)
                for b, c in zip(branches, cl):
                    b["comp"] = c
            by_c = defaultdict(list)
            for b in branches:
                by_c[b["comp"]].append(b)
            if len(by_c) < 2:
                continue
            gid = items[0][0]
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
                        if b1["city"] == b2["city"] or (b1["nodes"] & b2["nodes"]) or (b1["books"] & b2["books"]):
                            continue
                        pool = [
                            bo for bo in others
                            if bo["city"] == b1["city"]
                            and not (bo["nodes"] & b1["nodes"]) and not (bo["nodes"] & b2["nodes"])
                            and not (bo["books"] & b1["books"]) and not (bo["books"] & b2["books"])
                        ]
                        if not pool:
                            continue
                        b3 = min(pool, key=lambda bo: abs(bo["n"] - b2["n"]))
                        rows.append((gid, jaccard(b1["bag"], b2["bag"]), jaccard(b1["bag"], b3["bag"])))
        return pd.DataFrame(rows, columns=["gid", "s12", "s13"])

    # Test 2B: Pure group_id Macro-Region Opponent (zero wording clusters!)
    by_g = defaultdict(list)
    for row in df_gid.itertuples(index=False):
        ch = chains_map.get(int(row.sanad_id))
        if ch and len(ch) >= 3 and rawi_tab.get(ch[-1], -1) == 1:
            by_g[int(row.group_id)].append((int(row.book_id), ch, list(row.tok_cmp)))

    def eval_gid_macro(shuffle: bool):
        rng = np.random.default_rng(42)
        rows = []
        for gid, items in by_g.items():
            by_cs = defaultdict(list)
            for x in items:
                by_cs[(x[1][-1], x[1][-2])].append(x)
            branches = []
            for (cid, sid), lst in by_cs.items():
                reg = rawi_reg.get(sid, "")
                if not reg:
                    continue
                branches.append({
                    "comp": cid, "reg": reg,
                    "nodes": set(n for x in lst for n in x[1][:-1]),
                    "books": set(x[0] for x in lst),
                    "bag": consensus_bag([x[2] for x in lst]),
                    "n": len(lst),
                })
            if shuffle:
                cl = [b["comp"] for b in branches]
                rng.shuffle(cl)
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
                        if b1["reg"] == b2["reg"] or (b1["nodes"] & b2["nodes"]) or (b1["books"] & b2["books"]):
                            continue
                        pool = [
                            bo for bo in others
                            if bo["reg"] == b1["reg"]
                            and not (bo["nodes"] & b1["nodes"]) and not (bo["nodes"] & b2["nodes"])
                            and not (bo["books"] & b1["books"]) and not (bo["books"] & b2["books"])
                        ]
                        if not pool:
                            continue
                        b3 = min(pool, key=lambda bo: abs(bo["n"] - b2["n"]))
                        rows.append((gid, jaccard(b1["bag"], b2["bag"]), jaccard(b1["bag"], b3["bag"])))
        return pd.DataFrame(rows, columns=["gid", "s12", "s13"])

    def stat(d):
        nt = d[d["s12"] != d["s13"]]
        gw = nt.groupby("gid").apply(lambda g: (g["s12"] > g["s13"]).mean(), include_groups=False)
        se = float(gw.std() / math.sqrt(len(gw)))
        m = float(gw.mean() * 100)
        z = (gw.mean() - 0.5) / se
        return len(gw), len(nt), m, se * 100, float(z)

    r_cl = eval_cl(False)
    n_cl = eval_cl(True)
    r_gm = eval_gid_macro(False)
    n_gm = eval_gid_macro(True)

    sc_r = stat(r_cl)
    sc_n = stat(n_cl)
    sc_no80 = stat(r_cl[r_cl["s12"] < 0.80])
    gm_r = stat(r_gm)
    gm_n = stat(n_gm)

    print(f"  Vault Same-City Opponent (cluster_id)      : themes={sc_r[0]:3d} n={sc_r[1]:4,d} win={sc_r[2]:5.2f}% ± {1.96*sc_r[3]:4.2f}% (Z={sc_r[4]:+.2f})")
    print(f"  Vault Shuffled Null (Same-City Opponent)   : themes={sc_n[0]:3d} n={sc_n[1]:4,d} win={sc_n[2]:5.2f}% ± {1.96*sc_n[3]:4.2f}% (Z={sc_n[4]:+.2f})")
    print(f"  Vault Same-City Opp EXCLUDING Jaccard>=0.80: themes={sc_no80[0]:3d} n={sc_no80[1]:4,d} win={sc_no80[2]:5.2f}% ± {1.96*sc_no80[3]:4.2f}% (Z={sc_no80[4]:+.2f})")
    print(f"  Vault PURE group_id Macro-Region Opponent  : themes={gm_r[0]:3d} n={gm_r[1]:4,d} win={gm_r[2]:5.2f}% ± {1.96*gm_r[3]:4.2f}% (Z={gm_r[4]:+.2f})")
    print(f"  Vault Shuffled Null (PURE group_id Macro)  : themes={gm_n[0]:3d} n={gm_n[1]:4,d} win={gm_n[2]:5.2f}% ± {1.96*gm_n[3]:4.2f}% (Z={gm_n[4]:+.2f})")

    c2_pass = (
        sc_r[2] > 54.0 and (sc_r[2] - sc_n[2]) >= 5.0 and sc_r[4] > 2.5
        and sc_no80[2] > 53.0
        and gm_r[2] > 55.0 and (gm_r[2] - gm_n[2]) >= 6.0 and gm_r[4] > 3.0
    )
    print(f"==> CLAIM 2 VAULT VERDICT: {'SURVIVED' if c2_pass else 'FALSIFIED'}")
    return {
        "verdict": "SURVIVED" if c2_pass else "FALSIFIED",
        "same_city_real": sc_r, "same_city_null": sc_n, "same_city_no80": sc_no80,
        "macro_gid_real": gm_r, "macro_gid_null": gm_n,
    }


def verify_claim3(con) -> dict:
    print("\n================================================================================")
    print("VAULT CHECK — CLAIM 3: SEISMIC TOMOGRAPHY, GLASS LAYERS & ACCUSED-LIAR SURPRISE")
    print("================================================================================")
    # 3A. Seismic Tomography + Quoted vs Frame on Vault
    df = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id, companion FROM net_chains_vault
            WHERE unit = 'R' AND passage_pos IS NULL AND companion IS NOT NULL
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
            t.tok_cmp, t.tok_seg, t.tok_quran, t.attrib_chains[1] AS sanad_id, o.companion
        FROM texts_vault t
        JOIN books b ON t.book_id = b.book_id
        JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind = 'full' AND t.attrib_basis = 'single' AND t.copy_of IS NULL
          AND len(t.tok_cmp) >= 6 AND b.year IS NOT NULL
        """
    ).fetchdf()
    sr = con.execute("SELECT sr.sanad_id, sr.pos, sr.rawi_id FROM sanad_rawis sr JOIN chains_vault c ON sr.sanad_id = c.sanad_id ORDER BY sr.sanad_id, sr.pos").fetchdf()
    chains_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        chains_map[int(sa[a])] = ra[a:b].tolist()
    rawi_dy = {int(r): int(d) for r, d in zip(*con.execute("SELECT id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchnumpy().values())}

    # Word freq in vault for rare-word glass check
    wfreq = Counter()
    for t in df["tok_cmp"]:
        for w in t:
            wfreq[w] += 1
    # Scale threshold by 0.25 (since vault is 1/4 the size of open split: <50 in open ~ <12 in vault)
    RARE_THR = 12
    COMM_THR = 1250

    buckets = defaultdict(list)
    for idx, row in enumerate(df.itertuples(index=False)):
        if int(row.sanad_id) in chains_map:
            buckets[(int(row.group_id), int(row.companion))].append(idx)

    ERA_EDGES = [60, 120, 140, 180, 200, 240, 360, 500]
    N_ERA = len(ERA_EDGES) - 1
    def eidx(dy):
        for k in range(N_ERA):
            if ERA_EDGES[k] <= dy < ERA_EDGES[k + 1]:
                return k
        return -1

    rng = np.random.default_rng(2026)
    X_rows, y_rows, g_rows = [], [], []
    qf_oral, qf_froz = [], []
    rare_oral = [0, 0]; rare_froz = [0, 0]
    comm_oral = [0, 0]; comm_froz = [0, 0]

    bid_a = df["book_id"].values; by_a = df["book_year"].values; comp_a = df["compiler_rawi"].values
    sid_a = df["sanad_id"].values; tok_a = df["tok_cmp"].values; seg_a = df["tok_seg"].values

    for (gid, comp), idxs in buckets.items():
        if len(idxs) < 2:
            continue
        if len(idxs) > 12:
            idxs = rng.choice(idxs, size=12, replace=False).tolist()
        for k1 in range(len(idxs)):
            i1 = idxs[k1]; c1 = chains_map[int(sid_a[i1])]; t1 = list(tok_a[i1])
            for k2 in range(k1 + 1, len(idxs)):
                i2 = idxs[k2]
                if bid_a[i1] == bid_a[i2]:
                    continue
                c2 = chains_map[int(sid_a[i2])]
                lca, p1, p2 = -1, -1, -1
                for pa, r in enumerate(c1):
                    if r in c2:
                        lca, p1, p2 = r, pa, c2.index(r)
                        break
                if lca < 0 or p1 == 0 or p2 == 0 or c1[p1 - 1] == c2[p2 - 1] or lca == int(comp_a[i1]) or lca == int(comp_a[i2]):
                    continue
                dy = rawi_dy.get(lca, -1)
                if dy < 40 or dy > 420:
                    continue
                t2 = list(tok_a[i2])
                cv = cont(t1, t2)
                if cv < 0.05:
                    continue
                ev = np.zeros(N_ERA, dtype=np.float64)
                for chs, ptop, ybk in ((c1, p1, int(by_a[i1])), (c2, p2, int(by_a[i2]))):
                    for p in range(ptop, 0, -1):
                        tdy = rawi_dy.get(chs[p], -1)
                        if tdy < 40 or tdy > 650:
                            tdy = int(dy + ((ptop - p) / max(1, ptop)) * max(0, ybk - dy))
                        ek = eidx(tdy)
                        if ek >= 0:
                            ev[ek] += 1.0
                X_rows.append(ev); y_rows.append(-math.log(cv)); g_rows.append(gid)

                # Quoted vs Frame
                sg1 = list(seg_a[i1]) if seg_a[i1] is not None else []
                sg2 = list(seg_a[i2]) if seg_a[i2] is not None else []
                q1 = [w for w, s in zip(t1, sg1) if s == "quoted"]; f1 = [w for w, s in zip(t1, sg1) if s == "frame"]
                q2 = [w for w, s in zip(t2, sg2) if s == "quoted"]; f2 = [w for w, s in zip(t2, sg2) if s == "frame"]
                if len(q1) >= 4 and len(q2) >= 4 and len(f1) >= 4 and len(f2) >= 4:
                    cq, cf = cont(q1, q2), cont(f1, f2)
                    if cq >= 0.08 and cf >= 0.08:
                        if 100 <= dy < 175:
                            qf_oral.append(cq - cf)
                        elif 200 <= dy <= 350:
                            qf_froz.append(cq - cf)

                # Rare vs Common survival (equal-length pairs!)
                lrat = min(len(t1), len(t2)) / max(len(t1), len(t2))
                if lrat >= 0.80 and dice(t1, t2) >= 0.30 and (100 <= dy < 160 or 210 <= dy <= 350):
                    s2_set = set(t2)
                    is_o = (100 <= dy < 160)
                    for w in t1:
                        hit = int(w in s2_set)
                        f = wfreq[w]
                        if f < RARE_THR:
                            if is_o: rare_oral[0] += hit; rare_oral[1] += 1
                            else: rare_froz[0] += hit; rare_froz[1] += 1
                        elif f >= COMM_THR:
                            if is_o: comm_oral[0] += hit; comm_oral[1] += 1
                            else: comm_froz[0] += hit; comm_froz[1] += 1

    dft = pd.DataFrame(np.vstack(X_rows))
    dft["y"] = y_rows; dft["g"] = g_rows
    dft = dft[dft.groupby("g")["y"].transform("count") >= 3]
    gm = dft.groupby("g").transform("mean")
    Xd = (dft.iloc[:, :N_ERA] - gm.iloc[:, :N_ERA]).values
    yd = (dft["y"] - gm["y"]).values
    coef, *_ = np.linalg.lstsq(Xd, yd, rcond=None)
    dof = len(yd) - dft["g"].nunique() - N_ERA
    se = np.sqrt(np.diag((np.sum((yd - Xd @ coef)**2) / max(1, dof)) * np.linalg.inv(Xd.T @ Xd)))
    losses = [(1.0 - math.exp(-coef[k])) * 100.0 for k in range(N_ERA)]
    print(f"Vault Within-Theme FE Seismic Tomography (-ln(Containment), n={len(yd):,}, themes={dft['g'].nunique():,}):")
    for k in range(N_ERA):
        print(f"  Edge {ERA_EDGES[k]:3d}-{ERA_EDGES[k+1]:3d} AH: {losses[k]:+6.2f}% (±{se[k]*100:.2f}%)")

    qfg_o = float(np.mean(qf_oral) * 100)
    qfg_f = float(np.mean(qf_froz) * 100)
    print(f"Vault Quoted-vs-Frame Containment Gap: Oral(100-175)={qfg_o:+.2f} pts (n={len(qf_oral):,}) | Frozen(200-350)={qfg_f:+.2f} pts (n={len(qf_froz):,})")

    ro = rare_oral[0] / max(1, rare_oral[1]) * 100; rf = rare_froz[0] / max(1, rare_froz[1]) * 100
    co = comm_oral[0] / max(1, comm_oral[1]) * 100; cf = comm_froz[0] / max(1, comm_froz[1]) * 100
    print(f"Vault Lexicon Glass Jump: Rare(<12) {ro:.1f}% -> {rf:.1f}% (jump={rf-ro:+.1f} pts) | UltraCommon {co:.1f}% -> {cf:.1f}% (jump={cf-co:+.1f} pts)")

    # 3B. Run Scoreboard v3 cold on the locked 20% Vault + check Accused Liar chain-blind oracle_bpw!
    print("\nRunning Scoreboard v3 (100% lossless round-trip verified!) cold on locked 20% Vault...")
    v_bin = export_stream("vault")
    v_tel = LOCAL_DIR / "scoreboard_v3_vault.bin"
    cmd = [str(LOCAL_DIR / "scoreboard_v3"), str(v_bin), str(v_tel), "42"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    print(proc.stdout.strip())

    # Parse Vault scoreboard telemetry & test Accused Liars inside matched (Theme x 50y Book Era x Length Bin) cells!
    vmeta = pd.read_parquet(LOCAL_DIR / "vault_stream_meta.parquet")
    with open(v_tel, "rb") as f:
        nt, nm = struct.unpack("<2Q", f.read(16))
        modes = ["lm", "theme_typical", "shuf_chain", "real_chain", "real_chain_phylo", "oracle_best", "hybrid_chain_ghost"]
        for m in modes:
            vmeta[f"bits_{m}"] = np.frombuffer(f.read(nt * 4), dtype=np.float32)
        vmeta["chain_ref"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        vmeta["chain_lca_rawi"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        vmeta["chain_lca_dy"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        vmeta["chain_hop_dist"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        vmeta["chain_is_copy"] = np.frombuffer(f.read(nt), dtype=np.int8)
        vmeta["n_earlier"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        vmeta["oracle_ref"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
    vmeta.to_parquet(LOCAL_DIR / "scoreboard_v3_vault.parquet", index=False)

    len_arr = vmeta["n_words"].values
    vmeta["oracle_bpw"] = vmeta["bits_oracle_best"] / vmeta["n_words"]
    vmeta["cref_len"] = np.where(vmeta["chain_ref"] >= 0, len_arr[np.maximum(vmeta["chain_ref"], 0)], 0)
    vmeta["cref_lrat"] = np.minimum(vmeta["n_words"], vmeta["cref_len"]) / np.maximum(1, np.maximum(vmeta["n_words"], vmeta["cref_len"]))
    vbase = vmeta[(vmeta["n_earlier"] >= 2) & (vmeta["copy_of"] < 0) & (vmeta["n_words"] >= 10) & (vmeta["cref_lrat"] >= 0.75)].copy()
    con.register("v_base_t", vbase[["version_id", "group_id", "book_year", "n_words", "oracle_bpw"]])
    vkdf = con.execute(
        """
        SELECT
            b.*,
            MAX(CASE WHEN r.rank_no = 12 OR r.rank LIKE '%كذاب%' OR r.rank LIKE '%يضع%' OR r.rank LIKE '%وضاع%' THEN 1 ELSE 0 END) AS has_liar,
            MIN(CASE WHEN r.rank_no BETWEEN 1 AND 4 THEN 1 ELSE 0 END) AS all_trusted
        FROM v_base_t b
        JOIN texts_vault t ON b.version_id = t.version_id
        JOIN chains_vault c ON t.attrib_chains[1] = c.sanad_id
        JOIN sanad_rawis sr ON c.sanad_id = sr.sanad_id AND sr.pos >= 1
        JOIN rawis r ON sr.rawi_id = r.id
        WHERE t.attrib_basis = 'single'
        GROUP BY 1,2,3,4,5
        """
    ).fetchdf()
    vkdf["bk_era"] = (vkdf["book_year"] // 50) * 50
    vkdf["len_bin"] = pd.cut(vkdf["n_words"], bins=[0, 15, 25, 40, 70, 9999], labels=False)
    vkdf["cell"] = vkdf["group_id"].astype(str) + "_" + vkdf["bk_era"].astype(str) + "_" + vkdf["len_bin"].astype(str)
    vcsub = vkdf[vkdf.groupby("cell")["oracle_bpw"].transform("count") >= 2].copy()
    vcsub["o_resid"] = vcsub["oracle_bpw"] - vcsub.groupby("cell")["oracle_bpw"].transform("mean")
    tr = vcsub[vcsub["all_trusted"] == 1]["o_resid"]
    lr = vcsub[vcsub["has_liar"] == 1]["o_resid"]
    gap_liar = float(lr.mean() - tr.mean())
    se_liar = float(math.sqrt(lr.var() / len(lr) + tr.var() / len(tr)))
    z_liar = gap_liar / se_liar
    print(f"Vault Matched-Cell Accused-Liar Chain-Blind Surprise: Trusted={tr.mean():+.4f} (n={len(tr):,}) vs "
          f"Liar={lr.mean():+.4f} (n={len(lr):,}) | Gap={gap_liar:+.4f} ± {1.96*se_liar:.4f} (Z={z_liar:+.2f})")

    # Check all 4 pre-registered criteria for Claim 3!
    # bins: 0=(60-120), 1=(120-140), 2=(140-180), 3=(180-200), 4=(200-240), 5=(240-360), 6=(360-500)
    crit_tomo = (losses[0] > losses[2] > losses[4] > losses[5]) and (losses[4] > 0.5) and (losses[5] <= 1.5)
    crit_qf = (qfg_o >= 3.0) and (qfg_f <= 0.5 * qfg_o)
    crit_glass = ((rf - ro) - (cf - co)) >= 5.0
    crit_liar = (gap_liar >= 0.55) and (z_liar > 4.0)
    c3_pass = crit_tomo and crit_qf and crit_glass and crit_liar
    print(f"  Sub-checks: tomo={crit_tomo}, quoted>frame={crit_qf}, rare_glass={crit_glass}, liar_surprise={crit_liar}")
    print(f"==> CLAIM 3 VAULT VERDICT: {'SURVIVED' if c3_pass else 'FALSIFIED'}")
    return {
        "verdict": "SURVIVED" if c3_pass else "FALSIFIED",
        "tomography_losses": {f"{ERA_EDGES[k]}-{ERA_EDGES[k+1]}": losses[k] for k in range(N_ERA)},
        "quoted_frame_gap_oral": qfg_o, "quoted_frame_gap_frozen": qfg_f,
        "rare_jump": rf - ro, "common_jump": cf - co,
        "liar_gap_bpw": gap_liar, "liar_se": se_liar, "liar_z": z_liar,
        "liar_n": len(lr), "trusted_n": len(tr),
        "vault_scoreboard_stdout": proc.stdout.strip(),
    }


def main() -> None:
    assert_vault_unlocked("Pre-registered Opening #1 in hunt/VAULT_LOG.md")
    t0 = time.time()
    con = get_vault_con(4)
    res = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "claim1_ibadi_firewall": verify_claim1(con),
        "claim2_companion_signal": verify_claim2(con),
        "claim3_tomography_glass_liar": verify_claim3(con),
    }
    out_p = LOCAL_DIR / "vault_results.json"
    with open(out_p, "w") as f:
        json.dump(res, f, indent=2, default=str)
    print(f"\nSaved complete Vault Opening #1 results to {out_p} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
