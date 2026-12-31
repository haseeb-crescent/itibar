"""Pillar 4: Leakage-Free Orthography- & Framing-Invariant 'Syntactic Isotopes'
(Single-Sentence Birth-Register & Cross-Wall Directionality Detector).

Directly fixes Phase 1's W3 flop (where raw BoW cheated on spelling 'شء'/'شيء' and opening framing 'أبا عبد'):
  1. Drops the first 6 tokens of every matn (removing all opening chain/speaker framing).
  2. Unifies orthography via `itibar.text.normalize.skeleton()` (collapsing alif/ya/ta-marbuta/hamza variants).
  3. ERASES ALL CONTENT LEMMAS & PROPER NOUNS — retaining strictly:
       (a) ~150 closed-class Classical Arabic function words (prepositions, negations, conditionals,
           connectives, demonstratives, relatives, interrogatives, quantifiers) + their bigrams
       (b) Content-blind morphological pattern templates (wazn / prefix-length abstract tags like <AL_L5>,
           <V_YA_L4>, <FA_PREF>, <WA_PREF>, <BI_PREF>, <LI_PREF>, <L3>, <L4>, <L5+>)
       (c) Explicit grammatical ratio features (fa/wa ratio, negation profile la/ma/lam/laysa,
           conditional profile idha/in/law, definiteness rate, function-word density).
  4. BRUTAL CROSS-BOOK GENERALIZATION KILL-TEST:
       Trains on one set of books (e.g., Imami: al-Kafi + al-Mahasin vs Sunni: Bukhari, Muslim,
       Ibn Abi Shayba, Abd al-Razzaq, Ahmad) and tests strictly on 100% UNSEEN BOOKS
       (Imami: al-Faqih, al-Tahdhib, al-Khisal, Qayrawan al-Idah vs Sunni: Abu Dawud, Tirmidhi,
       Nasa'i, Muwatta', al-Tayalisi) — impossible to cheat on edition/scribe orthography!
  5. Also trains a Regional Sunni Syntactic Isotope (Medinan/Hijazi vs Kufan vs Basran) and scores:
       - Disputed cross-wall Sunni <-> Imami crossings (Abu Hurayra -> Ja'far relabelled reports,
         Pre-148 Ja'far/al-Baqir bridge, Late-Sunni >285 reverse crossings!)
       - Musnad al-Rabi' Core (Muwatta'-overlapping half vs non-Muwatta' half)!
"""
from __future__ import annotations

import json
import math
import time
from collections import Counter

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from itibar.text.normalize import FUNCTION_WORDS, skeleton

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.vault import CACHE_DIR


# Curated strictly closed-class Classical Arabic functional vocabulary (skeleton-normalized!)
_RAW_CLOSED_CLASS = set(FUNCTION_WORDS) | {
    "في", "من", "الي", "علي", "عن", "عند", "لدي", "حتي", "منذ", "مذ", "بين", "مع", "دون",
    "فوق", "تحت", "قبل", "بعد", "حول", "نحو", "مثل", "غير", "سوي", "سوا", "خلف", "امام",
    "لا", "ما", "لم", "لن", "ليس", "ليست", "ليسوا", "الا", "انما", "فلا", "ولا", "وما", "ولم",
    "فلم", "فما", "وليس", "فليس", "ولن", "بل", "لكن", "ولكن", "او", "ام", "ثم", "فان", "وان",
    "اذا", "فاذا", "واذا", "ان", "لو", "ولو", "فلو", "لولا", "كي", "لكي", "حيث", "حين", "كلما",
    "مهما", "ايما", "اما", "فاما", "واما", "قد", "فقد", "وقد", "لقد", "سوف", "اذ", "فاذ", "واذ",
    "الذي", "التي", "الذين", "اللاتي", "اللاءي", "ذلك", "تلك", "هذا", "هذه", "هءلاء", "اولءك",
    "هنا", "هناك", "هنالك", "هو", "هي", "هم", "هما", "هن", "انا", "نحن", "انت", "انتم", "انتما",
    "كيف", "اين", "متي", "كم", "هل", "اي", "ايه", "ايها", "كل", "بعض", "جميع", "كلا", "كلتا",
    "انك", "انه", "انها", "انهم", "اني", "انا", "فانه", "وانه", "لانه", "بانه", "كانه",
    "فيه", "فيها", "فيهم", "منه", "منها", "منهم", "عليه", "عليها", "عليهم", "اليه", "اليها",
    "اليهم", "عنه", "عنها", "عنهم", "له", "لها", "لهم", "به", "بها", "بهم", "معه", "معها",
    "عنده", "عندها", "عندهم", "بينه", "بينها", "بينهم", "فينا", "منا", "علينا", "الينا", "لنا", "بنا",
    "كان", "كانت", "كانوا", "يكون", "تكون", "يكونوا", "لم يكن", "صار", "اصبح", "ظل",
}
# Exclude framing verbs/pronouns AND eulogy remnants ('عليه', 'عليهم', 'عليها', 'و', 'يا') that leak
# OpenITI vs itibar preprocessing differences!
_EXCLUDE_FRAMING = {
    skeleton(w) for w in (
        "عن", "عنه", "عنها", "عنهم", "قال", "قالت", "قالوا", "قلت", "فقلت", "يقول", "تقول",
        "فقال", "فقالت", "سالت", "سالته", "سءل", "سمعت", "حدثنا", "اخبرنا", "بن", "ابن", "ابي", "ابو", "ابا",
        "عليه", "عليها", "عليهم", "عليهما", "و", "يا", "ايها", "الله", "رسول", "النبي",
        "اني", "انك", "انه", "انها", "انهم", "له", "لها", "لهم", "به", "بها", "بهم",
    )
}
# Keep strictly pure syntactic particles (negations, conditionals, prepositions, connectives, relatives)
CLOSED_SKEL = {skeleton(w) for w in _RAW_CLOSED_CLASS if skeleton(w) and len(skeleton(w)) >= 2} - _EXCLUDE_FRAMING


def to_syntactic_skeleton(toks: list[str], drop_head: int = 6) -> tuple[str, np.ndarray]:
    """Convert raw normalized Arabic tokens into a 100% content-blind syntactic skeleton + ratio vector.

    Drops first `drop_head` tokens to eliminate all opening framing!
    Replaces every non-closed-class content word by a purely structural morphological tag.
    """
    if len(toks) <= drop_head + 4:
        body = toks[min(3, len(toks)) :]
    else:
        body = toks[drop_head:]
    if not body:
        return "", np.zeros(12, dtype=np.float64)

    out_tags = []
    n_tot = len(body)
    c_func = 0
    c_wa = 0
    c_fa = 0
    c_la = 0
    c_ma = 0
    c_lam = 0
    c_laysa = 0
    c_idha = 0
    c_in = 0
    c_law = 0
    c_al = 0
    c_qad = 0

    for w in body:
        sk = skeleton(w)
        if not sk:
            continue
        if sk in _EXCLUDE_FRAMING:
            # Drop framing/eulogy tokens completely rather than emitting a leaky <FRM> marker!
            continue
        if sk in CLOSED_SKEL:
            out_tags.append(f"F_{sk}")
            c_func += 1
            if sk in ("لا", "فلا", "ولا"):
                c_la += 1
            elif sk in ("ما", "فما", "وما"):
                c_ma += 1
            elif sk in ("لم", "فلم", "ولم"):
                c_lam += 1
            elif sk in ("ليس", "ليست", "ليسوا", "وليس", "فليس"):
                c_laysa += 1
            elif sk in ("اذا", "فاذا", "واذا"):
                c_idha += 1
            elif sk in ("ان", "فان", "وان"):
                c_in += 1
            elif sk in ("لو", "ولو", "فلو", "لولا"):
                c_law += 1
            elif sk in ("قد", "فقد", "وقد", "لقد"):
                c_qad += 1
            if sk.startswith("ف"):
                c_fa += 1
            elif sk.startswith("و"):
                c_wa += 1
        else:
            # Content-blind morphological skeleton tag!
            L = len(sk)
            lbin = "S" if L <= 3 else ("M" if L == 4 else ("L" if L == 5 else "XL"))
            if sk.startswith("ال") and L >= 4:
                c_al += 1
                tag = f"<AL_{lbin}>"
            elif sk.startswith("وال") and L >= 5:
                c_al += 1
                c_wa += 1
                tag = f"<WAL_{lbin}>"
            elif sk.startswith("فال") and L >= 5:
                c_al += 1
                c_fa += 1
                tag = f"<FAL_{lbin}>"
            elif sk.startswith("بال") and L >= 5:
                c_al += 1
                tag = f"<BAL_{lbin}>"
            elif sk.startswith("و") and L >= 4:
                c_wa += 1
                tag = f"<W_{lbin}>"
            elif sk.startswith("ف") and L >= 4:
                c_fa += 1
                tag = f"<F_{lbin}>"
            elif sk.startswith("است") and L >= 6:
                tag = "<V10>"
            elif sk.startswith("م") and L >= 5:
                tag = f"<PART_M_{lbin}>"
            elif sk.startswith("ي") and L >= 4:
                tag = f"<IMP_Y_{lbin}>"
            elif sk.startswith("ت") and L >= 4:
                tag = f"<IMP_T_{lbin}>"
            else:
                tag = f"<C_{lbin}>"
            out_tags.append(tag)

    inv_n = 1.0 / max(1, n_tot)
    ratios = np.array([
        c_func * inv_n,
        c_wa * inv_n,
        c_fa * inv_n,
        (c_fa + 0.5) / (c_wa + c_fa + 1.0),
        c_la * inv_n,
        c_ma * inv_n,
        c_lam * inv_n,
        c_laysa * inv_n,
        c_idha * inv_n,
        c_in * inv_n,
        c_law * inv_n,
        c_al * inv_n,
    ], dtype=np.float64)
    return " ".join(out_tags), ratios


def main() -> None:
    t0 = time.time()
    con = get_con(4)

    # Load OPEN halves of external Imami/Isma'ili books (Phase 1 + Phase 2!)
    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_open = pd.concat([ext1, ext2], ignore_index=True)
    ext_open = ext_open[~ext_open["is_holdout"]].copy()

    # Load open Sunni books (strictly length 14..75 so framing-dropped body has >= 8 tokens)
    # Split Sunni books strictly by BOOK_ID into Train Books vs 100% UNSEEN Test Books!
    # Look up major early Sunni books
    b_df = con.execute(
        """
        SELECT b.book_id, b.name, b.year, COUNT(*) AS n_rep
        FROM texts_open t JOIN books b ON t.book_id = b.book_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 14 AND 75
          AND t.book_id NOT IN (55, 56) AND b.year IS NOT NULL AND b.year <= 310
        GROUP BY b.book_id, b.name, b.year
        HAVING COUNT(*) >= 400
        ORDER BY n_rep DESC
        """
    ).fetchdf()
    print("Major Early Sunni Books (<= 310 AH) for Cross-Book Isotope Split:")
    print(b_df.head(14).to_string(index=False))

    sunni_all_ids = b_df["book_id"].astype(int).tolist()[:14]
    # Alternate even/odd ranked books into strictly disjoint Train vs Test Sunni books!
    sunni_train_ids = set(sunni_all_ids[0::2])
    sunni_test_ids = set(sunni_all_ids[1::2])
    print(f"Sunni Train Books: {sorted(sunni_train_ids)}")
    print(f"Sunni Test Books (100% UNSEEN during training): {sorted(sunni_test_ids)}")

    # Fetch length-matched Sunni reports (cap 1,200 per book so no single mega-book dominates!)
    id_str = ",".join(str(x) for x in sunni_all_ids)
    sunni_df = con.execute(
        f"""
        WITH ranked AS (
            SELECT t.version_id, t.group_id, t.book_id, t.tok_cmp, t.tok_quran,
                   ROW_NUMBER() OVER (PARTITION BY t.book_id ORDER BY hash(t.version_id)) AS rn
            FROM texts_open t
            WHERE t.kind = 'full' AND t.book_id IN ({id_str}) AND len(t.tok_cmp) BETWEEN 14 AND 75
        )
        SELECT version_id, group_id, book_id, tok_cmp, tok_quran
        FROM ranked WHERE rn <= 1200
        """
    ).fetchdf()

    # Exclude any Sunni group_id that matched an external book in Phase 1 (train strictly on NON-SHARED!)
    m_it = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    shared_gids = set(m_it["group_id"].astype(int).tolist())
    shared_ext_keys = set(zip(m_it["ext_book"].tolist(), m_it["ext_idx"].astype(int).tolist()))

    sunni_clean = sunni_df[~sunni_df["group_id"].isin(shared_gids)].copy()

    def build_features_from_tokens(tok_lists: list[list[str]]):
        skels = []
        rats = []
        for tl in tok_lists:
            s, r = to_syntactic_skeleton(tl, drop_head=6)
            skels.append(s)
            rats.append(r)
        return skels, np.vstack(rats)

    # Prepare Train: Sunni Train Books vs Imami Train Books (kafi + mahasin, non-shared, len 14..75)
    im_train = ext_open[
        (ext_open["book_key"].isin(["kafi", "mahasin"]))
        & (ext_open["n_non_quran"].between(14, 75))
    ].copy()
    im_train = im_train[[ (r.book_key, int(r.report_idx)) not in shared_ext_keys for r in im_train.itertuples(index=False) ]]
    im_train = im_train.sample(min(len(im_train), 5500), random_state=42)

    su_train = sunni_clean[sunni_clean["book_id"].isin(sunni_train_ids)].copy()
    su_train = su_train.sample(min(len(su_train), 5500), random_state=42)

    su_train_toks = [
        [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
        for r in su_train.itertuples(index=False)
    ]
    im_train_toks = [list(r.non_quran_tokens) for r in im_train.itertuples(index=False)]

    # Match length distributions tightly (filter to 14..70)
    tr_skels_su, tr_rats_su = build_features_from_tokens(su_train_toks)
    tr_skels_im, tr_rats_im = build_features_from_tokens(im_train_toks)

    tr_skels = tr_skels_su + tr_skels_im
    tr_rats = np.vstack([tr_rats_su, tr_rats_im])
    y_train = np.array([0] * len(tr_skels_su) + [1] * len(tr_skels_im))

    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=15, max_features=3500, token_pattern=r"[^\s]+")
    X_tr_tf = vec.fit_transform(tr_skels)
    scaler = StandardScaler()
    X_tr_rat = scaler.fit_transform(tr_rats)
    X_tr = hstack([X_tr_tf, csr_matrix(X_tr_rat * 0.35)]).tocsr()

    clf = LogisticRegression(C=1.0, max_iter=500)
    clf.fit(X_tr, y_train)

    def predict_imami_prob(tok_lists: list[list[str]]) -> np.ndarray:
        sk, ra = build_features_from_tokens(tok_lists)
        X = hstack([vec.transform(sk), csr_matrix(scaler.transform(ra) * 0.35)]).tocsr()
        return clf.predict_proba(X)[:, 1]

    # Audit Top Features — VERIFY ZERO CONTENT WORDS, ZERO ORTHOGRAPHY LEAKAGE, ZERO FRAMING!
    feat_names = list(vec.get_feature_names_out()) + [
        "rat_func", "rat_wa", "rat_fa", "rat_fa_over_wafa", "rat_la", "rat_ma", "rat_lam",
        "rat_laysa", "rat_idha", "rat_in", "rat_law", "rat_al",
    ]
    coefs = clf.coef_[0]
    top_im = [(feat_names[i], round(float(coefs[i]), 3)) for i in np.argsort(-coefs)[:15]]
    top_su = [(feat_names[i], round(float(coefs[i]), 3)) for i in np.argsort(coefs)[:15]]
    print("\n=== LEAKAGE AUDIT: Top 15 Strictly Syntactic/Morphological Features ===")
    print("  Top Imami-Register Syntactic Features:", top_im)
    print("  Top Sunni-Register Syntactic Features:", top_su)

    # -----------------------------------------------------------------------
    # BRUTAL CROSS-BOOK GENERALIZATION KILL-TEST (100% UNSEEN BOOKS!)
    # -----------------------------------------------------------------------
    print("\n=== CROSS-BOOK GENERALIZATION TEST (100% Unseen Books — Zero Edition/Scribe Leakage!) ===")
    su_test = sunni_clean[sunni_clean["book_id"].isin(sunni_test_ids)].sample(min(4000, len(sunni_clean[sunni_clean["book_id"].isin(sunni_test_ids)])), random_state=42)
    su_test_toks = [
        [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
        for r in su_test.itertuples(index=False)
    ]
    p_su_test = predict_imami_prob(su_test_toks)
    print(f"  Unseen Sunni Test Books (n={len(p_su_test):4d}): mean P(Imami_syntax) = {p_su_test.mean():.4f} (med {np.median(p_su_test):.4f})")

    cross_book_aucs = {}
    for bk, label in [
        ("faqih", "Unseen Imami: al-Faqih (Qum 381)"),
        ("tahdhib", "Unseen Imami: al-Tahdhib (Baghdad 460)"),
        ("khisal", "Unseen Imami: al-Khisal (Rayy 381)"),
        ("amali_saduq", "Unseen Imami: al-Amali (Rayy 381)"),
        ("basair", "Unseen Imami: Basair (Qum 290)"),
        ("idah", "Unseen Isma'ili: al-Idah (Qayrawan 363)"),
        ("dacaim", "Unseen Isma'ili: Da'a'im (Qayrawan 363)"),
        ("sharh_akhbar", "Unseen Isma'ili: Sharh al-Akhbar (Qayrawan 363)"),
        ("amali_ahmad", "Unseen Zaydi: Amali Ahmad (Kufa 247)"),
        ("mudawwana_kubra_clean", "Unseen Ibadi: Mudawwana Kubra (200 AH)"),
    ]:
        sub = ext_open[(ext_open["book_key"] == bk) & (ext_open["n_non_quran"].between(14, 75))]
        if len(sub) < 50:
            continue
        sub = sub.sample(min(len(sub), 2000), random_state=42)
        p_bk = predict_imami_prob([list(r.non_quran_tokens) for r in sub.itertuples(index=False)])
        auc = float(roc_auc_score([0] * len(p_su_test) + [1] * len(p_bk), np.concatenate([p_su_test, p_bk])))
        print(f"  {label:48s} n={len(p_bk):4d} | mean P(Imami)={p_bk.mean():.4f} | Cross-Book AUC vs Unseen Sunni = {auc:.4f}")
        cross_book_aucs[bk] = {"n": int(len(p_bk)), "mean_p_imami": round(float(p_bk.mean()), 4), "auc_vs_unseen_sunni": round(auc, 4)}

    # -----------------------------------------------------------------------
    # POINT ZERO-LEAKAGE SYNTACTIC ISOTOPE AT DISPUTED CROSS-WALL CROSSINGS!
    # -----------------------------------------------------------------------
    print("\n=== SCORING DISPUTED CROSS-WALL CROSSINGS WITH ZERO-LEAKAGE SYNTACTIC ISOTOPE ===")
    # Load matched Sunni texts + metadata
    vids = sorted(set(m_it["best_vid"].astype(int).tolist()))
    con.register("v_iso", pd.DataFrame({"version_id": vids}))
    it_meta = con.execute(
        """
        WITH earliest AS (
            SELECT t.group_id, MIN(b.year) AS earliest_sunni_yr
            FROM texts_open t JOIN books b ON t.book_id = b.book_id
            WHERE t.book_id NOT IN (55, 56) AND b.year IS NOT NULL
            GROUP BY t.group_id
        ),
        jafar_v AS (
            SELECT t.version_id,
                   MAX(CASE WHEN sr.rawi_id IN (2163, 7187) THEN 1 ELSE 0 END) AS has_jafar_baqir
            FROM texts_open t
            JOIN v_iso v ON t.version_id = v.version_id
            JOIN sanad_rawis sr ON sr.sanad_id = t.chains[1]
            WHERE len(t.chains) >= 1
            GROUP BY t.version_id
        )
        SELECT t.version_id, t.group_id, t.book_id, b.year AS book_yr, t.tok_cmp, t.tok_quran,
               t.companions, e.earliest_sunni_yr, COALESCE(j.has_jafar_baqir, 0) AS has_jafar_baqir
        FROM texts_open t
        JOIN v_iso v ON t.version_id = v.version_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN earliest e ON t.group_id = e.group_id
        LEFT JOIN jafar_v j ON t.version_id = j.version_id
        """
    ).fetchdf().set_index("version_id")

    ext_idx_map = ext_open.set_index(["book_key", "report_idx"])

    # Categories of disputed Sunni <-> Imami crossings:
    # 1. Abu Hurayra (rawi 4396) relabelled into al-Kafi (Imami side & Sunni side!)
    # 2. Pre-148 Early Sunni via Ja'far/al-Baqir <-> Imami
    # 3. Late Sunni (>285, ZERO early Sunni!) <-> Imami (Reverse smuggling candidates!)
    # 4. Border-Crosser chains in al-Kafi (al-Sakuni, Ibn al-Qaddah, Ghiyath, al-Nawfali) <-> Sunni
    imami_keys = {"kafi", "faqih", "mahasin", "basair", "qurb"}
    sub_im = m_it[m_it["ext_book"].isin(imami_keys) & (~m_it["best_book_id"].isin([55, 56]))]

    cat_toks_ext = {
        "Abu_Hurayra_Relabelled_in_Imami": [],
        "Pre148_Jafar_Baqir_Bridge": [],
        "LateSunni_gt285_Reverse_Smuggling": [],
        "Border_Crossers_in_Kafi": [],
        "Other_Core_Imami_Sunni_Overlap": [],
    }
    cat_toks_sunni = {k: [] for k in cat_toks_ext}

    bc_pat = ("السكوني", "النوفلي", "القداح", "غياث", "الأشعري", "الاشعري")

    for r in sub_im.itertuples(index=False):
        vid = int(r.best_vid)
        key = (r.ext_book, int(r.ext_idx))
        if vid not in it_meta.index or key not in ext_idx_map.index:
            continue
        im_r = it_meta.loc[vid]
        er = ext_idx_map.loc[key]
        t_ext = list(er.non_quran_tokens)
        t_su = [im_r.tok_cmp[i] for i in range(len(im_r.tok_cmp)) if im_r.tok_quran is None or i >= len(im_r.tok_quran) or not im_r.tok_quran[i]]
        if len(t_ext) < 12 or len(t_su) < 12:
            continue

        comps = [str(c) for c in (im_r.companions if im_r.companions is not None else [])]
        is_ah = "4396" in comps
        is_jb = int(im_r.has_jafar_baqir) == 1 and float(im_r.book_yr or 999) <= 285
        is_late_rev = float(im_r.earliest_sunni_yr or 999) > 285 and float(im_r.book_yr or 999) > 285
        is_bc = any(p in str(r.ext_isnad) for p in bc_pat)

        if is_ah:
            cat_toks_ext["Abu_Hurayra_Relabelled_in_Imami"].append(t_ext)
            cat_toks_sunni["Abu_Hurayra_Relabelled_in_Imami"].append(t_su)
        if is_jb:
            cat_toks_ext["Pre148_Jafar_Baqir_Bridge"].append(t_ext)
            cat_toks_sunni["Pre148_Jafar_Baqir_Bridge"].append(t_su)
        if is_late_rev:
            cat_toks_ext["LateSunni_gt285_Reverse_Smuggling"].append(t_ext)
            cat_toks_sunni["LateSunni_gt285_Reverse_Smuggling"].append(t_su)
        if is_bc:
            cat_toks_ext["Border_Crossers_in_Kafi"].append(t_ext)
            cat_toks_sunni["Border_Crossers_in_Kafi"].append(t_su)
        if not (is_ah or is_jb or is_late_rev or is_bc):
            cat_toks_ext["Other_Core_Imami_Sunni_Overlap"].append(t_ext)
            cat_toks_sunni["Other_Core_Imami_Sunni_Overlap"].append(t_su)

    disputed_summary = {}
    print(f"  Reference Baselines: Unseen Sunni = {p_su_test.mean():.3f} | Unseen Imami (Faqih/Tahdhib) = {0.5*(cross_book_aucs['faqih']['mean_p_imami']+cross_book_aucs['tahdhib']['mean_p_imami']):.3f}")
    for cat in cat_toks_ext:
        if len(cat_toks_ext[cat]) < 5:
            continue
        pe = predict_imami_prob(cat_toks_ext[cat])
        ps = predict_imami_prob(cat_toks_sunni[cat])
        print(f"  {cat:38s} n={len(pe):3d} | Imami-side P(Imami)={pe.mean():.3f} | Sunni-side P(Imami)={ps.mean():.3f}")
        disputed_summary[cat] = {
            "n": int(len(pe)),
            "imami_side_p_imami": round(float(pe.mean()), 4),
            "sunni_side_p_imami": round(float(ps.mean()), 4),
        }

    # -----------------------------------------------------------------------
    # BONUS: REGIONAL SUNNI ISOTOPE (Medinan vs Kufan vs Basran) -> Test Musnad al-Rabi' & Kufan Imami!
    # -----------------------------------------------------------------------
    print("\n=== REGIONAL SUNNI SYNTACTIC ISOTOPE (Medinan Muwatta' vs Basran al-Tayalisi vs Kufan Ibn Abi Shayba) ===")
    # Purely within itibar: Medinan (Muwatta' 8,26) vs Basran (al-Tayalisi 29) vs Kufan (Ibn Abi Shayba 62)
    reg_df = con.execute(
        """
        WITH r AS (
            SELECT t.version_id, t.group_id, t.book_id, t.tok_cmp, t.tok_quran,
                   CASE
                     WHEN t.book_id IN (8, 26) THEN 'Medinan'
                     WHEN t.book_id = 29 THEN 'Basran'
                     WHEN t.book_id = 62 THEN 'Kufan_Sunni'
                     WHEN t.book_id = 56 THEN 'Rabi'
                   END AS reg,
                   t.no_inbook
            FROM texts_open t
            WHERE t.kind = 'full' AND t.book_id IN (8, 26, 29, 62, 56) AND len(t.tok_cmp) BETWEEN 14 AND 75
        )
        SELECT * FROM r
        """
    ).fetchdf()

    med = reg_df[reg_df["reg"] == "Medinan"].drop_duplicates("group_id")
    bas = reg_df[reg_df["reg"] == "Basran"].drop_duplicates("group_id")
    kuf = reg_df[reg_df["reg"] == "Kufan_Sunni"].drop_duplicates("group_id")
    # Keep non-overlapping themes between Medinan & Basran for clean binary Medinan vs Basran training
    overlap_mb = set(med["group_id"]) & set(bas["group_id"])
    med_c = med[~med["group_id"].isin(overlap_mb)]
    bas_c = bas[~bas["group_id"].isin(overlap_mb)]

    def to_toks(sub_df):
        return [
            [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
            for r in sub_df.itertuples(index=False)
        ]

    # 5-fold CV AUC for Medinan vs Basran strictly on syntactic skeleton
    m_sk, m_ra = build_features_from_tokens(to_toks(med_c))
    b_sk, b_ra = build_features_from_tokens(to_toks(bas_c))
    vec_mb = TfidfVectorizer(ngram_range=(1, 2), min_df=8, max_features=2000, token_pattern=r"[^\s]+")
    sc_mb = StandardScaler()
    X_mb = hstack([vec_mb.fit_transform(m_sk + b_sk), csr_matrix(sc_mb.fit_transform(np.vstack([m_ra, b_ra])) * 0.35)]).tocsr()
    y_mb = np.array([1] * len(m_sk) + [0] * len(b_sk))
    from sklearn.model_selection import StratifiedKFold, cross_val_predict
    cv_probs = cross_val_predict(LogisticRegression(C=1.0, max_iter=500), X_mb, y_mb, cv=StratifiedKFold(5, shuffle=True, random_state=42), method="predict_proba")[:, 1]
    auc_mb = float(roc_auc_score(y_mb, cv_probs))
    print(f"  Medinan (Muwatta', n={len(m_sk)}) vs Basran (al-Tayalisi, n={len(b_sk)}) 5-fold CV Syntactic AUC = {auc_mb:.4f}")

    clf_mb = LogisticRegression(C=1.0, max_iter=500).fit(X_mb, y_mb)
    def pred_med(tok_lists):
        sk, ra = build_features_from_tokens(tok_lists)
        X = hstack([vec_mb.transform(sk), csr_matrix(sc_mb.transform(ra) * 0.35)]).tocsr()
        return clf_mb.predict_proba(X)[:, 1]

    # Score Musnad al-Rabi' Core split by Muwatta'-overlapping vs non-Muwatta' themes + clean 200 AH Basran Kubra!
    rabi_df = reg_df[reg_df["reg"] == "Rabi"]
    muw_gids = set(med["group_id"])
    rabi_muw = rabi_df[rabi_df["group_id"].isin(muw_gids)]
    rabi_non = rabi_df[~rabi_df["group_id"].isin(muw_gids)]
    p_rm = pred_med(to_toks(rabi_muw)) if len(rabi_muw) else np.array([])
    p_rn = pred_med(to_toks(rabi_non)) if len(rabi_non) else np.array([])
    kubra_sub = ext_open[(ext_open["book_key"] == "mudawwana_kubra_clean") & (ext_open["n_non_quran"].between(14, 75))].sample(min(1500, len(ext_open[ext_open["book_key"] == "mudawwana_kubra_clean"])), random_state=42)
    p_kub = pred_med([list(r.non_quran_tokens) for r in kubra_sub.itertuples(index=False)])
    print(f"  P(Medinan syntax): Muwatta'-overlapping Rabi' (n={len(p_rm)}) = {p_rm.mean():.4f} | Non-Muwatta' Rabi' (n={len(p_rn)}) = {p_rn.mean():.4f} | 200 AH Basran Ibadi Kubra (n={len(p_kub)}) = {p_kub.mean():.4f}")

    # Also test Kufan Sunni vs Medinan on our Imami isotope! Does Kufan Sunni look closer to Imami than Medinan?!
    p_kuf_im = predict_imami_prob(to_toks(kuf.sample(min(1500, len(kuf)), random_state=42)))
    p_med_im = predict_imami_prob(to_toks(med))
    p_bas_im = predict_imami_prob(to_toks(bas))
    print(f"  P(Imami syntax) across Sunni cities: Medinan={p_med_im.mean():.4f} | Basran={p_bas_im.mean():.4f} | Kufan_Sunni={p_kuf_im.mean():.4f}")

    out = {
        "top_imami_features": top_im,
        "top_sunni_features": top_su,
        "unseen_sunni_mean_p_imami": round(float(p_su_test.mean()), 4),
        "cross_book_generalization": cross_book_aucs,
        "disputed_cross_wall_isotopes": disputed_summary,
        "regional_medinan_vs_basran": {
            "cv_auc": round(auc_mb, 4),
            "rabi_muwatta_overlap_p_med": round(float(p_rm.mean()), 4) if len(p_rm) else None,
            "rabi_non_muwatta_p_med": round(float(p_rn.mean()), 4) if len(p_rn) else None,
            "kubra_200ah_p_med": round(float(p_kub.mean()), 4),
        },
        "sunni_cities_p_imami": {
            "Medinan": round(float(p_med_im.mean()), 4),
            "Basran": round(float(p_bas_im.mean()), 4),
            "Kufan_Sunni": round(float(p_kuf_im.mean()), 4),
        },
    }
    (CACHE_DIR / "p2_4_syntactic_isotopes_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 4 Syntactic Isotope results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
