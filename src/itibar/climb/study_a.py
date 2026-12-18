"""Case-clustered A summaries with separate route and saying clocks."""

from collections import Counter, defaultdict
import json
import numpy as np
from itibar import data, network_units, paths
from itibar.climb.bakeoff import OUT, SAVE
from itibar.climb.blind import DEST, read, write
from itibar.climb.carriers_v2 import interval
from itibar.climb.measure_v2 import order
from itibar.climb.sample_v2 import frame
from itibar.climb.tune_v2 import identity


def universe(c):
    return {
        v: (b, y, lv == "P")
        for v, b, y, lv in c.sql(
            "select v,f.book_id,year,lv from corpus f join records on h=id order by v"
        ).fetchall()
    }


def clusters(c):
    by_v = {}
    members = defaultdict(set)
    for v, cluster in c.sql(
        "select distinct v,cluster_id from corpus join units on v=version_id where lv='P' and cluster_id is not null"
    ).fetchall():
        by_v[v] = cluster
        members[cluster].add(v)
    return by_v, members


def assemble(tag):
    half = "development" if tag == "dev" else "held_out"
    base = [r for r in read(SAVE / "cases.jsonl") if r["half"] == half]
    answers = {identity(r): r for r in read(SAVE / f"a-{tag}-results.jsonl")}
    if tag == "dev":
        old = {
            identity(r): r
            for f in ("gold", "gold_reserve")
            for r in read(DEST / (f + ".jsonl"))
        }
        for row in read(DEST / "source_keys.jsonl"):
            k = identity(row)
            assert k not in answers
            answers[k] = dict(
                sent=True, law={}, **old.get(k, dict(raised=[], stopped=[]))
            )
            if k in old:
                # Preserve supplemental IDs in a separate namespace when no unique alignment exists.
                answers[k]["stopped"] = [
                    v if v is not None else -extra
                    for v, extra in zip(old[k]["stopped"], old[k]["extra"], strict=True)
                ]
    grades = {identity(r): r for r in read(SAVE / f"carriers-{tag}.jsonl")}
    queries = {identity(r): r for r in read(OUT / f"{tag}.jsonl")}
    for r in base:
        k = identity(r)
        a = answers[k]
        r.update({field: a[field] for field in ("raised", "stopped", "sent", "law")})
        r["found"] = bool(r["raised"] and r["stopped"])
        r.update({field: grades[k][field] for field in ("G", "verdict", "critics")})
        p = queries[k]["pivot"]
        r["pivot"] = p[0] if len(p) == 1 else None
    return base


def describe(gaps, rows):
    if not len(rows):
        return None
    obs = gaps[0]
    valid = np.isfinite(obs)
    if not valid.any():
        return None
    sims = gaps[1:, valid]
    denom = np.isfinite(sims).sum(axis=1)
    sim = (sims > 0).sum(axis=1)[denom > 0] / denom[denom > 0]
    result = dict(
        n=int(valid.sum()),
        later=int((obs > 0).sum()),
        earlier=int((obs < 0).sum()),
        tie=int((obs == 0).sum()),
        near=int((abs(obs) <= 30).sum()),
    )
    if len(sim):
        mean = float(sim.mean())
        ci = interval(
            [
                dict(case=r["case"], G=float(g > 0) - mean)
                for r, g in zip(rows, obs, strict=True)
                if np.isfinite(g)
            ]
        )
        result.update(
            null=mean,
            null95=np.quantile(sim, [0.025, 0.975]).tolist(),
            excess=ci[1],
            ci=ci[2],
        )
    return result


def selections(rows):
    groups = defaultdict(Counter)
    for r in rows:
        for field in ("book", "verdict", "legal", "narrow", "critics"):
            for key in r[field] if field == "critics" else [r[field]]:
                groups[field + "=" + str(key)].update(
                    dict(n=1, found=int(r["found"]), skipped=int(not r["sent"]))
                )
    return dict(groups)


def a4(c, rows, by_v, variant=None):
    """`variant`: the common links of a network_units run under another rule (it has `base` only)."""
    links = defaultdict(set)
    for cluster, kind, node in c.sql(
        f"select cluster_id,variant,node from '{network_units.out_dir(variant)}/links.parquet' where unit='C' and variant in ('base','k3')"
    ).fetchall():
        if node.startswith("r") and node[1:].isdigit():
            links[cluster, kind].add(int(node[1:]))
    people = {
        p: (g, y)
        for p, g, y in c.sql("select id,tabaka,death_year from people").fetchall()
    }
    vids = {v for r in rows for v in r["raised"]}
    chains = defaultdict(set)
    data.chain_table(c, "sr")
    for v, p in c.execute(
        "with t as (select version_id,unnest(chains) sanad_id from texts where version_id in (select unnest(?))) select version_id,rawi_id from t join sr using(sanad_id) where rawi_id is not null",
        [sorted(vids)],
    ).fetchall():
        chains[v].add(p)
    rng = np.random.default_rng(20261213)
    choices = []
    for r in rows:
        p = r["pivot"]
        if p is None:
            continue
        r["generation"], r["death"] = people.get(p, (None, None))
        clusters_p = {by_v[v] for v in r["raised"] if v in by_v}
        nodes = set().union(*(chains[v] for v in r["raised"])) - {p}
        if not clusters_p or not nodes:
            continue
        sample = np.r_[p, rng.choice(sorted(nodes), 999)]
        flags = []
        for k in ("base", "k3"):
            hit = set().union(*(links[g, k] for g in clusters_p))
            flags.append(np.isin(sample, list(hit)))
            r[k] = bool(flags[-1][0])
        choices.append((sample, *flags))
    if not choices:
        return {}
    pivots, k2, k3 = map(np.stack, zip(*choices))
    top = np.array(
        [sum(n for _, n in Counter(col).most_common(20)) / len(col) for col in pivots.T]
    )
    return dict(
        n=len(choices),
        generations=dict(Counter(str(r.get("generation")) for r in rows)),
        second=sum(101 <= r["death"] <= 200 for r in rows if r.get("death")),
        dated=sum(bool(r.get("death")) for r in rows),
        **{
            name: dict(
                observed=float(x[0]),
                control=float(x[1:].mean()),
                null95=np.quantile(x[1:], [0.025, 0.975]).tolist(),
            )
            for name, x in (
                ("top20", top),
                ("k2", k2.mean(axis=0)),
                ("k3", k3.mean(axis=0)),
            )
        },
    )


def analyse(tag):
    c = frame()
    rows = assemble(tag)
    dates = universe(c)
    extras = {-v for r in rows for v in r["stopped"] if v < 0}
    if extras:
        for v, b, y in c.execute(
            "select version_id,e.book_id,year from versions_extra e join records on id=hadith_id where copy_of is null and version_id in (select unnest(?))",
            [sorted(extras)],
        ).fetchall():
            dates[-v] = (b, y, False)
    by_v, members = clusters(c)
    law = {g: (a, b) for g, a, b in c.sql("from law").fetchall()}
    groups = dict(
        c.sql(
            "select version_id,group_id from texts where group_id is not null"
        ).fetchall()
    )
    for r in rows:
        group = next((groups[v] for v in r["raised"] if v in groups), r["group"])
        r["legal"], r["narrow"] = law.get(group, (None, None))
        vals = set(r["law"].values())
        r["confirmed"] = next(iter(vals)) if len(vals) == 1 else None
    found = [r for r in rows if r["found"]]
    summary = dict(
        total=len(rows),
        found=len(found),
        skipped=sum(not r["sent"] for r in rows),
        selection=selections(rows),
        grades=interval(rows),
        pivots=a4(c, found, by_v),
    )
    for level in ("route", "saying"):
        sets = []
        for r in found:
            p = set(r["raised"])
            if level == "saying":
                p.update(
                    set().union(*(members[by_v[v]] for v in r["raised"] if v in by_v))
                )
            s = set(r["stopped"])
            years = [dates[v][1] for v in p if v in dates and dates[v][1] is not None]
            r[level + "_first"] = min(years, default=None)
            sets.append(p | s)
        gaps = order(sets, dates)
        groups = defaultdict(list)
        for j, r in enumerate(found):
            groups["all"].append(j)
            for k in ("verdict", "legal", "narrow", "confirmed"):
                groups[f"{k}={r[k]}"].append(j)
            if r["confirmed"] is not None and r["legal"] == r["confirmed"]:
                groups[f"confirmed_legal={r['legal']}"].append(j)
            if r["confirmed"] is not None and r["narrow"] == r["confirmed"]:
                groups[f"confirmed_narrow={r['narrow']}"].append(j)
            year = r[level + "_first"]
            if year:
                period = "through204" if year <= 204 else "after204"
                groups[period].append(j)
                groups[period + "_" + r["verdict"]].append(j)
            r[level + "_gap"] = int(gaps[0, j]) if np.isfinite(gaps[0, j]) else None
        summary[level] = {
            k: describe(gaps[:, ids], [found[j] for j in ids])
            for k, ids in groups.items()
        }
    write(SAVE / f"a-{tag}-ledger.jsonl", rows)
    (SAVE / f"a-{tag}-analysis.json").write_text(json.dumps(summary, indent=2) + "\n")
