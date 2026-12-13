"""Compare once-only reader receipts with the two historical readings."""

import json
from collections import defaultdict

from itibar.climb.agreement import category
from itibar.climb.bakeoff import FILE, SAVE, key, sample
from itibar.climb.blind import DEST, read
from itibar.climb.receipts import agreement, labels
from itibar.climb.repair import canonical


def answers(task, model):
    if model in ("sonnet", "codex"):
        data = labels(task, model)
        if model == "sonnet" and task == "pairs":
            data.update({key(r): r for r in read(DEST.parent / "sonnet.jsonl")})
        return data
    out = {}
    for m in read(FILE):
        if task != m["task"]:
            continue
        (r,) = read(SAVE / f"bake-{model}-{task}-{m['batch']:02}.jsonl")
        assert r["model"] == model and all(r[k] == v for k, v in m.items())
        found = defaultdict(list)
        for line in r["raw"].splitlines():
            try:
                x = json.loads(line)
                if isinstance(x, dict) and key(x) in m["ids"]:
                    found[key(x)].append(x)
            except (ValueError, TypeError):
                continue
        for i in m["ids"]:
            if not r["status"] and len(found[i]) == 1:
                out[i] = found[i][0]
    return out


def items(task, rows, model):
    data = answers(task, model)
    unknown = "invalid:" + model
    for row in rows:
        r = data.get(key(row), {})
        if task == "pairs":
            try:
                x = category(r)
                yield "different" if x == "unsure" else x
            except (KeyError, ValueError):
                yield unknown
        elif task == "audit":
            for field in ("speaker", "teacher"):
                yield (
                    canonical(r[field])
                    if field in r and (r[field] is None or isinstance(r[field], str))
                    else unknown
                )
        else:
            for side in ("raised", "stopped"):
                ids = r.get(side)
                valid = isinstance(ids, list) and all(
                    type(i) is int and str(i) in row[side] for i in ids
                )
                for v in row[side]:
                    yield str(int(v) in ids) if valid else unknown


def score():
    models = ["sonnet", "codex", "haiku", "gpt-6-luna"]
    result = {}
    for task, rows in sample().items():
        cols = {m: list(items(task, rows, m)) for m in models}
        a, b = cols["sonnet"], cols["codex"]
        baseline = agreement(list(zip(a, b, strict=True)))
        result[task] = {"baseline": baseline}
        for model in models[2:]:
            x = cols[model]
            shared = [(p, z) for p, q, z in zip(a, b, x, strict=True) if p == q]
            pos = {"gold": "True", "pairs": "text"}.get(task)
            result[task][model] = dict(
                consensus=len(shared),
                matches=sum(p == z for p, z in shared),
                positive=sum(p == pos for p, z in shared),
                hits=sum(p == pos == z for p, z in shared),
                invalid=sum(z.startswith("invalid:") for z in x),
                **{
                    m: agreement(list(zip(cols[m], x, strict=True))) for m in models[:2]
                },
            )
    for model in models[2:]:
        rows = [result[t][model] for t in ("pairs", "gold", "audit")]
        ok = sum(r["matches"] for r in rows) >= 0.9 * sum(r["consensus"] for r in rows)
        ok &= all(
            r["positive"] > 0 and r["hits"] >= 0.85 * r["positive"] for r in rows[:2]
        )
        for task, r in zip(("pairs", "gold", "audit"), rows, strict=True):
            base = result[task]["baseline"]["kappa"]
            for m in models[:2]:
                k = r[m]["kappa"]
                ok &= k is not None and base is not None and k >= base - 0.05
        result[model] = ok
    return result


if __name__ == "__main__":
    (SAVE / "qualification.json").write_text(json.dumps(score(), indent=2) + "\n")
