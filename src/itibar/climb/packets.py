"""Independent draws, with no access to candidate scores or reader responses."""

import random
from collections import defaultdict

import duckdb

from itibar import config, paths
from itibar.climb.blind import ROOT, write
from itibar.climb.census import development
from itibar.climb.ruling import tokens


def connection():
    c = duckdb.connect()
    for name, file in [("h", "hadiths"), ("topics", "topics"), ("people", "rawis")]:
        c.read_parquet(str(paths.PARQUET_DIR / f"{file}.parquet")).create_view(name)
    for name in [
        "texts",
        "versions_extra",
        "chains_extra",
        "climb/records",
        "ilal/versions",
        "ilal/cases",
        "ilal/names",
        "ilal/links",
    ]:
        c.read_parquet(str(paths.OUT_DIR / f"{name}.parquet")).create_view(
            name.split("/")[-1]
        )
    c.create_function("dev", development, ["BIGINT"], "BOOLEAN")
    return c


def audit(c):
    rng = random.Random(20261208)
    by = defaultdict(list)
    for i, s in c.sql(
        "select id,stratum from records where code in (6,7) and dev(id) order by id"
    ).fetchall():
        by[s].append(i)
    ids = [i for s in sorted(by) for i in rng.sample(by[s], 40)]
    assert len(ids) == 280
    write(
        ROOT / "audit.jsonl",
        [
            {"id": i, "book": b, "text": t}
            for i, b, t in c.execute(
                "select id,name,nass from h join records using(id) where id in (select unnest(?)) order by id",
                [ids],
            ).fetchall()
        ],
    )


def chapters(c):
    cfg = config.load("structure")["network"]
    c.execute("""create temp table tree as select distinct a.name broad,b.name chapter,b.id ch,l.group_id
 from topics b join topics a on a.id=b.parent_id join topics l on l.tree_id=b.tree_id and l.lft between b.lft and b.rgt
 where a.level=1 and b.level=2 and l.group_id is not null;
 create temp table near as with donors as (select distinct book_id,no_inbook, ch,broad,chapter,id from h join tree using(group_id) where matn_no between 0 and 5),
 ranked as (select h.id,d.id donor,d.ch,d.broad,d.chapter,abs(h.no_inbook-d.no_inbook) distance
 from h left join donors d on h.book_id=d.book_id and h.no_inbook between d.no_inbook-5 and d.no_inbook+5
 where h.matn_no in (6,7) qualify dense_rank() over(partition by h.id order by distance)=1)
 select id,min(distance) distance,min(donor) donor,if(count(distinct ch)=1,min(ch),null) ch,
 if(count(distinct ch)=1,min(broad),null) broad,if(count(distinct ch)=1,min(chapter),null) chapter from ranked group by id""")
    c.execute(
        "create temp table assigned as select *,list_contains(?,broad) legal,list_contains(?,broad) narrow from near",
        [cfg["law_chapters"], cfg["law_chapters_narrow"]],
    )
    c.sql("from assigned order by id").write_parquet(str(ROOT / "chapters.parquet"))
    rng = random.Random(20261208)
    draw = c.sql(
        "select id,nass,broad,chapter from assigned join h using(id) where ch is not null and dev(id) order by id"
    ).fetchall()
    write(
        ROOT / "chapters.jsonl",
        [
            {"id": i, "text": t, "broad": b, "chapter": k}
            for i, t, b, k in rng.sample(draw, 150)
        ],
    )
    print(len(draw), flush=True)
    pool = defaultdict(list)
    for ch, g, v, t in c.sql(
        """select ch,h.group_id,version_id,raw from tree join h using(group_id) join texts on h.id=texts.hadith_id where h.matn_no between 0 and 5 and copy_of is null and kind in ('full','partial') and len(raw)>0 and ch in (select ch from assigned where legal) order by ch,version_id"""
    ).fetchall():
        pool[ch].append((g, v, t, tokens(t)))
    good = {ch for ch, items in pool.items() if len({x[0] for x in items}) >= 4}
    base = c.sql(
        """select id,ch,version_id,raw from assigned join h using(id) join texts on id=hadith_id where legal and h.book_id in (61,62) and dev(id) and copy_of is null and kind in ('full','partial') and len(raw)>0 qualify row_number() over(partition by id order by len(raw) desc,version_id)=1 order by id"""
    ).fetchall()
    eligible = [r for r in base if r[1] in good]
    print("eligible", len(eligible), flush=True)
    packets = []
    keys = []
    for i, ch, v, t in rng.sample(eligible, 600):
        a = tokens(t)
        best = {}
        for g, w, u, b in pool[ch]:
            n = len(a & b)
            rank = (-n / max(1, len(a) + len(b) - n), w, u)
            if g not in best or rank < best[g]:
                best[g] = rank
        order = sorted(best.values())
        choices = order[:3] + [rng.choice(order[3:])]
        control = choices[-1][1]
        rng.shuffle(choices)
        packets.append({"id": i, "base": t, "candidates": [x[2] for x in choices]})
        keys.append(
            {
                "id": i,
                "version": v,
                "candidates": [x[1] for x in choices],
                "control": control,
                "ch": ch,
            }
        )
    write(ROOT / "ruling.jsonl", packets)
    write(ROOT / "ruling_keys.jsonl", keys)


if __name__ == "__main__":
    c = connection()
    audit(c)
    chapters(c)
