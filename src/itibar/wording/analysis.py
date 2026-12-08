"""The scores of 3b (reports/wording_predictions.md §4-§5, §8): every prediction of Q1-Q6 against accounts S, R and C,
from one run's tables (`itibar.wording.run`), the worlds' anchors and posterior (`itibar.wording.worlds`) and the
network's tables (common links, dives, late companions, first-written dates).

Claims are three-valued as in `network_stats` (True, False, None = unclear); a prediction is `met` when every part
is True, `not met` when any part is False, `unclear` otherwise, and `too few` under the plan's floors. Intervals are
95% percentile bootstraps over reports (over narrators in Q4, over companion pairs in Q6) with the plan's seed.
Where the posterior predictive check has not passed, every comparison with worlds is unclear (§4).

    python -m itibar.wording.analysis                 -> out/wording/scores.json
    python -m itibar.wording.analysis --robustness    -> out/wording/robustness.json (§9)
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import paths
from itibar.network_stats import NAN, Est, both, neg
from itibar.wording import core, stats, worlds

OUT = paths.OUT_DIR / "wording"
SHARE, RATIO, RHO, YEARS = 0.05, 0.10, 0.10, 25.0
MIN_REPORTS, MIN_NARRATORS, MIN_PAIRS = 100, 30, 100
BOOT, SEED = stats.BOOT, stats.SEED
GOLD = {"umar": 5913, "yahya": 8272, "abu_malik": 3248, "abu_hurayra": 4396, "ibn_masud": 5079, "zuhayr": 3044}


# ---------------------------------------------------------------- inputs

@dataclass
class Ctx:
    """One run's tables with the attributes the scores need."""
    d: Path
    t: dict = field(default_factory=dict)
    lv: dict = field(default_factory=dict)
    rawi: pd.DataFrame | None = None
    honesty: set = field(default_factory=set)
    precision: set = field(default_factory=set)
    first: dict = field(default_factory=dict)          # sanad_id -> first-written year
    route: dict = field(default_factory=dict)          # sanad_id -> routes.kind (unit K)
    join: dict = field(default_factory=dict)           # sanad_id -> joins.cls (unit G)
    law: dict = field(default_factory=dict)            # group_id -> law
    book: dict = field(default_factory=dict)           # version_id -> book_id
    post: dict | None = None
    trusted_max: int = 3
    strict: bool = False

    @property
    def ppc_passed(self) -> bool:
        return bool(self.post and self.post.get("ppc", {}).get("passed"))

    def anchor(self, kind: str, summary: str, what: str = "mean") -> float:
        try:
            return float(self.post["anchors"][kind][summary][what])
        except (TypeError, KeyError):
            return np.nan


def load(run_dir: Path = OUT, trusted_max: int = 3, strict: bool = False, shared: dict | None = None) -> Ctx:
    c = Ctx(d=Path(run_dir), trusted_max=trusted_max, strict=strict)
    for k in ("nodes", "reports", "versions", "entries", "narrators", "opps", "pairs", "lines"):
        p = c.d / f"{k}.parquet"
        c.t[k] = pd.read_parquet(p) if p.exists() else pd.DataFrame()
    if strict and len(c.t["reports"]):
        r = c.t["reports"]
        # the strict verified depth: every testable descendant declared (§3.2 variant)
        r["verified_depth"] = r["strict_depth"]
    sh = shared if shared is not None else shared_inputs()
    for k, v in sh.items():
        setattr(c, k, v)
    c.lv = worlds.levels(paths.PARQUET_DIR)
    return c


def shared_inputs() -> dict:
    """What every run's scores read besides its own tables (loaded once for the robustness pass)."""
    cfg = core.cfg()
    r = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=[
        "id", "rank_no", "rank", "tabaka", "death_year", "iqama", "is_stub", "has_ikhtilat"]).to_pandas()
    from itibar.network_stats import region_of
    r["region"] = [region_of(x) for x in r["iqama"]]
    rk = r["rank"].fillna("")
    honesty = set(r.loc[rk.map(lambda s: any(w in s for w in cfg["honesty_terms"])), "id"].astype(int))
    precision = set(r.loc[rk.map(lambda s: any(w in s for w in cfg["precision_terms"])) |
                          r["has_ikhtilat"].fillna(False).astype(bool), "id"].astype(int))
    nd = paths.OUT_DIR / "network"
    ch = pq.read_table(nd / "chains.parquet", columns=["sanad_id", "first_written"]).to_pandas().dropna()
    ro = pq.read_table(nd / "routes.parquet", columns=["unit", "sanad_id", "kind"]).to_pandas()
    ro = ro[ro["unit"] == "K"]
    jo = pq.read_table(nd / "joins.parquet", columns=["unit", "sanad_id", "cls"]).to_pandas()
    jo = jo[jo["unit"] == "G"]
    from itibar import data
    from itibar.network_stats import report_meta
    meta = report_meta(data.views())
    tx = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["version_id", "book_id"]).to_pandas()
    post_p = worlds.DIR / "posterior.json"
    return {"rawi": r.set_index("id"), "honesty": honesty, "precision": precision,
            "first": dict(zip(ch["sanad_id"].astype(int), ch["first_written"].astype(float))),
            "route": dict(zip(ro["sanad_id"].astype(int), ro["kind"])),
            "join": dict(zip(jo["sanad_id"].astype(int), jo["cls"])),
            "law": meta["law"].dropna().astype(bool).to_dict(),
            "book": dict(zip(tx["version_id"].astype(int), tx["book_id"].astype(int))),
            "post": json.loads(post_p.read_text(encoding="utf-8")) if post_p.exists() else None}


# ---------------------------------------------------------------- estimates

def _sums(unit, **cols) -> np.ndarray:
    d = pd.DataFrame({k: np.asarray(v, dtype=float) for k, v in cols.items()})
    return d.groupby(np.asarray(unit)).sum().to_numpy()


def share(flag, unit) -> Est:
    flag = np.asarray(flag, dtype=float)
    if not len(flag):
        return NAN
    return stats.boot(_sums(unit, a=flag, n=np.ones(len(flag))), lambda t: t[:, 0] / t[:, 1])


def diff(flag, unit, m1, m2) -> Est:
    """share(flag | m1) - share(flag | m2), bootstrapped over units; n = the smaller group's units."""
    flag, m1, m2 = (np.asarray(x, dtype=float) for x in (flag, m1, m2))
    keep = (m1 + m2) > 0
    if not keep.any():
        return NAN
    u = np.asarray(unit)[keep]
    n = min(len(set(u[m1[keep] > 0])), len(set(u[m2[keep] > 0])))
    s = _sums(u, a=flag[keep] * m1[keep], b=m1[keep], c=flag[keep] * m2[keep], d=m2[keep])
    return stats.boot(s, lambda t: t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3], n=n)


def ratio_of_rates(unit, num1, den1, num2, den2, n: int | None = None) -> Est:
    s = _sums(unit, a=num1, b=den1, c=num2, d=den2)
    return stats.boot(s, lambda t: (t[:, 0] / t[:, 1]) / (t[:, 2] / t[:, 3]), n=n)


def scale(e: Est, k: float) -> Est:
    if not np.isfinite(k) or k <= 0:
        return Est(np.nan, np.nan, np.nan, e.n)
    return Est(e.point * k, e.lo * k, e.hi * k, e.n)


def boot_median(values, unit) -> Est:
    """Median over observations, its interval from resampling the units (weights per unit)."""
    d = pd.DataFrame({"u": np.asarray(unit), "v": np.asarray(values, dtype=float)}).dropna()
    if not len(d):
        return NAN
    units = pd.unique(d["u"])
    code = pd.Series(np.arange(len(units)), index=units)[d["u"]].to_numpy()
    o = np.argsort(d["v"].to_numpy(), kind="stable")
    v, code = d["v"].to_numpy()[o], code[o]
    W = stats._weights(len(units)).astype(np.float32)[:, code]
    cw = np.cumsum(W, axis=1)
    idx = (cw >= cw[:, -1:] / 2).argmax(axis=1)
    lo, hi = np.percentile(v[idx], [2.5, 97.5])
    return Est(float(np.median(v)), float(lo), float(hi), len(units))


def boot_rho(x, y) -> Est:
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    if n < 3:
        return Est(np.nan, np.nan, np.nan, n)
    rng = np.random.default_rng([SEED, n])
    reps = np.asarray([stats.spearman(x[i], y[i]) for i in rng.integers(0, n, (BOOT, n))])
    reps = reps[np.isfinite(reps)]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return Est(stats.spearman(x, y), float(lo), float(hi), n)


def est_dict(e: Est) -> dict:
    return {"point": e.point, "lo": e.lo, "hi": e.hi, "n": int(e.n)}


def scored(claim, n: int, floor: int = MIN_REPORTS) -> str:
    if n < floor:
        return "too few"
    return {True: "met", False: "not met", None: "unclear"}[claim]


def worlds_only(claim, c: Ctx):
    """§4: every comparison with worlds is unclear unless the posterior predictive check passed."""
    return claim if c.ppc_passed else None


# ---------------------------------------------------------------- attributes

def ncls(x, c: Ctx) -> str:
    return worlds.narrator_class(x, c.lv, c.trusted_max)


def path_class(p, c: Ctx) -> str | None:
    return worlds.carrier_class(p, c.lv, c.trusted_max)


def top_class(c: Ctx) -> dict:
    """report_id -> the class of its companion-level branches (all trusted / one distrusted / middle)."""
    n = c.t["nodes"]
    z = n[n["depth"] == 0]
    return {r: worlds.tops_class(t, c.lv, c.trusted_max) for r, t in zip(z["report_id"], z["branch_tops"])}


def versions_attr(c: Ctx) -> pd.DataFrame:
    """Versions with words of their own and a score (§3.3), with their attributes."""
    v = c.t["versions"]
    if not len(v):
        return v
    v = v[v["scored"].fillna(False).astype(bool) & ~v["asserted"].astype(bool)].copy()
    v["flagged"] = v["flagged"].fillna(False).astype(bool)
    v["mixed_flag"] = v["mixed_flag"].fillna(False).astype(bool)
    v["carrier"] = v["path"].map(lambda p: path_class(p, c))

    def weakest(p):
        below = [c.lv.get(int(x), 0) for x in list(p)[1:]]
        if not below:
            return np.nan
        return 0 if 0 in below else max(below)
    v["weakest"] = v["path"].map(weakest)
    v["honesty"] = v["path"].map(lambda p: any(int(x) in c.honesty for x in list(p)[1:]))

    def route(sids):
        k = [c.route.get(int(s)) for s in sids]
        if "dive" in k:
            return "dive"
        return "through" if k and all(x == "through" for x in k) else "other"
    v["route"] = v["sanad_ids"].map(route)
    fw = v["sanad_ids"].map(lambda s: min([c.first[int(x)] for x in s if int(x) in c.first], default=np.nan))
    v["period"] = np.floor((fw - 1) / 100) + 1
    tab = c.rawi["tabaka"]
    v["generation"] = v["path"].map(lambda p: tab.get(int(p[-1]), np.nan) if len(p) else np.nan)
    reg = c.rawi["region"]
    v["region"] = v["path"].map(lambda p: reg.get(int(p[-1])) if len(p) else None)
    gid = dict(zip(c.t["reports"]["report_id"], c.t["reports"]["group_id"]))
    v["law"] = v["report_id"].map(lambda r: c.law.get(gid.get(r)))
    v["book"] = v["version_id"].map(c.book)
    return v


def report_class(c: Ctx) -> dict:
    """§5 Q6: a report is trusted if one of its chains is wholly trusted below the companion, distrusted if every
    chain holds a distrusted narrator, middle otherwise."""
    v = c.t["versions"]
    out = {}
    for r, ps in v.groupby("report_id")["path"]:
        cl = [path_class(p, c) for p in ps]
        cl = [x for x in cl if x is not None]
        if not cl:
            continue
        out[r] = "trusted" if "trusted" in cl else "distrusted" if all(x == "distrusted" for x in cl) else "middle"
    return out


def late_reports(c: Ctx) -> set:
    """Reports all of whose chains join in the network's class e (a companion new to the group, joining it)."""
    v = c.t["versions"]
    out = set()
    for r, ss in v.groupby("report_id")["sanad_ids"]:
        k = [c.join.get(int(s)) for x in ss for s in x]
        k = [x for x in k if x is not None]
        if k and all(x == "e" for x in k):
            out.add(r)
    return out


def report_first(c: Ctx) -> dict:
    v = c.t["versions"]
    out = {}
    for r, ss in v.groupby("report_id")["sanad_ids"]:
        ys = [c.first[int(s)] for x in ss for s in x if int(s) in c.first]
        if ys:
            out[r] = min(ys)
    return out


def node_pos(node: str, links: set) -> str:
    p = [int(x) for x in node.split("/")]
    if p[-1] in links:
        return "at"
    if any(x in links for x in p[:-1]):
        return "below"
    return "other"


# ---------------------------------------------------------------- Q1

def q1(c: Ctx) -> dict:
    n = c.t["nodes"]
    t = n[n["testable"].fillna(False).astype(bool)].copy()
    t["passed"] = t["passed"].astype(bool)
    below, comp, above = t[t["position"] == "below"], t[t["depth"] == 0], t[t["position"] == "above"]
    pb, pc = share(below["passed"], below["report_id"]), share(comp["passed"], comp["report_id"])
    cls0 = comp["report_id"].map(top_class(c))
    tr, di = (cls0 == "trusted").to_numpy(), (cls0 == "distrusted").to_numpy()
    p_tr, p_di = share(comp["passed"][tr], comp["report_id"][tr]), share(comp["passed"][di], comp["report_id"][di])
    d_dt = diff(comp["passed"], comp["report_id"], di, tr)
    R = {k: c.anchor("R", k) for k in ("pass_below", "pass_companion", "pass_companion_trusted")}
    h975 = c.anchor("H", "pass_companion", "p975")
    rc_b, rc_c = scale(pb, 1 / R["pass_below"]), scale(pc, 1 / R["pass_companion"])
    rc_tr = scale(p_tr, 1 / R["pass_companion_trusted"])
    preds = [
        pred("Q1", "below the common link", "S-J, R, C", "pass share materially above 5% and RC >= 0.80",
             both(pb.higher(SHARE, 0.05), worlds_only(rc_b.at_least(0.80), c)), pb.n),
        pred("Q1", "below the common link", "S-C", "RC < 0.50", worlds_only(neg(rc_b.at_least(0.50)), c), pb.n),
        pred("Q1", "at the companion", "S", "pass share at most the heavy anchors' 97.5th percentile, and RC < 0.50",
             worlds_only(both(pc.at_most(h975), neg(rc_c.at_least(0.50))), c), pc.n),
        pred("Q1", "at the companion", "R", "RC >= 0.80, and no material difference trusted against distrusted",
             both(worlds_only(rc_c.at_least(0.80), c), d_dt.same(SHARE)), min(pc.n, d_dt.n)),
        pred("Q1", "at the companion", "C", "RC >= 0.80 where every branch is trusted, and materially lower where "
             "a branch is distrusted", both(worlds_only(rc_tr.at_least(0.80), c), d_dt.lower(SHARE)),
             min(p_tr.n, d_dt.n)),
    ]
    sec = {}
    for name, g in (("depth", t["depth"].clip(upper=5)),
                    ("generation", t["narrator"].map(c.rawi["tabaka"]).fillna(-1).astype(int))):
        rows = []
        for k, s in t.groupby(g.to_numpy()):
            rows.append({name: int(k), "nodes": len(s), "reports": int(s["report_id"].nunique()),
                         "pass": est_dict(share(s["passed"], s["report_id"])),
                         "declared": float(s["declared"].mean()), "z": float(s["z"].replace([np.inf, -np.inf],
                                                                                            np.nan).mean())})
        sec[name] = rows
    by_pos = {p: {"nodes": int(len(s)), "reports": int(s["report_id"].nunique()),
                  "pass": est_dict(share(s["passed"], s["report_id"])), "declared": float(s["declared"].mean()),
                  "z": float(s["z"].replace([np.inf, -np.inf], np.nan).mean())}
              for p, s in t.groupby("position")}
    return {"estimates": {"pass_below": est_dict(pb), "pass_companion": est_dict(pc), "rc_below": est_dict(rc_b),
                          "rc_companion": est_dict(rc_c), "pass_companion_trusted": est_dict(p_tr),
                          "pass_companion_distrusted": est_dict(p_di), "distrusted_minus_trusted": est_dict(d_dt),
                          "rc_companion_trusted": est_dict(rc_tr), "pass_above": est_dict(share(above["passed"],
                                                                                             above["report_id"])),
                          "anchors_R": R, "anchor_H_p975": h975,
                          "declared_share": float(t["declared"].mean()) if len(t) else np.nan,
                          "testable_nodes": int(len(t)), "testable_reports": int(t["report_id"].nunique())},
            "by_position": by_pos, "secondary": sec, "predictions": preds}


def pred(q: str, part: str, account: str, claim: str, tri, n: int, floor: int = MIN_REPORTS,
         also: tuple = ()) -> dict:
    """One prediction; `also`: further (n, floor) pairs for parts counted in other units (narrators, pairs)."""
    few = n < floor or any(m < f for m, f in also)
    return {"question": q, "part": part, "account": account, "claim": claim, "value": tri, "n": int(n),
            "score": "too few" if few else scored(tri, n, 0)}


# ---------------------------------------------------------------- Q2

def q2(c: Ctx) -> dict:
    r = c.t["reports"]
    r = r[r["testable_depth"].notna()].copy()
    first = report_first(c)
    death = c.rawi["death_year"]
    tc = r[r["testable_depth"] == 0]
    cls0 = tc["report_id"].map(top_class(c))
    V = share(tc["verified_depth"] == 0, tc["report_id"])
    V_R = c.anchor("R", "verified_companion")
    ratio = scale(V, 1 / V_R)
    tt = tc[(cls0 == "trusted").to_numpy()]
    Vt = share(tt["verified_depth"] == 0, tt["report_id"])
    ratio_t = scale(Vt, 1 / c.anchor("R", "verified_companion_trusted"))
    ver = r[r["verified_depth"].notna()].copy()
    ver["first"] = ver["report_id"].map(first)
    ver["death"] = ver["verified_narrator"].map(lambda x: death.get(int(x), np.nan))
    ver["gap"] = ver["first"] - ver["death"]
    G = boot_median(ver["gap"], ver["report_id"])
    trusted_reps = set(tt["report_id"])
    vt = ver[ver["report_id"].isin(trusted_reps)]
    Gt = boot_median(vt["gap"], vt["report_id"])
    preds = [
        pred("Q2", "", "S", "V / V_R <= 0.50, and G below 100 years",
             both(worlds_only(ratio.at_most(0.50), c), neg(G.at_least(100))), min(V.n, G.n)),
        pred("Q2", "", "R", "V / V_R >= 0.80, and G at least 100 years",
             both(worlds_only(ratio.at_least(0.80), c), G.at_least(100)), min(V.n, G.n)),
        pred("Q2", "", "C", "where the companion-level branches are all trusted, V / V_R >= 0.80 and G at least 100 "
             "years", both(worlds_only(ratio_t.at_least(0.80), c), Gt.at_least(100)), min(Vt.n, Gt.n)),
    ]
    tab = c.rawi["tabaka"]
    nodes = c.t["nodes"].set_index(["report_id", "node"])

    def dist(col, narr):
        x = r[r[col].notna()]
        return {"depth": {int(k): int(v) for k, v in x[col].clip(upper=5).value_counts().sort_index().items()},
                "generation": {int(k): int(v) for k, v in x[narr].map(lambda z: tab.get(int(z), np.nan))
                               .dropna().astype(int).value_counts().sort_index().items()},
                "death_year": {"median": float(x[narr].map(lambda z: death.get(int(z), np.nan)).median())}}
    pos = []
    for rep, node in zip(ver["report_id"], ver["verified_node"]):
        try:
            pos.append(nodes.loc[(rep, node), "position"])
        except KeyError:
            pos.append(None)
    ver["position"] = pos
    dead100 = ver["death"].dropna()
    return {"estimates": {"V": est_dict(V), "V_R": V_R, "V_over_V_R": est_dict(ratio), "V_trusted": est_dict(Vt),
                          "V_over_V_R_trusted": est_dict(ratio_t), "G": est_dict(G), "G_trusted": est_dict(Gt),
                          "reports_testable": int(len(r)), "reports_testable_companion": int(len(tc)),
                          "reports_verified": int(len(ver)),
                          "verified_dead_before_100": float((dead100 < 100).mean()) if len(dead100) else np.nan,
                          "verified_position": {str(k): int(v) for k, v in ver["position"].value_counts().items()}},
            "testable": dist("testable_depth", "testable_narrator"),
            "verified": dist("verified_depth", "verified_narrator"),
            "predictions": preds}


# ---------------------------------------------------------------- Q3

def q3(c: Ctx, v: pd.DataFrame) -> dict:
    est = (c.post or {}).get("main", {}).get("estimates", {})

    def E(k):
        e = est.get(k)
        return Est(float(e["0.5"]), float(e["0.025"]), float(e["0.975"]), N_SAMPLE) if e else NAN
    ov, tr, di, df_, rt = (E(k) for k in ("overall", "trusted", "distrusted", "difference", "ratio"))

    def at_least_point(e, x):
        return None if not np.isfinite(e.point) else bool(e.point >= x)

    def hi_at_most(e, x):
        return None if not np.isfinite(e.hi) else bool(e.hi <= x)
    preds = [
        pred("Q3", "worlds", "S", "overall rate's posterior median >= 20% and trusted rate's >= 15%",
             worlds_only(both(at_least_point(ov, 0.20), at_least_point(tr, 0.15)), c), N_SAMPLE),
        pred("Q3", "worlds", "R", "overall rate's upper bound <= 10%, and trusted and distrusted within 5 points",
             worlds_only(both(hi_at_most(ov, 0.10), df_.same(SHARE)), c), N_SAMPLE),
        pred("Q3", "worlds", "C", "trusted rate's upper bound <= 10%; distrusted materially higher and at least "
             "twice the trusted", worlds_only(both(hi_at_most(tr, 0.10), df_.higher(SHARE),
                                                  at_least_point(rt, 2.0)), c), N_SAMPLE),
    ]
    variants = {}
    for name, ve in ((c.post or {}).get("variants") or {}).items():
        def VE(k):
            e = ve.get(k)
            return Est(e["0.5"], e["0.025"], e["0.975"], N_SAMPLE) if e else NAN
        o, t_, d_, r_ = VE("overall"), VE("trusted"), VE("difference"), VE("ratio")
        variants[name] = {
            "S": scored(worlds_only(both(at_least_point(o, 0.20), at_least_point(t_, 0.15)), c), N_SAMPLE),
            "R": scored(worlds_only(both(hi_at_most(o, 0.10), d_.same(SHARE)), c), N_SAMPLE),
            "C": scored(worlds_only(both(hi_at_most(t_, 0.10), d_.higher(SHARE), at_least_point(r_, 2.0)), c),
                        N_SAMPLE),
            "estimates": ve}
    # named patterns (direct flagged shares, bootstrap over reports)
    u = v["report_id"]
    dive, thr = (v["route"] == "dive").to_numpy(), (v["route"] == "through").to_numpy()
    T_, D_ = (v["carrier"] == "trusted").to_numpy(), (v["carrier"] == "distrusted").to_numpy()
    d_all = diff(v["flagged"], u, dive, thr)
    d_t = diff(v["flagged"], u, dive & T_, thr & T_)
    d_d = diff(v["flagged"], u, dive & D_, thr & D_)
    preds += [
        pred("Q3", "dives", "S", "materially higher among trusted and distrusted carriers alike",
             both(d_t.higher(SHARE), d_d.higher(SHARE)), min(d_t.n, d_d.n)),
        pred("Q3", "dives", "R", "no material difference", d_all.same(SHARE), d_all.n),
        pred("Q3", "dives", "C", "materially higher among distrusted carriers; no material difference among trusted",
             both(d_d.higher(SHARE), d_t.same(SHARE)), min(d_t.n, d_d.n)),
    ]
    late = late_reports(c)
    pr = c.t["pairs"]
    rc = report_class(c)
    if len(pr):
        unit = pair_units(pr)
        lb = pr["B"].isin(late).to_numpy()
        bcls = pr["B"].map(rc)
        bt, bd = (bcls == "trusted").to_numpy(), (bcls == "distrusted").to_numpy()
        nest = pr["nested"].astype(bool)
        l_all = diff(nest, unit, lb, ~lb)
        l_t, l_d = diff(nest, unit, lb & bt, ~lb & bt), diff(nest, unit, lb & bd, ~lb & bd)
    else:
        l_all = l_t = l_d = NAN
    preds += [
        pred("Q3", "late companions", "S", "materially higher", l_all.higher(SHARE), l_all.n, MIN_PAIRS),
        pred("Q3", "late companions", "R", "no material difference", l_all.same(SHARE), l_all.n, MIN_PAIRS),
        pred("Q3", "late companions", "C", "materially higher where the class-e line is distrusted; no material "
             "difference where trusted", both(l_d.higher(SHARE), l_t.same(SHARE)), min(l_t.n, l_d.n), MIN_PAIRS),
    ]
    m_dt = diff(v["mixed_flag"], u, D_, T_)
    mx = pred("Q3", "mixed versions", "C", "materially higher (distrusted minus trusted carriers)",
              m_dt.higher(SHARE), m_dt.n)
    mx.update(score="not measured", would_be=mx["score"])    # D168: the bench says the words cannot see mixing
    preds.append(mx)
    # secondary: flagged share by attribute, with the bench's honest flag rate beside it
    gate = json.loads((stats_gate()).read_text(encoding="utf-8")) if stats_gate().exists() else {}
    sec = {"overall": est_dict(share(v["flagged"], u)), "bench_honest_rate": gate_honest(gate)}
    for name in ("carrier", "weakest", "honesty", "generation", "period", "region", "law", "book", "route"):
        rows = []
        for k, s in v.groupby(v[name].astype(object).where(v[name].notna(), "none").astype(str)):
            if len(s) < 30:
                continue
            rows.append({name: k, "versions": len(s), "reports": int(s["report_id"].nunique()),
                         "flagged": est_dict(share(s["flagged"], s["report_id"]))})
        sec[name] = rows
    sec["mixed"] = est_dict(share(v["mixed_flag"], u))
    return {"estimates": {"worlds": est, "ppc_passed": c.ppc_passed, "dive_minus_through": est_dict(d_all),
                          "dive_trusted": est_dict(d_t), "dive_distrusted": est_dict(d_d),
                          "late_minus_other": est_dict(l_all), "late_trusted": est_dict(l_t),
                          "late_distrusted": est_dict(l_d), "late_reports": len(late),
                          "mixed_distrusted_minus_trusted": est_dict(m_dt), "versions_scored": int(len(v))},
            "variants": variants, "secondary": sec, "predictions": preds}


N_SAMPLE = worlds.N_SAMPLE


def stats_gate() -> Path:
    from itibar import bench
    return bench.WORDING_DIR / "gate.json"


def gate_honest(gate: dict) -> float:
    try:
        return float(gate["gate6_honest_held_out"]["held_out_flagged"])
    except (KeyError, TypeError):
        return np.nan


def pair_units(pr: pd.DataFrame) -> np.ndarray:
    """A companion pair, both directions together: the bootstrap unit of Q6."""
    return np.asarray([f"{c}|{min(a, b)}|{max(a, b)}" for c, a, b in zip(pr["cluster_id"], pr["A"], pr["B"])])


# ---------------------------------------------------------------- Q4

def q4(c: Ctx, v: pd.DataFrame) -> dict:
    g = c.t["narrators"]
    if not len(g):
        return {"predictions": []}
    g = g.copy()
    g["level"] = g["narrator"].map(lambda x: c.lv.get(int(x), 0))
    g["cls"] = g["narrator"].map(lambda x: ncls(x, c))
    g["precision"] = g["narrator"].isin(c.precision)
    rk = g[g["ranked"].astype(bool)]
    lev = rk[rk["level"] >= 1]
    rho = boot_rho(lev["level"], lev["rate"])
    means = rk.groupby("cls")["rate"].mean().to_dict()
    steps = (means.get("middle", np.nan) / means.get("trusted", np.nan),
             means.get("distrusted", np.nan) / means.get("middle", np.nan))
    rising = None if not all(np.isfinite(steps)) else bool(steps[0] >= 1 + RATIO and steps[1] >= 1 + RATIO)
    pm = g["precision"].to_numpy()
    prec = ratio_of_rates(g["narrator"], g["count"] * pm, g["expected"] * pm, g["count"] * ~pm, g["expected"] * ~pm,
                          n=int(min(pm.sum(), (~pm).sum())))
    hon = diff(v["flagged"], v["report_id"], v["honesty"].to_numpy(), ~v["honesty"].to_numpy())
    preds = [
        pred("Q4", "", "S", "no material relation (rho inside +-0.10); precision terms and honesty terms no material "
             "difference", both(rho.same(RHO), prec.same(RATIO, 1.0), hon.same(SHARE)),
             min(rho.n, prec.n), MIN_NARRATORS, also=((hon.n, MIN_REPORTS),)),
        pred("Q4", "", "C", "rho >= 0.10 with its interval above 0; the mean rate rising trusted -> middle -> "
             "distrusted (each step >= 1.10); precision terms materially higher; honesty terms materially higher",
             both(rho.higher(RHO), rising, prec.higher(RATIO, 1.0), hon.higher(SHARE)), min(rho.n, prec.n),
             MIN_NARRATORS, also=((hon.n, MIN_REPORTS),)),
    ]
    curve = [{"level": int(k), "narrators": int(len(s)), "rate": float(s["rate"].mean())}
             for k, s in rk.groupby("level")]
    per_word = {k: float(s["count"].sum() / (s["opps"] * s["words"]).sum()) if (s["opps"] * s["words"]).sum() else
                np.nan for k, s in rk.groupby("cls")}
    return {"estimates": {"rho": est_dict(rho), "class_means": means, "steps": list(steps),
                          "precision_rate_ratio": est_dict(prec), "honesty_minus_rest": est_dict(hon),
                          "narrators_model": int(len(g)), "narrators_ranked": int(len(rk)),
                          "narrators_ranked_rated": int(len(lev))},
            "calibration": curve, "per_word": per_word, "predictions": preds,
            "_narrators": g}


# ---------------------------------------------------------------- Q5

def q5(c: Ctx, nar: pd.DataFrame | None, labels: dict | None = None) -> dict:
    from itibar.wording.run import MEANING
    e, o = c.t["entries"], c.t["opps"]
    if not len(e) or not len(o):
        return {"predictions": []}
    e = e[(e["placed"] == "entry") & ~e["mode"].astype(bool)].copy()
    if labels:
        e["w"] = [labels.get((ci, s, r), MEANING.get(k, 0.0)) for ci, s, r, k in
                  zip(e["cluster_id"], e["site_id"], e["reading_id"], e["cls"])]
    else:
        e["w"] = e["cls"].map(MEANING).fillna(0.0)
    links = {r: set(map(int, x)) for r, x in zip(c.t["reports"]["report_id"], c.t["reports"]["common_links"])}
    gid = dict(zip(c.t["reports"]["report_id"], c.t["reports"]["group_id"]))
    o = o.copy()
    o["report_id"] = o["cluster_id"] + "-" + o["companion"].astype(str)
    o["pos"] = [node_pos(nd, links.get(r, set())) for nd, r in zip(o["node"], o["report_id"])]
    o["law"] = o["report_id"].map(lambda r: c.law.get(gid.get(r)))
    add = e[e["cls"] == "addition"].groupby(["cluster_id", "node"])["w"].sum()
    o["w_add"] = [add.get((ci, nd), 0.0) for ci, nd in zip(o["cluster_id"], o["node"])]
    at, bl = (o["pos"] == "at").to_numpy(), (o["pos"] == "below").to_numpy()
    w = o["w_add"].to_numpy()
    nrep = lambda m: int(o.loc[m, "report_id"].nunique())  # noqa: E731
    cl = ratio_of_rates(o["report_id"], w * at, at, w * bl, bl, n=min(nrep(at), nrep(bl)))
    law = o["law"].fillna(False).astype(bool).to_numpy()
    s = _sums(o["report_id"], a=w * at * law, b=at * law, c=w * bl * law, d=bl * law, e=w * at * ~law,
              f=at * ~law, g=w * bl * ~law, h=bl * ~law)
    lr = stats.boot(s, lambda t: ((t[:, 0] / t[:, 1]) / (t[:, 2] / t[:, 3])) / ((t[:, 4] / t[:, 5]) /
                                                                            (t[:, 6] / t[:, 7])),
                    n=min(nrep(at & law), nrep(bl & law), nrep(at & ~law), nrep(bl & ~law)))
    cl_law = ratio_of_rates(o["report_id"][law], (w * at)[law], at[law], (w * bl)[law], bl[law])
    cl_rest = ratio_of_rates(o["report_id"][~law], (w * at)[~law], at[~law], (w * bl)[~law], bl[~law])
    if nar is not None and len(nar):
        dm, tm = (nar["cls"] == "distrusted").to_numpy(), (nar["cls"] == "trusted").to_numpy()
        dr = ratio_of_rates(nar["narrator"], nar["count"] * dm, nar["expected"] * dm, nar["count"] * tm,
                            nar["expected"] * tm, n=int(min(dm.sum(), tm.sum())))
    else:
        dr = NAN
    preds = [
        pred("Q5", "", "S", "common-link ratio materially above 1, and materially higher in law than in the rest",
             both(cl.higher(RATIO, 1.0), lr.higher(RATIO, 1.0)), min(cl.n, lr.n)),
        pred("Q5", "", "R", "common-link ratio with no material difference from 1", cl.same(RATIO, 1.0), cl.n),
        pred("Q5", "", "C", "common-link ratio materially below 1, and distrusted ratio materially above 1",
             both(cl.lower(RATIO, 1.0), dr.higher(RATIO, 1.0)), cl.n, also=((dr.n, MIN_NARRATORS),)),
    ]
    # secondary: entries by generation, death year, rating, class and topic; the core against accretion
    tab, death = c.rawi["tabaka"], c.rawi["death_year"]
    e["generation"] = e["narrator"].map(lambda x: tab.get(int(x), np.nan) if x == x and x is not None else np.nan)
    e["death"] = e["narrator"].map(lambda x: death.get(int(x), np.nan) if x == x and x is not None else np.nan)
    e["ncls"] = e["narrator"].map(lambda x: ncls(x, c) if x == x and x is not None else None)
    sec = {}
    for name, col in (("class", e["cls"]), ("generation", e["generation"].fillna(-1).astype(int)),
                      ("death_century", (np.floor((e["death"] - 1) / 100) + 1).fillna(-1).astype(int)),
                      ("rating", e["ncls"].fillna("none")),
                      ("topic", e["cluster_id"].map(lambda ci: "law" if c.law.get(_gid_of(ci)) else "rest"))):
        sec[name] = {str(k): {"entries": int(len(s)), "weighted": float(s["w"].sum())}
                     for k, s in e.groupby(col.to_numpy())}
    sec["core"] = core_accretion(c, e)
    return {"estimates": {"cl_ratio": est_dict(cl), "law_over_rest": est_dict(lr), "cl_ratio_law": est_dict(cl_law),
                          "cl_ratio_rest": est_dict(cl_rest), "distrusted_ratio": est_dict(dr),
                          "opportunities": int(len(o)), "opps_at": int(at.sum()), "opps_below": int(bl.sum()),
                          "entries": int(len(e)), "additions": int((e["cls"] == "addition").sum())},
            "secondary": sec, "predictions": preds, "_entries": e}


def _gid_of(cid: str) -> int | None:
    try:
        return int(str(cid)[1:].split("-")[0])
    except ValueError:
        return None


def core_accretion(c: Ctx, e: pd.DataFrame) -> dict:
    """What enters at or above a report's verified node (its core) against below it (accretion), meaning-weighted."""
    r = c.t["reports"]
    vn = {rid: nd for rid, nd in zip(r["report_id"], r["verified_node"]) if isinstance(nd, str)}
    rid = e["cluster_id"] + "-" + e["companion"].fillna(-1).astype(int).astype(str)
    acc, core_, n = 0.0, 0.0, 0
    by_cls = defaultdict(lambda: [0.0, 0.0])
    for rp, nd, w, k in zip(rid, e["node"], e["w"], e["cls"]):
        v = vn.get(rp)
        if v is None or not nd:
            continue
        n += 1
        if nd.startswith(v + "/"):
            acc += w
            by_cls[k][1] += w
        else:
            core_ += w
            by_cls[k][0] += w
    return {"entries": n, "core_weight": core_, "accretion_weight": acc,
            "accretion_share": acc / (acc + core_) if acc + core_ else np.nan,
            "by_class": {k: {"core": a, "accretion": b} for k, (a, b) in by_cls.items()}}


def idraj(e: pd.DataFrame) -> dict:
    """§3.4: an addition entering inside the Prophet's words whose words stand in another version of the cluster
    inside a narrator's insertion (3a's segments)."""
    add = e[(e["cls"] == "addition")]
    if not len(add):
        return {"additions": 0, "idraj": 0, "list": []}
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["version_id", "tok_cmp", "tok_seg"])
    vid = t.column("version_id").to_numpy()
    seg = t.column("tok_seg").combine_chunks()
    off = seg.offsets.to_numpy()
    segd = seg.flatten().dictionary_encode()
    segc = segd.indices.to_numpy()
    names = segd.dictionary.to_pylist()
    q_code = names.index("quoted") if "quoted" in names else -1
    i_code = names.index("insertion") if "insertion" in names else -1
    cmpd = t.column("tok_cmp").combine_chunks().flatten().dictionary_encode()
    cmpc = cmpd.indices.to_numpy()
    word_id = {w: k for k, w in enumerate(cmpd.dictionary.to_pylist())}
    row = {int(v): k for k, v in enumerate(vid)}
    u = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "cluster_id"]).to_pandas()
    members = defaultdict(set)
    for v, ci in zip(u["version_id"], u["cluster_id"]):
        members[ci].add(int(v))
    runs_cache: dict[str, list[str]] = {}

    def runs(ci):
        if ci not in runs_cache:
            out = []
            for v in members.get(ci, ()):
                k = row.get(v)
                if k is None:
                    continue
                a, b = off[k], off[k + 1]
                s = segc[a:b] == i_code
                if not s.any():
                    continue
                ids = cmpc[a:b]
                j = 0
                while j < len(s):
                    if s[j]:
                        h = j
                        while j < len(s) and s[j]:
                            j += 1
                        out.append(" " + " ".join(map(str, ids[h:j])) + " ")
                    else:
                        j += 1
            runs_cache[ci] = out
        return runs_cache[ci]
    sites = pq.read_table(paths.OUT_DIR / "sites.parquet", columns=[
        "cluster_id", "site_id", "version_id", "reading_id", "reading_cmp", "tok_from", "tok_to"],
        filters=[("cls", "=", "addition")]).to_pandas()
    at = {(a, int(b)): (r, f, t_) for a, b, r, f, t_ in zip(sites["site_id"], sites["version_id"],
                                                           sites["reading_cmp"], sites["tok_from"], sites["tok_to"])}
    hits = []
    for ci, sid, rd, carriers, nar, node in zip(add["cluster_id"], add["site_id"], add["reading_id"], add["carriers"],
                                                add["narrator"], add["node"]):
        quoted, words = 0, None
        cs = list(carriers)[:25]
        for v in cs:
            x = at.get((sid, int(v)))
            if x is None:
                continue
            rc, tf, tt = x
            if words is None and isinstance(rc, str) and rc:
                words = rc
            k = row.get(int(v))
            if k is None or not np.isfinite(tf) or tt < tf:
                continue
            a = off[k] + int(tf)
            b = off[k] + int(tt) + 1
            quoted += bool((segc[a:b] == q_code).all())
        if not words or quoted * 2 <= len(cs):
            continue
        ids = [word_id.get(w) for w in words.split()]
        if any(x is None for x in ids):
            continue
        pat = " " + " ".join(map(str, ids)) + " "
        if any(pat in r for r in runs(ci)):
            hits.append({"cluster_id": ci, "site_id": sid, "reading_id": int(rd), "words": words,
                         "narrator": None if nar != nar else int(nar), "node": node})
    return {"additions": int(len(add)), "idraj": len(hits), "list": hits}


# ---------------------------------------------------------------- Q6

def q6(c: Ctx) -> dict:
    pr = c.t["pairs"]
    if not len(pr):
        return {"predictions": []}
    rc = report_class(c)
    unit = pair_units(pr)
    nest = pr["nested"].astype(bool).to_numpy()
    bcls = pr["B"].map(rc)
    bt, bd = (bcls == "trusted").to_numpy(), (bcls == "distrusted").to_numpy()
    allp = share(nest, unit)
    st, sd = share(nest[bt], unit[bt]), share(nest[bd], unit[bd])
    dd = diff(nest, unit, bd, bt)
    preds = [
        pred("Q6", "", "S", "nested is the majority over all pairs", allp.above(0.5), allp.n, MIN_PAIRS),
        pred("Q6", "", "R", "nested is the minority, and trusted and distrusted lines show no material difference",
             both(neg(allp.above(0.5)), dd.same(SHARE)), min(allp.n, dd.n), MIN_PAIRS),
        pred("Q6", "", "C", "nested is the minority for trusted lines and materially higher for distrusted lines",
             both(neg(st.above(0.5)), dd.higher(SHARE)), min(st.n, dd.n), MIN_PAIRS),
    ]
    ln = c.t["lines"]
    per = ln.groupby("cluster_id").agg(reports=("report_id", "size"), lines=("lines", "first")) if len(ln) else None
    lines_dist = {}
    if per is not None:
        lines_dist = {"clusters": int(len(per)), "median_reports": float(per["reports"].median()),
                      "median_lines": float(per["lines"].median()),
                      "share_one_line": float((per["lines"] == 1).mean()),
                      "share_all_independent": float((per["lines"] == per["reports"]).mean())}
    return {"estimates": {"nested_all": est_dict(allp), "nested_trusted": est_dict(st),
                          "nested_distrusted": est_dict(sd), "distrusted_minus_trusted": est_dict(dd),
                          "pairs": int(len(pr)), "pair_units": int(len(set(unit)))},
            "lines": lines_dist, "lists": lists_report(c), "predictions": preds}


def lists_report(c: Ctx) -> list[dict]:
    """§3.6: every hadith of lists/suyuti.yaml and lists/kattani.yaml matched to a group (lists/confirmed.csv)."""
    p = paths.ROOT / "lists" / "confirmed.csv"
    if not p.exists():
        return []
    cf = pd.read_csv(p)
    cf = cf[cf["group_id"].notna() & cf["status"].isin(["auto", "confirmed"])]
    ln = c.t["lines"]
    rep = c.t["reports"]
    nodes = c.t["nodes"]
    t = nodes[nodes["testable"].fillna(False).astype(bool)]
    out = []
    for lst, entry, g in zip(cf["list"], cf["entry"], cf["group_id"].astype(int)):
        rr = rep[rep["group_id"] == g]
        cl = sorted(set(rr["cluster_id"]))
        lns = ln[ln["cluster_id"].isin(cl)] if len(ln) else ln
        tt = t[t["report_id"].isin(set(rr["report_id"]))]
        out.append({"list": lst, "entry": str(entry), "group_id": g, "clusters": len(cl),
                    "reports": int(len(rr)), "companions": int(rr["companion"].nunique()),
                    "independent_lines": int(lns.groupby("cluster_id")["lines"].first().max()) if len(lns) else
                    (1 if len(rr) else 0),
                    "testable_nodes": int(len(tt)), "passed": int(tt["passed"].sum()) if len(tt) else 0,
                    "verified_companion": int((rr["verified_depth"] == 0).sum()) if "verified_depth" in rr else 0})
    return out


# ---------------------------------------------------------------- gold (§8)

def gold(c: Ctx, entries: pd.DataFrame | None) -> list[dict]:
    from itibar.text.normalize import normalize_text
    out = []
    rep, nodes = c.t["reports"], c.t["nodes"]
    r = rep[(rep["group_id"] == 319) & (rep["companion"] == GOLD["umar"])].sort_values("n_versions", ascending=False)
    if len(r):
        x = r.iloc[0]
        nd = nodes[(nodes["report_id"] == x["report_id"]) & (nodes["narrator"] == GOLD["yahya"])]
        ny = nd.sort_values("depth").iloc[0] if len(nd) else None
        passed = bool(ny is not None and ny["passed"])
        top = x.get("testable_narrator")
        vd = x.get("verified_depth")
        above = ny is not None and vd == vd and vd is not None and vd < ny["depth"]
        out.append({"case": "319", "expectation": "concordance below Yahya b. Sa'id (his node passes); testable depth "
                    "Yahya; nothing verified above him", "report_id": x["report_id"],
                    "yahya_node": None if ny is None else ny["node"], "yahya_p": None if ny is None else ny["p"],
                    "yahya_passed": passed, "testable_narrator": None if top != top else int(top),
                    "verified_depth": None if vd != vd else int(vd),
                    "met": bool(passed and top == GOLD["yahya"] and not above)})
    if entries is None or not len(entries):
        return out
    cases = [("turbatuha", (112, 6898), "وجعلت تربتها لنا طهورا", "تربتها", "enters with Abu Malik al-Ashja'i",
              lambda e: e["narrator"] == GOLD["abu_malik"] or GOLD["abu_malik"] in list(e["strand"])),
             ("asbighu", (177,), "أسبغوا الوضوء", "اسبغوا الوضوء", "enters as the Prophet's words below Abu Hurayra",
              lambda e: e["companion"] == GOLD["abu_hurayra"] and e["depth"] >= 1),
             ("tashahhud", (50,), "إذا فعلت هذا أو قضيت فقد قضيت صلاتك", "قضيت صلاتك",
              "enters with Zuhayr b. Mu'awiya's line",
              lambda e: e["narrator"] == GOLD["zuhayr"] or GOLD["zuhayr"] in list(e["strand"]))]
    cl_of = rep.groupby("group_id")["cluster_id"].agg(lambda s: sorted(set(s))).to_dict()
    for name, groups, arabic, pat, expect, ok in cases:
        cl = sorted({x for g in groups for x in cl_of.get(g, [])})
        pat = normalize_text(pat)
        if not cl:
            out.append({"case": name, "words": arabic, "expectation": expect, "found": 0, "met": False})
            continue
        s = pq.read_table(paths.OUT_DIR / "sites.parquet", columns=["cluster_id", "site_id", "reading_id",
                                                                      "reading_cmp"],
                          filters=[("cluster_id", "in", cl)]).to_pandas()
        s = s[s["reading_cmp"].fillna("").str.contains(pat, regex=False)].drop_duplicates(["site_id", "reading_id"])
        keys = set(zip(s["site_id"], s["reading_id"]))
        allent = c.t["entries"]
        hit = allent[allent["cluster_id"].isin(cl) & ~allent["mode"].astype(bool)]
        hit = hit[[(a, b) in keys for a, b in zip(hit["site_id"], hit["reading_id"])]]
        rows = [{"cluster_id": e["cluster_id"], "site_id": e["site_id"], "placed": e["placed"], "node": e["node"],
                 "narrator": None if e["narrator"] != e["narrator"] else int(e["narrator"]),
                 "depth": int(e["depth"]), "strand": [int(z) for z in e["strand"]], "purity": float(e["purity"]),
                 "carriers": int(e["n_carriers"]), "ok": bool(e["placed"] == "entry" and ok(e))}
                for _, e in hit.iterrows()]
        out.append({"case": name, "words": arabic, "expectation": expect, "found": len(rows), "entries": rows,
                    "met": any(r_["ok"] for r_ in rows)})
    return out


# ---------------------------------------------------------------- the whole

def score_all(c: Ctx, labels: dict | None = None, secondary: bool = True) -> dict:
    v = versions_attr(c)
    out = {"run": str(c.d), "trusted_max": c.trusted_max, "strict": c.strict, "ppc_passed": c.ppc_passed,
           "Q1": q1(c), "Q2": q2(c), "Q3": q3(c, v)}
    out["Q4"] = q4(c, v)
    nar = out["Q4"].pop("_narrators", None)
    out["Q5"] = q5(c, nar, labels)
    ent = out["Q5"].pop("_entries", None)
    out["Q6"] = q6(c)
    if secondary:
        out["Q5"]["idraj"] = idraj(ent) if ent is not None else {}
        out["gold"] = gold(c, ent)
    out["predictions"] = [p for q in ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6") for p in out[q].get("predictions", [])]
    return out


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def write(obj: dict, path: Path) -> None:
    path.write_text(json.dumps(_clean(obj), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def robustness() -> dict:
    """§9: the primary predictions under each variant run, and under the analysis variants (trusted from level 4;
    the strict verified depth). A score that changes is reported beside the primary one."""
    from itibar.wording.run import label_weights
    sh = shared_inputs()
    labels = label_weights()
    runs = {"primary": (OUT, 3, False)}
    runs["trusted_4"] = (OUT, 4, False)
    runs["strict_depth"] = (OUT, 3, True)
    vd = OUT / "variants"
    if vd.exists():
        for d in sorted(p for p in vd.iterdir() if (p / "nodes.parquet").exists()):
            runs[d.name] = (d, 3, False)
    out = {}
    for name, (d, tm, strict) in runs.items():
        c = load(d, tm, strict, shared=sh)
        s = score_all(c, labels if name in ("primary", "trusted_4", "strict_depth") else None, secondary=False)
        out[name] = {f"{p['question']}|{p['part']}|{p['account']}": p["score"] for p in s["predictions"]}
        out[name]["_headline"] = {"pass_below": s["Q1"]["estimates"]["pass_below"]["point"],
                                  "pass_companion": s["Q1"]["estimates"]["pass_companion"]["point"],
                                  "V": s["Q2"]["estimates"]["V"]["point"], "G": s["Q2"]["estimates"]["G"]["point"],
                                  "flagged": s["Q3"]["secondary"]["overall"]["point"],
                                  "rho": s["Q4"].get("estimates", {}).get("rho", {}).get("point"),
                                  "cl_ratio": s["Q5"].get("estimates", {}).get("cl_ratio", {}).get("point"),
                                  "nested": s["Q6"].get("estimates", {}).get("nested_all", {}).get("point")}
    write(out, OUT / "robustness.json")
    return out


# ---------------------------------------------------------------- the worked example (§12)

def report_319(c: Ctx) -> dict:
    """The worked example of the plain-words section: ʿUmar's «إنما الأعمال بالنيات» (group 319), the nodes on the
    line to Yaḥyā b. Saʿīd and below him, the readings that set a passing line apart, and al-Bukhārī's copy."""
    rep = c.t["reports"]
    r = rep[(rep["group_id"] == 319) & (rep["companion"] == GOLD["umar"])].sort_values("n_versions", ascending=False)
    if not len(r):
        return {}
    rid = r.iloc[0]["report_id"]
    n = c.t["nodes"]
    n = n[n["report_id"] == rid]
    v = c.t["versions"]
    v = v[v["report_id"] == rid]
    nick = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "nickname"]).to_pandas()
    nick = dict(zip(nick["id"].astype(int), nick["nickname"]))
    keep = ["node", "narrator", "depth", "n", "branches", "compilers", "arrangements", "testable", "T", "null_mean",
            "p", "q", "passed", "declared"]
    rows = []
    for _, x in n.sort_values(["depth", "n"], ascending=[True, False]).iterrows():
        if x["depth"] <= 3 or (x["depth"] == 4 and x["n"] >= 5):
            d = {k: (x[k].item() if hasattr(x[k], "item") else x[k]) for k in keep}
            d["name"] = nick.get(int(x["narrator"]))
            d["tops"] = [nick.get(int(y), int(y)) for y in x["branch_tops"]]
            L = int(x["depth"]) + 1     # versions on the line to this node, by the next narrator down (or none)
            on = v["path"].map(lambda p_: len(p_) >= L and [int(z) for z in p_[:L]] == [int(z) for z in
                                                                                        str(x["node"]).split("/")])
            nxt = v.loc[on, "path"].map(lambda p_: str(int(p_[L])) if len(p_) > L else "none")
            d["through"] = int(on.sum())
            d["by_student"] = {k: int(n_) for k, n_ in nxt.value_counts().items()}
            rows.append(d)
    out = {"report_id": rid, "versions": int(r.iloc[0]["n_versions"]), "compilers": int(r.iloc[0]["n_compilers"]),
           "families": int(r.iloc[0]["n_families"]), "characters": int(r.iloc[0]["n_chars"]), "nodes": rows}
    # the readings that set each tested line below Yaḥyā apart (share in the line against the rest of the report)
    s = pq.read_table(paths.OUT_DIR / "sites.parquet", columns=["site_id", "version_id", "coverage", "reading_id",
                                                                  "reading_cmp", "cls"],
                      filters=[("cluster_id", "=", r.iloc[0]["cluster_id"]), ("level", "=", "family")]).to_pandas()
    s = s[s["version_id"].isin(set(v["version_id"])) & (s["coverage"] == "covered")]
    lines = {}
    for x in n[(n["depth"] == 4) & n["passed"].astype(bool)]["narrator"]:
        inl = set(v.loc[v["path"].map(lambda p: len(p) > 4 and int(p[4]) == int(x)), "version_id"])
        s["in"] = s["version_id"].isin(inl)
        g = s.groupby(["site_id", "reading_id", "reading_cmp", "cls"]).agg(n=("version_id", "size"),
                                                                          k=("in", "sum")).reset_index()
        tot = s.groupby("site_id").agg(N=("version_id", "size"), K=("in", "sum")).reset_index()
        g = g.merge(tot, on="site_id")
        g = g[(g["reading_id"] >= 1) & (g["K"] > 0) & (g["N"] > g["K"])]
        g["share_in"], g["share_out"] = g["k"] / g["K"], (g["n"] - g["k"]) / (g["N"] - g["K"])
        g = g.sort_values(["share_in", "share_out"], ascending=[False, True]).head(3)
        lines[nick.get(int(x), int(x))] = g[["site_id", "reading_cmp", "cls", "share_in", "share_out"]].to_dict(
            "records")
    out["line_readings"] = lines
    # al-Ḥumaydī's own version from Sufyān and al-Bukhārī's copy of it (b1#1): does each hold the clause of the
    # emigration to God and His Messenger?
    tx = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["version_id", "book_id", "no_inbook", "kind",
                                                                   "copy_of", "cmp_text"],
                       filters=[("group_id", "=", 319)]).to_pandas()
    b1 = tx[(tx["book_id"] == 1) & (tx["no_inbook"] == 1)]
    if len(b1) and b1.iloc[0]["copy_of"] == b1.iloc[0]["copy_of"]:
        orig = tx[tx["version_id"] == int(b1.iloc[0]["copy_of"])]
        clause = "فمن كانت هجرته الي الله ورسوله"
        out["humaydi"] = {"version_id": int(orig.iloc[0]["version_id"]), "book_id": int(orig.iloc[0]["book_id"]),
                          "no_inbook": int(orig.iloc[0]["no_inbook"]),
                          "plural": "بالنيات" in orig.iloc[0]["cmp_text"],
                          "god_clause": clause in orig.iloc[0]["cmp_text"],
                          "path": [int(x) for x in v.loc[v["version_id"] == int(orig.iloc[0]["version_id"]),
                                                         "path"].iloc[0]] if (v["version_id"] == int(
                                                             orig.iloc[0]["version_id"])).any() else None,
                          "bukhari_version": int(b1.iloc[0]["version_id"]),
                          "bukhari_plural": "بالنيات" in b1.iloc[0]["cmp_text"],
                          "bukhari_god_clause": clause in b1.iloc[0]["cmp_text"]}
    return out


# ---------------------------------------------------------------- post hoc (after the real run; D173)

def post_hoc(c: Ctx) -> dict:
    """Worked out after the results were seen, and labelled so in the report: the pass share by depth on the worlds'
    sample (to set beside honest worlds' depth profile), the gold cases' words counted plainly, and where the
    instrument check's quoted words were found."""
    out = {}
    t = c.t["nodes"]
    t = t[t["testable"].fillna(False).astype(bool)]
    sp = worlds.DIR / "sample.json"
    if sp.exists():
        samp = set(worlds.load_sample())
        ts = t[t["report_id"].isin(samp)]
        dd = ts["depth"].clip(upper=5)
        out["depth_sample"] = {int(k): {"nodes": int(len(g)), "pass": float(g["passed"].mean())}
                               for k, g in ts.groupby(dd)}
        rows = []
        for name in ("posthoc_r", "ppc", "main"):
            w = worlds.read_set(name)
            if not len(w) or "pass_depth_0" not in w:
                continue
            w = w[w["pass_depth_0"].notna()]
            if name == "main":
                w = w[(w["mu_t"] < 0.05) & (w["mu_d"] < 0.05) & (w["gamma"] < 0.02)]
            if len(w):
                rows.append({"set": name, "worlds": int(len(w)),
                             **{f"depth_{k}": float(w[f"pass_depth_{k}"].mean()) for k in range(6)}})
        out["depth_worlds"] = rows
    out["gold_counts"] = gold_counts(c)
    p = OUT / "notes.parquet"
    if p.exists():
        n = pd.read_parquet(p)
        n = n[n["testable"]]
        d, o = n["share_described"] >= 0.5, n["share_other"] >= 0.5
        out["notes"] = {"testable": int(len(n)), "neither": float((~d & ~o).mean()), "both": float((d & o).mean()),
                        "described_only": float((d & ~o).mean()), "other_only": float((~d & o).mean()),
                        "median_words": float(n["words"].median()), "max_words": int(n["words"].max())}
        by = {}
        for k, g in n.groupby("type"):
            dd_, oo = g["share_described"] >= 0.5, g["share_other"] >= 0.5
            a, b = (dd_ & ~oo).sum(), (~dd_ & oo).sum()
            agree = b if k == "omission" else a
            by[k] = {"decisive": int(a + b), "agree_share": float(agree / (a + b)) if a + b else np.nan}
        a, b = (d & ~o), (~d & o)
        agree = np.where(n["type"] == "omission", b, a).sum()
        out["notes"]["decisive"] = int((a | b).sum())
        out["notes"]["decisive_agree"] = float(agree / (a | b).sum()) if (a | b).sum() else np.nan
        out["notes"]["by_type"] = by
    return out


def gold_counts(c: Ctx) -> list[dict]:
    """The gold cases' words counted plainly: report versions of the group whose text holds them, on and off the line
    of the narrator the expectation names (and, for the named companion, how many of his versions hold them)."""
    from itibar.text.normalize import normalize_text
    cases = [("turbatuha", (112, 6898), "تربتها", GOLD["abu_malik"], None),
             ("asbighu", (177,), "اسبغوا الوضوء", GOLD["abu_hurayra"], GOLD["abu_hurayra"]),
             ("tashahhud", (50,), "قضيت صلاتك", GOLD["zuhayr"], GOLD["ibn_masud"])]
    v = c.t["versions"][["version_id", "companion", "path"]].drop_duplicates("version_id")
    out = []
    for name, groups, pat, who, comp in cases:
        tx = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["version_id", "group_id", "cmp_text"],
                           filters=[("group_id", "in", list(groups))]).to_pandas()
        has = set(tx.loc[tx["cmp_text"].fillna("").str.contains(normalize_text(pat), regex=False), "version_id"])
        x = v[v["version_id"].isin(set(tx["version_id"]))]
        on = x["path"].map(lambda p_: who in [int(z) for z in p_])
        h = x["version_id"].isin(has)
        d = {"case": name, "texts": int(len(tx)), "texts_with": len(has), "versions": int(len(x)),
             "with": int(h.sum()), "line": int(on.sum()), "line_with": int((on & h).sum()),
             "off_line_with": int((~on & h).sum())}
        if comp is not None:
            m = x["companion"] == comp
            d.update(companion=int(m.sum()), companion_with=int((m & h).sum()))
        out.append(d)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording.analysis")
    ap.add_argument("--run", type=Path, default=OUT)
    ap.add_argument("--robustness", action="store_true")
    ap.add_argument("--post-hoc", action="store_true", help="the analyses worked out after the results (D173)")
    a = ap.parse_args(argv)
    if a.post_hoc:
        ph = post_hoc(load(a.run))
        write(ph, a.run / "posthoc.json")
        print(json.dumps(_clean(ph), ensure_ascii=False, indent=1)[:6000])
        return
    if a.robustness:
        r = robustness()
        print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "_headline"} for k, v in r.items()},
                         indent=1, default=str)[:4000])
        return
    from itibar.wording.run import label_weights
    c = load(a.run)
    s = score_all(c, label_weights())
    write(s, a.run / "scores.json")
    write(report_319(c), a.run / "example.json")     # the plain-words section's worked example (§12)
    for p in s["predictions"]:
        print(f"{p['question']:3} {p['part'][:24]:24} {p['account']:10} {p['score']:9} n={p['n']}")


if __name__ == "__main__":
    main()
