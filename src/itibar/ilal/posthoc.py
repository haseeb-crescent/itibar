"""Post hoc analyses for reports/ilal.md §17 (D217), added after the held-out scores were read. None is scored, none
changes a scored number, and none reads a model: they use the outputs already built (out/ilal/ and the stored test
tables under out/ilal/tests/).

- T5(a) split into joint answers (one quoted answer recorded for both men) and separate ones;
- the critics' direction: between versions that differ by raising, by a connected or broken chain, or by an extra
  narrator, how often the preferred version is the stopped, the broken or the longer one;
- T3 by defect and direction, with and without the preferred versions the grouped corpus cannot hold;
- T3 on T2's residual: verdicts no counted ground explains against those some ground does.

Also the record of files changed after the freeze (`amended.json`) and the check that reads it.

    python -m itibar.ilal.posthoc              # -> reports/ilal/tests/post_hoc.json
    python -m itibar.ilal.posthoc check-frozen
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter

import numpy as np
import pandas as pd

from itibar import paths
from itibar.ilal import cases as C
from itibar.ilal import link as L
from itibar.ilal import mapping as M
from itibar.ilal import tests as T
from itibar.ilal.split import DEV, HELD

SETS = ["final", "claude", "codex"]
RES = paths.ROOT / "reports" / "ilal" / "tests"
OUT = RES / "post_hoc.json"
STOP = {"stopped_companion", "stopped_successor"}
# dimension -> the defect that names it, the unimproved form, the improved form
DIMS = {"raising": ("raf_waqf", "stopped", "raised"),
        "connection": ("wasl_irsal", "broken", "connected"),
        "length": ("extra_narrator", "longer", "shorter")}


# ------------------------------------------------------------------------------------------------ direction

def improves(dim: str, fa: set, fb: set) -> bool:
    """Whether version a is the improved form of b on one dimension: raised against stopped (a version partly
    stopped counts as neither), connected against broken, shorter (no extra narrator) against longer."""
    if dim == "raising":
        return "raised" in fa and not (STOP & fa) and bool(STOP & fb) and "raised" not in fb
    if dim == "connection":
        return "connected" in fa and "disconnected" not in fa and "disconnected" in fb and "connected" not in fb
    if dim == "length":
        return "extra_narrator" not in fa and "extra_narrator" in fb
    raise KeyError(dim)


def direction_of(dim: str, fp: set, rejected: list[set]) -> str | None:
    """`unimproved` when the preferred version is the stopped, broken or longer one against every rejected version
    that differs on the dimension, `improved` for the reverse, `mixed` for both, None when none differs."""
    got = set()
    for fr in rejected:
        if improves(dim, fr, fp):
            got.add("unimproved")
        elif improves(dim, fp, fr):
            got.add("improved")
    return None if not got else got.pop() if len(got) == 1 else "mixed"


def verdict_table(labelset: str, law: dict[int, bool] | None = None) -> pd.DataFrame:
    """Verdicts that prefer one version over others, with the half and hadith key of their case (the final links fix
    both), the linked report's law flag, and the direction on each dimension."""
    fl = L.read("final")
    half = dict(zip(fl["case_id"], fl["half"]))
    key = dict(zip(fl["case_id"], fl["split_key"]))
    lk = L.read(labelset)
    lk = lk[lk["confidence"].isin(M.mcfg()["link_confidence"])]
    group = dict(zip(lk["case_id"], lk["group_id"]))
    v = C.read("versions", labelset)
    form = {(c, d, x): set(f) if f is not None else set()
            for c, d, x, f in zip(v["case_id"], v["dispute"], v["version"], v["form"])}
    vd = C.read("verdicts", labelset)
    vd = vd[vd["dispute"].notna() & vd["preferred"].map(len).gt(0) & vd["rejected"].map(len).gt(0)]
    rows = []
    for r in vd.itertuples(index=False):
        fp = form.get((r.case_id, r.dispute, r.preferred[0]), set())
        fr = [form.get((r.case_id, r.dispute, x), set()) for x in r.rejected]
        g = group.get(r.case_id)
        lw = law.get(int(g)) if (law is not None and g is not None and pd.notna(g)) else None
        rows.append({"case_id": r.case_id, "dispute": r.dispute, "verdict_no": int(r.verdict_no), "critic": r.critic,
                     "work": r.work, "confidence": r.confidence, "half": half.get(r.case_id),
                     "key": key.get(r.case_id, f"c{r.case_id}"), "law": lw,
                     **{f"dir_{d}": direction_of(d, fp, fr) for d in DIMS}})
    return pd.DataFrame(rows)


def share_unimproved(t: pd.DataFrame, dim: str, mask=None) -> dict:
    d = t[f"dir_{dim}"]
    m = d.isin(["unimproved", "improved"]).to_numpy().copy()
    if mask is not None:
        m &= np.asarray(mask, bool)
    if m.sum() == 0:
        return {"n": 0}
    b = T.Boot(t["key"])
    e = T.ed(T.share_est(b, (d == "unimproved").to_numpy(), m))
    return {**e, "mixed": int(((d == "mixed").to_numpy() & (np.ones(len(t), bool) if mask is None
                                                            else np.asarray(mask, bool))).sum())}


def direction(law: dict[int, bool]) -> dict:
    out = {}
    for s in SETS:
        t = verdict_table(s, law)
        res = {"n_verdicts": int(len(t)), "pooled": {d: share_unimproved(t, d) for d in DIMS}}
        if s == "final":
            by = {}
            for col in ("critic", "work", "confidence"):
                for val in sorted(t[col].dropna().unique()):
                    by[f"{col}:{val}"] = {d: share_unimproved(t, d, (t[col] == val).to_numpy()) for d in DIMS}
            lw = t["law"]
            by["chapter:law"] = {d: share_unimproved(t, d, (lw == True).to_numpy()) for d in DIMS}   # noqa: E712
            by["chapter:rest"] = {d: share_unimproved(t, d, (lw == False).to_numpy()) for d in DIMS}  # noqa: E712
            by["chapter:unlinked"] = {d: share_unimproved(t, d, lw.isna().to_numpy()) for d in DIMS}
            for h in (DEV, HELD):
                by[f"half:{h}"] = {d: share_unimproved(t, d, (t["half"] == h).to_numpy()) for d in DIMS}
            res["by"] = by
        out[s] = res
    return out


# ------------------------------------------------------------------------------------------------ T5(a), split

def kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    a = np.mean([p == q for p, q in pairs])
    pa, pb = Counter(p for p, _ in pairs), Counter(q for _, q in pairs)
    pe = sum(pa[c] * pb.get(c, 0) for c in pa) / len(pairs) ** 2
    return float((a - pe) / (1 - pe)) if pe < 1 else None


def t5a_pairs(labelset: str, halves: set[str]) -> pd.DataFrame:
    """T5(a)'s pairs as the frozen code builds them (the last verdict of each man on a dispute), with whether the two
    verdicts quote the same words: one joint answer («فقالا») recorded for each man."""
    fl = L.read("final")
    half = dict(zip(fl["case_id"], fl["half"]))
    key = dict(zip(fl["case_id"], fl["split_key"]))
    vd = C.read("verdicts", labelset)
    vd = vd[vd["work"].eq("ibn_abi_hatim") & vd["critic"].isin(["abu_hatim", "abu_zura"]) & vd["dispute"].notna()]
    vd = vd[vd["case_id"].map(half).isin(halves)]
    by: dict = {}
    for r in vd.itertuples(index=False):
        lab = f"{r.outcome}:{','.join(sorted(map(str, r.preferred)))}"
        words = tuple(sorted(" ".join(str(w).split()) for w in (r.words if r.words is not None else [])))
        by.setdefault((r.case_id, r.dispute), {})[r.critic] = (lab, words)
    rows = []
    for (c, d), x in by.items():
        if len(x) == 2:
            (la, wa), (lb, wb) = x["abu_hatim"], x["abu_zura"]
            rows.append({"case_id": c, "dispute": d, "key": key.get(c, f"c{c}"), "a": la, "b": lb,
                         "joint": bool(wa) and wa == wb})
    return pd.DataFrame(rows)


def t5a_stats(p: pd.DataFrame) -> dict:
    if p.empty:
        return {"n": 0}
    b = T.Boot(p["key"])
    agree = (p["a"] == p["b"]).to_numpy()
    return {**T.ed(T.share_est(b, agree)), "kappa": kappa(list(zip(p["a"], p["b"])))}


def t5a_split() -> dict:
    out = {}
    for s in SETS:
        for name, halves in (("held_out", {HELD}), ("both", {DEV, HELD})):
            p = t5a_pairs(s, halves)
            j = p["joint"].to_numpy(bool) if len(p) else np.zeros(0, bool)
            out[f"{s}:{name}"] = {"pooled": t5a_stats(p), "joint": t5a_stats(p[j]), "separate": t5a_stats(p[~j]),
                                  "share_joint": float(j.mean()) if len(p) else None}
    return out


# ------------------------------------------------------------------------------------------------ T3 splits

def t3_table(half: str, labelset: str) -> pd.DataFrame:
    p = C.out_dir() / "tests" / half / f"t3_{labelset}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


def chains_per_version(labelset: str) -> dict[tuple[str, str, str], int]:
    vc = pd.read_parquet(M.out_path(), columns=["case_id", "dispute", "version", "source", "labelset"],
                         filters=[("labelset", "=", labelset)])
    vc = vc[vc["source"] == "corpus"]
    return {k: int(n) for k, n in vc.groupby(["case_id", "dispute", "version"]).size().items()}


def cannot_hold(t: pd.DataFrame, labelset: str, nch: dict | None = None) -> np.ndarray:
    """Rows of a T3 table whose preferred version the grouped corpus cannot hold: a stopped form (D211 gives it only
    chains of its own form, and grouped reports are raised) with no corpus chain at any date."""
    v = C.read("versions", labelset)
    form = {(c, d, x): set(f) if f is not None else set()
            for c, d, x, f in zip(v["case_id"], v["dispute"], v["version"], v["form"])}
    nch = chains_per_version(labelset) if nch is None else nch
    return np.array([bool(STOP & form.get((c, d, x), set())) and nch.get((c, d, x), 0) == 0
                     for c, d, x in zip(t["case_id"], t["dispute"], t["preferred"])], bool)


def t3_direction() -> dict:
    """For each of raf_waqf, wasl_irsal and extra_narrator: T3 on the verdicts preferring the unimproved form and on
    those preferring the improved one; the preferred versions with no line at the critic's horizon, and those the
    grouped corpus cannot hold (a stopped form: D211 gives it only chains of its own form, which grouped reports never
    are); and the T3 numbers without the latter."""
    out = {}
    s = "final"
    vt = verdict_table(s).set_index(["case_id", "verdict_no"])
    v = C.read("versions", s)
    form = {(c, d, x): set(f) if f is not None else set()
            for c, d, x, f in zip(v["case_id"], v["dispute"], v["version"], v["form"])}
    nch = chains_per_version(s)
    for half in (HELD, DEV):
        t = t3_table(half, s)
        if t.empty:
            continue
        b = T.Boot(t["key"])
        res = {}
        for dim, (defect, worse, better) in DIMS.items():
            has = t["defects"].map(lambda x: defect in set(x)).to_numpy(bool)
            dirs = np.array([vt[f"dir_{dim}"].get((c, int(n))) for c, n in zip(t["case_id"], t["verdict_no"])],
                            dtype=object)
            fp = [form.get((c, d, x), set()) for c, d, x in zip(t["case_id"], t["dispute"], t["preferred"])]
            stopped = np.array([bool(STOP & f) for f in fp])
            none_any = np.array([nch.get((c, d, x), 0) == 0 for c, d, x in zip(t["case_id"], t["dispute"],
                                                                               t["preferred"])])
            no_h = t["h_p"].to_numpy() == 0
            cannot = stopped & none_any
            live = t["d_c"].to_numpy() >= 1
            r = {"verdicts": int(has.sum()), "live": int((has & live).sum()),
                 "no_horizon_line": int((has & no_h).sum()),
                 "cannot_hold": int((has & cannot).sum()),
                 "no_chain_other_form": int((has & none_any & ~stopped).sum())}
            for name, m in (("all", has), ("unimproved", has & (dirs == "unimproved")),
                            ("improved", has & (dirs == "improved")), ("other", has & ~np.isin(dirs, ["unimproved",
                                                                                                    "improved"]))):
                r[name] = T.t3_stats(t, b, m)
                r[f"{name}_holdable"] = T.t3_stats(t, b, m & ~cannot)
            res[defect] = r
        out[half] = res
    return out


def t2_table(half: str, labelset: str) -> pd.DataFrame:
    p = C.out_dir() / "tests" / half / f"t2_{labelset}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


def residual_masks(t2: pd.DataFrame) -> dict[str, pd.Series]:
    """Per verdict (case, dispute, critic, preferred): True when no pair of it has a counted ground favouring the
    preferred version. `fixed`: the route ground pointing the pick's way (the unfamiliar route), flags read as
    booleans; `frozen`: the stored column."""
    f = lambda c: t2[c].to_numpy(float)
    fl = lambda c: t2[c].map(T.flag).to_numpy(bool)
    base = (f("p_h") > f("r_h")) | (np.nan_to_num(f("p_grade"), nan=99) < np.nan_to_num(f("r_grade"), nan=99)) | \
           (np.nan_to_num(f("p_special"), nan=-1) > np.nan_to_num(f("r_special"), nan=-1)) | \
           (fl("p_city") & ~fl("r_city"))
    fixed = base | (~fl("p_trodden") & fl("r_trodden"))
    k = ["case_id", "dispute", "critic", "preferred"]
    out = {}
    for name, fav in (("fixed", fixed), ("frozen", t2["favoured"].to_numpy(bool))):
        g = t2[k].assign(fav=fav).groupby(k)["fav"].any()
        out[name] = ~g
    return out


def t3_residual() -> dict:
    out = {}
    runs = [(HELD, "final"), (DEV, "final"), (HELD, "claude"), (HELD, "codex")]
    for half, s in runs:
        t3, t2 = t3_table(half, s), t2_table(half, s)
        if t3.empty or t2.empty:
            continue
        b = T.Boot(t3["key"])
        ks = list(zip(t3["case_id"], t3["dispute"], t3["critic"], t3["preferred"]))
        hold = ~cannot_hold(t3, s)
        res = {}
        for name, resid in residual_masks(t2).items():
            r = np.array([resid.get(k) for k in ks], dtype=object)
            rm, em = np.array([x is True or x is np.True_ for x in r]), np.array([x is False or x is np.False_
                                                                                   for x in r])
            live = t3["d_c"].to_numpy() >= 1
            am = t3["am"].to_numpy(bool)
            res[name] = {"residual": T.t3_stats(t3, b, rm), "explained": T.t3_stats(t3, b, em),
                         "residual_holdable": T.t3_stats(t3, b, rm & hold),
                         "explained_holdable": T.t3_stats(t3, b, em & hold),
                         "cannot_hold_residual": int((rm & ~hold & live).sum()),
                         "cannot_hold_explained": int((em & ~hold & live).sum()),
                         "unmatched": int((~rm & ~em).sum()),
                         "against_share_residual": float((am & rm & live).sum() / max(1, (rm & live).sum())),
                         "against_share_explained": float((am & em & live).sum() / max(1, (em & live).sum()))}
        out[f"{s}:{half}"] = res
    return out


# ------------------------------------------------------------------------------------------------ the freeze

def check_frozen() -> list[tuple[str, str]]:
    """Each frozen file: `as frozen`, `amended (<decision>)` when it matches a change recorded after the freeze in
    amended.json, or `changed`."""
    fr = json.loads((RES / "frozen.json").read_text())["sha256"]
    am_path = RES / "amended.json"
    am = json.loads(am_path.read_text())["files"] if am_path.exists() else {}
    out = []
    for p, h in fr.items():
        cur = hashlib.sha256((paths.ROOT / p).read_bytes()).hexdigest()
        if cur == h:
            out.append((p, "as frozen"))
        elif p in am and am[p]["sha256"] == cur:
            out.append((p, f"amended ({am[p]['decision']})"))
        else:
            out.append((p, "changed"))
    return out


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def build() -> dict:
    from itibar import data
    from itibar.network_stats import report_meta
    meta = report_meta(data.views())
    law = {int(g): bool(x) for g, x in meta["law"].dropna().items()}
    res = {"note": "Post hoc (D217): computed after the held-out scores were read, from the stored outputs; not scored.",
           "t5a": t5a_split(), "direction": direction(law), "t3_direction": t3_direction(),
           "t3_residual": t3_residual()}
    res = clean(res)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.ilal.posthoc")
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "check-frozen"])
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    if a.cmd == "check-frozen":
        res = check_frozen()
        for p, st in res:
            if st != "as frozen":
                print(f"{st}: {p}")
        bad = [p for p, st in res if st == "changed"]
        print(f"{len(res) - len(bad)} of {len(res)} frozen files as frozen or as amended")
        sys.exit(1 if bad else 0)
    build()
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
