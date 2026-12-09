"""Prepare and score the blind target sample registered in D199."""

from collections import Counter, defaultdict
from hashlib import sha256
import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq

from itibar import data, paths
from itibar.chains_extra import comparison, summarize_positions
from itibar.chain_decode import name_key
from itibar.identity import write_jsonl


ROOT = paths.OUT_DIR / "identity"
LABELS = paths.ROOT / "identity" / "judgments"
STRATA = ("abd_al_razzaq", "ibn_abi_shayba", "commentaries", "histories", "renunciation_manners")
COUNT = 60
CANDIDATES = 100


def sample(con, limit=CANDIDATES):
    candidates = defaultdict(list)
    for hid, stratum in con.sql("""
        WITH eligible AS (
            SELECT h.id, CASE
                WHEN b.id=61 THEN 'abd_al_razzaq'
                WHEN b.id=62 THEN 'ibn_abi_shayba'
                WHEN b.tasnif='تفسير قرآن' THEN 'commentaries'
                WHEN b.tasnif='تراجم وتواريخ' THEN 'histories'
                WHEN b.tasnif IN ('زهد ورقائق', 'أخلاق') THEN 'renunciation_manners'
            END stratum
            FROM hadiths h JOIN books b ON b.id=h.book_id
            WHERE NOT EXISTS (SELECT 1 FROM sanads s JOIN sanad_rawis sr ON sr.sanad_id=s.id WHERE s.hadith_id=h.id)
        )
        SELECT id,stratum FROM eligible WHERE stratum IS NOT NULL
    """).fetchall():
        order = sha256(f"itibar:identity-target:v1:{hid}".encode()).digest()
        candidates[stratum].append((order, hid))
    return [(stratum, rank, hid) for stratum in STRATA
            for rank, (_, hid) in enumerate(sorted(candidates[stratum])[:limit], 1)]


def prepare(destination=ROOT):
    destination.mkdir(parents=True, exist_ok=True)
    with data.views() as con:
        cohort = sample(con)
        con.execute("CREATE TEMP TABLE target_wanted AS SELECT unnest(?::BIGINT[]) id",
                    [[hid for _, _, hid in cohort]])
        sources = {r["id"]: r for r in con.sql("""
            SELECT h.id, h.no_inbook, h.page_no, h.nass, b.id book_id, b.name book,
                   b.author_name compiler, b.author_death_year compiler_death
            FROM target_wanted JOIN hadiths h USING (id) JOIN books b ON b.id=h.book_id
        """).to_arrow_table().to_pylist()}
    write_jsonl(destination / "target_candidates.jsonl", (
        {"stratum": stratum, "sample_rank": rank, **sources[hid]} for stratum, rank, hid in cohort
    ))


def checked_cohort(candidates, labels):
    counts = Counter()
    accepted = []
    excluded = []
    for candidate in candidates:
        hid, stratum = candidate["id"], candidate["stratum"]
        if counts[stratum] == COUNT:
            continue
        row = labels.get(hid)
        if row is None:
            raise ValueError(f"D199 blind eligibility judgment missing for {hid}")
        if row["eligibility"] == "prophetic_only":
            excluded.append(hid)
        elif row["eligibility"] == "target":
            accepted.append(row)
            counts[stratum] += 1
        else:
            raise ValueError(f"Invalid eligibility judgment on {hid}")
    if any(counts[stratum] != COUNT for stratum in STRATA):
        raise ValueError(f"D199 target is incomplete: {dict(counts)}")
    return accepted, excluded


def target_identity_packets(directory, candidates, transcriptions):
    """Attach classical candidates to the blind transcription before scoring predictions."""
    records = {row["id"]: row for row in candidates}
    chosen, _ = checked_cohort(records.values(), {row["id"]: row for row in transcriptions})
    names = {name_key(span) for row in chosen for route in row["normalized_written_routes"] for span in route}
    names.update(name_key(records[row["id"]]["compiler"] or "") for row in chosen)
    names.discard(())
    forms = defaultdict(dict)
    for row in pq.read_table(directory / "names.parquet", columns=["entry_id", "key", "kind"]).to_pylist():
        key = tuple(row["key"].split())
        if key in names:
            eid = row["entry_id"]
            explicit = row["kind"] not in {"prefix", "patronymic", "nisba"}
            forms[key][eid] = max(explicit, forms[key].get(eid, False))
    cols = ["entry_id", "full_name", "citation", "death_years", "locations", "generation", "book_codes", "nisbas"]
    biographies = {row["entry_id"]: row for row in pq.read_table(
        directory / "entries.parquet", columns=cols,
    ).to_pylist()}
    for eid, biography in biographies.items():
        for form in biography["nisbas"]:
            key = name_key(form)
            if key in names:
                forms[key].setdefault(eid, False)
    projections = defaultdict(list)
    for row in pq.read_table(directory / "links.parquet", columns=["entry_id", "rawi_id", "confidence"]).to_pylist():
        if row["rawi_id"] is not None:
            projections[row["entry_id"]].append({"rawi_id": row["rawi_id"], "confidence": row["confidence"]})
    up, down = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    cols = ["student", "teacher", "source_entry", "written", "citation"]
    for row in pq.read_table(directory / "teachers_students.parquet", columns=cols).to_pylist():
        student, teacher = row["student"], row["teacher"]
        if student and teacher:
            claim = {key: row[key] for key in cols[2:]}
            up[student][teacher].append(claim)
            down[teacher][student].append(claim)

    def position(written, lower, upper):
        options = []
        for eid, explicit in forms[name_key(written)].items():
            students = [r for neighbor in sorted(down[eid].keys() & lower) for r in down[eid][neighbor]]
            teachers = [r for neighbor in sorted(up[eid].keys() & upper) for r in up[eid][neighbor]]
            options.append({**biographies[eid], "name_form_attested": explicit, "proposed_corpus_links": projections[eid],
                            "student_evidence": students, "teacher_evidence": teachers})
        options.sort(key=lambda row: (-bool(row["student_evidence"]) - bool(row["teacher_evidence"]),
                                      not row["name_form_attested"], row["entry_id"]))
        return {"written": written, "candidates": options[:12], "candidate_count": len(options)}

    for row in chosen:
        record = records[row["id"]]
        routes = []
        for route in row["normalized_written_routes"]:
            sequence = [record["compiler"] or "", *route, ""]
            keys = [forms[name_key(written)].keys() for written in sequence]
            routes.append([position(written, keys[i], keys[i + 2]) for i, written in enumerate(route)])
        yield {**record, "routes": routes}


def score(candidate_path=ROOT / "target_candidates.jsonl", label_path=LABELS / "target_codex.jsonl",
          chain_path=paths.OUT_DIR / "chains_extra.parquet"):
    with label_path.open(encoding="utf-8") as source:
        labels = {}
        for line in source:
            row = json.loads(line)
            if row["id"] in labels:
                raise ValueError(f"Duplicate judgment for {row['id']}")
            labels[row["id"]] = row
    with candidate_path.open(encoding="utf-8") as source:
        chosen, excluded = checked_cohort(map(json.loads, source), labels)
    predictions = defaultdict(list)
    ids = [row["id"] for row in chosen]
    for row in pq.read_table(chain_path, filters=[("hadith_id", "in", ids)]).to_pylist():
        predictions[row["hadith_id"]].append(row)

    scores = []
    label_counts = Counter()
    for label in chosen:
        gold = []
        if "routes" not in label or not label.get("reason"):
            raise ValueError(f"Target record {label['id']} needs a completed judgment and reason")
        for route in label["routes"]:
            expected = []
            for position in route:
                state = position["status"]
                rid = position["rawi_id"]
                if (state not in {"settled", "classical_only", "ambiguous", "ungradable"} or
                        (state == "settled") != isinstance(rid, int) or
                        not position.get("written") or not position.get("reason") or
                        state in {"settled", "classical_only"} and not position.get("citation")):
                    raise ValueError(f"Incomplete identity judgment on target record {label['id']}")
                label_counts[state] += 1
                expected.append(rid if state == "settled" else None)
            if expected:
                gold.append(tuple(expected))
        scores.append(comparison(predictions[label["id"]] or [{"confidence": "unresolved", "links": []}],
                                 gold, {None}))
    positions = summarize_positions(scores)
    high = sum(row["high_named"] for row in scores)
    correct = sum(row["high_matched"] for row in scores)
    speaker = positions["speaker"]["precision"]
    result = {"sample": ids, "exclusions": excluded, "label_status": dict(label_counts),
              "high_precision": correct / high if high else None, "high_predictions": high,
              "positions": positions, "link_bar": bool(high and correct / high >= 0.95),
              "speaker_bar": bool(speaker["total"] and speaker["est"] >= 0.97)}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="prepare", choices=["prepare", "packets", "score"])
    parser.add_argument("--labels", type=Path, default=LABELS / "target_codex.jsonl")
    parser.add_argument("--chains", type=Path, default=paths.OUT_DIR / "chains_extra.parquet")
    parser.add_argument("--output", type=Path, default=ROOT / "target_score.json")
    args = parser.parse_args()
    if args.action == "score":
        result = score(label_path=args.labels, chain_path=args.chains)
        text = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        args.output.write_text(text, encoding="utf-8")
        print(text, end="")
    elif args.action == "packets":
        with (ROOT / "target_candidates.jsonl").open(encoding="utf-8") as candidates, (
            LABELS / "target_transcribed_codex.jsonl"
        ).open(encoding="utf-8") as transcriptions:
            write_jsonl(ROOT / "target_identity_packets.jsonl",
                        target_identity_packets(ROOT, map(json.loads, candidates), map(json.loads, transcriptions)))
    else:
        prepare()
