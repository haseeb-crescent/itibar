"""The text layer is reproducible (3b step 0, D158): two builds of the fixture with different hash seeds and worker
counts agree byte for byte, and their content matches the digest committed in tests/fixture/text_digest.json, which
was made on another machine (CI runs this on Linux; the digest came from a Mac). Needs `make ci`'s earlier stages
(.ci-out/chains.parquet and .ci-out/network/chains.parquet)."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from itibar import paths
from itibar.text import digest as D


@pytest.fixture(scope="module")
def builds(tmp_path_factory):
    if not all((paths.OUT_DIR / rel).exists() for rel in D.UPSTREAM):
        pytest.skip("needs chains.parquet and network/chains.parquet (make ci runs them first)")
    if not (paths.PARQUET_DIR / "hadiths.parquet").exists():
        pytest.skip("no source parquet")
    root = tmp_path_factory.mktemp("repro")
    with ThreadPoolExecutor(2) as pool:                 # the two builds share nothing but their read-only inputs
        a = pool.submit(D.rebuild, root / "a", workers=1, hashseed=1)
        b = pool.submit(D.rebuild, root / "b", workers=3, hashseed=271828)
        return a.result(), b.result()


def test_two_builds_agree_byte_for_byte(builds):
    a, b = builds
    assert set(a) == set(D.OUTPUTS)
    assert D.compare(a, b, "bytes") == []


def test_content_matches_the_committed_digest(builds):
    if paths.PARQUET_DIR.resolve() != (paths.FIXTURE_DIR / "parquet").resolve():
        pytest.skip("the committed digest is the fixture's")
    a, _ = builds
    want = json.loads(D.GOLDEN.read_text(encoding="utf-8"))
    assert D.compare(want, a, "content") == []
