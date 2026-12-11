"""The tests of reports/network_predictions.md §4 on the tables of `itibar.network`, and their scores (§3).

Everything is a function of per-report sums, so every interval is a bootstrap over reports (P11: over narrators)
with fixed seeds. A claim is checked in three values: True, False, or None (unclear). `materially higher` is True
when the point clears the margin and the interval excludes no effect, False when the interval rules a material
rise out, and None otherwise; the others follow the same pattern. A prediction is `met` when every part is True,
`not met` when any part is False, and `unclear` otherwise."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd

from itibar import config, data, load, network as N, paths, timeline as T

SHARE, RATIO, RHO, YEARS = 0.05, 0.10, 0.10, 25.0       # §3 margins
BOOT, SEED = 1000, 20261130                             # §3
MIN_REPORTS, MIN_NARRATORS = 100, 30
MAIN = ("a", "b", "c", "d", "e")
NEW = ("b", "c", "d", "e")
ABOVE = ("c", "d", "e")
PERIODS = [(0, 200), (201, 261), (262, 303), (304, 360), (361, 405), (406, 458), (459, 9999)]
PERIOD_NAMES = ["≤200", "201–261", "262–303", "304–360", "361–405", "406–458", ">458"]
BANDS = [(2, 3), (4, 6), (7, 9), (10, 99)]
ODD_BOOKS = (35, 36, 65, 66, 67)                        # al-Bazzar's Musnad; al-Tabarani's three Mu'jams (P10)
LINK_THRESHOLD = {"all": "base"}                        # threshold -> links.variant


# ---------------------------------------------------------------- three-valued claims

Tri = bool | None


def both(*xs: Tri) -> Tri:
    if any(x is False for x in xs):
        return False
    return True if all(x is True for x in xs) else None


def neg(x: Tri) -> Tri:
    return None if x is None else not x


@dataclass(frozen=True)
class Est:
    """A point with its 95% interval, over `n` reports (or narrators)."""
    point: float
    lo: float
    hi: float
    n: int

    @property
    def ok(self) -> bool:
        return all(np.isfinite(x) for x in (self.point, self.lo, self.hi))

    def higher(self, margin: float, null: float = 0.0) -> Tri:
        if not self.ok:
            return None
        if self.point >= null + margin and self.lo > null:
            return True
        return False if self.hi < null + margin else None

    def lower(self, margin: float, null: float = 0.0) -> Tri:
        if not self.ok:
            return None
        if self.point <= null - margin and self.hi < null:
            return True
        return False if self.lo > null - margin else None

    def same(self, margin: float, null: float = 0.0) -> Tri:
        if not self.ok:
            return None
        if self.lo > null - margin and self.hi < null + margin:
            return True
        return False if self.higher(margin, null) or self.lower(margin, null) else None

    def above(self, x: float) -> Tri:
        """The whole interval above x (a majority is `above(0.5)`); False when it is wholly below."""
        if not self.ok:
            return None
        return True if self.lo > x else False if self.hi < x else None

    def at_least(self, x: float) -> Tri:
        return None if not self.ok else True if self.lo >= x else False if self.hi < x else None

    def at_most(self, x: float) -> Tri:
        return None if not self.ok else True if self.hi <= x else False if self.lo > x else None


NAN = Est(np.nan, np.nan, np.nan, 0)


def score(claim: Tri, n: int, floor: int = MIN_REPORTS) -> str:
    if n < floor:
        return "too few"
    return {True: "met", False: "not met", None: "unclear"}[claim]


def combine(g: str, k: str | None) -> str:
    """§2.3: `mixed` when the two units give different scores. A unit with too few reports, or where the test
    does not exist, cannot disagree."""
    if k is None or k in ("too few", "none") or g in ("too few", "none"):
        return g
    return g if g == k else "mixed"


# ---------------------------------------------------------------- the bootstrap

@lru_cache(maxsize=8)
def _weights(n: int) -> np.ndarray:
    rng = np.random.default_rng([SEED, n])
    return rng.multinomial(n, np.full(n, 1 / n), size=BOOT).astype(np.float32)


def boot(sums: np.ndarray, f, n: int | None = None) -> Est:
    """`sums`: one row per report, one column per quantity; `f(column totals) -> statistic` (vectorised over
    leading rows). Returns the point and its interval over resampled reports."""
    sums = np.asarray(sums, dtype=np.float64)
    if len(sums) == 0:
        return NAN
    with np.errstate(divide="ignore", invalid="ignore"):
        point = float(f(sums.sum(axis=0)[None, :])[0])
        reps = f(_weights(len(sums)).astype(np.float64) @ sums)
    reps = reps[np.isfinite(reps)]
    if not np.isfinite(point) or len(reps) < BOOT * 0.9:
        return Est(point, np.nan, np.nan, n if n is not None else len(sums))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return Est(point, float(lo), float(hi), n if n is not None else len(sums))


def by_report(df: pd.DataFrame, **cols) -> pd.DataFrame:
    """Sum each named column (a Series, or a scalar for a count) within a report."""
    return pd.DataFrame({k: (v if isinstance(v, pd.Series) else pd.Series(v, index=df.index)).astype(float)
                         for k, v in cols.items()}).groupby(df["group_id"]).sum()


def share(num: pd.Series, df: pd.DataFrame) -> Est:
    s = by_report(df, a=num, n=1.0)
    return boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1])


def ratio(a: pd.Series, b: pd.Series, df: pd.DataFrame) -> Est:
    s = by_report(df, a=a, b=b)
    return boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1])


# ---------------------------------------------------------------- inputs

@dataclass
class Run:
    """One run's tables (the default, or a registered variant), with the report and narrator attributes."""
    name: str
    t: dict[str, pd.DataFrame]
    meta: pd.DataFrame
    rawi: pd.DataFrame
    books: pd.DataFrame
    thresholds: list[str] = field(default_factory=list)
    listed: dict[int, int] | None = None    # cluster key -> confirmed source group (P12)
    narrator_counts: pd.DataFrame | None = None

    def unit(self, table: str, unit: str) -> pd.DataFrame:
        d = self.t[table]
        return d[d["unit"] == unit] if len(d) else d


def region_of(text: str | None) -> str | None:
    """The region of the first listed place that has one (D113)."""
    regions = {p: r for r, ps in T.cfg()["regions"].items() for p in ps}
    for part in str(text or "").replace(",", "،").split("،"):
        r = regions.get(part.strip())
        if r:
            return r
    return None


def report_meta(con) -> pd.DataFrame:
    """Per report: law (more than half of its topic leaves, D112), narrow law, chapters, collection class."""
    c = T.cfg()
    leaf = con.sql("""
        WITH l1 AS (SELECT name, lft, rgt, tree_id FROM topics WHERE level = 1)
        SELECT t.group_id, l1.name AS chapter FROM topics t JOIN l1 ON t.tree_id = l1.tree_id
        AND t.lft BETWEEN l1.lft AND l1.rgt WHERE t.group_id IS NOT NULL""").df()
    g = leaf.groupby("group_id")["chapter"]
    m = pd.DataFrame({"law": g.agg(lambda x: x.isin(c["law_chapters"]).mean() > 0.5),
                      "law_narrow": g.agg(lambda x: x.isin(c["law_chapters_narrow"]).mean() > 0.5),
                      "chapters": g.agg(lambda x: sorted(set(x)))})
    rec = pd.read_parquet(paths.records_path(), columns=["group_id", "in_sahihayn", "in_sahih_class"])
    return m.join(rec.set_index("group_id"), how="outer")


def narrator_table(con, corpus) -> pd.DataFrame:
    r = con.sql("SELECT id AS rawi_id, nickname, rank_no, tabaka, death_year, iqama, is_stub FROM rawis").df()
    nar = corpus.narrators
    r["is_companion"] = [bool(nar.is_companion[i]) for i in r["rawi_id"]]
    r["region"] = [region_of(x) for x in r["iqama"]]
    return r.set_index("rawi_id")


def read_run(name: str, meta: pd.DataFrame, rawi: pd.DataFrame, books: pd.DataFrame, thresholds) -> Run | None:
    d = N.out_dir() if name == "default" else N.out_dir() / "variants" / name
    if not (d / "units.parquet").exists():
        return None
    return Run(name, {x: pd.read_parquet(d / f"{x}.parquet") for x in N.TABLES}, meta, rawi, books, list(thresholds))


def load_runs() -> list[Run]:
    con = data.views()
    corpus = load.corpus(con)
    meta, rawi = report_meta(con), narrator_table(con, corpus)
    books = pd.read_parquet(paths.OUT_DIR / "books.parquet").set_index("book_id")
    runs = [read_run(x, meta, rawi, books, corpus.scale.thresholds) for x in ["default", *T.cfg()["variants"]]]
    return [r for r in runs if r is not None]


# ---------------------------------------------------------------- common links (P1, P2)

def link_pairs(run: Run, unit: str, variant: str = "base", min_chains: int = 0) -> pd.DataFrame:
    """(unit, common link) pairs with the link's death year, generation, level, region and the report's class."""
    d = run.unit("links", unit)
    d = d[(d["variant"] == variant) & d["node"].str.startswith("r", na=False)].copy()
    if min_chains:
        u = run.unit("units", unit)
        keep = u.loc[u["n_dated"] >= min_chains, N.KEY]
        d = d.merge(keep, on=N.KEY)
    d["rawi_id"] = d["node"].str[1:].astype(int)
    d = d.join(run.rawi[["death_year", "tabaka", "is_companion", "region"]], on="rawi_id")
    return d.join(run.meta, on="group_id")


def p1(run: Run, unit: str = "G", variant: str = "base", min_chains: int = 0, law: str = "law") -> Est:
    d = link_pairs(run, unit, variant, min_chains)
    d = d[d["death_year"].notna() & d[law].notna()]
    L, late = d[law].astype(bool), d["death_year"] >= 100
    s = by_report(d, ll=L & late, ln=L, rl=~L & late, rn=~L)
    return boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3])


def _standardised(t: np.ndarray, k: int) -> np.ndarray:
    """Columns per stratum: (a hits, a n, b hits, b n). Σ w (a share − b share), w = the pooled n, over strata
    where both sides have someone."""
    t = t.reshape(len(t), k, 4)
    an, bn = t[..., 1], t[..., 3]
    both_ = (an > 0) & (bn > 0)
    w = np.where(both_, an + bn, 0)
    diff = np.where(both_, t[..., 0] / np.where(an > 0, an, 1) - t[..., 2] / np.where(bn > 0, bn, 1), 0)
    return (w * diff).sum(axis=1) / w.sum(axis=1)


def p2(run: Run, unit: str = "G", variant: str = "base", min_chains: int = 0, law: str = "law") -> tuple[Est, dict]:
    d = link_pairs(run, unit, variant, min_chains)
    d = d[~d["is_companion"].fillna(False).astype(bool) & d[law].notna()]
    known = d[d["region"].notna() & (d["tabaka"] >= 2)]
    L, iraq = known[law].astype(bool), known["region"] == "iraq"
    cols = {}
    for i, (lo, hi) in enumerate(BANDS):
        b = known["tabaka"].between(lo, hi)
        cols.update({f"{i}a": L & b & iraq, f"{i}b": L & b, f"{i}c": ~L & b & iraq, f"{i}d": ~L & b})
    s = by_report(known, **cols)
    est = boot(s.to_numpy(), lambda t: _standardised(t, len(BANDS)))
    info = {"links": len(d), "with_region": len(known), "coverage": len(known) / len(d) if len(d) else np.nan,
            "iraq_law": float(iraq[L].mean()) if L.any() else np.nan,
            "iraq_rest": float(iraq[~L].mean()) if (~L).any() else np.nan}
    return est, info


# ---------------------------------------------------------------- the random-order benchmark (P3, P4, P13)

def p3(run: Run, unit: str, threshold: str, cutoff: int, min_n: int = 0) -> Est:
    d = run.unit("draws", unit)
    if not len(d):
        return NAN
    a, b = f"moved_early_{threshold}", f"moved_draws_{threshold}"
    d = d[(d["cutoff"] == cutoff) & d[a].notna() & d[b].notna() & (d["n_routes"] >= min_n)]
    s = by_report(d, e=d[a].astype(float), r=d[b].astype(float), n=1.0)
    return boot(s.to_numpy(), lambda t: (t[:, 0] - t[:, 1]) / t[:, 2])


def p4(run: Run, unit: str, threshold: str, cutoff: int, opened: bool = False, min_n: int = 0,
       kind: str | None = None) -> Est:
    """`kind`: k (κ, scored), o (open) or h (the same-horizon benchmark, added after the first results, D117)."""
    d = run.unit("draws", unit)
    if not len(d):
        return NAN
    k = kind or ("o" if opened else "k")
    d = d[(d["cutoff"] == cutoff) & (d["n_routes"] >= min_n) & d[f"{k}_early_{threshold}"].notna()]
    return ratio(d[f"{k}_early_{threshold}"], d[f"{k}_draws_{threshold}"], d)


def p13(run: Run, cutoff: int) -> Est:
    d = run.unit("draws", "G")
    d = d[d["cutoff"] == cutoff] if len(d) else d
    return ratio(d["comp_early"], d["comp_draws"], d) if len(d) else NAN


def p13_distrusted(run: Run) -> Est:
    """Among chains that first attach a companion after 261, to a report attested by 261: those that carry a
    distrusted narrator."""
    j = run.unit("joins", "G")
    j = j[j["new_companion"].astype(bool) & (j["year"] > 261) & (j["first_year"] <= 261) & j["chain_distrusted"].notna()]
    return share(j["chain_distrusted"].astype(bool), j)


# ---------------------------------------------------------------- join classes (P5, P7, P8)

def joined(run: Run, unit: str, col: str = "cls", min_chains: int = 0) -> pd.DataFrame:
    j = run.unit("joins", unit)
    if min_chains:
        u = run.unit("units", unit)
        j = j.merge(u.loc[u["n_dated"] >= min_chains, N.KEY], on=N.KEY)
    return j[j[col].isin(MAIN)]


def p5_shares(run: Run, unit: str = "G", col: str = "cls", min_chains: int = 0) -> dict[str, Est]:
    j = joined(run, unit, col, min_chains)
    new = j[j[col].isin(NEW)]
    return {"above": share(new[col].isin(ABOVE), new), "down": share(j[col].isin(("a", "b")), j)}


def p5_rise(run: Run, unit: str = "G", col: str = "cls", min_chains: int = 0) -> Est:
    j = joined(run, unit, col, min_chains)
    quoting = set(run.books.index[run.books["quoting"].notna()])
    j = j[j[col].isin(NEW) & ~j["book_id"].isin(quoting)]
    late, early, above = j["year"] > 458, j["year"] <= 303, j[col].isin(ABOVE)
    s = by_report(j, la=late & above, ln=late, ea=early & above, en=early)
    return boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3])


def p7(run: Run, unit: str = "G", min_chains: int = 0, per_narrator: bool = False) -> tuple[Est, dict]:
    j = joined(run, unit, "cls", min_chains)
    j = j[j["cls"].isin(ABOVE)]
    m = j[j["x_distrusted"].notna()]
    info = {"chains": len(j), "matched": len(m)}
    if per_narrator:
        s = by_report(m, xb=m["x_bad"], xn=m["x_n"], eb=m["e_bad"], en=m["e_n"])
    else:
        s = by_report(m, xb=m["x_distrusted"].astype(float), xn=1.0, eb=m["e_distrusted"].astype(float), en=1.0)
    return boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3]), info


def p8(run: Run, unit: str = "G", min_chains: int = 0, controlled: bool = True) -> tuple[Est, Est]:
    """(late-appearing share in c+d+e minus b, distrusted share of the late-appearing in c+d+e)."""
    j = joined(run, unit, "cls", min_chains)
    late, n = ("n_dead_late", "n_dead") if controlled else ("n_late", "n_named")
    up, dn = j["cls"].isin(ABOVE), j["cls"] == "b"
    s = by_report(j, ul=j[late] * up, un=j[n] * up, dl=j[late] * dn, dn=j[n] * dn)
    diff = boot(s.to_numpy(), lambda t: t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3])
    u = j[up]
    return diff, ratio(u["n_dead_late_distrusted"], u["n_dead_late"], u)


def p9(run: Run) -> tuple[dict[str, Est], dict]:
    d = run.t["tabarani"]
    if not len(d):
        return {"above": NAN, "down": NAN, "distrusted": NAN}, {"listed": 0}
    info = {"listed": len(d), "claims": int(d["claim_id"].nunique()),
            "unclassed": d.loc[~d["cls"].isin(N.CLASSES), "cls"].value_counts().to_dict()}
    d = d[d["cls"].isin(N.CLASSES)].drop_duplicates("sanad_id")
    info["chains"] = len(d)
    info["classes"] = d["cls"].value_counts().to_dict()
    m = d[d["cls"].isin(MAIN)]
    return {"above": share(m["cls"].isin(ABOVE), m), "down": share(m["cls"].isin(("a", "b")), m),
            "distrusted": share(d["new_distrusted"].fillna(False).astype(bool), d)}, info


# ---------------------------------------------------------------- growth by class (P6)

def p6(run: Run, unit: str, threshold: str, kappa: str = "cut", classes=ABOVE) -> Est:
    """The share of the total class gains that comes from `classes`."""
    g = run.unit("gains", unit)
    g = g[(g["threshold"] == threshold) & (g["kappa"] == kappa)]
    return ratio(g["gain"].where(g["cls"].isin(classes), 0), g["gain"], g)


def p6_loss(run: Run, unit: str, threshold: str, kappa: str = "cut") -> pd.Series:
    g = run.unit("gains", unit)
    g = g[(g["threshold"] == threshold) & (g["kappa"] == kappa)]
    return g.groupby("cls")[["gain", "loss", "n"]].sum()


def p6_growth(run: Run, unit: str, kappa: str = "cut") -> tuple[dict[str, Est], Est]:
    """(G at each threshold, G_thiqa_up / G_all)."""
    g = run.unit("gains", unit)
    g = g[g["kappa"] == kappa].drop_duplicates(N.KEY + ["threshold"])
    out = {}
    for t in run.thresholds:
        x = g[g["threshold"] == t]
        s = by_report(x, e=x["early"], f=x["full"])
        out[t] = boot(s.to_numpy(), lambda v: 1 - v[:, 0] / v[:, 1])
    a = g[g["threshold"] == "all"].set_index(N.KEY)
    q = g[g["threshold"] == "thiqa_up"].set_index(N.KEY)
    x = a[["early", "full"]].join(q[["early", "full"]].add_suffix("_q")).reset_index()
    s = by_report(x, e=x["early"], f=x["full"], eq=x["early_q"], fq=x["full_q"])
    r = boot(s.to_numpy(), lambda v: (1 - v[:, 2] / v[:, 3]) / (1 - v[:, 0] / v[:, 1]))
    return out, r


# ---------------------------------------------------------------- dives (P10)

def period(y: pd.Series) -> pd.Series:
    return pd.cut(y, [-1] + [hi for _, hi in PERIODS], labels=False)


def routes_of(run: Run, unit: str, min_chains: int = 0) -> pd.DataFrame:
    d = run.unit("routes", unit)
    if min_chains and len(d):
        u = run.unit("units", unit)
        d = d.merge(u.loc[u["n_dated"] >= min_chains, N.KEY], on=N.KEY)
    return d


def p10_trust(run: Run, unit: str = "G", min_chains: int = 0) -> tuple[Est, Est]:
    """(distrusted share of dives minus through routes, by period, weighted to the dives; that share of dives)."""
    d = routes_of(run, unit, min_chains)
    d = d[d["kind"].isin(("dive", "through")) & d["distrusted"].notna()] if len(d) else d
    if not len(d):
        return NAN, NAN
    p, dive, bad = period(d["year"]), d["kind"] == "dive", d["distrusted"].astype(bool)
    cols = {}
    for i in range(len(PERIODS)):
        q = p == i
        cols.update({f"{i}a": q & dive & bad, f"{i}b": q & dive, f"{i}c": q & ~dive & bad, f"{i}d": q & ~dive})
    s = by_report(d, **cols)

    def f(t):
        t = t.reshape(len(t), len(PERIODS), 4)
        dn, tn = t[..., 1], t[..., 3]
        w = np.where((dn > 0) & (tn > 0), dn, 0)
        diff = t[..., 0] / np.where(dn > 0, dn, 1) - t[..., 2] / np.where(tn > 0, tn, 1)
        return (w * diff).sum(axis=1) / w.sum(axis=1)

    dv = d[dive]
    return boot(s.to_numpy(), f), share(dv["distrusted"].astype(bool), dv)


def p10_strands(run: Run, unit: str = "G", min_chains: int = 0) -> Est:
    d = routes_of(run, unit, min_chains)
    d = d[d["kind"] == "dive"] if len(d) else d
    return share(d["single_strand"].astype(bool), d) if len(d) else NAN


def p10_date(run: Run, unit: str = "G", min_chains: int = 0) -> Est:
    """The dives' median first-written year minus the through routes', resampling reports."""
    d = routes_of(run, unit, min_chains)
    d = d[d["kind"].isin(("dive", "through"))] if len(d) else d
    if not len(d) or d["kind"].nunique() < 2:
        return NAN
    codes, groups = pd.factorize(d["group_id"])
    W = _weights(len(groups))
    parts = []
    for kind in ("dive", "through"):
        m = (d["kind"] == kind).to_numpy()
        y = d["year"].to_numpy()[m]
        order = np.argsort(y, kind="stable")
        y, c = y[order], codes[m][order]
        point = float(np.median(y))
        cw = np.cumsum(W[:, c], axis=1)
        idx = (cw >= cw[:, -1:] / 2).argmax(axis=1)
        parts.append((point, y[idx]))
    reps = parts[0][1] - parts[1][1]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return Est(parts[0][0] - parts[1][0], float(lo), float(hi), len(groups))


def p10_books(run: Run, unit: str = "G", books: tuple[int, ...] = ODD_BOOKS) -> Est:
    """The dive rate of `books` over that of the other books dated 280-405 (never any of ODD_BOOKS)."""
    d = routes_of(run, unit)
    if not len(d):
        return NAN
    y = d["book_id"].map(run.books["year"]).astype(float)
    named, dive = d["book_id"].isin(books), d["kind"] == "dive"
    other = ~d["book_id"].isin(ODD_BOOKS) & y.between(280, 405)
    s = by_report(d, nd=named & dive, n=named, od=other & dive, o=other)
    return boot(s.to_numpy(), lambda t: (t[:, 0] / t[:, 1]) / (t[:, 2] / t[:, 3]))


# ---------------------------------------------------------------- the filter (P11)

def _rank(x: np.ndarray) -> np.ndarray:
    return pd.Series(x).rank().to_numpy()


def spearman(x, y, control=None) -> float:
    x, y = _rank(np.asarray(x, float)), _rank(np.asarray(y, float))
    if control is not None:
        c = _rank(np.asarray(control, float))
        A = np.column_stack([np.ones_like(c), c])
        x = x - A @ np.linalg.lstsq(A, x, rcond=None)[0]
        y = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    sx, sy = x.std(), y.std()
    return float(((x - x.mean()) * (y - y.mean())).mean() / (sx * sy)) if sx > 0 and sy > 0 else np.nan


def rho(df: pd.DataFrame, x: str, y: str, control: str | None = None) -> Est:
    """Spearman's ρ (partial on `control`'s rank when given), resampling narrators."""
    d = df.dropna(subset=[c for c in (x, y, control) if c])
    if len(d) < 3:
        return NAN
    cols = [d[c].to_numpy(float) for c in (x, y, control) if c]
    rng = np.random.default_rng([SEED, len(d)])
    reps = []
    for _ in range(BOOT):
        i = rng.integers(0, len(d), len(d))
        reps.append(spearman(*[c[i] for c in cols]))
    lo, hi = np.nanpercentile(reps, [2.5, 97.5])
    return Est(spearman(*cols), float(lo), float(hi), len(d))


def filter_table(run: Run) -> pd.DataFrame:
    """One row per narrator: level, reports on an oral route, students, solitude rate, cut-vertex rate."""
    s = run.t["solitude"]
    st = s.groupby("student").agg(links=("only", "size"), only=("only", "sum"))
    reports = pd.concat([s[["student", "group_id"]].rename(columns={"student": "r"}),
                         s[["teacher", "group_id"]].rename(columns={"teacher": "r"})]).drop_duplicates()
    out = pd.DataFrame({"reports": reports.groupby("r").size()})
    out["students"] = s.groupby("teacher")["student"].nunique()
    out["students"] = out["students"].fillna(0)
    out["solitude"] = st["only"] / st["links"]
    out["log_reports"] = np.log(out["reports"])
    out = out.join(run.rawi[["rank_no", "tabaka", "is_companion", "nickname"]])
    p = paths.OUT_DIR / "narrators.parquet"
    n = run.narrator_counts
    if n is None and p.exists():
        n = pd.read_parquet(p, columns=["rawi_id", "groups_on_path", "groups_cut_all"]).set_index("rawi_id")
    if n is not None:
        out["cut_rate"] = n["groups_cut_all"] / n["groups_on_path"].where(n["groups_on_path"] > 0)
    out = out[~out["is_companion"].fillna(True).astype(bool) & out["rank_no"].between(2, 12) & (out["reports"] >= 5)]
    return out


def p11(run: Run) -> dict[str, Est]:
    f = filter_table(run)
    out = {
        "reports": rho(f, "rank_no", "reports"),
        "students": rho(f, "rank_no", "students"),
        "students_partial": rho(f, "rank_no", "students", "log_reports"),
        "solitude": rho(f, "rank_no", "solitude"),
        "solitude_partial": rho(f, "rank_no", "solitude", "log_reports"),
    }
    if "cut_rate" in f:
        out["cut_rate"] = rho(f, "rank_no", "cut_rate")
        out["cut_rate_partial"] = rho(f, "rank_no", "cut_rate", "log_reports")
    td = tadlis_table()
    out["tadlis"] = rho(td, "tier", "muanan_share")
    if len(td):                              # added after the results (D118): generation explains much of «عن»
        out["tadlis_partial"] = rho(td.join(run.rawi["tabaka"]), "tier", "muanan_share", "tabaka")
    return out


def tadlis_table(min_words: int = 10) -> pd.DataFrame:
    """Ibn Hajar's tier against the measured share of «عن» (narrators with at least `min_words` known words)."""
    from itibar import mudallisin
    p = paths.OUT_DIR / "narrators.parquet"
    if not p.exists():
        return pd.DataFrame(columns=["tier", "muanan_share", "incoming_word_known"])
    n = pd.read_parquet(p, columns=["rawi_id", "muanan_share", "incoming_word_known", "nickname"]).set_index("rawi_id")
    n["tier"] = pd.Series({k: float(v) for k, v in mudallisin.confirmed_tiers().items()})
    return n[n["tier"].between(1, 5) & n["muanan_share"].notna() & (n["incoming_word_known"] >= min_words)]


# ---------------------------------------------------------------- the lists (P12)

def list_groups() -> list[int]:
    from itibar import lists
    return sorted({g for gs in lists.confirmed().values() for g in gs})


def lists_waiting() -> list[tuple[str, str]]:
    """(list, entry) of the list entries still waiting for the reviewer (lists/confirmed.csv)."""
    import csv
    with open(paths.ROOT / "lists" / "confirmed.csv", encoding="utf-8") as f:
        return [(r["list"], r["entry"]) for r in csv.DictReader(f) if r["status"] == "needs_review"]


def p12(run: Run) -> dict:
    u = run.unit("units", "G")
    if run.listed is None:
        u = u[u["group_id"].isin(list_groups())]
    else:
        u = u[u["group_id"].isin(run.listed)].assign(group_id=lambda d: d["group_id"].map(run.listed))
    out: dict = {"n": u["group_id"].nunique()}
    if not len(u):
        return {**out, "lost_saduq": NAN, "lost_thiqa": NAN, "by261": {}, "by261_cut": {}}
    for k in ("saduq", "thiqa"):
        s = by_report(u, k=u[f"k_{k}_up_all"], a=u["k_all_all"])
        out[f"lost_{k}"] = boot(s.to_numpy(), lambda t: 1 - t[:, 0] / t[:, 1])
    out["by261"] = {t: ratio(u[f"o_{t}_261"], u[f"o_{t}_all"], u) for t in run.thresholds}
    out["by261_cut"] = {t: ratio(u[f"k_{t}_261"], u[f"k_{t}_all"], u) for t in run.thresholds}
    return out


# ---------------------------------------------------------------- scoring (§3-§4)

def _all(xs) -> Tri:
    return both(*xs)


def evaluate(run: Run) -> tuple[list[dict], list[dict]]:
    """(statistics, scores) of every test on one run."""
    stats: list[dict] = []
    scores: list[dict] = []
    cuts = [int(x) for x in T.cfg()["rarefaction"]["cutoffs"]]
    ths = run.thresholds

    def stat(test: str, name: str, e: Est, unit: str = "G", threshold: str = "", cutoff: int | None = None) -> Est:
        stats.append({"run": run.name, "test": test, "stat": name, "unit": unit, "threshold": threshold,
                      "cutoff": cutoff or 0, "point": e.point, "lo": e.lo, "hi": e.hi, "n": e.n})
        return e

    def put(test: str, part: str, per_unit: dict[str, tuple[dict[str, Tri], int]], floor: int = MIN_REPORTS) -> None:
        for acc in ("S", "R", "C"):
            got = {}
            for unit, (claims, n) in per_unit.items():
                got[unit] = score(claims[acc], n, floor) if acc in claims else "none"
            scores.append({"run": run.name, "test": test, "part": part, "account": acc, "G": got.get("G"),
                           "K": got.get("K"), "score": combine(got.get("G", "none"), got.get("K"))})

    # P1, P2: common links
    per: dict = {}
    for u in ("G", "K"):
        e = stat("P1", "law − rest, share dying ≥ 100", p1(run, u), u, "all")
        for t in ths[1:]:
            stat("P1", "law − rest, share dying ≥ 100", p1(run, u, t), u, t)
        per[u] = ({"S": e.higher(SHARE), "R": e.same(SHARE)}, e.n)
    put("P1", "law", per)
    per = {}
    for u in ("G", "K"):
        e, _ = p2(run, u)
        stat("P2", "law − rest, share in Iraq (standardised)", e, u, "all")
        for t in ths[1:]:
            stat("P2", "law − rest, share in Iraq (standardised)", p2(run, u, t)[0], u, t)
        per[u] = ({"S": e.higher(SHARE), "R": e.same(SHARE)}, e.n)
    put("P2", "iraq", per)

    # P3, P4: against random recording order
    for test, fn, margin, null in (("P3", p3, SHARE, 0.0), ("P4", p4, RATIO, 1.0)):
        per = {}
        for u in ("G", "K"):
            up: dict = {}
            ns = []
            for t in ths:
                for c in cuts:
                    e = stat(test, "moved, early − draws" if test == "P3" else "κ, early ÷ draws", fn(run, u, t, c), u, t, c)
                    up[t, c] = e.higher(margin, null) if test == "P3" else e.lower(margin, null)
                    ns.append(e.n)
                    if test == "P4":
                        stat(test, "open κ, early ÷ draws", p4(run, u, t, c, opened=True), u, t, c)
                        stat(test, "same-horizon κ, early ÷ draws (added after the results)",
                             p4(run, u, t, c, kind="h"), u, t, c)
            every = _all(up.values())
            none_ = _all(neg(x) for x in up.values())
            at = lambda th: [up[th, c] for c in cuts]                       # noqa: E731
            per[u] = ({"S": every, "R": none_, "C": both(*at("all"), *(neg(x) for x in at("thiqa_up")))}, min(ns))
        put(test, "benchmark", per)

    # P5: where later chains join
    per = {}
    for u in ("G", "K"):
        sh = p5_shares(run, u)
        rise = stat("P5", "c+d+e share, >458 − ≤303", p5_rise(run, u), u)
        stat("P5", "c+d+e of b–e", sh["above"], u)
        stat("P5", "a+b of a–e", sh["down"], u)
        dep = p5_shares(run, u, "cls_departure")
        stat("P5", "c+d+e of b–e, by departure", dep["above"], u)
        stat("P5", "a+b of a–e, by departure", dep["down"], u)
        per[u] = ({"S": sh["above"].above(0.5), "R": sh["down"].above(0.5), "C": rise.higher(SHARE)}, sh["down"].n)
    put("P5", "joins", per)

    # P6: which classes the growth comes from
    per = {}
    for u in ("G", "K"):
        G, r = p6_growth(run, u)
        up_, dn_ = {}, {}
        for t in ths:
            up_[t] = stat("P6", "gain from c+d+e", p6(run, u, t), u, t)
            dn_[t] = stat("P6", "gain from b", p6(run, u, t, classes=("b",)), u, t)
            stat("P6", "open gain from c+d+e", p6(run, u, t, "open"), u, t)
            stat("P6", "growth G", G[t], u, t)
        stat("P6", "G thiqa_up ÷ G all", r, u)
        stat("P6", "open G thiqa_up ÷ G all", p6_growth(run, u, "open")[1], u)
        per[u] = ({"S": both(*(up_[t].above(0.5) for t in ths), r.at_least(0.80)),
                   "R": _all(dn_[t].above(0.5) for t in ths),
                   "C": both(up_["all"].above(0.5), r.at_most(0.50))}, r.n)
    put("P6", "gain", per)

    # P7, P8: who carries the new routes
    per = {}
    for u in ("G", "K"):
        e = stat("P7", "distrusted, new − early, same generations", p7(run, u)[0], u)
        stat("P7", "distrusted narrators, new − early", p7(run, u, per_narrator=True)[0], u)
        h = e.higher(SHARE)
        per[u] = ({"S": h, "R": e.same(SHARE), "C": h}, e.n)
    put("P7", "reliability", per)
    per = {}
    for u in ("G", "K"):
        e, who = p8(run, u)
        stat("P8", "late-appearing, c+d+e − b", e, u)
        stat("P8", "late-appearing, c+d+e − b, uncontrolled", p8(run, u, controlled=False)[0], u)
        stat("P8", "distrusted share of the late-appearing", who, u)
        h = e.higher(SHARE)
        per[u] = ({"S": h, "R": e.same(SHARE), "C": both(h, who.above(0.5))}, e.n)
    put("P8", "late_appearing", per)

    # P9: the chains that break al-Tabarani's claims
    e9, _ = p9(run)
    stat("P9", "c+d+e of a–e", e9["above"])
    stat("P9", "a+b of a–e", e9["down"])
    stat("P9", "distrusted new narrator", e9["distrusted"])
    put("P9", "after_tabarani", {"G": ({"S": e9["above"].above(0.5), "R": e9["down"].above(0.5),
                                        "C": e9["distrusted"].above(0.5)}, e9["distrusted"].n)})

    # P10: dives, each part scored on its own
    per = {}
    for u in ("G", "K"):
        e, bad = p10_trust(run, u)
        stat("P10", "distrusted, dives − through, by period", e, u)
        stat("P10", "distrusted share of dives", bad, u)
        h = e.higher(SHARE)
        per[u] = ({"S": h, "R": e.same(SHARE), "C": both(h, bad.above(0.5))}, bad.n)
    put("P10", "reliability", per)
    per = {}
    for u in ("G", "K"):
        e = stat("P10", "dives that are single strands", p10_strands(run, u), u)
        per[u] = ({"S": e.above(0.5)}, e.n)
    put("P10", "single_strands", per)
    per = {}
    for u in ("G", "K"):
        e = stat("P10", "median year, dives − through", p10_date(run, u), u)
        per[u] = ({"S": e.higher(YEARS)}, e.n)
    put("P10", "date", per)
    per = {}
    for u in ("G", "K"):
        e = stat("P10", "dive rate, named books ÷ others", p10_books(run, u), u)
        per[u] = ({"C": e.higher(RATIO, 1.0)}, e.n)
    put("P10", "books", per)

    # P11: the filter
    e11 = p11(run)
    for k, e in e11.items():
        label = {"tadlis": "ρ(tadlīs tier, share of «عن»)",
                 "tadlis_partial": "ρ(tadlīs tier, share of «عن»), given generation (added after the results)"}
        stat("P11", label.get(k, f"ρ(level, {k})"), e, "narrators")
    a, b, c = e11["students_partial"], e11["solitude_partial"], e11["tadlis"]
    claims = {"C": both(a.lower(RHO), b.higher(RHO), c.higher(RHO)),
              "S": both(a.same(RHO), b.same(RHO), c.same(RHO))}
    put("P11", "filter", {"G": (claims, min(a.n, b.n, c.n))}, floor=MIN_NARRATORS)

    # P12: the mutawatir lists
    e12 = p12(run)
    stat("P12", "multiplicity lost at saduq_up", e12["lost_saduq"], threshold="saduq_up")
    stat("P12", "multiplicity lost at thiqa_up", e12["lost_thiqa"], threshold="thiqa_up")
    for t, e in e12["by261"].items():
        stat("P12", "open κ by 261 ÷ all books", e, threshold=t)
        stat("P12", "κ by 261 ÷ all books", e12["by261_cut"][t], threshold=t)
    bt = e12["by261"]
    claims = {"C": e12["lost_saduq"].above(0.5)}
    if bt:
        claims["S"] = _all(neg(e.above(0.5)) for e in bt.values())
        claims["R"] = _all(e.above(0.5) for e in bt.values())
    put("P12", "lists", {"G": (claims, e12["n"])})

    # P13: new companions
    up = {cut: stat("P13", "companions, early ÷ draws", p13(run, cut), cutoff=cut) for cut in cuts}
    dis = stat("P13", "distrusted, chains first attaching a companion after 261", p13_distrusted(run))
    low = [e.lower(RATIO, 1.0) for e in up.values()]
    put("P13", "companions", {"G": ({"S": _all(low), "R": _all(neg(x) for x in low),
                                     "C": both(_all(low), dis.above(0.5))}, min(e.n for e in up.values()))})
    return stats, scores


def main() -> None:
    runs = load_runs()
    S, Z = [], []
    for r in runs:
        a, b = evaluate(r)
        S += a
        Z += b
        print(f"{r.name}: {len(a)} statistics, {len(b)} scores", flush=True)
    d = N.out_dir()
    pd.DataFrame(S).to_parquet(d / "stats.parquet", index=False)
    pd.DataFrame(Z).to_parquet(d / "scores.parquet", index=False)


if __name__ == "__main__":
    main()
