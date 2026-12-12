"""Multi-posting candidate frame and label-free nested complete linkage."""

import math
import struct
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import paths
from itibar.climb.blind import DEST, ROOT, read, write
from itibar.climb.census import development
from itibar.climb.packets import connection
from itibar.climb.pairs import level
from itibar.text.units import idf_table, items_of, words_of


def prepare():
    c = connection()
    levels = dict(c.sql("select id,code from records").fetchall())
    groups = []
    docs = []
    seq = {}
    for batch in pq.ParquetFile(paths.OUT_DIR / "texts.parquet").iter_batches(
        columns=["version_id", "hadith_id", "tok_cmp", "tok_seg"], batch_size=10000
    ):
        for v, h, t, s in zip(*batch.to_pydict().values()):
            w = words_of(t, s)
            lv = level(levels[h])
            if not w or not lv:
                continue
            groups.append(
                (v, h, lv, len(w), seq.setdefault(tuple(w), len(seq)), len(docs))
            )
            docs.append(items_of(w))
    groups.sort()
    df = Counter(t for d in docs for t in d)
    idf = idf_table(docs)
    vocab = {t: i for i, t in enumerate(sorted(df))}
    with (ROOT / "items.bin").open("wb") as f:
        f.write(struct.pack("ii", len(groups), len(seq) + len(df)))
        for t in vocab:
            n = df[t]
            f.write(
                struct.pack(
                    "di",
                    idf[t] / math.sqrt(1 + math.log(n)),
                    int(n <= (300 if "_" in t else 120)),
                )
            )
        f.write(struct.pack("di", 0, 1) * len(seq))
        for v, h, lv, l, key, i in groups:
            row = [l, len(docs[i]), *sorted(vocab[t] for t in docs[i]), len(df) + key]
            f.write(struct.pack(f"{len(row)}i", *row))
    pq.write_table(
        pa.table(
            dict(zip(["v", "h", "lv", "length", "key", "idx"], zip(*groups)))
        ).drop(["key", "idx"]),
        ROOT / "docs.parquet",
    )
    print(len(groups), len(vocab))


def tree():
    subprocess.run(
        [
            "c++",
            "-std=c++17",
            "-O3",
            str(Path(__file__).with_name("postings.cpp").resolve()),
            "-o",
            "postings",
        ],
        check=True,
        cwd=ROOT,
    )
    with (ROOT / "items.bin").open("rb") as f:
        subprocess.run(["./postings"], stdin=f, cwd=ROOT, check=True)


def packed(file):
    return np.memmap(
        ROOT / file, dtype=[("a", "i4"), ("b", "i4"), ("score", "f8")], mode="r"
    )


def cut(n, threshold):
    roots = np.arange(n)
    for a, b, s in packed("merges.bin"):
        if s < threshold:
            break
        roots[b] = a
    for j in range(1, n):
        roots[j] = roots[roots[j]]
    return roots


def reserve():
    ids = set()
    for x in read(DEST.parent / "development_pairs.jsonl"):
        ids.update((x["hadith_a"], x["hadith_b"]))
    for task in ("audit", "chapters", "ruling_keys"):
        for x in read(ROOT / (task + ".jsonl")):
            ids.add(x["id"])
            if task == "ruling_keys":
                ids.update(i // 100 for i in x["candidates"])
    for x in read(ROOT / "gold.jsonl"):
        ids.update(int(v) // 100 for side in ("raised", "stopped") for v in x[side])
    return ids


def assign():
    docs = pq.read_table(ROOT / "docs.parquet")
    vs = docs["v"].to_numpy()
    roots = cut(len(vs), 0.05)
    forced = set(roots[np.isin(docs["h"].to_numpy(), list(reserve()))])
    dev = np.array([i in forced or development(v) for i, v in enumerate(vs)])[roots]
    pq.write_table(
        docs.append_column("anchor", pa.array(vs[roots])).append_column(
            "development", pa.array(dev)
        ),
        ROOT / "split.parquet",
    )
    edges = packed("edges.bin")
    print(len(edges), len(vs), dev.sum(), flush=True)
    with pq.ParquetWriter(
        ROOT / "development.parquet",
        pa.schema([("a", pa.int64()), ("b", pa.int64()), ("score", pa.float64())]),
    ) as writer:
        for i in range(0, len(edges), 1000000):
            e = edges[i : i + 1000000]
            r = e[dev[e["a"]] & dev[e["b"]]]
            writer.write_table(
                pa.table({"a": vs[r["a"]], "b": vs[r["b"]], "score": r["score"]})
            )


def development_db():
    c = connection()
    c.execute(f"""create view frame as select * from '{ROOT}/development.parquet';
 create view split as select * from '{ROOT}/split.parquet' where development""")
    return c


def measure():
    c = development_db()
    print(c.sql("select count(*) from frame").fetchall())
    c.execute(f"""create temp table u as select distinct cluster_id,v,length from '{paths.OUT_DIR}/units.parquet' join split on version_id=v where cluster_id is not null;
 create temp table truth as select distinct x.v a,y.v b from u x join u y using(cluster_id)
 where x.v<y.v and 2*greatest(x.length,y.length)>=3*least(x.length,y.length)""")
    n, k = c.sql(
        "select count(*),count(score) from truth left join frame using(a,b)"
    ).fetchall()[0]
    result = {"pairs": n, "retrieved": k, "recall": k / n, "passed": k >= 0.9 * n}
    print(result)
    write(DEST / "retrieval.jsonl", [result])
    import itertools

    gold = read(DEST / "gold.jsonl")
    rows = [
        {"id": r["id"], "a": min(x, y), "b": max(x, y)}
        for r in gold
        for x, y in itertools.product(r["raised"], r["stopped"])
        if y
    ]
    c.register("targets", pa.Table.from_pylist(rows))
    matches = (
        c.sql(
            "select id,a,b,score from targets left join frame using(a,b) order by all"
        )
        .to_arrow_table()
        .to_pylist()
    )
    write(DEST / "gold_edges.jsonl", matches)
    print("gold retrieved", len({r["id"] for r in matches if r["score"] is not None}))


def sample():
    c = development_db()
    old = read(DEST.parent / "development_pairs.jsonl")
    c.register(
        "legacy",
        pa.table(
            {"a": [r["version_a"] for r in old], "b": [r["version_b"] for r in old]}
        ),
    )
    c.execute("""create temp table pool as select a,b,score,x.anchor,x.h ha,y.h hb,x.lv la,y.lv lb,
 least(x.lv,y.lv)||greatest(x.lv,y.lv)||':'||least(9,floor(score*10)::int) stratum
 from frame join split x on x.v=a join split y on y.v=b
 where x.lv<>y.lv""")
    # Conditional on the frozen sample, enumerate its in-frame rows with certainty.
    # Sample the remaining development frame without replacement.
    existing = c.sql(
        "select p.* from pool p semi join legacy using(a,b) order by all"
    ).fetchall()
    c.execute("""create temp table ranked as with fresh as (select * from pool anti join legacy using(a,b))
 select *,count(*) over(partition by stratum) population,row_number() over(partition by stratum order by md5('20261208:'||a||':'||b),a,b) rn from fresh qualify rn<=400""")
    fresh = c.sql("select * from ranked order by rn,stratum limit 400").fetchall()
    freq = Counter(r[8] for r in fresh)
    selected = existing + [r[:9] for r in fresh]
    vids = list({x for r in selected for x in r[:2]})
    texts = dict(
        c.execute(
            "select version_id,raw from texts where version_id in (select unnest(?))",
            [vids],
        ).fetchall()
    )
    rows = []
    for j, (a, b, s, anchor, ha, hb, la, lb, k) in enumerate(selected):
        rows.append(
            {
                "version_a": a,
                "version_b": b,
                "hadith_a": ha,
                "hadith_b": hb,
                "level_a": la,
                "level_b": lb,
                "score": s,
                "component_anchor": str(anchor),
                "split": "development",
                "stratum": k,
                "pair_id": f"{a}:{b}",
                "inclusion_probability": 1
                if j < len(existing)
                else freq[k] / fresh[j - len(existing)][9],
                "legacy": j < len(existing),
            }
        )
    print(len(existing), len(fresh))
    write(DEST / "sample.jsonl", rows)
    write(
        ROOT / "pairs.jsonl",
        [
            {
                "pair_id": r["pair_id"],
                "raw_a": texts[r["version_a"]],
                "raw_b": texts[r["version_b"]],
            }
            for r in rows
            if not r["legacy"]
        ],
    )
