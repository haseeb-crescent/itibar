"""Round 2's runs of the instrument on the corpus (the brief's steps 5 and 7; DECISIONS D180-D182).

One run: round 1's node test (`itibar.wording.core`) with level `pair` sites and the tellingness weights
(`itibar.wording2.instrument`, the formula frozen in config/wording2.yaml), on the clusters of one half (or all),
written as round 1's tables (`itibar.wording.run.tables`) with round 2's thresholds and round 2's credit rule
(`narrators.parquet` from `itibar.wording2.credit`; round 1's rule beside it in `narrators_round1.parquet`). The
half's sampled reports give its real chain-aware summaries (round 1's nine, `real_chain_<half>.json` in the worlds'
folder), which the worlds are set against.

The development half runs while the instrument is built (exploratory). The held-out half runs once, in the
confirmation run (`--confirm`). `all` runs after the confirmation run, with the frozen code, for the site.

    python -m itibar.wording2.run2 --half development [--variant unweighted] [--workers N]
    python -m itibar.wording2.run2 --half held_out --confirm
    python -m itibar.wording2.run2 --half all --confirm
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

import pyarrow.parquet as pq

from itibar import paths
from itibar.wording import core, stats
from itibar.wording import run as R1
from itibar.wording import worlds as W1
from itibar.wording2 import credit, instrument
from itibar.wording2 import measure as M
from itibar.wording2 import split as SP
from itibar.wording2 import worlds2 as W2

OUT = paths.OUT_DIR / "wording2"
VARIANTS = {"unweighted": {"alpha": 0.0, "beta": 0.0, "gamma": 0.0}}
FACTORS = ("alpha", "beta", "gamma")      # robustness (§12): each factor of the chosen formula alone


def run_dir(half: str, variant: str | None = None) -> Path:
    """out/wording2/run_<half>[_<variant>]; the all-data run (after confirmation, for the site) writes round 1's tables
    straight into out/wording2/, beside slots, lexicon and compatibility."""
    if half == "all" and not variant:
        return OUT
    return OUT / (f"run_{half}" + (f"_{variant}" if variant else ""))


def clusters_of(half: str, I, out_dir: Path | None = None) -> list[str]:
    have = set(I.clusters)
    if half == "all":
        return sorted(have)
    return [c for c in W2.half_clusters(half, out_dir) if c in have]


def tables(I, res: dict, dest: Path, labels: dict | None, th: dict) -> dict:
    """Round 1's tables (`itibar.wording.run.tables`) with round 2's thresholds; narrators by round 2's credit rule
    (round 1's beside it)."""
    keep = core.cfg
    try:
        core.cfg = lambda: {**keep(), **th}            # round 1's writer reads the thresholds from the config
        info = R1.tables(I, res, dest, labels)
    finally:
        core.cfg = keep
    rw = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "tabaka"]).to_pandas()
    tab = dict(zip(rw["id"], rw["tabaka"]))
    mo = int(core.cfg()["min_opportunities"])
    pq_dest = dest / "narrators.parquet"
    pq_dest.rename(dest / "narrators_round1.parquet")
    fid = credit.fidelity(res["entries"], res["opps"], tab, R1.MEANING, mo, labels)
    fid.to_parquet(pq_dest, index=False)
    info["narrators_ranked"] = int(fid["ranked"].sum()) if len(fid) else 0
    info["strands"] = credit.strand_lengths(res["opps"]) if len(res["opps"]) else {}
    return info


def primary(half: str, confirm: bool = False, variant: str | None = None, workers: int | None = None) -> dict:
    if half in (SP.HELD, "all") and not confirm:
        raise SystemExit("the held-out half (and all data) run in the confirmation run only (--confirm)")
    I = core.load(paths.OUT_DIR, paths.PARQUET_DIR, paths.OUT_DIR / "network", pair_level=True)
    f = VARIANTS[variant] if variant else instrument.formula()
    att = instrument.attach(I, instrument.read_table(), f)
    opts = core.default_opts()
    res = core.run(I, opts, workers=workers, clusters=clusters_of(half, I))
    labels = R1.label_weights()
    th = instrument.thresholds()
    dest = run_dir(half, variant)
    info = tables(I, res, dest, labels, th)
    if half != "all" and (W2.DIR / f"sample_{half}.json").exists():
        samp = set(W2.load_sample(half))
        sub = {k: (v[v["report_id"].isin(samp)] if k in ("nodes", "versions") else v) for k, v in res.items()}
        summ = W1.summaries(sub, W1.levels(paths.PARQUET_DIR), th["m3"], th["m3_mixed"])
        summ["sample_reports"] = int(sub["nodes"]["report_id"].nunique())
        (dest / "summaries.json").write_text(json.dumps(summ, indent=1, default=float) + "\n", encoding="utf-8")
        if not variant:
            (W2.DIR / f"real_chain_{half}.json").write_text(json.dumps(summ, indent=1, default=float) + "\n",
                                                            encoding="utf-8")
    info.update(half=half, variant=variant, telling=att, thresholds=th, labelled_readings=len(labels),
                opts={k: v for k, v in replace(opts).__dict__.items()})
    (dest / "info.json").write_text(json.dumps(info, indent=1, default=str) + "\n", encoding="utf-8")
    return info


def robustness_names() -> list[str]:
    return list(R1.CORE_VARIANTS) + list(R1.TEXT_VARIANTS) + [f"{k}_only" for k in FACTORS]


def variants(half: str, confirm: bool = False, workers: int | None = None, only: list[str] | None = None) -> dict:
    """The robustness runs (§12 of the plan): round 1's list (§9 there: eight instrument settings and three rebuilt
    text layers) with the round-2 instrument, and each tellingness factor of the chosen formula alone, on one half
    -> run_<half>/variants/<name>/. A rebuilt text layer gets its own tellingness table (the corpus lexicon; conflict
    shares from its own sites) and its own clusters of the half (the split is by meaning group)."""
    if half in (SP.HELD, "all") and not confirm:
        raise SystemExit("the held-out half (and all data) run in the confirmation run only (--confirm)")
    labels = R1.label_weights()
    th = instrument.thresholds()
    f0 = instrument.formula()
    base = run_dir(half) / "variants"
    out = {}
    for name in robustness_names():
        if only and name not in only:
            continue
        f, opts, src = f0, core.default_opts(), paths.OUT_DIR
        tel = instrument.read_table()
        if name in R1.CORE_VARIANTS:
            opts = core.default_opts(**R1.CORE_VARIANTS[name])
        elif name in R1.TEXT_VARIANTS:
            keep = R1.OUT
            try:
                R1.OUT = run_dir(half)                      # the rebuilt layer under this run, not round 1's folder
                src = R1.rebuild_text(name, R1.TEXT_VARIANTS[name], workers or 8)
            finally:
                R1.OUT = keep
            p = src / "wording2_telling.parquet"
            if not p.exists():
                lex = pq.read_table(M.OUT / "lexicon.parquet").to_pandas()
                M.telling_inputs(src, lex).to_parquet(p, index=False)
            tel = pq.read_table(p).to_pandas()
            labels_v = R1.label_weights(src)
        else:
            k = name.removesuffix("_only")
            f = {x: (float(f0[x]) if x == k else 0.0) for x in FACTORS}
        I = core.load(src, paths.PARQUET_DIR, paths.OUT_DIR / "network", pair_level=True)
        att = instrument.attach(I, tel, f)
        res = core.run(I, opts, workers=workers, clusters=clusters_of(half, I, src))
        dest = base / name
        info = tables(I, res, dest, labels_v if name in R1.TEXT_VARIANTS else labels, th)
        info.update(telling=att, formula=f)
        (dest / "info.json").write_text(json.dumps(info, indent=1, default=str) + "\n", encoding="utf-8")
        out[name] = {k: info.get(k) for k in ("nodes", "testable", "reports", "versions")}
        print(name, json.dumps(out[name]), flush=True)
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording2.run2")
    ap.add_argument("--half", default=SP.DEV, choices=[SP.DEV, SP.HELD, "all"])
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--variant", default=None, choices=list(VARIANTS))
    ap.add_argument("--robustness", action="store_true", help="the robustness runs (§12)")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--workers", type=int, default=None)
    a = ap.parse_args(argv)
    if a.robustness:
        print(json.dumps(variants(a.half, a.confirm, a.workers, a.only), indent=1, default=str))
        return
    print(json.dumps(primary(a.half, a.confirm, a.variant, a.workers), indent=1, default=str))


if __name__ == "__main__":
    main()


__all__ = ["primary", "tables", "run_dir", "M", "stats"]
