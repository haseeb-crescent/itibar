"""reports/wording.md and figures fig14-fig17 (`make wording-report`), from out/wording/scores.json (the scores,
`itibar.wording.analysis`), run.json, robustness.json, notes.json, the worlds' factors and posterior, and the bench
gate. Every number in the report is read from those files; the prose around them was written after the one real run
(step 5) and says which parts are post hoc."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from itibar import paths
from itibar.wording import worlds

OUT = paths.OUT_DIR / "wording"
ACCOUNTS = ("S", "R", "C")


def _read(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def table(header, rows) -> str:
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                     + ["| " + " | ".join(str(x) for x in r) + " |" for r in rows])


def ok(x) -> bool:
    return x is not None and isinstance(x, (int, float)) and np.isfinite(x)


def pct(x, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%" if ok(x) else "–"


def num(x, d: int = 2) -> str:
    return f"{x:,.{d}f}" if ok(x) else "–"


def n_(x) -> str:
    return f"{int(x):,}" if ok(x) else "–"


def sh(e: dict | None, d: int = 1) -> str:
    """A share with its interval, in percent."""
    if not e or not ok(e.get("point")):
        return "–"
    if not ok(e.get("lo")):
        return pct(e["point"], d)
    return f"{100 * e['point']:.{d}f}% [{100 * e['lo']:.{d}f}, {100 * e['hi']:.{d}f}]"


def pts(e: dict | None, d: int = 1) -> str:
    """A difference of shares, in percentage points."""
    if not e or not ok(e.get("point")):
        return "–"
    if not ok(e.get("lo")):
        return f"{100 * e['point']:+.{d}f} pts"
    return f"{100 * e['point']:+.{d}f} [{100 * e['lo']:+.{d}f}, {100 * e['hi']:+.{d}f}] pts"


def rat(e: dict | None, d: int = 2) -> str:
    if not e or not ok(e.get("point")):
        return "–"
    if not ok(e.get("lo")):
        return f"{e['point']:.{d}f}"
    return f"{e['point']:.{d}f} [{e['lo']:.{d}f}, {e['hi']:.{d}f}]"


def yrs(e: dict | None) -> str:
    if not e or not ok(e.get("point")):
        return "–"
    return f"{e['point']:.0f} years [{e['lo']:.0f}, {e['hi']:.0f}]" if ok(e.get("lo")) else f"{e['point']:.0f} years"


def cred(e: dict | None) -> str:
    """A posterior median with its 95% credible interval, in percent."""
    if not e:
        return "–"
    return f"{100 * e['0.5']:.1f}% [{100 * e['0.025']:.1f}, {100 * e['0.975']:.1f}]"


def accounts_of(label: str) -> list[str]:
    """'S-J, R, C' -> ['S', 'R', 'C'] (S-J and S-C both count for S, and are named in the cell)."""
    out = []
    for a in label.split(","):
        a = a.strip()
        out.append(a[0] if a.startswith("S") else a)
    return out


def score_grid(preds: list[dict]) -> list[list[str]]:
    """One row per (question, part): the score under each account, `none` where it made no prediction."""
    rows, index = [], {}
    for p in preds:
        key = (p["question"], p["part"])
        if key not in index:
            index[key] = len(rows)
            rows.append({"q": p["question"], "part": p["part"], **{a: [] for a in ACCOUNTS}})
        r = rows[index[key]]
        for a in accounts_of(p["account"]):
            lab = p["account"].strip()
            tag = "" if lab in ACCOUNTS or "," in lab else f" ({lab})"
            r[a].append(p["score"] + tag)
    return [[r["q"], r["part"] or "–", *[("; ".join(r[a]) if r[a] else "none") for a in ACCOUNTS]] for r in rows]


def tally(preds: list[dict]) -> list[list]:
    labels = ("met", "not met", "unclear", "too few", "not measured")
    out = []
    for a in ACCOUNTS:
        sc = [p["score"] for p in preds if a in accounts_of(p["account"])]
        out.append([a] + [sc.count(x) for x in labels])
    return out


def quoted(preds: list[dict], q: str) -> str:
    lines = []
    for p in preds:
        if p["question"] != q:
            continue
        part = f"*{p['part']}*, " if p["part"] else ""
        extra = f" (would be {p['would_be']})" if p.get("would_be") else ""
        lines.append(f"- {part}**{p['account']}**: {p['claim']}. **{p['score']}**{extra} (n = {p['n']:,}).")
    return "\n".join(lines)


# ---------------------------------------------------------------- the report

def build() -> str:
    s = _read(OUT / "scores.json")
    ex = _read(OUT / "example.json")
    run = _read(OUT / "run.json")
    rob = _read(OUT / "robustness.json")
    notes = _read(OUT / "notes.json")
    post = _read(worlds.DIR / "posterior.json")
    fac = _read(worlds.DIR / "factors.json")
    from itibar import bench
    gate = _read(bench.WORDING_DIR / "gate.json")
    preds = s.get("predictions", [])
    parts = [header(), material(s, run, gate),
             q1(s) + img("fig14_wording_nodes", "Pass share of testable nodes by depth, against the honest and "
                         "heavy-borrowing worlds"),
             q2(s) + img("fig15_wording_depth", "Reports by testable and verified depth"),
             q3(s, post, fac) + img("fig16_wording_worlds", "The nine summaries in the corpus against the simulated "
                                    "worlds" if post.get("ppc") and not post["ppc"].get("passed") else
                                    "Mismatch rate per edge by carrier class in the worlds"),
             q4(s) + img("fig17_wording_fidelity", "Measured change rate by Taqrīb level"),
             q5(s), q6(s), gold(s), instrument(notes), robustness(rob, preds), results(preds),
             plain(s, post, ex), cannot(post), post_hoc(s, notes)]
    return "\n\n".join(p for p in parts if p) + "\n"


def img(name: str, alt: str) -> str:
    f = paths.FIGURES_DIR / f"{name}.png"
    return f"\n\n![{alt}](../figures/{name}.png)" if f.exists() else ""


def header() -> str:
    return ("# What the words say about the chains (3b)\n\n"
            "*Generated by `make wording-report` (`itibar.wording.report`) from `out/wording/` (`make wording`, "
            "`make wording-worlds`, `make wording-notes`) and `bench/wording/gate.json`. The predictions and the "
            "analysis plan are in [wording_predictions.md](wording_predictions.md), committed (f5628a1) before any "
            "code that sets wording against chains had run on the corpus, and not edited since. The instrument was "
            "fixed on the bench (`make wording-bench`) before the one real run. Every departure from the plan is in "
            "DECISIONS (D158–D173), and anything worked out after the results were seen is marked post hoc.*\n\n"
            "Three accounts are scored the same way. **S**, the skeptic (Schacht, Juynboll, Cook): isnāds grow "
            "backwards and spread. **R**: real transmission, progressively recorded (Motzki, Schoeler, Görke). "
            "**C**, the classical critics: transmission is real, a fringe of weak narrators borrowed and changed "
            "texts, and the ratings find that fringe. The words are set against the chains: where a narrator's "
            "students' versions resemble each other more than they resemble other lines, the words confirm separate "
            "transmission through him. Nothing here says whether a hadith is authentic, and no version is called "
            "forged: a version whose wording sits with another branch is reported as that.")


def material(s, run, gate) -> str:
    p = run.get("primary", {})
    e1 = s.get("Q1", {}).get("estimates", {})
    rows = [["reports (text cluster × named companion)", n_(p.get("reports"))],
            ["versions as evidence", n_(p.get("versions"))],
            ["nodes with two or more branches", n_(p.get("nodes"))],
            ["testable nodes (≥ 50 arrangements)", n_(p.get("testable"))],
            ["reports with a testable node", n_(e1.get("testable_reports"))],
            ["versions scored for mismatch", n_(p.get("scored"))],
            ["entries placed (Q5)", n_(p.get("entries"))],
            ["narrators ranked (≥ 5 opportunities)", n_(p.get("narrators_ranked"))],
            ["companion pairs (directed)", n_(p.get("pairs"))]]
    g = gate
    gl = [["1 false positives (null bench)", sh({"point": g.get("gate1_null", {}).get("share"),
                                                  "lo": (g.get("gate1_null", {}).get("ci") or [None])[0],
                                                  "hi": (g.get("gate1_null", {}).get("ci") or [None, None])[1]}),
           "≤ 5.5%", "pass" if g.get("gate1_null", {}).get("ok") else "fail"],
          ["2 power", sh({"point": g.get("gate2_power", {}).get("share"),
                          "lo": (g.get("gate2_power", {}).get("ci") or [None])[0],
                          "hi": (g.get("gate2_power", {}).get("ci") or [None, None])[1]}), "≥ 50%",
           "pass" if g.get("gate2_power", {}).get("ok") else "fail"],
          ["6 honest versions flagged (held out)", pct(g.get("gate6_honest_held_out", {}).get("held_out_flagged")),
           "≤ 6%", "pass" if g.get("gate6_honest_held_out", {}).get("ok") else "fail"]]
    return ("## 1. The material and the instrument\n\n"
            "A **report** is one saying (a text cluster) as one named companion's; a **version** is one book's text "
            "of it with its chain. A **node** is a narrator in one line of a report, with two or more student "
            "branches below him. The node test asks whether versions from different books are nearest to versions "
            "on their own branch more often than chance (permutations within books), and a node is **testable** "
            "when there is enough material for the answer to reach p = 0.02.\n\n"
            + table(["", "count"], rows) +
            "\n\nThe instrument was fixed on a simulated corpus with known history before the real run "
            "(`bench/wording/gate.json`, D159–D168). Every gate passed except the detection of a narrator who mixed "
            "two teachers' texts (D168), which is therefore not scored; entries are placed on a span, not on one "
            "narrator (D166).\n\n" + table(["gate", "bench", "level", ""], gl))


def q1(s) -> str:
    q = s.get("Q1", {})
    e = q.get("estimates", {})
    pos = q.get("by_position", {})
    rows = [[k, n_(v.get("nodes")), n_(v.get("reports")), sh(v.get("pass")), pct(v.get("declared")),
             num(v.get("z"))] for k, v in sorted(pos.items())]
    dep = q.get("secondary", {}).get("depth", [])
    rows_d = [[("5+" if r["depth"] >= 5 else r["depth"]), n_(r["nodes"]), sh(r["pass"]), pct(r["declared"]),
               num(r["z"])] for r in dep]
    gen = q.get("secondary", {}).get("generation", [])
    rows_g = [[("–" if r["generation"] < 0 else r["generation"]), n_(r["nodes"]), sh(r["pass"]),
               pct(r["declared"]), num(r["z"])] for r in gen if r["nodes"] >= 20]
    R = e.get("anchors_R", {})
    return ("## 2. Q1: is there a transmission signal?\n\n"
            "**Primary:** the share of testable nodes that pass (p ≤ 0.05), below the common link and at the "
            "companion, and **RC**, that share divided by the share in simulated worlds where every line is honest "
            "(the R-anchors, run on 1,000 sampled reports of the corpus's own chain trees).\n\n"
            + table(["", "pass share", "R-anchors' mean", "RC"], [
                ["below the common link", sh(e.get("pass_below")), pct(R.get("pass_below")), rat(e.get("rc_below"))],
                ["at the companion", sh(e.get("pass_companion")), pct(R.get("pass_companion")),
                 rat(e.get("rc_companion"))],
                ["at the companion, branches all trusted", sh(e.get("pass_companion_trusted")),
                 pct(R.get("pass_companion_trusted")), rat(e.get("rc_companion_trusted"))],
                ["at the companion, a branch distrusted", sh(e.get("pass_companion_distrusted")), "–", "–"],
                ["distrusted − trusted", pts(e.get("distrusted_minus_trusted")), "–", "–"]])
            + f"\n\nThe heavy-borrowing anchors' 97.5th percentile at the companion: {pct(e.get('anchor_H_p975'))}. "
            f"Declared (Benjamini–Hochberg q ≤ 0.05 over all testable nodes): {pct(e.get('declared_share'))}.\n\n"
            + quoted(s.get("predictions", []), "Q1")
            + "\n\nBy position against the network's common link (above it is reported, not scored):\n\n"
            + table(["position", "nodes", "reports", "pass", "declared", "mean z"], rows)
            + "\n\nBy depth (0 = the companion) and by the node narrator's generation (ṭabaqa):\n\n"
            + table(["depth", "nodes", "pass", "declared", "mean z"], rows_d) + "\n\n"
            + table(["generation", "nodes", "pass", "declared", "mean z"], rows_g))


def q2(s) -> str:
    q = s.get("Q2", {})
    e = q.get("estimates", {})
    t, v = q.get("testable", {}), q.get("verified", {})
    deps = sorted(set(t.get("depth", {})) | set(v.get("depth", {})), key=int)
    rows = [[("5+" if int(k) >= 5 else k), n_(t.get("depth", {}).get(k)), n_(v.get("depth", {}).get(k))]
            for k in deps]
    return ("## 3. Q2: how far back does it reach?\n\n"
            "A report's **testable depth** is its highest testable node; its **verified depth** the highest declared "
            "node none of whose testable descendants is reversed. Above the highest branching a single strand "
            "cannot be tested, so a verified depth is a lower bound on how far the words confirm separate "
            "transmission, never a date of origin. **V** is the share of reports testable at the companion whose "
            "verified depth is the companion, against the R-anchors' share (V_R); **G** the median gap between a "
            "verified report's first-written date and its verified narrator's death year.\n\n"
            + table(["", "value"], [
                ["V", sh(e.get("V"))], ["V_R (R-anchors)", pct(e.get("V_R"))], ["V ÷ V_R", rat(e.get("V_over_V_R"))],
                ["V, companion-level branches all trusted", sh(e.get("V_trusted"))],
                ["V ÷ V_R, all trusted", rat(e.get("V_over_V_R_trusted"))], ["G", yrs(e.get("G"))],
                ["G, all trusted", yrs(e.get("G_trusted"))],
                ["reports testable / testable at the companion / verified",
                 f"{n_(e.get('reports_testable'))} / {n_(e.get('reports_testable_companion'))} / "
                 f"{n_(e.get('reports_verified'))}"],
                ["verified narrators dead before 100 AH", pct(e.get("verified_dead_before_100"))]])
            + "\n\n" + quoted(s.get("predictions", []), "Q2")
            + "\n\nReports by testable and verified depth (0 = the companion):\n\n"
            + table(["depth", "testable", "verified"], rows)
            + "\n\nThe verified node against the network's common link: "
            + ", ".join(f"{k} {n_(x)}" for k, x in e.get("verified_position", {}).items()) + ".")


def no_rate(real: dict, span: dict, anc: dict, est: dict, n_worlds: int) -> str:
    """§3.7: where the predictive check failed, say plainly that no world reproduces the corpus, and claim no rate."""
    below = [k for k, (lo, hi) in span.items() if ok(real.get(k)) and real[k] < lo]
    above = [k for k, (lo, hi) in span.items() if ok(real.get(k)) and real[k] > hi]
    R = anc.get("R", {})
    flags = ("flag_trusted", "flag_middle", "flag_distrusted", "mismatch_companion")
    low_flags = all(ok(real.get(k)) and k in R and real[k] <= R[k]["p975"] for k in flags)
    low_pass = all(ok(real.get(k)) and k in R and real[k] < R[k]["p025"] for k in ("pass_companion", "pass_below"))
    out = ("\n\n**No simulated world reproduces the corpus's summaries.** The posterior predictive check below "
           "failed, so **no rate is claimed** (§3.7), and every comparison with the worlds is scored unclear (§4).")
    side = []
    if below:
        side.append("below every one of them on " + ", ".join(f"`{k}`" for k in below))
    if above:
        side.append("above every one of them on " + ", ".join(f"`{k}`" for k in above))
    if side:
        out += f" Against the {n_(n_worlds)} main worlds, the corpus lies " + " and ".join(side) + "."
    if low_flags and low_pass:
        out += (" Its flagged and mismatch shares lie within the honest worlds' range or below it, while its pass "
                "shares lie far below the honest worlds'. No mix of borrowing (μ) and contamination (γ) in the "
                "simulator gives both at once.")
    if all(k in est for k in ("mu_t", "mu_d", "gamma")):
        out += (" The posterior runs into the edges of its priors (medians: μ_T "
                f"{est['mu_t']['0.5']:.2f} and μ_D {est['mu_d']['0.5']:.2f} on U(0, 0.6), γ {est['gamma']['0.5']:.2f} "
                "on U(0, 0.2)): the regression adjustment extrapolates past every world, the same misfit seen from "
                "the other side. Its rates are kept in `out/wording/worlds/posterior.json` and are not a result.")
    return out


def q3(s, post, fac) -> str:
    q = s.get("Q3", {})
    e = q.get("estimates", {})
    m = post.get("main", {})
    est = m.get("estimates", {})
    ppc = post.get("ppc", {})
    wrows = [[k, cred(est.get(k))] for k in ("trusted", "middle", "distrusted", "overall")]
    wrows += [["distrusted − trusted", cred(est.get("difference"))],
              ["distrusted ÷ trusted", (f"{est['ratio']['0.5']:.2f} [{est['ratio']['0.025']:.2f}, "
                                        f"{est['ratio']['0.975']:.2f}]") if est.get("ratio") else "–"]]
    prow = []
    for k, v in ppc.items():
        if isinstance(v, dict) and "inside" in v and k != "distance":
            prow.append([k, num(v["real"], 3), f"{num(v['lo'], 3)} – {num(v['hi'], 3)}", "yes" if v["inside"] else
                         "**no**"])
    if ppc.get("distance"):
        d = ppc["distance"]
        prow.append(["distance to the predictive mean", num(d["real"]), f"≤ {num(d['p95'])}",
                     "yes" if d["inside"] else "**no**"])
    failed = bool(ppc) and not ppc.get("passed")
    vrows = [[k, v.get("S", "–"), v.get("R", "–"), v.get("C", "–")]
             + ([] if failed else [cred(v.get("estimates", {}).get(c)) for c in ("overall", "trusted", "distrusted")])
             for k, v in q.get("variants", {}).items()]
    sec = q.get("secondary", {})
    crow = [[r["carrier"], n_(r["versions"]), sh(r["flagged"])] for r in sec.get("carrier", [])]
    real = post.get("real", {})
    anc = post.get("anchors", {})
    mw = worlds.read_set("main")
    span = {k: (float(mw[k].min()), float(mw[k].max())) for k in worlds.SUMMARIES if len(mw) and k in mw}
    dp = {k: 4 if k.startswith(("flag", "mismatch", "mixed")) else 3 for k in worlds.SUMMARIES}
    srow = [[k, num(real.get(k), dp[k]), f"{num(span[k][0], dp[k])} – {num(span[k][1], dp[k])}" if k in span else "–",
             num(anc.get("R", {}).get(k, {}).get("mean"), dp[k]), num(anc.get("H", {}).get(k, {}).get("mean"), dp[k])]
            for k in worlds.SUMMARIES]
    rates = ("\n\n**The mismatch rate per edge** (1 − (1 − μ)(1 − γ)), posterior median and 95% credible interval:\n\n"
             + table(["carrier class", "rate"], wrows)) if not failed else no_rate(real, span, anc, est, len(mw))
    return ("## 4. Q3: how many branches carry another branch's wording?\n\n"
            "A version **sits with another branch** at a node when its readings agree with that branch's own "
            "diagnostic readings more than its own branch's do, by at least the bench's threshold (set so that 5% of "
            "honest versions are flagged somewhere). Flagged shares mix borrowing, honest conflation, contamination "
            "and plain error, and honest versions are flagged at a rate that depends on the tree; so the headline is "
            "estimated in **simulated worlds** on the corpus's own chain trees, where the borrowing rate is known, "
            "and the real summaries are matched to them (rejection ABC with regression adjustment, 600 worlds; "
            "D169).\n\n"
            f"Worlds: drift ×{num(fac.get('drift'), 1)}, retelling ×{num(fac.get('retell'), 2)}, fixed from "
            f"chain-blind summaries (disagreement {num(fac.get('world', {}).get('disagreement'), 3)} against the "
            f"corpus's {num(fac.get('real', {}).get('disagreement'), 3)}; singletons "
            f"{num(fac.get('world', {}).get('singletons'), 3)} against "
            f"{num(fac.get('real', {}).get('singletons'), 3)}). {n_(post.get('worlds'))} main worlds, nearest "
            f"{n_(m.get('kept'))} kept.\n\n"
            "The nine summaries, on the corpus's 1,000 sampled reports and in the anchors (R: no borrowing; H: "
            "μ = 0.6 everywhere; means), with the range over the main worlds:\n\n"
            + table(["summary", "corpus", "main worlds, min – max", "R-anchors", "H-anchors"], srow)
            + rates
            + ("\n\n**Posterior predictive check** (50 worlds from the posterior; the real value must lie in the "
               f"central 98% of each summary): **{'passed' if ppc.get('passed') else 'failed'}**.\n\n"
               + table(["summary", "corpus", "predictive 1–99%", "inside"], prow) if ppc else
               "\n\nThe posterior predictive check has not been run.")
            + "\n\n" + quoted(s.get("predictions", []), "Q3")
            + ("\n\nSimulator variants (200 worlds each; a rate that holds under only one of them is not a "
               "result" + ("; with the main worlds' predictive check failed, no variant's rate is claimed either"
                           if failed else "") + "):\n\n"
               + table(["variant", "S", "R", "C"] + ([] if failed else ["overall", "trusted", "distrusted"]), vrows)
               if vrows else "\n\nSimulator variants (five, 200 worlds each, §3.7): **still running** when this "
               "version of the report was generated; they are added when done.")
            + "\n\nNamed patterns, direct flagged shares: dives − through "
            f"{pts(e.get('dive_minus_through'))} (trusted carriers {pts(e.get('dive_trusted'))}, distrusted "
            f"{pts(e.get('dive_distrusted'))}); late companions (class e) − other lines, nested share "
            f"{pts(e.get('late_minus_other'))} (trusted {pts(e.get('late_trusted'))}, distrusted "
            f"{pts(e.get('late_distrusted'))}; {n_(e.get('late_reports'))} class-e reports); mixed, distrusted − "
            f"trusted {pts(e.get('mixed_distrusted_minus_trusted'))} (not scored, D168).\n\n"
            f"Flagged share of {n_(e.get('versions_scored'))} scored versions: {sh(sec.get('overall'))}; the bench's "
            f"honest rate {pct(sec.get('bench_honest_rate'))}. By carrier class:\n\n"
            + table(["carrier", "versions", "flagged"], crow))


def q4(s) -> str:
    q = s.get("Q4", {})
    e = q.get("estimates", {})
    cm = e.get("class_means", {})
    cal = q.get("calibration", [])
    rows = [[r["level"] or "undescribed", n_(r["narrators"]), num(r["rate"], 3)] for r in cal]
    return ("## 5. Q4: do the critics' ratings track measured fidelity?\n\n"
            "A narrator's **opportunities** are the places where a change he made would show (two or more versions "
            "below him in different books, and a sibling line to compare). His count is the meaning-weighted sum of "
            "the changes whose entry span starts with him; a Poisson model controls for generation, descendants and "
            "book transmission, and an empirical-Bayes step shrinks small samples. Agreement shows the critics' "
            "method was systematic; it is not independent proof, since they rated men partly by comparing these "
            "versions.\n\n"
            + table(["", "value"], [
                ["Spearman ρ, Taqrīb level against shrunken rate", rat(e.get("rho"), 3)],
                ["mean rate: trusted / middle / distrusted",
                 f"{num(cm.get('trusted'), 3)} / {num(cm.get('middle'), 3)} / {num(cm.get('distrusted'), 3)}"],
                ["precision terms, rate ratio", rat(e.get("precision_rate_ratio"))],
                ["honesty terms, flagged share minus the rest", pts(e.get("honesty_minus_rest"))],
                ["narrators in the model / ranked / ranked and rated",
                 f"{n_(e.get('narrators_model'))} / {n_(e.get('narrators_ranked'))} / "
                 f"{n_(e.get('narrators_ranked_rated'))}"]])
            + "\n\n" + quoted(s.get("predictions", []), "Q4")
            + "\n\nCalibration (mean shrunken rate by Taqrīb level, ranked narrators):\n\n"
            + table(["level", "narrators", "mean rate"], rows))


def q5(s) -> str:
    q = s.get("Q5", {})
    e = q.get("estimates", {})
    sec = q.get("secondary", {})
    core = sec.get("core", {})
    idr = q.get("idraj", {})
    crow = [[k, n_(v["entries"]), num(v["weighted"], 1)] for k, v in sorted(sec.get("class", {}).items())]
    return ("## 6. Q5: where does meaning-changing material enter?\n\n"
            "Each reading shared by some versions and absent from others is placed where it entered: the lowest "
            "node above all its carriers, accepted when at least 75% of the versions below that node carry it and "
            "some outside it do not. The words cannot tell which man on a single strand made a change, so an entry "
            "is a span (D166).\n\n"
            + table(["", "value"], [
                ["additions per opportunity, at common links ÷ below them", rat(e.get("cl_ratio"))],
                ["the same in law ÷ in the rest", rat(e.get("law_over_rest"))],
                ["in law / in the rest", f"{rat(e.get('cl_ratio_law'))} / {rat(e.get('cl_ratio_rest'))}"],
                ["distrusted ÷ trusted narrators (observed ÷ expected in the Q4 model)",
                 rat(e.get("distrusted_ratio"))],
                ["opportunities at / below common links", f"{n_(e.get('opps_at'))} / {n_(e.get('opps_below'))}"],
                ["entries placed / additions", f"{n_(e.get('entries'))} / {n_(e.get('additions'))}"],
                ["meaning weight entering below the verified node (accretion)", pct(core.get("accretion_share"))],
                ["additions flagged idrāj", f"{n_(idr.get('idraj'))} of {n_(idr.get('additions'))}"]])
            + "\n\n" + quoted(s.get("predictions", []), "Q5")
            + "\n\nEntries by class:\n\n" + table(["class", "entries", "meaning-weighted"], crow))


def q6(s) -> str:
    q = s.get("Q6", {})
    e = q.get("estimates", {})
    ln = q.get("lines", {})
    lists = q.get("lists", [])
    lrows = [[x["list"], x["entry"], x["group_id"], x["companions"], x["independent_lines"], x["testable_nodes"],
              x["passed"]] for x in lists]
    return ("## 7. Q6: are different companions' versions independent?\n\n"
            "Line B is **nested** in line A when B's versions sit with one of A's companion-level branches (or with "
            "A where A is one line) by at least the bench's threshold (set so that 10% of independent formulations "
            "on the bench are called nested). Pairs are resampled as companion pairs.\n\n"
            + table(["", "nested share"], [
                ["all pairs", sh(e.get("nested_all"))], ["B trusted", sh(e.get("nested_trusted"))],
                ["B distrusted", sh(e.get("nested_distrusted"))],
                ["distrusted − trusted", pts(e.get("distrusted_minus_trusted"))]])
            + f"\n\n{n_(e.get('pairs'))} directed pairs in {n_(e.get('pair_units'))} companion pairs. Of "
            f"{n_(ln.get('clusters'))} sayings with two or more companions, {pct(ln.get('share_one_line'))} come "
            f"down to one independent line and {pct(ln.get('share_all_independent'))} have every companion "
            "independent.\n\n" + quoted(s.get("predictions", []), "Q6")
            + ("\n\nThe classical lists' hadith matched to a group (`lists/confirmed.csv`):\n\n"
               + table(["list", "entry", "group", "companions", "independent lines", "testable nodes", "passed"],
                       lrows) if lrows else ""))


def gold(s) -> str:
    rows = []
    for g in s.get("gold", []):
        if g["case"] == "319":
            detail = (f"Yaḥyā's node {g.get('yahya_node')}: p = {num(g.get('yahya_p'), 3)}; testable narrator "
                      f"{g.get('testable_narrator')}; verified depth {g.get('verified_depth')}")
        else:
            ent = [x for x in g.get("entries", []) if x["placed"] == "entry"]
            detail = "; ".join(f"{x['node']} (strand {x['strand']})" for x in ent[:3]) or \
                f"{g.get('found', 0)} readings found, none placed"
        rows.append([g["case"], g.get("expectation", ""), "met" if g.get("met") else "not met", detail])
    return ("## 8. Gold expectations (§8 of the plan)\n\n" + table(["case", "expectation", "", "found"], rows)
            if rows else "")


def instrument(notes) -> str:
    if not notes:
        return ""
    bt = notes.get("by_type", {})
    rows = [[k, n_(v["testable"]), pct(v["agreement"]), pct(v["swapped"])] for k, v in sorted(bt.items())]
    lo = notes.get("left_out", {})
    ci = notes.get("agreement_ci") or [None, None]
    return ("## 9. The instrument against the compilers' own notes\n\n"
            "The compilers often say how one line differs from another («زاد», «غير أنه قال», «لم يذكر»). For each "
            "such note with quoted words, the versions from other books on the line the note describes should hold "
            "the words (for an addition or a reading; the other line for an omission) at least half the time and "
            "more often than the other line. Pass: agreement on 70% of testable notes, 30 points above the "
            "agreement with the lines swapped (§7).\n\n"
            f"Of {n_(notes.get('notes'))} notes, {n_(notes.get('testable'))} are testable. Agreement "
            f"**{pct(notes.get('agreement'))}** [{pct(ci[0])}, {pct(ci[1])}], swapped "
            f"{pct(notes.get('swapped'))}: **the check {'passes' if notes.get('passed') else 'fails'}** (D170).\n\n"
            + table(["type", "testable", "agreement", "swapped"], rows)
            + "\n\nLeft out: " + "; ".join(f"{k} {n_(v)}" for k, v in lo.items()) + ".")


def robustness(rob, preds) -> str:
    if not rob:
        return ""
    names = [k for k in rob if k != "primary"]
    prim = rob.get("primary", {})
    keys = [k for k in prim if not k.startswith("_")]
    rows = []
    for k in keys:
        changed = [f"{n}: {rob[n].get(k)}" for n in names if rob[n].get(k) not in (None, prim[k])]
        rows.append([k.replace("|", " · ").replace(" · ·", " ·"), prim[k], "; ".join(changed) or "same"])
    hl = [[n, pct(rob[n]["_headline"].get("pass_below")), pct(rob[n]["_headline"].get("pass_companion")),
           pct(rob[n]["_headline"].get("V")), num(rob[n]["_headline"].get("G"), 0),
           pct(rob[n]["_headline"].get("flagged")), num(rob[n]["_headline"].get("rho"), 3),
           num(rob[n]["_headline"].get("cl_ratio")), pct(rob[n]["_headline"].get("nested"))]
          for n in rob if "_headline" in rob[n]]
    return ("## 10. Robustness (§9)\n\nEvery primary score under every variant; a score that changes is named "
            "beside it.\n\n" + table(["prediction", "primary", "changes under"], rows)
            + "\n\nHeadline numbers under each run:\n\n"
            + table(["run", "pass below", "pass companion", "V", "G", "flagged", "ρ", "CL ratio", "nested"], hl))


def results(preds) -> str:
    return ("## 11. All the scores in one table\n\n"
            "*met*, *not met*, *unclear*, *too few*, *not measured* (D168), or *none* (no prediction). S-J and S-C "
            "are the two readings of S below the common link.\n\n"
            + table(["question", "part", "S", "R", "C"], score_grid(preds))
            + "\n\n" + table(["account", "met", "not met", "unclear", "too few", "not measured"], tally(preds)))


def plain(s, post, ex) -> str:
    """Written after the real run (step 5): the findings in ordinary words, and report 319 step by step."""
    if not s:
        return ""
    e1, e2 = s.get("Q1", {}).get("estimates", {}), s.get("Q2", {}).get("estimates", {})
    e4, e5 = s.get("Q4", {}).get("estimates", {}), s.get("Q5", {}).get("estimates", {})
    e6 = s.get("Q6", {}).get("estimates", {})
    sec3 = s.get("Q3", {}).get("secondary", {})
    car = {r["carrier"]: r["flagged"] for r in sec3.get("carrier", [])}
    anc = post.get("anchors", {})
    R, H = anc.get("R", {}), anc.get("H", {})
    ppc = post.get("ppc", {})
    est = post.get("main", {}).get("estimates", {})
    tal = {r[0]: r for r in tally(s.get("predictions", []))}
    cm = e4.get("class_means", {})

    def am(a, k):
        return pct(a.get(k, {}).get("mean"), 0)

    parts = ["## 12. In plain words"]
    parts.append(
        "**The idea.** When a teacher passes a saying to several students and each passes on what he heard, the "
        "small differences between the written versions (a word added, a word dropped, another word in its place) "
        "should follow the chains: versions that came down through the same student should resemble each other "
        "more than versions that came down through his fellow students. If chains and texts had little to do with "
        "each other (chains attached later, or wording passed freely from one line to another), they would not. "
        "That is the whole test. It was run at every narrator with two or more student lines, and "
        f"{n_(e1.get('testable_nodes'))} times there was enough material for an answer.")
    if ppc:
        fit = ("The simulated worlds reproduce the corpus's summaries (the predictive check passed), so the "
               "comparisons with them below are scored." if ppc.get("passed") else
               "The simulated worlds do not reproduce the corpus's summaries (the predictive check failed), "
               "so every claim that leans on them is left unclear, and the comparisons with them below are "
               "descriptions only.")
    else:
        fit = "The predictive check of the simulated worlds has not been run."
    q3w = ""
    if ppc and not ppc.get("passed"):
        q3w = (" How often a link carries another line's wording cannot be estimated: no simulated world reproduces "
               "the corpus, whose flagged shares are as low as with honest transmission while its pass shares are "
               "well below it, so no rate is given.")
    elif est and ppc:
        q3w = (f" Matched to simulated worlds on the same trees, the rate at which a link carries another line's "
               f"wording is {cred(est.get('overall'))} overall: {cred(est.get('trusted'))} where the carrier is "
               f"trusted and {cred(est.get('distrusted'))} where he is distrusted.")
    bul = [
        f"*The words follow the chains often, though not everywhere.* At the companion the versions sort by "
        f"student line at {pct(e1.get('pass_companion', {}).get('point'), 0)} of the testable points, and below "
        f"the common link at {pct(e1.get('pass_below', {}).get('point'), 0)}; with no link between wording and "
        f"chains about 5% would. In simulated corpora built on the corpus's own chain trees, honest transmission "
        f"gives {am(R, 'pass_companion')} and {am(R, 'pass_below')}, and heavy borrowing {am(H, 'pass_companion')} "
        f"and {am(H, 'pass_below')}. The corpus sits between the two. " + fit,
        f"*Where it can be tested, the words confirm separate transmission back to the companion in "
        f"{pct(e2.get('V', {}).get('point'), 0)} of reports* ({n_(e2.get('reports_testable_companion'))} reports). "
        "That is a floor, not a ceiling: above the highest branching a chain is a single strand, and nothing can be "
        "tested there. The median gap between the narrator the words reach and the first book to write the report "
        f"down is {yrs(e2.get('G'))}.",
        f"*Some versions carry another line's wording.* {pct(sec3.get('overall', {}).get('point'))} of versions "
        f"sit with another branch at the bench's threshold, against {pct(sec3.get('bench_honest_rate'))} for "
        f"honest versions on the bench; more where the narrator below the companion is distrusted "
        f"({pct(car.get('distrusted', {}).get('point'))}) than where he is trusted "
        f"({pct(car.get('trusted', {}).get('point'))})." + q3w,
        "*The critics' ratings do not line up with how often a narrator's line changes the text.* Narrators the "
        "critics rated weakest change it no more often than the most trusted (Spearman ρ "
        f"{num(e4.get('rho', {}).get('point'), 2)}; changes observed against expected, after generation, "
        f"descendants and book transmission: {num(cm.get('trusted'), 2)} for trusted narrators, "
        f"{num(cm.get('middle'), 2)} middle, {num(cm.get('distrusted'), 2)} distrusted). The critics rated men "
        "partly by comparing these versions, so this checks how systematic their method was; it is not an "
        "independent test of it.",
        "*Additions that change the meaning enter less often at common links than below them* (ratio "
        f"{rat(e5.get('cl_ratio'))}), no differently in legal texts ({rat(e5.get('law_over_rest'))}), and less "
        f"often than expected where a distrusted narrator is on the span ({rat(e5.get('distrusted_ratio'))}).",
        "*Different companions' versions are mostly independent.* In "
        f"{pct(e6.get('nested_all', {}).get('point'), 0)} of companion pairs one line's wording sits inside "
        f"another's; a little more often when the second line's narrator is distrusted "
        f"({pct(e6.get('nested_distrusted', {}).get('point'), 0)} against "
        f"{pct(e6.get('nested_trusted', {}).get('point'), 0)} trusted)."]
    parts.append("**What was found.**\n\n" + "\n".join(f"- {b}" for b in bul))
    if tal:
        parts.append(
            "**Against the three accounts.** Of the scored predictions, the skeptic's account (S) has "
            f"{tal['S'][1]} met and {tal['S'][2]} not met; real transmission (R) {tal['R'][1]} and {tal['R'][2]}; "
            f"the classical critics' (C) {tal['C'][1]} and {tal['C'][2]}. The rest are unclear (§11). "
            + PLAIN_READING)
    if ex:
        parts.append(example(ex))
    return "\n\n".join(parts)


PLAIN_READING = (  # written after the worlds' predictive check failed (step 5)
    "No account fits as it was stated. The words follow the chains far more often than chance would allow, so "
    "chains and wording are not unrelated. How far they fall short of honest transmission cannot be measured: no "
    "simulated world reproduces the corpus, whose versions sort by line less well than in the honest worlds but sit "
    "with another line no more often than in them. Something in the corpus blurs the lines without pulling a version "
    "toward any particular other line. Wording that drew together across all lines over time would do it; so would "
    "a test that sees less in real texts than in simulated ones. This run cannot tell which. Of the predictions "
    "scored directly, real transmission's are met on the companions' independence and on the late companions, the "
    "skeptic's on the dives, and the classical critics' on none: a weak narrator's line changes the text no more "
    "often than a trusted one's, and the higher flagged share under distrusted carriers is matched in the honest "
    "worlds, where it comes from the shape of the trees alone.")

NAMES = {  # the narrators of report 319 named in the text (transliterations as in translations/narrator.parquet)
    5913: "ʿUmar", 5719: "ʿAlqama b. Waqqāṣ", 6796: "Muḥammad b. Ibrāhīm al-Taymī", 8272: "Yaḥyā b. Saʿīd al-Anṣārī",
    8488: "Yazīd b. Hārūn", 4457: "al-Awzāʿī", 2491: "Ḥammād b. Zayd", 3436: "Sufyān al-Thawrī",
    3443: "Sufyān b. ʿUyayna", 5280: "ʿAbd al-Wahhāb al-Thaqafī"}


def example(ex: dict) -> str:
    """Report 319 step by step (out/wording/example.json)."""
    nd = {x["narrator"]: x for x in ex.get("nodes", [])}
    al, mi, ya, yz = nd.get(5719, {}), nd.get(6796, {}), nd.get(8272, {}), nd.get(8488, {})
    rd = (ex.get("line_readings", {}) or {}).get("يزيد بن هارون الواسطي", [])
    hu = ex.get("humaydi", {})
    rows = [[x["depth"], NAMES.get(x["narrator"], x["name"]), x["n"], x["branches"],
             n_(x["arrangements"]) if x["arrangements"] < 1e9 else "> 10⁹",
             num(x["p"], 3) if x["testable"] else "untestable",
             num(x["T"], 3) if x["T"] is not None else "–",
             num(x["null_mean"], 3) if x["null_mean"] is not None else "–",
             "passes" if x["passed"] else ""] for x in ex.get("nodes", [])]
    txt = (
        "**One saying, step by step: report 319.** ʿUmar's «إنما الأعمال بالنيات» is the classic case of a famous "
        "saying on a single strand: ʿUmar, ʿAlqama b. Waqqāṣ, Muḥammad b. Ibrāhīm al-Taymī, Yaḥyā b. Saʿīd "
        f"al-Anṣārī, and then a fan of students from Yaḥyā on. Here it has {ex['versions']} versions as ʿUmar's, "
        f"in {ex['compilers']} compilers' books.\n\n"
        f"Above Yaḥyā there is almost nothing to test. ʿAlqama has {al.get('branches')} student lines, too few "
        f"ways of arranging them for any answer ({al.get('arrangements')}). Muḥammad b. Ibrāhīm has "
        f"{mi.get('branches')}, but {mi.get('by_student', {}).get('8272')} of his {mi.get('through')} versions "
        "come through Yaḥyā (one of the others names a Yaḥyā b. Saʿīd resolved as al-Qaṭṭān, born the year after "
        f"Muḥammad b. Ibrāhīm died), so the test can say little (p = {num(mi.get('p'), 3)}).\n\n"
        f"At Yaḥyā there is plenty: {ya.get('n')} versions on {ya.get('branches')} student lines. The plan "
        "expected his node to pass, that is, his students' versions to be nearer their own line's than other "
        "lines'. It does not. A version's nearest version from another book is on its own student line "
        f"{pct(ya.get('T'))} of the time, against {pct(ya.get('null_mean'))} with the lines shuffled "
        f"(p = {num(ya.get('p'), 3)}). The saying is short, and its few variable places («بالنية» or «بالنيات», "
        "«لدنيا» or «إلى دنيا», «إلى» repeated before «رسوله» or not, «ينكحها» or «يتزوجها») recur across many "
        "of Yaḥyā's students' lines instead of marking one line each.")
    if yz and rd:
        txt += (
            f" One line below him does keep its own wording: Yazīd b. Hārūn's students repeat the preposition "
            f"(«وإلى رسوله») in {pct(rd[0]['share_in'], 0)} of their versions against {pct(rd[0]['share_out'], 0)} "
            f"in the rest, and his node passes (p = {num(yz.get('p'), 3)}), though not after the correction for "
            "testing many nodes.")
    txt += (
        "\n\nSo for this saying the words neither confirm nor contradict that Yaḥyā's students received it "
        "separately from him. The words that vary are shared across his students. That is what one would see if "
        "transmitters and compilers knew the saying from more than one line, or if a famous text drifted towards "
        "its best-known form; the wording alone cannot tell which. The plan's expectation for 319 (§8) is not met.")
    if hu:
        txt += (
            "\n\nThe first hadith of al-Bukhārī's Ṣaḥīḥ comes from al-Ḥumaydī from Sufyān b. ʿUyayna from Yaḥyā. "
            f"3a found it to be a copy of al-Ḥumaydī's own Musnad (record {hu['no_inbook']} in the source; no. 28 in the "
            "printed editions of al-Aʿẓamī and Ḥusayn Asad): the same text, except "
            "that al-Bukhārī's lacks the first of the two emigration clauses («فمن كانت هجرته إلى الله ورسوله فهجرته "
            "إلى الله ورسوله»). A copy is not counted as new evidence (D148), so al-Bukhārī's omission does not enter "
            "the test as a variant of its own.")
    return (txt + "\n\nThe nodes of report 319 (T is the share of versions whose nearest version from another "
            "book is on their own branch; the null mean is the same share with the branches shuffled within "
            "books):\n\n" + table(["depth", "narrator", "versions", "branches", "arrangements", "p", "T",
                                    "null mean", ""], rows))


def cannot(post: dict | None = None) -> str:
    failed = bool((post or {}).get("ppc")) and not post["ppc"].get("passed")
    return ("## 13. What this cannot show\n\n"
            "Agreement between wording and chains shows that versions descend along the branches their chains "
            "claim; it cannot show who first said the words. Above the highest branching a single strand is "
            "untestable by construction, so a verified depth is a lower bound on how far the words confirm separate "
            "transmission, never an upper bound on how old the words are. The ratings were made by critics who "
            "compared these versions, so Q4 measures whether their method was systematic. The worlds estimate is "
            "only as good as the simulator; the predictive check and the variants are the guard"
            + (", and here the check failed, so the worlds give no rate (§4)" if failed else "") + ". Mismatch is a "
            "neutral name: borrowing, an honest narrator conflating two teachers and plain error all produce it, "
            "and the wording alone cannot tell them apart.")


def depth_words(ds: dict, r: dict | None) -> str:
    """The depth table in words: how the honest worlds fall, and how far below them the corpus runs."""
    ks = [k for k in sorted(ds) if r and ok(r.get("depth_" + k))]
    if not ks:
        return ""
    gap = [r["depth_" + k] - ds[k]["pass"] for k in ks]
    lo, hi = ks[0], ks[-1]
    return ("\n\nThe honest worlds fall too, from " + pct(r["depth_" + lo], 0) + " at the companion to "
            + pct(r["depth_" + hi], 0) + " at depth 5 and below, so most of the fall comes from the trees and the "
            "test, not from the history. " + ("The corpus runs below them at every depth, by "
                                              if min(gap) > 0 else "The corpus runs below them at some depths, by ")
            + f"{100 * min(gap):.0f} to {100 * max(gap):.0f} points.")


def post_hoc(s, notes) -> str:
    """Worked out after the results were seen (D173): `analysis --post-hoc` -> posthoc.json."""
    ph = _read(OUT / "posthoc.json")
    if not ph:
        return ""
    out = ["## 14. Post hoc\n\n*Worked out after the results were seen (D173). Nothing in this section changes a "
           "score.*"]
    ds, dw = ph.get("depth_sample", {}), ph.get("depth_worlds", [])
    if ds:
        sets = {w["set"]: w for w in dw}
        cols = [("posthoc_r", "honest worlds"), ("ppc", "posterior worlds")]
        cols = [(k, lab) for k, lab in cols if k in sets]
        rows = [[k if k != "5" else "5+", n_(v["nodes"]), pct(v["pass"])]
                + [pct(sets[c]["depth_" + k]) for c, _ in cols] for k, v in sorted(ds.items())]
        note = ", ".join(f"{sets[c]['worlds']} {lab}" for c, lab in cols)
        out.append("**Pass share by depth.** The share of testable nodes that pass falls from the companion down "
                   "(§2), and it fell on the bench too, where the history is known. The worlds now also record it "
                   "by depth, so the corpus's 1,000 sampled reports can be set beside worlds built on the same "
                   "trees: the honest worlds (no borrowing, no contamination; added post hoc) and the predictive "
                   "check's worlds drawn from the posterior, which fail that check (§4)" + (f" ({note})" if note else "")
                   + ".\n\n"
                   + table(["depth", "nodes (sample)", "corpus"] + [lab for _, lab in cols], rows)
                   + depth_words(ds, sets.get("posthoc_r")))
    gc = {g["case"]: g for g in ph.get("gold_counts", [])}
    ge = {g["case"]: g for g in s.get("gold", [])}
    if gc:
        tb, asb, ta = gc.get("turbatuha", {}), gc.get("asbighu", {}), gc.get("tashahhud", {})
        e_tb = next((e for e in ge.get("turbatuha", {}).get("entries", [])), None)
        out.append(
            "**Why the gold cases fall short** (§8). Counting the words plainly, version by version: "
            f"«وجعلت تربتها لنا طهورا» is in {tb.get('with')} of the {tb.get('versions')} report versions, and every "
            f"one of them comes through Abū Mālik al-Ashjaʿī; but only {tb.get('line_with')} of the "
            f"{tb.get('line')} versions on his line hold it"
            + (f", so the instrument finds it at his node and does not place it there (an entry needs 75% of the "
               f"versions below a node; counted on the aligned readings, as the instrument counts, it is "
               f"{pct(e_tb['purity'], 0)})" if e_tb else "")
            + ". The place is right; the share is not. "
            f"The end of Ibn Masʿūd's tashahhud is in {ta.get('with')} of his {ta.get('companion')} versions, "
            f"{ta.get('line_with')} of them through Zuhayr b. Muʿāwiya ({ta.get('line_with')} of the {ta.get('line')} "
            f"versions on Zuhayr's line; {ta.get('off_line_with')} elsewhere), but the alignment breaks the phrase "
            "into several shorter readings («قضيت», «أو قضيت», «فإذا قضيت هذا أو»), none holding it whole, so the "
            "lookup finds nothing to place. "
            f"«أسبغوا الوضوء» is in {asb.get('companion_with')} of Abū Hurayra's {asb.get('companion')} versions; "
            "the case is about who speaks the words (Abū Hurayra, or the Prophet in his quotation), and the "
            "instrument sees words, not speakers. "
            "In 319 the expected pass at Yaḥyā is absent (§12). These are descriptions, not scores.")
    n = ph.get("notes")
    if n:
        bt = n.get("by_type", {})
        out.append("**The instrument check's notes.** In "
                   f"{pct(n['neither'])} of the {n_(n['testable'])} testable notes the quoted words are held by "
                   f"fewer than half the versions on both lines, and in {pct(n['both'])} by half or more on both; "
                   "neither can agree or disagree. The quoted stretches are long (median "
                   f"{num(n['median_words'], 0)} words, up to {n_(n['max_words'])}). Where the words are held on "
                   f"exactly one line ({n_(n['decisive'])} notes), it is the line the compiler named in "
                   f"**{pct(n['decisive_agree'])}** ("
                   + ", ".join(f"{k} {pct(v['agree_share'])} of {n_(v['decisive'])}" for k, v in sorted(bt.items()))
                   + "). The failure in §9 is mostly in what the check can find; the pre-registered result stands.")
    return "\n\n".join(out)


def main() -> None:
    from itibar.wording import figures
    if (OUT / "scores.json").exists():
        figures.main()
    text = build()
    (paths.REPORTS_DIR / "wording.md").write_text(text, encoding="utf-8")
    print(paths.REPORTS_DIR / "wording.md")


if __name__ == "__main__":
    main()
