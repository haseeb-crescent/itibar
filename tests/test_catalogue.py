"""Regression checks that do not require the private reading shelf."""

import re

import pandas as pd

from itibar.cases import case, catalogue
from itibar.ilal import replication


def test_catalogue_is_page_based_and_uses_one_filter_per_report():
    episodes = catalogue.episodes()
    assert {"fitr", "lie", "age", "adul", "ubada", "iqra", "ifk", "hud", "hijra"} <= episodes.keys()
    for slug, entries in episodes.items():
        first = entries[0][1]
        for d, c in entries:
            assert d["study"] == c_identifier(d)
            assert c["slug"] == slug
            assert set(c["groups"]) == set(first["groups"]) == set(c["examples"])
            assert c.get("companion") == first.get("companion")
            assert c["patterns"] == first["patterns"]
            assert not case.report_matcher(c, d)("")
            assert c["claims"] and d["depth"] and d["corpus"]
            for a in c["claims"]:
                assert isinstance(a["page"], int) and a["page"] > 0
                assert a["claim"] and "quote" not in a
                if a["type"] == "borrowed":
                    assert a["source"] and a["name"]
                if "pattern" in a:
                    re.compile(a["pattern"])


def c_identifier(d):
    return (replication.DIR / f"{d['study']}.yaml").resolve(strict=True).stem


def test_fitr_keeps_both_verbs_and_resolved_references_only():
    d, c = catalogue.episodes()["fitr"][0]
    frame = pd.DataFrame(
        {
            "version_id": [1, 2, 3, 4, 5, 6],
            "cmp_text": ["فرض زكاه الفطر صاعا", "امر بصدقه الفطر صاعا", "امر بزكاه الفطر قبل الصلاه", "", "", ""],
            "ref_target": [None, None, None, 2, 4, 1],
            "ref_resolved": [False, False, False, True, True, False],
        }
    )
    assert case.report_versions(frame, c, d) == {1, 2, 4, 5}


def test_chain_hub_ignores_companion_and_requires_branching():
    assert catalogue.hub({1: (0, 1, 2, 3), 2: (0, 1, 2, 4), 3: (0, 1, 5)}) == 2
    assert catalogue.hub({1: (0, 1, 2), 2: (0, 1, 3)}) is None
    assert catalogue.narrow((0, 1, 2, 3), 3, 2)
    assert not catalogue.narrow((0, 1, 2, 3), 3, 1)


def test_no_sign_and_unresolved_names_are_not_disagreements():
    rows = [
        {
            "slug": "x",
            "filtered": [("open", ""), ("agree", ""), ("no_sign", "")],
            "groups": [[1]],
            "studies": ["x"],
            "chains": 1,
            "title": "Test",
            "top": "X",
            "six": 0,
            "six_top": "No branching hub",
            "claims": [
                ["x", 1, "hub", "example", "open", ""],
                ["x", 2, "partial", "example", "agree", ""],
                ["x", 3, "borrowed", "example", "no_sign", ""],
            ],
        }
    ]
    table, levels, _ = catalogue.score_tables(rows, {"x": {"bundle": True, "dives": True}})
    assert "Leading hub | 1 | No equivalent test | 1" in table
    assert "Borrowing flag | 1 | 0/1" in table
    assert "Bundle and dives | 1 | — | 1/1" in levels


def test_shelf_page_checks_are_literal_and_reject_long_phrases():
    import pytest

    from itibar.cases.pages import check_claim

    check_claim("Two\nwords here", {"quote": "Two words"})
    with pytest.raises(ValueError):
        check_claim("Two words here", {"quote": "two words"})
    with pytest.raises(ValueError):
        check_claim("   ", {})
    with pytest.raises(ValueError):
        check_claim("a " * 11, {"quote": "a " * 11})


def test_compiler_witness_preserves_d220_and_excludes_copies(monkeypatch):
    from types import SimpleNamespace

    from itibar.cases import borrow as B

    # One original and two downstream versions with explicit copy links.
    core = case.core
    monkeypatch.setattr(
        core,
        "G",
        SimpleNamespace(
            units={"c": [(v, "r", "1", "", 1.0) for v in (10, 11, 12)]},
            texts={
                v: ("full", "single", [v], [v], [], None, ["1"], None if v == 10 else 10, "book", None)
                for v in (10, 11, 12)
            },
            path={10: (1, 2), 11: (1, 2, 3, 4), 12: (1, 2, 3, 5)},
            family={},
        ),
    )
    monkeypatch.setattr(core, "O", core.default_opts())
    registered = B.items_of("c")
    post = list(catalogue.compiler_items(registered, {(10, (0, 1, 2)): 3}))
    assert [(i.vid, i.path) for i in registered] == [(10, (0, 1, 2))]
    assert [(i.vid, i.path) for i in post] == [(10, (0, 1, 2, 3))]
    assert post[0].compiler == registered[0].compiler


def test_one_union_recomputes_leader_and_partial(monkeypatch):
    paths = {1: (0, 1, 2, 3), 2: (0, 1, 2, 4), 3: (0, 1, 2, 5), 4: (0, 1, 6, 7), 5: (0, 1, 6, 8)}
    after = catalogue.screened(paths, {"dates": {1}, "critic": {1, 2}, "borrowed": {3}})
    assert set(after) == {4, 5}
    assert (catalogue.hub(paths), catalogue.hub(after)) == (2, 6)
    e = object.__new__(catalogue.Episode)
    e.texts = pd.DataFrame({"chains": [[s] for s in paths]})
    e.filtered_texts = e.texts.iloc[3:]
    monkeypatch.setattr(e, "resolve_one", lambda x: 2 if x else None)
    monkeypatch.setattr(e, "paths_for", lambda texts: {s: paths[s] for ids in texts.chains for s in ids})
    for kind in ("hub", "partial"):
        claim = {"type": kind, "name": "pupil"}
        assert e.measure(claim)[0] == "agree"
        assert e.measure(claim, filtered=True)[0] == "different"


def test_network_fixture_recomputes_on_the_combined_chain_set():
    import pytest

    from itibar import paths

    directory = paths.OUT_DIR / "network_units"
    if not (directory / "tightened_link_moves.parquet").exists():
        pytest.skip("make ci supplies the network-unit fixture")
    moves = pd.read_parquet(
        directory / "tightened_link_moves.parquet",
        filters=[("scope", "=", "corpus"), ("unit", "=", "C"), ("k", "=", 2)],
    )
    changed = moves[(moves.removal == "combined") & (moves.n_removed > 0)]
    cluster = changed.sort_values("n_chains", ascending=False).iloc[0].cluster_id
    drops = {row.removal: set(row.removed_sanads) for row in moves[moves.cluster_id == cluster].itertuples()}
    combined = drops.pop("combined")
    ids = pd.read_parquet(
        directory / "chains.parquet",
        columns=["sanad_id"],
        filters=[("cluster_id", "=", cluster), ("unit", "=", "C")],
    ).sanad_id
    paths_by_id = case.core._paths(paths.PARQUET_DIR, paths.OUT_DIR / "network")
    face = {s: (0, *paths_by_id[s]) for s in ids if s in paths_by_id}
    expected = {s: p for s, p in face.items() if s not in combined}
    actual = catalogue.screened(face, drops)
    assert actual == expected and len(actual) < len(face)
    assert catalogue.hub(actual) == catalogue.hub(expected)


def test_two_recensions_of_one_compiler_cannot_supply_a_diagnostic():
    import numpy as np

    from itibar.cases import borrow as B

    features = np.ones((3, 1))
    labels = np.array([0, 0, 1])

    def score(second):
        return B.branch_scores(features, np.array([2.0]), labels, np.array([1, second, 3]), 2, 0.5)[0]

    assert score(1) == 0
    assert score(2) > B.m3()
