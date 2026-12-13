"""Reproduce development outputs without a model call or a held-out code path."""

import json
import shutil

from itibar import paths
from itibar.climb import (
    census,
    controls,
    coverage,
    examples,
    gates,
    ledger,
    network,
    pairs,
    profiles,
    publish,
)


def main():
    root = paths.OUT_DIR / "climb"
    frozen = paths.ROOT / "labels/climb"
    census.run()
    profiles.run()
    publish.run()
    pairs.retrieve()
    pairs.sample()
    sample = pairs.OUT / "development.jsonl"
    if sample.read_bytes() != (frozen / "development_pairs.jsonl").read_bytes():
        raise ValueError(
            "Development sample drift. Cannot transfer the frozen reading."
        )
    shutil.copyfile(frozen / "sonnet.jsonl", pairs.OUT / "sonnet.jsonl")
    pairs.evaluate()
    selected = json.loads((pairs.OUT / "calibration.json").read_text())["selected"][
        "same_text"
    ]
    if selected is None:
        return
    ledger.run()
    network.run()
    controls.run()
    coverage.run()
    examples.run()
    gates.run()
    for path in sorted((root / "tests").glob("controls-*.json")):
        shutil.copyfile(path, paths.REPORTS_DIR / "climb" / path.name)


if __name__ == "__main__":
    main()
