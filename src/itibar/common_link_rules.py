"""The common-link rules side by side: ours and Juynboll's (DECISIONS D266-D270; reports/common_link_rules.md).

Every result that depends on where the common link sits, computed under each rule of config/common_link.yaml with the
project's own functions: the network tests (itibar.network_stats), the wording tests (itibar.wording.analysis) and T1
(itibar.ilal.tests) are called as they stand, with another rule's common links as their input. The predictions were
committed first (reports/common_link_rules_predictions.md).

    python -m itibar.common_link_rules replication   # line 7, the check on the implementation; run it first
    python -m itibar.common_link_rules all           # every result -> out/common_link_rules/
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import yaml

from itibar import bundle, data, load, paths
from itibar import network as N
from itibar import network_stats as S
from itibar.ilal import replication as R
from itibar.structure import branching, students

OUT = paths.OUT_DIR / "common_link_rules"
TABLES = paths.REPORTS_DIR / "common_link_rules"         # the small tables behind the report, committed with it
RULES = ("itibar", "juynboll", "juynboll_strict")
LOOSE = "juynboll_loose"                                 # added after the check on his own cases; the census only
ALL, HIS_BOOKS = "all", "juynboll_sources"
# The network run behind each column: out/network, or out/network/variants/<name>.
RUNS = {"default": ("itibar", ALL), "juynboll": ("juynboll", ALL), "juynboll_strict": ("juynboll_strict", ALL),
        "itibar_sources": ("itibar", HIS_BOOKS), "juynboll_sources": ("juynboll", HIS_BOOKS)}
SIX = frozenset({1, 2, 3, 4, 5, 6, 17})                  # al-Nasāʾī by both his collections
TABARANI, BAZZAR = (65, 66, 67), (35, 36)
WORDING = {"held_out": "wording2/run_held_out", "development": "wording2/run_development", "round_1": "wording"}


def columns(books: tuple[str, ...] = (ALL, HIS_BOOKS)) -> list[tuple[str, str]]:
    return [(r, b) for b in books for r in RULES]


def write(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if isinstance(obj, pd.DataFrame):
        obj.to_parquet(OUT / f"{name}.parquet", index=False)
    else:
        (OUT / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=float) + "\n",
                                          encoding="utf-8")


# ---------------------------------------------------------------- the common links of a set of chains

def links_of(chains: list, corpus, gid: int = 0, rules: tuple[str, ...] = RULES) -> dict[str, dict]:
    """Rule -> the common links, and his branching points, of the uncut graph of `chains`. Narrators by id; an unnamed
    narrator by his node."""
    if not chains:
        return {r: {"links": [], "points": []} for r in rules}
    g = N.graph(gid, chains, corpus)
    out = {}
    for r in rules:
        b = branching(g.B, g.on, g.sub, rule=r)
        out[r] = {"links": [ident(v) for v in b.common_links],
                  "points": sorted(ident(v) for v in b.points if v.startswith("r"))}
    return out


def fan(chains: list, corpus, gid: int, rawi: int) -> dict[str, int]:
    """One man's students in the uncut graph of `chains`, and how many of them have at least one, two or three students
    of their own. His rule asks for three with two."""
    g = N.graph(gid, chains, corpus) if chains else None
    st = students(g.B, g.on, g.sub) if g else {}
    mine = st.get(f"r{rawi}", set())
    return {"students": len(mine), **{f"students_{p}": sum(len(st.get(w, ())) >= p for w in mine) for p in (1, 2, 3)}}


def ident(node: str):
    return int(node[1:]) if node.startswith("r") else node


def on_books(chains: list, books: str) -> list:
    ids = None if books == ALL else N.book_set(books)
    return [c for c in chains if ids is None or c.book_id in ids]


# ---------------------------------------------------------------- line 7: the men Juynboll and others name

def grades() -> dict:
    return yaml.safe_load((R.DIR / "juynboll_grades.yaml").read_text(encoding="utf-8"))


def graded(con, corpus) -> pd.DataFrame:
    """Each tradition Juynboll grades, under every rule, as the header of juynboll_grades.yaml fixes it: the uncut
    chains of his unit (companion and follower); a CL is met when the rule names the man, an (S)CL or SCL when not."""
    entries = [e for e in grades()["entries"] if "skip" not in e]
    by = load.chains_by_group(con, sorted({g for e in entries for g in e["groups"]}))
    rows = []
    for e in entries:
        unit = [c for g in e["groups"] for c in by.get(g, []) if c.rawis and c.rawis[-1] == e["companion"]
                and (e["follower"] is None or (len(c.rawis) > 1 and c.rawis[-2] == e["follower"]))]
        for books in (HIS_BOOKS, "juynboll_references", ALL):
            chains = on_books(unit, books)
            spread = fan(chains, corpus, e["groups"][0], e["rawi"])
            for rule, x in links_of(chains, corpus).items():
                named = e["rawi"] in x["links"]
                rows.append({"source": e["source"], "page": e["page"], "mizzi": e["mizzi"], "tradition": e["tradition"],
                             "name": e["name"], "rawi_id": e["rawi"], "grade": e["grade"], "books": books, "rule": rule,
                             "chains": len(chains), "on_chains": any(e["rawi"] in c.rawis for c in chains),
                             "named": named, "met": named if e["grade"] == "CL" else not named,
                             "links": [str(v) for v in x["links"]], **spread})
    return pd.DataFrame(rows)


def published(con, corpus) -> pd.DataFrame:
    """Each common link a published study names (claims of type `hub`, or a study's own conclusions), under every
    rule, on the uncut chains of the study's own report (itibar.cases.catalogue draws its boundaries)."""
    from itibar.cases import catalogue as C
    eps = C.episodes()
    groups = {g for studies in eps.values() for _, c in studies for g in c["groups"]}
    inputs = C.Inputs(groups)
    chain = {c.sanad_id: c for cs in load.chains_by_group(con, sorted(groups)).values() for c in cs}
    rows = []
    for slug, studies in sorted(eps.items()):
        claims = [(st, cl) for st, case in studies for cl in case["claims"] if cl["type"] in ("hub", "partial")]
        if not any(cl["type"] == "hub" for _, cl in claims):
            continue
        ep = C.Episode(inputs, studies)
        mine = [chain[s] for s in sorted(ep.path) if s in chain]
        for books in (ALL, HIS_BOOKS):
            chains = on_books(mine, books)
            got = links_of(chains, corpus)
            for st, cl in claims:
                who = ep.resolve_one(cl["name"])
                for rule, x in got.items():
                    rows.append({"study": st["study"], "slug": slug, "page": str(cl.get("page_label") or cl["page"]),
                                 "claim": cl["type"], "name": cl["name"], "rawi_id": who, "books": books, "rule": rule,
                                 "chains": len(chains), "his_own": st["study"] in ("enc", "nafi", "lie"),
                                 "on_chains": any(who in c.rawis for c in chains),
                                 "companion": any(c.rawis[-1] == who for c in chains),
                                 "named": who in x["links"], "point": who in x["points"],
                                 "links": [str(v) for v in x["links"]]})
    return pd.DataFrame(rows)


def replication(con=None, corpus=None) -> dict[str, pd.DataFrame]:
    con = con or data.views()
    corpus = corpus or load.corpus(con)
    out = {"graded": graded(con, corpus), "published": published(con, corpus)}
    for name, df in out.items():
        write(name, df)
    return out


# ---------------------------------------------------------------- every unit's common links under every rule (uncut)

_G: dict = {}


def _init_links() -> None:
    _G["corpus"] = load.corpus()


def whole_units(gid: int, chains: list, corpus) -> list[tuple[str, int, list]]:
    """The theme and each named companion's report, as itibar.network divides them (`units`), from undated chains."""
    if not chains:
        return []
    by, infos = defaultdict(list), {i.sanad_id: i for i in bundle.build(gid, chains, corpus).chains}
    for c in chains:
        info = infos[c.sanad_id]
        if info.ends_companion and not info.unnamed_companion:
            by[c.rawis[-1]].append(c)
    return [("G", -1, chains)] + [("K", c, by[c]) for c in sorted(by)]


def _unit_links(batch: list[tuple[int, list]]) -> list[dict]:
    """Each theme (G) and companion report (K), on all books and on his, under every rule. The chains are whole."""
    corpus, rules, rows = _G["corpus"], (*RULES, LOOSE), []
    for gid, chains in batch:
        for books in (ALL, HIS_BOOKS):
            here = on_books(chains, books)
            for unit, comp, chs in whole_units(gid, here, corpus):
                for rule, x in links_of(chs, corpus, gid, rules).items():
                    rows.append({"books": books, "rule": rule, "unit": unit, "group_id": gid, "companion": comp,
                                 "chains": len(chs), "six": any(c.book_id in SIX for c in chs),
                                 "links": [str(v) for v in x["links"]], "points": [str(v) for v in x["points"]]})
    return rows


def unit_links(workers: int = 8) -> pd.DataFrame:
    items = sorted(load.chains_by_group(data.views()).items(), key=lambda x: (-len(x[1]), x[0]))
    rows: list[dict] = []
    with ProcessPoolExecutor(workers, initializer=_init_links) as pool:
        for got in pool.map(_unit_links, list(N._batches(items, 600))):
            rows += got
    df = pd.DataFrame(rows).sort_values(["books", "rule", "unit", "group_id", "companion"], kind="stable")
    write("unit_links", df)
    return df


def partial_links(variant: str) -> dict[int, list[str]]:
    """Theme -> the partial common links (as nodes) of a network variant's rule on its books."""
    rule, books = RUNS[variant]
    d = pd.read_parquet(OUT / "unit_links.parquet")
    d = d[d["books"].eq(books) & d["rule"].eq(rule) & d["unit"].eq("G")]
    return {int(g): [f"r{v}" for v in vs] for g, vs in zip(d["group_id"], d["points"])}


def pairs(df: pd.DataFrame, nar) -> pd.DataFrame:
    """One row per (unit, named common link), as the published census counts them."""
    d = df.explode("links").dropna(subset=["links"])
    d = d[d["links"].str.isdigit()].copy()
    d["rawi_id"] = d["links"].astype(int)
    d["is_companion"] = [bool(nar.is_companion[r]) for r in d["rawi_id"]]
    d["death"] = [float(nar.death[r]) if nar.death[r] > 0 else np.nan for r in d["rawi_id"]]
    return d


def census_row(units: pd.DataFrame, p: pd.DataFrame) -> dict:
    dated = p["death"].dropna()
    return {"units": int(len(units)), "with_link": int((units["links"].map(len) > 0).sum()), "pairs": int(len(p)),
            "companions": int(p["is_companion"].sum()), "dated": int(len(dated)),
            "median_death": float(dated.median()) if len(dated) else np.nan, "before_100": int((dated < 100).sum()),
            "narrators": int(p["rawi_id"].nunique())}


def census(df: pd.DataFrame | None = None) -> dict:
    """Result 1, exploratory. `G`: themes, the published census. `K`: companion reports; `K_six`: those that occur in
    the Six Books, the owner's side run. `oral`: themes with book copying cut out, from the network variants."""
    df = pd.read_parquet(OUT / "unit_links.parquet") if df is None else df
    con = data.views()
    nar = load.corpus(con).narrators
    rows, top = [], []
    for (books, rule, unit), d in df.groupby(["books", "rule", "unit"]):
        p = pairs(d, nar)
        rows.append({"books": books, "rule": rule, "scope": unit, **census_row(d, p)})
        if unit == "K":
            six = d[d["six"]]
            rows.append({"books": books, "rule": rule, "scope": "K_six", **census_row(six, pairs(six, nar))})
        if unit == "G":
            c = p["rawi_id"].value_counts()
            top += [{"books": books, "rule": rule, "rank": i, "rawi_id": int(r), "themes": int(n),
                     "is_companion": bool(nar.is_companion[r]), "death": float(nar.death[r])}
                    for i, (r, n) in enumerate(c.items(), 1)]
    for name, (rule, books) in RUNS.items():
        d = N.out_dir() if name == "default" else N.out_dir() / "variants" / name
        lk = pd.read_parquet(d / "links.parquet")
        n = len(pd.read_parquet(d / "units.parquet", columns=["unit"]).query("unit == 'G'"))
        lk = lk[lk["unit"].eq("G") & lk["variant"].eq("base")]
        u = lk.groupby("group_id")["node"].agg(lambda x: [v[1:] if v.startswith("r") else v for v in x])
        u = u.rename("links").reset_index()
        rows.append({"books": books, "rule": rule, "scope": "oral", **census_row(u, pairs(u, nar)), "units": n})
    out = {"census": pd.DataFrame(rows + sayings_census(nar)), "census_top": pd.DataFrame(top), "moved": moved(df)}
    for k, v in out.items():
        write(k, v)
    return out


def sayings_census(nar) -> list[dict]:
    """The same counts one level down, where itibar.network_units ran: each saying (C) and each companion's report of it
    (R), with book copying cut out."""
    from itibar import network_units as NU
    rows = []
    for name, (rule, books) in RUNS.items():
        d = NU.out_dir(None if name == "default" else name)
        if not (d / "links.parquet").exists():
            continue
        lk, un = (pd.read_parquet(d / f"{t}.parquet") for t in ("links", "units"))
        for unit in ("C", "R"):
            u = lk[lk["unit"].eq(unit) & lk["variant"].eq("base")].groupby("unit_id")["node"].agg(
                lambda x: [v[1:] if v.startswith("r") else v for v in x]).rename("links").reset_index()
            rows.append({"books": books, "rule": rule, "scope": unit, **census_row(u, pairs(u, nar)),
                         "units": int(un["unit"].eq(unit).sum())})
    return rows


def moved(df: pd.DataFrame) -> pd.DataFrame:
    """Where each of his rules finds a common link, how it stands to ours. His common link always qualifies under our
    rule too, so it is ours or a man below him."""
    rows, key = [], ["group_id", "companion"]
    for (books, unit), d in df.groupby(["books", "unit"]):
        ours = d[d["rule"].eq("itibar")].set_index(key)["links"]
        for rule in (*RULES[1:], LOOSE):
            his = d[d["rule"].eq(rule)].set_index(key)["links"]
            his = his[his.map(len) > 0]
            both = [(set(h), set(o)) for h, o in zip(his, ours.loc[his.index])]
            rows.append({"books": books, "scope": unit, "rule": rule, "units": len(ours), "found": len(both),
                         "same": sum(h == o for h, o in both), "some_shared": sum(h != o and bool(h & o) for h, o in both),
                         "none_shared": sum(not h & o for h, o in both)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- the network tests (results 2-4)

def network_tests() -> dict[str, pd.DataFrame]:
    """P1, P2, P5 and P10 of itibar.network_stats on each variant, scored with the registered margins. Only his rule on
    every book is scored against reports/common_link_rules_predictions.md; the rest are printed beside it."""
    con = data.views()
    corpus = load.corpus(con)
    meta, rawi = S.report_meta(con), S.narrator_table(con, corpus)
    books = pd.read_parquet(paths.OUT_DIR / "books.parquet").set_index("book_id")
    stats, scores, counts = [], [], []
    for name, (rule, bk) in RUNS.items():
        run = S.read_run(name, meta, rawi, books, corpus.scale.thresholds)
        his = {"run": name, "rule": rule, "books": bk}
        claims: dict[tuple, dict[str, tuple]] = defaultdict(dict)
        for u in ("G", "K"):
            def stat(key, e):
                stats.append({**his, "unit": u, "stat": key, "point": e.point, "lo": e.lo, "hi": e.hi, "n": e.n})
                return e
            law, (iraq, info) = stat("law", S.p1(run, u)), S.p2(run, u)
            stat("iraq", iraq)
            lp = S.link_pairs(run, u)
            for flag, lab in ((True, "law"), (False, "rest")):
                d = lp[lp["law"].notna() & lp["death_year"].notna()]
                d = d[d["law"].astype(bool) == flag]
                counts.append({**his, "unit": u, "what": f"late_{lab}", "n": int((d["death_year"] >= 100).sum()),
                               "of": int(len(d))})
                counts.append({**his, "unit": u, "what": f"iraq_{lab}", "share": info[f"iraq_{lab}"],
                               "of": int(info["with_region"])})
            sh = S.p5_shares(run, u)
            above, down, rise = stat("joins_above", sh["above"]), stat("joins_down", sh["down"]), stat(
                "joins_rise", S.p5_rise(run, u))
            j = run.unit("joins", u)
            counts += [{**his, "unit": u, "what": f"join_{c}", "n": int(n), "of": int(len(j))}
                       for c, n in j["cls"].value_counts().items()]
            trust, bad = S.p10_trust(run, u)
            stat("dives_distrust", trust), stat("dives_bad", bad)
            single, late = stat("dives_single", S.p10_strands(run, u)), stat("dives_late", S.p10_date(run, u))
            odd = stat("dives_books", S.p10_books(run, u))
            stat("dives_tabarani", S.p10_books(run, u, TABARANI))
            stat("dives_bazzar", S.p10_books(run, u, BAZZAR))
            r = S.routes_of(run, u)
            counts += [{**his, "unit": u, "what": f"route_{k}", "n": int(n), "of": int(len(r)),
                        "median_year": float(r.loc[r["kind"] == k, "year"].median())}
                       for k, n in r["kind"].value_counts().items()]
            for lab, ids in (("tabarani", TABARANI), ("bazzar", BAZZAR)):
                b = r[r["book_id"].isin(ids)]
                counts.append({**his, "unit": u, "what": f"dives_in_{lab}", "n": int((b["kind"] == "dive").sum()),
                               "of": int(len(b))})
            h = trust.higher(S.SHARE)
            for part, acc, claim, n in (
                    ("2a law", "S", law.higher(S.SHARE), law.n), ("2a law", "R", law.same(S.SHARE), law.n),
                    ("2b Iraq", "S", iraq.higher(S.SHARE), iraq.n), ("2b Iraq", "R", iraq.same(S.SHARE), iraq.n),
                    ("3 joins", "S", above.above(0.5), above.n), ("3 joins", "R", down.above(0.5), down.n),
                    ("3 joins", "C", rise.higher(S.SHARE), rise.n),
                    ("4a dives, reliability", "S", h, bad.n),
                    ("4a dives, reliability", "R", trust.same(S.SHARE), bad.n),
                    ("4a dives, reliability", "C", S.both(h, bad.above(0.5)), bad.n),
                    ("4b dives, date", "S", late.higher(S.YEARS), late.n),
                    ("4c dives, books", "C", odd.higher(S.RATIO, 1.0), odd.n)):
                claims[(part, acc)][u] = S.score(claim, n)
        scores += [{**his, "part": p, "account": a, **c, "score": S.combine(c["G"], c["K"])}
                   for (p, a), c in claims.items()]
    out = {"network_stats": pd.DataFrame(stats), "network_scores": pd.DataFrame(scores),
           "network_counts": pd.DataFrame(counts)}
    for k, v in out.items():
        write(k, v)
    return out


# ---------------------------------------------------------------- the wording tests (result 5)

def report_links(name: str) -> dict[tuple[int, int], set[int]]:
    """(theme, companion) -> the common links the wording tests read: unit K, book copying cut out."""
    d = N.out_dir() if name == "default" else N.out_dir() / "variants" / name
    lk = pd.read_parquet(d / "links.parquet")
    lk = lk[lk["unit"].eq("K") & lk["variant"].eq("base") & lk["node"].str.startswith("r")]
    out: dict[tuple[int, int], set[int]] = defaultdict(set)
    for g, c, v in zip(lk["group_id"], lk["companion"], lk["node"]):
        out[(int(g), int(c))].add(int(v[1:]))
    return out


def wording_tests() -> dict[str, pd.DataFrame]:
    """The stored wording runs, with each node placed against another rule's common links. No wording is rerun: the
    pass marks and the additions are those of the registered runs."""
    from itibar.wording import analysis as A
    from itibar.wording.run import label_weights
    shared, labels = A.shared_inputs(), label_weights()
    stats, scores = [], []
    for half, d in WORDING.items():
        c = A.load(paths.OUT_DIR / d, shared=shared)
        rep = c.t["reports"]
        key = {r: (int(g), int(k) if str(k).lstrip("-").isdigit() else -99)
               for r, g, k in zip(rep["report_id"], rep["group_id"], rep["companion"])}
        t = c.t["nodes"]
        t = t[t["testable"].fillna(False).astype(bool)]
        for name, (rule, bk) in RUNS.items():
            links = report_links(name)
            mine = {r: links.get(k, set()) for r, k in key.items()}
            tag = {"half": half, "run": name, "rule": rule, "books": bk}

            def stat(key_, e, nodes=0):
                stats.append({**tag, "stat": key_, "point": e.point, "lo": e.lo, "hi": e.hi, "n": e.n,
                              "nodes": int(nodes)})
                return e
            pos = np.array([A.node_pos(nd, mine[r]) for nd, r in zip(t["node"], t["report_id"])])
            for p in ("at", "below"):
                m = pos == p
                stat(f"pass_{p}", A.share(t["passed"][m].astype(bool), t["report_id"][m]), m.sum())
            # at the companion, by where the rule puts the common link of his report
            top = t[t["depth"] == 0]
            where = np.array(["at" if int(v) in mine[r] else "below" if mine[r] else "none"
                              for v, r in zip(top["narrator"], top["report_id"])])
            for w in ("at", "below", "none"):
                m = where == w
                stat(f"companion_{w}", A.share(top["passed"][m].astype(bool), top["report_id"][m]), m.sum())
            stat("companion_all", A.share(top["passed"].astype(bool), top["report_id"]), len(top))
            c.t["reports"] = rep.assign(common_links=[sorted(mine[r]) for r in rep["report_id"]])
            q = A.q5(c, None, labels)["estimates"]
            for k in ("cl_ratio", "cl_ratio_law", "cl_ratio_rest", "law_over_rest"):
                e = q[k]
                stat(f"additions_{k}", S.Est(*(float("nan") if e[x] is None else e[x] for x in ("point", "lo", "hi")),
                                             e["n"]), q["opps_at"] + q["opps_below"])
            cl, lr = (next(S.Est(x["point"], x["lo"], x["hi"], x["n"]) for x in stats[::-1] if x["stat"] == k)
                      for k in ("additions_cl_ratio", "additions_law_over_rest"))
            for acc, claim, n in (("S", S.both(cl.higher(S.RATIO, 1.0), lr.higher(S.RATIO, 1.0)), min(cl.n, lr.n)),
                                  ("R", cl.same(S.RATIO, 1.0), cl.n), ("C", cl.lower(S.RATIO, 1.0), cl.n)):
                scores.append({**tag, "part": "5 additions", "account": acc, "score": S.score(claim, n)})
        c.t["reports"] = rep
    out = {"wording_stats": pd.DataFrame(stats), "wording_scores": pd.DataFrame(scores)}
    for k, v in out.items():
        write(k, v)
    return out


# ---------------------------------------------------------------- T1 of the ʿilal tests (result 6), development half

def pivots() -> dict[str, pd.DataFrame]:
    """Where the critic's pivot sits, on the development half only: the cases, pivots and units of the stored T1 table
    (itibar.ilal.tests), classed again against each rule's common links by the same functions."""
    from itibar.ilal import tests as I
    stored = pd.read_parquet(paths.OUT_DIR / "ilal" / "tests" / "development" / "t1_final.parquet")
    chains = I.corpus_chains(data.views(), set(stored["group_id"].astype(int)))
    ul = pd.read_parquet(OUT / "unit_links.parquet")
    rows, tabs = [], []
    for name, (rule, bk) in RUNS.items():
        d = N.out_dir() if name == "default" else N.out_dir() / "variants" / name
        lk: dict[tuple, set[int]] = defaultdict(set)
        x = pd.read_parquet(d / "links.parquet")
        x = x[x["variant"].isin(("base", "full")) & x["node"].str.startswith("r")]
        for u, g, c, var, node in zip(x["unit"], x["group_id"], x["companion"], x["variant"], x["node"]):
            lk[(u, int(g), int(c), var)].add(int(node[1:]))
        p = ul[ul["books"].eq(bk) & ul["rule"].eq(rule) & ul["unit"].eq("G")]
        points = {int(g): {int(v) for v in vs} for g, vs in zip(p["group_id"], p["points"])}
        out = []
        for r in stored.itertuples(index=False):
            ch = chains.get(int(r.group_id), [])
            if r.unit == "K":
                ch = [c for c in ch if c and c[-1] == r.companion] or ch
            row = {"case_id": r.case_id, "dispute": r.dispute, "work": r.work, "key": r.key, "group_id": r.group_id,
                   "unit": r.unit, "companion": r.companion, "pivot": r.pivot}
            for var in ("base", "full"):
                cls = lk.get((r.unit, int(r.group_id), int(r.companion), var), set())
                row[f"n_cl_{var}"] = len(cls)
                row[f"cls_{var}"] = (I.t1_class(int(r.pivot), cls, points.get(int(r.group_id), set()), ch) if cls
                                     else "no_common_link")
                row[f"near_{var}"] = I.nearest(int(r.pivot), cls, ch) if cls else "no_common_link"
            out.append(row)
        t = pd.DataFrame(out)
        st = I.t1_stats(t)
        for var in ("base", "full"):
            rows += [{"run": name, "rule": rule, "books": bk, "variant": var, "disputes": len(t),
                      "with_link": st[var]["n"], "cls": k, "cases": int((t[f"cls_{var}"] == k).sum()),
                      **{q: e[q] for q in ("point", "lo", "hi")}} for k, e in st[var].get("shares", {}).items()]
        tabs.append(t.assign(run=name))
    out = {"pivots": pd.DataFrame(rows), "pivot_cases": pd.concat(tabs, ignore_index=True)}
    for k, v in out.items():
        write(k, v)
    return out


# ---------------------------------------------------------------- the opening hadith (theme 319, ʿUmar)

def opening(gid: int = 319, companion: int = 5913) -> pd.DataFrame:
    """This hadith's common link under every rule and set of books, whole and without the chains that carry a link the
    continuity rule calls impossible, before and after config/chain_corrections.yaml (D269)."""
    corpus, rule, rows = load.corpus(), N.ContinuityRule.load(), []
    sets = {ALL: None, "six": SIX, HIS_BOOKS: N.book_set(HIS_BOOKS),
            "juynboll_references": N.book_set("juynboll_references")}
    for state, con in (("source", data.views(correct=False)), ("corrected", data.views())):
        chains = [c for c in load.chains_by_group(con, [gid])[gid] if c.rawis and c.rawis[-1] == companion]
        for books, ids in sets.items():
            for cut in (False, True):
                here = [c for c in chains if (ids is None or c.book_id in ids)
                        and not (cut and N.incompatible(c, corpus, rule))]
                rows += [{"chains_as": state, "books": books, "impossible_dropped": cut, "rule": r, "chains": len(here),
                          "links": [str(v) for v in x["links"]]}
                         for r, x in links_of(here, corpus, gid, (*RULES, LOOSE)).items()]
    df = pd.DataFrame(rows)
    write("opening", df)
    return df


def print_replication(out: dict[str, pd.DataFrame]) -> None:
    g = out["graded"]
    g["kind"] = g["grade"].where(g["grade"] == "CL", "seeming")
    print(g.groupby(["source", "kind", "books", "rule"], sort=False)["met"].agg(["sum", "size"]).unstack("rule").to_string())
    p = out["published"]
    p = p[p["claim"] == "hub"]
    print(p.groupby(["his_own", "books", "rule"], sort=False)["named"].agg(["sum", "size"]).unstack("rule").to_string())


STAGES = {"replication": replication, "unit_links": unit_links, "census": census, "network": network_tests,
          "wording": wording_tests, "pivots": pivots, "opening": opening}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("what", nargs="+", choices=[*STAGES, "all"])
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    for w in STAGES if "all" in a.what else a.what:
        t = time.time()
        out = STAGES[w](a.workers) if w == "unit_links" else STAGES[w]()
        if w == "replication":
            print_replication(out)
        print(f"common_link_rules: {w} ({time.time() - t:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
