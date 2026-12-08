"""Round 2's instrument (the brief's step 4; reports/wording2_predictions.md §4; DECISIONS D180-D181).

The node test is round 1's (`itibar.wording.core`: the same evidence rules, permutations within compilers, the same
testable rule); a character's weight is its class reliability (round 1) times its tellingness multiplier, from the
texts alone (`itibar.wording2.measure.telling_inputs`):

    multiplier = (1 + ln recurrence) ** -alpha  x  (1 - conflict share) ** beta  x  ((0.5 + change) / 0.5) ** gamma

normalised to mean 1 over the table. `recurrence` is the number of meaning groups its alternation (form, stems, lemmas
or shape) occurs in; `conflict share` its site's four-gamete conflict share (no factor where untested); `change` the
share of its alternation's labelled items whose sense changes. alpha, beta and gamma are fixed on the round-2 bench
and frozen in config/wording2.yaml (`telling`). With alpha = beta = gamma = 0 the test is round 1's (the unweighted
variant).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar.wording2 import measure as M
from itibar.wording2 import split as SP


def formula() -> dict:
    return dict(SP.cfg().get("telling", {"alpha": 0.0, "beta": 0.0, "gamma": 0.0}))


def multipliers(t: pd.DataFrame, alpha: float, beta: float, gamma: float) -> np.ndarray:
    rec = np.maximum(t["recurrence"].to_numpy(float), 1.0)
    share = t["incompat_share"].to_numpy(float)
    ch = t["change_rate"].to_numpy(float)
    ch = np.where(np.isfinite(ch), ch, np.nanmean(ch) if np.isfinite(ch).any() else 0.0)
    m = (1.0 + np.log(rec)) ** -alpha
    m = m * np.where(np.isfinite(share), (1.0 - share) ** beta, 1.0)
    m = m * ((0.5 + ch) / 0.5) ** gamma
    mean = m.mean() if len(m) else 1.0
    return m / mean if mean > 0 else m


def attach(I, t: pd.DataFrame | None, f: dict | None = None) -> dict:
    """Load the multipliers into the core's inputs (`Inputs.tell`, by site code); returns counts. t None or a zero
    formula: round 1's weights."""
    f = formula() if f is None else f
    I.tell = {}
    if t is None or not len(t) or not any(float(f.get(k, 0.0)) for k in ("alpha", "beta", "gamma")):
        return {"weighted": False}
    code = {s: i for i, s in enumerate(I.site_names)}
    m = multipliers(t, float(f["alpha"]), float(f["beta"]), float(f["gamma"]))
    n = 0
    for s, r, x in zip(t["site_id"].astype(str), t["reading_id"].astype(int), m):
        c = code.get(s)
        if c is not None:
            I.tell.setdefault(c, {})[r] = float(x)
            n += 1
    return {"weighted": True, "readings": n, "sites": len(I.tell), "formula": f,
            "multiplier_quantiles": {str(q): float(np.quantile(m, q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)}}


def read_table(path=None) -> pd.DataFrame:
    return pq.read_table(path or (M.OUT / "telling.parquet")).to_pandas()


def thresholds() -> dict:
    """m3, m3_mixed and m6 as the round-2 bench set them (config/wording2.yaml `thresholds`, written with the bench
    gates); round 1's (config/wording.yaml) until then."""
    t = SP.cfg().get("thresholds")
    if t:
        return {k: float(t[k]) for k in ("m3", "m3_mixed", "m6")}
    from itibar.wording import core
    c = core.cfg()
    return {k: float(c[k]) for k in ("m3", "m3_mixed", "m6")}
