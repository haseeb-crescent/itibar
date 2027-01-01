r"""Pre-Registered Wave 4 Vault Verification (Opening #3: Claims 8, 9, 10, 11, 12).

STRICT VAULT DISCIPLINE:
  Requires TREES_ALLOW_VAULT=1.
  Must be committed BEFORE execution alongside pre-registered falsification criteria
  in hunt/trees/VAULT_LOG.md. Run ONCE and log every pass AND miss honestly.

All models, IDF tables, CAMeL POS clocks, and 279k sparse-bilinear weights are frozen
strictly from the 80% OPEN split (zero vault training or tuning!), then evaluated cold
on the locked 20% vault (zlib.crc32(str(group_id).encode()) % 5 == 0):
  - Claim 8:  Linguistic Carbon-Dating of Lone (Gharib) Hadiths (Lexical + Zero-Topic POS Skeleton)
  - Claim 9:  C++20 FastME (BME-SPR) Clade Confidence Calibration (AUC & Ultra-Strong Precision)
  - Claim 10: 279k Sparse-Bilinear + Hadith-BLOSUM + Positional Order-LCS Quartet Lift Across All Eras
  - Claim 11: Musnad al-Rabi' Internal Compilation Seam & Medinan Muwatta' Archetype
  - Claim 12: Galton-Watson Branching-Centroid Arrow of Time & Intra-Teacher Age-Cohort Drift
"""
from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, chain_tree_splits_and_hops, chain_lca_info
from hunt.trees.probes.probe_t18_sparse_bilinear_metric import order_preserved_lcs_sim


def main() -> None:
    if os.environ.get("TREES_ALLOW_VAULT") != "1":
        raise SystemExit("REFUSED: Set TREES_ALLOW_VAULT=1 only AFTER pre-registering Claims 8-12 in VAULT_LOG.md!")

    t0 = time.time()
    con = get_con(4)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    vdf = pd.read_parquet(LOCAL_DIR / "vault_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_city = {}
    for rid, iq, dp in zip(rawis["rawi_id"].astype(int), rawis["iqama"], rawis["death_place"]):
        s = ""
        if isinstance(iq, (list, np.ndarray)) and len(iq) > 0: s = str(iq[0]).strip()
        elif pd.notna(iq) and str(iq).strip() not in ("", "None", "nan", "[]"): s = str(iq).split(",")[0].strip()
        elif pd.notna(dp) and str(dp).strip() not in ("", "None", "nan"): s = str(dp).strip()
        rawi_city[rid] = s

    morph = con.execute(f"SELECT cmp, root, lex_cmp, pos FROM '{data_path('out/morph.parquet')}' WHERE cmp IS NOT NULL").fetchdf()
    w2root, w2lex, w2pos = {}, {}, {}
    for r in morph.itertuples(index=False):
        c = str(r.cmp)
        if c not in w2root and pd.notna(r.root) and str(r.root).strip(): w2root[c] = str(r.root).strip()
        if c not in w2lex and pd.notna(r.lex_cmp) and str(r.lex_cmp).strip(): w2lex[c] = str(r.lex_cmp).strip()
        if c not in w2pos and pd.notna(r.pos) and str(r.pos).strip(): w2pos[c] = str(r.pos).strip()

    # Open-only IDF tables (zero vault leakage!)
    owork = open_df[
        (open_df["attrib_basis"] == "single") & (open_df["kind"] == "full") & (open_df["copy_of"] < 0)
        & (open_df["book_year"] > 0) & (open_df["n_words"] >= 8) & (open_df["chain_len"] >= 3) & (open_df["companion_id"] > 0)
    ].copy()
    owork["eff_comp"] = np.where(owork["compiler_rawi"] > 0, owork["compiler_rawi"], -owork["book_id"])
    oded = owork.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"]).reset_index(drop=True)

    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_od = len(oded)
    for toks in oded["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_od + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_od + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_od + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    vwork = vdf[
        (vdf["attrib_basis"] == "single") & (vdf["kind"] == "full") & (vdf["copy_of"] < 0)
        & (vdf["book_year"] > 0) & (vdf["n_words"] >= 8) & (vdf["chain_len"] >= 3) & (vdf["companion_id"] > 0)
    ].copy()
    vwork["eff_comp"] = np.where(vwork["compiler_rawi"] > 0, vwork["compiler_rawi"], -vwork["book_id"])
    vded = vwork.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"]).reset_index(drop=True)

    results = {}

    # ==============================================================================================
    # CLAIM 8: LINGUISTIC CARBON-DATING OF LONE (GHARIB) HADITHS ON LOCKED VAULT!
    # ==============================================================================================
    print("=" * 96)
    print("CLAIM 8 (VAULT): LINGUISTIC CARBON-DATING OF LONE (GHARIB) HADITHS (LEXICAL & ZERO-TOPIC!)")
    print("=" * 96)
    FUNC_POS = {"prep", "conj", "conj_sub", "part", "part_neg", "part_fut", "part_interrog", "part_voc", "part_verb",
                "pron", "pron_dem", "pron_rel", "pron_interrog", "pron_exclam", "adv", "adv_rel", "adv_interrog"}

    def prep_cd(df_in):
        w = df_in[
            (df_in["attrib_basis"] == "single") & (df_in["kind"] == "full") & (df_in["copy_of"] < 0)
            & (df_in["book_year"] > 0) & (df_in["n_words"] >= 10) & (df_in["n_words"] <= 180) & (df_in["chain_len"] >= 2)
        ].copy().reset_index(drop=True)
        gs = w.groupby("group_id").agg(n_books=("book_id", "nunique"), earliest_by=("book_year", "min"))
        w = w.merge(gs, on="group_id", how="left")
        ia = (w["has_liar"] == 1) | (w["has_matruk"] == 1)
        coh = np.full(len(w), "other", dtype=object)
        coh[(w["n_books"] >= 5) & (w["all_trusted"] == 1)] = "Corroborated_Trusted"
        coh[(w["n_books"] >= 5) & ia] = "Corroborated_Accused"
        coh[(w["n_books"] == 1) & (w["all_trusted"] == 1)] = "Lone_Trusted"
        coh[(w["n_books"] == 1) & (w["all_trusted"] == 0) & (~ia)] = "Lone_WeakUnk"
        coh[(w["n_books"] == 1) & ia] = "Lone_Accused"
        w["cohort"] = coh
        return w

    ocd = prep_cd(open_df)
    vcd = prep_cd(vdf)

    # Fit vectorizers & Clocks A (Lexical+POS) and C (Zero-Topic Function-Word+POS Skeleton) STRICTLY on OPEN split!
    def make_texts(df_in):
        tw, tp, tf = [], [], []
        for tl in df_in["tok_cmp"]:
            tw.append(" ".join(tl))
            p_l = [w2pos.get(w, "UNK") for w in tl]
            tp.append(" ".join(p_l))
            tf.append(" ".join(w if p in FUNC_POS else ("<" + p + ">") for w, p in zip(tl, p_l)))
        return tw, tp, tf

    o_late_tr = ocd[(ocd["book_year"] >= 300) & (ocd["n_books"] >= 2) & ((ocd["earliest_by"] <= 235) | (ocd["earliest_by"] >= 320))].drop_duplicates(subset=["group_id"])
    otw, otp, otf = make_texts(o_late_tr)
    y_o = (o_late_tr["earliest_by"].values >= 320).astype(int)

    vec_w = TfidfVectorizer(min_df=5, max_features=35000, ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\S+").fit(otw)
    vec_p = TfidfVectorizer(min_df=8, max_features=4000, ngram_range=(1, 3), sublinear_tf=True, token_pattern=r"\S+").fit(otp)
    vec_f = TfidfVectorizer(min_df=8, max_features=12000, ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\S+").fit(otf)

    Xo_lex = hstack([vec_w.transform(otw), vec_p.transform(otp)]).tocsr()
    Xo_nt  = hstack([vec_f.transform(otf), vec_p.transform(otp)]).tocsr()
    clf_lex = LogisticRegression(C=1.0, max_iter=500, class_weight="balanced").fit(Xo_lex, y_o)
    clf_nt  = LogisticRegression(C=0.6, max_iter=500, class_weight="balanced").fit(Xo_nt, y_o)

    # Score strictly held-out LOCKED VAULT late-book witnesses (>=300 AH)!
    vev = vcd[(vcd["book_year"] >= 300) & (vcd["cohort"] != "other")].copy()
    vtw, vtp, vtf = make_texts(vev)
    vev["lat_lex"] = clf_lex.decision_function(hstack([vec_w.transform(vtw), vec_p.transform(vtp)]).tocsr())
    vev["lat_nt"]  = clf_nt.decision_function(hstack([vec_f.transform(vtf), vec_p.transform(vtp)]).tocsr())
    vev["len_bin"] = pd.qcut(vev["n_words"], q=6, labels=False, duplicates="drop")
    vev["lex_fe"] = vev["lat_lex"] - vev.groupby(["book_id", "len_bin"])["lat_lex"].transform("mean")
    vev["nt_fe"]  = vev["lat_nt"]  - vev.groupby(["book_id", "len_bin"])["lat_nt"].transform("mean")
    cn_v = vev.groupby(["book_id", "len_bin"])["lat_lex"].transform("count")
    vev_f = vev[cn_v >= 6].copy()

    c8_out = {}
    for cname in ["Corroborated_Trusted", "Corroborated_Accused", "Lone_Trusted", "Lone_WeakUnk", "Lone_Accused"]:
        s = vev_f[vev_f["cohort"] == cname]
        if len(s) < 10: continue
        pl, _, ll, hl, nt = theme_cluster_bootstrap(s["group_id"].values, s["lex_fe"].values)
        pn, _, ln, hn, _  = theme_cluster_bootstrap(s["group_id"].values, s["nt_fe"].values)
        print(f"  {cname:22s} (n={len(s):5,d}, {nt:3,d} th): Book×Len FE(Lex)={pl:+.3f} [{ll:+.3f},{hl:+.3f}] | Zero-Topic={pn:+.3f} [{ln:+.3f},{hn:+.3f}]")
        c8_out[cname] = {"n": len(s), "n_th": nt, "lex_fe": [pl, ll, hl], "nt_fe": [pn, ln, hn]}
    v_lt, v_la, v_ct = vev_f[vev_f["cohort"] == "Lone_Trusted"], vev_f[vev_f["cohort"] == "Lone_Accused"], vev_f[vev_f["cohort"] == "Corroborated_Trusted"]
    auc_lt_la_lex = float(roc_auc_score(np.r_[np.zeros(len(v_lt)), np.ones(len(v_la))], np.r_[v_lt["lex_fe"], v_la["lex_fe"]]))
    auc_lt_la_nt  = float(roc_auc_score(np.r_[np.zeros(len(v_lt)), np.ones(len(v_la))], np.r_[v_lt["nt_fe"],  v_la["nt_fe"]]))
    auc_ct_la_lex = float(roc_auc_score(np.r_[np.zeros(len(v_ct)), np.ones(len(v_la))], np.r_[v_ct["lex_fe"], v_la["lex_fe"]]))
    auc_ct_lt_lex = float(roc_auc_score(np.r_[np.zeros(len(v_ct)), np.ones(len(v_lt))], np.r_[v_ct["lex_fe"], v_lt["lex_fe"]]))
    print(f"  VAULT AUC(Lone_Trusted vs Lone_Accused):         Lex = {auc_lt_la_lex:.4f} | Zero-Topic = {auc_lt_la_nt:.4f}")
    print(f"  VAULT AUC(Corroborated_Trusted vs Lone_Accused): Lex = {auc_ct_la_lex:.4f}")
    print(f"  VAULT AUC(Corroborated_Trusted vs Lone_Trusted): Lex = {auc_ct_lt_lex:.4f}")
    c8_out["aucs"] = {"lt_vs_la_lex": auc_lt_la_lex, "lt_vs_la_nt": auc_lt_la_nt, "ct_vs_la_lex": auc_ct_la_lex, "ct_vs_lt_lex": auc_ct_lt_lex}
    results["claim8_carbon_dating"] = c8_out

    # ==============================================================================================
    # CLAIM 9: C++20 FastME (BME-SPR) CLADE CONFIDENCE CALIBRATION ON LOCKED VAULT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 9 (VAULT): C++20 FastME (BME-SPR) CLADE CONFIDENCE CALIBRATION")
    print("=" * 96)
    fm_bin = str(LOCAL_DIR / "fastme_bme_spr")
    vin_bin = str(LOCAL_DIR / "w4_vault_fastme_in.bin")
    vout_csv = str(LOCAL_DIR / "w4_vault_fastme_out.csv")
    v_truth = {}
    with open(vin_bin, "wb") as f:
        f.write(struct.pack("<I", 0))
        tw = 0
        for (gid, comp_id), grp in vded.groupby(["group_id", "companion_id"], sort=False):
            if len(grp) < 5: continue
            if len(grp) > 35: grp = grp.iloc[:35]
            rows = list(grp.itertuples(index=False))
            L = len(rows)
            c_splits, _, _ = chain_tree_splits_and_hops([[int(x) for x in r.chain_rawis] for r in rows], rawi_dy)
            if len(c_splits) == 0: continue
            fm = (1 << L) - 1
            c_masks = set()
            for fs in c_splits:
                mk = 0
                for ix in fs: mk |= (1 << ix)
                if (mk & 1) == 0: mk = fm ^ mk
                c_masks.add(mk)
            _, _, D3 = pairwise_dists([list(r.tok_cmp) for r in rows], idf_uni, idf_bi, idf_st)
            f.write(struct.pack("<qi", int(gid), L))
            f.write(D3.astype(np.float32).tobytes())
            v_truth[tw] = (int(gid), L, c_masks)
            tw += 1
        f.seek(0)
        f.write(struct.pack("<I", tw))
    subprocess.run([fm_bin, vin_bin, vout_csv, "4"], capture_output=True, text=True, check=True)
    fsdf = pd.read_csv(vout_csv)
    nj_bt, bme_bt = defaultdict(set), defaultdict(set)
    cal = []
    for r in fsdf.itertuples(index=False):
        ti, mk = int(r.tree_idx), int(r.mask)
        if r.in_nj: nj_bt[ti].add(mk)
        if r.in_bme:
            bme_bt[ti].add(mk)
            g, L, cm = v_truth[ti]
            cal.append((g, float(r.bme_margin), int(mk in cm)))
    cdf = pd.DataFrame(cal, columns=["group_id", "margin", "is_true"])
    auc_fm = float(roc_auc_score(cdf["is_true"], cdf["margin"]))
    s_wk = cdf[cdf["margin"] < 0.01]
    s_ul = cdf[cdf["margin"] >= 0.14]
    pwk, _, lwk, hwk, _ = theme_cluster_bootstrap(s_wk["group_id"].values, s_wk["is_true"].values)
    pul, _, lul, hul, nt_ul = theme_cluster_bootstrap(s_ul["group_id"].values, s_ul["is_true"].values)
    rec_nj = np.mean([len(nj_bt[t] & cm) / len(cm) for t, (g, L, cm) in v_truth.items()])
    rec_bme = np.mean([len(bme_bt[t] & cm) / len(cm) for t, (g, L, cm) in v_truth.items()])
    print(f"  Vault trees (n={len(v_truth):,}): NJ 1-nRF = {rec_nj*100:.2f}% | FastME(BME-SPR) = {rec_bme*100:.2f}%")
    print(f"  Vault Clade Calibration (n={len(cdf):,} clades): AUC(bme_margin) = {auc_fm:.4f}")
    print(f"    Weak (<0.01, n={len(s_wk):,}): {pwk*100:.2f}% [{lwk*100:.2f}–{hwk*100:.2f}%] -> Ultra (>=0.14, n={len(s_ul):,}, {nt_ul} th): {pul*100:.2f}% [{lul*100:.2f}–{hul*100:.2f}%]!")
    results["claim9_fastme"] = {"n_trees": len(v_truth), "rec_nj": rec_nj, "rec_bme": rec_bme, "auc": auc_fm, "weak": [pwk, lwk, hwk], "ultra": [pul, lul, hul]}

    # ==============================================================================================
    # CLAIM 10: 279k SPARSE-BILINEAR + ORDER-LCS + M3 QUARTET LIFT ON LOCKED VAULT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 10 (VAULT): 279k SPARSE-BILINEAR + HADITH-BLOSUM + ORDER-LCS QUARTET LIFT ACROSS ERAS")
    print("=" * 96)
    # Rebuild EXACT same vocab ordering as probe_t18 (strictly from open dedup `oded`!) to load frozen `t18_weights.bin`!
    f_df = Counter()
    for toks in oded["tok_cmp"]:
        tl = list(toks)
        fs = set()
        for w in tl:
            fs.add("W:" + w)
            st = strip_clitics(w); fs.add("S:" + st)
            rt = w2root.get(w)
            if rt: fs.add("R:" + rt)
            lx = w2lex.get(w)
            if lx: fs.add("L:" + lx)
            if len(st) >= 5:
                for p in range(0, min(len(st) - 3, 4)): fs.add("C:" + st[p : p + 4])
        for a, b in zip(tl[:-1], tl[1:]): fs.add("B:" + a + "_" + b)
        f_df.update(fs)
    vocab, f_idf = {}, []
    for fk, cnt in f_df.items():
        tp = fk[0]
        if tp == "B" and cnt < 5: continue
        if tp == "C" and cnt < 10: continue
        if cnt < 3: continue
        vocab[fk] = len(vocab)
        mult = 1.0 if tp in ("W", "S") else (0.95 if tp in ("R", "L") else (0.85 if tp == "B" else 0.45))
        f_idf.append((math.log((n_od + 1.0) / (cnt + 1.0)) + 1.0) * mult)
    f_idf_arr = np.array(f_idf, dtype=np.float32)

    with open(LOCAL_DIR / "t18_weights.bin", "rb") as f:
        vs_r, ns_r = struct.unpack("<II", f.read(8))
        theta = np.frombuffer(f.read(vs_r * 4), dtype=np.float32)
        phi_syn = np.frombuffer(f.read(ns_r * 4), dtype=np.float32) if ns_r > 0 else np.zeros(0, dtype=np.float32)
    assert vs_r == len(vocab), f"Vocab mismatch: {vs_r} vs {len(vocab)}"
    eff_idf = f_idf_arr * np.exp(0.5 * theta)

    # Load frozen Half-A synonym edges from t18_syn.bin
    syn_adj = defaultdict(list)
    with open(LOCAL_DIR / "t18_syn.bin", "rb") as f:
        ns_f = struct.unpack("<I", f.read(4))[0]
        for eid in range(ns_f):
            u, v, bw = struct.unpack("<IIf", f.read(12))
            ew = 0.25 * bw * float(np.exp(phi_syn[eid]))
            syn_adj[u].append((v, ew)); syn_adj[v].append((u, ew))

    vq_rows = []
    rng_v = np.random.default_rng(777)
    for (gid, comp_id), grp in vded.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        if len(grp) > 40: grp = grp.iloc[:40]
        m = len(grp)
        chains = [[int(x) for x in ch] for ch in grp["chain_rawis"]]
        toks = [list(t) for t in grp["tok_cmp"]]
        _, _, D_m3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        # Sparse-Bilinear + Syn matrix
        vecs, norms = [], np.zeros(m)
        for k, tl in enumerate(toks):
            v = {}
            for w in tl:
                for fk in ("W:" + w, "S:" + strip_clitics(w)):
                    vid = vocab.get(fk)
                    if vid is not None: v[vid] = float(eff_idf[vid])
                rt = w2root.get(w)
                if rt and ("R:" + rt) in vocab: vid = vocab["R:" + rt]; v[vid] = float(eff_idf[vid])
                lx = w2lex.get(w)
                if lx and ("L:" + lx) in vocab: vid = vocab["L:" + lx]; v[vid] = float(eff_idf[vid])
                st = strip_clitics(w)
                if len(st) >= 5:
                    for p in range(0, min(len(st) - 3, 4)):
                        vid = vocab.get("C:" + st[p : p + 4])
                        if vid is not None: v[vid] = float(eff_idf[vid])
            for a, b in zip(tl[:-1], tl[1:]):
                vid = vocab.get("B:" + a + "_" + b)
                if vid is not None: v[vid] = float(eff_idf[vid])
            vecs.append(v)
            norms[k] = math.sqrt(sum(x * x for x in v.values())) + 1e-12
        D_sb = np.zeros((m, m))
        D_lcs = np.zeros((m, m))
        for a in range(m):
            va = vecs[a]
            for b in range(a + 1, m):
                vb = vecs[b]
                dot = sum(w * vb[k] for k, w in va.items() if k in vb) if len(va) <= len(vb) else sum(w * va[k] for k, w in vb.items() if k in va)
                for fid, wa in va.items():
                    if fid in syn_adj:
                        for nbf, sw in syn_adj[fid]:
                            if nbf in vb: dot += sw * math.sqrt(wa * vb[nbf])
                D_sb[a, b] = D_sb[b, a] = max(0.0, 1.0 - dot / (norms[a] * norms[b]))
                D_lcs[a, b] = D_lcs[b, a] = 1.0 - order_preserved_lcs_sim(toks[a], toks[b], idf_uni)
        D_hyb = 0.55 * D_sb + 0.25 * D_m3 + 0.20 * D_lcs

        found = 0
        for _ in range(100):
            if found >= 20: break
            q = rng_v.choice(m, size=4, replace=False)
            c0, c1, c2, c3 = chains[q[0]], chains[q[1]], chains[q[2]], chains[q[3]]
            def shb(ca, cb): return len(set(ca[:-1]) & set(cb[:-1])) > 0
            s01, s23, s02, s13, s03, s12 = shb(c0, c1), shb(c2, c3), shb(c0, c2), shb(c1, c3), shb(c0, c3), shb(c1, c2)
            tt, ld = -1, -1
            if (s01 or s23) and not s02 and not s13 and not s03 and not s12:
                tt = 0; ld = min(chain_lca_info(c0, c1, rawi_dy)[3] if s01 else 999, chain_lca_info(c2, c3, rawi_dy)[3] if s23 else 999)
            elif (s02 or s13) and not s01 and not s23 and not s03 and not s12:
                tt = 1; ld = min(chain_lca_info(c0, c2, rawi_dy)[3] if s02 else 999, chain_lca_info(c1, c3, rawi_dy)[3] if s13 else 999)
            elif (s03 or s12) and not s01 and not s23 and not s02 and not s13:
                tt = 2; ld = min(chain_lca_info(c0, c3, rawi_dy)[3] if s03 else 999, chain_lca_info(c1, c2, rawi_dy)[3] if s12 else 999)
            if tt < 0 or ld <= 0 or ld >= 900: continue
            o3 = int(int(np.argmin([D_m3[q[0], q[1]] + D_m3[q[2], q[3]], D_m3[q[0], q[2]] + D_m3[q[1], q[3]], D_m3[q[0], q[3]] + D_m3[q[1], q[2]]])) == tt)
            oh = int(int(np.argmin([D_hyb[q[0], q[1]] + D_hyb[q[2], q[3]], D_hyb[q[0], q[2]] + D_hyb[q[1], q[3]], D_hyb[q[0], q[3]] + D_hyb[q[1], q[2]]])) == tt)
            vq_rows.append((int(gid), int(ld), o3, oh))
            found += 1

    vqdf = pd.DataFrame(vq_rows, columns=["group_id", "lca_dy", "m3", "hyb"])
    c10_out = {}
    for lo_y, hi_y, lbl in [(0, 999, "ALL"), (60, 125, "60_125"), (125, 160, "125_160"), (160, 260, "160_260")]:
        s = vqdf[(vqdf["lca_dy"] >= lo_y) & (vqdf["lca_dy"] < hi_y)]
        p3, _, _, _, nt = theme_cluster_bootstrap(s["group_id"].values, s["m3"].values)
        ph, _, _, _, _  = theme_cluster_bootstrap(s["group_id"].values, s["hyb"].values)
        dp, _, dl, dh, _ = theme_cluster_bootstrap(s["group_id"].values, (s["hyb"] - s["m3"]).values)
        print(f"  Era {lbl:8s} (n={len(s):5,d}, {nt:3,d} th): M3={p3*100:5.2f}% | Hybrid={ph*100:5.2f}% | Hyb-M3 = {dp*100:+5.2f} pts [{dl*100:+5.2f}, {dh*100:+5.2f}]")
        c10_out[lbl] = {"n": len(s), "n_th": nt, "m3": p3, "hyb": ph, "delta": dp, "d_lo": dl, "d_hi": dh}
    results["claim10_sparse_bilinear"] = c10_out

    # ==============================================================================================
    # CLAIM 11: MUSNAD AL-RABI' CORE SEAM & MEDINAN MUWATTA' ARCHETYPE ON LOCKED VAULT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 11 (VAULT): MUSNAD AL-RABI' INTERNAL SEAM & MEDINAN MUWATTA' DIAGNOSTIC SITES")
    print("=" * 96)
    vw_all = vdf[(vdf["attrib_basis"] == "single") & (vdf["kind"] == "full") & (vdf["copy_of"] < 0) & (vdf["n_words"] >= 6)].copy()
    rabi_v = vw_all[vw_all["book_id"] == 56]
    rgids = set(rabi_v["group_id"].unique())
    vsub_r = vw_all[vw_all["group_id"].isin(rgids)]
    muw_bks = {8, 25, 26, 203}
    r_recs = []
    for gid, grp in vsub_r.groupby("group_id", sort=False):
        rr = grp[grp["book_id"] == 56]
        ot = grp[grp["book_id"] != 56].drop_duplicates(subset=["book_id"])
        if len(rr) == 0 or len(ot) < 3: continue
        ar = list(rr.itertuples(index=False)) + list(ot.itertuples(index=False))
        nr = len(rr)
        _, _, D3 = pairwise_dists([list(x.tok_cmp) for x in ar], idf_uni, idf_bi, idf_st)
        b2j = {int(ar[j].book_id): j for j in range(nr, len(ar))}
        non_m = [j for j in range(nr, len(ar)) if int(ar[j].book_id) not in muw_bks]
        if len(non_m) < 2: continue
        for i in range(nr):
            d26 = float(D3[i, b2j[26]]) if 26 in b2j else np.nan
            d8  = float(D3[i, b2j[8]])  if 8  in b2j else np.nan
            d25 = float(D3[i, b2j[25]]) if 25 in b2j else np.nan
            if all(np.isnan([d26, d8, d25])): continue
            dmb = float(np.nanmin([d26, d8, d25]))
            med_s = float(np.median([D3[i, j] for j in non_m]))
            best_j = min(range(nr, len(ar)), key=lambda j: D3[i, j])
            mc = int(ar[b2j[26]].companion_id) if 26 in b2j else (int(ar[b2j[8]].companion_id) if 8 in b2j else -1)
            rc = int(ar[i].companion_id)
            dc = int(rc > 0 and mc > 0 and rc != mc)
            r_recs.append((int(gid), int(ar[i].no_inbook), dc, dmb, med_s - dmb, int(int(ar[best_j].book_id) in muw_bks)))
    vr_df = pd.DataFrame(r_recs, columns=["group_id", "no_inbook", "diff_comp", "d_muw", "adv", "muw_nn"])
    core_r = vr_df[vr_df["no_inbook"] <= 745]
    p_nn, _, l_nn, h_nn, nt_r = theme_cluster_bootstrap(core_r["group_id"].values, core_r["muw_nn"].values)
    p_ad, _, l_ad, h_ad, _    = theme_cluster_bootstrap(core_r["group_id"].values, core_r["adv"].values)
    dc_r = core_r[core_r["diff_comp"] == 1]
    p_dc, _, l_dc, h_dc, nt_dc = theme_cluster_bootstrap(dc_r["group_id"].values, dc_r["adv"].values)
    print(f"  Vault Core (no_inbook <= 745, n={len(core_r)}, {nt_r} th): Muw=#1 NN = {p_nn*100:.1f}% [{l_nn*100:.1f}–{h_nn*100:.1f}%] | adv = {p_ad:+.3f} [{l_ad:+.3f},{h_ad:+.3f}]")
    print(f"  Vault Core DIFF-COMP (n={len(dc_r)}, {nt_dc} th): Muw=#1 NN = {dc_r['muw_nn'].mean()*100:.1f}% | adv = {p_dc:+.3f} [{l_dc:+.3f},{h_dc:+.3f}]")
    # Diagnostic aligned sites on Vault!
    rvids = set(rabi_v["version_id"].astype(int)) | set(vw_all[vw_all["book_id"].isin([8, 25, 26]) & vw_all["group_id"].isin(rgids)]["version_id"].astype(int))
    v2bk = dict(zip(vw_all["version_id"].astype(int), vw_all["book_id"].astype(int)))
    v2gid = dict(zip(vw_all["version_id"].astype(int), vw_all["group_id"].astype(int)))
    con.register("v_tvids", pd.DataFrame({"version_id": list(rvids)}))
    ds = con.execute("SELECT s.site_id, s.version_id, TRIM(s.reading_cmp) AS rd FROM sites s JOIN v_tvids t ON s.version_id = t.version_id WHERE s.reading_cmp IS NOT NULL AND LENGTH(TRIM(s.reading_cmp)) >= 1").fetchdf()
    sbk, sg = defaultdict(dict), {}
    for r in ds.itertuples(index=False):
        bk = v2bk.get(int(r.version_id), -1)
        if bk in (56, 26, 8, 25): sbk[str(r.site_id)][bk] = str(r.rd); sg[str(r.site_id)] = v2gid.get(int(r.version_id), -1)
    c11_sites = {}
    for bA, bB, lbl in [(26, 25, "AbuMusab_vs_Muh"), (8, 25, "Yahya_vs_Muh"), (26, 8, "AbuMusab_vs_Yahya")]:
        hs, gs = [], []
        for sid, bm in sbk.items():
            if 56 in bm and bA in bm and bB in bm and bm[bA] != bm[bB]:
                if bm[56] == bm[bA]: hs.append(1); gs.append(sg[sid])
                elif bm[56] == bm[bB]: hs.append(0); gs.append(sg[sid])
        if len(hs) >= 5:
            pw, _, lo, hi, nt = theme_cluster_bootstrap(np.array(gs), np.array(hs, dtype=float))
            print(f"  Vault Diagnostic Sites {lbl:18s} (n={len(hs):3d}, {nt:2d} th): matches first = {pw*100:.1f}% [{lo*100:.1f}–{hi*100:.1f}%]")
            c11_sites[lbl] = [pw, lo, hi, len(hs)]
    results["claim11_rabi"] = {"core_nn": [p_nn, l_nn, h_nn], "core_adv": [p_ad, l_ad, h_ad], "dc_adv": [p_dc, l_dc, h_dc], "sites": c11_sites}

    # ==============================================================================================
    # CLAIM 12: BLIND BRANCHING-CENTROID ARROW OF TIME & TOP-20 INTRA-TEACHER AGE-COHORT DRIFT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 12 (VAULT): BLIND BRANCHING-CENTROID ARROW OF TIME & TOP-20 TEACHER AGE-COHORT DRIFT")
    print("=" * 96)
    # 12A: Branching-centroid HodgeRank on Vault (same 800 open narrators, zero chains/dates!)
    open_t19 = pd.read_parquet(LOCAL_DIR / "t19_blind_arrow_of_time.parquet")
    top_ids = [int(x) for x in open_t19["rawi_id"].values]
    top_set = set(top_ids); id2i = {r: i for i, r in enumerate(top_ids)}; N = len(top_ids)
    le = []
    for ch, ci in zip(vwork["chain_rawis"], vwork["companion_id"]):
        if not isinstance(ch, (list, np.ndarray)) or len(ch) < 2: le.append(-1); continue
        fd = -1
        for x in ch[:-1]:
            rid = int(x)
            if rid != int(ci) and 80 <= rawi_dy.get(rid, -1) <= 220: fd = rid; break
        le.append(fd)
    vwork["term_rawi"] = le
    vs19 = vwork[(vwork["n_words"] >= 10) & (vwork["term_rawi"].isin(top_set))].sort_values(
        ["group_id", "companion_id", "book_year", "version_id"]
    ).drop_duplicates(subset=["group_id", "companion_id", "term_rawi", "book_id"])

    ac_sum, ac_n = defaultdict(float), defaultdict(int)
    for (gid, ci), grp in vs19.groupby(["group_id", "companion_id"], sort=False):
        g1 = grp.drop_duplicates(subset=["term_rawi"]).iloc[:35]
        if len(g1) < 4: continue
        rows = list(g1.itertuples(index=False))
        m = len(rows)
        _, _, D3 = pairwise_dists([list(r.tok_cmp) for r in rows], idf_uni, idf_bi, idf_st)
        pd_m = np.array([(D3[i].sum() - D3[i, i]) / max(m - 1, 1) for i in range(m)])
        for a in range(m):
            ra, ba, ca = int(rows[a].term_rawi), int(rows[a].book_id), int(rows[a].eff_comp)
            for b in range(a + 1, m):
                if ba == int(rows[b].book_id) or ca == int(rows[b].eff_comp): continue
                rb = int(rows[b].term_rawi)
                k, sgn = ((ra, rb), 1.0) if ra < rb else ((rb, ra), -1.0)
                ac_sum[k] += sgn * (pd_m[b] - pd_m[a]); ac_n[k] += 1

    Lmat = np.zeros((N, N)); rhs = np.zeros(N); deg = np.zeros(N, dtype=np.int32)
    for (ru, rv), cnt in ac_n.items():
        if cnt < 2: continue
        i, j = id2i[ru], id2i[rv]
        w = math.sqrt(float(cnt)); y = ac_sum[(ru, rv)] / cnt
        Lmat[i, i] += w; Lmat[j, j] += w; Lmat[i, j] -= w; Lmat[j, i] -= w
        rhs[i] -= w * y; rhs[j] += w * y; deg[i] += 1; deg[j] += 1
    phi = np.linalg.solve(Lmat + 1e-3 * np.eye(N), rhs)
    mk_d = deg >= 4
    rho_hr, p_hr = spearmanr(phi[mk_d], np.array([rawi_dy[top_ids[k]] for k in range(N)])[mk_d])
    print(f"  12A Vault HodgeRank Branching-Centroid Arrow (N={int(mk_d.sum())} narrators): Spearman rho = {rho_hr:+.4f} (p = {p_hr:.2e})!")

    # 12B: Top-20 teachers (frozen list from open t19!) intra-teacher student cohort drift on Vault!
    open_sp = pd.read_parquet(LOCAL_DIR / "t19_top20_teacher_species_clades.parquet")
    top20_t = set(open_sp["teacher_id"].astype(int).unique())
    v_tcl = defaultdict(list)
    for (gid, ci), grp in vded.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        idxs = grp.index.values
        chains = [[int(x) for x in ch] for ch in grp["chain_rawis"]]
        lt = defaultdict(dict)
        for li, ch in enumerate(chains):
            for pos in range(1, len(ch) - 1):
                if ch[pos] in top20_t and ch[pos - 1] not in lt[ch[pos]]:
                    lt[ch[pos]][ch[pos - 1]] = int(idxs[li])
        for tid, sm in lt.items():
            if len(sm) >= 4: v_tcl[tid].append(list(sm.items()))

    v_sp = []
    for tid, clades in v_tcl.items():
        sz, sn = defaultdict(float), defaultdict(int)
        for pairs in clades:
            toks_l = [list(vded.at[ix, "tok_cmp"]) for _, ix in pairs]
            bks_l = [int(vded.at[ix, "book_id"]) for _, ix in pairs]
            efs_l = [int(vded.at[ix, "eff_comp"]) for _, ix in pairs]
            _, _, D3 = pairwise_dists(toks_l, idf_uni, idf_bi, idf_st)
            m = len(pairs)
            dv = [D3[a, b] for a in range(m) for b in range(a + 1, m) if bks_l[a] != bks_l[b] and efs_l[a] != efs_l[b]]
            if len(dv) < 4: continue
            mu, sd = float(np.mean(dv)), float(np.std(dv))
            if sd < 0.02: continue
            for a in range(m):
                for b in range(a + 1, m):
                    if bks_l[a] == bks_l[b] or efs_l[a] == efs_l[b]: continue
                    sa, sb = pairs[a][0], pairs[b][0]
                    k = (sa, sb) if sa < sb else (sb, sa)
                    sz[k] += (float(D3[a, b]) - mu) / sd; sn[k] += 1
        for (sa, sb), cnt in sn.items():
            if cnt < 3: continue
            da, db = rawi_dy.get(sa, -1), rawi_dy.get(sb, -1)
            ca, cb = rawi_city.get(sa, ""), rawi_city.get(sb, "")
            v_sp.append((tid, sa, sb, cnt, -sz[(sa, sb)] / cnt, int(bool(ca) and ca == cb), abs(da - db) if (da > 0 and db > 0) else -1))
    vsp_df = pd.DataFrame(v_sp, columns=["tid", "s1", "s2", "n", "aff_z", "same_city", "dy_gap"])
    vg = vsp_df[vsp_df["dy_gap"] >= 0]
    rho_ag, p_ag = spearmanr(vg["dy_gap"], vg["aff_z"])
    sc_diff = float(vsp_df[vsp_df["same_city"] == 1]["aff_z"].mean() - vsp_df[vsp_df["same_city"] == 0]["aff_z"].mean())
    age_diff = float(vg[vg["dy_gap"] <= 10]["aff_z"].mean() - vg[vg["dy_gap"] >= 25]["aff_z"].mean())
    print(f"  12B Vault Top-20 Teacher Student Pairs (n={len(vsp_df)}): Same-City diff = {sc_diff:+.4f} | Age-Cohort rho = {rho_ag:+.4f} (p={p_ag:.2e}) | Close<=10 vs Far>=25 diff = {age_diff:+.4f}!")
    results["claim12_arrow_and_cohorts"] = {
        "hodgerank_rho": float(rho_hr), "hodgerank_p": float(p_hr), "hodgerank_N": int(mk_d.sum()),
        "n_sp_pairs": len(vsp_df), "same_city_diff": sc_diff, "age_rho": float(rho_ag), "age_p": float(p_ag), "close_vs_far_diff": age_diff,
    }

    out_json = LOCAL_DIR / "vault_results_w4.json"
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2, default=float)
    print(f"\nSaved {out_json} cleanly in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
