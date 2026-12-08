"""Round 2's worlds: the slot simulator on the real chain trees (the brief's step 3; DECISIONS D179-).

A world is round 1's (`itibar.wording.worlds`) with slots (bench Spec, v4): a seed word never switches (a share
`invariant` of the words that have a stock alternative, and every word that has none) or switches at a rate drawn from
a lognormal of sigma `tail`, among `alts` forms (its own and stock alternatives from the corpus's lexicon, drawn by
how often they occur), and can switch back; the other changes (round 1's word classes at their measured rates,
passage moves, retellings) run at `telling` x round 1's rates; a book written after 200 AH sets a switched word back
to the seed's form with chance `pull` per century. Retelling a whole text runs at `retell` x round 1's rate.
Borrowing (mu) and honest contamination (gamma) are round 1's.

The chain-blind fit runs worlds with no borrowing and no contamination and takes only text-only summaries
(`itibar.wording2.measure.summaries`): no node test, nothing that sets wording against chains. Its sample is drawn from
the development half; the held-out half's sample is drawn in the confirmation run only (`--confirm`).

Every set's draws are written to reports/wording2/draws/<set>.json and committed before the set runs; a world's
seed is a function of its name, so a set can be split or resumed without changing any world.

    python -m itibar.wording2.worlds2 sample [--half development]     # 1,000 testable reports (structure only)
    python -m itibar.wording2.worlds2 params [--half development]     # their trees, seeds and stock -> params
    python -m itibar.wording2.worlds2 real [--half development]       # the corpus's chain-blind summaries on them
    python -m itibar.wording2.worlds2 draws --set coarse|refine|check
    python -m itibar.wording2.worlds2 run --set coarse|refine|check [--parallel 6 --workers 2]
    python -m itibar.wording2.worlds2 fit                             # emulator, ABC, the refine box, check draws
    python -m itibar.wording2.worlds2 check                           # the chain-blind predictive check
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

from itibar import bench, paths
from itibar.wording import worlds as W1
from itibar.wording2 import measure as M
from itibar.wording2 import split as SP

SEED = 20261209
N_SAMPLE = 1000
DIR = paths.OUT_DIR / "wording2" / "worlds"
DRAWS = paths.REPORTS_DIR / "wording2" / "draws"
SCRATCH = Path(os.environ.get("ITIBAR_WORLDS_SCRATCH", str(paths.OUT_DIR / "wording2" / "scratch")))
STOCK_ALTS = 8                       # stock alternatives kept per word in the params (by how often they occur)
# the chain-blind fit's box: (low, high, scale); a log-scale parameter is drawn uniformly in its log
BOX = {"invariant": (0.0, 0.95, "lin"), "tail": (0.0, 3.0, "lin"), "stock_rate": (0.003, 0.1, "log"),
       "telling": (0.1, 4.0, "log"), "pull": (0.0, 0.3, "lin"), "retell": (0.25, 8.0, "log"),
       "alts": (2.0, 5.0, "int")}
N_COARSE, N_REFINE, N_CHECK = 64, 64, 50
REFINE_SPAN = 0.25                   # the refine box: the emulator's best +- this share of the coarse box per parameter
N_CAND, N_POST = 200_000, 1000     # the emulator posterior: candidates in the box, and the points kept from it
# what the fit and the check compare (measure.SUMMARIES; the counts beside them are not summaries)
FIT = M.SUMMARIES


# ---------------------------------------------------------------- the sample (structure only)

def half_clusters(half: str, out_dir: Path | None = None) -> list[str]:
    u = pq.read_table((out_dir or paths.OUT_DIR) / "units.parquet",
                      columns=["cluster_id", "group_id"]).to_pandas().dropna()
    a = SP.assignment()
    hf = dict(zip(a["group_id"].astype(int), a["half"]))
    u = u.drop_duplicates("cluster_id")
    return sorted(u.loc[u["group_id"].astype(int).map(hf) == half, "cluster_id"].astype(str))


def _guard(half: str, confirm: bool) -> None:
    if half == SP.HELD and not confirm:
        raise SystemExit("the held-out half is drawn in the confirmation run only (--confirm)")


def sample(half: str = SP.DEV, confirm: bool = False, workers: int | None = None) -> dict:
    """N_SAMPLE reports drawn from the half's reports with a testable node. Testability is decided from chains and
    books alone (round 1's `structure_only`): no statistic that sets wording against chains is computed."""
    from itibar.wording import core
    _guard(half, confirm)
    I = core.load(paths.OUT_DIR, paths.PARQUET_DIR, paths.OUT_DIR / "network")
    have = set(I.clusters)
    cl = [c for c in half_clusters(half) if c in have]
    res = core.run(I, core.default_opts(structure_only=True), workers=workers, clusters=cl)
    n = res["nodes"]
    assert n["T"].isna().all(), "structure-only run computed a statistic"
    reps = sorted(set(n.loc[n["testable"].fillna(False).astype(bool), "report_id"]))
    rng = np.random.default_rng(SEED + (0 if half == SP.DEV else 1))
    pick = sorted(str(x) for x in rng.choice(np.asarray(reps, dtype=object), min(N_SAMPLE, len(reps)), replace=False))
    out = {"seed": SEED, "half": half, "clusters": len(cl), "testable_reports": len(reps), "reports": pick}
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"sample_{half}.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return {k: v for k, v in out.items() if k != "reports"}


def load_sample(half: str) -> list[str]:
    return json.loads((DIR / f"sample_{half}.json").read_text(encoding="utf-8"))["reports"]


# ---------------------------------------------------------------- params: trees, seeds, stock

def stock_table(words: set[str]) -> dict[str, list[list]]:
    """Per seed word (comparison form), its stock alternatives of one word or none: the corpus lexicon's stock
    alternations whose two sides are a word against a word (or against nothing), both ways, weighted by the sites
    they occur at; the STOCK_ALTS most frequent kept."""
    lex = pq.read_table(M.OUT / "lexicon.parquet", columns=["pair", "sites", "stock"]).to_pandas()
    lex = lex[lex["stock"]]
    alts: dict[str, Counter] = defaultdict(Counter)
    for pair, n in zip(lex["pair"], lex["sites"]):
        a, b = pair.split("|", 1)
        if len(a.split()) > 1 or len(b.split()) > 1 or a == b:
            continue
        if a in words:
            alts[a][b] += int(n)
        if b in words:
            alts[b][a] += int(n)
    return {w: [[a, n] for a, n in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:STOCK_ALTS]]
            for w, c in sorted(alts.items())}


def params(half: str = SP.DEV, confirm: bool = False) -> dict:
    """bench params for the sampled reports, as round 1's (`itibar.wording.worlds.params`: every chain of every text
    version with its book, the real meaning group, the seed from the cluster's largest family), with the stock table
    for the seeds' words."""
    from itibar.text import normalize as N
    _guard(half, confirm)
    reps = load_sample(half)
    keep_dir, keep_load = W1.DIR, W1.load_sample
    tmp = DIR / f"_r1_{half}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:                                    # round 1's params, run unchanged on this sample into a scratch folder
        W1.DIR, W1.load_sample = tmp, (lambda: reps)
        info = W1.params()
        p = json.loads((tmp / "params.json").read_text(encoding="utf-8"))
    finally:
        W1.DIR, W1.load_sample = keep_dir, keep_load
        shutil.rmtree(tmp, ignore_errors=True)
    words = {N.normalize_text(w) for t in p["traditions"] for w in t["seed_text"].split()}
    p["stock"] = stock_table(words)
    p["seed"] = SEED
    p["note"] = (f"3b round 2 worlds (step 3): the {half} half's sampled reports' chains and books; rates, pairs "
                 "and additions from bench/wording/params.json; stock alternatives from out/wording2/lexicon.parquet")
    (DIR / f"params_{half}.json").write_text(bench._dump(p), encoding="utf-8")
    return {**info, "stock_words": len(p["stock"]), "seed_words": len(words)}


def sample_versions(half: str) -> set[int]:
    reps = set(load_sample(half))
    u = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "report_id", "how"]).to_pandas()
    return set(u.loc[u["report_id"].isin(reps) & (u["how"] == "text"), "version_id"].astype(int))


def corpus_stock() -> set[str]:
    return M.stock_keys(pq.read_table(M.OUT / "lexicon.parquet").to_pandas())


def real(half: str = SP.DEV, confirm: bool = False) -> dict:
    """The chain-blind summaries of the corpus on the sampled reports' text versions."""
    _guard(half, confirm)
    out = M.summaries(paths.OUT_DIR, sample_versions(half), corpus_stock())
    out = {k: v for k, v in out.items() if not k.startswith("_")}
    (DIR / f"real_{half}.json").write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------- one world

def spec_of(th: dict) -> bench.Spec:
    """A chain-blind world: no borrowing, no contamination; round 1's recurrent places off (the slots are the
    homoplasy now); drift 1 (`telling` scales round 1's rates)."""
    return replace(bench.WORDING_SPEC, version=4, world=True, contamination=th.get("gamma", 0.0), recurrent=0.0,
                   drift=1.0, retell=float(th["retell"]),
                   mu=(th.get("mu_t", 0.0), (th.get("mu_t", 0.0) + th.get("mu_d", 0.0)) / 2, th.get("mu_d", 0.0)),
                   contam_frac=W1.CONTAM_FRAC, slots=True, invariant=float(th["invariant"]), tail=float(th["tail"]),
                   stock_rate=float(th["stock_rate"]), telling=float(th["telling"]), pull=float(th["pull"]),
                   alts=int(th["alts"]))


def chain_summaries(d: Path, workers: int) -> dict:
    """Round 1's nine summaries (§3.7 there) with round 2's instrument: the node test with tellingness weights
    (`itibar.wording2.instrument`, the frozen formula; the world's own sites, the corpus's lexicon) and round 2's
    thresholds."""
    from itibar.wording import core
    from itibar.wording2 import instrument
    I = core.load(d / "out", d / "parquet", paths.OUT_DIR / "network", pair_level=True)
    I.passage = {}                        # the network's book-passage points are keyed by real chains
    lex = pq.read_table(M.OUT / "lexicon.parquet").to_pandas()
    instrument.attach(I, M.telling_inputs(d / "out", lex), instrument.formula())
    res = core.run(I, core.default_opts(), workers=workers)
    th = instrument.thresholds()
    return W1.summaries(res, W1.levels(d / "parquet"), th["m3"], th["m3_mixed"])


def one(name: str, th: dict, half: str, workers: int = 2, keep: bool = False, stock: set | None = None,
        chain: bool = False) -> dict:
    """Generate one world, run the text layer on it and take its chain-blind summaries (and with `chain`, round 1's
    summaries with round 2's instrument)."""
    d = SCRATCH / name
    if d.exists():
        shutil.rmtree(d)
    seed = SEED + zlib.crc32(name.encode()) % 10_000_000
    g = bench.generate(seed=seed, parquet_dir=d / "parquet", truth_dir=d / "truth",
                       params_path=DIR / f"params_{half}.json", spec=spec_of(th))
    W1.text_layer(d / "parquet", d / "out", workers)
    s = M.summaries(d / "out", None, stock if stock is not None else corpus_stock(), books_dir=paths.OUT_DIR)
    mut = pd.read_parquet(d / "truth" / "mutations.parquet", columns=["cls"]) \
        if (d / "truth" / "mutations.parquet").exists() else pd.DataFrame({"cls": []})
    # the summaries follow theta and `pull` is both a parameter and a summary: the row's `pull` is the summary, and
    # theta is kept whole under its own key (D179)
    out = {"name": name, "seed": seed, **th, **{k: v for k, v in s.items() if not k.startswith("_")}, "theta": th,
           "mutations": {k: int(v) for k, v in mut["cls"].value_counts().items()}, "world": g.get("world", {})}
    if chain:
        out.update(chain_summaries(d, workers))
    if not keep:
        shutil.rmtree(d, ignore_errors=True)
    return out


def _one_cli(argv) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("theta")
    ap.add_argument("--half", default=SP.DEV)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--chain", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    r = one(a.name, json.loads(a.theta), a.half, a.workers, a.keep, chain=a.chain)
    a.out.write_text(json.dumps(r, default=float) + "\n", encoding="utf-8")


def run_many(jobs: list[tuple[str, dict]], out_jsonl: Path, half: str, parallel: int, workers: int,
             chain: bool = False) -> None:
    """Each world in a subprocess of its own; results appended as they come; worlds already in the file are skipped
    (a stopped run resumes)."""
    done = set()
    if out_jsonl.exists():
        done = {json.loads(x)["name"] for x in out_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()}
    todo = [j for j in jobs if j[0] not in done]
    SCRATCH.mkdir(parents=True, exist_ok=True)

    def go(job):
        name, th = job
        tmp = SCRATCH / f"{name}.json"
        subprocess.run([sys.executable, "-m", "itibar.wording2.worlds2", "one", name, json.dumps(th), "--half", half,
                        "--workers", str(workers), "--out", str(tmp)] + (["--chain"] if chain else []),
                       check=True, stdout=subprocess.DEVNULL)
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


# ---------------------------------------------------------------- draws

def _to_unit(th: dict) -> np.ndarray:
    u = []
    for k, (lo, hi, sc) in BOX.items():
        x = float(th[k])
        u.append((np.log(x) - np.log(lo)) / (np.log(hi) - np.log(lo)) if sc == "log" else (x - lo) / (hi - lo))
    return np.asarray(u)


def _from_unit(u: np.ndarray) -> dict:
    th = {}
    for x, (k, (lo, hi, sc)) in zip(u, BOX.items()):
        x = float(np.clip(x, 0, 1))
        if sc == "log":
            th[k] = float(np.exp(np.log(lo) + x * (np.log(hi) - np.log(lo))))
        elif sc == "int":
            th[k] = int(min(hi, np.floor(lo + x * (hi - lo + 1))))
        else:
            th[k] = float(lo + x * (hi - lo))
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in th.items()}


def lhs(n: int, seed: int, lo: np.ndarray | None = None, hi: np.ndarray | None = None) -> np.ndarray:
    """A Latin hypercube of n points in the unit box (or the sub-box lo..hi)."""
    rng = np.random.default_rng(seed)
    d = len(BOX)
    u = (np.stack([rng.permutation(n) for _ in range(d)], axis=1) + rng.random((n, d))) / n
    lo = np.zeros(d) if lo is None else lo
    hi = np.ones(d) if hi is None else hi
    return lo + u * (hi - lo)


def draws(which: str) -> dict:
    """Write a set's draws (to be committed before it runs)."""
    DRAWS.mkdir(parents=True, exist_ok=True)
    if which == "coarse":
        U = lhs(N_COARSE, SEED + 11)
        out = {"set": "coarse", "box": BOX, "seed": SEED + 11,
               "worlds": [{"name": f"coarse_{k:03d}", **_from_unit(u)} for k, u in enumerate(U)]}
    elif which == "refine":
        f = json.loads((DIR / "fit_coarse.json").read_text(encoding="utf-8"))
        c = _to_unit(f["best"])
        lo, hi = np.clip(c - REFINE_SPAN, 0, 1), np.clip(c + REFINE_SPAN, 0, 1)
        U = lhs(N_REFINE, SEED + 12, lo, hi)
        out = {"set": "refine", "centre": f["best"], "span": REFINE_SPAN, "seed": SEED + 12,
               "worlds": [{"name": f"refine_{k:03d}", **_from_unit(u)} for k, u in enumerate(U)]}
    elif which == "refine2":
        # the first refine box was centred by the coarse emulator before the `pull` clash was found (D179); this one
        # is centred by the corrected emulator over the coarse and refine worlds
        f = json.loads((DIR / "fit.json").read_text(encoding="utf-8"))
        c = _to_unit(f["best"])
        lo, hi = np.clip(c - REFINE_SPAN, 0, 1), np.clip(c + REFINE_SPAN, 0, 1)
        U = lhs(N_REFINE, SEED + 13, lo, hi)
        out = {"set": "refine2", "centre": f["best"], "span": REFINE_SPAN, "seed": SEED + 13,
               "from": f"fit.json over {f['worlds']} worlds (coarse and refine)",
               "worlds": [{"name": f"refine2_{k:03d}", **_from_unit(u)} for k, u in enumerate(U)]}
    elif which == "check":
        f = json.loads((DIR / "fit.json").read_text(encoding="utf-8"))
        out = {"set": "check", "from": f"fit.json (the emulator posterior over {f['worlds']} worlds)",
               "worlds": [{"name": f"check_{k:03d}", **th} for k, th in enumerate(f["check_draws"])]}
    elif which in CHAIN_SETS:
        out = chain_draws(which)
    else:
        raise ValueError(which)
    (DRAWS / f"{which}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"set": which, "worlds": len(out["worlds"])}


# ---------------------------------------------------------------- chain-aware sets (steps 5 and 7)

N_DEV, N_MAIN, N_ANCHOR, N_PPC, N_VARIANT = 100, 600, 40, 50, 100
VARIANTS = {"telling_0.7": {"telling": 0.7}, "telling_1.4": {"telling": 1.4}, "retell_0.5": {"retell": 0.5},
            "retell_2": {"retell": 2.0}, "gamma_0.4": {"gamma_max": 0.4}}
CHAIN_SETS = {"dev": SP.DEV, "main": SP.HELD, "anchors": SP.HELD, "ppc": SP.HELD, "variants": SP.HELD}


def slot_draws(n: int, seed: int, mult: dict | None = None) -> list[dict]:
    """n slot settings drawn from the chain-blind posterior (fit.json: the ABC's adjusted points, by weight), each
    parameter in `mult` scaled (a variant)."""
    f = json.loads((DIR / "fit.json").read_text(encoding="utf-8"))
    pts = f["posterior"]
    w = np.asarray([p["weight"] for p in pts], float)
    w = w / w.sum() if w.sum() > 0 else np.full(len(pts), 1 / len(pts))
    rng = np.random.default_rng(seed)
    out = []
    for i in rng.choice(len(pts), size=n, replace=True, p=w):
        th = {k: pts[i][k] for k in BOX}
        for k, m in (mult or {}).items():
            if k in th:
                th[k] = float(th[k]) * m
        out.append(th)
    return out


def chain_draws(which: str) -> dict:
    """A chain-aware set's draws: theta from round 1's priors (`itibar.wording.worlds.prior_draws`), slot settings
    from the chain-blind posterior."""
    s = SEED + 40 + 10 * list(CHAIN_SETS).index(which)
    if which in ("dev", "main"):
        n = N_DEV if which == "dev" else N_MAIN
        ws = [{"name": f"{which}_{k:04d}", **th, **sl} for k, (th, sl) in
              enumerate(zip(W1.prior_draws(n, s), slot_draws(n, s + 1)))]
    elif which == "anchors":
        r = {"mu_t": 0.0, "mu_d": 0.0, "gamma": 0.0}
        h = {"mu_t": W1.MU_MAX, "mu_d": W1.MU_MAX, "gamma": 0.0}
        sl = slot_draws(2 * N_ANCHOR, s + 1)
        ws = [{"name": f"anchor_R_{k:02d}", **r, **sl[k]} for k in range(N_ANCHOR)] + \
             [{"name": f"anchor_H_{k:02d}", **h, **sl[N_ANCHOR + k]} for k in range(N_ANCHOR)]
    elif which == "ppc":
        post = json.loads((DIR / "posterior.json").read_text(encoding="utf-8"))
        ws = [{"name": f"ppc_{k:02d}", **th} for k, th in enumerate(post["ppc_draws"])]
    elif which == "variants":
        ws = []
        for j, (v, ch) in enumerate(VARIANTS.items()):
            th = W1.prior_draws(N_VARIANT, s + 2 * j, ch.get("gamma_max", W1.GAMMA_MAX))
            sl = slot_draws(N_VARIANT, s + 2 * j + 1, {k: m for k, m in ch.items() if k != "gamma_max"})
            ws += [{"name": f"var_{v}_{k:03d}", **a, **b} for k, (a, b) in enumerate(zip(th, sl))]
    else:
        raise ValueError(which)
    return {"set": which, "half": CHAIN_SETS[which], "chain": True, "seed": s, "worlds": ws}


def chain_blind_passed() -> bool:
    cb = DIR / "check.json"
    return bool(cb.exists() and json.loads(cb.read_text(encoding="utf-8")).get("passed"))


def set_info(which: str) -> dict:
    d = json.loads((DRAWS / f"{which}.json").read_text(encoding="utf-8"))
    return {"half": d.get("half", SP.DEV), "chain": bool(d.get("chain", False))}


def jobs_for(which: str) -> list[tuple[str, dict]]:
    d = json.loads((DRAWS / f"{which}.json").read_text(encoding="utf-8"))
    return [(w["name"], {k: v for k, v in w.items() if k != "name"}) for w in d["worlds"]]


def read_set(name: str) -> pd.DataFrame:
    p = DIR / f"{name}.jsonl"
    if not p.exists():
        return pd.DataFrame()
    df = pd.DataFrame([json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()])
    return df[df["error"].isna()].reset_index(drop=True) if "error" in df else df


# ---------------------------------------------------------------- fit and check

def _features(U: np.ndarray) -> np.ndarray:
    """The emulator's terms: each parameter (unit scale), its square, and every pairwise product."""
    d = U.shape[1]
    cols = [np.ones(len(U))] + [U[:, i] for i in range(d)] + [U[:, i] ** 2 for i in range(d)]
    cols += [U[:, i] * U[:, j] for i in range(d) for j in range(i + 1, d)]
    return np.column_stack(cols)


def _scale(S: np.ndarray) -> np.ndarray:
    mad = np.median(np.abs(S - np.median(S, axis=0)), axis=0) * 1.4826
    sd = np.nanstd(S, axis=0)
    return np.where(mad > 0, mad, np.where(sd > 0, sd, 1.0))


def thetas(w: pd.DataFrame) -> pd.DataFrame:
    """The slot parameters of each world, from its committed draws (a row's own `pull` is the summary of that name;
    rows written since keep theta whole as well)."""
    by = {}
    for f in DRAWS.glob("*.json"):
        for x in json.loads(f.read_text(encoding="utf-8")).get("worlds", []):
            by[x["name"]] = x
    rows = []
    for name, th in zip(w["name"], w["theta"] if "theta" in w else [None] * len(w)):
        src = th if isinstance(th, dict) else by[name]
        rows.append({k: src[k] for k in BOX})
    return pd.DataFrame(rows, index=w.index)


def fit(stage: str = "all") -> dict:
    """The emulator (ridge regression of each summary, on the fit's scale, on the parameters' quadratic terms) over
    the worlds run so far, and its best point in the box (the refine box's centre, after the coarse set). After the
    refine set, the posterior: over N_CAND points of the box (uniform prior, a Latin hypercube), each weighted by the
    emulator's synthetic likelihood, exp(-1/2 sum_j z_j^2 / v_j), with z_j the predicted difference from the corpus
    in summary j and v_j the emulator's residual variance there (world-to-world noise and the emulator's own error);
    N_POST points resampled by weight, and N_CHECK of them drawn for the predictive check (D179)."""
    real_ = json.loads((DIR / f"real_{SP.DEV}.json").read_text(encoding="utf-8"))
    sets = ["coarse"] if stage == "coarse" else ["coarse", "refine", "refine2"]
    w = pd.concat([read_set(s) for s in sets], ignore_index=True)
    cols = [c for c in FIT if c in w and np.isfinite(real_.get(c, np.nan)) and w[c].notna().all()]
    S = w[cols].to_numpy(float)
    s0 = np.asarray([real_[c] for c in cols], float)
    sc = _scale(S)
    U = np.stack([_to_unit(r) for r in thetas(w).to_dict("records")])
    X = _features(U)
    lam = 1e-3 * len(U)
    B = np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ ((S - s0) / sc))
    resid = (S - s0) / sc - X @ B
    r2 = 1 - resid.var(axis=0) / np.maximum(((S - s0) / sc).var(axis=0), 1e-12)
    v = (resid ** 2).sum(axis=0) / max(1, len(U) - X.shape[1])
    cand = lhs(N_CAND, SEED + 21)
    pred = _features(cand) @ B
    dist = np.sqrt((pred ** 2).sum(axis=1))
    best = _from_unit(cand[int(np.argmin(dist))])
    d_world = np.sqrt((((S - s0) / sc) ** 2).sum(axis=1))
    out = {"stage": stage, "worlds": int(len(w)), "summaries": cols, "scale": dict(zip(cols, sc.tolist())),
           "real": dict(zip(cols, s0.tolist())), "emulator_r2": dict(zip(cols, r2.tolist())),
           "emulator_resid_sd": dict(zip(cols, np.sqrt(v).tolist())),
           "best": best, "best_predicted_distance": float(dist.min()),
           "best_predicted": dict(zip(cols, (s0 + pred[int(np.argmin(dist))] * sc).tolist())),
           "nearest_world": {"name": w.loc[int(np.argmin(d_world)), "name"], "distance": float(d_world.min()),
                             **{c: float(w.loc[int(np.argmin(d_world)), c]) for c in cols}}}
    if stage == "coarse":
        (DIR / "fit_coarse.json").write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
        return out
    ll = -0.5 * (pred ** 2 / v).sum(axis=1)
    wt = np.exp(ll - ll.max())
    wt = wt / wt.sum()
    ess = float(1.0 / (wt ** 2).sum())
    rng = np.random.default_rng(SEED + 31)
    keep = rng.choice(len(cand), size=N_POST, replace=True, p=wt)
    check = [_from_unit(cand[i]) for i in keep[:N_CHECK]]     # the first N_CHECK of the weighted resample

    def q(x, wts):
        o = np.argsort(x)
        cw = np.cumsum(wts[o]) / max(wts.sum(), 1e-12)
        return {p: float(x[o][min(len(x) - 1, np.searchsorted(cw, p))]) for p in (0.025, 0.5, 0.975)}
    vals = pd.DataFrame([_from_unit(u) for u in cand[wt > wt.max() * 1e-12]])
    wv = wt[wt > wt.max() * 1e-12]
    est = {k: q(vals[k].to_numpy(float), wv) for k in BOX}
    post_pred = s0 + (wt[:, None] * pred).sum(axis=0) * sc
    out.update({"posterior_method": "emulator synthetic likelihood", "candidates": N_CAND,
                "effective_candidates": ess, "estimates": est,
                "posterior_predicted_mean": dict(zip(cols, post_pred.tolist())),
                "check_draws": check, "posterior": [{"weight": 1.0, **_from_unit(cand[i])} for i in keep]})
    (DIR / "fit.json").write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    return {kk: vv for kk, vv in out.items() if kk not in ("check_draws", "posterior")}


def check() -> dict:
    """The chain-blind predictive check (the gate of step 3): round 1's rule (`itibar.wording.worlds.ppc`): every
    summary's real value inside the central 98% of the check worlds, and the real distance to their mean inside the
    worlds' 95th percentile of the same distance."""
    real_ = json.loads((DIR / f"real_{SP.DEV}.json").read_text(encoding="utf-8"))
    f = json.loads((DIR / "fit.json").read_text(encoding="utf-8"))
    pred = read_set("check")
    cols = f["summaries"]
    out = W1.ppc(pred, real_, cols, f["scale"])
    out["worlds"] = int(len(pred))
    (DIR / "check.json").write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    # the record committed with the plan (reports/wording2/chain_blind_check.json): the fit's summary and the check
    rec = {"fit": {k: f[k] for k in ("worlds", "summaries", "real", "scale", "emulator_r2", "emulator_resid_sd", "best",
                                     "best_predicted_distance", "nearest_world", "posterior_method",
                                     "effective_candidates", "estimates", "posterior_predicted_mean") if k in f},
           "check": out,
           "check_worlds": {c: {"min": float(pred[c].min()), "median": float(pred[c].median()),
                                "max": float(pred[c].max())} for c in cols}}
    (DRAWS.parent / "chain_blind_check.json").write_text(json.dumps(rec, indent=1, default=float) + "\n",
                                                         encoding="utf-8")
    return out


# ---------------------------------------------------------------- the chain-aware posterior (steps 5 and 7)

def _kept(worlds: pd.DataFrame, real_: dict) -> np.ndarray:
    """The rows `itibar.wording.worlds.abc` keeps and the order its predictive draws pick them in (the same
    selection, repeated here to carry each kept world's slot settings with its adjusted theta)."""
    cols = [c for c in W1.SUMMARIES if np.isfinite(real_.get(c, np.nan)) and worlds[c].notna().all()]
    S = worlds[cols].to_numpy(float)
    s0 = np.asarray([real_[c] for c in cols], float)
    mad = np.median(np.abs(S - np.median(S, axis=0)), axis=0) * 1.4826
    mad[mad <= 0] = 1.0
    d = np.sqrt((((S - s0) / mad) ** 2).sum(axis=1))
    k = max(10, int(round(W1.KEEP * len(worlds))))
    idx = np.argsort(d)[:k]
    h = d[idx].max() if d[idx].max() > 0 else 1.0
    w = 1 - (d[idx] / h) ** 2
    pick = np.random.default_rng(W1.SEED).choice(len(idx), size=W1.N_PPC, replace=True, p=w / w.sum())
    return idx[pick]


def infer(half: str = SP.HELD) -> dict:
    """Round 1's inference (`itibar.wording.worlds.abc`, `ppc`, the anchors and the variants) on round 2's worlds,
    in round 1's posterior format (read by `itibar.wording.analysis`). The real summaries are the half's primary
    run's on its sample (real_chain_<half>.json). `ppc.passed` is true only if this check and the chain-blind check
    of step 3 both pass (§7 of the plan); each is kept beside it, with the chain-blind check of this half's sample
    against the predictive worlds."""
    real_ = json.loads((DIR / f"real_chain_{half}.json").read_text(encoding="utf-8"))
    main_set = "dev" if half == SP.DEV else "main"
    keep_dir = W1.DIR
    try:
        W1.DIR = DIR                        # edge shares from round 2's anchors
        main_ = read_set(main_set)
        post = W1.abc(main_, real_)
        rows = _kept(main_, real_)
        assert len(rows) == len(post["ppc_draws"])
        tm = thetas(main_)
        draws_ = [{**th, **{k: tm.iloc[int(i)][k] for k in BOX}} for th, i in zip(post["ppc_draws"], rows)]
        out = {"half": half, "real": real_, "main": {k: v for k, v in post.items() if k != "ppc_draws"},
               "worlds": int(len(main_))}
        cb = json.loads((DIR / "check.json").read_text(encoding="utf-8")) if (DIR / "check.json").exists() else {}
        out["ppc_chain_blind_step3"] = cb
        pred = read_set("ppc") if half == SP.HELD else pd.DataFrame()
        if len(pred):
            pa_ = W1.ppc(pred, real_, post["summaries_used"], post["mad"])
            f = json.loads((DIR / "fit.json").read_text(encoding="utf-8"))
            rcb = json.loads((DIR / f"real_{half}.json").read_text(encoding="utf-8"))
            out["ppc_chain_blind_held_out"] = W1.ppc(pred, rcb, f["summaries"], f["scale"])
            out["ppc_chain_aware"] = pa_
            out["ppc"] = {**pa_, "passed": bool(pa_["passed"] and cb.get("passed", False))}
        var = read_set("variants") if half == SP.HELD else pd.DataFrame()
        out["variants"] = {}
        for v in VARIANTS:
            sub = var[var["name"].str.startswith(f"var_{v}_")] if len(var) else var
            if len(sub) >= 50:
                out["variants"][v] = W1.abc(sub.reset_index(drop=True), real_)["estimates"]
        anc = read_set("anchors") if half == SP.HELD else pd.DataFrame()
        if len(anc):
            out["anchors"] = {}
            for k, pre in (("R", "anchor_R_"), ("H", "anchor_H_")):
                a = anc[anc["name"].str.startswith(pre)]
                out["anchors"][k] = {c: {"mean": float(a[c].mean()), "p975": float(a[c].quantile(0.975)),
                                         "p025": float(a[c].quantile(0.025)), "worlds": int(a[c].notna().sum())}
                                     for c in W1.SUMMARIES + W1.EXTRA + W1.DEPTHS if c in a}
    finally:
        W1.DIR = keep_dir
    name = "posterior.json" if half == SP.HELD else f"posterior_{half}.json"
    (DIR / name).write_text(json.dumps({**out, "ppc_draws": draws_}, indent=1, default=float) + "\n",
                            encoding="utf-8")
    return out


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "one":
        return _one_cli(argv[1:])
    ap = argparse.ArgumentParser(prog="itibar.wording2.worlds2")
    ap.add_argument("cmd", choices=["sample", "params", "real", "draws", "run", "fit", "check", "infer"])
    ap.add_argument("--half", default=SP.DEV, choices=[SP.DEV, SP.HELD])
    ap.add_argument("--confirm", action="store_true")
    ap.add_argument("--set", default="coarse")
    ap.add_argument("--stage", default="all", choices=["coarse", "all"])
    ap.add_argument("--parallel", type=int, default=6)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    DIR.mkdir(parents=True, exist_ok=True)
    if a.cmd == "sample":
        r = sample(a.half, a.confirm)
    elif a.cmd == "params":
        r = params(a.half, a.confirm)
    elif a.cmd == "real":
        r = real(a.half, a.confirm)
    elif a.cmd == "draws":
        if a.set in CHAIN_SETS and not chain_blind_passed():
            print("the chain-blind check (step 3) did not pass: no chain-aware draws (§7)")
            return
        r = draws(a.set)
    elif a.cmd == "run":
        if a.set in CHAIN_SETS:                 # before the draws file is read: none is written when the check fails
            _guard(CHAIN_SETS[a.set], a.confirm)
            if not chain_blind_passed():
                print("the chain-blind check (step 3) did not pass: no chain-aware world is run (§7)")
                return
        info = set_info(a.set)
        _guard(info["half"], a.confirm)
        if a.set == "variants":                 # §7: the variants run only if the held-out predictive check passed
            pp = DIR / "posterior.json"
            if not (pp.exists() and json.loads(pp.read_text(encoding="utf-8")).get("ppc", {}).get("passed")):
                print("the held-out predictive check did not pass: the simulator variants are not run (§7)")
                return
        run_many(jobs_for(a.set), DIR / f"{a.set}.jsonl", info["half"], a.parallel, a.workers, info["chain"])
        r = {"set": a.set, "worlds": len(read_set(a.set))}
    elif a.cmd == "fit":
        r = fit(a.stage)
    elif a.cmd == "infer":
        _guard(a.half, a.confirm)
        if not chain_blind_passed():
            print("the chain-blind check (step 3) did not pass: no chain-aware worlds to infer from (§7)")
            return
        r = infer(a.half)
    else:
        r = check()
    print(json.dumps(r, indent=1, default=float, ensure_ascii=False)[:4000])


if __name__ == "__main__":
    main()
