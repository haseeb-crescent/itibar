"""Question 3: hide the early books, date each saying from the later ones by each rule, then open the early books."""

from __future__ import annotations


import multiprocessing as mp

import pandas as pd

from itibar import config
from itibar.answer_key import stats as T
from itibar.answer_key.base import World, cfg
from itibar.answer_key.links import RULES, links, reports

SIZES = (("1", 1, 1), ("2", 2, 2), ("3-4", 3, 4), ("5-9", 5, 9), ("10-19", 10, 19), ("20+", 20, 10 ** 9))


def his_books() -> frozenset[int]:
    return frozenset(config.load("common_link")["book_sets"]["juynboll_sources"])


def six_books() -> frozenset[int]:
    return frozenset(int(b) for b in cfg()["six_books"])


def outcome(w: World, L: list[int], by: int) -> tuple[str, int | None, int | None]:
    """silent: the rule names nobody. right: the earliest man it names died by the year of the early book. late: after
    it. undated: nobody it names has a death year."""
    if not L:
        return "silent", None, None
    d = [(int(w.corpus.narrators.death[x]), x) for x in L if w.corpus.narrators.death[x] > 0]
    if not d:
        return "undated", L[0], None
    y, x = min(d)
    return ("right" if y <= by else "late"), x, y


def dated(w: World, chains: dict, cutoff: int, rules=RULES) -> pd.DataFrame:
    """One row per saying from a companion in a book of `cutoff` or earlier, per rule and set of later books."""
    his, six, nar = his_books(), six_books(), w.corpus.narrators
    rows = []
    for (q, comp), ss in reports(w).items():
        early = [s for s in ss if w.year.get(w.book[s], 9999) <= cutoff]
        late = [s for s in ss if w.year.get(w.book[s], 0) > cutoff and s in chains]
        if not early:
            continue
        first = min(w.year[w.book[s]] for s in early)
        in_six = any(w.book[s] in six for s in late)
        for books in ("juynboll_sources", "all"):
            use = [s for s in late if books == "all" or w.book[s] in his]
            got = links(w, w.group[early[0]], [chains[s] for s in use], rules)
            for r in rules:
                res, man, died = outcome(w, got[r], first)
                around = bool(got[r]) and not any(set(got[r]) & set(w.rawis[s]) for s in early)
                rows.append((cutoff, q, comp, books, r, in_six, len(use), len({w.book[s] for s in use}), first,
                             min((w.year[w.book[s]] for s in use), default=None), res, man, died,
                             bool(got[r]) and comp in got[r], around, len(got[r])))
    d = pd.DataFrame(rows, columns=["cutoff", "saying", "companion", "books", "rule", "in_six", "chains", "n_books",
                                    "early_year", "later_year", "result", "man", "died", "is_companion", "around",
                                    "named"])
    d["silent"], d["right"], d["late"] = (d["result"].eq(x) for x in ("silent", "right", "late"))
    d["finds"] = ~d["silent"]
    return d


def not_early(w: World, chains: dict, cutoff: int) -> pd.DataFrame:
    """The sayings of the Six Books that no book up to `cutoff` has from this companion: how often each rule is silent
    on them, on the same books. Being absent from the early books does not make a saying late."""
    his, six = his_books(), six_books()
    rows = []
    for (q, comp), ss in reports(w).items():
        if any(w.year.get(w.book[s], 9999) <= cutoff for s in ss) or not any(w.book[s] in six for s in ss):
            continue
        use = [s for s in ss if w.book[s] in his and s in chains]
        got = links(w, w.group[ss[0]], [chains[s] for s in use], RULES)
        rows += [(q, comp, r, len(use), not got[r]) for r in RULES]
    return pd.DataFrame(rows, columns=["saying", "companion", "rule", "chains", "silent"])


def results(D: dict[int, pd.DataFrame], absent: pd.DataFrame) -> dict:
    out: dict = {}
    for cut, d in D.items():
        o = out[str(cut)] = {}
        for (books, rule), x in d.groupby(["books", "rule"], sort=False):
            for scope, y in (("in_six", x[x["in_six"]]), ("every", x[x["chains"].gt(0)])):
                found = y[y["finds"]]
                below = found[~found["is_companion"]]
                o[f"{books}/{rule}/{scope}"] = {
                    "reports": len(y), "silent": T.rate(y, "silent"), "finds": T.rate(y, "finds"), "right": T.rate(y, "right"),
                    "late": T.rate(y, "late"), "undated": int(y["result"].eq("undated").sum()),
                    "right_where_named": T.rate(found[found["result"].ne("undated")], "right"),
                    "companion_where_named": T.rate(found, "is_companion"),
                    "right_where_below_companion": T.rate(below[below["result"].ne("undated")], "right"),
                    "around_where_named": T.rate(found, "around"),
                    "around_where_below_companion": T.rate(below, "around"),
                    "by_chains": {k: {"silent": T.rate(z, "silent", draws=300), "right": T.rate(z, "right", draws=300),
                                      "late": T.rate(z, "late", draws=300)}
                                  for k, lo, hi in SIZES for z in [y[y["chains"].between(lo, hi)]] if len(z)}}
        y = d[d["in_six"] & d["books"].eq("juynboll_sources") & d["rule"].eq("juynboll") & d["silent"]]
        gap = (y["later_year"] - y["early_year"]).dropna()
        o["silence_read_as_late"] = {"reports": len(y), "years_too_late_median": float(gap.median()) if len(gap) else None,
                                     "no_chain_in_his_books": int(y["chains"].eq(0).sum())}
    cut = str(min(D))
    y = D[int(cut)]
    y = y[y["in_six"] & y["books"].eq("juynboll_sources")]
    out["silence_as_evidence"] = {}
    for r in RULES:
        a, b = y[y["rule"].eq(r)], absent[absent["rule"].eq(r)]
        out["silence_as_evidence"][r] = {
            "in_an_early_book": T.rate(a, "silent"), "in_none": T.rate(b, "silent"),
            "ratio": T.difference(b, a, "silent", ratio=True),
            "by_chains": {k: {"in_an_early_book": T.rate(a[a["chains"].between(lo, hi)], "silent", draws=300),
                              "in_none": T.rate(b[b["chains"].between(lo, hi)], "silent", draws=300)}
                          for k, lo, hi in SIZES}}
    return out


CTX: dict = {}


def _one(cut: int | None) -> pd.DataFrame:
    w, chains, first = CTX["w"], CTX["chains"], CTX["first"]
    return not_early(w, chains, first) if cut is None else dated(w, chains, cut)


def run(w: World, chains: dict, workers: int = 2) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    cuts = [int(c) for c in cfg()["early_cutoffs"]]
    CTX.update(w=w, chains=chains, first=cuts[0])
    jobs = [*sorted(cuts, reverse=True), None]
    if workers > 1:
        with mp.get_context("fork").Pool(workers) as p:
            got = dict(zip(jobs, p.map(_one, jobs, chunksize=1)))
    else:
        got = {c: _one(c) for c in jobs}
    A = got.pop(None)
    D = {c: got[c] for c in cuts}
    return results(D, A), pd.concat(D.values(), ignore_index=True), A
