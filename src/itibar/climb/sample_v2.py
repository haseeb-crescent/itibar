"""Pilot only. Draw records, and one representative of each eligible C unit."""

import hashlib
from collections import defaultdict

from itibar import config, paths
from itibar.climb.bakeoff import OUT, SAVE
from itibar.climb.blind import DEST, ROOT, read, write
from itibar.climb.packets import connection


def frame():
    c = connection()
    c.execute("set threads=3")
    c.execute(f"""create view split as from '{ROOT}/split.parquet';
    create view corpus as from '{OUT}/frame.parquet';
    create view units as from '{paths.OUT_DIR}/units.parquet';
    create view network as from '{paths.OUT_DIR}/network_units/units.parquet' where unit='C'""")
    cfg = config.load("structure")["network"]
    c.execute(
        """create temp table law as select l.group_id,
    bool_or(list_contains(?,a.name)) legal,bool_or(list_contains(?,a.name)) narrow
    from topics a join topics l on l.tree_id=a.tree_id and l.lft between a.lft and a.rgt
    where a.level=1 and l.group_id is not null group by l.group_id""",
        [cfg["law_chapters"], cfg["law_chapters_narrow"]],
    )
    return c


def exposures(c):
    records = {
        r["id"] for t in ("audit", "chapters") for r in read(ROOT / f"{t}.jsonl")
    }
    versions = {
        int(i)
        for r in read(DEST.parent / "development_pairs.jsonl")
        + read(ROOT / "pairs.jsonl")
        for i in r["pair_id"].split(":")
    }
    for r in read(ROOT / "ruling_keys.jsonl"):
        versions.update([r["version"], *r["candidates"]])
    gold = read(ROOT / "gold.jsonl")
    versions.update(int(i) for r in gold for i in r["raised"])
    extra = [int(i) for r in gold for i in r["stopped"]]
    records.update(
        h
        for (h,) in c.execute(
            "select hadith_id from versions_extra where version_id in (select unnest(?))",
            [extra],
        ).fetchall()
    )
    records.update(
        h
        for (h,) in c.execute(
            "select hadith_id from texts where version_id in (select unnest(?))",
            [sorted(versions)],
        ).fetchall()
    )
    return records


def pilot():
    c = frame()
    c.execute("create temp table seen as select unnest(?) h", [sorted(exposures(c))])
    rows = c.sql("""with eligible as (select h from split left join seen using(h) group by h having bool_and(development) and count(seen.h)=0)
    select if(f.book_id=61,'razzaq',if(f.book_id=62,'shayba','other')),f.h,v
    from corpus f join eligible using(h) join texts on version_id=v where lv!='P'
    qualify row_number() over(partition by h order by len(raw) desc,v)=1""").fetchall()
    rows += c.sql("""with eligible as (select cluster_id from units join split on v=version_id left join seen using(h)
    where lv='P' group by cluster_id having bool_and(development) and count(seen.h)=0)
    select if(legal,'legal','rest'),u.cluster_id,v from units u join eligible using(cluster_id)
    join network using(cluster_id) join corpus on v=u.version_id left join law on law.group_id=u.group_id
    join records on id=h where lv='P'
    qualify row_number() over(partition by u.cluster_id order by year nulls last,v)=1""").fetchall()
    groups = defaultdict(list)
    for s, i, v in rows:
        groups[s].append((i, v))
    chosen = []
    for s, n in dict(razzaq=27, shayba=27, other=26, legal=24, rest=16).items():
        pool = sorted(
            groups[s],
            key=lambda r: hashlib.sha256(
                f"20261213:pilot:{s}:{r[0]}".encode()
            ).digest(),
        )
        assert len(pool) >= n
        chosen.extend(
            dict(stratum=s, unit=i, v=v, N=len(pool), n=n) for i, v in pool[:n]
        )
    write(SAVE / "pilot.jsonl", chosen)


if __name__ == "__main__":
    pilot()
