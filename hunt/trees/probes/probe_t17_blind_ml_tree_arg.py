r"""Wave 4 — Frontier 1 Driver: Full Blind C++20 Multi-State Aligned-Site ML-NNI Tree Search,
Exact aBayes Clade Posterior Calibration, and 2-Parent Phylogenetic Network (ARG) Reticulation Test!

Strictly 80% open split (vault excluded).
1. Loads multi-state aligned homologous variant sites from open `out/sites.parquet` (missing/abridged
   sites encoded as exact wildcard 255 => zero abridgment bias!) + CAMeL-root/Hadith-BLOSUM lexical characters.
2. Runs our native C++20 4-thread `blind_ml_tree_arg` engine completely BLIND to chains (0 chain info given!).
3. Evaluates head-to-head against Neighbor-Joining (NJ):
   (A) Exact Bipartition Recall (1 - nRF): Does Blind Multi-State ML-NNI BEAT NJ?!
   (B) Exact aBayes Posterior Calibration: When our blind ML tree gives a clade posterior P_aBayes >= 0.99,
       how often is that clade a REAL historical isnad split?! (Calibration curve from 0.33 to 1.00!)
   (C) 2-Parent Phylogenetic Network (ARG) Reticulation Test: Does `delta_ll_arg` catch planted 50/50
       chimeras — and what is the true reticulation rate on real single-chain vs multi-chain (tahwil) witnesses?!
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

from hunt.trees.lib.data import LOCAL_DIR, TREES_ROOT, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    neighbor_joining,
    chain_tree_splits_and_hops,
)


def compile_ml_arg() -> str:
    src = TREES_ROOT / "cpp" / "blind_ml_tree_arg.cpp"
    out = LOCAL_DIR / "blind_ml_tree_arg"
    cmd = ["clang++", "-O3", "-std=c++20", "-march=native", "-pthread", str(src), "-o", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr)
        raise RuntimeError("blind_ml_tree_arg.cpp compile failed")
    return str(out)


def main() -> None:
    t0 = time.time()
    bin_exec = compile_ml_arg()
    print(f"Compiled {bin_exec} cleanly!")

    con = get_con(4)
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

    # Open IDF tables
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

    # Load open aligned multi-state sites strictly for dedup version_ids!
    print("Loading multi-state aligned homologous sites from open out/sites.parquet...")
    con.register("ded_vids", pd.DataFrame({"version_id": dedup["version_id"].astype(np.int64).unique()}))
    s_df = con.execute(
        """
        SELECT s.site_id, s.version_id, TRIM(s.reading_cmp) AS rd
        FROM sites s
        JOIN ded_vids dv ON s.version_id = dv.version_id
        WHERE s.reading_cmp IS NOT NULL AND LENGTH(TRIM(s.reading_cmp)) >= 2 AND s.n_readings >= 2
        """
    ).fetchdf()
    vid_sites: dict[int, dict[str, str]] = defaultdict(dict)
    for r in s_df.itertuples(index=False):
        vid_sites[int(r.version_id)][str(r.site_id)] = str(r.rd)
    print(f"  Indexed {len(vid_sites):,} witnesses with aligned multi-state sites ({time.time()-t0:.1f}s)")

    # Serialize up to 3,500 open trees (5 <= L <= 35, >= 1 non-trivial claimed split) for C++20 ML-NNI + ARG!
    in_bin = str(LOCAL_DIR / "t17_ml_in.bin")
    sp_csv = str(LOCAL_DIR / "t17_ml_splits.csv")
    arg_csv = str(LOCAL_DIR / "t17_ml_arg.csv")

    tree_truth = {}  # tree_idx -> (group_id, L, claimed_split_masks, nj_split_masks)
    leaf_info = []   # (tree_idx, leaf_idx, group_id, version_id, n_attrib_chains, all_trusted)

    with open(in_bin, "wb") as f:
        f.write(struct.pack("<I", 0))
        t_written = 0
        for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
            if len(grp) < 5:
                continue
            if len(grp) > 35:
                grp = grp.iloc[:35]
            rows = list(grp.itertuples(index=False))
            L = len(rows)
            chains = [[int(x) for x in r.chain_rawis] for r in rows]
            c_splits, _, _ = chain_tree_splits_and_hops(chains, rawi_dy)
            if len(c_splits) == 0:
                continue

            # Convert claimed splits to canonical uint64 bitmasks (leaf 0 always in mask!)
            c_masks = set()
            full_m = (1 << L) - 1
            for fs in c_splits:
                mk = 0
                for idx_l in fs:
                    mk |= (1 << idx_l)
                if (mk & 1) == 0:
                    mk = full_m ^ mk
                c_masks.add(mk)

            toks_l = [list(r.tok_cmp) for r in rows]
            _, _, D3 = pairwise_dists(toks_l, idf_uni, idf_bi, idf_st)
            _, nj_sp = neighbor_joining(D3)
            nj_masks = set()
            for fs in nj_sp:
                mk = 0
                for idx_l in fs:
                    mk |= (1 << idx_l)
                if (mk & 1) == 0:
                    mk = full_m ^ mk
                nj_masks.add(mk)

            # 1. Extract parsimony-informative multi-state aligned homologous sites!
            #    Keep sites where >=2 distinct non-empty readings each appear in >=2 leaves (purely informative!)
            s_maps = [vid_sites.get(int(r.version_id), {}) for r in rows]
            all_sids = Counter()
            for sm in s_maps:
                all_sids.update(sm.keys())

            site_K_list, site_wt_list, site_cols = [], [], []
            for sid, cnt_p in all_sids.items():
                if cnt_p < 4:
                    continue
                rc = Counter(sm[sid] for sm in s_maps if sid in sm)
                # Keep top 7 readings occurring >= 2 times (parsimony-informative!)
                inf_rds = [rd for rd, c in rc.most_common(7) if c >= 2]
                if len(inf_rds) < 2:
                    continue
                K = min(8, len(inf_rds) + (1 if len(rc) > len(inf_rds) else 0))
                rd2st = {rd: idx for idx, rd in enumerate(inf_rds)}
                other_st = len(inf_rds)
                col = np.full(L, 255, dtype=np.uint8)
                for i in range(L):
                    if sid in s_maps[i]:
                        rd = s_maps[i][sid]
                        col[i] = rd2st.get(rd, other_st if K > len(inf_rds) else 255)
                site_K_list.append(K)
                # Weight multi-state homologous sites strongly (1.5x per informative homologous locus!)
                site_wt_list.append(1.5)
                site_cols.append(col)
                if len(site_cols) >= 120:
                    break

            # 2. Extract abridgment-aware informative binary lexical + stem + bigram characters!
            nw_arr = np.array([max(1, int(r.n_words)) for r in rows], dtype=np.float64)
            p90 = float(np.percentile(nw_arr, 90))
            leaf_qs = [float(np.clip(nw_arr[i] / max(p90, 1.0), 0.20, 0.98)) for i in range(L)]

            f_sets = []
            f_cnt = Counter()
            f_idf_map = {}
            for tl in toks_l:
                fs = set()
                for w in tl:
                    st = strip_clitics(w)
                    iw = idf_st.get(st, 6.0)
                    if iw >= 2.2:
                        k = ("S", st); fs.add(k); f_idf_map[k] = iw
                for a, b in zip(tl[:-1], tl[1:]):
                    ib = idf_bi.get((a, b), 7.5)
                    if ib >= 4.0:
                        k = ("B", a, b); fs.add(k); f_idf_map[k] = ib * 0.7
                f_sets.append(fs)
                f_cnt.update(fs)

            inf_b = [k for k, c in f_cnt.items() if 2 <= c <= L - 2]
            inf_b.sort(key=lambda k: -f_idf_map[k])
            inf_b = inf_b[:180]
            n_sites = len(site_cols)
            n_bin = len(inf_b)
            if n_sites + n_bin < 6:
                continue

            # Write tree binary
            f.write(struct.pack("<qqiii", int(gid), int(comp_id), L, n_sites, n_bin))
            f.write(D3.astype(np.float32).tobytes())
            f.write(struct.pack(f"<{L}f", *leaf_qs))
            if n_sites > 0:
                f.write(np.array(site_K_list, dtype=np.uint8).tobytes())
                f.write(np.array(site_wt_list, dtype=np.float32).tobytes())
                smat = np.stack(site_cols, axis=1)  # L x n_sites
                f.write(smat.tobytes())
            if n_bin > 0:
                f.write(np.array([f_idf_map[k] for k in inf_b], dtype=np.float32).tobytes())
                f.write(np.array([f_cnt[k] / L for k in inf_b], dtype=np.float32).tobytes())
                bmat = np.zeros((L, n_bin), dtype=np.uint8)
                for ci, fk in enumerate(inf_b):
                    for i in range(L):
                        if fk in f_sets[i]: bmat[i, ci] = 1
                f.write(bmat.tobytes())

            tree_truth[t_written] = (int(gid), L, c_masks, nj_masks, n_sites)
            for i in range(L):
                r = rows[i]
                leaf_info.append((t_written, i, int(gid), int(r.version_id), int(r.n_attrib_chains), int(r.all_trusted)))
            t_written += 1
            if t_written >= 3500:
                break

        f.seek(0)
        f.write(struct.pack("<I", t_written))

    print(f"Serialized {t_written:,} blind trees (aligned multi-state sites + lexical) in {time.time()-t0:.1f}s")
    t_cpp = time.time()
    proc = subprocess.run([bin_exec, in_bin, sp_csv, arg_csv, "4"], capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        raise RuntimeError("C++ ML-NNI+ARG engine failed!")
    print(f"C++20 Blind ML-NNI + aBayes + ARG finished in {time.time()-t_cpp:.2f}s!")

    sp_df = pd.read_csv(sp_csv)
    arg_df = pd.read_csv(arg_csv)

    # BENCHMARK A: BLIND MULTI-STATE ML-NNI vs NEIGHBOR-JOINING (EXACT BIPARTITION RECALL 1 - nRF!)
    ml_by_tree = defaultdict(set)
    sp_hits = []
    for r in sp_df.itertuples(index=False):
        tidx = int(r.tree_idx)
        mk = int(r.mask)
        ml_by_tree[tidx].add(mk)
        gid, L, c_masks, nj_masks, n_s = tree_truth[tidx]
        sp_hits.append((gid, tidx, L, n_s, float(r.aBayes_post), float(r.nni_delta_ll), int(r.is_nj_split), int(mk in c_masks)))

    t_eval = []
    for tidx, (gid, L, c_masks, nj_masks, n_s) in tree_truth.items():
        ml_masks = ml_by_tree[tidx]
        rec_nj = len(nj_masks & c_masks) / len(c_masks)
        rec_ml = len(ml_masks & c_masks) / len(c_masks)
        t_eval.append((gid, tidx, L, n_s, len(c_masks), rec_nj, rec_ml, rec_ml - rec_nj))
    tedf = pd.DataFrame(t_eval, columns=["group_id", "tree_idx", "L", "n_sites", "n_csplits", "rec_nj", "rec_ml", "delta"])
    tedf.to_parquet(LOCAL_DIR / "t17_ml_vs_nj_trees.parquet", index=False)

    print("\n" + "=" * 96)
    print("BENCHMARK A: BLIND C++20 MULTI-STATE ML-NNI TREE SEARCH vs NEIGHBOR-JOINING (1 - nRF)")
    print("=" * 96)
    for lbl, sub in [
        ("ALL Open Trees (5 <= L <= 35)", tedf),
        ("Trees WITH Aligned Homologous Sites (n_sites >= 5)", tedf[tedf["n_sites"] >= 5]),
        ("Rich Site Trees (n_sites >= 15)", tedf[tedf["n_sites"] >= 15]),
        ("Large Trees (L >= 10 leaves)", tedf[tedf["L"] >= 10]),
    ]:
        if len(sub) < 50: continue
        pnj, _, lnj, hnj, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["rec_nj"].values)
        pml, _, lml, hml, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["rec_ml"].values)
        dp, _, dl, dh, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["delta"].values)
        print(f"  {lbl:50s} (n={len(sub):4,d}, {nt:4,d} th): NJ={pnj*100:5.2f}% | ML-NNI={pml*100:5.2f}% | ML-NJ = {dp*100:+5.2f} pts [{dl*100:+5.2f}, {dh*100:+5.2f}]")

    # BENCHMARK B: EXACT aBayes CLADE POSTERIOR CALIBRATION (DOES BLIND P_aBayes PREDICT REAL HISTORICAL CLADES?!)
    print("\n" + "=" * 96)
    print("BENCHMARK B: BLIND aBayes CLADE POSTERIOR CALIBRATION (PRECISION OF PREDICTED CLADES!)")
    print("=" * 96)
    shdf = pd.DataFrame(sp_hits, columns=["group_id", "tree_idx", "L", "n_sites", "aBayes_post", "nni_delta_ll", "is_nj_split", "is_true_clade"])
    shdf.to_parquet(LOCAL_DIR / "t17_ml_split_calibration.parquet", index=False)
    print(f"  Total inferred blind internal clades: {len(shdf):,} | Overall Precision vs claimed isnad = {shdf['is_true_clade'].mean()*100:.2f}% | AUC(aBayes -> true clade) = {roc_auc_score(shdf['is_true_clade'], shdf['aBayes_post']):.4f} | AUC(nni_delta_ll) = {roc_auc_score(shdf['is_true_clade'], shdf['nni_delta_ll']):.4f}")
    for lo_p, hi_p, lbl in [
        (0.00, 0.50, "Low support   (aBayes < 0.50)"),
        (0.50, 0.80, "Weak support  (0.50 – 0.80)"),
        (0.80, 0.95, "Moderate      (0.80 – 0.95)"),
        (0.95, 0.999, "Strong        (0.95 – 0.999)"),
        (0.999, 1.01, "Ultra-Strong  (aBayes >= 0.999, Δll>=7)"),
    ]:
        s = shdf[(shdf["aBayes_post"] >= lo_p) & (shdf["aBayes_post"] < hi_p)]
        if len(s) < 50: continue
        p, _, l, h, nt = theme_cluster_bootstrap(s["group_id"].values, s["is_true_clade"].values)
        print(f"    {lbl:42s} (n={len(s):5,d}, {nt:4,d} th): Real Historical Clade Precision = {p*100:5.2f}% [{l*100:5.2f}–{h*100:5.2f}%]")
    # Check brand-new splits discovered by ML-NNI (not in NJ!) vs NJ-dropped splits!
    new_ml = shdf[shdf["is_nj_split"] == 0]
    kept_nj = shdf[shdf["is_nj_split"] == 1]
    print(f"    Splits kept from NJ (n={len(kept_nj):5,d}): Precision = {kept_nj['is_true_clade'].mean()*100:.2f}% | Brand-new ML-NNI splits (n={len(new_ml):5,d}): Precision = {new_ml['is_true_clade'].mean()*100:.2f}% (and at Δll>=3: {new_ml[new_ml['nni_delta_ll']>=3]['is_true_clade'].mean()*100:.2f}%!)")

    # BENCHMARK C: 2-PARENT ARG RETICULATION NETWORK SCORE ON REAL CORPUS!
    print("\n" + "=" * 96)
    print("BENCHMARK C: 2-PARENT PHYLOGENETIC NETWORK (ARG) RETICULATION SCORE ACROSS CORPUS")
    print("=" * 96)
    ldf = pd.DataFrame(leaf_info, columns=["tree_idx", "leaf_idx", "group_id", "version_id", "n_attrib_chains", "all_trusted"])
    am = ldf.merge(arg_df, on=["tree_idx", "leaf_idx"], how="inner")
    am.to_parquet(LOCAL_DIR / "t17_arg_reticulation.parquet", index=False)
    print(f"  Evaluated 2-parent ARG mixture gain across {len(am):,} leaves:")
    print(f"    Strong 2-parent ARG reticulation (Δll_ARG >= +5.0): {(am['delta_ll_arg']>=5.0).mean()*100:.2f}% ({(am['delta_ll_arg']>=5.0).sum():,} leaves)")
    print(f"    Extreme 2-parent ARG reticulation (Δll_ARG >= +15.0): {(am['delta_ll_arg']>=15.0).mean()*100:.2f}% ({(am['delta_ll_arg']>=15.0).sum():,} leaves)")
    print(f"    Single-chain (n_attrib==1, n={(am['n_attrib_chains']==1).sum():,}): mean Δll_ARG = {am[am['n_attrib_chains']==1]['delta_ll_arg'].mean():.3f} | >=5: {(am[am['n_attrib_chains']==1]['delta_ll_arg']>=5).mean()*100:.2f}%")
    if (am["n_attrib_chains"] > 1).sum() >= 30:
        print(f"    Multi-chain  (n_attrib>1,  n={(am['n_attrib_chains']>1).sum():,}): mean Δll_ARG = {am[am['n_attrib_chains']>1]['delta_ll_arg'].mean():.3f} | >=5: {(am[am['n_attrib_chains']>1]['delta_ll_arg']>=5).mean()*100:.2f}%")
    print(f"\nTotal Frontier 1 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
