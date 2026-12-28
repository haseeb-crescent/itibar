"""Parse downloaded OpenITI external books into structured reports with Quran masking and 50% holdout lock.

Outputs:
  - hunt/local/firewall_cache/quran_ngrams.pkl (normalized Quran 3-grams & 4-grams)
  - hunt/local/firewall_cache/external_reports.parquet

Holdout rule (pre-committed in NOTEBOOK.md & hunt/firewall/lib/vault.py):
  For every external book except `idah` (Rajani 2021 calibration benchmark):
      is_holdout = (zlib.crc32(f"{book_key}::{section_id}".encode("utf-8")) % 2 == 0)
"""
from __future__ import annotations

import json
import pathlib
import pickle
import re
import time
from collections import Counter

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from hunt.firewall.lib.data import norm_ar_tokens
from hunt.firewall.lib.vault import CACHE_DIR, EXT_DIR, is_ext_holdout

# OpenITI markup cleaners
_MILESTONE_RE = re.compile(r"\bms\d+\b")
_PAGE_RE = re.compile(r"PageV\w+P\w+")
_FOOTNOTE_RE = re.compile(r"\(\s*[¬\-]?\s*[0-9٠-٩]+\s*\)|\[\s*[0-9٠-٩]+\s*\]|/\s*[0-9٠-٩]+\s*/")
_OPENITI_TAGS_RE = re.compile(r"###\s*\|+\s*(?:AUTO|CHECK)?")
_TILDE_RE = re.compile(r"^~~", re.M)
_SHIA_SALAM_ABBREV = re.compile(r"\b(?:صلع|صلعم|صلى|رض|ره)\b|\(\s*ع\s*\)|(?<=\s)ع(?=\s+(?:قال|انه|أن))")


def clean_openiti_text(s: str) -> str:
    s = _MILESTONE_RE.sub(" ", s)
    s = _PAGE_RE.sub(" ", s)
    s = _FOOTNOTE_RE.sub(" ", s)
    s = _SHIA_SALAM_ABBREV.sub(" ", s)
    s = s.replace("~~", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_quran_mask() -> tuple[set[tuple[str, ...]], set[tuple[str, ...]]]:
    """Load Tanzil Quran text from OpenITI and build exact normalized 3-gram & 4-gram sets."""
    qpath = EXT_DIR / "quran_tanzil.txt"
    txt = qpath.read_text(encoding="utf-8", errors="replace")
    pos = txt.find("#META#Header#End#")
    body = txt[pos + 17 :] if pos >= 0 else txt
    q4: set[tuple[str, ...]] = set()
    q3: set[tuple[str, ...]] = set()
    all_toks: list[str] = []
    for line in body.splitlines():
        if line.startswith("#META#") or line.startswith("###"):
            continue
        clean = clean_openiti_text(re.sub(r"^#\s*", "", line))
        toks = norm_ar_tokens(clean, strip_sectarian_honorifics=False)
        if not toks:
            continue
        all_toks.extend(toks)
        for i in range(len(toks) - 3):
            q4.add(tuple(toks[i : i + 4]))
        for i in range(len(toks) - 2):
            q3.add(tuple(toks[i : i + 3]))
    # Also across line wraps
    for i in range(len(all_toks) - 3):
        q4.add(tuple(all_toks[i : i + 4]))
    print(f"Quran mask built: {len(all_toks):,} tokens, {len(q4):,} 4-grams, {len(q3):,} 3-grams")
    with open(CACHE_DIR / "quran_ngrams.pkl", "wb") as f:
        pickle.dump({"q4": q4, "q3": q3}, f)
    return q4, q3


def mask_quran_tokens(toks: list[str], q4: set[tuple[str, ...]], q3: set[tuple[str, ...]]) -> list[str]:
    """Mask any token covered by a Quranic 4-gram (or Quranic 3-gram adjacent to another Quranic 3-gram)."""
    n = len(toks)
    if n < 3:
        return list(toks)
    is_q = [False] * n
    for i in range(n - 3):
        if tuple(toks[i : i + 4]) in q4:
            is_q[i] = is_q[i + 1] = is_q[i + 2] = is_q[i + 3] = True
    # Also mask contiguous runs of >=2 overlapping Quranic 3-grams (length >=4 covered) or isolated 3-grams of len>=4 chars each
    for i in range(n - 2):
        if tuple(toks[i : i + 3]) in q3:
            if all(len(w) >= 4 for w in toks[i : i + 3]):
                is_q[i] = is_q[i + 1] = is_q[i + 2] = True
    return [toks[i] for i in range(n) if not is_q[i]]


# Isnād / matn splitter heuristic:
# Find the end of the transmission chain (last occurrence within first 45% of text of a clear matn-opening verb/marker)
_ISNAD_TRIGGERS = re.compile(
    r"(?:قال\s*[:،]|قالت\s*[:،]|يقول\s*[:،]|أنه\s+قال\s*[:،]?|أن\s+رسول\s+الله|أن\s+النبي|سمعت\s+أبا\s+عبد\s+الله|"
    r"سمعت\s+أبا\s+جعفر|سألت\s+أبا\s+عبد\s+الله|سألت\s+أبا\s+جعفر|سئل\s+أبو\s+عبد\s+الله|سئل\s+عن|"
    r"قال\s+رسول\s+الله|قال\s+أبو\s+عبد\s+الله|قال\s+أبو\s+جعفر|قال\s+أمير\s+المؤمنين|قال\s+علي|"
    r"كتب\s+إلى|سألته\s+عن|قلت\s+لأبي|قلت\s+له\s*[:،]|«)"
)
_CHAIN_WORDS = {"عن", "حدثنا", "حدثني", "اخبرنا", "اخبرني", "انبانا", "بن", "ابن", "ابي", "ابو", "وعنه", "وباسناده", "منه"}


def split_isnad_matn(text: str) -> tuple[str, str]:
    """Split a raw cleaned Arabic report into (isnad_part, matn_part).

    Careful not to over-strip short reports or reports without chains (like Da'a'im).
    """
    # If guillemets «...» enclose a substantial quote (>20 chars), everything before « is isnad/context
    if "«" in text and "»" in text:
        idx = text.find("«")
        if 5 <= idx <= int(len(text) * 0.65):
            return text[:idx].strip(), text[idx:].strip()

    # Check if opening looks like an isnad (contains عن / حدثنا / أخبرنا / روى / وفيه within first 120 chars)
    head = text[: min(len(text), 280)]
    if not re.search(r"\b(?:عن|حدثنا|حدثني|أخبرنا|أخبرني|روينا|روى|رواية|كتاب|جامع|بإسناده)\b", head):
        return "", text

    # Find the matn opening trigger in the first 55% of text (max 380 chars)
    limit = min(len(text), max(180, int(len(text) * 0.55)), 420)
    matches = list(_ISNAD_TRIGGERS.finditer(text[:limit]))
    if not matches:
        return "", text

    # Take the LAST chain-ending "قال:" / "سألت" / "أن رسول الله" before actual matn starts,
    # stopping if there is >60 chars without chain words between two matches.
    chosen = matches[0]
    for m in matches[1:]:
        gap = text[chosen.end() : m.start()]
        gap_toks = norm_ar_tokens(gap)
        # If gap still looks like chain continuations (عن / قال / حدثنا / بن / ابي) and short (<14 words), advance!
        if len(gap_toks) <= 14 and any(w in _CHAIN_WORDS or w in ("قال", "رسول", "النبي", "عبد", "جعفر", "علي") for w in gap_toks):
            chosen = m
        else:
            break

    # Include "أن رسول الله / سألت / سئل / قلت" inside matn if it introduces the content,
    # otherwise start matn right after "قال:" / "يقول:"
    tok_match = chosen.group(0)
    if tok_match.startswith(("قال", "قالت", "يقول", "أنه قال", "«")):
        cut = chosen.end()
    else:
        cut = chosen.start()
    isnad = text[:cut].strip()
    matn = text[cut:].strip()
    if len(norm_ar_tokens(matn)) < 4:
        return "", text
    return isnad, matn


def parse_idah(body: str) -> list[dict]:
    """Specialized high-precision splitter for al-Qadi al-Nucman's Kitab al-Idah.

    In Idah, multiple reports are often packed into a single OpenITI paragraph separated by
    citation phrases like 'وفيه عن', 'وفي جامع ...', 'وفي كتاب ...', 'ففي كتاب ...', 'وروى ...'.
    """
    sections = []
    cur_sec_idx = 0
    cur_sec_title = "intro"
    cur_buf: list[str] = []

    def flush_sec():
        if cur_buf:
            sections.append((cur_sec_idx, cur_sec_title, "\n".join(cur_buf)))
            cur_buf.clear()

    for line in body.splitlines():
        if line.startswith("###"):
            flush_sec()
            cur_sec_idx += 1
            cur_sec_title = clean_openiti_text(_OPENITI_TAGS_RE.sub("", line))
        else:
            cur_buf.append(line)
    flush_sec()

    # Citation boundary regex inside Idah
    cite_re = re.compile(
        r"(?=(?:^|[.،؛\n»]\s*)(?:وفيه\s+عن|وفيه\s+رواية|وفي\s+جامع|وفي\s+كتاب|ففي\s+كتاب|ففي\s+جامع|"
        r"وفي\s+حديث|وفي\s+مسائل|ومن\s+كتاب|ومن\s+جامع|وروى\s+(?:أهل|عن|في|أصحاب|غير)|"
        r"وروي\s+عن|وقد\s+جاء\s+حديث|عن\s+(?:زيد|جميل|عبيد|حسين|محمد|علي|جعفر|أبي|ابن)))"
    )

    records = []
    idx = 0
    for sec_idx, sec_title, sec_body in sections:
        # Join wrapped lines cleanly per paragraph
        paras = re.split(r"\n#\s+", "\n" + sec_body)
        for p in paras:
            p_clean = clean_openiti_text(re.sub(r"^#\s*", "", p))
            if len(p_clean) < 25:
                continue
            chunks = cite_re.split(p_clean)
            for ch in chunks:
                ch = ch.strip(" .،؛-")
                if len(ch) < 25:
                    continue
                idx += 1
                isnad, matn = split_isnad_matn(ch)
                records.append({
                    "report_idx": idx,
                    "section_id": f"sec_{sec_idx:04d}",
                    "section_title": sec_title[:120],
                    "raw_text": ch,
                    "isnad_text": isnad,
                    "matn_text": matn,
                })
    return records


def parse_numbered_or_para_book(book_key: str, body: str) -> list[dict]:
    """Universal parser for OpenITI hadith/fiqh books (kafi, faqih, dacaim, basair, mahasin, etc.)."""
    records = []
    cur_sec_idx = 0
    cur_sec_title = "sec_0000"
    sec_report_counter = 0

    # Special handling for Basair which uses inline "(1) حدثنا ... (2) حدثنا ..." and "2 - باب (...)"
    if book_key == "basair":
        # Skip modern editor preface before first باب or "الجزء الأول"
        m_start = re.search(r"الجزء\s+الأول|1\s*-\s*باب|باب\s+في\s+العلم", body)
        if m_start:
            body = body[m_start.start() :]
        full = clean_openiti_text(re.sub(r"^#\s*", " ", body, flags=re.M))
        # Split on inline chapter headings: "N - باب ..."
        parts = re.split(r"(?=\b[0-9]+\s*-\s*باب\s)", full)
        idx = 0
        for part in parts:
            part = part.strip()
            if not part:
                continue
            cur_sec_idx += 1
            m_hdr = re.match(r"([0-9]+\s*-\s*باب\s+[^(\n]{2,80})", part)
            sec_title = m_hdr.group(1).strip() if m_hdr else f"sec_{cur_sec_idx:04d}"
            # Split into reports on numbered markers "(1) " or "حدثنا " after punctuation
            # Wait: footnote numbers were stripped! Let's re-parse basair BEFORE stripping (1) markers!
            break

    if book_key == "basair":
        # Re-run cleanly preserving "(1) " as report delimiter before footnote stripping!
        m_start = re.search(r"الجزء\s+الأول|1\s*-\s*باب|باب\s+في\s+العلم", body)
        if m_start:
            body = body[m_start.start() :]
        body_clean = _MILESTONE_RE.sub(" ", _PAGE_RE.sub(" ", body)).replace("~~", " ")
        body_clean = re.sub(r"^#\s*", " ", body_clean, flags=re.M)
        body_clean = re.sub(r"\s+", " ", body_clean)
        parts = re.split(r"(?=\b[0-9]+\s*-\s*\(?\s*باب\s)", body_clean)
        idx = 0
        for part in parts:
            part = part.strip()
            if len(part) < 30:
                continue
            cur_sec_idx += 1
            m_hdr = re.match(r"([0-9]+\s*-\s*\(?\s*باب\s+[^\d]{2,90}?)(?=\s*\(\s*1\s*\)|\s*حدثنا)", part)
            sec_title = m_hdr.group(1).strip() if m_hdr else part[:60]
            sub_reps = re.split(r"\(\s*[0-9]+\s*\)\s*", part)
            for rep in sub_reps:
                rep_c = clean_openiti_text(rep)
                if len(rep_c) < 25:
                    continue
                idx += 1
                isnad, matn = split_isnad_matn(rep_c)
                records.append({
                    "report_idx": idx,
                    "section_id": f"sec_{cur_sec_idx:04d}",
                    "section_title": sec_title[:120],
                    "raw_text": rep_c,
                    "isnad_text": isnad,
                    "matn_text": matn,
                })
        return records

    # General parser for all other OpenITI books
    # Detect whether the book uses numbered reports (`# 12 - ...`)
    has_numbered = book_key in ("kafi", "faqih", "mahasin", "qurb")
    num_re = re.compile(r"^#\s*[0-9٠-٩]+\s*[-ـ\.]\s*")
    bab_para_re = re.compile(r"^#\s*(?:\*\s*)?(?:[0-9٠-٩]+\s*[-ـ\.]\s*)?(?:باب|كتاب|فصل|ذكر|مسألة)\b")

    # Skip modern editor intro pages (`PageV0MP...`) if present
    lines = body.splitlines()
    start_i = 0
    if book_key in ("kafi", "mahasin", "faqih", "qurb", "sulaym"):
        # Skip until first main body marker (past Volume 0 / مقدمة PageV0MP)
        for i, ln in enumerate(lines):
            if "PageV01P" in ln or (book_key == "kafi" and "(كتاب العقل والجهل)" in ln):
                start_i = i
                break

    cur_rep_lines: list[str] = []
    idx = 0

    def flush_rep():
        nonlocal idx, sec_report_counter, cur_sec_idx
        if not cur_rep_lines:
            return
        raw = clean_openiti_text(" ".join(cur_rep_lines))
        cur_rep_lines.clear()
        if len(raw) < 25:
            return
        # If a book has very few explicit sections (e.g. qurb/sulaym), group into deterministic 25-report blocks
        # so the 50/50 holdout still has dozens of independent thematic blocks.
        if book_key in ("qurb", "sulaym"):
            sec_id = f"blk_{(idx // 25):04d}"
        else:
            sec_id = f"sec_{cur_sec_idx:04d}"
        idx += 1
        sec_report_counter += 1
        isnad, matn = split_isnad_matn(raw)
        records.append({
            "report_idx": idx,
            "section_id": sec_id,
            "section_title": cur_sec_title[:120],
            "raw_text": raw,
            "isnad_text": isnad,
            "matn_text": matn,
        })

    for ln in lines[start_i:]:
        s = ln.strip()
        if not s:
            continue
        if s.startswith("###"):
            flush_rep()
            hdr = clean_openiti_text(_OPENITI_TAGS_RE.sub("", s))
            if hdr and hdr != "*":
                cur_sec_idx += 1
                cur_sec_title = hdr
            continue
        if _PAGE_RE.fullmatch(s):
            continue

        # Inline bab heading in books without ### headers
        if not s.startswith("~~") and bab_para_re.match(s) and len(s) < 110:
            flush_rep()
            cur_sec_idx += 1
            cur_sec_title = clean_openiti_text(re.sub(r"^#\s*", "", s))
            continue

        if has_numbered:
            if num_re.match(s):
                flush_rep()
                cur_rep_lines.append(num_re.sub("", s))
            elif s.startswith("# "):
                # Could be continuation paragraph of a multi-paragraph hadith, OR an unnumbered hadith
                # If current buffer is already long (>150 chars) and new para starts with chain/quote, flush!
                body_s = s[2:].strip()
                if cur_rep_lines and re.match(r"^(?:وعنه|وبإسناده|علي بن|محمد بن|أحمد بن|عدة من|الحسين بن|حدثنا|أخبرنا|روى|وروى|قال أبو)", body_s):
                    flush_rep()
                cur_rep_lines.append(body_s)
            else:
                cur_rep_lines.append(s)
        else:
            if s.startswith("# "):
                flush_rep()
                cur_rep_lines.append(s[2:].strip())
            else:
                cur_rep_lines.append(s)
    flush_rep()
    return records


def main() -> None:
    t0 = time.time()
    q4, q3 = build_quran_mask()
    manifest = json.loads((EXT_DIR / "manifest.json").read_text(encoding="utf-8"))

    all_rows = []
    print("\nParsing 13 downloaded OpenITI books (strict 50% chapter-level holdout enforced)...")
    print(f"{'Book':24s} {'Comm':11s} {'Reps':>7s} {'Secs':>6s} {'Open':>7s} {'Hold':>7s} {'MedTok':>6s} {'MedNQ':>6s}")
    print("-" * 82)
    for item in manifest:
        key = item["key"]
        if key == "quran_tanzil":
            continue
        txt = (EXT_DIR / f"{key}.txt").read_text(encoding="utf-8", errors="replace")
        pos = txt.find("#META#Header#End#")
        body = txt[pos + 17 :] if pos >= 0 else txt

        if key == "idah":
            recs = parse_idah(body)
        else:
            recs = parse_numbered_or_para_book(key, body)

        book_rows = []
        secs = set()
        n_open = 0
        n_hold = 0
        for r in recs:
            all_toks = norm_ar_tokens(r["raw_text"], strip_sectarian_honorifics=True)
            matn_toks = norm_ar_tokens(r["matn_text"], strip_sectarian_honorifics=True)
            if len(matn_toks) < 5:
                continue
            nq_toks = mask_quran_tokens(matn_toks, q4, q3)
            hold = False if not item["holdout"] else is_ext_holdout(key, r["section_id"])
            if hold:
                n_hold += 1
            else:
                n_open += 1
            secs.add(r["section_id"])
            book_rows.append({
                "book_key": key,
                "community": item["community"],
                "death_ah": int(item["death_ah"]),
                "report_idx": int(r["report_idx"]),
                "section_id": r["section_id"],
                "section_title": r["section_title"],
                "is_holdout": bool(hold),
                "raw_text": r["raw_text"][:4000],
                "isnad_text": r["isnad_text"][:800],
                "matn_text": r["matn_text"][:3500],
                "all_tokens": all_toks,
                "matn_tokens": matn_toks,
                "non_quran_tokens": nq_toks,
                "n_matn": len(matn_toks),
                "n_non_quran": len(nq_toks),
            })

        med_t = int(pd.Series([x["n_matn"] for x in book_rows]).median()) if book_rows else 0
        med_nq = int(pd.Series([x["n_non_quran"] for x in book_rows]).median()) if book_rows else 0
        print(f"{key:24s} {item['community']:11s} {len(book_rows):7,d} {len(secs):6,d} {n_open:7,d} {n_hold:7,d} {med_t:6d} {med_nq:6d}")
        all_rows.extend(book_rows)

    df = pd.DataFrame(all_rows)
    out_pq = CACHE_DIR / "external_reports.parquet"
    df.to_parquet(out_pq, index=False)
    print(f"\nSaved {len(df):,} total external reports ({(~df['is_holdout']).sum():,} open / {df['is_holdout'].sum():,} locked holdout) to {out_pq} in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
