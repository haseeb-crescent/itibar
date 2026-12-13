"""Single-use batch receipts. Run from repository root, never retry a marked batch."""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from itibar import paths

ROOT = paths.OUT_DIR / "climb" / "repair"
DEST = Path("labels/climb/repair")


def read(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def run(job):
    task, reader, num, rows = job
    name = f"{task}-{reader}-{num:03}"
    marker = ROOT / (name + ".started")
    out = DEST / (name + ".jsonl")
    if marker.exists() or out.exists():
        return
    prompt = Path(f"docs/prompts/climb_{task}_codex.md").read_text()
    packet = prompt + "\n" + "\n".join(json.dumps(x, ensure_ascii=False) for x in rows)
    model, effort = (
        ("sonnet", "medium") if reader == "sonnet" else ("gpt-6.3-astra", "low")
    )
    cmd = (
        [
            "claude",
            "-p",
            "--model",
            model,
            "--effort",
            effort,
            "--tools",
            "",
            "--strict-mcp-config",
            "--setting-sources",
            "",
            "--no-session-persistence",
        ]
        if reader == "sonnet"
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
            "-c",
            "model_reasoning_effort=low",
            "-",
        ]
    )
    marker.touch(exist_ok=False)
    with tempfile.TemporaryDirectory() as wd:
        p = subprocess.run(
            cmd, check=False, input=packet, cwd=wd, text=True, capture_output=True
        )
    (ROOT / (name + ".log")).write_text(p.stderr)
    write(
        out,
        [
            {
                "model": model,
                "effort": effort,
                "ids": [r.get("id", r.get("pair_id")) for r in rows],
                "raw": p.stdout,
                "status": p.returncode,
            }
        ],
    )
    print(name, p.returncode, len(p.stdout), flush=True)
    if p.returncode:
        raise RuntimeError(name)


def jobs(task, reader):
    if task == "legacy":
        assert reader == "codex"
        rows = [
            {k: x[k] for k in ("pair_id", "raw_a", "raw_b")}
            for x in read(Path("labels/climb/development_pairs.jsonl"))
        ]
        task = "pairs"
        start = 0
    else:
        rows = read(ROOT / (task + ".jsonl"))
        start = 40 if task == "pairs" else 0
    size = {"pairs": 20, "audit": 20, "chapters": 25, "ruling": 12, "gold": 3}[task]
    return [
        (task, reader, start + i // size, rows[i : i + size])
        for i in range(0, len(rows), size)
    ]


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    work = jobs(*sys.argv[1:3])
    run(work[0])
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(run, work[1:]))
