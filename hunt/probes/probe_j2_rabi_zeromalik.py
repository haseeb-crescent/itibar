"""Probe J2: Zero-Malik-Chain Control & Full Source-Book X-Ray of Musnad al-Rabi' (Ibadi, book 56).

Crucial follow-up to Probe J:
  1. In Probe J, Bukhari/Ahmad had high similarity to Musnad al-Rabi' too — WHY?
     Because Bukhari & Ahmad ALSO quote Malik's Muwatta'!
     Test: Compare Musnad al-Rabi' (book 56) against:
       (a) Malik's Muwatta' (books 8, 26)
       (b) Sunni books WITH Malik REMOVED from their chains (strictly NON-Malik chains!)
     Does Musnad al-Rabi' match MALIK'S UNIQUE TEXT far closer than EVERY non-Malik chain in the entire corpus?!
  2. Test EXCLUSIVITY: Find hadiths in Musnad al-Rabi' that match Malik's Muwatta' (Dice >= 0.85) while
     ALL non-Malik Sunni chains in the same theme have Dice < 0.65! Print concrete side-by-side Arabic texts!
  3. Also check Musnad al-Rabi's NON-Muwatta' hadiths (the ones NOT in Malik's Muwatta', especially no 751-900!):
     Do THEY match a specific Sunni book (e.g., Musnad Ahmad, Bukhari, Muslim, Abu Dawud, Ibn Abi Shayba),
     or are they genuinely independent Ibadi material?!
  4. Check Musnad Zayd (book 55, Zaydi) with the EXACT SAME zero-Malik-chain control!
"""
from __future__ import annotations

import math
import time
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

from hunt.lib.data import get_con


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


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    MALIK_ID = 6659

    r56 = con.execute(
        """
        SELECT t.version_id, t.group_id, t.no_inbook, t.tok_cmp, t.companions
        FROM texts_open t
        WHERE t.book_id = 56 AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        ORDER BY t.no_inbook
        """
    ).fetchdf()
    gids = set(int(g) for g in r56["group_id"].unique())
    con.register("j2_gids", pd.DataFrame({"group_id": list(gids)}))

    # Load ALL Sunni versions in these group_ids, tagging whether MALIK (6659) sits ANYWHERE on their chain!
    sunni = con.execute(
        """
        WITH malik_sanads AS (
            SELECT DISTINCT sr.sanad_id
            FROM sanad_rawis sr
            JOIN chains_open c ON sr.sanad_id = c.sanad_id
            WHERE sr.rawi_id = 6659
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.name AS book_name, b.year AS book_year,
            t.tok_cmp,
            (t.book_id IN (8, 25, 26, 46)) OR (ms.sanad_id IS NOT NULL) AS via_malik
        FROM texts_open t
        JOIN j2_gids g ON t.group_id = g.group_id
        JOIN books b ON t.book_id = b.book_id
        LEFT JOIN malik_sanads ms ON (CASE WHEN len(t.attrib_chains)>0 THEN t.attrib_chains[1] ELSE t.chains[1] END) = ms.sanad_id
        WHERE t.book_id NOT IN (55, 56) AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()

    by_g_malik = defaultdict(list)
    by_g_nonmalik = defaultdict(list)
    by_gb_nonmalik = defaultdict(list)
    for row in sunni.itertuples(index=False):
        item = (int(row.book_id), str(row.book_name), int(row.book_year) if pd.notna(row.book_year) else -1, list(row.tok_cmp))
        if bool(row.via_malik):
            by_g_malik[int(row.group_id)].append(item)
        else:
            by_g_nonmalik[int(row.group_id)].append(item)
            by_gb_nonmalik[(int(row.group_id), int(row.book_id))].append(item)

    # Compare Musnad al-Rabi' against:
    #   (A) Muwatta' Malik (books 8 & 26)
    #   (B) BEST NON-MALIK SUNNI CHAIN across ALL 424 books! (and specifically NON-MALIK Bukhari, Muslim, Ahmad, Tayalisi, IAS!)
    paired = []
    smoking_guns = []
    non_muwatta_best_books = Counter()
    non_muwatta_sims = []

    for row in r56.itertuples(index=False):
        gid = int(row.group_id)
        no = int(row.no_inbook)
        tok = list(row.tok_cmp)
        m_muw = [x for x in by_g_malik.get(gid, []) if x[0] in (8, 26)]
        nm_all = by_g_nonmalik.get(gid, [])
        nm_early = [x for x in nm_all if 0 < x[2] <= 261]

        if m_muw and nm_all:
            best_m = max(m_muw, key=lambda x: dice(tok, x[3]))
            best_nm = max(nm_all, key=lambda x: dice(tok, x[3]))
            s_m = dice(tok, best_m[3])
            s_nm = dice(tok, best_nm[3])
            s_nm_e = max((dice(tok, x[3]) for x in nm_early), default=np.nan)
            # Non-Malik Bukhari(1), Muslim(2), Ahmad(9), Tayalisi(29), IAS(62)
            def nm_b(bid):
                lst = by_gb_nonmalik.get((gid, bid), [])
                return max((dice(tok, x[3]) for x in lst), default=np.nan)
            paired.append((no, gid, len(tok), s_m, s_nm, s_nm_e, nm_b(1), nm_b(2), nm_b(9), nm_b(29), nm_b(62)))
            if s_m >= 0.85 and s_nm <= 0.65 and len(tok) >= 12:
                smoking_guns.append((no, gid, s_m, s_nm, best_m[0], tok, best_m[3], best_nm[1], best_nm[3]))
        elif not m_muw and nm_all:
            best_nm = max(nm_all, key=lambda x: dice(tok, x[3]))
            s_nm = dice(tok, best_nm[3])
            non_muwatta_sims.append((no, s_nm, best_nm[0]))
            if s_nm >= 0.70:
                non_muwatta_best_books[best_nm[0]] += 1

    pdf = pd.DataFrame(paired, columns=["no", "gid", "len", "s_muwatta", "s_best_nonmalik_424", "s_best_nm_early261", "nm_bukhari", "nm_muslim", "nm_ahmad", "nm_tayalisi", "nm_ias"])
    print(f"=== 1. ZERO-MALIK-CHAIN CONTROL ON MUSNAD AL-RABI' (n={len(pdf)} texts present in Muwatta' AND non-Malik Sunni books) ===")
    print(f"  Muwatta' Malik (books 8/26 ONLY!)             : mean={pdf['s_muwatta'].mean():.4f}  P(>=0.80)={(pdf['s_muwatta']>=0.80).mean()*100:5.1f}%  P(>=0.90)={(pdf['s_muwatta']>=0.90).mean()*100:5.1f}%")
    print(f"  BEST of ALL 424 NON-MALIK SUNNI BOOKS combined: mean={pdf['s_best_nonmalik_424'].mean():.4f}  P(>=0.80)={(pdf['s_best_nonmalik_424']>=0.80).mean()*100:5.1f}%  P(>=0.90)={(pdf['s_best_nonmalik_424']>=0.90).mean()*100:5.1f}%")
    print(f"  BEST of ALL NON-MALIK EARLY (<=261) BOOKS     : mean={pdf['s_best_nm_early261'].mean():.4f}  P(>=0.80)={(pdf['s_best_nm_early261']>=0.80).mean()*100:5.1f}%")
    for col, lbl in [
        ("nm_bukhari", "NON-MALIK Sahih al-Bukhari (256)"),
        ("nm_muslim", "NON-MALIK Sahih Muslim (261)"),
        ("nm_ahmad", "NON-MALIK Musnad Ahmad (241)"),
        ("nm_tayalisi", "NON-MALIK Musnad Tayalisi (Basra, 204)"),
        ("nm_ias", "NON-MALIK Ibn Abi Shayba (Kufa, 235)"),
    ]:
        s = pdf[col].dropna()
        print(f"  {lbl:44s}: n={len(s):3d} mean={s.mean():.4f}  P(>=0.80)={(s>=0.80).mean()*100:5.1f}%")

    # Head-to-head: Muwatta' (1 single author!) vs BEST of ALL 424 NON-MALIK BOOKS combined!!
    m_wins = (pdf["s_muwatta"] > pdf["s_best_nonmalik_424"] + 0.01).sum()
    nm_wins = (pdf["s_best_nonmalik_424"] > pdf["s_muwatta"] + 0.01).sum()
    diff = pdf["s_muwatta"] - pdf["s_best_nonmalik_424"]
    se = diff.std() / math.sqrt(len(diff))
    print(f"\n  HEAD-TO-HEAD (1 author Malik vs BEST of ALL ~400,000 non-Malik chains across 424 books!):")
    print(f"    Malik wins {m_wins} vs ALL non-Malik combined wins {nm_wins} ({m_wins/max(1,m_wins+nm_wins)*100:.1f}% Malik win rate!)")
    print(f"    Mean advantage of Malik over BEST non-Malik in entire corpus: {diff.mean():+.4f} ± {1.96*se:.4f} (Z={diff.mean()/se:+.2f})")

    # Now compare: how often does a NORMAL non-Malik Basran book (al-Tayalisi, book 29!) beat ALL non-Malik chains using Malik's Muwatta'?!
    print("\n=== 2. FAIR COMPARISON CONTROL: BASRAN MUSNAD AL-TAYALISI (book 29) vs MALIK'S MUWATTA' ===")
    t29 = con.execute(
        """
        SELECT t.group_id, t.tok_cmp
        FROM texts_open t JOIN j2_gids g ON t.group_id = g.group_id
        WHERE t.book_id = 29 AND t.kind = 'full' AND len(t.tok_cmp) >= 6
        """
    ).fetchdf()
    ctrl_pairs = []
    for row in t29.itertuples(index=False):
        gid = int(row.group_id)
        tok = list(row.tok_cmp)
        m_muw = [x for x in by_g_malik.get(gid, []) if x[0] in (8, 26)]
        nm_all = [x for x in by_g_nonmalik.get(gid, []) if x[0] != 29]
        if m_muw and nm_all:
            s_m = max(dice(tok, x[3]) for x in m_muw)
            s_nm = max(dice(tok, x[3]) for x in nm_all)
            ctrl_pairs.append((s_m, s_nm))
    cp = np.array(ctrl_pairs)
    print(f"  Basran al-Tayalisi (n={len(cp)}): Muwatta' mean={cp[:,0].mean():.4f} vs Best non-Malik={cp[:,1].mean():.4f} "
          f"(diff={(cp[:,0]-cp[:,1]).mean():+.4f}, Malik win rate={(cp[:,0]>cp[:,1]+0.01).mean()*100:.1f}%)")

    print(f"\n=== 3. SMOKING-GUN EXAMPLES (Dice(Muwatta)>=0.85 while EVERY non-Malik chain in 424 books <=0.65! n={len(smoking_guns)}) ===")
    smoking_guns.sort(key=lambda x: x[2] - x[3], reverse=True)
    for no, gid, sm, snm, mb, rtok, mtok, nmb, nmtok in smoking_guns[:6]:
        print(f"\n  Rabi' no={no} (gid={gid}) | Dice(Muwatta book {mb})={sm:.3f} vs BEST non-Malik ({nmb})={snm:.3f}")
        print(f"    RABI'     : {' '.join(rtok[:22])}")
        print(f"    MUWATTA'  : {' '.join(mtok[:22])}")
        print(f"    BEST NON-M: {' '.join(nmtok[:22])}")

    print("\n=== 4. WHAT ABOUT MUSNAD AL-RABI' HADITHS *NOT* IN MALIK'S MUWATTA'? ===")
    nmdf = pd.DataFrame(non_muwatta_sims, columns=["no", "best_nm", "best_bid"])
    print(f"  Not in Muwatta' (n={len(nmdf)}): mean best-Sunni Dice={nmdf['best_nm'].mean():.3f}, P(>=0.80)={(nmdf['best_nm']>=0.80).mean()*100:.1f}%")
    print(f"    Core no<=750 (n={(nmdf['no']<=750).sum()}): mean={nmdf[nmdf['no']<=750]['best_nm'].mean():.3f}, P(>=0.80)={(nmdf[nmdf['no']<=750]['best_nm']>=0.80).mean()*100:.1f}%")
    print(f"    App  no> 750 (n={(nmdf['no']>750).sum()}): mean={nmdf[nmdf['no']>750]['best_nm'].mean():.3f}, P(>=0.80)={(nmdf[nmdf['no']>750]['best_nm']>=0.80).mean()*100:.1f}%")
    bnames = dict(zip(sunni["book_id"], sunni["book_name"]))
    print("  Top Sunni books matching Rabi's non-Muwatta' hadiths at >=0.70:")
    for bid, cnt in non_muwatta_best_books.most_common(8):
        print(f"    book {bid:3d} {str(bnames.get(bid,''))[:35]:35s}: {cnt:3d}")
    print(f"\nDone Probe J2 in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
