"""The counts behind the report: the answer sheets by kind and by sheet, what became of their chains, the shelves, and the
predictions scored. `collect` puts everything the pages need into one file, so that a page can be checked without the
built data."""

from __future__ import annotations

import json
from math import inf as INF

import numpy as np
import pandas as pd
import yaml

from itibar import paths
from itibar.answer_key import stats as T
from itibar.answer_key.score import score
from itibar.lost_teachers import pages, sheets, shelves
from itibar.lost_teachers.pages import DATA, name

LABELS = paths.ROOT / "labels" / "lost_teachers"
FOUND_LEAST = 20            # a kind of sheet is scored only from this many reports

PART_1 = [
    ("1a", "the new way of rebuilding, less the answer key's vote: likeness to the hidden student", "trial>gain", {"method": (.01, INF)}),
    ("1b", "teachers who died by 130: the rebuilt text beats what one other student gives on average", "trial>beats_early", {"method": (.70, 1)}),
    ("1c", "the printed 80% range covers the hidden student", "trial>covered>all", {"method": (.75, .85)}),
    ("1d", "two students name the same source: above chance given the companion", "trial>names>all>above",
     {"S": (-.10, .10), "R": (.25, INF), "C": (.25, INF)}),
    ("1e", "trusted students less weak ones: likeness to the text rebuilt from the others", "trial>ratings>trusted_less_weak",
     {"S": (-.03, .03), "R": (-.05, .05), "C": (.05, INF)}),
]
PART_2 = [
    ("2a", "later books have the report from that teacher by another road", "found", {"S": (-INF, .50), "R": (.70, INF)}),
    ("2b", "the teacher rebuilt, less the saying rebuilt from fellow pupils", "less_fellows",
     {"S": (-.03, .03), "R": (.08, INF), "C": (.08, INF)}),
    ("2c", "the teacher rebuilt, less one student on average", "gain", {"method": (.03, INF)}),
    ("2d", "the sheet's version falls in the printed 80% range", "inside", {"method": (.65, 1)}),
    ("2e", "a broken or short chain: later books have only a better one", "only_better",
     {"S": (.50, INF), "R": (-INF, .25), "C": (-INF, .25)}),
    ("2f", "the sheet and the later students name the same source: above chance", "names_above",
     {"S": (-.15, .15), "R": (.30, INF), "C": (.30, INF)}),
]
PAPYRI = ("2g", "papyri: unknown to later books, or known only with a better chain", "unknown_or_better", {"S": (.50, INF), "R": (-INF, .30)})
_SAME, _APART = {"S": (-INF, .55), "R": (.60, INF), "C": (.60, INF)}, {"S": (-INF, .03), "R": (.06, INF), "C": (.06, INF)}
PART_3 = [
    ("3a", "after the companions: the shared teacher's pair is nearer", "climb>after_saying>checks>all>nearer", _SAME),
    ("3b", "the gap in likeness", "climb>after_saying>checks>all>gap", _APART),
    ("3c", "as 3a, with all three guards against borrowing", "climb>after_saying>checks>all three>nearer", _SAME),
    ("3d", "the gap, matched on length, links and number of students", "climb>after_saying>evened",
     {"S": (-INF, .02), "R": (.04, INF), "C": (.04, INF)}),
    ("3e", "as 3a, by theme", "climb>after_theme>checks>all>nearer", {"S": (-INF, .54), "R": (.58, INF), "C": (.58, INF)}),
    ("3f", "the companions: the same companion's pair is nearer", "climb>companion_saying>checks>all>nearer", _SAME),
]


def yes(x: pd.Series) -> pd.Series:
    """A yes/no column that came back from a CSV as text."""
    return x.map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0, 1.0: 1.0, 0.0: 0.0})


def marked() -> pd.DataFrame:
    """The scored sheets, one row for each report that is long enough, with what was read by eye beside it."""
    d = pd.read_csv(DATA / "sheets.csv", dtype={"no": str}, low_memory=False)
    d = d[d["usable"]].reset_index(drop=True)
    for c in ("found", "found_anywhere", "inside", "same_name", "only_better", "also_better"):
        d[c] = yes(d[c])
    e = pd.read_csv(LABELS / "read_by_eye.csv", dtype={"no": str})[["sheet", "no", "reading"]]
    g = pd.read_csv(LABELS / "grown.csv", dtype={"no": str})
    d = d.merge(e, how="left", on=["sheet", "no"]).merge(
        g[g["direction"].eq("higher")][["sheet", "no", "later_versions", "reading"]].rename(columns={"reading": "chain"}), how="left", on=["sheet", "no"])
    d["row"] = range(len(d))
    d["found_by_eye"] = d["found"].where(d["found"].eq(1), d["reading"].eq("same report").astype(float))
    d["gain"], d["less_fellows"] = d["likeness"] - d["single"], d["likeness"] - d["fellows"]
    d["names_above"] = d["same_name"] - d["name_chance"]
    d["unknown"] = 1 - d["found_anywhere"]
    d["unknown_or_better"] = ((d["found_anywhere"].eq(0)) | d["only_better"].eq(1)).astype(float)
    d["not_from_him_or_better"] = ((d["found"].eq(0)) | d["only_better"].eq(1)).astype(float)
    d["grew"] = d["chain"].isin(["completed", "raised"]).astype(float)
    d["always_higher"] = (d["grew"].eq(1) & d["later_versions"].eq("all")).astype(float)
    return d


def _rate(d: pd.DataFrame, col: str) -> dict:
    x = d.dropna(subset=[col])
    return T.rate(x, col, by="row", edge=True)


def group(d: pd.DataFrame) -> dict:
    low = d[d["found"].eq(1) & d["level"].ne("prophet") & d["later_best"].notna()]
    whole = d[d["found"].eq(1) & d["level"].eq("prophet") & d["later_best"].notna()]
    r = {"n": int(len(d)), **{c: _rate(d, c) for c in ("found", "found_by_eye", "found_anywhere", "likeness", "single", "gain", "fellows",
                                                       "less_fellows", "other_sayings", "inside", "same_name", "name_chance", "names_above")}}
    r["same_name"] = _rate(d.dropna(subset=["name_chance"]), "same_name")
    r["with_fellows"] = _rate(d.dropna(subset=["fellows"]), "likeness")
    r["found_by_level"] = {k: _rate(d[d["level"].eq(k)], "found") for k in sheets.LEVELS}
    r["short"] = {"all": int((d["level"] != "prophet").sum()), "found": int(len(low)), "only_better": _rate(low, "only_better"),
                  "also_better": _rate(low, "also_better"), "grew": _rate(low, "grew"), "always_higher": _rate(low, "always_higher")}
    r["whole"] = {"found": int(len(whole)), "only_lower": _rate(whole.assign(z=whole["later_best"].ne("prophet").astype(float)), "z")}
    lost = d[d["found"].eq(0) & d["level"].ne("prophet")]
    r["short_elsewhere_whole"] = int(lost["level_anywhere"].eq("prophet").sum())
    r["short_not_found"] = int(len(lost))
    return r


def sheet_scores(d: pd.DataFrame) -> list[dict]:
    """Rows 2a to 2g for each kind. Too few reports of a kind: the figure is given and not scored."""
    out = []
    for kind in ("papyrus", "booklet", "collection"):
        x = d[d["kind"].eq(kind)]
        g = group(x) | {"only_better": group(x)["short"]["only_better"], "unknown_or_better": _rate(x, "unknown_or_better"),
                        "not_from_him_or_better": _rate(x, "not_from_him_or_better")}
        for row in score(g, PART_2 + ([PAPYRI] if kind == "papyrus" else [])):
            n = g[next(z[2] for z in PART_2 + [PAPYRI] if z[0] == row["id"])]["n"]
            row |= {"kind": kind, "n": n}
            if n < FOUND_LEAST:
                row |= {k: "too few" for k in ("S", "R", "C", "method") if k in row}
            out.append(row)
    return out


def by_eye() -> dict:
    """What the hand reading said. The yardstick is left out here, as it is from every count."""
    out_ = {s.id for s in sheets.load() if s.kind == "yardstick"}
    e = pd.read_csv(LABELS / "read_by_eye.csv")
    g = pd.read_csv(LABELS / "grown.csv")
    e, g = e[~e["sheet"].isin(out_)], g[~g["sheet"].isin(out_)]
    up, down = g[g["direction"].eq("higher")], g[g["direction"].eq("lower")]
    return {"near": e["reading"].value_counts().to_dict() | {"all": len(e)},
            "higher": {k: x["reading"].value_counts().to_dict() | {"all": len(x)} for k, x in up.groupby("later_versions")},
            "lower": down["reading"].value_counts().to_dict() | {"all": len(down)}}


def lines(sheet: str) -> dict[str, int]:
    """Report -> the line of its transcription, so that a page can open it there."""
    out = {}
    for i, x in enumerate((sheets.SHEETS / f"{sheet}.yaml").read_text(encoding="utf-8").splitlines(), 1):
        if x == "reports:":
            out = {}
        elif x.startswith("- 'no':"):
            out[x.split(":", 1)[1].strip().strip("'\"")] = i
    return out


def to_check(d: pd.DataFrame, rows: list[dict]) -> dict:
    """The short list for a scholar: the fuller chains, the papyri, and the short chains whose words stand elsewhere on a whole chain."""
    z = d[d["kind"].ne("yardstick") & d["found"].eq(0) & d["level"].ne("prophet") & d["level_anywhere"].eq("prophet")]
    full = [x for x in rows if x["direction"] == "higher" and x["reading"] in ("completed", "raised")]
    out = {"chains": len(full), "elsewhere": len(z), "chain_rows": [[x["sheet"], x["no"], x["line"]] for x in full], "elsewhere_rows": []}
    for r in z.itertuples():
        out["elsewhere_rows"].append([r.sheet, r.no, lines(r.sheet)[r.no]])
    return out


def hadith_of(versions) -> dict[int, int]:
    """Version -> the report's number in our source."""
    out, left = {}, set(map(int, versions))
    for f in ("texts", "versions_extra"):
        d = pd.read_parquet(paths.OUT_DIR / f"{f}.parquet", columns=["version_id", "hadith_id"], filters=[("version_id", "in", left - set(out))])
        out |= dict(zip(d["version_id"].astype(int), d["hadith_id"].astype(int)))
    return out


def changed() -> list[dict]:
    """Every report whose chain stands higher or lower in later books, by the hand reading."""
    g = pd.read_csv(LABELS / "grown.csv", dtype={"no": str}).fillna("")
    at = {(r.sheet, r.no): (s, r) for s in sheets.load() for r in s.reports}
    q = pd.read_csv(DATA / "sheets.csv", dtype={"no": str}, low_memory=False).set_index(["sheet", "no"])["saying"]
    hadith = hadith_of(g["version_id"])
    out = []
    for r in g.itertuples():
        s, x = at[(r.sheet, r.no)]
        saying = q.get((r.sheet, r.no))
        out.append({"line": lines(r.sheet)[r.no], "saying": saying if isinstance(saying, str) and saying.startswith("c") else "", "direction": r.direction, "sheet": r.sheet, "no": r.no, "teacher": name(x.teacher), "level": x.level,
                    "behind": [name(z) if z else "?" for z in x.names], "all": r.later_versions == "all", "reading": r.reading, "note": r.note, "kind": s.kind,
                    "later": pages.cite(r.book, r.hadith, hadith[int(r.version_id)], linked=False), "text": " ".join(x.text.split()[:12])})
    return out


def side_by_side(d: pd.DataFrame) -> list[dict]:
    """Every papyrus report beside the closest real version and the voted text."""
    z = pd.read_parquet(DATA / "sheets_rebuilt.parquet").set_index(["sheet", "no"])["rebuilt"]
    c = closest_on_sheets()
    real = {(r.sheet, r.no): {"text": pages.marked(r), "told_by": pages.told_by(r), "length": pages.length(r), "likeness": round(float(r.closest), 2)}
            for r in c.itertuples()}
    at = {(r.sheet, r.no): r for s in sheets.load() for r in s.reports}
    out = []
    for r in d[d["kind"].isin(["papyrus", "yardstick"])].itertuples():
        x = at[(r.sheet, r.no)]
        out.append({"sheet": r.sheet, "no": r.no, "page": x.page, "teacher": name(x.teacher), "level": x.level, "text": x.text, "note": x.note,
                    "real": real.get((r.sheet, r.no)), "rebuilt": z.get((r.sheet, r.no), ""), "students": None if r.found != 1 else int(r.students),
                    "likeness": None if r.found != 1 else round(float(r.likeness), 2), "low": None if r.found != 1 else round(float(r.low), 2),
                    "high": None if r.found != 1 else round(float(r.high), 2), "reading": r.reading if isinstance(r.reading, str) else "",
                    "elsewhere": bool(r.found_anywhere == 1), "later": r.later_best if isinstance(r.later_best, str) else ""})
    return out


def closest_on_sheets() -> pd.DataFrame:
    """The closest real version for every sheet's report that was found."""
    c = pd.read_csv(DATA / "sheets_closest.csv", dtype={"no": str}, keep_default_na=False)
    return c.assign(closest_with=c["closest_with"].map(json.loads), closest=c["closest"].astype(float))


def counts() -> dict:
    """The collections and the shelves."""
    t, m = pd.read_parquet(DATA / "texts.parquet"), pd.read_csv(DATA / "teachers.csv")
    s = pd.read_parquet(DATA / "shelves.parquet")
    n = lambda x: {"all": int(len(x))} | {k: int(x["line"].eq(k).sum()) for k in ("several students", "two students", "one student", "one weak line")}  # noqa: E731
    legal = shelves.standing(s, "Kufa", 150, legal=True)
    kufa = shelves.standing(s, "Kufa", 150)
    sole = kufa[~kufa["several_places"]]
    homes = s.drop_duplicates("teacher")
    top = kufa[kufa["line"].eq("several students")]["teacher"].value_counts().head(5)
    return {"teachers": int(len(m)), "first_list": int(m["why"].eq("first list").sum()), "taken_in": int(m["why"].eq("taken in").sum()),
            "by_130": int(m["died"].le(130).sum()), "texts": int(len(t)), "three": int(t["students"].ge(3).sum()), "six": int(t["students"].ge(6).sum()),
            **{k: round(float(t[t["students"].ge(3)][k].gt(0).mean()), 4) for k in ("seams", "seams_apart")},
            "longer": round(float(t["closest_length"].eq("longer").mean()), 4), "shorter": round(float(t["closest_length"].eq("shorter").mean()), 4),
            "agreed": round(float((t[t["students"].ge(3)]["agreed_words"] / t[t["students"].ge(3)]["words"].clip(lower=1)).median()), 4),
            "shelf": n(s) | {"teachers": int(s["teacher"].nunique()), "sayings": int(s["saying"].nunique()),
                             "several_places": int(homes["several_places"].sum()), "no_place": int(homes["places"].map(lambda z: set(z) <= {"elsewhere"}).sum())},
            "kufa": n(kufa), "kufa_legal": n(legal), "kufa_sole": n(sole),
            "kufa_top": [[name(int(k)), int(v)] for k, v in top.items()]}


def kufa_rows(show: int = 8) -> list[dict]:
    """A few legal sayings that could have been learned in Kufa by 150, the best supported first and one at each step down."""
    s = pd.read_parquet(DATA / "shelves.parquet")
    k = shelves.standing(s, "Kufa", 150, legal=True)
    t = pd.read_parquet(DATA / "texts.parquet", columns=["teacher", "saying", *pages.CLOSEST, "voted_text", "likely"]).set_index(["teacher", "saying"])
    out, seen = [], set()
    for r in k.itertuples():
        if (r.teacher, r.saying) not in t.index or r.theme in seen:
            continue
        x = t.loc[(r.teacher, r.saying)]
        if not 5 <= len(x["voted_text"].split()) <= 14 or sum(z["line"] == r.line for z in out) >= show / 4 * (2 if r.line == "several students" else 1):
            continue
        seen.add(r.theme)
        out.append({"text": pages.marked(x), "told_by": pages.told_by(x, False), "length": x["closest_length"], "shared": x["voted_text"], "teacher": name(int(r.teacher)), "died": int(r.died), "students": int(r.students), "saying": r.saying,
                    "line": r.line, "odds": round(float(r.odds), 4), "likely": round(float(x["likely"]), 2)})
    order = ["several students", "two students", "one student", "one weak line"]
    return sorted(out, key=lambda z: order.index(z["line"]))


def left_alone(d: pd.DataFrame) -> int:
    """Short chains found again where no later version stands higher."""
    x = d[d["kind"].ne("yardstick") & d["found"].eq(1) & d["level"].ne("prophet") & d["later_best"].notna()]
    return int(x["also_better"].eq(0).sum())


def rehearsal() -> dict:
    r = json.loads((DATA / "rehearsal.json").read_text(encoding="utf-8"))
    x = sorted(r["shares"].values(), key=lambda z: z["middle"])
    return r | {"least": x[0]["middle"], "most": x[-1]["middle"]}


def with_names(x):
    """Narrator numbers in the side questions, by name."""
    if isinstance(x, list):
        return [with_names(z) for z in x]
    if isinstance(x, dict):
        return {k: with_names(v) for k, v in x.items()} | {f"{k}_name": name(int(x[k])) for k in ("man", "a", "b", "through") if x.get(k)}
    return x


def collect() -> dict:
    d = marked()
    load = lambda f: json.loads((DATA / f).read_text(encoding="utf-8"))  # noqa: E731
    r = {h: {"trial": load(f"trial_{h}.json"), "climb": load(f"climb_{h}.json")} for h in "AB"}
    ss, rows = sheets.load(), changed()
    r["both"] = {
        "counts": counts(), "kufa": kufa_rows(),
        "sheets": {k: group(x) for k, x in d.groupby("kind")}, "papyri": {"zuhri_found": int(d[d["sheet"].eq("oi17627")]["found"].sum()), "zuhri_eye": int(d[d["sheet"].eq("oi17627")]["found_by_eye"].sum())},
        "papyri_reading": {"from_him": _rate(d[d["kind"].eq("papyrus")], "not_from_him_or_better"),
                                                                                    "from_anybody": _rate(d[d["kind"].eq("papyrus")], "unknown_or_better")},
        "three_kinds": {k: group(d[d["kind"].ne("yardstick")])["short"][k] for k in ("all", "found", "only_better", "also_better", "grew", "always_higher")}
        | {"whole": group(d[d["kind"].ne("yardstick")])["whole"], "left_alone": left_alone(d), "fuller": int(d[d["kind"].ne("yardstick") & d["found"].eq(1)]["grew"].sum()), "elsewhere_whole": group(d[d["kind"].ne("yardstick")])["short_elsewhere_whole"],
           "not_found": group(d[d["kind"].ne("yardstick")])["short_not_found"]},
        "by_sheet": [{"id": s.id, "kind": s.kind, "title": s.title, "teacher": name(s.teacher), "written": s.written, "edition": s.edition, "note": s.note,
                      "copied": len(s.reports), "skipped": s.skipped, "road": [name(x) for x in sorted(s.road)], **group(d[d["sheet"].eq(s.id)])} for s in ss],
        "scores": sheet_scores(d), "by_eye": by_eye(), "changed": rows, "check": to_check(d, rows), "side_by_side": side_by_side(d),
        "not_used": yaml.safe_load((LABELS / "not_used.yaml").read_text(encoding="utf-8")),
        "harder": load("harder.json"), "rehearsal": rehearsal(), "further": with_names(load("further.json")),
        "ways": pd.read_csv(DATA / "ways.csv").to_dict("records"),
    }
    return json.loads(json.dumps(r, ensure_ascii=False, default=lambda z: z.item() if isinstance(z, np.generic) else str(z)).replace("NaN", "null"))
