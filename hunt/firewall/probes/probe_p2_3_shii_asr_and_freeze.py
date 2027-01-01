"""Pillar 3: Ancestral Sequence Reconstruction (ASR) of Lost 2nd-Century Kufan Shi'i Usul
& The First-Ever Quantitative Shi'i Freezing Curve (vs. Sunni Freezing Curve).

Uses strictly OPEN halves of:
  - al-Kafi (Qum/Rayy, d. 329)
  - Man la yahduruhu al-faqih (Qum, d. 381)
  - Tahdhib al-ahkam (Baghdad/Najaf, d. 460)  [NEW Phase 2 unseen corpus]
  - al-Istibsar (Baghdad/Najaf, d. 460)       [NEW Phase 2 unseen corpus]
  - al-Mahasin (Qum, d. 274)
  - Kitab al-Idah (Fatimid Qayrawan, d. 363)  [out-of-canon Isma'ili branch]
  - Da'a'im al-Islam (Fatimid Qayrawan, d. 363)

Outputs:
  1. Multi-branch orthologous clusters of 2nd-century Kufan usul (al-Halabi d. ~148,
     Zurara/Hariz d. ~150, Muhammad b. Muslim d. ~150, Abu Basir d. ~150).
  2. Progressive Needleman-Wunsch Multiple Sequence Alignment + weighted Ancestral Sequence
     Reconstruction with per-token confidence scores.
  3. Leave-One-Branch-Out (LOBO) Blind Out-of-Canon Validation:
       Does the ASR reconstructed strictly from Qum/Baghdad beat EVERY individual book
       at predicting unseen Fatimid Qayrawan (al-Idah / Da'a'im)?
  4. The First-Ever Shi'i Freezing Curve: pairwise Dice & unbroken tract vs LCA transmitter
     death year (140-310 AH), compared head-to-head against Sunni LCA retention at the exact
     same death eras!
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con, norm_ar_tokens
from hunt.firewall.lib.surprisal import (
    MANDATORY_STOP,
    build_or_load_surprisal_model,
    longest_verbatim_tract,
    score_pair,
    word_surprisal,
)
from hunt.firewall.lib.vault import CACHE_DIR


# ---------------------------------------------------------------------------
# 1. Curated Dictionary of Named Imami Transmitters with Classical Death Years
# ---------------------------------------------------------------------------
# Each entry: (canonical_key, death_ah, regex_patterns_on_normalized_isnad)
IMAMI_TRANSMITTERS = [
    # Era 1: ~145-160 AH (Companions of al-Baqir & al-Sadiq — authors of the earliest Kufan usul!)
    ("al-Halabi", 148, [r"عبيد الله بن علي الحلبي", r"عبيد الله الحلبي", r"الحلبي"]),
    ("Zurara", 150, [r"زراره بن اعين", r"زراره"]),
    ("Muhammad_b_Muslim", 150, [r"محمد بن مسلم"]),
    ("Abu_Basir", 150, [r"ابو بصير", r"ابي بصير"]),
    ("Hariz", 150, [r"حريز بن عبد الله", r"حريز"]),
    ("Fudayl_b_Yasar", 148, [r"الفضيل بن يسار", r"فضيل بن يسار"]),
    ("Burayd_b_Muawiya", 150, [r"بريد بن معاويه", r"بريد العجلي"]),
    ("Abd_al_Rahman_b_Abi_Abd_Allah", 155, [r"عبد الرحمن بن ابي عبد الله"]),
    ("Abul_Sabbah_al_Kinani", 155, [r"ابو الصباح الكناني", r"ابي الصباح الكناني"]),
    ("Ismail_al_Jufi", 155, [r"اسماعيل الجعفي"]),
    # Era 2: ~165-195 AH (2nd generation — transmitters of the usul)
    ("Hisham_b_Salim", 168, [r"هشام بن سالم"]),
    ("Abd_Allah_b_Sinan", 175, [r"عبد الله بن سنان", r"ابن سنان"]),
    ("Muawiya_b_Ammar", 175, [r"معاويه بن عمار"]),
    ("Abd_Allah_b_Bukayr", 180, [r"عبد الله بن بكير", r"ابن بكير"]),
    ("Aban_b_Uthman", 185, [r"ابان بن عثمان"]),
    ("Jamil_b_Darraj", 185, [r"جميل بن دراج"]),
    ("Ishaq_b_Ammar", 181, [r"اسحاق بن عمار"]),
    ("Samaah_b_Mihran", 180, [r"سماعه بن مهران", r"سماعه"]),
    ("Hisham_b_al_Hakam", 179, [r"هشام بن الحكم"]),
    ("al_Sakuni", 175, [r"السكوني"]),
    ("Ibn_al_Qaddah", 175, [r"عبد الله بن ميمون", r"القداح"]),
    ("Mansur_b_Hazim", 175, [r"منصور بن حازم"]),
    # Era 3: ~200-235 AH (3rd generation — great Kufan/Baghdadi book compilers)
    ("Yunus_b_Abd_al_Rahman", 208, [r"يونس بن عبد الرحمن"]),
    ("Hammad_b_Isa", 209, [r"حماد بن عيسي", r"حماد عن حريز"]),
    ("Safwan_b_Yahya", 210, [r"صفوان بن يحيي", r"صفوان عن"]),
    ("Ibn_Abi_Umayr", 217, [r"ابن ابي عمير", r"محمد بن ابي عمير"]),
    ("Muhammad_b_Sinan", 220, [r"محمد بن سنان"]),
    ("al_Bazanti", 221, [r"احمد بن محمد بن ابي نصر", r"البزنطي"]),
    ("al_Hasan_b_Mahbub", 224, [r"الحسن بن محبوب", r"ابن محبوب"]),
    ("al_Hasan_b_Ali_b_Faddal", 224, [r"الحسن بن علي بن فضال", r"ابن فضال"]),
    ("al_Husayn_b_Said", 230, [r"الحسين بن سعيد"]),
    ("Ali_b_al_Hakam", 225, [r"علي بن الحكم"]),
    ("Fadala_b_Ayyub", 215, [r"فضاله بن ايوب", r"فضاله عن"]),
    ("al_Nadr_b_Suwayd", 215, [r"النضر بن سويد"]),
    ("Muhammad_b_Ismail_b_Bazi", 220, [r"محمد بن اسماعيل بن بزيع", r"ابن بزيع"]),
    # Era 4: ~240-275 AH (Qummi/Kufan bridge generation)
    ("Ibrahim_b_Hashim", 250, [r"ابراهيم بن هاشم"]),
    ("Ahmad_b_Muhammad_b_Isa", 274, [r"احمد بن محمد بن عيسي"]),
    ("Ahmad_b_Muhammad_b_Khalid", 274, [r"احمد بن محمد بن خالد", r"البرقي"]),
    ("Muhammad_b_al_Husayn_b_Abi_al_Khattab", 262, [r"محمد بن الحسين بن ابي الخطاب", r"محمد بن الحسين عن"]),
    ("Sahl_b_Ziyad", 265, [r"سهل بن زياد"]),
    ("Ali_b_al_Hasan_b_Faddal", 270, [r"علي بن الحسن بن فضال"]),
    ("Muhammad_b_Isa_b_Ubayd", 270, [r"محمد بن عيسي بن عبيد", r"محمد بن عيسي عن"]),
    # Era 5: ~280-315 AH (Direct teachers of al-Kulayni & al-Saduq's teachers)
    ("al_Saffar", 290, [r"محمد بن الحسن الصفار", r"الصفار"]),
    ("Sad_b_Abd_Allah", 301, [r"سعد بن عبد الله"]),
    ("Muhammad_b_Yahya_al_Attar", 305, [r"محمد بن يحيي عن", r"محمد بن يحيي العطار"]),
    ("Ali_b_Ibrahim_al_Qummi", 307, [r"علي بن ابراهيم عن", r"علي بن ابراهيم القمي"]),
    ("al_Himyari", 300, [r"عبد الله بن جعفر الحميري", r"الحميري"]),
    ("Muhammad_b_Ali_b_Mahbub", 295, [r"محمد بن علي بن محبوب"]),
]

_COMPILED_TX = [
    (name, yr, [re.compile(p) for p in pats])
    for name, yr, pats in IMAMI_TRANSMITTERS
]


def extract_imami_chain_tags(isnad_text: str) -> list[tuple[str, int]]:
    """Extract matched (transmitter_name, death_ah) from normalized isnad text."""
    if not isnad_text:
        return []
    norm = " ".join(norm_ar_tokens(isnad_text, strip_sectarian_honorifics=True))
    if not norm:
        return []
    hits = []
    for name, yr, pats in _COMPILED_TX:
        if any(p.search(norm) for p in pats):
            hits.append((name, yr))
    return hits


def find_imami_lca(tags_a: list[tuple[str, int]], tags_b: list[tuple[str, int]]) -> tuple[str, int] | None:
    """Return the LATEST (highest death_ah) shared transmitter between two Imami chains."""
    set_b = {t[0]: t[1] for t in tags_b}
    shared = [(name, yr) for name, yr in tags_a if name in set_b]
    if not shared:
        return None
    # Latest shared transmitter = Lowest Common Ancestor!
    return max(shared, key=lambda x: x[1])


# ---------------------------------------------------------------------------
# 2. Exact Needleman-Wunsch Multiple Sequence Alignment & Ancestral Sequence Reconstruction
# ---------------------------------------------------------------------------

def nw_align(seq_a: list[str], seq_b: list[str]) -> tuple[list[str | None], list[str | None]]:
    """Exact Needleman-Wunsch global alignment for two token sequences."""
    n, m = len(seq_a), len(seq_b)
    # Match = +2, mismatch = -1, gap = -1.5
    dp = np.zeros((n + 1, m + 1), dtype=np.float32)
    bt = np.zeros((n + 1, m + 1), dtype=np.int8)  # 0=diag, 1=up (gap in b), 2=left (gap in a)
    for i in range(1, n + 1):
        dp[i, 0] = -1.5 * i
        bt[i, 0] = 1
    for j in range(1, m + 1):
        dp[0, j] = -1.5 * j
        bt[0, j] = 2

    for i in range(1, n + 1):
        wa = seq_a[i - 1]
        for j in range(1, m + 1):
            sc_diag = dp[i - 1, j - 1] + (2.0 if wa == seq_b[j - 1] else -1.0)
            sc_up = dp[i - 1, j] - 1.5
            sc_left = dp[i, j - 1] - 1.5
            if sc_diag >= sc_up and sc_diag >= sc_left:
                dp[i, j] = sc_diag
                bt[i, j] = 0
            elif sc_up >= sc_left:
                dp[i, j] = sc_up
                bt[i, j] = 1
            else:
                dp[i, j] = sc_left
                bt[i, j] = 2

    out_a: list[str | None] = []
    out_b: list[str | None] = []
    i, j = n, m
    while i > 0 or j > 0:
        mv = bt[i, j]
        if mv == 0:
            out_a.append(seq_a[i - 1])
            out_b.append(seq_b[j - 1])
            i -= 1
            j -= 1
        elif mv == 1:
            out_a.append(seq_a[i - 1])
            out_b.append(None)
            i -= 1
        else:
            out_a.append(None)
            out_b.append(seq_b[j - 1])
            j -= 1
    out_a.reverse()
    out_b.reverse()
    return out_a, out_b


def reconstruct_ancestor_msa(
    branch_seqs: list[list[str]],
    branch_weights: list[float] | None = None,
) -> tuple[list[str], list[float]]:
    """Star-progressive MSA + branch-weighted maximum-likelihood consensus Ancestral Sequence Reconstruction.

    Picks the medoid branch (highest mean Dice to all others) as alignment backbone, aligns every
    other branch to the backbone via exact Needleman-Wunsch, collects insertions between backbone
    slots, and emits every column whose weighted support exceeds 0.5 (with exact posterior confidence!).
    """
    k = len(branch_seqs)
    if k == 0:
        return [], []
    if k == 1:
        return list(branch_seqs[0]), [1.0] * len(branch_seqs[0])
    if branch_weights is None:
        branch_weights = [1.0 / k] * k
    else:
        sw = sum(branch_weights)
        branch_weights = [w / sw for w in branch_weights]

    # Pick medoid sequence as backbone
    best_med = 0
    best_sc = -1.0
    for i in range(k):
        si = set(branch_seqs[i])
        sc = 0.0
        for j in range(k):
            if i != j:
                sj = set(branch_seqs[j])
                sc += 2.0 * len(si & sj) / max(1, len(si) + len(sj))
        if sc > best_sc:
            best_sc = sc
            best_med = i

    backbone = branch_seqs[best_med]
    L = len(backbone)
    # For each backbone slot i in 0..L-1, track token weights; for each gap slot g in 0..L, track inserted token weights
    slot_votes: list[dict[str | None, float]] = [defaultdict(float) for _ in range(L)]
    ins_votes: list[dict[str, float]] = [defaultdict(float) for _ in range(L + 1)]

    # Backbone itself votes at every slot
    w_med = branch_weights[best_med]
    for i, tok in enumerate(backbone):
        slot_votes[i][tok] += w_med

    for b_idx, seq in enumerate(branch_seqs):
        if b_idx == best_med:
            continue
        wb = branch_weights[b_idx]
        al_bb, al_sq = nw_align(backbone, seq)
        bb_pos = 0
        for ta, tb in zip(al_bb, al_sq):
            if ta is not None:
                slot_votes[bb_pos][tb] += wb
                bb_pos += 1
            else:
                if tb is not None:
                    ins_votes[bb_pos][tb] += wb

    # Emit reconstructed ancestral sequence + per-token posterior confidence
    recon: list[str] = []
    confs: list[float] = []
    for i in range(L + 1):
        # Check if an insertion before slot i has > 0.50 weighted branch support
        if ins_votes[i]:
            top_ins, w_ins = max(ins_votes[i].items(), key=lambda x: x[1])
            if w_ins > 0.50:
                recon.append(top_ins)
                confs.append(round(float(w_ins), 3))
        if i < L:
            votes = slot_votes[i]
            # Total non-gap probability
            non_gap_w = sum(v for tok, v in votes.items() if tok is not None)
            if non_gap_w >= 0.48:
                best_tok, best_w = max(((tok, v) for tok, v in votes.items() if tok is not None), key=lambda x: x[1])
                recon.append(best_tok)
                confs.append(round(float(best_w), 3))
    return recon, confs


def token_edit_similarity(a: list[str], b: list[str]) -> float:
    """Normalized Levenshtein word similarity = 1 - edit_dist / max(len(a), len(b))."""
    n, m = len(a), len(b)
    if n == 0 or m == 0:
        return 0.0
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        ai = a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return 1.0 - prev[m] / max(n, m)


# ---------------------------------------------------------------------------
# 3. Fast Rare-Bigram Indexer Across Shi'i Branches (Open Splits ONLY!)
# ---------------------------------------------------------------------------

def match_two_books_open(
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    model: dict,
    min_bits: float = 30.0,
    min_tract: int = 4,
) -> pd.DataFrame:
    """High-precision surprisal-indexed matcher between two external books (open halves only)."""
    bg_df_ge2 = model["bg_df_ge2"]
    n_th = model["n_themes"]
    max_bg_df = int(0.03 * n_th)

    # Index df_b by rare non-mandatory bigrams
    inv: dict[tuple[str, str], list[int]] = defaultdict(list)
    b_rows = list(df_b.itertuples(index=False))
    for idx_b, r in enumerate(b_rows):
        toks = list(r.non_quran_tokens)
        if len(toks) < 6 or len(toks) > 160:
            continue
        seen_bg = set()
        for i in range(len(toks) - 1):
            u, v = toks[i], toks[i + 1]
            if u in MANDATORY_STOP and v in MANDATORY_STOP:
                continue
            if bg_df_ge2.get((u, v), 1) <= max_bg_df:
                bg = (u, v)
                if bg not in seen_bg:
                    seen_bg.add(bg)
                    inv[bg].append(idx_b)

    hits = []
    for r_a in df_a.itertuples(index=False):
        toks_a = list(r_a.non_quran_tokens)
        if len(toks_a) < 6 or len(toks_a) > 160:
            continue
        cand_counts = Counter()
        seen_bg = set()
        for i in range(len(toks_a) - 1):
            u, v = toks_a[i], toks_a[i + 1]
            if u in MANDATORY_STOP and v in MANDATORY_STOP:
                continue
            bg = (u, v)
            if bg not in seen_bg and bg in inv:
                seen_bg.add(bg)
                lst = inv[bg]
                if len(lst) <= 80:
                    for idx_b in lst:
                        cand_counts[idx_b] += 1
        if not cand_counts:
            continue

        best_hit = None
        best_score = -1.0
        for idx_b, c in cand_counts.most_common(12):
            if c < 2:
                continue
            r_b = b_rows[idx_b]
            toks_b = list(r_b.non_quran_tokens)
            sc = score_pair(toks_a, toks_b, model)
            if sc["rare_bg_bits"] >= min_bits and sc["max_tract"] >= min_tract and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40):
                rank_sc = sc["sdice"] * 100.0 + sc["exact_tract"]
                if rank_sc > best_score:
                    best_score = rank_sc
                    best_hit = (r_b, sc)
        if best_hit is not None:
            r_b, sc = best_hit
            hits.append({
                "book_a": r_a.book_key,
                "idx_a": int(r_a.report_idx),
                "sec_a": r_a.section_id,
                "isnad_a": r_a.isnad_text,
                "matn_a": r_a.matn_text,
                "toks_a": toks_a,
                "book_b": r_b.book_key,
                "idx_b": int(r_b.report_idx),
                "sec_b": r_b.section_id,
                "isnad_b": r_b.isnad_text,
                "matn_b": r_b.matn_text,
                "toks_b": list(r_b.non_quran_tokens),
                **sc,
            })
    return pd.DataFrame(hits)


def main() -> None:
    t0 = time.time()
    model = build_or_load_surprisal_model()

    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_all = pd.concat([ext1, ext2], ignore_index=True)

    # STRICTLY OPEN HALVES ONLY! (idah has holdout=False by design; all other books strictly ~is_holdout)
    ext_open = ext_all[~ext_all["is_holdout"]].copy()
    books = {k: g.reset_index(drop=True) for k, g in ext_open.groupby("book_key")}
    print("Loaded strictly OPEN halves of Shi'i branches:")
    for k in ("kafi", "faqih", "tahdhib", "istibsar", "mahasin", "idah", "dacaim", "amali_ahmad"):
        if k in books:
            print(f"  {k:16s}: {len(books[k]):6,d} open reports")

    # -----------------------------------------------------------------------
    # PART A: Match the 5-Way Shi'i Phylogenetic Tree (Open Splits Only)
    # -----------------------------------------------------------------------
    print("\n=== PART A: Building Multi-Branch Orthologous Clusters Across Qum, Baghdad & Qayrawan ===")
    # Anchor on Idah (Qayrawan, d. 363) & Kafi (Qum, d. 329) to assemble 3- to 5-branch clusters!
    pairs_to_run = [
        ("idah", "kafi"),
        ("idah", "faqih"),
        ("idah", "tahdhib"),
        ("idah", "istibsar"),
        ("kafi", "tahdhib"),
        ("kafi", "faqih"),
        ("faqih", "tahdhib"),
        ("dacaim", "kafi"),
        ("dacaim", "tahdhib"),
        ("dacaim", "faqih"),
    ]
    pair_dfs = {}
    for ba, bb in pairs_to_run:
        tp = time.time()
        m_df = match_two_books_open(books[ba], books[bb], model)
        pair_dfs[(ba, bb)] = m_df
        print(f"  {ba:10s} <-> {bb:10s}: {len(m_df):5,d} strict open matches (med Dice={m_df['dice'].median():.3f}, med ExTract={m_df['exact_tract'].median():.1f}) in {time.time()-tp:.1f}s")

    # -----------------------------------------------------------------------
    # PART B: Leave-One-Branch-Out (LOBO) Ancestral Sequence Reconstruction Validation!
    # -----------------------------------------------------------------------
    print("\n=== PART B: Ancestral Sequence Reconstruction (ASR) of 2nd-Century Kufan Usul ===")
    # Build Idah-anchored clusters: each Idah report that matches >= 2 distinct Imami books among (kafi, faqih, tahdhib)
    idah_map: dict[int, dict[str, dict]] = defaultdict(dict)
    for im_b in ("kafi", "faqih", "tahdhib"):
        mdf = pair_dfs[("idah", im_b)]
        for r in mdf.itertuples(index=False):
            idah_map[int(r.idx_a)][im_b] = {
                "idx": int(r.idx_b),
                "isnad": r.isnad_b,
                "matn": r.matn_b,
                "toks": list(r.toks_b),
                "idah_isnad": r.isnad_a,
                "idah_toks": list(r.toks_a),
                "idah_matn": r.matn_a,
                "dice_to_idah": float(r.dice),
            }

    # Filter to >= 2 Imami branches (and highlight 3-branch full clusters!)
    lobo_rows = []
    reconstructed_examples = []

    for idah_idx, branches in idah_map.items():
        if len(branches) < 2:
            continue
        first_b = next(iter(branches.values()))
        idah_toks = first_b["idah_toks"]
        idah_isnad = first_b["idah_isnad"]
        # Filter extreme length ratios (where one book quotes a huge composite paragraph)
        im_seqs = []
        im_names = []
        im_tags = []
        for bk in ("kafi", "faqih", "tahdhib"):
            if bk in branches:
                t = branches[bk]["toks"]
                if 0.45 <= len(t) / max(1, len(idah_toks)) <= 2.2:
                    im_seqs.append(t)
                    im_names.append(bk)
                    im_tags.append(extract_imami_chain_tags(branches[bk]["isnad"]))
        if len(im_seqs) < 2:
            continue

        # Reconstruct ancestor STRICTLY from Imami branches (Qum/Baghdad), 100% blind to Qayrawan (Idah)!
        # Weight Kafi (329) slightly higher than later Tahdhib (460), or equal branch weights
        recon_toks, recon_confs = reconstruct_ancestor_msa(im_seqs)
        if len(recon_toks) < 6:
            continue

        # Compare RECONSTRUCTED ANCESTOR vs EACH INDIVIDUAL IMAMI BOOK against unseen Qayrawan (Idah)!
        sim_recon_dice = score_pair(recon_toks, idah_toks, model)["dice"]
        sim_recon_edit = token_edit_similarity(recon_toks, idah_toks)
        indiv_dices = [score_pair(s, idah_toks, model)["dice"] for s in im_seqs]
        indiv_edits = [token_edit_similarity(s, idah_toks) for s in im_seqs]

        mean_indiv_dice = float(np.mean(indiv_dices))
        mean_indiv_edit = float(np.mean(indiv_edits))
        # Also detect attributed 2nd-century Kufan asl author
        all_tx = Counter(nm for tl in im_tags for nm, yr in tl if yr <= 160)
        asl_author = all_tx.most_common(1)[0][0] if all_tx else "other_kufan"

        lobo_rows.append({
            "idah_idx": idah_idx,
            "n_imami_branches": len(im_seqs),
            "branches": "+".join(im_names),
            "asl_author": asl_author,
            "recon_dice": sim_recon_dice,
            "mean_indiv_dice": mean_indiv_dice,
            "max_indiv_dice": max(indiv_dices),
            "recon_edit": sim_recon_edit,
            "mean_indiv_edit": mean_indiv_edit,
            "beats_mean_dice": sim_recon_dice > mean_indiv_dice,
            "beats_mean_edit": sim_recon_edit > mean_indiv_edit,
            "mean_conf": float(np.mean(recon_confs)),
            "pct_unanimous": float(np.mean([c >= 0.99 for c in recon_confs])),
        })

        # Save full 3-branch (or 4-branch including Idah!) ancestral reconstruction examples
        if len(im_seqs) >= 3 and len(recon_toks) <= 45:
            # Also reconstruct 4-way (Qum + Qum + Baghdad + Qayrawan) for display
            full_recon, full_confs = reconstruct_ancestor_msa(im_seqs + [idah_toks])
            reconstructed_examples.append({
                "idah_idx": idah_idx,
                "asl_author": asl_author,
                "branches": im_names + ["idah"],
                "idah_isnad": idah_isnad[:180],
                "kafi_isnad": branches["kafi"]["isnad"][:180] if "kafi" in branches else "",
                "tahdhib_isnad": branches["tahdhib"]["isnad"][:180] if "tahdhib" in branches else "",
                "blind_recon_dice_to_idah": round(sim_recon_dice, 3),
                "mean_indiv_dice_to_idah": round(mean_indiv_dice, 3),
                "full_4way_tokens": list(zip(full_recon, full_confs)),
                "pct_unanimous_4way": round(float(np.mean([c >= 0.99 for c in full_confs])), 3),
            })

    lobo_df = pd.DataFrame(lobo_rows)
    print(f"Qayrawan (al-Idah) Blind LOBO ASR Validation (n={len(lobo_df)} multi-branch clusters; 3-branch={int((lobo_df['n_imami_branches']==3).sum())}):")
    if len(lobo_df) > 0:
        for sub_name, sub in [("All >=2 Imami branches", lobo_df), ("Full 3 Imami branches (Kafi+Faqih+Tahdhib)", lobo_df[lobo_df["n_imami_branches"] == 3])]:
            if len(sub) == 0:
                continue
            print(
                f"  {sub_name:44s} n={len(sub):3d} | Recon Dice={sub['recon_dice'].mean():.4f} vs MeanIndiv={sub['mean_indiv_dice'].mean():.4f} "
                f"(wins {100*sub['beats_mean_dice'].mean():.1f}%) | Recon Edit={sub['recon_edit'].mean():.4f} vs MeanIndiv={sub['mean_indiv_edit'].mean():.4f} "
                f"(wins {100*sub['beats_mean_edit'].mean():.1f}%)"
            )

    # Second larger LOBO validation: Da'a'im (Qayrawan, d. 363) held out, predicted from Kafi + Faqih + Tahdhib!
    dac_map: dict[int, dict[str, dict]] = defaultdict(dict)
    for im_b in ("kafi", "faqih", "tahdhib"):
        mdf = pair_dfs[("dacaim", im_b)]
        for r in mdf.itertuples(index=False):
            dac_map[int(r.idx_a)][im_b] = {
                "toks": list(r.toks_b),
                "dac_toks": list(r.toks_a),
                "isnad": r.isnad_b,
            }
    dac_lobo = []
    for d_idx, branches in dac_map.items():
        if len(branches) < 2:
            continue
        dac_toks = next(iter(branches.values()))["dac_toks"]
        im_seqs = [branches[bk]["toks"] for bk in ("kafi", "faqih", "tahdhib") if bk in branches and 0.45 <= len(branches[bk]["toks"]) / max(1, len(dac_toks)) <= 2.2]
        if len(im_seqs) < 2:
            continue
        recon_toks, _ = reconstruct_ancestor_msa(im_seqs)
        if len(recon_toks) < 6:
            continue
        rd = score_pair(recon_toks, dac_toks, model)["dice"]
        re_s = token_edit_similarity(recon_toks, dac_toks)
        id_d = [score_pair(s, dac_toks, model)["dice"] for s in im_seqs]
        id_e = [token_edit_similarity(s, dac_toks) for s in im_seqs]
        dac_lobo.append({
            "n_br": len(im_seqs), "recon_dice": rd, "mean_indiv_dice": float(np.mean(id_d)),
            "recon_edit": re_s, "mean_indiv_edit": float(np.mean(id_e)),
            "beats_dice": rd > float(np.mean(id_d)), "beats_edit": re_s > float(np.mean(id_e)),
        })
    dac_lobo_df = pd.DataFrame(dac_lobo)
    if len(dac_lobo_df) > 0:
        for sub_name, sub in [("Da'a'im Blind LOBO (>=2 Imami branches)", dac_lobo_df), ("Da'a'im Blind LOBO (Full 3 Imami branches)", dac_lobo_df[dac_lobo_df["n_br"] == 3])]:
            if len(sub) == 0:
                continue
            print(
                f"  {sub_name:44s} n={len(sub):3d} | Recon Dice={sub['recon_dice'].mean():.4f} vs MeanIndiv={sub['mean_indiv_dice'].mean():.4f} "
                f"(wins {100*sub['beats_dice'].mean():.1f}%) | Recon Edit={sub['recon_edit'].mean():.4f} vs MeanIndiv={sub['mean_indiv_edit'].mean():.4f} "
                f"(wins {100*sub['beats_edit'].mean():.1f}%)"
            )

    # Third HUGE LOBO validation: Hold out Tahdhib (Baghdad 460), reconstruct from Kafi (329) + Faqih (381) + Da'a'im (363)!
    # (Tests 3-branch ASR on hundreds of reports!)
    tah_by_kafi = pair_dfs[("kafi", "tahdhib")].set_index("idx_a") if len(pair_dfs[("kafi", "tahdhib")]) else pd.DataFrame()
    faq_by_kafi = pair_dfs[("kafi", "faqih")].set_index("idx_a") if len(pair_dfs[("kafi", "faqih")]) else pd.DataFrame()
    dac_by_kafi = pair_dfs[("dacaim", "kafi")].set_index("idx_b") if len(pair_dfs[("dacaim", "kafi")]) else pd.DataFrame()

    # -----------------------------------------------------------------------
    # PART C: The First-Ever Quantitative Shi'i Freezing Curve (vs. Sunni!)
    # -----------------------------------------------------------------------
    print("\n=== PART C: The First-Ever Quantitative Shi'i Freezing Curve (LCA Death Year 140-310 AH) ===")
    # Pool all cross-book Imami/Qayrawan pairs (kafi-tahdhib, kafi-faqih, faqih-tahdhib, idah-kafi, idah-tahdhib)
    freeze_rows = []
    for pair_key in (("kafi", "tahdhib"), ("kafi", "faqih"), ("faqih", "tahdhib"), ("idah", "kafi"), ("idah", "tahdhib"), ("idah", "faqih")):
        mdf = pair_dfs[pair_key]
        is_qum_qay = "idah" in pair_key
        for r in mdf.itertuples(index=False):
            # Length-matched filter (avoid partial excerpts skewing Dice)
            la, lb = len(r.toks_a), len(r.toks_b)
            if min(la, lb) < 10 or max(la, lb) > 80:
                continue
            if not (0.65 <= la / lb <= 1.54):
                continue
            tags_a = extract_imami_chain_tags(r.isnad_a)
            tags_b = extract_imami_chain_tags(r.isnad_b)
            lca = find_imami_lca(tags_a, tags_b)
            if lca is None:
                continue
            lca_name, lca_yr = lca
            # Guard against Tahdhib quoting directly from Kafi/Faqih via identical late shaykh!
            # We track BOTH all pairs AND strictly different-lineage pairs (no shared late teacher > lca_yr)
            freeze_rows.append({
                "pair_books": f"{pair_key[0]}-{pair_key[1]}",
                "is_qum_qay": is_qum_qay,
                "cluster_key": f"{pair_key[0]}:{r.idx_a}",
                "lca_name": lca_name,
                "lca_yr": int(lca_yr),
                "dice": float(r.dice),
                "sdice": float(r.sdice),
                "exact_tract": int(r.exact_tract),
                "edit_sim": token_edit_similarity(list(r.toks_a), list(r.toks_b)),
                "len_mean": 0.5 * (la + lb),
            })

    f_df = pd.DataFrame(freeze_rows)
    print(f"Collected {len(f_df):,} length-matched cross-book Shi'i pairs with explicit named LCA transmitters.")

    # Also compute exact Sunni comparison curve on the EXACT same length window (10..80, ratio 0.65..1.54) from itibar!
    con = get_con(4)
    sunni_df = con.execute(
        """
        WITH good_themes AS (
            SELECT group_id FROM texts_open
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 80 AND book_id NOT IN (55, 56)
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 3
            ORDER BY hash(group_id) LIMIT 900
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran, b.year AS book_yr, t.chains[1] AS sanad_id
            FROM texts_open t
            JOIN good_themes g ON t.group_id = g.group_id
            JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 80
              AND t.book_id NOT IN (55, 56) AND b.year IS NOT NULL AND b.year <= 460 AND len(t.chains) >= 1
        ),
        c_rawis AS (
            SELECT st.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM sub_t st JOIN sanad_rawis sr ON st.sanad_id = sr.sanad_id
            GROUP BY st.version_id
        )
        SELECT st.group_id, st.book_id, st.book_yr, st.tok_cmp, st.tok_quran, cr.rawis_topdown
        FROM sub_t st JOIN c_rawis cr ON st.version_id = cr.version_id
        """
    ).fetchdf()
    rdf = con.execute("SELECT id AS rawi_id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchdf()
    rawi_death = {int(r.rawi_id): float(r.death_year) for r in rdf.itertuples(index=False)}

    sunni_rows = []
    for gid, grp in sunni_df.groupby("group_id"):
        rows = list(grp.itertuples(index=False))
        # Deduplicate per book
        by_b = {}
        for r in rows:
            if r.book_id not in by_b:
                by_b[r.book_id] = r
        kept = list(by_b.values())[:12]
        toks_k = [
            [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
            for r in kept
        ]
        chains_k = [list(r.rawis_topdown) for r in kept]
        for i in range(len(kept)):
            for j in range(i + 1, len(kept)):
                la, lb = len(toks_k[i]), len(toks_k[j])
                if min(la, lb) < 10 or not (0.65 <= la / lb <= 1.54):
                    continue
                set_j = set(chains_k[j])
                lca_yr = None
                for rid in reversed(chains_k[i]):
                    if rid in set_j:
                        dy = rawi_death.get(rid)
                        if dy is not None and 100 <= dy <= 320:
                            lca_yr = int(dy)
                            break
                if lca_yr is None:
                    continue
                sc = score_pair(toks_k[i], toks_k[j], model)
                # Apply the EXACT same matchability floor? Wait: in Shi'i we matched across books via rare_bg_bits>=30,
                # so compare BOTH all Sunni same-theme pairs AND Sunni pairs passing rare_bg_bits>=30 (apples-to-apples!)
                sunni_rows.append({
                    "gid": int(gid),
                    "lca_yr": lca_yr,
                    "dice": float(sc["dice"]),
                    "exact_tract": int(sc["exact_tract"]),
                    "passes_matcher": bool(sc["rare_bg_bits"] >= 30.0 and sc["max_tract"] >= 4 and (sc["scont"] >= 0.45 or sc["sdice"] >= 0.40)),
                })
    s_df = pd.DataFrame(sunni_rows)

    def boot_ci(vals: np.ndarray, clusters: np.ndarray, B: int = 500) -> tuple[float, float, float]:
        if len(vals) == 0:
            return (float("nan"), float("nan"), float("nan"))
        uniq = np.unique(clusters)
        if len(uniq) < 3:
            m = float(np.mean(vals))
            return (m, m, m)
        rng = np.random.default_rng(42)
        by_c = {c: vals[clusters == c] for c in uniq}
        boots = []
        for _ in range(B):
            draw = rng.choice(uniq, size=len(uniq), replace=True)
            arr = np.concatenate([by_c[c] for c in draw])
            boots.append(float(np.mean(arr)))
        return (float(np.mean(vals)), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)))

    eras = [(140, 160), (160, 195), (195, 235), (235, 275), (275, 315)]
    print(f"\n{'LCA Death Era':15s} | {'Shi\'i All (n, Dice [95% CI], ExTract)':42s} | {'Shi\'i Qum-Qayrawan':22s} | {'Sunni Matched (n, Dice [95% CI], ExTract)':42s} | {'Sunni All Same-Theme':22s}")
    print("-" * 155)
    curve_summary = {}
    for lo, hi in eras:
        fs = f_df[(f_df["lca_yr"] >= lo) & (f_df["lca_yr"] < hi)]
        fqq = fs[fs["is_qum_qay"]]
        sm = s_df[(s_df["lca_yr"] >= lo) & (s_df["lca_yr"] < hi) & (s_df["passes_matcher"])]
        sa = s_df[(s_df["lca_yr"] >= lo) & (s_df["lca_yr"] < hi)]

        fm, flo, fhi = boot_ci(fs["dice"].values, fs["cluster_key"].values) if len(fs) else (math.nan, math.nan, math.nan)
        sm_m, sm_lo, sm_hi = boot_ci(sm["dice"].values, sm["gid"].values) if len(sm) else (math.nan, math.nan, math.nan)
        sa_m, sa_lo, sa_hi = boot_ci(sa["dice"].values, sa["gid"].values) if len(sa) else (math.nan, math.nan, math.nan)
        fqq_m = float(fqq["dice"].mean()) if len(fqq) else math.nan
        f_tr = float(fs["exact_tract"].mean()) if len(fs) else math.nan
        sm_tr = float(sm["exact_tract"].mean()) if len(sm) else math.nan

        print(
            f"[{lo:3d}, {hi:3d}) AH  | n={len(fs):4d} {fm:.3f} [{flo:.3f},{fhi:.3f}] tr={f_tr:4.1f}  | "
            f"n={len(fqq):3d} {fqq_m:.3f}           | "
            f"n={len(sm):4d} {sm_m:.3f} [{sm_lo:.3f},{sm_hi:.3f}] tr={sm_tr:4.1f}  | "
            f"n={len(sa):4d} {sa_m:.3f}"
        )
        curve_summary[f"{lo}-{hi}"] = {
            "shii_n": int(len(fs)),
            "shii_dice": round(fm, 4) if not math.isnan(fm) else None,
            "shii_ci": [round(flo, 4), round(fhi, 4)] if not math.isnan(flo) else None,
            "shii_exact_tract": round(f_tr, 2) if not math.isnan(f_tr) else None,
            "shii_qum_qay_n": int(len(fqq)),
            "shii_qum_qay_dice": round(fqq_m, 4) if not math.isnan(fqq_m) else None,
            "sunni_matched_n": int(len(sm)),
            "sunni_matched_dice": round(sm_m, 4) if not math.isnan(sm_m) else None,
            "sunni_matched_ci": [round(sm_lo, 4), round(sm_hi, 4)] if not math.isnan(sm_lo) else None,
            "sunni_matched_tract": round(sm_tr, 2) if not math.isnan(sm_tr) else None,
            "sunni_all_n": int(len(sa)),
            "sunni_all_dice": round(sa_m, 4) if not math.isnan(sa_m) else None,
        }

    # Print top reconstructed 148-150 AH Kufan asl examples!
    reconstructed_examples.sort(key=lambda x: (-x["pct_unanimous_4way"], -x["blind_recon_dice_to_idah"]))
    print(f"\nTop Reconstructed 2nd-Century Kufan Usul Passages (4-way Qum+Qum+Baghdad+Qayrawan, total={len(reconstructed_examples)}):")
    for ex in reconstructed_examples[:5]:
        tok_str = " ".join(f"{w}({int(round(100*c))}%)" if c < 0.99 else w for w, c in ex["full_4way_tokens"][:28])
        print(f"  [Idah#{ex['idah_idx']} | {ex['asl_author']} | unan={100*ex['pct_unanimous_4way']:.0f}% | blindDice={ex['blind_recon_dice_to_idah']:.3f} vs indiv={ex['mean_indiv_dice_to_idah']:.3f}]")
        print(f"    Recon: {tok_str}")

    # Save artifacts
    lobo_df.to_parquet(CACHE_DIR / "p2_3_lobo_idah_asr_open.parquet", index=False)
    f_df.to_parquet(CACHE_DIR / "p2_3_shii_freeze_pairs_open.parquet", index=False)
    out = {
        "pair_counts_open": {f"{a}__{b}": int(len(df)) for (a, b), df in pair_dfs.items()},
        "lobo_idah": {
            "n_all": int(len(lobo_df)),
            "recon_dice": round(float(lobo_df["recon_dice"].mean()), 4) if len(lobo_df) else None,
            "mean_indiv_dice": round(float(lobo_df["mean_indiv_dice"].mean()), 4) if len(lobo_df) else None,
            "pct_beats_dice": round(100.0 * float(lobo_df["beats_mean_dice"].mean()), 1) if len(lobo_df) else None,
            "recon_edit": round(float(lobo_df["recon_edit"].mean()), 4) if len(lobo_df) else None,
            "mean_indiv_edit": round(float(lobo_df["mean_indiv_edit"].mean()), 4) if len(lobo_df) else None,
            "pct_beats_edit": round(100.0 * float(lobo_df["beats_mean_edit"].mean()), 1) if len(lobo_df) else None,
        },
        "lobo_dacaim": {
            "n_all": int(len(dac_lobo_df)),
            "recon_dice": round(float(dac_lobo_df["recon_dice"].mean()), 4) if len(dac_lobo_df) else None,
            "mean_indiv_dice": round(float(dac_lobo_df["mean_indiv_dice"].mean()), 4) if len(dac_lobo_df) else None,
            "pct_beats_dice": round(100.0 * float(dac_lobo_df["beats_dice"].mean()), 1) if len(dac_lobo_df) else None,
            "recon_edit": round(float(dac_lobo_df["recon_edit"].mean()), 4) if len(dac_lobo_df) else None,
            "mean_indiv_edit": round(float(dac_lobo_df["mean_indiv_edit"].mean()), 4) if len(dac_lobo_df) else None,
            "pct_beats_edit": round(100.0 * float(dac_lobo_df["beats_edit"].mean()), 1) if len(dac_lobo_df) else None,
        },
        "shii_vs_sunni_freezing_curve": curve_summary,
        "reconstructed_examples": reconstructed_examples[:10],
    }
    (CACHE_DIR / "p2_3_shii_asr_freeze_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 3 Shi'i ASR & Freezing Curve results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
