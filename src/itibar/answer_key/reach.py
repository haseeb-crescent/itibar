"""Question 6: how far back does the key reach? Al-Zuhrī and Nāfiʿ left no book, but the books of their students
survive. Do those students have the same reports from them, in whose words, and by which roads?"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from functools import partial
from itertools import combinations

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import borrowing, stats as T
from itibar.answer_key.base import NOBODY, World, cfg, half_of
from itibar.answer_key.words import BODY, Version, auc, compare, even, likeness, median_ci, nearest, quantile

rate = partial(T.rate, edge=True)
# The students looked for. mamar, ibn_jurayj, either, both: in ʿAbd al-Razzāq's books. any_pupil, two_pupils: in any book
# up to 211. Without ʿAbd al-Razzāq: `other_early` is any student in a book up to 211, `other_books` is Maʿmar or Ibn
# Jurayj in a book of any age.
SCOPES = {"zuhri": ("either", "mamar", "ibn_jurayj", "both", "any_pupil", "two_pupils", "other_early", "other_books"),
          "nafi": ("any_pupil", "two_pupils", "other_early")}


def settings() -> dict:
    s = cfg()["reach"]
    return {**s, "asked": int(cfg()["authors"]["whole"][s["asked"]])}


def told_by(w: World, teacher: int, books, without=()) -> dict[int, tuple[int, ...]]:
    """Chain -> (the student next to this teacher, the man the teacher names or 0), in these books. `without`: leave out
    chains that pass through any of these men. A student who by his dates cannot have met the teacher is left out: a man is
    missing there, and he may be Mālik (Ibn Wahb, d. 197, "from Nāfiʿ")."""
    out, gone, met = {}, frozenset(without), {}
    for s, b in w.book.items():
        v = w.rawis[s]
        if b in books and teacher in v[1:] and not gone & set(v):
            i = v.index(teacher)
            p = v[i - 1]
            if p not in met:
                met[p] = p not in NOBODY and not w.impossible(teacher, p)
            if met[p]:
                out[s] = (p, v[i + 1] if i + 1 < len(v) else 0)
    return out


def early_books(w: World) -> frozenset[int]:
    s = settings()
    return frozenset(b for b, y in w.year.items() if y <= int(s["books_to"])) - w.author_index(s["asked"]).books


def shelf(w: World, told: dict[int, tuple[int, ...]]) -> tuple[dict, dict]:
    """saying -> student -> the men the teacher names there, and theme -> students."""
    q, g = defaultdict(lambda: defaultdict(set)), defaultdict(set)
    for s, (p, before) in told.items():
        q[w.saying[s]][p].add(before)
        g[w.group[s]].add(p)
    return q, g


def parallels(w: World) -> pd.DataFrame:
    """One row per teacher and saying of Mālik's book in this half. `his`: he has it from this teacher. `apart`: he has
    nothing on the theme from this teacher, so what the other students have from him there is the baseline."""
    st = settings()
    asked, ix = st["asked"], w.author_index(st["asked"])
    pupils, coll = {k: int(v) for k, v in st["pupils"].items()}, frozenset(st["collector_books"])
    early, every, two, rows = early_books(w), frozenset(w.book.values()) - ix.books, frozenset(pupils.values()), []
    anyone = {"zuhri": coll, "nafi": early}
    for name, t in st["teachers"].items():
        cq, cg = shelf(w, told_by(w, t, coll, (asked,)))
        eq, eg = shelf(w, told_by(w, t, early, (asked,)))
        oq, og = shelf(w, told_by(w, t, early - coll, (asked, st["collector"])))
        aq, ag = shelf(w, told_by(w, t, every - coll, (asked, st["collector"])))
        at_all_q = {w.saying[s] for s, b in w.book.items() if b in anyone[name] and asked not in w.rawis[s]}
        at_all_g = {w.group[s] for s, b in w.book.items() if b in anyone[name] and asked not in w.rawis[s]}
        named = defaultdict(set)
        for q, ss in ix.chains.items():
            for v in (w.rawis[s] for s in ss):
                i = v.index(asked) + 1
                if v[i] == t and i + 1 < len(v):
                    named[q].add(v[i + 1])
        for q, teachers in sorted(ix.teachers.items()):
            if not w.inside(q):
                continue
            g = w.group[ix.chains[q][0]]
            row = {"teacher": name, "saying": q, "theme": g, "his": t in teachers, "apart": t not in ix.themes[g],
                   "at_all_saying": q in at_all_q, "at_all_theme": g in at_all_g}
            for level, c, e, o, a in (("saying", *(set(x.get(q, ())) for x in (cq, eq, oq, aq))),
                                      ("theme", *(x.get(g, set()) for x in (cg, eg, og, ag)))):
                hit = {k: p in c for k, p in pupils.items()}
                row |= {f"{level}_{k}": x for k, x in hit.items()}
                row |= {f"{level}_either": any(hit.values()), f"{level}_both": all(hit.values()),
                        f"{level}_any_pupil": bool(e), f"{level}_two_pupils": len(e) > 1,
                        f"{level}_other_early": bool(o), f"{level}_other_books": bool(a & two)}
            for k, p in pupils.items():
                got, his = cq.get(q, {}).get(p, set()) - NOBODY - {0}, named[q] - NOBODY
                row[f"names_{k}"] = bool(got & his) if t in teachers and got and his else None
            row["named"] = sorted(named[q] - NOBODY)
            rows.append(row)
    return pd.DataFrame(rows)


def same_teacher(w: World) -> pd.DataFrame:
    """The other way to ask it of Mālik's other teachers: do Maʿmar or Ibn Jurayj have the saying from that same man?"""
    st = settings()
    ix, coll = w.author_index(st["asked"]), frozenset(st["collector_books"])
    pupils = frozenset(int(x) for x in st["pupils"].values())
    q, g = defaultdict(set), defaultdict(set)
    for s, b in w.book.items():
        v = w.rawis[s]
        if b in coll and st["asked"] not in v:
            for a, t in zip(v, v[1:]):
                if a in pupils:
                    q[w.saying[s]].add(t)
                    g[w.group[s]].add(t)
    return pd.DataFrame([(x, w.group[ix.chains[x][0]], t, t in q.get(x, ()), t in g.get(w.group[ix.chains[x][0]], ()))
                         for x, ts in sorted(ix.teachers.items()) if w.inside(x) for t in sorted(ts) if t not in NOBODY],
                        columns=["saying", "theme", "teacher", "by_saying", "by_theme"])


def sources(w: World) -> pd.DataFrame:
    """Whom al-Zuhrī names for each companion: one row per saying, companion and man, in Mālik's book (`malik`), in ʿAbd
    al-Razzāq's without Mālik (`collector`) and in every book. Added after half B (D287). Reports that name no companion are
    a group of their own, 0. Unnamed men and breaks are nobody's name."""
    st = settings()
    t, asked = st["teachers"]["zuhri"], st["asked"]
    his, coll = w.author_index(asked).books, frozenset(st["collector_books"])
    rows = set()
    for pool, books, without in (("malik", his, ()), ("collector", coll, (asked,)), ("any_book", frozenset(w.book.values()), ())):
        for s, (p, man) in told_by(w, t, books, without).items():
            if man and man not in NOBODY and w.inside(w.saying[s]) and (pool != "malik" or p == asked):
                last = w.rawis[s][-1]
                rows.add((pool, w.saying[s], 0 if last in NOBODY else last, man))
    return pd.DataFrame(sorted(rows), columns=["pool", "saying", "companion", "man"])


# ---------------------------------------------------------------- the words

def versions_from(w: World, V: dict[int, Version], teacher: int, books, without=(), single: bool = True) -> dict:
    """(saying, companion) -> student -> versions, for whole texts that stand for one chain. Not `single`: for several, when
    all of them come from that companion through the teacher and that student."""
    told = told_by(w, teacher, books, without)
    out = defaultdict(lambda: defaultdict(list))
    for v in V.values():
        if (len(v.chains) == 1 or not single) and all(s in told and told[s][1] for s in v.chains):
            got = {(w.saying[s], w.rawis[s][-1], told[s][0]) for s in v.chains}
            if len(got) == 1:
                q, companion, p = got.pop()
                out[(q, companion)][p].append(v.vid)
    return out


def wording(w: World, V: dict[int, Version]) -> pd.DataFrame:
    """Pairs of texts of one saying, from one teacher and one companion, by two of his students."""
    st = settings()
    asked, names = st["asked"], {int(v): k for k, v in st["pupils"].items()}
    mine, early, coll = w.author_index(asked).books, early_books(w), frozenset(st["collector_books"])
    rows = []
    for name, t in st["teachers"].items():
        his = versions_from(w, V, t, mine)
        kept = versions_from(w, V, t, coll if name == "zuhri" else early, (asked,))
        for key, men in sorted(kept.items()):
            use = {p: xs for p, xs in men.items() if name != "zuhri" or p in names}
            pairs = [(asked, p, i, j) for p, xs in sorted(use.items()) for i in his.get(key, {}).get(asked, ()) for j in xs]
            if name == "zuhri":
                pairs += [(a, b, i, j) for a, b in combinations(sorted(use), 2) for i in use[a] for j in use[b]]
            for a, b, i, j in pairs:
                kind = "nafi" if name == "nafi" else "between_the_two" if a != asked else names[b]
                rows.append((name, key[0], key[1], kind, a, b, i, j, *compare(V[i].words, V[j].words)))
    return pd.DataFrame(rows, columns=["of", "saying", "teacher", "kind", "a", "b", "version_a", "version_b", "likeness",
                                       "in_order", "contained", "words"])


# ---------------------------------------------------------------- Juynboll's answer: did ʿAbd al-Razzāq write them?

def elsewhere(w: World) -> pd.DataFrame:
    """One row per saying that ʿAbd al-Razzāq's books have from al-Zuhrī through Maʿmar or Ibn Jurayj, and that man: does
    it reach us from him through somebody else? `shared`: Mālik has the saying from al-Zuhrī. `apart`: he lacks even the
    theme."""
    st = settings()
    t, col, coll = st["teachers"]["zuhri"], st["collector"], frozenset(st["collector_books"])
    ix, two = w.author_index(st["asked"]), frozenset(int(x) for x in st["pupils"].values())
    names = {int(v): k for k, v in st["pupils"].items()}
    by, last = defaultdict(list), int(st["books_to"])
    for s, (p, _) in told_by(w, t, frozenset(w.book.values()) - coll).items():
        if p in two and col not in w.rawis[s] and w.inside(w.saying[s]):
            by[(w.saying[s], p)].append(s)
    rows = []
    kept = {(w.saying[s], p) for s, (p, _) in told_by(w, t, coll).items() if p in two and w.inside(w.saying[s])}
    for q, p in sorted(kept):
        g, got = w.group[w.by_saying[q][0]], by.get((q, p), ())
        below = {s: w.rawis[s][:w.rawis[s].index(p)] for s in got}
        rows.append((q, g, names[p], t in ix.teachers.get(q, ()), t not in ix.themes.get(g, ()), bool(got),
                     any(w.year.get(w.book[s], 9999) <= last for s in got),
                     len({b[-1] if b else -w.book[s] for s, b in below.items()} - NOBODY),
                     any(w.band(b[1:] if b and b[0] == w.compiler.get(w.book[s]) else b) in ("trusted", "none")
                         for s, b in below.items())))
    return pd.DataFrame(rows, columns=["saying", "theme", "pupil", "shared", "apart", "elsewhere", "by_211", "others",
                                       "trusted"])


def leaning(w: World, V: dict[int, Version]) -> pd.DataFrame:
    """Where a saying reaches us from Maʿmar or Ibn Jurayj both through ʿAbd al-Razzāq and through others: whose text is
    nearer to Mālik's?"""
    st = settings()
    t, col, coll = st["teachers"]["zuhri"], st["collector"], frozenset(st["collector_books"])
    asked, names = st["asked"], {int(v): k for k, v in st["pupils"].items()}
    his = versions_from(w, V, t, w.author_index(asked).books)
    kept = versions_from(w, V, t, coll, (asked,), single=False)
    rest = versions_from(w, V, t, frozenset(w.book.values()) - coll, (asked, col), single=False)
    rows = []
    for key in sorted(set(his) & set(kept)):
        mine = his[key].get(asked, [])
        for p in sorted(set(kept[key]) & set(names)):
            other = rest.get(key, {}).get(p)
            if mine and other:
                a, b = (float(np.mean([nearest(V, mine, V[i].words) for i in xs])) for xs in (kept[key][p], other))
                rows.append((key[0], names[p], a, b, a - b, len(kept[key][p]), len(other)))
    return pd.DataFrame(rows, columns=["saying", "pupil", "collector", "others", "nearer", "collector_versions",
                                       "other_versions"])


def readings(w: World, workers: int = 2) -> pd.DataFrame:
    """The borrowing measure (part 1, question 4), asked of the other students' versions: do they read as if they had been
    taken from Mālik? `kept`: the text stands in ʿAbd al-Razzāq's books, or for Nāfiʿ in a book up to 211."""
    st = settings()
    early, coll = early_books(w), frozenset(st["collector_books"])
    want = {"zuhri": (frozenset(int(x) for x in st["pupils"].values()), coll), "nafi": (None, early)}
    jobs = [(q, st["asked"], t, name, want[name][0]) for name, t in st["teachers"].items()
            for q, ts in sorted(w.author_index(st["asked"]).teachers.items()) if w.inside(q) and t in ts]
    d = borrowing.routes(w, jobs, workers)
    books = dict(w.con.execute("SELECT version_id, book_id FROM read_parquet(?)",
                               [str(paths.OUT_DIR / "texts.parquet")]).fetchall()) if len(d) else {}
    d["kept"] = [books[v] in want[n][1] for v, n in zip(d["version_id"], d["of"])]
    d["through_collector"] = [st["collector"] in p for p in d["path"]]
    # a gap in the chain has a negative number here
    met = {(t, p): p > 0 and not w.impossible(int(st["teachers"][t]), int(p)) for t, p in set(zip(d["of"], d["pupil"]))}
    return d[[met[k] for k in zip(d["of"], d["pupil"])]].drop(columns="path").reset_index(drop=True)


# ---------------------------------------------------------------- Motzki's count

def by_word(w: World, fixture: bool = False) -> pd.DataFrame:
    """His count on his own ground: every report of Yaḥyā's edition, sayings of companions and later men included. Our
    grouping covers only reports about the Prophet, so parallels are found by the rarer words two texts share."""
    st = settings()
    book, against = int(st["motzki"]["book"]), [int(b) for b in st["motzki"]["against"]]
    t, two = st["teachers"]["zuhri"], frozenset(int(x) for x in st["pupils"].values())
    extra, chains = paths.OUT_DIR / "versions_extra.parquet", paths.OUT_DIR / "chains_extra.parquet"
    cols = ["hadith_id", "about", "his", "saying", "alike", "found"]
    if not (extra.exists() and chains.exists()):
        if fixture:
            return pd.DataFrame(columns=cols)
        raise FileNotFoundError(extra)
    ids = [book, *against]
    rows = w.con.execute(f"""
        SELECT hadith_id, book_id, type_no, chains, tok_cmp, tok_seg FROM read_parquet(?)
        WHERE kind = 'full' AND book_id IN ({','.join(map(str, ids))})
        UNION ALL SELECT hadith_id, book_id, type_no, chains, tok_cmp, tok_seg FROM read_parquet(?)
        WHERE kind = 'full' AND type_no NOT IN (0, 1) AND book_id IN ({','.join(map(str, ids))}) ORDER BY 1, 5
        """, [str(paths.OUT_DIR / "texts.parquet"), str(extra)]).fetchall()
    men = {int(s): tuple(-1 if x is None else int(x) for x in v) for s, v in w.con.execute(
        f"SELECT sanad_id, rawis FROM read_parquet(?) WHERE book_id IN ({','.join(map(str, ids))})",
        [str(chains)]).fetchall()}
    texts = []
    for hid, b, kind, ch, tok, seg in rows:
        words = tuple(x for x, s in zip(tok, seg) if s in BODY and x)
        if len(words) >= int(cfg()["min_words"]):
            v = [w.rawis.get(int(c)) or men.get(int(c)) or () for c in ch or ()]
            texts.append((int(hid), int(b), int(kind), [x for x in v if t in x], words))
    df = Counter(x for *_, words in texts for x in set(words))
    rare = {x: math.log(len(texts) / n) for x, n in df.items()}

    def bag(words):
        c = Counter(words)
        return c, sum(rare[x] * n for x, n in c.items())
    pool = [bag(words) for _, b, _, vs, words in texts
            if b in against and any(v.index(t) and v[v.index(t) - 1] in two for v in vs)]
    holds = defaultdict(list)
    for i, (c, _) in enumerate(pool):
        for x in c:
            holds[x].append(i)
    got: dict[int, list] = {}
    for hid, b, kind, vs, words in texts:
        from_him = any(v.index(t) + 1 < len(v) for v in vs)
        # al-Zuhrī's own opinions are not reports he passes on
        if b != book or half_of(f"report:{hid}") != w.half and w.half is not None or vs and not from_him:
            continue
        c, a = bag(words)
        shared = Counter()
        for x, n in c.items():
            for i in holds.get(x, ()):
                shared[i] += rare[x] * min(n, pool[i][0][x])
        best = max((2 * z / (a + pool[i][1]) for i, z in shared.items() if a + pool[i][1]), default=0.0)
        old = got.get(hid)
        if old is None or best > old[2]:
            got[hid] = ["prophet" if kind in (0, 1) else "others", from_him, best]
    cut = float(st["motzki"]["alike"])
    return pd.DataFrame([(h, k, z, f"report:{h}", round(a, 4), a >= cut) for h, (k, z, a) in sorted(got.items())],
                        columns=cols)


def by_report(w: World) -> pd.DataFrame:
    """The same count by our own grouping: each report about the Prophet that Yaḥyā's edition has from al-Zuhrī."""
    st = settings()
    book, t = int(st["motzki"]["book"]), st["teachers"]["zuhri"]
    two = frozenset(int(x) for x in st["pupils"].values())
    told = [s for s, x in told_by(w, t, frozenset(st["collector_books"]), (st["asked"],)).items() if x[0] in two]
    q, g = {w.saying[s] for s in told}, {w.group[s] for s in told}
    rows = {}
    for s, b in sorted(w.book.items()):
        v = w.rawis[s]
        if b == book and st["asked"] in v and t in v and v.index(t) == v.index(st["asked"]) + 1 and w.inside(w.saying[s]):
            rows.setdefault(w.hadith[s], (w.hadith[s], w.saying[s], w.saying[s] in q, w.group[s] in g))
    return pd.DataFrame(list(rows.values()), columns=["hadith_id", "saying", "by_saying", "by_theme"])


# ---------------------------------------------------------------- results

FRAMES = ("parallels", "same_teacher", "sources", "shared_words", "elsewhere", "leaning", "readings", "by_word", "by_report")


def frames(w: World, V: dict[int, Version], workers: int = 2, fixture: bool = False) -> dict[str, pd.DataFrame]:
    return {"parallels": parallels(w), "same_teacher": same_teacher(w), "sources": sources(w),
            "shared_words": wording(w, V), "elsewhere": elsewhere(w), "leaning": leaning(w, V), "readings": readings(w, workers),
            "by_word": by_word(w, fixture), "by_report": by_report(w)}


def middle(x: pd.DataFrame, col: str, draws: int = 1000) -> dict:
    """The mean of a figure over sayings, each weighing one, with its 95% interval."""
    if not len(x):
        return {"n": 0, "value": None, "low": None, "high": None}
    g = x.groupby("saying")[col].mean().to_numpy()
    r = g[np.random.default_rng(6).integers(0, len(g), (draws, len(g)))].mean(axis=1)
    return {"n": len(g), "value": round(float(g.mean()), 4), "low": round(float(np.quantile(r, .025)), 4),
            "high": round(float(np.quantile(r, .975)), 4)}


def _overlap(d: pd.DataFrame, scopes) -> dict:
    his, apart = d[d["his"]], d[d["apart"]]
    out = {"sayings": len(his), "themes": int(his["theme"].nunique()), "baseline_sayings": len(apart),
           "baseline_themes": int(apart["theme"].nunique())}
    flags = [c for c in d if c.startswith(("saying_", "theme_", "at_all_"))]
    themes = [x.groupby("theme")[flags].max().reset_index() for x in (his, apart)]
    for scope in scopes:
        out[scope] = {"saying": {"his": rate(his, f"saying_{scope}"), "baseline": rate(apart, f"saying_{scope}"),
                                 "above": T.difference(his, apart, f"saying_{scope}")},
                      "theme": {"his": rate(themes[0], f"theme_{scope}", by="theme"),
                                "baseline": rate(themes[1], f"theme_{scope}", by="theme"),
                                "above": T.difference(*themes, f"theme_{scope}", by="theme")}}
    out["at_all"] = {"saying": {"his": rate(his, "at_all_saying"), "baseline": rate(apart, "at_all_saying")},
                     "theme": {"his": rate(themes[0], "at_all_theme", by="theme"),
                               "baseline": rate(themes[1], "at_all_theme", by="theme")}}
    main = scopes[0]
    held = [x[x["at_all_saying"]] for x in (his, apart)]
    out["where_the_books_have_it"] = {k: rate(x, f"saying_{main}") for k, x in zip(("his", "baseline"), held)}
    return out


def by_companion(x: pd.DataFrame, s: pd.DataFrame, pool: str) -> pd.DataFrame:
    """What would two men agree on who each made the report up? The companion nearly settles whom al-Zuhrī would be made to
    quote. So `chance` is how often his other sayings from the same companion, in this pool, name a man that Mālik names
    here. A saying is never set against itself, and one without another to compare has no chance figure. `open`: al-Zuhrī
    has three or more men for that companion, and none of them in half of the sayings."""
    mine, held = defaultdict(lambda: defaultdict(set)), defaultdict(lambda: defaultdict(set))
    for p, q, c, man in s.itertuples(index=False):
        if p == "malik":
            mine[q][c].add(man)
        if p == pool:
            held[c][q].add(man)
    wide = {}
    for c, z in held.items():
        n = Counter(m for men in z.values() for m in men)
        wide[c] = len(n) >= 3 and max(n.values()) < len(z) / 2
    chance = {}
    for q in set(x["saying"]):
        each = [np.mean([bool(men & z) for r, z in held[c].items() if r != q]) for c, men in mine[q].items()
                if set(held.get(c, ())) - {q}]
        chance[q] = float(np.mean(each)) if each else None
    d = x.assign(chance=x["saying"].map(chance).astype(float))
    d["open"] = [bool(mine[q]) and all(wide.get(c, False) for c in mine[q]) for q in d["saying"]]
    d["companion_named"] = [0 not in mine[q] for q in d["saying"]]
    d["above"] = d["same"] - d["chance"]
    return d.dropna(subset=["chance"])


def _informants(d: pd.DataFrame, s: pd.DataFrame) -> dict:
    """Where a student shares the saying: does he name the same man before the teacher? And how often would he by chance,
    given the companion (`by_companion`)?"""
    x = d[d["teacher"].eq("zuhri") & d["his"]]
    long = pd.concat([x[["saying", f"names_{k}"]].rename(columns={f"names_{k}": "same"}).assign(pupil=k)
                      for k in ("mamar", "ibn_jurayj")]).dropna(subset=["same"])
    long["same"] = long["same"].astype(bool)
    out = {"all": rate(long, "same"), **{k: rate(y, "same") for k, y in long.groupby("pupil")}, "by_companion": {}}
    for pool in ("malik", "collector", "any_book"):
        z = by_companion(long, s, pool)
        out["by_companion"][pool] = {
            k: {c: rate(y, c) for c in ("same", "chance", "above")}
            for k, y in (("all", z), ("open", z[z["open"]]), ("open_and_named", z[z["open"] & z["companion_named"]]))}
    return out


def _distance(d: pd.DataFrame) -> dict:
    d = d.assign(difference=1 - d["likeness"])
    return {"pairs": len(d), "sayings": int(d["saying"].nunique()),
            **({f"q{int(100 * q)}": quantile(d["difference"], even(d), q) for q in (.25, .5, .75)} if len(d) else {})}


def results(f: dict[str, pd.DataFrame], one: pd.DataFrame, sep: pd.DataFrame, cut: float) -> dict:
    """`one`, `sep`: part 1's pairs of versions of one book, and of two fellow pupils' own books."""
    p = f["parallels"]
    out: dict = {k: _overlap(p[p["teacher"].eq(k)], SCOPES[k]) for k in SCOPES}
    s = f["same_teacher"]
    z = settings()["teachers"]["zuhri"]
    s = s[s["teacher"].ne(z)]
    out["same_other_teacher"] = {"saying": rate(s, "by_saying"), "theme": rate(s, "by_theme")}
    out["informant"] = _informants(p, f["sources"])
    x, near = f["shared_words"], one[one["kind"].eq("book")]
    close = sep[sep["gap"].le(int(cfg()["fellow_pupil_years"]))]
    with_malik = x[x["kind"].isin(["mamar", "ibn_jurayj"])]
    sets = {"with_malik": with_malik,
            **{k: x[x["kind"].eq(k)] for k in ("mamar", "ibn_jurayj", "between_the_two", "nafi")}}
    out["words"] = {"distance": {**{k: _distance(y) for k, y in sets.items()}, "one_book": _distance(near),
                                 "fellow_pupils": _distance(close)},
                    "against_one_book": {k: auc(y, near) for k, y in sets.items()},
                    "against_fellow_pupils": {k: auc(y, close) for k, y in sets.items()},
                    "shortening_forgiven": auc(with_malik, near, col="contained"),
                    "same_sayings": auc(with_malik[with_malik["saying"].isin(set(near["saying"]))],
                                        near[near["saying"].isin(set(with_malik["saying"]))])}
    e = f["elsewhere"]
    shared, apart = e[e["shared"]], e[e["apart"]]
    e2 = e.assign(two=e["others"].ge(2))
    out["elsewhere"] = {k: {"shared": rate(e2[e2["shared"]], c), "malik_lacks": rate(e2[e2["apart"]], c)}
                        for k, c in (("any_book", "elsewhere"), ("book_to_211", "by_211"), ("two_others", "two"),
                                     ("trusted_men", "trusted"))}
    out["elsewhere"]["above_what_malik_lacks"] = T.difference(shared, apart, "elsewhere")
    out["elsewhere"]["by_pupil"] = {k: rate(y, "elsewhere") for k, y in shared.groupby("pupil")}
    best = shared.groupby("saying")["elsewhere"].max().reset_index()
    out["elsewhere"]["by_saying"] = rate(best, "elsewhere")
    # added after half B (D286): a road that ʿAbd al-Razzāq has no part in, by the same men or by al-Zuhrī's other students
    z = p[p["teacher"].eq("zuhri") & p["his"] & p["saying_either"]]
    around = set(best.loc[best["elsewhere"].astype(bool), "saying"])
    z = z.assign(around=z["saying"].isin(around) | z["saying_other_early"].astype(bool))
    out["elsewhere"]["any_road_around_him"] = rate(z, "around")
    y = f["leaning"]
    out["leaning"] = {"nearer": middle(y, "nearer"), "collector": median_ci(y, "collector"), "others": median_ci(y, "others"),
                      "collector_is_nearer": middle(y.assign(z=(y["nearer"] > 0) + 0.5 * (y["nearer"] == 0)), "z")}
    r = f["readings"]
    r = r[r["D_hub"].notna()].assign(flagged=lambda k: k["D_hub"].ge(cut))
    rz, rn = r[r["of"].eq("zuhri")], r[r["of"].eq("nafi")]
    out["reads_like_malik"] = {
        "collector": rate(rz[rz["kept"]], "flagged"),
        "same_men_told_by_others": rate(rz[~rz["through_collector"] & ~rz["kept"]], "flagged"),
        "nafi_early_books": rate(rn[rn["kept"]], "flagged"), "nafi_later_books": rate(rn[~rn["kept"]], "flagged"),
        "by_versions": {k: rate(rz[rz["kept"] & rz["n_hub"].between(lo, hi)], "flagged")
                        for k, lo, hi in (("1-9", 1, 9), ("10+", 10, 10 ** 9))}}
    m, b = f["by_word"], f["by_report"]
    out["motzki"] = {"reports": len(b), "by_saying": rate(b, "by_saying"), "by_theme": rate(b, "by_theme"),
                     "by_word": {f"{k}_{n}": rate(m[m["about"].eq(k) & m["his"].eq(v)], "found")
                                 for k in ("prophet", "others") for n, v in (("his", True), ("baseline", False))}}
    return out
