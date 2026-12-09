"""The four ʿilal works and their fetcher.

None of the four is among the corpus's 27 hadith-science books (tasnif 8; the corpus holds the chains and texts
of hadith collections, not the critics' answers), so each is fetched from Shamela's public read-only MCP server,
page by page, body and footnotes, and committed under ilal/source/<work>.jsonl (one JSON line per page). The
page record keeps Shamela's page id and its citation (volume/page of the printed edition). `make ilal-fetch`
re-downloads them; everything downstream reads only the committed files.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

from itibar import paths

SHAMELA_MCP = "https://mcp.shamela.ws"
SOURCE_DIR = paths.ROOT / "ilal" / "source"
# A generic client name: the request carries nothing about the project or its owner.
USER_AGENT = "research-client/0.1"
BATCH = 8          # shamela_open_many takes up to eight pages a call
PAUSE = 1.0        # seconds between calls (about one request a second)

# Each work: its Shamela book id, the edition Shamela's text reproduces, and who answers in it.
WORKS: dict[str, dict] = {
    "ibn_abi_hatim": {
        "book_id": 1350,
        "title": "علل الحديث",
        "shamela_title": "العلل لابن أبي حاتم ت الحميد",
        "author": "ابن أبي حاتم الرازي (ت ٣٢٧)",
        "edition": "ed. Saʿd b. ʿAbd Allāh al-Ḥumayyid and Khālid b. ʿAbd al-Raḥmān al-Juraysī et al., "
                   "Riyadh: Maṭābiʿ al-Ḥumayḍī, 1427/2006, 7 vols",
        "answerers": ["أبو حاتم الرازي (ت ٢٧٧)", "أبو زرعة الرازي (ت ٢٦٤)"],
    },
    "tirmidhi_kabir": {
        "book_id": 13131,
        "title": "العلل الكبير",
        "shamela_title": "العلل الكبير للترمذي = ترتيب علل الترمذي الكبير",
        "author": "الترمذي (ت ٢٧٩)، ترتيب أبي طالب القاضي",
        "edition": "ed. Ṣubḥī al-Sāmarrāʾī, Abū l-Maʿāṭī al-Nūrī and Maḥmūd Khalīl al-Ṣaʿīdī, Beirut: ʿĀlam "
                   "al-Kutub / Maktabat al-Nahḍa al-ʿArabiyya, 1409/1989",
        "answerers": ["البخاري (ت ٢٥٦)", "الترمذي (ت ٢٧٩)", "الدارمي (ت ٢٥٥)", "أبو زرعة الرازي (ت ٢٦٤)"],
    },
    "daraqutni_ilal": {
        "book_id": 9082,
        "title": "العلل الواردة في الأحاديث النبوية",
        "shamela_title": "علل الدارقطني = العلل الواردة في الأحاديث النبوية",
        "author": "الدارقطني (ت ٣٨٥)",
        "edition": "vols 1-11 ed. Maḥfūẓ al-Raḥmān Zayn Allāh al-Salafī, Riyadh: Dār Ṭayba, 1405/1985-; "
                   "vols 12-15 ed. Muḥammad b. Ṣāliḥ al-Dabbāsī, Dammam: Dār Ibn al-Jawzī, 1427",
        "answerers": ["الدارقطني (ت ٣٨٥)"],
    },
    "daraqutni_tatabbu": {
        "book_id": 21474,
        "title": "الإلزامات والتتبع",
        "shamela_title": "الإلزامات والتتبع للدارقطني",
        "author": "الدارقطني (ت ٣٨٥)",
        "edition": "ed. Muqbil b. Hādī al-Wādiʿī, Beirut: Dār al-Kutub al-ʿIlmiyya, 2nd ed. 1405/1985",
        "answerers": ["الدارقطني (ت ٣٨٥)"],
    },
}


def source_path(work: str) -> Path:
    return SOURCE_DIR / f"{work}.jsonl"


def read_pages(work: str) -> list[dict]:
    with open(source_path(work), encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def _rpc(method: str, params: dict) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for attempt in range(8):
        try:
            req = urllib.request.Request(SHAMELA_MCP, data=body, headers={
                "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                "User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read().decode("utf-8")
            if raw.startswith(("event:", "data:")):
                raw = "\n".join(line[5:] for line in raw.splitlines() if line.startswith("data:"))
            return json.loads(raw)
        except Exception as e:  # network retries, with a long backoff on 429
            if attempt == 7:
                raise
            time.sleep(min(180, 5 * 2 ** attempt if "429" in str(e) else 2 + 3 * attempt))
    raise RuntimeError("unreachable")


def _call(name: str, args: dict) -> dict:
    res = _rpc("tools/call", {"name": name, "arguments": args})["result"]
    if res.get("structuredContent"):
        return res["structuredContent"]
    return json.loads("".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"))


def _full_page(book: int, page: int, field: str, first: dict) -> str:
    """A page whose text exceeds one call's budget comes with a cursor: follow it to the end."""
    text, cur = first.get("text", ""), first.get("next_cursor")
    while cur:
        r = _call("shamela_open", {"book_id": book, "page_id": page, "field": field, "max_chars": 16000,
                                   "cursor": cur})
        text += r.get("text", "")
        cur = r.get("next_cursor")
        time.sleep(PAUSE)
    return text


def _batch(book: int, pages: list[int], field: str) -> dict[int, dict]:
    r = _call("shamela_open_many", {"pages": [{"book_id": book, "page_id": p, "field": field, "max_chars": 16000}
                                              for p in pages], "max_total_chars": 64000})
    got = {s["page_id"]: s for s in r.get("sources", []) if s.get("book_id") == book}
    for p in pages:  # a page the shared budget cut short, or left out, is reopened alone
        s = got.get(p)
        if s is None or s.get("next_cursor") or s.get("truncated"):
            one = _call("shamela_open", {"book_id": book, "page_id": p, "field": field, "max_chars": 16000})
            time.sleep(PAUSE)
            one["text"] = _full_page(book, p, field, one)
            got[p] = one
    return got


def fetch(work: str, out: Path | None = None) -> int:
    """Walk the work from page 1 to the last page, BATCH pages a call, body then footnotes."""
    book = WORKS[work]["book_id"]
    out = out or source_path(work)
    out.parent.mkdir(parents=True, exist_ok=True)
    _rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                        "clientInfo": {"name": "research-client", "version": "0.1"}})
    tmp = out.with_suffix(".jsonl.tmp")
    n, page, done = 0, 1, False
    with open(tmp, "w", encoding="utf-8") as f:
        while not done:
            want = list(range(page, page + BATCH))
            body = _batch(book, want, "body")
            time.sleep(PAUSE)
            notes = _batch(book, want, "footnotes")
            time.sleep(PAUSE)
            for p in want:
                b = body.get(p)
                if b is None or (not b.get("text") and not b.get("citation")):
                    done = True
                    break
                nav = b.get("navigation") or {}
                f.write(json.dumps({
                    "page_id": p,
                    "citation": (b.get("citation") or {}).get("markdown"),
                    "text": b.get("text", ""),
                    "footnotes": (notes.get(p) or {}).get("text", ""),
                    "next_page_id": nav.get("next_page_id"),
                }, ensure_ascii=False) + "\n")
                n += 1
                nxt = nav.get("next_page_id")
                if nxt is None:
                    done = True
                    break
                if nxt != p + 1:
                    raise RuntimeError(f"{work}: page {p} is followed by {nxt}, not {p + 1}")
            page += BATCH
            if n and n % 400 < BATCH:
                print(f"{work}: {n} pages", file=sys.stderr, flush=True)
    tmp.replace(out)
    return n


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    works = argv or list(WORKS)
    for w in works:
        n = fetch(w)
        print(f"{w}: {n} pages -> {source_path(w).relative_to(paths.ROOT)}")


if __name__ == "__main__":
    main()
