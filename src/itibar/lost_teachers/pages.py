"""One page for every teacher on the list: who he was, what is recovered, how much of it rests on several students, and what
kind of errors to expect. Written from the committed data and the results of the trials; nothing is typed in by hand."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache

import pandas as pd

from itibar import paths, translate
from itibar.answer_key.report import table
from itibar.lost_teachers import base, shelves

HOME = paths.REPORTS_DIR / "lost_teachers"
DATA, PAGES = HOME / "data", HOME / "teachers"
SITE = "https://haseeb-crescent.github.io/itibar"
SHOWN, LONGEST = 12, 40     # sayings printed on a page, and the longest one printed there, in words
ROWS = [("six or more", 6, 9999), ("three to five", 3, 5), ("two", 2, 2), ("one", 1, 1)]


@lru_cache(maxsize=1)
def english() -> dict:
    """The names, places and openings the site uses."""
    d = pd.read_parquet(translate.DIR / "narrator.parquet", columns=["key", "source", "en", "extra"])
    out = {"long": {}, "short": {}, "arabic": {}}
    for k, a, e, x in d.itertuples(index=False):
        out["long"][int(k)], out["arabic"][int(k)] = e, a
        out["short"][int(k)] = (json.loads(x).get("short") if isinstance(x, str) else None) or e
    p = pd.read_parquet(translate.DIR / "place.parquet", columns=["source", "en"])
    out["place"] = dict(zip(p["source"], p["en"]))
    return out


def name(rid: int, long: bool = False) -> str:
    """A student below nought is a book."""
    if rid < 0:
        return book(-rid)
    return english()["long" if long else "short"].get(int(rid)) or f"narrator {rid}"


@lru_cache(maxsize=1)
def _books() -> dict[int, str]:
    d = pd.read_parquet(paths.OUT_DIR / "books.parquet", columns=["book_id", "compiler_rawi"])
    e = pd.read_parquet(translate.DIR / "book.parquet", columns=["key", "en"])
    title = {int(k): v for k, v in zip(e["key"], e["en"]) if str(k).isdigit()}
    return {int(b): title.get(int(b)) or (name(int(c)) if c == c and c is not None else f"book {b}") for b, c in d.itertuples(index=False)}


def book(b: int) -> str:
    return f"the compiler of {_books().get(b, f'book {b}')}"


def slug(rid: int) -> str:
    s = unicodedata.normalize("NFKD", name(rid)).encode("ascii", "ignore").decode().lower()
    return f"{re.sub(r'[^a-z0-9]+', '-', s).strip('-')}-{rid}"


@lru_cache(maxsize=1)
def openings() -> dict[str, str]:
    """Saying -> its opening in English, as the site shows it."""
    from itibar.site.sayings import SayingCorpus
    con = SayingCorpus(paths.PARQUET_DIR, paths.OUT_DIR, paths.REPORTS_DIR, None, translations=translate.DIR).con
    said = {}
    for t in ("opening", "saying_opening"):
        d = pd.read_parquet(translate.DIR / f"{t}.parquet", columns=["source_sha", "en"])
        for k, e in d.itertuples(index=False):
            said.setdefault(k, e)
    rows = con.execute("SELECT cluster_id, opening FROM reports WHERE opening IS NOT NULL").fetchall()
    con.close()
    return {c: said[translate.sha(o)] for c, o in rows if translate.sha(o) in said}


def link(saying: str) -> str:
    return f"{SITE}/reports/{saying[1:].replace('-', '/', 1)}/"


def short(text: str, words: int = 34) -> str:
    w = text.split()
    return text if len(w) <= words else " ".join(w[:words]) + " …"


def marked(r) -> str:
    """The rebuilt text; the words every student has are bold."""
    out, run = [], []
    for x, k in zip(r.text.split(), r.agreed):
        if k:
            run.append(x)
            continue
        if run:
            out.append(f"**{' '.join(run)}**")
            run = []
        out.append(x)
    return " ".join(out + ([f"**{' '.join(run)}**"] if run else []))


def lost(r, most: int = 5) -> str:
    """The readings that lost, with how many students have each. A reading that only one student has is in the data."""
    n, words = len(r.student_ids), r.text.split()
    xs = sorted((z for z in json.loads(r.lost) if len(z[2]) > 1), key=lambda z: (-len(z[2]), z[0]))[:most]
    return "; ".join(f"for {words[i]}: {x} ({len(k)} of {n})" for i, x, k in xs)


def errors(h: pd.DataFrame) -> dict[str, float]:
    """Out of 100 words of a student who was hidden: how the rebuilt text had them."""
    x = h.assign(w=1 / h.groupby(["man", "saying"])["likeness"].transform("size"))
    t = {c: float((x[c] * x["w"]).sum()) for c in ("same", "swap", "other", "only_hidden", "only_rebuilt")}
    his = t["same"] + t["swap"] + t["other"] + t["only_hidden"]
    return {c: v / his for c, v in t.items()} if his else {}


def join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


class Writer:
    def __init__(self):
        self.men = pd.read_csv(DATA / "teachers.csv").set_index("teacher")
        self.texts = pd.read_parquet(DATA / "texts.parquet")
        self.shelves = pd.read_parquet(DATA / "shelves.parquet")
        h = [pd.read_parquet(base.out_dir() / x / "hidden.parquet") for x in ("A", "B")]
        self.hidden = pd.concat(h, ignore_index=True)
        self.by = {k: self.hidden[self.hidden["period"].eq(k)] for k in self.hidden["period"].unique()}
        con = __import__("itibar.data", fromlist=["views"]).views()
        self.raw = con.execute("SELECT id, name, iqama, rank_no, birth_year FROM rawis").df().set_index("id")

    def page(self, m: int) -> str:
        t = self.men.loc[m]
        x = self.texts[self.texts["teacher"].eq(m)]
        s = self.shelves[self.shelves["teacher"].eq(m)]
        raw = self.raw.loc[m]
        places = [english()["place"].get(p.strip(), p.strip()) for p in str(raw["iqama"] or "").split("،") if p.strip()]
        h = self.hidden[self.hidden["man"].eq(m) & self.hidden["left"].ge(3)]
        own = h.groupby("saying").ngroups
        e, whose = (errors(h), "his own sayings") if own >= 30 else (errors(self.by[t["period"]].query("left >= 3")), "teachers of his time")
        near = h.groupby("saying")[["likeness", "single"]].mean().median() if own else None
        rows = []
        for label, a, b in ROWS:
            z = x[x["students"].between(a, b)]
            if len(z):
                rows.append([label, f"{len(z):,}", f"{z['likely'].median():.0%}".replace("%", ""),
                             f"{z['likely_low'].median():.2f} to {z['likely_high'].median():.2f}"])
                rows[-1][2] = f"{z['likely'].median():.2f}"
        several = int(x["students"].ge(3).sum())
        weak = int(s["line"].eq("one weak line").sum())
        n = len(s)
        src = x[x["source"].notna() & x["source"].gt(0)]
        top = src["source"].astype(int).value_counts().head(6)
        two = src[[sum(k for _, k in json.loads(z)) >= 2 for z in src["sources"]]]
        agree = float((two["source_students"] >= 2).mean()) if len(two) else None
        out = [f"# {name(m, True)}", "", f"{raw['name']}", "",
               "> **This is a reconstruction, not his book.** He left none that we have. The texts below were put back together by comparing what "
               "his students passed on. They are a best guess at what he taught, and never his exact words. "
               "Nothing here says whether a report is true. [How it was done](../../lost_teachers.md).", "",
               "## Who he was", ""]
        line = f"He died in {int(t['died'])} AH"
        line += f" and lived in {join(places)}" if places else ". Our source does not say where he lived"
        out += [line + f". The critics rated him {'among the most trusted' if raw['rank_no'] <= 2 else 'trusted' if raw['rank_no'] == 3 else 'honest, with some slips'} "
                f"(level {int(raw['rank_no'])} of Ibn Ḥajar's 12, 1 being best).", ""]
        if len(top):
            out += ["He names these men most often as his source: " + join([f"{name(int(k))} ({v:,})" for k, v in top.items()]) + ".", ""]
        if agree is not None and len(two) >= 20:
            out += [f"Where two or more students name a source for one saying, at least two of them name the same man in {agree:.0%} of {len(two):,} "
                    "sayings.", ""]
        out += ["## What is recovered", "",
                f"Our books have {n:,} sayings with him in the chain. We rebuilt the {len(x):,} that two or more of his students tell. "
                f"**{several:,} rest on three students or more.** Of the rest, {weak:,} are known through one weak line only.", "",
                table(["students", "sayings", "expected closeness", "usual range"], rows), "",
                "*Closeness* is the share of words two texts have in common: 1 means the same words, 0 means none. The range is where a true version should fall "
                "four times in five. It was measured on men of his own time.", "",
                "## What errors to expect", ""]
        if near is not None and own >= 10:
            out += [f"We hid one student at a time and rebuilt the saying from three others or more ({own} sayings). The middle result was {near['likeness']:.2f}. "
                    f"One other student alone gave {near['single']:.2f}.", ""]
        if e:
            out += [f"Out of 100 words that a hidden student has, judged on {whose}, about:", "",
                    f"- {100 * e['same']:.0f} are in the rebuilt text",
                    f"- {100 * e['swap']:.0f} are there as a common swap, such as “the Prophet” for “the Messenger of Allah”",
                    f"- {100 * e['other']:.0f} have another word in their place",
                    f"- {100 * e['only_hidden']:.0f} are missing, because the other students do not have them",
                    f"- and the rebuilt text has {100 * e['only_rebuilt']:.0f} words that he does not", ""]
        out += ["## Sayings with the most students", "",
                f"Only sayings of up to {LONGEST} words are printed here. **Bold** marks the words that every student has. Then come the main readings that lost, "
                "with how many students have each.", ""]
        best = x[x["words"].between(5, LONGEST)].sort_values(["students", "versions", "saying"], ascending=[False, False, True])
        best = best.drop_duplicates("theme").head(SHOWN)
        for i, r in enumerate(best.itertuples(index=False), 1):
            say = openings().get(r.saying)
            out += [f"**{i}. {short(say).rstrip('.') if say else 'No English opening yet'}** ([all its chains]({link(r.saying)}))", "",
                    f"> {marked(r)}", ""]
            bits = [f"{r.students} students"]
            if r.source == r.source and r.source and r.source > 0:
                k = sum(1 for _ in json.loads(r.sources))
                bits.append(f"his source: {name(int(r.source))}" + (f", as {r.source_students} of them say" if k > 1 else ""))
            bits.append(f"expected closeness {r.likely:.2f} ({r.likely_low:.2f} to {r.likely_high:.2f})")
            z = lost(r)
            out += ["; ".join(bits) + "." + (f" Lost readings: {z}." if z else ""), ""]
        out += ["## The rest", "",
                f"All {len(x):,} texts are in [the data](../data/texts.parquet), under teacher {m}: each word with the students who carry it, the readings that lost, "
                "the source each student names, and the expected range. To print them:", "",
                "```bash", f"uv run python -m itibar.lost_teachers show {m}", "```", ""]
        return "\n".join(out)

    def index(self) -> str:
        rows, n = [], self.texts.groupby("teacher")["students"].agg(["size", lambda z: int((z >= 3).sum())])
        near = self.texts[self.texts["students"].ge(3)].groupby("teacher")["likely"].median()
        home = self.shelves.drop_duplicates("teacher").set_index("teacher")["places"]
        for m, t in self.men.sort_values(["died"]).iterrows():
            rows.append([f"[{name(m)}]({slug(m)}.md)", int(t["died"]), join([p.replace(", no city given", " (no city given)") for p in home[m] if p != "elsewhere"]) or "not recorded", f"{n.loc[m].iloc[0]:,}",
                         f"{n.loc[m].iloc[1]:,}", f"{near[m]:.2f}"])
        return "\n".join(["# The teachers", "",
                          f"{len(rows)} teachers who left no book that we have, in the order they died. Each page is a reconstruction and not the man's book. "
                          "[The report](../../lost_teachers.md) says how it was done and how far to trust it.", "",
                          "*Expected closeness* is for sayings with three students or more: the share of words that the rebuilt text and a true version should "
                          "have in common.", "",
                          table(["teacher", "died (AH)", "lived in", "texts rebuilt", "with three students or more", "expected closeness"], rows, 3), ""])


def write() -> int:
    w = Writer()
    PAGES.mkdir(parents=True, exist_ok=True)
    for f in PAGES.glob("*.md"):
        f.unlink()
    for m in w.men.index:
        (PAGES / f"{slug(m)}.md").write_text(w.page(m), encoding="utf-8")
    (PAGES / "README.md").write_text(w.index(), encoding="utf-8")
    return len(w.men)


def shelf(place: str, year: int, legal: bool = False) -> pd.DataFrame:
    """What could have been learned in a place by a year, in words: which saying, from whom, how it is known and how surely he taught it."""
    d = shelves.standing(pd.read_parquet(DATA / "shelves.parquet"), place, year, legal)
    if not len(d):
        return pd.DataFrame(columns=["saying"])
    t = pd.read_parquet(DATA / "texts.parquet", columns=["teacher", "saying", "text", "likely"])
    d = d.merge(t, how="left", on=["teacher", "saying"])
    return pd.DataFrame({
        "saying": d["saying"], "in_english": [openings().get(q) or "" for q in d["saying"]], "teacher": [name(int(m)) for m in d["teacher"]],
        "died": d["died"], "his_other_places": ["; ".join(p for p in z if p not in (place, "elsewhere")) for z in d["places"]],
        "students": d["students"], "students_lived_in": d["student_places"].map("; ".join), "how_it_is_known": d["line"],
        "he_taught_it": d["odds"].round(2), "teachers_there": d["teachers_there"], "rebuilt_text": d["text"].fillna(""),
        "expected_closeness": d["likely"].round(2)})


def show(m: int) -> str:
    """Everything rebuilt for one teacher, the sayings with the most students first."""
    x = pd.read_parquet(DATA / "texts.parquet", filters=[("teacher", "==", m)]).sort_values(["students", "saying"], ascending=[False, True])
    out = [f"# {name(m, True)}: {len(x):,} rebuilt texts", ""]
    for r in x.itertuples(index=False):
        out += [f"## {r.saying} · {r.students} students · expected {r.likely:.2f} ({r.likely_low:.2f} to {r.likely_high:.2f})", "", marked(r), ""]
        out += [f"Lost readings: {lost(r, 99)}", ""] if json.loads(r.lost) else []
    return "\n".join(out)
