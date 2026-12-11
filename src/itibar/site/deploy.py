"""Build the site from small, checksum-verified inputs at one dataset revision."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

from itibar import paths
from itibar.site import dataset, findings
from itibar.site.pages import Pages
from itibar.site.presentation import unpack


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def build(dest, local=None):
    config = dataset.settings()
    revision = config["revision"]
    if local is None and not revision:
        raise ValueError("Set config/site.yaml to the immutable commit of a Hugging Face publication first.")

    def fetch(name):
        if local is not None:
            return local / name
        return Path(hf_hub_download(config["dataset"], name, repo_type="dataset", revision=revision, token=False))

    manifest = dataset.load_json(fetch("manifest.json"))
    if manifest["format"] != 1 or manifest["dataset"] != config["dataset"]:
        raise ValueError("Unrecognized dataset manifest")
    assets = {entry["file"]: entry for entry in manifest["files"]}

    def verified(name):
        path = fetch(name)
        if digest(path) != assets[name]["sha256"]:
            raise ValueError(f"Checksum mismatch for {name}")
        return path

    dest = dest.resolve()
    if dest.exists() and any(dest.iterdir()) and not (dest / ".nojekyll").is_file():
        raise ValueError(f"{dest} contains files and is not an itibar build directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".site-build-", dir=dest.parent) as tmp:
        staging = Path(tmp) / "site"
        shutil.copytree(paths.ROOT / "site" / "assets", staging / "assets")
        renderer = Pages(staging)
        renderer.templates.globals["show_findings"] = True
        nav = pq.ParquetFile(verified("site/navigation.parquet"))
        (staging / ".nojekyll").touch()
        for batch in nav.iter_batches(batch_size=64):
            for row in batch.to_pylist():
                if row["path"] == ".nojekyll":
                    continue
                path = staging / dataset.safe_path(row["path"])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(row["content"])

        shell_count = 0
        for batch in pq.ParquetFile(verified("site/shells.parquet")).iter_batches(batch_size=512):
            for row in batch.to_pylist():
                route = row["route"]
                if not re.fullmatch(r"(?:reports|narrators)/\d+", route):
                    raise ValueError(f"Invalid shell route {route}")
                template = "report.html" if route.startswith("reports/") else "narrator.html"
                context = unpack(json.loads(row["context"]))
                if template == "report.html":
                    summary = context["glance"]
                    summary["sentences"] = summary.get("shell_sentences", summary["sentences"])
                renderer.page(route, template, row["title"], lazy=True, **context)
                shell_count += 1

        remote = f"https://huggingface.co/datasets/{config['dataset']}"
        revision_label = revision or "Local release preview"
        file_url = f"{remote}/resolve/{revision}" if revision else f"{remote}/resolve/main"
        renderer.page("downloads", "dataset.html", "Dataset", repo_url=remote, file_url=file_url,
                      revision=revision_label, manifest=manifest,
                      files=[f for f in manifest["files"] if f["file"].endswith((".parquet", ".jsonl", ".json"))
                             and not f["file"].endswith(".index.json")])
        renderer.page("evidence", "evidence.html", "Evidence rows")
        findings.pages(renderer, paths.REPORTS_DIR, verified("site/finding-series.parquet"),
                       manifest["itibar_commit"], file_url)
        (staging / "assets/dataset.json").write_text(json.dumps(
            {**config, "local": local is not None}, separators=(",", ":")), encoding="utf-8")

        if dest.exists():
            dest.rename(Path(tmp) / "previous")
        try:
            staging.rename(dest)
        except OSError:
            previous = Path(tmp) / "previous"
            if previous.exists():
                previous.rename(dest)
            raise
    return {"shells": shell_count, "dataset": config["dataset"], "revision": revision_label}
