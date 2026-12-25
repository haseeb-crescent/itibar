"""The disputes: Su, Özgür, Shoemaker, and the two other narratives in Motzki's volume (reports/cases/disputes_expectations.md;
DECISIONS D280-D283). Two rules are tested on the whole corpus: that pupils of one city share wording beyond what their
common teacher explains, and that each pupil keeps a wording of his own.

    python -m itibar.cases.disputes corpus     # the two corpus tests -> reports/cases/data/disputes_corpus.json
    python -m itibar.cases.disputes cases      # the counts for each dispute -> reports/cases/data/disputes_cases.json
    python -m itibar.cases.disputes report     # the reports, from the stored results and prose/trial/
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

import duckdb
import numpy as np
import pandas as pd

from itibar import load, paths
from itibar.cases import nafi_file as F
from itibar.cases.case import pct, render, table

WORKERS = 2
LATEST = 200                       # the teacher died by this year
REGIONS = {"الحجاز", "الشام", "العراق", "خراسان", "الجزيرة", "اليمن"}      # a region is no city
DEALS, SORT_DEALS = 200, 20        # how often cities, and lines, are dealt out again at random
MIN_LINES, CLEAN, STRAY = 3, 0.9, 0.1
DATA = F.DATA


# ---------------------------------------------------------------- the corpus, saying by saying

def cities(text: str | None) -> tuple[str, ...]:
    return tuple(x for x in (y.strip() for y in (text or "").split("،")) if x and x not in REGIONS)


class Saying:
    """One saying's versions as lines below each teacher. A version is (year, book, id, readings, chain read from the
    Companion down)."""

    def __init__(self, versions: list[tuple], vocab: dict[str, int]):
        self.v, self.vocab, self._w = versions, vocab, {}

    def weight(self, r: str) -> float:
        if r not in self._w:
            self._w[r] = 1 / (1 + np.log(max(self.vocab.get(w, 1) for w in r.split() if w not in F._SMALL)))
        return self._w[r]

    def like(self, a: frozenset, b: frozenset) -> float:
        both = sum(self.weight(r) for r in a & b)
        return both / (both + sum(self.weight(r) for r in a ^ b)) if a or b else 0.0

    def below(self) -> dict[int, dict[int, list[tuple]]]:
        """Teacher -> pupil -> the versions through both, oldest first, each with what lies below the pupil."""
        out: dict = defaultdict(lambda: defaultdict(list))
        for year, book, vid, f, down in self.v:
            for k in range(len(down) - 1):
                out[down[k]][down[k + 1]].append((year, book, vid, f, down[k + 1:]))
        for pupils in out.values():
            for x in pupils.values():
                x.sort(key=lambda t: t[:3])
        return out


def pair(S: Saying, a: list[tuple], b: list[tuple], skip: int = 0) -> float | None:
    """The likeness of the oldest two versions on two lines that stand in different books and whose chains, below the
    first `skip` men, share nobody."""
    for x in a[:6]:
        for y in b[:6]:
            if x[1] != y[1] and x[2] != y[2] and not set(x[4][skip:]) & set(y[4][skip:]):
                return S.like(x[3], y[3])
    return None


def city_cases(S: Saying, died: dict, home: dict, rng) -> list[dict]:
    out = []
    for teacher, pupils in S.below().items():
        if not (died.get(teacher) or 9999) <= LATEST:
            continue
        known = [p for p in pupils if home.get(p)][:40]
        if len(known) < 3:
            continue
        sims, same, idx = [], [], []
        for i, j in combinations(range(len(known)), 2):
            a, b = home[known[i]], home[known[j]]
            if a[0] != b[0] and set(a) & set(b):
                continue                                  # two men who share a second city: neither same nor different
            s = pair(S, pupils[known[i]], pupils[known[j]])
            if s is not None:
                sims.append(s)
                same.append(a[0] == b[0])
                idx.append((i, j))
        sims, same = np.array(sims), np.array(same, bool)
        if not same.any() or same.all():
            continue
        first = np.array([home[p][0] for p in known])
        ij = np.array(idx)
        null = []
        for _ in range(DEALS):
            f = rng.permutation(first)
            t = f[ij[:, 0]] == f[ij[:, 1]]
            if t.any() and not t.all():
                null.append(sims[t].mean() - sims[~t].mean())
        # the yardstick: two students of one pupil, against two students of different pupils
        one_more = []
        for p in known:
            kids = defaultdict(list)
            for x in pupils[p]:
                if len(x[4]) > 1:
                    kids[x[4][1]].append(x)
            one_more += [s for a, b in combinations(list(kids.values())[:12], 2) if (s := pair(S, a, b, skip=1)) is not None]
        out.append({"same": sims[same].mean(), "different": sims[~same].mean(), "pairs": len(sims),
                    "null": float(np.mean(null)) if null else None,
                    "one_more": float(np.mean(one_more)) if one_more else None, "city": first.tolist()})
    return out


def sort_cases(S: Saying, died: dict, rng) -> list[dict]:
    out = []
    for teacher, pupils in S.below().items():
        if not (died.get(teacher) or 9999) <= LATEST:
            continue
        lines, owner = [], []
        for p, x in pupils.items():
            seen = {}
            for y in x:
                seen.setdefault(y[4][1] if len(y[4]) > 1 else -y[1], y[3])
            lines += list(seen.values())
            owner += [p] * len(seen)
        owner = np.array(owner)
        size = Counter(owner.tolist())
        able = [p for p, n in size.items() if n >= MIN_LINES and len(owner) - n >= MIN_LINES]
        if not able:
            continue
        words = sorted(set().union(*lines))
        col = {w: k for k, w in enumerate(words)}
        X = np.zeros((len(lines), len(words)), np.float32)
        for i, f in enumerate(lines):
            X[i, [col[w] for w in f]] = 1
        total = X.sum(0)

        def clean(mask) -> bool:
            n = mask.sum()
            mine = X[mask].sum(0)
            return bool(((mine >= CLEAN * n) & (total - mine <= STRAY * (len(lines) - n))).any())

        for p in able:
            mask = owner == p
            dealt = np.mean([clean(rng.permutation(mask)) for _ in range(SORT_DEALS)])
            out.append({"teacher": teacher, "pupil": int(p), "lines": int(mask.sum()), "others": int((~mask).sum()),
                        "clean": clean(mask), "chance": float(dealt)})
    return out


def _part(k: int, of: int, limit: int | None = None) -> tuple[list[dict], list[dict]]:
    """One share of the corpus: every saying whose number falls to it."""
    con = duckdb.connect(config={"threads": 1})
    raw, out = paths.PARQUET_DIR, paths.OUT_DIR
    died = dict(con.sql(f"select id, death_year from '{raw}/rawis.parquet' where death_year is not null").fetchall())
    home = {i: c for i, x in con.sql(f"select id, iqama from '{raw}/rawis.parquet' where iqama is not null").fetchall()
            if (c := cities(x))}
    con.sql(f"""create temp table v as select t.version_id, t.book_id, u.cluster_id, t.cmp_text, t.chains from '{out}/texts.parquet' t
        join '{out}/units.parquet' u using (version_id) where t.kind = 'full' and length(t.cmp_text) > 15 and u.cluster_id is not null
        and hash(u.cluster_id) % {of} = {k}""")
    con.sql("create temp table keep as select cluster_id from v group by 1 having count(*) >= 6" +
            (f" order by cluster_id limit {limit}" if limit else ""))
    con.sql("create temp table w as select * from v where cluster_id in (select cluster_id from keep)")
    chains = dict(con.sql(f"""select sanad_id, list(rawi_id order by pos desc) from '{raw}/sanad_rawis.parquet'
        where sanad_id in (select unnest(chains) from w) group by 1""").fetchall())
    year = dict(con.sql(f"select sanad_id, any_value(first_written) from '{out}/network/chains.parquet' group by 1").fetchall())
    vocab = F.vocabulary(con)
    by = defaultdict(list)
    for vid, book, cid, text, sids in con.sql("select * from w order by cluster_id, version_id").fetchall():
        f = F.readings(F._COMMENT.sub("", text))
        for s in sids:
            down = chains.get(s)
            if down and len(down) > 1:
                y = year.get(s)
                by[cid].append((9999.0 if y is None else y, book, vid, f, tuple(down)))
    rng = np.random.default_rng(k)
    town, sort = [], []
    for cid, vs in by.items():
        S = Saying(vs, vocab)
        town += [{"saying": cid, **x} for x in city_cases(S, died, home, rng)]
        sort += [{"saying": cid, **x} for x in sort_cases(S, died, rng)]
    return town, sort


def by_saying(rows: list[dict], value) -> dict:
    """The mean over sayings of each saying's mean, and the 95% interval from drawing the sayings again."""
    d = defaultdict(list)
    for r in rows:
        if (v := value(r)) is not None:
            d[r["saying"]].append(v)
    x = np.array([np.mean(v) for v in d.values()])
    b = np.random.default_rng(0).choice(x, (2000, len(x))).mean(axis=1)
    return {"mean": round(float(x.mean()), 4), "low": round(float(np.quantile(b, .025)), 4),
            "high": round(float(np.quantile(b, .975)), 4), "sayings": len(x), "cases": int(sum(map(len, d.values())))}


def corpus(parts: int = 8) -> dict:
    with ProcessPoolExecutor(WORKERS) as pool:
        got = list(pool.map(_part, range(parts), [parts] * parts))
    town, sort = [x for t, _ in got for x in t], [x for _, s in got for x in s]
    diff = by_saying(town, lambda r: r["same"] - r["different"])
    yard = by_saying(town, lambda r: None if r["one_more"] is None else r["one_more"] - r["different"])
    return {"city": {"same": by_saying(town, lambda r: r["same"]), "different": by_saying(town, lambda r: r["different"]),
                     "difference": diff, "dealt": by_saying(town, lambda r: r["null"]), "yardstick": yard,
                     "share_of_yardstick": round(diff["mean"] / yard["mean"], 3)},
            "sort": {"clean": by_saying(sort, lambda r: float(r["clean"])), "chance": by_saying(sort, lambda r: r["chance"]),
                     "cases": len(sort), "clean_cases": sum(r["clean"] for r in sort),
                     "chance_cases": round(sum(r["chance"] for r in sort), 1)}}


# ---------------------------------------------------------------- the cases

ZUHRI, URWA, HISHAM, IBN_ISHAQ, ABU_ISHAQ, ANAS, UYAYNA, AMR = 7272, 5594, 8055, 6811, 6155, 720, 3443, 6123
SAB, SUHAYL = 3931, 3687
IRAQ = {"الكوفة", "البصرة", "بغداد", "واسط"}


def episode(study: str, slug: str) -> dict:
    """The boundary an encoding gives an episode, in the form `Texts.saying` reads."""
    c = next(c for c in F.encoding(study)["cases"] if c["slug"] == slug)
    return {"groups": {g: "|".join(f"(?:{x})" for x in c["patterns"]) for g in c["groups"]}}


def spread(T: F.Texts, corpus, d: pd.DataFrame, top: int) -> dict:
    """The pupils of `top` in these chains, and how many have two students, on four sets of books."""
    out = {}
    for b, name in (("his nine books", "nine"), ("books finished by 241", "y241"), ("all books", "all")):
        for basis, x in (("", d), ("_texts", d[d.own])):
            x = F.on(x, b)
            got = F.branching_pupils(T, corpus, x, b, (), None, top) if len(x) else {}
            out[name + basis] = {"chains": int(x.sanad_id.nunique()), "pupils": len(got),
                                 "two": sum(v["two"] for v in got.values()), "strict": sum(v["strict"] for v in got.values()),
                                 "who": sorted(T.names.get(p, str(p)) for p, v in got.items() if v["two"])}
    return out


def tally(d: pd.DataFrame, top: int, above: int | None = None) -> dict:
    """The same count read straight off the chains. The graph leaves out a chain that breaks off before a Companion, and
    al-Zuhrī and Ibn Isḥāq tell much of the biography that way."""
    out = {}
    for b, name in (("his nine books", "nine"), ("books finished by 241", "y241"), ("all books", "all")):
        by: dict = defaultdict(set)
        x = F.on(d, b)
        n = set()
        for ids, sid, book in zip(x.ids, x.sanad_id, x.book_id):
            if top not in ids[1:] or (above is not None and above not in ids[ids.index(top) + 1:]):
                continue
            k = ids.index(top)
            n.add(sid)
            by[ids[k - 1]] |= {ids[k - 2]} if k > 1 else set()
        out[name] = {"chains": len(n), "pupils": len(by), "two": sum(len(v) >= 2 for v in by.values()), "ids": sorted(
            (p for p, v in by.items() if len(v) >= 2), key=lambda p: -len(by[p]))}
    return out


def branches(d: pd.DataFrame, men: list[int]) -> pd.DataFrame:
    """The versions with a branch each: the first of `men` in the chain, else the man below the Companion."""
    return d.assign(pupil=[next((m for m in men if m in i), i[-2] if len(i) > 1 else None) for i in d.ids],
                    student=[-b for b in d.book_id])


def plain(vocab, W: F.Wording, source: int) -> dict[int, float]:
    """Line -> how like its oldest version is to the nearest version through `source`. "Own wording" leaves out what
    many lines share, so it is low for the rest by design. This has no such limit (D283)."""
    S = Saying([], vocab)
    lines = {int(p): list(x.sort_values(["written", "version_id"]).f) for p, x in W.d.groupby("pupil")}
    return {p: max(S.like(v[0], f) for f in lines[source]) for p, v in lines.items() if p != source}


def typical(vocab, a, b=None) -> float:
    """The middle likeness between two sets of versions, or inside one."""
    S = Saying([], vocab)
    pairs = [(x, y) for x in a for y in b] if b is not None else list(combinations(a, 2))
    return round(float(np.median([S.like(x, y) for x, y in pairs])), 2)


def su(corpus, vocab) -> dict:
    T = F.Texts([728, 419, 195])
    home = {i: c for i, x in T.con.sql("select id, iqama from rawis where iqama is not null").fetchall() if (c := cities(x))}
    out = {"dives": []}
    d = T.saying(episode("dives", "best3"), through=None)
    d = d[d.own]
    prefer = r"نفضل|نفاضل|نخير|خير|افضل|نعدل"
    lines: dict = {}
    for r in d.sort_values("written").itertuples():
        hub = next((m for m in (SUHAYL, F.NAFI, ZUHRI) if m in r.ids[1:]), r.ids[-2] if len(r.ids) > 2 else None)
        if hub is None or hub not in r.ids[1:]:
            continue
        man = r.ids[r.ids.index(hub) - 1]
        if home.get(man):
            lines.setdefault((hub, man), (home[man][0] in IRAQ, bool(re.search(prefer, r.txt))))
    out["best3"] = {"versions": int(d.version_id.nunique()),
                    "iraq": sum(i for i, _ in lines.values()), "iraq_best": sum(i and b for i, b in lines.values()),
                    "elsewhere": sum(not i for i, _ in lines.values()), "elsewhere_best": sum(b and not i for i, b in lines.values())}
    verbs = {}                         # who has both of the cousin's verbs, "we made nobody equal" and "we ranked nobody above"
    for m, x in branches(d, [15145, 8599, 6936, 4577, SUHAYL, F.NAFI, ZUHRI]).groupby("pupil"):
        verbs[int(m)] = bool((x.txt.str.contains("نفاضل") & x.txt.str.contains("نعدل")).any())
    out["best3"]["both_verbs"] = sorted(LATIN.get(m, str(m)) for m, v in verbs.items() if v)
    t = T.saying(episode("dives", "ten"), through=None)
    t = t[t.own]
    cases = [("best3", d, 15145, 6936), ("best3", d, 8599, 4577), ("ten", t, 3897, 8090), ("ten", t, 7877, 8090),
             ("ten", t, 5451, 8090), ("ten", t, 6845, 4348), ("ten", t, 1719, 8090), ("ten", t, SUHAYL, 8090)]
    key = {"best3": [15145, 8599, 6936, 4577, SUHAYL, F.NAFI, ZUHRI], "ten": [3897, 7877, 5451, 6845, 1719, SUHAYL, 8090, 4348, 2327, 3921]}
    for slug, x, man, source in cases:
        W = F.Wording(branches(x, key[slug]), vocab, None)
        if man not in W.profiles or source not in W.profiles:
            continue
        own = W.own(source, man)
        near = plain(vocab, W, source)
        mine = [set(i[i.index(man) + 1:]) for i in x.ids if man in i[:-1]]
        his = [set(i[i.index(source) + 1:]) for i in x.ids if source in i[:-1]]
        shared = set().union(*mine) & set().union(*his)
        y = W.versions(source)
        y = y[y.pupil.eq(man)].holds.dropna()
        out["dives"].append({"slug": slug, "man": man, "source": source, "versions": int(W.d.pupil.eq(man).sum()),
                             "own_readings": len(own), "holds": round(float(y.median()), 2) if len(y) else None,
                             "like": round(near[man], 2), "place": 1 + sum(v > near[man] for v in near.values()), "lines": len(near),
                             "nearer": sorted(T.names.get(p, str(p)) for p, v in near.items() if v > near[man])[:5],
                             "shared_above": sorted(T.names.get(p, str(p)) for p in shared)})
    return out


ANSWERS = {"of them": r"(?:هم|هو|اولادهم) منهم", "of their fathers": r"من اباءهم", "with their fathers": r"مع (?:اباءهم|الاباء)"}


def ozgur(vocab) -> tuple[dict, pd.DataFrame]:
    """Her 60 chains matched to ours one by one (labels/ilal/replication/p18_chains.csv), and what each version answers."""
    T = F.Texts([639, 557, 1194, 325])
    unit = dict(T.con.sql(f"""select version_id, cluster_id from read_parquet('{paths.OUT_DIR / "units.parquet"}')
        where group_id in (639, 557, 1194, 325)""").fetchall())
    d = T.saying({"groups": {639: "whole", 557: "whole", 1194: "whole", 325: "whole"}}, through=None)
    d["saying"] = d.version_id.map(unit)
    answer = d.txt.str.contains("|".join(ANSWERS.values()))
    d = d[(answer) & (d.ids.map(lambda i: SAB in i) | d.saying.eq("c639-1031800"))]
    name = d.ids.map(lambda i: [T.names.get(v) or "" for v in i])
    hers = pd.read_csv(F.R.DIR / "p18_chains.csv", dtype=str).fillna("")
    rows, used = [], set()
    for h in hers.itertuples():
        past = "past" in h.student_of_zuhri
        m = d[d.book_id.eq(int(h.book_id)) & d.ids.map(lambda i: (ZUHRI in i) != past)
              & name.map(lambda c: all(any(n.startswith(k) for n in c) for k in h.keys.split(";")))]
        if h.path == "direct":
            m = m[m.ids.map(len).eq(6)]
        if h.n == "27":                                   # one of two lines in the same book, without al-Ḥumaydī
            m = m[~name[m.index].map(lambda c: any(n.startswith("عبد الله بن الزبير") for n in c))]
        if h.student_of_zuhri.startswith("Ibn ʿUy"):      # his own hearing, not his report of ʿAmr
            m = m[~m.ids.map(lambda i: AMR in i)]
        r = m.iloc[0] if len(m) else None
        used |= set(m.sanad_id)
        rows.append({"n": int(h.n), "student_of_zuhri": h.student_of_zuhri, "book": h.book, "path": h.path,
                     "matches": len(m), "version": None if r is None else int(r.version_id),
                     "chain": None if r is None else int(r.sanad_id), "saying": None if r is None else r.saying,
                     "answer": None if r is None else " / ".join(k for k in ANSWERS if re.search(ANSWERS[k], r.txt)) or "no text of its own"})
    m = pd.DataFrame(rows)
    here = m[m.matches.gt(0)]
    by = {s: x.answer.value_counts().to_dict() for s, x in here.groupby("student_of_zuhri", sort=False)}
    ours = d.drop_duplicates("sanad_id")
    amr = here[here.student_of_zuhri.str.startswith("ʿAmr")]
    others = here[~here.student_of_zuhri.str.startswith("ʿAmr")]
    rest = ours[~ours.sanad_id.isin(used)]
    return {"hers": len(m), "matched": len(here), "one_to_one": bool(here.chain.is_unique), "missing": m[m.matches.eq(0)].n.tolist(),
            "in_largest": int(here.saying.eq("c639-1031800").sum()), "sayings": int(here.saying.nunique()),
            "ours": len(ours), "not_hers": len(rest),
            "zuhri": tally(d, ZUHRI), "amr": len(amr), "amr_fathers": int(amr.answer.eq("of their fathers").sum()),
            "others": len(others), "others_them": int(others.answer.str.contains("of them").sum()), "not_hers_her_books": int(rest.book_id.isin(set(hers.book_id.astype(int))).sum()), "answers": by}, m


# The committed phrase of each story finds al-Zuhrī's versions. It misses men who tell the story in other words: Hishām, and
# Ibn Isḥāq at Ḥudaybiya. So both men are counted twice, by the phrase, and by every text from ʿUrwa in the same groups
# (at Ḥudaybiya, those that name the place). The first count is too low and the second too high.
WIDE = {"iqra": "whole", "ifk": "whole", "hijra": "whole", "hud": "الحديبيه", "murder": "whole"}


def urwa() -> dict:
    out = {}
    for slug, wide in WIDE.items():
        e = episode("shoe", slug)
        T = F.Texts(e["groups"])
        d = T.saying(e, through=None)
        w = T.saying({"groups": {g: wide for g in e["groups"]}}, through=None)
        out[slug] = {"versions": int(d.version_id.nunique()), "urwa": tally(d, URWA),
                     "phrase": {"zuhri": tally(d, ZUHRI, URWA), "hisham": tally(d, HISHAM, URWA)},
                     "wide": {"zuhri": tally(w, ZUHRI, URWA), "hisham": tally(w, HISHAM, URWA)},
                     "zuhri_any": tally(d, ZUHRI), "abu_ishaq": tally(d, ABU_ISHAQ)}
    return out


RAID = {"ten men": r"عشره", "six men": r"سته", "ʿĀṣim b. Thābit": r"عاصم", "Khubayb": r"خبيب", "Zayd b. al-Dathina": r"الدثنه",
        "the hill or the well where they were caught": r"فدفد|الرجيع", "Liḥyān": r"لحيان", "the bees": r"الدبر", "the razor": r"موسي",
        "the grapes": r"عنب", "his last prayer": r"ركعتين", "the words of that prayer": r"احصهم", "the verses at his death": r"مصرع|شلو|اوصال"}


def raid(vocab) -> dict:
    e = episode("raid", "raji")
    T = F.Texts(e["groups"])
    d = T.saying(e, through=None)
    b = branches(d, [ZUHRI, IBN_ISHAQ])
    W = F.Wording(b, vocab, None)
    long = W.d[W.d.txt.str.split().map(len).ge(60)]
    out = {"versions": int(d.version_id.nunique()), "zuhri": tally(d, ZUHRI), "ibn_ishaq": tally(d, IBN_ISHAQ),
           "long": {k: int(long.pupil.eq(p).sum()) for k, p in (("zuhri", ZUHRI), ("ibn_ishaq", IBN_ISHAQ))},
           "details": {k: {n: int(long[long.pupil.eq(p)].txt.str.contains(x).sum()) for n, p in (("zuhri", ZUHRI), ("ibn_ishaq", IBN_ISHAQ))}
                       for k, x in RAID.items()}}
    for k, a, c in (("ishaq_holds_zuhri", ZUHRI, IBN_ISHAQ), ("zuhri_holds_ishaq", IBN_ISHAQ, ZUHRI)):
        own = W.own(a, c)
        v = [W.holds(f, own) for f in long[long.pupil.eq(c)].f]
        out[k] = {"own_readings": len(own), "versions": len(v), "hold": sum(x is not None and x >= F.CUT for x in v),
                  "median": round(float(np.median([x for x in v if x is not None])), 2) if any(x is not None for x in v) else None}
    his, theirs = (list(long[long.pupil.eq(p)].f) for p in (ZUHRI, IBN_ISHAQ))
    out["alike"] = {"between": typical(vocab, his, theirs), "zuhri": typical(vocab, his), "ibn_ishaq": typical(vocab, theirs)}
    out["one_text_for_both"] = sorted(int(v) for v in set(long.version_id[long.pupil.eq(ZUHRI)]) & set(long.version_id[long.pupil.eq(IBN_ISHAQ)]))
    out["others"] = int(d[~d.ids.map(lambda i: ZUHRI in i or IBN_ISHAQ in i)].version_id.nunique())
    return out


# the marks Anthony gives to one stream each (labels/ilal/replication/crime.yaml)
MARKS = {"herders, not farmers (Qatāda's)": "اهل ضرع|اهل ريف", "he did not cauterise them (Abū Qilāba's)": "يحسمهم"}


def urayna(corpus, vocab) -> dict:
    e = episode("crime", "urayna")
    T = F.Texts(e["groups"])
    d = T.saying(e, through=ANAS)
    W = F.Wording(d, vocab, None)
    f = F.first(T, corpus, d)
    nafi = pd.read_csv(DATA / "nafi_entries.csv", dtype={"key": str})
    nafi = nafi[~nafi.extra]
    s = spread(T, corpus, d, ANAS)
    S = Saying([(9999.0 if pd.isna(r.written) else r.written, r.book_id, r.version_id, F.readings(r.txt), tuple(r.ids[::-1]))
                for r in d[d.own].itertuples()], vocab)
    sort = [x for x in sort_cases(S, {ANAS: 93}, np.random.default_rng(0)) if x["teacher"] == ANAS]
    held = {p: W.pupils(p) for p in W.profiles}
    v = d[d.own].drop_duplicates(["version_id", "pupil"])
    marks = {k: {"qatada": int(v[v.pupil.eq(6458)].txt.str.contains(x).sum()), "abu_qilaba": int(v[v.pupil.eq(4820)].txt.str.contains(x).sum()),
                 "rest": int(v[~v.pupil.isin([6458, 4820])].txt.str.contains(x).sum())} for k, x in MARKS.items()}
    of = {"qatada": int(v.pupil.eq(6458).sum()), "abu_qilaba": int(v.pupil.eq(4820).sum()), "rest": int((~v.pupil.isin([6458, 4820])).sum())}
    by211 = sum((v["first_reliable"] or 9999) <= 211 for v in f.values())
    # Mālik is one of Nāfiʿ's pupils, and the Nāfiʿ table counts the others: he is added back for the comparison
    two = {n: nafi[f"two|{b}|chains"] + nafi[f"malik two|{b}|chains"].astype(int)
           for n, b in (("nine", "his nine books"), ("y241", "books finished by 241"), ("all", "all books"))}
    return {"versions": int(d.version_id.nunique()), "chains": int(d.sanad_id.nunique()), "pupils": int(d.pupil.nunique()),
            "spread": s, "marks": marks, "marks_of": of, "by_211": by211, "nafi_two": {k: float(v.median()) for k, v in two.items()},
            "nafi_two_fewer": {k: int(v.lt(s[k]["two"]).sum()) for k, v in two.items()},
            "sort": [{"pupil": T.names[x["pupil"]], "lines": x["lines"], "clean": x["clean"], "chance": x["chance"]} for x in sort],
            "own_wording": {T.names[p]: {"held": sum(v >= F.CUT for v in h.values()), "of": len(h)} for p, h in held.items()
                            if h and p in (4820, 6458) or T.names.get(p, "").startswith("حميد")}}


AISHA = 4049


def aisha(vocab) -> dict:
    """The routes to ʿĀʾisha around Hishām: how much of his own wording each holds. A route is named by the man below
    her, or by ʿUrwa's pupil when it runs through ʿUrwa."""
    e = episode("idlibi", "age")
    T = F.Texts(e["groups"])
    d = T.saying(e, through=AISHA)

    def route(i: list[int]) -> int | None:
        below = i[:i.index(AISHA)]
        if HISHAM in below:
            return HISHAM
        if below and below[-1] == URWA:
            return below[-2] if len(below) > 1 else URWA
        return below[-1] if below else None

    W = F.Wording(d.assign(pupil=[route(i) for i in d.ids], student=[-b for b in d.book_id]), vocab, None)
    own = W.own(HISHAM)
    rows = [{"pupil": int(p), "name": T.names.get(int(p)), "versions": len(x), "holds": round(float(x.holds.median()), 2)}
            for p, x in W.versions(HISHAM).dropna(subset=["holds"]).groupby("pupil")]
    his = list(W.d[W.d.pupil.eq(HISHAM)].f)
    around = {int(p): typical(vocab, list(x.f), his) for p, x in W.d[W.d.pupil.ne(HISHAM)].groupby("pupil")}
    return {"versions": int(d.version_id.nunique()), "own": sorted(own), "routes": rows, "readable": len(rows),
            "common": sum(v >= F.HELD for v in W.profiles[HISHAM].values()),
            "alike": {"his_versions": len(his), "his": typical(vocab, his), "around": sorted(around.values())},
            "hold": sum(r["holds"] >= F.CUT for r in rows), "hisham": tally(d, HISHAM), "around": tally(
                d[~d.ids.map(lambda i: HISHAM in i)], AISHA)}


def cases() -> dict:
    corpus = load.corpus()
    con = duckdb.connect(config={"threads": 1})
    vocab = F.vocabulary(con)
    oz, table = ozgur(vocab)
    table.to_csv(DATA / "ozgur_chains.csv", index=False)
    return {"su": su(corpus, vocab), "ozgur": oz, "urwa": urwa(), "raid": raid(vocab), "urayna": urayna(corpus, vocab), "aisha": aisha(vocab)}


# ---------------------------------------------------------------- the reports

LATIN = {15145: "al-Ḥasan b. Dīnār", 6936: "Abū Muʿāwiya", 8599: "Yūsuf b. al-Mājishūn", 4577: "ʿAbd al-ʿAzīz al-Mājishūn",
         3897: "Ṣāliḥ b. Mūsā al-Ṭalḥī", 8090: "Hilāl b. Yasāf", 7877: "Abū Maʿshar Najīḥ", 5451: "ʿUbayda b. Muʿattib",
         6845: "al-Kalbī", 4348: "ʿAbd al-Raḥmān b. Ḥumayd", 1719: "al-Naḍr al-Khazzāz", 3687: "Suhayl b. Abī Ṣāliḥ",
         7633: "Maʿmar", 8621: "Yūnus b. Yazīd", 6437: "Fulayḥ", 5627: "ʿAṭāʾ al-Khurāsānī", 6811: "Ibn Isḥāq",
         2484: "Abū Usāma", 2492: "Ḥammād b. Salama", 8606: "Yūnus b. Bukayr", 823: "Ibrāhīm b. Saʿd",
         796: "Ibrāhīm b. Ismāʿīl b. Mujammiʿ", 3443: "Ibn ʿUyayna", 7133: "his nephew Muḥammad b. ʿAbd Allāh", 1941: "Bakr b. Wāʾil",
         6123: "ʿAmr b. Dīnār"}
REPORTS = ("su_dives", "ozgur_night_raid", "shoemaker_urwa", "raid_and_urayna")


def dispute_tables(d: dict) -> dict[str, str]:
    md = {}
    md["dives"] = table(["Line around the common link", "Modelled on, by her account", "versions", "share of that man's own wording it holds",
                         "likeness to his nearest version", "its place among the other lines", "the earlier borrowing measure (D220)"],
                        [[LATIN[r["man"]], LATIN[r["source"]], r["versions"], "–" if r["holds"] is None else pct(r["holds"]),
                          f"{r['like']:.2f}", f"{r['place']} of {r['lines']}", {"looks_borrowed": "looks borrowed", "no_sign": "no sign"}[b]]
                         for r, b in zip(d["su"]["dives"], d["borrowed"], strict=True)])
    kinds = ["of them", "of them, and quotes the other", "of their fathers", "with their fathers"]
    said = {"of them": 0, "of them / of their fathers": 1, "of them / with their fathers": 1, "of their fathers": 2, "with their fathers": 3}
    rows = []
    for man, got in d["ozgur"]["answers"].items():
        n = [0] * 4
        for k, v in got.items():
            n[said[k]] += v
        rows.append([man, *(x or "" for x in n)])
    md["answers"] = table(["Student", *kinds], rows)
    cell = lambda x: f"{x['two']} of {x['pupils']}"
    title = {"iqra": "The beginning of revelation", "ifk": "The slander against ʿĀʾisha", "hijra": "The emigration to Medina",
             "hud": "Ḥudaybiya", "murder": "The killing of Abū Rāfiʿ"}
    basis = {"phrase": "the story's own phrase", "wide": "every text in the groups"}
    md["urwa"] = table(["Episode", "Counted by", "al-Zuhrī from ʿUrwa: books by 241", "nine books", "all books",
                        "Hishām from ʿUrwa: books by 241", "nine books", "all books"],
                       [[title[k], basis[w], *(cell(v[w][m][b]) for m in ("zuhri", "hisham") for b in ("y241", "nine", "all"))]
                        for k, v in d["urwa"].items() for w in basis])
    who = lambda x: ", ".join(LATIN.get(i, str(i)) for i in x["all"]["ids"]) or "nobody"
    md["urwa_men"] = "\n".join(f"- **{title[k]}.** al-Zuhrī: {who(v['wide']['zuhri'])}. Hishām: {who(v['wide']['hisham'])}."
                               for k, v in d["urwa"].items())
    r = d["raid"]
    md["raid"] = table(["Detail", f"al-Zuhrī ({r['long']['zuhri']} long versions)", f"Ibn Isḥāq ({r['long']['ibn_ishaq']})"],
                       [[k, v["zuhri"], v["ibn_ishaq"]] for k, v in r["details"].items()])
    u = d["urayna"]
    md["urayna"] = table(["Books", "pupils of Anas with two students", "Nāfiʿ's, middle of the 51", "traditions of the 51 with fewer"],
                         [[n, u["spread"][b]["two"], int(u["nafi_two"][b]), u["nafi_two_fewer"][b]]
                          for b, n in (("nine", "the nine books"), ("y241", "books finished by 241"), ("all", "all books"))])
    n = u["marks_of"]
    md["marks"] = table(["Mark", f"Qatāda ({n['qatada']} versions)", f"Abū Qilāba ({n['abu_qilaba']})", f"all others ({n['rest']})"],
                        [[k, v["qatada"], v["abu_qilaba"], v["rest"]] for k, v in u["marks"].items()])
    return md


def odds() -> dict:
    """The answer key's table (reports/answer_key/odds.csv), one entry per row, under names a template can use."""
    d = pd.read_csv(paths.REPORTS_DIR / "answer_key" / "odds.csv")
    return {r.id.replace(".", "_").replace("+", "plus").replace("-", "_"): {"rate": r.rate, "against": r.against, "ratio": r.ratio,
                                                                           "half_a": r.half_a, "half_b": r.half_b}
            for r in d.itertuples()}


def reports() -> dict[str, str]:
    """The reports from the stored results alone."""
    d = json.loads((DATA / "disputes_cases.json").read_text(encoding="utf-8"))
    d["corpus"] = json.loads((DATA / "disputes_corpus.json").read_text(encoding="utf-8"))
    d["odds"] = odds()
    d["borrow_innocent"] = pct(d["odds"]["borrow_flag"]["against"], 1)
    index = [json.loads(x) for x in (DATA / "catalogue.jsonl").read_text(encoding="utf-8").splitlines()]
    d["borrowed"] = [c["outcome"] for s in ("best3", "ten") for e in index if e["slug"] == s
                     for c in e["claims"] if c["kind"] == "borrowed"]        # in the encoding's order, as in `su`
    md = dispute_tables(d)
    c = d["corpus"]["sort"]
    d["n"] = {"clean": f"{c['clean_cases']:,}", "cases": f"{c['cases']:,}", "chance": f"{c['chance_cases']:.0f}",
              "sayings": f"{c['clean']['sayings']:,}", "city": f"{d['corpus']['city']['difference']['sayings']:,}"}
    return {n: render(d, md, (paths.ROOT / f"src/itibar/cases/prose/trial/{n}.md").read_text(encoding="utf-8")) for n in REPORTS}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", choices=["corpus", "cases", "report"])
    a = ap.parse_args()
    if a.what == "corpus":
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "disputes_corpus.json").write_text(json.dumps(corpus(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.what == "cases":
        (DATA / "disputes_cases.json").write_text(json.dumps(cases(), ensure_ascii=False, indent=1, default=lambda x: x.item()) + "\n", encoding="utf-8")
    for name, text in (reports() if a.what in ("cases", "report") else {}).items():
        (paths.REPORTS_DIR / "cases" / f"{name}.md").write_text(text, encoding="utf-8")
