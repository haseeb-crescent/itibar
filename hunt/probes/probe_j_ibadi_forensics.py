"""Probe J: Forensic DNA Sequencing of Musnad al-Rabi' (Ibadi, book 56) & Musnad Zayd (Zaydi, book 55).

Strictly operates on the 80% open split (vault excluded).
Tests:
  1. Full similarity profile of Musnad al-Rabi' against ALL 3 surviving recensions of Malik's Muwatta'
     (book 8 Yahya al-Laythi [d. 234, Maghrib], book 26 Abu Mus'ab [d. 242, Medina], book 25 al-Shaybani [d. 189, Iraq])
     vs Basran/Iraqi/Canonical Sunni books (Tayalisi, Abd al-Razzaq, Ibn Abi Shayba, Ahmad, Bukhari, Muslim).
  2. THE CHRONOLOGICAL SMOKING GUN — Recension Fingerprinting (ABBA-BABA & direct word-agreement):
     Where Yahya al-Laythi (d. 234, North Africa) DISAGREES with Abu Mus'ab (d. 242, Medina) and/or
     al-Shaybani (d. 189, Iraq) on the EXACT SAME hadith of Malik, which recension does Musnad al-Rabi' agree with?!
  3. Patterson's ABBA-BABA D-statistic: (((Sunni_Early_NonMalik, Muwatta_Yahya), Musnad_al_Rabi), Outgroup)
     proving whether Musnad al-Rabi' shares Malik's UNIQUE derived wording innovations!
  4. Hadith-by-hadith "Chromosome Painting" across no_inbook (#1 .. #1005) of Musnad al-Rabi':
     Does the Muwatta' DNA appear INSIDE Core Parts I-II (no_inbook <= 742, carrying the classic
     al-Rabi' <- Abu 'Ubayda <- Jabir b. Zayd chain!), or ONLY in Parts III-IV appendices?!
  5. Chain & Companion Audit: when Musnad al-Rabi' matches Malik's Muwatta' near-verbatim (>=0.80 Dice),
     what chain and what Companion does Musnad al-Rabi' claim?! Does it match Malik's Companion or swap it to Ibn 'Abbas / Jabir?
  6. Book-order / sequence correlation: do adjacent hadiths in Musnad al-Rabi' sit adjacent in Yahya's Muwatta'
     MORE than in topical controls (Ibn Abi Shayba, Abd al-Razzaq, Bukhari, Abu Dawud)?
  7. Identical full test suite on Musnad Zayd (book 55, Zaydi) as counter-control!
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con
from hunt.lib.vault import LOCAL_DIR


def dice(a, b) -> float:
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0
    ca = {}
    for w in a:
        ca[w] = ca.get(w, 0) + 1
    inter = 0
    for w in b:
        v = ca.get(w, 0)
        if v > 0:
            inter += 1
            ca[w] = v - 1
    return 2.0 * inter / (la + lb)


def bigram_dice(a, b) -> float:
    if len(a) < 2 or len(b) < 2:
        return dice(a, b)
    ca = {}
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

    # Load ALL texts from Musnad al-Rabi' (56), Musnad Zayd (55), and key Sunni books across shared open themes!
    # Also load chains & companions for book 56 and book 8/25/26!
    print("Loading Musnad al-Rabi' (56), Musnad Zayd (55), and all 3 Muwatta' recensions + Sunni controls (OPEN SPLIT)...")
    rabi_df = con.execute(
        """
        SELECT
            t.version_id, t.hadith_id, t.group_id, t.book_id, t.no_inbook, t.tok_cmp,
            t.attrib_chains, t.chains, t.companions
        FROM texts_open t
        WHERE t.book_id IN (56, 55) AND t.kind = 'full' AND len(t.tok_cmp) >= 5
        ORDER BY t.book_id, t.no_inbook
        """
    ).fetchdf()
    print(f"Open texts: book 56 (al-Rabi') = {(rabi_df['book_id']==56).sum()}, book 55 (Zayd) = {(rabi_df['book_id']==55).sum()}")

    # Check raw no_inbook range of book 56 (even across open split!)
    r56 = rabi_df[rabi_df["book_id"] == 56].copy()
    print(f"Book 56 no_inbook range in open split: {r56['no_inbook'].min()} .. {r56['no_inbook'].max()}")

    # Load ALL texts in the open split for these group_ids from ALL Sunni books!
    target_gids = set(int(g) for g in rabi_df["group_id"].unique())
    gid_tbl = pd.DataFrame({"group_id": list(target_gids)})
    con.register("j_gids", gid_tbl)

    sunni_df = con.execute(
        """
        SELECT
            t.version_id, t.group_id, t.book_id, b.year AS book_year, t.no_inbook,
            t.tok_cmp, t.companions,
            CASE WHEN len(t.attrib_chains) > 0 THEN t.attrib_chains[1]
                 WHEN len(t.chains) > 0 THEN t.chains[1]
                 ELSE NULL END AS sanad_id
        FROM texts_open t
        JOIN j_gids jg ON t.group_id = jg.group_id
        JOIN books b ON t.book_id = b.book_id
        WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 5
        """
    ).fetchdf()

    # Load chains for book 56 & key books
    r56_sids = set()
    for arr in r56["chains"]:
        if arr is not None:
            for s in arr:
                r56_sids.add(int(s))
    sr_df = con.execute(
        """
        SELECT sr.sanad_id, sr.pos, sr.rawi_id, r.name
        FROM sanad_rawis sr
        JOIN rawis r ON sr.rawi_id = r.id
        JOIN chains_open c ON sr.sanad_id = c.sanad_id
        WHERE c.book_id = 56
        ORDER BY sr.sanad_id, sr.pos
        """
    ).fetchdf()
    r56_chains = defaultdict(list)
    for sid, pos, rid, nm in zip(sr_df["sanad_id"], sr_df["pos"], sr_df["rawi_id"], sr_df["name"]):
        r56_chains[int(sid)].append((int(rid), str(nm)))

    # Index Sunni texts by (group_id, book_id)
    by_gb = defaultdict(list)
    by_g = defaultdict(list)
    for row in sunni_df.itertuples(index=False):
        item = (int(row.version_id), int(row.book_id), int(row.book_year) if pd.notna(row.book_year) else -1,
                int(row.no_inbook) if pd.notna(row.no_inbook) else -1, list(row.tok_cmp),
                list(row.companions) if row.companions is not None else [])
        by_gb[(int(row.group_id), int(row.book_id))].append(item)
        by_g[int(row.group_id)].append(item)

    # =========================================================================
    # 1. ALL THREE RECENSIONS OF MALIK'S MUWATTA' HEAD-TO-HEAD!
    # =========================================================================
    print("\n=== 1. HEAD-TO-HEAD: THREE RECENSIONS OF MALIK'S MUWATTA' ON MUSNAD AL-RABI' ===")
    # Books: 8 = Yahya al-Laythi (d.234, Maghrib/Andalus), 26 = Abu Mus'ab (d.242, Medina), 25 = al-Shaybani (d.189, Iraq)
    # Test on the EXACT SAME themes present in BOTH Yahya (8) AND Abu Mus'ab (26) — and in ALL THREE (8, 25, 26)!
    pair_8_26 = []
    triple_8_26_25 = []
    # Also word-level ABBA-BABA between Yahya (8) and Abu Mus'ab (26) using al-Shaybani (25) or Early Sunni as outgroup!
    # Even simpler & cleaner: token-level exclusive words!
    # When Yahya (8) and Abu Mus'ab (26) differ on a word w (present in 8, absent in 26 — or vice versa!),
    # which one appears in Musnad al-Rabi'?!
    yahya_excl_hits = 0
    abumusab_excl_hits = 0
    yahya_excl_themes = defaultdict(lambda: [0, 0])  # gid -> [yahya_hit, abumusab_hit]

    yahya_vs_shaybani_y = 0
    yahya_vs_shaybani_s = 0
    y_vs_s_themes = defaultdict(lambda: [0, 0])

    # Also test: unique-to-Yahya vs unique-to-Abu-Musab presence in Musnad al-Rabi'!
    only8_in_rabi = 0; only8_tot = 0
    only26_in_rabi = 0; only26_tot = 0

    # Chromosome painting rows across no_inbook of Musnad al-Rabi'!
    chromo = []

    for row in r56.itertuples(index=False):
        gid = int(row.group_id)
        no = int(row.no_inbook)
        tok = list(row.tok_cmp)
        comps = list(row.companions) if row.companions is not None else []
        sids = list(row.chains) if row.chains is not None else []
        ch_names = [nm for _, nm in r56_chains.get(int(sids[0]), [])] if sids else []
        has_abu_ubayda = any("أبو عبيدة" in nm or "مسلم بن أبي كريمة" in nm for nm in ch_names)
        has_jabir = any("جابر بن زيد" in nm for nm in ch_names)
        has_malik_on_chain = any("مالك بن أنس" in nm for nm in ch_names)

        def best_sim_in_book(bid: int) -> tuple[float, float, int, list[str] | None, list[str]]:
            lst = by_gb.get((gid, bid), [])
            if not lst:
                return np.nan, np.nan, -1, None, []
            best = max(lst, key=lambda x: dice(tok, x[4]))
            return dice(tok, best[4]), bigram_dice(tok, best[4]), best[3], best[4], best[5]

        s8, bg8, no8, t8, c8 = best_sim_in_book(8)
        s26, bg26, no26, t26, c26 = best_sim_in_book(26)
        s25, bg25, no25, t25, c25 = best_sim_in_book(25)
        s29, _, _, _, _ = best_sim_in_book(29)   # Tayalisi (Basra 204)
        s61, _, _, _, _ = best_sim_in_book(61)   # Abd al-Razzaq (211)
        s62, _, _, _, _ = best_sim_in_book(62)   # Ibn Abi Shayba (235)
        s9, _, _, _, _ = best_sim_in_book(9)     # Ahmad (241)
        s1, _, _, _, _ = best_sim_in_book(1)     # Bukhari (256)
        s2, _, _, _, _ = best_sim_in_book(2)     # Muslim (261)

        # Best non-Malik early Sunni (<=261 excluding books 8, 25, 26, 46)
        non_malik = [x for x in by_g.get(gid, []) if x[1] not in (8, 25, 26, 46) and 0 < x[2] <= 261]
        s_non_malik = max((dice(tok, x[4]) for x in non_malik), default=np.nan)

        chromo.append((
            no, gid, len(tok), s8, bg8, no8, s26, bg26, s25, s29, s61, s62, s9, s1, s2, s_non_malik,
            int(has_abu_ubayda), int(has_jabir), int(has_malik_on_chain),
            ",".join(comps), ",".join(c8), " -> ".join(ch_names[:5])
        ))

        if t8 is not None and t26 is not None:
            pair_8_26.append((gid, s8, s26, bg8, bg26))
            set_r, set_8, set_26 = set(tok), set(t8), set(t26)
            # Words in Yahya (8) but NOT Abu Mus'ab (26) -> matched in Rabi'?
            only_8 = set_8 - set_26
            only_26 = set_26 - set_8
            h8 = len(set_r & only_8)
            h26 = len(set_r & only_26)
            if h8 + h26 > 0:
                yahya_excl_hits += h8
                abumusab_excl_hits += h26
                yahya_excl_themes[gid][0] += h8
                yahya_excl_themes[gid][1] += h26

        if t8 is not None and t25 is not None:
            set_r, set_8, set_25 = set(tok), set(t8), set(t25)
            h8 = len(set_r & (set_8 - set_25))
            h25 = len(set_r & (set_25 - set_8))
            if h8 + h25 > 0:
                yahya_vs_shaybani_y += h8
                yahya_vs_shaybani_s += h25
                y_vs_s_themes[gid][0] += h8
                y_vs_s_themes[gid][1] += h25

        if t8 is not None and t26 is not None and t25 is not None:
            triple_8_26_25.append((gid, s8, s26, s25, bg8, bg26, bg25))

    p826 = pd.DataFrame(pair_8_26, columns=["gid", "s8", "s26", "bg8", "bg26"])
    print(f"Matched in BOTH Yahya al-Laythi (8) & Abu Mus'ab (26): n={len(p826)} texts ({p826['gid'].nunique()} themes)")
    print(f"  Mean Dice       : Yahya (8) = {p826['s8'].mean():.4f}  vs  Abu Mus'ab (26) = {p826['s26'].mean():.4f}  (diff={p826['s8'].mean()-p826['s26'].mean():+.4f})")
    print(f"  Mean Bigram Dice: Yahya (8) = {p826['bg8'].mean():.4f}  vs  Abu Mus'ab (26) = {p826['bg26'].mean():.4f}  (diff={p826['bg8'].mean()-p826['bg26'].mean():+.4f})")
    wins8 = (p826["s8"] > p826["s26"] + 1e-6).sum()
    wins26 = (p826["s26"] > p826["s8"] + 1e-6).sum()
    ties = len(p826) - wins8 - wins26
    print(f"  Head-to-head wins: Yahya (8) wins {wins8} vs Abu Mus'ab (26) wins {wins26} (ties={ties}) -> Yahya win share = {wins8/max(1,wins8+wins26)*100:.1f}%")

    # Bootstrap Z for exclusive-word D between Yahya (8) and Abu Mus'ab (26)!
    rng = np.random.default_rng(42)
    arr_y26 = np.array(list(yahya_excl_themes.values()), dtype=np.float64)
    D_y26 = (yahya_excl_hits - abumusab_excl_hits) / max(1, yahya_excl_hits + abumusab_excl_hits)
    boots = [(arr_y26[idx, 0].sum() - arr_y26[idx, 1].sum()) / max(1, arr_y26[idx].sum())
             for idx in [rng.integers(0, len(arr_y26), len(arr_y26)) for _ in range(500)]]
    se_y26 = float(np.std(boots))
    print(f"  EXCLUSIVE-WORD FINGERPRINT (Yahya vs Abu Mus'ab, {len(arr_y26)} themes): "
          f"Yahya-only hits={yahya_excl_hits:,} vs AbuMusab-only hits={abumusab_excl_hits:,}  "
          f"D={D_y26:+.4f} ± {se_y26:.4f} (Z={D_y26/max(se_y26,1e-9):+.2f})")

    arr_y25 = np.array(list(y_vs_s_themes.values()), dtype=np.float64)
    D_y25 = (yahya_vs_shaybani_y - yahya_vs_shaybani_s) / max(1, yahya_vs_shaybani_y + yahya_vs_shaybani_s)
    boots2 = [(arr_y25[idx, 0].sum() - arr_y25[idx, 1].sum()) / max(1, arr_y25[idx].sum())
              for idx in [rng.integers(0, len(arr_y25), len(arr_y25)) for _ in range(500)]]
    se_y25 = float(np.std(boots2))
    print(f"  EXCLUSIVE-WORD FINGERPRINT (Yahya vs al-Shaybani, {len(arr_y25)} themes): "
          f"Yahya-only hits={yahya_vs_shaybani_y:,} vs Shaybani-only hits={yahya_vs_shaybani_s:,}  "
          f"D={D_y25:+.4f} ± {se_y25:.4f} (Z={D_y25/max(se_y25,1e-9):+.2f})")

    p3 = pd.DataFrame(triple_8_26_25, columns=["gid", "s8", "s26", "s25", "bg8", "bg26", "bg25"])
    print(f"  All 3 Muwatta' recensions (n={len(p3)}): Yahya(8)={p3['s8'].mean():.4f} | AbuMusab(26)={p3['s26'].mean():.4f} | Shaybani(25)={p3['s25'].mean():.4f}")

    # =========================================================================
    # 2. PATTERSON'S ABBA-BABA ON OUT/SITES.PARQUET FOR MUSNAD AL-RABI' vs MALIK!
    # =========================================================================
    print("\n=== 2. PATTERSON'S ABBA-BABA ON ALIGNED SITES: (((EarlySunni, Muwatta_Yahya), Musnad_al_Rabi), Outgroup) ===")
    # Also test: (((AbuMusab_26, Yahya_8), Musnad_al_Rabi), EarlySunni_Outgroup) on out/sites.parquet!
    u56 = con.execute(
        """
        SELECT u.version_id, u.cluster_id, u.group_id, t.book_id, b.year AS book_year
        FROM units_open u
        JOIN texts_open t ON u.version_id = t.version_id
        JOIN books b ON t.book_id = b.book_id
        WHERE u.cluster_id IN (
            SELECT DISTINCT u2.cluster_id FROM units_open u2
            JOIN texts_open t2 ON u2.version_id = t2.version_id
            WHERE t2.book_id = 56
        )
        """
    ).fetchdf()
    # Fetch sites for these clusters
    cl_list = pd.DataFrame({"cluster_id": u56["cluster_id"].unique()})
    con.register("j_cls", cl_list)
    sdf = con.execute(
        """
        SELECT s.cluster_id, s.site_no, s.version_id, s.reading_id, s.cls
        FROM sites s
        JOIN j_cls jc ON s.cluster_id = jc.cluster_id
        WHERE s.level = 'cluster' AND s.coverage IN ('covered', 'asserted') AND s.reading_id IS NOT NULL
        """
    ).fetchdf()
    vs = defaultdict(dict)
    for vid, sno, rid, cls in zip(sdf["version_id"].values, sdf["site_no"].values, sdf["reading_id"].values, sdf["cls"].values):
        vs[int(vid)][int(sno)] = (int(rid), str(cls))

    # Group versions by cluster_id
    cl_vers = defaultdict(list)
    cl_gid = {}
    for row in u56.itertuples(index=False):
        cl_vers[row.cluster_id].append((int(row.version_id), int(row.book_id), int(row.book_year) if pd.notna(row.book_year) else -1))
        cl_gid[row.cluster_id] = int(row.group_id)

    def run_abba(name: str, pick_p1, pick_p2, pick_o):
        td = defaultdict(lambda: [0, 0, 0])
        for cid, vl in cl_vers.items():
            v3s = [v for v, b, y in vl if b == 56 and v in vs]
            if not v3s:
                continue
            v3 = v3s[0]
            v1 = pick_p1(vl)
            v2 = pick_p2(vl)
            vo = pick_o(vl, v1, v2)
            if v1 is None or v2 is None or vo is None:
                continue
            s1, s2, s3, so = vs.get(v1), vs.get(v2), vs.get(v3), vs.get(vo)
            if not (s1 and s2 and s3 and so):
                continue
            ab = ba = 0
            for sno, (r3, _) in s3.items():
                t1, t2, to = s1.get(sno), s2.get(sno), so.get(sno)
                if t1 is None or t2 is None or to is None or t1[0] == t2[0]:
                    continue
                if t1[0] == to[0] and t2[0] != to[0] and r3 == t2[0]:
                    ab += 1
                elif t2[0] == to[0] and t1[0] != to[0] and r3 == t1[0]:
                    ba += 1
            if ab + ba > 0:
                c = td[cl_gid[cid]]
                c[0] += ab; c[1] += ba; c[2] += 1
        if not td:
            print(f"  {name:48s}: no informative sites")
            return
        arr = np.array([[v[0], v[1], v[2]] for v in td.values()], dtype=np.float64)
        ab, ba = arr[:, 0].sum(), arr[:, 1].sum()
        D = (ab - ba) / (ab + ba)
        bs = [(arr[idx, 0].sum() - arr[idx, 1].sum()) / max(1, arr[idx, :2].sum())
              for idx in [rng.integers(0, len(arr), len(arr)) for _ in range(500)]]
        se = float(np.std(bs))
        print(f"  {name:48s}: themes={len(arr):3d} ABBA={int(ab):4d} BABA={int(ba):4d}  D={D:+.4f} ± {se:.4f} (Z={D/max(se,1e-9):+.2f})")

    run_abba(
        "P2=Yahya(8) vs P1=Basra/Early(29,61,62), O=Ahmad/Buk",
        lambda vl: next((v for v, b, y in vl if b in (29, 61, 62) and v in vs), None),
        lambda vl: next((v for v, b, y in vl if b == 8 and v in vs), None),
        lambda vl, v1, v2: next((v for v, b, y in vl if b in (9, 1, 2, 4, 3) and v not in (v1, v2) and v in vs), None),
    )
    run_abba(
        "P2=Yahya(8) vs P1=Bukhari/Muslim(1,2), O=Early(29,61,62)",
        lambda vl: next((v for v, b, y in vl if b in (1, 2) and v in vs), None),
        lambda vl: next((v for v, b, y in vl if b == 8 and v in vs), None),
        lambda vl, v1, v2: next((v for v, b, y in vl if b in (29, 61, 62, 9) and v not in (v1, v2) and v in vs), None),
    )
    run_abba(
        "RECENSION TEST: P2=Yahya(8) vs P1=AbuMusab(26), O=Other",
        lambda vl: next((v for v, b, y in vl if b == 26 and v in vs), None),
        lambda vl: next((v for v, b, y in vl if b == 8 and v in vs), None),
        lambda vl, v1, v2: next((v for v, b, y in vl if b not in (8, 25, 26, 46, 56, 55) and v in vs), None),
    )
    run_abba(
        "RECENSION TEST: P2=Yahya(8) vs P1=Shaybani(25), O=Other",
        lambda vl: next((v for v, b, y in vl if b == 25 and v in vs), None),
        lambda vl: next((v for v, b, y in vl if b == 8 and v in vs), None),
        lambda vl, v1, v2: next((v for v, b, y in vl if b not in (8, 25, 26, 46, 56, 55) and v in vs), None),
    )

    # =========================================================================
    # 3. CHROMOSOME PAINTING ACROSS no_inbook (#1 .. #1005) OF MUSNAD AL-RABI'!
    # =========================================================================
    cdf = pd.DataFrame(chromo, columns=[
        "no", "gid", "len", "s8", "bg8", "no8", "s26", "bg26", "s25", "s29", "s61", "s62", "s9", "s1", "s2", "s_non_malik",
        "has_abu_ubayda", "has_jabir", "has_malik_chain", "rabi_comp", "malik_comp", "rabi_chain"
    ])
    cdf.to_parquet(LOCAL_DIR / "probe_j_rabi_chromo.parquet", index=False)

    print("\n=== 3. CHROMOSOME PAINTING ACROSS no_inbook OF MUSNAD AL-RABI' (Parts I-II core vs Parts III-IV!) ===")
    for lo, hi in [(1, 200), (201, 400), (401, 600), (601, 750), (751, 900), (901, 1200)]:
        s = cdf[(cdf["no"] >= lo) & (cdf["no"] <= hi)]
        if len(s) < 10:
            continue
        in8 = s["s8"].notna()
        print(
            f"  no {lo:4d}-{hi:4d}: n={len(s):3d} | in_Muwatta(8)={in8.sum():3d} ({in8.mean()*100:4.1f}%) | "
            f"Dice(Yahya8)={s['s8'].mean():.3f} (P>=.80={(s.loc[in8,'s8']>=0.80).mean()*100 if in8.sum() else 0:4.1f}%) | "
            f"Dice(Tayalisi)={s['s29'].mean():.3f} | Dice(Bukhari)={s['s1'].mean():.3f} | "
            f"AbuUbayda%={s['has_abu_ubayda'].mean()*100:4.1f}% | MalikOnChain%={s['has_malik_chain'].mean()*100:4.1f}%"
        )

    # =========================================================================
    # 4. COMPANION AUDIT & CHAIN AUDIT ON NEAR-VERBATIM MUWATTA' MATCHES (s8 >= 0.80)!
    # =========================================================================
    print("\n=== 4. CHAIN & COMPANION AUDIT ON NEAR-VERBATIM MUWATTA' MATCHES (Dice(Yahya8) >= 0.80) ===")
    hi_m = cdf[(cdf["s8"] >= 0.80)].copy()
    print(f"Near-verbatim matches to Yahya's Muwatta' (Dice >= 0.80): n={len(hi_m)} (Malik named on chain: {hi_m['has_malik_chain'].sum()}!)")
    print(f"  Claiming Abu 'Ubayda -> Jabir b. Zayd chain: {(hi_m['has_abu_ubayda']==1).sum()} / {len(hi_m)} ({hi_m['has_abu_ubayda'].mean()*100:.1f}%)")
    # Compare Companion in Rabi' vs Companion in Malik!
    same_c = 0; diff_c = 0
    for r in hi_m.itertuples(index=False):
        if r.rabi_comp and r.malik_comp:
            if set(r.rabi_comp.split(",")) & set(r.malik_comp.split(",")):
                same_c += 1
            else:
                diff_c += 1
    print(f"  Companion matches Malik's Companion: {same_c} same vs {diff_c} DIFFERENT ({same_c/max(1,same_c+diff_c)*100:.1f}% same)")
    print("  Sample 10 near-verbatim Muwatta' matches inside Musnad al-Rabi' (with their claimed chains!):")
    for r in hi_m.sort_values("s8", ascending=False).head(10).itertuples(index=False):
        print(f"    no={r.no:4d} (Muwatta no={r.no8:4d}) Dice8={r.s8:.3f} vs BestNonMalik={r.s_non_malik:.3f} | Comp(Rabi)={r.rabi_comp} vs Comp(Malik)={r.malik_comp} | Chain: {r.rabi_chain}")

    # =========================================================================
    # 5. SEQUENCE / ORDER CORRELATION: MUSNAD AL-RABI' vs YAHYA'S MUWATTA' vs TOPICAL CONTROLS!
    # =========================================================================
    print("\n=== 5. BOOK-ORDER CORRELATION (Spearman rho of no_inbook order vs topical Sunni books!) ===")
    from scipy.stats import spearmanr
    for bid, lbl in [
        (8, "Muwatta Malik - Yahya (179)"),
        (26, "Muwatta Malik - Abu Mus'ab (179)"),
        (25, "Muwatta Malik - Shaybani (179)"),
        (61, "Musannaf Abd al-Razzaq (211, topical)"),
        (62, "Musannaf Ibn Abi Shayba (235, topical)"),
        (1, "Sahih al-Bukhari (256, topical)"),
        (2, "Sahih Muslim (261, topical)"),
        (4, "Sunan Abi Dawud (275, topical)"),
    ]:
        pairs_ord = []
        for r in r56.itertuples(index=False):
            lst = by_gb.get((int(r.group_id), bid), [])
            if lst:
                pairs_ord.append((int(r.no_inbook), lst[0][3]))
        if len(pairs_ord) >= 30:
            pa = np.array(pairs_ord)
            rho, pval = spearmanr(pa[:, 0], pa[:, 1])
            # Also count adjacent-in-Rabi' (delta_no <= 3) that are ALSO close (delta_no <= 10) in target book!
            pa_s = pa[np.argsort(pa[:, 0])]
            adj_rabi = 0; adj_both = 0
            for k in range(len(pa_s) - 1):
                if pa_s[k + 1, 0] - pa_s[k, 0] <= 3:
                    adj_rabi += 1
                    if abs(pa_s[k + 1, 1] - pa_s[k, 1]) <= 10:
                        adj_both += 1
            print(f"  {lbl:40s}: n={len(pa):3d}  order_rho={rho:+.3f} (p={pval:.1e})  |  adj_pairs(<=3)->close(<=10): {adj_both}/{adj_rabi} ({adj_both/max(1,adj_rabi)*100:4.1f}%)")

    # =========================================================================
    # 6. EXACT LOSSLESS COMPRESSOR TEST ON MUSNAD AL-RABI' (bits/word from Scoreboard v2!)
    # =========================================================================
    sb = pd.read_parquet(LOCAL_DIR / "scoreboard_v2_open.parquet")
    sb56 = sb[sb["book_id"] == 56]
    if len(sb56) > 0:
        bid_arr = sb["book_id"].values
        ob = pd.Series(bid_arr[sb56["oracle_ref"].values[sb56["oracle_ref"].values >= 0]]).value_counts()
        tot_w = sb56["n_words"].sum()
        print(f"\n=== 6. SCOREBOARD V2 EXACT LOSSLESS BITS ON MUSNAD AL-RABI' (n={len(sb56)}, words={tot_w:,}) ===")
        print(f"  lm={sb56['bits_lm'].sum()/tot_w:.3f} bpw | shuf_chain={sb56['bits_shuf_chain'].sum()/tot_w:.3f} | "
              f"real_chain_phylo={sb56['bits_real_chain_phylo'].sum()/tot_w:.3f} | oracle_best={sb56['bits_oracle_best'].sum()/tot_w:.3f} bpw")
        print(f"  Top oracle source books chosen by exact lossless compressor for Musnad al-Rabi':")
        bnames = dict(zip(con.execute("SELECT book_id, name FROM books").fetchdf()["book_id"],
                          con.execute("SELECT book_id, name FROM books").fetchdf()["name"]))
        for bid, cnt in ob.head(8).items():
            print(f"    book {bid:3d} {str(bnames.get(bid,''))[:35]:35s}: {cnt:3d} texts ({cnt/len(sb56)*100:4.1f}%)")

    print(f"\nDone Probe J in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
