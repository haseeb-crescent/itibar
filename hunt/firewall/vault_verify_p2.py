"""One-shot locked holdout & vault verification for Phase 2 Claims 5-9.

Requires BOTH:
  HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1

IMPORTANT:
  - Claims 7, 8B, 9A, 9B test on BRAND-NEW, 100% GENUINELY UNSEEN locked 50% chapter holdouts
    of newly acquired Phase 2 texts (Tahdhib al-ahkam 5,768 reps, al-Istibsar 2,733, Sharh al-Akhbar 2,117,
    al-Khisal 672, al-Amali 623, Mudawwana Kubra Clean 3,115) + locked external halves.
  - Claims 5, 6, 8A also evaluate on itibar's 20% vault split (noted transparently as Phase 2).
  - All model parameters (CTMC lambda(t), surprisal model, Contrastive Paraphrase MLP weights)
    are frozen strictly from the OPEN splits — ZERO refitting on locked data!

Outputs:
  - hunt/local/firewall_cache/vault_results_p2.json
"""
from __future__ import annotations

import itertools
import json
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, spearmanr
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import roc_auc_score

from itibar.text.normalize import skeleton, stem as ar_stem

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    MANDATORY_STOP,
    build_or_load_surprisal_model,
    score_pair,
    word_surprisal,
)
from hunt.firewall.lib.vault import CACHE_DIR, assert_ext_holdout_unlocked, assert_vault_unlocked
from hunt.firewall.probes.probe_p2_1_ctmc_phylo_hgt import (
    build_isnad_tree_for_witnesses,
    cond_ctmc_prob1,
    extract_content_stems,
    felsenstein_tree_loglik_and_loo,
    infer_split_year,
    integrated_hazard,
    site_prior_pi,
)
from hunt.firewall.probes.probe_p2_2_soft_neptune import (
    score_theme_neptune_detectors,
    simulate_oral_hops,
)
from hunt.firewall.probes.probe_p2_3_shii_asr_and_freeze import (
    find_imami_lca,
    match_two_books_open,
    reconstruct_ancestor_msa,
    token_edit_similarity,
)
from hunt.firewall.probes.probe_p2_3b_shii_freeze_killtest import (
    extract_imami_tags_full,
    has_kafi_or_saduq_direct_quote,
    lower_chain_prefix_tokens,
)
from hunt.firewall.probes.probe_p2_5_paraphrase_smuggling import (
    ContrastiveParaphraseMLP,
    tokens_to_root_doc,
)


def verify_claim5_ctmc_hgt(con, model: dict, rawi_death: dict[int, float], rates: np.ndarray, floor: float, stem_df: dict[str, int], n_themes: int) -> dict:
    print("\n================ CLAIM 5: CTMC Radiocarbon Clock & Felsenstein HGT (Vault) ================")
    # 5A: Radiocarbon Clock on VAULT themes (never used in CTMC training!)
    df_v = con.execute(
        """
        WITH good_themes AS (
            SELECT group_id FROM texts_vault
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 12 AND 55 AND book_id NOT IN (55, 56)
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 4
            ORDER BY hash(group_id) LIMIT 450
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran, b.year AS book_yr,
                   t.chains[1] AS sanad_id
            FROM texts_vault t
            JOIN good_themes g ON t.group_id = g.group_id
            JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 12 AND 55
              AND t.book_id NOT IN (55, 56) AND b.year IS NOT NULL AND b.year <= 380 AND len(t.chains) >= 1
        ),
        c_rawis AS (
            SELECT st.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM sub_t st JOIN sanad_rawis sr ON st.sanad_id = sr.sanad_id
            GROUP BY st.version_id
        )
        SELECT st.group_id, st.book_id, st.book_yr, st.tok_cmp, st.tok_quran, cr.rawis_topdown
        FROM sub_t st JOIN c_rawis cr ON st.version_id = cr.version_id
        """
    ).fetchdf()

    true_ts, pred_ts = [], []
    t_grid = np.linspace(30.0, 260.0, 47)
    for gid, grp in df_v.groupby("group_id"):
        seen_b, kept = set(), []
        for r in grp.itertuples(index=False):
            if r.book_id not in seen_b:
                seen_b.add(r.book_id)
                kept.append(r)
            if len(kept) >= 12:
                break
        if len(kept) < 4:
            continue
        stems = [extract_content_stems(list(r.tok_cmp), r.tok_quran, model) for r in kept]
        vocab = sorted({w for s in stems for w in s})
        if len(vocab) < 8:
            continue
        v_idx = {w: i for i, w in enumerate(vocab)}
        pi = np.array([site_prior_pi(w, stem_df, n_themes) for w in vocab], dtype=np.float64)
        X = np.zeros((len(kept), len(vocab)), dtype=np.int8)
        for i, s in enumerate(stems):
            for w in s:
                X[i, v_idx[w]] = 1
        chains = [list(r.rawis_topdown) for r in kept]
        added = 0
        for i in range(len(kept)):
            for j in range(i + 1, len(kept)):
                set_j = set(chains[j])
                lca_yr = None
                for rid in reversed(chains[i]):
                    if rid in set_j:
                        dy = rawi_death.get(rid)
                        if dy is not None and 30 <= dy <= 280:
                            lca_yr = float(dy)
                            break
                if lca_yr is None:
                    continue
                t_x, t_y = float(min(kept[i].book_yr, 360)), float(min(kept[j].book_yr, 360))
                if t_x < lca_yr or t_y < lca_yr:
                    continue
                t_hat, _, _ = infer_split_year(X[i], X[j], pi, t_x, t_y, rates, floor, t_grid)
                true_ts.append(lca_yr)
                pred_ts.append(t_hat)
                added += 1
                if added >= 8:
                    break
            if added >= 8:
                break

    true_arr, pred_arr = np.array(true_ts), np.array(pred_ts)
    rho, pval = spearmanr(true_arr, pred_arr)
    era_means = {}
    for lo, hi in [(50, 100), (100, 140), (140, 180), (180, 220)]:
        m = (true_arr >= lo) & (true_arr < hi)
        era_means[f"{lo}-{hi}"] = round(float(pred_arr[m].mean()), 1) if m.sum() >= 5 else None
    mono = (
        era_means["50-100"] < era_means["100-140"] < era_means["140-180"] < era_means["180-220"]
    )
    print(f"  5A Radiocarbon Clock (Vault, n={len(true_arr):,}): rho={rho:+.4f} (p={pval:.2e}) | era means={era_means} | monotonic={mono}")

    # 5B: Two-Pass Felsenstein HGT on Musnad al-Rabi' Core (Vault)
    df_r = con.execute(
        """
        WITH target_themes AS (
            SELECT DISTINCT group_id FROM texts_vault WHERE kind = 'full' AND book_id = 56
            INTERSECT
            SELECT DISTINCT group_id FROM texts_vault WHERE kind = 'full' AND book_id IN (8, 26)
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, t.no_inbook AS hadith_no, t.tok_cmp, t.tok_quran,
                   CASE WHEN t.book_id = 56 THEN 220 ELSE b.year END AS book_yr,
                   CASE WHEN len(t.chains) >= 1 THEN t.chains[1] ELSE NULL END AS sanad_id
            FROM texts_vault t
            JOIN target_themes g ON t.group_id = g.group_id
            JOIN books b ON t.book_id = b.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) >= 8 AND (t.book_id = 56 OR (b.year IS NOT NULL AND b.year <= 380))
        ),
        c_rawis AS (
            SELECT st.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM sub_t st JOIN sanad_rawis sr ON st.sanad_id = sr.sanad_id
            WHERE st.sanad_id IS NOT NULL
            GROUP BY st.version_id
        )
        SELECT st.group_id, st.version_id, st.book_id, st.hadith_no, st.book_yr, st.tok_cmp, st.tok_quran, cr.rawis_topdown
        FROM sub_t st LEFT JOIN c_rawis cr ON st.version_id = cr.version_id
        """
    ).fetchdf()

    rabi_res, tay_res, pl2_res = [], [], []
    rng = np.random.default_rng(777)
    alpha_grid = np.linspace(0.0, 0.98, 20)
    tg_grid = np.array([93.0, 120.0, 145.0, 165.0, 185.0, 205.0, 225.0, 245.0])

    for gid, grp in df_r.groupby("group_id"):
        rows = list(grp.itertuples(index=False))
        def _pno(v):
            try: return int(str(v).strip())
            except Exception: return 0
        rabi_rows = [r for r in rows if r.book_id == 56 and _pno(r.hadith_no) <= 750]
        muw_rows = [r for r in rows if r.book_id in (8, 26)]
        other_rows = [r for r in rows if r.book_id not in (8, 26, 56)]
        if not rabi_rows or not muw_rows or len(other_rows) < 2:
            continue
        seen_b, kept = {muw_rows[0].book_id}, [muw_rows[0]]
        for r in other_rows:
            if r.book_id not in seen_b and r.rawis_topdown is not None:
                seen_b.add(r.book_id)
                kept.append(r)
            if len(kept) >= 16:
                break
        kept.append(rabi_rows[0])
        rabi_i = len(kept) - 1
        stems = [extract_content_stems(list(r.tok_cmp), r.tok_quran, model) for r in kept]
        vocab = sorted({w for s in stems for w in s})
        if len(vocab) < 8:
            continue
        v_idx = {w: i for i, w in enumerate(vocab)}
        pi = np.array([site_prior_pi(w, stem_df, n_themes) for w in vocab], dtype=np.float64)
        X = np.zeros((len(kept), len(vocab)), dtype=np.int8)
        for i, s in enumerate(stems):
            for w in s:
                X[i, v_idx[w]] = 1
        chains = [list(r.rawis_topdown) if r.rawis_topdown is not None else [] for r in kept]
        byrs = [float(r.book_yr) if r.book_yr is not None else 250.0 for r in kept]
        edges, root, n_nodes, l2r = build_isnad_tree_for_witnesses(chains, byrs, rawi_death, rates, floor)
        r2l = {ri: li for li, ri in l2r.items()}
        _, loo = felsenstein_tree_loglik_and_loo(X, pi, edges, root, n_nodes, l2r)

        def score_one(tx, pv, dx, dy, ty):
            llv = float(np.sum(np.where(tx == 1, np.log(pv), np.log(1.0 - pv))))
            bll = llv
            for tg in tg_grid:
                if tg > min(dy, ty): continue
                dh = integrated_hazard(tg, dy, rates) + integrated_hazard(tg, ty, rates) + floor
                pd1 = cond_ctmc_prob1(dx.astype(np.float64), pi, dh)
                for al in alpha_grid[1:]:
                    pm = (1.0 - al) * pv + al * pd1
                    ll = float(np.sum(np.where(tx == 1, np.log(pm), np.log(1.0 - pm))))
                    if ll > bll: bll = ll
            tp, _, _ = infer_split_year(tx, dx, pi, ty, dy, rates, floor)
            return bll - llv, tp

        dll_r, tp_r = score_one(X[rabi_i], loo[r2l[rabi_i]], X[0], 179.0, 220.0)
        rabi_res.append((dll_r, tp_r))

        # Planted k=2 oral smuggler
        xe = X[0].copy()
        ones = np.where(xe == 1)[0]
        zeros = np.where(xe == 0)[0]
        nd = max(1, int(0.20 * len(ones)))
        if len(ones) > nd: xe[rng.choice(ones, nd, replace=False)] = 0
        if len(zeros) > 0: xe[rng.choice(zeros, min(len(zeros), max(1, int(0.08 * len(ones)))), replace=False)] = 1
        dll_p, _ = score_one(xe, loo[r2l[rabi_i]], X[0], 179.0, 220.0)
        pl2_res.append(dll_p)

        for idx_k, r in enumerate(kept):
            if r.book_id == 29 and idx_k not in (0, rabi_i) and 6659 not in chains[idx_k]:
                dll_t, tp_t = score_one(X[idx_k], loo[r2l[idx_k]], X[0], 179.0, 204.0)
                tay_res.append((dll_t, tp_t))
                break

    r_dll = np.array([x[0] for x in rabi_res])
    r_tp = np.array([x[1] for x in rabi_res])
    t_dll = np.array([x[0] for x in tay_res])
    auc_k2 = float(roc_auc_score([0] * len(t_dll) + [1] * len(pl2_res), list(t_dll) + list(pl2_res))) if len(t_dll) >= 3 else float("nan")

    pass_5a = (rho >= 0.40) and mono
    pass_5b = (float(np.sum(r_dll)) >= 200.0) and (float(np.mean(r_dll >= 2.0)) >= 0.45) and (float(np.median(r_tp)) >= 150.0) and (float(np.mean(t_dll >= 2.0)) <= 0.15) and (auc_k2 >= 0.90)
    print(f"  5B Vault HGT Rabi' (n={len(r_dll)}): sum(dLL)={np.sum(r_dll):+.1f}, dLL>=2={100*np.mean(r_dll>=2):.1f}%, med_t_pair={np.median(r_tp):.1f} AH")
    print(f"     Vault Control Tayalisi (n={len(t_dll)}): dLL>=2={100*np.mean(t_dll>=2):.1f}% | Planted k=2 AUC={auc_k2:.4f}")
    verdict = "SURVIVED" if (pass_5a and pass_5b) else "FALSIFIED"
    print(f"  >>> CLAIM 5 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_5a": bool(pass_5a), "pass_5b": bool(pass_5b),
        "clock_n": int(len(true_arr)), "clock_rho": round(float(rho), 4), "clock_era_means": era_means,
        "rabi_n": int(len(r_dll)), "rabi_sum_dll": round(float(np.sum(r_dll)), 1),
        "rabi_pct_dll_ge2": round(100.0 * float(np.mean(r_dll >= 2.0)), 1),
        "rabi_med_t_pair": round(float(np.median(r_tp)), 1),
        "tayalisi_n": int(len(t_dll)), "tayalisi_pct_dll_ge2": round(100.0 * float(np.mean(t_dll >= 2.0)), 1) if len(t_dll) else None,
        "planted_k2_auc": round(auc_k2, 4),
    }


def verify_claim6_soft_neptune(con, model: dict, rates: np.ndarray, floor: float, stem_df: dict[str, int], n_themes: int) -> dict:
    print("\n================ CLAIM 6: Soft Neptune Pre-160 Oral Benchmark & Null (Vault) ================")
    df = con.execute(
        """
        WITH prim_books AS (
            SELECT book_id, year FROM books
            WHERE book_id NOT IN (55, 56) AND year IS NOT NULL AND year <= 420
              AND (quoting IS NULL OR TRIM(CAST(quoting AS VARCHAR)) = '')
        ),
        rich_themes AS (
            SELECT t.group_id FROM texts_vault t JOIN prim_books pb ON t.book_id = pb.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 12 AND 65 AND len(t.chains) >= 1
            GROUP BY t.group_id HAVING COUNT(DISTINCT t.book_id) >= 5
            ORDER BY hash(t.group_id) LIMIT 650
        ),
        sub_t AS (
            SELECT t.group_id, t.version_id, t.book_id, pb.year AS book_yr, t.tok_cmp, t.tok_quran, t.chains[1] AS sanad_id
            FROM texts_vault t JOIN rich_themes rt ON t.group_id = rt.group_id JOIN prim_books pb ON t.book_id = pb.book_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 12 AND 65 AND len(t.chains) >= 1
        ),
        c_rawis AS (
            SELECT st.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM sub_t st JOIN sanad_rawis sr ON st.sanad_id = sr.sanad_id GROUP BY st.version_id
        )
        SELECT st.group_id, st.book_id, st.book_yr, st.tok_cmp, st.tok_quran, cr.rawis_topdown
        FROM sub_t st JOIN c_rawis cr ON st.version_id = cr.version_id
        """
    ).fetchdf()

    themes = []
    for gid, grp in df.groupby("group_id"):
        by_b = {}
        for r in grp.itertuples(index=False):
            bid = int(r.book_id)
            if bid not in by_b or len(r.tok_cmp) > len(by_b[bid].tok_cmp):
                by_b[bid] = r
        rows = sorted(by_b.values(), key=lambda r: (float(r.book_yr), int(r.book_id)))[:18]
        if len(rows) < 5: continue
        stems = [extract_content_stems(list(r.tok_cmp), r.tok_quran, model) for r in rows]
        vocab = sorted({w for s in stems for w in s})
        if len(vocab) < 8: continue
        v_idx = {w: i for i, w in enumerate(vocab)}
        pi = np.array([site_prior_pi(w, stem_df, n_themes) for w in vocab], dtype=np.float64)
        idf = np.array([-math.log2((stem_df.get(w, 1) + 0.5) / (n_themes + 1.0)) for w in vocab], dtype=np.float64)
        X = np.zeros((len(rows), len(vocab)), dtype=np.int8)
        for i, s in enumerate(stems):
            for w in s: X[i, v_idx[w]] = 1
        chains = [list(r.rawis_topdown) for r in rows]
        subs = [set(ch[1:]) if len(ch) > 1 else set() for ch in chains]
        bids = [int(r.book_id) for r in rows]
        byrs = np.array([float(r.book_yr) for r in rows], dtype=np.float64)
        N = len(rows)
        disj = np.zeros((N, N), dtype=bool)
        for i in range(N):
            for j in range(i + 1, N):
                if bids[i] != bids[j] and subs[i] and subs[j] and subs[i].isdisjoint(subs[j]):
                    disj[i, j] = disj[j, i] = True
        themes.append({"gid": int(gid), "X": X, "pi": pi, "idf": idf, "chains": chains, "book_ids": bids, "book_yrs": byrs, "disj": disj})

    # 6A: Hiding Muwatta' (6659) & Abd al-Razzaq (4533) at k=3 oral hops on VAULT
    rng = np.random.default_rng(999)
    k3_aucs = {}
    for label, hide_b, arid in [("Muwatta'", {8, 25, 26}, 6659), ("Abd_al_Razzaq", {61, 132, 247}, 4533)]:
        pos, neg = [], []
        for td in themes:
            ki = [i for i, b in enumerate(td["book_ids"]) if b not in hide_b]
            if len(ki) < 4: continue
            recs = [i for i in ki if arid in td["chains"][i]]
            if len(recs) >= 3: pos.append((td, ki, recs))
            elif len(recs) == 0 and not any(b in hide_b for b in td["book_ids"]): neg.append((td, ki))
        neg_s = [score_theme_neptune_detectors(td["X"][ki], td["pi"], td["idf"], td["disj"][np.ix_(ki, ki)], td["book_yrs"][ki], rates, floor)["d1_ctmc_neptune_bf"] for td, ki in neg[:200]]
        pos_base, pos_k3 = [], []
        for td, ki, recs in pos:
            pos_base.append(score_theme_neptune_detectors(td["X"][ki], td["pi"], td["idf"], td["disj"][np.ix_(ki, ki)], td["book_yrs"][ki], rates, floor)["d1_ctmc_neptune_bf"])
            pm = {oi: ni for ni, oi in enumerate(ki)}
            rn = [pm[r] for r in recs]
            Xm = td["X"][ki].copy()
            dm = td["disj"][np.ix_(ki, ki)].copy()
            for a in range(len(rn)):
                for b in range(a + 1, len(rn)): dm[rn[a], rn[b]] = dm[rn[b], rn[a]] = True
            for r in rn: Xm[r] = simulate_oral_hops(Xm[r], td["pi"], 3, rng, hop_loss=0.11)
            pos_k3.append(score_theme_neptune_detectors(Xm, td["pi"], td["idf"], dm, td["book_yrs"][ki], rates, floor)["d1_ctmc_neptune_bf"])
        yt = [0] * len(neg_s) + [1] * len(pos_k3)
        a_base = float(roc_auc_score(yt, neg_s + pos_base))
        a_k3 = float(roc_auc_score(yt, neg_s + pos_k3))
        k3_aucs[label] = {"n_pos": len(pos), "n_neg": len(neg_s), "auc_base": round(a_base, 3), "auc_k3": round(a_k3, 3), "dAUC": round(a_k3 - a_base, 3)}
        print(f"  6A Vault Hidden {label:14s} (pos={len(pos):2d}, k=3 oral hops): D1 AUC = {a_k3:.3f} (dAUC = {a_k3 - a_base:+.3f})")

    # 6B: Real unmodified Vault primary Sunni scan
    real_bfs = []
    pair_top = Counter()
    pair_all = Counter()
    for td in themes:
        sc = score_theme_neptune_detectors(td["X"], td["pi"], td["idf"], td["disj"], td["book_yrs"], rates, floor)
        real_bfs.append(sc["d1_ctmc_neptune_bf"])
        N = len(td["book_ids"])
        for i in range(N):
            for j in range(i + 1, N):
                if td["disj"][i, j]:
                    pair_all[tuple(sorted((td["book_ids"][i], td["book_ids"][j])))] += 1
        if sc["d1_ctmc_neptune_bf"] >= 3.0:
            # Record disjoint pairs in this high-BF theme
            W = td["X"] * td["idf"][None, :]
            cos = (W @ W.T) / (np.maximum(np.linalg.norm(W, axis=1), 1e-9)[:, None] * np.maximum(np.linalg.norm(W, axis=1), 1e-9)[None, :])
            for i in range(N):
                for j in range(i + 1, N):
                    if td["disj"][i, j] and cos[i, j] >= 0.35:
                        pair_top[tuple(sorted((td["book_ids"][i], td["book_ids"][j])))] += 1

    bf_arr = np.array(real_bfs)
    pct_ge3 = 100.0 * float(np.mean(bf_arr >= 3.0))
    tot_t = max(1, sum(pair_top.values()))
    tot_a = max(1, sum(pair_all.values()))
    max_pair_hit = 0
    for bp, c in pair_top.items():
        if c >= 5:
            exp = (pair_all[bp] / tot_a) * tot_t
            z = (c - exp) / math.sqrt(max(exp, 0.5))
            if z >= 5.0:
                max_pair_hit += 1
    print(f"  6B Vault Real Primary Sunni Scan (n={len(bf_arr)}): BF>=3.0 = {int((bf_arr>=3.0).sum())}/{len(bf_arr)} ({pct_ge3:.2f}%) | recurring uncredited pairs (obs>=5, Z>=5) = {max_pair_hit}")

    pass_6a = all(v["dAUC"] >= 0.20 and v["auc_k3"] >= 0.68 for v in k3_aucs.values())
    pass_6b = (pct_ge3 < 5.0) and (max_pair_hit == 0)
    verdict = "SURVIVED" if (pass_6a and pass_6b) else "FALSIFIED"
    print(f"  >>> CLAIM 6 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_6a": bool(pass_6a), "pass_6b": bool(pass_6b),
        "k3_validation": k3_aucs, "vault_n_themes": int(len(bf_arr)),
        "vault_pct_bf_ge3": round(pct_ge3, 2), "vault_recurring_pairs": int(max_pair_hit),
    }


def verify_claim7_shii_freeze_and_asr(model: dict, ext_hold: pd.DataFrame, ext_all: pd.DataFrame) -> dict:
    print("\n================ CLAIM 7: Shi'i Early Freeze & Blind LOBO ASR (100% UNSEEN LOCKED HOLDOUTS!) ================")
    books_h = {k: g.reset_index(drop=True) for k, g in ext_hold.groupby("book_key")}
    idah_df = ext_all[ext_all["book_key"] == "idah"].reset_index(drop=True)  # calibration benchmark (out-of-canon Qayrawan)

    # 7A: Strictly lower-chain-disjoint 140-195 AH Shi'i pairs on LOCKED 50% holdouts of Kafi, Tahdhib, Faqih, Mahasin!
    pairs_h = [
        ("kafi", "tahdhib"),
        ("kafi", "faqih"),
        ("faqih", "tahdhib"),
        ("mahasin", "tahdhib"),
        ("mahasin", "kafi"),
    ]
    disj_rows = []
    p_dfs = {}
    for ba, bb in pairs_h:
        mdf = match_two_books_open(books_h[ba], books_h[bb], model)
        p_dfs[(ba, bb)] = mdf
        for r in mdf.itertuples(index=False):
            la, lb = len(r.toks_a), len(r.toks_b)
            if min(la, lb) < 10 or max(la, lb) > 80 or not (0.65 <= la / lb <= 1.54):
                continue
            lca = find_imami_lca(extract_imami_tags_full(r.isnad_a), extract_imami_tags_full(r.isnad_b))
            if lca is None:
                continue
            lca_name, lca_yr = lca
            direct_cite = has_kafi_or_saduq_direct_quote(r.isnad_a) or has_kafi_or_saduq_direct_quote(r.isnad_b)
            pa = lower_chain_prefix_tokens(r.isnad_a, lca_name)
            pb = lower_chain_prefix_tokens(r.isnad_b, lca_name)
            if (not direct_cite) and len(pa) >= 1 and len(pb) >= 1 and len(pa & pb) == 0:
                disj_rows.append({"lca_yr": lca_yr, "lca_name": lca_name, "dice": float(r.dice), "exact_tract": int(r.exact_tract), "pair": f"{ba}-{bb}"})

    ddf = pd.DataFrame(disj_rows)
    sub_140_195 = ddf[(ddf["lca_yr"] >= 140) & (ddf["lca_yr"] < 195)]
    sub_140_160 = ddf[(ddf["lca_yr"] >= 140) & (ddf["lca_yr"] < 160)]
    m_dice_195 = float(sub_140_195["dice"].mean()) if len(sub_140_195) else 0.0
    m_tr_195 = float(sub_140_195["exact_tract"].mean()) if len(sub_140_195) else 0.0
    m_dice_160 = float(sub_140_160["dice"].mean()) if len(sub_140_160) else 0.0
    print(f"  7A LOCKED Strictly Lower-Chain-Disjoint Shi'i 140-195 AH (n={len(sub_140_195)}): Dice = {m_dice_195:.4f}, ExTract = {m_tr_195:.1f} (Sunni 140-195 baseline = 0.742)")
    print(f"     LOCKED Strictly Lower-Chain-Disjoint Shi'i 140-160 AH (n={len(sub_140_160)}): Dice = {m_dice_160:.4f}")

    # 7B: Blind Out-of-Canon LOBO ASR predicting Qayrawan (Idah + locked Da'a'im) from LOCKED Imami branches (Kafi + Faqih + Tahdhib)!
    lobo_all = []
    for q_name, q_df in [("idah", idah_df), ("dacaim_locked", books_h["dacaim"])]:
        q_map: dict[int, dict[str, dict]] = defaultdict(dict)
        for im_b in ("kafi", "faqih", "tahdhib"):
            mdf = match_two_books_open(q_df, books_h[im_b], model)
            for r in mdf.itertuples(index=False):
                q_map[int(r.idx_a)][im_b] = {"toks": list(r.toks_b), "q_toks": list(r.toks_a)}
        for q_idx, brs in q_map.items():
            if len(brs) < 2: continue
            qt = next(iter(brs.values()))["q_toks"]
            im_seqs = [brs[bk]["toks"] for bk in ("kafi", "faqih", "tahdhib") if bk in brs and 0.45 <= len(brs[bk]["toks"]) / max(1, len(qt)) <= 2.2]
            if len(im_seqs) < 2: continue
            recon, _ = reconstruct_ancestor_msa(im_seqs)
            if len(recon) < 6: continue
            rd = score_pair(recon, qt, model)["dice"]
            re_s = token_edit_similarity(recon, qt)
            id_d = [score_pair(s, qt, model)["dice"] for s in im_seqs]
            id_e = [token_edit_similarity(s, qt) for s in im_seqs]
            lobo_all.append({
                "target": q_name, "n_br": len(im_seqs),
                "recon_dice": rd, "mean_indiv_dice": float(np.mean(id_d)),
                "recon_edit": re_s, "mean_indiv_edit": float(np.mean(id_e)),
                "beats_dice": rd > float(np.mean(id_d)), "beats_edit": re_s > float(np.mean(id_e)),
            })

    ldf = pd.DataFrame(lobo_all)
    r_d = float(ldf["recon_dice"].mean()) if len(ldf) else 0.0
    m_d = float(ldf["mean_indiv_dice"].mean()) if len(ldf) else 0.0
    r_e = float(ldf["recon_edit"].mean()) if len(ldf) else 0.0
    m_e = float(ldf["mean_indiv_edit"].mean()) if len(ldf) else 0.0
    w_d = 100.0 * float(ldf["beats_dice"].mean()) if len(ldf) else 0.0
    w_e = 100.0 * float(ldf["beats_edit"].mean()) if len(ldf) else 0.0
    print(f"  7B LOCKED Qayrawan Blind LOBO ASR (n={len(ldf)} clusters): Recon Dice={r_d:.4f} vs MeanIndiv={m_d:.4f} (wins {w_d:.1f}%) | Recon Edit={r_e:.4f} vs MeanIndiv={m_e:.4f} (wins {w_e:.1f}%)")
    l3 = ldf[ldf["n_br"] == 3]
    if len(l3):
        print(f"     Full 3-branch LOCKED clusters (n={len(l3)}): Recon Dice={l3['recon_dice'].mean():.4f} vs MeanIndiv={l3['mean_indiv_dice'].mean():.4f} | Recon Edit={l3['recon_edit'].mean():.4f} vs {l3['mean_indiv_edit'].mean():.4f}")

    pass_7a = (m_dice_195 >= 0.765) and (m_tr_195 >= 10.0)
    pass_7b = (r_d > m_d) and (r_e > m_e) and (w_d > 50.0) and (w_e > 50.0)
    verdict = "SURVIVED" if (pass_7a and pass_7b) else ("PARTIAL" if (pass_7a or pass_7b) else "FALSIFIED")
    print(f"  >>> CLAIM 7 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_7a": bool(pass_7a), "pass_7b": bool(pass_7b),
        "locked_disj_140_195_n": int(len(sub_140_195)), "locked_disj_140_195_dice": round(m_dice_195, 4),
        "locked_disj_140_195_tract": round(m_tr_195, 2),
        "locked_disj_140_160_n": int(len(sub_140_160)), "locked_disj_140_160_dice": round(m_dice_160, 4),
        "lobo_n": int(len(ldf)), "lobo_recon_dice": round(r_d, 4), "lobo_indiv_dice": round(m_d, 4),
        "lobo_win_dice_pct": round(w_d, 1), "lobo_recon_edit": round(r_e, 4), "lobo_indiv_edit": round(m_e, 4),
        "lobo_win_edit_pct": round(w_e, 1),
    }


def verify_claim8_paraphrase_smuggling(con, model: dict, ext_hold: pd.DataFrame) -> dict:
    print("\n================ CLAIM 8: Contrastive Paraphrase Smuggling (Frozen Open Model -> Locked Holdouts!) ================")
    # Re-fit identical open-split SVD + Contrastive MLP strictly on OPEN split (zero locked data touched during training!)
    df_tr = con.execute(
        """
        WITH good_g AS (
            SELECT group_id FROM texts_open
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 70 AND book_id NOT IN (55, 56)
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 2
            ORDER BY hash(group_id) LIMIT 9000
        ),
        ranked AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran,
                   ROW_NUMBER() OVER (PARTITION BY t.group_id, t.book_id ORDER BY len(t.tok_cmp) DESC) AS rn_b
            FROM texts_open t JOIN good_g g ON t.group_id = g.group_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 70 AND t.book_id NOT IN (55, 56)
        ),
        capped AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY hash(version_id)) AS rn_g
            FROM ranked WHERE rn_b = 1
        )
        SELECT group_id, tok_cmp, tok_quran FROM capped WHERE rn_g <= 6
        """
    ).fetchdf()
    tr_nq = [[r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]] for r in df_tr.itertuples(index=False)]
    tr_docs = [tokens_to_root_doc(t, model) for t in tr_nq]
    vec = TfidfVectorizer(min_df=3, max_df=0.12, max_features=35000, token_pattern=r"[^\s]+", sublinear_tf=True)
    X_tf = vec.fit_transform(tr_docs)
    svd = TruncatedSVD(n_components=256, random_state=42)
    X_svd = svd.fit_transform(X_tf).astype(np.float32)
    X_svd /= np.maximum(np.linalg.norm(X_svd, axis=1, keepdims=True), 1e-8)

    train_pairs = []
    for gid, idxs in df_tr.groupby("group_id").indices.items():
        if len(idxs) < 2: continue
        for a_i in range(len(idxs)):
            sa = set(tr_nq[idxs[a_i]])
            if len(sa) < 6: continue
            for b_i in range(a_i + 1, len(idxs)):
                sb = set(tr_nq[idxs[b_i]])
                if len(sb) < 6: continue
                wd = 2.0 * len(sa & sb) / (len(sa) + len(sb))
                if 0.08 <= wd <= 0.55:
                    train_pairs.append((idxs[a_i], idxs[b_i]))

    mlp = ContrastiveParaphraseMLP(d_in=256, d_hid=384, seed=42)
    rng = np.random.default_rng(42)
    tp = np.array(train_pairs, dtype=np.int32)
    for ep in range(22):
        perm = rng.permutation(len(tp))
        lr = 2.5e-3 * (0.5 * (1.0 + math.cos(math.pi * ep / 22))) + 2e-4
        for st in range(0, len(tp) - 512, 512):
            b = tp[perm[st : st + 512]]
            mlp.train_step(X_svd[b[:, 0]], X_svd[b[:, 1]], lr=lr)

    # 8A: Evaluate FROZEN model on VAULT zero-bigram paraphrases!
    df_v = con.execute(
        """
        WITH good_g AS (
            SELECT group_id FROM texts_vault
            WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 70 AND book_id NOT IN (55, 56)
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 2
            ORDER BY hash(group_id) LIMIT 2000
        ),
        ranked AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran,
                   ROW_NUMBER() OVER (PARTITION BY t.group_id, t.book_id ORDER BY len(t.tok_cmp) DESC) AS rn_b
            FROM texts_vault t JOIN good_g g ON t.group_id = g.group_id
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 70 AND t.book_id NOT IN (55, 56)
        ),
        capped AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY group_id ORDER BY hash(version_id)) AS rn_g
            FROM ranked WHERE rn_b = 1
        )
        SELECT group_id, tok_cmp, tok_quran FROM capped WHERE rn_g <= 5
        """
    ).fetchdf()
    v_nq = [[r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]] for r in df_v.itertuples(index=False)]
    Xv_svd = svd.transform(vec.transform([tokens_to_root_doc(t, model) for t in v_nq])).astype(np.float32)
    Xv_svd /= np.maximum(np.linalg.norm(Xv_svd, axis=1, keepdims=True), 1e-8)
    Xv_emb = mlp.encode(Xv_svd)

    v_pos = []
    for gid, idxs in df_v.groupby("group_id").indices.items():
        if len(idxs) < 2: continue
        for a_i in range(len(idxs)):
            sa = set(v_nq[idxs[a_i]])
            if len(sa) < 6: continue
            for b_i in range(a_i + 1, len(idxs)):
                sb = set(v_nq[idxs[b_i]])
                if len(sb) < 6: continue
                wd = 2.0 * len(sa & sb) / (len(sa) + len(sb))
                if 0.05 <= wd < 0.30:
                    sc = score_pair(v_nq[idxs[a_i]], v_nq[idxs[b_i]], model)
                    if sc["exact_tract"] <= 2 and sc["rare_bg_bits"] < 15.0:
                        v_pos.append((idxs[a_i], idxs[b_i]))
    v_pos = v_pos[:1500]
    g_col = df_v["group_id"].values
    na = rng.integers(0, len(df_v), len(v_pos))
    nb = rng.integers(0, len(df_v), len(v_pos))
    ok = g_col[na] != g_col[nb]
    na, nb = na[ok], nb[ok]
    pa, pb = np.array([p[0] for p in v_pos]), np.array([p[1] for p in v_pos])
    auc_v = float(roc_auc_score([1]*len(pa) + [0]*len(na), np.concatenate([np.sum(Xv_emb[pa]*Xv_emb[pb], 1), np.sum(Xv_emb[na]*Xv_emb[nb], 1)])))
    # Retrieval R@10 over 5,000-witness vault gallery
    gal = np.arange(min(5000, len(df_v)))
    eq = [(a, b) for a, b in v_pos if a < len(gal) and b < len(gal)][:500]
    def r10(E):
        G = E[gal]
        hits = 0
        for a, b in eq:
            sims = G @ E[a]
            sims[a] = -9.0
            if int(np.sum(sims > sims[b])) + 1 <= 10:
                hits += 1
        return hits / max(1, len(eq))
    r10_svd = r10(Xv_svd)
    r10_mlp = r10(Xv_emb)
    print(f"  8A Vault Zero-Bigram Paraphrase Eval (n={len(pa)} pairs, {len(eq)} queries): AUC={auc_v:.4f} | R@10 SVD={100*r10_svd:.1f}% vs MLP={100*r10_mlp:.1f}%")

    # 8B: Scan 100% UNSEEN LOCKED 50% external holdouts against ALL Sunni themes for high-specificity paraphrase-only crossings!
    su_rep = con.execute(
        """
        WITH all_t AS (
            SELECT group_id, version_id, book_id, tok_cmp, tok_quran, cmp_text FROM texts_open WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 80 AND book_id NOT IN (55, 56)
            UNION ALL
            SELECT group_id, version_id, book_id, tok_cmp, tok_quran, cmp_text FROM texts_vault WHERE kind = 'full' AND len(tok_cmp) BETWEEN 10 AND 80 AND book_id NOT IN (55, 56)
        ),
        ranked AS (
            SELECT a.*, b.name AS book_name, b.year AS book_yr,
                   ROW_NUMBER() OVER (PARTITION BY a.group_id ORDER BY b.year ASC NULLS LAST, len(a.tok_cmp) DESC) AS rn
            FROM all_t a JOIN books b ON a.book_id = b.book_id
        )
        SELECT group_id, book_name, book_yr, tok_cmp, tok_quran, cmp_text FROM ranked WHERE rn = 1
        """
    ).fetchdf()
    su_nq = [[r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]] for r in su_rep.itertuples(index=False)]
    X_su = svd.transform(vec.transform([tokens_to_root_doc(t, model) for t in su_nq])).astype(np.float32)
    X_su /= np.maximum(np.linalg.norm(X_su, axis=1, keepdims=True), 1e-8)
    X_su = mlp.encode(X_su)
    su_roots = [set(skeleton(ar_stem(w)[1]) for w in t if word_surprisal(w, model) >= 4.5) for t in su_nq]

    hi_hits = []
    by_bk = {}
    for bk in ("kafi", "tahdhib", "dacaim", "amali_ahmad", "sharh_akhbar", "mudawwana_kubra_clean"):
        sub = ext_hold[(ext_hold["book_key"] == bk) & (ext_hold["n_non_quran"].between(12, 80))].reset_index(drop=True)
        if len(sub) == 0: continue
        e_nq = [list(r.non_quran_tokens) for r in sub.itertuples(index=False)]
        Xe = svd.transform(vec.transform([tokens_to_root_doc(t, model) for t in e_nq])).astype(np.float32)
        Xe /= np.maximum(np.linalg.norm(Xe, axis=1, keepdims=True), 1e-8)
        Xe = mlp.encode(Xe)
        cnt = 0
        seen_g = set()
        for st in range(0, len(sub), 512):
            en = min(len(sub), st + 512)
            S = Xe[st:en] @ X_su.T
            bj = np.argmax(S, axis=1)
            bc = S[np.arange(en - st), bj]
            for li in range(en - st):
                if bc[li] < 0.75: continue
                ir = st + li
                js = int(bj[li])
                sc = score_pair(e_nq[ir], su_nq[js], model)
                if not (sc["exact_tract"] <= 2 and sc["rare_bg_bits"] < 15.0 and sc["dice"] < 0.35):
                    continue
                sh = sorted({skeleton(ar_stem(w)[1]) for w in e_nq[ir] if word_surprisal(w, model) >= 4.5} & su_roots[js])
                if len(sh) >= 4:
                    gid = int(su_rep.iloc[js].group_id)
                    if gid not in seen_g:
                        seen_g.add(gid)
                        cnt += 1
                        hi_hits.append({
                            "ext_book": bk, "ext_idx": int(sub.iloc[ir].report_idx), "sunni_gid": gid,
                            "sunni_book": str(su_rep.iloc[js].book_name)[:35], "cos": round(float(bc[li]), 4),
                            "roots": " ".join(sh[:7]), "dice": round(sc["dice"], 3), "tr": int(sc["exact_tract"]),
                            "ext_matn": str(sub.iloc[ir].matn_text)[:130], "sunni_matn": str(su_rep.iloc[js].cmp_text)[:130],
                        })
        by_bk[bk] = cnt
    print(f"  8B LOCKED 50% Holdouts High-Specificity Zero-Bigram Paraphrase Crossings: total={len(hi_hits)} | by_book={by_bk}")

    pass_8a = (r10_mlp > r10_svd) and (r10_mlp >= 0.15) and (auc_v >= 0.84)
    pass_8b = len(hi_hits) >= 50
    verdict = "SURVIVED" if (pass_8a and pass_8b) else "FALSIFIED"
    print(f"  >>> CLAIM 8 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_8a": bool(pass_8a), "pass_8b": bool(pass_8b),
        "vault_auc": round(auc_v, 4), "vault_r10_svd": round(r10_svd, 4), "vault_r10_mlp": round(r10_mlp, 4),
        "locked_hi_para_total": int(len(hi_hits)), "locked_hi_para_by_book": by_bk,
        "sample_locked_hits": sorted(hi_hits, key=lambda x: -x["cos"])[:8],
    }


def verify_claim9_sulaym_and_reverse(con, model: dict, ext_hold: pd.DataFrame) -> dict:
    print("\n================ CLAIM 9: Kitab Sulaym Strata & Reverse-Smuggling Corridor (LOCKED 50% HOLDOUTS!) ================")
    # 9A: Locked 50% Kitab Sulaym Q5 vs Q3!
    sul_h = ext_hold[ext_hold["book_key"] == "sulaym"].sort_values("report_idx").reset_index(drop=True)
    im_h = ext_hold[ext_hold["book_key"].isin(["kafi", "faqih", "khisal", "amali_saduq", "basair"])].reset_index(drop=True)

    # Match locked sulaym against locked Imami + Sunni (open+vault representative texts)
    m_sul_im = match_two_books_open(sul_h, im_h, model, min_bits=28.0, min_tract=4)
    im_matched_idx = set(m_sul_im["idx_a"].astype(int).tolist()) if len(m_sul_im) else set()

    # Fast Sunni index over open+vault texts (sample 1 per group_id for clean matching)
    su_df = con.execute(
        """
        WITH all_t AS (
            SELECT group_id, version_id, book_id, tok_cmp, tok_quran FROM texts_open WHERE kind = 'full' AND len(tok_cmp) BETWEEN 8 AND 140 AND book_id NOT IN (55, 56)
            UNION ALL
            SELECT group_id, version_id, book_id, tok_cmp, tok_quran FROM texts_vault WHERE kind = 'full' AND len(tok_cmp) BETWEEN 8 AND 140 AND book_id NOT IN (55, 56)
        ),
        ranked AS (
            SELECT a.*, ROW_NUMBER() OVER (PARTITION BY a.group_id ORDER BY len(a.tok_cmp) DESC) AS rn FROM all_t a
        )
        SELECT group_id, version_id, book_id, tok_cmp, tok_quran FROM ranked WHERE rn = 1
        """
    ).fetchdf()
    su_ext = pd.DataFrame([
        {
            "book_key": "sunni", "report_idx": int(r.group_id), "section_id": str(r.group_id),
            "isnad_text": "", "matn_text": "",
            "non_quran_tokens": [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]],
        }
        for r in su_df.itertuples(index=False)
    ])
    m_sul_su = match_two_books_open(sul_h, su_ext, model, min_bits=30.0, min_tract=4)
    su_matched_idx = set(m_sul_su["idx_a"].astype(int).tolist()) if len(m_sul_su) else set()

    max_idx = int(sul_h["report_idx"].max())
    sul_h["q"] = [min(4, int((int(i) / max(1, max_idx)) * 5)) for i in sul_h["report_idx"]]
    sul_h["hit"] = [(int(i) in im_matched_idx or int(i) in su_matched_idx) for i in sul_h["report_idx"]]
    q3 = sul_h[sul_h["q"] == 2]
    q5 = sul_h[sul_h["q"] == 4]
    r_q3 = float(q3["hit"].mean()) if len(q3) else 0.0
    r_q5 = float(q5["hit"].mean()) if len(q5) else 0.0
    _, p_q = fisher_exact([[int(q5["hit"].sum()), int((~q5["hit"]).sum())], [int(q3["hit"].sum()), int((~q3["hit"]).sum())]], alternative="greater")
    ratio_q = r_q5 / max(r_q3, 1e-6)
    print(f"  9A LOCKED Kitab Sulaym (n={len(sul_h)}): Q3 (40-60%, n={len(q3)}) = {100*r_q3:.1f}% ({int(q3['hit'].sum())}) vs Q5 (80-100%, n={len(q5)}) = {100*r_q5:.1f}% ({int(q5['hit'].sum())}) | ratio={ratio_q:.2f}x, Fisher p={p_q:.4g}")

    # 9B: Locked unseen Imami (kafi + mahasin + khisal + amali_saduq) -> Late Sunni (>285 AH, zero early Sunni <=285!)
    im_rev_src = ext_hold[ext_hold["book_key"].isin(["kafi", "mahasin", "khisal", "amali_saduq"])].reset_index(drop=True)
    m_rev_all = match_two_books_open(im_rev_src, su_ext, model, min_bits=35.0, min_tract=4)
    matched_gids = sorted(set(m_rev_all["idx_b"].astype(int).tolist())) if len(m_rev_all) else []
    con.register("mg_p2", pd.DataFrame({"group_id": matched_gids}))
    rev_g_df = con.execute(
        """
        WITH all_t AS (
            SELECT group_id, book_id FROM texts_open WHERE book_id NOT IN (55, 56)
            UNION ALL
            SELECT group_id, book_id FROM texts_vault WHERE book_id NOT IN (55, 56)
        )
        SELECT a.group_id, MIN(b.year) AS min_yr
        FROM all_t a JOIN books b ON a.book_id = b.book_id
        WHERE a.group_id IN (SELECT group_id FROM mg_p2) AND b.year IS NOT NULL
        GROUP BY a.group_id
        HAVING MIN(b.year) > 285
        """
    ).fetchdf()
    rev_gids = sorted(rev_g_df["group_id"].astype(int).tolist())
    con.register("rg_p2", pd.DataFrame({"group_id": rev_gids}))

    # Test enrichment of the 4 pre-registered Buyid-Fatimid late Sunni books (267 Hilya, 195 Shu'ab, 48 Musnad al-Shihab, 305 Tadwin Qazwin)
    target_4 = (267, 195, 48, 305)
    rev_in_4 = con.execute(
        f"""
        WITH all_t AS (
            SELECT group_id, book_id FROM texts_open UNION ALL SELECT group_id, book_id FROM texts_vault
        )
        SELECT COUNT(DISTINCT group_id) FROM all_t
        WHERE group_id IN (SELECT group_id FROM rg_p2) AND book_id IN {target_4}
        """
    ).fetchone()[0]
    ctrl_stats = con.execute(
        f"""
        WITH all_t AS (
            SELECT group_id, book_id FROM texts_open WHERE book_id NOT IN (55, 56)
            UNION ALL
            SELECT group_id, book_id FROM texts_vault WHERE book_id NOT IN (55, 56)
        ),
        late_only AS (
            SELECT a.group_id
            FROM all_t a JOIN books b ON a.book_id = b.book_id
            WHERE b.year IS NOT NULL
            GROUP BY a.group_id HAVING MIN(b.year) > 285
        )
        SELECT COUNT(DISTINCT l.group_id) AS n_ctrl,
               COUNT(DISTINCT CASE WHEN a.book_id IN {target_4} THEN l.group_id END) AS n_in4
        FROM late_only l JOIN all_t a ON l.group_id = a.group_id
        WHERE l.group_id NOT IN (SELECT group_id FROM rg_p2)
        """
    ).fetchone()
    n_rev = max(1, len(rev_gids))
    n_ctrl, c_in4 = int(ctrl_stats[0]), int(ctrl_stats[1])
    p_rev4 = rev_in_4 / n_rev
    p_ctrl4 = c_in4 / max(1, n_ctrl)
    lift4 = p_rev4 / max(p_ctrl4, 1e-6)
    exp4 = p_ctrl4 * n_rev
    z4 = (rev_in_4 - exp4) / math.sqrt(max(exp4 * (1.0 - p_ctrl4), 0.5))
    print(f"  9B LOCKED Reverse-Smuggling Corridor (n_rev_themes={n_rev}, ctrl={n_ctrl:,}):")
    print(f"     Pre-registered 4 Buyid-Fatimid Books (Hilya, Shu'ab, Shihab, Qazwin): {rev_in_4}/{n_rev} ({100*p_rev4:.1f}%) vs ctrl {100*p_ctrl4:.1f}% | lift={lift4:.2f}x, Z={z4:+.2f}")

    pass_9a = (ratio_q >= 2.0) and (p_q < 0.05)
    pass_9b = (lift4 >= 2.0) and (z4 >= 2.5)
    verdict = "SURVIVED" if (pass_9a and pass_9b) else ("PARTIAL" if (pass_9a or pass_9b) else "FALSIFIED")
    print(f"  >>> CLAIM 9 VERDICT: {verdict}")
    return {
        "verdict": verdict, "pass_9a": bool(pass_9a), "pass_9b": bool(pass_9b),
        "sulaym_q3_pct": round(100 * r_q3, 2), "sulaym_q5_pct": round(100 * r_q5, 2),
        "sulaym_ratio": round(ratio_q, 2), "sulaym_fisher_p": float(p_q),
        "rev_n_themes": int(n_rev), "rev_in4": int(rev_in_4), "rev_p4": round(100 * p_rev4, 2),
        "ctrl_p4": round(100 * p_ctrl4, 2), "rev_lift4": round(lift4, 2), "rev_z4": round(z4, 2),
    }


def main() -> None:
    assert_vault_unlocked()
    assert_ext_holdout_unlocked()
    t0 = time.time()
    con = get_con(4, include_vault=True)
    model = build_or_load_surprisal_model()

    # Load frozen open-split CTMC rates & stem DF
    p1 = json.loads((CACHE_DIR / "p2_1_ctmc_phylo_open.json").read_text(encoding="utf-8"))
    rates = np.array(p1["learned_rates"], dtype=np.float64)
    floor = float(p1["extra_floor"])
    rdf = con.execute("SELECT id AS rawi_id, death_year FROM rawis WHERE death_year IS NOT NULL").fetchdf()
    rawi_death = {int(r.rawi_id): float(r.death_year) for r in rdf.itertuples(index=False)}
    stem_df = Counter()
    for w, c in model["word_df"].items():
        if model["word_bits"].get(w, 0.0) >= 2.5:
            st = ar_stem(w)[1]
            if len(st) >= 2: stem_df[st] += c

    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_all = pd.concat([ext1, ext2], ignore_index=True)
    ext_hold = ext_all[ext_all["is_holdout"]].copy()
    print(f"Loaded STRICTLY LOCKED holdout splits: {len(ext_hold):,} unseen external reports!")

    res = {
        "claim5_ctmc_hgt": verify_claim5_ctmc_hgt(con, model, rawi_death, rates, floor, dict(stem_df), model["n_themes"]),
        "claim6_soft_neptune": verify_claim6_soft_neptune(con, model, rates, floor, dict(stem_df), model["n_themes"]),
        "claim7_shii_freeze_asr": verify_claim7_shii_freeze_and_asr(model, ext_hold, ext_all),
        "claim8_paraphrase_smuggling": verify_claim8_paraphrase_smuggling(con, model, ext_hold),
        "claim9_sulaym_reverse": verify_claim9_sulaym_and_reverse(con, model, ext_hold),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    out_p = CACHE_DIR / "vault_results_p2.json"
    out_p.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n=== ALL PHASE 2 VERIFICATIONS COMPLETE in {res['elapsed_sec']}s -> {out_p} ===")
    for k, v in res.items():
        if isinstance(v, dict) and "verdict" in v:
            print(f"  {k:30s}: {v['verdict']}")


if __name__ == "__main__":
    main()
