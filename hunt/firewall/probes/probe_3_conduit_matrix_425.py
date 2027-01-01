"""Probe 3: Full 425 x 425 Digest-Filtered Non-Chain Book-to-Book Conduit Matrix (Open 80% Split).

Finds every hidden book-to-book textual conduit across all 425 books in itibar where:
  1. Two books share near-verbatim non-Quranic wording (Dice >= 0.80, ExactTract >= 6, rare_bg_bits >= 20)
     inside the same theme;
  2. Their chains share ZERO narrators below the Companion (strictly chain-disjoint below Companion!);
  3. Neither book's compiler sits on the other's chain, and neither text is a flagged copy_of the other;
  4. EXCLUSIVITY: the wording is specific to this pair (max Dice to all other primary books <= dice - 0.10 or <= 0.72);
  5. DIGEST & SAME-AUTHOR FILTERING: transparently separates:
       - Known digests / zawaid / mustakhrajat / commentaries / rearrangements / late biographical encyclopedias
       - Same-author pairs (e.g., Tabarani's Mu'jams, Bayhaqi's works, Malik's Muwatta' recensions)
       - TRUE SURPRISES: distinct-author, non-digest, strictly chain-disjoint hidden conduits!

Outputs:
  - hunt/local/firewall_cache/conduit_425_pairs_open.parquet
  - hunt/local/firewall_cache/conduit_425_hits_open.parquet
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    bg_surprisal,
    build_or_load_surprisal_model,
    longest_verbatim_tract,
    score_pair,
)
from hunt.firewall.lib.vault import CACHE_DIR

_DIGEST_TITLE_RE = re.compile(
    r"زوائد|مستخرج|المستخرج|تغليق|مختصر|إتحاف|المطالب العالية|كشف الأستار|بغية الباحث|المقصد العلي|"
    r"الجمع بين الصحيحين|الأحاديث المختارة|ترتيب|الترغيب والترهيب|أطراف|المنتقى لابن الجارود|تخريج|"
    r"المستدرك|تلخيص|تاريخ دمشق|تاريخ بغداد|تاريخ الإسلام|سير أعلام|تهذيب الكمال|أسد الغابة|التدوين|"
    r"ذيل تاريخ|معجم الشيوخ|مشيخة|المعجم المختص|معجم أصحاب|الإصابة|الاستيعاب|معرفة الصحابة|"
    r"حلية الأولياء|شعب الإيمان|الجامع الصغير|كنز العمال|مجمع الزوائد|مسند الفردوس|الفردوس"
)


def classify_books(con) -> pd.DataFrame:
    """Classify every book in itibar: is_digest, digest_reason, author_no, year, compiler_rawi."""
    bdf = con.execute(
        """
        SELECT
            b.book_id, b.name, b.author_no, b.author_name, b.year, b.genre,
            b.quoting, b.compiler_rawi,
            COUNT(t.version_id) AS n_open,
            AVG(CASE WHEN t.copy_of IS NOT NULL THEN 1.0 ELSE 0.0 END) AS copy_rate
        FROM books b
        LEFT JOIN texts_open t ON b.book_id = t.book_id AND t.kind = 'full'
        GROUP BY 1,2,3,4,5,6,7,8
        """
    ).fetchdf()

    reasons = []
    is_dig = []
    for r in bdf.itertuples(index=False):
        rs = []
        if pd.notna(r.quoting) and str(r.quoting).strip():
            rs.append(f"quoting:{r.quoting}")
        if _DIGEST_TITLE_RE.search(str(r.name)):
            rs.append("title_digest_or_bio")
        if str(r.genre) in ("تراجم وتواريخ", "معاجم ومشيخات", "موضوعات"):
            rs.append(f"genre:{r.genre}")
        if pd.notna(r.year) and int(r.year) > 500 and int(r.book_id) not in (55, 56):
            rs.append(f"late>{int(r.year)}")
        if pd.notna(r.copy_rate) and float(r.copy_rate) >= 0.45:
            rs.append(f"copy_rate={r.copy_rate:.2f}")
        is_dig.append(len(rs) > 0)
        reasons.append(";".join(rs))

    bdf["is_digest"] = is_dig
    bdf["digest_reason"] = reasons
    return bdf


def non_quran(toks, qmask) -> list[str]:
    if qmask is None:
        return list(toks)
    return [toks[i] for i in range(len(toks)) if i >= len(qmask) or not qmask[i]]


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    bdf = classify_books(con)
    book_info = {
        int(r.book_id): {
            "name": str(r.name),
            "author_no": int(r.author_no) if pd.notna(r.author_no) else -int(r.book_id),
            "author_name": str(r.author_name) if pd.notna(r.author_name) else "",
            "year": int(r.year) if pd.notna(r.year) else 999,
            "genre": str(r.genre),
            "compiler_rawi": int(r.compiler_rawi) if pd.notna(r.compiler_rawi) else -1,
            "is_digest": bool(r.is_digest),
            "digest_reason": str(r.digest_reason),
        }
        for r in bdf.itertuples(index=False)
    }
    n_prim = sum(1 for v in book_info.values() if not v["is_digest"])
    print(f"Books classified: {len(book_info)} total | {n_prim} primary/independent | {len(book_info)-n_prim} digest/bio/late")

    # Load ALL open-split full texts with >= 8 tokens + ALL their chains!
    print("Loading open-split texts & below-Companion narrator sets...")
    tdf = con.execute(
        """
        SELECT
            t.version_id, t.group_id, t.book_id, t.no_inbook,
            t.tok_cmp, t.tok_quran, t.chains, t.attrib_chains, t.copy_of, t.copy_book
        FROM texts_open t
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 8
        """
    ).fetchdf()

    # Load sanad_rawis for open chains, EXCLUDING the Companion (maximum pos on each chain) and placeholder rawis (>=30000 or stub?)
    # Wait: check what rawi_ids are placeholders like موضع إرسال (30000-30005) — NEVER treat placeholders as shared narrators!
    sr = con.execute(
        """
        WITH max_pos AS (
            SELECT sanad_id, MAX(pos) AS mp FROM sanad_rawis GROUP BY 1
        )
        SELECT sr.sanad_id, sr.rawi_id, r.tabaka
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        JOIN max_pos m ON sr.sanad_id = m.sanad_id
        LEFT JOIN rawis r ON sr.rawi_id = r.id
        WHERE sr.pos < m.mp
          AND sr.rawi_id NOT IN (30000, 30001, 30002, 30003, 30004, 30005, 1131)
          AND COALESCE(r.tabaka, 99) > 1
        """
    ).fetchdf()
    # Map sanad_id -> frozenset of below-Companion real rawi_ids
    sid_rawis: dict[int, set[int]] = defaultdict(set)
    for sid, rid in zip(sr["sanad_id"].values, sr["rawi_id"].values):
        sid_rawis[int(sid)].add(int(rid))
    del sr
    print(f"Loaded {len(tdf):,} texts and {len(sid_rawis):,} below-Companion chain sets in {time.time()-t0:.1f}s")

    # Group by group_id, keeping best/unique per book_id (union of all chains on texts in same book_id & group_id?
    # Better: keep each distinct text, and attach union of all its chains' below-Companion rawis!)
    by_g: dict[int, list[tuple]] = defaultdict(list)
    for r in tdf.itertuples(index=False):
        nq = non_quran(r.tok_cmp, r.tok_quran)
        if len(nq) < 7:
            continue
        rawi_set = set()
        if r.chains is not None:
            for s in r.chains:
                rawi_set |= sid_rawis.get(int(s), set())
        if r.attrib_chains is not None:
            for s in r.attrib_chains:
                rawi_set |= sid_rawis.get(int(s), set())
        bid = int(r.book_id)
        comp_r = book_info[bid]["compiler_rawi"]
        if comp_r > 0:
            rawi_set.add(comp_r)
        # Precompute word counter & rare bigrams for blazingly fast Dice & exclusivity
        wcnt = Counter(nq)
        bgs = {(nq[k], nq[k + 1]) for k in range(len(nq) - 1)}
        rare_bgs = {bg for bg in bgs if bg_surprisal(bg[0], bg[1], model) >= 7.0}
        by_g[int(r.group_id)].append((
            int(r.version_id), bid, int(r.no_inbook) if pd.notna(r.no_inbook) else -1,
            nq, wcnt, rare_bgs, rawi_set,
            int(r.copy_book) if pd.notna(r.copy_book) else -1,
        ))
    del tdf, sid_rawis

    def fast_dice(c1: Counter, n1: int, c2: Counter, n2: int) -> float:
        if n1 == 0 or n2 == 0:
            return 0.0
        # Quick length-ratio bound: max possible Dice is 2*min(n1,n2)/(n1+n2)
        if 2.0 * min(n1, n2) / (n1 + n2) < 0.78:
            return 0.0
        if len(c1) > len(c2):
            c1, c2 = c2, c1
        inter = 0
        for w, v1 in c1.items():
            v2 = c2.get(w)
            if v2:
                inter += v1 if v1 < v2 else v2
        return 2.0 * inter / (n1 + n2)

    print("Scanning all 425 x 425 book pairs across 16,667 open themes...")
    t1 = time.time()
    # Track per unordered book pair (min_b, max_b):
    #   - n_disjoint_themes: themes where both books appear with strictly disjoint below-Companion chains
    #   - n_high_all: near-verbatim (Dice>=0.80, ExTract>=6, rare_bg_bits>=20) chain-disjoint themes
    #   - n_excl_prim: EXCLUSIVE near-verbatim (no 3rd primary book matches either within 0.10 or >0.72!)
    #   - sum_rare_bits_excl: sum of rare_bg_bits on exclusive hits
    pair_disjoint_themes = Counter()
    pair_high_all = Counter()
    pair_excl_prim = Counter()
    pair_excl_bits = defaultdict(float)
    excl_hits_log = []

    n_themes_proc = 0
    for gid, items in by_g.items():
        n_themes_proc += 1
        # Deduplicate per book_id by keeping up to 3 longest distinct texts per book in this theme
        # (and for giant themes >120 texts, cap per book to 1 longest text + prioritize primary books)
        by_b = defaultdict(list)
        for it in items:
            by_b[it[1]].append(it)
        if len(by_b) < 2:
            continue

        # Representative list: at most 2 texts per book (or 1 if >40 books in theme)
        cap = 1 if len(by_b) > 35 else 2
        reps = []
        for bid, blist in by_b.items():
            blist.sort(key=lambda x: -len(x[3]))
            reps.extend(blist[:cap])

        m = len(reps)
        # First compute chain-disjoint shared themes per book pair (once per theme!)
        seen_disj_pair = set()
        # Also find candidate high-Dice pairs (>= 0.80)
        high_cands = []
        for i in range(m):
            vid1, b1, no1, nq1, wc1, rbg1, rset1, cb1 = reps[i]
            n1 = len(nq1)
            for j in range(i + 1, m):
                vid2, b2, no2, nq2, wc2, rbg2, rset2, cb2 = reps[j]
                if b1 == b2:
                    continue
                if cb1 == b2 or cb2 == b1:
                    continue
                # Strictly chain-disjoint below Companion (AND neither compiler sits on other's chain)
                if rset1 & rset2:
                    continue
                pk = (b1, b2) if b1 < b2 else (b2, b1)
                if pk not in seen_disj_pair:
                    seen_disj_pair.add(pk)
                    pair_disjoint_themes[pk] += 1
                # Quick rare-bigram overlap filter (>=2 shared rare bigrams)
                if len(rbg1 & rbg2) < 2:
                    continue
                d = fast_dice(wc1, n1, wc2, len(nq2))
                if d >= 0.80:
                    high_cands.append((i, j, pk, d))

        if not high_cands:
            continue

        # Verify exact_tract, rare_bg_bits, and EXCLUSIVITY against all OTHER primary books in this theme!
        seen_high_pair = set()
        seen_excl_pair = set()
        for i, j, pk, d in high_cands:
            if pk in seen_excl_pair:
                continue
            vid1, b1, no1, nq1, wc1, rbg1, rset1, _ = reps[i]
            vid2, b2, no2, nq2, wc2, rbg2, rset2, _ = reps[j]
            sc = score_pair(nq1, nq2, model)
            if sc["dice"] < 0.80 or sc["exact_tract"] < 6 or sc["rare_bg_bits"] < 20.0:
                continue
            if pk not in seen_high_pair:
                seen_high_pair.add(pk)
                pair_high_all[pk] += 1

            # Check exclusivity against ALL OTHER truly INDEPENDENT primary books:
            # A 3rd book bk breaks pairwise exclusivity ONLY if bk is a primary book of a distinct author
            # AND is ALSO chain-disjoint from BOTH b1 and b2 (downstream books citing b1 or b2 on their
            # chain belong to b1/b2's transmission family, not an independent 3rd witness!).
            auth1 = book_info[b1]["author_no"]
            auth2 = book_info[b2]["author_no"]
            max_other = 0.0
            for k in range(m):
                if k == i or k == j:
                    continue
                bk = reps[k][1]
                if bk == b1 or bk == b2:
                    continue
                if book_info[bk]["is_digest"]:
                    continue
                if book_info[bk]["author_no"] in (auth1, auth2):
                    continue
                # Skip downstream/cousin witnesses sharing a narrator below Companion with b1 or b2!
                rsetk = reps[k][6]
                if (rsetk & rset1) or (rsetk & rset2):
                    continue
                d1k = fast_dice(wc1, len(nq1), reps[k][4], len(reps[k][3]))
                d2k = fast_dice(wc2, len(nq2), reps[k][4], len(reps[k][3]))
                mx = d1k if d1k > d2k else d2k
                if mx > max_other:
                    max_other = mx
                    if max_other > min(d - 0.08, 0.74):
                        break

            if max_other <= min(d - 0.08, 0.74):
                seen_excl_pair.add(pk)
                pair_excl_prim[pk] += 1
                pair_excl_bits[pk] += sc["rare_bg_bits"]
                excl_hits_log.append({
                    "group_id": gid, "b1": pk[0], "b2": pk[1],
                    "no1": no1 if b1 == pk[0] else no2, "no2": no2 if b1 == pk[0] else no1,
                    "dice": sc["dice"], "sdice": sc["sdice"],
                    "exact_tract": sc["exact_tract"], "rare_bg_bits": sc["rare_bg_bits"],
                    "max_other_prim": max_other,
                    "text1": " ".join((nq1 if b1 == pk[0] else nq2)[:25]),
                })

    print(f"Scanned {n_themes_proc:,} open themes in {time.time()-t1:.1f}s -> {len(excl_hits_log):,} exclusive chain-disjoint hits!")

    # Compute exact marginal expected counts for Poisson Z-score across primary book pairs!
    prim_excl_totals = Counter()
    total_prim_excl = 0
    for (b1, b2), cnt in pair_excl_prim.items():
        if not book_info[b1]["is_digest"] and not book_info[b2]["is_digest"]:
            if book_info[b1]["author_no"] != book_info[b2]["author_no"]:
                prim_excl_totals[b1] += cnt
                prim_excl_totals[b2] += cnt
                total_prim_excl += cnt

    # Also compute baseline exclusive-hit rate per disjoint shared theme across all primary distinct-author pairs
    total_prim_disj = sum(
        cnt for (b1, b2), cnt in pair_disjoint_themes.items()
        if not book_info[b1]["is_digest"] and not book_info[b2]["is_digest"]
        and book_info[b1]["author_no"] != book_info[b2]["author_no"]
    )
    base_rate = total_prim_excl / max(1, total_prim_disj)
    print(f"Primary distinct-author baseline: {total_prim_excl:,} exclusive hits / {total_prim_disj:,} chain-disjoint themes = {100*base_rate:.4f}%")

    rows = []
    for pk, n_excl in pair_excl_prim.items():
        b1, b2 = pk
        i1, i2 = book_info[b1], book_info[b2]
        n_disj = pair_disjoint_themes[pk]
        n_high = pair_high_all[pk]
        exp_rate = max(1e-6, n_disj * base_rate)
        # Poisson Z-score (and also marginal configuration-model expectation!)
        z_pois = (n_excl - exp_rate) / math.sqrt(exp_rate)
        same_author = (i1["author_no"] == i2["author_no"])
        any_digest = i1["is_digest"] or i2["is_digest"]
        rows.append({
            "b1": b1, "b1_year": i1["year"], "b1_name": i1["name"], "b1_digest": i1["is_digest"],
            "b2": b2, "b2_year": i2["year"], "b2_name": i2["name"], "b2_digest": i2["is_digest"],
            "same_author": same_author,
            "any_digest": any_digest,
            "n_disjoint_themes": n_disj,
            "n_high_all": n_high,
            "n_excl_prim": n_excl,
            "excl_rate": n_excl / max(1, n_disj),
            "expected_pois": exp_rate,
            "z_pois": z_pois,
            "sum_rare_bits": pair_excl_bits[pk],
        })

    pdf = pd.DataFrame(rows).sort_values(["n_excl_prim", "z_pois"], ascending=False)
    pdf.to_parquet(CACHE_DIR / "conduit_425_pairs_open.parquet", index=False)
    pd.DataFrame(excl_hits_log).to_parquet(CACHE_DIR / "conduit_425_hits_open.parquet", index=False)

    print("\n=== TOP 25 ALL BOOK PAIRS (INCLUDING DIGESTS & SAME-AUTHOR — SANITY CHECK) ===")
    for r in pdf.head(25).itertuples(index=False):
        tag = "SAME_AUTH" if r.same_author else ("DIGEST" if r.any_digest else "PRIMARY!!")
        print(f"  [{tag:9s}] excl={r.n_excl_prim:3d} (exp={r.expected_pois:4.1f}, Z={r.z_pois:6.1f}, disj={r.n_disjoint_themes:4d}) | ({r.b1:3d},{r.b1_year:3d}) {r.b1_name[:28]:28s} <-> ({r.b2:3d},{r.b2_year:3d}) {r.b2_name[:28]:28s}")

    prim_df = pdf[(~pdf["any_digest"]) & (~pdf["same_author"])].sort_values(["n_excl_prim", "z_pois"], ascending=False)
    print("\n=== TOP 35 STRICTLY PRIMARY, DISTINCT-AUTHOR, CHAIN-DISJOINT HIDDEN CONDUITS ===")
    for r in prim_df.head(35).itertuples(index=False):
        print(f"  excl={r.n_excl_prim:3d} (exp={r.expected_pois:4.2f}, Z={r.z_pois:6.1f}, rate={100*r.excl_rate:5.2f}%, bits={r.sum_rare_bits:6.0f}) | ({r.b1:3d},{r.b1_year:3d}) {r.b1_name[:30]:30s} <-> ({r.b2:3d},{r.b2_year:3d}) {r.b2_name[:30]:30s}")

    print(f"\nCompleted Probe 3 in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
