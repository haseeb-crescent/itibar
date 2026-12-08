"""Q7 (the brief's step 5; reports/wording2_predictions.md §9; DECISIONS D183): do the narrators known for keeping the
exact wording vary less, and change the meaning less, than their peers?

The lists are lists/q7.yaml (`wording`: narrators the sources call careful of the wording, who would not change a
letter or held to the wording; `meaning`: narrators the sources say transmitted by the meaning), each attribution
quoted with its source, committed with the plan before any chain-aware run.

On one run's tables (the held-out half's in the scored run), with round 2's credit rule (`itibar.wording2.credit`),
per narrator with MIN_OPPS opportunities or more (in shares):
(a) new variation per opportunity: accepted entries, each weighing 1, as the model's shrunken rate (generation band,
    descendants, book share);
(b) the same for entries whose alternation is stock (recurrence STOCK_GROUPS or more, `itibar.wording2.measure`) and
    for the others;
(c) the meaning-changing share: the mean meaning weight of his entries (round 1's weights, labels where they exist).
His peers are the narrators on neither list with MIN_OPPS opportunities in his tabaqa and, where his region is known,
his region (if there are none, his tabaqa alone); his comparator is their mean. For each list, R = the sum of his
rate over the sum of his peers' mean, and dm = the mean of his meaning share less his peers'; 95% intervals by
resampling the list's narrators (seed stats.SEED, stats.BOOT resamples).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import yaml

from itibar import paths
from itibar.network_stats import NAN, Est, both
from itibar.wording import stats
from itibar.wording2 import credit
from itibar.wording2 import measure as M

LISTS = paths.ROOT / "lists" / "q7.yaml"
MIN_OPPS = 5            # opportunities (in shares) for a narrator to be measured
MIN_LISTED = 5          # measured listed narrators per list, else `too few`
RATIO, SHARE = 0.10, 0.05


def lists(path=LISTS) -> dict[str, list[dict]]:
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {k: list(d.get(k) or []) for k in ("wording", "meaning")}


def listed_ids(path=LISTS, with_opinion: bool = False) -> dict[str, set[int]]:
    """The two lists' rawi ids; `with_opinion`: the narrators with opinions only join their side (a variant)."""
    out = {k: {int(x["rawi_id"]) for x in v if x.get("rawi_id") is not None} for k, v in lists(path).items()}
    if with_opinion:
        d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        oo = (d.get("excluded") or {}).get("opinion_only") or {}
        for k in out:
            out[k] |= {int(x["rawi_id"]) for x in oo.get(k) or [] if x.get("rawi_id") is not None}
    return out


def stock_flags(entries: pd.DataFrame, telling: pd.DataFrame, groups: int = M.STOCK_GROUPS) -> np.ndarray:
    rec = dict(zip(zip(telling["site_id"], telling["reading_id"].astype(int)), telling["recurrence"]))
    return np.asarray([float(rec.get((s, int(r)), 1) >= groups) for s, r in zip(entries["site_id"],
                                                                                entries["reading_id"])])


def narrator_table(entries: pd.DataFrame, opps: pd.DataFrame, tabaka: dict, meaning: dict, labels: dict | None,
                   telling: pd.DataFrame, groups: int = M.STOCK_GROUPS, rule: str = "strand") -> pd.DataFrame:
    """Per narrator: opportunities, the rate of every entry (a), of stock and telling entries (b), and the meaning
    share (c). `rule`: round 2's strand credit (D181), or round 1's (`round1`: the entry narrator alone, where his node
    is an opportunity; `itibar.wording.stats.fidelity`), a robustness variant (§12)."""
    e = entries.copy()
    e["one"] = 1.0
    e["stock"] = stock_flags(e, telling, groups) if len(e) else []
    e["telling"] = 1.0 - e["stock"]
    ones = {k: 1.0 for k in set(e["cls"])} if len(e) else {}
    out = None
    for name, col in (("rate", "one"), ("rate_stock", "stock"), ("rate_telling", "telling")):
        if rule == "round1":
            f = stats.fidelity(e[e[col] > 0], opps, tabaka, ones, MIN_OPPS)
        else:
            f = credit.fidelity(e, opps, tabaka, meaning, MIN_OPPS, labels, weight_col=col)
        f = f[["narrator", "opps", "count", "expected", "rate", "tabaka"]].rename(
            columns={"count": f"count_{name}", "expected": f"expected_{name}", "rate": name})
        out = f if out is None else out.merge(f.drop(columns=["opps", "tabaka"]), on="narrator", how="left")
    if rule == "round1":
        x = e[(e["placed"] == "entry") & ~e["mode"].astype(bool)] if len(e) else e
        key = set(zip(opps["cluster_id"], opps["node"]))
        x = x[[(c, n) in key for c, n in zip(x["cluster_id"], x["node"])]] if len(x) else x
        w = [labels.get((c, s_, r), meaning.get(k, 0.0)) if labels else meaning.get(k, 0.0)
             for c, s_, r, k in zip(x["cluster_id"], x["site_id"], x["reading_id"], x["cls"])]
        g = pd.Series(w, index=x.index, dtype=float).groupby(x["narrator"]).mean() if len(x) else pd.Series(dtype=float)
        out["meaning_share"] = out["narrator"].map(g)
    else:
        es = credit.entry_shares(entries, opps, meaning, labels)
        if len(es):
            g = (es["share"] * es["w"]).groupby(es["narrator"]).sum() / es["share"].groupby(es["narrator"]).sum()
            out["meaning_share"] = out["narrator"].map(g)
        else:
            out["meaning_share"] = np.nan
    out["measured"] = out["opps"] >= MIN_OPPS
    return out


def peers(t: pd.DataFrame, listed: set[int], region: dict) -> dict[int, list[int]]:
    """Each measured narrator's peers: measured, on neither list, his tabaqa and (where known) his region; his tabaqa
    alone where that leaves none."""
    m = t[t["measured"]]
    pool = m[~m["narrator"].isin(listed)]
    by_tab: dict = {k: list(s["narrator"].astype(int)) for k, s in pool.groupby("tabaka")}
    reg = {int(x): region.get(int(x)) for x in pool["narrator"]}
    out = {}
    for x, tb in zip(m["narrator"].astype(int), m["tabaka"]):
        cands = [y for y in by_tab.get(tb, []) if y != x]
        r = region.get(x)
        same = [y for y in cands if r and reg.get(y) == r]
        out[x] = same or cands
    return out


def _boot(values: np.ndarray, f, seed_n: int) -> Est:
    n = len(values)
    if n < 2:
        return Est(f(values) if n else np.nan, np.nan, np.nan, n)
    rng = np.random.default_rng([stats.SEED, seed_n, n])
    reps = np.asarray([f(values[i]) for i in rng.integers(0, n, (stats.BOOT, n))])
    reps = reps[np.isfinite(reps)]
    if not len(reps):
        return Est(f(values), np.nan, np.nan, n)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return Est(float(f(values)), float(lo), float(hi), n)


def list_rows(t: pd.DataFrame, ids: set[int], pe: dict[int, list[int]], col: str = "rate") -> np.ndarray:
    """(his value, his peers' mean) for every measured listed narrator with peers."""
    v = dict(zip(t["narrator"].astype(int), t[col]))
    rows = []
    for x in sorted(ids):
        if x not in pe or not pe[x]:
            continue
        own = v.get(x, np.nan)
        pm = np.nanmean([v.get(y, np.nan) for y in pe[x]]) if pe[x] else np.nan
        if np.isfinite(own) and np.isfinite(pm):
            rows.append((own, pm))
    return np.asarray(rows, float).reshape(-1, 2)


def ratio(rows: np.ndarray, k: int) -> Est:
    return _boot(rows, lambda r: r[:, 0].sum() / r[:, 1].sum() if len(r) and r[:, 1].sum() > 0 else np.nan, k)


def mean_diff(rows: np.ndarray, k: int) -> Est:
    return _boot(rows, lambda r: float(np.mean(r[:, 0] - r[:, 1])) if len(r) else np.nan, k)


def ratio_of(a: np.ndarray, b: np.ndarray) -> Est:
    """R(wording) / R(meaning), the two lists resampled independently."""
    if len(a) < 2 or len(b) < 2:
        return Est(np.nan, np.nan, np.nan, min(len(a), len(b)))
    rng = np.random.default_rng([stats.SEED, 77, len(a), len(b)])

    def R(r):
        return r[:, 0].sum() / r[:, 1].sum()
    reps = np.asarray([R(a[rng.integers(0, len(a), len(a))]) / R(b[rng.integers(0, len(b), len(b))])
                       for _ in range(stats.BOOT)])
    reps = reps[np.isfinite(reps)]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return Est(float(R(a) / R(b)), float(lo), float(hi), min(len(a), len(b)))


def ed(e: Est) -> dict:
    return {"point": e.point, "lo": e.lo, "hi": e.hi, "n": int(e.n)}


def score(t: pd.DataFrame, region: dict, path=LISTS, with_opinion: bool = False) -> dict:
    """Q7's estimates and its predictions (C, S, R), from a narrator table (`narrator_table`)."""
    ids = listed_ids(path, with_opinion)
    listed = set().union(*ids.values())
    pe = peers(t, listed, region)
    est, rows_of, R, dm = {}, {}, {}, {}
    for k, name in enumerate(("wording", "meaning")):
        s = ids[name]
        rows_of[name] = list_rows(t, s, pe, "rate")
        R[name] = ratio(rows_of[name], 10 * k + 1)
        dm[name] = mean_diff(list_rows(t, s, pe, "meaning_share"), 10 * k + 4)
        est[name] = {"listed": len(s), "measured": int(t[t["measured"]]["narrator"].isin(s).sum()),
                     "with_peers": int(len(rows_of[name])), "R": ed(R[name]),
                     "R_stock": ed(ratio(list_rows(t, s, pe, "rate_stock"), 10 * k + 2)),
                     "R_telling": ed(ratio(list_rows(t, s, pe, "rate_telling"), 10 * k + 3)),
                     "dm": ed(dm[name]),
                     "peers_median": float(np.median([len(pe[x]) for x in s if x in pe])) if any(
                         x in pe for x in s) else np.nan}
    Rw, Rm, dmw = R["wording"], R["meaning"], dm["wording"]
    wm = ratio_of(rows_of["wording"], rows_of["meaning"])
    est["wording_over_meaning"] = ed(wm)
    nw, nm = est["wording"]["with_peers"], est["meaning"]["with_peers"]

    def pr(account, claim, tri, n):
        few = n < MIN_LISTED
        return {"question": "Q7", "part": "", "account": account, "claim": claim, "value": tri, "n": int(n),
                "score": "too few" if few else {True: "met", False: "not met", None: "unclear"}[tri]}
    preds = [
        pr("C", "wording men: R materially below 1 (at most 0.90, interval below 1) and the meaning-changing share "
           "materially lower (at most -5 points, interval below 0)", both(Rw.lower(RATIO, 1.0), dmw.lower(SHARE)),
           min(nw, dmw.n)),
        pr("S", "no relation: R with no material difference from 1 for both lists (interval inside 0.90-1.10)",
           both(Rw.same(RATIO, 1.0), Rm.same(RATIO, 1.0)), min(nw, nm)),
        {"question": "Q7", "part": "", "account": "R", "claim": "none", "value": None, "n": 0, "score": "none"},
    ]
    return {"estimates": est, "predictions": preds}


def per_narrator(t: pd.DataFrame, region: dict, names: dict, path=LISTS) -> pd.DataFrame:
    """The listed narrators' own rows, for the report: rates, peers and their means."""
    ids = listed_ids(path)
    listed = set().union(*ids.values())
    pe = peers(t, listed, region)
    v = t.set_index("narrator")
    rows = []
    for lst, s in sorted(ids.items()):
        for x in sorted(s):
            r = v.loc[x] if x in v.index else None
            ps = pe.get(x, [])
            rows.append({"list": lst, "narrator": x, "name": names.get(x, ""),
                         "opps": float(r["opps"]) if r is not None else 0.0,
                         "measured": bool(r["measured"]) if r is not None else False,
                         "rate": float(r["rate"]) if r is not None else np.nan,
                         "rate_stock": float(r["rate_stock"]) if r is not None else np.nan,
                         "rate_telling": float(r["rate_telling"]) if r is not None else np.nan,
                         "meaning_share": float(r["meaning_share"]) if r is not None else np.nan,
                         "peers": len(ps),
                         "peer_rate": float(v.loc[ps, "rate"].mean()) if ps else np.nan,
                         "peer_meaning_share": float(v.loc[ps, "meaning_share"].mean()) if ps else np.nan})
    return pd.DataFrame(rows)


__all__ = ["lists", "listed_ids", "narrator_table", "peers", "score", "per_narrator", "NAN"]
