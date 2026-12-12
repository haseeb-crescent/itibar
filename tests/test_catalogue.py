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
