"""Pillar 6: High-Resolution Forensics —
  6A: Mapping the 4th-5th Century Reverse-Smuggling Network (Imami -> Late Sunni > 285 AH)
      down to exact human intermediaries (`sanad_rawis`) and geographic corridors (`rawis.iqama`)!
  6B: Chapter-by-Chapter Chromosome Painting of Kitab Sulaym b. Qays (chronological strata & change points)
  6C: The Clean 200 AH Ibadi Triangle Test (apparatus-stripped Mudawwana al-Kubra [200 AH] <->
      Musnad al-Rabi' [Muwatta'-half vs non-Muwatta'-half vs Part III] <-> Muwatta'!)

Strictly uses OPEN splits only (locked 50% Phase 2 holdouts stay sealed for verification!).
"""
from __future__ import annotations

import json
import math
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, mannwhitneyu, spearmanr

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import (
    MANDATORY_STOP,
    build_or_load_surprisal_model,
    score_pair,
)
from hunt.firewall.lib.vault import CACHE_DIR
from hunt.firewall.probes.probe_p2_1_ctmc_phylo_hgt import (
    extract_content_stems,
    infer_split_year,
    site_prior_pi,
)
from hunt.firewall.probes.probe_p2_3_shii_asr_and_freeze import match_two_books_open
from itibar.text.normalize import stem as ar_stem


# ---------------------------------------------------------------------------
# 6A: 4th-5th Century Reverse-Smuggling Ring Forensics (Imami -> Late Sunni > 285 AH)
# ---------------------------------------------------------------------------

def run_reverse_smuggling_ring(con, model: dict) -> dict:
    print("\n=== 6A: Tracing the 4th-5th Century Reverse-Smuggling Ring (Imami -> Late Sunni >285 AH) ===")
    m_it = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    imami_early = {"kafi", "mahasin", "basair", "qurb"}
    sub_im = m_it[m_it["ext_book"].isin(imami_early) & (~m_it["best_book_id"].isin([55, 56]))].copy()

    # Check which matched group_ids are COMPLETELY ABSENT from all early Sunni books (<= 285 AH)!
    gids = sorted(set(sub_im["group_id"].astype(int).tolist()))
    con.register("im_gids", pd.DataFrame({"group_id": gids}))
    g_earliest = con.execute(
        """
        SELECT t.group_id, MIN(b.year) AS earliest_sunni_yr, COUNT(DISTINCT t.book_id) AS n_sunni_books
        FROM texts_open t JOIN books b ON t.book_id = b.book_id
        WHERE t.group_id IN (SELECT group_id FROM im_gids)
          AND t.book_id NOT IN (55, 56) AND b.year IS NOT NULL
        GROUP BY t.group_id
        """
    ).fetchdf().set_index("group_id")

    sub_im["earliest_sunni_yr"] = sub_im["group_id"].map(g_earliest["earliest_sunni_yr"])
    rev_hits = sub_im[(sub_im["earliest_sunni_yr"] > 285) & (sub_im["rare_bg_bits"] >= 35.0) & (sub_im["exact_tract"] >= 4)].copy()
    rev_gids = sorted(set(rev_hits["group_id"].astype(int).tolist()))
    rev_vids = sorted(set(rev_hits["best_vid"].astype(int).tolist()))
    print(f"Strict Imami (274-329 AH) -> Late Sunni (>285 AH, ZERO early Sunni <=285!) reverse crossings: {len(rev_hits)} matches across {len(rev_gids)} unique themes")

    # Fetch ALL late Sunni (>285 AH) chains & narrators & cities on these reverse-smuggled themes!
    con.register("rev_gids_tbl", pd.DataFrame({"group_id": rev_gids}))
    rev_chains = con.execute(
        """
        SELECT t.group_id, t.version_id, t.book_id, b.name AS book_name, b.year AS book_yr,
               sr.pos, sr.rawi_id, r.name AS rawi_name, r.death_year, r.iqama, r.rank
        FROM texts_open t
        JOIN rev_gids_tbl rg ON t.group_id = rg.group_id
        JOIN books b ON t.book_id = b.book_id
        JOIN sanad_rawis sr ON sr.sanad_id = t.chains[1]
        JOIN rawis r ON sr.rawi_id = r.id
        WHERE t.book_id NOT IN (55, 56) AND b.year > 285 AND len(t.chains) >= 1
        """
    ).fetchdf()

    # Build a matched control baseline: 2,500 random late-Sunni-ONLY themes (earliest_sunni_yr > 285, NOT in rev_gids!)
    ctrl_chains = con.execute(
        """
        WITH late_only_g AS (
            SELECT t.group_id
            FROM texts_open t JOIN books b ON t.book_id = b.book_id
            WHERE t.book_id NOT IN (55, 56) AND b.year IS NOT NULL AND t.kind = 'full'
            GROUP BY t.group_id
            HAVING MIN(b.year) > 285
            ORDER BY hash(t.group_id)
            LIMIT 2500
        )
        SELECT t.group_id, t.book_id, b.name AS book_name, sr.rawi_id, r.name AS rawi_name, r.death_year, r.iqama
        FROM texts_open t
        JOIN late_only_g lg ON t.group_id = lg.group_id
        JOIN books b ON t.book_id = b.book_id
        JOIN sanad_rawis sr ON sr.sanad_id = t.chains[1]
        JOIN rawis r ON sr.rawi_id = r.id
        WHERE t.book_id NOT IN (55, 56) AND b.year > 285 AND len(t.chains) >= 1
          AND t.group_id NOT IN (SELECT group_id FROM rev_gids_tbl)
        """
    ).fetchdf()

    n_rev_g = max(1, rev_chains["group_id"].nunique())
    n_ctrl_g = max(1, ctrl_chains["group_id"].nunique())

    # 1. Book-level enrichment on late-only reverse crossings
    rev_bk = rev_chains.groupby(["book_id", "book_name", "book_yr"])["group_id"].nunique().reset_index(name="n_rev")
    ctrl_bk = ctrl_chains.groupby("book_id")["group_id"].nunique().to_dict()
    bk_rows = []
    for r in rev_bk.itertuples(index=False):
        if r.n_rev < 4:
            continue
        p_rev = r.n_rev / n_rev_g
        c_ctrl = ctrl_bk.get(r.book_id, 0)
        p_ctrl = (c_ctrl + 0.5) / (n_ctrl_g + 1.0)
        lift = p_rev / p_ctrl
        exp = p_ctrl * n_rev_g
        z = (r.n_rev - exp) / math.sqrt(max(exp, 0.5))
        bk_rows.append((z, lift, int(r.n_rev), int(c_ctrl), int(r.book_id), str(r.book_name), int(r.book_yr)))
    bk_rows.sort(reverse=True)
    print(f"\nTop Late-Sunni (>285 AH) Books Carrying Imami Reverse Crossings (n_rev_themes={n_rev_g}, ctrl_themes={n_ctrl_g}):")
    for z, lift, nr, nc, bid, bnm, byr in bk_rows[:10]:
        print(f"  Z={z:+6.2f} | lift={lift:5.2f}x | rev={nr:3d}/{n_rev_g} vs ctrl={nc:4d}/{n_ctrl_g} | [{bid:3d}] {bnm[:42]} (d.{byr})")

    # 2. Narrator-level enrichment (the exact human 'customs brokers' on the late Sunni chains!)
    rev_nw = rev_chains.groupby(["rawi_id", "rawi_name", "death_year", "iqama"], dropna=False)["group_id"].nunique().reset_index(name="n_rev")
    ctrl_nw = ctrl_chains.groupby("rawi_id")["group_id"].nunique().to_dict()
    nw_rows = []
    for r in rev_nw.itertuples(index=False):
        if r.n_rev < 3:
            continue
        p_rev = r.n_rev / n_rev_g
        c_ctrl = ctrl_nw.get(r.rawi_id, 0)
        p_ctrl = (c_ctrl + 0.5) / (n_ctrl_g + 1.0)
        lift = p_rev / p_ctrl
        exp = p_ctrl * n_rev_g
        z = (r.n_rev - exp) / math.sqrt(max(exp, 0.5))
        dy = int(r.death_year) if pd.notna(r.death_year) else -1
        nw_rows.append((z, lift, int(r.n_rev), int(c_ctrl), int(r.rawi_id), str(r.rawi_name), dy, str(r.iqama or "")))
    nw_rows.sort(reverse=True)
    print("\nTop Enriched Human Intermediaries ('Customs Brokers') on Imami -> Late Sunni Chains:")
    for z, lift, nr, nc, rid, rnm, dy, iq in nw_rows[:18]:
        print(f"  Z={z:+6.2f} | lift={lift:6.1f}x | rev={nr:3d} vs ctrl={nc:4d} | d.{dy:4d} | {iq[:16]:16s} | [{rid}] {rnm[:42]}")

    # 3. City / Corridor enrichment (rawis.iqama for 3rd-4th century intermediaries, death_year 180-420!)
    def extract_city(s: str) -> str:
        if not s or s == "nan":
            return "unknown"
        for c in ("الكوفة", "بغداد", "مصر", "أصبهان", "المدينة", "البصرة", "مكة", "الشام", "دمشق", "واسط", "نيسابور", "الري", "قم", "خراسان", "اليمن"):
            if c in s:
                return c
        return "other"

    rev_mid = rev_chains[(rev_chains["death_year"].between(180, 430))].copy()
    ctrl_mid = ctrl_chains[(ctrl_chains["death_year"].between(180, 430))].copy()
    rev_mid["city"] = rev_mid["iqama"].fillna("").astype(str).map(extract_city)
    ctrl_mid["city"] = ctrl_mid["iqama"].fillna("").astype(str).map(extract_city)
    city_rev = rev_mid.groupby("city")["group_id"].nunique()
    city_ctrl = ctrl_mid.groupby("city")["group_id"].nunique()
    city_rows = []
    for c in city_rev.index:
        if c in ("unknown", "other"):
            continue
        nr = int(city_rev[c])
        nc = int(city_ctrl.get(c, 0))
        pr = nr / n_rev_g
        pc = (nc + 0.5) / (n_ctrl_g + 1.0)
        lift = pr / pc
        exp = pc * n_rev_g
        z = (nr - exp) / math.sqrt(max(exp, 0.5))
        city_rows.append((z, lift, nr, nc, c))
    city_rows.sort(reverse=True)
    print("\nGeographic Corridors (3rd-4th c. AH Intermediary Cities, d. 180-430 AH):")
    for z, lift, nr, nc, c in city_rows[:10]:
        print(f"  {c:12s} | Z={z:+5.2f} | lift={lift:5.2f}x | rev={nr:3d}/{n_rev_g} ({100*nr/n_rev_g:4.1f}%) vs ctrl={nc:4d}/{n_ctrl_g} ({100*nc/n_ctrl_g:4.1f}%)")

    return {
        "n_rev_matches": int(len(rev_hits)),
        "n_rev_themes": int(n_rev_g),
        "n_ctrl_themes": int(n_ctrl_g),
        "top_books": [{"z": round(z, 2), "lift": round(l, 2), "n_rev": nr, "n_ctrl": nc, "book_id": bid, "name": bnm, "year": byr} for z, l, nr, nc, bid, bnm, byr in bk_rows[:10]],
        "top_brokers": [{"z": round(z, 2), "lift": round(l, 1), "n_rev": nr, "n_ctrl": nc, "rawi_id": rid, "name": rnm, "death_year": dy, "city": iq} for z, l, nr, nc, rid, rnm, dy, iq in nw_rows[:18]],
        "top_cities": [{"city": c, "z": round(z, 2), "lift": round(l, 2), "n_rev": nr, "n_ctrl": nc} for z, l, nr, nc, c in city_rows[:10]],
    }


# ---------------------------------------------------------------------------
# 6B: Chapter-by-Chapter Chromosome Painting of Kitab Sulaym b. Qays!
# ---------------------------------------------------------------------------

def run_kitab_sulaym_painting(con, model: dict, p1_rates: np.ndarray, p1_floor: float, stem_df: dict[str, int], n_themes: int) -> dict:
    print("\n=== 6B: Chapter-by-Chapter Chromosome Painting of Kitab Sulaym b. Qays ===")
    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    # Use OPEN halves of ALL books (strictly ~is_holdout)
    ext_open = pd.concat([ext1, ext2], ignore_index=True)
    ext_open = ext_open[~ext_open["is_holdout"]].copy()
    sulaym = ext_open[ext_open["book_key"] == "sulaym"].sort_values("report_idx").reset_index(drop=True)
    print(f"Open Kitab Sulaym reports: {len(sulaym)} spanning report_idx {sulaym['report_idx'].min()}..{sulaym['report_idx'].max()}")

    # Gather open matches of sulaym against Sunni (ext_x_itibar) AND external books (kafi, faqih, basair, dacaim, tahdhib, sharh_akhbar, amali_ahmad)
    m_it = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    m_ee = pd.read_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet")

    # Also match sulaym against Phase 2 unseen open books (tahdhib, sharh_akhbar, khisal, amali_saduq)!
    p2_sul_hits = {}
    for bk in ("tahdhib", "sharh_akhbar", "khisal", "amali_saduq"):
        sub_b = ext_open[ext_open["book_key"] == bk]
        mdf = match_two_books_open(sulaym, sub_b, model, min_bits=28.0, min_tract=4)
        p2_sul_hits[bk] = mdf
        print(f"  Sulaym <-> {bk:14s} (open): {len(mdf):3d} strict hits")

    # Build per-report chromosome profile across sulaym's sequence!
    sul_sunni = m_it[m_it["ext_book"] == "sulaym"].set_index("ext_idx") if len(m_it[m_it["ext_book"] == "sulaym"]) else pd.DataFrame()
    # Fetch earliest Sunni year per matched group_id
    sgids = sorted(set(sul_sunni["group_id"].astype(int).tolist())) if len(sul_sunni) else []
    gid_early_yr = {}
    if sgids:
        con.register("sg_tbl", pd.DataFrame({"group_id": sgids}))
        gid_early_yr = con.execute(
            """
            SELECT t.group_id, MIN(b.year) AS min_yr
            FROM texts_open t JOIN books b ON t.book_id = b.book_id
            WHERE t.group_id IN (SELECT group_id FROM sg_tbl) AND t.book_id NOT IN (55, 56) AND b.year IS NOT NULL
            GROUP BY t.group_id
            """
        ).fetchdf().set_index("group_id")["min_yr"].to_dict()

    # Map ext matches to sulaym idx
    sul_ext_map: dict[int, list[dict]] = defaultdict(list)
    for r in m_ee[(m_ee["src_book"] == "sulaym") | (m_ee["tgt_book"] == "sulaym")].itertuples(index=False):
        if r.src_book == "sulaym":
            sul_ext_map[int(r.src_idx)].append({"book": r.tgt_book, "comm": r.tgt_comm, "dice": float(r.dice), "tract": int(r.exact_tract), "bits": float(r.rare_bg_bits)})
        else:
            sul_ext_map[int(r.tgt_idx)].append({"book": r.src_book, "comm": r.src_comm, "dice": float(r.dice), "tract": int(r.exact_tract), "bits": float(r.rare_bg_bits)})
    for bk, mdf in p2_sul_hits.items():
        comm = "Ismaili" if bk == "sharh_akhbar" else "Imami"
        for r in mdf.itertuples(index=False):
            sul_ext_map[int(r.idx_a)].append({"book": bk, "comm": comm, "dice": float(r.dice), "tract": int(r.exact_tract), "bits": float(r.rare_bg_bits)})

    # Paint each sulaym report into 10 positional deciles along the book's narrative sequence
    paint_rows = []
    max_idx = int(sulaym["report_idx"].max())
    for r in sulaym.itertuples(index=False):
        ridx = int(r.report_idx)
        pos_frac = ridx / max(1, max_idx)
        has_sunni = ridx in sul_sunni.index
        su_early = 999
        su_tract = 0
        su_dice = 0.0
        if has_sunni:
            sr = sul_sunni.loc[ridx]
            if isinstance(sr, pd.DataFrame):
                sr = sr.iloc[0]
            su_early = int(gid_early_yr.get(int(sr["group_id"]), 999) or 999)
            su_tract = int(sr["exact_tract"])
            su_dice = float(sr["dice"])

        em = sul_ext_map.get(ridx, [])
        im_hits = [x for x in em if x["comm"] == "Imami"]
        is_hits = [x for x in em if x["comm"] == "Ismaili"]
        zy_hits = [x for x in em if x["comm"] == "Zaydi"]
        max_im_tract = max((x["tract"] for x in im_hits), default=0)
        best_im_book = max(im_hits, key=lambda x: x["bits"])["book"] if im_hits else ""

        paint_rows.append({
            "report_idx": ridx,
            "pos_frac": round(pos_frac, 4),
            "quintile": min(4, int(pos_frac * 5)),
            "n_toks": int(r.n_non_quran),
            "has_sunni": int(has_sunni),
            "sunni_early_le285": int(has_sunni and su_early <= 285),
            "sunni_late_gt285": int(has_sunni and su_early > 285),
            "sunni_tract": su_tract,
            "has_imami": int(len(im_hits) > 0),
            "imami_tract": max_im_tract,
            "best_imami_book": best_im_book,
            "has_ismaili": int(len(is_hits) > 0),
            "has_zaydi": int(len(zy_hits) > 0),
            "has_basair": int(any(x["book"] == "basair" for x in im_hits)),
            "has_kafi_faqih": int(any(x["book"] in ("kafi", "faqih", "khisal", "amali_saduq") for x in im_hits)),
            "has_sharh_akhbar": int(any(x["book"] == "sharh_akhbar" for x in is_hits)),
        })

    pdf = pd.DataFrame(paint_rows)
    print("\nKitab Sulaym b. Qays Positional Strata (5 Quintiles from Start -> End of Book):")
    q_stats = []
    for q in range(5):
        s = pdf[pdf["quintile"] == q]
        print(
            f"  Q{q+1} ({int(20*q):2d}-{int(20*(q+1)):3d}%, n={len(s):3d}): "
            f"Sunni={100*s['has_sunni'].mean():5.1f}% (early<=285:{100*s['sunni_early_le285'].mean():4.1f}%) | "
            f"Imami={100*s['has_imami'].mean():5.1f}% (Basair:{100*s['has_basair'].mean():4.1f}%, Kafi/Saduq:{100*s['has_kafi_faqih'].mean():4.1f}%) | "
            f"Ismaili={100*s['has_ismaili'].mean():4.1f}% (SharhAkh:{100*s['has_sharh_akhbar'].mean():4.1f}%) | Zaydi={100*s['has_zaydi'].mean():4.1f}%"
        )
        q_stats.append({
            "quintile": q + 1, "n": int(len(s)),
            "pct_sunni": round(100 * float(s["has_sunni"].mean()), 2),
            "pct_sunni_early": round(100 * float(s["sunni_early_le285"].mean()), 2),
            "pct_imami": round(100 * float(s["has_imami"].mean()), 2),
            "pct_ismaili": round(100 * float(s["has_ismaili"].mean()), 2),
            "pct_zaydi": round(100 * float(s["has_zaydi"].mean()), 2),
        })

    # Test spatial heterogeneity along book sequence (Spearman correlation with position + early-half vs late-half!)
    rho_im, p_im = spearmanr(pdf["pos_frac"], pdf["has_imami"])
    rho_su, p_su = spearmanr(pdf["pos_frac"], pdf["has_sunni"])
    rho_is, p_is = spearmanr(pdf["pos_frac"], pdf["has_ismaili"])
    print(f"  Positional gradient (Start -> End): Imami rho={rho_im:+.3f} (p={p_im:.3g}) | Sunni rho={rho_su:+.3f} (p={p_su:.3g}) | Ismaili rho={rho_is:+.3f} (p={p_is:.3g})")
    print(f"  Overall Sulaym hits: Sunni={pdf['has_sunni'].sum()} ({100*pdf['has_sunni'].mean():.1f}%), Imami={pdf['has_imami'].sum()} ({100*pdf['has_imami'].mean():.1f}%), Ismaili={pdf['has_ismaili'].sum()} ({100*pdf['has_ismaili'].mean():.1f}%), Zaydi={pdf['has_zaydi'].sum()} ({100*pdf['has_zaydi'].mean():.1f}%)")
    pdf.to_parquet(CACHE_DIR / "p2_6b_sulaym_chromosome_open.parquet", index=False)

    return {
        "n_open_reports": int(len(pdf)),
        "quintiles": q_stats,
        "pos_gradients": {
            "imami": {"rho": round(float(rho_im), 4), "p": float(p_im)},
            "sunni": {"rho": round(float(rho_su), 4), "p": float(p_su)},
            "ismaili": {"rho": round(float(rho_is), 4), "p": float(p_is)},
        },
        "p2_book_hits": {bk: int(len(df)) for bk, df in p2_sul_hits.items()},
    }


# ---------------------------------------------------------------------------
# 6C: Clean 200 AH Ibadi Triangle Test (Apparatus-Stripped Mudawwana al-Kubra <-> Rabi' <-> Muwatta')
# ---------------------------------------------------------------------------

def run_ibadi_200ah_triangle(con, model: dict) -> dict:
    print("\n=== 6C: Clean 200 AH Ibadi Triangle Test (Mudawwana Kubra Clean [200 AH] <-> Musnad al-Rabi' <-> Muwatta') ===")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    kubra = ext2[(ext2["book_key"] == "mudawwana_kubra_clean") & (~ext2["is_holdout"])].copy()
    # Extra paranoid modern-citation filter on raw_text before matching!
    bad_pat = re.compile(r"(?:مسند\s+الربيع|أبي\s+داود|البخاري|الترمذي|المرتب|نسخة|ساقطة|أخرجه|رواه\s+ابن|المغني)")
    kubra = kubra[~kubra["raw_text"].str.contains(bad_pat, regex=True)].reset_index(drop=True)
    print(f"Strictly clean 200 AH Basran Ibadi Mudawwana al-Kubra (open): {len(kubra):,} reports (0% modern citations)")

    # Fetch Musnad al-Rabi' (book 56) open texts + classify each Rabi' report into:
    #   (1) Core Muwatta'-verbatim (no <= 750, max Dice to Muwatta' >= 0.70)
    #   (2) Core Non-Muwatta' (no <= 750, NOT in Muwatta' or Dice < 0.50)
    #   (3) Part III (no > 750)
    rabi_df = con.execute(
        """
        SELECT t.version_id, t.group_id, t.no_inbook, t.tok_cmp, t.tok_quran, t.cmp_text
        FROM texts_open t
        WHERE t.book_id = 56 AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()
    muw_df = con.execute(
        """
        SELECT t.version_id, t.group_id, t.book_id, t.no_inbook, t.tok_cmp, t.tok_quran, t.cmp_text
        FROM texts_open t
        WHERE t.book_id IN (8, 26) AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    # Build lookup of Muwatta' non-Quranic tokens by group_id
    muw_by_g: dict[int, list[list[str]]] = defaultdict(list)
    muw_rows_as_ext = []
    for r in muw_df.itertuples(index=False):
        nq = [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
        muw_by_g[int(r.group_id)].append(nq)
        muw_rows_as_ext.append({
            "book_key": "muwatta", "report_idx": int(r.version_id), "section_id": str(r.group_id),
            "isnad_text": "", "matn_text": str(r.cmp_text)[:500], "non_quran_tokens": nq,
        })

    rabi_rows_as_ext = []
    rabi_layer = {}
    for r in rabi_df.itertuples(index=False):
        nq = [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
        try:
            no_i = int(str(r.no_inbook).strip())
        except Exception:
            no_i = 0
        gid = int(r.group_id)
        max_md = 0.0
        for mt in muw_by_g.get(gid, []):
            sc = score_pair(nq, mt, model)
            if sc["dice"] > max_md:
                max_md = sc["dice"]
        if no_i > 750:
            layer = "Part_III_gt750"
        elif max_md >= 0.70:
            layer = "Core_Muwatta_Verbatim"
        elif gid not in muw_by_g or max_md < 0.50:
            layer = "Core_Independent_NonMuwatta"
        else:
            layer = "Core_Muwatta_Mid"
        rabi_layer[int(r.version_id)] = layer
        rabi_rows_as_ext.append({
            "book_key": "rabi", "report_idx": int(r.version_id), "section_id": str(gid),
            "isnad_text": str(no_i), "matn_text": str(r.cmp_text)[:500], "non_quran_tokens": nq,
        })

    rabi_ext_df = pd.DataFrame(rabi_rows_as_ext)
    muw_ext_df = pd.DataFrame(muw_rows_as_ext).drop_duplicates("section_id")

    # Match Clean 200 AH Mudawwana al-Kubra against Musnad al-Rabi' AND against Muwatta'!
    m_kub_rabi = match_two_books_open(rabi_ext_df, kubra, model, min_bits=28.0, min_tract=4)
    m_kub_muw = match_two_books_open(muw_ext_df, kubra, model, min_bits=28.0, min_tract=4)

    print(f"  200 AH Mudawwana Kubra Clean <-> Muwatta' (n={len(muw_ext_df)}): {len(m_kub_muw)} hits ({100*len(m_kub_muw)/max(1,len(muw_ext_df)):.2f}%)")
    print(f"  200 AH Mudawwana Kubra Clean <-> Musnad al-Rabi' (n={len(rabi_ext_df)}): {len(m_kub_rabi)} hits ({100*len(m_kub_rabi)/max(1,len(rabi_ext_df)):.2f}%)")

    matched_rabi_vids = set(m_kub_rabi["idx_a"].astype(int).tolist()) if len(m_kub_rabi) else set()
    layer_counts = Counter(rabi_layer.values())
    layer_hits = Counter(rabi_layer[v] for v in matched_rabi_vids if v in rabi_layer)

    layer_summary = {}
    print("  Breakdown of 200 AH Ibadi Mudawwana Kubra hits across Musnad al-Rabi' layers:")
    for lay in ("Core_Muwatta_Verbatim", "Core_Muwatta_Mid", "Core_Independent_NonMuwatta", "Part_III_gt750"):
        tot = layer_counts[lay]
        hit = layer_hits[lay]
        pct = 100.0 * hit / max(1, tot)
        print(f"    {lay:30s}: {hit:3d} / {tot:3d} ({pct:5.2f}%)")
        layer_summary[lay] = {"hits": int(hit), "total": int(tot), "pct": round(pct, 2)}

    # Print sample verified 200 AH Kubra <-> Rabi' hits to verify 100% clean text (zero footnotes!)
    if len(m_kub_rabi):
        print("  Sample clean 200 AH Mudawwana Kubra <-> Musnad al-Rabi' matches (auditing raw text):")
        for r in m_kub_rabi.sort_values("rare_bg_bits", ascending=False).head(8).itertuples(index=False):
            lay = rabi_layer.get(int(r.idx_a), "?")
            print(f"    [Rabi no.{r.isnad_a} | {lay:27s} | Dice={r.dice:.3f} tr={r.exact_tract}]")
            print(f"      RABI : {r.matn_a[:105]}")
            print(f"      KUBRA: {r.matn_b[:105]}")

    return {
        "n_kubra_open_clean": int(len(kubra)),
        "muwatta_hits": int(len(m_kub_muw)),
        "muwatta_total": int(len(muw_ext_df)),
        "rabi_hits": int(len(m_kub_rabi)),
        "rabi_total": int(len(rabi_ext_df)),
        "rabi_layers": layer_summary,
    }


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()
    p1 = json.loads((CACHE_DIR / "p2_1_ctmc_phylo_open.json").read_text(encoding="utf-8"))
    rates = np.array(p1["learned_rates"], dtype=np.float64)
    floor = float(p1["extra_floor"])
    stem_df = Counter()
    for w, c in model["word_df"].items():
        if model["word_bits"].get(w, 0.0) >= 2.5:
            st = ar_stem(w)[1]
            if len(st) >= 2:
                stem_df[st] += c

    res_6a = run_reverse_smuggling_ring(con, model)
    res_6b = run_kitab_sulaym_painting(con, model, rates, floor, dict(stem_df), model["n_themes"])
    res_6c = run_ibadi_200ah_triangle(con, model)

    out = {"reverse_smuggling_ring": res_6a, "kitab_sulaym_painting": res_6b, "ibadi_200ah_triangle": res_6c}
    (CACHE_DIR / "p2_6_forensics_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 6 Forensics results in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
