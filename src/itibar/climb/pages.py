"""Use PR 28's physical page check. Pass OCR from the same scan for image-only pages."""

import re
import subprocess
import sys
from pathlib import Path

import yaml

from itibar import paths
from itibar.cases.pages import check_claim


def verify(shelf, scans):
    folder = paths.ROOT / "labels/ilal/replication/climb"
    for source in sorted(folder.glob("*.yaml")):
        study = yaml.safe_load(source.read_text())
        pdf = (shelf if study["file"].startswith("cambridge-") else scans) / study[
            "file"
        ]
        pages = {}
        for episode in study["cases"]:
            for claim in episode["claims"]:
                n = str(claim["page"])
                if n not in pages:
                    text = subprocess.check_output(
                        ["pdftotext", "-layout", "-f", n, "-l", n, str(pdf), "-"],
                        text=True,
                    )
                    if not text.strip():
                        content = pdf.with_suffix(".ocr").read_text()
                        text = re.split(
                            r"(?m)^PAGE [0-9]+$", content.split(f"PAGE {n}\n", 1)[1]
                        )[0]
                    pages[n] = text
                check_claim(pages[n], claim)
                if not re.search(
                    rf"\b{claim['printed']}\b", pages[n].replace("I", "1")
                ):
                    raise ValueError(f"Printed page missing at {source.name} {n}")
        print(source.stem, sorted(pages))


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
