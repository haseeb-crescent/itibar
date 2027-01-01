r"""Wave 4 — Frontier 4B: Nuclear Kill-Test of Linguistic Carbon-Dating (Zero Topic Confounding!)

Red-teams our Frontier 4 Linguistic Carbon-Dating discovery (`probe_t20`: Lone_Trusted = -0.037,
Corroborated_Trusted = -0.041 vs Lone_Accused = +0.192, AUC = 0.6064; Pure POS Syntax AUC = 0.5659)
against the toughest possible skeptical objection ("maybe it's just topic / Companion differences!"):

  1. **KILL-TEST 1 — PURE FUNCTION-WORD + POS-SYNTAX CLOCK (ZERO CONTENT NOUNS/VERBS/NAMES!):**
     Train strictly on the top 120 Arabic grammatical function words/particles (من، في، على، عن، إلى،
     أن، إن، لا، ما، إذا، فإذا، يا، كان، قال، إلخ — stripping all nouns, verbs, and proper names via
     CAMeL POS!) + CAMeL POS 1-3 grams!
  2. **KILL-TEST 2 — EXACT (BOOK × COMPANION × LENGTH BIN) FIXED EFFECTS:**
     Compare Corroborated_Trusted vs Lone_Trusted vs Lone_WeakUnk vs Lone_Accused strictly inside
     the EXACT SAME book, EXACT SAME Companion, and EXACT SAME word-length bin!
  3. **KILL-TEST 3 — WITHIN-SINGLE-MEGA-BOOK CHECKS:**
     Verify separately inside al-Tabarani's *al-Mu'jam al-Awsat* (bk=66), *al-Mu'jam al-Kabir* (bk=67),
     and al-Bayhaqi's *Shu'ab al-Iman* (bk=195)!
  4. **KILL-TEST 4 — SAME-SAYING (`group_id`) PAIRED CHECK (LITERALLY ZERO TOPIC DIFFERENCE POSSIBLE!):**
     On shared sayings (`n_books >= 5`) inside late books (`>= 300 AH`), compare an Accused narrator's
     version vs a Trusted narrator's version of the **EXACT SAME HADITH (`group_id`)**! Does even
     the accused version of the *same* saying carry a measurably later linguistic date?!

Strictly 80% open split (vault excluded). All CIs via whole-theme cluster bootstrap.
"""
from __future__ import annotations

import math
import time
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, data_path, get_con, theme_cluster_bootstrap


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    t20 = pd.read_parquet(LOCAL_DIR / "t20_carbon_dating_lone.parquet")

    morph = con.execute(
        f"SELECT cmp, pos FROM '{data_path('out/morph.parquet')}' WHERE cmp IS NOT NULL AND pos IS NOT NULL"
    ).fetchdf()
    w2pos = {}
    for r in morph.itertuples(index=False):
        c = str(r.cmp)
        if c not in w2pos:
            w2pos[c] = str(r.pos)

    # Pure grammatical / function-word POS classes (ZERO content nouns, ZERO proper names, ZERO verbs!)
    FUNC_POS = {"prep", "conj", "conj_sub", "part", "part_neg", "part_fut", "part_interrog", "part_voc", "part_verb",
                "pron", "pron_dem", "pron_rel", "pron_interrog", "pron_exclam", "adv", "adv_rel", "adv_interrog"}

    work = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["book_year"] > 0)
        & (open_df["n_words"] >= 10)
        & (open_df["n_words"] <= 180)
        & (open_df["chain_len"] >= 2)
    ].copy().reset_index(drop=True)

    g_stats = work.groupby("group_id").agg(n_books=("book_id", "nunique"), earliest_by=("book_year", "min"))
    work = work.merge(g_stats, on="group_id", how="left")
    is_acc = (work["has_liar"] == 1) | (work["has_matruk"] == 1)
    cohort = np.full(len(work), "other", dtype=object)
    cohort[(work["n_books"] >= 5) & (work["all_trusted"] == 1)] = "Corroborated_Trusted"
    cohort[(work["n_books"] >= 5) & is_acc] = "Corroborated_Accused"
    cohort[(work["n_books"] == 1) & (work["all_trusted"] == 1)] = "Lone_Trusted"
    cohort[(work["n_books"] == 1) & (work["all_trusted"] == 0) & (~is_acc)] = "Lone_WeakUnk"
    cohort[(work["n_books"] == 1) & is_acc] = "Lone_Accused"
    work["cohort"] = cohort

    # Build ZERO-TOPIC feature matrix: ONLY grammatical function words + CAMeL POS 1-3 grams!
    func_texts = []
    pos_texts = []
    for tl in work["tok_cmp"]:
        f_toks = []
        p_toks = []
        for w in tl:
            p = w2pos.get(w, "UNK")
            p_toks.append(p)
            if p in FUNC_POS:
                f_toks.append(w)
            else:
                f_toks.append("<" + p + ">")  # replace EVERY content noun/verb/name with its generic POS tag!
        func_texts.append(" ".join(f_toks))
        pos_texts.append(" ".join(p_toks))

    vec_f = TfidfVectorizer(min_df=12, max_features=12000, ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\S+")
    X_func = vec_f.fit_transform(func_texts)
    vec_p = TfidfVectorizer(min_df=12, max_features=4000, ngram_range=(1, 3), sublinear_tf=True, token_pattern=r"\S+")
    X_pos = vec_p.fit_transform(pos_texts)
    X_notopic = hstack([X_func, X_pos]).tocsr()

    # Train Clock C (ZERO-TOPIC Function-Word + POS-Skeleton Clock) strictly on multi-branch themes in late books >=300 AH!
    late = work[work["book_year"] >= 300]
    tr = late[(late["n_books"] >= 2) & ((late["earliest_by"] <= 235) | (late["earliest_by"] >= 320))].drop_duplicates(subset=["group_id"])
    tr_idx = tr.index.values
    y_tr = (tr["earliest_by"].values >= 320).astype(int)
    gkf = GroupKFold(n_splits=5)
    oof = np.zeros(len(tr))
    for ti, vi in gkf.split(tr_idx, y_tr, tr["group_id"].values):
        clf = LogisticRegression(C=0.6, max_iter=500, class_weight="balanced").fit(X_notopic[tr_idx[ti]], y_tr[ti])
        oof[vi] = clf.decision_function(X_notopic[tr_idx[vi]])
    print(f"KILL-TEST 1 — ZERO-TOPIC (Function Words + POS Skeleton ONLY!) 5-Fold Out-of-Theme AUC = {roc_auc_score(y_tr, oof):.4f}!")

    clf_full = LogisticRegression(C=0.6, max_iter=500, class_weight="balanced").fit(X_notopic[tr_idx], y_tr)
    work["lat_notopic"] = clf_full.decision_function(X_notopic)
    work.loc[tr_idx, "lat_notopic"] = oof

    # Merge t20 lex_fe for side-by-side comparison
    work = work.merge(t20[["version_id", "lateness_lex"]], on="version_id", how="left")

    ev = work[(work["book_year"] >= 300) & (work["cohort"] != "other")].copy()
    ev["len_bin"] = pd.qcut(ev["n_words"], q=6, labels=False, duplicates="drop")

    # 1. Exact (book_id × len_bin) FE on ZERO-TOPIC Clock C
    ev["nt_bklen_fe"] = ev["lat_notopic"] - ev.groupby(["book_id", "len_bin"])["lat_notopic"].transform("mean")
    c1 = ev.groupby(["book_id", "len_bin"])["lat_notopic"].transform("count")
    ev1 = ev[c1 >= 10]
    print("\n--- KILL-TEST 1: ZERO-TOPIC (FUNCTION WORDS + POS SKELETON ONLY) WITHIN (BOOK × LENGTH) ---")
    for cn in ["Corroborated_Trusted", "Corroborated_Accused", "Lone_Trusted", "Lone_WeakUnk", "Lone_Accused"]:
        s = ev1[ev1["cohort"] == cn]
        p, _, l, h, nt = theme_cluster_bootstrap(s["group_id"].values, s["nt_bklen_fe"].values)
        print(f"  {cn:22s} (n={len(s):5,d}, {nt:4,d} th): Zero-Topic FE = {p:+.3f} [{l:+.3f}, {h:+.3f}]")
    lt1, la1, ct1 = ev1[ev1["cohort"] == "Lone_Trusted"], ev1[ev1["cohort"] == "Lone_Accused"], ev1[ev1["cohort"] == "Corroborated_Trusted"]
    print(f"  ZERO-TOPIC AUC(Lone_Trusted vs Lone_Accused)         = {roc_auc_score(np.r_[np.zeros(len(lt1)), np.ones(len(la1))], np.r_[lt1['nt_bklen_fe'], la1['nt_bklen_fe']]):.4f}!")
    print(f"  ZERO-TOPIC AUC(Corroborated_Trusted vs Lone_Accused) = {roc_auc_score(np.r_[np.zeros(len(ct1)), np.ones(len(la1))], np.r_[ct1['nt_bklen_fe'], la1['nt_bklen_fe']]):.4f}!")
    print(f"  ZERO-TOPIC AUC(Corroborated_Trusted vs Lone_Trusted) = {roc_auc_score(np.r_[np.zeros(len(ct1)), np.ones(len(lt1))], np.r_[ct1['nt_bklen_fe'], lt1['nt_bklen_fe']]):.4f}!")

    # 2. EXACT (BOOK × COMPANION × LENGTH BIN) FIXED EFFECTS!
    print("\n--- KILL-TEST 2: EXACT (BOOK × COMPANION × LENGTH BIN) FIXED EFFECTS! ---")
    ev_c = ev[ev["companion_id"] > 0].copy()
    ev_c["nt_bcl_fe"] = ev_c["lat_notopic"] - ev_c.groupby(["book_id", "companion_id", "len_bin"])["lat_notopic"].transform("mean")
    ev_c["lx_bcl_fe"] = ev_c["lateness_lex"] - ev_c.groupby(["book_id", "companion_id", "len_bin"])["lateness_lex"].transform("mean")
    cc = ev_c.groupby(["book_id", "companion_id", "len_bin"])["lat_notopic"].transform("count")
    ev2 = ev_c[cc >= 6]
    for cn in ["Corroborated_Trusted", "Lone_Trusted", "Lone_WeakUnk", "Lone_Accused"]:
        s = ev2[ev2["cohort"] == cn]
        if len(s) < 25: continue
        s_lx = s[s["lx_bcl_fe"].notna()]
        p1, _, l1, h1, nt = theme_cluster_bootstrap(s_lx["group_id"].values, s_lx["lx_bcl_fe"].values)
        p2, _, l2, h2, _ = theme_cluster_bootstrap(s["group_id"].values, s["nt_bcl_fe"].values)
        print(f"  {cn:22s} (n={len(s):5,d}, {nt:4,d} th): Book×Comp×Len Lex={p1:+.3f} [{l1:+.3f},{h1:+.3f}] | Zero-Topic={p2:+.3f} [{l2:+.3f},{h2:+.3f}]")

    # 3. SINGLE MEGA-BOOK CHECKS (al-Tabarani Awsat [66], Kabir [67], Bayhaqi Shu'ab [195])!
    print("\n--- KILL-TEST 3: STRICTLY INSIDE INDIVIDUAL MEGA-BOOKS (ZERO COMPILER VARIANCE!) ---")
    for bk_id, b_lbl in [(66, "al-Mu'jam al-Awsat (al-Tabarani, d.360)"), (67, "al-Mu'jam al-Kabir (al-Tabarani, d.360)"), (195, "Shu'ab al-Iman (al-Bayhaqi, d.458)")]:
        sb = ev1[ev1["book_id"] == bk_id]
        ct_b = sb[sb["cohort"] == "Corroborated_Trusted"]
        lt_b = sb[sb["cohort"] == "Lone_Trusted"]
        la_b = sb[sb["cohort"] == "Lone_Accused"]
        if len(la_b) < 20 or len(ct_b) < 50: continue
        print(f"  {b_lbl}:")
        print(f"    Corroborated_Trusted (n={len(ct_b):4d}): ZeroTopic={ct_b['nt_bklen_fe'].mean():+.3f} | Lex={ct_b['lateness_lex'].mean():+.3f}")
        if len(lt_b) >= 10:
            print(f"    Lone_Trusted         (n={len(lt_b):4d}): ZeroTopic={lt_b['nt_bklen_fe'].mean():+.3f} | Lex={lt_b['lateness_lex'].mean():+.3f}")
        print(f"    Lone_Accused         (n={len(la_b):4d}): ZeroTopic={la_b['nt_bklen_fe'].mean():+.3f} | Lex={la_b['lateness_lex'].mean():+.3f}")

    # 4. KILL-TEST 4: STRICTLY WITHIN THE EXACT SAME SAYING (`group_id`) — ZERO TOPIC DIFFERENCE POSSIBLE!!
    print("\n--- KILL-TEST 4: WITHIN-EXACT-SAME-SAYING (`group_id`) PAIRED CHECK (Corroborated_Accused vs Corroborated_Trusted!) ---")
    same_g = ev1[ev1["cohort"].isin(["Corroborated_Trusted", "Corroborated_Accused"])].copy()
    agg_g = same_g.groupby(["group_id", "cohort"]).agg(nt=("nt_bklen_fe", "mean"), lx=("lateness_lex", "mean")).unstack()
    both_g = agg_g.dropna()
    if len(both_g) >= 50:
        d_nt = (both_g[("nt", "Corroborated_Accused")] - both_g[("nt", "Corroborated_Trusted")]).values
        d_lx = (both_g[("lx", "Corroborated_Accused")] - both_g[("lx", "Corroborated_Trusted")]).values
        gids_b = both_g.index.values
        p_nt, _, l_nt, h_nt, _ = theme_cluster_bootstrap(gids_b, d_nt)
        p_lx, _, l_lx, h_lx, _ = theme_cluster_bootstrap(gids_b, d_lx)
        pw_nt, _, lw_nt, hw_nt, _ = theme_cluster_bootstrap(gids_b, (d_nt > 0).astype(float))
        print(f"  Same-Saying Paired (n={len(both_g):,} shared themes inside >=300 AH books):")
        print(f"    Accused − Trusted (Zero-Topic Clock) = {p_nt:+.4f} [{l_nt:+.4f}, {h_nt:+.4f}] | Accused later = {pw_nt*100:.2f}% [{lw_nt*100:.2f}–{hw_nt*100:.2f}%]")
        print(f"    Accused − Trusted (Lexical Clock)    = {p_lx:+.4f} [{l_lx:+.4f}, {h_lx:+.4f}]")

    print(f"\nTotal Frontier 4B runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
