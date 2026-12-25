"""The answer key (D273): what counts as a citation that checks out, the wording, the dating, the scoring, and that the
committed page says what the committed results say."""

import csv
import json

import pandas as pd
import pytest

from itibar import paths
from itibar.answer_key import base, citations, dating, marks, odds, reach, report, score, stats, strands, words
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


MALIK, ZUHRI, NAFI, MAMAR, JURAYJ, RAZZAQ, OTHERS, LATE, SOURCE, SECOND = range(21, 31)


@pytest.fixture
def two_cities(monkeypatch):
    """Mālik's book (1), ʿAbd al-Razzāq's (2), one early book without him (3) and a late one (4)."""
    died = {MALIK: 179, ZUHRI: 124, NAFI: 117, MAMAR: 154, JURAYJ: 150, RAZZAQ: 211, OTHERS: 198, LATE: 197, SOURCE: 94,
            SECOND: 98}
    corpus = make_corpus({m: {"rank_no": 2, "death": d} for m, d in died.items()},
                         {1: {"author_no": 1, "compiler_rawi": MALIK}, 2: {"author_no": 2, "compiler_rawi": RAZZAQ},
                          3: {"author_no": 3, "compiler_rawi": OTHERS}, 4: {"author_no": 4, "compiler_rawi": None}})
    chains = {1: ((MALIK, ZUHRI, SOURCE, COMPANION), "c1", 1, 1), 2: ((RAZZAQ, MAMAR, ZUHRI, SOURCE, COMPANION), "c1", 1, 2),
              3: ((RAZZAQ, JURAYJ, ZUHRI, SECOND, COMPANION), "c1", 1, 2), 4: ((MALIK, ZUHRI, SOURCE, COMPANION), "c2", 2, 1),
              5: ((OTHERS, ZUHRI, SOURCE, COMPANION), "c2", 2, 3), 6: ((MALIK, SECOND, COMPANION), "c3", 3, 1),
              7: ((RAZZAQ, MALIK, ZUHRI, SOURCE, COMPANION), "c2", 2, 2), 8: ((LATE, NAFI, COMPANION), "c3", 3, 3)}
    w = base.World(con=None, corpus=corpus, rawis={s: c[0] for s, c in chains.items()},
                   saying={s: c[1] for s, c in chains.items()}, group={s: c[2] for s, c in chains.items()},
                   book={s: c[3] for s, c in chains.items()}, hadith={s: s for s in chains},
                   year={1: 179, 2: 211, 3: 198, 4: 300}, compiler={1: MALIK, 2: RAZZAQ, 3: OTHERS},
                   books_of={MALIK: frozenset({1}), RAZZAQ: frozenset({2}), OTHERS: frozenset({3})})
    monkeypatch.setattr(reach, "settings", lambda: {
        "asked": MALIK, "books_to": 211, "teachers": {"zuhri": ZUHRI, "nafi": NAFI},
        "pupils": {"mamar": MAMAR, "ibn_jurayj": JURAYJ}, "collector": RAZZAQ, "collector_books": [2]})
    return w


def test_a_student_is_the_man_next_to_the_teacher(two_cities):
    w = two_cities
    assert reach.told_by(w, ZUHRI, {2}) == {2: (MAMAR, SOURCE), 3: (JURAYJ, SECOND), 7: (MALIK, SOURCE)}
    assert reach.told_by(w, ZUHRI, {2}, (MALIK,)) == {2: (MAMAR, SOURCE), 3: (JURAYJ, SECOND)}


def test_a_student_who_cannot_have_met_the_teacher_is_left_out(two_cities, monkeypatch):
    assert reach.told_by(two_cities, NAFI, {3}) == {8: (LATE, COMPANION)}
    monkeypatch.setattr(type(two_cities), "impossible", lambda self, teacher, student: student == LATE)
    assert reach.told_by(two_cities, NAFI, {3}) == {}


def test_who_else_has_it_from_him(two_cities):
    d = reach.parallels(two_cities)
    d = d[d["teacher"].eq("zuhri")].set_index("saying")
    assert d["his"].to_dict() == {"c1": True, "c2": True, "c3": False}
    assert d["apart"].to_dict() == {"c1": False, "c2": False, "c3": True}
    assert d["saying_both"].to_dict() == {"c1": True, "c2": False, "c3": False}    # his own chain in book 2 is not a parallel
    assert d["saying_any_pupil"].to_dict() == {"c1": True, "c2": True, "c3": False}
    assert d["saying_other_early"].to_dict() == {"c1": False, "c2": True, "c3": False}
    assert (d.loc["c1", "names_mamar"], d.loc["c1", "names_ibn_jurayj"]) == (True, False)


def test_chance_is_drawn_from_other_sayings_of_the_same_companion():
    """c1: ʿĀʾisha's, two men there, ʿUrwa in one of the two other sayings. c4: the only one from its companion."""
    aisha, anas, urwa, amra = 1, 2, 11, 12
    s = pd.DataFrame([(pool, q, c, m) for pool in ("malik", "any_book") for q, c, m in (
        ("c1", aisha, urwa), ("c2", aisha, urwa), ("c3", aisha, amra), ("c4", anas, anas))],
        columns=["pool", "saying", "companion", "man"])
    x = pd.DataFrame({"saying": ["c1", "c3", "c4"], "same": [True, True, True], "pupil": "mamar"})
    d = reach.by_companion(x, s, "any_book").set_index("saying")
    assert d["chance"].to_dict() == {"c1": 0.5, "c3": 0}                # c4 has nothing to be set against
    assert not d["open"].any()                                          # two men, and one of them has most
    more = pd.DataFrame([("any_book", f"d{m}", aisha, m) for m in (13, 14, 15)], columns=s.columns)
    d = reach.by_companion(x, pd.concat([s, more]), "any_book").set_index("saying")
    assert d.loc["c1", "chance"] == pytest.approx(0.2) and d["open"].all()


def test_whom_al_zuhri_names_for_each_companion(two_cities):
    d = reach.sources(two_cities)
    assert set(d.loc[d["pool"].eq("malik"), ["saying", "man"]].itertuples(index=False, name=None)) == {("c1", SOURCE), ("c2", SOURCE)}
    # not what ʿAbd al-Razzāq has through Mālik (chain 7)
    assert set(d.loc[d["pool"].eq("collector"), ["saying", "man"]].itertuples(index=False, name=None)) == {
        ("c1", SOURCE), ("c1", SECOND)}


def test_the_page_sets_the_same_source_against_the_same_companion():
    r = report.stored()["both"]["reach"]["informant"]
    assert "by_chance" not in r
    x = r["by_companion"]
    assert x["any_book"]["all"]["same"] == r["all"]                     # every comparison has a chance figure
    assert x["any_book"]["all"]["chance"]["rate"] == max(x[p]["all"]["chance"]["rate"] for p in x)     # the hardest
    assert 1.7 < r["all"]["rate"] / x["any_book"]["all"]["chance"]["rate"] < 2.3                     # "about twice"
    z = x["any_book"]
    assert z["open_and_named"]["same"]["sayings"] < z["open"]["same"]["sayings"] / 2    # "more than half name no companion"


def test_full_marks_hide_one_book_at_a_time(world, monkeypatch):
    monkeypatch.setattr(marks, "authors", lambda group: {"him": AUTHOR} if group == "whole" else {})
    assert marks.table(world).empty                        # one book: it cannot be done
    world.year[11], world.compiler[11], world.books_of[AUTHOR] = 180, AUTHOR, frozenset({10, 11})
    for s, q in ((7, "c1"), (8, "c4")):
        world.rawis[s], world.saying[s], world.group[s] = (AUTHOR, TEACHER, COMPANION), q, 1
        world.book[s], world.hadith[s] = 11, s
    fresh = base.World(**{k: getattr(world, k) for k in ("con", "corpus", "rawis", "saying", "group", "book", "hadith",
                                                         "year", "compiler", "books_of")})
    d = marks.table(fresh).set_index(["book_id", "saying"])["found"]
    assert d.to_dict() == {(10, "c1"): True, (11, "c1"): True, (11, "c4"): False}


def test_a_lone_strand_stops_being_lone_when_another_student_turns_up(world, monkeypatch):
    monkeypatch.setattr(strands, "authors", lambda group: {"him": AUTHOR} if group == "whole" else {})
    cited = base.citations(world, "him", AUTHOR)
    d = strands.table(world, cited, frozenset({20}))
    assert d["lone_in_his"].all() and d["lone_in_all"].all() and d["checks"].sum() == 1
    world.rawis[9], world.saying[9], world.group[9] = (OTHER, PUPIL, AUTHOR, TEACHER, COMPANION), "c1", 1
    world.book[9], world.hadith[9], world.year[30], world.compiler[30] = 30, 9, 260, OTHER
    fresh = base.World(**{k: getattr(world, k) for k in ("con", "corpus", "rawis", "saying", "group", "book", "hadith",
                                                         "year", "compiler", "books_of")})
    d = strands.table(fresh, cited, frozenset({20})).set_index("saying")
    assert d.loc["c1", "lone_in_his"].all() and not d.loc["c1", "lone_in_all"].any() and d.loc["c2", "lone_in_all"]


def test_a_rate_of_nothing_still_has_a_range():
    x = pd.DataFrame({"saying": list("abcdefghij"), "checks": [0] * 10})
    assert stats.rate(x)["high"] == 0
    assert stats.rate(x, edge=True)["high"] == pytest.approx(1 - 0.025 ** 0.1, abs=1e-4)


def test_the_matched_row_is_shown_and_does_not_change_the_scored_one():
    r = report.stored()
    x, y = score.score(r["B"])[0], score.score(r["B"], [score.MATCHED])[0]
    assert (x["id"], x["R"], y["R"]) == ("1a", "met", "unclear")
    assert y["low"] < 0.3 < y["high"]


def test_the_page_names_every_author_whose_full_marks_cannot_be_found():
    one = [report.NAMES[a].split(" (")[0] for a, x in report.stored()["both"]["marks"].items() if not x["full"]]
    text = " ".join(report.PAGE.read_text(encoding="utf-8").split())
    said = text[text.index("**For five men it cannot be done**"):]
    assert len(one) == 5 and all(n in said[:said.index("Even for Mālik")] for n in one)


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
    for name in ("words", "dating", "borrowing", "booklet", "per_book", "marks", "strands", "reach"):
        assert json.loads((d / "both" / f"{name}.json").read_text(encoding="utf-8"))
