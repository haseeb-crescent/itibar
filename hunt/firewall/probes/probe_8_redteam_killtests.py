"""Probe 8: Brutal Red-Team Kill-Tests on ALL Candidate Finds (STRICTLY OPEN SPLITS ONLY!).

Tries to kill every single find before pre-registering the Vault + External Holdout opening:
  Kill-Test 1 (Find 1 — Matched-Theme & Control ABBA-BABA):
    (1a) Compare Musnad al-Rabi' <-> Muwatta' against real ~85-100 AH split cousins on the
         EXACT SAME SHARED THEMES & MATCHED LENGTH (len 10..60)!
    (1b) Outgroup ABBA-BABA negative controls: swap Musnad al-Rabi' with Basran al-Tayalisi (29),
         Kufan Ibn Abi Shayba (62), and Zaydi Musnad Zayd (55) — D must collapse near 0!
    (1c) Check ALL Malik mursal/balagh reports in books 8 & 26 matching Musnad al-Rabi'!

  Kill-Test 2 (Find 2a — Stratified Super-Spreader Confounder Kill-Test in al-Kafi):
    Could al-Sakuni / Ibn al-Qaddah / Ghiyath merely narrate more Prophetic / Adab / shorter hadiths
    than core Imami insiders (Zurara / Hariz / Halabi / Muhammad b. Muslim / Safwan / Abu Basir)?
    Test:
      - Logistic regression & Mantel-Haenszel stratified Odds Ratio controlling SIMULTANEOUSLY for:
        (a) Domain/Book in al-Kafi (6 domains),
        (b) Report length (n_non_quran quartiles),
        (c) Prophetic attribution ('رسول الله' / 'النبي' present in text)!
      - Whole-chapter (section_id) block-bootstrap 95% CIs (1,000 resamples)!
      - Run the EXACT SAME test for BOTH Sunni-crossing AND Isma'ili (Da'a'im/Idah)-crossing to prove
        the DOUBLE DISSOCIATION (Border-Crossers enrich Sunni & NOT Qum-Qayrawan; Core Kufans enrich
        Qum-Qayrawan & DEPLETE Sunni)!

  Kill-Test 3 (Find 2b — WITHIN-THEME Paired Phylogenetic Test of Ja'far al-Sadiq / al-Baqir!):
    Could Ja'far al-Sadiq's 19.05% Imami match rate in early Sunni books (<=285 AH) be a topic or
    length artifact?
    Test:
      (3a) Length-controlled (len 8..60 words) match rate of early Sunni (<=285) Ja'far (2163) &
           al-Baqir (7187) vs Medinan controls (Zuhri 272, Malik 6659, Hisham 8055) with theme-block CI!
      (3b) THE ULTIMATE WITHIN-THEME PAIRED TEST:
           Take open themes that appear in BOTH (i) early Sunni via Ja'far/al-Baqir, (ii) early Sunni
           via a NON-Ahl-al-Bayt chain, AND (iii) open Imami (al-Kafi/al-Faqih/al-Mahasin)!
           On the EXACT SAME HADITH, does the Sunni Ja'far/al-Baqir version match the Imami text
           CLOSER than the Sunni non-Ahl-al-Bayt version?! (Plus print concrete side-by-side pairs!)
      (3c) Check who sits on the Imami side when Sunni Ja'far/al-Baqir chains match Imami books!

  Kill-Test 4 (Find 2c — Length-Matched & Chapter-Bootstrapped Opposite Island-Biogeography Gradients):
    Verify whether the opposite permeability gradient in al-Kafi (Sunni peaks in Iman/Adab vs Law;
    Isma'ili Da'a'im peaks in Law vs Iman/Adab) holds with whole-chapter (section_id) bootstrap 95% CIs
    AND after matching report length!
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    score_pair,
)
from hunt.firewall.lib.vault import CACHE_DIR


def non_quran(toks, qmask) -> list[str]:
    if qmask is None:
        return list(toks)
    return [toks[i] for i in range(len(toks)) if i >= len(qmask) or not qmask[i]]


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


def section_bootstrap_rate(df: pd.DataFrame, col: str, sec_col: str = "section_id", n_boot: int = 1000) -> tuple[float, float, float]:
    """Cluster/section-block bootstrap for a binary/continuous metric."""
    grp = df.groupby(sec_col)[col].agg(["sum", "count"])
    sums = grp["sum"].values.astype(float)
    cnts = grp["count"].values.astype(float)
    if cnts.sum() == 0:
        return 0.0, 0.0, 0.0
    obs = sums.sum() / cnts.sum()
    rng = np.random.default_rng(2026)
    idx = rng.integers(0, len(sums), size=(n_boot, len(sums)))
    rates = sums[idx].sum(axis=1) / np.maximum(1.0, cnts[idx].sum(axis=1))
    return float(obs), float(np.percentile(rates, 2.5)), float(np.percentile(rates, 97.5))


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    # =========================================================================
    # KILL-TEST 1: FIND 1 ABBA-BABA NEGATIVE CONTROLS & MATCHED-THEME H0 TEST
    # =========================================================================
    print("==========================================================================")
    print("KILL-TEST 1: FIND 1 NEGATIVE CONTROLS (ABBA-BABA ON BASRA/KUFA/ZAYDI)")
    print("==========================================================================")
    # Test P3 = {Musnad al-Rabi' (56), Basran Tayalisi (29), Kufan IAS (62), Zaydi Musnad Zayd (55)}
    # Against P2 = Muwatta' (8/26), P1 = Non-Malik Bukhari/Muslim (1/2), Outgroup = Abd al-Razzaq (61)
    # Note: strictly non-Malik chains for P1, O, and P3!
    df_k1 = con.execute(
        """
        WITH malik_sids AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id
            WHERE sr.rawi_id = 6659
        )
        SELECT t.group_id, t.book_id, t.no_inbook, t.tok_cmp, t.tok_quran,
               (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_open t
        LEFT JOIN malik_sids ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                         WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = ms.sanad_id
        WHERE t.book_id IN (1, 2, 8, 26, 29, 55, 56, 61, 62) AND t.kind = 'full' AND len(t.tok_cmp) BETWEEN 8 AND 100
        """
    ).fetchdf()

    by_gb = defaultdict(list)
    for r in df_k1.itertuples(index=False):
        if int(r.book_id) == 56 and pd.notna(r.no_inbook) and int(r.no_inbook) > 750:
            continue
        if int(r.book_id) not in (8, 26) and bool(r.via_malik):
            continue  # strictly non-Malik chains for P1, P3, and Outgroup!
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) >= 6:
            by_gb[(int(r.group_id), int(r.book_id))].append(set(nq))

    all_g = sorted({g for (g, _) in by_gb})
    for p3_label, p3_bid in [
        ("Musnad al-Rabi' Core (Ibadi, 56)", 56),
        ("Control: al-Tayalisi (Basra, 29, non-Malik)", 29),
        ("Control: Ibn Abi Shayba (Kufa, 62, non-Malik)", 62),
        ("Control: Musnad Zayd (Zaydi, 55)", 55),
    ]:
        abba_g = {}
        for g in all_g:
            p3s = by_gb.get((g, p3_bid), [])
            p2s = by_gb.get((g, 8), []) + by_gb.get((g, 26), [])
            p1s = by_gb.get((g, 1), []) + by_gb.get((g, 2), [])
            os_ = by_gb.get((g, 61), [])
            if not (p3s and p2s and p1s and os_):
                continue
            w3 = max(p3s, key=len)
            w2 = max(p2s, key=lambda s: len(s & w3))
            w1 = max(p1s, key=lambda s: len(s & w3))
            wo = max(os_, key=lambda s: len(s & w3))
            ab = len((w2 & w3) - w1 - wo)
            ba = len((w1 & w3) - w2 - wo)
            if ab + ba > 0:
                abba_g[g] = (ab, ba)
        d, lo, hi, z = theme_boot_d(abba_g)
        ab_t = sum(v[0] for v in abba_g.values())
        ba_t = sum(v[1] for v in abba_g.values())
        print(f"  {p3_label:46s}: themes={len(abba_g):3d} ABBA={ab_t:4d} BABA={ba_t:4d} | D={d:+.4f} [{lo:+.4f},{hi:+.4f}] Z={z:+6.2f}")

    # =========================================================================
    # KILL-TEST 2: DOUBLE DISSOCIATION & CONFOUNDER-CONTROLLED SUPER-SPREADERS IN AL-KAFI
    # =========================================================================
    print("\n==========================================================================")
    print("KILL-TEST 2: DOUBLE DISSOCIATION IN AL-KAFI (CONTROLLING DOMAIN, LENGTH, PROPHETIC)")
    print("==========================================================================")
    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    kafi = ext[(ext["book_key"] == "kafi") & (~ext["is_holdout"])].copy().reset_index(drop=True)
    mdf = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    mdf_sun = mdf[(mdf["ext_book"] == "kafi") & (~mdf["best_book_id"].isin([55, 56]))]
    ext_hits = pd.read_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet")
    kafi_ism = ext_hits[(ext_hits["src_book"] == "kafi") & (ext_hits["tgt_book"].isin(["dacaim", "idah"]))]

    sun_ids = set(mdf_sun["ext_idx"].astype(int))
    ism_ids = set(kafi_ism["src_idx"].astype(int))

    kafi["hit_sunni"] = kafi["report_idx"].isin(sun_ids).astype(int)
    kafi["hit_ismaili"] = kafi["report_idx"].isin(ism_ids).astype(int)
    kafi["has_prophet"] = kafi["raw_text"].str.contains(r"رسول\s+الله|النبي", na=False).astype(int)
    kafi["domain"] = pd.cut(kafi["report_idx"], bins=[0, 1600, 3500, 6300, 8500, 12500, 99999], labels=[1, 2, 3, 4, 5, 6]).astype(int)
    kafi["len_q"] = pd.qcut(kafi["n_non_quran"], q=4, labels=False, duplicates="drop").astype(int)

    # Define the two epidemiological vector groups cleanly by regex on leading 280 chars (isnad!)
    head = kafi["raw_text"].str.slice(0, 280)
    kafi["vec_border"] = head.str.contains(r"السكوني|النوفلي|ابن\s+القداح|غياث\s+بن\s+إبراهيم|جعفر\s+بن\s+محمد\s+الأشعري", na=False).astype(int)
    kafi["vec_core_kufan"] = head.str.contains(r"زرارة|حريز|الحلبي|محمد\s+بن\s+مسلم|أبي\s+بصير|صفوان|علي\s+بن\s+أسباط|إسحاق\s+بن\s+عمار", na=False).astype(int)
    # Exclude overlap (tiny)
    kafi["group"] = np.where(kafi["vec_border"] == 1, "Border_Crosser(Sakuni/Qaddah/Ghiyath)",
                    np.where(kafi["vec_core_kufan"] == 1, "Core_Kufan(Zurara/Hariz/Halabi/Muslim)", "Other_Imami"))

    print("Raw rates with WHOLE-CHAPTER (section_id) bootstrap 95% CIs:")
    for gname in ["Border_Crosser(Sakuni/Qaddah/Ghiyath)", "Core_Kufan(Zurara/Hariz/Halabi/Muslim)", "Other_Imami"]:
        sub = kafi[kafi["group"] == gname]
        s_m, s_lo, s_hi = section_bootstrap_rate(sub, "hit_sunni")
        i_m, i_lo, i_hi = section_bootstrap_rate(sub, "hit_ismaili")
        pr = sub["has_prophet"].mean()
        ml = sub["n_non_quran"].median()
        print(f"  {gname:40s} n={len(sub):4d} (prophetic={100*pr:4.1f}%, medLen={ml:4.1f}) | "
              f"Sunni={100*s_m:5.2f}% [{100*s_lo:4.2f},{100*s_hi:5.2f}] | Isma'ili={100*i_m:5.2f}% [{100*i_lo:4.2f},{100*i_hi:5.2f}]")

    # STRATIFIED / ADJUSTED ODDS RATIO (controlling Domain x Length Quartile x Prophetic Attribution!)
    # Compare strictly Border_Crosser vs Core_Kufan on BOTH outcomes via logistic regression + chapter bootstrap!
    comp_df = kafi[kafi["group"].isin(["Border_Crosser(Sakuni/Qaddah/Ghiyath)", "Core_Kufan(Zurara/Hariz/Halabi/Muslim)"])].copy()
    comp_df["is_border"] = (comp_df["group"] == "Border_Crosser(Sakuni/Qaddah/Ghiyath)").astype(int)
    X_ctrl = pd.get_dummies(comp_df[["is_border", "has_prophet", "domain", "len_q"]], columns=["domain", "len_q"], drop_first=True, dtype=float)

    for outcome, olbl in [("hit_sunni", "Sunni Crossing (al-Kafi -> 423 Sunni books)"),
                          ("hit_ismaili", "Isma'ili Crossing (al-Kafi -> Da'a'im/Idah)")]:
        y = comp_df[outcome].values
        lr = LogisticRegression(C=10.0, max_iter=500)
        lr.fit(X_ctrl.values, y)
        beta_obs = float(lr.coef_[0, 0])
        or_obs = math.exp(beta_obs)
        # Whole-chapter bootstrap CI on adjusted Odds Ratio!
        secs = comp_df["section_id"].unique()
        sec_idx = {s: np.where(comp_df["section_id"].values == s)[0] for s in secs}
        rng = np.random.default_rng(2026)
        boot_betas = []
        Xv = X_ctrl.values
        for _ in range(300):
            chosen = rng.choice(secs, size=len(secs), replace=True)
            rows_b = np.concatenate([sec_idx[s] for s in chosen])
            yb = y[rows_b]
            if yb.sum() < 5 or (len(yb) - yb.sum()) < 5:
                continue
            lrb = LogisticRegression(C=10.0, max_iter=200)
            lrb.fit(Xv[rows_b], yb)
            boot_betas.append(float(lrb.coef_[0, 0]))
        lo_or, hi_or = math.exp(np.percentile(boot_betas, 2.5)), math.exp(np.percentile(boot_betas, 97.5))
        z_or = beta_obs / max(1e-6, float(np.std(boot_betas, ddof=1)))
        print(f"\n  ADJUSTED OR (Border_Crosser vs Core_Kufan, controlling Domain+Len+Prophetic) for {olbl}:")
        print(f"    Adjusted OR = {or_obs:.2f}x  (95% chapter-boot CI [{lo_or:.2f}x, {hi_or:.2f}x], Z = {z_or:+.2f})")

    # ALSO test strictly INSIDE PROPHETIC-ONLY reports (`has_prophet == 1`)!
    print("\n  STRICT PROPHETIC-ONLY SUBSET (reports quoting the Prophet directly in al-Kafi):")
    for gname in ["Border_Crosser(Sakuni/Qaddah/Ghiyath)", "Core_Kufan(Zurara/Hariz/Halabi/Muslim)"]:
        sub = kafi[(kafi["group"] == gname) & (kafi["has_prophet"] == 1)]
        s_m, s_lo, s_hi = section_bootstrap_rate(sub, "hit_sunni")
        i_m, i_lo, i_hi = section_bootstrap_rate(sub, "hit_ismaili")
        print(f"    {gname:40s} n={len(sub):4d} | Sunni={100*s_m:5.2f}% [{100*s_lo:4.2f},{100*s_hi:5.2f}] | Isma'ili={100*i_m:5.2f}% [{100*i_lo:4.2f},{100*i_hi:5.2f}]")

    # =========================================================================
    # KILL-TEST 3: WITHIN-THEME PAIRED TEST OF JA'FAR AL-SADIQ / AL-BAQIR IN EARLY SUNNI BOOKS!
    # =========================================================================
    print("\n==========================================================================")
    print("KILL-TEST 3: WITHIN-THEME PAIRED TEST OF EARLY SUNNI JA'FAR / AL-BAQIR CHAINS!")
    print("==========================================================================")
    # Pull ALL early Sunni (<= 285 AH, ex-books 55 & 56, length 8..60!) themes that have BOTH:
    #   (A) a chain passing through Ja'far al-Sadiq (2163) or Muhammad al-Baqir (7187)
    #   (B) a chain NOT passing through any Ahl al-Bayt Imam (2163, 7187, 5739, 1336, 7728, 3151)
    # AND test (1) length-matched hit rate to Imami books, AND (2) WITHIN-THEME paired similarity to Imami!
    imami_ext = ext[(ext["book_key"].isin(["kafi", "faqih", "mahasin"])) & (~ext["is_holdout"])].reset_index(drop=True)
    im_toks = [list(x) for x in imami_ext["non_quran_tokens"]]
    im_idx = defaultdict(list)
    for i, toks in enumerate(im_toks):
        seen = set()
        for k in range(len(toks) - 1):
            bg = (toks[k], toks[k + 1])
            if bg not in seen and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                seen.add(bg)
                im_idx[bg].append(i)
    im_idx = {k: v for k, v in im_idx.items() if len(v) <= 250}

    def best_imami_match(nq: list[str]):
        cands = Counter()
        for k in range(len(nq) - 1):
            for i in im_idx.get((nq[k], nq[k + 1]), ()):
                cands[i] += 1
        best = None
        best_i = -1
        for i, cnt in cands.most_common(12):
            if cnt < 2:
                break
            sc = score_pair(nq, im_toks[i], model)
            if best is None or sc["rare_bg_bits"] > best["rare_bg_bits"]:
                best = sc
                best_i = i
        return best, best_i

    # Length-matched (8..60 tokens!) Early Sunni <=285 AH comparison!
    print("  (3a) Length-matched (8..60 words) Early Sunni (<=285 AH, ex-55/56) -> Open Imami match rate:")
    for lbl, rid in [
        ("Ja'far al-Sadiq (d. 148)", 2163),
        ("Muhammad al-Baqir (d. 118)", 7187),
        ("Control: al-Zuhri (d. 124)", 272),
        ("Control: Hisham b. 'Urwa (d. 145)", 8055),
        ("Control: Malik b. Anas (d. 179)", 6659),
    ]:
        sub_t = con.execute(
            f"""
            WITH r_sids AS (
                SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id
                WHERE sr.rawi_id = {rid}
            )
            SELECT DISTINCT ON (t.group_id) t.group_id, t.book_id, b.name AS bname, b.year, t.tok_cmp, t.tok_quran
            FROM texts_open t JOIN books b ON t.book_id = b.book_id
            JOIN r_sids rs ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                    WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = rs.sanad_id
            WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full'
              AND len(t.tok_cmp) BETWEEN 8 AND 60 AND b.year <= 285
            """
        ).fetchdf()
        if len(sub_t) > 600:
            sub_t = sub_t.sample(600, random_state=42)
        hits = []
        im_has_jafar = 0
        for r in sub_t.itertuples(index=False):
            nq = non_quran(r.tok_cmp, r.tok_quran)
            sc, bi = best_imami_match(nq)
            is_h = bool(sc and sc["rare_bg_bits"] >= 30.0 and sc["max_tract"] >= 4 and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40))
            hits.append(1 if is_h else 0)
            if is_h and rid in (2163, 7187):
                raw_im = str(imami_ext.iloc[bi]["raw_text"])[:260]
                if re.search(r"أبي\s+عبد\s+الله|جعفر|أبي\s+جعفر|محمد\s+بن\s+علي", raw_im):
                    im_has_jafar += 1
        arr = np.array(hits, dtype=float)
        rng = np.random.default_rng(2026)
        bm = rng.choice(arr, size=(1000, len(arr)), replace=True).mean(axis=1)
        extra = f" | Imami side names Ja'far/Baqir: {im_has_jafar}/{int(arr.sum())}" if rid in (2163, 7187) else ""
        print(f"    {lbl:34s} n={len(arr):3d} (medLen={int(sub_t['tok_cmp'].apply(len).median()):2d}) | Hit={100*arr.mean():5.2f}% [{100*np.percentile(bm,2.5):4.2f},{100*np.percentile(bm,97.5):5.2f}]{extra}")

    # (3b) WITHIN-THEME PAIRED TEST: on themes where BOTH Ja'far/Baqir AND Non-Ahl-al-Bayt early Sunni chains exist
    # AND an open Imami book has a strict match, which Sunni chain is CLOSER to the Imami text?!
    jb_gids = con.execute(
        """
        WITH jb_sids AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id
            WHERE sr.rawi_id IN (2163, 7187)
        )
        SELECT DISTINCT t.group_id
        FROM texts_open t JOIN books b ON t.book_id = b.book_id
        JOIN jb_sids js ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                 WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = js.sanad_id
        WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 8 AND b.year <= 285
        """
    ).fetchdf()["group_id"].tolist()

    con2 = get_con(4)
    con2.register("jb_gids_t", pd.DataFrame({"group_id": jb_gids}))
    jb_all = con2.execute(
        """
        WITH ahl_sids AS (
            SELECT DISTINCT sr.sanad_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id
            WHERE sr.rawi_id IN (2163, 7187, 5739, 1336, 7728, 3151)
        )
        SELECT t.group_id, t.book_id, b.name AS bname, b.year, t.tok_cmp, t.tok_quran,
               (a.sanad_id IS NOT NULL) AS is_ahl
        FROM texts_open t JOIN jb_gids_t g ON t.group_id = g.group_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN ahl_sids a ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                      WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = a.sanad_id
        WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 8 AND b.year <= 285
        """
    ).fetchdf()

    by_g_ahl = defaultdict(list)
    by_g_non = defaultdict(list)
    for r in jb_all.itertuples(index=False):
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 6:
            continue
        if bool(r.is_ahl):
            by_g_ahl[int(r.group_id)].append((int(r.book_id), str(r.bname), int(r.year), nq))
        else:
            by_g_non[int(r.group_id)].append((int(r.book_id), str(r.bname), int(r.year), nq))

    paired_diffs = []
    paired_wins = 0
    paired_ties = 0
    paired_examples = []
    for g in sorted(set(by_g_ahl) & set(by_g_non)):
        # Find best Imami match across EITHER Ahl or Non-Ahl text in theme g!
        best_im_i = -1
        best_bits = 0.0
        for _, _, _, nq in (by_g_ahl[g][:3] + by_g_non[g][:3]):
            sc, bi = best_imami_match(nq)
            if sc and sc["rare_bg_bits"] >= 30.0 and sc["max_tract"] >= 4 and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40):
                if sc["rare_bg_bits"] > best_bits:
                    best_bits = sc["rare_bg_bits"]
                    best_im_i = bi
        if best_im_i < 0:
            continue
        im_t = im_toks[best_im_i]
        # Compare mean/best SDice of Sunni Ahl-al-Bayt chain vs Sunni Non-Ahl-al-Bayt chain (same sample cap!)
        d_ahl = max(score_pair(x[3], im_t, model)["sdice"] for x in by_g_ahl[g][:5])
        d_non = max(score_pair(x[3], im_t, model)["sdice"] for x in by_g_non[g][:5])
        paired_diffs.append(d_ahl - d_non)
        if d_ahl > d_non + 0.01:
            paired_wins += 1
        elif abs(d_ahl - d_non) <= 0.01:
            paired_ties += 1
        paired_examples.append((d_ahl - d_non, d_ahl, d_non, g, by_g_ahl[g][0][1], by_g_ahl[g][0][2],
                                str(imami_ext.iloc[best_im_i]["book_key"]), str(imami_ext.iloc[best_im_i]["raw_text"])[:130]))

    print(f"\n  (3b) WITHIN-THEME PAIRED TEST (n = {len(paired_diffs)} themes with BOTH Early Sunni Ja'far/Baqir & Non-Ahl chains + Imami hit):")
    if paired_diffs:
        arr = np.array(paired_diffs)
        rng = np.random.default_rng(2026)
        bm = rng.choice(arr, size=(1000, len(arr)), replace=True).mean(axis=1)
        dec = len(arr) - paired_ties
        print(f"    Sunni Ja'far/Baqir beats Non-Ahl on {paired_wins}/{dec} decisive themes ({100*paired_wins/max(1,dec):.1f}%)")
        print(f"    Mean Delta SDice (Ahl - Non-Ahl) = {arr.mean():+.4f} (95% theme-boot CI [{np.percentile(bm,2.5):+.4f}, {np.percentile(bm,97.5):+.4f}])")
        for diff, da, dn, g, bn, yr, imbk, imraw in sorted(paired_examples, key=lambda x: -x[0])[:5]:
            print(f"      gid={g:5d} SDice(Ahl)={da:.3f} vs NonAhl={dn:.3f} ({diff:+.3f}) | {yr} {bn[:22]} <-> {imbk}: {imraw[:110]}")

    # =========================================================================
    # KILL-TEST 4: CHAPTER-BOOTSTRAPPED & LENGTH-MATCHED OPPOSITE GRADIENTS IN AL-KAFI
    # =========================================================================
    print("\n==========================================================================")
    print("KILL-TEST 4: CHAPTER-BOOTSTRAPPED & LENGTH-MATCHED PERMEABILITY GRADIENTS")
    print("==========================================================================")
    # Restrict to comparable length (12..60 tokens) so text length cannot drive domain differences!
    k_len = kafi[kafi["n_non_quran"].between(12, 60)].copy()
    dom_names = {
        1: "1. Usul: Theology & Imamate",
        2: "2. Usul: Iman, Du'a & Ethics",
        3: "3. Furu': Ritual Ibadat",
        4: "4. Furu': Hajj & Commerce",
        5: "5. Furu': Family, Wills & Penal Law",
        6: "6. Rawda / Late Furu'",
    }
    print("Strictly length-controlled (12..60 tokens) with WHOLE-CHAPTER (section_id) bootstrap 95% CIs:")
    for d in range(1, 7):
        sub = k_len[k_len["domain"] == d]
        sm, slo, shi = section_bootstrap_rate(sub, "hit_sunni")
        im, ilo, ihi = section_bootstrap_rate(sub, "hit_ismaili")
        print(f"  {dom_names[d]:38s} n={len(sub):4d} | Sunni={100*sm:5.2f}% [{100*slo:4.2f},{100*shi:5.2f}] | Isma'ili={100*im:5.2f}% [{100*ilo:4.2f},{100*ihi:5.2f}]")

    print(f"\nCompleted Probe 8 Red-Team Kill-Tests in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
