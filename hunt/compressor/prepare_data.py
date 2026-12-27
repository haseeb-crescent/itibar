"""Export dated open-split (or vault-split) corpus into a compact binary stream for the C++ lossless compressor.

Strictly uses the 80% open split by default. Passing --split vault requires HUNT_ALLOW_VAULT=1.
"""
from __future__ import annotations

import argparse
import pathlib
import struct
import time
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from hunt.lib.data import get_con, get_vault_con
from hunt.lib.vault import LOCAL_DIR, assert_vault_unlocked


def export_stream(split: str = "open") -> pathlib.Path:
    t0 = time.time()
    if split == "vault":
        assert_vault_unlocked("export_stream(vault)")
        con = get_vault_con(4)
        texts_view = "texts_vault"
        chains_view = "chains_vault"
        out_bin = LOCAL_DIR / "vault_stream.bin"
        out_meta = LOCAL_DIR / "vault_stream_meta.parquet"
    else:
        con = get_con(4)
        texts_view = "texts_open"
        chains_view = "chains_open"
        out_bin = LOCAL_DIR / "open_stream.bin"
        out_meta = LOCAL_DIR / "open_stream_meta.parquet"

    print(f"[{split}] Loading dated texts in strict chronological book order...")
    # Deterministic chronological ordering by corrected book death year
    rows = con.execute(
        f"""
        SELECT
            t.version_id,
            t.hadith_id,
            t.group_id,
            t.book_id,
            b.year AS book_year,
            COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
            COALESCE(t.copy_of, -1) AS copy_of,
            COALESCE(t.copy_book, -1) AS copy_book,
            t.no_inbook,
            t.type_no,
            t.kind,
            t.attrib_basis,
            t.tok_cmp,
            CASE WHEN len(t.attrib_chains) > 0 THEN t.attrib_chains ELSE t.chains END AS use_chains
        FROM {texts_view} t
        JOIN books b ON t.book_id = b.book_id
        WHERE t.kind IN ('full', 'partial')
          AND len(t.tok_cmp) > 0
          AND b.year IS NOT NULL
        ORDER BY b.year, t.book_id, t.no_inbook, t.version_id
        """
    ).fetchall()
    n_texts = len(rows)
    print(f"[{split}] Loaded {n_texts:,} texts in {time.time() - t0:.1f}s")

    # Load all sanad_rawis for chains in this split
    print(f"[{split}] Loading narrator chains and narrator death years...")
    sanad_rows = con.execute(
        f"""
        SELECT sr.sanad_id, sr.pos, sr.rawi_id
        FROM sanad_rawis sr
        JOIN {chains_view} c ON sr.sanad_id = c.sanad_id
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchall()

    sanad_map: dict[int, list[int]] = {}
    for sid, pos, rid in sanad_rows:
        sanad_map.setdefault(int(sid), []).append(int(rid))

    rawi_rows = con.execute(
        """
        SELECT id, COALESCE(death_year, -1) AS dy, COALESCE(tabaka, -1) AS tabaka,
               COALESCE(rank_no, -1) AS rank_no, COALESCE(has_tadlis, 0) AS tadlis
        FROM rawis
        """
    ).fetchall()
    max_rawi_id = max(int(r[0]) for r in rawi_rows) + 1
    rawi_dy = np.full(max_rawi_id, -1, dtype=np.int32)
    rawi_tab = np.full(max_rawi_id, -1, dtype=np.int16)
    rawi_rank = np.full(max_rawi_id, -1, dtype=np.int16)
    for rid, dy, tab, rnk, _ in rawi_rows:
        rawi_dy[int(rid)] = int(dy)
        rawi_tab[int(rid)] = int(tab)
        rawi_rank[int(rid)] = int(rnk)

    # Also build vocabulary in chronological order of first appearance (so vocab IDs are causal!)
    vocab_to_id: dict[str, int] = {}
    vocab_list: list[bytes] = []

    token_offsets = np.zeros(n_texts + 1, dtype=np.uint64)
    chain_offsets = np.zeros(n_texts + 1, dtype=np.uint64)
    chain_node_offsets: list[int] = [0]

    all_tokens: list[int] = []
    all_chain_nodes: list[int] = []

    meta_vid = np.empty(n_texts, dtype=np.int64)
    meta_hid = np.empty(n_texts, dtype=np.int64)
    meta_gid = np.empty(n_texts, dtype=np.int64)
    meta_bid = np.empty(n_texts, dtype=np.int32)
    meta_year = np.empty(n_texts, dtype=np.int32)
    meta_comp = np.empty(n_texts, dtype=np.int32)
    meta_copy = np.empty(n_texts, dtype=np.int64)
    meta_len = np.empty(n_texts, dtype=np.int32)
    meta_nchains = np.empty(n_texts, dtype=np.int32)

    for idx, row in enumerate(rows):
        vid, hid, gid, bid, byear, comp, copy_of, copy_book, no_inbook, type_no, kind, basis, toks, ch_ids = row
        meta_vid[idx] = vid
        meta_hid[idx] = hid
        meta_gid[idx] = gid
        meta_bid[idx] = bid
        meta_year[idx] = byear
        meta_comp[idx] = comp
        meta_copy[idx] = copy_of
        meta_len[idx] = len(toks)

        for w in toks:
            wid = vocab_to_id.get(w)
            if wid is None:
                wid = len(vocab_list)
                vocab_to_id[w] = wid
                vocab_list.append(w.encode("utf-8"))
            all_tokens.append(wid)
        token_offsets[idx + 1] = len(all_tokens)

        # Deduplicate chains for this text and store up to 8 chains (covers >99.9%)
        n_ch = 0
        if ch_ids:
            seen_ch = set()
            for sid in ch_ids:
                nodes = sanad_map.get(int(sid))
                if not nodes:
                    continue
                key = tuple(nodes)
                if key in seen_ch:
                    continue
                seen_ch.add(key)
                all_chain_nodes.extend(nodes)
                chain_node_offsets.append(len(all_chain_nodes))
                n_ch += 1
                if n_ch >= 8:
                    break
        meta_nchains[idx] = n_ch
        chain_offsets[idx + 1] = chain_offsets[idx] + n_ch

    tok_arr = np.asarray(all_tokens, dtype=np.uint32)
    ch_nodes_arr = np.asarray(all_chain_nodes, dtype=np.int32)
    ch_node_off_arr = np.asarray(chain_node_offsets, dtype=np.uint64)

    # Remap group_id to contiguous 0..G-1 for fast C++ indexing
    uniq_gids, gid_dense = np.unique(meta_gid, return_inverse=True)
    gid_dense = gid_dense.astype(np.int32)

    # Write flat binary file:
    # Header: magic (8B), n_texts(u64), n_tokens(u64), n_vocab(u64), n_groups(u64),
    #         n_chains_total(u64), n_chain_nodes(u64), max_rawi_id(u64)
    print(
        f"[{split}] Writing {out_bin.name}: {n_texts:,} texts, {len(tok_arr):,} tokens, "
        f"{len(vocab_list):,} vocab, {len(uniq_gids):,} groups, {len(ch_node_off_arr)-1:,} chains..."
    )
    with open(out_bin, "wb") as f:
        f.write(b"ITIBAR01")
        f.write(
            struct.pack(
                "<7Q",
                n_texts,
                len(tok_arr),
                len(vocab_list),
                len(uniq_gids),
                len(ch_node_off_arr) - 1,
                len(ch_nodes_arr),
                max_rawi_id,
            )
        )
        # Per-text metadata arrays
        meta_vid.tofile(f)
        meta_gid.tofile(f)
        gid_dense.tofile(f)
        meta_bid.tofile(f)
        meta_year.tofile(f)
        meta_comp.tofile(f)
        meta_copy.tofile(f)
        token_offsets.tofile(f)
        chain_offsets.tofile(f)
        # Bulk arrays
        tok_arr.tofile(f)
        ch_node_off_arr.tofile(f)
        ch_nodes_arr.tofile(f)
        rawi_dy.tofile(f)
        rawi_tab.tofile(f)
        rawi_rank.tofile(f)
        # Vocab strings (length-prefixed uint16 + utf8 bytes)
        for wb in vocab_list:
            f.write(struct.pack("<H", len(wb)))
            f.write(wb)

    # Also save light parquet metadata table for easy Python joins
    tbl = pa.table(
        {
            "idx": np.arange(n_texts, dtype=np.int32),
            "version_id": meta_vid,
            "hadith_id": meta_hid,
            "group_id": meta_gid,
            "book_id": meta_bid,
            "book_year": meta_year,
            "compiler_rawi": meta_comp,
            "copy_of": meta_copy,
            "n_words": meta_len,
            "n_chains": meta_nchains,
        }
    )
    pq.write_table(tbl, out_meta)
    print(f"[{split}] Done in {time.time() - t0:.1f}s -> {out_bin} ({out_bin.stat().st_size / 1e6:.1f} MB)")
    return out_bin


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["open", "vault"], default="open")
    args = ap.parse_args()
    export_stream(args.split)
