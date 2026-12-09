"""Render the external audit from its comparison and validation outputs."""

from __future__ import annotations

from collections import Counter
import json

from itibar import data, paths
from itibar.audit_external import BOOKS, OUT
from itibar.review_packets import STEPS


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def rows(path):
    if path.exists():
        with path.open(encoding="utf-8") as file:
            yield from (json.loads(line) for line in file if line.strip())


def percent(x):
    return "—" if x is None else f"{100 * x:.1f}%"


def coverage(a, b):
    return f"{a:,} / {b:,} ({percent(a / b if b else None)})"


def stat(d):
    if d["est"] is None:
        return "—"
    return (f"{percent(d['est'])} [{percent(d['lo'])}, {percent(d['hi'])}] "
            f"({d['success']:,}/{d['total']:,})")


def table(head, body):
    return "\n".join([
        "| " + " | ".join(head) + " |",
        "| " + " | ".join("---" for _ in head) + " |",
        *("| " + " | ".join(str(value) for value in row) + " |" for row in body),
    ])


def external(report, summary):
    book_coverage = summary["coverage"]
    totals = Counter()
    for c in book_coverage.values():
        totals.update(c)
    judged = Counter(r["verdict"] for r in rows(paths.ROOT / "audit" / "mizzi_mapping_review.jsonl"))
    reviewed = sum(judged.values())
    ok = (reviewed and judged["correct"] / reviewed >= 0.95
          and totals["mapped_occurrences"] / totals["index_occurrences"] >= 0.70
          and totals["mapped_records"] / totals["corpus_records"] >= 0.70)
    report.extend([
        "## Al-Mizzī and the six books",
        "",
        "The witness is Shamela 11385, edited by ʿAbd al-Ṣamad Sharaf al-Dīn, second edition "
        "(al-Maktab al-Islāmī and al-Dār al-Qayyima, 1403 AH / 1983). The MCP title and edition "
        "searches returned this edition. The source file preserves the body of all 28,767 pages "
        "with Shamela citations. [Edition record](https://shamela.ws/book/11385/1).",
        "",
        f"The parser found {summary['entries']:,} numbered entries and mapped an occurrence from "
        f"{coverage(summary['mapped_entries'], summary['six_book_entries'])} of the entries naming an in-scope book. "
        "An entry can name several books, chapters or routes.",
        "",
        table(["Book", "Index occurrences mapped", "Corpus records mapped", "Index occurrences unmapped",
               "Corpus records unmapped"], [
            (BOOKS[int(bid)], coverage(c.get("mapped_occurrences", 0), c["index_occurrences"]),
             coverage(c.get("mapped_records", 0), c["corpus_records"]),
             f'{c["index_occurrences"] - c.get("mapped_occurrences", 0):,}',
             f'{c["corpus_records"] - c.get("mapped_records", 0):,}')
            for bid, c in book_coverage.items()
        ]),
        "",
        "The map uses the named book, wording, written chain names and available topic evidence. "
        "The collection records do not carry al-Mizzī's chapter numbers. The receipts retain his chapter "
        "and location. Additions and the erroneous routes he quotes are outside the coverage denominators.",
        "",
        f"The mapping bar **{'passed' if ok else 'did not pass'}**. "
        f"The accepted-occurrence sample supports {coverage(judged['correct'], reviewed)} matches. "
        f"{judged['incorrect']:,} were wrong and {judged['unclear']:,} unclear. "
        f"The map covers {coverage(totals['mapped_occurrences'], totals['index_occurrences'])} of index occurrences "
        f"and {coverage(totals['mapped_records'], totals['corpus_records'])} of corpus records. "
        "The agreement figures apply to the mapped routes. "
        "See [the occurrence judgments](../audit/mizzi_mapping_review.jsonl) for the individual evidence.",
        "",
        "### Link and chain agreement",
        "",
        f"Among {summary['compared_routes']:,} candidate routes, {summary['incomplete_routes']:,} "
        f"came from incompletely parsed occurrences. Another {summary['matches_without_parsed_routes']:,} "
        "mapped occurrences yielded no parsed route. The categories below are produced by the comparator. "
        "Only the cited cases in the maintainer report have been verified as source errors.",
        "",
        "Strict agreement includes unconfirmed positions in the denominator. Adjudicable agreement excludes those "
        "positions. Exact agreement requires a complete route and agreement at every position. A route appears in "
        "a generation or frequency row when it includes a link in that stratum. Frequency bands use the source "
        "narrator's chain frequency field, with 0–99, 100–999, and 1,000 or more. Brackets give 95% "
        "report-cluster bootstrap intervals.",
        "",
    ])
    grouped = []
    strata = summary["agreement"]["strata"]
    for name in sorted(strata, key=lambda key: (
        key.split(":")[0], int(key.split(":")[1]) if key.startswith(("book:", "generation:")) else key
    )):
        stats = strata[name]
        if name.startswith("book:"):
            name = BOOKS[int(name.split(":")[1])]
        elif name.startswith("generation:"):
            n = name.split(":")[1]
            name = "Generation missing" if n == "0" else f"Generation {n}"
        elif name.startswith("frequency:"):
            name = name.split(":")[1].capitalize() + " narrator"
        elif name == "all":
            name = "All"
        grouped.append((name, stat(stats["link_strict"]), stat(stats["link_adjudicable"]), stat(stats["exact"])))
    report.extend([
        table(["Stratum", "Strict links", "Adjudicable links", "Exact routes"], grouped),
        "",
        table(["Provisional link classification", "Positions"], [
            (kind.replace("_", " "), f"{count:,}")
            for kind, count in sorted(summary["agreement"]["categories"].items())
        ]),
        "",
        "The heading and lineage fixes changed the development comparison on this same source. "
        "The [before/after table](audit_comparison_before_after.csv) records the affected counts, rates and intervals.",
        "",
        "### Repeated differences and bundle impact",
        "",
        "Repeated candidate differences and their occurrence citations are in the "
        "[maintainer report](audit_upstream.md). The occurrences and proposed identities need separate checking.",
        "",
        f"The scratch run included {summary['reports_recomputed']:,} report bundles with "
        f"{summary['confirmed_corrections']:,} documented chain replacements. "
        f"{summary.get('corroborated_outside_six', 0):,} replacements independently corroborate earlier "
        "homonym findings in supplemental collections. The five documented omissions in the maintainer "
        "report have no source meaning-group ID or existing bundle to recompute.",
        "",
        table(["Result", "Reports that changed"], [
            (label, f"{summary['impact'][field]:,}") for field, label in (
                ("edges", "Bundle edges"), ("kappa", "κ at any threshold"),
                ("cut_vertices", "Cut vertices"), ("common_links", "Common link"))
        ]),
        "",
    ])
    impact = []
    for r in rows(OUT / "impact.jsonl"):
        a, b = r["before"], r["after"]
        sa, sb = set(map(tuple, a["edges"])), set(map(tuple, b["edges"]))
        impact.append((
            r["group_id"], f"{len(sa)} → {len(sb)} (+{len(sb - sa)} / −{len(sa - sb)})",
            f"{a['kappa']['all']} → {b['kappa']['all']}",
            f"{', '.join(a['cut_vertices']) or '∅'} → {', '.join(b['cut_vertices']) or '∅'}",
            f"{', '.join(a['common_links']) or '∅'} → {', '.join(b['common_links']) or '∅'}",
        ))
    if impact:
        report.extend([table(["Report", "Edges", "κ (all)", "Cut vertices", "Common link"], impact), ""])


def supplement(report, summary, validation):
    report.extend([
        "## Supplemental chains",
        "",
        "The holdout draws up to 512 records per source collection kind. The observed links and compiler teachers "
        "exclude each selected record and any other record in its meaning group. The decoder sees raw Arabic "
        "and available text boundaries. It receives neither held-out narrator spans nor held-out chain IDs.",
        "",
    ])
    if not validation:
        return
    high = validation["metrics"]["all"]["precision"]["high"]
    report.extend([
        f"High-confidence link precision was **{percent(high['est'])}**, "
        f"{high['success']:,}/{high['total']:,} links across {validation['high_confidence_records']:,} records "
        f"with a high-confidence prediction. The one-sided 95% lower bound was {percent(high['lo'])}. "
        f"The 95% precision bar **{'passed' if validation['bar_passes'] else 'failed'}**. "
        f"The preregistered exclusions withheld {validation['excluded_training_records']:,} training records.",
        "",
        "Precision measures agreement among assigned links. Recall uses all named reference positions, so the "
        "high- and medium-confidence recall figures add to overall recall. Exact means the multiset of entire "
        "ordered chains agrees. Record confidence is the lowest confidence among its routes. The combined row "
        "describes the stratified sample, giving smaller genres more representation than their corpus share. "
        "Brackets are record-bootstrap intervals. The high-precision lower bound is one-sided.",
        "",
    ])
    con = data.views()
    genres = {str(k): v for k, v in con.sql("SELECT tasnif_no, min(tasnif) FROM books GROUP BY 1").fetchall()}
    report.extend([
        table(["Kind of collection", "Confidence", "Link precision", "Link recall", "Exact records"], [
            (genres.get(key, "All sampled kinds"), level, stat(row["precision"][level]),
             stat(row["recall"][level]), stat(row["exact"][level]))
            for key, row in validation["metrics"].items() for level in ("all", "high", "medium", "unresolved")
        ]),
        "",
    ])
    comparison = summary.get("holdout_mizzi", {}).get("strata", {}).get("all")
    if comparison:
        report.extend([
            f"For holdout routes mapped to al-Mizzī, strict link agreement is {stat(comparison['link_strict'])} "
            f"and exact route agreement is {stat(comparison['exact'])}. This check inherits the occurrence map's limits.",
            "",
        ])
    chains, versions = paths.OUT_DIR / "chains_extra.parquet", paths.OUT_DIR / "versions_extra.parquet"
    if chains.exists() and versions.exists():
        con.read_parquet(str(chains)).create_view("supplement_chains")
        con.read_parquet(str(versions)).create_view("supplement_versions")
        by_scope = con.sql("""
            WITH by_record AS (
                SELECT source_scope, hadith_id, bool_or(length>0) parsed,
                       bool_or(parse_status='resolved') whole, bool_or(parse_status IN ('resolved','partial')) has_identity
                FROM supplement_chains GROUP BY 1, 2
            )
            SELECT source_scope, count(*), count(*) FILTER (WHERE parsed), count(*) FILTER (WHERE has_identity),
                   count(*) FILTER (WHERE whole)
            FROM by_record GROUP BY 1 ORDER BY 1
        """).fetchall()
        forms = con.sql("SELECT form, count(*) FROM supplement_chains WHERE length > 0 GROUP BY 1 ORDER BY 1").fetchall()
        n, names, unresolved, empty = con.sql("""
            SELECT count(*), sum(len(links)), sum(len(unresolved_names)), sum(length=0) FROM supplement_chains
        """).fetchall()[0]
        tx = con.sql("SELECT attrib_basis, count(*) FROM supplement_versions GROUP BY 1 ORDER BY 1").fetchall()
        report.extend([
            "### Corpus coverage and unresolved mentions",
            "",
            table(["Scope", "Represented records", "At least one extracted route",
                   "At least one named identity", "At least one fully named route"], [
                (scope.replace("_", " "), *(f"{x:,}" for x in values))
                for scope, *values in by_scope
            ]),
            "",
            f"The chain file contains {n:,} rows, including {empty:,} with zero extracted names. "
            f"Of {names:,} parsed positions, {unresolved:,} identities remain unresolved. Unnamed transmitters, "
            "short shared names, uncorroborated relatives and weak route evidence can all leave a name unresolved. "
            "The file retains the unresolved text and offsets.",
            "",
            table(["Chain form", "Extracted routes"], [(form.replace("_", " "), f"{n:,}") for form, n in forms]),
            "",
            table(["D132 attribution", "Versions"], [(basis.replace("_", " "), f"{n:,}") for basis, n in tx]),
            "",
        ])
    report.extend([
        "The high-confidence label describes the decoder's score margin. The measured error rate limits use "
        "of the supplemental layer to proposals that still need source checking. The committed network and 3b "
        "results use the original files.",
        "",
    ])


def review(report):
    root = paths.ROOT / "audit" / "review"
    items = Counter(r["kind"] for r in rows(root / "manifest.jsonl"))
    judgments = list(rows(root / "judgments_codex.jsonl"))
    verdicts = Counter((r["kind"], r["verdict"]) for r in judgments if r["kind"] != "trace")
    steps = Counter((key, value["verdict"]) for row in judgments if row["kind"] == "trace"
                    for key, value in row["steps"].items())
    head = ["Packets", "Items", "Correct", "Incorrect", "Unclear"]
    values = ("correct", "incorrect", "unclear")
    report.extend([
        "## Two-family review",
        "",
        "The trace sample cycles across collection kind, bundle size (records with structured chains) and "
        "the earliest attestation's compiler era. The Codex pass combines direct readings of Arabic examples with reproducible checks of provenance, "
        "flow, cut vertices, attribution and 3b node calculations. Unclear means the evidence did not settle "
        "the step. A trace without a testable 3b node cannot establish a statistical declaration.",
        "",
        table(head, [(kind, items[kind], *(verdicts[kind, state] for state in values))
                     for kind in ("list", "mudallis", "conditional")]),
        "",
        table(head, [(step.replace("_", " "), items["trace"], *(steps[step, state] for state in values))
                     for step in STEPS]),
        "",
        "Run [the judging prompt](../prompts/review_claude.md) in Claude without showing it the Codex answers. "
        "After it writes its pass, run [the adjudication prompt](../prompts/review_compare.md) in a fresh "
        "Claude session. The manifest and Codex judgments are in the audit/review directory.",
        "",
        "The independent Claude and adjudication runs are pending. The active confirmations and official "
        "mutawātir results are therefore identical before and after this PR. The scratch comparison exercises "
        "the pipeline on Codex proposals without adopting them.",
        "",
    ])
    trial = read(paths.OUT_DIR / "review_two_family_trial.json", {})
    if trial:
        report.extend([
            table(["Classical list outcome", "Before", "After in scratch"], [
                (field.replace("_", " "), trial["before"].get(field, 0), trial["after"].get(field, 0))
                for field in sorted(set(trial["before"]) | set(trial["after"]))
            ]),
            "",
        ])


def write():
    summary = read(OUT / "summary.json", {})
    validation = read(paths.OUT_DIR / "chains_extra_validation.json", {})
    report = ["# External chain audit", ""]
    if summary:
        external(report, summary)
    supplement(report, summary, validation)
    review(report)
    report.extend([
        "## What this means for the project's numbers",
        "",
        "The six-book comparison tells us about the occurrences the audit could locate in both witnesses. "
        "Coverage and manually checked mapping precision both fell below the registered bars. Most mapped links "
        "were also unresolved by the independent name check. A wrong occurrence, parallel book route or unresolved "
        "name can lower apparent agreement. The exact-route rate measures how much the audit can establish, "
        "rather than estimating the corpus's overall error rate. The new layer preserves the chain text for "
        "unparsed material. Its measured error rate is too high to treat inferred identities as settled.",
        "",
    ])
    (paths.REPORTS_DIR / "audit_external.md").write_text("\n".join(report), encoding="utf-8")


if __name__ == "__main__":
    write()
