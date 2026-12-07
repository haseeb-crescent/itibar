"""Run-level statistics of 3b (reports/wording_predictions.md §3-§4), on the tables of `wording.core.run`.

Declared nodes (Benjamini-Hochberg over all testable nodes), testable and verified depth, mismatch flags at the
bench's m3, the fidelity model (Poisson regression with an offset, then gamma-Poisson empirical Bayes), nesting at
the bench's m6 and independent companion lines. The bootstrap is over reports (narrators for Q4) with the plan's
seed; claims are scored three-valued as in `network_stats`."""

from __future__ import annotations

from collections import defaultdict
from functools import lru_cache

import numpy as np
import pandas as pd

from itibar.network_stats import Est, NAN

SEED, BOOT = 20261207, 1000
ALPHA = 0.05
BANDS = [(1, 1), (2, 4), (5, 7), (8, 10), (11, 99)]


# ---------------------------------------------------------------- intervals

@lru_cache(maxsize=16)
def _weights(n: int) -> np.ndarray:
    rng = np.random.default_rng([SEED, n])
    return rng.multinomial(n, np.full(n, 1 / n), size=BOOT).astype(np.float64)


def boot(sums: np.ndarray, f, n: int | None = None) -> Est:
    """`sums`: one row per unit (report, narrator), one column per quantity; `f(column totals)` vectorised over rows."""
    sums = np.asarray(sums, dtype=np.float64)
    if sums.ndim == 1:
        sums = sums[:, None]
    if len(sums) == 0:
        return NAN
    with np.errstate(divide="ignore", invalid="ignore"):
        point = float(f(sums.sum(axis=0)[None, :])[0])
        reps = f(_weights(len(sums)) @ sums)
    reps = reps[np.isfinite(reps)]
    if not np.isfinite(point) or len(reps) < BOOT * 0.9:
        return Est(point, np.nan, np.nan, n if n is not None else len(sums))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return Est(point, float(lo), float(hi), n if n is not None else len(sums))


def share(flag: pd.Series, unit: pd.Series, weight: pd.Series | None = None) -> Est:
    """Weighted share of `flag`, bootstrapped over `unit` (reports)."""
    w = pd.Series(1.0, index=flag.index) if weight is None else weight.astype(float)
    s = pd.DataFrame({"a": flag.astype(float) * w, "n": w}).groupby(unit.to_numpy()).sum()
    return boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1])


def wilson(x: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (float(c - h), float(c + h))


def clopper_pearson(x: int, n: int) -> tuple[float, float]:
    """Exact binomial 95% interval (bisection on the binomial tails, in logs; no scipy)."""
    from math import exp, lgamma, log
    if n == 0:
        return (np.nan, np.nan)

    def pmf(k, p):
        if p <= 0:
            return 1.0 if k == 0 else 0.0
        if p >= 1:
            return 1.0 if k == n else 0.0
        return exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1) + k * log(p) + (n - k) * log(1 - p))

    def tail_ge(p):
        return sum(pmf(k, p) for k in range(x, n + 1))

    def tail_le(p):
        return sum(pmf(k, p) for k in range(0, x + 1))

    def solve(f, increasing):
        a, b = 0.0, 1.0
        for _ in range(50):
            m = (a + b) / 2
            if (f(m) < 0.025) == increasing:
                a = m
            else:
                b = m
        return (a + b) / 2
    lo = 0.0 if x == 0 else solve(tail_ge, True)
    hi = 1.0 if x == n else solve(tail_le, False)
    return (float(lo), float(hi))


# ---------------------------------------------------------------- nodes and depth (§3.1-3.2)

def bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q-values."""
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p, kind="stable")
    q = p[o] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.minimum(q, 1.0)
    return out


def declare(nodes: pd.DataFrame, q: float = 0.05, alpha: float = ALPHA) -> pd.DataFrame:
    """passed (p <= alpha), declared (BH q <= q over all testable nodes) and reversed (reverse p <= alpha)."""
    n = nodes.copy()
    t = n["testable"].fillna(False).astype(bool)
    n["q"] = np.nan
    n.loc[t, "q"] = bh(n.loc[t, "p"].to_numpy())
    n["passed"] = t & (n["p"] <= alpha)
    n["declared"] = t & (n["q"] <= q)
    n["reversed"] = t & (n["p_rev"] <= alpha)
    return n


def depths(nodes: pd.DataFrame) -> pd.DataFrame:
    """Per report: testable depth (its highest testable node), verified depth (its highest declared node with no
    reversed testable descendant) and the strict variant (every testable descendant declared)."""
    rows = []
    t = nodes[nodes["testable"].fillna(False).astype(bool)]
    for rep, g in t.groupby("report_id", sort=True):
        g = g.sort_values(["depth", "node"])
        paths = g["node"].tolist()
        dec = g["declared"].to_numpy()
        rev = g["reversed"].to_numpy()
        top = g.iloc[0]
        ver = strict = None
        for k, (pth, d) in enumerate(zip(paths, dec)):
            if not d:
                continue
            desc = [j for j, q in enumerate(paths) if q.startswith(pth + "/")]
            if ver is None and not any(rev[j] for j in desc):
                ver = k
            if strict is None and all(dec[j] for j in desc):
                strict = k
            if ver is not None and strict is not None:
                break
        row = {"report_id": rep, "testable_depth": int(top["depth"]), "testable_node": top["node"],
               "testable_narrator": int(top["narrator"]), "n_testable": len(g),
               "verified_depth": np.nan, "verified_node": None, "verified_narrator": np.nan,
               "strict_depth": np.nan}
        if ver is not None:
            v = g.iloc[ver]
            row.update(verified_depth=int(v["depth"]), verified_node=v["node"], verified_narrator=int(v["narrator"]))
        if strict is not None:
            row["strict_depth"] = int(g.iloc[strict]["depth"])
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- mismatch (§3.3)

def scores(versions: pd.DataFrame) -> pd.DataFrame:
    """One row per (version, node) score."""
    v = versions[["report_id", "version_id", "score_depth", "score_D", "score_branch", "score_kind",
                  "score_mixed"]]
    v = v[v["score_depth"].map(len) > 0]
    if not len(v):
        return pd.DataFrame(columns=["report_id", "version_id", "depth", "D", "branch", "kind", "mixed"])
    e = v.explode(["score_depth", "score_D", "score_branch", "score_kind", "score_mixed"])
    e = e.rename(columns={"score_depth": "depth", "score_D": "D", "score_branch": "branch", "score_kind": "kind",
                          "score_mixed": "mixed"})
    e["depth"] = e["depth"].astype(int)
    e["D"] = e["D"].astype(float)
    e["mixed"] = e["mixed"].astype(float)
    return e.reset_index(drop=True)


def flags(versions: pd.DataFrame, m3: float, m3_mixed: float | None = None) -> pd.DataFrame:
    """Per version with words of its own and at least one scored node: its largest D and mixed score, whether it
    sits with another branch at m3 (flagged) and where: the lowest such node (§3.3)."""
    e = scores(versions)
    out = versions[["report_id", "cluster_id", "version_id", "companion", "path", "compiler", "weight", "asserted",
                    "kind"]].copy()
    out = out[~out["asserted"]]
    if not len(e):
        for c in ("scored", "D_max", "mixed_max", "flagged", "mixed_flag", "flag_depth", "flag_branch", "flag_kind"):
            out[c] = np.nan
        return out
    agg = e.groupby(["report_id", "version_id"]).agg(D_max=("D", "max"), mixed_max=("mixed", "max")).reset_index()
    hit = e[e["D"] >= m3].sort_values(["report_id", "version_id", "depth"])
    low = hit.groupby(["report_id", "version_id"]).tail(1)[["report_id", "version_id", "depth", "branch", "kind"]]
    low = low.rename(columns={"depth": "flag_depth", "branch": "flag_branch", "kind": "flag_kind"})
    out = out.merge(agg, on=["report_id", "version_id"], how="left").merge(low, on=["report_id", "version_id"],
                                                                           how="left")
    out["scored"] = out["D_max"].notna()
    out["flagged"] = out["D_max"] >= m3
    out["mixed_flag"] = out["mixed_max"] >= (m3 if m3_mixed is None else m3_mixed)
    return out


def calibrate(values: np.ndarray, share: float) -> float:
    """The threshold that flags at most `share` of `values` (a value flags when it is at least the threshold)."""
    v = np.sort(np.asarray(values, float))[::-1]
    n = len(v)
    if n == 0:
        return np.inf
    k = int(np.floor(share * n))
    if k >= n:
        return -np.inf
    return float(np.nextafter(v[k], np.inf))


# ---------------------------------------------------------------- fidelity (§3.5)

def poisson_irls(y: np.ndarray, X: np.ndarray, offset: np.ndarray, iters: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """Poisson regression with a log link and an offset; returns (coefficients, fitted means)."""
    beta = np.zeros(X.shape[1])
    beta[0] = np.log(max(y.sum(), 1e-9) / max(np.exp(offset).sum(), 1e-9))
    for _ in range(iters):
        eta = X @ beta + offset
        mu = np.exp(np.clip(eta, -30, 30))
        z = eta - offset + (y - mu) / np.maximum(mu, 1e-12)
        W = mu
        XtW = X.T * W
        new = np.linalg.solve(XtW @ X + 1e-8 * np.eye(X.shape[1]), XtW @ z)
        if np.max(np.abs(new - beta)) < 1e-10:
            beta = new
            break
        beta = new
    return beta, np.exp(np.clip(X @ beta + offset, -30, 30))


def eb_gamma(y: np.ndarray, E: np.ndarray) -> tuple[float, np.ndarray]:
    """Gamma-Poisson empirical Bayes: relative risks r ~ Gamma(a, a); a by maximum marginal (negative binomial)
    likelihood on a grid; returns (a, posterior mean of r = (y + a) / (E + a))."""
    from math import lgamma
    y = np.asarray(y, float)
    E = np.asarray(E, float)
    lg = np.vectorize(lgamma)
    best, ba = -np.inf, 1.0
    for a in np.exp(np.linspace(np.log(0.05), np.log(200), 120)):
        ll = (lg(y + a) - lg(a) + a * np.log(a / (a + E)) + y * np.log(np.maximum(E, 1e-12) / (a + E))).sum()
        if ll > best:
            best, ba = ll, a
    return float(ba), (y + ba) / (E + ba)


def fidelity(entries: pd.DataFrame, opps: pd.DataFrame, tabaka: dict, meaning: dict, min_opps: int = 5,
             labels: dict | None = None) -> pd.DataFrame:
    """Per narrator: opportunities, meaning-weighted entries at them, the model's expected count and the shrunken
    rate (posterior mean relative risk). `meaning`: class -> population P(changed); `labels`: optional
    (cluster_id, site_id, reading_id) -> weight."""
    if not len(opps):
        return pd.DataFrame()
    e = entries[(entries["placed"] == "entry") & ~entries["mode"]].copy()
    if labels:
        e["w"] = [labels.get((c, s, r), meaning.get(k, 0.0)) for c, s, r, k in
                  zip(e["cluster_id"], e["site_id"], e["reading_id"], e["cls"])]
    else:
        e["w"] = e["cls"].map(meaning).fillna(0.0)
    # an entry counts for its narrator where it was an opportunity (a change there could be seen)
    key = set(zip(opps["cluster_id"], opps["node"]))
    e = e[[(c, n) in key for c, n in zip(e["cluster_id"], e["node"])]]
    cnt = e.groupby("narrator")["w"].sum()
    g = opps.groupby("narrator").agg(opps=("node", "size"), desc=("n_desc", "mean"), book=("book_share", "mean"),
                                     words=("words", "mean")).reset_index()
    g = g[g["narrator"] > 0]
    g["count"] = g["narrator"].map(cnt).fillna(0.0)
    g["tabaka"] = g["narrator"].map(tabaka)
    band = np.zeros(len(g), int)
    for k, (a, b) in enumerate(BANDS):
        band[(g["tabaka"].fillna(0) >= a).to_numpy() & (g["tabaka"].fillna(0) <= b).to_numpy()] = k
    g["band"] = band
    cols = [np.ones(len(g))]
    for k in range(1, len(BANDS)):
        cols.append((band == k).astype(float))
    cols += [np.log(np.maximum(g["desc"].to_numpy(), 1.0)), g["book"].to_numpy()]
    X = np.column_stack(cols)
    keep = X.std(axis=0) > 0
    keep[0] = True
    X = X[:, keep]
    y = g["count"].to_numpy()
    _, mu = poisson_irls(y, X, np.log(g["opps"].to_numpy().astype(float)))
    g["expected"] = mu
    a, r = eb_gamma(y, mu)
    g["rate"] = r
    g["eb_shape"] = a
    g["ranked"] = g["opps"] >= min_opps
    return g.sort_values("narrator").reset_index(drop=True)


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra = pd.Series(a).rank().to_numpy()
    rb = pd.Series(b).rank().to_numpy()
    if ra.std() == 0 or rb.std() == 0:
        return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


# ---------------------------------------------------------------- companions (§3.6)

def lines(pairs: pd.DataFrame, m6: float) -> pd.DataFrame:
    """Nesting at m6 and the independent companion lines of each cluster (components of the nesting graph)."""
    if not len(pairs):
        return pd.DataFrame(columns=["cluster_id", "report_id", "line"])
    nest = pairs[pairs["D"] >= m6]
    rows = []
    for cid, g in pairs.groupby("cluster_id", sort=True):
        reps = sorted(set(g["A"]) | set(g["B"]))
        parent = {r: r for r in reps}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b in zip(nest.loc[nest["cluster_id"] == cid, "A"], nest.loc[nest["cluster_id"] == cid, "B"]):
            parent[find(a)] = find(b)
        comp = defaultdict(list)
        for r in reps:
            comp[find(r)].append(r)
        for k, (root, members) in enumerate(sorted(comp.items(), key=lambda kv: min(kv[1]))):
            for r in members:
                rows.append({"cluster_id": cid, "report_id": r, "line": k, "lines": len(comp)})
    return pd.DataFrame(rows)
