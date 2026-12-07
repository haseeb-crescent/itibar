"""The test bench round trip (D150-D156): the committed bench regenerates byte for byte from bench/params.json,
the text layer runs on it unchanged, and it recovers the truth at the levels reports/text.md gives (the committed
bench/result.json is what this code produces)."""
import json

import pyarrow.parquet as pq
import pytest

from itibar import bench as B

TABLES = {"parquet": ["hadiths", "hadith_rawis", "sanads", "sanad_rawis", "rawis", "books", "book_compilers",
                      "meaning_groups", "meta"],
          "truth": ["versions", "mutations", "narrators", "forgeries", "traditions"]}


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


def test_bench_is_as_hard_as_asked(bench_result):
    """D156: big reports, meaning groups of several sayings, composites and siblings, and at least 100 planted
    forgeries of each type, so 3b can give detection rates with intervals."""
    r = bench_result
    assert len(r["big_reports_versions"]) >= 5 and min(r["big_reports_versions"]) >= 200
    assert r["traditions"]["sibling"] >= 40 and r["traditions"]["composite"] >= 40
    assert all(n >= 100 for n in r["forgeries"].values()) and len(r["forgeries"]) == 5
    # as hard as the corpus where it is measured the same way: members a family of their own or aligned on under
    # half their words (section 8 of reports/text.md gives 9-17% on the corpus)
    assert all(0.05 <= v["either_share"] <= 0.2 for v in r["partial_alignment"].values())


def test_bench_recovery_levels(bench_result):
    r = bench_result
    assert r["attribution"]["single"]["correct"] >= 0.98
    assert r["attribution"]["designated"]["correct"] >= 0.95
    assert r["attribution"]["meeting"]["correct"] >= 0.95
    assert r["alternative_last_chain"]["truth_last"]["correct"] >= 0.95
    for kind in ("full", "partial", "same_as", "similar_to", "same_except"):
        assert r["kinds"][kind]["correct"] >= 0.9, kind
    assert r["references"]["resolved_correctly"] >= 0.95
    # grouping on a bench whose texts are retold as often as the corpus's: the corpus's own calibration is
    # precision 97.7%, recall 85.6% (reports/text.md section 7)
    assert r["clusters"]["pairs_precision"] >= 0.9 and r["clusters"]["pairs_recall"] >= 0.8
    assert r["families"]["purity"] >= 0.95
    assert r["shared_readings_all"] >= 0.85
    assert r["class_agreement"] >= 0.85
    assert r["coverage_past_cut"].get("omission", 0) <= 2
    assert r["noise"]["sites_where_they_differ"] == 0
