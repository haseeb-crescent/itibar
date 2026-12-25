"""A worked case (DECISIONS D221): one hadith, a published study or a classical account, against every layer of itibar.

The study's claims are its encoding (labels/ilal/replication/<study>.yaml, committed before the case ran). The case
reads them beside our measures on the hadith's meaning groups (`itibar.ilal.replication.groups_of`):

- the tree: our narrator graph on the groups, the study's hub and our first splits marked (a Mermaid diagram);
- structure: our first splits (by companion and by group), partial common links, independent lines at each threshold;
- the claims side by side: T7's (common links, independent branches, wording, dating) for a study, each classical
  claim with its quoted page for an account;
- borrowing per dive (itibar.cases.borrow, committed before any case: reports/cases/borrowing.md), with the reading's
  asymmetry and the instrument's power beside every route;
- the critics' cases linked to the groups (itibar.ilal, labels `final`), their words quoted from the committed source;
- the dictionary passages the encoding points to, quoted from identity/source/;
- the wording map (the ages each version gives, by line), the first-written date of each line, and the residence of
  the hub's students and of each dive's carriers.

No verdict on the hadith is made or named here: the case states what each method finds and where they part.

    python -m itibar.cases <study> [--out DIR]       (make case STUDY=<study>)

writes reports/cases/<slug>.md and reports/cases/data/<slug>.json (or DIR/<slug>.md and DIR/<slug>.json). The prose
of a written case (src/itibar/cases/prose/<slug>.md, written after the case ran) carries `{{> section}}` for each
generated section and `{{path.to.value}}` for each number it quotes, so the numbers come from the run.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml

from itibar import paths
from itibar.cases import borrow as B
from itibar.cases import quotes as Q
from itibar.ilal import replication as R
from itibar.text import normalize as N
from itibar.wording import core

REPORTS = paths.REPORTS_DIR / "cases"
PROSE = Path(__file__).resolve().parent / "prose"
ROOT_NODE = B.ROOT_NODE
SAHIHAYN = {1: "al-Bukhārī", 2: "Muslim"}       # book ids


def cfg() -> dict:
    return B.cfg()["case"]


def encoding(name: str) -> dict:
    return yaml.safe_load((R.DIR / f"{name}.yaml").read_text(encoding="utf-8"))


def encodings() -> list[str]:
    """The encodings with a worked case."""
    out = []
    for p in sorted(R.DIR.glob("*.yaml")):
        st = yaml.safe_load(p.read_text(encoding="utf-8"))
        if isinstance(st, dict) and st.get("case"):
            out.append(p.stem)
    return out


# ---------------------------------------------------------------- markdown helpers

def table(head: list[str], rows: list[list]) -> str:
    def cell(x):
        if x is None or (isinstance(x, float) and x != x):
            return "–"
        return str(x).replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(cell(x) for x in r) + " |" for r in rows]
    return "\n".join(out)


def pct(x, d=0) -> str:
    return "–" if x is None or x != x else f"{100 * x:.{d}f}%"


def f3(x) -> str:
    return "–" if x is None or x != x else f"{x:+.3f}"


def bq(text: str) -> str:
    """A passage as one blockquote, its line breaks kept inside it."""
    return "\n".join("> " + x.strip() for x in str(text).strip().split("\n") if x.strip())


def quote_md(q: dict) -> str:
    r = Q.quote(q)
    return bq(f"«{r['text']}»") + f"  \n> — {r['citation']}"


def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [jsonable(v) for v in (sorted(x) if isinstance(x, set) else x)]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if x != x else round(float(x), 4)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


# ---------------------------------------------------------------- the case's data

def report_matcher(rule: dict | None, st: dict):
    """The test a text must pass to carry the report (config/cases.yaml `case.report`; without a rule, T7's test on
    the study's phrases), on normal-form text."""
    if rule:
        if "patterns" in rule:
            pattern = re.compile("|".join(f"(?:{x})" for x in rule["patterns"]))
            return lambda s: bool(pattern.search(s))
        any_ = [N.normalize_text(x) for x in rule["any"]]
        and_ = [N.normalize_text(x) for x in rule.get("and_any", [])]

        def ok(s):
            return any(x in s for x in any_) and (not and_ or any(x in s for x in and_))
    else:
        ph = [N.normalize_text(x) for x in st["hadith"]["search_ar"]]

        def ok(s):
            return any(h in s for h in ph[:-1]) and ph[-1] in s
    return ok


def report_versions(t: pd.DataFrame, rule: dict | None, st: dict) -> set[int]:
    """The versions of the groups that carry the report: their words pass `report_matcher`, or they refer to one
    that does (texts.parquet ref_target, resolved)."""
    ok = report_matcher(rule, st)
    vids = {int(v) for v, s in zip(t["version_id"], t["cmp_text"].fillna("")) if ok(s)}
    ref = {int(v): int(r) for v, r, ok_ in zip(t["version_id"], t["ref_target"], t["ref_resolved"])
           if pd.notna(r) and ok_ is True}
    while True:
        more = {v for v, r in ref.items() if r in vids and v not in vids}
        if not more:
            return vids
        vids |= more


class Case:
    def __init__(self, name: str):
        self.name = name
        self.st = encoding(name)
        self.case = self.st["case"]
        self.slug = self.case["slug"]
        self.c = cfg()
        self.ctx = R.context()
        con = self.ctx["con"]
        self.gs = {int(g): int(n) for g, n in R.groups_of(self.st).items()}
        rw = con.sql("SELECT id, name, nickname, nasab, death_year, iqama, death_place FROM rawis").df()
        ids = rw["id"].astype(int)
        self.full = dict(zip(ids, rw["name"].fillna("")))
        self.nick = dict(zip(ids, rw["nickname"].fillna("")))
        self.death = {i: int(d) for i, d in zip(ids, rw["death_year"]) if pd.notna(d)}
        self.iqama = dict(zip(ids, rw["iqama"].fillna("")))
        self.death_place = dict(zip(ids, rw["death_place"].fillna("")))
        self.nasab = dict(zip(ids, rw["nasab"].fillna("")))
        con.register("case_groups", pd.DataFrame({"g": sorted(self.gs) or [-1]}))
        self.sanads = con.sql("""SELECT id AS sanad_id, hadith_id, group_id FROM sanads
                                 WHERE group_id IN (SELECT g FROM case_groups) ORDER BY id""").df()
        self.on = {int(r) for (r,) in con.sql("""SELECT DISTINCT sr.rawi_id FROM sanads s JOIN sanad_rawis sr
                   ON sr.sanad_id = s.id WHERE s.group_id IN (SELECT g FROM case_groups)""").fetchall() if r == r}
        self.I = B.load()                  # the corpus inputs and the instrument (core's globals)
        self.path = {}
        for sid in self.sanads["sanad_id"].astype(int):
            p = self.I.path.get(sid)
            if p:
                self.path[sid] = (ROOT_NODE,) + tuple(int(x) for x in p)
        self.group_of_sanad = dict(zip(self.sanads["sanad_id"].astype(int), self.sanads["group_id"].astype(int)))
        nc = paths.OUT_DIR / "network" / "chains.parquet"
        ch = pq.read_table(nc, columns=["sanad_id", "group_id", "book_id", "first_written"],
                           filters=[("group_id", "in", sorted(self.gs) or [-1])]).to_pandas()
        self.first = {int(s): float(y) for s, y in zip(ch["sanad_id"], ch["first_written"]) if pd.notna(y)}
        self.book = {int(s): int(b) for s, b in zip(ch["sanad_id"], ch["book_id"]) if pd.notna(b)}
        bk = pq.read_table(paths.PARQUET_DIR / "books.parquet", columns=["id", "name"]).to_pandas()
        self.book_name = dict(zip(bk["id"].astype(int), bk["name"]))
        lk = self.ctx["links"]
        lk = lk[lk["group_id"].isin(list(self.gs)) & (lk["variant"] == "base") & lk["node"].str.startswith("r")]
        self.cl_k = defaultdict(set)
        self.cl_g = defaultdict(set)
        for u, g, cp, n in zip(lk["unit"], lk["group_id"], lk["companion"], lk["node"]):
            if u == "K":
                self.cl_k[(int(g), int(cp))].add(int(n[1:]))
            else:
                self.cl_g[int(g)].add(int(n[1:]))
        rec = pd.read_parquet(paths.records_path(), columns=[
            "group_id", "n_chains", "pcl_k2", "common_links", "cut_vertices", "kappa_all", "kappa_above_matruk",
            "kappa_saduq_up", "kappa_thiqa_up", "companions"])
        self.rec = rec[rec["group_id"].isin(list(self.gs))].set_index("group_id")
        t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=[
            "version_id", "group_id", "book_id", "chains", "kind", "copy_of", "cmp_text", "ref_target",
            "ref_resolved"], filters=[("group_id", "in", sorted(self.gs) or [-1])]).to_pandas()
        self.texts_all = t
        self.report_rule = self.c.get("report", {}).get(name)
        self.holds = report_matcher(self.report_rule, self.st)
        self.report_vids = report_versions(t, self.report_rule, self.st)
        self.texts = t[t["version_id"].isin(self.report_vids)]
        self.report_chains = {int(c) for cs in self.texts["chains"] for c in cs}
        self.path_all = self.path
        self.path = {s: p for s, p in self.path_all.items() if s in self.report_chains}
        u = pq.read_table(paths.OUT_DIR / "units.parquet", columns=[
            "version_id", "group_id", "cluster_id", "report_id", "companion"],
            filters=[("group_id", "in", sorted(self.gs) or [-1])]).to_pandas()
        self.units = u
        self.clusters = sorted(set(u["cluster_id"].dropna()))
        self._cl = {}
        self.hub = set(self.ids(self.case["hub"]["name"])) if self.case.get("hub") else set()

    # ---- names
    def ids(self, name: str | None) -> list[int]:
        """T7's resolver (`replication.resolve`), kept only where the narrator's name, nickname or nisbas carry the
        name's own words (an article and the case of أبو aside); else the genitive form (أبي) of a kunya; else the
        narrators on the chains whose names carry them; else none."""
        if not name:
            return []
        got = [r for r in R.resolve(name, self.on, self.ctx["names"]) if self.carries(r, name) or self.usual(r, name)]
        if got:
            return got
        w = R.tokens(name)
        if w and w[0] in ("ابو", "ابا"):
            alt = " ".join(["ابي"] + w[1:])
            got = [r for r in R.resolve(alt, self.on, self.ctx["names"]) if self.carries(r, name) or self.usual(r, alt)]
            if got:
                return got
        return sorted(r for r in self.on if self.carries(r, name, every=True) and self.carries_start(r, name))

    @staticmethod
    def usual(r: int, name: str) -> bool:
        """The corpus's chains write this narrator so at least ten times, and for most of the uses of the name."""
        lst = R.usage().get(" ".join(R.tokens(name)), [])
        n = sum(k for i, k in lst if i == r)
        return n >= 10 and n >= 0.5 * sum(k for _, k in lst)

    @staticmethod
    def _words(text: str) -> set:
        out = set()
        for t in R.tokens(text.replace("،", " ")):
            out.add(t[2:] if t.startswith("ال") and len(t) > 3 else t)
        return out

    def carries(self, r: int, name: str, every: bool = False) -> bool:
        """His name, nickname or nisbas carry the name's own words: all of them but his own kunya's (أبو عوانة: the
        narrator table seldom gives it), or with `every` his kunya's as well. A name of a kunya alone carries none."""
        w = R.tokens(name)
        skip = {1} if (not every and w and w[0] in ("ابو", "ابا", "ام")) else set()
        need = {x for i, x in enumerate(self._words_list(name)) if i not in skip}
        need -= {"بن", "ابن", "بنت", "ابو", "ابي", "ابا", "ام", "عبد"}
        have = self._words(" ".join((self.full.get(r, ""), self.nick.get(r, ""), self.nasab.get(r, ""))))
        return bool(need) and need <= have

    @staticmethod
    def _words_list(text: str) -> list:
        return [t[2:] if t.startswith("ال") and len(t) > 3 else t for t in R.tokens(text.replace("،", " "))]

    def carries_start(self, r: int, name: str) -> bool:
        w = R.tokens(name)
        return any(R.tokens(x)[:1] == w[:1] for x in (self.full.get(r, ""), self.nick.get(r, "")) if x)

    def nm(self, r: int) -> str:
        """The name the narrator table gives him for display (`nickname`), else his name to his father's."""
        if r == ROOT_NODE:
            return "النبي"
        if r < 0:
            return "(unnamed)"
        if self.nick.get(r):
            return self.nick[r]
        units, w = [], self.full.get(r, "").split()
        i = 0
        while i < len(w):
            if w[i] in ("عبد", "أبو", "أبي", "ابن", "أم", "ذو", "ذي") and i + 1 < len(w):
                units.append(w[i] + " " + w[i + 1])
                i += 2
            else:
                units.append(w[i])
                i += 1
        return " ".join(units[:3]) if units else str(r)

    def label(self, r: int) -> str:
        return f"{self.nm(r)} ({r})"

    def cluster(self, cid: str) -> B.Cluster:
        if cid not in self._cl:
            self._cl[cid] = B.Cluster(cid)
        return self._cl[cid]

    # ---- the graph of the groups' chains
    def edges(self) -> tuple[Counter, Counter]:
        E, Nn = Counter(), Counter()
        for p in self.path.values():
            for k, v in enumerate(p):
                Nn[v] += 1
                if k:
                    E[(p[k - 1], v)] += 1
        return E, Nn

    def students(self, r: int) -> Counter:
        out = Counter()
        for p in self.path.values():
            if r in p:
                k = p.index(r)
                if k + 1 < len(p) and p[k + 1] > 0:
                    out[p[k + 1]] += 1
        return out

    def chains_through(self, ids: set) -> list[int]:
        return [s for s, p in self.path.items() if ids & set(p)]

    def place(self, r: int) -> dict:
        regs = self.c["regions"]
        norm = {k: [N.normalize_text(x) for x in v] for k, v in regs.items()}
        raw = " ، ".join(x for x in (self.iqama.get(r, ""), self.death_place.get(r, "")) if x)
        got = set()
        t = " ".join(N.normalize_text(x) for x in (raw, self.nasab.get(r, "").replace("،", " ")))
        for k, ws in norm.items():
            if any(w and w in t for w in ws):
                got.add(k)
        if raw and not got:
            got.add("other")
        return {"residence": self.iqama.get(r, ""), "death_place": self.death_place.get(r, ""),
                "nisba": self.nasab.get(r, ""), "regions": sorted(got)}


# ---------------------------------------------------------------- sections

def sec_groups(K: Case) -> tuple[dict, str]:
    rows, data = [], {}
    for g in sorted(K.gs, key=lambda g: -K.gs[g]):
        sids = [s for s, gg in K.group_of_sanad.items() if gg == g]
        rs = [s for s in sids if s in K.path]
        comps = Counter(K.path[s][1] for s in rs)
        nv = int((K.texts_all["group_id"] == g).sum())
        nr = int((K.texts["group_id"] == g).sum())
        data[g] = {"texts_with_phrases": K.gs[g], "chains": len(sids), "versions": nv, "report_versions": nr,
                   "report_chains": len(rs), "companions": {int(c): n for c, n in comps.most_common()}}
        top = ", ".join(f"{K.nm(c)} {n}" for c, n in comps.most_common(4))
        rows.append([g, K.gs[g], len(sids), nv, nr, len(rs), len(comps), top or "–"])
    md = ("T7 reads each group whole. A group can hold other hadiths, so the case's own measures below read only the "
          "versions that carry the report (config/cases.yaml `case.report`) and their chains.\n\n"
          + table(["group", "texts with the phrases", "chains", "versions", "versions of the report",
                   "chains of the report", "companions on them", "largest"], rows))
    return {"groups": data, "report_versions": len(K.report_vids), "report_chains": len(K.path)}, md


def sec_structure(K: Case) -> tuple[dict, str]:
    data, rows = {}, []
    for g in sorted(K.gs, key=lambda g: -K.gs[g]):
        rc = K.rec.loc[g] if g in K.rec.index else None

        def ids_of(col):
            v = rc[col] if rc is not None else None
            return [int(str(x)[1:]) for x in (v if v is not None else []) if str(x).startswith("r")]
        pcl = ids_of("pcl_k2")
        kap = {k: (int(rc[f"kappa_{k}"]) if rc is not None and pd.notna(rc[f"kappa_{k}"]) else None)
               for k in ("all", "above_matruk", "saduq_up", "thiqa_up")}
        ks = {cp: sorted(v) for (gg, cp), v in K.cl_k.items() if gg == g}
        data[g] = {"group_common_links": sorted(K.cl_g.get(g, ())), "by_companion": ks, "pcl_k2": pcl, "kappa": kap}
        kcl = "; ".join(f"{K.nm(cp)}: " + ", ".join(K.nm(x) for x in v) for cp, v in
                        sorted(ks.items(), key=lambda kv: -len(kv[1]))[:6])
        gcl = sorted(K.cl_g.get(g, ()))
        rows.append([g, (", ".join(K.nm(x) for x in gcl[:8]) + (f" (+{len(gcl) - 8})" if len(gcl) > 8 else ""))
                     or "none", kcl or "none",
                     ", ".join(K.nm(x) for x in pcl[:8]) + (f" (+{len(pcl) - 8})" if len(pcl) > 8 else ""),
                     " / ".join("–" if v is None else str(v) for v in kap.values())])
    md = ("The network's committed structure on each whole group (unit G for the group, unit K for each companion's "
          "report; the full lists are in the case data).\n\n"
          + table(["group", "first splits of the group", "first splits by companion (the six largest reports)",
                   "partial common links", "independent lines: all / above matrūk / ṣadūq up / thiqa up"], rows))
    return data, md


def sec_hub(K: Case) -> tuple[dict, str]:
    if not K.hub:
        return {}, ""
    data, lines = {}, []
    tot = len(K.path)
    for h in sorted(K.hub):
        through = K.chains_through({h})
        st = K.students(h)
        teach = Counter(p[p.index(h) - 1] for s, p in K.path.items() if h in p and p.index(h) > 0)
        roles = []
        for (g, cp), v in K.cl_k.items():
            if h in v:
                roles.append(f"first split of {K.nm(cp)}'s report in group {g}")
        for g, v in K.cl_g.items():
            if h in v:
                roles.append(f"first split of group {g}")
        for g in K.rec.index:
            v = K.rec.at[g, "pcl_k2"]
            if v is not None and f"r{h}" in list(v):
                roles.append(f"partial common link in group {g}")
        data[h] = {"chains": len(through), "share": len(through) / tot if tot else None, "students": len(st),
                   "students_with_two_chains": sum(1 for n in st.values() if n >= 2),
                   "teachers": {int(t): n for t, n in teach.most_common()}, "roles": roles}
        lines.append(f"- **{K.label(h)}**: {len(through)} of the report's {tot} chains ({pct(data[h]['share'])}) pass "
                     f"through him, from {len(st)} students ({data[h]['students_with_two_chains']} with two chains "
                     f"or more); his teachers on them: " + ", ".join(f"{K.nm(t)} {n}" for t, n in teach.most_common(4))
                     + ". Our network: " + ("; ".join(roles) if roles else "not a first split, not a partial common link")
                     + ".")
    return data, "\n".join(lines)


def sec_tree(K: Case, dives: dict) -> tuple[dict, str]:
    E, Nn = K.edges()
    cap = int(K.c["tree_nodes"])
    ours = set().union(*K.cl_k.values(), *K.cl_g.values()) if (K.cl_k or K.cl_g) else set()
    pcl = set()
    for g in K.rec.index:
        v = K.rec.at[g, "pcl_k2"]
        pcl |= {int(str(x)[1:]) for x in (v if v is not None else []) if str(x).startswith("r")}
    via = {r for d in (dives or {}).get("routes", []) if d.get("ref") is not None for r in d.get("via_ids", [])}
    core_ = (K.hub | via) & set(Nn)
    forced = core_ | set(sorted(ours & set(Nn), key=lambda v: (-Nn[v], v))[:cap // 2])
    named = sorted((v for v in Nn if v > 0 or v == ROOT_NODE), key=lambda v: (-Nn[v], v))
    k = 2
    for k in sorted({max(2, Nn[v]) for v in named} | {2}):
        if len({v for v in named if Nn[v] >= k} | forced) <= cap:
            break
    keep = {v for v in named if Nn[v] >= k} | forced | {ROOT_NODE}
    parent = {}
    for (u, v), n in E.items():
        if v not in parent or n > E[(parent[v], v)]:
            parent[v] = u
    for v in list(keep):
        while v in parent and parent[v] not in keep:
            keep.add(parent[v])
            v = parent[v]
    shown = {(u, v): n for (u, v), n in E.items() if u in keep and v in keep and (n >= k or parent.get(v) == u)}
    # the edges into a narrator who is drawn come from his strongest teacher at least
    lines = ["```mermaid", "flowchart TD"]

    def nid(v):
        return "P" if v == ROOT_NODE else (f"r{v}" if v > 0 else f"g{-v}")
    for v in sorted(keep, key=lambda v: (-Nn[v], v)):
        lab = f"{K.nm(v)}<br/>{Nn[v]}"
        lines.append(f'  {nid(v)}["{lab}"]')
    for (u, v), n in sorted(shown.items(), key=lambda kv: -kv[1]):
        lines.append(f"  {nid(u)} -->|{n}| {nid(v)}")
    cls = {"hub": K.hub & keep, "cl": (ours - K.hub) & keep, "pcl": (pcl - ours - K.hub) & keep,
           "dive": (via - K.hub - ours) & keep}
    lines += ["  classDef hub fill:#f4d58d,stroke:#8a6d1d,stroke-width:2px",
              "  classDef cl fill:#9fd3c7,stroke:#1f6f5c,stroke-width:2px",
              "  classDef pcl fill:#d8eee8,stroke:#1f6f5c",
              "  classDef dive fill:#f2b8b5,stroke:#8c2f2b"]
    for c, vs in cls.items():
        if vs:
            lines.append(f"  class {','.join(nid(v) for v in sorted(vs))} {c}")
    lines.append("```")
    key = ("Each box: a narrator and the number of the report's chains through him; each arrow: the chains from "
           "teacher to student. Yellow: the study's hub. Green: the first splits (by companion or group). Pale "
           "green: our partial common links. Red: the figures of the routes the study calls dives. Only narrators "
           f"with {k} chains or more are drawn, with the hub and the dives' figures always and the first splits "
           f"(the {len((ours & keep))} with the most chains of {len(ours & set(Nn))}); the full edge list is in the "
           "case data.")
    data = {"min_chains": k, "nodes": len(keep), "edges_drawn": len(shown), "edges_all": len(E),
            "edge_list": [[int(u), int(v), int(n)] for (u, v), n in sorted(E.items(), key=lambda kv: -kv[1])]}
    return data, "\n".join(lines) + "\n\n" + key


def sec_claims(K: Case) -> tuple[dict, str]:
    """T7's comparison (a study's encoded conclusions), recomputed here; T7's committed result is not touched."""
    if "conclusions" not in K.st:
        return {}, ""
    a = R.assess(K.st, K.ctx, K.gs)
    cl = a["common_links"]
    rows = []
    what = {"hub": "the hub (a common link)", "cl": "a common link", "pcl": "a partial common link",
            "not_cl": "not a common source"}
    ours = set(cl["ours"])
    pcl = set()
    for g in K.rec.index:
        v = K.rec.at[g, "pcl_k2"]
        pcl |= {int(str(x)[1:]) for x in (v if v is not None else []) if str(x).startswith("r")}
    for kind in ("hub", "cl", "pcl", "not_cl"):
        for r in cl[kind]:
            ids = r["rawi_ids"]
            st = []
            for i in ids:
                s = "first split" if i in ours else ("partial common link" if i in pcl else "neither")
                st.append(f"{K.nm(i)}: {s}")
            agree = {True: "agree", False: "part", None: "not found"}[r["agree"]]
            mine = K.ids(r["name"])

            def status(i):
                return "first split" if i in ours else ("partial common link" if i in pcl else "neither")
            chk = "" if sorted(mine) == sorted(ids) else (
                "the case reads " + ("; ".join(f"{K.label(i)}: {status(i)}" for i in mine) if mine
                                     else "no narrator on the chains"))
            rows.append([what[kind], r["name"], "; ".join(st) or "–", agree, chk])
    md = [table(["the study: who is", "name", "ours (T7's resolution)", "T7", "the case's name check"], rows), ""]
    ag = cl["agree"]
    md.append("Agreement (T7's rule): " + "; ".join(f"{k} {a_}/{b_}" for k, (a_, b_) in ag.items()) + ".")
    data = {"agree": ag, "ours": sorted(ours), "ours_named": {int(i): K.nm(i) for i in ours},
            "hub_is_partial": cl["hub_is_partial"], "kappa_by_group": a["independent_branches"]["our_kappa_by_group"],
            "wording_entries": a["wording"], "dating": a["dating"]}
    return data, "\n".join(md)


def _route_rows(K: Case, items: dict, hub: set) -> list[dict]:
    """The measure on the given items: {cluster_id: [item index]} -> one row per version."""
    rows = []
    for cid, idx in items.items():
        cl = K.cluster(cid)
        for r in cl.score(sorted(set(idx)), frozenset(hub)):
            r["cluster_id"] = cid
            p = cl.paths[r["item"]]
            r["path"] = list(p)
            for side in ("hub", "other"):
                j = r.get(f"nearest_{side}_item")
                if j is not None and j == j:
                    q = cl.paths[int(j)]
                    r[f"nearest_{side}_path"] = list(q)
                    r[f"nearest_{side}_compiler"] = cl.items[int(j)].compiler
            rows.append(r)
    return rows


def _place(x: float, col: str, summ: dict) -> str:
    """Where a value falls among the committed corpus quantiles (reports/cases/borrowing.json): its percentile among
    the non-dives and among the dives."""
    if x is None or x != x:
        return "–"
    out = []
    for k, lab in (("non_dive", "non-dives"), ("dive", "dives")):
        q = summ["corpus"][k][f"{col}_quantiles"]
        qs = sorted((float(a), float(b)) for a, b in q.items())
        if x < qs[0][1]:
            out.append(f"{lab} <p{int(100 * qs[0][0])}")
        elif x > qs[-1][1]:
            out.append(f"{lab} >p{int(100 * qs[-1][0])}")
        else:
            pp = float(np.interp(x, [b for _, b in qs], [a for a, _ in qs]))
            out.append(f"{lab} p{int(round(100 * pp))}")
    return " · ".join(out)


def _route_summary(K: Case, name: str, rows: list[dict], chains: int, src_ids: set, cut: float, summ: dict,
                   r2: dict) -> dict:
    rd = [B.read_version(r["D_hub"], cut) for r in rows]
    d = np.asarray([r["delta"] for r in rows], float)
    dn = np.asarray([r["delta_nearest"] for r in rows], float)
    near_src = None
    if src_ids:
        hits = []
        for r in rows:
            h, o = r.get("nearest_hub"), r.get("nearest_other")
            side = "hub" if (o is None or o != o or (h == h and h is not None and h >= o)) else "other"
            q = r.get(f"nearest_{side}_path")
            if q:
                hits.append(bool(src_ids & set(q)))
        near_src = (sum(hits), len(hits))
    hub_line = Counter()
    for r in rows:
        q = r.get("nearest_hub_path")
        if q:
            h = [x for x in q if x in K.hub]
            if h:
                k = q.index(h[0])
                hub_line[q[k + 1] if k + 1 < len(q) else 0] += 1
    flagged_r2 = [r2.get(int(r["version_id"])) for r in rows]
    return {"route": name, "chains": chains, "versions": len(rows),
            "scored": sum(x != "no_reading" for x in rd), "readings": dict(Counter(rd)),
            "route_reading": B.read_route(rd),
            "delta_median": float(np.nanmedian(d)) if np.isfinite(d).any() else None,
            "delta_nearest_median": float(np.nanmedian(dn)) if np.isfinite(dn).any() else None,
            "delta_place": _place(float(np.nanmedian(d)) if np.isfinite(d).any() else None, "delta", summ),
            "nearest_from_study_source": near_src,
            "nearest_hub_line": {int(k): n for k, n in hub_line.most_common()},
            "round2_flagged": sum(1 for x in flagged_r2 if x), "round2_scored": sum(1 for x in flagged_r2 if x is not None)}


def _round2_flags(vids: list[int]) -> dict:
    p = paths.OUT_DIR / "wording2" / "versions.parquet"
    if not p.exists() or not vids:
        return {}
    v = pq.read_table(p, columns=["version_id", "flagged"], filters=[("version_id", "in", sorted(set(vids)))])
    v = v.to_pandas()
    return {int(a): bool(b) for a, b in v.groupby("version_id")["flagged"].any().items()}


def _why(K: Case, chains: set, scored: set) -> dict:
    """The versions on these chains and why those the measure did not score were left out (round 1's evidence)."""
    comp_of = K.units.groupby("version_id")["companion"].apply(lambda x: {str(c) for c in x}).to_dict()
    why = Counter()
    for vid, cs, kind, copy in zip(K.texts["version_id"], K.texts["chains"], K.texts["kind"], K.texts["copy_of"]):
        if cs is None or not (chains & {int(c) for c in cs}):
            continue
        vid = int(vid)
        if vid in scored:
            why["scored"] += 1
        elif copy == copy and copy is not None:
            why["book copy"] += 1
        elif kind in core.NO_WORDS:
            why["no words of its own"] += 1
        elif kind in core.ASSERTED:
            why["«مثله» (its target's words)"] += 1
        elif not any(c.isdigit() for c in comp_of.get(vid, set())):
            why["no named companion (mursal or unnamed)"] += 1
        else:
            why["no branch of its own where it meets the hub, or no chain for the companion"] += 1
    return dict(why)


def borrowing_summary() -> dict:
    return json.loads((REPORTS / "borrowing.json").read_text(encoding="utf-8"))


def sec_dives(K: Case) -> tuple[dict, str]:
    """Borrowing per dive: each route the study calls a dive (`dives`), or every route around the hub (`bypassing`)."""
    if not K.hub or not (K.case.get("dives") or K.case.get("bypassing")):
        return {}, ""
    summ = borrowing_summary()
    cut = B.m3()
    routes = []
    if K.case.get("dives"):
        for d in K.case["dives"]:
            via = set(K.ids(d["via"]))
            src = {i for n in d.get("from", []) for i in K.ids(n)}
            items = defaultdict(list)
            for cid in K.clusters:
                cl = K.cluster(cid)
                for i, p in enumerate(cl.pathset):
                    if via & p and not (K.hub & p) and int(cl.vid[i]) in K.report_vids:
                        items[cid].append(i)
            chains = [s for s, p in K.path.items() if via & set(p) and not (K.hub & set(p))]
            routes.append((d["via"], via, src, items, len(chains), d.get("ref")))
    else:
        by = defaultdict(lambda: defaultdict(list))
        for cid in K.clusters:
            cl = K.cluster(cid)
            for i, p in enumerate(cl.pathset):
                if not (K.hub & p) and len(cl.paths[i]) >= 3 and int(cl.vid[i]) in K.report_vids:
                    by[None][cid].append(i)
        rows = _route_rows(K, by[None], K.hub)
        group = defaultdict(list)
        for r in rows:
            group[(r["meet"], r["own_top"])].append(r)
        for (m, top), rr in sorted(group.items(), key=lambda kv: -len(kv[1])):
            name = f"{K.nm(top) if top is not None else '(none)'} from {K.nm(m)}"
            routes.append((name, {top} if top is not None else set(), set(), None, None, None, rr))
    out, md_rows = [], []
    r2 = _round2_flags([int(v) for v in K.units["version_id"]])
    for rt in routes:
        if len(rt) == 6:
            name, via, src, items, nch, ref = rt
            rows = _route_rows(K, items, K.hub)
        else:
            name, via, src, items, nch, ref, rows = rt
            nch = len({tuple(r["path"]) for r in rows})
        s = _route_summary(K, name, rows, nch, src, cut, summ, r2)
        if items is not None:
            chs = {sd for sd, pth in K.path.items() if via & set(pth) and not (K.hub & set(pth))}
            s["versions_why"] = _why(K, chs, {int(r["version_id"]) for r in rows
                                              if B.read_version(r["D_hub"], cut) != "no_reading"})
        s.update(via_ids=sorted(via), from_ids=sorted(src), ref=ref,
                 rows=[{k: v for k, v in r.items() if k not in ("item",)} for r in rows])
        out.append(s)
        ns = s["nearest_from_study_source"]
        md_rows.append([
            name, s["chains"], s["versions"], s["scored"],
            ", ".join(f"{k} {v}" for k, v in sorted(s["readings"].items())) or "–",
            f"**{s['route_reading'].replace('_', ' ')}**", f3(s["delta_median"]), s["delta_place"],
            (f"{ns[0]} of {ns[1]}" if ns else "–"),
            "; ".join(f"{k} {v}" for k, v in sorted(s.get("versions_why", {}).items(), key=lambda kv: -kv[1])
                      if k != "scored") or "–",
            ", ".join(f"{K.nm(k) if k else '(book)'} {n}" for k, n in list(s["nearest_hub_line"].items())[:3]) or "–",
            f"{s['round2_flagged']} of {s['round2_scored']}"])
    head = ["route", "chains", "versions", "scored", "versions read", "route reads", "delta (median)",
            "delta's percentile in the corpus", "nearest version through the study's source",
            "the route's other versions: why unscored",
            "nearest hub version's line", "round 2's own flag"]
    ip, bb = summ["instrument_power"], summ["bench"]
    note = (f"> {summ['reading']}\n\n"
            f"The reading is round 2's flag (D_hub ≥ m3 = {cut:.3f}) at the point where the route meets the hub's "
            f"versions; a route reads as most of its scored versions do. The instrument found {ip['detected']} of "
            f"{ip['planted']} planted dives on its bench ({pct(ip['rate'], 1)}); this rule reads "
            f"{pct(bb['looks_borrowed_of_planted'], 1)} of planted dives as borrowed "
            f"({pct(bb['looks_borrowed_of_with_evidence'], 1)} of those with evidence) and "
            f"{pct(bb['honest_looks_borrowed'], 1)} of honest routes around a hub (reports/cases/borrowing.md). "
            "Delta (similarity to the hub's versions minus similarity to the other lines') is placed against the "
            "corpus and enters no reading. \"Round 2's own flag\": the committed run's per-version score toward any "
            "branch (out/wording2/versions.parquet).")
    reads = Counter(r["route_reading"] for r in out)
    reads = {k: reads.get(k, 0) for k in ("looks_borrowed", "split", "no_sign", "no_reading")}
    return {"routes": out, "m3": cut, "reads": reads, "n_routes": len(out),
            "by_route": {r["route"]: r["route_reading"] for r in out}}, note + "\n\n" + table(head, md_rows)


def sec_critics(K: Case) -> tuple[dict, str]:
    d = paths.OUT_DIR / "ilal"
    if not (d / "cases.parquet").exists():
        return {}, "No ʿilal outputs in this run (out/ilal)."
    named = list(K.case.get("critics", []))
    lk = pd.read_parquet(d / "links.parquet")
    lk = lk[(lk["labelset"] == "final") & lk["group_id"].isin(list(K.gs))]
    cs = pd.read_parquet(d / "cases.parquet")
    cs = cs[cs["labelset"] == "final"].set_index("case_id")
    vd = pd.read_parquet(d / "verdicts.parquet")
    vd = vd[vd["labelset"] == "final"]
    vs = pd.read_parquet(d / "versions.parquet")
    vs = vs[vs["labelset"] == "final"]
    ids = named + [c for c in lk.sort_values("case_id")["case_id"] if c not in named]
    data, parts, rows = {}, [], []
    for cid in ids:
        if cid not in cs.index:
            continue
        c = cs.loc[cid]
        lrow = lk[lk["case_id"] == cid]
        conf = lrow["confidence"].iloc[0] if len(lrow) else "not linked to these groups"
        v = vd[vd["case_id"] == cid]
        w = vs[vs["case_id"] == cid]
        on_report = bool(K.holds(N.normalize_text(str(c["text"]))))
        entry = {"work": c["work"], "citation": c["citation"], "companion": c["companion"], "link": conf,
                 "text_holds_report": on_report,
                 "group": int(lrow["group_id"].iloc[0]) if len(lrow) else None, "text": c["text"],
                 "verdicts": [{"by": b, "outcome": o, "preferred": list(p) if p is not None else [],
                               "rejected": list(r) if r is not None else [], "words": list(ww) if ww is not None else [],
                               "defects": list(df) if df is not None else []}
                              for b, o, p, r, ww, df in zip(v["by"], v["outcome"], v["preferred"], v["rejected"],
                                                             v["words"], v["defects"])],
                 "versions": [{"version": a, "carriers": list(b) if b is not None else [],
                               "route": list(r) if r is not None else [], "form": list(f) if f is not None else []}
                              for a, b, r, f in zip(w["version"], w["carriers"], w["route"], w["form"])]}
        data[cid] = entry
        if cid in named:
            vv = "; ".join(f"{x['version']}: carriers {'، '.join(x['carriers'])}; route {' ← '.join(x['route'])}; "
                           f"{', '.join(x['form'])}" for x in entry["versions"])
            jd = "; ".join(f"{x['by']}: {x['outcome']} {', '.join(x['preferred'])} over {', '.join(x['rejected'])}"
                           f" ({', '.join(x['defects'])})" for x in entry["verdicts"])
            parts.append(f"**{cid}** ({c['work']}; {c['citation']}; linked to group {entry['group']}, "
                         f"{conf})\n\n{bq(c['text'])}\n\n- the versions, as labelled: {vv}\n- the critic: {jd}")
        else:
            first = entry["verdicts"][0] if entry["verdicts"] else {}
            rows.append([cid, c["work"], entry["group"], conf, "yes" if on_report else "no", c["companion"],
                         f"{first.get('by', '')}: {first.get('outcome', '')}" if first else "–",
                         "، ".join(first.get("words", [])[:1]) if first else "–"])
    md = "\n\n".join(parts)
    if rows:
        rows.sort(key=lambda r: (r[4] != "yes", r[0]))
        md += ("\n\nThe other critics' cases linked to the groups (labels `final`; the critic's first words quoted "
               "from the committed source). A linked group can hold other hadiths: \"the report's words\" says whether "
               "the case's own text passes the report's test (config/cases.yaml `case.report`).\n\n"
               + table(["case", "work", "group", "link", "the report's words", "companion named", "the critic",
                        "words"], rows))
    return data, md


def sec_dictionary(K: Case) -> tuple[dict, str]:
    ds = K.case.get("dictionary") or []
    if not ds:
        return {}, ""
    out, parts = [], []
    for q in ds:
        r = Q.quote(q)
        out.append({"about": q["about"], "text": r["text"], "citation": r["citation"]})
        parts.append(bq(f"«{r['text']}»") + f"  \n> — {r['citation']}")
    return {"entries": out}, "\n\n".join(parts)


def _signature(text: str, numbers: dict) -> tuple:
    toks = [t[1:] if len(t) > 2 and t[0] in "وفبل" and t[1:] in numbers["_all"] else t for t in (text or "").split()]
    got, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t in numbers["18"]["first"] and i + 1 < len(toks) and toks[i + 1] in numbers["18"]["then"]:
            got.append(18)
            i += 2
            continue
        for n, ws in numbers["_single"].items():
            if t in ws:
                got.append(n)
                break
        i += 1
    return tuple(got)


def _numbers(K: Case | None = None) -> dict:
    c = (K.c if K is not None else cfg())["numbers"]
    single = {int(k): set(v) for k, v in c.items() if isinstance(v, list)}
    out = {"_single": single, "18": {"first": set(c["18"]["first"]), "then": set(c["18"]["then"])}}
    out["_all"] = set().union(*single.values(), out["18"]["first"], out["18"]["then"])
    return out


def sec_wording(K: Case) -> tuple[dict, str]:
    w = K.case.get("wording")
    if not w:
        return {}, ""
    nums = _numbers(K)
    t = K.texts[~K.texts["kind"].isin(sorted(core.NO_WORDS | core.ASSERTED)) & K.texts["copy_of"].isna()]
    sig = {}
    for vid, txt in zip(t["version_id"], t["cmp_text"]):
        s = _signature(txt, nums)
        if s:
            sig[int(vid)] = "/".join(map(str, sorted(set(s), key=s.index)))
    chains_of = {int(v): list(c) for v, c in zip(t["version_id"], t["chains"]) if c is not None}
    line = {}
    hub_st = set()
    for h in K.hub:
        hub_st |= set(K.students(h))
    for v in sig:
        ls = set()
        for s in chains_of.get(v, []):
            p = K.path.get(int(s))
            if not p:
                continue
            hh = [x for x in p if x in K.hub]
            if hh:
                k = p.index(hh[0])
                ls.add(("hub", p[k + 1] if k + 1 < len(p) else 0))
            else:
                ls.add(("other", p[2] if len(p) > 2 else p[-1]))
        line[v] = ls
    by = defaultdict(Counter)
    for v, s in sig.items():
        for ls in line.get(v, ()):
            by[ls][s] += 1
    rows = []
    for (kind, r), cnt in sorted(by.items(), key=lambda kv: -sum(kv[1].values())):
        who = (f"{K.nm(r)} (from the hub)" if kind == "hub" else f"{K.nm(r)} (not through the hub)")
        rows.append([who, sum(cnt.values()), ", ".join(f"{s} ×{n}" for s, n in cnt.most_common())])
    forms, at_fig = [], {}
    for f in w.get("forms", []):
        want = "/".join(str(x) for x in (f.get("married", []) + ([f["consummated"]] if "consummated" in f else [])
                                         + ([f["died"]] if "died" in f else [])))
        forms.append({"form": want, "at": f.get("at", []), "note": f.get("note")})
        for n in f.get("at", []):
            at_fig.setdefault(n, []).append(want)
    frows, figs = [], []
    for n, fs in at_fig.items():
        ids = set(K.ids(n))
        own = ids if ids & K.hub else None        # a figure other than the hub: his versions not through the hub
        cnt = Counter()
        for v, sg in sig.items():
            if any(ids & set(K.path.get(int(c), ())) and (own is not None or not (K.hub & set(K.path.get(int(c), ()))))
                   for c in chains_of.get(v, [])):
                cnt[sg] += 1
        figs.append({"figure": n, "ids": sorted(ids), "forms": fs, "ours": dict(cnt)})
        frows.append([n + ("" if own is not None or not ids else " (not through the hub)"), ", ".join(fs),
                      ", ".join(f"{a} ×{b}" for a, b in cnt.most_common()) or ("not on the report's chains" if not ids
                                                                              else "no version with an age")])
    rare = [x for x in forms if not x["at"]]
    for x in rare:
        n = sum(1 for sg in sig.values() if x["form"] in sg.split("/"))
        frows.append([f"(the form {x['form']} anywhere)", x["form"], f"{n} versions" if n else "none found"])
    md = ("The ages each version gives (married at, consummated at, the Prophet's death; in the order the text gives "
          "them), read from its words (config/cases.yaml `numbers`), by the line it comes down: the hub's student it "
          "passes through, or, for a line not through the hub, the narrator below the companion. A version counts "
          "once in each line its chains come down. Book copies are left out.\n\n"
          + table(["line", "versions with an age", "the ages given"], rows[:25])
          + "\n\nEach figure the study names for a form, with the ages our versions through him give (for a figure "
          "other than the hub, his versions not through the hub):\n\n"
          + table(["figure", "the study's forms at him", "our versions through him"], frows))
    return {"signatures": {str(k): v for k, v in sig.items()},
            "by_line": [{"line": k, "via": int(r), "ages": dict(c)} for (k, r), c in by.items()],
            "forms": forms, "figures": figs}, md


def sec_dating(K: Case, dives: dict) -> tuple[dict, str]:
    """Lines: each of the hub's students with two chains or more, each route the study calls a dive (its chains not
    through the hub), and each companion where there are several."""
    br = []
    for h in sorted(K.hub):
        for s, n in K.students(h).most_common():
            if n >= 2:
                br.append((f"{K.nm(h)} → {K.nm(s)}", {h}, {s}, False, "hub"))
    for d in dives.get("routes", []) if dives else []:
        if d.get("via_ids") and d.get("ref") is not None:
            br.append((f"{d['route']} (not through the hub)", set(d["via_ids"]), None, True, "route"))
    comps = Counter(p[1] for p in K.path.values() if len(p) > 1 and p[1] > 0)
    if len(comps) > 1:
        for cpn, _ in comps.most_common(20):
            br.append((f"{K.nm(cpn)} (top of the chain)", {cpn}, None, False, "top"))
    rows, data = [], []
    for name, need, nxt, no_hub, kind in br:
        ss = []
        for s, p in K.path.items():
            if not (need & set(p)) or (no_hub and K.hub & set(p)):
                continue
            if nxt is not None:
                k = next(i for i, x in enumerate(p) if x in need)
                if not (k + 1 < len(p) and p[k + 1] in nxt):
                    continue
            ss.append(s)
        ys = [(K.first[s], s) for s in ss if s in K.first]
        if not ys:
            data.append({"line": name, "kind": kind, "chains": len(ss), "first_written": None})
            rows.append([name, len(ss), "–", "–"])
            continue
        y, s = min(ys)
        data.append({"line": name, "kind": kind, "chains": len(ss), "first_written": int(y),
                     "book": K.book_name.get(K.book.get(s))})
        rows.append([name, len(ss), int(y), K.book_name.get(K.book.get(s), "–")])
    md = ("The first-written date of each line: the earliest year a book holding one of its chains was compiled "
          "(network chains, `first_written`; the compiler's death year, config/books.yaml). It bounds the line from "
          "above: the line existed by then.\n\n" + table(["line", "chains", "first written (AH)", "in"], rows))
    def first(kind):
        ys = [d for d in data if d["kind"] == kind and d["first_written"] is not None]
        return min(ys, key=lambda d: d["first_written"]) if ys else None
    return {"lines": data, "earliest_hub_line": first("hub"), "earliest_route": first("route")}, md


def sec_geography(K: Case, dives: dict) -> tuple[dict, str]:
    g = K.case.get("geography")
    if not g or not K.hub:
        return {}, ""
    label = {}
    for x in g.get("places", []) + g.get("hub_madinan_students", []):
        for i in K.ids(x["name"]):
            label[i] = x["place"]
    hs = Counter()
    for h in K.hub:
        hs.update(K.students(h))
    rows, data = [], {"hub_students": [], "dive_carriers": []}
    reg_ch, reg_n, only_n, only_ch = Counter(), Counter(), Counter(), Counter()
    for s, n in hs.most_common():
        pl = K.place(s)
        for r in pl["regions"] or ["unknown"]:
            reg_ch[r] += n
            reg_n[r] += 1
        if len(pl["regions"]) == 1:
            only_n[pl["regions"][0]] += 1
            only_ch[pl["regions"][0]] += n
        data["hub_students"].append({"rawi_id": int(s), "chains": n, **pl, "study": label.get(s)})
        if n >= 2 or s in label:
            rows.append([K.label(s), n, pl["residence"] or "–", pl["nisba"] or "–", ", ".join(pl["regions"]) or "unknown",
                         label.get(s, "")])
    drow = []
    for d in dives.get("routes", []) if dives else []:
        if d.get("ref") is None:
            continue
        for v in d.get("via_ids", []):
            pl = K.place(v)
            st = Counter()
            for p in K.path.values():
                if v in p and not (K.hub & set(p)):
                    k = p.index(v)
                    if k + 1 < len(p) and p[k + 1] > 0:
                        st[p[k + 1]] += 1
            carriers = [(c, K.place(c)) for c, _ in st.most_common(4)]
            data["dive_carriers"].append({"route": d["route"], "via": int(v), **pl, "study": label.get(v),
                                          "students": [{"rawi_id": int(c), **p} for c, p in carriers]})
            drow.append([d["route"], K.label(v), pl["residence"] or "–", label.get(v, ""),
                         "; ".join(f"{K.nm(c)}: {p['residence'] or '–'}" for c, p in carriers) or "–"])
    tot_n, tot_c = sum(hs.values()), len(hs)
    data["regions_by_students"] = dict(reg_n)
    data["regions_by_chains"] = dict(reg_ch)
    data["one_region_students"] = dict(only_n)
    data["one_region_chains"] = dict(only_ch)
    data["students"], data["chains"] = tot_c, tot_n
    summary = (f"The hub's {tot_c} students on the report's chains ({tot_n} chains), by the residence and the place "
               "nisbas our narrator table gives them (a man may have several): "
               + "; ".join(f"{k}: {reg_n[k]} of {tot_c} students, {reg_ch[k]} of {tot_n} chains"
                           for k in sorted(reg_n, key=lambda k: -reg_n[k])) + ". In one region only: "
               + "; ".join(f"{k} {only_n[k]} students ({only_ch[k]} chains)"
                           for k in sorted(only_n, key=lambda k: -only_n[k])) + ". The table lists those with two "
               "chains or more and those the study places.")
    md = (f"The study: {' '.join(g['claim'].split())}\n\n{summary}\n\n"
          + table(["the hub's student", "chains", "residence (rawis.iqama)", "nisbas", "region", "the study's place"],
                  rows)
          + "\n\nThe routes the study calls dives: the figure and the students who carry his version here.\n\n"
          + table(["route", "figure", "residence", "the study's place", "his students on the route: residence"], drow))
    return data, md


# ---- classical claims

def sec_quoted(K: Case, key: str) -> str:
    b = K.case.get(key) or {}
    qs = b.get("quotes", []) if isinstance(b, dict) else []
    return "\n\n".join(quote_md(q) for q in qs)


def sec_single_line(K: Case) -> tuple[dict, str]:
    b = K.case.get("single_line")
    if not b:
        return {}, ""
    comp_ids = set(K.ids(K.st["hadith"].get("companion")))
    base = [s for s, p in K.path.items() if not comp_ids or (len(p) > 1 and p[1] in comp_ids)]
    rows, data = [], []
    for name in b["names"]:
        ids = set(K.ids(name))
        th = [s for s in base if ids & set(K.path[s])]
        st = Counter()
        for s in th:
            p = K.path[s]
            k = next(i for i, x in enumerate(p) if x in ids)
            if k + 1 < len(p) and p[k + 1] > 0:
                st[p[k + 1]] += 1
        data.append({"name": name, "ids": sorted(ids), "chains": len(th), "share": len(th) / len(base) if base else None,
                     "students": len(st), "students_two_chains": sum(1 for n in st.values() if n >= 2),
                     "top": {int(k): n for k, n in st.most_common(5)}})
        rows.append([name, ", ".join(map(str, sorted(ids))) or "not found", len(th), pct(data[-1]["share"]), len(st),
                     data[-1]["students_two_chains"], ", ".join(f"{K.nm(k)} {n}" for k, n in st.most_common(3))])
    md = (sec_quoted(K, "single_line") + "\n\nOur chains of the companion's report, step by step down the line the "
          "account names:\n\n" + table(["step", "ids", "chains through him", "share of the report's chains",
                                        "students", "with two chains or more", "largest"], rows))
    return {"steps": data, "report_chains": len(base)}, md


def sec_hub_students(K: Case) -> tuple[dict, str]:
    b = K.case.get("hub_students")
    if not b or not K.hub:
        return {}, ""
    st = Counter()
    for h in K.hub:
        st.update(K.students(h))
    rows = [[x["by"], ("more than " if x.get("more_than") else "fewer than " if x.get("fewer_than") else "")
             + str(x["n"])] for x in b["counts"]]
    rows.append(["our chains of the report", f"{len(st)} students, {sum(1 for n in st.values() if n >= 2)} with two "
                                              f"chains or more, on {sum(st.values())} chains"])
    md = sec_quoted(K, "hub_students") + "\n\n" + table(["who counts", "students of the hub"], rows)
    return {"ours_students": len(st), "ours_two": sum(1 for n in st.values() if n >= 2), "ours_chains": sum(st.values()),
            "counts": b["counts"]}, md


def sec_named_steps(K: Case) -> tuple[dict, str]:
    b = K.case.get("bypassing")
    if not b or not b.get("named"):
        return {}, ""
    rows, data = [], []
    for step in b["named"]:
        sid = set(K.ids(step["step"]))
        st = Counter()
        for p in K.path.values():
            for k, x in enumerate(p):
                if x in sid and k + 1 < len(p) and p[k + 1] > 0:
                    st[p[k + 1]] += 1
        found = []
        for n in step["names"]:
            ids = set(K.ids(n))
            got = {i: st[i] for i in ids if st.get(i)}
            found.append({"name": n, "ids": sorted(ids), "on_our_chains_below_step": got})
        data.append({"step": step["step"], "our_students": {int(k): v for k, v in st.most_common()}, "named": found})
        rows.append([step["step"], len(st), ", ".join(f"{x['name']}" + (f" ({sum(x['on_our_chains_below_step'].values())})"
                                                                         if x["on_our_chains_below_step"] else " (–)")
                                                       for x in found)])
    md = (sec_quoted(K, "bypassing") + "\n\nThe students Ibn Manda names at each step, and whether our chains have "
          "them below that step (chains in brackets; – none):\n\n"
          + table(["step", "our students at this step", "the named students on our chains"], rows))
    return {"steps": data}, md


def sec_companions(K: Case) -> tuple[dict, str]:
    comps = Counter(p[1] for p in K.path.values() if len(p) > 1)
    named_c = {c: n for c, n in comps.items() if c > 0}
    data = {"companions": len(named_c), "chains": sum(comps.values()),
            "by_companion": {int(c): n for c, n in comps.most_common()},
            "unnamed_top_chains": sum(n for c, n in comps.items() if c <= 0)}
    lines = [f"Our chains of the report start from {len(named_c)} named figures at the top (companions, and any "
             f"successor whose chain stops at him), on {sum(named_c.values())} chains."]
    oc = K.case.get("other_companions")
    if oc:
        rows = []
        for n in oc.get("in_wording", []):
            ids = set(K.ids(n))
            rows.append([n, ", ".join(map(str, sorted(ids))) or "not on the report's chains",
                         sum(comps.get(i, 0) for i in ids)])
        lines += ["", sec_quoted(K, "other_companions"), "", table(["companion the account names", "ids",
                                                                    "our chains from him"], rows)]
        data["named"] = rows
    lines += ["", table(["companion", "chains"], [[K.label(c), n] for c, n in comps.most_common(25)])]
    return data, "\n".join(lines)


def sec_counts(K: Case) -> tuple[dict, str]:
    b = K.case.get("counts")
    if not b:
        return {}, ""
    comps = Counter(p[1] for p in K.path.values() if len(p) > 1 and p[1] > 0)
    rows = [[x["by"], ("about " if x.get("about") else "more than " if x.get("more_than") else "") + str(x["n"]),
             x["of"]] for x in b]
    rows.append(["our chains of the report", str(len(comps)), "named figures at the top of a chain"])
    by_g = {}
    for g in sorted(K.gs, key=lambda g: -K.gs[g]):
        c = Counter(K.path[s][1] for s, gg in K.group_of_sanad.items() if gg == g and s in K.path
                    and len(K.path[s]) > 1 and K.path[s][1] > 0)
        by_g[g] = len(c)
    u = pd.read_parquet(paths.OUT_DIR / "network" / "units.parquet")
    u = u[(u["unit"] == "G") & u["group_id"].isin(list(K.gs))].sort_values("group_id")
    hz = [c.split("_", 1)[1] for c in u.columns if c.startswith("companions_")]
    hrows, trows = [], []
    for _, r in u.iterrows():
        hrows.append([int(r["group_id"])] + [r.get(f"companions_{y}") for y in hz])
        trows.append([int(r["group_id"])] + [r.get(f"k_{t}_all") for t in ("all", "above_matruk", "saduq_up",
                                                                           "thiqa_up")])
    ours_h = {}
    for y in hz:
        lim = float("inf") if y == "all" else float(y)
        ours_h[y] = len({p[1] for sd, p in K.path.items() if len(p) > 1 and p[1] > 0
                         and K.first.get(sd) is not None and K.first[sd] <= lim})
    two = sum(1 for n in comps.values() if n >= 2)
    sah = {p[1] for sd, p in K.path.items() if len(p) > 1 and p[1] > 0 and K.book.get(sd) in SAHIHAYN}
    md = ("\n\n".join(quote_md(x["quote"]) for x in b) + "\n\n" + table(["who counts", "number", "of what"], rows)
          + "\n\nOur named figures at the top, by group: " + ", ".join(f"group {g} {n}" for g, n in by_g.items())
          + f". {two} of the {len(comps)} have two chains or more; {len(sah)} have a chain in the two Ṣaḥīḥs."
          + "\n\nNamed figures at the top of the report's chains with a dated chain by each horizon (a chain is dated "
          "by its book's first-written year):\n\n" + table([f"by {y}" for y in hz], [[ours_h[y] for y in hz]])
          + "\n\nThe network's count on each whole group (unit G, `companions_<year>`; a group can hold other "
          "hadiths, as 167 holds the farewell sermon):\n\n" + table(["group"] + [f"by {y}" for y in hz], hrows)
          + "\n\nIndependent lines on each whole group (vertex-disjoint routes from the Prophet to the books, network "
          "unit G, every dated chain) at each threshold of the narrators allowed on them:\n\n"
          + table(["group", "all", "above matrūk", "ṣadūq and up", "thiqa and up"], trows))
    return {"ours": len(comps), "ours_two_chains": two, "ours_sahihayn": len(sah), "ours_by_horizon": ours_h,
            "by_group": by_g, "horizons": hz, "by_horizon": hrows, "by_threshold": trows}, md


def sec_convergence(K: Case) -> tuple[dict, str]:
    """Where each companion's chains of the report converge: the network's first splits of his report (unit K) and
    the share of his chains through them, and the narrator below him who carries most of them."""
    if not K.case.get("counts"):
        return {}, ""
    comps = Counter(p[1] for p in K.path.values() if len(p) > 1 and p[1] > 0)
    rows, data = [], []
    for cp, n in comps.most_common():
        if n < 5:
            break
        mine = [p for p in K.path.values() if len(p) > 1 and p[1] == cp]
        cls = set().union(*[K.cl_k.get((g, cp), set()) for g in K.gs])
        low = cls - {cp}
        thr = sum(1 for p in mine if low & set(p[2:]))
        below = Counter(x for p in mine for x in set(p[2:]) if x > 0)
        top, k = below.most_common(1)[0] if below else (None, 0)
        data.append({"companion": int(cp), "chains": n, "common_links": sorted(cls), "at_companion": cp in cls,
                     "through_lower_cl": thr, "largest_below": int(top) if top else None, "largest_below_chains": k})
        rows.append([K.label(cp), n, "yes" if cp in cls else "no", ", ".join(K.nm(x) for x in sorted(low)) or "–",
                     f"{thr} ({pct(thr / n)})" if low else "–", f"{K.nm(top)} {k} ({pct(k / n)})" if top else "–"])
    md = ("Where each companion's chains of the report converge (companions with five chains or more), by the network's "
          "first splits of his report (unit K, `base`, on its group). The companion is the first split of his own report "
          "when two or more of his students carry it on lines that do not meet below him; a first split below him is a "
          "narrator at whom his lines meet. The last column is the narrator below him who carries most of his chains.\n\n"
          + table(["companion", "chains", "he is the first split of his report", "first splits below him",
                   "his chains through them", "the narrator below him with most of them"], rows))
    at = sum(1 for d in data if d["at_companion"])
    return {"companions": data, "converge_at_companion": at, "converge_below_only": len(data) - at,
            "n": len(data)}, md


def sec_sound(K: Case) -> tuple[dict, str]:
    b = K.case.get("sound")
    if not b:
        return {}, ""
    rows, data = [], []
    for kind, names in (("in the two Ṣaḥīḥs", b.get("sahihayn", [])), ("sound, outside them", b.get("sound_outside", []))):
        for n in names:
            ids = set(K.ids(n))
            ch = [s for s, p in K.path.items() if len(p) > 1 and p[1] in ids]
            sah = Counter(SAHIHAYN[K.book[s]] for s in ch if K.book.get(s) in SAHIHAYN)
            data.append({"name": n, "kind": kind, "ids": sorted(ids), "chains": len(ch), "sahihayn": dict(sah)})
            rows.append([kind, n, ", ".join(map(str, sorted(ids))) or "not found", len(ch),
                         ", ".join(f"{k} {v}" for k, v in sah.items()) or "none"])
    md = sec_quoted(K, "sound") + "\n\n" + table(["Ibn Ḥajar lists", "companion", "ids", "our chains from him",
                                                  "of them in the two Ṣaḥīḥs (our books 1, 2)"], rows)
    return {"named": data}, md


def sec_pending(K: Case) -> tuple[dict, str]:
    ps = K.case.get("pending") or []
    if not ps:
        return {}, ""
    return {"pending": ps}, "\n".join(f"- {p['who']}, {p['work']}: {p['claims']} (waiting for the text)." for p in ps)


def _figures(K: Case, dives: dict) -> list[tuple[str, set]]:
    """The figures a case's claims name: the hub, each dive's figure, the steps of a single line, the companions an
    account names, and our largest companions."""
    out, seen = [], set()

    def add(label, ids):
        ids = {int(i) for i in ids if i is not None and int(i) > 0}
        key = frozenset(ids)
        if ids and key not in seen:
            seen.add(key)
            out.append((label, ids))
    for h in sorted(K.hub):
        add(f"{K.nm(h)} (the hub)", {h})
    for d in (dives or {}).get("routes", []):
        if d.get("ref") is not None:
            add(f"{d.get('route')} (route)", d.get("via_ids", []))
    for name in (K.case.get("single_line") or {}).get("names", []):
        add(f"{name} (step)", K.ids(name))
    names = list((K.case.get("other_companions") or {}).get("in_wording", []))
    for k in ("sahihayn", "sound_outside"):
        names += (K.case.get("sound") or {}).get(k, [])
    for n in names:
        add(f"{n} (named)", K.ids(n))
    comps = Counter(p[1] for p in K.path.values() if len(p) > 1 and p[1] > 0)
    for c, _ in comps.most_common(10):
        add(f"{K.nm(c)} (top of the chain)", {c})
    return out


def sec_supplemental(K: Case, dives: dict) -> tuple[dict, str]:
    """The chains decoded for unparsed records (`out/chains_extra.parquet`), at high-confidence positions only (D200),
    joined to the case as the critics' mapping joins them (D212): the man settled on the chain, the record's words
    scoring `mapping.extra_text` or more against one of the report's versions, no copy, no repeat of a corpus chain of
    the same record. Every count above is without them; this section gives each with them."""
    from itibar.ilal import mapping as M
    if not ((paths.OUT_DIR / "chains_extra.parquet").exists() and (paths.OUT_DIR / "versions_extra.parquet").exists()):
        return {}, "No supplemental chains in this run."
    figs = _figures(K, dives)
    pivots = set().union(*[ids for _, ids in figs]) if figs else set()
    if not pivots:
        return {}, ""
    W = M.World(set(K.gs), pivots)
    for g in list(W.gv_row):                                     # the report's versions only
        W.gv_row[g] = [i for i in W.gv_row[g] if int(W.g_vid[i]) in K.report_vids]
    bar = float(M.mcfg()["extra_text"])
    seen = {(c.hadith, c.rawis[1:]) for cs in W.chains.values() for c in cs}      # the mapping's repeat test
    rows, data, joined_all = [], [], set()
    for label, ids in figs:
        th = [s for s, p in K.path.items() if ids & set(p)]
        st = Counter()
        for s in th:
            p = K.path[s]
            k = next(i for i, x in enumerate(p) if x in ids)
            if k + 1 < len(p) and p[k + 1] > 0:
                st[p[k + 1]] += 1
        add, new_st = [], Counter()
        for a in ids:
            sc = {}
            for g in sorted({K.group_of_sanad[x] for x, q in K.path.items() if a in q}):   # where he has report chains
                for h, v in W.text_scores(g, a).items():
                    sc[h] = max(sc.get(h, 0.0), v)
            for j in W.extra_at.get(a, ()):
                c = W.extra[j]
                if c.copy or sc.get(c.hadith, 0.0) < bar:
                    continue
                if (c.hadith, c.rawis[1:]) in seen:
                    continue
                i = max(k for k, x in enumerate(c.rawis) if x == a)
                add.append(c.sid)
                if i >= 1 and c.rawis[i - 1] is not None and c.rawis[i - 1] > 0:
                    new_st[c.rawis[i - 1]] += 1
        add = sorted(set(add))
        joined_all.update(add)
        gained = [x for x in new_st if x not in st]
        data.append({"figure": label, "ids": sorted(ids), "chains": len(th), "students": len(st),
                     "supplemental_chains": len(add), "supplemental_ids": add[:200],
                     "students_with": len(set(st) | set(new_st)), "students_added": sorted(int(x) for x in gained)})
        rows.append([label, len(th), len(st), len(add), len(set(st) | set(new_st)),
                     ", ".join(K.nm(x) for x in sorted(gained, key=lambda x: (-new_st[x], x))[:6]) + (
                         f" (+{len(gained) - 6})" if len(gained) > 6 else "") or "–"])
    md = ("The chains decoded for records the corpus left unparsed count here only at positions decoded at high "
          f"confidence (D200, D212): the man settled on the chain, the record's words scoring {bar:g} or more against "
          "one of the report's versions in a group where he has corpus chains, no copy of an earlier book, no repeat of a "
          "corpus chain of the same record. "
          "Every measure above is without them.\n\n"
          + table(["figure", "corpus chains through him", "his students on them", "supplemental chains (settled at him)",
                   "his students with them", "students they add"], rows)
          + f"\n\n{len(joined_all)} supplemental chains join the case in all.")
    return {"figures": data, "chains": len(joined_all), "bar": bar}, md


# ---------------------------------------------------------------- the case

SECTIONS = ["groups", "structure", "hub", "tree", "claims", "single_line", "hub_students", "named_steps",
            "companions", "counts", "convergence", "sound", "dives", "critics", "dictionary", "wording", "dating", "geography",
            "supplemental", "pending"]
TITLES = {"groups": "The meaning groups", "structure": "Our structure on the groups", "hub": "The hub in our network",
          "tree": "The tree", "claims": "The study's claims beside ours (T7's comparison)",
          "single_line": "The single line", "hub_students": "How many took it from the hub",
          "named_steps": "The other students named at each step", "companions": "The companions",
          "counts": "The companion counts", "convergence": "Where the chains converge",
          "sound": "The sound companions",
          "dives": "Borrowing per dive", "critics": "The critics' cases", "dictionary": "The dictionary entries",
          "wording": "The wording map: the ages", "dating": "The first-written date of each line",
          "geography": "The places", "supplemental": "With the supplemental chains (D200)", "pending": "Waiting"}


def build(name: str) -> tuple[dict, dict]:
    K = Case(name)
    data, md = {"study": name, "slug": K.slug, "title": K.case.get("title"), "citation": " ".join(
        K.st.get("citation", "").split()), "groups_found": K.gs, "hub": {int(h): K.nm(h) for h in K.hub}}, {}
    if not K.gs:
        md["groups"] = "No meaning group in this run holds the study's phrases (itibar.ilal.replication.groups_of)."
        return jsonable(data), md
    for s in ("groups", "structure", "hub", "claims", "single_line", "hub_students", "named_steps", "companions",
              "counts", "convergence", "sound", "dives"):
        d, m = globals()[f"sec_{s}"](K)
        data[s], md[s] = d, m
    dv = data.get("dives") or {}
    for s, fn in (("tree", sec_tree), ("dating", sec_dating), ("geography", sec_geography),
                  ("supplemental", sec_supplemental)):
        d, m = fn(K, dv)
        data[s], md[s] = d, m
    for s in ("critics", "dictionary", "wording", "pending"):
        d, m = globals()[f"sec_{s}"](K)
        data[s], md[s] = d, m
    return jsonable(data), md


def _lookup(data: dict, key: str):
    cur = data
    for k in key.split("."):
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        elif isinstance(cur, list) and k.lstrip("-").isdigit():
            cur = cur[int(k)]
        else:
            raise KeyError(f"{{{{{key}}}}}: no {k!r}")
    return cur


def render(data: dict, md: dict, prose: str | None) -> str:
    if prose is None:
        head = [f"# {data['title']}", "", f"Encoding: labels/ilal/replication/{data['study']}.yaml. {data['citation']}",
                "", "## In plain words", "", "(Not written yet: the generated sections follow.)", ""]
        body = []
        for s in SECTIONS:
            if md.get(s):
                body += [f"## {TITLES[s]}", "", f"{{{{> {s}}}}}", ""]
        prose = "\n".join(head + body + ["## What the case cannot show", "", "(Not written yet.)", ""])

    def sub_section(m):
        s = m.group(1)
        return md.get(s) or "(Nothing for this case.)"
    out = re.sub(r"\{\{>\s*(\w+)\s*\}\}", sub_section, prose)

    def sub_value(m):
        v = _lookup(data, m.group(1).strip())
        fmt = m.group(2)
        if fmt == "pct":
            return pct(v)
        if fmt == "f2":
            return f"{v:.2f}"
        if fmt == "f3":
            return f3(v)
        return str(v)
    return re.sub(r"\{\{\s*([\w.\-]+)\s*(?:\|\s*(\w+))?\s*\}\}", sub_value, out)


def _with_catalogue(dest: Path, text: str) -> str:
    # A refresh of the original worked example keeps the full-text comparison.
    if dest.parent == REPORTS and dest.exists():
        marker = "\n## Catalogue comparison"
        _, sep, appendix = dest.read_text(encoding="utf-8").partition(marker)
        if sep:
            text = text.rstrip() + "\n" + sep + appendix
    return text


def write(name: str, out_dir: Path | None = None, skeleton: bool = False) -> Path:
    """The case as markdown and its data as JSON. The prose (src/itibar/cases/prose/<slug>.md) is written for the
    corpus run; `skeleton` leaves it out (the fixture's run under `make ci`), as does a run with no group."""
    data, md = build(name)
    slug = data["slug"]
    cache = paths.OUT_DIR / "cases" / f"{slug}.sections.json"        # for `--render` (out/ is not committed)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"data": data, "md": md}, ensure_ascii=False, default=str), encoding="utf-8")
    p = PROSE / f"{slug}.md"
    prose = p.read_text(encoding="utf-8") if p.exists() and not skeleton and data["groups_found"] else None
    text = render(data, md, prose)
    if out_dir is None:
        dest, jd = REPORTS / f"{slug}.md", REPORTS / "data" / f"{slug}.json"
    else:
        dest, jd = Path(out_dir) / f"{slug}.md", Path(out_dir) / f"{slug}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    jd.parent.mkdir(parents=True, exist_ok=True)
    text = _with_catalogue(dest, text)
    dest.write_text(text.rstrip() + "\n", encoding="utf-8")
    jd.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    return dest


def rerender(name: str) -> Path:
    """The committed case again from the sections its last build cached (out/cases/<slug>.sections.json) and the
    current prose: for editing the prose without rebuilding."""
    slug = encoding(name)["case"]["slug"]
    c = json.loads((paths.OUT_DIR / "cases" / f"{slug}.sections.json").read_text(encoding="utf-8"))
    p = PROSE / f"{slug}.md"
    text = render(c["data"], c["md"], p.read_text(encoding="utf-8") if p.exists() else None)
    dest = REPORTS / f"{slug}.md"
    text = _with_catalogue(dest, text)
    dest.write_text(text.rstrip() + "\n", encoding="utf-8")
    return dest


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.cases")
    ap.add_argument("study", help="an encoding in labels/ilal/replication/ (its file name), or `all`")
    ap.add_argument("--out", default=None, help="write here instead of reports/cases/")
    ap.add_argument("--skeleton", action="store_true", help="the generated sections only, without the case's prose")
    ap.add_argument("--render", action="store_true", help="re-render the prose on the last build's cached sections")
    a = ap.parse_args(argv)
    if a.study == "catalogue" or (a.study != "all" and encoding(a.study).get("kind") == "catalogue"):
        from itibar.cases.catalogue import run
        run(a.study, Path(a.out) if a.out else REPORTS)
        return
    names = encodings() if a.study == "all" else [a.study]
    for n in names:
        print(n, rerender(n) if a.render else write(n, Path(a.out) if a.out else None, skeleton=a.skeleton))


if __name__ == "__main__":
    main()
