"""Post hoc B checks using saved joint outcomes only. Run with python -m itibar.climb.posthoc_v2."""

import json
import random
from collections import defaultdict

from itibar.climb.bakeoff import SAVE, read, write
from itibar.climb.measure_v2 import order
from itibar.climb.study_a import frame, universe
from itibar.climb.study_b import timing


def recover(keys, dates):
    """Reverse pack_v2.pilot's randomization, checking the control at every step."""
    rng = random.Random(20261213)
    versions = sorted(dates)
    for key in keys:
        seen = [h["v"] for h in key["candidates"]]
        used = set(seen) - {key["control"]}
        assert len(used) == 15 and len(seen) == 16
        while True:
            control = rng.choice(versions)
            if control not in used and dates[control][2] == key["up"]:
                break
        ranks = list(range(1, 17))
        rng.shuffle(ranks)
        assert seen[ranks.index(16)] == control == key["control"]
        yield {v: rank for v, rank in zip(seen, ranks, strict=True) if rank < 16}


def shares(items):
    weights = defaultdict(float)
    for level, weight in items:
        weights[level] += weight
    total = sum(weights.values())
    return dict(n=len(items), **{k: weights[k] / total for k in ("C", "S", "both")})


def analyse():
    rows = read(SAVE / "b-sealed-results.jsonl")
    keys = read(SAVE / "b-sealed-keys.jsonl")
    c = frame()
    dates = universe(c)
    levels = dict(c.sql("select v,lv from corpus where lv!='P'").fetchall())
    pairs, ledger = [], []
    matches, units, domains = defaultdict(list), defaultdict(list), defaultdict(list)
    for i, (r, key, ranks) in enumerate(
        zip(rows, keys, recover(keys, dates), strict=True)
    ):
        assert r["id"] == key["id"] == i + 1 and r["v"] == key["base"]
        assert r["up"] == key["up"] != dates[r["v"]][2]
        up = r["up"]
        direction = "up" if up else "down"
        domains[direction].append(i)
        legal = r["law"] is True if up else r["stratum"] == "legal"
        if legal:
            domains[direction + "_legal"].append(i)
        hits = {
            h["v"]: {"1": "ruling", "2": "text"}[k]
            for k, group in r["hits"].items()
            for h in group
        }
        assert bool(hits) == (r["joint"] != "no")
        if not hits:
            pairs.append(set())
            continue
        best = min(hits, key=ranks.__getitem__)
        pairs.append({r["v"], best})
        weight = r["N"] / r["n"]
        for v in sorted(hits, key=ranks.__getitem__):
            assert dates[v][2] == up
            ledger.append(
                {
                    "id": r["id"],
                    "base": r["v"],
                    "up": up,
                    "twin": v,
                    "rank": ranks[v],
                    "selected": v == best,
                    "match": hits[v],
                    "stratum": r["stratum"],
                    "weight": weight,
                    "stopped_level": levels[r["v"] if up else v],
                    "base_year": dates[r["v"]][1],
                    "twin_year": dates[v][1],
                }
            )
        if up:
            continue
        for group in ("all", r["stratum"]):
            for v, kind in hits.items():
                for label in ("any", kind):
                    matches[group + "_" + label].append((levels[v], weight))
            # One vote per B1 unit, only at its strongest agreed category.
            lv = {levels[v] for v in hits if hits[v] == r["joint"]}
            value = next(iter(lv)) if len(lv) == 1 else "both"
            for label in ("any", r["joint"]):
                units[group + "_" + label].append((value, weight))
    assert len(pairs) == 1100
    gaps = order(pairs, dates)
    result = {
        "matches": {k: shares(x) for k, x in matches.items()},
        "units": {k: shares(x) for k, x in units.items()},
        "timing": {
            k: timing([rows[i] for i in ids], gaps[:, ids])
            for k, ids in domains.items()
        },
    }
    write(SAVE / "b-posthoc-pairs.jsonl", ledger)
    (SAVE / "b-posthoc.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    analyse()
