"""Release invariants that do not require the full dataset or a network connection."""
import csv
import json
from html import unescape
import re
from collections import defaultdict
from types import SimpleNamespace

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from itibar import gold, numbering, paths
from itibar.site import dataset, findings, publish, studies
from itibar.site.deploy import section_selector
from itibar.site.pages import Pages
from itibar.site.search import SearchIndex


def test_only_exact_crosswalk_citations_enter_standard_search():
    index = SearchIndex()
    standard = numbering.standard_ref(2921)
    assert standard == ("al-Bukhārī 3138", "https://sunnah.com/bukhari:3138")
    ref = dict(book_id=1, hadith_id=2921, no_inbook=2921, standard=standard)
    index.report(0, "29/292100", [], [ref, dict(ref, hadith_id=-1, no_inbook=3139, standard=None)], opening="")
    assert index.citations["3138"] == {(1, 0, "2921", *standard)}
    assert "2921" not in index.citations and "3139" not in index.citations


def test_sections_are_selected_before_rendering_without_numeric_key_collisions():
    config = dataset.declarations()
    section = {s["id"]: s for s in config["report"]}
    section["wording"]["key"] = "cluster_key"
    members = {s["file"]: [] for s in section.values()}
    members.update({"site/audit.parquet": [29], "site/ilal.parquet": [42], "site/dated.parquet": [29],
                    "site/theme-lists.parquet": [29], "site/lists.parquet": [42],
                    "themes": [{"group_id": 29, "cluster_key": 42, "cluster_id": "c29-292100"},
                               {"group_id": 29, "cluster_key": 43, "cluster_id": "c29-54500"}]})
    select = section_selector({"sections": config}, members)

    def ids(items):
        return {row["id"] for row in items}

    assert ids(select("report", 29, 42)[0]) == {"audit", "ilal", "lists"}
    assert ids(select("report", 29, 43)[0]) == {"audit"}
    assert select("report", 42, 100) == ([], "")
    declared, nested = select("report", 29, directory=True)
    assert ids(declared) == {"audit", "ilal", "theme-lists"}
    assert json.loads(nested) == {"ilal": [[42, "c29-292100"]]}


def test_all_finding_sentences_are_sourced_and_every_case_is_reachable(tmp_path):
    renderer = Pages(tmp_path)
    series = tmp_path / "empty.parquet"
    pq.write_table(pa.table({"finding_id": []}), series)
    findings.pages(renderer, paths.REPORTS_DIR, series, "main", "../dataset")
    html = unescape((tmp_path / "findings/index.html").read_text())
    assert "Technical report" not in html
    for key, answer in findings.PLAIN.items():
        assert re.search(rf'id="?{key}"?[ >]', html) and answer["answer"] in html and answer["limit"] in html
        assert answer["facts"] and all(slug in findings.LINKS for slug, _ in answer["facts"])
    # Each answer comes before its limit, and the limit before the links to the evidence.
    assert html.index(findings.PLAIN["critics"]["answer"]) < html.index(findings.PLAIN["critics"]["limit"]) < html.index("The evidence", html.index(findings.PLAIN["critics"]["limit"]))
    # A plain-words opening fails the build when its report stops saying what it quotes.
    try:
        findings.case_pages(renderer, paths.REPORTS_DIR / "cases", {}, "main",
                            {"fly": {"facts": ["a number the report never gives"], "text": "x"}})
    except ValueError as error:
        assert "cases/fly" in str(error)
    else:
        raise AssertionError("an unsourced fact passed")
    findings.pages(renderer, paths.REPORTS_DIR, series, "main", "../dataset", "https://example.org/paper")
    assert "https://example.org/paper" in (tmp_path / "findings/index.html").read_text()
    cases = paths.REPORTS_DIR / "cases"
    findings.case_pages(renderer, cases, {}, "main")
    for path in cases.glob("*.md"):
        assert (tmp_path / "cases" / path.stem / "index.html").exists()
    assert "cannot flag" in (tmp_path / "cases/fitr/index.html").read_text()
    assert "tree.svg" in (tmp_path / "cases/aisha_marital_age/index.html").read_text()
    # Every catalogue case opens in plain words; the worked cases and the method pages open in their own.
    own = {"innama_al_amal", "man_kadhaba", "borrowing", "replication", "README", "nafi_file", "su_dives", "ozgur_night_raid",
           "shoemaker_urwa", "raid_and_urayna", "nafi_file_expectations", "disputes_expectations"}
    assert set(findings.case_leads(cases)) == {path.stem for path in cases.glob("*.md")} - own
    assert "<h2>In plain words</h2>" in (tmp_path / "cases/fly/index.html").read_text()
    with (cases / "data/compiler_witnesses.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if "(r6659)" in r["compiler"]]
    assert sum(r["post hoc"] == "cannot flag" for r in rows) == 56         # 27 of them in Juynboll's study (enc)
    assert all(r["post hoc"] in ("cannot flag", "no_reading") for r in rows)


def test_case_claim_is_counted_once_per_saying_even_with_multiple_versions(tmp_path):
    class Sink:
        def evidence(self, name, key, items, key_column):
            assert name == "studies" and key_column == "cluster_key"
            emitted[key] = items

    emitted = {}
    (tmp_path / "site").mkdir()
    (tmp_path / "cases").mkdir()
    row = dict(slug="sample", title="Example", groups=[1], version_ids=[4, 5],
               claims=[dict(kind="hub", outcome="agree")])
    (tmp_path / "cases/catalogue.jsonl").write_text(json.dumps(row))
    members = defaultdict(list, {4: [(11, "c1-4")], 5: [(11, "c1-4")]})
    studies.cases(tmp_path, members, Sink())
    assert emitted[11]["sample"]["counts"] == {"hub/agree": 1}
    assert json.loads((tmp_path / "site/cases.json").read_text())["sample"]["sayings"] == ["c1-4"]


def test_wording_gold_uses_all_carriers():
    entry = next(e for e in gold.entries() if e["id"] == "mashhur-al-muslim")
    assert len(entry["carriers"]) == 4 and "c218-900" in entry["carriers"]
    assert entry["cluster_id"] == "c218-1000"
    assert re.search(r"fame|famous", entry["disagreement"])


def test_theme_only_narrator_routes_keep_the_original_urls(tmp_path):
    from itibar.site import theme_routes, vocab

    people = list(map(json.loads, theme_routes.INDEX.read_text().splitlines()))
    assert len({person["id"] for person in people}) == len(people) == 306
    person = next(p for p in people if p["id"] == 11518)
    assert 1341 in person["groups"]
    folder = Pages(tmp_path).page("narrators/11518", "theme_narrator.html", person["name"],
                                  person=person, level=vocab.level(person["rank"]), declared=[], lazy=True)
    html = (folder / "index.html").read_text()
    assert "reports/1341/" in html and "by meaning" in html and "by wording" in html


def test_english_note_tracks_the_pinned_edition():
    assert not dataset.english_note({})
    note = dataset.english_note({"saying_english": {
        "saying_opening": {"items": 1200, "current": 1199},
        "saying_text": {"items": 917, "current": 917},
    }})
    assert "1,199 of 1,200" in note and "917 of 917" in note
    # Model names belong in the translation tables and the method's AI section, not in the reader's notes.
    assert not any(name in note for name in ("DeepSeek", "Ember", "GPT", "Claude"))


MODEL_NAMES = re.compile(r"claude|codex|gpt-|deepseek|ember|sonnet|opus|haiku|openai|anthropic|opencode", re.I)


def _words(markdown):
    text = re.sub(r"\]\([^)]*\)", "]", markdown)
    return len([w for w in re.findall(r"\S+", text) if re.search(r"\w", w)])


def _ai_section(markdown):
    return markdown.split("## How AI was used", 1)[1].split("\n## ", 1)[0]


def test_method_page_is_plain_and_shares_its_ai_section_with_the_definitions():
    method = (paths.ROOT / "docs" / "method.md").read_text(encoding="utf-8")
    methods = (paths.ROOT / "docs" / "METHODS.md").read_text(encoding="utf-8")
    assert _ai_section(method) == _ai_section(methods)
    prose = re.sub(r"\]\([^)]*\)", "]", method)
    assert not re.search(r"\bD\d{1,3}\b|\bPR \d|`|\bκ|_[a-z]", prose), "no decision codes, PR numbers, paths or variables"
    assert 1000 <= _words(method) <= 1200
    # Model names appear on the site only in the method page's AI section.
    assert not MODEL_NAMES.search(method.replace(_ai_section(method), ""))


def test_readme_is_short_and_names_no_models():
    readme = (paths.ROOT / "README.md").read_text(encoding="utf-8")
    assert _words(readme) < 1000
    assert not MODEL_NAMES.search(readme)
    for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", readme):
        if not target.startswith(("http://", "https://")):
            assert (paths.ROOT / target).exists(), target


def test_method_and_residue_pages_render(tmp_path):
    pages = Pages(tmp_path)
    method = (paths.ROOT / "docs" / "method.md").read_text(encoding="utf-8")
    from itibar.site.pages import markdown
    from pathlib import PurePosixPath
    html = str(markdown(method.split("\n", 1)[1], PurePosixPath("docs"), "../"))
    assert 'href="../residue/"' in html and 'href="../gold/"' in html
    assert "https://github.com/haseeb-crescent/itibar/blob/main/docs/METHODS.md" in html
    assert "https://github.com/haseeb-crescent/itibar/blob/main/reports/audit_external.md" in html
    folder = pages.page("residue", "residue.html", "Where the two grades differ",
                        report="https://github.com/haseeb-crescent/itibar/blob/main/reports/residue.md")
    page = (folder / "index.html").read_text()
    assert "blob/main/reports/residue.md" in page and "5,774 of the 20,282" in page
    residue = (paths.REPORTS_DIR / "residue.md").read_text(encoding="utf-8")
    for fact in ("**5,774 of 20,282 groups disagree** (28.5%)", "| aggregation | 2,612 |", "| chain | 88 |",
                 "| substance | 3,074 |", "| total | 5,774 | 100% | 3,281 | 2,493 |"):
        assert fact in residue, f"the residue page quotes {fact!r}: update residue.html"


def _manifest(files):
    return {"itibar_commit": "0" * 40, "files": sorted(files, key=lambda f: f["file"])}


def _file(name, size, **more):
    return {"file": name, "bytes": size, "sha256": "0" * 64, "grain": "A row", "decision": "", **more}


def test_wording_scores_are_published_without_the_folder_they_were_written_in(tmp_path):
    src, target = tmp_path / "scores.json", tmp_path / "published.json"
    scores = {"run": "/home/someone/itibar/out/wording2/run_held_out", "strict": False, "note": "«كذا»"}
    src.write_text(json.dumps(scores, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    publish.stage_scores(src, target, "wording2/run_held_out/scores.json", publish.sha256(src))
    assert target.read_text(encoding="utf-8") == src.read_text(encoding="utf-8").replace("/home/someone/itibar/out/", "")
    with pytest.raises(ValueError, match="changed"):
        publish.stage_scores(src, target, "wording2/run_held_out/scores.json", "0" * 64)


def test_front_page_keeps_tables_and_gives_crowded_folders_one_entry():
    table = {"rows": 9, "columns": {"group_id": {"type": "int64", "meaning": "The theme"}}}
    batches = [_file(f"climb/v2/receipts/a/a-{n:04}.jsonl", 10, rows=2) for n in range(40)]
    files = [*batches, _file("climb/v2/receipts/a/all.jsonl", 2_000_000, rows=80), _file("records.parquet", 100, **table),
             _file("stages/s0/records.parquet", 100, **table), _file("stages/s1/records.parquet", 100, **table),
             _file("stages/s1/notes.json", 5), _file("figures/one.csv", 10, rows=3), _file("records.index", 1)]
    page = publish.card(_manifest(files))
    assert re.findall(r"(?m)^### `(.*)`$", page) == [
        "climb/v2/receipts/a/", "climb/v2/receipts/a/all.jsonl", "figures/one.csv", "records.parquet", "stages/"]
    assert "Files: 40 · rows: 80 · bytes: 400." in page and "Files: 3 · rows: 18 · bytes: 205." in page
    assert page.count("| `group_id` | The theme |") == 1
    wide = {f"column_{n}": {"type": "int64", "meaning": "x" * 60} for n in range(8000)}
    with pytest.raises(ValueError, match="front page"):
        publish.card(_manifest([_file("wide.parquet", 100, rows=1, columns=wide)]))


def test_front_page_stays_under_half_a_megabyte(tmp_path):
    """Hugging Face refuses a longer page, and only when a release is uploaded. The committed files are most of the
    release's files; the stage and variant tables below stand for those a full run writes."""
    files = [publish.stat(src, rel, None, {}) for rel, src in publish.entries(tmp_path, set())]
    assert len(files) > 1000
    columns = {f"column_{n}": {"type": "int64", "meaning": f"column {n}"} for n in range(60)}
    files += [_file(f"{root}/{run}/{name}.parquet", 5_000_000, rows=1000, columns=columns)
              for root in publish.RERUNS for run in range(14) for name in ("chains", "nodes", "units")]
    page = publish.card(_manifest(files))
    assert len(page.encode("utf-8")) < 500_000
    listed = publish.card_entries(_manifest(files)["files"])
    assert sorted(f["file"] for group in listed.values() for f in group) == sorted(f["file"] for f in files)
    for folder in publish.RERUNS | publish.BATCHES:
        assert f"### `{folder}/`" in page, f"no crowded folder {folder}: drop its description"


def test_sayings_that_share_a_book_number_keep_one_order(tmp_path):
    row = {"title_en": "A saying", "opening": "", "kappa_all": 1, "n_chains": 1, "rule_v2_ibn_hajar": None,
           "number_class": None, "companions": 0}
    book = {"id": 1, "name": "كتاب", "tasnif_no": 1}
    tied = [(30, 7), (10, 7), (20, 7), (40, 6)]

    def listed(order):
        con = duckdb.connect()
        con.execute("CREATE TABLE members (book_id INT, group_id INT, id INT, no_inbook INT)")
        con.executemany("INSERT INTO members VALUES (1, ?, ?, 5)", order)
        corpus = SimpleNamespace(con=con, books={1: book}, cases=[], topic_tree=lambda: [], people={},
                                 book=lambda b: ("The Book", "Kitāb", "كتاب", "al-Muḥaddith"))
        Pages(tmp_path).browse(corpus, {g: row for g, _ in order}, {}, {}, {})
        html = (tmp_path / "browse/collections/1/index.html").read_text()
        return [int(g) for g in re.findall(r"reports/(\d+)/", html)]

    assert listed(tied) == listed(tied[::-1]) == [40, 10, 20, 30]
