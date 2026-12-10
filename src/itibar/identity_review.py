"""Cited narrator and listening evidence for the review packets."""

from collections import defaultdict
import re

from itibar import conditional, identity_evidence, lists
from itibar.chain_decode import name_key

_NAMED_HEARING = re.compile(
    r"(?:^|[ :،؛])(?:سمع|سماع) (?P<names>[^.؛:\n]{2,100}?) من "
    r"(?P<subject>[^.؛:\n]{2,75}?) (?P<when>قبل|بعد)\s*"
    r"(?:(?:ان |ما )?(?:يختلط|اختلط|يتغير|تغير)\b|"
    r"(?:الاختلاط|اختلاطه|التغير|تغيره|احتراق كتبه)\b)"
)


def topic_outcomes(con, entries):
    nodes = con.sql("""
        SELECT id, name, tree_id, lft, rgt, group_id FROM topics ORDER BY tree_id, lft, id
    """).fetchall()
    names = defaultdict(list)
    for node in nodes:
        names[topic_key(node[1])].append(node)
    for book, indexed in entries.items():
        for entry in indexed.values():
            if entry["kind"] not in {"topic", "cross_reference"}:
                continue
            exact = names[topic_key(entry["wording"])] if entry["kind"] == "topic" else []
            groups = sorted({gid for _, _, tree, left, right, _ in exact for _, _, t, lo, hi, gid in nodes
                             if t == tree and left <= lo and hi <= right and gid is not None})
            yield {"list": book, "entry": entry["index"], "kind": entry["kind"], "wording": entry["wording"],
                   "citation": entry["url"], "topic_ids": sorted(n[0] for n in exact), "pooled_group_ids": groups,
                   "outcome": "cross_reference" if entry["kind"] == "cross_reference" else
                              "pooled" if groups else "topic_unmapped"}


def topic_key(text):
    value = lists.review_normalize(text)
    return re.sub(r"^(?:حديث|باب|ذكر) ", "", value).strip()


def hearing_lists(text):
    """Read explicit lists that put the timing before the named students."""
    normalized = conditional._n_keep(text)
    # The existing names-first patterns also accept ordinary prose before
    # «ممن سمع منه». Keep those passages for a reader without labeling them.
    for side, pattern in conditional.LIST_PATTERNS[:2]:
        for match in pattern.finditer(normalized):
            names = match["names"].strip()
            if (re.match(r"(?:وممن|ممن|فممن|من|فسماعه|فحديثه|فهو|فليس|فلا|فانه|فان|قال)\b", names)
                    or re.match(r"\s*(?:ممن|فممن) ", normalized[match.end():])):
                continue
            yield side, names


def named_hearing(text, subject, names):
    """Read a named pupil whose hearing is explicitly dated to a named teacher."""
    normalized = conditional._n_keep(text)
    for match in _NAMED_HEARING.finditer(normalized):
        if (re.search(r"(?:\bلم|\bما|\bلا)\s*$", normalized[:match.start()]) or
                subject not in names.get(name_key(match["subject"]), ())):
            continue
        yield "before" if match["when"] == "قبل" else "after", match["names"]


def rajab_sections(pages, headings):
    aliases = {"صالح بن نبهان مولى التوأمة": "صالح مولى التوأمة",
               "عبد العزيز بن محمد الدراوردي": "عبد العزيز الدراوردي",
               "أيوب بن عتبة اليمامي": "أيوب بن عتبة",
               "أبو معشر نجيح السندي": "أبو معشر",
               "محمد بن خازم أبو معاوية الضرير": "أبو معاوية الضرير محمد بن خازم"}
    # These two names appear in the list of students within Ibn Abī ʿArūba's entry.
    students = {"الفضل بن دكين", "ابن أبي عدي"}
    boundaries = defaultdict(dict)
    for name, page, _ in headings:
        if name in students or page not in pages:
            continue
        forms = {name_key(name), name_key(aliases.get(name, name))}
        for i, line in enumerate(pages[page]["text"].splitlines()):
            heading = line.strip().lstrip("(")
            tokens = name_key(heading)
            if tokens[:1] in {("ومنهم",), ("فمنهم",)}:
                tokens = tokens[1:]
            elif not heading.startswith('"') and (i or page != 674):
                continue
            if any(tokens[:len(form)] == form for form in forms):
                boundaries[page][i] = name
                break
    subject = None
    for page, witness in sorted(pages.items()):
        paragraph = []
        for i, line in enumerate(witness["text"].splitlines()):
            if i in boundaries[page] or line.startswith(("النوع ", "الضرب ", "من يلتحق ", "ذكر من ضعف ")):
                if subject and paragraph:
                    yield subject, witness["citation"], "\n".join(paragraph)
                paragraph = []
                subject = boundaries[page].get(i)
            if subject:
                paragraph.append(line)
        if subject and paragraph:
            yield subject, witness["citation"], "\n".join(paragraph)


class PacketEvidence:
    def __init__(self, con, directory):
        self.classical = identity_evidence.ClassicalEvidence(directory)
        self.names = defaultdict(set)
        for key, rid in self.classical.names:
            self.names[key].add(rid)
        self.entry_rids = defaultdict(set)
        for rid, cards in self.classical.cards.items():
            for card in cards:
                if card["confidence"] == "high":
                    self.entry_rids[card["entry_id"]].add(rid)
        self.corpus = {
            rid: {"full_name": name, "nickname": nick, "death": death, "generation": gen, "city": city}
            for rid, name, nick, death, gen, city in con.sql("""
                SELECT id, name, nickname, death_year, tabaka, iqama FROM rawis ORDER BY id
            """).fetchall()
        }
        self.conditional_sources = defaultdict(list)
        for book, entries in ((conditional.KAWAKIB, conditional.kawakib_entries()),
                              (conditional.ALAI, conditional.alai_entries()),
                              (conditional.IGHTIBAT, conditional.ightibat_entries())):
            for entry in entries:
                candidates = self.heading(entry["head"])
                if not candidates:
                    continue
                cit = f"[{conditional.BOOK_TITLES[book]}](https://shamela.ws/book/{book}/{entry['page_id']})"
                for rid in candidates:
                    self.conditional_sources[rid].append((cit, entry["text"], sorted(candidates)))
        rajab_pages = {p["page_id"]: p for p in conditional.kawakib_pages(conditional.SRC_RAJAB)}
        for name, citation, quote in rajab_sections(rajab_pages, conditional.IBN_RAJAB_NAMES):
            candidates = self.heading(name)
            for rid in candidates:
                self.conditional_sources[rid].append((citation, quote, sorted(candidates)))

    def heading(self, written):
        key = name_key(written)
        for n in range(len(key), 2, -1):
            if self.names.get(key[:n]):
                return self.names[key[:n]]
        return set()

    def cards(self, rawis, edges=(), all_neighbors=False):
        directed = set(edges)
        receipts = []
        for rid in sorted({rid for rid in rawis if rid in self.corpus}):
            variants = []
            for bio in self.classical.cards.get(rid, ()):
                nearby = []
                for relation in bio["relationships"]:
                    other = self.entry_rids.get(relation["entry_id"], set())
                    if all_neighbors or any((rid, r) in directed if relation["direction"] == "teacher"
                                            else (r, rid) in directed for r in other):
                        nearby.append({**relation, "corpus_ids": sorted(other)})
                variants.append({**bio, "relationships": nearby})
            receipts.append({"rawi_id": rid, "corpus_metadata": self.corpus[rid],
                             "classical_biographies": variants})
        return receipts

    def candidate_spans(self, text, students):
        terms = name_key(text)
        i = 0
        hits = []
        while i < len(terms):
            for j in range(min(len(terms), i + 15), i, -1):
                key = terms[i:j]
                candidates = self.names.get(key, set()) & students
                if not candidates and key[0].startswith("و"):
                    key = (key[0][1:], *key[1:])
                    candidates = self.names.get(key, set()) & students
                if candidates:
                    hits.append({"normalized_name": " ".join(key), "candidates": sorted(candidates),
                                 "rawi_id": next(iter(candidates)) if len(candidates) == 1 else None})
                    i = j
                    break
            else:
                i += 1
        return hits

    def hearing(self, rawi, biographies):
        students = {student for student, teacher in self.classical.edges if teacher == rawi}
        passages = self.conditional_sources.get(rawi, [])[:]
        for bio in biographies:
            passages.extend((q["citation"], q["text"], [rawi]) for q in bio["critics"])
        receipts = []
        evidence_ids = {rawi}
        for citation, text, candidates in passages:
            for quote in re.split(r"(?<=[.؛])\s+|\n+", text):
                # Keep original wording, including reports of changes and hearing by city.
                normalized = conditional._n_keep(quote)
                if not re.search(r"اختلط|اختلاط|تغير|سماع|سمع منه|سمعوا منه", normalized):
                    continue
                findings = []
                readings = dict.fromkeys((*hearing_lists(quote), *named_hearing(quote, rawi, self.names)))
                for side, written_names in readings:
                    named = self.candidate_spans(written_names, students)
                    for item in named:
                        evidence_ids.update(item["candidates"])
                    findings.append({"hearing": side, "names": named, "written_names": written_names})
                receipts.append({"citation": citation, "quote": quote.strip(), "subject_candidates": candidates,
                                 "named_students": findings})
        return receipts, evidence_ids
