"""One page for every teacher on the list: who he was, what is recovered, how much of it rests on several students, what kind of
errors to expect, and for each saying a version that one of his students really told, with the voted text under it. Written from the committed data and the results of the trials; nothing is typed in by hand."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache

import pandas as pd

from itibar import paths, translate
from itibar.answer_key.report import table
from itibar.lost_teachers import base, shelves
from itibar.numbering import standard_ref

HOME = paths.REPORTS_DIR / "lost_teachers"
DATA, PAGES = HOME / "data", HOME / "teachers"
SITE = "https://haseeb-crescent.github.io/itibar"
SHOWN, LONGEST = 12, 40     # sayings printed on a page, and the longest text printed there, in words
SHARED = "The words most students share, in order"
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
    """The version really told, as the book has it; the words every student has are bold."""
    text, out, at = r.closest_text, [], 0
    for a, b in json.loads(r.closest_marks):
        out += [text[at:a], f"**{text[a:b]}**"]
        at = b
    return " ".join("".join([*out, text[at:]]).split())


def cite(b: int, no: int, hadith: int, linked: bool = True) -> str:
    """A report by the standard number where we have one (`itibar.numbering`), or else by the book and our source's own number."""
    ref = standard_ref(int(hadith))
    if ref is None:
        return f"{book(int(b)).removeprefix('the compiler of ')}, no. {int(no)}"
    return f"[{ref[0]}]({ref[1]})" if linked else ref[0]


def told_by(r, linked: bool = True) -> str:
    """Whose version it is, and where it stands."""
    who = [int(r.closest_student), *map(int, r.closest_with)]
    at = cite(r.closest_book, r.closest_no, r.closest_hadith, linked)
    return f"the compiler himself, in {at}" if who == [-int(r.closest_book)] else f"{join([name(p) for p in who])}, in {at}"


def length(r) -> str:
    """A warning where he tells much more or much less than the others."""
    if not r.closest_length:
        return ""
    return f"This telling is much {r.closest_length} than most: {int(r.closest_words)} words, where the middle one of the others has {r.others_words:g}."


def lost(r, most: int = 5) -> str:
    """The readings that lost the vote, with how many students have each. A reading that only one student has is in the data."""
    n, words = len(r.student_ids), r.voted_text.split()
    xs = sorted((z for z in json.loads(r.lost) if len(z[2]) > 1), key=lambda z: (-len(z[2]), z[0]))[:most]
    return "; ".join(f"for {words[i]}: {x} ({len(k)} of {n})" for i, x, k in xs)


def errors(h: pd.DataFrame) -> dict[str, float]:
    """Out of 100 words of a student who was hidden: how the voted text had them."""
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
        self.hidden["closest"] = pd.concat([pd.read_parquet(base.out_dir() / x / "closest.parquet") for x in ("A", "B")], ignore_index=True)["closest"]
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
        near = h.groupby("saying")[["likeness", "closest", "single"]].mean().median() if own else None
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
               "> **This is a reconstruction, not his book.** He left none that we have. For each saying the page first prints a version that one of his "
               "students really told: the one closest to all the others, whole, with the student and the book. Under it are the words that most students "
               "share, in order. That second text was put together by counting words. It is our measuring tool, and is often not a proper sentence. "
               "Neither one is his exact words, and nothing here says whether a report is true. [How it was done](../../lost_teachers.md).", "",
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
                f"Our books have {n:,} sayings with him in the chain. We compared the {len(x):,} that two or more of his students tell. "
                f"**{several:,} rest on three students or more.** Of the rest, {weak:,} are known through one weak line only.", "",
                table(["students", "sayings", "expected closeness", "usual range"], rows), "",
                "*Closeness* is the share of words two texts have in common: 1 means the same words, 0 means none. The figures are for the words most students "
                "share. The range is where a true version should fall four times in five. It was measured on men of his own time.", "",
                "## What errors to expect", ""]
        if near is not None and own >= 10:
            out += [f"We hid one student at a time and set what three others or more tell against him ({own} sayings). The words most of them share came to "
                    f"{near['likeness']:.2f} in the middle case. The real version closest to the others came to {near['closest']:.2f}. One other student gives "
                    f"{near['single']:.2f} on average.", ""]
        if e:
            out += [f"Out of 100 words that a hidden student has, judged on {whose}, about:", "",
                    f"- {100 * e['same']:.0f} are among the words most students share",
                    f"- {100 * e['swap']:.0f} are there as a common swap, such as “the Prophet” for “the Messenger of Allah”",
                    f"- {100 * e['other']:.0f} have another word in their place",
                    f"- {100 * e['only_hidden']:.0f} are missing, because the other students do not have them",
                    f"- and the shared words have {100 * e['only_rebuilt']:.0f} that he does not", ""]
        out += ["## Sayings with the most students", "",
                f"Only sayings of up to {LONGEST} words are printed here. First comes a version really told, as the book has it. **Bold** marks the words in it that "
                "every student has. Then come the words most students share, and the main readings that lost, with how many students have each. "
                "The number after a book is the standard one for the six books and the Muwaṭṭaʾ, and our source's own for the rest.", ""]
        best = x[x["words"].between(5, LONGEST) & x["closest_words"].le(LONGEST)].sort_values(["students", "versions", "saying"], ascending=[False, False, True])
        best = best.drop_duplicates("theme").head(SHOWN)
        for i, r in enumerate(best.itertuples(index=False), 1):
            say = openings().get(r.saying)
            out += [f"**{i}. {short(say).rstrip('.') if say else 'No English opening yet'}** ([all its chains]({link(r.saying)}))", "",
                    f"> {marked(r)}", "", f"Told by {told_by(r)}. {length(r)}".rstrip(), "", f"*{SHARED}:* {r.voted_text}", ""]
            bits = [f"{r.students} students"]
            if r.source == r.source and r.source and r.source > 0:
                k = sum(1 for _ in json.loads(r.sources))
                bits.append(f"his source: {name(int(r.source))}" + (f", as {r.source_students} of them say" if k > 1 else ""))
            bits.append(f"expected closeness of the shared words {r.likely:.2f} ({r.likely_low:.2f} to {r.likely_high:.2f})")
            z = lost(r)
            out += ["; ".join(bits) + "." + (f" Lost readings: {z}." if z else ""), ""]
        out += ["## The rest", "",
                f"All {len(x):,} sayings are in [the data](../data/texts.parquet), under teacher {m}: the closest real version with its student and book, the words most "
                "students share and who carries each, the readings that lost, the source each student names, and the expected range. To print them:", "",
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
                          "*Expected closeness* is for sayings with three students or more: the share of words that the words most students share and a true "
                          "version should have in common.", "",
                          table(["teacher", "died (AH)", "lived in", "sayings with two students or more", "with three or more", "expected closeness"], rows, 3), ""])


def write() -> int:
    w = Writer()
    PAGES.mkdir(parents=True, exist_ok=True)
    for f in PAGES.glob("*.md"):
        f.unlink()
    for m in w.men.index:
        (PAGES / f"{slug(m)}.md").write_text(w.page(m), encoding="utf-8")
    (PAGES / "README.md").write_text(w.index(), encoding="utf-8")
    return len(w.men)


CLOSEST = ["closest_text", "closest_marks", "closest_student", "closest_with", "closest_book", "closest_no", "closest_hadith", "closest_words", "others_words", "closest_length"]


def shelf(place: str, year: int, legal: bool = False) -> pd.DataFrame:
    """What could have been learned in a place by a year, in words: which saying, from whom, how it is known and how surely he taught it."""
    d = shelves.standing(pd.read_parquet(DATA / "shelves.parquet"), place, year, legal)
    if not len(d):
        return pd.DataFrame(columns=["saying"])
    t = pd.read_parquet(DATA / "texts.parquet", columns=["teacher", "saying", *CLOSEST, "voted_text", "likely"])
    d = d.merge(t, how="left", on=["teacher", "saying"])
    has = [r if isinstance(r.voted_text, str) else None for r in d.itertuples()]
    return pd.DataFrame({
        "saying": d["saying"], "in_english": [openings().get(q) or "" for q in d["saying"]],
        "closest_real_version": [r.closest_text if r else "" for r in has], "told_by": [told_by(r, False) if r else "" for r in has],
        "its_length": [length(r) if r else "" for r in has], "teacher": [name(int(m)) for m in d["teacher"]],
        "died": d["died"], "his_other_places": ["; ".join(p for p in z if p not in (place, "elsewhere")) for z in d["places"]],
        "students": d["students"], "students_lived_in": d["student_places"].map("; ".join), "how_it_is_known": d["line"],
        "he_taught_it": d["odds"].round(2), "teachers_there": d["teachers_there"], "words_most_students_share": d["voted_text"].fillna(""),
        "expected_closeness": d["likely"].round(2)})


def show(m: int) -> str:
    """Everything we have for one teacher, the sayings with the most students first."""
    x = pd.read_parquet(DATA / "texts.parquet", filters=[("teacher", "==", m)]).sort_values(["students", "saying"], ascending=[False, True])
    out = [f"# {name(m, True)}: {len(x):,} sayings", ""]
    for r in x.itertuples(index=False):
        out += [f"## {r.saying} · {r.students} students", "", marked(r), "", f"Told by {told_by(r)}. {length(r)}".rstrip(), "",
                f"{SHARED}: {r.voted_text} (expected closeness {r.likely:.2f}, {r.likely_low:.2f} to {r.likely_high:.2f})", ""]
        out += [f"Lost readings: {lost(r, 99)}", ""] if json.loads(r.lost) else []
    return "\n".join(out)
