"""Single-query agreement, weighted prevalence and conditional timing controls."""

from collections import Counter, defaultdict
from itertools import combinations

import numpy as np

from itibar.climb.controls import SEED


def twins(packet, left, right):
    """Compare labels before taking the union over candidates. Hide controls from outcomes."""
    labels = ("no", "ruling", "text")
    joint = either = control = 0
    histories = defaultdict(list)
    for j, h in enumerate(packet["candidates"], 1):

        def vote(r, j=j):
            m = r.get("matches")
            v = m.get(str(j)) if isinstance(m, dict) else None
            return labels.index(v) if v in labels else 0

        a, b = vote(left), vote(right)
        agreed = a if a == b else 0
        if h["v"] == packet["control"]:
            control = agreed
            continue
        joint = max(joint, agreed)
        either = max(either, a, b)
        if agreed:
            histories[agreed].append(h)
    return dict(
        joint=labels[joint],
        either=labels[either],
        control=labels[control],
        hits=histories,
    )


def capture(rows):
    """Use disjoint candidate histories for counts and positive queries for estimation."""
    methods = ("meaning", "words", "people")
    histories = Counter(
        {"+".join(s): 0 for k in (1, 2, 3) for s in combinations(methods, k)}
    )
    lists = {m: set() for m in methods}
    for i, r in enumerate(rows):
        for hits in r["hits"].values():
            for hit in hits:
                histories["+".join(m for m in methods if m in hit["methods"])] += 1
                for m in hit["methods"]:
                    lists[m].add(i)
    found = len(set.union(*lists.values()))
    estimates = {}
    for a, b in combinations(methods, 2):
        overlap = len(lists[a] & lists[b])
        count = (1 + len(lists[a])) * (1 + len(lists[b])) / (1 + overlap) - 1
        estimates[a + "+" + b] = min(len(rows), max(found, count)) if overlap else None
    return dict(n=len(rows), found=found, patterns=dict(histories), estimates=estimates)


def prevalence(strata):
    """Input is a list of (population size, list of query results)."""
    denominator = sum(N for N, _ in strata)
    values = np.zeros(5)
    reps = np.zeros((1999, 5))
    rng = np.random.default_rng(20261213)
    ranges = np.zeros(2)
    details = []
    for N, rows in strata:
        n = len(rows)
        x = np.array(
            [
                [r["joint"] == k for k in ("text", "ruling", "no")]
                + [r["either"] != "no", r["control"] != "no"]
                for r in rows
            ]
        )
        values += N * x.mean(axis=0)
        reps += N * x[rng.integers(n, size=(1999, n))].mean(axis=1)
        result = capture(rows)
        details.append(result)
        estimates = [v for v in result["estimates"].values() if v is not None]
        if estimates:
            ranges += N * np.array([min(estimates), max(estimates)]) / n
        else:
            ranges[:] = np.nan
    return dict(
        rates=(values / denominator).tolist(),
        intervals=np.quantile(reps / denominator, [0.025, 0.975], axis=0).T.tolist(),
        estimated=(ranges / denominator).tolist()
        if np.isfinite(ranges).all()
        else None,
        details=details,
    )


def order(sets, universe, draws=999):
    """One assignment per unique version. Draw only the relevant positions of each book permutation."""
    groups = defaultdict(list)
    for v, (book, year, p) in universe.items():
        if year is not None:
            groups[book].append((v, year, p))
    ids = sorted(set().union(*sets))
    lookup = {v: i for i, v in enumerate(ids)}
    n = len(ids)
    rng = np.random.default_rng(SEED)
    years = np.full(n, 10000)
    levels = np.zeros((draws + 1, n), bool)
    for book in sorted(groups):
        pool = groups[book]
        hits = [(lookup[v], y, p) for v, y, p in sorted(pool) if v in lookup]
        if not hits:
            continue
        total = sum(int(p) for _, _, p in pool)
        remaining = np.full(draws, total)
        for j, (idx, y, p) in enumerate(hits):
            years[idx] = y
            levels[0, idx] = p
            take = rng.random(draws) < remaining / (len(pool) - j)
            levels[1:, idx] = take
            remaining -= take
    gaps = np.full((draws + 1, len(sets)), np.nan)
    for j, members in enumerate(sets):
        if not members:
            continue
        cols = [lookup[v] for v in members]
        p = levels[:, cols]
        a = np.where(p, years[cols], 10000).min(axis=1)
        b = np.where(~p, years[cols], 10000).min(axis=1)
        seen = (a < 10000) & (b < 10000)
        gaps[seen, j] = a[seen] - b[seen]
    return gaps
