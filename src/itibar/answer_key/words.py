"""Question 2: how near do later versions bring us to the author's own wording, and how far apart are two versions
that we know come from one book?"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import combinations

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import stats as T
from itibar.answer_key.base import NOBODY, World, authors, cfg, transmitters

BODY = frozenset({"frame", "quoted"})
CUTS = (0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6, 0.7, 0.8)


@dataclass(frozen=True)
class Version:
    vid: int
    chains: tuple[int, ...]
    words: tuple[str, ...]


def versions(w: World, only: dict[str, int] | None = None) -> dict[int, Version]:
    """Whole texts of this half's sayings, in the text layer's comparison form, each with the chains it is evidence
    for. Texts the compiler cut short, or gave as "the same as" another, are left out. `only`: just the sayings in
    these authors' books."""
    keep = None if only is None else {q for a in only.values() for q in w.author_index(a).teachers}
    rows = w.con.execute("""
        SELECT version_id, CASE WHEN len(attrib_chains) > 0 THEN attrib_chains ELSE chains END, tok_cmp, tok_seg
        FROM read_parquet(?) WHERE kind = 'full' AND len(chains) > 0 ORDER BY version_id
        """, [str(paths.OUT_DIR / "texts.parquet")]).fetchall()
    out = {}
    for vid, ch, tok, seg in rows:
        ch = tuple(int(c) for c in ch if c in w.saying)
        if not ch or not w.inside(w.saying[ch[0]]) or keep is not None and w.saying[ch[0]] not in keep:
            continue
        words = tuple(t for t, s in zip(tok, seg) if s in BODY and t)
        if len(words) >= int(cfg()["min_words"]):
            out[int(vid)] = Version(int(vid), ch, words)
    return out


def likeness(a, b) -> float:
    """Dice on the words of two texts, repeats counted: twice the shared words over all words of both."""
    if not a or not b:
        return 0.0
    return 2 * sum((Counter(a) & Counter(b)).values()) / (len(a) + len(b))


def in_order(a, b) -> float:
    """The same with word order counted (difflib's matching blocks)."""
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def contained(a, b) -> float:
    """The share of the shorter text's words that the longer one has: a text that was only cut short still scores 1."""
    return sum((Counter(a) & Counter(b)).values()) / min(len(a), len(b)) if a and b else 0.0


def compare(a, b) -> tuple[float, float, float, int]:
    return likeness(a, b), in_order(a, b), contained(a, b), len(a)


def rebuild(texts: list[tuple[str, ...]], weight: list[float]) -> tuple[str, ...]:
    """One wording from several versions, by vote. The version most like the rest is the base. A word of the base stays
    if at least half the weight has it there. Words between two base words are put in where more than half the weight
    has the same ones."""
    if len(texts) == 1:
        return texts[0]
    total = sum(weight)
    near = [sum(weight[j] * likeness(texts[i], texts[j]) for j in range(len(texts)) if j != i) for i in range(len(texts))]
    base = texts[max(range(len(texts)), key=lambda i: (near[i], len(texts[i]), texts[i]))]
    keep, put = np.zeros(len(base)), defaultdict(Counter)
    for t, x in zip(texts, weight):
        at = 0
        for i, j, n in SequenceMatcher(None, base, t, autojunk=False).get_matching_blocks():
            if j > at:
                put[i][t[at:j]] += x
            keep[i:i + n] += x
            at = j + n
    out = []
    for i in range(len(base) + 1):
        if put[i]:
            seg, x = max(put[i].items(), key=lambda z: (z[1], z[0]))
            if x > total / 2:
                out += seg
        if i < len(base) and keep[i] >= total / 2:
            out.append(base[i])
    return tuple(out)


def told_from(w: World, V: dict[int, Version], rid: int) -> dict[tuple[str, int], list[tuple[int, int | None]]]:
    """(saying, teacher) -> the later versions told from this author with that teacher, each with the student nearest
    the author. A version counts when every chain it is evidence for passes through him."""
    ix, out = w.author_index(rid), defaultdict(list)
    for v in V.values():
        got = set()
        for s in v.chains:
            r = w.rawis[s]
            if rid not in r or w.book[s] in ix.books or w.year.get(w.book[s], 0) <= ix.year \
                    or r.index(rid) + 1 >= len(r):
                got = set()
                break
            p = r.index(rid)
            got.add((w.saying[s], r[p + 1], r[p - 1] if p else -w.book[s]))
        if got and len({g[:2] for g in got}) == 1:
            q, t, _ = min(got)
            out[(q, t)].append((v.vid, min(g[2] for g in got)))
    return dict(out)


def book_versions(w: World, V: dict[int, Version], rid: int) -> dict[tuple[str, int], dict[int, list[int]]]:
    """(saying, teacher) -> {book: versions} in the author's own books."""
    ix, out = w.author_index(rid), defaultdict(lambda: defaultdict(list))
    for v in V.values():
        s = v.chains[0]
        r = w.rawis[s]
        if w.book[s] in ix.books and rid in r and r.index(rid) + 1 < len(r):
            out[(w.saying[s], r[r.index(rid) + 1])][w.book[s]].append(v.vid)
    return {k: dict(x) for k, x in out.items()}


def nearest(V, own: list[int], words) -> float:
    """Likeness to the author's own version, the nearest one where his books have several."""
    return max(likeness(V[i].words, words) for i in own)


def rebuilt(w: World, V: dict[int, Version], group: str = "whole") -> pd.DataFrame:
    """Each saying of an author's book that later books also tell from him: his wording rebuilt without the book, set
    against it, with the fellow pupils' versions rebuilt the same way beside it."""
    by_saying = defaultdict(list)
    for v in V.values():
        by_saying[w.saying[v.chains[0]]].append(v.vid)
    rows = []
    for name, rid in authors(group).items():
        told, own, handed = told_from(w, V, rid), book_versions(w, V, rid), transmitters(name)
        for key, xs in sorted(told.items()):
            if key not in own:
                continue
            q, t = key
            mine = [i for b in sorted(own[key]) for i in own[key][b]]
            for scope in ("all", "without_transmitters"):
                use = [(i, s) for i, s in xs if scope == "all"
                       or not any(m in handed for c in V[i].chains for m in w.rawis[c][:w.rawis[c].index(rid)])]
                if not use:
                    continue
                n = Counter(s for _, s in use)
                got = rebuild([V[i].words for i, _ in use], [1 / n[s] for _, s in use])
                one = [nearest(V, mine, V[i].words) for i, _ in use]
                band = [w.band(w.rawis[c][:w.rawis[c].index(rid)]) for i, _ in use for c in V[i].chains[:1]]
                rows.append({"author": name, "saying": q, "teacher": t, "scope": scope, "students": len(n),
                             "versions": len(use), "words": len(V[mine[0]].words), "likeness": nearest(V, mine, got),
                             "in_order": max(in_order(V[i].words, got) for i in mine),
                             "single": float(np.mean(one)), "best_single": max(one),
                             "band": band[0] if len(set(band)) == 1 else "mixed"})
            others = [i for i in by_saying[q] if all(rid not in w.rawis[c] and t in w.rawis[c][1:] for c in V[i].chains)]
            if others:
                n = Counter(w.rawis[V[i].chains[0]][w.rawis[V[i].chains[0]].index(t) - 1] for i in others)
                wt = [1 / n[w.rawis[V[i].chains[0]][w.rawis[V[i].chains[0]].index(t) - 1]] for i in others]
                got = rebuild([V[i].words for i in others], wt)
                rows.append({"author": name, "saying": q, "teacher": t, "scope": "fellow_pupils", "students": len(n),
                             "versions": len(others), "words": len(V[mine[0]].words),
                             "likeness": nearest(V, mine, got), "in_order": max(in_order(V[i].words, got) for i in mine),
                             "single": float(np.mean([nearest(V, mine, V[i].words) for i in others])),
                             "best_single": np.nan, "band": "mixed"})
    return pd.DataFrame(rows)


def pupils(w: World) -> dict[int, list[int]]:
    """Teacher -> the compilers whose own dated book has something straight from him, up to the last early year."""
    out, last = defaultdict(set), int(cfg()["fellow_books_to"])
    for s, b in w.book.items():
        c = w.compiler.get(b)
        r = w.rawis[s]
        if c is not None and w.year.get(b, 9999) <= last and c in r and r.index(c) + 1 < len(r):
            out[r[r.index(c) + 1]].add(c)
    return {t: sorted(x) for t, x in out.items() if len(x) > 1 and t not in NOBODY}


def separate_books(w: World, V: dict[int, Version]) -> pd.DataFrame:
    """Every pair of fellow pupils whose books both survive and both have a saying straight from their teacher, from
    the same companion: two men who did not need each other. One row per pair of versions."""
    P, nar = pupils(w), w.corpus.narrators
    by = defaultdict(lambda: defaultdict(list))
    last = int(cfg()["fellow_books_to"])
    for v in V.values():
        s = v.chains[0]
        b, r = w.book[s], w.rawis[s]
        c = w.compiler.get(b)
        if c is None or w.year.get(b, 9999) > last or c not in r or r.index(c) + 1 >= len(r) or len(v.chains) > 1:
            continue
        t = r[r.index(c) + 1]
        if t in P:
            by[(w.saying[s], t, r[-1])][c].append(v.vid)
    rows = []
    for (q, t, comp), men in sorted(by.items()):
        for a, b in combinations(sorted(men), 2):
            gap = abs(int(nar.death[a]) - int(nar.death[b])) if nar.death[a] > 0 and nar.death[b] > 0 else None
            for i in men[a]:
                for j in men[b]:
                    rows.append((q, t, comp, a, b, i, j, gap, *compare(V[i].words, V[j].words)))
    return pd.DataFrame(rows, columns=["saying", "teacher", "companion", "a", "b", "version_a", "version_b", "gap",
                                       "likeness", "in_order", "contained", "words"])


def one_book(w: World, V: dict[int, Version], cap: int = 40) -> pd.DataFrame:
    """Pairs of later versions told from one author of the same saying from the same teacher, by two later compilers.
    `book`: both came through men who handed down his book, and the book has the saying: the same text, twice.
    `author`: two different students of his, whatever they had it from. Also his recensions against each other."""
    rows = []
    for name, rid in authors("whole").items():
        told, own, handed = told_from(w, V, rid), book_versions(w, V, rid), transmitters(name)

        def via(i):
            return any(m in handed for c in V[i].chains for m in w.rawis[c][:w.rawis[c].index(rid)])
        for key, xs in sorted(told.items()):
            ps = [(i, j, s, z) for (i, s), (j, z) in combinations(sorted(xs), 2)
                  if w.compiler.get(w.book[V[i].chains[0]], -1) != w.compiler.get(w.book[V[j].chains[0]], -2)]
            if len(ps) > cap:
                ps = [ps[k] for k in np.random.default_rng(7).choice(len(ps), cap, replace=False)]
            for i, j, s, z in ps:
                a, b = V[i].words, V[j].words
                kind = "book" if key in own and via(i) and via(j) else "author" if s != z else "student"
                rows.append((name, *key, kind, s == z, key in own, i, j, *compare(a, b)))
        for key, bs in sorted(own.items()):
            for x, y in combinations(sorted(bs), 2):
                i, j = bs[x][0], bs[y][0]
                rows.append((name, *key, "recension", False, True, i, j, *compare(V[i].words, V[j].words)))
    return pd.DataFrame(rows, columns=["author", "saying", "teacher", "kind", "same_student", "in_book", "version_a",
                                       "version_b", "likeness", "in_order", "contained", "words"])


# ---------------------------------------------------------------- results

def even(d: pd.DataFrame, by=("saying", "teacher")) -> np.ndarray:
    """Each saying weighs one, however many pairs it gives."""
    return 1 / d.groupby(list(by))["likeness"].transform("size").to_numpy(float)


def quantile(x, w, q) -> float:
    i = np.argsort(x, kind="stable")
    x, w = np.asarray(x)[i], np.asarray(w)[i]
    return round(float(x[min(np.searchsorted(np.cumsum(w), q * w.sum()), len(x) - 1)]), 4)


def median_ci(d: pd.DataFrame, col: str = "likeness", draws: int = 500) -> dict:
    if not len(d):
        return {"n": 0, "median": None, "low": None, "high": None}
    g = d.groupby("saying")[col].mean().to_numpy()
    rng = np.random.default_rng(3)
    r = np.median(g[rng.integers(0, len(g), (draws, len(g)))], axis=1)
    return {"n": len(g), "median": round(float(np.median(g)), 4), "low": round(float(np.quantile(r, .025)), 4),
            "high": round(float(np.quantile(r, .975)), 4)}


def median_gap(x: pd.DataFrame, y: pd.DataFrame, draws: int = 500) -> dict:
    """median(x) - median(y), one figure per saying."""
    if not len(x) or not len(y):
        return {"value": None, "low": None, "high": None}
    a, b = (d.groupby("saying")["likeness"].mean().to_numpy() for d in (x, y))
    rng = np.random.default_rng(4)
    r = np.median(a[rng.integers(0, len(a), (draws, len(a)))], axis=1) \
        - np.median(b[rng.integers(0, len(b), (draws, len(b)))], axis=1)
    return {"value": round(float(np.median(a) - np.median(b)), 4), "low": round(float(np.quantile(r, .025)), 4),
            "high": round(float(np.quantile(r, .975)), 4)}


def auc(far: pd.DataFrame, near: pd.DataFrame, draws: int = 300, col: str = "likeness") -> dict:
    """How often a pair from `far` differs more than a pair from `near`, ties halved. One figure per saying."""
    x, y = (1 - d.groupby("saying")[col].mean().to_numpy() for d in (far, near))
    if len(x) < 5 or len(y) < 5:
        return {"value": None, "low": None, "high": None}

    def f(a, b):
        b = np.sort(b)
        return float((np.searchsorted(b, a, "left") + np.searchsorted(b, a, "right")).mean() / 2 / len(b))
    rng = np.random.default_rng(5)
    r = [f(rng.choice(x, len(x)), rng.choice(y, len(y))) for _ in range(draws)]
    return {"value": round(f(x, y), 4), "low": round(float(np.quantile(r, .025)), 4),
            "high": round(float(np.quantile(r, .975)), 4), "n_far": len(x), "n_near": len(y)}


def curve(d: pd.DataFrame, near: pd.DataFrame) -> list[dict]:
    """For each amount of difference: the share of same-book pairs, and of separate pairs, that differ at least so
    much, and how much likelier such a difference is where the two men really heard it separately."""
    wd, wn = even(d), even(near)
    out = []
    for c in CUTS:
        a = float((wd * ((1 - d["likeness"]) >= c - 1e-9)).sum() / wd.sum())
        b = float((wn * ((1 - near["likeness"]) >= c - 1e-9)).sum() / wn.sum())
        out.append({"difference": c, "separate": round(a, 4), "same_book": round(b, 4),
                    "ratio": round(a / b, 3) if b else None})
    return out


def results(R: pd.DataFrame, one: pd.DataFrame, sep: pd.DataFrame) -> dict:
    out: dict = {"rebuilt": {}, "distance": {}}
    for scope, x in R.groupby("scope"):
        out["rebuilt"][scope] = {
            "all": median_ci(x), "in_order": median_ci(x, "in_order"), "single_version": median_ci(x, "single"),
            "by_students": {k: median_ci(x[x["students"].between(lo, hi)]) for k, lo, hi in
                            (("1", 1, 1), ("2", 2, 2), ("3+", 3, 999), ("3-4", 3, 4), ("5-9", 5, 9), ("10+", 10, 999))},
            "single_by_students": {k: median_ci(x[x["students"].between(lo, hi)], "single") for k, lo, hi in
                                   (("1", 1, 1), ("2", 2, 2), ("3+", 3, 999))},
            "one_student_by_band": {b: median_ci(x[x["students"].eq(1) & x["band"].eq(b)])
                                    for b in ("trusted", "saduq", "weak", "abandoned", "none")},
            "one_student_against_three": median_gap(x[x["students"].eq(1)], x[x["students"].ge(3)]),
            "near": {k: T.rate(x[x["students"].between(lo, hi)].assign(near=lambda z: z["likeness"].ge(0.85)), "near")
                     for k, lo, hi in (("1", 1, 1), ("2", 2, 2), ("3+", 3, 999))},
            "exact": {k: round(float((x[x["students"].between(lo, hi)]["likeness"] >= 0.95).mean()), 4)
                      for k, lo, hi in (("1", 1, 1), ("2", 2, 2), ("3+", 3, 999))},
            "authors": {a: median_ci(y) for a, y in x.groupby("author", sort=False)}}
    close = sep[sep["gap"].le(int(cfg()["fellow_pupil_years"]))]
    sets = {"same_book": one[one["kind"].eq("book")], "same_book_two_students":
            one[one["kind"].eq("book") & ~one["same_student"]], "two_students": one[~one["same_student"]
                                                                                    & one["kind"].ne("recension")],
            "recensions": one[one["kind"].eq("recension")], "separate_books": close, "separate_books_any_gap": sep}
    for k, d in sets.items():
        d = d.assign(difference=1 - d["likeness"])
        wt = even(d) if len(d) else []
        out["distance"][k] = {"pairs": len(d), "sayings": int(d["saying"].nunique()),
                              **({f"q{int(q * 100)}": quantile(d["difference"], wt, q) for q in (.25, .5, .75, .9, .95)}
                                 if len(d) else {})}
    near = sets["same_book"]
    out["told_apart"] = {"pooled": auc(close, near), "against_two_students": auc(close, sets["two_students"]),
                         "different_students_of_one_book": auc(close, sets["same_book_two_students"])}
    out["told_apart"]["word_order_counted"] = auc(close, near, col="in_order")
    out["told_apart"]["shortening_forgiven"] = auc(close, near, col="contained")
    both = set(close["saying"]) & set(near["saying"])
    out["told_apart"]["same_sayings"] = auc(close[close["saying"].isin(both)], near[near["saying"].isin(both)])
    out["told_apart"]["by_length"] = {k: auc(close[close["words"].between(lo, hi)], near[near["words"].between(lo, hi)])
                                      for k, lo, hi in (("up to 15 words", 0, 15), ("16-40", 16, 40), ("41+", 41, 9999))}
    out["curve"] = curve(close, near)
    out["curve_two_students"] = curve(close, sets["two_students"])
    return out
