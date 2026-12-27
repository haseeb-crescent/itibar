"""Probe G: Orthogonal Decomposition of Transmission Error — Noise (Bad Memory) vs Theft (Chain-Text Mismatch / Ghosts).

Strictly operates on the 80% open split (vault excluded).
Uses the exact lossless Scoreboard v2 telemetry (hunt/local/scoreboard_v2_open.parquet) to decompose
each version's bit cost into TWO orthogonal physical components:
  1. Textual Noise / Bad Memory:  bits_oracle_bpw  (cost even against the BEST earlier text in the theme!)
  2. Chain-Text Mismatch / Ghost: ghost_bpw = (bits_real_chain_phylo - bits_oracle_best) / n_words

Tests:
  1. Classical Critics' Diagnostic Categories (from rawis.rank & rank_no!):
     - Trusted (rank_no 1-4)
     - Weak memory / confused (has_ikhtilat=1 OR rank mentions سيئ الحفظ / يخطئ / يهم / مختلط / لين)
     - Concealers (mudallis / has_tadlis=1)
     - Hadith thieves / fabricators / abandoned (rank mentions يسرق / كذاب / يضع / وضاع / متهم / متروك / rank_no 11-12)
     Prediction:
       Bad-memory narrators -> HIGH Noise (bits_oracle_bpw), LOW Ghost Surplus!
       Thieves/Fabricators -> HIGH Ghost Surplus (taking an existing text and grafting a fake chain)!
     Controlled for LCA era, text length, and number of earlier versions in group!
  2. Answer-Key Validation (8 surviving early authors, open split):
     Compare chains that CHECK OUT (saying & teacher in author's surviving book) vs chains that FAIL!
     Does our lossless compressor's Ghost Surplus separate failing Answer-Key chains from passing ones?!
  3. Dark-Matter Ghost Hubs:
     For the 10,547 True Equal-Length Ghosts (cref_lrat >= 0.75, ghost_bpw >= 2.0), which MISSING
     narrators (present on oracle_ref's chain, absent from target's chain) and which source books
     are massively enriched compared to matched non-ghost versions in the same themes?!
  4. Ghost-Carrier Books & Narrators: which books and narrators have the highest excess true ghost rate?
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    sb = pd.read_parquet(LOCAL_DIR / "scoreboard_v2_open.parquet")

    # Compute per-word metrics & length compatibility
    len_arr = sb["n_words"].values
    bid_arr = sb["book_id"].values
    by_arr = sb["book_year"].values

    sb["oracle_bpw"] = sb["bits_oracle_best"] / sb["n_words"]
    sb["chain_bpw"] = sb["bits_real_chain_phylo"] / sb["n_words"]
    sb["shuf_bpw"] = sb["bits_shuf_chain"] / sb["n_words"]
    sb["ghost_bpw"] = (sb["bits_real_chain_phylo"] - sb["bits_oracle_best"]) / sb["n_words"]
    sb["chain_mi_bpw"] = (sb["bits_shuf_chain"] - sb["bits_real_chain_phylo"]) / sb["n_words"]
    sb["cref_len"] = np.where(sb["chain_ref"] >= 0, len_arr[np.maximum(sb["chain_ref"], 0)], 0)
    sb["cref_lrat"] = np.minimum(sb["n_words"], sb["cref_len"]) / np.maximum(1, np.maximum(sb["n_words"], sb["cref_len"]))
    sb["oref_book"] = np.where(sb["oracle_ref"] >= 0, bid_arr[np.maximum(sb["oracle_ref"], 0)], -1)
    sb["cref_book"] = np.where(sb["chain_ref"] >= 0, bid_arr[np.maximum(sb["chain_ref"], 0)], -1)
    sb["is_true_ghost"] = (sb["oracle_ref"] != sb["chain_ref"]) & (sb["ghost_bpw"] >= 2.0) & (sb["cref_lrat"] >= 0.75)

    # Filter to comparable non-copy_of texts with >=2 earlier texts and >=10 words
    base = sb[(sb["n_earlier"] >= 2) & (sb["copy_of"] < 0) & (sb["n_words"] >= 10) & (sb["cref_lrat"] >= 0.75)].copy()
    print(f"Base comparable-length non-copy pool: {len(base):,} texts (true ghosts={base['is_true_ghost'].sum():,}, {base['is_true_ghost'].mean()*100:.2f}%)")

    # Join single-chain metadata & narrator diagnostic classes!
    con.register("sb_base_tbl", base[["idx", "version_id", "group_id", "book_id", "book_year", "n_words", "n_earlier",
                                      "chain_lca_dy", "chain_is_copy", "oracle_bpw", "chain_bpw", "ghost_bpw",
                                      "chain_mi_bpw", "is_true_ghost", "chain_ref", "oracle_ref"]])

    # Classify every narrator in rawis by exact classical diagnostic tags!
    rawi_cls = con.execute(
        """
        SELECT
            r.id AS rawi_id,
            r.name,
            r.rank_no,
            COALESCE(r.rank, '') AS rank_txt,
            r.death_year,
            COALESCE(r.has_ikhtilat, 0) AS has_ikhtilat,
            COALESCE(r.has_tadlis, 0) AS has_tadlis,
            COALESCE(n.mudallis, FALSE) AS is_mudallis
        FROM rawis r
        LEFT JOIN narrators n ON r.id = n.rawi_id
        """
    ).fetchdf()

    def classify_narrator(row) -> str:
        txt = str(row.rank_txt)
        rnk = int(row.rank_no) if pd.notna(row.rank_no) else 0
        if any(k in txt for k in ("يسرق", "سرق")):
            return "thief_sariq"
        if any(k in txt for k in ("كذاب", "يضع", "وضاع", "متهم بالكذب", "متهم بالوضع")) or rnk == 12:
            return "accused_liar"
        if any(k in txt for k in ("متروك", "ذاهب", "واهي", "هالك")) or rnk == 11:
            return "abandoned_matruk"
        if int(row.has_ikhtilat) == 1 or any(k in txt for k in ("اختلط", "مختلط", "سيئ الحفظ", "كثير الخطأ", "يخطئ", "يهم", "فاحش الغلط")):
            return "bad_memory_ikhtilat"
        if bool(row.is_mudallis) or int(row.has_tadlis) == 1:
            return "mudallis"
        if rnk in (8, 9, 10) or "ضعيف" in txt:
            return "weak_general"
        if rnk in (6, 7) or "مجهول" in txt:
            return "unknown_majhul"
        if rnk in (1, 2, 3, 4):
            return "trusted_thiqa_saduq"
        return "other"

    rawi_cls["diag"] = [classify_narrator(r) for r in rawi_cls.itertuples(index=False)]
    print("\nNarrator diagnostic class counts in rawis:")
    print(rawi_cls["diag"].value_counts().to_string())
    con.register("rawi_diag_tbl", rawi_cls[["rawi_id", "diag", "rank_no", "death_year"]])

    # =========================================================================
    # TEST 1: NOISE vs THEFT DECOMPOSITION BY CRITIC DIAGNOSTIC CLASS!
    # =========================================================================
    print("\n=== 1. NOISE (oracle_bpw) vs THEFT/MISMATCH (ghost_bpw) BY WEAKEST/WORST NARRATOR DIAGNOSTIC ON CHAIN ===")
    # Attach chain's worst/diagnostic narrators (excluding pos 0 compiler and gap/unnamed stubs!)
    chain_diag = con.execute(
        """
        WITH chain_tags AS (
            SELECT
                b.idx, b.version_id, b.group_id, b.book_year, b.chain_lca_dy, b.n_words, b.n_earlier,
                b.oracle_bpw, b.chain_bpw, b.ghost_bpw, b.chain_mi_bpw, b.is_true_ghost,
                c.connected, c.gap_irsal, c.gap_inqita, c.has_mubham,
                MAX(CASE WHEN rd.diag = 'thief_sariq' THEN 1 ELSE 0 END) AS has_thief,
                MAX(CASE WHEN rd.diag = 'accused_liar' THEN 1 ELSE 0 END) AS has_liar,
                MAX(CASE WHEN rd.diag = 'abandoned_matruk' THEN 1 ELSE 0 END) AS has_abandoned,
                MAX(CASE WHEN rd.diag = 'bad_memory_ikhtilat' THEN 1 ELSE 0 END) AS has_badmem,
                MAX(CASE WHEN rd.diag = 'mudallis' THEN 1 ELSE 0 END) AS has_mudallis,
                MAX(CASE WHEN rd.diag = 'weak_general' THEN 1 ELSE 0 END) AS has_weak,
                MAX(CASE WHEN rd.diag = 'unknown_majhul' THEN 1 ELSE 0 END) AS has_unknown,
                MIN(CASE WHEN rd.diag = 'trusted_thiqa_saduq' THEN 1 ELSE 0 END) AS all_trusted
            FROM sb_base_tbl b
            JOIN texts_open t ON b.version_id = t.version_id
            JOIN chains_open c ON t.attrib_chains[1] = c.sanad_id
            JOIN sanad_rawis sr ON c.sanad_id = sr.sanad_id AND sr.pos >= 1
            JOIN rawi_diag_tbl rd ON sr.rawi_id = rd.rawi_id
            WHERE t.attrib_basis = 'single'
            GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16
        )
        SELECT * FROM chain_tags
        """
    ).fetchdf()

    # Assign mutually exclusive priority label (distinguishing gaps from weak narrators!)
    def chain_bucket(r) -> str:
        if r.has_thief:
            return "1_Hadith_Thief_(sariq)"
        if r.has_liar:
            return "2_Accused_Liar_(kadhdhab/wadda)"
        if r.has_abandoned:
            return "3_Abandoned_(matruk)"
        if r.has_badmem:
            return "4_Bad_Memory_(ikhtilat/su_hifz)"
        if r.has_weak:
            return "5_Weak_General_(daif)"
        if r.has_unknown:
            return "6_Unknown_(majhul)"
        if not r.connected or r.gap_irsal > 0 or r.gap_inqita > 0 or r.has_mubham:
            return "7_Gap_or_Unnamed_(no_weak_man)"
        if r.has_mudallis:
            return "8_Trusted_with_Mudallis"
        if r.all_trusted:
            return "9_All_Trusted_(thiqa/saduq)"
        return "9b_Other"

    chain_diag["bucket"] = [chain_bucket(r) for r in chain_diag.itertuples(index=False)]

    # Compute WITHIN-THEME residuals (controlling for theme difficulty + LCA era bin!)
    chain_diag["lca_bin"] = np.where(chain_diag["chain_lca_dy"] <= 0, -1, (chain_diag["chain_lca_dy"] // 50) * 50)
    chain_diag["oracle_fe"] = chain_diag["oracle_bpw"] - chain_diag.groupby("group_id")["oracle_bpw"].transform("mean")
    chain_diag["ghost_fe"] = chain_diag["ghost_bpw"] - chain_diag.groupby("group_id")["ghost_bpw"].transform("mean")
    chain_diag["chain_fe"] = chain_diag["chain_bpw"] - chain_diag.groupby("group_id")["chain_bpw"].transform("mean")
    # Also control for BOTH theme AND lca_bin!
    chain_diag["ghost_fe_lca"] = chain_diag["ghost_bpw"] - chain_diag.groupby(["group_id", "lca_bin"])["ghost_bpw"].transform("mean")
    chain_diag["oracle_fe_lca"] = chain_diag["oracle_bpw"] - chain_diag.groupby(["group_id", "lca_bin"])["oracle_bpw"].transform("mean")

    print("\nRaw & Within-Theme Fixed-Effects Decomposition (Noise = oracle_bpw, Theft/Mismatch = ghost_bpw):")
    for bkt in sorted(chain_diag["bucket"].unique()):
        s = chain_diag[chain_diag["bucket"] == bkt]
        if len(s) < 30:
            continue
        se_g = s["ghost_fe"].std() / math.sqrt(len(s))
        se_o = s["oracle_fe"].std() / math.sqrt(len(s))
        print(
            f"  {bkt:33s}: n={len(s):6,d} | "
            f"Noise={s['oracle_bpw'].mean():5.2f} (FE={s['oracle_fe'].mean():+.3f}±{1.96*se_o:.3f}) | "
            f"Ghost={s['ghost_bpw'].mean():5.2f} (FE={s['ghost_fe'].mean():+.3f}±{1.96*se_g:.3f}, FE+LCA={s['ghost_fe_lca'].mean():+.3f}) | "
            f"TrueGhost%={s['is_true_ghost'].mean()*100:5.2f}%"
        )

    # =========================================================================
    # TEST 2: ANSWER-KEY VALIDATION (PASSING vs FAILING CITATIONS OF 8 EARLY AUTHORS!)
    # =========================================================================
    print("\n=== 2. ANSWER-KEY VALIDATION: PASSING vs FAILING CITATIONS OF 8 SURVIVING AUTHORS ===")
    WHOLE_AUTHORS = [6659, 1012, 6805, 3585, 4533, 4698, 5049, 488]
    # Build (author_id, group_id, teacher_id) table from surviving books in open split
    ak_df = con.execute(
        f"""
        WITH auth_books AS (
            SELECT
                b.compiler_rawi AS auth_id,
                t.group_id,
                CASE WHEN sr0.rawi_id = b.compiler_rawi THEN sr1.rawi_id ELSE sr0.rawi_id END AS teacher_id
            FROM texts_open t
            JOIN books b ON t.book_id = b.book_id
            JOIN sanad_rawis sr0 ON t.attrib_chains[1] = sr0.sanad_id AND sr0.pos = 0
            LEFT JOIN sanad_rawis sr1 ON t.attrib_chains[1] = sr1.sanad_id AND sr1.pos = 1
            WHERE b.compiler_rawi IN ({','.join(map(str, WHOLE_AUTHORS))})
              AND t.attrib_basis = 'single'
        ),
        auth_sets AS (
            SELECT DISTINCT auth_id, group_id, teacher_id FROM auth_books
        ),
        auth_groups AS (
            SELECT DISTINCT auth_id, group_id FROM auth_books
        ),
        later_cites AS (
            SELECT
                b.idx, b.version_id, b.group_id, b.book_year, b.n_words,
                b.oracle_bpw, b.chain_bpw, b.ghost_bpw, b.chain_mi_bpw, b.is_true_ghost,
                sr_a.rawi_id AS auth_id,
                sr_t.rawi_id AS teacher_id,
                c.weakest_rank_no_full AS weakest_rank
            FROM sb_base_tbl b
            JOIN texts_open t ON b.version_id = t.version_id
            JOIN books bk ON t.book_id = bk.book_id
            JOIN chains_open c ON t.attrib_chains[1] = c.sanad_id
            JOIN sanad_rawis sr_a ON c.sanad_id = sr_a.sanad_id AND sr_a.pos >= 1
            JOIN sanad_rawis sr_t ON c.sanad_id = sr_t.sanad_id AND sr_t.pos = sr_a.pos + 1
            WHERE t.attrib_basis = 'single'
              AND sr_a.rawi_id IN ({','.join(map(str, WHOLE_AUTHORS))})
              AND COALESCE(bk.compiler_rawi, -1) != sr_a.rawi_id
        )
        SELECT
            lc.*,
            (ase.auth_id IS NOT NULL) AS checks_out_exact,
            (ag.auth_id IS NOT NULL) AS in_author_theme
        FROM later_cites lc
        LEFT JOIN auth_sets ase ON lc.auth_id = ase.auth_id AND lc.group_id = ase.group_id AND lc.teacher_id = ase.teacher_id
        LEFT JOIN auth_groups ag ON lc.auth_id = ag.auth_id AND lc.group_id = ag.group_id
        """
    ).fetchdf()
    for lbl, m in [
        ("Checks out (same theme & teacher in book)", ak_df["checks_out_exact"]),
        ("Theme in book, DIFFERENT teacher", (~ak_df["checks_out_exact"]) & ak_df["in_author_theme"]),
        ("FAILS (theme NOT in author's book!)", ~ak_df["in_author_theme"]),
    ]:
        s = ak_df[m]
        if len(s) >= 20:
            print(
                f"  {lbl:42s}: n={len(s):5,d}  Noise(oracle)={s['oracle_bpw'].mean():5.2f}  "
                f"Chain={s['chain_bpw'].mean():5.2f}  Ghost={s['ghost_bpw'].mean():+5.3f}  "
                f"TrueGhost%={s['is_true_ghost'].mean()*100:5.2f}%"
            )

    # Also check: when a citation FAILS and is a True Ghost, what is its AUC for predicting Answer-Key failure?!
    from sklearn.metrics import roc_auc_score
    y_fail = (~ak_df["checks_out_exact"]).astype(int).values
    print(f"  AUC predicting Answer-Key failure using ONLY ghost_bpw: {roc_auc_score(y_fail, ak_df['ghost_bpw'].values):.4f}")
    print(f"  AUC predicting Answer-Key failure using ONLY chain_bpw: {roc_auc_score(y_fail, ak_df['chain_bpw'].values):.4f}")
    print(f"  AUC predicting Answer-Key failure using ONLY oracle_bpw: {roc_auc_score(y_fail, ak_df['oracle_bpw'].values):.4f}")

    # =========================================================================
    # TEST 3: DARK-MATTER GHOST HUBS — WHO DO THE 10,547 TRUE GHOSTS POINT TO?!
    # =========================================================================
    print("\n=== 3. DARK-MATTER GHOST HUBS: MISSING NARRATORS POINTED TO BY TRUE EQUAL-LENGTH GHOSTS ===")
    # Load chains for all versions in sb
    sr_df = con.execute(
        """
        SELECT sr.sanad_id, sr.rawi_id
        FROM sanad_rawis sr
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        WHERE sr.pos >= 1
        """
    ).fetchdf()
    # Map version_id -> set of interior rawis (single-chain)
    tmap = con.execute(
        "SELECT version_id, attrib_chains[1] AS sid FROM texts_open WHERE attrib_basis = 'single'"
    ).fetchdf()
    vid_to_sid = dict(zip(tmap["version_id"].values, tmap["sid"].values))
    sid_to_rawis: dict[int, set[int]] = defaultdict(set)
    for sid, rid in zip(sr_df["sanad_id"].values, sr_df["rawi_id"].values):
        sid_to_rawis[int(sid)].add(int(rid))

    idx_to_vid = sb["version_id"].values
    tg = base[base["is_true_ghost"]].copy()
    ng = base[~base["is_true_ghost"]].sample(n=min(len(tg) * 2, len(base[~base["is_true_ghost"]])), random_state=42)

    missing_ghost = Counter()
    missing_ctrl = Counter()
    n_tg_valid = 0
    for row in tg.itertuples(index=False):
        s_t = vid_to_sid.get(int(row.version_id))
        s_o = vid_to_sid.get(int(idx_to_vid[int(row.oracle_ref)]))
        if s_t is None or s_o is None:
            continue
        rt = sid_to_rawis.get(s_t)
        ro = sid_to_rawis.get(s_o)
        if not rt or not ro:
            continue
        n_tg_valid += 1
        for r in (ro - rt):
            missing_ghost[r] += 1

    n_ctrl_valid = 0
    for row in ng.itertuples(index=False):
        s_t = vid_to_sid.get(int(row.version_id))
        s_o = vid_to_sid.get(int(idx_to_vid[int(row.oracle_ref)]))
        if s_t is None or s_o is None:
            continue
        rt = sid_to_rawis.get(s_t)
        ro = sid_to_rawis.get(s_o)
        if not rt or not ro:
            continue
        n_ctrl_valid += 1
        for r in (ro - rt):
            missing_ctrl[r] += 1

    name_map = dict(zip(rawi_cls["rawi_id"], rawi_cls["name"]))
    dy_map = dict(zip(rawi_cls["rawi_id"], rawi_cls["death_year"]))
    rows = []
    for r, cnt in missing_ghost.most_common(40):
        if cnt < 40:
            continue
        g_rate = cnt / max(1, n_tg_valid)
        c_rate = missing_ctrl.get(r, 0) / max(1, n_ctrl_valid)
        enrich = g_rate / max(c_rate, 1e-6)
        rows.append((r, name_map.get(r, ""), dy_map.get(r, -1), cnt, g_rate * 100, c_rate * 100, enrich))
    hdf = pd.DataFrame(rows, columns=["rawi_id", "name", "dy", "ghost_hits", "ghost_pct", "ctrl_pct", "enrich"])
    print(f"Top Missing Narrators on Oracle Chain (n_true_ghosts={n_tg_valid:,} vs ctrl={n_ctrl_valid:,}):")
    print(hdf.sort_values("enrich", ascending=False).head(15).to_string(index=False))

    # =========================================================================
    # TEST 4: TOP GHOST-CARRIER BOOKS (highest excess true ghost rate!)
    # =========================================================================
    print("\n=== 4. TOP GHOST-CARRIER BOOKS (books with >=200 comparable texts, sorted by TrueGhost%) ===")
    bmap = dict(zip(con.execute("SELECT book_id, name FROM books").fetchdf()["book_id"],
                    con.execute("SELECT book_id, name FROM books").fetchdf()["name"]))
    bymap = dict(zip(con.execute("SELECT book_id, year FROM books").fetchdf()["book_id"],
                     con.execute("SELECT book_id, year FROM books").fetchdf()["year"]))
    bstats = base.groupby("book_id").agg(
        n=("is_true_ghost", "count"),
        tg_rate=("is_true_ghost", "mean"),
        ghost_bpw=("ghost_bpw", "mean"),
        oracle_bpw=("oracle_bpw", "mean"),
        chain_mi=("chain_mi_bpw", "mean"),
    ).reset_index()
    bstats = bstats[bstats["n"] >= 200]
    bstats["name"] = bstats["book_id"].map(bmap)
    bstats["year"] = bstats["book_id"].map(bymap)
    print("HIGHEST true ghost rate books:")
    print(bstats.sort_values("tg_rate", ascending=False).head(12)[["book_id", "year", "name", "n", "tg_rate", "ghost_bpw", "oracle_bpw", "chain_mi"]].to_string(index=False))
    print("\nLOWEST true ghost rate books:")
    print(bstats.sort_values("tg_rate", ascending=True).head(12)[["book_id", "year", "name", "n", "tg_rate", "ghost_bpw", "oracle_bpw", "chain_mi"]].to_string(index=False))
    print(f"\nDone Probe G in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
