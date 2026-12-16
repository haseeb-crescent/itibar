"""D258: select English for the reader, with a bounded Go-only repair pass."""
import json
import re
import sqlite3
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import opencode_go as go, translate as tr
from itibar.opencode_go import PRIMARY, SECOND
from itibar.saying_agreement import CUTOFF, display, readings, screen, similarities
from itibar.saying_english import KINDS, sources

# Historical receipts only. No grader is invoked on import.
HISTORICAL_MODEL = "gpt-6.3-astra"
HISTORICAL_PROMPTS = {"opening": "5b7afeed6d6c", "text": "d52d61136545"}


def prior_decisions(work):
    path = work / "verdicts.db"
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        decisions = {}
        for digest, raw in db.execute("SELECT digest, decision FROM verdicts"):
            d = json.loads(raw)
            if d["key"] in decisions or d["choice"] not in ("deepseek", "ember", "fixed"):
                raise ValueError("Invalid historical verdict")
            decisions[d["key"]] = dict(d, digest=digest)
        return decisions


def repair(rows, todo, work, retry):
    """Persist each completed batch before comparing. Never repeat a completed retry."""
    path = work / "repairs"
    path.mkdir(exist_ok=True)
    jobs = []
    for kind in KINDS:
        keys = [r["key"] for r in rows if r["kind"] == kind and r["retry"]]
        for start in range(0, len(keys), 10):
            batch = [(k, todo[kind][k]) for k in keys[start:start + 10]]
            target = path / (tr.sha(go.payload(kind, batch)) + ".json")
            jobs.append((kind, batch, target))
    pending = [j for j in jobs if not j[2].exists()]
    if pending:
        if not retry:
            raise ValueError("Repair calls pending. Select --retry ember or --retry deepseek.")
        model = {"ember": SECOND, "deepseek": PRIMARY}[retry]
        go.catalog()
        if model == SECOND:
            go.require_free_ember()
        cwd = go.configure(path, model)
        stop = threading.Event()

        def turn(job):
            kind, batch, target = job
            if stop.is_set():
                return
            try:
                result = go.request(model, kind, batch, stop, cwd)
                if result is None:
                    return
                served, items = result
            except (ValueError, KeyError, TypeError):
                # A malformed second answer cannot qualify for display.
                served, items = model, []
            except BaseException:
                stop.set()
                raise
            tmp = target.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(model=served, items=items, created=date.today().isoformat())))
            tmp.replace(target)

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(turn, pending))

    retries = {}
    for kind, batch, target in jobs:
        response = json.loads(target.read_text())
        model = response["model"]
        if model not in go.ROUTES:
            raise ValueError("Unexpected repair model")
        allowed = dict(batch)
        for item in response["items"]:
            key = item["key"]
            source = allowed[key][0]
            if key != item["source_sha"] or tr.sha(source) != key or not item["en"].strip():
                raise ValueError(key)
            retries[key] = dict(key=key, source_sha=key, source=source, en=display(item["en"].strip()),
                                model=model, created=response["created"], producer="cli:opencode-go:retry",
                                prompt_sha=tr.prompt_sha(kind))
    return retries


ORIGINAL_OPENINGS = {"7bf4532f87ab87de", "733bc22d11c744df"}
ARABIC_ONLY = "f7b8af1fe226edfa"


def reader_text(en):
    """Drop separators carried over from the chain, preserving paired quotes and brackets."""
    en = re.sub(r"^[\s,:;./…—–،؛-]+", "", en)
    for i, letter in enumerate(en):
        if letter.isupper() or letter.islower():
            return en[:i] + letter.upper() + en[i + 1:]
    return en


def choose(rows, data, decisions, retries, work, corrections=None):
    """Keep the original screen scores even when a saved decision controls display."""
    corrections = corrections or {}
    best = {r["key"]: r["retry_similarity"] for r in rows if r.get("retry_similarity") is not None}
    inputs, keys = [], []
    for k, item in retries.items():
        if k in best:
            continue
        for model in go.ROUTES:
            if (model, k) in data:
                keys.append(k)
                inputs.append((item["en"], data[model, k]["en"]))
    if inputs:
        for k, score in zip(keys, similarities(inputs, work), strict=True):
            best[k] = max(score, best.get(k, -1))
    selected = {}
    for row in rows:
        kind, key = row["kind"], row["key"]
        a, b = data.get((PRIMARY, key)), data.get((SECOND, key))
        d = decisions.get(key)
        pick = a or b
        if d:
            if not (a and b):
                raise ValueError(f"Missing historical readings for {key}")
            if d["choice"] == "ember":
                pick = b
            elif d["choice"] == "fixed":
                pick = dict(a, en=display(d["en"].strip()), producer="codex:referee", model=HISTORICAL_MODEL,
                            prompt_sha=HISTORICAL_PROMPTS[kind])
        elif kind == "opening" and key in ORIGINAL_OPENINGS:
            pick = data[PRIMARY, key]
        elif kind == "opening" and key == ARABIC_ONLY:
            pick = None
        elif key in corrections:
            pick = corrections[key]
        elif row["retry"]:
            retry = retries.get(key)
            recovered = (kind == "text" and row.get("word_ratio") is not None and row["word_ratio"] < .7
                         and retry and len(retry["en"].split()) / max(1, len(retry["source"].split())) >= .7)
            pick = retry if recovered or best.get(key, -1) >= CUTOFF[kind] else None
        row["retry_similarity"] = best.get(key)
        if pick and kind == "text":
            pick = dict(pick, en=reader_text(pick["en"]))
        if pick:
            if not pick["en"] or pick["source_sha"] != key or tr.sha(pick["source"]) != key:
                raise ValueError(key)
            selected[key] = pick
        row.update(verdict=d["choice"] if d else None, verdict_digest=d["digest"] if d else None,
                   model=pick["model"] if pick else None, retry_model=retries.get(key, {}).get("model"))
    return selected


def store(rows, data, decisions, retries, selected, root):
    checks, unsure = [], []
    tables = {kind: tr.read("saying_" + kind, root) for kind in KINDS}
    extra = {"saying_deepseek": [], "saying_ember": [], "saying_retries": [], "agreement": rows}
    for r in rows:
        kind, key = r["kind"], r["key"]
        name = "saying_" + kind
        for table, item in (("saying_deepseek", data.get((PRIMARY, key))),
                            ("saying_ember", data.get((SECOND, key))), ("saying_retries", retries.get(key))):
            if item:
                extra[table].append(dict(item, kind=kind))
        if key in selected:
            tables[kind][key] = selected[key]
        else:
            reason = "no valid translation" if not r["retry"] else "retry failed similarity or validation"
            unsure.append(dict(kind=name, key=key, reason=reason))
        if key in decisions:
            d = decisions[key]
            choice = d["choice"]
            checks.append(dict(kind=name, key=key, source_sha=key, verdict="ok" if choice == "deepseek" else "wrong",
                               problem=choice + ": " + d["reason"], fixed=choice != "deepseek"))
            if d["unsure"].strip():
                unsure.append(dict(kind=name, key=key, reason=d["unsure"].strip()))

    with TemporaryDirectory(dir=root) as scratch:
        stage = Path(scratch)
        for kind, items in tables.items():
            tr.write("saying_" + kind, items, stage)
        for name, items in extra.items():
            if not items:
                continue
            file = root / (name + ".parquet")
            prior = {r["key"]: r for r in pq.read_table(file).to_pylist()} if file.exists() else {}
            prior.update({r["key"]: r for r in items})
            pq.write_table(pa.Table.from_pylist(list(prior.values())), stage / file.name, compression="zstd")
        for name in ("checks.parquet", "unsure.jsonl"):
            if (root / name).exists():
                (stage / name).write_bytes((root / name).read_bytes())
        check_file = stage / "checks.jsonl"
        check_file.write_text("".join(json.dumps(r) + "\n" for r in checks))
        tr.record_checks(check_file, HISTORICAL_MODEL, stage)
        check_file.unlink()
        with (stage / "unsure.jsonl").open("a") as f:
            for item in unsure:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
        for file in stage.iterdir():
            file.replace(root / file.name)


def reselect(work, root=tr.DIR):
    """Replay the release from the original readings without changing any raw receipt."""
    def table(name):
        return pq.read_table(root / (name + ".parquet")).to_pylist()

    rows = table("agreement")
    data = {(r["model"], r["key"]): r for name in ("saying_deepseek", "saying_ember") for r in table(name)}
    retries = {r["key"]: r for r in table("saying_retries")}
    corrections = {r["key"]: r for r in table("saying_corrections")}
    decisions = prior_decisions(work)
    for row in rows:
        decision = decisions.get(row["key"], {})
        if (row["verdict_digest"], row["verdict"]) != (decision.get("digest"), decision.get("choice")):
            raise ValueError(f"Historical decision mismatch for {row['key']}")
    selected = choose(rows, data, decisions, retries, work, corrections)
    withheld = [r for r in rows if r["key"] not in selected]
    if [r["key"] for r in withheld] != [ARABIC_ONLY]:
        raise ValueError("Unexpected omissions in D258 replay")
    with TemporaryDirectory(dir=root) as scratch:
        stage = Path(scratch)
        for kind in KINDS:
            items = {r["key"]: selected[r["key"]] for r in rows if r["kind"] == kind and r["key"] in selected}
            tr.write("saying_" + kind, items, stage)
        pq.write_table(pa.Table.from_pylist(rows), stage / "agreement.parquet", compression="zstd")
        with (stage / "unsure.jsonl").open("w") as out:
            for line in (root / "unsure.jsonl").read_text().splitlines():
                item = json.loads(line)
                if item["kind"].startswith("saying_") and item["reason"] in (
                        "retry failed similarity or validation", "Arabic only after review"):
                    continue
                print(line, file=out)
            print(json.dumps(dict(kind="saying_opening", key=ARABIC_ONLY, reason="Arabic only after review")), file=out)
        for file in stage.iterdir():
            file.replace(root / file.name)
    return Counter(r["model"] or "Arabic" for r in rows)


def import_sayings(work, retry=None, root=tr.DIR):
    todo, summary = sources(root=root)
    # Re-running an import must not start a second attempt for a withheld
    # source merely because it is intentionally absent from the reader.
    agreement = root / "agreement.parquet"
    if agreement.exists():
        for row in pq.read_table(agreement, columns=["kind", "key", "retry"]).to_pylist():
            if row["retry"]:
                todo[row["kind"]].pop(row["key"], None)
    data = readings(todo, work)
    if not data:
        return summary
    rows = screen(todo, data, work)
    if any(r["flag"] == "missing" for r in rows):
        skipped = work / "skipped.txt"
        allowed = set(skipped.read_text().splitlines()) if skipped.exists() else set()
        unknown = [r["key"] for r in rows if r["flag"] == "missing" and r["key"] not in allowed]
        if unknown:
            raise ValueError(f"{len(unknown)} sources without a reading or explicit skip")
    decisions = prior_decisions(work)
    print("Flags", Counter(r["flag"] for r in rows), "retry", sum(r["retry"] for r in rows), flush=True)
    retries = repair(rows, todo, work, retry)
    selected = choose(rows, data, decisions, retries, work)
    current, _ = sources(root=root)
    for kind, entries in todo.items():
        if any(current[kind].get(k) != v for k, v in entries.items()):
            raise ValueError("Saying sources changed during import")
    store(rows, data, decisions, retries, selected, root)
    return dict(shipped=Counter(r["model"] or "Arabic" for r in rows), retries=len(retries),
                accepted=sum(r["retry"] and r["model"] is not None for r in rows))
