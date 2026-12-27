"""The lost teachers: the vote and who carries each word, hiding a student and a road, the printed range, the search for a
sheet's report, how a chain grows, the shelves, and the pages against the results."""

import json

import numpy as np
import pandas as pd
import pytest

from itibar import paths
from itibar.answer_key import base as key
from itibar.answer_key.words import Version, likeness
from itibar.lost_teachers import base, climb, closest, names, pages, sheets, shelves, tally, texts, trial, vote
from itibar.lost_teachers import report as written
from tests.synthetic import make_corpus

PROPHET_COMPANION, OTHER_COMPANION, SOURCE, TEACHER, A, B, C, D, LOW1, LOW2, FELLOW = 11, 21, 12, 13, 14, 15, 16, 17, 18, 19, 20


def t(s: str) -> tuple[str, ...]:
    return tuple(s.split())


def world(chains: dict, people=None):
    folk = {PROPHET_COMPANION: {"rank_no": 1, "death": 60}, OTHER_COMPANION: {"rank_no": 1, "death": 60},
            SOURCE: {"rank_no": 2, "death": 95},
            TEACHER: {"rank_no": 2, "death": 124}, A: {"rank_no": 2, "death": 150}, B: {"rank_no": 2, "death": 155},
            C: {"rank_no": 8, "death": 160}, D: {"rank_no": 2, "death": 300, "birth": 240}, LOW1: {"rank_no": 2, "death": 200},
            LOW2: {"rank_no": 2, "death": 205}, FELLOW: {"rank_no": 2, "death": 130}} | (people or {})
    corpus = make_corpus(folk, {10: {"author_no": 1}, 20: {"author_no": 2}})
    return key.World(con=None, corpus=corpus, rawis={s: c[0] for s, c in chains.items()},
                     saying={s: c[1] for s, c in chains.items()}, group={s: 1 for s in chains}, book={s: 20 for s in chains},
                     hadith={s: s for s in chains}, year={20: 250}, compiler={}, books_of={})


UP = (TEACHER, SOURCE, PROPHET_COMPANION)


@pytest.fixture
def told():
    chains = {1: ((A, *UP), "q"), 2: ((LOW1, B, *UP), "q"), 3: ((LOW2, B, *UP), "q"), 4: ((C, *UP), "q"),
              5: ((FELLOW, SOURCE, PROPHET_COMPANION), "q"), 6: ((D, *UP), "q")}
    w = world(chains)
    V = {1: Version(1, (1,), t("one two three four")), 2: Version(2, (2,), t("one two three five")),
         3: Version(3, (3,), t("one two three five")), 4: Version(4, (4,), t("one two extra words here three four")),
         5: Version(5, (5,), t("other text of the same thing")), 6: Version(6, (6,), t("one two three four"))}
    lines = base.Lines(w, V)
    return lines, lines.told([TEACHER])[TEACHER]


def test_the_vote_keeps_what_most_have_and_says_who_has_it():
    x = [t("a b c d"), t("a b x d"), t("a b c d e")]
    cols = vote.lay_out(x, [1, 1, 1])
    got = vote.decide(cols, [1, 1, 1], 0.5)
    assert tuple(w for _, w, _ in got if w) == t("a b c d")
    c = next(c for c, w, _ in got if w == "c")
    assert sorted(c.words["c"]) == [0, 2] and c.words["x"] == [1]


def test_a_stock_swap_lends_its_vote():
    x = [t("he said go"), t("then-said he go"), t("he told go")]
    swaps = {"said": frozenset({"told"}), "told": frozenset({"said"})}
    plain = vote.decide(vote.lay_out(x, [1] * 3), [1] * 3, 0.6)
    lent = vote.decide(vote.lay_out(x, [1] * 3, swaps), [1] * 3, 0.6, swaps)
    assert not {"said", "told"} & {w for _, w, _ in plain}
    assert {"said", "told"} & {w for _, w, _ in lent}


def test_the_layout_does_not_depend_on_the_order_of_the_versions():
    x = [t("a b c d e f"), t("a c d x f"), t("b c d e f g"), t("a b d e f")]
    first = vote.best(vote.lay_out(x, [1] * 4), [1] * 4, x, [0.3, 0.5])[1]
    for p in ([3, 1, 0, 2], [2, 3, 1, 0]):
        y = [x[i] for i in p]
        assert vote.best(vote.lay_out(y, [1] * 4), [1] * 4, y, [0.3, 0.5])[1] == first


def test_students_are_named_men_who_can_have_met_him(told):
    lines, x = told
    assert set(x.by["q"]) == {A, B, C}                  # D died in 300, and the fellow pupil never names the teacher
    assert x.by["q"][B] == [2, 3]
    assert x.names[1] == {SOURCE}


def test_a_hidden_student_takes_every_version_of_his_with_him(told):
    _, x = told
    x.shared[1] = frozenset({A, B})
    assert set(x.without("q", frozenset({B}))) == {C}


def test_a_student_with_students_of_his_own_has_more_say(told):
    lines, x = told
    vids, who, weight = texts.says(lines, TEACHER, x.by["q"])
    say = {p: sum(z for z, q in zip(weight, who) if q == p) for p in set(who)}
    assert say[A] == say[C] == 1 and say[B] == pytest.approx(2 ** 0.5)


def test_the_page_says_what_all_agree_on_and_what_was_left_out(told):
    lines, x = told
    r = texts.rebuild(lines, TEACHER, x.by["q"])
    d = texts.detail(r, {v: lines.V[v].words for v in r.versions}, lines.V, {})
    assert d["words"][:3] == list(t("one two three")) and d["agreed"][:3] == [True] * 3
    assert d["agreed"][3] is False and {z["text"] for z in d["lost"][3]} | {d["words"][3]} == {"four", "five"}
    assert d["passages"] == []                           # one student only: no marked alternative


def test_a_passage_that_two_students_have_is_kept_beside_the_text():
    chains = {i: ((p, *UP), "q") for i, p in enumerate((A, B, C, LOW1, LOW2), 1)}
    w = world(chains)
    long, short = t("a b k l m n c d"), t("a b c d")
    V = {i: Version(i, (i,), long if i <= 2 else short) for i in chains}
    lines = base.Lines(w, V)
    r = texts.rebuild(lines, TEACHER, lines.told([TEACHER])[TEACHER].by["q"])
    d = texts.detail(r, {v: V[v].words for v in V}, V, {})
    assert r.words == short and [p["text"] for p in d["passages"]] == ["k l m n"] and d["passages"][0]["after"] == 2


# ---------------------------------------------------------------- the version really told

def test_the_closest_version_is_chosen_with_one_vote_for_each_student():
    x = [t("a b c d"), t("a b c e"), t("a b x y z"), t("a b x y z"), t("a b x y z")]
    V = {i: Version(i, (i,), w) for i, w in enumerate(x)}
    assert closest.pick(V, [0, 1, 2, 3, 4], [A, B, C, C, C]) in (0, 1)          # one man in three books is still one man
    assert closest.pick(V, [0, 1, 2, 3, 4], [A, B, C, LOW1, LOW2]) in (2, 3, 4)


def test_the_text_runs_from_its_opening_words_to_its_last():
    parts = [["blessing", 1, 10], ["formula", 11, 20], ["blessing", 20, 21], ["quoted", 23, 60], ["blessing", 61, 62], ["remark", 63, 80]]
    assert closest.whole(parts, 23, 60) == (11, 62)              # neither the blessing that ends the chain nor the remark after it
    assert closest.whole([["quoted", 5, 9]], 5, 9) == (5, 9)


def test_bold_marks_only_what_every_student_has(told):
    lines, x = told
    r = texts.rebuild(lines, TEACHER, x.by["q"])
    k = closest.pick(lines.V, r.versions, r.student_of)
    held = closest.held(r, k, {})
    words = lines.V[r.versions[k]].words
    assert len(held) == len(words) and [w for w, ok in zip(words, held) if ok] == list(t("one two three"))
    text = "one two, * three four"
    at = [(0, 3), (4, 7), (11, 16), (17, 21)]
    assert closest.runs(text, at, [True, True, True, False]) == [[0, 16]]
    assert closest.runs(text.replace("*", "x"), at, [True, True, True, False]) == [[0, 7], [11, 16]]     # x was not counted


def test_a_much_longer_telling_is_marked():
    assert closest.apart(37, 21) == "longer" and closest.apart(11, 24) == "shorter" and closest.apart(20, 24) == ""
    assert closest.apart(6, 4) == ""                             # half as long again, and only two words


def test_seams_count_neighbours_that_nobody_has():
    V = {1: Version(1, (1,), t("a b c")), 2: Version(2, (2,), t("x y"))}
    r = texts.Rebuilt(t("a c x"), .5, [1, 2], [A, B], [1, 1], [], 1.0)
    assert closest.seams(r, V) == (2, 1)                         # a c: apart in the first version; c x: no version has both


def test_the_harder_comparison_adds_up():
    d = pd.DataFrame({"saying": list("abcd"), "likeness": [.5, .6, .7, .8], "closest": [.4, .7, .7, .6]})
    x = closest.against(d, "saying")
    assert x["gap"]["rate"] == .05 and (x["voted"]["rate"], x["real"]["rate"], x["same"]["rate"]) == (.5, .25, .25)


def test_the_harder_comparison_uses_the_scored_runs_as_they_are():
    r = written.stored()
    hard = r["both"]["harder"]
    for p in written.PERIODS:
        assert hard["B"][p]["gap"]["n"] == r["B"]["trial"]["by_period"][p]["likeness"]["n"]
    for k in written.KINDS:
        a, b = hard["sheets"][k]["likeness"], r["both"]["sheets"][k]["likeness"]
        assert (a["n"], a["rate"]) == (b["n"], b["rate"])


def test_every_text_has_a_version_somebody_told():
    d = pd.read_parquet(pages.DATA / "texts.parquet", columns=["closest_text", "closest_marks", "closest_student", "student_ids", "closest_hadith", "closest_book"])
    assert d["closest_text"].str.len().gt(0).all() and d["closest_hadith"].gt(0).all()
    assert all(p in ps for p, ps in zip(d["closest_student"], d["student_ids"]))
    for x, m in zip(d["closest_text"].head(3000), d["closest_marks"]):
        at = [z for ab in json.loads(m) for z in ab]
        assert at == sorted(at) and (not at or at[-1] <= len(x))


def test_fellow_pupils_never_touch_the_teacher(told):
    lines, x = told
    f = trial.fellows(lines, {"q": [1, 2, 3, 4, 5, 6]}, TEACHER, "q", frozenset({SOURCE}))
    assert f == {SOURCE: {FELLOW: [5]}}


def test_differences_add_up():
    same, swap, other, mine, his = trial.differences(t("a b c d"), t("a x d e"), {"b": frozenset({"x"}), "x": frozenset({"b"})})
    assert same + swap + other + his == 4 and same + swap + other + mine == 4 and swap == 1


def test_the_printed_range_covers_what_it_should():
    rng = np.random.default_rng(1)
    n = 4000
    d = pd.DataFrame({"man": 1, "saying": [f"s{i}" for i in range(n)], "period": "died by 130", "left": rng.integers(1, 12, n),
                      "fit": rng.random(n)})
    d["likeness"] = np.clip(d["fit"] * 0.6 + rng.normal(0.2, 0.08, n), 0, 1)
    e = trial.Expected(d.iloc[:2000])

    class N:
        death = {1: 120}
    c = trial.covered(d.iloc[2000:], e, N)
    assert 0.76 < c["inside"].mean() < 0.84
    assert e.of(120, 4, 0.95)["middle"] > e.of(120, 4, 0.05)["middle"]


def test_luck_is_judged_given_the_companion():
    chains = {}
    for k in range(4):                                   # four sayings from one companion, always through the same man
        chains[10 * k + 1] = ((A, *UP), f"q{k}")
        chains[10 * k + 2] = ((B, *UP), f"q{k}")
    w = world(chains)
    V = {s: Version(s, (s,), t("a b c d")) for s in chains}
    lines = base.Lines(w, V)
    d = names.pairs(w, lines.told([TEACHER]), lines)
    assert d["same"].all() and (d["chance"] == 1).all() and (d["above"] == 0).all()


# ---------------------------------------------------------------- the sheets

def marker(chains, words, kinds, monkeypatch, tmp_path):
    w = world(chains)
    monkeypatch.setattr(sheets.paths, "OUT_DIR", tmp_path)           # no extra tables

    class Con:
        def execute(self, *a):
            return self

        def fetchall(self):
            return [(s, k) for s, k in kinds.items()]
    w.con = Con()
    V = {s: Version(s, (s,), x) for s, x in words.items()}
    d = pd.DataFrame({"man": 1, "saying": [f"s{i}" for i in range(300)], "period": "died by 130", "left": [1, 2, 3] * 100,
                      "fit": np.linspace(0, 1, 300), "likeness": np.linspace(0, 1, 300)})
    return sheets.Marker(w, V, trial.Expected(d), {TEACHER})


FILLER = {100 + i: t(f"f{i} g{i} h{i} i{i} common words") for i in range(12)}


@pytest.fixture
def mark(monkeypatch, tmp_path):
    chains = {1: ((LOW1, A, *UP), "q"), 2: ((B, *UP), "q"), 3: ((C, *UP), "q"), 4: ((FELLOW, SOURCE, PROPHET_COMPANION), "q"),
              5: ((B, TEACHER), "z")}
    chains |= {s: ((FELLOW, SOURCE, OTHER_COMPANION), f"f{s}") for s in FILLER}
    words = {1: t("kin mercy throne rope cut join"), 2: t("kin mercy throne rope cut"), 3: t("kin mercy throne rope tie"),
             4: t("kin mercy hung upon rope cut"), 5: t("tax magians hajar took")} | FILLER
    return marker(chains, words, {1: 1, 2: 1, 3: 1, 4: 1, 5: 3}, monkeypatch, tmp_path)


def sheet(reports, road=(A,)):
    return sheets.Sheet("s", "papyrus", "a page", TEACHER, frozenset(road), 200, "an edition", reports)


def report(words, level="prophet", nm=(SOURCE, PROPHET_COMPANION), torn=False):
    return sheets.Report("s", "1", "1", TEACHER, nm, level, " ".join(words), torn, words=words)


def test_the_road_is_hidden_and_the_report_is_found_without_it(mark):
    r = report(t("kin mercy throne rope cut join"))
    d = mark.mark(sheet([r]), r)
    assert d["found"] and d["students"] == 2 and d["best"] == 2          # not version 1, which is the sheet's own road
    assert d["likeness"] == pytest.approx(likeness(r.words, d["rebuilt"].split()))
    assert d["fellows"] < d["likeness"] and d["same_name"] is True
    assert d["later_best"] == d["later_worst"] == "prophet" and d["only_better"] is False


def test_a_report_nobody_has_from_him_is_not_found(mark):
    d = mark.mark(sheet([]), report(t("camels graze beside distant wells")))
    assert not d["found"] and not d["found_anywhere"]


def test_a_chain_that_grew_is_seen_and_one_that_did_not_is_too(mark):
    grew = mark.mark(sheet([]), report(t("kin mercy throne rope cut join"), "prophet, broken", (0,)))
    assert grew["only_better"] is True and grew["same_name"] is None
    kept = mark.mark(sheet([]), report(t("tax magians hajar took"), "later", ()))
    assert kept["found"] and kept["only_better"] is False and kept["later_worst"] == "later"


def test_a_torn_report_is_marked_on_the_words_it_has(mark):
    d = mark.mark(sheet([]), report(t("kin mercy throne rope cut missing"), torn=True))
    has = set(d["rebuilt"].split())
    assert d["usable"] and d["found"] and d["likeness"] == pytest.approx(len(has & set(t("kin mercy throne rope cut missing"))) / 6)
    assert not mark.mark(sheet([]), report(t("kin mercy"), torn=True))["usable"]


def test_a_sheets_text_is_read_like_our_versions():
    assert sheets.body("قال رسول الله صلى الله عليه وسلم: لا تقاطعوا ولا تدابروا") == ("لا", "تقاطعوا", "ولا", "تدابروا")


# ---------------------------------------------------------------- the shelves

def test_places_are_pooled_and_a_region_gives_way_to_its_city():
    assert shelves.places("الشام ، المدينة") == ["Syria, no city given", "Medina"] or \
        shelves.places("الشام ، المدينة") == ["Medina", "Syria, no city given"]
    assert shelves.places("دمشق ، الشام") == ["Damascus"]
    assert shelves.places("بنانة") == ["elsewhere"] and shelves.places(None) == []


def test_the_odds_are_the_answer_keys():
    assert shelves.odds_row(5, "trusted") == "cite.students.3+.trusted"
    assert shelves.odds_row(1, "none") == "cite.students.1"
    assert 0.8 < float(shelves.odds()["cite.students.3+.trusted"]["rate"]) < 0.83


def test_what_stood_on_a_citys_shelf_by_a_year():
    d = pd.DataFrame({"teacher": [1, 2, 3], "saying": ["a", "a", "b"], "died": [120, 148, 160], "places": [["Kufa"], ["Kufa", "Basra"], ["Kufa"]],
                      "several_places": [False, True, False], "students": [1, 4, 5], "odds": [.6, .8, .8], "legal": [True, True, False],
                      "line": ["one student", "several students", "several students"]})
    x = shelves.standing(d, "Kufa", 150)
    assert x["saying"].tolist() == ["a"] and x["teacher"].tolist() == [2] and x["teachers_there"].tolist() == [2]
    c = shelves.by_city(d).set_index(["place", "quarter"])
    assert c.loc[("Kufa", 150), "several students"] == 1 and c.loc[("Kufa", 150), "several students, teacher of one place"] == 0
    assert shelves.quarter(150) == 150 and shelves.quarter(151) == 175


def test_the_chapters_of_the_law_exist():
    assert len(set(base.cfg()["legal"])) == len(base.cfg()["legal"]) > 50


# ---------------------------------------------------------------- the transcriptions

def test_a_report_can_have_a_road_of_its_own(mark):
    r = report(t("kin mercy throne rope cut join"))
    alone = sheets.Report(**{**r.__dict__, "road": frozenset({A})})
    assert mark.mark(sheet([], road=()), alone)["students"] == mark.mark(sheet([]), r)["students"] == 2
    assert mark.mark(sheet([], road=()), r)["students"] == 3


def test_every_transcribed_sheet_can_be_read():
    got = sheets.load()
    assert len(got) == 24 and len({s.id for s in got}) == 24
    for s in got:
        assert s.edition and s.reports and s.written < 400
        assert s.road or all(r.road or r.note or s.kind in ("collection", "yardstick") for r in s.reports), s.id
        assert len({r.no for r in s.reports}) == len(s.reports), s.id
        for r in s.reports:
            assert r.page and r.text.strip() and not (r.road | s.road) & {r.teacher, 1131, 30000, 30001, 30002}, (s.id, r.no)


# ---------------------------------------------------------------- the climb

def text(man, teacher, words, unit="q", companion=9, above=(), below=(), own=(101, 102)):
    return climb.Text(unit, companion, teacher, man, {p: [p] for p in own}, frozenset({teacher, companion, *above}), frozenset(below),
                      frozenset({1}), 2.0, tuple(words))


def test_only_men_who_could_be_independent_are_set_against_each_other():
    a = text(1, 50, "x y z".split())
    assert climb.related(a, text(2, 50, "x y".split()), "after") == "same"
    assert climb.related(a, text(2, 51, "x y".split()), "after") == "other"
    assert climb.related(a, text(1, 51, "x y".split()), "after") is None                    # one man twice
    assert climb.related(a, text(2, 50, "x".split(), below=(1,)), "after") is None          # the other's student
    assert climb.related(a, text(2, 51, "x".split(), above=(50,)), "after") is None         # his teacher had it from the same man
    assert climb.related(a, text(2, 51, "x".split(), above=(50,)), "companion") == "other"


def test_pairs_are_only_compared_inside_one_companion():
    d = pd.DataFrame([("q", 1, True, .9), ("q", 2, False, .1), ("r", 1, True, .6), ("r", 1, False, .4), ("r", 2, True, .5), ("r", 2, False, .5)],
                     columns=["unit", "group", "same", "likeness"])
    v = climb.votes(d)
    assert v["saying"].tolist() == ["r"] and v["gap"].iloc[0] == pytest.approx(.1) and v["nearer"].iloc[0] == 1


def test_a_gap_goes_when_the_teachers_are_false():
    rng, ts = np.random.default_rng(1), []
    for q in range(120):
        for k, teacher in enumerate((50, 50, 51, 51)):
            own = [f"t{teacher}w{i}" for i in range(6)]                    # what the shared teacher gives them
            ts.append(text(10 * q + k, teacher, [*own, *(f"c{i}" for i in range(6)), *(f"n{rng.integers(99)}" for _ in range(3))], unit=f"q{q:03d}"))
    v = climb.votes(climb.pairs(ts, "after"))
    assert v["nearer"].mean() == 1 and v["gap"].mean() > .3
    none = climb.swapped(ts, "after", 1.0, 10)
    assert abs(none["gap"].mean()) < .03 and none["nearer"].mean() < .6
    half = climb.swapped(ts, "after", 0.5, 10)
    assert .05 < half["gap"].mean() < v["gap"].mean()


def test_length_is_evened_out():
    """The shared teacher does nothing here: texts of his students are only shorter, and short texts are more alike."""
    rng, rows = np.random.default_rng(2), []
    for q in range(200):
        for same in (True, False):
            for _ in range(3):
                n = rng.integers(5, 15) if same else rng.integers(10, 30)
                rows.append((f"q{q}", 0, same, 1 - .1 * np.log(n) + rng.normal(0, .02), n, 0.0, 2.0, 2, 2))
    d = pd.DataFrame(rows, columns=["unit", "group", "same", "likeness", "words", "apart_in_length", "links", "own", "own_least"])
    assert climb.votes(d)["gap"].mean() > .05
    e = climb.evened(d)
    assert e["low"] < .005 and abs(e["value"]) < .01


# ---------------------------------------------------------------- the report

def test_the_committed_pages_say_what_the_results_say():
    for path, text in written.pages(written.stored()).items():
        assert path.read_text(encoding="utf-8") == text, path


def test_a_missing_figure_stops_the_page():
    with pytest.raises(KeyError):
        written.fill("{both:counts>no_such_thing|n}", written.stored())
    with pytest.raises(ValueError):
        written.fill("{C:counts>teachers|n}", written.stored())


def test_small_figures_keep_their_places_and_nothing_is_minus_nought():
    assert written.span({"rate": 0.0131, "low": 0.0119, "high": 0.0145}, written.signed) == "+0.013 (+0.012 to +0.015)"
    assert written.signed(-0.001) == "0.00" and written.signed(-0.03) == "−0.03"
    assert written.of({"rate": 0.2857, "n": 14}) == "4 of 14 (29%)" and written.of({"rate": None, "n": 0}) == "–"


def test_every_hand_reading_points_at_a_report():
    at = {(r.sheet, r.no) for s in sheets.load() for r in s.reports}
    near = pd.read_csv(tally.LABELS / "read_by_eye.csv", dtype={"no": str})
    grown = pd.read_csv(tally.LABELS / "grown.csv", dtype={"no": str})
    for d in (near, grown):
        assert set(zip(d["sheet"], d["no"])) <= at
        assert not d.duplicated(["sheet", "no"] + (["direction"] if "direction" in d else [])).any()
    assert set(near["reading"]) == {"same report", "different", "unsure"}
    assert set(grown["reading"]) <= set(written.READING) and set(grown["later_versions"]) == {"all", "some"}


def test_every_reading_names_the_model_that_made_it():
    for f in ("read_by_eye", "grown"):
        assert pd.read_csv(tally.LABELS / f"{f}.csv")["model"].eq("claude-opus-5-6").all()
    assert all("\nmodel: claude-opus-5-6\n" in p.read_text(encoding="utf-8") for p in sheets.SHEETS.glob("*.yaml"))


def test_the_short_list_for_a_scholar_opens_the_right_reports():
    check = written.stored()["both"]["check"]
    assert len(check["chain_rows"]) == check["chains"] == 26 and len(check["elsewhere_rows"]) == check["elsewhere"]
    for sheet, no, at in check["chain_rows"] + check["elsewhere_rows"]:
        line = (sheets.SHEETS / f"{sheet}.yaml").read_text(encoding="utf-8").splitlines()[at - 1]
        assert line.startswith("- 'no':") and line.split(":", 1)[1].strip().strip("'\"") == no
    page, answers = written.OUT.read_text(encoding="utf-8"), written.SHEETS.read_text(encoding="utf-8")
    heads = {written.anchor(x[4:]) for x in answers.splitlines() if x.startswith("### ")}
    linked = {x.split(")")[0] for x in page.split("answer_sheets.md#")[1:]}
    assert len(linked) == 6 and linked <= heads


def test_the_hand_readings_cover_every_flagged_chain():
    d = tally.marked()
    short = d[d["found"].eq(1) & d["level"].ne("prophet") & d["later_best"].notna() & d["also_better"].eq(1)]
    assert short["chain"].notna().all()


def test_a_kind_with_few_reports_is_not_scored():
    scores = {(x["kind"], x["id"]): x for x in written.stored()["both"]["scores"]}
    assert scores["papyrus", "2e"]["S"] == "too few" and scores["booklet", "2e"]["S"] == "not met"


def test_a_reading_by_eye_never_moves_the_scored_figure():
    d = tally.marked()
    g = tally.group(d[d["kind"].eq("booklet")])
    assert g["found"]["rate"] == round(float(d[d["kind"].eq("booklet")]["found"].mean()), 4) < g["found_by_eye"]["rate"]


def test_every_teacher_has_a_page_that_says_it_is_not_his_book():
    men = pd.read_csv(pages.DATA / "teachers.csv")["teacher"]
    files = {int(p.stem.rsplit("-", 1)[1]): p for p in pages.PAGES.glob("*-*.md")}
    assert set(files) == set(men)
    assert all("not his book" in p.read_text(encoding="utf-8") for p in files.values())
    for p in files.values():                                     # a version really told comes first, the shared words after it
        x = p.read_text(encoding="utf-8")
        n = x.count("\nTold by ")
        assert 0 < n == x.count(f"\n*{pages.SHARED}:* ") <= pages.SHOWN and x.index("\nTold by ") < x.index(f"*{pages.SHARED}:*")
    index = (pages.PAGES / "README.md").read_text(encoding="utf-8")
    assert all(p.name in index for p in files.values()) and "|  |" not in index


def test_anyone_can_ask_what_a_shelf_held(monkeypatch):
    monkeypatch.setattr(pages, "openings", lambda: {})          # the English openings need the whole site's data
    d = pages.shelf("Medina", 95, legal=True)
    assert len(d) and d["saying"].is_unique and d["died"].le(95).all() and d["he_taught_it"].between(0, 1).all()
    assert d.loc[d["students"].lt(2), "words_most_students_share"].eq("").all()
    assert (d["closest_real_version"].eq("") == d["words_most_students_share"].eq("")).all()
    assert list(d).index("closest_real_version") < list(d).index("words_most_students_share")
    assert not d["his_other_places"].str.contains("Medina").any() and not len(pages.shelf("Atlantis", 150))


# ---------------------------------------------------------------- the run on the fixture

def test_the_fixture_run():
    d = paths.OUT_DIR / "lost_teachers"
    if not (d / "both" / "data" / "climb_A.json").exists():
        pytest.skip("make ci-lost-teachers makes these")
    texts_ = pd.read_parquet(d / "both" / "data" / "texts.parquet")
    assert len(texts_) and texts_["students"].ge(2).all()
    assert len(pd.read_csv(d / "both" / "data" / "sheets.csv")) == sum(len(s.reports) for s in sheets.load() if s.kind == "papyrus")
    assert texts_["closest_text"].str.len().gt(0).all()
    r = json.loads((d / "A" / "trial.json").read_text(encoding="utf-8"))
    assert r["names"]["all"]["same"]["n"] > 0
    assert json.loads((d / "both" / "data" / "harder.json").read_text(encoding="utf-8"))["A"]["all"]["gap"]["n"] > 0


def test_the_examples_quote_versions_that_are_in_the_data():
    real = set(pd.read_parquet(pages.DATA / "texts.parquet", columns=["closest_text"])["closest_text"])
    real |= set(pd.read_csv(pages.DATA / "sheets_closest.csv")["closest_text"])
    x = written.PAGE.read_text(encoding="utf-8").split("## Four examples")[1].split("### 4. ")[0]
    quoted = [y.split("\n")[1].lstrip("> ") for y in x.split("the real version closest to the others, from ")[1:]]
    quoted.append(next(y for y in x.split("### 2. ")[1].split("\n") if y.startswith("> ")).lstrip("> "))
    assert len(quoted) == 3 and all(q.replace("**", "") in real for q in quoted)
