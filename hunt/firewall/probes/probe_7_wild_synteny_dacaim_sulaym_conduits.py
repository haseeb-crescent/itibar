"""Probe 7 (Wild Experiments W6-W9):
  W6: Book-Order Synteny Across Sectarian Walls (conserved micro-order beyond topical arrangement!)
  W7: Three-Way DNA Decomposition of Isma'ili Da'a'im al-Islam (Qayrawan, d. 363):
      Imami Kufan (al-Kafi/al-Faqih) vs Zaydi (Amali Ahmad/Musnad Zayd) vs Maliki Qayrawani (Muwatta'/Mudawwana)!
  W8: Kitab Sulaym b. Qays Forensic Dating & Source X-Ray (what does it share verbatim with Sunni & Imami books?)
  W9: Forensic Inspection of Top Non-Rabi' Sunni Conduits from Probes 3 & 4b
      (Tafsir Ibn Abi Zamanin <-> Yahya b. Sallam; Amwal Abu 'Ubayd <-> Ibn Zanjawayh; Musnad al-Shamiyyin <-> Ibn Hibban)
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import build_or_load_surprisal_model, score_pair
from hunt.firewall.lib.vault import CACHE_DIR


def test_synteny(pairs: list[tuple[int, int]], label: str, max_dx: int = 5, max_dy: int = 10, n_perm: int = 500) -> None:
    """Genomic synteny test: among matched report pairs (x_i, y_i) sorted by x_i,
    how often are consecutive matched reports (|x_{i+1}-x_i| <= max_dx) ALSO close in Book B (|y_{i+1}-y_i| <= max_dy),
    compared to permuting y within coarse macro-blocks (controlling for topical fiqh book order!)?
    """
    if len(pairs) < 15:
        print(f"  {label:46s}: too few pairs (n={len(pairs)})")
        return
    pairs = sorted(pairs, key=lambda p: p[0])
    xs = np.array([p[0] for p in pairs], dtype=int)
    ys = np.array([p[1] for p in pairs], dtype=int)

    # Pairs that are adjacent in Book A (dx <= max_dx)
    adj_mask = np.diff(xs) <= max_dx
    n_adj = int(adj_mask.sum())
    if n_adj < 8:
        print(f"  {label:46s}: n={len(pairs):3d}, adj(dx<={max_dx})={n_adj} (too few)")
        return
    obs_close = float(np.mean(np.abs(np.diff(ys)[adj_mask]) <= max_dy))
    obs_same_dir = float(np.mean((np.diff(ys)[adj_mask] > 0) & (np.diff(ys)[adj_mask] <= max_dy)))

    # Null 1: global permutation of y
    rng = np.random.default_rng(2026)
    null_glob = []
    # Null 2: STRONGER topical-order-preserving permutation — shuffle y ONLY within 10-quantile topical blocks!
    n = len(ys)
    blocks = np.array_split(np.arange(n), max(2, n // 15))
    null_topic = []
    for _ in range(n_perm):
        yp = rng.permutation(ys)
        null_glob.append(float(np.mean(np.abs(np.diff(yp)[adj_mask]) <= max_dy)))
        yt = ys.copy()
        for blk in blocks:
            yt[blk] = rng.permutation(yt[blk])
        null_topic.append(float(np.mean(np.abs(np.diff(yt)[adj_mask]) <= max_dy)))

    ng_m = float(np.mean(null_glob))
    nt_m, nt_sd = float(np.mean(null_topic)), float(np.std(null_topic, ddof=1))
    z_t = (obs_close - nt_m) / nt_sd if nt_sd > 0 else 0.0
    print(f"  {label:46s}: n={len(pairs):3d} adj={n_adj:3d} | obs_close={100*obs_close:4.1f}% (same_dir={100*obs_same_dir:4.1f}%) | glob_null={100*ng_m:4.1f}% | topic_null={100*nt_m:4.1f}%±{100*nt_sd:3.1f}% (Z={z_t:+5.1f})")


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext_open = ext[(~ext["is_holdout"]) & (ext["book_key"] != "mudawwana_ghanim_kubra")].copy()
    ext_hits = pd.read_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet")
    ext_hits = ext_hits[(ext_hits["src_book"] != "mudawwana_ghanim_kubra") & (ext_hits["tgt_book"] != "mudawwana_ghanim_kubra")]
    mdf = pd.read_parquet(CACHE_DIR / "ext_x_itibar_matches_open.parquet")
    mdf = mdf[mdf["ext_book"] != "mudawwana_ghanim_kubra"].copy()

    # =========================================================================
    # W6: GENOMIC BOOK-ORDER SYNTENY ACROSS SECTARIAN WALLS!
    # =========================================================================
    print("==========================================================================")
    print("W6: BOOK-ORDER SYNTENY ACROSS SECTARIAN WALLS (CONTROLLING FOR TOPIC ORDER)")
    print("==========================================================================")
    for lbl, b1, b2 in [
        ("Isma'ili Da'a'im <-> Imami al-Kafi", "dacaim", "kafi"),
        ("Isma'ili Da'a'im <-> Imami al-Faqih", "dacaim", "faqih"),
        ("Isma'ili al-Idah <-> Imami al-Kafi", "idah", "kafi"),
        ("Zaydi Amali Ahmad <-> Imami al-Faqih", "amali_ahmad", "faqih"),
        ("Zaydi Amali Ahmad <-> Isma'ili Da'a'im", "amali_ahmad", "dacaim"),
        ("Imami al-Kafi <-> Imami al-Faqih (control)", "kafi", "faqih"),
        ("Imami al-Kafi <-> Imami al-Mahasin (ctrl)", "kafi", "mahasin"),
    ]:
        sub = ext_hits[(ext_hits["src_book"] == b1) & (ext_hits["tgt_book"] == b2)]
        pairs = list(zip(sub["src_idx"].astype(int), sub["tgt_idx"].astype(int)))
        test_synteny(pairs, lbl)

    # Also test Musnad al-Rabi' (56) <-> Muwatta' Yahya (8) & Abu Mus'ab (26) vs Topical Controls (IAS 62, Bukhari 1)!
    rabi_muw = con.execute(
        """
        SELECT t56.no_inbook AS no56, t2.book_id, MIN(t2.no_inbook) AS no2
        FROM texts_open t56
        JOIN texts_open t2 ON t56.group_id = t2.group_id
        WHERE t56.book_id = 56 AND t56.no_inbook <= 750 AND t56.kind = 'full'
          AND t2.book_id IN (8, 26, 25, 62, 1, 2) AND t2.kind = 'full'
        GROUP BY 1, 2
        """
    ).fetchdf()
    for bid, bname in [(8, "Muwatta' Yahya"), (26, "Muwatta' Abu Mus'ab"), (25, "Muwatta' al-Shaybani"),
                       (62, "Ibn Abi Shayba (topical ctrl)"), (1, "Bukhari (topical ctrl)"), (2, "Muslim (topical ctrl)")]:
        sub = rabi_muw[rabi_muw["book_id"] == bid]
        test_synteny(list(zip(sub["no56"].astype(int), sub["no2"].astype(int))), f"al-Rabi' Core <-> {bname}", max_dx=4, max_dy=12)

    # =========================================================================
    # W7: THREE-WAY DNA DECOMPOSITION OF ISMA'ILI DA'A'IM AL-ISLAM (QAYRAWAN!)
    # =========================================================================
    print("\n==========================================================================")
    print("W7: THREE-WAY SOURCE DNA OF ISMA'ILI DA'A'IM AL-ISLAM (QAYRAWAN, d. 363)")
    print("==========================================================================")
    dac_open = ext_open[ext_open["book_key"] == "dacaim"].copy()
    dac_im = set(ext_hits[(ext_hits["src_book"] == "dacaim") & (ext_hits["tgt_book"].isin(["kafi", "faqih", "mahasin", "basair", "qurb"]))]["src_idx"].astype(int))
    dac_za_ext = set(ext_hits[(ext_hits["src_book"] == "dacaim") & (ext_hits["tgt_book"].isin(["amali_ahmad", "ahkam_hadi"]))]["src_idx"].astype(int))
    dac_za_55 = set(mdf[(mdf["ext_book"] == "dacaim") & (mdf["best_book_id"] == 55)]["ext_idx"].astype(int))
    dac_za = dac_za_ext | dac_za_55
    dac_su = set(mdf[(mdf["ext_book"] == "dacaim") & (~mdf["best_book_id"].isin([55, 56]))]["ext_idx"].astype(int))
    dac_maliki = set(mdf[(mdf["ext_book"] == "dacaim") & (mdf["best_book_id"].isin([8, 25, 26, 203]))]["ext_idx"].astype(int))

    # Exclusive vs shared Venn diagram across the 2,503 open Da'a'im reports!
    n_dac = len(dac_open)
    ids = set(dac_open["report_idx"].astype(int))
    im = ids & dac_im
    za = ids & dac_za
    su = ids & dac_su
    any_m = im | za | su
    print(f"Da'a'im al-Islam OPEN HALF (n = {n_dac:,} reports):")
    print(f"  Matches ANY outside tradition:     {len(any_m):4d} ({100*len(any_m)/n_dac:5.2f}%)")
    print(f"  Matches Imami (Kafi/Faqih/etc):    {len(im):4d} ({100*len(im)/n_dac:5.2f}%)  | Imami-ONLY (not Zaydi/Sunni): {len(im - za - su):4d}")
    print(f"  Matches Zaydi (Amali/Hadi/MusZayd):{len(za):4d} ({100*len(za)/n_dac:5.2f}%)  | Zaydi-ONLY (not Imami/Sunni): {len(za - im - su):4d}")
    print(f"  Matches Sunni (423 itibar books):  {len(su):4d} ({100*len(su)/n_dac:5.2f}%)  | Sunni-ONLY (not Imami/Zaydi): {len(su - im - za):4d}")
    print(f"  Matches Maliki (Muwatta'/Mudaww):  {len(ids & dac_maliki):4d} ({100*len(ids & dac_maliki)/n_dac:5.2f}%)")
    print(f"  Shared by ALL THREE (Im+Za+Su):    {len(im & za & su):4d}")
    print(f"  Shared by Imami + Zaydi (not Su):  {len((im & za) - su):4d}")
    print(f"  Shared by Imami + Sunni (not Za):  {len((im & su) - za):4d}")
    print(f"  Shared by Zaydi + Sunni (not Im):  {len((za & su) - im):4d}")

    # Head-to-head on Da'a'im reports matching BOTH Imami and Sunni: WHICH side is textually closer?!
    dac_im_sc = ext_hits[(ext_hits["src_book"] == "dacaim") & (ext_hits["tgt_book"].isin(["kafi", "faqih", "mahasin"]))].groupby("src_idx")["rare_bg_bits"].max().to_dict()
    dac_su_sc = mdf[(mdf["ext_book"] == "dacaim") & (~mdf["best_book_id"].isin([55, 56]))].groupby("ext_idx")["rare_bg_bits"].max().to_dict()
    both_is = sorted(im & su)
    im_wins = sum(1 for i in both_is if dac_im_sc.get(i, 0) > dac_su_sc.get(i, 0))
    print(f"  Head-to-head on n={len(both_is)} reports matching BOTH Imami & Sunni: Imami closer on {im_wins}/{len(both_is)} ({100*im_wins/max(1,len(both_is)):.1f}%)!")

    # =========================================================================
    # W8: KITAB SULAYM B. QAYS FORENSIC X-RAY!
    # =========================================================================
    print("\n==========================================================================")
    print("W8: KITAB SULAYM B. QAYS FORENSIC X-RAY (OPEN HALF, n=747)")
    print("==========================================================================")
    sul_su = mdf[(mdf["ext_book"] == "sulaym") & (~mdf["best_book_id"].isin([55, 56]))].sort_values("rare_bg_bits", ascending=False)
    sul_ex = ext_hits[ext_hits["src_book"] == "sulaym"].sort_values("rare_bg_bits", ascending=False)
    print(f"Kitab Sulaym strict hits: Sunni={len(sul_su)} (med_tract={sul_su['exact_tract'].median():.1f}, med_bits={sul_su['rare_bg_bits'].median():.1f}), External={len(sul_ex)}")
    print("Top External books matching Kitab Sulaym:", sul_ex["tgt_book"].value_counts().to_dict())
    print("Top 6 Sunni matches in Kitab Sulaym:")
    for r in sul_su.head(6).itertuples(index=False):
        print(f"  bits={r.rare_bg_bits:.1f} tract={r.exact_tract} scont={r.scont:.2f} | ({r.best_book_year} AH {r.best_book_name[:28]})")
        print(f"    SULAYM: {r.ext_raw[:155]}")
        print(f"    SUNNI:  {r.best_matn[:155]}")

    # =========================================================================
    # W9: INSPECT TOP NON-RABI' SUNNI CONDUITS FROM PROBES 3 & 4b!
    # =========================================================================
    print("\n==========================================================================")
    print("W9: FORENSIC AUDIT OF TOP NON-RABI' SUNNI CONDUITS (PROBES 3 & 4b)")
    print("==========================================================================")
    # 1. Why did book 45 (Musnad al-Shamiyyin) match book 11 (Ibn Hibban) & book 85 (Sahifat Hammam) with disjoint chains?
    shami_check = con.execute(
        """
        SELECT t.no_inbook, t.group_id, t.chains, t.raw
        FROM texts_open t
        WHERE t.book_id = 45 AND t.no_inbook IN (3228, 3229, 2016, 1777, 1001, 963)
        ORDER BY t.no_inbook
        """
    ).fetchdf()
    print("Book 45 (Musnad al-Shamiyyin) sample chains on Probe 3 hits:")
    for r in shami_check.itertuples(index=False):
        print(f"  no={r.no_inbook} gid={r.group_id} chains={list(r.chains) if r.chains is not None else []} | {str(r.raw)[:150]}")

    # 2. Check Tafsir Ibn Abi Zamanin (251, d.399 al-Andalus) <-> Tafsir Yahya b. Sallam (256, d.200 Qayrawan)
    #    AND Amwal Abu 'Ubayd (211, d.224) <-> Amwal Ibn Zanjawayh (215, d.251)!
    for label, bA, bB in [
        ("Tafsir Ibn Abi Zamanin (399) <-> Tafsir Yahya b. Sallam (200)", 251, 256),
        ("Amwal Abu 'Ubayd (224) <-> Amwal Ibn Zanjawayh (251)", 211, 215),
        ("al-Wara' Ahmad (275) <-> al-Wara' Ibn Abi al-Dunya (281)", 412, 413),
        ("Amthal al-Hadith Abu al-Shaykh (369) <-> al-Zuhd Abu Dawud (275)", 150, 337),
    ]:
        pair_df = con.execute(
            f"""
            SELECT t1.group_id, t1.no_inbook AS no1, t2.no_inbook AS no2,
                   t1.tok_cmp AS tok1, t2.tok_cmp AS tok2,
                   t1.chains AS ch1, t2.chains AS ch2,
                   t1.raw AS raw1, t2.raw AS raw2
            FROM texts_open t1
            JOIN texts_open t2 ON t1.group_id = t2.group_id
            WHERE t1.book_id = {bA} AND t2.book_id = {bB}
              AND t1.kind = 'full' AND t2.kind = 'full'
              AND len(t1.tok_cmp) >= 8 AND len(t2.tok_cmp) >= 8
            """
        ).fetchdf()
        if len(pair_df) == 0:
            continue
        # Score best per group_id
        by_g = {}
        for r in pair_df.itertuples(index=False):
            sc = score_pair(list(r.tok1), list(r.tok2), model)
            g = int(r.group_id)
            if g not in by_g or sc["dice"] > by_g[g][0]["dice"]:
                by_g[g] = (sc, r)
        dices = [v[0]["dice"] for v in by_g.values()]
        tracts = [v[0]["exact_tract"] for v in by_g.values()]
        p80 = float(np.mean([d >= 0.80 for d in dices]))
        no_chain_A = float(np.mean([v[1].ch1 is None or len(v[1].ch1) == 0 for v in by_g.values()]))
        print(f"\n  [{label}]: shared_themes={len(by_g)} | mean_Dice={np.mean(dices):.3f} | P>=0.80={100*p80:4.1f}% | mean_ExTract={np.mean(tracts):4.1f} | bA_chainless={100*no_chain_A:4.1f}%")
        # Show top 2 examples
        top2 = sorted(by_g.values(), key=lambda x: -x[0]["dice"])[:2]
        for sc, r in top2:
            print(f"    gid={r.group_id} Dice={sc['dice']:.3f} ExTract={sc['exact_tract']} | bA: {str(r.raw1)[:110]}")
            print(f"                                        | bB: {str(r.raw2)[:110]}")

    print(f"\nCompleted Probe 7 (W6-W9) in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
