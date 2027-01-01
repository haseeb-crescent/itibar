"""Parse Phase 2 unseen OpenITI texts + apparatus-stripped 200 AH Mudawwana al-Kubra.

Outputs:
  - hunt/local/firewall_cache/external_reports_p2.parquet

All 6 texts carry strict deterministic 50% chapter-level holdout locks via `is_ext_holdout(book_key, section_id)`.
Their holdout halves stay strictly LOCKED until Phase 2 pre-registration & one-shot verification!
"""
from __future__ import annotations

import pickle
import re
import time
import random

import pandas as pd

from hunt.firewall.lib.data import norm_ar_tokens
from hunt.firewall.lib.vault import CACHE_DIR, EXT_DIR, is_ext_holdout
from hunt.firewall.scripts.parse_external import (
    _OPENITI_TAGS_RE,
    _PAGE_RE,
    clean_openiti_text,
    mask_quran_tokens,
    split_isnad_matn,
)


def parse_tusi_hadith_book(body: str) -> list[dict]:
    """Extract strictly `### $` hadith records (excluding al-Tusi's `#` fiqh commentary)."""
    records = []
    cur_sec_idx = 0
    cur_sec_title = "sec_0000"
    cur_buf: list[str] = []
    in_hadith = False
    idx = 0

    def flush():
        nonlocal idx, in_hadith
        if not cur_buf:
            return
        raw = clean_openiti_text(" ".join(cur_buf))
        cur_buf.clear()
        in_hadith = False
        # Strip leading hadith numbering like "(410) 101 " or "- 3 "
        raw = re.sub(r"^(?:[-ـ\s]*[0-9٠-٩]+\s*[-ـ\.]?\s*)+", "", raw).strip()
        if len(raw) < 25:
            return
        idx += 1
        isnad, matn = split_isnad_matn(raw)
        records.append({
            "report_idx": idx,
            "section_id": f"sec_{cur_sec_idx:04d}",
            "section_title": cur_sec_title[:120],
            "raw_text": raw,
            "isnad_text": isnad,
            "matn_text": matn,
        })

    for ln in body.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("### $"):
            flush()
            in_hadith = True
            cur_buf.append(s[5:].strip())
        elif s.startswith("###"):
            flush()
            hdr = clean_openiti_text(_OPENITI_TAGS_RE.sub("", s))
            if hdr and hdr != "*":
                cur_sec_idx += 1
                cur_sec_title = hdr
        elif s.startswith("# PageV") or _PAGE_RE.fullmatch(s):
            continue
        elif s.startswith("# "):
            # Could be page-wrapped continuation of the hadith if previous line didn't end with period,
            # OR al-Tusi's own commentary ("فمعناه...", "فيحتمل...", "لا ينافي...").
            body_s = s[2:].strip()
            if in_hadith and cur_buf and not cur_buf[-1].rstrip().endswith((".", "؟", "!", ")")) and not re.match(
                r"^(?:فمعناه|فيحتمل|لا ينافي|ولا ينافي|الوجه في|قال الشيخ|ثم قال|فقد مضى|والذي|وإنما|أقول|قلت|فهذا|وهذا)", body_s
            ):
                cur_buf.append(body_s)
            else:
                flush()
        elif in_hadith:
            cur_buf.append(s)
    flush()
    return records


def parse_sharh_akhbar(body: str) -> list[dict]:
    """Parse al-Qadi al-Nucman's Sharh al-Akhbar keeping numbered reports `(N) ...`."""
    records = []
    cur_sec_idx = 0
    cur_sec_title = "sec_0000"
    cur_buf: list[str] = []
    idx = 0
    num_re = re.compile(r"^#\s*\(\s*[0-9٠-٩]+\s*\)\s*")

    def flush():
        nonlocal idx
        if not cur_buf:
            return
        raw = clean_openiti_text(" ".join(cur_buf))
        cur_buf.clear()
        if len(raw) < 25:
            return
        idx += 1
        isnad, matn = split_isnad_matn(raw)
        records.append({
            "report_idx": idx,
            "section_id": f"sec_{cur_sec_idx:04d}",
            "section_title": cur_sec_title[:120],
            "raw_text": raw,
            "isnad_text": isnad,
            "matn_text": matn,
        })

    for ln in body.splitlines():
        s = ln.strip()
        if not s or _PAGE_RE.fullmatch(s) or s.startswith("# PageV"):
            continue
        if s.startswith("###"):
            flush()
            hdr = clean_openiti_text(_OPENITI_TAGS_RE.sub("", s))
            if hdr and hdr != "*":
                cur_sec_idx += 1
                cur_sec_title = hdr
        elif num_re.match(s):
            flush()
            cur_buf.append(num_re.sub("", s))
        elif s.startswith("# "):
            # Only append if not obvious author commentary; flush on new paragraph if buffer large
            body_s = s[2:].strip()
            if cur_buf and len(" ".join(cur_buf)) > 200:
                flush()
            cur_buf.append(body_s)
        else:
            cur_buf.append(s)
    flush()
    return records


def parse_saduq_book(body: str, book_key: str) -> list[dict]:
    """Parse Ibn Babawayh's al-Khisal and al-Amali numbered reports."""
    records = []
    cur_sec_idx = 0
    cur_sec_title = "sec_0000"
    cur_buf: list[str] = []
    idx = 0
    num_re = re.compile(r"^#\s*[0-9٠-٩]+(?:\s*/\s*[0-9٠-٩]+)?\s*[-ـ\.]\s*")

    def flush():
        nonlocal idx
        if not cur_buf:
            return
        raw = clean_openiti_text(" ".join(cur_buf))
        cur_buf.clear()
        if len(raw) < 25:
            return
        idx += 1
        sec_id = f"sec_{cur_sec_idx:04d}" if cur_sec_idx > 0 else f"blk_{(idx // 25):04d}"
        isnad, matn = split_isnad_matn(raw)
        records.append({
            "report_idx": idx,
            "section_id": sec_id,
            "section_title": cur_sec_title[:120],
            "raw_text": raw,
            "isnad_text": isnad,
            "matn_text": matn,
        })

    for ln in body.splitlines():
        s = ln.strip()
        if not s or _PAGE_RE.fullmatch(s) or s.startswith("# PageV"):
            continue
        if s.startswith("###"):
            flush()
            hdr = clean_openiti_text(_OPENITI_TAGS_RE.sub("", s))
            if hdr and hdr != "*":
                cur_sec_idx += 1
                cur_sec_title = hdr
        elif num_re.match(s):
            flush()
            cur_buf.append(num_re.sub("", s))
        elif s.startswith("# "):
            body_s = s[2:].strip()
            if cur_buf and re.match(r"^(?:حدثنا|حدثني|أخبرنا|أخبرني|روى|وروى|قال\s+المصنف)", body_s):
                flush()
            cur_buf.append(body_s)
        else:
            cur_buf.append(s)
    flush()
    return records


# Modern editor / apparatus markers in Kraken OCR of Mudawwana al-Kubra
_KUBRA_FN_START_RE = re.compile(
    r"^(?:#|~~)?\s*(?:\(?\s*[0-9٠-٩]{0,2}\s*\)?\s*[-ـ\)\.]|\([0-9٠-٩]{0,2}\)\s*[-ـ]|"
    r"قال\s+المرتب|ساقطة\s+من|زيادة\s+من|في\s+(?:الأصل|نسخة|ع\s+وس|ت\s+وب)|انظر\s*[:،]|"
    r"أخرجه\s+(?:البخاري|مسلم|أبو|الترمذي|النسائي|ابن|أحمد|البيهقي|الدارقطني|الدارمي)|"
    r"رواه\s+(?:البخاري|مسلم|أبو|الترمذي|النسائي|ابن|أحمد|الربيع|البيهقي)|"
    r"لم\s+أجده|ذكر\s+البخاري|عند\s+أبي\s+داود|عند\s+الترمذي)"
)
_KUBRA_MODERN_CITE_RE = re.compile(
    r"(?:مسند\s+الربيع|سنن\s+أبي\s+داود|ستن\s+أبي\s+داود|سنن\s+الترمذي|ستن\s+الترمذي|سنن\s+ابن\s+ماجه|سنن\s+النسائي|"
    r"صحيح\s+البخاري|صحيح\s+مسلم|أخرجه\s+البخاري|أخرجه\s+مسلم|أخرجه\s+الترمذي|أخرجه\s+أبو\s+داود|"
    r"ذكر\s+البخاري|للفظ\s+البخاري|عند\s+أبي\s+داود|عند\s+الترمذي|لم\s+أجده|بسند\s+ضعيف|رواه\s+ا[يب]ن\s+أبي\s+شيبة|"
    r"كنز\s+العمال|فتح\s+الباري|شرح\s+النيل|المعجم\s+الكبير|المغني\s+عن\s+حمل|مجمع\s+الزوائد|نيل\s+الأوطار|"
    r"الدرجيني|طبقات\s+المشايخ|أعلام\s+الإباضية|المدونة\s+الكبرى|المدونة\s+الصغرى|بلفظ\s+الربيع|"
    r"قال\s+المرتب|قال\s+المركب|الوارجلاني|نسخة\s+وزارة|حديث\s*[0-9٠-٩]+|ج[0-9٠-٩]\s*[،,]?\s*ص[0-9٠-٩])"
)


def parse_mudawwana_kubra_clean(body: str) -> tuple[list[dict], dict]:
    """Surgically strip the modern editor introduction and per-page footnote apparatus from Mudawwana al-Kubra.

    Splits by `PageV...` pages, drops the entire modern editor preface before the actual book starts,
    and within each page truncates everything from the first footnote block (`(1) - ...`, `قال المرتب`, etc.)
    to the bottom of the page, plus removes any residual paragraph containing modern bibliography citations.
    """
    lines = body.splitlines()
    # Find where the actual 200 AH book begins (after modern editor preface ~line 3600)
    start_line = 3650
    for i in range(3400, min(len(lines), 4500)):
        if "بسم الله الرحمن الرحيم" in lines[i] or "كتاب الوضوء" in lines[i] or "باب الوضوء" in lines[i] or "كتاب الطهارة" in lines[i]:
            start_line = i
            break

    # Split remaining text into OCR pages
    pages: list[list[str]] = []
    cur_p: list[str] = []
    for ln in lines[start_line:]:
        if ln.strip().startswith("PageV"):
            if cur_p:
                pages.append(cur_p)
                cur_p = []
        else:
            cur_p.append(ln)
    if cur_p:
        pages.append(cur_p)

    # For each page, keep ONLY lines above the footnote zone
    clean_lines: list[str] = []
    dropped_fn_lines = 0
    dropped_cite_lines = 0
    for page in pages:
        in_fn = False
        for ln in page:
            s = ln.strip()
            if not s or set(s.replace("~", "").strip()) <= {"=", "-", "_"}:
                continue
            # Standalone page numbers
            if re.fullmatch(r"(?:#|~~)?\s*[0-9٠-٩]{1,4}\s*", s):
                continue
            if _KUBRA_FN_START_RE.match(s):
                in_fn = True
            if in_fn:
                dropped_fn_lines += 1
                continue
            if _KUBRA_MODERN_CITE_RE.search(s):
                dropped_cite_lines += 1
                continue
            clean_lines.append(s)

    # Assemble paragraphs & chapters
    records = []
    cur_sec_idx = 0
    cur_sec_title = "sec_0000"
    cur_buf: list[str] = []
    idx = 0
    hdr_re = re.compile(r"^(?:#|~~)?\s*(?:كتاب|باب|فصل)\s+[^\n]{2,70}$")

    def flush():
        nonlocal idx
        if not cur_buf:
            return
        raw = clean_openiti_text(" ".join(cur_buf))
        cur_buf.clear()
        if len(raw) < 25:
            return
        if _KUBRA_MODERN_CITE_RE.search(raw):
            return
        idx += 1
        sec_id = f"sec_{cur_sec_idx:04d}" if cur_sec_idx > 0 else f"blk_{(idx // 25):04d}"
        isnad, matn = split_isnad_matn(raw)
        records.append({
            "report_idx": idx,
            "section_id": sec_id,
            "section_title": cur_sec_title[:120],
            "raw_text": raw,
            "isnad_text": isnad,
            "matn_text": matn,
        })

    for s in clean_lines:
        if hdr_re.match(s) and len(s) < 90:
            flush()
            cur_sec_idx += 1
            cur_sec_title = clean_openiti_text(re.sub(r"^(?:#|~~)\s*", "", s))
            continue
        if s.startswith("# "):
            flush()
            cur_buf.append(s[2:].strip())
        else:
            cur_buf.append(re.sub(r"^~~\s*", "", s))
    flush()

    # Audit 100 random surviving records for footnote/modern citation traces
    rng = random.Random(42)
    sample = rng.sample(records, min(100, len(records)))
    suspicious = sum(
        1 for r in sample
        if re.search(r"(?:مسند\s+الربيع|أبي\s+داود|البخاري|مسلم|الترمذي|المرتب|نسخة|ساقطة|انظر|ص\s*[0-9])", r["raw_text"])
    )
    audit = {
        "start_line": start_line,
        "pages": len(pages),
        "dropped_fn_lines": dropped_fn_lines,
        "dropped_cite_lines": dropped_cite_lines,
        "surviving_records": len(records),
        "audit_sample_n": len(sample),
        "audit_suspicious_n": suspicious,
    }
    return records, audit


def main() -> None:
    t0 = time.time()
    with open(CACHE_DIR / "quran_ngrams.pkl", "rb") as f:
        qm = pickle.load(f)
    q4, q3 = qm["q4"], qm["q3"]

    specs = [
        ("tahdhib", "Imami", 460, "tahdhib.txt"),
        ("istibsar", "Imami", 460, "istibsar.txt"),
        ("sharh_akhbar", "Ismaili", 363, "sharh_akhbar.txt"),
        ("khisal", "Imami", 381, "khisal.txt"),
        ("amali_saduq", "Imami", 381, "amali_saduq.txt"),
        ("mudawwana_kubra_clean", "Ibadi", 200, "mudawwana_ghanim_kubra.txt"),
    ]

    all_rows = []
    print("Parsing Phase 2 unseen OpenITI texts + clean apparatus-stripped Mudawwana al-Kubra...")
    print(f"{'Book':24s} {'Comm':10s} {'Reps':>7s} {'Secs':>6s} {'Open':>7s} {'Hold':>7s} {'MedTok':>6s} {'MedNQ':>6s}")
    print("-" * 82)
    for key, comm, death_ah, fname in specs:
        txt = (EXT_DIR / fname).read_text(encoding="utf-8", errors="replace")
        pos = txt.find("#META#Header#End#")
        body = txt[pos + 17 :] if pos >= 0 else txt

        if key in ("tahdhib", "istibsar"):
            recs = parse_tusi_hadith_book(body)
        elif key == "sharh_akhbar":
            recs = parse_sharh_akhbar(body)
        elif key in ("khisal", "amali_saduq"):
            recs = parse_saduq_book(body, key)
        elif key == "mudawwana_kubra_clean":
            recs, audit = parse_mudawwana_kubra_clean(body)
            print(f"  [Kubra Audit] {audit}")
        else:
            recs = []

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
            hold = is_ext_holdout(key, r["section_id"])
            if hold:
                n_hold += 1
            else:
                n_open += 1
            secs.add(r["section_id"])
            book_rows.append({
                "book_key": key,
                "community": comm,
                "death_ah": int(death_ah),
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
        print(f"{key:24s} {comm:10s} {len(book_rows):7,d} {len(secs):6,d} {n_open:7,d} {n_hold:7,d} {med_t:6d} {med_nq:6d}")
        all_rows.extend(book_rows)

    df = pd.DataFrame(all_rows)
    out_pq = CACHE_DIR / "external_reports_p2.parquet"
    df.to_parquet(out_pq, index=False)
    print(f"\nSaved {len(df):,} Phase 2 external reports ({(~df['is_holdout']).sum():,} open / {df['is_holdout'].sum():,} STRICTLY LOCKED holdout) to {out_pq} in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
