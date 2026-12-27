"""The two tests read together: do unknown early men with late names bring sayings that turn up late? And do those men
gather around later narrators, books or subjects?"""

from __future__ import annotations

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base, names_test, sayings


def standing(e_men: pd.DataFrame, r: sayings.Record) -> pd.DataFrame:
    """One row per man and saying: when the saying first stands in a book on any chain, and when it first does on his."""
    want, rows = set(e_men["man"]), []
    first = r.e.groupby("saying")["year"].min()
    for s, q, t, y, c, b in zip(*(r.e[k] for k in ("sanad_id", "saying", "theme", "year", "compiler", "book"))):
        rows += [(m, q, t, y, c, b) for m in set(r.men.get(s, ())) & want]
    d = pd.DataFrame(rows, columns=["man", "saying", "theme", "his_year", "compiler", "book"])
    d = d.sort_values(["his_year", "book"]).drop_duplicates(["man", "saying"])
    return d.assign(first=d["saying"].map(first)).reset_index(drop=True)


def _by_man(d: pd.DataFrame, hit: pd.Series) -> pd.DataFrame:
    return hit.groupby(d["man"]).agg(["sum", "size"])


def difference(d: pd.DataFrame, hit: pd.Series, late: pd.Series, place: pd.Series, draws: int = 2000, seed: int = 1) -> dict:
    """Share of sayings with `hit` on men with late names less that on the others, who are weighted to the same places."""
    g = _by_man(d, hit)
    cell = (g.index.map(place) // 15).astype(int)
    z = g.index.map(late).to_numpy(bool)
    a, n = g["sum"].to_numpy(float), g["size"].to_numpy(float)

    def value(i):
        w = np.ones(len(i))
        c, zi = cell.to_numpy()[i], z[i]
        for k in np.unique(c):
            here = c == k
            u, v = n[i][here & zi].sum(), n[i][here & ~zi].sum()
            w[here & ~zi] = u / v if v else 0
        x, y = (w * a[i]), (w * n[i])
        return x[zi].sum() / max(y[zi].sum(), 1), x[~zi].sum() / max(y[~zi].sum(), 1e-9)
    rng = np.random.default_rng(seed)
    late_v, other = value(np.arange(len(g)))
    b = [value(rng.integers(0, len(g), len(g))) for _ in range(draws)]
    return {"men": {"late": int(z.sum()), "other": int((~z).sum())}, "sayings": {"late": int(n[z].sum()), "other": int(n[~z].sum())},
            "late": round(float(late_v), 4), "other": round(float(other), 4),
            "points": base.interval(late_v - other, [x - y for x, y in b])}


def run(e_men: pd.DataFrame, r: sayings.Record, con=None) -> dict:
    con = con or data.views()
    d = standing(e_men, r)
    late, place = e_men.set_index("man")["late"], e_men.set_index("man")["place"]
    out = {"first_after": {str(y): difference(d, d["first"] > y, late, place) for y in (241, 261, 303)},
           "his_road_first": difference(d, d["his_year"].eq(d["first"]), late, place)}
    one = d["saying"].map(d_count(r))
    out["one_compiler"] = difference(d, one.eq(1), late, place)
    # around books and subjects
    m = d.groupby("man").agg(book=("book", "first"), compiler=("compiler", "first")).reset_index()
    x = e_men.merge(m, on="man")
    out["gathers"] = {k: names_test.gathers(x, k) for k in ("compiler", "book")}
    g = sayings.subjects(con)
    out["subjects"] = {k: difference(d, d["theme"].isin(v), late, place) for k, v in g.items()}
    return out


def d_count(r: sayings.Record) -> pd.Series:
    return r.e.groupby("saying")["compiler"].nunique()
