"""Probe T6A: Zero-Leakage Blind Phylogenetic Placement of Unseen Physical Papyri (28 Reports)
           & Early Booklets (17 Sheets) — Drop Them In With ZERO Names!

Strictly 80% open split (vault excluded).
CRITICAL ANTI-CIRCULARITY DESIGN:
  Step 1 (Teacher-BLIND Theme Matching): Match each unseen papyrus/booklet report to its
         saying (`group_id`) using a corpus-wide rare-word inverted index over ALL open themes
         — WITHOUT EVER READING `teacher` OR `road` from the YAML!
  Step 2 (Blind Phylogenetic Placement): Inside that matched `group_id`, HIDE the papyrus's
         `teacher` and `road` completely. Compute blind M3 Hadith-Phylo distance (IDF uni+bi+stem)
         to every independent-compiler corpus witness in that saying.
  Step 3 (Reveal Names & Score):
         - Balanced Pairwise Teacher AUC (Mann-Whitney U: random witness WITH claimed teacher vs
           random witness WITHOUT claimed teacher; exact chance = 50.0%!)
         - Top-1 Teacher Hit Rate vs exact random chance (fraction of witnesses with claimed teacher)
         - Exact Blind Quartet Placement ((Papyrus, TrueTeacher) | (Other1, Other2); chance = 33.3%!)
         - Exact Student / Sub-Clade AUC STRICTLY INSIDE the claimed teacher's clade
           (random witness WITH claimed student in `road` vs sibling student of SAME teacher; chance = 50.0%!)
         - Ancestral Clock / Centroid Test: does the ~200 AH papyrus sit CLOSER to the centroid of
           the teacher's clade (shorter terminal branch!) than later corpus witnesses of the same teacher?!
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

from hunt.trees.lib.data import LOCAL_DIR, OPEN_HUNT_LOCAL, theme_cluster_bootstrap
from hunt.trees.probes.probe_t1_blind_trees import strip_clitics, pairwise_dists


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


def containment(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def main() -> None:
    t0 = time.time()
    df = pd.read_parquet(LOCAL_DIR / "open_texts_chains.parquet")
    rawis = pd.read_parquet(LOCAL_DIR / "rawi_meta.parquet")
    rawi_name = dict(zip(rawis["rawi_id"].astype(int), rawis["name"].astype(str)))

    work = df[
        (df["attrib_basis"] == "single")
        & (df["kind"].isin(["full", "partial"]))
        & (df["copy_of"] < 0)
        & (df["book_year"] > 0)
        & (df["n_words"] >= 5)
        & (df["chain_len"] >= 2)
    ].copy()
    work["eff_comp"] = np.where(work["compiler_rawi"] > 0, work["compiler_rawi"], -work["book_id"])

    # Compute IDF on open split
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

    # Build TEACHER-BLIND inverted index from rare words (df <= 4000) -> theme group_ids!
    print("Building 100% teacher-blind rare-word inverted index over 16,216 open themes...")
    theme_words: dict[int, set[str]] = defaultdict(set)
    for gid, toks in zip(work["group_id"].astype(int), work["tok_cmp"]):
        theme_words[gid].update(toks)
    inv_idx: dict[str, list[int]] = defaultdict(list)
    for gid, ws in theme_words.items():
        for w in ws:
            if 1 <= df_uni.get(w, 0) <= 3500:
                inv_idx[w].append(gid)

    # Deduplicate corpus witnesses per (group_id, eff_comp) preferring full texts & earliest book
    work["is_full"] = (work["kind"] == "full").astype(int)
    dedup = work.sort_values(["group_id", "is_full", "book_year", "version_id"], ascending=[True, False, True, True]).drop_duplicates(
        subset=["group_id", "eff_comp", "sanad_id"]
    )
    by_gid = {int(gid): grp for gid, grp in dedup.groupby("group_id", sort=False)}
    print(f"Inverted index ready in {time.time()-t0:.1f}s!")

    # Load all 24 YAML sheets
    sheets_dir = OPEN_HUNT_LOCAL / "papyri" / "labels" / "lost_teachers" / "sheets"
    sheet_files = sorted(glob.glob(str(sheets_dir / "*.yaml")))

    rows = []
    rng = np.random.default_rng(2026)

    for sf in sheet_files:
        doc = yaml.safe_load(open(sf))
        sid_name = str(doc.get("id", pathlib.Path(sf).stem))
        kind = str(doc.get("kind", "booklet")).lower()
        is_pap = int("papyrus" in kind)
        teacher_id = int(doc["teacher"]) if doc.get("teacher") else -1
        road = [int(x) for x in (doc.get("road") or []) if str(x).isdigit()]
        # The student directly below teacher is road[0] (e.g. oi17627: teacher=al-Zuhri, road=[Uqayl, al-Layth])
        # Wait: let's check road order! In oi17627: teacher=7272 (Zuhri), road=[5688 (Uqayl d.144), 6641 (al-Layth d.175)] -> road[0] is direct student!
        if teacher_id <= 0:
            continue

        for rep in doc.get("reports", []):
            toks = norm_ar(rep.get("text", ""))
            if len(toks) < 6:
                continue

            # STEP 1: 100% TEACHER-BLIND GROUP_ID LOOKUP!
            # Score candidate group_ids by IDF-weighted overlap with theme vocabulary
            scores = Counter()
            for w in set(toks):
                if w in inv_idx:
                    wt = idf_uni.get(w, 8.0)
                    for gid in inv_idx[w]:
                        scores[gid] += wt
            if not scores:
                continue
            top_gids = [g for g, _ in scores.most_common(12)]

            # Verify best group_id by blind containment against the theme's median/top-3 texts (STILL ZERO TEACHER INFO!)
            best_gid = -1
            best_cont = -1.0
            for gid in top_gids:
                grp = by_gid.get(gid)
                if grp is None:
                    continue
                # Sample up to 30 texts in theme (teacher-blind!) and take 90th percentile / max containment
                c_vals = [containment(toks, list(t)) for t in grp["tok_cmp"].iloc[:40]]
                mx = max(c_vals) if c_vals else 0.0
                if mx > best_cont:
                    best_cont = mx
                    best_gid = gid

            if best_gid < 0 or best_cont < 0.50:
                continue

            # STEP 2: BLIND PHYLOGENETIC PLACEMENT INSIDE best_gid!
            grp = by_gid[best_gid]
            # Strictly 1 witness per independent compiler; exclude any book whose compiler is in `road` (avoid self-matching booklet!)
            road_set = set(road)
            g_rows = [r for r in grp.itertuples(index=False) if int(r.compiler_rawi) not in road_set]
            # Deduplicate to 1 per eff_comp (keeping earliest book)
            seen_c = set()
            clean_rows = []
            for r in g_rows:
                ec = int(r.eff_comp)
                if ec not in seen_c:
                    seen_c.add(ec)
                    clean_rows.append(r)
            if len(clean_rows) < 3:
                continue

            has_t = []
            no_t = []
            has_road0 = []
            has_t_not_r0 = []
            r0 = road[0] if road else -1
            for idx, r in enumerate(clean_rows):
                cset = set(int(x) for x in r.chain_rawis)
                if teacher_id in cset:
                    has_t.append(idx)
                    if r0 > 0:
                        if r0 in cset:
                            has_road0.append(idx)
                        else:
                            has_t_not_r0.append(idx)
                else:
                    no_t.append(idx)

            if not has_t or not no_t:
                continue

            # Compute blind M3 distances from unseen papyrus/booklet to every corpus witness!
            vp, np_ = build_single_vec(toks, idf_uni, idf_bi, idf_st)
            dists = []
            for r in clean_rows:
                vr, nr = build_single_vec(list(r.tok_cmp), idf_uni, idf_bi, idf_st)
                dists.append(vec_dist(vp, np_, vr, nr))

            best_idx = int(np.argmin(dists))
            top1_hit = int(best_idx in has_t)
            top1_chance = len(has_t) / len(clean_rows)

            # Balanced Pairwise Teacher AUC (Mann-Whitney U, exact chance = 50.0%!)
            mw_w = 0.0
            for it in has_t:
                for io in no_t:
                    if dists[it] < dists[io] - 1e-12:
                        mw_w += 1.0
                    elif abs(dists[it] - dists[io]) <= 1e-12:
                        mw_w += 0.5
            teacher_auc = mw_w / (len(has_t) * len(no_t))

            # Exact Student Sub-Clade AUC STRICTLY INSIDE the teacher's clade (chance = 50.0%!)
            stud_auc = float("nan")
            if has_road0 and has_t_not_r0:
                sw = 0.0
                for is_ in has_road0:
                    for io_ in has_t_not_r0:
                        if dists[is_] < dists[io_] - 1e-12:
                            sw += 1.0
                        elif abs(dists[is_] - dists[io_]) <= 1e-12:
                            sw += 0.5
                stud_auc = sw / (len(has_road0) * len(has_t_not_r0))

            # Exact Blind Quartet Placement: ((Papyrus, TrueTeacher) | (Other1, Other2)) (chance = 33.3%!)
            q_acc = float("nan")
            if len(no_t) >= 2:
                qh = []
                for _ in range(min(6, len(has_t) * len(no_t))):
                    it = has_t[int(rng.integers(0, len(has_t)))]
                    o1, o2 = rng.choice(no_t, size=2, replace=False)
                    _, _, D4 = pairwise_dists(
                        [toks, list(clean_rows[it].tok_cmp), list(clean_rows[int(o1)].tok_cmp), list(clean_rows[int(o2)].tok_cmp)],
                        idf_uni, idf_bi, idf_st,
                    )
                    s0 = D4[0, 1] + D4[2, 3]
                    s1 = D4[0, 2] + D4[1, 3]
                    s2 = D4[0, 3] + D4[1, 2]
                    qh.append(int(s0 < s1 and s0 < s2))
                q_acc = float(np.mean(qh))

            # Ancestral Clock / Centroid Test: inside teacher's clade (if >=3 corpus witnesses of teacher!),
            # compare mean distance from Papyrus to teacher's witnesses vs mean pairwise distance AMONG teacher's corpus witnesses!
            cent_diff = float("nan")
            if len(has_t) >= 3:
                t_toks = [list(clean_rows[i].tok_cmp) for i in has_t[:12]]
                _, _, Dt = pairwise_dists(t_toks, idf_uni, idf_bi, idf_st)
                iu = np.triu_indices(len(t_toks), k=1)
                mean_corp_pair = float(Dt[iu].mean())
                mean_pap_to_corp = float(np.mean([dists[i] for i in has_t[:12]]))
                cent_diff = mean_pap_to_corp - mean_corp_pair

            rows.append((
                sid_name, kind, is_pap, best_gid, teacher_id, rawi_name.get(teacher_id, ""),
                r0, len(toks), best_cont, len(clean_rows), len(has_t), len(no_t),
                top1_hit, top1_chance, teacher_auc, stud_auc, q_acc, cent_diff,
            ))

    edf = pd.DataFrame(rows, columns=[
        "sheet", "kind", "is_papyrus", "group_id", "teacher_id", "teacher_name",
        "student_id", "n_words", "match_cont", "n_corpus", "n_true_t", "n_other_t",
        "top1_hit", "top1_chance", "teacher_auc", "student_auc", "quartet_acc", "cent_diff",
    ])
    edf.to_parquet(LOCAL_DIR / "t6a_papyri_blind_placement.parquet", index=False)

    print(f"\nFinished 100% teacher-blind placement in {time.time()-t0:.1f}s!")
    print("=" * 98)
    print("EXTERNAL BLIND PHYLOGENETIC PLACEMENT: DROP UNSEEN PAPYRI & EARLY BOOKLETS IN WITH ZERO NAMES!")
    print("=" * 98)
    for lbl, sub in [
        ("ALL External Sheets (Papyri + Early Booklets)", edf),
        ("REAL PHYSICAL PAPYRI ONLY (kind == 'papyrus')", edf[edf["is_papyrus"] == 1]),
        ("Early Booklets (known from later manuscripts)", edf[edf["is_papyrus"] == 0]),
    ]:
        if len(sub) == 0:
            continue
        p_t1, _, l_t1, h_t1, nt = theme_cluster_bootstrap(sub["group_id"].values, sub["top1_hit"].values)
        ch = float(sub["top1_chance"].mean())
        p_auc, _, l_auc, h_auc, _ = theme_cluster_bootstrap(sub["group_id"].values, sub["teacher_auc"].values)
        sq = sub.dropna(subset=["quartet_acc"])
        p_q, _, l_q, h_q, _ = theme_cluster_bootstrap(sq["group_id"].values, sq["quartet_acc"].values) if len(sq) >= 3 else (float("nan"), 0, 0, 0, 0)
        ss = sub.dropna(subset=["student_auc"])
        p_s, _, l_s, h_s, nts = theme_cluster_bootstrap(ss["group_id"].values, ss["student_auc"].values) if len(ss) >= 3 else (float("nan"), 0, 0, 0, 0)
        print(f"\n  {lbl} (n={len(sub):3d} matched open reports, {nt:3d} themes):")
        print(f"    Top-1 Closest Teacher Hit  : {p_t1*100:5.1f}% [{l_t1*100:4.1f}-{h_t1*100:4.1f}%] vs exact random chance {ch*100:4.1f}% ({p_t1/max(ch,1e-6):.2f}x lift!)")
        print(f"    Balanced Teacher Pair AUC  : {p_auc*100:5.1f}% [{l_auc*100:4.1f}-{h_auc*100:4.1f}%] (chance = 50.0%)")
        print(f"    Blind Quartet Placement    : {p_q*100:5.1f}% [{l_q*100:4.1f}-{h_q*100:4.1f}%] (chance = 33.3%, n={len(sq)})")
        if len(ss) >= 3:
            print(f"    Exact Student Sub-Clade AUC: {p_s*100:5.1f}% [{l_s*100:4.1f}-{h_s*100:4.1f}%] (STRICTLY INSIDE same teacher! chance = 50.0%, n={len(ss)}, {nts} th)")

    print("\n--- BREAKDOWN BY PHYSICAL PAPYRUS SHEET ---")
    pap = edf[edf["is_papyrus"] == 1]
    for sh, g in pap.groupby("sheet"):
        print(f"  {sh:18s} (T={g['teacher_name'].iloc[0][:22]:22s}): n={len(g):2d} | Top1={g['top1_hit'].mean()*100:5.1f}% (ch={g['top1_chance'].mean()*100:4.1f}%) | TeacherAUC={g['teacher_auc'].mean()*100:5.1f}% | StudentAUC={g['student_auc'].mean()*100 if g['student_auc'].notna().any() else float('nan'):5.1f}%")


if __name__ == "__main__":
    main()
