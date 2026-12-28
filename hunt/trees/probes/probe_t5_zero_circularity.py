"""Probe T5: Breaking the Skeptic's Circularity — Predicting Surviving-Book Answer-Key Failures
           and Classical Ilal Rulings STRICTLY Among 100% All-Trusted (rank 1-4) Narrators!

Zero critic ratings are used as features anywhere in this probe.
Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap, and all
multi-feature models use strict 5-fold GroupKFold by group_id (zero theme leakage!).

Part A: Surviving-Book Answer Key (8 whole early authors, open split)
  - Full pool AND strictly All-Trusted (rank 1-4) chains (zero critic circularity!)
  - Also tests strictly NON-COPY oral chains (excluding book-transmitter chains)
  - Head-to-head:
      (1) Individual features alone: blind GraftE, blind Noise, oracle_bpw, hapax_edge,
          min_edge_mult, impossible_gap, corroboration_cnt
      (2) Dumb/Strong Graph-Only baseline vs Blind-Tree/Text-Only vs Combined (Graph + Blind-Tree)
Part B: Classical Ilal Verdicts (out/ilal/, strictly open split)
  - Pairwise within-dispute race: preferred vs rejected version on the EXACT SAME hadith!
  - Restricted strictly to pairs where BOTH competing chains are 100% All-Trusted (ikhtilaf al-thiqat!)
  - Specifically tests `other_teacher` disputes (does blind tree placement agree with which
    teacher the critics preferred?!)
"""
from __future__ import annotations

import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from hunt.trees.lib.data import LOCAL_DIR, OPEN_HUNT_LOCAL, WHOLE_AUTHORS, get_con, theme_cluster_bootstrap


def boot_auc(gids: np.ndarray, y: np.ndarray, scores: np.ndarray, n_boot: int = 500, seed: int = 42):
    """Theme-clustered bootstrap 95% CI for ROC-AUC."""
    pt = float(roc_auc_score(y, scores))
    uniq, inv = np.unique(gids, return_inverse=True)
    n_t = len(uniq)
    # Pre-group row indices by theme
    by_t = [[] for _ in range(n_t)]
    for idx, t in enumerate(inv):
        by_t[t].append(idx)
    by_t = [np.array(x, dtype=np.int32) for x in by_t]
    rng = np.random.default_rng(seed)
    aucs = []
    for _ in range(n_boot):
        picks = rng.integers(0, n_t, size=n_t)
        sel = np.concatenate([by_t[p] for p in picks])
        ys = y[sel]
        if ys.min() == ys.max():
            continue
        aucs.append(roc_auc_score(ys, scores[sel]))
    lo, hi = np.percentile(aucs, [2.5, 97.5])
    return pt, float(lo), float(hi), n_t


def boot_delta_auc(gids: np.ndarray, y: np.ndarray, s_new: np.ndarray, s_base: np.ndarray, n_boot: int = 500, seed: int = 42):
    """Paired theme-clustered bootstrap CI for AUC(s_new) - AUC(s_base)."""
    pt = float(roc_auc_score(y, s_new) - roc_auc_score(y, s_base))
    uniq, inv = np.unique(gids, return_inverse=True)
    n_t = len(uniq)
    by_t = [[] for _ in range(n_t)]
    for idx, t in enumerate(inv):
        by_t[t].append(idx)
    by_t = [np.array(x, dtype=np.int32) for x in by_t]
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        picks = rng.integers(0, n_t, size=n_t)
        sel = np.concatenate([by_t[p] for p in picks])
        ys = y[sel]
        if ys.min() == ys.max():
            continue
        diffs.append(roc_auc_score(ys, s_new[sel]) - roc_auc_score(ys, s_base[sel]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return pt, float(lo), float(hi)


def eval_cv_auc(df: pd.DataFrame, feat_cols: list[str], y_col: str = "fails"):
    """Strict 5-fold GroupKFold by group_id out-of-fold predictions."""
    X = df[feat_cols].copy()
    for c in feat_cols:
        med = X[c].median()
        X[c] = X[c].fillna(0.0 if pd.isna(med) else med)
    Xv = X.values.astype(np.float64)
    yv = df[y_col].values.astype(int)
    gv = df["group_id"].values
    gkf = GroupKFold(n_splits=5)
    oof_lr = np.zeros(len(df), dtype=np.float64)
    oof_gb = np.zeros(len(df), dtype=np.float64)
    for tr, te in gkf.split(Xv, yv, gv):
        pipe = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, C=1.0))
        pipe.fit(Xv[tr], yv[tr])
        oof_lr[te] = pipe.predict_proba(Xv[te])[:, 1]
        gb = HistGradientBoostingClassifier(max_depth=4, max_iter=120, learning_rate=0.05, min_samples_leaf=30, random_state=42)
        gb.fit(Xv[tr], yv[tr])
        oof_gb[te] = gb.predict_proba(Xv[te])[:, 1]
    return oof_lr, oof_gb


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    # Load edge multiplicity table (teacher -> student -> chains count)
    nlinks = con.execute("SELECT teacher, student, chains FROM narrator_links").fetchdf()
    edge_mult = {(int(r.teacher), int(r.student)): int(r.chains) for r in nlinks.itertuples(index=False)}

    # Load Probe T3 blind graft & noise scores + open-hunt Scoreboard v2 telemetry!
    t3 = pd.read_parquet(LOCAL_DIR / "t3_witness_graft.parquet")
    sb2 = pd.read_parquet(OPEN_HUNT_LOCAL / "scoreboard_v2_open.parquet")
    sb2["oracle_bpw"] = sb2["bits_oracle_best"] / np.maximum(sb2["n_words"], 1)
    sb2["chain_bpw"] = sb2["bits_real_chain_phylo"] / np.maximum(sb2["n_words"], 1)
    sb2["ghost_bpw"] = (sb2["bits_real_chain_phylo"] - sb2["bits_oracle_best"]) / np.maximum(sb2["n_words"], 1)
    sb2_small = sb2[["version_id", "oracle_bpw", "chain_bpw", "ghost_bpw"]].drop_duplicates("version_id")

    t3_small = t3[["version_id", "graft_energy", "graft_norm", "blind_min_d", "loo_rank_pct", "clade_jump", "sharp_graft"]].drop_duplicates("version_id")

    # =========================================================================
    # PART A: SURVIVING-BOOK ANSWER KEY (8 WHOLE AUTHORS, OPEN SPLIT)
    # =========================================================================
    print("=" * 94)
    print("PART A: SURVIVING-BOOK ANSWER KEY — ZERO-CIRCULARITY PREDICTION AMONG ALL-TRUSTED (RANK 1-4)!")
    print("=" * 94)

    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    sc = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["book_year"] > 0)
        & (open_df["chain_len"] >= 3)
    ].copy()

    # Build Answer-Key ground truth strictly on open split from ALL chains_open (including books with transmitter at pos=0!)
    whole_set = set(WHOLE_AUTHORS)
    ak_truth = con.execute(
        f"""
        WITH auth_chains AS (
            SELECT
                b.compiler_rawi AS auth_id,
                c.group_id,
                c.sanad_id,
                LIST(sr.rawi_id ORDER BY sr.pos) AS cr
            FROM chains_open c
            JOIN books b ON c.book_id = b.book_id
            JOIN sanad_rawis sr ON c.sanad_id = sr.sanad_id
            WHERE b.compiler_rawi IN ({','.join(map(str, WHOLE_AUTHORS))})
            GROUP BY b.compiler_rawi, c.group_id, c.sanad_id
        )
        SELECT auth_id, group_id, cr FROM auth_chains
        """
    ).fetchdf()
    auth_book_sets = set()
    auth_book_groups = set()
    for r in ak_truth.itertuples(index=False):
        comp = int(r.auth_id)
        gid = int(r.group_id)
        cr = [int(x) for x in r.cr]
        if not cr:
            continue
        auth_book_groups.add((comp, gid))
        if comp in cr:
            p = cr.index(comp)
            if p + 1 < len(cr):
                auth_book_sets.add((comp, gid, cr[p + 1]))
        else:
            auth_book_sets.add((comp, gid, cr[0]))

    print(f"Answer-Key ground truth built from 8 surviving authors: {len(auth_book_groups):,} (author, theme) pairs, {len(auth_book_sets):,} (author, theme, teacher) triples")

    # Find ALL later citations of these 8 authors in OTHER books!
    ak_rows = []
    # Also precompute corroboration: how many distinct OTHER books cite (auth_id, group_id, teacher_id) AND how many distinct students of auth_id cite (auth_id, group_id)!
    stud_corr = defaultdict(set)
    for r in sc.itertuples(index=False):
        ch = [int(x) for x in r.chain_rawis]
        comp = int(r.compiler_rawi)
        gid = int(r.group_id)
        for pos in range(1, len(ch) - 1):
            a = ch[pos]
            if a in whole_set and a != comp:
                stud = ch[pos - 1]
                stud_corr[(a, gid)].add(stud)

    for r in sc.itertuples(index=False):
        ch = [int(x) for x in r.chain_rawis]
        comp = int(r.compiler_rawi)
        gid = int(r.group_id)
        # Find highest/first occurrence of a WHOLE_AUTHOR at pos >= 1 (not the book's own compiler!)
        for pos in range(1, len(ch) - 1):
            a = ch[pos]
            if a in whole_set and a != comp:
                teach = ch[pos + 1]
                stud = ch[pos - 1]
                checks_exact = int((a, gid, teach) in auth_book_sets)
                in_theme = int((a, gid) in auth_book_groups)
                # Compute graph topology features strictly WITHOUT critic ratings!
                hapax_cnt = 0
                min_mult = 10**9
                imp_gap = 0
                for p in range(len(ch) - 1):
                    st_u, te_u = ch[p], ch[p + 1]
                    m = edge_mult.get((te_u, st_u), 1)
                    if m <= 2:
                        hapax_cnt += 1
                    if m < min_mult:
                        min_mult = m
                    dy_st = rawi_dy.get(st_u, -1)
                    dy_te = rawi_dy.get(te_u, -1)
                    if dy_st > 0 and dy_te > 0:
                        gap = dy_st - dy_te
                        if gap < -5 or gap > 105:
                            imp_gap += 1
                n_studs = len(stud_corr[(a, gid)])
                ak_rows.append((
                    int(r.version_id), int(r.sanad_id), gid, int(r.book_id), int(r.book_year),
                    int(r.n_words), a, teach, stud,
                    checks_exact, in_theme, int(1 - checks_exact),
                    int(r.all_trusted), int(r.has_liar or r.has_matruk),
                    hapax_cnt, math.log1p(min_mult), imp_gap, n_studs, len(ch),
                ))
                break

    ak = pd.DataFrame(ak_rows, columns=[
        "version_id", "sanad_id", "group_id", "book_id", "book_year",
        "n_words", "auth_id", "teacher_id", "student_id",
        "checks_exact", "in_theme", "fails",
        "all_trusted", "has_accused",
        "hapax_cnt", "log_min_mult", "imp_gap", "n_studs", "chain_len",
    ])
    ak = ak.merge(t3_small, on="version_id", how="left").merge(sb2_small, on="version_id", how="left")
    # Also compute within-theme residualized oracle_bpw and blind_min_d!
    ak["oracle_fe"] = ak["oracle_bpw"] - ak.groupby("group_id")["oracle_bpw"].transform("mean")
    ak["noise_fe"] = ak["blind_min_d"] - ak.groupby("group_id")["blind_min_d"].transform("mean")
    ak["graft_fe"] = ak["graft_energy"] - ak.groupby("group_id")["graft_energy"].transform("mean")
    ak.to_parquet(LOCAL_DIR / "t5_answer_key.parquet", index=False)

    print(f"Matched {len(ak):,} later citations across {ak['group_id'].nunique():,} open themes (overall fail rate = {ak['fails'].mean()*100:.1f}%)")
    ak_tru = ak[ak["all_trusted"] == 1].copy()
    print(f"Strictly ALL-TRUSTED (rank 1-4) subset: {len(ak_tru):,} citations across {ak_tru['group_id'].nunique():,} open themes (fail rate = {ak_tru['fails'].mean()*100:.1f}%)")

    # Subset with BOTH blind-tree graft scores AND Scoreboard v2 scores (fair head-to-head!)
    ak_full = ak.dropna(subset=["graft_energy", "oracle_bpw"]).copy()
    ak_tru_full = ak_tru.dropna(subset=["graft_energy", "oracle_bpw"]).copy()
    print(f"Complete-feature subset (has BOTH blind-tree & oracle_bpw): All={len(ak_full):,}, All-Trusted={len(ak_tru_full):,} (fail={ak_tru_full['fails'].mean()*100:.1f}%)\n")

    for pool_name, pool_df in [
        ("ALL CHAINS (no critic ratings used)", ak_full),
        ("STRICTLY ALL-TRUSTED (rank 1-4 ONLY — ZERO CRITIC CIRCULARITY!)", ak_tru_full),
    ]:
        print(f"--- {pool_name} (n={len(pool_df):,}, {pool_df['group_id'].nunique():,} themes) ---")
        y = pool_df["fails"].values
        g = pool_df["group_id"].values
        # Univariate AUCs (orientation: positive = predicts FAILURE!)
        for fname, col, sign in [
            ("Blind Phylogenetic GraftE", "graft_energy", +1),
            ("Blind Phylogenetic LOO Rank", "loo_rank_pct", +1),
            ("Blind Text Noise (min_d)", "blind_min_d", +1),
            ("Chain-Blind oracle_bpw (Scoreboard v2)", "oracle_bpw", +1),
            ("Chain-Blind oracle_bpw (within-theme FE)", "oracle_fe", +1),
            ("Scoreboard ghost_bpw", "ghost_bpw", +1),
            ("Graph: -n_studs (lack of corroboration)", "n_studs", -1),
            ("Graph: -log(min_edge_mult)", "log_min_mult", -1),
            ("Graph: hapax_edge count (<=2)", "hapax_cnt", +1),
            ("Graph: impossible_gap count", "imp_gap", +1),
        ]:
            pt, lo, hi, _ = boot_auc(g, y, sign * pool_df[col].values)
            print(f"  Univariate {fname:42s}: AUC = {pt:.4f} [{lo:.4f}–{hi:.4f}]")

        # Strict 5-fold GroupKFold by group_id: Graph-Only vs Text/Tree-Only vs Combined!
        graph_feats = ["n_studs", "log_min_mult", "hapax_cnt", "imp_gap", "chain_len", "book_year"]
        text_feats = ["graft_energy", "graft_norm", "blind_min_d", "loo_rank_pct", "oracle_bpw", "oracle_fe", "ghost_bpw", "n_words"]
        comb_feats = graph_feats + text_feats

        lr_g, gb_g = eval_cv_auc(pool_df, graph_feats)
        lr_t, gb_t = eval_cv_auc(pool_df, text_feats)
        lr_c, gb_c = eval_cv_auc(pool_df, comb_feats)

        for mname, sc_g, sc_t, sc_c in [
            ("LogisticReg (5-fold GroupKFold)", lr_g, lr_t, lr_c),
            ("GradBoost   (5-fold GroupKFold)", gb_g, gb_t, gb_c),
        ]:
            ag, lg, hg, _ = boot_auc(g, y, sc_g)
            at, lt, ht, _ = boot_auc(g, y, sc_t)
            ac, lc, hc, _ = boot_auc(g, y, sc_c)
            da, lda, hda = boot_delta_auc(g, y, sc_c, sc_g)
            print(
                f"  {mname}: GraphOnly={ag:.4f} [{lg:.4f}-{hg:.4f}] | "
                f"BlindTree+Text={at:.4f} [{lt:.4f}-{ht:.4f}] | "
                f"Combined={ac:.4f} [{lc:.4f}-{hc:.4f}] | "
                f"Lift over Graph = {da:+.4f} [{lda:+.4f},{hda:+.4f}]"
            )
        print()

    # =========================================================================
    # PART B: CLASSICAL ILAL VERDICTS (out/ilal/) — ZERO-CIRCULARITY IKHTILAF AL-THIQAT!
    # =========================================================================
    print("=" * 94)
    print("PART B: CLASSICAL ILAL VERDICTS (out/ilal/) — PREFERRED vs REJECTED AMONG ALL-TRUSTED CHAINS!")
    print("=" * 94)

    # Pull open-split Ilal cases with outcome == 'prefer' and map version_chains to corpus sanad_id!
    ilal_df = con.execute(
        """
        SELECT
            v.case_id,
            v.dispute,
            v.preferred,
            v.rejected,
            v.defects,
            vc.group_id,
            vc.version,
            vc.sanad_id,
            vc.book_id
        FROM ilal_verdicts v
        JOIN ilal_vchains_open vc
          ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer'
          AND v.preferred IS NOT NULL
          AND v.rejected IS NOT NULL
          AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()
    print(f"Loaded {len(ilal_df):,} open-split Ilal version-chain mappings across {ilal_df['case_id'].nunique():,} cases ({ilal_df['group_id'].nunique():,} themes)")

    # Label each row as preferred (1) vs rejected (0)
    pref_flags = []
    other_teach_flags = []
    for r in ilal_df.itertuples(index=False):
        ver = str(r.version)
        pr = set(r.preferred) if isinstance(r.preferred, (list, np.ndarray)) else {str(r.preferred)}
        rj = set(r.rejected) if isinstance(r.rejected, (list, np.ndarray)) else {str(r.rejected)}
        defs = set(r.defects) if isinstance(r.defects, (list, np.ndarray)) else set()
        if ver in pr and ver not in rj:
            pref_flags.append(1)
        elif ver in rj and ver not in pr:
            pref_flags.append(0)
        else:
            pref_flags.append(-1)
        other_teach_flags.append(int("other_teacher" in defs))

    ilal_df["is_pref"] = pref_flags
    ilal_df["is_other_teacher"] = other_teach_flags
    ilal_df = ilal_df[ilal_df["is_pref"] >= 0].copy()

    # Join our open-split chain features (all_trusted, hapax_cnt, min_mult, graft_energy, blind_min_d, oracle_bpw!)
    # Compute graph features per sanad_id in open_df!
    sc_idx = sc.drop_duplicates("sanad_id").copy()
    h_list, m_list, g_list = [], [], []
    for cr in sc_idx["chain_rawis"]:
        ch = [int(x) for x in cr]
        hc = 0
        mm = 10**9
        ig = 0
        for p in range(len(ch) - 1):
            st_u, te_u = ch[p], ch[p + 1]
            mu = edge_mult.get((te_u, st_u), 1)
            if mu <= 2: hc += 1
            if mu < mm: mm = mu
            dy_st, dy_te = rawi_dy.get(st_u, -1), rawi_dy.get(te_u, -1)
            if dy_st > 0 and dy_te > 0:
                gap = dy_st - dy_te
                if gap < -5 or gap > 105: ig += 1
        h_list.append(hc)
        m_list.append(math.log1p(mm))
        g_list.append(ig)
    sc_idx["hapax_cnt"] = h_list
    sc_idx["log_min_mult"] = m_list
    sc_idx["imp_gap"] = g_list
    sc_idx = sc_idx[["sanad_id", "version_id", "all_trusted", "has_liar", "has_matruk", "hapax_cnt", "log_min_mult", "imp_gap", "n_words", "book_year"]]
    sc_idx = sc_idx.merge(t3_small, on="version_id", how="left").merge(sb2_small, on="version_id", how="left")

    im = ilal_df.merge(sc_idx, on="sanad_id", how="inner")
    print(f"Joined to single-chain full texts: {len(im):,} rows ({im['case_id'].nunique():,} cases)")

    # Aggregate within each (case_id, dispute, is_pref) to compare PREFERRED vs REJECTED side of the exact same dispute!
    # Keep disputes where we have BOTH preferred AND rejected witnesses!
    for sub_lbl, sub_df in [
        ("ALL Ilal disputes", im),
        ("STRICTLY ALL-TRUSTED disputes (BOTH preferred & rejected are rank 1-4!)", im[im["all_trusted"] == True]),
        ("ALL-TRUSTED `other_teacher` disputes ONLY!", im[(im["all_trusted"] == True) & (im["is_other_teacher"] == 1)]),
    ]:
        # Aggregate per (case_id, dispute, is_pref)
        agg = sub_df.groupby(["case_id", "dispute", "group_id", "is_pref"]).agg(
            n_chains=("sanad_id", "nunique"),
            graft_energy=("graft_energy", "mean"),
            blind_min_d=("blind_min_d", "mean"),
            loo_rank_pct=("loo_rank_pct", "mean"),
            oracle_bpw=("oracle_bpw", "mean"),
            ghost_bpw=("ghost_bpw", "mean"),
            hapax_cnt=("hapax_cnt", "mean"),
            log_min_mult=("log_min_mult", "mean"),
            imp_gap=("imp_gap", "mean"),
        ).reset_index()
        piv0 = agg[agg["is_pref"] == 0].set_index(["case_id", "dispute", "group_id"])
        piv1 = agg[agg["is_pref"] == 1].set_index(["case_id", "dispute", "group_id"])
        both = piv1.join(piv0, lsuffix="_pref", rsuffix="_rej", how="inner").reset_index()
        print(f"\n--- {sub_lbl}: {len(both):,} paired disputes across {both['group_id'].nunique():,} open themes ---")
        if len(both) < 20:
            continue

        # Pairwise accuracy: does the PREFERRED side have LOWER GraftE / LOWER Noise / LOWER oracle_bpw / MORE chains / HIGHER min_mult?
        for fname, col, prefer_lower in [
            ("Blind Tree GraftE (lower=preferred)", "graft_energy", True),
            ("Blind Tree LOO Rank (lower=preferred)", "loo_rank_pct", True),
            ("Blind Text Noise min_d (lower=preferred)", "blind_min_d", True),
            ("Chain-Blind oracle_bpw (lower=preferred)", "oracle_bpw", True),
            ("Scoreboard ghost_bpw (lower=preferred)", "ghost_bpw", True),
            ("Graph: Corpus chain count (higher=preferred)", "n_chains", False),
            ("Graph: log(min_edge_mult) (higher=preferred)", "log_min_mult", False),
            ("Graph: hapax_edge count (lower=preferred)", "hapax_cnt", True),
        ]:
            s = both.dropna(subset=[f"{col}_pref", f"{col}_rej"])
            if prefer_lower:
                diff = s[f"{col}_rej"].values - s[f"{col}_pref"].values
            else:
                diff = s[f"{col}_pref"].values - s[f"{col}_rej"].values
            dec = diff != 0
            if dec.sum() < 20:
                continue
            wins = (diff[dec] > 0).astype(float)
            pt, _, lo, hi, nt = theme_cluster_bootstrap(s["group_id"].values[dec], wins)
            print(f"  {fname:45s}: win={pt*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] (n={int(dec.sum()):4,d} decisive, {nt:3,d} th)")

    print(f"\nFinished Probe T5 in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
