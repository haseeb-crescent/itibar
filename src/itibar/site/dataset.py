"""The configuration and file contract shared by publishing, Pages, and the reader."""
from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

import yaml

from itibar import paths
from itibar.site import vocab

SAFE_FILE = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*")


def english_note(manifest):
    """Count page occurrences, including exact reuse. Older pins lack D258."""
    coverage = manifest.get("saying_english")
    if not coverage:
        return ""
    opening, text = coverage["saying_opening"], coverage["saying_text"]
    return (
        f"English covers {opening['current']:,} of {opening['items']:,} saying openings and "
        f"{text['current']:,} of {text['items']:,} nonempty best-chain texts, counting each page that reuses a reading. "
        "The new readings carry the model name (DeepSeek V4.1 Flash 1214, Muse Ember 1.1 Free or GPT-6.3 Astra). "
        "Machine translations are a reading aid beside the Arabic. No research number uses them."
    )


def safe_path(name):
    path = PurePosixPath(name)
    if path.as_posix() != name or not all(SAFE_FILE.fullmatch(part) for part in path.parts):
        raise ValueError(f"Invalid dataset path {name!r}")
    return path


def settings():
    config = yaml.safe_load((paths.CONFIG_DIR / "site.yaml").read_text(encoding="utf-8"))
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", config["dataset"]):
        raise ValueError("config/site.yaml must identify a Hugging Face dataset")
    revision = config["revision"]
    if revision is not None and not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("config/site.yaml revision must be an immutable Hugging Face commit SHA")
    if config.get("report_url") and not re.fullmatch(r"https?://[^\s]+", config["report_url"]):
        raise ValueError("report_url must be an HTTP(S) address")
    return config


def declarations():
    raw = yaml.safe_load((paths.CONFIG_DIR / "site_sections.yaml").read_text(encoding="utf-8"))
    glossary = {term["id"]: term["term"] for term in vocab.glossary()["terms"]}
    for kind, sections in raw.items():
        if kind not in {"report", "narrator"}:
            raise ValueError(f"Unknown page kind {kind}")
        seen = set()
        for section in sections:
            name = section["id"]
            if name in seen or not re.fullmatch(r"[a-z][a-z0-9-]*", name):
                raise ValueError(f"Invalid or duplicate section {name}")
            seen.add(name)
            safe_path(section["file"])
            if not section["file"].endswith(".parquet") or not all(
                section[field] for field in ("title", "arabic", "template", "key")
            ):
                raise ValueError(f"Incomplete section {name}")
            if section["template"] not in {"wording", "audit", "identity", "table", "ilal", "studies", "climb", "lists", "dated"}:
                raise ValueError(f"Unknown section template {section['template']!r}")
            if section["template"] == "table" and not section.get("columns"):
                raise ValueError(f"Section {name} needs display columns")
            section["glossary"] = {term: glossary[term] for term in section["glossary"]}
        sections.sort(key=lambda section: section["order"])
    return raw


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))
