"""The gold set (D146): every hand-collated expectation in tests/gold/text_gold.yaml holds on the outputs, apart from
the failures the file lists as known (each still fails, so a fix is noticed). On the CI fixture, which carries the
gold groups whole, entries marked corpus_only are skipped."""
import pytest

from itibar import paths
from itibar.text import gold as G


def _results():
    if not (paths.OUT_DIR / "sites.parquet").exists() or not G.GOLD.exists():
        pytest.skip("no text-layer outputs")
    return G.run()


def test_gold_expectations_hold():
    res = _results()
    bad = [(r["id"], name, detail) for r in res for name, ok, detail, known in r["checks"] if not ok and not known]
    assert not bad, "\n".join(f"{i}: {n} ({d[:120]})" for i, n, d in bad)


def test_known_gold_failures_still_fail():
    res = _results()
    fixed = [(r["id"], name) for r in res for name, ok, _, known in r["checks"] if ok and known]
    assert not fixed, f"known failures now pass, drop them from the gold file: {fixed}"
