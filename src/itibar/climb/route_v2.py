"""Receipt index and agreement tables, grouped by the route of the Sonnet reading."""

import json
from collections import Counter
from itibar.climb.bakeoff import SAVE, DEST, read, write, digest


def reused():
    rows = []
    for p in sorted(DEST.glob("gold-*-*.jsonl")):
        (r,) = read(p)
        rows.append(
            dict(
                file=str(p),
                ids=r["ids"],
                route="claude-cli" if r["model"] == "sonnet" else "codex-cli",
                model_slug=r["model"],
                effort=r["effort"],
                agy_version=None,
                sha256=digest(p.read_text()),
            )
        )
    write(SAVE / "reused-receipts.jsonl", rows)


def table(tasks):
    lines = [
        "| Reading | Sonnet route and effort | Decision | N | Agreement | κ |",
        "|---|---|---|---:|---:|---:|",
    ]
    for t, label in tasks:
        path = SAVE / (t + ("-routes" if t == "b-pilot" else "-summary") + ".json")
        stats = json.loads(path.read_text())
        for route, fields in {**stats["by_route"], **stats["by_effort"]}.items():
            if route.endswith(("-medium", "-low")) and len(stats["by_effort"]) == len(
                stats["by_route"]
            ):
                continue
            for name, r in fields.items():
                k = f"{r['kappa']:.3f}" if r["kappa"] is not None else "—"
                lines.append(
                    f"| {label} | {route} | {name.replace('_', ' ')} | {r['n']:,} | {r['rate']:.1%} | {k} |"
                )
    return "\n".join(lines)


def audit(task):
    from itibar.climb.read_v2 import jobs

    counts = Counter()
    for n, (body, ids) in enumerate(jobs(task)):
        for family in ("claude", "openai"):
            (r,) = read(SAVE / f"{task}-{family}-{n:04}.jsonl")
            assert r["ids"] == ids and r["sha256"] == digest(body)
            assert r["model_slug"] == r["model"]
            if family == "openai":
                assert r["route"] == "codex-cli" and r["effort"] == "low"
            elif task == "a-held" and n >= 37:
                assert (r["route"], r["model_slug"], r["effort"], r["agy_version"]) == (
                    "claude-cli",
                    "sonnet",
                    "low",
                    None,
                )
            elif task == "a-held" or task == "b-sealed" and n >= 34:
                effort = "low" if task == "a-held" or n >= 192 else "medium"
                assert (
                    r["route"],
                    r["model_slug"],
                    r["effort"],
                    r["agy_version"],
                    r["agy_status"],
                ) == (
                    "antigravity",
                    "claude-sonnet-5-5-" + effort,
                    effort,
                    "1.5.30",
                    "SUCCESS",
                )
            else:
                assert r["route"] == "claude-cli" and r["agy_version"] is None
            counts[r["route"], r["effort"]] += 1
    return counts
