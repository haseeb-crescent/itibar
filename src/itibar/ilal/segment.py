"""Step 1: cut each work into cases, deterministically (DECISIONS D186).

A work's committed pages (ilal/source/<work>.jsonl) are read in order and split into lines. Within each section
of the work (config/ilal.yaml `segment.<work>.sections`: a page range and how its cases are numbered), a case
starts at a line that opens with the editors' number («١٢ -», «١٢-», «١٢)») when that number continues the
section's running sequence. The sequence is the longest chain of +1 steps through the numbered lines (so a stray
number at the start of a line, such as a list inside a case, is never taken for a case), with gaps allowed where
the edition skips a number; every gap and every out-of-sequence number is reported.

A section with `numbering: formula` has no editors' numbers (al-Tirmidhī's closing chapter on narrators): its
cases start at the lines that open with one of the section's formulas («سألت محمدا»).

Short lines with no number between cases are the editors' chapter headings: they are kept as the `chapter` of the
cases that follow and are not part of any case's text. A case's text runs from its number to the line before the
next case or heading, across pages; its page is the Shamela page it starts on, with the printed volume and page
from the page's citation and, where the edition marks a printed page break inside the page («⦗٢٣⦘»), the last
marker before the case.

Two things the editions run into a case are not its text (DECISIONS D190). The end of a manuscript part (config
`part_break`): the copyist's colophon («تمَّ الجُزْءُ الثَّاني، يتلوه في الجزء الثالث: …», which quotes the opening
of the next part), and the lines after it while they open the next part (a doxology, the basmala, the part's
title); the colophon names the next case's narrators, so it must not be read as this case's. And, in al-Tirmidhī's
ʿIlal as Abū Ṭālib al-Qāḍī arranged it, the arranger's own lines (config `arranger`): his book titles («أبواب
الزكاة عن رسول الله ﷺ، بسم الله …»), chapter titles and cross-references («فصل حديث البراء … قد تقدم …»). An
arranger's line is a heading, whatever its length, when only blank lines or other headings follow it before the
next case; one with a transmission or question verb («باب في صلاة الكسوف قال أبو عيسى: قال محمد …») is
al-Tirmidhī's own text and stays where it is.

Output: out/ilal/cases.parquet (and the same rows as JSONL under ilal/cases/<work>.jsonl, committed, so the labels
are tied to a fixed text by `sha`).
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

from itibar import paths
from itibar.ilal import sources
from itibar.ilal.text import NOTE_MARK, PAGE_MARK, ar_int, nfc, skel, skeleton

CONFIG = paths.CONFIG_DIR / "ilal.yaml"
CASES_DIR = paths.ROOT / "ilal" / "cases"
VERSION = 2   # 2: part breaks and the arranger's lines are not case text (D190)

_NUM = re.compile(r"^\s*\(?\s*([٠-٩0-9]{1,4})\s*(?:[-–]\s*([٠-٩0-9]{1,4})\s*[-–ـ_)]?|[-–ـ_)])\s*")
_CITE = re.compile(r"\((?:(?P<vol>[٠-٩]+)\s*/\s*)?(?:ص\s*)?(?P<page>[٠-٩]+)\)\]")
_DIGIT = re.compile(r"[٠-٩0-9]")


def config() -> dict:
    with open(CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass
class Case:
    case_id: str
    work: str
    section: str
    number: int | None
    number_end: int | None     # the last number of a case the edition numbers as a range («٨٨- ٩١»)
    chapter: str | None
    page_id: int
    page_id_end: int
    volume: int | None
    page: int | None
    citation: str | None
    formula: str | None
    text: str
    sha: str


@dataclass
class Line:
    page_id: int
    text: str


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _printed(citation: str | None) -> tuple[int | None, int | None]:
    if not citation:
        return None, None
    m = _CITE.search(citation)
    if not m:
        return None, None
    vol = ar_int(m.group("vol")) if m.group("vol") else None
    return vol, ar_int(m.group("page"))


def _lines(pages: list[dict], first: int, last: int) -> list[Line]:
    out: list[Line] = []
    for p in pages:
        if first <= p["page_id"] <= last:
            for ln in nfc(p["text"]).split("\n"):
                out.append(Line(p["page_id"], ln))
    return out


def _chain(cands: list[tuple[int, int, int]], start: int | None, max_gap: int) -> list[int]:
    """Indices (into cands) of the longest chain of increasing numbers, each step 1..max_gap+1 past the previous
    case's last number, preferring +1 steps.

    cands: (line index, first number, last number) in line order; a case numbered «٨٨- ٩١» covers 88 to 91.
    A DP over a window of 400 candidates: best[i] = (length, -skipped numbers) of the best chain ending at i.
    """
    n = len(cands)
    best: list[tuple[int, int]] = [(0, 0)] * n
    prev = [-1] * n
    for i, (_, num, _end) in enumerate(cands):
        if start is not None and num < start:
            continue
        best[i] = (1, 0) if (start is None or num == start) else (1, -(num - start))
        for j in range(i - 1, max(0, i - 400) - 1, -1):
            if best[j][0] == 0:
                continue
            step = num - cands[j][2]
            if 1 <= step <= max_gap + 1:
                cand = (best[j][0] + 1, best[j][1] - (step - 1))
                if cand > best[i]:
                    best[i], prev[i] = cand, j
    if not n:
        return []
    i = max(range(n), key=lambda k: best[k])
    out = []
    while i >= 0 and best[i][0] > 0:
        out.append(i)
        i = prev[i]
    return out[::-1]


_NOT_HEADING = re.compile(r"(^| )(حدثنا|حدثناه|حدثني|ثنا|نا|اخبرنا|انبانا|سمعت|سالت|قلت|فقال|قال|رواه|ورواه|يرويه)( |$)")


_DASH = re.compile(r"^[-–]\s")


def _is_heading(text: str, max_words: int, starts: tuple[str, ...] = ()) -> bool:
    """A short unnumbered line that is not a sentence of a case: no transmission or question verb, no verdict word
    (config `verdict_words`), no closing stop. Where the work lists `heading_starts` (al-Dāraquṭnī's ʿIlal, whose
    editor ends his musnad headings with a full stop), the line must open with one of them ("-" is the editor's
    dash before a sub-heading) and may end with a full stop."""
    t = NOTE_MARK.sub("", text).strip()     # a heading may carry an editor's footnote number «(١)»
    if not t or _DIGIT.search(t):
        return False
    if starts:
        if not any((_DASH.match(t) if x == "-" else skel(t).startswith(x)) for x in starts):
            return False
        t = t.rstrip(".").rstrip()
        if not t:
            return False
    if len(t.split()) > max_words:
        return False
    if any(c in t for c in "«»\"؟?!") or t[-1] in ".،,؛:":
        return False
    if _NOT_HEADING.search(skel(t)):
        return False
    from itibar.ilal import words           # late import: words reads this module's config
    if words.find(t):                       # «والصحيح قول الليث» closes a case; it is not a chapter
        return False
    return True


def _opens(sk: str, prefixes: tuple[str, ...]) -> bool:
    """Whether a skeleton opens with one of `prefixes` as whole words."""
    return any(sk == p or sk.startswith(p + " ") for p in prefixes)


def _is_arranger(text: str, prefixes: tuple[str, ...]) -> bool:
    """An arranger's line (al-Tirmidhī's ʿIlal; D190): it opens with one of his heading words and has no
    transmission or question verb."""
    sk = skel(text)
    return bool(prefixes) and _opens(sk, prefixes) and not _NOT_HEADING.search(sk)


def _heading_lines(lines: list[Line], starts: set[int], max_words: int,
                   heading_starts: tuple[str, ...] = (), arranger: tuple[str, ...] = ()) -> set[int]:
    """Chapter headings: heading-like lines whose next non-blank line (on this page or the next) is a case start or
    another heading. Scanned bottom-up so a run of heading lines (a book title over a chapter title) is caught.
    An arranger's line (D190) need not be short or unpunctuated, and a line with no letters (a printed page mark)
    after it counts as blank."""
    out: set[int] = set()
    for i in range(len(lines) - 1, -1, -1):
        if i in starts:
            continue
        arr = _is_arranger(lines[i].text, arranger)
        if not arr and not _is_heading(lines[i].text, max_words, heading_starts):
            continue
        j = i + 1
        while j < len(lines) and (not lines[j].text.strip() or (arr and not skel(lines[j].text))):
            j += 1
        if (j < len(lines) and (j in starts or j in out)) or (arr and j == len(lines)):
            out.add(i)
    return out


@dataclass(frozen=True)
class PartBreak:
    """How a work's manuscript parts end (config `part_break`, D190); every prefix is matched on the skeleton."""
    first: tuple[str, ...] = ()        # a line opening the end of a part (colophon, catchword)
    first_short: tuple[str, ...] = ()  # the same, but only on a line of at most `title_words` words
    then: tuple[str, ...] = ()         # lines after it that still belong to the break (doxology, basmala, title)
    end: tuple[str, ...] = ()          # a line after which nothing is the case's text
    title_words: int = 0               # inside a break, a line this short is the next part's title ...
    resume: tuple[str, ...] = ()       # ... unless it opens with one of these (the case resumes)
    catchwords: bool = False           # inside a break, a line repeated after it is the catchword

    @classmethod
    def of(cls, pb: dict | None) -> PartBreak:
        pb = pb or {}
        sk = lambda key: tuple(skel(p) for p in pb.get(key, ()))  # noqa: E731
        return cls(first=sk("first"), first_short=sk("first_short"), then=sk("then"), end=sk("end"),
                   title_words=int(pb.get("title_words", 0)), resume=sk("resume"),
                   catchwords=bool(pb.get("catchwords", False)))


def _drop_part_breaks(body: list[Line], pb: PartBreak, after: str = "") -> tuple[list[Line], int]:
    """A case's lines without the end of a manuscript part (D190). A break opens at a line that opens with one of
    `first` (or `first_short`, on a short line): the colophon («آخر الجزء …», «تم الجزء …») or the catchword
    («يتلوه في الجزء الذي يليه: …», which quotes the opening of the next part). It runs on over the lines that
    have no letters or open with one of `then` (a doxology, the basmala, the copyist's note), the next part's
    title (a line of at most `title_words` words that does not open with one of `resume`, such as «الثاني من
    حديث علي»), the catchword itself when the colophon announced it on a line of its own («ويتلوه في الجزء
    الثالث:»), and, with `catchwords`, a line whose first six words come again later in the case or at the start
    of what follows it (`after`). The first other line ends the break: the case resumes. A line that opens with
    one of `end` («آخر الإجازة») ends the case's text. Returns the kept lines and the number dropped."""
    if not (pb.first or pb.first_short):
        return body, 0
    sks = [skel(ln.text) for ln in body]
    out: list[Line] = []
    inside = announced = False
    for k, (ln, sk) in enumerate(zip(body, sks)):
        if k == 0:
            out.append(ln)
            continue
        if _opens(sk, pb.end):
            break
        words = sk.split()
        short = len(words) <= pb.title_words
        if _opens(sk, pb.first) or (len(words) <= max(pb.title_words, 8) and _opens(sk, pb.first_short)):
            inside, announced = True, ln.text.rstrip().endswith(":")
            continue
        if inside:
            resumes = bool(words) and (words[0][0].isdigit() or _opens(sk, pb.resume))
            if not sk or _opens(sk, pb.then):
                continue
            if announced:
                announced = False
                continue
            if short and not resumes:
                continue
            head = " ".join(words[:6])
            if pb.catchwords and len(words) >= 6 and not resumes and any(head in s for s in sks[k + 1:] + [after]):
                continue
        inside = False
        out.append(ln)
    return out, len(body) - len(out)


def _arranger_name(text: str) -> str:
    """An arranger's heading as a chapter name: footnote numbers dropped, cut before a basmala run into the line."""
    t = NOTE_MARK.sub("", text)
    sk, idx = skeleton(t)
    p = sk.find(" بسم الله")
    if p > 0:
        t = t[:idx[p]]
    return " ".join(t.split()).rstrip(".،,:؛ ")


def _formula(text: str, formulas: list[str]) -> str | None:
    """The first of the configured formulas in the case (whole words, optional و or ف, anywhere): a diagnostic, never a cut."""
    sk = skel(text)
    best = None
    for f in formulas:
        m = re.search(r"(^| )[وف]?" + re.escape(f) + r"( |$)", sk)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), f)
    return best[1] if best else None


_QUESTION = re.compile(r"^(و?سالت|و?سءل|قلت لابي|قلت لابي زرعه)( |$)")


def _inner_questions(text: str) -> int:
    """Lines after the first that open with a question formula and no number: a possible case the edition did not
    number (reported, not cut)."""
    return sum(1 for ln in text.split("\n")[1:] if _QUESTION.match(skel(ln)))


def _page_of(pages_by_id: dict[int, dict], page_id: int, lines: list[Line], start: int) -> tuple[int | None, int | None]:
    vol, page = _printed(pages_by_id[page_id].get("citation"))
    # a printed page break inside the Shamela page before the case start moves the page on
    before = "\n".join(ln.text for ln in lines[:start] if ln.page_id == page_id)
    marks = PAGE_MARK.findall(before)
    if marks and page is not None:
        page = ar_int(marks[-1].strip("⦗⦘").split("/")[-1].strip())
    return vol, page


def segment_work(work: str, cfg: dict | None = None) -> tuple[list[Case], dict]:
    cfg = cfg or config()
    wcfg = cfg["segment"][work]
    formulas = cfg["segment"]["formulas"]
    max_words = cfg["segment"].get("heading_max_words", 14)
    pages = sources.read_pages(work)
    pages_by_id = {p["page_id"]: p for p in pages}
    cases: list[Case] = []
    report: dict = {"work": work, "sections": []}
    for sec in wcfg["sections"]:
        lines = _lines(pages, sec["first_page"], sec["last_page"])
        if sec.get("stop"):  # the section ends at its stop line (a colophon)
            stop = next((i for i, ln in enumerate(lines) if skel(ln.text).startswith(sec["stop"])), None)
            if stop is not None:
                lines = lines[:stop]
        if sec.get("numbering", "editor") == "formula":
            fs = [f for f in sec["formulas"]]
            starts_idx = [i for i, ln in enumerate(lines) if _formula(ln.text, fs) and
                          skel(ln.text).startswith(tuple(fs))]
            numbers: dict[int, int | None] = {i: None for i in starts_idx}
            ranges: dict[int, int | None] = dict(numbers)
            gaps, stray = [], []
        else:
            fixes = {(f["page"], f["read"]): f["number"] for f in sec.get("renumber", [])}
            cands = []
            for i, ln in enumerate(lines):
                m = _NUM.match(ln.text)
                if m and ln.text[m.end():].strip():
                    a = ar_int(m.group(1))
                    a = fixes.get((ln.page_id, a), a)
                    b = ar_int(m.group(2)) if m.group(2) else a
                    if b < a or b - a > 9:     # «١٣٢٢ هـ»-like noise, or a date range: not a case range
                        b = a
                    cands.append((i, a, b))
            chain = _chain(cands, sec.get("start", 1), sec.get("max_gap", 3))
            numbers = {cands[k][0]: cands[k][1] for k in chain}
            ranges = {cands[k][0]: cands[k][2] for k in chain}
            starts_idx = sorted(numbers)
            gaps = [(numbers[x], numbers[y]) for x, y in zip(starts_idx, starts_idx[1:])
                    if numbers[y] != ranges[x] + 1]
            in_chain = set(starts_idx)
            stray = [(lines[i].page_id, a) for i, a, _b in cands if i not in in_chain]
        starts = set(starts_idx)
        hmax = wcfg.get("heading_max_words", max_words)
        arranger = tuple(wcfg.get("arranger", ()))
        heads = _heading_lines(lines, starts, hmax, tuple(wcfg.get("heading_starts", ())), arranger)
        arr_heads = {i for i in heads if _is_arranger(lines[i].text, arranger) and not _is_heading(lines[i].text, hmax)}
        pb = PartBreak.of(wcfg.get("part_break"))
        dropped = 0
        skip = tuple(wcfg.get("heading_skip", ["بسم الله"]))
        chapter: str | None = None
        k = 0
        order = sorted(starts | heads)
        for pos, i in enumerate(order):
            if i in heads:
                # a basmala, or the end of a manuscript part or volume, is cut but does not name a chapter
                if i in arr_heads:
                    # an arranger's cross-reference is cut but is too long to name a chapter
                    name = _arranger_name(lines[i].text)
                    if len(name.split()) <= hmax:
                        chapter = name
                elif not any(skel(lines[i].text).lstrip().startswith(x) for x in skip):
                    chapter = " ".join(NOTE_MARK.sub("", lines[i].text).split()).lstrip("-– ").rstrip(".")
                continue
            nxt = order[pos + 1] if pos + 1 < len(order) else len(lines)
            # what follows the case: any headings, and the first lines of the next case (a catchword quotes them)
            nstart = next((j for j in order[pos + 1:] if j in starts), len(lines))
            after = " ".join(skel(ln.text) for ln in lines[nxt:nstart + 3])
            body, n_drop = _drop_part_breaks(list(lines[i:nxt]), pb, after)
            dropped += n_drop
            while body and not body[-1].text.strip():
                body.pop()
            text = "\n".join(ln.text for ln in body).strip()
            num = numbers.get(i)
            k += 1
            local = num if num is not None else k
            cid = f"{wcfg['prefix']}:{sec.get('id_prefix', '')}{local:04d}"
            vol, page = _page_of(pages_by_id, lines[i].page_id, lines, i)
            end = ranges.get(i)
            cases.append(Case(case_id=cid, work=work, section=sec["name"], number=num,
                              number_end=end if end is not None and end != num else None, chapter=chapter,
                              page_id=lines[i].page_id, page_id_end=body[-1].page_id if body else lines[i].page_id,
                              volume=vol, page=page, citation=pages_by_id[lines[i].page_id].get("citation"),
                              formula=_formula(text, formulas), text=text, sha=sha(text)))
        report["sections"].append({
            "name": sec["name"], "pages": [sec["first_page"], sec["last_page"]], "cases": len(starts_idx),
            "first": min((numbers[i] for i in starts_idx if numbers[i] is not None), default=None),
            "last": max((numbers[i] for i in starts_idx if numbers[i] is not None), default=None),
            "gaps": gaps, "stray_numbers": len(stray), "stray_examples": stray[:10], "headings": len(heads),
            "arranger_headings": len(arr_heads), "part_break_lines": dropped,
        })
    ids = [c.case_id for c in cases]
    dup = sorted({x for x in ids if ids.count(x) > 1})
    report["duplicate_ids"] = dup
    report["no_formula"] = [c.case_id for c in cases if c.formula is None]
    report["inner_questions"] = {c.case_id: n for c in cases if (n := _inner_questions(c.text))}
    report["cases"] = len(cases)
    return cases, report


def write(cases: list[Case], work: str) -> Path:
    CASES_DIR.mkdir(parents=True, exist_ok=True)
    p = CASES_DIR / f"{work}.jsonl"
    with open(p, "w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    return p


def read_cases(work: str | None = None) -> list[dict]:
    works = [work] if work else list(sources.WORKS)
    out = []
    for w in works:
        p = CASES_DIR / f"{w}.jsonl"
        if p.exists():
            with open(p, encoding="utf-8") as f:
                out.extend(json.loads(line) for line in f)
    return out


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    works = argv or list(sources.WORKS)
    cfg = config()
    summary = {}
    for w in works:
        if not cfg["segment"][w]["sections"]:
            print(f"{w}: no sections configured", file=sys.stderr)
            continue
        cases, rep = segment_work(w, cfg)
        write(cases, w)
        summary[w] = rep
        print(f"{w}: {len(cases)} cases; " + "; ".join(
            f"{s['name']} {s['cases']} ({s['first']}-{s['last']}, gaps {len(s['gaps'])}, stray {s['stray_numbers']})"
            for s in rep["sections"]) + f"; no formula {len(rep['no_formula'])}; "
            f"unnumbered question lines inside cases {sum(rep['inner_questions'].values())}")
    out = paths.OUT_DIR / "ilal"
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "segment_report.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
