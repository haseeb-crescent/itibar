"""Worked cases (itibar.cases; DECISIONS D218-)."""
import json

import numpy as np
import pytest

from itibar import paths
from itibar.cases import borrow as B
from itibar.wording import core


# ---------------------------------------------------------------- the borrowing measure (D220)

def _random_chars(seed: int, n: int = 12, k: int = 30):
    rng = np.random.default_rng(seed)
    X = rng.integers(0, 2, size=(n, k)).astype(float)
    X[rng.random((n, k)) < 0.2] = np.nan
    w = rng.random(k) + 0.1
    return X, w


def test_agreement_rows_is_round_twos_agreement():
    for seed in range(5):
        X, w = _random_chars(seed)
        rows = np.asarray([0, 3, 7])
        assert np.allclose(B._agreement_rows(X, w, rows), core.agreement(X, w)[rows])
    assert np.allclose(B._agreement_rows(np.zeros((4, 0)), np.zeros(0), np.asarray([1])), 0.5)


def test_branch_scores_is_round_twos_mismatch():
    """For each version, the best excess over its own branch equals core.diagnostic_scores' D."""
    for seed in range(8):
        X, w = _random_chars(seed, n=16, k=40)
        rng = np.random.default_rng(100 + seed)
        lab = rng.integers(0, 3, size=16)
        comp = rng.integers(0, 5, size=16)
        half = rng.integers(0, 2, size=40)
        got = {x: (best, c) for x, best, c, _ in core.diagnostic_scores(X, w, half, lab, comp,
                                                                        np.zeros(16, bool), 0.9)}
        for x, (best, c) in got.items():
            sc = B.branch_scores(X, w, lab, comp, x, 0.9)
            own = int(lab[x])
            assert max(sc[k] - sc[own] for k in sc if k != own) == pytest.approx(best)
            assert sc[c] - sc[own] == pytest.approx(best)


def test_reading_rule_is_asymmetric_and_flag_only():
    m3 = 1.5
    assert B.read_version(2.0, m3) == "looks_borrowed"
    assert B.read_version(1.5, m3) == "looks_borrowed"
    assert B.read_version(0.3, m3) == "no_sign"
    assert B.read_version(float("nan"), m3) == "no_reading"
    assert B.read_route(["looks_borrowed", "looks_borrowed", "no_sign"]) == "looks_borrowed"
    assert B.read_route(["looks_borrowed", "no_sign"]) == "split"
    assert B.read_route(["no_sign", "no_reading", "no_reading"]) == "no_sign"
    assert B.read_route(["no_reading"]) == "no_reading"
    c = B.cfg()["borrowing"]
    assert c["chosen"] in c["candidates"]
    assert "does not refute" in c["reading"]
    # the rule names no verdict on a hadith: only what the wording looks like
    for k in c["version_rule"]:
        assert k in ("looks_borrowed", "no_sign", "no_reading")


def _item(rep, path, comp="b1", full=True):
    return B.Item(rep, path[1], 0, tuple(path), comp, 1.0, 0, full)


def test_branching_hub_is_the_largest_branching_narrator_below_the_companion():
    items = [_item("r", (0, 9, 1, 2, 3)), _item("r", (0, 9, 1, 2, 4)), _item("r", (0, 9, 1, 5)),
             _item("r", (0, 9, 6, 7)), _item("r", (0, 9, 6, 8))]
    # 1 carries three and branches (2, 5); 2 carries two and branches (3, 4); 6 carries two and branches
    assert B.branching_hub(items, list(range(5))) == 1
    # a narrator whose versions do not branch is no hub
    lone = [_item("r", (0, 9, 1, 2)), _item("r", (0, 9, 1, 2), comp="b2", full=False)]
    assert B.branching_hub(lone, [0, 1]) is None
    # ties: the shallower, then the smaller id
    tie = [_item("r", (0, 9, 4, 1)), _item("r", (0, 9, 4, 2)), _item("r", (0, 9, 3, 5)), _item("r", (0, 9, 3, 6))]
    assert B.branching_hub(tie, [0, 1, 2, 3]) == 3


def test_weighted_quantile():
    x = np.asarray([0.0, 1.0, 2.0, 3.0])
    assert B.wquantile(x, np.ones(4), 0.5) == pytest.approx(1.5)
    # one report of three routes weighs as much as one report of one: the singleton pulls the median up
    x = np.asarray([0.0, 0.0, 0.0, 10.0])
    assert B.wquantile(x, np.ones(4), 0.5) == pytest.approx(0.0)
    assert B.wquantile(x, np.asarray([1 / 3, 1 / 3, 1 / 3, 1.0]), 0.5) == pytest.approx(2.5)


def test_committed_measure_states_its_power_beside_the_rule():
    """reports/cases/borrowing.json: the rule, the corpus distributions, the bench, the instrument's power."""
    p = paths.ROOT / "reports" / "cases" / "borrowing.json"
    s = json.loads(p.read_text(encoding="utf-8"))
    assert s["rule"]["chosen"] == B.cfg()["borrowing"]["chosen"] == s["chosen_by_bench"]
    assert set(s["corpus"]) == {"dive", "non_dive"}
    assert s["instrument_power"]["planted"] == 120 and 0 < s["instrument_power"]["rate"] < 1
    assert 0 < s["bench"]["looks_borrowed_of_planted"] < 1
    assert "does not refute" in s["reading"]
    for slug, gs in s["excluded_groups"].items():
        assert gs, slug
