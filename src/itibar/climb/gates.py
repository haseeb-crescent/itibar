"""Machine-readable status of the development checks. Never start a holdout here."""

import json

from itibar import paths
from itibar.climb.ledger import ROOT


def run():
    tests = ROOT / "tests"
    labels = paths.ROOT / "labels/climb"
    audit = json.loads((ROOT / "audit.json").read_text())
    calibrated = json.loads((ROOT / "pairs/calibration.json").read_text())
    choice = calibrated["selected"]["same_text"]
    readings = {
        name: json.loads((tests / f"controls-{name}.json").read_text())
        for name in ("0.75", "0.80")
    }
    checked = {f"{r['stratum']}/{r['position']}": r["eligible"] for r in audit}
    result = {
        "status": "development only",
        "paired_gold": "missing independent stopped anchors",
        "held_out_run": False,
        "threshold": choice["threshold"] if choice else None,
        "precision_pass": bool(choice and choice["precision"] >= 0.97),
        "eligible_endpoints": [
            k for k, v in checked.items() if v and not k.startswith("histories/")
        ],
        "controls": {
            k: {test: row["pass"] for test, row in v.items()}
            for k, v in readings.items()
        },
        "sample_frozen": (ROOT / "pairs/development.jsonl").read_bytes()
        == (labels / "development_pairs.jsonl").read_bytes(),
        "chapter_denominator": "unavailable",
        "scores_released": [],
    }
    payload = json.dumps(result, indent=2) + "\n"
    for directory in (tests, paths.REPORTS_DIR / "climb"):
        (directory / "gates.json").write_text(payload)
    print(payload)


if __name__ == "__main__":
    run()
