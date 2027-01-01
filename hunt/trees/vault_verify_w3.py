"""Pre-Registered Wave 3 Vault Verification (Opening #2: Claims 4, 5, 6, 7).

STRICT VAULT DISCIPLINE:
  Requires TREES_ALLOW_VAULT=1.
  Must be committed BEFORE execution, alongside pre-registered falsification criteria
  in hunt/trees/VAULT_LOG.md. Run ONCE and log all passes and misses honestly.

Tests 4 brand-new Wave 3 discoveries strictly on the held-out 20% vault themes
(zlib.crc32(str(group_id).encode()) % 5 == 0):
  - Claim 4: 1st-Century Indirect Particle-Physics Thermometer (Moonshot 4, probe_t14)
  - Claim 5: Full Blind Reconstruction of Early Islam's Hidden Social Graph (Moonshot 3, probe_t13)
  - Claim 6: Full 425x425 All-Books Silent-Borrowing Singularity (Moonshot 6, probe_t16)
  - Claim 7: CAMeL Triliteral Root/Lemma Lift on the 60-125 AH Paraphrase Barrier (Moonshot 5, probe_t15)
"""
from __future__ import annotations

import json
import math
import os
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from hunt.trees.lib.data import LOCAL_DIR, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, chain_lca_info
from hunt.trees.probes.probe_t14_first_century_thermometer import bootstrap_thermometer


def load_vault_table(con) -> pd.DataFrame:
    """Build vault_texts_chains DataFrame on the fly (only when TREES_ALLOW_VAULT=1)."""
    v_path = LOCAL_DIR / "vault_texts_chains.parquet"
    if v_path.exists():
        return pd.read_parquet(v_path)
    raise FileNotFoundError(
        f"Expected {v_path} from Vault Opening #1 (vault_verify.py). Please ensure it exists."
    )


def main() -> None:
    if os.environ.get("TREES_ALLOW_VAULT") != "1":
        raise SystemExit("REFUSED: Set TREES_ALLOW_VAULT=1 only AFTER pre-registering Claims 4-7 in VAULT_LOG.md!")

    t0 = time.time()
    con = get_con(4)
    vdf = load_vault_table(con)
    open_df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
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

    books = con.execute("SELECT book_id, name, year FROM books").fetchdf().set_index("book_id")
    bname = books["name"].to_dict()

    # Build IDF tables STRICTLY from the 80% OPEN split (zero vault leakage!)
    owork = open_df[
        (open_df["attrib_basis"] == "single")
        & (open_df["kind"] == "full")
        & (open_df["copy_of"] < 0)
        & (open_df["book_year"] > 0)
        & (open_df["n_words"] >= 8)
        & (open_df["chain_len"] >= 3)
        & (open_df["companion_id"] > 0)
    ]
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_odocs = len(owork)
    for toks in owork["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_odocs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_odocs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_odocs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    vwork = vdf[
        (vdf["attrib_basis"] == "single")
        & (vdf["kind"] == "full")
        & (vdf["copy_of"] < 0)
        & (vdf["book_year"] > 0)
        & (vdf["n_words"] >= 8)
        & (vdf["chain_len"] >= 3)
        & (vdf["companion_id"] > 0)
    ].copy()
    vwork["eff_comp"] = np.where(vwork["compiler_rawi"] > 0, vwork["compiler_rawi"], -vwork["book_id"])
    print(f"Loaded VAULT split: {len(vwork):,} eligible witnesses across {vwork['group_id'].nunique():,} held-out themes ({time.time()-t0:.1f}s)")

    results = {}

    # ==============================================================================================
    # CLAIM 4: 1ST-CENTURY INDIRECT PARTICLE-PHYSICS THERMOMETER ON VAULT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 4 (VAULT): 1ST-CENTURY INDIRECT PARTICLE-PHYSICS THERMOMETER (PRE-100 AH ORAL LOSS)")
    print("=" * 96)
    vw10 = vwork[vwork["n_words"] >= 10].sort_values(
        ["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]
    )
    t14_recs = []
    for gid, tgrp in vw10.groupby("group_id", sort=False):
        td = tgrp.drop_duplicates(subset=["companion_id", "eff_comp"]).drop_duplicates(subset=["companion_id", "book_id"])
        if len(td) < 5: continue
        by_comp = {int(c): g.iloc[:40] for c, g in td.groupby("companion_id", sort=False)}
        if len(by_comp) < 2: continue
        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4: continue
            c_rows = list(cgrp.itertuples(index=False))
            chains = [[int(x) for x in r.chain_rawis] for r in c_rows]
            c_books, c_comps = {r.book_id for r in c_rows}, {r.eff_comp for r in c_rows}
            outgroups = []
            for oc, ogrp in by_comp.items():
                if oc == comp_id: continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        ow = {w for w in r.tok_cmp if idf_uni.get(w, 8.0) >= 3.5}
                        if len(ow) >= 4:
                            outgroups.append(ow)
                            break
                if len(outgroups) >= 2: break
            if not outgroups: continue
            o1_words = outgroups[0]
            wsets = [{w for w in r.tok_cmp if idf_uni.get(w, 8.0) >= 3.5} for r in c_rows]
            cl_s = defaultdict(lambda: defaultdict(list))
            for idx, ch in enumerate(chains):
                for pos in range(1, len(ch) - 1):
                    cl_s[ch[pos]][ch[pos - 1]].append(idx)
            for cl_rawi, smap in cl_s.items():
                cl_dy = rawi_dy.get(cl_rawi, -1)
                if len(smap) < 3 or not (70 <= cl_dy <= 240): continue
                stud_idxs = [idxs[0] for _, idxs in list(smap.items())[:6]]
                if len(stud_idxs) < 3: continue
                s1, s2, s3 = stud_idxs[0], stud_idxs[1], stud_idxs[2]
                cl_anc_chain = chains[s1][chains[s1].index(cl_rawi):]
                if len(cl_anc_chain) < 2: continue
                cl_anc_pos = {rid: idx_a for idx_a, rid in enumerate(cl_anc_chain)}
                cl_desc = {cl_rawi}
                for ix in stud_idxs:
                    ch = chains[ix]
                    if cl_rawi in ch: cl_desc.update(ch[: ch.index(cl_rawi) + 1])
                o1_lost12 = o1_words - (wsets[s1] | wsets[s2])
                s3_o1 = len(wsets[s3] & o1_words)
                s3_excl1 = len(wsets[s3] & o1_lost12)
                if s3_o1 == 0: continue
                for d_idx, ch_d in enumerate(chains):
                    if set(ch_d) & cl_desc: continue
                    lca_a, h_stem = -1, -1
                    for rid in ch_d:
                        if rid in cl_anc_pos and cl_anc_pos[rid] >= 1:
                            lca_a, h_stem = rid, cl_anc_pos[rid]
                            break
                    if lca_a < 0: continue
                    stem_teachers = cl_anc_chain[1 : h_stem + 1]
                    stem_dys = [rawi_dy.get(t, -1) for t in stem_teachers]
                    if any(dy <= 0 for dy in stem_dys): continue
                    t14_recs.append((
                        int(gid), int(h_stem), int(min(stem_dys)), int(max(stem_dys)),
                        int(rawi_dy.get(lca_a, -1)),
                        int(c_rows[d_idx].n_words), int(c_rows[s3].n_words),
                        len(wsets[d_idx] & o1_lost12), s3_excl1, len(wsets[d_idx] & o1_words), s3_o1,
                        int(c_rows[d_idx].all_trusted),
                    ))
    v14 = pd.DataFrame(t14_recs, columns=[
        "group_id", "h_stem", "min_stem_dy", "max_stem_dy", "a_dy", "len_d", "len_s3",
        "d_excl", "s3_excl", "d_o", "s3_o", "d_trusted"
    ])
    v_pre100 = v14[v14["max_stem_dy"] <= 100]
    v_pre_h1 = v_pre100[v_pre100["h_stem"] == 1]
    v_pre_h2 = v_pre100[v_pre100["h_stem"] == 2]
    v_mid2 = v14[(v14["h_stem"] == 1) & (v14["a_dy"] >= 125) & (v14["a_dy"] < 150)]
    v_late2 = v14[(v14["h_stem"] == 1) & (v14["a_dy"] >= 150) & (v14["a_dy"] < 180)]
    st_pre = bootstrap_thermometer(v_pre100)
    st_h1 = bootstrap_thermometer(v_pre_h1, mean_hops=1.0)
    st_h2 = bootstrap_thermometer(v_pre_h2, mean_hops=2.0)
    st_sym = bootstrap_thermometer(v_pre100[(v_pre100["len_d"] >= 0.85 * v_pre100["len_s3"]) & (v_pre100["len_d"] <= 1.15 * v_pre100["len_s3"])])
    st_m2 = bootstrap_thermometer(v_mid2, mean_hops=1.0)
    st_l2 = bootstrap_thermometer(v_late2, mean_hops=1.0)
    print(f"  Pure Pre-100 AH Stems (h=1..2)  : n={st_pre['n']:,} ({st_pre['n_th']:,} th) | kappa_pre100 = {st_pre['k_hop']*100:.2f}% [{st_pre['k_lo']*100:.2f}–{st_pre['k_hi']*100:.2f}%]")
    print(f"  Pure Pre-100 1-hop (h=1)        : n={st_h1['n']:,} ({st_h1['n_th']:,} th) | Lam = {st_h1['lam']*100:.2f}% [{st_h1['lo']*100:.2f}–{st_h1['hi']*100:.2f}%]")
    print(f"  Pure Pre-100 2-hop (h=2)        : n={st_h2['n']:,} ({st_h2['n_th']:,} th) | Lam = {st_h2['lam']*100:.2f}% [{st_h2['lo']*100:.2f}–{st_h2['hi']*100:.2f}%] -> kappa/hop = {st_h2['k_hop']*100:.2f}%")
    print(f"  Symmetric Matched-Length Pre-100: n={st_sym['n']:,} ({st_sym['n_th']:,} th) | kappa_pre100 = {st_sym['k_hop']*100:.2f}% [{st_sym['k_lo']*100:.2f}–{st_sym['k_hi']*100:.2f}%]")
    print(f"  Calibration Mid 2nd-c (125-150) : n={st_m2['n']:,} ({st_m2['n_th']:,} th) | kappa = {st_m2['k_hop']*100:.2f}% [{st_m2['k_lo']*100:.2f}–{st_m2['k_hi']*100:.2f}%]")
    print(f"  Calibration Late 2nd-c (150-180): n={st_l2['n']:,} ({st_l2['n_th']:,} th) | kappa = {st_l2['k_hop']*100:.2f}% [{st_l2['k_lo']*100:.2f}–{st_l2['k_hi']*100:.2f}%]")
    results["claim4_thermometer"] = {
        "pre100_all": st_pre, "pre100_h1": st_h1, "pre100_h2": st_h2,
        "pre100_sym_len": st_sym, "mid2_125_150": st_m2, "late2_150_180": st_l2,
    }

    # ==============================================================================================
    # CLAIM 5: FULL BLIND RECONSTRUCTION OF EARLY ISLAM'S HIDDEN SOCIAL GRAPH ON VAULT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 5 (VAULT): FULL BLIND SOCIAL GRAPH RECONSTRUCTION (ZERO CHAIN EDGES GIVEN!)")
    print("=" * 96)
    # Use exact same 800-narrator universe selected from OPEN split (zero vault peeking!)
    open_t13 = pd.read_parquet(LOCAL_DIR / "t13_blind_social_graph_pairs.parquet")
    open_narrs = sorted(set(open_t13["u"].unique()) | set(open_t13["v"].unique()))
    top_set = set(open_narrs)

    low_early = []
    for ch, comp_id in zip(vwork["chain_rawis"], vwork["companion_id"]):
        if not isinstance(ch, (list, np.ndarray)) or len(ch) < 2:
            low_early.append(-1); continue
        found = -1
        for x in ch[:-1]:
            rid = int(x)
            if rid == int(comp_id): continue
            dy = rawi_dy.get(rid, -1)
            if 80 <= dy <= 220:
                found = rid; break
        low_early.append(found)
    vwork["term_rawi"] = low_early
    vsub = vwork[vwork["term_rawi"].isin(top_set)].sort_values(
        ["group_id", "companion_id", "book_year", "version_id"]
    ).drop_duplicates(subset=["group_id", "companion_id", "term_rawi", "book_id"])

    p_sum_z, p_sum_z2, p_n = defaultdict(float), defaultdict(float), defaultdict(int)
    for (gid, comp_id), grp in vsub.groupby(["group_id", "companion_id"], sort=False):
        g1 = grp.drop_duplicates(subset=["term_rawi"])
        if len(g1) < 4: continue
        if len(g1) > 40: g1 = g1.iloc[:40]
        rows = list(g1.itertuples(index=False))
        m = len(rows)
        _, _, D3 = pairwise_dists([list(r.tok_cmp) for r in rows], idf_uni, idf_bi, idf_st)
        vals = [D3[a, b] for a in range(m) for b in range(a + 1, m) if rows[a].book_id != rows[b].book_id and rows[a].eff_comp != rows[b].eff_comp]
        if len(vals) < 4: continue
        mu, sd = float(np.mean(vals)), float(np.std(vals))
        if sd < 0.02: continue
        for a in range(m):
            ra, ba, ca = int(rows[a].term_rawi), int(rows[a].book_id), int(rows[a].eff_comp)
            for b in range(a + 1, m):
                if ba == int(rows[b].book_id) or ca == int(rows[b].eff_comp): continue
                rb = int(rows[b].term_rawi)
                k = (ra, rb) if ra < rb else (rb, ra)
                z = (float(D3[a, b]) - mu) / sd
                p_sum_z[k] += z; p_sum_z2[k] += z * z; p_n[k] += 1

    links = con.execute(
        f"SELECT teacher, student FROM '{data_path('out/narrator_links.parquet')}' WHERE teacher IS NOT NULL AND student IS NOT NULL"
    ).fetchdf()
    direct_edges = {(min(int(r.teacher), int(r.student)), max(int(r.teacher), int(r.student))) for r in links.itertuples(index=False) if r.teacher != r.student}
    teachers_of = defaultdict(set)
    for r in links.itertuples(index=False):
        if r.teacher != r.student: teachers_of[int(r.student)].add(int(r.teacher))

    vp_rows = []
    for (u, v), cnt in p_n.items():
        if cnt < 3: continue
        mz = p_sum_z[(u, v)] / cnt
        vz = max(0.05, p_sum_z2[(u, v)] / cnt - mz * mz)
        tstat = -mz / math.sqrt(vz / cnt)
        sh = -p_sum_z[(u, v)] / (cnt + 3.0)
        is_dir = int((u, v) in direct_edges)
        is_sib = int(len(teachers_of[u] & teachers_of[v]) > 0 and not is_dir)
        cu, cv = rawi_city.get(u, ""), rawi_city.get(v, "")
        same_c = int(bool(cu) and cu == cv)
        vp_rows.append((u, v, cnt, sh, tstat, is_dir, is_sib, same_c))
    vpdf = pd.DataFrame(vp_rows, columns=["u", "v", "n_th", "shrunk_aff", "tstat", "is_direct", "is_sibling", "same_city"])
    vpdf["dir_or_sib"] = ((vpdf["is_direct"] == 1) | (vpdf["is_sibling"] == 1)).astype(int)
    auc_dir = float(roc_auc_score(vpdf["is_direct"], vpdf["tstat"]))
    auc_city = float(roc_auc_score(vpdf["same_city"], vpdf["tstat"]))
    base_dir = float(vpdf["is_direct"].mean())
    top50 = vpdf.nlargest(50, "tstat")
    top100 = vpdf.nlargest(100, "tstat")
    p50_dir, p50_ds = float(top50["is_direct"].mean()), float(top50["dir_or_sib"].mean())
    p100_dir, p100_ds = float(top100["is_direct"].mean()), float(top100["dir_or_sib"].mean())
    # Also check cold vault replication of Open-Split Top-100 blind pairs!
    open_top100 = open_t13[open_t13["n_themes"] >= 10].nlargest(100, "tstat")[["u", "v", "tstat"]]
    open_top100["pair"] = [tuple(sorted((int(u), int(v)))) for u, v in zip(open_top100["u"], open_top100["v"])]
    vpdf["pair"] = [(int(u), int(v)) for u, v in zip(vpdf["u"], vpdf["v"])]
    rep_top = vpdf[vpdf["pair"].isin(set(open_top100["pair"]))]
    print(f"  Vault pairs (n_th >= 3): {len(vpdf):,} | Base Direct = {base_dir*100:.2f}%")
    print(f"  Vault Blind AUC(Direct Teacher-Student) = {auc_dir:.4f} | AUC(Same City) = {auc_city:.4f}")
    print(f"  Vault Blind P@50  Direct = {p50_dir*100:.1f}% ({p50_dir/base_dir:.2f}x lift!) | Direct|Sib = {p50_ds*100:.1f}%")
    print(f"  Vault Blind P@100 Direct = {p100_dir*100:.1f}% ({p100_dir/base_dir:.2f}x lift!) | Direct|Sib = {p100_ds*100:.1f}%")
    print(f"  Cold Vault Replication of Open Top-100 blind pairs (n={len(rep_top)} matched): mean_shrunk_aff = {rep_top['shrunk_aff'].mean():+.3f} (vs all vault {vpdf['shrunk_aff'].mean():+.3f}), positive = {(rep_top['shrunk_aff']>0).mean()*100:.1f}%!")
    results["claim5_social_graph"] = {
        "n_pairs": len(vpdf), "base_direct": base_dir, "auc_direct": auc_dir, "auc_city": auc_city,
        "p50_direct": p50_dir, "p50_lift": p50_dir / base_dir, "p50_dir_or_sib": p50_ds,
        "p100_direct": p100_dir, "p100_lift": p100_dir / base_dir, "p100_dir_or_sib": p100_ds,
        "open_top100_vault_pos_rate": float((rep_top["shrunk_aff"] > 0).mean()) if len(rep_top) else np.nan,
    }

    # ==============================================================================================
    # CLAIM 6: FULL 425 x 425 ALL-BOOKS SILENT-BORROWING SINGULARITY ON VAULT!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 6 (VAULT): FULL 425x425 ALL-BOOKS SILENT-BORROWING SINGULARITY (ZERO SHARED NARRATOR!)")
    print("=" * 96)
    vwb = vwork.sort_values(["group_id", "book_id", "connected", "version_id"], ascending=[True, True, False, True]).drop_duplicates(
        subset=["group_id", "book_id"]
    )
    d_sz, d_sz2, d_n, d_ex = defaultdict(float), defaultdict(float), defaultdict(int), defaultdict(int)
    dc_sz, dc_sz2, dc_n = defaultdict(float), defaultdict(float), defaultdict(int)
    for gid, grp in vwb.groupby("group_id", sort=False):
        if len(grp) < 5: continue
        if len(grp) > 60: grp = grp.iloc[:60]
        rows = list(grp.itertuples(index=False))
        m = len(rows)
        _, _, D3 = pairwise_dists([list(r.tok_cmp) for r in rows], idf_uni, idf_bi, idf_st)
        c_sets = [set(int(x) for x in r.chain_rawis[:-1]) for r in rows]
        comps = [int(r.companion_id) for r in rows]
        bks = [int(r.book_id) for r in rows]
        efcs = [int(r.eff_comp) for r in rows]
        dp = [(a, b, float(D3[a, b])) for a in range(m) for b in range(a + 1, m) if efcs[a] != efcs[b] and len(c_sets[a] & c_sets[b]) == 0]
        if len(dp) < 5: continue
        arr = np.array([x[2] for x in dp])
        mu, sd = float(arr.mean()), float(arr.std())
        if sd < 0.02: continue
        for a, b, dv in dp:
            k = (bks[a], bks[b]) if bks[a] < bks[b] else (bks[b], bks[a])
            z = (dv - mu) / sd
            d_sz[k] += z; d_sz2[k] += z * z; d_n[k] += 1
            if dv < 0.15: d_ex[k] += 1
            if comps[a] != comps[b]:
                dc_sz[k] += z; dc_sz2[k] += z * z; dc_n[k] += 1

    vr_rows = []
    for k, cnt in d_n.items():
        if cnt < 10: continue
        mz = d_sz[k] / cnt
        vz = max(0.05, d_sz2[k] / cnt - mz * mz)
        tstat = -mz / math.sqrt(vz / cnt)
        c_dc = dc_n.get(k, 0)
        aff_dc = -(dc_sz[k] / c_dc) if c_dc >= 5 else np.nan
        vr_rows.append((k[0], k[1], cnt, -mz, tstat, d_ex[k], d_ex[k] / cnt, c_dc, aff_dc))
    vrdf = pd.DataFrame(vr_rows, columns=["b1", "b2", "n_disj", "aff_z", "tstat", "n_ex", "frac_ex", "n_dc", "aff_dc"])
    non_rabi = vrdf[(vrdf["b1"] != 56) & (vrdf["b2"] != 56)]
    p99_other = float(np.percentile(non_rabi["aff_z"], 99))
    max_other = float(non_rabi["aff_z"].max())
    print(f"  Vault book pairs evaluated (n_disj >= 10): {len(vrdf):,} | Non-Rabi' 99th pct aff_z = {p99_other:+.3f}, max = {max_other:+.3f}")
    c6_out = {"n_pairs": len(vrdf), "non_rabi_p99": p99_other, "non_rabi_max": max_other, "pairs": {}}
    for b_muw, lbl in [(26, "Muwatta Abu Mus'ab"), (8, "Muwatta Yahya al-Laythi"), (25, "Muwatta Muhammad b. al-Hasan")]:
        k1, k2 = min(b_muw, 56), max(b_muw, 56)
        hit = vrdf[(vrdf["b1"] == k1) & (vrdf["b2"] == k2)]
        if len(hit):
            r = hit.iloc[0]
            print(f"  {lbl:30s} <-> Musnad al-Rabi': n={int(r.n_disj):3d} | aff_z={r.aff_z:+.3f} (t={r.tstat:+6.2f}) | exact={int(r.n_ex)} ({r.frac_ex*100:.1f}%) | DIFF-COMP n={int(r.n_dc)} aff_dc={r.aff_dc:+.3f}")
            c6_out["pairs"][lbl] = {"n": int(r.n_disj), "aff_z": float(r.aff_z), "tstat": float(r.tstat), "exact": int(r.n_ex), "n_dc": int(r.n_dc), "aff_dc": float(r.aff_dc) if pd.notna(r.aff_dc) else None}
    print("  Top 5 vault pairs overall by tstat:")
    for r in vrdf.nlargest(5, "tstat").itertuples(index=False):
        print(f"    n={r.n_disj:4d} t={r.tstat:+6.2f} aff={r.aff_z:+.3f} exact={r.n_ex:2d} | [{r.b1:3d}] {str(bname.get(r.b1,''))[:24]:24s} <-> [{r.b2:3d}] {str(bname.get(r.b2,''))[:24]:24s}")
    results["claim6_425_radar"] = c6_out

    # ==============================================================================================
    # CLAIM 7: CAMeL TRILITERAL ROOT / LEMMA LIFT ON EARLY 60-125 AH PARAPHRASE BARRIER (VAULT)!
    # ==============================================================================================
    print("\n" + "=" * 96)
    print("CLAIM 7 (VAULT): CAMeL ROOT/LEMMA LIFT ON EARLY 60-125 AH PARAPHRASE QUARTETS")
    print("=" * 96)
    morph = con.execute(f"SELECT cmp, root, lex_cmp FROM '{data_path('out/morph.parquet')}' WHERE cmp IS NOT NULL").fetchdf()
    w2root, w2lex = {}, {}
    for r in morph.itertuples(index=False):
        c = str(r.cmp)
        if c not in w2root and pd.notna(r.root) and str(r.root).strip(): w2root[c] = str(r.root).strip()
        if c not in w2lex and pd.notna(r.lex_cmp) and str(r.lex_cmp).strip(): w2lex[c] = str(r.lex_cmp).strip()

    # Build M4 IDF weights STRICTLY on OPEN split!
    f_df = Counter()
    for toks in owork["tok_cmp"]:
        tl = list(toks)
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
        f_df.update(fs)
    m4_idf = {}
    for fk, cnt in f_df.items():
        tp = fk[0]
        if tp == "B" and cnt < 5: continue
        if tp == "C" and cnt < 10: continue
        if cnt < 3: continue
        mult = 1.0 if tp in ("W", "S") else (0.95 if tp in ("R", "L") else (0.85 if tp == "B" else 0.45))
        m4_idf[fk] = (math.log((n_odocs + 1.0) / (cnt + 1.0)) + 1.0) * mult

    vded = vwork.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"])

    vq_rows = []
    rng_v = np.random.default_rng(777)
    for (gid, comp_id), grp in vded.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4: continue
        if len(grp) > 40: grp = grp.iloc[:40]
        m = len(grp)
        chains = [[int(x) for x in ch] for ch in grp["chain_rawis"]]
        toks = [list(t) for t in grp["tok_cmp"]]
        _, _, D_m3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        # Build M4 distance matrix
        vecs, norms = [], np.zeros(m)
        for k, tl in enumerate(toks):
            v = {}
            for w in tl:
                for fk in ("W:" + w, "S:" + strip_clitics(w)):
                    if fk in m4_idf: v[fk] = m4_idf[fk]
                rt = w2root.get(w)
                if rt and ("R:" + rt) in m4_idf: v["R:" + rt] = m4_idf["R:" + rt]
                lx = w2lex.get(w)
                if lx and ("L:" + lx) in m4_idf: v["L:" + lx] = m4_idf["L:" + lx]
                st = strip_clitics(w)
                if len(st) >= 5:
                    for p in range(0, min(len(st) - 3, 4)):
                        ck = "C:" + st[p : p + 4]
                        if ck in m4_idf: v[ck] = m4_idf[ck]
            for a, b in zip(tl[:-1], tl[1:]):
                bk = "B:" + a + "_" + b
                if bk in m4_idf: v[bk] = m4_idf[bk]
            vecs.append(v)
            norms[k] = math.sqrt(sum(x * x for x in v.values())) + 1e-12
        D_m4 = np.zeros((m, m))
        for a in range(m):
            va = vecs[a]
            for b in range(a + 1, m):
                vb = vecs[b]
                dot = sum(w * vb[k] for k, w in va.items() if k in vb) if len(va) <= len(vb) else sum(w * va[k] for k, w in vb.items() if k in va)
                D_m4[a, b] = D_m4[b, a] = max(0.0, 1.0 - dot / (norms[a] * norms[b]))

        found = 0
        for _ in range(100):
            if found >= 20: break
            q = rng_v.choice(m, size=4, replace=False)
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
            ok3 = int(int(np.argmin([D_m3[q[0], q[1]] + D_m3[q[2], q[3]], D_m3[q[0], q[2]] + D_m3[q[1], q[3]], D_m3[q[0], q[3]] + D_m3[q[1], q[2]]])) == true_t)
            ok4 = int(int(np.argmin([D_m4[q[0], q[1]] + D_m4[q[2], q[3]], D_m4[q[0], q[2]] + D_m4[q[1], q[3]], D_m4[q[0], q[3]] + D_m4[q[1], q[2]]])) == true_t)
            vq_rows.append((int(gid), int(lca_d), ok3, ok4))
            found += 1

    vqdf = pd.DataFrame(vq_rows, columns=["group_id", "lca_dy", "m3", "m4"])
    c7_out = {}
    for lo_y, hi_y, lbl in [(0, 999, "ALL"), (60, 125, "60_125"), (125, 160, "125_160"), (160, 260, "160_260")]:
        sub = vqdf[(vqdf["lca_dy"] >= lo_y) & (vqdf["lca_dy"] < hi_y)]
        if len(sub) < 30: continue
        p3, _, l3, h3, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["m3"].values)
        p4, _, l4, h4, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["m4"].values)
        dp, _, dl, dh, _ = theme_cluster_bootstrap(sub["group_id"].values, (sub["m4"] - sub["m3"]).values)
        print(f"  Era {lbl:8s} (n={len(sub):5,d}, {nt:3,d} th): M3={p3*100:5.2f}% | M4={p4*100:5.2f}% | M4-M3 = {dp*100:+5.2f} pts [{dl*100:+5.2f}, {dh*100:+5.2f}]")
        c7_out[lbl] = {"n": len(sub), "n_th": nt, "m3": p3, "m4": p4, "delta": dp, "d_lo": dl, "d_hi": dh}
    results["claim7_camel_roots"] = c7_out

    out_json = LOCAL_DIR / "vault_results_w3.json"
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2, default=float)
    print(f"\nSaved {out_json} cleanly in {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
