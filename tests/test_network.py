"""Synthetic tests of the network definitions (reports/network_predictions.md §2)."""

import numpy as np
import pandas as pd
import pytest

from itibar import network as N
from itibar import timeline as T
from tests.synthetic import chain, make_corpus

# companions 1-3; 10-19 narrators; compilers 20 (book 1, year 150), 21 (book 2, 250), 22 (book 3, 350), 23 (book 4, 450)
PEOPLE = {1: {"rank_no": 1, "tabaka": 1, "death": 50}, 2: {"rank_no": 1, "tabaka": 1, "death": 60},
          3: {"rank_no": 1, "tabaka": 1, "death": 70},
          10: {"rank_no": 3, "tabaka": 3, "death": 100}, 11: {"rank_no": 3, "tabaka": 4, "death": 120},
          12: {"rank_no": 8, "tabaka": 4, "death": 125}, 13: {"rank_no": 3, "tabaka": 5, "death": 140},
          14: {"rank_no": 10, "tabaka": 5, "death": 145}, 15: {"rank_no": 3, "tabaka": 5, "death": 145},
          16: {"rank_no": 3, "tabaka": 8, "death": 230}, 17: {"rank_no": 4, "tabaka": 9, "death": 300},
          20: {"rank_no": 2, "tabaka": 7, "death": 150}, 21: {"rank_no": 2, "tabaka": 9, "death": 250},
          22: {"rank_no": 2, "tabaka": 11, "death": 350}, 23: {"rank_no": 2, "tabaka": 13, "death": 450},
          24: {"rank_no": 3, "tabaka": 10, "death": 290},
          25: {"rank_no": 3, "tabaka": 6, "death": 147}, 26: {"rank_no": 3, "tabaka": 6, "death": 147},
          27: {"rank_no": 3, "tabaka": 6, "death": 148}, 28: {"rank_no": 3, "tabaka": 6, "death": 148}}
YEARS = {1: 150, 2: 250, 3: 350, 4: 450, 5: None}
BOOKS = {b: {"author_no": b, "compiler_rawi": 19 + b if b < 5 else None} for b in YEARS}


@pytest.fixture()
def world():
    corpus = make_corpus(PEOPLE, BOOKS)
    cat = pd.DataFrame([{"book_id": b, "year": y, "author_no": b, "compiler_rawi": 19 + b if b < 5 else None,
                         "transmitter_rawi": None, "quoting": None,
                         "undated_reason": None if y else "no date known"} for b, y in YEARS.items()])
    for c in ("year", "compiler_rawi", "transmitter_rawi"):
        cat[c] = cat[c].astype("Int64")
    tl = T.Timeline.build(corpus, cat=cat)
    seen = np.zeros(len(corpus.narrators.death), dtype=np.int32)
    return N.World(corpus, T.oral_corpus(corpus, tl), tl, seen, {})


def recs(world, chains):
    return N.prepare(7, chains, world.corpus, world.tl)


def classes(world, chains):
    rows = N.joins({"unit": "G", "group_id": 7, "companion": -1}, 7, recs(world, chains), world)
    return {r["sanad_id"]: r for r in rows}


# 1 -> 10 -> 11, whose students 13 and 15 each have two students of their own: 11 is the common link
# (a lone strand from a student into one book is not a qualifying branch)
def early():
    return [chain(1, 20, 25, 13, 11, 10, 1), chain(1, 20, 26, 13, 11, 10, 1),
            chain(1, 20, 27, 15, 11, 10, 1), chain(1, 20, 28, 15, 11, 10, 1)]


def test_first_written_book_addition_undated(world):
    tl = world.tl
    assert tl.first_written(chain(1, 20, 13, 10, 1)) == (150, "book")
    assert tl.first_written(chain(1, 24, 13, 10, 1)) == (290, "addition")     # pos 0 died 140 years later
    assert tl.first_written(chain(1, 13, 10, 1)) == (150, "book")             # a teacher quoted directly
    assert tl.first_written(chain(5, 13, 10, 1)) == (None, "no date known")


def test_passage_needs_the_report_and_an_earlier_book(world):
    src = chain(1, 20, 13, 10, 1)
    later = chain(3, 22, 16, 20, 13, 10, 1)
    links = T.report_links([src, later], world.tl)
    p = world.tl.passage(later, links)
    assert (p.pos, p.rawi, p.book_id, p.same_link) == (2, 20, 1, True)
    cut = T.oral_chain(later, p)
    assert (cut.rawis, cut.book_id) == ((20, 13, 10, 1), 1)
    # his book does not hold the report: oral by default, a passage only under `compiler`
    alone = T.report_links([later], world.tl)
    assert world.tl.passage(later, alone) is None
    assert world.tl.passage(later, alone, "compiler").rawi == 20
    # from another teacher: ambiguous, so a passage by default but not under `same_link`
    other = chain(3, 22, 16, 20, 14, 10, 1)
    links = T.report_links([src, other], world.tl)
    assert world.tl.passage(other, links).same_link is False
    assert world.tl.passage(other, links, "same_link") is None
    assert world.tl.passage(later, links, "none") is None
    # a book cannot be copied before it exists, and a compiler in his own book only records
    assert world.tl.passage(chain(1, 13, 22, 10, 1), {3: {10}}) is None
    assert world.tl.passage(src, T.report_links([src], world.tl)) is None


def test_common_link_of_the_synthetic_bundle(world):
    assert N.common_links(7, early(), world.corpus) == ["r11"]


def test_join_classes(world):
    cases = {
        "a": chain(3, 22, 16, 20, 13, 11, 10, 1),          # hands on book 1
        "b": chain(3, 22, 17, 11, 10, 1),                  # a new student of the common link
        "c": chain(3, 22, 17, 12, 10, 1),                  # leaves the line above the common link
        "d": chain(3, 22, 17, 12, 2),                      # a new companion, nothing shared
        "e": chain(3, 22, 17, 11, 2),                      # a known narrator, a new companion
        "u": chain(3, 22, 17, 30000, 11, 10, 1),           # a break marker
    }
    got = classes(world, early() + list(cases.values()))
    assert {k: got[c.sanad_id]["cls"] for k, c in cases.items()} == {k: k for k in cases}
    assert got[cases["d"].sanad_id]["new_companion"] and got[cases["e"].sanad_id]["new_companion"]
    assert got[cases["c"].sanad_id]["join"] == "r10"


def test_no_common_link_yet_is_class_n(world):
    c = chain(3, 22, 17, 10, 1)
    assert classes(world, [chain(1, 20, 13, 10, 1), c])[c.sanad_id]["cls"] == "n"


def test_a_detour_is_placed_by_its_last_shared_node_and_by_its_departure(world):
    x = chain(3, 22, 17, 13, 12, 10, 1)                    # leaves at 10 through 12, rejoins at 13 below the link
    r = classes(world, early() + [x])[x.sanad_id]
    assert (r["cls"], r["cls_departure"], r["detour"], r["join"]) == ("b", "c", True, "r13")


def test_classes_partition_the_later_chains(world):
    later = [chain(3, 22, 17, 12, 2), chain(4, 23, 17, 12, 2), chain(2, 21, 16, 11, 10, 1), chain(5, 13, 10, 1)]
    got = classes(world, early() + later)
    dated_later = {c.sanad_id for c in later if c.book_id != 5}
    assert set(got) == dated_later and all(r["cls"] in N.CLASSES for r in got.values())
    # the same new route in a later book is no longer new
    assert got[later[0].sanad_id]["cls"] == "d" and got[later[1].sanad_id]["cls"] != "d"


def test_open_kappa_is_not_capped_by_the_compilers(world):
    chs = [chain(1, 20, 13, 1), chain(1, 20, 14, 2)]
    k = N.kappas(7, chs, world.corpus)
    assert k["all"] == (1, 2)                              # one compiler, two disjoint lines into him
    assert k["thiqa_up"] == (1, 1)                         # 14 is level 10
    # counted from the companion in K: he is the source, not a cut
    two = [chain(1, 20, 13, 1), chain(2, 21, 15, 1)]
    assert N.kappas(7, two, world.corpus)["all"] == (1, 1)
    assert N.kappas(7, two, world.corpus, "r1")["all"] == (2, 2)
    assert N.kappas(7, [chain(1, 20, 1)], world.corpus, "r1")["all"] == (1, 1)


def test_adding_chains_never_lowers_kappa(world):
    chs = early() + [chain(3, 22, 17, 12, 2), chain(2, 21, 16, 14, 3)]
    for i in range(1, len(chs)):
        a, b = N.kappas(7, chs[:i], world.corpus), N.kappas(7, chs[:i + 1], world.corpus)
        assert all(a[t][j] <= b[t][j] for t in a for j in (0, 1))


def test_a_copy_is_not_a_distinct_route_and_draws_take_whole_books(world):
    src, copy = chain(1, 20, 13, 10, 1), chain(3, 22, 16, 20, 13, 10, 1)
    new = chain(2, 21, 16, 12, 2)
    rs = N.distinct_routes(recs(world, [src, copy, new]), world.tl)
    assert [(r.year, r.book_id) for r in rs] == [(150, 1), (250, 2)]
    rng = np.random.default_rng(0)
    many = N.distinct_routes(recs(world, [chain(1, 20, 13, 10, 1), chain(1, 20, 14, 10, 1), chain(1, 20, 15, 10, 1),
                                          chain(2, 21, 16, 11, 1), chain(2, 21, 16, 12, 1)]), world.tl)
    for m in range(1, len(many) + 1):
        d = N.draw(many, m, rng)
        assert len(d) == m == len({r.sanad_id for r in d})


def test_trust_levels():
    assert [N.distrusted(x) for x in (0, 1, 7, 8, 12)] == [True, False, False, True, True]
    assert N.weakest([3, 5]) == 5 and N.weakest([3, 0]) == 0 and N.weakest([10, 0]) == 10 and N.weakest([]) is None


def test_new_narrators_are_compared_over_the_generations_both_cover():
    early_chain = [(10, "r10", 3, 3), (11, "r11", 8, 4)]
    x = [(12, "r12", 8, 4), (17, "r17", 10, 9)]             # 17 (tabaka 9) is past the early chain's reach
    s = N.same_generations(x, [early_chain])
    assert (s["x_distrusted"], s["e_distrusted"], s["x_n"], s["e_n"]) == (True, 1.0, 1, 1)
    assert N.same_generations([(17, "r17", 10, 9)], [early_chain])["x_distrusted"] is None


def test_late_appearing_counts_only_men_dead_by_the_first_attestation(world):
    c = chain(3, 22, 17, 12, 2)                            # 12 died 125 (before 150), 17 died 300
    world.first_seen[[12, 17]] = 350                       # both first named by this chain's book
    r = classes(world, early() + [c])[c.sanad_id]
    assert (r["n_late"], r["n_dead"], r["n_dead_late"], r["n_dead_late_distrusted"]) == (2, 1, 1, 1)


def test_dives_and_through_routes(world):
    dive = chain(3, 22, 17, 12, 10, 1)                     # avoids r11, reaches his teacher r10
    indep = chain(2, 21, 14, 2)                             # shares nobody with the dive
    chs = early() + [chain(2, 21, 16, 11, 10, 1), dive, indep]
    rows = N.route_rows({"unit": "G", "group_id": 7, "companion": -1}, 7, recs(world, chs), world)
    kinds = {r["sanad_id"]: r["kind"] for r in rows}
    # a lone strand out of r10 is no branch of his, so r11 stays the common link
    assert N.common_links(7, [r.oral for r in recs(world, chs)], world.oral) == ["r11"]
    assert (kinds[dive.sanad_id], kinds[indep.sanad_id]) == ("dive", "independent")
    d = next(r for r in rows if r["sanad_id"] == dive.sanad_id)
    assert (d["shared_at"], d["single_strand"], d["distrusted"]) == ("r10", True, True)
    assert kinds[chs[0].sanad_id] == "through"


def test_a_second_chain_through_a_dive_makes_it_a_branch(world):
    """A dive is only ever a dive while nothing corroborates it: once a second line crosses it, the branch above
    the common link qualifies, the link moves up, and the dive runs through it (docs/METHODS.md, a caveat of P10)."""
    dive, other = chain(3, 22, 17, 12, 10, 1), chain(3, 22, 17, 12, 2)
    assert N.common_links(7, early() + [dive], world.corpus) == ["r11"]
    assert N.common_links(7, early() + [dive, other], world.corpus) == ["r10"]


def test_attested_thresholds_do_not_splice_a_rejected_chain(world):
    """The shape of «إنما الأعمال بالنيات» (group 319): 14 (level 10) alone reports a line above the compiler 20,
    whose own book has the report from someone else. Dropping 14 as a node leaves the line he made up, joined to
    20's book; dropping his chain does not."""
    own = chain(1, 20, 13, 1)
    mistake = chain(4, 23, 17, 14, 20, 15, 2)
    node = N.kappas(7, [own, mistake], world.corpus)
    att = N.kappas(7, [own, mistake], world.corpus, trust="attested")
    assert N.kappas(7, [own], world.corpus)["thiqa_up"] == (1, 1)
    assert node["thiqa_up"] == (1, 1) and node["all"] == att["all"]     # 20 is a cut in both
    # without the shared cut the splice shows: a second line at thiqa_up that no chain attests
    two = [chain(1, 20, 13, 1), chain(2, 21, 20, 16, 2), chain(4, 23, 14, 20, 15, 3)]
    assert not N.chain_passes(two[2], world.corpus, 10)
    assert [N.chain_passes(c, world.corpus, 10) for c in two[:2]] == [True, True]
    reached = N.graph(7, two, world.corpus, 10).on
    assert "r15" in reached                                            # the rejected chain's line survives as nodes
    assert "r15" not in N.graph(7, [c for c in two if N.chain_passes(c, world.corpus, 10)], world.corpus).on


def test_attested_kappa_never_exceeds_node_kappa(world):
    chs = early() + [chain(3, 22, 17, 12, 2), chain(4, 23, 17, 14, 20, 15, 2), chain(2, 21, 16, 14, 3)]
    node, att = N.kappas(7, chs, world.corpus), N.kappas(7, chs, world.corpus, trust="attested")
    assert all(att[t][j] <= node[t][j] for t in node for j in (0, 1))


def test_structure_thresholds_are_the_attested_variant(world):
    """Since structure version 6 (D123) structure's thresholds keep whole chains, testing each with the same
    function as `chain_passes`: its κ is the network's `attested` κ, whatever the chains."""
    from itibar import bundle as bundle_mod
    from itibar.bundle import PROPHET, SINK
    from itibar.flow import vertex_connectivity
    from itibar.structure import threshold_succ, uncuttable
    sets = [early() + [chain(3, 22, 17, 12, 2), chain(4, 23, 17, 14, 20, 15, 2), chain(2, 21, 16, 14, 3)],
            [chain(1, 20, 13, 1), chain(4, 23, 17, 14, 20, 15, 2)],
            [chain(1, 20, 13, 1), chain(2, 21, 20, 16, 2), chain(4, 23, 14, 20, 15, 3)],
            [chain(1, 20, 13, 1), chain(2, 21, 13, 1), chain(4, 23, 14, 21, 15, 2)]]   # 14 alone has 15 -> 21
    assert N.kappas(7, sets[-1], world.corpus)["thiqa_up"][0] == 2                    # the node rule's splice
    assert N.kappas(7, sets[-1], world.corpus, trust="attested")["thiqa_up"][0] == 1
    for chs in sets:
        B = bundle_mod.build(7, chs, world.corpus)
        att = N.kappas(7, chs, world.corpus, trust="attested")
        for t, o in world.corpus.scale.thresholds.items():
            k = vertex_connectivity(threshold_succ(B, world.corpus, o), PROPHET, SINK, uncuttable(B)).value
            assert k == att[t][0], t


def test_a_compiler_is_judged_by_his_role_not_his_level(world):
    world.corpus.narrators.ordinal[20] = 1                             # a weak compiler in his own book
    assert N.chain_passes(chain(1, 20, 13, 1), world.corpus, 10)
    assert not N.chain_passes(chain(4, 23, 20, 13, 1), world.corpus, 10)


def test_impossible_links_are_found(world):
    rule = N.ContinuityRule.load()
    assert not N.incompatible(chain(1, 20, 13, 11, 10, 1), world.corpus, rule)
    assert N.incompatible(chain(3, 22, 17, 10, 1), world.corpus, rule)  # tabaka 3 to 9


def test_every_registered_variant_is_valid():
    assert N.settings(None) == {"passage": "report", "trust": "node", "drop_incompatible": False, "dating": "cited",
                                "rule": "itibar", "books": None}
    for v in T.cfg()["variants"]:
        s = N.settings(v)
        assert s["passage"] in T.PASSAGE_RULES and s["dating"] in T.DATINGS and s["trust"] in ("node", "attested")
    assert N.settings("strict") == {**N.settings(None), "passage": "same_link", "trust": "attested",
                                    "drop_incompatible": True}


def test_a_companion_is_never_new_in_his_own_unit(world):
    """Regression: with every earlier chain of the companion broken, his next chain is not a new companion in K."""
    broken = chain(1, 20, 13, 30000, 10, 1)
    later = chain(3, 22, 16, 11, 1)
    rows = N.joins({"unit": "K", "group_id": 7, "companion": 1}, 7, recs(world, [broken, later]), world)
    assert [r["cls"] for r in rows] == ["n"] and not rows[0]["new_companion"]
    rows = N.joins({"unit": "G", "group_id": 7, "companion": -1}, 7, recs(world, [broken, later]), world)
    assert [r["cls"] for r in rows] == ["d"]                           # in G no route had reached him


def test_a_common_link_made_by_copying_hands_over_to_the_next_man_down(world):
    """r10's second branch exists only because 20's book is copied by 22 and 23 through 24 and 17. With the
    copies cut, 10 has one branch left and 11 takes over: a `successor`."""
    via20 = [chain(1, 20, 12, 10, 1), chain(3, 22, 24, 20, 12, 10, 1), chain(4, 23, 17, 20, 12, 10, 1)]
    chs = early() + via20
    full = N.common_links(7, chs, world.oral)
    rows = [r for r in N.exception_rows(7, chs, world) if r["rule"] == "same_link"]
    oral = N.common_links(7, [r.oral for r in recs(world, chs)], world.oral)
    assert all(r["reason"] in N.EXCEPTIONS for r in rows)
    assert {r["node"] for r in rows} == set(oral) - set(full)


def test_same_horizon_kappa_ignores_what_comes_after_the_horizon(world):
    """A later chain is not judged on generations the early chains never reach (D117): a weak narrator below the
    horizon (17, tabaka 9, level 4) costs the drawn route nothing; one above it (12, tabaka 4, level 8) does."""
    short = chain(1, 20, 15, 11, 10, 1)
    long_ok = chain(4, 23, 17, 16, 13, 2)                              # 17 is below the horizon 5; 16 (tabaka 8) too
    weak_above = chain(4, 23, 17, 16, 12, 3)
    rs = N.distinct_routes(recs(world, [short, long_ok, weak_above]), world.tl)
    H = N.horizon_of([r for r in rs if r.year == 150], world.oral)
    assert H == 5
    k = N.horizon_kappas(7, rs, world.oral, H, None, "node")
    assert (k["all"], k["thiqa_up"]) == (3, 2)
    assert N.kappas(7, [r.chain for r in rs], world.oral)["thiqa_up"][0] == 1       # on whole chains only `short` is left


def test_the_site_json_leaves_out_exactly_the_network_columns():
    """The filter in site/view.py matches the columns `make network` adds, and nothing else in a record."""
    from itibar.site.view import network_column, record_json
    new = set(N.record_columns())
    assert all(network_column(c) for c in new)
    old = {"kappa_all", "kappa_lower_thiqa_up", "kappa_nocompat_years_all", "kappa_unnamed_split", "earliest", "n_hadith",
           "n_chains", "number_class_kappa", "structure_version"}
    assert not any(network_column(c) for c in old)
    assert set(record_json({c: 1 for c in new | old})) == old


def test_network_gold_cases_stay_off_the_site():
    """The site says each gold case "matches the classical account" and gives its line counts. The network cases
    assert dates, classes and common links instead, so every page would misstate them (D120)."""
    from itibar import gold, paths
    from itibar.site.data import read_gold
    cases = read_gold(paths.REPORTS_DIR / "gold.md")
    ids = {c["id"] for c in cases}
    network = {e["id"] for e in gold.entries() if e["class"] == "network"}
    assert len(network) == 5 and not (network & ids)
    assert ids == {e["id"] for e in gold.entries()} - network
