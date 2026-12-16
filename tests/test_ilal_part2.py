"""The critics' case files, part 2 (docs/prompts/ilal.md steps 3-9): the pieces of linking, mapping and the tests that
can be checked without the corpus, and the committed results' shape. Runs under `make ci`."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
import yaml

from itibar import paths
from itibar.ilal import link as L
from itibar.ilal import mapping as M
from itibar.ilal import posthoc as PH
from itibar.ilal import tests as T
from itibar.network_stats import Est

RES = paths.ROOT / "reports" / "ilal" / "tests"


# ------------------------------------------------------------------------------------------------ the bootstrap

def test_boot_is_fixed_by_seed():
    keys = ["a", "a", "b", "c", "c", "c"]
    assert np.array_equal(T.Boot(keys, B=50, seed=7).W, T.Boot(keys, B=50, seed=7).W)
    assert not np.array_equal(T.Boot(keys, B=50, seed=7).W, T.Boot(keys, B=50, seed=8).W)


def test_boot_resamples_whole_hadith():
    """Rows of one hadith move together: with hadith a (three rows, flagged) and b (one row, not), a resample can only
    give the shares of {aa, ab, bb}."""
    b = T.Boot(["a", "a", "a", "b"], B=200, seed=1)
    flag = np.array([1, 1, 1, 0], float)
    _, P = b.sums([flag, np.ones(4)])
    assert set(np.round(P[:, 0] / P[:, 1], 6)) <= {1.0, 0.75, 0.0}
    e = T.share_est(b, flag)
    assert e.point == pytest.approx(0.75) and 0.0 <= e.lo <= e.hi <= 1.0


def test_minority_and_scoring():
    assert T.minority(Est(0.3, 0.2, 0.4, 100)) is True
    assert T.minority(Est(0.7, 0.6, 0.8, 100)) is False
    assert T.minority(Est(0.5, 0.4, 0.6, 100)) is None
    assert T.scored(True, 10, 30) == "too few"
    assert [T.scored(x, 100, 30) for x in (True, False, None)] == ["met", "not met", "unclear"]


# ------------------------------------------------------------------------------------------------ T1, T2, T3 pieces

def test_t1_classes_on_a_chain():
    """Chains run from the books (index 0) toward the companion; the common link here is 3."""
    ch = [(10, 1, 2, 3, 99)]
    cls, pcl = {3}, {7}
    assert T.t1_class(3, cls, pcl, ch) == "exact"
    assert T.t1_class(7, cls, pcl, ch) == "partial"
    assert T.t1_class(2, cls, pcl, ch) == "one_off_student"
    assert T.t1_class(99, cls, pcl, ch) == "one_off_teacher"
    assert T.t1_class(1, cls, pcl, ch) == "below"
    assert T.t1_class(10, cls, pcl, [(10, 1, 2, 3, 4, 99), (5, 3)]) == "below"
    assert T.t1_class(50, cls, pcl, ch) == "elsewhere"
    assert T.nearest(99, {1}, [(10, 1, 2, 3, 99)]) == "above"


@pytest.mark.parametrize("fa,fb,kind", [
    ({"raised", "connected"}, {"stopped_companion", "connected"}, "raises"),
    ({"raised", "connected"}, {"raised", "disconnected"}, "connects"),
    ({"raised", "connected", "extra_narrator"}, {"raised", "connected"}, "adds_narrator"),
    ({"raised", "connected"}, {"raised", "connected"}, None),
    ({"stopped_companion"}, {"raised"}, None),
])
def test_what_a_version_adds(fa, fb, kind):
    assert T.adds(fa, fb) == kind


def test_t3_excess_is_the_observed_share_minus_the_placebos():
    """Two against-majority verdicts and one majority one, each its own hadith: the excess is the observed shift share
    over the against-majority verdicts minus the placebo's over all live verdicts."""
    t = pd.DataFrame({
        "key": ["h1", "h2", "h3", "h4"],
        "d_c": [4, 2, 5, 0], "d_p": [3, 0, 5, 0],
        "am": [True, True, False, False], "maj": [False, False, True, False],
        "obs_num": [1.0, -0.5, 0.5, 0.0], "pl_am_num": [0.2, 0.0, -0.1, 0.0], "pl_am_den": [4, 2, 5, 0],
        "pl_all_num": [0.4, -0.2, 0.3, 0.0], "s": [0.25, 0.5, 0.9, 0.0]})
    out = T.t3_stats(t, T.Boot(t["key"], B=50, seed=3))
    assert out["n"] == 3 and out["n_against"] == 2 and out["n_majority"] == 1
    assert out["excess"]["point"] == pytest.approx((1.0 - 0.5) / 6 - (0.2 - 0.1) / 11)
    assert out["beyond_placebo"]["point"] == pytest.approx((1.0 - 0.5 + 0.5 - 0.4 + 0.2 - 0.3) / 11)
    assert out["agree_majority"]["point"] == pytest.approx(1.0)
    assert out["A"]["point"] == pytest.approx(8 / 11)
    assert out["E"]["point"] == pytest.approx((4 * 0.25 + 2 * 0.5 + 5 * 0.9) / 11)


# ------------------------------------------------------------------------------------------------ mapping

@pytest.mark.parametrize("route,up,rel", [
    ([1, 2], [1, 2], "full"),
    ([1, 2], [1, 2, 3], "exact"),
    ([1, 2], [1, 9, 2], "one_off"),
    ([1, 2, 3], [1, 3], "one_off"),
    ([1, 2], [1, 7], "one_off"),          # the route's second man dropped; the chain may run on above the route
    ([1, 2, 3], [1, 8, 9, 10], "teacher"),
    ([1, 2], [5, 2], None),
    ([None, 2], [5, 2], "full"),
])
def test_route_relation(route, up, rel):
    assert M.relation(route, up) == rel


def test_lines_are_vertex_disjoint():
    assert M.lines([]) == 0
    assert M.lines([["a", "b"], ["c", "d"]]) == 2
    assert M.lines([["a", "b"], ["a", "c"]]) == 1
    assert M.lines([["a", "b"], ["c", "b"], ["d", "e"]]) == 2


def test_when_a_chain_counts_for_a_critic(monkeypatch):
    monkeypatch.setattr(M.C, "critics", lambda: {"x": {"death": 300}})
    vc = pd.DataFrame({
        "written": [250, 350, 350, 350, 350, 350, None, 290],
        "copy": [False, True, False, False, False, False, False, False],
        "cites": [[], [], ["x"], [], [], [], [], []],
        "on_chain": [[], [], [], ["x"], [], [], [], ["x"]],
        "carrier_of": [[], [], [], [], ["v1"], [], [], []]})
    assert M.when(vc, "x").tolist() == ["horizon", "copy", "cites", "on_chain", "named_route", "later", "undated",
                                        "horizon"]
    off = M.when(vc, "x", citations=False, carriers=False).tolist()
    assert off[2] == "later" and off[4] == "later" and off[1] == "copy"


# ------------------------------------------------------------------------------------------------ linking

def test_a_run_of_continuing_cases_shares_one_link():
    cases = pd.DataFrame({
        "labelset": ["final"] * 4, "case_id": ["tk:0231", "tk:0232", "tk:0233", "tk:0235"],
        "work": ["tirmidhi_kabir"] * 4, "kind": ["case"] * 4,
        "opening": ["سألت محمدا", None, None, None],
        "text": ["سألت محمدا عن حديث", "قال وروي عن", "فقال الصحيح", "قال كذا"]})
    links = pd.DataFrame({
        "labelset": ["final"] * 4, "case_id": ["tk:0231", "tk:0232", "tk:0233", "tk:0235"],
        "confidence": ["high", "high", "ambiguous", "ambiguous"], "group_id": [11, 5, None, None],
        "companion_rawi": [1, 2, None, None], "version_id": [1, 2, None, None], "cluster_id": [1, 2, None, None],
        "reason": [None, None, "ambiguous", "ambiguous"], "evidence": [None, None, None, None]})
    out = L.runs(links, cases).set_index("case_id")
    assert out.at["tk:0233", "group_id"] == 5 and out.at["tk:0233", "confidence"] == "medium"
    assert out.at["tk:0233", "reason"] == "run"
    assert out.at["tk:0231", "group_id"] == 11                          # the case before the run keeps its own
    assert out.at["tk:0235", "confidence"] == "ambiguous"               # not consecutive: its own run, no link


# ------------------------------------------------------------------------------------------------ committed results

def test_frozen_files_are_as_frozen_or_as_amended():
    """The held-out results were computed with the frozen files. A change after the freeze must be recorded in
    amended.json with its decision (D217) and new hash; anything else fails."""
    f = json.loads((RES / "frozen.json").read_text())
    assert f["sha256"] and all((paths.ROOT / p).exists() for p in f["sha256"])
    status = dict(PH.check_frozen())
    assert "changed" not in status.values(), status
    am = json.loads((RES / "amended.json").read_text())["files"]
    assert set(am) <= set(f["sha256"]) and all(a["decision"] for a in am.values())


def test_flag_reads_numpy_booleans():
    assert T.flag(True) and T.flag(np.True_) and not T.flag(np.False_) and not T.flag(False)
    assert not T.flag(None) and not T.flag(float("nan"))


@pytest.mark.parametrize("dim,fa,fb,a_improves,b_improves", [
    ("raising", {"raised", "connected"}, {"stopped_companion", "connected"}, True, False),
    ("raising", {"raised", "stopped_companion"}, {"stopped_companion"}, False, False),   # partly stopped: neither
    ("connection", {"raised", "connected"}, {"raised", "disconnected"}, True, False),
    ("length", {"raised"}, {"raised", "extra_narrator"}, True, False),
    ("length", {"raised"}, {"raised"}, False, False),
])
def test_improved_forms(dim, fa, fb, a_improves, b_improves):
    assert PH.improves(dim, fa, fb) is a_improves
    assert PH.improves(dim, fb, fa) is b_improves


def test_direction_of_a_verdict():
    stopped, raised = {"stopped_companion"}, {"raised", "connected"}
    assert PH.direction_of("raising", stopped, [raised]) == "unimproved"
    assert PH.direction_of("raising", raised, [stopped]) == "improved"
    assert PH.direction_of("raising", raised, [raised]) is None
    assert PH.direction_of("raising", {"raised"}, [stopped, {"raised", "disconnected"}]) == "improved"
    long_, short = {"raised", "extra_narrator"}, {"raised"}
    assert PH.direction_of("length", short, [long_, {"raised", "extra_narrator", "disconnected"}]) == "improved"
    assert PH.direction_of("length", long_, [short]) == "unimproved"


def test_kappa_of_pairs():
    assert PH.kappa([("a", "a"), ("b", "b")]) == pytest.approx(1.0)
    assert PH.kappa([("a", "b"), ("b", "a")]) == pytest.approx(-1.0)
    assert PH.kappa([]) is None


@pytest.mark.parametrize("half", ["development", "held_out"])
def test_committed_results_score_every_prediction_on_every_label_set(half):
    r = json.loads((RES / f"{half}.json").read_text())
    assert set(r["sets"]) == {"final", "claude", "codex"}
    ok = {"met", "not met", "unclear", "too few"}
    for s, S in r["sets"].items():
        preds = S["T1"]["predictions"] + S["T2"]["scored"]["predictions"] + S["T3"]["predictions"]
        assert preds and all(p["score"] in ok for p in preds), s
        if half == "development":                                     # the gates are shown before the held-out run
            assert all(S[g]["pass"] for g in ("G1", "G2", "G3")), s
    assert all(p["score"] in ok for p in r["T6"]["predictions"])


def test_replication_study_is_encoded_before_its_run():
    y = yaml.safe_load((paths.ROOT / "labels" / "ilal" / "replication" / "little_2022.yaml").read_text())
    cl = y["conclusions"]["common_links"]
    assert cl["hub"]["name"] and len(cl["cl"]) == 6 and len(cl["pcl"]) == 6 and len(cl["not_cl"]) == 8
    r = json.loads((RES / "replication.json").read_text())
    assert [s["study"] for s in r["studies"]] == ["little_2022"]


def test_link_ties_ignore_posting_and_chain_order(monkeypatch):
    from types import SimpleNamespace

    config = dict(L.lcfg(), rare_words=1, text_candidates=1, min_score=0)
    monkeypatch.setattr(L, "lcfg", lambda: config)
    monkeypatch.setattr(L, "words_of_text", lambda *args: ["z", "a"])
    names = pd.DataFrame(columns=["confidence", "rawi_id", "role", "dispute", "pos", "key"])
    corpus = SimpleNamespace(
        idf={"z": 1, "a": 1}, post={"a": np.array([0]), "z": np.array([0])},
        by_word={"z": [3], "a": [2, 1]}, nv=1, group_start=np.array([0]),
        vweight=np.array([2]), group_pos={1: 0}, members={1: {7, 9}}, words={},
        chains={1: []}, vid=[10], cluster={10: "c1-10"}, tops={1: {9: 1, 7: 1}},
    )
    for _ in range(2):
        result = L.link_case(corpus, {"kind": "case", "opening": "a"}, names, set())
        assert (result["group_id"], result["companion_rawi"]) == (1, 7)
        corpus.by_word["a"].reverse()
        corpus.tops[1] = dict(reversed(corpus.tops[1].items()))
