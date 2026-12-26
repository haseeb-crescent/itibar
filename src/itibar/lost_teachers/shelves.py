"""The shelves of the cities: every saying a teacher on the list is said to have taught, with where he lived, when he died,
who carried it on and how surely we know. A saying taught in a city is one a man there could have heard. The table does not
say that he did."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import pandas as pd

from itibar import paths
from itibar.answer_key.base import NOBODY, World
from itibar.lost_teachers.base import Lines, cfg

ODDS = paths.ROOT / "reports" / "answer_key" / "odds.csv"
ORDER = ("none", "trusted", "saduq", "weak", "abandoned")


@lru_cache(maxsize=None)
def _places() -> tuple[dict[str, str], dict[str, tuple[str, frozenset[str]]]]:
    s = cfg()
    at = {str(x): p for p, xs in s["places"].items() for x in xs}
    return at, {str(r["word"]): (name, frozenset(r["holds"])) for name, r in s["regions"].items()}


def places(raw) -> list[str]:
    """A man's recorded places, pooled. A region is dropped where he also has a city in it."""
    if not isinstance(raw, str):
        return []
    at, regions = _places()
    words = [x.strip() for x in raw.split("،")]
    out = list(dict.fromkeys(at[x] for x in words if x in at))
    for x in words:
        if x in regions and not regions[x][1] & set(out) and regions[x][0] not in out:
            out.append(regions[x][0])
    return out or ["elsewhere"]


@lru_cache(maxsize=None)
def odds() -> dict[str, dict]:
    with ODDS.open(encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f) if r["id"].startswith("cite.students.")}


def odds_row(students: int, band: str) -> str:
    n = "3+" if students >= 3 else str(max(students, 1))
    k = f"cite.students.{n}.{band}"
    return k if k in odds() else f"cite.students.{n}"


def chapters(w: World) -> tuple[dict[int, list[int]], dict[int, str]]:
    """Theme -> the level-2 chapters it stands under in the source's table of contents, and their names."""
    rows = w.con.execute("""
        SELECT leaf.group_id, node.id, node.name FROM topics leaf JOIN topics node
        ON node.tree_id = leaf.tree_id AND leaf.lft BETWEEN node.lft AND node.rgt AND node.level = 2
        WHERE leaf.group_id IS NOT NULL ORDER BY 1, 2""").fetchall()
    out, names = defaultdict(set), {}
    for g, t, n in rows:
        out[int(g)].add(int(t))
        names[int(t)] = n
    return {g: sorted(x) for g, x in out.items()}, names


def table(w: World, lines: Lines, men) -> pd.DataFrame:
    """One row per teacher and saying, counted by chain. `line`: how it is known."""
    men, r = set(men), w.con.execute("SELECT id, iqama FROM rawis").df().set_index("id")["iqama"].to_dict()
    home = lru_cache(maxsize=None)(lambda p: tuple(places(r.get(p))))
    got = defaultdict(lambda: {"students": defaultdict(set), "chains": 0, "bands": set(), "early": 9999})
    for s, v in w.rawis.items():
        b = w.book[s]
        for m in men & set(v):
            i = v.index(m)
            p = v[i - 1] if i else -b
            if not lines.met(m, p):
                continue
            x = got[(m, w.saying[s])]
            x["students"][p].add(b)
            x["chains"] += 1
            x["bands"].add(w.band(v[1:i] if i and v[0] == w.compiler.get(b) else v[:i]))
            x["early"] = min(x["early"], w.year.get(b, 9999))
    law, (tops, _) = set(cfg()["legal"]), chapters(w)
    theme = {w.saying[s]: g for s, g in w.group.items()}
    nar, rows = w.corpus.narrators, []
    for (m, q), x in sorted(got.items()):
        ps = sorted(x["students"])
        band = min(x["bands"], key=ORDER.index)
        where = home(m)
        line = "several students" if len(ps) >= 3 else "two students" if len(ps) == 2 else \
            "one weak line" if band in ("weak", "abandoned") else "one student"
        towns = sorted({c for p in ps if p > 0 for c in home(p)} - {"elsewhere"})
        top = tops.get(theme[q], [])
        rows.append((m, q, theme[q], int(nar.death[m]), list(where), len(where) > 1, len(ps), x["chains"], ps, towns, band, line,
                     odds_row(len(ps), band), top, bool(law & set(top)), x["early"] if x["early"] < 9999 else None))
    d = pd.DataFrame(rows, columns=["teacher", "saying", "theme", "died", "places", "several_places", "students", "chains",
                                    "student_ids", "student_places", "weakest_man", "line", "odds_id", "chapters", "legal",
                                    "oldest_book"])
    o = odds()
    d["odds"] = [float(o[k]["rate"]) for k in d["odds_id"]]
    d["oldest_book"] = d["oldest_book"].astype("Int64")
    return d


def quarter(year: int) -> int:
    """The last year of the quarter century: 150 for 126 to 150."""
    return ((int(year) - 1) // 25 + 1) * 25


def by_city(d: pd.DataFrame, legal: bool = False) -> pd.DataFrame:
    """Different sayings taught in each place by men who died in each quarter century: known through several students, through
    fewer, and through one weak line only. A teacher with several places counts in each; `one_place` leaves such men out."""
    d = d[d["legal"]] if legal else d
    x = d.explode("places").assign(quarter=lambda z: [quarter(y) for y in z["died"]])
    rank = {"several students": 0, "two students": 1, "one student": 2, "one weak line": 3}
    x["rank"] = x["line"].map(rank)
    rows = []
    for (c, t), g in x.groupby(["places", "quarter"]):
        best = g.groupby("saying")["rank"].min()
        sole = g[~g["several_places"]].groupby("saying")["rank"].min()
        rows.append((c, t, g["teacher"].nunique(), len(best), *(int((best == k).sum()) for k in range(4)),
                     int((sole == 0).sum())))
    return pd.DataFrame(rows, columns=["place", "quarter", "teachers", "sayings", "several students", "two students",
                                       "one student", "one weak line", "several students, teacher of one place"])


def standing(d: pd.DataFrame, place: str, year: int, legal: bool = False) -> pd.DataFrame:
    """What could have been known there by that year: sayings of men who lived there and had died by then, the best line of
    each. This is the question the table is made for: `standing(d, "Kufa", 150)`."""
    x = d[d["died"].le(year) & d["places"].map(lambda z: place in z)]
    x = x[x["legal"]] if legal else x
    n = x.groupby("saying")["teacher"].nunique()
    x = x.sort_values(["students", "odds", "teacher"], ascending=[False, False, True]).drop_duplicates("saying")
    return x.assign(teachers_there=x["saying"].map(n)).reset_index(drop=True)


def save(d: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(path, index=False, compression="zstd", compression_level=19)


def main_json(d: pd.DataFrame) -> str:
    return json.dumps(json.loads(d.to_json(orient="records")), ensure_ascii=False, indent=0)
