"""Build a source-cited classical graph and separately link it to corpus narrators."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import data, grades, paths
from itibar.chain_decode import name_key, region_tokens
from itibar.identity_fetch import EDITIONS, SOURCE
from itibar.identity_parse import Biography, CODES, Passage, parse, read_source, words


OUT = paths.OUT_DIR / "identity"
_SOURCE_CODES = {"خ": 1, "م": 2, "ت": 3, "د": 4, "س": 5, "ق": 6}
_INCOMPLETE = {"بن", "بنت", "ابو", "عبد", "ام", "مولى"}
_HEAD = {"عبد", "ابو", "ام", "بن", "بنت"}
_QUALIFIER = re.compile(r"\s+(?:وهو|وهي|وفي|وكذا|فقط|وغيره|وغيرها|وغيرهما|وغيرهم|غيره|مرسلا|من حديث|سمعت|سئل|حديثا|قيل|وقيل|روى|مولى)\b")
_TITLE = re.compile(r"^(?:والد|وابنه|ابنه|وأبوه|أبوه|وأبيه|أبيه|وأخوه|أخوه|أخيه|وعمه|عمه|وجده|جده|الحافظ|القاضي|الشيخ)(?:\s+|\s*:)")
_PARENTHESES = re.compile(r"\(([^()]*)\)")
_DELIMITERS = re.compile(r"\s*[,،؛]\s*|\.(?=\s+و)\s*")
_COORD = re.compile(r"(?<!\S)و(?=[^\W\d_])")
_NON_PERSON = {"النبي", "رسول", "الله", "قال", "بعض", "رجل", "امراة", "وغيره", "وغيرهم", "وغيرها"}


def specific(key: tuple[str, ...]) -> bool:
    return (len(key) >= 3 and any(k in key for k in ("بن", "بنت")) or
            len(key) >= 2 and any(k.startswith("ال") and len(k) >= 4 for k in key[1:]))


def name_forms(name: str, variants: bool = True):
    key = name_key(name)
    if not key or key[0] in _NON_PERSON:
        return
    yield key, "exact"
    if not variants:
        return
    root = 2 if key[0] in _HEAD else 1
    for length in range(root, len(key)):
        subset = key[:length]
        if subset[-1] not in _INCOMPLETE:
            yield subset, "prefix"
    # «سفيان الثوري» and «ابن عيينة» are conventional forms of the lineage.
    for token in key[root:]:
        if token.startswith("ال") and len(token) >= 4:
            yield (*key[:root], token), "nisba"
    lineage = key[root:] if key[:1] not in {("بن",), ("بنت",)} else key
    for i, token in enumerate(lineage[:-1]):
        if token not in {"بن", "بنت"}:
            continue
        end = i + (3 if lineage[i + 1] in {"ابو", "ام", "عبد"} else 2)
        if end <= len(lineage):
            yield lineage[i:end], "patronymic"



class Dictionary:
    """The search index and edges use one dictionary's entries only."""

    def __init__(self, entries: list[Biography]):
        self.entries = {e.entry_id: e for e in entries}
        if len(entries) != len(self.entries):
            raise ValueError("Duplicate dictionary entry key")
        self.index = defaultdict(dict)
        self.forms = []
        self.redirects = {}
        self.edges = defaultdict(list)
        for entry in entries:
            if not entry.is_reference:
                self.add(entry.entry_id, entry.name_forms)
        for entry in entries:
            if entry.is_reference and entry.section != "errata":
                self.redirects[entry.entry_id] = self.redirect(entry)
        for entry in entries:
            if self.redirects.get(entry.entry_id):
                self.add(self.redirects[entry.entry_id], [(entry.full_name, "cross_reference")], entry)
        self.lookup = lru_cache(maxsize=80000)(self._lookup)

    def add(self, entry_id, forms, witness=None):
        source = witness or self.entries[entry_id]
        rank = {"exact": 4, "nisba": 3, "prefix": 2, "patronymic": 1}
        used = set()
        for form, provenance in forms:
            for key, mode in name_forms(form):
                if (key, form, mode) in used:
                    continue
                used.add((key, form, mode))
                known = self.index[key]
                known[entry_id] = max(known.get(entry_id, 0), rank[mode])
                self.forms.append({"entry_id": entry_id, "text": form if mode == "exact" else " ".join(key),
                                   "key": " ".join(key), "kind": provenance if mode == "exact" else mode,
                                   "source_entry": source.entry_id, "page": source.page, "citation": source.citation})

    def redirect(self, entry: Biography) -> str | None:
        matches = set()
        for form in (*entry.redirects, entry.full_name):
            key = name_key(form)
            if not key:
                continue
            hits = self.index.get(key, {})
            if len(hits) == 1 and (max(hits.values()) == 4 or specific(key)):
                matches.update(hits)
        return next(iter(matches)) if len(matches) == 1 else None

    def _lookup(self, key):
        return tuple(sorted(self.index.get(key, ())))

    def candidates(self, name):
        return self.lookup(name_key(name))

    def relationship_rows(self):
        pending = []
        for entry in self.entries.values():
            eid = self.redirects.get(entry.entry_id) if entry.is_reference else entry.entry_id
            for direction, passage in entry.relationships:
                for mention, codes, offset, written in self.mentions(passage.text, eid):
                    page, citation = passage.page, passage.citation
                    for boundary, p, ref in passage.page_breaks:
                        if boundary > offset:
                            break
                        page, citation = p, ref
                    ids = tuple(other for other in self.candidates(mention) if other != eid)
                    resolved = eid is not None and len(ids) == 1
                    edge = self.edge(eid, ids[0], direction) if resolved else (None, None)
                    row = {"dictionary": entry.dictionary, "source_entry": entry.entry_id,
                           "direction": direction, "page": page, "citation": citation,
                           "mention": mention, "written": written, "codes": codes, "candidates": list(ids),
                           "student": edge[0], "teacher": edge[1],
                           "resolution": "name" if resolved else "multiple_candidates" if ids else "no_candidate"}
                    if resolved:
                        self.edges[edge].append(row)
                    pending.append((eid, ids, row))
        # A separately identified relationship in the opposite entry can settle a short form.
        for eid, ids, row in pending:
            if eid and not row["student"] and len(ids) > 1:
                edges = [self.edge(eid, other, row["direction"]) for other in ids]
                matches = [edge for edge in edges if any(
                    claim["direction"] != row["direction"] and claim["resolution"] == "name"
                    for claim in self.edges.get(edge, ()))]
                if len(matches) == 1:
                    row.update(student=matches[0][0], teacher=matches[0][1], resolution="reciprocal")
                    self.edges[matches[0]].append(row)
            if row["student"]:
                other = row["student"] if row["direction"] == "student" else row["teacher"]
                key = name_key(row["mention"])
                self.forms.append({"entry_id": other, "text": row["written"], "key": " ".join(key),
                                   "kind": "list_mention", "source_entry": row["source_entry"],
                                   "page": row["page"], "citation": row["citation"]})
            yield row

    @staticmethod
    def edge(owner, other, direction):
        return (owner, other) if direction == "teacher" else (other, owner)

    def mentions(self, text: str, owner: str | None):
        # Splitting at waw alone would split names such as وكيع. Try a division
        # only when the left and the right read as known names.
        start = 0
        for delimiter in [*_DELIMITERS.finditer(text), None]:
            end = delimiter.start() if delimiter else len(text)
            chunk = text[start:end]
            if words(chunk).lstrip("و ") in {"غيره", "غيرها", "غيرهم", ""}:
                start = delimiter.end() if delimiter else len(text)
                continue
            base = start
            for marker in _COORD.finditer(chunk):
                if marker.start() <= base - start:
                    continue
                before = chunk[base - start:marker.start()]
                after = chunk[marker.end():]
                left, _, _ = self.mention(before, owner)
                right, _, _ = self.mention(after, owner)
                if self.candidates(left) and (self.candidates(right) or self.has_name_prefix(right)):
                    mention, codes, offset = self.mention(before, owner)
                    yield mention, codes, base + offset, before.strip()
                    base = start + marker.end()
            mention, codes, offset = self.mention(chunk[base - start:], owner)
            if mention and name_key(mention):
                yield mention, codes, base + offset, chunk[base - start:].strip()
            start = delimiter.end() if delimiter else len(text)

    def has_name_prefix(self, name):
        key = name_key(name)
        return any(specific(key[:i]) and self.lookup(key[:i]) for i in range(3, len(key)))

    def mention(self, value, owner):
        code_symbols = []
        for group in _PARENTHESES.findall(value):
            symbols = group.split()
            if symbols and all(symbol in CODES for symbol in symbols):
                code_symbols.extend(symbols)
        cleaned = words(_PARENTHESES.sub("", value)).strip(" .،:؛[]")
        if cleaned[:1] == "و" and not self.candidates(cleaned):
            without_waw = cleaned[1:].lstrip()
            if self.candidates(without_waw) or self.has_name_prefix(without_waw) or _TITLE.match(without_waw):
                cleaned = without_waw
        if cleaned in {"أبيه", "أبوه", "أبيهما", "ابيه", "ابوه"} and owner:
            key = name_key(self.entries[owner].full_name)
            if "بن" in key[1:]:
                cleaned = " ".join(key[key.index("بن", 1) + 1:])
        cleaned = _TITLE.sub("", cleaned)
        cleaned = _QUALIFIER.split(cleaned, maxsplit=1)[0].strip(" .،:؛")
        # A kunya can precede the full name. Use it as a second form of the
        # same span when the full name is independently indexed.
        key = name_key(cleaned)
        if key and not self.lookup(key) and key[0] in {"ابو", "ام"}:
            for j in (2, 3):
                if specific(key[j:]) and self.lookup(key[j:]):
                    cleaned = " ".join(key[j:])
                    break
        return cleaned, list(dict.fromkeys(code_symbols)), len(value) - len(value.lstrip())


def link_entries(con, dictionaries):
    scale = grades.load()
    profiles = {}
    postings = defaultdict(dict)
    for rid, name, alias, tabaka, rank_no, rank, death, city, death_place, bukhari, muslim in con.sql("""
        SELECT id, name, nickname, tabaka, rank_no, rank, death_year, iqama, death_place, is_bukhari, is_muslim
        FROM rawis ORDER BY id
    """).fetchall():
        if rid in scale.placeholders:
            continue
        flags = {book for book, present in ((1, bukhari), (2, muslim)) if present}
        profiles[rid] = (name or "", alias or "", tabaka, death, region_tokens(city) | region_tokens(death_place),
                         scale.is_companion(rank_no, rank or ""), flags)
        for form in (name or "", alias or ""):
            for key, mode in name_forms(form):
                if specific(key):
                    postings[key][rid] = max(postings[key].get(rid, 0), 4 if mode == "exact" else 2)

    for dictionary in dictionaries:
        forms = defaultdict(set)
        for row in dictionary.forms:
            key = tuple(row["key"].split())
            if specific(key):
                forms[row["entry_id"]].add((key, row["kind"] in {"heading", "stated_variant", "cross_reference"}))
        for entry in dictionary.entries.values():
            if entry.is_reference:
                continue
            locations = region_tokens("،".join(entry.locations))
            cited_books = {_SOURCE_CODES[c] for c in entry.book_codes if c in _SOURCE_CODES}
            if "ع" in entry.book_codes:
                cited_books.update(_SOURCE_CODES.values())
            if "٤" in entry.book_codes:
                cited_books.update({3, 4, 5, 6})
            viable = {}
            for key, direct in sorted(forms[entry.entry_id]):
                for rid, corpus_weight in postings.get(key, {}).items():
                    name_strength = (5 if direct else 2) + corpus_weight + min(6, len(key))
                    if rid not in viable or viable[rid][0] < name_strength:
                        viable[rid] = (name_strength, key, direct and corpus_weight == 4)
            scores = []
            for rid, (strength, key, exact) in viable.items():
                name, alias, gen, death, city, companion, flags = profiles[rid]
                yr_match = bool(death and death in entry.death_years)
                yr_conflict = bool(death and entry.death_years and len(entry.death_years) <= 3
                                   and min(abs(death - y) for y in entry.death_years) > 4)
                gen_conflict = (entry.generation == "companion" and not companion or
                                entry.generation == "successor" and companion)
                city_match = sorted(locations & city)
                book_match = sorted(cited_books & flags)
                score = strength + 5 * yr_match + 2 * bool(city_match) + bool(book_match)
                score -= 7 * yr_conflict + 7 * gen_conflict
                evidence = {
                    "name_key": " ".join(key), "exact_form": exact, "corpus_name": name, "corpus_nickname": alias,
                    "dictionary_name_candidates": len(dictionary.lookup(key)),
                    "corpus_generation": gen, "classical_generation": entry.generation, "generation_conflict": gen_conflict,
                    "corpus_death": death, "classical_deaths": entry.death_years, "death_match": yr_match,
                    "death_conflict": yr_conflict, "places_in_common": city_match, "corpus_book_flags_in_common": book_match,
                }
                scores.append((score, rid, strength, evidence))
            scores.sort(key=lambda row: (-row[0], row[1]))
            if not scores:
                continue
            score, rid, strength, evidence = scores[0]
            margin = score - scores[1][0] if len(scores) > 1 else None
            distinct = evidence["dictionary_name_candidates"] == 1
            decisive = (distinct and (evidence["exact_form"] or strength >= 11) or
                        evidence["death_match"] and strength >= 8)
            confidence = "high" if (decisive and score >= 12 and not (
                evidence["death_conflict"] or evidence["generation_conflict"]) and (
                margin is None or margin >= 4)) else "medium" if score >= 8 and margin != 0 else "unresolved"
            yield {"entry_id": entry.entry_id, "dictionary": entry.dictionary, "page": entry.page,
                   "citation": entry.citation, "rawi_id": rid if confidence != "unresolved" else None,
                   "confidence": confidence, "score": score, "margin": margin,
                   "candidates": [candidate[1] for candidate in scores], "evidence": evidence}


def write_table(path: Path, rows: list[dict]) -> None:
    temporary = path.with_suffix(".parquet.tmp")
    pq.write_table(pa.Table.from_pylist(rows), temporary)
    temporary.replace(path)


def make_cards(entries, dictionary_edges, links, corpus):
    links_by_rawi = defaultdict(list)
    relations = defaultdict(dict)
    for row in dictionary_edges:
        student, teacher = row["student"], row["teacher"]
        if student is None or teacher is None:
            continue
        citation = {"page": row["page"], "citation": row["citation"], "source_entry": row["source_entry"],
                    "written": row["written"], "codes": row["codes"], "resolution": row["resolution"]}
        for owner, other, relation in ((student, teacher, "teacher"), (teacher, student, "student")):
            relations[owner].setdefault((other, relation), []).append(citation)
    for row in links:
        if row["rawi_id"] is not None:
            links_by_rawi[row["rawi_id"]].append(row)
    for rawi, name, nick, death, gen, city in corpus:
        refs = links_by_rawi.get(rawi, ())
        variants = []
        for row in sorted(refs, key=lambda row: (row["confidence"] != "high",
                                                  row["dictionary"] != "tahdhib", -row["score"], row["entry_id"])):
            eid = row["entry_id"]
            entry = entries[eid]
            neighbors = [{"entry_id": other, "full_name": entries[other].full_name,
                          "direction": role, "citations": citations}
                         for (other, role), citations in sorted(relations.get(eid, {}).items())]
            variants.append({"entry_id": eid, "dictionary": entry.dictionary, "full_name": entry.full_name,
                             "death_years": entry.death_years, "locations": entry.locations,
                             "kunyas": entry.kunyas, "nisbas": entry.nisbas, "nicknames": entry.nicknames,
                             "classical_generation": entry.generation, "corpus_generation": row["evidence"]["corpus_generation"],
                             "book_codes": entry.book_codes, "confidence": row["confidence"],
                             "page": entry.page, "citation": entry.citation, "relationships": neighbors})
        yield {"rawi_id": rawi, "corpus_metadata": {"name": name, "nickname": nick, "death_year": death,
                                                  "generation": gen, "city": city}, "biographies": variants}


def coverage(con, links):
    confidence = {}
    order = {"unresolved": 0, "medium": 1, "high": 2}
    for row in links:
        rid, state = row["rawi_id"], row["confidence"]
        if rid is not None and order[state] > order[confidence.get(rid, "unresolved")]:
            confidence[rid] = state
    counts = defaultdict(Counter)
    ambiguous = grades.load().placeholders
    for rid, tabaka, uses in con.sql("""
       SELECT r.id, r.tabaka, coalesce(n.uses, 0) FROM rawis r LEFT JOIN
          (SELECT rawi_id, count(*) uses FROM sanad_rawis GROUP BY rawi_id) n ON n.rawi_id=r.id
       ORDER BY r.id
    """).fetchall():
        if rid in ambiguous:
            continue
        band = confidence.get(rid, "unresolved")
        for gen in ("all", str(tabaka or 0)):
            counts[gen][f"{band}_narrators"] += 1
            counts[gen][f"{band}_chain_positions"] += uses
    return dict(sorted(counts.items()))


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def link_sample(entries, links, limit=200):
    eligible = [r for r in links if r["confidence"] == "high"]
    order = lambda r: sha256(f"itibar:identity-links:v1:{r['entry_id']}:{r['rawi_id']}".encode()).digest()
    for row in sorted(eligible, key=order)[:limit]:
        entry = entries[row["entry_id"]]
        yield {**row, "classical_name": entry.full_name, "classical_heading": entry.heading,
               "classical_cities": entry.locations, "book_codes": entry.book_codes}


def build(source=SOURCE, out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    dictionaries = [Dictionary(list(parse(edition, read_source(edition, source)))) for edition in EDITIONS]
    relationships = [row for dictionary in dictionaries for row in dictionary.relationship_rows()]
    entries = {eid: e for dictionary in dictionaries for eid, e in dictionary.entries.items()}
    con = data.views()
    links = list(link_entries(con, dictionaries))
    report = {"coverage": coverage(con, links), "dictionaries": {}}
    placeholders = grades.load().placeholders
    rawis = [row for row in con.sql("""
        SELECT id, name, nickname, death_year, tabaka, iqama FROM rawis ORDER BY id
    """).fetchall() if row[0] not in placeholders]
    for dictionary in dictionaries:
        key = next(iter(dictionary.entries.values())).dictionary
        numbering = defaultdict(Counter)
        for entry in dictionary.entries.values():
            if entry.entry_number is not None:
                volume = "all" if key == "tahdhib" else entry.entry_id.split(":")[1]
                numbering[volume][entry.entry_number] += 1
        report["dictionaries"][key] = {
            "numbering": {vol: {"last": max(numbers),
                                "gaps": sorted(set(range(1, max(numbers) + 1)) - numbers.keys()),
                                "repeats": sorted(n for n, count in numbers.items() if count > 1)}
                          for vol, numbers in numbering.items()},
            "entries_by_section": dict(Counter(entry.section for entry in dictionary.entries.values())),
            "relationship_mentions": dict(Counter(r["resolution"] for r in relationships if r["dictionary"] == key)),
            "resolved_distinct_edges": len(dictionary.edges),
            "redirects_resolved": sum(r is not None for r in dictionary.redirects.values()),
            "redirects_seen": len(dictionary.redirects),
            "link_candidates": dict(Counter(row["confidence"] for row in links if row["dictionary"] == key)),
        }
    con.close()
    def quote(passage: Passage):
        return {"text": passage.text, "page": passage.page, "citation": passage.citation,
                "page_breaks": [{"offset": offset, "page": page, "citation": citation}
                                for offset, page, citation in passage.page_breaks]}

    write_table(out / "entries.parquet", [asdict(entry) | {
        "name_forms": [{"name": name, "kind": kind} for name, kind in entry.name_forms],
        "relationships": [{"direction": side, **quote(p)} for side, p in entry.relationships],
        "death_statements": [quote(p) for p in entry.death_statements],
        "critics": [quote(p) for p in entry.critics],
    } for entry in entries.values()])
    write_table(out / "names.parquet", [form for dictionary in dictionaries for form in dictionary.forms])
    write_table(out / "teachers_students.parquet", relationships)
    write_table(out / "links.parquet", links)
    write_table(out / "cards.parquet", list(make_cards(entries, relationships, links, rawis)))
    write_jsonl(out / "link_sample.jsonl", link_sample(entries, links))
    (out / "coverage.json").write_text(json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    print(f"Identity layer: {len(entries):,} entries, {len(relationships):,} relationships, {len(links):,} link proposals")


if __name__ == "__main__":
    build()
