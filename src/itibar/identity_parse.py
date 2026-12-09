"""Read the numbered biographies and the cross-references in the Shamela editions."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
import gzip
import json
import re
import unicodedata

from itibar.identity_fetch import Edition, SOURCE


NUM = r"[0-9٠-٩۰-۹]"
CODES = frozenset("ع ٤ خ خت ز ي بخ عخ م مق د مد قد خد ف صد ل كد ت تم س سي ص عس كن ق فق دفق دت دس تق سق خت مق تم سي تمي ص مكد".split())
_NUMBER = rf"(?P<number>{NUM}{{1,5}})\)?\s*[-–—]\s*"
_TAHDHIB_CODE = "|".join(sorted(CODES, key=lambda s: (-len(s), s)))
_TAHDHIB_START = re.compile(
    rf"(?m)^[ \t]*(?:\(?(?P<number>{NUM}{{1,5}})\)?(?:[ \t]*[-–—:][ \t]*|"
    rf"[ \t]+(?=(?:تمييز|و?من الأ[َ]?وهام|(?:{_TAHDHIB_CODE})(?: |:))))|(?P<bullet>•)[ \t]*-?[ \t]*)(?=[^\n])"
)
_DISTINCTION = re.compile(r"^(?:تمييز(?: +وأما)?)[ :–-]*|^وأما[ :–-]+")
_OMISSION = re.compile(r"^(?:و?من الأوهام|وهم)[ :–-]*")
_JARH_START = re.compile(rf"(?m)(?:^[ \t]*|\][ \t]+){_NUMBER}(?=[\u0600-\u06ff.\[])")
_CITATION_VOLUME = re.compile(r"\(\s*(\d+)\s*/")
_NOTE = re.compile(rf"\(\s*{NUM}+(?:\s+[مك](?:\s+{NUM}+)?)?\s*\)|\s*[-–]\s*{NUM}+\s*\]")
_LEADING_CODES = re.compile(r"^([^:\n]{1,35}):\s*")
_SECTION = re.compile(r"^(?:\[)?((?:كتاب|باب|فصل)(?: آخر)? (?:الكنى|النساء|الالقاب|الألقاب|النسب|الانساب|الأنساب|المبهمات|من اشتهر|فيمن اشتهر|من يعرف|في الألقاب|في الأنساب|في الكنى|في النساء)[^\n.]{0,150})", re.MULTILINE)
_RELATION = re.compile(r"(?:\bو?(?:رو[ىيت]|يروي|تروي) +عن(?:ه|ها)?\b|^(?:و?عنه?|وعنها):)", re.MULTILINE)
_CITATION_FORMULA = re.compile(r"(?m)(?:^|(?<=[.\n]))[ \t]*(?:و?(?:قال(?:ت|وا)?|قيل|ذكره|ذكرها|ذكر|سمعت|سئل|سألت|حدثنا|حدثني|ثنا|نا|أخبرنا|أخبرني|أنبأنا|كتب إلي)\b[^\n]*)")
_TAHDHIB_RELATION_END = re.compile(r"(?m)^\s*(?:و?(?:قال|قيل|كانت?|ذكر|قَال|مات|توفي|أخبرنا|أنبأنا|كتب|سئل|سمعت|روى ل[هه]|روى له|روى لها)).*")
_JARH_RELATION_END = re.compile(r"\b(?:سمعت|وسمعت|حدثنا|وثنا|نا عبد الرحمن|قال أبو محمد|يقول ذلك|مات سنة|توفي سنة)\b")
_DEATH = re.compile(r"\b(?:مات(?:ت)?|(?:تو[فف]ي(?:ت)?)|وفاته(?:ا)?|قتل(?:ت)?)\b[^.\n]{0,125}")
_NUMBER_WORDS = (
    "واحد اثنان ثلاث أربع خمس ست سبع ثمان تسع عشر".split()
)
_UNITS = {**{word: n for n, word in enumerate(_NUMBER_WORDS, 1)}, "إحدى": 1,
          "احدى": 1, "إحدي": 1, "احدي": 1, "إثنى": 2, "إثني": 2, "اثني": 2,
          "اثنتين": 2, "اثنتان": 2, "اثنين": 2, "اثنا": 2, "ثماني": 8, "ثمانيه": 8,
          "أحد": 1, "احد": 1, "اربع": 4}
_TENS = "عشر عشرين ثلاثين أربعين خمسين ستين سبعين ثمانين تسعين".split()
_TENS = {**{word: (i + 1) * 10 for i, word in enumerate(_TENS)},
         "عشرة": 10, "عشره": 10, "اربعين": 40}
_HUNDREDS = {"مائة": 100, "مائه": 100, "مئة": 100, "مئه": 100, "ماية": 100, "مايه": 100,
             "مائتين": 200, "مئتين": 200, "مئتان": 200, "مائتان": 200, "مايتين": 200}
_DATE_START = re.compile(r"\b(?:سنة|عام) +")
_NAME_END = re.compile(r"[،,؛;.]|\s+(?=مولى|له صحبة|لها صحبة|من أهل|يقال|ويقال|وهو|وهي|كان|وكان|روى|روت|يروي|سمع|مات|توفي|حدث|قال|ذكر|لقي|أدرك|سكن|نزل|روى)\b")
_KUNYA = re.compile(r"\b(?:أبو|أبي|أبا|ابو|ابى|ابي|أم|ام)\s+\S+(?:\s+\S+)?")
_ALIAS = re.compile(r"\b(?:ويقال له|ويقال لها|يقال له|يقال لها|اسمه|اسمها|كنيته|كنيتها|لقبه|لقبها|المعروف ب|هو|هي)\b\s*[:：]?\s*")
_XREF = re.compile(r"\b(?:تقدم(?:ت|وا)?|سيأتي|يأتي|تأتي|تقدمت)\b")
_CITY_NISBAS = {
    "المكي": "مكة", "المدني": "المدينة", "المديني": "المدينة", "الكوفي": "الكوفة",
    "البصري": "البصرة", "البغدادي": "بغداد", "الدمشقي": "دمشق", "المصري": "مصر",
    "الواسطي": "واسط", "الحمصي": "حمص", "الحراني": "حران", "الرازي": "الري",
    "النيسابوري": "نيسابور", "المروزي": "مرو", "الحلبي": "حلب", "الفارسي": "فارس",
    "القرطبي": "قرطبة", "الإسكندراني": "الإسكندرية", "الصنعاني": "صنعاء", "اليماني": "اليمن",
}
_LOCATION = re.compile(r"\b(?:سكن(?:ت)?|نزل(?:ت)?|أقام(?:ت)?|من أهل)\s+(?:بـ?)?(" +
                       "|".join(sorted(set(_CITY_NISBAS.values()), key=lambda s: (-len(s), s))) + r")\b")
_NAME_NISBA = re.compile(r"\bال[^ ]+ي(?:ة|ه)?\b")


def unmarked(value: str) -> str:
    return "".join(c for c in value if unicodedata.category(c) != "Mn" and c != "ـ").replace("\u00a0", " ")


def without_notes(value: str) -> str:
    return _NOTE.sub("", value).replace("[", "").replace("]", "")


def words(value: str) -> str:
    return " ".join(without_notes(unmarked(value)).split())


def first_name(value: str) -> str:
    return _NAME_END.split(words(value).strip(" [:،."), maxsplit=1)[0].strip(" :،.؛")


def section_name(value: str, current: str) -> str:
    if "النساء" in value:
        return "women_kunya" if "الكنى" in value else "women"
    if current.startswith("women"):
        return "women_kunya" if "الكنى" in value else current
    if "الكنى" in value:
        return "kunya"
    if "لقاب" in value or "بلقب" in value:
        return "nickname"
    if "نسب" in value or "نساب" in value:
        return "nisba"
    return "index"


def date_value(text: str) -> int | None:
    total = 0
    for token in text.split()[:8]:
        token = token.strip("،:.()").removeprefix("و")
        if token.isdecimal():
            return int(token) if 0 < int(token) < 400 else None
        if token in _HUNDREDS:
            total += _HUNDREDS[token]
        elif token in _TENS:
            total += _TENS[token]
        elif token.endswith(("ون", "ين")) and token[:-2] + "ين" in _TENS:
            total += _TENS[token[:-2] + "ين"]
        elif token in _UNITS or token.rstrip("هة") in _UNITS:
            total += _UNITS.get(token, _UNITS.get(token.rstrip("هة"), 0))
        else:
            break
    return total or None


@dataclass
class Passage:
    text: str
    page: int
    citation: str
    page_breaks: tuple[tuple[int, int, str], ...] = ()


@dataclass
class Biography:
    entry_id: str
    dictionary: str
    entry_number: int | None
    page: int
    citation: str
    section: str
    full_name: str
    heading: str
    book_codes: list[str]
    name_forms: list[tuple[str, str]]
    locations: list[str]
    generation: str | None
    death_years: list[int]
    death_statements: list[Passage]
    critics: list[Passage]
    relationships: list[tuple[str, Passage]]
    redirects: list[str]
    is_reference: bool
    text: str
    pages: list[int]
    footnote_pages: list[int] = field(default_factory=list)


@dataclass
class EntryBlock:
    edition: Edition
    number: int | None
    section: str
    parts: list[tuple[dict, str]] = field(default_factory=list)

    def read(self) -> Biography:
        pages, starts, parts = [], [], []
        offset = 0
        for page, part in self.parts:
            pages.append(page)
            starts.append(offset)
            parts.append(part)
            offset += len(part) + 1
        raw = "\n".join(parts)
        # Keep the source offsets when stripping diacritics, for quotes and page lookup.
        offsets = [i for i, c in enumerate(raw) if unicodedata.category(c) != "Mn" and c != "ـ"]
        offsets.append(len(raw))
        clean = unmarked(raw)

        def passage(start: int, end: int) -> Passage:
            index = bisect_right(starts, offsets[start]) - 1
            a, b = offsets[start], offsets[end]
            value = raw[a:b]
            stripped_start = a + len(value) - len(value.lstrip())
            breaks = tuple((boundary - stripped_start, pages[i]["page_id"], pages[i]["citation"])
                           for i, boundary in enumerate(starts) if stripped_start < boundary < b)
            return Passage(value.strip(), pages[index]["page_id"], pages[index]["citation"], breaks)

        heading_end = clean.find("\n")
        if heading_end < 0:
            heading_end = len(clean)
        if self.edition.key == "jarh":
            boundary = re.search(r"\b(?:رو[ىيت]|يروي|سمعت|سئل|نا عبد الرحمن|مات|توفي)\b", clean[:heading_end])
            if boundary:
                heading_end = boundary.start()
        elif heading_end < len(clean) and not re.search(r"[.!؟:]\s*$", clean[:heading_end]):
            # Some headings break with the printed page in the middle of the lineage.
            following = clean.find("\n", heading_end + 1)
            candidate_end = len(clean) if following < 0 else following
            if not re.match(r"\s*(?:روى|روت|عن:|قال|وقال|قيل|وهو|وهي|وكان|ذكر|أخبر|حدث)", clean[heading_end:candidate_end]):
                heading_end = candidate_end
        heading = clean[:heading_end].strip()
        name_text = heading
        erroneous = bool(_OMISSION.match(heading))
        if erroneous:
            heading_end = clean.find("\n", heading_end + 1)
            if heading_end < 0:
                heading_end = len(clean)
            name_text = _OMISSION.sub("", clean[:heading_end]).strip()
        name_text = _DISTINCTION.sub("", name_text)
        codes = []
        if self.edition.key == "tahdhib" and (match := _LEADING_CODES.match(name_text)):
            proposed = match[1].split()
            if proposed and all(code in CODES for code in proposed):
                codes = proposed
                name_text = name_text[match.end():]
        label = name_text.split(":", 1)[0] if self.section in {"nickname", "nisba"} and self.number is None else name_text
        full = first_name(label)
        aliases: list[tuple[str, str]] = [(full, "heading")] if full else []
        leading_kunya = re.match(r"^((?:أبو|أبي|أبا|أم|ابو|ام) ?(?:عبد \S+|\S+)) (\S+ (?:بن|بنت|ابن) .+)$", full)
        if leading_kunya:
            aliases.append((leading_kunya[1], "kunya"))
            aliases.append((leading_kunya[2], "stated_variant"))
        for segment in re.split(r"[،,]", words(name_text)):
            part = segment.strip()
            if _KUNYA.match(part) and part != full and not _ALIAS.match(part):
                aliases.append((first_name(part.split(" المعروف", 1)[0]), "kunya"))
        targets = [leading_kunya[2]] if leading_kunya else []
        for clause in re.split(r"[.\n،]", name_text):
            for match in _ALIAS.finditer(clause):
                form = first_name(clause[match.end():])
                if form and not _XREF.fullmatch(form):
                    aliases.append((form, "stated_variant"))
                    if self.number is None:
                        targets.append(form)
        if label != name_text:
            targets.append(first_name(name_text.split(":", 1)[1]))
        indexed = self.number is None
        if indexed and not targets:
            stripped_name = re.sub(r"\s+وقد تقدم.*", "", name_text)
            if _XREF.search(name_text) and first_name(stripped_name) != full:
                targets.append(first_name(stripped_name))
        locations = set(_LOCATION.findall(clean))
        locations.update(_CITY_NISBAS[n] for n in words(name_text).split() if n in _CITY_NISBAS)
        generation = ("companion" if re.search(r"\b(?:له|لها) صحبة\b", clean[:heading_end + 200]) else
                      "successor" if re.search(r"\b(?:تابعي|تابعية|من التابعين)\b", heading) else None)
        relations = []
        relation_matches = list(_RELATION.finditer(clean))
        if self.edition.key == "jarh":
            # The first description ends at the first attributed critical statement.
            bio_end = _JARH_RELATION_END.search(clean, heading_end)
            relation_matches = [m for m in relation_matches if not bio_end or m.start() < bio_end.start()]
        else:
            relation_matches = [m for m in relation_matches if not clean[clean.rfind("\n", 0, m.start()) + 1:m.start()].strip()]
            first_critic = _CITATION_FORMULA.search(clean, relation_matches[0].end()) if relation_matches else None
            if first_critic:
                relation_matches = [m for m in relation_matches if m.start() < first_critic.start()]
        for i, match in enumerate(relation_matches):
            end = relation_matches[i + 1].start() if i + 1 < len(relation_matches) else len(clean)
            start = match.end()
            pattern = _TAHDHIB_RELATION_END if self.edition.key == "tahdhib" else _JARH_RELATION_END
            tail = pattern.search(clean, start, end)
            punctuation = re.search(r"[.] *(?:\n|$)", clean[start:end])
            if punctuation:
                end = start + punctuation.start()
            if tail:
                end = min(end, tail.start())
            if start < end:
                while start < end and clean[start] in ": ؛،\t\n":
                    start += 1
                quote = passage(start, end)
                if quote.text:
                    relations.append(("student" if re.search(r"عنها?\b", match[0]) else "teacher", quote))
        biographical_end = re.search(
            r"(?m)^(?:روى له|روى لها|أخبرنا|أنبأنا|أخبرني|هذا آخر)", clean[heading_end:]
        )
        death_end = heading_end + biographical_end.start() if biographical_end else len(clean)
        deaths = [passage(m.start(), m.end()) for m in _DEATH.finditer(clean, 0, death_end)]
        years = []
        for quote in deaths:
            sentence = re.split(r"[:؛]|\b(?:و?مولده|و?ولد|و?بلغ|و?عم[رر]ه)\b", words(quote.text))[0]
            dates = [year for match in _DATE_START.finditer(sentence)
                     if (year := date_value(sentence[match.end():]))]
            implied = next((year // 100 for year in reversed(dates) if year > 100), 0)
            years.extend(year + implied * 100 if year < 20 and implied else year for year in dates)
        critics = []
        for match in re.finditer(r"[^\n]+", clean[heading_end:death_end]):
            line = match[0].strip()
            if _CITATION_FORMULA.search(line) or re.search(r"\b(?:ف?قال|ف?قيل)\s*:", line):
                critics.append(passage(heading_end + match.start(), heading_end + match.end()))
        page_numbers = list(dict.fromkeys(p["page_id"] for p in pages))
        root = pages[0]
        vol = volume(root)
        entry_id = (f"{self.edition.key}:{vol}:{self.number}:p{root['page_id']}" if self.number is not None else
                    f"{self.edition.key}:ref:{root['page_id']}:{root.get('_reference', 0)}")
        return Biography(entry_id, self.edition.key, self.number, root["page_id"], root["citation"],
                         "errata" if erroneous else self.section, full, passage(0, heading_end).text, codes,
                         list(dict.fromkeys(aliases)), sorted(locations), generation,
                         sorted(set(years)), deaths, critics, relations, list(dict.fromkeys(filter(None, targets))),
                         indexed or erroneous, raw, page_numbers,
                         list(dict.fromkeys(p["page_id"] for p in pages if p.get("footnotes"))))


def volume(page: dict) -> int:
    match = _CITATION_VOLUME.search(page["citation"])
    return int(match[1]) if match else 0


def read_source(edition: Edition, directory=SOURCE):
    with gzip.open(directory / edition.filename(), "rt", encoding="utf-8") as source:
        yield from map(json.loads, source)


def parse(edition: Edition, pages):
    block = None
    section = "names"
    previous_text = None
    previous_page = None
    for page in pages:
        vol = volume(page)
        if edition.key == "tahdhib" and page["page_id"] < 190:
            continue
        if edition.key == "jarh" and vol < 2:
            continue  # Volume 1 is Taqdima, the author's methodological introduction.
        text = page["text"]
        if previous_page is not None and page["page_id"] != previous_page + 1 and block:
            if block.parts:
                yield block.read()
            block = None
        previous_page = page["page_id"]
        if text == previous_text:
            continue
        previous_text = text
        start = _TAHDHIB_START if edition.key == "tahdhib" else _JARH_START
        if edition.key == "tahdhib" and vol == 35 and section in {"names", "kunya"}:
            section = "index"
        cursor = 0
        reference = 0
        origin = page
        events = [(m.start(), m.end(), m, False) for m in start.finditer(text)]
        events.extend((m.start(), m.end(), m, True) for m in _SECTION.finditer(text))
        for begin, end, match, heading in sorted(events, key=lambda event: event[0]):
            if block and begin > cursor:
                block.parts.append((origin, text[cursor:begin]))
            if block and block.parts:
                yield block.read()
            cursor = end
            if heading:
                section = section_name(match[0], section)
                block = None
            else:
                number = int(match["number"]) if match["number"] else None
                reference += number is None
                origin = {**page, "_reference": reference}
                block = EntryBlock(edition, number, section)
        if block and cursor < len(text):
            block.parts.append((origin, text[cursor:]))
    if block and block.parts:
        yield block.read()
