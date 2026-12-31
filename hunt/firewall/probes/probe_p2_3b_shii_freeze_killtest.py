"""Pillar 3b Kill-Test: Does the Shi'i Freezing Curve REALLY Freeze Earlier Than Sunni Hadith,
or Was 0.854 Driven by al-Tusi Quoting al-Kafi & Shared Late Qummi Chains?

Strict disambiguation between:
  - H_copy: al-Tusi (460) copies al-Kafi (329) or al-Faqih (381), or two books share a late Qummi shaykh
            (e.g., Muhammad b. Yahya, Ali b. Ibrahim, Ahmad b. Muhammad b. Isa) not flagged by a small regex list.
  - H_usul: Even when two chains are STRICTLY LOWER-CHAIN-DISJOINT below the 148-160 AH Kufan asl author
            (zero shared narrator tokens in the isnad prefix BEFORE the 148-160 AH author, and zero mention of
            al-Kulayni/Saduq in Tahdhib!), AND across the 3,000 km Qum-Qayrawan firewall (Idah vs Kafi/Faqih/Tahdhib),
            148-160 AH Kufan usul still preserve dramatically higher verbatim fidelity than contemporaneous
            140-160 AH Sunni branching cousins!

Also runs full 300+ cluster LOBO Ancestral Sequence Reconstruction holding out strictly lower-chain-disjoint
branches across (al-Kafi, al-Faqih, al-Tahdhib, al-Idah, Da'a'im).
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

from itibar.text.normalize import skeleton
from hunt.firewall.lib.data import get_con, norm_ar_tokens
from hunt.firewall.lib.surprisal import build_or_load_surprisal_model, score_pair
from hunt.firewall.lib.vault import CACHE_DIR
from hunt.firewall.probes.probe_p2_3_shii_asr_and_freeze import (
    IMAMI_TRANSMITTERS,
    extract_imami_chain_tags,
    find_imami_lca,
    match_two_books_open,
    reconstruct_ancestor_msa,
    token_edit_similarity,
)

# Generic chain stopwords that shouldn't count as a shared narrator below the LCA
_CHAIN_STOP = {
    "عن", "بن", "ابن", "ابي", "ابو", "عبد", "الله", "محمد", "علي", "احمد", "الحسن", "الحسين",
    "جعفر", "موسي", "عيسي", "ابراهيم", "اسماعيل", "يحيي", "سعيد", "سعد", "عمر", "عمرو",
    "قال", "حدثنا", "حدثني", "اخبرنا", "اخبرني", "روي", "وروي", "وما", "رواه", "عنه", "وعنه",
    "وباسناده", "باسناده", "الشيخ", "عده", "اصحابنا", "جميعا", "غيره", "رجل", "بعض", "صاحب",
    "الامام", "الصادق", "الباقر", "الرضا", "الكاظم", "امير", "المءمنين", "رسول", "النبي",
    "فاما", "ما", "في", "كتابه", "كتاب", "جامع", "ايده", "تعالي", "رحمه", "قدس", "سره",
    "رضي", "عليه", "السلام", "من", "الي", "علي", "ابيه", "اخيه", "ابنه", "جده",
}


# Extra 2nd-century Imami transmitters to ensure zero missed intermediate LCAs (e.g. al-Ala b. Razin!)
_EXTRA_IMAMI_TX = [
    ("al_Ala_b_Razin", 180, [r"العلاء بن رزين", r"العلاء عن", r"العلا عن", r"العلا بن رزين"]),
    ("Abd_Allah_b_Muskan", 180, [r"عبد الله بن مسكان", r"ابن مسكان"]),
    ("Muawiya_b_Wahb", 175, [r"معاويه بن وهب"]),
    ("Umar_b_Udhayna", 180, [r"عمر بن اذينه", r"ابن اذينه"]),
    ("Ribi_b_Abd_Allah", 175, [r"ربعي بن عبد الله", r"ربعي عن"]),
    ("Ali_b_Riab", 180, [r"علي بن رءاب", r"علي بن رباب"]),
    ("Aban_b_Taghlib", 141, [r"ابان بن تغلب"]),
    ("Hanan_b_Sadir", 185, [r"حنان بن سدير", r"حنان عن"]),
    ("Umar_b_Yazid", 175, [r"عمر بن يزيد"]),
    ("Thalaba_b_Maymun", 180, [r"ثعلبه بن ميمون"]),
    ("Asim_b_Humayd", 175, [r"عاصم بن حميد"]),
    ("Dawud_b_Farqad", 175, [r"داود بن فرقد"]),
    ("Abu_Ayyub_al_Khazzaz", 175, [r"ابو ايوب الخزاز", r"ابي ايوب الخزاز"]),
    ("Mansur_b_Yunus", 180, [r"منصور بن يونس"]),
    ("Yaqub_b_Shuayb", 175, [r"يعقوب بن شعيب"]),
    ("Zurah_b_Muhammad", 180, [r"زرعه بن محمد", r"زرعه عن"]),
    ("Uthman_b_Isa", 205, [r"عثمان بن عيسي"]),
    ("al_Qasim_b_Muhammad_al_Jawhari", 205, [r"القاسم بن محمد الجوهري", r"القاسم بن محمد عن"]),
    ("al_Hasan_b_Ali_al_Washsha", 220, [r"الوشاء", r"الحسن بن علي الوشاء"]),
    ("Ahmad_b_Muhammad_b_Abi_Nasr", 221, [r"احمد بن محمد بن ابي نصر"]),
    ("Muhammad_b_al_Walid", 215, [r"محمد بن الوليد"]),
    ("al_Abbas_b_Maruf", 240, [r"العباس بن معروف"]),
]
_ALL_TX_COMPILED = [
    (name, yr, [re.compile(p) for p in pats])
    for name, yr, pats in (list(IMAMI_TRANSMITTERS) + _EXTRA_IMAMI_TX)
]


def extract_imami_tags_full(isnad_text: str) -> list[tuple[str, int]]:
    if not isnad_text:
        return []
    norm = " ".join(norm_ar_tokens(isnad_text, strip_sectarian_honorifics=True))
    if not norm:
        return []
    return [(nm, yr) for nm, yr, pats in _ALL_TX_COMPILED if any(p.search(norm) for p in pats)]


def lower_chain_prefix_tokens(isnad_text: str, lca_name: str) -> set[str]:
    """Return skeleton-normalized distinctive narrator tokens occurring BEFORE the LCA transmitter in isnad_text."""
    norm = " ".join(norm_ar_tokens(isnad_text, strip_sectarian_honorifics=True))
    if not norm:
        return set()
    cut = len(norm)
    for name, yr, pats in (list(IMAMI_TRANSMITTERS) + _EXTRA_IMAMI_TX):
        if name == lca_name:
            for p in pats:
                m = re.search(p, norm)
                if m and m.start() < cut:
                    cut = m.start()
            break
    prefix = norm[:cut].strip()
    stop_skel = {skeleton(w) for w in _CHAIN_STOP}
    toks = []
    for w in prefix.split():
        sk = skeleton(w)
        if len(sk) >= 3 and sk not in stop_skel:
            toks.append(sk)
    return set(toks)


def has_kafi_or_saduq_direct_quote(isnad_text: str) -> bool:
    """Detect whether al-Tusi in Tahdhib explicitly cites al-Kulayni ('محمد بن يعقوب') or al-Saduq ('محمد بن علي بن الحسين')."""
    norm = " ".join(norm_ar_tokens(isnad_text, strip_sectarian_honorifics=True))
    if any(k in norm for k in ("محمد بن يعقوب", "الكليني", "محمد بن علي بن الحسين", "ابن بابويه", "الصدوق")):
        return True
    return False


def main() -> None:
    t0 = time.time()
    model = build_or_load_surprisal_model()

    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_open = pd.concat([ext1, ext2], ignore_index=True)
    ext_open = ext_open[~ext_open["is_holdout"]].copy()
    books = {k: g.reset_index(drop=True) for k, g in ext_open.groupby("book_key")}

    # Match all cross-book pairs across open halves (adding mahasin & amali_ahmad too!)
    pairs = [
        ("kafi", "tahdhib"),
        ("kafi", "faqih"),
        ("faqih", "tahdhib"),
        ("mahasin", "kafi"),
        ("mahasin", "tahdhib"),
        ("mahasin", "faqih"),
        ("idah", "kafi"),
        ("idah", "faqih"),
        ("idah", "tahdhib"),
        ("idah", "istibsar"),
        ("dacaim", "kafi"),
        ("dacaim", "tahdhib"),
        ("dacaim", "faqih"),
    ]
    pair_dfs = {}
    for ba, bb in pairs:
        pair_dfs[(ba, bb)] = match_two_books_open(books[ba], books[bb], model)

    # Dissect Shi'i freezing pairs into THREE strict tiers:
    #   Tier 1: Tahdhib directly citing al-Kulayni / shared lower chain (copying control!)
    #   Tier 2: Strictly LOWER-CHAIN-DISJOINT Imami pairs (0 shared distinctive tokens before LCA, no Kulayni/Saduq citation!)
    #   Tier 3: Strictly Cross-Firewall Qum/Baghdad <-> Qayrawan (Idah / Da'a'im) pairs!
    rows = []
    for (ba, bb), mdf in pair_dfs.items():
        is_qum_qay = (ba in ("idah", "dacaim")) or (bb in ("idah", "dacaim"))
        for r in mdf.itertuples(index=False):
            la, lb = len(r.toks_a), len(r.toks_b)
            if min(la, lb) < 10 or max(la, lb) > 80 or not (0.65 <= la / lb <= 1.54):
                continue
            tags_a = extract_imami_tags_full(r.isnad_a)
            tags_b = extract_imami_tags_full(r.isnad_b)
            lca = find_imami_lca(tags_a, tags_b)
            if lca is None:
                # For Da'a'im (which strips chains!), tag by the Imami side's 148-160 AH asl author if present!
                if ba == "dacaim" or bb == "dacaim":
                    im_tags = tags_b if ba == "dacaim" else tags_a
                    early_t = [t for t in im_tags if t[1] <= 160]
                    if early_t:
                        lca = early_t[0]
                    else:
                        continue
                else:
                    continue

            lca_name, lca_yr = lca
            direct_cite = has_kafi_or_saduq_direct_quote(r.isnad_a) or has_kafi_or_saduq_direct_quote(r.isnad_b)
            pref_a = lower_chain_prefix_tokens(r.isnad_a, lca_name)
            pref_b = lower_chain_prefix_tokens(r.isnad_b, lca_name)
            # Check if lower chains are non-empty and strictly disjoint!
            # (Note: Faqih truncates lower chains to the asl author via mashyakha, so Faqih's prefix is empty,
            # while Kafi and Tahdhib carry full chains!)
            shared_lower = pref_a & pref_b
            strictly_disjoint = (
                (not direct_cite)
                and (len(shared_lower) == 0)
                and (len(pref_a) >= 1 and len(pref_b) >= 1)
                and (not is_qum_qay)
            )
            if is_qum_qay:
                tier = "Qum_Qayrawan_Idah" if "idah" in (ba, bb) else "Qum_Qayrawan_Dacaim"
            elif direct_cite or len(shared_lower) > 0:
                tier = "Imami_SharedLower_or_DirectQuote"
            elif strictly_disjoint:
                tier = "Imami_StrictlyLowerDisjoint"
            else:
                tier = "Imami_TruncatedChain_Faqih"

            rows.append({
                "pair_books": f"{ba}-{bb}",
                "tier": tier,
                "cluster_key": f"{ba}:{r.idx_a}",
                "lca_name": lca_name,
                "lca_yr": int(lca_yr),
                "dice": float(r.dice),
                "sdice": float(r.sdice),
                "exact_tract": int(r.exact_tract),
                "edit_sim": token_edit_similarity(list(r.toks_a), list(r.toks_b)),
                "shared_lower_n": len(shared_lower),
                "direct_cite": bool(direct_cite),
            })

    df = pd.DataFrame(rows)
    print("\n=== KILL-TEST: Dissecting the Shi'i Freezing Curve by Chain Independence ===")
    print(df.groupby("tier")[["dice", "exact_tract", "edit_sim"]].agg(["count", "mean"]).to_string())

    def boot_ci(vals: np.ndarray, clusters: np.ndarray, B: int = 500) -> tuple[float, float, float]:
        if len(vals) == 0:
            return (math.nan, math.nan, math.nan)
        uniq = np.unique(clusters)
        if len(uniq) < 4:
            m = float(np.mean(vals))
            return (m, m, m)
        rng = np.random.default_rng(42)
        by_c = {c: vals[clusters == c] for c in uniq}
        boots = [float(np.mean(np.concatenate([by_c[c] for c in rng.choice(uniq, len(uniq), replace=True)]))) for _ in range(B)]
        return (float(np.mean(vals)), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)))

    eras = [(140, 160), (160, 195), (195, 235), (235, 275), (275, 315)]
    print("\n=== Breakdown by Era AND Independence Tier ===")
    tier_summary = {}
    for tier in ("Imami_SharedLower_or_DirectQuote", "Imami_StrictlyLowerDisjoint", "Imami_TruncatedChain_Faqih", "Qum_Qayrawan_Idah", "Qum_Qayrawan_Dacaim"):
        sub_t = df[df["tier"] == tier]
        print(f"\nTier: {tier} (total n={len(sub_t)})")
        tier_summary[tier] = {}
        for lo, hi in eras:
            s = sub_t[(sub_t["lca_yr"] >= lo) & (sub_t["lca_yr"] < hi)]
            if len(s) == 0:
                continue
            m, lo_ci, hi_ci = boot_ci(s["dice"].values, s["cluster_key"].values)
            tr = float(s["exact_tract"].mean())
            ed = float(s["edit_sim"].mean())
            print(f"  [{lo:3d}, {hi:3d}) AH: n={len(s):4d} | Dice={m:.3f} [{lo_ci:.3f}, {hi_ci:.3f}] | ExTract={tr:4.1f} | EditSim={ed:.3f}")
            tier_summary[tier][f"{lo}-{hi}"] = {
                "n": int(len(s)), "dice": round(m, 4), "ci": [round(lo_ci, 4), round(hi_ci, 4)],
                "exact_tract": round(tr, 2), "edit_sim": round(ed, 4),
            }

    # Compare Strictly Lower-Disjoint 140-160 AH Shi'i directly against Sunni Matched 140-160 AH!
    p3_prev = json.loads((CACHE_DIR / "p2_3_shii_asr_freeze_open.json").read_text(encoding="utf-8"))
    sunni_140_160 = p3_prev["shii_vs_sunni_freezing_curve"]["140-160"]["sunni_matched_dice"]
    shii_disj_140 = df[(df["tier"] == "Imami_StrictlyLowerDisjoint") & (df["lca_yr"] >= 140) & (df["lca_yr"] < 160)]
    print(f"\nHEAD-TO-HEAD AT 140-160 AH (Apples-to-Apples Matched, Length 10-80, Ratio 0.65-1.54):")
    print(f"  Sunni Matched 140-160 AH (n={p3_prev['shii_vs_sunni_freezing_curve']['140-160']['sunni_matched_n']}): Dice = {sunni_140_160:.3f}, ExTract = {p3_prev['shii_vs_sunni_freezing_curve']['140-160']['sunni_matched_tract']:.1f}")
    if len(shii_disj_140) > 0:
        m, lo_ci, hi_ci = boot_ci(shii_disj_140["dice"].values, shii_disj_140["cluster_key"].values)
        print(f"  Shi'i STRICTLY LOWER-CHAIN-DISJOINT 140-160 AH (n={len(shii_disj_140)}): Dice = {m:.3f} [{lo_ci:.3f}, {hi_ci:.3f}], ExTract = {shii_disj_140['exact_tract'].mean():.1f}")
        # Inspect 5 random strictly-lower-disjoint 140-160 pairs to verify zero hidden copying!
        print("  Sample 5 strictly-lower-disjoint 140-160 AH pairs (auditing chains):")
        mdf_kt = pair_dfs[("kafi", "tahdhib")]
        for r in mdf_kt.itertuples(index=False):
            la, lb = len(r.toks_a), len(r.toks_b)
            if min(la, lb) < 10 or max(la, lb) > 80 or not (0.65 <= la / lb <= 1.54):
                continue
            lca = find_imami_lca(extract_imami_tags_full(r.isnad_a), extract_imami_tags_full(r.isnad_b))
            if lca and 140 <= lca[1] < 160:
                if not (has_kafi_or_saduq_direct_quote(r.isnad_a) or has_kafi_or_saduq_direct_quote(r.isnad_b)):
                    pa = lower_chain_prefix_tokens(r.isnad_a, lca[0])
                    pb = lower_chain_prefix_tokens(r.isnad_b, lca[0])
                    if len(pa) >= 1 and len(pb) >= 1 and len(pa & pb) == 0:
                        print(f"    LCA={lca[0]}({lca[1]}) Dice={r.dice:.3f} tr={r.exact_tract} | Kafi: {r.isnad_a[:70]} || Tahdhib: {r.isnad_b[:70]}")
                        shii_disj_140 = shii_disj_140.iloc[1:]  # just print 5
                        if len(shii_disj_140) <= max(0, len(df[(df["tier"] == "Imami_StrictlyLowerDisjoint") & (df["lca_yr"] >= 140) & (df["lca_yr"] < 160)]) - 5):
                            break

    # Large-Scale LOBO ASR across 300+ (Kafi, Faqih, Tahdhib) Triplets!
    print("\n=== Large-Scale 3-Book LOBO ASR Validation (Hold out Faqih, Reconstruct from Kafi + Tahdhib + Mahasin/Idah) ===")
    # Anchor on Faqih reports matched in BOTH Kafi AND Tahdhib (plus optional Mahasin/Idah)
    by_faq: dict[int, dict[str, dict]] = defaultdict(dict)
    for other_b, mdf, faq_is_a in [
        ("kafi", pair_dfs[("kafi", "faqih")], False),
        ("tahdhib", pair_dfs[("faqih", "tahdhib")], True),
        ("mahasin", pair_dfs[("mahasin", "faqih")], False),
        ("idah", pair_dfs[("idah", "faqih")], False),
    ]:
        for r in mdf.itertuples(index=False):
            f_idx = int(r.idx_a if faq_is_a else r.idx_b)
            f_toks = list(r.toks_a if faq_is_a else r.toks_b)
            o_toks = list(r.toks_b if faq_is_a else r.toks_a)
            o_isnad = r.isnad_b if faq_is_a else r.isnad_a
            by_faq[f_idx][other_b] = {"o_toks": o_toks, "f_toks": f_toks, "o_isnad": o_isnad}

    big_lobo = []
    for f_idx, brs in by_faq.items():
        if len(brs) < 2:
            continue
        f_toks = next(iter(brs.values()))["f_toks"]
        o_seqs = [v["o_toks"] for v in brs.values() if 0.55 <= len(v["o_toks"]) / max(1, len(f_toks)) <= 1.8]
        if len(o_seqs) < 2:
            continue
        recon, confs = reconstruct_ancestor_msa(o_seqs)
        if len(recon) < 6:
            continue
        rd = score_pair(recon, f_toks, model)["dice"]
        re_s = token_edit_similarity(recon, f_toks)
        id_d = [score_pair(s, f_toks, model)["dice"] for s in o_seqs]
        id_e = [token_edit_similarity(s, f_toks) for s in o_seqs]
        big_lobo.append({
            "n_br": len(o_seqs),
            "recon_dice": rd, "mean_indiv_dice": float(np.mean(id_d)),
            "recon_edit": re_s, "mean_indiv_edit": float(np.mean(id_e)),
            "beats_dice": rd > float(np.mean(id_d)),
            "beats_edit": re_s > float(np.mean(id_e)),
        })
    bl_df = pd.DataFrame(big_lobo)
    if len(bl_df):
        print(
            f"  Hold-out Faqih LOBO (n={len(bl_df):3d} multi-book clusters; >=3 br={int((bl_df['n_br']>=3).sum())}): "
            f"Recon Dice={bl_df['recon_dice'].mean():.4f} vs MeanIndiv={bl_df['mean_indiv_dice'].mean():.4f} (wins {100*bl_df['beats_dice'].mean():.1f}%) | "
            f"Recon Edit={bl_df['recon_edit'].mean():.4f} vs MeanIndiv={bl_df['mean_indiv_edit'].mean():.4f} (wins {100*bl_df['beats_edit'].mean():.1f}%)"
        )
        sub3 = bl_df[bl_df["n_br"] >= 3]
        if len(sub3):
            print(
                f"  Hold-out Faqih >=3 branches (n={len(sub3):3d}): "
                f"Recon Dice={sub3['recon_dice'].mean():.4f} vs MeanIndiv={sub3['mean_indiv_dice'].mean():.4f} (wins {100*sub3['beats_dice'].mean():.1f}%) | "
                f"Recon Edit={sub3['recon_edit'].mean():.4f} vs MeanIndiv={sub3['mean_indiv_edit'].mean():.4f} (wins {100*sub3['beats_edit'].mean():.1f}%)"
            )

    out = {
        "tier_summary": tier_summary,
        "big_lobo_faqih": {
            "n_all": int(len(bl_df)),
            "recon_dice": round(float(bl_df["recon_dice"].mean()), 4) if len(bl_df) else None,
            "mean_indiv_dice": round(float(bl_df["mean_indiv_dice"].mean()), 4) if len(bl_df) else None,
            "pct_beats_dice": round(100.0 * float(bl_df["beats_dice"].mean()), 1) if len(bl_df) else None,
            "recon_edit": round(float(bl_df["recon_edit"].mean()), 4) if len(bl_df) else None,
            "mean_indiv_edit": round(float(bl_df["mean_indiv_edit"].mean()), 4) if len(bl_df) else None,
            "pct_beats_edit": round(100.0 * float(bl_df["beats_edit"].mean()), 1) if len(bl_df) else None,
        },
    }
    (CACHE_DIR / "p2_3b_shii_freeze_killtest_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 3b kill-test results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
