"""What would full marks be? An author's own books and editions do not fully agree. So hide one of them, look for its
sayings in the rest, and see what a perfect record would score."""

from __future__ import annotations

from functools import partial

import pandas as pd

from itibar.answer_key import stats as T
from itibar.answer_key.base import World, authors

rate = partial(T.rate, edge=True)


def table(w: World) -> pd.DataFrame:
    """One row per author, hidden book, saying and teacher: do his other books have the saying from that teacher?"""
    rows = []
    for group in ("whole", "partial"):
        for name, rid in authors(group).items():
            ix = w.author_index(rid)
            if len(ix.books) < 2:
                continue
            for q, teachers in sorted(ix.teachers.items()):
                if w.inside(q):
                    rows += [(name, b, q, t, len(books) > 1) for t, books in sorted(teachers.items()) for b in sorted(books)]
    return pd.DataFrame(rows, columns=["author", "book_id", "saying", "teacher", "found"])


def results(w: World, d: pd.DataFrame, cited: pd.DataFrame) -> dict:
    """`cited`: the citations of question 1. `score_by_saying`: the author's score with each saying counted once, which is
    how full marks are counted. `as_cited`: full marks with each saying weighed by how often later books cite it."""
    out = {}
    cited = cited[cited["direct"]]
    n = cited[cited["checks"]].groupby(["author", "saying", "teacher"]).size().rename("times").reset_index()
    for group in ("whole", "partial"):
        for name, rid in authors(group).items():
            books = sorted(w.author_index(rid).books)
            x, c = d[d["author"].eq(name)], cited[cited["author"].eq(name)]
            one = c.groupby(["saying", "teacher"])["checks"].max().reset_index()
            out[name] = {"books": len(books), "score": rate(c), "score_by_saying": rate(one),
                         "full": rate(x, "found") if len(books) > 1 else None,
                         "by_book": {str(b): rate(x[x["book_id"].eq(b)], "found") for b in books} if len(books) > 1 else {}}
            if len(books) > 1:
                y = x.merge(n[n["author"].eq(name)], on=["author", "saying", "teacher"])
                y = y.loc[y.index.repeat(y["times"])]
                out[name]["as_cited"] = rate(y, "found")
    return out
