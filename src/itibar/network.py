"""`make network`: the transmission network over time (docs/prompts/network.md).

Every definition here is fixed in reports/network_predictions.md §2, which was committed before this module was
run on the corpus; a later change is a variant, never an edit. This module computes, per unit, and writes
out/network/*.parquet; network_stats.py turns that into the tests, and network_report.py writes them up.

Units: G, the meaning group; K, the companion report (the group's chains that end at one named companion, kappa
counted from him). Files, all keyed by (unit, group_id, companion):

  chains.parquet    one row per chain: first_written and its basis (or the undated reason), where it starts
                    handing on a book, and whether it is connected
  joins.parquet     one row per later chain and unit: its join class and its new narrators (predictions §2.5-2.7)
  units.parquet     earliest attestation, kappa at each cutoff and threshold (cut and `open`), companions
  links.parquet     common links, one row per (unit, variant, common link)
  steps.parquet     the common links of the oral chains written by each cutoff
  draws.parquet     the random-order benchmark (§2.8)
  gains.parquet     the rise in kappa from each join class alone, and its loss when left out (P6)
  routes.parquet    distinct oral routes of units with a common link: through, dive or independent (P10)
  tabarani.parquet  the chains that break al-Tabarani's claims, classed against the books dated by 360 (P9)
  exceptions.parquet  oral-only common links that are not common links of the full bundle, with the reason (D116)
  solitude.parquet  teacher-student links on oral routes, and whether the student is the teacher's only one (P11)

It then adds the per-report columns to out/records.parquet (RECORD_COLUMNS)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import bundle as bundle_mod
from itibar import config, data, load, paths, timeline as T
from itibar.bundle import PROPHET, SINK, Bundle
from itibar.flow import vertex_connectivity
from itibar.load import Chain, Corpus
from itibar.structure import (NARRATOR_KINDS, ContinuityRule, branching, continuity, link_continuity, lower_succ,
                              narrators_pass, on_path_subgraph, ordinal_of, reach, reverse, threshold_succ,
                              uncuttable)

# The network's thresholds drop narrators from the union graph (`trust: node`), as its predictions committed
# before the corpus run define them. Since structure version 6 (D123) structure's own thresholds keep whole
# chains, which is this module's `attested` variant: both test a chain with structure.narrators_pass.
RULE = "node"

CLASSES = ("a", "b", "c", "d", "e", "n", "s", "u")
HEARING = {"haddathana", "akhbarana", "anbaana", "samitu"}
KEY = ["unit", "group_id", "companion"]


def out_dir():
    return paths.OUT_DIR / "network"


# ---------------------------------------------------------------- chains

@dataclass
class Rec:
    """One chain of a unit, dated, with the point where it starts handing on a book."""
    ch: Chain
    info: bundle_mod.ChainInfo
    year: int | None
    basis: str
    passage: T.Passage | None
    oral: Chain

    @property
    def stop(self) -> int:
        """Lowest position of the oral segment: the book point, or the first position outside a book role."""
        if self.passage is not None:
            return self.passage.pos
        roles = set(self.info.role_positions)
        n = len(self.ch.rawis)
        return next((p for p in range(n) if p not in roles), n - 1)

    @property
    def segment(self) -> list[tuple[int, str]]:
        """(position, node) from the companion down to `stop`."""
        return [(p, self.info.nodes[p]) for p in range(len(self.ch.rawis) - 1, self.stop - 1, -1)]


def prepare(gid: int, chains: list[Chain], corpus: Corpus, tl: T.Timeline, rule: str | None = None) -> list[Rec]:
    rule = rule or T.cfg()["passage"]
    info = {c.sanad_id: c for c in bundle_mod.build(gid, chains, corpus).chains}
    links = T.report_links(chains, tl)
    out = []
    for ch in chains:
        year, basis = tl.first_written(ch)
        pas = tl.passage(ch, links, rule, year) if year is not None else None
        out.append(Rec(ch, info[ch.sanad_id], year, basis, pas, T.oral_chain(ch, pas)))
    return out


def units(gid: int, recs: list[Rec], corpus: Corpus) -> list[tuple[str, int, list[Rec]]]:
    """(unit, companion, its recs): the group, then each named companion's report. G has companion -1."""
    by: dict[int, list[Rec]] = defaultdict(list)
    for r in recs:
        if r.info.ends_companion and not r.info.unnamed_companion:
            by[r.ch.rawis[-1]].append(r)
    return [("G", -1, recs)] + [("K", c, by[c]) for c in sorted(by)]


# ---------------------------------------------------------------- graphs

@dataclass
class Graph:
    B: Bundle
    on: set[str]
    sub: dict[str, set[str]]


def graph(gid: int, chains: list[Chain], corpus: Corpus, ordinal: int = 0) -> Graph:
    B = bundle_mod.build(gid, chains, corpus)
    on, sub = on_path_subgraph(threshold_succ(B, corpus, ordinal, RULE))
    return Graph(B, on, sub)


def chain_passes(ch: Chain, corpus: Corpus, min_ordinal: int) -> bool:
    """Does every narrator of the chain outside a book role pass the threshold? (`trust: attested`; the same
    test as structure's thresholds, D123)"""
    return narrators_pass(ch.rawis, bundle_mod.book_roles(ch, corpus.books).positions, ch.top_unnamed, corpus,
                          min_ordinal)


def incompatible(ch: Chain, corpus: Corpus, rule: ContinuityRule) -> bool:
    """Does any link of the chain fail the continuity rule? Such a link often marks a dropped or misresolved
    name, which can make a branch nobody transmitted (`drop_incompatible`)."""
    return any(link_continuity(corpus.narrators, ch.rawis[p + 1], ch.rawis[p], rule)[0] == "incompatible"
               for p in range(len(ch.rawis) - 1))


def common_links(gid: int, chains: list[Chain], corpus: Corpus, ordinal: int = 0, k: int | None = None,
                 trust: str = "node", link_rule: str | None = None) -> list[str]:
    """`link_rule`: a rule of config/common_link.yaml (the configured one by default); `k`: our rule with that k."""
    if trust == "attested":
        chains, ordinal = [c for c in chains if chain_passes(c, corpus, ordinal)], 0
    if not chains:
        return []
    g = graph(gid, chains, corpus, ordinal)
    return branching(g.B, g.on, g.sub, link_k=k, rule=link_rule).common_links


def open_succ(B: Bundle, corpus: Corpus, min_ordinal: int, source: str) -> dict[str, set[str]]:
    """The `open` graph: a line is complete when it reaches whoever recorded it, so recorders never limit the
    count. The teacher of a book's compiler (or of its transmitter) leads to the sink, as does a narrator a
    quoting book starts from; compilers and transmitters transmit only in their narrator role."""
    def ok(v: str) -> bool:
        k = B.kind[v]
        return v == source or k == "prophet" or (k in NARRATOR_KINDS and ordinal_of(B, corpus, v) >= min_ordinal)

    succ: dict[str, set[str]] = defaultdict(set)

    def end(u: str, recorder: str) -> None:
        if u == source:                     # the recorder heard the source himself: one line per recorder
            x = f"x{recorder}"
            succ[u].add(x)
            succ[x].add(SINK)
        else:
            succ[u].add(SINK)

    for (u, v) in B.edges:
        if B.kind[u] in ("compiler", "book", "gap") or B.kind[v] in ("book", "gap") or not ok(u):
            continue
        role = (u, v) in B.role_edges
        if B.kind[v] == "compiler":
            if not role:
                end(u, v)
            continue
        if (u, v) in B.role_in and not role:
            end(u, v)
        if u in B.nr_in.get(v, ()) and ok(v):
            succ[u].add(v)
    return succ


def kappas(gid: int, chains: list[Chain], corpus: Corpus, source: str | None = None,
           trust: str = "node") -> dict[str, tuple[int, int]]:
    """{threshold: (kappa, open kappa)}; from the companion `source` in K, else from the Prophet.
    trust node: the threshold drops narrators from the union graph (the κ of docs/METHODS.md). attested: it drops whole
    chains first, so no route can be spliced from a chain that fails it."""
    src = source or PROPHET
    out, B, prev = {}, None, -1
    for t, o in corpus.scale.thresholds.items():
        use = [c for c in chains if chain_passes(c, corpus, o)] if trust == "attested" else chains
        if not use:
            out[t] = (0, 0)
            continue
        if B is None or len(use) != prev:              # thresholds are nested, so equal size means equal set
            B, prev = bundle_mod.build(gid, use, corpus), len(use)
        cutoff = 0 if trust == "attested" else o
        cut = vertex_connectivity(threshold_succ(B, corpus, cutoff, RULE), src, SINK, uncuttable(B) | {src}).value
        op = vertex_connectivity(open_succ(B, corpus, cutoff, src), src, SINK, {PROPHET, SINK, src}).value
        out[t] = (cut, op)
    return out


def kappa_lower(gid: int, chains: list[Chain], corpus: Corpus, source: str | None = None) -> dict[str, int]:
    """κ_lower by the three hypotheses of docs/METHODS.md, at each threshold."""
    B = bundle_mod.build(gid, chains, corpus)
    src = source or PROPHET
    bad = {e for e, v in continuity(B, corpus)[0].items() if v == "incompatible"}
    out = {}
    for t, o in corpus.scale.thresholds.items():
        vals = []
        for merge, drop in ((False, frozenset()), (True, frozenset()), (False, bad)):
            if drop is bad and not bad:
                continue
            succ, unc = lower_succ(B, corpus, o, merge=merge, drop_edges=drop, rule=RULE)
            s = src
            if merge and source is not None:
                h = int(corpus.narrators.homonym[int(source[1:])])
                s = f"h{h}" if h >= 0 else source
            vals.append(vertex_connectivity(succ, s, SINK, unc | {s}).value)
        out[t] = min(vals)
    return out


def merged_corpus(corpus: Corpus) -> tuple[Corpus, dict[int, int]]:
    """Same-name narrators as one (the smallest id of each same-name cluster): the corpus, and the id map."""
    nar = corpus.narrators
    first: dict[int, int] = {}
    canon: dict[int, int] = {}
    for rid in np.flatnonzero(nar.homonym >= 0):
        h = int(nar.homonym[rid])
        canon[int(rid)] = first.setdefault(h, int(rid))
    b = corpus.books
    m = {k: canon.get(v, v) for k, v in b.compiler_rawi.items()}
    t = {k: canon.get(v, v) for k, v in b.transmitter_rawi.items()}
    return replace(corpus, books=replace(b, compiler_rawi=m, transmitter_rawi=t)), canon


def merge_ids(ch: Chain, canon: dict[int, int]) -> Chain:
    return replace(ch, rawis=tuple(canon.get(r, r) for r in ch.rawis))


# ---------------------------------------------------------------- distinct oral routes

@dataclass(frozen=True)
class Route:
    """A distinct oral route: its narrators down to the book it ends in, at its first written date."""
    year: int
    book_id: int                 # the book that first records it
    sanad_id: int
    chain: Chain


def distinct_routes(recs: list[Rec], tl: T.Timeline) -> list[Route]:
    best: dict[tuple, Route] = {}
    for r in recs:
        if r.year is None or not r.info.connected:
            continue
        sig = (r.oral.rawis, r.info.unnamed_companion, tl.author[r.oral.book_id])
        new = Route(r.year, r.ch.book_id, r.ch.sanad_id, r.oral)
        old = best.get(sig)
        if old is None or (new.year, new.book_id, new.sanad_id) < (old.year, old.book_id, old.sanad_id):
            best[sig] = new
    return sorted(best.values(), key=lambda r: (r.year, r.book_id, r.sanad_id))


def draw(routes: list[Route], m: int, rng: np.random.Generator) -> list[Route]:
    """`m` routes: whole books in random order, the last book cut to size."""
    by: dict[int, list[Route]] = defaultdict(list)
    for r in routes:
        by[r.book_id].append(r)
    books = sorted(by)
    out: list[Route] = []
    for i in rng.permutation(len(books)):
        take = by[books[i]]
        if len(out) + len(take) > m:
            pick = sorted(rng.choice(len(take), size=m - len(out), replace=False))
            take = [take[j] for j in pick]
        out += take
        if len(out) == m:
            return out
    return out


def horizon_of(routes: list[Route], corpus: Corpus) -> int | None:
    """The generation (tabaka) the early routes typically end in: the median, over routes, of their last
    narrator outside a book role."""
    ends = []
    for r in routes:
        roles = bundle_mod.book_roles(r.chain, corpus.books).positions
        p = next((i for i in range(len(r.chain.rawis)) if i not in roles), None)
        t = int(corpus.narrators.tabaka[r.chain.rawis[p]]) if p is not None else 0
        if t > 0:
            ends.append(t)
    return int(np.median(ends)) if ends else None


def horizon_kappas(gid: int, routes: list[Route], corpus: Corpus, horizon: int, source: str | None,
                   trust: str) -> dict[str, int]:
    """κ of the routes down to one generation (D117): each route is cut, from the Prophet down, before its first
    narrator later than `horizon` (unknown generations are passed over), and ends there, as in `open`. A threshold
    drops narrators, or under `attested` any route whose kept part has one that fails. Early and drawn routes are
    then judged over the same generations, so later chains cannot fail just for being longer."""
    nar = corpus.narrators
    B = bundle_mod.build(gid, [r.chain for r in routes], corpus)
    info = {c.sanad_id: c for c in B.chains}
    cut = []
    for r in routes:
        n, p = len(r.chain.rawis), len(r.chain.rawis) - 1
        while p - 1 >= 0 and int(nar.tabaka[r.chain.rawis[p - 1]]) <= horizon:
            p -= 1
        roles = bundle_mod.book_roles(r.chain, corpus.books).positions
        cut.append([info[r.sanad_id].nodes[q] for q in range(n - 1, p - 1, -1) if q not in roles])
    src = source or PROPHET
    out = {}
    for t, o in corpus.scale.thresholds.items():
        succ: dict[str, set[str]] = defaultdict(set)
        for nodes in cut:
            path = nodes[1:] if source is not None and nodes and nodes[0] == source else nodes
            ok = [v == source or ordinal_of(B, corpus, v) >= o for v in nodes]
            if trust == "attested" and not all(ok):
                continue
            if not path or (source is not None and nodes[0] == source and not ok[0]):
                continue
            chain_ = [src, *path, SINK]
            good = {v for v, k in zip(nodes, ok) if k} | {src, SINK}
            for u, v in zip(chain_, chain_[1:]):
                if u in good and v in good:
                    succ[u].add(v)
        out[t] = vertex_connectivity(succ, src, SINK, {src, SINK}).value
    return out


# ---------------------------------------------------------------- join classes (predictions §2.5)

@dataclass
class Earlier:
    """What a later chain is compared with: the bundle of the chains first written before it."""
    on: set[str]
    edges: set[tuple[str, str]]
    attested: set[str]                       # companions narrating directly from the Prophet on a route
    links: list[str]                         # the earlier oral chains' common links
    below: set[str]                          # the common links and everything below them
    above: set[str]                          # everything strictly above a common link


def earlier_bundle(gid: int, recs: list[Rec], corpus: Corpus, oral: Corpus, link_rule: str | None = None) -> Earlier:
    g = graph(gid, [r.ch for r in recs], corpus)
    links = [v for v in common_links(gid, [r.oral for r in recs], oral, link_rule=link_rule) if v in g.on]
    below: set[str] = set()
    for v in links:
        below |= reach(g.sub, v)
    pred = reverse(g.sub)
    above: set[str] = set()
    for v in links:
        above |= reach(pred, v)
    return Earlier(g.on, set(g.B.edges), set(g.sub.get(PROPHET, ())), links, below,
                   above - set(links) - {PROPHET})


def place(j: str, e: Earlier) -> str:
    """b, c or s for a chain that joins the earlier bundle at `j` (and n when it has no common link)."""
    if not e.links:
        return "n"
    if j in e.below:
        return "b"
    return "c" if j in e.above else "s"


def classify(r: Rec, e: Earlier, unit: str = "G") -> dict:
    """The join class of one later chain, with its join node, new narrators and detours. In K the companion is
    the unit, so he is never new (§2.3); if no earlier chain of his reaches a book, nothing has branched yet (n)."""
    seg = r.segment
    nodes = [v for _, v in seg]
    if not r.info.connected:
        return {"cls": "u", "cls_departure": "u", "join": None, "new": [], "detour": False}
    shared = [i for i, v in enumerate(nodes) if v in e.on]
    new = [(p, v) for p, v in seg if v not in e.on]
    last = max(shared) if shared else None
    detour = last is not None and any(
        nodes[i] not in e.on or (i > 0 and (nodes[i - 1], nodes[i]) not in e.edges) for i in range(1, last + 1))
    out = {"join": nodes[last] if last is not None else None, "new": new, "detour": bool(detour)}
    if unit == "G" and nodes[0] not in e.attested:
        cls = dep = "e" if shared else "d"
    elif r.passage is not None:
        cls = dep = "a"
    elif last is None:
        cls = dep = "n"
    else:
        cls = place(nodes[last], e)
        i = 0                                # the last node of the shared prefix, from the Prophet down
        while i + 1 < len(nodes) and nodes[i + 1] in e.on and (nodes[i], nodes[i + 1]) in e.edges:
            i += 1
        dep = place(nodes[i], e)
    return {**out, "cls": cls, "cls_departure": dep}


# ---------------------------------------------------------------- trust and generations (§2.6)

def level(node: str, B_kind: str, rid: int, corpus: Corpus) -> int:
    """Taqrib level 1-12; 0 for an undescribed or unnamed narrator."""
    nar = corpus.narrators
    if B_kind != "narrator" or nar.is_stub[rid]:
        return 0
    rank = int(nar.rank_no[rid])
    return rank if 1 <= rank <= 12 else 0


def distrusted(lv: int) -> bool:
    return lv == 0 or lv >= 8


def is_companion(rid: int, kind: str, corpus: Corpus) -> bool:
    return kind == "ucomp" or (kind == "narrator" and bool(corpus.narrators.is_companion[rid]))


def kind_of(node: str) -> str:
    return {"r": "narrator", "m": "mubham", "u": "ucomp", "g": "gap"}.get(node[0], "other")


def weakest(levels: list[int]) -> int | None:
    """The weakest level: unknown (0) counts as weaker than level 8 and stronger than level 9, like majhul al-'ayn's
    neighbours; only whether it is distrusted is scored, and both sides of 8 are."""
    if not levels:
        return None
    return max(levels, key=lambda x: 8.5 if x == 0 else x)


def graded(seg: list[tuple[int, str]], ch: Chain, corpus: Corpus) -> list[tuple[int, str, int, int]]:
    """(rawi, node, level, tabaka) of the narrators on a segment below the companions."""
    out = []
    for p, v in seg:
        rid, k = ch.rawis[p], kind_of(v)
        if k not in ("narrator", "mubham") or is_companion(rid, k, corpus):
            continue
        out.append((rid, v, level(v, k, rid, corpus), int(corpus.narrators.tabaka[rid]) if k == "narrator" else 0))
    return out


def same_generations(x: list[tuple], early: list[list[tuple]]) -> dict:
    """X's new narrators against the earliest chains over the generations both cover (P7)."""
    xt = [t for *_, t in x if t > 0]
    et = [t for e in early for *_, t in e if t > 0]
    none = {"x_distrusted": None, "e_distrusted": None, "x_n": 0, "x_bad": 0, "e_n": 0, "e_bad": 0}
    if not xt or not et:
        return none
    lo, hi = max(min(xt), min(et)), min(max(xt), max(et))
    xs = [lv for *_, lv, t in x if lo <= t <= hi]
    es = [[lv for *_, lv, t in e if lo <= t <= hi] for e in early]
    es = [e for e in es if e]
    if lo > hi or not xs or not es:
        return none
    flat = [lv for e in es for lv in e]
    return {"x_distrusted": distrusted(weakest(xs)), "e_distrusted": float(np.mean([distrusted(weakest(e)) for e in es])),
            "x_n": len(xs), "x_bad": sum(map(distrusted, xs)), "e_n": len(flat), "e_bad": sum(map(distrusted, flat))}


def segment_words(r: Rec, new: list[tuple[int, str]]) -> dict:
    """Transmission words on the links that touch a new narrator: hearing words, «عن» and its like, unknown."""
    muanan = set(config.load("structure")["continuity"]["muanan_words"])
    newp = {p for p, _ in new}
    c: Counter = Counter()
    for p, _ in r.segment:
        if p - 1 < r.stop or not ({p, p - 1} & newp):
            continue
        word, _, cls = r.ch.words.get(p) or (None, None, None)
        c["hearing" if cls in HEARING else "muanan" if word in muanan else "other" if word else "unknown"] += 1
    return {f"w_{k}": c.get(k, 0) for k in ("hearing", "muanan", "other", "unknown")}


# ---------------------------------------------------------------- one group

@dataclass
class World:
    corpus: Corpus
    oral: Corpus
    tl: T.Timeline
    first_seen: np.ndarray                   # rawi id -> the first year any dated chain names him (0 = never)
    breaking: dict[int, list[tuple[int, int]]]          # group -> [(claim_id, sanad_id)] (P9)
    passage: str = "report"                  # the book rule (§2.2)
    trust: str = "node"                      # what a threshold drops: narrators (docs/METHODS.md) or whole chains
    drop_incompatible: bool = False          # leave out chains with a continuity-incompatible link
    rule: ContinuityRule | None = None
    link_rule: str = "itibar"                # which rule names the common link (config/common_link.yaml)
    books: frozenset[int] | None = None      # only these books' chains (None = every book)

    def links(self, gid: int, chains: list[Chain], ordinal: int = 0, k: int | None = None) -> list[str]:
        """Common links of oral chains, under this world's rule and its reading of a threshold."""
        return common_links(gid, chains, self.oral, ordinal, k, self.trust, None if k is not None else self.link_rule)


def cutoffs() -> list[int]:
    return [int(x) for x in T.cfg()["cutoffs"]]


def link_rows(base: dict, gid: int, recs: list[Rec], chains: list[Chain], W: World, full: bool) -> list[dict]:
    """The common links of the dated oral chains under every variant of §2.4 (robustness only where `full`)."""
    dated = [r for r in recs if r.year is not None]
    th = W.corpus.scale.thresholds
    rows = []

    def add(variant: str, cls: list[str]) -> None:
        rows.extend({**base, "variant": variant, "node": v} for v in cls)

    oral = [r.oral for r in dated]
    for t, o in th.items():
        add("base" if t == "all" else t, W.links(gid, oral, o))
    if W.link_rule == "itibar":
        add("k3", W.links(gid, oral, k=3))
    if full or W.link_rule != "itibar" or W.books is not None:     # nothing cut, the catalogue's roles
        add("full", common_links(gid, [r.ch for r in dated], W.oral, link_rule=W.link_rule))
    if full:
        links = T.report_links(chains, W.tl)
        for rule in T.cfg()["passage_variants"]:
            alt = [T.oral_chain(r.ch, W.tl.passage(r.ch, links, rule, r.year)) for r in dated]
            add(rule, common_links(gid, alt, W.corpus if rule == "none" else W.oral, link_rule=W.link_rule))
        mc, canon = merged_corpus(W.oral)
        for name, chs, c in (("merged", [merge_ids(c, canon) for c in oral], mc),
                             ("no_unnamed", [r.oral for r in dated if not r.info.unnamed_companion], W.oral),
                             ("no_quoting", [r.oral for r in dated if r.ch.book_id not in W.tl.quoting], W.oral)):
            add(name, common_links(gid, chs, c, link_rule=W.link_rule))
    return rows


EXCEPTIONS = ("successor", "cut_off", "made_by_cut")


def exception_rows(gid: int, chains: list[Chain], W: World) -> list[dict]:
    """Every oral-only common link (G) that is not a common link of the full dated bundle, with the reason (D116).
    Both graphs use the catalogue's compiler roles.

      successor    a full common link above him is no longer even a partial one once book copying is left out, so
                   he is now the uppermost
      cut_off      the full common link above him still branches, but reached him only through a book passage
      made_by_cut  he is not a partial common link of the full bundle: the cut made his student the recorder of a
                   link his own book does not have. Only an ambiguous passage (not `same_link`) can do this."""
    out = []
    for rule in ("report", "same_link"):
        dated = [r for r in prepare(gid, chains, W.corpus, W.tl, rule) if r.year is not None]
        if not any(r.passage for r in dated):
            continue                                     # nothing was cut: the two graphs are one
        o = graph(gid, [r.oral for r in dated], W.oral)
        bo = branching(o.B, o.on, o.sub, rule=W.link_rule)
        f = graph(gid, [r.ch for r in dated], W.oral)
        bf = branching(f.B, f.on, f.sub, rule=W.link_rule)
        pred = reverse(f.sub)
        for x in bo.common_links:
            if x in bf.common_links:
                continue
            up = reach(pred, x) - {x}
            lost = any(a in up and a not in bo.qualified for a in bf.common_links)
            reason = "made_by_cut" if x not in bf.qualified else "successor" if lost else "cut_off"
            out.append({"group_id": gid, "rule": rule, "node": x, "reason": reason})
    return out


def joins(base: dict, gid: int, recs: list[Rec], W: World) -> list[dict]:
    dated = sorted((r for r in recs if r.year is not None), key=lambda r: (r.year, r.ch.sanad_id))
    if not dated:
        return []
    years = sorted({r.year for r in dated})
    first = years[0]
    earliest = [graded(r.segment, r.ch, W.corpus) for r in dated if r.year == first and r.info.connected]
    rows = []
    for y in years[1:]:
        now = [r for r in dated if r.year == y]
        if not any(r.info.connected for r in now):
            e = None
        else:
            e = earlier_bundle(gid, [r for r in dated if r.year < y], W.corpus, W.oral, W.link_rule)
        for r in now:
            c = classify(r, e, base["unit"]) if e is not None else {"cls": "u", "cls_departure": "u", "join": None, "new": [],
                                                      "detour": False}
            g = graded(c["new"], r.ch, W.corpus)
            named = [(rid, lv) for rid, v, lv, _ in g if kind_of(v) == "narrator"]
            dead = [(rid, lv) for rid, lv in named if 0 <= int(W.corpus.narrators.death[rid]) <= first]
            late = [lv for rid, lv in named if W.first_seen[rid] >= y]
            dead_late = [lv for rid, lv in dead if W.first_seen[rid] >= y]
            rows.append({
                **base, "sanad_id": r.ch.sanad_id, "book_id": r.ch.book_id, "year": y, "first_year": first,
                "cls": c["cls"], "cls_departure": c["cls_departure"], "join": c["join"], "detour": c["detour"],
                "has_passage": r.passage is not None, "new_companion": c["cls"] in ("d", "e"), "n_new": len(g),
                "new_weakest": weakest([lv for *_, lv, _ in g]),
                "chain_distrusted": (lambda w: distrusted(w) if w is not None else None)(
                    weakest([lv for *_, lv, _ in graded(r.segment, r.ch, W.corpus)])),
                "n_named": len(named), "n_late": len(late), "n_dead": len(dead), "n_dead_late": len(dead_late),
                "n_dead_late_distrusted": sum(map(distrusted, dead_late)),
                **same_generations(g, earliest), **segment_words(r, c["new"]),
            })
    return rows


def unit_row(base: dict, gid: int, recs: list[Rec], W: World, source: str | None, full: bool) -> dict:
    """κ by cutoff on the full bundle (its last value is the record's κ when nothing is undated)."""
    dated = [r for r in recs if r.year is not None]
    row = {**base, "n_chains": len(recs), "n_dated": len(dated),
           "n_connected": sum(1 for r in dated if r.info.connected),
           "n_passage": sum(1 for r in dated if r.passage is not None),
           "earliest": min((r.year for r in dated), default=None),
           "earliest_connected": min((r.year for r in dated if r.info.connected), default=None),
           "n_years": len({r.year for r in dated})}
    if dated:
        e = min(dated, key=lambda r: (r.year, r.ch.book_id))
        row["earliest_book"] = e.ch.book_id
    prev, vals = -1, None
    for t in [*cutoffs(), None]:
        sel = [r.ch for r in dated if t is None or r.year <= t]
        if len(sel) != prev:
            prev, vals = len(sel), kappas(gid, sel, W.corpus, source, W.trust)
            comp = len({r.ch.rawis[-1] for r in dated if (t is None or r.year <= t) and r.info.connected})
            low = (kappa_lower(gid, sel, W.corpus, source) if full and sel else
                   {k: 0 for k in W.corpus.scale.thresholds} if full else None)
        tag = "all" if t is None else str(t)
        for th, (cut, op) in vals.items():
            row[f"k_{th}_{tag}"], row[f"o_{th}_{tag}"] = cut, op
            if low is not None:
                row[f"l_{th}_{tag}"] = low[th]
        row[f"companions_{tag}"] = comp
        row[f"chains_{tag}"] = len(sel)
    return row


def step_rows(base: dict, gid: int, recs: list[Rec], W: World) -> list[dict]:
    """The oral common links of the books dated by each cutoff, and of all dated books, at each threshold."""
    dated = [r for r in recs if r.year is not None]
    rows, prev, vals = [], -1, {}
    for t in [*cutoffs(), None]:
        sel = [r.oral for r in dated if t is None or r.year <= t]
        if len(sel) != prev:
            prev = len(sel)
            vals = {th: W.links(gid, sel, o) for th, o in W.corpus.scale.thresholds.items()}
        for th, cls in vals.items():
            rows.append({**base, "cutoff": t or 9999, "threshold": th, "n": len(sel), "links": sorted(cls)})
    return rows


def draw_rows(base: dict, gid: int, recs: list[Rec], W: World, source: str | None) -> list[dict]:
    cfg = T.cfg()["rarefaction"]
    routes = distinct_routes(recs, W.tl)
    if len(routes) < int(cfg["min_chains"]):
        return []
    th = W.corpus.scale.thresholds

    def measure(rs: list[Route]) -> dict:
        chs = [r.chain for r in rs]
        out = {"k": kappas(gid, chs, W.oral, source, W.trust),
               "cl": {t: frozenset(W.links(gid, chs, o)) for t, o in th.items()},
               "comp": len({c.rawis[-1] for c in chs})}
        return out

    whole = measure(routes)
    rows = []
    for t in cfg["cutoffs"]:
        early = [r for r in routes if r.year <= int(t)]
        m = len(early)
        if not 0 < m < len(routes):
            continue
        E = measure(early)
        rng = np.random.default_rng([int(cfg["seed"]), gid, base["companion"] + 1, int(t)])
        picks = [draw(routes, m, rng) for _ in range(int(cfg["draws"]))]
        D = [measure(p) for p in picks]
        H = horizon_of(early, W.oral)
        hk = (lambda rs: horizon_kappas(gid, rs, W.oral, H, source, W.trust)) if H is not None else None
        he = hk(early) if hk else None
        hd = [hk(p) for p in picks] if hk else None
        row = {**base, "cutoff": int(t), "n_early": m, "n_routes": len(routes),
               "n_books_early": len({r.book_id for r in early}), "n_books": len({r.book_id for r in routes}),
               "comp_early": E["comp"], "comp_draws": float(np.mean([d["comp"] for d in D])), "horizon": H,
               "length_early": float(np.mean([len(r.chain.rawis) for r in early])),
               "length_draws": float(np.mean([np.mean([len(r.chain.rawis) for r in p]) for p in picks]))}
        for name in th:
            row[f"k_early_{name}"] = E["k"][name][0]
            row[f"o_early_{name}"] = E["k"][name][1]
            row[f"k_draws_{name}"] = float(np.mean([d["k"][name][0] for d in D]))
            row[f"o_draws_{name}"] = float(np.mean([d["k"][name][1] for d in D]))
            row[f"h_early_{name}"] = he[name] if he else None
            row[f"h_draws_{name}"] = float(np.mean([x[name] for x in hd])) if hd else None
            row[f"moved_early_{name}"] = (E["cl"][name] != whole["cl"][name]) if E["cl"][name] else None
            valid = [d["cl"][name] != whole["cl"][name] for d in D if d["cl"][name]]
            row[f"moved_draws_{name}"] = float(np.mean(valid)) if valid else None
            row[f"draws_with_link_{name}"] = len(valid)
            row[f"moved_draws_any_{name}"] = float(np.mean([d["cl"][name] != whole["cl"][name] for d in D]))
        rows.append(row)
    return rows


def gain_rows(base: dict, gid: int, recs: list[Rec], cls_of: dict[int, str], W: World, source: str | None) -> list[dict]:
    """P6: κ of the earliest chains, of all, with each class's chains added alone, and with each left out."""
    dated = [r for r in recs if r.year is not None]
    if len({r.year for r in dated}) < 2:
        return []
    first = min(r.year for r in dated)
    early = [r.ch for r in dated if r.year == first]
    by: dict[str, list[Chain]] = defaultdict(list)
    for r in dated:
        if r.year > first:
            by[cls_of[r.ch.sanad_id]].append(r.ch)
    k0 = kappas(gid, early, W.corpus, source, W.trust)
    k1 = kappas(gid, [r.ch for r in dated], W.corpus, source, W.trust)
    grows = any(k1[t][i] > k0[t][i] for t in k0 for i in (0, 1))
    rows = []
    for c in CLASSES:
        if c not in by:
            continue
        if grows:
            add = kappas(gid, early + by[c], W.corpus, source, W.trust)
            drop = {id(x) for x in by[c]}
            out = kappas(gid, [r.ch for r in dated if id(r.ch) not in drop], W.corpus, source, W.trust)
        for t in k0:
            for i, name in ((0, "cut"), (1, "open")):
                a, z = k0[t][i], k1[t][i]
                rows.append({**base, "cls": c, "threshold": t, "kappa": name, "n": len(by[c]), "early": a, "full": z,
                             "gain": (add[t][i] - a) if grows else 0, "loss": (z - out[t][i]) if grows else 0})
    return rows


def route_rows(base: dict, gid: int, recs: list[Rec], W: World, k: int | None = None) -> list[dict]:
    """Each distinct oral route of a unit with a common link: through, dive or independent (P10)."""
    dated = [r for r in recs if r.year is not None]
    if not dated:
        return []
    g = graph(gid, [r.oral for r in dated], W.oral)
    br = branching(g.B, g.on, g.sub, link_k=k, rule=None if k is not None else W.link_rule)
    links = set(br.common_links)
    if not links:
        return []
    pred = reverse(g.sub)
    above: set[str] = set()
    for v in links:
        above |= reach(pred, v)
    above -= links | {PROPHET}
    by_sid = {r.ch.sanad_id: r for r in dated}
    rows = []
    for rt in distinct_routes(dated, W.tl):
        r = by_sid[rt.sanad_id]
        seg = r.segment
        nodes = [v for _, v in seg]
        if links & set(nodes):
            kind, single, shared_at = "through", None, None
        else:
            hit = [i for i, v in enumerate(nodes) if v in above]
            if hit:
                kind, shared_at = "dive", nodes[hit[-1]]
                # his own book's compiler (a book point) ends the strand; it is not one of its narrators
                below = nodes[hit[-1] + 1:-1] if r.passage is not None else nodes[hit[-1] + 1:]
                single = all(v in br.single_strand for v in below)
            else:
                kind, single, shared_at = "independent", None, None
        w = [lv for *_, lv, _ in graded(seg, r.ch, W.corpus)]
        rows.append({**base, "sanad_id": rt.sanad_id, "book_id": rt.book_id, "year": rt.year, "kind": kind,
                     "single_strand": single, "shared_at": shared_at, "weakest": weakest(w),
                     "distrusted": distrusted(weakest(w)) if w else None, "n": len(w), "bad": sum(map(distrusted, w))})
    return rows


def solitude(gid: int, recs: list[Rec], W: World) -> list[dict]:
    """Teacher -> student links of the oral graph in the narrator role, and whether he is the only student (P11)."""
    dated = [r.oral for r in recs if r.year is not None]
    if not dated:
        return []
    g = graph(gid, dated, W.oral)
    rows = []
    for u in g.on:
        if g.B.kind.get(u) != "narrator":
            continue
        outs = g.sub.get(u, set())
        for v in outs:
            if g.B.kind.get(v) == "narrator" and u in g.B.nr_in.get(v, ()):
                rows.append({"group_id": gid, "teacher": g.B.rawi[u], "student": g.B.rawi[v], "only": len(outs) == 1})
    return rows


def tabarani_rows(gid: int, recs: list[Rec], W: World) -> list[dict]:
    want = W.breaking.get(gid)
    if not want:
        return []
    by = {r.ch.sanad_id: r for r in recs}
    early = [r for r in recs if r.year is not None and r.year <= 360]
    e = earlier_bundle(gid, early, W.corpus, W.oral, W.link_rule) if early else None
    rows = []
    for claim, sid in want:
        r = by.get(sid)
        row = {"group_id": gid, "claim_id": claim, "sanad_id": sid}
        if r is None:
            rows.append({**row, "cls": "not_in_group"})
        elif r.year is None or r.year <= 360 or e is None:
            rows.append({**row, "cls": "not_later", "year": r.year})
        else:
            c = classify(r, e)
            g = graded(c["new"], r.ch, W.corpus)
            w = weakest([lv for *_, lv, _ in g])
            rows.append({**row, "cls": c["cls"], "year": r.year, "book_id": r.ch.book_id, "join": c["join"],
                         "n_new": len(g), "new_distrusted": bool(w is not None and distrusted(w))})
    return rows


def chain_row(gid: int, r: Rec) -> dict:
    """The dated chain and its book point."""
    return {
        "group_id": gid, "sanad_id": r.ch.sanad_id, "book_id": r.ch.book_id, "first_written": r.year,
        "written_basis": r.basis if r.year is not None else "undated",
        "undated_reason": None if r.year is not None else r.basis, "connected": r.info.connected,
        "passage_pos": r.passage.pos if r.passage else None, "passage_rawi": r.passage.rawi if r.passage else None,
        "passage_book": r.passage.book_id if r.passage else None,
        "passage_same_link": r.passage.same_link if r.passage else None,
        "compiler_at_pos0": r.info.compiler_at_pos0, "transmitter_at_pos0": r.info.transmitter_at_pos0}


def analyse_group(gid: int, chains: list[Chain], W: World, robust: bool = True) -> dict[str, list[dict]]:
    """Every table's rows for one group. `robust` adds the common-link and κ_lower variants (the default run)."""
    out: dict[str, list[dict]] = defaultdict(list)
    if W.books is not None:
        chains = [c for c in chains if c.book_id in W.books]
        if not chains:
            return out
    if W.drop_incompatible:
        chains = [c for c in chains if not incompatible(c, W.corpus, W.rule)]
        if not chains:
            return out
    recs = prepare(gid, chains, W.corpus, W.tl, W.passage)
    out["chains"] = [chain_row(gid, r) for r in recs]
    for unit, comp, sub in units(gid, recs, W.corpus):
        base = {"unit": unit, "group_id": gid, "companion": comp}
        source = None if unit == "G" else f"r{comp}"
        chs = [r.ch for r in sub]
        out["units"].append(unit_row(base, gid, sub, W, source, robust and unit == "G"))
        out["links"] += link_rows(base, gid, sub, chs, W, full=robust)
        out["steps"] += step_rows(base, gid, sub, W)
        j = joins(base, gid, sub, W)
        out["joins"] += j
        out["gains"] += gain_rows(base, gid, sub, {x["sanad_id"]: x["cls"] for x in j}, W, source)
        out["draws"] += draw_rows(base, gid, sub, W, source)
        out["routes"] += route_rows(base, gid, sub, W)
    if robust:
        out["exceptions"] += exception_rows(gid, chains, W)
    out["solitude"] += solitude(gid, recs, W)
    out["tabarani"] += tabarani_rows(gid, recs, W)
    return out


# ---------------------------------------------------------------- the run

_W: World | None = None
_ROBUST = True


def first_seen_of(by_group: dict[int, list[Chain]], tl: T.Timeline, n: int) -> np.ndarray:
    """rawi id -> the first year any dated chain of the corpus names him (0 = never)."""
    seen = np.zeros(n, dtype=np.int32)
    for chains in by_group.values():
        for ch in chains:
            y = tl.first_written(ch)[0]
            if y is None:
                continue
            for r in ch.rawis:
                if seen[r] == 0 or y < seen[r]:
                    seen[r] = y
    return seen


def breaking_chains() -> dict[int, list[tuple[int, int]]]:
    """al-Tabarani's claims that only later books break (PR 7): group -> [(claim, sanad)]. At most 12 chains
    per claim are listed; `n_breaking` has the full count."""
    p = paths.OUT_DIR / "critics" / "tafarrud.parquet"
    if not p.exists():
        return {}
    t = pd.read_parquet(p, columns=["claim_id", "group_id", "critic_of_claim", "status", "break_kind", "breaking"])
    t = t[(t["critic_of_claim"] == "al-Tabarani") & (t["status"] == "fails") & (t["break_kind"] == "later_book_only")]
    out: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for r in t.itertuples(index=False):
        for b in json.loads(r.breaking or "[]"):
            out[int(r.group_id)].append((int(r.claim_id), int(b["sanad_id"])))
    return dict(out)


def common_link_variants() -> dict[str, dict]:
    """The whole-run variants that change the common-link rule or the books (config/common_link.yaml, D268)."""
    return config.load("common_link")["network_variants"]


def variants() -> dict[str, dict]:
    """Every whole-run variant: the registered ones (config/structure.yaml, D110) and the common-link ones."""
    return {**T.cfg()["variants"], **common_link_variants()}


def book_set(name: str | None) -> frozenset[int] | None:
    """The books of a named set (config/common_link.yaml, `book_sets`); None means every book."""
    return None if name is None else frozenset(config.load("common_link")["book_sets"][name])


def settings(variant: str | None) -> dict:
    """The default run's settings, or a variant's."""
    c = T.cfg()
    s = {"passage": c["passage"], "trust": c["trust"], "drop_incompatible": c["drop_incompatible"],
         "dating": c["dating"], "rule": config.load("common_link")["common_link_rule"], "books": None}
    if variant is not None:
        over = variants()[variant]
        unknown = set(over) - set(s)
        if unknown:
            raise ValueError(f"network.variants.{variant}: unknown setting {sorted(unknown)}")
        s.update(over)
    return s


def world(con=None, by_group: dict[int, list[Chain]] | None = None, first_seen: np.ndarray | None = None,
          variant: str | None = None) -> World:
    con = con or data.views()
    s = settings(variant)
    corpus = load.corpus(con)
    tl = T.Timeline.build(corpus, con, s["dating"])
    if first_seen is None:
        by_group = by_group if by_group is not None else load.chains_by_group(con)
        first_seen = first_seen_of(by_group, tl, len(corpus.narrators.death))
    return World(corpus, T.oral_corpus(corpus, tl), tl, first_seen, breaking_chains(), passage=s["passage"],
                 trust=s["trust"], drop_incompatible=bool(s["drop_incompatible"]), rule=ContinuityRule.load(),
                 link_rule=s["rule"], books=book_set(s["books"]))


def _init(first_seen_path: str, variant: str | None) -> None:
    global _W, _ROBUST
    _W, _ROBUST = world(first_seen=np.load(first_seen_path), variant=variant), variant is None


def _work(batch: list[tuple[int, list[Chain]]]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for gid, chains in batch:
        for k, rows in analyse_group(gid, chains, _W, _ROBUST).items():
            out[k] += rows
    return dict(out)


def _batches(items, size: int):
    cur, n = [], 0
    for it in items:
        cur.append(it)
        n += len(it[1]) + 5
        if n >= size:
            yield cur
            cur, n = [], 0
    if cur:
        yield cur


TABLES = ("chains", "units", "links", "steps", "joins", "gains", "draws", "routes", "solitude", "tabarani",
          "exceptions")
SORT = {"chains": ["sanad_id"], "joins": KEY + ["sanad_id"], "routes": KEY + ["sanad_id"],
        "links": KEY + ["variant", "node"], "steps": KEY + ["cutoff", "threshold"],
        "gains": KEY + ["cls", "threshold", "kappa"], "draws": KEY + ["cutoff"], "units": KEY,
        "solitude": ["group_id", "teacher", "student"], "tabarani": ["claim_id", "sanad_id"],
        "exceptions": ["rule", "group_id", "node"]}


def run(group_ids: list[int] | None = None, workers: int | None = None, variant: str | None = None,
        dest=None, quiet: bool = False) -> dict[str, pd.DataFrame]:
    """Every table for `group_ids` (all by default) -> `dest` (out/network, or out/network/variants/<variant>)."""
    t0 = time.time()
    dest = dest or (out_dir() if variant is None else out_dir() / "variants" / variant)
    dest.mkdir(parents=True, exist_ok=True)
    con = data.views()
    by_group = load.chains_by_group(con)
    corpus = load.corpus(con)
    tl = T.Timeline.build(corpus, con, settings(variant)["dating"])
    seen_path = dest / ".first_seen.npy"
    np.save(seen_path, first_seen_of(by_group, tl, len(corpus.narrators.death)))
    want = None if group_ids is None else set(group_ids)
    items = [(g, c) for g, c in by_group.items() if want is None or g in want]
    items.sort(key=lambda it: (-len(it[1]), it[0]))            # the largest groups first, so the pool ends evenly
    out: dict[str, list[dict]] = defaultdict(list)
    workers = workers or max(1, (os.cpu_count() or 2) - 2)
    batches = list(_batches(items, 400))
    args = (str(seen_path), variant)
    if workers == 1:
        _init(*args)
        results, pool = map(_work, batches), None
    else:
        pool = ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=args)
        results = pool.map(_work, batches)
    last = time.time()
    for i, res in enumerate(results, 1):
        for k, rows in res.items():
            out[k] += rows
        if not quiet and time.time() - last > 20:
            last = time.time()
            print(f"  batch {i:,}/{len(batches):,}  {time.time() - t0:6.1f}s", file=sys.stderr)
    if pool is not None:
        pool.shutdown()
    seen_path.unlink(missing_ok=True)
    frames = {}
    for name in TABLES:
        df = pd.DataFrame(out[name])
        if len(df):
            df = df.sort_values(SORT[name], kind="stable").reset_index(drop=True)
        df.to_parquet(dest / f"{name}.parquet", index=False)
        frames[name] = df
    if not quiet:
        print(f"  network ({variant or 'default'}): {len(items):,} groups in {time.time() - t0:.0f}s", file=sys.stderr)
    return frames


# ---------------------------------------------------------------- the per-report columns

def record_columns() -> list[str]:
    cols = ["network_version", "earliest_attestation", "earliest_book_id", "n_dated_chains"]
    for t in load_thresholds():
        cols += [f"kappa_{t}_by_{c}" for c in cutoffs()] + [f"kappa_{t}_dated"]
    return cols + [f"n_join_{c}" for c in CLASSES]


def load_thresholds() -> list[str]:
    return list(config.load("grades")["thresholds"])


def add_record_columns(frames: dict[str, pd.DataFrame] | None = None) -> None:
    """Add the per-report (unit G) columns to out/records.parquet, replacing earlier ones. Reports without
    chains get nulls. Every other column is written back as it was read."""
    d = out_dir()
    u = frames["units"] if frames else pd.read_parquet(d / "units.parquet")
    j = frames["joins"] if frames else pd.read_parquet(d / "joins.parquet")
    u = u[u["unit"] == "G"].set_index("group_id")
    counts = (j[j["unit"] == "G"].groupby(["group_id", "cls"]).size().unstack(fill_value=0)
              if len(j) else pd.DataFrame())
    rec = pq.read_table(paths.records_path())
    new = set(record_columns())
    rec = rec.select([c for c in rec.column_names if c not in new])
    gids = rec.column("group_id").to_pylist()
    version = int(T.cfg()["version"])

    def col(name: str, get) -> pa.Array:
        return pa.array([get(g) for g in gids], type=pa.int64())

    def val(g: int, c: str):
        if g not in u.index:
            return None
        v = u.at[g, c]
        return None if pd.isna(v) else int(v)

    add = {"network_version": [version] * len(gids)}
    add["earliest_attestation"] = [val(g, "earliest") for g in gids]
    add["earliest_book_id"] = [val(g, "earliest_book") for g in gids]
    add["n_dated_chains"] = [val(g, "n_dated") for g in gids]
    for t in load_thresholds():
        for c in cutoffs():
            add[f"kappa_{t}_by_{c}"] = [val(g, f"k_{t}_{c}") for g in gids]
        add[f"kappa_{t}_dated"] = [val(g, f"k_{t}_all") for g in gids]
    for c in CLASSES:
        add[f"n_join_{c}"] = [None if g not in u.index else
                              int(counts.at[g, c]) if c in counts.columns and g in counts.index else 0 for g in gids]
    for name in record_columns():
        rec = rec.append_column(name, pa.array(add[name], type=pa.int64()))
    tmp = paths.records_path().with_suffix(".parquet.tmp")
    pq.write_table(rec, tmp, compression="zstd")
    tmp.replace(paths.records_path())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--groups", type=int, nargs="*")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--variant", choices=[*variants(), "all", "common_link"],
                    help="run a variant instead of the default: one by name, `all` the registered ones, or "
                         "`common_link` the ones that change the common-link rule or the books")
    a = ap.parse_args()
    if a.variant is not None:
        for v in {"all": T.cfg()["variants"], "common_link": common_link_variants()}.get(a.variant, [a.variant]):
            run(a.groups, a.workers, v)
        return
    T.write()
    frames = run(a.groups, a.workers)
    if a.groups is None:
        add_record_columns(frames)
    print({k: len(v) for k, v in frames.items()})


if __name__ == "__main__":
    main()
