"""Fetch the two narrator dictionaries through Shamela's public MCP."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import gzip
from itertools import islice
import json
from pathlib import Path
from threading import Lock
import time

from itibar import lists, paths
from itibar.mizzi_fetch import encode, request


@dataclass(frozen=True)
class Edition:
    key: str
    book_id: int
    last_page: int
    publication: str

    def filename(self) -> str:
        return f"{self.key}_{self.book_id}.jsonl.gz"


EDITIONS = (
    Edition("tahdhib", 3722, 19002, "Bashshār ʿAwwād Maʿrūf, Muʾassasat al-Risāla, Beirut, first edition, 1400/1980"),
    Edition("jarh", 2170, 4229, "Dāʾirat al-Maʿārif al-ʿUthmāniyya, Hyderabad, first edition, 1371/1952; Dār Iḥyāʾ al-Turāth al-ʿArabī, Beirut"),
)
SOURCE = paths.ROOT / "identity" / "source"
FIELDS = ("body", "footnotes")
_REQUEST_LOCK = Lock()
_last_request = 0.0


def call(tool: str, arguments: dict) -> dict:
    global _last_request
    with _REQUEST_LOCK:
        time.sleep(max(0, _last_request + 0.42 - time.monotonic()))
        _last_request = time.monotonic()
    return request(tool, arguments)


def arguments(edition: Edition, page: int, field: str) -> dict:
    return {"book_id": edition.book_id, "page_id": page, "field": field, "max_chars": 16000}


def complete(edition: Edition, field: str, row: dict) -> str:
    text = row["text"]
    page = row["page_id"]
    args = arguments(edition, page, field)
    seen = set()
    while cursor := row.get("next_cursor"):
        if cursor in seen:
            raise ValueError(f"Shamela cursor repeated for {edition.key} page {page} ({field})")
        seen.add(cursor)
        row = call("shamela_open", {**args, "cursor": cursor})
        if row["page_id"] != page or row["book_id"] != edition.book_id:
            raise ValueError(f"Shamela returned the wrong page for {args}")
        text += row["text"]
    return text


def fetch_field(edition: Edition, field: str, pages: range) -> dict:
    selected = pages[3::7] if len(pages) == 14 else ()
    by_page = {}
    if selected:
        batch = call("shamela_open_many", {
            "pages": [arguments(edition, page, field) for page in selected],
            "context": 3, "max_total_chars": 64000,
        })
        by_page.update((row["page_id"], row) for row in batch["sources"])
    missing = [page for page in pages if page not in by_page]
    for start in range(0, len(missing), 8):
        batch = call("shamela_open_many", {
            "pages": [arguments(edition, page, field) for page in missing[start:start + 8]],
            "max_total_chars": 64000,
        })
        by_page.update((row["page_id"], row) for row in batch["sources"])
    for page in pages:
        if page not in by_page:
            by_page[page] = call("shamela_open", arguments(edition, page, field))
        row = by_page[page]
        if row["book_id"] != edition.book_id or (row.get("field") or "body") != field:
            raise ValueError(f"Wrong witness for {edition.key} page {page} ({field}): {row['citation']}")
        row["text"] = complete(edition, field, row)
    return by_page


def fetch_block(edition: Edition, pages: range) -> list[dict]:
    body, footnotes = (fetch_field(edition, field, pages) for field in FIELDS)
    rows = []
    for page in pages:
        row = body[page]
        if row["navigation"] != {
            "previous_page_id": page - 1 if page > 1 else None,
            "next_page_id": page + 1 if page < edition.last_page else None,
        }:
            raise ValueError(f"Edition navigation differs at {row['citation']}")
        rows.append({
            "book_id": edition.book_id, "page_id": page, "citation": row["citation"]["markdown"],
            "text": row["text"], "footnotes": footnotes[page]["text"],
        })
    return rows


def validate_rows(source, edition: Edition) -> int:
    count = 0
    for count, line in enumerate(source, 1):
        row = json.loads(line)
        if (row["book_id"], row["page_id"]) != (edition.book_id, count):
            raise ValueError(f"Unexpected page in {edition.key} at line {count}")
    return count


def fetch(edition: Edition, destination: Path, workers: int = 4) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    final = destination / edition.filename()
    if final.exists():
        with gzip.open(final, "rt", encoding="utf-8") as source:
            if validate_rows(source, edition) != edition.last_page:
                raise ValueError(f"Incomplete edition: {final}")
        print(f"{edition.key}: verified {edition.last_page} pages", flush=True)
        return
    partial = final.with_suffix(".partial")
    count = 0
    if partial.exists():
        with partial.open("rb+") as source:
            def complete_lines():
                while line := source.readline():
                    if not line.endswith(b"\n"):
                        source.truncate(source.tell() - len(line))
                        return
                    yield line
            count = validate_rows(complete_lines(), edition)

    lists._rpc("initialize", {
        "protocolVersion": "2025-03-26", "capabilities": {},
        "clientInfo": {"name": "itibar", "version": "0.2"},
    })
    blocks = iter(range(count + 1, edition.last_page + 1, 14))
    with partial.open("a", encoding="utf-8") as output, ThreadPoolExecutor(workers) as pool:
        def submit(start: int):
            return pool.submit(fetch_block, edition, range(start, min(edition.last_page + 1, start + 14)))

        pending = [submit(start) for start in islice(blocks, workers)]
        while pending:
            rows = pending.pop(0).result()
            output.writelines(map(encode, rows))
            output.flush()
            end = rows[-1]["page_id"]
            if (end - 1) // 700 != (end - 15) // 700 or end == edition.last_page:
                print(f"{edition.key}: {end}/{edition.last_page} pages", flush=True)
            for start in islice(blocks, 1):
                pending.append(submit(start))

    temporary = final.with_suffix(".tmp")
    with partial.open("rb") as source, temporary.open("wb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", mtime=0) as compressed:
            for block in iter(lambda: source.read(1 << 20), b""):
                compressed.write(block)
    temporary.replace(final)
    partial.unlink()
    print(f"{edition.key}: {final}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SOURCE)
    args = parser.parse_args()
    for edition in EDITIONS:
        fetch(edition, args.output)


if __name__ == "__main__":
    main()
