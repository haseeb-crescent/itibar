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

from itibar import config
from itibar.climb.census import development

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


def sample(
    memberships: Path,
    manifest: Path,
    parquet_dir: Path,
    output: Path,
    texts_path: Path,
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
    # P witnesses have their own group chapters. The independent intake is
    # needed only on the stopped side, before choosing candidate groups.
    con.read_parquet(str(parquet_dir / "topics.parquet")).create_view("topics")
    con.read_parquet(str(parquet_dir / "hadiths.parquet")).create_view("h")
    con.read_parquet(str(texts_path)).create_view("texts")
    allowed = set(config.load("structure")["network"]["law_chapters"])
    nested = con.sql("""
          SELECT DISTINCT a.id,a.name,b.id,b.name,leaf.group_id
          FROM topics b JOIN topics a ON a.id=b.parent_id
          JOIN topics leaf ON leaf.tree_id=b.tree_id AND leaf.lft BETWEEN b.lft AND b.rgt
          WHERE a.level=1 AND b.level=2 AND leaf.group_id IS NOT NULL
          ORDER BY ALL
    """).fetchall()
    mapping = {}
    group_chapters = defaultdict(set)
    for first, name, second, title, gid in nested:
        key = str(second)
        mapping[key] = (str(first), title, name in allowed)
        group_chapters[gid].add(key)
    for entries in member.values():
        for ch in entries:
            if mapping.get(ch["chapter2_id"]) != (
                ch["chapter1_id"],
                ch["chapter2_name"],
                ch["legal"],
            ):
                raise ValueError("chapter does not agree with topics and law_chapters")
    permitted = {
        r[0]
        for r in con.sql(
            "SELECT id FROM h WHERE matn_no IN (6,7) AND book_id IN (61,62)"
        ).fetchall()
    }
    if set(member) - permitted:
        raise ValueError("intake contains records outside the two stopped strata")
    # Exclude copy-only witnesses and rank on text, without the isnad.
    rows = con.sql("""
      WITH passages AS (
        SELECT hadith_id,string_agg(raw,' ' ORDER BY version_id) passage
        FROM texts WHERE copy_of IS NULL AND kind IN ('full','partial')
        GROUP BY hadith_id)
      SELECT h.id,h.book_id,h.no_inbook,h.matn_no,p.passage,h.matn_start,h.matn_end,h.group_id
      FROM h JOIN passages p ON h.id=p.hadith_id
      WHERE h.matn_no BETWEEN 0 AND 7 ORDER BY h.id
    """).fetchall()
    records = {}
    prophet = defaultdict(set)

    def text(r):
        return r[4] or ""

    for r in rows:
        rid = r[0]
        if r[3] <= 5 and r[7] is not None and text(r).strip():
            for chapter in group_chapters[r[7]]:
                if mapping[chapter][2]:
                    prophet[chapter].add(rid)
                    records[rid] = r
        elif rid in member:
            records[rid] = r
    con.close()
    eligible_chapters = {
        ch for ch, ids in prophet.items() if len({records[x][7] for x in ids}) >= 3
    }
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
            if ch["legal"] and ch["chapter2_id"] in eligible_chapters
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
                        "membership_evidence": f"topics group {records[cid][7]} in chapter {chapter['chapter2_id']}",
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
    p.add_argument("--texts", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--n", type=int, default=600)
    p.add_argument("--seed", type=int, default=20261208)
    a = p.parse_args()
    print(
        json.dumps(
            sample(
                a.memberships, a.manifest, a.parquet_dir, a.output, a.texts, a.n, a.seed
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
