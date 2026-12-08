"""Round 2's bench gates (the brief's step 4; reports/wording2_predictions.md §6; DECISIONS D182).

Runs the round-2 instrument (`itibar.wording.core` with tellingness multipliers, `itibar.wording2.instrument`) on the
round-2 bench (`bench.wording2`: v4, the slot model at the chain-blind fit's values; its null twin; and gate 8's
stock bench, where stock switches are the only change and arise in each line on its own) and scores it against the
truth with round 1's gate functions (`itibar.wording.benchgate`), except:

- gate 6 (entry spans) is round 1's gate 7, scored on spans (D166), on the changes planted on narrators' edges (the
  vulgate pull's book-level changes left out);
- gate 7 (fidelity) uses the strand credit rule (`itibar.wording2.credit`) and must reach rho >= 0.5 for Q4 to be
  scored;
- gate 8: on the stock bench, the pass share of testable nodes is at most 0.055 and its interval's lower bound at most
  0.05 (polygenesis is not taken for descent).

m3, m3_mixed and m6 are set again on this bench, as round 1 set them on its own. The tellingness formula is chosen
here (`choose`): over a small grid of (alpha, beta, gamma), the one with the highest power (gate 2) among those that
pass gates 1 and 8; ties to the smaller exponents. Writes bench/wording2/gate.json (and choose.json).

    python -m itibar.wording2.benchgate2 [--choose] [--workers N]
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from itibar import bench
from itibar.wording import benchgate as BG
from itibar.wording import core, stats
from itibar.wording2 import credit, instrument
from itibar.wording2 import measure as M

GATE = bench.WORDING2_DIR / "gate.json"
CHOOSE = bench.WORDING2_DIR / "choose.json"
GRID = {"alpha": (0.0, 0.5, 1.0, 2.0), "beta": (0.0, 1.0, 2.0), "gamma": (0.0, 1.0)}


def telling_table(base: Path):
    """The tellingness inputs of a bench: recurrence and meaning change from the corpus's lexicon (the bench's words
    are the corpus's), conflict shares from the bench's own sites."""
    p = base / "out" / "telling.parquet"
    if not p.exists():
        lex = pq.read_table(M.OUT / "lexicon.parquet").to_pandas()
        t = M.telling_inputs(base / "out", lex)
        t.to_parquet(p, index=False)
    return pq.read_table(p).to_pandas()


def run(base: Path, f: dict, opts: core.Opts | None = None, workers: int | None = None, I=None):
    I = I or core.load(base / "out", base / "parquet", pair_level=True)
    instrument.attach(I, telling_table(base), f)
    return I, core.run(I, opts or core.default_opts(), workers=workers)


def edge_changes(T: BG.Truth) -> BG.Truth:
    """The truth with the vulgate pull's changes left out: a late book setting a word back to the common form is not
    a change on a narrator's edge, so gate 6 (is the planted edge's student in the entry's span?) cannot score it."""
    import copy
    t = copy.copy(T)
    t.m = T.m[T.m["cls"] != "vulgate"].reset_index(drop=True)
    return t


def g_stock(res_stock: dict) -> dict:
    out = BG.g_null(res_stock)
    return out


def g_fidelity2(res: dict, T: BG.Truth, base: Path, min_opps: int) -> dict:
    rw = pq.read_table(base / "parquet" / "rawis.parquet", columns=["id", "tabaka"]).to_pandas()
    tab = dict(zip(rw["id"], rw["tabaka"]))
    care = dict(zip(T.n["rawi_id"], T.n["carefulness"]))
    out = {}
    for name, fn in (("strand", lambda: credit.fidelity(res["entries"], res["opps"], tab, BG.MEANING, min_opps)),
                     ("round1", lambda: stats.fidelity(res["entries"], res["opps"], tab, BG.MEANING, min_opps))):
        fid = fn()
        r = fid[fid["ranked"] & fid["narrator"].isin(care.keys())]
        rho = stats.spearman(r["rate"].to_numpy(), r["narrator"].map(care).to_numpy())
        out[name] = {"narrators": int(len(r)), "rho": rho}
    out["ok"] = bool(out["strand"]["narrators"] >= 100 and out["strand"]["rho"] >= 0.5)
    return out


def choose(workers: int | None = None) -> dict:
    """The tellingness formula: power on the main bench among the settings that pass gate 1 (null) and gate 8
    (stock). The inputs load once per bench."""
    main_dir, null_dir, stock_dir = (bench.WORDING2_DIR / k for k in ("main", "null", "stock"))
    T = BG.Truth(main_dir)
    Im = core.load(main_dir / "out", main_dir / "parquet", pair_level=True)
    In = core.load(null_dir / "out", null_dir / "parquet", pair_level=True)
    Is = core.load(stock_dir / "out", stock_dir / "parquet", pair_level=True)
    rows = []
    for a in GRID["alpha"]:
        for b in GRID["beta"]:
            for g in GRID["gamma"]:
                f = {"alpha": a, "beta": b, "gamma": g}
                _, rm = run(main_dir, f, workers=workers, I=Im)
                rt = BG.report_tradition(rm, T)
                _, rn = run(null_dir, f, workers=workers, I=In)
                _, rs = run(stock_dir, f, workers=workers, I=Is)
                p, n, s = BG.g_power(rm, rt, T), BG.g_null(rn), g_stock(rs)
                rows.append({**f, "power": p["share"], "testable": p["testable"], "null": n["share"],
                             "null_ok": n["ok"], "stock": s["share"], "stock_ok": s["ok"]})
                print(json.dumps(rows[-1]), flush=True)
    ok = [r for r in rows if r["null_ok"] and r["stock_ok"]]
    best = max(ok, key=lambda r: (round(r["power"], 3), -r["alpha"], -r["beta"], -r["gamma"])) if ok else None
    out = {"grid": rows, "chosen": {k: best[k] for k in ("alpha", "beta", "gamma")} if best else None}
    CHOOSE.write_text(json.dumps(BG._clean(out), indent=1) + "\n", encoding="utf-8")
    return out


def gate(workers: int | None = None, f: dict | None = None) -> dict:
    f = f or instrument.formula()
    opts = core.default_opts()
    main_dir, null_dir, stock_dir = (bench.WORDING2_DIR / k for k in ("main", "null", "stock"))
    T = BG.Truth(main_dir)
    I, res = run(main_dir, f, opts, workers)
    _, res_null = run(null_dir, f, opts, workers)
    _, res_null_u = run(null_dir, f, replace(opts, strata=False), workers)
    _, res_stock = run(stock_dir, f, opts, workers)
    _, res_unw = run(main_dir, {"alpha": 0.0, "beta": 0.0, "gamma": 0.0}, opts, workers, I=None)
    rt = BG.report_tradition(res, T)
    nodes = stats.declare(res["nodes"])
    sc = stats.scores(res["versions"])
    sc["tradition"] = sc["version_id"].map(T.trad)
    vmax = sc.groupby(["version_id", "tradition"])["D"].max().reset_index()
    vmax = vmax[vmax["tradition"].map(T.honest)]
    hv = BG.halves(T)
    va, vb = vmax[vmax["tradition"].map(hv) == 0], vmax[vmax["tradition"].map(hv) == 1]
    m3 = stats.calibrate(va["D"].to_numpy(), 0.05)
    held = float((vb["D"] >= m3).mean())
    xmax = sc.groupby(["version_id", "tradition"])["mixed"].max().reset_index()
    xmax = xmax[xmax["tradition"].map(T.honest)]
    m3x = stats.calibrate(xmax.loc[xmax["tradition"].map(hv) == 0, "mixed"].to_numpy(), 0.05)
    held_x = float((xmax.loc[xmax["tradition"].map(hv) == 1, "mixed"] >= m3x).mean())
    pairs = res["pairs"]
    sibD = [d for a, b, d in zip(pairs["A"], pairs["B"], pairs["D"])
            if T.role.get(rt.get(b)) == "sibling" and rt.get(a) == T.partner.get(rt.get(b))]
    m6 = stats.calibrate(np.asarray(sibD), 0.10)
    core._init(I, opts)
    fl = stats.flags(res["versions"], m3, m3x)
    spec = bench.wording2_spec("main")
    out = {"bench": {"version": spec.version, "spec": spec.__dict__}, "telling": f,
           "m3": m3, "m3_mixed": m3x, "m6": m6, "sibling_pairs": len(sibD),
           "thresholds_exact": {"m3": repr(m3), "m3_mixed": repr(m3x), "m6": repr(m6)},
           "gate1_null": BG.g_null(res_null), "gate1_null_unstratified": BG.g_null(res_null_u),
           "gate2_power": BG.g_power(res, rt, T),
           "gate2_power_unweighted": BG.g_power(res_unw, BG.report_tradition(res_unw, T), T),
           "gate3_depth": BG.g_depth(I, res, nodes, rt, T),
           "gate4_detection": BG.g_detect(res, fl, rt, T, m3, m6, sc, m3x),
           "gate5_honest_held_out": {"calibration_versions": len(va), "held_out_versions": len(vb),
                                     "held_out_flagged": held, "held_out_mixed": held_x, "ok": bool(held <= 0.06)},
           "gate6_entry_spans": BG.g_entries(res, edge_changes(T)),
           "gate7_fidelity": g_fidelity2(res, T, main_dir, int(core.cfg()["min_opportunities"])),
           "gate8_stock": g_stock(res_stock),
           "strands": credit.strand_lengths(res["opps"])}
    det = out["gate4_detection"]
    out["passed"] = {"1": out["gate1_null"]["ok"], "2": out["gate2_power"]["ok"], "3": out["gate3_depth"]["ok"],
                     "4": all(det[k]["ok"] for k in ("copy_branch", "dive", "swap_companion", "mix_teachers")),
                     "5": out["gate5_honest_held_out"]["ok"], "6": out["gate6_entry_spans"]["ok"],
                     "7": out["gate7_fidelity"]["ok"], "8": out["gate8_stock"]["ok"]}
    out["passed_by_type"] = {k: det[k]["ok"] for k in ("copy_branch", "dive", "swap_companion", "mix_teachers")}
    out["invented_strand_ok"] = det["invented_strand"]["ok"]
    out["all_passed"] = all(out["passed"].values())
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording2.benchgate2")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--choose", action="store_true")
    ap.add_argument("--out", type=Path, default=GATE)
    a = ap.parse_args(argv)
    if a.choose:
        print(json.dumps(BG._clean(choose(a.workers)), indent=1))
        return
    res = BG._clean(gate(a.workers))
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
