"""The Nāfiʿ file: Juynboll's list of 1993 on trial (reports/cases/nafi_file.md; DECISIONS D276-D279, D283).

Juynboll says Mālik put these traditions into circulation, and that the lines of Nāfiʿ's other pupils are later
additions. Four questions are asked of every tradition he lists (labels/ilal/replication/nafi_list.yaml, matched to our data
in nafi_match.yaml): is his own condition met, does the answer survive even-handed treatment, who had it first, and whose
words are they. The wording measure was built on one tradition only, where Motzki had sorted eleven pupils by hand. It
cannot show copying (D283): `pretend` measures that, and `nafi_copies` has the comparison used in its place.

    python -m itibar.cases.nafi_file eleven    # the check on Motzki's eleven pupils
    python -m itibar.cases.nafi_file run       # the whole list -> reports/cases/data/nafi_*.{csv,json}
    python -m itibar.cases.nafi_file report    # the report, from the stored results and prose/trial/nafi_file.md
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import yaml

from itibar import common_link_rules as rules
from itibar import data, load, paths
from itibar import network as NW
from itibar.cases.case import pct, render, table
from itibar.ilal import replication as R
from itibar.structure import students
from itibar.text import normalize as N

NAFI, MALIK, IBN_UMAR = 7863, 6659, 4967
MUWATTA = (8, 25, 26, 27, 46)      # Yaḥyā, al-Shaybānī, Abū Muṣʿab, Ibn Wahb, and al-Jawharī's collection of its texts
AYYUB, LAYTH, UBAYD_ALLAH, MUSA = 746, 6641, 5421, 7756
THREADS = 2

HELD, RARE, CUT = 0.5, 0.25, 0.25  # a pupil holds a reading in half his versions; a reading is one man's own when the
#                                    others hold it at most a quarter of the time; the cut comes from the eleven pupils
MIN_OWN = 3                        # fewer readings of a man's own than this, and nothing can be said about him

# A compiler's own remark after the text. The second line was added after the first run on the list: al-Shaybānī's "Muḥammad
# said: we follow this" and al-Jawharī's notes on which recension has a text had been read as Mālik's wording.
_COMMENT = re.compile(r" (?:(?:قال|وقال|سءل|وسءل) (?:مالك|يحيي|محمد بن الحسن|ابو عيسي|ابو داود|ابو عبد الرحمن|الشافعي)\b"
                      r"|قال محمد\b|وليس (?:في|هذا|هو) (?:في|كل|عند)|هذا (?:في|عند) (?:كل |ال)?موطا|هذا في الموطا|وفي روايه|قال حبيب).*$")


def encoding(name: str) -> dict:
    return yaml.safe_load((R.DIR / f"{name}.yaml").read_text(encoding="utf-8"))


def entries() -> list[dict]:
    """The list with its match, in its own order; the three he adds from other Companions last."""
    lst, match = encoding("nafi_list"), encoding("nafi_match")["entries"]
    match = {str(k): v for k, v in match.items()}
    return [{**e, "key": str(e["mizzi"]), "extra": e in lst["extra"], **match[str(e["mizzi"])]}
            for e in lst["entries"] + lst["extra"]]


# ---------------------------------------------------------------- what is read

class Texts:
    """Every version of the listed groups, with its chains from the last narrator back to the Companion."""

    def __init__(self, groups):
        self.con = con = data.views()
        con.execute(f"SET threads={THREADS}")
        self.groups = sorted(groups)
        sel = "(" + ",".join(map(str, self.groups)) + ")"
        self.t = con.sql(f"""select version_id, book_id, group_id, kind, coalesce(cmp_text, '') as txt, ref_target,
            chains from read_parquet('{paths.OUT_DIR / "texts.parquet"}') where group_id in {sel}""").df()
        self.dates = dict(con.sql(f"""select sanad_id, any_value(first_written) from
            read_parquet('{paths.OUT_DIR / "network/chains.parquet"}') where group_id in {sel} group by 1""").fetchall())
        self.chains = {c.sanad_id: c for cs in load.chains_by_group(con, self.groups).values() for c in cs}
        self.names = dict(con.sql("select id, name from rawis").fetchall())
        self.died = dict(con.sql("select id, death_year from rawis where death_year is not null").fetchall())
        self.books = dict(con.sql("select id, name from books").fetchall())

    def saying(self, entry: dict, through: int | None = NAFI) -> pd.DataFrame:
        """The entry's versions, one row per version and chain. A version without its own text ("the same") is kept
        with `own` False: it counts as a chain and not as a text."""
        t = self.t[self.t.group_id.isin(entry["groups"])]
        keep = pd.Series(False, index=t.index)
        for g, p in entry["groups"].items():
            here = t.group_id.eq(g)
            keep |= here if p == "whole" else here & (t.txt.eq("") | t.txt.str.contains(p))
        if "not" in entry:
            keep &= ~t.txt.str.contains(entry["not"])
        rows = []
        for r in t[keep].itertuples():
            for sid in r.chains:
                c = self.chains.get(sid)
                if c is None:
                    continue
                ids = list(c.rawis)
                if through is not None and through not in ids[1:]:
                    continue
                k = ids.index(through) if through is not None else len(ids) - 1
                rows.append({"version_id": r.version_id, "book_id": r.book_id, "group_id": r.group_id, "sanad_id": sid,
                             "own": r.kind == "full" and len(r.txt.split()) >= 4, "txt": _COMMENT.sub("", r.txt),
                             "pupil": ids[k - 1] if k else None, "student": ids[k - 2] if k > 1 else -r.book_id,
                             "ids": ids, "companion": ids[-1], "written": self.dates.get(sid)})
        return pd.DataFrame(rows)


def vocabulary(con) -> dict[str, int]:
    """Stem -> the number of our reports it occurs in: how telling a word is (round 2's idea, D161, on words)."""
    p = paths.ROOT / "out" / "cases" / "vocabulary.parquet"
    if not p.exists():
        d = con.sql(f"""select w, count(distinct group_id) as n from (select group_id, unnest(tok_cmp) as w from
            read_parquet('{paths.OUT_DIR / "texts.parquet"}') where kind = 'full' and group_id is not null)
            group by 1""").df()
        d["stem"] = [N.stem(w)[1] for w in d.w]
        p.parent.mkdir(parents=True, exist_ok=True)
        d.groupby("stem", as_index=False).n.max().to_parquet(p, index=False)
    d = pd.read_parquet(p)
    return dict(zip(d.stem, d.n))


# ---------------------------------------------------------------- whose words

_NAMING = {w for x in N.normalize_text("الله رسول النبي نبي صلى وسلم قال قالت وقال فقال حدثنا سمعت").split() for w in (x, N.stem(x)[1])}
_SMALL = {w for x in N.FUNCTION_WORDS for w in (x, N.stem(x)[1])} - _NAMING


def readings(text: str) -> frozenset[str]:
    """The stems of a text's content words, and each small word joined to the content word beside it, so that «على
    الناس» and «من المسلمين» count as readings of their own. How a text names the Prophet, and "he said", are left out."""
    t = []
    for w in text.split():
        t.append(w if w in _SMALL or w in _NAMING else N.stem(w)[1])
    one = {w for w in t if w not in _SMALL and w not in _NAMING and len(w) > 1}
    two = {f"{a} {b}" for a, b in zip(t, t[1:])
           if (a in _SMALL) != (b in _SMALL) and a not in _NAMING and b not in _NAMING}
    return frozenset(one | two)


class Wording:
    """The wording of one saying, pupil by pupil. Each pupil counts once, and inside a pupil each of his students
    counts once, so a version repeated in many late books weighs no more than one in a single early book."""

    def __init__(self, d: pd.DataFrame, vocab: dict[str, int], centre: int | None = MALIK):
        self.vocab = vocab
        d = d[d.own & d.pupil.notna()].copy()
        with_him = set(d.version_id[d.pupil.eq(centre)])
        joint = d.pupil.ne(centre) & d.version_id.isin(with_him)      # one text given for Mālik and another together
        d = d[~joint].drop_duplicates(["version_id", "pupil"])
        d["f"] = d.txt.map(readings)
        self.d = d
        self.malik_book = d[d.pupil.eq(MALIK) & d.book_id.isin(MUWATTA)]
        self.profiles = {int(p): self.profile(x) for p, x in d.groupby("pupil")}
        if len(self.malik_book):
            self.profiles[MALIK] = self.profile(self.malik_book)

    def weight(self, r: str) -> float:
        return 1 / (1 + math.log(max(self.vocab.get(w, 1) for w in r.split() if w not in _SMALL)))

    @staticmethod
    def profile(x: pd.DataFrame) -> dict[str, float]:
        """Reading -> the share of a man's versions that hold it, each student one voice."""
        out: Counter = Counter()
        lines = x.groupby("student")
        for _, y in lines:
            for f in y.f:
                for r in f:
                    out[r] += 1 / len(y) / lines.ngroups
        return dict(out)

    def own(self, x: int, but: int | None = None) -> dict[str, float]:
        """The readings that are x's own: in at least half his versions, and in at most a quarter of the versions of
        Nāfiʿ's other pupils (`but`: the man under test, left out)."""
        rest = [p for q, p in self.profiles.items() if q not in (x, but)]
        if len(rest) < 2:
            return {}
        return {r: self.weight(r) for r, v in self.profiles[x].items()
                if v >= HELD and sum(p.get(r, 0) for p in rest) / len(rest) <= RARE}

    def holds(self, f: frozenset[str], own: dict[str, float]) -> float | None:
        """The weighted share of a man's own readings that a text holds."""
        return sum(w for r, w in own.items() if r in f) / sum(own.values()) if len(own) >= MIN_OWN else None

    def versions(self, x: int = MALIK) -> pd.DataFrame:
        """Every version through a pupil other than x, scored for x's own readings."""
        own = {p: self.own(x, p) for p in self.profiles}
        y = self.d[self.d.pupil.ne(x)] if x in self.profiles else self.d[:0]
        return y.assign(holds=[self.holds(f, own[int(p)]) for f, p in zip(y.f, y.pupil)])

    def pupils(self, x: int = MALIK) -> dict[int, float]:
        """Pupil -> how much of x's own wording his versions hold: the middle one of his students."""
        v = self.versions(x).dropna(subset=["holds"])
        return {int(p): float(y.groupby("student").holds.median().median()) for p, y in v.groupby("pupil")}

    def missing(self) -> dict[int, float]:
        """Pupil -> the weighted share of the wording that two or more of the others hold and he lacks. If all the
        others were modelled on one man, he should lack the least."""
        out = {}
        for x, mine in self.profiles.items():
            n = Counter(r for q, p in self.profiles.items() if q != x for r, v in p.items() if v >= HELD)
            shared = {r: self.weight(r) for r, k in n.items() if k >= 2}
            if len(shared) >= MIN_OWN:
                out[x] = sum(w * (1 - mine.get(r, 0)) for r, w in shared.items()) / sum(shared.values())
        return out

    def likeness(self, a: dict[str, float], b: dict[str, float]) -> float:
        keys = a.keys() | b.keys()
        top = sum(self.weight(r) * min(a.get(r, 0), b.get(r, 0)) for r in keys)
        return top / sum(self.weight(r) * max(a.get(r, 0), b.get(r, 0)) for r in keys)


def outside(W: Wording, others: pd.DataFrame) -> pd.DataFrame:
    """For each pupil: his likeness to the versions of Nāfiʿ's other pupils, and to the nearest other Companion."""
    o = others[others.own].drop_duplicates(["version_id", "companion"]).copy()
    o["f"] = o.txt.map(readings)
    comp = {int(c): W.profile(x.assign(student=x.book_id)) for c, x in o.groupby("companion") if x.version_id.nunique() >= 3}
    rows = []
    for p, mine in W.profiles.items():
        rest = [W.likeness(mine, q) for k, q in W.profiles.items() if k != p]
        far = max(((W.likeness(mine, q), c) for c, q in comp.items()), default=(0, None))
        rows.append({"pupil": p, "to_pupils": sum(rest) / len(rest) if rest else None, "to_companion": far[0],
                     "companion": far[1]})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- the check on Motzki's eleven

ELEVEN = {6659: "named", 7756: "named", 5421: "named", 746: "named", 6641: "named", 774: "named", 7057: "named",
          1490: "both", 6013: "secondary", 4968: "secondary", 4555: "wrong"}


def eleven() -> pd.DataFrame:
    e = next(x for x in entries() if x["key"] == "8321")
    T = Texts(e["groups"])
    d = T.saying(e)
    W = Wording(d, vocabulary(T.con))
    v = W.versions()
    every = T.saying({**e, "groups": {g: "صاع" for g in e["groups"]}}, through=None)
    away = every[every.ids.map(lambda i: NAFI not in i)]
    out = outside(W, away[away.companion.ne(IBN_UMAR)]).set_index("pupil")
    mid, miss = W.pupils(), W.missing()
    rows = [{"pupil": p, "name": T.names.get(p), "motzki": ELEVEN.get(p), "versions": int(W.d.pupil.eq(p).sum()),
             "holds": mid.get(p), "low": v.holds[v.pupil.eq(p)].min(), "high": v.holds[v.pupil.eq(p)].max(),
             "missing": miss.get(p), **out.loc[p].to_dict()} for p in W.profiles]
    return pd.DataFrame(rows), W, T, every


# ---------------------------------------------------------------- whose pupils branch

BOOKS = {"his nine books": None, "books finished by 241": 241, "books finished by 261": 261, "all books": 9999}
READINGS = ("two", "strict", "elsewhere")
OTHER_TRADITIONS = 3               # a man "known elsewhere" has two students in at least three other reports


def on(d: pd.DataFrame, books: str) -> pd.DataFrame:
    if BOOKS[books] is None:
        return d[d.book_id.isin(NW.book_set(rules.HIS_BOOKS))]
    return d[d.written.le(BOOKS[books])]


class Elsewhere:
    """In how many of our reports a man has two or more students (his own definition of a partial common link)."""

    def __init__(self):
        self.reports = {}
        for name, variant in (("his nine books", "juynboll_sources"), ("all books", "juynboll")):
            by = defaultdict(set)
            for g, vs in rules.partial_links(variant).items():
                for v in vs:
                    by[v].add(g)
            self.reports[name] = by

    def solid(self, man: str, books: str, groups) -> bool:
        by = self.reports["his nine books" if books == "his nine books" else "all books"]
        return len(by.get(man, set()) - set(groups)) >= OTHER_TRADITIONS


def branching_pupils(T: Texts, corpus, d: pd.DataFrame, books: str, groups, elsewhere: Elsewhere | None,
                     top: int = NAFI) -> dict[int, dict]:
    """Nāfiʿ's pupils (or those of `top`) on these books: how many students each has, and whether he counts under each reading.
    `two`: two students. `strict`: two students who have two themselves. `elsewhere`: two students who have two here or
    in at least three other traditions, which is the allowance Juynboll gives Mālik's pupils (1993, p. 236)."""
    chains = [T.chains[s] for s in d.sanad_id.unique()]
    if not chains:
        return {}
    g = NW.graph(int(d.group_id.iloc[0]), chains, corpus)
    st = students(g.B, g.on, g.sub)
    out = {}
    for w in sorted(st.get(f"r{top}", ())):
        mine = st.get(w, set())
        here = [x for x in mine if len(st.get(x, ())) >= 2]
        known = [x for x in mine if x in here or (elsewhere and elsewhere.solid(x, books, groups))]
        out[rules.ident(w)] = {"students": len(mine), "two": len(mine) >= 2, "strict": len(here) >= 2,
                               "elsewhere": len(known) >= 2}
    return out


# ---------------------------------------------------------------- who had it first

# The men Juynboll blames for each pupil's lines (1993, pp. 229-237), and for ʿUbayd Allāh all he names in any tradition.
BLAMED = {AYYUB: {2491}, LAYTH: {6460}, UBAYD_ALLAH: {3567, 7426, 5049, 9880, 927, 8271}}
RELIABLE = 9                       # the ordinal of ṣadūq, the lowest grade the critics accept


def first(T: Texts, corpus, d: pd.DataFrame) -> dict[int, dict]:
    """For each pupil but Mālik: the oldest book with his line, the oldest with a text of its own, whether a man other
    than those blamed carries it, and whether a line of accepted narrators exists."""
    out = {}
    for p, x in d[d.pupil.notna()].groupby("pupil"):
        blamed = BLAMED.get(int(p), set())
        free = x[[not blamed & set(i[1:] + i[:1]) for i in x.ids]] if blamed else x
        died = min((T.died[b] for b in blamed if b in T.died), default=None)
        ok = [NW.chain_passes(T.chains[s], corpus, RELIABLE) for s in x.sanad_id]
        texts = x[x.own]
        o = x.sort_values("written").iloc[0] if x.written.notna().any() else None
        out[int(p)] = {
            "chains": len(x), "books": int(x.book_id.nunique()),
            "first": None if o is None or pd.isna(o.written) else int(o.written),
            "first_book": None if o is None else int(o.book_id),
            "first_text": None if not texts.written.notna().any() else int(texts.written.min()),
            "reliable": any(ok), "first_reliable": x.written[ok].min() if any(ok) else None,
            "blamed": bool(blamed), "other_carrier": len(free) > 0 if blamed else None,
            "other_211": bool(free.written.le(211).any()) if blamed else None,
            "before_blamed": bool(free.written.lt(died).any()) if blamed and died else None}
    return out


# ---------------------------------------------------------------- one tradition, and the list

def pretend(d: pd.DataFrame) -> pd.DataFrame:
    """A world where everyone did copy Mālik: the later versions that come from him, each named student of his standing
    as a pupil of Nāfiʿ, beside Mālik's own book. What a measure says here is what it says of copying (D283)."""
    m = d[d.own & d.pupil.eq(MALIK)]
    book = m.book_id.isin(MUWATTA)
    late = m[~book & m.student.gt(0)]
    below = [i[i.index(MALIK) - 2] if i.index(MALIK) > 1 else -b for i, b in zip(late.ids, late.book_id)]
    return pd.concat([late.assign(pupil=late.student, student=below), m[book]])


def holding(W: Wording, x: int) -> list[bool]:
    """Does each of the others hold x's own wording? Mālik himself is not asked whether he holds another man's."""
    return [v >= CUT for q, v in W.pupils(x).items() if x == MALIK or q != MALIK] if x in W.profiles else []


def rank(values: dict[int, float], x: int) -> float | None:
    """Where x stands among the others: 0 lowest, 1 highest, ties halved."""
    if x not in values or len(values) < 4:
        return None
    rest = [v for k, v in values.items() if k != x]
    return sum((v < values[x]) + 0.5 * (v == values[x]) for v in rest) / len(rest)


def one(T: Texts, corpus, vocab, elsewhere: Elsewhere, e: dict) -> tuple[dict, list[dict]]:
    d = T.saying(e)
    row = {"key": e["key"], "label": e["label"], "muwatta": e["muwatta"], "extra": e["extra"],
           "versions": int(d.version_id.nunique()), "chains": int(d.sanad_id.nunique()),
           "pupils": int(d.pupil.nunique())}
    people: dict[int, dict] = defaultdict(dict)
    for b in BOOKS:
        for basis in ("chains", "texts"):
            x = on(d if basis == "chains" else d[d.own], b)
            got = branching_pupils(T, corpus, x, b, e["groups"], elsewhere)
            for r in READINGS:
                row[f"{r}|{b}|{basis}"] = sum(v[r] for p, v in got.items() if p != MALIK)
                row[f"malik {r}|{b}|{basis}"] = bool(got.get(MALIK, {}).get(r))
            if basis == "chains":
                for p, v in got.items():
                    if isinstance(p, int):
                        people[p][f"students|{b}"] = v["students"]
    for p, v in first(T, corpus, d).items():
        people[p].update(v)
    others = {p: v for p, v in people.items() if p != MALIK}
    row["others_by_211"] = sum((v.get("first") or 9999) <= 211 for v in others.values())
    row["others_by_211_reliable"] = sum((v.get("first_reliable") or 9999) <= 211 for v in others.values())
    # whose words
    W = Wording(d, vocab)
    row["with_text"] = len(W.profiles)
    row["own_readings"] = len(W.own(MALIK)) if MALIK in W.profiles else 0
    row["has_malik_book"] = len(W.malik_book) > 0
    held, miss = W.pupils(MALIK) if MALIK in W.profiles else {}, W.missing()
    row["scored"], row["hold_malik"] = len(held), sum(v >= CUT for v in held.values())
    # added after the run: readings that three or more other pupils share and no version through a man has at all
    for tag, x in (("malik", MALIK), ("ubayd_allah", UBAYD_ALLAH), ("ayyub", AYYUB)):
        ever = set().union(*W.d.f[W.d.pupil.eq(x)]) if x in W.profiles else None
        n = Counter(r for q, pr in W.profiles.items() if q != x for r, v in pr.items() if v >= HELD)
        row[f"against_{tag}"] = None if ever is None else sum(k >= 3 and r not in ever for r, k in n.items())
    row["malik_missing"], row["malik_rank"] = miss.get(MALIK), rank(miss, MALIK)
    for p, v in held.items():
        people[p]["holds"] = v
    for p, v in miss.items():
        people[p]["missing"], people[p]["missing_rank"] = v, rank(miss, p)
    # the same question asked of every other pupil in Mālik's place
    for p in W.profiles:
        if p == MALIK:
            continue
        h = {q: v for q, v in W.pupils(p).items() if q != MALIK}
        people[p]["own_scored"], people[p]["own_held"] = len(h), sum(v >= CUT for v in h.values())
    # controls: versions known to come through Mālik in later books, and versions that never touch Nāfiʿ
    own = W.own(MALIK) if MALIK in W.profiles else {}
    if len(own) >= MIN_OWN:
        m = d[d.pupil.eq(MALIK) & d.own & ~d.book_id.isin(MUWATTA)].drop_duplicates("version_id")
        h = [W.holds(readings(t), own) for t in m.txt]
        row["malik_line_scored"], row["malik_line_hold"] = len(h), sum(v >= CUT for v in h)
        z = T.saying(e, through=None)
        z = z[z.own & z.ids.map(lambda i: NAFI not in i)].drop_duplicates("version_id")
        z = z[~z.version_id.isin(d.version_id)]
        h = [W.holds(readings(t), own) for t in z.txt]
        row["away_scored"], row["away_hold"] = len(h), sum(v >= CUT for v in h)
    # what the same measures say where everyone did copy Mālik, and his book is known to be the source
    V = Wording(pretend(d), vocab)
    h, o = holding(V, MALIK), [x for p in V.profiles if p != MALIK for x in holding(V, p)]
    row["copied_scored"], row["copied_hold"] = len(h), sum(h)
    row["copied_own_scored"], row["copied_own_held"] = len(o), sum(o)
    row["book_rank"] = rank(V.missing(), MALIK)
    return row, [{"key": e["key"], "label": e["label"], "pupil": p, "name": T.names.get(p), **v} for p, v in people.items()]


def run(only: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    es = [e for e in entries() if not only or e["key"] in only]
    T = Texts({g for e in es for g in e["groups"]})
    corpus, vocab, elsewhere = load.corpus(), vocabulary(T.con), Elsewhere()
    rows, people = [], []
    for e in es:
        r, p = one(T, corpus, vocab, elsewhere, e)
        rows.append(r)
        people += p
    return pd.DataFrame(rows), pd.DataFrame(people)


# ---------------------------------------------------------------- the report

DATA = paths.REPORTS_DIR / "cases" / "data"
WELL_KNOWN = {UBAYD_ALLAH: "ʿUbayd Allāh b. ʿUmar", AYYUB: "Ayyūb al-Sakhtiyānī", LAYTH: "al-Layth b. Saʿd",
              2201: "Juwayriya b. Asmāʾ", MUSA: "Mūsā b. ʿUqba", 4968: "ʿAbd Allāh al-ʿUmarī"}


def mean_ci(x, seed: int = 0, draws: int = 4000) -> dict:
    """The mean over traditions, with the 95% interval from drawing traditions again."""
    x = pd.Series(x, dtype=float).dropna().to_numpy()
    b = np.random.default_rng(seed).choice(x, (draws, len(x))).mean(axis=1)
    lo, hi = np.quantile(b, [0.025, 0.975])
    return {"mean": round(float(x.mean()), 2), "low": round(float(lo), 2), "high": round(float(hi), 2), "n": len(x)}


def summary(rows: pd.DataFrame, people: pd.DataFrame) -> dict:
    m = rows[~rows.extra]
    q = people[people.key.isin(m.key)]
    others = q[q.pupil.ne(MALIK)]
    out = {"traditions": len(m), "versions": int(m.versions.sum()), "counts": {}}
    short = {"his nine books": "nine", "books finished by 241": "y241", "books finished by 261": "y261", "all books": "all"}
    for b, name in short.items():
        for basis in ("chains", "texts"):
            out["counts"][f"{name}_{basis}"] = {r: {
                "met": int(m[f"{r}|{b}|{basis}"].ge(2).sum()), "any": int(m[f"{r}|{b}|{basis}"].ge(1).sum()),
                "malik": int(m[f"malik {r}|{b}|{basis}"].sum())} for r in READINGS}
    lines = others[others["first"].notna()]
    out["first"] = {"lines": len(lines), "by_211": int(lines["first"].le(211).sum()),
                    "any_211": int(m.others_by_211.ge(1).sum()), "reliable_211": int(m.others_by_211_reliable.ge(1).sum()),
                    "two_reliable_211": int(m.others_by_211_reliable.ge(2).sum()),
                    "reliable_241": int(others[others.first_reliable.le(241)].key.nunique())}
    for tag, p in (("ayyub", AYYUB), ("layth", LAYTH), ("ubayd_allah", UBAYD_ALLAH)):
        z = others[others.pupil.eq(p) & others.chains.notna()]
        out["first"][tag] = {"traditions": len(z), "other_carrier": int(z.other_carrier.sum()),
                             "other_211": int(z.other_211.sum())}
    r = m[m.scored.gt(0)]
    o = others[others.own_scored.gt(0)].assign(share=lambda x: x.own_held / x.own_scored)
    each = o.groupby("key").share.mean()
    mine = r.set_index("key").pipe(lambda x: x.hold_malik / x.scored)
    out["words"] = {
        "readable": len(r), "held": int(r.hold_malik.sum()), "scored": int(r.scored.sum()),
        "not_held": int(r.scored.sum() - r.hold_malik.sum()), "share": float(r.hold_malik.sum() / r.scored.sum()),
        "half": int((r.hold_malik / r.scored).ge(0.5).sum()), "none": int(r.hold_malik.eq(0).sum()),
        "others_held": int(o.own_held.sum()), "others_scored": int(o.own_scored.sum()),
        "others_share": float(o.own_held.sum() / o.own_scored.sum()), "malik_each": mean_ci(mine), "others_each": mean_ci(each),
        "difference": mean_ci((mine - each).dropna()),
        "line_held": int(r.malik_line_hold.sum()), "line_scored": int(r.malik_line_scored.sum()),
        "line_share": float(r.malik_line_hold.sum() / r.malik_line_scored.sum()),
        "away_held": int(r.away_hold.sum()), "away_scored": int(r.away_scored.sum()),
        "away_share": float(r.away_hold.sum() / r.away_scored.sum()),
        "rank": mean_ci(m.malik_rank), "book_rank": mean_ci(m.book_rank)}
    z = m[m.copied_scored.gt(0)]
    out["copied"] = {"readable": len(z), "held": int(z.copied_hold.sum()), "scored": int(z.copied_scored.sum()),
                     "share": float(z.copied_hold.sum() / z.copied_scored.sum()), "half": int((z.copied_hold / z.copied_scored).ge(0.5).sum()),
                     "others_share": float(m.copied_own_held.sum() / m.copied_own_scored.sum())}
    b = "two|his nine books|chains"
    out["only_malik_nine"] = int((m[f"malik {b}"].astype(bool) & m[b].lt(2)).sum())
    out["words"]["unread"] = len(m) - len(r)
    out["men"] = {}
    for p, name in WELL_KNOWN.items():
        z, y = o[o.pupil.eq(p)], others[others.pupil.eq(p) & others.holds.notna()]
        out["men"][name] = {"own_share": float(z.own_held.sum() / z.own_scored.sum()), "rank": mean_ci(
            others[others.pupil.eq(p)].missing_rank), "holds_malik": int(y.holds.ge(CUT).sum()), "readable": len(y)}
    out["against"] = {t: {"traditions": int(m[f"against_{t}"].notna().sum()), "some": int(m[f"against_{t}"].ge(1).sum())}
                      for t in ("malik", "ubayd_allah", "ayyub")}
    return out


def tables(rows: pd.DataFrame, people: pd.DataFrame, s: dict, likeness: pd.DataFrame) -> dict[str, str]:
    c = s["counts"]
    label = {"nine": "his nine books", "y241": "books finished by 241", "y261": "books finished by 261", "all": "all books"}
    md = {"counts": table(["Books", "two others or more", "one other or more", "Mālik", "strict: two others", "strict: one other",
                           "strict: Mālik", "known elsewhere: two others", "known elsewhere: Mālik"],
                          [[v, *(c[f"{k}_chains"][a][b] for a, b in (("two", "met"), ("two", "any"), ("two", "malik"),
                            ("strict", "met"), ("strict", "any"), ("strict", "malik"), ("elsewhere", "met"), ("elsewhere", "malik")))]
                           for k, v in label.items()])}
    two = lambda x: f"{x:.2f}"
    k = s["check"]
    md["checks"] = table(["What is compared", "other pupils: versions", "typical likeness", "known copies: versions", "typical likeness",
                          "traditions where the pupils are further"],
                         [[x["what"], x["pupils"]["n"], two(x["pupils"]["median"]), x["copies"]["n"], two(x["copies"]["median"]),
                           f"{x['further']} of {x['traditions']}"] for x in k["checks"]])
    md["men"] = table(["Pupil", "traditions", "typical likeness to Mālik's book", "of these, half or more alike",
                       "how alike two of his own students are", "his students and Mālik's book"],
                      [[n, v["n"], two(v["median"]), v["half"], two(v["lines"]["alike"]), two(v["lines"]["to_book"])]
                       for n, v in k["men"].items()])
    near = likeness.pivot_table(index="key", columns="kind", values="like", aggfunc="median")
    gist = {e["key"]: e["gist"] for e in entries()}
    oldest = people[people.pupil.ne(MALIK)].groupby("key").first_reliable.min()
    b9, b41, al = "two|his nine books|chains", "two|books finished by 241|chains", "two|all books|chains"
    body = []
    for r in rows.itertuples(index=False):
        d = dict(zip(rows.columns, r))
        old = oldest.get(d["key"])
        body.append([d["key"], gist[d["key"]], d["muwatta"] or "not in it", d[b9], d[b41], d[al],
                     f"{d['strict|his nine books|chains']} / {'yes' if d['malik strict|his nine books|chains'] else 'no'}",
                     "" if pd.isna(old) else int(old), d["others_by_211_reliable"],
                     f"{two(near.pupil[d['key']])} / {two(near['copy'][d['key']])}" if d["key"] in near.index else "not compared"])
    head = ["al-Mizzī", "Tradition", "Muwaṭṭaʾ", "others with two students, nine books", "same, books by 241", "same, all books",
            "strict, nine books: others / Mālik", "oldest book with an accepted line through another pupil (AH)",
            "other pupils with one by 211", "typical likeness to Mālik's book: others / known copies"]
    n = int((~rows.extra).sum())
    md["list"], md["extra"] = table(head, body[:n]), table(head, body[n:])
    return md


def store(rows: pd.DataFrame, people: pd.DataFrame) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    rows.to_csv(DATA / "nafi_entries.csv", index=False)
    people.drop(columns=["name"]).round(4).to_csv(DATA / "nafi_pupils.csv", index=False)
    (DATA / "nafi_file.json").write_text(json.dumps(summary(rows, people), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def report() -> str:
    """The report from the stored results alone, so it can be checked without the corpus."""
    from itibar.cases import disputes          # it reads this module, so it is loaded only here

    rows = pd.read_csv(DATA / "nafi_entries.csv", dtype={"key": str})
    people = pd.read_csv(DATA / "nafi_pupils.csv", dtype={"key": str})
    s = json.loads((DATA / "nafi_file.json").read_text(encoding="utf-8"))
    s["check"] = json.loads((DATA / "nafi_copies.json").read_text(encoding="utf-8"))
    s["all"], s["odds"] = s["check"]["checks"][0], disputes.odds()
    s["ubayd_allah"], s["layth"] = (s["check"]["men"][WELL_KNOWN[p]] for p in (UBAYD_ALLAH, LAYTH))
    likeness = pd.read_csv(DATA / "nafi_likeness.csv", dtype={"key": str})
    prose = (paths.ROOT / "src/itibar/cases/prose/trial/nafi_file.md").read_text(encoding="utf-8")
    return render(s, tables(rows, people, s, likeness), prose)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", choices=["eleven", "run", "report"])
    a = ap.parse_args()
    if a.what == "eleven":
        got = eleven()[0]
        got[got.motzki.notna()].drop(columns=["to_pupils", "to_companion", "companion", "missing"]).round(3).sort_values(
            "holds").to_csv(DATA / "nafi_eleven.csv", index=False)
        print(got.sort_values("holds").round(2).to_string())
    if a.what == "run":
        from itibar.cases import nafi_copies
        store(*run())
        nafi_copies.store(*nafi_copies.run())
    if a.what in ("run", "report"):
        (paths.REPORTS_DIR / "cases" / "nafi_file.md").write_text(report(), encoding="utf-8")
