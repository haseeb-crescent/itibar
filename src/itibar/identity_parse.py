"""Read the numbered biographies and the cross-references in the Shamela editions."""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass, field
import gzip
import json
import re
import unicodedata

from itibar.identity_fetch import Edition, SOURCE


NUM = r"[0-9٠-٩۰-۹]"
CODES = frozenset(("ع ٤ خ خت ز ي بخ عخ م مق د مد قد خد ف صد ل كد ت تم س سي ص عس كن ق فق دفق دت دس تق سق "
                   "تمي مكد ر دق دسي مدت رم رد سن قدس دعس مدس رق خدق خدس زم").split())
_NUMBER = rf"(?P<number>{NUM}{{1,5}})(?!{NUM})"
_TAHDHIB_CODE = "|".join(sorted(CODES, key=lambda s: (-len(s), s)))
_TAHDHIB_START = re.compile(
    rf"(?m)^[ \t]*(?:\(?{_NUMBER}\)?"
    rf"(?:[ \t]*(?:\({NUM}+\)[ \t]*)?[-–—:،][ \t]*|"
    rf"\.[ \t]*(?=(?:{_TAHDHIB_CODE})(?: +(?:{_TAHDHIB_CODE}))* *:)|"
    rf"[ \t]*(?=(?:\(?تمييز|و?من الأ[َ]?وهام|\(?(?:{_TAHDHIB_CODE}))(?: |:|\)))|"
    rf"[ \t]+(?=[؀-ۿ]{{2}}))|(?P<bullet>•)[ \t]*-?[ \t]*)(?=[^\n])"
)
_DISTINCTION = re.compile(r"^\(?(?:تمييز(?: +وأما)?)\)?[ :–-]*|^وأما[ :–-]+")
_OMISSION = re.compile(r"^(?:و?من الأوهام|وهم)[ :–-]*")
_JARH_START = re.compile(
    rf"(?<!\S){_NUMBER}\)?(?:[ \t]*(?P<separator>[-–—:])[ \t]*|[ \t]+)"
    rf"(?:\({NUM}+(?:[ \t]+[مك](?:[ \t]+{NUM}+)?)?\)[ \t]*)*(?=[\u0600-\u06ff.\[\n])"
)
_JARH_MARGIN = re.compile(r"\s*\*\s*\(هامش\s*\*\)")
_CITATION_VOLUME = re.compile(r"\(\s*(\d+)\s*/")
_NOTE = re.compile(rf"\(\s*{NUM}+(?:\s+[مك](?:\s+{NUM}+)?)?\s*\)|\s*[-–]\s*{NUM}+\s*\]")
_LEADING_CODES = re.compile(r"^([^:\n]{1,35}):\s*")
_SECTION = re.compile(r"^(?:\[)?((?:كتاب|باب|فصل)(?: آخر)? (?:الكنى|النساء|الالقاب|الألقاب|النسب|الانساب|الأنساب|المبهمات|من اشتهر|فيمن اشتهر|من يعرف|في الألقاب|في الأنساب|في الكنى|في النساء|تسمية من تعرف من النساء|الافراد من الكنى|الأفراد من الكنى)[^\n.]{0,150})", re.MULTILINE)
_RELATION = re.compile(r"(?:\bو?(?:رو[ىيت]|يروي|تروي)\s+عن(?:ه|ها)?\b|^(?:و?عنه?|وعنها):)", re.MULTILINE)
_CITATION_FORMULA = re.compile(r"(?m)(?:^|(?<=[.\n]))[ \t]*(?:و?(?:قال(?:ت|وا)?|قيل|ذكره|ذكرها|ذكر|سمعت|سئل|سألت|حدثنا|حدثني|ثنا|نا|أخبرنا|أخبرني|أنبأنا|كتب إلي)\b[^\n]*)")
_TAHDHIB_RELATION_END = re.compile(r"(?m)^\s*(?:و?(?:قال|قيل|كانت?|ذكر|قَال|مات|توفي|أخبرنا|أنبأنا|كتب|سئل|سمعت|روى ل[هه]|روى له|روى لها)).*")
_JARH_RELATION_END = re.compile(r"\b(?:سمعت|وسمعت|حدثنا|وثنا|نا عبد الرحمن|قال أبو محمد|يقول ذلك|مات سنة|توفي سنة)\b")
_DEATH = re.compile(r"\b(?:و?مات(?:ت)?|و?توفي(?:ت)?|وفاته(?:ا)?|قتل(?:ت)?)\b[^.\n]{0,125}")
_DEATH_ALTERNATIVE = re.compile(r"[.،\s]*و?قيل\s*:?\s*(?:(?:إنه\s+|أنه\s+)?مات\s+)?(?:سنة|عام)\s+[^.\n]{1,85}")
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
_NAME_END = re.compile(r"[،,؛;.]|\s+(?=(?:مولى|له صحبة|لها صحبة|من أهل|يقال|ويقال|وهو|وهي|كان|وكان|روى|روت|يروي|سمع|مات|توفي|حدث|قال|ذكر|لقي|أدرك|سكن|نزل|خال|خاله|أخو|أخوه|أخت|أخته|والد|صاحب)\b)")
_KUNYA = re.compile(r"\b(?:أبو|أبي|أبا|ابو|ابى|ابي|أم|ام)\s+\S+(?:\s+\S+)?")
_ALIAS = re.compile(r"\b(?:(?:ويقال له|ويقال لها|يقال له|يقال لها|اسمه|اسمها|كنيته|كنيتها|لقبه|لقبها)\b|"
                    r"(?:المعروف|الملقب|ويعرف) ب)\s*[:：]?\s*")
_XREF = re.compile(r"\b(?:تقدم(?:ت|وا)?|سيأتي|يأتي|تأتي|تقدمت)\b")
_CITY_NISBAS = {
    "المكي": "مكة", "المدني": "المدينة", "المديني": "المدينة", "الكوفي": "الكوفة",
    "البصري": "البصرة", "البغدادي": "بغداد", "الدمشقي": "دمشق", "المصري": "مصر",
    "الواسطي": "واسط", "الحمصي": "حمص", "الحراني": "حران", "الرازي": "الري",
    "النيسابوري": "نيسابور", "المروزي": "مرو", "الحلبي": "حلب", "الفارسي": "فارس",
    "القرطبي": "قرطبة", "الإسكندراني": "الإسكندرية", "الصنعاني": "صنعاء", "اليماني": "اليمن",
}
_LOCATION = re.compile(r"\b(?:سكن(?:ت)?|نزل(?:ت)?|نزيل|أقام(?:ت)?|من أهل)\s+(?:بـ?)?(" +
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
    kunyas: list[str]
    nisbas: list[str]
    nicknames: list[str]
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
        if self.edition.key == "tahdhib" and not codes:
            coded = re.match(r"^\(([^)]+)\)\s*", name_text)
            if coded and all(code in CODES for code in coded[1].split()):
                codes = coded[1].split()
                name_text = name_text[coded.end():]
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
                    marker = match[0].strip(" :")
                    kind = ("kunya" if marker in {"كنيته", "كنيتها"} else
                            "nickname" if marker in {"لقبه", "لقبها", "المعروف ب"} else "stated_variant")
                    aliases.append((form, kind))
                    if self.number is None:
                        targets.append(form)
        if self.number is None:
            for clause in re.split(r"[.،]", name_text):
                reference = re.search(r"\b(?:هو|هي)\s*:?\s*(.+)", clause)
                if reference:
                    targets.append(first_name(reference[1]))
        if label != name_text:
            targets.append(first_name(name_text.split(":", 1)[1]))
        indexed = self.number is None
        if indexed and not targets:
            stripped_name = re.sub(r"\s+وقد تقدم.*", "", name_text)
            if _XREF.search(name_text) and first_name(stripped_name) != full:
                targets.append(first_name(stripped_name))
        kunyas = list(dict.fromkeys(value for value, kind in aliases if kind == "kunya"))
        if _KUNYA.match(full) and not kunyas:
            identity_kunya = re.match(r"^(?:أبو|أبي|أبا|أم|ابو|ام) ?(?:عبد \S+|[^ ,.:]+)", full)
            if identity_kunya:
                kunyas.append(identity_kunya[0])
        nisbas = list(dict.fromkeys(n for n in _NAME_NISBA.findall(words(name_text)) if len(n) > 4))
        nicknames = list(dict.fromkeys(value for value, kind in aliases if kind == "nickname"))
        if indexed and self.section == "nickname" and full:
            nicknames.append(full)
        locations = set(_LOCATION.findall(clean[:heading_end + 160]))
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
        deaths = []
        years = []
        consumed = 0
        for match in _DEATH.finditer(clean, heading_end):
            if match.start() < consumed:
                continue
            quote = passage(match.start(), match.end())
            statements = [quote]
            consumed = match.end()
            while alternate := _DEATH_ALTERNATIVE.match(clean, consumed):
                statements.append(passage(alternate.start(), alternate.end()))
                consumed = alternate.end()
            deaths.extend(statements)
            sentence = " ".join(words(statement.text) for statement in statements)
            sentence = re.split(r"[؛]|\b(?:و?مولده|و?ولد|و?بلغ|و?عم[رر]ه|وهو ابن)\b", sentence)[0]
            dates = []
            for match in _DATE_START.finditer(sentence):
                phrase = re.split(r"[,،.]|\b(?:و?قيل|وقائل|منها)\b", sentence[match.end():], maxsplit=1)[0]
                variants = re.split(r"\s+أو\s+", phrase, maxsplit=1)
                values = [date_value(part) for part in variants]
                if len(values) == 2 and values[0] and values[1] and 0 < values[0] < 10 < values[1]:
                    values[0] += values[1] // 10 * 10
                dates.extend(y for y in values if y is not None)
            centuries = {year // 100 for year in dates if year >= 100}
            for year in dates:
                if year >= 100 or not centuries:
                    years.append(year)
                elif year >= 10 and len(centuries) == 1:
                    years.append(year + 100 * next(iter(centuries)))
                # A bare unit in a later alternative can leave both the
                # decade and century implicit. Keep its exact wording.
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
                         list(dict.fromkeys(aliases)), kunyas, nisbas, nicknames, sorted(locations), generation,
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
    repeats = Counter()
    for entry in _parse(edition, pages):
        repeats[entry.entry_id] += 1
        if (repeat := repeats[entry.entry_id]) > 1:
            entry.entry_id += f":r{repeat}"
        yield entry


def _parse(edition: Edition, pages):
    block = None
    section = "names"
    previous_text = None
    previous_page = None
    last_number = None
    tahdhib_anchor = None
    number_volume = None
    for page in pages:
        vol = volume(page)
        if edition.key == "tahdhib" and page["page_id"] < 190:
            continue
        if edition.key == "jarh" and vol < 2:
            continue  # Volume 1 is Taqdima, the author's methodological introduction.
        text = page["text"]
        if edition.key == "jarh" and text.startswith(("كتاب الجرح والتعديل\nتأليف", "كتاب الجرح والتعديل\nتصنيف")):
            continue  # Printed title pages contain dates that resemble unpunctuated entry numbers.
        if edition.key == "jarh" and (margin := _JARH_MARGIN.search(text)):
            page = {**page, "footnotes": "\n".join(filter(None, (page.get("footnotes"), text[margin.end():])))}
            text = text[:margin.start()]
        if previous_page is not None and page["page_id"] != previous_page + 1 and block:
            if block.parts:
                yield block.read()
            block = None
        if edition.key == "jarh" and vol != number_volume:
            last_number = None
            number_volume = vol
        if previous_page is not None and page["page_id"] != previous_page + 1:
            last_number = None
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
        events = []
        for m in start.finditer(text):
            if edition.key == "jarh" and m["separator"] is None:
                start_of_line = text.rfind("\n", 0, m.start()) + 1
                if text[start_of_line:m.start()].strip() or re.match(r"(?:عن|قال|في|سنة|قبل|بعد|هـ?|م|ك)\b", text[m.end():]):
                    continue
            if m["number"]:
                number = int(m["number"])
                if not number or (edition.key == "tahdhib" and number > 8045):
                    continue
                nearby = last_number is None or last_number - 80 <= number <= last_number + 100
                if edition.key == "tahdhib":
                    line = unmarked(text[m.end():].split("\n", maxsplit=1)[0])
                    prefix = _LEADING_CODES.match(line)
                    strong = number >= 100 and (line.startswith(("تمييز", "(تمييز")) or
                                                prefix and all(code in CODES for code in prefix[1].split()))
                    if strong:
                        # The witness can repeat hundreds of printed numbers, as at
                        # v. 18, pp. 24–25. Consecutive headings reestablish the run.
                        if tahdhib_anchor is not None and abs(number - tahdhib_anchor) <= 10:
                            last_number = number
                        tahdhib_anchor = number
                    if not nearby and not strong:
                        continue
                elif not nearby:
                    continue
                if nearby:
                    last_number = max(number, last_number or 0)
            events.append((m.start(), m.end(), m, False))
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
