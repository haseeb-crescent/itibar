"""Compare the two pinned local encoders only on reused in-scope development families."""

import hashlib
import json
import math

import numpy as np

from itibar.climb.bakeoff import OUT, SAVE
from itibar.climb.blind import DEST, read, write
from itibar.climb.encode_v2 import MODELS
from itibar.climb.search_v2 import Index


def cache(model, source):
    data = (OUT / source).read_bytes()
    target = (
        OUT
        / model
        / (
            source
            + "-"
            + hashlib.sha256(data + MODELS[model].encode()).hexdigest()[:16]
        )
    )
    n = data.count(b"\n")
    if int(target.with_suffix(".offset").read_text()) != n:
        raise ValueError(f"incomplete {target}")
    x = np.load(target.with_suffix(".npy"), mmap_mode="r")
    assert x.shape == (n, 1024)
    return x


def identity(r):
    return r["case"], r.get("dispute")


def plausible(side):
    return max(
        (
            1.0 if h["person"] else h["cos"] if "meaning" in h["methods"] else -1
            for h in side
        ),
        default=-1,
    )


def compare():
    idx = Index()
    gold = {
        identity(r): r
        for f in ("gold", "gold_reserve")
        for r in read(DEST / (f + ".jsonl"))
    }
    rows = read(OUT / "dev.jsonl")
    tested = [i for i, r in enumerate(rows) if identity(r) in gold]
    results = []
    for model, sha in MODELS.items():
        corpus = cache(model, "corpus").astype("float32")
        queries = cache(model, "dev")[tested].astype("float32")
        scores = queries @ corpus.T
        del corpus
        receipts = []
        for j, i in enumerate(tested):
            r = rows[i]
            ref = gold[identity(r)]
            sem = scores[j] if r["query"] else np.zeros(len(idx.v))
            hits = {
                k: idx.search(r, sem, k == "raised", cap)
                for k, cap in (("raised", 5), ("stopped", 15))
            }
            matched = {
                k: sorted({h["v"] for h in side}.intersection(ref[k]))
                for k, side in hits.items()
            }
            receipts.append(
                dict(
                    case=r["case"],
                    dispute=r["dispute"],
                    id=ref["id"],
                    hits=matched,
                    limit=min(map(plausible, hits.values())),
                    **hits,
                )
            )
        write(SAVE / ("recall-" + model.split("/")[-1] + ".jsonl"), receipts)
        limits = sorted((x["limit"] for x in receipts), reverse=True)
        floor = limits[math.ceil(0.95 * len(limits)) - 1]
        results.append(
            dict(
                model=model,
                revision=sha,
                n=len(receipts),
                both=sum(all(x["hits"].values()) for x in receipts),
                witnesses=sum(len(v) for x in receipts for v in x["hits"].values()),
                total=sum(
                    len(gold[identity(rows[i])][k])
                    for i in tested
                    for k in ("raised", "stopped")
                ),
                floor=floor,
                retained=sum(v >= floor for v in limits),
            )
        )
    results.sort(key=lambda x: (-x["both"], -x["witnesses"]))
    (SAVE / "retrieval.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    compare()
