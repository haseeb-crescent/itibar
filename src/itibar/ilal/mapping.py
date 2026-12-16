"""Steps 5 and 6: map the corpus chains onto the critic's versions, and date them against each critic
(docs/prompts/ilal.md; DECISIONS D211-D213).

**The chains.** For each case linked at high or medium confidence (step 4) and each dispute whose pivot is resolved
(step 3, high or medium), the chains that pass through the pivot:

- `corpus`: the linked group's chains. Every grouped report is raised to the Prophet.
- `extra`: the supplemental chains (`out/chains_extra.parquet`, the audit PR's decoder; D200). Only positions decoded
  at high confidence are settled; the pivot must hold one; the record's words must match one of the linked group's
  versions (3a's score, at least `mapping.extra_text`). Their form is the decoder's: raised, stopped at a companion,
  stopped at a successor; `speaker_unconfirmed` leaves it open.

**The assignment.** Each chain goes to the version whose route above the pivot it follows (the route the critic
states, from the pivot's teacher up; an unresolved name matches anyone) among the versions whose form it can carry:

- `full`: the route, and the chain ends there (4);
- `exact`: the route, and the chain goes on above it (3);
- `one_off`: the route with one man more or one fewer (2);
- `teacher`: the first man only (1);
- `form`: a version that states no route takes a chain on its form alone, when both forms are known (0.5).

The best wins. Two versions with the same best score make a `tie`; no compatible version makes `other`. A supplemental
chain whose positions the comparison needs are not settled is `unsettled`. Where a version stops at a companion, a
supplemental chain counts for it only if the men the version names, and the case's companion, are in the chain (the
user's ruling 4, 2026-12-10). The carriers, the pivot's students the critic names, are not used. The gate (step 8)
checks the assignment against them.

**The line.** A chain's narrators from the pivot's student down to its book point: the network's oral chain, which ends
at the compiler of an earlier corpus book that holds the report, else at the compiler. Independent lines are the
vertex-disjoint paths from the pivot to the books (`lines`), as the network counts them. Book copies (D133) never count.

**When (step 6).** A chain is dated by its book's first-written year, or by the earlier book it passes through, where
its route above that point was first written. For one critic, `when` splits a dispute's chains into:

- `horizon`: written by his death;
- `later`: written after it.

Four exclusions apply to `later`:

- copies;
- records whose text names the critic;
- chains with the critic on them;
- chains through a carrier the case names, a route the case itself names.

    python -m itibar.ilal.mapping [--sets final,claude,codex]      # -> out/ilal/version_chains.parquet
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse

from itibar import data, load, paths
from itibar.flow import vertex_connectivity
from itibar.ilal import cases as C
from itibar.ilal import link as L
from itibar.ilal import names as Nm
from itibar.text import normalize as N
from itibar.text import units as U

SOURCE, SINK = "P", "S"
SCORE = {"full": 4.0, "exact": 3.0, "one_off": 2.0, "teacher": 1.0, "form": 0.5}


def mcfg() -> dict:
    return C.cfg()["mapping"]


def out_path():
    return C.out_dir() / "version_chains.parquet"


# ------------------------------------------------------------------------------------------------ chains

@dataclass(slots=True)
class Ch:
    sid: int
    source: str                 # corpus | extra
    hadith: int
    book: int
    rawis: tuple                # compiler's side first, the top last; None where an extra position is not settled
    first: float | None         # the book's first-written year (the network's)
    passage_pos: int | None     # the book point: the compiler of an earlier corpus book holding the report
    passage_book: int | None
    kind: str | None            # raised | stopped_companion | stopped_successor | None (open)
    compiler: int | None        # the compiler, when position 0 is not he (corpus chains)
    copy: bool
    text: float | None = None   # extra: the record's best score against the linked group's versions


def copy_chains() -> set[int]:
    """Chains of versions that are copies of an earlier book's (D133), in the text layer and the supplemental one."""
    out = set()
    for p in (paths.OUT_DIR / "texts.parquet", paths.OUT_DIR / "versions_extra.parquet"):
        t = pq.read_table(p, columns=["chains", "copy_of"]).to_pandas()
        for cs in t.loc[t["copy_of"].notna(), "chains"]:
            out.update(int(x) for x in cs)
    return out


class World:
    """The chains, books, narrators and texts the mapping reads."""

    def __init__(self, groups: set[int], pivots: set[int], con=None):
        con = con or data.views()
        t0 = time.time()
        self.con = con
        b = pd.read_parquet(paths.OUT_DIR / "books.parquet", columns=["book_id", "year", "compiler_rawi"])
        self.book_year = {int(k): float(v) for k, v in zip(b["book_id"], b["year"]) if pd.notna(v)}
        self.book_compiler = {int(k): int(v) for k, v in zip(b["book_id"], b["compiler_rawi"]) if pd.notna(v)}
        self.books_of_compiler: dict[int, set[int]] = defaultdict(set)
        for k, v in self.book_compiler.items():
            self.books_of_compiler[v].add(k)
        self.nar = load.narrators(con)
        self.copies = copy_chains()
        # corpus chains of the linked groups
        con.register("ilal_groups", pd.DataFrame({"g": sorted(groups)}))
        rows = con.sql("""SELECT s.group_id, s.id, s.hadith_id, list(sr.rawi_id ORDER BY sr.pos, sr.rawi_id)
                          FROM sanads s JOIN sanad_rawis sr ON sr.sanad_id = s.id
                          WHERE s.group_id IN (SELECT g FROM ilal_groups) GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""").fetchall()
        net = pd.read_parquet(paths.OUT_DIR / "network" / "chains.parquet",
                              columns=["sanad_id", "book_id", "first_written", "passage_pos", "passage_book",
                                       "compiler_at_pos0"]).set_index("sanad_id")
        net = net[net.index.isin({r[1] for r in rows})]
        info = {int(s): r for s, r in zip(net.index, net.itertuples(index=False))}
        self.chains: dict[int, list[Ch]] = defaultdict(list)
        self.at: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))   # group -> rid -> chain idx
        for g, sid, hid, r in sorted(rows, key=lambda x: x[1]):
            x = info.get(int(sid))
            if x is None:
                continue
            bk = int(x.book_id)
            ch = Ch(int(sid), "corpus", int(hid), bk, tuple(int(a) for a in r),
                    float(x.first_written) if pd.notna(x.first_written) else None,
                    int(x.passage_pos) if pd.notna(x.passage_pos) else None,
                    int(x.passage_book) if pd.notna(x.passage_book) else None,
                    "raised", None if bool(x.compiler_at_pos0) else self.book_compiler.get(bk),
                    int(sid) in self.copies)
            for a in set(ch.rawis):
                self.at[int(g)][a].append(len(self.chains[int(g)]))
            self.chains[int(g)].append(ch)
        print(f"mapping: {len(rows):,} corpus chains of {len(self.chains):,} groups ({time.time() - t0:.0f}s)", flush=True)
        t0 = time.time()
        self._extra(pivots)
        print(f"mapping: {len(self.extra):,} supplemental chains through a pivot ({time.time() - t0:.0f}s)", flush=True)
        t0 = time.time()
        self._texts(groups)
        print(f"mapping: texts of {self.G.shape[0]:,} group versions and {self.E.shape[0]:,} supplemental records "
              f"({time.time() - t0:.0f}s)", flush=True)
        self._cites()

    # -------------------------------------------------------------------------------------------- the supplemental

    FORMS = {"raised_to_prophet": "raised", "disconnected": "raised", "stopped_at_companion": "stopped_companion",
             "stopped_at_successor": "stopped_successor", "speaker_unconfirmed": None}

    def _extra(self, pivots: set[int]) -> None:
        """Supplemental chains with a pivot at a settled position (D200: high confidence only)."""
        x = pq.read_table(paths.OUT_DIR / "chains_extra.parquet",
                          columns=["sanad_id", "hadith_id", "book_id", "rawis", "links", "form"]).to_pandas().sort_values("sanad_id")
        self.extra: list[Ch] = []
        self.extra_at: dict[int, list[int]] = defaultdict(list)
        for sid, hid, bk, rw, lk, form in zip(x["sanad_id"], x["hadith_id"], x["book_id"], x["rawis"], x["links"],
                                               x["form"]):
            if rw is None or len(rw) < 2:
                continue
            settled = {int(l["pos"]) for l in lk if l["confidence"] == "high"} if lk is not None else set()
            r = tuple(int(a) if (k == 0 or k in settled) and a is not None and not math.isnan(a) else None
                      for k, a in enumerate(rw))
            hit = [a for a in r[1:] if a is not None and a in pivots]
            if not hit:
                continue
            bk = int(bk)
            ch = Ch(int(sid), "extra", int(hid), bk, r, self.book_year.get(bk), None, None,
                    self.FORMS.get(form), None, int(sid) in self.copies)
            for a in set(hit):
                self.extra_at[a].append(len(self.extra))
            self.extra.append(ch)

    # -------------------------------------------------------------------------------------------- the words

    def _texts(self, groups: set[int]) -> None:
        """Word sets of the linked groups' versions and of the supplemental records, as sparse rows with idf weights
        over every version of the corpus (3a's words: frame and quoted segments)."""
        want_h = {c.hadith for c in self.extra}
        df: Counter = Counter()
        g_rows, g_vid, g_group = [], [], []
        pf = pq.ParquetFile(paths.OUT_DIR / "texts.parquet")
        for b in pf.iter_batches(columns=["version_id", "group_id", "tok_cmp", "tok_seg"], batch_size=50_000):
            for vid, g, tc, ts in zip(*(b.column(i).to_pylist() for i in range(4))):
                ws = set(U.words_of(tc, ts))
                df.update(ws)
                if g is not None and int(g) in groups and ws:
                    g_rows.append(ws)
                    g_vid.append(int(vid))
                    g_group.append(int(g))
        e_rows, e_hid = [], []
        pf = pq.ParquetFile(paths.OUT_DIR / "versions_extra.parquet")
        for b in pf.iter_batches(columns=["hadith_id", "tok_cmp", "tok_seg"], batch_size=50_000):
            for hid, tc, ts in zip(*(b.column(i).to_pylist() for i in range(3))):
                ws = set(U.words_of(tc, ts))
                df.update(ws)
                if hid is not None and int(hid) in want_h and ws:
                    e_rows.append(ws)
                    e_hid.append(int(hid))
        nd = int(pf.metadata.num_rows) + int(pq.ParquetFile(paths.OUT_DIR / "texts.parquet").metadata.num_rows)
        vocab = {w: i for i, w in enumerate(sorted({w for ws in g_rows for w in ws} | {w for ws in e_rows for w in ws}))}
        self.idf = np.zeros(len(vocab))
        for w, i in vocab.items():
            self.idf[i] = math.log((nd + 1) / (df[w] + 0.5))

        def mat(rows):
            ind = [vocab[w] for ws in rows for w in sorted(ws)]
            ptr = np.cumsum([0] + [len(ws) for ws in rows])
            return sparse.csr_matrix((np.ones(len(ind)), ind, ptr), shape=(len(rows), len(vocab)))

        self.G, self.E = mat(g_rows), mat(e_rows)
        self.g_weight, self.e_weight = self.G @ self.idf, self.E @ self.idf
        self.g_n, self.e_n = np.diff(self.G.indptr), np.diff(self.E.indptr)
        self.gv_row: dict[int, list[int]] = defaultdict(list)          # group -> rows of G
        for i, g in enumerate(g_group):
            self.gv_row[g].append(i)
        self.g_vid = np.array(g_vid)
        self.ev_row: dict[int, list[int]] = defaultdict(list)          # hadith -> rows of E
        for i, h in enumerate(e_hid):
            self.ev_row[h].append(i)
        self._score_cache: dict[tuple[int, int], float] = {}
        self.k = float(U.config()["cluster"]["k"])

    def text_scores(self, group: int, pivot: int) -> dict[int, float]:
        """For every supplemental record through the pivot: the best 3a score of its words against one of the group's
        versions, max(Dice, containment damped by `k` words) with idf weights. One sparse product per (group, pivot)."""
        key = (group, pivot)
        if key in self._score_cache:
            return self._score_cache[key]
        gr = self.gv_row.get(group)
        hids = sorted({self.extra[j].hadith for j in self.extra_at.get(pivot, ())} & set(self.ev_row))
        out: dict[int, float] = {}
        if gr and hids:
            er = [r for h in hids for r in self.ev_row[h]]
            starts = np.cumsum([0] + [len(self.ev_row[h]) for h in hids])[:-1]
            inter = (self.E[er].multiply(self.idf) @ self.G[gr].T).toarray()
            wa, wb = self.e_weight[er][:, None], self.g_weight[gr][None, :]
            m = np.minimum(self.e_n[er][:, None], self.g_n[gr][None, :])
            sc = np.maximum(2 * inter / (wa + wb), inter / np.minimum(wa, wb) * (m / (m + self.k))).max(axis=1)
            best = np.maximum.reduceat(sc, starts)
            out = {h: float(b) for h, b in zip(hids, best)}
        self._score_cache[key] = out
        return out

    # -------------------------------------------------------------------------------------------- citations

    def _cites(self) -> None:
        """Which critics each record's text names (the citation exclusion, step 6): the critic's forms
        (`critics.*.cite`) as whole words of the comparison text from the matn on, except in the books of a namesake
        (`mapping.namesakes`: Ibn Ḥibbān's «قال أبو حاتم» is himself)."""
        t0 = time.time()
        hids = sorted({c.hadith for cs in self.chains.values() for c in cs} | {c.hadith for c in self.extra})
        self.con.register("ilal_hids", pd.DataFrame({"h": hids}))
        crit = C.critics()
        forms = {k: [" " + N.normalize_text(f) + " " for f in v["cite"]] for k, v in crit.items()}
        # a cheap filter in SQL (marks stripped, a distinctive stem of some form present), then the exact test
        trig = "|".join(["حاتم", "زرع", "بخار", "ترمذ", "دارم", "دارقطن", "مدين", "حنبل", "دريس", "الكريم", "عيس"])
        skip = {k: set(v) for k, v in mcfg().get("namesakes", {}).items()}
        self.cites: dict[int, tuple[str, ...]] = {}
        # the text from the matn on: the compiler's remarks follow it, and the chain's own names (ʿAbd Allāh b. Aḥmad b.
        # Ḥanbal) precede it
        rows = self.con.sql(f"""SELECT id, book_id, nass FROM (
                                  SELECT h.id, h.book_id, substr(h.nass, coalesce(h.matn_start, 0) + 1) AS nass
                                  FROM hadiths h WHERE h.id IN (SELECT h FROM ilal_hids))
                                WHERE regexp_matches(regexp_replace(nass, '[ً-ٰٟ]', '', 'g'), '{trig}')""").fetchall()
        for hid, bk, nass in rows:
            z = " " + N.normalize_text(N.strip_marks(nass)) + " "
            comp = self.book_compiler.get(int(bk))
            hit = tuple(k for k, fs in forms.items() if comp not in skip.get(k, ()) and any(f in z for f in fs))
            if hit:
                self.cites[int(hid)] = hit
        print(f"mapping: {len(self.cites):,} records name a critic ({time.time() - t0:.0f}s)", flush=True)

    # -------------------------------------------------------------------------------------------- dating

    def written(self, ch: Ch) -> float | None:
        """When the chain's route above its book point was first written: the earlier book's year if it passes one."""
        if ch.passage_book is not None and ch.passage_book in self.book_year:
            return self.book_year[ch.passage_book]
        return ch.first

    def extra_passage(self, ch: Ch, below: int, holding: set[int]) -> None:
        """A supplemental chain's book point: the uppermost settled man below the pivot who compiled an earlier corpus
        book holding the report (the network's rule, with the books of the dispute's chains as those holding it)."""
        y = ch.first
        if y is None:
            return
        for p in range(below - 1, 0, -1):
            a = ch.rawis[p]
            if a is None:
                continue
            bs = [b for b in self.books_of_compiler.get(a, ()) if b in holding and b != ch.book
                  and self.book_year.get(b, 1e9) < y]
            if bs:
                ch.passage_pos = p
                ch.passage_book = min(bs, key=lambda b: (self.book_year[b], b))
                return

    def companion(self, rid) -> bool:
        return rid is not None and 0 <= rid < len(self.nar.is_companion) and bool(self.nar.is_companion[rid])

    def gap(self, rid) -> bool:
        return rid is not None and self.nar.is_gap(rid)

    def placeholder(self, rid) -> bool:
        return rid is not None and (self.nar.is_gap(rid) or self.nar.is_mubham(rid))


# ------------------------------------------------------------------------------------------------ matching

def version_kind(form) -> str | None:
    f = set(() if form is None else form)
    if "stopped_companion" in f:
        return "stopped_companion"
    if "stopped_successor" in f:
        return "stopped_successor"
    if "raised" in f:
        return "raised"
    return None


def relation(route: list, up: list) -> str | None:
    """How the chain's men above the pivot (`up`, teacher first) follow the version's route. `None` entries of the
    route (unresolved names) match anyone; the caller has checked that `up` is settled where compared."""
    k = len(route)

    def eq(a, b):
        return a is None or a == b

    def prefix(r, u):
        return len(u) >= len(r) and all(eq(a, b) for a, b in zip(r, u))

    if prefix(route, up):
        return "full" if len(up) == k else "exact"
    for j in range(k + 1):                      # one man more in the chain, at j
        if len(up) >= k + 1 and prefix(route[:j], up[:j]) and prefix(route[j:], up[j + 1:]):
            return "one_off"
    for j in range(k):                          # one man fewer in the chain: the route's j-th
        if len(up) >= k - 1 and prefix(route[:j], up[:j]) and prefix(route[j + 1:], up[j:]) and k > 1:
            return "one_off"
    if up and eq(route[0], up[0]):
        return "teacher"
    return None


@dataclass
class Version:
    vid: str
    route: list                     # rawi ids, None for an unresolved name; from the pivot's teacher up
    kind: str | None
    disconnected: bool              # the version says the chain is broken, and does not also say it is connected
    named: set                      # resolved route men (and the case's companion when it stops at him)
    carriers: set                   # resolved carriers (the gate, and the named-route exclusion)
    nested: set                     # carriers whose own students the critic says disagree (a dispute within)
    form_unique: bool = False       # no other version of the dispute has this form


def assign(ch: Ch, i: int, versions: list[Version], W: World) -> tuple[str, str | None, list[str], float]:
    """(version | tie | other | unsettled, relation, tied versions, score). The corpus's break markers (`موضع انقطاع`,
    `موضع إرسال`) are dropped from the route: Sālim [break] ʿUmar is Sālim from ʿUmar, the disconnected version."""
    up = [a for a in ch.rawis[i + 1:] if not W.gap(a)]
    need = max([len(v.route) for v in versions] + [0]) + 1
    if ch.source == "extra" and any(a is None for a in up[:need]):
        return "unsettled", None, [], 0.0
    best: list[tuple[float, str, str]] = []
    for v in versions:
        if v.kind is not None and ch.kind is not None and v.kind != ch.kind:
            continue
        if not any(a is not None for a in v.route):
            # a version with no stated route takes a chain on its form only where the form tells it apart (the
            # dispute's only stopped version), not by elimination
            if not up:
                rel = "full"
            elif v.form_unique and ch.kind is not None:
                rel = "form"
            else:
                continue
        else:
            rel = relation(v.route, up)
            if rel is None:
                continue
        # a version that leaves the chain broken does not take one that goes on to a companion above its route
        if v.disconnected and rel == "exact" and v.route and v.route[-1] is not None and not W.companion(v.route[-1]) \
                and any(W.companion(a) for a in up[len(v.route):]):
            continue
        # a supplemental chain for a version stopped at a companion: the men it names must be on the chain
        if ch.source == "extra" and v.kind == "stopped_companion" and not (v.named and v.named <= set(up)):
            continue
        best.append((SCORE[rel], v.vid, rel))
    if not best:
        return "other", None, [], 0.0
    top = max(s for s, _, _ in best)
    tied = sorted(vid for s, vid, _ in best if s == top)
    if len(tied) > 1:
        return "tie", next(r for s, vid, r in best if s == top and vid == tied[0]), tied, top
    return tied[0], next(r for s, vid, r in best if vid == tied[0]), [], top


def line_of(ch: Ch, i: int, W: World) -> list[str]:
    """The chain's narrators from the pivot's student down to its book point (the network's oral chain)."""
    stop = ch.passage_pos if ch.passage_pos is not None else 0
    if stop >= i:
        return [f"b{ch.passage_book if ch.passage_book is not None else ch.book}"]
    out = []
    for j in range(i - 1, stop - 1, -1):
        a = ch.rawis[j]
        if a is None:
            continue                            # an unsettled position: passed over (D200)
        out.append(f"u{ch.sid}_{j}" if W.placeholder(a) else f"r{a}")
    if stop == 0 and ch.compiler is not None and (not out or out[-1] != f"r{ch.compiler}"):
        out.append(f"r{ch.compiler}")
    return out or [f"b{ch.book}"]


def lines(paths_: list[list[str]]) -> int:
    """Vertex-disjoint lines from the pivot to the books (Menger; itibar.flow)."""
    succ: dict[str, set[str]] = defaultdict(set)
    for p in paths_:
        seq = [SOURCE, *p, SINK]
        for a, b in zip(seq, seq[1:]):
            succ[a].add(b)
    if not succ:
        return 0
    return vertex_connectivity(succ, SOURCE, SINK, {SOURCE, SINK}).value


# ------------------------------------------------------------------------------------------------ build

def disputes_of(labelset: str, links: pd.DataFrame, names: pd.DataFrame, versions: pd.DataFrame) -> list[dict]:
    """Per linked case and dispute: the resolved pivot, the versions with their resolved routes and carriers."""
    ok_conf = set(mcfg()["name_confidence"])
    lk = links[links["confidence"].isin(mcfg()["link_confidence"])]
    lk = {c: r for c, r in zip(lk["case_id"], lk.to_dict("records"))}
    nm = names[names["confidence"].isin(ok_conf) & names["rawi_id"].notna()]
    rid = {(c, d, ro, v, int(p)): int(r) for c, d, ro, v, p, r in
           zip(nm["case_id"], nm["dispute"].fillna(""), nm["role"], nm["version"].fillna(""), nm["pos"], nm["rawi_id"])}
    comp = {c: int(r) for c, r in zip(nm.loc[nm["role"] == "companion", "case_id"],
                                       nm.loc[nm["role"] == "companion", "rawi_id"])}
    # a dispute within a version (`within` = "d1/v2"): its pivot is one of that version's carriers
    nested: dict[tuple[str, str], set] = defaultdict(set)
    for cid, d, w in versions[["case_id", "dispute", "within"]].drop_duplicates().itertuples(index=False):
        if isinstance(w, str) and "/" in w and (cid, d, "pivot", "", 0) in rid:
            nested[(cid, w)].add(rid[(cid, d, "pivot", "", 0)])
    out = []
    for (cid, d), vs in versions[versions["case_id"].isin(lk)].groupby(["case_id", "dispute"], sort=True):
        pv = rid.get((cid, d, "pivot", "", 0))
        row = {"case_id": cid, "dispute": d, "group_id": int(lk[cid]["group_id"]), "pivot": pv,
               "companion": comp.get(cid), "versions": []}
        for v in vs.to_dict("records"):
            route = [rid.get((cid, d, "route", v["version"], j)) for j in range(len(v["route"]))]
            carriers = {rid[(cid, d, "carrier", v["version"], j)] for j in range(len(v["carriers"]))
                        if (cid, d, "carrier", v["version"], j) in rid}
            kind = version_kind(v["form"])
            named = {a for a in route if a is not None}
            if kind == "stopped_companion" and comp.get(cid) is not None:
                named.add(comp[cid])
            f = set(() if v["form"] is None else v["form"])
            out_v = Version(v["version"], route, kind, "disconnected" in f and "connected" not in f, named, carriers,
                            nested.get((cid, f"{d}/{v['version']}"), set()))
            row["versions"].append(out_v)
        kinds = Counter(v.kind for v in row["versions"])
        for v in row["versions"]:
            v.form_unique = v.kind is not None and kinds[v.kind] == 1
        out.append(row)
    return out


def map_dispute(dp: dict, W: World) -> list[dict]:
    g, p = dp["group_id"], dp["pivot"]
    if p is None:
        return []
    cfg = mcfg()
    rows = []
    corp = [W.chains[g][j] for j in sorted(set(W.at.get(g, {}).get(p, ())))]
    holding = {c.book for c in corp}
    extra = []
    sc = W.text_scores(g, p)
    for j in W.extra_at.get(p, ()):
        c = W.extra[j]
        s = sc.get(c.hadith, 0.0)
        if s >= cfg["extra_text"]:
            extra.append((c, s))
            holding.add(c.book)
    seen = {(c.hadith, c.rawis[1:]) for c in corp}
    carrier_of, gate_of = defaultdict(list), defaultdict(list)
    nested = set().union(*[v.nested for v in dp["versions"]]) if dp["versions"] else set()
    for v in dp["versions"]:
        for a in v.carriers:
            carrier_of[a].append(v.vid)
            if a not in nested:
                gate_of[a].append(v.vid)
    for c, s in [(c, None) for c in corp] + extra:
        idx = [k for k, a in enumerate(c.rawis) if a == p]
        if not idx:
            continue
        i = max(idx)                                            # the uppermost occurrence
        if c.source == "extra":
            if (c.hadith, c.rawis[1:]) in seen:
                continue
            c = Ch(c.sid, c.source, c.hadith, c.book, c.rawis, c.first, None, None, c.kind, None, c.copy, s)
            W.extra_passage(c, i, holding)
        version, rel, tied, score = assign(c, i, dp["versions"], W)
        student = c.rawis[i - 1] if i >= 1 else None
        if c.source == "corpus" and i == 0:
            student = c.compiler
        rows.append({
            "case_id": dp["case_id"], "dispute": dp["dispute"], "group_id": g, "pivot": p,
            "sanad_id": c.sid, "source": c.source, "hadith_id": c.hadith, "book_id": c.book,
            "first_written": c.first, "written": W.written(c), "passage_book": c.passage_book,
            "version": version, "relation": rel, "tied": tied, "score": score,
            "student": student, "carrier_of": sorted(set(carrier_of.get(student, ()))),
            # the gate (step 8): the one version the critic names this student for, unless the critic says the
            # student's own students disagree (he is the pivot of a dispute within a version)
            "gate_version": (lambda x: x[0] if len(x) == 1 else None)(sorted(set(gate_of.get(student, ())))),
            "line": line_of(c, i, W), "up": [a if a is not None else -1 for a in c.rawis[i + 1:]],
            "broken": any(W.gap(a) for a in c.rawis[i + 1:]),
            "kind": c.kind, "copy": c.copy, "cites": list(W.cites.get(c.hadith, ())),
            "on_chain": sorted({k for k, v in C.critics().items() if v["rawi"] in c.rawis}),
            "text_score": c.text,
        })
    return rows


def build(sets: list[str] | None = None) -> pd.DataFrame:
    t0 = time.time()
    sets = sets or C.labelsets()
    links, names, versions = L.read(), Nm.read(), C.read("versions")
    per = {}
    groups, pivots = set(), set()
    for s in sets:
        dps = disputes_of(s, links[links["labelset"] == s], names[names["labelset"] == s],
                          versions[versions["labelset"] == s])
        per[s] = dps
        groups |= {d["group_id"] for d in dps}
        pivots |= {d["pivot"] for d in dps if d["pivot"] is not None}
    W = World(groups, pivots)
    out = []
    for s in sets:
        n0 = len(out)
        for dp in per[s]:
            for r in map_dispute(dp, W):
                r["labelset"] = s
                out.append(r)
        df = pd.DataFrame(out[n0:])
        print(f"version_chains[{s}]: {len(per[s]):,} disputes, {len(df):,} chains; "
              + ", ".join(f"{k} {v:,}" for k, v in df["version"].map(
                  lambda x: x if x in ("other", "tie", "unsettled") else "version").value_counts().items())
              + f" ({time.time() - t0:.0f}s)", flush=True)
    df = pd.DataFrame(out)
    for col in ("pivot", "student", "passage_book"):
        df[col] = df[col].astype("Int64")
    df.to_parquet(out_path(), index=False)
    return df


def read(labelset: str | None = None) -> pd.DataFrame:
    df = pd.read_parquet(out_path())
    return df[df["labelset"] == labelset].reset_index(drop=True) if labelset else df


# ------------------------------------------------------------------------------------------------ step 6

def when(vc: pd.DataFrame, critic: str, citations: bool = True, carriers: bool = True) -> pd.Series:
    """Each chain's place for one critic: `horizon`, `later`, or why a later chain is left out (`copy`, `cites`,
    `on_chain`, `named_route`), or `undated`. `citations` and `carriers` turn two exclusions off (robustness)."""
    death = C.critics()[critic]["death"]
    out = []
    for w, cp, ci, oc, co in zip(vc["written"], vc["copy"], vc["cites"], vc["on_chain"], vc["carrier_of"]):
        if w is None or pd.isna(w):
            out.append("undated")
        elif critic in oc:
            out.append("horizon" if w <= death else "on_chain")
        elif w <= death:
            out.append("horizon")
        elif cp:
            out.append("copy")
        elif citations and critic in ci:
            out.append("cites")
        elif carriers and len(co):
            out.append("named_route")
        else:
            out.append("later")
    return pd.Series(out, index=vc.index)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.ilal.mapping")
    ap.add_argument("--sets", default=None)
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    build(a.sets.split(",") if a.sets else None)


if __name__ == "__main__":
    main()
