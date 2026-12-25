"""Common links of a report with some books hidden, under each rule scholars date by."""

from __future__ import annotations

from collections import defaultdict

import pandas as pd

from itibar import load, network as N
from itibar.answer_key.base import World
from itibar.structure import NARRATOR_KINDS, branching, condensation_order, students, uppermost

RULES = ("juynboll", "juynboll_strict", "itibar", "strands")
# The books Juynboll worked from (config/common_link.yaml); `all`: every book left after the hiding.
BOOKS = ("juynboll_sources", "all")


def chains_of(w: World) -> dict[int, load.Chain]:
    return {c.sanad_id: c for cs in load.chains_by_group(w.con).values() for c in cs}


def strands(g: N.Graph) -> list[str]:
    """The earlier link reached by letting single strands count, as Motzki does: the uppermost narrator with two
    students, whether or not anything branches below them."""
    narr = {v for v in g.on if g.B.kind.get(v) in NARRATOR_KINDS}
    st = {v: ws for v, ws in students(g.B, g.on, g.sub).items() if v in narr}
    P = {v for v, ws in st.items() if len(ws) >= 2}
    _, C, order, member = condensation_order(g.sub, narr)
    return sorted(uppermost(P, C, order, member)[0])


def links(w: World, gid: int, chains: list[load.Chain], rules=RULES) -> dict[str, list[int]]:
    """Rule -> the narrators it names on the uncut graph of these chains. Unnamed men are left out."""
    if not chains:
        return {r: [] for r in rules}
    g = N.graph(gid, chains, w.corpus)
    out = {}
    for r in rules:
        got = strands(g) if r == "strands" else branching(g.B, g.on, g.sub, rule=r).common_links
        out[r] = sorted(int(v[1:]) for v in got if v.startswith("r"))
    return out


def reports(w: World) -> dict[tuple[str, int], list[int]]:
    """(saying, companion) -> its chains, for the sayings of this half. Only chains that end at a companion."""
    out = defaultdict(list)
    for s in sorted(w.rawis):
        if w.inside(w.saying[s]) and w.ends_companion(s):
            out[(w.saying[s], w.rawis[s][-1])].append(s)
    return dict(out)


def hidden_links(w: World, chains: dict[int, load.Chain], wanted: pd.DataFrame, his: frozenset[int]) -> pd.DataFrame:
    """For each author and each report he is cited in, the common links a scholar would name without the author's
    books: under Juynboll's rule and ours, from all other books and from Juynboll's."""
    by = reports(w)
    keys = wanted.dropna(subset=["companion"])[["author", "rawi", "saying", "companion"]].drop_duplicates()
    rows = []
    for a, rid, q, comp in keys.itertuples(index=False):
        hide = w.author_index(int(rid)).books
        ss = [s for s in by.get((q, int(comp)), ()) if w.book[s] not in hide and s in chains]
        for books in BOOKS:
            use = [chains[s] for s in ss if books == "all" or w.book[s] in his]
            got = links(w, w.group[ss[0]] if ss else 0, use, ("juynboll", "itibar"))
            for r, L in got.items():
                rows.append((a, q, int(comp), books, r, len(use), L))
    return pd.DataFrame(rows, columns=["author", "saying", "companion", "books", "rule", "chains", "links"])


def place(rawis: tuple[int, ...], L: list[int]) -> str:
    """Does this chain go through the common link or around it? `none` where the rule names nobody."""
    if not L:
        return "none"
    return "through" if any(x in rawis for x in L) else "around"
