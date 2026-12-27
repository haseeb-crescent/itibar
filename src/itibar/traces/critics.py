"""Is it circular? A man may be called weak because he brought reports that nobody else had, so more new sayings on weak
chains could be the rating read backwards. Here every man is rated only by critics who had died before the window opened, and
remarks about unknown reports are left out. A chain is judged by its men who had died by then too, whoever they are."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base
from itibar.traces.sayings import Books, Record, compare, forecast  # noqa: F401


def cfg() -> dict:
    return base.cfg("critics")


def verdict(remark: str, rules: dict[str, re.Pattern]) -> str:
    """odd, unknown, fault, praise or other: the first that fits, except that «not a trusted man» is a fault, not praise."""
    for k in ("odd", "unknown", "fault", "praise"):
        if rules[k].search(remark):
            return k
    return "other"


def rules() -> dict[str, re.Pattern]:
    c = cfg()
    return {k: re.compile(c[k]) for k in ("odd", "unknown", "fault", "praise")}


def remarks(con=None) -> pd.DataFrame:
    """Every remark by a dated critic: man, critic's year of death, and what it says of the man."""
    c, con = cfg(), con or data.views()
    q = con.execute("SELECT q.rawi_id AS man, q.alem_id AS critic, a.death_year AS died, q.qawl FROM aqwal q "
                    "JOIN alems a ON a.id = q.alem_id ORDER BY 1, 2, 4").df()
    q["died"] = q["critic"].map(c["dates"]).fillna(q["died"]).astype(float)
    q = q[q["died"] > 0]
    q["qawl"] = q["qawl"].fillna("").map(lambda s: [x.strip() for x in re.split(c["cut"], s) if x.strip()])
    q = q.explode("qawl").dropna(subset=["qawl"]).drop_duplicates(["man", "critic", "qawl"])
    r, held = rules(), {}
    q["says"] = [held.setdefault(s, verdict(s, r)) for s in q["qawl"]]
    return q.reset_index(drop=True)


def ratings(q: pd.DataFrame, at: float, drop_odd: bool = True) -> dict[int, str]:
    """`praised` when more of the early critics' remarks praise him than fault him, `faulted` when as many fault him or
    more. With `drop_odd` off, a remark on unknown reports counts as a fault."""
    x = q[q["died"] <= at]
    fault = x["says"].isin(["fault"] if drop_odd else ["fault", "odd"]).groupby(x["man"]).sum()
    praise = x["says"].eq("praise").groupby(x["man"]).sum()
    return {int(m): "faulted" if fault[m] >= praise[m] else "praised" for m in fault.index if fault[m] or praise[m]}


def chains(r: Record, at: float, rated: dict[int, str], year: dict[int, float]) -> pd.Series:
    """Each chain's class by its men, companion left out, who had died by `at`."""
    out = []
    for s in r.e["sanad_id"]:
        men = [m for m in r.men.get(s, ()) if m not in base.NOBODY and r.level.get(m) != 1 and year.get(m, 9999) <= at]
        v = [rated.get(m) for m in men]
        out.append("faulted" if "faulted" in v else "praised" if len(v) >= 2 and all(x == "praised" for x in v) else "unrated")
    return pd.Series(out, index=r.e.index)


def run(r: Record, con=None, draws: int = 2000) -> dict:
    con = con or data.views()
    q = remarks(con)
    from itibar.traces import people
    year = people.table(con)["year"].dropna().to_dict()
    e, first, out = r.e, r.e.groupby("saying")["year"].min(), {}
    counts = q.groupby("says").size().to_dict()
    for at in cfg()["after"]:
        for name, drop in (("without_odd", True), ("with_odd", False)):
            rated = ratings(q, at, drop)
            kind = chains(r, at, rated, year)
            x = e.assign(kind=kind)[(e["year"] > at) & (e["year"] <= at + 60)]
            x = x.assign(known=x["saying"].map(first) <= at)
            got, n = {}, {}
            for k in ("praised", "faulted", "unrated"):
                y = x[x["kind"] == k].drop_duplicates(["compiler", "saying"])
                got[k] = y.groupby("compiler")["known"].agg(["sum", "size"])
                n[k] = (len(y), round(float(y["known"].mean()), 4) if len(y) else None)
            cs = sorted(x["compiler"].unique())
            A = {k: g.reindex(cs).fillna(0).to_numpy(float) for k, g in got.items()}
            w = np.random.default_rng(1).multinomial(len(cs), np.full(len(cs), 1 / len(cs)), size=draws)
            with np.errstate(invalid="ignore", divide="ignore"):
                b = {k: (w @ a[:, 0]) / (w @ a[:, 1]) for k, a in A.items()}
            out.setdefault(str(at), {})[name] = {
                "men": {v: sum(z == v for z in rated.values()) for v in ("praised", "faulted")},
                **{k: {"entries": n[k][0], "known": base.interval(n[k][1], b[k])} for k in n},
                "praised_less_faulted": base.interval(n["praised"][1] - n["faulted"][1], b["praised"] - b["faulted"])}
            if name == "without_odd":
                # the forecast and the count inside each class, as in the main test
                f = {}
                for k in ("praised", "faulted"):
                    z = Books(e[kind == k], "saying")
                    rng = np.random.default_rng(2)
                    f[k] = compare(z, at, [z.dealt(rng) for _ in range(200)])
                out[str(at)]["forecast"] = f
    return {"remarks": counts, "after": out}
