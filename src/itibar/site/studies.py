"""Project the recorded comparisons onto their own keys. No new scoring."""
from collections import defaultdict
import json

import duckdb

from itibar.site.features import jsonl, rows


def emit(writer, name, groups, field="cluster_key"):
    for key, items in sorted(groups.items()):
        writer.evidence(name, key, items, key_column=field)


def lists(release, keys, writer):
    wording, meaning = defaultdict(list), defaultdict(list)
    for row in jsonl(release / "lists/entries.jsonl"):
        for cluster in row.get("carriers", []):
            wording[keys[cluster]].append(row)
        for gid in row["groups"]:
            meaning[gid].append(row)
    emit(writer, "lists", wording)
    emit(writer, "theme-lists", meaning, "group_id")


def cases(release, placements, writer):
    selected = defaultdict(dict)
    index = {}
    for row in jsonl(release / "cases/catalogue.jsonl"):
        slug = row["slug"]
        item = index.setdefault(slug, dict(title=row["title"], groups=set(), sayings=set()))
        item["groups"].update(row["groups"])
        placed = {pair for vid in row["version_ids"] for pair in placements[vid]}
        for key, cid in sorted(placed):
            item["sayings"].add(cid)
            if slug not in selected[key]:
                selected[key][slug] = {"title": row["title"], "counts": {}}
            counts = selected[key][slug]["counts"]
            for claim in row["claims"]:
                outcome = claim["kind"] + "/" + claim["outcome"]
                counts[outcome] = counts.get(outcome, 0) + 1
    emit(writer, "studies", selected)
    (release / "site/cases.json").write_text(json.dumps(index, default=sorted, ensure_ascii=False))


def climb(release, placements, writer):
    base = release / "climb/v2"
    if not (base / "a-held-results.jsonl").exists():
        return
    from itibar.climb.results_v2 import votes, reading
    with duckdb.connect() as con:
        levels = dict(con.sql("SELECT v,lv FROM read_parquet(?)", params=[str(base / "frame.parquet")]).fetchall())
    speakers = {"P": "Prophetic", "C": "Companion", "S": "Successor"}
    samples = defaultdict(list)
    links = {(r["case"], r["dispute"]): r["link"] for r in jsonl(base / "cases.jsonl")}

    def add(vids, item):
        for key in sorted({k for v in vids for k, _ in placements[v]}):
            samples[key].append(item)

    for task in ("a-dev", "a-held", "b-pilot", "b-sealed"):
        a, b, _ = votes(task)  # read saved receipts only
        for row, packet in zip(jsonl(base / f"{task}-results.jsonl"), jsonl(base / f"{task}-keys.jsonl"), strict=True):
            i = packet["id"]
            item = dict(task=task, id=i)
            if task.startswith("a-"):
                case = row["case"], row["dispute"]
                item.update(case=" · ".join(filter(None, case)), sent=row["sent"])
                for side in ("raised", "stopped"):
                    item[side] = [speakers.get(levels.get(v), "level unrecorded") for v in row[side]]
                if row["sent"]:
                    item["same"] = all(set(a[i].get(k) or []) == set(b[i].get(k) or [])
                                       for k in ("raised", "stopped"))
                add([links[case], *row["raised"], *row["stopped"]], item)
            else:
                # A candidate alone does not place the sampled saying. Ignore hidden controls.
                item.update(up=row["up"], joint=row["joint"], either=row["either"], level=row.get("level"))
                stops = set()
                same = True
                for j, hit in enumerate(packet["candidates"], 1):
                    if hit["v"] == packet["control"]:
                        continue
                    x, y = [reader[i].get("matches", {}).get(str(j)) for reader in (a, b)]
                    same &= x == y and x in ("text", "ruling", "no")
                    if not row["up"] and x == y and x in ("text", "ruling"):
                        u, v = reading(a[i], j)[2], reading(b[i], j)[2]
                        stops.add(u if u and u == v else "level unresolved")
                item.update(stops=sorted(stops), same=same)
                add([row["v"]], item)
    emit(writer, "climb", samples)


def network(con, writer):
    # D228 dated bundles and the tightened dates screen only. The reader already has undated κ.
    years = (200, 261, 303, 360, 405, 458)
    fields = [f"k_{tier}_{year}" for year in years for tier in ("all", "thiqa_up")]
    metrics = ", ".join(fields)
    filtered = {r.pop("cluster_key"): r for r in rows(con, f"""
        SELECT cluster_key, {metrics} FROM screened WHERE unit='C' AND scope='corpus'""")}
    for r in rows(con, f"""SELECT cluster_key, {metrics} FROM dated
                              WHERE unit='C' AND n_dated>0 ORDER BY cluster_key"""):
        key = r.pop("cluster_key")
        screen = filtered.get(key)
        dates = []
        for year in years:
            pair = [f"k_{tier}_{year}" for tier in ("all", "thiqa_up")]
            counts = [r[f] for f in pair]
            after = [screen[f] for f in pair] if screen else counts
            dates.append([year, *counts, *(after if after != counts else [])])
        writer.evidence("dated", key, dates, key_column="cluster_key")


def ilal(con, keys, writer):
    def final(table, cols):
        return rows(con, f"SELECT {cols} FROM {table} WHERE labelset='final' ORDER BY case_id")

    versions, decisions, chains = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in final("variants", "case_id, dispute, \"pivot\", version, route, form, wording, carriers"):
        versions[r.pop("case_id")].append(r)
    for r in final("rulings", 'case_id, dispute, critic, "by", outcome, preferred, rejected, words'):
        decisions[r.pop("case_id")].append(r)
    for r in rows(con, """
        SELECT DISTINCT m.case_id, m.dispute, m.version, m.sanad_id, c.cluster_id
        FROM mappings m JOIN lines c USING(sanad_id)
        WHERE m.labelset='final' AND m.source='corpus' AND c.unit='C'
          AND m.version NOT IN ('other','tie','unsettled')
        ORDER BY 1,2,3,4,5"""):
        chains[r["case_id"], r["dispute"], r["version"]].append([r["sanad_id"], r["cluster_id"]])
    pivots = {}
    for table in ("theme_pivots", "saying_pivots"):
        for r in final(table, "case_id, dispute, \"pivot\", cls_base, unit"):
            pivots[table, r["case_id"], r["dispute"]] = r
    groups, sayings = defaultdict(list), defaultdict(list)
    for r in rows(con, """
        SELECT case_id, work, citation, answerers, cluster_id, group_id, confidence
        FROM ilal_links JOIN files USING(case_id,labelset,work)
        WHERE labelset='final' AND confidence IN ('high','medium') ORDER BY case_id"""):
        cid = r["case_id"]
        key = keys.get(r["cluster_id"])
        scope = "saying_pivots" if key else "theme_pivots"
        for v in versions[cid]:
            v["chains"] = chains[cid, v["dispute"], v["version"]]
            v["network"] = pivots.get((scope, cid, v["dispute"]))
        r.update(versions=versions[cid], rulings=decisions[cid])
        if key:
            sayings[key].append(r)
        else:
            groups[r["group_id"]].append(r)
    emit(writer, "ilal", sayings)
    emit(writer, "theme-ilal", groups, "group_id")


def stage(release, writer):
    if not (release / "cases/catalogue.jsonl").exists():
        return
    with duckdb.connect() as con:
        for name, path in {
            "saying_index": "sayings/index", "units": "units", "lines": "sayings/chains",
            "dated": "network_units/units", "screened": "network_units/tightened_chronology_units",
            "variants": "ilal/versions", "rulings": "ilal/verdicts", "files": "ilal/cases",
            "ilal_links": "ilal/links", "mappings": "ilal/version_chains",
            "theme_pivots": "ilal/tests/*/t1_final", "saying_pivots": "ilal/tests/sayings/*/t1_final",
        }.items():
            con.read_parquet(str(release / (path + ".parquet"))).create_view(name)
        keys = dict(con.sql("SELECT cluster_id, cluster_key FROM saying_index").fetchall())
        placements = defaultdict(list)
        for vid, key, cid in con.sql("""SELECT DISTINCT version_id, cluster_key, cluster_id
            FROM units JOIN saying_index USING(cluster_id)""").fetchall():
            placements[vid].append((key, cid))
        cases(release, placements, writer)
        lists(release, keys, writer)
        climb(release, placements, writer)
        ilal(con, keys, writer)
        network(con, writer)
