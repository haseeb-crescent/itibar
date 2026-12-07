"""The deterministic class of a difference between two readings of one site (D139). 3b's main tests use these
classes and their weights only; the meaning labels (labels.py) say how well each class predicts a change of sense.

Classes, tried in this order (the first that fits wins):

  same           equal comparison forms (vowel marks, letter variants, blessings and punctuation never count:
                 they are not in the comparison layer)
  spelling       equal spelling skeletons (normalize.skeleton: no alif, hamza or spaces) - «مائة/مئة», «يابن/يا ابن»
  order          the same words in another order
  addition       the reading has words where the reference reading has none
  omission       the reading has none where the reference reading has words
  prophet_title  «رسول الله» for «النبي» and the like, and nothing else
  function_word  equal once function words are dropped and proclitics (و ف ب ل ك ال) stripped - «فقال/قال», «إن/أن»
  segment        the words that differ are all a narrator's insertion or doubt marker in one version
  same_root      every differing word pairs with one of the same root (morph roots) - «تربتها/ترابها»
  substitution   anything else

`size` is the number of words that differ (the larger side); `weight` is the idf of the words in the symmetric
difference (rare words weigh more), so a one-word substitution of a rare word outweighs a function word."""

from __future__ import annotations

from collections import Counter

from itibar.text import normalize as N

CLASSES = ("same", "spelling", "order", "addition", "omission", "prophet_title", "function_word", "segment",
           "same_root", "substitution")
PROPHET_TITLES = {N.normalize_text(x) for x in ("رسول الله", "النبي", "نبي الله", "رسول الله صلى الله عليه وسلم",
                                                "نبيكم", "رسولكم", "رسول رب العالمين", "النبي الامي")}


def _content(words: list[str]) -> list[str]:
    out = []
    for w in words:
        if w in N.FUNCTION_WORDS:
            continue
        p, rest = N.stem(w)
        if rest in N.FUNCTION_WORDS:
            continue
        out.append(rest)
    return out


def classify(a: list[str], b: list[str], roots_a: list[frozenset] | None = None,
             roots_b: list[frozenset] | None = None, seg_a: list[str] | None = None,
             seg_b: list[str] | None = None, idf: dict[str, float] | None = None) -> tuple[str, int, float]:
    """(class, size, weight) of reading `a` against reference reading `b` (lists of comparison tokens)."""
    idf = idf or {}
    ca, cb = Counter(a), Counter(b)
    diff = (ca - cb) + (cb - ca)
    weight = round(sum(idf.get(w, 1.0) * k for w, k in diff.items()), 3)
    size = max(sum((ca - cb).values()), sum((cb - ca).values()))
    if a == b:
        return "same", 0, 0.0
    sa, sb = " ".join(a), " ".join(b)
    if N.skeleton(sa) == N.skeleton(sb):
        return "spelling", size, weight
    if ca == cb:
        return "order", len(a), weight
    if not b:
        return "addition", len(a), weight
    if not a:
        return "omission", len(b), weight
    if sa in PROPHET_TITLES and sb in PROPHET_TITLES:
        return "prophet_title", size, weight
    xa, xb = _content(a), _content(b)
    if xa == xb:
        return "function_word", size, weight
    if seg_a is not None and seg_b is not None:
        da = [w for w, s in zip(a, seg_a) if ca[w] > cb.get(w, 0) or s in ("insertion", "doubt")]
        db = [w for w, s in zip(b, seg_b) if cb[w] > ca.get(w, 0) or s in ("insertion", "doubt")]
        ins_a = [s for w, s in zip(a, seg_a) if (ca - cb).get(w)]
        ins_b = [s for w, s in zip(b, seg_b) if (cb - ca).get(w)]
        if (ins_a or ins_b) and all(s in ("insertion", "doubt") for s in ins_a + ins_b) and (da or db):
            return "segment", size, weight
    if roots_a is not None and roots_b is not None and len(xa) == len(xb) and xa:
        ra = [r for w, r in zip(a, roots_a) if w not in N.FUNCTION_WORDS]
        rb = [r for w, r in zip(b, roots_b) if w not in N.FUNCTION_WORDS]
        if len(ra) == len(rb) and all(x == y or (rx and ry and rx & ry)
                                      for x, y, rx, ry in zip(_content(a), _content(b), ra, rb)):
            return "same_root", size, weight
    return "substitution", size, weight
