"""Recompute network cuts on exact development witness sets. Never reuse a group's cut."""

from collections import defaultdict
from functools import cache

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import config, data, load, network
from itibar.climb.ledger import ROOT


def run():
    directories = sorted((ROOT / "development").glob("0.*"))
    if not directories:
        return
    con = data.views()
    corpus = load.corpus(con)
    groups = set()
    for directory in directories:
        groups.update(
            pq.read_table(directory / "multi.parquet", columns=["group_id"])[
                "group_id"
            ].to_pylist()
        )
    groups.discard(None)
    source = {
        c.sanad_id: c
        for cs in load.chains_by_group(con, sorted(groups)).values()
        for c in cs
    }
    persons = {
        rid: (grade, city)
        for rid, grade, city in con.sql("SELECT id,rank_no,iqama FROM rawis").fetchall()
    }
    laws = config.load("structure")["network"]

    @cache
    def cut(family, ids, start):
        if not ids:
            return None
        k = network.kappas(
            family,
            [source[i] for i in ids],
            corpus,
            source=f"r{start}" if start else None,
        )
        return k["all"][0]

    for directory in directories:
        levels = defaultdict(set)
        bad = set()
        paths = {}
        carriers = []
        people = []
        for row in pq.read_table(directory / "routes.parquet").to_pylist():
            sid, f, lvl = row["sanad_id"], row["family"], row["lvl"]
            path = row["path"] or []
            for i, rid in enumerate(path):
                if rid is not None:
                    grade, city = persons.get(rid, (None, None))
                    people.append(
                        {
                            "family": f,
                            "lvl": lvl,
                            "sanad_id": sid,
                            "position": i,
                            "rawi_id": rid,
                            "rank_no": grade,
                            "iqama": city,
                            "speaker": row["speaker"] == rid and i == len(path) - 1,
                        }
                    )
            if row["flagged"]:
                bad.add(sid)
            if lvl != "P":
                if (
                    not path
                    or None in path
                    or not row["speaker"]
                    or path[-1] != row["speaker"]
                ):
                    continue
                if len(path) > 1 and path[0] == path[1]:
                    path = path[1:]
                source[sid] = load.Chain(
                    sid,
                    0,
                    row["book_id"],
                    tuple(path),
                    6 if lvl == "C" else 7,
                    None,
                    None,
                    6 if lvl == "C" else 7,
                )
            paths[sid] = path
            levels[f, lvl, row["speaker"]].add(sid)
        pivots = defaultdict(set)
        for pair in pq.read_table(directory / "ledger.parquet").to_pylist():
            if pair["shared"] is not None:
                for level in ("higher", "lower"):
                    pivots[pair["family"], pair[level]].add(pair["shared"])
        cuts = []
        for (family, lvl, speaker), ids in sorted(levels.items()):

            def add(
                selected,
                root,
                pivot,
                cuts=cuts,
                family=family,
                lvl=lvl,
                speaker=speaker,
                bad=bad,
            ):
                cuts.append(
                    {
                        "family": family,
                        "lvl": lvl,
                        "speaker": speaker,
                        "pivot": pivot,
                        "chains": len(selected),
                        "kappa": cut(family, tuple(sorted(selected)), root),
                        "screened_kappa": cut(
                            family, tuple(sorted(selected - bad)), root
                        )
                        if lvl == "P"
                        else None,
                    }
                )

            add(ids, speaker, None)
            for pivot in sorted(pivots[family, lvl]):
                selected = {sid for sid in ids if pivot in paths[sid][1:]}
                if not selected:
                    continue
                add(selected, pivot, pivot)
                for sid in sorted(selected):
                    path = paths[sid]
                    student = path[path.index(pivot, 1) - 1]
                    carriers.append(
                        {
                            "family": family,
                            "lvl": lvl,
                            "pivot": pivot,
                            "sanad_id": sid,
                            "student": student,
                            "rank_no": persons.get(student, (None, None))[0],
                        }
                    )
        chapters = []
        for row in pq.read_table(directory / "chapters.parquet").to_pylist():
            if row["level"] == 1:
                chapters.append(
                    {
                        **row,
                        **{
                            k: row["name"] in laws[k]
                            for k in ("law_chapters", "law_chapters_narrow")
                        },
                    }
                )
        for key, rows in (
            ("cuts", cuts),
            ("carriers", carriers),
            ("positions", people),
            ("law", chapters),
        ):
            if rows:
                pq.write_table(
                    pa.Table.from_pylist(rows),
                    directory / f"{key}.parquet",
                    compression="zstd",
                )
        print(directory.name, len(cuts), "family-level and branch cuts")


if __name__ == "__main__":
    run()
