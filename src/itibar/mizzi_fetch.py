"""Fetch the Shamela edition of Tuḥfat al-ashrāf without truncating pages."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

from itibar import lists, paths

BOOK = 11385
LAST_PAGE = 28767
SOURCE = paths.ROOT / "audit" / "source" / f"mizzi_{BOOK}.jsonl"
WORKERS = 3
REQUEST_INTERVAL = 0.45


def encode(row: dict) -> str:
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def request(name: str, arguments: dict) -> dict:
    for attempt in range(8):
        reply = lists._rpc("tools/call", {"name": name, "arguments": arguments})
        result = reply["result"]
        payload = result.get("structuredContent")
        if payload is None:
            payload = json.loads("".join(
                cell["text"] for cell in result["content"] if cell["type"] == "text"
            ))
        if not (result.get("isError") or payload.get("ok") is False):
            return payload
        if payload.get("error") not in {"busy", "rate_limited"} or attempt == 7:
            raise RuntimeError(f"Shamela rejected {name} {arguments}: {payload}")
        seconds = (payload.get("details") or {}).get("retry_after_seconds", 5)
        time.sleep(max(seconds, min(30, 2 ** attempt)))
    raise AssertionError("Shamela retry loop returned no payload")


def complete_page(row: dict) -> dict:
    page = row["page_id"]
    text = row["text"]
    cursor = row.get("next_cursor")
    while cursor:
        continuation = request("shamela_open", {
            "book_id": BOOK, "page_id": page, "max_chars": 16000, "cursor": cursor,
        })
        if continuation["page_id"] != page or cursor == continuation.get("next_cursor"):
            raise ValueError(f"Shamela pagination did not advance on page {page}")
        text += continuation["text"]
        cursor = continuation.get("next_cursor")
    return {
        "page_id": page, "citation": row["citation"]["markdown"],
        "next_page_id": row["navigation"]["next_page_id"],
        "previous_page_id": row["navigation"]["previous_page_id"], "text": text,
    }


def fetch_block(page_ids: range) -> list[dict]:
    if len(page_ids) == 14:
        centers, context = [page_ids[3], page_ids[10]], 3
    else:
        return [row for start in range(page_ids.start, page_ids.stop, 8)
                for row in fetch_pages(range(start, min(page_ids.stop, start + 8)))]
    result = request("shamela_open_many", {
        "pages": [{"book_id": BOOK, "page_id": page, "max_chars": 16000}
                  for page in centers],
        "context": context, "max_total_chars": 64000,
    })
    by_page = {row["page_id"]: row for row in result.get("sources", ())}
    # The server may omit a neighbor when that request hits its text budget.
    missing = [page for page in page_ids if page not in by_page]
    for start in range(0, len(missing), 8):
        for row in fetch_pages(missing[start:start + 8]):
            by_page[row["page_id"]] = row
    return [complete_page(by_page[page]) if "navigation" in by_page[page] else by_page[page]
            for page in page_ids]


def fetch_pages(page_ids) -> list[dict]:
    result = request("shamela_open_many", {
        "pages": [{"book_id": BOOK, "page_id": page, "max_chars": 16000}
                  for page in page_ids], "max_total_chars": 64000,
    })
    by_page = {row["page_id"]: row for row in result.get("sources", ())}
    rows = []
    for page in page_ids:
        row = by_page.get(page)
        if row is None:
            row = request("shamela_open", {"book_id": BOOK, "page_id": page, "max_chars": 16000})
        rows.append(complete_page(row))
    return rows


def validate_page(row: dict, page: int) -> None:
    if (row["page_id"], row["previous_page_id"], row["next_page_id"]) != (
        page, page - 1 if page > 1 else None, page + 1 if page < LAST_PAGE else None
    ):
        raise ValueError(f"Unexpected edition navigation on page {page}: {row['citation']}")


def fetch(destination: Path) -> None:
    """Write in page order, with a resumable temporary file and atomic publication."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        with destination.open(encoding="utf-8") as source:
            count = 0
            for count, line in enumerate(source, 1):
                validate_page(json.loads(line), count)
        if count != LAST_PAGE:
            raise ValueError(f"{destination} contains {count}/{LAST_PAGE} pages")
        print(f"{destination}: verified {count} existing pages")
        return
    temporary = destination.with_suffix(".partial")
    count = 0
    if temporary.exists():
        with temporary.open("rb+") as partial:
            while line := partial.readline():
                if not line.endswith(b"\n"):
                    partial.truncate(partial.tell() - len(line))
                    break
                count += 1
                validate_page(json.loads(line), count)

    lists._rpc("initialize", {
        "protocolVersion": "2025-03-26", "capabilities": {},
        "clientInfo": {"name": "itibar", "version": "0.2"},
    })
    starts = iter(range(count + 1, LAST_PAGE + 1, 14))
    with temporary.open("a", encoding="utf-8") as partial, ThreadPoolExecutor(WORKERS) as pool:
        pending = {}
        next_request = time.monotonic()

        def submit() -> None:
            nonlocal next_request
            start = next(starts, None)
            if start is not None:
                time.sleep(max(0, next_request - time.monotonic()))
                stop = min(LAST_PAGE + 1, start + 14)
                pending[start] = pool.submit(fetch_block, range(start, stop))
                next_request = time.monotonic() + REQUEST_INTERVAL

        for _ in range(WORKERS):
            submit()
        while pending:
            start = min(pending)
            for page, row in enumerate(pending.pop(start).result(), start):
                validate_page(row, page)
                partial.write(encode(row))
            partial.flush()
            if start % 700 == 1:
                print(f"{page}/{LAST_PAGE} pages", flush=True)
            submit()
    temporary.replace(destination)
    print(f"{destination}: {LAST_PAGE} pages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SOURCE)
    fetch(parser.parse_args().output)
