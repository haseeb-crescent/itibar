"""Coverage of evidence, without scoring any historical direction."""

from itertools import product
from pathlib import Path

import duckdb
import pandas as pd

from itibar import paths
from itibar.climb.census import EARLY
from itibar.climb.ledger import ROOT


def run():
    output = []
    disputes = []
    for folder in sorted((ROOT / "development").glob("0.*")):
        con = duckdb.connect()
        for name in ("members", "routes", "critics"):
            con.read_parquet(str(folder / f"{name}.parquet")).create_view(name)
        # Retain P witnesses anywhere. Count only families that still span levels
        # within the stated selection, never all co-members of a meaning group.
        cohorts = {
            "settled-book-list": "stratum NOT IN ('other','histories')",
            "all": "true",
            **{f"book-{i}": f"book_id={i}" for i in EARLY},
            **{
                s: f"stratum='{s}'"
                for s in ("commentaries", "histories", "renunciation_manners", "other")
            },
        }
        for (cohort, restriction), copies in product(cohorts.items(), (False, True)):
            keep = "true" if copies else "NOT is_copy"
            counts = (
                con.sql(f"""
              WITH a AS (
                SELECT family,lvl,version_id,is_copy FROM members
                WHERE ({keep}) AND (lvl='P' OR ({restriction}))
                QUALIFY min(lvl) OVER(PARTITION BY family)<>max(lvl) OVER(PARTITION BY family)
              ), x AS (
                SELECT DISTINCT version_id FROM routes WHERE len(path)>1
                  AND list_count(path)=len(path) AND (lvl='P' OR speaker=path[-1])
              )
              SELECT count(distinct family) families,
                  count(distinct family) FILTER (WHERE lvl='P') with_p,
                  countif(lvl<>'P') stopped_versions,
                  countif(lvl<>'P' AND x.version_id IS NOT NULL) stopped_with_complete_route,
                  countif(lvl='P' AND x.version_id IS NOT NULL) p_with_complete_route,
                  countif(is_copy) flagged_copies
              FROM a LEFT JOIN x USING(version_id)
            """)
                .df()
                .iloc[0]
                .to_dict()
            )
            output.append(
                {
                    "theta": folder.name,
                    "lower_scope": cohort,
                    "include_copies": copies,
                    **{k: int(v) for k, v in counts.items()},
                }
            )
        con.read_parquet(
            str(paths.OUT_DIR / "ilal/version_chains.parquet")
        ).create_view("vc")
        query = Path(__file__).with_name("availability.sql").read_text()
        disputes.append(con.sql(query).df().assign(theta=folder.name))
        con.close()
    pd.concat(disputes).to_csv(paths.REPORTS_DIR / "climb/disputes.csv", index=False)
    pd.DataFrame(output).to_csv(paths.REPORTS_DIR / "climb/coverage.csv", index=False)


if __name__ == "__main__":
    run()
