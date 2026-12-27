"""Men the critics called invented, put to the names test: does a made-up name give away when it was made?

labels/traces/invented_men.csv holds them, each with the page that says so. Three kinds: *invented* by a forger, a *slip*
of the pen that made a man out of a miscopied name, and *long_lived* frauds, whose names are their own but who claimed to
be centuries old. labels/traces/sayf_men.csv holds the early Muslims that al-ʿAskarī said Sayf b. ʿUmar made up: a claim to
be tested, not known inventions."""

from __future__ import annotations

import numpy as np
import pandas as pd

from itibar import paths
from itibar.traces import base, names, people

LABELS = paths.ROOT / "labels" / "traces"
SAYF_YEAR, FIRST = 180, 48


def frame(name: list[str]) -> pd.DataFrame:
    p = [people.parts(n) for n in name]
    return pd.DataFrame({f: [x[i] if len(x) > i else None for x in p] for i, f in enumerate(names.FIELDS)})


def men() -> pd.DataFrame:
    return pd.read_csv(LABELS / "invented_men.csv")


def judged(pools: names.Pools) -> pd.DataFrame:
    """Each man with how many times likelier his names are in the year he was made up than in the year claimed. Where the
    dictionaries do not date the making, nothing is computed."""
    d = men()
    L = pools.loglik(frame(d["name"].tolist()))
    ok = d["claimed_year"].notna() & d["made_year"].notna()
    d["times"] = np.where(ok, np.exp(names.at(L, d["made_year"].fillna(48)) - names.at(L, d["claimed_year"].fillna(48))), np.nan)
    d["apart"] = d["made_year"] - d["claimed_year"]
    return d


def few(d: pd.DataFrame, L_known: np.ndarray, known: pd.DataFrame, seed: int = 1, draws: int = 1000) -> dict:
    """N6: how many of these men have names likelier in the time of the making than in the time claimed, where the two are
    60 years apart or more. Beside it, the same for known men of the claimed times, and for known men who really died about
    the time of the making: what the test would show of a man named after the fashion of the forger's own day."""
    rng = np.random.default_rng(seed)
    out, year = {}, known["year"].to_numpy(float)
    for s in ("invented", "long_lived", "both"):
        x = d[d["set"].eq(s) if s != "both" else d["set"].isin(["invented", "long_lived"])]
        x = x[(x["apart"] >= 60) & x["times"].notna()]
        hit = (x["times"] > 1).to_numpy()

        def like(of):
            v = []
            for _ in range(draws):
                w = [rng.choice(np.flatnonzero(np.abs(year - min(c, 360)) <= 15)) for c in x[of]]
                v.append((names.at(L_known[w], x["made_year"]) > names.at(L_known[w], x["claimed_year"])).mean())
            return base.interval(float(np.mean(v)), v)
        honest = like("claimed_year")
        boot = [hit[rng.integers(0, len(hit), len(hit))].mean() - honest["value"] for _ in range(draws)]
        out[s] = {"men": len(x), "later": int(hit.sum()), "share": round(float(hit.mean()), 4), "honest_men": honest,
                  "men_of_that_time": like("made_year"), "excess": base.interval(float(hit.mean() - honest["value"]), boot)}
    return out


def sayf(pools: names.Pools, L_known: np.ndarray, known: pd.DataFrame, seed: int = 1, draws: int = 400) -> dict:
    """The men al-ʿAskarī says Sayf (d. about 180) invented: do their names look like the first generation or like Sayf's
    own time? Beside them, as many real companions, and as many real men who died about 180."""
    rng = np.random.default_rng(seed)
    d = pd.read_csv(LABELS / "sayf_men.csv")
    f = frame(d["name"].tolist())
    f = f[f["own"].notna() | f["father"].notna()]
    L = pools.loglik(f)
    year, first = known["year"].to_numpy(float), known["rank_no"].eq(1).to_numpy()

    def times(M):
        return np.exp(np.clip(names.at(M, SAYF_YEAR) - names.at(M, FIRST), -names.CAP, names.CAP))

    def spread(rows):
        return [names.share(times(L_known[rng.choice(rows, len(f))])) for _ in range(draws)]
    own = times(L)
    boot = [names.share(rng.choice(own, len(own))) for _ in range(draws)]
    real, his = spread(np.flatnonzero(first)), spread(np.flatnonzero(np.abs(year - SAYF_YEAR) <= 12))
    never = [float((~f["own"].isin(pools.t["own"][0])).mean())]
    rare = [float((~known["own"].iloc[r].isin(pools.t["own"][0])).mean()) for r in
            (np.flatnonzero(first), np.flatnonzero(np.abs(year - SAYF_YEAR) <= 12))]
    return {"men": len(f), "share_from_his_time": base.interval(names.share(own), boot),
            "companions": base.interval(float(np.mean(real)), real), "men_of_his_time": base.interval(float(np.mean(his)), his),
            "muhammad_ahmad": int(f["own"].isin(["محمد", "أحمد"]).sum()),
            "rare_first_name": {"sayf": round(never[0], 4), "companions": round(rare[0], 4), "his_time": round(rare[1], 4)}}


def run(S) -> dict:
    """Not split into halves: there are too few. `S` is the seen sample, whose known men are judged by pools without them."""
    k = S.men[S.known]
    has = k["year"].notna().to_numpy()
    L, k = S.L["all"][S.known][has], k[has]
    d = judged(S.pools)
    base.save("seen", "invented_men", d)
    r = {"few": few(d, L, k), "sayf": sayf(S.pools, L, k),
         "listed": {s: int((d["set"] == s).sum()) for s in ("invented", "slip", "long_lived")}}
    base.write("seen", "invented", r)
    return r
