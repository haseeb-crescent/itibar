"""The bench gate of 3b (reports/wording_predictions.md §6; DECISIONS D159-).

Runs `wording.core` on 3b's bench (`bench.wording`: the main bench and its null twin, v3) and scores every test
against the truth: false positives on the null (gate 1), power (2), testable depth (3), forgery detection (4),
invented strands (5), the honest flag rate on held-out traditions (6), entry points (7) and fidelity (8). It sets the
bench's values on the way: m3 (5% of honest versions flagged, on one half of the traditions without forgery) and m6
(at most 10% of siblings nested). Writes bench/wording/gate.json.

How the plan's words are made operational here (D161):
- honest traditions are those without a forgery; a report belongs to the tradition most of its versions come from;
- a detection rate is over all 120 planted (one whose version left no evidence counts as missed), with a Wilson
  interval (the brief's ±9 points for 120 is the normal interval's width at a rate of one half);
- the honest comparator of a detection rate is the same check on the target the generator would have picked, in
  traditions without forgery (copy_branch and dive part from their source at the companion, so: honest versions
  flagged at the companion; mix_teachers: the mixer's two teachers part at the companion, so: below a depth-2 node
  with a sibling teacher line, any version sitting with another branch or mixed at the companion; swap_companion:
  siblings nested);
- a planted change is recovered when an accepted entry's carriers match the versions holding it (Jaccard >= 0.8;
  one change per distinct holder set, so a retelling counts once)."""

from __future__ import annotations

import argparse
import json
import zlib
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import bench
from itibar.wording import core, stats

GATE = bench.WORDING_DIR / "gate.json"
MEANING = {  # population P(changed) by class (reports/text.md §11)
    "spelling": 0.067, "order": 0.019, "addition": 0.292, "omission": 0.357, "prophet_title": 0.0,
    "function_word": 0.043, "segment": 0.236, "same_root": 0.140, "substitution": 0.376}


def halves(T: "Truth") -> dict:
    """Calibration (0) and check (1) halves of the traditions without forgery: within each role, in hash order,
    alternately (so a big report or the composites do not all fall on one side; D161)."""
    out = {}
    by = defaultdict(list)
    for tr in T.t["tradition"]:
        if T.honest(tr):
            by[T.role.get(tr)].append(tr)
    for role in sorted(by, key=str):
        for k, tr in enumerate(sorted(by[role], key=lambda x: (zlib.crc32(x.encode()), x))):
            out[tr] = k % 2
    return out


class Truth:
    def __init__(self, base: Path):
        tr = base / "truth"
        self.v = pq.read_table(tr / "versions.parquet", columns=[
            "version_id", "tradition", "role", "kind", "basis", "chains", "source_chain", "book_id", "companion",
            "true_companion", "token_ids"]).to_pandas()
        self.f = pq.read_table(tr / "forgeries.parquet").to_pandas()
        self.t = pq.read_table(tr / "traditions.parquet").to_pandas()
        self.m = pq.read_table(tr / "mutations.parquet").to_pandas()
        self.n = pq.read_table(tr / "narrators.parquet").to_pandas()
        self.trad = dict(zip(self.v["version_id"], self.v["tradition"]))
        self.forged = dict(zip(self.f["tradition"], self.f["type"]))
        self.detail = {t: json.loads(d) for t, d in zip(self.f["tradition"], self.f["detail"])}
        self.role = dict(zip(self.t["tradition"], self.t["role"]))
        self.partner = dict(zip(self.t["tradition"], self.t["partner"]))
        self.src = dict(zip(self.v["version_id"], self.v["source_chain"]))
        self.tokens = {v: set(t) for v, t in zip(self.v["version_id"], self.v["token_ids"])}

    def honest(self, tradition: str | None) -> bool:
        return tradition is not None and tradition not in self.forged


def run(base: Path, opts: core.Opts | None = None, workers: int | None = None) -> tuple[core.Inputs, dict]:
    I = core.load(base / "out", base / "parquet")
    return I, core.run(I, opts or core.default_opts(), workers=workers)


def report_tradition(res: dict, T: Truth) -> dict:
    """report -> the tradition most of its versions come from."""
    out = {}
    for rep, g in res["versions"].groupby("report_id"):
        c = Counter(T.trad.get(v) for v in g["version_id"])
        out[rep] = c.most_common(1)[0][0]
    return out


# ---------------------------------------------------------------- gates

def g_null(res_null: dict) -> dict:
    n = res_null["nodes"]
    t = n[n["testable"].fillna(False).astype(bool)]
    x, k = int((t["p"] <= 0.05).sum()), len(t)
    lo, hi = stats.clopper_pearson(x, k)
    return {"testable": k, "passed": x, "share": x / k if k else np.nan, "ci": [lo, hi],
            "share_mean_stat": float((t["p_mean"] <= 0.05).mean()) if k else np.nan,
            "ok": bool(k and x / k <= 0.055 and lo <= 0.05)}


def g_power(res: dict, rt: dict, T: Truth) -> dict:
    n = res["nodes"]
    t = n[n["testable"].fillna(False).astype(bool) & n["report_id"].map(lambda r: T.honest(rt.get(r)))]
    x, k = int((t["p"] <= 0.05).sum()), len(t)
    lo, hi = stats.clopper_pearson(x, k)
    return {"testable": k, "passed": x, "share": x / k if k else np.nan, "ci": [lo, hi],
            "share_mean_stat": float((t["p_mean"] <= 0.05).mean()) if k else np.nan,
            "by_depth": {int(d): [int(len(g)), round(float((g["p"] <= 0.05).mean()), 3)]
                         for d, g in t.groupby("depth")},
            "ok": bool(k and x / k >= 0.50)}


def true_depths(I: core.Inputs, T: Truth, min_arr: int) -> dict:
    """Testable depth on the truth: each tradition's versions with words (no book copies), each on its source chain
    (the chain whose text was written), grouped by tradition and claimed companion; the same testable rule."""
    texts = I.texts
    by = defaultdict(list)
    for vid, tr, kind, sc in zip(T.v["version_id"], T.v["tradition"], T.v["kind"], T.v["source_chain"]):
        if kind in core.NO_WORDS or vid not in texts:
            continue
        if texts[vid][7] is not None:       # a book copy (copy_of): out by the rule
            continue
        p = I.path.get(int(sc))
        if not p:
            continue
        by[(tr, p[0])].append((p, texts[vid][8]))
    out = {}
    for key, items in by.items():
        nodes = defaultdict(list)
        for i, (p, comp) in enumerate(items):
            for j in range(len(p)):
                br = ("n", p[j + 1]) if j + 1 < len(p) else ("c", comp)
                nodes[p[:j + 1]].append((i, br))
        best = None
        for pre in sorted(nodes, key=len):
            if best is not None and len(pre) - 1 > best:
                break
            its = nodes[pre]
            keys = sorted({b for _, b in its}, key=str)
            if len(keys) < 2:
                continue
            code = {k: c for c, k in enumerate(keys)}
            lab = np.asarray([code[b] for _, b in its])
            cc = {}
            comp = np.asarray([cc.setdefault(items[i][1], len(cc)) for i, _ in its])
            same = lab[:, None] == lab[None, :]
            diff = comp[:, None] != comp[None, :]
            if not (same & diff).any() or not (~same & diff).any():
                continue
            if core.arrangements(lab, core.node_strata(comp, True)) >= min_arr:
                best = len(pre) - 1
        out[key] = best
    return out


def g_depth(I: core.Inputs, res: dict, nodes: pd.DataFrame, rt: dict, T: Truth) -> dict:
    est = stats.depths(nodes).set_index("report_id")["testable_depth"].to_dict()
    tru = true_depths(I, T, core.O.min_arr)
    comp_of = dict(zip(res["reports"]["report_id"], res["reports"]["companion"]))
    d, both, only_est, only_true = [], 0, 0, 0
    for rep, tr in rt.items():
        a = est.get(rep)
        b = tru.get((tr, comp_of.get(rep)))
        if a is None and b is None:
            continue
        if a is None:
            only_true += 1
            continue
        if b is None:
            only_est += 1
            continue
        both += 1
        d.append(a - b)
    d = np.asarray(d, float)
    return {"reports": both, "only_estimated": only_est, "only_true": only_true,
            "mean_difference": float(d.mean()) if len(d) else np.nan,
            "exact": float((d == 0).mean()) if len(d) else np.nan,
            "ok": bool(len(d) and abs(d.mean()) <= 0.25 and (d == 0).mean() >= 0.70)}


def _versions_of_chain(T: Truth, sid: int) -> list[int]:
    return [v for v, s in T.src.items() if s == sid]


def g_detect(res: dict, fl: pd.DataFrame, rt: dict, T: Truth, m3: float, m6: float, sc: pd.DataFrame,
             m3x: float) -> dict:
    """Gate 4 (and the honest comparators) and gate 5."""
    fl = fl.copy()
    fl["tradition"] = fl["version_id"].map(T.trad)
    hit_at = sc[sc["D"] >= m3].groupby("version_id")["depth"].apply(set).to_dict()
    mix_at = sc[sc["mixed"] >= m3x].groupby("version_id")["depth"].apply(set).to_dict()

    def top_hit(v):
        return 0 in hit_at.get(v, ()) or 0 in mix_at.get(v, ())
    flagged = set(fl.loc[fl["flagged"].fillna(False).astype(bool), "version_id"])
    paths_of = dict(zip(res["versions"]["version_id"], res["versions"]["path"]))
    pairs = res["pairs"]
    pair_D = {(a, b): d for a, b, d in zip(pairs["A"], pairs["B"], pairs["D"])} if len(pairs) else {}
    rep_of = defaultdict(set)
    for rep, v in zip(res["versions"]["report_id"], res["versions"]["version_id"]):
        rep_of[v].add(rep)
    out = {}
    det = defaultdict(list)
    for tr, kind in T.forged.items():
        d = T.detail[tr]
        if kind in ("copy_branch", "dive"):
            vs = [v for v in _versions_of_chain(T, d["chain"]) if v in paths_of and v in set(fl["version_id"])]
            if not vs:
                det[kind].append(None)
                continue
            det[kind].append(any(0 in hit_at.get(v, ()) for v in vs))
        elif kind == "swap_companion":
            vs = _versions_of_chain(T, d["chain"])
            got = None
            for v in vs:
                for b in rep_of.get(v, ()):
                    cl = b.rsplit("-", 1)[0]
                    a = f"{cl}-{d['true_companion']}"
                    if (a, b) in pair_D:
                        got = (got or False) or pair_D[(a, b)] >= m6
            det[kind].append(got)
        elif kind == "mix_teachers":
            pre = None
            for v, tt in T.trad.items():
                if tt != tr or v not in paths_of:
                    continue
                p = tuple(paths_of[v])
                if len(p) >= 3 and p[1] == d["own_teacher"] and p[2] == d["mixer"]:
                    pre = (pre or False) or top_hit(v)
            det[kind].append(pre)
        elif kind == "invented_strand":
            vs = [v for v, tt in T.trad.items() if tt == tr and v in paths_of]
            det[kind].append(any(v in flagged for v in vs) if vs else None)
    # honest comparators, per tradition without forgery
    hon = fl[fl["tradition"].map(lambda t: T.honest(t))]
    at0 = sc[sc["depth"] == 0]
    at0 = at0[at0["version_id"].isin(set(hon["version_id"]))]
    per_tr = at0.assign(tradition=at0["version_id"].map(T.trad), f=at0["D"] >= m3).groupby("tradition")["f"].mean()
    honest0 = float(per_tr.mean()) if len(per_tr) else np.nan
    mix_rates = []
    for tr, g in hon.groupby("tradition"):
        ps = [(tuple(p), v) for p, v in zip(g["path"], g["version_id"])]
        mids = defaultdict(list)
        for p, v in ps:
            if len(p) >= 3:
                mids[p[:3]].append(v)
        elig = [m for m in mids if any(o[1] != m[1] for o in mids)]
        if elig:
            mix_rates.append(np.mean([any(top_hit(v) for v in mids[m]) for m in elig]))
    honest_mix = float(np.mean(mix_rates)) if mix_rates else np.nan
    sib = []
    for rep, tr in rt.items():
        if T.role.get(tr) != "sibling":
            continue
        cl = rep.rsplit("-", 1)[0]
        for (a, b), dd in pair_D.items():
            if b == rep and a.startswith(cl + "-") and rt.get(a) == T.partner.get(tr):
                sib.append(dd >= m6)
    honest_sib = float(np.mean(sib)) if sib else np.nan
    honest = {"copy_branch": honest0, "dive": honest0, "mix_teachers": honest_mix, "swap_companion": honest_sib}
    for kind in ("copy_branch", "dive", "swap_companion", "mix_teachers"):
        xs = [bool(x) for x in det[kind]]
        x, k = int(sum(xs)), len(xs)
        lo, hi = stats.wilson(x, k)
        obs = [y for y in det[kind] if y is not None]
        out[kind] = {"planted": k, "with_evidence": len(obs), "detected": x, "rate": x / k if k else np.nan,
                     "ci": [lo, hi], "rate_with_evidence": float(np.mean(obs)) if obs else np.nan,
                     "honest": honest[kind],
                     "ok": bool(k and max(x / k - lo, hi - x / k) <= 0.09 and lo > honest[kind])}
    # gate 5: invented strands against traditions without forgery (any version flagged)
    inv = [bool(x) for x in det["invented_strand"] if x is not None]
    hon_any = [any(v in flagged for v in g["version_id"]) for _, g in hon.groupby("tradition")]
    rng = np.random.default_rng(stats.SEED)
    a, b = np.asarray(inv, float), np.asarray(hon_any, float)
    diffs = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(stats.BOOT)]
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    out["invented_strand"] = {"traditions": len(a), "flagged": float(a.mean()), "honest_flagged": float(b.mean()),
                              "difference_ci": [float(lo), float(hi)], "ok": bool(lo <= 0)}
    out["siblings_nested"] = {"pairs": len(sib), "share": honest_sib}
    return out


def g_entries(res: dict, T: Truth) -> dict:
    """Gate 7: planted changes recovered as accepted entries, and whether the entry narrator is the planted edge's
    student (or within one generation on the same line). Scored on the span the plan gives as the entry (D166): the
    entry narrator and the narrators above him up to the next branching, where a change leaves the same carriers
    wherever on that strand it entered; the entry narrator alone is reported beside it ("strict")."""
    e = res["entries"]
    e = e[e["placed"] == "entry"]
    vs = res["versions"]
    cl_of = dict(zip(vs["version_id"], vs["cluster_id"]))
    by_cl = defaultdict(list)
    for cid, cars, node, strand in zip(e["cluster_id"], e["carriers"], e["node"], e["strand"]):
        by_cl[cid].append((frozenset(cars), node, [int(x) for x in strand]))
    trad_vids = defaultdict(list)
    for v, tr in T.trad.items():
        if v in cl_of:
            trad_vids[tr].append(v)
    seen = set()
    n = exact = near = on = on_near = 0
    for tr, node, cls, old, new in zip(T.m["tradition"], T.m["node"], T.m["cls"], T.m["old"], T.m["new"]):
        if node.endswith("root") or cls == "contamination":
            continue
        vids = trad_vids.get(tr, [])
        if len(vids) < 4:
            continue
        new, old = set(new), set(old)
        holders = frozenset(v for v in vids if (new <= T.tokens[v] if new else not (old & T.tokens[v])))
        if len(holders) < 2 or len(holders) > len(vids) - 2 or (tr, holders) in seen:
            continue
        seen.add((tr, holders))
        mp = tuple(int(x) for x in node.removesuffix("/retold").split("/"))
        best, bnode, bstrand = 0.0, None, []
        for cid in {cl_of[v] for v in holders}:
            for cars, en, strand in by_cl.get(cid, ()):
                if not cars & holders:
                    continue
                j = len(cars & holders) / len(cars | holders)
                if j > best:
                    best, bnode, bstrand = j, en, strand
        if best < 0.8:
            continue
        n += 1
        ep = tuple(int(x) for x in bnode.split("/"))
        exact += ep[-1] == mp[-1]
        short, long_ = (ep, mp) if len(ep) <= len(mp) else (mp, ep)
        near += long_[:len(short)] == short and len(long_) - len(short) <= 1
        # the span: from the entry node up the strand; within one = one generation below the entry or above its top
        top = ep[:len(ep) - len(bstrand)]
        hit = ep[-1] == mp[-1] or mp[-1] in bstrand
        on += hit
        on_near += hit or (mp[:len(ep)] == ep and len(mp) - len(ep) == 1) or (
            top[:len(mp)] == mp and len(top) - len(mp) == 1)
    f = (lambda x: x / n) if n else (lambda x: np.nan)
    return {"recovered_accepted": n, "exact": f(on), "within_one": f(on_near), "strict_exact": f(exact),
            "strict_within_one": f(near), "ok": bool(n and on / n >= 0.70 and on_near / n >= 0.85),
            "strict_ok": bool(n and exact / n >= 0.70 and near / n >= 0.85)}


def g_fidelity(I: core.Inputs, res: dict, T: Truth, base: Path, min_opps: int) -> dict:
    rw = pq.read_table(base / "parquet" / "rawis.parquet", columns=["id", "tabaka"]).to_pandas()
    tab = dict(zip(rw["id"], rw["tabaka"]))
    fid = stats.fidelity(res["entries"], res["opps"], tab, MEANING, min_opps)
    care = dict(zip(T.n["rawi_id"], T.n["carefulness"]))
    r = fid[fid["ranked"] & fid["narrator"].isin(care.keys())]
    rho = stats.spearman(r["rate"].to_numpy(), r["narrator"].map(care).to_numpy())
    return {"narrators": len(r), "rho": rho, "ok": bool(len(r) >= 100 and rho >= 0.30)}


def gate(workers: int | None = None, opts: core.Opts | None = None) -> dict:
    opts = opts or core.default_opts()
    main_dir, null_dir = bench.WORDING_DIR / "main", bench.WORDING_DIR / "null"
    T = Truth(main_dir)
    I, res = run(main_dir, opts, workers)
    _, res_null = run(null_dir, opts, workers)
    _, res_null_u = run(null_dir, replace(opts, strata=False), workers)
    rt = report_tradition(res, T)
    nodes = stats.declare(res["nodes"])
    sc = stats.scores(res["versions"])
    sc["tradition"] = sc["version_id"].map(T.trad)
    # m3: 5% of honest versions (words of their own, at least one scored node) flagged, on half A; checked on half B
    vmax = sc.groupby(["version_id", "tradition"])["D"].max().reset_index()
    vmax = vmax[vmax["tradition"].map(T.honest)]
    hv = halves(T)
    va, vb = vmax[vmax["tradition"].map(hv) == 0], vmax[vmax["tradition"].map(hv) == 1]
    m3 = stats.calibrate(va["D"].to_numpy(), 0.05)
    held = float((vb["D"] >= m3).mean())
    xmax = sc.groupby(["version_id", "tradition"])["mixed"].max().reset_index()
    xmax = xmax[xmax["tradition"].map(T.honest)]
    m3x = stats.calibrate(xmax.loc[xmax["tradition"].map(hv) == 0, "mixed"].to_numpy(), 0.05)
    held_x = float((xmax.loc[xmax["tradition"].map(hv) == 1, "mixed"] >= m3x).mean())
    # m6: at most 10% of siblings nested
    pairs = res["pairs"]
    sibD = [d for a, b, d in zip(pairs["A"], pairs["B"], pairs["D"])
            if T.role.get(rt.get(b)) == "sibling" and rt.get(a) == T.partner.get(rt.get(b))]
    m6 = stats.calibrate(np.asarray(sibD), 0.10)
    core._init(I, opts)
    fl = stats.flags(res["versions"], m3, m3x)
    out = {"bench": {"version": bench.WORDING_SPEC.version, "spec": bench.WORDING_SPEC.__dict__},
           "m3": m3, "m3_mixed": m3x, "m6": m6, "sibling_pairs": len(sibD),
           # exact, for freezing in config (a flag is D >= m3; calibrate() returns the next float above a score)
           "thresholds_exact": {"m3": repr(m3), "m3_mixed": repr(m3x), "m6": repr(m6)},
           "gate1_null": g_null(res_null), "gate1_null_unstratified": g_null(res_null_u),
           "gate2_power": g_power(res, rt, T),
           "gate3_depth": g_depth(I, res, nodes, rt, T),
           "gate4_5_detection": g_detect(res, fl, rt, T, m3, m6, sc, m3x),
           "gate6_honest_held_out": {"calibration_versions": len(va), "held_out_versions": len(vb),
                                     "held_out_flagged": held, "held_out_mixed": held_x, "ok": bool(held <= 0.06)},
           "gate7_entries": g_entries(res, T),
           "gate8_fidelity": g_fidelity(I, res, T, main_dir, int(core.cfg()["min_opportunities"]))}
    det = out["gate4_5_detection"]
    out["passed"] = {"1": out["gate1_null"]["ok"], "2": out["gate2_power"]["ok"], "3": out["gate3_depth"]["ok"],
                     "4": all(det[k]["ok"] for k in ("copy_branch", "dive", "swap_companion", "mix_teachers")),
                     "5": det["invented_strand"]["ok"], "6": out["gate6_honest_held_out"]["ok"],
                     "7": out["gate7_entries"]["ok"], "8": out["gate8_fidelity"]["ok"]}
    out["passed_by_type"] = {k: det[k]["ok"] for k in ("copy_branch", "dive", "swap_companion", "mix_teachers")}
    out["gate7_strict_passed"] = out["gate7_entries"]["strict_ok"]
    out["all_passed"] = all(out["passed"].values())
    return out


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording.benchgate")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out", type=Path, default=GATE)
    a = ap.parse_args(argv)
    res = _clean(gate(a.workers))
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
