"""Validate returns once per identifier and construct exact witness intersections."""

import json
from collections import defaultdict
from itibar.climb.bakeoff import SAVE, OUT
from itibar.climb.blind import read, write
from itibar.climb.receipts import agreement
from itibar.climb.repair import canonical
from itibar.climb.measure_v2 import twins, prevalence


def collect(task, family):
    answers = {}
    files = sorted(SAVE.glob(f"{task}-{family}-*.jsonl"))
    for path in files:
        (r,) = read(path)
        found = defaultdict(list)
        for line in r["raw"].splitlines():
            try:
                x = json.loads(line)
                if isinstance(x, dict) and type(x.get("id")) is int:
                    found[x["id"]].append(x)
            except ValueError:
                continue
        for i in r["ids"]:
            if i in answers:
                raise ValueError(f"duplicate {task} {family} {i}")
            answers[i] = found[i][0] if not r["status"] and len(found[i]) == 1 else {}
    assert set(answers) == {r["id"] for r in read(SAVE / (task + "-manifest.jsonl"))}
    return answers, len(files)


def votes(task):
    a, n = collect(task, "claude")
    b, m = collect(task, "openai")
    return a, b, dict(claude=n, openai=m)


def routes(task):
    by_id = {}
    for path in SAVE.glob(f"{task}-claude-*.jsonl"):
        (r,) = read(path)
        for i in r["ids"]:
            by_id[i] = (r["route"], r["effort"])
    return by_id


def summarize(calls, stats):
    totals = defaultdict(list)
    by_route = defaultdict(lambda: defaultdict(list))
    by_effort = {}
    for (route, effort), fields in stats.items():
        for name, pairs in fields.items():
            totals[name].extend(pairs)
            by_route[route][name].extend(pairs)
        by_effort[route + "-" + effort] = {
            k: agreement(v) for k, v in fields.items() if v
        }
    return dict(
        calls=calls,
        agreement={k: agreement(v) for k, v in totals.items() if v},
        by_route={
            route: {k: agreement(v) for k, v in fields.items() if v}
            for route, fields in by_route.items()
        },
        by_effort=by_effort,
    )


def legal(v):
    return v if type(v) is bool else None


def field(r, k, j):
    data = r.get(k)
    return data.get(str(j)) if isinstance(data, dict) else None


def a_results(task):
    a, b, calls = votes(task)
    rows = []
    grouped = defaultdict(lambda: defaultdict(list))
    source = routes(task)
    for r in read(SAVE / (task + "-keys.jsonl")):
        i = r["id"]
        out = dict(
            case=r["case"],
            dispute=r["dispute"],
            sent=r["send"],
            raised=[],
            stopped=[],
            law={},
        )
        rows.append(out)
        if not r["send"]:
            continue
        stats = grouped[source[i]]
        both = [True, True]
        for side in ("raised", "stopped"):
            allowed = {h["v"] for h in r[side]}
            labels = []
            for j, x in enumerate((a[i], b[i])):
                ids = x.get(side)
                ok = (
                    isinstance(ids, list)
                    and all(type(v) is int and v in allowed for v in ids)
                    and len(ids) == len(set(ids))
                )
                labels.append(set(ids) if ok else set())
                both[j] &= bool(labels[-1])
            left, right = labels
            stats["witness"].extend((v in left, v in right) for v in allowed)
            out[side] = sorted(left & right)
            for v in out[side]:
                x, y = [legal(field(reader, "law", v)) for reader in (a[i], b[i])]
                stats["law"].append((x, y))
                out["law"][v] = x if x == y else None
        stats["family"].append(tuple(both))
    return rows, summarize(calls, grouped)


def reading(r, j):
    fields = field(r, "readings", j)
    if not isinstance(fields, list) or len(fields) != 4:
        return [None] * 4
    sp, teacher, level, law = fields
    return [canonical(v) if isinstance(v, str) else None for v in (sp, teacher)] + [
        level if level in ("companion", "successor") else None,
        legal(law),
    ]


def b_results(task, sample):
    a, b, calls = votes(task)
    grouped = defaultdict(lambda: defaultdict(list))
    source = routes(task)
    results = []
    groups = defaultdict(list)
    for r, base in zip(
        read(SAVE / (task + "-keys.jsonl")),
        read(SAVE / (sample + ".jsonl")),
        strict=True,
    ):
        i = r["id"]
        stats = grouped[source[i]]
        assert r["base"] == base["v"]
        x, y = a[i], b[i]
        row = dict(**base, id=i, up=r["up"], **twins(r, x, y))
        results.append(row)
        groups[base["stratum"]].append(row)
        for j in range(1, len(r["candidates"]) + 1):
            pair = [field(v, "matches", j) for v in (x, y)]
            stats["candidate"].append(
                tuple(
                    z if z in ("text", "ruling", "no") else "missing" + str(k)
                    for k, z in enumerate(pair)
                )
            )
        for j in ["base", *range(1, len(r["candidates"]) + 1)]:
            stopped = (j == "base") == r["up"]
            for name, (u, v) in zip(
                ("speaker", "teacher", "level", "law"),
                zip(reading(x, j), reading(y, j), strict=True),
                strict=True,
            ):
                if not stopped and name != "law":
                    continue
                stats[("base_" if j == "base" else "candidate_") + name].append((u, v))
                if j == "base":
                    row[name] = u if u == v else None
    summary = summarize(calls, grouped)
    for direction, keys in (
        ("up", ["razzaq", "shayba", "other"]),
        ("down", ["legal", "rest"]),
    ):
        summary[direction] = prevalence([(groups[k][0]["N"], groups[k]) for k in keys])
    return results, summary


def save(task, result):
    rows, stats = result
    write(SAVE / (task + "-results.jsonl"), rows)
    (SAVE / (task + "-summary.json")).write_text(json.dumps(stats, indent=2) + "\n")


if __name__ == "__main__":
    save("b-pilot", b_results("b-pilot", "pilot"))
    save("a-dev", a_results("a-dev"))
