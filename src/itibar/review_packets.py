"""Materialize source evidence for the two-family review without grading the packets."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
import csv
from hashlib import sha256
import json
import re
from pathlib import Path


from itibar import config, data, lists, mudallisin, paths
from itibar.identity_review import PacketEvidence, topic_outcomes

import pyarrow.parquet as pq

ROOT = paths.ROOT / "audit" / "review"
INPUTS = {
    "list": ("confirmed.csv", "candidates.csv", ("list", "entry")),
    "mudallis": ("mudallisin_confirmed.csv", "mudallisin_candidates.csv", ("number",)),
    "conditional": ("conditional_confirmed.csv", "conditional_candidates.csv", ("rule_id",)),
}
STEPS = ("raw_record", "chains", "narrators", "bundle", "network_measures", "text_attribution", "node_verdict")


def _csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def _group(rows, fields):
    index = defaultdict(list)
    for row in rows:
        index[tuple(row[k] for k in fields)].append(row)
    return index


def _slug(key):
    if not key or not all(c.isalnum() or c in "-_:" for c in key):
        raise ValueError(f"Unexpected review key {key!r}")
    return key.replace(":", "-")


def _path(directory, packet):
    rel = f"{packet['kind']}/{_slug(packet['item_id'])}.json"
    path = directory / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(packet, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")
    temp.replace(path)
    return {"kind": packet["kind"], "item_id": packet["item_id"], "path": rel}


def _source_pages(path):
    with path.open(encoding="utf-8") as stream:
        return {int(row["page_id"]): row for row in map(json.loads, stream)}


def list_packets(con, identity_dir=None):
    classical = {name: {str(r["index"]): r for r in lists.load_list(name)} for name in ("suyuti", "kattani")}
    printed_mud = {str(row["number"]): row for row in mudallisin.load_entries()}
    candidates = _csv(lists.LISTS_DIR / "candidates.csv")
    if identity_dir:
        pending = {(row["list"], row["entry"]) for row in _csv(lists.LISTS_DIR / "confirmed.csv")
                   if row["status"] == "needs_review"}
        wording = {name: [entry for key, entry in indexed.items() if (name, key) in pending and entry["kind"] == "wording"]
                   for name, indexed in classical.items()}
        candidates = lists.match(wording, con, normalizer=lists.review_normalize)
    used_groups = {int(row["group_id"]) for row in candidates if row["group_id"]}
    group_quotes = {
        gid: {"group_id": gid, "group_text": nass, "opening": taraf, "records": n, "examples": examples}
        for gid, nass, taraf, n, examples in con.sql("""
            WITH examples AS (
                SELECT group_id, count(*) n, list(struct_pack(book := b.name, number := h.no_inbook,
                      text := left(h.nass, 570)) ORDER BY h.id) FILTER (WHERE rn <= 3) examples
                FROM (SELECT *, row_number() OVER (
                      PARTITION BY group_id ORDER BY (book_id > 6), book_id, id) rn
                      FROM hadiths WHERE group_id IS NOT NULL) h
                JOIN books b ON b.id=h.book_id GROUP BY group_id
            )
            SELECT g.id, g.nass, t.nass, e.n, e.examples FROM meaning_groups g
            LEFT JOIN tarafs t ON t.id=g.taraf_id LEFT JOIN examples e ON e.group_id=g.id
        """).fetchall() if gid in used_groups
    }
    list_candidates = candidates
    for kind, (confirmed, candidates, keys) in INPUTS.items():
        source = _group(list_candidates if kind == "list" else _csv(lists.LISTS_DIR / candidates), keys)
        for row in _csv(lists.LISTS_DIR / confirmed):
            if row["status"] != "needs_review":
                continue
            key = tuple(row[k] for k in keys)
            pool = source[key]
            if kind == "list":
                citation = classical[key[0]][key[1]]
                if identity_dir and citation["kind"] != "wording":
                    continue
                evidence = [dict(candidate, report=group_quotes.get(int(candidate["group_id"])))
                            for candidate in pool if candidate["group_id"]]
            elif kind == "mudallis":
                citation = printed_mud[key[0]]
                evidence = pool
            else:
                citation = {column: row[column] for column in (
                    "source_book", "citation", "quote", "condition", "condition_ids", "region"
                )}
                evidence = pool
            yield {"kind": kind, "item_id": "-".join(key), "review_row": row,
                   "classical_evidence": citation, "candidates": evidence}


def _era(year):
    return "unknown" if year is None else "through_250" if year <= 250 else (
        "251_to_350" if year <= 350 else "after_350")


def _size(n):
    return "one" if n == 1 else "2_to_4" if n <= 4 else "5_to_14" if n <= 14 else "15_plus"


def _order(salt, value):
    return sha256(f"{salt}:{value}".encode()).digest()


def _sample(con, config):
    by_stratum = defaultdict(list)
    for gid, hid, kind, era, qty in con.sql("""
        SELECT h.group_id, h.id, b.tasnif, b.author_death_year, count(*) OVER (PARTITION BY h.group_id)
        FROM (SELECT h.* FROM hadiths h WHERE group_id IS NOT NULL AND
             EXISTS (SELECT 1 FROM sanads s JOIN sanad_rawis sr ON sr.sanad_id=s.id WHERE s.hadith_id=h.id)) h
        JOIN books b ON b.id=h.book_id
        QUALIFY row_number() OVER (PARTITION BY h.group_id
                                  ORDER BY b.author_death_year NULLS LAST, h.book_id, h.id) = 1
    """).fetchall():
        by_stratum[kind, _size(qty), _era(era)].append((gid, hid))
    salt = config["trace_salt"]
    strata = deque((key, deque(sorted(value, key=lambda r: _order(salt, r[0]))))
                   for key, value in sorted(by_stratum.items(), key=lambda pair: _order(salt, pair[0])))
    sample = []
    while strata and len(sample) < config["traces"]:
        key, remaining = strata.popleft()
        gid, hid = remaining.popleft()
        sample.append((gid, hid, key))
        if remaining:
            strata.append((key, remaining))
    return sorted(sample)


def _register(con, name, file, required=True):
    if not file.exists():
        if required:
            raise FileNotFoundError(f"Build the baseline for review packets: {file}")
        return False
    con.read_parquet(str(file)).create_view(name)
    return True


def _node_receipts(observed):
    """Capture the committed instrument's input for one testable node per report."""
    from dataclasses import asdict
    import numpy as np

    from itibar.wording import core
    from itibar.wording2 import instrument

    requested = {}
    clusters = set()
    for entry in observed.values():
        options = [row for row in entry["nodes"] if row["testable"] and row["n"] <= 160]
        if options:
            row = min(options, key=lambda n: (n["depth"], n["report_id"], n["node"]))
            requested[row["report_id"] + "|" + row["node"]] = entry
            clusters.add(row["cluster_id"])
    if not requested:
        return
    inputs = core.load(paths.OUT_DIR, paths.PARQUET_DIR, paths.OUT_DIR / "network", pair_level=True)
    instrument.attach(inputs, instrument.read_table(), instrument.formula())
    opts = core.default_opts()
    core._init(inputs, opts)
    retained = core.node_test

    def record(similarity, idx, labels, compilers, weights, key):
        tested = retained(similarity, idx, labels, compilers, weights, key)
        if key in requested:
            requested[key]["replay"] = {
                "key": key, "labels": labels.tolist(), "compilers": compilers.tolist(),
                "weights": weights.tolist(), "similarity": similarity[np.ix_(idx, idx)].tolist(),
                "node_options": {name: asdict(opts)[name] for name in ("min_arr", "seed", "perms", "strata")},
            }
        return tested

    core.node_test = record
    try:
        for cluster in sorted(clusters):
            core.analyse_cluster(cluster)
    finally:
        core.node_test = retained


def trace_packets(con, count):
    selection = _sample(con, count)
    con.execute("CREATE OR REPLACE TEMP TABLE review_groups AS SELECT unnest(?::BIGINT[]) group_id",
                [[gid for gid, _, _ in selection]])
    _register(con, "review_records", paths.records_path())
    _register(con, "review_versions", paths.OUT_DIR / "texts.parquet")
    _register(con, "review_chain_roles", paths.chains_path())
    con.read_parquet(str(paths.bundles_dir() / "edges" / "**" / "*.parquet")).create_view("review_edges")
    con.read_parquet(str(paths.bundles_dir() / "nodes" / "**" / "*.parquet")).create_view("review_nodes")
    observed = {}
    from itibar.wording import stats

    for half in ("development", "held_out"):
        folder = paths.OUT_DIR / "wording2" / f"run_{half}"
        if not _register(con, "review_wording", folder / "nodes.parquet", required=False):
            continue
        _register(con, "review_wording_reports", folder / "reports.parquet")
        p_values = con.sql("SELECT p FROM review_wording WHERE testable ORDER BY p").fetchnumpy()["p"]
        q_values = stats.bh(p_values)
        q_for_p = {float(p): float(q) for p, q in zip(p_values, q_values)}
        for gid, receipt in con.sql("""
            SELECT r.group_id, list(node_row ORDER BY node_row.report_id, node_row.depth, node_row.node)
            FROM review_wording node_row JOIN review_wording_reports r USING (report_id)
            JOIN review_groups g ON g.group_id=r.group_id GROUP BY 1
        """).fetchall():
            observed[gid] = {"half": half, "fdr_testable_nodes": len(p_values), "nodes": receipt,
                             "bh_reference": {str(n["p"]): q_for_p.get(n["p"]) for n in receipt if n["testable"]},
                             "config": "config/wording2.yaml"}
    if (paths.OUT_DIR / "wording2" / "telling.parquet").exists():
        _node_receipts(observed)
    for gid, hid, (kind, size, era) in selection:
        raw = con.sql(
            """SELECT h.*, b.name AS book_title, b.author_name, b.author_death_year
               FROM hadiths h JOIN books b ON b.id=h.book_id WHERE h.id=?""", params=[hid]
        ).to_arrow_table().to_pylist()[0]
        narrator_spans = con.sql("""
            SELECT hr.seq, hr.rawi_id, hr.start, hr."end" AS stop, r.name, r.nickname
            FROM hadith_rawis hr LEFT JOIN rawis r ON r.id=hr.rawi_id
            WHERE hr.hadith_id=? ORDER BY hr.start, hr.seq
        """, params=[hid]).to_arrow_table().to_pylist()
        for m in narrator_spans:
            m["text"] = (raw["nass"] or "")[m["start"]:m["stop"]]
        chains = con.sql("""
            SELECT s.id sanad_id, s.hadith_id, h.book_id, list(sr.rawi_id ORDER BY sr.pos) rawis,
                   c.book_role_positions, c.ends_companion, c.unnamed_companion
            FROM sanads s JOIN hadiths h ON h.id=s.hadith_id JOIN sanad_rawis sr ON sr.sanad_id=s.id
            LEFT JOIN review_chain_roles c ON c.sanad_id=s.id
            WHERE h.group_id=? GROUP BY ALL ORDER BY s.hadith_id, s.id
        """, params=[gid]).to_arrow_table().to_pylist()
        nodes = con.sql("SELECT * FROM review_nodes WHERE group_id=? ORDER BY node",
                            params=[gid]).to_arrow_table().to_pylist()
        edges = con.sql("SELECT * FROM review_edges WHERE group_id=? ORDER BY u,v",
                            params=[gid]).to_arrow_table().to_pylist()
        row = con.sql("""
            SELECT group_id, n_chains, n_nodes, n_edges, cut_vertices, common_links, kappa_all,
                   kappa_above_matruk, kappa_saduq_up, kappa_thiqa_up, cut_set_all, disjoint_routes_all
            FROM review_records WHERE group_id=?
        """, params=[gid]).to_arrow_table().to_pylist()[0]
        text = con.sql("""
            SELECT version_id, kind, raw, seg_start, seg_end, segments, chains, chains_aligned, attrib_basis,
                   attrib_chains, meeting_rawi, designation, designated_rawi, ref_target
            FROM review_versions WHERE hadith_id=? ORDER BY block,version_id
        """, params=[hid]).to_arrow_table().to_pylist()
        yield {"kind": "trace", "item_id": str(gid), "stratum": {"collection_kind": kind, "size": size, "era": era},
               "provenance": {"record": "hadiths", "chains": "sanads/sanad_rawis", "mentions": "hadith_rawis/rawis",
                              "graph": "out/bundles", "statistics": "out/records.parquet",
                              "attribution": "out/texts.parquet", "node_verdict": "out/wording2"},
               "raw_record": raw, "narrator_mentions": narrator_spans, "chains": chains,
               "bundle": {"nodes": nodes, "edges": edges}, "network_measures": row,
               "text_attribution": text, "node_verdict": observed.get(gid)}


def build(destination=ROOT, identity_dir=None):
    con = data.views()
    output = []
    evidence = PacketEvidence(con, identity_dir) if identity_dir else None
    biographical = defaultdict(list)
    if identity_dir:
        destination.parent.mkdir(parents=True, exist_ok=True)
        for row in pq.read_table(identity_dir / "entries.parquet", columns=["entry_id", "critics"]).to_pylist():
            for rid in evidence.entry_rids.get(row["entry_id"], ()):
                biographical[rid].append(row)
        classical = {name: {str(r["index"]): r for r in lists.load_list(name)} for name in ("suyuti", "kattani")}
        with (destination.parent / "topic_outcomes.jsonl").open("w", encoding="utf-8") as file:
            for row in topic_outcomes(con, classical):
                file.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    for packet in list_packets(con, identity_dir):
        if evidence and packet["kind"] == "mudallis":
            rawis = [int(row["rawi_id"]) for row in packet["candidates"] if row["rawi_id"]]
            packet["identity_cards"] = evidence.cards(rawis, all_neighbors=True)
        if evidence and packet["kind"] == "conditional":
            rawi = int(packet["review_row"]["rawi_id"])
            hearing, ids = evidence.hearing(rawi, biographical[rawi])
            selected = packet["review_row"]["condition_ids"] or ""
            ids.update(int(r) for r in re.findall(r"[0-9]+", selected))
            edges = [(a, b) for a, b in evidence.classical.edges if a in ids and b in ids]
            packet["identity_cards"] = evidence.cards(ids, edges)
            packet["classical_hearing_passages"] = hearing
        output.append(_path(destination, packet))
    for packet in trace_packets(con, config.load("audit_external")["review"]):
        if evidence:
            rawis = {m["rawi_id"] for m in packet["narrator_mentions"]}
            edges = set()
            for chain in packet["chains"]:
                route = chain["rawis"]
                rawis.update(route)
                edges.update(zip(route, route[1:]))
            packet["identity_cards"] = evidence.cards(rawis, edges)
        output.append(_path(destination, packet))
    destination.mkdir(parents=True, exist_ok=True)
    with (destination / "manifest.jsonl").open("w", encoding="utf-8") as file:
        for row in output:
            file.write(json.dumps(row, sort_keys=True) + "\n")
    print(dict(Counter(row["kind"] for row in output)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--identity", type=Path)
    args = parser.parse_args()
    build(args.output, args.identity)
