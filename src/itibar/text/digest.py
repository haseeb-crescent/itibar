"""Is the text layer reproducible? (3b step 0, DECISIONS D158)

A fresh `make text` on another machine did not reproduce 4 of the 2,997 sampled label keys (PR 16). The causes were
float sums over Python string sets (their order changes with the per-process hash seed) and an order-dependent merge
test in the clustering, and a BLAS float matrix product in the families (its summation order differs between machines
and thread counts). This module rebuilds the layer into a directory of its own, under a chosen hash seed and worker
count, and digests its outputs two ways:

  bytes     sha256 of each file as written (two builds on one machine must agree byte for byte)
  content   sha256 of each table's Arrow IPC stream (the data and schema, not the Parquet encoding), which is what a
            build on another machine, with the same locked dependencies, must reproduce

`python -m itibar.text.digest rebuild DIR [--workers N] [--hashseed S]`, `... digest DIR`, `... check DIR` (against
tests/fixture/text_digest.json, the fixture's committed content digest; `--write` rewrites it), and `... twice DIR`
(two builds, DIR/a with one worker and hash seed 1 and DIR/b with every core and hash seed 271828, compared byte for
byte; `make text-repro` runs it on the corpus). tests/test_reproducible.py builds the fixture twice and runs both checks in CI, on Linux, against the digest
committed from a Mac."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import paths

OUTPUTS = ("texts.parquet", "morph.parquet", "units.parquet", "sites.parquet", "coverage.parquet",
           "quote_moves.parquet")
MODULES = ("versions", "morph", "units", "align")
UPSTREAM = ("chains.parquet", "network/chains.parquet")
GOLDEN = paths.FIXTURE_DIR / "text_digest.json"


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def content_digest(path: Path) -> str:
    """The table's data and schema as an Arrow IPC stream (one batch per row group as read; the stream is
    rewritten with a fixed chunking so the Parquet file's row groups do not enter)."""
    t = pq.read_table(path)
    t = t.replace_schema_metadata(None).combine_chunks()
    sink = pa.BufferOutputStream()
    with pa.ipc.new_stream(sink, t.schema) as w:
        for b in t.to_batches(max_chunksize=1 << 16):
            w.write_batch(b)
    return hashlib.sha256(sink.getvalue().to_pybytes()).hexdigest()


def digest(out_dir: Path) -> dict:
    out_dir = Path(out_dir)
    return {name: {"bytes": file_digest(out_dir / name), "content": content_digest(out_dir / name),
                   "rows": pq.read_metadata(out_dir / name).num_rows}
            for name in OUTPUTS if (out_dir / name).exists()}


def rebuild(out_dir: Path, workers: int | None = None, hashseed: int | None = None, upstream: Path | None = None,
            parquet_dir: Path | None = None) -> dict:
    """The text layer (versions, morph, units, align) into out_dir, each module a fresh process with the given hash
    seed and worker count. Its inputs from earlier stages (chains.parquet, network/chains.parquet) are linked from
    `upstream` (default: the current OUT_DIR)."""
    out_dir = Path(out_dir)
    upstream = Path(upstream or paths.OUT_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    for rel in UPSTREAM:
        dst = out_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            dst.symlink_to((upstream / rel).resolve())
    env = dict(os.environ, ITIBAR_OUT_DIR=str(out_dir))
    if parquet_dir is not None:
        env["ITIBAR_PARQUET_DIR"] = str(parquet_dir)
    if hashseed is not None:
        env["PYTHONHASHSEED"] = str(hashseed)
    for m in MODULES:
        code = f"from itibar.text import {m} as M; M.build(workers={workers!r})"
        subprocess.run([sys.executable, "-c", code], env=env, check=True, stdout=subprocess.DEVNULL)
    return digest(out_dir)


def compare(a: dict, b: dict, key: str) -> list[str]:
    """Names of the outputs whose `key` digest differs (or that one side lacks)."""
    return sorted(n for n in set(a) | set(b) if (a.get(n) or {}).get(key) != (b.get(n) or {}).get(key))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="itibar.text.digest")
    ap.add_argument("cmd", choices=["rebuild", "digest", "check", "twice"])
    ap.add_argument("dir", type=Path)
    ap.add_argument("--workers", type=int)
    ap.add_argument("--hashseed", type=int)
    ap.add_argument("--write", action="store_true", help="check: rewrite the committed digest instead")
    a = ap.parse_args(argv)
    if a.cmd == "rebuild":
        print(json.dumps(rebuild(a.dir, a.workers, a.hashseed), indent=1))
    elif a.cmd == "twice":
        da = rebuild(a.dir / "a", workers=1, hashseed=1)
        db = rebuild(a.dir / "b", workers=a.workers or os.cpu_count(), hashseed=271828)
        bad = compare(da, db, "bytes")
        print(json.dumps({"a": da, "b": db, "differ": bad}, indent=1))
        if bad:
            sys.exit(1)
    elif a.cmd == "digest":
        print(json.dumps(digest(a.dir), indent=1))
    else:
        got = {n: {"content": d["content"], "rows": d["rows"]} for n, d in digest(a.dir).items()}
        if a.write:
            GOLDEN.write_text(json.dumps(got, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            print(f"wrote {GOLDEN}")
            return
        want = json.loads(GOLDEN.read_text(encoding="utf-8"))
        bad = compare(want, got, "content")
        print(json.dumps({"differ": bad}, indent=1))
        if bad:
            sys.exit(1)


if __name__ == "__main__":
    main()
