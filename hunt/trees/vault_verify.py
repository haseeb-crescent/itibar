"""Pre-Registered Locked-Vault Verification for hunt/trees/ (RUN ONCE ONLY!).

Requires TREES_ALLOW_VAULT=1 and MUST ONLY be run after committing hunt/trees/VAULT_LOG.md.
Strictly evaluates Claims 1, 2, and 3 out-of-sample on the locked 20% Vault
(4,078 themes where zlib.crc32(str(group_id).encode()) % 5 == 0), using IDF tables and
supervised models fitted EXCLUSIVELY on the 80% open split (zero vault fitting!).

Saves full raw JSON output to hunt/trees/local/vault_results.json.
"""
from __future__ import annotations

import glob
import json
import math
import pathlib
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from hunt.trees.lib.data import (
    LOCAL_DIR,
    OPEN_HUNT_LOCAL,
    WHOLE_AUTHORS,
    assert_vault_unlocked,
    get_con,
    theme_cluster_bootstrap,
    theme_equal_bootstrap,
)
from hunt.trees.lib.prep_open import build_open_cache
from hunt.trees.probes.probe_t1_blind_trees import (
    strip_clitics,
    pairwise_dists,
    neighbor_joining,
    nj_patristic_matrix,
    chain_lca_info,
    chain_tree_splits_and_hops,
    resolve_quartet_from_dist,
    extract_city,
)
from hunt.trees.probes.probe_t5_zero_circularity import boot_auc
from hunt.trees.probes.probe_t6a_papyri_blind import norm_ar, build_single_vec, vec_dist, containment


def main() -> None:
    assert_vault_unlocked()
    t0 = time.time()
    print("=" * 98)
    print("PRE-REGISTERED LOCKED-VAULT VERIFICATION (4,078 LOCKED THEMES — RUN ONCE)")
    print("=" * 98)

    # 1. Load open cache (for open-only IDF & open-only model training!) and build vault cache
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    vault_df = build_open_cache(force=False, include_vault=True)
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_city = {int(r.rawi_id): extract_city(str(r.iqama), str(r.death_place)) for r in rawis.itertuples(index=False)}

    # Compute IDF STRICTLY on the 80% OPEN split (zero leakage from vault!)
    open_idf_src = open_df[(open_df["attrib_basis"] == "single") & (open_df["kind"] == "full") & (open_df["copy_of"] < 0) & (open_df["n_words"] >= 5)]
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_odocs = len(open_idf_src)
    for toks in open_idf_src["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_odocs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_odocs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_odocs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    results = {}

    # =========================================================================
    # CLAIM 1: FULL BLIND NJ TREES, CROSS-CITY KILL-TEST & UNSEEN PAPYRI/BOOKLETS
    # =========================================================================
    print("\n--- CLAIM 1: BLIND NJ TREES, CROSS-CITY KILL-TEST & EXTERNAL PAPYRI/BOOKLETS (VAULT) ---")
    v_work = vault_df[
        (vault_df["attrib_basis"] == "single")
        & (vault_df["kind"] == "full")
        & (vault_df["copy_of"] < 0)
        & (vault_df["book_year"] > 0)
        & (vault_df["n_words"] >= 8)
        & (vault_df["chain_len"] >= 3)
        & (vault_df["companion_id"] > 0)
    ].copy()
    v_work["eff_comp"] = np.where(v_work["compiler_rawi"] > 0, v_work["compiler_rawi"], -v_work["book_id"])
    v_dedup = v_work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"])

    rng = np.random.default_rng(12345)
    tree_rows = []
    q_rows = []

    for (gid, comp_id), grp in v_dedup.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        if len(grp) > 50: grp = grp.iloc[:50]
        n = len(grp)
        toks = [list(x) for x in grp["tok_cmp"]]
        chains = [[int(y) for y in x] for x in grp["chain_rawis"]]
        comp_rawis = grp["eff_comp"].astype(int).tolist()
        cities = []
        for ch in chains:
            ct = "Other"
            for r in ch[:-1]:
                c_r = rawi_city.get(r, "Other")
                if c_r != "Other":
                    ct = c_r; break
            cities.append(ct)

        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        c_splits, _, H_chain = chain_tree_splits_and_hops(chains, rawi_dy)
        c_sets = [set(ch[:-1]) for ch in chains]

        # Strict node-disjoint quartets (especially Cross-City Kill-Test!)
        cand_pairs = []
        for i in range(n):
            for j in range(i + 1, n):
                if comp_rawis[i] in c_sets[j] or comp_rawis[j] in c_sets[i]: continue
                lca, _, _, lca_dy, below_top = chain_lca_info(chains[i], chains[j], rawi_dy)
                if below_top and lca > 0 and lca != comp_id:
                    cand_pairs.append((i, j, lca, lca_dy))
        if len(cand_pairs) > 25:
            cand_pairs = [cand_pairs[x] for x in rng.choice(len(cand_pairs), size=25, replace=False)]
        q_found = 0
        for (i, j, lca, lca_dy) in cand_pairs:
            if q_found >= 15: break
            u_ij = c_sets[i] | c_sets[j]
            outs = [k for k in range(n) if k != i and k != j and not (c_sets[k] & u_ij)
                    and comp_rawis[k] not in u_ij and comp_rawis[i] not in c_sets[k] and comp_rawis[j] not in c_sets[k]]
            if len(outs) < 2: continue
            out_pairs = [(outs[a], outs[b]) for a in range(len(outs)) for b in range(a + 1, len(outs))
                         if not (c_sets[outs[a]] & c_sets[outs[b]]) and comp_rawis[outs[a]] not in c_sets[outs[b]] and comp_rawis[outs[b]] not in c_sets[outs[a]]]
            if not out_pairs: continue
            for (k, l) in [out_pairs[x] for x in rng.choice(len(out_pairs), size=min(2, len(out_pairs)), replace=False)]:
                w3, m3, _ = resolve_quartet_from_dist(D3, i, j, k, l)
                ci, cj, ck, cl = cities[i], cities[j], cities[k], cities[l]
                cc_kill = int(ci != "Other" and cj != "Other" and ci != cj and (ci in (ck, cl) or cj in (ck, cl)))
                q_rows.append((int(gid), int(lca_dy), int(w3 == 0), float(m3), cc_kill))
                q_found += 1

        # Full Blind NJ Tree (n >= 5 & >=1 chain split)
        if n >= 5 and len(c_splits) >= 1:
            nj_edges, nj_splits = neighbor_joining(D3)
            nj_set = set(nj_splits)
            sr = len(c_splits & nj_set) / len(c_splits)
            null_hits = []
            for _ in range(5):
                perm = rng.permutation(n)
                inv_p = {int(old): int(new) for old, new in enumerate(perm)}
                p_nj = set()
                for sp in nj_splits:
                    mp = frozenset(inv_p[x] for x in sp)
                    p_nj.add(mp if 0 in mp else (frozenset(range(n)) - mp))
                null_hits.append(len(c_splits & p_nj) / len(c_splits))
            P_nj = nj_patristic_matrix(n, nj_edges)
            iu = np.triu_indices(n, k=1)
            v_nj, v_ch = P_nj[iu], H_chain[iu]
            rho = float(np.corrcoef(pd.Series(v_nj).rank().values, pd.Series(v_ch).rank().values)[0, 1]) if (np.std(v_nj) > 1e-12 and np.std(v_ch) > 1e-12) else float("nan")
            tree_rows.append((int(gid), n, len(c_splits), sr, float(np.mean(null_hits)), rho))

    vtdf = pd.DataFrame(tree_rows, columns=["group_id", "n", "n_splits", "split_recall", "null_sr", "mantel_rho"])
    vqdf = pd.DataFrame(q_rows, columns=["group_id", "lca_dy", "ok_m3", "m3", "cc_kill"])

    p_sr, _, l_sr, h_sr, nt_sr = theme_equal_bootstrap(vtdf["group_id"].values, vtdf["split_recall"].values)
    p_nsr, _, _, _, _ = theme_equal_bootstrap(vtdf["group_id"].values, vtdf["null_sr"].values)
    vm = vtdf.dropna(subset=["mantel_rho"])
    p_mr, _, l_mr, h_mr, _ = theme_equal_bootstrap(vm["group_id"].values, vm["mantel_rho"].values)
    cc = vqdf[vqdf["cc_kill"] == 1]
    p_cc, _, l_cc, h_cc, nt_cc = theme_cluster_bootstrap(cc["group_id"].values, cc["ok_m3"].values)
    p_allq, _, l_allq, h_allq, nt_aq = theme_cluster_bootstrap(vqdf["group_id"].values, vqdf["ok_m3"].values)
    print(f"  Full Blind NJ trees (Vault: {len(vtdf):,} trees, {nt_sr:,} themes):")
    print(f"    Exact Bipartition Recall (1-RF): {p_sr*100:5.2f}% [{l_sr*100:5.2f}-{h_sr*100:5.2f}%] vs null {p_nsr*100:5.2f}% ({p_sr/max(p_nsr,1e-6):.2f}x lift)")
    print(f"    Mantel patristic-vs-hop rho    : {p_mr:+.4f} [{l_mr:+.4f},{h_mr:+.4f}]")
    print(f"  Cross-City Geographic Kill-Test  : {p_cc*100:5.2f}% [{l_cc*100:5.2f}-{h_cc*100:5.2f}%] (n={len(cc):,}, {nt_cc:,} th) | All Q={p_allq*100:5.2f}% (n={len(vqdf):,})")

    # External Papyri & Booklets strictly on VAULT themes (100% teacher-blind lookup!)
    v_pap_w = vault_df[(vault_df["attrib_basis"] == "single") & (vault_df["kind"].isin(["full", "partial"])) & (vault_df["copy_of"] < 0) & (vault_df["book_year"] > 0) & (vault_df["n_words"] >= 5) & (vault_df["chain_len"] >= 2)].copy()
    v_pap_w["eff_comp"] = np.where(v_pap_w["compiler_rawi"] > 0, v_pap_w["compiler_rawi"], -v_pap_w["book_id"])
    v_pap_w["is_full"] = (v_pap_w["kind"] == "full").astype(int)
    v_pap_d = v_pap_w.sort_values(["group_id", "is_full", "book_year", "version_id"], ascending=[True, False, True, True]).drop_duplicates(subset=["group_id", "eff_comp", "sanad_id"])
    v_by_gid = {int(gid): grp for gid, grp in v_pap_d.groupby("group_id", sort=False)}

    # Build teacher-blind inverted index across ALL themes (open + vault) so matching doesn't force open texts onto vault themes!
    # Wait: match strictly across ALL 20,745 themes (open + vault combined) teacher-blindly, then keep ONLY reports whose true best theme is in the VAULT!
    all_tw: dict[int, set[str]] = defaultdict(set)
    for src_d in (open_idf_src, v_pap_w):
        for gid, toks in zip(src_d["group_id"].astype(int), src_d["tok_cmp"]):
            all_tw[gid].update(toks)
    inv_all: dict[str, list[int]] = defaultdict(list)
    for gid, ws in all_tw.items():
        for w in ws:
            if 1 <= df_uni.get(w, 0) <= 3500:
                inv_all[w].append(gid)
    open_by_gid = {int(gid): grp for gid, grp in open_idf_src.groupby("group_id", sort=False)}
    vault_gids_set = set(v_by_gid.keys())

    sheets_dir = OPEN_HUNT_LOCAL / "papyri" / "labels" / "lost_teachers" / "sheets"
    vpap_rows = []
    for sf in sorted(glob.glob(str(sheets_dir / "*.yaml"))):
        doc = yaml.safe_load(open(sf))
        sid_name = str(doc.get("id", pathlib.Path(sf).stem))
        is_pap = int("papyrus" in str(doc.get("kind", "")).lower())
        tid = int(doc["teacher"]) if doc.get("teacher") else -1
        road = [int(x) for x in (doc.get("road") or []) if str(x).isdigit()]
        r0 = road[0] if road else -1
        if tid <= 0: continue
        for rep in doc.get("reports", []):
            toks = norm_ar(rep.get("text", ""))
            if len(toks) < 6: continue
            scores = Counter()
            for w in set(toks):
                if w in inv_all:
                    wt = idf_uni.get(w, 8.0)
                    for gid in inv_all[w]: scores[gid] += wt
            if not scores: continue
            best_gid, best_c = -1, -1.0
            for gid, _ in scores.most_common(12):
                grp = v_by_gid.get(gid) if gid in vault_gids_set else open_by_gid.get(gid)
                if grp is None: continue
                mx = max((containment(toks, list(t)) for t in grp["tok_cmp"].iloc[:40]), default=0.0)
                if mx > best_c:
                    best_c, best_gid = mx, gid
            if best_gid not in vault_gids_set or best_c < 0.50:
                continue
            grp = v_by_gid[best_gid]
            road_set = set(road)
            seen_c = set()
            clean_rows = []
            for r in grp.itertuples(index=False):
                if int(r.compiler_rawi) in road_set: continue
                ec = int(r.eff_comp)
                if ec not in seen_c:
                    seen_c.add(ec); clean_rows.append(r)
            if len(clean_rows) < 3: continue
            has_t = [i for i, r in enumerate(clean_rows) if tid in set(int(x) for x in r.chain_rawis)]
            no_t = [i for i, r in enumerate(clean_rows) if tid not in set(int(x) for x in r.chain_rawis)]
            if not has_t or not no_t: continue
            vp, np_ = build_single_vec(toks, idf_uni, idf_bi, idf_st)
            dists = [vec_dist(vp, np_, *build_single_vec(list(r.tok_cmp), idf_uni, idf_bi, idf_st)) for r in clean_rows]
            top1 = int(int(np.argmin(dists)) in has_t)
            ch = len(has_t) / len(clean_rows)
            mw = sum((1.0 if dists[it] < dists[io] - 1e-12 else (0.5 if abs(dists[it] - dists[io]) <= 1e-12 else 0.0)) for it in has_t for io in no_t) / (len(has_t) * len(no_t))
            # Student sub-clade
            has_s = [i for i in has_t if r0 > 0 and r0 in set(int(x) for x in clean_rows[i].chain_rawis)]
            no_s = [i for i in has_t if r0 > 0 and r0 not in set(int(x) for x in clean_rows[i].chain_rawis)]
            s_auc = sum((1.0 if dists[a] < dists[b] - 1e-12 else (0.5 if abs(dists[a] - dists[b]) <= 1e-12 else 0.0)) for a in has_s for b in no_s) / (len(has_s) * len(no_s)) if (has_s and no_s) else float("nan")
            vpap_rows.append((sid_name, is_pap, best_gid, top1, ch, mw, s_auc))

    vpdf = pd.DataFrame(vpap_rows, columns=["sheet", "is_papyrus", "group_id", "top1", "chance", "teacher_auc", "student_auc"])
    p_t1, _, l_t1, h_t1, nt_p = theme_cluster_bootstrap(vpdf["group_id"].values, vpdf["top1"].values)
    ch_p = float(vpdf["chance"].mean())
    p_tauc, _, l_tauc, h_tauc, _ = theme_cluster_bootstrap(vpdf["group_id"].values, vpdf["teacher_auc"].values)
    vs = vpdf.dropna(subset=["student_auc"])
    p_sauc, _, l_sauc, h_sauc, nt_s = theme_cluster_bootstrap(vs["group_id"].values, vs["student_auc"].values) if len(vs) >= 3 else (float("nan"), 0, 0, 0, 0)
    vp_real = vpdf[vpdf["is_papyrus"] == 1]
    print(f"  External Papyri & Booklets on Vault themes (n={len(vpdf)} reports, {nt_p} themes; real papyri n={len(vp_real)}):")
    print(f"    Top-1 Teacher Hit : {p_t1*100:5.1f}% [{l_t1*100:4.1f}-{h_t1*100:4.1f}%] vs chance {ch_p*100:4.1f}% ({p_t1/max(ch_p,1e-6):.2f}x lift)")
    print(f"    Teacher Pair AUC  : {p_tauc*100:5.1f}% [{l_tauc*100:4.1f}-{h_tauc*100:4.1f}%] (chance 50%)")
    print(f"    Student Sub-Clade : {p_sauc*100:5.1f}% [{l_sauc*100:4.1f}-{h_sauc*100:4.1f}%] (n={len(vs)}, {nt_s} th)")
    if len(vp_real) > 0:
        print(f"    Real Physical Papyri in Vault (n={len(vp_real)}): Top-1={vp_real['top1'].mean()*100:.1f}% (chance {vp_real['chance'].mean()*100:.1f}%), TeacherAUC={vp_real['teacher_auc'].mean()*100:.1f}%")

    c1_pass = (p_sr >= 0.38) and (p_sr / max(p_nsr, 1e-6) >= 3.5) and (p_cc >= 0.60) and (l_cc > 0.55) and (p_tauc > 0.60) and (p_t1 / max(ch_p, 1e-6) >= 1.8)
    print(f"  ==> CLAIM 1 VERDICT: {'SURVIVED' if c1_pass else 'FAILED'}")
    results["claim1"] = {
        "pass": bool(c1_pass), "n_trees": len(vtdf), "n_themes_trees": nt_sr,
        "split_recall": [p_sr, l_sr, h_sr], "null_split_recall": p_nsr, "lift": p_sr / max(p_nsr, 1e-6),
        "mantel_rho": [p_mr, l_mr, h_mr], "cross_city_q": [p_cc, l_cc, h_cc, len(cc), nt_cc],
        "ext_n": len(vpdf), "ext_top1": [p_t1, l_t1, h_t1], "ext_chance": ch_p,
        "ext_teacher_auc": [p_tauc, l_tauc, h_tauc], "ext_student_auc": [p_sauc, l_sauc, h_sauc, len(vs)],
        "real_pap_vault_n": len(vp_real), "real_pap_vault_top1": float(vp_real["top1"].mean()) if len(vp_real) else None,
    }

    # =========================================================================
    # CLAIM 2: PRE-COMMON-LINK ANCESTRAL RETENTION (NOISE-IMMUNE DIVING TEST!)
    # =========================================================================
    print("\n--- CLAIM 2: PRE-COMMON-LINK ANCESTRAL RETENTION ON LOCKED VAULT ---")
    v_div = vault_df[(vault_df["attrib_basis"] == "single") & (vault_df["kind"] == "full") & (vault_df["copy_of"] < 0) & (vault_df["book_year"] > 0) & (vault_df["n_words"] >= 10) & (vault_df["chain_len"] >= 3) & (vault_df["companion_id"] > 0)].copy()
    v_div["eff_comp"] = np.where(v_div["compiler_rawi"] > 0, v_div["compiler_rawi"], -v_div["book_id"])
    v_div = v_div.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])

    def early_city(ch):
        for r in reversed(ch[:-1]):
            ct = rawi_city.get(int(r), "Other")
            if ct != "Other": return ct
        return "Other"

    def wset(toks, thr=2.5):
        return {w for w in toks if idf_uni.get(w, 8.0) >= thr}

    d_rows, d2_rows = [], []
    rng2 = np.random.default_rng(98765)
    for gid, tgrp in v_div.groupby("group_id", sort=False):
        td = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if td["companion_id"].nunique() < 2: continue
        by_comp = {int(c): g.iloc[:45] for c, g in td.groupby("companion_id", sort=False)}
        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4: continue
            c_rows = list(cgrp.itertuples(index=False))
            chains = [[int(y) for y in r.chain_rawis] for r in c_rows]
            c_sets = [set(ch[:-1]) for ch in chains]
            c_books, c_comps = {r.book_id for r in c_rows}, {r.eff_comp for r in c_rows}
            outs_by_c = defaultdict(list)
            for oc, ogrp in by_comp.items():
                if oc == comp_id: continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        outs_by_c[oc].append(r)
            if not outs_by_c: continue

            cl_s = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                for pos in range(1, len(ch) - 1):
                    cl_s[ch[pos]][ch[pos - 1]].append(idx)
            cands = [(r, rawi_dy.get(r, -1), sm) for r, sm in cl_s.items() if len(sm) >= 3 and 70 <= rawi_dy.get(r, -1) <= 240]
            if not cands: continue
            cands.sort(key=lambda x: (-len(x[2]), -x[1]))
            cl_rawi, cl_dy, smap = cands[0]
            cl_reps = [idxs[0] for _, idxs in list(smap.items())[:6]]
            s1, s2, s3 = cl_reps[0], cl_reps[1], cl_reps[2]

            cl_desc, cl_anc = {cl_rawi}, set()
            for ix in cl_reps:
                ch = chains[ix]
                if cl_rawi in ch:
                    p = ch.index(cl_rawi)
                    cl_desc.update(ch[: p + 1])
                    cl_anc.update(ch[p + 1 : -1])
            bypasses = [i for i in range(len(c_rows)) if cl_rawi not in c_sets[i] and not (c_sets[i] & cl_desc)
                        and c_rows[i].eff_comp not in {c_rows[x].eff_comp for x in cl_reps}]
            if not bypasses: continue

            ocs = list(outs_by_c.keys())
            o1 = outs_by_c[ocs[0]][0]
            o2 = next((r for r in outs_by_c[ocs[1]] if r.book_id != o1.book_id and r.eff_comp != o1.eff_comp), None) if len(ocs) >= 2 else None
            o1_city, o1_by = early_city(o1.chain_rawis), int(o1.book_year)

            ws1, ws2, ws3, wo1 = wset(c_rows[s1].tok_cmp), wset(c_rows[s2].tok_cmp), wset(c_rows[s3].tok_cmp), wset(o1.tok_cmp)
            targ1 = wo1 - (ws1 | ws2)
            if not targ1: continue
            hs3 = len(ws3 & targ1)
            rs3 = hs3 / max(len(ws3), 1)
            ls3 = len(c_rows[s3].tok_cmp)
            targ12 = (wo1 & wset(o2.tok_cmp)) - (ws1 | ws2) if o2 is not None else set()
            hs3_12 = len(ws3 & targ12) if targ12 else 0
            rs3_12 = hs3_12 / max(len(ws3), 1) if targ12 else 0.0

            for b_idx in bypasses[:4]:
                br = c_rows[b_idx]
                sh = int(bool(c_sets[b_idx] & cl_anc))
                lone = int(sum(1 for ob in bypasses if ob != b_idx and bool(c_sets[b_idx] & c_sets[ob])) == 0)
                wd = wset(br.tok_cmp)
                hd = len(wd & targ1)
                rd = hd / max(len(wd), 1)
                ld = len(br.tok_cmp)
                lrat = min(ld, ls3) / max(ld, ls3)
                d_city = early_city(br.chain_rawis)
                diff_c = int(d_city != "Other" and o1_city != "Other" and d_city != o1_city)
                dice_do = 2.0 * len(set(br.tok_cmp) & set(o1.tok_cmp)) / max(len(set(br.tok_cmp)) + len(set(o1.tok_cmp)), 1)
                d_rows.append((int(gid), cl_dy, sh, lone, ld, ls3, lrat, int(br.book_year), o1_by, diff_c, dice_do, hd, hs3, rd, rs3))
                if targ12:
                    hd12 = len(wd & targ12)
                    rd12 = hd12 / max(len(wd), 1)
                    dice_do2 = 2.0 * len(set(br.tok_cmp) & set(o2.tok_cmp)) / max(len(set(br.tok_cmp)) + len(set(o2.tok_cmp)), 1)
                    d2_rows.append((int(gid), cl_dy, sh, lone, ld, ls3, lrat, max(dice_do, dice_do2), hd12, hs3_12, rd12, rs3_12))

    vdf1 = pd.DataFrame(d_rows, columns=["group_id", "cl_dy", "shallow", "is_lone", "len_d", "len_s3", "lrat", "d_by", "o_by", "diff_city", "dice_do", "hd", "hs3", "rd", "rs3"])
    vdf2 = pd.DataFrame(d2_rows, columns=["group_id", "cl_dy", "shallow", "is_lone", "len_d", "len_s3", "lrat", "max_dice", "hd12", "hs3_12", "rd12", "rs3_12"])

    def eval_div(sub, hc_d, hc_s, rc_d, rc_s):
        dr, _, lr, hr, nt = theme_cluster_bootstrap(sub["group_id"].values, (sub[rc_d] - sub[rc_s]).values)
        dec = sub[sub[hc_d] != sub[hc_s]]
        pw, _, lw, hw, _ = theme_cluster_bootstrap(dec["group_id"].values, (dec[hc_d] > dec[hc_s]).values)
        return dr, lr, hr, pw, lw, hw, len(sub), nt

    c2_all = eval_div(vdf1, "hd", "hs3", "rd", "rs3")
    nuc = vdf1[(vdf1["len_d"] <= vdf1["len_s3"]) & (vdf1["d_by"] < vdf1["o_by"]) & (vdf1["diff_city"] == 1) & (vdf1["dice_do"] < 0.45)]
    c2_nuc = eval_div(nuc, "hd", "hs3", "rd", "rs3")
    lone_s = vdf1[(vdf1["is_lone"] == 1) & (vdf1["len_d"] <= vdf1["len_s3"]) & (vdf1["dice_do"] < 0.50)]
    c2_lone = eval_div(lone_s, "hd", "hs3", "rd", "rs3")
    o2_ml = vdf2[(vdf2["lrat"] >= 0.85) & (vdf2["max_dice"] < 0.45)]
    c2_o2 = eval_div(o2_ml, "hd12", "hs3_12", "rd12", "rs3_12")

    for nm, r in [
        ("ALL Vault quintuples", c2_all),
        ("5-Way Nuclear Kill-Test", c2_nuc),
        ("Lone Single-Strand (ghaws, shorter+anti-copy)", c2_lone),
        ("2-Outgroup Consensus (matched len + maxDice<0.45)", c2_o2),
    ]:
        print(f"  {nm:50s} (n={r[6]:4,d}, {r[7]:3,d} th): RateDiff={r[0]*100:+5.2f} pts [{r[1]*100:+4.2f},{r[2]*100:+4.2f}] | D>S3={r[3]*100:5.1f}% [{r[4]*100:4.1f}-{r[5]*100:4.1f}%]")

    c2_pass = (
        (c2_all[3] >= 0.65 and c2_all[0] >= 0.020 and c2_all[1] > 0)
        and (c2_nuc[0] > 0.010 and c2_nuc[1] > 0 and c2_nuc[3] > 0.55)
        and (c2_lone[0] > 0.010 and c2_lone[1] > 0)
        and (c2_o2[3] > 0.60 and c2_o2[4] > 0.50)
    )
    print(f"  ==> CLAIM 2 VERDICT: {'SURVIVED' if c2_pass else 'FAILED'}")
    results["claim2"] = {"pass": bool(c2_pass), "all": c2_all, "nuclear": c2_nuc, "lone": c2_lone, "two_outgroup": c2_o2}

    # =========================================================================
    # CLAIM 3: SUPERCONDUCTING SAHIFA OUT-OF-SAMPLE + ZERO-CIRCULARITY AK & ILAL
    # =========================================================================
    print("\n--- CLAIM 3: SUPERCONDUCTING SAHIFA EDGES & ZERO-CIRCULARITY AK/ILAL (VAULT) ---")
    comp_ids = set(open_df[open_df["compiler_rawi"] > 0]["compiler_rawi"].astype(int).unique())
    def edge_k(dy):
        if dy <= 0: return 0.05
        if dy < 120: return 0.11
        if dy < 140: return 0.10
        if dy < 160: return 0.08
        if dy < 180: return 0.052
        if dy < 200: return 0.032
        if dy < 220: return 0.018
        if dy < 240: return 0.009
        return 0.001

    def extract_edge_obs(src_df):
        w = src_df[(src_df["attrib_basis"] == "single") & (src_df["kind"] == "full") & (src_df["copy_of"] < 0) & (src_df["book_year"] > 0) & (src_df["n_words"] >= 8) & (src_df["chain_len"] >= 3) & (src_df["companion_id"] > 0)].copy()
        w["eff_comp"] = np.where(w["compiler_rawi"] > 0, w["compiler_rawi"], -w["book_id"])
        dd = w.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(subset=["group_id", "companion_id", "eff_comp"]).drop_duplicates(subset=["group_id", "companion_id", "book_id"])
        obs = []
        zuhri_sc = []
        for (gid, cid), grp in dd.groupby(["group_id", "companion_id"], sort=False):
            if len(grp) < 4: continue
            if len(grp) > 45: grp = grp.iloc[:45]
            rg = list(grp.itertuples(index=False))
            toks = [list(r.tok_cmp) for r in rg]
            chs = [[int(y) for y in r.chain_rawis] for r in rg]
            cps = [int(r.eff_comp) for r in rg]
            _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
            ts = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chs):
                for pos in range(1, len(ch) - 1):
                    tid = ch[pos]
                    if 70 <= rawi_dy.get(tid, -1) <= 195:
                        ts[tid][ch[pos - 1]].append(idx)
            for tid, smap in ts.items():
                if len(smap) < 3: continue
                si = [(sid, idxs[0]) for sid, idxs in smap.items()]
                d_mat, vp = [], []
                for a in range(len(si)):
                    sa, ia = si[a]; pa = chs[ia].index(tid); ba = set(chs[ia][:pa])
                    for b in range(a + 1, len(si)):
                        sb, ib = si[b]; pb = chs[ib].index(tid); bb = set(chs[ib][:pb])
                        if ba & bb or cps[ia] in bb or cps[ib] in ba: continue
                        dab = float(D3[ia, ib])
                        d_mat.append(dab); vp.append((sa, ia, pa, sb, ib, pb, dab))
                if len(d_mat) < 3: continue
                mu, sd = float(np.mean(d_mat)), float(np.std(d_mat))
                if sd < 1e-4: continue
                per_s, smeta = defaultdict(list), {}
                for sa, ia, pa, sb, ib, pb, dab in vp:
                    z = (dab - mu) / sd
                    per_s[sa].append(z); per_s[sb].append(z)
                    smeta[sa] = (ia, pa - 1); smeta[sb] = (ib, pb - 1)
                    if tid == 7272 and {sa, sb} == {3801, 5688}:
                        zuhri_sc.append(z)
                for sid, zs in per_s.items():
                    ix, hb = smeta[sid]
                    ch = chs[ix]
                    sb_c = sum(edge_k(rawi_dy.get(ch[p + 1], -1)) for p in range(hb))
                    obs.append((int(gid), int(tid), int(sid), rawi_dy.get(sid, -1), int(sid in comp_ids), hb, sb_c, len(toks[ix]), float(np.mean(zs))))
        return pd.DataFrame(obs, columns=["group_id", "tid", "sid", "sdy", "is_comp", "hb", "sb", "nw", "zc"]), zuhri_sc

    open_obs, _ = extract_edge_obs(open_df)
    vault_obs, v_zuhri_sc = extract_edge_obs(vault_df)
    # Fit OLS confound model strictly on OPEN split!
    Xo = np.column_stack([np.ones(len(open_obs)), open_obs["hb"], open_obs["sb"], np.log(np.maximum(open_obs["nw"], 4)), open_obs["is_comp"]])
    beta_o, *_ = np.linalg.lstsq(Xo, open_obs["zc"].values, rcond=None)
    open_obs["zr"] = open_obs["zc"].values - Xo @ beta_o
    Xv = np.column_stack([np.ones(len(vault_obs)), vault_obs["hb"], vault_obs["sb"], np.log(np.maximum(vault_obs["nw"], 4)), vault_obs["is_comp"]])
    vault_obs["zr"] = vault_obs["zc"].values - Xv @ beta_o

    nc_o = open_obs[(open_obs["is_comp"] == 0) & (open_obs["sdy"] > 0) & (open_obs["sdy"] <= 195)].groupby(["tid", "sid"])["zr"].agg(["count", "mean"])
    nc_v = vault_obs[(vault_obs["is_comp"] == 0) & (vault_obs["sdy"] > 0) & (vault_obs["sdy"] <= 195)].groupby(["tid", "sid"])["zr"].agg(["count", "mean"])
    ov_sh = nc_o.join(nc_v, lsuffix="_o", rsuffix="_v", how="inner")
    ov_sh = ov_sh[(ov_sh["count_o"] >= 5) & (ov_sh["count_v"] >= 3)]
    rho_ov, p_ov = spearmanr(ov_sh["mean_o"], ov_sh["mean_v"])
    print(f"  3a. Open -> Vault Non-Compiler 2nd-Century Edge Fidelity (n={len(ov_sh)} edges): Spearman rho = {rho_ov:+.4f} (p = {p_ov:.2e})")
    if v_zuhri_sc:
        print(f"      al-Zuhri (Shu'ayb <-> Uqayl) on Vault themes: n={len(v_zuhri_sc)}, mean_z={np.mean(v_zuhri_sc):+.3f}")

    # 3b. Zero-Circularity Answer Key: Train Graph-Only strictly on OPEN split -> Score cold on VAULT All-Trusted!
    con = get_con(4, include_vault=True)
    nlinks = con.execute("SELECT teacher, student, chains FROM narrator_links").fetchdf()
    edge_mult = {(int(r.teacher), int(r.student)): int(r.chains) for r in nlinks.itertuples(index=False)}
    whole_set = set(WHOLE_AUTHORS)

    def build_ak_split(split_df, c_view, nc_view):
        bt_df = con.execute(f"SELECT DISTINCT sanad_id, passage_rawi FROM {nc_view} WHERE passage_pos IS NOT NULL AND passage_rawi IN ({','.join(map(str, WHOLE_AUTHORS))})").fetchdf()
        bt_set = {(int(r.sanad_id), int(r.passage_rawi)) for r in bt_df.itertuples(index=False)}
        tr_df = con.execute(f"SELECT b.compiler_rawi AS auth_id, c.group_id, LIST(sr.rawi_id ORDER BY sr.pos) AS cr FROM {c_view} c JOIN books b ON c.book_id=b.book_id JOIN sanad_rawis sr ON c.sanad_id=sr.sanad_id WHERE b.compiler_rawi IN ({','.join(map(str, WHOLE_AUTHORS))}) GROUP BY b.compiler_rawi, c.group_id, c.sanad_id").fetchdf()
        aset = set()
        for r in tr_df.itertuples(index=False):
            comp, gid, cr = int(r.auth_id), int(r.group_id), [int(x) for x in r.cr]
            if not cr: continue
            if comp in cr:
                p = cr.index(comp)
                if p + 1 < len(cr): aset.add((comp, gid, cr[p + 1]))
            else:
                aset.add((comp, gid, cr[0]))
        sc = split_df[(split_df["attrib_basis"] == "single") & (split_df["kind"] == "full") & (split_df["book_year"] > 0) & (split_df["chain_len"] >= 3) & (split_df["n_words"] >= 8)]
        stud_c = defaultdict(set)
        for r in sc.itertuples(index=False):
            ch = [int(x) for x in r.chain_rawis]
            for pos in range(1, len(ch) - 1):
                if ch[pos] in whole_set and ch[pos] != int(r.compiler_rawi):
                    stud_c[(ch[pos], int(r.group_id))].add(ch[pos - 1])
        rows = []
        for r in sc.itertuples(index=False):
            ch = [int(x) for x in r.chain_rawis]
            comp, gid = int(r.compiler_rawi), int(r.group_id)
            for pos in range(1, len(ch) - 1):
                a = ch[pos]
                if a in whole_set and a != comp:
                    if (int(r.sanad_id), a) in bt_set: break
                    checks = int((a, gid, ch[pos + 1]) in aset)
                    hap = sum(1 for p in range(len(ch) - 1) if edge_mult.get((ch[p + 1], ch[p]), 1) <= 2)
                    mm = min(edge_mult.get((ch[p + 1], ch[p]), 1) for p in range(len(ch) - 1))
                    imp = sum(1 for p in range(len(ch) - 1) if rawi_dy.get(ch[p], -1) > 0 and rawi_dy.get(ch[p + 1], -1) > 0 and (rawi_dy[ch[p]] - rawi_dy[ch[p + 1]] < -5 or rawi_dy[ch[p]] - rawi_dy[ch[p + 1]] > 105))
                    rows.append((gid, int(1 - checks), int(r.all_trusted), len(stud_c[(a, gid)]), math.log1p(mm), hap, imp, len(ch), int(r.book_year)))
                    break
        return pd.DataFrame(rows, columns=["group_id", "fails", "all_trusted", "n_studs", "log_min_mult", "hapax_cnt", "imp_gap", "chain_len", "book_year"])

    ak_o = build_ak_split(open_df, "chains_open", "net_chains_open")
    ak_v = build_ak_split(vault_df, "chains_vault", "net_chains_vault")
    gf = ["n_studs", "log_min_mult", "hapax_cnt", "imp_gap", "chain_len", "book_year"]
    tr_o = ak_o[ak_o["all_trusted"] == 1]
    tr_v = ak_v[ak_v["all_trusted"] == 1]
    gb = HistGradientBoostingClassifier(max_depth=4, max_iter=120, learning_rate=0.05, min_samples_leaf=30, random_state=42)
    gb.fit(tr_o[gf].values, tr_o["fails"].values)
    v_probs = gb.predict_proba(tr_v[gf].values)[:, 1]
    ak_auc, ak_lo, ak_hi, ak_nt = boot_auc(tr_v["group_id"].values, tr_v["fails"].values, v_probs)
    print(f"  3b. Zero-Circularity Answer Key (Vault All-Trusted n={len(tr_v):,}, {ak_nt:,} th): Open-trained Graph-Only AUC = {ak_auc:.4f} [{ak_lo:.4f}-{ak_hi:.4f}]")

    # 3c. Zero-Circularity Ilal Disputes on Vault (Strictly All-Trusted!)
    il_v = con.execute(
        """
        SELECT v.case_id, v.dispute, v.preferred, v.rejected, vc.group_id, vc.version, vc.sanad_id
        FROM ilal_verdicts v
        JOIN ilal_vchains_vault vc ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer' AND v.preferred IS NOT NULL AND v.rejected IS NOT NULL AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()
    pf = []
    for r in il_v.itertuples(index=False):
        ver = str(r.version)
        pr = set(r.preferred) if isinstance(r.preferred, (list, np.ndarray)) else {str(r.preferred)}
        rj = set(r.rejected) if isinstance(r.rejected, (list, np.ndarray)) else {str(r.rejected)}
        pf.append(1 if (ver in pr and ver not in rj) else (0 if (ver in rj and ver not in pr) else -1))
    il_v["is_pref"] = pf
    il_v = il_v[il_v["is_pref"] >= 0]
    v_tru_sids = set(vault_df[(vault_df["attrib_basis"] == "single") & (vault_df["kind"] == "full") & (vault_df["all_trusted"] == True)]["sanad_id"].astype(int))
    il_vt = il_v[il_v["sanad_id"].astype(int).isin(v_tru_sids)]
    agg_il = il_vt.groupby(["case_id", "dispute", "group_id", "is_pref"])["sanad_id"].nunique().reset_index(name="n_chains")
    p0 = agg_il[agg_il["is_pref"] == 0].set_index(["case_id", "dispute", "group_id"])
    p1 = agg_il[agg_il["is_pref"] == 1].set_index(["case_id", "dispute", "group_id"])
    both = p1.join(p0, lsuffix="_p", rsuffix="_r", how="inner").reset_index()
    dec = both[both["n_chains_p"] != both["n_chains_r"]]
    il_win, _, il_lo, il_hi, il_nt = theme_cluster_bootstrap(dec["group_id"].values, (dec["n_chains_p"] > dec["n_chains_r"]).values)
    print(f"  3c. Zero-Circularity Ilal Disputes (Vault All-Trusted n={len(dec)} decisive, {il_nt} th): Chain-count win = {il_win*100:5.2f}% [{il_lo*100:5.2f}-{il_hi*100:5.2f}%]")

    c3_pass = (rho_ov > 0.15 and p_ov < 0.01) and (ak_auc >= 0.62 and ak_lo > 0.55) and (il_win >= 0.58 and il_lo > 0.50)
    print(f"  ==> CLAIM 3 VERDICT: {'SURVIVED' if c3_pass else 'FAILED'}")
    results["claim3"] = {
        "pass": bool(c3_pass),
        "edge_rho": [float(rho_ov), float(p_ov), len(ov_sh)],
        "zuhri_vault_n": len(v_zuhri_sc), "zuhri_vault_z": float(np.mean(v_zuhri_sc)) if v_zuhri_sc else None,
        "ak_auc": [ak_auc, ak_lo, ak_hi, len(tr_v), ak_nt],
        "ilal_win": [il_win, il_lo, il_hi, len(dec), il_nt],
    }

    with open(LOCAL_DIR / "vault_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nVault verification complete in {time.time()-t0:.1f}s! Saved to hunt/trees/local/vault_results.json")


if __name__ == "__main__":
    main()
