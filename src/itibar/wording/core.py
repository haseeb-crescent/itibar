"""The per-cluster analysis of 3b (reports/wording_predictions.md §2-§3).

For every text cluster: the evidence versions of each named-companion report with their paths (§2.1-2.2), the
characters and the pair similarity (§2.3), the node test at every narrator with two or more student branches (§3.1),
each version's excess closeness to other branches (§3.3), the entry of every character on the cluster tree and the
opportunities a narrator had to change the text (§3.4-3.5), and the companion pairs (§3.6). Thresholds that need the
whole run (Benjamini-Hochberg, the bench's margins) are applied later (wording.stats).

It reads a text-layer output directory and its source parquet only, so the corpus, the bench and every simulated
world go through the same code."""

from __future__ import annotations

import math
import multiprocessing as mp
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq
import yaml

from itibar import paths

CONFIG = paths.ROOT / "config" / "wording.yaml"
GAP_IDS = frozenset((30000, 30001, 30002, 1131))
NO_WORDS = frozenset(("similar_to", "similar_except", "no_text"))
ASSERTED = frozenset(("same_as", "same_except"))
COV_CODES = {"covered": 0, "asserted": 1, "fragment": 2, "divergent": 3, "cut": 4, "lacuna": 5}
CLS_NAMES = ("same", "substitution", "same_root", "function_word", "spelling", "addition", "omission", "order",
             "segment", "prophet_title")
CLS_CODES = {c: i for i, c in enumerate(CLS_NAMES)}


def cfg() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Opts:
    """One run's settings: the primary analysis, or a robustness variant (§9)."""
    attribution: str = "primary"          # "last": the last chain owns the text at every node
    copies: bool = False                  # book copies kept as versions of their own
    asserted: bool = False                # «مثله» versions (their target's readings) in; out since D164
    single_only: bool = False             # only versions with one chain
    strata: bool = True                   # the null permutes within compilers
    min_arr: int = 50
    perms: int = 999
    weights: str = "bench"                # "uniform": every class weighs 1
    seed: int = 20261207
    tau: float = 0.75
    tau_diag: float = 0.9                 # a branch's diagnostic reading: at least this share of its holders in it
    class_weights: tuple = ()             # (class, weight) pairs; empty = from config
    structure_only: bool = False          # nodes and testability only, from chains and books: no wording statistic

    def weight_of(self) -> np.ndarray:
        w = dict(self.class_weights) or cfg()["class_weights"]
        out = np.ones(len(CLS_NAMES))
        if self.weights == "bench":
            for c, i in CLS_CODES.items():
                out[i] = float(w.get(c, 0.5))
        return out


def default_opts(**kw) -> Opts:
    c = cfg()
    o = Opts(min_arr=int(c["min_arrangements"]), perms=int(c["perms"]), seed=int(c["seed"]),
             tau=float(c["tau_entry"]), tau_diag=float(c["diag_purity"]), asserted=bool(c["asserted_in"]),
             class_weights=tuple(sorted(c["class_weights"].items())))
    return replace(o, **kw)


# ---------------------------------------------------------------- inputs

@dataclass
class Inputs:
    """What one run reads, held in the parent process and shared with forked workers."""
    texts: dict = field(default_factory=dict)        # version_id -> row tuple
    units: dict = field(default_factory=dict)        # cluster_id -> list of (vid, report, companion, how, weight)
    group_of: dict = field(default_factory=dict)     # cluster_id -> group_id
    path: dict = field(default_factory=dict)         # sanad_id -> path, companion first, compiler dropped
    family: dict = field(default_factory=dict)       # version_id -> family in its cluster
    n_tok: dict = field(default_factory=dict)        # version_id -> words
    sites: dict = field(default_factory=dict)        # column -> array, sorted by cluster
    site_names: list = field(default_factory=list)
    cl_start: dict = field(default_factory=dict)     # cluster_id -> (start, end) in sites
    common_links: dict = field(default_factory=dict)  # (group_id, companion) -> set of rawi ids
    passage: dict = field(default_factory=dict)      # sanad_id -> passage position (book point), if any
    clusters: list = field(default_factory=list)
    # round 2 (D180): site code -> {reading: tellingness multiplier}; empty = round 1's weights (class only)
    tell: dict = field(default_factory=dict)
    pair_level: bool = False                         # round 2: level `pair` sites loaded (lvl 2)


G: Inputs | None = None
O: Opts | None = None


def _paths(parquet_dir: Path, out_dir: Path) -> dict[int, tuple]:
    """Chains as paths from the companion down, the compiler dropped where he is at position 0 (chains.parquet's
    `compiler_at_pos0` where the pipeline ran, else the book's compiler at position 0); a gap or an unnamed narrator
    is unique to its chain (a negative id), so no two chains meet at one."""
    sr = pq.read_table(parquet_dir / "sanad_rawis.parquet", columns=["sanad_id", "pos", "rawi_id"]).to_pandas()
    sr = sr.sort_values(["sanad_id", "pos"], kind="stable")
    at0 = None
    cp = out_dir / "chains.parquet"
    if cp.exists():
        c = pq.read_table(cp, columns=["sanad_id", "compiler_at_pos0"]).to_pandas()
        at0 = set(c.loc[c["compiler_at_pos0"].fillna(False).astype(bool), "sanad_id"].astype(int))
    else:
        s = pq.read_table(parquet_dir / "sanads.parquet", columns=["id", "hadith_id"]).to_pandas()
        h = pq.read_table(parquet_dir / "hadiths.parquet", columns=["id", "book_id"]).to_pandas()
        bc = pq.read_table(parquet_dir / "book_compilers.parquet").to_pandas()
        compilers = defaultdict(set)
        for col in ("compiler_rawi_id", "compiler_rawi_id_pos0"):
            if col in bc.columns:
                for b, r in zip(bc["book_id"], bc[col]):
                    if pd.notna(r):
                        compilers[int(b)].add(int(r))
        book_of_hadith = dict(zip(h["id"], h["book_id"]))
        book_of = {int(sid): book_of_hadith.get(hid) for sid, hid in zip(s["id"], s["hadith_id"])}
    out = {}
    sids = sr["sanad_id"].to_numpy()
    rids = sr["rawi_id"].to_numpy()
    starts = np.flatnonzero(np.r_[True, sids[1:] != sids[:-1]])
    ends = np.r_[starts[1:], len(sids)]
    for a, b in zip(starts, ends):
        sid = int(sids[a])
        r = [int(x) for x in rids[a:b] if x == x]
        drop = (sid in at0) if at0 is not None else bool(r and r[0] in compilers.get(book_of.get(sid), ()))
        if r and drop:
            r = r[1:]
        p = []
        for k, x in enumerate(reversed(r)):
            p.append(x if x not in GAP_IDS else -(sid * 1000 + k + 1))
        out[sid] = tuple(p)
    return out


def load(out_dir: Path, parquet_dir: Path, network_dir: Path | None = None, pair_level: bool = False) -> Inputs:
    out_dir, parquet_dir = Path(out_dir), Path(parquet_dir)
    I = Inputs()
    t = pq.read_table(out_dir / "texts.parquet", columns=[
        "version_id", "kind", "attrib_basis", "chains", "attrib_chains", "alt_chains", "meeting_rawi", "companions",
        "copy_of", "compiler", "book_id"]).to_pydict()
    for i, vid in enumerate(t["version_id"]):
        I.texts[vid] = (t["kind"][i], t["attrib_basis"][i], list(t["chains"][i] or []),
                        list(t["attrib_chains"][i] or []), list(t["alt_chains"][i] or []), t["meeting_rawi"][i],
                        list(t["companions"][i] or []), t["copy_of"][i],
                        t["compiler"][i] or f"book{t['book_id'][i]}", t["book_id"][i])
    u = pq.read_table(out_dir / "units.parquet", columns=[
        "version_id", "cluster_id", "report_id", "companion", "how", "weight", "group_id"]).to_pydict()
    for vid, cid, rep, comp, how, w, gid in zip(u["version_id"], u["cluster_id"], u["report_id"], u["companion"],
                                                u["how"], u["weight"], u["group_id"]):
        I.units.setdefault(cid, []).append((vid, rep, comp, how, float(w)))
        I.group_of[cid] = gid
    I.path = _paths(parquet_dir, out_dir)
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "family", "n_tok"]).to_pydict()
    for vid, f, n in zip(cov["version_id"], cov["family"], cov["n_tok"]):
        I.family[vid] = int(f)
        I.n_tok[vid] = int(n or 0)
    s = pq.read_table(out_dir / "sites.parquet", columns=[
        "cluster_id", "site_id", "version_id", "coverage", "reading_id", "cls", "family", "level", "col_from",
        "col_to"])
    if not pair_level:     # round 2's level `pair` (D176) is not part of round 1's instrument
        s = s.filter(pc.not_equal(s.column("level"), "pair"))
    I.pair_level = pair_level
    s = s.sort_by([("cluster_id", "ascending"), ("site_id", "ascending"), ("version_id", "ascending")])
    cl = s.column("cluster_id").to_numpy(zero_copy_only=False)
    site = s.column("site_id").dictionary_encode().combine_chunks()
    I.site_names = site.dictionary.to_pylist()
    cov_ = s.column("coverage").to_pandas().map(COV_CODES).fillna(9).to_numpy(np.int8)
    rd = s.column("reading_id").to_pandas().fillna(-1).to_numpy(np.int16)
    cls_ = s.column("cls").to_pandas().map(CLS_CODES).fillna(-1).to_numpy(np.int8)
    I.sites = {
        "site": site.indices.to_numpy().astype(np.int32),
        "vid": s.column("version_id").to_numpy(),
        "cov": cov_, "rd": rd, "cls": cls_,
        "fam": s.column("family").to_pandas().fillna(-1).to_numpy(np.int16),
        # 0 family, 1 cluster (against the anchor), 2 pair (two non-anchor families; round 2, D176)
        "lvl": s.column("level").to_pandas().map({"family": 0, "cluster": 1, "pair": 2}).fillna(0).to_numpy(np.int8),
        "col": s.column("col_from").to_pandas().fillna(-1).to_numpy(np.int32),
        "col_to": s.column("col_to").to_pandas().fillna(-1).to_numpy(np.int32),
    }
    if len(cl):
        starts = np.flatnonzero(np.r_[True, cl[1:] != cl[:-1]])
        ends = np.r_[starts[1:], len(cl)]
        for a, b in zip(starts, ends):
            I.cl_start[cl[a]] = (int(a), int(b))
    # a version's family from its family-level site rows where coverage has none (asserted members)
    fam_rows = I.sites["lvl"] == 0
    for vid, f in zip(I.sites["vid"][fam_rows], I.sites["fam"][fam_rows]):
        if vid not in I.family and f >= 0:
            I.family[int(vid)] = int(f)
    if network_dir is not None and (Path(network_dir) / "links.parquet").exists():
        lk = pq.read_table(Path(network_dir) / "links.parquet").to_pandas()
        lk = lk[(lk["unit"] == "K") & (lk["variant"] == "base") & lk["node"].str.startswith("r")]
        for g, c, n in zip(lk["group_id"], lk["companion"], lk["node"]):
            I.common_links.setdefault((int(g), int(c)), set()).add(int(n[1:]))
        nc = Path(network_dir) / "chains.parquet"
        if nc.exists():
            ch = pq.read_table(nc, columns=["sanad_id", "passage_pos"]).to_pandas().dropna()
            I.passage = dict(zip(ch["sanad_id"].astype(int), ch["passage_pos"].astype(int)))
    I.clusters = sorted(I.units)
    return I


# ---------------------------------------------------------------- evidence

@dataclass
class Ev:
    """One version as evidence in one report."""
    vid: int
    path: tuple            # companion first
    full: bool             # its branch at the path's last narrator is its compiler
    comp: str              # compiler key
    wk: float              # 1/k
    fam: int
    asserted: bool
    sids: tuple
    kind: str


def evidence(vid: int, comp: str, wk: float, why: Counter) -> Ev | None:
    kind, basis, chains, attrib, alt, meeting, comps, copy_of, compiler, _ = G.texts[vid]
    if kind in NO_WORDS:
        why["no_words"] += 1
        return None
    asserted = kind in ASSERTED
    if asserted and not O.asserted:
        why["asserted_left_out"] += 1
        return None
    if copy_of is not None and not O.copies:
        why["copy"] += 1
        return None
    if basis in ("no_chain", "no_common"):
        why[basis] += 1
        return None
    if O.single_only and basis != "single":
        why["not_single"] += 1
        return None
    cs = [s for s, c in zip(chains, comps) if c == comp and s in G.path]
    if not cs:
        why["no_chain_for_companion"] += 1
        return None
    if O.attribution == "last":
        own = [s for s in alt if s in cs]
        own = own if len(own) == 1 else ([cs[-1]] if len(cs) == 1 else [])
        meeting_mode = not own
    elif basis in ("single", "designated"):
        own = [s for s in attrib if s in cs]
        if len(own) != 1:
            own = cs if len(cs) == 1 else []
        meeting_mode = not own
    else:
        own, meeting_mode = [], True
    if not meeting_mode:
        p = G.path[own[0]]
        full, sids = True, (own[0],)
    else:
        ps = [G.path[s] for s in cs]
        p = []
        for k in range(min(map(len, ps))):
            if all(q[k] == ps[0][k] for q in ps):
                p.append(ps[0][k])
            else:
                break
        if meeting is not None and meeting in p:
            p = p[:p.index(meeting) + 1]
        p, full, sids = tuple(p), False, tuple(cs)
    if not p or p[0] != int(comp):
        why["top_not_companion"] += 1
        return None
    return Ev(vid, tuple(p), full, compiler, wk, G.family.get(vid, -1), asserted, sids, kind)


# ---------------------------------------------------------------- characters and similarity

@dataclass
class Chars:
    X: np.ndarray          # (n, k): 1 carrier, 0 another reading, nan missing
    w: np.ndarray          # (k,)
    site: np.ndarray       # (k,) site code
    reading: np.ndarray    # (k,)
    cls: np.ndarray        # (k,) class code
    half: np.ndarray       # (k,) 0 first half of the family's alignment, 1 second
    mode: np.ndarray       # (k,) bool: the subset's most common reading at the site


def site_states(a: int, b: int, vids: list[int], level: int):
    """(states (n, m) int16 with -1 missing, site codes (m,), class per (site, reading), half per site, family per
    site) for the cluster's site rows [a, b) at `level`, rows of `vids` only."""
    S = G.sites
    sel = slice(a, b)
    lv = S["lvl"][sel] == level
    vid = S["vid"][sel][lv]
    pos = {v: i for i, v in enumerate(vids)}
    rows = np.fromiter((pos.get(int(v), -1) for v in vid), dtype=np.int64, count=len(vid))
    keep = rows >= 0
    site = S["site"][sel][lv][keep]
    if not len(site):
        return np.zeros((len(vids), 0), np.int16), np.zeros(0, np.int32), {}, {}, {}
    rows = rows[keep]
    cov = S["cov"][sel][lv][keep]
    rd = S["rd"][sel][lv][keep]
    cls_ = S["cls"][sel][lv][keep]
    col = S["col"][sel][lv][keep]
    fam = S["fam"][sel][lv][keep]
    codes, inv = np.unique(site, return_inverse=True)
    st = np.full((len(vids), len(codes)), -1, np.int16)
    ok = ((cov == 0) | (cov == 1)) & (rd >= 0)
    st[rows[ok], inv[ok]] = rd[ok]
    cls_of = {}
    for j, r, c in zip(inv[ok], rd[ok], cls_[ok]):
        cls_of.setdefault((int(j), int(r)), int(c))
    fam_of = {int(j): int(f) for j, f in zip(inv, fam)}
    col_of = {}
    for j, c in zip(inv, col):
        if c >= 0:
            col_of.setdefault(int(j), int(c))
    return st, codes, cls_of, col_of, fam_of


def characters(st: np.ndarray, codes: np.ndarray, cls_of: dict, col_of: dict, fam_of: dict, comp: np.ndarray,
               W: np.ndarray, include_mode: bool = False) -> Chars:
    n, m = st.shape
    cols, ws, sites, reads, clss, halves, modes = [], [], [], [], [], [], []
    # each family's column span, for the halves
    span = defaultdict(lambda: [10 ** 9, -1])
    for j, c in col_of.items():
        f = fam_of.get(j, -1)
        span[f][0] = min(span[f][0], c)
        span[f][1] = max(span[f][1], c)
    for j in range(m):
        col = st[:, j]
        ok = col >= 0
        if ok.sum() < 4:
            continue
        vals, counts = np.unique(col[ok], return_counts=True)
        if len(vals) < 2:
            continue
        mode = vals[int(np.argmax(counts))]
        for r, c in zip(vals, counts):
            if (r == mode and not include_mode) or c < 2 or ok.sum() - c < 2:
                continue
            car = ok & (col == r)
            non = ok & (col != r)
            if len(set(comp[car].tolist())) < 2 or len(set(comp[non].tolist())) < 2:
                continue
            x = np.where(ok, car.astype(np.float64), np.nan)
            cc = cls_of.get((j, int(r)), -1)
            if cc == CLS_CODES["same"] or cc < 0:
                # reading 0 is "same"; as a character it takes the class of the readings it is set against
                others = [cls_of.get((j, int(v)), -1) for v in vals if v != r]
                cc = max(others, key=lambda z: W[z] if z >= 0 else -1) if others else -1
            cols.append(x)
            ws.append((W[cc] if cc >= 0 else 0.5) * _tell(int(codes[j]), int(r), vals))
            sites.append(int(codes[j]))
            reads.append(int(r))
            clss.append(cc)
            f = fam_of.get(j, -1)
            lo, hi = span[f]
            halves.append(0 if col_of.get(j, lo) <= (lo + hi) / 2 else 1)
            modes.append(bool(r == mode))
    X = np.column_stack(cols) if cols else np.zeros((n, 0))
    return Chars(X, np.asarray(ws, float), np.asarray(sites, np.int64), np.asarray(reads, np.int64),
                 np.asarray(clss, np.int64), np.asarray(halves, np.int64), np.asarray(modes, bool))


def _tell(site: int, r: int, vals) -> float:
    """A character's tellingness multiplier (round 2, D180): its reading's, or for reading 0 (the anchor's or the
    family's own) the largest of the readings it is set against; 1 where no table is loaded."""
    t = G.tell.get(site) if G is not None and G.tell else None
    if not t:
        return 1.0
    if r >= 1:
        return float(t.get(r, 1.0))
    xs = [t[int(v)] for v in vals if int(v) >= 1 and int(v) in t]
    return float(max(xs)) if xs else 1.0


def agreement(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Weighted share of agreement on the characters both cover; 0.5 where they share none."""
    n = X.shape[0]
    if X.shape[1] == 0:
        return np.full((n, n), 0.5)
    M = ~np.isnan(X)
    X1 = np.where(M, X, 0.0)
    X0 = (M & (X == 0)).astype(np.float64)
    Mf = M.astype(np.float64)
    agree = (X1 * w) @ X1.T + (X0 * w) @ X0.T
    tot = (Mf * w) @ Mf.T
    with np.errstate(invalid="ignore", divide="ignore"):
        A = np.where(tot > 0, agree / np.where(tot > 0, tot, 1.0), 0.5)
    return A


def similarity(fam: np.ndarray, A: np.ndarray) -> np.ndarray:
    same = (fam[:, None] == fam[None, :]) & (fam[:, None] >= 0)
    S = np.where(same, 0.5 + 0.5 * A, 0.0)
    np.fill_diagonal(S, 1.0)
    return S


# ---------------------------------------------------------------- the node test

def arrangements(labels: np.ndarray, strata: list[np.ndarray]) -> int:
    tot = 1
    for s in strata:
        cnt = Counter(labels[s].tolist())
        x = math.factorial(len(s))
        for k in cnt.values():
            x //= math.factorial(k)
        tot *= x
        if tot > 10 ** 12:
            return 10 ** 12
    return tot


def node_strata(comp: np.ndarray, stratified: bool) -> list[np.ndarray]:
    if not stratified:
        return [np.arange(len(comp))]
    by = defaultdict(list)
    for i, c in enumerate(comp.tolist()):
        by[c].append(i)
    multi = [np.asarray(v) for v in by.values() if len(v) > 1]
    single = [v[0] for v in by.values() if len(v) == 1]
    return multi + ([np.asarray(single)] if len(single) > 1 else [])


def stat_T(PS: np.ndarray, P: np.ndarray, onehot: np.ndarray) -> np.ndarray:
    """T for label one-hots (K, n, m): within-branch weighted mean similarity minus across-branch."""
    wn = np.einsum("kib,kib->k", onehot, PS @ onehot) if onehot.ndim == 3 else None
    wd = np.einsum("kib,kib->k", onehot, P @ onehot)
    tn, td = PS.sum(), P.sum()
    with np.errstate(invalid="ignore", divide="ignore"):
        return wn / wd - (tn - wn) / (td - wd)


def seed_of(*parts) -> int:
    return zlib.crc32("|".join(map(str, parts)).encode("utf-8"))


def nearest(Ssub: np.ndarray, comp: np.ndarray) -> np.ndarray:
    """Row-normalised nearest-version matrix: each version's most similar versions from other compilers (ties
    share the row); a version with none has an empty row."""
    other = comp[:, None] != comp[None, :]
    s = np.where(other, Ssub, -np.inf)
    top = s.max(axis=1, keepdims=True)
    sel = other & (np.abs(s - top) < 1e-12)
    k = sel.sum(axis=1, keepdims=True)
    return np.where(k > 0, sel / np.maximum(k, 1), 0.0)


def node_test(S: np.ndarray, idx: np.ndarray, lab: np.ndarray, comp: np.ndarray, wk: np.ndarray, key: str) -> dict:
    """The node test (§3.1 as set on the bench, D160): T = the weighted share of versions whose nearest version from
    another compiler sits on their own branch (weight 1/k each), against the same share under labels permuted
    within compilers (singles pooled). The plan's statistic (within-branch mean similarity minus across, pairs
    weighted (1/k)/(compiler's versions at the node)) is kept as T_mean / p_mean."""
    n = len(idx)
    cnt = Counter(comp.tolist())
    om = wk / np.asarray([cnt[c] for c in comp.tolist()], float)
    diff = comp[:, None] != comp[None, :]
    P = np.outer(om, om) * diff
    same = lab[:, None] == lab[None, :]
    wd = float((P * same).sum())
    xd = float(P.sum()) - wd
    out = {"n": n, "branches": int(len(set(lab.tolist()))), "compilers": len(cnt), "within": wd > 0, "across": xd > 0,
           "arrangements": 0, "testable": False, "T": np.nan, "p": np.nan, "p_rev": np.nan, "z": np.nan,
           "null_mean": np.nan, "null_sd": np.nan, "T_mean": np.nan, "p_mean": np.nan}
    if wd <= 0 or xd <= 0:
        return out
    if O.structure_only:
        arr = arrangements(lab, node_strata(comp, O.strata))
        out.update(arrangements=int(arr), testable=bool(arr >= O.min_arr))
        return out
    Ssub = S[np.ix_(idx, idx)]
    PS = P * Ssub
    Tm = float((PS * same).sum() / wd - (PS.sum() - (PS * same).sum()) / xd)
    NN = nearest(Ssub, comp) * wk[:, None]
    tot = float(NN.sum())
    T = float((NN * same).sum()) / tot
    out["T"], out["T_mean"] = T, Tm
    strata = node_strata(comp, O.strata)
    arr = arrangements(lab, strata)
    out["arrangements"] = int(arr)
    if arr < O.min_arr:
        return out
    rng = np.random.default_rng([O.seed, seed_of(key)])
    K = O.perms
    L = np.tile(lab, (K, 1))
    for s in strata:
        if len(s) > 1:
            L[:, s] = rng.permuted(L[:, s], axis=1)
    m = int(lab.max()) + 1
    oh = np.zeros((K, n, m))
    np.put_along_axis(oh, L[:, :, None], 1.0, axis=2)
    Tk = np.einsum("kib,kib->k", oh, NN @ oh) / tot
    Tmk = stat_T(PS, P, oh)
    Tmk = Tmk[np.isfinite(Tmk)]
    eps = 1e-12
    out.update(testable=True, p=float((1 + (Tk >= T - eps).sum()) / (K + 1)),
               p_rev=float((1 + (Tk <= T + eps).sum()) / (K + 1)), null_mean=float(Tk.mean()),
               null_sd=float(Tk.std()))
    out["z"] = float((T - Tk.mean()) / Tk.std()) if Tk.std() > 0 else np.nan
    if len(Tmk):
        out["p_mean"] = float((1 + (Tmk >= Tm - eps).sum()) / (len(Tmk) + 1))
    return out


# ---------------------------------------------------------------- mismatch (Q3)

def node_characters(st: np.ndarray, idx: np.ndarray, comp: np.ndarray, fam: np.ndarray, codes, cls_of, col_of,
                    fam_of, W: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The characters among one node's versions (every reading, the most common included) and their family
    memberships as characters of weight 1 (families first, readings second): (X, weights, half; -1 for a family)."""
    ch = characters(st[idx], codes, cls_of, col_of, fam_of, comp[idx], W, include_mode=True)
    X, w, half = ch.X, ch.w, ch.half
    fl = fam[idx]
    fs = [f for f, k in sorted(Counter(fl.tolist()).items()) if f >= 0 and k >= 2 and len(fl) - k >= 2]
    if fs:
        X = np.column_stack([X] + [(fl == f).astype(float)[:, None] for f in fs])
        w = np.r_[w, np.ones(len(fs))]
        half = np.r_[half, np.full(len(fs), -1)]
    return X, w, half


def diagnostic_scores(X: np.ndarray, w: np.ndarray, half: np.ndarray, lab: np.ndarray, comp: np.ndarray,
                      asserted: np.ndarray, tau: float) -> list[tuple]:
    """Mismatch at one node (§3.3 as set on the bench, D162). A branch's diagnostic characters, with the version
    itself left out: held by two or more of the branch's versions from two or more compilers, with at least `tau` of
    all their holders in the branch. D(v, c) = weight of c's diagnostic characters v holds minus that of its own
    branch's; mixed = the largest such excess on one half of the alignment where the other half favours its own
    branch (no closer to c there). Returns (local index, best D, its branch, mixed) for each version with words of its
    own."""
    n, k = X.shape
    if k == 0:
        return []
    Hf = (X == 1).astype(np.int32)
    branches = np.unique(lab)
    tot = Hf.sum(axis=0)
    cnt_b, cnt_bq, nq_b = {}, {}, {}
    for c in branches:
        m = lab == c
        cnt_b[c] = Hf[m].sum(axis=0)
        cnt_bq[c] = {q: Hf[m & (comp == q)].sum(axis=0) for q in np.unique(comp[m])}
        nq_b[c] = sum((v > 0).astype(np.int32) for v in cnt_bq[c].values())
    h0, h1 = half == 0, half == 1
    out = []
    for x in range(n):
        if asserted[x]:
            continue
        hx, bx, qx = Hf[x], lab[x], comp[x]
        t = np.maximum(tot - hx, 1)
        sc, sh = {}, {}
        for c in branches:
            if c == bx:
                kc = cnt_b[c] - hx
                nq = nq_b[c] - ((cnt_bq[c][qx] - hx == 0) & (hx > 0)).astype(np.int32)
            else:
                kc, nq = cnt_b[c], nq_b[c]
            m = (kc >= 2) & (nq >= 2) & (kc >= tau * t) & (hx > 0)
            wm = w * m
            sc[c] = float(wm.sum())
            sh[c] = (float(wm[h0].sum()), float(wm[h1].sum()))
        best, best_c, mix = -np.inf, None, -np.inf
        for c in branches:
            if c == bx:
                continue
            d = sc[c] - sc[bx]
            if d > best:
                best, best_c = d, int(c)
            for h in (0, 1):
                if sh[c][1 - h] <= sh[bx][1 - h]:
                    mix = max(mix, sh[c][h] - sh[bx][h])
        if best_c is not None:
            out.append((x, best, best_c, mix))
    return out


# ---------------------------------------------------------------- one cluster

def _key(p: tuple) -> str:
    return "/".join(map(str, p))


def analyse_cluster(cid: str) -> dict:
    why = Counter()
    W = O.weight_of()
    rows = {"nodes": [], "versions": [], "entries": [], "opps": [], "pairs": [], "reports": [], "skipped": why}
    gid = G.group_of.get(cid)
    by_rep: dict[str, list[Ev]] = defaultdict(list)
    comp_of_rep = {}
    for vid, rep, comp, how, w in G.units[cid]:
        if not str(comp).isdigit():
            why["unnamed_companion"] += 1
            continue
        e = evidence(vid, str(comp), w, why)
        if e is not None:
            by_rep[rep].append(e)
            comp_of_rep[rep] = int(comp)
    if not by_rep:
        return rows
    a, b = G.cl_start.get(cid, (0, 0))
    # ---- per report: characters, similarity, nodes, tests, mismatch
    for rep in sorted(by_rep):
        evs = by_rep[rep]
        vids = [e.vid for e in evs]
        n = len(evs)
        comp_codes = {}
        comp = np.asarray([comp_codes.setdefault(e.comp, len(comp_codes)) for e in evs])
        wk = np.asarray([e.wk for e in evs])
        fam = np.asarray([e.fam for e in evs])
        asserted = np.asarray([e.asserted for e in evs])
        st, codes, cls_of, col_of, fam_of = site_states(a, b, vids, 0)
        ch = characters(st, codes, cls_of, col_of, fam_of, comp, W)
        A = agreement(ch.X, ch.w)
        S = similarity(fam, A)
        companion = comp_of_rep[rep]
        cls_links = G.common_links.get((gid, companion), set()) if gid is not None else set()
        rows["reports"].append({"report_id": rep, "cluster_id": cid, "group_id": gid, "companion": companion,
                                "n_versions": n, "n_compilers": len(comp_codes),
                                "n_families": int(len(set(fam.tolist()))), "n_chars": int(ch.X.shape[1]),
                                "common_links": sorted(cls_links)})
        nodes: dict[tuple, list] = defaultdict(list)
        for i, e in enumerate(evs):
            P = e.path
            for j in range(len(P)):
                if j + 1 < len(P):
                    br = ("n", P[j + 1])
                elif e.full:
                    br = ("c", e.comp)
                else:
                    continue
                nodes[P[:j + 1]].append((i, br))
        vscore = defaultdict(list)
        for pre in sorted(nodes):
            items = nodes[pre]
            keys = sorted({br for _, br in items}, key=lambda x: (x[0], str(x[1])))
            if len(keys) < 2:
                continue
            code = {k: c for c, k in enumerate(keys)}
            idx = np.asarray([i for i, _ in items])
            lab = np.asarray([code[br] for _, br in items])
            res = node_test(S, idx, lab, comp[idx], wk[idx], rep + "|" + _key(pre))
            x = pre[-1]
            if x in cls_links:
                pos = "at"
            elif any(y in cls_links for y in pre[:-1]):
                pos = "below"
            elif any(y in cls_links for i, _ in items for y in evs[i].path[len(pre):]):
                pos = "above"
            else:
                pos = "off"
            tops = [k[1] for k in keys if k[0] == "n"]
            rows["nodes"].append({"report_id": rep, "cluster_id": cid, "node": _key(pre), "narrator": int(x),
                                  "depth": len(pre) - 1, "position": pos,
                                  "branch_tops": tops, "compiler_branches": sum(1 for k in keys if k[0] == "c"),
                                  **res})
            if O.structure_only:
                continue
            kinds = {code[k]: k[0] for k in keys}
            names = {code[k]: str(k[1]) for k in keys}
            Xn, wn, hn = node_characters(st, idx, comp, fam, codes, cls_of, col_of, fam_of, W)
            for x, D, c, mix in diagnostic_scores(Xn, wn, hn, lab, comp[idx], asserted[idx], O.tau_diag):
                vscore[int(idx[x])].append((len(pre) - 1, D, names.get(c, ""), kinds.get(c, ""), mix))
        for i, e in enumerate(evs):
            sc = sorted(vscore.get(i, []))
            rows["versions"].append({
                "report_id": rep, "cluster_id": cid, "version_id": e.vid, "companion": companion,
                "path": list(e.path), "full": e.full, "compiler": e.comp, "weight": e.wk, "family": e.fam,
                "asserted": e.asserted, "kind": e.kind, "sanad_ids": list(e.sids),
                "score_depth": [s[0] for s in sc], "score_D": [s[1] for s in sc], "score_branch": [s[2] for s in sc],
                "score_kind": [s[3] for s in sc], "score_mixed": [s[4] for s in sc]})
    if O.structure_only:
        return rows
    # ---- the cluster tree: entries (Q5), opportunities (Q4), companion pairs (Q6)
    items = [(rep, e) for rep in sorted(by_rep) for e in by_rep[rep]]
    vids = sorted({e.vid for _, e in items})
    vpos = {v: k for k, v in enumerate(vids)}
    rowv = np.asarray([vpos[e.vid] for _, e in items])
    comp_codes = {}
    comp = np.asarray([comp_codes.setdefault(e.comp, len(comp_codes)) for _, e in items])
    fam = np.asarray([e.fam for _, e in items])
    paths_ = [e.path for _, e in items]
    chars_by_level = {}
    for level in ((0, 1, 2) if G.pair_level else (0, 1)):
        st, codes, cls_of, col_of, fam_of = site_states(a, b, vids, level)
        st = st[rowv] if st.shape[1] else np.zeros((len(items), 0), np.int16)
        chars_by_level[level] = characters(st, codes, cls_of, col_of, fam_of, comp, W, include_mode=True)
    _entries(cid, gid, items, paths_, comp, chars_by_level, rows)
    _opportunities(cid, items, paths_, rows)
    if len(by_rep) >= 2:
        c0, c1 = chars_by_level[0], chars_by_level[1]
        A0 = agreement(c0.X[:, ~c0.mode], c0.w[~c0.mode])
        if 2 in chars_by_level:             # round 2: two non-anchor families' own sites join the cross-family part
            c2 = chars_by_level[2]
            A1 = agreement(np.column_stack([c1.X[:, ~c1.mode], c2.X[:, ~c2.mode]]),
                           np.r_[c1.w[~c1.mode], c2.w[~c2.mode]])
        else:
            A1 = agreement(c1.X[:, ~c1.mode], c1.w[~c1.mode])
        same = (fam[:, None] == fam[None, :]) & (fam[:, None] >= 0)
        S6 = np.where(same, 0.5 + 0.5 * A0, 0.25 * A1)
        _pairs(cid, items, comp, S6, rows)
    return rows


def _lca(paths_: list[tuple], idx) -> list:
    """The longest path prefix shared by the versions in idx."""
    idx = list(idx)
    lca = list(paths_[idx[0]])
    for i in idx[1:]:
        p = paths_[i]
        m = 0
        while m < len(lca) and m < len(p) and lca[m] == p[m]:
            m += 1
        lca = lca[:m]
    return lca


def _entries(cid, gid, items, paths_, comp, chars_by_level, rows) -> None:
    """Entry nodes of the characters on the cluster tree (§3.4; D163): the lowest common ancestor of the carriers
    whose whole path is known (a carrier known only down to its meeting narrator need only lie on its line; if one
    does not, the ancestor of all carriers), accepted when at least tau of its covered descendants carry the
    reading and some covered version outside it does not."""
    for level, ch in chars_by_level.items():
        if ch.X.shape[1] == 0:
            continue
        cand = defaultdict(list)
        for k in range(ch.X.shape[1]):
            x = ch.X[:, k]
            car = np.flatnonzero(x == 1)
            cov = ~np.isnan(x)
            known = [i for i in car if items[i][1].full] or list(car)
            lca = _lca(paths_, known)
            if any(tuple(paths_[i][:len(lca)]) != tuple(lca[:len(paths_[i])]) for i in car):
                lca = _lca(paths_, car)
            if not lca:
                cand[(ch.site[k], level)].append((k, None, 0.0, 0, len(car)))
                continue
            L = len(lca)
            under = np.asarray([len(p) >= L and tuple(p[:L]) == tuple(lca) for p in paths_])
            desc = under & cov
            purity = float((under & (x == 1)).sum() / desc.sum()) if desc.sum() else 0.0
            outgroup = int((cov & ~under).sum())
            cand[(ch.site[k], level)].append((k, tuple(lca), purity, outgroup, len(car)))
        for (site, lv), cs in cand.items():
            acc = [c for c in cs if c[1] is not None and c[2] >= O.tau and c[3] > 0]
            non_mode = [c for c in acc if not ch.mode[c[0]]]
            keep = non_mode if non_mode else [c for c in acc if ch.mode[c[0]]][:1]
            for k, lca, purity, outgroup, ncar in cs:
                accepted = any(c[0] == k for c in keep)
                if lca is None:
                    placed = "above_companions"
                elif accepted:
                    placed = "entry"
                else:
                    placed = "not_placed"
                if placed == "not_placed" and ch.mode[k]:
                    continue
                # where else it could have entered: up the single strand above the entry node
                strand = []
                if lca is not None and accepted:
                    p = lca
                    while len(p) > 1:
                        par = p[:-1]
                        L = len(par)
                        kids = {q[L] for q in paths_ if len(q) > L and tuple(q[:L]) == par}
                        if len(kids) > 1:
                            break
                        # round 2 (D181): nor past a narrator a version ends at (its compiler heard him without the
                        # change), as the opportunity's strand stops there
                        if G.pair_level and any(tuple(q) == tuple(par) for q in paths_):
                            break
                        strand.append(int(par[-1]))
                        p = par
                carriers = [items[i][1].vid for i in np.flatnonzero(ch.X[:, k] == 1)]
                rows["entries"].append({
                    "cluster_id": cid, "group_id": gid, "level": ("family", "cluster", "pair")[lv], "site_code": int(site),
                    "reading_id": int(ch.reading[k]), "cls": CLS_NAMES[ch.cls[k]] if ch.cls[k] >= 0 else None,
                    "mode": bool(ch.mode[k]), "placed": placed, "node": _key(lca) if lca else "",
                    "narrator": int(lca[-1]) if lca else None, "depth": len(lca) - 1 if lca else -1,
                    "companion": int(lca[0]) if lca else None, "purity": purity, "outgroup": outgroup,
                    "n_carriers": ncar, "strand": strand, "carriers": sorted(set(carriers))})


def _opportunities(cid, items, paths_, rows) -> None:
    """Every node of the cluster tree where a change entering at its narrator would be seen (§3.5)."""
    children = defaultdict(set)
    under = defaultdict(list)
    ends = Counter()
    for i, p in enumerate(paths_):
        ends[tuple(p)] += 1
        for L in range(1, len(p) + 1):
            under[p[:L]].append(i)
            children[p[:L - 1]].add(p[L - 1])
    for pre, idx in under.items():
        comps = {items[i][1].comp for i in idx}
        if len(idx) < 2 or len(comps) < 2:
            continue
        sibs = children[pre[:-1]] - {pre[-1]}
        if not sibs:
            continue
        words = float(np.mean([G.n_tok.get(items[i][1].vid, 0) for i in idx]))
        book = []
        for i in idx:
            e = items[i][1]
            for sid in e.sids:
                pp = G.passage.get(sid)
                if pp is not None:
                    # positions count from the compiler end; the node sits at len(chain)-1-depth on the raw chain
                    book.append(1.0 if (len(G.path.get(sid, ())) - 1 - (len(pre) - 1)) < pp else 0.0)
        # round 2's credit rule (D181): the narrators down the single strand below this node (one student each, no
        # version ending there) down to where it branches; a change entering anywhere on it is seen alike, so they
        # share this opportunity as an entry's strand shares its credit
        strand, p = [], pre
        while len(children[p]) == 1 and not ends[p]:
            p = p + (next(iter(children[p])),)
            strand.append(int(p[-1]))
        rows["opps"].append({"cluster_id": cid, "node": _key(pre), "narrator": int(pre[-1]), "depth": len(pre) - 1,
                             "companion": int(pre[0]), "n_desc": len(idx), "n_compilers": len(comps),
                             "n_siblings": len(sibs), "words": words,
                             "book_share": float(np.mean(book)) if book else 0.0, "strand": strand})


def _pairs(cid, items, comp, S6, rows) -> None:
    """Is companion line B nested in line A (§3.6)?"""
    reps = sorted({r for r, _ in items})
    idx_of = {r: np.asarray([k for k, (rr, _) in enumerate(items) if rr == r]) for r in reps}
    wk = np.asarray([e.wk for _, e in items])
    asserted = np.asarray([e.asserted for _, e in items])
    for A in reps:
        ia = idx_of[A]
        tops = defaultdict(list)
        for k in ia:
            p = items[k][1].path
            tops[p[1] if len(p) > 1 else ("c", items[k][1].comp) if items[k][1].full else None].append(k)
        tops.pop(None, None)
        groups = [np.asarray(v) for _, v in sorted(tops.items(), key=lambda kv: str(kv[0]))]
        for B in reps:
            if B == A:
                continue
            ib = idx_of[B][~asserted[idx_of[B]]]
            if not len(ib):
                continue
            best, nb = -np.inf, 0
            for X in (groups if len(groups) >= 2 else [ia]):
                pw = np.outer(wk[ib], wk[X]) * (comp[ib][:, None] != comp[X][None, :])
                if pw.sum() <= 0:
                    continue
                close = float((S6[np.ix_(ib, X)] * pw).sum() / pw.sum())
                if len(groups) >= 2:
                    rest = np.setdiff1d(ia, X)
                else:
                    rest = np.setdiff1d(np.arange(len(items)), np.r_[ia, idx_of[B]])
                pr = np.outer(wk[X], wk[rest]) * (comp[X][:, None] != comp[rest][None, :]) if len(rest) else None
                ref = float((S6[np.ix_(X, rest)] * pr).sum() / pr.sum()) if pr is not None and pr.sum() > 0 else 0.5
                D = close - ref
                if D > best:
                    best = D
                nb += 1
            if nb:
                rows["pairs"].append({"cluster_id": cid, "A": A, "B": B, "companion_A": int(A.rsplit("-", 1)[1]),
                                      "companion_B": int(B.rsplit("-", 1)[1]), "n_A": len(ia), "n_B": len(ib),
                                      "branches_A": len(groups), "D": float(best)})


# ---------------------------------------------------------------- the run

def _init(inputs: Inputs, opts: Opts) -> None:
    global G, O
    G, O = inputs, opts


def _work(cids: list[str]) -> dict:
    out = {k: [] for k in ("nodes", "versions", "entries", "opps", "pairs", "reports")}
    why = Counter()
    for c in cids:
        r = analyse_cluster(c)
        for k in out:
            out[k].extend(r[k])
        why.update(r["skipped"])
    out["skipped"] = why
    return out


def run(inputs: Inputs, opts: Opts, workers: int | None = None, clusters: list[str] | None = None) -> dict:
    """Every cluster (or the given ones); returns DataFrames."""
    _init(inputs, opts)
    cids = clusters if clusters is not None else inputs.clusters
    # big clusters first so the pool stays busy; batches of about equal work
    size = {c: len(inputs.units.get(c, ())) for c in cids}
    order = sorted(cids, key=lambda c: (-size[c], c))
    batches, cur, cur_w = [], [], 0
    for c in order:
        cur.append(c)
        cur_w += size[c] ** 2 + 50
        if cur_w > 400_000:
            batches.append(cur)
            cur, cur_w = [], 0
    if cur:
        batches.append(cur)
    workers = workers or max(1, (mp.cpu_count() or 2) - 1)
    parts = []
    if workers == 1 or len(batches) == 1:
        parts = [_work(bt) for bt in batches]
    else:
        ctx = mp.get_context("fork")
        with ctx.Pool(workers) as pool:
            parts = pool.map(_work, batches, chunksize=1)
    out, why = {}, Counter()
    for k in ("nodes", "versions", "entries", "opps", "pairs", "reports"):
        rows = [r for p in parts for r in p[k]]
        out[k] = pd.DataFrame(rows)
    for p in parts:
        why.update(p["skipped"])
    out["skipped"] = dict(why)
    sort = {"nodes": ["report_id", "node"], "versions": ["report_id", "version_id"],
            "entries": ["cluster_id", "level", "site_code", "reading_id"], "opps": ["cluster_id", "node"],
            "pairs": ["cluster_id", "A", "B"], "reports": ["report_id"]}
    for k, cols in sort.items():
        if len(out[k]):
            out[k] = out[k].sort_values(cols, kind="stable").reset_index(drop=True)
    if len(out["entries"]):
        out["entries"]["site_id"] = [inputs.site_names[i] for i in out["entries"]["site_code"]]
    return out
