"""Rates with intervals, and a logistic model on categories. Intervals resample sayings, because the chains of one
saying are not separate evidence."""

from __future__ import annotations

import numpy as np
import pandas as pd

DRAWS = 1000


def weights(codes: np.ndarray, n: int, draws: int, seed: int = 1) -> np.ndarray:
    """draws x n: how often each saying is drawn, with replacement."""
    rng = np.random.default_rng(seed)
    return rng.multinomial(n, np.full(n, 1 / n), size=draws).astype(np.float64)


def rate(x: pd.DataFrame, col: str = "checks", by: str = "saying", draws: int = DRAWS, edge: bool = False) -> dict:
    """The mean of a yes/no (or any) column with a 95% interval that resamples sayings. Where the answer is always the
    same, resampling gives no range at all; with `edge` the exact bound for that many sayings is used there."""
    if not len(x):
        return {"n": 0, "sayings": 0, "rate": None, "low": None, "high": None}
    g = x.groupby(by)[col].agg(["sum", "count"]).to_numpy(float)
    m = g[:, 0].sum() / g[:, 1].sum()
    out = {"n": int(len(x)), "sayings": int(len(g)), "rate": round(float(m), 4)}
    if len(g) < 5:
        return {**out, "low": None, "high": None}
    if edge and m in (0, 1):
        far = 1 - 0.025 ** (1 / len(g))
        return {**out, "low": 0.0 if m == 0 else round(1 - far, 4), "high": 1.0 if m == 1 else round(far, 4)}
    W = weights(g, len(g), draws)
    r = (W @ g[:, 0]) / np.maximum(W @ g[:, 1], 1e-9)
    return {**out, "low": round(float(np.quantile(r, .025)), 4), "high": round(float(np.quantile(r, .975)), 4)}


def difference(x: pd.DataFrame, y: pd.DataFrame, col: str = "checks", by: str = "saying", draws: int = DRAWS,
               ratio: bool = False) -> dict:
    """rate(x) - rate(y), or their ratio, with an interval that resamples the sayings of both together. A ratio to
    nothing has no value, and draws with nothing below the line count as unbounded."""
    ks = pd.Index(sorted(set(x[by]) | set(y[by])))

    def table(d):
        g = d.groupby(by)[col].agg(["sum", "count"]).reindex(ks).fillna(0).to_numpy(float)
        return g[:, 0], g[:, 1]
    (a, n), (b, m) = table(x), table(y)
    if not len(ks) or not n.sum() or not m.sum():
        return {"value": None, "low": None, "high": None}
    W = weights(ks, len(ks), draws)
    with np.errstate(invalid="ignore", divide="ignore"):
        p, q = (W @ a) / (W @ n), (W @ b) / (W @ m)
        r = p / q if ratio else p - q
    r = r[~np.isnan(r)]
    p, q = a.sum() / n.sum(), b.sum() / m.sum()
    lo, hi = (np.quantile(r, .025, method="lower"), np.quantile(r, .975, method="higher")) if len(r) else (None, None)
    num = lambda z: round(float(z), 4) if z is not None and np.isfinite(z) else None  # noqa: E731
    return {"value": num(p / q) if ratio and q else None if ratio else num(p - q), "low": num(lo), "high": num(hi)}


def _fit(X: np.ndarray, k: np.ndarray, n: np.ndarray, b: np.ndarray | None = None, ridge: float = 1e-3) -> np.ndarray:
    b = np.zeros(X.shape[1]) if b is None else b.copy()
    R = np.full(X.shape[1], ridge)
    R[0] = 0
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        g = X.T @ (k - n * p) - R * b
        H = (X * (n * p * (1 - p))[:, None]).T @ X + np.diag(R + 1e-9)
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-7:
            break
    return b


class Model:
    """A logistic model of `checks` on categories. `effect(col, a, b)` is the average change, in points, when every
    citation is moved from level b to level a and everything else stays as it is."""

    def __init__(self, d: pd.DataFrame, cols: dict[str, list], y: str = "checks", draws: int = 300):
        self.cols = {c: [v for v in lv if (d[c] == v).any()] for c, lv in cols.items()}
        d = d[np.logical_and.reduce([d[c].isin(lv) for c, lv in self.cols.items()])]
        self.n = len(d)
        ks = list(self.cols)
        cell = d.groupby(ks, observed=True).ngroup().to_numpy()
        first = d.assign(_c=cell).drop_duplicates("_c").sort_values("_c")
        self.cells = first[ks].reset_index(drop=True)
        self.X = self.design(self.cells)
        nc = len(self.cells)
        say = pd.factorize(d["saying"], sort=True)[0]
        ns = say.max() + 1
        import collections
        agg = collections.defaultdict(lambda: [0.0, 0.0])
        for s, c, v in zip(say, cell, d[y].to_numpy(float)):
            z = agg[(s, c)]
            z[0] += v
            z[1] += 1
        idx = np.asarray(list(agg), dtype=int)
        val = np.asarray(list(agg.values()))
        self.k = np.bincount(idx[:, 1], val[:, 0], nc)
        self.w = np.bincount(idx[:, 1], val[:, 1], nc)
        self.b = _fit(self.X, self.k, self.w)
        self.boot = []
        W = weights(None, ns, draws, seed=2)
        for r in range(draws):
            f = W[r][idx[:, 0]]
            k, n = np.bincount(idx[:, 1], val[:, 0] * f, nc), np.bincount(idx[:, 1], val[:, 1] * f, nc)
            self.boot.append((_fit(self.X, k, n, self.b), n))

    def design(self, cells: pd.DataFrame) -> np.ndarray:
        X = [np.ones(len(cells))]
        for c, lv in self.cols.items():
            X += [(cells[c] == v).to_numpy(float) for v in lv[1:]]
        return np.column_stack(X)

    def _moved(self, b, n, col, level) -> float:
        p = 1 / (1 + np.exp(-(self.design(self.cells.assign(**{col: level})) @ b)))
        return float((p * n).sum() / n.sum())

    def effect(self, col: str, a, b) -> dict:
        if a not in self.cols[col] or b not in self.cols[col]:
            return {"value": None, "low": None, "high": None}
        f = lambda beta, n: self._moved(beta, n, col, a) - self._moved(beta, n, col, b)  # noqa: E731
        r = [f(x, n) for x, n in self.boot]
        return {"value": round(f(self.b, self.w), 4), "low": round(float(np.quantile(r, .025)), 4),
                "high": round(float(np.quantile(r, .975)), 4)}

    def levels(self, col: str) -> dict:
        """The rate with every citation moved to each level in turn."""
        return {str(v): round(self._moved(self.b, self.w, col, v), 4) for v in self.cols[col]}

    def deviance(self) -> float:
        p = np.clip(1 / (1 + np.exp(-(self.X @ self.b))), 1e-9, 1 - 1e-9)
        return float(-2 * (self.k * np.log(p) + (self.w - self.k) * np.log(1 - p)).sum())


def shares(d: pd.DataFrame, cols: dict[str, list], y: str = "checks") -> dict[str, float]:
    """How much of what the model explains is lost when one predictor is left out: its share of the deviance explained
    by all of them together. The rest is shared between predictors."""
    full = Model(d, cols, y, draws=0)
    p = d[y].mean()
    null = -2 * len(d) * (p * np.log(p) + (1 - p) * np.log(1 - p))
    out = {}
    for c in cols:
        less = Model(d, {k: v for k, v in cols.items() if k != c}, y, draws=0)
        out[c] = round((less.deviance() - full.deviance()) / (null - full.deviance()), 4)
    out["explained_of_all"] = round((null - full.deviance()) / null, 4)
    return out
