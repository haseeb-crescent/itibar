"""Parse the page-oriented Tuḥfat al-ashrāf witness into entries and routes."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import json
import re

from itibar.chain_decode import name_key
from itibar.mizzi_fetch import SOURCE
from itibar.text.normalize import strip_marks

BOOK_IDS = {"خ": 1, "م": 2, "ت": 3, "د": 4, "س": 5, "ق": 6}
SUPPLEMENT_CODES = {"خت", "مق", "مد", "تم", "تع", "سي", "سق", "ص"}
_DIGITS = "0123456789٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹"
_ENTRY = re.compile(fr"(?m)^\s*([{_DIGITS}]+)\s*[-–—]\s*")
_ED_PAGES = re.compile(r"⦗[^⦘]*⦘")
_CODES = r"خت|مق|مد|تم|سي|تع|سق|خ|م|ت|د|س|ق|ع|ص"
_ADVERTISED = re.compile(fr"^\[?((?:(?:{_CODES})[ ،]+)*(?:{_CODES}))(?:\s*\]|\s+(?=حديث))")
_ROOT = re.compile(r"^(?:(?:و?من )?مسند\s+)?(.+?)\s+عن\s+(?:النبي|رسول الله)\b")
_MUSNAD = re.compile(r"^(?:و?من )?مسند\s+(.+)$")
_NARRATOR_SPLIT = re.compile(r"\s*[،,]?\s+عن\s+")
_REMARK = re.compile(r"(?:^|[،.\n ]+)(?:\(?ز\)?\s+(?=رواه)|ك\s+(?=أغفله|وقع)|"
                     r"\)?\s*وقال\b(?!\s*:?\s*(?:سمعت|حدثنا|حدثني|أخبرنا)\b)|"
                     r"\)?\s*قال (?:خ|م|ت|د|س|ق)\b|\s+لم يذكره\b|\s+وسيأتي\b|\s+وذكره\b|"
                     r"\s+وفي حديث\b|\s+وله عنه\b|\s+وهو بعض الحديث\b|\s+وحديث .{1,45} أتم\b|\s+و?رواه\b)|"
                     r"\s+[-–—]\s+(?:بقصة|بالنهي|ولم يذكر)\b")
_LOCATION = re.compile(
    fr"(?<![\w\[])\(?(?P<code>{_CODES})\)?\s+(?:(?:جميعا|ك)\s+)?"
    r"(?:(?:في|فيه|بموضع)\s+)(?P<where>[^\n.]{1,85}?)"
    r"(?=\s+\(?(?:عن|من حديث|قال لنا|قال لي|حدثنا|أخبرنا|ذكره|وقال)\s|[.\n]|$)"
)
_PARALLEL_LOCATION = re.compile(
    fr"(?<!\w)\(?(?P<code>{_CODES})\)?\s+\((?P<where>[{_DIGITS}:\s\-هـفيالكبرى]+)\)"
    r"(?=\s+(?:(?:ك\s+)?\(?[خمتدسق]\)?\s+\(|جميعا في\s))"
)
_CONT_LOCATION = re.compile(r"(?:\s[-–—]\s|[.\n]\s*)و?في\s+([^\n.]{1,55}?\([^()]+\))(?=\s)")
_TRANSMISSION = re.compile(
    r"(?:^|[\s،,:\-])(?P<word>وعن|عن|حدثنا|وحدثنا|حدثني|أخبرنا|أخبرني|ثنا|أنبأنا|سمع|سمعت|قال لنا|قال لي)\s+"
)
_TAIL = re.compile(r"\s+(?:بهذا الإسناد|بهذا|به|بمعناه|نحوه|مثله|بمثله|بإسناده|بإسناد\b[^.]*|الحديث)"
                   r"(?:\s+(?:مطولا|مختصرا|موقوفا|مرفوعا|مرسلا|نحوه))*\s*[.،؛\d٠-٩]*$")
_PLURAL = re.compile(r"\s*(?:كلاهما|كلهم|ثلاثتهم|أربعتهم|خمستهم|ستتهم|كلاهم|جميعا|جماعة)\s*$")
_SWITCH = re.compile(r"(?:^|[\s،؛])(?:\(\s*ح\s*\)|ح)(?=[:،؛\s]+(?:و?عن|و?حدثنا|و?أخبرنا|و?قال))[:،؛\s]+")
_LOCATION_REPEAT = re.compile(fr"(?:[.،؛]\s*|[-–—]\s+|(?<!\S))و\s*\(([{_DIGITS}: \-و]+)\)\s*(?=عن|حدثنا|أخبرنا)")
_REPORT_END = re.compile(r"\s+(?:حدثه|حدثته|أنه سمع|أنها سمعت)(?:\s+|$)")
_PROPHET = re.compile(r"^\s*(?:النبي|رسول الله)\b")
_NAME_NOTE = re.compile(fr"^[{_DIGITS}]+(?=[؀-ۿ])|(?<=[^\W\d_])[{_DIGITS}]+(?=\s|$)|\s*\(\s*\*\s*\)")
_TRANSMISSION = re.compile(_TRANSMISSION.pattern.replace("|عن|", "|أنه سمع|أنها سمعت|أن|عن|"))
_TRIM = " .،,:;؛؟-–—[]\n\t"


@dataclass(frozen=True)
class Name:
    written: str
    expanded: str
    by: str


@dataclass(frozen=True)
class Occurrence:
    code: str
    chapter: str
    location: str | None
    raw: str
    routes: tuple[tuple[Name, ...], ...]
    scope: str
    complete: bool


@dataclass
class Entry:
    number: int
    page: int
    citation: str
    heading: tuple[str, ...]
    heading_pages: tuple[int, ...]
    opening: str
    occurrences: list[Occurrence]
    references: tuple[int, ...]
    raw: str
    pages: list[int] = field(default_factory=list)


def _clean(text: str) -> str:
    return " ".join(_ED_PAGES.sub(" ", strip_marks(text)).split()).strip(_TRIM)


def _alias(a: str, b: str) -> bool:
    aa, bb = name_key(a), name_key(b)
    if not aa or not bb:
        return False
    if aa[0] in {"ابيه", "جده", "اخيه", "عمه"}:
        aa = aa[1:]
    if not aa:
        return False
    for i in range(len(bb)):
        if bb[i:i + len(aa)] != aa:
            continue
        if i == 0 or (len(aa) != 1 or bb[i - 1] not in {"بن", "ابو", "ام", "عبد", "مولى"}):
            return True
    return False


def headings(text: str, active: tuple[str, ...], pages: tuple[int, ...], page: int):
    root = _ROOT.match(text)
    musnad = _MUSNAD.match(text)
    if root and len(text) < 300 and (musnad or (not text.startswith(("حديث", "قال", "رواه", "وذكر", "("))
                                                and not _LOCATION.search(text)
                                                and " عن " not in root[1])):
        return (root[1].strip(_TRIM),), (page,)
    if musnad and len(text) < 280:
        return (musnad[1].strip(_TRIM),), (page,)
    if text.startswith(("حرف ", "فصل في", "ومن مبهمات", "فصل:")):
        return (), ()
    if len(text) > 305 or not active or " عن " not in text:
        return None
    if re.match(r"^[\[(]|^(?:حديث|رواه|ذكر|وقال|قال|وعن|وكذا)\b", text) or _LOCATION.search(text):
        return None
    parts = _NARRATOR_SPLIT.split(text)
    by = parts[0].strip(_TRIM)
    ancestors = [re.split(r"\s[-–—]\s", p, maxsplit=1)[0].strip(_TRIM) for p in parts[1:]]
    last = name_key(ancestors[-1])
    by_key = name_key(by)
    parent = name_key(active[0])
    father = last == ("ابيه",) and "بن" in by_key[1:] and (
        by_key[by_key.index("بن", 1) + 1:][:3] == parent[:3]
        or by_key[by_key.index("بن", 1) + 1:][:3] == ("ابو", *parent[1:3]))
    if not father and not _alias(ancestors[-1], active[0]):
        return None
    resolved = [active[0]]
    resolved_pages = [pages[0]]
    for i, person in enumerate(reversed(ancestors[:-1]), 1):
        old = active[i] if i < len(active) and _alias(person, active[i]) else None
        resolved.append(old or person)
        resolved_pages.append(pages[i] if old else page)
    resolved.append(by)
    resolved_pages.append(page)
    return tuple(resolved), tuple(resolved_pages)


def _expanded(name: str, heading: tuple[str, ...]) -> Name:
    matches = [person for person in heading if _alias(name, person)]
    if len(matches) == 1:
        return Name(name, matches[0], "heading")
    return Name(name, name, "printed")


def _route(raw: str, heading: tuple[str, ...]) -> tuple[tuple[tuple[Name, ...], ...], bool]:
    raw = _REMARK.split(raw, maxsplit=1)[0].strip(_TRIM)
    if _SWITCH.search(raw):
        parts = [_route(part, heading) for part in _SWITCH.split(raw)]
        routes = tuple(dict.fromkeys(route for group, _ in parts for route in group))
        return routes, all(complete for _, complete in parts)
    raw = re.sub(r"\s+-\s+(?=كلاهما|ثلاثتهم|أربعتهم|خمستهم|ستتهم|جميعا|كلهم)", " ", raw)
    matches = list(_TRANSMISSION.finditer(raw))
    if not matches:
        return (), False
    states: list[list[Name]] = [[]]
    completed = []
    all_closed = True
    shared_start = None
    for i, marker in enumerate(matches):
        if marker["word"] == "وعن":
            before = raw[matches[i - 1].end():marker.start()] if i else ""
            all_closed &= _close(states, heading) if " به" in before else True
            completed.extend(states)
            states = [[]]
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        put = raw[marker.end():end].strip(_TRIM)
        if _PROPHET.match(put):
            # The Prophet is the report's attribution, outside the index's
            # onomastic route. In a mursal witness this does not complete the heading.
            break
        put = _NAME_NOTE.sub("", put)
        put = re.split(r"[.]\s+(?=ك\s|فذكر|وذكر|وهو|وقال|وحديث|انتهى)|"
                       r"[،\s]+(?:قال|فقال|يقول|أخبره|أخبرها)(?=\s*(?::|به\b|$))", put, maxsplit=1)[0].strip(_TRIM)
        tail = _TAIL.search(put)
        if tail:
            put = put[:tail.start()]
        put = _REPORT_END.sub(" ", put).strip(_TRIM)
        put = re.split(r"\s+قال\s*:", put, maxsplit=1)[0].strip(_TRIM)
        shared = bool(_PLURAL.search(put))
        put = _PLURAL.sub("", put).strip(_TRIM)
        put = re.sub(r"\s+\((?:وهو|يعني|وهو في)[^)]*\)\s*$", "", put)
        put = re.sub(r"\s+[-–]\s+(?:من كتابه|سماعا|إجازة)\s+[-–]\s*$", "", put)
        if not put or put in {"به", "بهذا", "مثله", "نحوه"}:
            continue
        if put == "أبيه":
            for branch in states:
                lineage = re.split(r"\s+(?:بن|ابن)\s+", branch[-1].expanded, maxsplit=1) if branch else []
                father = _expanded(lineage[1], heading) if len(lineage) == 2 else None
                branch.append(Name(put, father.expanded, "heading_patronymic")
                              if father and father.by == "heading" else Name(put, put, "printed"))
            continue
        if put in {"ه", "عنه", "ها", "عنها"} and heading:
            found = [Name(put, heading[-1], "heading_pronoun")]
        elif put.startswith(("أبيه ", "عمه ", "أخيه ", "جده ")):
            expanded = put.split(maxsplit=1)[1]
            found = [_expanded(expanded, heading)]
        else:
            # Before «كلاهما عن», the delimited names are separate routes.
            alternatives = re.split(r"(?:[،,؛]\s*|\s+-\s+|\s+)و(?=[أإا]|[^\W\d_]+ (?:بن|ابن))", put) if shared else [put]
            found = [_expanded(name.strip(_TRIM), heading) for name in alternatives if name.strip(_TRIM)]
        if len(states) * len(found) + len(completed) > 256:
            return (), False
        states = [branch + [name] for branch in states for name in found]
        if shared and completed and len(states) == 1:
            shared_start = len(states[0])
    if shared_start is not None and len(states) == 1:
        tail = states[0][shared_start:]
        completed = [branch + tail if branch and branch[-1].expanded not in heading else branch
                     for branch in completed]
    completed.extend(states)
    all_closed &= _close(completed, heading)
    return tuple(dict.fromkeys(tuple(branch) for branch in completed if branch)), all_closed


def _close(states: list[list[Name]], heading: tuple[str, ...]) -> bool:
    complete = bool(states and heading)
    for route in states:
        if route and heading:
            for j, name in enumerate(heading):
                if route[-1].expanded == name:
                    route.extend(Name(n, n, "heading") for n in reversed(heading[:j]))
                    break
            else:
                complete = False
        else:
            complete = False
    return complete


def _parse_occurrences(text: str, heading: tuple[str, ...], declared: tuple[str, ...]):
    marks = [(m.start(), m.end(), m["code"], m["where"]) for m in _LOCATION.finditer(text)]
    marks.extend((m.start(), m.end(), m["code"], m["where"]) for m in _PARALLEL_LOCATION.finditer(text)
                 if all(not a <= m.start() < b for a, b, _, _ in marks))
    marks.sort()
    opening = text[:marks[0][0]] if marks else text
    if marks:
        continuation = []
        for i, (start, end, code, chapter) in enumerate(marks):
            failed_boundary = marks[i + 1][0] if i + 1 < len(marks) else len(text)
            for m in _CONT_LOCATION.finditer(text, end, failed_boundary):
                continuation.append((m.start(), m.end(), code, m[1]))
            for m in _LOCATION_REPEAT.finditer(text, end, failed_boundary):
                old_chapter = re.sub(r"\([^()]*\)", "", chapter).strip(_TRIM)
                continuation.append((m.start(), m.end(), code, f"{old_chapter} ({m[1]})"))
        marks.extend(continuation)
        marks.sort()
    out = []
    for i, (start, end, code, where) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        raw = text[start:stop].strip(_TRIM)
        chapter = re.sub(r"\([^()]*\)", "", where).strip(_TRIM)
        locations = re.findall(r"\(([^()]*)\)", where)
        location = "; ".join(locations) if locations else where if not chapter else None
        code = "خت" if "تعليقا" in where else code
        scope = "six" if code in BOOK_IDS and not (code == "س" and (
            "الكبرى" in where or where.startswith("رواية "))) else "addition"
        if code == "ع":
            scope = "unresolved_book_codes"
        route_text = re.sub(r"(?<!\S)(?:عنهما|عنه|عنها)(?![\w])",
                            lambda m: "عن " + m[0][2:], text[end:stop])
        routes, complete = _route(route_text, heading)
        out.append(Occurrence(code, chapter, location, raw, routes, scope, complete))
    seen = {o.code for o in out}
    if "ع" in declared:
        declared = (*declared, *BOOK_IDS)
    for code in dict.fromkeys(declared):
        if code not in seen and code != "ع" and not (code == "خ" and "خت" in seen):
            scope = "six_unparsed" if code in BOOK_IDS else "addition"
            out.append(Occurrence(code, "", None, text, (), scope, False))
    return _clean(re.sub(r"^(?:حديث(?:ه|هما)?\s*[:：]?)\s*", "", opening)), out


def parse_entry(number: int, page: dict, text: str, heading: tuple[str, ...],
                heading_pages: tuple[int, ...], additional_pages=()) -> Entry:
    clean = _ED_PAGES.sub(" ", strip_marks(text)).strip()
    declared = _ADVERTISED.match(clean)
    codes = tuple(re.findall(_CODES, declared[1])) if declared else ()
    if declared:
        clean = clean[declared.end():].strip()
    opening, occurrences = _parse_occurrences(clean, heading, codes)
    if re.match(r"^(?:و?من الأوهام|وهم\s|ومن أوهام)", opening):
        occurrences = [replace(occurrence, scope="reported_error", complete=False)
                       for occurrence in occurrences]
    refs = tuple(dict.fromkeys(int(m) for m in re.findall(fr"\(\s*ح\s*([{_DIGITS}]+)", clean)))
    return Entry(number, page["page_id"], page["citation"], heading, heading_pages, opening,
                 occurrences, refs, text, [page["page_id"], *additional_pages])


def entries(source=SOURCE):
    active, heading_pages = (), ()
    current = None
    parts = []
    extra_pages = []
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            page = json.loads(line)
            raw = page["text"]
            if page["page_id"] < 4:
                continue
            matches = list(_ENTRY.finditer(raw))
            if matches:
                if current is not None:
                    yield parse_entry(*current, "\n".join(parts), active, heading_pages, extra_pages)
                for i, match in enumerate(matches):
                    end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
                    current = int(match[1]), page
                    parts = [raw[match.end():end]]
                    extra_pages = []
                    if i + 1 < len(matches):
                        yield parse_entry(*current, parts[0], active, heading_pages)
                continue
            clean = _clean(raw)
            header = headings(clean, active, heading_pages, page["page_id"])
            if header is not None:
                if current is not None:
                    yield parse_entry(*current, "\n".join(parts), active, heading_pages, extra_pages)
                current, parts, extra_pages = None, [], []
                active, heading_pages = header
            elif current is not None and (not clean.startswith(("(", "حرف ")) or _LOCATION.search(clean)):
                parts.append(raw)
                extra_pages.append(page["page_id"])
        if current is not None:
            yield parse_entry(*current, "\n".join(parts), active, heading_pages, extra_pages)
