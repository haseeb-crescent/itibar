"""Borrowing per report (D220): does a route that bypasses a hub read like the hub's versions?

A study calls a route a dive when it reaches the hub's teacher (or someone above him) without passing through the hub.
If the route's carriers took the text from the hub's students and gave it a chain of their own, their wording should
sit nearer the hub's versions than the report's other lines do. The measure, on round 2's instrument (3b round 2:
`itibar.wording.core` with the tellingness weights of `itibar.wording2.instrument`), for one version of the route:

    delta = mean S6(v, hub's versions) - mean S6(v, the other lines' versions)
    D_hub = round 2's diagnostic score at the point where v meets the hub's versions, the hub's versions one branch

S6 is round 2's cross-family similarity (round 1's nesting test, §3.6): within a family 0.5 + 0.5 A0 on the family's
sites, across families 0.25 A1 on the cluster and pair sites, the most common reading at a site left out. A pair from
one compiler is left out and each pair weighs 1/k x 1/k (a version's weight in its report). The other lines are every
version of the text cluster that does not pass through the hub and is not on v's own line, the line being v's path
down to one narrator below the meeting point; paths start at a common root (the Prophet), so a route from another
companion has every other companion's versions as its other lines.

D_hub is round 2's mismatch score (`core.diagnostic_scores`, D162) at the meeting point: the weight of the hub branch's
diagnostic readings v holds minus that of its own line's. The instrument's flag is D_hub >= m3, and it is the reading:
on the round-2 bench (its planted dives; its honest traditions' routes around their largest branching narrator) it
separated dives from honest routes better than any rule with delta (config/cases.yaml `borrowing.candidates`), so
delta, and its nearest-version form, are placed against the corpus distributions and enter no reading.

The reference distributions come from the corpus with the cases' meaning groups left out: routes the network calls
dives (their report's common link is below the companion; the hub is the common link) and routes it does not (the
companion is the common link; the hub is the narrator below him with the most versions among those whose versions
branch). The measure, its distributions, its bench rates and its reading rule (reports/cases/borrowing.{json,md}) were
committed before it ran on any case.

    python -m itibar.cases.borrow corpus [--workers N]     -> out/cases/borrowing_corpus.parquet
    python -m itibar.cases.borrow bench [--workers N]      -> out/cases/borrowing_bench.parquet
    python -m itibar.cases.borrow summary                  -> reports/cases/borrowing.{json,md}
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from itibar import paths
from itibar.wording import core
from itibar.wording2 import instrument
from itibar.wording2 import measure as M

CONFIG = paths.CONFIG_DIR / "cases.yaml"
OUT = paths.OUT_DIR / "cases"
SUMMARY = paths.REPORTS_DIR / "cases" / "borrowing.json"
GATE = paths.ROOT / "bench" / "wording2" / "gate.json"
ROOT_NODE = 0          # the Prophet: no narrator has id 0, and a gap's id is negative


def cfg() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def m3() -> float:
    return float(instrument.thresholds()["m3"])


# ---------------------------------------------------------------- inputs

def load(out_dir: Path | None = None, parquet_dir: Path | None = None, network: bool = True,
         telling: pd.DataFrame | None = None) -> core.Inputs:
    """The round-2 instrument's inputs (level `pair` sites, the tellingness multipliers) with round 1's options, set as
    the core's globals."""
    out_dir = Path(out_dir or paths.OUT_DIR)
    parquet_dir = Path(parquet_dir or paths.PARQUET_DIR)
    I = core.load(out_dir, parquet_dir, out_dir / "network" if network else None, pair_level=True)
    if telling is None and (M.OUT / "telling.parquet").exists():
        telling = instrument.read_table()
    instrument.attach(I, telling)
    core._init(I, core.default_opts())
    return I


@dataclass(frozen=True)
class Item:
    """One version as evidence in one report of a text cluster; its path starts at the root."""
    rep: str
    companion: int
    vid: int
    path: tuple
    compiler: str
    wk: float
    fam: int
    full: bool


def items_of(cid: str) -> list[Item]:
    """The cluster's versions as round 1's evidence (`core.evidence`: no copies, no «مثله» versions, no version
    without words or chain), each under its root-first path."""
    why = Counter()
    out = []
    for vid, rep, comp, how, w in core.G.units.get(cid, []):
        if not str(comp).isdigit():
            continue
        e = core.evidence(vid, str(comp), w, why)
        if e is not None and not e.asserted:
            out.append(Item(rep, int(comp), int(e.vid), (ROOT_NODE,) + tuple(int(x) for x in e.path), e.comp,
                            float(e.wk), int(e.fam), bool(e.full)))
    return out


def _agreement_rows(X: np.ndarray, w: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """`core.agreement` for some rows only."""
    n = X.shape[0]
    if X.shape[1] == 0:
        return np.full((len(rows), n), 0.5)
    Mk = ~np.isnan(X)
    X1 = np.where(Mk, X, 0.0)
    X0 = (Mk & (X == 0)).astype(np.float64)
    Mf = Mk.astype(np.float64)
    agree = (X1[rows] * w) @ X1.T + (X0[rows] * w) @ X0.T
    tot = (Mf[rows] * w) @ Mf.T
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(tot > 0, agree / np.where(tot > 0, tot, 1.0), 0.5)


def branch_scores(X: np.ndarray, w: np.ndarray, lab: np.ndarray, comp: np.ndarray, x: int, tau: float) -> dict:
    """`core.diagnostic_scores` for one version x: the weight of each branch's diagnostic characters x holds (x left out
    of its own branch's counts)."""
    if X.shape[1] == 0:
        return {int(c): 0.0 for c in np.unique(lab)}
    Hf = (X == 1).astype(np.int32)
    tot = Hf.sum(axis=0)
    hx, bx, qx = Hf[x], lab[x], comp[x]
    t = np.maximum(tot - hx, 1)
    sc = {}
    for c in np.unique(lab):
        m = lab == c
        cnt = Hf[m].sum(axis=0)
        cq = {q: Hf[m & (comp == q)].sum(axis=0) for q in np.unique(comp[m])}
        nq = sum((v > 0).astype(np.int32) for v in cq.values())
        if c == bx:
            kc = cnt - hx
            nq = nq - ((cq[qx] - hx == 0) & (hx > 0)).astype(np.int32)
        else:
            kc = cnt
        ok = (kc >= 2) & (nq >= 2) & (kc >= tau * t) & (hx > 0)
        sc[int(c)] = float((w * ok).sum())
    return sc


def _lcp(a: tuple, b: tuple) -> int:
    k = 0
    for x, y in zip(a, b):
        if x != y:
            break
        k += 1
    return k


class Cluster:
    """One text cluster's evidence and its similarity characters (round 2's three levels)."""

    def __init__(self, cid: str, items: list[Item] | None = None):
        self.cid = cid
        self.items = items if items is not None else items_of(cid)
        self.a, self.b = core.G.cl_start.get(cid, (0, 0))
        self.W = core.O.weight_of()
        its = self.items
        self.paths = [it.path for it in its]
        self.pathset = [set(p) for p in self.paths]
        cc: dict = {}
        self.comp = np.asarray([cc.setdefault(it.compiler, len(cc)) for it in its], dtype=np.int64)
        self.fam = np.asarray([it.fam for it in its], dtype=np.int64)
        self.wk = np.asarray([it.wk for it in its], dtype=np.float64)
        self.vid = np.asarray([it.vid for it in its], dtype=np.int64)
        self._chars = None
        self._node = {}

    def chars(self):
        if self._chars is None:
            vids = sorted(set(self.vid.tolist()))
            vpos = {v: k for k, v in enumerate(vids)}
            rowv = np.asarray([vpos[v] for v in self.vid], dtype=np.int64)
            by = {}
            for level in ((0, 1, 2) if core.G.pair_level else (0, 1)):
                st, codes, cls_of, col_of, fam_of = core.site_states(self.a, self.b, vids, level)
                st = st[rowv] if st.shape[1] else np.zeros((len(self.items), 0), np.int16)
                by[level] = core.characters(st, codes, cls_of, col_of, fam_of, self.comp, self.W, include_mode=True)
            c0, c1 = by[0], by[1]
            X0, w0 = c0.X[:, ~c0.mode], c0.w[~c0.mode]
            if 2 in by:
                c2 = by[2]
                X1 = np.column_stack([c1.X[:, ~c1.mode], c2.X[:, ~c2.mode]])
                w1 = np.r_[c1.w[~c1.mode], c2.w[~c2.mode]]
            else:
                X1, w1 = c1.X[:, ~c1.mode], c1.w[~c1.mode]
            self._chars = (X0, w0, X1, w1)
        return self._chars

    def s6_rows(self, rows: np.ndarray) -> np.ndarray:
        """Round 2's S6 (core.analyse_cluster) for the given rows against every item."""
        X0, w0, X1, w1 = self.chars()
        A0 = _agreement_rows(X0, w0, rows)
        A1 = _agreement_rows(X1, w1, rows)
        same = (self.fam[rows][:, None] == self.fam[None, :]) & (self.fam[rows][:, None] >= 0)
        S = np.where(same, 0.5 + 0.5 * A0, 0.25 * A1)
        S[np.arange(len(rows)), rows] = 1.0
        return S

    def through(self, hub: frozenset) -> np.ndarray:
        return np.asarray([bool(hub & s) for s in self.pathset], dtype=bool)

    def node_scores(self, pre: tuple, hub: frozenset, H: np.ndarray, t: int) -> dict | None:
        """D at node `pre` for item t, the hub's versions as one branch; None where t has no branch there."""
        k = len(pre)
        key = (pre, hub)
        if key not in self._node:
            U, lab_keys = [], []
            for j, p in enumerate(self.paths):
                if p[:k] != pre:
                    continue
                if H[j]:
                    br = ("h", 0)
                elif len(p) > k:
                    br = ("n", p[k])
                elif self.items[j].full:
                    br = ("c", self.items[j].compiler)
                else:
                    continue
                U.append(j)
                lab_keys.append(br)
            keys = sorted(set(lab_keys), key=lambda z: (z[0], str(z[1])))
            if len(keys) < 2 or ("h", 0) not in keys:
                self._node[key] = None
            else:
                code = {kk: c for c, kk in enumerate(keys)}
                U = np.asarray(U, dtype=np.int64)
                lab = np.asarray([code[b] for b in lab_keys])
                vids = sorted(set(self.vid[U].tolist()))
                vpos = {v: i for i, v in enumerate(vids)}
                st, codes, cls_of, col_of, fam_of = core.site_states(self.a, self.b, vids, 0)
                st = st[np.asarray([vpos[v] for v in self.vid[U]])] if st.shape[1] else np.zeros((len(U), 0), np.int16)
                X, w, _ = core.node_characters(st, np.arange(len(U)), self.comp[U], self.fam[U], codes, cls_of,
                                               col_of, fam_of, self.W)
                self._node[key] = (U, lab, code, X, w)
        got = self._node[key]
        if got is None:
            return None
        U, lab, code, X, w = got
        pos = np.flatnonzero(U == t)
        if not len(pos):
            return None
        x = int(pos[0])
        sc = branch_scores(X, w, lab, self.comp[U], x, core.O.tau_diag)
        own = int(lab[x])
        hub_c = code[("h", 0)]
        others = {c: sc[c] - sc[own] for c in sc if c != own}
        best_c = max(others, key=lambda c: (others[c], -c)) if others else None
        return {"D_hub": sc[hub_c] - sc[own], "D_best": others[best_c] if best_c is not None else np.nan,
                "best_is_hub": best_c == hub_c, "node_versions": int(len(U)), "node_branches": int(len(code))}

    def _close(self, s: np.ndarray, t: int, J: np.ndarray) -> tuple:
        """Weighted mean and largest S6 of item t to the items J (from other compilers), and their number; the item
        with the largest is kept in `self._nearest`."""
        if not len(J):
            self._nearest = None
            return np.nan, np.nan, 0
        pw = self.wk[t] * self.wk[J]
        self._nearest = int(J[int(np.argmax(s[J]))])
        return float((s[J] * pw).sum() / pw.sum()), float(s[J].max()), int(len(J))

    def score(self, targets: list[int], hub: frozenset) -> list[dict]:
        """The measure for each target item (an index into items) that misses the hub."""
        H = self.through(hub)
        hub_idx = np.flatnonzero(H)
        out = []
        if not len(hub_idx):
            return out
        targets = [t for t in targets if not H[t]]
        if not targets:
            return out
        S = self.s6_rows(np.asarray(targets, dtype=np.int64))
        for r, t in enumerate(targets):
            P = self.paths[t]
            k = max(_lcp(P, self.paths[j]) for j in hub_idx)
            row = {"item": t, "version_id": int(self.vid[t]), "report_id": self.items[t].rep,
                   "companion": self.items[t].companion, "meet": int(P[k - 1]), "meet_depth": k - 1,
                   "own_top": None, "close_hub": np.nan, "close_other": np.nan, "nearest_hub": np.nan,
                   "nearest_other": np.nan, "nearest_hub_item": None, "nearest_other_item": None, "n_hub": 0,
                   "n_other": 0, "delta": np.nan, "delta_nearest": np.nan, "D_hub": np.nan, "D_best": np.nan, "best_is_hub": None}
            if len(P) <= k:
                out.append(row)
                continue
            own = P[:k + 1]
            row["own_top"] = int(P[k])
            other = np.asarray([j for j in range(len(self.paths)) if not H[j] and self.paths[j][:k + 1] != own],
                               dtype=np.int64)
            ok = (self.comp != self.comp[t]) & (self.vid != self.vid[t])

            row["close_hub"], row["nearest_hub"], row["n_hub"] = self._close(S[r], t, hub_idx[ok[hub_idx]])
            row["nearest_hub_item"] = self._nearest
            row["close_other"], row["nearest_other"], row["n_other"] = self._close(
                S[r], t, other[ok[other]] if len(other) else other)
            row["nearest_other_item"] = self._nearest
            if row["n_hub"] and row["n_other"]:
                row["delta"] = row["close_hub"] - row["close_other"]
                row["delta_nearest"] = row["nearest_hub"] - row["nearest_other"]
            ns = self.node_scores(P[:k], hub, H, t)
            if ns:
                row.update(ns)
            out.append(row)
        return out


# ---------------------------------------------------------------- the reading rule

def read_version(D: float, cut_m3: float) -> str:
    """config/cases.yaml `borrowing.version_rule` (the bench's choice among the candidates)."""
    if D != D or D is None:
        return "no_reading"
    return "looks_borrowed" if D >= cut_m3 else "no_sign"


def read_route(readings: list[str]) -> str:
    """config/cases.yaml `borrowing.route_rule`."""
    r = Counter(x for x in readings if x != "no_reading")
    if not r:
        return "no_reading"
    if r["looks_borrowed"] == r["no_sign"]:
        return "split"
    return "looks_borrowed" if r["looks_borrowed"] > r["no_sign"] else "no_sign"


def candidates(df: pd.DataFrame, q: dict, cut_m3: float) -> dict[str, np.ndarray]:
    """Each candidate rule's verdict per version (config/cases.yaml `borrowing.candidates`): True = reads as borrowed,
    False = scored, not borrowed, None-like (nan) = not scored."""
    D = df["D_hub"].to_numpy(float)
    d = df["delta"].to_numpy(float)
    dn = df["delta_nearest"].to_numpy(float)
    fl = np.where(np.isnan(D), False, D >= cut_m3)
    out = {"flag": fl,
           "flag_or_delta_p95": fl | (d > q["delta"][0.95]),
           "flag_or_nearest_p95": fl | (dn > q["delta_nearest"][0.95]),
           "flag_or_nearest_p90": fl | (dn > q["delta_nearest"][0.9]),
           "flag_or_nearest_p75": fl | (dn > q["delta_nearest"][0.75]),
           "flag_and_nearest_p75": fl & (dn > q["delta_nearest"][0.75]),
           "flag_and_nearest_p50": fl & (dn > q["delta_nearest"][0.5]),
           "nearest_p75": dn > q["delta_nearest"][0.75],
           "nearest_p90": dn > q["delta_nearest"][0.9],
           "nearest_p95": dn > q["delta_nearest"][0.95]}
    scored = {k: (~np.isnan(D)) if k.startswith("flag") else (~np.isnan(dn)) for k in out}
    for k in ("flag_or_delta_p95",):
        scored[k] = ~np.isnan(D) | ~np.isnan(d)
    for k in ("flag_or_nearest_p95", "flag_or_nearest_p90", "flag_or_nearest_p75"):
        scored[k] = ~np.isnan(D) | ~np.isnan(dn)
    return {k: np.where(scored[k], out[k].astype(float), np.nan) for k in out}


def route_share(df: pd.DataFrame, key: str, verdict: np.ndarray, denominator: int | None = None) -> float:
    """The share of routes (by `key`) that read as borrowed under one candidate (the route rule: most of the scored
    versions), over every route in `df` (one with no scored version is not read as borrowed) or over `denominator`.
    The same routes for every candidate."""
    s = pd.Series(verdict, index=df.index)
    r = []
    for _, g in s.groupby(df[key]):
        g = g.dropna()
        r.append(bool(len(g)) and g.sum() > len(g) - g.sum())
    if denominator:
        return round(float(sum(r) / denominator), 4)
    return round(float(np.mean(r)), 4) if r else float("nan")


# ---------------------------------------------------------------- the corpus distribution

def branching_hub(items: list[Item], idx: list[int]) -> int | None:
    """The narrator below the companion through whom the most of these versions pass, among those whose versions
    branch below him; ties: the shallower, then the smaller id."""
    kids, n, depth = defaultdict(set), Counter(), {}
    for i in idx:
        it = items[i]
        p = it.path
        for k in range(2, len(p)):
            v = p[k]
            if v < 0:
                continue
            n[v] += 1
            depth[v] = min(depth.get(v, k), k)
            kids[v].add(p[k + 1] if k + 1 < len(p) else (("c", it.compiler) if it.full else None))
    cand = [v for v in n if len(kids[v] - {None}) >= 2]
    if not cand:
        return None
    return min(cand, key=lambda v: (-n[v], depth[v], v))


def corpus_tasks(cl: Cluster, exclude: set[int]) -> list[tuple]:
    """(kind, report, hub, targets) for each report of the cluster with a common link: `dive` where it is below the
    companion, `non_dive` where it is the companion."""
    gid = core.G.group_of.get(cl.cid)
    if gid is None or int(gid) in exclude:
        return []
    by = defaultdict(list)
    for i, it in enumerate(cl.items):
        by[(it.rep, it.companion)].append(i)
    out = []
    for (rep, comp), idx in sorted(by.items()):
        C = core.G.common_links.get((int(gid), comp), set())
        if not C:
            continue
        if comp in C:
            h = branching_hub(cl.items, idx)
            if h is None:
                continue
            kind, hub = "non_dive", frozenset([h])
        else:
            kind, hub = "dive", frozenset(C)
        tg = [i for i in idx if not (hub & cl.pathset[i]) and len(cl.paths[i]) >= 3]
        if tg:
            out.append((kind, rep, hub, tg))
    return out


EXCLUDE: set[int] = set()


def _corpus_work(cids: list[str]) -> list[dict]:
    rows = []
    for cid in cids:
        cl = Cluster(cid)
        for kind, rep, hub, tg in corpus_tasks(cl, EXCLUDE):
            for r in cl.score(tg, hub):
                r.update(kind=kind, cluster_id=cid, group_id=int(core.G.group_of[cid]), hub=sorted(hub),
                         n_routes=len(tg))
                rows.append(r)
    return rows


def case_groups() -> dict[str, list[int]]:
    """Each encoded case's meaning groups (`itibar.ilal.replication.groups_of`), left out of the corpus distribution."""
    from itibar.ilal import replication as R
    out = {}
    for p in sorted(R.DIR.glob("*.yaml")):
        st = yaml.safe_load(p.read_text(encoding="utf-8"))
        if isinstance(st, dict) and st.get("case"):
            out[st["case"]["slug"]] = sorted(int(g) for g in R.groups_of(st))
    return out


def _pool(fn, cids: list[str], size: dict, workers: int | None) -> list[dict]:
    order = sorted(cids, key=lambda c: (-size[c], c))
    batches, cur, cur_w = [], [], 0
    for c in order:
        cur.append(c)
        cur_w += size[c] ** 2 + 50
        if cur_w > 200_000:
            batches.append(cur)
            cur, cur_w = [], 0
    if cur:
        batches.append(cur)
    workers = workers or max(1, (mp.cpu_count() or 2) - 1)
    if workers == 1 or len(batches) <= 1:
        parts = [fn(b) for b in batches]
    else:
        with mp.get_context("fork").Pool(workers) as pool:
            parts = pool.map(fn, batches, chunksize=1)
    return [r for p in parts for r in p]


def corpus(workers: int | None = None, clusters: list[str] | None = None) -> pd.DataFrame:
    global EXCLUDE
    groups = case_groups()
    EXCLUDE = {g for gs in groups.values() for g in gs}
    I = load()
    cids = clusters if clusters is not None else [c for c in I.clusters if int(I.group_of.get(c, -1)) not in EXCLUDE]
    size = {c: len(I.units.get(c, ())) for c in cids}
    df = pd.DataFrame(_pool(_corpus_work, cids, size, workers))
    OUT.mkdir(parents=True, exist_ok=True)
    if clusters is None:
        df.to_parquet(OUT / "borrowing_corpus.parquet", index=False)
        (OUT / "borrowing_excluded.json").write_text(json.dumps(groups, indent=1) + "\n", encoding="utf-8")
    return df


# ---------------------------------------------------------------- the bench

BENCH_TASKS: dict = {}


def _bench_work(cids: list[str]) -> list[dict]:
    rows = []
    for cid in cids:
        cl = Cluster(cid)
        for kind, key, hub, vids in BENCH_TASKS.get(cid, []):
            if kind == "dive":
                tg = [i for i, it in enumerate(cl.items) if it.vid in vids]
                if not tg:
                    continue
            else:
                idx = [i for i, it in enumerate(cl.items) if it.rep == key]
                h = branching_hub(cl.items, idx)
                if h is None:
                    continue
                hub = frozenset([h])
                tg = [i for i in idx if not (hub & cl.pathset[i]) and len(cl.paths[i]) >= 3]
            for r in cl.score(tg, hub):
                r.update(kind=kind, cluster_id=cid, hub=sorted(hub), n_routes=len(tg),
                         planted_tradition=key if kind == "dive" else None)
                rows.append(r)
    return rows


def bench(workers: int | None = None) -> pd.DataFrame:
    """The measure on the round-2 bench's main world: each planted dive (its versions; its hub the two narrators it
    skips) and each honest tradition's reports (the non-dive hub rule)."""
    from itibar.wording import benchgate as BG
    from itibar.wording2 import benchgate2 as BG2
    base = paths.ROOT / cfg()["borrowing"]["bench_world"]
    if not (base / "out" / "texts.parquet").exists():
        raise SystemExit(f"no bench world at {base}: python -m itibar.bench wording2")
    T = BG.Truth(base)
    I = load(base / "out", base / "parquet", network=False, telling=BG2.telling_table(base))
    cl_of = defaultdict(set)
    for cid, us in I.units.items():
        for vid, rep, comp, how, w in us:
            cl_of[int(vid)].add((cid, rep))
    BENCH_TASKS.clear()
    planted = 0
    for tr, kind in zip(T.f["tradition"], T.f["type"]):          # the bench's planted traditions and their kind
        if kind != "dive":
            continue
        planted += 1
        d = T.detail[tr]
        vs = {int(v) for v in BG._versions_of_chain(T, d["chain"])}
        hub = frozenset(int(x) for x in d["skipped"])
        for cid in sorted({c for v in vs for c, _ in cl_of.get(v, ())}):
            BENCH_TASKS.setdefault(cid, []).append(("dive", tr, hub, vs))
    for cid, us in I.units.items():
        reps = {rep for vid, rep, *_ in us if T.honest(T.trad.get(int(vid)))}
        for rep in sorted(reps):
            BENCH_TASKS.setdefault(cid, []).append(("honest", rep, None, None))
    cids = sorted(c for c in BENCH_TASKS if c in I.units)
    size = {c: len(I.units.get(c, ())) for c in cids}
    df = pd.DataFrame(_pool(_bench_work, cids, size, workers))
    if len(df):
        df["tradition"] = [t if t is not None else T.trad.get(int(v)) for t, v in
                           zip(df["planted_tradition"], df["version_id"])]
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT / "borrowing_bench.parquet", index=False)
    (OUT / "borrowing_bench_planted.json").write_text(json.dumps({"planted": planted}) + "\n", encoding="utf-8")
    return df


# ---------------------------------------------------------------- the summary

def wquantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    o = np.argsort(x, kind="stable")
    x, w = x[o], w[o]
    c = np.cumsum(w) - 0.5 * w
    return float(np.interp(q * w.sum(), c, x))


QS = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)


def report_weights(d: pd.DataFrame) -> np.ndarray:
    return 1.0 / d.groupby("report_id")["version_id"].transform("size").to_numpy(float)


def _dist(d: pd.DataFrame, cut_m3: float) -> dict:
    """Report-weighted: each report one, a version 1/n of its report's scored routes."""
    if not len(d):
        return {"versions": 0}
    out = {"versions": int(len(d)), "reports": int(d["report_id"].nunique()),
           "clusters": int(d["cluster_id"].nunique())}
    for col in ("delta", "delta_nearest"):
        dd = d[d[col].notna()]
        out[f"with_{col}"] = int(len(dd))
        if len(dd):
            w, x = report_weights(dd), dd[col].to_numpy(float)
            out[f"{col}_quantiles"] = {str(q): round(wquantile(x, w, q), 4) for q in QS}
    dh = d[d["D_hub"].notna()]
    out["with_D"] = int(len(dh))
    if len(dh):
        w = report_weights(dh)
        out["flagged_share"] = round(float(((dh["D_hub"] >= cut_m3).to_numpy(float) * w).sum() / w.sum()), 4)
        out["D_quantiles"] = {str(q): round(wquantile(dh["D_hub"].to_numpy(float), w, q), 4) for q in QS}
    rd = Counter()
    for r, x in zip((read_version(D, cut_m3) for D in d["D_hub"]), report_weights(d)):
        rd[r] += x
    tot = sum(rd.values())
    out["readings"] = {k: round(v / tot, 4) for k, v in sorted(rd.items())}
    return out


def nondive_quantiles(cp: pd.DataFrame) -> dict:
    nd = cp[cp["kind"] == "non_dive"]
    out = {}
    for col in ("delta", "delta_nearest"):
        dd = nd[nd[col].notna()]
        out[col] = {q: wquantile(dd[col].to_numpy(float), report_weights(dd), q) for q in (0.5, 0.75, 0.9, 0.95)}
    return out


def line_key(d: pd.DataFrame) -> pd.Series:
    return d["report_id"] + "|" + d["own_top"].astype("Int64").astype(str)


def summary() -> dict:
    c = cfg()["borrowing"]
    cut_m3 = m3()
    cp = pd.read_parquet(OUT / "borrowing_corpus.parquet")
    q = nondive_quantiles(cp)
    res = {"measure": "borrowing per report (itibar.cases.borrow; config/cases.yaml; DECISIONS D220)",
           "m3": round(cut_m3, 6),
           "rule": {"chosen": c["chosen"], "version": c["version_rule"], "route": " ".join(c["route_rule"].split())},
           "reading": " ".join(c["reading"].split()),
           "excluded_groups": json.loads((OUT / "borrowing_excluded.json").read_text(encoding="utf-8")),
           "corpus": {k: _dist(cp[cp["kind"] == k], cut_m3) for k in ("dive", "non_dive")},
           "non_dive_cuts": {col: {str(k): round(v, 4) for k, v in d.items()} for col, d in q.items()}}
    g = json.loads(GATE.read_text(encoding="utf-8"))["gate4_detection"]["dive"]
    res["instrument_power"] = {"source": "bench/wording2/gate.json gate4_detection.dive (reports/wording_round2.md §1)",
                               "planted": g["planted"], "detected": g["detected"], "rate": g["rate"], "ci": g["ci"],
                               "with_evidence": g["with_evidence"], "rate_with_evidence": g["rate_with_evidence"],
                               "honest": g["honest"]}
    b = pd.read_parquet(OUT / "borrowing_bench.parquet")
    planted = json.loads((OUT / "borrowing_bench_planted.json").read_text(encoding="utf-8"))["planted"]
    dv = b[b["kind"] == "dive"].copy()
    hon = b[b["kind"] == "honest"].copy()
    hon["line"] = line_key(hon)
    cpk = cp.assign(line=line_key(cp))
    cand_dv, cand_h = candidates(dv, q, cut_m3), candidates(hon, q, cut_m3)
    cand_cd = candidates(cpk[cpk["kind"] == "dive"], q, cut_m3)
    cand_cn = candidates(cpk[cpk["kind"] == "non_dive"], q, cut_m3)
    table = {}
    for k in c["candidates"]:
        a = route_share(dv, "tradition", cand_dv[k])
        h = route_share(hon, "line", cand_h[k])
        table[k] = {"rule": c["candidates"][k], "planted_with_evidence": a,
                    "planted_all": route_share(dv, "tradition", cand_dv[k], planted), "honest_routes": h,
                    "difference": round(a - h, 4),
                    "corpus_dive_routes": route_share(cpk[cpk["kind"] == "dive"], "line", cand_cd[k]),
                    "corpus_non_dive_routes": route_share(cpk[cpk["kind"] == "non_dive"], "line", cand_cn[k])}
    best = max(table, key=lambda k: (round(table[k]["difference"], 4), k == "flag"))
    res["candidates"] = table
    res["chosen_by_bench"] = best
    if best != c["chosen"]:
        raise SystemExit(f"config/cases.yaml chose {c['chosen']!r} but the bench picks {best!r}")
    dv["reading"] = [read_version(D, cut_m3) for D in dv["D_hub"]]
    route = dv.groupby("tradition")["reading"].apply(list).map(read_route)
    hon["reading"] = [read_version(D, cut_m3) for D in hon["D_hub"]]
    hroute = hon.groupby("line")["reading"].apply(list).map(read_route)
    lb = int((route == "looks_borrowed").sum())
    hlb = float((hroute == "looks_borrowed").mean())
    res["bench"] = {
        "world": c["bench_world"], "planted_dives": planted, "dives_with_evidence": int(len(route)),
        "route_readings": {k: int(v) for k, v in route.value_counts().sort_index().items()},
        "looks_borrowed_of_planted": round(lb / planted, 4),
        "looks_borrowed_of_with_evidence": round(lb / len(route), 4),
        "honest_routes": int(len(hroute)),
        "honest_route_readings": {k: int(v) for k, v in hroute.value_counts().sort_index().items()},
        "honest_looks_borrowed": round(hlb, 4),
        "likelihood_ratio": round((lb / len(route)) / hlb, 2) if hlb else None,
        "dive_versions": _dist(dv, cut_m3), "honest_versions": _dist(hon, cut_m3)}
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8")
    SUMMARY.with_suffix(".md").write_text(markdown(res), encoding="utf-8")
    return res


def _pct(x) -> str:
    return "–" if x is None or x != x else f"{100 * x:.1f}%"


def markdown(res: dict) -> str:
    """reports/cases/borrowing.md from borrowing.json."""
    c, b, ip = res["corpus"], res["bench"], res["instrument_power"]
    L = ["# Borrowing per report: the measure, its distributions and its reading rule", "",
         "Generated by `python -m itibar.cases.borrow summary` from `reports/cases/borrowing.json` (DECISIONS D220; "
         "config/cases.yaml). Committed before the measure ran on any case.", "",
         "## In plain words", "",
         "A study calls a route a dive when it reaches the hub's teacher, or someone above him, without passing "
         "through the hub. If the route's carriers took the text from the hub's students, its wording should hold the "
         "readings that only the hub's versions hold. The measure asks that of each version on the route, with round "
         "2's instrument (the tellingness weights and the per-version mismatch score of reports/wording_round2.md): "
         "at the point where the route meets the hub's versions, does it hold more of the hub branch's diagnostic "
         "readings than of its own line's, by at least the instrument's threshold (m3 = "
         f"{res['m3']:.3f})? It also measures how near the version's wording is to the hub's versions against the "
         "other lines' (delta), and places that against the corpus.", "",
         f"> {res['reading']}", "",
         "## The reading rule", "",
         f"- A version **looks borrowed** when {res['rule']['version']['looks_borrowed']}; **no sign** when "
         f"{res['rule']['version']['no_sign']}; **no reading** when {res['rule']['version']['no_reading']}.",
         f"- Routes: {res['rule']['route']}.",
         "- The rule was chosen on the bench among the candidates below, before any case ran: the largest difference "
         "between planted dives (with evidence) and honest routes read as borrowed. Delta enters no reading.", "",
         "| candidate | planted dives with evidence | all planted | honest routes | difference | corpus dive routes "
         "| corpus non-dive routes |", "|---|---:|---:|---:|---:|---:|---:|"]
    for k, v in res["candidates"].items():
        mark = " (chosen)" if k == res["rule"]["chosen"] else ""
        L.append(f"| {v['rule']}{mark} | {_pct(v['planted_with_evidence'])} | {_pct(v['planted_all'])} | "
                 f"{_pct(v['honest_routes'])} | {100 * v['difference']:+.1f} | {_pct(v['corpus_dive_routes'])} | "
                 f"{_pct(v['corpus_non_dive_routes'])} |")
    L += ["", "## Power", "",
          f"- The instrument (bench/wording2/gate.json, gate 4): {ip['detected']} of {ip['planted']} planted dives "
          f"detected ({_pct(ip['rate'])}, 95% interval {_pct(ip['ci'][0])}–{_pct(ip['ci'][1])}); "
          f"{_pct(ip['rate_with_evidence'])} of the {ip['with_evidence']} with evidence; honest comparator "
          f"{_pct(ip['honest'])} (every honest version at the companion, against any branch: not the routes around a "
          "hub that this rule is set against).",
          f"- This rule on the same bench world ({b['world']}): {b['route_readings'].get('looks_borrowed', 0)} of "
          f"{b['planted_dives']} planted dives read as borrowed ({_pct(b['looks_borrowed_of_planted'])}; "
          f"{_pct(b['looks_borrowed_of_with_evidence'])} of the {b['dives_with_evidence']} with evidence), and "
          f"{_pct(b['honest_looks_borrowed'])} of {b['honest_routes']} honest routes around a hub: a flag is about "
          f"{b['likelihood_ratio']} times as likely under a dive as under an honest route.", "",
          "## The corpus distributions", "",
          "Report-weighted (each report one). The cases' meaning groups are left out: "
          + "; ".join(f"{k} {', '.join(map(str, v))}" for k, v in res["excluded_groups"].items()) + ".", "",
          "| | network dives | non-dives |", "|---|---:|---:|"]
    rows = [("versions (routes' versions)", "versions"), ("reports", "reports"), ("with a D", "with_D")]
    for lab, k in rows:
        L.append(f"| {lab} | {c['dive'][k]:,} | {c['non_dive'][k]:,} |")
    L.append(f"| flagged (D_hub ≥ m3) | {_pct(c['dive']['flagged_share'])} | {_pct(c['non_dive']['flagged_share'])} |")
    for col, lab in (("delta", "delta"), ("delta_nearest", "nearest delta")):
        for qq in ("0.05", "0.25", "0.5", "0.75", "0.95"):
            L.append(f"| {lab}, quantile {qq} | {c['dive'][col + '_quantiles'][qq]:+.3f} | "
                     f"{c['non_dive'][col + '_quantiles'][qq]:+.3f} |")
    L += ["", "On the corpus the flag fires about as often on the routes the network calls dives as on the routes it "
          "does not, while delta's upper tail is longer for the dives. The network's dives are not known to be "
          "borrowed, nor its non-dives independent; only the bench has a truth.", "",
          "## What the measure cannot show", "",
          f"- It cannot clear a route: on the bench {b['planted_dives'] - b['route_readings'].get('looks_borrowed', 0)}"
          f" of {b['planted_dives']} planted dives are not read as borrowed (counting those with no evidence), so a "
          "route without a flag is what most dives look like.",
          "- A flag is weak support: about three in ten honest routes around a hub carry one on the bench.",
          "- It reads wording only. Where a borrower took the text from a version the corpus does not hold, or "
          "rewrote it, there is nothing to find.", ""]
    return "\n".join(L)


def place(x: float, col: str, cp: pd.DataFrame | None = None) -> dict:
    """Where a value of delta (or delta_nearest) falls in the corpus's dives and non-dives: the report-weighted share
    of each class at or below it."""
    cp = cp if cp is not None else pd.read_parquet(OUT / "borrowing_corpus.parquet")
    out = {}
    if x != x:
        return {"dive": None, "non_dive": None}
    for k in ("dive", "non_dive"):
        d = cp[(cp["kind"] == k) & cp[col].notna()]
        w = report_weights(d)
        out[k] = round(float((w * (d[col].to_numpy(float) <= x)).sum() / w.sum()), 4)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.cases.borrow")
    ap.add_argument("cmd", choices=["corpus", "bench", "summary", "all"])
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--clusters", nargs="*", default=None)
    a = ap.parse_args(argv)
    if a.cmd in ("corpus", "all"):
        df = corpus(a.workers, a.clusters)
        print("corpus", len(df), df["kind"].value_counts().to_dict() if len(df) else {})
    if a.cmd in ("bench", "all"):
        df = bench(a.workers)
        print("bench", len(df), df["kind"].value_counts().to_dict() if len(df) else {})
    if a.cmd in ("summary", "all"):
        print(json.dumps(summary(), indent=1, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
