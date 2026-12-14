"""Steps 7 and 8: the tests T1-T6, their placebos and the gates (docs/prompts/ilal.md). The plan, the predictions and
the gates are reports/ilal_predictions.md, committed first (DECISIONS D214); this module computes what it defines.
T7, the replication set, is `itibar.ilal.replication`.

One half at a time, every label set (the final labels are the headline; Claude's and Codex's are the robustness
variant the user asked for):

    python -m itibar.ilal.tests --half development     # exploratory runs, and the gates G1-G3
    python -m itibar.ilal.tests --half held_out        # once, with the code frozen
    -> out/ilal/tests/<half>/results.json, and the per-test tables beside it

The quantities (the plan's §2 and §6):
- a version's horizon lines h(v): the vertex-disjoint lines of its chains written by the critic's death
  (`mapping.lines`); its new later lines Δ(v) = lines(horizon ∪ later) - lines(horizon), later chains after the four
  exclusions of D213. Ties, `other`, unsettled chains and book copies are not counted;
- agreement A = ΣΔ(preferred) / ΣΔ(compared); persistence E = ΣΔ(compared)·s / ΣΔ(compared), with s the preferred
  version's smoothed horizon share (h + ½) / (h(compared) + 1); the shift A - E;
- the placebo: the same verdicts with the preferred label drawn at random among the compared versions, the same
  selection rule, cases and evidence; its shift is the exact expectation over the random labels.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from itibar import data, paths
from itibar.ilal import cases as C
from itibar.ilal import link as L
from itibar.ilal import mapping as M
from itibar.ilal import names as Nm
from itibar.ilal.split import DEV, HELD
from itibar.network_stats import Est, both, neg
from itibar.text import normalize as N

NAN = float("nan")
PLACED_OUT = {"other", "unsettled", "tie"}


def tcfg() -> dict:
    return C.cfg()["tests"]


def gcfg() -> dict:
    return C.cfg()["gates"]


def out_dir(half: str):
    d = C.out_dir() / "tests" / half
    d.mkdir(parents=True, exist_ok=True)
    return d


# ------------------------------------------------------------------------------------------------ scoring

def scored(tri, n: int, floor: int) -> str:
    return "too few" if n < floor else {True: "met", False: "not met", None: "unclear"}[tri]


def ed(e: Est) -> dict:
    return {"point": e.point, "lo": e.lo, "hi": e.hi, "n": int(e.n)}


def pred(test: str, account: str, claim: str, tri, n: int, floor: int | None = None) -> dict:
    floor = tcfg()["floor"] if floor is None else floor
    return {"test": test, "account": account, "claim": claim, "n": int(n), "score": scored(tri, n, floor)}


class Boot:
    """Resampling over hadith: each resample draws the table's hadith keys with replacement (multinomial counts),
    and a statistic is a function of column sums, so a subset is a mask on the same draws."""

    def __init__(self, keys, B: int | None = None, seed: int | None = None):
        B = tcfg()["bootstrap"] if B is None else B
        seed = tcfg()["seed"] if seed is None else seed
        self.codes, uniq = pd.factorize(pd.Series(list(keys), dtype="object"))
        self.k = len(uniq)
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.k, np.full(self.k, 1 / self.k), size=B).astype(float) if self.k else \
            np.zeros((B, 0))

    def sums(self, cols: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
        X = np.column_stack([np.asarray(c, dtype=float) for c in cols]) if cols else np.zeros((len(self.codes), 0))
        per = np.zeros((self.k, X.shape[1]))
        np.add.at(per, self.codes, X)
        return per.sum(0), self.W @ per

    def est(self, fn, cols: list, n: int) -> Est:
        """`fn` maps an array of column sums (m x c) to m statistics."""
        p, P = self.sums(cols)
        with np.errstate(all="ignore"):
            pt = float(fn(p[None, :])[0])
            bs = np.asarray(fn(P), dtype=float)
        bs = bs[np.isfinite(bs)]
        if not math.isfinite(pt) or len(bs) < 0.5 * len(P):
            return Est(pt, NAN, NAN, n)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        return Est(pt, float(lo), float(hi), n)

    def ratio(self, num, den, mask=None, n: int | None = None) -> Est:
        m = np.ones(len(self.codes), bool) if mask is None else np.asarray(mask, bool)
        num, den = np.where(m, num, 0.0), np.where(m, den, 0.0)
        return self.est(lambda S: S[:, 0] / S[:, 1], [num, den], int(m.sum()) if n is None else n)


def flag(x) -> bool:
    """A stored yes/no that may be missing: True for Python and numpy booleans alike (D217: `x is True` missed the
    numpy ones)."""
    return x is not None and not (isinstance(x, float) and math.isnan(x)) and bool(x)


def minority(e: Est):
    """The whole interval below 50%; False when it is wholly above."""
    return None if not e.ok else True if e.hi < 0.5 else False if e.lo > 0.5 else None


def share_est(b: Boot, flag, mask=None) -> Est:
    m = np.ones(len(b.codes), bool) if mask is None else np.asarray(mask, bool)
    return b.ratio(np.asarray(flag, float), np.ones(len(b.codes)), m)


# ------------------------------------------------------------------------------------------------ data

@dataclass(frozen=True)
class Opt:
    extra: bool = False       # supplemental chains (D212), off in the baseline
    cites: bool = True        # the citation exclusion
    named: bool = True        # the named-route exclusion
    raw: bool = False         # chains instead of lines


BASE = Opt()
COUNT_VARIANTS = {"base": BASE, "extra": Opt(extra=True), "exclusions_off": Opt(cites=False, named=False),
                  "raw_chains": Opt(raw=True)}


class Corpus:
    """What every label set reads from the corpus: narrators, the pivots' students and teachers, chapters."""

    def __init__(self, con=None, *, sayings=False):
        self.sayings = sayings
        self.con = con or data.views()
        r = self.con.sql("SELECT id, rank_no, iqama FROM rawis").df()
        self.rank = {int(i): int(k) for i, k in zip(r["id"], r["rank_no"]) if pd.notna(k) and int(k) > 0}
        self.city = {int(i): str(q).replace("،", ",").split(",")[0].strip() for i, q in zip(r["id"], r["iqama"])
                     if isinstance(q, str) and q.strip()}
        from itibar.network_stats import report_meta
        meta = report_meta(self.con)
        self.law = {int(g): bool(x) for g, x in meta["law"].dropna().items()}
        self.law_narrow = {int(g): bool(x) for g, x in meta["law_narrow"].dropna().items()}
        self.student_share: dict[tuple[int, int], float] = {}
        self.top_teacher: dict[int, int] = {}
        self._pivots: set[int] = set()
        if sayings:
            self.con.execute(f"""CREATE TEMP VIEW saying_sanads AS SELECT sanad_id id, cluster_key group_id
                FROM '{paths.OUT_DIR}/network_units/chains.parquet' WHERE unit='C'""")
            units = self.con.sql(f"""SELECT cluster_id, cluster_key, group_id FROM
                '{paths.OUT_DIR}/network_units/units.parquet' WHERE unit='C'""").df()
            self.keys = dict(zip(units.cluster_id, units.cluster_key))
            # Topics are assigned only to themes. Each C inherits its parent's chapter leaves.
            for attr in ("law", "law_narrow"):
                flags = getattr(self, attr)
                setattr(self, attr, {k: flags[g] for k, g in zip(units.cluster_key, units.group_id) if g in flags})

    def pivots(self, pivots: set[int]) -> None:
        """For each pivot: the share of his reports (meaning groups) each student carries, and his most frequent
        teacher (by reports)."""
        new = sorted(set(int(p) for p in pivots) - self._pivots)
        if not new:
            return
        self.con.register("ilal_pivots", pd.DataFrame({"p": new}))
        source = "saying_sanads" if self.sayings else "sanads"
        base = """FROM sanad_rawis a JOIN {source} s ON s.id = a.sanad_id
                  JOIN sanad_rawis b ON b.sanad_id = a.sanad_id AND b.pos = a.pos {} 1
                  WHERE a.rawi_id IN (SELECT p FROM ilal_pivots) AND s.group_id IS NOT NULL"""
        tot = dict(self.con.sql(f"""SELECT a.rawi_id, count(DISTINCT s.group_id) FROM sanad_rawis a
                                   JOIN {source} s ON s.id = a.sanad_id WHERE a.rawi_id IN (SELECT p FROM ilal_pivots)
                                   AND s.group_id IS NOT NULL GROUP BY 1""").fetchall())
        for p, s, n in self.con.sql("SELECT a.rawi_id, b.rawi_id, count(DISTINCT s.group_id) "
                                    + base.format("-", source=source) + " GROUP BY 1, 2").fetchall():
            if tot.get(p):
                self.student_share[(int(p), int(s))] = n / tot[p]
        best: dict[int, tuple[int, int]] = {}
        for p, t, n in self.con.sql("SELECT a.rawi_id, b.rawi_id, count(DISTINCT s.group_id) "
                                    + base.format("+", source=source) + " GROUP BY 1, 2"
                                    + (" ORDER BY 1,2" if self.sayings else "")).fetchall():
            if n > best.get(int(p), (0, 0))[0]:
                best[int(p)] = (n, int(t))
        self.top_teacher.update({p: t for p, (n, t) in best.items()})
        self._pivots.update(new)


def resolved(df: pd.DataFrame) -> pd.DataFrame:
    ok = df["confidence"].isin(M.mcfg()["name_confidence"]) & df["rawi_id"].notna()
    return df[ok & (df["rawi_id"].fillna(-1) > 0)]


class Data:
    """One label set on one half."""

    def __init__(self, labelset: str, half: str, corpus: Corpus, cases: set[str] | None = None):
        self.ls, self.half, self.cp = labelset, half, corpus
        fl = L.read("final")
        self.half_of = dict(zip(fl["case_id"], fl["half"]))
        self.key_of = dict(zip(fl["case_id"], fl["split_key"]))
        keep = {c for c, h in self.half_of.items() if h == half}
        if cases is not None:
            keep &= set(cases)
        self.keep = keep
        lk = L.read(labelset)
        lk = lk[lk["case_id"].isin(keep)]
        self.links = lk.set_index("case_id")
        self.linked = set(lk.loc[lk["confidence"].isin(M.mcfg()["link_confidence"]), "case_id"])
        if corpus.sayings:
            self.links["theme_id"] = self.links["group_id"]
            self.links["group_id"] = self.links.cluster_id.map(corpus.keys)
            self.unplaced = self.linked - set(self.links.group_id.dropna().index)
            self.linked -= self.unplaced
        self.cases = C.read("cases", labelset).pipe(lambda d: d[d["case_id"].isin(keep)]).set_index("case_id")
        self.verdicts = C.read("verdicts", labelset).pipe(lambda d: d[d["case_id"].isin(keep)]).reset_index(drop=True)
        self.versions = C.read("versions", labelset).pipe(lambda d: d[d["case_id"].isin(keep)]).reset_index(drop=True)
        nm = Nm.read(labelset)
        self.names = resolved(nm[nm["case_id"].isin(keep)])
        vc = pd.read_parquet(M.out_path(), filters=[("labelset", "=", labelset)])
        self.vc = vc[vc["case_id"].isin(keep)].reset_index(drop=True)
        self.idx = {k: v for k, v in self.vc.groupby(["case_id", "dispute"]).indices.items()}
        self.vers = {k: list(g["version"]) for k, g in self.versions.groupby(["case_id", "dispute"])}
        self.form = {(c, d, v): set(f) if f is not None else set()
                     for c, d, v, f in zip(self.versions["case_id"], self.versions["dispute"], self.versions["version"],
                                           self.versions["form"])}
        self.in_sahih = {(c, d, v) for c, d, v, s in zip(self.versions["case_id"], self.versions["dispute"],
                                                         self.versions["version"], self.versions["in_sahih"]) if s}
        n = self.names
        self.carriers = {k: set(g["rawi_id"].astype(int)) for k, g in
                         n[n["role"] == "carrier"].groupby(["case_id", "dispute", "version"])}
        self.route0 = {k: int(g.sort_values("pos")["rawi_id"].iloc[0]) for k, g in
                       n[(n["role"] == "route") & (n["pos"] == 0)].groupby(["case_id", "dispute", "version"])}
        self.blamed = {k: set(g["rawi_id"].astype(int)) for k, g in
                       n[n["role"] == "blamed"].groupby(["case_id", "verdict_no"])}
        self._counts: dict = {}
        corpus.pivots(set(self.vc["pivot"].dropna().astype(int)))

    def key(self, case_id: str) -> str:
        return self.key_of.get(case_id, f"c{case_id}")

    def counts(self, case_id: str, dispute: str, critic: str, opt: Opt = BASE) -> dict[str, tuple[int, int]] | None:
        """version -> (horizon lines h, new later lines Δ) for one critic."""
        k = (case_id, dispute, critic, opt)
        if k in self._counts:
            return self._counts[k]
        ix = self.idx.get((case_id, dispute))
        if ix is None:
            self._counts[k] = None
            return None
        sub = self.vc.iloc[ix]
        w = M.when(sub, critic, citations=opt.cites, carriers=opt.named).to_numpy()
        ok = ~sub["copy"].to_numpy(bool)
        if not opt.extra:
            ok &= sub["source"].to_numpy() == "corpus"
        ver, line = sub["version"].to_numpy(), sub["line"].to_numpy()
        out = {}
        for v in self.vers.get((case_id, dispute), []):
            m = ok & (ver == v)
            H = [list(x) for x in line[m & (w == "horizon")]]
            Lt = [list(x) for x in line[m & (w == "later")]]
            if opt.raw:
                out[v] = (len(H), len(Lt))
            else:
                h = M.lines(H) if H else 0
                out[v] = (h, (M.lines(H + Lt) - h) if Lt else 0)
        self._counts[k] = out
        return out


def critic_death(critic: str) -> int:
    return int(C.critics()[critic]["death"])


def between(d: Data, confidences=("firm", "leaning")) -> pd.DataFrame:
    """Verdicts between versions (the plan's §2.3): a named critic, outcome `prefer`, one preferred version and at
    least one rejected, the case linked and the dispute mapped."""
    v = d.verdicts
    crit = set(C.critics())
    v = v[v["critic"].isin(crit) & v["confidence"].isin(confidences) & (v["outcome"] == "prefer")
          & v["dispute"].notna() & v["case_id"].isin(d.linked)].copy()
    v["preferred"] = v["preferred"].map(lambda x: [str(a) for a in x])
    v["rejected"] = v["rejected"].map(lambda x: [str(a) for a in x])
    v = v[v["preferred"].map(len) == 1]
    v["rejected"] = [[r for r in rj if r != p[0]] for rj, p in zip(v["rejected"], v["preferred"])]
    v = v[v["rejected"].map(len) >= 1]
    known = [all((c, ds, x) in d.form for x in p + r) and (c, ds) in d.idx
             for c, ds, p, r in zip(v["case_id"], v["dispute"], v["preferred"], v["rejected"])]
    v = v[np.array(known, bool)].reset_index(drop=True)
    v["key"] = v["case_id"].map(d.key)
    v["group_id"] = v["case_id"].map(lambda c: int(d.links.at[c, "group_id"]))
    return v


# ------------------------------------------------------------------------------------------------ T3

def t3_table(d: Data, v: pd.DataFrame, opt: Opt = BASE, labels: list[str] | None = None) -> pd.DataFrame:
    """One row per verdict: the preferred and compared versions' h and Δ, and the exact placebo terms.
    `labels`: a preferred version per verdict to use instead of the critic's (G1's random labels)."""
    rows = []
    for i, r in enumerate(v.itertuples(index=False)):
        comp = r.preferred + r.rejected
        cn = d.counts(r.case_id, r.dispute, r.critic, opt)
        if cn is None:
            continue
        p = r.preferred[0] if labels is None else labels[i]
        hs = {x: cn.get(x, (0, 0))[0] for x in comp}
        ds = {x: cn.get(x, (0, 0))[1] for x in comp}
        hc, dc, k = sum(hs.values()), sum(ds.values()), len(comp)
        s = (hs[p] + 0.5) / (hc + 1)
        am = hs[p] < hc - hs[p]
        pl_am_num = pl_am_den = pl_all_num = 0.0
        for x in comp:
            sx = (hs[x] + 0.5) / (hc + 1)
            pl_all_num += (ds[x] - dc * sx) / k
            if hs[x] < hc - hs[x]:
                pl_am_num += (ds[x] - dc * sx) / k
                pl_am_den += dc / k
        rows.append({"case_id": r.case_id, "dispute": r.dispute, "verdict_no": r.verdict_no, "work": r.work,
                     "critic": r.critic, "confidence": r.confidence, "key": r.key, "group_id": r.group_id,
                     "preferred": p, "k": k, "h_p": hs[p], "h_c": hc, "d_p": ds[p], "d_c": dc, "s": s,
                     "am": am, "maj": hs[p] > hc - hs[p], "obs_num": ds[p] - dc * s,
                     "pl_am_num": pl_am_num, "pl_am_den": pl_am_den, "pl_all_num": pl_all_num,
                     "sahih": [x for x in comp if (r.case_id, r.dispute, x) in d.in_sahih],
                     "d_by": json.dumps(ds), "h_by": json.dumps(hs),
                     "defects": list(r.defects) if r.defects is not None else [],
                     "reasons": list(r.reasons) if r.reasons is not None else []})
    return pd.DataFrame(rows)


def t3_stats(t: pd.DataFrame, b: Boot | None = None, mask=None) -> dict:
    """The against-majority excess, the shift beyond the placebo over all verdicts (calibration's quantity), agreement
    where the verdict followed the majority, and A against E."""
    if t.empty:
        return {"n": 0}
    b = b or Boot(t["key"])
    m = np.ones(len(t), bool) if mask is None else np.asarray(mask, bool)
    live = m & (t["d_c"].to_numpy() >= 1)
    am = live & t["am"].to_numpy(bool)
    maj = live & t["maj"].to_numpy(bool)
    dc, dp = t["d_c"].to_numpy(float), t["d_p"].to_numpy(float)
    on = lambda x, mm: np.where(mm, x, 0.0)
    excess = b.est(lambda S: S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3],
                   [on(t["obs_num"], am), on(dc, am), on(t["pl_am_num"], live), on(t["pl_am_den"], live)],
                   int(am.sum()))
    shift_am = b.ratio(t["obs_num"].to_numpy(float), dc, am)
    placebo_am = b.est(lambda S: S[:, 0] / S[:, 1], [on(t["pl_am_num"], live), on(t["pl_am_den"], live)],
                       int(live.sum()))
    beyond = b.est(lambda S: (S[:, 0] - S[:, 1]) / S[:, 2], [on(t["obs_num"], live), on(t["pl_all_num"], live),
                                                             on(dc, live)], int(live.sum()))
    agree_maj = b.ratio(dp, dc, maj)
    A = b.ratio(dp, dc, live)
    E = b.ratio(dc * t["s"].to_numpy(float), dc, live)
    return {"n": int(live.sum()), "n_against": int(am.sum()), "n_majority": int(maj.sum()),
            "excess": ed(excess), "shift_against": ed(shift_am), "placebo_against": ed(placebo_am),
            "beyond_placebo": ed(beyond), "agree_majority": ed(agree_maj), "A": ed(A), "E": ed(E)}


def est_of(x: dict) -> Est:
    return Est(x["point"], x["lo"], x["hi"], x["n"])


def t3(d: Data, t: pd.DataFrame) -> dict:
    cfg = tcfg()
    b = Boot(t["key"]) if len(t) else None
    head = t3_stats(t, b)
    out = {"headline": head}
    if not len(t):
        return out
    conf = t["confidence"].to_numpy()
    cal = {c: t3_stats(t, b, conf == c) for c in ("firm", "leaning")}
    live = t["d_c"].to_numpy() >= 1
    dc = t["d_c"].to_numpy(float)
    on = lambda x, mm: np.where(mm, x, 0.0)
    f, l_ = live & (conf == "firm"), live & (conf == "leaning")
    grad = b.est(lambda S: (S[:, 0] - S[:, 1]) / S[:, 2] - (S[:, 3] - S[:, 4]) / S[:, 5],
                 [on(t["obs_num"], f), on(t["pl_all_num"], f), on(dc, f),
                  on(t["obs_num"], l_), on(t["pl_all_num"], l_), on(dc, l_)], int(min(f.sum(), l_.sum())))
    out["calibration"] = cal
    out["gradient_firm_minus_leaning"] = ed(grad)
    # by defect type and reason
    by = {}
    for name, sel in (("raf_waqf", lambda r: "raf_waqf" in r.defects), ("wasl_irsal", lambda r: "wasl_irsal" in r.defects),
                      ("other_teacher", lambda r: "other_teacher" in r.defects),
                      ("extra_narrator", lambda r: "extra_narrator" in r.defects),
                      ("well_trodden", lambda r: "well_trodden" in r.reasons)):
        mk = np.array([sel(r) for r in t.itertuples()], bool)
        by[name] = t3_stats(t, b, mk)
    out["by_defect"] = by
    # by chapter (the user's ruling 3)
    for nm, flag in (("law", d.cp.law), ("law_narrow", d.cp.law_narrow)):
        lw = t["group_id"].map(lambda g: flag.get(int(g))).to_numpy(object)
        out[f"chapter_{nm}"] = {"law": t3_stats(t, b, lw == True),          # noqa: E712
                                "rest": t3_stats(t, b, lw == False)}         # noqa: E712
    ex, gr = est_of(head["excess"]), est_of(out["gradient_firm_minus_leaning"])
    am = est_of(head["agree_majority"])
    ms, small = cfg["margin_share"], cfg["floor_small"]
    nf, nl = cal["firm"]["n"], cal["leaning"]["n"]
    out["predictions"] = [
        pred("T3", "S", "no material excess against the majority, and no material firm-leaning difference",
             both(ex.same(ms), gr.same(ms)), min(head["n_against"], nf if nl >= small else 0)),
        pred("T3", "R", "no material excess against the majority, and agreement a majority where the verdict "
             "followed the majority", both(ex.same(ms), am.above(0.5)), min(head["n_against"], head["n_majority"])),
        pred("T3", "C", "a materially positive excess against the majority, and firm materially above leaning",
             both(ex.higher(ms), gr.higher(ms)), min(head["n_against"], nf if nl >= small else 0)),
    ]
    return out


def g1(d: Data, v: pd.DataFrame) -> dict:
    """G1: random labels on the development half; the share of runs the test would count as insight."""
    g = gcfg()
    rng = np.random.default_rng(tcfg()["seed"])
    flagged, pts = 0, []
    base = t3_table(d, v)
    b = Boot(base["key"], B=g["g1_boot"])
    keep = set(zip(base["case_id"], base["dispute"], base["verdict_no"], base["critic"]))
    vv = v[[k in keep for k in zip(v["case_id"], v["dispute"], v["verdict_no"], v["critic"])]].reset_index(drop=True)
    for _ in range(g["g1_runs"]):
        labels = [rng.choice(p + r) for p, r in zip(vv["preferred"], vv["rejected"])]
        t = t3_table(d, vv, labels=labels)
        s = t3_stats(t, b)
        e = est_of(s["excess"])
        pts.append(e.point)
        flagged += bool(e.higher(tcfg()["margin_share"]))
    share = flagged / g["g1_runs"]
    return {"runs": g["g1_runs"], "flagged": flagged, "share": share, "bar": g["g1_max_flagged"],
            "pass": share <= g["g1_max_flagged"], "mean_excess": float(np.nanmean(pts)), "n": int(len(vv))}


def g3(d: Data) -> dict:
    """G3: chains through a carrier the critic names for one version, placed in his version (alone or tied)."""
    vc = d.vc[d.vc["gate_version"].notna() & (d.vc["source"] == "corpus")]
    placed = vc[~vc["version"].isin(["other", "unsettled"])]
    strict = (placed["version"] == placed["gate_version"]).to_numpy(bool)
    ok = strict | np.array([(v == "tie") and (g in (list(t) if t is not None else []))
                            for v, g, t in zip(placed["version"], placed["gate_version"], placed["tied"])], bool)
    g = gcfg()
    by = {}
    for w, s in placed.assign(ok=ok, strict=strict,
                              work=placed["case_id"].map(lambda c: d.cases.at[c, "work"])).groupby("work"):
        by[w] = {"chains": int(len(s)), "share": float(s["ok"].mean()), "strict": float(s["strict"].mean())}
    n, nd = int(len(placed)), int(placed[["case_id", "dispute"]].drop_duplicates().shape[0])
    share = float(np.mean(ok)) if n else NAN
    return {"chains_named": int(len(vc)), "placed": n, "disputes": nd, "share": share,
            "strict": float(strict.mean()) if n else NAN,
            "other": int((vc["version"] == "other").sum()), "by_work": by, "bar": g["g3_min"],
            "pass": bool(n >= g["g3_min_chains"] and nd >= g["g3_min_disputes"] and share >= g["g3_min"])}


# ------------------------------------------------------------------------------------------------ T1

def corpus_chains(con, groups: set[int], sayings=False) -> dict[int, list[tuple[int, ...]]]:
    con.register("ilal_t1_groups", pd.DataFrame({"g": sorted(groups)}))
    source = "saying_sanads" if sayings else "sanads"
    rows = con.sql(f"""SELECT s.group_id, s.id, list(sr.rawi_id ORDER BY sr.pos) FROM {source} s
                      JOIN sanad_rawis sr ON sr.sanad_id = s.id WHERE s.group_id IN (SELECT g FROM ilal_t1_groups)
                      GROUP BY 1, 2""").fetchall()
    out: dict[int, list[tuple[int, ...]]] = defaultdict(list)
    for g, _, r in rows:
        out[int(g)].append(tuple(int(a) for a in r))
    return out


T1_CLASSES = ["exact", "partial", "one_off_student", "one_off_teacher", "above", "below", "elsewhere"]


def t1_class(pivot: int, cls: set[int], pcl: set[int], chains: list[tuple[int, ...]]) -> str:
    if pivot in cls:
        return "exact"
    if pivot in pcl:
        return "partial"
    return nearest(pivot, cls, chains)


def nearest(pivot: int, cls: set[int], chains: list[tuple[int, ...]]) -> str:
    """Where the pivot sits against the nearest common link on a chain through both (descriptive for partials)."""
    if pivot in cls:
        return "exact"
    best = None
    for ch in chains:
        if pivot not in ch:
            continue
        ip = ch.index(pivot)
        for j, a in enumerate(ch):
            if a in cls:
                dlt = ip - j          # > 0: the pivot is nearer the companion (above); < 0: nearer the books
                if best is None or abs(dlt) < abs(best):
                    best = dlt
    if best is None:
        return "elsewhere"
    if best == -1:
        return "one_off_student"
    if best == 1:
        return "one_off_teacher"
    return "above" if best > 0 else "below"


def t1(d: Data, con, chains_cache: dict) -> tuple[pd.DataFrame, dict]:
    v = d.versions
    top = v[v["within"].isna()][["case_id", "dispute"]].drop_duplicates()
    top = top[top["case_id"].isin(d.linked)]
    piv = d.names[(d.names["role"] == "pivot")]
    pv = {(c, ds): int(r) for c, ds, r, w in zip(piv["case_id"], piv["dispute"], piv["rawi_id"], piv["within"])
          if not isinstance(w, str)}
    if d.cp.sayings:
        links = pd.read_parquet(paths.OUT_DIR / "network_units/links.parquet", filters=[("unit", "=", "C")])
        links["group_id"] = links.cluster_key
        rec = pd.read_parquet(paths.OUT_DIR / "network_units/branching.parquet",
                              columns=["cluster_key", "partial"], filters=[("unit", "=", "C"), ("k", "=", 2)])
        rec = rec.rename(columns={"cluster_key": "group_id", "partial": "pcl_k2"})
    else:
        links = pd.read_parquet(paths.OUT_DIR / "network/links.parquet")
        rec = pd.read_parquet(paths.records_path(), columns=["group_id", "pcl_k2"])
    lk = defaultdict(set)
    for u, g, c, var, node in zip(links["unit"], links["group_id"], links["companion"], links["variant"],
                                  links["node"]):
        if var in ("base", "full") and isinstance(node, str) and node.startswith("r"):
            lk[(u, int(g), int(c), var)].add(int(node[1:]))
    pcl = {int(g): {int(x[1:]) for x in (p if p is not None else []) if str(x).startswith("r")}
           for g, p in zip(rec["group_id"], rec["pcl_k2"])}
    groups = {int(d.links.at[c, "group_id"]) for c in top["case_id"]}
    need = groups - set(chains_cache)
    if need:
        chains_cache.update(corpus_chains(con, need, d.cp.sayings))
    rows = []
    for c, ds in zip(top["case_id"], top["dispute"]):
        p = pv.get((c, ds))
        if p is None:
            continue
        g = int(d.links.at[c, "group_id"])
        comp = d.links.at[c, "companion_rawi"]
        unit, cmp_ = ("K", int(comp)) if pd.notna(comp) else ("G", -1)
        if d.cp.sayings:
            unit, cmp_ = "C", -1
        ch = chains_cache.get(g, [])
        if unit == "K":
            ch = [x for x in ch if x and x[-1] == cmp_] or ch
        row = {"case_id": c, "dispute": ds, "work": d.cases.at[c, "work"], "key": d.key(c), "group_id": g,
               "unit": unit, "companion": cmp_, "pivot": p}
        for var in ("base", "full"):
            cls = lk.get((unit, g, cmp_, var), set())
            row[f"n_cl_{var}"] = len(cls)
            row[f"cls_{var}"] = t1_class(p, cls, pcl.get(g, set()), ch) if cls else "no_common_link"
            row[f"near_{var}"] = nearest(p, cls, ch) if cls else "no_common_link"
        rows.append(row)
    t = pd.DataFrame(rows)
    return t, t1_stats(t)


def t1_stats(t: pd.DataFrame) -> dict:
    out = {}
    if t.empty:
        return {"n": 0}
    for var in ("base", "full"):
        s = t[t[f"cls_{var}"] != "no_common_link"].reset_index(drop=True)
        if s.empty:
            out[var] = {"n": 0}
            continue
        b = Boot(s["key"])
        c = s[f"cls_{var}"].to_numpy()
        shares = {k: ed(share_est(b, c == k)) for k in T1_CLASSES}
        exact = share_est(b, c == "exact")
        exact_or_partial = share_est(b, np.isin(c, ["exact", "partial"]))
        near = np.isin(c, ["one_off_student", "one_off_teacher", "above", "below"])
        below = share_est(b, np.isin(c, ["below", "one_off_student"]), near)
        out[var] = {"n": int(len(s)), "no_common_link": int((t[f"cls_{var}"] == "no_common_link").sum()),
                    "shares": shares, "below_among_near": ed(below), "exact_or_partial": ed(exact_or_partial),
                    "partial_position": s.loc[s[f"cls_{var}"] == "partial", f"near_{var}"].value_counts().to_dict(),
                    "by_work": {w: {k: float((g[f"cls_{var}"] == k).mean()) for k in T1_CLASSES} | {"n": int(len(g))}
                                for w, g in s.groupby("work")}}
        if var == "base":
            out["predictions"] = [
                pred("T1", "Juynboll", "the pivot is the common link in a majority of cases", exact.above(0.5), len(s)),
                pred("T1", "Özkan", "the pivot is the common link in a minority, and below it in a majority of the "
                     "cases near one", both(minority(exact), below.above(0.5)), min(len(s), int(near.sum()))),
                pred("T1", "Juynboll (variant)", "a common link or a partial one in a majority of cases",
                     exact_or_partial.above(0.5), len(s)),
            ]
    return out


# ------------------------------------------------------------------------------------------------ T2

def version_features(d: Data, r, x: str, cn: dict) -> dict:
    """One compared version's features at the critic's horizon (the plan's §5)."""
    case, ds, crit = r.case_id, r.dispute, r.critic
    death = critic_death(crit)
    ix = d.idx[(case, ds)]
    sub = d.vc.iloc[ix]
    mine = sub[(sub["version"] == x) & (sub["source"] == "corpus") & ~sub["copy"].to_numpy(bool)
               & (sub["written"].fillna(1e9) <= death)]
    pivot = int(sub["pivot"].iloc[0])
    carriers = d.carriers.get((case, ds, x), set())
    people = carriers or set(int(s) for s in mine["student"].dropna())
    ranks = [d.cp.rank[a] for a in people if a in d.cp.rank]
    special = max((d.cp.student_share.get((pivot, a), 0.0) for a in people), default=NAN)
    first = d.route0.get((case, ds, x))
    if first is None:
        ups = [u[0] for u in mine["up"] if u is not None and len(u)]
        first = Counter(ups).most_common(1)[0][0] if ups else None
    tt = d.cp.top_teacher.get(pivot)
    pc = d.cp.city.get(pivot)
    return {"h": cn.get(x, (0, 0))[0], "grade": min(ranks) if ranks else NAN, "special": special,
            "trodden": (first == tt) if (first is not None and tt is not None) else None,
            "city": any(d.cp.city.get(a) == pc for a in carriers) if (pc and carriers) else None,
            "form": sorted(d.form.get((case, ds, x), set())), "carriers": sorted(carriers),
            "trusted": bool(carriers) and all(1 <= d.cp.rank.get(a, 99) <= tcfg()["trusted_max"] for a in carriers)
            and any(a in d.cp.rank for a in carriers)}


FORMS = ["raised", "stopped_companion", "stopped_successor", "connected", "disconnected", "extra_narrator"]


def adds(fa: set, fb: set) -> str | None:
    if "raised" in fa and ({"stopped_companion", "stopped_successor"} & fb) and "raised" not in fb:
        return "raises"
    if "connected" in fa and "disconnected" in fb and "connected" not in fb:
        return "connects"
    if "extra_narrator" in fa and "extra_narrator" not in fb:
        return "adds_narrator"
    return None


def t2(d: Data, v: pd.DataFrame, opt: Opt = BASE) -> tuple[pd.DataFrame, dict]:
    rows = []
    for r in v.itertuples(index=False):
        cn = d.counts(r.case_id, r.dispute, r.critic, opt)
        if cn is None:
            continue
        p = r.preferred[0]
        fp = version_features(d, r, p, cn)
        for x in r.rejected:
            fx = version_features(d, r, x, cn)
            rows.append({"case_id": r.case_id, "dispute": r.dispute, "critic": r.critic, "work": r.work,
                         "confidence": r.confidence, "key": r.key, "preferred": p, "rejected": x,
                         **{f"p_{k}": val for k, val in fp.items()}, **{f"r_{k}": val for k, val in fx.items()}})
    t = pd.DataFrame(rows)
    if t.empty:
        return t, {"n": 0}
    b = Boot(t["key"])
    pick = {}

    def rate(win, live, name):
        pick[name] = ed(share_est(b, np.asarray(win, bool), np.asarray(live, bool)))

    hp, hr = t["p_h"].to_numpy(float), t["r_h"].to_numpy(float)
    rate(hp > hr, hp != hr, "more_lines")
    gp, gr = t["p_grade"].to_numpy(float), t["r_grade"].to_numpy(float)
    rate(gp < gr, np.isfinite(gp) & np.isfinite(gr) & (gp != gr), "better_grade")
    sp, sr = t["p_special"].to_numpy(float), t["r_special"].to_numpy(float)
    rate(sp > sr, np.isfinite(sp) & np.isfinite(sr) & (sp != sr), "special_student")
    tp, tr = t["p_trodden"].map(flag).to_numpy(bool), t["r_trodden"].map(flag).to_numpy(bool)
    known = t["p_trodden"].notna().to_numpy() & t["r_trodden"].notna().to_numpy()
    rate(~tp & tr, known & (tp != tr), "unfamiliar_route")
    cp_, cr = t["p_city"].map(flag).to_numpy(bool), t["r_city"].map(flag).to_numpy(bool)
    rate(cp_ & ~cr, t["p_city"].notna().to_numpy() & t["r_city"].notna().to_numpy() & (cp_ != cr), "townsman")
    # what no counted feature explains: more lines, a better grade, the special student, the townsman, the familiar route
    favour = (hp > hr) | (np.nan_to_num(gp, nan=99) < np.nan_to_num(gr, nan=99)) | \
             (np.nan_to_num(sp, nan=-1) > np.nan_to_num(sr, nan=-1)) | (cp_ & ~cr) | (tp & ~tr)
    resid = share_est(b, ~favour)
    model = t2_model(t)
    out = {"n_pairs": int(len(t)), "n_verdicts": int(t[["case_id", "dispute", "critic"]].drop_duplicates().shape[0]),
           "picks": pick, "residual": ed(resid), "model": model}
    out["scored"] = t2_scored(d, opt)
    return t.assign(favoured=favour), out


def t2_model(t: pd.DataFrame) -> dict:
    """A logistic model on the paired differences, in random orientation; 5-fold accuracy, folds by hadith."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold

    def feats(pre):
        f = {"lines": np.log1p(t[f"{pre}_h"].to_numpy(float)),
             "grade": -t[f"{pre}_grade"].to_numpy(float),
             "special": t[f"{pre}_special"].to_numpy(float),
             "trodden": t[f"{pre}_trodden"].map(lambda x: 1.0 if flag(x) else 0.0).to_numpy(),
             "city": t[f"{pre}_city"].map(lambda x: 1.0 if flag(x) else 0.0).to_numpy()}
        for fm in FORMS:
            f[fm] = t[f"{pre}_form"].map(lambda x: 1.0 if fm in x else 0.0).to_numpy()
        return pd.DataFrame(f)

    X = (feats("p") - feats("r")).fillna(0.0).to_numpy()
    if len(X) < 50 or t["key"].nunique() < 5:
        return {"n": int(len(X))}
    rng = np.random.default_rng(tcfg()["seed"])
    sign = rng.choice([-1.0, 1.0], size=len(X))
    Xs, y = X * sign[:, None], (sign > 0).astype(int)
    acc = []
    for tr, te in GroupKFold(n_splits=5).split(Xs, y, groups=t["key"]):
        m = LogisticRegression(max_iter=1000).fit(Xs[tr], y[tr])
        acc.append(float((m.predict(Xs[te]) == y[te]).mean()))
    m = LogisticRegression(max_iter=1000).fit(Xs, y)
    names = list(feats("p").columns)
    return {"n": int(len(X)), "cv_accuracy": float(np.mean(acc)), "folds": acc,
            "coef": dict(zip(names, map(float, m.coef_[0])))}


def t2_scored(d: Data, opt: Opt = BASE) -> dict:
    """The early critics against the later rules: a trustworthy narrator's version adds, the other does not."""
    v = d.verdicts
    v = v[v["critic"].isin(set(C.critics())) & v["confidence"].isin(["firm", "leaning"])
          & v["outcome"].isin(["prefer", "both"]) & v["dispute"].notna() & v["case_id"].isin(d.linked)]
    rows = []
    for r in v.itertuples(index=False):
        if (r.case_id, r.dispute) not in d.idx:
            continue
        pref = [str(x) for x in r.preferred]
        rej = [str(x) for x in r.rejected]
        comp = list(dict.fromkeys(pref + rej))
        cn = d.counts(r.case_id, r.dispute, r.critic, opt)
        if cn is None:
            continue
        hit = None
        for a in comp:
            for bb in comp:
                if a == bb:
                    continue
                kind = adds(d.form.get((r.case_id, r.dispute, a), set()), d.form.get((r.case_id, r.dispute, bb), set()))
                if kind is None:
                    continue
                fa = version_features(d, r, a, cn)
                if not fa["trusted"]:
                    continue
                fb = version_features(d, r, bb, cn)
                if not ((a in pref) or (a in rej)):
                    continue
                hit = {"case_id": r.case_id, "dispute": r.dispute, "critic": r.critic, "work": r.work,
                       "key": d.key(r.case_id), "kind": kind, "adding": a, "other": bb,
                       "accepted": (a in pref) or r.outcome == "both",
                       "more_lines": fa["h"] >= fb["h"],
                       "special": (fa["special"] if math.isfinite(fa["special"]) else -1)
                       > (fb["special"] if math.isfinite(fb["special"]) else -1)}
                break
            if hit:
                break
        if hit:
            rows.append(hit)
    t = pd.DataFrame(rows)
    if t.empty:
        return {"n": 0}
    b = Boot(t["key"])
    acc = t["accepted"].to_numpy(bool)
    ml, sp = t["more_lines"].to_numpy(bool), t["special"].to_numpy(bool)
    rate = share_est(b, acc)
    on = lambda x, mm: np.where(mm, x, 0.0)
    dn = b.est(lambda S: S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3], [on(acc, ml), ml * 1.0, on(acc, ~ml), (~ml) * 1.0],
               int(min(ml.sum(), (~ml).sum())))
    ds = b.est(lambda S: S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3], [on(acc, sp), sp * 1.0, on(acc, ~sp), (~sp) * 1.0],
               int(min(sp.sum(), (~sp).sum())))
    ms = tcfg()["margin_share"]
    return {"n": int(len(t)), "by_kind": t["kind"].value_counts().to_dict(), "acceptance": ed(rate),
            "by_number": ed(dn), "by_special": ed(ds),
            "predictions": [
                pred("T2", "later rules", "acceptance is a majority", rate.above(0.5), len(t)),
                pred("T2", "early critics", "acceptance is a minority, and materially higher with at least as many "
                     "lines and with the special student",
                     both(minority(rate), dn.higher(ms), ds.higher(ms)), len(t))],
            "cases": t.to_dict("records")}


# ------------------------------------------------------------------------------------------------ T4

SKELETON = str.maketrans({"ب": "ٮ", "ت": "ٮ", "ث": "ٮ", "ن": "ٮ", "ي": "ٮ", "ج": "ح", "خ": "ح", "ذ": "د", "ز": "ر",
                          "ش": "س", "ض": "ص", "ظ": "ط", "غ": "ع", "ق": "ف", "ة": "ه"})


def phrase_tokens(s: str) -> list[str]:
    return [w for w in N.normalize_text(s).split() if w]


def find(tokens: list[str], ph: list[str]) -> list[int]:
    n = len(ph)
    return [i for i in range(len(tokens) - n + 1) if tokens[i:i + n] == ph]


class TextWorld:
    """The linked groups' texts, 3a's sites and 3b's entries, for T4."""

    def __init__(self, groups: set[int], keys=None):
        cols = ["version_id", "group_id", "kind", "tok_cmp", "tok_seg", "chains", "attrib_chains", "alt_chains"]
        t = pq.read_table(paths.OUT_DIR / "texts.parquet", columns=cols,
                          filters=[("group_id", "in", sorted(groups))]).to_pandas() if groups else pd.DataFrame(columns=cols)
        if keys:
            units = pq.read_table(paths.OUT_DIR / "units.parquet", columns=["version_id", "cluster_id"],
                                  filters=[("group_id", "in", sorted(groups))]).to_pandas()
            t = t.merge(units.drop_duplicates(), on="version_id")
            t["group_id"] = t.cluster_id.map(keys)
        t["tok_cmp"] = t["tok_cmp"].map(lambda x: list(x) if x is not None else [])
        t["tok_seg"] = t["tok_seg"].map(lambda x: list(x) if x is not None else [])
        self.texts = {int(g): s.reset_index(drop=True) for g, s in t.groupby("group_id")}
        vids = sorted(set(t["version_id"].astype(int)))
        con = data.views()
        con.register("ilal_t4_v", pd.DataFrame({"v": vids}))
        s = con.sql(f"""SELECT site_id, version_id, reading_id, tok_from, tok_to FROM read_parquet(
                        '{paths.OUT_DIR / "sites.parquet"}') WHERE reading_id IS NOT NULL
                        AND version_id IN (SELECT v FROM ilal_t4_v)""").df()
        self.sites = {int(v): g for v, g in s.groupby("version_id")}
        e = pq.read_table(paths.OUT_DIR / "wording2" / "entries.parquet",
                          columns=["group_id", "cluster_id", "site_id", "reading_id", "narrator"],
                          filters=[("group_id", "in", sorted(groups))]).to_pandas() if groups else pd.DataFrame()
        if keys and len(e):
            e["group_id"] = e.cluster_id.map(keys)
        self.entry_groups = set(e["group_id"].astype(int)) if len(e) else set()
        self.entries: dict[tuple[str, int], set[int]] = defaultdict(set)
        for si, ri, nn in zip(e.get("site_id", []), e.get("reading_id", []), e.get("narrator", [])):
            if pd.notna(nn):
                self.entries[(si, int(ri))].add(int(nn))
        # corpus rarity: document frequency of each token over every text
        df = Counter()
        for toks in pq.read_table(paths.OUT_DIR / "texts.parquet", columns=["tok_cmp"]).column("tok_cmp").to_pylist():
            if toks:
                df.update(set(toks))
        self.df = df


def t4_check(tw: TextWorld, g: int, ph: list[str], named: set[int], attrib: str = "attrib_chains") -> dict:
    tx = tw.texts.get(g)
    if tx is None or not ph:
        return {}
    full = tx["kind"].to_numpy() == "full"
    hold, spans = [], []
    for i, toks in enumerate(tx["tok_cmp"]):
        f = find(toks, ph)
        hold.append(bool(f))
        spans.append(f)
    hold = np.array(hold, bool)
    out = {"found": bool(hold.any())}
    if not hold.any():
        return out
    if full.sum() >= 2 and (hold & full).any():
        out["a"] = bool((full & ~hold).any())
    if g in tw.entry_groups:
        hit = False
        for i in np.flatnonzero(hold):
            vid = int(tx.at[i, "version_id"])
            s = tw.sites.get(vid)
            if s is None:
                continue
            for j in spans[i]:
                lo, hi = j, j + len(ph) - 1
                sel = s[(s["tok_from"] <= hi) & (s["tok_to"] >= lo)]
                for si, ri in zip(sel["site_id"], sel["reading_id"]):
                    if tw.entries.get((si, int(ri)), set()) & named:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                break
        out["b"] = hit
    # (c): inside the quoted speech in one text, in the frame in another
    ins = outs = False
    for i in np.flatnonzero(hold):
        seg = tx.at[i, "tok_seg"]
        for j in spans[i]:
            ss = seg[j:j + len(ph)]
            if ss and all(x == "quoted" for x in ss):
                ins = True
            elif ss and all(x != "quoted" for x in ss):
                outs = True
    out["c"] = ins and outs
    return out


def skeleton_variant(tw: TextWorld, g: int, ph: list[str]) -> bool:
    tx = tw.texts.get(g)
    if tx is None:
        return False
    sk = [w.translate(SKELETON) for w in ph]
    for toks in tx["tok_cmp"]:
        for i in range(len(toks) - len(ph) + 1):
            win = toks[i:i + len(ph)]
            if win != ph and [w.translate(SKELETON) for w in win] == sk:
                return True
    return False


def placebos(tw: TextWorld, g: int, ph: list[str], n: int, rng, cuts: np.ndarray) -> list[list[str]]:
    tx = tw.texts.get(g)
    if tx is None:
        return []
    full = [t for t, k in zip(tx["tok_cmp"], tx["kind"]) if k == "full" and len(t) >= len(ph)]
    if not full:
        return []
    band = int(np.searchsorted(cuts, min(tw.df.get(w, 0) for w in ph), side="right"))
    out, tries = [], 0
    while len(out) < n and tries < 50 * n:
        tries += 1
        toks = full[rng.integers(len(full))]
        i = int(rng.integers(len(toks) - len(ph) + 1))
        cand = toks[i:i + len(ph)]
        if cand == ph or any(w in ph for w in cand):
            continue
        if int(np.searchsorted(cuts, min(tw.df.get(w, 0) for w in cand), side="right")) == band:
            out.append(cand)
    return out


def t4(d: Data, tw: TextWorld) -> tuple[pd.DataFrame, dict]:
    v = d.verdicts
    v = v[v["concerns_words"].fillna(False).astype(bool) & v["case_id"].isin(d.linked)]
    rng = np.random.default_rng(tcfg()["seed"])
    groups = {int(d.links.at[c, "group_id"]) for c in v["case_id"]}
    all_tok = [w for g in groups if g in tw.texts for toks in tw.texts[g]["tok_cmp"] for w in toks]
    cuts = np.quantile([tw.df.get(w, 0) for w in all_tok], [0.25, 0.5, 0.75]) if all_tok else np.array([1, 2, 3])
    piv = d.names[d.names["role"] == "pivot"]
    pivots = {(c, ds): int(r) for c, ds, r in zip(piv["case_id"], piv["dispute"], piv["rawi_id"])}
    rows = []
    for r in v.itertuples(index=False):
        g = int(d.links.at[r.case_id, "group_id"])
        named = set(d.blamed.get((r.case_id, r.verdict_no), set()))
        for (c, ds, _), cs in d.carriers.items():
            if c == r.case_id:
                named |= cs
        named |= {p for (c, ds), p in pivots.items() if c == r.case_id}
        kinds = set(r.defects if r.defects is not None else []) | ({r.wording_kind} if r.wording_kind else set())
        phs = [phrase_tokens(w) for w in (r.wording_words if r.wording_words is not None else [])]
        phs = [p for p in phs if len(p) >= tcfg()["t4_min_tokens"]]
        for k, ph in enumerate(phs):
            real = t4_check(tw, g, ph, named)
            if not real.get("found"):
                rows.append({"case_id": r.case_id, "verdict_no": r.verdict_no, "key": d.key(r.case_id), "group_id": g,
                             "phrase": " ".join(ph), "found": False, "kinds": sorted(kinds)})
                continue
            pls = [t4_check(tw, g, p, named) for p in placebos(tw, g, ph, tcfg()["t4_placebos"], rng, cuts)]
            row = {"case_id": r.case_id, "verdict_no": r.verdict_no, "key": d.key(r.case_id), "group_id": g,
                   "phrase": " ".join(ph), "found": True, "kinds": sorted(kinds), "n_placebo": len(pls),
                   "named": sorted(named)}
            for q in ("a", "b", "c"):
                row[q] = real.get(q)
                vals = [p.get(q) for p in pls if p.get(q) is not None]
                row[f"{q}_placebo"] = float(np.mean(vals)) if vals else None
            if "tashif" in kinds:
                row["d"] = (sum(bool(t4_check(tw, g, p, named).get("found")) for p in phs) >= 2) or \
                    skeleton_variant(tw, g, ph)
            rows.append(row)
    t = pd.DataFrame(rows)
    return t, t4_stats(t)


def t4_stats(t: pd.DataFrame) -> dict:
    if t.empty or "a" not in t:
        return {"n_phrases": int(len(t))}
    out = {"n_phrases": int(len(t)), "found": int(t["found"].sum()),
           "verdicts": int(t[["case_id", "verdict_no"]].drop_duplicates().shape[0]),
           "verdicts_found": int(t.loc[t["found"], ["case_id", "verdict_no"]].drop_duplicates().shape[0])}
    ms = tcfg()["margin_share"]
    res = {}
    for q in ("a", "b", "c"):
        s = t[t[q].notna() & t[f"{q}_placebo"].notna()].reset_index(drop=True)
        if s.empty:
            res[q] = {"n": 0}
            continue
        b = Boot(s["key"])
        real = s[q].astype(bool).to_numpy(float)
        pl = s[f"{q}_placebo"].to_numpy(float)
        res[q] = {"n": int(len(s)), "hit": ed(share_est(b, real)),
                  "placebo": ed(b.ratio(pl, np.ones(len(s)))),
                  "above_placebo": ed(b.ratio(real - pl, np.ones(len(s))))}
        res[q]["_est"] = (b.ratio(real, np.ones(len(s))), b.ratio(real - pl, np.ones(len(s))))
    out.update({q: {k: x for k, x in r.items() if k != "_est"} for q, r in res.items()})
    if "_est" in res.get("b", {}) and "_est" in res.get("a", {}):
        hb, db = res["b"]["_est"]
        _, da = res["a"]["_est"]
        bar = both(hb.at_least(0.30), db.higher(0.10))
        nb = res["b"]["n"]
        small = tcfg()["floor_small"]
        out["pass_bar"] = scored(bar, nb, small)
        out["predictions"] = [
            pred("T4", "C", "(a) and (b) materially above the placebo, and (b) meets the pass bar",
                 both(da.higher(ms), db.higher(ms), bar), min(nb, res["a"]["n"]), small),
            pred("T4", "S", "(b) no material difference from the placebo", db.same(ms), nb, small)]
    if "d" in t:
        dd = t[t["d"].notna()]
        out["d"] = {"n": int(len(dd)), "hit": float(dd["d"].astype(bool).mean()) if len(dd) else None}
    return out


# ------------------------------------------------------------------------------------------------ T5

def t5(d: Data, v: pd.DataFrame, opt: Opt = BASE) -> dict:
    out = {}
    # (a) Abū Ḥātim against Abū Zurʿa
    vv = d.verdicts[d.verdicts["work"].eq("ibn_abi_hatim") & d.verdicts["critic"].isin(["abu_hatim", "abu_zura"])
                    & d.verdicts["dispute"].notna()]
    lab = lambda r: f"{r.outcome}:{','.join(sorted(map(str, r.preferred)))}"
    by = defaultdict(dict)
    for r in vv.itertuples(index=False):
        by[(r.case_id, r.dispute)][r.critic] = lab(r)
    pairs = [(x["abu_hatim"], x["abu_zura"]) for x in by.values() if len(x) == 2]
    if pairs:
        a = np.array([p == q for p, q in pairs])
        cats = sorted({p for pq_ in pairs for p in pq_})
        pa = Counter(p for p, _ in pairs)
        pb = Counter(q for _, q in pairs)
        pe = sum(pa[c] * pb[c] for c in cats) / len(pairs) ** 2
        out["a"] = {"n": len(pairs), "agreement": float(a.mean()),
                    "kappa": float((a.mean() - pe) / (1 - pe)) if pe < 1 else None}
    # (b) the same report and pivot in two works
    t = between(d)
    t["pivot"] = [int(d.vc.iloc[d.idx[(c, ds)]]["pivot"].iloc[0]) for c, ds in zip(t["case_id"], t["dispute"])]
    placed = {}
    for (c, ds), ix in d.idx.items():
        s = d.vc.iloc[ix]
        placed[(c, ds)] = dict(zip(s["sanad_id"], s["version"]))
    res = []
    for (g, p), s in t.groupby(["group_id", "pivot"]):
        rs = list(s.itertuples(index=False))
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                x, y = rs[i], rs[j]
                if x.work == y.work:                    # two works (T5(a) has the critics within one)
                    continue
                px, py = placed[(x.case_id, x.dispute)], placed[(y.case_id, y.dispute)]
                shared = [sid for sid, ver in px.items() if ver == x.preferred[0] and sid in py
                          and py[sid] in set(y.preferred + y.rejected)]
                if not shared:
                    continue
                share = np.mean([py[sid] == y.preferred[0] for sid in shared])
                res.append({"group_id": g, "a": f"{x.work}/{x.critic}", "b": f"{y.work}/{y.critic}",
                            "chains": len(shared), "agree": share > 0.5, "disagree": share < 0.5})
    rb = pd.DataFrame(res)
    if len(rb):
        rb["pair"] = [" vs ".join(sorted([a, b])) for a, b in zip(rb["a"], rb["b"])]
        out["b"] = {"n": int(len(rb)), "agreement": float(rb["agree"].mean()),
                    "by_pair": {k: {"n": int(len(s)), "agreement": float(s["agree"].mean())}
                                for k, s in rb.groupby("pair")}}
    # (c) the Tatabbuʿ against the version in the Ṣaḥīḥ
    tt = t3_table(d, t[t["work"] == "daraqutni_tatabbu"].reset_index(drop=True), opt)
    if len(tt):
        st = t3_stats(tt)
        sah = tt[tt["sahih"].map(len) > 0]
        d_s = sum(sum(json.loads(db)[x] for x in sh) for db, sh in zip(sah["d_by"], sah["sahih"]))
        d_p = int(sah["d_p"].sum())
        be = est_of(st["beyond_placebo"]) if st.get("n") else Est(NAN, NAN, NAN, 0)
        ms, small = tcfg()["margin_share"], tcfg()["floor_small"]
        out["c"] = {"stats": st, "with_sahih_version": int(len(sah)), "new_lines_preferred": d_p,
                    "new_lines_sahih_version": int(d_s),
                    "predictions": [pred("T5c", "S", "no material excess", be.same(ms), st.get("n", 0), small),
                                    pred("T5c", "R", "no material excess", be.same(ms), st.get("n", 0), small),
                                    pred("T5c", "C", "a materially positive excess", be.higher(ms), st.get("n", 0),
                                         small)]}
    # (d) coherence: blame against rating
    bl = d.names[d.names["role"] == "blamed"]
    seen = d.names[d.names["role"].isin(["pivot", "carrier", "route", "blamed"])]
    app = seen.groupby("rawi_id")["case_id"].nunique()
    blm = bl.groupby("rawi_id")["case_id"].nunique().reindex(app.index, fill_value=0)
    rk = pd.Series({i: d.cp.rank.get(int(i)) for i in app.index}).dropna()
    rk = rk[rk > 1]                                   # companions are not rated
    if len(rk) >= 30:
        x = (blm[rk.index] / app[rk.index]).to_numpy(float)
        y = rk.to_numpy(float)
        from scipy.stats import spearmanr
        rho = float(spearmanr(x, y).statistic)
        rng = np.random.default_rng(tcfg()["seed"])
        bs = []
        for _ in range(tcfg()["bootstrap"]):
            i = rng.integers(len(x), size=len(x))
            bs.append(spearmanr(x[i], y[i]).statistic)
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        out["d"] = {"narrators": int(len(rk)), "rho": rho, "lo": float(lo), "hi": float(hi),
                    "blamed": int((blm[rk.index] > 0).sum()),
                    "blame_rate_by_level": {int(k): float(s.mean()) for k, s in
                                            pd.Series(x, index=y.astype(int)).groupby(level=0)}}
    return out


# ------------------------------------------------------------------------------------------------ T6

def t6() -> dict:
    """3b round 2's companion nodes, trusted against distrusted, within strata of the same tree shape (exploratory:
    both halves were used by 3b)."""
    from itibar.wording import analysis as A
    out = {}
    frames = []
    for half, run in (("development", "run_development"), ("held_out", "run_held_out")):
        c = A.load(paths.OUT_DIR / "wording2" / run, trusted_max=tcfg()["trusted_max"])
        n = c.t["nodes"]
        n = n[n["testable"].fillna(False).astype(bool) & (n["depth"] == 0)].copy()
        n["cls"] = n["report_id"].map(A.top_class(c))
        rep = c.t["reports"].set_index("report_id")
        n["tdepth"] = n["report_id"].map(rep["testable_depth"])
        n["half"] = half
        if half == "held_out":
            q = A.q1(c)["estimates"]
            out["reproduced_3b"] = {"trusted": q["pass_companion_trusted"], "distrusted": q["pass_companion_distrusted"],
                                    "distrusted_minus_trusted": q["distrusted_minus_trusted"]}
        frames.append(n)
    n = pd.concat(frames, ignore_index=True)
    n = n[n["cls"].isin(["trusted", "distrusted"])].reset_index(drop=True)
    n["passed"] = n["passed"].astype(bool)
    band = lambda x, cuts: int(np.searchsorted(cuts, x, side="right"))
    n["stratum"] = [f"{band(b, [2.5, 3.5, 5.5])}-{band(v, [3.5, 7.5, 15.5])}-{band(dd if pd.notna(dd) else 0, [0.5, 1.5, 2.5])}-"
                    f"{band(cm, [2.5, 5.5, 10.5])}" for b, v, dd, cm in
                    zip(n["branches"], n["n"], n["tdepth"], n["compilers"])]

    def stat(df: pd.DataFrame) -> tuple[float, float]:
        tr, di = df[df["cls"] == "trusted"], df[df["cls"] == "distrusted"]
        raw = di["passed"].mean() - tr["passed"].mean()
        g = df.groupby(["stratum", "cls"])["passed"].agg(["mean", "size"]).unstack("cls")
        g = g.dropna()
        if g.empty:
            return raw, NAN
        w = g[("size", "distrusted")]
        diff = g[("mean", "distrusted")] - g[("mean", "trusted")]
        return raw, float((w * diff).sum() / w.sum())

    def boot(df: pd.DataFrame) -> dict:
        raw, st = stat(df)
        rng = np.random.default_rng(tcfg()["seed"])
        reps = df["report_id"].unique()
        by = df.groupby("report_id").indices
        bs_r, bs_s = [], []
        for _ in range(tcfg()["bootstrap"]):
            pick = rng.choice(reps, size=len(reps))
            ix = np.concatenate([by[r] for r in pick])
            a, s = stat(df.iloc[ix])
            bs_r.append(a)
            bs_s.append(s)
        q = lambda x: [float(v) for v in np.nanpercentile(x, [2.5, 97.5])]
        cover = df.groupby("stratum")["cls"].nunique()
        kept = df[df["stratum"].isin(cover[cover == 2].index)]
        return {"nodes": int(len(df)), "reports": int(df["report_id"].nunique()),
                "trusted": int((df["cls"] == "trusted").sum()), "distrusted": int((df["cls"] == "distrusted").sum()),
                "unstratified": {"point": float(raw), "interval": q(bs_r)},
                "stratified": {"point": float(st), "interval": q(bs_s)},
                "distrusted_in_shared_strata": int((kept["cls"] == "distrusted").sum())}

    out["both_halves"] = boot(n)
    out["held_out"] = boot(n[n["half"] == "held_out"].reset_index(drop=True))
    s = out["both_halves"]["stratified"]
    e = Est(s["point"], s["interval"][0], s["interval"][1], out["both_halves"]["reports"])
    ms = tcfg()["margin_share"]
    out["predictions"] = [pred("T6", "R", "no material difference within strata (exploratory)", e.same(ms), e.n),
                          pred("T6", "C", "distrusted materially lower within strata (exploratory)", e.lower(ms), e.n)]
    return out


# ------------------------------------------------------------------------------------------------ the run

def variants_t3(d: Data, v: pd.DataFrame, base: pd.DataFrame) -> dict:
    """The robustness variants of the plan's §10 that T3 can take."""
    out = {}
    b = Boot(base["key"]) if len(base) else None
    if not len(base):
        return out
    out["firm_only"] = t3_stats(base, b, base["confidence"].to_numpy() == "firm")
    for w in sorted(base["work"].unique()):
        out[f"work:{w}"] = t3_stats(base, b, base["work"].to_numpy() == w)
    for c in sorted(base["critic"].unique()):
        out[f"critic:{c}"] = t3_stats(base, b, base["critic"].to_numpy() == c)
    out["without_five"] = t3_stats(base, b, ~base["case_id"].isin(tcfg()["read_while_building"]).to_numpy())
    for name, opt in COUNT_VARIANTS.items():
        if name == "base":
            continue
        t = t3_table(d, v, opt)
        out[name] = t3_stats(t)
    return out


def run_set(labelset: str, half: str, cp: Corpus, tw: TextWorld | None, chains_cache: dict, cases=None,
            gates: bool = False) -> tuple[dict, dict[str, pd.DataFrame]]:
    t0 = time.time()
    d = Data(labelset, half, cp, cases)
    v = between(d)
    res: dict = {"labelset": labelset, "half": half, "verdicts_between": int(len(v))}
    if cp.sayings:
        res["theme_only"] = len(d.unplaced)
        res["placed"] = len(d.linked)
    tabs: dict[str, pd.DataFrame] = {}
    t1t, res["T1"] = t1(d, cp.con, chains_cache)
    tabs["t1"] = t1t
    base = t3_table(d, v)
    tabs["t3"] = base
    res["T3"] = t3(d, base)
    res["T3"]["variants"] = variants_t3(d, v, base)
    # Keep the carrier sample intact. Only the prominence covariates change in T2.
    if cp.sayings:
        d.linked.update(d.unplaced)
        d.links["group_id"] = d.links.group_id.fillna(d.links.theme_id)
    t2t, res["T2"] = t2(d, between(d) if cp.sayings else v)
    tabs["t2"] = t2t
    tabs["t2_scored"] = pd.DataFrame(res["T2"]["scored"].pop("cases", []))
    res["T2"]["variants"] = {k: {x: y for x, y in t2_scored(d, o).items() if x != "cases"}
                             for k, o in (("extra", Opt(extra=True)), ("raw_chains", Opt(raw=True)))}
    if cp.sayings:
        d.linked -= d.unplaced
    if tw is not None:
        t4t, res["T4"] = t4(d, tw)
        tabs["t4"] = t4t
    res["T5"] = t5(d, v)
    res["T5"]["variants"] = {"extra": t5(d, v, Opt(extra=True)).get("c")}
    if gates:
        res["G3"] = g3(d)
        res["G1"] = g1(d, v)
        b = res.get("T4", {}).get("b", {})
        pl = b.get("placebo", {}).get("point") if b.get("n") else None
        res["G2"] = {"placebo_b": pl, "n": b.get("n", 0), "bar": gcfg()["g2_max_placebo_b"],
                     "pass": pl is not None and pl <= gcfg()["g2_max_placebo_b"]}
    res["seconds"] = round(time.time() - t0)
    print(f"tests[{labelset}/{half}]: {len(v):,} verdicts between versions, T3 n={res['T3']['headline'].get('n')} "
          f"({res['seconds']}s)", flush=True)
    return res, tabs


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, np.ndarray):
        return clean(x.tolist())
    return x


def run(half: str, sets: list[str] | None = None, cases=None, t6_too: bool = True, *, sayings=False) -> dict:
    sets = sets or C.labelsets()
    cp = Corpus(sayings=sayings)
    groups = set()
    for s in sets:
        lk = L.read(s)
        fl = L.read("final")
        hv = dict(zip(fl["case_id"], fl["half"]))
        lk = lk[lk["case_id"].map(hv).eq(half) & lk["confidence"].isin(M.mcfg()["link_confidence"])]
        if cases is not None:
            lk = lk[lk["case_id"].isin(cases)]
        vd = C.read("verdicts", s)
        cw = set(vd.loc[vd["concerns_words"].fillna(False).astype(bool), "case_id"])
        groups |= set(lk.loc[lk["case_id"].isin(cw), "group_id"].astype(int))
    tw = TextWorld(groups, cp.keys if sayings else None)
    chains_cache: dict = {}
    out = {"half": half, "sets": {}, "headline": C.cfg().get("headline_labelset", "final")}
    od = out_dir(half if cases is None else f"{half}_subset")
    if sayings:
        od = out_dir("sayings/" + half)
    for s in sets:
        res, tabs = run_set(s, half, cp, tw, chains_cache, cases, gates=(half == DEV))
        out["sets"][s] = res
        for k, t in tabs.items():
            if sayings and "group_id" in t:
                t["cluster_id"] = t.pop("group_id").map({v: k for k, v in cp.keys.items()})
            t.assign(labelset=s).to_parquet(od / f"{k}_{s}.parquet", index=False)
    if t6_too:
        out["T6"] = t6()
    with open(od / "results.json", "w", encoding="utf-8") as f:
        json.dump(clean(out), f, ensure_ascii=False, indent=1)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.ilal.tests")
    ap.add_argument("--half", choices=[DEV, HELD], required=True)
    ap.add_argument("--sets", default=None)
    ap.add_argument("--cases", default=None, help="comma-separated case ids (a quick check; written to <half>_subset)")
    ap.add_argument("--no-t6", action="store_true")
    a = ap.parse_args(sys.argv[1:] if argv is None else argv)
    run(a.half, a.sets.split(",") if a.sets else None, a.cases.split(",") if a.cases else None, not a.no_t6)


if __name__ == "__main__":
    main()
