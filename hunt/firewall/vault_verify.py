"""Pre-Registered One-Shot Verification on Locked 20% itibar Vault & Locked 50% External Book Holdouts.

MUST ONLY BE RUN ONCE after committing hunt/firewall/VAULT_LOG.md with exact claims & falsification rules.
Requires BOTH environment variables:
    HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    longest_verbatim_tract,
    score_pair,
)
from hunt.firewall.lib.vault import (
    CACHE_DIR,
    assert_ext_holdout_unlocked,
    assert_vault_unlocked,
)
from hunt.firewall.probes.probe_3_conduit_matrix_425 import classify_books, non_quran


def is_strict_hit(sc: dict) -> bool:
    return (
        sc["rare_bg_bits"] >= 30.0
        and sc["max_tract"] >= 4
        and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40)
    )


def theme_boot_ci(vals: list[float], n_boot: int = 1000) -> tuple[float, float, float]:
    arr = np.array(vals, dtype=float)
    if len(arr) == 0:
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(2026)
    bm = rng.choice(arr, size=(n_boot, len(arr)), replace=True).mean(axis=1)
    return float(arr.mean()), float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))


def theme_boot_d(abba_by_g: dict[int, tuple[int, int]], n_boot: int = 1000) -> tuple[float, float, float, float]:
    pairs = np.array(list(abba_by_g.values()), dtype=float)
    if len(pairs) == 0 or pairs.sum() == 0:
        return 0.0, 0.0, 0.0, 0.0
    ab, ba = pairs[:, 0], pairs[:, 1]
    d_obs = (ab.sum() - ba.sum()) / (ab.sum() + ba.sum())
    rng = np.random.default_rng(2026)
    idx = rng.integers(0, len(pairs), size=(n_boot, len(pairs)))
    ab_b, ba_b = ab[idx].sum(axis=1), ba[idx].sum(axis=1)
    den = ab_b + ba_b
    db = np.where(den > 0, (ab_b - ba_b) / np.where(den > 0, den, 1.0), 0.0)
    se = float(db.std(ddof=1))
    return float(d_obs), float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5)), (d_obs / se if se > 0 else 0.0)


def section_boot_rate(df: pd.DataFrame, col: str, n_boot: int = 1000) -> tuple[float, float, float]:
    grp = df.groupby("section_id")[col].agg(["sum", "count"])
    sums, cnts = grp["sum"].values.astype(float), grp["count"].values.astype(float)
    if cnts.sum() == 0:
        return 0.0, 0.0, 0.0
    obs = sums.sum() / cnts.sum()
    rng = np.random.default_rng(2026)
    idx = rng.integers(0, len(sums), size=(n_boot, len(sums)))
    rates = sums[idx].sum(axis=1) / np.maximum(1.0, cnts[idx].sum(axis=1))
    return float(obs), float(np.percentile(rates, 2.5)), float(np.percentile(rates, 97.5))


def fast_dice(c1: Counter, n1: int, c2: Counter, n2: int) -> float:
    if n1 == 0 or n2 == 0 or 2.0 * min(n1, n2) / (n1 + n2) < 0.75:
        return 0.0
    if len(c1) > len(c2):
        c1, c2 = c2, c1
    inter = 0
    for w, v1 in c1.items():
        v2 = c2.get(w)
        if v2:
            inter += v1 if v1 < v2 else v2
    return 2.0 * inter / (n1 + n2)


def main() -> None:
    assert_vault_unlocked()
    assert_ext_holdout_unlocked()
    t0 = time.time()

    con = get_con(4, include_vault=True)
    # Use the EXACT frozen open-split surprisal model (never refit on vault!)
    model = build_or_load_surprisal_model(force=False)
    results = {}

    print("==========================================================================")
    print("PRE-REGISTERED VAULT & EXTERNAL HOLDOUT VERIFICATION (ONE-SHOT RUN)")
    print("==========================================================================")

    # =========================================================================
    # CLAIM 1: FIND 1 SETTLED ON LOCKED 20% ITIBAR VAULT
    # =========================================================================
    print("\n--- CLAIM 1: MUSNAD AL-RABI' CORE vs MUWATTA' ON LOCKED 20% VAULT ---")
    # Calibrate H0_max (85-100 AH split cousins) & H1 (Yahya<->AbuMus) on OPEN split?
    # Wait: compute BOTH on the locked vault directly AND use the frozen open-split bin likelihoods!
    # Even cleaner: compute empirical H0_max and H1 on the VAULT itself AND check the delta + LR!
    r56_v = con.execute(
        """
        SELECT version_id, group_id, no_inbook, tok_cmp, tok_quran
        FROM texts_vault
        WHERE book_id = 56 AND kind = 'full' AND len(tok_cmp) >= 6 AND no_inbook <= 750
        """
    ).fetchdf()
    g56_v = sorted(set(int(g) for g in r56_v["group_id"].unique()))
    con.register("v_g56", pd.DataFrame({"group_id": g56_v}))
    sun56_v = con.execute(
        """
        WITH malik_sids AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_vault c ON sr.sanad_id = c.sanad_id
            WHERE sr.rawi_id = 6659
        )
        SELECT t.group_id, t.book_id, b.year AS book_year, t.tok_cmp, t.tok_quran,
               (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_vault t JOIN v_g56 g ON t.group_id = g.group_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN malik_sids ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                         WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = ms.sanad_id
        WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    by_gb_v = defaultdict(list)
    by_g_nm_v = defaultdict(list)
    for r in sun56_v.itertuples(index=False):
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5:
            continue
        by_gb_v[(int(r.group_id), int(r.book_id))].append(nq)
        if not bool(r.via_malik):
            by_g_nm_v[int(r.group_id)].append((int(r.book_id), nq))

    # Real ~85-100 AH split cousins on the LOCKED VAULT!
    h0_v_df = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id FROM net_chains_vault
            WHERE unit = 'R' AND passage_pos IS NULL AND companion IS NOT NULL
        )
        SELECT t.group_id, t.book_id, b.year AS book_year, t.tok_cmp, t.tok_quran, t.attrib_chains[1] AS sanad_id
        FROM texts_vault t JOIN books b ON t.book_id = b.book_id JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind='full' AND t.attrib_basis='single' AND t.copy_of IS NULL
          AND len(t.tok_cmp) BETWEEN 8 AND 100 AND b.year BETWEEN 150 AND 265 AND t.book_id NOT IN (55, 56)
        """
    ).fetchdf()
    sr_v = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id, r.death_year
        FROM sanad_rawis sr JOIN rawis r ON sr.rawi_id = r.id JOIN chains_vault c ON sr.sanad_id = c.sanad_id
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    h0_sids_v = set(int(x) for x in h0_v_df["sanad_id"].values)
    ch_v = {}
    sa, ra, da = sr_v["sanad_id"].values, sr_v["rawi_id"].values, sr_v["death_year"].fillna(-1).values.astype(int)
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a_i, b_i in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a_i])
        if sid in h0_sids_v:
            ch_v[sid] = [(int(ra[k]), int(da[k])) for k in range(a_i, b_i)]

    h0_by_g_v = defaultdict(list)
    for r in h0_v_df.itertuples(index=False):
        c = ch_v.get(int(r.sanad_id))
        if not c or len(c) < 3:
            continue
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) >= 6:
            h0_by_g_v[int(r.group_id)].append((int(r.book_id), nq, c))

    h0_max_v = {}
    for g, lst in h0_by_g_v.items():
        if len(lst) < 2:
            continue
        best = None
        cnt_p = 0
        for i in range(len(lst)):
            b1, t1, c1 = lst[i]
            s1 = {rid for rid, _ in c1}
            for j in range(i + 1, len(lst)):
                b2, t2, c2 = lst[j]
                if b1 == b2:
                    continue
                sh = [(k2, rid, d) for k2, (rid, d) in enumerate(c2) if rid in s1]
                if not sh:
                    continue
                idx2, lca_r, lca_d = min(sh, key=lambda x: x[0])
                idx1 = next(k for k, (rid, _) in enumerate(c1) if rid == lca_r)
                if 85 <= lca_d <= 100 and idx1 >= 2 and idx2 >= 2:
                    if {rid for rid, _ in c1[:idx1]} & {rid for rid, _ in c2[:idx2]}:
                        continue
                    sc = score_pair(t1, t2, model)
                    if best is None or sc["dice"] > best["dice"]:
                        best = sc
                    cnt_p += 1
                    if cnt_p >= 6:
                        break
            if cnt_p >= 6:
                break
        if best is not None:
            h0_max_v[g] = best

    # Intra-Muwatta' Yahya <-> AbuMus'ab on Vault
    muw_v = con.execute(
        "SELECT group_id, book_id, tok_cmp, tok_quran FROM texts_vault WHERE book_id IN (8, 26) AND kind='full' AND len(tok_cmp)>=6"
    ).fetchdf()
    mg_v = defaultdict(list)
    for r in muw_v.itertuples(index=False):
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) >= 5:
            mg_v[(int(r.group_id), int(r.book_id))].append(nq)
    h1_v = {}
    for g in sorted({g for (g, b) in mg_v if b == 8} & {g for (g, b) in mg_v if b == 26}):
        h1_v[g] = max((score_pair(a, b, model) for a in mg_v[(g, 8)] for b in mg_v[(g, 26)]), key=lambda d: d["dice"])

    # Score al-Rabi' Core on Vault
    rabi_muw_v = {}
    rabi_shayb_v = {}
    abba_rabi_v = {}
    abba_rec_v = {}
    for r in r56_v.itertuples(index=False):
        g = int(r.group_id)
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5:
            continue
        m_med = by_gb_v.get((g, 8), []) + by_gb_v.get((g, 26), [])
        m_sh = by_gb_v.get((g, 25), [])
        if m_med:
            sc = max((score_pair(nq, m, model) for m in m_med), key=lambda d: d["dice"])
            if g not in rabi_muw_v or sc["dice"] > rabi_muw_v[g]["dice"]:
                rabi_muw_v[g] = sc
        if m_sh:
            sc = max((score_pair(nq, m, model) for m in m_sh), key=lambda d: d["dice"])
            if g not in rabi_shayb_v or sc["dice"] > rabi_shayb_v[g]["dice"]:
                rabi_shayb_v[g] = sc
        # ABBA-BABA derived
        wnq = set(nq)
        p1s = [x[1] for x in by_g_nm_v.get(g, []) if x[0] in (1, 2)]
        os_ = [x[1] for x in by_g_nm_v.get(g, []) if x[0] in (29, 61, 62)]
        if m_med and p1s and os_:
            w2 = set(max(m_med, key=lambda t: len(set(t) & wnq)))
            w1 = set(max(p1s, key=lambda t: len(set(t) & wnq)))
            wo = set(max(os_, key=lambda t: len(set(t) & wnq)))
            ab = len((w2 & wnq) - w1 - wo)
            ba = len((w1 & wnq) - w2 - wo)
            if ab + ba > 0:
                pa, pb = abba_rabi_v.get(g, (0, 0))
                abba_rabi_v[g] = (pa + ab, pb + ba)
        if m_med and m_sh:
            wm = set(max(m_med, key=lambda t: len(set(t) & wnq)))
            ws = set(max(m_sh, key=lambda t: len(set(t) & wnq)))
            ab = len((wm & wnq) - ws)
            ba = len((ws & wnq) - wm)
            if ab + ba > 0:
                pa, pb = abba_rec_v.get(g, (0, 0))
                abba_rec_v[g] = (pa + ab, pb + ba)

    # Basran al-Tayalisi (29) negative control ABBA-BABA on Vault!
    tay_v = con.execute(
        """
        WITH malik_sids AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_vault c ON sr.sanad_id = c.sanad_id WHERE sr.rawi_id = 6659
        )
        SELECT t.group_id, t.book_id, t.tok_cmp, t.tok_quran,
               (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_vault t LEFT JOIN malik_sids ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                                            WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = ms.sanad_id
        WHERE t.book_id IN (1, 2, 8, 26, 29, 61) AND t.kind='full' AND len(t.tok_cmp) BETWEEN 8 AND 100
        """
    ).fetchdf()
    tbg = defaultdict(list)
    for r in tay_v.itertuples(index=False):
        if int(r.book_id) not in (8, 26) and bool(r.via_malik):
            continue
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) >= 6:
            tbg[(int(r.group_id), int(r.book_id))].append(set(nq))
    abba_tay_v = {}
    for g in sorted({g for (g, b) in tbg if b == 29}):
        p3, p2, p1, oo = tbg.get((g, 29), []), tbg.get((g, 8), []) + tbg.get((g, 26), []), tbg.get((g, 1), []) + tbg.get((g, 2), []), tbg.get((g, 61), [])
        if p3 and p2 and p1 and oo:
            w3 = max(p3, key=len)
            w2 = max(p2, key=lambda s: len(s & w3))
            w1 = max(p1, key=lambda s: len(s & w3))
            wo = max(oo, key=lambda s: len(s & w3))
            ab, ba = len((w2 & w3) - w1 - wo), len((w1 & w3) - w2 - wo)
            if ab + ba > 0:
                abba_tay_v[g] = (ab, ba)

    def bin_obs(sc: dict) -> int:
        d, t = sc["dice"], sc["exact_tract"]
        return (0 if d < 0.35 else (1 if d < 0.55 else (2 if d < 0.75 else 3))) * 4 + (0 if t < 3 else (1 if t < 6 else (2 if t < 10 else 3)))

    c0 = np.ones(16) * 0.5
    for v in h0_max_v.values():
        c0[bin_obs(v)] += 1
    p0 = c0 / c0.sum()
    c1 = np.ones(16) * 0.5
    for v in h1_v.values():
        c1[bin_obs(v)] += 1
    p1 = c1 / c1.sum()
    obs_b = np.array([bin_obs(v) for v in rabi_muw_v.values()], dtype=int)
    ll0 = float(np.log(p0[obs_b]).sum())
    alphas = np.linspace(0, 1, 101)
    lls = [float(np.log((1 - a) * p0[obs_b] + a * p1[obs_b]).sum()) for a in alphas]
    bi = int(np.argmax(lls))
    alpha_v = float(alphas[bi])
    log10_lr_v = (lls[bi] - ll0) / math.log(10.0)

    d_h0_m, d_h0_lo, d_h0_hi = theme_boot_ci([v["dice"] for v in h0_max_v.values()])
    d_rm_m, d_rm_lo, d_rm_hi = theme_boot_ci([v["dice"] for v in rabi_muw_v.values()])
    d_rs_m, d_rs_lo, d_rs_hi = theme_boot_ci([v["dice"] for v in rabi_shayb_v.values()])
    p80_rm = float(np.mean([v["dice"] >= 0.80 for v in rabi_muw_v.values()]))
    tr_rm = float(np.mean([v["exact_tract"] for v in rabi_muw_v.values()]))
    tr_h0 = float(np.mean([v["exact_tract"] for v in h0_max_v.values()]))
    d_ab_v, d_ab_lo, d_ab_hi, d_ab_z = theme_boot_d(abba_rabi_v)
    d_tay_v, d_tay_lo, d_tay_hi, d_tay_z = theme_boot_d(abba_tay_v)
    d_rec_v, d_rec_lo, d_rec_hi, d_rec_z = theme_boot_d(abba_rec_v)

    c1_pass = (
        (d_rm_m - d_h0_m >= 0.10)
        and (log10_lr_v >= 5.0)
        and (d_ab_v > 0.25)
        and ((d_ab_v - d_tay_v) >= 0.50)
        and (d_rec_v > 0.15)
    )
    print(f"  H0_max (real 85-100 AH split, vault n={len(h0_max_v)}): Dice={d_h0_m:.3f} [{d_h0_lo:.3f},{d_h0_hi:.3f}] ExTract={tr_h0:.1f}")
    print(f"  al-Rabi' Core <-> Muwatta' (vault n={len(rabi_muw_v)}):  Dice={d_rm_m:.3f} [{d_rm_lo:.3f},{d_rm_hi:.3f}] P>=.80={100*p80_rm:.1f}% ExTract={tr_rm:.1f}")
    print(f"  al-Rabi' Core <-> Shaybani (vault n={len(rabi_shayb_v)}):  Dice={d_rs_m:.3f} [{d_rs_lo:.3f},{d_rs_hi:.3f}]")
    print(f"  Vault Admixture MLE alpha={alpha_v:.2f}, log10(LR)={log10_lr_v:+.1f}")
    print(f"  Vault ABBA-BABA al-Rabi' (n={len(abba_rabi_v)}): D={d_ab_v:+.4f} [{d_ab_lo:+.4f},{d_ab_hi:+.4f}] Z={d_ab_z:+.2f}")
    print(f"  Vault ABBA-BABA Basran Control (n={len(abba_tay_v)}): D={d_tay_v:+.4f} [{d_tay_lo:+.4f},{d_tay_hi:+.4f}] Z={d_tay_z:+.2f}")
    print(f"  Vault Recension Polarity (n={len(abba_rec_v)}): D={d_rec_v:+.4f} [{d_rec_lo:+.4f},{d_rec_hi:+.4f}] Z={d_rec_z:+.2f}")
    print(f"  >>> CLAIM 1 VERDICT: {'SURVIVED' if c1_pass else 'FALSIFIED'}")
    results["claim1"] = {
        "pass": c1_pass, "h0_n": len(h0_max_v), "h0_dice": d_h0_m, "rabi_n": len(rabi_muw_v),
        "rabi_dice": d_rm_m, "rabi_dice_ci": [d_rm_lo, d_rm_hi], "rabi_p80": p80_rm,
        "rabi_shayb_dice": d_rs_m, "alpha": alpha_v, "log10_lr": log10_lr_v,
        "abba_rabi": d_ab_v, "abba_rabi_z": d_ab_z, "abba_tay": d_tay_v, "rec_d": d_rec_v, "rec_z": d_rec_z,
    }

    # =========================================================================
    # CLAIM 2 & CLAIM 3: LOCKED 50% EXTERNAL HOLDOUTS!
    # =========================================================================
    print("\n--- CLAIM 2: LOCKED 50% EXTERNAL HOLDOUTS (KAFI, DACAIM, AMALI, FAQIH, MAHASIN) ---")
    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext_hold = ext[(ext["is_holdout"]) & (ext["book_key"] != "mudawwana_ghanim_kubra")].copy().reset_index(drop=True)
    print(f"Loaded {len(ext_hold):,} strictly LOCKED external holdout reports across {ext_hold['book_key'].nunique()} clean books.")

    # Build fast Stage-1 inverted index over ALL strictly-Sunni texts (open + vault, ex-books 55 & 56!)
    # We also tag whether each group_id is in_vault so Claim 3 can report BOTH all-Sunni and strictly double-unseen Vault-Sunni!
    print("Indexing ALL strictly-Sunni itibar texts (ex-books 55 & 56) for locked external holdout test...")
    it_all = con.execute(
        """
        SELECT t.version_id, t.group_id, v.in_vault, t.book_id, b.year AS book_year, t.tok_cmp, t.tok_quran
        FROM '/Users/hasee/dev/itibar/out/texts.parquet' t
        JOIN vault_split v ON t.group_id = v.group_id
        JOIN books b ON t.book_id = b.book_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 6 AND t.book_id NOT IN (55, 56)
        """
    ).fetchdf()

    gid_bg_idx = defaultdict(list)
    theme_texts = defaultdict(list)
    seen_sig = set()
    gid_bgs_seen = defaultdict(set)
    for r in it_all.itertuples(index=False):
        g = int(r.group_id)
        bid = int(r.book_id)
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 5:
            continue
        sig = (g, bid, len(nq), nq[0], nq[-1])
        if sig in seen_sig:
            continue
        seen_sig.add(sig)
        theme_texts[g].append((bid, int(r.book_year) if pd.notna(r.book_year) else 999, nq))
        gb = gid_bgs_seen[g]
        for k in range(len(nq) - 1):
            bg = (nq[k], nq[k + 1])
            if bg not in gb and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                gb.add(bg)
                gid_bg_idx[bg].append(g)
    gid_bg_idx = {k: v for k, v in gid_bg_idx.items() if len(v) <= 250}
    del it_all, gid_bgs_seen, seen_sig
    print(f"Sunni index ready ({len(theme_texts):,} themes, {len(gid_bg_idx):,} rare bigrams).")

    def match_to_sunni(toks: list[str]) -> tuple[bool, int]:
        if len(toks) < 6:
            return False, -1
        cands = Counter()
        for k in range(len(toks) - 1):
            for g in gid_bg_idx.get((toks[k], toks[k + 1]), ()):
                cands[g] += 1
        top_g = [g for g, c in cands.most_common(5) if c >= 2]
        if not top_g:
            return False, -1
        t_set = {(toks[k], toks[k + 1]) for k in range(len(toks) - 1)}
        best_bits = 0.0
        best_bid = -1
        hit = False
        for g in top_g:
            scored = []
            for bid, byr, it_t in theme_texts[g]:
                ov = sum(1 for k in range(len(it_t) - 1) if (it_t[k], it_t[k + 1]) in t_set)
                if ov >= 2:
                    scored.append((ov, bid, it_t))
            scored.sort(key=lambda x: -x[0])
            for _, bid, it_t in scored[:12]:
                sc = score_pair(toks, it_t, model)
                if is_strict_hit(sc) and sc["rare_bg_bits"] > best_bits:
                    hit = True
                    best_bits = sc["rare_bg_bits"]
                    best_bid = bid
        return hit, best_bid

    def build_ext_idx(df_sub: pd.DataFrame):
        tlist = [list(x) for x in df_sub["non_quran_tokens"]]
        ridxs = df_sub["report_idx"].astype(int).values
        idx = defaultdict(list)
        for i, toks in enumerate(tlist):
            seen = set()
            for k in range(len(toks) - 1):
                bg = (toks[k], toks[k + 1])
                if bg not in seen and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                    seen.add(bg)
                    idx[bg].append(i)
        return tlist, ridxs, {k: v for k, v in idx.items() if len(v) <= 250}

    def match_ext_to_ext(toks: list[str], tlist, ridxs, idx) -> tuple[bool, int]:
        if len(toks) < 6:
            return False, -1
        cands = Counter()
        for k in range(len(toks) - 1):
            for i in idx.get((toks[k], toks[k + 1]), ()):
                cands[i] += 1
        best_bits = 0.0
        best_ridx = -1
        hit = False
        for i, c in cands.most_common(12):
            if c < 2:
                break
            sc = score_pair(toks, tlist[i], model)
            if is_strict_hit(sc) and sc["rare_bg_bits"] > best_bits:
                hit = True
                best_bits = sc["rare_bg_bits"]
                best_ridx = int(ridxs[i])
        return hit, best_ridx

    # Sub-claims 2A & 2B: Locked 50% al-Kafi (7,440 reports) vs Sunni & vs Locked 50% Da'a'im (2,460 reports)!
    kafi_h = ext_hold[ext_hold["book_key"] == "kafi"].reset_index(drop=True)
    dac_h = ext_hold[ext_hold["book_key"] == "dacaim"].reset_index(drop=True)
    faq_h = ext_hold[ext_hold["book_key"] == "faqih"].reset_index(drop=True)
    mah_h = ext_hold[ext_hold["book_key"] == "mahasin"].reset_index(drop=True)
    ama_h = ext_hold[ext_hold["book_key"] == "amali_ahmad"].reset_index(drop=True)

    dac_t, dac_r, dac_idx = build_ext_idx(dac_h)
    kaf_t, kaf_r, kaf_idx = build_ext_idx(kafi_h)
    faq_t, faq_r, faq_idx = build_ext_idx(faq_h)
    ama_t, ama_r, ama_idx = build_ext_idx(ama_h)

    print(f"Matching locked 50% al-Kafi (n={len(kafi_h):,}) against Sunni & locked 50% Da'a'im...")
    kh_sun, kh_ism = [], []
    for r in kafi_h.itertuples(index=False):
        toks = list(r.non_quran_tokens)
        hs, _ = match_to_sunni(toks)
        hi, _ = match_ext_to_ext(toks, dac_t, dac_r, dac_idx)
        kh_sun.append(1 if hs else 0)
        kh_ism.append(1 if hi else 0)
    kafi_h["hit_sunni"] = kh_sun
    kafi_h["hit_ismaili"] = kh_ism
    kafi_h["has_prophet"] = kafi_h["raw_text"].str.contains(r"رسول\s+الله|النبي", na=False).astype(int)
    kafi_h["domain"] = pd.cut(kafi_h["report_idx"], bins=[0, 1600, 3500, 6300, 8500, 12500, 99999], labels=[1, 2, 3, 4, 5, 6]).astype(int)

    head = kafi_h["raw_text"].str.slice(0, 280)
    kafi_h["vec_border"] = head.str.contains(r"السكوني|النوفلي|ابن\s+القداح|غياث\s+بن\s+إبراهيم|جعفر\s+بن\s+محمد\s+الأشعري", na=False).astype(int)
    kafi_h["vec_core"] = head.str.contains(r"زرارة|حريز|الحلبي|محمد\s+بن\s+مسلم|أبي\s+بصير|صفوان|علي\s+بن\s+أسباط|إسحاق\s+بن\s+عمار", na=False).astype(int)
    kafi_h["group"] = np.where(kafi_h["vec_border"] == 1, "Border", np.where(kafi_h["vec_core"] == 1, "Core", "Other"))

    b_sun = section_boot_rate(kafi_h[kafi_h["group"] == "Border"], "hit_sunni")
    c_sun = section_boot_rate(kafi_h[kafi_h["group"] == "Core"], "hit_sunni")
    o_sun = section_boot_rate(kafi_h[kafi_h["group"] == "Other"], "hit_sunni")
    b_ism = section_boot_rate(kafi_h[kafi_h["group"] == "Border"], "hit_ismaili")
    c_ism = section_boot_rate(kafi_h[kafi_h["group"] == "Core"], "hit_ismaili")
    o_ism = section_boot_rate(kafi_h[kafi_h["group"] == "Other"], "hit_ismaili")
    bp_sun = section_boot_rate(kafi_h[(kafi_h["group"] == "Border") & (kafi_h["has_prophet"] == 1)], "hit_sunni")
    cp_sun = section_boot_rate(kafi_h[(kafi_h["group"] == "Core") & (kafi_h["has_prophet"] == 1)], "hit_sunni")

    c2a_pass = (b_sun[0] >= 1.5 * c_sun[0]) and (bp_sun[0] > cp_sun[0]) and (c_ism[0] >= 1.5 * o_ism[0])
    print(f"  [2A Locked al-Kafi] Border (n={(kafi_h['group']=='Border').sum()}): Sunni={100*b_sun[0]:.2f}% [{100*b_sun[1]:.2f},{100*b_sun[2]:.2f}] | Da'a'im={100*b_ism[0]:.2f}%")
    print(f"  [2A Locked al-Kafi] Core   (n={(kafi_h['group']=='Core').sum()}): Sunni={100*c_sun[0]:.2f}% [{100*c_sun[1]:.2f},{100*c_sun[2]:.2f}] | Da'a'im={100*c_ism[0]:.2f}% [{100*c_ism[1]:.2f},{100*c_ism[2]:.2f}]")
    print(f"  [2A Locked al-Kafi] Other  (n={(kafi_h['group']=='Other').sum()}): Sunni={100*o_sun[0]:.2f}% | Da'a'im={100*o_ism[0]:.2f}% [{100*o_ism[1]:.2f},{100*o_ism[2]:.2f}]")
    print(f"  [2A Prophetic-only] Border={100*bp_sun[0]:.2f}% vs Core={100*cp_sun[0]:.2f}% (ratio={b_sun[0]/max(1e-6,c_sun[0]):.2f}x raw, {c_ism[0]/max(1e-6,o_ism[0]):.2f}x Core/Other Isma'ili)")
    print(f"  >>> SUB-CLAIM 2A VERDICT: {'SURVIVED' if c2a_pass else 'FALSIFIED'}")

    # Sub-claim 2B: Opposite Island-Biogeography Gradients (length-matched 12..60!)
    kl = kafi_h[kafi_h["n_non_quran"].between(12, 60)]
    dom_stats = {}
    for d in range(1, 7):
        sub = kl[kl["domain"] == d]
        dom_stats[d] = (len(sub), section_boot_rate(sub, "hit_sunni"), section_boot_rate(sub, "hit_ismaili"))
        print(f"  [2B Locked Kafi Dom {d}] n={len(sub):4d} | Sunni={100*dom_stats[d][1][0]:5.2f}% [{100*dom_stats[d][1][1]:4.2f},{100*dom_stats[d][1][2]:5.2f}] | Da'a'im={100*dom_stats[d][2][0]:5.2f}% [{100*dom_stats[d][2][1]:4.2f},{100*dom_stats[d][2][2]:5.2f}]")
    law_ism = float(kl[kl["domain"].isin([3, 5])]["hit_ismaili"].mean())
    c2b_pass = (
        (dom_stats[2][1][0] > dom_stats[5][1][0])
        and (dom_stats[2][1][0] > dom_stats[1][1][0])
        and (law_ism > dom_stats[2][2][0])
        and (law_ism > dom_stats[1][2][0])
    )
    print(f"  >>> SUB-CLAIM 2B VERDICT: {'SURVIVED' if c2b_pass else 'FALSIFIED'}")

    # Sub-claim 2C: Locked 50% Da'a'im (2,460 reports) Three-Way DNA + Zero Maliki + Book-Order Synteny!
    print(f"\nMatching locked 50% Da'a'im (n={len(dac_h):,}) against locked Imami/Zaydi & Sunni...")
    d_im, d_za, d_su, d_mal = 0, 0, 0, 0
    dk_pairs = []
    for r in dac_h.itertuples(index=False):
        toks = list(r.non_quran_tokens)
        hk, rk = match_ext_to_ext(toks, kaf_t, kaf_r, kaf_idx)
        hf, _ = match_ext_to_ext(toks, faq_t, faq_r, faq_idx)
        ha, _ = match_ext_to_ext(toks, ama_t, ama_r, ama_idx)
        hs, sbid = match_to_sunni(toks)
        if hk or hf:
            d_im += 1
        if hk:
            dk_pairs.append((int(r.report_idx), rk))
        if ha:
            d_za += 1
        if hs:
            d_su += 1
            if sbid in (8, 25, 26, 203):
                d_mal += 1
    # Synteny on locked Da'a'im <-> locked al-Kafi!
    dk_pairs.sort(key=lambda p: p[0])
    xs = np.array([p[0] for p in dk_pairs], dtype=int)
    ys = np.array([p[1] for p in dk_pairs], dtype=int)
    adj_m = np.diff(xs) <= 5
    obs_cl = float(np.mean(np.abs(np.diff(ys)[adj_m]) <= 10)) if adj_m.sum() > 0 else 0.0
    rng = np.random.default_rng(2026)
    blocks = np.array_split(np.arange(len(ys)), max(2, len(ys) // 15))
    null_t = []
    for _ in range(500):
        yt = ys.copy()
        for blk in blocks:
            yt[blk] = rng.permutation(yt[blk])
        null_t.append(float(np.mean(np.abs(np.diff(yt)[adj_m]) <= 10)))
    syn_z = (obs_cl - float(np.mean(null_t))) / max(1e-6, float(np.std(null_t, ddof=1)))
    im_rate = d_im / len(dac_h)
    mal_rate = d_mal / len(dac_h)
    c2c_pass = (im_rate >= 0.05) and (mal_rate < 0.02) and (syn_z >= 3.0)
    print(f"  [2C Locked Da'a'im n={len(dac_h)}] Imami={d_im} ({100*im_rate:.2f}%) | Zaydi={d_za} ({100*d_za/len(dac_h):.2f}%) | Sunni={d_su} ({100*d_su/len(dac_h):.2f}%) | Maliki={d_mal} ({100*mal_rate:.2f}%)")
    print(f"  [2C Locked Da'a'im <-> Locked Kafi Synteny] n={len(dk_pairs)}, adj={int(adj_m.sum())}, obs_close={100*obs_cl:.1f}% vs topic_null={100*np.mean(null_t):.1f}% (Z={syn_z:+.1f})")
    print(f"  >>> SUB-CLAIM 2C VERDICT: {'SURVIVED' if c2c_pass else 'FALSIFIED'}")
    results["claim2"] = {
        "pass_2a": c2a_pass, "pass_2b": c2b_pass, "pass_2c": c2c_pass,
        "border_sunni": b_sun[0], "core_sunni": c_sun[0], "core_ismaili": c_ism[0], "other_ismaili": o_ism[0],
        "border_proph_sunni": bp_sun[0], "core_proph_sunni": cp_sun[0],
        "dom2_sunni": dom_stats[2][1][0], "dom5_sunni": dom_stats[5][1][0], "dom1_sunni": dom_stats[1][1][0],
        "dom2_ism": dom_stats[2][2][0], "dom3_ism": dom_stats[3][2][0], "dom5_ism": dom_stats[5][2][0],
        "dac_imami_rate": im_rate, "dac_maliki_rate": mal_rate, "dac_syn_z": syn_z,
    }

    # =========================================================================
    # CLAIM 3: PRE-148 AH AHL AL-BAYT BRIDGE ON LOCKED 50% IMAMI HOLDOUT (AND DOUBLE-UNSEEN VAULT!)
    # =========================================================================
    print("\n--- CLAIM 3: PRE-148 AH AHL AL-BAYT BRIDGE ON LOCKED 50% IMAMI HOLDOUT ---")
    im_hold = pd.concat([kafi_h, faq_h, mah_h], ignore_index=True)
    im_t, im_r, im_idx = build_ext_idx(im_hold)

    def eval_narrator_set(rids: list[int], era_sql: str, vault_only: bool = False) -> tuple[int, int]:
        rid_str = ",".join(str(x) for x in rids)
        src_t = "texts_vault" if vault_only else "'/Users/hasee/dev/itibar/out/texts.parquet'"
        src_c = "chains_vault" if vault_only else "'/Users/hasee/dev/itibar/out/chains.parquet'"
        sub = con.execute(
            f"""
            WITH r_sids AS (
                SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN {src_c} c ON sr.sanad_id = c.sanad_id
                WHERE sr.rawi_id IN ({rid_str})
            )
            SELECT DISTINCT ON (t.group_id) t.group_id, t.tok_cmp, t.tok_quran
            FROM {src_t} t JOIN books b ON t.book_id = b.book_id
            JOIN r_sids rs ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                    WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = rs.sanad_id
            WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full'
              AND len(t.tok_cmp) BETWEEN 8 AND 60 AND {era_sql}
            """
        ).fetchdf()
        if len(sub) > 1000:
            sub = sub.sample(1000, random_state=42)
        h = 0
        for r in sub.itertuples(index=False):
            nq = non_quran(r.tok_cmp, r.tok_quran)
            ok, _ = match_ext_to_ext(nq, im_t, im_r, im_idx)
            if ok:
                h += 1
        return h, len(sub)

    h_jaf, n_jaf = eval_narrator_set([2163], "b.year <= 285", False)
    h_baq, n_baq = eval_narrator_set([7187], "b.year <= 285", False)
    h_jb, n_jb = eval_narrator_set([2163, 7187], "b.year <= 285", False)
    h_zuh, n_zuh = eval_narrator_set([7272], "b.year <= 285", False)
    h_his, n_his = eval_narrator_set([8055], "b.year <= 285", False)
    h_mal, n_mal = eval_narrator_set([6659], "b.year <= 285", False)
    h_ctrl, n_ctrl = h_zuh + h_his + h_mal, n_zuh + n_his + n_mal
    h_mus_e, n_mus_e = eval_narrator_set([7728], "b.year <= 285", False)
    h_mus_l, n_mus_l = eval_narrator_set([7728], "b.year > 285", False)
    # Double-unseen: strictly LOCKED 20% VAULT x LOCKED 50% IMAMI HOLDOUT!
    h_jb_v, n_jb_v = eval_narrator_set([2163, 7187], "b.year <= 285", True)
    h_ct_v, n_ct_v = eval_narrator_set([7272, 8055, 6659], "b.year <= 285", True)

    jb_rate = h_jb / max(1, n_jb)
    ctrl_rate = h_ctrl / max(1, n_ctrl)
    ratio_3 = jb_rate / max(1e-6, ctrl_rate)
    c3_pass = (ratio_3 >= 2.0)
    print(f"  [Locked 50% Imami] Early Sunni Ja'far al-Sadiq (d.148):  {h_jaf:3d}/{n_jaf:3d} ({100*h_jaf/max(1,n_jaf):.2f}%)")
    print(f"  [Locked 50% Imami] Early Sunni Muh. al-Baqir (d.118):    {h_baq:3d}/{n_baq:3d} ({100*h_baq/max(1,n_baq):.2f}%)")
    print(f"  [Locked 50% Imami] Combined Ja'far + al-Baqir:           {h_jb:3d}/{n_jb:3d} ({100*jb_rate:.2f}%)")
    print(f"  [Locked 50% Imami] Controls: Zuhri={h_zuh}/{n_zuh} ({100*h_zuh/max(1,n_zuh):.2f}%), Hisham={h_his}/{n_his} ({100*h_his/max(1,n_his):.2f}%), Malik={h_mal}/{n_mal} ({100*h_mal/max(1,n_mal):.2f}%) -> Combined={100*ctrl_rate:.2f}%")
    print(f"  [Locked 50% Imami] Lift (Ja'far+Baqir vs Medinan Controls): {ratio_3:.2f}x")
    print(f"  [Locked 50% Imami] Musa al-Kazim (d.183): Early<=285={h_mus_e}/{n_mus_e} | Late>285={h_mus_l}/{n_mus_l} ({100*h_mus_l/max(1,n_mus_l):.2f}%)")
    print(f"  [DOUBLE-UNSEEN Vault 20% x Imami 50%] Ja'far+Baqir={h_jb_v}/{n_jb_v} ({100*h_jb_v/max(1,n_jb_v):.2f}%) vs Controls={h_ct_v}/{n_ct_v} ({100*h_ct_v/max(1,n_ct_v):.2f}%)")
    print(f"  >>> CLAIM 3 VERDICT: {'SURVIVED' if c3_pass else 'FALSIFIED'}")
    results["claim3"] = {
        "pass": c3_pass, "jafar": [h_jaf, n_jaf], "baqir": [h_baq, n_baq], "jb": [h_jb, n_jb],
        "ctrl": [h_ctrl, n_ctrl], "lift": ratio_3, "musa_early": [h_mus_e, n_mus_e],
        "musa_late": [h_mus_l, n_mus_l], "double_unseen_jb": [h_jb_v, n_jb_v], "double_unseen_ctrl": [h_ct_v, n_ct_v],
    }

    # =========================================================================
    # CLAIM 4: 425x425 CONDUIT MAP & NEPTUNE CLIQUE NULL ON LOCKED 20% VAULT
    # =========================================================================
    print("\n--- CLAIM 4: 425x425 CONDUIT MAP & NEPTUNE CLIQUE NULL ON LOCKED 20% VAULT ---")
    bdf = classify_books(con)
    book_info = {
        int(r.book_id): {
            "name": str(r.name),
            "author_no": int(r.author_no) if pd.notna(r.author_no) else -int(r.book_id),
            "year": int(r.year) if pd.notna(r.year) else 999,
            "compiler_rawi": int(r.compiler_rawi) if pd.notna(r.compiler_rawi) else -1,
            "is_digest": bool(r.is_digest) and int(r.book_id) not in (55, 56),
        }
        for r in bdf.itertuples(index=False)
    }
    tv = con.execute(
        """
        SELECT version_id, group_id, book_id, no_inbook, tok_cmp, tok_quran, chains, attrib_chains, copy_book
        FROM texts_vault WHERE kind='full' AND len(tok_cmp) >= 8
        """
    ).fetchdf()
    srv = con.execute(
        """
        WITH max_pos AS (SELECT sanad_id, MAX(pos) AS mp FROM sanad_rawis GROUP BY 1)
        SELECT sr.sanad_id, sr.rawi_id
        FROM sanad_rawis sr JOIN chains_vault c ON sr.sanad_id = c.sanad_id
        JOIN max_pos m ON sr.sanad_id = m.sanad_id LEFT JOIN rawis r ON sr.rawi_id = r.id
        WHERE sr.pos < m.mp AND sr.rawi_id NOT IN (30000,30001,30002,30003,30004,30005,1131)
          AND COALESCE(r.tabaka, 99) > 1
        """
    ).fetchdf()
    sr_map = defaultdict(set)
    for s, r in zip(srv["sanad_id"].values, srv["rawi_id"].values):
        sr_map[int(s)].add(int(r))

    by_gv = defaultdict(list)
    for r in tv.itertuples(index=False):
        bid = int(r.book_id)
        if book_info[bid]["is_digest"]:
            continue
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 7:
            continue
        rs = set()
        if r.chains is not None:
            for s in r.chains:
                rs |= sr_map.get(int(s), set())
        if r.attrib_chains is not None:
            for s in r.attrib_chains:
                rs |= sr_map.get(int(s), set())
        cr = book_info[bid]["compiler_rawi"]
        if cr > 0:
            rs.add(cr)
        wc = Counter(nq)
        rbg = {(nq[k], nq[k + 1]) for k in range(len(nq) - 1) if bg_surprisal(nq[k], nq[k + 1], model) >= 7.0}
        by_gv[int(r.group_id)].append((int(r.version_id), bid, nq, wc, rbg, rs, int(r.copy_book) if pd.notna(r.copy_book) else -1))

    pair_disj = Counter()
    pair_excl = Counter()
    n_clq3 = 0
    n_eval_clq = 0
    for g, items in by_gv.items():
        by_b = defaultdict(list)
        for it in items:
            by_b[it[1]].append(it)
        if len(by_b) < 2:
            continue
        reps = [sorted(bl, key=lambda x: -len(x[2]))[0] for bl in by_b.values()]
        m = len(reps)
        high_c = []
        adj = defaultdict(set)
        for i in range(m):
            _, b1, nq1, wc1, rbg1, rs1, cb1 = reps[i]
            au1 = book_info[b1]["author_no"]
            for j in range(i + 1, m):
                _, b2, nq2, wc2, rbg2, rs2, cb2 = reps[j]
                if au1 == book_info[b2]["author_no"] or cb1 == b2 or cb2 == b1 or (rs1 & rs2):
                    continue
                pk = (b1, b2) if b1 < b2 else (b2, b1)
                pair_disj[pk] += 1
                if len(rbg1 & rbg2) < 2:
                    continue
                d = fast_dice(wc1, len(nq1), wc2, len(nq2))
                if d >= 0.78:
                    tr = longest_verbatim_tract(nq1, nq2, allow_gap=0)
                    if tr >= 6:
                        if len(nq1) >= 10 and len(nq2) >= 10:
                            adj[i].add(j)
                            adj[j].add(i)
                        if d >= 0.80:
                            high_c.append((i, j, pk, d))
        # Check clique >= 3 on len >= 12 themes (approx len(nq) >= 10)
        if sum(1 for r in reps if len(r[2]) >= 10) >= 2:
            n_eval_clq += 1
            has_tri = any((v in adj[w]) for u in adj for v in adj[u] for w in adj[u] if v < w)
            if has_tri:
                n_clq3 += 1
        # Check family-aware exclusivity
        for i, j, pk, d in high_c:
            _, b1, nq1, wc1, _, rs1, _ = reps[i]
            _, b2, nq2, wc2, _, rs2, _ = reps[j]
            au1, au2 = book_info[b1]["author_no"], book_info[b2]["author_no"]
            mx = 0.0
            for k in range(m):
                if k in (i, j):
                    continue
                bk = reps[k][1]
                if book_info[bk]["author_no"] in (au1, au2) or (reps[k][5] & rs1) or (reps[k][5] & rs2):
                    continue
                dk = max(fast_dice(wc1, len(nq1), reps[k][3], len(reps[k][2])),
                         fast_dice(wc2, len(nq2), reps[k][3], len(reps[k][2])))
                if dk > mx:
                    mx = dk
                    if mx > min(d - 0.08, 0.74):
                        break
            if mx <= min(d - 0.08, 0.74):
                pair_excl[pk] += 1

    base_r = sum(pair_excl.values()) / max(1, sum(pair_disj.values()))
    ranked_v = []
    for pk, cnt in pair_excl.items():
        exp = max(1e-6, pair_disj[pk] * base_r)
        z = (cnt - exp) / math.sqrt(exp)
        ranked_v.append((cnt, z, pk[0], pk[1], book_info[pk[0]]["name"], book_info[pk[1]]["name"]))
    ranked_v.sort(key=lambda x: (-x[0], -x[1]))

    # Also check Tafsir Ibn Abi Zamanin (251) <-> Tafsir Yahya b. Sallam (256) on Vault!
    taf_v = con.execute(
        """
        SELECT t1.group_id, t1.tok_cmp AS t1, t2.tok_cmp AS t2
        FROM texts_vault t1 JOIN texts_vault t2 ON t1.group_id = t2.group_id
        WHERE t1.book_id = 251 AND t2.book_id = 256 AND t1.kind='full' AND t2.kind='full'
          AND len(t1.tok_cmp) >= 8 AND len(t2.tok_cmp) >= 8
        """
    ).fetchdf()
    taf_d = {}
    for r in taf_v.itertuples(index=False):
        d = score_pair(list(r.t1), list(r.t2), model)["dice"]
        g = int(r.group_id)
        if g not in taf_d or d > taf_d[g]:
            taf_d[g] = d
    taf_mean = float(np.mean(list(taf_d.values()))) if taf_d else 0.0

    clq_rate = n_clq3 / max(1, n_eval_clq)
    top_pair = ranked_v[0] if ranked_v else (0, 0, -1, -1, "", "")
    is_rabi_muw_top = ({top_pair[2], top_pair[3]} in ({8, 56}, {26, 56})) and (top_pair[1] >= 10.0)
    c4_pass = is_rabi_muw_top and (taf_mean >= 0.75) and (clq_rate < 0.03)
    print("  Top 8 primary distinct-author exclusive conduits on LOCKED 20% VAULT:")
    for cnt, z, b1, b2, n1, n2 in ranked_v[:8]:
        print(f"    excl={cnt:2d} (Z={z:5.1f}) | ({b1:3d}) {n1[:28]:28s} <-> ({b2:3d}) {n2[:28]:28s}")
    print(f"  Tafsir Ibn Abi Zamanin (251) <-> Yahya b. Sallam (256) on Vault (n={len(taf_d)}): mean_Dice={taf_mean:.3f}")
    print(f"  Neptune clique >= 3 rate on Vault: {n_clq3}/{n_eval_clq} ({100*clq_rate:.2f}%)")
    print(f"  >>> CLAIM 4 VERDICT: {'SURVIVED' if c4_pass else 'FALSIFIED'}")
    results["claim4"] = {
        "pass": c4_pass, "top_pair": list(top_pair[:4]), "top_pair_z": float(top_pair[1]),
        "taf_n": len(taf_d), "taf_mean_dice": taf_mean, "clq3": n_clq3, "clq_eval": n_eval_clq, "clq_rate": clq_rate,
    }

    out_json = CACHE_DIR / "vault_results.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved vault/holdout verification results to {out_json} in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
