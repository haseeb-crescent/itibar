"""Information-theoretic 'Words Nobody Had to Use' matching engine.

Measures non-mandatory textual overlap between reports across sectarian firewalls:
  - Uses exact open-split theme document frequencies from itibar (16,667 open themes)
    to compute self-information I(w) and bigram surprisal I_bg(u, v).
  - Strictly excludes Quranic spans, sectarian honorifics, and high-DF boilerplate.
  - Computes ordered alignment (LCS / unbroken haplotype tract length) + surprisal-weighted
    overlap so shared topic vocabulary / proverbs / prayers cannot trigger false positives.
"""
from __future__ import annotations

import math
import pickle
import time
from collections import Counter, defaultdict

import numpy as np
from itibar.text.normalize import FUNCTION_WORDS

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.vault import CACHE_DIR

# Additional high-frequency religious/hadith framing words that carry zero forensic specificity
MANDATORY_STOP = set(FUNCTION_WORDS) | {
    "الله", "رسول", "النبي", "صلي", "وسلم", "عليه", "السلام", "رضي", "عنه", "عنها",
    "عنهم", "تعالي", "عز", "وجل", "سبحانه", "تبارك", "اللهم", "امين", "الحمد",
    "يا", "ايها", "الناس", "مءمن", "المءمن", "المءمنين", "المسلم", "المسلمين",
    "ان", "انه", "انها", "انهم", "كان", "كانت", "كانوا", "يكون", "تكون", "ليس",
    "قال", "قالت", "قالوا", "يقول", "تقول", "فقال", "فقالت", "قلت", "فقلت",
    "سمعت", "حدثنا", "حدثني", "اخبرنا", "اخبرني", "عن", "بن", "ابن", "ابي", "ابو",
    "عبد", "محمد", "علي", "جعفر", "عمر", "بكر", "عثمان", "زيد", "مالك",
    "رب", "ربي", "ربك", "ربنا", "ربه", "يوما", "يوم", "اليوم", "الدنيا", "الاخره",
    "الجنه", "النار", "الصلاه", "الزكاه", "الصوم", "الحج", "الوضوء", "الماء", "القران",
    "كتاب", "باب", "حديث", "شيء", "شي", "احد", "رجل", "امراه", "قوم", "اهل",
    "خير", "شر", "حق", "باطل", "حلال", "حرام", "فرض", "سنه", "واجب", "باس", "لاباس",
    "عنده", "عند", "بين", "بعد", "قبل", "فوق", "تحت", "غير", "مثل", "كل", "بعض",
}


def build_or_load_surprisal_model(force: bool = False) -> dict:
    """Compute (or load cached) open-split theme-level word & bigram surprisal tables."""
    cache_path = CACHE_DIR / "surprisal_model_open.pkl"
    if cache_path.exists() and not force:
        with open(cache_path, "rb") as f:
            return pickle.load(f)

    t0 = time.time()
    con = get_con(4)
    print("Building open-split theme-level surprisal model (non-Quranic tokens)...")
    # Sample up to 6 full texts per open theme (prevents famous themes from dominating, fast!)
    df = con.execute(
        """
        WITH ranked AS (
            SELECT
                group_id, tok_cmp, tok_quran,
                ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY version_id) AS rn
            FROM texts_open
            WHERE kind = 'full' AND len(tok_cmp) >= 5
        )
        SELECT group_id, tok_cmp, tok_quran
        FROM ranked
        WHERE rn <= 6
        """
    ).fetchdf()

    theme_words: dict[int, set[str]] = defaultdict(set)
    theme_bgs: dict[int, set[tuple[str, str]]] = defaultdict(set)

    for row in df.itertuples(index=False):
        gid = int(row.group_id)
        toks = row.tok_cmp
        qmask = row.tok_quran
        nq = [toks[i] for i in range(len(toks)) if qmask is None or i >= len(qmask) or not qmask[i]]
        tw = theme_words[gid]
        tb = theme_bgs[gid]
        for w in nq:
            tw.add(w)
        for i in range(len(nq) - 1):
            tb.add((nq[i], nq[i + 1]))

    n_themes = len(theme_words)
    word_df = Counter()
    for s in theme_words.values():
        for w in s:
            word_df[w] += 1

    bg_df = Counter()
    for s in theme_bgs.values():
        for bg in s:
            bg_df[bg] += 1

    # Compute word & bigram surprisal I = -log2((df + 0.5) / (N + 1))
    # Any word in MANDATORY_STOP or appearing in >10% of themes gets 0 non-mandatory weight
    max_w_df = int(0.10 * n_themes)
    word_bits: dict[str, float] = {}
    for w, c in word_df.items():
        if w in MANDATORY_STOP or c > max_w_df or len(w) <= 1:
            word_bits[w] = 0.0
        else:
            word_bits[w] = -math.log2((c + 0.5) / (n_themes + 1.0))

    # Unknown / unseen non-stop word gets OOV surprisal (capped at single-theme df=0.5)
    oov_word_bits = -math.log2(0.5 / (n_themes + 1.0))
    oov_bg_bits = -math.log2(0.5 / (n_themes + 1.0))

    # Keep bigrams with df >= 1 (store df so we can compute exact surprisal and filter high-df boilerplate)
    # To keep pickle compact, store bg_df for df >= 2 (df == 1 or unseen both get max rare bigram surprisal ~13-15 bits)
    bg_df_ge2 = {bg: c for bg, c in bg_df.items() if c >= 2}

    model = {
        "n_themes": n_themes,
        "word_df": dict(word_df),
        "word_bits": word_bits,
        "oov_word_bits": oov_word_bits,
        "bg_df_ge2": bg_df_ge2,
        "oov_bg_bits": oov_bg_bits,
    }
    with open(cache_path, "wb") as f:
        pickle.dump(model, f)
    print(f"Surprisal model built in {time.time()-t0:.1f}s: {n_themes:,} open themes, {len(word_df):,} words, {len(bg_df_ge2):,} df>=2 bigrams")
    return model


def word_surprisal(w: str, model: dict) -> float:
    wb = model["word_bits"]
    if w in wb:
        return wb[w]
    if w in MANDATORY_STOP or len(w) <= 1:
        return 0.0
    return model["oov_word_bits"]


def bg_surprisal(u: str, v: str, model: dict) -> float:
    if u in MANDATORY_STOP and v in MANDATORY_STOP:
        return 0.0
    c = model["bg_df_ge2"].get((u, v), 1)
    n = model["n_themes"]
    if c > int(0.05 * n):
        return 0.0
    return -math.log2((c + 0.5) / (n + 1.0))


def longest_verbatim_tract(a: list[str], b: list[str], allow_gap: int = 1) -> int:
    """Ancient DNA haplotype tract length: longest ordered verbatim run shared between a and b,
    allowing single-word minor edits (substitutions/clitics) inside a continuous run.
    """
    if len(a) == 0 or len(b) == 0:
        return 0
    pos_b: dict[str, list[int]] = defaultdict(list)
    for j, w in enumerate(b):
        pos_b[w].append(j)

    # DP over exact matches (i, j) where prev match (i', j') satisfies 1 <= i - i' <= 1 + allow_gap and 1 <= j - j' <= 1 + allow_gap
    best = 0
    # active maps (i, j) -> tract length
    active: dict[tuple[int, int], int] = {}
    for i, w in enumerate(a):
        js = pos_b.get(w)
        if not js:
            continue
        for j in js:
            prev_best = 0
            for di in range(1, allow_gap + 2):
                for dj in range(1, allow_gap + 2):
                    v = active.get((i - di, j - dj))
                    if v and v > prev_best:
                        prev_best = v
            cur = prev_best + 1
            active[(i, j)] = cur
            if cur > best:
                best = cur
    return best


def score_pair(a: list[str], b: list[str], model: dict) -> dict[str, float]:
    """Compute complete forensic similarity & non-mandatory information metrics for token lists (a, b)."""
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return {
            "dice": 0.0, "cont": 0.0, "bg_dice": 0.0, "sdice": 0.0,
            "scont": 0.0, "nonmand_bits": 0.0, "rare_bg_bits": 0.0,
            "max_tract": 0, "exact_tract": 0, "n_rare_words": 0,
        }

    # Multiset unigram Dice & Containment + Surprisal-weighted Dice/Containment
    ca: dict[str, int] = {}
    wa_sum = 0.0
    for w in a:
        ca[w] = ca.get(w, 0) + 1
        wa_sum += word_surprisal(w, model)
    wb_sum = 0.0
    inter = 0
    inter_bits = 0.0
    n_rare_words = 0
    for w in b:
        sw = word_surprisal(w, model)
        wb_sum += sw
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
            inter_bits += sw
            if sw >= 6.0:
                n_rare_words += 1

    dice = 2.0 * inter / (la + lb)
    cont = inter / min(la, lb)
    sdice = (2.0 * inter_bits / (wa_sum + wb_sum)) if (wa_sum + wb_sum) > 0 else 0.0
    scont = (inter_bits / min(wa_sum, wb_sum)) if min(wa_sum, wb_sum) > 0 else 0.0

    # Bigram Dice & Rare Bigram Surprisal Bits
    bg_a: dict[tuple[str, str], int] = {}
    for i in range(la - 1):
        bg = (a[i], a[i + 1])
        bg_a[bg] = bg_a.get(bg, 0) + 1
    bg_inter = 0
    rare_bg_bits = 0.0
    for i in range(lb - 1):
        bg = (b[i], b[i + 1])
        v = bg_a.get(bg, 0)
        if v > 0:
            bg_inter += 1
            bg_a[bg] = v - 1
            sb = bg_surprisal(bg[0], bg[1], model)
            if sb >= 8.0:
                rare_bg_bits += sb
    bg_dice = (2.0 * bg_inter / ((la - 1) + (lb - 1))) if (la >= 2 and lb >= 2) else 0.0

    # Ancient DNA Haplotype Tracts (exact unbroken and 1-edit-tolerant)
    exact_tract = longest_verbatim_tract(a, b, allow_gap=0)
    max_tract = longest_verbatim_tract(a, b, allow_gap=1)

    return {
        "dice": dice,
        "cont": cont,
        "bg_dice": bg_dice,
        "sdice": sdice,
        "scont": scont,
        "nonmand_bits": inter_bits,
        "rare_bg_bits": rare_bg_bits,
        "max_tract": max_tract,
        "exact_tract": exact_tract,
        "n_rare_words": n_rare_words,
    }
