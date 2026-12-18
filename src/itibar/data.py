"""`make data`: fetch hadith-kg.db (pinned revision, verified digest) and convert
its tables to Parquet. The SQLite file is opened read-only + immutable, so not
even a -wal/-shm sidecar is written next to it."""

from __future__ import annotations

import hashlib
import sqlite3
import sys
import time
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import config, paths

BATCH = 250_000

_SQL_TO_ARROW = {
    "INTEGER": pa.int64(),
    "TEXT": pa.string(),
    "REAL": pa.float64(),
    "BLOB": pa.binary(),
}


def sha256(path: Path, bufsize: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(bufsize):
            h.update(chunk)
    return h.hexdigest()


def download() -> Path:
    cfg = config.load("source")["huggingface"]
    dest = paths.SOURCE_DB
    if not dest.exists():
        from huggingface_hub import hf_hub_download

        paths.DATA_DIR.mkdir(parents=True, exist_ok=True)
        print(f"downloading {cfg['repo_id']}/{cfg['filename']} @ {cfg['revision'][:10]} ...")
        got = hf_hub_download(
            repo_id=cfg["repo_id"],
            repo_type=cfg["repo_type"],
            filename=cfg["filename"],
            revision=cfg["revision"],
            local_dir=str(paths.DATA_DIR),
        )
        dest = Path(got)
    digest = sha256(dest)
    if digest != cfg["sha256"]:
        sys.exit(
            f"sha256 mismatch for {dest}: got {digest}, expected {cfg['sha256']}.\n"
            "Refusing to continue: the pinned input is not the file on disk."
        )
    print(f"source ok: {dest} sha256={digest[:16]}…")
    return dest


def connect_source(db: Path | None = None) -> sqlite3.Connection:
    db = db or paths.SOURCE_DB
    uri = f"file:{db.resolve()}?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True)


def _schema(con: sqlite3.Connection, table: str) -> pa.Schema:
    cols = con.execute(f"PRAGMA table_info({table})").fetchall()
    fields = []
    for _cid, name, typ, _notnull, _dflt, _pk in cols:
        fields.append(pa.field(name, _SQL_TO_ARROW.get((typ or "TEXT").upper(), pa.string())))
    return pa.schema(fields)


def convert_table(con: sqlite3.Connection, table: str, out_dir: Path) -> int:
    schema = _schema(con, table)
    names = schema.names
    out = out_dir / f"{table}.parquet"
    tmp = out.with_suffix(".parquet.tmp")
    cur = con.execute(f"SELECT {', '.join(names)} FROM {table} ORDER BY rowid" if _has_rowid(con, table)
                      else f"SELECT {', '.join(names)} FROM {table}")
    n = 0
    with pq.ParquetWriter(tmp, schema, compression="zstd") as w:
        while rows := cur.fetchmany(BATCH):
            cols = list(zip(*rows))
            arrays = [pa.array(c, type=f.type) for c, f in zip(cols, schema)]
            w.write_table(pa.Table.from_arrays(arrays, schema=schema))
            n += len(rows)
    tmp.replace(out)
    return n


def _has_rowid(con: sqlite3.Connection, table: str) -> bool:
    sql = con.execute("SELECT sql FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
    return "WITHOUT ROWID" not in sql.upper()


def convert(db: Path | None = None, out_dir: Path | None = None, tables: list[str] | None = None) -> None:
    out_dir = out_dir or paths.PARQUET_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    con = connect_source(db)
    tables = tables or config.load("source")["tables"]
    for t in tables:
        t0 = time.time()
        n = convert_table(con, t, out_dir)
        print(f"  {t:16s} {n:>10,} rows  {time.time() - t0:5.1f}s")
    con.close()
    write_derived(out_dir)
    write_duckdb(out_dir)


def write_derived(out_dir: Path) -> None:
    """Derived tables computed once from the full corpus and kept beside the
    source tables (so a sampled fixture reproduces them exactly)."""
    from itibar import load

    con = views(parquet_dir=out_dir)
    bc = load.compute_book_compilers(con)
    pq.write_table(pa.Table.from_pandas(bc, preserve_index=False), out_dir / "book_compilers.parquet",
                   compression="zstd")
    print(f"  {'book_compilers':16s} {len(bc):>10,} rows  (derived)")


def write_duckdb(parquet_dir: Path) -> Path:
    """A small DuckDB catalogue of views over the Parquet files, for ad-hoc
    querying (`duckdb data/parquet/hkg.duckdb`). Views hold absolute paths;
    `make data` regenerates the file."""
    path = parquet_dir / "hkg.duckdb"
    if path.exists():
        path.unlink()
    con = duckdb.connect(str(path))
    for p in sorted(parquet_dir.glob("*.parquet")):
        con.execute(f"CREATE VIEW {p.stem} AS SELECT * FROM read_parquet('{p.resolve().as_posix()}')")
    con.close()
    return path


def _corrected(con: duckdb.DuckDBPyConnection, table: str, key: str, at: str, edits: list[tuple], src: str) -> str:
    """SQL for `table` with the corrections' edits: ("replace", key, position, from, to) and ("insert", key, position
    of the new row, {column: value}), the rows from there on moving down by one."""
    names = [c[0] for c in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()]
    swap = " ".join(f"WHEN {key} = {k} AND {at} = {p} AND rawi_id = {a} THEN {b}"
                    for kind, k, p, *v in edits if kind == "replace" for a, b in [v])
    ins = [(k, p, v[0]) for kind, k, p, *v in edits if kind == "insert"]
    move = " ".join(f"WHEN {key} = {k} AND {at} >= {p} THEN {at} + 1" for k, p, _ in ins)
    cols = [f"CASE {swap} ELSE rawi_id END AS rawi_id" if c == "rawi_id" and swap else
            f'CASE {move} ELSE {at} END AS {at}' if c == at and move else f'"{c}"' for c in names]
    sql = f"SELECT {', '.join(cols)} FROM {src}"
    for k, p, row in ins:
        row = {key: k, at: p, **row}
        sql += " UNION ALL SELECT " + ", ".join(f"CAST({row[c]} AS BIGINT)" for c in names)
    return f"CREATE OR REPLACE VIEW {table} AS {sql}"


def _apply_corrections(con: duckdb.DuckDBPyConnection, parquet_dir: Path, chains_as: str = "sanad_rawis") -> None:
    """Correct the chains that config/chain_corrections.yaml names, where they still read as the source has them.
    `chains_as`: the view of the chains to write; another name leaves the mentions (`hadith_rawis`) alone."""
    files = {t: parquet_dir / f"{t}.parquet" for t in ("sanad_rawis", "hadith_rawis")}
    if not files["sanad_rawis"].exists():
        return
    src = {t: f"read_parquet('{p.as_posix()}')" for t, p in files.items() if p.exists()}
    chains, mentions = [], []
    for c in config.load("chain_corrections")["corrections"]:
        ids = ",".join(str(int(s)) for s in c["sanad_ids"])
        rows = con.execute(f"SELECT sanad_id, pos, rawi_id, lead(rawi_id) OVER (PARTITION BY sanad_id ORDER BY pos) "
                           f"FROM {src['sanad_rawis']} WHERE sanad_id IN ({ids}) ORDER BY 1, 2").fetchall()
        hid = int(c["hadith_id"])
        if "replace" in c:
            r = c["replace"]
            hit = [("replace", s, p, r["from"], r["to"]) for s, p, v, _ in rows if v == r["from"]]
            chains += hit
            mentions += [("replace", hid, r["seq"], r["from"], r["to"])] if hit else []
        else:
            r = c["insert"]
            hit = [("insert", s, p + 1, {"rawi_id": r["rawi_id"]}) for s, p, v, w in rows if [v, w] == r["between"]]
            chains += hit
            if hit and "hadith_rawis" in src:
                before = con.execute(f"SELECT max(seq) FROM {src['hadith_rawis']} WHERE hadith_id = {hid} "
                                     f"AND \"end\" <= {r['start']}").fetchall()[0][0]
                mentions.append(("insert", hid, before + 1,
                                 {"rawi_id": r["rawi_id"], "start": r["start"], "end": r["end"]}))
    if chains:
        con.execute(_corrected(con, chains_as, "sanad_id", "pos", chains, src["sanad_rawis"]))
    if mentions and "hadith_rawis" in src and chains_as == "sanad_rawis":
        con.execute(_corrected(con, "hadith_rawis", "hadith_id", "seq", mentions, src["hadith_rawis"]))


def chain_table(con: duckdb.DuckDBPyConnection, name: str = "sanad_rawis", parquet_dir: Path | None = None) -> None:
    """The corrected chains as the view `name`, for a reader that opens its own tables instead of `views`."""
    parquet_dir = parquet_dir or paths.PARQUET_DIR
    con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM "
                f"read_parquet('{(parquet_dir / 'sanad_rawis.parquet').as_posix()}')")
    _apply_corrections(con, parquet_dir, name)


def views(con: duckdb.DuckDBPyConnection | None = None, parquet_dir: Path | None = None,
          correct: bool = True) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB connection with one view per Parquet table, the chains as config/chain_corrections.yaml
    corrects them. `correct=False`: as the source has them."""
    parquet_dir = parquet_dir or paths.PARQUET_DIR
    con = con or duckdb.connect()
    for p in sorted(parquet_dir.glob("*.parquet")):
        con.execute(f"CREATE OR REPLACE VIEW {p.stem} AS SELECT * FROM read_parquet('{p.as_posix()}')")
    if correct:
        _apply_corrections(con, parquet_dir)
    return con


def main() -> None:
    download()
    convert()


if __name__ == "__main__":
    main()
