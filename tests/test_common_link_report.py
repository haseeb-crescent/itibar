"""What stands on Juynboll's rule beside ours: the corrected chains, the report and its tables, and the site's words
(DECISIONS D266-D270)."""

import re

import pandas as pd
import pytest

from itibar import common_link_report as C
from itibar import common_link_rules as rules
from itibar import config, data, network_units, paths
from itibar.cases import quotes
from itibar.site import view
from tests.test_common_link_rules import S, X, fan
from tests.test_common_link_rules import corpus as people

FIXTURE = paths.ROOT / "tests" / "fixture" / "parquet"


def chains(con, name="sanad_rawis"):
    d = con.execute(f"SELECT sanad_id, pos, rawi_id FROM {name} ORDER BY sanad_id, pos").df()
    return d.groupby("sanad_id")["rawi_id"].agg(list), d


def test_only_the_listed_chains_are_corrected_and_the_source_can_still_be_read():
    (before, _), (after, rows) = (chains(data.views(parquet_dir=FIXTURE, correct=c)) for c in (False, True))
    listed = {s for c in config.load("chain_corrections")["corrections"] for s in c["sanad_ids"]}
    assert len(listed) == 8 and listed <= set(before.index)
    assert {s for s in before.index if before[s] != after[s]} == listed
    for s in (320050, 320051, 320052, 320053, 320054, 320055):
        assert after[s] == [8272 if r == 8271 else r for r in before[s]] and 8271 in before[s]
    for s in (349231, 349232):
        assert after[s] == [*before[s][:-1], 5719, 5913]
    at = rows.groupby("sanad_id")["pos"].agg(list)
    assert all(v == list(range(v[0], v[0] + len(v))) for v in at[list(listed)])


def test_a_reader_of_the_raw_table_gets_the_corrected_chains_by_name():
    con = data.views(parquet_dir=FIXTURE, correct=False)
    data.chain_table(con, "fixed", parquet_dir=FIXTURE)
    assert chains(con, "fixed")[0].equals(chains(data.views(parquet_dir=FIXTURE))[0])
    assert 8271 in chains(con)[0][320050]


def test_every_correction_says_what_it_rests_on():
    for c in config.load("chain_corrections")["corrections"]:
        assert c["written"] and c["why"] and len(c["evidence"]) >= 2
        assert all(e["says"] for e in c["evidence"])


# ------------------------------------------------------------------ the results module

def test_fan_counts_his_students_and_those_who_have_students():
    chs = fan((S[0], X[0]), (S[0], X[1]), (S[1], X[2]), (S[1], X[3]), (S[2], X[4]))
    assert rules.fan(chs, people(), 1, 3) == {"students": 3, "students_1": 3, "students_2": 2, "students_3": 0}
    assert rules.fan([], people(), 1, 3)["students"] == 0


def test_moved_compares_each_unit_with_our_rule():
    def row(rule, gid, links):
        return {"books": "all", "rule": rule, "unit": "G", "group_id": gid, "companion": -1, "links": links}
    df = pd.DataFrame([row("itibar", 1, ["1"]), row("itibar", 2, ["1", "2"]), row("itibar", 3, ["1"]), row("itibar", 4, ["1"]),
                       *[r for rule in (*rules.RULES[1:], rules.LOOSE) for r in (
                           row(rule, 1, ["1"]), row(rule, 2, ["2"]), row(rule, 3, ["9"]), row(rule, 4, []))]])
    m = rules.moved(df).set_index("rule").loc["juynboll"]
    assert (m.units, m.found, m.same, m.some_shared, m.none_shared) == (4, 3, 1, 1, 1)


def test_a_variant_of_the_saying_level_network_has_its_own_place():
    assert network_units.out_dir("juynboll") == network_units.out_dir() / "variants" / "juynboll"


# ------------------------------------------------------------------ the report

def test_the_report_is_what_its_committed_tables_give():
    assert C.REPORT.read_text(encoding="utf-8") == C.text()


def test_every_table_of_the_report_is_committed_and_linked():
    text = C.REPORT.read_text(encoding="utf-8")
    assert {p.stem for p in C.TABLES.glob("*.parquet")} == set(C.NAMES)
    for n in C.NAMES:
        assert f"(common_link_rules/{n}.parquet)" in text, n


def test_his_links_are_ours_or_below_ours():
    """Nothing of his can stand where ours finds nobody."""
    m = C.read("moved")
    assert (m["found"] == m["same"] + m["some_shared"] + m["none_shared"]).all()
    for scope in ("G", "K"):
        for books in (C.ALL, C.HIS_BOOKS):
            found = [C.census(scope, r, books).with_link for r in ("itibar", "juynboll_loose", "juynboll", "juynboll_strict")]
            assert found == sorted(found, reverse=True)


def test_ibn_al_madini_is_quoted_from_the_page():
    q = quotes.quote(C.SIX_QUOTE)
    assert q["url"] == "https://shamela.ws/book/2170/61"
    shown = re.search("«(.*)»", C.REPORT.read_text(encoding="utf-8").split("> ", 1)[1])[1]
    assert re.sub(r"\(.\) ", "", quotes.normalize(q["text"])) == quotes.normalize(shown)


def test_the_glossary_counts_are_the_reports():
    body = next(e for e in config.load("glossary")["terms"] if e["id"] == "common-link")["body"]
    m = C.read("moved").set_index(["books", "scope", "rule"]).loc[(C.ALL, "G", "juynboll")]
    ours = C.census("G", "itibar")
    said = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\d", body)]
    assert said == [m.found, m.units, ours.with_link, m.same, m.found, m.some_shared, m.none_shared]


# ------------------------------------------------------------------ the site

class Names:
    def html(self, node):
        return view.Markup(f"<b>{node}</b>")


@pytest.mark.parametrize("ours, his, says", [
    (["r1"], [], "It has no common link: no narrator here has three students who each passed it to at least two more."),
    (["r1"], ["r1"], "That narrator is also its common link, with three students"),
    (["r1", "r2"], ["r2", "r1"], "They are also its common links, each with three students"),
    (["r1"], ["r2"], "Its common link is r2 (d. 143 AH (760–761 CE)), the first narrator with three students"),
    (["r1"], ["r2", "r3"], "Its common links are r2 (d. 143 AH (760–761 CE)) and r3 (d. 143 AH (760–761 CE)), the first narrators"),
    (["r1"], ["r2", "r3", "r4", "r5"], "It has 4 common links, the first narrators with three students"),
])
def test_each_page_says_what_his_rule_gives(ours, his, says):
    text = str(view.common_link_sentence({"common_links": ours, "common_links_juynboll": his,
                                          "cl_juynboll_death_year": [143] * len(his),
                                          "cl_juynboll_death_year_raw": ["143"] * len(his)}, Names()))
    assert "glossary/#common-link" in text
    assert re.sub("<[^>]+>", "", text).startswith(says)


@pytest.mark.parametrize("links, says", [
    ([], None),
    (["r1"], "Its chains first split at r1 (d. 143 AH (760–761 CE)): 2 students carry it on from him."),
    (["r1", "r2"], "Its chains first split at 2 narrators: r1 and r2."),
    (["r1", "r2", "r3", "r4"], "Its chains first split at 4 different narrators, among them r1, r2 and r3."),
])
def test_each_page_says_where_the_chains_first_split(links, says):
    """Our own common link. The receipt and the columns keep their names (D271)."""
    steps = {"structure": [{"check": "Common links", "data": {"qualifying_branches": {"r1": ["a", "b"]}}}]}
    text = view.split_sentence({"common_links": links, "cl_death_year": [143] * len(links),
                                "cl_death_year_raw": ["143"] * len(links)}, Names(), steps)
    assert (text and re.sub("<[^>]+>", "", str(text))) == says
    assert text is None or "glossary/#first-split" in text


@pytest.mark.parametrize("counts, says", [({"common_juynboll": 3}, "the common link of 3 sayings and the first split of 1 saying."),
                                         ({}, "He is the first split of 1 saying.")])
def test_a_narrator_page_leaves_his_count_out_when_the_release_has_none(tmp_path, counts, says):
    """The live site is built from a pinned release. One made before D266 has no count by his rule."""
    from itibar.site.pages import Pages
    person = {"id": 5, "name": "x", "rank": None, "has_tadlis": False, "nickname": None}
    page = Pages(tmp_path).page("narrators/5", "narrator.html", "x", lazy=True, declared={}, person=person, ar="x",
                                role_counts={"common": 1, "cut": 2, "routes": 4, **counts})
    text = " ".join(re.sub(r"<[^>]+>", " ", (page / "index.html").read_text(encoding="utf-8")).split())
    assert says in text and ("common link" in text) == bool(counts)


def test_a_theme_page_lists_the_common_link_and_the_first_split(tmp_path):
    from itibar.site.pages import Pages
    years = lambda n: {"death_year": [143] * n, "death_year_raw": ["143"] * n}  # noqa: E731
    theme = {"group_id": 7, "common_links": [f"r{i}" for i in range(1, 7)], "common_links_juynboll": ["r9"],
             **{f"cl_{k}": v for k, v in years(6).items()}, **{f"cl_juynboll_{k}": v for k, v in years(1).items()}}
    ours, his = view.common_links(theme, Names())
    assert [len(ours), len(his)] == [6, 1] and "143 AH" in his[0]["died"]
    show = dict(theme=theme, rows=[], heads={}, companions={}, number_class=None, grade_code=None)
    pages = Pages(tmp_path)
    for links, text in ((his, "Common link <b>r9</b>"), ([], "Common link none")):
        page = pages.page("reports/7", "theme.html", "A theme", common=ours, common_juynboll=links, **show) / "index.html"
        facts = re.search(r"<dl class=\"?facts\"?>(.*?)</dl>", page.read_text(encoding="utf-8"), re.S).group(1)
        plain = " ".join(re.sub(r"</?(?!b\b)[a-z][^>]*>", " ", facts).split())
        assert "<b>r4</b> d. 143 AH" in plain and "<b>r5</b>" not in plain and "and 2 more" in plain and text in plain


def test_a_case_page_names_the_common_link_and_the_first_split(con, corpus):
    """The opening hadith: ours is ʿAlqama, because one late chain gives him a second student; his is Yaḥyā."""
    from types import SimpleNamespace

    from itibar import load
    from itibar.cases.catalogue import Episode
    here = {c.sanad_id for c in load.chains_by_group(con, [319])[319] if c.rawis and c.rawis[-1] == 5913}
    case = SimpleNamespace(gs=[319], path=here, inputs=SimpleNamespace(con=con, corpus=corpus), label_for=lambda v: f"r{v}")
    note = Episode.link_note(case)
    assert "have one common link, **r8272**." in note and "have one first split, **r5719** (" in note


def test_the_site_calls_our_measure_the_first_split():
    """The reports on the findings pages were written before D271 and call ours the common link."""
    from itibar.site import findings, plainmd
    assert plainmd.our_name("Common links, a partial common link, the common link.") == (
        "First splits, a partial common link, the first split.", True)
    assert plainmd.our_name("Juynboll and his common link")[1] is False
    assert plainmd.our_name("κ counts lines.") == ("κ counts lines.", False)
    assert findings.FIRST_SPLIT <= {slug for _, slug, *_ in findings.FINDINGS}


def test_the_figure_names_both():
    import csv

    from itibar.narrators import RULES
    assert RULES == {"common_links_juynboll": "Common link", "common_links": "First split"}
    with (paths.FIGURES_DIR / "fig4_cl_death_years.csv").open(encoding="utf-8") as f:
        assert {r["rule"] for r in csv.DictReader(f)} == set(RULES.values())
