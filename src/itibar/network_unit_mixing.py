"""How much of each meaning group is inside its largest text cluster."""

from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext

import pandas as pd

from itibar import network as N, network_stats, paths
from itibar.flow import vertex_connectivity
from itibar.network_units import write
from itibar.structure import uncuttable
from itibar.text import align


IDF = {}


def init_passages(idf):
    global IDF
    IDF = idf


def consensus(items):
    seqs, base = [], None
    for vid, cmp, seg, ana, stored_base, morph in items:
        seq = align.Seq(vid, cmp, seg, [], [], "", 0, [morph.get(a, ()) for a in ana], [], [], False, "full")
        seqs.append(seq)
        if vid == stored_base:
            base = seq
    if len(seqs) == 1:
        return seqs[0]
    if base is None:
        return align._family_alignment(seqs)[1]
    maps = [align._mapping(align.align_pair(seq, base), len(base)) if seq is not base
            else (list(range(len(base))), {}) for seq in seqs]
    tokens = align._consensus(base, seqs, maps)
    return align.Cons(tokens) if tokens else base


def passage_group(job):
    gid, largest, families = job
    anchor_fams = families.get(largest)
    other_clusters = [cid for cid in families if cid != largest]
    if not anchor_fams:
        return []
    anchor = consensus(anchor_fams[min(anchor_fams)])
    return [{"group_id": gid, "largest_cluster": largest, "cluster_id": cid,
             "shared_passage": any(align._hits(consensus(items), anchor, IDF) for items in families[cid].values())}
            for cid in sorted(other_clusters)]


def passage_inputs(con, clusters, largest):
    # §8 measures family consensuses against the anchor family's consensus. The
    # committed coverage supplies family membership and its chosen base.
    use = {c.cluster_id for c in clusters.values() if c.group_id in largest}
    q = {cid: clusters[cid] for cid in use}
    select = pd.DataFrame([(c.group_id, c.cluster_id, vid) for c in q.values()
                           for vid, how in c.versions.items() if how == "text"],
                          columns=["group_id", "cluster_id", "version_id"])
    if select.empty:
        return []
    con.register("passage_members", select)
    src = paths.OUT_DIR
    rows = con.execute("""
        SELECT m.group_id, m.cluster_id, m.version_id, t.tok_cmp, t.tok_seg, t.tok_ana, c.base_version,
               coalesce(c.family, 0) AS family
        FROM passage_members m JOIN read_parquet(?) t USING (version_id)
        LEFT JOIN read_parquet(?) c USING (cluster_id, version_id)
        WHERE len(t.tok_cmp) > 0
        ORDER BY m.group_id, m.cluster_id, family, m.version_id
    """, [str(src / "texts.parquet"), str(src / "coverage.parquet")]).fetchall()
    con.unregister("passage_members")
    morph = {a: value.get("roots", ()) for a, value in align.M.load().items()}
    groups = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for gid, cid, vid, cmp, seg, ana, base, fam in rows:
        if cid == largest[gid] and fam:
            continue
        groups[gid][cid][fam].append((vid, cmp, seg, ana, base))
    # Only the analyses' actual tokens and root candidates need to cross process boundaries.
    jobs = []
    for gid, by_cid in groups.items():
        payload = {cid: {f: [(*row, {a: morph[a] for a in row[3] if a in morph}) for row in group]
                         for f, group in by_fam.items()} for cid, by_fam in by_cid.items()}
        jobs.append((gid, largest[gid], payload))
    return jobs


def passages(con, clusters, largest, workers):
    jobs = passage_inputs(con, clusters, largest)
    idf = align.idf_words() if jobs else {}
    init_passages(idf)
    with ProcessPoolExecutor(workers, initializer=init_passages, initargs=(idf,)) if workers > 1 and jobs else             nullcontext() as pool:
        rows = pool.map(passage_group, jobs, chunksize=16) if pool else map(passage_group, jobs)
        return pd.DataFrame([r for group in rows for r in group],
                            columns=["group_id", "largest_cluster", "cluster_id", "shared_passage"])


def kappa(gid, chains, world):
    g = N.graph(gid, [ch for ch in chains if world.tl.first_written(ch)[0] is not None], world.corpus)
    return vertex_connectivity(g.sub, N.PROPHET, N.SINK, uncuttable(g.B)).value if g.on else 0


def slices(con, by_group, world, groups):
    books = pd.read_parquet(paths.OUT_DIR / "books.parquet").set_index("book_id")
    book_name = books["name"].to_dict()
    collection = books["genre"].fillna("Unclassified").to_dict()
    book_rows, genre_rows = [], []
    for gid, chains in by_group.items():
        by_book, by_genre = defaultdict(list), defaultdict(list)
        for ch in chains:
            by_book[ch.book_id].append(ch)
            by_genre[collection.get(ch.book_id, "Unclassified")].append(ch)
        book_rows.extend((gid, bid, book_name.get(bid, str(bid)), len(xs), kappa(gid, xs, world))
                         for bid, xs in by_book.items())
        genre_rows.extend((gid, genre, len(xs), kappa(gid, xs, world)) for genre, xs in by_genre.items())
    by_book = pd.DataFrame(book_rows, columns=["group_id", "book_id", "book", "chains", "lines"])
    by_genre = pd.DataFrame(genre_rows, columns=["group_id", "collection", "chains", "lines"])
    chapters = network_stats.report_meta(con).chapters.rename("chapter").explode().fillna("Unclassified")
    full = groups[["group_id", "chains", "lines"]]
    by_chapter = full.join(chapters, on="group_id")
    by_chapter["chapter"] = by_chapter["chapter"].fillna("Unclassified")
    by_both = by_genre.join(chapters, on="group_id")
    by_both["chapter"] = by_both["chapter"].fillna("Unclassified")
    return [(full.assign(scope="Corpus"), ["scope"]), (by_book, ["book_id", "book"]),
            (by_genre, ["collection"]), (by_chapter, ["chapter"]), (by_both, ["collection", "chapter"])]


def summarize(frame, dimensions, shares):
    frame = frame.join(shares, on="group_id").assign(groups=1)
    den = frame.groupby(dimensions)[["groups", "chains", "lines"]].sum()
    out = []
    for cut in (0.8, 0.5):
        below = frame[frame.largest_share.lt(cut)]
        hits = below.groupby(dimensions)[["groups", "chains", "lines"]].sum().reindex(den.index, fill_value=0)
        frac = hits / den.where(den > 0)
        out.append(den.add_suffix("_all").join(hits.add_suffix("_below")).join(frac.add_suffix("_share"))
                   .reset_index().assign(cutoff=cut))
    return pd.concat(out, ignore_index=True)


def mixing(con, clusters, by_group, world, dest, workers):
    by_gid = defaultdict(list)
    for c in clusters.values():
        by_gid[c.group_id].append(c)
    largest = {}
    rows, members = [], []
    g0 = pd.read_parquet(N.out_dir() / "units.parquet")
    all_lines = g0[g0.unit.eq("G")].set_index("group_id")["k_all_all"].to_dict()
    totals = dict(con.execute("""
        SELECT group_id, count(*) FROM read_parquet(?) WHERE group_id IS NOT NULL GROUP BY group_id
    """, [str(paths.OUT_DIR / "texts.parquet")]).fetchall())
    outside = {v for (v,) in con.execute("""
        SELECT DISTINCT version_id FROM read_parquet(?) u JOIN read_parquet(?) t USING (version_id)
        WHERE u.group_id IS DISTINCT FROM t.group_id
    """, [str(paths.OUT_DIR / "units.parquet"), str(paths.OUT_DIR / "texts.parquet")]).fetchall()}
    for (gid,) in con.sql("SELECT id FROM meaning_groups ORDER BY id").fetchall():
        sizes = [(sum(v not in outside for v in c.versions), c.cluster_id, c) for c in by_gid[gid]]
        ranked = sorted(((n, cid, c) for n, cid, c in sizes if n), key=lambda row: (-row[0], row[1]))
        n = sum(row[0] for row in ranked)
        n0, c0 = ranked[0][:2] if ranked else (0, None)
        if len(ranked) > 1:
            largest[gid] = c0
        rows.append((gid, totals.get(gid, 0), n, len(ranked), sum(size >= 2 for size, _, _ in ranked),
                     c0, n0, n0 / n if n else None, len(by_group.get(gid, ())), all_lines.get(gid, 0)))
        members.extend((gid, c.cluster_id, size, sum(h == "text" and v not in outside for v, h in c.versions.items()),
                        len(c.chains), c.cluster_id == c0) for size, _, c in ranked)
    groups = pd.DataFrame(rows, columns=["group_id", "source_versions", "assigned_versions", "n_clusters", "n_non_singleton",
                                         "largest_cluster", "largest_versions", "largest_share", "chains", "lines"])
    sizes = pd.DataFrame(members, columns=["group_id", "cluster_id", "versions", "text_versions", "chains", "largest"])
    write(sizes, dest, "mixing_clusters")
    print("  mixing: scanning for shared passages", flush=True)
    pairs = passages(con, clusters, largest, workers)
    pairs = sizes.loc[~sizes.largest, ["group_id", "cluster_id"]].merge(pairs, how="left", on=["group_id", "cluster_id"])
    write(pairs, dest, "mixing_passages")
    counts = pairs.groupby("group_id")["shared_passage"].agg(shared_clusters="sum", compared_clusters="count")
    groups = groups.join(counts, on="group_id").fillna({"shared_clusters": 0, "compared_clusters": 0})
    write(groups, dest, "mixing_groups")
    print("  mixing: calculating collection and chapter shares", flush=True)
    shares = groups.set_index("group_id")["largest_share"]
    for (frame, columns), name in zip(slices(con, by_group, world, groups),
                                     ("corpus", "book", "collection", "chapter", "collection_chapter")):
        write(summarize(frame, columns, shares), dest, "mixing_" + name)
