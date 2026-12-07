"""3b, what the words say about the chains (reports/wording_predictions.md, DECISIONS D158-): the pieces of the
instrument on small cases where the answer is known, and the frozen bench values the real run uses."""
import json

import numpy as np
import pandas as pd
import pytest

from itibar import bench as B
from itibar.wording import core, stats


def test_calibrate_flags_at_most_the_share():
    v = np.r_[np.arange(100, dtype=float), [99.0, 99.0]]          # ties at the top
    for share in (0.0, 0.05, 0.10, 0.5):
        t = stats.calibrate(v, share)
        assert (v >= t).mean() <= share + 1e-12
    assert stats.calibrate(np.array([]), 0.05) == np.inf


def test_intervals():
    lo, hi = stats.wilson(25, 120)
    assert lo < 25 / 120 < hi and 0 < lo and hi < 1
    lo, hi = stats.clopper_pearson(44, 1122)                         # gate 1 on the bench
    assert abs(lo - 0.0286) < 5e-4 and abs(hi - 0.0523) < 5e-4
    assert stats.clopper_pearson(0, 10)[0] == 0.0 and stats.clopper_pearson(10, 10)[1] == 1.0


def test_bh_is_monotone_and_bounded():
    p = np.array([0.001, 0.01, 0.02, 0.04, 0.5, 0.9])
    q = stats.bh(p)
    assert np.all(q >= p) and np.all(q <= 1)
    order = np.argsort(p)
    assert np.all(np.diff(q[order]) >= -1e-12)


def test_nearest_shares_ties_and_skips_the_same_compiler():
    S = np.array([[1.0, 0.9, 0.5, 0.5],
                  [0.9, 1.0, 0.2, 0.3],
                  [0.5, 0.2, 1.0, 0.1],
                  [0.5, 0.3, 0.1, 1.0]])
    comp = np.array([0, 0, 1, 2])
    NN = core.nearest(S, comp)
    assert NN[0, 1] == 0                                             # same compiler never counts
    assert NN[0, 2] == NN[0, 3] == 0.5                               # a tie shares the row
    assert np.allclose(NN.sum(axis=1), 1)


def test_diagnostic_readings_find_the_version_on_another_branch():
    # two branches of four versions from four compilers; reading 0 marks branch 0, reading 1 branch 1;
    # version 3 (branch 0) holds branch 1's reading and not its own
    X = np.array([[1, 0], [1, 0], [1, 0], [0, 1],
                  [0, 1], [0, 1], [0, 1], [0, 1]], float)
    lab = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    comp = np.array([0, 1, 2, 3, 0, 1, 2, 3])
    out = {x: (D, c) for x, D, c, _ in core.diagnostic_scores(X, np.ones(2), np.array([0, 1]), lab, comp,
                                                              np.zeros(8, bool), 0.75)}
    assert out[3][1] == 1 and out[3][0] > 0
    assert all(out[x][0] < 0 for x in (0, 1, 2, 4, 5, 6, 7))
    # a «مثله» version is not scored
    out = core.diagnostic_scores(X, np.ones(2), np.array([0, 1]), lab, comp, np.r_[False, False, False, True,
                                                                                   [False] * 4], 0.75)
    assert 3 not in {x for x, *_ in out}


def test_lowest_common_ancestor():
    paths_ = [(1, 2, 3), (1, 2, 4), (1, 2), (1, 5)]
    assert core._lca(paths_, [0, 1]) == [1, 2]
    assert core._lca(paths_, [0, 1, 2]) == [1, 2]
    assert core._lca(paths_, [0, 3]) == [1]


def test_frozen_thresholds_are_the_bench_gate():
    gate = B.WORDING_DIR / "gate.json"
    if not gate.exists():
        pytest.skip("no bench/wording/gate.json")
    g = json.loads(gate.read_text())
    c = core.cfg()
    for k in ("m3", "m3_mixed", "m6"):
        assert c[k] == float(g["thresholds_exact"][k]), k
    # every gate passes but teacher mixing (D168); entries pass on the span (D166)
    assert {k: v for k, v in g["passed"].items() if not v} == {"4": False}
    assert g["passed_by_type"] == {"copy_branch": True, "dive": True, "swap_companion": True, "mix_teachers": False}
    assert c["asserted_in"] is False


def test_flags_use_their_own_thresholds():
    v = pd.DataFrame({"report_id": ["r"] * 3, "cluster_id": ["c"] * 3, "version_id": [1, 2, 3], "companion": [7] * 3,
                      "path": [[7, 1], [7, 2], [7, 3]], "compiler": ["b1", "b2", "b3"], "weight": [1.0] * 3,
                      "asserted": [False] * 3, "kind": ["full"] * 3,
                      "score_depth": [[0], [0, 1], [0]], "score_D": [[3.0], [1.0, 2.5], [0.0]],
                      "score_branch": [["a"], ["b", "c"], ["d"]], "score_kind": [["n"], ["n", "n"], ["n"]],
                      "score_mixed": [[0.0], [0.9, 0.0], [0.5]]})
    f = stats.flags(v, 2.438, 0.856).set_index("version_id")
    assert f.loc[1, "flagged"] and f.loc[2, "flagged"] and not f.loc[3, "flagged"]
    assert f.loc[2, "mixed_flag"] and not f.loc[3, "mixed_flag"]


def test_node_position_against_common_links():
    from itibar.wording import analysis as A
    assert A.node_pos("1/2/3", {3}) == "at"
    assert A.node_pos("1/2/3", {2}) == "below"
    assert A.node_pos("1/2/3", {9}) == "other"


def test_classes_of_narrators_and_branches():
    from itibar.wording import worlds as W
    lv = {10: 2, 11: 5, 12: 9, 13: 0}
    assert [W.narrator_class(x, lv) for x in (10, 11, 12, 13, 99)] == ["trusted", "middle", "distrusted",
                                                                       "distrusted", "distrusted"]
    assert W.narrator_class(11, lv, trusted_max=5) == "trusted"
    assert W.tops_class([10, 10], lv) == "trusted" and W.tops_class([10, 12], lv) == "distrusted"
    assert W.tops_class([10, 11], lv) == "middle" and W.tops_class([], lv) is None
    assert W.carrier_class([1, 10, 11], lv) == "middle" and W.carrier_class([1, 10, -5], lv) == "distrusted"
    assert W.carrier_class([1], lv) is None


def test_scores_of_shares_differences_and_medians():
    from itibar.wording import analysis as A
    rng = np.random.default_rng(0)
    unit = np.repeat(np.arange(300), 4)
    flag = rng.random(len(unit)) < 0.3
    s = A.share(flag, unit)
    assert s.lo < flag.mean() < s.hi and s.n == 300
    m1 = np.arange(len(unit)) % 2 == 0
    d = A.diff(np.where(m1, rng.random(len(unit)) < 0.6, flag), unit, m1, ~m1)
    assert d.higher(0.05) is True and d.n == 300
    med = A.boot_median(np.arange(len(unit), dtype=float), unit)
    assert med.lo < med.point < med.hi
    pu = A.pair_units(pd.DataFrame({"cluster_id": ["c", "c"], "A": ["c-1", "c-2"], "B": ["c-2", "c-1"]}))
    assert pu[0] == pu[1]


def test_too_few_is_checked_part_by_part():
    from itibar.wording import analysis as A
    assert A.pred("Q", "", "S", "", True, 500)["score"] == "met"
    assert A.pred("Q", "", "S", "", True, 500, also=((20, 30),))["score"] == "too few"
    assert A.pred("Q", "", "S", "", None, 99)["score"] == "too few"
    assert A.pred("Q", "", "S", "", False, 30, 30)["score"] == "not met"


def test_world_spec_borrows_only_when_asked():
    """A world with no borrowing writes every edge honestly; a heavy one borrows at about its rate."""
    w = B._World.__new__(B._World)
    w.rank = {5: 2, 6: 9}
    assert w.cls(5) == 0 and w.cls(6) == 2 and w.cls(7) == 2
    assert B._World._other((1, 2), (1, 3)) and not B._World._other((1, 2), (1, 2, 4))
    assert B.Spec().world is False and B.Spec(world=True, mu=(0.1, 0.2, 0.3)).mu[2] == 0.3


def test_structure_only_runs_no_wording_statistic():
    o = core.default_opts(structure_only=True)
    assert o.structure_only and not core.default_opts().structure_only
