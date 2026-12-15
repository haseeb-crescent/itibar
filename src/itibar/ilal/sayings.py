"""Post hoc unit comparison. Read the registered tables, never overwrite them."""
import json

from itibar import data, paths
from itibar.ilal import replication, tests

REGISTERED = paths.REPORTS_DIR / "ilal/tests"
RESULTS = paths.OUT_DIR / "ilal/tests/sayings"
TITLE = "## Saying-level comparison (post hoc)"


def metrics(r):
    for variant in ("base", "full"):
        x = r["T1"][variant]
        yield f"T1 {variant}, no common link", x["no_common_link"]
        for name, est in x["shares"].items():
            yield f"T1 {variant}, {name}", est
        for name in ("exact_or_partial", "below_among_near"):
            yield f"T1 {variant}, {name}", x[name]
        for work, counts in x["by_work"].items():
            yield f"T1 {variant}, {work} exact / partial", (
                f"{counts.get('exact', 0):.1%} / {counts.get('partial', 0):.1%} (n={counts['n']})")
    for name in r["T2"]["picks"]:
        yield "T2 " + name, r["T2"]["picks"][name]
    yield "T2 special student difference", r["T2"]["scored"]["by_special"]
    yield "T2 cross-validation accuracy", r["T2"]["model"]["cv_accuracy"]
    yield "T2 residual", r["T2"]["residual"]
    for name, x in r["T2"]["variants"].items():
        yield f"T2 {name} special student difference", x.get("by_special")
    for name, x in r["T2"]["model"]["coef"].items():
        yield f"T2 coefficient, {name}", f"{x:.4f}"
    t = r["T3"]
    for k in ("n", "shift_against", "placebo_against", "excess", "beyond_placebo", "agree_majority"):
        yield "T3 " + k, t["headline"][k]
    yield "T3 firm minus leaning", t["gradient_firm_minus_leaning"]
    for chapter in ("calibration", "by_defect", "variants", "chapter_law", "chapter_law_narrow"):
        for scope, x in t[chapter].items():
            for k in ("excess", "beyond_placebo"):
                yield f"T3 {chapter} / {scope}, {k}", x.get(k)
    t = r["T4"]
    yield "T4 phrases found", f"{t['found']}/{t['n_phrases']}"
    yield "T4 verdicts found", f"{t['verdicts_found']}/{t['verdicts']}"
    for k in ("a", "b", "c"):
        for field in ("hit", "placebo", "above_placebo"):
            yield f"T4({k}) {field}", t[k].get(field)
    yield "T4(d) hit", t.get("d", {}).get("hit")
    yield "T4 pass bar", t.get("pass_bar")
    for pair, x in [("all", r["T5"]["b"]), *r["T5"]["b"]["by_pair"].items()]:
        yield f"T5(b) {pair}", f"{x['agreement']:.1%} (n={x['n']})"
    for k in ("n", "excess", "beyond_placebo", "agree_majority"):
        yield f"T5(c) {k}", r["T5"]["c"]["stats"].get(k)


def cell(x):
    if isinstance(x, dict):
        if x.get("point") is None:
            return "–"
        return f"{x['point']:.1%} [{x['lo']:.1%}, {x['hi']:.1%}] (n={x['n']})"
    return f"{x:.1%}" if isinstance(x, float) else str(x) if x is not None else "–"


def predictions(r):
    for x in [r["T1"], r["T2"]["scored"], r["T3"], r["T4"], r["T5"].get("c", {})]:
        for p in x.get("predictions", []):
            yield (p["test"], p["account"]), p["score"]


def sibling_pivots(con):
    """Count each held-out T1 observation once, however many sibling chains match."""
    return con.sql(f"""
        WITH elsewhere AS (
            SELECT t.case_id, t.pivot, t.cluster_id, u.group_id
            FROM '{RESULTS}/held_out/t1_final.parquet' t
            JOIN '{paths.OUT_DIR}/network_units/units.parquet' u USING (cluster_id)
            WHERE u.unit='C' AND t.cls_base='elsewhere'
        ), checked AS (
            SELECT e.case_id, EXISTS (
                SELECT 1 FROM '{paths.OUT_DIR}/network_units/chains.parquet' s
                JOIN sanad_rawis r USING (sanad_id)
                WHERE s.unit='C' AND s.group_id=e.group_id
                  AND s.cluster_id<>e.cluster_id AND r.rawi_id=e.pivot
            ) AS found FROM elsewhere e
        )
        SELECT countif(found), count(*), count(DISTINCT case_id) FILTER (WHERE found),
               count(DISTINCT case_id) FROM checked
    """).fetchall()[0]


def comparison():
    hits, total, cases, n_cases = sibling_pivots(data.views())
    lines = [TITLE, "",
        "The registered columns below come from the committed tables. T1 originally used a companion bundle "
        "where possible. Here every placed case uses the linked version’s C unit, with k = 2 oral links and "
        "partial links from PR 27. T2 counts distinct sayings for each pivot, student and teacher. "
        "The carrier labels and sample are unchanged. T3 attaches chapter flags by saying. The source "
        "assigns topic leaves only to themes, so each saying inherits its parent’s leaves. "
        "T4 searches only that cluster’s versions and reading sites. T5(b) pairs the same saying and pivot. "
        "Unplaced cases remain in the registered analysis and are counted separately. "
        "The reproduction note above also applies to this comparison.", "",
        "The cells give percentages with 95% intervals where available. Differences are in percentage points. "
        "The original split keys, label sets, margins and sample floors stand.", "",
        "In held-out T1 (final labels, base), exact barely moves (7.8% → 8.3%). Partial falls "
        "(74.5% → 53.3%) and elsewhere rises (4.1% → 17.1%). A saying’s smaller bundle has fewer "
        "partial links, and the critic’s other version can fall in another saying of the same theme. "
        f"The pivot occurs on a chain of such a saying in {hits} of {total} elsewhere disputes "
        f"({cases} of {n_cases} distinct cases). The T1 conclusions hold at both levels.", ""]
    for half in ("held_out", "development"):
        old = json.loads((REGISTERED / f"{half}.json").read_text())["sets"]
        new = json.loads((RESULTS / half / "results.json").read_text())["sets"]
        lines += [f"### {half.replace('_', ' ').title()}", "",
                  "| Labels | Placed cases | Theme only |", "|---|---:|---:|"]
        for ls, r in new.items():
            lines.append(f"| {ls} | {r['placed']} | {r['theme_only']} |")
        lines += ["", "| Prediction | Registered | Saying | Conclusion |", "|---|---|---|---|"]
        for (test, account), before in predictions(old["final"]):
            after = dict(predictions(new["final"])).get((test, account), "–")
            note = "The conclusion holds." if before == after else f"The score changes to {after}."
            lines.append(f"| {test} {account} | {before} | {after} | {note} |")
        for ls in ("final", "claude", "codex"):
            if ls != "final":
                lines += ["", f"<details><summary>{ls.title()} labels</summary>", ""]
            a, b = dict(metrics(old[ls])), dict(metrics(new[ls]))
            lines += ["", f"| {ls.title()} labels | Registered | Saying |", "|---|---:|---:|"]
            for k in dict.fromkeys([*a, *b]):
                lines.append(f"| {k.replace('_', ' ')} | {cell(a.get(k))} | {cell(b.get(k))} |")
            if ls != "final":
                lines += ["", "</details>"]
        lines.append("")
    lines += ["### T7 replication", "",
              "The same phrase and minimum-text rules select C units before resolving names. "
              "Each κ is computed separately. Named-link matches span the selected units as in the registered test.", "",
              "| Little (2022) | Registered | Saying |", "|---|---|---|"]
    for root in (REGISTERED, RESULTS):
        x = json.loads((root / "replication.json").read_text())["studies"][0]
        ids = x.get("clusters", {})
        values = {"Chains": x["chains"], **{k: f"{a}/{b}" for k, (a,b) in x["common_links"]["agree"].items()},
                  "Hub is partial": x["common_links"]["hub_is_partial"],
                  "Wording entries": x["wording"]["entries"], "At named lines": cell(x["wording"]["share_at_named"]),
                  "Common-link deaths (AH)": str(x["dating"]["our_common_link_deaths"])}
        for label, counts in [("Independent branches", x["independent_branches"]["our_kappa_by_group"]),
                              ("First written (AH)", x["dating"]["our_first_written"])]:
            values[label] = ", ".join(f"{ids.get(k,k)} = {int(v)}" for k,v in counts.items())
        if root == REGISTERED:
            baseline = values
        else:
            lines.extend(f"| {k} | {baseline[k]} | {v} |" for k,v in values.items())
    lines += ["", "The hub still fails the common-link test. The partial-link comparison and dates depend on "
              "which chains carry the wording. T5(b) still shows majority agreement across works.", "",
              "Rebuild with `make saying-ilal` after the existing network, text, wording and ʿilal inputs are present."]
    return "\n".join(lines)


def write():
    report = paths.REPORTS_DIR / "ilal.md"
    report.write_text(report.read_text().split(TITLE)[0].rstrip() + "\n\n" + comparison() + "\n")


if __name__ == "__main__":
    replication.run(sayings=True)
    for half in ("held_out", "development"):
        tests.run(half, sayings=True, t6_too=False)
    write()
