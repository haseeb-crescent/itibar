import json
from collections import Counter

import duckdb
import numpy as np

from itibar import paths
from itibar.climb.census import development, endpoints
from itibar.climb.controls import order
from itibar.climb.ledger import branch, common, partition


def test_no_single_link_bridge():
    edges = [(1, 2, 0.95), (2, 3, 0.9)]
    assert partition(edges) == {1: 1, 2: 1, 3: 3}
    assert partition(edges + [(1, 3, 0.8)]) == {1: 1, 2: 1, 3: 1}


def test_settled_endpoints_are_not_a_route():
    links = [
        {"confidence": c, "rawi_id": i}
        for i, c in enumerate(["high", "medium", "high"], 1)
    ]
    assert endpoints(links, 3) == (3, 1, False)
    assert endpoints(links[:-1], 2) == (None, 1, False)
    assert endpoints([], None) == (None, None, False)
    stopped = [{"path": [10, 1, None, 3], "speaker": 3, "lvl": "C"}]
    assert branch(stopped) is None
    assert common(stopped, [{"path": [10, 2, 4]}]) is None


def test_branch_counts_and_common():
    routes = [{"path": p, "lvl": "P"} for p in ([1, 5, 7], [2, 6, 7], [2, 6, 7])]
    assert branch(routes) == 1
    assert branch(routes, 7) == 2
    assert common(routes, [{"path": [77, 7, 5]}]) == 5


def test_three_levels_weight_one_and_tie_zero():
    actual = order(
        np.array([0, 0, 0, 1, 1]),
        np.array([3, 1, 2, 5, 5]),
        np.array([0, 1, 2, 0, 1]),
        2,
    )
    np.testing.assert_allclose(actual, [2 / 3, 0])


def test_committed_reading_is_development_only():
    root = paths.ROOT / "labels/climb"
    pairs = [
        json.loads(x)
        for x in (root / "development_pairs.jsonl").read_text().splitlines()
    ]
    labels = [json.loads(x) for x in (root / "sonnet.jsonl").read_text().splitlines()]
    assert len(pairs) == len(labels) == len({r["pair_id"] for r in pairs}) == 800
    assert Counter(r["pair_id"] for r in pairs) == Counter(r["pair_id"] for r in labels)
    assert all(
        development(r["component_anchor"]) and r["level_a"] != r["level_b"]
        for r in pairs
    )


def test_fixture_stopped_levels():
    rows = duckdb.execute(
        "select matn_no,count(*) from read_parquet(?) where matn_no in (6,7) "
        "group by 1 order by 1",
        [str(paths.FIXTURE_DIR / "parquet/hadiths.parquet")],
    ).fetchall()
    assert rows == [(6, 12), (7, 12)]


def test_gold_lookup_stays_distinct_from_manual_gold():
    import csv

    with (paths.ROOT / "labels/climb/critic_targets.csv").open() as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == len({r["group_id"] for r in rows}) == 30
    assert all(
        int(r["rawi_id"]) > 0
        and int(r["version_id"]) > 0
        and "shamela.ws" in r["citation"]
        for r in rows
    )


def test_reader_agreement_preserves_unsure():
    import pytest

    from itibar.climb.agreement import compare

    a = {"same_text": True, "inclusive": True, "uncertainty": False}
    b = {"same_text": False, "inclusive": True, "uncertainty": False}
    u = {"same_text": False, "inclusive": False, "uncertainty": True}
    result = compare({1: a, 2: b, 3: u}, {1: a, 2: u, 3: u})
    assert result["agreement"] == 2 / 3
    assert result["kappa"] == pytest.approx(0.5)
    with pytest.raises(ValueError):
        compare({1: a}, {2: b})
