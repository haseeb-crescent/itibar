import os

import pytest

from itibar import paths

# GitHub splits the suite over jobs that each hold part of the pipeline's output, and a missing file makes a test
# skip. There (ITIBAR_NO_SKIPS=1) a skip is a failure, except for these, which need the full corpus.
MAY_SKIP = {"tests/test_sayings.py::test_khawarij"}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    if (os.environ.get("ITIBAR_NO_SKIPS") == "1" and report.skipped and not hasattr(report, "wasxfail")
            and item.nodeid not in MAY_SKIP):
        report.outcome, report.longrepr = "failed", f"{item.nodeid} was skipped: {call.excinfo.value}"


def _have_parquet() -> bool:
    return (paths.PARQUET_DIR / "sanad_rawis.parquet").exists()


@pytest.fixture(scope="session")
def con():
    if not _have_parquet():
        pytest.skip(f"no Parquet data at {paths.PARQUET_DIR} (run `make data` or `make fixture-test`)")
    from itibar import data
    return data.views()


@pytest.fixture(scope="session")
def corpus(con):
    from itibar import load
    return load.corpus(con)


@pytest.fixture(scope="session")
def records():
    if not paths.records_path().exists():
        pytest.skip(f"no {paths.records_path()} (run `make bundles`)")
    import pandas as pd
    return pd.read_parquet(paths.records_path())


@pytest.fixture(scope="session")
def chains_table():
    if not paths.chains_path().exists():
        pytest.skip(f"no {paths.chains_path()} (run `make bundles`)")
    import pandas as pd
    return pd.read_parquet(paths.chains_path())
