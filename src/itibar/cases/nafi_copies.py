"""Did Nāfiʿ's other pupils copy Mālik's text? A check made after the list was run (DECISIONS D283).

The first measure asked how much of the wording that is Mālik's own the others hold. A reading counts as his own only when
the others rarely have it, so it is low whether they copied him or not. This one asks how like a version is to the
*Muwaṭṭaʾ* as a whole. Beside the pupils stand versions that are known to come from Mālik, pairs of fellow pupils who each
left a book (the answer key's), and the lines below one man whose own book is lost.

    python -m itibar.cases.nafi_copies         # -> reports/cases/data/nafi_likeness.csv and nafi_copies.json
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

from itibar import paths
from itibar.answer_key import base as key
from itibar.answer_key import words as key_words
from itibar.cases import nafi_file as F
from itibar.cases.disputes import Saying

HALF = 0.5                         # a version is "half or more" like the book
LENGTH = (0.75, 4 / 3)             # about as long as the text of the book it is nearest to
LOOSE = 0.5                        # a loose match holds less than half of what the tradition's other versions share


def inside(S: Saying, a: frozenset, b: frozenset) -> float:
    """The weighted share of the shorter text's readings that the longer one has: a shortened copy still scores 1."""
    low = min(sum(map(S.weight, a)), sum(map(S.weight, b)))
    return sum(S.weight(r) for r in a & b) / low if low else 0.0


def common(S: Saying, profiles: dict[int, dict], but: int | None) -> set[str]:
    """The readings that at least half of Nāfiʿ's pupils share, without Mālik and without the man under test."""
    rest = [p for q, p in profiles.items() if q != but]
    n = Counter(r for p in rest for r, v in p.items() if v >= F.HELD)
    return {r for r, k in n.items() if k >= max(2, len(rest) / 2)}


def one(T: F.Texts, S: Saying, unit: dict, handed: frozenset, e: dict) -> tuple[list[dict], list[dict]]:
    """For one tradition: every man's oldest version against the nearest text of the *Muwaṭṭaʾ*, and how alike the lines
    below one man are."""
    d = T.saying(e)
    d = d[d.own & d.pupil.notna()].copy()
    d["f"] = d.txt.map(F.readings)
    him = d[d.pupil.eq(F.MALIK)]
    in_book = him.book_id.isin(F.MUWATTA)
    book = him[in_book].drop_duplicates("version_id")
    texts, length = list(book.f), [len(t.split()) for t in book.txt]
    here = {unit.get(v) for v in book.version_id}
    pupils = d[d.pupil.ne(F.MALIK) & ~d.version_id.isin(him.version_id)]      # not one text given for Mālik and another
    copies = him[~in_book & him.student.gt(0)]
    profiles = {int(p): F.Wording.profile(x.drop_duplicates("version_id")) for p, x in pupils.groupby("pupil")}
    rows = []
    for kind, x, who in (("pupil", pupils, "pupil"), ("copy", copies, "student")):
        for r in x.sort_values(["written", "version_id"]).drop_duplicates(who).itertuples():
            man = int(getattr(r, who))
            like = [S.like(r.f, t) for t in texts]
            k, core = int(np.argmax(like)), common(S, profiles, man if kind == "pupil" else None)
            rows.append({"key": e["key"], "kind": kind, "man": man, "version_id": int(r.version_id), "book_id": int(r.book_id),
                         "written": r.written, "words": len(r.txt.split()), "of_book": len(r.txt.split()) / length[k],
                         "like": like[k], "inside": max(inside(S, r.f, t) for t in texts),
                         "common": sum(S.weight(q) for q in r.f & core) / sum(map(S.weight, core)) if len(core) >= F.MIN_OWN else None,
                         "same_saying": unit.get(r.version_id) in here,
                         "handed_down": kind == "copy" and any(m in handed for m in r.ids[:r.ids.index(F.MALIK)])})
    lines = []
    free = copies[[not any(m in handed for m in i[:i.index(F.MALIK)]) for i in copies.ids]] if len(copies) else copies
    for man, x in [(int(p), y) for p, y in pupils.groupby("pupil")] + [(F.MALIK, copies), (-F.MALIK, free)]:
        o = x.sort_values(["written", "version_id"]).drop_duplicates("student").drop_duplicates("version_id")
        pairs = [S.like(a.f, b.f) for a, b in combinations(o.itertuples(), 2) if a.book_id != b.book_id]
        if pairs:
            to_book = np.median([np.median([S.like(f, t) for t in texts]) for f in o.f])
            lines.append({"key": e["key"], "man": man, "alike": float(np.median(pairs)), "to_book": float(to_book)})
    return rows, lines


def fellows(vocab: dict[str, int]) -> pd.DataFrame:
    """Two pupils of one teacher whose own books both survive, on one saying from him (the answer key's pairs, in books
    finished by 241): the later man's oldest version against the nearest of the elder's."""
    w = key.world()
    S, teachers, died, last = Saying([], vocab), key_words.pupils(w), w.corpus.narrators.death, key.cfg()["fellow_books_to"]
    by: dict = defaultdict(lambda: defaultdict(list))
    for vid, chain, text in w.con.execute("""select version_id, chains[1], cmp_text from read_parquet(?) where kind = 'full'
            and len(chains) = 1 and cmp_text is not null order by 1""", [str(paths.OUT_DIR / "texts.parquet")]).fetchall():
        if chain not in w.saying or len(text.split()) < 4:
            continue
        book, ids = w.book[chain], w.rawis[chain]
        man = w.compiler.get(book)
        if man in ids[:-1] and w.year.get(book, 9999) <= last and ids[ids.index(man) + 1] in teachers:
            by[(w.saying[chain], ids[ids.index(man) + 1], ids[-1])][man].append((w.year[book], vid, text))
    read = lambda t: F.readings(F._COMMENT.sub("", t))
    rows = []
    for (saying, _, _), men in sorted(by.items()):
        for a, b in combinations(sorted(men, key=lambda m: (died[m], m)), 2):
            if died[a] > 0 and died[b] - died[a] <= key.cfg()["fellow_pupil_years"]:
                mine, text = read(min(men[b])[2]), [read(t) for _, _, t in men[a]]
                if mine and any(text):
                    rows.append({"saying": saying, "malik": F.MALIK in (a, b), "like": max(S.like(mine, t) for t in text)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- the summary

CHECKS = (
    ("every version", lambda x: x.like.notna()),
    ("about as long as the book's text", lambda x: x.of_book.between(*LENGTH)),
    ("in books finished by 241", lambda x: x.written.le(241)),
    ("in books of 242 to 360", lambda x: x.written.between(242, 360)),
    ("in books after 360", lambda x: x.written.gt(360)),
    ("copies through men known to have handed down his book left out", lambda x: ~x.handed_down),
    ("loose matches left out", lambda x: x.common.ge(LOOSE)),
    ("only what our data puts in one saying with the book's text", lambda x: x.same_saying),
    ("all of these together, in books finished by 261", lambda x: x.of_book.between(*LENGTH) & x.written.le(261) & ~x.handed_down
     & x.common.ge(LOOSE) & x.same_saying),
)


def side(x: pd.DataFrame, col: str = "like") -> dict:
    return {"n": len(x), "median": round(float(x[col].median()), 2), "half": int(x[col].ge(HALF).sum()),
            "share": round(float(x[col].ge(HALF).mean()), 3)}


def compare(x: pd.DataFrame, col: str = "like") -> dict:
    """Both kinds side by side, and in how many traditions the middle pupil is further from the book than the middle copy."""
    m = x.pivot_table(index="key", columns="kind", values=col, aggfunc="median").dropna()
    return {"pupils": side(x[x.kind.eq("pupil")], col), "copies": side(x[x.kind.eq("copy")], col), "traditions": len(m),
            "further": int(m.pupil.lt(m["copy"]).sum()), "equal": int(m.pupil.eq(m["copy"]).sum())}


def alike(x: pd.DataFrame) -> dict:
    return {"traditions": len(x), "alike": round(float(x.alike.median()), 2), "to_book": round(float(x.to_book.median()), 2),
            "nearer": int(x.alike.gt(x.to_book).sum())}


def summary(rows: pd.DataFrame, lines: pd.DataFrame, pairs: pd.DataFrame) -> dict:
    both = rows.pivot_table(index=["key", "book_id"], columns="kind", values="like", aggfunc="median").dropna()
    each = lambda x: x.groupby("saying").like.mean()
    out = {"checks": [{"what": name, **compare(rows[f(rows)])} for name, f in CHECKS], "inside": compare(rows, "inside"),
           "same_book": {"n": len(both), "pupils": round(float(both.pupil.median()), 2), "copies": round(float(both["copy"].median()), 2),
                         "further": int(both.pupil.lt(both["copy"]).sum())},
           "early_free": side(rows[rows.kind.eq("copy") & ~rows.handed_down & rows.written.le(241)]),
           "same_saying": side(rows[rows.kind.eq("pupil") & rows.same_saying]),
           "fellows": {n: {"sayings": x.saying.nunique(), "median": round(float(each(x).median()), 2),
                           "share": round(float(each(x).ge(HALF).mean()), 3)}
                       for n, x in (("all", pairs), ("malik", pairs[pairs.malik]))},
           "lines": {"others": alike(lines[~lines.man.abs().eq(F.MALIK)]), "malik": alike(lines[lines.man.eq(F.MALIK)]),
                     "malik_free": alike(lines[lines.man.eq(-F.MALIK)])}, "men": {}}
    p = rows[rows.kind.eq("pupil")]
    for man, name in F.WELL_KNOWN.items():
        out["men"][name] = {**side(p[p.man.eq(man)]), "lines": alike(lines[lines.man.eq(man)])}
    z = p[p.key.eq("8321") & p.man.isin(F.ELEVEN)]
    out["eleven"] = {str(r.man): round(r.like, 2) for r in z.sort_values("like", ascending=False).itertuples()}
    return out


def run() -> tuple[pd.DataFrame, dict]:
    es = [e for e in F.entries() if not e["extra"]]
    T = F.Texts({g for e in es for g in e["groups"]})
    vocab = F.vocabulary(T.con)
    unit = dict(T.con.sql(f"""select version_id, cluster_id from read_parquet('{paths.OUT_DIR / "units.parquet"}')
        where version_id in ({",".join(map(str, T.t.version_id))})""").fetchall())
    S, handed, rows, lines = Saying([], vocab), key.transmitters("malik"), [], []
    for e in es:
        r, n = one(T, S, unit, handed, e)
        rows += r
        lines += n
    rows = pd.DataFrame(rows)
    return rows, summary(rows, pd.DataFrame(lines), fellows(vocab))


def store(rows: pd.DataFrame, s: dict) -> None:
    rows.round(6).to_csv(F.DATA / "nafi_likeness.csv", index=False)
    (F.DATA / "nafi_copies.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    store(*run())
