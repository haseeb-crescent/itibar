"""Map Tuḥfa occurrences and compare their routes without matching on source IDs."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from difflib import SequenceMatcher
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

import pyarrow.parquet as pq

from itibar import bundle, config, data, grades, load, paths, structure
from itibar.chain_decode import name_key
from itibar.chains_extra import interval
from itibar.identity_audit import MizziEvidence, agreement, classify_previous, missing_classification, position, scratch_impact
from itibar.mizzi import BOOK_IDS, Name, entries
from itibar.mizzi_fetch import SOURCE
from itibar.text import normalize as N

BOOKS = {bid: x for bid, x in enumerate(
    ["al-Bukhārī", "Muslim", "al-Tirmidhī", "Abū Dāwūd", "al-Nasāʾī", "Ibn Mājah"], 1)}
OUT = paths.OUT_DIR / "audit_external"
_ABBREVIATED = {"ابيه", "امه", "اخيه", "عمه", "جده", "رجل", "امراه", "احدهما", "فلان"}
_NON_NAMES = {"كان", "نحوه", "مثله", "اسناده", "رسول", "النبي", "وقال", "قال", "جميعا",
              "فيه", "من", "عن", "قراءه", "باسناد"}


@dataclass(frozen=True)
class Record:
    hid: int
    book: int
    no: int
    group: int | None
    nass: str
    prefix: str
    matn: str
    taraf: str


@dataclass(frozen=True)
class Match:
    record: Record
    wording: int
    names: int
    chapter: int
    margin: int
    matched_words: tuple[str, ...]


def _text(text: str) -> tuple[str, ...]:
    return tuple(t.cmp for t in N.tokens(text) if t.kind == "word" and t.cmp)


def _grams(key, width):
    return {key[i:i + width] for i in range(len(key) - width + 1)}


def _has(short: tuple, full: tuple):
    return bool(short and any(full[i:i + len(short)] == short for i in range(len(full) - len(short) + 1)))


def _variants(key):
    if len(key) >= 3 and key[1] == "بن":
        return (key, key[:3], ("بن", key[2]), key[:1])
    return (key,)


class Reader:
    def __init__(self, con):
        self.records = {}
        self.texts = {}
        self.names = {}
        self.postings = defaultdict(set)
        for hid, bid, no, gid, nass, start, end, taraf in con.sql("""
            SELECT id, book_id, no_inbook, group_id, coalesce(nass, ''), matn_start, matn_end, coalesce(taraf_nass, '')
            FROM hadiths WHERE book_id BETWEEN 1 AND 6 ORDER BY id
        """).fetchall():
            prefix = nass[:start] if start and start <= len(nass) else nass[:200]
            matn = nass[start:end] if start is not None and end and 0 <= start < end <= len(nass) else nass
            if len(matn) < 15:
                matn = nass[start:] if start and start < len(nass) else nass
            rec = Record(hid, bid, no or 0, gid, nass, prefix, matn, taraf)
            a, b = _text(matn)[:165], _text(taraf)[:65]
            raw = _text(nass)[:180]
            self.records[hid] = rec
            self.texts[hid] = a, b, raw
            self.names[hid] = name_key(prefix)
            for n in (2, 3):
                for gram in _grams(a, n) | _grams(b, n) | _grams(raw, n):
                    self.postings[bid, gram].add(hid)
        chapters = defaultdict(set)
        for gid, title in con.sql("""
            SELECT group_id, name FROM topics WHERE group_id IS NOT NULL AND name IS NOT NULL
        """).fetchall():
            chapters[gid].add(name_key(title))
        self.chapters = chapters
        self.chapter_ranges = {}

    @lru_cache(maxsize=45000)
    def rank(self, bid: int, opening: str, chapter: str, routes):
        search = _text(re.split(r"(?:\.{2,}|…+|في ترجمة|الحديث الذي)", opening, maxsplit=1)[0])[:50]
        if len(search) < 3:
            return (), "insufficient_opening"
        votes = Counter()
        for width in (3, 2):
            for gram in sorted(_grams(search, width)):
                hits = self.postings.get((bid, gram), ())
                if len(hits) <= (250 if width == 3 else 95):
                    votes.update(hits)
        if not votes:
            return (), "opening_not_found"
        chapter_key = name_key(chapter)
        anchors = {name_key(n.expanded) for route in routes for n in route}
        anchors = {a for a in anchors if len(a) >= 2 and not set(a) & _NON_NAMES}
        ranked = []
        for hid in sorted(votes, key=lambda h: (-votes[h], h))[:50]:
            rec = self.records[hid]
            # Compare the wording and raw written names. No sanad or rawi IDs are loaded here.
            text_match = max((SequenceMatcher(None, search, text, autojunk=False).find_longest_match()
                              for text in self.texts[hid]), key=lambda m: m.size)
            wording = text_match.size
            if wording < min(4, len(search)):
                continue
            written = self.names[hid]
            names = sum(any(_has(alias, written) for alias in _variants(key) if len(alias) >= 2)
                        for key in anchors)
            ch = int(bool(chapter_key and any(_has(chapter_key, c) for c in self.chapters.get(rec.group, ()))))
            # Titles in the corpus are subject headings, so only use them as a weak tie-breaker.
            score = min(20, wording) * 4 + min(7, names) * 3 + ch
            ranked.append((score, hid, wording, names, ch, tuple(search[text_match.a:text_match.a + wording])))
        return tuple(ranked), "opening_not_found"

    def match(self, bid: int, opening: str, chapter: str, routes):
        ranked, status = self.rank(bid, opening, chapter, routes)
        if not ranked:
            return None, status
        bounds = self.chapter_ranges.get((bid, name_key(chapter)))
        if bounds:
            ranked = [(score + bonus, hid, wording, names, topic + bonus, quote)
                      for score, hid, wording, names, topic, quote in ranked
                      for bonus in (3 * (bounds[0] <= self.records[hid].no <= bounds[1]),)]
        ranked = sorted(ranked, key=lambda row: (-row[0], row[1]))
        score, hid, wording, names, ch, quote = ranked[0]
        margin = score - ranked[1][0] if len(ranked) > 1 else score
        if wording < 7 and names < 1:
            return None, "weak_evidence"
        if margin < 3:
            return None, "multiple_records"
        return Match(self.records[hid], wording, names, ch, margin, quote), "mapped"


def lineage_key(value):
    key = name_key(value)
    if key and key[0].startswith("ال") and len(key[0]) > 3:
        return (key[0][2:], *key[1:])
    return key


class Identities:
    def __init__(self, con):
        self.names = {}
        self.index = defaultdict(set)
        self.metadata = {}
        self.placeholders = set(grades.load().placeholders)
        for rid, name, alias, tabaka, count in con.sql(
            "SELECT id, name, nickname, tabaka, riwaya_qty FROM rawis ORDER BY id"
        ).fetchall():
            keys = tuple(k for k in {lineage_key(name), lineage_key(alias)} if k)
            self.names[rid] = keys
            self.metadata[rid] = (name or alias or "", tabaka or 0, count or 0)
            if rid not in self.placeholders:
                for key in keys:
                    self.index[key].add(rid)
                    for length in range(3, len(key)):
                        if "بن" in key[1:length] and key[length - 1] not in {"بن", "ابو", "عبد", "ام"}:
                            self.index[key[:length]].add(rid)

    @lru_cache(maxsize=50000)
    def lookup(self, name: Name):
        key = lineage_key(name.expanded)
        if not key or key[0] in _ABBREVIATED or set(key) & _NON_NAMES:
            return None
        # Distinguish an exact short alias on one row from a short form shared
        # with a longer lineage on another row. Trust a unique supported
        # lineage only when it includes a complete paternal name.
        for length in range(len(key), 2, -1):
            prefix = key[:length]
            if "بن" not in prefix[1:] or prefix[-1] in {"بن", "ابو", "ام", "عبد"}:
                continue
            candidates = self.index.get(prefix, ())
            if candidates:
                return next(iter(candidates)) if len(candidates) == 1 else None
        return None

    def compatible(self, name: Name, rid: int):
        key = lineage_key(name.written)
        return any(_has(key, k) or _has(k, key) for k in self.names.get(rid, ()))


def alignment(route, actual, ids, complete, wanted=None):
    wanted = [ids.lookup(name) for name in route] if wanted is None else wanted
    if len(wanted) == len(actual) and None not in wanted and Counter(wanted) == Counter(actual) and wanted != list(actual):
        return [(i, actual.index(rid), "order_differs") for i, rid in enumerate(wanted)]
    # Prefer known identities and compatible names to substitutions and gaps.
    a, b = len(route), len(actual)
    matrix = [[0] * (b + 1) for _ in range(a + 1)]
    previous = {}
    for i in range(a + 1):
        matrix[i][0] = -2 * i
    for j in range(b + 1):
        matrix[0][j] = -2 * j
    for i, name in enumerate(route, 1):
        for j, actual_id in enumerate(actual, 1):
            if wanted[i - 1] == actual_id:
                score, label = 5, "same_person"
            elif wanted[i - 1] is None or actual_id in ids.placeholders:
                score, label = (2 if ids.compatible(name, actual_id) else 0), "compatible_unconfirmed"
            else:
                score, label = -2, "different_person"
            choices = (matrix[i - 1][j - 1] + score, matrix[i - 1][j] - 2, matrix[i][j - 1] - 2)
            move = max(range(3), key=choices.__getitem__)
            matrix[i][j] = choices[move]
            previous[i, j] = (move, label)
    out = []
    i, j = a, b
    while i or j:
        move, label = previous.get((i, j), (1 if i else 2, ""))
        if move == 0:
            i, j = i - 1, j - 1
            out.append((i, j, label))
        elif move == 1:
            i -= 1
            out.append((i, None, "missing_in_corpus" if complete else "compatible_unconfirmed"))
        else:
            j -= 1
            out.append((None, j, "extra_in_corpus" if complete else "compatible_unconfirmed"))
    return list(reversed(out))


def _dump(path: Path, rows):
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    temp.replace(path)


def source_route_offset(rawis, bid, books):
    """Strip collection header IDs only when those rows are present."""
    offset = int(bool(rawis and rawis[0] == books.transmitter_rawi.get(bid)))
    if offset < len(rawis) and rawis[offset] == books.compiler_rawi.get(bid):
        offset += 1
    return offset


def chain_comparisons(con, match_rows, ids, candidate_field="source", classical=None):
    store = defaultdict(list)
    books = load.books(con)
    if candidate_field == "source":
        chains = con.sql("""
           SELECT h.id, h.book_id, s.id, list(sr.rawi_id ORDER BY sr.pos)
           FROM hadiths h JOIN sanads s ON s.hadith_id=h.id JOIN sanad_rawis sr ON sr.sanad_id=s.id
           WHERE h.book_id BETWEEN 1 AND 6 GROUP BY h.id, h.book_id, s.id ORDER BY h.id, s.id
        """).fetchall()
        for hid, bid, sid, rawis in chains:
            offset = source_route_offset(rawis, bid, books)
            store[hid].append((sid, tuple(rawis[offset:]), offset))
    else:
        suffix = "_strict" if classical else ""
        for row in pq.read_table(paths.OUT_DIR / f"chains_extra_holdout{suffix}.parquet",
                                 columns=["hadith_id", "sanad_id", "rawis"]).to_pylist():
            store[row["hadith_id"]].append((row["sanad_id"], tuple(row["rawis"][1:]), 1))
    comparisons = []
    for e, ix, occ, matched in match_rows:
        rec = matched.record
        actual = store[rec.hid]
        encoded = {rid for _, chain, _ in actual for rid in chain}
        prefix = name_key(rec.prefix)
        for route_ix, route in enumerate(occ.routes):
            complete = occ.complete or bool(e.heading and route and route[-1].expanded == e.heading[0])
            if candidate_field != "source" and not actual:
                continue
            resolved = classical.resolve(route) if classical else None
            wanted = [link.get("rawi_id") for link in resolved] if resolved is not None else None
            options = [(alignment(route, a, ids, complete, wanted), sid, a, offset)
                       for sid, a, offset in actual]
            if not options:
                options = [(alignment(route, (), ids, complete, wanted), None, (), 0)]
            # Route pairing only after text-to-record matching. Leave indistinguishable
            # variants visible instead of pretending the closest source route is unique.
            def score(option):
                counts = Counter(k for _, _, k in option[0])
                return counts["same_person"] * 5 + counts["compatible_unconfirmed"] - 2 * (
                    len(option[0]) - counts["same_person"] - counts["compatible_unconfirmed"])
            options.sort(key=lambda c: (-score(c), c[1] or 0))
            pairs, sid, a, offset = options[0]
            tied = len(options) > 1 and score(options[0]) == score(options[1])
            links = []
            for i, j, category in pairs:
                n = route[i] if i is not None else None
                rid = a[j] if j is not None else None
                confirmed_id = (wanted[i] if wanted is not None else ids.lookup(n)) if n else None
                if (not complete or tied) and category != "same_person":
                    category = "compatible_unconfirmed"
                facts = ids.metadata.get(confirmed_id or rid, ("", 0, 0))
                links.append({
                    "mizzi_pos": i, "corpus_pos": j + offset if j is not None else None,
                    "mizzi_name": asdict(n) if n else None, "mizzi_id": confirmed_id,
                    "corpus_id": rid, "corpus_name": ids.metadata.get(rid, ("",))[0],
                    "category": category, "generation": facts[1], "occurrences": facts[2],
                    "role": position(i, len(route)),
                    "classical": resolved[i] if n and resolved is not None else {},
                    "confirmed_absence": bool(candidate_field == "source" and category == "missing_in_corpus"
                                              and confirmed_id and confirmed_id not in encoded and sid
                                              and any(_has(key, prefix) for key in ids.names[confirmed_id]
                                                      if len(key) >= 3)),
                })
            comparisons.append({
                "entry": e.number, "page": e.page, "citation": e.citation, "occurrence": ix,
                "route": route_ix, "book_id": rec.book, "hadith_id": rec.hid, "group_id": rec.group,
                "sanad_id": sid, "complete": complete, "route_tie": tied, "chapter": occ.chapter,
                "exact": bool(complete and links and all(l["category"] == "same_person" for l in links)),
                "link_rows": links, "wording": " ".join(matched.matched_words), "raw_occurrence": occ.raw,
                "heading_pages": e.heading_pages,
            })
    return comparisons


def metrics(comparisons, cfg):
    strata = defaultdict(list)
    categories = Counter()
    for route in comparisons:
        cluster = ("g", route["group_id"]) if route["group_id"] is not None else ("h", route["hadith_id"])
        subsets = defaultdict(list)
        for l in route["link_rows"]:
            k = l["occurrences"]
            frequency = "frequent" if k >= cfg["frequent_narrator_min"] else (
                "uncommon" if k <= cfg["uncommon_narrator_max"] else "intermediate")
            for key in ("all", f"book:{route['book_id']}", f"generation:{l['generation']}", f"frequency:{frequency}"):
                subsets[key].append(l["category"])
            categories[l["category"]] += 1
        for key, labels in subsets.items():
            counts = Counter(labels)
            strata[key].append((cluster, counts["same_person"], len(labels),
                                len(labels) - counts["compatible_unconfirmed"], int(route["exact"])))
    table = {}
    for k, rows in sorted(strata.items()):
        grouped = defaultdict(lambda: [0, 0, 0, 0, 0])
        for cluster, s, t, adjud, x in rows:
            g = grouped[cluster]
            for i, n in enumerate((s, t, adjud, x, 1)):
                g[i] += n
        g = [grouped[c] for c in sorted(grouped)]
        table[k] = {"link_strict": interval(g, lambda row: row[0], lambda row: row[1]),
                    "link_adjudicable": interval(g, lambda row: row[0], lambda row: row[2]),
                    "exact": interval(g, lambda row: row[3], lambda row: row[4])}
    return {"strata": table, "categories": dict(categories)}


def impact(con, comparisons, path=paths.ROOT / "audit" / "mizzi_confirmed.jsonl", source=SOURCE):
    receipts = []
    if path.exists():
        receipts = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    confirmed = defaultdict(dict)
    receipt_pages = {r["page"] for r in receipts}
    page_text = {}
    if receipt_pages:
        with source.open(encoding="utf-8") as file:
            for line in file:
                page = json.loads(line)
                if page["page_id"] in receipt_pages:
                    page_text[page["page_id"]] = page["text"]
    witnesses = {(c["page"], c["occurrence"], c["route"], c["sanad_id"]): c for c in comparisons}
    for row in receipts:
        sid = row["sanad_id"]
        if not row["quote"] or row["quote"] not in page_text[row["page"]]:
            raise ValueError(f"Correction has no exact source quote for sanad {sid}")
        if row.get("scope") == "corroborated_outside_six":
            key = con.sql("""
                SELECT h.group_id FROM sanads s JOIN hadiths h ON h.id=s.hadith_id
                WHERE s.id=? AND h.id=? AND h.book_id NOT BETWEEN 1 AND 6
            """, params=[sid, row["hadith_id"]]).fetchall()
            gid = key[0][0] if key else None
        else:
            fingerprint = (row["page"], row["occurrence"], row["route"], sid)
            gid = witnesses.get(fingerprint, {}).get("group_id")
            if gid is None:
                found = con.execute("""
                    SELECT h.group_id FROM sanads s JOIN hadiths h ON h.id=s.hadith_id
                    WHERE s.id=? AND h.id=?
                """, [sid, row["hadith_id"]]).fetchone()
                gid = found[0] if found else None
        if not row["evidence"].strip() or gid is None:
            raise ValueError(f"Correction requires a quoted source and a report bundle: {sid}")
        current = confirmed[gid]
        if row["sanad_id"] in current and current[row["sanad_id"]]["rawis"] != row["rawis"]:
            raise ValueError(f"Conflicting corrections for sanad {row['sanad_id']}")
        current[row["sanad_id"]] = row

    corpus = load.corpus(con)
    grouped = load.chains_by_group(con, sorted(confirmed)) if confirmed else {}
    changes = []
    for gid, corrections in sorted(confirmed.items()):
        original = grouped[gid]
        revision = []
        for chain in original:
            if chain.sanad_id not in corrections:
                revision.append(chain)
                continue
            receipt = corrections[chain.sanad_id]
            if tuple(receipt["old_rawis"]) != chain.rawis:
                raise ValueError(f"Correction does not match the pinned source sanad {chain.sanad_id}")
            rawis = tuple(receipt["rawis"])
            revised_words = {p: value for p, value in chain.words.items()
                             if p < len(rawis) and rawis[max(0, p - 1):p + 1] == chain.rawis[max(0, p - 1):p + 1]}
            revision.append(replace(chain, rawis=rawis, words=revised_words,
                                    top_unnamed=chain.top_unnamed if rawis[-1] == chain.rawis[-1] else None))
        row = {"group_id": gid, "corrected_sanads": sorted(corrections)}
        for label, chains in [("before", original), ("after", revision)]:
            b = bundle.build(gid, chains, corpus)
            s = structure.analyse(b, corpus)
            row[label] = {"edges": sorted([list(edge) for edge in b.edges]), "kappa": s.kappa,
                          "cut_vertices": s.cut_vertices, "common_links": s.common_links}
        changes.append(row)
    return changes, receipts


def run(source=SOURCE, out=OUT, identity_dir=None, previous=None):
    out.mkdir(parents=True, exist_ok=True)
    cfg = config.load("audit_external")["external"]
    # The audit is of the source, and its receipts quote the source's chains, so D269's corrections stay off.
    con = data.views(correct=False)
    reader = Reader(con)
    entry_rows, matched, map_rows = [], [], []
    coverage = defaultdict(Counter)
    matched_ids = set()
    entry_ids = set()
    mapped_entries = set()
    all_entries = list(entries(source))
    classical = MizziEvidence(identity_dir) if identity_dir else None
    if classical:
        for entry in all_entries:
            entry.occurrences = [classical.close(occ, entry.heading) for occ in entry.occurrences]
        anchors = defaultdict(set)
        for entry in all_entries:
            for occ in entry.occurrences:
                bid = BOOK_IDS.get(occ.code)
                chapter = name_key(occ.chapter)
                if bid and chapter and occ.scope.startswith("six"):
                    match, _ = reader.match(bid, entry.opening, occ.chapter, occ.routes)
                    if match and match.wording >= 12 and match.names >= 2 and match.margin >= 12:
                        anchors[bid, chapter].add(match.record.no)
        for key, nums in anchors.items():
            if len(nums) >= 5:
                ordered = sorted(nums)
                reader.chapter_ranges[key] = (ordered[len(nums) // 10], ordered[-1 - len(nums) // 10])
    for e in all_entries:
        entry_rows.append(asdict(e))
        if any(occ.scope.startswith("six") for occ in e.occurrences):
            entry_ids.add((e.number, e.page))
        for ix, occ in enumerate(e.occurrences, 1):
            bid = BOOK_IDS.get(occ.code)
            row = {"entry": e.number, "page": e.page, "citation": e.citation, "occurrence": ix,
                   "book_id": bid, "scope": occ.scope, "opening": e.opening, "chapter": occ.chapter,
                   "location": occ.location, "route_complete": occ.complete}
            if bid and occ.scope.startswith("six"):
                coverage[bid]["index_occurrences"] += 1
                match, status = reader.match(bid, e.opening, occ.chapter, occ.routes)
                row["status"] = status
                if match is not None:
                    rec = match.record
                    coverage[bid]["mapped_occurrences"] += 1
                    mapped_entries.add((e.number, e.page))
                    matched_ids.add(rec.hid)
                    matched.append((e, ix, occ, match))
                    row.update(hadith_id=rec.hid, no_inbook=rec.no, group_id=rec.group,
                               wording_words=match.wording, raw_chain_name_hits=match.names,
                               corpus_topic_support=match.chapter, score_margin=match.margin,
                               wording_quote=" ".join(match.matched_words))
            else:
                row["status"] = "out_of_scope"
            map_rows.append(row)
    for rec in reader.records.values():
        coverage[rec.book]["corpus_records"] += 1
        coverage[rec.book]["mapped_records"] += int(rec.hid in matched_ids)
    reader.rank.cache_clear()
    ids = Identities(con)
    comparisons = chain_comparisons(con, matched, ids, classical=classical)
    parser_cmp = []
    validation_suffix = "_strict" if classical else ""
    if (paths.OUT_DIR / f"chains_extra_holdout{validation_suffix}.parquet").is_file():
        parser_cmp = chain_comparisons(con, matched, ids, candidate_field="parser", classical=classical)
    transitions, missing = [], []
    without_identity = None
    if classical:
        without_identity = metrics(chain_comparisons(con, matched, ids), cfg)
        changes = list(scratch_impact(con, comparisons))
        receipts = [link for route in comparisons for link in route["link_rows"] if link["category"] == "different_person"]
        missing = [{"entry": route["entry"], "citation": route["citation"], "hadith_id": route["hadith_id"],
                    "raw_occurrence": route["raw_occurrence"], **link, "outcome": missing_classification(route, link)}
                   for route in comparisons for link in route["link_rows"] if link["category"] == "missing_in_corpus"]
        if previous:
            open_previous = gzip.open if previous.suffix == ".gz" else open
            with open_previous(previous, "rt", encoding="utf-8") as stream:
                transitions = list(classify_previous(map(json.loads, stream), comparisons))
        _dump(out / "missing_classification.jsonl", missing)
        _dump(out / "pr19_position_outcomes.jsonl", transitions)
        _dump(out / "classical_differences.jsonl", (
            {"entry": route["entry"], "citation": route["citation"], "hadith_id": route["hadith_id"],
             "sanad_id": route["sanad_id"], "group_id": route["group_id"], "raw_occurrence": route["raw_occurrence"],
             **link}
            for route in comparisons for link in route["link_rows"] if link["category"] == "different_person"
        ))
    else:
        changes, receipts = impact(con, comparisons, source=source)
    audit_sample = []
    entries_by_key = {(e.page, e.number): e for e, _, _, _ in matched}
    for bid in sorted(BOOKS):
        rows = sorted((row for row in map_rows if row.get("hadith_id") and row["book_id"] == bid),
                      key=lambda r: sha256(f"{cfg['mapping_review_salt']}:{r['page']}:{r['occurrence']}".encode()).digest())
        for row in rows[:cfg["mapping_review_per_book"]]:
            rec = reader.records[row["hadith_id"]]
            audit_sample.append({**row, "raw_record": rec.nass,
                                 "raw_index": entries_by_key[row["page"], row["entry"]].raw})
    _dump(out / "entries.jsonl", entry_rows)
    _dump(out / "map.jsonl", map_rows)
    _dump(out / "unmapped_records.jsonl", (asdict(rec) for rec in reader.records.values() if rec.hid not in matched_ids))
    _dump(out / "link_comparisons.jsonl", comparisons)
    _dump(out / "mapping_review.jsonl", audit_sample)
    _dump(out / "parser_comparisons.jsonl", parser_cmp)
    _dump(out / "impact.jsonl", changes)
    summary = {
        "entries": len(entry_rows), "six_book_entries": len(entry_ids), "mapped_entries": len(mapped_entries),
        "coverage": {bid: dict(counts) for bid, counts in sorted(coverage.items())},
        "matches_without_parsed_routes": sum(not occ.routes for _, _, occ, _ in matched),
        "incomplete_routes": sum(not c["complete"] for c in comparisons), "compared_routes": len(comparisons),
        "agreement": metrics(comparisons, cfg), "holdout_mizzi": metrics(parser_cmp, cfg),
        "agreement_without_identity": without_identity,
        "confirmed_corrections": len(receipts), "reports_recomputed": len(changes),
        "name_agreement": agreement(comparisons),
        "chapter_ranges": len(reader.chapter_ranges),
        "missing_classifications": dict(Counter(row["outcome"] for row in missing)),
        "pr19_position_outcomes": {kind: dict(Counter(r["outcome"] for r in transitions if r["previous"] == kind))
                                 for kind in ("missing_in_corpus", "compatible_unconfirmed")},
        "corroborated_outside_six": sum(r.get("scope") == "corroborated_outside_six" for r in receipts),
        "impact": {field: sum(r["before"][field] != r["after"][field] for r in changes)
                   for field in ("edges", "kappa", "cut_vertices", "common_links")},
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    print(f"{len(entry_rows):,} entries, {len(matched):,} matched occurrences, {len(comparisons):,} compared routes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--identity", type=Path)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    run(out=args.output, identity_dir=args.identity, previous=args.previous)
