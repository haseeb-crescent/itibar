"""Validate single-use answers. Unreadable, duplicate or missing rows stay unknown."""

import json
from collections import Counter, defaultdict

from itibar.climb.blind import DEST, ROOT, read, write
from itibar.climb.packets import connection
from itibar.climb.repair import canonical


def labels(task, who):
    out = {}
    for file in sorted(DEST.glob(f"{task}-{who}-*.jsonl")):
        (packet,) = read(file)
        found = defaultdict(list)
        for line in packet["raw"].splitlines():
            try:
                r = json.loads(line)
                found[r["pair_id" if task == "pairs" else "id"]].append(r)
            except (ValueError, KeyError, TypeError):
                continue
        for i in packet["ids"]:
            assert i not in out
            out[i] = found[i][0] if len(found[i]) == 1 and not packet["status"] else {}
    return out


def both(task):
    a, b = [labels(task, w) for w in ("sonnet", "codex")]
    expected = {x["id"] for x in read(ROOT / f"{task}.jsonl")}
    assert expected == a.keys() == b.keys(), (len(expected), len(a), len(b))
    return a, b


def agreement(pairs):
    n = len(pairs)
    a, b = map(Counter, zip(*pairs))
    k = sum(x == y for x, y in pairs)
    chance = sum(a[x] * b[x] for x in a) / n**2
    return {
        "n": n,
        "agree": k,
        "rate": k / n,
        "kappa": (k / n - chance) / (1 - chance) if chance < 1 else None,
    }


def gold(limit=None):
    a, b = (
        both("gold")
        if limit is None
        else (labels("gold", "sonnet"), labels("gold", "codex"))
    )
    keys = read(ROOT / "gold_keys.jsonl")
    c = connection()
    mapping = dict(
        c.sql(
            f"select extra_id,min(version_id) from '{ROOT}/alignment.parquet' group by extra_id having count(*)=1"
        ).fetchall()
    )
    selected = []
    outcome = []
    choices = []
    for row, key in zip(read(ROOT / "gold.jsonl"), keys, strict=True):
        i = row["id"]
        if limit and i > limit:
            break

        def chosen(r, side, row=row):
            ids = r.get(side)
            return (
                set(ids)
                if isinstance(ids, list)
                and all(type(x) is int and str(x) in row[side] for x in ids)
                else set()
            )

        sides = []
        for side in ("raised", "stopped"):
            x, y = chosen(a[i], side), chosen(b[i], side)
            choices.extend((int(v) in x, int(v) in y) for v in row[side])
            sides.append(sorted(x & y))
        outcome.append(
            tuple(
                all(chosen(r, side) for side in ("raised", "stopped"))
                for r in (a[i], b[i])
            )
        )
        raised, stopped = sides
        if raised and stopped:
            selected.append(
                dict(
                    **key,
                    raised=raised,
                    extra=stopped,
                    stopped=[mapping.get(v) for v in stopped],
                )
            )
        if i in (128, 129):
            print("Motzki", i, raised)
    print("accepted", len(selected), "first 30", sum(r["id"] <= 30 for r in selected))
    assert len(selected) >= 30
    if (DEST / "gold.jsonl").exists():
        assert read(DEST / "gold.jsonl") == selected[:30]
    write(DEST / "gold.jsonl", selected[:30])
    write(DEST / "gold_reserve.jsonl", selected[30:])
    return {
        "family": agreement(outcome),
        "witness": agreement(choices),
        "both_same_ids": len(selected),
    }


def audit():
    a, b = both("audit")
    c = connection()
    votes = {}
    table = defaultdict(Counter)
    for field in ("speaker", "teacher"):
        votes[field] = agreement(
            [(canonical(a[i].get(field)), canonical(b[i].get(field))) for i in a]
        )
    for i, kind, sp, teacher, old, first, name, new in c.execute(
        f"""with s as (
 select hadith_id,links[-1] last_l,if(links[1].rawi_id=rawis[1],links[2],links[1]) first_l from chains_extra)
 select id,stratum,speaker,teacher,
 min(last_l.text) filter(where last_l.confidence='high' and last_l.rawi_id=speaker),
 min(first_l.text) filter(where first_l.confidence='high' and first_l.rawi_id=teacher),respondent,corrected
 from records left join s on id=hadith_id left join '{ROOT}/dialogues.parquet' using(id)
 where id in (select unnest(?)) group by all""",
        [list(a)],
    ).fetchall():
        for col, pred in [
            ("teacher", first),
            ("speaker_before", old),
            ("speaker_after", old if not name else name if new else None),
            ("speaker_span", name or old),
        ]:
            count = table[kind, col]
            field = col.split("_")[0]
            x, y = canonical(a[i].get(field)), canonical(b[i].get(field))
            count["draw"] += 1
            if x and x == y:
                count["resolved"] += 1
                if pred:
                    count["compared"] += 1
                    count["contradictions"] += int(canonical(pred) != x)
    result = []
    for (kind, col), r in sorted(table.items()):
        n = r["compared"]
        result.append(
            {
                "stratum": kind,
                "position": col,
                "draw": r["draw"],
                "resolved": r["resolved"],
                "compared": n,
                "errors": r["contradictions"],
                "eligible": n >= 20
                and r["contradictions"] <= 0.05 * n
                and col != "speaker_span",
            }
        )
    write(DEST / "audit_scores.jsonl", result)
    return votes


def chapters():
    a, b = both("chapters")
    result = {}
    for k in ("broad", "chapter"):
        rows = [(a[i].get(k), b[i].get(k)) for i in a]
        result[k] = dict(
            **agreement(rows),
            both_yes=rows.count((True, True)),
            both_no=rows.count((False, False)),
        )
    return result


def ruling():
    a, b = both("ruling")
    choices = []
    hits = []
    for row in read(ROOT / "ruling_keys.jsonl"):
        i = row["id"]

        def get(r):
            v = r.get("labels")
            return (
                v
                if isinstance(v, list)
                and len(v) == 4
                and all(x in ("T", "R", "D", "U") for x in v)
                else ["U"] * 4
            )

        for v, x, y in zip(row["candidates"], get(a[i]), get(b[i])):
            choices.append((x, y))
            hits.append(
                {
                    "id": i,
                    "base": row["version"],
                    "candidate": v,
                    "control": v == row["control"],
                    "sonnet": x,
                    "codex": y,
                }
            )
    write(DEST / "shortlist.jsonl", hits)
    return dict(
        **agreement(choices),
        counts=dict(Counter(r["sonnet"] + r["codex"] for r in hits)),
    )


if __name__ == "__main__":
    import sys

    for name in sys.argv[1:]:
        result = globals()[name]()
        print(result)
        (DEST / f"{name}_agreement.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )


def calibrate():
    from itibar.climb.pairs import evaluate

    def safe(r):
        keys = ("same_text", "inclusive", "uncertainty")
        if (
            any(type(r.get(k)) is not bool for k in keys)
            or (r["same_text"] and not r["inclusive"])
            or r["uncertainty"]
        ):
            return "U"
        return "T" if r["same_text"] else "R" if r["inclusive"] else "D"

    sonnet = labels("pairs", "sonnet")
    codex = labels("pairs", "codex")
    legacy = {r["pair_id"]: r for r in read(DEST.parent / "sonnet.jsonl")}
    assert not legacy.keys() & sonnet.keys()
    sonnet.update(legacy)
    assert sonnet.keys() == codex.keys() and len(sonnet) == 1200
    rows = [(safe(sonnet[k]), safe(codex[k])) for k in sonnet]
    result = dict(**agreement(rows), counts=dict(Counter(x + y for x, y in rows)))
    (DEST / "pairs_agreement.json").write_text(json.dumps(result, indent=2) + "\n")
    sample = read(DEST / "sample.jsonl")
    write(ROOT / "development.jsonl", sample)
    data = []
    for r in sample:
        i = r["pair_id"]
        label = safe(sonnet[i])
        data.append(
            {
                "pair_id": i,
                "same_text": label == "T",
                "inclusive": label in ("T", "R"),
                "uncertainty": label == "U",
            }
        )
    write(ROOT / "sonnet.jsonl", data)
    evaluate(ROOT)
    (DEST / "calibration.json").write_bytes((ROOT / "calibration.json").read_bytes())
