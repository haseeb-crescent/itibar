"""Commit the manifest first. Run each family separately from the checkout root."""

import hashlib
import json
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from itibar.climb.blind import DEST, ROOT, read, write

OUT = ROOT.parent / "v2"
SAVE = DEST.parent / "v2"
FILE = SAVE / "bakeoff.jsonl"


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def key(row):
    return row.get("id", row.get("pair_id"))


def rank(row):
    return digest(f"20261213:{key(row)}")


def sample():
    old = read(DEST.parent / "development_pairs.jsonl")
    fresh = [x for x in read(DEST / "sample.jsonl") if not x["legacy"]]
    texts = {key(x): x for x in old + read(ROOT / "pairs.jsonl")}
    assert len(texts) == 1200
    groups = defaultdict(list)
    for x in old + fresh:
        groups[x["stratum"]].append(x)
    order = sorted(groups, key=lambda s: (-(len(groups[s]) % 4), s))
    extra = 300 - sum(len(g) // 4 for g in groups.values())
    selected = [
        r
        for i, s in enumerate(order)
        for r in sorted(groups[s], key=rank)[: len(groups[s]) // 4 + (i < extra)]
    ]
    pairs = [
        {k: texts[key(r)][k] for k in ("pair_id", "raw_a", "raw_b")}
        for r in sorted(selected, key=rank)
    ]
    ids = {key(r) for r in read(DEST / "gold.jsonl")}
    gold = [r for r in read(ROOT / "gold.jsonl") if key(r) in ids]
    audit = sorted(read(ROOT / "audit.jsonl"), key=rank)[:60]
    assert (len(pairs), len(gold), len(audit)) == (300, 30, 60)
    return {"pairs": pairs, "gold": gold, "audit": audit}


def batches():
    for task, rows in sample().items():
        size = {"pairs": 30, "gold": 5, "audit": 30}[task]
        for i in range(0, len(rows), size):
            batch = rows[i : i + size]
            prompt = (
                Path(f"docs/prompts/climb_{task}_codex.md").read_text()
                + Path("docs/prompts/climb_frame.md").read_text()
            )
            body = (
                prompt
                + "\n"
                + "\n".join(json.dumps(x, ensure_ascii=False) for x in batch)
            )
            yield (
                dict(
                    task=task,
                    batch=i // size,
                    ids=list(map(key, batch)),
                    sha256=digest(body),
                ),
                body,
            )


def run(model, job):
    meta, body = job
    name = f"bake-{model}-{meta['task']}-{meta['batch']:02}"
    dest = SAVE / (name + ".jsonl")
    marker = OUT / (name + ".started")
    if dest.exists() or marker.exists():
        return
    cmd = (
        [
            "claude",
            "-p",
            "--model",
            model,
            "--tools",
            "",
            "--strict-mcp-config",
            "--setting-sources",
            "",
            "--no-session-persistence",
        ]
        if model == "haiku"
        else [
            "codex",
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "-m",
            model,
            "-",
        ]
    )
    marker.touch(exist_ok=False)
    with tempfile.TemporaryDirectory() as wd:
        p = subprocess.run(
            cmd, input=body, cwd=wd, text=True, capture_output=True, check=False
        )
    (OUT / (name + ".log")).write_text(p.stderr)
    write(
        dest,
        [
            dict(
                **meta, model=model, effort="default", raw=p.stdout, status=p.returncode
            )
        ],
    )
    print(name, p.returncode, len(p.stdout), flush=True)
    if p.returncode:
        raise RuntimeError(name)


if __name__ == "__main__":
    mode = sys.argv[1]
    jobs = list(batches())
    manifest = [m for m, _ in jobs]
    if mode == "prepare":
        write(FILE, manifest)
    else:
        assert mode in ("haiku", "gpt-6-luna")
        assert manifest == [
            json.loads(x)
            for x in subprocess.check_output(
                ["git", "show", f"HEAD:{FILE}"], text=True
            ).splitlines()
        ]
        todo = [
            j
            for j in jobs
            if not (
                SAVE / f"bake-{mode}-{j[0]['task']}-{j[0]['batch']:02}.jsonl"
            ).exists()
        ]
        with ThreadPoolExecutor(2) as pool:
            for i in range(0, len(todo), 2):
                list(pool.map(lambda j: run(mode, j), todo[i : i + 2]))
