"""Build a fast, vault-safe open-split cache in hunt/trees/local/open_texts_chains.parquet.

Strictly excludes all locked vault themes (crc32(group_id) % 5 == 0).
Runs in ~10 seconds with <=4 DuckDB threads.
"""
from __future__ import annotations

import time
import numpy as np
import pandas as pd
from hunt.trees.lib.data import LOCAL_DIR, get_con


def build_open_cache(force: bool = False, include_vault: bool = False) -> pd.DataFrame:
    out_path = LOCAL_DIR / ("vault_texts_chains.parquet" if include_vault else "open_texts_chains.parquet")
    if out_path.exists() and not force:
        return pd.read_parquet(out_path)

    t0 = time.time()
    con = get_con(4, include_vault=include_vault)
    t_view = "texts_vault" if include_vault else "texts_open"
    c_view = "chains_vault" if include_vault else "chains_open"
    u_view = "units_vault" if include_vault else "units_open"

    # Build narrator classification lookup
    rawi_df = con.execute(
        """
        SELECT
            r.id AS rawi_id,
            r.name,
            COALESCE(r.death_year, -1) AS death_year,
            COALESCE(r.birth_year, -1) AS birth_year,
            COALESCE(r.rank_no, 0) AS rank_no,
            COALESCE(r.rank, '') AS rank_txt,
            COALESCE(r.has_ikhtilat, 0) AS has_ikhtilat,
            COALESCE(r.has_tadlis, 0) AS has_tadlis,
            COALESCE(n.mudallis, FALSE) AS is_mudallis,
            COALESCE(r.iqama, '') AS iqama,
            COALESCE(r.death_place, '') AS death_place
        FROM rawis r
        LEFT JOIN narrators n ON r.id = n.rawi_id
        """
    ).fetchdf()

    def tag_rawi(row):
        txt = str(row.rank_txt)
        rnk = int(row.rank_no)
        is_thief = any(k in txt for k in ("يسرق", "سرق"))
        is_liar = (rnk == 12) or any(k in txt for k in ("كذاب", "يكذب", "وضاع", "يضع", "متهم بالكذب", "متهم بالوضع"))
        is_matruk = (rnk == 11) or ("متروك" in txt) or ("ذاهب" in txt) or ("ساقط" in txt)
        is_bad_mem = (int(row.has_ikhtilat) == 1) or any(
            k in txt for k in ("سيئ الحفظ", "سيء الحفظ", "مختلط", "يخطئ", "يهم", "كثير الغلط", "فاحش الغلط", "منكر الحديث")
        )
        is_unknown = rnk in (6, 7) or ("مجهول" in txt) or ("مقبول" in txt)
        is_mud = bool(row.is_mudallis) or int(row.has_tadlis) == 1
        is_trusted = rnk in (1, 2, 3, 4) and not (is_thief or is_liar or is_matruk)
        return is_thief, is_liar, is_matruk, is_bad_mem, is_unknown, is_mud, is_trusted

    tags = [tag_rawi(r) for r in rawi_df.itertuples(index=False)]
    rawi_df["is_thief"] = [x[0] for x in tags]
    rawi_df["is_liar"] = [x[1] for x in tags]
    rawi_df["is_matruk"] = [x[2] for x in tags]
    rawi_df["is_bad_mem"] = [x[3] for x in tags]
    rawi_df["is_unknown"] = [x[4] for x in tags]
    rawi_df["is_mud"] = [x[5] for x in tags]
    rawi_df["is_trusted"] = [x[6] for x in tags]

    rawi_meta_path = LOCAL_DIR / "rawi_meta.parquet"
    if not rawi_meta_path.exists() or force:
        rawi_df.to_parquet(rawi_meta_path, index=False)

    con.register("rawi_tags", rawi_df[["rawi_id", "death_year", "is_thief", "is_liar", "is_matruk", "is_bad_mem", "is_unknown", "is_mud", "is_trusted", "rank_no"]])

    # Pull all word-bearing texts with their primary attributed chain (if any) and chain rawi list
    df = con.execute(
        f"""
        WITH base_t AS (
            SELECT
                t.version_id,
                t.hadith_id,
                t.group_id,
                t.book_id,
                COALESCE(b.year, -1) AS book_year,
                COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
                COALESCE(CAST(b.quoting AS VARCHAR), '') AS book_quoting,
                t.no_inbook,
                t.kind,
                COALESCE(t.copy_of, -1) AS copy_of,
                t.attrib_basis,
                CASE WHEN len(t.attrib_chains) >= 1 THEN t.attrib_chains[1] ELSE -1 END AS sanad_id,
                len(t.attrib_chains) AS n_attrib_chains,
                t.tok_cmp,
                len(t.tok_cmp) AS n_words,
                CASE WHEN len(t.companions) >= 1 THEN COALESCE(TRY_CAST(t.companions[1] AS BIGINT), -1) ELSE -1 END AS text_companion
            FROM {t_view} t
            JOIN books b ON t.book_id = b.book_id
            WHERE t.group_id IS NOT NULL
              AND t.tok_cmp IS NOT NULL
              AND len(t.tok_cmp) >= 4
        ),
        chain_agg AS (
            SELECT
                sr.sanad_id,
                LIST(sr.rawi_id ORDER BY sr.pos) AS chain_rawis,
                LIST(COALESCE(rt.death_year, -1) ORDER BY sr.pos) AS chain_dys,
                BOOL_OR(COALESCE(rt.is_thief, FALSE)) AS has_thief,
                BOOL_OR(COALESCE(rt.is_liar, FALSE)) AS has_liar,
                BOOL_OR(COALESCE(rt.is_matruk, FALSE)) AS has_matruk,
                BOOL_OR(COALESCE(rt.is_bad_mem, FALSE)) AS has_bad_mem,
                BOOL_OR(COALESCE(rt.is_unknown, FALSE)) AS has_unknown,
                BOOL_OR(COALESCE(rt.is_mud, FALSE)) AS has_mudallis,
                BOOL_AND(COALESCE(rt.is_trusted, FALSE)) AS all_trusted,
                MAX(COALESCE(rt.rank_no, 0)) AS max_rawi_rank
            FROM sanad_rawis sr
            JOIN (SELECT DISTINCT sanad_id FROM base_t WHERE sanad_id > 0) s ON sr.sanad_id = s.sanad_id
            LEFT JOIN rawi_tags rt ON sr.rawi_id = rt.rawi_id
            GROUP BY sr.sanad_id
        ),
        u_map AS (
            SELECT version_id, MIN(cluster_id) AS cluster_id
            FROM {u_view}
            GROUP BY version_id
        )
        SELECT
            bt.*,
            ca.chain_rawis,
            ca.chain_dys,
            COALESCE(ca.has_thief, FALSE) AS has_thief,
            COALESCE(ca.has_liar, FALSE) AS has_liar,
            COALESCE(ca.has_matruk, FALSE) AS has_matruk,
            COALESCE(ca.has_bad_mem, FALSE) AS has_bad_mem,
            COALESCE(ca.has_unknown, FALSE) AS has_unknown,
            COALESCE(ca.has_mudallis, FALSE) AS has_mudallis,
            COALESCE(ca.all_trusted, FALSE) AS all_trusted,
            COALESCE(ca.max_rawi_rank, 0) AS max_rawi_rank,
            COALESCE(c.connected, FALSE) AS connected,
            COALESCE(c.ends_companion, FALSE) AS ends_companion,
            COALESCE(c.weakest_rank_no_full, 0) AS weakest_rank_no_full,
            COALESCE(CAST(u.cluster_id AS VARCHAR), '') AS cluster_id
        FROM base_t bt
        LEFT JOIN chain_agg ca ON bt.sanad_id = ca.sanad_id
        LEFT JOIN {c_view} c ON bt.sanad_id = c.sanad_id
        LEFT JOIN u_map u ON bt.version_id = u.version_id
        """
    ).fetchdf()

    # Extract companion (top of chain if ends_companion else text_companion)
    comps = []
    clens = []
    for cr, ec, tc in zip(df["chain_rawis"], df["ends_companion"], df["text_companion"]):
        if isinstance(cr, (list, np.ndarray)) and len(cr) > 0:
            clens.append(len(cr))
            comps.append(int(cr[-1]) if ec else int(tc))
        else:
            clens.append(0)
            comps.append(int(tc))
    df["chain_len"] = np.array(clens, dtype=np.int32)
    df["companion_id"] = np.array(comps, dtype=np.int64)

    df.to_parquet(out_path, index=False)
    print(f"Built {out_path.name}: {len(df):,} rows across {df['group_id'].nunique():,} themes in {time.time()-t0:.1f}s")
    print("Narrator tag counts in rawis:")
    for col in ["is_thief", "is_liar", "is_matruk", "is_bad_mem", "is_unknown", "is_mud", "is_trusted"]:
        print(f"  {col:12s}: {int(rawi_df[col].sum()):6,d} rawis")
    print("Chain tag counts (single-chain texts):")
    sc = df[df["attrib_basis"] == "single"]
    for col in ["has_thief", "has_liar", "has_matruk", "has_bad_mem", "has_unknown", "has_mudallis", "all_trusted"]:
        print(f"  {col:14s}: {int(sc[col].sum()):7,d} texts")
    return df


if __name__ == "__main__":
    build_open_cache(force=True)
