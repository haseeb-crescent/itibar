"""Query-time BM25, name postings, and cosine search on the same non-copy frame."""

import sqlite3
from collections import defaultdict

import numpy as np

from itibar import paths
from itibar.climb.bakeoff import OUT, SAVE
from itibar.climb.blind import ROOT, read, write
from itibar.climb.packets import connection
from itibar.climb.sources import norm


def index():
    c = connection()
    c.execute("set threads=3")
    c.read_parquet(str(paths.PARQUET_DIR / "sanad_rawis.parquet")).create_view("sr")
    c.execute(f"""create temp table docs as select row_number() over(order by v) i,v,lv from '{OUT}/frame.parquet';
    create temp table ids as
    with p as (select i,unnest(chains) sanad_id from docs join texts on v=version_id where lv='P'),
    s as (select i,unnest(sids) sanad_id from docs join '{ROOT}/alignment.parquet' on v=version_id where lv!='P')
    select i,rawi_id person from p join sr using(sanad_id)
    union select i,unnest(rawis) person from s join chains_extra using(sanad_id)""")
    c.sql(
        "select person,list(i-1 order by i) hits from ids where person is not null group by person order by person"
    ).write_parquet(str(OUT / "people.parquet"))
    with sqlite3.connect(OUT / "words.sqlite") as db:
        db.execute("create virtual table words using fts5(body,content='')")
        with (OUT / "corpus").open() as f:
            db.executemany(
                "insert into words(rowid,body) values (?,?)", enumerate(f, 1)
            )
        db.execute("create virtual table vocab using fts5vocab(words,'row')")


def targets(tag="dev"):
    half = {"dev": "development", "held": "held_out"}[tag]
    c = connection()
    queries = []
    opening = dict(
        c.sql("select case_id,opening from cases where labelset='final'").fetchall()
    )
    wording = defaultdict(list)
    for case, d, w in c.sql(
        "select case_id,dispute,wording from versions where labelset='final' and wording is not null order by all"
    ).fetchall():
        wording[case, d].append(w)
    people = defaultdict(lambda: defaultdict(set))
    for case, d, role, p in c.sql("""select case_id,dispute,role,rawi_id from names n
    where labelset='final' and confidence='high' and rawi_id is not null and
    (role='pivot' or (role='carrier' and exists(select 1 from versions v where
    v.labelset=n.labelset and v.case_id=n.case_id and v.dispute=n.dispute and v.version=n.version
    and (list_contains(form,'stopped_companion') or list_contains(form,'stopped_successor')))))""").fetchall():
        people[case, d][role].add(p)
    for r in read(SAVE / "cases.jsonl"):
        if r["half"] != half:
            continue
        case, d = r["case"], r["dispute"]
        q = norm(" ".join([opening[case] or "", *wording[case, d]]))
        queries.append(
            dict(
                **r,
                pivot=sorted(people[case, d]["pivot"]),
                carrier=sorted(people[case, d]["carrier"]),
                query=q,
            )
        )
    write(OUT / f"{tag}.jsonl", queries)
    (OUT / tag).write_text("".join((r["query"] or "ـ") + "\n" for r in queries))


class Index:
    def __init__(self):
        c = connection()
        self.routes = defaultdict(set)
        for case, d, p in c.sql(
            "select case_id,dispute,rawi_id from names where labelset='final' and confidence='high' and role in ('route','carrier','pivot')"
        ).fetchall():
            self.routes[case, d].add(p)
        self.linked = defaultdict(list)
        for (
            g,
            i,
        ) in c.sql(f"""with docs as (select v,lv,row_number() over(order by v)-1 i from '{OUT}/frame.parquet')
        select group_id,i from docs join texts on version_id=v where lv='P' and group_id is not null order by v""").fetchall():
            self.linked[g].append(i)
        self.words = sqlite3.connect(OUT / "words.sqlite")
        self.freq = dict(self.words.execute("select term,doc from vocab"))
        self.people = {
            p: np.array(ids, dtype=np.int32)
            for p, ids in c.sql(f"from '{OUT}/people.parquet'").fetchall()
        }
        frame = c.sql(
            f"select v,lv='P' raised,f.book_id,year from '{OUT}/frame.parquet' f join records on h=id order by v"
        ).fetchnumpy()
        self.v, self.raised, self.book, self.year = map(
            frame.get, ["v", "raised", "book_id", "year"]
        )
        self.early = np.isin(
            self.book, [8, 25, 26, 49, 323, 204, 61, 132, 247, 18, 248, 62, 7]
        ) | ((self.year >= 250) & (self.year < 260)).filled(False)

    def lexical(self, q):
        terms = sorted(
            {w for w in q.split() if 0 < self.freq.get(w, 0) < 20000},
            key=lambda w: (self.freq[w], w),
        )[:32]
        scores = np.zeros(len(self.v))
        if terms:
            for i, s in self.words.execute(
                "select rowid-1,rank from words where words match ? order by rank limit 3000",
                (" OR ".join(terms),),
            ):
                scores[i] = -s
        return scores

    def search(self, r, semantic, raised, cap, early=True):
        words = self.lexical(r["query"])
        persons = np.zeros(len(words))
        for p in set(r["pivot"] + ([] if raised else r["carrier"])):
            if p in self.people:
                persons[self.people[p]] += 1
        link = (
            (self.v == r["link"])
            if raised and r.get("link")
            else np.zeros(len(words), bool)
        )
        mask = self.raised == raised
        methods = {}
        for name, metric in (
            ("words", words),
            ("meaning", semantic),
            ("people", persons + link * 10),
        ):
            choices = np.flatnonzero(mask & (metric > 0))
            if name == "people":
                order = np.lexsort((choices, -words[choices], -metric[choices]))
            else:
                order = np.argsort(-metric[choices], kind="stable")
            methods[name] = {j: k for k, j in enumerate(choices[order[:100]])}
        anchors = []
        if raised and r.get("link") and r.get("group"):
            shared = np.zeros(len(words), dtype=np.int16)
            for p in self.routes[r["case"], r["dispute"]]:
                if p in self.people:
                    shared[self.people[p]] += 1
            candidates = [i for i in self.linked[r["group"]] if persons[i] > 0]
            anchors = sorted(
                candidates, key=lambda i: (-int(shared[i]), -int(link[i]), i)
            )[:3]
            for i in anchors:
                methods["people"].setdefault(i, len(methods["people"]))
        pool = set().union(*methods.values())

        def rank(i):
            return (
                -int(link[i]),
                -sum(1 / (10 + d[i]) for d in methods.values() if i in d),
                -semantic[i],
                i,
            )

        best = sorted(pool, key=rank)
        first = {}
        if early:
            for i in best:
                if self.early[i] and (
                    persons[i] or i in methods["meaning"] and i in methods["words"]
                ):
                    first.setdefault(self.book[i], i)
        chosen = list(
            dict.fromkeys(best[:1] + anchors + sorted(first.values(), key=rank))
        )
        chosen.extend(i for i in best if i not in chosen)
        return [
            dict(
                v=int(self.v[i]),
                methods=[k for k, d in methods.items() if i in d],
                cos=float(semantic[i]),
                person=bool(persons[i]),
                book=int(self.book[i]),
            )
            for i in chosen[:cap]
        ]


if __name__ == "__main__":
    targets()
    index()
