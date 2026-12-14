"""Resume only demonstrably unserved Sonnet calls, after the advertised reset."""

import json
import subprocess
import time
from datetime import datetime, timezone
from itibar.climb.agy_v2 import queue, VERSION, MODEL
from itibar.climb.read_v2 import OUT, SAVE, read, write


def outstanding():
    return [
        p
        for p in OUT.glob("*-claude-*.started")
        if not (SAVE / (p.stem + ".jsonl")).exists()
    ]


def reset():
    usage = subprocess.check_output(["agy", "usage"], text=True)
    times = []
    for line in usage.splitlines():
        if line.startswith("Claude and GPT models"):
            _, _, remaining, when = line.split("\t")
            if remaining == "0%":
                times.append(datetime.fromisoformat(when).timestamp())
    return max(times, default=0)


def release(f):
    envelope = json.loads(f.with_suffix(".agy-json").read_text())
    if (
        envelope.get("status") == "SUCCESS"
        or envelope.get("response")
        or envelope.get("usage", {}).get("total_tokens") != 0
        or not any(
            word in envelope.get("error", "").lower() for word in ("limit", "quota")
        )
    ):
        raise RuntimeError("Cannot establish an unserved quota failure: " + f.name)
    log = SAVE / "unserved.jsonl"
    rows = read(log) if log.exists() else []
    rows.append(
        dict(
            batch=f.stem,
            route="antigravity",
            model=MODEL,
            model_slug=MODEL,
            agy_version=VERSION,
            effort="low",
            timestamp=datetime.fromtimestamp(
                f.stat().st_mtime, timezone.utc
            ).isoformat(),
            error=envelope["error"],
            usage=envelope["usage"],
            status=envelope["status"],
            raw=envelope["response"],
        )
    )
    write(log, rows)
    for ext in (".agy-json", ".agy-log", ".started"):
        path = f.with_suffix(ext)
        path.rename(OUT / f"unserved-{len(rows)}{ext}.saved")


def run():
    while True:
        failed = outstanding()
        deadline = reset()
        if deadline:
            print(
                "Waiting until",
                datetime.fromtimestamp(deadline, timezone.utc),
                flush=True,
            )
            time.sleep(max(10, deadline - time.time() + 20))
            continue
        for f in failed:
            release(f)
        try:
            queue()
            return
        except RuntimeError:
            if not outstanding() or not reset():
                raise


if __name__ == "__main__":
    run()
