"""Probe I: The Sectarian Firewall (Musnad al-Rabi' [Ibadi] & Musnad Zayd [Zaydi])
AND Spatio-Temporal Geographic Diffusion / Money-Laundering Topology on the Answer Key!

Strictly operates on the 80% open split (vault excluded).

Part 1 — The Sectarian Firewall:
  Musnad al-Rabi' (book 56, Ibadi, compiled/rearranged by al-Warjilani d. 570, chains via al-Rabi' d. 170 ->
  Abu 'Ubayda -> Jabir b. Zayd d. 93) and Musnad Zayd (book 55, Zaydi, undated, chains via Zayd b. 'Ali d. 122).
  Test:
    1. How closely do their wordings match Sunni books in the EXACT SAME THEME (group_id)?
    2. CRITICAL FORENSIC TEST: Compare their wording similarity to:
       - Early pre-canonical Sunni books (<= 235 AH: Malik, Abd al-Razzaq, Tayalisi, Ibn Abi Shayba)
       - The Canonical Sahihayn (Bukhari d. 256, Muslim d. 261)
       - Ahmad's Musnad (d. 241) and other Sunan (275-303 AH)
       holding the SAME themes fixed!
       If Musnad al-Rabi' / Musnad Zayd are genuinely independent 2nd-century transmissions across the firewall,
       they should NOT preferentially match Bukhari/Muslim's unique derived variants over earlier Sunni books!
       If they were compiled/interpolated later from canonical Sunni collections, they WILL show a massive
       excess textual pull specifically toward Bukhari/Muslim (or a specific Sunni source book)!

Part 2 — Money-Laundering / Spatio-Temporal Diffusion & Backward-Built Topology on the Answer Key:
  On the Answer-Key citations of the 8 surviving authors (checking out vs failing!):
    - City-transition surprise (-log P(city_student | city_teacher))
    - Geographic boomerang / zigzag rate (A -> B -> A)
    - Teacher-choice entropy & "Golden Chain" (top-3 hub) overuse
    - Chain length / lifespan gap anomalies (impossible or extreme chronological jumps!)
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

    # =========================================================================
    # PART 1: THE SECTARIAN FIREWALL (BOOK 56 MUSNAD AL-RABI' & BOOK 55 MUSNAD ZAYD)
    # =========================================================================
    print("================================================================================")
    print("1. THE SECTARIAN FIREWALL: MUSNAD AL-RABI' (IBADI) & MUSNAD ZAYD (ZAYDI)")
    print("================================================================================")
    fw_books = [55, 56]
    # Load all texts in themes that appear in book 55 or 56!
    fw_df = con.execute(
        """
        WITH fw_gids AS (
            SELECT DISTINCT group_id FROM texts_open WHERE book_id IN (55, 56) AND kind = 'full' AND len(tok_cmp) >= 6
        )
        SELECT
            t.version_id, t.group_id, t.book_id, b.name AS book_name, b.year AS book_year, t.tok_cmp
        FROM texts_open t
        JOIN fw_gids fg ON t.group_id = fg.group_id
        JOIN books b ON t.book_id = b.book_id
        WHERE t.kind = 'full' AND len(t.tok_cmp) >= 6 AND t.copy_of IS NULL
        """
    ).fetchdf()

    by_gid = defaultdict(list)
    for row in fw_df.itertuples(index=False):
        by_gid[int(row.group_id)].append((int(row.book_id), row.book_name, int(row.book_year) if pd.notna(row.book_year) else -1, list(row.tok_cmp)))

    KEY_SUNNI = {
        8: "Muwatta Malik (179)",
        29: "Musnad Tayalisi (204)",
        61: "Musannaf Abd al-Razzaq (211)",
        62: "Musannaf Ibn Abi Shayba (235)",
        9: "Musnad Ahmad (241)",
        1: "Sahih al-Bukhari (256)",
        2: "Sahih Muslim (261)",
        4: "Sunan Abi Dawud (275)",
        3: "Jami al-Tirmidhi (279)",
        17: "Sunan al-Nasai Kubra (303)",
    }

    for fw_bid, fw_label in [(56, "Musnad al-Rabi' (Ibadi, book 56)"), (55, "Musnad Zayd (Zaydi, book 55)")]:
        print(f"\n--- {fw_label} ---")
        best_book_wins = Counter()
        sim_to_book = defaultdict(list)
        max_sims = []
        high_match_examples = []

        # Also run a STRICT PAIRED TEST on themes that appear in BOTH Bukhari/Muslim AND Early pre-236 Sunni books!
        paired_sahih_vs_early = []

        for gid, entries in by_gid.items():
            fw_list = [e for e in entries if e[0] == fw_bid]
            sunni_list = [e for e in entries if e[0] not in (55, 56)]
            if not fw_list or not sunni_list:
                continue
            fw_tok = fw_list[0][3]
            best_s = -1.0
            best_b = -1
            best_tok = None
            per_key_best = {}
            for bid, bnm, byr, stok in sunni_list:
                s = dice(fw_tok, stok)
                if s > best_s:
                    best_s = s
                    best_b = bid
                    best_tok = (bid, bnm, byr, stok)
                if bid in KEY_SUNNI:
                    if bid not in per_key_best or s > per_key_best[bid]:
                        per_key_best[bid] = s
            max_sims.append(best_s)
            best_book_wins[best_b] += 1
            for kbid, ks in per_key_best.items():
                sim_to_book[kbid].append(ks)
            if best_s >= 0.85 and len(fw_tok) >= 10 and len(high_match_examples) < 5:
                high_match_examples.append((gid, best_s, best_tok[0], best_tok[1], best_tok[2], fw_tok[:16], best_tok[3][:16]))

            # Paired test: themes present in BOTH (Bukhari or Muslim) AND (Malik/Tayalisi/Abd al-Razzaq/Ibn Abi Shayba)
            sah_s = [per_key_best[b] for b in (1, 2) if b in per_key_best]
            ear_s = [per_key_best[b] for b in (8, 29, 61, 62) if b in per_key_best]
            if sah_s and ear_s:
                paired_sahih_vs_early.append((max(sah_s), max(ear_s), np.mean(sah_s), np.mean(ear_s)))

        ms = np.asarray(max_sims)
        print(f"  Matched themes={len(ms):,d} | Best-Sunni Dice: mean={ms.mean():.3f}, median={np.median(ms):.3f}, "
              f"P(>=0.70)={(ms>=0.70).mean()*100:.1f}%, P(>=0.85)={(ms>=0.85).mean()*100:.1f}%, P(>=0.95)={(ms>=0.95).mean()*100:.1f}%")
        print("  Mean similarity to each key Sunni collection (when theme present in both):")
        for kbid, klbl in KEY_SUNNI.items():
            vals = sim_to_book[kbid]
            if len(vals) >= 15:
                a = np.asarray(vals)
                print(f"    {klbl:32s}: n={len(a):3d}  mean={a.mean():.3f}  P(>=0.80)={(a>=0.80).mean()*100:4.1f}%  P(>=0.90)={(a>=0.90).mean()*100:4.1f}%")
        if paired_sahih_vs_early:
            pa = np.asarray(paired_sahih_vs_early)
            diff_m = (pa[:, 2] - pa[:, 3]).mean()
            se_m = (pa[:, 2] - pa[:, 3]).std() / math.sqrt(len(pa))
            print(f"  PAIRED SAME-THEME TEST (Sahihayn vs Early<=235, n={len(pa):3d} themes): "
                  f"Sahihayn mean={pa[:,2].mean():.3f} vs Early<=235 mean={pa[:,3].mean():.3f}  "
                  f"Diff={diff_m:+.4f} (±{1.96*se_m:.4f}, Z={diff_m/max(se_m,1e-9):+.2f})")
        print("  Top 8 Sunni books winning the closest match:")
        bnames = dict(zip(fw_df["book_id"], fw_df["book_name"]))
        for bid, cnt in best_book_wins.most_common(8):
            print(f"    book {bid:3d} {str(bnames.get(bid,''))[:35]:35s}: {cnt:3d} wins ({cnt/len(ms)*100:4.1f}%)")
        if high_match_examples:
            print("  Sample near-verbatim cross-firewall matches (>=0.85 Dice, >=10 words):")
            for gid, s, b, bnm, byr, ft, st in high_match_examples[:3]:
                print(f"    gid={gid} sim={s:.3f} vs book {b} ({bnm}, {byr}):")
                print(f"      FW   : {' '.join(ft)}")
                print(f"      SUNNI: {' '.join(st)}")

    # =========================================================================
    # PART 2: SPATIO-TEMPORAL DIFFUSION & MONEY-LAUNDERING TOPOLOGY ON ANSWER KEY
    # =========================================================================
    print("\n================================================================================")
    print("2. SPATIO-TEMPORAL GEOGRAPHIC DIFFUSION & TOPOLOGY ON THE ANSWER KEY (OPEN SPLIT)")
    print("================================================================================")
    # Build city transition matrix P(city_student | city_teacher) across ALL connected trusted chains in open split!
    rawi_df = con.execute("SELECT id, death_year, iqama FROM rawis").fetchdf()
    rawi_dy = {int(r): int(d) for r, d in zip(rawi_df["id"], rawi_df["death_year"]) if pd.notna(d)}

    def canon_city(iq):
        if pd.isna(iq) or not str(iq).strip():
            return None
        s = str(iq).strip()
        for k, v in [("المدينة", "Medina"), ("مكة", "Mecca"), ("الكوفة", "Kufa"), ("البصرة", "Basra"),
                     ("بغداد", "Baghdad"), ("دمشق", "Syria"), ("الشام", "Syria"), ("مصر", "Egypt"),
                     ("نيسابور", "Khurasan"), ("مرو", "Khurasan"), ("خراسان", "Khurasan"), ("واسط", "Wasit"),
                     ("اليمن", "Yemen"), ("أصبهان", "Isfahan")]:
            if k in s:
                return v
        return "Other"

    rawi_city = {int(r): canon_city(iq) for r, iq in zip(rawi_df["id"], rawi_df["iqama"])}

    # Load Answer-Key citations (8 whole authors) + their full chains!
    WHOLE_AUTHORS = [6659, 1012, 6805, 3585, 4533, 4698, 5049, 488]
    ak = con.execute(
        f"""
        WITH auth_sets AS (
            SELECT DISTINCT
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
        cites AS (
            SELECT
                c.sanad_id, c.group_id, c.length, c.weakest_rank_no_full AS weakest_rank,
                c.connected, sr_a.rawi_id AS auth_id, sr_a.pos AS auth_pos, sr_t.rawi_id AS teacher_id
            FROM chains_open c
            JOIN books b ON c.book_id = b.book_id
            JOIN sanad_rawis sr_a ON c.sanad_id = sr_a.sanad_id AND sr_a.pos >= 1
            JOIN sanad_rawis sr_t ON c.sanad_id = sr_t.sanad_id AND sr_t.pos = sr_a.pos + 1
            WHERE sr_a.rawi_id IN ({','.join(map(str, WHOLE_AUTHORS))})
              AND COALESCE(b.compiler_rawi, -1) != sr_a.rawi_id
        )
        SELECT cites.*, (ase.auth_id IS NOT NULL) AS checks_out
        FROM cites
        LEFT JOIN auth_sets ase ON cites.auth_id = ase.auth_id AND cites.group_id = ase.group_id AND cites.teacher_id = ase.teacher_id
        """
    ).fetchdf()

    # Load chains for these sanads
    sids = set(int(x) for x in ak["sanad_id"].values)
    sr = con.execute("SELECT sr.sanad_id, sr.pos, sr.rawi_id FROM sanad_rawis sr JOIN chains_open c ON sr.sanad_id = c.sanad_id ORDER BY sr.sanad_id, sr.pos").fetchdf()
    ch_map = {}
    sa, ra = sr["sanad_id"].values, sr["rawi_id"].values
    sp = np.flatnonzero(np.diff(sa)) + 1
    for a, b in zip(np.concatenate(([0], sp)), np.concatenate((sp, [len(sa)]))):
        sid = int(sa[a])
        if sid in sids:
            ch_map[sid] = ra[a:b].tolist()

    # Compute city-transition frequencies & teacher-student link rarity (narrator_links!)
    nl_df = con.execute("SELECT teacher, student, chains FROM '/Users/hasee/dev/itibar/out/narrator_links.parquet'").fetchdf()
    link_freq = {(int(t), int(s)): float(c) for t, s, c in zip(nl_df["teacher"], nl_df["student"], nl_df["chains"])}
    # City transitions on passing chains vs failing chains below auth_pos!
    rows_geo = []
    for row in ak.itertuples(index=False):
        ch = ch_map.get(int(row.sanad_id))
        if not ch:
            continue
        ap = int(row.auth_pos)
        if ap >= len(ch):
            continue
        # Inspect ONLY the portion BELOW auth_pos (pos 0 .. auth_pos), which is the claimed route AFTER the author!
        sub_ch = ch[:ap + 1]
        cities = [rawi_city.get(r) for r in sub_ch]
        valid_c = [c for c in cities if c is not None]
        n_hops_below = ap
        # City hops (distinct city changes)
        city_changes = sum(1 for k in range(len(valid_c) - 1) if valid_c[k] != valid_c[k + 1])
        # Boomerang (A -> B -> A)
        boomerang = int(any(valid_c[k] == valid_c[k + 2] and valid_c[k] != valid_c[k + 1] for k in range(len(valid_c) - 2)))
        # Min link frequency below author (rare/hapax edge!) & chronological gap anomalies
        edge_freqs = [link_freq.get((sub_ch[k + 1], sub_ch[k]), 0.0) for k in range(len(sub_ch) - 1)]
        min_edge = min(edge_freqs) if edge_freqs else 0.0
        # Lifespan gaps (dy_student - dy_teacher)
        gaps = []
        for k in range(len(sub_ch) - 1):
            dt = rawi_dy.get(sub_ch[k + 1], -1)
            ds = rawi_dy.get(sub_ch[k], -1)
            if dt > 0 and ds > 0:
                gaps.append(ds - dt)
        max_gap = max(gaps) if gaps else np.nan
        min_gap = min(gaps) if gaps else np.nan
        rows_geo.append((int(row.checks_out), int(row.weakest_rank) if pd.notna(row.weakest_rank) else 99,
                         n_hops_below, len(valid_c), city_changes, boomerang, min_edge, max_gap, min_gap))

    gdf = pd.DataFrame(rows_geo, columns=["checks_out", "weakest_rank", "hops_below", "n_cities", "city_changes", "boomerang", "min_edge_freq", "max_gap", "min_gap"])
    for co, lbl in [(1, "CHECKS OUT (in author's book)"), (0, "FAILS (not in author's book)")]:
        s = gdf[gdf["checks_out"] == co]
        print(
            f"  {lbl:32s}: n={len(s):5,d}  hops_below={s['hops_below'].mean():.2f}  "
            f"city_changes/hop={(s['city_changes']/np.maximum(1,s['n_cities']-1)).mean():.3f}  "
            f"boomerang={s['boomerang'].mean()*100:4.2f}%  "
            f"hapax_edge(<=2)={(s['min_edge_freq']<=2).mean()*100:5.2f}%  "
            f"extreme_gap(>80y)={(s['max_gap']>80).mean()*100:4.2f}%  "
            f"impossible_gap(<0y)={(s['min_gap']<0).mean()*100:4.2f}%"
        )
    # Also check ONLY among TRUSTED chains (weakest_rank <= 4)!!
    t_gdf = gdf[gdf["weakest_rank"] <= 4]
    print("\n  --- RESTRICTED TO ALL-TRUSTED CHAINS ONLY (weakest_rank <= 4) ---")
    for co, lbl in [(1, "TRUSTED + CHECKS OUT"), (0, "TRUSTED + FAILS")]:
        s = t_gdf[t_gdf["checks_out"] == co]
        print(
            f"  {lbl:32s}: n={len(s):5,d}  "
            f"city_changes/hop={(s['city_changes']/np.maximum(1,s['n_cities']-1)).mean():.3f}  "
            f"boomerang={s['boomerang'].mean()*100:4.2f}%  "
            f"hapax_edge(<=2)={(s['min_edge_freq']<=2).mean()*100:5.2f}%  "
            f"extreme_gap(>80y)={(s['max_gap']>80).mean()*100:4.2f}%"
        )
    print(f"\nDone Probe I in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
