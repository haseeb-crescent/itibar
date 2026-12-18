"""Round 2's scores (the brief's step 5; reports/wording2_predictions.md): Q1-Q6 with round 1's code and rules
(`itibar.wording.analysis`) on one half's run (`itibar.wording2.run2`) and round 2's worlds (`itibar.wording2.worlds2`
posterior, in round 1's format), plus:

- Q4 is scored only if the round-2 bench's gate 7 passed (fidelity rho >= 0.50 under the strand credit rule);
  otherwise its predictions read `not scored (gate 7)`, with the score they would have had beside it;
- Q7 (`itibar.wording2.q7`);
- the slot map's chain-aware item (`itibar.wording2.slotmap`);
- the corrected gold cases (§8 of the plan; named lines in config/wording2.yaml `gold`), and report 319 node by node
  (not scored);
- the instrument check against the compilers' notes on the half (`itibar.wording.notes`, re-parsed notes).

Round 1's analysis reads the bench's honest flag rate from round 1's gate file; here it reads round 2's.

    python -m itibar.wording2.analysis2 --half development          -> out/wording2/run_development/scores.json
    python -m itibar.wording2.analysis2 --half held_out --confirm   -> out/wording2/run_held_out/scores.json
"""
from __future__ import annotations

import argparse
import json
from contextlib import contextmanager

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import bench, paths
from itibar.text.normalize import normalize_text
from itibar.wording import analysis as A
from itibar.wording import notes as NOTES
from itibar.wording import run as R1
from itibar.wording2 import q7 as Q7
from itibar.wording2 import run2, slotmap
from itibar.wording2 import split as SP
from itibar.wording2 import worlds2 as W2

OUT = paths.OUT_DIR / "wording2"
GATE = bench.WORDING2_DIR / "gate.json"


@contextmanager
def round2():
    keep = A.stats_gate, A.gate_honest

    def honest(g):
        try:
            return float(g["gate5_honest_held_out"]["held_out_flagged"])
        except (KeyError, TypeError):
            return np.nan
    A.stats_gate, A.gate_honest = (lambda: GATE), honest
    try:
        yield
    finally:
        A.stats_gate, A.gate_honest = keep


def posterior(half: str) -> dict | None:
    p = W2.DIR / ("posterior.json" if half == SP.HELD else f"posterior_{half}.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def load(half: str, variant: str | None = None, shared: dict | None = None) -> A.Ctx:
    c = A.load(run2.run_dir(half, variant), shared=shared)
    c.post = posterior(half)
    return c


def gate7() -> dict:
    g = json.loads(GATE.read_text(encoding="utf-8")) if GATE.exists() else {}
    return g.get("gate7_fidelity", {})


def half_reports(c: A.Ctx) -> set:
    return set(c.t["reports"]["report_id"]) if len(c.t["reports"]) else set()


# ---------------------------------------------------------------- Q7 and the slot map

def q7(c: A.Ctx, labels: dict | None, variants: bool = True) -> dict:
    tab = c.rawi["tabaka"].to_dict()
    tel = pq.read_table(OUT / "telling.parquet", columns=["site_id", "reading_id", "recurrence"]).to_pandas()
    e = c.t["entries"]
    e = e[(e["placed"] == "entry") & ~e["mode"].astype(bool)] if len(e) else e
    t = Q7.narrator_table(e, c.t["opps"], tab, R1.MEANING, labels, tel)
    region = {int(k): v for k, v in c.rawi["region"].dropna().items()}
    out = Q7.score(t, region)
    if not variants:
        return out
    # robustness (§12): the narrators with opinions only on their side; round 1's credit rule
    out["variants"] = {"with_opinion": Q7.score(t, region, with_opinion=True),
                       "credit_round1": Q7.score(Q7.narrator_table(e, c.t["opps"], tab, R1.MEANING, labels, tel,
                                                                   rule="round1"), region)}
    nk = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "nickname"]).to_pandas()
    names = dict(zip(nk["id"].astype(int), nk["nickname"]))
    out["narrators"] = Q7.per_narrator(t, region, names).to_dict("records")
    for g in (2, 5, 10):            # robustness: the stock threshold (§12)
        tg = Q7.narrator_table(e, c.t["opps"], tab, R1.MEANING, labels, tel, groups=g)
        out.setdefault("stock_groups", {})[str(g)] = {k: Q7.score(tg, region)["estimates"][k]["R_stock"]
                                                      for k in ("wording", "meaning")}
    return out


def slot_map(c: A.Ctx) -> dict:
    v = c.t["versions"]
    classes = {}
    for rep, p in zip(v["report_id"], v["path"]):
        if len(p) >= 2:
            classes[(rep, int(p[1]))] = A.ncls(int(p[1]), c)
    out = slotmap.frame_stability(paths.OUT_DIR, c.t["nodes"], v, classes)
    fa, gap = out.get("frame_agreement", np.nan), out.get("gap", np.nan)
    met = None if not (np.isfinite(fa) and np.isfinite(gap)) else bool(fa >= 0.95 and gap >= 0.10)
    out["prediction"] = {"claim": "frame agreement >= 0.95 and slot agreement at least 0.10 below it",
                         "value": met, "score": {True: "met", False: "not met", None: "unclear"}[met]}
    return out


# ---------------------------------------------------------------- the gold cases (§8)

def _lines_of(c: A.Ctx) -> dict[int, list[int]]:
    v = c.t["versions"]
    return {int(x): [int(z) for z in p] for x, p in zip(v["version_id"], v["path"])}


def gold_entry(c: A.Ctx, case: dict) -> dict:
    """An entry whose reading holds the case's words, accepted, in the named narrator's span (entry narrator or the
    strand above him), at the cross-family levels when `across` is set."""
    rep = c.t["reports"]
    cl = sorted(set(rep.loc[rep["group_id"].isin(case["groups"]), "cluster_id"]))
    pat = normalize_text(case["pattern"])
    if not cl:
        return {**case, "found": 0, "met": False}
    s = pq.read_table(paths.OUT_DIR / "sites.parquet", columns=["cluster_id", "site_id", "reading_id", "reading_cmp"],
                      filters=[("cluster_id", "in", cl)]).to_pandas()
    s = s[s["reading_cmp"].fillna("").str.contains(pat, regex=False)].drop_duplicates(["site_id", "reading_id"])
    keys = set(zip(s["site_id"], s["reading_id"]))
    e = c.t["entries"]
    e = e[e["cluster_id"].isin(cl) & ~e["mode"].astype(bool)]
    e = e[[(a, b) in keys for a, b in zip(e["site_id"], e["reading_id"])]]
    x = int(case["narrator"])
    rows = []
    for _, r in e.iterrows():
        span = ([] if r["narrator"] != r["narrator"] or r["narrator"] is None else [int(r["narrator"])]) + \
            [int(z) for z in r["strand"]]
        lev_ok = r["level"] in ("cluster", "pair") if case.get("across") else True
        rows.append({"cluster_id": r["cluster_id"], "site_id": r["site_id"], "level": r["level"],
                     "placed": r["placed"], "node": r["node"], "span": span, "purity": float(r["purity"]),
                     "carriers": int(r["n_carriers"]),
                     "ok": bool(r["placed"] == "entry" and x in span and lev_ok)})
    return {**case, "found": len(rows), "entries": rows, "met": any(r["ok"] for r in rows)}


def gold_move(c: A.Ctx, case: dict) -> dict:
    """The quote moves (D177) of the case's words, pooled: a move counts where its words lie inside one of the case's
    phrases (a phrase's pieces can be separate moves); a member's side is its majority over them. Among the members
    whose chain passes through `within` (the report's line the classical account is about), those whose chain also
    passes through one of `narrators` (the named line) are set against the rest: met when most of the named line's
    members have the words inside the Prophet's words and most of the rest outside (or the rest have none with a
    side, and the named line's are inside)."""
    rep = c.t["reports"]
    cl = sorted(set(rep.loc[rep["group_id"].isin(case["groups"]), "cluster_id"]))
    q = pq.read_table(paths.OUT_DIR / "quote_moves.parquet").to_pandas()
    q = q[q["cluster_id"].isin(cl)]
    pats = [normalize_text(x) for x in case["phrases"]]
    q = q.loc[q["words"].fillna("").map(lambda w: bool(w) and any(f" {w} " in f" {p_} " for p_ in pats))
              .astype(bool)]
    if not len(q):                      # the gold groups are in the held-out half: none on the development half
        return {**case, "found": 0, "moves": [], "members": 0, "met": False}
    lines = _lines_of(c)
    within, named = int(case["within"]), {int(x) for x in case["narrators"]}
    side = q.assign(i=(q["side"] == "in").astype(float)).groupby("version_id")["i"].mean()
    side = side[[int(v) in lines and within in lines[int(v)] for v in side.index]]
    on = np.asarray([bool(named & set(lines[int(v)])) for v in side.index], bool)
    ina = float((side[on] > 0.5).mean()) if on.any() else np.nan
    inb = float((side[~on] > 0.5).mean()) if (~on).any() else np.nan
    moves = [{"move_id": m, "words": g["words"].iloc[0], "in": int((g["side"] == "in").sum()),
              "out": int((g["side"] == "out").sum())} for m, g in q.groupby("move_id")]
    ok = bool(on.any() and ina > 0.5 and (not (~on).any() or inb < 0.5))
    return {**case, "found": len(moves), "moves": moves, "members": int(len(side)), "line_members": int(on.sum()),
            "line_in": ina, "other_members": int((~on).sum()), "other_in": inb, "met": ok}


def gold(c: A.Ctx) -> list[dict]:
    out = []
    for case in SP.cfg().get("gold", []):
        f = gold_entry if case["kind"] == "entry" else gold_move
        out.append(f(c, dict(case)))
    return out


# ---------------------------------------------------------------- the plain-words section's telling case

def _branch_of(path, node: str, depth: int):
    p = [int(z) for z in path]
    key = [int(z) for z in node.split("/")]
    if len(p) <= depth + 1 or p[:depth + 1] != key:
        return None
    return p[depth + 1]


def telling_case(c: A.Ctx, f: dict | None = None, max_versions: int = 16) -> dict:
    """The rule (fixed before the held-out run): among the half's testable nodes that pass, with at most
    `max_versions` versions, the family-level reading with the highest tellingness multiplier whose holders below the
    node are exactly one or more whole branches (each with two or more covering versions, and not every branch);
    ties to the smaller report id and site. Beside it, at the same node, the reading with the highest recurrence held
    in two or more branches and missing from some version of each (a stock difference that crosses the lines)."""
    from itibar.wording2 import instrument
    f = f or instrument.formula()
    t = instrument.read_table()
    t = t.assign(mult=instrument.multipliers(t, float(f["alpha"]), float(f["beta"]), float(f["gamma"])))
    tel = {(s, int(r)): x for s, r, x in zip(t["site_id"], t["reading_id"], t[["mult", "recurrence", "change_rate",
                                                                                "incompat_share"]].to_dict("records"))}
    n = c.t["nodes"]
    n = n[n["testable"] & n["passed"] & (n["n"] <= max_versions)].sort_values(["report_id", "depth"])
    v = c.t["versions"]
    best = None                                         # (sort key, node, site, reading, info, crossing)
    for _, nd in n.iterrows():
        vv = v[v["report_id"] == nd["report_id"]]
        br = {int(x): b for x, p in zip(vv["version_id"], vv["path"])
              if (b := _branch_of(p, nd["node"], int(nd["depth"]))) is not None}
        if len(set(br.values())) < 2:
            continue
        s = pq.read_table(paths.OUT_DIR / "sites.parquet",
                          columns=["site_id", "version_id", "coverage", "reading_id", "reading_raw", "level"],
                          filters=[("cluster_id", "=", nd["cluster_id"]), ("level", "=", "family")]).to_pandas()
        s = s[s["version_id"].isin(br) & (s["coverage"] == "covered") & s["reading_id"].notna()]
        s["branch"] = s["version_id"].map(br)
        tell_, cross_ = None, None
        for sid, g in s.groupby("site_id", sort=True):
            per = g.groupby("branch")["version_id"].nunique()
            if len(per) < 2:
                continue
            for r, h in g.groupby("reading_id"):
                info = tel.get((sid, int(r)))
                if info is None or int(r) == 0:
                    continue
                hb = set(h["branch"])
                held = {b: h.loc[h["branch"] == b, "version_id"].nunique() for b in hb}
                if all(held[b] == per[b] >= 2 for b in hb) and len(hb) < len(per):
                    cand = (-info["mult"], nd["report_id"], sid)
                    if tell_ is None or cand < tell_[0]:
                        tell_ = (cand, sid, int(r), info)
                elif len(hb) >= 2 and any(held[b] < per[b] for b in hb):
                    cand = (-info["recurrence"], sid)
                    if cross_ is None or cand < cross_[0]:
                        cross_ = (cand, sid, int(r), info)
        if tell_ is not None and (best is None or tell_[0] < best[0]):
            best = (tell_[0], nd, tell_[1], tell_[2], tell_[3], cross_)
    if best is None:
        return {}
    _, nd, sid, rid, info, cross = best
    nk = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "nickname"]).to_pandas()
    names = dict(zip(nk["id"].astype(int), nk["nickname"]))
    vv = v[v["report_id"] == nd["report_id"]]
    br = {int(x): b for x, p in zip(vv["version_id"], vv["path"])
          if (b := _branch_of(p, nd["node"], int(nd["depth"]))) is not None}
    comp = dict(zip(vv["version_id"].astype(int), vv["compiler"]))
    s = pq.read_table(paths.OUT_DIR / "sites.parquet",
                      columns=["site_id", "version_id", "coverage", "reading_id", "reading_raw"],
                      filters=[("cluster_id", "=", nd["cluster_id"]), ("level", "=", "family")]).to_pandas()
    s = s[s["version_id"].isin(br)]

    def site_rows(sid_):
        g = s[s["site_id"] == sid_]
        return [{"version_id": int(x), "branch": int(br[int(x)]), "branch_name": names.get(int(br[int(x)]), ""),
                 "compiler": comp.get(int(x), ""), "coverage": cv,
                 "reading_id": None if r != r else int(r), "reading": raw}
                for x, cv, r, raw in sorted(zip(g["version_id"], g["coverage"], g["reading_id"], g["reading_raw"]),
                                            key=lambda z: (br[int(z[0])], int(z[0])))]
    out = {"report_id": nd["report_id"], "cluster_id": nd["cluster_id"], "node": nd["node"],
           "narrator": int(nd["narrator"]), "name": names.get(int(nd["narrator"]), ""), "depth": int(nd["depth"]),
           "versions": int(nd["n"]), "branches": int(nd["branches"]), "p": float(nd["p"]), "T": float(nd["T"]),
           "null_mean": float(nd["null_mean"]),
           "telling": {"site_id": sid, "reading_id": rid, **{k: float(x) for k, x in info.items()},
                       "rows": site_rows(sid)}}
    if cross is not None:
        _, sid2, rid2, info2 = cross
        out["stock"] = {"site_id": sid2, "reading_id": rid2, **{k: float(x) for k, x in info2.items()},
                        "rows": site_rows(sid2)}
    r1 = paths.OUT_DIR / "round1" / "wording" / "nodes.parquet"
    if r1.exists():
        n1 = pq.read_table(r1, columns=["report_id", "node", "p", "testable", "passed"]).to_pandas()
        m = n1[(n1["report_id"] == nd["report_id"]) & (n1["node"] == nd["node"])]
        if len(m):
            out["round1"] = {"p": float(m["p"].iloc[0]), "testable": bool(m["testable"].iloc[0]),
                             "passed": bool(m["passed"].iloc[0])}
    return out


def readings_319(c: A.Ctx, f: dict | None = None, top: int = 10, group: int = 319,
                 companion: int | None = None) -> dict:
    """Report 319 (ʿUmar's «إنما الأعمال بالنيات»), for the plain-words section (descriptive, not scored): at its node
    with the most student lines (Yaḥyā b. Saʿīd's), every family-level reading other than a site's reading 0 that some
    covered versions below the node hold, with its tellingness, the student lines holding it, and the lines with two
    or more covered versions where every one holds it; the `top` held by the most versions."""
    from itibar.wording2 import instrument
    rep = c.t["reports"]
    comp = A.GOLD["umar"] if companion is None else companion
    r = rep[(rep["group_id"] == group) & (rep["companion"] == comp)].sort_values("n_versions", ascending=False)
    if not len(r):
        return {}
    rid = r.iloc[0]["report_id"]
    n = c.t["nodes"]
    n = n[n["report_id"] == rid]
    if not len(n):
        return {}
    nd = n.sort_values(["branches", "n"], ascending=False).iloc[0]
    f = f or instrument.formula()
    t = instrument.read_table()
    t = t.assign(mult=instrument.multipliers(t, float(f["alpha"]), float(f["beta"]), float(f["gamma"])))
    tel = {(s_, int(r_)): (m, rc) for s_, r_, m, rc in zip(t["site_id"], t["reading_id"], t["mult"], t["recurrence"])}
    v = c.t["versions"]
    vv = v[v["report_id"] == rid]
    br = {int(x): b for x, p in zip(vv["version_id"], vv["path"])
          if (b := _branch_of(p, nd["node"], int(nd["depth"]))) is not None}
    s = pq.read_table(paths.OUT_DIR / "sites.parquet",
                      columns=["site_id", "version_id", "coverage", "reading_id", "reading_raw"],
                      filters=[("cluster_id", "=", nd["cluster_id"]), ("level", "=", "family")]).to_pandas()
    s = s[s["version_id"].isin(br) & (s["coverage"] == "covered") & s["reading_id"].notna()]
    s["branch"] = s["version_id"].map(br)
    rows = []
    for sid, g in s.groupby("site_id", sort=True):
        per = g.groupby("branch")["version_id"].nunique()
        base = g.loc[g["reading_id"] == 0, "reading_raw"].fillna("")
        for r_, h in g.groupby("reading_id"):
            if int(r_) == 0 or (sid, int(r_)) not in tel:
                continue
            held = h.groupby("branch")["version_id"].nunique()
            m, rc = tel[(sid, int(r_))]
            raw = h["reading_raw"].fillna("")
            rows.append({"site_id": sid, "reading_id": int(r_), "reading": raw.mode().iloc[0] if len(raw) else "",
                         "instead_of": base.mode().iloc[0] if len(base) else "", "versions": int(h["version_id"].nunique()),
                         "covered": int(g["version_id"].nunique()), "lines": int(len(held)),
                         "lines_whole": int(sum(held[b] == per[b] >= 2 for b in held.index)),
                         "lines_covered": int(len(per)), "lines_two": int((per >= 2).sum()),
                         "multiplier": float(m), "recurrence": float(rc)})
    rows.sort(key=lambda x: (-x["versions"], x["site_id"], x["reading_id"]))
    nk = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "nickname"]).to_pandas()
    names = dict(zip(nk["id"].astype(int), nk["nickname"]))
    return {"report_id": rid, "node": nd["node"], "narrator": int(nd["narrator"]),
            "name": names.get(int(nd["narrator"]), ""), "versions": int(nd["n"]), "branches": int(nd["branches"]),
            "p": float(nd["p"]) if np.isfinite(nd["p"]) else None, "passed": bool(nd["passed"]),
            "readings": len(rows), "rows": rows[:top]}


# ---------------------------------------------------------------- the whole

def score(half: str, variant: str | None = None) -> dict:
    labels = R1.label_weights()
    with round2():
        c = load(half, variant)
        s = A.score_all(c, labels)
    g7 = gate7()
    s["gate7"] = g7
    if not g7.get("ok", False):
        for p in s["Q4"]["predictions"]:
            p["would_be"], p["score"] = p["score"], "not scored (gate 7)"
    s["Q7"] = q7(c, labels)
    s["predictions"] = s["predictions"] + s["Q7"]["predictions"]
    s["slot_map"] = slot_map(c)
    s.pop("gold", None)
    s["gold"] = gold(c)
    s["example_319"] = A.report_319(c)
    s["readings_319"] = readings_319(c)
    s["telling_case"] = telling_case(c)
    s["half"], s["variant"] = half, variant
    s["run"] = run2.run_dir(half, variant).relative_to(paths.OUT_DIR).as_posix()     # not the folder on this machine
    return s


def _headline(s: dict) -> dict:
    g = lambda q, k: s.get(q, {}).get("estimates", {}).get(k, {})  # noqa: E731
    return {"pass_below": g("Q1", "pass_below").get("point"), "pass_companion": g("Q1", "pass_companion").get("point"),
            "V": g("Q2", "V").get("point"), "G": g("Q2", "G").get("point"),
            "flagged": s.get("Q3", {}).get("secondary", {}).get("overall", {}).get("point"),
            "rho": g("Q4", "rho").get("point"), "cl_ratio": g("Q5", "cl_ratio").get("point"),
            "nested": g("Q6", "nested_all").get("point")}


def robustness(half: str) -> dict:
    """§12: every primary prediction under each variant: round 1's list (the run variants under
    run_<half>/variants/, `itibar.wording2.run2 --robustness`; trusted from level 4; the strict verified depth),
    the unweighted statistic, each tellingness factor alone, round 1's credit rule (Q4, Q5 on narrators_round1, Q7),
    and Q7's variants (opinion-only narrators on their side; the stock threshold at 2, 5 and 10 groups)."""
    labels = R1.label_weights()
    d0 = run2.run_dir(half)
    runs = {"primary": (d0, 3, False, None), "trusted_4": (d0, 3 + 1, False, None),
            "strict_depth": (d0, 3, True, None), "credit_round1": (d0, 3, False, "narrators_round1.parquet")}
    du = run2.run_dir(half, "unweighted")
    if (du / "nodes.parquet").exists():
        runs["unweighted"] = (du, 3, False, None)
    vd = d0 / "variants"
    if vd.exists():
        for d in sorted(p for p in vd.iterdir() if (p / "nodes.parquet").exists()):
            runs[d.name] = (d, 3, False, None)
    out = {}
    g7 = gate7()
    with round2():
        sh_ = A.shared_inputs()
        for name, (d, tm, strict, nar) in runs.items():
            c = A.load(d, tm, strict, shared=sh_)
            c.post = posterior(half)
            if nar:
                c.t["narrators"] = pq.read_table(d / nar).to_pandas()
            s = A.score_all(c, labels if name in ("primary", "trusted_4", "strict_depth", "credit_round1",
                                                  "unweighted") else None, secondary=False)
            preds = s["predictions"]
            if not g7.get("ok", False):         # as in the scored run: Q4 is not scored, its would-be score kept
                preds = [{**p, "score": f"not scored (gate 7; would be {p['score']})"} if p["question"] == "Q4"
                         else p for p in preds]
            if name in ("primary", "credit_round1", "unweighted"):
                q = q7(c, labels, variants=False) if name != "credit_round1" else \
                    q7(c, labels)["variants"]["credit_round1"]
                preds = preds + q["predictions"]
            out[name] = {f"{p['question']}|{p['part']}|{p['account']}": p["score"] for p in preds}
            out[name]["_headline"] = _headline(s)
            print(name, flush=True)
        c = load(half)
        qv = q7(c, labels)
    out["q7_with_opinion"] = {f"{p['question']}|{p['part']}|{p['account']}": p["score"]
                              for p in qv["variants"]["with_opinion"]["predictions"]}
    out["q7_stock_groups"] = qv.get("stock_groups", {})
    A.write(out, d0 / "robustness.json")
    return out


def instrument_check(half: str) -> dict:
    """The compilers' notes against the words on the half's reports (§11)."""
    u = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["report_id", "group_id"]).to_pandas().dropna()
    a = SP.assignment()
    hf = dict(zip(a["group_id"].astype(int), a["half"]))
    reps = set(u.loc[u["group_id"].astype(int).map(hf) == half, "report_id"])
    return NOTES.build(reports=reps, out_dir=run2.run_dir(half) / "notes")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording2.analysis2")
    ap.add_argument("--half", default=SP.DEV, choices=[SP.DEV, SP.HELD, "all"])
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--variant", default=None)
    ap.add_argument("--notes", action="store_true", help="the instrument check (§11)")
    ap.add_argument("--robustness", action="store_true", help="every prediction under every variant (§12)")
    a = ap.parse_args(argv)
    if a.half in (SP.HELD, "all") and not a.confirm:
        raise SystemExit("the held-out half is scored in the confirmation run only (--confirm)")
    if a.robustness:
        r = robustness(a.half)
        print(json.dumps({k: v.get("_headline") for k, v in r.items() if isinstance(v, dict)}, default=float)[:3000])
        return
    if a.notes:
        print(json.dumps(instrument_check(a.half), ensure_ascii=False, indent=1, default=float)[:3000])
        return
    s = score(a.half, a.variant)
    A.write(s, run2.run_dir(a.half, a.variant) / "scores.json")
    for p in s["predictions"]:
        print(f"{p['question']:3} {p['part'][:24]:24} {p['account']:10} {p['score']:9} n={p['n']}")


if __name__ == "__main__":
    main()


__all__ = ["score", "gold", "q7", "slot_map", "instrument_check", "telling_case", "robustness", "pd"]
