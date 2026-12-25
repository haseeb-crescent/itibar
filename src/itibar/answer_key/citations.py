"""Question 1: do later citations of an author check out against his book, and what predicts it?"""

from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import links as L
from itibar.answer_key import stats as T
from itibar.answer_key.base import BANDS, NOBODY, World, authors, cfg, citations, fellow_pupils

AGES = (("to 261", 0, 261), ("262-360", 262, 360), ("after 360", 361, 10_000))
STUDENTS = ("1", "2", "3+")
COLS = {"author": None, "students": list(STUDENTS), "band": ["trusted", "saduq", "weak", "abandoned", "none"],
        "age": [a[0] for a in AGES], "place": ["through", "around", "none"]}
REASONS = ("other_teacher", "same_theme", "other_recension", "critic", "oddity_book", "unexplained")


def age(year: int) -> str:
    return next(n for n, lo, hi in AGES if lo <= year <= hi)


def count_students(d: pd.DataFrame, free: bool = False) -> pd.Series:
    """How many different men carry the saying straight from the author, in direct citations; `0` where the later
    book names him with nobody in between. `free`: only chains without the men who handed down his book, because a
    saying in a famous book has many students for that reason alone."""
    n = d[d["direct"] & d["student"].notna() & ~(d["by_transmitter"] & free)].groupby(["author", "saying"])["student"].nunique()
    k = pd.Series([n.get(x, 0) for x in zip(d["author"], d["saying"])], index=d.index)
    return k.map(lambda v: "3+" if v >= 3 else str(int(v)))


def table(w: World, chains: dict, his: frozenset[int]) -> pd.DataFrame:
    """Every citation of every author with its marks and predictors."""
    parts = []
    for group in ("whole", "partial", "hammam"):
        for name, rid in authors(group).items():
            d = citations(w, name, rid)
            d.insert(1, "rawi", rid)
            d.insert(2, "group", group)
            parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d["students"], d["students_free"] = count_students(d), count_students(d, free=True)
    d["age"] = d["year"].map(age)
    H = L.hidden_links(w, chains, d[d["group"].eq("whole")], his)
    at = {(r.author, r.saying, r.companion, r.books, r.rule): list(r.links) for r in H.itertuples()}
    for books, rule, col in (("all", "juynboll", "place"), ("all", "itibar", "place_first_split"),
                             ("juynboll_sources", "juynboll", "place_his_books"),
                             ("juynboll_sources", "itibar", "place_first_split_his_books")):
        d[col] = [L.place(w.rawis[s], at.get((a, q, c, books, rule), [])) if not pd.isna(c) else "none"
                  for a, q, c, s in zip(d["author"], d["saying"], d["companion"], d["sanad_id"])]
    return d


def baseline(w: World) -> pd.DataFrame:
    parts = []
    for name, rid in authors("whole").items():
        x = fellow_pupils(w, rid, int(cfg()["fellow_pupil_years"]))
        x.insert(0, "author", name)
        parts.append(x)
    return pd.concat(parts, ignore_index=True)


def matched_baseline(d: pd.DataFrame, b: pd.DataFrame) -> dict:
    """The baseline with each teacher weighed as he is weighed among the author's own citations: a man like Nāfiʿ is
    cited from Mālik far more than from his fellow pupils."""
    out = {}
    for name, x in d.groupby("author"):
        n = x["teacher"].value_counts()
        r = b[b["author"].eq(name)].groupby("teacher")["checks"].mean()
        both = n.index.intersection(r.index)
        out[name] = (float((n[both] * r[both]).sum()), float(n[both].sum()))
    num, den = sum(a for a, _ in out.values()), sum(c for _, c in out.values())
    return {"pooled": round(num / den, 4) if den else None,
            **{k: round(a / c, 4) if c else None for k, (a, c) in out.items()}}


def above_matched(d: pd.DataFrame, b: pd.DataFrame, draws: int = 1000) -> dict:
    """The citations' rate less that matched baseline, with an interval that resamples the sayings of both together."""
    say = pd.Index(sorted(set(d["saying"]) | set(b["saying"])))
    cells = pd.MultiIndex.from_frame(pd.concat([x[["author", "teacher"]] for x in (d, b)]).drop_duplicates())

    def table(x):
        g = x.groupby(["author", "teacher", "saying"])["checks"].agg(["sum", "count"]).reset_index()
        return cells.get_indexer(pd.MultiIndex.from_frame(g[["author", "teacher"]])), say.get_indexer(g["saying"]), \
            g["sum"].to_numpy(float), g["count"].to_numpy(float)
    (c, s, k, n), (cb, sb, kb, nb) = table(d), table(b)

    def gap(w):
        N, M = np.bincount(c, n * w[s], len(cells)), np.bincount(cb, nb * w[sb], len(cells))
        both = (N > 0) & (M > 0)
        rate = np.bincount(cb, kb * w[sb], len(cells))[both] / M[both]
        return (k * w[s]).sum() / N.sum() - (N[both] * rate).sum() / N[both].sum() if both.any() else np.nan
    rng = np.random.default_rng(8)
    r = [gap(rng.multinomial(len(say), np.full(len(say), 1 / len(say))).astype(float)) for _ in range(draws)]
    v = gap(np.ones(len(say)))
    if np.isnan(v):
        return {"value": None, "low": None, "high": None}
    return {"value": round(float(v), 4), "low": round(float(np.nanquantile(r, .025)), 4),
            "high": round(float(np.nanquantile(r, .975)), 4)}


def reasons(w: World, d: pd.DataFrame, fixture: bool = False) -> pd.DataFrame:
    """Why a citation may fail: the first of these that holds, read on every citation so that failures can be set
    against citations that check out. `critic` and `oddity_book` are flags of their own too."""
    # the CI fixture's network has no critics' list; anywhere else a missing list is an error
    rejected = frozenset() if fixture else frozenset(int(x) for x in pd.read_parquet(
        paths.OUT_DIR / "network_units" / "critic_rejections.parquet", columns=["sanad_id"])["sanad_id"])
    odd = frozenset(int(b) for b in cfg()["oddity_lists"])
    other = {a: w_other(w, rid, cfg()["other_recensions"].get(a, ())) for a, rid in authors("whole").items()}
    crit = [s in rejected for s in d["sanad_id"]]
    in_odd = [b in odd for b in d["book_id"]]
    rec = [t in other.get(a, {}).get(q, ()) for a, q, t in zip(d["author"], d["saying"], d["teacher"])]
    out = d[["author", "sanad_id"]].copy()
    out["critic"], out["oddity_book"], out["other_recension"] = crit, in_odd, rec
    out["reason"] = [("checks" if ok else "other_recension" if r else "other_teacher" if h else "same_theme" if th
                      else "critic" if c else "oddity_book" if o else "unexplained")
                     for ok, h, th, r, c, o in zip(d["checks"], d["saying_held"], d["theme_checks"], rec, crit, in_odd)]
    return out


def best(x: pd.DataFrame) -> pd.DataFrame:
    """One row per author and saying: does any of its citations check out?"""
    return x.groupby(["author", "saying"])["checks"].max().reset_index()


def w_other(w: World, author: int, books) -> dict[str, set[int]]:
    """saying -> the teachers a book of another recension has it from."""
    out, books = defaultdict(set), frozenset(int(b) for b in books)
    if books:
        for s, b in w.book.items():
            v = w.rawis[s]
            if b in books and author in v and v.index(author) + 1 < len(v):
                out[w.saying[s]].add(v[v.index(author) + 1])
    return out


def per_book(d: pd.DataFrame, author: str, books) -> dict:
    """Of the different sayings a later book tells straight from the author, how many his books have."""
    x = d[d["author"].eq(author) & d["direct"] & d["book_id"].isin([int(b) for b in books])]
    g = x.groupby(["book_id", "saying"])[["checks", "saying_held", "theme_held"]].max().reset_index()
    return {str(b): {c: T.rate(y, c) for c in ("checks", "saying_held", "theme_held")} for b, y in g.groupby("book_id")}


# ---------------------------------------------------------------- the well-worn chain

def well_worn(w: World, d: pd.DataFrame, author: str = "malik") -> dict:
    """Sulūk al-jādda: do lone reports from him that fail sit on the routes he is best known for? His best-known
    routes are the three from teacher to companion that carry the most sayings in his own book. Each is one saying."""
    rid = authors("whole")[author]
    ix = w.author_index(rid)

    def route(s):
        v = w.rawis[s]
        return v[v.index(rid) + 1:]
    his = defaultdict(set)
    for q, ss in ix.chains.items():
        for s in ss:
            if w.ends_companion(s) and not any(x in NOBODY for x in route(s)):
                his[q].add(route(s))
    n = Counter(r for rs in his.values() for r in rs)
    top = [r for r, _ in sorted(n.items(), key=lambda x: (-x[1], x[0]))[:int(cfg()["well_worn_routes"])]]
    inside = {q: rs for q, rs in his.items() if w.inside(q)}
    book_share = sum(any(r in top for r in rs) for rs in inside.values()) / max(1, len(inside))
    x = d[d["author"].eq(author) & d["direct"] & d["students"].eq("1") & d["companion"].notna()].copy()
    x["top"] = [route(s) in top for s in x["sanad_id"]]
    x["sole_companion"] = [not any(w.ends_companion(s) and w.rawis[s][-1] == c and rid not in w.rawis[s]
                                   for s in w.by_saying[q]) for q, c in zip(x["saying"], x["companion"])]
    odd = frozenset(int(b) for b in cfg()["oddity_books"])
    out = {"routes": [list(map(int, r)) for r in top], "book_share": round(book_share, 4), "book_sayings": len(inside)}
    for label, y in (("all", x), ("without_oddity_books", x[~x["book_id"].isin(odd)])):
        g = y.groupby("saying").agg(checks=("checks", "max"), top=("top", "max"), sole=("sole_companion", "min"),
                                    band=("band", "first")).reset_index()
        bad, good = g[~g["checks"]], g[g["checks"]]
        out[label] = {"fail": T.rate(bad, "top"), "check": T.rate(good, "top"),
                      "ratio": T.difference(bad, good, "top", ratio=True),
                      "sole_companion_fail_top": T.rate(bad[bad["top"]], "sole"),
                      "sole_companion_fail_other": T.rate(bad[~bad["top"]], "sole"),
                      "top_by_band_fail": {b: T.rate(bad[bad["band"].eq(b)], "top") for b in (*BANDS, "none")},
                      "poor_against_trusted_fail": T.difference(bad[bad["band"].isin(["weak", "abandoned"])],
                                                                bad[bad["band"].eq("trusted")], "top", ratio=True)}
    # the same comparison where his book has the saying: do weak men carry more of his famous routes anyway?
    z = d[d["author"].eq(author) & d["direct"] & d["checks"] & d["companion"].notna()].copy()
    z["top"] = [route(s) in top for s in z["sanad_id"]]
    z = z.drop_duplicates(["saying", "band"])
    out["where_it_checks_out"] = {b: T.rate(z[z["band"].eq(b)], "top") for b in (*BANDS, "none")}
    out["poor_against_trusted_where_it_checks_out"] = T.difference(
        z[z["band"].isin(["weak", "abandoned"])], z[z["band"].eq("trusted")], "top", ratio=True)
    return out


# ---------------------------------------------------------------- everything question 1 reports

def results(w: World, d: pd.DataFrame, b: pd.DataFrame, why: pd.DataFrame) -> dict:
    whole = d[d["group"].eq("whole") & d["direct"]]
    free = whole[~whole["by_transmitter"]]
    names = list(authors("whole"))
    cols = {**COLS, "author": names}
    # each saying of an author counted once: a famous saying has many chains (added after half B, D287)
    each = whole.groupby(["author", "saying", "teacher"])["checks"].max().reset_index()
    out: dict = {"pooled": T.rate(whole), "pooled_by_saying": T.rate(each),
                 "pooled_not_direct_too": T.rate(d[d["group"].eq("whole")]),
                 "without_transmitters": T.rate(free), "by_transmitters": T.rate(whole[whole["by_transmitter"]]),
                 "saying_from_any_teacher": T.rate(whole, "saying_held"), "theme_same_teacher": T.rate(whole, "theme_checks"),
                 "possible_links_only": T.rate(whole[~whole["impossible"]])}
    out["authors"] = {}
    for a, x in d[d["direct"]].groupby("author", sort=False):
        by_s = x[x["students"].ne("0")].groupby(["saying", "students"])["checks"].max().reset_index()
        out["authors"][a] = {
            "group": x["group"].iloc[0], "all": T.rate(x), "without_transmitters": T.rate(x[~x["by_transmitter"]]),
            "theme": T.rate(x, "theme_checks"), "saying": T.rate(x, "saying_held"),
            "bands": {k: T.rate(x[x["band"].eq(k)]) for k in (*BANDS, "none")},
            "sayings_by_students": {k: T.rate(by_s[by_s["students"].eq(k)]) for k in STUDENTS}}
    fp = {a: T.rate(x) for a, x in b.groupby("author", sort=False)}
    out["fellow_pupils"] = {"authors": fp, "pooled": T.rate(b), "matched": matched_baseline(whole, b),
                            "matched_without_transmitters": matched_baseline(free, b)}
    out["above_fellow_pupils"] = T.difference(free, b)
    out["above_matched_fellow_pupils"] = above_matched(free, b)
    for col, lv in (("band", (*BANDS, "none")), ("students", ("0", *STUDENTS)), ("age", COLS["age"]),
                    ("place", COLS["place"]), ("place_first_split", COLS["place"]),
                    ("place_his_books", COLS["place"]), ("place_first_split_his_books", COLS["place"])):
        out.setdefault("by", {})[col] = {k: T.rate(whole[whole[col].eq(k)]) for k in lv}
        out.setdefault("by_without_transmitters", {})[col] = {k: T.rate(free[free[col].eq(k)]) for k in lv}
    out["by_students_and_band"] = {f"{s}|{k}": T.rate(whole[whole["students"].eq(s) & whole["band"].eq(k)])
                                   for s in STUDENTS for k in (*BANDS, "none")}
    pairs = {"one_student": ("students", "1", "3+"), "two_students": ("students", "2", "3+"),
             "saduq": ("band", "saduq", "trusted"), "weak": ("band", "weak", "trusted"),
             "abandoned": ("band", "abandoned", "trusted"), "after_360": ("age", "after 360", "to 261"),
             "from_262_to_360": ("age", "262-360", "to 261"), "around": ("place", "around", "through")}
    out["held_fixed"] = {}
    for label, x in (("all", whole), ("without_transmitters", free), ("malik", whole[whole["author"].eq("malik")]),
                     ("the_other_seven", whole[whole["author"].ne("malik")])):
        c = {k: v for k, v in cols.items() if k != "author" or x["author"].nunique() > 1}
        m = T.Model(x, c)
        out["held_fixed"][label] = {"n": m.n, **{k: m.effect(*e) for k, e in pairs.items()},
                                    "levels": {k: m.levels(k) for k in c if k != "author"}, "shares": T.shares(x, c)}
        raw = {}
        for k, (col, p, q) in pairs.items():
            raw[k] = T.difference(x[x[col].eq(p)], x[x[col].eq(q)])
        out["held_fixed"][label]["raw"] = raw
    alt = {**cols}
    alt.pop("place")
    m = T.Model(whole, {**alt, "place_first_split": COLS["place"]})
    out["held_fixed"]["all"]["around_first_split"] = m.effect("place_first_split", "around", "through")
    m = T.Model(whole, {**alt, "place_his_books": COLS["place"]})
    out["held_fixed"]["all"]["around_his_books"] = m.effect("place_his_books", "around", "through")
    m = T.Model(free, {**{k: v for k, v in cols.items() if k != "students"}, "students_free": COLS["students"]})
    out["held_fixed"]["without_transmitters"]["one_student_among_the_rest"] = m.effect("students_free", "1", "3+")
    one = whole[whole["students"].eq("1")]
    odd = frozenset(int(b) for b in cfg()["oddity_books"])
    out["lone_sayings"] = {label: {
        "all": T.rate(best(x)), "without_oddity_books": T.rate(best(x[~x["book_id"].isin(odd)])),
        "trusted_only": T.rate(best(x[x["band"].eq("trusted")])),
        "weak_or_abandoned": T.rate(best(x[x["band"].isin(["weak", "abandoned"])])),
        "in_books_to_261": T.rate(best(x[x["age"].eq("to 261")]))}
        for label, x in (("malik", one[one["author"].eq("malik")]), ("the_other_seven", one[one["author"].ne("malik")]))}
    y = whole.merge(why.drop(columns="author"), on="sanad_id")
    y = y.drop_duplicates(["author", "sanad_id"])
    bad, good = y[~y["checks"]], y[y["checks"]]
    un = bad[bad["reason"].eq("unexplained")]
    out["failures"] = {"reasons": {r: round(float(bad["reason"].eq(r).mean()), 4) for r in REASONS}, "n": len(bad),
                       "malik": {r: round(float(bad[bad["author"].eq("malik")]["reason"].eq(r).mean()), 4)
                                 for r in REASONS}, "malik_n": int(bad["author"].eq("malik").sum()),
                       "critic": {"fail": T.rate(bad, "critic"), "check": T.rate(good, "critic"),
                                  "ratio": T.difference(bad, good, "critic", ratio=True)},
                       "oddity_book": {"fail": T.rate(bad, "oddity_book"), "check": T.rate(good, "oddity_book")},
                       "unexplained": {"theme_in_his_book_from_another_teacher": T.rate(un, "theme_held"),
                                       "one_student": T.rate(un.assign(x=un["students"].eq("1")), "x"),
                                       "weak_or_worse": T.rate(un.assign(x=un["band"].isin(["weak", "abandoned"])), "x"),
                                       "checking_weak_or_worse": T.rate(
                                           good.assign(x=good["band"].isin(["weak", "abandoned"])), "x")},
                       "checks_if_rejected": T.rate(y[y["critic"]]), "checks_if_not": T.rate(y[~y["critic"]])}
    out["well_worn"] = well_worn(w, d)
    return out
