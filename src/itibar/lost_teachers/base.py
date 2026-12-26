"""Who is on the list, and which versions of each saying every student of his has."""

from __future__ import annotations

import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from itibar import config, paths
from itibar.answer_key import base as key
from itibar.answer_key.base import NOBODY, World
from itibar.answer_key.words import Version


def cfg() -> dict:
    return config.load("lost_teachers")


def out_dir() -> Path:
    env = os.environ.get("ITIBAR_LOST_TEACHERS_DIR")
    return Path(env).resolve() if env else paths.OUT_DIR / "lost_teachers"


def people(w: World) -> pd.DataFrame:
    return w.con.execute("SELECT * FROM rawis").df().set_index("id")


def roster(w: World) -> list[int]:
    """Everyone the rule admits: rated well, died in the period, and no book of his own in our data."""
    r, s = people(w), cfg()["rule"]
    own = set(pd.read_parquet(paths.OUT_DIR / "books.parquet", columns=["compiler_rawi"])["compiler_rawi"].dropna().astype(int))
    ok = r["rank_no"].between(1, int(s["worst_level"])) & r["death_year"].between(*s["died"]) & r["tabaka"].between(*s["generations"])
    return sorted(int(x) for x in r.index[ok] if x not in own and x not in NOBODY)


@dataclass
class Told:
    """What one man's students have from him: saying -> student -> versions, and the men named behind him."""
    man: int
    by: dict[str, dict[int, list[int]]] = field(default_factory=dict)
    shared: dict[int, frozenset[int]] = field(default_factory=dict)      # version -> every student it stands for
    names: dict[int, frozenset[int]] = field(default_factory=dict)       # version -> the men he names there

    def without(self, q: str, hidden) -> dict[int, list[int]]:
        """The saying's versions with these students gone, and every version that also stands for one of them."""
        out = {}
        for p, vs in self.by[q].items():
            if p not in hidden:
                vs = [v for v in vs if not self.shared[v] & hidden]
                if vs:
                    out[p] = vs
        return out


class Lines:
    """Reads chains from the point of view of one man. A student who is unnamed, a gap, or who by his dates cannot have met
    the teacher is nobody's student. Where the chain starts at the teacher, the book itself is the student (a negative number)."""

    def __init__(self, w: World, V: dict[int, Version]):
        self.w, self.V, self._met = w, V, {}

    def met(self, teacher: int, student: int) -> bool:
        k = (teacher, student)
        if k not in self._met:
            self._met[k] = student < 0 or student not in NOBODY and not self.w.impossible(teacher, student)
        return self._met[k]

    def told(self, men) -> dict[int, Told]:
        """A version counts for a man when every chain it is evidence for passes through him, for one saying."""
        w, men = self.w, set(men)
        out = {m: Told(m, defaultdict(lambda: defaultdict(list))) for m in men}
        for v in self.V.values():
            rows = [(w.saying[s], w.rawis[s], w.book[s]) for s in v.chains]
            if len({q for q, _, _ in rows}) != 1:
                continue
            for m in set(rows[0][1]) & men:
                if not all(m in r for _, r, _ in rows):
                    continue
                at = [r.index(m) for _, r, _ in rows]
                ps = [r[i - 1] if i else -b for i, (_, r, b) in zip(at, rows)]
                if not all(self.met(m, p) for p in ps):
                    continue
                t = out[m]
                t.by[rows[0][0]][ps[0]].append(v.vid)
                t.shared[v.vid] = frozenset(ps)
                t.names[v.vid] = frozenset(r[i + 1] if i + 1 < len(r) else 0 for i, (_, r, _) in zip(at, rows))
        for t in out.values():
            t.by = {q: {p: sorted(vs) for p, vs in sorted(x.items())} for q, x in sorted(t.by.items())}
        return out

    def below(self, man: int, vid: int) -> tuple[int, ...]:
        """The men between this one and the book, nearest him first (the first chain of the version)."""
        r = self.w.rawis[self.V[vid].chains[0]]
        return tuple(reversed(r[:r.index(man)]))


def world(half: str | None = None) -> World:
    return key.world(half)


def period(year: int) -> str:
    for name, (a, b) in cfg()["expect"]["periods"].items():
        if a <= year <= b:
            return name
    raise ValueError(year)


def swaps() -> dict[str, frozenset[str]]:
    """Single words that the versions of many themes swap for one another (`out/wording2/lexicon.parquet`)."""
    d = pd.read_parquet(paths.OUT_DIR / "wording2" / "lexicon.parquet", columns=["pair", "stock", "groups"])
    d = d[d["stock"] & d["groups"].ge(int(cfg()["rebuild"]["swap_themes"])) & d["pair"].str.match(r"^[^ |]+\|[^ |]+$")]
    out = defaultdict(set)
    for p in d["pair"]:
        a, b = p.split("|")
        out[a].add(b)
        out[b].add(a)
    return {k: frozenset(v) for k, v in out.items()}
