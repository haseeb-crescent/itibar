"""The rules on trial (D276-D283): the measures on small made-up sayings, and every number a reader meets against the
stored results. Nothing here needs the corpus."""

import json
import re

import numpy as np
import pandas as pd

from itibar import paths
from itibar.cases import disputes as D
from itibar.cases import nafi_copies as N
from itibar.cases import nafi_file as F

CASES = paths.REPORTS_DIR / "cases"
TEACHER, A, B, C = 9001, 1, 2, 3


def stored(name):
    return json.loads((CASES / "data" / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- the reports are what the stored results give

def test_the_reports_come_from_the_stored_results():
    assert (CASES / "nafi_file.md").read_text(encoding="utf-8") == F.report()
    for name, text in D.reports().items():
        assert (CASES / f"{name}.md").read_text(encoding="utf-8") == text, name
        assert "{{" not in text and not re.search(r"\bNone\b(?! of)|\bnan\b", text), name


VERDICT = re.compile(r"authentic|forge[dr]|fabricat|spurious|genuine|invented", re.I)
ATTRIBUTED = ("None of this shows", "If later men", "His answer would be", "A forger who", "How often", "Study: ", "Özgür says",
              "**Özgür** reads", "A forged line", "If a genuine report")


def test_verdict_words_are_a_scholars_claim_or_a_denial():
    """These reports have to quote what the scholars hold. A line in our own voice that says whether a report is
    genuine is not allowed (the worked cases and the code have the stricter check in test_cases.py)."""
    trial = sorted((paths.ROOT / "src/itibar/cases/prose/trial").glob("*.md"))
    assert {p.stem for p in trial} == {"nafi_file", *D.REPORTS}
    for p in trial:
        for x in p.read_text(encoding="utf-8").splitlines():
            assert not VERDICT.search(x) or any(a in x for a in ATTRIBUTED), (p.name, x)


def test_hand_written_numbers_match_the_stored_results():
    """The scoreboard and the decisions state results in prose. They are checked here, since nothing fills them in."""
    n, c, d = stored("nafi_file.json"), stored("disputes_corpus.json"), stored("disputes_cases.json")
    board = (CASES / "replication.md").read_text(encoding="utf-8")
    log = (paths.ROOT / "DECISIONS.md").read_text(encoding="utf-8")
    met = n["counts"]["nine_chains"]["two"]["met"]
    s, k = c["sort"], stored("nafi_copies.json")["checks"][0]
    assert f"two other pupils branch in {met} of his {n['traditions']} traditions" in board
    assert f"typically {k['pupils']['median']:.2f} like his *Muwaṭṭaʾ*" in board and f"are {k['copies']['median']:.2f} like it" in board
    assert f"median is {k['pupils']['median']:.2f} and the known copies' {k['copies']['median']:.2f}" in log
    assert f"{n['copied']['held']} of {n['copied']['scored']} hold" in log and f"{n['words']['held']} of {n['words']['scored']} (" in log
    sorting = f"{s['clean_cases']:,} of {s['cases']:,} cases against {s['chance_cases']:.0f} by chance"
    assert sorting in board
    assert f"{s['clean_cases']:,} of {s['cases']:,}" in log.replace("\n", " ") and f"against {s['chance_cases']:.0f} with" in log
    assert d["ozgur"]["amr"] == d["ozgur"]["amr_fathers"] == 12 and "in all 12 chains" in board
    city = c["city"]
    assert 0.12 < city["difference"]["mean"] / city["yardstick"]["mean"] < 0.13        # "an eighth"
    both = [k for k, v in d["urwa"].items() if min(v["wide"][m]["all"]["two"] for m in ("zuhri", "hisham")) >= 1]
    assert both == ["ifk", "hijra"] and "branch in two of the five episodes" in board
    hub = re.search(r"\| Leading hub \| \d+ \| (\d+)/(\d+) \|", board)
    assert f"matches in {hub[1]} of {hub[2]} hub claims" in board
    rows = [json.loads(x) for x in (CASES / "data/catalogue.jsonl").read_text(encoding="utf-8").splitlines()]
    claims = [x for r in rows for x in r["claims"]]
    assert f"{len({x['study'] for x in claims})} publications on {sum(bool(r['claims']) for r in rows)} reports" in board


def test_the_odds_are_the_answer_keys_and_none_is_pending():
    o, pc = D.odds(), lambda x: f"{100 * x:.0f}%"
    cite = {k: pc(o[f"cite_{k}"]["rate"]) for k in ("all", "students_1", "students_2", "students_3plus", "common_link_around", "common_link_through")}
    pages = {p: (CASES / f"{p}.md").read_text(encoding="utf-8") for p in (*D.REPORTS, "nafi_file", "aisha_marital_age", "replication")}
    for name, text in pages.items():
        assert not re.search(r"\bpending\b|not on main|not finished", text, re.I), name
        assert "eight authors" in text and "179 and 241 AH" in " ".join(text.split()), name       # what they were measured on
    now = pages["replication"].split("*Everything from here", 1)[0]
    assert (f"bears out {cite['all']} of the chains. With one student it is {cite['students_1']}, with two {cite['students_2']}, and with three "
            f"or more {cite['students_3plus']}. Around Juynboll's common link it is {cite['common_link_around']}, and through it "
            f"{cite['common_link_through']}.") in now
    assert f"{cite['common_link_around']} of the chains do, and through it {cite['common_link_through']}" in pages["aisha_marital_age"]


def test_the_wording_of_the_routes_to_aisha_is_as_stored():
    a, text = stored("disputes_cases.json")["aisha"], " ".join((CASES / "aisha_marital_age.md").read_text(encoding="utf-8").split())
    x = a["alike"]
    assert f"typically {x['his']:.2f} alike" in text and f"typically {min(x['around']):.2f} to {max(x['around']):.2f} like his" in text
    assert len(a["own"]) == 2 < F.MIN_OWN and "He has two readings of his own" in text


def test_the_first_scoreboard_is_kept():
    board = (CASES / "replication.md").read_text(encoding="utf-8")
    now, first = board.split("*Everything from here to the case index is the first pass", 1)
    assert "| Leading hub | 25 | 9/20 | 5 | 8/20 |" in first and "| Partial hub | 33 | 28/31 | 2 | 28/31 |" in first
    assert "The question now: which rules hold?" in now


# ---------------------------------------------------------------- the match of the list

def test_every_tradition_on_the_list_is_matched_once():
    e = F.entries()
    listed = [x for x in e if not x["extra"]]
    assert len(listed) == 51 and len({x["key"] for x in e}) == len(e)
    assert all(x["groups"] for x in e)
    rows = pd.read_csv(CASES / "data/nafi_entries.csv", dtype={"key": str})
    assert rows.key.tolist() == [x["key"] for x in e]


def test_her_chains_are_matched_one_to_one():
    m = pd.read_csv(CASES / "data/ozgur_chains.csv")
    here = m[m.chain.notna()]
    assert len(m) == 60 and m[m.chain.isna()].n.tolist() == [41]
    assert here.chain.is_unique and here.matches.ge(1).all()


# ---------------------------------------------------------------- the measures

def test_a_small_word_counts_only_beside_a_content_word():
    r = F.readings("فرض زكاه الفطر علي الناس")
    assert any(" " in x for x in r) and "علي" not in r
    assert F.readings("قال رسول الله") == frozenset()


def frame(rows):
    """rows: (version, pupil, student, text)"""
    return pd.DataFrame([{"version_id": v, "book_id": v, "own": True, "pupil": p, "student": s, "txt": t} for v, p, s, t in rows])


def test_a_mans_own_wording_and_who_holds_it():
    own = "كتاب شجره حجاره"
    d = frame([(1, A, 11, own + " ماء"), (2, A, 12, own + " ماء"), (3, B, 21, "ماء بحر"), (4, C, 31, own + " ماء"), (5, 4, 41, "ماء جبل"),
               (6, 5, 51, "ماء نهر"), (7, 6, 61, "ماء قمر")])
    W = F.Wording(d, {}, None)
    mine = W.own(A, C)
    assert mine and not any("ماء" == r for r in mine)          # a word all share is nobody's own
    held = W.pupils(A)
    assert held[C] == 1 and held[B] == 0
    assert W.holds(frozenset(), dict(list(mine.items())[:F.MIN_OWN - 1])) is None     # too few readings to judge


def test_a_mans_own_wording_cannot_show_that_he_was_copied():
    """The fault D283 records: where all copy him, his words are no longer his own, and nothing can be read."""
    text = "كتاب شجره حجاره ماء"
    d = frame([(i, p, 10 * p, text) for i, p in enumerate((A, B, C, 4, 5), 1)])
    assert F.Wording(d, {}, None).own(A, C) == {}
    S = D.Saying([], {})
    assert S.like(F.readings(text), F.readings(text)) == 1 and S.like(F.readings(text), F.readings("جبل نهر قمر")) == 0


def test_likeness_to_the_book_can_go_either_way():
    """It has to be able to say that they did copy him."""
    said = lambda pupil: pd.DataFrame([{"key": k, "kind": kind, "like": x} for k in "abc" for kind, x in (("pupil", pupil), ("copy", 0.8)) for _ in "12"])
    apart, copied = N.compare(said(0.2)), N.compare(said(0.8))
    assert (apart["further"], apart["pupils"]["half"]) == (3, 0) and (copied["further"], copied["equal"], copied["pupils"]["half"]) == (0, 3, 6)


def test_the_pretend_world_keeps_malik_as_his_own_book():
    book, ids = F.MUWATTA[0], [77, 7, F.MALIK, F.NAFI]
    d = pd.DataFrame([{"version_id": 1, "book_id": book, "own": True, "pupil": F.MALIK, "student": -book, "ids": [F.MALIK, F.NAFI]},
                      {"version_id": 2, "book_id": 999, "own": True, "pupil": F.MALIK, "student": 7, "ids": ids},
                      {"version_id": 3, "book_id": 999, "own": True, "pupil": B, "student": 8, "ids": [88, 8, B, F.NAFI]}])
    got = F.pretend(d).set_index("version_id")
    assert got.pupil.to_dict() == {1: F.MALIK, 2: 7} and got.student[2] == 77


def test_the_checks_follow_from_the_stored_versions():
    rows, k = pd.read_csv(CASES / "data/nafi_likeness.csv", dtype={"key": str}), stored("nafi_copies.json")
    assert [{"what": name, **N.compare(rows[f(rows)])} for name, f in N.CHECKS] == k["checks"]
    assert all(x["copies"]["median"] - x["pupils"]["median"] > 0.3 and x["further"] > 0.8 * x["traditions"] for x in k["checks"])
    assert min(k["checks"], key=lambda x: x["copies"]["median"] - x["pupils"]["median"]) is k["checks"][-1]       # "smallest in the last one"


def line(book, words, down):
    return (200 + book, book, book, frozenset(words), (TEACHER, *down))


def test_clean_sorting_needs_a_reading_that_follows_the_pupil():
    mine = [line(i, {"own", "all"}, (A, 100 + i)) for i in range(3)]
    rest = [line(10 + i, {"all"}, (B, 200 + i)) for i in range(4)]
    got = {x["pupil"]: x for x in D.sort_cases(D.Saying(mine + rest, {}), {TEACHER: 120}, np.random.default_rng(0))}
    assert got[A]["clean"] and not got[B]["clean"]
    late = D.sort_cases(D.Saying(mine + rest, {}), {TEACHER: 260}, np.random.default_rng(0))
    assert late == []                                          # only teachers who died by 200


def test_two_lines_are_compared_only_if_they_never_meet_again():
    S = D.Saying([line(1, {"x"}, (A, 7)), line(2, {"x"}, (B, 7)), line(3, {"x"}, (C, 8))], {})
    below = S.below()[TEACHER]
    assert D.pair(S, below[A], below[B]) is None               # both pass through 7 further down
    assert D.pair(S, below[A], below[C]) == 1


def test_a_region_is_not_a_city():
    assert D.cities("العراق، البصرة ، الحجاز") == ("البصرة",) and D.cities(None) == ()


def test_pupils_are_counted_by_their_students_and_only_above_the_named_man():
    d = pd.DataFrame({"sanad_id": [1, 2, 3, 4], "book_id": [1, 2, 9, 9], "written": [250.0] * 4,
                      "ids": [[11, A, TEACHER, 50], [12, A, TEACHER, 50], [21, B, TEACHER, 60], [TEACHER, 50]]})
    got = D.tally(d, TEACHER)["all"]
    assert (got["chains"], got["pupils"], got["two"], got["ids"]) == (3, 2, 1, [A])
    assert D.tally(d, TEACHER, 60)["all"]["pupils"] == 1
