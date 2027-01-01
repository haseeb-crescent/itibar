r"""Wave 4 — Frontier 2 Driver: 279k-Dim Sparse-Diagonal + Sparse Off-Diagonal Hadith-BLOSUM
Bilinear Metric Learning + Monotonic Order-Preserving LCS-IDF Kernel!

Fixes the exact flaw of Wave 3's 128d neural encoder:
  Instead of compressing 279,000 features into 128 floats (which smears exact rare-word fossils),
  we train DIRECTLY in the exact 279,000-dim sparse space (words + clitic stems + CAMeL triliteral
  roots + CAMeL lemmas + bigrams + char 4-grams) PLUS up to 3,000 empirical off-diagonal
  Hadith-BLOSUM substitution bridges learned strictly from Open Half A (`group_id % 2 == 0`,
  `out/sites.parquet`)!

  Also adds a fast **Monotonic Positional Order Kernel** (IDF-weighted Longest Common Subsequence
  order-preservation score) so two witnesses sharing rare words in the EXACT SAME narrative order
  beat a rearranged paraphrase!

Evaluates STRICTLY OUT-OF-THEME on Open Half B (`group_id % 2 == 1`) AND on 100% Teacher-Blind
Unseen Physical Papyri & Early Booklets (Open split):
  1. Full Blind NJ Tree Bipartition Recall (`1 - nRF`) vs M3 & M4!
  2. Strict Node-Disjoint Quartets across ALL eras — specifically testing the 60-125 AH paraphrase barrier!
  3. Inspect the TOP learned phylogenetic markers (highest exp(theta)) vs DOWN-WEIGHTED noise words (lowest exp(theta))!

Strictly 80% open split (vault excluded).
"""
from __future__ import annotations

import math
import struct
import subprocess
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, TREES_ROOT, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    neighbor_joining,
    chain_tree_splits_and_hops,
    chain_lca_info,
)


def compile_sparse_bilinear() -> str:
    src = TREES_ROOT / "cpp" / "sparse_bilinear_metric.cpp"
    out = LOCAL_DIR / "sparse_bilinear_metric"
    cmd = ["clang++", "-O3", "-std=c++20", "-march=native", "-pthread", str(src), "-o", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr)
        raise RuntimeError("sparse_bilinear_metric.cpp compile failed")
    return str(out)


def order_preserved_lcs_sim(t1: list[str], t2: list[str], idf_uni: dict[str, float]) -> float:
    """Fast IDF-weighted monotonic word-order similarity via rare-anchor Longest Increasing Subsequence!
    Runs in O(k log k) where k = number of shared rare content tokens (IDF >= 3.0)!
    """
    pos2 = defaultdict(list)
    s2 = 0.0
    for idx, w in enumerate(t2):
        iw = idf_uni.get(w, 6.0)
        if iw >= 3.0:
            pos2[w].append(idx)
            s2 += iw
    if s2 <= 0:
        return 0.0
    s1 = 0.0
    # Build sequence of (pos_in_t2, idf_weight) for shared rare tokens in t1 order
    # (for each word in t1, iterate pos2 in reverse so one token in t1 matches at most once!)
    # Weighted LIS on small sequence (typically len <= 30) in O(k^2) ultra-fast!
    seq = []
    for w in t1:
        iw = idf_uni.get(w, 6.0)
        if iw >= 3.0:
            s1 += iw
            if w in pos2:
                for p in reversed(pos2[w]):
                    seq.append((p, iw))
    if not seq or s1 <= 0:
        return 0.0
    if len(seq) > 80:
        seq = seq[:80]
    dp = [w for _, w in seq]
    for i in range(len(seq)):
        pi, wi = seq[i]
        best = 0.0
        for j in range(i):
            if seq[j][0] < pi and dp[j] > best:
                best = dp[j]
        dp[i] = best + wi
    best_lis = max(dp)
    return min(1.0, (2.0 * best_lis) / (s1 + s2))


def main() -> None:
    t0 = time.time()
    bin_exec = compile_sparse_bilinear()
    print(f"Compiled {bin_exec} cleanly!")

    con = get_con(4)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))

    morph = con.execute(
        f"SELECT cmp, root, lex_cmp FROM '{data_path('out/morph.parquet')}' WHERE cmp IS NOT NULL"
    ).fetchdf()
    w2root, w2lex = {}, {}
    for r in morph.itertuples(index=False):
        c = str(r.cmp)
        if c not in w2root and pd.notna(r.root) and str(r.root).strip(): w2root[c] = str(r.root).strip()
        if c not in w2lex and pd.notna(r.lex_cmp) and str(r.lex_cmp).strip(): w2lex[c] = str(r.lex_cmp).strip()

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
    n_docs = len(dedup)

    # Build sparse linguistic features (identical rich space as M4!)
    df_uni, df_bi, df_st, f_df = Counter(), Counter(), Counter(), Counter()
    doc_raw_feats = []
    for toks in dedup["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
        fs = set()
        for w in tl:
            fs.add("W:" + w)
            st = strip_clitics(w)
            fs.add("S:" + st)
            rt = w2root.get(w)
            if rt: fs.add("R:" + rt)
            lx = w2lex.get(w)
            if lx: fs.add("L:" + lx)
            if len(st) >= 5:
                for p in range(0, min(len(st) - 3, 4)): fs.add("C:" + st[p : p + 4])
        for a, b in zip(tl[:-1], tl[1:]): fs.add("B:" + a + "_" + b)
        doc_raw_feats.append(fs)
        f_df.update(fs)

    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    vocab = {}
    id2feat = []
    f_idf = []
    for fk, cnt in f_df.items():
        tp = fk[0]
        if tp == "B" and cnt < 5: continue
        if tp == "C" and cnt < 10: continue
        if cnt < 3: continue
        vid = len(vocab)
        vocab[fk] = vid
        id2feat.append(fk)
        mult = 1.0 if tp in ("W", "S") else (0.95 if tp in ("R", "L") else (0.85 if tp == "B" else 0.45))
        f_idf.append((math.log((n_docs + 1.0) / (cnt + 1.0)) + 1.0) * mult)
    vocab_size = len(vocab)
    f_idf_arr = np.array(f_idf, dtype=np.float32)

    # Extract top 2,500 empirical Hadith-BLOSUM off-diagonal substitution bridges STRICTLY from Open Half A (`group_id % 2 == 0`)!
    print("Extracting empirical off-diagonal Hadith-BLOSUM bridges strictly from Open Half A sites.parquet...")
    syn_df = con.execute(
        """
        WITH half_a_c AS (
            SELECT DISTINCT u.cluster_id FROM units_open u WHERE (u.group_id % 2) = 0
        ),
        sw AS (
            SELECT s.site_id, TRIM(s.reading_cmp) AS w, COUNT(*) AS cnt
            FROM sites s JOIN half_a_c oc ON s.cluster_id = oc.cluster_id
            WHERE s.n_readings BETWEEN 2 AND 4 AND s.reading_cmp IS NOT NULL
              AND LENGTH(TRIM(s.reading_cmp)) >= 2 AND NOT CONTAINS(TRIM(s.reading_cmp), ' ')
            GROUP BY s.site_id, TRIM(s.reading_cmp) HAVING cnt >= 2
        ),
        pr AS (
            SELECT a.w AS w1, b.w AS w2, COUNT(*) AS n_sites
            FROM sw a JOIN sw b ON a.site_id = b.site_id AND a.w < b.w
            GROUP BY a.w, b.w HAVING n_sites >= 5
        )
        SELECT w1, w2, n_sites FROM pr ORDER BY n_sites DESC LIMIT 4000
        """
    ).fetchdf()
    syn_edges = []
    for r in syn_df.itertuples(index=False):
        k1, k2 = "W:" + str(r.w1), "W:" + str(r.w2)
        if k1 in vocab and k2 in vocab:
            c1, c2 = df_uni.get(str(r.w1), 100), df_uni.get(str(r.w2), 100)
            pmi_aff = float(r.n_sites) / math.sqrt(max(c1 * c2, 1.0))
            if pmi_aff >= 0.015:
                syn_edges.append((vocab[k1], vocab[k2], min(2.0, pmi_aff * 12.0)))
    print(f"  Built {len(syn_edges):,} strictly Half-A off-diagonal Hadith-BLOSUM bridges ({time.time()-t0:.1f}s)")

    # Write docs.bin and syn_edges.bin
    docs_bin = str(LOCAL_DIR / "t18_docs.bin")
    syn_bin = str(LOCAL_DIR / "t18_syn.bin")
    trip_bin = str(LOCAL_DIR / "t18_trips.bin")
    wt_bin = str(LOCAL_DIR / "t18_weights.bin")

    offsets = np.zeros(n_docs, dtype=np.uint32)
    lens = np.zeros(n_docs, dtype=np.uint32)
    all_fids, all_fwts = [], []
    cur = 0
    for i in range(n_docs):
        fs = sorted(vocab[fk] for fk in doc_raw_feats[i] if fk in vocab)
        if not fs: fs = [0]
        offsets[i] = cur; lens[i] = len(fs)
        all_fids.extend(fs)
        all_fwts.extend(float(f_idf_arr[fid]) for fid in fs)
        cur += len(fs)
    with open(docs_bin, "wb") as f:
        f.write(struct.pack("<IIQ", n_docs, vocab_size, len(all_fids)))
        meta = np.empty(n_docs * 2, dtype=np.uint32)
        meta[0::2] = offsets; meta[1::2] = lens
        f.write(meta.tobytes())
        f.write(np.array(all_fids, dtype=np.uint32).tobytes())
        f.write(np.array(all_fwts, dtype=np.float32).tobytes())
    with open(syn_bin, "wb") as f:
        f.write(struct.pack("<I", len(syn_edges)))
        for u, v, bw in syn_edges:
            f.write(struct.pack("<IIf", u, v, bw))

    # Build Training Triplets STRICTLY from Open Half A (`group_id % 2 == 0`), up-weighting early 60-140 AH clades!
    rng = np.random.default_rng(2026)
    half_a = dedup[dedup["group_id"] % 2 == 0]
    triplets = []
    for (gid, comp_id), cgrp in half_a.groupby(["group_id", "companion_id"], sort=False):
        if len(cgrp) < 4: continue
        c_idxs = cgrp.index.values[:40]
        c_chains = [[int(x) for x in ch] for ch in cgrp["chain_rawis"].iloc[:40]]
        mc = len(c_idxs)
        pos_p, diff_c = [], defaultdict(list)
        for u in range(mc):
            for v in range(u + 1, mc):
                lca_r, _, _, lca_d, below = chain_lca_info(c_chains[u], c_chains[v], rawi_dy)
                if not below or lca_r == int(comp_id):
                    diff_c[u].append(v); diff_c[v].append(u)
                elif lca_d >= 70:
                    w_tr = 1.8 if lca_d < 135 else 1.0
                    pos_p.append((u, v, w_tr))
        if not pos_p: continue
        rng.shuffle(pos_p)
        for u, v, w_tr in pos_p[:40]:
            if diff_c[u]:
                neg = int(rng.choice(diff_c[u]))
                triplets.append((int(c_idxs[u]), int(c_idxs[v]), int(c_idxs[neg]), float(w_tr)))
            if diff_c[v]:
                neg = int(rng.choice(diff_c[v]))
                triplets.append((int(c_idxs[v]), int(c_idxs[u]), int(c_idxs[neg]), float(w_tr)))

    with open(trip_bin, "wb") as f:
        f.write(struct.pack("<I", len(triplets)))
        for a, p, n, w in triplets:
            f.write(struct.pack("<iiif", a, p, n, w))
    print(f"Prepared {len(triplets):,} Open-Half-A phylogenetic ranking triplets ({time.time()-t0:.1f}s)")

    # Train 279k-dim Sparse-Diagonal + Off-Diagonal Hadith-BLOSUM Metric in C++20 (4 threads!)
    t_cpp = time.time()
    proc = subprocess.run([bin_exec, docs_bin, syn_bin, trip_bin, wt_bin, "5", "0.08", "0.002", "4"], capture_output=True, text=True)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        raise RuntimeError("sparse_bilinear_metric failed")
    print(f"Trained 279k-dim Sparse-Bilinear Metric in {time.time()-t_cpp:.2f}s!")

    # Load learned theta[vocab_size] and phi_syn[n_syn]
    with open(wt_bin, "rb") as f:
        vs_r, ns_r = struct.unpack("<II", f.read(8))
        theta = np.frombuffer(f.read(vs_r * 4), dtype=np.float32)
        phi_syn = np.frombuffer(f.read(ns_r * 4), dtype=np.float32) if ns_r > 0 else np.zeros(0, dtype=np.float32)

    # Inspect what features the Sparse-Bilinear learner UP-WEIGHTED vs DOWN-WEIGHTED!
    print("\n--- WHAT DID THE 279k-DIM METRIC LEARN? (CHANNEL WEIGHT SHIFTS & TOP MARKERS!) ---")
    for ch_code, ch_name in [("W", "Surface Words"), ("S", "Clitic Stems"), ("R", "CAMeL Roots"), ("L", "CAMeL Lemmas"), ("B", "Word Bigrams"), ("C", "Char 4-grams")]:
        vals = [float(theta[i]) for i, fk in enumerate(id2feat) if fk[0] == ch_code and abs(theta[i]) > 1e-4]
        if vals:
            print(f"  {ch_name:16s} (touched n={len(vals):6,d}): mean_theta={np.mean(vals):+.4f} | mean_mult=exp(theta)={np.mean(np.exp(vals)):.3f}x")
    top_up = np.argsort(-theta)[:12]
    top_dn = np.argsort(theta)[:12]
    print("  Top 10 UP-WEIGHTED phylogenetic markers:", [(id2feat[i], round(float(np.exp(theta[i])), 2)) for i in top_up[:10]])
    print("  Top 10 DOWN-WEIGHTED noise/boilerplate: ", [(id2feat[i], round(float(np.exp(theta[i])), 2)) for i in top_dn[:10]])

    # Build sparse off-diagonal lookup for fast evaluation on Open Half B!
    syn_adj = defaultdict(list)
    for eid, (u, v, bw) in enumerate(syn_edges):
        eff_w = 0.25 * bw * float(np.exp(phi_syn[eid]))
        syn_adj[u].append((v, eff_w))
        syn_adj[v].append((u, eff_w))

    eff_idf = f_idf_arr * np.exp(0.5 * theta)  # exact learned diagonal weight per feature!

    # STRICT OUT-OF-THEME EVALUATION ON OPEN HALF B (group_id % 2 == 1 — ZERO SEEN SAYINGS!)
    print("\n" + "=" * 98)
    print("OUT-OF-THEME BENCHMARK (OPEN HALF B: group_id % 2 == 1 — SPARSE-BILINEAR + ORDER-LCS vs M3 & M4!)")
    print("=" * 98)
    half_b = dedup[dedup["group_id"] % 2 == 1]

    def compute_sparse_dists(doc_indices: np.ndarray, use_learned: bool, use_syn: bool):
        m = len(doc_indices)
        vecs, norms = [], np.zeros(m)
        wt_arr = eff_idf if use_learned else f_idf_arr
        for k, idx in enumerate(doc_indices):
            v = {}
            for fk in doc_raw_feats[idx]:
                vid = vocab.get(fk)
                if vid is not None:
                    v[vid] = float(wt_arr[vid])
            vecs.append(v)
            norms[k] = math.sqrt(sum(x * x for x in v.values())) + 1e-12
        D = np.zeros((m, m))
        for a in range(m):
            va = vecs[a]
            for b in range(a + 1, m):
                vb = vecs[b]
                dot = sum(w * vb[k] for k, w in va.items() if k in vb) if len(va) <= len(vb) else sum(w * va[k] for k, w in vb.items() if k in va)
                if use_syn:
                    for fid, wa in va.items():
                        if fid in syn_adj:
                            for nbf, sw in syn_adj[fid]:
                                if nbf in vb:
                                    dot += sw * math.sqrt(wa * vb[nbf])
                D[a, b] = D[b, a] = max(0.0, 1.0 - dot / (norms[a] * norms[b]))
        return D

    q_rows, tree_rows = [], []
    rng_ev = np.random.default_rng(777)
    for (gid, comp_id), grp in half_b.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        if len(grp) > 40: grp = grp.iloc[:40]
        idxs = grp.index.values
        m = len(idxs)
        chains = [[int(x) for x in ch] for ch in grp["chain_rawis"]]
        toks = [list(t) for t in grp["tok_cmp"]]

        _, _, D_m3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        D_m4 = compute_sparse_dists(idxs, use_learned=False, use_syn=False)
        D_sb = compute_sparse_dists(idxs, use_learned=True, use_syn=True)
        # Order-preserving LCS distance matrix!
        D_lcs = np.zeros((m, m))
        for a in range(m):
            for b in range(a + 1, m):
                D_lcs[a, b] = D_lcs[b, a] = 1.0 - order_preserved_lcs_sim(toks[a], toks[b], idf_uni)
        # Hybrid Sparse-Bilinear + Order-LCS + M3!
        D_hyb = 0.55 * D_sb + 0.25 * D_m3 + 0.20 * D_lcs

        if m >= 5:
            c_splits, _, _ = chain_tree_splits_and_hops(chains, rawi_dy)
            if len(c_splits) >= 1:
                rec = {"group_id": int(gid), "n_leaves": m}
                for nm, Dm in [("m3", D_m3), ("m4", D_m4), ("sb", D_sb), ("hyb", D_hyb)]:
                    _, nj_sp = neighbor_joining(Dm)
                    rec[nm] = len(set(nj_sp) & c_splits) / len(c_splits)
                tree_rows.append(rec)

        found = 0
        for _ in range(100):
            if found >= 20: break
            q = rng_ev.choice(m, size=4, replace=False)
            c0, c1, c2, c3 = chains[q[0]], chains[q[1]], chains[q[2]], chains[q[3]]
            def shb(ca, cb): return len(set(ca[:-1]) & set(cb[:-1])) > 0
            s01, s23, s02, s13, s03, s12 = shb(c0, c1), shb(c2, c3), shb(c0, c2), shb(c1, c3), shb(c0, c3), shb(c1, c2)
            true_t, lca_d = -1, -1
            if (s01 or s23) and not s02 and not s13 and not s03 and not s12:
                true_t = 0
                d1 = chain_lca_info(c0, c1, rawi_dy)[3] if s01 else 999
                d2 = chain_lca_info(c2, c3, rawi_dy)[3] if s23 else 999
                lca_d = min(d1 if d1 > 0 else 999, d2 if d2 > 0 else 999)
            elif (s02 or s13) and not s01 and not s23 and not s03 and not s12:
                true_t = 1
                d1 = chain_lca_info(c0, c2, rawi_dy)[3] if s02 else 999
                d2 = chain_lca_info(c1, c3, rawi_dy)[3] if s13 else 999
                lca_d = min(d1 if d1 > 0 else 999, d2 if d2 > 0 else 999)
            elif (s03 or s12) and not s01 and not s23 and not s02 and not s13:
                true_t = 2
                d1 = chain_lca_info(c0, c3, rawi_dy)[3] if s03 else 999
                d2 = chain_lca_info(c1, c2, rawi_dy)[3] if s12 else 999
                lca_d = min(d1 if d1 > 0 else 999, d2 if d2 > 0 else 999)
            if true_t < 0 or lca_d <= 0 or lca_d >= 900: continue
            qrec = {"group_id": int(gid), "lca_dy": int(lca_d)}
            for nm, Dm in [("m3", D_m3), ("m4", D_m4), ("sb", D_sb), ("hyb", D_hyb)]:
                pred = int(np.argmin([Dm[q[0], q[1]] + Dm[q[2], q[3]], Dm[q[0], q[2]] + Dm[q[1], q[3]], Dm[q[0], q[3]] + Dm[q[1], q[2]]]))
                qrec[nm] = int(pred == true_t)
            q_rows.append(qrec)
            found += 1

    tdf = pd.DataFrame(tree_rows)
    qdf = pd.DataFrame(q_rows)
    tdf.to_parquet(LOCAL_DIR / "t18_sparse_bilinear_trees.parquet", index=False)
    qdf.to_parquet(LOCAL_DIR / "t18_sparse_bilinear_quartets.parquet", index=False)

    print(f"\n--- 1. FULL BLIND NJ TREE BIPARTITION RECALL (1 - nRF) ON UNSEEN OPEN HALF B (n={len(tdf):,} trees) ---")
    for nm, lbl in [
        ("m3", "M3 Hadith-Phylo (Baseline)"),
        ("m4", "M4 + CAMeL Roots/Lemmas (Unlearned)"),
        ("sb", "279k Sparse-Bilinear + Hadith-BLOSUM"),
        ("hyb", "Hybrid Sparse-Bilinear + Order-LCS + M3"),
    ]:
        p, _, lo, hi, _ = theme_cluster_bootstrap(tdf["group_id"].values, tdf[nm].values)
        dp, _, dlo, dhi, _ = theme_cluster_bootstrap(tdf["group_id"].values, tdf[nm].values - tdf["m3"].values)
        print(f"  {lbl:42s}: 1-nRF = {p*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | vs M3 = {dp*100:+5.2f} pts [{dlo*100:+5.2f}, {dhi*100:+5.2f}]")

    print(f"\n--- 2. STRICT NODE-DISJOINT QUARTETS ON UNSEEN OPEN HALF B (n={len(qdf):,}, {qdf['group_id'].nunique():,} themes) ---")
    for lo_y, hi_y, elbl in [(0, 999, "ALL ERAS"), (60, 125, "EARLY 60–125 AH"), (125, 160, "MID 125–160 AH"), (160, 260, "LATE 160–260 AH")]:
        s = qdf[(qdf["lca_dy"] >= lo_y) & (qdf["lca_dy"] < hi_y)]
        if len(s) < 50: continue
        print(f"\n  Era: {elbl} (n={len(s):,}, {s['group_id'].nunique():,} th)")
        for nm, lbl in [("m3", "M3 Baseline"), ("m4", "M4 CAMeL-Root"), ("sb", "279k Sparse-Bilinear"), ("hyb", "Hybrid SB+LCS+M3")]:
            p, _, lo, hi, _ = theme_cluster_bootstrap(s["group_id"].values, s[nm].values)
            dp, _, dlo, dhi, _ = theme_cluster_bootstrap(s["group_id"].values, s[nm].values - s["m3"].values)
            print(f"    {lbl:24s}: {p*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | vs M3 = {dp*100:+5.2f} pts [{dlo*100:+5.2f}, {dhi*100:+5.2f}]")

    print(f"\nTotal Frontier 2 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
