"""Render the classical identity audit from generated evidence and separate judgments."""

from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json

import duckdb
import pyarrow.parquet as pq

from itibar import paths
from itibar.audit_external import BOOKS
from itibar.audit_report import coverage, read, rows, table
from itibar.identity import OUT
from itibar.identity_gold import LABELS
from itibar.text.normalize import strip_marks


AUDIT = paths.OUT_DIR / "identity_audit"
REVIEW = paths.OUT_DIR / "review"


def ratio(result, digits=1):
    if not result:
        return "—"
    success, total = result.get("success", 0), result.get("total", 0)
    return f"{success:,} / {total:,} ({success / total:.{digits}%})" if total else "—"


def fractions_agreement(categories):
    a, b = categories.get("same_person", 0), categories.get("different_person", 0)
    return f"{a:,} / {b:,}", coverage(a, a + b)


def summarize_judgments(path):
    counts = Counter()
    for row in rows(path):
        if "steps" in row:
            for step, detail in row["steps"].items():
                counts["trace:" + step, detail["verdict"]] += 1
        else:
            counts[row["kind"], row["verdict"]] += 1
    return counts


def mapping_sample(summary):
    reference = {}
    for row in rows(paths.ROOT / "audit" / "mizzi_mapping_review.jsonl"):
        reference[row["entry"], row["page"], row["book_id"], row["hadith_id"]] = row
    explicit = {(r["entry"], r["page"], r["occurrence"], r["hadith_id"], r.get("location")): r
                for r in rows(LABELS / "mapping_codex.jsonl")}
    verdicts = Counter()
    details = []
    for row in rows(AUDIT / "mapping_review.jsonl"):
        key = (row["entry"], row["page"], row["occurrence"], row["hadith_id"])
        judgment = explicit.get((*key, row["location"]))
        if judgment and judgment.get("chapter", row["chapter"]) != row["chapter"]:
            judgment = None
        if not judgment:
            previous = reference.get((row["entry"], row["page"], row["book_id"], row["hadith_id"]))
            compact = lambda value: " ".join(strip_marks(value).split())
            if (previous and previous["chapter"] == row["chapter"] and
                    compact(previous["index_quote"]) in compact(row["raw_index"])):
                judgment = {**previous, "judgment_source": "PR 19"}
        verdict = judgment["verdict"] if judgment else "pending"
        verdicts[verdict] += 1
        details.append({"verdict": verdict, "key": key})
    from itibar.identity import write_jsonl
    if details:
        write_jsonl(AUDIT / "mapping_sample_status.jsonl", details)
    total = sum(verdicts.values())
    books = list(summary.get("coverage", {}).values())
    index = sum(b.get("index_occurrences", 0) for b in books)
    records = sum(b.get("corpus_records", 0) for b in books)
    mapped_index = sum(b.get("mapped_occurrences", 0) for b in books)
    mapped_records = sum(b.get("mapped_records", 0) for b in books)
    cover_pass = bool(index and records and mapped_index / index >= 0.70 and mapped_records / records >= 0.70)
    precision = coverage(verdicts["correct"], total - verdicts["pending"]) if total else "—"
    precision_pass = bool(total and not verdicts["pending"] and verdicts["correct"] / total >= 0.95)
    precision_possible = bool(total and (verdicts["correct"] + verdicts["pending"]) / total >= 0.95)
    return verdicts, precision, precision_pass, precision_possible, cover_pass

def packet_coverage():
    counts = Counter()
    for receipt in rows(REVIEW / "manifest.jsonl"):
        kind = receipt["kind"]
        packet = read(REVIEW / receipt["path"], {})
        cards = packet.get("identity_cards", [])
        counts[kind, "packets"] += 1
        counts[kind, "with biography"] += any(card["classical_biographies"] for card in cards)
        counts[kind, "hearing passage"] += bool(packet.get("classical_hearing_passages"))
        counts[kind, "named hearing students"] += any(
            any(name.get("rawi_id") for name in list_item["names"])
            for passage in packet.get("classical_hearing_passages", ())
            for list_item in passage["named_students"])
    return counts


def missing_examples():
    picked = {}
    for row in rows(AUDIT / "pr19_position_outcomes.jsonl"):
        if row["previous"] == "missing_in_corpus":
            picked.setdefault(row["outcome"], row)
    return [(category.replace("_", " "), row["entry"], row["name"] or "—", row["hadith_id"], row["citation"])
            for category, row in sorted(picked.items())]


def partial_routes():
    by_witness = defaultdict(set)
    for row in rows(AUDIT / "link_comparisons.jsonl"):
        witness = sha256(row["raw_occurrence"].encode()).hexdigest()
        names = tuple(link["mizzi_name"]["written"] for link in sorted(
            (link for link in row["link_rows"] if link["mizzi_name"]),
            key=lambda link: link["mizzi_pos"],
        ))
        key = (row["entry"], row["page"], row["book_id"], row["hadith_id"], witness)
        by_witness[key].add((names, row["complete"]))
    counts = Counter()
    with gzip.open(paths.ROOT / "identity" / "pr19_partial_routes.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            *key, names = json.loads(line)
            states = {complete for current, complete in by_witness[tuple(key)]
                      if names and current[:len(names)] == tuple(names)}
            status = "complete" if states == {True} else "still partial" if states == {False} else "not paired"
            counts[status] += 1
    return counts


def supplemental_outputs():
    chains = paths.OUT_DIR / "chains_extra.parquet"
    versions = paths.OUT_DIR / "versions_extra.parquet"
    if not chains.is_file() or not versions.is_file():
        return []
    with duckdb.connect() as con:
        route_rows, records, marked, high, complete = con.execute("""
            SELECT count(*), count(DISTINCT hadith_id), sum(len(links)),
                sum(len(list_filter(links, lambda link: link.confidence = 'high'))),
                count(*) FILTER (WHERE parse_status = 'resolved')
            FROM read_parquet(?)
        """, [str(chains)]).fetchone()
        forms = dict(con.execute("""
            SELECT form, count(*) FROM read_parquet(?) GROUP BY form
        """, [str(chains)]).fetchall())
    return [
        f"The rebuilt Parquets cover {records:,} records, with {route_rows:,} chain rows "
        f"and {pq.ParquetFile(versions).metadata.num_rows:,} version rows. PR 19 had "
        "390,249 chain rows and 357,252 version rows on the same 315,778 records.",
        f"The decoder assigned an identity at every position in {complete:,} routes, compared with "
        f"98,601 in PR 19. This count includes medium-confidence assignments. {high:,} of {marked:,} "
        "written positions are high confidence.",
        f"The build labels {forms.get('speaker_unconfirmed', 0):,} routes speaker unconfirmed and "
        f"{forms.get('disconnected', 0):,} with a written break.",
    ]


def write():
    statistics = read(OUT / "coverage.json", {})
    audit = read(AUDIT / "summary.json", {})
    report = ["# Classical narrator identity", "",
              "The two witnesses, edition metadata and page IDs are in [identity/source](../identity/source/). "
              "The corpus and its committed network and 3b results are the baseline.", "",
              "## Dictionary coverage and linking", ""]
    if statistics:
        for name, dictionary in statistics["dictionaries"].items():
            section_counts = ", ".join(f"{n:,} {section.replace('_', ' ')}"
                                       for section, n in dictionary["entries_by_section"].items())
            report.extend([
                f"- **{name}** has {section_counts}. Resolved {dictionary['resolved_distinct_edges']:,} distinct "
                f"teacher–student edges and {dictionary['redirects_resolved']:,} of {dictionary['redirects_seen']:,} "
                "index redirects.",
                f"  List mention outcomes are {dictionary['relationship_mentions']}.",
                f"  The numbering scan flags {sum(len(v['gaps']) for v in dictionary.get('numbering', {}).values())} gaps "
                f"and {sum(len(v['repeats']) for v in dictionary.get('numbering', {}).values())} repeated numbers. "
                "The individual numbers are in `out/identity/coverage.json`.",
            ])
        report.extend(["", table(["Source generation", "High-confidence IDs", "High-confidence chain positions",
                                  "Medium IDs", "Unresolved IDs"], [
            (key, coverage(b.get("high_narrators", 0), sum(n for k, n in b.items() if k.endswith("_narrators"))),
             coverage(b.get("high_chain_positions", 0), sum(n for k, n in b.items() if k.endswith("_chain_positions"))),
             f"{b.get('medium_narrators', 0):,}", f"{b.get('unresolved_narrators', 0):,}")
            for key, b in sorted(statistics["coverage"].items(), key=lambda pair: -1 if pair[0] == "all" else int(pair[0]))
        ]), ""])
        sample = list(rows(OUT / "link_sample.jsonl"))
        expected = {(r["entry_id"], r["rawi_id"]) for r in sample}
        judgments = {(r["entry_id"], r["rawi_id"]): r["verdict"] for r in rows(LABELS / "links_codex.jsonl")}
        check = Counter(judgments.get(key, "pending") for key in expected)
        judged = len(expected) - check["pending"]
        if judged == len(expected) and len(expected) == 200:
            passed = check["same_person"] / judged >= 0.95
            report.append(f"D198 link precision was {coverage(check['same_person'], judged)}. "
                          f"The 95% bar **{'passed' if passed else 'failed'}**.")
        else:
            report.append(f"D198 link review has {judged} completed judgments of {len(expected)} sampled links. "
                          "The 200-link precision bar is **unmeasured**.")
    else:
        report.append("Dictionary coverage awaits the full build.")
    report.extend(["", "Hand-checked segmentation and page fixtures cover Tahdhīb names, kunyas, nisbas, "
                   "nicknames, women's kunyas and errata, and Jarḥ transmission lists and critical quotations. "
                   "These are regression checks. The coverage denominators include linked and unlinked corpus "
                   "narrators, with the explicit placeholder IDs excluded. The parser now reads the Tahdhīb's "
                   "numbering reset and dotted headings, preserves the printed numbers, and handles three-part Jarḥ "
                   "margin references, inline editorial margins and wrapped transmission formulas. Numbering gaps "
                   "can reflect printed anomalies, so the gap counts are not counts of biographies lost. "
                   "[Tahdhīb, 18/25](https://shamela.ws/book/3722/9059), "
                   "[Jarḥ, 2/440](https://shamela.ws/book/2170/845).", "",
                   "For ʿUthmān b. ʿAbd al-Raḥmān al-Ṭarāʾifī, the numeric field has 203 AH and the quoted "
                   "statements preserve both 203 and 202 AH. Use the quoted statements when checking an "
                   "identification that depends on a competing date. "
                   "[Tahdhīb, 19/431](https://shamela.ws/book/3722/10006).", "",
                   "## The Tuḥfa check", "",
                   "Shamela 11385 is the witness used in PR 19. The publisher of *Itqān al-ḥirfa bi-ikmāl al-tuḥfa* "
                   "documents links to its editions of the six books. Shamela catalogue searches for the "
                   "*Kashshāf* and Tuḥfa coordinates found no public edition-compatible key. The mapping here "
                   "uses the observed in-book chapter order ranges as weak supporting evidence. "
                   "[The publisher’s concordance description](https://arabia-it.com/portfolio-items/itqan-al-hirfa/).", ""])
    if audit:
        totals = Counter()
        for b in audit["coverage"].values():
            totals.update(b)
        a = audit["agreement"]["strata"].get("all", {})
        base = (audit.get("agreement_without_identity") or {}).get("strata", {}).get("all", {})
        cat = audit["agreement"]["categories"]
        mp, precision, precision_pass, precision_possible, cover_pass = mapping_sample(audit)
        old = audit["pr19_position_outcomes"]
        old_unconfirmed = old.get("compatible_unconfirmed", {})
        checkable = old_unconfirmed.get("same_person", 0) + old_unconfirmed.get("different_person", 0)
        prior_routes = partial_routes()
        report.extend([table(["Measure", "PR 19", "Classical identity rerun"], [
            ("Mapped index occurrences", "18,964 / 29,683 (63.9%)", coverage(totals["mapped_occurrences"], totals["index_occurrences"])),
            ("Mapped corpus records", "16,764 / 30,945 (54.2%)", coverage(totals["mapped_records"], totals["corpus_records"])),
            ("Mapped sample precision", "159 / 180 (88.3%)", precision),
            ("Routes partly parsed", "10,403 / 18,397", f"{audit['incomplete_routes']:,} / {audit['compared_routes']:,}"),
            ("Unconfirmed positions", "86,894", f"{cat.get('compatible_unconfirmed', 0):,}"),
            ("Same / different among settled names", "21,217 / 476", fractions_agreement(cat)[0]),
            ("Strict", "21,217 / 113,947 (18.6%)", ratio(a.get("link_strict"))),
            ("Adjudicable", "21,217 / 27,053 (78.4%)", ratio(a.get("link_adjudicable"))),
            ("Exact routes", "68 / 18,397 (0.370%)", ratio(a.get("exact"), 3)),
        ]), "",
        f"Using the new route parser and map with the corpus resolver alone gives {ratio(base.get('link_strict'))} "
        f"strict, {ratio(base.get('link_adjudicable'))} adjudicable, and {ratio(base.get('exact'), 3)} exact agreement.", "",
        f"The 70% coverage bar in both directions **{'passed' if cover_pass else 'failed'}**. "
        f"The 95% precision bar **{'passed' if precision_pass else 'is unmeasured' if precision_possible else 'failed'}**. "
        f"The revised mapping sample has {mp['pending']} pending judgments and {mp['incorrect']} incorrect maps. "
        f"The chapter-order pass learned {audit['chapter_ranges']:,} ranges.", "",
        f"Of PR 19's 10,403 partial routes, {prior_routes['complete']:,} now read as complete, "
        f"{prior_routes['still partial']:,} are still partial and {prior_routes['not paired']:,} "
        "could not be paired by the same witness, mapped record and written route prefix. The new "
        "parser also brings more occurrences into scope than PR 19. The remaining partial routes include "
        "written breaks and abbreviated references whose continuation the cited heading and dictionary "
        "relationships leave open.", "",
        table(["Stratum", "Same / different", "Agreement where both identities are settled"], [
            (key.replace("book:" + str(int(key.split(":")[1])), BOOKS.get(int(key.split(":")[1]), key))
             if key.startswith("book:") else key, *fractions_agreement(categories))
            for key, categories in audit["name_agreement"].items()
        ]), "",
        f"{checkable:,} of PR 19's 86,894 unconfirmed positions are now comparable as same or different. "
        "The join requires the same book, mapped "
        "record, written name and position. Changed routes and mappings often remove that comparison.", "",
        table(["Rerun outcome", "PR 19 unconfirmed positions"], [
            (name.replace("_", " "), f"{n:,}") for name, n in old_unconfirmed.items()
        ]), "", "### PR 19 missing names and scratch impact", "",
        table(["Outcome", "PR 19 missing positions", "New missing positions"], [
            (k.replace("_", " "), old.get("missing_in_corpus", {}).get(k, 0), audit["missing_classifications"].get(k, 0))
            for k in ("parsing_artifact", "route_switch", "narrator_missing_from_corpus", "other")
        ]), "",
        "An omission requires that the mapped passage names the narrator and that the ID is absent from "
        "every encoded route for the record. The comparison found "
        f"{audit['missing_classifications'].get('narrator_missing_from_corpus', 0):,} positions meeting that requirement. "
        "The source receipts and open cases are in "
        "`out/identity_audit/pr19_position_outcomes.jsonl` and `missing_classification.jsonl`.", "",
        table(["PR 19 missing-name example", "Tuḥfa entry", "Printed name", "Record", "Page"], missing_examples()), "",
        f"{audit['confirmed_corrections']:,} differences among settled names were eligible for the scratch "
        f"comparison. It recalculated {audit['reports_recomputed']:,} report bundles.", "",
        table(["Quantity", "Reports changed"], [(key.replace("_", " "), n) for key, n in audit["impact"].items()]),
        "", "The bundle-by-bundle receipts in `out/identity_audit/impact.jsonl` include the two edge lists, "
        "independent-line counts, cut vertices and common links. Incompatible proposals at a position are "
        "listed as conflicts. These calculations are conditional on the report mapping. "
        "The observed mapping error leaves the underlying source corrections provisional.", ""])
    else:
        report.extend(["The revised Tuḥfa comparison awaits the full identity layer.", ""])
    report.extend(["## Supplemental chain decoder", "",
                   "PR 19 measured 88.1% high-confidence precision in the strict holdout. "
                   "The realistic holdout excludes the focal records, their D133 copy families "
                   "and records carrying identical source chains. Recall counts all eligible gold positions.", ""])
    holdout = []
    for label, suffix in (("Strict, baseline", ""), ("Strict, classical evidence", "_strict"),
                          ("Realistic, baseline", "_realistic_baseline"), ("Realistic, classical evidence", "_realistic")):
        result = read(paths.OUT_DIR / f"chains_extra_validation{suffix}.json", {})
        if result:
            all_metrics = result["metrics"]["all"]
            holdout.append((label, f"{result['excluded_training_records']:,}", "All",
                            ratio(all_metrics["precision"]["high"]), ratio(all_metrics["recall"]["high"])))
            for role, metrics in result.get("positions", {}).items():
                holdout.append((label, "", role.replace("_", " "), ratio(metrics["precision"]), ratio(metrics["recall"])))
    if holdout:
        report.extend([table(["Run", "Training records withheld", "Position", "High precision", "High recall"], holdout), ""])
    realistic = read(paths.OUT_DIR / "chains_extra_validation_realistic.json", {})
    if realistic:
        report.extend([f"The realistic 95% high-confidence link precision bar "
                       f"**{'passed' if realistic['d199_link_bar'] else 'failed'}**.", ""])
    report.extend(line for paragraph in supplemental_outputs() for line in (paragraph, ""))
    targets = read(OUT / "target_score.json", {})
    if targets:
        outcomes = targets["label_status"]
        report.extend(["### D199 target gold", "",
                       f"The blind review judged {len(targets['sample'])} records, 60 per stratum, and logged "
                       f"{len(targets['exclusions'])} Prophetic-only exclusions. The ledger has "
                       f"{outcomes.get('settled', 0):,} positions linked to a corpus ID, "
                       f"{outcomes.get('classical_only', 0):,} identified in a dictionary without a corpus link, "
                       f"{outcomes.get('ambiguous', 0):,} ambiguous, and {outcomes.get('ungradable', 0):,} ungradable. "
                       "All high-confidence calls enter the denominator. A gold position without a defensible "
                       "corpus ID supplies no match, so the rates measure verified end-to-end calls. The other calls "
                       "include both conflicts and calls the evidence could not verify. The ledger is the cited Codex pass and "
                       "still needs the separate Claude comparison. "
                       "[Target judgments](../identity/judgments/target_codex.jsonl).", ""])
        target_rows = []
        for label, result in (("PR 19 decoder", read(OUT / "target_score_pr19.json", {})),
                              ("Current decoder without classical evidence", read(OUT / "target_score_baseline.json", {})),
                              ("Current decoder with classical evidence", targets)):
            if result:
                target_rows.append((label, coverage(result["high_correct"], result["high_predictions"]),
                                    ratio(result["positions"]["speaker"]["precision"]),
                                    coverage(result["high_written_positions"], result["written_positions"])))
        report.extend([table(["Decoder", "High link precision", "High speaker precision",
                              "Written positions called high"], target_rows), "",
                       f"The 95% link bar **{'passed' if targets['link_bar'] else 'failed'}**. "
                       f"The 97% speaker bar **{'passed' if targets['speaker_bar'] else 'failed'}**. "
                       "Coverage pairs routes by their normalized written spans, including positions without a gold ID.", "",
                       table(["Target position", "High precision", "High recall"], [
                           (role.replace("_", " "), ratio(metrics["precision"]), ratio(metrics["recall"]))
                           for role, metrics in targets["positions"].items()
                       ]), ""])
        blind = read(OUT / "target_score_blind.json", {})
        if blind:
            report.extend(["On the frozen blind ledger at commit `1229a85`, the rebuilt decoder scored "
                           f"{coverage(blind['high_correct'], blind['high_predictions'])} for links and "
                           f"{ratio(blind['positions']['speaker']['precision'])} for speakers. The table uses the "
                           "two documented source errata found after scoring. Both versions fail both bars. "
                           "The decoder was held fixed across both scores.", ""])
    else:
        transcription = Counter(r["eligibility"] for r in rows(LABELS / "target_transcribed_codex.jsonl"))
        examples = list(rows(LABELS / "target_codex_examples.jsonl"))
        positions = sum(len(route) for r in examples for route in r["routes"])
        report.extend(["The D199 blind frame is reproducible with `make identity-target`. "
                       f"The Codex working ledger transcribes {transcription['target']} candidate records and records "
                       f"{transcription['prophetic_only']} Prophetic-only exclusions. "
                       f"The [judged examples](../identity/judgments/target_codex_examples.jsonl) "
                       f"cover {positions} cited positions in {len(examples)} records. "
                       "The full set awaits identity judgments and independent adjudication. "
                       "The 95% target link and 97% target speaker bars remain unmeasured.", ""])
    manifest = Counter(r["kind"] for r in rows(REVIEW / "manifest.jsonl"))
    ledger = LABELS / "review_codex.jsonl"
    review = summarize_judgments(ledger)
    outcomes = Counter(r["outcome"] for r in rows(REVIEW.parent / "topic_outcomes.jsonl"))
    report.extend(["## Review packets", "",
                   "PR 19 marked narrator identity unclear on 300 of 300 traces, 264 of 269 list items "
                   "and 353 of 353 conditional rulings. The revised wording, narrator and hearing packets "
                   "use the written source and cited biographies. The Claude prompts are in `prompts/`.", ""])
    if manifest:
        receipts = packet_coverage()
        report.extend([table(["Packet kind", "Count", "At least one biography", "Hearing passage",
                              "Resolved student named in a hearing passage"], [
                          (kind, n, receipts[kind, "with biography"], receipts[kind, "hearing passage"],
                           receipts[kind, "named hearing students"]) for kind, n in sorted(manifest.items())
                       ]), "", table(["Topic ledger outcome", "Count"], sorted(outcomes.items())), ""])
    if review:
        trace_positions = Counter()
        for judgment in rows(ledger):
            identity = judgment.get("steps", {}).get("narrators", {})
            trace_positions.update({key: len(identity.get(key, ())) for key in ("identified", "open_positions")})
        report.extend(["The Codex ledger covers the full manifest. It combines cited manual source readings, "
                       "comparison of distinctive wording and classical passages, and structural receipt checks. "
                       "The trace graph check recomputes threshold connectivity, cut vertices and common links. "
                       "The 3b check verifies declaration flags against the half-wide receipts and replays the "
                       "permutations for the node with input evidence in each eligible packet. "
                       f"The cited identity checks supported {trace_positions['identified']:,} written narrator assignments "
                       f"and left {trace_positions['open_positions']:,} open in the representative records. "
                       "Each verdict gives its evidence and scope. "
                       "[Codex packet judgments](../identity/judgments/review_codex.jsonl).", "",
                       table(["Packet or step", "Verdict", "Count"], [(a, b, n) for (a, b), n in sorted(review.items())]), ""])
    else:
        examples = Counter(r["kind"] for r in rows(LABELS / "review_examples_codex.jsonl"))
        mudallis = Counter(r["verdict"] for r in rows(LABELS / "review_mudallis_codex.jsonl"))
        if mudallis:
            report.extend(["Codex reviewed all 60 mudallis packets against their printed tiers and identity evidence. "
                           "The verdict is relative to the original leading candidate. "
                           "[Cited judgment ledger](../identity/judgments/review_mudallis_codex.jsonl).", "",
                           table(["Verdict", "Packets"], sorted(mudallis.items())), ""])
        report.extend([f"The [Codex examples](../identity/judgments/review_examples_codex.jsonl) include "
                       f"{examples['list']} wording judgments, {examples['trace_position']} trace position judgment "
                       f"and {examples['conditional']} conditional ruling judgments. "
                       "The full revised Codex packet pass is pending.", ""])
    report.extend(["## What the results support", "",
                   "PR 19's 97.8% same-person agreement applies to positions where its mapped witnesses "
                   "both identified a person. Coverage, mapping quality, and the much larger unresolved "
                   "set limit what that rate says about the corpus as a whole. The present audit uses "
                   "classical relationship evidence to compare previously unconfirmed positions. The dictionary "
                   "link sample measures high-confidence dictionary-to-corpus matches. The decoder's realistic "
                   "holdout and target scores measure a separate task, identifying names in unparsed written chains. "
                   "Use the graph and its citations to investigate individual identifications.", "",
                   "Use the usage rule in D200 for every result that depends on supplemental identities.", ""])
    (paths.REPORTS_DIR / "identity.md").write_text("\n".join(report), encoding="utf-8")


if __name__ == "__main__":
    write()
