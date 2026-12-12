"""Sample stopped reports with lexical candidates, using independent chapter assignments.

See docs/prompts/climb_ruling_codex.md for the intake contract and limitations.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
from collections import defaultdict
from pathlib import Path

import duckdb

BOOKS = {61, 62}
TOKEN = re.compile(r"[\u0621-\u064a]+")


def tokens(text: str) -> set[str]:
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text or "")
    return set(TOKEN.findall(text))


def load_memberships(
    path: Path, manifest: Path, locations: list[tuple]
) -> tuple[dict[int, list[dict]], dict]:
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    required = ("source", "source_version", "assignment_method", "legal_chapter_method")
    if any(not isinstance(meta.get(k), str) or not meta[k].strip() for k in required):
        raise ValueError(
            "manifest must describe source, source_version, assignment_method, and legal_chapter_method"
        )
    if meta.get("independent_of_meaning_groups_and_matches") is not True:
        raise ValueError(
            "manifest must attest independent_of_meaning_groups_and_matches: true"
        )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if meta.get("membership_sha256") != digest:
        raise ValueError("manifest membership_sha256 does not match intake")
    by_record: dict[int, list[dict]] = defaultdict(list)
    chapters = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        needed = {"chapter1_id", "chapter2_id", "chapter2_name", "legal", "evidence"}
        fields = set(reader.fieldnames or [])
        record_mode = "hadith_id" in fields
        if not record_mode and not (
            {"book_id", "number_start", "number_end"} <= fields
            or {"book_id", "page_start", "page_end"} <= fields
        ):
            raise ValueError(
                "intake requires hadith_id or book_id and number or page range"
            )
        if not needed <= set(reader.fieldnames or []):
            raise ValueError(f"membership CSV needs columns {sorted(needed)}")
        for row in reader:
            if any(not row[k].strip() for k in needed):
                raise ValueError("membership fields must be nonempty")
            if row["legal"] not in {"0", "1"}:
                raise ValueError("legal must be 0 or 1")
            if record_mode:
                ids = [int(row["hadith_id"])]
            else:
                kind = "number" if "number_start" in fields else "page"
                book, start, end = (
                    int(row["book_id"]),
                    int(row[kind + "_start"]),
                    int(row[kind + "_end"]),
                )
                if start > end:
                    raise ValueError("range start exceeds end")
                ids = [
                    rid
                    for rid, bid, num, page in locations
                    if bid == book
                    and (v := num if kind == "number" else page) is not None
                    and start <= v <= end
                ]
                if not ids:
                    raise ValueError("range resolves to no records")
            chapter = row["chapter2_id"].strip()
            spec = (
                row["chapter1_id"].strip(),
                row["chapter2_name"].strip(),
                row["legal"],
            )
            if chapter in chapters and chapters[chapter] != spec:
                raise ValueError(f"inconsistent level-2 chapter {chapter}")
            chapters[chapter] = spec
            for rid in ids:
                key = (rid, chapter)
                if key in seen:
                    raise ValueError(f"duplicate membership {key}")
                seen.add(key)
                by_record[rid].append(
                    {
                        "chapter2_id": chapter,
                        "chapter2_name": spec[1],
                        "chapter1_id": spec[0],
                        "legal": spec[2] == "1",
                        "evidence": row["evidence"].strip(),
                    }
                )
    if not seen:
        raise ValueError("empty membership intake")
    return dict(by_record), meta


def development(rid: int) -> bool:
    digest = hashlib.blake2b(
        ("climb:" + str(rid)).encode(), key=b"20261208", digest_size=8
    ).digest()
    return int.from_bytes(digest, "big") % 2 == 0


def sample(
    memberships: Path,
    manifest: Path,
    parquet_dir: Path,
    output: Path,
    n: int = 600,
    seed: int = 20261208,
) -> dict:
    if n < 1:
        raise ValueError("sample size must be positive")
    con = duckdb.connect()
    locations = con.execute(
        "SELECT id, book_id, no_inbook, page_no FROM read_parquet(?)",
        [str(parquet_dir / "hadiths.parquet")],
    ).fetchall()
    member, meta = load_memberships(memberships, manifest, locations)
    rows = con.execute(
        "SELECT id, book_id, no_inbook, matn_no, nass, matn_start, matn_end, group_id "
        "FROM read_parquet(?) WHERE matn_no BETWEEN 0 AND 7",
        [str(parquet_dir / "hadiths.parquet")],
    ).fetchall()
    allids = {
        x[0]
        for x in con.execute(
            "SELECT id FROM read_parquet(?)", [str(parquet_dir / "hadiths.parquet")]
        ).fetchall()
    }
    unknown = set(member) - allids
    if unknown:
        raise ValueError(
            f"membership contains unknown hadith ids: {sorted(unknown)[:10]}"
        )
    records = {r[0]: r for r in rows if r[0] in member}

    def text(r):
        # Source offsets are not assumed to have a documented coordinate convention.
        return r[4] or ""

    prophet = defaultdict(set)
    for rid, r in records.items():
        if r[3] <= 5 and r[7] is not None and text(r).strip():
            for ch in member[rid]:
                if ch["legal"]:
                    prophet[ch["chapter2_id"]].add(rid)
    eligible = []
    for rid, r in records.items():
        if (
            r[1] not in BOOKS
            or r[3] not in (6, 7)
            or not text(r).strip()
            or not development(rid)
        ):
            continue
        chs = [
            ch
            for ch in member[rid]
            if ch["legal"]
            and len({records[x][7] for x in prophet[ch["chapter2_id"]]}) >= 3
        ]
        if chs:
            eligible.append((rid, sorted(chs, key=lambda c: c["chapter2_id"])))
    eligible.sort(key=lambda x: x[0])
    if len(eligible) < n:
        raise ValueError(
            f"only {len(eligible)} eligible stopped records with three candidates; need {n}"
        )
    chosen = random.Random(seed).sample(eligible, n)
    cache = {rid: tokens(text(r)) for rid, r in records.items()}
    packets = []
    for rid, chapters in chosen:
        # Use one chapter deterministically; membership is not inferred from any match.
        chapter = chapters[0]
        candidates = []
        for cid in prophet[chapter["chapter2_id"]]:
            union = cache[rid] | cache[cid]
            score = len(cache[rid] & cache[cid]) / len(union) if union else 0.0
            candidates.append((score, cid))
        candidates.sort(key=lambda x: (-x[0], x[1]))
        # Keep the highest scoring witness per P meaning group.
        unique = {}
        for score, cid in candidates:
            unique.setdefault(records[cid][7], (score, cid))
        candidates = list(unique.values())
        r = records[rid]

        def item(x):
            return {
                "group_id": x[7],
                "hadith_id": x[0],
                "book_id": x[1],
                "no_inbook": x[2],
                "text": text(x),
            }

        packets.append(
            {
                "stopped": item(r),
                "chapter": chapter,
                "candidates": [
                    {
                        **item(records[cid]),
                        "lexical_jaccard": score,
                        "membership_evidence": next(
                            c["evidence"]
                            for c in member[cid]
                            if c["chapter2_id"] == chapter["chapter2_id"]
                        ),
                    }
                    for score, cid in candidates[:3]
                ],
            }
        )
    output.mkdir(parents=True, exist_ok=True)
    (output / "packets.jsonl").write_text(
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in packets),
        encoding="utf-8",
    )
    info = {
        "seed": seed,
        "requested": n,
        "eligible_stopped": len(eligible),
        "sampled": len(packets),
        "books": sorted(BOOKS),
        "partition": "blake2b key=20261208, digest_size=8, climb:<hadith_id>, big endian even",
        "membership_sha256": meta["membership_sha256"],
        "selection": "uniform stopped records among those with at least three eligible candidates; lexical Jaccard ranks candidates",
    }
    (output / "sampling.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return info


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--memberships", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--parquet-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--n", type=int, default=600)
    p.add_argument("--seed", type=int, default=20261208)
    a = p.parse_args()
    print(
        json.dumps(
            sample(a.memberships, a.manifest, a.parquet_dir, a.output, a.n, a.seed),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
