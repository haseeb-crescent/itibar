"""Vault enforcement and read-only data helpers for the open hunt.

Locked vault rule (from PROMPT.md):
    Lock every theme where zlib.crc32(str(group_id).encode()) % 5 == 0.
    That is 4,078 of 20,745 themes and 109,459 chains.

All exploratory code MUST use `is_open_group` / `open_group_ids()` so that
vault themes are never inspected before a pre-committed, logged vault opening.
"""
from __future__ import annotations

import os
import pathlib
import zlib
from typing import Iterable

ITIBAR_ROOT = pathlib.Path("/Users/hasee/dev/itibar")
WORKTREE_ROOT = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt")
HUNT_ROOT = WORKTREE_ROOT / "hunt"
LOCAL_DIR = HUNT_ROOT / "local"
LOCAL_DIR.mkdir(parents=True, exist_ok=True)


def is_vault_group(group_id: int | str) -> bool:
    """Return True if group_id belongs to the locked 20% vault."""
    if group_id is None:
        return False
    return (zlib.crc32(str(int(group_id)).encode()) % 5) == 0


def is_open_group(group_id: int | str) -> bool:
    """Return True if group_id is in the 80% open exploration split."""
    if group_id is None:
        return False
    return not is_vault_group(group_id)


def assert_vault_unlocked(reason: str | None = None) -> None:
    """Guardrail: prevent accidental vault reads unless explicitly unlocked."""
    if os.environ.get("HUNT_ALLOW_VAULT") != "1":
        raise PermissionError(
            "Vault access blocked! Set HUNT_ALLOW_VAULT=1 ONLY after committing "
            "a pre-registered claim and falsification criterion in hunt/VAULT_LOG.md."
        )


def data_path(rel: str) -> pathlib.Path:
    """Resolve a read-only path inside the main ~/dev/itibar checkout."""
    p = ITIBAR_ROOT / rel
    if not p.exists():
        raise FileNotFoundError(f"Expected read-only data file missing: {p}")
    return p


def build_vault_table_parquet() -> pathlib.Path:
    """Create a small lookup parquet (group_id, in_vault) in hunt/local/ for DuckDB joins."""
    out = LOCAL_DIR / "group_vault_split.parquet"
    if out.exists():
        return out
    import duckdb
    import pyarrow as pa
    import pyarrow.parquet as pq

    con = duckdb.connect()
    gids = [
        int(r[0])
        for r in con.execute(
            f"SELECT DISTINCT id FROM '{data_path('data/parquet/meaning_groups.parquet')}' ORDER BY id"
        ).fetchall()
    ]
    # Also include any group_ids appearing in texts/chains just in case
    extra = [
        int(r[0])
        for r in con.execute(
            f"""
            SELECT DISTINCT group_id FROM '{data_path('out/texts.parquet')}' WHERE group_id IS NOT NULL
            UNION
            SELECT DISTINCT group_id FROM '{data_path('out/chains.parquet')}' WHERE group_id IS NOT NULL
            """
        ).fetchall()
    ]
    all_gids = sorted(set(gids) | set(extra))
    in_vault = [is_vault_group(g) for g in all_gids]
    tbl = pa.table({"group_id": pa.array(all_gids, type=pa.int64()), "in_vault": pa.array(in_vault, type=pa.bool_())})
    pq.write_table(tbl, out)
    return out
