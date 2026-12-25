"""Regenerate small SVG figures from the tabulated data in the pinned release."""
from __future__ import annotations

import html
import re
from pathlib import PurePosixPath

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from itibar.site.pages import markdown, REPOSITORY
from itibar.site import plainmd
from itibar.site.questions import QUESTIONS, PLAIN, LINKS
from itibar.site.case_graph import case_content
from itibar.site.repack import index, repack

# Reports whose "common link" is our measure, which the site calls the first split (D271).
FIRST_SPLIT = {"network", "wording", "wording_round2", "ilal"}

# A stable key lets the reader open exactly the rows drawn in each figure.
FINDINGS = (
    (1, "network", "The network over time", r"\d+\. In plain words", "Independent lines by meaning and wording",
     "records.parquet", "CASE WHEN kappa_all = 1 THEN 'One line' WHEN kappa_all > 1 THEN 'More than one' ELSE 'No line' END", ""),
    (2, "text", "The text layer", None, "How versions appear in the books",
     "texts.parquet", "kind", ""),
    (3, "wording", "What the words say about the chains", r"\d+\. In plain words", "Round-one node declarations",
     "wording/nodes.parquet", "CASE WHEN declared THEN 'Words sort by branch' ELSE 'No declaration' END", "WHERE testable"),
    (4, "wording_round2", "Only the differences that tell", r"\d+\. In plain words", "Round-two node declarations",
     "wording2/nodes.parquet", "CASE WHEN declared THEN 'Words sort by branch' ELSE 'No declaration' END", "WHERE testable"),
    (5, "identity", "Classical narrator identities", r"What the results support", "Confidence of proposed corpus links",
     "identity/links.parquet", "confidence", ""),
    (6, "audit_external", "The comparison with al-Mizzī", r"What this means for the project's numbers", "Compared routes in the six books",
     "audit_external/link_comparisons.jsonl",
     "CASE WHEN exact THEN 'Exact route' WHEN complete THEN 'Other complete route' ELSE 'Partial route' END", ""),
    (8, "climb", "Did the sayings climb?", "In plain words", "Study B · joint readings in the sealed sample, unweighted",
     "climb/v2/b-sealed-results.jsonl", "CASE joint WHEN 'no' THEN 'Neither' WHEN 'text' THEN 'Same text' ELSE 'Same ruling only' END", ""),
    (9, "replication", "Comparisons with hand studies", "What agrees", "Catalogue claims by kind",
     "cases/catalogue.jsonl", "unnest(claims).kind", ""),
    (10, "network_units", "The network on one saying", r"1\. In plain words", "Independent lines by 261 AH among units with chains",
     "network_units/units.parquet", "CASE WHEN k_all_261 = 1 THEN 'One line' WHEN k_all_261 > 1 THEN 'More than one' ELSE 'No line' END", "WHERE unit='C'"),
    (11, "verdicts", "The critics’ claims", "In plain words", "Claims of a sole route tested in wording",
     "sayings/tafarrud.parquet", "CASE status WHEN 'holds' THEN 'Sole route' ELSE 'Another route' END", "WHERE status IN ('holds','fails')"),
    (12, "lists", "The mutawātir lists", "In plain words", "List entries by wording bundle and meaning",
     "lists/entries.jsonl", "bin", ""),
    (13, "levels", "One saying and its theme", "What it finds", "Single lines among units with recorded chains",
     "sayings/records.parquet", "CASE WHEN kappa_all=1 THEN 'One line' ELSE 'Other' END", "WHERE unit='C' AND n_chains>0"),
    (14, "numbering", "Standard hadith references", "In plain words", "Source records by citation coverage",
     "standard_numbers.parquet", "CASE WHEN number IS NULL THEN 'Unmatched' ELSE 'Matched' END", ""),
    (7, "ilal", "The critics’ case files", r"In plain words", "Cases by source work in the final label set",
     "ilal/cases.parquet", "work", "WHERE labelset = 'final'"),
)


def table(release):
    all_rows = []
    with duckdb.connect() as con:
        for key, _, _, _, _, file, category, where in FINDINGS:
            source = release / file
            if not source.is_file():
                continue
            data = con.read_parquet(str(source)) if source.suffix == ".parquet" else (con.read_json(str(source), columns={"joint": "VARCHAR"}) if key == 8 else con.read_json(str(source)))
            data.create_view("evidence")
            expressions = [("", file, category, where)]
            if key in (1, 13):
                condition = "n_chains>0" if key == 13 else "true"
                expressions = [("Meaning · ", "records.parquet", category, f"WHERE {condition}"),
                               ("Wording · ", "sayings/records.parquet", category, f"WHERE unit='C' AND {condition}")]
            if key == 10:
                expressions = [("Meaning · ", "network/units.parquet", category, "WHERE unit='G'"),
                               ("Wording · ", file, category, "WHERE unit='C' AND n_chains>0")]
            if key == 11:
                expressions = [("Meaning · ", "critics/tafarrud.parquet", category, where),
                               ("Wording · ", file, category, where)]
            for prefix, source_file, expr, clause in expressions:
                if source_file != file:
                    con.read_parquet(str(release / source_file)).create_view("evidence")
                else:
                    data.create_view("evidence")
                count_expr = "count(DISTINCT hadith_id)" if key == 14 else "count(*)"
                for label, count in con.execute(f"""
                    SELECT label, {count_expr} AS n FROM (
                      SELECT CAST({expr} AS VARCHAR) AS label {', hadith_id' if key == 14 else ''}
                      FROM evidence {clause}
                    ) GROUP BY 1 ORDER BY n DESC, label
                """).fetchall():
                    all_rows.append({"finding_id": key, "label": prefix + (label or "Unassigned"), "count": count,
                                     "source": source_file, "category_expression": expr, "filter": clause,
                                     "aggregate": count_expr})
    target = release / "site/finding-series.parquet"
    raw = release / "site/.figure-rows.parquet"
    pq.write_table(pa.Table.from_pylist(all_rows), raw)
    index(target, repack(raw, target, "finding_id"))
    raw.unlink()


def plain_words(text, heading):
    if heading is None:
        # The text report has its plain-language introduction before section 1.
        introduction = text.split("\n## ", 1)[0].split("\n", 1)[1]
        return re.sub(r"^\*Generated by .*?\*\s*", "", introduction.strip())
    match = re.search(rf"(?m)^## {heading}\s*$", text)
    if not match:
        raise ValueError(f"Missing findings section matching {heading!r}")
    return re.split(r"(?m)^## ", text[match.end():].lstrip(), maxsplit=1)[0].strip()


def svg(title, values):
    width, row, label_space = 600, 39, 240
    height = 25 + row * len(values)
    largest = max((line["count"] for line in values), default=1) or 1
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
        f"<title>{html.escape(title)}</title>",
        f'<rect width="{width}" height="{height}" fill="#fbf8ef"/>',
        '<g font-family="system-ui,sans-serif" font-size="15" fill="#2e2b25">',
    ]
    for i, value in enumerate(values):
        y = 28 + row * i
        count = value["count"]
        bar = round(278 * count / largest)
        labels = {"daraqutni_ilal": "al-Dāraquṭnī · ʿIlal", "daraqutni_tatabbu": "al-Dāraquṭnī · Tatabbuʿ",
                  "ibn_abi_hatim": "Ibn Abī Ḥātim", "tirmidhi_kabir": "al-Tirmidhī",
                  "wording": "Reaches ten in wording", "meaning_only": "Ten in meaning only",
                  "below": "Below ten in both", "unmatched": "Unmatched"}
        label = html.escape(labels.get(value["label"], value["label"].replace("_", " ")))
        pieces.append(f'<text x="15" y="{y}" direction="ltr">{label}</text>'
                      f'<rect x="{label_space}" y="{y - 13}" width="{bar}" height="15" fill="#355e53"/>'
                      f'<text x="{label_space + bar + 7}" y="{y}">{count:,}</text>')
    return "".join([*pieces, "</g></svg>"])


def report_path(slug):
    return {"replication": "reports/cases/replication.md", "levels": "docs/METHODS.md"}.get(slug, f"reports/{slug}.md")


def pages(renderer, reports_dir, table_file, source_commit, repo_url, report_url=""):
    table_rows = pq.read_table(table_file).to_pylist()
    texts = {}
    for key, slug, title, heading, figure_title, source, _, _ in FINDINGS:
        path = report_path(slug)
        report = reports_dir.parent / path
        data = [row for row in table_rows if row["finding_id"] == key]
        text = texts[slug] = report.read_text(encoding="utf-8")
        if slug == "levels":
            passage = text.split("### What it finds", 1)[1].split("[Full counts]", 1)[0].strip()
        else:
            passage = plain_words(text, heading)
        passage, decisions, files = plainmd.tidy(passage)
        passage, renamed = plainmd.our_name(passage) if slug in FIRST_SPLIT else (passage, False)
        content = markdown(passage, PurePosixPath(path).parent, "../../")
        full = f"{REPOSITORY}/blob/{source_commit}/{path}"
        anchor = next((line.strip("# ") for line in text.splitlines()
                       if line.startswith("#") and heading and re.fullmatch(heading, line.strip("# "))), "")
        folder = renderer.page(
            f"findings/{slug}", "finding.html", LINKS.get(slug, title), content=content, figure=figure_title if data else None,
            figure_rows=data, sources=sorted({row.get("source") or source for row in data}), key=key,
            dataset_url=repo_url, full_report=full, decisions=plainmd.unique(decisions), files=plainmd.unique(files),
            decisions_url=f"{REPOSITORY}/blob/{source_commit}/DECISIONS.md",
            question=next((q for q in QUESTIONS if slug in q[2]), None), report_name=path,
            renamed=renamed, anchor=full + ("#" + re.sub(r"[^\w -]", "", anchor.lower()).replace(" ", "-") if anchor else ""))
        if data:
            (folder / "figure.svg").write_text(svg(figure_title, data), encoding="utf-8")
    for answer in PLAIN.values():
        for slug, fact in answer["facts"]:
            if fact not in texts[slug]:
                raise ValueError(f"{slug} no longer says {fact!r}: update the answer in questions.py")
    renderer.page("findings", "findings.html", "Findings", questions=QUESTIONS, plain=PLAIN, links=LINKS,
                  report_url=report_url)


def case_pages(renderer, directory, cases, commit, leads=None):
    leads = leads if leads is not None else case_leads(directory)
    pages = {}
    for path in sorted(directory.glob("*.md")):
        heading, body = path.read_text().split("\n", 1)
        pages[path.stem] = (heading.strip("# "), body)
    for slug in [*pages, ""]:
        name = slug or "replication"
        title, body = pages[name]
        root = "../../" if slug else "../"
        info = cases.get(name, {})
        lead = leads.get(name)
        if lead:
            flat = " ".join(body.split())
            for fact in lead["facts"]:
                if fact not in flat:
                    raise ValueError(f"cases/{name} no longer says {fact!r}: update config/site_plain.yaml")
        opening, own, rest, notes, decisions, files = plainmd.case(body, lead and lead["text"])
        origin = PurePosixPath("reports/cases")
        renderer.page(f"cases/{slug}".rstrip("/"), "case.html", title if slug else "Case studies",
                      opening=markdown(opening, origin, root), lead=bool(lead),
                      own=markdown(own, origin, root) if own.strip() else "",
                      content=case_content(rest, origin, root, renderer.dist / "cases" / slug),
                      notes=markdown(notes, origin, root) if notes else "", decisions=decisions, files=files,
                      full_report=f"{REPOSITORY}/blob/{commit}/reports/cases/{name}.md",
                      decisions_url=f"{REPOSITORY}/blob/{commit}/DECISIONS.md",
                      has_data=bool(cases), groups=info.get("groups", []), sayings=[cid[1:].replace("-", "/") for cid in info.get("sayings", [])],
                      catalogue=case_catalogue(pages) if not slug else {})


def case_leads(directory):
    import yaml
    from itibar import paths
    config = paths.CONFIG_DIR / "site_plain.yaml"
    return (yaml.safe_load(config.read_text(encoding="utf-8")) or {}).get("cases", {}) if config.is_file() else {}


# The case index groups the cases by subject; a case missing here falls under "Other cases".
CASE_TOPICS = (
    ("The rules on trial", ("nafi_file", "su_dives", "ozgur_night_raid", "shoemaker_urwa", "raid_and_urayna",
                            "nafi_file_expectations", "disputes_expectations")),
    ("Worked cases, in depth", ("innama_al_amal", "man_kadhaba", "aisha_marital_age")),
    ("Worship and daily life", ("fitr", "tah", "five", "see", "dye", "fly", "trip")),
    ("Law and government", ("adul", "riba", "rule", "ubada", "kal", "surraq", "night")),
    ("Illness, death and destiny", ("ruq", "contagion", "cry", "child", "unborn")),
    ("The Prophet’s life", ("iqra", "hijra", "hud", "ifk", "murder", "camel", "unw", "flag", "raji", "urayna")),
    ("Revelation, faith and scripture", ("seven", "book", "straight", "syria", "stone", "best3", "ten")),
    ("How the comparison works", ("README", "borrowing")),
)


def case_catalogue(pages):
    listed, out = set(), []
    for label, slugs in CASE_TOPICS:
        items = [(s, pages[s][0]) for s in slugs if s in pages]
        listed.update(slugs)
        if items:
            out.append((label, items))
    other = [(s, t) for s, (t, _) in pages.items() if s not in listed and s != "replication"]
    if other:
        out.append(("Other cases", other))
    return out
