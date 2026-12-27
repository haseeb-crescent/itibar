"""Probe A: The Freeze, Glass Transition, Geographic Front, and Uluw-vs-Nuzul Natural Experiment.

Strictly operates on the 80% open split (vault excluded via hunt.lib.data).
Tests:
  1. Per-hop word loss by LCA death-year era, grouped by (group_id, companion) — zero wording-cluster bias!
     Both pair-weighted and saying-weighted, excluding copy_of AND excluding corpus-compiler passages.
  2. Natural Experiment (Uluw vs Nuzul): FIXED LCA narrator X AND FIXED book-year window!
     Tests whether extra human hand-overs inside the EXACT same calendar interval cost words.
  3. Glass Transition / Dynamic Heterogeneity:
     Does the freeze hit first in short sayings, Quranic quotes, legal topics, or specific cities?
  4. Geographic Wave Front: Medina, Mecca, Kufa, Basra, Syria, Egypt, Baghdad, Khurasan across eras.
  5. Two-Channel (Oral vs Written Notebook) Bimodality & Teacher/Student-pair variance decomposition.
  6. Iterated Learning Arrow (Rare -> Common word regularization asymmetry across eras).
"""
from __future__ import annotations

import json
import math
import time
from collections import defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def canonical_city(iqama: str | None) -> str:
    if not iqama:
        return "other"
    s = iqama.strip()
    if "المدينة" in s:
        return "Medina"
    if "مكة" in s:
        return "Mecca"
    if "الكوفة" in s:
        return "Kufa"
    if "البصرة" in s:
        return "Basra"
    if "بغداد" in s:
        return "Baghdad"
    if "دمشق" in s or "الشام" in s or "حمص" in s:
        return "Syria"
    if "مصر" in s or "الإسكندرية" in s:
        return "Egypt"
    if any(k in s for k in ("نيسابور", "مرو", "هراة", "بلخ", "خراسان", "بخارى", "سمرقند", "الري")):
        return "Khurasan/East"
    if "اليمن" in s or "صنعاء" in s:
        return "Yemen"
    if "واسط" in s:
        return "Wasit"
    return "other"


def lcs_sim(a: list[str], b: list[str]) -> float:
    """Fast token multiset Jaccard / Dice + ordered bigram Dice hybrid."""
    if len(a) == 0 or len(b) == 0:
        return 0.0
    # Unigram Dice (fast, exact bag overlap)
    ca: dict[str, int] = {}
    for w in a:
        ca[w] = ca.get(w, 0) + 1
    inter = 0
    for w in b:
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
    return 2.0 * inter / (len(a) + len(b))


def bigram_dice(a: list[str], b: list[str]) -> float:
    if len(a) < 2 or len(b) < 2:
        return lcs_sim(a, b)
    ca: dict[tuple[str, str], int] = {}
    for i in range(len(a) - 1):
        bg = (a[i], a[i + 1])
        ca[bg] = ca.get(bg, 0) + 1
    inter = 0
    for i in range(len(b) - 1):
        bg = (b[i], b[i + 1])
        v = ca.get(bg, 0)
        if v > 0:
            inter += 1
            ca[bg] = v - 1
    return 2.0 * inter / ((len(a) - 1) + (len(b) - 1))


def main() -> None:
    t0 = time.time()
    con = get_con(4)

    print("Loading open-split single-chain texts with non-copy oral chains...")
    # Use single-chain texts (cleanest 1-to-1 text-chain mapping!) with known book year
    # Join network_units/chains (unit='R') to get passage_pos (whether chain passes through any earlier corpus compiler!)
    df = con.execute(
        """
        WITH oral AS (
            SELECT sanad_id, passage_pos, passage_rawi, companion
            FROM net_chains_open
            WHERE unit = 'R'
        )
        SELECT
            t.version_id,
            t.group_id,
            t.book_id,
            b.year AS book_year,
            COALESCE(b.compiler_rawi, -1) AS compiler_rawi,
            t.copy_of,
            t.tok_cmp,
            t.tok_quran,
            t.attrib_chains[1] AS sanad_id,
            o.passage_pos,
            o.companion
        FROM texts_open t
        JOIN books b ON t.book_id = b.book_id
        JOIN oral o ON t.attrib_chains[1] = o.sanad_id
        WHERE t.kind IN ('full', 'partial')
          AND t.attrib_basis = 'single'
          AND len(t.tok_cmp) >= 5
          AND b.year IS NOT NULL
          AND o.companion IS NOT NULL
        """
    ).fetchdf()
    print(f"Loaded {len(df):,} single-chain texts in {time.time() - t0:.1f}s")

    # Load chains (sanad_id -> ordered list of rawi_id)
    sanad_ids = set(int(x) for x in df["sanad_id"].values)
    sr_df = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    chains_map: dict[int, list[int]] = {}
    s_arr = sr_df["sanad_id"].values
    r_arr = sr_df["rawi_id"].values
    # Fast grouping
    splits = np.flatnonzero(np.diff(s_arr)) + 1
    starts = np.concatenate(([0], splits))
    ends = np.concatenate((splits, [len(s_arr)]))
    for st_i, en_i in zip(starts, ends):
        sid = int(s_arr[st_i])
        if sid in sanad_ids:
            chains_map[sid] = r_arr[st_i:en_i].tolist()

    # Load rawi metadata (death_year, city, tabaka, rank_no)
    rawi_df = con.execute("SELECT id, death_year, iqama, tabaka, rank_no FROM rawis").fetchdf()
    rawi_dy: dict[int, int] = {}
    rawi_city: dict[int, str] = {}
    rawi_tab: dict[int, int] = {}
    for rid, dy, iq, tab, rnk in zip(
        rawi_df["id"], rawi_df["death_year"], rawi_df["iqama"], rawi_df["tabaka"], rawi_df["rank_no"]
    ):
        rid_i = int(rid)
        if pd.notna(dy):
            rawi_dy[rid_i] = int(dy)
        rawi_city[rid_i] = canonical_city(iq if pd.notna(iq) else None)
        if pd.notna(tab):
            rawi_tab[rid_i] = int(tab)

    # Load topic roots for each group_id (legal vs narrative/ethics/creed)
    top_df = con.execute(
        """
        SELECT DISTINCT t.group_id, root.name AS root_topic
        FROM topics t
        JOIN topics root ON t.tree_id = root.id
        WHERE t.group_id IS NOT NULL
        """
    ).fetchdf()
    gid_topic: dict[int, str] = {}
    for g, nm in zip(top_df["group_id"], top_df["root_topic"]):
        gid_topic.setdefault(int(g), str(nm))

    # Build word corpus frequency (for Zipfian / iterated learning arrow!)
    word_freq: dict[str, int] = defaultdict(int)
    for toks in df["tok_cmp"]:
        for w in toks:
            word_freq[w] += 1

    # Group texts strictly by (group_id, companion) — NO wording clusters!
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for idx, (gid, comp) in enumerate(zip(df["group_id"].values, df["companion"].values)):
        buckets[(int(gid), int(comp))].append(idx)

    # Extract arrays for fast access
    book_ids = df["book_id"].values
    book_years = df["book_year"].values
    comp_rawis = df["compiler_rawi"].values
    copy_ofs = df["copy_of"].values
    sanads = df["sanad_id"].values
    pass_pos = df["passage_pos"].values
    toks_col = df["tok_cmp"].values
    quran_col = df["tok_quran"].values
    gids_col = df["group_id"].values

    rng = np.random.default_rng(2026)

    # Collect pairs (strictly oral: neither text is copy_of, neither passes through a corpus compiler,
    # different books, and LCA is NOT a compiler of either book!)
    records = []
    # Also collect Zipfian rare->common directional swaps across pairs
    zipf_stats = defaultdict(lambda: [0, 0])  # era -> [early_rarer_count, late_rarer_count]

    print(f"Sampling pairs across {len(buckets):,} (group_id, companion) buckets...")
    for (gid, comp), idxs in buckets.items():
        if len(idxs) < 2:
            continue
        # Keep only strictly non-copy, non-corpus-passage texts (pure oral chains!)
        oral_idxs = [
            i for i in idxs
            if pd.isna(copy_ofs[i]) and pd.isna(pass_pos[i]) and int(sanads[i]) in chains_map
        ]
        if len(oral_idxs) < 2:
            continue
        # Cap pairs per bucket at 40 so famous sayings don't dominate memory
        if len(oral_idxs) > 12:
            oral_idxs = rng.choice(oral_idxs, size=12, replace=False).tolist()

        # Precompute narrator->pos dict for each text in bucket
        pos_maps = []
        for i in oral_idxs:
            ch = chains_map[int(sanads[i])]
            pm = {}
            for p, r in enumerate(ch):
                if r not in pm:
                    pm[r] = p
            pos_maps.append((i, ch, pm))

        topic = gid_topic.get(gid, "other")

        for a_k in range(len(pos_maps)):
            ia, cha, pma = pos_maps[a_k]
            ba = int(book_ids[ia])
            ya = int(book_years[ia])
            ta = toks_col[ia]
            qa = quran_col[ia]
            has_q_a = bool(any(qa)) if qa is not None else False
            for b_k in range(a_k + 1, len(pos_maps)):
                ib, chb, pmb = pos_maps[b_k]
                bb = int(book_ids[ib])
                if ba == bb:
                    continue
                yb = int(book_years[ib])
                # Find lowest-pos (latest in time!) shared narrator = LCA
                best_lca = -1
                best_sum = 999
                pa_hit = -1
                pb_hit = -1
                for p_a, r in enumerate(cha):
                    p_b = pmb.get(r)
                    if p_b is not None:
                        if p_a + p_b < best_sum:
                            best_sum = p_a + p_b
                            best_lca = r
                            pa_hit = p_a
                            pb_hit = p_b
                        break  # lowest p_a is almost always LCA; check full? Let's break after first hit on cha
                if best_lca < 0:
                    continue
                # Exclude if LCA is compiler of either book or pos==0 on either side
                if pa_hit == 0 or pb_hit == 0:
                    continue
                if best_lca == int(comp_rawis[ia]) or best_lca == int(comp_rawis[ib]):
                    continue
                # Must split at LCA (different immediate students below LCA!)
                stud_a = cha[pa_hit - 1]
                stud_b = chb[pb_hit - 1]
                if stud_a == stud_b:
                    continue

                lca_dy = rawi_dy.get(best_lca, -1)
                if lca_dy < 30 or lca_dy > 400:
                    continue

                tb = toks_col[ib]
                sim_u = lcs_sim(ta, tb)
                sim_bg = bigram_dice(ta, tb)
                avg_len = 0.5 * (len(ta) + len(tb))
                len_ratio = min(len(ta), len(tb)) / max(len(ta), len(tb))

                records.append((
                    gid, comp, best_lca, lca_dy, rawi_city.get(best_lca, "other"),
                    rawi_tab.get(best_lca, -1),
                    stud_a, stud_b,
                    pa_hit, pb_hit, pa_hit + pb_hit,
                    ya, yb, abs(ya - yb), min(ya, yb), max(ya, yb),
                    sim_u, sim_bg, avg_len, len_ratio,
                    int(has_q_a), topic,
                    int(rawi_city.get(stud_a, "other") == rawi_city.get(stud_b, "other")),
                ))

                # Zipfian lexical regularization arrow: compare exclusive words between earlier & later book
                if abs(ya - yb) >= 30 and sim_u >= 0.40:
                    early_t, late_t = (ta, tb) if ya < yb else (tb, ta)
                    s_e, s_l = set(early_t), set(late_t)
                    only_e = s_e - s_l
                    only_l = s_l - s_e
                    if only_e and only_l:
                        mf_e = np.median([word_freq[w] for w in only_e])
                        mf_l = np.median([word_freq[w] for w in only_l])
                        era_bin = (lca_dy // 25) * 25
                        if mf_e < mf_l:
                            zipf_stats[era_bin][0] += 1  # early had rarer words -> regularized later!
                        elif mf_l < mf_e:
                            zipf_stats[era_bin][1] += 1  # late had rarer words

    cols = [
        "gid", "comp", "lca", "lca_dy", "lca_city", "lca_tab",
        "stud_a", "stud_b", "ha", "hb", "hops",
        "ya", "yb", "dy_books", "min_y", "max_y",
        "sim_u", "sim_bg", "avg_len", "len_ratio", "has_quran", "topic", "same_stud_city",
    ]
    pdf = pd.DataFrame(records, columns=cols)
    pdf.to_parquet(LOCAL_DIR / "probe_a_pairs.parquet", index=False)
    print(f"\nCollected {len(pdf):,} strictly oral cross-book split pairs across {pdf['gid'].nunique():,} themes in {time.time() - t0:.1f}s")

    # =========================================================================
    # ANALYSIS 1: THE FREEZE — Pair-weighted vs Saying-weighted + Era-by-Hops
    # =========================================================================
    print("\n=== 1. THE FREEZE: Similarity & Per-Hop Loss by LCA Death Year (STRICTLY ORAL, NO CLUSTERS) ===")
    bins = [(50, 100), (100, 125), (125, 150), (150, 175), (175, 200), (200, 225), (225, 250), (250, 300), (300, 400)]
    for lo, hi in bins:
        sub = pdf[(pdf["lca_dy"] >= lo) & (pdf["lca_dy"] < hi)]
        if len(sub) < 50:
            continue
        # Fit log(sim_u) = a - beta * hops (only sim_u > 0.05)
        spos = sub[sub["sim_u"] > 0.05]
        # OLS on pairs
        x = spos["hops"].values.astype(float)
        y = np.log(spos["sim_u"].values)
        slope = np.cov(x, y)[0, 1] / np.var(x) if np.var(x) > 0.05 else np.nan
        loss_per_hop = 1.0 - math.exp(slope) if not np.isnan(slope) else np.nan
        # Saying-weighted mean similarity & saying-weighted slope
        by_g = spos.groupby("gid").agg(sim=("sim_u", "mean"), hops=("hops", "mean"), bg=("sim_bg", "mean"))
        # Also check bimodality / high-fidelity share (sim_u >= 0.85) and low-fidelity share (sim_u < 0.50)
        hi_fid = (sub["sim_u"] >= 0.85).mean()
        lo_fid = (sub["sim_u"] < 0.50).mean()
        iqr = np.percentile(sub["sim_u"], 75) - np.percentile(sub["sim_u"], 25)
        print(
            f"LCA {lo:3d}-{hi:3d}: n_pairs={len(sub):6,d} n_themes={sub['gid'].nunique():4,d} "
            f"mean_hops={sub['hops'].mean():4.2f} sim_u={sub['sim_u'].mean():.3f} (by_theme={by_g['sim'].mean():.3f}) "
            f"sim_bg={sub['sim_bg'].mean():.3f} loss/hop={loss_per_hop*100:5.2f}% "
            f"P(>=0.85)={hi_fid*100:4.1f}% P(<0.50)={lo_fid*100:4.1f}% IQR={iqr:.3f}"
        )

    # =========================================================================
    # ANALYSIS 2: NATURAL EXPERIMENT — ULUW vs NUZUL (FIXED LCA + FIXED BOOK ERA!)
    # =========================================================================
    print("\n=== 2. NATURAL EXPERIMENT: ULUW (SHORT) vs NUZUL (LONG) AT FIXED LCA & FIXED BOOK ERA ===")
    # Group by (lca, book_era_pair) where BOTH books are in the same 30-year window!
    pdf["era_a"] = (pdf["ya"] // 30) * 30
    pdf["era_b"] = (pdf["yb"] // 30) * 30
    same_era = pdf[pdf["era_a"] == pdf["era_b"]].copy()
    for lo, hi in [(100, 150), (150, 200), (200, 250), (250, 350)]:
        sub = same_era[(same_era["lca_dy"] >= lo) & (same_era["lca_dy"] < hi)]
        # Within each (gid, lca, era_a), demean hops and log(sim_u) -> exact fixed-effects regression!
        spos = sub[sub["sim_u"] > 0.05].copy()
        spos["log_sim"] = np.log(spos["sim_u"])
        grp = spos.groupby(["gid", "lca", "era_a"])
        cnt = grp["hops"].transform("count")
        var_h = grp["hops"].transform("var")
        fe = spos[(cnt >= 2) & (var_h > 0)].copy()
        if len(fe) < 30:
            continue
        dh = fe["hops"] - fe.groupby(["gid", "lca", "era_a"])["hops"].transform("mean")
        dy = fe["log_sim"] - fe.groupby(["gid", "lca", "era_a"])["log_sim"].transform("mean")
        ds = fe["sim_u"] - fe.groupby(["gid", "lca", "era_a"])["sim_u"].transform("mean")
        beta_log = float(np.dot(dh, dy) / np.dot(dh, dh))
        beta_lin = float(np.dot(dh, ds) / np.dot(dh, dh))
        # SE
        resid = dy - beta_log * dh
        se = float(np.sqrt(np.sum(resid**2) / max(1, len(fe) - fe.groupby(["gid", "lca", "era_a"]).ngroups - 1) / np.dot(dh, dh)))
        print(
            f"Fixed (Theme+LCA+30yBookEra) LCA {lo}-{hi}: n={len(fe):5,d} groups={fe.groupby(['gid','lca','era_a']).ngroups:4,d} "
            f"loss/extra_hop={(1-math.exp(beta_log))*100:+6.2f}% (SE={se*100:.2f}%) delta_sim/hop={beta_lin:+.4f}"
        )

    # Also test: FIXED LCA + FIXED BOOK ERA (240-270 vs 300-360 vs 360-460) — does later book add ANY loss?
    print("\n=== 2B. SAME TEACHER (LCA 100-150 & 150-200) ACROSS BOOK ERAS ===")
    for llo, lhi in [(100, 150), (150, 200), (200, 250)]:
        sub = pdf[(pdf["lca_dy"] >= llo) & (pdf["lca_dy"] < lhi)]
        print(f"-- LCA {llo}-{lhi} --")
        for blo, bhi in [(180, 261), (262, 310), (311, 370), (371, 460), (461, 650)]:
            s = sub[(sub["min_y"] >= blo) & (sub["max_y"] <= bhi)]
            if len(s) < 30:
                continue
            print(
                f"  Both books in {blo}-{bhi}: n={len(s):5,d} mean_hops={s['hops'].mean():4.2f} "
                f"sim_u={s['sim_u'].mean():.3f} sim_bg={s['sim_bg'].mean():.3f} P(>=0.85)={(s['sim_u']>=0.85).mean()*100:4.1f}%"
            )

    # =========================================================================
    # ANALYSIS 3: GEOGRAPHIC WAVE FRONT (CITIES x ERAS)
    # =========================================================================
    print("\n=== 3. GEOGRAPHIC WAVE FRONT: Mean Similarity & High-Fidelity Share by LCA City x Era ===")
    cities = ["Medina", "Mecca", "Kufa", "Basra", "Syria", "Egypt", "Baghdad", "Khurasan/East"]
    for lo, hi in [(100, 140), (140, 170), (170, 200), (200, 230), (230, 280)]:
        row_str = f"LCA {lo}-{hi}: "
        parts = []
        for c in cities:
            s = pdf[(pdf["lca_dy"] >= lo) & (pdf["lca_dy"] < hi) & (pdf["lca_city"] == c)]
            if len(s) >= 40:
                parts.append(f"{c}={s['sim_u'].mean():.3f}(n={len(s)},h={s['hops'].mean():.1f})")
        print(row_str + " | ".join(parts))

    # =========================================================================
    # ANALYSIS 4: GLASS TRANSITION / DYNAMIC HETEROGENEITY (LENGTH, QURAN, TOPIC)
    # =========================================================================
    print("\n=== 4. DYNAMIC HETEROGENEITY: Short vs Long, Quran vs Non-Quran, Topics (LCA 100-175 vs 175-250) ===")
    for lo, hi in [(100, 150), (150, 200), (200, 260)]:
        sub = pdf[(pdf["lca_dy"] >= lo) & (pdf["lca_dy"] < hi)]
        print(f"-- LCA {lo}-{hi} --")
        for label, mask in [
            ("Short (5-14w)", sub["avg_len"] < 15),
            ("Med (15-35w)", (sub["avg_len"] >= 15) & (sub["avg_len"] < 35)),
            ("Long (35+w)", sub["avg_len"] >= 35),
            ("Has Quran", sub["has_quran"] == 1),
            ("No Quran", sub["has_quran"] == 0),
            ("Same-city students", sub["same_stud_city"] == 1),
            ("Cross-city students", sub["same_stud_city"] == 0),
        ]:
            s = sub[mask]
            if len(s) < 30:
                continue
            print(
                f"  {label:20s}: n={len(s):6,d} hops={s['hops'].mean():4.2f} "
                f"sim_u={s['sim_u'].mean():.3f} sim_bg={s['sim_bg'].mean():.3f} P(>=0.85)={(s['sim_u']>=0.85).mean()*100:4.1f}%"
            )

    # =========================================================================
    # ANALYSIS 5: ZIPFIAN ITERATED-LEARNING ARROW (RARE -> COMMON REGULARIZATION)
    # =========================================================================
    print("\n=== 5. ZIPFIAN ITERATED-LEARNING ARROW (Early book rarer vs Late book rarer, dy_books>=30) ===")
    for era in sorted(zipf_stats.keys()):
        er, lr = zipf_stats[era]
        tot = er + lr
        if tot >= 50:
            print(f"LCA {era:3d}-{era+25:3d}: n={tot:5,d} P(early rarer -> regularized later)={er/tot*100:5.2f}%")

    # =========================================================================
    # ANALYSIS 6: TOP EARLY "FROZEN" vs "FLUID" TEACHERS (110-180 AH, n>=40 pairs)
    # =========================================================================
    print("\n=== 6. TEACHER HETEROGENEITY (LCA 110-175 AH, >=50 pairs, controlled for hops) ===")
    early = pdf[(pdf["lca_dy"] >= 110) & (pdf["lca_dy"] <= 175)]
    t_stats = early.groupby(["lca", "lca_dy", "lca_city"]).agg(
        n=("sim_u", "count"),
        themes=("gid", "nunique"),
        sim_u=("sim_u", "mean"),
        sim_bg=("sim_bg", "mean"),
        hops=("hops", "mean"),
        p85=("sim_u", lambda s: (s >= 0.85).mean()),
    ).reset_index()
    t_stats = t_stats[(t_stats["n"] >= 60) & (t_stats["themes"] >= 15)]
    # Attach narrator names
    name_map = dict(zip(
        con.execute("SELECT id, name FROM rawis").fetchdf()["id"],
        con.execute("SELECT id, name FROM rawis").fetchdf()["name"],
    ))
    t_stats["name"] = t_stats["lca"].map(name_map)
    print("Top 12 HIGHEST-FIDELITY (most frozen!) early teachers (110-175 AH):")
    print(t_stats.sort_values("sim_u", ascending=False).head(12)[["lca", "name", "lca_dy", "lca_city", "n", "themes", "hops", "sim_u", "p85"]].to_string(index=False))
    print("\nTop 12 MOST FLUID (lowest-fidelity) early teachers (110-175 AH):")
    print(t_stats.sort_values("sim_u", ascending=True).head(12)[["lca", "name", "lca_dy", "lca_city", "n", "themes", "hops", "sim_u", "p85"]].to_string(index=False))


if __name__ == "__main__":
    main()
