"""Arabic text helpers for the ʿilal cases: a skeleton with an offset map, and quote snapping (the skeleton: DECISIONS D186; quotes: D188).

A case's text is its pages' text in Unicode NFC. Every span a label quotes must be an exact substring of that text.
Models copy Arabic imperfectly at the level of marks: they drop or reorder vowels, put a plain alef for a hamza
seat, leave out a comma. `snap` therefore looks a quote up first as an exact substring and, failing that, on the
*skeleton* of both strings, and returns the case's own slice. The skeleton removes only what cannot change which
words are meant:

- vowel marks, shadda, sukun, Quranic small marks and tatweel;
- punctuation, the edition's inline page markers «⦗٢٣⦘» and its footnote numbers «(٥)»;
- runs of whitespace (one space);
- letter variants unified as in the text layer (D124): أ إ آ ٱ -> ا, ى -> ي, ة -> ه, ؤ ئ -> ء, ک -> ك, ی -> ي.

Letters are never changed otherwise, so a quote that names a different man or a different word does not match.
What is stored is always the case's slice, never the model's spelling.
"""

from __future__ import annotations

import re
import unicodedata

# vowels, shadda, sukun, superscript alef, Quranic small marks, extended-A marks, tatweel (as text.normalize)
_MARK = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u08d3-\u08ff\u0640]")
_UNIFY = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "ء", "ئ": "ء", "ک": "ك", "ی": "ي"}
_PUNCT = set("،,؛;:.؟?!\"“”‘’'(){}[]«»/\\-–—_*…<>|~")
PAGE_MARK = re.compile(r"⦗[^⦘]{0,12}⦘")
NOTE_MARK = re.compile(r"\(\s*[٠-٩0-9]{1,3}\s*\)")   # the editors' footnote numbers «(٥)» in the body


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def skeleton(s: str) -> tuple[str, list[int]]:
    """The skeleton of `s` and, for each skeleton character, the index in `s` it came from."""
    out: list[str] = []
    idx: list[int] = []
    i, n = 0, len(s)
    while i < n:
        if s[i] in "⦗(":
            m = (PAGE_MARK if s[i] == "⦗" else NOTE_MARK).match(s, i)
            if m:
                i = m.end()
                if out and out[-1] != " ":
                    out.append(" ")
                    idx.append(m.start())
                continue
        c = s[i]
        if _MARK.match(c):
            i += 1
            continue
        if c.isspace() or c in _PUNCT:
            if out and out[-1] != " ":
                out.append(" ")
                idx.append(i)
            i += 1
            continue
        out.append(_UNIFY.get(c, c))
        idx.append(i)
        i += 1
    # trim a trailing space
    while out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def skel(s: str) -> str:
    return skeleton(nfc(s))[0].strip()


def _extend_marks(s: str, end: int) -> int:
    while end < len(s) and _MARK.match(s[end]):
        end += 1
    return end


def _find_word(hay: str, needle: str) -> int:
    """First occurrence of `needle` in `hay` at word boundaries, else first occurrence anywhere, else -1."""
    for m in re.finditer(re.escape(needle), hay):
        a, b = m.start(), m.end()
        if (a == 0 or hay[a - 1] == " ") and (b == len(hay) or hay[b] == " "):
            return a
    return hay.find(needle)


class Snapper:
    """Snap quotes onto one case's text. Builds the case skeleton once."""

    def __init__(self, text: str):
        self.text = text
        self.sk, self.idx = skeleton(text)

    def snap(self, quote: str | None) -> tuple[str, int, str] | None:
        """(the case's slice, its start offset, how: 'exact' | 'skeleton'), or None when the quote is not there."""
        if quote is None:
            return None
        q = nfc(quote).strip()
        if not q:
            return None
        at = self.text.find(q)
        if at >= 0:
            return q, at, "exact"
        qs = skeleton(q)[0].strip()
        if not qs:
            return None
        a = _find_word(self.sk, qs)
        if a < 0:
            return None
        b = a + len(qs) - 1
        start, end = self.idx[a], _extend_marks(self.text, self.idx[b] + 1)
        return self.text[start:end], start, "skeleton"


def snap(text: str, quote: str) -> tuple[str, int, str] | None:
    return Snapper(text).snap(quote)


AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def ar_int(s: str) -> int:
    return int(s.translate(AR_DIGITS))
