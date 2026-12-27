"""Things nobody asked about. None of this was predicted, and nothing here is scored: it was looked at after the rest was known.

1. Did a teacher tell a report differently as he aged? His students are split by when they died, and each half is rebuilt.
2. Did he tell it differently away from home? The same, with students of his own city against the others.
3. Which students keep a teacher's text, and which blur it?
4. Which two teachers have most sayings in common, when neither taught the other?"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import stats as T
from itibar.answer_key.base import World
from itibar.answer_key.words import likeness
from itibar.lost_teachers import texts, trial
from itibar.lost_teachers.base import Lines, Told
from itibar.lost_teachers.shelves import places

DEALS = 6           # random splits set beside each real one
LEAST = 2           # students on each side


def _split(batch) -> list[tuple]:
    lines, told = trial.CTX["lines"], trial.CTX["told"]
    out = []
    for what, m, q, a, b in batch:
        by = told[m].without(q, frozenset())
        ps = [p for p in (*a, *b) if p in by]

        def alike(xs, ys):
            # a version that stands for students on both sides belongs to neither
            u, v = (told[m].without(q, frozenset(ps) - set(z)) for z in (xs, ys))
            u, v = ({p: vs for p, vs in z.items() if p in set(k)} for z, k in ((u, xs), (v, ys)))
            if len(u) < LEAST or len(v) < LEAST:
                return None
            return likeness(texts.rebuild(lines, m, u).words, texts.rebuild(lines, m, v).words)
        real = alike(a, b)
        if real is None:
            continue
        rng, luck = np.random.default_rng([m, len(q), len(ps)]), []
        for _ in range(DEALS):
            z = [ps[i] for i in rng.permutation(len(ps))]
            luck.append(alike(z[:len(a)], z[len(a):]))
        luck = [x for x in luck if x is not None]
        if luck:
            out.append((what, m, q, len(ps), real, float(np.mean(luck))))
    return out


def splits(w: World, lines: Lines, told: dict[int, Told], men, workers: int = 3, most: int = 250) -> pd.DataFrame:
    """Two halves of a teacher's students, rebuilt apart: by when they died, and by where they lived. `luck`: the same number of
    students on each side, dealt at random. A gap below nought means that the split matters."""
    r = w.con.execute("SELECT id, iqama FROM rawis").df().set_index("id")["iqama"].to_dict()
    death, jobs = w.corpus.narrators.death, []
    home = {}

    def town(p):
        if p not in home:
            home[p] = frozenset(places(r.get(p))) - {"elsewhere"}
        return home[p]
    for m in men:
        mine = {"age": [], "city": []}
        for q, by in sorted(told[m].by.items()):
            known = sorted((int(death[p]), p) for p in by if p > 0 and int(death[p]) > 0)
            if len(known) >= 2 * LEAST:
                k = len(known) // 2
                mine["age"].append(("age", m, q, tuple(p for _, p in known[:k]), tuple(p for _, p in known[-k:])))
            a = tuple(sorted(p for p in by if p > 0 and town(p) & town(m)))
            b = tuple(sorted(p for p in by if p > 0 and town(p) and not town(p) & town(m)))
            if len(a) >= LEAST and len(b) >= LEAST:
                mine["city"].append(("city", m, q, a, b))
        for xs in mine.values():
            rng = np.random.default_rng([m, len(xs)])
            jobs += xs if len(xs) <= most else [xs[i] for i in sorted(rng.choice(len(xs), most, replace=False))]
    trial.CTX.update(lines=lines, told=told)
    d = pd.DataFrame(trial.spread(_split, jobs, workers), columns=["split", "man", "saying", "students", "apart", "luck"])
    return d.assign(gap=d["apart"] - d["luck"])


def split_results(d: pd.DataFrame, least: int = 40) -> dict:
    out = {}
    for what, x in d.groupby("split"):
        men = {int(m): T.rate(z, "gap") for m, z in x.groupby("man") if len(z) >= least}
        # with so many men tried, some stand out by luck: these are the ones whose interval is clear of nought at one in a thousand
        wide = {}
        for m, z in x.groupby("man"):
            if len(z) >= least:
                g = z["gap"].to_numpy()
                wide[int(m)] = float(g.mean() / (g.std(ddof=1) / np.sqrt(len(g)) + 1e-9))
        out[what] = {"all": T.rate(x, "gap"), "apart": T.rate(x, "apart"), "luck": T.rate(x, "luck"), "tried": len(men),
                     "men": [{"man": m, **men[m], "z": round(wide[m], 2)} for m in sorted(men, key=lambda k: wide[k]) if abs(wide[m]) > 3.3]}
    return out


def keepers(hid: pd.DataFrame, least: int = 100, show: int = 12) -> dict:
    """How near a student's version comes to the text rebuilt from the others, less what is usual for that saying."""
    k = hid[hid["left"].ge(2) & hid["hidden"].gt(0)]
    k = k.assign(kept=k["likeness"] - k.groupby(["man", "saying"])["likeness"].transform("mean"))
    g = k.groupby("hidden").agg(kept=("kept", "mean"), n=("kept", "size"), teachers=("man", "nunique"), level=("level", "first"),
                                only=("only_hidden", "mean")).query("n >= @least").sort_values("kept")
    rows = [{"man": int(m), "kept": round(float(r.kept), 4), "n": int(r.n), "teachers": int(r.teachers), "level": int(r.level)}
            for m, r in g.iterrows()]
    return {"students": len(g), "steady": rows[::-1][:show], "loose": rows[:show],
            "by_level": {int(a): {"students": len(x), "kept": round(float(x["kept"].mean()), 4)} for a, x in g.groupby("level")},
            "rank_correlation": round(float(g["kept"].corr(-g["level"], method="spearman")), 3)}


def shared(w: World, told: dict[int, Told], men, least: int = 100, show: int = 12) -> list[dict]:
    """Pairs of teachers, neither in the other's chains, by the share of the smaller collection that the other has too."""
    links = {(a, b) for v in w.rawis.values() for i, a in enumerate(v) for b in v[i + 1:]}
    has = {m: {q for q, by in told[m].by.items() if len(by) > 1} for m in men}
    source = defaultdict(set)
    rows = []
    for a, b in combinations([m for m in men if len(has[m]) >= least], 2):
        if (a, b) in links or (b, a) in links:
            continue
        both = has[a] & has[b]
        rows.append((len(both) / min(len(has[a]), len(has[b])), len(both), a, b))
    for share, n, a, b in sorted(rows, reverse=True)[:show]:
        common = defaultdict(int)
        for q in has[a] & has[b]:
            behind = [{x for vs in told[m].by[q].values() for v in vs for x in told[m].names[v]} for m in (a, b)]
            for x in behind[0] & behind[1]:
                common[x] += 1
        top = max(common.items(), key=lambda z: (z[1], -z[0]), default=(0, 0))
        source[(a, b)] = {"a": a, "b": b, "share": round(share, 4), "sayings": n, "of": min(len(has[a]), len(has[b])),
                          "through": top[0], "through_n": top[1]}
    return list(source.values())


def unmentioned(texts: pd.DataFrame, show: int = 8) -> dict:
    """Sayings that three or more students have from a teacher, on a theme no critic of ours discusses: no case of the books
    on hidden faults, and no remark in the collections that a chain stands alone, is odd or is mistaken."""
    seen = pd.read_parquet(paths.OUT_DIR / "ilal" / "links.parquet", columns=["group_id"])["group_id"].dropna().tolist()
    for f in ("tafarrud", "gharib", "words", "attribution"):
        seen += pd.read_parquet(paths.OUT_DIR / "critics" / f"{f}.parquet", columns=["group_id"])["group_id"].dropna().tolist()
    seen = {int(g) for g in seen}
    d = texts[texts["students"].ge(3)].assign(quiet=lambda x: ~x["theme"].isin(seen))
    six = d[d["students"].ge(6)]
    top = six[six["quiet"]].sort_values(["students", "saying"], ascending=[False, True]).head(show)
    share = lambda x: {"n": int(len(x)), "quiet": int(x["quiet"].sum()), "rate": round(float(x["quiet"].mean()), 4)}  # noqa: E731
    return {"three": share(d), "six": share(six), "legal": share(d[d["legal"]]), "other": share(d[~d["legal"]]),
            "most": [{"man": int(r.teacher), "saying": r.saying, "students": int(r.students), "words": int(r.words),
                      "text": " ".join(r.closest_text.split()[:22])} for r in top.itertuples()]}
