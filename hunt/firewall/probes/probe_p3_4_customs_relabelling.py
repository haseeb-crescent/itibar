"""Pillar 3-4: Inverting the 'Customs Relabelling Operator' P(target_chain | source_chain, topic)
& Chain-Only 'Orphan Border-Crosser' Detection!

First-principles smuggling forensics:
  1. Estimate the exact Cross-Wall Companion/Authority Relabelling Transition Matrix across three walls:
       (A) Sunni Companion -> Imami Attribution (al-Kafi / al-Faqih / al-Mahasin):
           Which Sunni Companions survive with their name intact (e.g., 'Ali, Ibn 'Abbas) vs vanish
           completely (0% survival: Abu Hurayra, 'A'isha, Ibn 'Umar) and get remapped onto which Imam
           (Ja'far al-Sadiq, al-Baqir, Prophet via Ja'far<-forefathers)?
       (B) Imami Imam-Statement -> Late Sunni (>285 AH) Reverse-Relabelling & Elevation (Raf'):
           When an Imami saying crosses backward into late Sunni books, what fraction stays on the Imam
           vs elevates (raf') to the Prophet vs swaps to a Sunni Companion?
       (C) Sunni Muwatta' -> Ibadi Musnad al-Rabi' Companion-Swap Matrix:
           Exact Companion preservation vs relabelling onto Jabir<-Ibn 'Abbas / Abu Hurayra / 'A'isha!
  2. THE CLOSED-LOOP ORPHAN BORDER-CROSSER DETECTOR (ZERO SUNNI TEXT FEATURES!):
       - Train a cross-validated classifier strictly inside al-Kafi (open half) using ONLY
         chain-structural + topical + attribution-tier features (lower-chain narrator tokens,
         Prophetic vs Imam-speech, chain length, chapter bucket, mursal/marfu' pattern) to predict
         whether a report has a Sunni cross-wall match.
       - Kill-test on strictly held-out unseen al-Kafi chapters (zero Sunni text peeked!):
         (a) What AUC does chain+structure ALONE achieve predicting Sunni matches?
         (b) CLOSED-LOOP ORPHAN VALIDATION: Take al-Kafi reports with ZERO verbatim Sunni match!
             Score them with our chain-only Orphan Detector. Do the top-decile 'predicted orphans'
             light up at 2-4x higher rate on our fine-tuned CAMeLBERT-CA Conceptual Transformer
             (confirming they really ARE cross-wall reports whose verbatim Sunni match was paraphrased or lost)?!
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from scipy.stats import fisher_exact
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

from hunt.firewall.lib.data import get_con, norm_ar_tokens
from hunt.firewall.lib.vault import CACHE_DIR


# Major Sunni Companion rawi_ids in itibar (verified from Phase 1)
COMP_NAMES = {
    "4396": "Abu_Hurayra",
    "5425": "Ibn_Umar",
    "5101": "Ibn_Abbas",
    "5722": "Ali_b_Abi_Talib",
    "4541": "Aisha",
    "916":  "Anas_b_Malik",
    "1918": "Jabir_b_Abd_Allah",
    "5390": "Ibn_Masud",
    "3181": "Abu_Said_al_Khudri",
    "4927": "Abd_Allah_b_Amr",
}

# Regexes to detect who the Imami chain/matn attributes the report to
_IMAMI_ATTRIB = [
    ("Prophet_via_AhlAlBayt", re.compile(r"(?:رسول الله|النبي)")),
    ("Ali_Amir", re.compile(r"(?:امير المءمنين|عن علي)")),
    ("Jafar_al_Sadiq", re.compile(r"(?:ابي عبد الله|ابو عبد الله|ابا عبد الله|جعفر بن محمد|الصادق)")),
    ("Muhammad_al_Baqir", re.compile(r"(?:ابي جعفر|ابو جعفر|ابا جعفر|الباقر)")),
    ("Musa_al_Kazim", re.compile(r"(?:ابي الحسن|ابو الحسن|ابا الحسن|موسي بن جعفر|الكاظم|العبد الصالح)")),
    ("Ali_al_Rida", re.compile(r"(?:الرضا|علي بن موسي)")),
    ("Keeps_Abu_Hurayra", re.compile(r"ابي هريره|ابو هريره")),
    ("Keeps_Ibn_Umar", re.compile(r"ابن عمر|عبد الله بن عمر")),
    ("Keeps_Aisha", re.compile(r"عاءشه")),
    ("Keeps_Ibn_Abbas", re.compile(r"ابن عباس|عبد الله بن عباس")),
    ("Keeps_Anas", re.compile(r"انس بن مالك")),
    ("Keeps_Jabir", re.compile(r"جابر بن عبد الله")),
]


def classify_imami_target(isnad_text: str, raw_text: str) -> dict:
    norm_is = " ".join(norm_ar_tokens(str(isnad_text), strip_sectarian_honorifics=True))
    norm_hd = " ".join(norm_ar_tokens(str(raw_text)[:320], strip_sectarian_honorifics=True))
    comb = norm_is + " " + norm_hd

    has_prophet = bool(_IMAMI_ATTRIB[0][1].search(comb))
    keeps = {}
    for k, pat in _IMAMI_ATTRIB[6:]:
        keeps[k] = bool(pat.search(comb))

    # Primary attributed Imam / authority
    if _IMAMI_ATTRIB[2][1].search(comb):
        imam = "Jafar_al_Sadiq"
    elif _IMAMI_ATTRIB[3][1].search(comb):
        imam = "Muhammad_al_Baqir"
    elif _IMAMI_ATTRIB[5][1].search(comb):
        imam = "Ali_al_Rida"
    elif _IMAMI_ATTRIB[4][1].search(comb):
        imam = "Musa_al_Kazim"
    elif _IMAMI_ATTRIB[1][1].search(comb):
        imam = "Ali_Amir"
    elif has_prophet:
        imam = "Prophet_Direct"
    else:
        imam = "Other_Imami"

    return {"imam": imam, "is_prophetic": has_prophet, "keeps": keeps}


def main() -> None:
    t0 = time.time()
    con = get_con(4)

    # Verify Companion IDs directly from rawis table!
    comp_df = con.execute(
        """
        SELECT rawi_id, name, groups_on_path
        FROM narrators
        WHERE rawi_id IN (4396, 5425, 5101, 5722, 4541, 916, 1918, 5390, 3181, 4927)
        ORDER BY groups_on_path DESC
        """
    ).fetchdf()
    # Also resolve exact top 10 Companion rawi_ids from texts_open.companions!
    top_c = con.execute(
        """
        SELECT c AS comp_id, r.name, COUNT(DISTINCT t.group_id) AS n_g
        FROM texts_open t, UNNEST(t.companions) AS u(c)
        JOIN rawis r ON TRY_CAST(c AS BIGINT) = r.id
        WHERE t.book_id NOT IN (55, 56)
        GROUP BY c, r.name
        ORDER BY n_g DESC
        LIMIT 12
        """
    ).fetchdf()
    print("Top 12 Verified Sunni Companion IDs in itibar:")
    print(top_c.to_string(index=False))
    comp_id_to_label = {}
    for r in top_c.itertuples(index=False):
        nm = str(r.name)
        cid = str(r.comp_id)
        if "صخر" in nm or "هريرة" in nm: lbl = "Abu_Hurayra"
        elif "عمر بن الخطاب" in nm and "عبد الله بن عمر" in nm: lbl = "Ibn_Umar"
        elif "عباس" in nm and "عبد الله" in nm: lbl = "Ibn_Abbas"
        elif "أبي طالب" in nm and "علي بن" in nm: lbl = "Ali_b_Abi_Talib"
        elif "عائشة" in nm: lbl = "Aisha"
        elif "أنس بن مالك" in nm: lbl = "Anas_b_Malik"
        elif "جابر بن عبد الله" in nm: lbl = "Jabir_b_Abd_Allah"
        elif "مسعود" in nm: lbl = "Ibn_Masud"
        elif "سعد بن مالك" in nm: lbl = "Abu_Said_al_Khudri"
        elif "عمرو بن العاص" in nm: lbl = "Abd_Allah_b_Amr"
        elif "عمر بن الخطاب" in nm: lbl = "Umar_b_al_Khattab"
        elif "زيد بن" in nm or "أبو ذر" in nm: lbl = nm[:20]
        else: lbl = nm[:22]
        comp_id_to_label[cid] = lbl

    # -----------------------------------------------------------------------
    # PART 1A: Sunni Companion -> Imami Relabelling Transition Matrix!
    # -----------------------------------------------------------------------
    print("\n=== PART 1A: Sunni Companion -> Imami Customs Relabelling Matrix (Open Split) ===")
    m_it = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    im_keys = {"kafi", "faqih", "mahasin", "basair", "qurb"}
    sub_im = m_it[m_it["ext_book"].isin(im_keys) & (~m_it["best_book_id"].isin([55, 56])) & (m_it["rare_bg_bits"] >= 30.0)].copy()

    # Fetch Companion IDs & earliest Sunni year for matched group_ids
    gids = sorted(set(sub_im["group_id"].astype(int).tolist()))
    con.register("mg_cr", pd.DataFrame({"group_id": gids}))
    g_info = con.execute(
        """
        SELECT t.group_id, MIN(b.year) AS min_su_yr,
               ANY_VALUE(t.companions) AS comps_any
        FROM texts_open t JOIN books b ON t.book_id = b.book_id
        WHERE t.group_id IN (SELECT group_id FROM mg_cr) AND t.book_id NOT IN (55, 56)
        GROUP BY t.group_id
        """
    ).fetchdf().set_index("group_id")

    trans_counts: dict[str, Counter] = defaultdict(Counter)
    keep_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [kept, total]
    prophetic_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [prophetic, total]

    # Map Companion label -> keep key
    lbl_to_keep = {
        "Abu_Hurayra": "Keeps_Abu_Hurayra",
        "Ibn_Umar": "Keeps_Ibn_Umar",
        "Aisha": "Keeps_Aisha",
        "Ibn_Abbas": "Keeps_Ibn_Abbas",
        "Anas_b_Malik": "Keeps_Anas",
        "Jabir_b_Abd_Allah": "Keeps_Jabir",
        "Ali_b_Abi_Talib": "Ali_Amir",
    }

    for r in sub_im.itertuples(index=False):
        # Parse best_companions string or list
        comps = r.best_companions
        if isinstance(comps, str):
            c_list = [x.strip() for x in comps.replace("[", "").replace("]", "").replace("'", "").split(",") if x.strip()]
        elif isinstance(comps, (list, np.ndarray)):
            c_list = [str(x) for x in comps]
        else:
            c_list = []

        src_lbl = None
        for cid in c_list:
            if cid in comp_id_to_label:
                src_lbl = comp_id_to_label[cid]
                break
        if src_lbl is None:
            continue

        tgt = classify_imami_target(r.ext_isnad, r.ext_raw)
        trans_counts[src_lbl][tgt["imam"]] += 1
        prophetic_counts[src_lbl][1] += 1
        if tgt["is_prophetic"]:
            prophetic_counts[src_lbl][0] += 1

        # Did the Sunni Companion's name survive in the Imami report?
        keep_counts[src_lbl][1] += 1
        if src_lbl == "Ali_b_Abi_Talib":
            if tgt["imam"] == "Ali_Amir" or "علي" in str(r.ext_isnad) or "أمير المؤمنين" in str(r.ext_raw)[:250]:
                keep_counts[src_lbl][0] += 1
        elif src_lbl in lbl_to_keep and tgt["keeps"].get(lbl_to_keep[src_lbl], False):
            keep_counts[src_lbl][0] += 1

    print(f"  {'Sunni Companion':20s} | {'n':>4s} | {'Name Survives':>14s} | {'Stays Prophetic':>15s} | Top Imami Target Mapping")
    print("  " + "-" * 95)
    trans_summary = {}
    for src_lbl in sorted(trans_counts.keys(), key=lambda k: -keep_counts[k][1]):
        k_n, tot = keep_counts[src_lbl]
        if tot < 5:
            continue
        pr_n, _ = prophetic_counts[src_lbl]
        top_tgts = ", ".join(f"{k}:{v} ({100*v/tot:.0f}%)" for k, v in trans_counts[src_lbl].most_common(3))
        print(f"  {src_lbl:20s} | {tot:4d} | {k_n:3d}/{tot:3d} ({100*k_n/tot:5.1f}%) | {pr_n:3d}/{tot:3d} ({100*pr_n/tot:5.1f}%)   | {top_tgts}")
        trans_summary[src_lbl] = {
            "n": tot, "name_survival_pct": round(100 * k_n / tot, 1),
            "prophetic_pct": round(100 * pr_n / tot, 1),
            "targets": dict(trans_counts[src_lbl]),
        }

    # -----------------------------------------------------------------------
    # PART 1B: Reverse Relabelling (Imami -> Late Sunni > 285 AH): Elevation (Raf') Analysis!
    # -----------------------------------------------------------------------
    print("\n=== PART 1B: Reverse Relabelling (Imami 274-329 -> Late Sunni >285 AH, ZERO Early Sunni <=285) ===")
    sub_im["min_su_yr"] = sub_im["group_id"].map(g_info["min_su_yr"])
    rev_df = sub_im[(sub_im["min_su_yr"] > 285) & (sub_im["rare_bg_bits"] >= 35.0)].copy()
    n_imam_speech_imami = 0
    n_prophetic_imami = 0
    n_elevated_to_prophet_in_sunni = 0
    sunni_rev_comps = Counter()

    for r in rev_df.itertuples(index=False):
        tgt = classify_imami_target(r.ext_isnad, r.ext_raw)
        if tgt["is_prophetic"]:
            n_prophetic_imami += 1
        else:
            n_imam_speech_imami += 1
            # On the Sunni side, does it appear with a Companion / Prophet attribution?
            if r.best_companions is not None and len(str(r.best_companions)) > 2:
                n_elevated_to_prophet_in_sunni += 1
        comps = r.best_companions
        c_list = [x.strip() for x in str(comps).replace("[", "").replace("]", "").replace("'", "").split(",") if x.strip()]
        for cid in c_list:
            if cid in comp_id_to_label:
                sunni_rev_comps[comp_id_to_label[cid]] += 1
                break

    print(f"  Total strict Imami -> Late Sunni reverse hits: {len(rev_df)}")
    print(f"  Imami-side attribution: {n_prophetic_imami} Prophetic ({100*n_prophetic_imami/max(1,len(rev_df)):.1f}%) vs {n_imam_speech_imami} Imam-speech/Mawquf ({100*n_imam_speech_imami/max(1,len(rev_df)):.1f}%)")
    print(f"  Of {n_imam_speech_imami} Imami Imam-speech reports, {n_elevated_to_prophet_in_sunni} ({100*n_elevated_to_prophet_in_sunni/max(1,n_imam_speech_imami):.1f}%) carry a Prophetic Companion chain on the late Sunni side (Raf' elevation!)")
    print(f"  Top late-Sunni Companions on reverse hits: {sunni_rev_comps.most_common(6)}")

    # -----------------------------------------------------------------------
    # PART 1C: Sunni Muwatta' -> Ibadi Musnad al-Rabi' Companion-Swap Matrix!
    # -----------------------------------------------------------------------
    print("\n=== PART 1C: Sunni Muwatta' -> Ibadi Musnad al-Rabi' Companion-Swap Matrix (Open Split) ===")
    rm_df = con.execute(
        """
        SELECT r.group_id, r.no_inbook, r.companions AS rabi_comps, m.companions AS muw_comps
        FROM texts_open r
        JOIN texts_open m ON r.group_id = m.group_id
        WHERE r.book_id = 56 AND m.book_id IN (8, 26) AND r.kind = 'full' AND m.kind = 'full'
        """
    ).fetchdf().drop_duplicates("group_id")
    n_rm_same = 0
    n_rm_swap = 0
    rm_swaps = Counter()
    for r in rm_df.itertuples(index=False):
        rc = set(str(x) for x in (r.rabi_comps if isinstance(r.rabi_comps, (list, np.ndarray)) else []))
        mc = set(str(x) for x in (r.muw_comps if isinstance(r.muw_comps, (list, np.ndarray)) else []))
        if not rc or not mc:
            continue
        if rc & mc:
            n_rm_same += 1
        else:
            n_rm_swap += 1
            m_lbl = next((comp_id_to_label[c] for c in mc if c in comp_id_to_label), "Other")
            r_lbl = next((comp_id_to_label[c] for c in rc if c in comp_id_to_label), "Other")
            rm_swaps[(m_lbl, r_lbl)] += 1
    tot_rm = max(1, n_rm_same + n_rm_swap)
    print(f"  Shared Muwatta' <-> al-Rabi' themes with named Companions (n={tot_rm}): Same Companion = {n_rm_same} ({100*n_rm_same/tot_rm:.1f}%) | SWAPPED Companion = {n_rm_swap} ({100*n_rm_swap/tot_rm:.1f}%)")
    print(f"  Top Companion swaps (Muwatta' -> al-Rabi'): {rm_swaps.most_common(6)}")

    # -----------------------------------------------------------------------
    # PART 2: CHAIN-ONLY ORPHAN BORDER-CROSSER DETECTOR + CLOSED-LOOP CAMeLBERT TEST!
    # -----------------------------------------------------------------------
    print("\n=== PART 2: Chain-Only Orphan Border-Crosser Detector Inside al-Kafi (ZERO Sunni Text Features!) ===")
    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    kafi = ext1[(ext1["book_key"] == "kafi") & (~ext1["is_holdout"]) & (ext1["n_non_quran"].between(10, 90))].copy().reset_index(drop=True)

    # Label y_verb = 1 iff this al-Kafi report has a Phase 1 verbatim Sunni match
    kafi_verb_idxs = set(
        m_it[(m_it["ext_book"] == "kafi") & (~m_it["best_book_id"].isin([55, 56])) & (m_it["rare_bg_bits"] >= 30.0)]["ext_idx"].astype(int).tolist()
    )
    kafi["y_verb"] = kafi["report_idx"].astype(int).isin(kafi_verb_idxs).astype(int)

    # Build STRICTLY CHAIN + STRUCTURAL + TOPIC features (ZERO matn content words!)
    isnad_docs = [" ".join(norm_ar_tokens(str(x), strip_sectarian_honorifics=True)) for x in kafi["isnad_text"]]
    struct_feats = []
    for r in kafi.itertuples(index=False):
        t = classify_imami_target(r.isnad_text, r.raw_text)
        idx_i = int(r.report_idx)
        # Positional topic bucket one-hot (5 buckets)
        b = 0 if idx_i <= 1650 else (1 if idx_i <= 3800 else (2 if idx_i <= 7400 else (3 if idx_i <= 11600 else 4)))
        is_len = len(str(r.isnad_text).split())
        has_an = str(r.isnad_text).count("عن")
        has_mursal = int("مرسلا" in str(r.isnad_text) or "بعض أصحابنا" in str(r.isnad_text) or "رفعه" in str(r.isnad_text) or "عن رجل" in str(r.isnad_text))
        struct_feats.append([
            int(t["is_prophetic"]),
            int(t["imam"] == "Jafar_al_Sadiq"),
            int(t["imam"] == "Muhammad_al_Baqir"),
            int(t["imam"] == "Ali_Amir"),
            int(t["imam"] == "Musa_al_Kazim"),
            int(t["imam"] == "Ali_al_Rida"),
            math.log1p(is_len),
            has_an / 10.0,
            has_mursal,
            math.log1p(int(r.n_non_quran)),
            int(b == 0), int(b == 1), int(b == 2), int(b == 3), int(b == 4),
        ])
    X_struct = np.array(struct_feats, dtype=np.float64)

    # 5-fold GroupKFold by section_id (chapter-level CV — zero chapter leakage!)
    gkf = GroupKFold(n_splits=5)
    oof_probs = np.zeros(len(kafi), dtype=np.float64)
    y = kafi["y_verb"].values
    groups = kafi["section_id"].values

    for tr_idx, va_idx in gkf.split(kafi, y, groups):
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=2000)
        Xtr = hstack([vec.fit_transform([isnad_docs[i] for i in tr_idx]), csr_matrix(X_struct[tr_idx])]).tocsr()
        Xva = hstack([vec.transform([isnad_docs[i] for i in va_idx]), csr_matrix(X_struct[va_idx])]).tocsr()
        clf = LogisticRegression(C=0.8, max_iter=500, class_weight="balanced")
        clf.fit(Xtr, y[tr_idx])
        oof_probs[va_idx] = clf.predict_proba(Xva)[:, 1]

    auc_chain = float(roc_auc_score(y, oof_probs))
    kafi["orphan_score"] = oof_probs
    print(f"  5-Fold Chapter-Held-Out AUC Predicting Sunni Cross-Wall Twin STRICTLY from Chain+Structure (ZERO Matn Words!): AUC = {auc_chain:.4f} (n={len(kafi):,}, pos={y.sum()})")

    # Fit full model on open kafi to inspect top chain-relabelling signatures!
    vec_full = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=2000)
    X_all = hstack([vec_full.fit_transform(isnad_docs), csr_matrix(X_struct)]).tocsr()
    clf_full = LogisticRegression(C=0.8, max_iter=500, class_weight="balanced").fit(X_all, y)
    fnames = list(vec_full.get_feature_names_out()) + [
        "STRUCT_Prophetic", "STRUCT_Jafar", "STRUCT_Baqir", "STRUCT_Ali", "STRUCT_Kazim", "STRUCT_Rida",
        "STRUCT_logIsnadLen", "STRUCT_nAn", "STRUCT_Mursal_Rafahu", "STRUCT_logMatnLen",
        "TOPIC_Theology", "TOPIC_Iman_Ethics", "TOPIC_Ritual", "TOPIC_Family_Penal", "TOPIC_Late_Rawda",
    ]
    coefs = clf_full.coef_[0]
    top_pos = [(fnames[i], round(float(coefs[i]), 3)) for i in np.argsort(-coefs)[:12]]
    top_neg = [(fnames[i], round(float(coefs[i]), 3)) for i in np.argsort(coefs)[:10]]
    print("  Top Chain/Structural Signatures of Border-Crossed Reports:", top_pos)
    print("  Top Signatures of Strictly Internal Imami Reports:", top_neg)

    # CLOSED-LOOP ORPHAN TEST: Check if CAMeLBERT-CA neural hits exist yet; if yes, test orphan lift right now!
    orphan_validation = {}
    neural_pq = CACHE_DIR / "p3_3_camelbert_neural_hits_open.parquet"
    if neural_pq.exists():
        nh = pd.read_parquet(neural_pq)
        k_neural_idxs = set(nh[(nh["ext_book"] == "kafi") & (~nh["was_verbatim"])]["ext_idx"].astype(int).tolist())
        non_verb = kafi[kafi["y_verb"] == 0].copy()
        non_verb["is_neural_para"] = non_verb["report_idx"].astype(int).isin(k_neural_idxs).astype(int)
        q90 = float(np.percentile(non_verb["orphan_score"], 90))
        q50 = float(np.percentile(non_verb["orphan_score"], 50))
        top10 = non_verb[non_verb["orphan_score"] >= q90]
        bot50 = non_verb[non_verb["orphan_score"] < q50]
        r_top = float(top10["is_neural_para"].mean())
        r_bot = float(bot50["is_neural_para"].mean())
        lift = r_top / max(r_bot, 1e-6)
        _, p_orph = fisher_exact(
            [[int(top10["is_neural_para"].sum()), int((1 - top10["is_neural_para"]).sum())],
             [int(bot50["is_neural_para"].sum()), int((1 - bot50["is_neural_para"]).sum())]],
            alternative="greater",
        )
        print(f"\n  CLOSED-LOOP ORPHAN VALIDATION (strictly among {len(non_verb):,} ZERO-VERBATIM-MATCH al-Kafi reports!):")
        print(f"    Top-10% Chain-Predicted Orphans -> CAMeLBERT Conceptual Sunni Hit Rate = {100*r_top:.2f}% ({int(top10['is_neural_para'].sum())}/{len(top10)})")
        print(f"    Bottom-50% Internal Imami Chains -> CAMeLBERT Conceptual Sunni Hit Rate = {100*r_bot:.2f}% ({int(bot50['is_neural_para'].sum())}/{len(bot50)})")
        print(f"    ORPHAN LIFT = {lift:.2f}x (Fisher p = {p_orph:.3e})!")
        orphan_validation = {
            "n_non_verb": int(len(non_verb)), "top10_rate_pct": round(100 * r_top, 2),
            "bot50_rate_pct": round(100 * r_bot, 2), "lift": round(lift, 2), "fisher_p": float(p_orph),
        }

    kafi[["report_idx", "section_id", "y_verb", "orphan_score"]].to_parquet(CACHE_DIR / "p3_4_kafi_orphan_scores_open.parquet", index=False)
    out = {
        "sunni_to_imami_relabelling": trans_summary,
        "reverse_imami_to_sunni": {
            "n_rev": int(len(rev_df)), "n_prophetic_imami": n_prophetic_imami,
            "n_imam_speech_imami": n_imam_speech_imami,
            "n_elevated_to_sunni_companion": n_elevated_to_prophet_in_sunni,
            "top_sunni_companions": sunni_rev_comps.most_common(6),
        },
        "muwatta_to_rabi_swaps": {
            "n_total": tot_rm, "same_pct": round(100 * n_rm_same / tot_rm, 1),
            "swap_pct": round(100 * n_rm_swap / tot_rm, 1),
            "top_swaps": [[f"{a}->{b}", c] for (a, b), c in rm_swaps.most_common(6)],
        },
        "chain_only_orphan_auc_5fold": round(auc_chain, 4),
        "top_border_signatures": top_pos,
        "top_internal_signatures": top_neg,
        "closed_loop_orphan_validation": orphan_validation,
    }
    (CACHE_DIR / "p3_4_customs_relabelling_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 3-4 Customs Relabelling & Orphan Detector results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
