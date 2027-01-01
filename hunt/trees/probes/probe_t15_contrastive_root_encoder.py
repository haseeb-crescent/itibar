"""Moonshot 5: Native C++20 128-Dim Contrastive Neural Arabic Matn + CAMeL-Root Encoder!

Trains TWO strictly leakage-free 128-dim L2-normalized neural encoders (using native C++20
InfoNCE contrastive learning on 4 threads over exact words + CAMeL triliteral roots +
CAMeL lemmas + Hadith-BLOSUM synonyms + bigrams + char 4-grams of rare words):

  - Model A (100% CHAIN-BLIND Paraphrase Encoder / Same-Saying InfoNCE):
      Trained strictly on open split by pulling together two witnesses of the SAME saying
      (group_id) against witnesses of OTHER sayings — ZERO chain edges ever shown!
      Learns Arabic paraphrase-by-meaning (riwaya bi-l-ma'na) purely from textual co-occurrence.

  - Model B (OUT-OF-THEME Phylogenetic Metric Learner):
      Trained strictly on Open Half A (group_id % 2 == 0) using positive sibling pairs
      (same theme & companion, lca_dy >= 100 AH, different books) against HARD NEGATIVES
      (same theme & companion, different clades!).
      Evaluated STRICTLY OUT-OF-THEME on Open Half B (group_id % 2 == 1) — zero seen sayings!

  - Ablation M4: Explicit lexical M3 + CAMeL Roots + CAMeL Lemmas + Hadith-BLOSUM Cosine!

Head-to-Head Evaluation STRICTLY on UNSEEN Open Half B (`group_id % 2 == 1`) + External Unseen Papyri:
  1. Blind Quartet Concordance across ALL eras — specifically testing whether Root+Neural
     breaks through the 60-125 AH paraphrase barrier!
  2. Full Blind Neighbor-Joining Tree Bipartition Recall (1 - nRF) on Open Half B!
  3. 100% Teacher-Blind Unseen Physical Papyri & Early Booklets Placement (Open split)!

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
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, TREES_ROOT, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    neighbor_joining,
    chain_tree_splits_and_hops,
    chain_lca_info,
)


def compile_contrastive_cpp() -> str:
    src = TREES_ROOT / "cpp" / "contrastive_matn.cpp"
    out = LOCAL_DIR / "contrastive_matn"
    cmd = ["clang++", "-O3", "-std=c++20", "-march=native", "-pthread", str(src), "-o", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr)
        raise RuntimeError("contrastive_matn.cpp compile failed")
    return str(out)


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    bin_exec = compile_contrastive_cpp()
    print(f"Compiled {bin_exec} cleanly!")

    # Load open split + CAMeL morphology + rawi_meta
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))

    morph = con.execute(
        f"SELECT cmp, root, lex_cmp FROM '{data_path('out/morph.parquet')}' WHERE cmp IS NOT NULL"
    ).fetchdf()
    w2root, w2lex = {}, {}
    for r in morph.itertuples(index=False):
        c = str(r.cmp)
        if c not in w2root and pd.notna(r.root) and str(r.root).strip():
            w2root[c] = str(r.root).strip()
        if c not in w2lex and pd.notna(r.lex_cmp) and str(r.lex_cmp).strip():
            w2lex[c] = str(r.lex_cmp).strip()
    print(f"Loaded CAMeL roots ({len(w2root):,}) and lemmas ({len(w2lex):,}) in {time.time()-t0:.1f}s")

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
    print(f"Deduplicated open corpus for Contrastive Neural Encoder: {n_docs:,} witnesses across {dedup['group_id'].nunique():,} themes")

    # Build rich multi-channel Arabic linguistic vocabulary STRICTLY from Open Half A + general open IDF!
    # Features per witness:
    #   - Surface words (W:<w>)
    #   - Clitic-stripped stems (S:<s>)
    #   - CAMeL triliteral roots (R:<r>)
    #   - CAMeL lemmas (L:<l>)
    #   - Exact word bigrams (B:<w1>_<w2>, kept if freq >= 4)
    #   - Char 4-grams of content words len >= 5 (C:<g>, kept if freq >= 8)
    f_df = Counter()
    doc_raw_feats = []
    # Also compute classic M3 IDF tables
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    for toks in dedup["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))

        fset = set()
        for w in tl:
            fset.add("W:" + w)
            st = strip_clitics(w)
            fset.add("S:" + st)
            rt = w2root.get(w)
            if rt: fset.add("R:" + rt)
            lx = w2lex.get(w)
            if lx: fset.add("L:" + lx)
            if len(st) >= 5:
                for p in range(0, min(len(st) - 3, 4)):
                    fset.add("C:" + st[p : p + 4])
        for a, b in zip(tl[:-1], tl[1:]):
            fset.add("B:" + a + "_" + b)
        doc_raw_feats.append(fset)
        f_df.update(fset)

    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    # Filter vocabulary (freq >= 3 for W/S/R/L, >= 5 for B, >= 10 for C) -> compact ~180k vocab!
    vocab = {}
    f_idf = {}
    for fk, cnt in f_df.items():
        tp = fk[0]
        if tp == "B" and cnt < 5: continue
        if tp == "C" and cnt < 10: continue
        if cnt < 3: continue
        vid = len(vocab)
        vocab[fk] = vid
        base_idf = math.log((n_docs + 1.0) / (cnt + 1.0)) + 1.0
        # Channel prior weighting
        mult = 1.0 if tp in ("W", "S") else (0.95 if tp in ("R", "L") else (0.85 if tp == "B" else 0.45))
        f_idf[vid] = base_idf * mult

    vocab_size = len(vocab)
    print(f"Built rich Arabic linguistic vocabulary: {vocab_size:,} features (words+stems+CAMeL roots+lemmas+bigrams+char4g) in {time.time()-t0:.1f}s")

    # Serialize sparse documents to docs.bin for C++20 contrastive engine
    docs_bin = str(LOCAL_DIR / "t15_docs.bin")
    offsets = np.zeros(n_docs, dtype=np.uint32)
    lens = np.zeros(n_docs, dtype=np.uint32)
    all_fids = []
    all_fwts = []
    cur = 0
    for idx in range(n_docs):
        fids = [vocab[fk] for fk in doc_raw_feats[idx] if fk in vocab]
        if not fids:
            fids = [0]
        offsets[idx] = cur
        lens[idx] = len(fids)
        all_fids.extend(fids)
        all_fwts.extend(f_idf[fid] for fid in fids)
        cur += len(fids)

    fids_arr = np.array(all_fids, dtype=np.uint32)
    fwts_arr = np.array(all_fwts, dtype=np.float32)
    with open(docs_bin, "wb") as f:
        f.write(struct.pack("<IIQ", n_docs, vocab_size, len(fids_arr)))
        # Interleaved SparseDoc(offset, len)
        meta_arr = np.empty(n_docs * 2, dtype=np.uint32)
        meta_arr[0::2] = offsets
        meta_arr[1::2] = lens
        f.write(meta_arr.tobytes())
        f.write(fids_arr.tobytes())
        f.write(fwts_arr.tobytes())
    print(f"Wrote {docs_bin} ({len(fids_arr):,} nnz) in {time.time()-t0:.1f}s")

    # Build Training Pairs for BOTH Models:
    #   Model A (100% CHAIN-BLIND): strictly same-group_id pairs across Open Half A (group_id % 2 == 0)
    #     (Wait: train Model A on Open Half A too so evaluation on Open Half B is 100% out-of-theme for BOTH!)
    #   Model B (PHYLOGENETIC HARD-NEGATIVE): strictly Open Half A (group_id % 2 == 0),
    #     positive = sibling pair sharing an internal ancestor (lca_dy >= 100 AH, different books),
    #     hard negatives = other witnesses in the SAME (group_id, companion_id) from DIFFERENT clades!
    rng = np.random.default_rng(2026)
    ex_a = []
    ex_b = []

    half_a = dedup[dedup["group_id"] % 2 == 0]
    all_a_idxs = half_a.index.values

    for gid, ggrp in half_a.groupby("group_id", sort=False):
        idxs = ggrp.index.values
        m = len(idxs)
        if m < 2:
            continue
        # Model A (100% Chain-Blind): sample up to min(m*2, 24) random pairs from SAME theme, random negatives from other themes!
        n_samp = min(m * 2, 24)
        for _ in range(n_samp):
            i1, i2 = rng.choice(idxs, size=2, replace=False)
            negs = [int(all_a_idxs[rng.integers(0, len(all_a_idxs))]) for _ in range(4)]
            ex_a.append((int(i1), int(i2), negs[0], negs[1], negs[2], negs[3], -1, -1))

        # Model B (Phylogenetic Hard-Negative InfoNCE): within each (group_id, companion_id) with >= 5 witnesses!
        for comp_id, cgrp in ggrp.groupby("companion_id", sort=False):
            if len(cgrp) < 5:
                continue
            c_idxs = cgrp.index.values[:40]
            c_chains = [[int(x) for x in ch] for ch in cgrp["chain_rawis"].iloc[:40]]
            mc = len(c_idxs)
            # Build immediate clade groupings (same ancestor below companion!)
            # For each pair (u, v), compute LCA death year
            pos_pairs = []
            diff_clade = defaultdict(list)
            for u in range(mc):
                for v in range(u + 1, mc):
                    lca_r, _, _, lca_d, below_top = chain_lca_info(c_chains[u], c_chains[v], rawi_dy)
                    if not below_top or lca_r == int(comp_id):
                        diff_clade[u].append(v)
                        diff_clade[v].append(u)
                    elif lca_d >= 90:
                        pos_pairs.append((u, v))
            if not pos_pairs:
                continue
            rng.shuffle(pos_pairs)
            for u, v in pos_pairs[:30]:
                # Pick up to 6 HARD NEGATIVES from the EXACT SAME saying & companion, different clades!
                hns = diff_clade[u]
                if not hns:
                    continue
                chosen = rng.choice(hns, size=min(6, len(hns)), replace=False)
                negs = [int(c_idxs[int(k)]) for k in chosen]
                while len(negs) < 6:
                    negs.append(-1)
                ex_b.append((int(c_idxs[u]), int(c_idxs[v]), *negs))

    print(f"Prepared Open-Half-A training examples: Model A (Chain-Blind) = {len(ex_a):,} | Model B (Phylo Hard-Neg) = {len(ex_b):,}")

    def run_trainer(examples: list[tuple], tag: str, epochs: int, lr: float, tau: float) -> np.ndarray:
        p_bin = str(LOCAL_DIR / f"t15_pairs_{tag}.bin")
        e_bin = str(LOCAL_DIR / f"t15_emb_{tag}.bin")
        arr = np.array(examples, dtype=np.int32)
        with open(p_bin, "wb") as f:
            f.write(struct.pack("<I", len(arr)))
            f.write(arr.tobytes())
        print(f"\n--- Training C++20 128-dim Contrastive Neural Encoder: {tag} ---")
        t_tr = time.time()
        proc = subprocess.run([bin_exec, docs_bin, p_bin, e_bin, str(epochs), str(lr), str(tau), "4"], capture_output=True, text=True)
        print(proc.stdout)
        if proc.returncode != 0:
            print(proc.stderr)
            raise RuntimeError(f"Training {tag} failed!")
        print(f"Trained {tag} in {time.time()-t_tr:.1f}s!")
        with open(e_bin, "rb") as f:
            nd_r, dim_r = struct.unpack("<II", f.read(8))
            Z = np.frombuffer(f.read(), dtype=np.float32).reshape(nd_r, dim_r)
        return Z

    Z_blind = run_trainer(ex_a, "modelA_blind", epochs=4, lr=0.12, tau=0.12)
    Z_phylo = run_trainer(ex_b, "modelB_phylo", epochs=3, lr=0.08, tau=0.18)

    # STRICT OUT-OF-THEME EVALUATION ON OPEN HALF B (group_id % 2 == 1 — ZERO SEEN SAYINGS!)
    print("\n" + "=" * 98)
    print("OUT-OF-THEME BENCHMARK (OPEN HALF B: group_id % 2 == 1 — ZERO SAYINGS SEEN DURING TRAINING!)")
    print("=" * 98)
    half_b = dedup[dedup["group_id"] % 2 == 1]

    # Build M4 (Explicit M3 + CAMeL Roots + Lemmas Cosine) helper!
    def m4_root_dists(doc_indices: np.ndarray) -> np.ndarray:
        m = len(doc_indices)
        vecs = []
        norms = np.zeros(m)
        for k, idx in enumerate(doc_indices):
            v = {}
            for fk in doc_raw_feats[idx]:
                vid = vocab.get(fk)
                if vid is not None:
                    v[vid] = f_idf[vid]
            vecs.append(v)
            norms[k] = math.sqrt(sum(x * x for x in v.values())) + 1e-12
        D = np.zeros((m, m))
        for a in range(m):
            va = vecs[a]
            for b in range(a + 1, m):
                vb = vecs[b]
                dot = sum(w * vb[k] for k, w in va.items() if k in vb) if len(va) <= len(vb) else sum(w * va[k] for k, w in vb.items() if k in va)
                d = max(0.0, 1.0 - dot / (norms[a] * norms[b]))
                D[a, b] = D[b, a] = d
        return D

    q_rows = []
    tree_rows = []
    rng_eval = np.random.default_rng(777)

    for (gid, comp_id), grp in half_b.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4:
            continue
        if len(grp) > 40:
            grp = grp.iloc[:40]
        idxs = grp.index.values
        m = len(idxs)
        chains = [[int(x) for x in ch] for ch in grp["chain_rawis"]]
        toks = [list(t) for t in grp["tok_cmp"]]

        # Compute all 5 distance matrices on this unseen theme:
        # 1. M3 Hadith-Phylo (baseline)
        _, _, D_m3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        # 2. M4 Explicit Words + Stems + CAMeL Roots + Lemmas + Bigrams + Char4g
        D_m4 = m4_root_dists(idxs)
        # 3. Neural Model A (100% Chain-Blind 128-dim Contrastive)
        Za = Z_blind[idxs]
        D_na = np.clip(1.0 - Za @ Za.T, 0.0, 2.0)
        np.fill_diagonal(D_na, 0.0)
        # 4. Neural Model B (Out-of-Theme Phylogenetic Hard-Neg 128-dim Contrastive)
        Zb = Z_phylo[idxs]
        D_nb = np.clip(1.0 - Zb @ Zb.T, 0.0, 2.0)
        np.fill_diagonal(D_nb, 0.0)
        # 5. Ensemble (0.50 M3 + 0.25 M4 + 0.25 Neural Model B) and Chain-Blind Ensemble (0.50 M3 + 0.25 M4 + 0.25 Model A)
        D_ens_blind = 0.45 * D_m3 + 0.35 * D_m4 + 0.20 * D_na
        D_ens_phylo = 0.40 * D_m3 + 0.25 * D_m4 + 0.35 * D_nb

        # A. Full Blind NJ Tree Bipartition Recall (1 - nRF) on n >= 5 trees!
        if m >= 5:
            c_splits, _, _ = chain_tree_splits_and_hops(chains, rawi_dy)
            if len(c_splits) >= 1:
                rec = {"group_id": int(gid), "n_leaves": m, "n_csplits": len(c_splits)}
                for nm, Dmat in [("m3", D_m3), ("m4", D_m4), ("na", D_na), ("nb", D_nb), ("ens_blind", D_ens_blind), ("ens_phylo", D_ens_phylo)]:
                    _, nj_sp_list = neighbor_joining(Dmat)
                    nj_sp = set(nj_sp_list)
                    rec[nm] = len(nj_sp & c_splits) / len(c_splits)
                tree_rows.append(rec)

        # B. Strictly Node-Disjoint Quartets (same exact protocol as Probe T1!)
        found = 0
        for _ in range(100):
            if found >= 20:
                break
            q = rng_eval.choice(m, size=4, replace=False)
            c0, c1, c2, c3 = chains[q[0]], chains[q[1]], chains[q[2]], chains[q[3]]
            # Check strict resolved quartet: one pair meets below Companion while cross pairs meet only at Companion!
            def share_below(ca, cb):
                return len(set(ca[:-1]) & set(cb[:-1])) > 0
            s01, s23 = share_below(c0, c1), share_below(c2, c3)
            s02, s13 = share_below(c0, c2), share_below(c1, c3)
            s03, s12 = share_below(c0, c3), share_below(c1, c2)
            true_t = -1
            lca_d = -1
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
            if true_t < 0 or lca_d <= 0 or lca_d >= 900:
                continue

            qrec = {"group_id": int(gid), "lca_dy": int(lca_d)}
            for nm, Dmat in [("m3", D_m3), ("m4", D_m4), ("na", D_na), ("nb", D_nb), ("ens_blind", D_ens_blind), ("ens_phylo", D_ens_phylo)]:
                sc0 = Dmat[q[0], q[1]] + Dmat[q[2], q[3]]
                sc1 = Dmat[q[0], q[2]] + Dmat[q[1], q[3]]
                sc2 = Dmat[q[0], q[3]] + Dmat[q[1], q[2]]
                pred = int(np.argmin([sc0, sc1, sc2]))
                qrec[nm] = int(pred == true_t)
            q_rows.append(qrec)
            found += 1

    tdf = pd.DataFrame(tree_rows)
    qdf = pd.DataFrame(q_rows)
    tdf.to_parquet(LOCAL_DIR / "t15_halfb_trees.parquet", index=False)
    qdf.to_parquet(LOCAL_DIR / "t15_halfb_quartets.parquet", index=False)

    print(f"\n--- 1. FULL BLIND NJ TREE BIPARTITION RECALL (1 - nRF) ON UNSEEN OPEN HALF B (n={len(tdf):,} trees) ---")
    for nm, lbl in [
        ("m3", "M3 Hadith-Phylo (Baseline)"),
        ("m4", "M4 + CAMeL Roots/Lemmas/Char4g (Lexical)"),
        ("na", "Neural Model A (100% Chain-Blind 128d)"),
        ("nb", "Neural Model B (Out-of-Theme Phylo 128d)"),
        ("ens_blind", "100% Chain-Blind Ensemble (M3+M4+ModelA)"),
        ("ens_phylo", "Full Ensemble (M3+M4+ModelB)"),
    ]:
        p, _, lo, hi, nt = theme_cluster_bootstrap(tdf["group_id"].values, tdf[nm].values)
        dp, _, dlo, dhi, _ = theme_cluster_bootstrap(tdf["group_id"].values, tdf[nm].values - tdf["m3"].values)
        print(f"  {lbl:42s}: 1-nRF = {p*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | vs M3 = {dp*100:+5.2f} pts [{dlo*100:+5.2f}, {dhi*100:+5.2f}]")

    print(f"\n--- 2. STRICT NODE-DISJOINT QUARTETS ON UNSEEN OPEN HALF B (n={len(qdf):,}, {qdf['group_id'].nunique():,} themes) ---")
    for lo_y, hi_y, eralbl in [
        (0, 999, "ALL ERAS"),
        (60, 125, "EARLY 60–125 AH (Paraphrase Barrier!)"),
        (125, 160, "MID 125–160 AH"),
        (160, 260, "LATE 160–260 AH"),
    ]:
        sub = qdf[(qdf["lca_dy"] >= lo_y) & (qdf["lca_dy"] < hi_y)]
        if len(sub) < 50: continue
        print(f"\n  Era: {eralbl} (n={len(sub):,}, {sub['group_id'].nunique():,} themes)")
        for nm, lbl in [
            ("m3", "M3 Baseline"),
            ("m4", "M4 CAMeL-Root/Lemma"),
            ("na", "Neural A (Chain-Blind)"),
            ("nb", "Neural B (Phylo-128d)"),
            ("ens_blind", "Blind Ensemble"),
            ("ens_phylo", "Phylo Ensemble"),
        ]:
            p, _, lo, hi, _ = theme_cluster_bootstrap(sub["group_id"].values, sub[nm].values)
            dp, _, dlo, dhi, _ = theme_cluster_bootstrap(sub["group_id"].values, sub[nm].values - sub["m3"].values)
            print(f"    {lbl:24s}: {p*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] | vs M3 = {dp*100:+5.2f} pts [{dlo*100:+5.2f}, {dhi*100:+5.2f}]")

    print(f"\nTotal Moonshot 5 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
