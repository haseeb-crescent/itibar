"""Fresh Antigravity Sonnet processes for unread batches only."""

import json
import os
import signal
import subprocess
import tempfile
from itibar.climb.read_v2 import OUT, SAVE, digest, jobs, read, write

MODEL = "claude-sonnet-5-5-medium"
VERSION = "1.5.30"


def attempt(task, n, job, pty=False):
    body, ids = job
    name = f"{task}-claude-{n:04}"
    dest = SAVE / (name + ".jsonl")
    if dest.exists():
        (r,) = read(dest)
        assert r["sha256"] == digest(body) and r["ids"] == ids
        return
    marker = OUT / (name + ".started")
    marker.touch(exist_ok=False)
    cmd = [
        "agy",
        "-p",
        body,
        "--model",
        MODEL,
        "--effort",
        "medium",
        "--sandbox",
        "--output-format",
        "json",
        "--print-timeout",
        "10m",
    ]
    if pty:
        cmd = ["script", "-q", "/dev/null", *cmd]
    with tempfile.TemporaryDirectory(dir="/tmp") as wd:
        with subprocess.Popen(
            cmd,
            cwd=wd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
        ) as proc:
            try:
                out, err = proc.communicate(timeout=620)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                out, err = proc.communicate()
    (OUT / (name + ".agy-json")).write_bytes(out)
    (OUT / (name + ".agy-log")).write_bytes(err)
    print(name, proc.returncode, len(out), len(err), flush=True)
    envelope = json.loads(out)
    if envelope.get("status") != "SUCCESS":
        raise RuntimeError(name + " non-success")
    answer = envelope.get("response")
    if (
        isinstance(answer, str)
        and not answer.lstrip().startswith("{")
        and any(
            term in answer.lower()
            for term in ("quota", "credit", "rate limit", "resource_exhausted")
        )
    ):
        raise RuntimeError(name + " quota or credits")
    write(
        dest,
        [
            dict(
                route="antigravity",
                model=MODEL,
                model_slug=MODEL,
                effort="medium",
                agy_version=VERSION,
                ids=ids,
                sha256=digest(body),
                raw=answer if isinstance(answer, str) else "",
                status=0,
                agy_status=envelope["status"],
            )
        ],
    )


def backfill():
    for p in sorted(SAVE.glob("*.jsonl")):
        if not any(
            t in p.name for t in ("-claude-", "-openai-", "bake-haiku-", "bake-gpt-")
        ):
            continue
        (r,) = read(p)
        if "route" in r:
            continue
        route = "claude-cli" if r["model"] in ("sonnet", "haiku") else "codex-cli"
        write(p, [dict(**r, route=route, model_slug=r["model"], agy_version=None)])


def astra(task, n, job):
    from itibar.climb.read_v2 import command

    model, effort, cmd = command("openai")
    assert model == "gpt-6.3-astra" and effort == "low"
    body, ids = job
    name = f"{task}-openai-{n:04}"
    dest = SAVE / (name + ".jsonl")
    if dest.exists():
        raise FileExistsError(name)
    marker = OUT / (name + ".started")
    marker.touch(exist_ok=False)
    with tempfile.TemporaryDirectory(dir="/tmp") as wd:
        p = subprocess.run(
            cmd, input=body.encode(), cwd=wd, capture_output=True, check=False
        )
    (OUT / (name + ".log")).write_bytes(p.stderr)
    (OUT / (name + ".stdout")).write_bytes(p.stdout)
    if p.returncode:
        raise RuntimeError(name + " non-success")
    write(
        dest,
        [
            dict(
                route="codex-cli",
                model=model,
                model_slug=model,
                effort=effort,
                agy_version=None,
                ids=ids,
                sha256=digest(body),
                raw=p.stdout.decode(),
                status=0,
            )
        ],
    )
    print(name, p.returncode, len(p.stdout), flush=True)


def queue():
    from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
    from collections import deque

    assert subprocess.check_output(["agy", "--version"], text=True).strip() == VERSION
    queues = {family: deque() for family in ("claude", "openai")}
    for task in ("b-sealed", "a-held"):
        for n, job in enumerate(jobs(task)):
            for family, q in queues.items():
                p = SAVE / f"{task}-{family}-{n:04}.jsonl"
                if p.exists():
                    (r,) = read(p)
                    assert r["sha256"] == digest(job[0]) and r["ids"] == job[1]
                else:
                    q.append((task, n, job))
    print({k: len(v) for k, v in queues.items()}, flush=True)
    pending = {}

    def available():
        path = OUT / "concurrency.json"
        caps = (
            json.loads(path.read_text())
            if path.exists()
            else {"claude": 4, "openai": 4}
        )
        return [
            k
            for k, q in queues.items()
            if q and list(pending.values()).count(k) < caps[k]
        ]

    with ThreadPoolExecutor(20) as pool:
        while pending or any(queues.values()):
            while len(pending) < 20 and available() and not (OUT / "PAUSED").exists():
                family = min(
                    available(),
                    key=lambda k: list(pending.values()).count(k),
                )
                q = queues[family]
                pending[
                    pool.submit(attempt if family == "claude" else astra, *q.popleft())
                ] = family
            if not pending:
                break
            for f in wait(pending, return_when=FIRST_COMPLETED).done:
                pending.pop(f)
                f.result()


if __name__ == "__main__":
    queue()
