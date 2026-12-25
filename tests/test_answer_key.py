"""The answer key (D273): what counts as a citation that checks out, the wording, the dating, the scoring, and that the
committed page says what the committed results say."""

import csv
import json

import pandas as pd
import pytest

from itibar import paths
from itibar.answer_key import base, citations, dating, odds, report, score, stats, words
from tests.synthetic import make_corpus

COMPANION, TEACHER, AUTHOR, PUPIL, LATER, FELLOW, OTHER = 11, 12, 13, 14, 15, 16, 17


@pytest.fixture
def world():
    """An author with one book (10, year 180) and a later compiler with another (20, year 250)."""
    people = {COMPANION: {"rank_no": 1, "death": 60}, TEACHER: {"rank_no": 2, "death": 120},
              AUTHOR: {"rank_no": 1, "death": 180}, PUPIL: {"rank_no": 10, "death": 220},
              LATER: {"rank_no": 2, "death": 250}, FELLOW: {"rank_no": 2, "death": 175}, OTHER: {"rank_no": 2, "death": 125}}
    corpus = make_corpus(people, {10: {"author_no": 1, "compiler_rawi": AUTHOR}, 20: {"author_no": 2, "compiler_rawi": LATER}})
    chains = {1: ((AUTHOR, TEACHER, COMPANION), "c1", 1, 10),           # the author's own book
              2: ((LATER, PUPIL, AUTHOR, TEACHER, COMPANION), "c1", 1, 20),   # the same saying, same teacher
              3: ((LATER, PUPIL, AUTHOR, OTHER, COMPANION), "c1", 1, 20),     # the same saying, another teacher
              4: ((LATER, PUPIL, AUTHOR, TEACHER, COMPANION), "c2", 1, 20),   # another saying on the theme
              5: ((LATER, FELLOW, TEACHER, COMPANION), "c1", 1, 20),          # a fellow pupil
              6: ((LATER, PUPIL, AUTHOR, TEACHER, COMPANION), "c3", 2, 20)}   # nothing of the kind
    return base.World(con=None, corpus=corpus, rawis={s: c[0] for s, c in chains.items()},
                      saying={s: c[1] for s, c in chains.items()}, group={s: c[2] for s, c in chains.items()},
                      book={s: c[3] for s, c in chains.items()}, hadith={s: s for s in chains}, year={10: 180, 20: 250},
                      compiler={10: AUTHOR, 20: LATER}, books_of={AUTHOR: frozenset({10}), LATER: frozenset({20})})


def test_halves_are_fixed_and_near_even():
    ids = [f"c1-{i}" for i in range(4000)]
    assert [base.half_of(x) for x in ids[:6]] == [base.half_of(x) for x in ids[:6]]
    assert 0.46 < sum(base.half_of(x) == "A" for x in ids) / len(ids) < 0.54


def test_a_citation_is_marked_against_the_authors_own_book(world):
    d = base.citations(world, "nobody", AUTHOR).set_index("sanad_id")
    assert list(d.index) == [2, 3, 4, 6]
    assert d["checks"].tolist() == [True, False, False, False]
    assert d["saying_held"].tolist() == [True, True, False, False]
    assert d["theme_checks"].tolist() == [True, False, True, False]
    assert d["direct"].all() and set(d["band"]) == {"abandoned"} and set(d["student"]) == {PUPIL}


def test_a_chain_through_another_compiler_is_not_direct(world):
    world.books_of[PUPIL] = frozenset({30})
    assert not base.citations(world, "nobody", AUTHOR)["direct"].any()


def test_fellow_pupils_miss_the_author(world):
    b = base.fellow_pupils(world, AUTHOR, 25)
    assert b[["sanad_id", "pupil", "teacher", "checks"]].values.tolist() == [[5, FELLOW, TEACHER, True]]
    assert base.fellow_pupils(world, AUTHOR, 2).empty


def test_likeness_and_the_vote():
    a, b, c = "one two three four".split(), "one two three five".split(), "one two three four six".split()
    assert words.likeness(a, a) == 1 and words.likeness(a, b) == 0.75
    assert words.contained(a, c) == 1 and words.likeness(a, c) < 1
    assert words.rebuild([tuple(a), tuple(b), tuple(c)], [1, 1, 1]) == tuple(a)
    assert words.rebuild([tuple(b)], [1]) == tuple(b)


def test_a_date_is_right_only_if_he_died_in_time(world):
    assert dating.outcome(world, [], 180)[0] == "silent"
    assert dating.outcome(world, [AUTHOR, PUPIL], 180) == ("right", AUTHOR, 180)
    assert dating.outcome(world, [PUPIL], 180) == ("late", PUPIL, 220)


def test_verdicts():
    x = {"value": 0.4, "low": 0.35, "high": 0.45}
    assert score.verdict(x, 0.3, score.INF) == "met"
    assert score.verdict(x, 0.5, score.INF) == "not met"
    assert score.verdict(x, 0.38, score.INF) == "unclear"
    assert score.same({"value": 1.0, "low": 0.9, "high": 1.1}) == "met"
    assert score.same({"value": 0.9, "low": 0.5, "high": 1.5}) == "unclear"
    assert score.same({"value": 2.0, "low": 1.5, "high": None}) == "not met"


def test_a_ratio_to_nothing_has_no_value():
    x = pd.DataFrame({"saying": list("abcdef"), "checks": [1, 1, 1, 0, 0, 1]})
    y = pd.DataFrame({"saying": list("ghijkl"), "checks": [0] * 6})
    assert stats.difference(x, y, ratio=True)["value"] is None
    assert stats.difference(x, y)["value"] == pytest.approx(4 / 6, abs=1e-4)


def test_per_book_counts_sayings_not_chains():
    d = pd.DataFrame({"author": "a", "direct": True, "book_id": 1, "saying": ["x", "x", "y"], "checks": [False, True, False],
                      "saying_held": [True, True, False], "theme_held": True})
    r = citations.per_book(d, "a", [1])["1"]
    assert (r["checks"]["n"], r["checks"]["rate"], r["theme_held"]["rate"]) == (2, 0.5, 1)


def test_the_committed_page_and_odds_say_what_the_results_say(tmp_path):
    r = report.stored()
    assert report.OUT.read_text(encoding="utf-8") == report.fill(report.PAGE.read_text(encoding="utf-8"), r)
    odds.write(odds.rows(r), tmp_path / "odds.csv")
    assert (tmp_path / "odds.csv").read_bytes() == (report.DATA / "odds.csv").read_bytes()
    rows = list(csv.DictReader((report.DATA / "odds.csv").open(encoding="utf-8")))
    assert len({x["id"] for x in rows}) == len(rows) > 100
    assert all(0 <= float(x["rate"]) <= 1 for x in rows)


def test_the_fixture_run():
    d = paths.OUT_DIR / "answer_key"
    if not (d / "both" / "citations.json").exists():
        pytest.skip("make ci-answer-key makes these")
    halves = [pd.read_parquet(d / h / "citations.parquet") for h in "AB"]
    assert all(len(x) and {base.half_of(q) for q in x["saying"]} == {h} for x, h in zip(halves, "AB"))
    r = json.loads((d / "both" / "citations.json").read_text(encoding="utf-8"))
    both = pd.concat(halves)
    both = both[both["direct"] & both["author"].isin(base.authors("whole"))]
    assert r["pooled"]["n"] == len(both)
    assert r["pooled"]["rate"] == pytest.approx(both["checks"].mean(), abs=1e-4)
    for name in ("words", "dating", "borrowing", "booklet", "per_book"):
        assert json.loads((d / "both" / f"{name}.json").read_text(encoding="utf-8"))
