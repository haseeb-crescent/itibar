"""Vault-safe data helpers for hunt/trees/.

Strictly enforces the locked 20% vault:
    zlib.crc32(str(group_id).encode()) % 5 == 0  (4,078 of 20,745 themes).

Reads:
  - Read-only corpus files from ~/dev/itibar
  - Read-only prebuilt files from /Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local
Writes:
  - Exclusively inside hunt/trees/local/ (gitignored)
"""
from __future__ import annotations

import os
import pathlib
import zlib
import numpy as np
import duckdb

ITIBAR_ROOT = pathlib.Path("/Users/hasee/dev/itibar")
OPEN_HUNT_LOCAL = pathlib.Path("/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt/hunt/local")
TREES_ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCAL_DIR = TREES_ROOT / "local"
FIG_DIR = TREES_ROOT / "figures"
LOCAL_DIR.mkdir(parents=True, exist_ok=True)
FIG_DIR.mkdir(parents=True, exist_ok=True)

# 8 surviving whole early authors used in reports/answer_key.md
WHOLE_AUTHORS = [6659, 1012, 6805, 3585, 4533, 4698, 5049, 488]


def is_vault_group(group_id: int | str) -> bool:
    if group_id is None:
        return False
    return (zlib.crc32(str(int(group_id)).encode()) % 5) == 0


def is_open_group(group_id: int | str) -> bool:
    if group_id is None:
        return False
    return not is_vault_group(group_id)


def assert_vault_unlocked() -> None:
    if os.environ.get("TREES_ALLOW_VAULT") != "1":
        raise PermissionError(
            "Vault access blocked! Set TREES_ALLOW_VAULT=1 ONLY after committing "
            "a pre-registered claim and falsification criterion in hunt/trees/VAULT_LOG.md."
        )


def data_path(rel: str) -> pathlib.Path:
    p = ITIBAR_ROOT / rel
    if not p.exists():
        raise FileNotFoundError(f"Expected read-only data file missing: {p}")
    return p


def vault_split_parquet() -> pathlib.Path:
    p = OPEN_HUNT_LOCAL / "group_vault_split.parquet"
    if p.exists():
        return p
    raise FileNotFoundError(f"Missing vault split table at {p}")


def get_con(threads: int = 4, include_vault: bool = False) -> duckdb.DuckDBPyConnection:
    if include_vault:
        assert_vault_unlocked()
    con = duckdb.connect()
    con.execute(f"PRAGMA threads={min(threads, 4)}")
    split_pq = vault_split_parquet()
    con.execute(f"CREATE VIEW vault_split AS SELECT * FROM '{split_pq}'")
    con.execute(f"CREATE VIEW books AS SELECT * FROM '{data_path('out/books.parquet')}'")
    con.execute(f"CREATE VIEW rawis AS SELECT * FROM '{data_path('data/parquet/rawis.parquet')}'")
    con.execute(f"CREATE VIEW narrators AS SELECT * FROM '{data_path('out/narrators.parquet')}'")
    con.execute(f"CREATE VIEW narrator_links AS SELECT * FROM '{data_path('out/narrator_links.parquet')}'")
    con.execute(f"CREATE VIEW meaning_groups AS SELECT * FROM '{data_path('data/parquet/meaning_groups.parquet')}'")
    con.execute(f"CREATE VIEW sanad_rawis AS SELECT * FROM '{data_path('data/parquet/sanad_rawis.parquet')}'")
    con.execute(f"CREATE VIEW words AS SELECT * FROM '{data_path('out/words.parquet')}'")
    con.execute(f"CREATE VIEW sites AS SELECT * FROM '{data_path('out/sites.parquet')}'")

    # Open-split views (strictly 80% open themes)
    for name, rel in [
        ("texts_open", "out/texts.parquet"),
        ("chains_open", "out/chains.parquet"),
        ("units_open", "out/units.parquet"),
        ("net_chains_open", "out/network_units/chains.parquet"),
    ]:
        con.execute(
            f"""
            CREATE VIEW {name} AS
            SELECT t.*
            FROM '{data_path(rel)}' t
            JOIN vault_split v ON t.group_id = v.group_id
            WHERE NOT v.in_vault
            """
        )

    # Ilal views filtered to open themes
    con.execute(
        f"""
        CREATE VIEW ilal_links_open AS
        SELECT l.*
        FROM '{data_path('out/ilal/links.parquet')}' l
        JOIN vault_split v ON l.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )
    con.execute(f"CREATE VIEW ilal_verdicts AS SELECT * FROM '{data_path('out/ilal/verdicts.parquet')}'")
    con.execute(
        f"""
        CREATE VIEW ilal_vchains_open AS
        SELECT vc.*
        FROM '{data_path('out/ilal/version_chains.parquet')}' vc
        JOIN vault_split v ON vc.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )

    if include_vault:
        for name, rel in [
            ("texts_vault", "out/texts.parquet"),
            ("chains_vault", "out/chains.parquet"),
            ("units_vault", "out/units.parquet"),
            ("net_chains_vault", "out/network_units/chains.parquet"),
        ]:
            con.execute(
                f"""
                CREATE VIEW {name} AS
                SELECT t.*
                FROM '{data_path(rel)}' t
                JOIN vault_split v ON t.group_id = v.group_id
                WHERE v.in_vault
                """
            )
        con.execute(
            f"""
            CREATE VIEW ilal_links_vault AS
            SELECT l.*
            FROM '{data_path('out/ilal/links.parquet')}' l
            JOIN vault_split v ON l.group_id = v.group_id
            WHERE v.in_vault
            """
        )
        con.execute(
            f"""
            CREATE VIEW ilal_vchains_vault AS
            SELECT vc.*
            FROM '{data_path('out/ilal/version_chains.parquet')}' vc
            JOIN vault_split v ON vc.group_id = v.group_id
            WHERE v.in_vault
            """
        )
    return con


def theme_cluster_bootstrap(
    theme_ids: np.ndarray,
    values: np.ndarray,
    weights: np.ndarray | None = None,
    n_boot: int = 1000,
    seed: int = 42,
) -> tuple[float, float, float, float, int]:
    """Compute exact theme-clustered mean, SE, and 95% CI by resampling whole group_ids.

    Returns: (point_estimate, se, ci_low, ci_high, n_themes)
    """
    theme_ids = np.asarray(theme_ids)
    values = np.asarray(values, dtype=np.float64)
    if weights is None:
        weights = np.ones_like(values, dtype=np.float64)
    else:
        weights = np.asarray(weights, dtype=np.float64)

    # Aggregate sums per theme
    uniq, inv = np.unique(theme_ids, return_inverse=True)
    n_themes = len(uniq)
    if n_themes == 0:
        return (float("nan"), float("nan"), float("nan"), float("nan"), 0)
    num_t = np.bincount(inv, weights=values * weights, minlength=n_themes)
    den_t = np.bincount(inv, weights=weights, minlength=n_themes)
    point = float(num_t.sum() / max(den_t.sum(), 1e-12))
    if n_themes == 1:
        return (point, float("nan"), point, point, 1)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_themes, size=(n_boot, n_themes))
    b_num = num_t[idx].sum(axis=1)
    b_den = den_t[idx].sum(axis=1)
    b_est = b_num / np.maximum(b_den, 1e-12)
    se = float(np.std(b_est, ddof=1))
    lo, hi = np.percentile(b_est, [2.5, 97.5])
    return (point, se, float(lo), float(hi), int(n_themes))


def theme_equal_bootstrap(
    theme_ids: np.ndarray,
    values: np.ndarray,
    n_boot: int = 1000,
    seed: int = 42,
) -> tuple[float, float, float, float, int]:
    """Equal-weight-per-theme mean and theme-clustered bootstrap CI."""
    theme_ids = np.asarray(theme_ids)
    values = np.asarray(values, dtype=np.float64)
    uniq, inv = np.unique(theme_ids, return_inverse=True)
    n_themes = len(uniq)
    if n_themes == 0:
        return (float("nan"), float("nan"), float("nan"), float("nan"), 0)
    sum_t = np.bincount(inv, weights=values, minlength=n_themes)
    cnt_t = np.bincount(inv, minlength=n_themes)
    means_t = sum_t / np.maximum(cnt_t, 1)
    point = float(means_t.mean())
    if n_themes == 1:
        return (point, float("nan"), point, point, 1)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_themes, size=(n_boot, n_themes))
    b_est = means_t[idx].mean(axis=1)
    se = float(np.std(b_est, ddof=1))
    lo, hi = np.percentile(b_est, [2.5, 97.5])
    return (point, se, float(lo), float(hi), int(n_themes))
