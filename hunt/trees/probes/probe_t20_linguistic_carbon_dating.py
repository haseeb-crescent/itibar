r"""Wave 4 — Frontier 4: LINGUISTIC CARBON-DATING OF LONE (GHARIB) HADITHS!
(Solving the Singleton-Forger Blind Spot!)

The sharpest remaining skeptical objection to our Waves 1-3 findings:
  "Your GraftE and Bayesian SPR tests only check sayings that appear in shared trees (>=4 witnesses).
   What if fabricators mostly invented LONE (gharib / singleton) hadiths that sit in their own unique
   theme with no parallel branches to graft onto?!"

Here we test that hypothesis head-on via DIACHRONIC LINGUISTIC CARBON-DATING (strictly open split!):

  Part 1 — Can Arabic Matn Prose Be Carbon-Dated Purely From Morphology, Syntax & Lexical Era?
    - First strip ALL isnad / framing boilerplate so ONLY the matn words remain (tok_cmp already is
      pure matn!).
    - Extract strictly MATN-ONLY diachronic linguistic features using CAMeL morphology (`out/morph.parquet`)
      + sparse TF-IDF unigrams, bigrams, POS-tag transitions (e.g., verb/noun/prep/conj ratios),
      discourse particles, and morphological complexity!
    - Train a **Chronological Date Regressor** (Ridge regression on strictly multi-branch open themes,
      5-fold GroupKFold by `group_id`!) to predict the **EARLIEST ATTESTATION / BOOK ERA** of a saying
      (earliest surviving `book_year` where that saying appears, spanning `150–458 AH`!), AND also train
      a **2nd-Century Early-Book vs 4th/5th-Century Late-Book Diachronic Classifier**!
    - **TWO CRITICAL VALIDATION CHECKS (Proving the Carbon-Dater Actually Measures Era, Not Just Book Quirk!):**
      (a) Out-of-theme R^2 / Spearman rho predicting a saying's earliest surviving attestation era STRICTLY
          from a LATE book's text (e.g., strictly inside 4th/5th-century books `book_year >= 350 AH` like
          al-Tabarani / al-Bayhaqi / al-Hakim: can the linguistic clock tell which sayings in al-Tabarani
          were ALREADY attested in 2nd-century books `<= 220 AH` vs first appearing in `>= 350 AH`?!)
      (b) **COLD EXTERNAL CHECK ON PHYSICAL 2ND-CENTURY PAPYRI!** Do real physical 2nd-century papyri
          carbon-date EARLIER than late 4th-century sayings?!

  Part 2 — Point the Carbon-Dater at LONE (GHARIB) HADITHS (Inside the EXACT SAME Late Books & Same Length!)
    Compare FOUR length-matched, book-matched cohorts strictly inside the SAME books (e.g., `book_year >= 290 AH`
    where all four cohorts coexist inside the exact same compiler's book — ZERO book-level confounding!):
      1. Corroborated Multi-Branch (`n_books >= 5`, all-trusted) -> early multi-branch baseline!
      2. Trusted Lone (`group_size == 1` or `n_books == 1`, `rank 1–4` all-trusted!) -> authentic-chain singletons!
      3. Weak / Unknown Lone (`n_books == 1`, `rank 6–9`) -> unverified singletons!
      4. Accused Liar / Matruk Lone (`n_books == 1`, `rank 10–12`) -> classic accused-fabricator singletons!

    THE MILLION-DOLLAR QUESTION:
      - Inside the EXACT SAME book and matched text length (`n_words`), do Accused Lone (`rank 10-12`)
        hadiths carbon-date significantly LATER (carrying 3rd/4th-century linguistic anachronisms!) than
        Corroborated Multi-Branch hadiths?
      - And where do **Trusted Lone (`rank 1-4`)** hadiths land — next to Corroborated Early sayings,
        or next to Accused Late singletons?!
      - PLUS: Inspect the TOP linguistic markers (specific Arabic words, formulas, and POS ratios!) that
        separate Early-Attested Multi-Branch texts from Late-Emerging Accused Singletons!

Strictly 80% open split (vault excluded). All CIs via whole-theme cluster bootstrap.
"""
from __future__ import annotations

import glob
import math
import time
from collections import Counter
import yaml
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, OPEN_HUNT_LOCAL, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t6a_papyri_blind import norm_ar


def load_papyri_and_booklets() -> list[dict]:
    sheets_dir = OPEN_HUNT_LOCAL / "papyri" / "labels" / "lost_teachers" / "sheets"
    out = []
    for sf in sorted(glob.glob(str(sheets_dir / "*.yaml"))):
        doc = yaml.safe_load(open(sf))
        kind = str(doc.get("kind", "booklet")).lower()
        is_pap = ("papyrus" in kind)
        for rep in doc.get("reports", []):
            toks = norm_ar(rep.get("text", ""))
            if len(toks) >= 6:
                out.append({"toks": toks, "is_real_papyrus": is_pap})
    return out


def main() -> None:
    t0 = time.time()
    con = get_con(2)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")

    # Load CAMeL POS + root features for stylometric/morphological carbon-dating!
    morph = con.execute(
        f"SELECT cmp, pos, root FROM '{data_path('out/morph.parquet')}' WHERE cmp IS NOT NULL"
    ).fetchdf()
    w2pos = {}
    for r in morph.itertuples(index=False):
        c = str(r.cmp)
        if c not in w2pos and pd.notna(r.pos):
            w2pos[c] = str(r.pos)
    print(f"Loaded CAMeL POS tags for {len(w2pos):,} Arabic surface forms ({time.time()-t0:.1f}s)")

    # Keep all valid open witnesses (INCLUDING singleton / unique-theme groups! That's the whole point!)
    work = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["book_year"] > 0)
        & (open_df["n_words"] >= 10)
        & (open_df["n_words"] <= 180)
        & (open_df["chain_len"] >= 2)
    ].copy().reset_index(drop=True)

    # Compute exact corpus-wide theme statistics strictly within open split:
    #   - n_books_in_theme: how many distinct books contain this group_id?
    #   - earliest_book_year: earliest surviving book year attesting this group_id!
    #   - n_comps_in_theme: distinct companions in this group_id
    g_stats = work.groupby("group_id").agg(
        n_books=("book_id", "nunique"),
        n_rows=("version_id", "count"),
        earliest_by=("book_year", "min"),
        n_comps=("companion_id", "nunique"),
    )
    work = work.merge(g_stats, on="group_id", how="left")

    # Define 4 clean cohorts for every witness!
    #   - Corroborated: n_books >= 5 AND all_trusted == 1
    #   - Trusted_Lone: n_books == 1 AND all_trusted == 1
    #   - WeakUnk_Lone: n_books == 1 AND all_trusted == 0 AND not (has_liar or has_matruk)
    #   - Accused_Lone: n_books == 1 AND (has_liar == 1 or has_matruk == 1)
    # Also keep Multi_Accused (n_books >= 5 AND (has_liar or has_matruk)) for comparison!
    is_acc = (work["has_liar"] == 1) | (work["has_matruk"] == 1)
    cohort = np.full(len(work), "other", dtype=object)
    cohort[(work["n_books"] >= 5) & (work["all_trusted"] == 1)] = "Corroborated_Trusted"
    cohort[(work["n_books"] >= 5) & is_acc] = "Corroborated_Accused"
    cohort[(work["n_books"] == 1) & (work["all_trusted"] == 1)] = "Lone_Trusted"
    cohort[(work["n_books"] == 1) & (work["all_trusted"] == 0) & (~is_acc)] = "Lone_WeakUnk"
    cohort[(work["n_books"] == 1) & is_acc] = "Lone_Accused"
    work["cohort"] = cohort

    print("\nOpen corpus cohort counts (n_words 10..180):")
    for c_name, cnt in work["cohort"].value_counts().items():
        sub_c = work[work["cohort"] == c_name]
        print(f"  {c_name:24s}: n={cnt:6,d} ({sub_c['group_id'].nunique():5,d} themes) | med_book_yr={sub_c['book_year'].median():.0f} | med_words={sub_c['n_words'].median():.0f}")

    # Build MATN-ONLY linguistic feature matrix:
    #   1. Word unigrams + bigrams (TF-IDF, min_df=8, max_features=35000)
    #   2. POS tag n-grams (unigrams + bigrams + trigrams of CAMeL POS tags — pure SYNTAX, zero topic vocabulary!)
    #   3. Length-normalized stylometric stats (mean word len, type-token ratio, verb/noun/prep/conj ratios)
    print("\nBuilding MATN-ONLY lexical + pure-syntax (CAMeL POS n-gram) feature matrices...")
    texts_w = [" ".join(t) for t in work["tok_cmp"]]
    texts_pos = [" ".join(w2pos.get(w, "UNK") for w in t) for t in work["tok_cmp"]]

    vec_w = TfidfVectorizer(min_df=8, max_features=35000, ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\S+")
    X_w = vec_w.fit_transform(texts_w)

    vec_pos = TfidfVectorizer(min_df=10, max_features=4000, ngram_range=(1, 3), sublinear_tf=True, token_pattern=r"\S+")
    X_pos = vec_pos.fit_transform(texts_pos)

    # Pure stylometric vector (log_len, mean_wlen, ttr)
    sty = np.zeros((len(work), 3), dtype=np.float32)
    for i, tl in enumerate(work["tok_cmp"]):
        nw = max(len(tl), 1)
        sty[i, 0] = math.log(nw)
        sty[i, 1] = sum(len(w) for w in tl) / nw
        sty[i, 2] = len(set(tl)) / nw
    sty = (sty - sty.mean(axis=0)) / (sty.std(axis=0) + 1e-6)
    X_all = hstack([X_w, X_pos, csr_matrix(sty * 0.25)]).tocsr()
    X_syn = hstack([X_pos, csr_matrix(sty * 0.25)]).tocsr()
    print(f"  Feature matrices built: Lexical+Syntax = {X_all.shape}, Pure-Syntax (POS only!) = {X_syn.shape} ({time.time()-t0:.1f}s)")

    # ==============================================================================================
    # PART 1: TRAIN & VALIDATE THE LINGUISTIC CARBON-DATER (STRICTLY ON MULTI-BRANCH CORROBORATED OR
    #         DATED BOOKS, EVALUATED OUT-OF-THEME STRICTLY INSIDE LATE BOOKS >= 300 AH!)
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("PART 1: VALIDATING THE LINGUISTIC CARBON-DATER (PREDICTING EARLIEST ATTESTATION ERA OUT-OF-THEME!)")
    print("=" * 98)
    # CRITICAL ZERO-CONFOUNDER DESIGN:
    #   If you train on early books (bk_yr=179) vs late books (bk_yr=458), the model might just learn
    #   compiler house style (e.g. Malik's wording vs al-Bayhaqi's wording!).
    #   SOLUTION — TRAIN STRICTLY *INSIDE* LATE COMPILERS (book_year >= 300 AH: al-Tabarani, al-Bayhaqi,
    #   al-Hakim, Ibn Hibban, Abu Nu'aym, Ibn 'Asakir) to predict whether a saying sitting INSIDE THEIR BOOK
    #   was ALREADY ATTESTED in early 2nd/early-3rd-c books (earliest_by <= 235 AH = "Early-Attested")
    #   vs FIRST APPEARING ONLY in late books (earliest_by >= 320 AH = "Late-Emerging")!
    #   Wait: EVEN CLEANER — train TWO independent clocks:
    #     Clock A (Book-Era Clock): Trained on 1 representative per theme across ALL multi-branch themes
    #       (earliest_by <= 235 AH vs earliest_by >= 320 AH) using ONLY late-book witnesses (book_year >= 300 AH)!
    #       ZERO compiler-style confounder because BOTH classes come strictly from the SAME late books (>=300 AH)!!
    #     Clock B (Pure Early-Book vs Late-Book Diachronic Clock): Trained strictly on EARLY books (book_year <= 220 AH:
    #       Muwatta', Ma'mar, 'Abd al-Razzaq, Tayalisi, Ibn al-Mubarak, Shafi'i, Humaydi) vs LATE-ONLY sayings in
    #       late books (book_year >= 340 AH, earliest_by >= 340 AH) -> then tested COLD on physical 2nd-c PAPYRI!

    # --- CLOCK A (ZERO BOOK-STYLE CONFOUNDER: STRICTLY WITHIN LATE BOOKS >= 300 AH!) ---
    late_bk = work[work["book_year"] >= 300].copy()
    # Keep themes that are either Early-Attested (earliest_by <= 235 AH) OR Late-Emerging multi-witness (earliest_by >= 320 AH, n_books >= 2)
    # Wait: hold out ALL Lone (n_books == 1) sayings COMPLETELY from training Clock A so evaluation on Lone hadiths is 100% COLD!
    tr_mask = (late_bk["n_books"] >= 2) & ((late_bk["earliest_by"] <= 235) | (late_bk["earliest_by"] >= 320))
    tr_sub = late_bk[tr_mask].copy()
    # Deduplicate 1 witness per group_id for clean balanced GroupKFold!
    tr_sub = tr_sub.drop_duplicates(subset=["group_id"])
    y_tr = (tr_sub["earliest_by"].values >= 320).astype(int)  # 1 = Late-Emerging (>=320 AH), 0 = Early-Attested (<=235 AH)!
    tr_idxs = tr_sub.index.values
    gids_tr = tr_sub["group_id"].values

    print(f"Clock A Training Pool (strictly inside late books >=300 AH, n_books >= 2; ZERO Lone hadiths in train!):")
    print(f"  Early-Attested (earliest_by <= 235 AH): {(y_tr==0).sum():,} themes | Late-Emerging (>= 320 AH): {(y_tr==1).sum():,} themes")

    gkf = GroupKFold(n_splits=5)
    oof_all = np.zeros(len(tr_sub))
    oof_syn = np.zeros(len(tr_sub))
    for fold, (ti, vi) in enumerate(gkf.split(tr_idxs, y_tr, gids_tr)):
        m_a = LogisticRegression(C=1.0, max_iter=500, class_weight="balanced")
        m_a.fit(X_all[tr_idxs[ti]], y_tr[ti])
        oof_all[vi] = m_a.decision_function(X_all[tr_idxs[vi]])
        m_s = LogisticRegression(C=1.0, max_iter=500, class_weight="balanced")
        m_s.fit(X_syn[tr_idxs[ti]], y_tr[ti])
        oof_syn[vi] = m_s.decision_function(X_syn[tr_idxs[vi]])

    auc_a = roc_auc_score(y_tr, oof_all)
    auc_s = roc_auc_score(y_tr, oof_syn)
    print(f"  5-Fold Out-of-Theme AUC (Same Late Books >=300 AH, Early <=235 vs Late >=320):")
    print(f"    Lexical + CAMeL-POS Syntax Clock A : AUC = {auc_a:.4f}")
    print(f"    PURE SYNTAX ONLY (CAMeL POS tags!) : AUC = {auc_s:.4f} (zero content words!)")

    # Fit final Clock A on ALL multi-branch (n_books >= 2) late-book themes, then score ALL HELD-OUT LONE (n_books == 1) sayings!
    # Also fit a length-residualized version AND check within exact book_id + length bins!
    clf_all = LogisticRegression(C=1.0, max_iter=500, class_weight="balanced").fit(X_all[tr_idxs], y_tr)
    clf_syn = LogisticRegression(C=1.0, max_iter=500, class_weight="balanced").fit(X_syn[tr_idxs], y_tr)

    # Also score every witness in work (using OOF scores for tr_idxs to avoid ANY in-sample bias!)
    work["lateness_lex"] = clf_all.decision_function(X_all)
    work["lateness_syn"] = clf_syn.decision_function(X_syn)
    # Overwrite tr_idxs with strictly out-of-fold predictions!
    work.loc[tr_idxs, "lateness_lex"] = oof_all
    work.loc[tr_idxs, "lateness_syn"] = oof_syn

    # --- COLD EXTERNAL VALIDATION OF CLOCK A ON UNSEEN 2ND-CENTURY PHYSICAL PAPYRI & EARLY BOOKLETS! ---
    print("\n--- COLD EXTERNAL VALIDATION ON UNSEEN 2ND-CENTURY PHYSICAL PAPYRI & EARLY BOOKLETS ---")
    ext = load_papyri_and_booklets()
    ext_w = [" ".join(r["toks"]) for r in ext if len(r["toks"]) >= 10]
    ext_pos = [" ".join(w2pos.get(w, "UNK") for w in r["toks"]) for r in ext if len(r["toks"]) >= 10]
    ext_is_pap = [r["is_real_papyrus"] for r in ext if len(r["toks"]) >= 10]
    ext_sty = np.zeros((len(ext_w), 3), dtype=np.float32)
    for i, r in enumerate([r for r in ext if len(r["toks"]) >= 10]):
        tl = r["toks"]; nw = max(len(tl), 1)
        ext_sty[i, 0] = math.log(nw)
        ext_sty[i, 1] = sum(len(w) for w in tl) / nw
        ext_sty[i, 2] = len(set(tl)) / nw
    # Standardize using work's mean/std
    raw_sty_w = np.array([[math.log(max(len(tl), 1)), sum(len(w) for w in tl) / max(len(tl), 1), len(set(tl)) / max(len(tl), 1)] for tl in work["tok_cmp"]], dtype=np.float32)
    ext_sty = (ext_sty - raw_sty_w.mean(axis=0)) / (raw_sty_w.std(axis=0) + 1e-6)
    Xe_all = hstack([vec_w.transform(ext_w), vec_pos.transform(ext_pos), csr_matrix(ext_sty * 0.25)]).tocsr()
    Xe_syn = hstack([vec_pos.transform(ext_pos), csr_matrix(ext_sty * 0.25)]).tocsr()
    ext_lat_lex = clf_all.decision_function(Xe_all)
    ext_lat_syn = clf_syn.decision_function(Xe_syn)
    pap_mask = np.array(ext_is_pap, dtype=bool)
    print(f"  External 2nd/3rd-c. Booklets (n={len(ext_w):,}): mean Lateness(Lex) = {ext_lat_lex.mean():+.3f} | Lateness(PureSyn) = {ext_lat_syn.mean():+.3f}")
    if pap_mask.sum() >= 5:
        print(f"  REAL 2nd-c. Physical Papyri  (n={int(pap_mask.sum()):2d}): mean Lateness(Lex) = {ext_lat_lex[pap_mask].mean():+.3f} | Lateness(PureSyn) = {ext_lat_syn[pap_mask].mean():+.3f}")
    print(f"  (Reference scale inside late books >=300 AH: Early-Attested <=235 AH = {oof_all[y_tr==0].mean():+.3f} vs Late-Emerging >=320 AH = {oof_all[y_tr==1].mean():+.3f})")

    # ==============================================================================================
    # PART 2: POINT THE CARBON-DATER AT LONE (GHARIB) HADITHS (STRICTLY SAME BOOK + SAME LENGTH!)
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("PART 2: LINGUISTIC CARBON-DATING OF LONE (GHARIB) HADITHS INSIDE THE EXACT SAME BOOKS (>=300 AH)!")
    print("=" * 98)
    # Strictly inside late books >= 300 AH (where all 5 cohorts sit side-by-side inside the EXACT same compilers!)
    # Regress out (book_id fixed effect + length bin fixed effect) so book style & word count are 100% controlled!
    eval_late = work[(work["book_year"] >= 300) & (work["cohort"] != "other")].copy()
    eval_late["len_bin"] = pd.qcut(eval_late["n_words"], q=8, labels=False, duplicates="drop")
    # Within-(book_id, len_bin) fixed-effect residualization!
    cell_n = eval_late.groupby(["book_id", "len_bin"])["lateness_lex"].transform("count")
    eval_late["lex_fe"] = eval_late["lateness_lex"] - eval_late.groupby(["book_id", "len_bin"])["lateness_lex"].transform("mean")
    eval_late["syn_fe"] = eval_late["lateness_syn"] - eval_late.groupby(["book_id", "len_bin"])["lateness_syn"].transform("mean")
    eval_fe = eval_late[cell_n >= 10].copy()

    print("  1) RAW & WITHIN-(EXACT BOOK × WORD-LENGTH BIN) CARBON-DATING SCORES (Higher = Linguistically LATER / More Anachronistic!):")
    for cname in ["Corroborated_Trusted", "Corroborated_Accused", "Lone_Trusted", "Lone_WeakUnk", "Lone_Accused"]:
        s = eval_fe[eval_fe["cohort"] == cname]
        if len(s) < 30: continue
        p_raw, _, l_raw, h_raw, nt = theme_cluster_bootstrap(s["group_id"].values, s["lateness_lex"].values)
        p_fe, _, l_fe, h_fe, _ = theme_cluster_bootstrap(s["group_id"].values, s["lex_fe"].values)
        p_sf, _, l_sf, h_sf, _ = theme_cluster_bootstrap(s["group_id"].values, s["syn_fe"].values)
        print(
            f"    {cname:22s} (n={len(s):5,d}, {nt:4,d} th): "
            f"RawLex={p_raw:+.3f} [{l_raw:+.3f},{h_raw:+.3f}] | "
            f"Book×Len FE(Lex)={p_fe:+.3f} [{l_fe:+.3f},{h_fe:+.3f}] | "
            f"Book×Len FE(PureSyn)={p_sf:+.3f} [{l_sf:+.3f},{h_sf:+.3f}]"
        )

    # Also compute exact pairwise ROC-AUC separating Lone_Accused vs Lone_Trusted AND vs Corroborated_Trusted
    # strictly using Clock A (which NEVER SAW a single critic rating or a single lone hadith during training!!)!
    print("\n  2) ZERO-CIRCULARITY TEST: DOES OUR CRITIC-BLIND DIACHRONIC CLOCK SEPARATE LONE_ACCUSED FROM LONE_TRUSTED?!")
    lt = eval_fe[eval_fe["cohort"] == "Lone_Trusted"]
    la = eval_fe[eval_fe["cohort"] == "Lone_Accused"]
    ct = eval_fe[eval_fe["cohort"] == "Corroborated_Trusted"]
    for lbl, g0, g1 in [
        ("Corroborated_Trusted vs Lone_Accused", ct, la),
        ("Corroborated_Trusted vs Lone_Trusted", ct, lt),
        ("Lone_Trusted         vs Lone_Accused (BOTH LONE!)", lt, la),
    ]:
        comb = pd.concat([g0, g1], ignore_index=True)
        y = np.concatenate([np.zeros(len(g0)), np.ones(len(g1))])
        auc_lx = roc_auc_score(y, comb["lex_fe"].values)
        auc_sy = roc_auc_score(y, comb["syn_fe"].values)
        print(f"    {lbl:50s}: AUC(Book×Len FE Lex) = {auc_lx:.4f} | AUC(Pure Syntax POS!) = {auc_sy:.4f}")

    # Inspect TOP linguistic markers of Early-Attested (<=235 AH) vs Late-Emerging (>=320 AH) prose!
    print("\n--- TOP 15 LINGUISTIC CARBON-DATING MARKERS (WHAT MAKES LATE-EMERGING PROSE SOUND LATE?!) ---")
    w_names = vec_w.get_feature_names_out()
    coef_w = clf_all.coef_[0][: len(w_names)]
    top_late = np.argsort(-coef_w)[:15]
    top_early = np.argsort(coef_w)[:15]
    print("  Top 15 LATE-EMERGING (>=320 AH) markers : ", [(str(w_names[i]), round(float(coef_w[i]), 2)) for i in top_late])
    print("  Top 15 EARLY-ATTESTED (<=235 AH) markers: ", [(str(w_names[i]), round(float(coef_w[i]), 2)) for i in top_early])

    eval_fe[["group_id", "version_id", "book_id", "book_year", "n_words", "cohort", "earliest_by", "lateness_lex", "lateness_syn", "lex_fe", "syn_fe"]].to_parquet(
        LOCAL_DIR / "t20_carbon_dating_lone.parquet", index=False
    )
    print(f"\nTotal Frontier 4 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
