"""reports/network.md and figures fig8-fig13 (docs/prompts/network.md §9), from out/network/ (make network).

The predictions are quoted from the committed reports/network_predictions.md, and the scores come from
network_stats. Prose that depends on a result states its condition through `claim`: if the data stops
supporting it, the build fails instead of printing it."""

from __future__ import annotations

import json
import re
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from itibar import data, network as N, network_stats as S, paths, timeline as T  # noqa: E402
from itibar import figures as F  # noqa: E402

ORANGE, AQUA, NEUTRAL, PALE = "#eb6834", "#1baf7a", "#b9b7b0", "#dedcd5"     # validated with BLUE[450] (all pairs)
TH_LABEL = {"all": "everyone", "above_matruk": "above matrūk", "saduq_up": "ṣadūq and above",
            "thiqa_up": "thiqa and above"}
UNITS = {"G": "meaning group", "K": "companion report"}
VARIANT_NOTE = {"same_link": "only unambiguous book passages",
                "attested": "a threshold keeps or drops whole chains",
                "compatible": "chains with an impossible link left out",
                "strict": "the three together",
                "source_dates": "the source's years, uncorrected",
                "recension": "recensions dated by their named transmitter"}


class StaleClaim(AssertionError):
    pass


def attested_line(rows: list[list], names: list[str]) -> str:
    """§11's note on `attested`: the threshold rule of itibar's own records since structure version 6 (D123)."""
    i = 3 + names.index("attested")
    n = sum(r[i] != "·" for r in rows)
    return (f"The `attested` variant is itibar's own threshold rule since structure version 6 (D123); it changes "
            f"{'none' if n == 0 else n} of the {len(rows)} scores.")


def claim(ok: bool, text: str) -> str:
    """Prose that a result must support: the build fails if it no longer does."""
    if not bool(ok):
        raise StaleClaim(f"network_report: the data no longer supports: {text}")
    return text


def md(rows: list[list], header: list[str]) -> str:
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                     + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows])


def pct(x, d: int = 1) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def pts(e: S.Est, d: int = 1) -> str:
    return f"{100 * e.point:+.{d}f} [{100 * e.lo:+.{d}f}, {100 * e.hi:+.{d}f}]"


def rat(e: S.Est, d: int = 3) -> str:
    return f"{e.point:.{d}f} [{e.lo:.{d}f}, {e.hi:.{d}f}]"


def predictions() -> dict[str, dict[str, str]]:
    """{test: {title, S, R, C}} as written in the committed predictions file (each bullet's text, verbatim)."""
    text = (paths.REPORTS_DIR / "network_predictions.md").read_text(encoding="utf-8")
    text = text[text.index("## 4. The predictions"):text.index("## 5. What these tests")]
    out: dict[str, dict[str, str]] = {}
    for block in re.split(r"(?m)^(?=\*\*P\d+ )", text)[1:]:
        m = re.match(r"\*\*(P\d+) — (.*?)\.?\*\*", block, flags=re.S)
        body = re.sub(r"\s+", " ", block[m.end():]).strip()
        out[m.group(1)] = {"title": re.sub(r"\s+", " ", m.group(2)), "body": body}
    return out


def predictions_commit() -> str:
    try:
        r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%h", "--", "reports/network_predictions.md"],
                           cwd=paths.ROOT, capture_output=True, text=True, timeout=20)
        return r.stdout.split()[-1]
    except (OSError, IndexError, subprocess.SubprocessError):
        return "the predictions commit"


def quotes() -> dict[str, dict]:
    p = paths.ROOT / "lists" / "source" / "network_quotes.jsonl"
    return {q["key"]: q for q in map(json.loads, p.read_text(encoding="utf-8").splitlines())}


def cite(q: dict) -> str:
    return f"{q['book_title']}{', ' + q['page_label'] if q['page_label'] else ''} ([{q['book_id']}/{q['page_id']}]({q['url']}))"


class Report:
    def __init__(self, runs: list[S.Run], stats: pd.DataFrame, scores: pd.DataFrame, con):
        self.runs = {r.name: r for r in runs}
        self.run = self.runs["default"]
        self.stats, self.scores, self.con = stats, scores, con
        self.pred = predictions()
        self.q = quotes()
        self.name = dict(con.sql("SELECT id, nickname FROM rawis").fetchall())
        self.units = self.run.t["units"]
        self.G = self.units[self.units["unit"] == "G"].set_index("group_id")
        self.L: list[str] = []

    def add(self, *lines: str) -> None:
        self.L += [*lines, ""]

    def est(self, test: str, stat: str, unit: str = "G", threshold: str = "", cutoff: int = 0,
            run: str = "default") -> S.Est:
        d = self.stats
        r = d[(d["run"] == run) & (d["test"] == test) & (d["stat"] == stat) & (d["unit"] == unit)
              & (d["threshold"] == threshold) & (d["cutoff"] == cutoff)]
        if not len(r):
            raise KeyError((run, test, stat, unit, threshold, cutoff))
        r = r.iloc[0]
        return S.Est(r["point"], r["lo"], r["hi"], int(r["n"]))

    def sc(self, test: str, part: str, account: str, run: str = "default", col: str = "score") -> str:
        d = self.scores
        r = d[(d["run"] == run) & (d["test"] == test) & (d["part"] == part) & (d["account"] == account)]
        return r.iloc[0][col] if len(r) else "–"

    def prediction(self, test: str) -> None:
        p = self.pred[test]
        self.add(f"**What each account predicted** (quoted from the committed file, {test}: *{p['title']}*):", "",
                 "> " + p["body"].replace(" - **", "\n>\n> **").strip())

    def scored(self, test: str, *parts: str) -> None:
        rows = []
        for part in parts:
            row = [part.replace("_", " ")]
            for a in "SRC":
                s, g, k = (self.sc(test, part, a, col=c) for c in ("score", "G", "K"))
                row.append(s if s in ("none", "–") or k is None or pd.isna(k) or g == k else f"{s} (G {g}, K {k})")
            rows.append(row)
        self.add("**Scored:**", "", md(rows, ["part", "S", "R", "C"]))

    # ---------------------------------------------------------------- 1 and 2

    def dating(self) -> None:
        b, ch = self.run.books.reset_index(), self.run.t["chains"]
        year, g = ch["first_written"], self.G["earliest"]
        rows = []
        for t in [*N.cutoffs(), None]:
            m = year.notna() if t is None else year <= t
            e = g.notna() if t is None else g <= t
            k = b["year"].notna() if t is None else b["year"] <= t
            rows.append(["all dated books" if t is None else f"by {t}", f"{int(k.sum()):,}", f"{int(m.sum()):,}",
                         pct(m.sum() / len(ch)), f"{int(e.sum()):,}", pct(e.sum() / len(g))])
        early = b[b["year"] <= 200].sort_values(["year", "book_id"])
        basis = ch["written_basis"].value_counts()
        self.add("## 1. When each chain was first written down", "",
                 "Every chain's `first_written` is the death year of the man who compiled its book. An addition to a "
                 f"book takes its recorder's death year instead ({basis.get('addition', 0):,} chains, D108). It is the "
                 "latest moment the route can have come into being, never a date of origin.",
                 "", md(rows, ["books dated", "books", "chains first written", "share", "reports attested", "share"]),
                 "",
                 f"**Undated:** {int(year.isna().sum())} chains, all from "
                 + "; ".join(f"{r.name} ({r.undated_reason})" for r in b[b["year"].isna()].itertuples(index=False)) + ".",
                 "",
                 f"**Corrected dates:** {int(b['correction'].notna().sum())} books "
                 f"({int(b['dated_by'].eq('undated').sum())} of them made undated), in `config/books.yaml` with their "
                 "sources. The `source_dates` variant runs every test on the source's years.",
                 "",
                 f"**The early record is small.** By 200 AH it is {len(early)} books and "
                 f"{int((year <= 200).sum()):,} chains, {pct((year <= 200).mean())} of all chains. These books decide "
                 "what \"early\" can mean here:",
                 "", md([[r.name, r.compiler, int(r.year), r.dated_by.replace("_", " "), f"{r.reports:,}", f"{r.chains:,}"]
                         for r in early.itertuples(index=False)],
                        ["book", "compiler", "d.", "dated by", "reports", "chains"]))

    def books(self) -> None:
        ch, b = self.run.t["chains"], self.run.books
        has = ch["passage_rawi"].notna()
        same = ch["passage_same_link"].fillna(False).astype(bool)
        top = ch[has].groupby("passage_rawi").size().sort_values(ascending=False).head(12)
        q = self.q
        self.add("## 2. Oral transmission and the copying of books", "",
                 f"{int(has.sum()):,} of {len(ch):,} chains ({pct(has.mean())}) pass through the compiler of an earlier "
                 "corpus book that holds the same report. From him down they hand on his book, so the oral part of the "
                 f"chain ends at him. In {int(same.sum()):,} of them his book also has the report from the same "
                 f"teacher. In the other {int((has & ~same).sum()):,} it does not, and his role is ambiguous "
                 "(`same_link`, §11). Chains also hold PR 5's roles: "
                 f"the book's compiler at pos 0 ({int(ch['compiler_at_pos0'].sum()):,}) and its transmitter "
                 f"({int(ch['transmitter_at_pos0'].sum()):,}).",
                 "", md([[self.name.get(int(r), r), int(self.run.rawi.at[int(r), "death_year"])
                          if pd.notna(self.run.rawi.at[int(r), "death_year"]) else "", f"{int(n):,}"]
                         for r, n in top.items()], ["compiler whose book is handed on", "d.", "chains"]))
        comp = set(b["compiler_rawi"].dropna().astype(int))
        rows, csv = [], []
        fl, ol = S.link_pairs(self.run, "G", "full"), S.link_pairs(self.run, "G", "base")
        for lo in range(90, 480, 10):
            cells = []
            for d in (fl, ol):
                x = d[d["death_year"].between(lo, lo + 9)]
                cells.append((len(x), x["rawi_id"].isin(comp).mean() if len(x) else np.nan))
            csv.append({"decade": lo, "full_n": cells[0][0], "full_compilers": cells[0][1],
                        "oral_n": cells[1][0], "oral_compilers": cells[1][1]})
            if cells[0][0] >= 20:
                rows.append([f"{lo}–{lo + 9}", f"{cells[0][0]:,}", pct(cells[0][1], 0), f"{cells[1][0]:,}",
                             pct(cells[1][1], 0)])
        self.boundary = pd.DataFrame(csv)

        def rank(d):
            d = d[~d["is_companion"].fillna(False).astype(bool)]
            c = d.groupby("rawi_id")["group_id"].nunique().sort_values(ascending=False, kind="stable")
            return (list(c.index).index(18570) + 1, int(c.get(18570, 0))) if 18570 in c.index else (None, 0)

        (rf, nf), (ro, no) = rank(fl), rank(ol)
        self.add("### The boundary", "",
                 "Of the common links who died in each decade, the share who compiled a corpus book, in the full "
                 "bundle and on oral chains only. Decades with fewer than 20 common links are left out of the table; "
                 "all of them are in `figures/fig10_common_links.csv`:",
                 "", md(rows, ["died (AH)", "common links", "compilers", "oral only", "compilers"]), "",
                 f"al-Ṭabarānī (d. 360) is ranked {rf} below the companions in the full bundle ({nf} reports) and "
                 + (f"{ro} on oral chains ({no} reports)." if ro else "nowhere on oral chains."))
        X = self.run.t["exceptions"]
        xs = X[X["rule"] == "report"]["reason"].value_counts()
        self.add("**Oral-only common links are nearly, but not exactly, a subset of the full bundle's** (D116). "
                 f"{int(xs.sum())} oral-only links are not common links of the full bundle, and each has one of three "
                 f"reasons. {xs.get('successor', 0)} stand below a man who was a common link only because copying made "
                 f"him one, and now stand highest. {xs.get('cut_off', 0)} could be reached from the link above them "
                 f"only through a book. {xs.get('made_by_cut', 0)} come from the cut itself, which only ambiguous "
                 "passages can cause. `same_link` has none of this last kind.")
        self.add("**The classical statements.** On hadith once the collections had been compiled: " +
                 f"«{q['bayhaqi_collected']['quote']}» — al-Bayhaqī, {cite(q['bayhaqi_collected'])}. On why the late "
                 f"chains are still heard: «{q['bayhaqi_purpose']['quote']}» (same page). Ibn al-Ṣalāḥ quotes him and "
                 f"says the same of his own time: «{q['ibn_salah_purpose']['quote']}» — {cite(q['ibn_salah_purpose'])}; and "
                 f"«{q['ibn_salah_chain_kept']['quote']}» — {cite(q['ibn_salah_chain_kept'])}. al-Dhahabī draws the "
                 f"line between early and late narrators at 300: «{q['dhahabi_300']['quote']}» — {cite(q['dhahabi_300'])}.", "",
                 "**Western side.** Schoeler distinguishes private notes for teaching (*hypomnēmata*) from books "
                 "proper (*syngrammata*; *The Genesis of Literature in Islam*, 2009, 21). Borrowing W. Jaeger's "
                 "formula, he describes the 9th-century collections as \"literature of the school, for the school\", "
                 "published \"in theory, at any rate\" through lectures. He says one cannot yet speak of actual "
                 "books, though some, such as Muslim's *Ṣaḥīḥ*, have features of them (81). On his "
                 "account the boundary is later and more gradual than the books' dates suggest. The rule here puts it "
                 "at the compiler, which treats even early compilations such as the *Muwaṭṭaʾ* as books. The "
                 "`none` variant in §3 does not cut at books at all.")

    # ---------------------------------------------------------------- 3: common links

    def links(self) -> None:
        d = S.link_pairs(self.run, "G", "base")
        known = d[d["death_year"].notna()]
        classes = {"Ṣaḥīḥayn": known["in_sahihayn"].fillna(False).astype(bool),
                   "ṣaḥīḥ class": known["in_sahih_class"].fillna(False).astype(bool),
                   "all": pd.Series(True, index=known.index)}
        rows = []
        bins = [(lo, lo + 24) for lo in range(0, 400, 25)]
        for lo, hi in bins:
            row = [f"{lo}–{hi}"]
            for m in classes.values():
                x = known[m]
                n = int(x["death_year"].between(lo, hi).sum())
                row.append(f"{n:,} ({pct(n / len(x))})")
            rows.append(row)
        rows.append(["before 100"] + [pct((known[m]["death_year"] < 100).mean()) for m in classes.values()])
        rows.append(["median"] + [f"{known[m]['death_year'].median():.0f}" for m in classes.values()])
        rows.append(["links with a known year"] + [f"{int(m.sum()):,}" for m in classes.values()])
        self.add("## 3. Where reports begin to spread", "",
                 "Oral chains only. A report can have several common links, and each (report, link) pair counts once. "
                 f"{len(d) - len(known):,} of {len(d):,} links have no known death year. *These dates come from the "
                 "chains themselves, so they are reported and not scored (predictions, §4): a reader who thinks the "
                 "early branches were added later can say the same about these dates.*", "",
                 "### 3.1 By collection class", "",
                 md(rows, ["common link's death year (AH)", *classes]))
        ch = known.explode("chapters")
        ch = ch[ch["chapters"].notna()]
        law = set(T.cfg()["law_chapters"])
        rows = []
        for c, x in sorted(ch.groupby("chapters"), key=lambda kv: -len(kv[1])):
            rows.append([c + (" (law)" if c in law else ""), f"{len(x):,}", pct((x["death_year"] >= 100).mean()),
                         f"{x['death_year'].median():.0f}"])
        self.add("### 3.2 By chapter (Schacht)", "",
                 md(rows, ["chapter", "links", "died ≥ 100 AH", "median death year"]))
        self.prediction("P1")
        e = self.est("P1", "law − rest, share dying ≥ 100", "G", "all")
        rows = [["**scored: all, k = 2**", pts(e), f"{e.n:,}"]]
        for t in self.run.thresholds[1:]:
            x = self.est("P1", "law − rest, share dying ≥ 100", "G", t)
            rows.append([TH_LABEL[t], pts(x), f"{x.n:,}"])
        for v, label in (("k3", "k = 3 (three branches; not Juynboll's rule)"), ("same_link", "unambiguous passages"),
                         ("compiler", "any compiler passage"), ("none", "no book cut"),
                         ("merged", "same-name narrators merged"), ("no_unnamed", "without the unnamed companion"),
                         ("no_quoting", "without the quoting books")):
            x = S.p1(self.run, "G", v)
            rows.append([label, pts(x), f"{x.n:,}"])
        for m in (3, 5, 10):
            x = S.p1(self.run, "G", "base", m)
            rows.append([f"reports with ≥ {m} dated chains", pts(x), f"{x.n:,}"])
        x = S.p1(self.run, "G", law="law_narrow")
        rows.append(["law narrowly (transactions, judgments)", pts(x), f"{x.n:,}"])
        x = self.est("P1", "law − rest, share dying ≥ 100", "K", "all")
        rows.append(["companion reports (K)", pts(x), f"{x.n:,}"])
        self.add(f"**Result.** Law minus the rest, in points of the share of links who died in or after 100 AH "
                 f"(reports: {e.n:,}):", "", md(rows, ["definition", "difference in points [95%]", "reports"]))
        self.scored("P1", "law")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(abs(e.point) < 0.05 and e.same(S.SHARE) is True,
                         "Law reports' common links are no later than the rest's: the difference is inside the 5-point "
                         "margin. It does not show when any report began. The dates are the chains' own, so a reader "
                         "who rejects the early chains will reject these too."))
        est, info = S.p2(self.run, "G")
        below = d[~d["is_companion"].fillna(False).astype(bool)]
        rows = []
        for lo, hi in S.BANDS:
            x = below[below["tabaka"].between(lo, hi)]
            k = x[x["region"].notna()]
            if len(x):
                rows.append([f"{lo}–{hi}" if hi < 99 else f"{lo}+", f"{len(x):,}", pct(len(k) / len(x), 0),
                             *[pct((k["region"] == r).mean(), 0) for r in ("iraq", "hijaz", "sham", "egypt", "yemen", "east")]])
        self.add("### 3.3 By residence, per generation", "",
                 f"Common links below the companions with a residence in `rawis.iqama`: {info['with_region']:,} of "
                 f"{info['links']:,} ({pct(info['coverage'])}; D113). The shares are of the links with a known region:",
                 "", md(rows, ["generation (tabaka)", "links", "residence known", "Iraq", "Ḥijāz", "Syria", "Egypt",
                               "Yemen", "the east"]),
                 "")
        self.prediction("P2")
        self.add(f"**Result.** In Iraq: {pct(info['iraq_law'])} of law reports' links and {pct(info['iraq_rest'])} "
                 f"of the rest's. Over the same mix of generations the difference is {pts(est)} points.")
        self.scored("P2", "iraq")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(est.point < 0 and est.hi < 0,
                         "Law reports' common links lived in Iraq *less* often than the rest's, not more, so S's "
                         "prediction points the wrong way. A residence is recorded for "
                         f"{pct(info['coverage'], 0)} of these links, though for only about half of all narrators in the "
                         "source. It says where the links lived, not where a tradition came from. The predictions file "
                         "explains why this is scored as the brief's claim, not as one verified in Schacht."))

    # ---------------------------------------------------------------- 4: stability

    def stability(self) -> None:
        st = self.run.t["steps"]
        self.add("## 4. Do common links move as later books are added?", "",
                 "**By construction they can only stay put or move up**: a partial common link keeps its branches "
                 "as chains are added. So moving earlier is not evidence in itself, and the scored question is whether "
                 "they move more than recording order alone would produce (predictions, §2.8).")
        rows = []
        for t in N.cutoffs():
            row = [f"by {t}"]
            for th in ("all", "thiqa_up"):
                x = st[(st["unit"] == "G") & (st["threshold"] == th)]
                now = x[(x["cutoff"] == t) & (x["links"].map(len) > 0)].set_index("group_id")["links"]
                end = x[x["cutoff"] == 9999].set_index("group_id")["links"].reindex(now.index)
                same = [set(a) == set(b) for a, b in zip(now, end)]
                row += [f"{len(now):,}", pct(np.mean(same), 0) if same else "–"]
            rows.append(row)
        self.add(md(rows, ["books", "reports with a common link (everyone)", "unchanged in all books",
                           "reports with one (thiqa and above)", "unchanged in all books"]))
        self.prediction("P3")
        rows = []
        for u in ("G", "K"):
            for th in self.run.thresholds:
                rows.append([UNITS[u], TH_LABEL[th]] + [pts(self.est("P3", "moved, early − draws", u, th, c))
                                                        for c in (261, 360)])
        e = self.est("P3", "moved, early − draws", "G", "all", 261)
        self.add(f"**Result.** The share of reports whose common links change between the early books and all books, "
                 f"minus the same share for the random draws, in points ({e.n:,} reports at 261, everyone):", "",
                 md(rows, ["unit", "threshold", "early = by 261", "early = by 360"]))
        self.scored("P3", "benchmark")
        g = self.est("P3", "moved, early − draws", "G", "all", 360)
        tq = self.est("P3", "moved, early − draws", "G", "thiqa_up", 360)
        self.add("**What this shows, and what it doesn't.** "
                 + claim(g.lo > 0 and tq.point < g.point and tq.hi < 0.05,
                         "In the group unit, early books' common links do move more than the random draws, but by "
                         "less than the 5-point margin. Among trustworthy narrators the excess is about half as large, "
                         "and well inside the margin. The links are not simply \"already in place\", but a material "
                         "shift beyond recording order shows in only one cell group: companion reports, with looser "
                         "thresholds, by 261. One dropped name can move a common link by itself (D110, §10)."))

    # ---------------------------------------------------------------- 5: growth

    def growth(self) -> None:
        u = self.G[self.G["earliest"].notna()]
        tags = [*map(str, N.cutoffs()), "all"]
        cohort = u[u["earliest"] <= 261]
        rows = []
        for th in self.run.thresholds:
            rows.append([TH_LABEL[th], *[f"{cohort[f'k_{th}_{t}'].mean():.2f}" for t in tags]])
        for th in ("all", "thiqa_up"):
            rows.append([f"κ_lower, {TH_LABEL[th]}", *[f"{cohort[f'l_{th}_{t}'].mean():.2f}" for t in tags]])
            rows.append([f"`open` κ, {TH_LABEL[th]}", *[f"{cohort[f'o_{th}_{t}'].mean():.2f}" for t in tags]])
        self.add("## 5. Do routes multiply? (Cook)", "",
                 "**κ can only grow when chains are added**, so every curve rises. A rising curve says nothing about "
                 f"whether routes were added. Mean κ over the {len(cohort):,} reports attested by 261, with the "
                 "books dated up to each cutoff:", "",
                 md(rows, ["", *[f"by {t}" if t != "all" else "all" for t in tags]]),
                 "", "Figure 8 plots these curves, and `figures/fig8_kappa_growth.csv` has them by collection class "
                 "and by chapter.")
        self.prediction("P4")
        rows = []
        for un in ("G", "K"):
            for th in self.run.thresholds:
                for c in (261, 360):
                    rows.append([UNITS[un], TH_LABEL[th], f"by {c}", rat(self.est("P4", "κ, early ÷ draws", un, th, c)),
                                 rat(self.est("P4", "open κ, early ÷ draws", un, th, c)),
                                 rat(self.est("P4", "same-horizon κ, early ÷ draws (added after the results)", un, th, c))])
        d = self.run.t["draws"]
        dg = d[(d["unit"] == "G") & (d["cutoff"] == 261)]
        e, o = (self.est("P4", s, "G", "all", 261) for s in
                ("κ, early ÷ draws", "same-horizon κ, early ÷ draws (added after the results)"))
        t1, t2 = (self.est("P4", s, "G", "thiqa_up", 261) for s in
                  ("κ, early ÷ draws", "same-horizon κ, early ÷ draws (added after the results)"))
        self.add(f"**Result.** Mean κ in the early routes ÷ mean κ in random draws of as many routes ({e.n:,} reports "
                 "at 261). Below 1, the early books hold fewer independent lines than recording order alone predicts:",
                 "", md(rows, ["unit", "threshold", "early", "κ (scored)", "`open` κ", "same horizon (D117)"]))
        self.scored("P4", "benchmark")
        self.add("**A length effect found after scoring** (D117). "
                 + claim(dg["length_early"].mean() < dg["length_draws"].mean() and t1.point > 1 > t2.point,
                         f"Early routes are shorter than the routes drawn against them "
                         f"({dg['length_early'].mean():.1f} narrators against {dg['length_draws'].mean():.1f} in G at "
                         "261). A longer chain has more narrators who can fail a threshold, so at `thiqa_up` the "
                         "scored ratio favours the early books. When every route is cut at the generation the early "
                         f"ones typically reach, the trusted ratio falls from {t1.point:.2f} to {t2.point:.2f} in G. "
                         "It is still not materially below 1, but the early books' trusted core was not stronger "
                         "either. The scores above use the committed κ. Both columns should be read together."))
        self.add("**What this shows, and what it doesn't.** "
                 + claim(e.lower(S.RATIO, 1.0) is True and o.lower(S.RATIO, 1.0) is True
                         and t2.lower(S.RATIO, 1.0) is False
                         and self.est("P4", "κ, early ÷ draws", "G", "all", 360).lower(S.RATIO, 1.0) is False,
                         f"Counting everyone, by 261 the early books hold {pct(1 - e.point, 0)} fewer lines than "
                         "recording order alone would give, and the same-horizon benchmark agrees. By 360 the gap "
                         "has shrunk to a few percent. Among trustworthy narrators it is immaterial at both dates. "
                         "By 261 this is the pattern C predicted, but it does not hold at 360 or in the companion "
                         "unit, so C's prediction is not met. Each account's prediction had to hold in every cell, "
                         "and none did. The benchmark assumes a report's routes were equally likely to be recorded "
                         "in any of its books. It cannot say why the early books hold fewer."))
        self.prediction("P6")
        rows = []
        for th in self.run.thresholds:
            rows.append([TH_LABEL[th], *[pct(self.est("P6", s, "G", th).point) for s in ("growth G", "gain from c+d+e",
                         "gain from b", "open gain from c+d+e")],
                         *[pct(self.est("P6", s, "K", th).point) for s in ("growth G", "gain from c+d+e", "gain from b")]])
        loss = S.p6_loss(self.run, "G", "all")
        rows2 = [[c, f"{int(loss.at[c, 'n']):,}", f"{int(loss.at[c, 'gain']):,}", f"{int(loss.at[c, 'loss']):,}"]
                 for c in N.CLASSES if c in loss.index]
        r = self.est("P6", "G thiqa_up ÷ G all", "G")
        self.add("**Result.** G_θ is the share of the final κ that came after each report's earliest attestation. Each "
                 "class's share of the gain comes from adding only that class's chains to the earliest ones:", "",
                 md(rows, ["threshold", "G (groups)", "gain from c+d+e", "from b", "`open`, c+d+e",
                           "G (companion reports)", "from c", "from b"]), "",
                 "Everyone, group unit: the gain when only a class is added, and the loss when only it is left out "
                 "(total κ over reports). The two don't add up, because several classes' chains can give the same "
                 "line:", "", md(rows2, ["class", "chains", "gain added alone", "loss when left out"]), "",
                 f"G_thiqa ÷ G_all = {rat(r)} in G and {rat(self.est('P6', 'G thiqa_up ÷ G all', 'K'))} in K.")
        self.scored("P6", "gain")
        new_loss = loss.loc[[c for c in ("d", "e") if c in loss.index], "loss"].sum()
        rest_loss = loss["loss"].drop(["d", "e"], errors="ignore")
        kg = S.p6_loss(self.run, "K", "all")["gain"]
        kg = (kg / kg.sum()).sort_values(ascending=False)
        self.add("**Most of the growth nothing else replaces comes from new companions.** "
                 + claim(new_loss > 0.8 * loss["loss"].sum() and rest_loss.max() < 0.08 * loss["loss"].sum()
                         and loss.at["c", "loss"] < 0.02 * loss["loss"].sum()
                         and list(kg.index[:3]) == ["b", "a", "n"] and kg.iloc[:3].sum() > 0.85,
                         f"When one class is left out at a time, d and e account for {int(new_loss):,} of the "
                         f"{int(loss['loss'].sum()):,} lines lost ({pct(new_loss / loss['loss'].sum(), 0)}). The "
                         f"next, {rest_loss.idxmax()}, accounts for {pct(rest_loss.max() / loss['loss'].sum(), 0)}. "
                         "Routes that join above a common link (c) account for about "
                         f"{pct(loss.at['c', 'loss'] / loss['loss'].sum(), 0)}. Attribution to more companions in later books is what S "
                         "predicts, but a meaning group can also hold the separate reports of several companions, and "
                         "then each one found in a later book looks like this. The companion unit leaves these out. "
                         "Its gain, with each class added alone, is "
                         f"{pct(kg['b'], 0)} from new students at or below a common link (b), {pct(kg['a'], 0)} from "
                         f"book transmission (a) and {pct(kg['n'], 0)} from chains in reports where nothing had "
                         "branched yet (n)."))
        self.add("**What this shows, and what it doesn't.** "
                 + claim(r.lo > 1 and self.est("P6", "gain from c+d+e", "G", "all").above(0.5) is False
                         and self.est("P6", "gain from b", "G", "all").above(0.5) is False,
                         "No single group of classes supplies most of the growth. The largest share at `all` comes "
                         "from new companions and from routes joining above the common link, but it is less than half "
                         "and shrinks as the threshold rises. The trusted core grows, relative to itself, slightly "
                         "*more* than the whole, against C. Unlike P4, G has no benchmark, so it cannot tell "
                         "growth from later books simply recording more chains. Counting whole chains "
                         "(`attested`), the two grow about equally (§11 has the scores)."))

    # ---------------------------------------------------------------- 6: joins

    def joins(self) -> None:
        j = self.run.t["joins"]
        g = j[(j["unit"] == "G")]
        p = S.period(g["year"])
        rows = []
        for i, name in enumerate(S.PERIOD_NAMES):
            x = g[p == i]
            if len(x):
                rows.append([name, f"{len(x):,}", *[pct((x["cls"] == c).mean()) for c in N.CLASSES]])
        k = j[j["unit"] == "K"]
        rows.append(["all, companion reports", f"{len(k):,}", *[pct((k["cls"] == c).mean()) for c in N.CLASSES]])
        self.add("## 6. Where later routes join", "",
                 "Every chain first written after its report's earliest attestation, by the last node it shares with "
                 f"the chains written before it ({len(g):,} in groups, {len(k):,} in companion reports):", "",
                 "- **a** hands on an earlier book; **b** joins at or below a common link (a new student lower down); "
                 "**c** joins above it; **d** shares nothing but the Prophet; **e** attaches a new companion to a "
                 "narrator already in the bundle.",
                 "- **n** (no common link yet), **s** (a strand beside the common links) and **u** (no unbroken route) "
                 "are cases the brief's five classes leave undefined. They count for no account (D114).", "",
                 md(rows, ["first written", "later chains", *N.CLASSES]))
        self.prediction("P5")
        up, dn, rise = (self.est("P5", s, "G") for s in ("c+d+e of b–e", "a+b of a–e", "c+d+e share, >458 − ≤303"))
        rows = []
        for un in ("G", "K"):
            for lab, suf in (("last shared node", ""), ("where it left (departure)", ", by departure")):
                rows.append([UNITS[un], lab, rat(self.est("P5", "c+d+e of b–e" + suf, un)),
                             rat(self.est("P5", "a+b of a–e" + suf, un))])
        for m in (3, 5, 10):
            x = S.p5_shares(self.run, "G", min_chains=m)
            rows.append([f"groups with ≥ {m} dated chains", "last shared node", rat(x["above"]), rat(x["down"])])
        self.add("**Result.** As shares of the new oral routes (b–e) and of classes a–e:", "",
                 md(rows, ["unit", "join by", "c+d+e of b–e", "a+b of a–e"]), "",
                 f"The c+d+e share of new routes in books dated after 458, minus the share in those dated by 303 "
                 f"(quoting books left out): {pts(rise)} points in G.")
        self.scored("P5", "joins")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(up.above(0.5) is False and dn.above(0.5) is True and rise.point < 0,
                         f"Later chains overwhelmingly hand on an earlier book or add a student at or below the common "
                         f"link ({pct(dn.point, 0)} of classes a–e). Routes that join above it, or bring a new companion, "
                         f"are {pct(up.point, 0)} of the new oral routes. That is not S's majority, and their share "
                         "*falls* in later books instead of rising as C predicted. That share says where chains join, not whether the new material is "
                         "real: an invented student below a common link would be counted under b."))
        rows = []
        for c in ("a", "b", "c", "d", "e", "n", "s"):
            x = g[g["cls"] == c]
            new = x[x["n_new"] > 0]
            m = x[x["x_distrusted"].notna()]
            w = x[["w_hearing", "w_muanan", "w_other", "w_unknown"]].sum()
            known = w["w_hearing"] + w["w_muanan"] + w["w_other"]
            rows.append([c, f"{len(x):,}", pct(new["new_weakest"].map(lambda v: S_distrusted(v)).mean()) if len(new) else "–",
                         f"{pct(m['x_distrusted'].astype(float).mean())} / {pct(m['e_distrusted'].astype(float).mean())}" if len(m) else "–",
                         pct(x["n_dead_late"].sum() / x["n_dead"].sum()) if x["n_dead"].sum() else "–",
                         pct(x["n_late"].sum() / x["n_named"].sum()) if x["n_named"].sum() else "–",
                         pct(w["w_hearing"] / known) if known else "–",
                         f"{pct(x['detour'].mean())}"])
        self.add("### 6.1 Who carries each class", "",
                 "Per class in the group unit. *Distrusted* is the share of chains whose weakest new narrator is at "
                 "level 8–12 or unknown. *Same generations* compares the new narrators with the report's earliest "
                 "chains over the generations both cover. *Late-appearing* is the share of new narrators first named "
                 "in no earlier book, first among those who had died by the report's earliest attestation (the "
                 "controlled measure), then among all. *Hearing* is the share of known words on the new links that "
                 "say he heard it («حدثنا», «أخبرنا», «سمعت» …); no account predicts which way it should differ:",
                 "", md(rows, ["class", "chains", "distrusted", "same generations: new / earliest",
                               "late-appearing (controlled)", "late-appearing (all)", "hearing words", "detours"]))
        self.prediction("P7")
        e, nar = self.est("P7", "distrusted, new − early, same generations", "G"), self.est("P7", "distrusted narrators, new − early", "G")
        ek = self.est("P7", "distrusted, new − early, same generations", "K")
        _, info = S.p7(self.run, "G")
        self.add("**Result (P7).** Distrusted new narrators in c, d and e minus the report's earliest chains, over the "
                 f"generations both cover: **{pts(e)} points** in G, {pts(ek)} in K ({info['matched']:,} of "
                 f"{info['chains']:,} chains overlap). Per narrator instead of per chain: {pts(nar)} in G.")
        self.scored("P7", "reliability")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(e.lo > 0 and ek.lo > 0 and e.point < ek.point,
                         "New routes in c, d and e do run through distrusted narrators more than the report's earliest "
                         "chains in the same generations. The excess is clear in the companion unit. In the group "
                         "unit it sits right at the 5-point margin, so it is unclear there. S and C both predict it, "
                         "so it cannot separate them, and neither score is met while the units disagree. It is "
                         "evidence against R, which predicted no difference, above all in the companion unit."))
        self.prediction("P8")
        e, who = S.p8(self.run, "G")
        eu = self.est("P8", "late-appearing, c+d+e − b, uncontrolled", "G")
        self.add(f"**Result (P8).** Late-appearing new narrators in c, d and e, minus b: **{pts(e)} points** "
                 f"(controlled; {e.n:,} reports), and {pts(eu)} without the control. Among the late-appearing in c, d "
                 f"and e, {pct(who.point)} [{pct(who.lo)}, {pct(who.hi)}] are distrusted.")
        self.scored("P8", "late_appearing")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(e.same(S.SHARE) is True and who.above(0.5) is False,
                         "Men who could have been named earlier but first appear late are barely commoner in the "
                         "routes that join high or bring a new companion than in new-student routes. The difference "
                         "is under one point. Most of those late-appearing men are *not* rated weak or unknown, "
                         "against C. First naming depends on which books survive, so a man may look late "
                         "only because an earlier book is lost."))
        e9, info = S.p9(self.run)
        self.add("### 6.2 After al-Ṭabarānī said \"only Y\"", "",
                 f"PR 7 lists {info['listed']:,} breaking chains for the {info['claims']:,} of his claims that only "
                 "later books break (up to 12 per claim, D115). "
                 f"{info['chains']:,} distinct chains are classed against the books dated by 360; "
                 f"unclassed: {info['unclassed'] or 'none'}.", "",
                 md([[c, f"{info['classes'].get(c, 0):,}", pct(info['classes'].get(c, 0) / info['chains'])]
                     for c in N.CLASSES], ["class", "chains", "share"]))
        self.prediction("P9")
        self.add(f"**Result (P9).** c+d+e are {rat(e9['above'])} of classes a–e, a+b are {rat(e9['down'])}, and "
                 f"{pct(e9['distrusted'].point)} [{pct(e9['distrusted'].lo)}, {pct(e9['distrusted'].hi)}] of the "
                 "breaking chains have a distrusted new narrator.")
        self.scored("P9", "after_tabarani")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(e9["down"].above(0.5) is True and e9["distrusted"].above(0.5) is False,
                         "Most routes that later break a 4th-century \"only\" hand on an earlier book or add a student "
                         "below the common link. Just over a third have a distrusted new narrator, which is not "
                         "C's majority. A broken claim does not show that the critic was wrong: the route may have "
                         "been known to him in another report, or been recorded only later, or the two records may "
                         "be of different reports (PR 7)."))

    # ---------------------------------------------------------------- 7: dives, filter, lists, companions

    def dives(self) -> None:
        d = self.run.t["routes"]
        g = d[d["unit"] == "G"]
        p = S.period(g["year"])
        rows = []
        for i, name in enumerate(S.PERIOD_NAMES):
            x = g[p == i]
            a, b = x[x["kind"] == "dive"], x[x["kind"] == "through"]
            if len(a) and len(b):
                rows.append([name, f"{len(a):,}", pct(a["distrusted"].astype(float).mean()), f"{len(b):,}",
                             pct(b["distrusted"].astype(float).mean()), pct(a["single_strand"].astype(float).mean())])
        kinds = g["kind"].value_counts()
        self.add("## 7. Dives (Juynboll)", "",
                 "In reports with an oral-only common link, each distinct oral route either passes through a common "
                 "link, is a **dive** (it misses them all but reaches someone above one) or is independent: "
                 + ", ".join(f"{v:,} {k}" for k, v in kinds.items()) + ".", "",
                 "The word is Juynboll's, but the common link here is found by this project's rule. His own rule is "
                 "stricter, and under it dives are more common and later: "
                 "[common_link_rules.md](common_link_rules.md), result 4.", "",
                 md(rows, ["first written", "dives", "distrusted", "through", "distrusted", "dives that are single strands"]))
        top = g[g["kind"] == "dive"].groupby("book_id").size()
        tot = g.groupby("book_id").size()
        rate = pd.DataFrame({"dives": top, "routes": tot}).fillna(0)
        rate = rate[rate["routes"] >= 300].assign(rate=lambda x: x["dives"] / x["routes"]).sort_values("rate", ascending=False)
        show = rate[rate.index.isin(S.ODD_BOOKS) | (np.arange(len(rate)) < 10)]
        rows = [[self.run.books.at[b, "name"] + (" (named)" if b in S.ODD_BOOKS else ""),
                 int(self.run.books.at[b, "year"]), f"{int(r.dives):,}", f"{int(r.routes):,}", pct(r.rate)]
                for b, r in show.iterrows()]
        named_top = int((np.arange(len(rate)) < 10)[rate.index.isin(S.ODD_BOOKS)].sum())
        self.add("Books with at least 300 distinct routes: the ten highest dive rates, and the collections Ibn Rajab "
                 f"named, of which {named_top or 'none'} {'is' if named_top == 1 else 'are'} among the ten:", "",
                 md(rows, ["book", "year", "dives", "routes first recorded", "dive rate"]))
        self.prediction("P10")
        e, bad = S.p10_trust(self.run, "G")
        self.add("**Result.** By the same periods, weighted to the dives, distrusted dives minus distrusted through "
                 f"routes: **{pts(e)} points** in G, {pts(S.p10_trust(self.run, 'K')[0])} in K. "
                 f"{pct(bad.point)} [{pct(bad.lo)}, {pct(bad.hi)}] of dives are distrusted (G). Single strands: "
                 f"{pct(self.est('P10', 'dives that are single strands', 'G').point)}. Median first-written year, "
                 f"dives minus through: {self.est('P10', 'median year, dives − through', 'G').point:+.0f}. "
                 "A route in al-Bazzār's *Musnad* or al-Ṭabarānī's *Muʿjams* is "
                 f"{self.est('P10', 'dive rate, named books ÷ others', 'G').point:.2f} times as likely to be a dive as "
                 "one in the other books dated 280–405 "
                 f"[{self.est('P10', 'dive rate, named books ÷ others', 'G').lo:.2f}, "
                 f"{self.est('P10', 'dive rate, named books ÷ others', 'G').hi:.2f}].")
        self.scored("P10", "reliability", "single_strands", "date", "books")
        ss = self.est("P10", "dives that are single strands", "G")
        br = self.est("P10", "dive rate, named books ÷ others", "G")
        tab, baz = (S.p10_books(self.run, "G", b) for b in ((65, 66, 67), (35, 36)))
        tab_k, baz_k = (S.p10_books(self.run, "K", b) for b in ((65, 66, 67), (35, 36)))
        dt = self.est("P10", "median year, dives − through", "G")
        self.add("**The single-strand score is no evidence for S** (D118). "
                 + claim(ss.point > 0.95,
                         "It follows almost by definition. If a second line crosses a dive, the place where the dive "
                         "leaves becomes a branching point, the common link moves up to it, and the chain runs "
                         "through the link instead of diving. Only a dive nothing corroborates is still called one, "
                         "so nearly all are single strands. `test_a_second_chain_through_a_dive_makes_it_a_branch` "
                         "shows this on a small example. The predictions did not anticipate it. It is scored as "
                         "committed, but it carries no information."))
        self.add("**What this shows, and what it doesn't.** "
                 + claim(e.higher(S.SHARE) is True and bad.above(0.5) is True and br.higher(S.RATIO, 1.0) is True
                         and dt.higher(S.YEARS) is False,
                         "Dives are much weaker than the routes through the common link, and more than half are "
                         "distrusted, as S and C both predict and R does not. They are not later than through "
                         "routes, against S. Taken together, the collections Ibn Rajab called «مجمع الغرائب والمناكير» "
                         "have about twice the dive rate of other books of the same period, as only C predicted. ")
                 + claim(tab.lo > 1 + S.RATIO and 0.9 < baz.point < 1.1 and tab_k.lo > 1 + S.RATIO
                         and 0.9 < baz_k.point < 1.15,
                         f"**All of that comes from al-Ṭabarānī's *Muʿjams*** (×{rat(tab, 2)} in G, ×{rat(tab_k, 2)} in "
                         f"K). al-Bazzār's *Musnad* is no different from the rest (×{rat(baz, 2)}, ×{rat(baz_k, 2)}). "
                         "The score is for the named books together, as the predictions define it. Other books have "
                         "higher rates (see the table). Ibn Rajab said it of the books odd-route seekers chase; the "
                         "step from there to dives is ours. Dives are uncorroborated by "
                         "definition (above), and uncorroborated reports may be weaker for many reasons, so the "
                         "difference does not measure invention."))

    def filters(self) -> None:
        f = S.filter_table(self.run)
        rows = []
        for lv in range(2, 13):
            x = f[f["rank_no"] == lv]
            if len(x) >= 20:
                rows.append([lv, f"{len(x):,}", f"{x['reports'].median():.0f}", f"{x['students'].median():.0f}",
                             pct(x["solitude"].mean()), pct(x["cut_rate"].mean()) if "cut_rate" in x else "–"])
        self.add("## 8. The critics' filter against the network", "",
                 f"The {len(f):,} narrators below the companions graded 2–12 who are on an oral route in at least 5 "
                 "reports. Solitude is the share of his teacher links, report by report, where he is his teacher's "
                 "only student:", "",
                 md(rows, ["Taqrīb level", "narrators", "median reports", "median students", "mean solitude rate",
                           "mean rate as a cut vertex"]))
        self.prediction("P11")
        a = {k: self.est("P11", f"ρ(level, {k})", "narrators") for k in
             ("reports", "students", "students_partial", "solitude", "solitude_partial", "cut_rate", "cut_rate_partial")}
        t1 = self.est("P11", "ρ(tadlīs tier, share of «عن»)", "narrators")
        t2 = self.est("P11", "ρ(tadlīs tier, share of «عن»), given generation (added after the results)", "narrators")
        rows = [[lab, rat(a[k]), f"{a[k].n:,}"] for k, lab in (
            ("reports", "Taqrīb level × number of reports"), ("students", "level × number of students"),
            ("students_partial", "level × students, given log reports (scored)"), ("solitude", "level × solitude rate"),
            ("solitude_partial", "level × solitude, given log reports (scored)"),
            ("cut_rate", "level × cut-vertex rate"), ("cut_rate_partial", "level × cut-vertex rate, given log reports"))]
        rows += [["tadlīs tier × share of «عن» (scored)", rat(t1), f"{t1.n:,}"],
                 ["the same, given generation (D118)", rat(t2), f"{t2.n:,}"]]
        self.add("**Result.** Spearman's ρ. A higher level is a weaker rating, so a negative ρ means weaker narrators "
                 "have less:", "", md(rows, ["", "ρ [95%]", "narrators"]))
        self.scored("P11", "filter")
        td = S.tadlis_table()
        rows = [[int(t), len(x), pct(x["muanan_share"].median()), pct(x["muanan_share"].min()), pct(x["muanan_share"].max())]
                for t, x in td.groupby("tier")]
        self.add("Tadlīs tiers, for mudallisūn with at least 10 links whose transmission word is known:", "",
                 md(rows, ["tier", "narrators", "median share of «عن»", "lowest", "highest"]), "",
                 "**What this shows, and what it doesn't.** "
                 + claim(a["solitude_partial"].higher(S.RHO) is True and a["students_partial"].lower(S.RHO) is False
                         and t1.hi < 0 and t2.hi < 0,
                         "The ratings track the network: weaker narrators carry fewer reports and have fewer students, "
                         "and at the same number of reports they are more often their teacher's only student. But at "
                         "the same number of reports, the link with the number of students nearly disappears, so one "
                         "of C's three parts is not met. The tadlīs tiers run the *opposite* way to C's prediction: "
                         "mudallisūn in the higher (worse) tiers have a *smaller* recorded share of «عن». This holds "
                         "after accounting for generation. One possible reason, which is not tested here, is "
                         "selection: from tier 3 up, critics accepted a mudallis only where he said he had heard "
                         "(docs/METHODS.md, *Tadlīs in tiers*), so collectors had reason to record exactly those chains. There are only "
                         f"{t1.n} such men. The critics saw much the same network, so any agreement here shows "
                         "**coherence, not independence**. It cannot show that the ratings were right."))

    def lists(self) -> None:
        e = S.p12(self.run)
        rows = [[TH_LABEL[t], rat(x), rat(e["by261_cut"][t])] for t, x in e["by261"].items()]
        self.add("## 9. The mutawātir lists, and new companions")
        self.prediction("P12")
        self.add(f"**P12.** {e['n']} reports are matched to the lists. Below {S.MIN_REPORTS} the predictions call a test "
                 "`too few`, so it is not scored. The share of their κ lost when only narrators down to ṣadūq are kept "
                 f"is {rat(e['lost_saduq'])} (to thiqa, {rat(e['lost_thiqa'])}). Their κ by 261 as a share of κ in all "
                 "books:", "", md(rows, ["threshold", "`open` κ (scored)", "κ"]))
        self.scored("P12", "lists")
        e2, e3 = (self.est("P13", "companions, early ÷ draws", "G", cutoff=c) for c in (261, 360))
        dis = self.est("P13", "distrusted, chains first attaching a companion after 261", "G")
        self.prediction("P13")
        self.add(f"**P13.** Companions in the early routes ÷ the random draws: {rat(e2)} by 261 and {rat(e3)} by 360. "
                 "Of the chains that first attach a companion after 261, to reports attested by then, "
                 f"{pct(dis.point)} [{pct(dis.lo)}, {pct(dis.hi)}] carry a distrusted narrator.")
        self.scored("P13", "companions")
        self.add("**What this shows, and what it doesn't.** "
                 + claim(e2.lower(S.RATIO, 1.0) is True and e3.lower(S.RATIO, 1.0) is False
                         and dis.above(0.5) is True and e["n"] < S.MIN_REPORTS,
                         "By 261 the early books name about an eighth fewer companions per report than recording "
                         "order alone would give. By 360 the gap is immaterial. S and C both needed it at both dates, "
                         "so neither is met, and R is not met either because it predicted no gap at all. Of the "
                         "chains that add a companion later, a little over half carry a distrusted narrator. "
                         "For the lists, too few reports are matched to score. The figures above only describe them, "
                         "and "
                         f"{len(S.lists_waiting())} list entries still wait for the reviewer."))

    # ---------------------------------------------------------------- 10 and 11

    def gold(self) -> None:
        from itibar import network_gold as NG
        self.add("## 10. Cases checked against the literature", "",
                 "Each case was read by hand before the corpus run (D110). Its routes' dates and classes are asserted "
                 "in `tests/gold/network_routes.csv`, and the rest in `tests/gold/gold.yaml`.", "",
                 *NG.narrative(self))

    def variants(self) -> None:
        rows = []
        tests = self.scores[self.scores["run"] == "default"].drop_duplicates(["test", "part"])[["test", "part"]]
        names = [v for v in T.cfg()["variants"] if v in self.runs]
        for t, part in tests.itertuples(index=False):
            for a in "SRC":
                base = self.sc(t, part, a)
                if base == "none":
                    continue
                rows.append([f"{t} {part.replace('_', ' ')}", a, f"**{base}**",
                             *[(lambda s: s if s != base else "·")(self.sc(t, part, a, v)) for v in names]])
        changed = [r for r in rows if any(x != "·" for x in r[3:])]
        self.add("## 11. Every score under every variant", "",
                 "A dot means the variant gives the same score as the committed definition. The variants:", "",
                 "\n".join(f"- **{v}**: {VARIANT_NOTE[v]}." for v in names), "",
                 "`same_link`, `source_dates` and `recension` come from the predictions. `attested`, `compatible` and "
                 "`strict` were added after reading the gold bundles and before any corpus run, because reading those "
                 "bundles showed three ways for something nobody transmitted to look like a route or a branch, each "
                 "favouring S (D110). Nothing else changed.", "",
                 md(rows, ["test", "account", "committed", *names]), "",
                 f"{len(changed)} of the {len(rows)} scores change under at least one variant.", "",
                 attested_line(rows, names))

    def unasked(self) -> None:
        """What nobody asked: how growth changes, which books join high, and what the dates decide."""
        u = self.G[self.G["earliest"] <= 261]
        tags = [*map(str, N.cutoffs()), "all"]
        rows, per = [], []
        for a, z in zip(tags, tags[1:]):
            dk, dq = (u[f"k_{t}_{z}"].mean() - u[f"k_{t}_{a}"].mean() for t in ("all", "thiqa_up"))
            dn = int(u[f"chains_{z}"].sum() - u[f"chains_{a}"].sum())
            per.append(1000 * len(u) * dk / dn)
            rows.append([f"{a} → {z}", f"{dn:,}", f"+{dk:.2f}", f"+{dq:.2f}", f"{per[-1]:.0f}"])
        j = self.run.t["joins"]
        j = j[j["unit"] == "G"]
        p = S.period(j["year"])
        routed = j["cls"].isin(S.MAIN)
        newc = [j[(p == i) & routed]["cls"].isin(["d", "e"]).mean() for i in range(1, len(S.PERIODS))]
        self.add("## 12. What we did not think to ask", "",
                 "**Three ways the graph can show what nobody transmitted.** Reading five bundles by eye, before any "
                 "corpus test, showed that a threshold can splice a route out of a chain it rejects, that a compiler's "
                 "exemption can be borrowed for a link his book doesn't have, and that a dropped name can create a "
                 "branch and move a common link (D110, §10). After the first scores, longer chains turned out to "
                 "fail thresholds more often (D117, §5). Each one makes the early record look different from what was "
                 "transmitted, and none is visible in the totals.", "",
                 claim(abs(u["k_all_261"].mean() / u["k_all_all"].mean() - 0.5) < 0.05 and max(per[1:]) < per[0] / 2,
                       "**Growth flattens.** For the reports attested by 261, about half of their final κ (mean "
                       f"{u['k_all_261'].mean():.2f} of {u['k_all_all'].mean():.2f}) is already there by 261. After "
                       "that, each 1,000 chains adds less than half as many lines as it did between 200 and 261:"), "",
                 md(rows, ["books dated", "chains added", "mean κ, everyone", "mean κ, thiqa and above",
                           "κ gained per 1,000 chains (total over reports)"]), "",
                 claim(per[0] == max(per) and per[-1] < per[0] / 3,
                       f"Each 1,000 chains added about {per[0]:.0f} lines between 200 and 261 and about "
                       f"{per[-1]:.0f} after 458. Some of that is inevitable: the more lines a report has, the more "
                       "often a new chain repeats one.")
                 + " "
                 + claim(newc[0] > 2 * newc[-1],
                         f"Chains that bring a new companion fall from {pct(newc[0])} of the later routed chains first "
                         f"written 201–261 to {pct(newc[-1])} of those after 458. C predicted that the share of new "
                         "routes that join high (new companions among them) would rise in later books (P5)."))
        a_share = [(j.loc[p == i, "cls"] == "a").mean() for i in range(len(S.PERIODS))]
        own = j["book_id"].map(self.run.books["compiler_rawi"]).eq(9624).fillna(False)        # al-Bayhaqi
        rest_406 = (j.loc[(p == 5) & ~own, "cls"] == "a").mean()
        hazm = (j.loc[j["book_id"] == 232, "cls"] == "a").mean()
        self.add("**Handing on earlier books takes over in the 5th century.** "
                 + claim(a_share[5] > 2 * a_share[4] and rest_406 > 1.8 * a_share[4] and hazm > 0.7,
                         f"Between 361 and 405, {pct(a_share[4], 0)} of later chains hand on an earlier corpus book; "
                         f"between 406 and 458, {pct(a_share[5], 0)} do (fig9). al-Bayhaqī (d. 458), who says that "
                         "by his day chains are heard to keep them alive (§2), is among these compilers. It is not only "
                         f"his doing: without his books the share is still {pct(rest_406, 0)}, and it is "
                         f"{pct(hazm, 0)} in Ibn Ḥazm's *Muḥallā* (d. 456). Part of the rise is automatic, because "
                         "each new book adds a compiler that later chains can pass through, and the figures cannot "
                         "separate the two."))
        g = j[j["cls"].isin(S.NEW)].copy()
        g["high"] = g["cls"].isin(S.ABOVE)
        g["bad"] = g["new_weakest"].map(S_distrusted).astype(float)
        t = g.groupby("book_id").agg(routes=("high", "size"), high=("high", "mean"), bad=("bad", "mean"))
        t = t[t["routes"] >= 300].join(self.run.books[["name", "year"]]).sort_values("high", ascending=False)
        rows = [[r["name"], int(r["year"]), f"{int(r['routes']):,}", pct(r["high"]), pct(r["bad"])]
                for _, r in t.head(10).iterrows()]
        rest = t.head(10)[t.head(10).index != 56]
        ids = self.con.execute("""SELECT list(sr.rawi_id) FROM sanads s JOIN hadiths h ON h.id = s.hadith_id
            JOIN sanad_rawis sr ON sr.sanad_id = s.id WHERE h.book_id = 56 AND h.group_id IS NOT NULL
            GROUP BY s.id""").fetchall()
        rabi = (len(ids), sum(31544 in r[0] for r in ids))
        lvl = int(self.run.rawi.at[31544, "rank_no"])
        q = self.run.t["routes"]
        q = q[q["unit"] == "G"]
        dv = pd.DataFrame({"d": q[q["kind"] == "dive"].groupby("book_id").size(), "n": q.groupby("book_id").size()}).fillna(0)
        dv = dv[dv["n"] >= 300]
        top_dive = int((dv["d"] / dv["n"]).idxmax())
        hi, lo = g[g["high"]]["bad"].mean(), g[~g["high"]]["bad"].mean()
        self.add("**The books where new routes join highest are mostly the oldest.** Of the books with at least 300 "
                 "new oral routes (b–e), these have the largest share joining above a common link or bringing a new "
                 "companion. *Distrusted* counts all of the book's new routes that have a new narrator:", "",
                 md(rows, ["book", "year", "new routes", "join high (c, d, e)", "distrusted new narrator"]), "",
                 claim((rest["year"] <= 279).all() and 56 in t.head(10).index,
                       "Nine of the ten are dated by 279. An early book has little written before it, so almost "
                       "everything it records is new. That is where it stands in time, not late invention. **The "
                       "exception is Musnad al-Rabīʿ**, in al-Warijlānī's late arrangement (570): "
                       f"{pct(t.at[56, 'high'], 0)} of its new routes join high, and {pct(t.at[56, 'bad'], 0)} of "
                       "those with a new narrator have a distrusted one. ")
                 + claim(rabi[1] > 0.8 * rabi[0] and lvl == 9 and top_dive == 56,
                         f"That figure is mostly about one man: {rabi[1]} of the book's {rabi[0]} chains pass through "
                         f"{self.name[31544]}, whom the source grades level 9, unknown. Level 9 (*majhūl*) means the critics did "
                         "not know who he was. It is not a judgement that he was weak. The book also has the highest dive rate "
                         "in §7's table. Its year here is its late arranger's, and says nothing about how old "
                         "its contents are. The source dates it to 103."),
                 "",
                 claim(hi > 2 * lo, f"Across all books, {pct(hi)} of the new routes that join high have a distrusted "
                       f"new narrator, against {pct(lo)} of the new students at or below a common link (only routes "
                       "with a new narrator are counted). P7 makes a different comparison, with the report's "
                       "earliest chains over the same generations, and finds a much smaller gap (§6.1). The two "
                       "should not be read as the same measure."))
        src = self.runs.get("source_dates")
        if src is not None:
            su = src.t["units"]
            su = su[su["unit"] == "G"].set_index("group_id")
            base = self.G["earliest"]
            only = (su["earliest"] <= 200) & ~(base.reindex(su.index) <= 200)
            back = (base.reindex(su.index) <= 200) & ~(su["earliest"] <= 200)
            by_book = su.loc[only, "earliest_book"].astype(int).value_counts()
            self.add("**Book dates decide what \"early\" is.** "
                     + claim(set(by_book.index) == {56, 47, 55, 203} and by_book.sum() == only.sum(),
                             f"On the source's own years, {int(only.sum())} more reports count as attested by 200 AH, "
                             "all because of four books: "
                             + "; ".join(f"{self.run.books.at[b, 'name']} ({n}: the source says "
                                         f"{int(self.run.books.at[b, 'recorded_year'])}, corrected to "
                                         + ("undated" if pd.isna(self.run.books.at[b, "year"])
                                            else str(int(self.run.books.at[b, "year"]))) + ")"
                                         for b, n in by_book.items())
                             + f". The corrections also bring {int(back.sum())} reports to 200 or earlier, all through "
                             + "; ".join(f"{self.run.books.at[b, 'name']} (the source says "
                                         f"{int(self.run.books.at[b, 'recorded_year'])}, corrected to "
                                         f"{int(self.run.books.at[b, 'year'])})"
                                         for b in self.G.loc[base.index.isin(back[back].index), "earliest_book"]
                                         .astype(int).value_counts().index) + ". Each of the four books is named after an early figure, but was compiled "
                             "or arranged by a later scholar, or by one whose death year is unknown (§1). Anyone "
                             "using a dataset's book dates to study early isnāds should check who compiled each book."))

    def closing(self) -> None:
        rows = []
        tests = self.scores[self.scores["run"] == "default"].drop_duplicates(["test", "part"])[["test", "part"]]
        observed = self.observed()
        for t, part in tests.itertuples(index=False):
            rows.append([f"{t} {part.replace('_', ' ')}", *[self.sc(t, part, a) for a in "SRC"],
                         observed.get((t, part), "")])
        self.add("## 13. All the results in one table", "",
                 "What each account predicted is quoted under each test above. Here, per account: *met*, *not met*, "
                 "*unclear*, *mixed* (the two units disagree), *too few*, or *none* (no prediction).", "",
                 md(rows, ["test", "S", "R", "C", "observed"]))
        self.plain()

    def observed(self) -> dict[tuple[str, str], str]:
        g = lambda t, s, u="G", th="", c=0: self.est(t, s, u, th, c)                # noqa: E731
        lists_ = S.p12(self.run)
        out = {
            ("P1", "law"): f"law − rest {pts(g('P1', 'law − rest, share dying ≥ 100', 'G', 'all'))} pts",
            ("P2", "iraq"): f"law − rest {pts(g('P2', 'law − rest, share in Iraq (standardised)', 'G', 'all'))} pts in Iraq",
            ("P3", "benchmark"): f"excess movement, everyone {pts(g('P3', 'moved, early − draws', 'G', 'all', 261))} pts by 261; "
                                 f"thiqa {pts(g('P3', 'moved, early − draws', 'G', 'thiqa_up', 261))}",
            ("P4", "benchmark"): f"early ÷ draws by 261: everyone {g('P4', 'κ, early ÷ draws', 'G', 'all', 261).point:.2f}, thiqa "
                                 f"{g('P4', 'κ, early ÷ draws', 'G', 'thiqa_up', 261).point:.2f} (same horizon: "
                                 f"{g('P4', 'same-horizon κ, early ÷ draws (added after the results)', 'G', 'all', 261).point:.2f}, "
                                 f"{g('P4', 'same-horizon κ, early ÷ draws (added after the results)', 'G', 'thiqa_up', 261).point:.2f})",
            ("P5", "joins"): f"c+d+e {pct(g('P5', 'c+d+e of b–e').point)} of b–e; a+b {pct(g('P5', 'a+b of a–e').point)} of a–e; "
                             f"late − early {pts(g('P5', 'c+d+e share, >458 − ≤303'))} pts",
            ("P6", "gain"): f"c+d+e give {pct(g('P6', 'gain from c+d+e', 'G', 'all').point)} of the gain (everyone) and "
                            f"{pct(g('P6', 'gain from c+d+e', 'G', 'thiqa_up').point)} (thiqa); G ratio "
                            f"{g('P6', 'G thiqa_up ÷ G all').point:.2f}",
            ("P7", "reliability"): f"new − early {pts(g('P7', 'distrusted, new − early, same generations'))} pts (G), "
                                   f"{pts(g('P7', 'distrusted, new − early, same generations', 'K'))} (K)",
            ("P8", "late_appearing"): f"{pts(g('P8', 'late-appearing, c+d+e − b'))} pts; "
                                      f"{pct(g('P8', 'distrusted share of the late-appearing').point)} of them distrusted",
            ("P9", "after_tabarani"): f"c+d+e {pct(g('P9', 'c+d+e of a–e').point)}; a+b {pct(g('P9', 'a+b of a–e').point)}; "
                                      f"distrusted {pct(g('P9', 'distrusted new narrator').point)}",
            ("P10", "reliability"): f"dives − through {pts(g('P10', 'distrusted, dives − through, by period'))} pts; "
                                    f"{pct(g('P10', 'distrusted share of dives').point)} of dives distrusted",
            ("P10", "single_strands"): f"{pct(g('P10', 'dives that are single strands').point)}, **near certain by definition: no evidence** (D118)",
            ("P10", "date"): f"median difference {g('P10', 'median year, dives − through').point:+.0f} years",
            ("P10", "books"): f"named books ×{g('P10', 'dive rate, named books ÷ others').point:.2f}, all from al-Ṭabarānī's (§7)",
            ("P11", "filter"): f"partial ρ: students {g('P11', 'ρ(level, students_partial)', 'narrators').point:+.2f}, solitude "
                               f"{g('P11', 'ρ(level, solitude_partial)', 'narrators').point:+.2f}; tadlīs ρ "
                               f"{g('P11', 'ρ(tadlīs tier, share of «عن»)', 'narrators').point:+.2f}",
            ("P12", "lists"): f"{lists_['n']} reports matched; {pct(lists_['lost_saduq'].point)} of κ lost at ṣadūq",
            ("P13", "companions"): f"early ÷ draws {g('P13', 'companions, early ÷ draws', c=261).point:.2f} by 261, "
                                   f"{g('P13', 'companions, early ÷ draws', c=360).point:.2f} by 360",
        }
        return out

    def plain(self) -> None:
        """The short closing section, in plain words. Every sentence about a result goes through `claim`."""
        d = self.scores[self.scores["run"] == "default"]

        def got(a: str, value: str) -> list[str]:
            x = d[(d["account"] == a) & (d["score"] == value)]
            return [f"{t} ({p.replace('_', ' ')})" for t, p in zip(x["test"], x["part"])]

        rows = [[name, *[str(len(got(a, v))) for v in ("met", "not met", "mixed", "unclear", "too few")]]
                for a, name in (("S", "S, routes added later"), ("R", "R, real transmission"),
                                ("C", "C, the critics' own account"))]
        nobody = [f"{t} ({p.replace('_', ' ')})" for (t, p), x in d.groupby(["test", "part"], sort=False)
                  if not (x["score"] == "met").any() and not (x["score"] == "too few").any()]
        e = self.est
        hz = "same-horizon κ, early ÷ draws (added after the results)"
        z = self.stats[(self.stats["test"] == "P4") & (self.stats["threshold"] == "thiqa_up")
                       & ~self.stats["stat"].str.startswith("open")]          # scored and same-horizon: 7 runs × 2 × 2 × 2
        core = len(z) == 8 * len(self.runs) and (z["lo"] > 1 - S.RATIO).all()
        scored = e("P4", "κ, early ÷ draws", "G", "all", 261)
        k_all = e("P4", hz, "K", "all", 261)
        everyone, trusted = e("P4", hz, "G", "all", 261), e("P4", hz, "G", "thiqa_up", 261)
        trusted_k = e("P4", hz, "K", "thiqa_up", 261)
        comp, dive = e("P13", "companions, early ÷ draws", "G", cutoff=261), S.p10_trust(self.run, "G")
        down, up = e("P5", "a+b of a–e"), e("P5", "c+d+e of b–e")
        late, who = S.p8(self.run, "G")
        after = e("P9", "distrusted new narrator")
        self.add("## 14. In plain words", "",
                 md(rows, ["account", "met", "not met", "mixed", "unclear", "too few"]), "",
                 "**No account fits every test.** Counting scores is not the same as weighing them. One of S's "
                 "`met` scores, that dives are single strands, is nearly certain by definition and is no evidence "
                 "(§7). Some `not met` scores come from predictions that had to hold at two dates or in two units, "
                 "and held in some of them.")
        self.add("**Routes added later (S).** "
                 + claim(set(got("S", "met")) == {"P10 (reliability)", "P10 (single strands)"}
                         and everyone.lower(S.RATIO, 1.0) is True and comp.lower(S.RATIO, 1.0) is True,
                         "It fits where everyone is counted and the early books are compared with chance: by 261 "
                         f"they hold {pct(1 - scored.point, 0)} fewer independent lines "
                         f"({pct(1 - everyone.point, 0)} fewer over the same generations), and "
                         f"{pct(1 - comp.point, 0)} fewer companions, than recording order alone would give. "
                         "By 360 both gaps are small. New routes that join high are carried by weaker narrators, "
                         "more clearly in the companion unit than in groups. "
                         f"{pct(dive[1].point, 0)} of dives have a distrusted narrator.")
                 + " It fails on most of the rest. "
                 + claim(down.above(0.5) is True and up.above(0.5) is False and late.same(S.SHARE) is True
                         and self.sc("P1", "law", "S") == "not met" and self.sc("P10", "date", "S") == "not met",
                         f"{pct(down.point, 0)} of later chains in classes a–e hand on an earlier book or add a "
                         "student at or below a common link. Law reports' common links are no later than the rest's, "
                         "and law's are less often Iraqi. Dives are no later than other routes. Men who should have "
                         "been seen earlier are barely commoner in the new high routes than elsewhere. Common links "
                         "move more than chance predicts, but in groups by less than the margin. (In companion "
                         "reports, with the two loosest thresholds, it is more than the margin by 261.) New companions "
                         "and routes that join above a common link give less than half of the growth."))
        self.add("**Real transmission, progressively recorded (R).** "
                 + claim(set(got("R", "met")) == {"P1 (law)", "P5 (joins)", "P8 (late appearing)",
                                                  "P9 (after tabarani)"},
                         "It fits on where later chains join: new students and copied books are most of them, even "
                         "among the chains that broke al-Ṭabarānī's claims. It also fits on law and on the "
                         "late-appearing men.")
                 + " It fails where it predicted no difference and there is one. "
                 + claim(dive[0].higher(S.SHARE) is True and self.sc("P10", "reliability", "R") == "not met"
                         and self.sc("P13", "companions", "R") == "not met",
                         "Dives are much weaker than ordinary routes. The new high routes are weaker than the "
                         "earliest chains, clearly so in the companion unit. By 261 the early books hold fewer "
                         "lines, counting everyone, and fewer companions than chance predicts."))
        self.add("**The critics' own account (C).** "
                 + claim(set(got("C", "met")) == {"P10 (reliability)", "P10 (books)"},
                         "Two of its predictions are met. Dives are mostly weak, and together the collections Ibn Rajab "
                         "named have about twice the dive rate of other books of the same period, which only C "
                         "predicted. That comes entirely from al-Ṭabarānī's *Muʿjams* (§7).")
                 + " Its central claim is that counting only trustworthy narrators, the record stays stable. "
                 + claim(core and trusted.lower(S.RATIO, 1.0) is False and trusted_k.lower(S.RATIO, 1.0) is False
                         and self.sc("P4", "benchmark", "C") == "not met",
                         "The κ benchmarks (P4) show no material shortfall among trusted narrators, in either unit, "
                         "at either date, or under any of the six variants. By 261 "
                         f"the early books hold {trusted.point:.2f} of the trusted lines expected from recording "
                         f"order in groups, and {trusted_k.point:.2f} in companion reports, compared over the same "
                         "generations. But C's score on that test is *not met*. It also needed a material gap for "
                         "everyone at both dates and in both units, and there is one only in groups by 261.")
                 + " It fails elsewhere. "
                 + claim(up.above(0.5) is False and self.est("P5", "c+d+e share, >458 − ≤303").point < 0
                         and who.above(0.5) is False and after.above(0.5) is False
                         and self.sc("P11", "filter", "C") == "not met",
                         "The share of new routes that join high falls in later books instead of rising. Most "
                         "late-appearing men in those routes are *not* rated weak or unknown. Only "
                         f"{pct(after.point, 0)} of the routes that later broke al-Ṭabarānī's claims have a distrusted "
                         "new narrator. The ratings track solitude, but the link with students is weak, and the "
                         "tadlīs tiers run the opposite way to the prediction."))
        self.add("**What separates S from C.** Both expect late routes, and only the trusted core tells them apart. "
                 + claim(core and everyone.lower(S.RATIO, 1.0) is True and k_all.lower(S.RATIO, 1.0) is False
                         and k_all.hi < 1,
                         f"In all {len(z)} estimates of P4 at `thiqa_up` (the scored and same-generation ratios, both "
                         f"units, both dates, all {len(self.runs)} runs), the whole interval is above 0.90; the "
                         f"lowest estimate is {z['point'].min():.2f}. S needs a material shortfall there, so this "
                         "counts against S and fits both R and C. Among everyone, by 261 the shortfall is material "
                         "in groups, which fits S and C but not R. In companion reports, the unit Cook's argument "
                         f"is about, it is about {pct(1 - k_all.point, 0)}: real, but less than the margin. By 360 it "
                         "is a few percent in both. No one account explains all three."))
        self.add("**Tests where no account's prediction was met:** "
                 + (", ".join(nobody) + "." if nobody else "none.") + " "
                 + f"P12 could not be scored: only {S.p12(self.run)['n']} listed reports are matched, below the floor "
                 f"of {S.MIN_REPORTS}, and {len(S.lists_waiting())} list entries are waiting for the reviewer.")
        self.add("**What none of this can show.** A date here is the latest a route can have been written down, so a "
                 "route may be much older than its first book, and nothing here can show that it is. \"Early\" "
                 "depends on the few books that survive from that time. The critics graded men by looking at much the "
                 "same routes, so agreement between the ratings and the network shows coherence, not that the ratings "
                 "were right. κ counts independent lines, not true ones. The random-order benchmark assumes a "
                 "report's routes were equally likely to be recorded in any of its books. The independent check, "
                 "whether the wording of reports follows their branches, is bucket 3. Nothing in this report says "
                 "whether any hadith is authentic.")

    def build(self) -> str:
        self.add("# What the transmission network shows over time", "",
                 "*Generated by `make network` from `out/network/` (`itibar.network_report`). The predictions are in "
                 f"[network_predictions.md](network_predictions.md), committed ({predictions_commit()}) before any "
                 "test was run. They are quoted here and not edited. Every score uses the committed definitions. "
                 "Where the data showed that a definition could mislead, a variant was added beside it, with the "
                 "reason (DECISIONS D110, D116–D118).*", "", RERUN, "",
                 "Three accounts are tested the same way. **S**: routes were added later. **R**: real transmission, "
                 "progressively recorded. **C**: the classical critics' own account, in which invention happened and "
                 "their ratings caught it. Intervals are 95% bootstraps over reports. This report describes the "
                 "network. It says nothing about whether any hadith is authentic.")
        for step in (self.dating, self.books, self.links, self.stability, self.growth, self.joins, self.dives,
                     self.filters, self.lists, self.gold, self.variants, self.unasked, self.closing):
            step()
        return "\n".join(self.L).rstrip() + "\n"


RERUN = ("*The scored tables were rerun on 18 December 2026 with the eight chains corrected in D269. No outcome changed. "
         "The numbers from before are in [the report at 4ab188b](https://github.com/haseeb-crescent/itibar/blob/4ab188b/reports/"
         "network.md).*")


def S_distrusted(v) -> bool | None:
    return None if pd.isna(v) else N.distrusted(int(v))


def main() -> None:
    runs = S.load_runs()
    d = N.out_dir()
    stats, scores = pd.read_parquet(d / "stats.parquet"), pd.read_parquet(d / "scores.parquet")
    r = Report(runs, stats, scores, data.views())
    text = r.build()
    (paths.REPORTS_DIR / "network.md").write_text(text, encoding="utf-8")
    from itibar import network_figures
    network_figures.main(r)
    print(paths.REPORTS_DIR / "network.md")


if __name__ == "__main__":
    main()
