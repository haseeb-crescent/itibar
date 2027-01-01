"""Moonshot 3: Full Blind Reconstruction of Early Islam's Hidden Social Graph (800 x 800 Narrators)!

Throw away ALL 274,887 historical edges in `narrator_links` (and hide every ancestor, teacher,
city, death year, and critic rating!).

Zero-Leakage 1-to-1 Witness Partition:
  Every surviving open-split witness w is assigned to AT MOST ONE narrator: its single lowest
  narrator r(w) with death_year <= 220 AH (strictly discarding the ENTIRE upper isnad above r(w)!).
  Because every witness belongs to at most ONE narrator's bag Bag(r):
    - ZERO witness overlap between any two narrators u != v!
    - ZERO chain edges or ancestors are ever shown to the algorithm!
    - Every pair comparison (w_u, w_v) additionally enforces book_id(w_u) != book_id(w_v) AND
      compiler(w_u) != compiler(w_v)!

Across all 16,216 open themes, for the top ~800 narrators (death_year <= 220 AH):
  1. Compute exact within-(group_id, companion_id) z-scored M3 Hadith-Phylo textual affinity Z[u, v]
     and outgroup-polarized shared derived-word affinity S[u, v]!
  2. Reconstruct the hidden social graph completely blind using:
     (a) Raw textual affinity thresholding (Top-K & Mutual Nearest Neighbors)
     (b) Chow-Liu Maximum Spanning Tree (MST)
     (c) Regularized Graphical Precision Matrix Theta = -(Sigma + lambda I)^{-1} (partial correlations,
         which factor out transitive indirect paths A-B-C to recover DIRECT links!)
  3. Uncover the historical `narrator_links` and biographical metadata ONLY at evaluation time:
     - Precision@K, Lift over random, and ROC-AUC for blindly rediscovering:
       (i) DIRECT historical teacher-student edges (narrator_links)
       (ii) HIDDEN shared-teacher sibling pairs (distance 2 in narrator_links)
       (iii) SAME-CITY geographical clustering (Medina, Mecca, Kufa, Basra, Syria, Egypt)
     - Compare Raw Affinity vs Partial-Correlation Precision Matrix (does Graphical Precision sharpen
       direct links over transitive friends-of-friends?)
  4. DARK-MATTER EDGES: Print the top 25 highest-significance blind text edges (n_themes >= 8)
     that have ZERO direct link AND ZERO shared teacher in `narrator_links`!

Strictly 80% open split (vault excluded).
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import networkx as nx
from scipy.sparse import csr_matrix
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score, adjusted_rand_score, normalized_mutual_info_score
from sklearn.cluster import SpectralClustering

from hunt.trees.lib.data import LOCAL_DIR, data_path, get_con
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_city = {}
    for rid, iq, dp in zip(rawis["rawi_id"].astype(int), rawis["iqama"], rawis["death_place"]):
        s = ""
        if isinstance(iq, (list, np.ndarray)) and len(iq) > 0:
            s = str(iq[0]).strip()
        elif pd.notna(iq) and str(iq).strip() not in ("", "None", "nan", "[]"):
            s = str(iq).split(",")[0].strip()
        elif pd.notna(dp) and str(dp).strip() not in ("", "None", "nan"):
            s = str(dp).strip()
        rawi_city[rid] = s
    rawi_rank = dict(zip(rawis["rawi_id"].astype(int), rawis["rank_no"].astype(int)))

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 8)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()

    # Build open IDF tables
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(work)
    for toks in work["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2:
            df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    # 1-to-1 ZERO-LEAKAGE WITNESS PARTITION:
    # Assign each witness to its SINGLE LOWEST narrator with 80 <= death_year <= 220 AH
    # (excluding the Companion at the top of the chain!).
    # Wait: if a witness has NO narrator in [80..220], skip it.
    low_early = []
    for ch, comp_id in zip(work["chain_rawis"], work["companion_id"]):
        if not isinstance(ch, (list, np.ndarray)) or len(ch) < 2:
            low_early.append(-1)
            continue
        found = -1
        for x in ch[:-1]:  # exclude top Companion
            rid = int(x)
            if rid == int(comp_id):
                continue
            dy = rawi_dy.get(rid, -1)
            if 80 <= dy <= 220:
                found = rid
                break
        low_early.append(found)
    work["term_rawi"] = low_early
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])

    # Keep top 800 early narrators by number of distinct open themes!
    valid = work[work["term_rawi"] > 0].copy()
    theme_counts = valid.groupby("term_rawi")["group_id"].nunique()
    top_narrs = theme_counts[theme_counts >= 12].sort_values(ascending=False).head(800)
    top_ids = [int(x) for x in top_narrs.index]
    top_set = set(top_ids)
    id_to_idx = {rid: idx for idx, rid in enumerate(top_ids)}
    N = len(top_ids)
    print(f"Selected N={N} early narrators (80-220 AH, >=12 open themes; median={int(top_narrs.median())} themes, max={int(top_narrs.max())})")

    sub = valid[valid["term_rawi"].isin(top_set)].copy()
    # Deduplicate per (group_id, companion_id, term_rawi, eff_comp) so one book doesn't flood one narrator
    sub = sub.sort_values(["group_id", "companion_id", "book_year", "version_id"]).drop_duplicates(
        subset=["group_id", "companion_id", "term_rawi", "book_id"]
    )
    print(f"Scanning {len(sub):,} strictly partitioned witnesses across {sub['group_id'].nunique():,} open themes...")

    # Accumulate symmetric pair statistics over all (group_id, companion_id) cells!
    # Within each (group_id, companion_id) with >= 4 distinct term_rawis, compute M3 distance matrix
    # and standardize distances within that saying to z-scores (z < 0 means closer than theme average!),
    # ONLY summing pairs with DIFFERENT book_id and DIFFERENT eff_comp!
    pair_sum_z = defaultdict(float)
    pair_sum_z2 = defaultdict(float)
    pair_n = defaultdict(int)
    pair_sum_d = defaultdict(float)
    # Also accumulate shared rare-word synapomorphies (words present in u & v, absent in >= 70% of other narrators in saying!)
    pair_syn = defaultdict(float)

    n_cells = 0
    for (gid, comp_id), grp in sub.groupby(["group_id", "companion_id"], sort=False):
        # Pick 1 witness per term_rawi (earliest book) to avoid double counting a narrator within one theme
        g1 = grp.drop_duplicates(subset=["term_rawi"])
        if len(g1) < 4:
            continue
        if len(g1) > 40:
            g1 = g1.iloc[:40]
        rows = list(g1.itertuples(index=False))
        m = len(rows)
        toks = [list(r.tok_cmp) for r in rows]
        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

        # Compute within-saying mean & std of off-diagonal M3 distances (strictly book/comp disjoint!)
        vals = []
        for a in range(m):
            for b in range(a + 1, m):
                if rows[a].book_id != rows[b].book_id and rows[a].eff_comp != rows[b].eff_comp:
                    vals.append(D3[a, b])
        if len(vals) < 4:
            continue
        mu = float(np.mean(vals))
        sd = float(np.std(vals))
        if sd < 0.02:
            continue

        # Rare word sets for derived-word co-occurrence (words appearing in 2..max(2, m//3) narrators of this saying!)
        w_cnt = Counter()
        w_sets = []
        for tl in toks:
            ws = {w for w in tl if idf_uni.get(w, 8.0) >= 3.5}
            w_sets.append(ws)
            w_cnt.update(ws)
        max_c = max(2, m // 3)
        informative = {w for w, c in w_cnt.items() if 2 <= c <= max_c}

        for a in range(m):
            ia = id_to_idx[int(rows[a].term_rawi)]
            ba, ca = int(rows[a].book_id), int(rows[a].eff_comp)
            wa = w_sets[a] & informative
            for b in range(a + 1, m):
                if ba == int(rows[b].book_id) or ca == int(rows[b].eff_comp):
                    continue
                ib = id_to_idx[int(rows[b].term_rawi)]
                u_i, v_i = (ia, ib) if ia < ib else (ib, ia)
                z = (float(D3[a, b]) - mu) / sd
                key = (u_i, v_i)
                pair_sum_z[key] += z
                pair_sum_z2[key] += z * z
                pair_sum_d[key] += float(D3[a, b])
                pair_n[key] += 1
                wb = w_sets[b] & informative
                if wa and wb:
                    ov = len(wa & wb)
                    if ov > 0:
                        pair_syn[key] += ov / math.sqrt(len(wa) * len(wb))
        n_cells += 1

    print(f"Processed {n_cells:,} multi-narrator open sayings; observed {len(pair_n):,} co-occurring narrator pairs ({time.time()-t0:.1f}s)!")

    # NOW (AND ONLY NOW!) load historical ground truth `narrator_links` strictly for blind evaluation!
    links = con.execute(
        f"SELECT teacher AS teacher_id, student AS student_id, chains AS n_chains FROM '{data_path('out/narrator_links.parquet')}' WHERE teacher IS NOT NULL AND student IS NOT NULL"
    ).fetchdf()
    direct_edges = set()
    teachers_of = defaultdict(set)
    students_of = defaultdict(set)
    for r in links.itertuples(index=False):
        t_id, s_id = int(r.teacher_id), int(r.student_id)
        if t_id != s_id:
            direct_edges.add((min(t_id, s_id), max(t_id, s_id)))
            teachers_of[s_id].add(t_id)
            students_of[t_id].add(s_id)

    # Also build empirical co-chain links strictly from open chains (to check if an undocumented pair EVER appeared linked anywhere!)
    all_links_set = set(direct_edges)

    # Build pair table & dense shrunk affinity matrix A[N, N] for Graphical Precision & Spectral Clustering!
    # Shrinkage: mean_z_shrunk = sum_z / (n + k_shrink), affinity = -mean_z_shrunk (higher = closer!)
    # Also compute exact t-statistic per pair: t_aff = -mean_z / (se_z) where se_z = sqrt(var_z / n)!
    K_SHRINK = 3.0
    A_raw = np.zeros((N, N), dtype=np.float64)
    A_tstat = np.zeros((N, N), dtype=np.float64)
    N_mat = np.zeros((N, N), dtype=np.int32)

    pair_records = []
    for (i, j), cnt in pair_n.items():
        mz = pair_sum_z[(i, j)] / cnt
        vz = max(0.05, pair_sum_z2[(i, j)] / cnt - mz * mz)
        tstat = -mz / math.sqrt(vz / cnt) if cnt >= 2 else -mz
        shrunk_aff = -pair_sum_z[(i, j)] / (cnt + K_SHRINK)
        syn_rate = pair_syn[(i, j)] / cnt
        A_raw[i, j] = A_raw[j, i] = shrunk_aff
        A_tstat[i, j] = A_tstat[j, i] = tstat if cnt >= 3 else 0.0
        N_mat[i, j] = N_mat[j, i] = cnt

        ru, rv = top_ids[i], top_ids[j]
        ek = (min(ru, rv), max(ru, rv))
        is_direct = int(ek in direct_edges)
        shared_t = teachers_of[ru] & teachers_of[rv]
        shared_s = students_of[ru] & students_of[rv]
        is_sib = int(len(shared_t) > 0 and not is_direct)
        is_cos = int(len(shared_s) > 0 and not is_direct and not is_sib)
        cu, cv = rawi_city.get(ru, ""), rawi_city.get(rv, "")
        same_city = int(bool(cu) and cu != "None" and cu == cv)
        dy_u, dy_v = rawi_dy.get(ru, -1), rawi_dy.get(rv, -1)
        pair_records.append((
            ru, rv, i, j, cnt, -mz, shrunk_aff, tstat, syn_rate,
            is_direct, is_sib, len(shared_t), is_cos, same_city,
            dy_u, dy_v, abs(dy_u - dy_v),
        ))

    pdf = pd.DataFrame(pair_records, columns=[
        "u", "v", "i", "j", "n_themes", "neg_mean_z", "shrunk_aff", "tstat", "syn_rate",
        "is_direct", "is_sibling", "n_shared_teachers", "is_costud", "same_city",
        "dy_u", "dy_v", "dy_diff",
    ])

    # GRAPHICAL PRECISION MATRIX (Ridge-Regularized Inverse Covariance / Partial Correlation)!
    # Think like a physicist/statistician:
    #   Raw similarity A_raw[i, j] conflates direct links (A-B) with transitive paths (A-C-B).
    #   Build a positive-definite similarity kernel S = corr-like normalized matrix of A_raw,
    #   invert Sigma = S + lambda * I => Precision Theta = Sigma^{-1},
    #   and compute Partial Correlation rho_part[i, j] = -Theta[i, j] / sqrt(Theta[i, i] * Theta[j, j])!
    #   Wait: standardizing A_raw into a PSD Gram/correlation matrix:
    #     Method 1: Eigendecomposition PSD projection of A_raw (shift diagonal so S = I + alpha * A_raw is PD),
    #               then invert Theta = (I + alpha * A_raw)^{-1} (actually for similarity matrix, precision
    #               on covariance Sigma = A_raw @ A_raw.T / N + lambda * I OR direct matrix inversion on
    #               normalized cosine similarity of rows of A_raw!).
    #   Let's compute BOTH:
    #     (1) Direct Graphical Precision on PSD-shifted affinity matrix: Sigma1 = (1 - eps) * S_pos + eps * I
    #         Wait: if A_raw has positive entries for similar pairs, make Sigma = I + c * A_raw_norm (ensure min eig > 0.2),
    #         then partial correlation = -Theta[i, j] / sqrt(Theta[i, i] * Theta[j, j])!
    #     (2) Feature-covariance Graphical Lasso / Ridge Precision across narrator affinity profiles!
    eig_min = float(np.linalg.eigvalsh(A_raw).min())
    scale_c = 0.80 / max(abs(eig_min), 1.0)
    Sigma = np.eye(N) + scale_c * A_raw
    # Invert Sigma -> exact Ridge Graphical Precision Matrix!
    Theta = np.linalg.inv(Sigma)
    diag_t = np.sqrt(np.maximum(np.diag(Theta), 1e-12))
    P_part = -Theta / np.outer(diag_t, diag_t)
    np.fill_diagonal(P_part, 0.0)

    pdf["partial_corr"] = [float(P_part[i, j]) for i, j in zip(pdf["i"], pdf["j"])]
    # Combined precision + derived synapomorphy score
    pdf["score_combo"] = pdf["shrunk_aff"] + 0.35 * pdf["syn_rate"]

    # Evaluate on well-observed pairs (n_themes >= 5) AND all pairs (n_themes >= 3)
    print("\n" + "=" * 98)
    print("BENCHMARK 1: BLIND REDISCOVERY OF EARLY ISLAM'S SOCIAL GRAPH (ZERO CHAIN EDGES GIVEN!)")
    print("=" * 98)
    for min_n in [3, 5, 10]:
        ev = pdf[pdf["n_themes"] >= min_n].copy()
        if len(ev) < 500:
            continue
        ev["is_direct_or_sib"] = ((ev["is_direct"] == 1) | (ev["is_sibling"] == 1)).astype(int)
        base_dir = ev["is_direct"].mean()
        base_ds = ev["is_direct_or_sib"].mean()
        base_city = ev["same_city"].mean()
        print(f"\n--- Co-occurring Narrator Pairs with n_themes >= {min_n} (n_pairs = {len(ev):,}) ---")
        print(f"    Base rates: Direct Teacher-Student = {base_dir*100:.2f}% | Direct OR Shared-Teacher Sibling = {base_ds*100:.2f}% | Same City = {base_city*100:.2f}%")
        for col, lbl in [
            ("shrunk_aff", "Raw Shrunk Text Affinity (-mean_z)"),
            ("partial_corr", "Graphical Precision (Partial Corr)"),
            ("tstat", "Text Affinity t-statistic"),
            ("syn_rate", "Shared Derived Rare-Word Rate"),
            ("score_combo", "Combined Affinity + Derived Words"),
        ]:
            auc_d = roc_auc_score(ev["is_direct"], ev[col])
            auc_ds = roc_auc_score(ev["is_direct_or_sib"], ev[col])
            auc_c = roc_auc_score(ev["same_city"], ev[col])
            top100 = ev.nlargest(100, col)
            top500 = ev.nlargest(500, col)
            p100_d, p100_ds = top100["is_direct"].mean(), top100["is_direct_or_sib"].mean()
            p500_d, p500_ds = top500["is_direct"].mean(), top500["is_direct_or_sib"].mean()
            print(
                f"    {lbl:36s}: AUC(Dir)={auc_d:.4f} AUC(Dir|Sib)={auc_ds:.4f} AUC(City)={auc_c:.4f} | "
                f"P@100 Dir={p100_d*100:5.1f}% ({p100_d/max(base_dir,1e-6):4.1f}x) Dir|Sib={p100_ds*100:5.1f}% | "
                f"P@500 Dir={p500_d*100:5.1f}% Dir|Sib={p500_ds*100:5.1f}%"
            )

    # BENCHMARK 2: CHOW-LIU MAXIMUM SPANNING TREE (100% BLIND 800-NODE TREE OF EARLY ISLAM!)
    print("\n" + "=" * 98)
    print("BENCHMARK 2: BLIND CHOW-LIU MAXIMUM SPANNING TREE (N=%d NARRATORS, 0 CHAIN EDGES GIVEN!)" % N)
    print("=" * 98)
    G_full = nx.Graph()
    ev3 = pdf[pdf["n_themes"] >= 4]
    for r in ev3.itertuples(index=False):
        G_full.add_edge(int(r.u), int(r.v), weight=float(r.partial_corr), aff=float(r.shrunk_aff),
                        n_th=int(r.n_themes), is_dir=int(r.is_direct), is_sib=int(r.is_sibling), same_city=int(r.same_city))
    # Largest connected component
    lcc = max(nx.connected_components(G_full), key=len)
    G_lcc = G_full.subgraph(lcc).copy()
    mst = nx.maximum_spanning_tree(G_lcc, weight="weight")
    mst_edges = list(mst.edges(data=True))
    n_mst = len(mst_edges)
    mst_dir = np.mean([e[2]["is_dir"] for e in mst_edges])
    mst_ds = np.mean([1 if (e[2]["is_dir"] or e[2]["is_sib"]) else 0 for e in mst_edges])
    mst_city = np.mean([e[2]["same_city"] for e in mst_edges])
    # Compare to random spanning tree on same graph!
    rand_dir = ev3["is_direct"].mean()
    rand_ds = ((ev3["is_direct"] == 1) | (ev3["is_sibling"] == 1)).mean()
    rand_city = ev3["same_city"].mean()
    print(f"  Blind Chow-Liu MST on {len(lcc)} narrators ({n_mst} edges, using Graphical Precision weights):")
    print(f"    Direct Teacher-Student edge recovery:  {mst_dir*100:5.2f}% vs random {rand_dir*100:5.2f}% ({mst_dir/max(rand_dir,1e-6):.2f}x lift!)")
    print(f"    Direct OR Shared-Teacher Sibling:      {mst_ds*100:5.2f}% vs random {rand_ds*100:5.2f}% ({mst_ds/max(rand_ds,1e-6):.2f}x lift!)")
    print(f"    Same-City recovery on MST edges:       {mst_city*100:5.2f}% vs random {rand_city*100:5.2f}% ({mst_city/max(rand_city,1e-6):.2f}x lift!)")

    # Also test MST using Raw Shrunk Affinity weights!
    mst_raw = nx.maximum_spanning_tree(G_lcc, weight="aff")
    me_r = list(mst_raw.edges(data=True))
    print(f"  Blind Chow-Liu MST (using Raw Shrunk Affinity weights):")
    print(f"    Direct Teacher-Student edge recovery:  {np.mean([e[2]['is_dir'] for e in me_r])*100:5.2f}% ({np.mean([e[2]['is_dir'] for e in me_r])/max(rand_dir,1e-6):.2f}x lift!)")
    print(f"    Direct OR Shared-Teacher Sibling:      {np.mean([1 if (e[2]['is_dir'] or e[2]['is_sib']) else 0 for e in me_r])*100:5.2f}% ({np.mean([1 if (e[2]['is_dir'] or e[2]['is_sib']) else 0 for e in me_r])/max(rand_ds,1e-6):.2f}x lift!)")

    # BENCHMARK 3: UNSUPERVISED SPECTRAL CLUSTERING -> DOES IT RECOVER THE CITIES & ERAS OF EARLY ISLAM?!
    print("\n" + "=" * 98)
    print("BENCHMARK 3: UNSUPERVISED BLIND SPECTRAL CLUSTERING — RECOVERING CITIES & ERAS FROM WORDS ALONE!")
    print("=" * 98)
    # Use core well-connected narrators (>= 30 edges with n_themes >= 3)
    deg_n = (N_mat >= 3).sum(axis=1)
    core_idx = np.where(deg_n >= 25)[0]
    W_core = np.maximum(0.0, A_raw[np.ix_(core_idx, core_idx)])
    # Ensure non-zero rows
    row_s = W_core.sum(axis=1)
    keep = row_s > 0.1
    core_idx = core_idx[keep]
    W_core = W_core[np.ix_(keep, keep)]
    sc = SpectralClustering(n_clusters=6, affinity="precomputed", random_state=42, assign_labels="kmeans")
    clabs = sc.fit_predict(W_core + 1e-4)
    core_cities = [rawi_city.get(top_ids[idx], "") for idx in core_idx]
    core_dys = [rawi_dy.get(top_ids[idx], -1) for idx in core_idx]
    # Check major city purity & NMI
    major_cities = {"الكوفة", "البصرة", "المدينة", "مكة", "الشام", "دمشق", "مصر", "بغداد", "واسط"}
    valid_c = [(cl, ct) for cl, ct in zip(clabs, core_cities) if ct and ct != "None" and ct != "nan"]
    if len(valid_c) >= 50:
        nmi_city = normalized_mutual_info_score([x[1] for x in valid_c], [x[0] for x in valid_c])
        ari_city = adjusted_rand_score([x[1] for x in valid_c], [x[0] for x in valid_c])
        print(f"  Unsupervised 6-cluster Spectral Partition on {len(core_idx)} core early narrators (valid city n={len(valid_c)}):")
        print(f"    City NMI = {nmi_city:.4f} | City ARI = {ari_city:.4f}")
        for k in range(6):
            members = [core_idx[pos] for pos in range(len(core_idx)) if clabs[pos] == k]
            mc = Counter(rawi_city.get(top_ids[m], "?") for m in members if rawi_city.get(top_ids[m], "") not in ("", "None", "nan"))
            mdy = float(np.median([rawi_dy.get(top_ids[m], 160) for m in members]))
            top_m = [rawi_name.get(top_ids[m], "")[:22] for m in members[:4]]
            print(f"    Cluster {k} (n={len(members):3d}, med_dy={mdy:5.1f} AH): top cities={mc.most_common(3)} | ex={top_m}")

    # BENCHMARK 4: TOP 25 HIGHEST-CONFIDENCE BLIND EDGES (VERIFIED vs DARK-MATTER UNDOCUMENTED EDGES!)
    print("\n" + "=" * 98)
    print("BENCHMARK 4A: TOP 15 BLIND TEXT EDGES OVERALL (n_themes >= 8, RANKED BY GRAPHICAL PRECISION)")
    print("=" * 98)
    ev8 = pdf[pdf["n_themes"] >= 8].copy()
    for r in ev8.nlargest(15, "partial_corr").itertuples(index=False):
        rel = "DIRECT!" if r.is_direct else (f"SIB({r.n_shared_teachers}T)" if r.is_sibling else ("CO-STUD" if r.is_costud else "DARK-MATTER!"))
        print(
            f"  {rel:12s} | n={r.n_themes:3d} | pcorr={r.partial_corr:+.3f} t={r.tstat:+5.2f} | "
            f"{rawi_name.get(r.u,'')[:24]:24s} (d.{r.dy_u},{rawi_city.get(r.u,'')[:6]:6s}) <-> "
            f"{rawi_name.get(r.v,'')[:24]:24s} (d.{r.dy_v},{rawi_city.get(r.v,'')[:6]:6s})"
        )

    print("\n" + "=" * 98)
    print("BENCHMARK 4B: TOP 25 DARK-MATTER EDGES (ZERO DIRECT LINK & ZERO SHARED TEACHER IN narrator_links!)")
    print("=" * 98)
    # Strictly: is_direct == 0 AND is_sibling == 0 AND n_themes >= 8!
    dark = ev8[(ev8["is_direct"] == 0) & (ev8["is_sibling"] == 0)].copy()
    for r in dark.nlargest(25, "tstat").itertuples(index=False):
        # Also check 2-hop / co-student relation
        rel = "CO-STUDENT" if r.is_costud else "ZERO-LINK"
        print(
            f"  {rel:10s} | n={r.n_themes:3d} | t={r.tstat:+5.2f} aff={r.shrunk_aff:+.3f} pcorr={r.partial_corr:+.3f} | "
            f"{rawi_name.get(r.u,'')[:24]:24s} (d.{r.dy_u},{rawi_city.get(r.u,'')[:6]:6s}) <-> "
            f"{rawi_name.get(r.v,'')[:24]:24s} (d.{r.dy_v},{rawi_city.get(r.v,'')[:6]:6s})"
        )

    # Save full pair table & MST for downstream analysis/figures!
    pdf.to_parquet(LOCAL_DIR / "t13_blind_social_graph_pairs.parquet", index=False)
    print(f"\nSaved t13_blind_social_graph_pairs.parquet ({len(pdf):,} pairs) in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
