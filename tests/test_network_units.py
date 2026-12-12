"""Chronology boundaries and the post hoc fixture run."""

import duckdb
import pandas as pd
import pytest

from itibar import paths
from itibar.network_unit_screen import FLAG_SQL, tightened_flags, written_positions
from itibar.network_unit_strays import movement


def test_chronology_uses_both_independent_rules():
    con = duckdb.connect()
    con.sql("""
        CREATE TABLE rawis(id INT, tabaka INT, birth_year INT, death_year INT);
        INSERT INTO rawis VALUES
            (1, 3, 30, 100), (2, 7, 50, 120),  -- known overlap, four generations
            (3, 4, 96, 120), (4, 4, 95, 120),  -- four and five at teacher's death
            (5, 4, NULL, 20), (6, 4, NULL, NULL),  -- death before teacher's birth, and unknown
            (7, 7, 150, 140), (8, 0, 130, 190); -- inconsistent record, and unknown generation
        CREATE TABLE sanads(id INT, hadith_id INT);
        INSERT INTO sanads SELECT i, i FROM range(2, 9) t(i);
        CREATE TABLE hadiths(id INT, group_id INT, book_id INT);
        INSERT INTO hadiths SELECT id, 9, 10 FROM sanads;
        CREATE TABLE sanad_rawis(sanad_id INT, pos INT, rawi_id INT);
        INSERT INTO sanad_rawis SELECT id, 0, id FROM sanads UNION ALL SELECT id, 1, 1 FROM sanads;
        CREATE TABLE exclusion(id INT);
        INSERT INTO exclusion VALUES (8);
    """)
    rows = con.sql("SELECT sanad_id, generation, years FROM (" + FLAG_SQL + ")").fetchall()
    assert rows == [(2, True, False), (3, False, True), (5, False, True), (7, True, False)]


def test_dates_screen_keeps_only_unlisted_date_conflicts():
    flags = pd.DataFrame({
        "student": [1, 2, 3, 1, 4], "teacher": [5] * 5,
        "generation": [True, True, False, True, False],
        "years": [False, False, True, True, True],
        "listed_citations": [["teacher list"], [], [], ["student list"], ["student list"]],
        "alternates": [[], ["different identity"], [], [], []],
    })
    result = tightened_flags(flags)
    assert result.index.tolist() == [2]
    assert len(flags) == 5


def test_stable_written_name_uses_offsets_and_skips_ambiguous_repeats():
    chain = [(0, 9), (1, 1), (2, 8), (3, 2)]
    mentions = [(1, 0, 3), (1, 4, 7), (2, 8, 11)]
    assert written_positions(chain, mentions, "one one two", {8}) == {3: "two"}


def test_common_link_movement_is_relative_to_the_original_graph():
    graph = {"r1": {"r2", "r3"}, "r2": {"r4"}, "r3": {"r4"}}
    assert movement(["r1"], ["r4"], graph) == "downstream"
    assert movement(["r4"], ["r1"], graph) == "upstream"
    assert movement(["r2"], ["r3"], graph) == "other"
    assert movement(["r2"], [], graph) == "lost"
    assert movement(["r1", "r2"], ["r1"], graph) == "contracted"


def test_fixture_network_unit_outputs():
    out = paths.OUT_DIR / "network_units"
    if not (out / "link_moves.parquet").exists():
        pytest.skip("run the network-units fixture via make ci")
    units = pd.read_parquet(out / "units.parquet")
    assert set(units.unit) == {"C", "R"}
    assert units.unit_id.is_unique
    assert units.loc[units.unit.eq("R"), "unit_id"].str.contains(r"-(?:\d+|none|unnamed)$").all()
    assert (units.k_thiqa_up_all <= units.k_all_all).all()
    chains = pd.read_parquet(out / "chains.parquet")
    assert not chains.duplicated(["unit", "unit_id", "sanad_id"]).any()
    assert set(chains.loc[chains.unit.eq("R"), "sanad_id"]) <= set(chains.loc[chains.unit.eq("C"), "sanad_id"])
    moves = pd.read_parquet(out / "link_moves.parquet").query("scope == 'corpus'")
    assert set(moves.k) == {2, 3}
    assert moves.groupby(["unit_id", "k"]).size().eq(4).all()
    assert moves.loc[moves.n_removed.eq(0), "moves"].eq("same").all()
    tightened = pd.read_parquet(out / "tightened_link_moves.parquet").query("scope == 'corpus'")
    compared = moves.merge(tightened, on=["unit_id", "k", "removal"], suffixes=("_first", "_tight"))
    assert len(compared) == len(moves) == len(tightened)
    assert (compared.n_removed_tight <= compared.n_removed_first).all()
    flags = pd.read_parquet(out / "flagged_links.parquet")
    dates = pd.read_parquet(out / "tightened_flagged_links.parquet")
    expected = flags[flags.years & flags.listed_citations.map(len).eq(0)]
    pd.testing.assert_frame_equal(dates.reset_index(drop=True), expected.reset_index(drop=True))
    if set(flags.sanad_id) == set(dates.sanad_id):
        pd.testing.assert_frame_equal(moves, tightened)
    screened = pd.read_parquet(out / "chronology_units.parquet").query("scope == 'corpus'")
    after = screened.merge(units, on="unit_id", suffixes=("_after", "_before"))
    assert after.n_chains_after.lt(after.n_chains_before).all()
    assert after.k_all_all_after.le(after.k_all_all_before).all()
    scores = pd.read_parquet(out / "scores.parquet")
    assert scores.groupby("half").size().to_dict() == {"development": 48, "full": 48, "held_out": 48}
    assert scores.test.nunique() == 13


def test_critic_screen_uses_final_linked_and_untied_rejections(tmp_path, monkeypatch):
    from itibar.network_unit_screen import rejected_chains

    monkeypatch.setattr(paths, "OUT_DIR", tmp_path)
    d = tmp_path / "ilal"
    d.mkdir()
    links = [(1, "final", "high", "c9-1"), (2, "final", "ambiguous", "c9-1"), (3, "other", "high", "c9-1")]
    pd.DataFrame(links, columns=["case_id", "labelset", "confidence", "cluster_id"]).assign(group_id=9).to_parquet(
        d / "links.parquet")
    pd.DataFrame({"case_id": [1, 2, 3], "labelset": ["final"] * 3, "dispute": ["d"] * 3,
                  "verdict_no": [1] * 3, "by": ["critic"] * 3, "rejected": [["a"]] * 3}).to_parquet(
        d / "verdicts.parquet")
    versions = [(1, 100, "a", "exact", [], "corpus"), (1, 101, "b", "exact", [], "corpus"),
                (1, 102, "a", "full", ["b"], "corpus"), (1, 103, "a", "one_off", [], "corpus"),
                (1, 104, "a", "full", [], "extra"), (2, 105, "a", "exact", [], "corpus"),
                (3, 106, "a", "exact", [], "corpus")]
    pd.DataFrame(versions, columns=["case_id", "sanad_id", "version", "relation", "tied", "source"]).assign(
        group_id=9, labelset="final", dispute="d").to_parquet(d / "version_chains.parquet")
    selected = rejected_chains(duckdb.connect())
    assert selected.sanad_id.tolist() == [100]
    assert selected.linked_cluster.tolist() == ["c9-1"]
