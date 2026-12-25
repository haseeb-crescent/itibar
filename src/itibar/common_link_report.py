"""reports/common_link_rules.md: ours and Juynboll's common-link rule side by side (DECISIONS D266-D270).

    python -m itibar.common_link_report tables    # copy the small result tables to reports/common_link_rules/
    python -m itibar.common_link_report           # write the report from those committed tables

The report reads nothing else but the predictions, the committed claims and the committed source pages, so a fresh
checkout can write it again. Each sentence that says which way a result goes is checked against the numbers (`must`):
if a rerun turns a result, the report stops instead of saying the old thing.
"""
from __future__ import annotations

import argparse
import json
import re
from functools import lru_cache

import pandas as pd

from itibar import paths
from itibar.common_link_rules import ALL, HIS_BOOKS, LOOSE, OUT, RUNS, TABLES, grades
from itibar.network_unit_report import table

REPORT = paths.REPORTS_DIR / "common_link_rules.md"
NAMES = ("census", "census_top", "moved", "network_stats", "network_scores", "network_counts", "wording_stats",
         "wording_scores", "pivots", "graded", "published", "opening")
TOP = 60                                                 # rows of census_top kept per rule and set of books
COLUMNS = {"default": "ours, all books", "juynboll": "**his, all books**", "juynboll_strict": "his, stricter (3, 3)",
           "itibar_sources": "ours, his books", "juynboll_sources": "his, his books"}
# Ibn al-Madīnī's six men, on whom he says the chains turn (Ibn Abī Ḥātim, al-Jarḥ wa-l-taʿdīl 1/34)
SIX_MEN = (7272, 6123, 6458, 8208, 6155, 3629)
SIX_QUOTE = {"source": "jarh_2170", "page_id": 61, "from": "نظرت فاذا الاسناد", "to": "والاعمش"}


def must(ok: bool, what: str) -> None:
    if not ok:
        raise ValueError(f"the report says what the tables no longer do: {what}")


# ---------------------------------------------------------------- the committed tables

@lru_cache
def english() -> dict[int, str]:
    d = pd.read_parquet(paths.ROOT / "translations" / "narrator.parquet", columns=["key", "en", "extra"])
    return {int(k): (json.loads(x) if x else {}).get("short") or en for k, en, x in zip(d["key"], d["en"], d["extra"])}


def tables() -> None:
    """The small result tables, committed beside the report. The long ones (every unit's links, every case's pivot) stay
    in out/common_link_rules, where `python -m itibar.common_link_rules all` writes them again."""
    TABLES.mkdir(parents=True, exist_ok=True)
    for n in NAMES:
        d = pd.read_parquet(OUT / f"{n}.parquet")
        if n == "census_top":
            d = d[(d["rank"] <= TOP) | d["rawi_id"].isin(SIX_MEN)].copy()
            d["name"] = d["rawi_id"].map(english())
        d.to_parquet(TABLES / f"{n}.parquet", index=False)


@lru_cache
def read(name: str) -> pd.DataFrame:
    return pd.read_parquet(TABLES / f"{name}.parquet")


def link(*names: str) -> str:
    return "Table" + ("s" if len(names) > 1 else "") + ": " + ", ".join(
        f"[{n}.parquet](common_link_rules/{n}.parquet)" for n in names) + "."


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def of(n: int, total: int) -> str:
    return f"{pct(n / total)} ({int(n):,} of {int(total):,})" if total else "none"


class Stat:
    def __init__(self, name: str, **keys):
        d = read(name)
        for k, v in keys.items():
            d = d[d[k].eq(v)]
        self.d = d.set_index("stat")

    def __getitem__(self, stat: str):
        return self.d.loc[stat]


def points(r) -> str:
    return "none" if pd.isna(r.point) else f"{100 * r.point:+.1f} [{100 * r.lo:+.1f}, {100 * r.hi:+.1f}] points"


def share(r) -> str:
    return "none" if pd.isna(r.point) else f"{pct(r.point)} [{100 * r.lo:.1f}, {100 * r.hi:.1f}]"


def ratio(r) -> str:
    return "none" if pd.isna(r.point) else f"{r.point:.2f} [{r.lo:.2f}, {r.hi:.2f}]"


def years(r) -> str:
    return "none" if pd.isna(r.point) else f"{r.point:+.0f} [{r.lo:+.0f}, {r.hi:+.0f}] years"


def net(run: str, unit: str = "G") -> Stat:
    return Stat("network_stats", run=run, unit=unit)


def word(run: str, half: str) -> Stat:
    return Stat("wording_stats", run=run, half=half)


def census(scope: str, rule: str, books: str = ALL) -> pd.Series:
    d = read("census")
    return d[d["scope"].eq(scope) & d["rule"].eq(rule) & d["books"].eq(books)].iloc[0]


def count(run: str, what: str, unit: str = "G") -> pd.Series:
    d = read("network_counts")
    return d[d["run"].eq(run) & d["what"].eq(what) & d["unit"].eq(unit)].iloc[0]


def rows_by_run(cells) -> list[list]:
    """A row for each of the five runs: its name, then what `cells(run)` gives."""
    return [[COLUMNS[r], *cells(r)] for r in RUNS]


# ---------------------------------------------------------------- the sections

def plain() -> str:
    ours, his = census("G", "itibar"), census("G", "juynboll")
    ours_b, his_b = census("G", "itibar", HIS_BOOKS), census("G", "juynboll", HIS_BOOKS)
    a, b = net("default"), net("juynboll")
    must(his.companions / his.pairs < 0.3 < 0.5 < ours.companions / ours.pairs, "companions are half of ours, few of his")
    must(b["law"].hi < 0 and a["law"].lo < 0 < a["law"].hi, "law turns under his rule only")
    must(a["dives_late"].hi < 25 and b["dives_late"].lo > 0 and b["dives_late"].point >= 25, "his dives are later")
    must(a["dives_bad"].lo > 0.5 and b["dives_bad"].hi < 0.5, "most of our dives are distrusted, most of his are not")
    must(min(a["joins_down"].lo, b["joins_down"].lo) > 0.8, "later chains join at or below either common link")
    w, v = word("default", "held_out"), word("juynboll", "held_out")
    must(max(w["additions_cl_ratio"].hi, v["additions_cl_ratio"].hi) < 0.9, "fewer additions at either common link")
    p, q = pivot("default", "exact"), pivot("juynboll", "exact")
    m = read("moved").set_index(["books", "scope", "rule"]).loc[(ALL, "G", "juynboll")]
    return f"""## In plain words

A hadith comes down through chains of narrators. Draw all its chains together and they usually run through a few men at
the top and then spread out. Where they spread matters, because scholars read history from the narrator who stands
there. G. H. A. Juynboll held that he is the man who put the saying into circulation. Harald Motzki held that he is the
first great collector of something older. But where exactly do the chains "spread"? This report compares two answers.

**The two names.**

- **The common link** is Juynboll's. It is the earliest narrator with at least **three** students who each passed the
  saying to at least **two** of their own. He set aside a thin line (one student, then one pupil, then one book),
  because he thought such lines were often added later.
- **The first split** is this project's own measure, and it asks for much less. It is the earliest narrator at whom the
  chains divide into two lines that both carry on into the books. So a single late or mistaken chain can move it.

**Why this report exists.** The project first called its own measure the common link, and at times credited the results
to Juynboll. With every book, the first split is a companion of the Prophet in {pct(ours.companions / ours.pairs, 0)} of
cases. The common link is a companion in {pct(his.companions / his.pairs, 0)} of cases, and in
{pct(his_b.companions / his_b.pairs, 0)} on the books he worked from. So it is wrong to say that on Juynboll's method half
of the common links are companions.

**Where the two differ.**

- **Common links are fewer, and later.** {pct(his.with_link / his.units, 0)} of the themes have one;
  {pct(ours.with_link / ours.units, 0)} have a first split. The median death year of the common links is
  {his.median_death:.0f} AH, and of the first splits {ours.median_death:.0f}. Of the {m.found:,} themes with a common
  link, it is the same man or men as the first split in {m.same:,}. In {m.some_shared:,} more the two share some of their
  narrators. In the other {m.none_shared:,} they share none, and the common link is lower down.
- **Chains that go around him look different.** Juynboll called them dives.
  {pct(count("default", "route_dive").n / count("default", "route_dive").of)} of all routes go around the first split. Most
  of these have a distrusted narrator, and they are no later than the other chains.
  {pct(count("juynboll", "route_dive").n / count("juynboll", "route_dive").of)} go around the common link. Most of these do
  *not* have a distrusted narrator, and they are recorded about {b["dives_late"].point:.0f} years later. He expected
  dives to be late, and only the common link shows it. On his own nine books there is no clear difference.
- **Law.** He and Joseph Schacht expected legal sayings to spread later than others. By first splits there is no clear
  difference. By common links it goes the other way: those of legal sayings fall in the second century or later somewhat
  *less* often than the rest.
- **The critics.** When a medieval critic faults a report, he names the man at whom its chains divide. In the half of the
  disputes tested here, that man is the common link {pct(q.point, 0)} of the time, and the first split
  {pct(p.point, 0)}.

**Where they agree.**

- About nine in ten later chains join the older ones at the common link or below him, or copy an older book. Few go
  above him. The same holds for the first split.
- New meaning enters a saying at the common link about *half* as often as at the narrators below him, and the same holds
  for the first split. If he had shaped the saying, as Juynboll held, we would expect more there, not less.
- Neither measure finds men of Iraq more often in legal sayings than in the rest.

**One warning.** We checked our version of his rule against {graded_count()} judgments that he printed himself. The
common link did not match the men he named more often than the first split did. We looked for the cause before reading
anything else: he often called a man a common link who does not meet the line he had stated. [The check](#3-the-check-on-his-own-cases)
gives the details. These results follow the rule as he wrote it down, not his judgment in each case."""


def graded_count() -> int:
    """His printed grades that can be scored, without those reported second-hand."""
    return sum("skip" not in e and e["source"] == "preview" for e in grades()["entries"])


def rules_section() -> str:
    return f"""## 1. The two rules

A **student** of a narrator is anyone who has the saying directly from him in a chain: a narrator, an unnamed person, or
a compiler who heard it from him. A compiler's own book is not his student.

| rule | common link | standing |
|---|---|---|
| ours (`itibar`) | the uppermost narrator with two branches that each reach a book or branch again | the project's rule since its first version; the earlier predictions were registered against it |
| his (`juynboll`) | the uppermost narrator with three students who each have two students | **his**, as his text states it |
| his, stricter (`juynboll_strict`) | the same, with three students who each have three | robustness; Motzki and others report his rule this way |

"Uppermost" means that no other narrator who qualifies stands above him.

**How the names are used from here on.** The sections below follow the tests as they were registered, so they speak of
*our* common link and *his*. Ours is the first split of the plain words above; his is the common link.

**Where his numbers come from.** The introduction to his *Encyclopedia of Canonical Ḥadīth* (Brill, 2007) defines a
partial common link as a pupil who "has himself two or more pupils" (p. xx). It says that one cannot be sure of a common
link with fewer than three credible ones (p. xxi), and calls a man with at most two only a *seeming* common link
(p. xxii). So both numbers are fixed by his own text. Motzki gives three and three (*Analysing Muslim Traditions*, 2010,
p. 57 and p. 80 n. 110). He also reports that Juynboll admitted the demand was not met all the way down, and the phrase
"somewhat excessive" is Motzki's. DECISIONS D266 has the passages.

**What he claimed for the common link.** Not only a date. His introduction calls him a likely candidate for having brought
the saying, or its wording, into circulation (p. xx).

**His books.** He worked from al-Mizzī's index of the Six Books, with al-Nasāʾī's larger *Sunan*, and added Mālik's
*Muwaṭṭaʾ* and Ibn Abī Shayba's *Muṣannaf* (D267). "His books" below means these nine. In the encyclopedia he also cites
a dozen more collections, which matter in [section 3](#3-the-check-on-his-own-cases).

**Book copying.** Where a book such as the *Muwaṭṭaʾ* already holds the saying, the project's network tests cut the chain
there, since what follows is the copying of a book. Juynboll never made that cut, so the census and his own cases are
read from whole chains."""


def opening_section() -> str:
    d = read("opening")
    who = {"5913": "ʿUmar", "5719": "ʿAlqama", "8272": "Yaḥyā b. Saʿīd", "6796": "al-Taymī"}

    def cell(state, books, cut, rule):
        r = d[d["chains_as"].eq(state) & d["books"].eq(books) & d["impossible_dropped"].eq(cut) & d["rule"].eq(rule)].iloc[0]
        return ", ".join(who[v] for v in r.links) or "nobody", int(r.chains)
    rows = []
    for label, state, books, cut in (
            ("Six Books", "corrected", "six", False), ("his books", "corrected", HIS_BOOKS, False),
            ("all books", "corrected", ALL, False), ("all books, without impossible links", "corrected", ALL, True),
            ("all books, before the correction", "source", ALL, False),
            ("the same, without impossible links", "source", ALL, True)):
        cells = [cell(state, books, cut, r) for r in ("itibar", "juynboll", "juynboll_strict")]
        rows.append([label, f"{cells[0][1]:,}", *[c[0] for c in cells]])
    must([r[2] for r in rows] == ["Yaḥyā b. Saʿīd"] * 2 + ["ʿAlqama"] * 2 + ["ʿUmar", "ʿAlqama"], "ours for theme 319")
    must(all(r[3] == r[4] == "Yaḥyā b. Saʿīd" for r in rows), "his for theme 319")
    must([r[1] for r in rows[:3]] == ["32", "32", "335"], "ʿUmar's chains")
    return f"""## 2. "Actions are only by intentions"

In Juynboll's nine books every chain of this saying runs ʿUmar → ʿAlqama → Muḥammad b. Ibrāhīm al-Taymī → Yaḥyā b. Saʿīd
al-Anṣārī, and spreads from Yaḥyā. He called it the clearest common link he had found. The classical critics also say that the
saying turns on Yaḥyā.

{table(["books", "ʿUmar's chains", "ours", "his", "his, stricter"], rows)}

{link("opening")}

**Eleven chains avoid Yaḥyā.** All are in books from 354 AH on. Each was read against its own text:

- **Six were errors of the database** (320050–320055, al-Subkī). Their text says only "Yaḥyā b. Saʿīd". The database took
  him for Yaḥyā b. Saʿīd *al-Qaṭṭān*, who says himself that he was born at the start of 120 AH. His supposed teacher
  al-Taymī died in 119, 120 or 121. Al-Anṣārī is meant, and al-Mizzī's index says so for this route.
- **Five are real.** Al-Rabīʿ b. Ziyād names another man, Muḥammad b. ʿAmr, in Yaḥyā's place (469869, 483205, 523109,
  523110, 540745). The critics knew this route and judged it a mistake. It was transmitted, so it stays.

Seven of the eleven had a link that the continuity rule calls impossible: the six errors, and 540745.

**Two more chains skipped ʿAlqama** (349231 and 349232, al-Qāḍī ʿIyāḍ). Their own text names him, with a slip in his
father's name, and the database left him out. That made al-Taymī hear from ʿUmar, who had died before he was born.

All eight are corrected in the open, with the evidence ([chain_corrections.yaml](../config/chain_corrections.yaml), D269).
They are the only chains corrected anywhere: the same kinds of error in other themes stay as the source has them.
The source data is not touched.

**Why ours says ʿAlqama.** Our rule needs only a second branch, and one chain is enough to make one. Three routes each lift
our common link a step above Yaḥyā:

- al-Rabīʿ's five chains give al-Taymī a second student, so the common link moves from Yaḥyā to al-Taymī;
- one late chain (519989, Ibn ʿAsākir, sixth century) names a Muḥammad b. *Sulaymān* in place of al-Taymī. That gives
  ʿAlqama a second student. It is probably a slip, but the text really says it, so it stays;
- the two chains that skipped ʿAlqama gave ʿUmar a second student. With those repaired, or dropped as impossible, ʿUmar has
  one student again, and the common link is ʿAlqama.

None of this moves his. A lone student with a thin line below him does not count, and Yaḥyā stays the common link under
both his settings and on every set of books."""


def grades_table() -> tuple[str, dict]:
    g = read("graded")
    g = g[g["source"].eq("preview")]
    cl = g["grade"].eq("CL")
    out, n = {}, {"CL": int(g[cl]["mizzi"].add(g[cl]["name"]).nunique()), "other": int(
        g[~cl]["mizzi"].add(g[~cl]["name"]).nunique())}
    rows = []
    for books, label in ((HIS_BOOKS, "his nine"), ("juynboll_references", "with the collections he cites"), (ALL, "all")):
        cells = []
        for kind, mask in (("CL", cl), ("other", ~cl)):
            for rule in ("itibar", "juynboll", "juynboll_strict"):
                met = int(g[mask & g["books"].eq(books) & g["rule"].eq(rule)]["met"].sum())
                out[books, kind, rule] = met
                cells.append(f"{met} of {n[kind]}")
        rows.append([label, *cells])
    return table(["books", "common links named: ours", "his", "stricter", "seeming ones not named: ours", "his",
                  "stricter"], rows), {"n": n, **out}


def names(study: str, rule: str, books: str) -> list[str]:
    d = read("published")
    return list(d[d["study"].eq(study) & d["rule"].eq(rule) & d["books"].eq(books) & d["claim"].eq("hub")].iloc[0].links)


def line7() -> dict[str, str]:
    """Line 7 of the predictions, scored as they fix it: S on his own cases and books, R on the alms, C on theme 319."""
    _, m = grades_table()
    alms, acts = names("nafi", "juynboll", ALL), names("enc", "juynboll", ALL)
    return {"S": "met" if m[HIS_BOOKS, "CL", "juynboll"] > m[HIS_BOOKS, "CL", "itibar"] else "not met",
            "R": "met" if "7863" in alms else "not met", "C": "met" if acts == ["8272"] else "not met"}


def check_section() -> str:
    t, m = grades_table()
    n = m["n"]
    must(line7() == {"S": "not met", "R": "met", "C": "met"}, "line 7")
    must("7863" in names("nafi", "juynboll", HIS_BOOKS), "his rule names Nāfiʿ on his own books too")
    g = read("graded")
    g = g[g["source"].eq("preview") & g["rule"].eq("juynboll")]
    ref = g[g["books"].eq("juynboll_references")]
    cl = ref[ref["grade"].eq("CL")]
    few, above = cl[cl["students_2"] < 3], cl[(cl["students_2"] >= 3) & ~cl["named"]]
    must(len(few) == 8 and len(above) == 3, "eight below his own line, three with a man above")
    grid = []
    for mm, p in ((2, 2), (3, 2), (4, 2), (3, 1), (3, 3)):
        cells = []
        for b in (HIS_BOOKS, "juynboll_references"):
            x = g[g["books"].eq(b)]
            hit, c = x[f"students_{p}"] >= mm, x["grade"].eq("CL")
            cells += [f"{int((hit & c).sum())} of {int(c.sum())}", f"{int((hit & ~c).sum())} of {int((~c).sum())}"]
        grid.append([f"{mm} students with {p}", *cells])
    sil = read("graded")
    sil = sil[sil["source"].eq("silfiani") & sil["rule"].eq("juynboll") & sil["books"].eq("juynboll_references")]
    case = [[f"{r.mizzi}", r.tradition, r.name, f"{r.students}", f"{r.students_2}",
             "yes" if r.named else "no: a man above him qualifies" if r.students_2 >= 3 else "no"]
            for r in cl.sort_values(["students_2", "mizzi"], ascending=[False, True]).itertuples()]
    return f"""## 3. The check on his own cases

Before any other result was read, we asked whether our version of his rule finds the men he named. It is scored on the
traditions he grades in the pages of the encyclopedia that could be read: {n["CL"]} where he calls the man a common link,
and {n["other"]} where he calls him only a *seeming* one. The grades were committed before any common link was computed
([juynboll_grades.yaml](../labels/ilal/replication/juynboll_grades.yaml)).

{t}

{link("graded")}

**The check failed.** On his nine books his rule names {m[HIS_BOOKS, "CL", "juynboll"]} of his {n["CL"]} common links, and
ours names {m[HIS_BOOKS, "CL", "itibar"]}. His rule is better only at leaving out the men he doubted
({m[HIS_BOOKS, "other", "juynboll"]} of {n["other"]} against {m[HIS_BOOKS, "other", "itibar"]}).

**Why it failed.** The graphs are not the problem. Where he gives a number, we count the same: six partial common links
for "Actions are only by intentions" and four for al-Mizzī's no. 17933. Silfiani, Wahid and Kalsum (2026) drew seven of
his bundles by hand, and our counts match all six that can be compared. The men are missed for three other reasons:

1. **He went below his own line.** Counting the collections he cites, {len(few)} of the {n["CL"]} men he calls common links
   have two partial common links or fewer. Three of them have none. Silfiani and her co-authors found the same: only four
   of their seven cases fit his stated criteria.
2. **He counted from more books than the nine.** With the other collections he cites, his rule names
   {m["juynboll_references", "CL", "juynboll"]}, as many as ours.
3. **He set men aside by judgment.** In {len(above)} cases a man above also qualifies, and Juynboll passes over him. For the
   alms of Ramadan the rule gives Nāfiʿ, whom he thought only a seeming common link, instead of Mālik.

{table(["no.", "tradition", "his common link", "students", "of them with two or more", "named by his rule"], case)}

*Counted on his books and the collections he cites.*

**No other numbers would have worked better.** This grid was made after the result was known. It shows how many of his
common links have enough students, and how many of the men he doubted do too:

{table(["asked for", "his nine books: common links", "seeming ones", "with those he cites: common links", "seeming ones"], grid)}

Asking for less finds more of his men, and more of the men he doubted. So the rule stays as he wrote it. The census below
also shows a looser reading, two students with two each, because he sometimes settled for that. It was added after this
check (D270).

**The other two accounts passed this line.**

- *Real transmission.* Motzki thought that Juynboll found Mālik, not Nāfiʿ, behind the alms of Ramadan because he left out
  early collections. With every book his rule does name Nāfiʿ. But it names Nāfiʿ on his own nine books too, so the
  missing collections are not what decides it.
- *The critics.* They say that "Actions are only by intentions" turns on Yaḥyā b. Saʿīd. With every book, his rule names
  him and nobody else.

{published_table()}"""


def published_table() -> str:
    d = read("published")
    d = d[d["claim"].eq("hub")]
    lost = d[d["rawi_id"].isna()].drop_duplicates(["study", "name"])
    must(list(lost["study"]) == ["p89"], "one named man is not on our chains")
    d = d[d["rawi_id"].notna()].drop_duplicates(["study", "slug", "rawi_id", "books", "rule"])
    rows = []
    for own, label in ((True, "Juynboll's own two studies"), (False, "other published studies")):
        x = d[d["his_own"].eq(own)]
        n = int(len(x[["study", "slug", "rawi_id"]].drop_duplicates()))
        rows.append([label, n, *[int(x[x["books"].eq(b) & x["rule"].eq(r)]["named"].sum())
                                 for b in (ALL, HIS_BOOKS) for r in ("itibar", "juynboll", "juynboll_strict")]])
    return f"""**Published studies.** The studies in [the case files](cases/README.md) also name a common link. This comparison is
exploratory, since our rule's results for them were already published. It counts the named men that each rule gives as a
common link of the study's own chains:

{table(["studies", "men named", "all books: ours", "his", "stricter", "his books: ours", "his", "stricter"], rows)}

{link("published")} One more man, in the study of Syria's merits, could not be matched to a narrator on our chains. His own
studies are the encyclopedia's entry on Yaḥyā b. Saʿīd and the 1993 article on Nāfiʿ. The
article could not be obtained when this table was made, so its claims were read through Motzki's quotations and the
encyclopedia. It has since been read and encoded ([the Nāfiʿ file](cases/nafi_file.md)). His 1989 article
on sayings about women is still waiting for its text."""


def scores_section() -> str:
    s, w = read("network_scores"), read("wording_scores")
    seven = line7()
    parts = [("2a law", "Law: later common links?"), ("2b Iraq", "Law: more Iraqi common links?"),
             ("3 joins", "Where later chains join"), ("4a dives, reliability", "Dives: carried by distrusted narrators?"),
             ("4b dives, date", "Dives: later?"), ("4c dives, books", "Dives: more in two late collections?"),
             ("5 additions", "Additions at the common link"), ("7", "His own cases")]
    rows = []
    for key, label in parts:
        cells = []
        for acc in "SRC":
            if key == "7":
                cells.append(f"**{seven[acc]}**")
                continue
            d = w[w["half"].eq("held_out")] if key == "5 additions" else s
            x = d[d["part"].eq(key) & d["account"].eq(acc)].set_index("run")["score"]
            cells.append("–" if x.empty else f"**{x['juynboll']}** ({x['default']})")
        rows.append([label, *cells])
    return f"""## 4. The predictions, scored

Each account's expectation was committed before any of these tests ran
([common_link_rules_predictions.md](common_link_rules_predictions.md)). The first word is the score under his rule with
every book. The word in brackets is the score under ours.

{table(["test", "skeptical (Schacht, Juynboll)", "real transmission (Motzki)", "the critics"], rows)}

*Met* and *not met* use the margins registered for the earlier tests: 5 points for a share, 0.10 for a ratio, 25 years for
a date, with a 95% interval over reports. *Unclear* is anything between. *Mixed* means that themes and companions' reports
give different scores. A dash means that the account predicts nothing. The last row is scored on his books for the
skeptical account and on every book for the other two, and has no score under our rule.

{link("network_scores", "wording_scores")} The stricter rule and his nine books are in the same tables, unscored in the
predictions."""


def census_section() -> str:
    rows = []
    labels = {"itibar": "ours", "juynboll": "**his**", "juynboll_strict": "his, stricter", LOOSE: "looser (2, 2), added later"}
    for scope, name in (("G", "themes"), ("K_six", "companions' reports in the Six Books")):
        for books, b in ((ALL, "all"), (HIS_BOOKS, "his")):
            for rule, lab in labels.items():
                c = census(scope, rule, books)
                rows.append([name, b, lab, of(c.with_link, c.units), of(c.companions, c.pairs),
                             f"{c.median_death:g}", of(c.before_100, c.dated)])
    mv = [["themes" if m.scope == "G" else "companions' reports", "all" if m.books == ALL else "his", labels[m.rule],
           f"{m.found:,} of {m.units:,}", of(m.same, m.found), of(m.some_shared, m.found), of(m.none_shared, m.found)]
          for m in read("moved").itertuples() if m.rule != LOOSE]
    say = [[lab, b, *[f"{of(c.with_link, c.units)}; companions {of(c.companions, c.pairs)}" for c in
                      (census("C", rule, books), census("R", rule, books))]]
           for rule, books, lab, b in (("itibar", ALL, "ours", "all"), ("juynboll", ALL, "**his**", "all"),
                                       ("juynboll", HIS_BOOKS, "his", "his"))]
    t = read("census_top")
    lists = [t[t["books"].eq(b) & t["rule"].eq(r)].sort_values("rank") for b, r in (
        (ALL, "itibar"), (ALL, "juynboll"), (HIS_BOOKS, "juynboll"))]

    def who(x, i):
        r = x.iloc[i]
        return f"{'**' if r.rawi_id in SIX_MEN else ''}{r['name']}{'**' if r.rawi_id in SIX_MEN else ''}" + (
            " (companion)" if r.is_companion else "") + f" {r.themes:,}"
    top = [[i + 1, *[who(x, i) for x in lists]] for i in range(20)]

    def rank(x, r):
        y = x[x["rawi_id"].eq(r)]
        return f"{int(y.iloc[0]['rank'])}" if len(y) else "–"
    en = english()
    six = [[en[r], *[rank(x, r) for x in lists]] for r in SIX_MEN]
    inside = [sum(int(v[k]) <= 20 for v in six if v[k] != "–") for k in (1, 2, 3)]
    from itibar.cases import quotes
    q = quotes.quote(SIX_QUOTE)
    said = re.sub(r"\s*\([٠-٩]+\)", "", q["text"]).rstrip("،")      # without the editor's footnote mark
    return f"""## 5. The results

Results 1 and 6 and the split at the companion in result 5 are **exploratory**. The project's owner had already seen them
in a side run, so no prediction was made.

### Result 1. Who the common links are

{table(["units", "books", "rule", "have a common link", "common links who are companions", "median death, AH", "died before 100 AH"], rows)}

{link("census")} A theme gathers the sayings that share a meaning. It can have several common links, and each one counts.
The looser reading was added after the check in section 3.

**Against ours.** His common link always qualifies under our rule too, so he is either ours or someone below ours:

{table(["units", "books", "rule", "his rule finds one in", "the same as ours", "some shared", "nobody shared"], mv)}

{link("moved")}

One level down, for single sayings, with the copying of books cut out:

{table(["rule", "books", "sayings with a common link", "companions' reports of a saying"], say)}

**The twenty narrators who are the common link of the most themes.** Bold marks the six men named by ʿAlī b. al-Madīnī
(d. 234 AH), teacher of al-Bukhārī:

> «{said}»
> — [{q["citation"]}]({q["url"]})

He looked, he says, and found the chains turning on six men: al-Zuhrī, ʿAmr b. Dīnār, Qatāda, Yaḥyā b. Abī Kathīr, Abū
Isḥāq and al-Aʿmash. Ibn Abī Ḥātim (d. 327) quotes him.

{table(["", "ours, all books", "his, all books", "his, his books"], top)}

{link("census_top")} Of the six, our twenty has {inside[0]}, his with every book has {inside[1]}, and his with his own
books has {inside[2]}. Their ranks:

{table(["", "ours, all books", "his, all books", "his, his books"], six)}"""


def network_section() -> str:
    def scored(run):
        return net(run), net(run, "K")
    law = rows_by_run(lambda r: [of(count(r, "late_law").n, count(r, "late_law").of), of(count(r, "late_rest").n, count(
        r, "late_rest").of), points(scored(r)[0]["law"]), points(scored(r)[1]["law"])])
    iraq = rows_by_run(lambda r: [f"{pct(count(r, 'iraq_law').share)}", f"{pct(count(r, 'iraq_rest').share)}",
                                  f"{int(count(r, 'iraq_law').of):,}", points(net(r)["iraq"]), points(net(r, "K")["iraq"])])
    joins = rows_by_run(lambda r: [f"{int(count(r, 'join_b').n):,}", share(net(r)["joins_down"]), share(net(r)["joins_above"]),
                                   points(net(r)["joins_rise"]), points(net(r, "K")["joins_rise"])])
    dives = rows_by_run(lambda r: [of(count(r, "route_dive").n, count(r, "route_dive").of), share(net(r)["dives_bad"]),
                                   points(net(r)["dives_distrust"]), years(net(r)["dives_late"]),
                                   share(net(r)["dives_single"])])
    tab = rows_by_run(lambda r: [of(count(r, "dives_in_tabarani").n, count(r, "dives_in_tabarani").of) if int(
        count(r, "route_dive").n) and r not in ("itibar_sources", "juynboll_sources") else "not among them",
        ratio(net(r)["dives_tabarani"]), ratio(net(r)["dives_bazzar"]), ratio(net(r)["dives_books"])])
    a, b, c = net("default"), net("juynboll"), net("juynboll_sources")
    must(b["iraq"].hi < 0.05 and a["iraq"].hi < 0.05, "law is not more Iraqi")
    must(b["dives_tabarani"].lo > 1 and b["dives_tabarani"].hi < a["dives_tabarani"].lo, "al-Ṭabarānī's excess shrinks")
    must(abs(c["dives_late"].point) < 25 and c["dives_bad"].hi < 0.1, "on his books dives are neither late nor distrusted")
    return f"""### Result 2. Law and Iraq

Schacht held that legal sayings spread late and in Iraq. The first table gives the share of common links who died in or
after 100 AH:

{table(["rule, books", "law", "the rest", "difference, themes", "difference, companions' reports"], law)}

The second gives the share of common links below the companions who lived in Iraq, with the same mix of generations:

{table(["rule, books", "law", "the rest", "common links with a known region", "difference, themes", "difference, companions' reports"], iraq)}

{link("network_stats", "network_counts")} By his rule law goes the *other* way on date, though not clearly so on his
own books. Under neither rule is law more Iraqi.

### Result 3. Where later chains join

When a later book adds a chain, it can join the older chains at the common link or below him, or go above him, or bring a
new companion. The first is what we expect if the saying was really passed on. The second is what we expect if chains were
made to grow backwards.

{table(["rule, books", "new chains that join at or below him", "of all later chains, at or below him or copied from an earlier book", "of new chains, above him or from a new companion", "rise of that share after 458 AH, themes", "companions' reports"], joins)}

{link("network_stats", "network_counts")} His common links sit lower, so there is more room above them, and the share above
him has to rise whatever happened. It is still a minority with every book. On his own nine books it is about half.

### Result 4. Chains that go around the common link

Juynboll called a chain that passes the common link by, and reaches a man above him, a **dive**. He thought dives were
late inventions.

{table(["rule, books", "dives, of all routes", "dives with a distrusted narrator", "more than the routes through him, same period", "recorded later by", "dives that are a single strand"], dives)}

The critic Ibn Rajab named al-Bazzār's *Musnad* and al-Ṭabarānī's *Muʿjams* as places where odd chains collect. This is
their dive rate, over other books of 280–405 AH:

{table(["rule, books", "dives in al-Ṭabarānī", "al-Ṭabarānī, times the rest", "al-Bazzār, times the rest", "both"], tab)}

{link("network_stats", "network_counts")}

- **How many.** A lower common link is easier to miss, so the number rises by construction. It was not scored.
- **How reliable.** Around our common link most dives have a distrusted narrator. Around his only {pct(b["dives_bad"].point, 0)} do.
  That is still more than for the routes through him. On his own books it is {pct(c["dives_bad"].point, 0)}.
- **How late.** By his rule dives are recorded {b["dives_late"].point:.0f} years later, as he expected. When his rule is run
  on his own nine books, there is no clear difference.
- **Al-Ṭabarānī.** His rate falls from {a["dives_tabarani"].point:.1f} times the rest to {b["dives_tabarani"].point:.2f}. So most
  of his excess depends on which rule says what a dive is."""


def wording_section() -> str:
    def three(half):
        return rows_by_run(lambda r: [f"{share(w[k])}, {int(w[k].nodes):,}" for w in [word(r, half)]
                                      for k in ("companion_at", "companion_below", "companion_none")])
    halves = (("held_out", "Held-out half of round 2"), ("development", "Development half of round 2"), ("round_1", "Round 1"))
    split = "\n\n".join(f"**{name}.** All companions: {share(word('default', h)['companion_all'])} of "
                        f"{int(word('default', h)['companion_all'].nodes):,}.\n\n"
                        + table(["rule, books", "common link at the companion", "below him", "none"], three(h))
                        for h, name in halves)
    passes = [[name, COLUMNS[r], f"{share(w['pass_at'])}, {int(w['pass_at'].nodes):,}",
               f"{share(w['pass_below'])}, {int(w['pass_below'].nodes):,}", ratio(w["additions_cl_ratio"]),
               ratio(w["additions_law_over_rest"])] for h, name in halves for r in RUNS for w in [word(r, h)]]
    a, b = word("juynboll", "held_out"), word("default", "held_out")
    must(a["companion_at"].lo > a["companion_below"].hi > a["companion_below"].lo > a["companion_none"].hi,
         "the three-way split is ordered")
    must(a["pass_at"].lo > a["pass_below"].hi and b["pass_at"].lo > b["pass_below"].hi, "the common link passes more often")
    return f"""### Result 5. The wording

The wording tests ask, at a narrator with several students, whether versions that share him also share wording. If they do,
his branching point **passes**: the words bear out that the saying really branched there. No wording was compared again. The
stored results were only sorted by where each rule puts the common link.

**At the companion.** The share of companions who pass, with the number tested:

{split}

By his rule companions separate clearly: {pct(a["companion_at"].point, 0)} pass when they are themselves the common link,
{pct(a["companion_below"].point, 0)} when he stands below them, and {pct(a["companion_none"].point, 0)} when there is none. By our
rule almost every companion tested is the common link, so ours cannot separate them.

**At the common link and below him.** The pass share, with the number tested. The last two columns are about
additions that change the meaning. The first divides how often they enter at the common link by how often they enter at
the narrators below him, for the same number of chances. The second compares that ratio in law with the rest:

{table(["half", "rule, books", "passes at the common link", "below him", "additions: at him over below him", "law over the rest"], passes)}

{link("wording_stats", "wording_scores")} The held-out half is the scored one. Under every rule such
additions enter at the common link about half as often as below him, or less. That is what the critics' account predicted."""


def pivot(run: str, cls: str, variant: str = "full") -> pd.Series:
    d = read("pivots")
    return d[d["run"].eq(run) & d["cls"].eq(cls) & d["variant"].eq(variant)].iloc[0]


def pivot_section() -> str:
    kinds = (("exact", "is the common link"), ("partial", "is another partial common link"), ("above", "elsewhere, above"),
             ("below", "elsewhere, below"))
    rows = [[COLUMNS[r], f"{int(pivot(r, 'exact').with_link):,}", *[
        f"{share(pivot(r, k))}, {int(pivot(r, k).cases):,}" for k, _ in kinds],
        share(pivot(r, "exact", "base"))] for r in RUNS]
    must(all(pivot(r, "exact").hi < 0.5 for r in RUNS), "the pivot is the common link in a minority")
    n = int(pivot("default", "exact").disputes)
    return f"""### Result 6. Where the critics put the turning point

When a critic discusses a faulty report, he names the man at whom its chains part ways. We call him the pivot. Juynboll
thought that the critics' word for such a man (*madār*) came very close to his common link (p. xxv). The table covers the
{n:,} disputes of the **development half**, where the rule finds a common link at all:

{table(["rule, books", "disputes", *[f"the pivot {k}" for _, k in kinds], "is the common link, copying cut out"], rows)}

{link("pivots")} The classes left out are the men one step from the common link and those elsewhere in the graph. His rule
more than doubles the share of disputes where the two are the same man. They are still the same in a minority.

**The held-out half.** Nothing was run on it here. The project's owner had looked once at the held-out half under his rule,
in a side run, before this rule was built. That look is not used and its numbers are not reported."""


def limits_section() -> str:
    return f"""## 6. What this can and cannot show

- **The rule is his text's, not his practice's.** Section 3 shows how far the two part. A scholar who applied his judgment
  would get other common links in some themes.
- **Every account got something wrong.** The table in section 4 is not a ranking. Some lines move by construction when the
  common link moves, and the predictions say which.
- **His books are our edition of them.** We have no copy of al-Mizzī's index as a list of chains here, only the books
  themselves.
- **No verdicts.** A common link says where the surviving chains begin to spread. It does not say whether the Prophet said
  the words.

**What was written after a result was known:** the looser reading (2, 2), the grid in section 3, and the reasons for the
failed check. Everything else that is scored was fixed in the two commits before this one: his claims, then the
predictions.

**What was not run again.** The registered tests on the wording and on the critics keep their stored results. They were run
before the eight chains of section 2 were corrected. The source has 577,024 chains.

## Files

- The rules, the books and the runs: [common_link.yaml](../config/common_link.yaml). The definition:
  [structure.py](../src/itibar/structure.py), `branching`.
- The results: [common_link_rules.py](../src/itibar/common_link_rules.py) writes `out/common_link_rules/`. The small tables
  are committed in [common_link_rules/](common_link_rules), and this page is written from them by
  [common_link_report.py](../src/itibar/common_link_report.py).
- To run it again: `make common-link-rules`.
- The decisions: D266 to D270 in [DECISIONS.md](../DECISIONS.md)."""


def text() -> str:
    read.cache_clear()
    return "\n\n".join(["# Juynboll's own common-link rule, beside ours", plain(), rules_section(), opening_section(),
                        check_section(), scores_section(), census_section(), network_section(), wording_section(),
                        pivot_section(), limits_section()]) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", nargs="?", choices=["tables", "report"], default="report")
    if ap.parse_args(argv).stage == "tables":
        tables()
        print(f"{len(NAMES)} tables -> {TABLES}")
        return
    REPORT.write_text(text(), encoding="utf-8")
    print(f"-> {REPORT}")


if __name__ == "__main__":
    main()
