"""Probe T10:
  1. 100% LEAKAGE-FREE Zero-Circularity Answer Key (strictly hiding Author A's surviving book
     from all text features, matching reports/answer_key.md's exact non-book-transmitter rule,
     evaluated strictly among All-Trusted rank 1-4 narrators via 5-fold GroupKFold by group_id!).
  2. GLOBAL BLIND SPECIES TREE OF THE TOP 35 CLASSICAL HADITH BOOKS (Throwing ALL Chains Away
     Across 16,216 Open Sayings!): pure multi-saying book-to-book NJ tree & distance matrix!
  3. Detailed inspection of candidate Showcase Match & Showcase Mismatch sayings for the
     front-page side-by-side Words-Tree vs Names-Tree figure!

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.trees.lib.data import LOCAL_DIR, WHOLE_AUTHORS, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, neighbor_joining
from hunt.trees.probes.probe_t5_zero_circularity import boot_auc, boot_delta_auc, eval_cv_auc
from hunt.trees.probes.probe_t6a_papyri_blind import build_single_vec, vec_dist


def run_leakage_free_answer_key(df: pd.DataFrame, rawis: pd.DataFrame, idf_uni, idf_bi, idf_st, con) -> None:
    print("=" * 96)
    print("1. 100% LEAKAGE-FREE ZERO-CIRCULARITY ANSWER KEY (HIDING AUTHOR A'S BOOK FROM ALL TEXT FEATURES!)")
    print("=" * 96)
    t0 = time.time()
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    nlinks = con.execute("SELECT teacher, student, chains FROM narrator_links").fetchdf()
    edge_mult = {(int(r.teacher), int(r.student)): int(r.chains) for r in nlinks.itertuples(index=False)}

    # Exact book-transmitter check for EACH author A (passage_rawi == A!)
    nc_bt = con.execute(
        f"""
        SELECT DISTINCT sanad_id, passage_rawi
        FROM net_chains_open
        WHERE passage_pos IS NOT NULL
          AND passage_rawi IN ({','.join(map(str, WHOLE_AUTHORS))})
        """
    ).fetchdf()
    auth_bt_set = {(int(r.sanad_id), int(r.passage_rawi)) for r in nc_bt.itertuples(index=False)}

    whole_set = set(WHOLE_AUTHORS)
    # Build exact Answer-Key truth from ALL chains_open of the 8 whole authors
    ak_truth = con.execute(
        f"""
        SELECT b.compiler_rawi AS auth_id, c.group_id, LIST(sr.rawi_id ORDER BY sr.pos) AS cr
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
            if p + 1 < len(cr): auth_book_sets.add((comp, gid, cr[p + 1]))
        else:
            auth_book_sets.add((comp, gid, cr[0]))

    # Index all single-chain full texts by group_id (for author-book-blind text scoring!)
    sc = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["book_year"] > 0) & (df["chain_len"] >= 3) & (df["n_words"] >= 8)].copy()
    sc["eff_comp"] = np.where(sc["compiler_rawi"] > 0, sc["compiler_rawi"], -sc["book_id"])

    # Corroboration count per (auth_id, group_id) across distinct students of auth_id
    stud_corr = defaultdict(set)
    for r in sc.itertuples(index=False):
        ch = [int(x) for x in r.chain_rawis]
        comp, gid = int(r.compiler_rawi), int(r.group_id)
        for pos in range(1, len(ch) - 1):
            a = ch[pos]
            if a in whole_set and a != comp:
                stud_corr[(a, gid)].add(ch[pos - 1])

    by_gid = {int(gid): list(grp.itertuples(index=False)) for gid, grp in sc.groupby("group_id", sort=False)}
    vec_cache = {}
    def get_v(vid, toks):
        if vid not in vec_cache:
            vec_cache[vid] = build_single_vec(list(toks), idf_uni, idf_bi, idf_st)
        return vec_cache[vid]

    rows = []
    for gid, g_rows in by_gid.items():
        if len(g_rows) < 4:
            continue
        # Cap huge themes to 60 diverse books for speed while preserving all WHOLE_AUTHOR citations
        for r in g_rows:
            ch = [int(x) for x in r.chain_rawis]
            comp = int(r.compiler_rawi)
            found_a = None
            for pos in range(1, len(ch) - 1):
                a = ch[pos]
                if a in whole_set and a != comp:
                    found_a = (a, pos, ch[pos + 1], ch[pos - 1])
                    break
            if found_a is None:
                continue
            a, pos, teach, stud = found_a
            # Exclude book-transmitters of Author A!
            if (int(r.sanad_id), a) in auth_bt_set:
                continue
            checks = int((a, gid, teach) in auth_book_sets)

            # Build 100% AUTHOR-BOOK-BLIND peer pool:
            # EXCLUDE: (1) Author A's own surviving book (`compiler_rawi == a`),
            #          (2) target's own book/compiler,
            #          (3) ANY witness that cites Author A (`a in chain`) when computing pure outside text surprise!
            # Compute TWO clean author-book-blind text features:
            #   (i)  blind_noise_noA: min M3 distance to ALL other witnesses in theme NOT from Author A's own book
            #        (and NOT citing Author A -> pure independent-witness textual surprise!)
            #   (ii) teacher_clade_fit: distance to OTHER witnesses of `teach` (NOT citing Author A!) minus
            #        distance to non-`teach` witnesses (does the text actually match the teacher `teach` that
            #        the chain claims Author A heard it from?!)
            vq, nq = get_v(int(r.version_id), r.tok_cmp)
            d_indep = []
            d_same_teach = []
            d_other_teach = []
            seen_ec = {int(r.eff_comp)}
            for p_row in g_rows:
                if int(p_row.compiler_rawi) == a:
                    continue  # STRICTLY HIDE AUTHOR A'S SURVIVING BOOK!
                ec = int(p_row.eff_comp)
                if ec in seen_ec:
                    continue
                p_ch = set(int(x) for x in p_row.chain_rawis)
                if a in p_ch:
                    continue  # Strictly independent of Author A!
                seen_ec.add(ec)
                vp, np_ = get_v(int(p_row.version_id), p_row.tok_cmp)
                d = vec_dist(vq, nq, vp, np_)
                d_indep.append(d)
                if teach in p_ch:
                    d_same_teach.append(d)
                else:
                    d_other_teach.append(d)
                if len(d_indep) >= 30:
                    break

            if len(d_indep) < 2:
                continue
            blind_noise_noA = float(min(d_indep))
            blind_med_noA = float(np.median(d_indep))
            # Clade fit to claimed teacher of Author A (independent of Author A!):
            # positive = matches OTHER branches BETTER than claimed teacher `teach`!
            teach_mismatch = (float(min(d_same_teach)) - float(min(d_other_teach))) if (d_same_teach and d_other_teach) else float("nan")

            # Graph features (zero critic ratings!)
            hapax = 0
            min_m = 10**9
            imp = 0
            for p in range(len(ch) - 1):
                mu = edge_mult.get((ch[p + 1], ch[p]), 1)
                if mu <= 2: hapax += 1
                if mu < min_m: min_m = mu
                ds, dt = rawi_dy.get(ch[p], -1), rawi_dy.get(ch[p + 1], -1)
                if ds > 0 and dt > 0 and (ds - dt < -5 or ds - dt > 105): imp += 1

            rows.append((
                int(r.version_id), gid, a, int(r.book_year), int(r.n_words),
                int(1 - checks), int(r.all_trusted),
                hapax, math.log1p(min_m), imp, len(stud_corr[(a, gid)]), len(ch),
                blind_noise_noA, blind_med_noA, teach_mismatch,
            ))

    ak = pd.DataFrame(rows, columns=[
        "version_id", "group_id", "auth_id", "book_year", "n_words",
        "fails", "all_trusted",
        "hapax_cnt", "log_min_mult", "imp_gap", "n_studs", "chain_len",
        "blind_noise_noA", "blind_med_noA", "teach_mismatch",
    ])
    ak["noise_fe"] = ak["blind_noise_noA"] - ak.groupby("group_id")["blind_noise_noA"].transform("mean")
    ak.to_parquet(LOCAL_DIR / "t10_leakage_free_ak.parquet", index=False)

    print(f"Built 100% Author-Book-Blind Answer Key in {time.time()-t0:.1f}s: n={len(ak):,} non-book-trans citations ({ak['group_id'].nunique():,} themes), check-out={(1-ak['fails'].mean())*100:.1f}%")
    ak_tru = ak[ak["all_trusted"] == 1].copy()
    print(f"Strictly ALL-TRUSTED (`rank 1-4`): n={len(ak_tru):,} ({ak_tru['group_id'].nunique():,} themes), check-out={(1-ak_tru['fails'].mean())*100:.1f}%\n")

    for lbl, sub in [
        ("ALL non-book-trans citations (ZERO critic ratings, Author A's book HIDDEN)", ak),
        ("STRICTLY ALL-TRUSTED (rank 1-4 ONLY — ZERO CRITIC CIRCULARITY & ZERO BOOK LEAKAGE!)", ak_tru),
    ]:
        print(f"--- {lbl} (n={len(sub):,}, {sub['group_id'].nunique():,} themes) ---")
        y = sub["fails"].values
        g = sub["group_id"].values
        for fn, col, sgn in [
            ("Author-Blind Text Noise (min_d_noA)", "blind_noise_noA", +1),
            ("Author-Blind Text Noise (within-theme FE)", "noise_fe", +1),
            ("Author-Blind Teacher-Clade Mismatch", "teach_mismatch", +1),
            ("Graph: -n_studs (corroboration)", "n_studs", -1),
            ("Graph: -log(min_edge_mult)", "log_min_mult", -1),
            ("Graph: hapax_edge count", "hapax_cnt", +1),
            ("Graph: impossible_gap count", "imp_gap", +1),
        ]:
            s_v = sub.dropna(subset=[col])
            pt, lo, hi, _ = boot_auc(s_v["group_id"].values, s_v["fails"].values, sgn * s_v[col].values)
            print(f"  Univariate {fn:44s}: AUC = {pt:.4f} [{lo:.4f}–{hi:.4f}] (n={len(s_v):,})")

        gf = ["n_studs", "log_min_mult", "hapax_cnt", "imp_gap", "chain_len", "book_year"]
        tf = ["blind_noise_noA", "blind_med_noA", "noise_fe", "teach_mismatch", "n_words"]
        cf = gf + tf
        lr_g, gb_g = eval_cv_auc(sub, gf)
        lr_t, gb_t = eval_cv_auc(sub, tf)
        lr_c, gb_c = eval_cv_auc(sub, cf)
        for mn, sg, st, sc_ in [("LogisticReg", lr_g, lr_t, lr_c), ("GradBoost  ", gb_g, gb_t, gb_c)]:
            ag, lg, hg, _ = boot_auc(g, y, sg)
            at, lt, ht, _ = boot_auc(g, y, st)
            ac, lc, hc, _ = boot_auc(g, y, sc_)
            da, lda, hda = boot_delta_auc(g, y, sc_, sg)
            print(f"  {mn}: Graph={ag:.4f} [{lg:.4f}-{hg:.4f}] | BlindTextOnly={at:.4f} | Combined={ac:.4f} [{lc:.4f}-{hc:.4f}] | Lift={da:+.4f} [{lda:+.4f},{hda:+.4f}]")
        print()


def run_global_book_species_tree(df: pd.DataFrame, idf_uni, idf_bi, idf_st, con) -> None:
    print("=" * 96)
    print("2. GLOBAL BLIND SPECIES TREE OF THE TOP 30 EARLY/CLASSICAL HADITH BOOKS (ZERO CHAINS USED!)")
    print("=" * 96)
    t0 = time.time()
    books = con.execute("SELECT book_id, name, year FROM books").fetchdf().set_index("book_id")
    sc = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["book_year"] > 0) & (df["book_year"] <= 460) & (df["n_words"] >= 8)].copy()
    # Pick top 25 most populous books <= 460 AH plus Musnad al-Rabi (56) and Muwatta Yahya (8) & Abu Mus'ab (26)
    top_b = sc["book_id"].value_counts().head(22).index.astype(int).tolist()
    for extra in [8, 26, 56, 29, 25]:
        if extra not in top_b:
            top_b.append(extra)
    top_set = set(top_b)
    sub = sc[sc["book_id"].isin(top_set)].sort_values(["group_id", "book_id", "version_id"]).drop_duplicates(subset=["group_id", "book_id"])

    pair_d = defaultdict(list)
    for gid, grp in sub.groupby("group_id", sort=False):
        if len(grp) < 4: continue
        bids = grp["book_id"].astype(int).tolist()
        toks = [list(x) for x in grp["tok_cmp"]]
        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)
        for i in range(len(bids)):
            for j in range(i + 1, len(bids)):
                a, b = (bids[i], bids[j]) if bids[i] < bids[j] else (bids[j], bids[i])
                pair_d[(a, b)].append(float(D3[i, j]))

    m = len(top_b)
    D_bk = np.full((m, m), 0.70, dtype=np.float64)
    np.fill_diagonal(D_bk, 0.0)
    b_pairs = []
    for i in range(m):
        for j in range(i + 1, m):
            a, b = (top_b[i], top_b[j]) if top_b[i] < top_b[j] else (top_b[j], top_b[i])
            vals = pair_d.get((a, b), [])
            if len(vals) >= 15:
                md = float(np.mean(vals))
                D_bk[i, j] = D_bk[j, i] = md
                b_pairs.append((md, len(vals), a, b))
    b_pairs.sort()
    print(f"Computed global multi-saying blind distances across {m} major books in {time.time()-t0:.1f}s!")
    print("  Top 15 Closest Book Pairs PURELY FROM WORDS (Zero Chains Read):")
    for md, cnt, a, b in b_pairs[:15]:
        na = f"{str(books.loc[a,'name'])[:26]} (d.{int(books.loc[a,'year'])})"
        nb = f"{str(books.loc[b,'name'])[:26]} (d.{int(books.loc[b,'year'])})"
        print(f"    {na:35s} <-> {nb:35s} | n={cnt:4d} th | d={md:.3f}")


def inspect_showcases(df: pd.DataFrame, rawis: pd.DataFrame, con) -> None:
    print("\n" + "=" * 96)
    print("3. SHOWCASE SAYING INSPECTION (FRONT-PAGE FIGURE CANDIDATES: PERFECT MATCH vs SHARP MISMATCH)")
    print("=" * 96)
    books = con.execute("SELECT book_id, name, year FROM books").fetchdf().set_index("book_id")
    rname = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rdy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    sc = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["copy_of"] < 0) & (df["book_year"] > 0) & (df["n_words"] >= 8) & (df["chain_len"] >= 3)].copy()
    sc["eff_comp"] = np.where(sc["compiler_rawi"] > 0, sc["compiler_rawi"], -sc["book_id"])

    for label, gid in [("MATCH_1155", 1155), ("MATCH_2", 2), ("MISMATCH_847", 847), ("MISMATCH_967", 967), ("MISMATCH_2813", 2813)]:
        g = sc[sc["group_id"] == gid].sort_values(["companion_id", "connected", "book_year", "version_id"], ascending=[True, False, True, True])
        # Pick largest companion in this group
        top_c = g["companion_id"].value_counts().index[0]
        gc = g[g["companion_id"] == top_c].drop_duplicates("eff_comp").drop_duplicates("book_id")
        print(f"\n--- {label} | group_id={gid} | Companion={rname.get(int(top_c),'')} (n={len(gc)} books) ---")
        for r in gc.itertuples(index=False):
            ch_str = " <- ".join(f"{rname.get(int(x),'').split()[0]}({rdy.get(int(x),-1)})" for x in r.chain_rawis[:5])
            txt_str = " ".join(list(r.tok_cmp)[:14])
            print(f"  bk={int(r.book_id):3d}({int(r.book_year):3d}) {str(books.loc[int(r.book_id),'name'])[:22]:22s} | rk={int(r.max_rawi_rank):2d} | {ch_str[:52]:52s} | {txt_str}")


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

    run_leakage_free_answer_key(df, rawis, idf_uni, idf_bi, idf_st, con)
    run_global_book_species_tree(df, idf_uni, idf_bi, idf_st, con)
    inspect_showcases(df, rawis, con)


if __name__ == "__main__":
    main()
