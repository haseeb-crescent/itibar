"""Independent B-up retrieval check for each agreed stopped A witness."""

import json
from collections import defaultdict

import numpy as np

from itibar.climb.bakeoff import OUT, SAVE
from itibar.climb.blind import read, write
from itibar.climb.pack_v2 import inputs
from itibar.climb.search_v2 import Index


def recall(tag):
    rows = [r for r in read(SAVE / f"a-{tag}-ledger.jsonl") if r["found"]]
    model = json.loads((SAVE / "retrieval.json").read_text())[0]["model"]
    idx = Index()
    todo = sorted({v for r in rows for v in r["stopped"] if v > 0})
    loc = {v: int(np.searchsorted(idx.v, v)) for v in todo}
    loc = {v: i for v, i in loc.items() if i < len(idx.v) and idx.v[i] == v}
    names = defaultdict(list)
    selected = set(loc.values())
    for p, positions in idx.people.items():
        for i in positions:
            if i in selected:
                names[i].append(p)
    texts = (OUT / "corpus").read_text().splitlines()
    by_v = {}
    for r, s in inputs(idx, [dict(v=v) for v in loc], model, None):
        i = loc[r["v"]]
        by_v[r["v"]] = [
            x["v"]
            for x in idx.search(
                dict(query=texts[i], pivot=names[i], carrier=[]), s, True, 15, False
            )
        ]
    checks = []
    for r in rows:
        for v in r["stopped"]:
            found = sorted(set(r["raised"]).intersection(by_v.get(v, [])))
            checks.append(
                dict(
                    case=r["case"],
                    dispute=r["dispute"],
                    stopped=v,
                    searchable=v in by_v,
                    returned=by_v.get(v, []),
                    matched=found,
                )
            )
    write(SAVE / f"b-recall-{tag}.jsonl", checks)
    print(
        len(rows),
        len({(x["case"], x["dispute"]) for x in checks if x["matched"]}),
        len(checks),
        sum(x["searchable"] for x in checks),
        sum(bool(x["matched"]) for x in checks),
    )


if __name__ == "__main__":
    import sys

    recall(sys.argv[1])
