"""The one real run of 3b (step 4; reports/wording_predictions.md §2-§3, §9): the wording tests on the corpus with the
settings frozen on the bench, and the robustness variants.

    python -m itibar.wording.run [--variants] [--workers N]

-> out/wording/nodes.parquet (every node: the test, passed / declared / reversed), reports.parquet (testable and
verified depth), versions.parquet (mismatch flags), entries.parquet, narrators.parquet (fidelity), opps.parquet,
pairs.parquet and lines.parquet (companions), summaries.json (the worlds' nine summaries on the corpus), run.json;
variants under out/wording/variants/<name>/ with the same tables."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import pyarrow.parquet as pq

from itibar import paths
from itibar.wording import core, stats, worlds

OUT = paths.OUT_DIR / "wording"
MEANING = {  # population P(changed) by class (reports/text.md §11)
    "spelling": 0.067, "order": 0.019, "addition": 0.292, "omission": 0.357, "prophet_title": 0.0,
    "function_word": 0.043, "segment": 0.236, "same_root": 0.140, "substitution": 0.376}
LABEL_WEIGHT = {"changed": 1.0, "unsure": 0.5, "same": 0.0}
CORE_VARIANTS = {
    "attribution_last": {"attribution": "last"},
    "weights_uniform": {"weights": "uniform"},
    "null_unstratified": {"strata": False},
    "copies_kept": {"copies": True},
    "asserted_in": {"asserted": True},
    "single_chain": {"single_only": True},
    "testable_20": {"min_arr": 20},
    "testable_200": {"min_arr": 200},
}
TEXT_VARIANTS = {"theta_0.10": {"theta": 0.10}, "family_0.4": {"family": 0.4}, "family_0.6": {"family": 0.6}}


def label_weights(out_dir: Path = paths.OUT_DIR) -> dict:
    """(cluster_id, site_id, reading_id) -> meaning weight for the labelled readings (`changed` 1, `unsure` 0.5,
    `same` 0), from the final labels of 3a's sample (labels/meaning.jsonl)."""
    from itibar.text import labels as L
    items = L.read_items()
    fin = L.final_labels()
    want = {(it["cluster_id"], int(it["site_no"])): k for k, it in items.items() if k in fin}
    if not want:
        return {}
    s = pq.read_table(out_dir / "sites.parquet", columns=["site_id", "cluster_id", "site_no", "level"],
                      filters=[("level", "=", "family")]).to_pandas().drop_duplicates(["site_id"])
    sid = {(c, int(n)): x for x, c, n in zip(s["site_id"], s["cluster_id"], s["site_no"]) if (c, int(n)) in want}
    out = {}
    for (c, n), k in want.items():
        if (c, n) in sid:
            out[(c, sid[(c, n)], int(items[k]["reading_id"]))] = LABEL_WEIGHT[fin[k]["label"]]
    return out


def tables(I: core.Inputs, res: dict, dest: Path, labels: dict | None = None) -> dict:
    """Write one run's tables; return its headline counts."""
    c = core.cfg()
    m3, m3x, m6 = float(c["m3"]), float(c["m3_mixed"]), float(c["m6"])
    dest.mkdir(parents=True, exist_ok=True)
    nodes = stats.declare(res["nodes"])
    dp = stats.depths(nodes)
    reps = res["reports"].merge(dp, on="report_id", how="left") if len(res["reports"]) else dp
    fl = stats.flags(res["versions"], m3, m3x)
    v = res["versions"].merge(fl[["report_id", "version_id", "scored", "D_max", "mixed_max", "flagged",
                                  "mixed_flag", "flag_depth", "flag_branch", "flag_kind"]],
                              on=["report_id", "version_id"], how="left")
    rw = pq.read_table(paths.PARQUET_DIR / "rawis.parquet", columns=["id", "tabaka"]).to_pandas()
    fid = stats.fidelity(res["entries"], res["opps"], dict(zip(rw["id"], rw["tabaka"])), MEANING,
                         int(c["min_opportunities"]), labels)
    pairs = res["pairs"].copy()
    if len(pairs):
        pairs["nested"] = pairs["D"] >= m6
    ln = stats.lines(res["pairs"], m6)
    for name, df in (("nodes", nodes), ("reports", reps), ("versions", v), ("entries", res["entries"]),
                     ("narrators", fid), ("opps", res["opps"]), ("pairs", pairs), ("lines", ln)):
        df.to_parquet(dest / f"{name}.parquet", index=False)
    t = nodes[nodes["testable"].fillna(False).astype(bool)]
    return {"nodes": len(nodes), "testable": len(t), "reports": len(reps), "versions": len(v),
            "scored": int(fl["scored"].fillna(False).sum()), "entries": int((res["entries"]["placed"] == "entry").sum())
            if len(res["entries"]) else 0, "narrators_ranked": int(fid["ranked"].sum()) if len(fid) else 0,
            "pairs": len(pairs), "skipped": res["skipped"]}


def primary(workers: int | None = None) -> dict:
    I = core.load(paths.OUT_DIR, paths.PARQUET_DIR, paths.OUT_DIR / "network")
    opts = core.default_opts()
    res = core.run(I, opts, workers=workers)
    labels = label_weights()
    info = tables(I, res, OUT, labels)
    c = core.cfg()
    # the worlds' summaries are taken on the worlds' 1,000 sampled reports (§3.7: the same sample for the real
    # summaries and for every world)
    if (worlds.DIR / "sample.json").exists():      # not on the CI fixture, which has no worlds
        samp = set(worlds.load_sample())
        sub = {k: (v[v["report_id"].isin(samp)] if k in ("nodes", "versions") else v) for k, v in res.items()}
        summ = worlds.summaries(sub, worlds.levels(paths.PARQUET_DIR), float(c["m3"]), float(c["m3_mixed"]))
        summ["sample_reports"] = int(sub["nodes"]["report_id"].nunique())
        (OUT / "summaries.json").write_text(json.dumps(summ, indent=1, default=float) + "\n", encoding="utf-8")
    info.update(labelled_readings=len(labels), opts={k: v for k, v in opts.__dict__.items()})
    return info


def rebuild_text(name: str, ch: dict, workers: int) -> Path:
    """A text layer rebuilt with one setting changed (units at another theta, or families linked at another share),
    the earlier outputs (texts, morph, chains, the network's chains) linked from the corpus's."""
    from itibar.text import digest
    d = OUT / "variants" / name / "text"
    d.mkdir(parents=True, exist_ok=True)
    for rel in list(digest.UPSTREAM) + ["texts.parquet", "morph.parquet"]:
        dst = d / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            dst.symlink_to((paths.OUT_DIR / rel).resolve())
    env = dict(os.environ, ITIBAR_OUT_DIR=str(d))
    mods = []
    if "theta" in ch:
        mods.append(f"from itibar.text import units as M; M.build(workers={workers}, theta={ch['theta']})")
    else:
        for f in ("units.parquet",):
            if not (d / f).exists():
                (d / f).symlink_to((paths.OUT_DIR / f).resolve())
    if "family" in ch:
        env["ITIBAR_FAMILY_MUTUAL"] = str(ch["family"])     # read at import, so spawned workers see it too
    mods.append(f"from itibar.text import align as A; assert A.FAMILY_MUTUAL == {ch.get('family', 0.5)}; "
                f"A.build(workers={workers})")
    for code in mods:
        subprocess.run([sys.executable, "-c", code], env=env, check=True, stdout=subprocess.DEVNULL)
    return d


def variants(workers: int | None = None, only: list[str] | None = None) -> dict:
    out = {}
    labels = label_weights()
    for name, ch in CORE_VARIANTS.items():
        if only and name not in only:
            continue
        I = core.load(paths.OUT_DIR, paths.PARQUET_DIR, paths.OUT_DIR / "network")
        res = core.run(I, core.default_opts(**ch), workers=workers)
        out[name] = tables(I, res, OUT / "variants" / name, labels)
    for name, ch in TEXT_VARIANTS.items():
        if only and name not in only:
            continue
        d = rebuild_text(name, ch, workers or 8)
        I = core.load(d, paths.PARQUET_DIR, paths.OUT_DIR / "network")
        res = core.run(I, core.default_opts(), workers=workers)
        out[name] = tables(I, res, OUT / "variants" / name, label_weights(d))
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.wording.run")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--variants", action="store_true", help="the robustness variants too (§9)")
    ap.add_argument("--only", nargs="*", help="these variants only")
    ap.add_argument("--no-primary", action="store_true")
    a = ap.parse_args(argv)
    info = {}
    if not a.no_primary:
        info["primary"] = primary(a.workers)
    if a.variants or a.only:
        info["variants"] = variants(a.workers, a.only)
    old = json.loads((OUT / "run.json").read_text(encoding="utf-8")) if (OUT / "run.json").exists() else {}
    old.update(info)
    (OUT / "run.json").write_text(json.dumps(old, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps({k: (v if k != "variants" else list(v)) for k, v in info.items()}, indent=1, default=str))


if __name__ == "__main__":
    main()
