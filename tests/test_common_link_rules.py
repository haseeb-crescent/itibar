"""Juynboll's common-link rule (docs/METHODS.md; DECISIONS D266) on synthetic bundles with known answers."""

import pytest

from itibar import config, network as N, pipeline, structure
from tests.synthetic import chain, make_corpus, override

COMPANION = {"rank_no": 1, "tabaka": 1}
MAN = {"rank_no": 3}
P = 1                           # the companion
T = 2                           # his student
L = 3                           # the man the chains spread from
S = [11, 12, 13, 14]            # his students
X = [21, 22, 23, 24, 25, 26, 27, 28, 29]          # theirs, each compiler of book i + 1


def corpus(books=None):
    people = {P: COMPANION, T: MAN, L: MAN, **{i: MAN for i in (*S, *X, 31, 32, 33, 40)}}
    return make_corpus(people, books or {i + 1: {"author_no": 100 + i, "compiler_rawi": x} for i, x in enumerate(X)})


def links(chains, rule, c=None):
    g = N.graph(1, chains, c or corpus())
    return structure.branching(g.B, g.on, g.sub, rule=rule)


def fan(*pupils, top=(L, T, P)):
    """One chain per (student, pupil): the pupil compiles the book."""
    return [chain(X.index(x) + 1, x, s, *top) for s, x in pupils]


def test_settings_are_his_and_the_default_is_ours():
    assert config.load("common_link")["common_link_rule"] == "itibar" == structure.link_rule().name
    r = structure.link_rule(structure.juynboll_rule())
    assert (r.students, r.pupils) == (3, 2)
    r = structure.link_rule("juynboll_strict")
    assert (r.students, r.pupils) == (3, 3)
    with pytest.raises(ValueError):
        structure.link_rule("no such rule")


def test_three_students_who_branch_make_his_common_link():
    chs = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[2], X[5]))
    b = links(chs, "juynboll")
    assert b.common_links == ["r3"] and b.qualifying == {"r3": ["r11", "r12", "r13"]}
    assert links(chs, "juynboll_strict").common_links == []
    assert links(chs, "itibar").common_links == ["r3"]


def test_two_branching_students_are_not_enough_however_many_thin_strands_there_are():
    chs = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[3], X[5]))
    assert links(chs, "juynboll").common_links == []
    assert links(chs, "itibar").common_links == ["r3"]


def test_strict_needs_three_students_at_both_steps():
    chs = fan(*[(S[i // 3], X[i]) for i in range(9)])
    assert links(chs, "juynboll_strict").common_links == ["r3"] == links(chs, "juynboll").common_links


def test_a_thin_strand_moves_our_common_link_up_and_not_his():
    """One chain past the key man: ours climbs to the companion, his stays (the case of group 319)."""
    chs = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[2], X[5]))
    past = chain(7, X[6], 31, P)
    other = chain(8, X[7], 31, P)                  # the strand branches lower down, so it is a branch of ours
    assert links([*chs, past, other], "itibar").common_links == ["r1"]
    assert links([*chs, past, other], "juynboll").common_links == ["r3"]


def test_the_uppermost_qualifying_man_wins():
    low = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[2], X[5]))
    high = [chain(7, X[6], 31, T, P), chain(8, X[7], 31, T, P), chain(7, X[6], 32, T, P), chain(8, X[7], 32, T, P)]
    b = links(low + high, "juynboll")
    assert b.qualified == {"r2", "r3"} and b.common_links == ["r2"]     # T: 3, 31 and 32 each have two students


def test_a_mans_edge_into_his_own_book_is_not_a_student():
    """S0 compiled book 9 himself and has one pupil: his own book does not make him a branching point."""
    books = {i + 1: {"author_no": 100 + i, "compiler_rawi": x} for i, x in enumerate(X[:8])}
    books[9] = {"author_no": 199, "compiler_rawi": S[0]}
    c = corpus(books)
    chs = fan((S[0], X[0]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[2], X[5])) + [chain(9, S[0], L, T, P)]
    g = N.graph(1, chs, c)
    assert structure.students(g.B, g.on, g.sub)["r11"] == {"r21"}
    assert structure.students(g.B, g.on, g.sub)["r3"] == {"r11", "r12", "r13"}       # as a compiler he is L's student
    assert links(chs, "juynboll", c).common_links == []
    assert links([*chs, *fan((S[0], X[1]))], "juynboll", c).common_links == ["r3"]


def test_a_compiler_of_two_books_is_one_student():
    """Book 8 starts from his teacher (a quoting book), so its compiler is a synthetic node: the same man."""
    books = {1: {"author_no": 100, "compiler_rawi": X[0]}, 8: {"author_no": 100, "compiler_rawi": None}}
    c = corpus(books)
    chs = [chain(1, X[0], S[0], L, T, P), chain(8, S[0], L, T, P)]
    g = N.graph(1, chs, c)
    assert g.sub["r11"] == {"r21", "c100"}
    assert structure.students(g.B, g.on, g.sub)["r11"] == {"r21"}


def test_an_unnamed_man_is_a_student_and_the_companion_can_be_his_common_link():
    chs = []
    for s, (a, b) in zip((31, 32, 33), ((0, 1), (2, 3), (4, 5))):
        chs += [chain(a + 1, X[a], s, P), chain(b + 1, X[b], 1131, s, P)]
    g = N.graph(1, chs, corpus())
    assert len(structure.students(g.B, g.on, g.sub)["r31"]) == 2
    assert links(chs, "juynboll").common_links == ["r1"]


def test_record_carries_both_rules():
    chs = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[2], X[5]))
    chs += [chain(7, X[6], 31, P), chain(8, X[7], 31, P)]
    out = pipeline.analyse_group(1, chs, corpus(), {"matn_no": 0, "nass": "", "sahaba_qty": 1})
    r = out["record"]
    assert r["common_links"] == ["r1"] and r["common_links_juynboll"] == ["r3"]
    assert r["n_common_links_juynboll"] == len(r["cl_juynboll_death_year"]) == 1
    assert [n["node"] for n in out["nodes"] if n["common_link_juynboll"]] == ["r3"]
    with override({"common_link": {"common_link_rule": "juynboll"}}):
        r2 = pipeline.analyse_group(1, chs, corpus(), {"matn_no": 0, "nass": "", "sahaba_qty": 1})["record"]
    assert r2["common_links"] == ["r3"]


def test_a_common_link_who_compiled_a_book_ends_the_graph_under_the_old_compiler_setting():
    """`make stages` reruns the records with `compiler_terminal: node`, where a compiler's node is the end of the line:
    he is no branching point there, under either rule, and the record is still written."""
    books = {i + 1: {"author_no": 100 + i, "compiler_rawi": x} for i, x in enumerate(X)}
    c = corpus(books | {10: {"author_no": 110, "compiler_rawi": L}})         # the common link himself compiled a book
    chs = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]), (S[2], X[5]))
    chs.append(chain(10, L, T, P))
    mg = {"matn_no": 0, "nass": "", "sahaba_qty": 1}
    assert pipeline.analyse_group(1, chs, c, mg)["record"]["common_links_juynboll"] == ["r3"]
    with override({"structure": {"structure": {"compiler_terminal": "node"}}}):
        assert pipeline.analyse_group(1, chs, c, mg)["record"]["common_links_juynboll"] == []


def test_every_common_link_variant_is_valid():
    his = {"juynboll", "juynboll_strict", "juynboll_sources"}
    assert his <= set(N.common_link_variants())
    for v in N.common_link_variants():
        s = N.settings(v)
        assert structure.link_rule(s["rule"])
        assert s["books"] is None or len(N.book_set(s["books"])) >= 9
    assert N.settings(None)["rule"] == "itibar" and N.settings(None)["books"] is None
    assert not set(N.common_link_variants()) & set(config.load("structure")["network"]["variants"])
    with pytest.raises(ValueError):
        structure.branching(None, set(), {}, link_k=2, rule="juynboll")
