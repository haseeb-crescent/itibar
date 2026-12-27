"""The answer sheets: pages and booklets of these teachers that our data has never seen, set against the rebuilt texts.

Written and committed before any sheet was opened. A sheet is a file in `labels/lost_teachers/sheets/`: who the teacher is, the
road it came by, and its reports, each with its page in the edition, the men behind the teacher, how far the chain goes, and
the Arabic text.

1. The road is hidden: every chain that passes, below the teacher, through one of the men it came by. In a collection somebody
   else made, and on a page that holds several teachers, each report has a road of its own, added to the sheet's.
2. Each report is looked for among what is left of the teacher's versions, by the rarer words the two texts share. Our grouping
   covers only reports about the Prophet, so sayings of companions and later men are searched as well, in the extra tables.
3. The saying of the best match is rebuilt from the students that are left. Which versions go into it is settled by that
   match and not by how like the sheet each of them is.
4. The rebuilt text is compared with the sheet, beside one student's version, the text rebuilt from the teacher's fellow
   pupils, and the teacher's other sayings.
5. Where the sheet's chain stops short, we ask what the later books made of it."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from itibar import paths
from itibar.answer_key.base import BREAKS, NOBODY, UNNAMED, World
from itibar.answer_key.words import BODY, Version, likeness
from itibar.lost_teachers import texts
from itibar.lost_teachers.base import Lines, Told, cfg
from itibar.lost_teachers.trial import Expected
from itibar.text import normalize, segment

SHEETS = paths.ROOT / "labels" / "lost_teachers" / "sheets"
KINDS = ("papyrus", "booklet", "collection", "yardstick")      # the last: a leaf of a book that survives, never counted
RARE = 3000                             # a word in more versions than this points nowhere
LEVELS = {"later": 0, "companion": 1, "prophet, broken": 2, "prophet": 3}


@dataclass
class Report:
    sheet: str
    no: str
    page: str
    teacher: int
    names: tuple[int, ...]                 # the men behind the teacher, nearest first; 0 for one who is not named or not known
    level: str                             # LEVELS: how far the chain goes, and whether it is whole
    text: str
    torn: bool = False
    note: str = ""
    words: tuple[str, ...] = ()
    road: frozenset[int] = frozenset()     # the men this one report came by, beside the sheet's own


@dataclass
class Sheet:
    id: str
    kind: str
    title: str
    teacher: int
    road: frozenset[int]
    written: int
    edition: str
    reports: list[Report] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    note: str = ""


def body(text: str) -> tuple[str, ...]:
    """The words of a report in the same comparison form as the versions of the text layer."""
    toks = normalize.tokens(text)
    lab = segment.parse(toks, text, 0).labels
    return tuple(t.cmp for t, x in zip(toks, lab) if x in BODY and t.cmp)


def load(folder: Path = SHEETS) -> list[Sheet]:
    out = []
    for p in sorted(folder.glob("*.yaml")):
        s = yaml.safe_load(p.read_text(encoding="utf-8"))
        assert s["kind"] in KINDS, p
        rs = []
        for r in s["reports"]:
            assert r["level"] in LEVELS, (p, r["no"])
            rs.append(Report(s["id"], str(r["no"]), str(r["page"]), int(r.get("teacher", s["teacher"])),
                             tuple(int(x) for x in r.get("names", ())), r["level"], r["text"], bool(r.get("torn")),
                             r.get("note", ""), body(r["text"]), frozenset(int(x) for x in r.get("road", ()) if int(x))))
        out.append(Sheet(s["id"], s["kind"], s["title"], int(s["teacher"]), frozenset(int(x) for x in s["road"]),
                         int(s["written"]), s["edition"], rs, s.get("skipped", []), s.get("note", "")))
    return out


# ---------------------------------------------------------------- the wider pool

def widen(w: World, V: dict[int, Version], men) -> dict[int, tuple[str, bool]]:
    """Add to `w` and `V` the reports our grouping leaves out, where one of these men is in the chain. Each is a saying of its
    own here. A name that could not be settled counts as unnamed. Returns, for every version of the pool, how far its report
    goes by the source's own label, and whether its chain was read in full."""
    men, extra = set(men), paths.OUT_DIR / "versions_extra.parquet"
    chains = paths.OUT_DIR / "chains_extra.parquet"
    if extra.exists() and chains.exists():
        rows = w.con.execute("SELECT sanad_id, hadith_id, book_id, rawis FROM read_parquet(?) ORDER BY 1", [str(chains)]).fetchall()
        use = {}
        for s, h, b, v in rows:
            v = tuple(UNNAMED if x is None else int(x) for x in v or ())
            if men & set(v):
                use[int(s)] = (int(h), int(b), v)
        for vid, ch, tok, seg in w.con.execute("""SELECT version_id, CASE WHEN len(attrib_chains) > 0 THEN attrib_chains ELSE chains
                END, tok_cmp, tok_seg FROM read_parquet(?) WHERE kind = 'full' ORDER BY version_id""", [str(extra)]).fetchall():
            ch = tuple(int(c) for c in ch or () if int(c) in use)
            words = tuple(t for t, x in zip(tok, seg) if x in BODY and t)
            if not ch or len(words) < int(cfg()["sheets"]["least_words"]) or int(vid) in V:
                continue
            V[int(vid)] = Version(int(vid), ch, words)
            for s in ch:
                h, b, v = use[s]
                w.rawis[s], w.saying[s], w.book[s], w.hadith[s], w.group[s] = v, f"x{vid}", b, h, -h
    kinds = dict(w.con.execute("SELECT id, type_no FROM hadiths").fetchall())
    return {v.vid: (_level(w, v.chains, kinds), all(UNNAMED not in w.rawis[s] for s in v.chains)) for v in V.values()
            if any(men & set(w.rawis[s]) for s in v.chains)}


def _level(w: World, chains, kinds) -> str:
    k = kinds.get(w.hadith[chains[0]])
    if k == 3:
        return "later"
    if k == 2:
        return "companion"
    whole = any(w.ends_companion(s) and not BREAKS & set(w.rawis[s]) for s in chains)
    return "prophet" if whole else "prophet, broken"


class Rare:
    """How much two texts share, the rarer words counting for more."""

    def __init__(self, V: dict[int, Version]):
        df: Counter = Counter()
        for v in V.values():
            df.update(set(v.words))
        self.n, self.weight = len(V), {x: math.log(len(V) / k) for x, k in df.items()}
        self.bag, self.size = {}, {}
        for v in V.values():
            self.bag[v.vid] = c = Counter(v.words)
            self.size[v.vid] = sum(self.weight[x] * k for x, k in c.items())
        # the versions that have a word, for every word that is rare enough to point somewhere
        self.at = defaultdict(list)
        for v, c in self.bag.items():
            for x in c:
                if df[x] <= RARE:
                    self.at[x].append(v)

    def of(self, x: str) -> float:
        return self.weight.get(x, math.log(self.n))

    def near(self, words, vid: int, torn: bool = False) -> float:
        """Twice what they share over the weight of both; for a torn text, how much of it the version has."""
        mine = words if isinstance(words, Counter) else Counter(words)
        a = sum(self.of(x) * k for x, k in mine.items())
        shared = sum(self.of(x) * k for x, k in (mine & self.bag[vid]).items())
        z = a if torn else a + self.size[vid]
        return (shared if torn else 2 * shared) / z if z else 0.0

    def candidates(self, words) -> set[int]:
        """Every version that shares one of the text's rarer words."""
        return {v for x in set(words) for v in self.at.get(x, ())}


# ---------------------------------------------------------------- one sheet

def hide(lines: Lines, t: Told, road: frozenset[int]) -> Told:
    """The teacher's versions without every chain that passes below him through a man of the sheet's road."""
    gone = {v for vs in t.by.values() for xs in vs.values() for v in xs
            if any(road & set(lines.w.rawis[s][:lines.w.rawis[s].index(t.man)]) for s in lines.V[v].chains)}
    by = {q: {p: [v for v in xs if v not in gone] for p, xs in x.items()} for q, x in t.by.items()}
    by = {q: {p: xs for p, xs in x.items() if xs} for q, x in by.items()}
    return Told(t.man, {q: x for q, x in by.items() if x}, t.shared, t.names)


@dataclass
class Match:
    version: int | None = None
    score: float = 0.0
    found: bool = False


def find(rare: Rare, words, torn: bool, pool=None) -> Match:
    """The version most like these words, in this pool or anywhere. A pool is small and is read through; elsewhere only
    versions that share a rarer word are read."""
    s, bag = cfg()["sheets"], Counter(words)
    top = Match()
    for v in sorted(pool if pool is not None else rare.candidates(words)):
        z = rare.near(bag, v, torn)
        if z > top.score:
            top = Match(v, z)
    top.found = top.score >= float(s["torn"] if torn else s["alike"])
    return top


class Marker:
    def __init__(self, w: World, V: dict[int, Version], expected: Expected, men):
        self.levels = widen(w, V, men)
        self.w, self.V, self.lines, self.expected = w, V, Lines(w, V), expected
        self.rare = Rare(V)
        self.told = self.lines.told(men)
        self.by_saying = defaultdict(list)
        for v in V.values():
            self.by_saying[w.saying[v.chains[0]]].append(v.vid)

    def group(self, t: Told, seed: int) -> tuple[dict[int, list[int]], list[int]]:
        """The versions to rebuild from, and all the teacher's versions of the report. A report outside our grouping is the
        seed and every version of his that is as like the seed as a match must be."""
        q = self.w.saying[self.V[seed].chains[0]]
        cut, own = float(cfg()["sheets"]["alike"]), {}
        near = [v for x in t.by.values() for xs in x.values() for v in xs
                if v == seed or self.rare.near(self.rare.bag[seed], v) >= cut]
        if not q.startswith("x"):
            own = t.by[q]
        else:
            own = defaultdict(list)
            for x in t.by.values():
                for p, xs in x.items():
                    own[p] += [v for v in xs if v in set(near)]
            own = {p: sorted(xs) for p, xs in own.items() if xs}
        return own, sorted(set(near) | {v for xs in own.values() for v in xs})

    def fellows(self, r: Report, t: Told, own, road) -> list[tuple[str, ...]]:
        """The report rebuilt from the other pupils of each man the teacher names, in the saying we found."""
        q = {self.w.saying[self.V[v].chains[0]] for xs in own.values() for v in xs}
        behind = frozenset().union(*(t.names[v] for xs in own.values() for v in xs)) - NOBODY - {0}
        out = []
        for m in sorted(behind):
            by = defaultdict(list)
            for v in sorted({v for x in q for v in self.by_saying[x]}):
                rs = [self.w.rawis[s] for s in self.V[v].chains]
                if all(m in x[1:] and t.man not in x and not road & set(x) for x in rs):
                    p = rs[0][rs[0].index(m) - 1]
                    if self.lines.met(m, p):
                        by[p].append(v)
            if by:
                out.append(texts.rebuild(self.lines, m, by).words)
        return out

    def mark(self, sheet: Sheet, r: Report) -> dict:
        road = sheet.road | r.road
        t = hide(self.lines, self.told[r.teacher], road)
        row = {"sheet": sheet.id, "kind": sheet.kind, "no": r.no, "page": r.page, "teacher": r.teacher, "level": r.level,
               "torn": r.torn, "words": len(r.words), "usable": len(r.words) >= int(cfg()["sheets"]["least_words_torn" if r.torn else "least_words"])}
        if not row["usable"]:
            return row
        pool = {v for x in t.by.values() for xs in x.values() for v in xs}
        m = find(self.rare, r.words, r.torn, pool)
        row |= {"best": m.version, "score": round(m.score, 4), "found": m.found}
        # does anybody have it, from any teacher?
        every = {v for v in self.rare.candidates(r.words)
                 if not any(road & set(self.w.rawis[s]) for s in self.V[v].chains)}
        z = find(self.rare, r.words, r.torn, every)
        row |= {"best_anywhere": z.version, "score_anywhere": round(z.score, 4), "found_anywhere": z.found,
                "level_anywhere": self._level(z.version) if z.found else None}
        if not m.found:
            return row
        own, near = self.group(t, m.version)
        got = texts.rebuild(self.lines, r.teacher, own)
        like = (lambda a: len(list((Counter(r.words) & Counter(a)).elements())) / len(r.words)) if r.torn \
            else (lambda a: likeness(r.words, a))
        ones = [float(np.mean([like(self.V[v].words) for v in xs])) for xs in own.values()]
        others = self.fellows(r, t, own, road)
        rng = np.random.default_rng([r.teacher, len(r.words)])
        rest = [q for q, x in t.by.items() if len(x) > 1 and not set(near) & {v for xs in x.values() for v in xs}]
        rest = [rest[i] for i in sorted(rng.choice(len(rest), min(20, len(rest)), replace=False))]
        theme = self.w.group[self.V[m.version].chains[0]]
        ex = self.expected.of(int(self.w.corpus.narrators.death[r.teacher]), len(own), got.fit)
        v = like(got.words)
        row |= {"saying": self.w.saying[self.V[m.version].chains[0]], "theme": theme, "students": len(own), "versions": len(got.versions),
                "theme_students": len({p for q, x in t.by.items() for p, xs in x.items()
                                       if any(self.w.group[self.V[i].chains[0]] == theme for i in xs)}),
                "likeness": v, "single": float(np.mean(ones)), "best_single": max(ones),
                "fellows": max((like(o) for o in others), default=None),
                "other_sayings": float(np.mean([like(texts.rebuild(self.lines, r.teacher, t.by[q]).words) for q in rest])) if rest else None,
                "low": ex["low"], "middle": ex["middle"], "high": ex["high"], "inside": ex["low"] <= v <= ex["high"],
                "rebuilt": " ".join(got.words), **self.names(r, t, own), **self.growth(r, near)}
        return row

    def _level(self, vid: int) -> str:
        if vid in self.levels:
            return self.levels[vid][0]
        return _level(self.w, self.V[vid].chains, self._kinds())

    def _kinds(self) -> dict:
        if not hasattr(self, "_k"):
            self._k = dict(self.w.con.execute("SELECT id, type_no FROM hadiths").fetchall())
        return self._k

    def names(self, r: Report, t: Told, own) -> dict:
        """Do the sheet and the later students name the same man behind the teacher? `name_chance`: how often the teacher's
        other sayings from the same companion name the man the sheet names (D287). Left out where the teacher names nobody, or
        the companion himself."""
        w = self.w
        he = r.names[0] if r.names else 0
        if he in NOBODY or not he or len(r.names) < 2 or r.names[-1] in NOBODY or not w.corpus.narrators.is_companion[r.names[-1]]:
            return {"same_name": None, "name_chance": None}
        said = frozenset().union(*(t.names[v] for xs in own.values() for v in xs)) - NOBODY - {0}
        if not said:
            return {"same_name": None, "name_chance": None}
        mine, others = {v for xs in own.values() for v in xs}, defaultdict(set)
        for q, x in t.by.items():
            for xs in x.values():
                for v in xs:
                    if v not in mine and r.names[-1] in {w.rawis[s][-1] for s in self.V[v].chains}:
                        others[q] |= t.names[v]
        return {"same_name": he in said, "name_chance": float(np.mean([he in z for z in others.values()])) if others else None}

    def growth(self, r: Report, near: list[int]) -> dict:
        """What the later books have from this teacher for the report: the best and the worst chain, by LEVELS. `only_better`:
        every one of them goes further than the sheet's. Versions whose chain could not be read in full are counted apart."""
        got = [self.levels[v] for v in near if v in self.levels]
        read = [x for x, whole in got if whole or x in ("companion", "later")]
        if not read:
            return {"later_worst": None, "later_best": None, "only_better": None, "also_better": None}
        n = [LEVELS[x] for x in read]
        at = LEVELS[r.level]
        back = {v: k for k, v in LEVELS.items()}
        return {"later_worst": back[min(n)], "later_best": back[max(n)], "only_better": min(n) > at, "also_better": max(n) > at}


def men_of(sheets: list[Sheet]) -> set[int]:
    return {r.teacher for s in sheets for r in s.reports} | {s.teacher for s in sheets}


def run(w: World, V: dict[int, Version], expected: Expected, sheets: list[Sheet]) -> pd.DataFrame:
    k = Marker(w, V, expected, men_of(sheets))
    return pd.DataFrame([k.mark(s, r) for s in sheets for r in s.reports])


# ---------------------------------------------------------------- how well the search works, with students for sheets

def rehearse(w: World, lines: Lines, told: dict[int, Told], teachers, per: int = 150, seed: int = 11) -> pd.DataFrame:
    """Every report of a hidden student looked for among the teacher's other students. `right`: the best match is in the same
    saying. `absent`: the same with the saying itself taken out, so that whatever is found is wrong."""
    rare, rng, rows = Rare(lines.V), np.random.default_rng(seed), []
    for m in teachers:
        t = told[m]
        jobs = [(q, p) for q, x in t.by.items() for p in x if len(x) > 1 and p > 0]
        for i in sorted(rng.choice(len(jobs), min(per, len(jobs)), replace=False)):
            q, p = jobs[i]
            words = texts.one_text(lines.V, t.by[q][p])
            left = hide(lines, t, frozenset([p]))
            pool = {v for x in left.by.values() for xs in x.values() for v in xs}
            here = {v for xs in left.by.get(q, {}).values() for v in xs}
            if not here:
                continue
            cut = words[:max(4, len(words) // 2)]                    # a page torn across the middle
            row = {"man": m, "saying": q, "student": p, "words": len(words)}
            for name, x, torn in (("whole", words, False), ("torn", cut, True)):
                a = find(rare, x, torn, pool)
                b = find(rare, x, torn, pool - here)
                row |= {f"{name}_score": a.score, f"{name}_right": a.version in here, f"{name}_absent": b.score,
                        f"{name}_absent_theme": b.version is not None and w.group[lines.V[b.version].chains[0]] == w.group[lines.V[next(iter(here))].chains[0]]}
            rows.append(row)
    return pd.DataFrame(rows)


def rehearsal(w: World, lines: Lines, told: dict[int, Told], teachers, per: int = 60) -> dict:
    """The figures the report quotes: how often the search is right, and what share of a student's sayings others have too."""
    d = rehearse(w, lines, told, teachers, per)
    n = {"n": int(len(d))}
    for name, at in (("whole", cfg()["sheets"]["alike"]), ("torn", cfg()["sheets"]["torn"])):
        got = d[f"{name}_score"].ge(at)
        n[name] = {"right": round(float((got & d[f"{name}_right"]).mean()), 4), "wrong": round(float((got & ~d[f"{name}_right"]).mean()), 4)}
    shares = {}
    for m in teachers:
        u = usual_share(lines, told[m])
        shares[int(m)] = {"students": int(len(u)), "middle": round(float(u["share"].median()), 4)}
    return n | {"shares": shares}


def usual_share(lines: Lines, t: Told, least: int = 20) -> pd.DataFrame:
    """For every student with enough sayings from the teacher: how many of them somebody else also has from him, once
    everything that passes through this student is gone. A sheet is one student's road, so this is what it should give."""
    rows = []
    for p in sorted({p for x in t.by.values() for p in x if p > 0}):
        his = [q for q, x in t.by.items() if p in x]
        if len(his) >= least:
            left = hide(lines, t, frozenset([p]))
            rows.append((t.man, p, len(his), sum(q in left.by for q in his) / len(his)))
    return pd.DataFrame(rows, columns=["man", "student", "sayings", "share"])
