"""Post hoc network on text-layer clusters and reports. Only writes to out/network_units."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, replace

import pandas as pd

from itibar import data, load, network as N, network_stats as S, paths, structure
from itibar.network_unit_screen import breakdowns, chronology, rejected_chains, tightened_flags
from itibar.wording2 import split


@dataclass
class Cluster:
    key: int
    group_id: int
    cluster_id: str
    versions: dict[int, str]
    reports: dict[str, str]
    chains: list[load.Chain]
    by_report: dict[str, list[load.Chain]]
    sids_by_version: dict[int, set[int]]


def cluster_inputs(con, by_group):
    """One membership per cluster/sanad and per text report/sanad."""
    directory = paths.OUT_DIR
    rows = con.execute("""
        SELECT u.group_id, u.cluster_id, u.version_id, u.report_id, u.companion, u.how,
               CASE WHEN len(t.attrib_chains) > 0 THEN t.attrib_chains ELSE t.chains END AS sanads
        FROM read_parquet(?) u JOIN read_parquet(?) t USING (version_id)
        ORDER BY u.cluster_id, u.version_id, u.report_id
    """, [str(directory / "units.parquet"), str(directory / "texts.parquet")]).fetchall()
    by_sid = {ch.sanad_id: (gid, ch) for gid, chains in by_group.items() for ch in chains}
    clusters = {}
    chain_meta = pd.read_parquet(directory / "chains.parquet",
                                 columns=["sanad_id", "ends_companion", "unnamed_companion"])
    endpoint = {sid: "unnamed" if unnamed else None if ends else "none"
                for sid, ends, unnamed in chain_meta.itertuples(index=False, name=None)}
    for gid, cid, vid, rep, comp, how, sids in rows:
        if cid not in clusters:
            clusters[cid] = Cluster(len(clusters) + 1, gid, cid, {}, {}, [], defaultdict(list), defaultdict(set))
        c = clusters[cid]
        c.versions[vid], c.reports[rep] = how, comp
        for sid in sids or ():
            actual, ch = by_sid.get(sid, (None, None))
            if actual != gid:
                continue
            # The same version can belong to several reports, but a chain has one recorded endpoint.
            c.sids_by_version[vid].add(sid)
            end = endpoint[sid]
            observed = str(ch.rawis[-1]) if end is None else end
            if comp == observed:
                c.by_report[rep].append(ch)
    for c in clusters.values():
        c.chains = [by_sid[sid][1] for sid in sorted(set().union(*c.sids_by_version.values()))]
        c.by_report = {rep: list({ch.sanad_id: ch for ch in seq}.values()) for rep, seq in c.by_report.items()}
    return clusters


def scopes(c):
    yield "C", c.cluster_id, "-1", c.chains
    for rep, comp in c.reports.items():
        yield "R", rep, comp, c.by_report.get(rep, [])


def unit_base(c, unit, uid, comp):
    return {"unit": unit, "unit_id": uid, "group_id": c.group_id, "cluster_key": c.key,
            "cluster_id": c.cluster_id, "companion": int(comp) if comp.lstrip("-").isdigit() else
            {"unnamed": -2, "none": -3}[comp]}


def oral_branch(gid, recs, world):
    return N.graph(gid, [r.oral for r in recs if r.year is not None], world.oral)


def link_sets(gid, recs, world):
    """k -> (common links, the other partial ones). Under another rule there is one row, k = 0: its common links, and
    its own partial common links."""
    g = oral_branch(gid, recs, world)
    if world.link_rule != "itibar":
        b = structure.branching(g.B, g.on, g.sub, rule=world.link_rule)
        return {0: (sorted(b.common_links), sorted(b.points - set(b.common_links)))}
    out = {}
    for k in (2, 3):
        b = structure.branching(g.B, g.on, g.sub, link_k=k)
        out[k] = (sorted(b.common_links), sorted(b.pcl[k] - set(b.common_links)))
    return out


def out_dir(variant=None):
    """The default run's tables, or those of a variant of config/common_link.yaml (`network_variants`)."""
    d = paths.OUT_DIR / "network_units"
    return d if variant is None else d / "variants" / variant


SCORE_TABLES = ("links", "joins", "draws", "gains", "routes", "solitude", "tabarani")

WORLD = None
AMBIGUOUS_BREAKERS = frozenset()


def init_worker(world, ambiguous_breakers):
    global WORLD, AMBIGUOUS_BREAKERS
    WORLD, AMBIGUOUS_BREAKERS = world, ambiguous_breakers


def measure(c):
    """Use network primitives with one cluster or one report as the input bundle."""
    w = WORLD
    out = defaultdict(list)
    for unit, uid, comp, chains in scopes(c):
        if w.books is not None:
            chains = [ch for ch in chains if ch.book_id in w.books]
            if not chains:
                continue
        b = unit_base(c, unit, uid, comp)
        estimator = {**b, "unit": "G" if unit == "C" else "K"}
        source = f"r{comp}" if unit == "R" and comp.isdigit() else None
        recs = N.prepare(c.key, chains, w.corpus, w.tl, w.passage)
        row = N.unit_row(b, c.key, recs, w, source, full=True)
        g = N.graph(c.key, chains, w.corpus)
        cuts, _ = structure.dominator_cut_vertices(g.sub, structure.uncuttable(g.B)) if g.on else ([], False)
        row["cut_vertices"] = sorted(cuts)
        out["units"].append(row)
        out["chains"].extend({**N.chain_row(c.group_id, r), **b} for r in recs)
        out["links"].extend(N.link_rows(b, c.key, recs, chains, w, full=True))
        for k, (links, partial) in link_sets(c.key, recs, w).items():
            out["branching"].append({**b, "k": k, "common": links, "partial": partial})
        out["steps"].extend(N.step_rows(b, c.key, recs, w))
        joins = [{**row, **b} for row in N.joins(estimator, c.key, recs, w)]
        out["joins"].extend(joins)
        out["gains"].extend(N.gain_rows(b, c.key, recs, {r["sanad_id"]: r["cls"] for r in joins}, w, source))
        if unit == "C" or comp.isdigit():
            out["draws"].extend(N.draw_rows(b, c.key, recs, w, source))
        for k in (2, 3) if w.link_rule == "itibar" else (0,):
            out["routes"].extend({**r, "k": k} for r in N.route_rows(b, c.key, recs, w, k or None))
        if unit == "C":
            out["solitude"].extend({**r, **b} for r in N.solitude(c.key, recs, w))
            out["exceptions"].extend({**r, **b} for r in N.exception_rows(c.key, chains, w))
            hits = {r.ch.sanad_id for r in recs} - AMBIGUOUS_BREAKERS
            claims = [r for r in w.breaking.get(c.group_id, ()) if r[1] in hits]
            if claims:
                alt = replace(w, breaking={c.key: claims})
                out["tabarani"].extend({**r, **b} for r in N.tabarani_rows(c.key, recs, alt))
            out["narrator_cut"].extend({**b, "rawi_id": g.B.rawi[v], "cut": v in cuts}
                                       for v in sorted(g.on) if g.B.kind.get(v) == "narrator")
    return out


def measures(clusters, world, workers):
    breakers = {sid for rows in world.breaking.values() for _, sid in rows}
    counts = Counter(ch.sanad_id for c in clusters.values() for ch in c.chains if ch.sanad_id in breakers)
    ambiguous = {sid for sid, n in counts.items() if n > 1}
    items = sorted(clusters.values(), key=lambda c: (-len(c.chains), c.cluster_id))
    frames = defaultdict(list)
    init_worker(world, ambiguous)
    with ProcessPoolExecutor(workers, initializer=init_worker, initargs=(world, ambiguous)) if workers > 1 else             nullcontext() as pool:
        results = pool.map(measure, items, chunksize=16) if pool else map(measure, items)
        for i, result in enumerate(results, 1):
            for name, rows in result.items():
                frames[name].extend(rows)
            if i % 5000 == 0:
                print(f"  network: {i:,}/{len(items):,} clusters", flush=True)
    return {name: pd.DataFrame(rows) for name, rows in frames.items()}


def baseline_branching(item):
    gid, chains = item
    recs = N.prepare(gid, chains, WORLD.corpus, WORLD.tl, WORLD.passage)
    return [{"group_id": gid, "unit": u, "companion": c,
             "k": k, "common": common, "partial": partial}
            for u, c, sub in N.units(gid, recs, WORLD.corpus)
            for k, (common, partial) in link_sets(gid, sub, WORLD).items()]


def baseline_links(by_group, world, workers):
    init_worker(world, frozenset())
    with ProcessPoolExecutor(workers, initializer=init_worker, initargs=(world, frozenset())) if workers > 1 else \
            nullcontext() as pool:
        results = (pool.map(baseline_branching, by_group.items(), chunksize=32) if pool
                   else map(baseline_branching, by_group.items()))
        return pd.DataFrame([row for rows in results for row in rows])


def listed_units(units, selected, thresholds):
    """Sum each cluster's κ components inside the original list-matched groups."""
    kappa = [f"{kind}_{threshold}_{year}" for threshold in thresholds
             for kind in ("k", "o") for year in ("261", "all")]
    c = units.loc[units.unit.eq("C") & units.cluster_key.isin(selected.index)
                  & units.group_id.isin(S.list_groups()), ["group_id", *kappa]]
    return c.groupby("group_id", as_index=False)[kappa].sum().assign(unit="G")


def replace_cut_rate(stats, run, counts):
    """Use C's cut counts for the two descriptive P11 estimates."""
    f = S.filter_table(run)
    f["cut_rate"] = counts.groups_cut_all / counts.groups_on_path
    slot = next(i for i, r in enumerate(stats) if r["test"] == "P11" and r["stat"] == "ρ(level, solitude_partial)")
    rows = []
    for control, label in ((None, "cut_rate"), ("log_reports", "cut_rate_partial")):
        e = S.rho(f, "rank_no", "cut_rate", control)
        rows.append({**stats[slot], "stat": f"ρ(level, {label})", "point": e.point, "lo": e.lo, "hi": e.hi, "n": e.n})
    stats[:] = [r for r in stats if r["test"] != "P11" or not r["stat"].startswith("ρ(level, cut_rate")]
    stats[slot + 1:slot + 1] = rows


def score_units(con, corpus, frames):
    """Adapters to the existing score functions' G and K slots."""
    meta = S.report_meta(con)
    rawi = S.narrator_table(con, corpus)
    books = pd.read_parquet(paths.OUT_DIR / "books.parquet").set_index("book_id")
    units = frames["units"]
    cm = units.loc[units.unit.eq("C"), ["group_id", "cluster_key"]].set_index("cluster_key")
    m = cm.join(meta, on="group_id")
    m["half"] = m["group_id"].map(split.assignment(m.group_id.unique()).set_index("group_id")["half"])
    thresholds = list(corpus.scale.thresholds)
    tables = {}
    for name in SCORE_TABLES:
        df = frames.get(name, pd.DataFrame()).copy()
        if len(df):
            if name == "routes":
                df = df[df["k"].eq(2)].copy()
            if "unit" in df:
                df = df[df.unit.eq("C") | df.companion.ge(0)].copy()
                df["unit"] = df["unit"].map({"C": "G", "R": "K"})
            df["group_id"] = df["cluster_key"]
        else:
            # Keep the existing schema for an empty fixture table wherever the original run supplies it.
            old = pd.read_parquet(N.out_dir() / f"{name}.parquet")
            df = old.iloc[:0]
        tables[name] = df
    all_stats, all_scores = [], []
    for half in ("full", "development", "held_out"):
        take = m if half == "full" else m[m.half.eq(half)]
        t = {name: df[df.group_id.isin(take.index)] if len(df) else df for name, df in tables.items()}
        cuts = frames["narrator_cut"]
        n = (cuts[cuts.cluster_key.isin(take.index)].groupby("rawi_id")["cut"]
             .agg(groups_on_path="size", groups_cut_all="sum"))
        # The unscoped evaluator reads the units table only for P12. Its
        # confirmed matches and sample floor are at source-group grain.
        t["units"] = listed_units(units, take, thresholds)
        run = S.Run("post_hoc", t, take.drop(columns=["group_id", "half"]), rawi, books, thresholds)
        stats, scores = S.evaluate(run)
        replace_cut_rate(stats, run, n)
        print(f"  scores ({half}): {len(scores)}", flush=True)
        all_stats.extend({**r, "half": half, "unit": {"G": "C", "K": "R"}.get(r["unit"], r["unit"])} for r in stats)
        all_scores.extend({**r, "half": half} for r in scores)
    return pd.DataFrame(all_stats), pd.DataFrame(all_scores).rename(columns={"G": "C", "K": "R"})


def write(df, dest, name):
    path = dest / f"{name}.parquet"
    temp = path.with_suffix(".parquet.tmp")
    df.to_parquet(temp, index=False)
    temp.replace(path)


def write_scores(con, corpus, dest):
    frames = {name: pd.read_parquet(dest / f"{name}.parquet")
              for name in (*SCORE_TABLES, "units", "narrator_cut") if (dest / f"{name}.parquet").exists()}
    for name, df in zip(("stats", "scores"), score_units(con, corpus, frames)):
        write(df, dest, name)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--stage", choices=["all", "network", "score", "audit", "mixing", "strays", "baseline", "tighten"], default="all")
    parser.add_argument("--fixture", action="store_true", help="Allow fixture inputs without identity and ʿilal tables")
    parser.add_argument("--variant", choices=sorted(N.common_link_variants()),
                        help="the network tables under another common-link rule or set of books; writes "
                             "out/network_units/variants/<name> and nothing else")
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("--workers must be at least one")
    dest = out_dir(args.variant)
    dest.mkdir(parents=True, exist_ok=True)
    con = data.views()
    if args.variant:
        by_group = load.chains_by_group(con)
        world = N.world(con, by_group, variant=args.variant)
        for name, df in measures(cluster_inputs(con, by_group), world, args.workers).items():
            write(df, dest, name)
        return
    if args.stage in ("all", "audit"):
        identity = paths.OUT_DIR / "identity"
        flags = chronology(con, load.corpus(con), None if args.fixture else identity)
        write(flags, dest, "flagged_links")
        for name, summary in breakdowns(flags, con).items():
            write(summary, dest, name)
        if not args.fixture:
            write(rejected_chains(con), dest, "critic_rejections")
        print(f"{len(flags):,} flagged link occurrences", flush=True)
    if args.stage in ("all", "audit", "tighten"):
        if args.stage == "tighten":
            flags = pd.read_parquet(dest / "flagged_links.parquet")
        tightened = tightened_flags(flags)
        write(tightened, dest, "tightened_flagged_links")
        for name, summary in breakdowns(tightened, con).items():
            write(summary, dest, "tightened_" + name)
        print(f"{len(tightened):,} link occurrences under the dates screen", flush=True)
    if args.stage == "audit":
        return
    if args.stage == "score":
        write_scores(con, load.corpus(con), dest)
        return
    by_group = load.chains_by_group(con)
    world = N.world(con, by_group)
    if args.stage in ("all", "baseline"):
        write(baseline_links(by_group, world, args.workers), dest, "baseline_branching")
        if args.stage == "baseline":
            return
    clusters = cluster_inputs(con, by_group)
    print(f"{len(clusters):,} text clusters", flush=True)
    if args.stage in ("all", "network"):
        for name, df in measures(clusters, world, args.workers).items():
            write(df, dest, name)
    if args.stage == "all":
        write_scores(con, world.corpus, dest)
    if args.stage in ("all", "mixing"):
        from itibar.network_unit_mixing import mixing
        mixing(con, clusters, by_group, world, dest, args.workers)
    if args.stage in ("all", "strays", "tighten"):
        from itibar.network_unit_strays import strays
        strays(clusters, world, dest, args.workers, args.fixture, tightened_only=args.stage == "tighten")


if __name__ == "__main__":
    main()
