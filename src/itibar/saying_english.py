"""D258. Select the reader's exact sources and reuse across pages and kinds."""
from collections import Counter

from itibar import paths, translate as tr

KINDS = ("opening", "text")


def lookup(english):
    index = {}
    for kind in KINDS:
        rows = {}
        # Existing theme readings take precedence. Preserve the reader's
        # last-key-wins rule for duplicate theme openings.
        for name in (kind, KINDS[1 - KINDS.index(kind)]):
            for table in (name, "saying_" + name):
                by_sha = {r["source_sha"]: r for r in english.get(table, {}).values()}
                for digest, row in by_sha.items():
                    rows.setdefault(digest, row)
        index[kind] = rows
    return index


def sources(groups=None, root=tr.DIR):
    from itibar.site.sayings import SayingCorpus
    import pyarrow.parquet as pq

    corpus = SayingCorpus(paths.PARQUET_DIR, paths.OUT_DIR, paths.REPORTS_DIR, groups, translations=root)
    try:
        openings = dict(corpus.con.sql("SELECT group_id, opening FROM reports ORDER BY group_id").fetchall())
        texts = corpus.representatives(min(openings, default=0), max(openings, default=0))
        queue = paths.OUT_DIR / "sayings/missing_openings.parquet"
        # Include all current openings for coverage, including exact theme
        # matches omitted by the queue. Ignore obsolete queued sources.
        queued = set(pq.read_table(queue, columns=["opening"])["opening"].to_pylist())
        pages = {"opening": [(s, {}) for s in openings.values() if s],
                 "text": [(texts[k]["content"], {"opening": s}) for k, s in openings.items()
                          if k in texts and texts[k]["content"]]}
        pages["opening"].sort(key=lambda pair: pair[0] not in queued)
        stale = {kind: {key for key, row in tr.read("saying_" + kind, root).items()
                        if key != row["source_sha"] or tr.sha(row["source"]) != key} for kind in KINDS}
        return select(pages, corpus.readings, stale)
    finally:
        corpus.con.close()


def select(pages, readings, stale=None):
    todo, summary, seen = {}, {}, {}
    for kind in KINDS:
        work = todo[kind] = {}
        counts = Counter()
        for source, context in pages[kind]:
            digest = tr.sha(source)
            if seen.setdefault(digest, source) != source:
                raise ValueError("Source hash collision")
            counts[digest] += 1
            if digest not in readings[kind] and not any(digest in batch for batch in todo.values()):
                work[digest] = (source, context)
        missing = sum(n for digest, n in counts.items() if digest not in readings[kind])
        summary["saying_" + kind] = dict(items=sum(counts.values()), distinct=len(counts),
            current=sum(counts.values()) - missing, missing=missing,
            stale=sum(counts[k] for k in (stale or {}).get(kind, ())),
            pending=len(work), reused=sum(counts.values()) - len(work))
    return todo, summary
