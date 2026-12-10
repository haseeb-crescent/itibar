"""Build and validate supplemental chains and their D132 version attribution."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import re
import sys

import networkx as nx
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import config, data, grades, paths
from itibar.chain_decode import Decoder, NarratorIndex, Route, STRONG, extract
from itibar.identity_evidence import ClassicalEvidence
from itibar.text import normalize as N, versions

METHOD = "formula-viterbi-v2"
WORKERS = max(1, int(os.environ.get("ITIBAR_EXTRA_WORKERS", min(10, os.cpu_count() or 1))))
STRENGTH = {"unresolved": 0, "medium": 1, "high": 2}

LINK = pa.struct([
    ("pos", pa.int16()), ("rawi_id", pa.int64()), ("text", pa.string()),
    ("start", pa.int32()), ("end", pa.int32()), ("formula", pa.string()),
    ("confidence", pa.string()), ("margin", pa.float64()), ("candidates", pa.int32()),
    ("corpus_adjacency", pa.bool_()), ("classical_citations", pa.list_(pa.string())),
])
CHAIN_SCHEMA = pa.schema([
    ("sanad_id", pa.int64()), ("hadith_id", pa.int64()), ("book_id", pa.int64()),
    ("group_id", pa.int64()), ("matn_no", pa.int64()), ("matn", pa.string()),
    ("hukum", pa.string()), ("takhrij", pa.int64()), ("max_rank", pa.int64()),
    ("length", pa.int64()), ("rawis", pa.list_(pa.int64())),
    ("hadith_matn_no", pa.int64()), ("links", pa.list_(LINK)),
    ("unresolved_names", pa.list_(pa.string())), ("confidence", pa.string()),
    ("source_scope", pa.string()), ("method", pa.string()), ("parse_status", pa.string()),
    ("chain_start", pa.int32()), ("chain_end", pa.int32()), ("branch_evidence", pa.string()),
    ("speaker", pa.string()), ("speaker_rawi_id", pa.int64()), ("speaker_text", pa.string()),
    ("top_rawi_id", pa.int64()), ("form", pa.string()), ("form_evidence", pa.string()),
    ("ends_companion", pa.bool_()), ("connected", pa.bool_()),
])
VERSION_SCHEMA = pa.schema([
    *versions.SCHEMA, ("source_scope", pa.string()),
    ("chain_position_confidence", pa.list_(pa.struct([
        ("sanad_id", pa.int64()), ("positions", pa.list_(pa.string())),
    ]))),
])


@dataclass(frozen=True, slots=True)
class Record:
    hid: int
    book: int
    no: int
    group: int | None
    type_no: int
    nass: str
    start: int | None
    end: int | None
    matn_no: int | None
    scope: str
    ayas: list[tuple[int, int]]


_RAISED = re.compile(
    r"^(?:(?:قال|انه|انها|عن|سمعت|سمع|رايت|راي|سال|سءل|أن) )*"
    r"(?:رسول الله|النبي|نبي الله|يرفعه|مرفوعا)(?: |$)"
)
_UNNAMED_COMP = re.compile(r"(?:من (?:اصحاب|صحابه) (?:النبي|رسول الله)|صحابي)")
_WRITTEN_BREAK = re.compile(r"(?:^| )(?:(?:حديث )?مرسل(?:ا)?|منقطع(?:ا)?|موضع ارسال|موضع انقطاع)(?: |$)")
_CONTEXT: tuple[Decoder, dict, dict] | None = None


def _routes(rec: Record, index: NarratorIndex) -> list[Route]:
    text = rec.nass
    length = len(text)
    start = rec.start if rec.start is not None and 0 < rec.start < length else None
    if start is not None and not text[start - 1].isspace() and not text[start].isspace():
        # The source offset may land inside the first word of the text.
        while start > 0 and not text[start - 1].isspace():
            start -= 1
    end = rec.end if rec.end is not None and (start or 0) < rec.end <= length else length
    main_bound = start or length
    if not start and main_bound > 3500:
        main_bound = 3500
    routes = extract(text, 0, main_bound, index)
    if not routes and start is not None and start < 50:
        routes = extract(text, 0, min(length, 3500), index)
    # A later chain starts only after the text boundary, with a new explicit formula.
    post_from = end
    if start is not None and length > start:
        post = [t for t in N.tokens(text[start:], base=start) if t.kind == "word" and t.cmp]
        best = next((t.start for t in post if t.cmp in STRONG and (
            t.start >= end
            or (t.cmp.startswith("و") and re.search(r"[.؛]", text[max(start, t.start - 8):t.start]))
        )), None)
        if best is not None:
            post_from = best
    if post_from < length:
        post_routes = extract(text, post_from, length, index)
        routes.extend(post_routes)
    return list(dict.fromkeys(routes))


def _speaker(rec: Record, route: Route, links, index: NarratorIndex) -> dict:
    top = links[-1]
    rawi = top.narrator if top.confidence == "high" else None
    closed = N.normalize_text(rec.nass[top.mention.end:top.mention.end + 180])
    companion = rawi in index.companions or (top.mention.kind == "unnamed" and
                                              bool(_UNNAMED_COMP.search(N.normalize_text(top.mention.text))))
    direct = route.terminal == "prophet" or bool(_RAISED.match(closed))
    form, evidence = "speaker_unconfirmed", "speaker_or_continuity_unconfirmed"
    written = N.normalize_text(rec.nass[:top.mention.end] + " " + closed[:90])
    if _WRITTEN_BREAK.search(written):
        form, evidence = "disconnected", "written_break"
    elif direct and companion:
        form, evidence = "raised_to_prophet", "explicit_prophet_formula"
    elif direct:
        evidence = "prophet_formula_without_companion"
    elif companion and rec.type_no == 2:
        form, evidence = "stopped_at_companion", "companion_top_and_source_form"
    elif rawi and rec.type_no == 3 and 2 <= index.person[rawi].tabaka <= 5:
        form, evidence = "stopped_at_successor", "successor_top_and_source_form"
    speaker = "prophet" if direct else "companion" if companion else "narrator" if rawi else None
    return {
        "speaker": speaker, "speaker_rawi_id": None if direct else rawi,
        "speaker_text": "رسول الله" if direct else top.mention.text,
        "top_rawi_id": rawi, "form": form, "form_evidence": evidence,
        "ends_companion": companion, "connected": False if evidence == "written_break" else None,
    }


def parse_record(rec: Record, decoder: Decoder, tx_context: dict, authors: dict,
                 with_versions: bool) -> tuple[list[dict], list[dict]]:
    routes = _routes(rec, decoder.index)
    rows, links_for_versions, mentions = [], [], {}
    companions = {}
    for j, route in enumerate(routes or [None], 1):
        if j >= 1000:
            raise ValueError(f"Route ID range exhausted on record {rec.hid}")
        sid = -(rec.hid * 1000 + j)
        row = {"sanad_id": sid, "hadith_id": rec.hid, "book_id": rec.book,
               "group_id": rec.group, "hadith_matn_no": rec.matn_no,
               "source_scope": rec.scope, "method": METHOD if decoder.index.classical else "formula-viterbi-v1"}
        if route is None:
            rows.append({**row, "length": 0, "rawis": [], "links": [], "unresolved_names": [],
                         "confidence": "unresolved", "parse_status": "no_chain_formula_or_names",
                         "form": "speaker_unconfirmed", "form_evidence": "no_chain_extracted"})
            continue
        decoded = decoder.decode(rec.book, route)
        rawis = [link.narrator for link in decoded]
        compiler = decoder.compilers.get(rec.book)
        row.update(_speaker(rec, route, decoded, decoder.index))
        support = []
        classical = decoder.index.classical
        for student, link, teacher in zip([compiler, *rawis], decoded, [*rawis[1:], None]):
            rid = link.narrator
            adjacency = (student, rid) in decoder.corpus_links or (rid, teacher) in decoder.corpus_links
            citations = classical.receipts(rid, link.mention.key, student, teacher) if classical and rid else []
            support.append((adjacency, citations))
        row.update({
            "length": len(rawis) + 1, "rawis": [compiler, *rawis],
            "links": [{
                "pos": i, "rawi_id": link.narrator, "text": link.mention.text,
                "start": link.mention.start, "end": link.mention.end, "formula": link.mention.formula,
                "confidence": link.confidence, "margin": link.margin, "candidates": link.candidates,
                "corpus_adjacency": adjacency, "classical_citations": citations,
            } for i, (link, (adjacency, citations)) in enumerate(zip(decoded, support), 1)],
            "unresolved_names": [link.mention.text for link in decoded if link.narrator is None],
            "confidence": min((link.confidence for link in decoded), key=STRENGTH.__getitem__),
            "parse_status": "resolved" if all(rawis) else "partial" if any(rawis) else "names_unresolved",
            "chain_start": route.mentions[0].start, "chain_end": route.mentions[-1].end,
            "branch_evidence": route.branch_evidence,
        })
        rows.append(row)
        if with_versions:
            synthetic = []
            for link in decoded:
                m = link.mention
                mention_id = (link.narrator if link.confidence == "high" else None) or -(m.start + 1)
                mentions[(m.start, m.end, mention_id)] = (mention_id, m.start, m.end)
                synthetic.append(mention_id)
            links_for_versions.append((sid, (compiler or 0, *synthetic)))
            companions[sid] = (row["ends_companion"], row["ends_companion"] and row["top_rawi_id"] is None)

    if not with_versions:
        return rows, []
    tx = versions.Rec(rec.hid, rec.book, rec.no, rec.group, rec.type_no, rec.nass, rec.start, rec.end,
                      [mentions[key] for key in sorted(mentions)], links_for_versions, rec.ayas)
    ctx = {**tx_context, "companion": companions,
           "attribution_gaps": {rid for rid, _, _ in mentions.values() if rid < 0}}
    version_rows = versions.split(tx, ctx)
    confidence_by_id = {row["sanad_id"]: [link["confidence"] for link in row["links"]] for row in rows}
    for v in version_rows:
        v["compiler"] = authors.get(rec.book)
        v["cmp_text"] = " ".join(v["tok_cmp"])
        v["source_scope"] = rec.scope
        # D132 operates on positive narrator identities. Unknown offsets only align spans.
        if (v.get("designated_rawi") or 0) < 0:
            v["designated_rawi"] = None
        if not v["chains"]:
            v["chains"] = [row["sanad_id"] for row in rows if row["parse_status"] == "no_chain_formula_or_names"]
            v["chains_aligned"] = [False] * len(v["chains"])
        v["chain_position_confidence"] = [
            {"sanad_id": sid, "positions": confidence_by_id[sid]} for sid in v["chains"] if sid in confidence_by_id
        ]
    return rows, version_rows


def _work(task):
    batch, with_versions = task
    decoder, ctx, authors = _CONTEXT
    parsed, texts = [], []
    for record in batch:
        chains, version_rows = parse_record(record, decoder, ctx, authors, with_versions)
        parsed.extend(chains)
        texts.extend(version_rows)
    if with_versions:
        chain_names = {row["sanad_id"]: frozenset(
            N.normalize_text(" ".join(link["text"] for link in row["links"])).split()
        ) for row in parsed}
        return parsed, texts, chain_names
    return parsed


def _batches(records, limit=1024):
    batch = []
    for rec in records:
        batch.append(rec)
        if len(batch) >= limit:
            yield batch
            batch = []
    if batch:
        yield batch


def record_rows(con, where: str, scope: str):
    aliases = "NULL::STRUCT(start INTEGER, stop INTEGER)[]"
    if ("hadith_ayas",) in con.sql("SHOW TABLES").fetchall():
        aliases = ('(SELECT list(struct_pack(start := a.start, stop := a."end") ORDER BY a.start, a."end") '
                   'FROM hadith_ayas a WHERE a.hadith_id = h.id)')
    return [Record(hid, bid, no or 0, gid, typ, nass or "", start, end, matn_no, scope,
                   [(span["start"], span["stop"]) for span in (ayas or [])])
            for hid, bid, no, gid, typ, nass, start, end, matn_no, ayas in con.sql(f"""
                SELECT h.id, h.book_id, h.no_inbook, h.group_id, h.type_no, h.nass, h.matn_start,
                       h.matn_end, h.matn_no, {aliases} ayas
                FROM hadiths h WHERE {where} ORDER BY h.book_id, h.no_inbook NULLS FIRST, h.id
            """).fetchall()]


def holdout(con, setting: dict):
    salt = setting["salt"]
    limit = setting["records_per_collection_kind"]
    lookup = {}
    rows = con.sql("""
        SELECT h.id, b.tasnif_no, h.group_id
        FROM hadiths h JOIN books b ON b.id = h.book_id
        WHERE EXISTS (SELECT 1 FROM sanads s JOIN sanad_rawis r ON r.sanad_id=s.id WHERE s.hadith_id=h.id)
    """).fetchall()
    by_kind = defaultdict(list)
    for hid, kind, gid in rows:
        key = sha256(f"{salt}:{hid}".encode()).digest()
        by_kind[kind].append((key, hid, gid))
        lookup[hid] = kind
    chosen = [entry for _, entries in sorted(by_kind.items()) for entry in sorted(entries)[:limit]]
    wanted = {hid for _, hid, _ in chosen}
    groups = {gid for _, _, gid in chosen if gid is not None}
    excluded = wanted | {hid for hid, _, gid in rows if gid in groups}
    return wanted, excluded, lookup


def realistic_exclusion(con, wanted, text_path=None):
    """Exclude exact recorded routes and the connected families of D133 copies."""
    text_path = text_path or versions.out_path()
    con.execute("CREATE OR REPLACE TEMP TABLE extra_seed AS SELECT unnest(?::BIGINT[]) AS id",
                [sorted(wanted)])
    exact = {row[0] for row in con.sql("""
        WITH chains AS (
            SELECT s.id, s.hadith_id, list(sr.rawi_id ORDER BY sr.pos) chain
            FROM sanads s JOIN sanad_rawis sr ON s.id=sr.sanad_id
            GROUP BY s.id, s.hadith_id
        ), selected AS (
            SELECT DISTINCT chain FROM chains JOIN extra_seed ON extra_seed.id=chains.hadith_id
        )
        SELECT DISTINCT hadith_id FROM chains JOIN selected USING (chain)
    """).fetchall()}
    con.read_parquet(str(text_path)).create_view("extra_copy_versions", replace=True)
    copies = defaultdict(set)
    for later, earlier in con.sql("""
        SELECT DISTINCT child.hadith_id, parent.hadith_id FROM extra_copy_versions child
        JOIN extra_copy_versions parent ON parent.version_id=child.copy_of
    """).fetchall():
        copies[later].add(earlier)
        copies[earlier].add(later)
    family = set(wanted)
    queue = deque(sorted(family))
    while queue:
        for related in copies.get(queue.popleft(), set()) - family:
            family.add(related)
            queue.append(related)
    return exact | family


def position_roles(length):
    roles = [{"middle"} for _ in range(length)]
    if length:
        roles[0] = {"compiler_teacher"}
        if length == 1:
            roles[-1].add("speaker")
        else:
            roles[-1] = {"speaker"}
    return roles


def summarize_positions(rows):
    result = {}
    for role in ("speaker", "compiler_teacher", "middle"):
        result[role] = {
            "precision": interval(rows, lambda row: row[f"{role}_matched"],
                                  lambda row: row[f"{role}_named"], one_sided=True),
            "recall": interval(rows, lambda row: row[f"{role}_matched"], lambda row: row[f"{role}_expected"]),
        }
    return result


def strip_compiler(rawis, book, decoder: Decoder):
    rawis = tuple(rawis)
    if (rawis and decoder.transmitters.get(book) == rawis[0] and
            len(rawis) > 1 and decoder.compilers.get(book) == rawis[1]):
        return rawis[2:]
    # The source's position 0 convention is how its text layer defines the route.
    return rawis[1:]


def _matches(predicted, actual):
    lengths = np.zeros((len(predicted) + 1, len(actual) + 1), dtype=np.int16)
    for i, p in enumerate(predicted, 1):
        for j, a in enumerate(actual, 1):
            lengths[i, j] = lengths[i - 1, j - 1] + 1 if p == a and p else max(
                lengths[i - 1, j], lengths[i, j - 1])
    i, j = len(predicted), len(actual)
    positions = []
    while i and j:
        if predicted[i - 1] is not None and predicted[i - 1] == actual[j - 1]:
            positions.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif lengths[i - 1, j] >= lengths[i, j - 1]:
            i -= 1
        else:
            j -= 1
    return positions


def comparison(rows, truth, ambiguous):
    predicted = [row["links"] for row in rows if row["links"]]
    actual_roles = [[roles for r, roles in zip(chain, position_roles(len(chain))) if r not in ambiguous]
                    for chain in truth]
    actual = [tuple(r for r in chain if r not in ambiguous) for chain in truth]
    predicted_roles = [position_roles(len(route)) for route in predicted]
    by_position = {f"{role}_{metric}": 0 for role in ("speaker", "compiler_teacher", "middle")
                   for metric in ("expected", "named", "matched")}
    for roles in actual_roles:
        for labels in roles:
            for label in labels:
                by_position[f"{label}_expected"] += 1
    for route, roles in zip(predicted, predicted_roles):
        for link, labels in zip(route, roles):
            if link["rawi_id"] is not None and link["confidence"] == "high":
                for label in labels:
                    by_position[f"{label}_named"] += 1
    pred_ids = [tuple(link["rawi_id"] for link in route) for route in predicted]
    graph = nx.Graph()
    alignments = {}
    for i, p in enumerate(pred_ids):
        for j, a in enumerate(actual):
            matched = _matches(p, a)
            if matched:
                alignments[i, j] = matched
                graph.add_edge(("p", i), ("t", j), weight=len(matched))
    matching = nx.max_weight_matching(graph)
    hits = Counter()
    for left, right in sorted(tuple(sorted(edge)) for edge in matching):
        i, j = left[1], right[1]
        for p, a in alignments[i, j]:
            band = predicted[i][p]["confidence"]
            hits[band] += 1
            if band == "high":
                for label in predicted_roles[i][p] & actual_roles[j][a]:
                    by_position[f"{label}_matched"] += 1
    totals = Counter(link["confidence"] for route in predicted for link in route
                     if link["rawi_id"] is not None)
    statuses = Counter(row["confidence"] for row in rows)
    exact = bool(actual) and Counter(pred_ids) == Counter(actual) and all(
        not (None in route or not route) for route in pred_ids)
    return {
        "expected": sum(map(len, actual)), "high_named": totals["high"], "high_matched": hits["high"],
        "medium_named": totals["medium"], "medium_matched": hits["medium"],
        "unresolved": sum(link["rawi_id"] is None for route in predicted for link in route),
        "exact": exact, "record_confidence": min(statuses, key=STRENGTH.__getitem__),
        "predicted_routes": len(pred_ids), "expected_routes": len(actual), **by_position,
    }


def interval(rows, numerator, denominator, *, one_sided=False):
    pairs = np.asarray([(numerator(row), denominator(row)) for row in rows], dtype=np.int64)
    if not len(pairs) or not pairs[:, 1].sum():
        return {"success": 0, "total": 0, "est": None, "lo": None, "hi": None}
    n, d = pairs.sum(axis=0)
    rng = np.random.default_rng(48192)
    ratios = []
    for start in range(0, 1000, 20):
        draws = pairs[rng.integers(0, len(pairs), size=(20, len(pairs)))].sum(axis=1)
        ratios.extend(x / y for x, y in draws if y)
    lo, hi = np.quantile(ratios, (0.05 if one_sided else 0.025, 0.975))
    return {"success": int(n), "total": int(d), "est": float(n / d), "lo": float(lo), "hi": float(hi)}


def summarize(rows, setting):
    tables = {}
    for key in ["all", *sorted({row["collection_kind"] for row in rows})]:
        group = rows if key == "all" else [row for row in rows if row["collection_kind"] == key]
        metrics = {"records": len(group), "exact": {}, "precision": {}, "recall": {}}
        for level in ("all", "high", "medium", "unresolved"):
            cohort = group if level == "all" else [row for row in group if row["record_confidence"] == level]
            metrics["exact"][level] = interval(cohort, lambda r: int(r["exact"]), lambda _: 1)
            bands = ("high", "medium") if level == "all" else (level,)
            count = lambda row, field: sum(row.get(f"{band}_{field}", 0) for band in bands)
            metrics["precision"][level] = interval(group, lambda r: count(r, "matched"),
                                                    lambda r: count(r, "named"), one_sided=level == "high")
            metrics["recall"][level] = interval(group, lambda r: count(r, "matched"), lambda r: r["expected"])
        tables[str(key)] = metrics
    hi = tables["all"]["precision"]["high"]
    n_records = sum(row["high_named"] > 0 for row in rows)
    return {"metrics": tables, "high_confidence_records": n_records, "bar_passes": bool(
        hi["total"] and n_records >= setting["high_confidence_record_min"]
        and hi["est"] >= setting["high_confidence_link_precision_min"]
        and hi["lo"] >= setting["high_confidence_link_precision_lower_95_min"]
    )}


def _ctx(con, excluded, cfg, classical=None):
    index = NarratorIndex(con, classical)
    decoder = Decoder(index, con, excluded, cfg["confidence"])
    scale = grades.load()
    ctx = {"gaps": set(), "is_comp": index.companions.__contains__, "is_comp_ids": index.companions,
           "companion": {}}
    authors = dict(con.sql("SELECT id, author_name FROM books").fetchall())
    return decoder, ctx, authors, set(scale.placeholders)


def validate(mode="strict", with_identity=True):
    global _CONTEXT
    cfg = config.load("audit_external")
    con = data.views()
    wanted, excluded, kind = holdout(con, cfg["holdout"])
    con.execute("CREATE TEMP TABLE extra_wanted AS SELECT unnest(?::BIGINT[]) id", [sorted(wanted)])
    records = record_rows(con, "h.id IN (SELECT id FROM extra_wanted)", "holdout")
    if mode == "realistic":
        excluded = realistic_exclusion(con, wanted)
    classical = ClassicalEvidence() if with_identity else None
    decoder, ctx, authors, placeholders = _ctx(con, excluded, cfg, classical)
    _CONTEXT = (decoder, ctx, authors)
    expected = defaultdict(list)
    for hid, book, rawis in con.sql("""
        SELECT h.id, h.book_id, list(sr.rawi_id ORDER BY sr.pos)
        FROM extra_wanted w JOIN hadiths h USING (id)
        JOIN sanads s ON s.hadith_id=h.id JOIN sanad_rawis sr ON sr.sanad_id=s.id
        GROUP BY h.id, h.book_id, s.id ORDER BY h.id, s.id
    """).fetchall():
        expected[hid].append(strip_compiler(rawis, book, decoder))
    con.close()
    rows = []
    predictions = []
    batches = list(_batches(records, limit=128))
    with mp.get_context("fork").Pool(min(6, WORKERS)) as pool:
        for i, chains_batch in enumerate(pool.imap(_work, ((b, False) for b in batches))):
            by_hadith = defaultdict(list)
            for chain in chains_batch:
                by_hadith[chain["hadith_id"]].append(chain)
            for rec in batches[i]:
                chains = by_hadith[rec.hid]
                comparison_row = comparison(chains, expected[rec.hid], placeholders)
                rows.append({"hadith_id": rec.hid, "collection_kind": kind[rec.hid], **comparison_row})
                predictions.extend(chains)
            if (i + 1) % 10 == 0:
                print(f"Holdout: {len(rows):,}/{len(records):,} records", flush=True)
    summary = summarize(rows, cfg["holdout"])
    summary["excluded_training_records"] = len(excluded)
    summary["holdout"] = mode
    summary["with_identity"] = with_identity
    count = sum(row["high_named"] for row in rows)
    summary["d199_link_bar"] = bool(count and sum(row["high_matched"] for row in rows) / count >= 0.95)
    summary["positions"] = summarize_positions(rows)
    suffix = "" if mode == "strict" and not with_identity else f"_{mode}" + ("" if with_identity else "_baseline")
    paths.OUT_DIR.mkdir(parents=True, exist_ok=True)
    (paths.OUT_DIR / f"chains_extra_validation{suffix}.json").write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    _write(paths.OUT_DIR / f"chains_extra_holdout{suffix}.parquet", predictions, CHAIN_SCHEMA)
    _write(paths.OUT_DIR / f"chains_extra_holdout_scores{suffix}.parquet", rows)
    print(f"Holdout: {len(rows)} records, high-confidence precision {summary['metrics']['all']['precision']['high']}")


def _write(path: Path, rows: list[dict], schema: pa.Schema | None = None):
    temp = path.with_suffix(".parquet.tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), temp, compression="zstd")
    temp.replace(path)


def build(workers=4, with_identity=True):
    global _CONTEXT
    cfg = config.load("audit_external")
    con = data.views()
    baseline = versions.out_path()
    if not baseline.is_file():
        raise FileNotFoundError(f"Run make text before supplemental chains: {baseline}")
    con.read_parquet(str(baseline)).create_view("extra_baseline")
    con.execute("""CREATE TEMP TABLE extra_parsed AS
        SELECT DISTINCT s.hadith_id FROM sanads s JOIN sanad_rawis r ON r.sanad_id=s.id""")
    records = record_rows(con, "NOT EXISTS (SELECT 1 FROM extra_parsed p WHERE p.hadith_id=h.id)",
                          "no_source_chain")
    records.extend(record_rows(con, """h.id IN (SELECT hadith_id FROM extra_baseline WHERE len(chains)=0)
                  AND h.id IN (SELECT hadith_id FROM extra_parsed)""", "text_unaligned"))
    records.sort(key=lambda r: (r.book, r.no, r.hid))
    classical = ClassicalEvidence() if with_identity and (paths.OUT_DIR / "identity" / "cards.parquet").exists() else None
    decoder, ctx, authors, _ = _ctx(con, set(), cfg, classical)
    _CONTEXT = (decoder, ctx, authors)
    con.close()
    counts = Counter()
    base_cols = ["version_id", "hadith_id", "no_inbook", "book_id", "group_id", "block", "kind",
                 "tok_cmp", "chains", "ref_family", "ref_named"]
    requested = {rec.hid for rec in records}
    chains_path = paths.OUT_DIR / "chains_extra.parquet"
    texts_path = paths.OUT_DIR / "versions_extra.parquet"
    chains_tmp = chains_path.with_suffix(".parquet.tmp")
    texts_tmp = texts_path.with_suffix(".parquet.tmp")
    from itertools import groupby
    version_buffer = []
    chain_names = {}
    current_book = records[0].book if records else 0

    def flush_versions(writer, book):
        # Existing versions provide context for a nearby cross-record reference (D127).
        prior = pq.read_table(baseline, columns=base_cols, filters=[("book_id", "=", book)]).to_pylist()
        versions.resolve(version_buffer + [v for v in prior if v["hadith_id"] not in requested], chain_names)
        writer.write_table(pa.Table.from_pylist(version_buffer, schema=VERSION_SCHEMA))
        version_buffer.clear()
        chain_names.clear()

    with ExitStack() as stack:
        writer = stack.enter_context(pq.ParquetWriter(chains_tmp, CHAIN_SCHEMA, compression="zstd"))
        tx_writer = stack.enter_context(pq.ParquetWriter(texts_tmp, VERSION_SCHEMA, compression="zstd"))
        batches = ((batch, True) for batch in _batches(records))
        if workers > 1:
            pool = stack.enter_context(mp.get_context("fork").Pool(workers))
            results = pool.imap(_work, batches, chunksize=1)
        else:
            results = map(_work, batches)
        seen = 0
        for rows, texts, names in results:
            writer.write_table(pa.Table.from_pylist(rows, schema=CHAIN_SCHEMA))
            for row in rows:
                counts[row["source_scope"], row["parse_status"]] += 1
            for bid, b_rows in groupby(texts, key=lambda v: v["book_id"]):
                if bid != current_book:
                    flush_versions(tx_writer, current_book)
                    current_book = bid
                version_buffer.extend(b_rows)
                chain_names.update(names)
            seen += len({row["hadith_id"] for row in rows})
            if seen % 4096 == 0 or seen == len(records):
                print(f"Supplemental chains: {seen:,}/{len(records):,} records", flush=True)
        if version_buffer:
            flush_versions(tx_writer, current_book)
    chains_tmp.replace(chains_path)
    texts_tmp.replace(texts_path)
    print(f"{len(records):,} records. Chain rows: {dict(sorted(counts.items()))}")


if __name__ == "__main__":
    if "validate" in sys.argv[1:]:
        validate("realistic" if "--realistic" in sys.argv else "strict", "--baseline" not in sys.argv)
    else:
        build(workers=1 if "--serial" in sys.argv[1:] else WORKERS, with_identity="--baseline" not in sys.argv)
