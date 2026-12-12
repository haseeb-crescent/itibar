"""Source-record census, isolated from text matching and chain tests."""

import hashlib
import json
from collections import Counter, defaultdict

import duckdb

from itibar import paths
from itibar.identity_gold import LABELS, ROOT, checked_cohort

EARLY = (8, 25, 26, 27, 61, 62)


def development(key):
    digest = hashlib.blake2b(f"climb:{key}".encode(), key=b"20261208", digest_size=8)
    return int.from_bytes(digest.digest(), "big") % 2 == 0


def endpoints(links, speaker):
    """A weak interior doesn't erase an observed endpoint or create a shortcut."""

    def high(link):
        return link["rawi_id"] if link["confidence"] == "high" else None

    if not links:
        return None, None, False
    return (
        speaker if speaker and high(links[-1]) == speaker else None,
        high(links[0]),
        all(high(x) is not None for x in links),
    )


def audit(con, out):
    def rows(p):
        return [json.loads(line) for line in p.read_text().splitlines()]

    labels = {r["id"]: r for r in rows(LABELS / "target_codex.jsonl")}
    selected, _ = checked_cohort(rows(ROOT / "target_candidates.jsonl"), labels)
    gold = {r["id"]: r["routes"] for r in selected if development(r["id"])}
    counts = defaultdict(Counter)
    for hid, kind, sp, teacher in con.execute(
        """
        SELECT id, stratum, speaker, teacher FROM census
        WHERE id IN (SELECT unnest(?)) AND code IN (6,7)
        """,
        [list(gold)],
    ).fetchall():
        for field, pos, pred in (("speaker", -1, sp), ("teacher", 0, teacher)):
            c = counts[kind, field]
            c["records"] += 1
            c["settled"] += pred is not None
            routes = gold[hid]
            if not routes or not all(
                r and r[pos]["status"] == "settled" for r in routes
            ):
                continue
            ids = {r[pos]["rawi_id"] for r in routes}
            if len(ids) == 1 and pred is not None:
                c["compared"] += 1
                c["contradictions"] += pred not in ids
    result = []
    for (kind, field), c in sorted(counts.items()):
        n, k = c["compared"], c["contradictions"]
        result.append(
            {
                "stratum": kind,
                "position": field,
                "records": c["records"],
                "settled": c["settled"],
                "compared": n,
                "contradictions": k,
                "rate": k / n if n else None,
                "eligible": n >= 20 and k / n <= 0.05,
            }
        )
    (out / "audit.json").write_text(json.dumps(result, indent=2) + "\n")


def run(fixture=False):
    out = paths.OUT_DIR / "climb"
    out.mkdir(exist_ok=True, parents=True)
    con = duckdb.connect()
    for name, root in (
        ("hadiths", paths.PARQUET_DIR),
        ("rawis", paths.PARQUET_DIR),
        ("books", paths.OUT_DIR),
        ("chains_extra", paths.OUT_DIR),
    ):
        con.read_parquet(str(root / f"{name}.parquet")).create_view(name)
    con.execute("""
        CREATE TEMP TABLE endpoints AS
        WITH per_route AS (
          SELECT hadith_id,
            CASE WHEN links[-1].confidence='high' AND links[-1].rawi_id=speaker_rawi_id
              THEN speaker_rawi_id END sp,
            CASE WHEN links[1].confidence='high' THEN
              CASE WHEN links[1].rawi_id=rawis[1] THEN
                CASE WHEN links[2].confidence='high' AND links[2].rawi_id<>rawis[1]
                  THEN links[2].rawi_id END
              ELSE links[1].rawi_id END END teacher,
            len(links)>0 AND len(list_filter(links,lambda l: l.confidence='high' AND l.rawi_id IS NOT NULL))
                =len(links) AS complete
          FROM chains_extra WHERE hadith_matn_no IN (6,7)
        )
        SELECT hadith_id, CASE WHEN count(distinct sp)=1 THEN min(sp) END speaker,
               CASE WHEN count(distinct teacher)=1 THEN min(teacher) END teacher,
               bool_or(complete) AS complete
        FROM per_route GROUP BY 1;
        CREATE TEMP TABLE census AS
        SELECT h.id,h.matn_no AS code,h.book_id,b.name,b.year,b.genre,
            ((b.year-1)//100+1) AS century,
            CASE WHEN h.book_id=61 THEN 'abd_al_razzaq'
                 WHEN h.book_id=62 THEN 'ibn_abi_shayba'
                 WHEN h.book_id IN (8,25,26,27) THEN 'muwatta'
                 WHEN genre='تفسير قرآن' THEN 'commentaries'
                 WHEN genre='تراجم وتواريخ' THEN 'histories'
                 WHEN genre IN ('زهد ورقائق','أخلاق') THEN 'renunciation_manners'
                 ELSE 'other' END stratum,
            e.speaker,e.teacher,coalesce(e.complete,false) complete
        FROM hadiths h LEFT JOIN books b USING(book_id)
        LEFT JOIN endpoints e ON h.id=e.hadith_id
    """)
    assert con.execute("SELECT count(*)=count(distinct id) FROM census").fetchall()[0][
        0
    ]
    for stem, keys in (
        ("books", "book_id,name,year,genre,stratum"),
        ("centuries", "century"),
        ("genres", "genre"),
        ("strata", "stratum"),
        ("codes", "code"),
    ):
        result = con.sql(f"""
          SELECT {keys},count(*) n,countif(code BETWEEN 0 AND 5) p,
            countif(code=6) c,countif(code=7) s,n-p-c-s AS other,
            countif(code IN (6,7)) stopped,count(speaker) speakers,count(teacher) teachers,
            countif(complete) routes,p/n AS p_share,c/n AS c_share,s/n AS s_share
          FROM census GROUP BY ALL ORDER BY 1
        """)
        result.write_csv(str(out / f"{stem}.csv"), header=True)
    fractions = ",".join(f"countif(book_id={i})/count(*) AS book_{i}" for i in EARLY)
    con.sql(f"""
      WITH top AS (SELECT code,speaker,count(*) n,{fractions}
         FROM census WHERE speaker IS NOT NULL GROUP BY code,speaker
         QUALIFY row_number() OVER (PARTITION BY code ORDER BY count(*) DESC,speaker)<=100)
      SELECT top.*,r.name,r.iqama FROM top LEFT JOIN rawis r ON r.id=top.speaker
      ORDER BY code,n DESC,speaker
    """).write_csv(str(out / "speakers.csv"), header=True)
    con.sql("FROM census ORDER BY id").write_parquet(str(out / "records.parquet"))
    if not fixture:
        audit(con, out)
    print(
        con.sql(
            "SELECT code,count(*),count(speaker),count(teacher),countif(complete) "
            "FROM census GROUP BY code ORDER BY code"
        ).fetchall()
    )
    con.close()
