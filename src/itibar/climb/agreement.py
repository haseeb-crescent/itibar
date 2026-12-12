"""Blind export and agreement only. This module never invokes a model."""

import argparse
import json
from collections import Counter
from pathlib import Path

from itibar import paths

FOLDER = paths.ROOT / "labels/climb"


def records(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    indexed = {r["pair_id"]: r for r in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"duplicate pair IDs in {path.name}")
    return indexed


def category(row):
    a, b, u = (row[k] for k in ("same_text", "inclusive", "uncertainty"))
    if not all(type(x) is bool for x in (a, b, u)) or (a and not b):
        raise ValueError(f"invalid reading for {row['pair_id']}")
    return "unsure" if u else "text" if a else "ruling" if b else "different"


def compare(a, b):
    if not a or a.keys() != b.keys():
        raise ValueError("readings must have identical, nonempty pair IDs")
    counts = Counter((category(a[i]), category(b[i])) for i in a)
    n = len(a)
    actual = sum(v for (x, y), v in counts.items() if x == y) / n
    left = Counter(category(x) for x in a.values())
    right = Counter(category(x) for x in b.values())
    chance = sum(left[x] * right[x] for x in left) / n**2
    return {
        "n": n,
        "agreement": actual,
        "kappa": (actual - chance) / (1 - chance) if chance < 1 else None,
        "cells": [[x, y, v] for (x, y), v in sorted(counts.items())],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--returned", type=Path)
    args = parser.parse_args()
    sample = records(FOLDER / "development_pairs.jsonl")
    if args.returned is None:
        for row in sample.values():
            print(
                json.dumps(
                    {k: row[k] for k in ("pair_id", "raw_a", "raw_b")},
                    ensure_ascii=False,
                )
            )
        return
    sonnet = records(FOLDER / "sonnet.jsonl")
    if sample.keys() != sonnet.keys():
        raise ValueError("sample mismatch")
    print(json.dumps(compare(sonnet, records(args.returned)), indent=2))


if __name__ == "__main__":
    main()
