"""Units (D134-D136): text clusters (versions of one saying, found from their words alone) inside each meaning
group, and reports (cluster x companion).

Similarity of two versions: their kept tokens (frame and quoted words; insertions, doubt markers and notes are left
out) as a set of words and adjacent word pairs, each weighted by its idf over all grouped versions. With
I = weight of the shared items and A, B the two weights,

    dice = 2I / (A + B)        containment = I / min(A, B)
    score = max(dice, containment * m / (m + K))           m = words of the shorter version

so a fragment counts as the same saying when it is contained in a longer version, more surely the longer it is
(K = config `text.yaml: cluster.k`). Versions are taken longest first; each joins the cluster holding its most
similar member if that score reaches the calibrated threshold θ (`text.yaml: cluster.theta`, from labelled pairs:
`calibrate`), else starts a new one. Single link lets a fragment of a long composite text join it; DECISIONS D134
gives the alternatives. The order of placement can split one saying (two forms that each started a cluster before
the versions between them came), so two clusters of a group then merge when a version of one and a version of the
other have a Dice score of at least `cluster.merge` (Dice, so that a long text holding two sayings does not bridge
them).

Versions with no words of their own (same_as, similar_to, the except kinds, a later chain with no text) join the
cluster of the version their reference resolves to (`how = ref`): the compiler's assertion, kept apart from
`how = text`. Versions outside every meaning group get no unit.

Reports: each member is placed under the companion(s) its chains end with (`companions` in texts.parquet: a
narrator id, "unnamed" for the unnamed companion, "none" for a chain that stops below the companions). A version
whose chains reach k companions is in k reports, with weight 1/k each.

Ids are stable for the same input: cluster `c<group>-<anchor>` with the anchor the smallest version id among its
text members; report `<cluster>-<companion>`.

The no-peeking rule holds: nothing here reads a chain except the companion at its top."""

from __future__ import annotations

import json
import math
import os
import random
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from itibar import paths

VERSION = 1
CONFIG = paths.CONFIG_DIR / "text.yaml"
TEXT_SEGS = ("frame", "quoted")
INHERIT_KINDS = ("same_as", "similar_to", "same_except", "similar_except", "no_text")
REF_HOPS = 6


def config() -> dict:
    with open(CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f)


def units_path():
    return paths.OUT_DIR / "units.parquet"


# ---------------------------------------------------------------- features and similarity

def words_of(tok_cmp, tok_seg) -> list[str]:
    return [w for w, s in zip(tok_cmp or (), tok_seg or ()) if s in TEXT_SEGS and w]


def items_of(words: list[str]) -> set[str]:
    out = set(words)
    out.update(a + "_" + b for a, b in zip(words, words[1:]))
    return out


IDF_GRID = 2 ** 20      # idf values are multiples of 1/IDF_GRID (D158)


def idf_table(docs: list[set[str]]) -> dict[str, float]:
    """idf on a binary grid: every value is a multiple of 2^-20, so any sum of them is exact in floating point and
    the same in every order (a set of strings is iterated in an order that changes with Python's per-process hash
    seed; plain float sums over it differed in the last bit between runs and moved clusters, D158)."""
    df: dict[str, int] = defaultdict(int)
    for d in docs:
        for t in d:
            df[t] += 1
    n = max(1, len(docs))
    return {t: round(math.log((n + 1) / (c + 0.5)) * IDF_GRID) / IDF_GRID for t, c in df.items()}


def score(a: set[str], b: set[str], wa: float, wb: float, ma: int, mb: int, idf: dict[str, float], k: float) -> float:
    if not a or not b or wa <= 0 or wb <= 0:
        return 0.0
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    inter = sum(idf.get(t, 0.0) for t in small if t in big)
    dice = 2 * inter / (wa + wb)
    m = min(ma, mb)
    cont = inter / min(wa, wb) * (m / (m + k))
    return max(dice, cont)


# ---------------------------------------------------------------- clustering one group

def cluster_group(args) -> list[tuple[int, int, float]]:
    """[(version_id, anchor version_id, score)] for the text members of one group. Longest first, each version
    joins the cluster of its best-scoring placed version if that score reaches theta, else starts one. Two
    clusters then merge when a version of one has a Dice score of at least `merge` with a version of the other
    (Dice, not containment: a long text holding two sayings would bridge their clusters): the order of placement
    split one saying («أسبغوا الوضوء فإن أبا القاسم قال ويل للأعقاب من النار» against «ويل للأعقاب من النار
    أسبغوا الوضوء»)."""
    members, idf, theta, k, index_idf = args[:5]
    merge = args[5] if len(args) > 5 else None
    # members: [(version_id, n_words, items)]
    members = sorted(members, key=lambda r: (-r[1], r[0]))
    weight = {vid: sum(idf.get(t, 0.0) for t in it) for vid, _, it in members}
    clusters: list[list[int]] = []
    of: dict[int, int] = {}            # version -> cluster index
    index: dict[str, list[int]] = defaultdict(list)   # item -> versions placed so far
    links: list[tuple[int, int]] = []
    info = {vid: (n, it) for vid, n, it in members}
    out = []
    for vid, n, it in members:
        # candidates: placed versions sharing an item at least `index_idf` rare
        cand: dict[int, int] = {}
        for t in it:
            if idf.get(t, 0.0) < index_idf:
                continue
            for u in index.get(t, ()):
                cand[u] = cand.get(u, 0) + 1
        best_c, best_s = None, 0.0
        strong = set()
        scored = []
        for u in sorted(cand):
            nu, iu = info[u]
            s = score(it, iu, weight[vid], weight[u], n, nu, idf, k)
            c = of[u]
            scored.append((u, c, s, iu))
            if s > best_s or (s == best_s and best_c is not None and c < best_c):
                best_c, best_s = c, s
        # merge links are judged against the final best cluster, not the best so far (which depended on the order
        # the candidates were visited, D158)
        if merge is not None:
            for u, c, s, iu in scored:
                if s >= merge and c != best_c:
                    inter = sum(idf.get(x, 0.0) for x in (it if len(it) <= len(iu) else iu) if x in (iu if len(it) <= len(iu) else it))
                    if 2 * inter / (weight[vid] + weight[u]) >= merge:
                        strong.add(c)
        if best_c is not None and best_s >= theta:
            clusters[best_c].append(vid)
            of[vid] = best_c
        else:
            of[vid] = len(clusters)
            clusters.append([vid])
            best_s = 1.0
        for t in it:
            if idf.get(t, 0.0) >= index_idf:
                index[t].append(vid)
        out.append((vid, of[vid], round(best_s, 4)))
        for c in strong:
            links.append((of[vid], c))
    # merges (union-find over cluster indices, the smaller index the root: deterministic)
    root = list(range(len(clusters)))

    def find(x):
        while root[x] != x:
            root[x] = root[root[x]]
            x = root[x]
        return x
    for a, b in links:
        ra, rb = find(a), find(b)
        if ra != rb:
            root[max(ra, rb)] = min(ra, rb)
    groups: dict[int, list[int]] = defaultdict(list)
    for c in range(len(clusters)):
        groups[find(c)].extend(clusters[c])
    anchor = {c: min(groups[find(c)]) for c in range(len(clusters))}
    return [(vid, anchor[c], s) for vid, c, s in out]


# ---------------------------------------------------------------- build

COLS = ["version_id", "hadith_id", "group_id", "kind", "tok_cmp", "tok_seg", "ref_target", "companions"]


def _load():
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=COLS).to_pydict()
    return t


def _prepare(t: dict, cfg: dict):
    n = len(t["version_id"])
    words = [words_of(c, s) for c, s in zip(t["tok_cmp"], t["tok_seg"])]
    text_rows = [i for i in range(n) if t["group_id"][i] is not None and len(words[i]) >= cfg["min_words"]
                 and t["kind"][i] in ("full", "partial")]
    items = {i: items_of(words[i]) for i in text_rows}
    idf = idf_table([items[i] for i in text_rows])
    by_group: dict[int, list] = defaultdict(list)
    for i in text_rows:
        by_group[t["group_id"][i]].append((t["version_id"][i], len(words[i]), items[i]))
    return words, text_rows, items, idf, by_group


def cluster_all(by_group: dict, idf: dict, theta: float, cfg: dict, workers: int | None = None) -> dict:
    """version id -> (group, anchor, score) for every text member."""
    jobs = []
    for g in sorted(by_group):
        mem = by_group[g]
        sub_idf = {x: idf[x] for _, _, it in mem for x in it}
        jobs.append((g, (mem, sub_idf, theta, cfg["k"], cfg["index_idf"], cfg.get("merge"))))
    workers = workers or min(8, os.cpu_count() or 2)
    assign: dict[int, tuple[int, int, float]] = {}
    if workers > 1 and len(jobs) > 50:
        with ProcessPoolExecutor(workers) as ex:
            for (g, _), res in zip(jobs, ex.map(cluster_group, [j for _, j in jobs], chunksize=64)):
                for vid, anchor, s in res:
                    assign[vid] = (g, anchor, s)
    else:
        for g, j in jobs:
            for vid, anchor, s in cluster_group(j):
                assign[vid] = (g, anchor, s)
    return assign


def build(workers: int | None = None, theta: float | None = None) -> dict:
    t0 = time.time()
    cfg = config()["cluster"]
    theta = cfg["theta"] if theta is None else theta
    k = cfg["k"]
    t = _load()
    n = len(t["version_id"])
    words, text_rows, items, idf, by_group = _prepare(t, cfg)
    assign = cluster_all(by_group, idf, theta, cfg, workers)

    # inherited membership through resolved references
    row_of = {v: i for i, v in enumerate(t["version_id"])}
    how: dict[int, str] = {v: "text" for v in assign}
    for i in range(n):
        vid = t["version_id"][i]
        if vid in assign:
            continue
        tgt, hops = t["ref_target"][i], 0
        while tgt is not None and tgt not in assign and hops < REF_HOPS:
            j = row_of.get(tgt)
            tgt = t["ref_target"][j] if j is not None else None
            hops += 1
        if tgt is not None and tgt in assign:
            g, anchor, _ = assign[tgt]
            assign[vid] = (g, anchor, None)
            how[vid] = "ref"

    # rows: one per version x companion
    out = {c: [] for c in SCHEMA.names}
    size = defaultdict(int)
    tsize = defaultdict(int)
    for vid, (g, anchor, s) in assign.items():
        size[(g, anchor)] += 1
        if how[vid] == "text":
            tsize[(g, anchor)] += 1
    reports_of = defaultdict(set)
    rows = []
    for vid in sorted(assign):
        g, anchor, s = assign[vid]
        i = row_of[vid]
        comps = sorted(set(t["companions"][i] or ())) or ["none"]
        cid = f"c{g}-{anchor}"
        for c in comps:
            reports_of[cid].add(c)
            rows.append((vid, t["hadith_id"][i], g, cid, f"{cid}-{c}", c, how[vid], s, len(comps), 1.0 / len(comps),
                         size[(g, anchor)], tsize[(g, anchor)]))
    for r in rows:
        for k_, v in zip(SCHEMA.names, r + (len(reports_of[r[3]]),)):
            out[k_].append(v)
    tbl = pa.table(out, schema=SCHEMA)
    units_path().parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tbl, units_path(), compression="zstd")
    grouped = sum(1 for g in t["group_id"] if g is not None)
    stats = {
        "versions": n, "grouped": grouped, "in_units": len(assign),
        "by_text": sum(1 for v in how.values() if v == "text"), "by_ref": sum(1 for v in how.values() if v == "ref"),
        "clusters": len(size), "reports": len({r[4] for r in rows}),
        "multi_companion_versions": len({r[0] for r in rows if r[8] > 1}),
        "singleton_clusters": sum(1 for v in size.values() if v == 1),
        "groups": len(by_group), "theta": theta, "k": k, "seconds": round(time.time() - t0, 1), "version": VERSION,
    }
    print(stats)
    return stats


SCHEMA = pa.schema([
    ("version_id", pa.int64()), ("hadith_id", pa.int64()), ("group_id", pa.int64()), ("cluster_id", pa.string()),
    ("report_id", pa.string()), ("companion", pa.string()), ("how", pa.string()), ("score", pa.float32()),
    ("n_companions", pa.int16()), ("weight", pa.float32()), ("cluster_size", pa.int32()),
    ("cluster_text_size", pa.int32()), ("cluster_reports", pa.int16()),
])


# ---------------------------------------------------------------- calibration pairs (D135)

PAIRS = paths.ROOT / "labels" / "cluster_pairs.jsonl"


def candidate_pairs(n: int = 800, seed: int = 3) -> list[dict]:
    """Pairs of versions inside one meaning group, stratified by score (ten bins) and by length ratio, for labelling
    "same saying?". Texts are the kept tokens' raw words (not the comparison layer) so a reader sees the source."""
    cfg = config()["cluster"]
    k, min_words = cfg["k"], cfg["min_words"]
    t = pq.read_table(paths.OUT_DIR / "texts.parquet",
                      columns=["version_id", "group_id", "kind", "tok_cmp", "tok_seg", "raw", "seg_start",
                               "tok_start", "tok_end"]).to_pydict()
    rng = random.Random(seed)
    nn = len(t["version_id"])
    rows = [i for i in range(nn) if t["group_id"][i] is not None and t["kind"][i] in ("full", "partial")]
    words = {i: words_of(t["tok_cmp"][i], t["tok_seg"][i]) for i in rows}
    rows = [i for i in rows if len(words[i]) >= min_words]
    items = {i: items_of(words[i]) for i in rows}
    idf = idf_table([items[i] for i in rows])
    by_g = defaultdict(list)
    for i in rows:
        by_g[t["group_id"][i]].append(i)
    groups = [g for g in sorted(by_g) if len(by_g[g]) >= 2]
    bins: dict[tuple[int, bool], list] = defaultdict(list)
    tries = 0
    want = n // 20 + 1
    while tries < n * 400 and sum(min(len(v), want) for v in bins.values()) < n:
        tries += 1
        g = rng.choice(groups)
        a, b = rng.sample(by_g[g], 2)
        wa = sum(idf[x] for x in items[a])
        wb = sum(idf[x] for x in items[b])
        s = score(items[a], items[b], wa, wb, len(words[a]), len(words[b]), idf, k)
        uneven = min(len(words[a]), len(words[b])) * 3 < max(len(words[a]), len(words[b]))
        key = (min(9, int(s * 10)), uneven)
        if len(bins[key]) < want:
            bins[key].append((a, b, s))
    out = []
    for key in sorted(bins):
        for a, b, s in bins[key]:
            out.append({"key": f"{t['version_id'][a]}:{t['version_id'][b]}", "a": t["version_id"][a],
                        "b": t["version_id"][b], "group_id": t["group_id"][a], "score": round(s, 4),
                        "stratum": f"{key[0]}:{int(key[1])}",
                        "text_a": _kept_text(t, a), "text_b": _kept_text(t, b)})
    rng.shuffle(out)
    return out[:n]


def _kept_text(t, i) -> str:
    raw, base = t["raw"][i], t["seg_start"][i]
    return " ".join(raw[s - base:e - base] for s, e, g in zip(t["tok_start"][i], t["tok_end"][i], t["tok_seg"][i])
                    if g in TEXT_SEGS)


META = paths.ROOT / "labels" / "cluster_pairs.meta.json"


def strata_shares(n: int = 60000, seed: int = 11) -> dict:
    """How common each stratum (score bin x uneven lengths) is among within-group pairs drawn the way the labelled
    pairs were drawn (a group uniformly, then a pair in it): the weights that turn the stratified sample's counts
    into population precision and recall."""
    cfg = config()["cluster"]
    t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["version_id", "group_id", "kind", "tok_cmp",
                                                                "tok_seg"]).to_pydict()
    words, text_rows, items, idf, by_group = _prepare(t, cfg)
    row_of = {t["version_id"][i]: i for i in text_rows}
    groups = [g for g in sorted(by_group) if len(by_group[g]) >= 2]
    rng = random.Random(seed)
    count: dict[str, int] = defaultdict(int)
    for _ in range(n):
        g = rng.choice(groups)
        (va, na, ia), (vb, nb, ib) = rng.sample(by_group[g], 2)
        wa = sum(idf[x] for x in ia)
        wb = sum(idf[x] for x in ib)
        sc = score(ia, ib, wa, wb, na, nb, idf, cfg["k"])
        uneven = min(na, nb) * 3 < max(na, nb)
        count[f"{min(9, int(sc * 10))}:{int(uneven)}"] += 1
    return {"draws": n, "seed": seed, "shares": {k: v / n for k, v in sorted(count.items())}}


def _stratum(r: dict, words_n: dict | None = None) -> str:
    return r.get("stratum") or f"{min(9, int(r['score'] * 10))}:{int(bool(r.get('uneven')))}"


def evaluate(thetas=(0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6), path=PAIRS) -> list[dict]:
    """Population-weighted precision and recall of cluster co-membership ("in one cluster" vs the label) for each
    θ, on the full data. Unsure pairs are left out."""
    cfg = config()["cluster"]
    meta = json.loads(META.read_text(encoding="utf-8"))
    shares = meta["shares"]
    lab = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    lab = [r for r in lab if r["label"] in ("same", "different")]
    samp: dict[str, int] = defaultdict(int)
    for r in lab:
        samp[r["stratum"]] += 1
    weight = {k: shares.get(k, 0.0) / v for k, v in samp.items()}
    t = _load()
    words, text_rows, items, idf, by_group = _prepare(t, cfg)
    out = []
    for th in thetas:
        assign = cluster_all(by_group, idf, th, cfg)
        tp = fp = fn = tn = 0.0
        for r in lab:
            a, b = assign.get(r["a"]), assign.get(r["b"])
            together = a is not None and b is not None and a[:2] == b[:2]
            w = weight[r["stratum"]]
            if r["label"] == "same":
                tp, fn = (tp + w, fn) if together else (tp, fn + w)
            else:
                fp, tn = (fp + w, tn) if together else (fp, tn + w)
        p = tp / (tp + fp) if tp + fp else 1.0
        rc = tp / (tp + fn) if tp + fn else 1.0
        out.append({"theta": th, "precision": round(p, 4), "recall": round(rc, 4),
                    "f1": round(2 * p * rc / (p + rc), 4) if p + rc else 0.0,
                    "f05": round(1.25 * p * rc / (0.25 * p + rc), 4) if p + rc else 0.0,
                    "clusters": len({v[:2] for v in assign.values()})})
        print(out[-1])
    return out


def calibrate(path=PAIRS, seed: int = 5, boot: int = 1000) -> dict:
    """Precision and recall of the built units (out/units.parquet) on the labelled pairs: "in one cluster" against
    the label, each pair weighted by its stratum's population share (META), with a bootstrap 95% interval. Pairs
    whose versions are not in this run (the CI fixture) are skipped and counted."""
    lab = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    meta = json.loads(META.read_text(encoding="utf-8"))
    shares = meta["shares"]
    up = units_path()
    if not up.exists():
        return {"pairs": len(lab), "evaluated": 0}
    u = pq.read_table(up, columns=["version_id", "cluster_id", "how"]).to_pydict()
    cl = {v: c for v, c, h in zip(u["version_id"], u["cluster_id"], u["how"]) if h == "text"}
    use = [r for r in lab if r["label"] in ("same", "different")]
    samp: dict[str, int] = defaultdict(int)
    for r in use:
        samp[r["stratum"]] += 1
    weight = {k: shares.get(k, 0.0) / v for k, v in samp.items()}
    ev = [(r["label"] == "same", cl.get(r["a"]) is not None and cl.get(r["a"]) == cl.get(r["b"]), weight[r["stratum"]])
          for r in use if r["a"] in cl and r["b"] in cl]
    out = {"pairs": len(lab), "same": sum(1 for r in lab if r["label"] == "same"),
           "different": sum(1 for r in lab if r["label"] == "different"),
           "unsure": sum(1 for r in lab if r["label"] == "unsure"),
           "checked": sum(1 for r in lab if r.get("checked")),
           "changed_by_check": sum(1 for r in lab if r.get("label_producer")),
           "evaluated": len(ev), "theta": config()["cluster"]["theta"], "rule": meta.get("rule"),
           "sweep": meta.get("sweep", [])}
    if not ev:
        return out

    def pr(rows):
        tp = sum(w for s, t, w in rows if s and t)
        fp = sum(w for s, t, w in rows if not s and t)
        fn = sum(w for s, t, w in rows if s and not t)
        return (tp / (tp + fp) if tp + fp else 1.0), (tp / (tp + fn) if tp + fn else 1.0)
    p, r = pr(ev)
    rng = random.Random(seed)
    ps, rs = [], []
    for _ in range(boot):
        smp = [ev[rng.randrange(len(ev))] for _ in ev]
        bp, br = pr(smp)
        ps.append(bp)
        rs.append(br)
    ps.sort()
    rs.sort()
    lo, hi = int(0.025 * boot), int(0.975 * boot) - 1
    out.update({"precision": round(p, 4), "recall": round(r, 4),
                "precision_ci": [round(ps[lo], 4), round(ps[hi], 4)], "recall_ci": [round(rs[lo], 4), round(rs[hi], 4)]})
    return out


if __name__ == "__main__":
    build()
