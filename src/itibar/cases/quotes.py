"""Quotations from the committed sources (DECISIONS D219).

A case never types an Arabic passage. Its encoding names a source, a page and two phrases, `from` and `to`, written
without vowels; the passage is the source page's own text from the first word of `from` to the last word of `to`,
matched word by word on the normalized text (`itibar.lists.normalize`), so a quote cannot drift from its source and
the order of shadda and vowel never matters. A quote that cannot be found is an error, and the tests check every
quote in every encoding.

Sources, each a committed JSON Lines file of Shamela pages:

- `fath_1673`: Ibn Ḥajar, *Fatḥ al-Bārī* (Dār al-Maʿrifa), the pages a case quotes (labels/ilal/replication/source/)
- `salah_22870`: Ibn al-Ṣalāḥ, *Muqaddima*, ed. ʿItr (labels/ilal/replication/source/)
- `kattani_7016`: al-Kattānī, *Naẓm al-mutanāthir* (lists/source/, PR 5)
- `tahdhib_3722`, `jarh_2170`: al-Mizzī, *Tahdhīb al-kamāl*; Ibn Abī Ḥātim, *al-Jarḥ wa-l-taʿdīl* (identity/source/)
"""
from __future__ import annotations

import gzip
import json
import re
from functools import lru_cache

from itibar import paths
from itibar.lists import normalize

SOURCES = {
    "fath_1673": paths.ROOT / "labels" / "ilal" / "replication" / "source" / "fath_1673.jsonl",
    "salah_22870": paths.ROOT / "labels" / "ilal" / "replication" / "source" / "salah_22870.jsonl",
    "kattani_7016": paths.ROOT / "lists" / "source" / "kattani_7016.jsonl",
    "tahdhib_3722": paths.ROOT / "identity" / "source" / "tahdhib_3722.jsonl.gz",
    "jarh_2170": paths.ROOT / "identity" / "source" / "jarh_2170.jsonl.gz",
}
TITLES = {
    "fath_1673": "Ibn Ḥajar, Fatḥ al-Bārī",
    "salah_22870": "Ibn al-Ṣalāḥ, Muqaddima",
    "kattani_7016": "al-Kattānī, Naẓm al-mutanāthir",
    "tahdhib_3722": "al-Mizzī, Tahdhīb al-kamāl",
    "jarh_2170": "Ibn Abī Ḥātim, al-Jarḥ wa-l-taʿdīl",
}


@lru_cache(maxsize=None)
def pages(source: str) -> dict[int, dict]:
    p = SOURCES[source]
    op = gzip.open if p.suffix == ".gz" else open
    out = {}
    with op(p, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            out[int(r["page_id"])] = r
    return out


def _words(text: str) -> list[tuple[int, int, str]]:
    """(start, end, normalized word) for every word of the raw text that normalizes to something."""
    out = []
    for m in re.finditer(r"\S+", text):
        for w in normalize(m.group()).split():
            out.append((m.start(), m.end(), w))
    return out


def _find(words: list[str], seq: list[str], start: int = 0) -> int:
    n = len(seq)
    for i in range(start, len(words) - n + 1):
        if words[i:i + n] == seq:
            return i
    return -1


def span(text: str, a: str, b: str | None = None) -> str | None:
    """The raw text from the first word of phrase `a` to the last word of phrase `b` (or of `a`)."""
    ws = _words(text)
    nw = [w for _, _, w in ws]
    A = normalize(a).split()
    i = _find(nw, A)
    if i < 0:
        return None
    B = normalize(b).split() if b else A
    j = _find(nw, B, i) if b else i
    if j < 0:
        return None
    return text[ws[i][0]:ws[j + len(B) - 1][1]]


def quote(q: dict) -> dict:
    """{source, page_id, from, to} -> the passage, its printed citation and its link; raises if not found."""
    src, pid = q["source"], int(q["page_id"])
    pg = pages(src).get(pid)
    if pg is None:
        raise KeyError(f"{src} has no page {pid}")
    text = pg.get("text") or ""
    s = span(text, q["from"], q.get("to"))
    if s is None and q.get("footnotes"):
        s = span(pg.get("footnotes") or "", q["from"], q.get("to"))
    if s is None:
        raise ValueError(f"quote not found on {src} page {pid}: {q['from']!r} .. {q.get('to')!r}")
    cit = pg.get("citation") or ""
    m = re.match(r"\[(.*)\]\((.*)\)", cit)
    return {"text": s, "citation": m.group(1) if m else cit, "url": m.group(2) if m else None,
            "source": src, "title": TITLES.get(src, src), "page_id": pid}
