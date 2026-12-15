"""Keep narrator URLs for men on a theme route but on no placed saying route.

Run python -m itibar.site.theme_routes with the corpus outputs before packaging.
The small route index lives with the URL configuration. It contains no translations.
"""
import json
from collections import defaultdict

import duckdb

from itibar import paths

INDEX = paths.CONFIG_DIR / "theme_routes.jsonl"


def build():
    with duckdb.connect() as con:
        con.read_parquet(str(paths.OUT_DIR / "narrators.parquet")).create_view("census")
        con.read_parquet(str(paths.OUT_DIR / "bundles/nodes/**/*.parquet"), hive_partitioning=False).create_view("themes")
        con.read_parquet(str(paths.OUT_DIR / "sayings/nodes.parquet")).create_view("sayings")
        for name in ("aqwal", "alems"):
            con.read_parquet(str(paths.PARQUET_DIR / f"{name}.parquet")).create_view(name)
        con.sql("""CREATE TEMP TABLE missing AS
            SELECT rawi_id FROM census WHERE groups_on_route>0
            EXCEPT SELECT rawi_id FROM sayings WHERE unit='C' AND on_path AND kind='narrator'""")
        routes, quotes = defaultdict(list), defaultdict(list)
        for rid, gid in con.sql("""SELECT DISTINCT rawi_id, group_id FROM themes JOIN missing USING(rawi_id)
                                  WHERE on_path AND kind='narrator' ORDER BY 1,2""").fetchall():
            routes[rid].append(gid)
        for rid, author, words in con.sql("""SELECT rawi_id, coalesce(a.shuhra,a.name), qawl FROM aqwal q
            JOIN missing USING(rawi_id) JOIN alems a ON q.alem_id=a.id ORDER BY rawi_id, q.id""").fetchall():
            quotes[rid].append([author, words])
        result = [dict(id=rid, name=name, rank=rank, groups=routes[rid], quotes=quotes[rid])
                  for rid, name, rank in con.sql("""SELECT rawi_id, coalesce(nickname,name), taqrib_level
                    FROM census JOIN missing USING(rawi_id) ORDER BY rawi_id""").fetchall()]
        if any(not item["groups"] for item in result):
            raise ValueError("Missing theme routes")
        INDEX.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in result))


if __name__ == "__main__":
    build()
