"""Probe F: The Largest Human Memory Experiment Ever Recorded (Psycholinguistics of 340,000 Retellings).

Strictly operates on the 80% open split (vault excluded).
Measures structural laws of multi-generation human memory vs written copying:
  1. Serial Position Curve (Primacy & Recency): word survival by relative position (0%..100%)
     in the ORAL era (LCA 100-160 AH) vs WRITTEN era (LCA 220-350 AH) vs DIRECT BOOK COPIES (Answer Key)!
     Hypothesis: Oral memory produces a strong U-shaped primacy+recency curve (middle erodes fastest),
     whereas written copying is flat (or driven by homoeoteleuton eyeskip)!
  2. Word Survival by Cognitive / Semantic Category (controlled for word frequency & length!):
     - Quranic verses (tok_quran == True) vs non-Quranic words!
     - Numbers (واحد، اثنان، ثلاث، أربع، خمس، ست، سبع، ثمان، تسع، عشر، أربعين، سبعين، مائة، ألف)
     - Proper names / places (مكة، المدينة، بدر، أحد، خيبر، الشام، اليمن، جبريل، موسى، إبراهيم، عيسى، آدم)
     - Direct Prophetic speech vs Companion narrative framing!
     - Legal/deontic verbs (حرام، حلال، أمر، نهى، فرض، قضى، رخص)
     - Rhyming / parallelistic sayings (saj' / internal rhyme & morphological parallelism as an
       Error-Correcting Code — does a saying with internal rhyme/parallelism survive BETTER per hop?!)
  3. Answer-Key Direct Parent -> Child Directional Drift (8 surviving early authors!):
     - Length drift: when a later book transmits from Malik / Abd al-Razzaq / Ibn Abi Shayba / Ahmad / Shafi'i,
       does the text SHRINK (abridgement/erosion) or GROW (glossing/interpolation)?
     - True directional Zipfian regularization (Parent book -> Child book single-word substitutions!):
       Do rare words in the parent book turn into common words in the child book MORE often than vice versa?!
     - Homoeoteleuton (visual eyeskip between two identical words w ... w) vs Oral gap!
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


NUMBERS = {
    "واحد", "واحدة", "اثنان", "اثنين", "اثنتين", "ثلاث", "ثلاثة", "اربع", "اربعة",
    "خمس", "خمسة", "ست", "ستة", "سبع", "سبعة", "ثمان", "ثمانية", "تسع", "تسعة",
    "عشر", "عشرة", "عشرين", "ثلاثين", "اربعين", "خمسين", "ستين", "سبعين", "ثمانين",
    "تسعين", "مائة", "مئة", "الف", "الفا", "نصف", "ثلث", "ربع", "خمس", "عشر",
}
PROPER_PLACES_NAMES = {
    "مكة", "المدينة", "بدر", "احد", "خيبر", "حنين", "تبوك", "الشام", "اليمن", "مصر",
    "العراق", "الكوفة", "البصرة", "القدس", "عرفات", "عرفة", "منى", "المزدلفة", "الصفا", "المروة",
    "جبريل", "موسى", "عيسى", "ابراهيم", "ادم", "نوح", "داود", "سليمان", "يوسف", "يعقوب",
    "فرعون", "قريش", "الانصار", "المهاجرين", "اليهود", "النصارى", "رمضان", "شعبان", "شوال",
    "الجمعة", "عاشوراء", "ابو", "بكر", "عمر", "عثمان", "علي", "عائشة", "فاطمة",
}
LEGAL_MODALS = {
    "حرام", "حلال", "حرم", "احل", "نهى", "امر", "فرض", "اوجب", "رخص", "قضى",
    "لا", "يجوز", "يحل", "ينبغي", "واجب", "سنة", "دية", "حد", "زكاة", "صدقة", "طلاق", "نكاح", "ربا",
}
DIALOGUE_FRAME = {"قال", "فقال", "قالت", "فقالت", "سالت", "فسال", "سمعت", "رايت", "اتى", "جاء", "دخل", "خرج", "كان"}


def align_survival_positions(ref: list[str], tgt: list[str]) -> tuple[np.ndarray, list[tuple[str, str]]]:
    """Fast exact LCS alignment returning binary survival array (len(ref)) and 1-to-1 substitutions."""
    M, L = len(ref), len(tgt)
    if M == 0 or L == 0:
        return np.zeros(M, dtype=np.int8), []
    # Standard DP for M, L <= 120
    dp = np.zeros((M + 1, L + 1), dtype=np.int16)
    for i in range(1, M + 1):
        rw = ref[i - 1]
        row_p = dp[i - 1]
        row_c = dp[i]
        for j in range(1, L + 1):
            if rw == tgt[j - 1]:
                row_c[j] = row_p[j - 1] + 1
            else:
                a = row_p[j]
                b = row_c[j - 1]
                row_c[j] = a if a >= b else b
    surv = np.zeros(M, dtype=np.int8)
    subs = []
    i, j = M, L
    while i > 0 and j > 0:
        if ref[i - 1] == tgt[j - 1]:
            surv[i - 1] = 1
            i -= 1
            j -= 1
        elif i > 1 and j > 1 and dp[i - 1, j - 1] == dp[i, j] and ref[i - 2] == tgt[j - 2]:
            # Clean isolated 1-to-1 substitution between two matching anchors!
            subs.append((ref[i - 1], tgt[j - 1]))
            i -= 1
            j -= 1
        elif dp[i - 1, j] >= dp[i, j - 1]:
            i -= 1
        else:
            j -= 1
    return surv, subs


def rhyme_parallelism_score(toks: list[str]) -> float:
    """Measure internal rhyme / morphological parallelism (saj' / suffix repetition across clauses)."""
    if len(toks) < 6:
        return 0.0
    # Count 2-char suffix repetitions among content words (len >= 4 chars) at non-adjacent positions
    cwords = [w for w in toks if len(w) >= 4]
    if len(cwords) < 4:
        return 0.0
    suffs = [w[-2:] for w in cwords]
    from collections import Counter
    cnt = Counter(suffs)
    # Excess repeated endings normalized by number of content words
    rep = sum(v - 1 for v in cnt.values() if v >= 2)
    return rep / len(cwords)


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    print("Loading open-split texts + corpus word frequencies for Psycholinguistics Probe F...")

    tdf = con.execute(
        """
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year,
            COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
            t.copy_of, t.tok_cmp, t.tok_quran,
            t.attrib_chains[1] AS sanad_id,
            nc.companion, nc.passage_pos
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN net_chains_open nc ON t.attrib_chains[1] = nc.sanad_id AND nc.unit = 'R'
        WHERE t.kind = 'full'
          AND t.attrib_basis = 'single'
          AND len(t.tok_cmp) BETWEEN 12 AND 80
          AND b.year IS NOT NULL
        """
    ).fetchdf()

    # Global word frequency
    wfreq: dict[str, int] = defaultdict(int)
    for toks in tdf["tok_cmp"]:
        for w in toks:
            wfreq[w] += 1

    # Load chains
    sids = set(int(x) for x in tdf["sanad_id"].values)
    sr = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    chains_map: dict[int, list[int]] = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            chains_map[sid] = ra[a:b].tolist()

    rawi_dy = {int(r): int(d) for r, d in zip(*con.execute("SELECT id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchnumpy().values())}

    # =========================================================================
    # PART 1 & 2: SERIAL POSITION CURVE & WORD-CLASS SURVIVAL (ORAL vs WRITTEN)
    # =========================================================================
    # Use matched equal-length pairs (0.80 <= len_a/len_b <= 1.25) so truncation doesn't distort positions!
    buckets = defaultdict(list)
    for idx, row in enumerate(tdf.itertuples(index=False)):
        if pd.isna(row.copy_of) and pd.isna(row.passage_pos) and int(row.sanad_id) in chains_map and pd.notna(row.companion):
            buckets[(int(row.group_id), int(row.companion))].append(idx)

    toks_arr = tdf["tok_cmp"].values
    qur_arr = tdf["tok_quran"].values
    bid_arr = tdf["book_id"].values
    by_arr = tdf["book_year"].values
    sid_arr = tdf["sanad_id"].values
    comp_arr = tdf["compiler_rawi"].values

    N_BINS = 10
    pos_surv = {
        "oral_100_160": np.zeros((N_BINS, 2), dtype=np.int64),   # [surv, total]
        "mid_160_210": np.zeros((N_BINS, 2), dtype=np.int64),
        "frozen_210_350": np.zeros((N_BINS, 2), dtype=np.int64),
    }
    cat_surv = {
        era: defaultdict(lambda: [0, 0])
        for era in ("oral_100_160", "frozen_210_350")
    }
    # Also track eyeskip (homoeoteleuton): when a word repeats within 2..15 tokens in ref, does the span between
    # the two occurrences drop MORE often than a random span of the same length?!
    eyeskip_stats = {era: [0, 0, 0, 0] for era in ("oral_100_160", "frozen_210_350")}  # [rep_dropped, rep_tot, ctrl_dropped, ctrl_tot]
    # Also track rhyme/parallelism score vs survival!
    rhyme_rows = []

    rng = np.random.default_rng(999)
    n_aligned = 0

    for (gid, comp), idxs in buckets.items():
        if len(idxs) < 2:
            continue
        if len(idxs) > 6:
            idxs = rng.choice(idxs, size=6, replace=False).tolist()
        for k1 in range(len(idxs)):
            i1 = idxs[k1]
            c1 = chains_map[int(sid_arr[i1])]
            pm1 = {r: p for p, r in enumerate(c1)}
            t1 = list(toks_arr[i1])
            q1 = list(qur_arr[i1]) if qur_arr[i1] is not None else [False] * len(t1)
            for k2 in range(k1 + 1, len(idxs)):
                i2 = idxs[k2]
                if bid_arr[i1] == bid_arr[i2]:
                    continue
                t2 = list(toks_arr[i2])
                lrat = min(len(t1), len(t2)) / max(len(t1), len(t2))
                if lrat < 0.78:
                    continue
                c2 = chains_map[int(sid_arr[i2])]
                lca, p1, p2 = -1, -1, -1
                for pa, r in enumerate(c1):
                    if r in c2:
                        pb = c2.index(r)
                        lca, p1, p2 = r, pa, pb
                        break
                if lca < 0 or p1 == 0 or p2 == 0 or c1[p1 - 1] == c2[p2 - 1]:
                    continue
                dy = rawi_dy.get(lca, -1)
                if 100 <= dy < 160:
                    era = "oral_100_160"
                elif 160 <= dy < 210:
                    era = "mid_160_210"
                elif 210 <= dy <= 350:
                    era = "frozen_210_350"
                else:
                    continue

                # Orient ref = earlier book (or random if same year)
                if by_arr[i1] <= by_arr[i2]:
                    ref, qref, tgt = t1, q1, t2
                else:
                    ref = t2
                    qref = list(qur_arr[i2]) if qur_arr[i2] is not None else [False] * len(t2)
                    tgt = t1

                surv, subs = align_survival_positions(ref, tgt)
                if surv.mean() < 0.30:
                    continue  # skip completely different stories in same theme
                n_aligned += 1
                M = len(ref)

                # Serial position deciles
                for pos in range(M):
                    b = min(N_BINS - 1, int(pos * N_BINS / M))
                    pos_surv[era][b, 0] += surv[pos]
                    pos_surv[era][b, 1] += 1

                if era in cat_surv:
                    for pos, w in enumerate(ref):
                        s = int(surv[pos])
                        f = wfreq[w]
                        # Frequency-controlled buckets!
                        if qref[pos]:
                            cat_surv[era]["Quran_word"][0] += s; cat_surv[era]["Quran_word"][1] += 1
                        if w in NUMBERS:
                            cat_surv[era]["Number"][0] += s; cat_surv[era]["Number"][1] += 1
                        if w in PROPER_PLACES_NAMES:
                            cat_surv[era]["Proper_Name/Place"][0] += s; cat_surv[era]["Proper_Name/Place"][1] += 1
                        if w in LEGAL_MODALS:
                            cat_surv[era]["Legal_Modal"][0] += s; cat_surv[era]["Legal_Modal"][1] += 1
                        if w in DIALOGUE_FRAME:
                            cat_surv[era]["Dialogue_Frame_(qala/etc)"][0] += s; cat_surv[era]["Dialogue_Frame_(qala/etc)"][1] += 1
                        if f < 50:
                            cat_surv[era]["Rare_word(freq<50)"][0] += s; cat_surv[era]["Rare_word(freq<50)"][1] += 1
                        elif f < 500:
                            cat_surv[era]["MidRare_word(50-500)"][0] += s; cat_surv[era]["MidRare_word(50-500)"][1] += 1
                        elif f < 5000:
                            cat_surv[era]["Common_word(500-5k)"][0] += s; cat_surv[era]["Common_word(500-5k)"][1] += 1
                        else:
                            cat_surv[era]["UltraCommon(5k+)"][0] += s; cat_surv[era]["UltraCommon(5k+)"][1] += 1

                    # Eyeskip (Homoeoteleuton) test:
                    # Find pairs (u, v) in ref where ref[u] == ref[v] and 3 <= v - u <= 12
                    seen_pos = {}
                    for pos, w in enumerate(ref):
                        if w in seen_pos:
                            u = seen_pos[w]
                            span = pos - u
                            if 3 <= span <= 12:
                                # Did the ENTIRE interior span (u+1 .. pos-1) drop?
                                dropped = int(surv[u + 1:pos].sum() == 0)
                                eyeskip_stats[era][0] += dropped
                                eyeskip_stats[era][1] += 1
                                # Matched control span of EXACT SAME length elsewhere in ref!
                                if pos + span < M:
                                    c_drop = int(surv[pos + 1:pos + span].sum() == 0)
                                    eyeskip_stats[era][2] += c_drop
                                    eyeskip_stats[era][3] += 1
                        seen_pos[w] = pos

                if era == "oral_100_160":
                    rhyme_rows.append((gid, M, p1 + p2, float(surv.mean()), rhyme_parallelism_score(ref)))

        if n_aligned >= 18000:
            break

    print(f"Aligned {n_aligned:,} equal-length oral/frozen pairs in {time.time() - t0:.1f}s\n")

    print("=== 1. SERIAL POSITION CURVE (WORD SURVIVAL BY RELATIVE POSITION 0%..100%) ===")
    header = "Era              | " + " ".join(f"D{b+1:02d}  " for b in range(N_BINS)) + " | Edge-Mid (Prim+Rec - Mid)"
    print(header)
    for era in ("oral_100_160", "mid_160_210", "frozen_210_350"):
        rates = pos_surv[era][:, 0] / np.maximum(1, pos_surv[era][:, 1])
        edge = 0.5 * (rates[0] + rates[-1])
        mid = rates[3:7].mean()
        vals = " ".join(f"{r*100:4.1f}%" for r in rates)
        print(f"{era:16s} | {vals} | {((edge - mid)*100):+5.2f} pts (n_tok={pos_surv[era][:,1].sum():,})")

    print("\n=== 2. WORD SURVIVAL BY COGNITIVE / SEMANTIC CATEGORY ===")
    cats = [
        "Quran_word", "Number", "Proper_Name/Place", "Legal_Modal", "Dialogue_Frame_(qala/etc)",
        "Rare_word(freq<50)", "MidRare_word(50-500)", "Common_word(500-5k)", "UltraCommon(5k+)",
    ]
    for c in cats:
        o_s, o_n = cat_surv["oral_100_160"][c]
        f_s, f_n = cat_surv["frozen_210_350"][c]
        o_r = o_s / max(1, o_n) * 100
        f_r = f_s / max(1, f_n) * 100
        print(f"  {c:26s}: ORAL(100-160)={o_r:5.2f}% (n={o_n:6,d})  |  FROZEN(210-350)={f_r:5.2f}% (n={f_n:6,d})  |  Gap={f_r - o_r:+5.2f} pts")

    print("\n=== 3. SCRIBAL EYESKIP (HOMOEOTELEUTON: FULL SPAN DROP BETWEEN REPEATED WORDS w...w) ===")
    for era in ("oral_100_160", "frozen_210_350"):
        rd, rt, cd, ct = eyeskip_stats[era]
        rr = rd / max(1, rt) * 100
        cr = cd / max(1, ct) * 100
        print(f"  {era:16s}: Repeated-word span drop={rr:5.2f}% (n={rt:5,d}) vs Matched-len control={cr:5.2f}% (n={ct:5,d})  Ratio={rr/max(cr,1e-6):.2f}x")

    print("\n=== 4. RHYME / PARALLELISM (SAJ') AS ERROR-CORRECTING CODE (ORAL 100-160 AH) ===")
    rdf = pd.DataFrame(rhyme_rows, columns=["gid", "len", "hops", "surv", "rhyme"])
    for label, m in [
        ("No internal rhyme (0.00)", rdf["rhyme"] == 0),
        ("Moderate rhyme (0.01-0.18)", (rdf["rhyme"] > 0) & (rdf["rhyme"] < 0.18)),
        ("High rhyme/parallelism (>=0.18)", rdf["rhyme"] >= 0.18),
    ]:
        s = rdf[m]
        print(f"  {label:32s}: n={len(s):5,d} mean_len={s['len'].mean():4.1f} hops={s['hops'].mean():4.2f} surv={s['surv'].mean()*100:5.2f}%")

    # =========================================================================
    # PART 5: ANSWER-KEY DIRECT PARENT BOOK -> CHILD BOOK DIRECTIONAL DRIFT!
    # =========================================================================
    print("\n=== 5. ANSWER-KEY DIRECT PARENT BOOK -> CHILD BOOK (8 SURVIVING AUTHORS: LENGTH & ZIPF DRIFT!) ===")
    WHOLE_AUTHORS = {6659, 1012, 6805, 3585, 4533, 4698, 5049, 488}  # Malik, Ismail, Shafi'i, Tayalisi, Abd al-Razzaq, Humaydi, IAS, Ahmad
    # Build author_books map: (compiler_rawi, group_id, teacher_above_author) -> list of (book_year, tok_cmp)
    parent_map = defaultdict(list)
    child_cands = []
    for row in tdf.itertuples(index=False):
        sid = int(row.sanad_id)
        ch = chains_map.get(sid)
        if not ch or len(ch) < 2:
            continue
        cr = int(row.compiler_rawi)
        if cr in WHOLE_AUTHORS:
            # pos 0 is author (or pos 0 is his teacher if compiler not at pos 0)
            teach = ch[1] if ch[0] == cr else ch[0]
            parent_map[(cr, int(row.group_id), teach)].append((int(row.book_year), list(row.tok_cmp)))
        else:
            # Does this chain pass through one of the 8 authors at pos >= 1?
            for p in range(1, len(ch) - 1):
                if ch[p] in WHOLE_AUTHORS:
                    child_cands.append((ch[p], int(row.group_id), ch[p + 1], p, int(row.book_year), list(row.tok_cmp)))
                    break

    len_ratios = []
    shrink = grow = eq_len = 0
    zipf_rare_to_common = zipf_common_to_rare = 0
    ak_pos_surv = np.zeros((N_BINS, 2), dtype=np.int64)
    ak_eye = [0, 0, 0, 0]
    n_ak = 0

    for auth, gid, teach, hops_below, cyr, ctok in child_cands:
        parents = parent_map.get((auth, gid, teach))
        if not parents:
            continue
        # Use earliest surviving version in author's book
        pyr, ptok = min(parents, key=lambda x: x[0])
        if cyr <= pyr:
            continue
        # Quick check same saying (not totally unrelated)
        set_p, set_c = set(ptok), set(ctok)
        if len(set_p & set_c) / max(1, min(len(set_p), len(set_c))) < 0.45:
            continue
        n_ak += 1
        lp, lc = len(ptok), len(ctok)
        len_ratios.append(lc / lp)
        if lc < lp * 0.90:
            shrink += 1
        elif lc > lp * 1.10:
            grow += 1
        else:
            eq_len += 1

        if n_ak <= 6000 and 0.75 <= lc / lp <= 1.33:
            surv, subs = align_survival_positions(ptok, ctok)
            M = len(ptok)
            for pos in range(M):
                b = min(N_BINS - 1, int(pos * N_BINS / M))
                ak_pos_surv[b, 0] += surv[pos]
                ak_pos_surv[b, 1] += 1
            for pw, cw in subs:
                fp, fc = wfreq[pw], wfreq[cw]
                if fp < fc * 0.5:
                    zipf_rare_to_common += 1
                elif fc < fp * 0.5:
                    zipf_common_to_rare += 1
            seen_p = {}
            for pos, w in enumerate(ptok):
                if w in seen_p and 3 <= pos - seen_p[w] <= 12:
                    u = seen_p[w]
                    span = pos - u
                    ak_eye[0] += int(surv[u + 1:pos].sum() == 0); ak_eye[1] += 1
                    if pos + span < M:
                        ak_eye[2] += int(surv[pos + 1:pos + span].sum() == 0); ak_eye[3] += 1
                seen_p[w] = pos

    print(f"Matched {n_ak:,} direct Answer-Key Parent->Child pairs!")
    print(f"  Length ratio (child/parent): mean={np.mean(len_ratios):.4f}, median={np.median(len_ratios):.4f}")
    print(f"  Shrank (>10% shorter): {shrink:,} ({shrink/max(1,n_ak)*100:.1f}%)  |  Same (±10%): {eq_len:,} ({eq_len/max(1,n_ak)*100:.1f}%)  |  Grew (>10% longer): {grow:,} ({grow/max(1,n_ak)*100:.1f}%)")
    tot_z = zipf_rare_to_common + zipf_common_to_rare
    print(f"  Directional 1-to-1 Lexical Regularization (Parent->Child, 2x freq gap): rare->common={zipf_rare_to_common:,} vs common->rare={zipf_common_to_rare:,} ({zipf_rare_to_common/max(1,tot_z)*100:.2f}%)")
    rates = ak_pos_surv[:, 0] / np.maximum(1, ak_pos_surv[:, 1])
    vals = " ".join(f"{r*100:4.1f}%" for r in rates)
    print(f"  Answer-Key Serial Position Curve: {vals} (Edge-Mid={(0.5*(rates[0]+rates[-1]) - rates[3:7].mean())*100:+.2f} pts)")
    rr = ak_eye[0] / max(1, ak_eye[1]) * 100
    cr = ak_eye[2] / max(1, ak_eye[3]) * 100
    print(f"  Answer-Key Eyeskip (Homoeoteleuton): rep-span drop={rr:.2f}% (n={ak_eye[1]:,}) vs ctrl={cr:.2f}% (n={ak_eye[3]:,}) Ratio={rr/max(cr,1e-6):.2f}x")


if __name__ == "__main__":
    main()
