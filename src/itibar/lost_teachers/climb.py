"""Above al-Zuhrī. A student who left no book is rebuilt from his own students. Then two such students of one early teacher are
set beside each other. If the teacher really taught the saying, they should be nearer to each other than two men who have the
same saying from the same companion through different teachers.

A *text* is one student's version of one saying (or theme) as he had it from one teacher and one companion, rebuilt from two or
more students of his own. *Same*: two texts whose men name the same teacher. *Other*: two texts whose men name different
teachers, neither of whom stands in the other's chain. For the companions themselves: same companion against different ones."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd

from itibar.answer_key import stats as T
from itibar.answer_key.base import NOBODY, World
from itibar.answer_key.words import Version, likeness
from itibar.lost_teachers import texts
from itibar.lost_teachers.base import Lines, cfg
from itibar.lost_teachers.shelves import places

# teachers after the companions; the companions; and, to see what the test makes of links we can check, later teachers
KINDS = ("after", "companion", "later")


@dataclass
class Text:
    """What one student has from one teacher, rebuilt."""
    unit: str                           # the saying, or the theme
    companion: int
    teacher: int
    man: int
    by: dict[int, list[int]]            # his own student -> versions
    above: frozenset[int]               # everyone his chains name behind him
    below: frozenset[int]               # everyone between him and the book, the compiler too
    books: frozenset[int]
    links: float                        # how many men, on average, from him down to the book
    words: tuple[str, ...] = field(default=())


def settings() -> dict:
    return cfg()["climb"]


def shelf(w: World, V: dict[int, Version], lines: Lines, kind: str, theme: bool = False) -> list[Text]:
    """Every text of this kind whose teacher died early enough and whose student has students enough. A version counts when all
    its chains agree on the student, the teacher and the companion."""
    s, nar = settings(), w.corpus.narrators
    (since, until), need = s["later" if kind == "later" else "died"], int(s["own_students"])
    got: dict[tuple, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    seen: dict[tuple, dict[str, list]] = defaultdict(lambda: {"above": [], "below": [], "links": []})
    early = {}

    def teaches(t: int) -> bool:
        if t not in early:
            early[t] = t not in NOBODY and since <= int(nar.death[t]) <= until
        return early[t]
    for v in V.values():
        rs = [w.rawis[c] for c in v.chains]
        if len({w.saying[c] for c in v.chains}) != 1 or not all(w.ends_companion(c) for c in v.chains) or len({r[-1] for r in rs}) != 1:
            continue
        r0, c, last = rs[0], rs[0][-1], len(rs[0]) - 1
        unit = f"t{w.group[v.chains[0]]}" if theme else w.saying[v.chains[0]]
        for i in range(last):
            m, t = r0[i], r0[i + 1]
            if m in NOBODY or nar.is_companion[m] or (i + 1 == last) != (kind == "companion"):
                continue
            if kind != "companion" and (nar.is_companion[t] or not teaches(t)) or t in NOBODY or not lines.met(t, m):
                continue
            if not all(m in r and r.index(m) + 1 < len(r) and r[r.index(m) + 1] == t for r in rs):
                continue
            at = [r.index(m) for r in rs]
            ps = [r[j - 1] if j else -w.book[x] for j, r, x in zip(at, rs, v.chains)]
            if not all(lines.met(m, p) for p in ps):
                continue
            k = (unit, c, t, m)
            got[k][ps[0]].append(v.vid)
            z = seen[k]
            for j, r, x in zip(at, rs, v.chains):
                z["above"] += r[j + 1:]
                z["below"] += [*r[:j], *([w.compiler[w.book[x]]] if w.book[x] in w.compiler else [])]
                z["links"].append(j)
    out = []
    for (u, c, t, m), by in sorted(got.items()):
        if len(by) >= need:
            z = seen[(u, c, t, m)]
            vs = {v for x in by.values() for v in x}
            out.append(Text(u, c, t, m, {p: sorted(set(x)) for p, x in sorted(by.items())}, frozenset(z["above"]),
                            frozenset(z["below"]) - NOBODY, frozenset(w.book[s] for v in vs for s in V[v].chains),
                            float(np.mean(z["links"]))))
    return out


def groups(ts: list[Text], kind: str) -> dict[tuple, list[Text]]:
    """The texts that may be compared: one saying from one companion, or for the companions one saying."""
    out = defaultdict(list)
    for t in ts:
        out[(t.unit, 0 if kind == "companion" else t.companion)].append(t)
    return {k: v for k, v in sorted(out.items()) if len(v) > 1}


def _words(batch) -> list[tuple[str, ...]]:
    from itibar.lost_teachers.trial import CTX
    return [texts.rebuild(CTX["lines"], m, by).words for m, by in batch]


def read(ts: list[Text], lines: Lines, workers: int = 3) -> None:
    from itibar.lost_teachers import trial
    trial.CTX["lines"] = lines
    for t, x in zip(ts, trial.spread(_words, [(t.man, t.by) for t in ts], workers)):
        t.words = x


def related(a: Text, b: Text, kind: str) -> str | None:
    """`same`, `other`, or nothing where the two cannot be set against each other: one man twice, one of them in the chain of
    the other, or a teacher who had it from the other's teacher."""
    if a.man == b.man or a.man in b.above | b.below or b.man in a.above | a.below:
        return None
    if a.teacher == b.teacher:
        return "same"
    return None if kind != "companion" and (a.teacher in b.above or b.teacher in a.above) else "other"


COLS = ["unit", "group", "a", "b", "teacher_a", "teacher_b", "same", "likeness", "words", "apart_in_length", "links", "own",
        "own_least", "shared_below", "shared_students", "shared_books"]


def pairs(ts: list[Text], kind: str) -> pd.DataFrame:
    """Every two texts that may be compared. `group`: pairs are only ever set against pairs of the same companion."""
    rows = []
    for (u, c), xs in groups(ts, kind).items():
        for a, b in combinations(xs, 2):
            r = related(a, b, kind)
            if r is None:
                continue
            la, lb = len(a.words), len(b.words)
            rows.append((u, c, a.man, b.man, a.teacher, b.teacher, r == "same", likeness(a.words, b.words), (la + lb) / 2,
                         abs(np.log(la / lb)), (a.links + b.links) / 2, (len(a.by) + len(b.by)) / 2, min(len(a.by), len(b.by)),
                         bool(a.below & b.below), bool(set(a.by) & set(b.by)), bool(a.books & b.books)))
    return pd.DataFrame(rows, columns=COLS)


# ---------------------------------------------------------------- could one have taken it from the other?

def apart(w: World, d: pd.DataFrame) -> pd.DataFrame:
    """`cities`: the two lived in different cities, both known. `linked`: somewhere in the corpus one of them passes on a report
    from the other."""
    raw = w.con.execute("SELECT id, iqama FROM rawis").df().set_index("id")["iqama"].to_dict()
    men = set(d["a"]) | set(d["b"])
    home = {m: frozenset(places(raw.get(m))) - {"elsewhere"} for m in men}
    links = {(a, b) for v in w.rawis.values() for a, b in zip(v, v[1:]) if a in men and b in men}
    return d.assign(cities=[bool(home[a] and home[b] and not home[a] & home[b]) for a, b in zip(d["a"], d["b"])],
                    linked=[(a, b) in links or (b, a) in links for a, b in zip(d["a"], d["b"])])


def borrowed(w: World, d: pd.DataFrame, workers: int = 3) -> pd.DataFrame:
    """The borrowing measure for every pair, both ways round. `taken`: it reads most of one man's versions as taken from the
    other. `asked`: it had something to say at all."""
    from itibar.answer_key import borrowing
    from itibar.cases import borrow
    jobs = defaultdict(set)
    for r in d.itertuples(index=False):
        for x, y, t in ((r.a, r.b, r.teacher_b), (r.b, r.a, r.teacher_a)):
            jobs[(r.unit, int(x), int(t), f"{int(x)} {int(t)}")].add(int(y))
    borrowing.load()
    z = borrowing.routes(w, [(*k, frozenset(v)) for k, v in sorted(jobs.items())], workers)
    got = defaultdict(list)
    for r in z.itertuples(index=False):
        if r.D_hub == r.D_hub:
            hub, t = map(int, r.of.split())
            got[(r.saying, hub, t, int(r.pupil))].append(r.D_hub >= borrow.m3())
    one = [(got.get((r.unit, r.a, r.teacher_b, r.b), []), got.get((r.unit, r.b, r.teacher_a, r.a), [])) for r in d.itertuples(index=False)]
    return d.assign(asked=[bool(x or y) for x, y in one], taken=[any(z and sum(z) * 2 > len(z) for z in xy) for xy in one])


# ---------------------------------------------------------------- the figures

def votes(d: pd.DataFrame) -> pd.DataFrame:
    """One row for each saying that has both kinds of pair from one companion: is the pair with a shared teacher nearer, and by
    how much? A saying with several such companions still has one vote, the mean over them."""
    if not len(d):
        return pd.DataFrame(columns=["saying", "same", "other", "gap", "nearer"])
    g = d.groupby(["unit", "group", "same"])["likeness"].mean().unstack()
    g = g.reindex(columns=[False, True]).dropna()
    g.columns = ["other", "same"]
    g = g.groupby(level="unit").mean().reset_index().rename(columns={"unit": "saying"})
    gap = g["same"] - g["other"]
    return g.assign(gap=gap, nearer=np.where(gap > 0, 1.0, np.where(gap < 0, 0.0, 0.5)))


def evened(d: pd.DataFrame, draws: int = 1000, seed: int = 7) -> dict:
    """The gap once length, links down to the book and number of students are evened out. Inside each saying that has both kinds
    of pair, likeness is explained by the shared teacher and by those three together; every saying weighs one."""
    v = d[d.groupby(["unit", "group"])["same"].transform("nunique").eq(2)] if len(d) else d
    if v["unit"].nunique() < 10:
        return {"sayings": int(v["unit"].nunique()), "value": None, "low": None, "high": None}
    X = np.column_stack([v["same"].astype(float), np.log(v["words"]), v["apart_in_length"], v["links"], np.log(v["own"]), np.log(v["own_least"])])
    y, codes = v["likeness"].to_numpy(float), pd.factorize(v["unit"])[0]
    k = codes.max() + 1
    # a saying weighs one however many pairs it gives, shared among its companions; same and other pairs weigh a half each
    both = v.groupby(["unit", "group"], sort=False).ngroup().to_numpy()
    w0 = 0.5 / v.groupby(["unit", "group", "same"])["likeness"].transform("size").to_numpy(float)
    w0 = w0 / v.groupby("unit")["group"].transform("nunique").to_numpy(float)
    mean = lambda z: (np.bincount(both, z * w0) / np.bincount(both, w0))[both]  # noqa: E731
    X = np.column_stack([x - mean(x) for x in X.T])
    y = y - mean(y)
    XX = np.stack([np.bincount(codes, w0 * X[:, i] * X[:, j], k) for i in range(X.shape[1]) for j in range(X.shape[1])], 1)
    Xy = np.stack([np.bincount(codes, w0 * X[:, i] * y, k) for i in range(X.shape[1])], 1)
    p = X.shape[1]

    def at(t):
        return float(np.linalg.solve((t @ XX).reshape(p, p) + 1e-9 * np.eye(p), t @ Xy)[0])
    rng = np.random.default_rng(seed)
    r = [at(np.bincount(rng.integers(0, k, k), minlength=k).astype(float)) for _ in range(draws)]
    return {"sayings": int(k), "pairs": len(v), "value": round(at(np.ones(k)), 4), "low": round(float(np.quantile(r, .025)), 4),
            "high": round(float(np.quantile(r, .975)), 4)}


# ---------------------------------------------------------------- what would invention look like?

def swapped(ts: list[Text], kind: str, share: float, times: int, seed: int = 11) -> pd.DataFrame:
    """Every student keeps his text, but this share of them name a false teacher: one drawn from the names the saying has. With a
    share of 1 the names are dealt out afresh among all of them. One row per deal."""
    G, rng, rows = groups(ts, kind), np.random.default_rng(seed), []
    sims = {}
    for key, xs in G.items():
        for i, j in combinations(range(len(xs)), 2):
            if related(xs[i], xs[j], kind):
                sims[(key, i, j)] = likeness(xs[i].words, xs[j].words)
    for _ in range(times):
        out = []
        for key, xs in G.items():
            names = [x.teacher for x in xs]
            hit = [i for i in range(len(xs)) if rng.random() < share]
            dealt = list(names)
            for i, j in zip(hit, rng.permutation(hit)):
                dealt[i] = names[j]
            for i, j in combinations(range(len(xs)), 2):
                x = sims.get((key, i, j))
                if x is not None:
                    out.append((*key, dealt[i] == dealt[j], x))
        v = votes(pd.DataFrame(out, columns=["unit", "group", "same", "likeness"]))
        rows.append((share, len(v), v["nearer"].mean(), v["gap"].mean()))
    return pd.DataFrame(rows, columns=["share", "sayings", "nearer", "gap"])


def copies(ts: list[Text], d: pd.DataFrame, lines: Lines, kind: str, seed: int = 13) -> pd.DataFrame:
    """What copying would look like. A student with four or more students of his own is split into two men, each rebuilt from half
    of them, and the second is said to have heard the teacher himself. His words did come from the first. The new pairs take the
    place of the real ones, and the pairs with different teachers stay."""
    rng, rows, need = np.random.default_rng(seed), [], int(settings()["own_students"])
    other = d[~d["same"]]
    held = set(zip(other["unit"], other["group"]))
    for t in ts:
        ps, key = sorted(t.by), (t.unit, 0 if kind == "companion" else t.companion)
        if len(ps) < 2 * need or key not in held:
            continue
        mix = [ps[i] for i in rng.permutation(len(ps))]
        x, y = (texts.rebuild(lines, t.man, {p: t.by[p] for p in sorted(z)}).words for z in (mix[:len(ps) // 2], mix[len(ps) // 2:]))
        rows.append((*key, True, likeness(x, y)))
    c = pd.DataFrame(rows, columns=["unit", "group", "same", "likeness"])
    return pd.concat([c, other[["unit", "group", "same", "likeness"]]], ignore_index=True)


# ---------------------------------------------------------------- results

def figure(d: pd.DataFrame) -> dict:
    """What every line of the tables holds."""
    v = votes(d)
    out = {"pairs": int(len(d)), "same_pairs": int(d["same"].sum()) if len(d) else 0, "sayings": int(len(v))}
    if len(v) < 5:
        return out
    return {**out, "same": round(float(v["same"].mean()), 4), "other": round(float(v["other"].mean()), 4),
            "nearer": T.rate(v, "nearer"), "gap": T.rate(v, "gap")}


def of_teacher(d: pd.DataFrame, t: int) -> pd.DataFrame:
    """Pairs of two students of this teacher, against pairs of one student of his and one of somebody else's."""
    return d[d["teacher_a"].eq(t) | d["teacher_b"].eq(t)]


CHECKS = {"all": lambda d: d,
          "no student in common": lambda d: d[~d["shared_students"]],
          "nobody in common on the way down": lambda d: d[~d["shared_below"]],
          "three students or more each": lambda d: d[d["own_least"].ge(3)],
          "different cities": lambda d: d[d["cities"]],
          "neither passes on from the other": lambda d: d[~d["linked"]],
          "the borrowing measure is silent": lambda d: d[~d["taken"]] if "taken" in d else d.iloc[:0],
          "all three": lambda d: d[d["cities"] & ~d["linked"] & ~d["taken"]] if "taken" in d else d.iloc[:0]}


def results(w: World, d: pd.DataFrame, sw: pd.DataFrame, copied: pd.DataFrame, n_texts: int) -> dict:
    s, nar = settings(), w.corpus.narrators
    r = {"texts": n_texts, "checks": {k: figure(f(d)) for k, f in CHECKS.items()}, "evened": evened(d)}
    r["false_names"] = [{"share": float(k), "sayings": round(float(x["sayings"].mean()), 1), "nearer": round(float(x["nearer"].mean()), 4),
                         "gap": round(float(x["gap"].mean()), 4), "gap_low": round(float(x["gap"].quantile(.025)), 4),
                         "gap_high": round(float(x["gap"].quantile(.975)), 4),
                         "nearer_low": round(float(x["nearer"].quantile(.025)), 4),
                         "nearer_high": round(float(x["nearer"].quantile(.975)), 4)} for k, x in sw.groupby("share")]
    r["copies"] = figure(copied)
    r["teachers"] = {str(t): figure(of_teacher(d, int(t))) for t in s["sections"]}
    died = d["teacher_a"].map(lambda t: int(nar.death[t]))
    r["by_death"] = {f"{a}-{b}": figure(d[~d["same"] | died.between(a, b)]) for a, b in s["steps"]}
    if "taken" in d:
        z = d[d["same"]]
        r["borrowing"] = {"asked": T.rate(d.assign(saying=d["unit"]), "asked"), "taken_same": T.rate(z.assign(saying=z["unit"]), "taken"),
                          "taken_other": T.rate(d[~d["same"]].assign(saying=lambda x: x["unit"]), "taken")}
    return r


def run(w: World, V: dict[int, Version], lines: Lines, kind: str, theme: bool, workers: int = 3) -> tuple[pd.DataFrame, dict]:
    """One kind of teacher, by saying or by theme. Everything but the counts uses only sayings that have both kinds of pair."""
    ts = shelf(w, V, lines, kind, theme)
    read(ts, lines, workers)
    d = apart(w, pairs(ts, kind))
    use = d.groupby(["unit", "group"])["same"].transform("nunique").eq(2)
    if not theme and kind != "later":
        z = borrowed(w, d[use], workers)
        d = d.join(z[["asked", "taken"]]).fillna({"asked": False, "taken": False}).astype({"asked": bool, "taken": bool})
    times = int(settings()["deals"])
    sw = pd.concat([swapped(ts, kind, f, times) for f in settings()["planted"]], ignore_index=True)
    return d, results(w, d, sw, copies(ts, d, lines, kind), len(ts))
