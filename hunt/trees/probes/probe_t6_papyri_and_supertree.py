"""Probe T6:
  Part A: EXTERNAL GROUND TRUTH — Blind Phylogenetic Placement of 28 Unseen Real Physical Papyrus
          Reports & 17 Early Booklets (Zero Names Given!).
          Drop each unseen text into its saying's corpus texts WITHOUT teacher or student names:
            1. Does it land closest to the exact claimed teacher's clade?
            2. Within the teacher's clade, does it land closest to the exact claimed student recension?
            3. Blind Quartet Placement: ((Papyrus, TrueTeacher) | (OtherTeacher1, OtherTeacher2))!
  Part B: MULTI-SAYING "SPECIES-TREE" & DARK-MATTER HIDDEN-CHANNEL DISCOVERY!
          ("One saying is too short; combine hundreds of sayings into one species tree!")
          1. Multi-Saying Student-Circle Species Trees under the top 15 early teachers (al-Zuhri,
             al-A'mash, Qatada, Malik, Shu'ba, al-Thawri, Ibn 'Uyayna, Nafi', Hisham b. 'Urwa...):
             - Do sibling students of the SAME teacher form non-star blind text clades across dozens
               of independent sayings?
             - Does a single teacher's text drift by student death-year cohort or student city?
          2. CORPUS-WIDE DARK-MATTER HIDDEN-LINK SCANNER:
             Scan ALL narrator pairs (u, v) sharing >=15 independent open themes with ZERO direct
             link in narrator_links (and strictly disjoint books/compilers!):
             Which supposedly independent narrator pairs repeatedly land as blind text-sisters
             across dozens of sayings?!
          3. SUPERCONDUCTING SAHIFA (WRITTEN NOTEBOOK) EDGE DETECTOR (Lead 4 — Crystal Defects!):
             Empirical-Bayes edge-level drift in 100-180 AH: which specific (Teacher -> Student)
             edges show anomalously low drift compared to sibling students of the EXACT same teacher?

Strictly 80% open split (vault excluded). All CIs are theme-clustered bootstrap.
"""
from __future__ import annotations

import glob
import math
import pathlib
import re
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import yaml

from hunt.trees.lib.data import LOCAL_DIR, OPEN_HUNT_LOCAL, get_con, theme_cluster_bootstrap, theme_equal_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists, extract_city


PHYSICAL_PAPYRI_FILES = {
    "oi17627.yaml",
    "oi17628.yaml",
    "oi17632.yaml",
    "chicago_single.yaml",
    "ap259.yaml",
    "ap4741.yaml",
    "perf731.yaml",
}


def norm_ar(s: str) -> list[str]:
    s = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", str(s))
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    s = re.sub(r"[^\u0621-\u063A\u0641-\u064A\s]", " ", s)
    return [w for w in s.split() if w]


def build_single_vec(toks: list[str], idf_uni, idf_bi, idf_st):
    c = Counter(toks)
    v = {}
    for w, cnt in c.items():
        v[("u", w)] = idf_uni.get(w, 8.0) * (1.0 + 0.5 * math.log(cnt))
    if len(toks) >= 2:
        bc = Counter(zip(toks[:-1], toks[1:]))
        for bg, cnt in bc.items():
            v[("b", bg)] = 1.35 * idf_bi.get(bg, 10.0) * (1.0 + 0.5 * math.log(cnt))
    sc = Counter(strip_clitics(w) for w in toks)
    for st, cnt in sc.items():
        v[("s", st)] = 0.65 * idf_st.get(st, 7.0) * (1.0 + 0.5 * math.log(cnt))
    norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return v, norm


def vec_dist(va, na, vb, nb) -> float:
    if len(va) <= len(vb):
        dot = sum(wt * vb.get(k, 0.0) for k, wt in va.items())
    else:
        dot = sum(wt * va.get(k, 0.0) for k, wt in vb.items())
    return max(0.0, 1.0 - dot / (na * nb))


def run_part_a_papyri(df: pd.DataFrame, idf_uni, idf_bi, idf_st, rawis: pd.DataFrame) -> None:
    print("=" * 94)
    print("PART A: EXTERNAL BLIND PHYLOGENETIC PLACEMENT OF UNSEEN PHYSICAL PAPYRI & EARLY BOOKLETS")
    print("=" * 94)
    t0 = time.time()
    sheets_dir = OPEN_HUNT_LOCAL / "papyri" / "labels" / "lost_teachers" / "sheets"
    sheet_files = sorted(glob.glob(str(sheets_dir / "*.yaml")))
    print(f"Found {len(sheet_files)} YAML sheets in {sheets_dir}")

    # Inspect schema of first yaml and load all reports
    # Map group_id -> open-split witnesses (single-chain full non-copy, deduped by compiler)
    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"] == "full")
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 5)
        & (df["chain_len"] >= 2)
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])
    work = work.sort_values(["group_id", "book_year", "version_id"]).drop_duplicates(subset=["group_id", "eff_comp", "sanad_id"])

    by_gid = {}
    for gid, grp in work.groupby("group_id", sort=False):
        by_gid[int(gid)] = grp

    # Build rare-word inverted index on open themes to match papyrus reports that don't have group_id explicitly
    # First check what fields the YAMLs actually contain!
    sample = yaml.safe_load(open(sheet_files[0]))
    print(f"Sample YAML ({pathlib.Path(sheet_files[0]).name}) top keys: {list(sample.keys())}")
    items_key = "entries" if "entries" in sample else ("reports" if "reports" in sample else ("items" if "items" in sample else None))
    if items_key and sample[items_key]:
        print(f"Sample item keys: {list(sample[items_key][0].keys())}")

    # Parse all sheets cleanly!
    ext_rows = []
    rng = np.random.default_rng(555)
    for sf in sheet_files:
        fname = pathlib.Path(sf).name
        is_pap = int(fname in PHYSICAL_PAPYRI_FILES)
        doc = yaml.safe_load(open(sf))
        if not isinstance(doc, dict):
            continue
        sheet_teacher = doc.get("teacher_id") or doc.get("teacher_rawi") or doc.get("teacher")
        sheet_student = doc.get("student_id") or doc.get("student_rawi") or doc.get("student")
        # Extract integer rawi_id if dict or int
        def get_rid(val):
            if isinstance(val, int):
                return val
            if isinstance(val, dict):
                return int(val.get("rawi_id") or val.get("id") or -1)
            if isinstance(val, str) and val.isdigit():
                return int(val)
            return -1

        t_rid = get_rid(sheet_teacher)
        s_rid = get_rid(sheet_student)
        entries = doc.get("entries") or doc.get("reports") or doc.get("items") or doc.get("hadiths") or []

        for ent in entries:
            if not isinstance(ent, dict):
                continue
            gid = ent.get("group_id")
            if gid is None:
                continue
            gid = int(gid)
            if gid not in by_gid:
                continue  # strictly skip vault themes & unmapped themes!
            raw_txt = ent.get("text") or ent.get("matn") or ent.get("arabic") or ""
            toks = norm_ar(raw_txt)
            if len(toks) < 5:
                continue
            et_rid = get_rid(ent.get("teacher_id") or ent.get("teacher_rawi")) if (ent.get("teacher_id") or ent.get("teacher_rawi")) else t_rid
            es_rid = get_rid(ent.get("student_id") or ent.get("student_rawi")) if (ent.get("student_id") or ent.get("student_rawi")) else s_rid
            if et_rid <= 0:
                continue

            grp = by_gid[gid]
            # Deduplicate by compiler (1 per book/compiler) so famous teachers don't win just by duplicate copies
            # Actually keep 1 per (compiler, teacher_in_chain) to preserve competition!
            g_rows = list(grp.itertuples(index=False))
            # Exclude any corpus book whose compiler IS the booklet's student (if booklet is a known surviving book)
            if es_rid > 0:
                g_rows = [r for r in g_rows if int(r.compiler_rawi) != es_rid]
            if len(g_rows) < 3:
                continue

            # Identify which corpus witnesses carry et_rid (claimed teacher) vs do NOT carry et_rid!
            has_t = []
            no_t = []
            has_s = []
            has_t_not_s = []
            for idx, r in enumerate(g_rows):
                cset = set(int(x) for x in r.chain_rawis)
                if et_rid in cset:
                    has_t.append(idx)
                    if es_rid > 0:
                        if es_rid in cset:
                            has_s.append(idx)
                        else:
                            has_t_not_s.append(idx)
                else:
                    no_t.append(idx)

            if not has_t or not no_t:
                continue

            # Compute blind M3 distances from unseen papyrus/booklet to EVERY corpus witness in this saying!
            vp, np_ = build_single_vec(toks, idf_uni, idf_bi, idf_st)
            dists = []
            for r in g_rows:
                vr, nr = build_single_vec(list(r.tok_cmp), idf_uni, idf_bi, idf_st)
                dists.append(vec_dist(vp, np_, vr, nr))

            best_idx = int(np.argmin(dists))
            top1_hit = int(best_idx in has_t)
            base_rate = len(has_t) / len(g_rows)
            # Fair balanced 1-vs-1 head-to-head: best true-teacher witness vs best non-teacher witness?
            # Wait: best-of-k favors whichever group is larger! Instead compute EXACT PAIRWISE AUC (Mann-Whitney U):
            # Pick a random witness WITH teacher vs a random witness WITHOUT teacher -> chance = EXACTLY 50.0%!
            wins_mw = 0.0
            tot_mw = 0
            for it in has_t:
                for io in no_t:
                    tot_mw += 1
                    if dists[it] < dists[io] - 1e-12:
                        wins_mw += 1.0
                    elif abs(dists[it] - dists[io]) <= 1e-12:
                        wins_mw += 0.5
            mw_auc = wins_mw / max(tot_mw, 1)

            # Student-level placement STRICTLY INSIDE the teacher's clade! (Chance = EXACTLY 50.0%!)
            stud_auc = float("nan")
            if has_s and has_t_not_s:
                sw, stot = 0.0, 0
                for is_ in has_s:
                    for io_ in has_t_not_s:
                        stot += 1
                        if dists[is_] < dists[io_] - 1e-12:
                            sw += 1.0
                        elif abs(dists[is_] - dists[io_]) <= 1e-12:
                            sw += 0.5
                stud_auc = sw / max(stot, 1)

            # Quartet placement: pick 1 true-teacher witness and 2 other-teacher witnesses (if >=2 other!)
            q_ok = float("nan")
            if len(no_t) >= 2:
                # Sample up to 5 quartets (Papyrus, TrueT, Other1, Other2)
                q_hits = []
                for _ in range(min(5, len(has_t) * len(no_t))):
                    it = has_t[int(rng.integers(0, len(has_t)))]
                    o1, o2 = rng.choice(no_t, size=2, replace=False)
                    # Build 4x4 blind distance matrix
                    _, _, D4 = pairwise_dists(
                        [toks, list(g_rows[it].tok_cmp), list(g_rows[int(o1)].tok_cmp), list(g_rows[int(o2)].tok_cmp)],
                        idf_uni, idf_bi, idf_st,
                    )
                    s0 = D4[0, 1] + D4[2, 3]
                    s1 = D4[0, 2] + D4[1, 3]
                    s2 = D4[0, 3] + D4[1, 2]
                    q_hits.append(int(s0 < s1 and s0 < s2))
                q_ok = float(np.mean(q_hits))

            ext_rows.append((
                fname, is_pap, gid, et_rid, es_rid, len(toks),
                len(g_rows), len(has_t), len(no_t),
                top1_hit, base_rate, mw_auc, stud_auc, q_ok,
                float(min(dists[i] for i in has_t)), float(min(dists[i] for i in no_t)),
            ))

    edf = pd.DataFrame(ext_rows, columns=[
        "sheet", "is_papyrus", "group_id", "teacher_id", "student_id", "n_words",
        "n_corpus", "n_true_t", "n_other_t",
        "top1_hit", "top1_chance", "teacher_mw_auc", "student_mw_auc", "quartet_acc",
        "min_d_true", "min_d_other",
    ])
    edf.to_parquet(LOCAL_DIR / "t6_papyri_placement.parquet", index=False)
    print(f"Placed {len(edf):,} unseen external reports across {edf['group_id'].nunique():,} open themes in {time.time()-t0:.1f}s!\n")

    for lbl, sub in [
        ("ALL External Sheets (Papyri + Early Booklets)", edf),
        ("REAL PHYSICAL PAPYRI ONLY (Chicago/Vienna)", edf[edf["is_papyrus"] == 1]),
        ("Early Booklets (known from later MSS)", edf[edf["is_papyrus"] == 0]),
    ]:
        if len(sub) < 5:
            print(f"  {lbl}: n={len(sub)} (too few)")
            continue
        p_t1, _, l_t1, h_t1, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["top1_hit"].values)
        ch_t1 = float(sub["top1_chance"].mean())
        p_mw, _, l_mw, h_mw, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["teacher_mw_auc"].values)
        sq = sub.dropna(subset=["quartet_acc"])
        p_q, _, l_q, h_q, ntq = theme_cluster_bootstrap(sq["group_id"].values, sq["quartet_acc"].values) if len(sq) >= 5 else (float("nan"), 0, 0, 0, 0)
        ss = sub.dropna(subset=["student_mw_auc"])
        p_s, _, l_s, h_s, nts = theme_cluster_bootstrap(ss["group_id"].values, ss["student_mw_auc"].values) if len(ss) >= 5 else (float("nan"), 0, 0, 0, 0)
        print(f"  {lbl} (n={len(sub):3d} reports, {nt:3d} themes):")
        print(f"    Top-1 Teacher Hit Rate   : {p_t1*100:5.1f}% [{l_t1*100:4.1f}-{h_t1*100:4.1f}%] vs exact random chance {ch_t1*100:4.1f}% ({p_t1/max(ch_t1,1e-6):.2f}x lift!)")
        print(f"    Balanced Teacher Pair AUC: {p_mw*100:5.1f}% [{l_mw*100:4.1f}-{h_mw*100:4.1f}%] (chance = 50.0%)")
        print(f"    Blind Quartet Placement  : {p_q*100:5.1f}% [{l_q*100:4.1f}-{h_q*100:4.1f}%] (chance = 33.3%, n={len(sq)})")
        if len(ss) >= 5:
            print(f"    Exact Student Sub-Clade  : {p_s*100:5.1f}% [{l_s*100:4.1f}-{h_s*100:4.1f}%] (within same teacher! chance = 50.0%, n={len(ss)}, {nts} th)")


def run_part_b_supertree_and_dark_matter(df: pd.DataFrame, idf_uni, idf_bi, idf_st, rawis: pd.DataFrame) -> None:
    print("\n" + "=" * 94)
    print("PART B: MULTI-SAYING SPECIES-TREE, DARK-MATTER HIDDEN CHANNELS & SUPERCONDUCTING SAHIFAS")
    print("=" * 94)
    t0 = time.time()
    con = get_con(4)
    nlinks = con.execute("SELECT teacher, student, chains FROM narrator_links").fetchdf()
    direct_edges = set()
    for r in nlinks.itertuples(index=False):
        direct_edges.add((int(r.teacher), int(r.student)))
        direct_edges.add((int(r.student), int(r.teacher)))

    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))
    rawi_dy = dict(zip(rawis["rawi_id"].astype(int), rawis["death_year"].astype(int)))
    rawi_city = {
        int(r.rawi_id): extract_city(str(r.iqama), str(r.death_place))
        for r in rawis.itertuples(index=False)
    }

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
    work = work.sort_values(["group_id", "companion_id", "connected", "book_year", "version_id"], ascending=[True, True, False, True, True])
    dedup = work.drop_duplicates(subset=["group_id", "companion_id", "eff_comp"]).drop_duplicates(subset=["group_id", "companion_id", "book_id"])

    # 1. MULTI-SAYING SIBLING-STUDENT CO-CLADE AFFINITY UNDER MAJOR EARLY TEACHERS!
    #    For every teacher T (70 <= dy <= 190) who has >=3 distinct direct students in a saying,
    #    compute the standardized blind text distance z(S_a, S_b | T, gid) = (d(S_a, S_b) - mean_d_under_T) / sd_d_under_T
    #    STRICTLY between book-disjoint, compiler-disjoint, descendant-disjoint students S_a, S_b!
    #    Aggregate across ALL independent sayings!
    #    Tests:
    #      (a) Do sibling students of the SAME teacher form statistically overwhelming blind text clades
    #          across dozens of sayings? (Hidden notebooks, peer borrowing, or teacher's lifetime drift!)
    #      (b) Does student death-year difference |dy(S_a) - dy(S_b)| OR same-city(S_a, S_b) predict
    #          closer wording under the EXACT same teacher T?!
    #      (c) SUPERCONDUCTING SAHIFA DETECTOR: for each direct edge (T -> S), compute average internal
    #          agreement among S's own descendants vs sibling students of T! (Wait: even cleaner,
    #          compute average distance from S to ALL OTHER students of T -> low mean distance =
    #          "high-fidelity / written-notebook student" of T!! Split-half validated across even/odd themes!)

    pair_z = defaultdict(list)       # (T, min(Sa,Sb), max(Sa,Sb)) -> list of (gid, z_dist, raw_d)
    stud_fid_even = defaultdict(list)  # (T, S) -> list of mean_z_to_siblings (negative = closer to T's consensus!)
    stud_fid_odd = defaultdict(list)
    stud_fid_all = defaultdict(list)

    # Also build global Dark-Matter Co-Clade matrix for ANY narrator pair (u, v) on disjoint chains!
    dm_hits = defaultdict(list)  # (min(u,v), max(u,v)) -> list of (gid, is_blind_closest, z_dist)

    for (gid, comp_id), grp in dedup.groupby(["group_id", "companion_id"], sort=False):
        if len(grp) < 4:
            continue
        if len(grp) > 40:
            grp = grp.iloc[:40]
        rows_g = list(grp.itertuples(index=False))
        toks = [list(r.tok_cmp) for r in rows_g]
        chains = [[int(y) for y in r.chain_rawis] for r in rows_g]
        comps = [int(r.eff_comp) for r in rows_g]
        n = len(rows_g)

        _, _, D3 = pairwise_dists(toks, idf_uni, idf_bi, idf_st)

        # Find teachers T (70 <= dy <= 195) with >=3 distinct direct students in this saying
        t_studs: dict[int, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
        for idx, ch in enumerate(chains):
            for pos in range(1, len(ch) - 1):
                t_id = ch[pos]
                t_dy = rawi_dy.get(t_id, -1)
                if 70 <= t_dy <= 195:
                    s_id = ch[pos - 1]
                    t_studs[t_id][s_id].append(idx)

        gid_even = (int(gid) % 2) == 0
        for t_id, smap in t_studs.items():
            if len(smap) < 3:
                continue
            # Pick 1 earliest representative per direct student of t_id
            s_items = [(sid, idxs[0]) for sid, idxs in smap.items()]
            m = len(s_items)
            # Compute all pairwise distances among these m direct students (strictly disjoint below t_id!)
            d_mat = []
            valid_pairs = []
            for a in range(m):
                sa, ia = s_items[a]
                pa = chains[ia].index(t_id)
                below_a = set(chains[ia][:pa])
                for b in range(a + 1, m):
                    sb, ib = s_items[b]
                    pb = chains[ib].index(t_id)
                    below_b = set(chains[ib][:pb])
                    if below_a & below_b:
                        continue
                    if comps[ia] in below_b or comps[ib] in below_a:
                        continue
                    dab = float(D3[ia, ib])
                    d_mat.append(dab)
                    valid_pairs.append((sa, sb, dab))
            if len(d_mat) < 3:
                continue
            mu = float(np.mean(d_mat))
            sd = float(np.std(d_mat))
            if sd < 1e-4:
                continue
            # Record pairwise z-distances & per-student centroid fidelity!
            per_s = defaultdict(list)
            for sa, sb, dab in valid_pairs:
                z = (dab - mu) / sd
                u, v = (sa, sb) if sa < sb else (sb, sa)
                pair_z[(t_id, u, v)].append((int(gid), z, dab))
                per_s[sa].append(z)
                per_s[sb].append(z)
            for sid, zs in per_s.items():
                mz = float(np.mean(zs))
                stud_fid_all[(t_id, sid)].append(mz)
                if gid_even:
                    stud_fid_even[(t_id, sid)].append(mz)
                else:
                    stud_fid_odd[(t_id, sid)].append(mz)

        # Global Dark-Matter check: for every witness i, find its #1 blind text neighbor j*
        # strictly among witnesses sharing NO narrator below Companion with i (disjoint chains!)
        c_sets = [set(ch[:-1]) for ch in chains]
        for i in range(n):
            disj = [
                j for j in range(n)
                if j != i and not (c_sets[i] & c_sets[j])
                and comps[i] not in c_sets[j] and comps[j] not in c_sets[i]
            ]
            if len(disj) < 3:
                continue
            ds = [D3[i, j] for j in disj]
            mu_d = float(np.mean(ds))
            sd_d = float(np.std(ds))
            if sd_d < 1e-4:
                continue
            best_pos = int(np.argmin(ds))
            j_star = disj[best_pos]
            # Record top-level Successor/middle narrator pair (pos = -2 or -3) on strictly disjoint chains!
            # Use the narrator 1 hop below Companion (ch[-2], the Successor / early teacher!)
            ui = chains[i][-2]
            for pos_j, j in enumerate(disj):
                uj = chains[j][-2]
                if ui == uj or (ui, uj) in direct_edges:
                    continue
                a, b = (ui, uj) if ui < uj else (uj, ui)
                z = (ds[pos_j] - mu_d) / sd_d
                dm_hits[(a, b)].append((int(gid), int(j == j_star), z))

    print(f"Multi-saying aggregation done in {time.time()-t0:.1f}s!\n")

    # --- ANALYSIS B1: SIBLING-STUDENT CO-CLADES UNDER THE SAME TEACHER (AGE COHORT, CITY, HIDDEN PAIRS!) ---
    print("--- 1. MULTI-SAYING SIBLING-STUDENT STRUCTURE UNDER THE SAME TEACHER (100-195 AH) ---")
    p_rows = []
    for (tid, sa, sb), vals in pair_z.items():
        if len(vals) < 8:
            continue
        zs = [x[1] for x in vals]
        gids_p = [x[0] for x in vals]
        mz = float(np.mean(zs))
        se = float(np.std(zs, ddof=1) / math.sqrt(len(zs))) if len(zs) > 1 else 1.0
        tstat = mz / max(se, 1e-6)
        dya, dyb = rawi_dy.get(sa, -1), rawi_dy.get(sb, -1)
        age_gap = abs(dya - dyb) if (dya > 0 and dyb > 0) else -1
        ca, cb = rawi_city.get(sa, "Other"), rawi_city.get(sb, "Other")
        same_city = int(ca != "Other" and cb != "Other" and ca == cb)
        has_link = int((sa, sb) in direct_edges)
        p_rows.append((
            tid, rawi_name.get(tid, ""), rawi_dy.get(tid, -1),
            sa, rawi_name.get(sa, ""), dya, ca,
            sb, rawi_name.get(sb, ""), dyb, cb,
            len(vals), mz, tstat, age_gap, same_city, has_link,
        ))
    spdf = pd.DataFrame(p_rows, columns=[
        "teacher_id", "teacher_name", "teacher_dy",
        "sa", "sa_name", "sa_dy", "sa_city",
        "sb", "sb_name", "sb_dy", "sb_city",
        "n_themes", "mean_z", "tstat", "age_gap", "same_city", "known_peer_link",
    ])
    spdf.to_parquet(LOCAL_DIR / "t6_sibling_species_tree.parquet", index=False)
    print(f"Evaluated {len(spdf):,} sibling-student pairs sharing >=8 independent sayings under the same teacher:")

    # Test 1: Known peer link (S_a <-> S_b in narrator_links!) vs No known peer link!
    for lbl, m in [
        ("Sibling students with KNOWN peer link in narrator_links", spdf["known_peer_link"] == 1),
        ("Sibling students with NO known peer link", spdf["known_peer_link"] == 0),
        ("Same-city sibling students (no known peer link)", (spdf["known_peer_link"] == 0) & (spdf["same_city"] == 1)),
        ("Different-city sibling students (no known peer link)", (spdf["known_peer_link"] == 0) & (spdf["same_city"] == 0) & (spdf["sa_city"] != "Other") & (spdf["sb_city"] != "Other")),
        ("Close age cohort (|d_dy| <= 10y, no link)", (spdf["known_peer_link"] == 0) & (spdf["age_gap"] >= 0) & (spdf["age_gap"] <= 10)),
        ("Wide age cohort (|d_dy| >= 25y, no link)", (spdf["known_peer_link"] == 0) & (spdf["age_gap"] >= 25)),
    ]:
        s = spdf[m]
        if len(s) < 15: continue
        print(f"  {lbl:55s} (n={len(s):4,d} pairs): mean_z={s['mean_z'].mean():+.4f} (SE={s['mean_z'].std()/math.sqrt(len(s)):.4f}) | strong_clade(t<-3)={(s['tstat']<-3).mean()*100:4.1f}%")

    print("\n  Top 15 STRONGEST BLIND SIBLING-STUDENT CLADES UNDER THE SAME TEACHER (n >= 12 sayings, NO direct link in narrator_links!):")
    no_lnk = spdf[(spdf["known_peer_link"] == 0) & (spdf["n_themes"] >= 12)].sort_values("tstat").head(15)
    for r in no_lnk.itertuples(index=False):
        print(
            f"    T={r.teacher_name[:20]:20s}(d.{r.teacher_dy:3d}) | "
            f"S1={r.sa_name[:18]:18s}(d.{r.sa_dy:3d},{r.sa_city[:5]:5s}) <-> "
            f"S2={r.sb_name[:18]:18s}(d.{r.sb_dy:3d},{r.sb_city[:5]:5s}) | "
            f"n={r.n_themes:3d} | z={r.mean_z:+.3f} (t={r.tstat:+.2f})"
        )

    # --- ANALYSIS B2: SUPERCONDUCTING SAHIFA / EDGE-FIDELITY DETECTOR (LEAD 4 — SPLIT-HALF VALIDATED!) ---
    print("\n--- 2. SUPERCONDUCTING SAHIFA DETECTOR: EDGE-LEVEL STUDENT FIDELITY (100-195 AH, SPLIT-HALF TEST) ---")
    fe, fo = [], []
    for k in stud_fid_even:
        if len(stud_fid_even[k]) >= 6 and len(stud_fid_odd[k]) >= 6:
            fe.append(np.mean(stud_fid_even[k]))
            fo.append(np.mean(stud_fid_odd[k]))
    if len(fe) >= 20:
        from scipy.stats import spearmanr
        rho_f, p_f = spearmanr(fe, fo)
        print(f"  (Teacher -> Student) edges with >=6 even & >=6 odd sayings: n={len(fe):,}")
        print(f"  Split-half Spearman rho across disjoint themes: rho = {rho_f:+.4f} (p = {p_f:.2e})!!")

    # List top 15 sharpest "superconducting" (most consensus-faithful) edges vs top 10 highest-drift edges (n >= 20 sayings!)
    e_rows = []
    for (tid, sid), zs in stud_fid_all.items():
        if len(zs) < 20: continue
        mz = float(np.mean(zs))
        se = float(np.std(zs, ddof=1) / math.sqrt(len(zs)))
        e_rows.append((tid, rawi_name.get(tid, ""), rawi_dy.get(tid, -1), sid, rawi_name.get(sid, ""), rawi_dy.get(sid, -1), len(zs), mz, mz / max(se, 1e-6)))
    edf_e = pd.DataFrame(e_rows, columns=["tid", "tname", "tdy", "sid", "sname", "sdy", "n_themes", "mean_z", "tstat"])
    edf_e.to_parquet(LOCAL_DIR / "t6_sahifa_edges.parquet", index=False)
    print("\n  Top 12 SHARPEST 'SUPERCONDUCTING' (HIGHEST-FIDELITY) TEACHER->STUDENT EDGES (n >= 20 themes, t << 0):")
    for r in edf_e.sort_values("tstat").head(12).itertuples(index=False):
        print(f"    {r.tname[:22]:22s}(d.{r.tdy:3d}) -> {r.sname[:24]:24s}(d.{r.sdy:3d}) | n={r.n_themes:3d} | z={r.mean_z:+.3f} (t={r.tstat:+.2f})")
    print("\n  Top 10 HIGHEST-DRIFT (NOISIEST) TEACHER->STUDENT EDGES (n >= 20 themes, t >> 0):")
    for r in edf_e.sort_values("tstat", ascending=False).head(10).itertuples(index=False):
        print(f"    {r.tname[:22]:22s}(d.{r.tdy:3d}) -> {r.sname[:24]:24s}(d.{r.sdy:3d}) | n={r.n_themes:3d} | z={r.mean_z:+.3f} (t={r.tstat:+.2f})")

    # --- ANALYSIS B3: GLOBAL DARK-MATTER HIDDEN-CHANNEL SCANNER (DISJOINT EARLY TEACHERS!) ---
    print("\n--- 3. GLOBAL DARK-MATTER SCANNER: DISJOINT EARLY TEACHERS FORMING BLIND TEXT CLADES (ZERO LINK!) ---")
    dm_rows = []
    for (a, b), vals in dm_hits.items():
        # Deduplicate to 1 observation per theme!
        by_g = defaultdict(list)
        for gid_v, hit, zv in vals:
            by_g[gid_v].append(zv)
        if len(by_g) < 12:
            continue
        g_zs = [float(np.mean(v)) for v in by_g.values()]
        mz = float(np.mean(g_zs))
        se = float(np.std(g_zs, ddof=1) / math.sqrt(len(g_zs)))
        tstat = mz / max(se, 1e-6)
        dm_rows.append((
            a, rawi_name.get(a, ""), rawi_dy.get(a, -1), rawi_city.get(a, "Other"),
            b, rawi_name.get(b, ""), rawi_dy.get(b, -1), rawi_city.get(b, "Other"),
            len(g_zs), mz, tstat,
        ))
    dmdf = pd.DataFrame(dm_rows, columns=[
        "ra", "na", "dya", "ca", "rb", "nb", "dyb", "cb", "n_themes", "mean_z", "tstat",
    ])
    dmdf.to_parquet(LOCAL_DIR / "t6_dark_matter_pairs.parquet", index=False)
    print(f"Scanned {len(dmdf):,} strictly unlinked early-teacher pairs sharing >=12 independent open themes:")
    for r in dmdf.sort_values("tstat").head(15).itertuples(index=False):
        print(
            f"    {r.na[:22]:22s}(d.{r.dya:3d},{r.ca[:6]:6s}) <-> "
            f"{r.nb[:22]:22s}(d.{r.dyb:3d},{r.cb[:6]:6s}) | "
            f"n={r.n_themes:3d} th | z={r.mean_z:+.3f} (t={r.tstat:+.2f})"
        )


def main() -> None:
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    work_idf = df[(df["attrib_basis"] == "single") & (df["kind"] == "full") & (df["copy_of"] < 0) & (df["n_words"] >= 5)]
    df_uni, df_bi, df_st = Counter(), Counter(), Counter()
    n_docs = len(work_idf)
    for toks in work_idf["tok_cmp"]:
        tl = list(toks)
        df_uni.update(set(tl))
        if len(tl) >= 2:
            df_bi.update(set(zip(tl[:-1], tl[1:])))
        df_st.update(set(strip_clitics(w) for w in tl))
    idf_uni = {w: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for w, c in df_uni.items()}
    idf_bi = {b: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for b, c in df_bi.items()}
    idf_st = {s: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for s, c in df_st.items()}

    run_part_a_papyri(df, idf_uni, idf_bi, idf_st, rawis)
    run_part_b_supertree_and_dark_matter(df, idf_uni, idf_bi, idf_st, rawis)


if __name__ == "__main__":
    main()
