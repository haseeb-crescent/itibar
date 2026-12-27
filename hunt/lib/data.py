"""Shared constants and fast DuckDB/PyArrow loaders for the open split."""
from __future__ import annotations

import duckdb
import pathlib
from hunt.lib.vault import LOCAL_DIR, assert_vault_unlocked, build_vault_table_parquet, data_path


def get_con(threads: int = 4) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection limited to <=4 threads with open-split views registered."""
    con = duckdb.connect()
    con.execute(f"PRAGMA threads={min(threads, 4)}")
    split_pq = build_vault_table_parquet()
    con.execute(f"CREATE VIEW vault_split AS SELECT * FROM '{split_pq}'")
    con.execute(f"CREATE VIEW books AS SELECT * FROM '{data_path('out/books.parquet')}'")
    con.execute(f"CREATE VIEW rawis AS SELECT * FROM '{data_path('data/parquet/rawis.parquet')}'")
    con.execute(f"CREATE VIEW narrators AS SELECT * FROM '{data_path('out/narrators.parquet')}'")
    con.execute(f"CREATE VIEW meaning_groups AS SELECT * FROM '{data_path('data/parquet/meaning_groups.parquet')}'")
    con.execute(f"CREATE VIEW topics AS SELECT * FROM '{data_path('data/parquet/topics.parquet')}'")

    # Strictly open-split views (80% of themes; vault excluded!)
    con.execute(
        f"""
        CREATE VIEW texts_open AS
        SELECT t.*
        FROM '{data_path('out/texts.parquet')}' t
        JOIN vault_split v ON t.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )
    con.execute(
        f"""
        CREATE VIEW chains_open AS
        SELECT c.*
        FROM '{data_path('out/chains.parquet')}' c
        JOIN vault_split v ON c.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )
    con.execute(
        f"""
        CREATE VIEW net_chains_open AS
        SELECT nc.*
        FROM '{data_path('out/network_units/chains.parquet')}' nc
        JOIN vault_split v ON nc.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )
    con.execute(
        f"""
        CREATE VIEW units_open AS
        SELECT u.*
        FROM '{data_path('out/units.parquet')}' u
        JOIN vault_split v ON u.group_id = v.group_id
        WHERE NOT v.in_vault
        """
    )
    con.execute(f"CREATE VIEW sanad_rawis AS SELECT * FROM '{data_path('data/parquet/sanad_rawis.parquet')}'")
    con.execute(f"CREATE VIEW words AS SELECT * FROM '{data_path('out/words.parquet')}'")
    con.execute(f"CREATE VIEW sites AS SELECT * FROM '{data_path('out/sites.parquet')}'")
    return con


def get_vault_con(threads: int = 4) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection with vault views registered. Requires HUNT_ALLOW_VAULT=1."""
    assert_vault_unlocked()
    con = get_con(threads=threads)
    con.execute(
        f"""
        CREATE VIEW texts_vault AS
        SELECT t.*
        FROM '{data_path('out/texts.parquet')}' t
        JOIN vault_split v ON t.group_id = v.group_id
        WHERE v.in_vault
        """
    )
    con.execute(
        f"""
        CREATE VIEW chains_vault AS
        SELECT c.*
        FROM '{data_path('out/chains.parquet')}' c
        JOIN vault_split v ON c.group_id = v.group_id
        WHERE v.in_vault
        """
    )
    con.execute(
        f"""
        CREATE VIEW net_chains_vault AS
        SELECT nc.*
        FROM '{data_path('out/network_units/chains.parquet')}' nc
        JOIN vault_split v ON nc.group_id = v.group_id
        WHERE v.in_vault
        """
    )
    con.execute(
        f"""
        CREATE VIEW units_vault AS
        SELECT u.*
        FROM '{data_path('out/units.parquet')}' u
        JOIN vault_split v ON u.group_id = v.group_id
        WHERE v.in_vault
        """
    )
    return con
