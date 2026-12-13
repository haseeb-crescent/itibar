"""Chain-blind cross-level candidate retrieval and development calibration.

Run: python -m itibar.climb.pairs retrieve | sample | evaluate
Candidate generation is a bounded rare-token retrieval frame, not all possible pairs;
recall estimates are conditional on that frame. Never forms analytical families.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import Counter, defaultdict

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import paths
from itibar.text.units import idf_table, items_of, words_of

OUT = paths.OUT_DIR / "climb" / "pairs"
SEED = 20261208


def level(n):
    return (
        "P"
        if n is not None and 0 <= n <= 5
        else "C"
        if n == 6
        else "S"
        if n == 7
        else None
    )


def split(anchor):
    h = hashlib.blake2b(
        ("climb:" + str(anchor)).encode(), key=b"20261208", digest_size=8
    ).digest()
    return "development" if int.from_bytes(h, "big") % 2 == 0 else "held_out"


def read_texts():
    hs = pq.read_table(
        paths.PARQUET_DIR / "hadiths.parquet", columns=["id", "matn_no"]
    ).to_pydict()
    levels = {int(i): level(n) for i, n in zip(hs["id"], hs["matn_no"])}
    rows = pq.read_table(
        paths.OUT_DIR / "texts.parquet",
        columns=["version_id", "hadith_id", "raw", "tok_cmp", "tok_seg"],
    ).to_pylist()
    result = []
    for r in rows:
        lv = levels.get(r["hadith_id"])
        w = words_of(r["tok_cmp"], r["tok_seg"])
        if lv and w:
            result.append(
                {
                    "version_id": int(r["version_id"]),
                    "hadith_id": int(r["hadith_id"]),
                    "level": lv,
                    "raw": r["raw"] or "",
                    "words": w,
                    "items": items_of(w),
                }
            )
    return sorted(result, key=lambda x: x["version_id"])


def retrieve():
    rows = read_texts()
    docs = [r["items"] for r in rows]
    idf = idf_table(docs)
    df = Counter(t for d in docs for t in d)
    # D180 recurrence penalty transferred to tokens: no site-level conflict or
    # sense labels are available here, so those two D180 factors are neutral.
    wt = {t: v / (1 + math.log(max(1, df[t]))) ** 0.5 for t, v in idf.items()}
    # Each text belongs to exactly one rarest-token block; disjoint bounded
    # chunks are the split units, with every within-chunk pair considered.
    blocks = defaultdict(list)
    for i, r in enumerate(rows):
        t = min(set(r["words"]), key=lambda x: (df[x], x))
        blocks[t].append(i)
    weights = [sum(wt[t] for t in sorted(d)) for d in docs]
    result = []
    writer = None
    total = development = 0
    anchors = set()
    OUT.mkdir(parents=True, exist_ok=True)
    for token, ids in sorted(blocks.items()):
        for offset in range(0, len(ids), 100):
            chunk = ids[offset : offset + 100]
            anchor = min(str(rows[i]["version_id"]) for i in chunk)
            for pos, a in enumerate(chunk):
                for b in chunk[pos + 1 :]:
                    x, y = rows[a], rows[b]
                    inter = sum(wt[t] for t in sorted(docs[a] & docs[b]))
                    wa, wb = weights[a], weights[b]
                    m = min(len(x["words"]), len(y["words"]))
                    score = (
                        max(2 * inter / (wa + wb), inter / min(wa, wb) * m / (m + 4))
                        if wa and wb
                        else 0
                    )
                    result.append(
                        {
                            "version_a": x["version_id"],
                            "version_b": y["version_id"],
                            "hadith_a": x["hadith_id"],
                            "hadith_b": y["hadith_id"],
                            "level_a": x["level"],
                            "level_b": y["level"],
                            "score": score,
                            "component_anchor": anchor,
                            "split": split(anchor),
                        }
                    )
                    total += 1
                    development += split(anchor) == "development"
                    anchors.add(anchor)
                    if len(result) >= 50000:
                        table = pa.Table.from_pylist(result)
                        if writer is None:
                            writer = pq.ParquetWriter(
                                OUT / "candidates.parquet",
                                table.schema,
                                compression="zstd",
                            )
                        writer.write_table(table)
                        result = []
    if result:
        table = pa.Table.from_pylist(result)
        if writer is None:
            writer = pq.ParquetWriter(
                OUT / "candidates.parquet", table.schema, compression="zstd"
            )
        writer.write_table(table)
    if writer:
        writer.close()
    print(
        json.dumps(
            {
                "texts": len(rows),
                "candidate_pairs": total,
                "development": development,
                "components": len(anchors),
            }
        )
    )


def sample():
    # Uniform reservoirs within strata, then equal allocation with redistribution.
    rng = random.Random(SEED)
    strata = Counter()
    reservoirs = defaultdict(list)
    for batch in pq.ParquetFile(OUT / "candidates.parquet").iter_batches(
        batch_size=50000
    ):
        for r in batch.to_pylist():
            if r["split"] != "development" or r["level_a"] == r["level_b"]:
                continue
            band = min(9, int(r["score"] * 10))
            k = "".join(sorted((r["level_a"], r["level_b"]))) + ":" + str(band)
            r["stratum"] = k
            strata[k] += 1
            bucket = reservoirs[k]
            if len(bucket) < 800:
                bucket.append(r)
            else:
                j = rng.randrange(strata[k])
                if j < 800:
                    bucket[j] = r
    buckets = {k: rng.sample(v, len(v)) for k, v in sorted(reservoirs.items())}
    selected = []
    while len(selected) < 800 and any(buckets.values()):
        for k, v in buckets.items():
            if v and len(selected) < 800:
                selected.append(v.pop())
    counts = Counter(r["stratum"] for r in selected)
    wanted = {r[k] for r in selected for k in ("version_a", "version_b")}
    text = {}
    for batch in pq.ParquetFile(paths.OUT_DIR / "texts.parquet").iter_batches(
        columns=["version_id", "raw"], batch_size=50000
    ):
        for r in batch.to_pylist():
            if r["version_id"] in wanted:
                text[r["version_id"]] = r["raw"] or ""
    with (OUT / "development.jsonl").open("w", encoding="utf8") as f:
        for r in selected:
            r.update(
                pair_id=f"{r['version_a']}:{r['version_b']}",
                inclusion_probability=counts[r["stratum"]] / strata[r["stratum"]],
                raw_a=text[r["version_a"]],
                raw_b=text[r["version_b"]],
            )
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(
        json.dumps(
            {
                "sampled": len(selected),
                "strata": {
                    k: {"population": v, "sample": counts[k]} for k, v in strata.items()
                },
            }
        )
    )


def evaluate(directory=OUT):
    sample = [
        json.loads(x)
        for x in (directory / "development.jsonl").read_text().splitlines()
        if x.strip()
    ]
    labels = [
        json.loads(x)
        for x in (directory / "sonnet.jsonl").read_text().splitlines()
        if x.strip()
    ]
    byid = {r["pair_id"]: r for r in labels}
    if len(byid) != len(labels) or set(byid) != {r["pair_id"] for r in sample}:
        raise ValueError("Labels must cover every sampled pair exactly once")
    if any(
        byid[r["pair_id"]].get("same_text") is True
        and byid[r["pair_id"]].get("inclusive") is not True
        for r in sample
    ):
        raise ValueError("same_text must imply inclusive")
    if any(type(byid[r["pair_id"]].get("uncertainty")) is not bool for r in sample):
        raise ValueError("uncertainty must be boolean")
    uncertain = [r for r in sample if byid[r["pair_id"]]["uncertainty"]]
    results = []
    for key in ("same_text", "inclusive"):
        if any(type(byid[r["pair_id"]].get(key)) is not bool for r in sample):
            raise ValueError(f"{key} must be boolean")
        for step in range(1, 21):
            threshold = step / 20
            tp = fp = fn = 0.0
            for r in sample:
                if byid[r["pair_id"]]["uncertainty"]:
                    continue
                w = 1 / r["inclusion_probability"]
                truth = byid[r["pair_id"]][key]
                pred = r["score"] >= threshold
                if pred and truth:
                    tp += w
                elif pred:
                    fp += w
                elif truth:
                    fn += w
            p = tp / (tp + fp) if tp + fp else None
            rec = tp / (tp + fn) if tp + fn else None
            f = (
                1.25 * p * rec / (0.25 * p + rec)
                if p is not None and rec is not None and 0.25 * p + rec
                else None
            )
            up = sum(
                1 / r["inclusion_probability"]
                for r in uncertain
                if r["score"] >= threshold
            )
            un = sum(
                1 / r["inclusion_probability"]
                for r in uncertain
                if r["score"] < threshold
            )
            results.append(
                {
                    "label": key,
                    "threshold": round(threshold, 2),
                    "precision": p,
                    "recall": rec,
                    "f0_5": f,
                    "precision_unsure_as_miss": tp / (tp + fp + up)
                    if tp + fp + up
                    else None,
                    "recall_unsure_as_miss": tp / (tp + fn + un)
                    if tp + fn + un
                    else None,
                    "weighted_tp": tp,
                    "weighted_fp": fp,
                    "weighted_fn": fn,
                }
            )
    chosen = {}
    for key, minimum in [("same_text", 0.97), ("inclusive", 0.90)]:
        eligible = [
            r
            for r in results
            if r["label"] == key
            and r["precision"] is not None
            and r["precision"] >= minimum
            and r["f0_5"] is not None
        ]
        chosen[key] = (
            max(eligible, key=lambda r: (r["f0_5"], r["threshold"]))
            if eligible
            else None
        )
    # Resample disjoint blocks, preserving all sampled pairs within each block.
    # The threshold is held fixed; this interval does not include tuning uncertainty.
    rng = random.Random(SEED)
    blocks = defaultdict(list)
    for r in sample:
        if not byid[r["pair_id"]]["uncertainty"]:
            blocks[r["component_anchor"]].append(r)
    groups = list(blocks.values())
    intervals = {}
    for key, selected in chosen.items():
        if selected is None or not groups:
            intervals[key] = None
            continue
        threshold = selected["threshold"]
        values = {"precision": [], "recall": []}
        for _ in range(999):
            tp = fp = fn = 0.0
            for __ in range(len(groups)):
                for r in rng.choice(groups):
                    w = 1 / r["inclusion_probability"]
                    truth = byid[r["pair_id"]][key]
                    pred = r["score"] >= threshold
                    if truth and pred:
                        tp += w
                    elif pred:
                        fp += w
                    elif truth:
                        fn += w
            if tp + fp:
                values["precision"].append(tp / (tp + fp))
            if tp + fn:
                values["recall"].append(tp / (tp + fn))
        intervals[key] = {}
        for metric, arr in values.items():
            arr.sort()
            intervals[key][metric] = (
                [arr[int((len(arr) - 1) * q)] for q in (0.025, 0.975)] if arr else None
            )
    (directory / "calibration.json").write_text(
        json.dumps(
            {
                "scope": "development candidate frame, excluding uncertain labels",
                "uncertain_n": len(uncertain),
                "uncertain_weight": sum(
                    1 / r["inclusion_probability"] for r in uncertain
                ),
                "results": results,
                "selected": chosen,
                "fixed_threshold_block_bootstrap_95": intervals,
            },
            indent=2,
        )
        + "\n"
    )
    print(json.dumps(results, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["retrieve", "sample", "evaluate"])
    a = p.parse_args()
    globals()[a.command]()


if __name__ == "__main__":
    main()
