"""D258. Local comparisons of the English readings, independent of the research outputs."""
import json
import math
import os
import re
import sqlite3
import subprocess
from contextlib import closing

from itibar import paths, translate as tr
from itibar.opencode_go import PRIMARY, SECOND

CUTOFF = {"opening": .85, "text": .90}


def display(text):
    # A few JSON results have a second layer of escaped Unicode.
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16))
                  if not 0xD800 <= int(m[1], 16) <= 0xDFFF else m[0], text)


def readings(todo, work):
    result = {}
    with closing(sqlite3.connect((work / "readings.db").resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for kind, entries in todo.items():
            prompt = tr.prompt_sha(kind)
            rows = db.execute("SELECT digest,en,created,model FROM readings WHERE kind=? AND prompt=?", (kind, prompt))
            for digest, en, created, served in rows:
                if digest not in entries:
                    continue
                source = entries[digest][0]
                if served not in (PRIMARY, SECOND) or not en.strip() or tr.sha(source) != digest:
                    raise ValueError(f"Invalid reading for {digest}")
                result[served, digest] = dict(key=digest, source_sha=digest, en=display(en), created=created,
                    source=source, producer="cli:opencode-go", model=served, prompt_sha=prompt)
    return result


def similarities(pairs, work):
    """Cache cosine scores by both input strings. E5 runs only at background priority."""
    keys = [tr.sha(json.dumps(pair, ensure_ascii=False)) for pair in pairs]
    with closing(sqlite3.connect(work / "e5.db")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS scores (digest TEXT PRIMARY KEY, score REAL)")
        known = dict(db.execute("SELECT digest,score FROM scores"))
        missing = {key: pair for key, pair in zip(keys, pairs, strict=True) if key not in known}
        if missing:
            source, target = work / "e5-input.json", work / "e5-output.json"
            source.write_text(json.dumps(list(missing.values()), ensure_ascii=False))
            print("Embedding", len(missing), "pairs", flush=True)
            subprocess.run(["nice", "-n", "19", "uv", "run", "--no-project", "--python", "3.12",
                            "--with", "transformers==5.14.1", "--with", "torch==2.14.1",
                            "python", "-m", "itibar.saying_e5", str(source.resolve()), str(target.resolve())],
                           check=True, cwd=paths.ROOT, env={**os.environ, "PYTHONPATH": str(paths.ROOT / "src"),
                                                          "ITIBAR_OUT_DIR": str(paths.OUT_DIR)})
            scores = dict(zip(missing, json.loads(target.read_text()), strict=True))
            if not all(math.isfinite(v) and -1 <= v <= 1 for v in scores.values()):
                raise ValueError("Invalid E5 score")
            with db:
                db.executemany("INSERT OR IGNORE INTO scores VALUES (?,?)", scores.items())
            known.update(scores)
    return [known[key] for key in keys]


def screen(todo, data, work):
    rows, paired, inputs = [], [], []
    for kind, entries in todo.items():
        for key, (source, _) in entries.items():
            a, b = data.get((PRIMARY, key)), data.get((SECOND, key))
            row = dict(kind=kind, key=key, source_sha=key, similarity=None, word_ratio=None,
                       flag=None, retry=False, retry_similarity=None)
            rows.append(row)
            if a and b:
                paired.append(row)
                inputs.append((a["en"], b["en"]))
            elif b and kind == "text":
                row["word_ratio"] = len(b["en"].split()) / max(1, len(source.split()))
            elif not a and not b:
                row["flag"] = "missing"
    for row, score in zip(paired, similarities(inputs, work), strict=True):
        row["similarity"] = score
    rank(rows)
    return rows


def rank(rows):
    """Order the failures by proportional shortfall against their applicable cutoff."""
    failed = []
    for row in rows:
        score = row["similarity"]
        if score is not None:
            limit, reason = CUTOFF[row["kind"]], "similarity"
        else:
            score, limit, reason = row["word_ratio"], .7, "word_ratio"
        if score is not None and score < limit:
            row["flag"] = reason
            failed.append((score / limit, row["key"], row))
    for _, _, row in sorted(failed)[:500]:
        row["retry"] = True
