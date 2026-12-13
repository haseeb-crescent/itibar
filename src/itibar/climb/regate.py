"""Development diagnostics only. Never compute observed historical contrasts."""

import json
from collections import defaultdict

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import paths
from itibar.climb.blind import DEST, ROOT, read, write
from itibar.climb.controls import book_control, chain_control
from itibar.climb.ledger import common, routes, write_ledger
from itibar.climb.repair import speakers
from itibar.climb.retrieval import cut, development_db


def build(c, theta, dest):
    docs = pq.read_table(ROOT / "split.parquet")
    v = docs["v"].to_numpy()
    root = cut(len(v), theta)
    dev = docs["development"].to_numpy()
    assert (docs["anchor"].to_numpy()[root] == docs["anchor"].to_numpy()).all()
    c.register("clusters", pa.table({"version_id": v[dev], "family": v[root][dev]}))
    c.execute(f"""create temp table members as
 select t.version_id,family,s.anchor::varchar block_id,t.hadith_id,t.book_id,r.year,r.stratum,r.genre,t.group_id,s.lv lvl,
 t.copy_of is not null or e.copy_of is not null is_copy,
 case when s.lv!='P' then e.sids when len(t.attrib_chains)>0 then t.attrib_chains else t.chains end sids
 from texts t join clusters using(version_id) join split s on t.version_id=s.v join records r on r.id=t.hadith_id
 left join '{ROOT}/alignment.parquet' e on t.version_id=e.version_id;
 create temp table multi as select * from members where family in
 (select family from members where not is_copy group by family having count(distinct lvl)>1);
 create view extra_chains as select x.* replace (case when d.id is null then x.speaker_rawi_id else d.corrected end as speaker_rawi_id)
 from chains_extra x left join '{ROOT}/family_dialogues.parquet' d on x.hadith_id=d.id""")
    for name, file in [
        ("network", "network/chains"),
        ("chains", "chains"),
        ("books", "books"),
        ("flags", "network_units/tightened_flagged_links"),
        ("units", "units"),
        ("verdicts", "ilal/verdicts"),
    ]:
        c.read_parquet(str(paths.OUT_DIR / f"{file}.parquet")).create_view(name)
    c.read_parquet(str(paths.PARQUET_DIR / "sanad_rawis.parquet")).create_view("sr")
    c.sql("from people").create_view("rawis")
    routes(c)
    write_ledger(c, dest)


def score(c, theta):
    edges = read(DEST / "gold_edges.jsonl")
    gold = read(DEST / "gold.jsonl")
    members = dict(
        c.sql("select version_id,family from members where not is_copy").fetchall()
    )
    complete = defaultdict(list)
    # Include singleton and unrecovered gold witnesses in the route denominator.
    ids = [v for g in gold for v in g["raised"] + g["stopped"] if v]
    c.execute("alter table multi rename to saved_multi")
    c.execute(
        "create temp table multi as from members where version_id in (select unnest(?))",
        [ids],
    )
    c.execute("alter table routes rename to saved_routes")
    routes(c)
    for r in c.sql("from routes").to_arrow_table().to_pylist():
        path = r["path"]
        if (
            path
            and len(path) > 1
            and None not in path
            and (r["lvl"] == "P" or r["speaker"] == path[-1])
        ):
            complete[r["version_id"]].append(r)
    results = []
    for g in gold:
        links = [x for x in edges if x["id"] == g["id"] and x["score"] is not None]
        passed = [x for x in links if x["score"] >= theta]
        same = [
            x
            for x in passed
            if x["a"] in members and members[x["a"]] == members.get(x["b"])
        ]
        sides = [
            [r for v in g[side] for r in complete[v]] for side in ("raised", "stopped")
        ]
        eligible = all(sides) and g["pivot"] is not None
        pivot = common(*sides) if eligible else None
        results.append(
            {
                "id": g["id"],
                "retrieved": bool(links),
                "threshold": bool(passed),
                "family": bool(same),
                "eligible": eligible,
                "pivot": pivot,
                "end_to_end_exact": eligible and bool(same) and pivot == g["pivot"],
                "exact": eligible and pivot == g["pivot"],
            }
        )
    write(DEST / f"gold_{theta:.2f}.jsonl", results)
    short = read(DEST / "shortlist.jsonl")
    c.register("short", pa.Table.from_pylist(short))
    rows = (
        c.sql("""select id,base,candidate,sonnet,codex,score from short left join frame on a=least(base,candidate) and b=greatest(base,candidate)
 where not control and (sonnet='T' or codex='T') order by all""")
        .to_arrow_table()
        .to_pylist()
    )
    for r in rows:
        r.update(
            retrieved=r["score"] is not None,
            threshold=r["score"] is not None and r["score"] >= theta,
            family=r["base"] in members
            and members[r["base"]] == members.get(r["candidate"]),
        )
    write(DEST / f"shortlist_{theta:.2f}.jsonl", rows)

    def counts(data):
        return dict(
            n=len(data),
            **{
                k: sum(r[k] for r in data) for k in ("retrieved", "threshold", "family")
            },
        )

    return {
        "gold": counts(results),
        "complete": sum(r["eligible"] for r in results),
        "exact": sum(r["exact"] for r in results),
        "end_to_end_exact": sum(r["end_to_end_exact"] for r in results),
        "either": counts(rows),
        "both": counts([r for r in rows if r["sonnet"] == r["codex"]]),
    }


def main():
    choice = json.loads((DEST / "calibration.json").read_text())["selected"][
        "same_text"
    ]
    # Without a qualifying threshold, retain the two original cuts strictly
    # for negative controls and loss accounting. They enable no inference.
    baseline = choice["threshold"] if choice else 0.75
    for theta in (baseline, round(baseline + 0.05, 2)):
        if theta > 1:
            continue
        dest = ROOT / f"{theta:.2f}"
        dest.mkdir(exist_ok=True)
        c = development_db()
        if theta == baseline:
            speakers(c, family_frame=True)
        build(c, theta, dest)
        result = score(c, theta)
        result["diagnostic_only"] = choice is None
        print(result, flush=True)
        c.close()
        members, multi, rs = [
            pd.read_parquet(dest / (key + ".parquet"))
            for key in ("members", "multi", "routes")
        ]
        result.update(t1=book_control(members), t2=chain_control(multi, rs))
        (DEST / f"gates_{theta:.2f}.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )
        print(result, flush=True)


if __name__ == "__main__":
    main()


def loss_grid():
    """Loss accounting at every registered point, without choosing another cut."""
    from itibar.climb.retrieval import packed

    gold = read(DEST / "gold_edges.jsonl")
    short = read(min(DEST.glob("shortlist_0.*.jsonl")))
    docs = pq.read_table(ROOT / "split.parquet")
    versions = docs["v"].to_numpy()
    ids = set(versions[docs["development"].to_numpy()])
    parent = {}

    def root(x):
        while x in parent:
            x = parent[x]
        return x

    def stages(rows, a, b, key):
        retrieved = {key(r) for r in rows if r["score"] is not None}
        passed = [r for r in rows if r["score"] is not None and r["score"] >= threshold]
        clustered = {
            key(r)
            for r in passed
            if r[a] in ids and r[b] in ids and root(r[a]) == root(r[b])
        }
        return [len(retrieved), len({key(r) for r in passed}), len(clustered)]

    merges = packed("merges.bin")
    pos = 0
    out = []
    for i in range(20, 0, -1):
        threshold = i / 20
        while pos < len(merges) and merges[pos]["score"] >= threshold:
            x, y, _ = merges[pos]
            if versions[x] in ids:
                parent[versions[y]] = versions[x]
            pos += 1
        row = {
            "threshold": threshold,
            "gold": stages(gold, "a", "b", lambda r: r["id"]),
        }
        for group, rows in [
            ("either", short),
            ("both", [r for r in short if r["sonnet"] == r["codex"]]),
        ]:
            row[group] = stages(
                rows, "base", "candidate", lambda r: (r["base"], r["candidate"])
            )
        out.append(row)
    write(DEST / "loss_grid.jsonl", out)
