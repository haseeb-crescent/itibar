"""Common links after independently leaving out three kinds of routes."""

from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import network as N, paths, structure
from itibar.cases import borrow, case
from itibar.ilal.replication import groups_of
from itibar.network_units import link_sets, oral_branch, scopes, unit_base, write
from itibar.wording import core

CASE_ORDER = ("classical_innama", "classical_man_kadhaba", "little_2022")
REMOVALS = ("chronology", "borrowed", "critic", "combined")
W = None
FLAGGED = {}
REJECTED = {}


def signature(r, world):
    return r.oral.rawis, r.info.unnamed_companion, world.tl.author[r.oral.book_id]


def borrowed_routes(cid, selected, recs, routes, hub, world):
    """Apply D220 to distinct oral routes, counting an eligible version once per route."""
    targets = {signature(r, world) for r in recs if r.ch.sanad_id in routes}
    if not targets or not hub:
        return set(), []
    by_sid = {r.ch.sanad_id: signature(r, world) for r in recs if r.year is not None and r.info.connected}
    items, target_of = [], {}
    why = Counter()
    for vid, rep, comp, _, weight in core.G.units.get(cid, ()):
        if vid not in selected or not comp.isdigit():
            continue
        ev = core.evidence(vid, comp, weight, why)
        if ev is None or ev.asserted:
            continue
        keys = {by_sid[sid] for sid in ev.sids if sid in by_sid}
        if not keys:
            continue
        target_of[len(items)] = keys & targets
        items.append(borrow.Item(rep, int(comp), int(vid), (borrow.ROOT_NODE, *ev.path),
                                 ev.comp, ev.wk, ev.fam, ev.full))
    target_idx = [i for i, keys in target_of.items() if keys]
    if not target_idx:
        return set(), []
    cl = borrow.Cluster(cid, items)
    scored = cl.score(target_idx, frozenset(hub))
    votes = defaultdict(dict)
    evidence = []
    for row in scored:
        for key in target_of[row["item"]]:
            vid, d = row["version_id"], row["D_hub"]
            if vid not in votes[key] or np.isfinite(d) and (
                    not np.isfinite(votes[key][vid]) or d > votes[key][vid]):
                votes[key][vid] = d
            evidence.append((key, vid, d))
    cut = borrow.m3()
    reads = {key: borrow.read_route([borrow.read_version(d, cut) for d in versions.values()])
             for key, versions in votes.items()}
    drop = {r.ch.sanad_id for r in recs if reads.get(signature(r, world)) == "looks_borrowed"}
    rec_of = {rec.ch.sanad_id: rec for rec in recs}
    sid_of = {signature(rec_of[r.sanad_id], world): r.sanad_id for r in N.distinct_routes(recs, world.tl)}
    return drop, [{"sanad_id": sid_of[key], "version_id": vid, "D_hub": value, "route_reading": reads[key]}
                  for key, vid, value in evidence]


def movement(before, after, tree):
    if before == after:
        return "same"
    if not before:
        return "gained"
    if not after:
        return "lost"
    a, b = set(before), set(after)
    removed, added = a - b, b - a
    if not removed:
        return "expanded"
    if not added:
        return "contracted"
    down = set().union(*(structure.reach(tree, v) for v in removed))
    up = set().union(*(structure.reach(structure.reverse(tree), v) for v in removed))
    if added <= down:
        return "downstream"
    if added <= up:
        return "upstream"
    return "other"


def variants(job):
    scope, c, vids = job
    rows, kappas, evidence = defaultdict(list), defaultdict(list), []
    case_sids = set().union(*(c.sids_by_version[vid] for vid in vids if vid in c.sids_by_version))
    for unit, uid, comp, corpus_chains in scopes(c):
        chains = [ch for ch in corpus_chains if ch.sanad_id in case_sids]
        if scope != "corpus" and not chains:
            continue
        b = {**unit_base(c, unit, uid, comp), "scope": scope}
        source = f"r{comp}" if unit == "R" and comp.isdigit() else None
        recs = N.prepare(c.key, chains, W.corpus, W.tl, W.passage)
        face = link_sets(c.key, recs, W)
        tree = oral_branch(c.key, recs, W).sub
        sids = {ch.sanad_id for ch in chains}
        rejected = REJECTED.get(c.cluster_id, set()) & sids
        cache = {frozenset(): face}

        def after_without(drop):
            key = frozenset(drop)
            if key not in cache:
                remaining = [ch for ch in chains if ch.sanad_id not in key]
                sub = N.prepare(c.key, remaining, W.corpus, W.tl, W.passage)
                cache[key] = link_sets(c.key, sub, W)
            return cache[key]

        bad_by_screen = {screen: flagged & sids for screen, flagged in FLAGGED.items()}
        for screen, bad in bad_by_screen.items():
            if bad or scope != "corpus":
                clean = [ch for ch in chains if ch.sanad_id not in bad]
                clean_recs = N.prepare(c.key, clean, W.corpus, W.tl, W.passage)
                kappas[screen].append(N.unit_row(b, c.key, clean_recs, W, source, full=False))
        for k, (links, partial) in face.items():
            hub = {int(v[1:]) for v in links if v.startswith("r")}
            br = set()
            if hub:
                dives = {r["sanad_id"] for r in N.route_rows(b, c.key, recs, W, k) if r["kind"] == "dive"}
                sel = vids if unit == "C" else {vid for vid in vids if c.sids_by_version.get(vid, set()) & sids}
                br, read = borrowed_routes(c.cluster_id, sel, recs, dives, hub, W)
                evidence.extend({**b, "k": k, **r} for r in read)
            for screen, bad in bad_by_screen.items():
                for name, drop in zip(REMOVALS, (bad, br, rejected, bad | br | rejected)):
                    after, af_partial = after_without(drop)[k]
                    rows[screen].append({**b, "k": k, "removal": name, "n_chains": len(chains), "n_removed": len(drop),
                                         "before": links, "after": after, "partial_before": partial,
                                         "partial_after": af_partial, "moves": movement(links, after, tree),
                                         "removed_sanads": sorted(drop)})
    return rows, kappas, evidence


def worked_cases(clusters):
    jobs = []
    for name in CASE_ORDER:
        st = case.encoding(name)
        slug = st["case"]["slug"]
        gs = sorted(groups_of(st))
        if not gs:
            continue
        path = paths.OUT_DIR / "texts.parquet"
        t = pq.read_table(path, columns=["version_id", "cmp_text", "ref_target", "ref_resolved"],
                          filters=[("group_id", "in", gs)]).to_pandas()
        vids = case.report_versions(t, case.cfg().get("report", {}).get(name), st)
        for c in clusters.values():
            if c.group_id in gs and (v := vids & c.versions.keys()):
                jobs.append((slug, c, v))
    return jobs


def run_jobs(jobs, workers):
    # Inherit the read-only borrowing data once. Workers do no Parquet or database I/O.
    from multiprocessing import get_context
    if workers == 1:
        yield from map(variants, jobs)
    else:
        with get_context("fork").Pool(workers) as pool:
            yield from pool.imap(variants, jobs, chunksize=20)


def strays(clusters, world, dest, workers, fixture, tightened_only=False):
    global W, FLAGGED, REJECTED
    W = world
    screens = ("tightened_",) if tightened_only else ("", "tightened_")
    FLAGGED = {screen: frozenset(pd.read_parquet(dest / f"{screen}flagged_links.parquet", columns=["sanad_id"])["sanad_id"])
               for screen in screens}
    REJECTED = defaultdict(set)
    if not fixture:
        critic = pd.read_parquet(dest / "critic_rejections.parquet")
        ambiguous = Counter(ch.sanad_id for c in clusters.values() for ch in c.chains)
        by_group = defaultdict(list)
        for c in clusters.values():
            by_group[c.group_id].append(c.cluster_id)
        for r in critic.itertuples(index=False):
            if pd.notna(r.linked_cluster):
                REJECTED[r.linked_cluster].add(r.sanad_id)
            elif ambiguous[r.sanad_id] == 1:
                for cid in by_group[r.group_id]:
                    REJECTED[cid].add(r.sanad_id)
    borrow.load(network=False)
    jobs = sorted((("corpus", c, c.versions.keys()) for c in clusters.values()),
                  key=lambda job: (-len(job[1].chains), job[1].cluster_id))
    # dict_keys cannot be serialized by multiprocessing.
    jobs = [(scope, c, set(vids)) for scope, c, vids in jobs]
    jobs.extend(worked_cases(clusters))
    rows, filtered, evidence = defaultdict(list), defaultdict(list), []
    for i, (moves, kappas, readings) in enumerate(run_jobs(jobs, workers), 1):
        for screen in screens:
            rows[screen].extend(moves[screen])
            filtered[screen].extend(kappas[screen])
        if not tightened_only:
            evidence.extend(readings)
        if i % 5000 == 0:
            print(f"  stray routes: {i:,}/{len(jobs):,} clusters", flush=True)
    for screen in screens:
        write(pd.DataFrame(rows[screen]), dest, screen + "link_moves")
        write(pd.DataFrame(filtered[screen]), dest, screen + "chronology_units")
    if not tightened_only:
        write(pd.DataFrame(evidence), dest, "borrowing_evidence")
