"""Audit the crosswalk without reproducing any edition text."""
import json
import re
from collections import Counter, defaultdict

import numpy as np
import pyarrow.parquet as pq

from itibar import paths
from itibar.numbering import BOOKS, CHECKS, PIN, SYSTEMS, cite


def independent(db):
    root = paths.ROOT / "translations"
    source = root / "source" / "hadeethenc_en.jsonl"
    items = [json.loads(line) for line in source.read_text().splitlines() if line]
    for item in items:
        if re.search(r"\d", item["attribution"]) or any(
            re.search("takhr|reference|source", key, re.I) for key in item
        ):
            raise ValueError("HadeethEnc references changed. Recheck numbered citations.")
    links = pq.read_table(root / "hadeethenc.parquet").to_pylist()
    ids = {row["group_id"]: row["hadeethenc_id"] for row in links}
    linked = defaultdict(set)
    for book, group in db.execute("SELECT DISTINCT book_id, group_id FROM hadiths WHERE book_id <= 6"):
        if group in ids:
            linked[book].add(ids[group])
    return len(items), linked


def report(db, results):
    count, linked = independent(db)
    lines = [
        "# Standard hadith numbers", "",
        f"Arabic files from [hadith-api at {PIN}](https://github.com/fawazahmed0/hadith-api/tree/{PIN}/editions) "
        "(Unlicense). Rebuild with `uv run python -m itibar.numbering` from the full hadith-kg database. "
        "The command writes `out/standard_numbers.parquet` and this report. "
        "The checked-in copy under `numbering/` keeps lookup available after `make clean`.", "",
        "## Coverage", "",
        "| Book | Records | Matched | Unmatched | Anchors | Aligned | Many to one | One to many | Edition gaps |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    details = []
    for book, (rows, gaps) in results.items():
        _, name, last = BOOKS[book]
        records = defaultdict(list)
        for row in rows:
            records[row["no_inbook"]].append(row)
        first = [group[0] for group in records.values()]
        shapes = Counter(r["how"] for r in first)
        matched = [r for r in first if r["number"]]
        sizes = Counter(cite(r) for r in rows if r["number"])
        shared = sum(n > 1 for n in sizes.values())
        lines.append(f"| {name} | {len(first):,} | {len(matched):,} | {shapes['unmatched']} | "
                     f"{shapes['anchor']:,} | {shapes['aligned']:,} | {shapes['many-to-one']} | "
                     f"{shapes['one-to-many']:,} | {gaps} |")

        def describe(no):
            return f"{no} → " + ", ".join(map(cite, records[no])) + f" ({records[no][0]['score']:.4f})"

        controls = " · ".join(describe(no) for no in CHECKS[book])
        low = " · ".join(describe(r["no_inbook"]) for r in sorted(matched, key=lambda r: r["score"])[:5])
        quantiles = np.quantile([r["score"] for r in matched], [0, .05, .25, .5, .75, .95, 1])
        dist = " / ".join(f"{q:.4f}" for q in quantiles)
        reasons = Counter(r["reason"] for r in first if r["reason"])
        why = ", ".join(f"{k} ({v})" for k, v in sorted(reasons.items()))
        system = (f"{SYSTEMS[book]}, final base number {last:,}" if book != 8
                  else "Sunnah.com book/hadith, opening prayer times and closing names of the Prophet")
        check = (f"{len(linked[book])} linked items, zero numbered comparisons, agreement unavailable"
                 if book != 8 else "outside the Six Books check")
        details.extend([f"## {name}", "", f"{system}. {shared} citations cover multiple records.", "",
                        f"Controls passed (source → citation, score) — {controls}.", "",
                        f"Scores (min / p5 / p25 / median / p75 / p95 / max) — {dist}.", "",
                        f"Five lowest accepted — {low}.", "", f"Unmatched — {why}.", "",
                        f"HadeethEnc — {check}.", ""])
    lines.extend(["",
        "Shape columns count source records once. Edition gaps count unused file entries, including blanks, "
        "after excluding Mālik’s book-zero separators. An unmatched record lacks a defensible citation in "
        "sequence. It may be a heading, commentary, a merged passage, or an omission in the Arabic file. "
        "The reason records the failed check, without inferring a genre.", "",
        "## Reading the numbers", "",
        "D249 fixes the thresholds. Unique full-record matches seed the alignment. Adjacent crossing seeds "
        "return to the interval optimizer. It scores the ordered overlap of normalized chain and text together "
        "using twice the longest common subsequence length divided by combined token count. "
        "Scores measure similarity, not probability. Controls are checked after alignment. "
        "Every accepted citation is nondecreasing within its book.", "",
        "The Six Books agree with the requested endpoints and controls. These checks cannot establish the "
        "editor of the underlying transcription. Extra decimal fragments outside Muslim share the parent "
        "number. Muslim uses arabicnumber (4927–4928 give 1907a–b). Missing and backward numbers are "
        "withheld. A split source record has one row per citation. Lookup returns its first link.", "",
        "Yaḥyā’s final entry is 1858 in this file but [1861 in the Arabic reference](https://sunnah.com/malik/61/1). "
        "Use Sunnah.com book/hadith throughout. Count within books across file resets "
        "([3/22](https://sunnah.com/malik/3/22)). Treat internal empty placeholders as two local positions "
        "([15/3](https://sunnah.com/malik/15/3), [15/19](https://sunnah.com/malik/15/19)). "
        "These reconstructed offsets are an inference. Individual links have not all been verified.", "",
        f"All {count:,} HadeethEnc source items lack a takhrīj field and none of the attributions contains "
        "a number. Linked counts below are distinct items joined through the committed meaning-group links. "
        "There is no independent numbered agreement rate.", "",
        "Musnad Aḥmad and al-Dārimī are waiting for a source.", ""])
    return "\n".join(lines + details)
