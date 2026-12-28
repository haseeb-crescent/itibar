"""Probe T8:
  1. DIRECT BLIND-TREE CLADE ATTRIBUTION TEST FOR ILAL `other_teacher` DISPUTES (ZERO CRITIC RATINGS!):
     When classical critics (al-Daraqutni, Ibn Abi Hatim, al-Tirmidhi) adjudicate whether a report
     came from Teacher A (preferred) vs Teacher B (rejected) — including strictly among 100%
     ALL-TRUSTED (rank 1-4) narrators! — hide the disputed teacher name and place the disputed
     text blindly against OTHER independent students of Teacher A vs Teacher B in the same theme!
  2. FULL SURVIVING-BOOK ANSWER KEY (WITHOUT DROPPING `copy_of`!) — ZERO-CIRCULARITY TEST:
     Re-runs the Answer Key matching reports/answer_key.md's true check-out rate (~62-69%!),
     separating strictly non-book-transmitter oral citations (`passage_pos IS NULL`) and strictly
     All-Trusted (rank 1-4) chains!
  3. TAJIMA'S MOLECULAR-CLOCK RELATIVE RATE TEST (OUTGROUP-CALIBRATED BRANCH-LENGTH ASYMMETRY):
     For two sibling branches (S1, S2) below the same teacher T + outgroup O, compare exact
     Tajima branch lengths b(S1) - b(S2) = d(S1, O) - d(S2, O) when S1 has:
       (a) a known chain gap (`gap_irsal` / `gap_inqita` — hidden missing generation!)
       (b) a known `mudallis` transmitting with `an` vs `haddathana`!
       (c) an `ikhtilat` / bad-memory narrator vs an all-trusted sibling!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from hunt.trees.lib.data import LOCAL_DIR, OPEN_HUNT_LOCAL, WHOLE_AUTHORS, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics
from hunt.trees.probes.probe_t5_zero_circularity import boot_auc, boot_delta_auc, eval_cv_auc
from hunt.trees.probes.probe_t6a_papyri_blind import build_single_vec, vec_dist


def run_ilal_clade_attribution(df: pd.DataFrame, idf_uni, idf_bi, idf_st, con) -> None:
    print("=" * 96)
    print("1. DIRECT BLIND-TREE CLADE TEST OF ILAL `other_teacher` DISPUTES (TEACHER A vs TEACHER B!)")
    print("=" * 96)
    t0 = time.time()

    # Load open-split Ilal `prefer` verdicts tagged with `other_teacher`
    ilal = con.execute(
        """
        SELECT
            v.case_id, v.dispute, v.preferred, v.rejected, v.defects,
            vc.group_id, vc.version, vc.sanad_id, vc.pivot
        FROM ilal_verdicts v
        JOIN ilal_vchains_open vc ON v.case_id = vc.case_id AND v.dispute = vc.dispute
        WHERE v.outcome = 'prefer'
          AND v.preferred IS NOT NULL
          AND v.rejected IS NOT NULL
          AND vc.sanad_id IS NOT NULL
        """
    ).fetchdf()

    # Keep only `other_teacher` disputes and classify pref vs rej
    keep = []
    for r in ilal.itertuples(index=False):
        defs = set(r.defects) if isinstance(r.defects, (list, np.ndarray)) else set()
        if "other_teacher" not in defs:
            continue
        ver = str(r.version)
        pr = set(r.preferred) if isinstance(r.preferred, (list, np.ndarray)) else {str(r.preferred)}
        rj = set(r.rejected) if isinstance(r.rejected, (list, np.ndarray)) else {str(r.rejected)}
        if ver in pr and ver not in rj:
            keep.append((r.case_id, r.dispute, int(r.group_id), int(r.sanad_id), 1, int(r.pivot) if pd.notna(r.pivot) else -1))
        elif ver in rj and ver not in pr:
            keep.append((r.case_id, r.dispute, int(r.group_id), int(r.sanad_id), 0, int(r.pivot) if pd.notna(r.pivot) else -1))

    idf_il = pd.DataFrame(keep, columns=["case_id", "dispute", "group_id", "sanad_id", "is_pref", "pivot"])
    # Join single-chain texts from open cache
    sc = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["n_words"] >= 6)].copy()
    sid_map = {}
    for r in sc.itertuples(index=False):
        sid = int(r.sanad_id)
        if sid not in sid_map:
            sid_map[sid] = r

    # Pre-index all corpus witnesses by (group_id, rawi_id) -> list of witness rows!
    by_gr: dict[tuple[int, int], list] = defaultdict(list)
    for r in sc.itertuples(index=False):
        gid = int(r.group_id)
        for rid in r.chain_rawis:
            by_gr[(gid, int(rid))].append(r)

    # For each (case_id, dispute), find:
    #   - Pivot narrator P (where the two versions diverge!)
    #   - Teacher A (preferred teacher immediately above P in preferred chains)
    #   - Teacher B (rejected teacher immediately above P in rejected chains)
    #   - Take ALL witnesses descending through P (the disputed text!), hide whether they name A or B,
    #     and compare blind M3 text distance to OTHER independent witnesses of Teacher A (NOT passing through P!)
    #     vs OTHER independent witnesses of Teacher B (NOT passing through P!) in the EXACT SAME theme!
    vec_cache = {}
    def get_vec(vid, toks):
        if vid not in vec_cache:
            vec_cache[vid] = build_single_vec(list(toks), idf_uni, idf_bi, idf_st)
        return vec_cache[vid]

    res_rows = []
    for (cid, disp, gid), grp in idf_il.groupby(["case_id", "dispute", "group_id"], sort=False):
        pref_sids = [s for s in grp[grp["is_pref"] == 1]["sanad_id"].unique() if s in sid_map]
        rej_sids = [s for s in grp[grp["is_pref"] == 0]["sanad_id"].unique() if s in sid_map]
        if not pref_sids or not rej_sids:
            continue
        piv = int(grp["pivot"].iloc[0])
        if piv <= 0:
            continue

        # Identify preferred Teacher A (immediately above piv in pref chains) and rejected Teacher B (immediately above piv in rej chains)
        ta_cnt, tb_cnt = Counter(), Counter()
        for s in pref_sids:
            ch = [int(x) for x in sid_map[s].chain_rawis]
            if piv in ch:
                p = ch.index(piv)
                if p + 1 < len(ch):
                    ta_cnt[ch[p + 1]] += 1
        for s in rej_sids:
            ch = [int(x) for x in sid_map[s].chain_rawis]
            if piv in ch:
                p = ch.index(piv)
                if p + 1 < len(ch):
                    tb_cnt[ch[p + 1]] += 1
        if not ta_cnt or not tb_cnt:
            continue
        ta = ta_cnt.most_common(1)[0][0]
        tb = tb_cnt.most_common(1)[0][0]
        if ta == tb:
            continue

        # Find OTHER independent witnesses of Teacher A (NOT containing piv, NOT containing tb!)
        # and OTHER independent witnesses of Teacher B (NOT containing piv, NOT containing ta!)
        w_a = [
            r for r in by_gr.get((gid, ta), [])
            if piv not in set(int(x) for x in r.chain_rawis) and tb not in set(int(x) for x in r.chain_rawis)
        ]
        w_b = [
            r for r in by_gr.get((gid, tb), [])
            if piv not in set(int(x) for x in r.chain_rawis) and ta not in set(int(x) for x in r.chain_rawis)
        ]
        # Deduplicate w_a and w_b by compiler_rawi / book_id
        def dedup_rows(rlist):
            seen = set()
            out = []
            for r in rlist:
                k = int(r.compiler_rawi) if int(r.compiler_rawi) > 0 else -int(r.book_id)
                if k not in seen:
                    seen.add(k)
                    out.append(r)
            return out
        w_a = dedup_rows(w_a)
        w_b = dedup_rows(w_b)
        if not w_a or not w_b:
            continue

        # Disputed texts from P (both pref and rej sides carry P's text — test BOTH separately and combined!)
        # Also check whether BOTH pref and rej chains are 100% ALL-TRUSTED!
        both_trusted = int(
            any(sid_map[s].all_trusted for s in pref_sids) and any(sid_map[s].all_trusted for s in rej_sids)
        )
        # Exclude any witness in w_a/w_b sharing book_id with our disputed witness
        for side_lbl, s_list in [("pref_witness", pref_sids[:2]), ("rej_witness", rej_sids[:2])]:
            for s in s_list:
                wr = sid_map[s]
                vq, nq = get_vec(int(wr.version_id), wr.tok_cmp)
                da = [vec_dist(vq, nq, *get_vec(int(r.version_id), r.tok_cmp)) for r in w_a if r.book_id != wr.book_id]
                db = [vec_dist(vq, nq, *get_vec(int(r.version_id), r.tok_cmp)) for r in w_b if r.book_id != wr.book_id]
                if not da or not db:
                    continue
                # Fair comparison: median distance to independent students of A vs independent students of B!
                med_a, med_b = float(np.median(da)), float(np.median(db))
                if abs(med_a - med_b) < 1e-9:
                    continue
                res_rows.append((
                    int(gid), str(cid), str(disp), side_lbl, both_trusted,
                    len(da), len(db), med_a, med_b, int(med_a < med_b),
                ))

    rdf = pd.DataFrame(res_rows, columns=[
        "group_id", "case_id", "dispute", "side", "both_trusted",
        "n_a", "n_b", "med_da", "med_db", "blind_picks_preferred_teacher",
    ])
    rdf.to_parquet(LOCAL_DIR / "t8_ilal_clade_attribution.parquet", index=False)
    print(f"Evaluated {len(rdf):,} direct Teacher-A vs Teacher-B blind clade placements in {time.time()-t0:.1f}s:")
    for lbl, m in [
        ("ALL `other_teacher` disputes (both sides)", np.ones(len(rdf), dtype=bool)),
        ("  Using ONLY the REJECTED chain's text (hardest!)", rdf["side"] == "rej_witness"),
        ("  Using the PREFERRED chain's text", rdf["side"] == "pref_witness"),
        ("STRICTLY ALL-TRUSTED disputes (both chains rank 1-4!)", rdf["both_trusted"] == 1),
        ("  ALL-TRUSTED using ONLY the REJECTED chain's text!", (rdf["both_trusted"] == 1) & (rdf["side"] == "rej_witness")),
    ]:
        s = rdf[m]
        if len(s) < 15: continue
        pt, _, lo, hi, nt = theme_cluster_bootstrap(s["group_id"].values, s["blind_picks_preferred_teacher"].values)
        print(f"  {lbl:55s}: Blind picks Critic-Preferred Teacher = {pt*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%] (n={len(s):4d}, {nt:3d} th)")


def run_full_answer_key(df: pd.DataFrame, rawis: pd.DataFrame, con) -> None:
    print("\n" + "=" * 96)
    print("2. FULL SURVIVING-BOOK ANSWER KEY (ALL LATER CITATIONS INCLUDING `copy_of`, STRICTLY ALL-TRUSTED!)")
    print("=" * 96)
    t0 = time.time()
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    nlinks = con.execute("SELECT teacher, student, chains FROM narrator_links").fetchdf()
    edge_mult = {(int(r.teacher), int(r.student)): int(r.chains) for r in nlinks.itertuples(index=False)}

    # Get passage_pos (book-transmitter flag) from net_chains_open so we can cleanly separate oral vs book-transmitted!
    nc_pass = con.execute(
        "SELECT sanad_id, BOOL_OR(passage_pos IS NOT NULL) AS is_book_trans FROM net_chains_open GROUP BY sanad_id"
    ).fetchdf()
    book_trans_map = dict(zip(nc_pass["sanad_id"].astype(int), nc_pass["is_book_trans"].astype(bool)))

    # Build true Answer Key lookup from ALL chains_open of the 8 WHOLE_AUTHORS
    whole_set = set(WHOLE_AUTHORS)
    ak_truth = con.execute(
        f"""
        SELECT
            b.compiler_rawi AS auth_id,
            c.group_id,
            LIST(sr.rawi_id ORDER BY sr.pos) AS cr
        FROM chains_open c
        JOIN books b ON c.book_id = b.book_id
        JOIN sanad_rawis sr ON c.sanad_id = sr.sanad_id
        WHERE b.compiler_rawi IN ({','.join(map(str, WHOLE_AUTHORS))})
        GROUP BY b.compiler_rawi, c.group_id, c.sanad_id
        """
    ).fetchdf()
    auth_book_sets = set()
    auth_book_groups = set()
    for r in ak_truth.itertuples(index=False):
        comp, gid = int(r.auth_id), int(r.group_id)
        cr = [int(x) for x in r.cr]
        if not cr: continue
        auth_book_groups.add((comp, gid))
        if comp in cr:
            p = cr.index(comp)
            if p + 1 < len(cr):
                auth_book_sets.add((comp, gid, cr[p + 1]))
        else:
            auth_book_sets.add((comp, gid, cr[0]))

    # Include ALL single-chain word-bearing texts (DO NOT drop copy_of!)
    sc = df[(df["attrib_basis"] == "single") & (df["book_year"] > 0) & (df["chain_len"] >= 3)].copy()
    stud_corr = defaultdict(set)
    for r in sc.itertuples(index=False):
        ch = [int(x) for x in r.chain_rawis]
        comp, gid = int(r.compiler_rawi), int(r.group_id)
        for pos in range(1, len(ch) - 1):
            a = ch[pos]
            if a in whole_set and a != comp:
                stud_corr[(a, gid)].add(ch[pos - 1])

    sb2 = pd.read_parquet(OPEN_HUNT_LOCAL / "scoreboard_v2_open.parquet")
    sb2["oracle_bpw"] = sb2["bits_oracle_best"] / np.maximum(sb2["n_words"], 1)
    sb2["ghost_bpw"] = (sb2["bits_real_chain_phylo"] - sb2["bits_oracle_best"]) / np.maximum(sb2["n_words"], 1)
    sb2_s = sb2[["version_id", "oracle_bpw", "ghost_bpw"]].drop_duplicates("version_id")

    t3 = pd.read_parquet(LOCAL_DIR / "t3_witness_graft.parquet")[
        ["version_id", "graft_energy", "blind_min_d", "loo_rank_pct"]
    ].drop_duplicates("version_id")

    ak_rows = []
    for r in sc.itertuples(index=False):
        ch = [int(x) for x in r.chain_rawis]
        comp, gid = int(r.compiler_rawi), int(r.group_id)
        for pos in range(1, len(ch) - 1):
            a = ch[pos]
            if a in whole_set and a != comp:
                teach = ch[pos + 1]
                checks = int((a, gid, teach) in auth_book_sets)
                hapax = 0
                min_m = 10**9
                imp = 0
                for p in range(len(ch) - 1):
                    mu = edge_mult.get((ch[p + 1], ch[p]), 1)
                    if mu <= 2: hapax += 1
                    if mu < min_m: min_m = mu
                    ds, dt = rawi_dy.get(ch[p], -1), rawi_dy.get(ch[p + 1], -1)
                    if ds > 0 and dt > 0 and (ds - dt < -5 or ds - dt > 105):
                        imp += 1
                ak_rows.append((
                    int(r.version_id), int(r.sanad_id), gid, int(r.book_year), int(r.n_words),
                    int(1 - checks), int(r.all_trusted), int(r.copy_of >= 0),
                    int(book_trans_map.get(int(r.sanad_id), False)),
                    hapax, math.log1p(min_m), imp, len(stud_corr[(a, gid)]), len(ch),
                ))
                break

    ak = pd.DataFrame(ak_rows, columns=[
        "version_id", "sanad_id", "group_id", "book_year", "n_words",
        "fails", "all_trusted", "is_copy", "is_book_trans",
        "hapax_cnt", "log_min_mult", "imp_gap", "n_studs", "chain_len",
    ])
    ak = ak.merge(sb2_s, on="version_id", how="inner").merge(t3, on="version_id", how="left")
    ak["oracle_fe"] = ak["oracle_bpw"] - ak.groupby("group_id")["oracle_bpw"].transform("mean")
    print(f"Full open Answer Key (with oracle_bpw): n={len(ak):,} citations ({ak['group_id'].nunique():,} themes), check-out = {(1-ak['fails'].mean())*100:.1f}%")
    ak_nb = ak[ak["is_book_trans"] == 0].copy()
    print(f"  Excluding book-transmitters (`passage_pos IS NULL`): n={len(ak_nb):,}, check-out = {(1-ak_nb['fails'].mean())*100:.1f}%")
    ak_nb_tru = ak_nb[ak_nb["all_trusted"] == 1].copy()
    print(f"  STRICTLY ALL-TRUSTED (`rank 1-4`, zero book-transmitters): n={len(ak_nb_tru):,} ({ak_nb_tru['group_id'].nunique():,} themes), check-out = {(1-ak_nb_tru['fails'].mean())*100:.1f}%\n")

    for lbl, sub in [
        ("ALL non-book-trans Answer Key (ZERO critic ratings)", ak_nb),
        ("STRICTLY ALL-TRUSTED non-book-trans (ZERO critic circularity!)", ak_nb_tru),
    ]:
        print(f"--- {lbl} (n={len(sub):,}, {sub['group_id'].nunique():,} themes) ---")
        y = sub["fails"].values
        g = sub["group_id"].values
        for fn, col, sgn in [
            ("Chain-Blind oracle_bpw", "oracle_bpw", +1),
            ("Chain-Blind oracle_bpw (within-theme FE)", "oracle_fe", +1),
            ("Scoreboard ghost_bpw", "ghost_bpw", +1),
            ("Graph: -n_studs (corroboration)", "n_studs", -1),
            ("Graph: -log(min_edge_mult)", "log_min_mult", -1),
            ("Graph: hapax_edge count", "hapax_cnt", +1),
        ]:
            pt, lo, hi, _ = boot_auc(g, y, sgn * sub[col].values)
            print(f"  Univariate {fn:40s}: AUC = {pt:.4f} [{lo:.4f}–{hi:.4f}]")

        gf = ["n_studs", "log_min_mult", "hapax_cnt", "imp_gap", "chain_len", "book_year"]
        tf = ["oracle_bpw", "oracle_fe", "ghost_bpw", "n_words"]
        cf = gf + tf
        lr_g, gb_g = eval_cv_auc(sub, gf)
        lr_t, gb_t = eval_cv_auc(sub, tf)
        lr_c, gb_c = eval_cv_auc(sub, cf)
        for mn, sg, st, sc_ in [("LogisticReg", lr_g, lr_t, lr_c), ("GradBoost  ", gb_g, gb_t, gb_c)]:
            ag, lg, hg, _ = boot_auc(g, y, sg)
            at, lt, ht, _ = boot_auc(g, y, st)
            ac, lc, hc, _ = boot_auc(g, y, sc_)
            da, lda, hda = boot_delta_auc(g, y, sc_, sg)
            print(f"  {mn}: Graph={ag:.4f} [{lg:.4f}-{hg:.4f}] | TextOnly={at:.4f} | Combined={ac:.4f} [{lc:.4f}-{hc:.4f}] | Lift={da:+.4f} [{lda:+.4f},{hda:+.4f}]")
        print()


def run_tajima_molecular_clock(df: pd.DataFrame, idf_uni, idf_bi, idf_st, con) -> None:
    print("=" * 96)
    print("3. TAJIMA'S MOLECULAR-CLOCK RELATIVE RATE TEST (DETECTING SKIPPED LINKS / TADLIS / IKHTILAT!)")
    print("=" * 96)
    t0 = time.time()
    # Pull gap_irsal, gap_inqita, and transmission word (an vs haddathana) for open single chains!
    c_meta = con.execute(
        "SELECT sanad_id, gap_irsal, gap_inqita, has_mubham FROM chains_open"
    ).fetchdf().set_index("sanad_id")
    gap_map = (c_meta["gap_irsal"].fillna(False) | c_meta["gap_inqita"].fillna(False)).to_dict()

    # Check if chain has a mudallis using 'an' (word_class = 'muanan' or method = 'an' in out/words.parquet!)
    # Inspect words.parquet method values quickly
    w_muan = con.execute(
        """
        SELECT DISTINCT sr.sanad_id
        FROM sanad_rawis sr
        JOIN narrators n ON sr.rawi_id = n.rawi_id AND n.mudallis = TRUE
        JOIN words w ON sr.sanad_id = w.sanad_id AND sr.pos = w.pos
        WHERE w.word_class = 'muanan' OR w.word LIKE 'عن%'
        """
    ).fetchdf()
    mud_an_sids = set(w_muan["sanad_id"].astype(int))
    print(f"Identified {len(mud_an_sids):,} chains with a mudallis transmitting via 'an'...")

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "companion_id", "book_year"]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    )
    work["has_gap"] = work["sanad_id"].map(lambda s: bool(gap_map.get(int(s), False)))
    work["has_mud_an"] = work["sanad_id"].isin(mud_an_sids)

    # For each theme with >=2 companions (so we have an independent outgroup O!), pick sibling pairs (S1, S2)
    # sharing the SAME LCA below Companion, where S1 has trait X and S2 does NOT (control sibling, SAME LCA, SAME length bin!),
    # and compute exact Tajima branch-length excess:
    #     delta_b = d(S1, O) - d(S2, O)   (>0 means S1 evolved/mutated MORE than sibling S2 since their LCA!)
    # NOTE: Because O is an independent different-Companion outgroup, d(S1, O) - d(S2, O) cancels the shared trunk!
    # Also control for exact text-length ratio |len(S1) - len(S2)| / max <= 0.25!
    vec_cache = {}
    def get_v(vid, toks):
        if vid not in vec_cache:
            vec_cache[vid] = build_single_vec(list(toks), idf_uni, idf_bi, idf_st)
        return vec_cache[vid]

    taj_rows = []
    for gid, tgrp in work.groupby("group_id", sort=False):
        if tgrp["companion_id"].nunique() < 2:
            continue
        by_c = {int(c): list(g.iloc[:30].itertuples(index=False)) for c, g in tgrp.groupby("companion_id", sort=False)}
        for comp_id, crows in by_c.items():
            if len(crows) < 2: continue
            # Pick an independent different-companion outgroup O
            o_row = None
            for oc, orows in by_c.items():
                if oc != comp_id:
                    o_row = orows[0]
                    break
            if o_row is None: continue
            vo, no = get_v(int(o_row.version_id), o_row.tok_cmp)

            # Group crows by shared parent node below Companion (same teacher T!)
            by_t = defaultdict(list)
            for r in crows:
                ch = [int(x) for x in r.chain_rawis]
                for p in range(1, len(ch) - 1):
                    by_t[ch[p]].append((r, p))  # p = hops below teacher T

            for t_id, items in by_t.items():
                if len(items) < 2: continue
                # Compare pairs (r1, r2) with DIFFERENT direct students of t_id & similar length
                for i in range(min(len(items), 8)):
                    r1, p1 = items[i]
                    v1, n1 = get_v(int(r1.version_id), r1.tok_cmp)
                    d1o = vec_dist(v1, n1, vo, no)
                    for j in range(i + 1, min(len(items), 8)):
                        r2, p2 = items[j]
                        if int(r1.chain_rawis[p1 - 1]) == int(r2.chain_rawis[p2 - 1]):
                            continue
                        if min(r1.n_words, r2.n_words) / max(r1.n_words, r2.n_words) < 0.75:
                            continue
                        v2, n2 = get_v(int(r2.version_id), r2.tok_cmp)
                        d2o = vec_dist(v2, n2, vo, no)
                        # Test 4 contrasts!
                        for cname, f1, f2 in [
                            ("1_Extra_Hop (longer chain below T)", p1 > p2, p2 > p1),
                            ("2_Known_Gap (irsal/inqita)", r1.has_gap and not r2.has_gap, r2.has_gap and not r1.has_gap),
                            ("3_Mudallis_with_an (vs non-mud_an)", r1.has_mud_an and not r2.has_mud_an, r2.has_mud_an and not r1.has_mud_an),
                            ("4_BadMemory_ikhtilat (vs all_trusted)", r1.has_bad_mem and r2.all_trusted, r2.has_bad_mem and r1.all_trusted),
                            ("5_Accused_11_12 (vs all_trusted)", (r1.has_liar or r1.has_matruk) and r2.all_trusted, (r2.has_liar or r2.has_matruk) and r1.all_trusted),
                        ]:
                            if f1:
                                taj_rows.append((int(gid), cname, float(d1o - d2o), int(d1o > d2o)))
                            elif f2:
                                taj_rows.append((int(gid), cname, float(d2o - d1o), int(d2o > d1o)))

    tdf = pd.DataFrame(taj_rows, columns=["group_id", "contrast", "delta_b", "trait_longer"])
    print(f"Evaluated {len(tdf):,} matched sibling Tajima Relative Rate tests in {time.time()-t0:.1f}s:")
    for cname in sorted(tdf["contrast"].unique()):
        s = tdf[tdf["contrast"] == cname]
        if len(s) < 30: continue
        pb, _, lb, hb, nt = theme_cluster_bootstrap(s["group_id"].values, s["delta_b"].values)
        pw, _, lw, hw, _ = theme_cluster_bootstrap(s["group_id"].values, s["trait_longer"].values)
        print(f"  {cname:42s} (n={len(s):5,d}, {nt:4,d} th): delta_b={pb:+.4f} [{lb:+.4f},{hb:+.4f}] | LongerBranch={pw*100:5.2f}% [{lw*100:4.2f}-{hw*100:4.2f}%]")


def main() -> None:
    con = get_con(4)
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    work = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["n_words"] >= 6)]
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(work)
    for toks in work["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2: df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    run_ilal_clade_attribution(df, idf_uni, idf_bi, idf_st, con)
    run_full_answer_key(df, rawis, con)
    run_tajima_molecular_clock(df, idf_uni, idf_bi, idf_st, con)


if __name__ == "__main__":
    main()
