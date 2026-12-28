"""Shared DuckDB connection and exact itibar-compatible Arabic normalization helpers."""
from __future__ import annotations

import re
import duckdb
from itibar.text.normalize import (
    BLESSING_CHARS,
    COMPANION_BLESSINGS,
    DIVINE_EULOGIES,
    FUNCTION_WORDS,
    GOD,
    PROPHET_BLESSINGS,
    SALAM,
    SALAM_AFTER,
    cmp_tokens,
    normalize_text,
    tokens as itibar_tokens,
)

from hunt.firewall.lib.vault import (
    assert_vault_unlocked,
    data_path,
    vault_split_parquet,
)

# Extra Shi'i / Isma'ili / Ibadi honorifics & eulogies stripped so cross-sectarian matching
# compares actual report wording rather than sectarian honorific formulas.
_EXTRA_HONORIFICS = [
    tuple(normalize_text(p).split())
    for p in (
        "عليه السلام",
        "عليها السلام",
        "عليهما السلام",
        "عليهم السلام",
        "صلوات الله عليهم",
        "صلوات الله عليهما",
        "صلوات الله عليه واله",
        "عليه الصلاه والسلام",
        "عليهم الصلاه والسلام",
        "رحمه الله",
        "رحمهم الله",
        "رحمه الله عليه",
        "قدس سره",
        "رضي الله تعالي عنه",
        "صلي الله عليه واله الطاهرين",
    )
]
_PAREN_HONORIFIC_RE = re.compile(
    r"\(\s*(?:ع|عليه السلام|عليهم السلام|عليهما السلام|عليها السلام|ص|صلى الله عليه وآله|صلى الله عليه وسلم|رض|ره)\s*\)"
)


def norm_ar_tokens(s: str, strip_sectarian_honorifics: bool = True) -> list[str]:
    """Normalize Arabic string using exact itibar tok_cmp rules (+ optional sectarian eulogies)."""
    if not s:
        return []
    if strip_sectarian_honorifics:
        s = _PAREN_HONORIFIC_RE.sub(" ", s)
    toks = cmp_tokens(itibar_tokens(s))
    if not strip_sectarian_honorifics or not toks:
        return toks
    # Strip remaining standalone sectarian honorific sequences (e.g. عليه السلام after Abu Abd Allah / Imam names)
    out: list[str] = []
    i = 0
    n = len(toks)
    while i < n:
        matched = 0
        for seq in _EXTRA_HONORIFICS:
            L = len(seq)
            if L > matched and i + L <= n and tuple(toks[i : i + L]) == seq:
                # Preserve "فرد عليه السلام" / "رد عليه السلام" / "ليرد عليه السلام"
                if seq == ("عليه", "السلام") and i > 0 and toks[i - 1] in ("فرد", "رد", "يرد", "ليرد", "فاردد", "اردد"):
                    continue
                matched = L
        if matched:
            i += matched
        else:
            out.append(toks[i])
            i += 1
    return out


def get_con(threads: int = 4, include_vault: bool = False) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection (<=4 threads) with open-split views registered.

    If include_vault=True, requires HUNT_ALLOW_VAULT=1 and also registers *_vault views.
    """
    con = duckdb.connect()
    con.execute(f"PRAGMA threads={min(threads, 4)}")
    split_pq = vault_split_parquet()
    con.execute(f"CREATE VIEW vault_split AS SELECT * FROM '{split_pq}'")
    con.execute(f"CREATE VIEW books AS SELECT * FROM '{data_path('out/books.parquet')}'")
    con.execute(f"CREATE VIEW rawis AS SELECT * FROM '{data_path('data/parquet/rawis.parquet')}'")
    con.execute(f"CREATE VIEW narrators AS SELECT * FROM '{data_path('out/narrators.parquet')}'")
    con.execute(f"CREATE VIEW meaning_groups AS SELECT * FROM '{data_path('data/parquet/meaning_groups.parquet')}'")
    con.execute(f"CREATE VIEW topics AS SELECT * FROM '{data_path('data/parquet/topics.parquet')}'")
    con.execute(f"CREATE VIEW sanad_rawis AS SELECT * FROM '{data_path('data/parquet/sanad_rawis.parquet')}'")
    con.execute(f"CREATE VIEW words AS SELECT * FROM '{data_path('out/words.parquet')}'")
    con.execute(f"CREATE VIEW sites AS SELECT * FROM '{data_path('out/sites.parquet')}'")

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

    if include_vault:
        assert_vault_unlocked()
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
    return con
