"""The steady printer. An inventor who works at a steady rate hides from any forecast, because the old books already hold his
work. But nobody else can find what he made up. So: of the sayings that one compiler alone had by a given year, how many does
a later compiler find by a road that shares nobody with the first, except the companion? And do the ones never found again
hang on the same few men?"""

from __future__ import annotations

import numpy as np
import pandas as pd

from itibar.traces import base
from itibar.traces.sayings import BANDS, Record, cfg


def table(r: Record, at: float, window: float | None = None) -> pd.DataFrame:
    """One row per lone saying: its compiler, its best chain's group, its men, and whether it was found again at all and by
    another road. Compilers count as new when they have no book up to `at`."""
    window = window or cfg()["lone"]["window"]
    e = r.e
    past = e[e["year"] <= at]
    n = past.groupby("saying")["compiler"].nunique()
    lone = past[past["saying"].isin(n.index[n == 1])]
    known = set(past["compiler"])
    nx = e[(e["year"] > at) & (e["year"] <= at + window) & ~e["compiler"].isin(known) & e["saying"].isin(set(lone["saying"]))]
    rank = {b: i for i, b in enumerate(BANDS)}
    rows, first = [], {}
    for q, g in lone.groupby("saying", sort=True):
        best = min(g["band"], key=rank.get)
        ch = [r.men.get(s, ()) for s in g["sanad_id"]]
        men = set().union(*map(set, ch)) - base.NOBODY
        top = {c[-1] for c in ch if c}
        first[q] = men - top
        rows.append((q, g["compiler"].iloc[0], g["theme"].iloc[0], best, tuple(sorted(men - top))))
    again, road = set(nx["saying"]), set()
    for s, c, q in zip(nx["sanad_id"], nx["compiler"], nx["saying"]):
        if q not in road and not (set(r.men.get(s, ())) | {c}) & first[q]:
            road.add(q)
    d = pd.DataFrame(rows, columns=["saying", "compiler", "theme", "band", "men"])
    d["again"], d["found"] = d["saying"].isin(again), d["saying"].isin(road)
    return d


def _boot(d: pd.DataFrame, draws: int, seed: int = 1):
    """Sums per compiler and group, for drawing compilers again."""
    g = d.groupby(["compiler", "band"])["found"].agg(["sum", "size"]).unstack(fill_value=0)
    k = {b: (g["sum"][b].to_numpy(float), g["size"][b].to_numpy(float)) for b in g["sum"].columns}
    rng = np.random.default_rng(seed)
    w = rng.multinomial(len(g), np.full(len(g), 1 / len(g)), size=draws)
    return {b: (w @ a, w @ n) for b, (a, n) in k.items()}


def rates(d: pd.DataFrame, draws: int = 2000) -> dict:
    b = _boot(d, draws)
    out = {}
    for k in BANDS:
        x = d[d["band"] == k]
        if len(x) and k in b:
            with np.errstate(invalid="ignore", divide="ignore"):
                out[k] = {"lone": len(x), "again": round(float(x["again"].mean()), 4),
                          "found": base.interval(float(x["found"].mean()), b[k][0] / b[k][1])}
    if {"trusted", "weak", "rejected"} <= set(b):
        with np.errstate(invalid="ignore", divide="ignore"):
            q = ((b["weak"][0] + b["rejected"][0]) / (b["weak"][1] + b["rejected"][1])) / (b["trusted"][0] / b["trusted"][1])
        two = d[d["band"].isin(["weak", "rejected"])]["found"].mean()
        v = float(two / d[d["band"] == "trusted"]["found"].mean())
        out["ratio"] = base.interval(v, q)
        # invented sayings are never found by another road, so a share s of them brings the ratio down by s
        se = float(np.nanstd(np.log(q[q > 0])))
        out["least_noticed"] = round(1 - float(np.exp(-(1.96 + 1.28) * se)), 3)
    same = same_shelf(d)
    if same is not None:
        out["ratio_same_compiler"] = same
    return out


def same_shelf(d: pd.DataFrame, draws: int = 2000) -> dict | None:
    """The ratio again inside each compiler's own lone sayings, so that a compiler who gathers odd reports is only compared
    with himself: found among weak and rejected, against what his own trusted ones would give (Mantel and Haenszel)."""
    x = d[d["band"].isin(["trusted", "weak", "rejected"])].assign(t=lambda y: y["band"] == "trusted")
    g = x.groupby(["compiler", "t"])["found"].agg(["sum", "size"]).unstack(fill_value=0)
    if g["sum"].shape[1] < 2:
        return None
    a, n1 = g["sum"][False].to_numpy(float), g["size"][False].to_numpy(float)
    b, n0 = g["sum"][True].to_numpy(float), g["size"][True].to_numpy(float)
    ok = (n1 > 0) & (n0 > 0)
    N = np.where(ok, n1 + n0, 1)
    top, low = np.where(ok, a * n0 / N, 0), np.where(ok, b * n1 / N, 0)
    if not low.sum():
        return None
    w = np.random.default_rng(1).multinomial(len(g), np.full(len(g), 1 / len(g)), size=draws)
    with np.errstate(invalid="ignore", divide="ignore"):
        return base.interval(float(top.sum() / low.sum()), (w @ top) / (w @ low))


# --- the men they hang on ---

def expected(d: pd.DataFrame) -> np.ndarray:
    """The chance that a lone saying is found again, from others like it: the same compiler and the same kind of chain, drawn
    towards the compiler's own rate, and that towards everyone's."""
    kind = d["band"].map({"trusted": 0, "accepted": 0, "weak": 1, "broken": 1, "rejected": 2})
    y, p0 = d["found"].astype(float), float(d["found"].mean())
    c = y.groupby(d["compiler"])
    pc = (c.transform("sum") + 20 * p0) / (c.transform("size") + 20)
    k = y.groupby([d["compiler"], kind])
    return ((k.transform("sum") + 10 * pc) / (k.transform("size") + 10)).to_numpy()


class Men:
    """Which man stands in which lone saying."""

    def __init__(self, d: pd.DataFrame, least: int | None = None):
        least = least or cfg()["lone"]["man_has"]
        s = np.repeat(np.arange(len(d)), d["men"].map(len))
        m = np.concatenate([np.array(x, dtype=np.int64) for x in d["men"] if x]) if len(s) else np.array([], np.int64)
        ids, n = np.unique(m, return_counts=True)
        keep = np.isin(m, ids[n >= least])
        self.s, m = s[keep], m[keep]
        self.ids, self.m = np.unique(m, return_inverse=True)
        self.n = np.bincount(self.m, minlength=len(self.ids))
        self.size, self.p = len(d), expected(d)
        self.mean = np.bincount(self.m, self.p[self.s], len(self.ids)) / self.n

    def flagged(self, found: np.ndarray) -> np.ndarray:
        """Men whose lone sayings are found again at half the rate of others like them or less, and so seldom that chance
        gives it once in a hundred."""
        from scipy.stats import binom
        k = np.bincount(self.m, found[self.s], len(self.ids))
        return (binom.cdf(k, self.n, self.mean) <= cfg()["lone"]["line"]) & (k <= self.n * self.mean / 2)

    def held(self, flag: np.ndarray) -> float:
        """The share of all lone sayings that stand on a flagged man."""
        return len(np.unique(self.s[flag[self.m]])) / self.size


def hang(d: pd.DataFrame, draws: int = 500, seed: int = 3) -> dict:
    """L2, with what a steady inventor of a given size would show: men picked at random until they hold the given share of
    the lone sayings, and none of theirs ever found again."""
    x, rng = Men(d), np.random.default_rng(seed)
    y = d["found"].to_numpy(float)
    f = x.flagged(y)
    real = x.held(f)
    chance = np.array([x.held(x.flagged((rng.random(len(d)) < x.p).astype(float))) for _ in range(draws)])
    out = {"lone": len(d), "men": len(x.ids), "flagged": [int(i) for i in x.ids[f]], "held": round(real, 4),
           "by_chance": round(float(chance.mean()), 4), "above_chance": base.interval(real - chance.mean(), real - chance),
           "planted": []}
    line = float(np.quantile(chance, .975))
    for s in (.02, .05, .1, .2, .3):
        got = []
        for _ in range(60):
            z = (rng.random(len(d)) < x.p).astype(float)
            pick, inv = np.zeros(len(x.ids), bool), np.zeros(len(d), bool)
            for i in rng.permutation(len(x.ids)):
                if inv.mean() >= s:
                    break
                if x.n[i] <= s * len(d):
                    pick[i] = True
                    inv[x.s[x.m == i]] = True
            z[inv] = 0
            got.append(x.held(x.flagged(z)))
        out["planted"].append({"share": s, "seen": round(float(np.mean(got)), 4), "caught": round(float(np.mean(np.array(got) > line)), 3)})
    return out


def run(r: Record) -> dict:
    out = {}
    for at in cfg()["lone"]["after"]:
        d = table(r, at)
        out[str(at)] = {"rates": rates(d), "men": hang(d)}
    return out
