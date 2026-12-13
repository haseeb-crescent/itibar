"""Development negative controls only. No held-out switch."""

import functools
import json
import operator
import random
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

from itibar.climb.ledger import ROOT, common

SEED = 20261208


def order(families, years, levels, n):
    """A three-level family has the same weight as a two-level family."""
    first = np.full(n * 3, 10000, dtype=np.int32)
    np.minimum.at(first, families * 3 + levels, years)
    first = first.reshape(-1, 3)
    later = np.zeros(n)
    pairs = np.zeros(n)
    for i, j in combinations(range(3), 2):
        seen = (first[:, i] < 10000) & (first[:, j] < 10000)
        pairs += seen
        later += seen & (first[:, i] > first[:, j])
    return np.divide(later, pairs, out=np.full(n, np.nan), where=pairs > 0)


def book_control(df, draws=999):
    df = df.loc[~df.is_copy & df.year.notna()].sort_values(["book_id", "version_id"])
    mask = df.family.duplicated(keep=False).to_numpy()
    f, unique = pd.factorize(df.family[mask])
    y = df.year[mask].to_numpy(int)
    lv = df.lvl.map({"P": 0, "C": 1, "S": 2}).to_numpy(np.int8)
    pools = [lv[idx].copy() for idx in df.groupby("book_id").indices.values()]
    rng = np.random.default_rng(SEED)
    samples = []
    for _ in range(draws + 1):
        for pool in pools:
            rng.shuffle(pool)
        shuffled = np.concatenate(pools)[mask]
        samples.append(float(np.nanmean(order(f, y, shuffled, len(unique)))))
    expected = float(np.mean(samples[1:]))
    return {
        "pseudo_observed": samples[0],
        "placebo": expected,
        "excess": samples[0] - expected,
        "pass": bool(abs(samples[0] - expected) <= 0.05),
        "null_interval": np.quantile(samples[1:], [0.025, 0.975]).tolist(),
    }


def chain_control(multi, routes, draws=999):
    # Move a level's complete bundle together. Keep exactly the same version counts.
    mix = (
        multi.loc[~multi.is_copy]
        .groupby(["family", "lvl"])
        .size()
        .unstack(fill_value=0)
    )
    data = defaultdict(lambda: defaultdict(list))
    for r in routes.to_dict("records"):
        r["path"] = list(r["path"]) if r["path"] is not None else []
        if len(r["path"]) > 1 and all(pd.notna(x) for x in r["path"]):
            data[r["family"]][r["lvl"]].append(r)
    bins = defaultdict(list)
    for family, counts in mix.iterrows():
        if "P" in data[family] and set(data[family]) == set(counts[counts > 0].index):
            bins[tuple(counts)].append(data[family])
    bins = [items for items in bins.values() if len(items) > 1]
    n = sum(map(len, bins))
    if n < 30:
        return {"eligible": n, "pass": None}
    rng = random.Random(SEED)
    shares, tops = [], []
    for _ in range(draws + 1):
        who = Counter()
        for items in bins:
            lower = [{k: v for k, v in x.items() if k != "P"} for x in items]
            rng.shuffle(lower)
            for x, y in zip(items, lower):
                pivot = common(x["P"], functools.reduce(operator.iadd, y.values(), []))
                if pivot is not None:
                    who[pivot] += 1
        shares.append(sum(who.values()) / n)
        tops.append(
            sum(v for _, v in who.most_common(20)) / sum(who.values()) if who else 0
        )
    return {
        "eligible": n,
        "pseudo_shared": shares[0],
        "null_shared": float(np.mean(shares[1:])),
        "pseudo_top20": tops[0],
        "null_top20": float(np.mean(tops[1:])),
        "pass": not bool(
            shares[0] > 0.5 and tops[0] >= 0.4 and tops[0] - np.mean(tops[1:]) >= 0.1
        ),
    }


def run():
    dest = ROOT / "tests"
    dest.mkdir(exist_ok=True)
    for d in sorted((ROOT / "development").glob("0.*")):
        df = pd.read_parquet(d / "members.parquet")
        multi = pd.read_parquet(d / "multi.parquet")
        routes = pd.read_parquet(d / "routes.parquet")
        result = {"t1": book_control(df), "t2": chain_control(multi, routes)}
        (dest / f"controls-{d.name}.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )
        print(d.name, result)


if __name__ == "__main__":
    run()
