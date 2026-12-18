"""Simulated worlds on the real chain trees (reports/wording_predictions.md §3.7; DECISIONS D169-).

The headline estimator for Q3. A world takes 1,000 sampled reports' real chain trees and books, writes texts down
them with the bench's generator (`bench.generate` with a world `Spec`): honest drift at the measured class rates,
passage moves and retellings, scaled by a drift and a retelling factor fixed beforehand from chain-blind summaries;
on each edge the wording comes from elsewhere with probability mu by the student's class; contamination replaces a
quarter to a third of the text with another line's with probability gamma per edge. The text layer and the wording
tests then run on it exactly as on the corpus, and the same nine summaries are taken. Rejection ABC with
local-linear adjustment turns the real summaries into a posterior for the mismatch rate per edge.

    python -m itibar.wording.worlds sample        # the 1,000 reports (structure only: no wording statistic)
    python -m itibar.wording.worlds params        # their chain trees and seeds -> worlds/params.json
    python -m itibar.wording.worlds factors       # drift and retelling factors from chain-blind summaries
    python -m itibar.wording.worlds run [--set main|anchors|ppc|variants] [--jobs N]
    python -m itibar.wording.worlds infer         # ABC, the posterior predictive check, the variants
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import bench, data, paths
from itibar.wording import core, stats

SEED = 20261207
N_SAMPLE = 1000
DIR = paths.OUT_DIR / "wording" / "worlds"
SCRATCH = Path(os.environ.get("ITIBAR_WORLDS_SCRATCH", str(paths.OUT_DIR / "wording" / "scratch")))
N_MAIN, N_ANCHOR, N_PPC, N_VARIANT = 600, 40, 50, 200
KEEP = 0.15                                   # rejection: the nearest 15% of worlds
MU_MAX, GAMMA_MAX = 0.6, 0.2                  # priors U(0, 0.6), U(0, 0.2)
CONTAM_FRAC = (0.25, 1 / 3)                   # a contaminating passage: a quarter to a third of the text
SUMMARIES = ("pass_companion", "z_companion", "pass_below", "z_below", "flag_trusted", "flag_middle",
             "flag_distrusted", "mismatch_companion", "mixed")
EXTRA = ("pass_companion_trusted", "pass_companion_distrusted", "verified_companion", "verified_companion_trusted")
DEPTHS = tuple(f"pass_depth_{k}" for k in range(6))      # post hoc (D173)
VARIANTS = {"drift_0.7": {"drift": 0.7}, "drift_1.4": {"drift": 1.4}, "retell_0.5": {"retell": 0.5},
            "retell_2": {"retell": 2.0}, "gamma_0.4": {"gamma_max": 0.4}}
FACTOR_GRID = {"drift": (0.5, 0.7, 1.0, 1.4, 2.0), "retell": (0.25, 0.5, 1.0, 2.0, 4.0)}


# ---------------------------------------------------------------- the sample (structure only)

def sample(workers: int | None = None) -> dict:
    """1,000 reports drawn from those with a testable node. Testability is decided from chains and books alone
    (`structure_only`): no statistic that sets wording against chains is computed."""
    I = core.load(paths.OUT_DIR, paths.PARQUET_DIR, paths.OUT_DIR / "network")
    res = core.run(I, core.default_opts(structure_only=True), workers=workers)
    n = res["nodes"]
    assert n["T"].isna().all(), "structure-only run computed a statistic"
    reps = sorted(set(n.loc[n["testable"].fillna(False).astype(bool), "report_id"]))
    rng = np.random.default_rng(SEED)
    pick = sorted(str(x) for x in rng.choice(np.asarray(reps, dtype=object), N_SAMPLE, replace=False))
    out = {"seed": SEED, "testable_reports": len(reps), "reports": pick}
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "sample.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return {k: v for k, v in out.items() if k != "reports"}


def load_sample() -> list[str]:
    return json.loads((DIR / "sample.json").read_text(encoding="utf-8"))["reports"]


# ---------------------------------------------------------------- params: the sampled reports' trees

def params() -> dict:
    """bench params for the sampled reports: every chain of every text version (with its book), the real meaning
    group, and the seed: the base version of the cluster's largest family (its frame and quoted words)."""
    import duckdb
    reps = load_sample()
    con = duckdb.connect()
    od, pqd = paths.OUT_DIR, paths.PARQUET_DIR
    con.execute(f"CREATE VIEW units AS SELECT * FROM read_parquet('{od / 'units.parquet'}')")
    con.execute(f"CREATE VIEW cov AS SELECT * FROM read_parquet('{od / 'coverage.parquet'}')")
    con.execute(f"""CREATE VIEW texts AS SELECT version_id, book_id, kind, raw, tok_seg, chains, tok_start, tok_end,
                    seg_start FROM read_parquet('{od / 'texts.parquet'}')""")
    for t in ("rawis", "books", "book_compilers"):
        con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{pqd / (t + '.parquet')}')")
    data.chain_table(con, "sanad_rawis", pqd)
    con.execute("CREATE TEMP TABLE want(report_id VARCHAR)")
    con.executemany("INSERT INTO want VALUES (?)", [(r,) for r in reps])
    mem = defaultdict(list)
    meta = {}
    for rid, g, comp, vid, book, chs in con.execute("""
            SELECT u.report_id, u.group_id, u.companion, t.version_id, t.book_id, t.chains
            FROM units u JOIN texts t USING (version_id)
            WHERE u.how = 'text' AND u.report_id IN (SELECT report_id FROM want)
            ORDER BY u.report_id, t.version_id""").fetchall():
        mem[rid].append((vid, book, chs))
        meta[rid] = (g, comp)
    clusters = sorted({r.rsplit("-", 1)[0] for r in reps})
    con.execute("CREATE TEMP TABLE wc(cluster_id VARCHAR)")
    con.executemany("INSERT INTO wc VALUES (?)", [(c,) for c in clusters])
    # the cluster's largest family (ties to the smaller family number) and its base version; a base too short to
    # carry a text (under 8 words of its own) gives way to the next family's
    fams = con.execute("""
        SELECT cluster_id, family, any_value(base_version) b, count(*) n FROM cov
        WHERE cluster_id IN (SELECT cluster_id FROM wc) AND family IS NOT NULL AND base_version IS NOT NULL
        GROUP BY 1, 2 ORDER BY 1, n DESC, 2""").fetchall()
    bases = sorted({b for _, _, b, _ in fams})
    con.execute("CREATE TEMP TABLE wb(v BIGINT)")
    con.executemany("INSERT INTO wb VALUES (?)", [(b,) for b in bases])
    words_of = {}
    for vid, raw, segs, st, en, off in con.execute("""SELECT version_id, raw, tok_seg, tok_start, tok_end, seg_start
                                                     FROM texts WHERE version_id IN (SELECT v FROM wb)""").fetchall():
        words_of[vid] = ([raw[a - off:b - off] for a, b, sg in zip(st, en, segs) if sg in ("frame", "quoted")],
                         (segs or ["quoted"])[0] == "frame")
    seed_of = {}
    for cid, fam, b, n in fams:
        if cid not in seed_of and len(words_of.get(b, ([], 0))[0]) >= 8:
            seed_of[cid] = words_of[b]
    sids = sorted({sid for ms in mem.values() for _, _, chs in ms for sid in (chs or [])})
    con.execute("CREATE TEMP TABLE ws(sid BIGINT)")
    con.executemany("INSERT INTO ws VALUES (?)", [(x,) for x in sids])
    path_of = {sid: rs for sid, rs in con.execute("""
            SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis WHERE sanad_id IN (SELECT sid FROM ws)
            GROUP BY 1""").fetchall()}
    trads, why = [], Counter()
    for rid in reps:
        g, comp = meta.get(rid, (None, None))
        cid = rid.rsplit("-", 1)[0]
        if cid not in seed_of or g is None:
            why["no seed"] += 1
            continue
        chains = []
        for vid, book, chs in mem[rid]:
            for sid in chs or []:
                rawis = path_of.get(sid)
                if not rawis or str(rawis[-1]) != str(comp) or len(rawis) < 3:
                    continue
                chains.append({"rawis": [int(x) for x in reversed(rawis)], "book_id": int(book)})
        if len({c["book_id"] for c in chains}) < 2 or len(chains) < 3:
            why["too few chains"] += 1
            continue
        words, frame = seed_of[cid]
        trads.append({"id": f"w{len(trads) + 1:04d}", "role": "plain", "bench_group": len(trads),
                      "source_report": rid, "group_id": int(g), "companion": int(comp), "seed_text": " ".join(words),
                      "seed_frame": bool(frame), "chains": chains, "alt_companion": int(comp)})
    bp = json.loads((bench.WORDING_DIR / "params.json").read_text(encoding="utf-8"))
    rawi_ids = sorted({r for t in trads for c in t["chains"] for r in c["rawis"]})
    book_ids = sorted({c["book_id"] for t in trads for c in t["chains"]})

    def rows(table, key, ids):
        df = con.execute(f"SELECT * FROM {table} WHERE {key} IN ({','.join(map(str, ids))}) ORDER BY {key}").df()
        return list(df.columns), json.loads(df.to_json(orient="values", force_ascii=False))
    out = {"version": 3, "seed": SEED, "edges": bp["edges"], "rates": bp["rates"], "pairs": bp["pairs"],
           "additions": bp["additions"], "traditions": trads, "spare_rawis": []}
    for name, table, key, ids in (("rawis", "rawis", "id", rawi_ids), ("books", "books", "id", book_ids),
                                  ("book_compilers", "book_compilers", "book_id", book_ids)):
        out[name + "_columns"], out[name] = rows(table, key, ids)
    out["note"] = ("3b worlds (§3.7): the sampled reports' chains and books; rates, pairs and additions from "
                   "bench/wording/params.json")
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "params.json").write_text(bench._dump(out), encoding="utf-8")
    return {"traditions": len(trads), "left_out": dict(why), "chains": sum(len(t["chains"]) for t in trads)}


# ---------------------------------------------------------------- summaries (the same on the corpus and a world)

def levels(parquet_dir: Path) -> dict[int, int]:
    """Taqrib level per narrator (0: undescribed or a stub), from the source's rawis table."""
    r = pq.read_table(parquet_dir / "rawis.parquet", columns=["id", "rank_no", "is_stub"]).to_pandas()
    lv = r["rank_no"].fillna(0).astype(int).where(~r["is_stub"].fillna(False).astype(bool), 0)
    return dict(zip(r["id"].astype(int), lv.where((lv >= 1) & (lv <= 12), 0)))


def carrier_class(path, lv: dict, trusted_max: int = 3) -> str | None:
    """The class of the weakest narrator below the companion (§2.4; an unknown counts as distrusted)."""
    below = [lv.get(int(r), 0) for r in list(path)[1:] if int(r) not in core.GAP_IDS]
    if not below:
        return None
    if any(x == 0 or x >= 8 for x in below):
        return "distrusted"
    return "trusted" if max(below) <= trusted_max else "middle"


def narrator_class(x, lv: dict, trusted_max: int = 3) -> str:
    v = lv.get(int(x), 0)
    return "distrusted" if v == 0 or v >= 8 else "trusted" if v <= trusted_max else "middle"


def tops_class(tops, lv: dict, trusted_max: int = 3) -> str | None:
    """A node's branches by their top narrators (§5 Q1): `trusted` if every one is, `distrusted` if one is."""
    cl = [narrator_class(x, lv, trusted_max) for x in (list(tops) if tops is not None else [])]
    if not cl:
        return None
    if all(c == "trusted" for c in cl):
        return "trusted"
    return "distrusted" if "distrusted" in cl else "middle"


def summaries(res: dict, lv: dict, m3: float, m3x: float) -> dict:
    """The nine summaries of §3.7, and beside them (not used by the inference) the strata the scores set against
    the anchors: pass share at the companion by its branches' top narrators, Q2's V overall and where those are
    all trusted."""
    n = res["nodes"]
    t = n[n["testable"].fillna(False).astype(bool)] if len(n) else n
    comp_ = t[t["depth"] == 0] if len(t) else t
    below = t[t["position"] == "below"] if len(t) else t
    out = {"pass_companion": float((comp_["p"] <= 0.05).mean()) if len(comp_) else np.nan,
           "z_companion": float(comp_["z"].replace([np.inf, -np.inf], np.nan).mean()) if len(comp_) else np.nan,
           "pass_below": float((below["p"] <= 0.05).mean()) if len(below) else np.nan,
           "z_below": float(below["z"].replace([np.inf, -np.inf], np.nan).mean()) if len(below) else np.nan}
    fl = stats.flags(res["versions"], m3, m3x)
    fl = fl[fl["scored"].fillna(False).astype(bool)]
    cc = fl["path"].map(lambda p: carrier_class(p, lv))
    for c in ("trusted", "middle", "distrusted"):
        m = cc == c
        out[f"flag_{c}"] = float(fl.loc[m, "flagged"].mean()) if m.any() else np.nan
    sc = stats.scores(res["versions"])
    at0 = sc[sc["depth"] == 0]
    out["mismatch_companion"] = float((at0["D"] >= m3).groupby(at0["version_id"]).max().mean()) if len(at0) else np.nan
    out["mixed"] = float(fl["mixed_flag"].mean()) if len(fl) else np.nan
    out["n_testable_companion"], out["n_testable_below"], out["n_scored"] = len(comp_), len(below), len(fl)
    # post hoc (after the real run, D173): the pass share by depth, for the depth profile; not used by the inference
    dd = t["depth"].clip(upper=5) if len(t) else pd.Series(dtype=float)
    for k in range(6):
        m = dd == k
        out[f"pass_depth_{k}"] = float((t.loc[m, "p"] <= 0.05).mean()) if m.any() else np.nan
        out[f"n_depth_{k}"] = int(m.sum())
    # beside the nine (not used by the inference): Q2's V, the share of reports testable at the companion whose
    # verified depth is the companion, and the declared share of testable nodes
    cls0 = comp_["branch_tops"].map(lambda x: tops_class(x, lv)) if len(comp_) else pd.Series(dtype=object)
    for c in ("trusted", "distrusted"):
        m = cls0 == c
        out[f"pass_companion_{c}"] = float((comp_.loc[m, "p"] <= 0.05).mean()) if m.any() else np.nan
        out[f"n_companion_{c}"] = int(m.sum())
    dp = stats.depths(stats.declare(n)) if len(t) else pd.DataFrame()
    tc = dp[dp["testable_depth"] == 0] if len(dp) else dp
    out["verified_companion"] = float((tc["verified_depth"] == 0).mean()) if len(tc) else np.nan
    out["n_reports_testable_companion"] = int(len(tc))
    if len(tc):
        trusted = set(comp_.loc[cls0 == "trusted", "report_id"])
        tt = tc[tc["report_id"].isin(trusted)]
        out["verified_companion_trusted"] = float((tt["verified_depth"] == 0).mean()) if len(tt) else np.nan
        out["n_reports_companion_trusted"] = int(len(tt))
    return out


def chain_blind(out_dir: Path, versions: set | None = None) -> dict:
    """Within-family disagreement per aligned word, and the share of versions that are a family of their own:
    words only, no chains."""
    cov = pq.read_table(out_dir / "coverage.parquet", columns=["version_id", "n_aligned", "family_size"]).to_pandas()
    if versions is not None:
        cov = cov[cov["version_id"].isin(versions)]
    s = pq.read_table(out_dir / "sites.parquet", columns=["version_id", "coverage", "reading_id", "level"],
                      filters=[("level", "=", "family")]).to_pandas()
    fam = cov[cov["family_size"] >= 2]
    s = s[s["version_id"].isin(set(fam["version_id"])) & (s["coverage"] == "covered") & (s["reading_id"] >= 1)]
    return {"disagreement": float(len(s) / max(1, fam["n_aligned"].sum())),
            "singletons": float((cov["family_size"] == 1).mean()), "versions": int(len(cov))}


def real_chain_blind() -> dict:
    """The two chain-blind summaries over the sampled reports' versions on the corpus."""
    reps = set(load_sample())
    u = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "report_id", "how"]).to_pandas()
    v = set(u.loc[u["report_id"].isin(reps) & (u["how"] == "text"), "version_id"])
    return chain_blind(paths.OUT_DIR, v)


# ---------------------------------------------------------------- one world

def theta_spec(th: dict, drift: float, retell: float) -> bench.Spec:
    mu_t, mu_d = th["mu_t"], th["mu_d"]
    return replace(bench.WORDING_SPEC, contamination=th["gamma"], world=True, drift=drift, retell=retell,
                   mu=(mu_t, (mu_t + mu_d) / 2, mu_d), contam_frac=CONTAM_FRAC)


def text_layer(parquet_dir: Path, out_dir: Path, workers: int) -> None:
    env = dict(os.environ, ITIBAR_PARQUET_DIR=str(parquet_dir), ITIBAR_OUT_DIR=str(out_dir))
    out_dir.mkdir(parents=True, exist_ok=True)
    for m in ("versions", "morph", "units", "align"):
        code = f"from itibar.text import {m} as M; M.build(workers={workers})"
        subprocess.run([sys.executable, "-c", code], env=env, check=True, stdout=subprocess.DEVNULL)


def one(name: str, th: dict, drift: float, retell: float, workers: int = 2, keep: bool = False) -> dict:
    """Generate one world, run the text layer and the wording tests on it, and return its summaries."""
    d = SCRATCH / name
    if d.exists():
        shutil.rmtree(d)
    seed = SEED + zlib.crc32(name.encode()) % 10_000_000
    g = bench.generate(seed=seed, parquet_dir=d / "parquet", truth_dir=d / "truth", params_path=DIR / "params.json",
                       spec=theta_spec(th, drift, retell))
    text_layer(d / "parquet", d / "out", workers)
    I = core.load(d / "out", d / "parquet", paths.OUT_DIR / "network")
    I.passage = {}                        # the network's book-passage points are keyed by real chains
    res = core.run(I, core.default_opts(), workers=workers)
    c = core.cfg()
    out = {"name": name, "seed": seed, **th, "drift": drift, "retell": retell,
           **summaries(res, levels(d / "parquet"), float(c["m3"]), float(c["m3_mixed"])),
           **{f"cb_{k}": v for k, v in chain_blind(d / "out").items()}, "edges": g.get("world", {})}
    if not keep:
        shutil.rmtree(d, ignore_errors=True)
    return out


def _one_cli(argv) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("theta")
    ap.add_argument("--drift", type=float, required=True)
    ap.add_argument("--retell", type=float, required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    r = one(a.name, json.loads(a.theta), a.drift, a.retell, a.workers)
    a.out.write_text(json.dumps(r, default=float) + "\n", encoding="utf-8")


def run_many(jobs: list[tuple[str, dict, float, float]], out_jsonl: Path, parallel: int, workers: int) -> None:
    """Each world in a subprocess of its own (memory and process pools stay apart); results appended as they come;
    worlds already in the file are skipped (a stopped run resumes)."""
    done = set()
    if out_jsonl.exists():
        done = {json.loads(x)["name"] for x in out_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()}
    todo = [j for j in jobs if j[0] not in done]
    SCRATCH.mkdir(parents=True, exist_ok=True)

    def go(job):
        name, th, dr, rt = job
        tmp = SCRATCH / f"{name}.json"
        subprocess.run([sys.executable, "-m", "itibar.wording.worlds", "one", name, json.dumps(th), "--drift",
                        str(dr), "--retell", str(rt), "--workers", str(workers), "--out", str(tmp)], check=True,
                       stdout=subprocess.DEVNULL)
        return tmp.read_text(encoding="utf-8")
    with ThreadPoolExecutor(parallel) as ex:
        futs = {ex.submit(go, j): j for j in todo}
        for k, f in enumerate(as_completed(futs)):
            try:
                line = f.result()
            except Exception as e:                  # a failed world is recorded, not retried silently
                line = json.dumps({"name": futs[f][0], "error": repr(e)}) + "\n"
            with out_jsonl.open("a", encoding="utf-8") as fh:
                fh.write(line)
            print(f"{k + 1}/{len(todo)} {futs[f][0]}", flush=True)


# ---------------------------------------------------------------- factors, worlds, inference

def factors(parallel: int = 6, workers: int = 3) -> dict:
    """The drift and retelling factors (§3.7): the grid world (no borrowing, no contamination) whose chain-blind
    summaries come nearest the corpus's, each summary scaled by its spread over the grid."""
    real = real_chain_blind()
    zero = {"mu_t": 0.0, "mu_d": 0.0, "gamma": 0.0}
    jobs = [(f"factor_d{d}_r{r}", zero, d, r) for d in FACTOR_GRID["drift"] for r in FACTOR_GRID["retell"]]
    path = DIR / "factor_grid.jsonl"
    run_many(jobs, path, parallel, workers)
    g = pd.DataFrame([json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()])
    g = g[g["cb_disagreement"].notna()]
    sd = g[["cb_disagreement", "cb_singletons"]].std()
    dist = np.sqrt(((g["cb_disagreement"] - real["disagreement"]) / sd["cb_disagreement"]) ** 2 +
                   ((g["cb_singletons"] - real["singletons"]) / sd["cb_singletons"]) ** 2)
    best = g.loc[dist.idxmin()]
    out = {"real": real, "drift": float(best["drift"]), "retell": float(best["retell"]),
           "world": {"disagreement": float(best["cb_disagreement"]), "singletons": float(best["cb_singletons"])},
           "grid": len(g)}
    (DIR / "factors.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def _factors() -> tuple[float, float]:
    f = json.loads((DIR / "factors.json").read_text(encoding="utf-8"))
    return f["drift"], f["retell"]


def prior_draws(n: int, seed: int, gamma_max: float = GAMMA_MAX) -> list[dict]:
    rng = np.random.default_rng(seed)
    return [{"mu_t": float(rng.uniform(0, MU_MAX)), "mu_d": float(rng.uniform(0, MU_MAX)),
             "gamma": float(rng.uniform(0, gamma_max))} for _ in range(n)]


def jobs_for(which: str) -> list[tuple[str, dict, float, float]]:
    dr, rt = _factors()
    if which == "main":
        return [(f"main_{k:04d}", th, dr, rt) for k, th in enumerate(prior_draws(N_MAIN, SEED))]
    if which == "anchors":
        r = {"mu_t": 0.0, "mu_d": 0.0, "gamma": 0.0}
        h = {"mu_t": MU_MAX, "mu_d": MU_MAX, "gamma": 0.0}
        return [(f"anchor_R_{k:02d}", r, dr, rt) for k in range(N_ANCHOR)] + \
               [(f"anchor_H_{k:02d}", h, dr, rt) for k in range(N_ANCHOR)]
    if which == "variants":
        out = []
        for v, ch in VARIANTS.items():
            for k, th in enumerate(prior_draws(N_VARIANT, SEED + 1 + list(VARIANTS).index(v),
                                               ch.get("gamma_max", GAMMA_MAX))):
                out.append((f"var_{v}_{k:03d}", th, dr * ch.get("drift", 1.0), rt * ch.get("retell", 1.0)))
        return out
    if which == "posthoc_r":                # post hoc (D173): honest worlds that record the depth profile
        r = {"mu_t": 0.0, "mu_d": 0.0, "gamma": 0.0}
        return [(f"posthoc_R_{k:02d}", r, dr, rt) for k in range(20)]
    if which == "ppc":
        post = json.loads((DIR / "posterior.json").read_text(encoding="utf-8"))
        draws = post["ppc_draws"]
        return [(f"ppc_{k:02d}", th, dr, rt) for k, th in enumerate(draws)]
    raise ValueError(which)


def read_set(name: str) -> pd.DataFrame:
    p = DIR / f"{name}.jsonl"
    if not p.exists():
        return pd.DataFrame()
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    df = pd.DataFrame(rows)
    return df[df.get("error", pd.Series(index=df.index, dtype=object)).isna()] if "error" in df else df


def edge_shares() -> dict:
    """The sample's edges by the student's class (overall rate's weights), from the anchors' worlds."""
    a = read_set("anchors")
    if not len(a):
        return {"trusted": 1 / 3, "middle": 1 / 3, "distrusted": 1 / 3}
    e = a.iloc[0]["edges"]
    tot = sum(e[c]["edges"] for c in e)
    return {c: e[c]["edges"] / tot for c in e}


def abc(worlds: pd.DataFrame, real: dict, keep: float = KEEP, seed: int = SEED) -> dict:
    """Rejection ABC (nearest `keep` of worlds by the MAD-scaled distance), then the local-linear regression
    adjustment with Epanechnikov weights (Beaumont et al. 2002). Returns the adjusted draws and the estimand."""
    cols = [c for c in SUMMARIES if np.isfinite(real.get(c, np.nan)) and worlds[c].notna().all()]
    S = worlds[cols].to_numpy(float)
    s0 = np.asarray([real[c] for c in cols], float)
    mad = np.median(np.abs(S - np.median(S, axis=0)), axis=0) * 1.4826
    mad[mad <= 0] = 1.0
    d = np.sqrt((((S - s0) / mad) ** 2).sum(axis=1))
    k = max(10, int(round(keep * len(worlds))))
    idx = np.argsort(d)[:k]
    h = d[idx].max() if d[idx].max() > 0 else 1.0
    w = 1 - (d[idx] / h) ** 2
    X = (S[idx] - s0) / mad
    Xd = np.column_stack([np.ones(len(idx)), X])
    sw = np.sqrt(np.maximum(w, 0))
    post = {}
    for par, hi in (("mu_t", MU_MAX), ("mu_d", MU_MAX), ("gamma", float(worlds["gamma"].max()) or GAMMA_MAX)):
        y = worlds[par].to_numpy(float)[idx]
        beta, *_ = np.linalg.lstsq(Xd * sw[:, None], y * sw, rcond=None)
        adj = y - X @ beta[1:]
        post[par] = np.clip(adj, 0.0, hi)
    sh = edge_shares()
    rate = {"trusted": 1 - (1 - post["mu_t"]) * (1 - post["gamma"]),
            "distrusted": 1 - (1 - post["mu_d"]) * (1 - post["gamma"])}
    mu_m = (post["mu_t"] + post["mu_d"]) / 2
    rate["middle"] = 1 - (1 - mu_m) * (1 - post["gamma"])
    rate["overall"] = sum(sh.get(c, 0) * rate[c] for c in ("trusted", "middle", "distrusted"))
    rate["difference"] = rate["distrusted"] - rate["trusted"]
    rate["ratio"] = rate["distrusted"] / np.maximum(rate["trusted"], 1e-9)

    def q(x, wts):
        o = np.argsort(x)
        cw = np.cumsum(wts[o]) / wts.sum()
        return {p: float(x[o][np.searchsorted(cw, p)]) for p in (0.025, 0.5, 0.975)}
    est = {k_: q(v, w) for k_, v in {**post, **rate}.items()}
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(idx), size=N_PPC, replace=True, p=w / w.sum())
    draws = [{"mu_t": float(post["mu_t"][i]), "mu_d": float(post["mu_d"][i]), "gamma": float(post["gamma"][i])}
             for i in pick]
    return {"summaries_used": cols, "kept": int(k), "bandwidth": float(h), "estimates": est, "ppc_draws": draws,
            "mad": dict(zip(cols, mad.tolist())), "edge_shares": sh}


def ppc(pred: pd.DataFrame, real: dict, cols: list[str], mad: dict) -> dict:
    """Every summary's real value inside the central 98% of its predictive distribution, and the real distance (to
    the predictive mean) inside the predictive worlds' 95th percentile of the same distance."""
    out, ok = {}, True
    for c in cols:
        lo, hi = np.nanpercentile(pred[c], [1, 99])
        inside = bool(lo <= real[c] <= hi)
        ok &= inside
        out[c] = {"real": real[c], "lo": float(lo), "hi": float(hi), "inside": inside}
    m = np.asarray([mad[c] for c in cols])
    P = pred[cols].to_numpy(float)
    ctr = np.nanmean(P, axis=0)
    dp = np.sqrt((((P - ctr) / m) ** 2).sum(axis=1))
    dr = float(np.sqrt((((np.asarray([real[c] for c in cols]) - ctr) / m) ** 2).sum()))
    out["distance"] = {"real": dr, "p95": float(np.nanpercentile(dp, 95)), "inside": bool(dr <= np.nanpercentile(dp, 95))}
    ok &= out["distance"]["inside"]
    out["passed"] = bool(ok)
    return out


def infer(real_path: Path | None = None) -> dict:
    """The posterior from the main worlds, the predictive check (if its worlds are run) and the variants."""
    real = json.loads((real_path or (paths.OUT_DIR / "wording" / "summaries.json")).read_text(encoding="utf-8"))
    main = read_set("main")
    post = abc(main, real)
    out = {"real": real, "main": {k: v for k, v in post.items() if k != "ppc_draws"}, "worlds": len(main)}
    pred = read_set("ppc")
    if len(pred):
        out["ppc"] = ppc(pred, real, post["summaries_used"], post["mad"])
    var = read_set("variants")
    out["variants"] = {}
    for v in VARIANTS:
        sub = var[var["name"].str.startswith(f"var_{v}_")] if len(var) else var
        if len(sub) >= 50:
            out["variants"][v] = abc(sub, real)["estimates"]
    anc = read_set("anchors")
    if len(anc):
        out["anchors"] = {}
        for k, pre in (("R", "anchor_R_"), ("H", "anchor_H_")):
            a = anc[anc["name"].str.startswith(pre)]
            out["anchors"][k] = {c: {"mean": float(a[c].mean()), "p975": float(a[c].quantile(0.975)),
                                     "p025": float(a[c].quantile(0.025)), "worlds": int(a[c].notna().sum())}
                                 for c in SUMMARIES + EXTRA + DEPTHS if c in a}
    (DIR / "posterior.json").write_text(json.dumps({**out, "ppc_draws": post["ppc_draws"]}, indent=1,
                                                   default=float) + "\n", encoding="utf-8")
    return out


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "one":
        return _one_cli(argv[1:])
    ap = argparse.ArgumentParser(prog="itibar.wording.worlds")
    ap.add_argument("cmd", choices=["sample", "params", "factors", "run", "infer"])
    ap.add_argument("--set", default="main", choices=["main", "anchors", "ppc", "variants", "posthoc_r"])
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    if a.cmd == "sample":
        print(sample())
    elif a.cmd == "params":
        print(params())
    elif a.cmd == "factors":
        print(factors(a.jobs, a.workers))
    elif a.cmd == "run":
        run_many(jobs_for(a.set), DIR / f"{a.set}.jsonl", a.jobs, a.workers)
    elif a.cmd == "infer":
        print(json.dumps(infer(), indent=1, default=float))


if __name__ == "__main__":
    main()
