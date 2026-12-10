"""Project independently extracted evidence onto high-confidence corpus links."""

from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

from itibar import paths


class ClassicalEvidence:
    def __init__(self, directory: Path = paths.OUT_DIR / "identity"):
        self.edges: dict[tuple[int, int], set[str]] = defaultdict(set)
        self.names: dict[tuple[tuple[str, ...], int], set[str]] = defaultdict(set)
        self.cards = {}
        if not (directory / "cards.parquet").exists():
            return
        ids = defaultdict(set)
        for batch in pq.ParquetFile(directory / "links.parquet").iter_batches(columns=[
            "entry_id", "rawi_id", "confidence",
        ]):
            for row in batch.to_pylist():
                if row["confidence"] == "high" and row["rawi_id"] is not None:
                    ids[row["entry_id"]].add(row["rawi_id"])
        ids = {eid: next(iter(rawis)) for eid, rawis in ids.items() if len(rawis) == 1}
        for batch in pq.ParquetFile(directory / "names.parquet").iter_batches(columns=["entry_id", "key", "citation"]):
            for row in batch.to_pylist():
                if rawi := ids.get(row["entry_id"]):
                    self.names[tuple(row["key"].split()), rawi].add(row["citation"])
        for batch in pq.ParquetFile(directory / "teachers_students.parquet").iter_batches(
            columns=["student", "teacher", "citation"],
        ):
            for row in batch.to_pylist():
                student, teacher = ids.get(row["student"]), ids.get(row["teacher"])
                if student and teacher and student != teacher:
                    self.edges[student, teacher].add(row["citation"])
        self.cards = {row["rawi_id"]: row["biographies"] for row in pq.read_table(
            directory / "cards.parquet",
        ).to_pylist() if row["biographies"]}

    def receipts(self, rawi, key, student, teacher):
        return sorted(self.names.get((key, rawi), set()) |
                      self.edges.get((student, rawi), set()) |
                      self.edges.get((rawi, teacher), set()))
