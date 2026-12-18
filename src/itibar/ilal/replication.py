"""T7, the replication set: published single-hadith studies against our tools (docs/prompts/ilal.md step 7;
labels/ilal/replication/; DECISIONS D216). Each study's encoding is committed before this runs on its hadith.

For each study: the corpus reports (meaning groups) whose texts carry its search phrases; the narrators it names,
found among those reports' chains; then, conclusion by conclusion, whether our network agrees:

- common links: each CL the study names is a common link (`base` or `full`) or a partial common link in our graph;
  each figure the study finds is *not* a common source is not a common link in ours;
- independent branches: our κ at the companion against the study's claim;
- wording: where 3b's entries for the readings the study discusses enter;
- dating: our first-written year and the death years of our common links against the study's dates.

Structure only. Never the verdict on authenticity.

    python -m itibar.ilal.replication      # -> out/ilal/tests/replication.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

import pandas as pd
import pyarrow.parquet as pq
import yaml

from itibar import data, paths
from itibar.ilal import cases as C
from itibar.text import normalize as N

DIR = paths.ROOT / "labels" / "ilal" / "replication"


def studies() -> list[dict]:
    """Frozen T7 studies only. Classical and catalogue readings run through itibar.cases (D218, D230)."""
    out = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(DIR.glob("*.yaml"))]
    return [s for s in out if s.get("kind", "study") == "study"]


def groups_of(st: dict, min_texts: int = 3, *, sayings=False) -> dict[int, int]:
    """Meaning groups whose texts hold the study's phrases: the first phrase or the second, and the last."""
    ph = [N.normalize_text(x) for x in st["hadith"]["search_ar"]]
    con = data.views()
    t = con.sql(f"SELECT group_id, cmp_text FROM read_parquet('{paths.OUT_DIR / 'texts.parquet'}') "
                "WHERE group_id IS NOT NULL").df()
    if sayings:
        t = con.sql(f"""SELECT DISTINCT version_id, cluster_key AS group_id, cmp_text
            FROM '{paths.OUT_DIR}/texts.parquet' JOIN '{paths.OUT_DIR}/units.parquet' USING(version_id)
            JOIN '{paths.OUT_DIR}/network_units/units.parquet' USING(cluster_id) WHERE unit='C'""").df()
    head, last = ph[:-1], ph[-1]
    hit = t[t["cmp_text"].fillna("").map(lambda s: any(h in s for h in head) and last in s)]
    n = Counter(hit["group_id"].astype(int))
    return {g: k for g, k in n.items() if k >= min_texts}


def tokens(s: str) -> list[str]:
    return N.normalize_text(s).split()


USAGE: dict[str, list[tuple[int, int]]] | None = None


def usage() -> dict[str, list[tuple[int, int]]]:
    """How the corpus chains write each narrator (step 3's usage table): written form -> [(rawi, count)]."""
    global USAGE
    if USAGE is None:
        from itibar.ilal import names as Nm
        u = pd.read_parquet(Nm.usage_path())
        USAGE = defaultdict(list)
        for k, r, n in zip(u["key"], u["rawi_id"], u["n"]):
            USAGE[k].append((int(r), int(n)))
    return USAGE


def resolve(name: str, on: set[int], names: dict[int, str]) -> list[int]:
    """The narrator on the reports' chains that the corpus most often writes as `name`: the whole name, then shorter
    prefixes of it, then a nisba in it («الزهري»); else the narrators whose name or nickname begins with it."""
    w = tokens(name)
    keys = [" ".join(w[:k]) for k in range(len(w), 0, -1) if not (k == 1 and w[0] in ("ابو", "ابن", "بن", "ام"))]
    keys += [x for x in w[1:] if x.startswith("ال")]
    u = usage()
    for k in keys:
        cand = [(n, r) for r, n in u.get(k, []) if r in on]
        if cand:
            return [max(cand)[1]]
    want = " ".join(w)
    return [r for r in on if any(f.startswith(want) for f in names.get(r, "").split(" | "))]


def context(*, sayings=False, variant: str | None = None) -> dict:
    """What T7 reads once for every study (and itibar.cases for one). `variant`: a network run under another
    common-link rule or set of books (config/common_link.yaml, `network_variants`), with that rule's partial common
    links from out/common_link_rules. The stored T7 result is the default's."""
    if variant is not None and sayings:
        raise ValueError("the variants are read for themes only")
    con = data.views()
    rw = con.sql("SELECT id, name, nickname, death_year FROM rawis").df()
    names = {int(i): f"{N.normalize_text(a or '')} | {N.normalize_text(b or '')}"
             for i, a, b in zip(rw["id"], rw["name"], rw["nickname"])}
    death = {int(i): d for i, d in zip(rw["id"], rw["death_year"]) if pd.notna(d)}
    net = paths.OUT_DIR / "network"
    links = pd.read_parquet((net if variant is None else net / "variants" / variant) / "links.parquet")
    rec = pd.read_parquet(paths.records_path(), columns=["group_id", "pcl_k2", "kappa_all", "n_chains"])
    rec = rec.set_index("group_id")
    if variant is not None:
        from itibar import common_link_rules
        rec["pcl_k2"] = rec.index.map(common_link_rules.partial_links(variant))
    chains = pd.read_parquet(paths.OUT_DIR / "network" / "chains.parquet", columns=["group_id", "first_written"])
    first = chains.groupby("group_id")["first_written"].min()
    if sayings:
        links = con.sql(f"""SELECT * REPLACE(cluster_key AS group_id) FROM
            '{paths.OUT_DIR}/network_units/links.parquet' WHERE unit='C'""").df()
        rec = con.sql(f"""SELECT r.cluster_key, r.cluster_id, b.partial pcl_k2, r.kappa_all,r.n_chains
            FROM '{paths.OUT_DIR}/sayings/records.parquet' r
            JOIN '{paths.OUT_DIR}/network_units/branching.parquet' b USING(unit_id)
            WHERE r.unit='C' AND b.k=2""").df().set_index("cluster_key")
        con.execute(f"""CREATE TEMP VIEW rep_sanads AS SELECT sanad_id id,cluster_key group_id,first_written
            FROM '{paths.OUT_DIR}/network_units/chains.parquet' WHERE unit='C'""")
        first = con.sql("SELECT group_id,min(first_written) yr FROM rep_sanads GROUP BY 1").df().set_index("group_id").yr
    return {"sayings": sayings, "con": con, "names": names, "death": death, "links": links, "rec": rec, "first": first}


def run(*, sayings=False) -> dict:
    ctx = context(sayings=sayings)
    out = {"studies": [assess(st, ctx) for st in studies()]}
    p = C.out_dir() / "tests" / ("sayings/replication.json" if sayings else "replication.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def assess(st: dict, ctx: dict, gs: dict | None = None) -> dict:
    """T7 for one study: its encoded conclusions against our structure on its meaning groups."""
    con, names, death, links, rec, first = (ctx[k] for k in ("con", "names", "death", "links", "rec", "first"))
    sayings = ctx.get("sayings", False)
    source = "rep_sanads" if sayings else "sanads"
    gs = groups_of(st, sayings=sayings) if gs is None else gs
    con.register("rep_groups", pd.DataFrame({"g": sorted(gs)}))
    on = {int(r) for (r,) in con.sql(f"""SELECT DISTINCT sr.rawi_id FROM {source} s JOIN sanad_rawis sr
                                        ON sr.sanad_id = s.id WHERE s.group_id IN (SELECT g FROM rep_groups)""").fetchall()}
    comp = set(resolve(st["hadith"]["companion"], on, names))
    cl = defaultdict(set)              # the companion's report (unit K); the meaning group (G) as a variant
    for u, g, cp, v, node in zip(links["unit"], links["group_id"], links["companion"], links["variant"],
                                 links["node"]):
        if int(g) in gs and v in ("base", "full") and str(node).startswith("r"):
            if u == "C" or (u == "K" and int(cp) in comp):
                cl[v].add(int(str(node)[1:]))
            elif u == "G":
                cl["G_" + v].add(int(str(node)[1:]))
    pcl = {int(str(x)[1:]) for g in gs if g in rec.index
           for x in (rec.at[g, "pcl_k2"] if rec.at[g, "pcl_k2"] is not None else []) if str(x).startswith("r")}
    ours_cl = cl["base"] | cl["full"]
    c = st["conclusions"]["common_links"]

    def look(items, test):
        rows = []
        for it in items:
            ids = resolve(it["name"], on, names)
            rows.append({"name": it["name"], "ref": it.get("ref"), "found": bool(ids), "rawi_ids": ids,
                         "agree": (test(set(ids)) if ids else None)})
        return rows

    hub = look([c["hub"]], lambda ids: bool(ids & ours_cl))
    hub_pcl = bool(set(hub[0]["rawi_ids"]) & pcl)
    cls = look(c.get("cl", []), lambda ids: bool(ids & (ours_cl | pcl)))
    pcls = look(c.get("pcl", []), lambda ids: bool(ids & (pcl | ours_cl)))
    not_cl = look(c.get("not_cl", []), lambda ids: not (ids & ours_cl))
    rate = lambda rows: (sum(r["agree"] is True for r in rows), sum(r["agree"] is not None for r in rows))
    kap = {int(g): int(rec.at[g, "kappa_all"]) for g in gs if g in rec.index and pd.notna(rec.at[g, "kappa_all"])}
    ours_dead = sorted({int(death[r]) for r in ours_cl if r in death and not pd.isna(death[r])})
    hub_ids = set(hub[0]["rawi_ids"])
    wording = wording_entries(gs, st, on, names, clusters=[rec.at[g, "cluster_id"] for g in gs] if sayings else None)
    res = {
        "study": st["study"], "groups": {int(g): int(n) for g, n in sorted(gs.items(), key=lambda x: -x[1])},
        "chains": int(sum(rec.at[g, "n_chains"] for g in gs if g in rec.index)),
        "common_links": {"hub": hub, "cl": cls, "pcl": pcls, "not_cl": not_cl,
                         "agree": {k: rate(v) for k, v in (("hub", hub), ("cl", cls), ("pcl", pcls),
                                                           ("not_cl", not_cl))},
                         "hub_is_partial": hub_pcl, "companion": sorted(comp),
                         "ours": sorted(ours_cl), "ours_named": {int(r): names.get(r, "").split(" | ")[-1]
                                                                 for r in ours_cl},
                         "ours_group": sorted(cl["G_base"] | cl["G_full"])},
        "independent_branches": {"claim": st["conclusions"]["independent_branches"]["claim"],
                                 "our_kappa_by_group": kap},
        "wording": wording,
        "dating": {"claim": st["conclusions"]["dating"]["claim"], "study_years": st["conclusions"]["dating"]["years"],
                   "our_first_written": {int(g): float(first.get(g)) for g in gs if g in first.index
                                         and pd.notna(first.get(g))},
                   "our_common_link_deaths": ours_dead,
                   "hub_death": [int(death[r]) for r in hub_ids if r in death]},
    }
    if sayings:
        res["clusters"] = {int(g): rec.at[g, "cluster_id"] for g in gs}
    return res


def wording_entries(gs: dict, st: dict, on: set[int], names: dict[int, str], clusters=None) -> dict:
    """Where 3b's entries enter for readings that carry one of the study's phrase words (the numbers, here)."""
    w = st["conclusions"]["wording"]
    words = {tokens(x)[0] for x in st["hadith"]["search_ar"]}
    e = pq.read_table(paths.OUT_DIR / "wording2" / "entries.parquet",
                      columns=["group_id", "site_id", "reading_id", "narrator", "cls"],
                      filters=[("cluster_id", "in", clusters)] if clusters is not None else [("group_id", "in", sorted(gs))]).to_pandas()
    if e.empty:
        return {"claim": w["claim"], "entries": 0}
    con = data.views()
    sids = sorted(set(e["site_id"]))
    con.register("rep_sites", pd.DataFrame({"s": sids}))
    s = con.sql(f"""SELECT DISTINCT site_id, reading_id, reading_cmp FROM read_parquet('{paths.OUT_DIR / "sites.parquet"}')
                    WHERE site_id IN (SELECT s FROM rep_sites) AND reading_id IS NOT NULL""").df()
    s = s[s["reading_cmp"].fillna("").map(lambda r: bool(set(r.split()) & words))]
    keep = set(zip(s["site_id"], s["reading_id"].astype(int)))
    hit = e[[(a, int(b)) in keep for a, b in zip(e["site_id"], e["reading_id"])]]
    at = Counter(int(x) for x in hit["narrator"].dropna())
    named = {n: resolve(n, on, names) for n in w.get("changes_at", [])}
    named_ids = {r for ids in named.values() for r in ids}
    return {"claim": w["claim"], "entries": int(len(hit)),
            "at": [{"rawi_id": r, "name": names.get(r, "")[:60], "n": n} for r, n in at.most_common(10)],
            "named": {k: v for k, v in named.items()},
            "share_at_named": (sum(n for r, n in at.items() if r in named_ids) / sum(at.values())) if at else None}


def main(argv: list[str] | None = None) -> None:
    out = run()
    for s in out["studies"]:
        print(s["study"], s["groups"], s["common_links"]["agree"])


if __name__ == "__main__":
    main(sys.argv[1:])
