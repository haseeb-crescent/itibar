"""Package existing outputs. Upload only a verified release from a clean tree."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

import duckdb
import pyarrow.parquet as pq
from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
from huggingface_hub.errors import EntryNotFoundError

from itibar import paths
from itibar.site import dataset
from itibar.site.features import stage_sections
from itibar.site.findings import table as findings_table
from itibar.site.pages import REPOSITORY
from itibar.site.presentation import Presentation, split_navigation
from itibar.site.repack import index, repack

BUCKETS = {"network_units", "cases", "lists", "translations", "standard_numbers", "sayings", "network", "text", "wording", "wording2", "critics", "stages", "identity",
           "identity_audit", "audit_external", "ilal", "climb"}
KEYS = {
    **{f"sayings/{name}.parquet": "cluster_key" for name in ("index", "records", "chains", "nodes", "edges")},
    "records.parquet": "group_id", "chains.parquet": "group_id", "texts.parquet": "group_id",
    "units.parquet": "group_id", "nodes.parquet": "group_id", "edges.parquet": "group_id",
    "narrators.parquet": "rawi_id", "verdicts.parquet": "group_id",
    "identity/cards.parquet": "rawi_id", "identity/links.parquet": "rawi_id",
}
REQUIRED = {
    *(f"translations/{name}.parquet" for name in (
        "saying_opening", "saying_text", "saying_deepseek", "saying_ember", "saying_retries",
        "saying_corrections", "agreement", "checks")),
    "standard_numbers.parquet", "sayings/index.parquet", "cases/catalogue.jsonl", "lists/entries.jsonl",
    "network_units/units.parquet", "network_units/tightened_chronology_units.parquet",
    "ilal/links.parquet", "ilal/version_chains.parquet", "climb/v2/frame.parquet",
    *(f"climb/v2/{task}-results.jsonl" for task in ("a-dev", "a-held", "b-pilot", "b-sealed")),
    "records.parquet", "chains.parquet", "nodes.parquet", "edges.parquet", "words.parquet",
    "narrators.parquet", "narrator_links.parquet", "books.parquet", "verdicts.parquet",
    "unnamed_tops.parquet", "source_template.parquet", "texts.parquet", "units.parquet",
    "sites.parquet", "coverage.parquet", "morph.parquet", "matn_tokens.parquet", "matn_vocab.parquet",
    "chains_extra.parquet", "versions_extra.parquet", "wording2/nodes.parquet",
    "wording2/entries.parquet", "wording2/telling.parquet", "identity/cards.parquet",
    "identity/teachers_students.parquet", "audit_external/link_comparisons.jsonl", "audit_external/impact.jsonl",
}
GRAIN = {
    "standard_numbers": ("Source record and edition citation or unmatched reason", "D249"),
    "records": ("Meaning group", "D105, D107–D123"),
    "chains": ("Recorded chain", "D97–D105, D123"),
    "narrators": ("Narrator in the bundle census", "D97–D105"),
    "narrator_links": ("Teacher and student pair in the corpus", "D97–D105"),
    "nodes": ("Node in a report’s transmission graph", "D97–D105, D123"),
    "edges": ("Directed link in a report’s transmission graph", "D97–D105, D123"),
    "books": ("Book and its dated compiler", "D107–D108"),
    "words": ("Transmission word at a position in a recorded chain", "D97–D105"),
    "unnamed_tops": ("Chain with an unnamed person at its companion end", "PR 6 §1"),
    "source_template": ("Chain and decomposition of its recorded grade", "PR 7 §1"),
    "verdicts": ("Quoted critic’s claim and its comparison with the corpus", "PR 7 §4–5"),
    "texts": ("Version or block in a book record", "D124–D133"),
    "units": ("Version and companion assignment within a text cluster", "D134–D136"),
    "sites": ("Aligned version at a place with differing readings", "D137–D140, D157, D176"),
    "coverage": ("Aligned version and its covered span", "D137–D140, D157"),
    "morph": ("Word type with morphology, roots, and lemmas", "D131"),
    "matn_tokens": ("Hadith with token identifiers for wording overlap", "PR 5"),
    "matn_vocab": ("Token and its inverse document frequency", "PR 5"),
    "chains_extra": ("Supplemental decoded chain or attempt for an unparsed source record", "D185–D191, D200"),
    "versions_extra": ("Supplemental block attributed to the decoded chains", "D185–D191, D200"),
}
FAMILIES = {
    "sayings": ("Saying (C) or companion report (R), keyed within a theme", "D250–D257"),
    "network_units": ("Saying or companion report at dated cutoffs, route or comparison", "D227–D229"),
    "cases": ("Study episode, encoded claim or compiler witness", "D218–D221, D230–D231"),
    "lists": ("List entry with confirmed themes and supported wording bundle", "D45, D257"),
    "figures": ("Published figure observation or summary", "D226"),
    "reports": ("Supporting report table or score", "D226"),
    "network": ("Network measurement or comparison described by the table name", "D106–D121"),
    "critics": ("Claim, candidate, or scored critic’s comparison described by the table name", "PR 7 §4–5"),
    "stages": ("Report or chain under the named cumulative correction", "PRs 5–6"),
    "wording": ("Wording and transmission measurement described by the table name", "D158–D173"),
    "wording2": ("Round-two wording measurement described by the table name", "D174–D184"),
    "identity": ("Dictionary entry, cited relationship, or corpus link described by the table name", "D192–D207"),
    "identity_audit": ("Audit receipt after the identity revisions", "D200–D207"),
    "audit_external": ("Al-Mizzī entry, occurrence, route comparison, or scratch bundle", "D185–D191"),
    "ilal": ("Critic’s case, version, name, or corpus link described by the table name", "D208–D217"),
    "climb": ("Saying, transmission, or family described by the table name", "D232–D248"),
    "translations": ("Reading or comparison by source and kind", "D101–D102, D122, D258"),
    "site": ("Keyed display input projected from the release, or navigation asset", "D222–D224"),
}
FIELDS = {
    "cluster_key": "Numeric saying key. Join to sayings/index.parquet for the theme and URL",
    "group_id": "Source meaning-group identifier, the key of records.parquet",
    "rawi_id": "Narrator identifier in the source corpus",
    "sanad_id": "Recorded chain identifier in the source corpus",
    "hadith_id": "Numbered record identifier in the source corpus",
    "version_id": "Hadith identifier multiplied by 100, plus the block number",
    "report_id": "Companion-specific textual report within a cluster",
    "site_id": "Position of an aligned difference within a text cluster and alignment level",
    "cluster_id": "Cluster of textually related versions",
    "reading_id": "Reading number within a site. Zero is the alignment’s reference reading",
    "entry_id": "Dictionary entry identifier, joining the identity tables",
    "page": "Physical page identifier in the cited Shamela edition",
    "citation": "Citation in the printed edition with a link to its Shamela page",
    "reading_raw": "Reading as transcribed in the book, including vowel marks when present",
    "reading_cmp": "Reading normalized for comparison",
    "confidence": "Confidence category of the specific link or decoding method",
    "n_chains": "Count of chains in the scope of the row",
    "raw": "Text as written by the source",
    "payload": "JSON-encoded, keyed viewing data, including the source fields used by the reader",
}

# The dataset's front page. Hugging Face refused it at 1.28 MB, with an entry for every file, and has accepted 0.57 MB.
CARD_LIMIT = 500_000
SMALL_FILE, MANY_FILES = 1_000_000, 30
# The same tables built again for every stage or variant: one entry for the whole folder.
RERUNS = {
    "network/variants": "The network tables built again under each variant in `config/structure.yaml`, one folder for each",
    "stages": "Chains and records after each cumulative correction in `config/stages/`, one folder for each stage",
    "wording2/run_development/variants": "The development run’s tables built again under each changed setting, one folder for each",
    "wording2/run_held_out/variants": "The held-out run’s tables built again under each changed setting, one folder for each",
}
# What the folders of many small files hold. A folder not named here keeps its files' own description.
BATCHES = {
    "climb/repair/labels": "Saved reading batches from the climb study’s repair, with the gold set and the agreement between readers",
    "climb/v2": "The climb study’s samples, reader checks, results and summaries. Its larger files have their own entries",
    "climb/v2/receipts/a": "Saved reading batches from study A of the climb study, one file for each batch",
    "climb/v2/receipts/b": "Saved reading batches from study B of the climb study, one file for each batch",
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(paths.ROOT), *args], text=True).strip()


def sha256(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


def entries(out, declared_buckets):
    for root in sorted(out.iterdir()):
        if root.is_file() and root.suffix == ".parquet":
            yield root.name, root
        elif root.is_dir() and root.name in (BUCKETS | declared_buckets) - {"cases", "lists", "translations", "standard_numbers"}:
            for file in sorted(root.rglob("*")):
                rel = file.relative_to(out)
                if rel.parts[:2] == ("climb", "v2") and file.name not in {
                        "frame.parquet", "people.parquet", "a-dev.jsonl", "a-held.jsonl",
                        "b-pilot.jsonl", "b-sealed.jsonl", "dev.jsonl", "held.jsonl"}:
                    continue
                if ("scratch" not in rel.parts and file.is_file()
                        and file.suffix in {".parquet", ".jsonl", ".json"}):
                    yield rel.as_posix(), file
    # Only committed measurement files. Exclude PDFs, catalogue caches, translations
    # in progress and the external edition texts.
    folders = {
        "translations": "translations", "reports/cases/data": "cases", "reports/lists": "lists",
        "reports/ilal/tests": "ilal/registered", "labels/climb/v2": "climb/v2",
        "labels/climb/repair": "climb/repair/labels", "reports/climb": "climb/tables",
        "reports/wording2": "wording2/tables", "figures": "figures",
    }
    tracked = set(git("ls-files", "--", *folders).splitlines())
    for folder, prefix in folders.items():
        for file in sorted((paths.ROOT / folder).rglob("*")):
            if file.relative_to(paths.ROOT).as_posix() not in tracked:
                continue
            if file.suffix in {".json", ".jsonl", ".parquet", ".csv"} and file.is_file():
                name = file.relative_to(paths.ROOT / folder)
                if prefix == "climb/v2" and re.search(r"-\d{4}\.jsonl$", file.name):
                    name = Path("receipts") / file.name.split("-")[0] / name
                yield f"{prefix}/{name}", file
    for file in sorted(paths.REPORTS_DIR.glob("*.csv")):
        yield f"reports/{file.name}", file
    for file in sorted((paths.REPORTS_DIR / "ilal").glob("*.json")):
        yield "ilal/" + file.name, file
    yield "site/theme_routes.jsonl", paths.CONFIG_DIR / "theme_routes.jsonl"
    yield "cases/borrowing.json", paths.REPORTS_DIR / "cases/borrowing.json"
    yield "lists/confirmed.csv", paths.ROOT / "lists/confirmed.csv"
    yield "lists/candidates.csv", paths.ROOT / "lists/candidates.csv"


def stat(file, rel, source, provenance):
    suffix = file.suffix
    category = rel.split("/")[0]
    grain, decision = FAMILIES.get(category, GRAIN.get(file.stem, ("Stored pipeline row", "")))
    result = {"file": rel, "bytes": file.stat().st_size, "sha256": sha256(file),
              "grain": grain, "decision": decision}
    if suffix == ".parquet":
        parquet = pq.ParquetFile(file)
        result["rows"] = parquet.metadata.num_rows
        result["columns"] = {
            field.name: {"type": str(field.type), "meaning": FIELDS.get(field.name, field.name.replace("_", " "))}
            for field in parquet.schema_arrow
        }
    elif suffix == ".csv":
        import csv
        with file.open(encoding="utf-8", newline="") as stream:
            result["rows"] = max(0, sum(1 for _ in csv.reader(stream)) - 1)
    elif suffix == ".jsonl":
        with file.open("rb") as stream:
            result["rows"] = sum(1 for line in stream if line.strip())
    if source:
        result["source"] = provenance[rel]
    if category == "translations" and suffix == ".parquet" and "model" in result["columns"]:
        result["models"] = sorted(set(pq.read_table(file, columns=["model"])["model"].to_pylist()) - {None, ""})
    return result


def card_entries(files):
    """(name, files) for each entry on the front page: a table on its own, or a folder and what it stands for."""
    files = [f for f in files if not f["file"].endswith((".index", ".index.json"))]
    small = {f["file"] for f in files if "columns" not in f and f["bytes"] < SMALL_FILE}
    crowded = {folder for folder, n in Counter(str(PurePosixPath(name).parent) for name in small).items()
               if n > MANY_FILES}
    listed = defaultdict(list)
    for file in files:
        name, parent = file["file"], str(PurePosixPath(file["file"]).parent)
        folder = next((root for root in RERUNS if name.startswith(root + "/")), None)
        if folder is None and name in small and parent in crowded:
            folder = parent
        listed[f"{folder}/" if folder else name].append(file)
    return listed


def card(manifest):
    intro = f"""---
license: cc-by-4.0
pretty_name: Itibar Hadith Transmission
tags:
- hadith
- network-analysis
- arabic
---

# Itibar: hadith transmission

Itibar measures how each hadith reached the collections. For every saying it merges the recorded
chains of narrators into one graph, counts the independent lines that share no narrator, names
the narrators every line passes through, and works out the grade the classical rules give from
the narrators' ratings, with every step recorded. It follows fixed rules and issues no verdicts
of its own. [The method](https://haseeb-crescent.github.io/itibar/method/) explains how it works,
how it was tested and what it cannot show, and
[the full definitions]({REPOSITORY}/blob/main/docs/METHODS.md) cover every table below.

## Sayings and themes

A saying is one wording: the versions inside a theme grouped by their words. A theme groups
sayings by meaning, as the source database does. Counting by saying can split a hadith and hide
lines, and counting by theme can join different texts, so read the saying's count as a floor and
the theme's as a ceiling. A wording on the classical lists is counted over all the sayings that
carry it.

## Where to start

- `sayings/index.parquet`: one row per saying, with its page address and paired counts.
- `sayings/records.parquet`: the measures and their receipts for each saying (unit C) and for
  each companion's report within it (unit R), joined on `unit_id`.
- `records.parquet`: the same for themes. Join the chains and graphs by `group_id`.
- Use `version_id` for wordings, `rawi_id` for the narrator census and identity cards, and
  `entry_id` for the classical dictionaries. The supplemental chains are separately scoped
  proposals, and the audit files keep their own denominators.
- The critics' case files keep their registered tables in `ilal/registered/`, the rerun in
  `ilal/tests/` and the cell comparisons in `ilal/rebuild.json`. The climb study's saved batches
  are under `climb/v2/receipts/`, by study.
- [The machine-readable manifest](manifest.json) lists every file with its row count, SHA-256
  checksum and upstream provenance, and the columns of every Parquet table.

## English

{dataset.english_note(manifest)}
`translations/` holds the selected saying readings, the first-pass alternatives, retries,
corrections and the comparison of the readings (`agreement.parquet`). Each machine reading keeps
its source and producer in its own columns, and
[the method](https://haseeb-crescent.github.io/itibar/method/#how-ai-was-used) says how AI was used.
Human translations come from HadeethEnc.com and keep its attribution and terms.

## Source, licence and citation

The tables are derived from [the Hadith Knowledge Graph (al-Jami’) by emadjumaah](https://huggingface.co/datasets/emadjumaah/hadith-kg),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). That database was built from
a 2017 copy of an Arabic hadith project that it does not name. The derived data use the same
licence: see [the data licence notice](DATA_LICENSE.md).
Standard numbers credit [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api/tree/df57907be35291c91ad6a6691180e22ca9920784)
(Unlicense, commit `df57907be35291c91ad6a6691180e22ca9920784`). The crosswalk
contains no edition text. Muwaṭṭaʾ citations use Sunnah.com book/hadith numbering.

Cite as Haseeb Chaudhry, *Itibar, Hadith Transmission*, Hugging Face dataset
`HacCH/itibar`. Include the dataset revision, the file or report, and
[the Itibar source commit]({REPOSITORY}/commit/{manifest['itibar_commit']}).

## Files

A folder of many small files has one entry, and so does a folder that holds the same tables again
for each stage or variant. Its row count is the sum over its files, without the JSON files, which
have none. [The manifest](manifest.json) lists each of those files, and the columns of each table.
"""
    bits = [intro]
    for name, files in card_entries(manifest["files"]).items():
        file = files[0]
        decisions = (f" Decisions {file['decision']} in [DECISIONS.md]({REPOSITORY}/blob/main/DECISIONS.md)."
                     if re.match(r"D\d", file["decision"]) else "")
        if name.endswith("/"):
            folder = name.rstrip("/")
            grain = RERUNS.get(folder) or BATCHES.get(folder, file["grain"])
            bits.append(f"\n### `{name}`\n\n{grain}.{decisions}\n"
                        f"\nFiles: {len(files)} · rows: {sum(f.get('rows', 0) for f in files)} · "
                        f"bytes: {sum(f['bytes'] for f in files)}.\n")
            continue
        bits.append(f"\n### `{name}`\n\n{file['grain']}.{decisions}\n"
                    f"\nRows: {file.get('rows', '—')} · bytes: {file['bytes']} · SHA-256: `{file['sha256']}`.\n")
        if columns := file.get("columns"):
            bits.append("\n| Column | Meaning |\n| --- | --- |\n")
            for column, col in columns.items():
                bits.append(f"| `{column}` | {col['meaning']} |\n")
    page = "".join(bits)
    if (size := len(page.encode("utf-8"))) >= CARD_LIMIT:
        raise ValueError(f"The dataset's front page is {size:,} bytes, over the {CARD_LIMIT:,} it may take. "
                         "Give the folders with the most files one entry each (RERUNS, MANY_FILES).")
    return page


def stage_keyed(src, target, key, source_hash, packing):
    """Reuse finished checks after a retry or a subsequent release."""
    cache_key = hashlib.sha256(json.dumps([src.name, key, source_hash, packing], sort_keys=True).encode()).hexdigest()
    cache = paths.ROOT / "out" / ".publish-cache"
    cache.mkdir(parents=True, exist_ok=True)
    entry = cache / cache_key
    names = [target.name, target.with_suffix(".index").name, target.with_suffix(".index.json").name]
    if not entry.is_dir():
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            packed = Path(tmp) / "verified"
            packed.mkdir()
            print(f"Repack {src.name}", flush=True)
            index(packed / target.name, repack(src, packed / target.name, key))
            if sha256(src) != source_hash:
                raise ValueError(f"{src} changed while being repacked")
            dump(packed / "checksums.json", {name: sha256(packed / name) for name in names})
            try:
                packed.rename(entry)
            except OSError:
                if not entry.is_dir():
                    raise
    checksums = dataset.load_json(entry / "checksums.json")
    for name in names:
        file = entry / name
        if sha256(file) != checksums[name]:
            raise ValueError(f"Staging cache checksum mismatch for {file}")
        shutil.copyfile(file, target.with_name(name))


def stage_scores(src, target, rel, source_hash):
    """A wording run's scores, naming their run by its place in the dataset. The stored files name the folder on the
    machine that ran them: the runs are registered and so is the code that writes it (wording/analysis.py), so the
    folder is taken out here."""
    data = src.read_bytes()
    if hashlib.sha256(data).hexdigest() != source_hash:
        raise ValueError(f"{rel} changed while being copied")
    text = data.decode("utf-8")
    run = f'"run": {json.dumps(json.loads(text)["run"], ensure_ascii=False)}'
    if text.count(run) != 1:
        raise ValueError(f"{rel} does not name its run once")
    target.write_text(text.replace(run, f'"run": {json.dumps(Path(rel).parent.as_posix())}'), encoding="utf-8")


def package(dest, *, fixture=False):
    from itibar.site.__main__ import build
    out = paths.OUT_DIR
    provenance = {name: entry for file in sorted(out.glob(".publish-sources*.json"))
                  for name, entry in dataset.load_json(file).items()}
    names = {commit: name for file in sorted(out.glob(".publish-worktrees*.json"))
             for commit, name in dataset.load_json(file).items()}
    for entry in provenance.values():
        entry["worktree"] = names.get(entry["commit"], entry["worktree"])
    packing = {name: sha256(Path(__file__).with_name(name)) for name in ("repack.py", "index_parquet.mjs")}
    config = dataset.settings()
    registered = dataset.declarations()
    if (out / "sayings/records.parquet").exists():
        for section in registered["report"]:
            if section["id"] == "wording":
                section["key"] = "cluster_key"
    declared_buckets = {section["file"].split("/")[0] for sections in registered.values()
                        for section in sections if "/" in section["file"]} - {"site", "translations", "publish"}
    sources = dict(entries(out, declared_buckets))
    if fixture:
        sources = {rel: src for rel, src in sources.items()
                   if src.is_relative_to(out) or rel.startswith("translations/")}
    else:
        for rel, detail in dataset.load_json(paths.CONFIG_DIR / "release_sources.json").items():
            if detail["commit"] != git("rev-parse", detail["commit"]):
                raise ValueError(f"Use the full producer commit for {rel}")
            sources[rel] = out / detail["worktree"] / rel
            provenance[rel] = detail
    try:
        source_head = subprocess.check_output(
            ["git", "-C", str(out.parent), "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except subprocess.CalledProcessError:
        source_head = None
    with tempfile.TemporaryDirectory(prefix=".publish-", dir=dest.parent) as tmp:
        release = Path(tmp) / "release"
        release.mkdir()
        with duckdb.connect() as con:
            for name in ("nodes", "edges"):
                if f"{name}.parquet" in sources:
                    continue
                glob = str(out / "bundles" / name / "**" / "*.parquet")
                relation = con.read_parquet(glob, hive_partitioning=False)
                flat = Path(tmp) / f"{name}.parquet"
                relation.write_parquet(str(flat), compression="zstd")
                sources[flat.name] = flat
        if not fixture and (missing := REQUIRED - sources.keys()):
            raise ValueError("Missing release outputs:\n" + "\n".join(sorted(missing)))
        publish_keys = {**KEYS, **{
            section["file"]: section["key"] for sections in registered.values() for section in sections
        }}
        source_details = {}
        for rel, src in sorted(sources.items()):
            target = release / dataset.safe_path(rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            raw_hash = sha256(src)
            if rel in provenance and provenance[rel]["sha256"] != raw_hash:
                raise ValueError(f"{rel} has changed since its provenance check")
            committed = src.is_relative_to(paths.ROOT) and not src.is_relative_to(out)
            source_details[rel] = provenance.get(rel, {
                "worktree": "publishing checkout" if committed else "source checkout",
                "sha256": raw_hash, "checkout_commit": git("rev-parse", "HEAD") if committed else source_head})
            if rel in publish_keys:
                stage_keyed(src, target, publish_keys[rel], raw_hash, packing)
            elif rel.startswith(("wording/", "wording2/")) and src.name == "scores.json":
                stage_scores(src, target, rel, raw_hash)
            else:
                shutil.copyfile(src, target)
                if raw_hash != sha256(target):
                    raise ValueError(f"{rel} changed while being copied")
        publication = Presentation(release)
        try:
            build(Path(tmp) / "navigation", publication=publication)
        finally:
            publication.close()
        split_navigation(release)
        stage_sections(release, paths.PARQUET_DIR)
        # The Pages job needs only key membership, never full evidence tables.
        availability = {}
        for sections in registered.values():
            for section in sections:
                file, key = section["file"], section["key"]
                if (release / file).exists():
                    availability[file] = sorted(set(pq.read_table(release / file, columns=[key])[key].to_pylist()))
        if (release / "sayings/index.parquet").exists():
            availability["themes"] = pq.read_table(release / "sayings/index.parquet",
                columns=["group_id", "cluster_key", "cluster_id"]).to_pylist()
        dump(release / "site/availability.json", availability)
        findings_table(release)
        for sections in registered.values():
            for section in sections:
                file = section["file"]
                if not (release / file).is_file():
                    if fixture:
                        continue
                    raise ValueError(f"Missing declared section file: {file}")
                if not (release / file).with_suffix(".index.json").is_file():
                    raise ValueError(f"Section {section['id']} needs a key index for {file}")
                columns = pq.ParquetFile(release / file).schema_arrow.names
                expected = {section["key"], *(column["field"] for column in section.get("columns", []))}
                if missing := expected - set(columns):
                    raise ValueError(f"Section {section['id']} names missing columns {sorted(missing)}")
        runtime = {"sections": {kind: [s for s in sections if (release / s["file"]).is_file()]
                                for kind, sections in registered.items()},
                   "files": {p.relative_to(release).as_posix().replace(".index.json", ".parquet"):
                             p.relative_to(release).as_posix() for p in sorted(release.rglob("*.index.json"))}}
        dump(release / "site/runtime.json", runtime)
        shutil.copyfile(paths.ROOT / "DATA_LICENSE.md", release / "DATA_LICENSE.md")
        decisions = re.findall(r"(?m)^\*\*D(\d+)(?:\.| ·)", (paths.ROOT / "DECISIONS.md").read_text(encoding="utf-8"))
        manifest = {"format": 1, "dataset": config["dataset"], "itibar_commit": git("rev-parse", "HEAD"),
                    "decision_range": f"D1–D{max(map(int, decisions))}", "packing": packing, "files": []}
        for file in sorted(release.rglob("*")):
            if file.is_file():
                rel = file.relative_to(release).as_posix()
                entry = stat(file, rel, sources.get(rel), source_details)
                if rel in publish_keys:
                    entry["key"] = publish_keys[rel]
                manifest["files"].append(entry)
        if not fixture:
            from itibar.saying_english import sources as english_sources
            manifest["saying_english"] = english_sources(root=release / "translations")[1]
        dump(release / "manifest.json", manifest)
        (release / "README.md").write_text(card(manifest), encoding="utf-8")
        if dest.exists():
            if not (dest / "manifest.json").is_file():
                raise ValueError(f"{dest} is not a publication staging directory")
            dest.rename(Path(tmp) / "previous")
        try:
            release.rename(dest)
        except OSError:
            previous = Path(tmp) / "previous"
            if previous.exists():
                previous.rename(dest)
            raise
    return manifest


def clean_commit():
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise SystemExit("Publication requires a clean Git tree.")
    return git("rev-parse", "HEAD")


def upload(dest, manifest):
    if clean_commit() != manifest["itibar_commit"]:
        raise SystemExit("The Git commit changed during publication.")
    repository = manifest["dataset"]
    api = HfApi()
    info = api.repo_info(repository, repo_type="dataset")
    if info.private or info.gated:
        raise ValueError(f"{repository} must be public and ungated")
    try:
        previous = dataset.load_json(Path(hf_hub_download(repository, "manifest.json", repo_type="dataset", revision=info.sha)))
    except EntryNotFoundError:
        previous = {"files": []}
    old = {entry["file"]: entry["sha256"] for entry in previous["files"]}
    changed = [entry["file"] for entry in manifest["files"] if old.get(entry["file"]) != entry["sha256"]]
    initial_catalog = "site/sections.json" not in {item.rfilename for item in info.siblings}
    if changed or previous != manifest or initial_catalog:
        ops = [CommitOperationAdd(path_or_fileobj=dest / name, path_in_repo=name)
               for name in [*changed, "manifest.json", "README.md"]]
        if initial_catalog:
            ops.append(CommitOperationAdd(path_or_fileobj=b'{"format":1,"sections":{}}\n',
                                          path_in_repo="site/sections.json"))
        result = api.create_commit(repository, repo_type="dataset", operations=ops,
                                   parent_commit=info.sha, commit_message=f"Itibar {manifest['itibar_commit'][:12]}")
        revision = result.oid
    else:
        revision = info.sha
    tags = [dataset.settings()["release_tag"]]
    existing = {tag.name: tag.target_commit for tag in api.list_repo_refs(repository, repo_type="dataset").tags}
    for tag in tags:
        if tag in existing and existing[tag] != revision:
            raise ValueError(f"Dataset tag {tag} already points to {existing[tag]}")
        if tag not in existing:
            api.create_tag(repository, tag=tag, revision=revision, repo_type="dataset")
    return revision


def publish_sections(revision):
    """Expose a declaration whose data already exists at an immutable revision."""
    pin = dataset.settings()
    if not pin["revision"] or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Both the base site and the added section data need immutable dataset commits.")
    repository = pin["dataset"]
    def runtime(commit):
        return dataset.load_json(Path(hf_hub_download(repository, "site/runtime.json", repo_type="dataset", revision=commit)))
    base, additions = runtime(pin["revision"]), runtime(revision)
    base_ids = {item["id"] for sections in base["sections"].values() for item in sections}
    registry = {"format": 1, "base": pin["revision"], "revision": revision, "sections": {}, "files": {}}
    for kind, sections in additions["sections"].items():
        registry["sections"][kind] = [item for item in sections if item["id"] not in base_ids]
        for item in registry["sections"][kind]:
            name = item["file"]
            if name in base["files"]:
                raise ValueError(f"Give added evidence a new file path: {name}")
            registry["files"][name] = additions["files"][name]
    if not registry["files"]:
        raise ValueError("The revision contains no added section declarations.")
    api = HfApi()
    head = api.repo_info(repository, repo_type="dataset").sha
    content = json.dumps(registry, ensure_ascii=False, sort_keys=True).encode("utf-8")
    operation = CommitOperationAdd(path_or_fileobj=content, path_in_repo="site/sections.json")
    return api.create_commit(repository, repo_type="dataset", operations=[operation], parent_commit=head,
                             commit_message=f"Declare additional evidence for {pin['revision'][:12]}").oid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="stage and verify without uploading")
    parser.add_argument("--fixture", action="store_true", help="stage partial fixture data without uploading")
    parser.add_argument("--sections-from", help="declare new sections for the pinned site from this dataset SHA")
    parser.add_argument("--dest", type=Path, default=paths.OUT_DIR / "publish")
    args = parser.parse_args()
    if args.sections_from:
        clean_commit()
        print(f"Published section catalog {publish_sections(args.sections_from)}")
        return
    args.dest = args.dest.resolve()
    if not args.prepare and not args.fixture:
        clean_commit()
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    manifest = package(args.dest, fixture=args.fixture)
    print(f"{len(manifest['files'])} files staged under {args.dest}")
    if not args.prepare and not args.fixture:
        print(f"Published Hugging Face revision {upload(args.dest, manifest)}")


if __name__ == "__main__":
    main()
