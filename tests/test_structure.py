"""Structural definitions on synthetic bundles with known answers."""

import json

from itibar import pipeline
from tests.synthetic import chain, make_corpus, override

COMPANION = {"rank_no": 1, "tabaka": 1}
THIQA = {"rank_no": 3}
SADUQ = {"rank_no": 4}
DAIF = {"rank_no": 8}


def run(chains, people, books):
    corpus = make_corpus(people, books)
    return pipeline.analyse_group(1, chains, corpus, {"matn_no": 0, "nass": "", "sahaba_qty": 1})


def innama_like():
    # P -> U -> A -> T -> Y; Y -> S1 -> {X1, X2}; Y -> S2 -> {X3, X4}; Xi compiles book i
    U, A, T, Y, S1, S2 = 1, 2, 3, 4, 5, 6
    X = [11, 12, 13, 14]
    people = {U: {**COMPANION}, A: {"rank_no": 2, "tabaka": 2}, T: {"rank_no": 3, "tabaka": 4},
              Y: {"rank_no": 2, "tabaka": 5}, S1: {"rank_no": 3, "tabaka": 7}, S2: {"rank_no": 3, "tabaka": 7}}
    for x in X:
        people[x] = {"rank_no": 2, "tabaka": 9}
    books = {i + 1: {"author_no": 100 + i, "compiler_rawi": X[i]} for i in range(4)}
    chains = [chain(1, X[0], S1, Y, T, A, U), chain(2, X[1], S1, Y, T, A, U),
              chain(3, X[2], S2, Y, T, A, U), chain(4, X[3], S2, Y, T, A, U)]
    return chains, people, books


def test_single_strand_common_link():
    out = run(*innama_like())
    r = out["record"]
    assert r["kappa_all"] == 1 and r["kappa_thiqa_up"] == 1
    assert r["cut_vertices"] == ["r1", "r2", "r3", "r4"]
    assert {"r1", "r2", "r3"} <= set(r["single_strand"])
    assert "r4" in r["pcl_k2"] and "r4" not in r["pcl_k3"]
    assert r["common_links"] == ["r4"]
    assert r["bypass_paths"] == 0 and r["paths_total"] == 4
    assert r["companions"] == 1
    assert r["width_profile"][:4] == [{"layer": 1, "width": 1}, {"layer": 2, "width": 1},
                                      {"layer": 4, "width": 1}, {"layer": 5, "width": 1}]


def test_two_companions_and_menger_routes():
    C1, C2, a1, a2 = 1, 2, 11, 12
    people = {C1: COMPANION, C2: COMPANION, a1: THIQA, a2: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": a2}}
    out = run([chain(1, a1, C1), chain(2, a2, C2)], people, books)
    r = out["record"]
    assert r["kappa_all"] == 2 and r["cut_vertices"] == []
    assert sorted(r["common_links"]) == []  # companions with single-strand branches are not PCLs
    assert r["companions"] == 2


def test_break_markers_never_fuse_routes():
    # two unrelated broken chains share the inqita' placeholder id; they must not join
    C1, C2, x1, x2, a1, a2 = 1, 2, 3, 4, 11, 12
    people = {C1: COMPANION, C2: COMPANION, x1: THIQA, x2: THIQA, a1: THIQA, a2: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": a2}}
    out = run([chain(1, a1, x1, 30000, C1), chain(2, a2, x2, 30000, C2)], people, books)
    r = out["record"]
    assert r["kappa_all"] == 0
    assert r["n_inqita_marker_chains"] == 2
    gaps = [n for n in out["nodes"] if n["kind"] == "gap"]
    assert len(gaps) == 2  # one per chain occurrence


def test_irsal_is_mursal_without_prophet_edge():
    T, a = 3, 11
    people = {T: {"rank_no": 3, "tabaka": 3}, a: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    out = run([chain(1, a, T, 30002), chain(1, a, T)], people, books)
    r = out["record"]
    assert r["kappa_all"] == 0
    assert r["n_mursal_chains"] == 2 and r["n_irsal_marker_chains"] == 1
    assert not any(e["u"] == "P" for e in out["edges"])


def test_unnamed_person_per_context_and_threshold():
    C, s1, s2, a1, a2 = 1, 3, 4, 11, 12
    people = {C: COMPANION, s1: THIQA, s2: THIQA, a1: THIQA, a2: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": a2}}
    out = run([chain(1, a1, s1, 1131, C), chain(2, a2, s2, 1131, C)], people, books)
    r = out["record"]
    mub = sorted(n["node"] for n in out["nodes"] if n["kind"] == "mubham")
    assert mub == ["m3|1", "m4|1"]
    assert r["kappa_all"] == 1          # the companion is the only cut vertex
    assert r["kappa_above_matruk"] == 0  # unnamed persons have unknown grade
    assert r["kappa_lower_all"] == 1


def test_compiler_node_bottleneck_for_quoting_books():
    # a book whose compiler is absent from its chains: his teachers at pos 0 are
    # not parallel routes — the compiler node is a single point
    C1, C2, t1, t2 = 1, 2, 3, 4
    people = {C1: COMPANION, C2: COMPANION, t1: THIQA, t2: THIQA}
    books = {9: {"author_no": 900, "compiler_rawi": None}}
    out = run([chain(9, t1, C1), chain(9, t2, C2)], people, books)
    r = out["record"]
    assert r["kappa_all"] == 1 and r["cut_vertices"] == ["c900"]


def test_threshold_subgraphs():
    C1, C2, w, a1, a2 = 1, 2, 3, 11, 12
    people = {C1: COMPANION, C2: COMPANION, w: DAIF, a1: THIQA, a2: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": a2}}
    out = run([chain(1, a1, w, C1), chain(2, a2, C2)], people, books)
    r = out["record"]
    assert (r["kappa_all"], r["kappa_above_matruk"], r["kappa_saduq_up"], r["kappa_thiqa_up"]) == (2, 2, 1, 1)


def test_low_grade_compiler_keeps_only_his_own_book():
    # F is level 5 and compiles book 2; he also narrates in book 1's chain
    C, F, a1 = 1, 5, 11
    people = {C: COMPANION, F: {"rank_no": 5}, a1: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": F}}
    out = run([chain(1, a1, F, C), chain(2, F, C)], people, books)
    r = out["record"]
    assert r["kappa_all"] == 1
    assert r["kappa_thiqa_up"] == 1   # only book 2's own record survives
    edges = {(e["u"], e["v"]) for e in out["edges"]}
    assert ("r5", "r11") in edges


def test_kappa_lower_merges_homonyms_and_drops_stubs():
    C1, C2, h1, h2, a1, a2, st = 1, 2, 3, 4, 11, 12, 7
    people = {C1: COMPANION, C2: COMPANION, h1: {**THIQA, "homonym": 0}, h2: {**THIQA, "homonym": 0},
              a1: THIQA, a2: THIQA, st: {"rank_no": 0, "stub": 1}}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": a2}}
    out = run([chain(1, a1, h1, C1), chain(2, a2, h2, C2)], people, books)
    assert out["record"]["kappa_all"] == 2 and out["record"]["kappa_lower_all"] == 1
    out = run([chain(1, a1, st, C1), chain(2, a2, C2)], people, books)
    assert out["record"]["kappa_all"] == 2 and out["record"]["kappa_lower_all"] == 1


def test_continuity_flags():
    C, u, v, w, a = 1, 3, 4, 5, 11
    people = {C: COMPANION, u: {"rank_no": 3, "tabaka": 2, "death": 100},
              v: {"rank_no": 3, "tabaka": 4, "birth": 110}, w: {"rank_no": 3, "tabaka": 10},
              a: {"rank_no": 3, "tabaka": 11}}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    out = run([chain(1, a, w, v, u, C)], people, books)
    flags = {(e["u"], e["v"]): e["continuity"] for e in out["edges"]}
    assert flags[("r3", "r4")] == "incompatible"   # death 100 < birth 110
    assert flags[("r4", "r5")] == "incompatible"   # tabaka gap 6
    assert flags[("r5", "r11")] == "compatible"    # gap 1
    assert flags[("r1", "r3")] == "compatible"     # gap 1


def test_muanan_by_mudallis_reads_word_before_teacher():
    C, m, a = 1, 3, 11
    people = {C: COMPANION, m: {"rank_no": 3, "tabaka": 2, "tadlis": 1}, a: {"rank_no": 3, "tabaka": 3}}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    # pos 2 (the companion) is the teacher of the mudallis m: word before C's mention is 'عن'
    out = run([chain(1, a, m, C, words={2: ("عن", "عن", "an"), 1: ("حدثنا", "حدثنا", "haddathana")})],
              people, books)
    mu = {(e["u"], e["v"]): e["muanan_mudallis"] for e in out["edges"]}
    assert mu[("r1", "r3")] == "yes"
    assert mu[("r3", "r11")] == "not_mudallis"


def test_derived_grade_and_cap():
    C, t, s, w, a = 1, 3, 4, 5, 11
    people = {C: COMPANION, t: THIQA, s: SADUQ, w: {"rank_no": 3, "tabaka": 3}, a: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    out = run([chain(1, a, s, C, max_rank=4), chain(1, a, t, C, max_rank=3), chain(1, a, w, 30002, max_rank=12)],
              people, books)
    r = out["record"]
    assert r["derived_ordinal"] == 10 and r["derived_code"] == 0
    ch = {c["chain_ordinal"]: c for c in out["chains"]}
    assert ch[9]["chain_code"] == 1
    mursal = [c for c in out["chains"] if not c["ends_companion"]][0]
    assert mursal["chain_code_raw"] == 0 and mursal["chain_code"] == 2 and mursal["chain_capped"]
    assert all(c["agree_full"] for c in out["chains"])


def test_compiler_excluded_from_chain_grade():
    C, t, a = 1, 3, 11
    people = {C: COMPANION, t: THIQA, a: {"rank_no": 7}}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    out = run([chain(1, a, t, C, max_rank=7)], people, books)
    c = out["chains"][0]
    assert c["chain_ordinal"] == 10
    assert c["agree_full"] and not c["agree_derived"]
    assert c["disagreement_class"] == "compiler_strictly_weakest"


def test_continuity_years_need_an_age_of_hearing():
    # death(teacher) - birth(student) must reach min_hearing_age (5); basis recorded
    C, t, s1, s2, s3, a = 1, 3, 4, 5, 6, 11
    people = {C: COMPANION, t: {"rank_no": 3, "tabaka": 2, "death": 100},
              s1: {"rank_no": 3, "tabaka": 3, "birth": 96}, s2: {"rank_no": 3, "tabaka": 3, "birth": 95},
              s3: {"rank_no": 3, "tabaka": 3, "birth": 100}, a: {"rank_no": 3, "tabaka": 4}}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    out = run([chain(1, a, s1, t, C), chain(1, a, s2, t, C), chain(1, a, s3, t, C)], people, books)
    e = {(x["u"], x["v"]): (x["continuity"], x["continuity_basis"]) for x in out["edges"]}
    assert e[("r3", "r4")] == ("incompatible", "years")   # 4 years
    assert e[("r3", "r5")] == ("compatible", "years")     # 5 years
    assert e[("r3", "r6")] == ("incompatible", "years")   # born the year the teacher died
    assert e[("r4", "r11")] == ("compatible", "tabaka")
    assert e[("r1", "r3")] == ("compatible", "tabaka")
    r = out["record"]
    assert r["n_edges_incompatible"] == 2 and r["n_edges_incompatible_years"] == 2
    assert r["n_edges_incompatible_tabaka"] == 0


def test_continuity_seniors_from_juniors():
    # a gap of -1 (riwayat al-akabir 'an al-asaghir) is compatible; -2 is not
    C, t, s1, s2, a = 1, 3, 4, 5, 11
    people = {C: COMPANION, t: {"rank_no": 3, "tabaka": 5}, s1: {"rank_no": 3, "tabaka": 4},
              s2: {"rank_no": 3, "tabaka": 3}, a: {"rank_no": 3, "tabaka": 6}, 12: {"rank_no": 3, "tabaka": 0}}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    out = run([chain(1, a, s1, t, C), chain(1, a, s2, t, C), chain(1, a, 12, t, C)], people, books)
    e = {(x["u"], x["v"]): (x["continuity"], x["continuity_basis"]) for x in out["edges"]}
    assert e[("r3", "r4")] == ("compatible", "tabaka")
    assert e[("r3", "r5")] == ("incompatible", "tabaka")
    assert e[("r3", "r12")] == ("unknown", "unknown")


def test_kappa_lower_nocompat_drops_incompatible_links():
    # route 2 reaches its companion through a narrator born after the companion died
    # (a cross-name misresolution): kappa 2, nocompat 1
    C1, C2, x1, x2, a1, a2 = 1, 2, 3, 4, 11, 12
    people = {C1: COMPANION, C2: {**COMPANION, "death": 50}, x1: {**THIQA, "tabaka": 3},
              x2: {**THIQA, "tabaka": 3, "birth": 60}, a1: {**THIQA, "tabaka": 4}, a2: {**THIQA, "tabaka": 4}}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": a2}}
    r = run([chain(1, a1, x1, C1), chain(2, a2, x2, C2)], people, books)["record"]
    for th in ("all", "thiqa_up"):
        assert r[f"kappa_{th}"] == 2
        assert r[f"kappa_nocompat_{th}"] == 1
        assert r[f"kappa_lower_{th}"] == 1
        assert r[f"kappa_lower_source_{th}"] == "nocompat"
    # nothing incompatible: the bound is attained by the first hypothesis
    people[x2] = {**THIQA, "tabaka": 3}
    r = run([chain(1, a1, x1, C1), chain(2, a2, x2, C2)], people, books)["record"]
    assert r["kappa_lower_all"] == r["kappa_nocompat_all"] == 2
    assert r["kappa_lower_source_all"] == "unmerged"


def test_kappa_zero_reasons():
    C, n, a = 1, 3, 11
    people = {C: COMPANION, n: THIQA, a: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    r = run([], people, books)["record"]
    assert r["kappa_zero_reason"] == "no_chains" and r["n_chains_connected"] == 0
    r = run([chain(1, a, n), chain(1, a, n, 30002)], people, books)["record"]   # non-companion, irsal marker
    assert r["kappa_all"] == 0 and r["kappa_zero_reason"] == "no_companion_end"
    assert r["n_chains_companion_end"] == 0 and r["n_chains_broken"] == 1
    r = run([chain(1, a, 30000, C)], people, books)["record"]                  # inqita' inside
    assert r["kappa_all"] == 0 and r["kappa_zero_reason"] == "broken_only"
    assert (r["n_chains_companion_end"], r["n_chains_broken"], r["n_chains_connected"]) == (1, 1, 0)
    r = run([chain(1, a, n, C), chain(1, a, 30000, C)], people, books)["record"]
    assert r["kappa_all"] == 1 and r["kappa_zero_reason"] is None
    assert r["n_chains_connected"] == 1


def test_companion_label_overrides():
    # young companions at rank_no 3-4 connect to PROPHET; disputed companionship follows rank_no
    young, disputed, a = 1, 2, 11
    people = {young: {"rank_no": 4, "tabaka": 1, "label": "صحابي صغير"},
              disputed: {"rank_no": 3, "tabaka": 1, "label": "مختلف في صحبته"}, a: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    r = run([chain(1, a, young)], people, books)["record"]
    assert r["kappa_all"] == 1 and r["companions"] == 1
    assert r["kappa_thiqa_up"] == 0          # companionship only: the ordinal still follows rank_no 4
    r = run([chain(1, a, disputed)], people, books)["record"]
    assert r["kappa_all"] == 0 and r["kappa_zero_reason"] == "no_companion_end"


def test_width_taqrib_keeps_layers_1_to_12():
    C, t, q, a = 1, 3, 4, 11
    people = {C: COMPANION, t: {"rank_no": 3, "tabaka": 3}, q: {"rank_no": 3, "tabaka": 14},
              a: {"rank_no": 3, "tabaka": 16}}
    books = {1: {"author_no": 1, "compiler_rawi": a}}
    r = run([chain(1, a, q, t, C)], people, books)["record"]
    assert [w["layer"] for w in r["width_profile"]] == [1, 3, 14, 16]
    assert [w["layer"] for w in r["width_taqrib"]] == [1, 3]
    assert r["structure_version"] == 6


# ---------------------------------------------------------------- thresholds keep whole chains (D123)

def splice_like():
    """Report 319 in miniature. The trusted line: P -> U -> A -> T -> Y -> X1 (book 1). A second companion's
    route V -> W -> Z -> M is recorded once, by J (level 5), so Z -> M (two thiqa narrators) has J as its only
    witness. M also compiles book 3, where his own chain comes down the trusted line through Y."""
    U, A, T, Y, X1 = 1, 2, 3, 4, 11
    V, W, Z, M, J, N, X2 = 21, 22, 23, 24, 25, 26, 12
    people = {U: COMPANION, V: COMPANION, J: {"rank_no": 5}}
    for x in (A, T, Y, X1, W, Z, M, N, X2):
        people[x] = THIQA
    books = {1: {"author_no": 1, "compiler_rawi": X1}, 2: {"author_no": 2, "compiler_rawi": X2},
             3: {"author_no": 3, "compiler_rawi": M}}
    chains = [chain(1, X1, Y, T, A, U),
              chain(2, X2, N, J, M, Z, W, V),        # the only chain with Z -> M
              chain(3, M, Y, T, A, U)]               # M's own book, through Y
    return chains, people, books


def test_a_weak_narrator_takes_his_chain_with_him():
    """At saduq_up and thiqa_up J fails, so his chain goes, and with it Z -> M, which only he reports: one line,
    through U. Under the node rule (structure version 5) Z -> M stayed and joined M's edge into his own book, a
    second line that no chain records: kappa 2."""
    out = run(*splice_like())
    r = out["record"]
    assert (r["kappa_all"], r["kappa_above_matruk"]) == (2, 2)
    assert (r["kappa_saduq_up"], r["kappa_thiqa_up"]) == (1, 1)
    assert r["kappa_lower_saduq_up"] == r["kappa_lower_thiqa_up"] == 1
    assert r["cut_vertices_thiqa_up"] == ["r1", "r2", "r3", "r4"]
    assert r["kappa_node_thiqa_up"] == 2                     # version 5's count, kept for the audit
    rc = json.loads(r["receipt_structure"])
    assert [route["nodes"][1] for route in rc["thiqa_up"][0]["data"]["routes"]] == ["r1"]
    mask = {(e["u"], e["v"]): e["threshold_mask"] for e in out["edges"]}
    assert mask[("r23", "r24")] == 0b0011                    # Z -> M: everyone and above_matruk only
    assert mask[("r26", "r12")] == 0b0011                    # N -> X2, below J, goes with his chain
    with override({"structure": {"structure": {"threshold_rule": "node"}}}):
        out = run(*splice_like())
        r = out["record"]
        assert (r["kappa_saduq_up"], r["kappa_thiqa_up"]) == (2, 2)
        assert r["cut_vertices_thiqa_up"] == []
        assert {(e["u"], e["v"]): e["threshold_mask"] for e in out["edges"]}[("r26", "r12")] == 0b1111


def test_the_links_below_a_failing_narrator_join_no_other_line():
    """Q heard the report from Z, and X8 from Q, but Q's chain says Z had it from J (level 5). Without J the
    links Z -> Q -> X8 could join a line only through another chain's route above Z (V -> W -> Z, book 7's),
    which Q's own chain contradicts. Whole chains leave one line, through Y; the node rule made two."""
    U, A, T, Y, X1 = 1, 2, 3, 4, 11
    V, W, Z, Q, J, X7, X8 = 21, 22, 23, 27, 25, 17, 18
    people = {U: COMPANION, V: COMPANION, J: {"rank_no": 5}}
    for x in (A, T, Y, X1, W, Z, Q, X7, X8):
        people[x] = THIQA
    books = {1: {"author_no": 1, "compiler_rawi": X1}, 7: {"author_no": 7, "compiler_rawi": X7},
             8: {"author_no": 8, "compiler_rawi": X8}}
    chains = [chain(1, X1, Y, T, A, U), chain(7, X7, Y, Z, W, V), chain(8, X8, Q, Z, J)]
    r = run(chains, people, books)["record"]
    assert (r["kappa_thiqa_up"], r["kappa_node_thiqa_up"]) == (1, 2)
    assert r["kappa_above_matruk"] == 2                      # J passes above_matruk: his chain counts there


def test_a_compiler_is_exempt_only_where_he_holds_his_role():
    """F (level 6) compiles book 2, whose own chain reaches the Prophet only through Q (level 8). He also
    narrates in book 1, from R, a link his own book does not record. At thiqa_up book 1's chain fails at F;
    the node rule kept R -> F because F is exempt somewhere, and joined it to F's edge into his book."""
    C1, C2, F, Q, R, a1 = 1, 2, 5, 6, 7, 11
    people = {C1: COMPANION, C2: COMPANION, F: {"rank_no": 6}, Q: DAIF, R: THIQA, a1: THIQA}
    books = {1: {"author_no": 1, "compiler_rawi": a1}, 2: {"author_no": 2, "compiler_rawi": F}}
    chains = [chain(1, a1, F, R, C1), chain(2, F, Q, C2)]
    assert run(chains, people, books)["record"]["kappa_thiqa_up"] == 0
    with override({"structure": {"structure": {"threshold_rule": "node"}}}):
        assert run(chains, people, books)["record"]["kappa_thiqa_up"] == 1


def test_kappa_lower_keeps_whole_chains_and_continuity_drops_only_its_link():
    """Each kappa_lower hypothesis keeps the chains in which nobody fails by its account. A link the continuity
    rule rejects is removed in the nocompat hypothesis, but it never drops its chain: that test rests on
    uncertain years and resolved names (D123)."""
    from itibar import bundle, structure
    chains, people, books = splice_like()
    corpus = make_corpus(people, books)
    B = bundle.build(1, chains, corpus)
    thiqa = corpus.scale.thresholds["thiqa_up"]                          # J fails here
    succ, _ = structure.lower_succ(B, corpus, thiqa, merge=False)
    assert "r23" not in succ and "r26" not in succ                       # J's chain, above and below him, is gone
    succ, _ = structure.lower_succ(B, corpus, thiqa, merge=False, rule="node")
    assert succ["r23"] == {"r24"} and succ["r26"] == {"r12"}
    above_matruk = corpus.scale.thresholds["above_matruk"]                # J passes here
    succ, _ = structure.lower_succ(B, corpus, above_matruk, merge=False, drop_edges={("r23", "r24")})
    assert succ["r22"] == {"r23"} and "r24" not in succ.get("r23", set())  # only the rejected link goes
    assert "r25" in succ["r24"] and succ["r25"] == {"r26"}
