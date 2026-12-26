"""One text from several, word by word.

The versions are laid side by side in columns, one word to a column (`lay_out`). Then each column is voted on (`decide`). A
column remembers which version has which word, so the result says who carries each word and what lost."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from itibar.answer_key.words import likeness

GAP = 0.45          # the cost of leaving a word without a partner
APART = -0.75       # two words with nothing in common share a column only where that is cheaper than two gaps
SWAP = 0.8          # a stock swap (قال for فقال) against 1 for the same word


@dataclass
class Column:
    words: dict[str, list[int]]          # word -> the versions that have it here


def _scores(cols: list[Column], weight: list[float], text: tuple[str, ...], swaps: dict[str, frozenset[str]]) -> np.ndarray:
    at = defaultdict(list)
    for j, x in enumerate(text):
        at[x].append(j)
    S = np.full((len(cols), len(text)), APART)
    for i, c in enumerate(cols):
        tot = sum(weight[k] for ks in c.words.values() for k in ks)
        got: dict[int, float] = {}
        for x, ks in c.words.items():
            share = sum(weight[k] for k in ks) / tot
            for j in at.get(x, ()):
                got[j] = got.get(j, 0.0) + share
            for y in swaps.get(x, ()):
                for j in at.get(y, ()):
                    got[j] = got.get(j, 0.0) + SWAP * share
        for j, v in got.items():
            S[i, j] = min(v, 1.0)
    return S


def _join(cols: list[Column], weight: list[float], text: tuple[str, ...], k: int, swaps) -> list[Column]:
    """The columns with one more version laid in (global alignment with a flat cost for every gap)."""
    n, m = len(cols), len(text)
    S = _scores(cols, weight, text, swaps)
    H = np.empty((n + 1, m + 1))
    step = GAP * np.arange(m + 1)
    H[0] = -step
    for i in range(1, n + 1):
        t = H[i - 1] - GAP
        t[1:] = np.maximum(t[1:], H[i - 1, :-1] + S[i - 1])
        H[i] = np.maximum.accumulate(t + step) - step
    out, i, j = [], n, m
    while i or j:
        if i and j and abs(H[i, j] - (H[i - 1, j - 1] + S[i - 1, j - 1])) < 1e-9:
            i, j = i - 1, j - 1
            cols[i].words.setdefault(text[j], []).append(k)
            out.append(cols[i])
        elif i and abs(H[i, j] - (H[i - 1, j] - GAP)) < 1e-9:
            i -= 1
            out.append(cols[i])
        else:
            j -= 1
            out.append(Column({text[j]: [k]}))
    return out[::-1]


def middle(texts: list[tuple[str, ...]], weight: list[float]) -> int:
    """The version most like all the others."""
    if len(texts) == 1:
        return 0
    bags = [Counter(t) for t in texts]
    near = [sum(weight[j] * 2 * sum((bags[i] & bags[j]).values()) / (len(texts[i]) + len(texts[j]))
                for j in range(len(texts)) if j != i) for i in range(len(texts))]
    return max(range(len(texts)), key=lambda i: (round(near[i], 9), len(texts[i]), texts[i]))


def lay_out(texts: list[tuple[str, ...]], weight: list[float], swaps=None) -> list[Column]:
    b = middle(texts, weight)
    cols = [Column({x: [b]}) for x in texts[b]]
    near = sorted((k for k in range(len(texts)) if k != b), key=lambda k: (-likeness(texts[b], texts[k]), texts[k], k))
    for k in near:
        cols = _join(cols, weight, texts[k], k, swaps or {})
    return cols


def decide(cols: list[Column], weight: list[float], keep: float = 0.5, swaps=None) -> list[tuple]:
    """(column, the word that won or None, its share of the vote). A word wins with at least `keep` of all the weight. A
    stock swap lends its votes to the commoner form."""
    total, out, swaps = sum(weight), [], swaps or {}
    for c in cols:
        own = {x: sum(weight[k] for k in ks) for x, ks in c.words.items()}
        lent = {x: v + sum(own[y] for y in swaps.get(x, ()) if y in own) for x, v in own.items()}
        x = max(own, key=lambda z: (round(lent[z], 9), round(own[z], 9), z))
        out.append((c, x if lent[x] >= keep * total - 1e-9 else None, lent[x] / total))
    return out


def best(cols: list[Column], weight: list[float], texts, grid) -> tuple[float, tuple[str, ...]]:
    """The threshold that brings the text nearest to the versions in hand, the higher one where two do equally well."""
    top = None
    for keep in grid:
        got = tuple(x for _, x, _ in decide(cols, weight, keep) if x is not None)
        at = (round(sum(z * likeness(got, t) for z, t in zip(weight, texts)), 9), keep)
        if top is None or at > top[0]:
            top = (at, got)
    return top[0][1], top[1]
