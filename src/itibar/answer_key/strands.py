"""Question 7: are lone strands a sign of invention? Take the lines that run from an early author down to a later book. In
a lone strand every man between them has a single student for that saying, in the books that are counted. The early
book tells us which of these lines carry something the author really had."""

from __future__ import annotations

from collections import defaultdict
from functools import partial

import pandas as pd

from itibar.answer_key import dating, stats as T
from itibar.answer_key.base import NOBODY, World, authors

BOOKS = ("juynboll_sources", "all")
rate = partial(T.rate, edge=True)


def line(w: World, s: int, author: int) -> tuple[int, ...]:
    """From the later book's compiler up to the man below the author. A compiler the chain does not name is put first,
    or the book itself where nobody is known to have compiled it."""
    v, b = w.rawis[s], w.book[s]
    below, c = v[:v.index(author)], w.compiler.get(b, -b)
    return below if below and below[0] == c else (c, *below)


def students(w: World, saying: str, books) -> dict[int, set[int]]:
    """Every man in this saying's chains, in these books -> the men who tell it from him."""
    out = defaultdict(set)
    for s in w.by_saying[saying]:
        if w.book[s] in books:
            v, c = w.rawis[s], w.compiler.get(w.book[s], -w.book[s])
            for a, b in zip(v if v[0] == c else (c, *v), v[1:] if v[0] == c else v):
                out[b].add(a)
    return out


def table(w: World, cited: pd.DataFrame, his: frozenset[int]) -> pd.DataFrame:
    """One row per line from an author to a later book, for each set of books: is it a lone strand there?"""
    rows = []
    x = cited[cited["direct"] & cited["author"].isin(authors("whole"))]
    ids = authors("whole")
    for (name, q), g in x.groupby(["author", "saying"]):
        rid = ids[name]
        ix = w.author_index(rid)
        later = frozenset(b for b, y in w.year.items() if y > ix.year) - ix.books
        counted = {k: students(w, q, later & his if k == "juynboll_sources" else later) for k in BOOKS}
        seen = {}
        for r in g.itertuples(index=False):
            p = line(w, r.sanad_id, rid)
            if len(p) < 2 or any(m in NOBODY for m in p):
                continue
            k = seen.setdefault((p, r.teacher), [bool(r.checks), False])
            k[1] = k[1] or r.book_id in his
        for (p, t), (checks, in_his) in sorted(seen.items()):
            rows.append((name, q, t, checks, len(p) - 1, in_his,
                         in_his and all(len(counted["juynboll_sources"][m]) == 1 for m in p[1:]),
                         all(len(counted["all"][m]) == 1 for m in p[1:])))
    return pd.DataFrame(rows, columns=["author", "saying", "teacher", "checks", "between", "in_his_books", "lone_in_his",
                                       "lone_in_all"])


def run(w: World, cited: pd.DataFrame) -> pd.DataFrame:
    return table(w, cited, dating.his_books())


def results(d: pd.DataFrame) -> dict:
    j = d[d["in_his_books"]]
    out = {}
    for k, x, col in (("juynboll_sources", j, "lone_in_his"), ("all", d, "lone_in_all")):
        ok, bad = x[x["checks"]], x[~x["checks"]]
        every = ok.groupby(["author", "saying"])[col].min().reset_index()
        out[k] = {"in_the_book": rate(ok, col), "not_in_the_book": rate(bad, col),
                  "ratio": T.difference(bad, ok, col, ratio=True), "checks_if_lone": rate(x[x[col]]),
                  "checks_if_not": rate(x[~x[col]]), "nothing_but_lone": rate(every, col),
                  "authors": {a: rate(y, col) for a, y in ok.groupby("author", sort=False)},
                  "by_men_between": {n: rate(ok[ok["between"].between(lo, hi)], col)
                                     for n, lo, hi in (("1", 1, 1), ("2", 2, 2), ("3+", 3, 99))}}
    lone = j[j["checks"] & j["lone_in_his"]]
    out["crossed_when_every_book_is_opened"] = rate(lone.assign(crossed=~lone["lone_in_all"]), "crossed")
    return out
