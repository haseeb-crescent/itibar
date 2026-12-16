"""Read-only joins that put the already measured evidence next to its citations."""
from __future__ import annotations

import json
from collections import defaultdict
from itertools import groupby

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from itibar.numbering import standard_ref
from itibar.site.presentation import Presentation
from itibar.site.repack import index


def rows(con, sql):
    for batch in con.sql(sql).to_arrow_reader(4096):
        yield from batch.to_pylist()


def read(path, columns=None):
    return pq.read_table(path, columns=columns).to_pylist()


def group(items, key):
    result = defaultdict(list)
    for item in items:
        if item[key] is not None:
            result[int(item[key])].append(item)
    return result


def jsonl(path):
    if path.is_file():
        with path.open(encoding="utf-8") as file:
            for line in file:
                yield json.loads(line)


def wording(release, source, writer):
    if not all((release / f"{name}.parquet").is_file() for name in ("texts", "units", "sites")):
        return
    tables = {"t": "texts", "u": "units", "s": "sites", "r": "records"}
    stats = {key: f"wording2/{name}" for key, name in (
        ("reports", "reports"), ("nodes", "nodes"), ("entries", "entries"), ("telling", "telling")
    )}
    round2 = all((release / (name + ".parquet")).is_file() for name in stats.values())
    if round2:
        tables.update({key: path for key, path in stats.items() if key != "telling"})

    names = {person["id"]: person["nickname"] or person["name"]
             for person in read(source / "rawis.parquet", ["id", "nickname", "name"])}
    english = {item["source"]: item["en"] for item in read(release / "translations/text.parquet", ["source", "en"])}
    with duckdb.connect() as con:
        for alias, file in tables.items():
            con.read_parquet(str(release / (file + ".parquet"))).create_view(alias)
        scoped = (release / "sayings/records.parquet").exists()
        if scoped:
            con.read_parquet(str(release / "sayings/records.parquet")).create_view("scopes")
            con.execute("CREATE TEMP VIEW saying_keys AS SELECT cluster_id, cluster_key FROM scopes WHERE unit='C'")
            for name in (["u", "reports", "entries"] if round2 else ["u"]):
                con.execute(f"""CREATE TEMP TABLE scoped_{name} AS SELECT t.* REPLACE(cluster_key AS group_id)
                    FROM {name} t JOIN saying_keys USING(cluster_id)""")
                con.execute(f"CREATE OR REPLACE TEMP VIEW {name} AS SELECT * FROM scoped_{name}")
        summary = {}
        placements = defaultdict(list)
        if round2:
            from itibar.wording2 import instrument
            weights = pq.read_table(release / "wording2/telling.parquet", columns=[
                "site_id", "reading_id", "class_w", "recurrence", "incompat_share", "change_rate"])
            multiplier = instrument.multipliers(weights.to_pandas(), **instrument.formula())
            con.register("telling", weights.append_column("multiplier", pa.array(multiplier)))
            for row in rows(con, """
                SELECT DISTINCT reports.group_id, nodes.report_id, nodes.narrator, nodes.depth,
                       nodes.testable, nodes.declared, nodes.reversed, nodes.q
                FROM nodes JOIN reports USING (report_id)
                WHERE nodes.testable OR nodes.declared
                ORDER BY group_id, declared DESC, depth, narrator, report_id
            """):
                info = summary.setdefault(row["group_id"], {"tested": False, "branches": []})
                info["tested"] |= bool(row["testable"])
                if row["declared"]:
                    info["branches"].append({**row, "name": names.get(row["narrator"])})
            for row in rows(con, """
                SELECT DISTINCT group_id, site_id, reading_id, narrator::BIGINT AS narrator, placed,
                       n_carriers, strand
                FROM entries WHERE NOT mode AND placed = 'entry' AND isfinite(narrator)
                ORDER BY group_id, site_id, reading_id, narrator
            """):
                row["name"] = names.get(row["narrator"])
                placements[row.pop("group_id")].append(row)
        measures = "tells.class_w, tells.recurrence, tells.incompat_share, tells.change_rate, tells.multiplier" if round2 else (
            "NULL AS class_w, NULL AS recurrence, NULL AS incompat_share, NULL AS change_rate, NULL AS multiplier")
        join = "LEFT JOIN telling tells USING (site_id, reading_id)" if round2 else ""
        citations = {vid: (book, no, standard_ref(hid)) for vid, book, no, hid in con.sql("""
            SELECT DISTINCT t.version_id, t.book_id, t.no_inbook, t.hadith_id FROM t
            SEMI JOIN s USING(version_id)""").fetchall()}
        sites = rows(con, f"""
            WITH units AS (SELECT DISTINCT version_id, group_id, cluster_id FROM u WHERE group_id IS NOT NULL),
            readings AS (
                SELECT units.group_id, s.site_id, s.cluster_id, s.site_no, s.level, s.family, s.reading_id,
                       s.reading_raw, s.cls,
                       list_sort(list(DISTINCT s.version_id)) AS versions,
                       list_sort(list_distinct(flatten(list(t.attrib_chains)))) AS chains
                FROM s JOIN units USING (version_id, cluster_id) JOIN t ON t.version_id = s.version_id
                WHERE s.coverage = 'covered' AND s.reading_id IS NOT NULL AND s.n_readings > 1
                GROUP BY ALL
            )
            SELECT readings.*, {measures} FROM readings {join}
            ORDER BY group_id, cluster_id, level, family, site_no, reading_id, reading_raw, cls
        """)
        groups = iter(groupby(sites, key=lambda row: row["group_id"]))
        current, reading_rows = next(groups, (None, ()))
        # This query uses a second connection because the large site result streams.
        records = (read(release / "sayings/records.parquet", ["unit", "cluster_key", "n_chains", "kappa_all"])
                   if scoped else read(release / "records.parquet", ["group_id", "n_chains", "kappa_all"]))
        for record in records:
            if scoped and record["unit"] != "C":
                continue
            key = record["cluster_key" if scoped else "group_id"]
            readings = []
            if key == current:
                readings = list(reading_rows)
                for row in readings:
                    row.pop("group_id")
                    if gloss := english.get(row["reading_raw"]):
                        row["gloss"] = gloss
                current, reading_rows = next(groups, (None, ()))
            if readings or key in summary:
                writer.evidence("wording", key, {"record": record, "readings": readings,
                                "citations": {v: citations[v] for row in readings for v in row["versions"]},
                                "fit": summary.get(key), "entries": placements.get(key, [])},
                                key_column="cluster_key" if scoped else "group_id")


def identity(release, writer):
    base = release / "identity"
    if not (base / "cards.parquet").is_file():
        return
    relationships = defaultdict(list)
    for row in read(base / "teachers_students.parquet"):
        relationships[row["source_entry"]].append({field: row[field] for field in (
            "direction", "written", "citation", "teacher", "student", "resolution")})
    evidence = {row["entry_id"]: row["evidence"] for row in read(base / "links.parquet", ["entry_id", "evidence"])}
    for row in read(base / "cards.parquet"):
        for bio in row["biographies"]:
            bio["relationships"] = relationships[bio["entry_id"]]
            link_evidence = evidence.get(bio["entry_id"]) or {}
            bio["conflicts"] = [field for field in ("generation", "death") if link_evidence.get(f"{field}_conflict")]
        writer.evidence("identity", row["rawi_id"], row, key_column="rawi_id")


def audit(release, writer):
    base = release / "audit_external"
    if not (base / "link_comparisons.jsonl").is_file():
        return
    compared = group(jsonl(base / "link_comparisons.jsonl"), "group_id")
    if (release / "sayings/chains.parquet").exists():
        with duckdb.connect() as con:
            locations = dict(con.sql("SELECT sanad_id, cluster_id FROM read_parquet(?) WHERE unit='C'",
                                     params=[str(release / "sayings/chains.parquet")]).fetchall())
        for routes in compared.values():
            for route in routes:
                route["cluster"] = locations.get(route["sanad_id"])
    impact = group(jsonl(base / "impact.jsonl"), "group_id")
    mapped = group((item for item in jsonl(base / "map.jsonl") if item.get("group_id") is not None), "group_id")
    for key in sorted(compared.keys() | impact.keys() | mapped.keys()):
        writer.evidence("audit", key, {"routes": compared[key], "mapped": mapped[key], "impact": impact[key]})


def stage_sections(release, source):
    writer = Presentation(release)
    try:
        wording(release, source, writer)
        identity(release, writer)
        audit(release, writer)
        from itibar.site import studies
        studies.stage(release, writer)
    finally:
        writer.close()
    for name, keys in writer.keys.items():
        index(writer.directory / (name + ".parquet"), keys)
