"""Design-weighted domains, book order and written-name diagnostics."""

from collections import Counter, defaultdict
import json
import numpy as np
from itibar import paths
from itibar.climb.bakeoff import SAVE
from itibar.climb.blind import ROOT, read, write
from itibar.climb.receipts import agreement
from itibar.climb.repair import canonical
from itibar.climb.study_a import frame, universe, clusters, order


def domains(rows, field):
    table = defaultdict(list)
    for r in rows:
        table[str(r.get(field))].append(r)
    out = {}
    for label, bundle in table.items():
        w = np.array([r["N"] / r["n"] for r in bundle])
        rates = {
            k: float(np.average([r["joint"] == k for r in bundle], weights=w))
            for k in ("text", "ruling", "no")
        }
        out[label] = dict(n=len(bundle), **rates)
    return out


def profile(c, rows):
    parser = {
        i: canonical(old if not name else name if new else None)
        for i, old, name, new in c.execute(
            f"""with s as (select hadith_id,links[-1] last_l from chains_extra)
    select id,min(last_l.text) filter(where last_l.confidence='high' and last_l.rawi_id=speaker),respondent,corrected
    from records left join s on id=hadith_id left join '{ROOT}/dialogues.parquet' using(id)
    where id in (select unnest(?)) group by all""",
            [[r["unit"] for r in rows]],
        ).fetchall()
    }
    pairs = [
        (r["speaker"], parser[r["unit"]])
        for r in rows
        if r.get("speaker") and parser.get(r["unit"])
    ]
    ata = [
        r["unit"]
        for r in rows
        if r["stratum"] == "razzaq"
        and r.get("speaker")
        and "عطاء" in r["speaker"]
        and "جريج" in (r.get("teacher") or "")
    ]
    return dict(
        speakers=dict(Counter(r.get("speaker") or "unknown" for r in rows)),
        parser=agreement(pairs) if pairs else None,
        ata=ata,
    )


def timing(rows, gaps):
    weights = np.array([r["N"] / r["n"] for r in rows])
    valid = np.isfinite(gaps[0])
    later = gaps > 0
    eligible = np.isfinite(gaps)
    denominators = eligible @ weights
    ratios = np.divide(
        later @ weights,
        denominators,
        out=np.full(len(gaps), np.nan),
        where=denominators > 0,
    )
    sim = ratios[1:]

    def avg(x):
        return float(np.average(x, weights=weights))

    result = dict(
        n=len(rows),
        dated=int(valid.sum()),
        earlier=int((gaps[0] < 0).sum()),
        tie=int((gaps[0] == 0).sum()),
        later=int(later[0].sum()),
        earlier_stopped_over_all=avg(later[0]),
    )
    rng = np.random.default_rng(20261213)
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[r["stratum"]].append(i)
    draws = np.concatenate(
        [rng.choice(ids, (1999, len(ids))) for ids in groups.values()], axis=1
    )
    numerator = (weights * later[0])[draws].sum(axis=1)
    result["earlier_stopped_ci"] = np.quantile(
        numerator / weights[draws].sum(axis=1), [0.025, 0.975]
    ).tolist()
    if valid.any() and np.isfinite(sim).any():
        denom = (weights * valid)[draws].sum(axis=1)
        null = float(np.nanmean(sim))
        result.update(
            rate=float(ratios[0]),
            near=avg(abs(gaps[0]) <= 30) / avg(valid),
            null=null,
            null95=np.nanquantile(sim, [0.025, 0.975]).tolist(),
            excess=float(ratios[0] - null),
            ci=np.quantile(
                numerator[denom > 0] / denom[denom > 0] - null, [0.025, 0.975]
            ).tolist(),
        )
    return result


def analyse(task):
    rows = read(SAVE / f"{task}-results.jsonl")
    c = frame()
    dates = universe(c)
    by_v, members = clusters(c)
    comp = defaultdict(set)
    for g, p in c.sql(
        "select distinct cluster_id,companion from units where cluster_id is not null"
    ).fetchall():
        comp[g].add(p)
    rejections = {
        int(v)
        for (v,) in c.sql(f"""
    with flagged as (select distinct z.sanad_id,z.linked_cluster
    from '{paths.OUT_DIR}/network_units/critic_rejections.parquet' z
    join versions v using(case_id,dispute,version)
    join '{paths.OUT_DIR}/ilal/verdicts.parquet' d using(case_id,dispute,verdict_no,labelset)
    where z.confidence='high' and v.labelset='final' and list_contains(v.form,'raised')
    and list_contains(d.defects,'raf_waqf') and list_contains(d.rejected,z.version)),
    mapped as (select version_id,unnest(chains) sanad_id from texts)
    select distinct version_id from mapped join flagged using(sanad_id)
    join units using(version_id) where cluster_id=linked_cluster""").fetchall()
    }
    families = []
    for r in rows:
        hits = {h["v"] for group in r["hits"].values() for h in group}
        if not r["up"]:
            r["companion"] = "|".join(sorted(str(p) for p in comp[r["unit"]]))
        p = hits if r["up"] else members[r["unit"]]
        r["linked_rejection"] = bool(p & rejections)
        s = {r["v"]} if r["up"] else hits
        families.append((p | s) if hits else set())
    gaps = order(families, dates)
    for r, g in zip(rows, gaps[0], strict=True):
        r["gap"] = int(g) if np.isfinite(g) else None
    write(SAVE / f"{task}-ledger.jsonl", rows)
    up = [r for r in rows if r["up"]]
    down = [r for r in rows if not r["up"]]
    result = dict(
        profile=profile(c, up),
        companion=domains(down, "companion"),
        level=domains(up, "level"),
        law=domains(up, "law"),
        stratum=domains(rows, "stratum"),
    )
    sets = defaultdict(list)
    for i, r in enumerate(rows):
        d = "up" if r["up"] else "down"
        sets[d].append(i)
        sets[d + ("_rejected" if r["linked_rejection"] else "_other")].append(i)
        sets[r["stratum"]].append(i)
        if r["up"] and r["law"] is True:
            sets["up_law"].append(i)
    result["timing"] = {
        k: timing([rows[i] for i in ids], gaps[:, ids]) for k, ids in sets.items()
    }
    (SAVE / f"{task}-analysis.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    analyse("b-pilot")
