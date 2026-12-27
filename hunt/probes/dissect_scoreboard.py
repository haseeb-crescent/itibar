"""Dissect the exact per-text lossless scoreboard telemetry (hunt/local/scoreboard_open.bin).

Converts binary telemetry -> hunt/local/scoreboard_open.parquet and prints:
  1. Overall scoreboard (all texts vs texts with >=1 earlier version in group_id; all vs non-copy_of).
  2. Exact chain mutual information (bits_shuf - bits_chain_phylo) by LCA era, book era, and copy_of.
  3. WHO ARE THE GHOSTS? Dissect the 2.16 MB gap (bits_chain_phylo - bits_oracle):
     - How often does oracle beat chain? By how many bits/word?
     - Do ghosts point disproportionately to specific books (e.g., Bukhari / Muslim canonical gravity?!)?
     - Do ghosts happen mostly in same-book-era, later books, weak chains, or specific cities/narrators?
"""
from __future__ import annotations

import struct
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def load_telemetry() -> pd.DataFrame:
    meta = pd.read_parquet(LOCAL_DIR / "open_stream_meta.parquet")
    bin_path = LOCAL_DIR / "scoreboard_open.bin"
    with open(bin_path, "rb") as f:
        nt, nm = struct.unpack("<2Q", f.read(16))
        assert nt == len(meta), f"Mismatch {nt} vs {len(meta)}"
        modes = ["lm", "theme_typical", "shuf_chain", "real_chain", "real_chain_phylo", "oracle_best", "hybrid_chain_ghost"]
        assert nm == len(modes)
        for m in modes:
            meta[f"bits_{m}"] = np.frombuffer(f.read(nt * 4), dtype=np.float32)
        meta["chain_ref"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_lca_rawi"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_lca_dy"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_hop_dist"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["chain_is_copy"] = np.frombuffer(f.read(nt), dtype=np.int8)
        meta["n_earlier"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["oracle_ref"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["oracle_lca_rawi"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["oracle_lca_dy"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
        meta["oracle_hop_dist"] = np.frombuffer(f.read(nt * 4), dtype=np.int32)
    meta.to_parquet(LOCAL_DIR / "scoreboard_open.parquet", index=False)
    return meta


def main() -> None:
    df = load_telemetry()
    con = get_con(4)
    books_df = con.execute("SELECT book_id, name, year, compiler_rawi, genre FROM books").fetchdf()
    book_name = dict(zip(books_df["book_id"], books_df["name"]))
    book_year = dict(zip(books_df["book_id"], books_df["year"]))

    print("=== 1. SCOREBOARD SUMMARY (ALL vs HAS_EARLIER vs NON-COPY_OF) ===")
    modes = ["lm", "theme_typical", "shuf_chain", "real_chain", "real_chain_phylo", "oracle_best", "hybrid_chain_ghost"]
    for label, mask in [
        ("ALL dated open texts", np.ones(len(df), dtype=bool)),
        ("Has >=1 earlier in group", df["n_earlier"] > 0),
        ("Has >=1 earlier & NOT copy_of", (df["n_earlier"] > 0) & (df["copy_of"] < 0)),
        ("Has >=5 earlier & NOT copy_of & NOT book-copy", (df["n_earlier"] >= 5) & (df["copy_of"] < 0) & (df["chain_is_copy"] == 0)),
    ]:
        sub = df[mask]
        tot_w = sub["n_words"].sum()
        print(f"\n-- {label} (n={len(sub):,}, words={tot_w:,}) --")
        for m in modes:
            bpw = sub[f"bits_{m}"].sum() / tot_w
            print(f"  {m:20s}: {bpw:.4f} bpw")

    # =========================================================================
    # 2. DISSECT THE GHOST SURPLUS (bits_real_chain_phylo - bits_oracle_best)
    # =========================================================================
    has = df[(df["n_earlier"] >= 2) & (df["copy_of"] < 0)].copy()
    has["ghost_gain"] = has["bits_real_chain_phylo"] - has["bits_oracle_best"]
    has["ghost_gain_bpw"] = has["ghost_gain"] / has["n_words"]
    has["chain_mi_bpw"] = (has["bits_shuf_chain"] - has["bits_real_chain_phylo"]) / has["n_words"]

    # Map oracle_ref and chain_ref back to their book_id & book_year!
    bid_arr = df["book_id"].values
    by_arr = df["book_year"].values
    has["chain_ref_book"] = np.where(has["chain_ref"] >= 0, bid_arr[np.maximum(has["chain_ref"], 0)], -1)
    has["oracle_ref_book"] = np.where(has["oracle_ref"] >= 0, bid_arr[np.maximum(has["oracle_ref"], 0)], -1)
    has["oracle_ref_year"] = np.where(has["oracle_ref"] >= 0, by_arr[np.maximum(has["oracle_ref"], 0)], -1)

    strong_ghost = has[(has["oracle_ref"] != has["chain_ref"]) & (has["ghost_gain_bpw"] >= 1.5) & (has["n_words"] >= 8)]
    print(f"\n=== 2. STRONG GHOSTS (oracle != chain_ref, gain >= 1.5 bpw, >=8 words, non-copy_of) ===")
    print(f"Count: {len(strong_ghost):,} / {len(has[has['n_words']>=8]):,} ({len(strong_ghost)/len(has[has['n_words']>=8])*100:.2f}%)")
    print(f"Among strong ghosts: oracle shares NO chain ancestor at all: {(strong_ghost['oracle_lca_rawi'] < 0).mean()*100:.1f}%")
    print(f"Among strong ghosts: oracle LCA death_year median: {strong_ghost[strong_ghost['oracle_lca_dy']>0]['oracle_lca_dy'].median():.0f} "
          f"vs chain LCA death_year median: {strong_ghost[strong_ghost['chain_lca_dy']>0]['chain_lca_dy'].median():.0f}")
    print(f"Among strong ghosts: same oracle_ref_book vs chain_ref_book: {(strong_ghost['oracle_ref_book'] == strong_ghost['chain_ref_book']).mean()*100:.1f}%")

    # WHO DO STRONG GHOSTS POINT TO? Compare oracle_ref_book share vs baseline share of earlier texts!
    print("\n=== 3. TOP TARGET BOOKS THAT STRONG GHOSTS POINT TO (vs baseline availability!) ===")
    # Compare how often book B is picked as oracle_ref in strong ghosts vs how often B is picked as chain_ref in same set!
    g_cnt = strong_ghost["oracle_ref_book"].value_counts()
    c_cnt = has[has["n_words"] >= 8]["chain_ref_book"].value_counts()
    # Also compute share of ALL earlier texts in the corpus
    all_cnt = df["book_id"].value_counts()
    rows = []
    tot_g = len(strong_ghost)
    tot_c = len(has[has["n_words"] >= 8])
    for bid, cnt in g_cnt.head(20).items():
        cs = c_cnt.get(bid, 0) / tot_c
        gs = cnt / tot_g
        rows.append((bid, book_name.get(bid, ""), book_year.get(bid, -1), cnt, gs * 100, cs * 100, gs / max(cs, 1e-6)))
    tdf = pd.DataFrame(rows, columns=["book_id", "name", "year", "ghost_hits", "ghost_pct", "chain_pct", "enrich_vs_chain"])
    print(tdf.to_string(index=False))

    # =========================================================================
    # 4. CHECK GHOST RATE BY TARGET BOOK ERA & WHETHER ORACLE HAS SAME COMPANION
    # =========================================================================
    print("\n=== 4. GHOST RATE & CHAIN MUTUAL INFORMATION BY TARGET BOOK ERA ===")
    has8 = has[has["n_words"] >= 8].copy()
    has8["is_strong_ghost"] = (has8["oracle_ref"] != has8["chain_ref"]) & (has8["ghost_gain_bpw"] >= 1.5)
    for lo, hi in [(130, 220), (221, 261), (262, 303), (304, 360), (361, 458), (459, 800)]:
        s = has8[(has8["book_year"] >= lo) & (has8["book_year"] <= hi)]
        if len(s) < 50:
            continue
        print(
            f"Book {lo:3d}-{hi:3d}: n={len(s):6,d} chain_MI={s['chain_mi_bpw'].mean():.3f} bpw "
            f"ghost_rate={s['is_strong_ghost'].mean()*100:5.2f}% "
            f"mean_ghost_gain={s['ghost_gain_bpw'].mean():.3f} bpw "
            f"P(chain_lca_dy>175)={(s['chain_lca_dy']>175).mean()*100:4.1f}%"
        )

    # =========================================================================
    # 5. CHECK GHOST RATE BY CHAIN LCA ERA!
    # =========================================================================
    print("\n=== 5. GHOST RATE BY CHAIN-CLAIMED LCA DEATH YEAR ===")
    for label, mask in [
        ("No chain LCA", has8["chain_lca_rawi"] < 0),
        ("LCA <100 (Comp)", (has8["chain_lca_dy"] > 0) & (has8["chain_lca_dy"] < 100)),
        ("LCA 100-149", (has8["chain_lca_dy"] >= 100) & (has8["chain_lca_dy"] < 150)),
        ("LCA 150-199", (has8["chain_lca_dy"] >= 150) & (has8["chain_lca_dy"] < 200)),
        ("LCA 200-249", (has8["chain_lca_dy"] >= 200) & (has8["chain_lca_dy"] < 250)),
        ("LCA 250+", has8["chain_lca_dy"] >= 250),
        ("Book copy on chain", has8["chain_is_copy"] == 1),
    ]:
        s = has8[mask]
        if len(s) < 50:
            continue
        print(
            f"{label:20s}: n={len(s):6,d} chain_MI={s['chain_mi_bpw'].mean():+.3f} bpw "
            f"ghost_rate={s['is_strong_ghost'].mean()*100:5.2f}% "
            f"mean_ghost_gain={s['ghost_gain_bpw'].mean():.3f} bpw"
        )


if __name__ == "__main__":
    main()
