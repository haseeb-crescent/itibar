"""How good is a rebuilt text? One student is hidden, the text is rebuilt from the others, and the two are compared.

`hidden` does it for every teacher on the list. `ways` compares ways of rebuilding, on half A only. `Expected` turns the
result on half A into the range printed beside each rebuilt text."""

from __future__ import annotations

import multiprocessing as mp
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from itibar.answer_key import base as key
from itibar.answer_key import words as W
from itibar.answer_key.base import NOBODY, World
from itibar.answer_key.words import likeness
from itibar.lost_teachers import texts, vote
from itibar.lost_teachers.base import Lines, Told, cfg, period

CTX: dict = {}
MOST = 6            # hidden students per saying; a saying weighs one however many it gives


def spread(work, jobs: list, workers: int, size: int = 50) -> list:
    """Jobs in batches over a few processes. The order of the results is the order of the jobs."""
    batches = [jobs[i:i + size] for i in range(0, len(jobs), size)]
    if workers > 1 and len(batches) > 1:
        with mp.get_context("fork").Pool(workers) as p:
            parts = p.map(work, batches, chunksize=1)
    else:
        parts = [work(b) for b in batches]
    return [r for x in parts for r in x]


def pick(ps: list[int], saying: str, man: int, most: int) -> list[int]:
    if len(ps) <= most:
        return ps
    rng = np.random.default_rng([man, sum(map(ord, saying))])
    return sorted(ps[i] for i in rng.choice(len(ps), most, replace=False))


def fellows(lines: Lines, by_saying: dict[str, list[int]], man: int, q: str, behind) -> dict[int, dict[int, list[int]]]:
    """The man's fellow pupils: teacher behind him -> student of that teacher -> versions of the saying that miss the man."""
    w, out = lines.w, {}
    for t in sorted(behind - NOBODY - {0}):
        got = defaultdict(list)
        for v in by_saying.get(q, ()):
            rs = [w.rawis[s] for s in lines.V[v].chains]
            if all(t in r[1:] and man not in r for r in rs):
                p = rs[0][rs[0].index(t) - 1]
                if lines.met(t, p):
                    got[p].append(v)
        if got:
            out[t] = dict(got)
    return out


def differences(mine: tuple[str, ...], his: tuple[str, ...], swaps) -> tuple[int, int, int, int, int]:
    """Set side by side: words the same, stock swaps, other words in their place, words only the rebuilt text has, words
    only he has."""
    cols = vote.lay_out([mine, his], [1.0, 1.0], swaps)
    same = swap = other = only_mine = only_his = 0
    for c in cols:
        ks = sorted(k for z in c.words.values() for k in z)
        # lay_out starts from the version most like the rest, so the numbers say whose word it is
        if len(ks) == 2:
            if len(c.words) == 1:
                same += 1
            else:
                a, b = c.words
                swap, other = (swap + 1, other) if b in swaps.get(a, ()) else (swap, other + 1)
        elif ks[0] == 0:
            only_mine += 1
        else:
            only_his += 1
    return same, swap, other, only_mine, only_his


HIDDEN = ["man", "saying", "period", "left", "hidden", "level", "words", "likeness", "old", "single", "fit", "fellows",
          "same", "swap", "other", "only_rebuilt", "only_hidden", "in_order"]


def _hidden(batch) -> list[tuple]:
    lines, told, swaps = CTX["lines"], CTX["told"], CTX["swaps"]
    V, nar, rows = lines.V, lines.w.corpus.narrators, []
    for m, q in batch:
        t: Told = told[m]
        by = t.by[q]
        behind = frozenset().union(*(t.names[v] for vs in by.values() for v in vs))
        others = [texts.rebuild(lines, a, x).words for a, x in fellows(lines, CTX["by_saying"], m, q, behind).items()] \
            if len(by) > 3 else []
        for p in pick(sorted(by), q, m, MOST):
            left = t.without(q, frozenset([p]))
            if not left:
                continue
            his = texts.one_text(V, by[p])
            r = texts.rebuild(lines, m, left)
            ones = [np.mean([likeness(his, V[v].words) for v in vs]) for vs in left.values()]
            n = Counter(r.student_of)
            old = W.rebuild([V[v].words for v in r.versions], [1 / n[s] for s in r.student_of])
            rows.append((m, q, period(int(nar.death[m])), len(left), p, lines.w.level(p) if p > 0 else 0, len(his),
                         likeness(r.words, his), likeness(old, his), float(np.mean(ones)), r.fit,
                         max((likeness(o, his) for o in others), default=None), *differences(r.words, his, swaps),
                         W.in_order(his, r.words)))
    return rows


def hidden(lines: Lines, told: dict[int, Told], swaps, workers: int = 4) -> pd.DataFrame:
    by_saying = defaultdict(list)
    for v in lines.V.values():
        by_saying[lines.w.saying[v.chains[0]]].append(v.vid)
    CTX.update(lines=lines, told=told, swaps=swaps, by_saying=dict(by_saying))
    jobs = [(m, q) for m, t in sorted(told.items()) for q, by in t.by.items() if len(by) > 1]
    return pd.DataFrame(spread(_hidden, jobs, workers), columns=HIDDEN)


def by_saying(d: pd.DataFrame, cols, keys=("man", "saying")) -> pd.DataFrame:
    """One row per teacher and saying: the mean over his hidden students."""
    return d.groupby(list(keys), sort=True)[list(cols)].mean().reset_index()


# ---------------------------------------------------------------- the range beside each text

def _quantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    i = np.argsort(x, kind="stable")
    c = np.cumsum(w[i])
    return float(x[i][min(np.searchsorted(c, q * c[-1]), len(x) - 1)])


class Expected:
    """What likeness to expect between a rebuilt text and one more student's version, from hidden students of men of the
    same period: by the number of students, and by how well the versions in hand agree with the text (three equal parts of
    each cell). A cell that is too small takes the whole period's sayings with that many students, then the period."""

    def __init__(self, d: pd.DataFrame):
        s = cfg()["expect"]
        self.sizes, self.range, self.least = [tuple(x) for x in s["students"]], [float(x) for x in s["range"]], int(s["smallest"])
        self.cells: dict[tuple, dict] = {}
        self.cuts: dict[tuple, list[float]] = {}
        d = d.assign(size=[self.size(n) for n in d["left"]],
                     w=1 / d.groupby(["man", "saying"])["likeness"].transform("size"))
        for p, x in d.groupby("period"):
            self._add((p,), x)
            for z, y in x.groupby("size"):
                self._add((p, z), y)
                if z[0] == 1:
                    continue
                cut = [_quantile(y["fit"].to_numpy(), y["w"].to_numpy(), c) for c in (1 / 3, 2 / 3)]
                self.cuts[(p, z)] = cut
                for k, g in y.groupby(np.searchsorted(cut, y["fit"].to_numpy())):
                    self._add((p, z, int(k)), g)

    def size(self, n: int) -> tuple[int, int]:
        return next(z for z in self.sizes if z[0] <= n <= z[1])

    def _add(self, k: tuple, x: pd.DataFrame) -> None:
        v, w = x["likeness"].to_numpy(), x["w"].to_numpy()
        lo, hi = self.range
        self.cells[k] = {"n": len(x), "sayings": len(x[["man", "saying"]].drop_duplicates()), "low": round(_quantile(v, w, lo), 3),
                         "middle": round(_quantile(v, w, 0.5), 3), "high": round(_quantile(v, w, hi), 3)}

    def of(self, year: int, students: int, fit: float) -> dict:
        p, z = period(year), self.size(students)
        k = (p, z, int(np.searchsorted(self.cuts[(p, z)], fit))) if (p, z) in self.cuts else (p, z)
        while len(k) > 1 and self.cells.get(k, {"n": 0})["n"] < self.least:
            k = k[:-1]
        return {**self.cells[k], "from": k}

    def table(self) -> pd.DataFrame:
        parts = {None: "all", 0: "least", 1: "middle", 2: "most"}
        return pd.DataFrame([{"period": k[0], "students": "all" if len(k) < 2 else f"{k[1][0]}-{k[1][1]}" if k[1][1] < 999
                              else f"{k[1][0]}+", "agreement": parts[k[2] if len(k) > 2 else None], **c}
                             for k, c in sorted(self.cells.items(), key=lambda x: str(x[0]))])


def covered(d: pd.DataFrame, e: Expected, nar) -> pd.DataFrame:
    """Does the printed range hold? One row per hidden student, with the range his saying would have had."""
    r = [e.of(int(nar.death[m]), n, f) for m, n, f in zip(d["man"], d["left"], d["fit"])]
    return d.assign(low=[x["low"] for x in r], middle=[x["middle"] for x in r], high=[x["high"] for x in r]).assign(
        inside=lambda z: z["likeness"].between(z["low"], z["high"]))


# ---------------------------------------------------------------- other ways of rebuilding, on half A

def _ways(batch) -> list[dict]:
    lines, told, swaps, lent, kept = (CTX[k] for k in ("lines", "told", "swaps", "swaps", "kept"))
    V, grid, out = lines.V, texts.settings()[0], []
    for kind, m, q, p in batch:
        if kind == "hidden":
            left = told[m].without(q, frozenset([p]))
            aim = [texts.one_text(V, told[m].by[q][p])]
        else:
            left, aim = CTX["books"][(m, q)]
            aim = [V[v].words for v in aim]
        if len(left) < 3:
            continue
        vids, who, weight = texts.says(lines, m, left)
        ts, n = [V[v].words for v in vids], Counter(who)
        flat = [1 / n[s] for s in who]
        cols, cols_flat = vote.lay_out(ts, weight), vote.lay_out(ts, flat)

        def half(c, w, keep=0.5, sw=None):
            return tuple(x for _, x, _ in vote.decide(c, w, keep, sw) if x is not None)
        # two stages: each student from his own students, then the teacher from the students
        stage = [vote.best(vote.lay_out([ts[i] for i in ix], [1.0] * len(ix)), [1.0] * len(ix), [ts[i] for i in ix], grid)[1]
                 if len(ix) > 1 else ts[ix[0]] for ix in ([i for i, z in enumerate(who) if z == s] for s in sorted(n))]
        rated = [f * {True: 1.0}.get(lines.w.level(s) <= 3, 0.7 if lines.w.level(s) == 4 else 0.4) if s > 0 else f
                 for f, s in zip(flat, who)]
        keeps = [f * float(np.exp(10 * kept(s, q))) for f, s in zip(flat, who)]
        cols_swap = vote.lay_out(ts, weight, swaps)
        got = {"answer key's vote": W.rebuild(ts, flat),
               "columns, half the votes": half(cols_flat, flat),
               "columns, the share that fits best": vote.best(cols_flat, flat, ts, grid)[1],
               "the same, backed students count more": vote.best(cols, weight, ts, grid)[1],
               "in two stages": vote.best(vote.lay_out(stage, [1.0] * len(stage)), [1.0] * len(stage), stage, grid)[1],
               "by the critics' rating": vote.best(cols_flat, rated, ts, grid)[1],
               "by how well he keeps a text": vote.best(cols_flat, keeps, ts, grid)[1],
               "stock swaps as one word": max((half(cols_swap, weight, k, lent) for k in grid),
                                              key=lambda g: round(sum(z * likeness(g, t) for z, t in zip(weight, ts)), 9)),
               "the version most like the rest": ts[vote.middle(ts, flat)]}
        row = {a: max(likeness(h, g) for h in aim) for a, g in got.items()}
        row["one student on average"] = float(np.average([max(likeness(h, t) for h in aim) for t in ts], weights=flat))
        soft = {a: max(forgiving(h, got[a], swaps) for h in aim) for a in ("the same, backed students count more", "stock swaps as one word")}
        out.append({"kind": kind, "man": m, "saying": q, "hidden": p, "students": len(n), **row,
                    **{f"{a} (swaps forgiven)": x for a, x in soft.items()}})
    return out


def forgiving(a, b, swaps) -> float:
    """Likeness with a stock swap counted as the same word."""
    x, y = Counter(a), Counter(b)
    same = sum((x & y).values())
    x, y = x - y, y - x
    for s in sorted(x):
        for t in sorted(swaps.get(s, ())):
            k = min(x[s], y.get(t, 0))
            if k > 0:
                x[s] -= k
                y[t] -= k
                same += k
    return 2 * same / (len(a) + len(b))


def keeping(d: pd.DataFrame):
    """(student, saying) -> how much nearer than his fellow students he is to what they have in common, over his other
    sayings, shrunk towards nothing when they are few."""
    z = d["likeness"] - d.groupby(["man", "saying"])["likeness"].transform("mean")
    d = d.assign(z=z)
    s = d.groupby("hidden")["z"].agg(["sum", "size"])
    here = d.groupby(["hidden", "saying"])["z"].agg(["sum", "size"])
    every = {int(k): (float(a), int(n)) for k, a, n in s.itertuples()}
    this = {(int(k[0]), k[1]): (float(a), int(n)) for k, a, n in here.itertuples()}

    def of(p: int, q: str) -> float:
        (a, n), (b, m) = every.get(p, (0.0, 0)), this.get((p, q), (0.0, 0))
        return (a - b) / (n - m + 20)
    return of


def ways(w: World, lines: Lines, told: dict[int, Told], swaps, hid: pd.DataFrame, sample: int = 700, workers: int = 4) -> pd.DataFrame:
    """Every way of rebuilding on the same sayings: with a student hidden, and for men whose books survive against the book."""
    nar, V, books = w.corpus.narrators, lines.V, {}
    for group in ("whole", "partial"):
        for rid in key.authors(group).values():
            got, own = W.told_from(w, V, rid), W.book_versions(w, V, rid)
            for (q, t), xs in sorted(got.items()):
                by = defaultdict(list)
                for v, s in xs:
                    by[s].append(v)
                if (q, t) in own and len(by) >= 3:
                    books[(rid, q)] = (dict(by), [v for b in sorted(own[(q, t)]) for v in own[(q, t)][b]])
    CTX.update(lines=lines, told=told, swaps=swaps, kept=keeping(hid), books=books)
    pool = defaultdict(list)
    for m, t in sorted(told.items()):
        for q, by in t.by.items():
            if len(by) >= 4:
                pool[period(int(nar.death[m]))].append((m, q))
    rng, jobs = np.random.default_rng(5), []
    for p, xs in sorted(pool.items()):
        for i in sorted(rng.choice(len(xs), min(sample, len(xs)), replace=False)):
            m, q = xs[i]
            jobs += [("hidden", m, q, s) for s in pick(sorted(told[m].by[q]), q, m, 2)]
    ks = sorted(books)
    jobs += [("book", *ks[i], 0) for i in sorted(rng.choice(len(ks), min(2 * sample, len(ks)), replace=False))]
    d = pd.DataFrame(spread(_ways, jobs, workers, 20))
    d["group"] = [period(int(nar.death[m])) if k == "hidden" else "authors, against the book" for k, m in zip(d["kind"], d["man"])]
    return d


def ways_table(d: pd.DataFrame) -> pd.DataFrame:
    names = [c for c in d if c not in ("kind", "man", "saying", "hidden", "students", "group")]
    g = by_saying(d.assign(man=d["group"]), names)
    out = g.groupby("man")[names].median().T
    out.columns = [f"{c}: median" for c in out.columns]
    mean = g.groupby("man")[names].mean().T
    for c in mean:
        out[f"{c}: mean"] = mean[c]
    out.loc["sayings"] = [int((g["man"] == c.rsplit(":", 1)[0]).sum()) for c in out.columns]
    return out.round(4)
