"""The halves, the settings and the output folder. Everything is written under ITIBAR_TRACES_DIR, or `traces/` in the
output folder; no other output is touched."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from itibar import config, paths
from itibar.answer_key import base as key

THREADS = 4
UNNAMED = 1131
BREAKS = frozenset({30000, 30001, 30002})
NOBODY = BREAKS | {UNNAMED}


def cfg(part: str) -> dict:
    return config.load("traces")[part]


def out_dir(half: str | None = None) -> Path:
    env = os.environ.get("ITIBAR_TRACES_DIR")
    d = Path(env).resolve() if env else paths.OUT_DIR / "traces"
    d = d / half if half else d
    d.mkdir(parents=True, exist_ok=True)
    return d


def seen(rawi_id: int) -> bool:
    """Whether a narrator is in the half on which the names test was settled."""
    h = hashlib.blake2b(f"{cfg('names')['split']}{int(rawi_id)}".encode(), digest_size=8).digest()
    return int.from_bytes(h, "big") % 2 == 0


half_of = key.half_of


def interval(value, draws, digits: int = 4) -> dict:
    d = np.asarray(draws, float)
    d = d[~np.isnan(d)]
    if not len(d) or value is None or np.isnan(value):
        return {"value": None, "low": None, "high": None}
    return {"value": round(float(value), digits), "low": round(float(np.quantile(d, .025)), digits),
            "high": round(float(np.quantile(d, .975)), digits)}


def write(half: str, name: str, r) -> None:
    (out_dir(half) / f"{name}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def read(half: str, name: str):
    return json.loads((out_dir(half) / f"{name}.json").read_text(encoding="utf-8"))


def save(half: str, name: str, d: pd.DataFrame) -> None:
    d.to_parquet(out_dir(half) / f"{name}.parquet", index=False)


def stored(half: str, name: str) -> pd.DataFrame:
    return pd.read_parquet(out_dir(half) / f"{name}.parquet")
