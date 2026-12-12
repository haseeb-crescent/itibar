"""Development profile inventory. Chapter permutation needs independent chapters."""

import duckdb

from itibar import paths
from itibar.climb.census import development


def run():
    con = duckdb.connect()
    con.create_function("dev", development, ["BIGINT"], "BOOLEAN")
    for stem, path in {
        "records": "climb/records",
        "chains": "chains",
        "books": "books",
        "x": "chains_extra",
        "extra": "versions_extra",
        "t": "texts",
        "links": "identity/links",
        "edges": "identity/teachers_students",
    }.items():
        con.read_parquet(str(paths.OUT_DIR / f"{path}.parquet")).create_view(stem)
    for stem, path in (("sr", "sanad_rawis"), ("rawis", "rawis")):
        con.read_parquet(str(paths.PARQUET_DIR / f"{path}.parquet")).create_view(stem)
    con.execute("""
    CREATE TEMP TABLE copies AS SELECT unnest(chains) sid FROM t WHERE copy_of IS NOT NULL
        UNION SELECT unnest(chains) FROM extra WHERE copy_of IS NOT NULL;
    CREATE TEMP TABLE early AS SELECT * FROM records WHERE book_id IN (8,25,26,27,61,62)
        AND code BETWEEN 0 AND 7 AND dev(id);
    CREATE TEMP TABLE attested AS
        SELECT DISTINCT s.rawi_id student,t.rawi_id teacher FROM edges e
        JOIN links s ON e.student=s.entry_id JOIN links t ON e.teacher=t.entry_id
        WHERE s.confidence='high' AND t.confidence='high';
    CREATE TEMP TABLE routes AS
    WITH p AS (
        SELECT c.hadith_id id,c.sanad_id,c.gap_irsal>0 mursal,
               list(sr.rawi_id ORDER BY pos) FILTER (WHERE pos>0 OR NOT c.compiler_at_pos0) path
        FROM chains c JOIN sr USING(sanad_id) JOIN early r ON r.id=c.hadith_id
        WHERE r.code<=5 AND c.sanad_id NOT IN (SELECT sid FROM copies) GROUP BY 1,2,3),
    s AS (
        SELECT x.hadith_id id,x.sanad_id,NULL mursal,
          list_slice(list_transform(x.links,lambda l: CASE WHEN l.confidence='high' THEN l.rawi_id END),
             CASE WHEN x.links[1].confidence='high' AND x.links[1].rawi_id=x.rawis[1] THEN 2 ELSE 1 END,-1) path
        FROM x JOIN early r ON r.id=x.hadith_id WHERE r.code IN (6,7)
        AND x.sanad_id NOT IN (SELECT sid FROM copies))
    SELECT a.id,r.book_id,r.code,r.speaker,a.path[1] pupil,a.path[2] teacher,a.mursal
    FROM (FROM p UNION ALL FROM s) a JOIN early r USING(id)
    WHERE a.path[1] IS NOT NULL AND (r.code<=5 OR a.path[1]=r.teacher)
    QUALIFY min(a.path[1]) OVER(PARTITION BY id)=max(a.path[1]) OVER(PARTITION BY id)
    """)
    dest = paths.OUT_DIR / "climb"
    for condition, where in [("with", "true"), ("without", "code<=5")]:
        con.sql(f"""
        WITH subset AS (FROM routes WHERE {where}),
        rec AS (SELECT id,pupil,code,speaker,bool_or(mursal) mursal FROM subset GROUP BY ALL),
        totals AS (SELECT pupil,count(*) n,countif(code<=5) p,countif(code=6) c,countif(code=7) s,
          countif(mursal) sent,countif(speaker=pupil) self_attributed FROM rec GROUP BY pupil),
        breadth AS (SELECT pupil,count(distinct x.teacher) teachers,
          count(distinct x.teacher) FILTER (WHERE a.teacher IS NOT NULL) supported
          FROM subset x LEFT JOIN attested a ON a.student=x.pupil AND a.teacher=x.teacher GROUP BY pupil)
        SELECT t.*,r.name,r.iqama,teachers,supported FROM totals t JOIN breadth USING(pupil)
        LEFT JOIN rawis r ON r.id=t.pupil WHERE t.n>=500 ORDER BY n DESC,pupil
        """).write_csv(str(dest / f"profiles_{condition}.csv"), header=True)
    con.sql("""SELECT code,count(distinct id) n,count(distinct id) FILTER (WHERE mursal) sent,
             count(distinct id) FILTER (WHERE speaker=5625) attributed_to_ata
             FROM routes WHERE book_id=61 AND pupil=5223 AND teacher=5625 GROUP BY code ORDER BY code
             """).write_csv(str(dest / "ata.csv"), header=True)


if __name__ == "__main__":
    run()
