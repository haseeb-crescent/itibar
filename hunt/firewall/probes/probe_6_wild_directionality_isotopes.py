"""Probe 6 (Wild Experiments W1-W5):
  W1: Reverse-Direction Smuggling Test (Shi'i -> Late Sunni! e.g. al-Quda'i in Fatimid Cairo, Abu Nu'aym, Tabarani)
  W2: Four-Community Ja'far al-Sadiq / al-Baqir / Musa al-Kazim DNA Test (STRICTLY excluding books 55 & 56!)
  W3: Lexical Isotope Geochemistry (chain-blind, honorific- & name-stripped Sunni vs Imami isotope classifier!)
  W4: Ancient-DNA Molecular Clock across ALL community pairs calibrated on real itibar LCA eras (60-260 AH)
  W5: Customs Word-Swap Forensics (asymmetric 1-to-1 lexical substitutions across the Sunni <-> Imami border!)

Strictly operates on Open 80% itibar split and Open 50% external halves (mudawwana_ghanim_kubra excluded!).
"""
from __future__ import annotations

import difflib
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import roc_auc_score

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import build_or_load_surprisal_model, score_pair
from hunt.firewall.lib.vault import CACHE_DIR


def non_quran(toks, qmask) -> list[str]:
    if qmask is None:
        return list(toks)
    return [toks[i] for i in range(len(toks)) if i >= len(qmask) or not qmask[i]]


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext_open = ext[(~ext["is_holdout"]) & (ext["book_key"] != "mudawwana_ghanim_kubra")].copy()
    mdf = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    mdf = mdf[mdf["ext_book"] != "mudawwana_ghanim_kubra"].copy()
    # Strictly Sunni matches (exclude books 55 Musnad Zayd & 56 Musnad al-Rabi')
    mdf_sun = mdf[~mdf["best_book_id"].isin([55, 56])].copy()

    # =========================================================================
    # W1: REVERSE-DIRECTION SMUGGLING TEST (EARLY IMAMI -> LATE SUNNI ONLY!)
    # =========================================================================
    print("==========================================================================")
    print("W1: REVERSE-DIRECTION SMUGGLING TEST (IMAMI -> LATE SUNNI BOOKS, EX-55/56)")
    print("==========================================================================")
    # For EVERY open theme in itibar (excluding books 55 & 56!), find the EARLIEST Sunni book year
    # and the total number of early (<=279 AH) vs late (>=320 AH) Sunni witnesses!
    theme_era = con.execute(
        """
        SELECT
            t.group_id,
            MIN(CASE WHEN t.book_id NOT IN (55, 56) AND b.year IS NOT NULL THEN b.year END) AS min_sunni_yr,
            COUNT(DISTINCT CASE WHEN t.book_id NOT IN (55, 56) AND b.year <= 285 THEN t.book_id END) AS n_early_books,
            COUNT(DISTINCT CASE WHEN t.book_id NOT IN (55, 56) AND b.year >= 320 THEN t.book_id END) AS n_late_books
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 6
        GROUP BY 1
        """
    ).fetchdf()
    te_map = {
        int(r.group_id): (int(r.min_sunni_yr) if pd.notna(r.min_sunni_yr) else 999,
                          int(r.n_early_books), int(r.n_late_books))
        for r in theme_era.itertuples(index=False)
    }

    mdf_sun["min_sunni_yr"] = [te_map.get(int(g), (999, 0, 0))[0] for g in mdf_sun["group_id"]]
    mdf_sun["n_early_sunni"] = [te_map.get(int(g), (999, 0, 0))[1] for g in mdf_sun["group_id"]]

    # Check fraction of matches where the theme is ABSENT from ALL early Sunni books (<= 285 AH) — i.e.,
    # first appears on the Sunni side AFTER al-Barqi (274) / al-Kulayni (329)!
    base_late_only = float((theme_era["n_early_books"] == 0).mean())
    print(f"Baseline fraction of all open itibar themes absent from <=285 AH Sunni books: {100*base_late_only:.1f}%")
    for bk in ["kafi", "mahasin", "faqih", "basair", "dacaim", "amali_ahmad", "sulaym", "mudawwana_ghanim"]:
        s = mdf_sun[mdf_sun["ext_book"] == bk]
        hi_s = s[(s["scont"] >= 0.60) & (s["max_tract"] >= 6)]
        n_lo = int((s["n_early_sunni"] == 0).sum())
        n_lo_hi = int((hi_s["n_early_sunni"] == 0).sum())
        print(f"  {bk:18s}: all_hits={len(s):3d} (late-Sunni-only={n_lo:3d}, {100*n_lo/max(1,len(s)):4.1f}%) | hi_verb={len(hi_s):3d} (late-Sunni-only={n_lo_hi:3d}, {100*n_lo_hi/max(1,len(hi_s)):4.1f}%)")

    # Which LATE Sunni books (year >= 320 AH) have the highest excess rate of Imami-only late hits?!
    imami_late = mdf_sun[(mdf_sun["ext_book"].isin(["kafi", "mahasin", "basair", "qurb"])) & (mdf_sun["n_early_sunni"] == 0) & (mdf_sun["scont"] >= 0.60) & (mdf_sun["max_tract"] >= 6)]
    print(f"\nImami (274-329 AH) high-conf matches ABSENT from ALL <=285 AH Sunni books: n = {len(imami_late)}")
    print("Top winning late Sunni books on these Imami-first / late-Sunni-only reports:")
    # Normalize by each late book's total late-only themes!
    late_bk_sizes = con.execute(
        """
        WITH late_g AS (
            SELECT group_id FROM texts_open t JOIN books b ON t.book_id = b.book_id
            WHERE t.kind='full' AND t.book_id NOT IN (55,56)
            GROUP BY 1 HAVING MIN(b.year) > 285
        )
        SELECT b.book_id, b.name, b.year, COUNT(DISTINCT t.group_id) AS n_late_g
        FROM texts_open t JOIN books b ON t.book_id = b.book_id JOIN late_g l ON t.group_id = l.group_id
        WHERE t.kind='full' AND t.book_id NOT IN (55,56)
        GROUP BY 1,2,3
        """
    ).fetchdf()
    lb_map = {int(r.book_id): (str(r.name), int(r.year), int(r.n_late_g)) for r in late_bk_sizes.itertuples(index=False)}
    tot_lb = sum(v[2] for v in lb_map.values())
    vc_l = imami_late["best_book_id"].value_counts()
    rows_l = []
    for bid, cnt in vc_l.items():
        if int(bid) not in lb_map or cnt < 2:
            continue
        bn, byr, bsz = lb_map[int(bid)]
        exp = len(imami_late) * (bsz / tot_lb)
        z = (cnt - exp) / math.sqrt(max(0.5, exp))
        rows_l.append((z, cnt / max(0.5, exp), cnt, exp, int(bid), byr, bn))
    rows_l.sort(key=lambda x: -x[0])
    for z, lift, cnt, exp, bid, byr, bn in rows_l[:15]:
        print(f"  book {bid:3d} ({byr:3d} AH) {bn[:38]:38s} hits={cnt:2d} (exp={exp:4.2f}, lift={lift:5.1f}x, Z={z:+5.1f})")

    print("\nTop 8 concrete Imami-first (274-329 AH) -> Late-Sunni-only (absent <=285 AH) verbatim hits:")
    for r in imami_late.sort_values("rare_bg_bits", ascending=False).head(8).itertuples(index=False):
        print(f"  [{r.ext_book} d.{r.ext_death}] -> [{r.best_book_year} AH {r.best_book_name[:28]}] (first Sunni={r.min_sunni_yr} AH) | bits={r.rare_bg_bits:.1f} tract={r.exact_tract} scont={r.scont:.2f}")
        print(f"    IMAMI: {r.ext_raw[:160]}")
        print(f"    SUNNI: {r.best_matn[:160]}")

    # =========================================================================
    # W2: STRICTLY-SUNNI (EX-55/56) JA'FAR AL-SADIQ & AHL AL-BAYT DNA TEST!
    # =========================================================================
    print("\n==========================================================================")
    print("W2: FOUR-COMMUNITY JA'FAR AL-SADIQ / AHL AL-BAYT DNA TEST (STRICTLY EX-55/56!)")
    print("==========================================================================")
    # Test EVERY strictly Sunni text in texts_open (book_id NOT IN 55, 56) carrying Ja'far al-Sadiq (2163),
    # al-Baqir (7187), Musa al-Kazim (7728), Ali Zayn al-'Abidin (5739), Zayd b. Ali (3151),
    # vs same-era Medinan Sunni control teachers (al-Zuhri 6959, Nafi' 7782, Hisham b. 'Urwa 8018)!
    # First look up exact rawi_ids for al-Zuhri, Nafi', Hisham b. 'Urwa, Malik!
    ctrl_rawis = con.execute(
        """
        SELECT r.id, r.name, r.death_year, COUNT(DISTINCT sr.sanad_id) AS n_s
        FROM rawis r JOIN sanad_rawis sr ON r.id = sr.rawi_id JOIN chains_open c ON sr.sanad_id = c.sanad_id
        WHERE r.id IN (2163, 7187, 7728, 5739, 3151, 1336, 6659)
           OR r.name LIKE '%محمد بن مسلم بن عبيد الله بن عبد الله بن شهاب%'
           OR r.name LIKE '%نافع مولى ابن عمر%'
           OR r.name LIKE '%هشام بن عروة بن الزبير%'
        GROUP BY 1, 2, 3
        ORDER BY n_s DESC
        """
    ).fetchdf()
    print("Target Ahl al-Bayt & Medinan Control rawis:")
    print(ctrl_rawis.head(12).to_string(index=False))

    # Build fast inverted index on OPEN-HALF Imami (kafi+faqih+mahasin) AND OPEN-HALF Isma'ili (dacaim+idah)!
    imami_ext = ext_open[ext_open["book_key"].isin(["kafi", "faqih", "mahasin"])].reset_index(drop=True)
    ism_ext = ext_open[ext_open["book_key"].isin(["dacaim", "idah"])].reset_index(drop=True)
    from hunt.firewall.lib.surprisal import bg_surprisal

    def build_ext_idx(df):
        tlist = [list(x) for x in df["non_quran_tokens"]]
        idx = defaultdict(list)
        for i, toks in enumerate(tlist):
            seen = set()
            for k in range(len(toks) - 1):
                bg = (toks[k], toks[k + 1])
                if bg not in seen and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                    seen.add(bg)
                    idx[bg].append(i)
        return tlist, {k: v for k, v in idx.items() if len(v) <= 250}

    im_toks, im_idx = build_ext_idx(imami_ext)
    is_toks, is_idx = build_ext_idx(ism_ext)

    def has_strict_match(nq: list[str], tlist, idx) -> bool:
        cands = Counter()
        for k in range(len(nq) - 1):
            for i in idx.get((nq[k], nq[k + 1]), ()):
                cands[i] += 1
        for i, cnt in cands.most_common(10):
            if cnt < 2:
                break
            sc = score_pair(nq, tlist[i], model)
            if sc["rare_bg_bits"] >= 30.0 and sc["max_tract"] >= 4 and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40):
                return True
        return False

    # Pull strictly Sunni (book_id NOT IN 55, 56!) texts passing through each target narrator!
    # Pick exact IDs from ctrl_rawis
    target_ids = []
    for r in ctrl_rawis.itertuples(index=False):
        if int(r.id) in (2163, 7187, 7728, 5739, 3151, 6659) or int(r.n_s) >= 5000:
            target_ids.append((int(r.id), str(r.name)[:30], int(r.death_year) if pd.notna(r.death_year) else -1))

    print("\nTesting STRICTLY SUNNI (ex-books 55 & 56) texts by narrator -> match rate to OPEN Imami & Isma'ili books:")
    print(f"  {'Narrator':32s} {'d.AH':>4s} {'Era':10s} {'SunniN':>6s} {'ImamiHit':>9s} {'Rate%':>7s} {'IsmailiHit':>10s} {'Rate%':>7s}")
    print("  " + "-" * 94)
    for rid, rname, rdeath in target_ids[:10]:
        sub_t = con.execute(
            f"""
            WITH r_sids AS (
                SELECT DISTINCT sr.sanad_id
                FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id
                WHERE sr.rawi_id = {rid}
            )
            SELECT DISTINCT ON (t.group_id, CASE WHEN b.year <= 285 THEN 'Early<=285' ELSE 'Late>285' END)
                t.group_id, b.year AS book_year,
                CASE WHEN b.year <= 285 THEN 'Early<=285' ELSE 'Late>285' END AS era,
                t.tok_cmp, t.tok_quran
            FROM texts_open t
            JOIN books b ON t.book_id = b.book_id
            JOIN r_sids rs ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1]
                                    WHEN len(t.chains)>0 THEN t.chains[1] ELSE NULL END) = rs.sanad_id
            WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 8 AND b.year IS NOT NULL
            """
        ).fetchdf()
        # Sample up to 600 unique themes per era for huge control narrators (Zuhri/Malik/Nafi) for speed
        for era_lbl in ["Early<=285", "Late>285"]:
            es = sub_t[sub_t["era"] == era_lbl]
            if len(es) == 0:
                continue
            if len(es) > 600:
                es = es.sample(600, random_state=42)
            h_im, h_is = 0, 0
            for r in es.itertuples(index=False):
                nq = non_quran(r.tok_cmp, r.tok_quran)
                if len(nq) < 6:
                    continue
                if has_strict_match(nq, im_toks, im_idx):
                    h_im += 1
                if has_strict_match(nq, is_toks, is_idx):
                    h_is += 1
            n_e = len(es)
            print(f"  {rname:32s} {rdeath:4d} {era_lbl:10s} {n_e:6d} {h_im:9d} {100*h_im/n_e:6.2f}% {h_is:10d} {100*h_is/n_e:6.2f}%")

    # =========================================================================
    # W3: LEXICAL ISOTOPE GEOCHEMISTRY (CHAIN-BLIND SUNNI vs IMAMI CLASSIFIER!)
    # =========================================================================
    print("\n==========================================================================")
    print("W3: LEXICAL ISOTOPE GEOCHEMISTRY (HONORIFIC- & NAME-STRIPPED DIRECTIONALITY)")
    print("==========================================================================")
    # Strip sectarian names/honorifics AND train on STRICTLY NON-MATCHING reports from al-Kafi vs early Sunni!
    _NAME_STRIP = {
        "جعفر", "صادق", "الصادق", "باقر", "الباقر", "علي", "امير", "المءمنين", "الحسن", "الحسين",
        "فاطمه", "الرضا", "موسي", "الكاظم", "ابي", "ابو", "هريره", "عاءشه", "عمر", "بكر", "عثمان",
        "معاويه", "الشيعه", "شيعه", "الامام", "الاءمه", "امام", "وصي", "الوصي", "مهدي", "المهدي",
        "زراره", "حريز", "الحلبي", "السكوني", "النوفلي", "الزهري", "مالك", "نافع", "انس", "عباس",
        "مسعود", "جابر", "زيد", "سعيد", "الخدري", "صلي", "وسلم", "عليه", "السلام", "رضي", "الله",
        "رسول", "النبي", "قال", "قالت", "فقال", "قلت", "فقلت", "سالته", "سالت", "سمعت", "يقول",
    }

    def isotope_doc(toks: list[str]) -> str:
        return " ".join(w for w in toks if w not in _NAME_STRIP and len(w) >= 2)

    kafi_open = ext_open[ext_open["book_key"] == "kafi"].reset_index(drop=True)
    kafi_hit_ids = set(mdf_sun[mdf_sun["ext_book"] == "kafi"]["ext_idx"].astype(int))
    kafi_nonhit = kafi_open[~kafi_open["report_idx"].isin(kafi_hit_ids)]

    # Pull 6,000 non-matching Sunni open texts (excluding books 55, 56 and matched group_ids!)
    hit_gids = set(mdf_sun[mdf_sun["ext_book"] == "kafi"]["group_id"].astype(int))
    sun_sample = con.execute(
        """
        SELECT group_id, tok_cmp, tok_quran
        FROM texts_open t JOIN books b ON t.book_id = b.book_id
        WHERE t.kind='full' AND len(t.tok_cmp) BETWEEN 12 AND 80
          AND t.book_id NOT IN (55, 56) AND b.year BETWEEN 179 AND 330
        USING SAMPLE reservoir(8000 ROWS) REPEATABLE (42)
        """
    ).fetchdf()
    sun_nonhit = sun_sample[~sun_sample["group_id"].isin(hit_gids)].head(5500)
    kafi_filt = kafi_nonhit[kafi_nonhit["n_non_quran"].between(12, 80)]
    kafi_train = kafi_filt.sample(min(5500, len(kafi_filt)), random_state=42)

    X_docs = [isotope_doc(non_quran(r.tok_cmp, r.tok_quran)) for r in sun_nonhit.itertuples(index=False)] + \
             [isotope_doc(list(r.non_quran_tokens)) for r in kafi_train.itertuples(index=False)]
    y_iso = np.array([0] * len(sun_nonhit) + [1] * len(kafi_train), dtype=int)  # 0 = Sunni isotope, 1 = Imami isotope!

    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=8, max_features=25000, sublinear_tf=True)
    X_mat = vec.fit_transform(X_docs)
    clf = LogisticRegression(C=1.0, max_iter=500)
    cv_preds = cross_val_predict(clf, X_mat, y_iso, cv=5, method="predict_proba")[:, 1]
    cv_auc = roc_auc_score(y_iso, cv_preds)
    clf.fit(X_mat, y_iso)
    feat_names = np.array(vec.get_feature_names_out())
    coefs = clf.coef_[0]
    print(f"5-fold CV AUC (Sunni=0 vs Imami=1, strictly name-/honorific-/Quran-stripped): {cv_auc:.4f}")
    print(f"  Top 12 SUNNI isotopes: {', '.join(feat_names[np.argsort(coefs)[:12]])}")
    print(f"  Top 12 IMAMI isotopes: {', '.join(feat_names[np.argsort(-coefs)[:12]])}")

    # Score CROSS-WALL MATCHED reports! (Score BOTH the al-Kafi matn AND the Sunni matn!)
    kafi_hits_df = mdf_sun[(mdf_sun["ext_book"] == "kafi") & (mdf_sun["scont"] >= 0.55) & (mdf_sun["max_tract"] >= 5)].copy()
    kafi_tok_lookup = {int(r.report_idx): list(r.non_quran_tokens) for r in kafi_open.itertuples(index=False)}
    kafi_hits_df["kafi_iso"] = clf.predict_proba(vec.transform([isotope_doc(kafi_tok_lookup.get(int(i), [])) for i in kafi_hits_df["ext_idx"]]))[:, 1]
    kafi_hits_df["sunni_iso"] = clf.predict_proba(vec.transform([isotope_doc(str(s).split()) for s in kafi_hits_df["best_matn"]]))[:, 1]
    kafi_hits_df["is_bridge"] = kafi_hits_df["ext_raw"].str.contains(r"السكوني|النوفلي|غياث|القداح|الأشعري", na=False)
    kafi_hits_df["is_late_only"] = kafi_hits_df["n_early_sunni"] == 0

    print("\nIsotope scores (0.0 = pure Sunni lexical isotope, 1.0 = pure Imami lexical isotope):")
    print(f"  Baseline non-shared Sunni:       mean = {cv_preds[y_iso==0].mean():.3f}")
    print(f"  Baseline non-shared al-Kafi:     mean = {cv_preds[y_iso==1].mean():.3f}")
    for lbl, sub in [
        ("Shared al-Kafi <-> Early Sunni (Sakuni/Qaddah/Ghiyath)", kafi_hits_df[(~kafi_hits_df["is_late_only"]) & (kafi_hits_df["is_bridge"])]),
        ("Shared al-Kafi <-> Early Sunni (Core Imami chains)",     kafi_hits_df[(~kafi_hits_df["is_late_only"]) & (~kafi_hits_df["is_bridge"])]),
        ("Shared al-Kafi <-> LATE-SUNNI-ONLY (>285 AH!)",          kafi_hits_df[kafi_hits_df["is_late_only"]]),
    ]:
        if len(sub) >= 5:
            print(f"  {lbl:55s} (n={len(sub):3d}): Kafi_text={sub['kafi_iso'].mean():.3f} | Sunni_text={sub['sunni_iso'].mean():.3f}")

    # =========================================================================
    # W4: ANCIENT-DNA MOLECULAR CLOCK ACROSS ALL COMMUNITY PAIRS!
    # =========================================================================
    print("\n==========================================================================")
    print("W4: ANCIENT-DNA MOLECULAR CLOCK (EXACT TRACT LENGTH & SDICE BY COMMUNITY PAIR)")
    print("==========================================================================")
    # Calibrate empirical tract-length clock on itibar open pairs by LCA death year slice!
    # Reuse probe_a_pairs.parquet? No, compute fresh quickly on 60-90, 90-130, 130-165, 165-200, 200-250!
    ext_hits = pd.read_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet")
    ext_hits = ext_hits[(ext_hits["src_book"] != "mudawwana_ghanim_kubra") & (ext_hits["tgt_book"] != "mudawwana_ghanim_kubra")]

    def clock_row(lbl: str, df_sub: pd.DataFrame) -> None:
        if len(df_sub) == 0:
            return
        # Bootstrap over unique themes/sections
        tr = df_sub["exact_tract"].values.astype(float)
        sd = df_sub["sdice"].values.astype(float)
        sc = df_sub["scont"].values.astype(float)
        print(f"  {lbl:48s} n={len(df_sub):4d} | MedTract={np.median(tr):4.1f} MeanTract={np.mean(tr):4.1f} | Tract>=10={100*np.mean(tr>=10):4.1f}% | MedSDice={np.median(sd):.3f} | MedSCont={np.median(sc):.3f}")

    clock_row("Qum(Kafi) <-> Qayrawan(Idah) [~148 AH Kufan]", ext_hits[(ext_hits["src_book"]=="idah") & (ext_hits["tgt_book"]=="kafi")])
    clock_row("Qum(Kafi) <-> Qayrawan(Da'a'im) [Isma'ili]", ext_hits[(ext_hits["src_book"]=="dacaim") & (ext_hits["tgt_book"]=="kafi")])
    clock_row("Zaydi(Amali 247) <-> Imami(Kafi/Faqih)", ext_hits[(ext_hits["src_book"]=="amali_ahmad") & (ext_hits["tgt_book"].isin(["kafi","faqih"]))])
    clock_row("Zaydi(Amali 247) <-> Isma'ili(Da'a'im/Idah)", ext_hits[(ext_hits["src_book"]=="amali_ahmad") & (ext_hits["tgt_book"].isin(["dacaim","idah"]))])
    clock_row("Imami(Kafi) <-> Early Sunni [Sakuni/Qaddah]", kafi_hits_df[(~kafi_hits_df["is_late_only"]) & (kafi_hits_df["is_bridge"])])
    clock_row("Imami(Kafi) <-> Early Sunni [Core Imami]", kafi_hits_df[(~kafi_hits_df["is_late_only"]) & (~kafi_hits_df["is_bridge"])])
    clock_row("Imami(Kafi) <-> LATE-SUNNI-ONLY (>285 AH)", kafi_hits_df[kafi_hits_df["is_late_only"]])
    clock_row("Isma'ili(Da'a'im) <-> Sunni (ex-55/56)", mdf_sun[(mdf_sun["ext_book"]=="dacaim") & (mdf_sun["scont"]>=0.55)])
    clock_row("Zaydi(Amali 247) <-> Sunni (ex-55/56)", mdf_sun[(mdf_sun["ext_book"]=="amali_ahmad") & (mdf_sun["scont"]>=0.55)])
    clock_row("Ibadi(Abu Ghanim 200) <-> Sunni (ex-55/56)", mdf_sun[(mdf_sun["ext_book"]=="mudawwana_ghanim") & (mdf_sun["scont"]>=0.55)])

    # =========================================================================
    # W5: FORENSIC CUSTOMS WORD-SWAP DICTIONARY (SUNNI <-> IMAMI!)
    # =========================================================================
    print("\n==========================================================================")
    print("W5: FORENSIC CUSTOMS WORD-SWAP DICTIONARY (ALIGNED 1-TO-1 SUBSTITUTIONS)")
    print("==========================================================================")
    subs = Counter()
    for r in kafi_hits_df[kafi_hits_df["sdice"] >= 0.40].itertuples(index=False):
        a = kafi_tok_lookup.get(int(r.ext_idx), [])
        b = str(r.best_matn).split()
        if not a or not b:
            continue
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "replace" and (i2 - i1) == 1 and (j2 - j1) == 1:
                w_im, w_su = a[i1], b[j1]
                if w_im != w_su and len(w_im) >= 2 and len(w_su) >= 2:
                    subs[(w_im, w_su)] += 1
    print("Top asymmetric 1-to-1 substitutions (Imami al-Kafi word -> Sunni word):")
    asym = []
    seen_p = set()
    for (w1, w2), c12 in subs.items():
        if (w1, w2) in seen_p or (w2, w1) in seen_p:
            continue
        seen_p.add((w1, w2))
        c21 = subs.get((w2, w1), 0)
        if c12 + c21 >= 4 and abs(c12 - c21) >= 3:
            asym.append((abs(c12 - c21), c12, c21, w1, w2))
    asym.sort(key=lambda x: (-x[0], -(x[1] + x[2])))
    for diff, c12, c21, w1, w2 in asym[:20]:
        print(f"  Imami '{w1}' <-> Sunni '{w2}': {c12} vs {c21}")

    print(f"\nCompleted Probe 6 (W1-W5) in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
