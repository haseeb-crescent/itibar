"""Structural analysis of one bundle: layers, width profile, kappa at grade
thresholds (and kappa_lower, the minimum of kappa over three stated identity and
continuity hypotheses), cut vertices, single strands, partial common links,
common links, bypass paths, terminus and per-edge continuity. Every quantity is
defined in docs/METHODS.md."""

from __future__ import annotations

import json
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field

import networkx as nx

from itibar import config
from itibar.bundle import PROPHET, SINK, Bundle, ChainInfo
from itibar.flow import vertex_connectivity
from itibar.load import Corpus

NARRATOR_KINDS = ("narrator", "mubham", "ucomp")
COMPANION_ORDINAL = 12      # Taqrib level 1: an unnamed companion (u<group_id>) is a companion


# ---------------------------------------------------------------- helpers

def ordinal_of(B: Bundle, corpus: Corpus, node: str) -> int:
    k = B.kind[node]
    if k == "mubham":
        return 0
    if k == "ucomp":
        return COMPANION_ORDINAL
    if k == "narrator":
        return int(corpus.narrators.ordinal[B.rawi[node]])
    return 99


def per_edge_roles() -> bool:
    """structure.compiler_terminal: edge (PR 5) or node (PR 4)."""
    return config.load("structure")["structure"].get("compiler_terminal", "edge") == "edge"


def role_edge_ok(B: Bundle, u: str, v: str, per_edge: bool | None = None) -> bool:
    """May a narrator in a book role who fails a threshold keep the edge u -> v? Per
    edge (PR 5): only his edges into the book (his own compiler node, or the book's
    transmitter). PR 4: any edge into a compiler node."""
    per_edge = per_edge_roles() if per_edge is None else per_edge
    if per_edge:
        return (u, v) in B.role_edges
    return B.kind.get(v) == "compiler"


THRESHOLD_RULES = ("attested", "node")


def threshold_rule() -> str:
    """structure.threshold_rule (D123): `attested` (structure version 6: a threshold keeps the chains in which
    every narrator passes) or `node` (version 5 and earlier, and the network's committed definitions: it removes
    the narrators who fail from the merged graph and keeps every edge between the rest)."""
    rule = config.load("structure")["structure"].get("threshold_rule", "attested")
    if rule not in THRESHOLD_RULES:
        raise ValueError(f"structure.threshold_rule: {rule!r} is not one of {THRESHOLD_RULES}")
    return rule


def narrators_pass(rawis, roles, top_unnamed: str | None, corpus: Corpus, min_ordinal: int) -> bool:
    """Does every narrator of one chain pass the threshold? The one test of a chain against a threshold (D123),
    used by structure's thresholds and by the network's `attested` variant (`network.chain_passes`). A book
    role (`roles`: its positions) is exempt, a break marker fails, an unnamed person fails unless he is the
    accepted unnamed companion at the top (level 1), and anyone else is compared by his level."""
    if min_ordinal <= 0:
        return True
    from itibar import unnamed
    nar = corpus.narrators
    for p, rid in enumerate(rawis):
        if p in roles:
            continue
        if nar.is_gap(rid):
            return False
        if nar.is_mubham(rid):
            if not (p == len(rawis) - 1 and top_unnamed in unnamed.accepted_classes()):
                return False
        elif int(nar.ordinal[rid]) < min_ordinal:
            return False
    return True


def exempt_positions(B: Bundle, ch: ChainInfo, per_edge: bool | None = None) -> set[int]:
    """Positions of one chain in a book role, which no threshold tests: per edge (PR 5) its book roles; under
    PR 4's node-terminal roles, position 0 when a role node stands there (his edge into a compiler)."""
    per_edge = per_edge_roles() if per_edge is None else per_edge
    if per_edge:
        return set(ch.role_positions)
    return {0} if ch.nodes and ch.nodes[0] in B.role_nodes else set()


def passing_chains(B: Bundle, corpus: Corpus, min_ordinal: int) -> set[int]:
    """Sanad ids of the chains of B in which every narrator passes the threshold (`narrators_pass`)."""
    per_edge = per_edge_roles()
    return {ch.sanad_id for ch in B.chains
            if narrators_pass(ch.rawis, exempt_positions(B, ch, per_edge), ch.top_unnamed, corpus, min_ordinal)}


def attested_edges(B: Bundle, sanads: set[int]) -> dict[tuple[str, str], int]:
    """The edges of B that some chain in `sanads` records, each with the smallest such sanad id (the chain a
    receipt cites). These are exactly the edges a bundle built from those chains alone would have."""
    out: dict[tuple[str, str], int] = {}
    for e, info in B.edges.items():
        ids = [o[0] for o in info.occurrences if o[0] in sanads]
        if ids:
            out[e] = min(ids)
    return out


def threshold_graph(B: Bundle, corpus: Corpus, min_ordinal: int, rule: str | None = None
                    ) -> tuple[dict[str, set[str]], dict[tuple[str, str], int] | None]:
    """The graph at a threshold, plus book -> SINK edges, and (`attested`) the sanad each edge is cited from.

    attested (D123): the merged graph of the chains in which every narrator passes, and of no other chain. A
    narrator who fails takes his whole chain with him: the links below him end at his student, and they could
    join a line only through another chain's route above that student, against their own chain's account.
    node: the narrators passing the threshold and every bundle edge between them (structure version 5; the
    network's committed definitions). `all` (min_ordinal 0) is the bundle itself under either rule: it removes
    only break markers, which are one node per chain occurrence and so carry no route."""
    rule = rule or threshold_rule()
    if rule == "node" or min_ordinal <= 0:
        return node_threshold_succ(B, corpus, min_ordinal), None
    kept = attested_edges(B, passing_chains(B, corpus, min_ordinal))
    # within `all`'s graph, as a bundle of the passing chains alone would be (the network's `attested`): a
    # break marker in a book role leaves its chain passing but carries no route
    succ = {u: {v for v in vs if v == SINK or (u, v) in kept} for u, vs in node_threshold_succ(B, corpus, 0).items()}
    return succ, {e: sid for e, sid in kept.items() if e[1] in succ.get(e[0], ())}


def threshold_succ(B: Bundle, corpus: Corpus, min_ordinal: int, rule: str | None = None) -> dict[str, set[str]]:
    """The graph at a threshold (`threshold_graph`), plus book -> SINK edges."""
    return threshold_graph(B, corpus, min_ordinal, rule)[0]


def node_threshold_succ(B: Bundle, corpus: Corpus, min_ordinal: int) -> dict[str, set[str]]:
    """The node rule: nodes passing the threshold, every edge between them, plus book -> SINK edges."""
    exempt = B.exempt
    per_edge = per_edge_roles()

    def keep(v: str) -> bool:
        k = B.kind[v]
        if k == "gap":
            return False
        if k in ("prophet", "book", "compiler") or v in exempt:
            return True
        return ordinal_of(B, corpus, v) >= min_ordinal

    ok = {v for v in B.kind if keep(v)}
    # A compiler (or book transmitter) who fails the threshold keeps only his book role:
    # his edges into the book. His links as a teacher in other chains are graded.
    compiler_only = {v for v in B.role_nodes if ordinal_of(B, corpus, v) < min_ordinal}
    succ = {}
    for u, vs in B.succ.items():
        if u not in ok:
            continue
        if u in compiler_only:
            succ[u] = {v for v in vs if v in ok and role_edge_ok(B, u, v, per_edge)}
        else:
            succ[u] = {v for v in vs if v in ok}
    for v in ok:
        if B.kind[v] == "book":
            succ.setdefault(v, set()).add(SINK)
    return succ


def reach(succ: dict[str, set[str]], start: str) -> set[str]:
    seen = {start}
    dq = deque([start])
    while dq:
        u = dq.popleft()
        for v in succ.get(u, ()):
            if v not in seen:
                seen.add(v)
                dq.append(v)
    return seen


def reverse(succ: dict[str, set[str]]) -> dict[str, set[str]]:
    pred: dict[str, set[str]] = defaultdict(set)
    for u, vs in succ.items():
        for v in vs:
            pred[v].add(u)
    return pred


def on_path_subgraph(succ: dict[str, set[str]]) -> tuple[set[str], dict[str, set[str]]]:
    fwd = reach(succ, PROPHET)
    bwd = reach(reverse(succ), SINK)
    on = fwd & bwd
    sub = {u: {v for v in vs if v in on} for u, vs in succ.items() if u in on}
    return on, sub


def uncuttable(B: Bundle) -> set[str]:
    return {PROPHET, SINK} | {n for n, k in B.kind.items() if k == "book"}


def lower_succ(B: Bundle, corpus: Corpus, min_ordinal: int, merge: bool = True,
               drop_edges: set[tuple[str, str]] | frozenset = frozenset(), rule: str | None = None
               ) -> tuple[dict[str, set[str]], set[str]]:
    """One hypothesis graph for kappa_lower. Stubs are always dropped.

      merge=True     each same-(name, nickname) cluster merged into one node (min
                     ordinal of its members), unnamed persons merged per student
      merge=False    identities as resolved by the source
      drop_edges     bundle edges removed (the nocompat hypothesis: every link
                     the continuity rule marks incompatible), with merge=False

    Under `attested` (D123, every threshold but `all`) each hypothesis keeps the chains in which nobody fails
    by its own account (a stub fails; merged, a narrator fails when his cluster does), and the nocompat
    hypothesis then removes its links from them. A link that fails the continuity rule never drops a chain:
    that test rests on uncertain years and on resolved names, so it stays a hypothesis.

    Merging is not monotone: it can splice a dead-end half-route of one person
    onto a half-route of another and so *create* a route. Dropping edges is
    monotone (never raises kappa). kappa_lower is the minimum over the three
    graphs; it is a lower bound under those hypotheses, not a guarantee."""
    rule = rule or threshold_rule()
    nar = corpus.narrators

    def m(v: str) -> str | None:
        k = B.kind[v]
        if k == "narrator":
            rid = B.rawi[v]
            if nar.is_stub[rid]:
                return None
            h = int(nar.homonym[rid])
            return f"h{h}" if (merge and h >= 0) else v
        if k == "mubham":
            return v.split("|", 1)[0] + "|*" if merge else v
        if k == "gap":
            return None
        return v

    members: dict[str, list[str]] = defaultdict(list)
    for v in B.kind:
        mv = m(v)
        if mv is not None:
            members[mv].append(v)
    keep, compiler_only = set(), set()
    roles = B.role_nodes
    per_edge = per_edge_roles()
    for mv, vs in members.items():
        kinds = {B.kind[v] for v in vs}
        passes = all(ordinal_of(B, corpus, v) >= min_ordinal for v in vs
                     if B.kind[v] in NARRATOR_KINDS)
        if kinds & {"prophet", "book", "compiler"} or passes:
            keep.add(mv)
        elif any(v in roles for v in vs):
            keep.add(mv)
            compiler_only.add(mv)
    succ: dict[str, set[str]] = defaultdict(set)
    if rule == "node" or min_ordinal <= 0:
        for (u, v) in B.edges:
            if (u, v) in drop_edges:
                continue
            mu, mv = m(u), m(v)
            if mu is None or mv is None or mu == mv or mu not in keep or mv not in keep:
                continue
            if mu in compiler_only and not role_edge_ok(B, u, v, per_edge):
                continue
            succ[mu].add(mv)
    else:
        def fails(v: str, in_role: bool) -> bool:
            mv = m(v)
            return mv is None or mv not in keep or (mv in compiler_only and not in_role)

        ok = set()
        for ch in B.chains:
            ex = exempt_positions(B, ch, per_edge)
            if not any(fails(v, p in ex) for p, v in enumerate(ch.nodes)):
                ok.add(ch.sanad_id)
        for (u, v) in attested_edges(B, ok):
            if (u, v) in drop_edges:
                continue
            mu, mv = m(u), m(v)
            if mu != mv:
                succ[mu].add(mv)
    for mv in keep:
        if B.kind.get(members[mv][0]) == "book":
            succ[mv].add(SINK)
    unc = {PROPHET, SINK} | {mv for mv in keep if B.kind.get(members[mv][0]) == "book"}
    return dict(succ), unc


def condensation_order(succ: dict[str, set[str]], nodes: set[str]):
    """SCC condensation with a deterministic topological order (independent of
    set iteration order, hence of the process's string-hash seed)."""
    G = nx.DiGraph()
    G.add_nodes_from(sorted(nodes))
    for u in sorted(succ):
        if u not in nodes:
            continue
        for v in sorted(succ[u]):
            if v in nodes:
                G.add_edge(u, v)
    C = nx.condensation(G)
    first = {c: min(C.nodes[c]["members"]) for c in C}
    order = list(nx.lexicographical_topological_sort(C, key=lambda c: first[c]))
    member = C.graph["mapping"]
    return G, C, order, member


def count_paths(succ: dict[str, set[str]], nodes: set[str], avoid: set[str], cap: int) -> tuple[int, bool, bool]:
    """Number of PROPHET->SINK paths avoiding `avoid`. Returns (count, capped,
    approx) where approx means back edges were dropped to make the graph acyclic."""
    keepn = {v for v in nodes if v not in avoid or v in (PROPHET, SINK)}
    sub = {u: sorted(v for v in succ.get(u, ()) if v in keepn) for u in keepn}
    # iterative DFS from PROPHET; drop back edges
    color: dict[str, int] = {}
    order: list[str] = []
    approx = False
    if PROPHET not in keepn:
        return 0, False, False
    stack = [(PROPHET, iter(sub.get(PROPHET, ())))]
    color[PROPHET] = 1
    dropped: set[tuple[str, str]] = set()
    while stack:
        u, it = stack[-1]
        nxt = next(it, None)
        if nxt is None:
            color[u] = 2
            order.append(u)
            stack.pop()
            continue
        c = color.get(nxt, 0)
        if c == 0:
            color[nxt] = 1
            stack.append((nxt, iter(sub.get(nxt, ()))))
        elif c == 1:
            dropped.add((u, nxt))
            approx = True
    cnt: dict[str, int] = {}
    capped = False
    for u in order:                       # reverse topological (post-order)
        if u == SINK:
            cnt[u] = 1
            continue
        s = 0
        for v in sub.get(u, ()):
            if (u, v) in dropped:
                continue
            s += cnt.get(v, 0)
        if s > cap:
            s, capped = cap, True
        cnt[u] = s
    return cnt.get(PROPHET, 0), capped, approx


# ---------------------------------------------------------------- results

@dataclass
class Structure:
    on_path: set[str]
    layer: dict[str, int]
    layer_source: dict[str, str]
    width: dict[int, int]
    width_taqrib: dict[int, int]
    kappa: dict[str, int]
    kappa_lower: dict[str, int]
    kappa_lower_source: dict[str, str]      # unmerged | merged | nocompat (first attaining the minimum)
    kappa_nocompat: dict[str, int]
    kappa_nocompat_years: dict[str, int]    # only links incompatible by the years rule removed
    kappa_lower_splice: dict[str, bool]
    cut_set: dict[str, list[str]]
    routes_all: list[list[str]]
    cut_vertices: list[str]
    cut_vertices_by: dict[str, list[str]]
    single_strand: set[str]
    pcl: dict[int, set[str]]
    common_links: list[str]
    cl_in_cycle: bool
    bypass_paths: int
    bypass_capped: bool
    paths_total: int
    paths_capped: bool
    paths_approx: bool
    bypass_chains: int
    backward_edges: int
    has_cycle: bool
    width_number: dict[int, int] = field(default_factory=dict)   # layers 1..12, narrator roles only
    min_width: int | None = None
    tafarrud_layers: list[int] = field(default_factory=list)
    number_class: str | None = None           # per number_class.basis (kappa: PR 5)
    number_class_width: str | None = None     # the width reading (diagnostic)
    number_class_kappa: str | None = None     # the kappa reading, gharib split by the cut vertex
    gharib_cut_kind: str | None = None        # kappa = 1: companion | narrator | compiler (topmost cut vertex kind)
    narrator_role: set[str] = field(default_factory=set)   # on-path narrators with a narrator-role occurrence
    kappa_unnamed_split: int | None = None    # kappa_all with the unnamed-companion node split per student
    bypass_nodes: set[str] = field(default_factory=set)
    edge_continuity: dict[tuple[str, str], str] = field(default_factory=dict)
    edge_basis: dict[tuple[str, str], str] = field(default_factory=dict)    # years | tabaka | unknown | n/a
    edge_muanan: dict[tuple[str, str], str] = field(default_factory=dict)  # yes | no | unknown_word | n/a
    edge_thresholds: dict[tuple[str, str], int] = field(default_factory=dict)
    routes_by: dict[str, list[list[str]]] = field(default_factory=dict)
    lower_values: dict[str, dict[str, int]] = field(default_factory=dict)
    common_link_branches: dict[str, list[str]] = field(default_factory=dict)
    # Juynboll's common links beside ours (D266), and each one's students who are branching points themselves
    common_links_juynboll: list[str] = field(default_factory=list)
    juynboll_branches: dict[str, list[str]] = field(default_factory=dict)
    # attested (D123): per threshold, each edge of its graph with the smallest passing sanad id recording it
    edge_sanads: dict[str, dict[tuple[str, str], int]] = field(default_factory=dict)
    # kappa at each trust threshold under the node rule of structure version 5 (D123), the audit's "before"
    kappa_rules: dict[str, dict[str, int]] = field(default_factory=dict)


def dominator_cut_vertices(sub: dict[str, set[str]], unc: set[str]) -> tuple[list[str], bool]:
    """Cuttable nodes lying on every PROPHET->SINK path (dominators of SINK),
    ordered from PROPHET down; plus whether the graph has a cycle."""
    G = nx.DiGraph()
    for u, vs in sub.items():
        for v in vs:
            G.add_edge(u, v)
    if PROPHET not in G or SINK not in G:
        return [], False
    has_cycle = not nx.is_directed_acyclic_graph(G)
    idom = nx.immediate_dominators(G, PROPHET)
    v = idom.get(SINK)
    chain = []
    while v is not None and v != PROPHET:
        chain.append(v)
        nv = idom.get(v)
        if nv == v:
            break
        v = nv
    return [x for x in reversed(chain) if x not in unc], has_cycle


def layers(B: Bundle, corpus: Corpus, on_path: set[str]) -> tuple[dict[str, int], dict[str, str], int]:
    cfg = config.load("structure")["layers"]
    missing = set(cfg["missing_tabaka"])
    max_back = int(cfg["max_backward"])
    nar = corpus.narrators
    layer: dict[str, int] = {PROPHET: 0}
    source: dict[str, str] = {PROPHET: "fixed"}
    tab = {}
    for v, k in B.kind.items():
        if k == "narrator":
            t = int(nar.tabaka[B.rawi[v]])
            if t not in missing:
                tab[v] = t
    # a narrator earlier than every one of its resolved teachers by > max_back is unusable here
    for v, t in list(tab.items()):
        teachers = [tab[u] for u in B.pred.get(v, ()) if u in tab]
        if teachers and all(tu - t > max_back for tu in teachers):
            del tab[v]
            source[v] = "fallback_backward"
    # resolve in topological order of the condensation; fallback = 1 + latest teacher
    nodes = set(B.kind) - {SINK}
    G, C, order, member = condensation_order(B.succ, nodes)
    comp_nodes = defaultdict(list)
    for v, c in sorted(member.items()):
        comp_nodes[c].append(v)
    for c in order:
        for v in comp_nodes[c]:
            if v in layer:
                continue
            k = B.kind[v]
            if v in tab:
                layer[v] = tab[v]
                source.setdefault(v, "tabaka")
                continue
            if k == "ucomp":                      # an unnamed companion: the companions' layer
                layer[v] = 1
                source.setdefault(v, "unnamed_companion")
                continue
            ts = [layer[u] for u in B.pred.get(v, ()) if u in layer]
            layer[v] = (max(ts) + 1) if ts else 1
            if k in NARRATOR_KINDS:
                source.setdefault(v, "fallback_missing")
            else:
                source.setdefault(v, k)
    backward = 0
    for (u, v) in B.edges:
        if u in tab and v in tab and tab[v] < tab[u] - max_back:
            backward += 1
    return layer, source, backward


@dataclass(frozen=True)
class ContinuityRule:
    window: frozenset[int]          # accepted tabaka(student) - tabaka(teacher)
    min_hearing_age: int            # death(teacher) - birth(student) must reach this

    @staticmethod
    def load() -> ContinuityRule:
        c = config.load("structure")["continuity"]
        return ContinuityRule(frozenset(int(x) for x in c["tabaka_window"]), int(c["min_hearing_age"]))


def link_continuity(nar, teacher: int, student: int, rule: ContinuityRule | None = None) -> tuple[str, str]:
    """Continuity of one link teacher -> student (rawi ids). Returns (verdict, basis):

      years    both death(teacher) and birth(student) known:
               compatible iff death(teacher) - birth(student) >= min_hearing_age
      tabaka   otherwise, both tabakas known (> 0):
               compatible iff tabaka(student) - tabaka(teacher) in the window
      unknown  otherwise
      n/a      either end is a placeholder (break marker, unnamed person)

    The one definition used for bundle edges, the nocompat graph of kappa_lower
    and the drop_incompatible scope."""
    rule = rule or ContinuityRule.load()
    if nar.placeholder_role.get(teacher) or nar.placeholder_role.get(student):
        return "n/a", "n/a"
    du, bv = int(nar.death[teacher]), int(nar.birth[student])
    if du >= 0 and bv >= 0:
        return ("compatible" if du - bv >= rule.min_hearing_age else "incompatible"), "years"
    tu, tv = int(nar.tabaka[teacher]), int(nar.tabaka[student])
    if tu > 0 and tv > 0:
        return ("compatible" if (tv - tu) in rule.window else "incompatible"), "tabaka"
    return "unknown", "unknown"


def continuity(B: Bundle, corpus: Corpus) -> tuple[dict, dict, dict]:
    """Per edge: continuity verdict, its basis, and the mu'an'an-by-a-mudallis flag."""
    cfg = config.load("structure")["continuity"]
    rule = ContinuityRule.load()
    muanan = set(cfg["muanan_words"])
    nar = corpus.narrators
    cont, basis, mu = {}, {}, {}
    for (u, v), e in B.edges.items():
        if B.kind[u] != "narrator" or B.kind[v] != "narrator":
            cont[(u, v)] = basis[(u, v)] = mu[(u, v)] = "n/a"
            continue
        cont[(u, v)], basis[(u, v)] = link_continuity(nar, B.rawi[u], B.rawi[v], rule)
        rv = B.rawi[v]
        if nar.has_tadlis[rv]:
            words = [o[2] for o in e.occurrences]
            known = [w for w in words if w is not None]
            if any(w in muanan for w in known):
                mu[(u, v)] = "yes"
            elif known:
                mu[(u, v)] = "no"
            else:
                mu[(u, v)] = "unknown_word"
        else:
            mu[(u, v)] = "not_mudallis"
    return cont, basis, mu


def tawatur_n() -> int:
    return int(config.load("structure")["number_class"]["tawatur_n"])


def class_of_count(n: int | None, N: int | None = None) -> str | None:
    """The classical cut points on a count: 1 gharib, 2 aziz, 3..N-1 mashhur,
    >= N mutawatir_count. None for no count (no route)."""
    if not n:
        return None
    N = N or tawatur_n()
    if n == 1:
        return "gharib"
    if n == 2:
        return "aziz"
    return "mashhur" if n < N else "mutawatir_count"


def number_class(min_width: int | None, tafarrud_layers: list[int], N: int | None = None) -> str | None:
    """number_class on the width profile: gharib splits into gharib_mutlaq (the
    tafarrud is at layer 1, the companion) and gharib_nisbi (further down)."""
    c = class_of_count(min_width, N)
    if c == "gharib":
        return "gharib_mutlaq" if 1 in tafarrud_layers else "gharib_nisbi"
    return c


def number_class_kappa(kappa_all: int | None, cut_vertices: list[str], B: Bundle, corpus: Corpus,
                       N: int | None = None) -> tuple[str | None, str | None]:
    """number_class on kappa_all: gharib_mutlaq when a companion is among the cut
    vertices (the tafarrud is at the root, where the companion is), else gharib_nisbi.
    Returns (class, kind of the topmost cut vertex: companion | narrator | compiler)."""
    c = class_of_count(kappa_all, N)
    if c != "gharib":
        return c, None
    nar = corpus.narrators

    def kind(v: str) -> str:
        k = B.kind.get(v)
        if k == "ucomp" or (k == "narrator" and nar.is_companion[B.rawi[v]]):
            return "companion"
        return "narrator" if k in NARRATOR_KINDS else "compiler"

    kinds = [kind(v) for v in cut_vertices]
    return ("gharib_mutlaq" if "companion" in kinds else "gharib_nisbi"), (kinds[0] if kinds else None)


def number_profile(B: Bundle, on: set[str], layer: dict[str, int],
                   narrator_role: set[str] | None = None) -> tuple[dict[int, int], int | None, list[int]]:
    """Width by layer over on-path narrators, Taqrib layers 1..taqrib_max_layer, counting
    a narrator only in a narrator role (`narrator_role`; PR 4: compiler-role nodes
    excluded); min_width over the layers that have any; the layers of width 1."""
    taqrib_max = int(config.load("structure")["layers"]["taqrib_max_layer"])
    exempt = B.exempt
    w: Counter = Counter()
    for v in on:
        if B.kind.get(v) in NARRATOR_KINDS and (v in narrator_role if narrator_role is not None else v not in exempt):
            L = layer.get(v)
            if L is not None and 1 <= L <= taqrib_max:
                w[L] += 1
    prof = dict(sorted(w.items()))
    if not prof:
        return prof, None, []
    return prof, min(prof.values()), [L for L, n in prof.items() if n == 1]


def bypass_nodes(sub: dict[str, set[str]], on: set[str], common_links: list[str], B: Bundle) -> set[str]:
    """Narrators on a PROPHET -> book route that avoids every common link."""
    if not common_links:
        return set()
    avoid = set(common_links)
    s2 = {u: {v for v in vs if v not in avoid} for u, vs in sub.items() if u not in avoid}
    both = reach(s2, PROPHET) & reach(reverse(s2), SINK)
    return {v for v in both if B.kind.get(v) in NARRATOR_KINDS}


def unnamed_split_kappa(B: Bundle, succ: dict[str, set[str]], unc: set[str]) -> int | None:
    """kappa on `succ` with each unnamed-companion node u<group_id> split back into one node
    per student (the PR 1 context rule, D4): the count if every unnamed companion of the
    group were a different man. None when the group has no unnamed companion."""
    us = [v for v, k in B.kind.items() if k == "ucomp"]
    if not us:
        return None
    s2: dict[str, set[str]] = {}
    for u, vs in succ.items():
        if u in us:
            for v in vs:
                s2[f"{u}|{v}"] = {v}
            continue
        out = set()
        for v in vs:
            if v in us:
                out.update(f"{v}|{w}" for w in succ.get(v, ()))
            else:
                out.add(v)
        s2[u] = out
    return vertex_connectivity(s2, PROPHET, SINK, unc).value


LOWER_HYPOTHESES = ("unmerged", "merged", "nocompat")


@dataclass
class Branching:
    """Single strands, partial common links and common links of one on-path graph."""
    narr_on: set[str]
    narrator_role: set[str]
    single_strand: set[str]
    pcl: dict[int, set[str]]              # k -> our partial common links (k qualifying branches), under any rule
    common_links: list[str]
    cl_in_cycle: bool
    qualifying: dict[str, list[str]]      # common link -> its qualifying branches (or students, Juynboll's rule)
    qualified: set[str]                   # every narrator the rule qualifies; the common links are the uppermost
    points: set[str] = field(default_factory=set)   # the rule's partial common links (his: `pupils` students or more)
    rule: str = "itibar"


@dataclass(frozen=True)
class LinkRule:
    """One rule for the common link (config/common_link.yaml). `branches`: ours, k qualifying branches. `students`:
    Juynboll's, at least `students` students who each have at least `pupils` students (D266)."""
    name: str
    kind: str
    students: int = 0
    pupils: int = 0


def link_rule(name: str | None = None) -> LinkRule:
    """The named rule, or the configured one (`common_link_rule`)."""
    cfg = config.load("common_link")
    name = name or cfg["common_link_rule"]
    if name not in cfg["rules"]:
        raise ValueError(f"unknown common-link rule {name!r}; config/common_link.yaml has {sorted(cfg['rules'])}")
    return LinkRule(name, **cfg["rules"][name])


def juynboll_rule() -> str:
    """The setting DECISIONS D266 names as his."""
    return config.load("common_link")["juynboll_rule"]


def same_compiler(B: Bundle) -> dict[str, str]:
    """Synthetic compiler node -> the narrator node of the same man, where one of the bundle's books names him as its
    compiler: so a student who compiled two books, one of them quoting, is counted once."""
    out = {}
    for c in B.chains:
        if c.compiler_pos is not None:
            for comp in B.pred.get(f"b{c.book_id}", ()):
                out[comp] = c.nodes[c.compiler_pos]
    return out


def students(B: Bundle, on: set[str], sub: dict[str, set[str]]) -> dict[str, set[str]]:
    """Narrator -> his students on path (D266): whoever has him as direct teacher in a chain where he is an ordinary
    narrator, named or unnamed, or a compiler who heard from him. His edge into his own book is no student."""
    man = same_compiler(B)
    out = {}
    for v in on:
        if B.kind.get(v) in NARRATOR_KINDS:
            out[v] = {man.get(w, w) for w in B.nr_out.get(v, ())
                      if w in sub.get(v, ()) and (B.kind[w] in NARRATOR_KINDS or B.kind[w] == "compiler")} - {v}
    return out


def uppermost(P: set[str], C, order: list, member: dict[str, int]) -> tuple[list[str], bool]:
    """The nodes of `P` that no other node of `P` can reach, and whether a cycle holds two of them (both kept).
    `C`, `order`, `member`: condensation_order's condensation of the narrators on path."""
    held = Counter(member[v] for v in P)
    above: dict[int, bool] = {}
    for c in order:
        above[c] = any(held[d] or above[d] for d in C.predecessors(c))
    top = [v for v in P if not above[member[v]]]
    return top, any(held[member[v]] > 1 for v in top)


def branching(B: Bundle, on: set[str], sub: dict[str, set[str]], layer: dict[str, int] | None = None,
              link_k: int | None = None, rule: str | None = None) -> Branching:
    """The branching structure of the on-path graph (`on`, `sub`): the one definition of single strand, partial
    common link (k) and common link (docs/METHODS.md). `layer` only orders the common links. `rule` names the rule for
    the common links (config/common_link.yaml; the configured one by default). `link_k` is our rule's k (config:
    structure.common_link_k), and asking for one asks for our rule."""
    if link_k is not None and rule not in (None, "itibar"):
        raise ValueError("link_k belongs to our own rule")
    R = link_rule("itibar" if link_k is not None else rule)
    cfg = config.load("structure")["structure"]
    link_k = int(cfg["common_link_k"]) if link_k is None else link_k
    ks = sorted({*cfg["pcl_k"], link_k})
    layer = layer or {}
    pred_on = reverse(sub)
    per_edge = per_edge_roles()
    if per_edge:
        # Compiler roles per edge (PR 5): a narrator who compiled a book of the group (or
        # transmitted it) is terminal only on his edges into that book; his narrator-role
        # occurrences count like anyone's. In-degree for single strands counts his
        # narrator-role in-edges only, so the many teachers feeding his own book do not
        # make him a branching point.
        terminals = {n for n, k in B.kind.items() if k in ("compiler", "book")}
        narr_on = {v for v in on if B.kind.get(v) in NARRATOR_KINDS}
        nr_in_on = {v: {u for u in B.nr_in.get(v, ()) if u in on and v in sub.get(u, ())} for v in narr_on}
        has_nr = {v for v in narr_on if v in B.nr_nodes
                  and (nr_in_on[v] or any(w in sub.get(v, ()) for w in B.nr_out.get(v, ())))}
    else:
        terminals = B.terminals
        narr_on = {v for v in on if B.kind.get(v) in NARRATOR_KINDS and v not in terminals}
        nr_in_on = {v: pred_on.get(v, set()) for v in narr_on}
        has_nr = set(narr_on)
    # single strands
    ss = {v for v in has_nr if len(nr_in_on[v]) == 1 and len(sub.get(v, ())) == 1}
    # PCL: branches whose sub-bundle reaches a book through a non-single-strand
    # narrator, or that reach a compiler/book directly
    nss = {v for v in has_nr if v not in ss}
    G2, C2, order2, member2 = condensation_order(sub, narr_on)
    down_c: dict[int, bool] = {}
    comp_nodes = defaultdict(list)
    for v, c in member2.items():
        comp_nodes[c].append(v)
    for c in reversed(order2):
        val = any(v in nss for v in comp_nodes[c])
        if not val:
            for d in C2.successors(c):
                if down_c[d]:
                    val = True
                    break
        down_c[c] = val
    down = {v: down_c[member2[v]] for v in narr_on}

    def qualifies(u: str, w: str) -> bool:
        if w in terminals:
            return True
        if per_edge and (u, w) in B.role_in:      # the student compiled (or transmitted) the book himself
            return True
        return down.get(w, False)

    pcl: dict[int, set[str]] = {}
    nq = {v: sum(1 for w in sub.get(v, ()) if qualifies(v, w)) for v in narr_on}
    for k in ks:
        pcl[k] = {v for v, q in nq.items() if q >= k}
    # common links: the qualified narrators with no qualified narrator above them
    if R.kind == "branches":
        P = points = pcl[link_k]

        def branches(v: str) -> list[str]:
            return sorted(w for w in sub.get(v, ()) if qualifies(v, w))
    else:
        # under `compiler_terminal: node` a compiler ends the graph, so he is in no condensation and no candidate
        st = {v: ws for v, ws in students(B, on, sub).items() if v in narr_on}
        points = {v for v, ws in st.items() if len(ws) >= R.pupils}
        P = {v for v, ws in st.items() if len(ws & points) >= R.students}

        def branches(v: str) -> list[str]:
            return sorted(st[v] & points)
    common_links, cl_in_cycle = uppermost(P, C2, order2, member2)
    common_links.sort(key=lambda v: (layer.get(v, 0), v))
    return Branching(
        narr_on=narr_on, narrator_role=has_nr, single_strand=ss, pcl=pcl, common_links=common_links,
        cl_in_cycle=cl_in_cycle, qualifying={v: branches(v) for v in common_links}, qualified=P, points=points,
        rule=R.name)


def analyse(B: Bundle, corpus: Corpus) -> Structure:
    cfg = config.load("structure")["structure"]
    scale = corpus.scale
    unc = uncuttable(B)
    cont, basis, mu = continuity(B, corpus)
    incompatible = {e for e, v in cont.items() if v == "incompatible"}
    incompatible_years = {e for e in incompatible if basis.get(e) == "years"}
    kappa, kappa_lower, cut_set, cut_by, lower_splice = {}, {}, {}, {}, {}
    lower_source, kappa_nocompat, kappa_nocompat_years = {}, {}, {}
    routes_by, lower_values = {}, {}
    edge_thresholds: dict[tuple[str, str], int] = defaultdict(int)
    succ_all = None
    edge_sanads: dict[str, dict[tuple[str, str], int]] = {}
    kappa_rules: dict[str, dict[str, int]] = {"node": {}}
    for index, (name, theta) in enumerate(scale.thresholds.items()):
        succ, cited = threshold_graph(B, corpus, theta)
        if cited is not None:
            edge_sanads[name] = cited
        for u, successors in succ.items():
            for v in successors:
                if v != SINK:
                    edge_thresholds[u, v] |= 1 << index
        if succ_all is None:
            succ_all = succ
        _, tsub = on_path_subgraph(succ)
        cut_by[name], _ = dominator_cut_vertices(tsub, unc)
        fr = vertex_connectivity(succ, PROPHET, SINK, unc)
        kappa[name] = fr.value
        cut_set[name] = fr.cut
        routes_by[name] = [[v for v in r if v != SINK] for r in fr.routes]
        if theta > 0:             # version 5's count, the audit's "before" (D123): never below kappa
            kappa_rules["node"][name] = kappa[name] if threshold_rule() == "node" else vertex_connectivity(
                threshold_succ(B, corpus, theta, "node"), PROPHET, SINK, unc).value
        usucc, uunc = lower_succ(B, corpus, theta, merge=False)
        unmerged = vertex_connectivity(usucc, PROPHET, SINK, uunc).value
        lsucc, lunc = lower_succ(B, corpus, theta, merge=True)
        merged = vertex_connectivity(lsucc, PROPHET, SINK, lunc).value
        if incompatible and unmerged > 0:
            nsucc, nunc = lower_succ(B, corpus, theta, merge=False, drop_edges=incompatible)
            nocompat = vertex_connectivity(nsucc, PROPHET, SINK, nunc).value
        else:                     # dropping edges never raises kappa: nothing to drop, or already 0
            nocompat = unmerged
        values = dict(zip(LOWER_HYPOTHESES, (unmerged, merged, nocompat)))
        lower_values[name] = values
        kappa_lower[name] = min(values.values())
        lower_source[name] = next(h for h in LOWER_HYPOTHESES if values[h] == kappa_lower[name])
        kappa_nocompat[name] = nocompat
        if incompatible_years and unmerged > 0:
            ysucc, yunc = lower_succ(B, corpus, theta, merge=False, drop_edges=incompatible_years)
            kappa_nocompat_years[name] = vertex_connectivity(ysucc, PROPHET, SINK, yunc).value
        else:
            kappa_nocompat_years[name] = unmerged
        lower_splice[name] = merged > unmerged

    on, sub = on_path_subgraph(succ_all)
    kappa_split = unnamed_split_kappa(B, succ_all, unc)
    layer, lsource, backward = layers(B, corpus, on)
    # width profile: on-path narrators (incl. compiler narrators) by layer
    width: Counter = Counter()
    for v in on:
        if B.kind.get(v) in NARRATOR_KINDS:
            width[layer[v]] += 1
    taqrib_max = int(config.load("structure")["layers"]["taqrib_max_layer"])
    width_taqrib = {L: w for L, w in sorted(width.items()) if 1 <= L <= taqrib_max}
    # cut vertices: cuttable dominators of SINK in the on-path graph
    cut_vertices, has_cycle = dominator_cut_vertices(sub, unc)
    br = branching(B, on, sub, layer)
    his = branching(B, on, sub, layer, rule=juynboll_rule())
    ss, pcl, common_links, cl_in_cycle, has_nr = (br.single_strand, br.pcl, br.common_links, br.cl_in_cycle,
                                                  br.narrator_role)
    per_edge = per_edge_roles()
    # bypass paths
    cap = int(cfg["path_count_cap"])
    paths_total, paths_capped, approx = count_paths(sub, on, set(), cap)
    if common_links:
        bypass, bcapped, _ = count_paths(sub, on, set(common_links), cap)
    else:
        bypass, bcapped = paths_total, paths_capped
    cls = set(common_links)
    bypass_chains = sum(1 for c in B.chains if c.connected and not (cls & set(c.nodes)))
    width_number, min_width, tafarrud = number_profile(B, on, layer, has_nr if per_edge else None)
    N = tawatur_n()
    nc_width = number_class(min_width, tafarrud, N)
    nc_kappa, cut_kind = number_class_kappa(kappa["all"], cut_vertices, B, corpus, N)
    nc_basis = config.load("structure")["number_class"].get("basis", "kappa")
    return Structure(
        on_path=on, layer=layer, layer_source=lsource, width=dict(sorted(width.items())), width_taqrib=width_taqrib,
        kappa=kappa, kappa_lower=kappa_lower, kappa_lower_source=lower_source, kappa_nocompat=kappa_nocompat,
        kappa_nocompat_years=kappa_nocompat_years, kappa_lower_splice=lower_splice, cut_set=cut_set,
        routes_all=routes_by["all"], routes_by=routes_by, lower_values=lower_values,
        edge_thresholds=dict(edge_thresholds), edge_sanads=edge_sanads, kappa_rules=kappa_rules,
        common_link_branches=br.qualifying, common_links_juynboll=his.common_links, juynboll_branches=his.qualifying,
        cut_vertices=cut_vertices, cut_vertices_by=cut_by, single_strand=ss, pcl=pcl, common_links=common_links,
        cl_in_cycle=cl_in_cycle, bypass_paths=bypass, bypass_capped=bcapped,
        paths_total=paths_total, paths_capped=paths_capped, paths_approx=approx,
        bypass_chains=bypass_chains, backward_edges=backward, has_cycle=has_cycle,
        width_number=width_number, min_width=min_width, tafarrud_layers=tafarrud,
        number_class=nc_kappa if nc_basis == "kappa" else nc_width, number_class_width=nc_width,
        number_class_kappa=nc_kappa, gharib_cut_kind=cut_kind, narrator_role=has_nr,
        bypass_nodes=bypass_nodes(sub, on, common_links, B),
        edge_continuity=cont, edge_basis=basis, edge_muanan=mu, kappa_unnamed_split=kappa_split,
    )


def routes_json(routes: list[list[str]]) -> str:
    return json.dumps(routes, ensure_ascii=False)
