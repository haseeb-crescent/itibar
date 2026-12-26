"""The narrators as the names test reads them: a man's own, father's and grandfather's names, the part of the world he is
tied to, and the year his place in a chain calls for.

A man's *place* uses only his neighbours: his teacher's year and his student's year in one chain, turned into a year of
death by a line fitted on known men. Nothing about his own name, level or recorded generation enters it, so a match between
name and place cannot come from whoever wrote the generations down."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base

SPLIT = re.compile(r"\s(?:بن|بنت|ابن)\s")
WOMAN = re.compile(r"(?:^|\s)بنت\s|^(?:أم|ابنة)\s")
SERVANT = ("عبد", "عبيد", "هبة")
KUNYA = r"^(?:أبو|أبي)\s+((?:عبد|عبيد)\s+\S+|\S+)"
NOT_A_NAME = {"أبو", "أبي", "أبا", "أم", "ابن", "جد", "أخو", "أخي", "عم", "رجل", "مولى", "امرأة"}


def parts(name: str) -> list[str | None]:
    """The names in a line of descent, his own first. None where only a kunya or a word like «grandfather» stands. ʿAbd
    Allāh and its like stay whole, and the article is dropped, because the source writes it only sometimes."""
    out = []
    for s in SPLIT.split(f" {(name or '').strip()} "):
        w = s.split()
        if not w or w[0] in NOT_A_NAME:
            out.append(None)
        elif w[0] in SERVANT and len(w) > 1:
            out.append(" ".join(w[:2]))
        else:
            out.append(w[0][2:] if w[0].startswith("ال") and len(w[0]) > 4 else w[0])
    return out


def tribe(nasab, towns: re.Pattern) -> str | None:
    """The first of his surnames that is not a town's or a country's."""
    if not isinstance(nasab, str):
        return None
    return next((x for x in (y.strip() for y in re.split("[،,]", nasab)) if x and not towns.search(x)), None)


def region(iqama, nasab, patterns: dict[str, re.Pattern]) -> str | None:
    """His town first, then his surnames; in each, the first place named before the others."""
    for text in (iqama, nasab):
        if isinstance(text, str) and text:
            for t in (re.split("[،,]", text)[0], text):
                for k, p in patterns.items():
                    if p.search(t):
                        return k
    return None


def table(con=None) -> pd.DataFrame:
    """One row per narrator: names, region, whether known or unknown, his half, and his year where there is one."""
    c = base.cfg("names")
    con = con or data.views()
    r = con.execute("SELECT id, name, nickname, rank, rank_no, tabaka, death_year, nasab, iqama, riwaya_qty, is_stub FROM rawis "
                    "ORDER BY id").df()
    p = r["name"].map(parts)
    for i, f in enumerate(("own", "father", "grandfather")):
        r[f] = [x[i] if len(x) > i else None for x in p]
    r["woman"] = r["name"].fillna("").map(lambda n: bool(WOMAN.search(n)))
    r["seen"] = r["id"].map(base.seen)
    lo, hi = c["known"]
    level = r["rank_no"].where((r["is_stub"] == 0) & ~r["id"].isin(base.NOBODY), 0)
    r["kind"] = np.select([level.between(lo, hi), level.isin(c["unknown"]), level.eq(8), level.between(10, 12)],
                          ["known", "unknown", "weak", "rejected"], "none")
    year = r["tabaka"].map(c["generation_year"]).astype(float)
    r["year"] = r["death_year"].astype(float).where(r["death_year"].notna(), year)
    r["tribe"] = r["nasab"].map(lambda s: tribe(s, re.compile(c["towns"])))
    r["kunya"] = r["nickname"].fillna("").str.extract(KUNYA)[0]
    r["foreign"] = r[["own", "father", "grandfather"]].isin(set(c["foreign_names"])).any(axis=1)
    pats = {k: re.compile(v) for k, v in c["regions"].items()}
    r["region"] = [region(a, b, pats) for a, b in zip(r["iqama"], r["nasab"])]
    return r.set_index("id", drop=False)


def neighbours(con, people: pd.DataFrame) -> pd.DataFrame:
    """Every (student, man, teacher) that stands in some chain, with the two years around the man. Left out where a
    neighbour is unnamed, a break or undated, or where the teacher is the later of the two."""
    t = con.execute("""
        WITH b AS (SELECT sanad_id, rawi_id AS man, lag(rawi_id) OVER w AS student, lead(rawi_id) OVER w AS teacher
                   FROM sanad_rawis WINDOW w AS (PARTITION BY sanad_id ORDER BY pos))
        SELECT man, student, teacher, count(*) AS chains, min(sanad_id) AS sanad_id FROM b
        WHERE student IS NOT NULL AND teacher IS NOT NULL GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""").df()
    t = t[~t[["man", "student", "teacher"]].isin(base.NOBODY).any(axis=1)]
    t["below"], t["above"] = t["student"].map(people["year"]), t["teacher"].map(people["year"])
    return t[t["below"].notna() & t["above"].notna() & (t["below"] > t["above"])].reset_index(drop=True)


def place_line(t: pd.DataFrame, people: pd.DataFrame) -> tuple[float, float, float]:
    """Year of death = a + b·teacher + c·student, fitted on known men of the seen half with a recorded year of death,
    one chain each."""
    m = people[(people["kind"] == "known") & people["seen"] & people["death_year"].between(40, 320)]
    x = t[t["man"].isin(m.index)].sample(frac=1, random_state=1).drop_duplicates("man")
    A = np.c_[np.ones(len(x)), x["above"], x["below"]]
    b, *_ = np.linalg.lstsq(A, x["man"].map(m["death_year"]).astype(float).to_numpy(), rcond=None)
    return tuple(float(v) for v in b)


def places(t: pd.DataFrame, people: pd.DataFrame) -> pd.DataFrame:
    a, b, c = place_line(t, people)
    t = t.assign(place=a + b * t["above"] + c * t["below"])
    own = t["man"].map(people["region"])
    t["region"] = own.fillna(t["student"].map(people["region"])).fillna(t["teacher"].map(people["region"])).fillna("none")
    return t
