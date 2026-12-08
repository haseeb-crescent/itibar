"""Round 2's credit rule (the brief's step 4; DECISIONS D181).

Round 1 credited a change that enters on a single strand to the narrator at its lower end, where the line branches
(`itibar.wording.stats.fidelity`), and counted opportunities only where a narrator's line had a sibling. Branching
narrators are prolific and mostly trusted, so the comparison leaned against the critics' account. Here a change that
enters on a strand is credited to every narrator on the strand in equal shares, and opportunities are counted on the
same footing: an opportunity is a strand (from a node whose teacher has another student line, down through narrators
with one student each, to where it branches), and each of its narrators holds 1/k of it.

The rest is round 1's model: per narrator, the meaning-weighted count of entries against the opportunities as
exposure, Poisson regression on generation band, log descendant versions and the share of opportunities below the
book-passage point, and gamma-Poisson empirical Bayes shrinkage.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from itibar.wording import stats


def _key(p) -> str:
    return "/".join(map(str, p))


def entry_shares(entries: pd.DataFrame, opps: pd.DataFrame, meaning: dict, labels: dict | None = None,
                 weight_col: str | None = None) -> pd.DataFrame:
    """One row per (entry, narrator on its strand): the narrator's share of the entry's meaning weight. An entry
    counts where its strand is an opportunity (its top node is one). `weight_col`: a column of `entries` that
    replaces the meaning weight (1 for counting changes of every kind)."""
    e = entries[(entries["placed"] == "entry") & ~entries["mode"]].copy()
    if not len(e):
        return pd.DataFrame(columns=["cluster_id", "narrator", "share", "w"])
    if weight_col is not None:
        e["w"] = e[weight_col].astype(float)
    elif labels:
        e["w"] = [labels.get((c, s, r), meaning.get(k, 0.0)) for c, s, r, k in
                  zip(e["cluster_id"], e["site_id"], e["reading_id"], e["cls"])]
    else:
        e["w"] = e["cls"].map(meaning).fillna(0.0)
    opp_top = set(zip(opps["cluster_id"], opps["node"]))
    rows = []
    for cid, node, strand, w, i in zip(e["cluster_id"], e["node"], e["strand"], e["w"], e.index):
        p = tuple(int(x) for x in node.split("/"))
        st = [int(x) for x in (strand if strand is not None else [])]
        top = p[:len(p) - len(st)]
        if (cid, _key(top)) not in opp_top:
            continue
        seg = [p[-1]] + st
        for x in seg:
            rows.append((cid, int(x), 1.0 / len(seg), float(w), i))
    return pd.DataFrame(rows, columns=["cluster_id", "narrator", "share", "w", "entry"])


def opp_shares(opps: pd.DataFrame) -> pd.DataFrame:
    """One row per (opportunity, narrator on its strand) with his share 1/k and the opportunity's covariates."""
    rows = []
    for r in opps.itertuples(index=False):
        st = [int(x) for x in (r.strand if getattr(r, "strand", None) is not None else [])]
        seg = [int(r.narrator)] + st
        for x in seg:
            rows.append((r.cluster_id, r.node, x, 1.0 / len(seg), r.n_desc, r.book_share, r.words))
    return pd.DataFrame(rows, columns=["cluster_id", "node", "narrator", "share", "n_desc", "book_share", "words"])


def fidelity(entries: pd.DataFrame, opps: pd.DataFrame, tabaka: dict, meaning: dict, min_opps: int = 5,
             labels: dict | None = None, weight_col: str | None = None) -> pd.DataFrame:
    """Per narrator: opportunities (the sum of his shares), the share-weighted entry count, the model's expected count
    and the shrunken rate; `ranked` where he holds min_opps opportunities or more (in shares)."""
    if not len(opps):
        return pd.DataFrame()
    es = entry_shares(entries, opps, meaning, labels, weight_col)
    os_ = opp_shares(opps)
    os_ = os_[os_["narrator"] > 0]
    cnt = (es["share"] * es["w"]).groupby(es["narrator"]).sum() if len(es) else pd.Series(dtype=float)
    os_["ld"] = np.log(np.maximum(os_["n_desc"].astype(float), 1.0)) * os_["share"]
    os_["bk"] = os_["book_share"] * os_["share"]
    os_["wd"] = os_["words"] * os_["share"]
    g = os_.groupby("narrator").agg(opps=("share", "sum"), ld=("ld", "sum"), bk=("bk", "sum"), wd=("wd", "sum"),
                                    strands=("node", "size")).reset_index()
    g["desc"] = np.exp(g["ld"] / g["opps"])
    g["book"] = g["bk"] / g["opps"]
    g["words"] = g["wd"] / g["opps"]
    g = g.drop(columns=["ld", "bk", "wd"])
    g["count"] = g["narrator"].map(cnt).fillna(0.0)
    g["tabaka"] = g["narrator"].map(tabaka)
    band = np.zeros(len(g), int)
    for k, (a, b) in enumerate(stats.BANDS):
        band[(g["tabaka"].fillna(0) >= a).to_numpy() & (g["tabaka"].fillna(0) <= b).to_numpy()] = k
    g["band"] = band
    cols = [np.ones(len(g))] + [(band == k).astype(float) for k in range(1, len(stats.BANDS))]
    cols += [np.log(np.maximum(g["desc"].to_numpy(), 1.0)), g["book"].to_numpy()]
    X = np.column_stack(cols)
    keep = X.std(axis=0) > 0
    keep[0] = True
    X = X[:, keep]
    y = g["count"].to_numpy()
    _, mu = stats.poisson_irls(y, X, np.log(g["opps"].to_numpy().astype(float)))
    g["expected"] = mu
    a, r = stats.eb_gamma(y, mu)
    g["rate"] = r
    g["eb_shape"] = a
    g["ranked"] = g["opps"] >= min_opps
    return g.sort_values("narrator").reset_index(drop=True)


def strand_lengths(opps: pd.DataFrame) -> dict:
    n = opps["strand"].map(lambda s: 1 + len(s) if s is not None else 1)
    return {"opportunities": int(len(opps)), "mean_narrators": float(n.mean()) if len(n) else np.nan,
            "share_single": float((n == 1).mean()) if len(n) else np.nan}


def by_narrator(df: pd.DataFrame) -> dict:
    out = defaultdict(float)
    for x, s in zip(df["narrator"], df["share"]):
        out[int(x)] += float(s)
    return dict(out)
