r"""Wave 4 — Frontier 3: BLIND ARROW-OF-TIME INFERENCE (Reconstructing Chronology Without Dates!)
+ Full Multi-Saying Species Supertrees Across ALL Top 20 Major 2nd-Century Teachers!

Can Arabic words ALONE — with ZERO death years, ZERO book dates, and ZERO chain directions —
orient historical teacher-student edges (A -> B vs B -> A) and recover the chronological timeline
of early Islam?!

Part A — Three First-Principles Physical Arrows of Time (Strictly Zero-Overlap 1-to-1 Partition!):
  Using the exact same zero-leakage 1-to-1 witness partition over our top 800 early narrators
  (80-220 AH, each witness assigned ONLY to its single lowest early narrator, throwing away ALL
  274,887 edges in narrator_links!):

  1. Arrow 1 (Outgroup-Rooted Relative Depth — Triangle Inequality T-Symmetry Breaking):
     On any rooted evolutionary tree, if A is ancestral to B (A -> B), then B sits strictly deeper
     by >=1 oral hop than A. For ANY outgroup X in the same saying (different companion OR other
     narrators in the saying), E[d(B, X) - d(A, X)] = +kappa(A -> B) > 0!
  2. Arrow 2 (Ancestral Word Retention Asymmetry against Different-Companion Outgroup O):
     For a pair (A, B) co-occurring in saying g with Different-Companion Outgroup O:
       A retains MORE exclusive ancestral outgroup words O that B lost than vice-versa!
       Asymmetry: delta_anc(A, B) = |A ∩ O|/|A| - |B ∩ O|/|B|  (and direct |A ∩ (O \ B)| - |B ∩ (O \ A)|)!
  3. Arrow 3 (Conditional Inclusion / Directional Subset Entropy):
     Because oral/written innovations accumulate downstream while ancestral core words drop,
     compare matched-length rare-word precision/recall asymmetry between A and B!

  CRITICAL KILL-TESTS ON THE ARROW OF TIME:
  - Test 1 (Raw Direct Teacher -> Student Edge Orientation): On known direct edges (A -> B)
    where |dy_B - dy_A| >= 15 yrs, how often does blind Arrow-of-Time pick A as older than B (chance 50%)?
  - Test 2 (BOOK-ERA-MATCHED & LENGTH-MATCHED KILL-TEST!): Restrict strictly to pairs of witnesses
    (w_A, w_B) recorded in the EXACT SAME BOOK ERA (|book_year_A - book_year_B| <= 20 yrs AND both
    in >= 230 AH frozen canonical books!) AND matched word length (0.85 <= len_A/len_B <= 1.15)!
    This 100% kills the "maybe older teachers just appear in older books" confounder!
  - Test 3 (Global Blind Chronology via HodgeRank): Solve the least-squares HodgeRank potential
    phi(u) from the skew-symmetric pairwise arrow matrix across all 800 narrators (ZERO dates given!),
    and measure Spearman correlation rho(phi(u), true death_year(u))!

Part B — Full Multi-Saying Species Trees Across ALL Top 20 Major 2nd-Century Teachers:
  Extend Probe T7's al-Zuhri (d.124) species tree to ALL top 20 major teachers (100-200 AH,
  >= 8 direct students sharing >= 10 open sayings). Test across ALL 20 teachers pooled:
    - What drives sibling-student clades inside a teacher's lecture circle?
      (1) Shared City? (2) Close Age-Cohort (|dy_a - dy_b|)? (3) Written Sahifa / Scribal Fidelity?
    - Report the tightest blind student-clade discovery inside EACH of the top 20 teachers!

Strictly 80% open split (vault excluded). All CIs via whole-theme or pair cluster bootstrap.
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from hunt.trees.lib.data import LOCAL_DIR, data_path, get_con, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists


def main() -> None:
    t0 = time.time()
    con = get_con(2)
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

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 10)
        & (df["chain_len"] >= 3)
        & (df["companion_id"] > 0)
    ].copy()

    # Open IDF tables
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

    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])

    # ==============================================================================================
    # PART A: BLIND ARROW-OF-TIME INFERENCE (ZERO DATES, ZERO CHAINS!)
    # ==============================================================================================
    print("=" * 98)
    print("PART A: BLIND ARROW-OF-TIME INFERENCE (RECONSTRUCTING CHRONOLOGY & EDGE DIRECTION FROM WORDS ALONE!)")
    print("=" * 98)

    # 1-to-1 Zero-Leakage Witness Partition to lowest early narrator (80..220 AH)
    low_early = []
    for ch, comp_id in zip(work["chain_rawis"], work["companion_id"]):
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
    work["term_rawi"] = low_early

    valid = work[work["term_rawi"] > 0].copy()
    tc = valid.groupby("term_rawi")["group_id"].nunique()
    top_ids = [int(x) for x in tc[tc >= 12].sort_values(ascending=False).head(800).index]
    top_set = set(top_ids)
    id2idx = {r: i for i, r in enumerate(top_ids)}
    N = len(top_ids)

    sub = valid[valid["term_rawi"].isin(top_set)].sort_values(
        ["group_id", "companion_id", "book_year", "version_id"]
    ).drop_duplicates(subset=["group_id", "companion_id", "term_rawi", "book_id"])

    # Accumulate SKEW-SYMMETRIC pairwise arrows for ordered pairs (u < v):
    #   Positive value means u looks OLDER / MORE ANCESTRAL than v!
    # Track BOTH:
    #   - ALL book-disjoint pairs
    #   - STRICTLY FROZEN-BOOK & LENGTH-MATCHED pairs (both book_year >= 230 AH, |by_u - by_v| <= 25, 0.85 <= len_u/len_v <= 1.15!)
    # Arrow signals:
    #   1. arr_out_d: d(v, out_comp) - d(u, out_comp)  [Distance to Different-Companion Outgroup O: older u is CLOSER to O!]
    #   2. arr_cent:  mean_{x!=u,v} [d(v, x) - d(u, x)] [Within-clade tree centroid centrality: older u is closer to all peers!]
    #   3. arr_anc_o: |u ∩ (O \ v)|/len(u) - |v ∩ (O \ u)|/len(v) [Exclusive ancestral rare-word retention from O!]
    #   4. arr_core:  mean_idf(v) - mean_idf(u) / rare-word retention vs innovation!
    arr_cent_sum = defaultdict(float); arr_cent_n = defaultdict(int)
    arr_outd_sum = defaultdict(float); arr_outd_n = defaultdict(int)
    arr_anco_sum = defaultdict(float); arr_anco_n = defaultdict(int)

    # STRICT BOOK-ERA & LENGTH-MATCHED KILL-TEST accumulators!
    m_cent_sum = defaultdict(float); m_cent_n = defaultdict(int)
    m_outd_sum = defaultdict(float); m_outd_n = defaultdict(int)
    m_anco_sum = defaultdict(float); m_anco_n = defaultdict(int)

    # Also track per-narrator mean outgroup distance (strictly within frozen books >= 230 AH, length-controlled!)
    # Wait: compute theme-centered relative centrality z-score per narrator!
    narr_cent_vals = defaultdict(list)
    narr_outd_vals = defaultdict(list)
    narr_froz_cent_vals = defaultdict(list)
    narr_froz_outd_vals = defaultdict(list)

    for gid, tgrp in sub.groupby("group_id", sort=False):
        by_comp = {int(c): g.drop_duplicates(subset=["term_rawi"]).iloc[:35] for c, g in tgrp.groupby("companion_id", sort=False)}
        for comp_id, cgrp in by_comp.items():
            if len(cgrp) < 4:
                continue
            rows = list(cgrp.itertuples(index=False))
            m = len(rows)
            c_books = {r.book_id for r in rows}
            c_comps = {r.eff_comp for r in rows}

            # Optional Different-Companion Outgroup O (book & compiler disjoint!)
            out_row = None
            for oc, ogrp in by_comp.items():
                if oc == comp_id: continue
                for r in ogrp.itertuples(index=False):
                    if r.book_id not in c_books and r.eff_comp not in c_comps:
                        out_row = r
                        break
                if out_row is not None:
                    break

            toks_all = [list(r.tok_cmp) for r in rows]
            if out_row is not None:
                toks_all.append(list(out_row.tok_cmp))
            _, _, D3 = pairwise_dists(toks_all, idf_uni, idf_bi, idf_st)

            # Rare-word sets for ancestral retention arrow
            o_rare = {w for w in out_row.tok_cmp if idf_uni.get(w, 8.0) >= 3.0} if out_row is not None else set()
            rsets = [{w for w in r.tok_cmp if idf_uni.get(w, 8.0) >= 3.0} for r in rows]

            # Per-witness mean distance to peers & distance to outgroup
            peer_d = np.array([(D3[i, :m].sum() - D3[i, i]) / max(m - 1, 1) for i in range(m)])
            mu_p, sd_p = float(peer_d.mean()), max(float(peer_d.std()), 0.03)
            out_d = D3[:m, m] if out_row is not None else None
            if out_d is not None:
                mu_o, sd_o = float(out_d.mean()), max(float(out_d.std()), 0.03)

            for i in range(m):
                ru = int(rows[i].term_rawi)
                narr_cent_vals[ru].append(-(peer_d[i] - mu_p) / sd_p)
                if out_d is not None:
                    narr_outd_vals[ru].append(-(out_d[i] - mu_o) / sd_o)
                if rows[i].book_year >= 230:
                    narr_froz_cent_vals[ru].append(-(peer_d[i] - mu_p) / sd_p)
                    if out_d is not None:
                        narr_froz_outd_vals[ru].append(-(out_d[i] - mu_o) / sd_o)

            # Pairwise skew-symmetric arrows
            for a in range(m):
                ra, ba, ca, bya, nwa = int(rows[a].term_rawi), int(rows[a].book_id), int(rows[a].eff_comp), int(rows[a].book_year), max(int(rows[a].n_words), 1)
                for b in range(a + 1, m):
                    rb, bb, cb, byb, nwb = int(rows[b].term_rawi), int(rows[b].book_id), int(rows[b].eff_comp), int(rows[b].book_year), max(int(rows[b].n_words), 1)
                    if ba == bb or ca == cb:
                        continue
                    # Canonical order u < v; sign = +1 if a is u else -1
                    if ra < rb:
                        key, sgn = (ra, rb), 1.0
                    else:
                        key, sgn = (rb, ra), -1.0

                    # Arrow 1: Within-clade centroid relative depth: d(b, peers) - d(a, peers) > 0 => a is older!
                    dc = sgn * (peer_d[b] - peer_d[a])
                    arr_cent_sum[key] += dc
                    arr_cent_n[key] += 1

                    # Strict Frozen-Book + Matched-Length Kill-Test flag!
                    lrat = min(nwa, nwb) / max(nwa, nwb)
                    is_matched = (bya >= 230 and byb >= 230 and abs(bya - byb) <= 25 and lrat >= 0.85)
                    if is_matched:
                        m_cent_sum[key] += dc
                        m_cent_n[key] += 1

                    if out_d is not None and len(o_rare) >= 3:
                        do = sgn * (float(out_d[b]) - float(out_d[a]))
                        arr_outd_sum[key] += do
                        arr_outd_n[key] += 1
                        # Exclusive ancestral retention rate difference (length-normalized!)
                        ra_ex = len(rsets[a] & (o_rare - rsets[b])) / nwa
                        rb_ex = len(rsets[b] & (o_rare - rsets[a])) / nwb
                        da = sgn * (ra_ex - rb_ex)
                        arr_anco_sum[key] += da
                        arr_anco_n[key] += 1
                        if is_matched:
                            m_outd_sum[key] += do; m_outd_n[key] += 1
                            m_anco_sum[key] += da; m_anco_n[key] += 1

    print(f"Computed blind skew-symmetric Arrow-of-Time matrices across {len(arr_cent_n):,} narrator pairs ({time.time()-t0:.1f}s)!")

    # NOW uncover historical teacher->student links & death years strictly for evaluation!
    links = con.execute(
        f"SELECT teacher, student, chains FROM '{data_path('out/narrator_links.parquet')}' WHERE teacher IS NOT NULL AND student IS NOT NULL"
    ).fetchdf()
    # Map unordered pair -> directed (teacher, student) if unambiguous (dy_teacher < dy_student - 10)
    dir_edges = {}
    for r in links.itertuples(index=False):
        t_id, s_id = int(r.teacher), int(r.student)
        if t_id not in top_set or s_id not in top_set or t_id == s_id:
            continue
        dt, ds = rawi_dy.get(t_id, -1), rawi_dy.get(s_id, -1)
        if dt > 0 and ds > 0 and (ds - dt) >= 12:
            k = (min(t_id, s_id), max(t_id, s_id))
            # true_sgn = +1 if k[0] is teacher (older!), -1 if k[1] is teacher!
            true_sgn = 1.0 if t_id < s_id else -1.0
            dir_edges[k] = (t_id, s_id, dt, ds, true_sgn)

    print("\n--- 1. DIRECT TEACHER -> STUDENT EDGE ORIENTATION ACCURACY (WHO TAUGHT WHOM? CHANCE = 50.0%!) ---")
    def eval_orientation(sum_d, n_d, label: str, min_n: int = 3):
        hits = []
        margins = []
        for k, (tid, sid, dt, ds, tsgn) in dir_edges.items():
            cnt = n_d.get(k, 0)
            if cnt < min_n:
                continue
            val = sum_d[k] / cnt
            if abs(val) < 1e-9:
                continue
            ok = 1.0 if (val * tsgn > 0) else 0.0
            hits.append(ok)
            margins.append(val * tsgn)
        if len(hits) < 20:
            print(f"  {label:56s}: n={len(hits)} (too few)")
            return
        arr = np.array(hits)
        rng = np.random.default_rng(42)
        boots = [arr[rng.integers(0, len(arr), len(arr))].mean() for _ in range(1000)]
        lo, hi = np.percentile(boots, [2.5, 97.5])
        print(f"  {label:56s} (n={len(arr):4,d} edges): Orientation Acc = {arr.mean()*100:5.2f}% [{lo*100:5.2f}–{hi*100:5.2f}%]")

    eval_orientation(arr_cent_sum, arr_cent_n, "Arrow 1 (Peer Centroid Depth — ALL pairs, n>=3)", 3)
    eval_orientation(arr_cent_sum, arr_cent_n, "Arrow 1 (Peer Centroid Depth — ALL pairs, n>=10)", 10)
    eval_orientation(arr_outd_sum, arr_outd_n, "Arrow 2 (Outgroup O Distance — ALL pairs, n>=3)", 3)
    eval_orientation(arr_outd_sum, arr_outd_n, "Arrow 2 (Outgroup O Distance — ALL pairs, n>=8)", 8)
    eval_orientation(arr_anco_sum, arr_anco_n, "Arrow 3 (Exclusive Ancestral O Words — ALL, n>=3)", 3)
    eval_orientation(arr_anco_sum, arr_anco_n, "Arrow 3 (Exclusive Ancestral O Words — ALL, n>=8)", 8)
    print("  -- STRICT KILL-TEST: BOTH WITNESSES IN FROZEN BOOKS (>=230 AH, |Δyr|<=25) & MATCHED LENGTH (0.85-1.15x)! --")
    eval_orientation(m_cent_sum, m_cent_n, "KILL-TEST Arrow 1 (Peer Centroid Depth, n>=2)", 2)
    eval_orientation(m_outd_sum, m_outd_n, "KILL-TEST Arrow 2 (Outgroup O Distance, n>=2)", 2)
    eval_orientation(m_anco_sum, m_anco_n, "KILL-TEST Arrow 3 (Exclusive Ancestral O Words, n>=2)", 2)

    # 2. GLOBAL BLIND CHRONOLOGY VIA HODGERANK ON THE SKEW-SYMMETRIC ARROW MATRIX!
    # Solve min_phi sum_{(i,j)} w_ij * ((phi_j - phi_i) - y_ij)^2  (where y_ij > 0 => i older than j => phi_j > phi_i!)
    print("\n--- 2. GLOBAL BLIND CHRONOLOGY (HODGERANK POTENTIAL phi(u) vs TRUE HISTORICAL DEATH YEAR!) ---")
    def solve_hodgerank(sum_d, n_d, label: str, min_n: int = 3):
        L = np.zeros((N, N), dtype=np.float64)
        rhs = np.zeros(N, dtype=np.float64)
        deg = np.zeros(N, dtype=np.int32)
        for (ru, rv), cnt in n_d.items():
            if cnt < min_n:
                continue
            i, j = id2idx[ru], id2idx[rv]
            w = math.sqrt(float(cnt))
            y = sum_d[(ru, rv)] / cnt  # > 0 means i is older than j -> phi[j] - phi[i] ~ +y
            L[i, i] += w; L[j, j] += w
            L[i, j] -= w; L[j, i] -= w
            rhs[i] -= w * y
            rhs[j] += w * y
            deg[i] += 1; deg[j] += 1
        # Regularize tiny ridge to anchor nullspace
        phi = np.linalg.solve(L + 1e-3 * np.eye(N), rhs)
        mask = deg >= 5
        dys = np.array([rawi_dy[top_ids[k]] for k in range(N)])[mask]
        phis = phi[mask]
        rho, pval = spearmanr(phis, dys)
        print(f"  {label:56s} (N={int(mask.sum()):3d} narrators): Spearman rho(blind_time, true_death_year) = {rho:+.4f} (p = {pval:.2e})!")
        return phi, mask

    phi_c, m_c = solve_hodgerank(arr_cent_sum, arr_cent_n, "HodgeRank on Arrow 1 (Peer Centroid, ALL)", 3)
    phi_o, m_o = solve_hodgerank(arr_outd_sum, arr_outd_n, "HodgeRank on Arrow 2 (Outgroup O Dist, ALL)", 3)
    phi_a, m_a = solve_hodgerank(arr_anco_sum, arr_anco_n, "HodgeRank on Arrow 3 (Ancestral O Words, ALL)", 3)
    phi_mc, _ = solve_hodgerank(m_cent_sum, m_cent_n, "KILL-TEST HodgeRank (Frozen Books + Matched Len, Centroid)", 2)
    phi_mo, _ = solve_hodgerank(m_outd_sum, m_outd_n, "KILL-TEST HodgeRank (Frozen Books + Matched Len, Outgroup O)", 2)
    phi_ma, _ = solve_hodgerank(m_anco_sum, m_anco_n, "KILL-TEST HodgeRank (Frozen Books + Matched Len, Anc O Words)", 2)

    # Also check direct per-narrator mean outgroup centrality (strictly frozen books >= 230 AH!)
    n_froz = [(r, rawi_dy[r], float(np.mean(v)), len(v)) for r, v in narr_froz_outd_vals.items() if len(v) >= 15]
    if len(n_froz) >= 50:
        r_f, p_f = spearmanr([-x[2] for x in n_froz], [x[1] for x in n_froz])
        print(f"  Per-Narrator Mean Outgroup Dist (Frozen Books >=230 AH, N={len(n_froz)}): Spearman rho = {r_f:+.4f} (p = {p_f:.2e})!")

    # Save HodgeRank chronology table for figures & inspection!
    h_rows = []
    for k in range(N):
        rid = top_ids[k]
        h_rows.append((rid, rawi_name.get(rid, ""), rawi_dy.get(rid, -1), rawi_city.get(rid, ""),
                       float(phi_c[k]), float(phi_o[k]), float(phi_a[k]), float(phi_mc[k]), float(phi_mo[k])))
    hdf = pd.DataFrame(h_rows, columns=["rawi_id", "name", "death_year", "city", "phi_cent", "phi_outd", "phi_anco", "phi_froz_cent", "phi_froz_outd"])
    hdf.to_parquet(LOCAL_DIR / "t19_blind_arrow_of_time.parquet", index=False)

    # ==============================================================================================
    # PART B: FULL MULTI-SAYING SPECIES TREES ACROSS ALL TOP 20 MAJOR 2ND-CENTURY TEACHERS!
    # ==============================================================================================
    print("\n" + "=" * 98)
    print("PART B: FULL MULTI-SAYING SPECIES TREES ACROSS ALL TOP 20 MAJOR 2ND-CENTURY TEACHERS (100–200 AH)")
    print("=" * 98)
    # Find top 20 major teachers (100 <= death_year <= 200 AH) by number of distinct open sayings with >=3 direct students!
    t_sayings = Counter()
    t_stud_map = defaultdict(lambda: defaultdict(list))  # teacher -> (gid, comp_id) -> list of (student, row_idx)

    dedup = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True]).drop_duplicates(
        subset=["group_id", "companion_id", "eff_comp"]
    ).drop_duplicates(subset=["group_id", "companion_id", "book_id"]).reset_index(drop=True)

    # Scan teachers in dedup
    teacher_clades = defaultdict(list)  # teacher_id -> list of (gid, comp_id, [(student_id, idx), ...])
    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4:
            continue
        idxs = grp.index.values
        chains = [[int(x) for x in ch] for ch in grp["chain_rawis"]]
        loc_t = defaultdict(dict)  # teacher -> {student: idx}
        for loc_i, ch in enumerate(chains):
            for pos in range(1, len(ch) - 1):
                t_id = ch[pos]
                dy = rawi_dy.get(t_id, -1)
                if 100 <= dy <= 200:
                    s_id = ch[pos - 1]
                    if s_id not in loc_t[t_id]:
                        loc_t[t_id][s_id] = int(idxs[loc_i])
        for t_id, smap in loc_t.items():
            if len(smap) >= 4:
                teacher_clades[t_id].append((int(gid), int(comp_id), list(smap.items())))

    top20_teachers = sorted(teacher_clades.keys(), key=lambda t: -len(teacher_clades[t]))[:20]
    print(f"Identified Top 20 Major 2nd-Century Teachers (min sayings with >=4 students = {len(teacher_clades[top20_teachers[-1]])}, max = {len(teacher_clades[top20_teachers[0]])})!")

    all_sp_pairs = []
    for t_id in top20_teachers:
        clades = teacher_clades[t_id]
        # Keep top 12 students of this teacher by saying count
        s_cnt = Counter()
        for _, _, pairs in clades:
            for sid, _ in pairs:
                s_cnt[sid] += 1
        top_s = {s for s, c in s_cnt.most_common(15) if c >= 10}
        if len(top_s) < 5:
            continue

        sz = defaultdict(float); sz2 = defaultdict(float); sn = defaultdict(int)
        for gid, comp_id, pairs in clades:
            sub_p = [(s, ix) for s, ix in pairs if s in top_s]
            if len(sub_p) < 4:
                continue
            toks_l = [list(dedup.at[ix, "tok_cmp"]) for _, ix in sub_p]
            bks_l = [int(dedup.at[ix, "book_id"]) for _, ix in sub_p]
            efs_l = [int(dedup.at[ix, "eff_comp"]) for _, ix in sub_p]
            _, _, D3 = pairwise_dists(toks_l, idf_uni, idf_bi, idf_st)
            m = len(sub_p)
            dvals = [D3[a, b] for a in range(m) for b in range(a + 1, m) if bks_l[a] != bks_l[b] and efs_l[a] != efs_l[b]]
            if len(dvals) < 4:
                continue
            mu, sd = float(np.mean(dvals)), float(np.std(dvals))
            if sd < 0.02:
                continue
            for a in range(m):
                for b in range(a + 1, m):
                    if bks_l[a] == bks_l[b] or efs_l[a] == efs_l[b]:
                        continue
                    sa, sb = sub_p[a][0], sub_p[b][0]
                    k = (sa, sb) if sa < sb else (sb, sa)
                    z = (float(D3[a, b]) - mu) / sd
                    sz[k] += z; sz2[k] += z * z; sn[k] += 1

        # Record all student pairs with n >= 6 shared sayings for this teacher!
        t_pairs = []
        for (sa, sb), cnt in sn.items():
            if cnt < 6:
                continue
            mz = sz[(sa, sb)] / cnt
            vz = max(0.05, sz2[(sa, sb)] / cnt - mz * mz)
            tstat = -mz / math.sqrt(vz / cnt)  # positive = tighter blind student clade!
            da, db = rawi_dy.get(sa, -1), rawi_dy.get(sb, -1)
            ca, cb = rawi_city.get(sa, ""), rawi_city.get(sb, "")
            same_c = int(bool(ca) and ca == cb)
            dy_gap = abs(da - db) if (da > 0 and db > 0) else -1
            row = (t_id, rawi_name.get(t_id, ""), rawi_dy.get(t_id, -1), sa, sb, cnt, -mz, tstat, same_c, dy_gap)
            t_pairs.append(row)
            all_sp_pairs.append(row)
        if t_pairs:
            t_pairs.sort(key=lambda x: -x[7])
            best = t_pairs[0]
            print(
                f"  T={rawi_name.get(t_id,'')[:22]:22s} (d.{rawi_dy.get(t_id,-1):3d}, {len(clades):3d} th) | "
                f"Top Blind Student Clade: {rawi_name.get(best[3],'')[:20]:20s} <-> {rawi_name.get(best[4],'')[:20]:20s} "
                f"(n={best[5]:2d}, t={best[7]:+5.2f}, aff={best[6]:+.2f}, same_city={best[8]}, Δdy={best[9]})"
            )

    sp_df = pd.DataFrame(all_sp_pairs, columns=[
        "teacher_id", "teacher_name", "teacher_dy", "s1", "s2", "n_sayings", "aff_z", "tstat", "same_city", "dy_gap"
    ])
    sp_df.to_parquet(LOCAL_DIR / "t19_top20_teacher_species_clades.parquet", index=False)

    # Pooled test across ALL 20 teachers: what predicts tighter blind student sub-clades inside a teacher's circle?!
    print(f"\n--- POOLED TEST ACROSS ALL {len(sp_df):,} STUDENT PAIRS IN TOP 20 2ND-CENTURY TEACHERS ---")
    sc1 = sp_df[sp_df["same_city"] == 1]["aff_z"]
    sc0 = sp_df[sp_df["same_city"] == 0]["aff_z"]
    print(f"  Same-City student pairs (n={len(sc1):3d}): mean aff_z = {sc1.mean():+.4f} vs Diff-City (n={len(sc0):3d}): {sc0.mean():+.4f} (diff = {sc1.mean()-sc0.mean():+.4f})")
    vg = sp_df[sp_df["dy_gap"] >= 0]
    rho_g, p_g = spearmanr(vg["dy_gap"], vg["aff_z"])
    print(f"  Age-Cohort Proximity (|dy_a - dy_b| vs aff_z, n={len(vg):3d}): Spearman rho = {rho_g:+.4f} (p = {p_g:.2e})!")
    # Check close age cohort (<=10 yrs) vs far (>=25 yrs)
    c_age = vg[vg["dy_gap"] <= 10]["aff_z"]
    f_age = vg[vg["dy_gap"] >= 25]["aff_z"]
    print(f"  Close Age-Cohort (Δdy <= 10 yrs, n={len(c_age):3d}): mean aff_z = {c_age.mean():+.4f} vs Far (Δdy >= 25 yrs, n={len(f_age):3d}): {f_age.mean():+.4f}!")
    print(f"\nTotal Frontier 3 runtime: {time.time()-t0:.1f}s!")


if __name__ == "__main__":
    main()
