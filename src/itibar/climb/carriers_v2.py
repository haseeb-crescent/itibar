"""A3 uses named forms, independently of corpus retrieval."""

from collections import defaultdict
from itertools import product
from pathlib import Path

import numpy as np

from itibar.climb.bakeoff import SAVE
from itibar.climb.blind import read, write
from itibar.climb.sample_v2 import frame
from itibar.climb.tune_v2 import identity


def carriers(half):
    c = frame()
    names = defaultdict(dict)
    for (
        case,
        d,
        v,
        p,
        grade,
    ) in c.sql("""select case_id,dispute,version,rawi_id,rank_no from names join people on id=rawi_id
    where labelset='final' and role='carrier' and confidence='high' and rank_no between 1 and 12""").fetchall():
        names[case, d, v][p] = grade
    selected = {identity(r) for r in read(SAVE / "cases.jsonl") if r["half"] == half}
    for file in sorted(Path("labels/ilal/final").glob("*.jsonl")):
        for row in read(file):
            case = row["case_id"]
            disputes = {d["id"]: d for d in row["disputes"]}
            for d in dict.fromkeys(v["dispute"] for v in row["verdicts"]):
                if (case, d) not in selected:
                    continue
                verdicts = [
                    v
                    for v in row["verdicts"]
                    if v["dispute"] == d and "raf_waqf" in v["defects"]
                ]
                versions = disputes.get(d, {}).get("versions", [])
                forms = {v["id"]: set(v["form"]) for v in versions}
                raised = {k for k, f in forms.items() if "raised" in f}
                stopped = {
                    k
                    for k, f in forms.items()
                    if {"stopped_companion", "stopped_successor"} & f
                }
                kinds = {}
                grades = {}
                for side in ("preferred", "rejected"):
                    ids = {k for v in verdicts for k in v[side]}
                    kinds[side] = ids & raised
                    grades[side] = {
                        p: g
                        for k in ids & (raised | stopped)
                        for p, g in names[case, d, k].items()
                    }
                direction = [k for k, v in kinds.items() if v]
                shared = grades["preferred"].keys() & grades["rejected"].keys()
                for bundle in grades.values():
                    for p in shared:
                        del bundle[p]
                pairs = [
                    (a > b) - (a < b)
                    for a, b in product(
                        grades["rejected"].values(), grades["preferred"].values()
                    )
                ]
                yield dict(
                    case=case,
                    dispute=d,
                    critics=sorted({v["by"] for v in verdicts}),
                    verdict=direction[0] if len(direction) == 1 else "unresolved",
                    **grades,
                    G=sum(pairs) / len(pairs) if pairs else None,
                )


def interval(rows):
    groups = defaultdict(list)
    for r in rows:
        if r["G"] is not None:
            groups[r["case"]].append(r["G"])
    if not groups:
        return None
    totals = np.array([(sum(g), len(g)) for g in groups.values()])
    rng = np.random.default_rng(20261213)
    draws = totals[rng.integers(len(groups), size=(1999, len(groups)))].sum(axis=1)
    num, den = totals.sum(axis=0)
    return (
        int(den),
        num / den,
        np.quantile(draws[:, 0] / draws[:, 1], [0.025, 0.975]).tolist(),
    )


if __name__ == "__main__":
    rows = list(carriers("development"))
    assert len(rows) == 991
    write(SAVE / "carriers-dev.jsonl", rows)
    print(interval(rows))
