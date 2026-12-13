"""Build blind development packets, retaining ordered IDs and method histories separately."""

import json
import random
from collections import defaultdict

import numpy as np

from itibar.climb.bakeoff import OUT, SAVE, digest
from itibar.climb.blind import DEST, read, write
from itibar.climb.search_v2 import Index, connection
from itibar.climb.tune_v2 import cache, identity, plausible


def inputs(idx, rows, model, source):
    vectors = cache(model, "corpus").astype("float32")
    query = cache(model, source).astype("float32") if source else None
    for i in range(0, len(rows), 16):
        part = rows[i : i + 16]
        q = (
            query[i : i + 16]
            if source
            else vectors[np.searchsorted(idx.v, [r["v"] for r in part])]
        )
        scores = q @ vectors.T
        yield from zip(part, scores, strict=True)


def cases(idx, model, floor, tag="dev"):
    rows = read(OUT / f"{tag}.jsonl")
    seen = {identity(x) for x in read(DEST / "source_keys.jsonl")}
    for i, (r, scores) in enumerate(inputs(idx, rows, model, tag), 1):
        if identity(r) in seen:
            continue
        if not r["query"]:
            scores.fill(0)
        sides = {
            k: idx.search(r, scores, k == "raised", cap)
            for k, cap in (("raised", 5), ("stopped", 15))
        }
        send = all(plausible(h) >= floor for h in sides.values())
        yield dict(id=i, case=r["case"], dispute=r["dispute"], send=send, **sides)


def pilot(idx, model, sample="pilot"):
    rng = random.Random(20261213)
    rows = read(SAVE / f"{sample}.jsonl")
    pos = {r["v"]: int(np.searchsorted(idx.v, r["v"])) for r in rows}
    people = defaultdict(list)
    for p, hits in idx.people.items():
        for i in np.intersect1d(hits, list(pos.values()), assume_unique=True):
            people[i].append(p)
    texts = (OUT / "corpus").read_text().splitlines()
    for n, (r, sem) in enumerate(inputs(idx, rows, model, None), 1):
        i = pos[r["v"]]
        up = not bool(idx.raised[i])
        hits = idx.search(
            dict(query=texts[i], pivot=people[i], carrier=[]), sem, up, 15, False
        )
        used = {h["v"] for h in hits}
        while True:
            control = int(rng.choice(idx.v))
            if (
                control not in used
                and idx.raised[np.searchsorted(idx.v, control)] == up
            ):
                break
        hits.append(dict(v=control, methods=[]))
        rng.shuffle(hits)
        yield dict(id=n, base=r["v"], up=up, candidates=hits, control=control)


def packets(task, keys):
    c = connection()
    a = task.startswith("a")
    versions = set()
    if a:
        source = dict(
            c.sql("select case_id,text from cases where labelset='final'").fetchall()
        )
        disputes = {
            (r["case_id"], d["id"]): dict(
                pivot=d["pivot"],
                branches=[
                    {k: v[k] for k in ("carriers", "route", "wording")}
                    for v in d["versions"]
                ],
            )
            for f in sorted((DEST.parents[1] / "ilal/final").glob("*.jsonl"))
            for r in read(f)
            for d in r["disputes"]
        }
    for r in keys:
        if not a:
            versions.add(r["base"])
        for side in ("raised", "stopped") if a else ("candidates",):
            versions.update(h["v"] for h in r[side])
    texts = {
        v: dict(record=t, excerpt=x)
        for v, t, x in c.execute(
            "select version_id,nass,raw from texts join h on hadith_id=id where version_id in (select unnest(?))",
            [sorted(versions)],
        ).fetchall()
    }
    rng = random.Random(20261213)
    for r in keys:
        if a:
            if not r["send"]:
                continue
            packet = dict(
                id=r["id"], source=source[r["case"]], target=disputes.get(identity(r))
            )
            for side in ("raised", "stopped"):
                ids = [h["v"] for h in r[side]]
                rng.shuffle(ids)
                packet[side] = {str(v): texts[v] for v in ids}
            yield packet
        else:
            yield dict(
                id=r["id"],
                base=texts[r["base"]],
                base_level="stopped" if r["up"] else "Prophetic",
                candidates={
                    str(i): texts[h["v"]] for i, h in enumerate(r["candidates"], 1)
                },
            )


def export(task, records):
    rows = list(records)
    write(SAVE / (task + "-keys.jsonl"), rows)
    packets_out = list(packets(task, rows))
    write(OUT / (task + ".jsonl"), packets_out)
    write(
        SAVE / (task + "-manifest.jsonl"),
        [
            dict(id=p["id"], sha256=digest(json.dumps(p, ensure_ascii=False)))
            for p in packets_out
        ],
    )


if __name__ == "__main__":
    settings = json.loads((SAVE / "retrieval.json").read_text())[0]
    idx = Index()
    export("b-pilot", pilot(idx, settings["model"]))
    export("a-dev", cases(idx, settings["model"], settings["floor"]))
