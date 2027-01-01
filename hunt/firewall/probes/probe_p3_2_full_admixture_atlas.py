"""Pillar 3-2: The Full-Corpus C++ Admixture Atlas of Early Islam (ALL 425 Books, ALL Multi-Witness Themes!).

Exports EVERY open-split multi-witness theme (>= 3 distinct books, len >= 8) across ALL 425 books
into a compact binary stream, runs native Apple-Silicon C++ (`admixture_atlas`, 4 threads) to compute:
  1. Exact two-pass Felsenstein-81 CTMC Tree Belief Propagation on every theme's full isnad tree.
  2. Exact All-Donor Chain-Disjoint Horizontal Gene Transfer (delta_ll_hgt, alpha_hat, t_graft_hat)
     for EVERY witness across ALL 425 books.
  3. Exact Molecular-Clock Age Anomaly (text-inferred t_pair vs claimed LCA death year) per book & narrator.
  4. Complete All-Corpus Continuous Orbital Neptune Census across ALL primary-book themes!

Outputs:
  - hunt/local/firewall_cache/p3_2_atlas_witnesses_open.parquet
  - hunt/local/firewall_cache/p3_2_atlas_neptune_open.parquet
  - hunt/local/firewall_cache/p3_2_atlas_summary_open.json
"""
from __future__ import annotations

import json
import math
import struct
import subprocess
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from itibar.text.normalize import stem as ar_stem

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import MANDATORY_STOP, build_or_load_surprisal_model, word_surprisal
from hunt.firewall.lib.vault import CACHE_DIR, FIREWALL_DIR
from hunt.firewall.probes.probe_p2_1_ctmc_phylo_hgt import ERA_EDGES, site_prior_pi


def ensure_binary() -> str:
    bin_path = CACHE_DIR / "admixture_atlas"
    src_path = FIREWALL_DIR / "cpp" / "admixture_atlas.cpp"
    if not bin_path.exists() or src_path.stat().st_mtime > bin_path.stat().st_mtime:
        print("Compiling C++ admixture_atlas binary...")
        subprocess.run(
            ["clang++", "-O3", "-march=native", "-std=c++17", "-pthread", str(src_path), "-o", str(bin_path)],
            check=True,
        )
    return str(bin_path)


def main() -> None:
    t0 = time.time()
    bin_path = ensure_binary()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    p1 = json.loads((CACHE_DIR / "p2_1_ctmc_phylo_open.json").read_text(encoding="utf-8"))
    rates = np.array(p1["learned_rates"], dtype=np.float64)
    extra_floor = float(p1["extra_floor"])

    # Stem DF & word->stem cache for blazing-fast export
    wb = model["word_bits"]
    wdf = model["word_df"]
    n_themes_total = model["n_themes"]
    stem_df = Counter()
    word_to_stem: dict[str, str] = {}
    for w, c in wdf.items():
        if wb.get(w, 0.0) >= 2.5 and len(w) > 1 and w not in MANDATORY_STOP:
            st = ar_stem(w)[1]
            if len(st) >= 2:
                word_to_stem[w] = st
                stem_df[st] += c

    # Book metadata
    books_df = con.execute("SELECT book_id, name, author_no, year, quoting FROM books").fetchdf()
    book_meta = {}
    for r in books_df.itertuples(index=False):
        bid = int(r.book_id)
        yr = float(r.year) if pd.notna(r.year) else 350.0
        if bid == 56:
            yr = 220.0  # Musnad al-Rabi' evaluation time (vs claimed 93 AH Jabir)
        elif bid == 55:
            yr = 200.0  # Musnad Zayd
        q_str = "" if pd.isna(r.quoting) else str(r.quoting).strip()
        is_prim = 1 if (bid in (55, 56) or (yr <= 420.0 and q_str == "")) else 0
        ano = int(r.author_no) if pd.notna(r.author_no) else -bid
        book_meta[bid] = (str(r.name), ano, yr, is_prim)

    # Rawi death years & classical grades
    rdf = con.execute("SELECT id AS rawi_id, name, death_year, rank_no, rank FROM rawis").fetchdf()
    rawi_death = {int(r.rawi_id): float(r.death_year) for r in rdf.itertuples(index=False) if pd.notna(r.death_year)}
    rawi_info = {
        int(r.rawi_id): (str(r.name), int(r.death_year) if pd.notna(r.death_year) else -1, int(r.rank_no) if pd.notna(r.rank_no) else 0, str(r.rank or ""))
        for r in rdf.itertuples(index=False)
    }

    print("Querying ALL open-split multi-witness themes across ALL 425 books...")
    df = con.execute(
        """
        WITH valid_t AS (
            SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran,
                   CASE WHEN len(t.chains) >= 1 THEN t.chains[1] ELSE NULL END AS sanad_id
            FROM texts_open t
            WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 8 AND 100
        ),
        multi_g AS (
            SELECT group_id FROM valid_t
            GROUP BY group_id HAVING COUNT(DISTINCT book_id) >= 3
        ),
        dedup_b AS (
            SELECT vt.*,
                   ROW_NUMBER() OVER (PARTITION BY vt.group_id, vt.book_id ORDER BY len(vt.tok_cmp) DESC, vt.version_id) AS rn_b
            FROM valid_t vt JOIN multi_g mg ON vt.group_id = mg.group_id
        ),
        kept AS (
            SELECT * FROM dedup_b WHERE rn_b = 1
        ),
        c_rawis AS (
            SELECT k.version_id, list(sr.rawi_id ORDER BY sr.pos DESC) AS rawis_topdown
            FROM kept k JOIN sanad_rawis sr ON k.sanad_id = sr.sanad_id
            WHERE k.sanad_id IS NOT NULL
            GROUP BY k.version_id
        )
        SELECT k.group_id, k.version_id, k.book_id, k.tok_cmp, k.tok_quran, cr.rawis_topdown
        FROM kept k LEFT JOIN c_rawis cr ON k.version_id = cr.version_id
        ORDER BY k.group_id, k.book_id
        """
    ).fetchdf()
    print(f"Loaded {len(df):,} distinct-book witnesses across {df['group_id'].nunique():,} open themes in {time.time()-t0:.1f}s")

    # Pack compact binary input for C++ engine!
    bin_in = CACHE_DIR / "p3_2_atlas_input.bin"
    w_tsv = CACHE_DIR / "p3_2_atlas_witnesses_open.tsv"
    n_tsv = CACHE_DIR / "p3_2_atlas_neptune_open.tsv"

    t_pack = time.time()
    theme_blobs = []
    n_written_w = 0
    for gid, grp in df.groupby("group_id", sort=False):
        rows = list(grp.itertuples(index=False))
        # Prioritize primary/early books + books 55/56 if > 48 books in a mega-theme
        if len(rows) > 48:
            rows.sort(key=lambda r: (0 if r.book_id in (55, 56) else (1 if book_meta.get(int(r.book_id), ("", 0, 999, 0))[3] == 1 else 2), book_meta.get(int(r.book_id), ("", 0, 999, 0))[2]))
            rows = rows[:48]
        if len(rows) < 3:
            continue

        # Extract informative stems
        stems_list = []
        vocab_set = set()
        for r in rows:
            toks = r.tok_cmp
            qm = r.tok_quran
            st_s = set()
            for idx_t in range(len(toks)):
                if qm is not None and idx_t < len(qm) and qm[idx_t]:
                    continue
                w = toks[idx_t]
                st = word_to_stem.get(w)
                if st is None:
                    if len(w) > 1 and w not in MANDATORY_STOP and word_surprisal(w, model) >= 2.5:
                        st = ar_stem(w)[1]
                        if len(st) >= 2:
                            word_to_stem[w] = st
                        else:
                            st = ""
                    else:
                        st = ""
                if st:
                    st_s.add(st)
                    vocab_set.add(st)
            stems_list.append(st_s)

        if len(vocab_set) < 6:
            continue
        vocab = sorted(vocab_set)
        v_idx = {w: i for i, w in enumerate(vocab)}
        M = len(vocab)
        pi_arr = np.array([site_prior_pi(w, stem_df, n_themes_total) for w in vocab], dtype=np.float64)
        idf_arr = np.array([-math.log2((stem_df.get(w, 1) + 0.5) / (n_themes_total + 1.0)) for w in vocab], dtype=np.float64)

        parts = [struct.pack("<iii", int(gid), len(rows), M), pi_arr.tobytes(), idf_arr.tobytes()]
        for r, st_s in zip(rows, stems_list):
            bid = int(r.book_id)
            _, ano, byr, is_p = book_meta.get(bid, ("", -bid, 350.0, 0))
            ch = list(r.rawis_topdown) if isinstance(r.rawis_topdown, (list, tuple, np.ndarray)) else []
            ch_d = [rawi_death.get(int(rid), -1.0) for rid in ch]
            st_ids = [v_idx[w] for w in st_s]
            parts.append(struct.pack("<iiiid", int(r.version_id), bid, int(ano), int(is_p), float(byr)))
            parts.append(struct.pack("<i", len(ch)))
            if ch:
                parts.append(struct.pack(f"<{len(ch)}i", *[int(x) for x in ch]))
                parts.append(struct.pack(f"<{len(ch_d)}d", *ch_d))
            parts.append(struct.pack("<i", len(st_ids)))
            if st_ids:
                parts.append(struct.pack(f"<{len(st_ids)}i", *st_ids))
            n_written_w += 1
        theme_blobs.append(b"".join(parts))

    with open(bin_in, "wb") as f:
        f.write(ERA_EDGES.astype(np.float64).tobytes())
        f.write(rates.astype(np.float64).tobytes())
        f.write(struct.pack("<di", extra_floor, len(theme_blobs)))
        for b in theme_blobs:
            f.write(b)
    print(f"Packed {len(theme_blobs):,} themes ({n_written_w:,} witnesses) into {bin_in.stat().st_size / 1e6:.1f} MB in {time.time()-t_pack:.1f}s")

    # Execute native C++ Admixture Atlas with 4 threads!
    t_cpp = time.time()
    subprocess.run([bin_path, str(bin_in), str(w_tsv), str(n_tsv), "4"], check=True)
    print(f"C++ execution finished in {time.time()-t_cpp:.2f}s!")

    # Load outputs into DataFrames & save compressed parquets
    wdf_res = pd.read_csv(w_tsv, sep="\t")
    ndf_res = pd.read_csv(n_tsv, sep="\t")
    wdf_res.to_parquet(CACHE_DIR / "p3_2_atlas_witnesses_open.parquet", index=False)
    ndf_res.to_parquet(CACHE_DIR / "p3_2_atlas_neptune_open.parquet", index=False)

    # -----------------------------------------------------------------------
    # ANALYZE THE FULL-CORPUS ADMIXTURE ATLAS (425 BOOKS + NARRATORS + NEPTUNE!)
    # -----------------------------------------------------------------------
    print("\n=== 1. TOP PRIMARY BOOKS BY UNEXPLAINED HORIZONTAL GENE TRANSFER (HGT, min 30 themes) ===")
    prim_w = wdf_res[wdf_res["is_primary"] == 1].copy()
    prim_w["is_hgt5"] = (prim_w["delta_ll_hgt"] >= 5.0).astype(int)
    prim_w["is_hgt2"] = (prim_w["delta_ll_hgt"] >= 2.0).astype(int)
    prim_w["clock_anom"] = np.where(prim_w["mean_rel_lca"] > 0, prim_w["mean_rel_t_pair"] - prim_w["mean_rel_lca"], np.nan)

    bk_agg = prim_w.groupby("book_id").agg(
        n=("version_id", "count"),
        mean_dll=("delta_ll_hgt", "mean"),
        pct_hgt5=("is_hgt5", "mean"),
        pct_hgt2=("is_hgt2", "mean"),
        med_t_don=("t_pair_donor", "median"),
        mean_anom=("clock_anom", "mean"),
        n_anom=("clock_anom", lambda s: int(s.notna().sum())),
    ).reset_index()
    bk_agg = bk_agg[bk_agg["n"] >= 30].copy()
    bk_agg["book_name"] = bk_agg["book_id"].map(lambda b: book_meta.get(int(b), ("?", 0, 0, 0))[0])
    bk_agg["book_yr"] = bk_agg["book_id"].map(lambda b: int(book_meta.get(int(b), ("?", 0, 0, 0))[2]))
    bk_agg["pct_hgt5"] *= 100.0
    bk_agg["pct_hgt2"] *= 100.0

    top_hgt_books = bk_agg.sort_values("pct_hgt5", ascending=False).head(15)
    for r in top_hgt_books.itertuples(index=False):
        print(f"  [{r.book_id:3d}] {r.book_name[:38]:38s} (d.{r.book_yr:3d}, n={r.n:4d}) | HGT>=5: {r.pct_hgt5:5.1f}% | mean_dLL={r.mean_dll:5.2f} | ClockAnom={r.mean_anom:+5.1f}y")

    print("\n=== 2. MOST 'TOO-FRESH' vs 'TOO-OLD' PRIMARY BOOKS BY MOLECULAR-CLOCK ANOMALY (min 50 relative pairs) ===")
    anom_b = bk_agg[bk_agg["n_anom"] >= 50].sort_values("mean_anom", ascending=False)
    print("  Top 8 'Too Fresh' (wording systematically younger than claimed LCA -> harmonization/stable text):")
    for r in anom_b.head(8).itertuples(index=False):
        print(f"    [{r.book_id:3d}] {r.book_name[:40]:40s} (d.{r.book_yr:3d}, n={r.n_anom:4d}) | ClockAnom = {r.mean_anom:+5.1f} yrs | HGT>=5 = {r.pct_hgt5:4.1f}%")
    print("  Top 8 'Too Old' (wording systematically more eroded than claimed LCA -> heavy paraphrasing/abridgement):")
    for r in anom_b.tail(8).iloc[::-1].itertuples(index=False):
        print(f"    [{r.book_id:3d}] {r.book_name[:40]:40s} (d.{r.book_yr:3d}, n={r.n_anom:4d}) | ClockAnom = {r.mean_anom:+5.1f} yrs | HGT>=5 = {r.pct_hgt5:4.1f}%")

    # Top donor pairs for strong primary-to-primary HGT (dLL >= 5.0, distinct authors!)
    print("\n=== 3. TOP DIRECTED PRIMARY-TO-PRIMARY HORIZONTAL TRANSFER PAIRS (dLL >= 5.0, ALL 425 BOOKS) ===")
    prim_ids = {b for b, v in book_meta.items() if v[3] == 1}
    hgt_edges = prim_w[(prim_w["delta_ll_hgt"] >= 5.0) & (prim_w["best_donor_book"].isin(prim_ids))]
    pair_cnt = hgt_edges.groupby(["book_id", "best_donor_book"]).agg(
        n_hgt=("version_id", "count"),
        mean_dll=("delta_ll_hgt", "mean"),
        med_dice=("best_disj_dice", "median"),
    ).reset_index().sort_values("n_hgt", ascending=False)
    for r in pair_cnt.head(15).itertuples(index=False):
        n1 = book_meta.get(int(r.book_id), ("?",))[0][:28]
        n2 = book_meta.get(int(r.best_donor_book), ("?",))[0][:28]
        print(f"  [{r.book_id:3d}] {n1:28s} <- [{r.best_donor_book:3d}] {n2:28s} | n={r.n_hgt:3d} | mean_dLL={r.mean_dll:5.2f} | med_Dice={r.med_dice:.3f}")

    # -----------------------------------------------------------------------
    # 4. NARRATOR-LEVEL HGT TOMOGRAPHY VS CLASSICAL RIJAL GRADES (NEUTRAL CORRELATION!)
    # -----------------------------------------------------------------------
    print("\n=== 4. NARRATOR-LEVEL HGT ANOMALY VS CLASSICAL RIJAL GRADES (Strictly Primary Sunni, Ex-55/56) ===")
    # Join witness HGT scores to sanad_rawis (sub-companion narrators, death_year 100..260)
    sunni_pw = prim_w[~prim_w["book_id"].isin([55, 56])][["version_id", "group_id", "delta_ll_hgt", "is_hgt5", "clock_anom"]]
    con.register("pw_hgt", sunni_pw)
    nw_df = con.execute(
        """
        SELECT sr.rawi_id, r.name, r.death_year, r.rank_no, r.rank,
               COUNT(DISTINCT pw.group_id) AS n_themes,
               AVG(pw.delta_ll_hgt) AS mean_dll,
               AVG(pw.is_hgt5) AS rate_hgt5,
               AVG(pw.clock_anom) AS mean_anom
        FROM pw_hgt pw
        JOIN texts_open t ON pw.version_id = t.version_id
        JOIN sanad_rawis sr ON sr.sanad_id = t.chains[1]
        JOIN rawis r ON sr.rawi_id = r.id
        WHERE len(t.chains) >= 1 AND sr.pos > 0
          AND r.death_year BETWEEN 100 AND 260 AND r.rank_no IS NOT NULL
        GROUP BY sr.rawi_id, r.name, r.death_year, r.rank_no, r.rank
        HAVING COUNT(DISTINCT pw.group_id) >= 20
        """
    ).fetchdf()
    # Compare classical grade buckets (Trusted rank_no <= 4 vs Disputed/Accused rank_no >= 7!)
    tr = nw_df[nw_df["rank_no"] <= 4]
    md = nw_df[nw_df["rank_no"].isin([5, 6])]
    ac = nw_df[nw_df["rank_no"] >= 7]
    print(f"  Narrators (d.100-260, >=20 themes, total={len(nw_df):,}):")
    for lbl, sub in [("Trusted (rank 1-4)", tr), ("Intermediate (rank 5-6)", md), ("Critic-Flagged (rank 7-12)", ac)]:
        if len(sub):
            print(f"    {lbl:28s} n={len(sub):4d} | mean_HGT_dLL={sub['mean_dll'].mean():.3f} | rate_HGT>=5={100*sub['rate_hgt5'].mean():5.2f}% | mean_ClockAnom={sub['mean_anom'].mean():+5.1f}y")

    # -----------------------------------------------------------------------
    # 5. ALL-CORPUS CONTINUOUS ORBITAL NEPTUNE CENSUS (ALL MULTI-BOOK PRIMARY THEMES!)
    # -----------------------------------------------------------------------
    print("\n=== 5. ALL-CORPUS CONTINUOUS ORBITAL NEPTUNE CENSUS ===")
    n_elig = ndf_res[ndf_res["n_prim"] >= 3]
    n_ge3 = n_elig[n_elig["neptune_bf"] >= 3.0]
    n_ge5 = n_elig[n_elig["neptune_bf"] >= 5.0]
    print(f"  Eligible primary-Sunni themes (n_prim >= 3): {len(n_elig):,}")
    print(f"  Neptune BF >= 3.0: {len(n_ge3):,} ({100*len(n_ge3)/max(1,len(n_elig)):.2f}%) | BF >= 5.0: {len(n_ge5):,} ({100*len(n_ge5)/max(1,len(n_elig)):.2f}%)")
    print(f"  Quantiles: p50={n_elig['neptune_bf'].median():.2f}, p95={np.percentile(n_elig['neptune_bf'],95):.2f}, p99={np.percentile(n_elig['neptune_bf'],99):.2f}, max={n_elig['neptune_bf'].max():.2f}")

    # Check if ANY recurring chain-disjoint book triple/pair appears across ALL 11,000+ themes at BF >= 3.0!
    bp_top = Counter()
    for r in n_ge3.itertuples(index=False):
        if not isinstance(r.cl_books, str) or not r.cl_books:
            continue
        bs = [int(x) for x in r.cl_books.split(",")]
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                bp_top[(bs[i], bs[j])] += 1
    print("  Top 10 primary book pairs inside ALL-CORPUS BF >= 3.0 clusters:")
    for (b1, b2), cnt in bp_top.most_common(10):
        print(f"    obs={cnt:3d} | [{b1:3d}] {book_meta.get(b1,('?',))[0][:30]:30s} <-> [{b2:3d}] {book_meta.get(b2,('?',))[0][:30]}")

    summary = {
        "n_themes_total": int(len(ndf_res)),
        "n_witnesses_total": int(len(wdf_res)),
        "top_hgt_books": top_hgt_books[["book_id", "book_name", "book_yr", "n", "pct_hgt5", "mean_dll", "mean_anom"]].round(3).to_dict(orient="records"),
        "top_hgt_pairs": [
            {"tgt": int(r.book_id), "tgt_name": book_meta.get(int(r.book_id), ("?",))[0], "src": int(r.best_donor_book), "src_name": book_meta.get(int(r.best_donor_book), ("?",))[0], "n": int(r.n_hgt), "mean_dll": round(float(r.mean_dll), 2), "med_dice": round(float(r.med_dice), 3)}
            for r in pair_cnt.head(15).itertuples(index=False)
        ],
        "narrator_grades_hgt": {
            "trusted_1_4": {"n": int(len(tr)), "mean_dll": round(float(tr["mean_dll"].mean()), 4), "rate_hgt5_pct": round(100 * float(tr["rate_hgt5"].mean()), 2), "mean_anom": round(float(tr["mean_anom"].mean()), 2)},
            "mid_5_6": {"n": int(len(md)), "mean_dll": round(float(md["mean_dll"].mean()), 4), "rate_hgt5_pct": round(100 * float(md["rate_hgt5"].mean()), 2), "mean_anom": round(float(md["mean_anom"].mean()), 2)},
            "flagged_7_12": {"n": int(len(ac)), "mean_dll": round(float(ac["mean_dll"].mean()), 4), "rate_hgt5_pct": round(100 * float(ac["rate_hgt5"].mean()), 2), "mean_anom": round(float(ac["mean_anom"].mean()), 2)},
        },
        "all_corpus_neptune": {
            "n_elig": int(len(n_elig)),
            "n_ge3": int(len(n_ge3)),
            "pct_ge3": round(100 * len(n_ge3) / max(1, len(n_elig)), 2),
            "n_ge5": int(len(n_ge5)),
            "pct_ge5": round(100 * len(n_ge5) / max(1, len(n_elig)), 2),
            "max_bf": round(float(n_elig["neptune_bf"].max()), 3),
        },
    }
    (CACHE_DIR / "p3_2_atlas_summary_open.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Full-Corpus C++ Admixture Atlas summary in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
