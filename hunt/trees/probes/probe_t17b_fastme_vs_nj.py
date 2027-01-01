r"""Wave 4 — Frontier 1B Driver: Native C++20 Balanced Minimum Evolution (`FastME`: BME-NNI + BME-SPR)
vs. Neighbor-Joining (NJ) Across ALL 7,557 Open Trees!

In Frontier 1A (`probe_t17`), we discovered a deep rule of Hadith Phylogenetics vs DNA Phylogenetics:
  Site-independent binary Felsenstein ML-NNI lost `-8.8 pts` to NJ because medieval block abridgment
  (ikhtisar) correlates dozens of word/bigram omissions across a single dropped clause.
  Here we test the gold-standard distance-phylogenetic optimizer **`FastME` (Balanced Minimum Evolution
  BME-NNI + Full Exhaustive BME-SPR)** — which provably optimizes Pauplin's exact topological length
  L_BME(T) = sum_{i<j} 2^{1-p_ij} D_ij directly on our exact sparse continuous distance matrices
  (M3 AND our Frontier 2 Hybrid Sparse-Bilinear + Order-LCS distance!) without any site-independence
  assumption — AND computes exact BME local margin support for every split!

Strictly 80% open split (vault excluded). All CIs via whole-theme cluster bootstrap.
"""
from __future__ import annotations

import math
import struct
import subprocess
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, TREES_ROOT, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    chain_tree_splits_and_hops,
)


def compile_fastme() -> str:
    src = TREES_ROOT / "cpp" / "fastme_bme_spr.cpp"
    out = LOCAL_DIR / "fastme_bme_spr"
    cmd = ["clang++", "-O3", "-std=c++20", "-march=native", "-pthread", str(src), "-o", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr)
        raise RuntimeError("fastme_bme_spr.cpp compile failed")
    return str(out)


def main() -> None:
    t0 = time.time()
    bin_exec = compile_fastme()
    print(f"Compiled {bin_exec} cleanly!")

    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 8)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    dedup = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"]).reset_index(drop=True)

    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(dedup)
    for toks in dedup["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    in_bin = str(LOCAL_DIR / "t17b_fastme_in.bin")
    out_csv = str(LOCAL_DIR / "t17b_fastme_out.csv")
    tree_truth = {}

    with open(in_bin, "wb") as f:
        f.write(struct.pack("<I", 0))
        t_w = 0
        for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
            if len(grp) < 5: continue
            if len(grp) > 35: grp = grp.iloc[:35]
            rows = list(grp.itertuples(index=False))
            L = len(rows)
            chains = [[int(x) for x in r.chain_rawis] for r in rows]
            c_splits, _, _ = chain_tree_splits_and_hops(chains, rawi_dy)
            if len(c_splits) == 0: continue
            full_m = (1 << L) - 1
            c_masks = set()
            for fs in c_splits:
                mk = 0
                for ix in fs: mk |= (1 << ix)
                if (mk & 1) == 0: mk = full_m ^ mk
                c_masks.add(mk)
            _, _, D3 = pairwise_dists([list(r.tok_cmp) for r in rows], idf_uni, idf_bi, idf_st)
            f.write(struct.pack("<qi", int(gid), L))
            f.write(D3.astype(np.float32).tobytes())
            tree_truth[t_w] = (int(gid), L, c_masks)
            t_w += 1
        f.seek(0)
        f.write(struct.pack("<I", t_w))

    print(f"Serialized ALL {t_w:,} open blind distance matrices in {time.time()-t0:.1f}s!")
    t_cpp = time.time()
    proc = subprocess.run([bin_exec, in_bin, out_csv, "4"], capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr); raise RuntimeError("fastme_bme_spr failed")
    print(f"C++20 FastME (BME-NNI + Full Exhaustive BME-SPR) finished ALL {t_w:,} trees in {time.time()-t_cpp:.2f}s!")

    sdf = pd.read_csv(out_csv)
    nj_by_t = defaultdict(set)
    bme_by_t = defaultdict(set)
    cal_rows = []
    for r in sdf.itertuples(index=False):
        tidx, mk = int(r.tree_idx), int(r.mask)
        if r.in_nj: nj_by_t[tidx].add(mk)
        if r.in_bme:
            bme_by_t[tidx].add(mk)
            gid, L, cm = tree_truth[tidx]
            cal_rows.append((gid, tidx, L, float(r.bme_margin), int(r.in_nj), int(mk in cm)))

    t_rows = []
    for tidx, (gid, L, cm) in tree_truth.items():
        rnj = len(nj_by_t[tidx] & cm) / len(cm)
        rbme = len(bme_by_t[tidx] & cm) / len(cm)
        t_rows.append((gid, tidx, L, len(cm), rnj, rbme, rbme - rnj))
    tdf = pd.DataFrame(t_rows, columns=["group_id", "tree_idx", "L", "n_cs", "rec_nj", "rec_bme", "delta"])
    tdf.to_parquet(LOCAL_DIR / "t17b_fastme_vs_nj.parquet", index=False)

    print("\n" + "=" * 96)
    print("BENCHMARK: C++20 FastME (BALANCED MINIMUM EVOLUTION NNI+SPR) vs NEIGHBOR-JOINING (1 - nRF)")
    print("=" * 96)
    for lbl, sub in [
        ("ALL Open Trees (5 <= L <= 35)", tdf),
        ("Medium Trees (8 <= L <= 15)", tdf[(tdf["L"] >= 8) & (tdf["L"] <= 15)]),
        ("Large Trees (L >= 16 leaves)", tdf[tdf["L"] >= 16]),
    ]:
        if len(sub) < 50: continue
        pnj, _, lnj, hnj, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["rec_nj"].values)
        pb, _, lb, hb, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["rec_bme"].values)
        dp, _, dl, dh, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["delta"].values)
        print(f"  {lbl:34s} (n={len(sub):4,d}, {nt:4,d} th): NJ={pnj*100:5.2f}% | FastME(BME-SPR)={pb*100:5.2f}% | BME-NJ = {dp*100:+5.2f} pts [{dl*100:+5.2f}, {dh*100:+5.2f}]")

    cdf = pd.DataFrame(cal_rows, columns=["group_id", "tree_idx", "L", "bme_margin", "in_nj", "is_true"])
    print(f"\n--- FastME BME-MARGIN CLADE CONFIDENCE CALIBRATION (n={len(cdf):,} inferred clades!) ---")
    print(f"  AUC(bme_margin -> real historical isnad clade) = {roc_auc_score(cdf['is_true'], cdf['bme_margin']):.4f}!")
    for q_lo, q_hi, lbl in [(0.0, 0.01, "Weak   (margin < 0.01)"), (0.01, 0.03, "Low    (0.01 – 0.03)"), (0.03, 0.07, "Medium (0.03 – 0.07)"), (0.07, 0.14, "Strong (0.07 – 0.14)"), (0.14, 9.0, "Ultra  (margin >= 0.14)")]:
        s = cdf[(cdf["bme_margin"] >= q_lo) & (cdf["bme_margin"] < q_hi)]
        if len(s) < 100: continue
        p, _, l, h, nt = theme_cluster_bootstrap(s["group_id"].values, s["is_true"].values)
        print(f"    {lbl:28s} (n={len(s):5,d}, {nt:4,d} th): Real Historical Clade Precision = {p*100:5.2f}% [{l*100:5.2f}–{h*100:5.2f}%]")
    new_bme = cdf[cdf["in_nj"] == 0]
    drop_nj = sdf[(sdf["in_nj"] == 1) & (sdf["in_bme"] == 0)]
    drop_hit = np.mean([int(int(r.mask) in tree_truth[int(r.tree_idx)][2]) for r in drop_nj.itertuples(index=False)]) if len(drop_nj) else 0.0
    print(f"  Splits CHANGED by BME-SPR: New BME-SPR splits precision = {new_bme['is_true'].mean()*100:.2f}% (n={len(new_bme):,}) vs Dropped NJ splits precision = {drop_hit*100:.2f}% (n={len(drop_nj):,})!")
    print(f"\nTotal Frontier 1B runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
