"""The slot map's chain-aware item (reports/wording2_predictions.md §10, item 3): how stable the frame is across
independent lines.

At a testable companion node, take two branches (two of the companion's students) with two versions or more each in
one family. Over the stretch of the family's consensus that every one of their versions covers, a position is a
consensus word outside the family's sites, or a site (one position each, whatever its span). A site is **frame for
the pair** where each branch has two covering versions or more and each branch's versions all read alike, and a
**slot** where some branch's covering versions differ; a site with fewer than two covering versions in a branch is
left out. Words outside the sites are frame where both branches read alike, as all members do. Frame agreement is the
share of frame positions where the two branches read alike; slot agreement the share of slots where their majority
readings are the same (ties to the lower reading id). Pooled over pairs, weighted by positions.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from itibar.wording2 import measure as M


def _majority(c: Counter) -> int:
    top = max(c.values())
    return min(r for r, n in c.items() if n == top)


def frame_stability(out_dir, nodes: pd.DataFrame, versions: pd.DataFrame, classes: dict | None = None) -> dict:
    """`nodes`, `versions`: a run's tables. `classes`: (report_id, branch top) -> carrier class, to split the pairs by
    the classes of their two branches."""
    t = nodes[nodes["testable"].fillna(False).astype(bool) & (nodes["depth"] == 0)]
    if not len(t):
        return {"pairs": 0}
    v = versions[versions["report_id"].isin(set(t["report_id"])) & versions["full"].fillna(False).astype(bool)
                 & ~versions["asserted"].fillna(False).astype(bool) & (versions["family"] >= 0)]
    vids = sorted(set(v["version_id"].astype(int)))
    s = pq.read_table(out_dir / "sites.parquet", columns=["site_id", "version_id", "coverage", "reading_id", "level",
                                                         "col_from", "col_to"],
                      filters=[("level", "=", "family"), ("coverage", "=", "covered")])
    s = s.filter(pc.is_in(s.column("version_id"), value_set=pa.array(vids, pa.int64()))).to_pandas()
    rd: dict[int, dict[str, int]] = defaultdict(dict)
    for sid, vid, r in zip(s["site_id"], s["version_id"], s["reading_id"]):
        rd[int(vid)][sid] = int(r)
    span = {sid: (int(a), int(b)) for sid, a, b in zip(s["site_id"], s["col_from"], s["col_to"])}
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "span_from", "span_to"]).to_pandas()
    cov = cov[cov["version_id"].isin(vids)].dropna(subset=["span_from", "span_to"])   # no span: not aligned
    rng = {int(x): (int(a), int(b)) for x, a, b in zip(cov["version_id"], cov["span_from"], cov["span_to"])}
    tot = Counter()
    by_cls: dict[str, Counter] = defaultdict(Counter)
    for rep, g in v.groupby("report_id"):
        br: dict[tuple[int, int], list[int]] = defaultdict(list)
        for vid, path, fam in zip(g["version_id"], g["path"], g["family"]):
            p = list(path)
            if len(p) >= 2 and int(vid) in rng:
                br[(int(fam), int(p[1]))].append(int(vid))
        fams: dict[int, list] = defaultdict(list)
        for (fam, top), xs in sorted(br.items()):
            if len(xs) >= 2:
                fams[fam].append((top, sorted(xs)))
        for fam, bl in fams.items():
            for i in range(len(bl)):
                for j in range(i + 1, len(bl)):
                    (ta, A), (tb, B) = bl[i], bl[j]
                    c = _pair(A, B, rd, span, rng)
                    if c is None:
                        continue
                    tot.update(c)
                    if classes is not None:
                        by_cls["/".join(sorted((str(classes.get((rep, ta), "?")),
                                                str(classes.get((rep, tb), "?")))))].update(c)

    def res(c: Counter) -> dict:
        fa = c["frame_same"] / c["frame"] if c["frame"] else np.nan
        sa = c["slot_same"] / c["slot"] if c["slot"] else np.nan
        return {"pairs": int(c["pairs"]), "frame_positions": int(c["frame"]), "slot_positions": int(c["slot"]),
                "left_out_sites": int(c["left_out"]), "frame_agreement": fa, "slot_agreement": sa,
                "gap": fa - sa if np.isfinite(fa) and np.isfinite(sa) else np.nan}
    out = res(tot)
    if classes is not None:
        out["by_class"] = {k: res(c) for k, c in sorted(by_cls.items())}
    return out


def _pair(A: list[int], B: list[int], rd: dict, span: dict, rng: dict) -> Counter | None:
    lo = max(rng[x][0] for x in A + B)
    hi = min(rng[x][1] for x in A + B)
    if hi < lo:
        return None
    def words(sid):            # the consensus words a site's columns reach (col 2p+1 is word p, 2p+2 the slot after it)
        a, b = span[sid]
        return a // 2, (b - 1) // 2
    sites = sorted({sid for x in A + B for sid in rd[x]
                    if lo <= min(words(sid)) and max(words(sid)) <= hi})
    c = Counter(pairs=1)
    inside = 0
    for sid in sites:
        inside += M._span(*span[sid])
        ra = [rd[x][sid] for x in A if sid in rd[x]]
        rb = [rd[x][sid] for x in B if sid in rd[x]]
        if len(ra) < 2 or len(rb) < 2:
            c["left_out"] += 1
            continue
        ca, cb = Counter(ra), Counter(rb)
        if len(ca) == 1 and len(cb) == 1:
            c["frame"] += 1
            c["frame_same"] += ra[0] == rb[0]
        else:
            c["slot"] += 1
            c["slot_same"] += _majority(ca) == _majority(cb)
    outside = max(0, (hi - lo + 1) - inside)
    c["frame"] += outside
    c["frame_same"] += outside
    return c
