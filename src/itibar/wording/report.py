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
    run = _read(OUT / "run.json")
    rob = _read(OUT / "robustness.json")
    notes = _read(OUT / "notes.json")
    post = _read(worlds.DIR / "posterior.json")
    fac = _read(worlds.DIR / "factors.json")
    from itibar import bench
    gate = _read(bench.WORDING_DIR / "gate.json")
    preds = s.get("predictions", [])
    parts = [header(), material(s, run, gate), q1(s), q2(s), q3(s, post, fac), q4(s), q5(s), q6(s), gold(s),
             instrument(notes), robustness(rob, preds), results(preds), plain(s, post, notes), cannot(),
             post_hoc(s, notes)]
    return "\n\n".join(p for p in parts if p) + "\n"


def header() -> str:
    return ("# What the words say about the chains (3b)\n\n"
            "*Generated by `make wording-report` (`itibar.wording.report`) from `out/wording/` (`make wording`, "
            "`make wording-worlds`, `make wording-notes`) and `bench/wording/gate.json`. The predictions and the "
            "analysis plan are in [wording_predictions.md](wording_predictions.md), committed (f5628a1) before any "
            "code that sets wording against chains had run on the corpus, and not edited since. The instrument was "
            "fixed on the bench (`make wording-bench`) before the one real run. Every departure from the plan is in "
            "DECISIONS (D158–D171), and anything worked out after the results were seen is marked post hoc.*\n\n"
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
    vrows = [[k, v.get("S", "–"), v.get("R", "–"), v.get("C", "–"), cred(v.get("estimates", {}).get("overall")),
              cred(v.get("estimates", {}).get("trusted")), cred(v.get("estimates", {}).get("distrusted"))]
             for k, v in q.get("variants", {}).items()]
    sec = q.get("secondary", {})
    crow = [[r["carrier"], n_(r["versions"]), sh(r["flagged"])] for r in sec.get("carrier", [])]
    real = post.get("real", {})
    anc = post.get("anchors", {})
    srow = [[k, num(real.get(k), 3), num(anc.get("R", {}).get(k, {}).get("mean"), 3),
             num(anc.get("H", {}).get(k, {}).get("mean"), 3)] for k in worlds.SUMMARIES]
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
            "μ = 0.6 everywhere):\n\n" + table(["summary", "corpus", "R-anchors", "H-anchors"], srow)
            + "\n\n**The mismatch rate per edge** (1 − (1 − μ)(1 − γ)), posterior median and 95% credible interval:\n\n"
            + table(["carrier class", "rate"], wrows)
            + ("\n\n**Posterior predictive check** (50 worlds from the posterior; the real value must lie in the "
               f"central 98% of each summary): **{'passed' if ppc.get('passed') else 'failed'}**.\n\n"
               + table(["summary", "corpus", "predictive 1–99%", "inside"], prow) if ppc else
               "\n\nThe posterior predictive check has not been run.")
            + "\n\n" + quoted(s.get("predictions", []), "Q3")
            + ("\n\nSimulator variants (200 worlds each; a rate that holds under only one of them is not a "
               "result):\n\n" + table(["variant", "S", "R", "C", "overall", "trusted", "distrusted"], vrows)
               if vrows else "")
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


def plain(s, post, notes) -> str:
    """Written after the real run; see PLAIN (filled in step 5)."""
    return PLAIN.format(**plain_numbers(s, post, notes)) if PLAIN else ""


def plain_numbers(s, post, notes) -> dict:
    e1 = s.get("Q1", {}).get("estimates", {})
    e2 = s.get("Q2", {}).get("estimates", {})
    g319 = next((g for g in s.get("gold", []) if g["case"] == "319"), {})
    return {"testable": n_(e1.get("testable_nodes")), "pass_below": pct(e1.get("pass_below", {}).get("point")),
            "pass_companion": pct(e1.get("pass_companion", {}).get("point")),
            "V": pct(e2.get("V", {}).get("point")), "yahya_p": num(g319.get("yahya_p"), 3)}


PLAIN = ""


def cannot() -> str:
    return ("## 13. What this cannot show\n\n"
            "Agreement between wording and chains shows that versions descend along the branches their chains "
            "claim; it cannot show who first said the words. Above the highest branching a single strand is "
            "untestable by construction, so a verified depth is a lower bound on how far the words confirm separate "
            "transmission, never an upper bound on how old the words are. The ratings were made by critics who "
            "compared these versions, so Q4 measures whether their method was systematic. The worlds estimate is "
            "only as good as the simulator; the predictive check and the variants are the guard. Mismatch is a "
            "neutral name: borrowing, an honest narrator conflating two teachers and plain error all produce it, "
            "and the wording alone cannot tell them apart.")


def post_hoc(s, notes) -> str:
    return ""


def main() -> None:
    text = build()
    (paths.REPORTS_DIR / "wording.md").write_text(text, encoding="utf-8")
    print(paths.REPORTS_DIR / "wording.md")


if __name__ == "__main__":
    main()
