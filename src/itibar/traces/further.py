"""Other marks nobody could see, each tried briefly on half A: ages at hearing, reports against years shared, how far one link
reaches, and the middle of a long report against its ends."""

from __future__ import annotations

import random
from difflib import SequenceMatcher

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base, look, people
from itibar.traces.sayings import BANDS, Record


def _pairs(r: Record) -> pd.DataFrame:
    rows = set()
    for s, q in zip(r.e["sanad_id"], r.e["saying"]):
        v = r.men.get(s, ())
        rows |= {(a, t, q) for a, t in zip(v, v[1:]) if a not in base.NOBODY and t not in base.NOBODY}
    d = pd.DataFrame(sorted(rows), columns=["student", "teacher", "saying"])
    d = d.groupby(["student", "teacher"]).size().rename("sayings").reset_index()
    lv = d["student"].map(r.level)
    d["kind"] = np.select([lv.between(2, 3), lv.between(4, 5), lv.between(6, 9), lv >= 10], BANDS[:3] + BANDS[4:], "none")
    return d[d["kind"] != "none"]


def ages_and_years(r: Record, con, p: pd.DataFrame) -> dict:
    born = {int(i): float(y) for i, y in con.execute("SELECT id, birth_year FROM rawis WHERE birth_year IS NOT NULL").fetchall()}
    died, d = p["death_year"].dropna().astype(float), _pairs(r)
    d["age"], d["gap"] = d["teacher"].map(died) - d["student"].map(born), d["student"].map(died) - d["teacher"].map(died)
    steps, out = [-50, 0, 15, 30, 45, 60, 75], {"born": len(born), "ages": {}, "years": {"steps": [-50, 0, 15, 30, 45, 60, 75]}}
    for k in ("trusted", "accepted", "weak", "rejected"):
        a = d[(d["kind"] == k) & d["age"].notna()]
        out["ages"][k] = {"pairs": len(a), "under_15": round(float((a["age"] < 15).mean()), 4),
                          "under_5": round(float((a["age"] < 5).mean()), 4)}
        g = d[(d["kind"] == k) & d["gap"].notna()]
        out["years"][k] = {"pairs": len(g), "mean_sayings": [
            round(float(v), 2) for v in g.groupby(pd.cut(g["gap"], steps), observed=False)["sayings"].mean()]}
    return out


def travel(r: Record, p: pd.DataFrame) -> dict:
    """How often a link joins two parts of the world, and how long a report takes to reach the next one."""
    far = p["region"].replace({"kufa": "iraq", "basra": "iraq", "medina": "hijaz", "mecca": "hijaz", "yemen": "hijaz"})
    at, year, links, first = far.dropna().to_dict(), p["year"].dropna().to_dict(), {b: [0, 0] for b in BANDS}, []
    for s, q, b in zip(r.e["sanad_id"], r.e["saying"], r.e["band"]):
        v = [m for m in r.men.get(s, ()) if m not in base.NOBODY]
        for a, t in zip(v, v[1:]):
            if a in at and t in at:
                links[b][0] += at[a] != at[t]
                links[b][1] += 1
        first += [(q, at[m], year[m]) for m in v if m in at and m in year and r.level.get(m) != 1]
    f = pd.DataFrame(first, columns=["saying", "region", "year"]).groupby(["saying", "region"])["year"].min().reset_index()
    f = f.sort_values(["saying", "year", "region"])
    f["k"], f["after"] = f.groupby("saying").cumcount(), f["year"] - f.groupby("saying")["year"].transform("min")
    return {"links_across": {b: round(a / n, 4) for b, (a, n) in links.items() if n},
            "years_to_region": {str(k + 1): float(v) for k, v in f[f["k"].between(1, 3)].groupby("k")["after"].median().items()}}


def middles(r: Record, con, most: int = 5000, seed: int = 1) -> dict:
    """Two books' versions of one long report: the share of words kept in each fifth of it."""
    w = look.texts(con, r.e["sanad_id"]).map(look.words)
    e = r.e.assign(n=r.e["sanad_id"].map(w.map(len)))
    e, rng, two = e[e["n"].between(45, 250)], random.Random(seed), []
    for _, g in e.groupby("saying"):
        x = g.drop_duplicates("compiler")[["sanad_id", "band", "n"]].values.tolist()
        rng.shuffle(x)
        two += [(a, b) for a, b in zip(x[::2], x[1::2]) if min(a[2], b[2]) / max(a[2], b[2]) >= .75]
    rng.shuffle(two)
    rows = []
    for a, b in two[:most]:
        A, B = w[a[0]], w[b[0]]
        m = np.zeros(len(A))
        for i, _, k in SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks():
            m[i:i + k] = 1
        if A != B and m.mean() > .4:
            rows.append((max(a[1], b[1], key=BANDS.index), *[x.mean() for x in np.array_split(m, 5)]))
    d = pd.DataFrame(rows, columns=["band", 1, 2, 3, 4, 5])
    return {"pairs": len(d), "all": d[[1, 2, 3, 4, 5]].mean().round(4).tolist(),
            **{b: g[[1, 2, 3, 4, 5]].mean().round(4).tolist() for b, g in d.groupby("band")}}


def run(r: Record, con=None) -> dict:
    con = con or data.views()
    p = people.table(con)
    return {**ages_and_years(r, con, p), "travel": travel(r, p), "middles": middles(r, con)}
