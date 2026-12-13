"""Direct source search, prior to any climb retrieval. Keep supplemental IDs explicit."""

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from itibar import paths
from itibar.climb.blind import ROOT, read, write
from itibar.climb.packets import connection


def norm(t):
    return " ".join(
        re.findall(
            "[ء-ي]+",
            re.sub("[ً-ٰٟـ]", "", t or "").translate(str.maketrans("أإآى", "اااي")),
        )
    )


def main(extend=False):
    c = connection()
    with Path("labels/climb/critic_targets.csv").open() as file:
        seed = list(csv.DictReader(file))
    targets = [
        (
            int(r["group_id"]),
            r["case_id"],
            r["dispute"],
            int(r["version_id"]),
            int(r["rawi_id"]),
        )
        for r in seed
    ]
    additional = c.sql("""with d as (select case_id,dispute from versions where labelset='final' group by all having bool_or(list_contains(form,'raised')) and bool_or(list_contains(form,'stopped_companion') or list_contains(form,'stopped_successor')))
 select l.group_id,d.case_id,d.dispute,l.version_id,n.rawi_id from d join links l using(case_id) join names n using(case_id,dispute,labelset)
 where l.labelset='final' and l.confidence='high' and n.confidence='high' and n.role='pivot' and l.version_id is not null order by all""").fetchall()
    cases = dict(
        c.sql("select case_id,text from cases where labelset='final'").fetchall()
    )
    people = defaultdict(set)
    for case, d, r in c.sql(
        "select case_id,dispute,rawi_id from names where labelset='final' and confidence='high' and role in ('pivot','route','carrier')"
    ).fetchall():
        people[case, d].add(r)
    lines = defaultdict(set)
    for i, p in c.sql(
        "select hadith_id,unnest(list_transform(list_filter(links,lambda x:x.confidence='high'),lambda x:x.rawi_id)) from chains_extra"
    ).fetchall():
        lines[i].add(p)
    sources = c.sql(
        """select e.version_id,h.id,h.nass,e.raw,e.seg_start,e.seg_end from versions_extra e join h on e.hadith_id=h.id where h.matn_no in (6,7) and e.copy_of is null and len(e.raw)>0 order by 1"""
    ).fetchall()
    terms = [set(norm(x[3]).split()) for x in sources]
    index = defaultdict(list)
    for j, words in enumerate(terms):
        for w in words:
            index[w].append(j)
    raised = defaultdict(list)
    for g, v, t, r in c.sql(
        """select h.group_id,version_id,nass,raw from texts join h on h.id=hadith_id where matn_no between 0 and 5 and copy_of is null and len(raw)>0 order by version_id"""
    ).fetchall():
        raised[g].append((v, t, r))
    packets = []
    keys = []
    seen = set()
    if extend:
        keys = read(ROOT / "gold_keys.jsonl")
        packets = read(ROOT / "gold.jsonl")
        seen = {k.get("group") for k in keys}
        used = {k["case"] for k in keys}
        main_lines = defaultdict(set)
        c.read_parquet(str(paths.PARQUET_DIR / "sanad_rawis.parquet")).create_view("sr")
        for vid, person in c.sql(
            "with s as (select version_id,unnest(chains) sanad_id from texts) select version_id,rawi_id from s join sr using(sanad_id)"
        ).fetchall():
            main_lines[vid].add(person)
    for g, case, d, v, p in targets + additional:
        if g in seen or (extend and case in used):
            continue
        options = sorted(raised[g], key=lambda x: x[0] != v)[:3]
        if extend:
            options = sorted(
                raised[g],
                key=lambda x: (
                    -len(main_lines[x[0]] & people[case, d]),
                    x[0] != v,
                    x[0],
                ),
            )[:4]
            if not options or p not in main_lines[options[0][0]]:
                continue
        if not options:
            continue
        query = set(norm(options[0][2]).split())
        hits = Counter(
            j for w in sorted(query) if 0 < len(index[w]) <= 5000 for j in index[w]
        )

        def rank(j, case=case, d=d, p=p, hits=hits):
            common = lines[sources[j][1]] & people[case, d]
            return (hits[j] + 2 * len(common) + 3 * (p in common), hits[j], -j)

        best = sorted(hits, key=rank, reverse=True)[:5]
        if len(packets) >= 30 and (
            not best
            or rank(best[0])[0] < 9
            or not lines[sources[best[0]][1]] & people[case, d]
        ):
            continue
        if extend:
            if rank(best[0])[0] < 11:
                continue
            used.add(case)
        seen.add(g)
        i = len(packets) + 1
        packets.append(
            {
                "id": i,
                "source": cases[case],
                "raised": {a: b for a, b, _ in options},
                "stopped": {sources[j][0]: sources[j][2] for j in best},
            }
        )
        keys.append({"id": i, "case": case, "dispute": d, "pivot": p, "group": g})
        if i >= (219 if extend else 120):
            break
    if extend:
        write(ROOT / "expanded.jsonl", packets)
        write(ROOT / "expanded_keys.jsonl", keys)
        print(len(keys))
        return
    for author in ["schacht", "motzki"]:
        for item in yaml.safe_load(
            Path(f"labels/ilal/replication/climb/{author}.yaml").read_text()
        )["cases"]:
            if "source_numbers" in item:
                found = c.execute(
                    "select version_id,nass,matn_no from texts join h on hadith_id=id where h.book_id=61 and h.no_inbook in (select unnest(?)) order by 1",
                    [item["source_numbers"]],
                ).fetchall()
            else:
                pattern = "|".join(
                    norm(x)
                    if "|" not in x and "." not in x and "?" not in x
                    else x.replace("أ", "ا")
                    for x in item["patterns"]
                )
                found = []
                for pool, lv in [
                    (sources, 6),
                    (
                        (
                            (x[0], None, x[1], x[2])
                            for group in raised.values()
                            for x in group
                        ),
                        0,
                    ),
                ]:
                    n = 0
                    for row in pool:
                        if re.search(pattern, norm(row[3])):
                            found.append((row[0], row[2], lv))
                            n += 1
                            if n == 6:
                                break
            i = len(packets) + 1
            keys.append(
                {
                    "id": i,
                    "case": item["episode"],
                    "page": item["claims"][0]["printed"],
                    "author": author,
                    "pivot": None,
                }
            )
            packets.append(
                {
                    "id": i,
                    "source": item,
                    "raised": {v: t for v, t, k in found if k <= 5},
                    "stopped": {v: t for v, t, k in found if k in (6, 7)},
                }
            )
    write(ROOT / "gold.jsonl", packets)
    write(ROOT / "gold_keys.jsonl", keys)
    print(len(packets), max(len(str(x)) for x in packets))


def pilots():
    c = connection()
    packets = read(ROOT / "gold.jsonl")
    for row in packets[-9:]:
        item = row["source"]
        if "source_numbers" in item:
            numbers = {
                "amr-abu-jafar": [12898, 12899],
                "amr-abu-salama": [10487, 10488],
            }[item["episode"]]
            row["raised"] = dict(
                c.execute(
                    "select version_id,nass from texts join h on id=hadith_id where h.book_id=61 and h.no_inbook in (select unnest(?)) order by 1",
                    [numbers],
                ).fetchall()
            )
            row["stopped"] = {}
        elif not row["raised"] or not row["stopped"]:
            for key, table, code in [
                ("raised", "texts", "between 0 and 5"),
                ("stopped", "versions_extra", "in (6,7)"),
            ]:
                row[key] = dict(
                    c.sql(
                        f"""select version_id,nass from {table} join h on id=hadith_id where h.matn_no {code} and copy_of is null and regexp_matches(translate(regexp_replace(raw,'[ً-ٰٟـ]','','g'),'أإآى','اااي'),'اسلم علي يد') order by version_id limit 6"""
                    ).fetchall()
                )
    write(ROOT / "gold.jsonl", packets)


if __name__ == "__main__":
    main()
    pilots()
    main(True)
    for stem in ("", "_keys"):
        write(ROOT / f"gold{stem}.jsonl", read(ROOT / f"expanded{stem}.jsonl"))
