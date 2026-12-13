"""Blind, single-use readers. Verify inputs against Git before starting any process."""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from itibar.climb.bakeoff import OUT, SAVE, digest
from itibar.climb.blind import read, write


def committed(path):
    return subprocess.check_output(["git", "show", f"HEAD:{path}"], text=True)


def jobs(task):
    contract = committed(f"docs/prompts/climb_v2_{task[0]}.md") + committed(
        "docs/prompts/climb_frame.md"
    )
    rows = (OUT / (task + ".jsonl")).read_text().splitlines()
    manifest = [
        json.loads(line)
        for line in committed(SAVE / (task + "-manifest.jsonl")).splitlines()
    ]
    assert manifest == [
        dict(id=json.loads(line)["id"], sha256=digest(line)) for line in rows
    ]
    assert len({m["id"] for m in manifest}) == len(rows)
    batch = []
    size = 0
    for line in rows:
        length = len(line.encode())
        if batch and (
            size + length > (205000 if task.startswith("a") else 135000)
            or len(batch) >= 8
        ):
            yield (
                contract + "\n" + "\n".join(batch),
                [json.loads(s)["id"] for s in batch],
            )
            batch = []
            size = 0
        batch.append(line)
        size += length
    if batch:
        yield contract + "\n" + "\n".join(batch), [json.loads(s)["id"] for s in batch]


def command(family):
    q = json.loads(committed(SAVE / "qualification.json"))
    if family == "claude":
        model = "haiku" if q["haiku"] else "sonnet"
        effort = "default" if model == "haiku" else "medium"
        cmd = [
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
        if effort != "default":
            cmd += ["--effort", effort]
    elif family == "openai":
        model = "gpt-6-luna" if q["gpt-6-luna"] else "gpt-6.3-astra"
        effort = "default" if q["gpt-6-luna"] else "low"
        cmd = [
            "codex",
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "-m",
            model,
        ]
        if effort != "default":
            cmd += ["-c", "model_reasoning_effort=low"]
        cmd += ["-"]
    else:
        raise ValueError(family)
    return model, effort, cmd


def run(task, family):
    model, effort, cmd = command(family)

    def serve(job):
        n, (body, ids) = job
        name = f"{task}-{family}-{n:04}"
        dest = SAVE / (name + ".jsonl")
        marker = OUT / (name + ".started")
        if dest.exists():
            (receipt,) = read(dest)
            assert receipt["sha256"] == digest(body) and receipt["model"] == model
            return
        marker.touch(exist_ok=False)
        with tempfile.TemporaryDirectory() as wd:
            p = subprocess.run(
                cmd, input=body.encode(), cwd=wd, capture_output=True, check=False
            )
        (OUT / (name + ".log")).write_bytes(p.stderr)
        write(
            dest,
            [
                dict(
                    model=model,
                    effort=effort,
                    ids=ids,
                    sha256=digest(body),
                    raw=p.stdout.decode('utf-8'),
                    status=p.returncode,
                )
            ],
        )
        print(name, p.returncode, len(p.stdout), flush=True)
        if p.returncode:
            raise RuntimeError(name)

    batches = list(enumerate(jobs(task)))
    with ThreadPoolExecutor(2) as pool:
        for i in range(0, len(batches), 2):
            list(pool.map(serve, batches[i : i + 2]))


if __name__ == "__main__":
    run(*sys.argv[1:])
