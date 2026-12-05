"""The test bench round trip (D150-D156): the committed bench regenerates byte for byte from bench/params.json,
the text layer runs on it unchanged, and it recovers the truth at the levels reports/text.md gives (the committed
bench/result.json is what this code produces)."""
import json

import pyarrow.parquet as pq
import pytest

from itibar import bench as B

TABLES = {"parquet": ["hadiths", "hadith_rawis", "sanads", "sanad_rawis", "rawis", "books", "book_compilers",
                      "meaning_groups", "meta"],
          "truth": ["versions", "mutations", "narrators", "forgeries"]}


def _need():
    if not B.PARAMS.exists():
        pytest.skip("no bench/params.json")


def test_bench_regenerates_identically(tmp_path):
    _need()
    B.generate(parquet_dir=tmp_path / "parquet", truth_dir=tmp_path / "truth")
    for sub, names in TABLES.items():
        for name in names:
            got = pq.read_table(tmp_path / sub / f"{name}.parquet")
            want = pq.read_table(B.DIR / sub / f"{name}.parquet")
            assert got.equals(want), f"bench/{sub}/{name}.parquet differs from a fresh generate"


def test_bench_is_in_the_source_schema():
    _need()
    from itibar import paths
    src = paths.FIXTURE_DIR / "parquet"
    for name in ("hadiths", "hadith_rawis", "sanads", "sanad_rawis"):
        want = {f.name: f.type for f in pq.read_schema(src / f"{name}.parquet")}
        got = {f.name: f.type for f in pq.read_schema(B.PARQUET / f"{name}.parquet")}
        missing = {k for k in want if k not in got}
        assert not missing, f"{name}: columns missing from the bench: {missing}"
        assert all(got[k] == want[k] for k in want), f"{name}: column types differ from the source"


@pytest.fixture(scope="module")
def bench_result(tmp_path_factory):
    _need()
    out = tmp_path_factory.mktemp("bench_out")
    B.run_text_layer(out_dir=out)
    return B.evaluate(out_dir=out, result=None)


def test_bench_result_is_the_committed_one(bench_result):
    assert bench_result == json.loads(B.RESULT.read_text(encoding="utf-8"))


def test_bench_recovery_levels(bench_result):
    r = bench_result
    assert r["attribution"]["single"]["correct"] >= 0.98
    assert r["attribution"]["designated"]["correct"] >= 0.9
    assert r["attribution"]["meeting"]["correct"] >= 0.95
    assert r["alternative_last_chain"]["truth_last"]["correct"] >= 0.95
    for kind in ("full", "partial", "same_as", "similar_to"):
        assert r["kinds"][kind]["correct"] >= 0.9, kind
    assert r["references"]["resolved_correctly"] >= 0.95
    assert r["clusters"]["pairs_precision"] >= 0.98 and r["clusters"]["pairs_recall"] >= 0.98
    assert r["shared_readings_all"] >= 0.85
    assert r["class_agreement"] >= 0.85
    assert r["coverage_past_cut"].get("omission", 0) <= 2
    assert r["noise"]["sites_where_they_differ"] == 0
