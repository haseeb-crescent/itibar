"""The disputes: Su, Özgür, Shoemaker, and the two other narratives in Motzki's volume (reports/cases/disputes_expectations.md;
DECISIONS D277-D279). Two rules are tested on the whole corpus: that pupils of one city share wording beyond what their
common teacher explains, and that each pupil keeps a wording of his own.

    python -m itibar.cases.disputes corpus     # the two corpus tests -> reports/cases/data/disputes_corpus.json
    python -m itibar.cases.disputes cases      # the counts for each dispute -> reports/cases/data/disputes_cases.json
    python -m itibar.cases.disputes report     # the reports, from the stored results and prose/
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

import duckdb
import numpy as np

from itibar import paths
from itibar.cases import nafi_file as F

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


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("what", choices=["corpus", "cases", "report"])
    a = ap.parse_args()
    if a.what == "corpus":
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "disputes_corpus.json").write_text(json.dumps(corpus(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
