"""D248: only the final 50 unread A packets use Claude CLI Sonnet low."""

import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itibar.climb.read_v2 import SAVE, OUT, digest, jobs, read, write


def serve(job):
    i, (body, ids) = job
    assert 37 <= i < 87
    name = f"a-held-claude-{i:04}"
    path = SAVE / (name + ".jsonl")
    if path.exists():
        (r,) = read(path)
        assert r["ids"] == ids and r["sha256"] == digest(body)
        return
    (OUT / (name + ".started")).touch(exist_ok=False)
    with tempfile.TemporaryDirectory(dir="/tmp") as wd:
        p = subprocess.run(
            [
                "claude",
                "-p",
                "--model",
                "sonnet",
                "--effort",
                "low",
                "--tools",
                "",
                "--strict-mcp-config",
                "--setting-sources",
                "",
                "--no-session-persistence",
            ],
            input=body.encode(),
            cwd=wd,
            capture_output=True,
            check=False,
        )
    (OUT / (name + ".log")).write_bytes(p.stderr)
    (OUT / (name + ".stdout")).write_bytes(p.stdout)
    print(name, p.returncode, len(p.stdout), flush=True)
    if p.returncode:
        raise RuntimeError(name)
    write(
        path,
        [
            dict(
                model="sonnet",
                model_slug="sonnet",
                route="claude-cli",
                agy_version=None,
                effort="low",
                ids=ids,
                sha256=digest(body),
                raw=p.stdout.decode(),
                status=0,
            )
        ],
    )


if __name__ == "__main__":
    batches = list(enumerate(jobs("a-held")))
    assert len(batches) == 87
    for i, (body, ids) in batches[:37]:
        (r,) = read(SAVE / f"a-held-claude-{i:04}.jsonl")
        assert (
            r["route"] == "antigravity"
            and r["ids"] == ids
            and r["sha256"] == digest(body)
        )
    with ThreadPoolExecutor(10) as pool:
        for i in range(37, 87, 10):
            list(pool.map(serve, batches[i : i + 10]))
