"""Development-only family assembly. Keep witness identity through every join."""

import json
from collections import defaultdict
from itertools import combinations

import duckdb
import pyarrow as pa

from itibar import paths
from itibar.climb.census import development
from itibar.ilal.mapping import lines

ROOT = paths.OUT_DIR / "climb"


def partition(edges):
    """Complete linkage inside an immutable retrieval block, strongest edge first."""
    groups, passed = {}, defaultdict(set)
    for a, b, score in edges:
        groups[a], groups[b] = {a}, {b}
        passed[a].add(b)
        passed[b].add(a)
    for a, b, _ in sorted(edges, key=lambda e: (-e[2], e[0], e[1])):
        left, right = groups[a], groups[b]
        if left is right or not all(right <= passed[i] for i in left):
            continue
        merged = left | right
        for i in merged:
            groups[i] = merged
    return {i: min(g) for i, g in groups.items()}


def members(con, theta):
    # The scores are immutable. Never load held-out labels or build held-out families.
    rows = con.execute(
        """
        SELECT component_anchor,version_a,version_b,score FROM candidates
        WHERE split='development' AND score>=?
        ORDER BY component_anchor,version_a,version_b
    """,
        [theta],
    ).fetchall()
    by_block = defaultdict(list)
    for block, a, b, score in rows:
        assert development(block)
        by_block[block].append((a, b, score))
    assignment = {
        i: family
        for edges in by_block.values()
        for i, family in partition(edges).items()
    }
    con.register(
        "merges",
        pa.table(
            {
                "version_id": pa.array(list(assignment), type=pa.int64()),
                "family": pa.array(list(assignment.values()), type=pa.int64()),
            }
        ),
    )
    con.execute("""
      CREATE TEMP TABLE members AS
      WITH ids AS (
        SELECT version_a AS version_id,component_anchor,split FROM candidates
        UNION SELECT version_b,component_anchor,split FROM candidates
      )
      SELECT t.version_id,coalesce(family,t.version_id) family,
             coalesce(component_anchor,t.version_id::varchar) block_id,
             t.hadith_id,t.book_id,r.year,r.stratum,r.genre,t.group_id,
             CASE WHEN code=6 THEN 'C' WHEN code=7 THEN 'S' ELSE 'P' END AS lvl,
             t.copy_of IS NOT NULL OR e.copy_of IS NOT NULL AS is_copy,
             CASE WHEN code IN (6,7) THEN
               CASE WHEN len(e.attrib_chains)>0 THEN e.attrib_chains ELSE e.chains END
             ELSE CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains ELSE t.chains END END AS sids
      FROM texts t JOIN records r ON r.id=t.hadith_id
      LEFT JOIN ids USING(version_id) LEFT JOIN merges USING(version_id)
      LEFT JOIN extras e ON e.version_id=t.version_id AND e.hadith_id=t.hadith_id AND e.cmp_text=t.cmp_text
      WHERE code BETWEEN 0 AND 7 AND (split='development' OR
        (split IS NULL AND is_development(t.version_id)))
    """)
    con.execute("""
      CREATE TEMP TABLE multi AS SELECT * FROM members
      WHERE family IN (SELECT family FROM members WHERE NOT is_copy
                       GROUP BY family HAVING count(distinct lvl)>1)
    """)


def branch(routes, pivot=None):
    # Routes are compiler first. A missing interior must never become an edge.
    good = set()
    for r in routes:
        path = r["path"]
        if not path or None in path:
            continue
        if pivot is not None:
            if pivot not in path[1:]:
                continue
            path = path[: path.index(pivot, 1)]
        elif r["lvl"] != "P":
            if not r["speaker"] or path[-1] != r["speaker"]:
                continue
            path = path[:-1]
        if path:
            good.add(tuple(f"r{x}" for x in reversed(path)))
    return lines(sorted(good)) if good else None


def common(a, b):
    def positions(rows):
        found = {}
        for row in rows:
            for i, person in enumerate((row["path"] or [])[1:], 1):
                if person is not None:
                    found[person] = min(i, found.get(person, i))
        return found

    x, y = positions(a), positions(b)
    return min(x.keys() & y.keys(), key=lambda p: (x[p] + y[p], p), default=None)


def routes(con):
    con.execute("""
      CREATE TEMP TABLE routes AS
      WITH s AS (SELECT family,lvl,book_id,version_id,unnest(sids) sanad_id
                 FROM multi WHERE NOT is_copy),
      p AS (SELECT sr.sanad_id,list(sr.rawi_id ORDER BY pos) people
            FROM sr SEMI JOIN s USING(sanad_id) GROUP BY 1)
      SELECT s.*, CASE WHEN n.compiler_at_pos0 THEN p.people
                    ELSE list_prepend(b.compiler_rawi,p.people) END AS path,
             NULL::BIGINT speaker,n.first_written,n.connected,c.gap_irsal>0 AS irsal,
             EXISTS(SELECT 1 FROM flags f WHERE f.sanad_id=s.sanad_id) flagged
      FROM s JOIN p USING(sanad_id) JOIN network n USING(sanad_id,book_id)
        JOIN chains c USING(sanad_id,book_id) JOIN books b USING(book_id) WHERE lvl='P'
      UNION ALL
      SELECT s.*,list_prepend(x.rawis[1],list_transform(x.links,lambda l:
               CASE WHEN l.confidence='high' THEN l.rawi_id END)),
             CASE WHEN x.links[-1].confidence='high' AND x.links[-1].rawi_id=x.speaker_rawi_id
               THEN x.speaker_rawi_id END,b.year,NULL,NULL,NULL
      FROM s JOIN extra_chains x USING(sanad_id,book_id) JOIN books b USING(book_id)
      WHERE lvl IN ('C','S')
    """)


def write_ledger(con, dest):
    for name in ("members", "multi", "routes"):
        con.sql(f"FROM {name} ORDER BY ALL").write_parquet(
            str(dest / f"{name}.parquet")
        )
    con.sql("""
      SELECT m.family,m.lvl,list(distinct m.book_id ORDER BY m.book_id) books,
             count(distinct m.version_id) n,min(m.year) first_book,
             min(r.first_written) first_route,min(r.first_written) FILTER (WHERE irsal) first_mursal,
             min(r.first_written) FILTER (WHERE connected) first_connected,
             list(distinct r.speaker ORDER BY r.speaker) FILTER (WHERE speaker IS NOT NULL) speakers,
             list(distinct u.cluster_id ORDER BY u.cluster_id) FILTER (WHERE u.cluster_id IS NOT NULL) clusters
      FROM multi m LEFT JOIN routes r USING(family,lvl,version_id)
      LEFT JOIN units u ON m.version_id=u.version_id
      WHERE NOT m.is_copy GROUP BY 1,2 ORDER BY 1,2
    """).write_parquet(str(dest / "families.parquet"))
    con.sql("""
      SELECT DISTINCT m.family,t.level,t.name FROM multi m JOIN topics leaf USING(group_id)
      JOIN topics t ON t.tree_id=leaf.tree_id AND leaf.lft BETWEEN t.lft AND t.rgt
      WHERE t.level IN (1,2) AND m.lvl='P' ORDER BY ALL
    """).write_parquet(str(dest / "chapters.parquet"))
    con.sql("""
      SELECT DISTINCT m.family,l.version_id,l.case_id,v.dispute,v.critic,v.critic_death,
             v.preferred,v.rejected,v.defects,v.confidence,v.words,n.rawi_id critic_pivot
      FROM multi m JOIN links l USING(version_id)
        JOIN verdicts v USING(case_id,labelset)
        LEFT JOIN names n ON n.labelset=v.labelset AND n.case_id=v.case_id AND n.dispute=v.dispute
          AND n.role='pivot' AND n.confidence='high'
      WHERE l.labelset='final' AND l.confidence='high' AND m.lvl='P' ORDER BY ALL
    """).write_parquet(str(dest / "critics.parquet"))
    by_family = defaultdict(lambda: defaultdict(list))
    for f, lvl in con.sql(
        "SELECT DISTINCT family,lvl FROM multi WHERE NOT is_copy"
    ).fetchall():
        by_family[f][lvl] = []
    for row in con.sql("FROM routes ORDER BY ALL").to_arrow_table().to_pylist():
        by_family[row["family"]][row["lvl"]].append(row)
    rows = []
    for f, levels in sorted(by_family.items()):
        for a, b in combinations(sorted(levels, key="PCS".index), 2):
            x, y = levels[a], levels[b]
            pivot = common(x, y)
            rows.append(
                {
                    "family": f,
                    "higher": a,
                    "lower": b,
                    "shared": pivot,
                    "higher_lines": branch(x),
                    "lower_lines": branch(y),
                    "upper_branch": branch(x, pivot) if pivot else None,
                    "lower_branch": branch(y, pivot) if pivot else None,
                }
            )
    if rows:
        con.register("pairs", pa.Table.from_pylist(rows))
        con.sql("""SELECT p.*,r.name,r.tabaka,r.rank_no,r.iqama,r.has_tadlis,r.has_ikhtilat
                   FROM pairs p LEFT JOIN rawis r ON p.shared=r.id ORDER BY ALL""").write_parquet(
            str(dest / "ledger.parquet")
        )
    print(dest.name, len(by_family), "multi-level development candidates")


def run():
    selection = json.loads((ROOT / "pairs/calibration.json").read_text())["selected"][
        "same_text"
    ]
    if not selection:
        print("No threshold reaches the registered precision. No family run.")
        return
    con = duckdb.connect()
    con.create_function("is_development", development, ["BIGINT"], "BOOLEAN")
    sources = {
        "candidates": "climb/pairs/candidates",
        "texts": "texts",
        "records": "climb/records",
        "extras": "versions_extra",
        "extra_chains": "chains_extra",
        "books": "books",
        "units": "units",
        "network": "network/chains",
        "chains": "chains",
        "flags": "network_units/tightened_flagged_links",
        "links": "ilal/links",
        "verdicts": "ilal/verdicts",
        "names": "ilal/names",
    }
    for key, path in sources.items():
        con.read_parquet(str(paths.OUT_DIR / f"{path}.parquet")).create_view(key)
    for key, path in (("sr", "sanad_rawis"), ("rawis", "rawis"), ("topics", "topics")):
        con.read_parquet(str(paths.PARQUET_DIR / f"{path}.parquet")).create_view(key)
    theta = selection["threshold"]
    for threshold in (theta, round(theta + 0.05, 2)):
        if threshold > 1:
            continue
        dest = ROOT / "development" / f"{threshold:.2f}"
        dest.mkdir(parents=True, exist_ok=True)
        members(con, threshold)
        routes(con)
        write_ledger(con, dest)
        for table in ("members", "multi", "routes"):
            con.execute(f"DROP TABLE {table}")
        con.unregister("merges")
    con.close()


if __name__ == "__main__":
    run()
