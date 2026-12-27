"""Do new sayings run out as fast as they should?

A *saying* is a group of reports that say the same thing in nearly the same words, whichever companion they come from. Two
other ways of counting stand beside it: by theme, and by theme and companion (`report`). A book counts once for its
compiler, however many chains it has, and a chain that hands on an earlier book is left out. From the sayings that the books so far have once and twice, the forecast gives the
share of the next books' sayings that should already be known. The count says how many were. Later books are not a random
draw from the same stock, so the difference is set against the same sum after dates were dealt out again among compilers of
similar size, never against zero."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from itibar import data, paths
from itibar.traces import base

BANDS = ("trusted", "accepted", "weak", "broken", "rejected")


def cfg() -> dict:
    return base.cfg("sayings")


@dataclass
class Record:
    """The dated chains of one half that stand on hearing. `e` has a row per chain; `men` its narrators without the
    compiler himself, the one nearest the book first."""
    half: str | None
    e: pd.DataFrame
    men: dict[int, tuple[int, ...]]
    level: dict[int, int]


def band_of(men, level) -> str:
    named = [level.get(m, 0) or 9 for m in men if m not in base.NOBODY]
    m = max(named, default=9)
    if m >= 10:
        return "rejected"
    if len(named) < len(men) or not men:
        return "broken"
    return next(b for b, (lo, hi) in cfg()["bands"].items() if lo <= m <= hi)


UNKNOWN = frozenset({7, 9})


def worst(r, sanad_id: int) -> int:
    """The source's level of a chain's weakest named man; an undescribed man counts as unknown."""
    return max((r.level.get(m, 0) or 9 for m in r.men.get(sanad_id, ()) if m not in base.NOBODY), default=9)


def subjects(con) -> dict[str, set[int]]:
    def under(ids):
        return {int(g) for (g,) in con.execute("""
            SELECT DISTINCT b.group_id FROM topics a JOIN topics b ON b.tree_id = a.tree_id AND b.lft BETWEEN a.lft AND a.rgt
            WHERE a.id IN (SELECT unnest(?)) AND b.group_id IS NOT NULL""", [ids]).fetchall()}
    c = cfg()
    out = {k: under(v) for k, v in c["subjects"].items()}
    out["law"] -= under(c["not_law"])
    return out


def record(half: str | None, con=None, copied: bool = False) -> Record:
    """`half` A or B, or None for the whole. With `copied`, chains that hand on an earlier book stay in."""
    con = con or data.views()
    con.execute(f"SET threads={base.THREADS}")
    units, books = (str(paths.OUT_DIR / p) for p in ("network_units/chains.parquet", "books.parquet"))
    e = con.execute(f"""
        WITH u AS (SELECT sanad_id, min(cluster_id) AS saying, any_value(group_id) AS theme, any_value(book_id) AS book,
                          any_value(passage_rawi) AS passage FROM read_parquet(?) WHERE unit = 'C' GROUP BY 1)
        SELECT u.*, b.year, coalesce(b.compiler_rawi, -u.book) AS compiler, b.genre FROM u
        JOIN read_parquet(?) b ON b.book_id = u.book WHERE b.year IS NOT NULL {'' if copied else 'AND u.passage IS NULL'}
        ORDER BY 1""", [units, books]).df()
    if half:
        at = {q: base.half_of(q) == half for q in e["saying"].unique()}
        e = e[e["saying"].map(at)].reset_index(drop=True)
    # a compiler with several books dated apart stands at the middle one
    e["year"] = e["compiler"].map(e.drop_duplicates("book").groupby("compiler")["year"].median()).astype(float)
    con.register("wanted", e[["sanad_id"]])
    rows = con.execute("SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis JOIN wanted USING (sanad_id) "
                       "GROUP BY 1").fetchall()
    con.unregister("wanted")
    level = {int(i): int(n or 0) for i, n in con.execute("SELECT id, rank_no FROM rawis").fetchall()}
    at, men = dict(zip(e["sanad_id"], e["compiler"])), {}
    for s, v in rows:
        men[int(s)] = tuple(v[1:] if v[0] == at[s] else v)
    # the same theme from the same companion, whatever the words: the grouping by wording splits many of these
    last = [(men.get(s) or (0,))[-1] for s in e["sanad_id"]]
    e["companion"] = [m if level.get(m) == 1 else 0 for m in last]
    e["report"] = e["theme"].astype(str) + "-" + e["companion"].astype(str)
    e["band"] = [band_of(men.get(s, ()), level) for s in e["sanad_id"]]
    return Record(half, e, men, level)


# --- the forecast and the count ---

class Books:
    """Compilers and the sayings (or themes) they have, one vote each."""

    def __init__(self, e: pd.DataFrame, unit: str = "saying", sizes: pd.Series | None = None):
        p = e[["compiler", unit, "year"]].drop_duplicates(["compiler", unit])
        c = p.groupby("compiler").agg(year=("year", "first"), n=(unit, "size"))
        self.year, self.n = c["year"].to_numpy(float), c["n"].to_numpy(float)
        self.ci = pd.Categorical(p["compiler"], categories=c.index).codes.astype(np.int64)
        self.qi, self.units = pd.factorize(p[unit])
        size = c["n"] if sizes is None else c.index.map(sizes)
        self.order = np.lexsort((c.index, np.asarray(size, float)))
        self.compilers = c.index.to_numpy()

    def dealt(self, rng) -> np.ndarray:
        """The compilers' years dealt out again among those of similar size."""
        y, k = self.year.copy(), cfg()["block"]
        for i in range(0, len(self.order), k):
            b = self.order[i:i + k]
            y[b] = self.year[rng.permutation(b)]
        return y

    def tally(self, year: np.ndarray, at: float, window: float) -> tuple[int, int, int, int, int]:
        """n, f1, f2 up to `at`; the next window's entries that are known, and all of them."""
        a = year[self.ci]
        f = np.bincount(self.qi[a <= at], minlength=len(self.units))
        nx = self.qi[(a > at) & (a <= at + window)]
        return int(f.sum()), int((f == 1).sum()), int((f == 2).sum()), int((f[nx] > 0).sum()), len(nx)

    def known(self, at: float, window: float, draws: int = 1000) -> dict:
        """The count again with the window's compilers drawn afresh."""
        a = self.year[self.ci]
        had = np.bincount(self.qi[a <= at], minlength=len(self.units)) > 0
        m = (a > at) & (a <= at + window)
        g = pd.DataFrame({"c": self.ci[m], "k": had[self.qi[m]]}).groupby("c")["k"].agg(["sum", "size"]).to_numpy(float)
        i = np.random.default_rng(6).integers(0, len(g), (draws, len(g)))
        return base.interval(float(g[:, 0].sum() / g[:, 1].sum()), g[i, 0].sum(1) / g[i, 1].sum(1))


def forecast(n, f1, f2):
    """The share of the next entries that should be known already (Good and Turing's, as Chao and Jost refine it)."""
    n, f1, f2 = (np.asarray(x, float) for x in (n, f1, f2))
    with np.errstate(divide="ignore", invalid="ignore"):
        a = (n - 1) * f1
        return 1 - f1 / n * np.where(f1 > 0, a / (a + 2 * f2), 0)


def compare(b: Books, at: float, dealt: list[np.ndarray], window: float | None = None) -> dict | None:
    window = window or cfg()["window"]

    def gap(y):
        n, f1, f2, k, m = b.tally(y, at, window)
        return (forecast(n, f1, f2), k / m, n, m) if n > 1 and m else (np.nan,) * 4
    c, k, n, m = gap(b.year)
    if not m or np.isnan(k):
        return None
    g = np.array([(lambda r: r[1] - r[0])(gap(y)) for y in dealt])
    g = g[~np.isnan(g)]
    return {"after": at, "forecast": round(float(c), 4), "count": round(float(k), 4), "known": b.known(at, window), "past": int(n), "next": int(m),
            "gap": round(float(k - c), 4), "shuffled_gap": round(float(g.mean()), 4),
            "shuffled_low": round(float(np.quantile(g, .025)), 4), "shuffled_high": round(float(np.quantile(g, .975)), 4),
            "below": round(float((g > k - c).mean()), 4)}


def by_band(e: pd.DataFrame, bands=BANDS, unit="saying", shuffles=None, seed=1, after=None) -> dict:
    """`below` is the share of shuffles whose gap is higher than the real one: 0.975 or more means that fewer sayings were
    known than nearly every shuffle has."""
    sizes = e.drop_duplicates(["compiler", unit]).groupby("compiler").size()
    out = {}
    for b in bands:
        x = Books(e[e["band"].eq(b)] if b != "all" else e, unit, sizes)
        rng = np.random.default_rng(seed)
        dealt = [x.dealt(rng) for _ in range(shuffles or cfg()["shuffles"])]
        out[b] = [r for r in (compare(x, Y, dealt) for Y in after or cfg()["after"]) if r]
    return out


# --- planted inventions ---

def planted(e: pd.DataFrame, band: str = "trusted", after=None, seed: int = 11) -> list[dict]:
    """The smallest share of invented sayings the forecast would have noticed nine times in ten, for an inventor who works
    at a steady rate, a rising one, or only in the window after the date. An invented saying is new and nobody finds it again.
    The worlds are the real books with their dates dealt out again, so nothing is new in them that should not be."""
    c = cfg()["plant"]
    sizes = e.drop_duplicates(["compiler", "saying"]).groupby("compiler").size()
    b = Books(e[e["band"] == band], "saying", sizes)
    rng = np.random.default_rng(seed)
    W, D = [b.dealt(rng) for _ in range(c["worlds"])], [b.dealt(rng) for _ in range(150)]
    win, out = cfg()["window"], []
    for Y in after or cfg()["after"]:
        def tallies(ys):
            return np.array([b.tally(y, Y, win) for y in ys], float), np.array([y <= Y for y in ys], float), \
                np.array([(y > Y) & (y <= Y + win) for y in ys], float)
        (tw, pw, nw), (td, pd_, nd) = tallies(W), tallies(D)

        def gaps(t, more_past, more_next):
            n, f1, f2, k, m = t.T
            with np.errstate(divide="ignore", invalid="ignore"):
                return k / (m + more_next) - forecast(n + more_past, f1 + more_past, f2)
        for how in ("steady", "rising", "burst"):
            curve, least = [], None
            for s in c["shares"]:
                hit = []
                for i, y in enumerate(W):
                    r = {"steady": np.full(len(y), s), "burst": np.where((y > Y) & (y <= Y + win), s, 0.),
                         "rising": s * np.clip((y - c["rising_from"]) / (Y + win - c["rising_from"]), 0, 1)}[how]
                    a = r / (1 - r) * b.n
                    real = gaps(tw[i:i + 1], pw[i] @ a, nw[i] @ a)[0]
                    g = gaps(td, pd_ @ a, nd @ a)
                    hit.append(real < np.nanquantile(g, .025))
                curve.append((s, round(float(np.mean(hit)), 3)))
                if hit and np.mean(hit) >= .9 and least is None:
                    least = s
            out.append({"after": Y, "band": band, "how": how, "least": least, "caught": curve})
    return out


# --- the same test without this or that ---

def variants(r: Record, con=None, shuffles: int = 150) -> dict:
    """The trusted and the weak chains again: theme by theme; without the books that collect oddities; without the
    collections of a region's or a man's teachers; by subject; and without each part of the world in turn."""
    from itibar.traces import people
    con = con or data.views()
    key, e = base.key.cfg(), r.e
    two = ("trusted", "weak")
    out = {"by_theme": by_band(e, two, "theme", shuffles),
           "no_oddities": by_band(e[~e["book"].isin(key["oddity_books"])], two, shuffles=shuffles),
           "no_regional": by_band(e[~e["genre"].isin(cfg()["regional"])], two, shuffles=shuffles),
           "any_chain": by_band(e, ("all",), shuffles=shuffles)}
    # chains whose weakest man is only unknown, and chains with a man known to be weak
    split = e["band"].where(e["band"] != "weak", ["unknown" if worst(r, s) in UNKNOWN else "faulty" for s in e["sanad_id"]])
    out["weak_by_kind"] = by_band(e.assign(band=split), ("unknown", "faulty"), shuffles=shuffles)
    for k, g in subjects(con).items():
        out[k] = by_band(e[e["theme"].isin(g)], two, shuffles=shuffles)
    where = people.table(con)["region"]
    at = e["compiler"].map(where)
    at = at.replace({"kufa": "iraq", "basra": "iraq", "medina": "hijaz", "mecca": "hijaz", "yemen": "hijaz"})
    for k in ("iraq", "east", "hijaz", "syria", "egypt"):
        out[f"no_{k}"] = by_band(e[at != k], ("trusted",), shuffles=shuffles)
    return out


def lean(r: Record, at: float = 360, band: str = "trusted", top: int = 3, shuffles: int = 300) -> dict:
    """Who makes the late lean: each compiler of the window, what he adds, and the sum without the three who add the most;
    then without each kind of book."""
    x, win = r.e[r.e["band"] == band], cfg()["window"]
    had = set(x.loc[x["year"] <= at, "saying"])
    nx = x[(x["year"] > at) & (x["year"] <= at + win)].drop_duplicates(["compiler", "saying"])
    nx = nx.assign(new=~nx["saying"].isin(had))
    t = nx.groupby("compiler").agg(year=("year", "first"), sayings=("saying", "size"), new=("new", "sum")).reset_index()
    t["share_new"] = (t["new"] / t["sayings"]).round(4)
    t = t.sort_values(["new", "compiler"], ascending=[False, True])
    who = t["compiler"].tolist()[:top]
    g = nx.groupby("genre").agg(sayings=("saying", "size"), new=("new", "sum")).reset_index().sort_values("new", ascending=False)
    out = {"after": at, "compilers": len(t), "new": int(t["new"].sum()), "top": t.head(12).to_dict("records"),
           "top_share_of_new": round(float(t["new"].head(top).sum() / max(t["new"].sum(), 1)), 4),
           "genres": g.to_dict("records"),
           "whole": by_band(r.e, (band,), shuffles=shuffles, after=[at])[band],
           "without_top": by_band(r.e[~r.e["compiler"].isin(who)], (band,), shuffles=shuffles, after=[at])[band]}
    for k in g["genre"].head(4):
        out.setdefault("without_genre", {})[k] = by_band(r.e[r.e["genre"] != k], (band,), shuffles=shuffles, after=[at])[band]
    return out


def lost_books(con) -> set[int]:
    """Books that gather what lost early books held, or that hold an older book under a later man's name."""
    b = con.execute("SELECT book_id, quoting, note FROM read_parquet(?)", [str(paths.OUT_DIR / "books.parquet")]).df()
    return {int(x) for x in b.loc[b["quoting"].eq("zawaid") | b["note"].fillna("").str.contains("surviv|abridg"), "book_id"]}


def bayhaqi(r: Record, earlier: Record | None = None, con=None, draws: int = 1000) -> dict:
    """al-Bayhaqī (d. 458): whoever brings a hadith today that nobody else has is not to be accepted. After him, how many of a
    book's themes and sayings are in an earlier book, on any chain? `earlier` is the record searched for them. Books that
    gather what lost early books held, or that hold an older book, bring old reports late, so the count is given without
    them too."""
    at = cfg()["bayhaqi"]
    con = con or data.views()
    lost = lost_books(con)
    old, out = (earlier or r).e, {"set_aside": sorted(int(x) for x in lost & set(r.e.loc[r.e["year"] > at, "book"]))}
    for name, e in (("all", r.e), ("without_lost", r.e[~r.e["book"].isin(lost)])):
        out[name] = {}
        for unit in ("theme", "report", "saying"):
            first = old.groupby(unit)["year"].min()
            x = e[e["year"] > at].drop_duplicates(["compiler", unit])
            known = (x[unit].map(first) < x["year"]).to_numpy()
            g = pd.DataFrame({"c": x["compiler"], "k": known}).groupby("c")["k"].agg(["sum", "size"]).to_numpy(float)
            i = np.random.default_rng(1).integers(0, len(g), (draws, len(g)))
            k = Books(old[old["year"] <= at], unit)
            n, f1, f2, _, _ = k.tally(k.year, at, 1)
            out[name][unit] = {"entries": len(x), "books_by": len(g), "new": int((~known).sum()),
                               "known": base.interval(float(known.mean()), g[i, 0].sum(1) / g[i, 1].sum(1)),
                               "forecast": round(float(forecast(n, f1, f2)), 4)}
    return out
