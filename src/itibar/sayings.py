"""Build additive structural records and receipts on the frozen D134–136 units."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from tempfile import TemporaryDirectory
import os

from itibar import corroborate, data, load, network_units, paths, pipeline


def rules(level):
    base = {k: replace(v, shahid_scope=level) for k, v in corroborate.rulesets().items()
            if v.shahid_scope != "siblings"}
    base["alt_group"] = replace(base["ibn_hajar"], shahid_scope="group")
    return base


def batch(args):
    path, groups = args
    rows = []
    for gid, theme, clusters in groups:
        lenders = pipeline.witness_rows(gid, theme, pipeline._CORPUS, {"alt_group": rules("saying")["alt_group"]})
        for cluster, opening in clusters:
            for level, uid, comp, chains in network_units.scopes(cluster):
                grade = min((c.matn_no for c in chains if c.matn_no is not None), default=None)
                mg = {"matn_no": grade, "nass": opening if level == "C" else None}
                result = pipeline.analyse_group(gid, chains, pipeline._CORPUS, mg,
                                                unit_params=rules("saying" if level == "C" else "report"),
                                                lenders=lenders)
                meta = network_units.unit_base(cluster, level, uid, comp)
                rec = result["record"]
                rec["recorded_grade"] = rec.pop("matn_no_group")
                rec.update(meta)
                for part in ("chains", "nodes", "edges"):
                    for row in result[part]:
                        row.update(meta)
                        if part == "chains":
                            row["version_id"] = min(vid for vid, sids in cluster.sids_by_version.items()
                                                    if row["sanad_id"] in sids)
                rows.append(result)
    pipeline.write(rows, path)
    return len(rows)


def run():
    con = data.views()
    out = paths.OUT_DIR / "sayings"
    out.mkdir(exist_ok=True)
    by_group = load.chains_by_group(con)
    clusters = network_units.cluster_inputs(con, by_group)
    openings = dict(con.execute("""
        SELECT cluster_id, taraf_nass FROM (
          SELECT cluster_id, taraf_nass, count(DISTINCT h.id) n
          FROM read_parquet(?) u JOIN hadiths h ON h.id=u.hadith_id
          WHERE coalesce(taraf_nass,'') <> '' GROUP BY 1,2)
        QUALIFY row_number() OVER (PARTITION BY cluster_id ORDER BY n DESC, taraf_nass)=1
    """, [str(paths.OUT_DIR / "units.parquet")]).fetchall())
    groups = defaultdict(list)
    for c in clusters.values():
        groups[c.group_id].append((c, openings.get(c.cluster_id)))
    items = [(g, by_group.get(g, []), cs) for g, cs in sorted(groups.items())]
    with TemporaryDirectory(dir=out) as tmp:
        jobs = [(out / tmp / str(i), b) for i, b in enumerate(pipeline._batches(items, 12000))]
        with ProcessPoolExecutor(max_workers=min(10, os.cpu_count() or 1), initializer=pipeline._init_worker) as ex:
            n = 0
            for count in ex.map(batch, jobs):
                n += count
                print(n, flush=True)
        for name in ("records", "chains", "nodes", "edges"):
            order = {"records": "", "chains": ", sanad_id", "nodes": ", node", "edges": ", u, v"}[name]
            pattern = f"*/{name}.parquet" if name in ("records", "chains") else f"*/bundles/{name}/*/*.parquet"
            con.execute(f"""COPY (SELECT * FROM read_parquet('{tmp}/{pattern}', union_by_name=true,
                          hive_partitioning=false) ORDER BY group_id, unit_id{order})
                          TO '{out / name}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    con.execute(f"""COPY (SELECT nass opening, list(cluster_id ORDER BY cluster_id) clusters
        FROM '{out}/records.parquet' WHERE unit='C'
        AND nass NOT IN (SELECT source FROM '{paths.ROOT}/translations/opening.parquet')
        GROUP BY 1 ORDER BY 1) TO '{out}/missing_openings.parquet' (FORMAT parquet)""")
    con.execute(f"""COPY (SELECT group_id,count(*) unplaced FROM '{paths.OUT_DIR}/chains.parquet'
                 ANTI JOIN (SELECT sanad_id FROM '{out}/chains.parquet' WHERE unit='C') USING(sanad_id)
                 GROUP BY 1 ORDER BY 1) TO '{out}/unplaced.parquet' (FORMAT parquet)""")


if __name__ == "__main__":
    run()
