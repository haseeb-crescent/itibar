"""Question 4: what the borrowing measure (D220, `itibar.cases.borrow`) says where the answer is known.

*Fellow pupils.* Two compilers whose books both survive and who both have a saying straight from one teacher. Neither
needed the other's book. Each one's version is scored as if he might have taken it from the other.

*Real borrowings.* Later versions told from an author whose book has the saying from the same teacher. One student's
line at a time is given a false chain that leaves the author out, as if the student had heard the teacher himself.
Those words did come through the author, so the measure ought to notice."""

from __future__ import annotations

import dataclasses
import multiprocessing as mp
from collections import defaultdict

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import stats as T
from itibar.answer_key.base import World, authors, cfg, transmitters
from itibar.cases import borrow
from itibar.wording import core

COLS = ["kind", "saying", "hub", "teacher", "other", "version_id", "D_hub", "n_hub", "n_other", "node_versions",
        "best_is_hub", "by_transmitter", "gap", "knew"]


def knew(w: World) -> set[tuple[int, int]]:
    """(student, teacher) pairs that occur anywhere in the corpus."""
    return {(a, b) for v in w.rawis.values() for a, b in zip(v, v[1:])}


def tasks(w: World, sep: pd.DataFrame) -> dict[str, dict]:
    """saying -> what to score there."""
    links = knew(w)
    out = defaultdict(lambda: {"pupils": set(), "real": set()})
    for r in sep[["saying", "teacher", "a", "b", "gap"]].drop_duplicates().itertuples(index=False):
        k = (int(r.a), int(r.b)) in links or (int(r.b), int(r.a)) in links
        for x, y in ((r.a, r.b), (r.b, r.a)):
            out[r.saying]["pupils"].add((int(x), int(y), int(r.teacher), None if pd.isna(r.gap) else int(r.gap), k))
    for name, rid in authors("whole").items():
        for q, ts in w.author_index(rid).teachers.items():
            if w.inside(q):
                for t in ts:
                    out[q]["real"].add((rid, t))
    return {q: {k: sorted(v, key=str) for k, v in x.items()} for q, x in out.items()}


CTX: dict = {}


def items_for(q: str, hub: int) -> list[borrow.Item]:
    """The saying's versions as the measure would have them if this author's book had been a man's teaching and no book.

    The measure leaves out later copies of a surviving book. Here the hub's book is the thing being tested, so what was
    told from him stays in, as it does for any hub without a book; copies of everyone else's books stay out. Paths stop
    at the compiler's teacher. The compiler is put back, because here he is the man in question."""
    if q not in CTX["items"]:
        CTX["items"] = {q: borrow.items_of(q)}
    out = []
    for it in CTX["items"][q]:
        of = CTX["copy_of"].get(it.vid)
        if of is not None and CTX["compiler_of"].get(of) != hub:
            continue
        c = CTX["compiler_of"].get(it.vid)
        out.append(dataclasses.replace(it, path=it.path + (c,)) if c is not None and c not in it.path else it)
    return out


def score(q: str, task: dict) -> list[tuple]:
    rows, by_hub = [], defaultdict(lambda: {"pupils": [], "real": []})
    for hub, *rest in task["pupils"]:
        by_hub[hub]["pupils"].append(rest)
    for hub, t in task["real"]:
        by_hub[hub]["real"].append(t)

    def add(kind, res, hub, t, other, handed=False, gap=None, k=None):
        for r in res:
            rows.append((kind, q, hub, t, other, r["version_id"], r["D_hub"], r["n_hub"], r["n_other"],
                         r.get("node_versions"), r.get("best_is_hub"), handed, gap, k))
    for hub, job in sorted(by_hub.items()):
        items = items_for(q, hub)
        if len(items) < 2 or not any(hub in it.path for it in items):
            continue
        cl = borrow.Cluster(q, items) if job["pupils"] else None
        for other, t, gap, k in job["pupils"]:
            # his own book's version, straight from the shared teacher
            tg = [i for i, it in enumerate(items) if it.path[-1] == other and len(it.path) > 2 and it.path[-2] == t]
            if tg:
                add("fellow_pupil", cl.score(tg, frozenset([hub])), hub, t, other, gap=gap, k=k)
        for t in job["real"]:
            by = defaultdict(list)
            for i, it in enumerate(items):
                if hub in it.path[:-1] and it.path[it.path.index(hub) - 1] == t:
                    by[it.path[it.path.index(hub) + 1]].append(i)
            for s, ix in sorted(by.items()):
                moved = set(ix)
                new = [dataclasses.replace(it, path=tuple(x for x in it.path if x != hub)) if i in moved else it
                       for i, it in enumerate(items)]
                if any(hub in it.path for it in new):
                    add("real_borrowing", borrow.Cluster(q, new).score(ix, frozenset([hub])), hub, t, s,
                        s in CTX["handed"][hub])
    return rows


def _work(batch):
    return [r for q, t in batch for r in score(q, t)]


def prepare(w: World) -> None:
    rows = w.con.execute("SELECT version_id, book_id, copy_of FROM read_parquet(?)",
                         [str(paths.OUT_DIR / "texts.parquet")]).fetchall()
    CTX.update(items={}, compiler_of={int(v): w.compiler[int(b)] for v, b, _ in rows if int(b) in w.compiler},
               copy_of={int(v): int(c) for v, _, c in rows if c is not None},
               handed={r: transmitters(n) for n, r in authors("whole").items()})


def _spread(work, batches: list, workers: int) -> list:
    if workers > 1:
        with mp.get_context("fork").Pool(workers) as p:
            parts = p.map(work, batches, chunksize=1)
    else:
        parts = [work(b) for b in batches]
    return [r for p in parts for r in p]


def _routes(batch) -> list[tuple]:
    rows = []
    for q, hub, teacher, name, pupils in batch:
        items = items_for(q, hub)
        tg = [i for i, it in enumerate(items) if hub not in it.path and teacher in it.path[:-1]
              and (pupils is None or it.path[it.path.index(teacher) + 1] in pupils)]
        if len(items) > 1 and tg and any(hub in it.path for it in items):
            for r in borrow.Cluster(q, items).score(tg, frozenset([hub])):
                path = items[r["item"]].path
                rows.append((name, q, path[path.index(teacher) + 1], r["version_id"], r["D_hub"], r["n_hub"], path))
    return rows


def routes(w: World, jobs: list[tuple], workers: int = 2) -> pd.DataFrame:
    """The measure for the versions told from `teacher` by other students of his, as if they might have been taken from
    `hub`. A job: (saying, hub, teacher, name, the students or None for all)."""
    prepare(w)
    out = _spread(_routes, [jobs[i::40] for i in range(40) if jobs[i::40]], workers)
    d = pd.DataFrame(out, columns=["of", "saying", "pupil", "version_id", "D_hub", "n_hub", "path"])
    return d.sort_values(["of", "saying", "pupil", "version_id"], kind="stable").drop_duplicates(
        ["of", "saying", "version_id"]).reset_index(drop=True)


def run(w: World, sep: pd.DataFrame, workers: int = 2) -> pd.DataFrame:
    prepare(w)
    ts = sorted(tasks(w, sep).items(), key=lambda x: (-len(w.by_saying[x[0]]), x[0]))
    batches = [ts[i::40] for i in range(40) if ts[i::40]]
    d = pd.DataFrame(_spread(_work, batches, workers), columns=COLS)
    return d.sort_values(COLS[:6], kind="stable").drop_duplicates(COLS[:6]).reset_index(drop=True)


def load() -> None:
    """The measure's inputs, with copies of books kept (`items_for` drops the ones that do not belong)."""
    inputs = borrow.load(network=False)
    core._init(inputs, core.default_opts(copies=True))


def results(d: pd.DataFrame) -> dict:
    cut = borrow.m3()
    d = d.assign(scored=d["D_hub"].notna(), flagged=d["D_hub"].ge(cut), evidence=d["D_hub"].fillna(0).ne(0))
    s = d[d["scored"]]
    p, r = s[s["kind"].eq("fellow_pupil")], s[s["kind"].eq("real_borrowing")]
    close = p[p["gap"].le(int(cfg()["fellow_pupil_years"]))]
    strangers = close[~close["knew"].astype(bool)]
    both = set(zip(close["saying"], close["hub"])) & set(zip(r["saying"], r["hub"]))
    inb = lambda x: x[[k in both for k in zip(x["saying"], x["hub"])]]  # noqa: E731
    sets = {"fellow_pupils": close, "fellow_pupils_who_never_met_in_a_chain": strangers, "fellow_pupils_any_gap": p,
            "real_borrowings": r, "real_through_transmitters": r[r["by_transmitter"]],
            "real_not_through_transmitters": r[~r["by_transmitter"].astype(bool)],
            "fellow_pupils_same_sayings": inb(close), "real_same_sayings": inb(r)}
    out = {"cut": cut, "flagged": {k: T.rate(x, "flagged") for k, x in sets.items()},
           "flagged_where_any_evidence": {k: T.rate(x[x["evidence"]], "flagged") for k, x in sets.items()},
           "no_reading": {k: round(float(1 - x["scored"].mean()), 4) for k, x in d.groupby("kind")},
           "ratio": {"all": T.difference(r, close, "flagged", ratio=True),
                     "strangers": T.difference(r, strangers, "flagged", ratio=True),
                     "same_sayings": T.difference(inb(r), inb(close), "flagged", ratio=True)},
           "by_versions": {}}
    for k, lo, hi in (("up to 5", 0, 5), ("6-20", 6, 20), ("21+", 21, 10 ** 9)):
        out["by_versions"][k] = {n: T.rate(x[x["node_versions"].between(lo, hi)], "flagged")
                                 for n, x in (("fellow_pupils", close), ("real_borrowings", r))}
    out["by_hub_versions"] = {k: {n: T.rate(x[x["n_hub"].between(lo, hi)], "flagged")
                                  for n, x in (("fellow_pupils", close), ("real_borrowings", r))}
                              for k, lo, hi in (("1-2", 1, 2), ("3-9", 3, 9), ("10+", 10, 10 ** 9))}
    out["pairs"] = [{"hub": int(h), "other": int(o), **T.rate(x, "flagged", draws=300)}
                    for (h, o), x in close.groupby(["hub", "other"]) if len(x) >= 25]
    grid = [float(x) for x in np.quantile(s["D_hub"], np.linspace(0.05, 0.99, 25))]
    out["auc"] = auc(r["D_hub"].to_numpy(), close["D_hub"].to_numpy())
    out["other_cuts"] = [{"cut": round(c, 3), "fellow_pupils": round(float((close["D_hub"] >= c).mean()), 4),
                          "real": round(float((r["D_hub"] >= c).mean()), 4)} for c in sorted(set(grid)) if c > 0]
    return out


def auc(x: np.ndarray, y: np.ndarray) -> float | None:
    """How often a real borrowing scores higher than a fellow pupil's version, ties halved."""
    if not len(x) or not len(y):
        return None
    y = np.sort(y)
    return round(float((np.searchsorted(y, x, "left") + np.searchsorted(y, x, "right")).mean() / 2 / len(y)), 4)
