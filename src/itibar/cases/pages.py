"""Check physical page locators against the local shelf, without retaining extracted text."""

import argparse
import subprocess
from pathlib import Path

from itibar.cases.catalogue import episodes


def is_pdf(path):
    """By the file's own first bytes: one file on the shelf arrived without an extension (`p18`)."""
    with path.open("rb") as f:
        return f.read(5) == b"%PDF-"


def check_claim(text, claim):
    if not text.strip():
        raise ValueError("no searchable text on this page")
    phrase = claim.get("quote")
    if phrase is not None:
        words = phrase.split()
        if not 1 <= len(words) <= 10:
            raise ValueError("expected a short phrase")
        # Preserve letters, punctuation and case. Ignore layout whitespace only.
        if " ".join(words) not in " ".join(text.split()):
            raise ValueError("phrase absent from cited page")


def verify(shelf, study):
    checked = set()
    count = quotes = 0
    for entries in episodes().values():
        for d, episode in entries:
            if study not in ("catalogue", d["study"]):
                continue
            if d["file"] is None:
                print(f"{d['study']}: skipped, read from {d['access']}, so there is no PDF to check")
                continue
            checked.add(d["study"])
            for claim in episode["claims"]:
                source = claim.get("file", episode.get("file", d["file"]))
                path = (shelf / source).resolve(strict=True)
                if not path.is_relative_to(shelf.resolve()) or not is_pdf(path):
                    raise ValueError(f"Invalid shelf path for {d['study']}")
                page = str(claim["page"])
                result = subprocess.run(
                    ["pdftotext", "-layout", "-f", page, "-l", page, str(path), "-"],
                    capture_output=True,
                    check=True,
                    encoding="utf-8",
                )
                try:
                    check_claim(result.stdout, claim)
                except ValueError as exc:
                    raise ValueError(f"{d['study']} · {source} · PDF p. {page} · {exc}") from exc
                count += 1
                quotes += int("quote" in claim)
    if not checked:
        raise ValueError(f"No catalogue encoding for {study}")
    return len(checked), count, quotes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shelf", type=Path)
    parser.add_argument("study", nargs="?", default="catalogue")
    args = parser.parse_args()
    n, claims, quotes = verify(args.shelf, args.study)
    print(f"{n} studies, {claims} page references, {quotes} quotations checked")
