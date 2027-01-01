"""Probe 5a: Deep Epidemiology, Ancient-DNA Clock, Customs Relabelling & 200 AH Ibadi Check
on External Cross-Sectarian Hits (OPEN HALVES ONLY!).

Analyzes the 9,234 strict non-mandatory hits in ext_x_ext_matches_open.parquet PLUS
deep-dives into the 200 AH Ibadi Mudawwanat Abi Ghanim <-> Musnad al-Rabi' <-> Muwatta' triangle!
"""
from __future__ import annotations

import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.data import get_con
from hunt.firewall.lib.surprisal import build_or_load_surprisal_model, score_pair
from hunt.firewall.lib.vault import CACHE_DIR


def main() -> None:
    t0 = time.time()
    hits = pd.read_parquet(CACHE_DIR / "ext_x_ext_matches_open.parquet")
    print(f"Loaded {len(hits):,} strict external <-> external hits (OPEN HALVES ONLY).")

    # 1. Cross-community summary (strictly distinct communities!)
    cross = hits[hits["src_comm"] != hits["tgt_comm"]].copy()
    print("\n=== CROSS-COMMUNITY BRIDGE SUMMARY (STRICTLY DISTINCT COMMUNITIES, OPEN HALVES) ===")
    cross["pair"] = [
        f"{min(a,b)} <-> {max(a,b)}" for a, b in zip(cross["src_comm"], cross["tgt_comm"])
    ]
    grp = cross.groupby("pair").agg(
        n_hits=("rare_bg_bits", "size"),
        med_bits=("rare_bg_bits", "median"),
        med_dice=("dice", "median"),
        med_sdice=("sdice", "median"),
        med_scont=("scont", "median"),
        med_exact_tract=("exact_tract", "median"),
        p_tract10=("exact_tract", lambda s: float((s >= 10).mean())),
    ).sort_values("n_hits", ascending=False)
    print(grp.to_string())

    # 2. Book-pair breakdown for top cross-community bridges
    print("\n=== TOP 20 CROSS-COMMUNITY BOOK PAIRS (OPEN HALVES) ===")
    cross["bpair"] = [
        f"{a}({ca}) -> {b}({cb})" for a, ca, b, cb in zip(cross["src_book"], cross["src_comm"], cross["tgt_book"], cross["tgt_comm"])
    ]
    bgrp = cross.groupby("bpair").agg(
        n=("rare_bg_bits", "size"),
        med_bits=("rare_bg_bits", "median"),
        med_scont=("scont", "median"),
        med_tract=("exact_tract", "median"),
        p_t10=("exact_tract", lambda s: float((s >= 10).mean())),
    ).sort_values("n", ascending=False).head(22)
    print(bgrp.to_string())

    # 3. SUPER-SPREADER EPIDEMIOLOGY: Which 2nd-century transmitters carry reports across
    #    (a) Imami (Kafi/Faqih) <-> Isma'ili (Da'a'im/Idah)
    #    (b) Imami (Kafi/Faqih) <-> Zaydi (Amali Ahmad / Ahkam al-Hadi)
    #    (c) Isma'ili (Da'a'im) <-> Zaydi (Amali Ahmad)
    #    (d) Ibadi (Abu Ghanim 200 AH) <-> Shi'i (Kafi/Faqih/Amali Ahmad/Da'a'im)
    print("\n=== EPIDEMIOLOGY: WHO CARRIED REPORTS ACROSS EACH SECTARIAN WALL? ===")
    transmitters = [
        ("Ja'far al-Sadiq / Abu 'Abd Allah", r"جعفر\s+بن\s+محمد|أبي\s+عبد\s+الله|أبو\s+عبد\s+الله|الصادق"),
        ("Muhammad al-Baqir / Abu Ja'far", r"محمد\s+بن\s+علي|أبي\s+جعفر|أبو\s+جعفر|الباقر"),
        ("'Ali b. Abi Talib / Amir al-Mu'minin", r"علي\s+بن\s+أبي\s+طالب|أمير\s+المؤمنين|عن\s+علي\b"),
        ("al-Sakuni / al-Nawfali (Sunni bridge!)", r"السكوني|النوفلي"),
        ("Ubayd Allah al-Halabi (d.~148)", r"الحلبي"),
        ("Zurara / Hariz / Hammad b. 'Isa", r"زرارة|حريز|حماد\s+بن\s+عيسى"),
        ("Muhammad b. Muslim (d.150)", r"محمد\s+بن\s+مسلم"),
        ("Zayd b. 'Ali (d.122)", r"زيد\s+بن\s+علي"),
        ("Muhammad b. Mansur al-Muradi (Zaydi)", r"محمد\s+بن\s+منصور"),
        ("Amr b. Khalid (Zaydi bridge)", r"عمرو\s+بن\s+خالد"),
        ("Ghiyath b. Ibrahim (Sunni bridge!)", r"غياث\s+بن\s+إبراهيم"),
        ("Jabir al-Ju'fi / Jabir b. Zayd", r"جابر\s+الجعفي|جابر\s+بن\s+زيد"),
        ("Ibn 'Abbas", r"ابن\s+عباس"),
        ("Abu Hurayra / 'A'isha / Ibn 'Umar", r"أبي\s+هريرة|أبو\s+هريرة|عائشة|ابن\s+عمر"),
        ("Abu 'Ubayda / al-Rabi' (Ibadi)", r"أبي\s+عبيدة|أبو\s+عبيدة|الربيع"),
    ]

    for label, cond in [
        ("Imami (Kafi/Faqih) <-> Isma'ili (Da'a'im)", ((cross["src_book"]=="dacaim") & (cross["tgt_book"].isin(["kafi","faqih"])))),
        ("Zaydi (Amali Ahmad, 247) <-> Imami (Kafi/Faqih)", ((cross["src_book"]=="amali_ahmad") & (cross["tgt_book"].isin(["kafi","faqih"])))),
        ("Zaydi (Amali Ahmad, 247) <-> Isma'ili (Da'a'im)", ((cross["src_book"]=="amali_ahmad") & (cross["tgt_book"]=="dacaim"))),
        ("Ibadi (Abu Ghanim, 200) <-> Shi'i (Kafi/Faqih/Amali)", ((cross["src_book"]=="mudawwana_ghanim_kubra") & (cross["tgt_book"].isin(["kafi","faqih","amali_ahmad","dacaim"])))),
    ]:
        sub = cross[cond]
        print(f"\n  [{label}] (n = {len(sub)} hits, med_exact_tract = {sub['exact_tract'].median():.1f}, med_scont = {sub['scont'].median():.3f}):")
        combined_text = (sub["src_raw"].fillna("") + " || " + sub["tgt_raw"].fillna("")).tolist()
        src_text = sub["src_raw"].fillna("").tolist()
        tgt_text = sub["tgt_raw"].fillna("").tolist()
        for tname, pat in transmitters:
            rx = re.compile(pat)
            c_s = sum(1 for x in src_text if rx.search(x))
            c_t = sum(1 for x in tgt_text if rx.search(x))
            if c_s + c_t >= 3:
                print(f"    {tname:42s}: src={c_s:3d} ({100*c_s/max(1,len(sub)):4.1f}%) | tgt={c_t:3d} ({100*c_t/max(1,len(sub)):4.1f}%)")
        # Print 3 concrete high-bits examples!
        print("    Top 3 examples:")
        for r in sub.sort_values("rare_bg_bits", ascending=False).head(3).itertuples(index=False):
            print(f"      bits={r.rare_bg_bits:.1f} tract={r.exact_tract} scont={r.scont:.2f}")
            print(f"        SRC({r.src_book}#{r.src_idx}): {r.src_raw[:155]}")
            print(f"        TGT({r.tgt_book}#{r.tgt_idx}): {r.tgt_raw[:155]}")

    # 4. DEEP DIVE ON THE 200 AH IBADI MYSTERY (Abu Ghanim d.200 <-> Musnad al-Rabi' <-> Muwatta'!)
    print("\n==========================================================================")
    print("4. 200 AH IBADI MYSTERY: DOES ABU GHANIM (d.200) CARRY MUWATTA' WORDING?")
    print("==========================================================================")
    con = get_con(4)
    model = build_or_load_surprisal_model()
    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ghanim = ext[(ext["book_key"] == "mudawwana_ghanim_kubra") & (~ext["is_holdout"])].reset_index(drop=True)
    # Load open Musnad al-Rabi' (56) and Muwatta' (8, 26) and early non-Malik Basra/Kufa (29, 61, 62)
    it = con.execute(
        """
        SELECT book_id, group_id, no_inbook, tok_cmp, tok_quran
        FROM texts_open
        WHERE book_id IN (8, 26, 56, 29, 61, 62) AND kind = 'full' AND len(tok_cmp) >= 6
        """
    ).fetchdf()
    by_gb = defaultdict(list)
    for r in it.itertuples(index=False):
        q = r.tok_quran
        nq = [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if q is None or i >= len(q) or not q[i]]
        if len(nq) >= 5:
            by_gb[(int(r.group_id), int(r.book_id))].append((int(r.no_inbook) if pd.notna(r.no_inbook) else -1, nq))

    # Index r56 texts that HAVE a strong Muwatta' match (Dice >= 0.80) vs those that do NOT!
    r56_items = []
    for (g, b), lst in by_gb.items():
        if b != 56:
            continue
        for no, nq in lst:
            muw = [x[1] for x in by_gb.get((g, 8), []) + by_gb.get((g, 26), [])]
            d_muw = max((score_pair(nq, m, model)["dice"] for m in muw), default=0.0)
            r56_items.append((g, no, nq, d_muw))

    # Index ghanim rare bigrams
    g_toks = [list(x) for x in ghanim["non_quran_tokens"]]
    g_idx = defaultdict(list)
    from hunt.firewall.lib.surprisal import bg_surprisal
    for i, toks in enumerate(g_toks):
        for k in range(len(toks) - 1):
            bg = (toks[k], toks[k + 1])
            if bg_surprisal(bg[0], bg[1], model) >= 7.5:
                g_idx[bg].append(i)
    g_idx = {k: v for k, v in g_idx.items() if len(v) <= 250}

    # For every open Musnad al-Rabi' text, find its best match in 200 AH Abu Ghanim, and compare
    # Abu Ghanim's similarity to Muwatta' vs to Musnad al-Rabi' vs to non-Malik Sunni (Tayalisi/IAS/AbdRazzaq)!
    triples = []
    for g, no, nq56, d_56_muw in r56_items:
        cands = Counter()
        for k in range(len(nq56) - 1):
            for gi in g_idx.get((nq56[k], nq56[k + 1]), ()):
                cands[gi] += 1
        if not cands:
            continue
        best_sc = None
        best_gi = -1
        for gi, cnt in cands.most_common(12):
            if cnt < 2:
                continue
            sc = score_pair(nq56, g_toks[gi], model)
            if best_sc is None or sc["rare_bg_bits"] > best_sc["rare_bg_bits"]:
                best_sc = sc
                best_gi = gi
        if best_sc and best_sc["rare_bg_bits"] >= 30 and best_sc["max_tract"] >= 4 and best_sc["scont"] >= 0.45:
            muw = [x[1] for x in by_gb.get((g, 8), []) + by_gb.get((g, 26), [])]
            nm = [x[1] for x in by_gb.get((g, 29), []) + by_gb.get((g, 61), []) + by_gb.get((g, 62), [])]
            sc_g_muw = max((score_pair(g_toks[best_gi], m, model)["scont"] for m in muw), default=np.nan)
            sc_g_nm = max((score_pair(g_toks[best_gi], m, model)["scont"] for m in nm), default=np.nan)
            d_g_muw = max((score_pair(g_toks[best_gi], m, model)["dice"] for m in muw), default=np.nan)
            d_g_nm = max((score_pair(g_toks[best_gi], m, model)["dice"] for m in nm), default=np.nan)
            triples.append({
                "gid": g, "no56": no, "d_56_muw": d_56_muw,
                "scont_g_56": best_sc["scont"], "dice_g_56": best_sc["dice"],
                "tract_g_56": best_sc["exact_tract"],
                "scont_g_muw": sc_g_muw, "scont_g_nm": sc_g_nm,
                "dice_g_muw": d_g_muw, "dice_g_nm": d_g_nm,
                "g_raw": str(ghanim.iloc[best_gi]["raw_text"])[:180],
                "r56_txt": " ".join(nq56[:20]),
            })
    tdf = pd.DataFrame(triples)
    print(f"Found {len(tdf)} open Musnad al-Rabi' texts with a strict match in 200 AH Abu Ghanim (open half)!")
    if len(tdf):
        both_m = tdf[tdf["dice_g_muw"].notna() & tdf["dice_g_nm"].notna()]
        print(f"  Among n={len(both_m)} themes in BOTH Muwatta' and early Non-Malik (IAS/AbdRazzaq/Tayalisi):")
        print(f"    Abu Ghanim <-> Musnad al-Rabi': mean scont={both_m['scont_g_56'].mean():.3f}, mean dice={both_m['dice_g_56'].mean():.3f}")
        print(f"    Abu Ghanim <-> Muwatta':        mean scont={both_m['scont_g_muw'].mean():.3f}, mean dice={both_m['dice_g_muw'].mean():.3f}")
        print(f"    Abu Ghanim <-> Early Non-Malik: mean scont={both_m['scont_g_nm'].mean():.3f}, mean dice={both_m['dice_g_nm'].mean():.3f}")
        print(f"    Cases where al-Rabi' is Muwatta'-verbatim (d_56_muw >= 0.80): n={(both_m['d_56_muw']>=0.80).sum()}")
        hi_m = both_m[both_m["d_56_muw"] >= 0.80]
        if len(hi_m):
            print(f"      -> On those Muwatta'-verbatim al-Rabi' texts: Abu Ghanim scont(Muw)={hi_m['scont_g_muw'].mean():.3f} vs scont(NonMalik)={hi_m['scont_g_nm'].mean():.3f}!")
        print("\n  Sample Abu Ghanim (d.200) <-> Musnad al-Rabi' matches:")
        for r in tdf.sort_values("tract_g_56", ascending=False).head(8).itertuples(index=False):
            print(f"    no56={r.no56:3d} d(56,Muw)={r.d_56_muw:.2f} | scont(G,56)={r.scont_g_56:.2f} scont(G,Muw)={r.scont_g_muw:.2f} scont(G,NM)={r.scont_g_nm:.2f} tract={r.tract_g_56}")
            print(f"      Ghanim: {r.g_raw[:150]}")
            print(f"      Rabi':  {r.r56_txt[:150]}")

    print(f"\nCompleted Probe 5a in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
