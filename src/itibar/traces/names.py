"""How common each name was, year by year, and what that says about a group of men.

Two questions are put to a group. *When?* The shift in years at which the group's names are likeliest. *What share?* If
part of the group was invented by men who knew the names of another time, the share that makes the names likeliest."""

from __future__ import annotations

import numpy as np
import pandas as pd

from itibar.traces import base

FIELDS = ("own", "father", "grandfather")
SHARES = np.linspace(0, 1, 101)
SHIFTS = np.arange(-60, 121, 2.5)
CAP = 20.0


def grid() -> np.ndarray:
    a, b, s = base.cfg("names")["years"]
    return np.arange(a, b + 1, s, dtype=float)


class Pools:
    """For each field, how likely each name is in each year, from known men. A name seen fewer than `min_count` times goes
    with the other rare ones, in two groups: servant-of-God names and the rest."""

    def __init__(self, known: pd.DataFrame, fields=FIELDS):
        c, self.grid, self.t = base.cfg("names"), grid(), {}
        for f in fields:
            d = known[known[f].notna() & known["year"].notna()]
            n = d[f].value_counts()
            ix = {x: i for i, x in enumerate(sorted(n.index[n >= c["min_count"]]))}
            years, at = np.unique(d["year"].to_numpy(float), return_inverse=True)
            C = np.zeros((len(years), len(ix) + 2))
            np.add.at(C, (at, self.code(d[f], ix)), 1)
            K = np.exp(-.5 * ((self.grid[:, None] - years[None, :]) / c["bandwidth"]) ** 2)
            q = (C.sum(0) + .5) / (C.sum() + .5 * C.shape[1])
            S = K @ C
            P = (S + c["prior"] * q) / (S.sum(1, keepdims=True) + c["prior"])
            self.t[f] = (ix, np.log(P), np.log(P[:, :len(ix)].sum(1)))

    @staticmethod
    def code(names, ix: dict) -> np.ndarray:
        return np.array([ix.get(n, len(ix) + n.startswith(("عبد ", "عبيد "))) for n in names], dtype=int)

    def loglik(self, d: pd.DataFrame, fields=None, rare: bool = True) -> np.ndarray:
        """men x years. With `rare` off, a rare name says nothing, and a common one is weighed among common names only."""
        L = np.zeros((len(d), len(self.grid)))
        for f in fields or self.t:
            ix, P, common = self.t[f]
            m = np.flatnonzero(d[f].notna().to_numpy())
            code = self.code(d[f].iloc[m], ix)
            if not rare:
                m, code = m[code < len(ix)], code[code < len(ix)]
                L[m] += P[:, code].T - common[None, :]
            else:
                L[m] += P[:, code].T
        return L


def at(L: np.ndarray, years) -> np.ndarray:
    """Each man's log-likelihood at his own year, between the grid's steps."""
    g = grid()
    y = np.clip(np.broadcast_to(np.asarray(years, float), (len(L),)), g[0], g[-1])
    i = np.clip(((y - g[0]) / (g[1] - g[0])).astype(int), 0, len(g) - 2)
    w, r = (y - g[i]) / (g[1] - g[0]), np.arange(len(L))
    return L[r, i] * (1 - w) + L[r, i + 1] * w


def shift(L: np.ndarray, place: np.ndarray, w=None) -> float:
    w = np.ones(len(L)) if w is None else w
    return float(SHIFTS[np.argmax([w @ at(L, place + d) for d in SHIFTS])])


def ratio(L: np.ndarray, place: np.ndarray, year: float) -> np.ndarray:
    """How many times likelier his names are among men who died about `year` than among men of his place."""
    return np.exp(np.clip(at(L, year) - at(L, place), -CAP, CAP))


def share(R: np.ndarray, w=None) -> float:
    """The likeliest share of the group that comes from the other year's pool."""
    w = np.ones(len(R)) if w is None else w
    if not len(R):
        return np.nan
    return float(SHARES[np.argmax(np.log(1 - SHARES[:, None] + SHARES[:, None] * R[None, :]) @ w)])


def cross_fitted(known: pd.DataFrame, folds: int = 8, of=FIELDS, **k) -> np.ndarray:
    """Known men judged by pools that do not hold them."""
    fold = np.random.default_rng(2).integers(0, folds, len(known))
    out = np.zeros((len(known), len(grid())))
    for f in range(folds):
        out[fold == f] = Pools(known[fold != f], of).loglik(known[fold == f], **k)
    return out
