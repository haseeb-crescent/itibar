"""Rebuild with python -m itibar.numbering. Only the crosswalk is distributed."""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from functools import lru_cache
from urllib.request import urlopen

import pyarrow.parquet as pq

from itibar import paths
from itibar.text.normalize import cmp_tokens, tokens

PIN = "df57907be35291c91ad6a6691180e22ca9920784"
BOOKS = {
    1: ("bukhari", "al-Bukhārī", 7563),
    2: ("muslim", "Muslim", 3033),
    3: ("tirmidhi", "al-Tirmidhī", 3956),
    4: ("abudawud", "Abū Dāwūd", 5274),
    5: ("nasai", "al-Nasāʾī", 5758),
    6: ("ibnmajah", "Ibn Mājah", 4341),
    8: ("malik", "al-Muwaṭṭaʾ", 1858),
}
# Independent full-record checks keyed by source no_inbook.
CHECKS = {1: {1: "1", 2921: "3138"}, 2: {3537: "1907a"}, 3: {1569: "1647"},
          4: {1885: "2201"}, 5: {74: "75"}, 6: {4225: "4227"}, 8: {1: "1/1", 1823: "61/1"}}


def edition(book):
    slug, _, last = BOOKS[book]
    name = f"ara-{slug}.json"
    file = paths.DATA_DIR / "external" / "hadith-api" / PIN / name
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(f"https://raw.githubusercontent.com/fawazahmed0/hadith-api/{PIN}/editions/{name}",
                     timeout=90) as response:
            raw = response.read()
        json.loads(raw)
        file.write_bytes(raw)
    rows = json.loads(file.read_bytes())["hadiths"]
    if int(float(rows[-1]["arabicnumber"])) != last:
        raise ValueError(f"Unexpected final number in {name}")
    counts = Counter()
    for pos, row in enumerate(rows):
        value = str(row.get("arabicnumber", ""))
        base, _, sub = value.partition(".")
        if book == 8:
            chapter = row["reference"]["book"]
            if not chapter:
                if row["text"]:
                    raise ValueError("Unexpected nonempty Mālik separator")
                continue
            # Empty placeholders in this file collapse two local entries
            # (e.g. 15/1–2). At a chapter boundary each chapter keeps one.
            internal = pos + 1 < len(rows) and rows[pos+1]["reference"]["book"] == chapter
            counts[chapter] += 2 if not row["text"] and internal else 1
            base = f"{chapter}/{counts[chapter]}"
        elif book == 2 and sub:
            base += chr(96 + int(sub))
        yield base, row["text"]


def words(text):
    return tuple(cmp_tokens(tokens(text.replace("\u200f", "").replace("\u200e", ""))))


def score(a, b):
    """Bit-parallel longest common subsequence, with one bit per token in b."""
    masks = {}
    for i, word in enumerate(b):
        masks[word] = masks.get(word, 0) | (1 << i)
    state = 0
    for word in a:
        x = state | masks.get(word, 0)
        state = x & ~(x - ((state << 1) | 1))
    return 2 * state.bit_count() / max(1, len(a) + len(b))


def increasing(pairs):
    """Longest strictly increasing subsequence of second coordinates."""
    from bisect import bisect_left

    tails, ends, previous = [], [], {}
    for i, j in pairs:
        k = bisect_left(tails, j)
        previous[i] = ends[k-1] if k else None
        tails[k:k+1] = [j]
        ends[k:k+1] = [i]
    result = set()
    i = ends[-1] if ends else None
    while i is not None:
        result.add(i)
        i = previous[i]
    return result


def candidate(parts, whole):
    if not whole or not all(parts):
        return 0
    length = sum(map(len, parts))
    minimum = .72 if len(parts) == 1 else .82
    if 2 * min(length, len(whole)) < minimum * (length + len(whole)):
        return 0
    joined = sum(parts, ())
    s = score(joined, whole)
    if s < minimum:
        return 0
    if len(parts) > 1:
        for part in parts:
            overlap = score(part, whole) * (len(part) + len(whole)) / 2
            if overlap + 1e-9 < .60 * len(part):
                return 0
        if s - max(score(joined[len(parts[0]):], whole),
                   score(joined[:-len(parts[-1])], whole)) < .025:
            return 0
    return s


def interval(a, b, start, end):
    """DP over prefixes. Free skips, or consume a run on one side and one on the other."""
    x, y = start
    best = defaultdict(float)
    back = {}
    for i in range(x+1, end[0]+1):
        for j in range(y+1, end[1]+1):
            prev = max(((i-1, j), (i, j-1)), key=best.__getitem__)
            best[i, j] = best[prev]
            back[i, j] = prev, 0
            for m, n in RUNS:
                if i-m < x or j-n < y:
                    continue
                s = candidate(a[i-m:i], b[j-1]) if n == 1 else candidate(b[j-n:j], a[i-1])
                value = best[i-m, j-n] + s - .60
                if s and value > best[i, j]:
                    best[i, j] = value
                    back[i, j] = (i-m, j-n), s
    i, j = end
    edges = []
    while (i, j) in back:
        (p, q), s = back[i, j]
        if s:
            edges.append((range(p, i), range(q, j), s, "aligned"))
        i, j = p, q
    yield from reversed(edges)


RUNS = [(1, 1)] + [(k, 1) for k in range(2, 7)] + [(1, k) for k in range(2, 7)]


def align(a, b):
    ca, cb = Counter(a), Counter(b)
    positions = {t: j for j, t in enumerate(b) if len(t) >= 12 and ca[t] == cb[t] == 1}
    seeds = [(i, positions[t]) for i, t in enumerate(a) if t in positions]
    # A crossing exact match can be a repeated passage split differently.
    # Leave both competing placements for the interval optimizer.
    conflicts = set()
    for (i, j), (p, q) in zip(seeds, seeds[1:]):
        if j > q:
            conflicts.update((i, p))
    keep = increasing((i, j) for i, j in seeds if i not in conflicts)
    start = (0, 0)
    for i, j in seeds:
        if i in keep:
            yield from interval(a, b, start, (i, j))
            yield range(i, i+1), range(j, j+1), 1., "anchor"
            start = i+1, j+1
    yield from interval(a, b, start, (len(a), len(b)))


def split_ref(ref):
    return (ref[:-1], ref[-1]) if ref and ref[-1].isalpha() else (ref, None)


def build_book(db, book):
    source = db.execute("SELECT id, no_inbook, nass FROM hadiths WHERE book_id=? ORDER BY no_inbook, id",
                        (book,)).fetchall()
    refs, texts = zip(*edition(book))
    a = [words(t) for _, _, t in source]
    b = [words(t) for t in texts]
    edges = list(align(a, b))
    valid = set(range(len(b)))
    if book == 2:
        valid = increasing((j, (int(split_ref(r)[0]), split_ref(r)[1] or ""))
                           for j, r in enumerate(refs) if r)
    hits, reasons = defaultdict(list), {}
    used = set()
    for indices, targets, s, how in edges:
        if not valid.issuperset(targets):
            reason = "missing edition number" if any(not refs[j] for j in targets) else "number out of order"
            reasons.update(dict.fromkeys(indices, reason))
            continue
        used.update(targets)
        for i in indices:
            for r in dict.fromkeys(refs[j] for j in targets):
                hits[i].append((r, s, how))
    multiplicity = Counter(r for rows in hits.values() for r, _, _ in rows)
    rows = []
    for i, (hid, no, _) in enumerate(source):
        base = dict(hadith_id=hid, book_id=book, system="Sunnah.com book/hadith" if book == 8
                    else SYSTEMS[book], source_commit=PIN, no_inbook=no)
        if not hits[i]:
            rows.append(dict(base, number=None, suffix=None, score=None, how="unmatched",
                             reason=reasons.get(i, "no qualifying match in order")))
        for r, s, how in hits[i]:
            if len(hits[i]) > 1:
                how = "one-to-many"
            elif multiplicity[r] > 1:
                how = "many-to-one"
            elif no in CHECKS[book]:
                how = "anchor"
            number, suffix = split_ref(r)
            rows.append(dict(base, number=number, suffix=suffix, score=s, how=how, reason=None))
    validate(book, rows)
    return rows, len(b)-len(used)


SYSTEMS = {1: "Fatḥ al-Bārī / ʿAbd al-Bāqī", 2: "ʿAbd al-Bāqī", 3: "Aḥmad Shākir",
           4: "Muḥyī al-Dīn ʿAbd al-Ḥamīd", 5: "Abū Ghudda", 6: "ʿAbd al-Bāqī"}


def cite(row):
    return (row["number"] or "") + (row["suffix"] or "")


def validate(book, rows):
    last = ()
    found = defaultdict(list)
    for row in rows:
        if row["number"]:
            key = (*map(int, row["number"].split("/")), row["suffix"] or "")
            if key < last:
                raise ValueError(f"Backwards at {book} {row['no_inbook']}")
            last = key
            found[row["no_inbook"]].append(cite(row))
    for no, expected in CHECKS[book].items():
        want = [expected, "1907b"] if book == 2 else [expected]
        if found[no] != want:
            raise ValueError(f"{book} no_inbook={no}: expected {want}, got {found[no]}")


SNAPSHOT = paths.ROOT / "numbering" / "standard_numbers.parquet"


@lru_cache(maxsize=1)
def _index(file, modified):
    index = {}
    for row in pq.read_table(file, columns=["hadith_id", "book_id", "number", "suffix"]).to_pylist():
        if row["number"]:
            index.setdefault(row["hadith_id"], (row["book_id"], cite(row)))
    return index


def standard_ref(hadith_id: int) -> tuple[str, str] | None:
    """Display and link the first citation. The crosswalk preserves every part."""
    file = paths.OUT_DIR / SNAPSHOT.name
    if not file.exists():
        file = SNAPSHOT
    hit = _index(file, file.stat().st_mtime_ns).get(hadith_id)
    if hit is None:
        return None
    book, ref = hit
    slug, label, _ = BOOKS[book]
    separator = "/" if book == 8 else ":"
    return f"{label} {ref}", f"https://sunnah.com/{slug}{separator}{ref}"


def main():
    import pyarrow as pa
    from itibar.numbering_report import report

    with sqlite3.connect(f"file:{paths.SOURCE_DB}?mode=ro", uri=True) as db:
        results = {book: build_book(db, book) for book in BOOKS}
        markdown = report(db, results)
    table = pa.Table.from_pylist([row for rows, _ in results.values() for row in rows])
    paths.OUT_DIR.mkdir(parents=True, exist_ok=True)
    paths.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, paths.OUT_DIR / SNAPSHOT.name, compression="zstd")
    (paths.REPORTS_DIR / "numbering.md").write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    main()
