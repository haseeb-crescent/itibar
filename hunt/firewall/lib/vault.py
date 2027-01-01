"""Vault and external-book holdout enforcement for the firewall-map hunt.

Two independent locks are enforced before any exploratory code runs:
  1. `itibar` Vault (20%): themes where zlib.crc32(str(group_id).encode()) % 5 == 0.
     Locked unless HUNT_ALLOW_VAULT=1 (only after committing pre-registered claims).
  2. External Book Holdout (50%): sections where
       zlib.crc32(f"{book_key}::{section_id}".encode("utf-8")) % 2 == 0
     Locked unless HUNT_ALLOW_EXT_HOLDOUT=1 (opened ONCE after pre-registered claims).

Read-only data paths:
  - ~/dev/itibar (never written to)
  - /Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local/ (first hunt caches, read-only)
  - <this worktree>/hunt/local/ (new downloads & caches, git-ignored)
"""
from __future__ import annotations

import os
import pathlib
import zlib

ITIBAR_ROOT = pathlib.Path("/Users/hasee/dev/itibar")
OPEN_HUNT_LOCAL = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local")
FIREWALL_DIR = pathlib.Path(__file__).resolve().parents[1]
WORKTREE_ROOT = FIREWALL_DIR.parents[1]
LOCAL_DIR = WORKTREE_ROOT / "hunt" / "local"
EXT_DIR = LOCAL_DIR / "external"
CACHE_DIR = LOCAL_DIR / "firewall_cache"
LOCAL_DIR.mkdir(parents=True, exist_ok=True)
EXT_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def is_vault_group(group_id: int | str | None) -> bool:
    """Return True if an itibar group_id is in the locked 20% vault."""
    if group_id is None:
        return False
    return (zlib.crc32(str(int(group_id)).encode("utf-8")) % 5) == 0


def is_open_group(group_id: int | str | None) -> bool:
    """Return True if an itibar group_id is in the 80% open split."""
    if group_id is None:
        return False
    return not is_vault_group(group_id)


def is_ext_holdout(book_key: str, section_id: str | int) -> bool:
    """Return True if an external book section is in the locked 50% holdout.

    Pre-committed rule:
        zlib.crc32(f"{book_key}::{section_id}".encode("utf-8")) % 2 == 0 -> LOCKED HOLDOUT
        == 1 -> OPEN EXPLORATION
    """
    key = f"{book_key}::{section_id}".encode("utf-8")
    return (zlib.crc32(key) % 2) == 0


def is_ext_open(book_key: str, section_id: str | int) -> bool:
    """Return True if an external book section is in the 50% open exploration half."""
    return not is_ext_holdout(book_key, section_id)


def assert_vault_unlocked() -> None:
    if os.environ.get("HUNT_ALLOW_VAULT") != "1":
        raise PermissionError(
            "itibar Vault access blocked! Set HUNT_ALLOW_VAULT=1 ONLY after committing "
            "pre-registered claims and falsification criteria in hunt/firewall/VAULT_LOG.md."
        )


def assert_ext_holdout_unlocked() -> None:
    if os.environ.get("HUNT_ALLOW_EXT_HOLDOUT") != "1":
        raise PermissionError(
            "External book holdout access blocked! Set HUNT_ALLOW_EXT_HOLDOUT=1 ONLY after "
            "committing pre-registered claims and falsification criteria in hunt/firewall/VAULT_LOG.md."
        )


def data_path(rel: str) -> pathlib.Path:
    p = ITIBAR_ROOT / rel
    if not p.exists():
        raise FileNotFoundError(f"Expected read-only data file missing: {p}")
    return p


def vault_split_parquet() -> pathlib.Path:
    """Reuse open-hunt's prebuilt group_vault_split.parquet if present, else build in local."""
    existing = OPEN_HUNT_LOCAL / "group_vault_split.parquet"
    if existing.exists():
        return existing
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
            f"""
            SELECT DISTINCT id FROM '{data_path('data/parquet/meaning_groups.parquet')}'
            UNION
            SELECT DISTINCT group_id FROM '{data_path('out/texts.parquet')}' WHERE group_id IS NOT NULL
            UNION
            SELECT DISTINCT group_id FROM '{data_path('out/chains.parquet')}' WHERE group_id IS NOT NULL
            """
        ).fetchall()
    ]
    gids = sorted(set(gids))
    tbl = pa.table({
        "group_id": pa.array(gids, type=pa.int64()),
        "in_vault": pa.array([is_vault_group(g) for g in gids], type=pa.bool_()),
    })
    pq.write_table(tbl, out)
    return out
