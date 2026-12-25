"""What every question reads: the split, the chains with their sayings, the authors and their surviving books, and one
row per later citation of an author, marked against his book."""

from __future__ import annotations

import hashlib
import os
from collections import defaultdict
from dataclasses import dataclass, field
from functools import cached_property, lru_cache
from pathlib import Path

import pandas as pd

from itibar import config, data, load, paths, structure
from itibar.timeline import Timeline

THREADS = 2
UNNAMED = 1131
BREAKS = frozenset({30000, 30001, 30002})
NOBODY = BREAKS | {UNNAMED}
BANDS = ("trusted", "saduq", "weak", "abandoned")


def cfg() -> dict:
    return config.load("answer_key")


def out_dir(half: str | None = None) -> Path:
    env = os.environ.get("ITIBAR_ANSWER_KEY_DIR")
    d = Path(env).resolve() if env else paths.OUT_DIR / "answer_key"
    return d / half if half else d


@lru_cache(maxsize=None)
def half_of(saying: str) -> str:
    """The half of one saying: the parity of the keyed hash of its id."""
    s = cfg()["split"]
    h = hashlib.blake2b((s["prefix"] + saying).encode(), key=str(int(s["seed"])).encode(), digest_size=8).digest()
    return "A" if int.from_bytes(h, "big") % 2 == 0 else "B"


@dataclass
class World:
    """The corpus as the key reads it. A chain's saying is its smallest cluster id, so a chain that sits in several
    sayings always falls in the same one."""
    con: object
    corpus: load.Corpus
    rawis: dict[int, tuple[int, ...]]                 # chain -> narrators, 0 nearest the book
    saying: dict[int, str]
    group: dict[int, int]
    book: dict[int, int]
    hadith: dict[int, int]
    year: dict[int, int]                              # dated books
    compiler: dict[int, int]                          # book -> its compiler among the narrators
    books_of: dict[int, frozenset[int]]               # compiler -> his dated books
    half: str | None = None
    held: dict = field(default_factory=dict)

    @cached_property
    def by_saying(self) -> dict[str, list[int]]:
        out = defaultdict(list)
        for s in sorted(self.saying):
            out[self.saying[s]].append(s)
        return out

    @cached_property
    def compilers(self) -> frozenset[int]:
        return frozenset(self.books_of)

    def inside(self, saying: str) -> bool:
        return self.half is None or half_of(saying) == self.half

    def ends_companion(self, sid: int) -> bool:
        return bool(self.corpus.narrators.is_companion[self.rawis[sid][-1]])

    def level(self, rid: int) -> float:
        """Ibn Ḥajar's level, 1 best to 12; an undescribed or unnamed man, or a break, counts as unknown (9)."""
        if rid in NOBODY:
            return 9
        r = int(self.corpus.narrators.rank_no[rid])
        return r if r > 0 else 9

    def band(self, men) -> str:
        """The weakest of these narrators: trusted (levels 1-3), ṣadūq (4), weak or unknown (5-9), abandoned or
        accused of lying (10-12); `none` where there is nobody."""
        men = list(men)
        if not men:
            return "none"
        m = max(self.level(x) for x in men)
        return "trusted" if m <= 3 else "saduq" if m == 4 else "weak" if m <= 9 else "abandoned"

    def impossible(self, teacher: int, student: int) -> bool:
        if teacher in NOBODY or student in NOBODY:
            return False
        return structure.link_continuity(self.corpus.narrators, teacher, student)[0] == "incompatible"

    def author_index(self, author: int) -> AuthorIndex:
        if author not in self.held:
            self.held[author] = AuthorIndex.build(self, author)
        return self.held[author]


@dataclass
class AuthorIndex:
    """What an author's surviving books hold: his own chains only, so what a transmitter of the book adds from other
    men is not his (57 chains of the three Muwaṭṭaʾs do not pass through Mālik)."""
    author: int
    books: frozenset[int]
    year: int                                         # his earliest dated book
    teachers: dict[str, dict[int, set[int]]]          # saying -> teacher -> the books that have it from him
    themes: dict[int, set[int]]                       # theme -> teachers
    chains: dict[str, list[int]]                      # saying -> his books' chains

    @staticmethod
    def build(w: World, author: int) -> AuthorIndex:
        books = w.books_of.get(author, frozenset())
        t, th, ch = defaultdict(lambda: defaultdict(set)), defaultdict(set), defaultdict(list)
        for s, b in w.book.items():
            if b not in books:
                continue
            v = w.rawis[s]
            if author in v and v.index(author) + 1 < len(v):
                x = v[v.index(author) + 1]
                t[w.saying[s]][x].add(b)
                th[w.group[s]].add(x)
                ch[w.saying[s]].append(s)
        return AuthorIndex(author, books, min((w.year[b] for b in books), default=0),
                           {k: dict(x) for k, x in t.items()}, dict(th), dict(ch))


def world(half: str | None = None) -> World:
    con = data.views()
    con.execute(f"SET threads={THREADS}")
    chains = con.execute("""
        SELECT u.sanad_id, min(u.cluster_id), any_value(u.group_id), any_value(u.book_id), any_value(s.hadith_id)
        FROM read_parquet(?) u JOIN sanads s ON s.id = u.sanad_id WHERE u.unit = 'C' GROUP BY 1 ORDER BY 1
        """, [str(paths.OUT_DIR / "network_units" / "chains.parquet")]).fetchall()
    rawis = {int(s): tuple(v) for s, v in con.execute(
        "SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis GROUP BY 1").fetchall()}
    cat = pd.read_parquet(paths.OUT_DIR / "books.parquet", columns=["book_id", "year", "compiler_rawi"])
    year = {int(b): int(y) for b, y in zip(cat["book_id"], cat["year"]) if not pd.isna(y)}
    compiler = {int(b): int(c) for b, c in zip(cat["book_id"], cat["compiler_rawi"]) if not pd.isna(c)}
    books_of = defaultdict(set)
    for b, c in compiler.items():
        if b in year:
            books_of[c].add(b)
    chains = [r for r in chains if r[0] in rawis]
    return World(con=con, corpus=load.corpus(con), rawis={r[0]: rawis[r[0]] for r in chains},
                 saying={r[0]: r[1] for r in chains}, group={r[0]: int(r[2]) for r in chains},
                 book={r[0]: int(r[3]) for r in chains}, hadith={r[0]: int(r[4]) for r in chains}, year=year,
                 compiler=compiler, books_of={c: frozenset(b) for c, b in books_of.items()}, half=half)


def authors(group: str) -> dict[str, int]:
    return {k: int(v) for k, v in cfg()["authors"][group].items()}


def transmitters(name: str) -> frozenset[int]:
    """The men known to have handed down this author's book (config/answer_key.yaml `transmitters`)."""
    return frozenset(int(x) for x in (cfg().get("transmitters") or {}).get(name, {}).get("men", {}).values())


CITATION = ["author", "sanad_id", "hadith_id", "saying", "group_id", "book_id", "year", "pos", "student", "teacher",
            "companion", "direct", "by_transmitter", "band", "n_between", "impossible", "checks", "recensions",
            "saying_held", "theme_checks", "theme_held"]


def citations(w: World, name: str, author: int) -> pd.DataFrame:
    """Every chain in another compiler's later book that passes through the author, marked against his books.

    checks        his books have the saying from the same teacher
    saying_held   they have the saying, from any teacher
    theme_checks  they have something on the same theme from the same teacher: the looser figure beside `checks`
    direct        nobody between him and the later book's compiler compiled a book of his own
    """
    ix, handed = w.author_index(author), transmitters(name)
    rows = []
    for s in sorted(w.rawis):
        v, b, q = w.rawis[s], w.book[s], w.saying[s]
        if author not in v or b in ix.books or w.year.get(b, 0) <= ix.year or not w.inside(q):
            continue
        p = v.index(author)
        if p + 1 >= len(v):
            continue
        below = v[1:p] if p and v[0] == w.compiler.get(b) else v[:p]
        here = ix.teachers.get(q, {})
        rows.append((name, s, w.hadith[s], q, w.group[s], b, w.year[b], p, v[p - 1] if p else None, v[p + 1],
                     v[-1] if w.ends_companion(s) else None, not any(x in w.compilers for x in below),
                     any(x in handed for x in v[:p]), w.band(below), len(below),
                     bool(p) and w.impossible(author, v[p - 1]), v[p + 1] in here, len(here.get(v[p + 1], ())),
                     bool(here), v[p + 1] in ix.themes.get(w.group[s], ()), w.group[s] in ix.themes))
    d = pd.DataFrame(rows, columns=CITATION)
    for c in ("student", "companion"):
        d[c] = d[c].astype("Int64")
    return d


def fellow_pupils(w: World, author: int, years: int) -> pd.DataFrame:
    """The baseline: later chains through a man who heard from one of the author's teachers and died within `years` of
    him, and that miss the author, tested against the author's book as if they cited it."""
    ix, nar = w.author_index(author), w.corpus.narrators
    teachers = {t for here in ix.teachers.values() for t in here} - NOBODY
    d0 = int(nar.death[author])
    rows = []
    for s in sorted(w.rawis):
        v, b, q = w.rawis[s], w.book[s], w.saying[s]
        if author in v or b in ix.books or w.year.get(b, 0) <= ix.year or not w.inside(q):
            continue
        for i in range(1, len(v) - 1):
            if v[i + 1] in teachers and v[i] not in NOBODY and nar.death[v[i]] > 0 \
                    and abs(int(nar.death[v[i]]) - d0) <= years:
                rows.append((s, q, v[i], v[i + 1], v[i + 1] in ix.teachers.get(q, {})))
                break
    return pd.DataFrame(rows, columns=["sanad_id", "saying", "pupil", "teacher", "checks"])


def timeline(w: World) -> Timeline:
    return Timeline.build(w.corpus, w.con)
