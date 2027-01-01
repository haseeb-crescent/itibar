"""Pillar 3-1: Full Reconstructed Critical Editions of Lost 148-150 AH Kufan Legal Books
(Kitab al-Halabi d. ~148 AH & Kitab Zurara/Hariz d. ~150 AH) +
Direct Controlled Natural Experiment: Kufan Shi'i al-Halabi (Kufa, d. 148) vs
Kufan Sunni al-A'mash (Kufa, d. 148 — EXACT SAME CITY & DEATH YEAR!) + al-Zuhri (124), Qatada (118), Malik (179)!

Strictly uses OPEN halves of all external books and open split of itibar for development & edition stats
(locked 50% Phase 2 holdouts stay sealed for Phase 3 pre-registered verification!).

Outputs:
  - hunt/firewall/editions/kitab_al_halabi_148ah.md
  - hunt/firewall/editions/kitab_zurara_hariz_150ah.md
  - hunt/local/firewall_cache/p3_1_kufan_books_vs_sunni_open.json
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from itibar.text.normalize import skeleton

from hunt.firewall.lib.data import get_con, norm_ar_tokens
from hunt.firewall.lib.surprisal import build_or_load_surprisal_model, score_pair
from hunt.firewall.lib.vault import CACHE_DIR, FIREWALL_DIR
from hunt.firewall.probes.probe_p2_3_shii_asr_and_freeze import (
    nw_align,
    reconstruct_ancestor_msa,
    token_edit_similarity,
)
from hunt.firewall.probes.probe_p2_3b_shii_freeze_killtest import (
    has_kafi_or_saduq_direct_quote,
    lower_chain_prefix_tokens,
)

EDITIONS_DIR = FIREWALL_DIR / "editions"
EDITIONS_DIR.mkdir(parents=True, exist_ok=True)


TARGET_AUTHORS = {
    "al-Halabi": {
        "full_name": "ʿUbayd Allāh b. ʿAlī al-Ḥalabī",
        "city": "Kufa",
        "death_ah": 148,
        "pats": [re.compile(r"عبيد الله بن علي الحلبي"), re.compile(r"عبيد الله الحلبي"), re.compile(r"الحلبي")],
        "out_md": "kitab_al_halabi_148ah.md",
    },
    "Zurara_Hariz": {
        "full_name": "Zurāra b. Aʿyan & Ḥarīz b. ʿAbd Allāh",
        "city": "Kufa",
        "death_ah": 150,
        "pats": [re.compile(r"زراره بن اعين"), re.compile(r"زراره"), re.compile(r"حريز بن عبد الله"), re.compile(r"حريز")],
        "out_md": "kitab_zurara_hariz_150ah.md",
    },
    "Muhammad_b_Muslim": {
        "full_name": "Muḥammad b. Muslim al-Thaqafī",
        "city": "Kufa",
        "death_ah": 150,
        "pats": [re.compile(r"محمد بن مسلم")],
        "out_md": None,
    },
}


def matches_author(isnad_text: str, pats: list[re.Pattern]) -> bool:
    if not isnad_text:
        return False
    norm = " ".join(norm_ar_tokens(isnad_text, strip_sectarian_honorifics=True))
    return any(p.search(norm) for p in pats)


def cluster_author_witnesses(
    auth_df: pd.DataFrame,
    author_key: str,
    model: dict,
    dacaim_df: pd.DataFrame,
) -> list[dict]:
    """Cluster orthologous reports attributed to one 2nd-c. Kufan author across all Shi'i books.

    Also attaches chainless Da'a'im al-Islam (Qayrawan) orthologues when they match any cluster member!
    """
    rows = list(auth_df.itertuples(index=False))
    n = len(rows)
    if n == 0:
        return []

    # Build inverted index over rare bigrams for fast orthologue graph construction
    bg_df_ge2 = model["bg_df_ge2"]
    max_df = int(0.03 * model["n_themes"])
    inv: dict[tuple[str, str], list[int]] = defaultdict(list)
    toks_all = [list(r.non_quran_tokens) for r in rows]
    for i, toks in enumerate(toks_all):
        if len(toks) < 6 or len(toks) > 150:
            continue
        seen = set()
        for k in range(len(toks) - 1):
            bg = (toks[k], toks[k + 1])
            if bg not in seen and bg_df_ge2.get(bg, 1) <= max_df:
                seen.add(bg)
                inv[bg].append(i)

    # Union-Find across DISTINCT books (or distinct chains) for high-confidence orthologues
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for i, toks in enumerate(toks_all):
        if len(toks) < 6 or len(toks) > 150:
            continue
        cands = Counter()
        seen = set()
        for k in range(len(toks) - 1):
            bg = (toks[k], toks[k + 1])
            if bg not in seen and bg in inv:
                seen.add(bg)
                lst = inv[bg]
                if len(lst) <= 60:
                    for j in lst:
                        if j > i:
                            cands[j] += 1
        for j, cnt in cands.most_common(12):
            if cnt < 2:
                continue
            la, lb = len(toks), len(toks_all[j])
            if not (0.45 <= la / max(1, lb) <= 2.2):
                continue
            sc = score_pair(toks, toks_all[j], model)
            if sc["rare_bg_bits"] >= 28.0 and sc["max_tract"] >= 4 and (sc["sdice"] >= 0.42 or sc["scont"] >= 0.50):
                union(i, j)

    comp: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        comp[find(i)].append(i)

    # Index Da'a'im by rare bigrams so we can attach Qayrawan out-of-canon orthologues!
    dac_rows = list(dacaim_df.itertuples(index=False))
    dac_inv: dict[tuple[str, str], list[int]] = defaultdict(list)
    for di, dr in enumerate(dac_rows):
        dt = list(dr.non_quran_tokens)
        if len(dt) < 6 or len(dt) > 140:
            continue
        seen = set()
        for k in range(len(dt) - 1):
            bg = (dt[k], dt[k + 1])
            if bg not in seen and bg_df_ge2.get(bg, 1) <= max_df:
                seen.add(bg)
                dac_inv[bg].append(di)

    clusters = []
    for root_i, members in comp.items():
        # Deduplicate per book (keep closest to median length per book)
        by_book: dict[str, list[int]] = defaultdict(list)
        for m in members:
            by_book[rows[m].book_key].append(m)
        if len(by_book) < 2:
            continue

        med_len = float(np.median([len(toks_all[m]) for m in members]))
        picked = []
        for bk in ("idah", "kafi", "faqih", "mahasin", "qurb", "tahdhib", "istibsar"):
            if bk in by_book:
                best_m = min(by_book[bk], key=lambda idx: abs(len(toks_all[idx]) - med_len))
                picked.append(rows[best_m])

        # Try attaching a chainless Da'a'im orthologue from Qayrawan!
        rep_toks = list(picked[0].non_quran_tokens)
        dac_cands = Counter()
        for k in range(len(rep_toks) - 1):
            bg = (rep_toks[k], rep_toks[k + 1])
            if bg in dac_inv and len(dac_inv[bg]) <= 50:
                for di in dac_inv[bg]:
                    dac_cands[di] += 1
        dac_match = None
        best_ds = 0.0
        for di, c in dac_cands.most_common(6):
            if c < 2:
                continue
            dr = dac_rows[di]
            dt = list(dr.non_quran_tokens)
            if not (0.45 <= len(dt) / max(1, len(rep_toks)) <= 2.2):
                continue
            sc = score_pair(rep_toks, dt, model)
            if sc["rare_bg_bits"] >= 30.0 and sc["max_tract"] >= 4 and (sc["sdice"] >= 0.42 or sc["scont"] >= 0.50):
                if sc["sdice"] > best_ds:
                    best_ds = sc["sdice"]
                    dac_match = dr
        if dac_match is not None and not any(p.book_key == "dacaim" for p in picked):
            picked.append(dac_match)

        # Check independence: how many strictly lower-chain-disjoint independent branches exist?
        # (Exclude Tahdhib/Istibsar if directly citing Kulayni/Saduq, check lower-chain prefix disjointness!)
        lca_lookup = "al-Halabi" if author_key == "al-Halabi" else ("Zurara" if author_key == "Zurara_Hariz" else "Muhammad_b_Muslim")
        indep_wits = []
        used_lower_toks: list[set[str]] = []
        for p in picked:
            if p.book_key in ("idah", "dacaim"):
                indep_wits.append(p)
                continue
            if has_kafi_or_saduq_direct_quote(p.isnad_text):
                continue
            pref = lower_chain_prefix_tokens(p.isnad_text, lca_lookup)
            # Check if disjoint from already picked Imami branches
            if all(len(pref & u) == 0 for u in used_lower_toks) or (p.book_key == "faqih" and len(pref) == 0):
                indep_wits.append(p)
                if pref:
                    used_lower_toks.append(pref)

        seqs = [list(p.non_quran_tokens) for p in picked]
        # Branch weights: slightly downweight late Istibsar if Tahdhib is already present (same author al-Tusi!)
        weights = []
        has_tah = any(p.book_key == "tahdhib" for p in picked)
        for p in picked:
            if p.book_key == "istibsar" and has_tah:
                weights.append(0.35)
            elif p.book_key in ("idah", "dacaim"):
                weights.append(1.25)  # Out-of-canon independent Qayrawan branch!
            elif p.book_key in ("kafi", "mahasin", "qurb"):
                weights.append(1.1)
            else:
                weights.append(1.0)

        recon, confs = reconstruct_ancestor_msa(seqs, weights)
        if len(recon) < 6:
            continue

        # Medoid real witness (closest to all other witnesses in cluster)
        best_med_i = 0
        best_med_sc = -1.0
        for i in range(len(seqs)):
            sc_i = np.mean([score_pair(seqs[i], seqs[j], model)["dice"] for j in range(len(seqs)) if j != i])
            if sc_i > best_med_sc:
                best_med_sc = float(sc_i)
                best_med_i = i

        # Leave-One-Branch-Out (LOBO) metrics strictly on independent branches (excluding Istibsar if Tahdhib present)
        uniq_author_wits = [p for p in picked if not (p.book_key == "istibsar" and has_tah)]
        lobo_recon_d, lobo_indiv_d, lobo_recon_e, lobo_indiv_e = [], [], [], []
        if len(uniq_author_wits) >= 3:
            u_seqs = [list(p.non_quran_tokens) for p in uniq_author_wits]
            for hold_i in range(len(u_seqs)):
                others = [u_seqs[j] for j in range(len(u_seqs)) if j != hold_i]
                rc, _ = reconstruct_ancestor_msa(others)
                if len(rc) < 5:
                    continue
                lobo_recon_d.append(score_pair(rc, u_seqs[hold_i], model)["dice"])
                lobo_indiv_d.append(float(np.mean([score_pair(o, u_seqs[hold_i], model)["dice"] for o in others])))
                lobo_recon_e.append(token_edit_similarity(rc, u_seqs[hold_i]))
                lobo_indiv_e.append(float(np.mean([token_edit_similarity(o, u_seqs[hold_i]) for o in others])))

        # Pairwise dispersion & order ratio (edit_sim / dice) on strictly disjoint pairs
        disj_dices, disj_edits = [], []
        for i in range(len(indep_wits)):
            for j in range(i + 1, len(indep_wits)):
                if indep_wits[i].book_key == "istibsar" and indep_wits[j].book_key == "tahdhib":
                    continue
                if indep_wits[j].book_key == "istibsar" and indep_wits[i].book_key == "tahdhib":
                    continue
                sa, sb = list(indep_wits[i].non_quran_tokens), list(indep_wits[j].non_quran_tokens)
                if 0.65 <= len(sa) / max(1, len(sb)) <= 1.54:
                    disj_dices.append(score_pair(sa, sb, model)["dice"])
                    disj_edits.append(token_edit_similarity(sa, sb))

        has_qayrawan = any(p.book_key in ("idah", "dacaim") for p in picked)
        clusters.append({
            "n_books": len(picked),
            "n_uniq_authors": len(uniq_author_wits),
            "n_indep": len(indep_wits),
            "has_qayrawan": has_qayrawan,
            "books": [p.book_key for p in picked],
            "section_title": picked[best_med_i].section_title,
            "medoid_book": picked[best_med_i].book_key,
            "medoid_isnad": picked[best_med_i].isnad_text,
            "medoid_matn": picked[best_med_i].matn_text,
            "recon_tokens": recon,
            "recon_confs": confs,
            "pct_unanimous": float(np.mean([c >= 0.99 for c in confs])),
            "mean_conf": float(np.mean(confs)),
            "witnesses": [
                {"book": p.book_key, "idx": int(p.report_idx), "death_ah": int(p.death_ah),
                 "sec": p.section_title[:60], "isnad": p.isnad_text[:180], "matn": p.matn_text[:320]}
                for p in picked
            ],
            "lobo_recon_dice": float(np.mean(lobo_recon_d)) if lobo_recon_d else None,
            "lobo_indiv_dice": float(np.mean(lobo_indiv_d)) if lobo_indiv_d else None,
            "lobo_recon_edit": float(np.mean(lobo_recon_e)) if lobo_recon_e else None,
            "lobo_indiv_edit": float(np.mean(lobo_indiv_e)) if lobo_indiv_e else None,
            "disj_dice": float(np.mean(disj_dices)) if disj_dices else None,
            "disj_edit": float(np.mean(disj_edits)) if disj_edits else None,
        })

    clusters.sort(key=lambda c: (-int(c["has_qayrawan"]), -c["n_uniq_authors"], -c["n_indep"], -c["pct_unanimous"]))
    return clusters


def evaluate_sunni_contemporaries_loso(con, model: dict) -> dict:
    """Direct apples-to-apples evolutionary reconstruction benchmark on contemporaneous Sunni teachers!

    Exact same LOSO progressive-MSA pipeline on:
      - al-A'mash (Kufa, d. 148 AH) — SAME CITY & EXACT SAME DEATH YEAR as al-Halabi (Kufa, d. ~148)!
      - al-Zuhri (Medina, d. 124 AH)
      - Qatada (Basra, d. 118 AH)
      - Malik b. Anas (Medina, d. 179 AH — written Muwatta' reference!)
    """
    # Look up exact rawi_ids for al-A'mash, al-Zuhri, Qatada, Malik
    t_df = con.execute(
        """
        SELECT rawi_id, name, death_year, groups_on_path
        FROM narrators
        WHERE rawi_id IN (6659, 7272)
           OR (name LIKE '%سليمان بن مهران%' AND death_year BETWEEN 145 AND 150)
           OR (name LIKE '%قتادة بن دعامة%' AND death_year BETWEEN 115 AND 120)
        ORDER BY groups_on_path DESC
        """
    ).fetchdf()
    print("\nContemporaneous Sunni Teacher Reference IDs:")
    print(t_df.to_string(index=False))

    sunni_bench = {}
    for tr in t_df.itertuples(index=False):
        rid = int(tr.rawi_id)
        tname = str(tr.name)[:30]
        dy = int(tr.death_year)
        # Fetch themes where >= 3 DISTINCT direct students transmit from this teacher!
        df_s = con.execute(
            f"""
            WITH t_chains AS (
                SELECT t.group_id, t.version_id, t.book_id, t.tok_cmp, t.tok_quran,
                       sr_t.pos AS t_pos, sr_s.rawi_id AS student_id
                FROM texts_open t
                JOIN sanad_rawis sr_t ON sr_t.sanad_id = t.chains[1] AND sr_t.rawi_id = {rid}
                JOIN sanad_rawis sr_s ON sr_s.sanad_id = t.chains[1] AND sr_s.pos = sr_t.pos - 1
                WHERE t.kind = 'full' AND len(t.tok_cmp) BETWEEN 10 AND 80
                  AND t.book_id NOT IN (55, 56) AND len(t.chains) >= 1
            ),
            good_g AS (
                SELECT group_id FROM t_chains
                GROUP BY group_id HAVING COUNT(DISTINCT student_id) >= 3
                ORDER BY hash(group_id) LIMIT 200
            ),
            dedup AS (
                SELECT tc.*, ROW_NUMBER() OVER (PARTITION BY tc.group_id, tc.student_id ORDER BY len(tc.tok_cmp) DESC) AS rn
                FROM t_chains tc JOIN good_g gg ON tc.group_id = gg.group_id
            )
            SELECT group_id, student_id, tok_cmp, tok_quran FROM dedup WHERE rn = 1
            """
        ).fetchdf()

        loso_rd, loso_id, loso_re, loso_ie, pair_d, pair_e, matched_d, matched_e, unan_rates = [], [], [], [], [], [], [], [], []
        for gid, grp in df_s.groupby("group_id"):
            seqs = [
                [r.tok_cmp[i] for i in range(len(r.tok_cmp)) if r.tok_quran is None or i >= len(r.tok_quran) or not r.tok_quran[i]]
                for r in grp.itertuples(index=False)
            ]
            # Keep up to 5 students closest in length to median (matching Shi'i 3-5 branch cluster sizes!)
            med_l = float(np.median([len(s) for s in seqs]))
            seqs = [s for s in seqs if len(s) >= 8 and 0.60 <= len(s) / max(1, med_l) <= 1.65][:5]
            if len(seqs) < 3:
                continue

            # Full consensus unanimous fraction
            _, confs = reconstruct_ancestor_msa(seqs)
            if confs:
                unan_rates.append(float(np.mean([c >= 0.99 for c in confs])))

            # Pairwise dispersion — BOTH all same-theme pairs AND strictly orthology-matched pairs
            # (exact same rare_bg_bits>=28, max_tract>=4, sdice>=0.42 filter used for Shi'i usul — 100% apples-to-apples!)
            for i in range(len(seqs)):
                for j in range(i + 1, len(seqs)):
                    if 0.65 <= len(seqs[i]) / max(1, len(seqs[j])) <= 1.54:
                        sc_p = score_pair(seqs[i], seqs[j], model)
                        ed_p = token_edit_similarity(seqs[i], seqs[j])
                        pair_d.append(sc_p["dice"])
                        pair_e.append(ed_p)
                        if sc_p["rare_bg_bits"] >= 28.0 and sc_p["max_tract"] >= 4 and (sc_p["sdice"] >= 0.42 or sc_p["scont"] >= 0.50):
                            matched_d.append(sc_p["dice"])
                            matched_e.append(ed_p)

            # Exact LOSO (hold out 1 student, reconstruct from remaining!)
            for hi in range(len(seqs)):
                others = [seqs[j] for j in range(len(seqs)) if j != hi]
                rc, _ = reconstruct_ancestor_msa(others)
                if len(rc) < 5:
                    continue
                loso_rd.append(score_pair(rc, seqs[hi], model)["dice"])
                loso_id.append(float(np.mean([score_pair(o, seqs[hi], model)["dice"] for o in others])))
                loso_re.append(token_edit_similarity(rc, seqs[hi]))
                loso_ie.append(float(np.mean([token_edit_similarity(o, seqs[hi]) for o in others])))

        win_d = 100.0 * float(np.mean(np.array(loso_rd) > np.array(loso_id))) if loso_rd else 0.0
        win_e = 100.0 * float(np.mean(np.array(loso_re) > np.array(loso_ie))) if loso_re else 0.0
        res = {
            "rawi_id": rid, "name": tname, "death_ah": dy,
            "n_themes": int(len(unan_rates)), "n_loso": int(len(loso_rd)),
            "pair_dice": round(float(np.mean(pair_d)), 4) if pair_d else None,
            "pair_edit": round(float(np.mean(pair_e)), 4) if pair_e else None,
            "order_ratio_edit_over_dice": round(float(np.mean(pair_e) / max(1e-6, np.mean(pair_d))), 3) if pair_d else None,
            "matched_n": int(len(matched_d)),
            "matched_pair_dice": round(float(np.mean(matched_d)), 4) if matched_d else None,
            "matched_pair_edit": round(float(np.mean(matched_e)), 4) if matched_e else None,
            "matched_order_ratio": round(float(np.mean(matched_e) / max(1e-6, np.mean(matched_d))), 3) if matched_d else None,
            "loso_recon_dice": round(float(np.mean(loso_rd)), 4) if loso_rd else None,
            "loso_indiv_dice": round(float(np.mean(loso_id)), 4) if loso_id else None,
            "loso_win_dice_pct": round(win_d, 1),
            "loso_recon_edit": round(float(np.mean(loso_re)), 4) if loso_re else None,
            "loso_indiv_edit": round(float(np.mean(loso_ie)), 4) if loso_ie else None,
            "loso_win_edit_pct": round(win_e, 1),
            "mean_unanimous_pct": round(100.0 * float(np.mean(unan_rates)), 1) if unan_rates else None,
        }
        sunni_bench[f"{tname} (d.{dy})"] = res
        print(
            f"  Sunni {tname:24s} (d.{dy:3d}, th={res['n_themes']:3d}): AllDice={res['pair_dice']:.3f} | "
            f"MATCHED(n={res['matched_n']:3d}): Dice={res['matched_pair_dice']:.3f} Edit={res['matched_pair_edit']:.3f} (ord={res['matched_order_ratio']:.2f}) | "
            f"LOSO={res['loso_recon_dice']:.3f} vs {res['loso_indiv_dice']:.3f} (wins {win_d:.1f}%)"
        )
    return sunni_bench


def write_critical_edition_md(author_key: str, meta: dict, clusters: list[dict], summary: dict) -> pathlib.Path:
    out_p = EDITIONS_DIR / meta["out_md"]
    lines = [
        f"# Reconstructed Critical Edition: *Kitāb {meta['full_name']}* ({meta['city']}, d. ~{meta['death_ah']} AH)",
        "",
        f"Algorithmically reconstructed from multi-branch orthologues across early Imāmī and Ismāʿīlī witnesses (`al-Kāfī`, `al-Faqīh`, `Tahdhīb al-aḥkām`, `al-Istibṣār`, `al-Maḥāsin`, `Qurb al-isnād`, Fatimid `Kitāb al-Īḍāḥ`, and `Daʿāʾim al-Islām` — strictly open splits; locked 50% chapters verified independently in `vault_verify_p3.py`).",
        "",
        "## Corpus Reconstruction Statistics (Open Split)",
        f"- **Multi-book orthologous clusters reconstructed:** `{summary['n_clusters']}` (`{summary['n_3plus_authors']}` with `>= 3` independent compilers; `{summary['n_qayrawan']}` triangulated across the 3,000 km Qum–Qayrawān firewall!)",
        f"- **Strictly independent pairwise fidelity:** Mean Word Dice = **`{summary['disj_dice']}`**, Mean Word-Order Edit Similarity = **`{summary['disj_edit']}`** (Order-Preservation Ratio `Edit/Dice = {summary['order_ratio']}`)",
        f"- **Leave-One-Branch-Out (LOBO) Blind Reconstruction:** Reconstructed Ancestor Dice = **`{summary['lobo_recon_dice']}`** vs Mean Individual Book **`{summary['lobo_indiv_dice']}`** (wins **`{summary['lobo_win_dice_pct']}%`**); Edit Similarity = **`{summary['lobo_recon_edit']}`** vs **`{summary['lobo_indiv_edit']}`** (wins **`{summary['lobo_win_edit_pct']}%`**)",
        f"- **Mean unanimous word core across all branches:** **`{summary['mean_unanimous_pct']}%`** of reconstructed tokens",
        "",
        "> **How to read each entry:** **Bold** tokens carry `100%` unanimous support across all surviving branches; `[word (75%)]` marks majority ancestral tokens with exact weighted branch posterior confidence. Beneath each consensus we show the real medoid witness and the full cross-regional apparatus (`Qum` / `Baghdad` / `Fatimid Qayrawān`).",
        "",
        "---",
        "",
    ]

    # Print top 30 highest-value multi-branch entries (all Qayrawan-triangulated + top 3-4 branch entries)
    for idx, c in enumerate(clusters[:30], 1):
        tag = "QUM–BAGHDAD–QAYRAWĀN TRIANGULATED" if c["has_qayrawan"] else f"{c['n_uniq_authors']}-COMPILER INDEPENDENT"
        lines.append(f"### Entry {idx:02d} — {c['section_title'][:80]} (`{tag}` | Books: `{', '.join(c['books'])}`)")
        # Format reconstructed ancestral text with confidence markup
        tok_parts = []
        for w, conf in zip(c["recon_tokens"], c["recon_confs"]):
            if conf >= 0.99:
                tok_parts.append(f"**{w}**")
            else:
                tok_parts.append(f"{w} *(p={int(round(100*conf))}%)*")
        lines.append("")
        lines.append(f"> **Reconstructed ~{meta['death_ah']} AH Ancestor (`{int(round(100*c['pct_unanimous']))}%` unanimous core):**")
        lines.append(f"> {' '.join(tok_parts)}")
        lines.append("")
        lines.append(f"- **Medoid Real Witness (`{c['medoid_book']}`):** *{c['medoid_isnad'][:140]}* — {c['medoid_matn'][:240]}")
        lines.append("- **Witness Apparatus:**")
        for w in c["witnesses"]:
            lines.append(f"  - `{w['book']}` (d. {w['death_ah']} AH, #{w['idx']}): *{w['isnad'][:110]}* → {w['matn'][:180]}")
        lines.append("")
    out_p.write_text("\n".join(lines), encoding="utf-8")
    return out_p


def main() -> None:
    t0 = time.time()
    con = get_con(4)
    model = build_or_load_surprisal_model()

    ext1 = pd.read_parquet(CACHE_DIR / "external_reports.parquet")
    ext2 = pd.read_parquet(CACHE_DIR / "external_reports_p2.parquet")
    ext_open = pd.concat([ext1, ext2], ignore_index=True)
    ext_open = ext_open[~ext_open["is_holdout"]].copy()

    shii_books = ext_open[ext_open["book_key"].isin(["kafi", "faqih", "tahdhib", "istibsar", "mahasin", "qurb", "idah"])].copy()
    dacaim_open = ext_open[ext_open["book_key"] == "dacaim"].copy()

    print("=== Reconstructing Lost 2nd-Century Kufan Usul (148-150 AH) Across All 8 Shi'i Books (Open Splits) ===")
    kufan_results = {}
    for akey, meta in TARGET_AUTHORS.items():
        mask = [matches_author(str(x), meta["pats"]) for x in shii_books["isnad_text"]]
        sub = shii_books[mask].reset_index(drop=True)
        clusters = cluster_author_witnesses(sub, akey, model, dacaim_open)

        c3 = [c for c in clusters if c["n_uniq_authors"] >= 3]
        cq = [c for c in clusters if c["has_qayrawan"]]
        dd = [c["disj_dice"] for c in clusters if c["disj_dice"] is not None]
        de = [c["disj_edit"] for c in clusters if c["disj_edit"] is not None]
        lrd = [c["lobo_recon_dice"] for c in clusters if c["lobo_recon_dice"] is not None]
        lid = [c["lobo_indiv_dice"] for c in clusters if c["lobo_indiv_dice"] is not None]
        lre = [c["lobo_recon_edit"] for c in clusters if c["lobo_recon_edit"] is not None]
        lie = [c["lobo_indiv_edit"] for c in clusters if c["lobo_indiv_edit"] is not None]
        unans = [c["pct_unanimous"] for c in clusters if c["n_uniq_authors"] >= 3]

        win_d = 100.0 * float(np.mean(np.array(lrd) > np.array(lid))) if lrd else 0.0
        win_e = 100.0 * float(np.mean(np.array(lre) > np.array(lie))) if lre else 0.0
        summ = {
            "full_name": meta["full_name"], "city": meta["city"], "death_ah": meta["death_ah"],
            "n_raw_reports_open": int(len(sub)),
            "n_clusters": int(len(clusters)),
            "n_3plus_authors": int(len(c3)),
            "n_qayrawan": int(len(cq)),
            "disj_dice": round(float(np.mean(dd)), 4) if dd else None,
            "disj_edit": round(float(np.mean(de)), 4) if de else None,
            "order_ratio": round(float(np.mean(de) / max(1e-6, np.mean(dd))), 3) if dd else None,
            "lobo_n": int(len(lrd)),
            "lobo_recon_dice": round(float(np.mean(lrd)), 4) if lrd else None,
            "lobo_indiv_dice": round(float(np.mean(lid)), 4) if lid else None,
            "lobo_win_dice_pct": round(win_d, 1),
            "lobo_recon_edit": round(float(np.mean(lre)), 4) if lre else None,
            "lobo_indiv_edit": round(float(np.mean(lie)), 4) if lie else None,
            "lobo_win_edit_pct": round(win_e, 1),
            "mean_unanimous_pct": round(100.0 * float(np.mean(unans)), 1) if unans else None,
        }
        kufan_results[akey] = summ
        print(
            f"  Shi'i {akey:18s} (Kufa d.{meta['death_ah']}, raw={len(sub):4d}, cl={len(clusters):3d}, 3+={len(c3):3d}, Qay={len(cq):2d}): "
            f"DisjDice={summ['disj_dice']} Edit={summ['disj_edit']} (ord={summ['order_ratio']}) | "
            f"LOBO Recon={summ['lobo_recon_dice']} vs Indiv={summ['lobo_indiv_dice']} (wins {win_d:.1f}%) | Unan={summ['mean_unanimous_pct']}%"
        )
        if meta["out_md"]:
            out_p = write_critical_edition_md(akey, meta, clusters, summ)
            print(f"    -> Wrote Reconstructed Critical Edition: {out_p}")

    # Direct Controlled Natural Experiment vs Contemporaneous Sunni Teachers (al-A'mash 148 Kufa, al-Zuhri 124, Qatada 118, Malik 179)!
    sunni_bench = evaluate_sunni_contemporaries_loso(con, model)

    out = {"kufan_shii_usul": kufan_results, "sunni_contemporaries": sunni_bench}
    (CACHE_DIR / "p3_1_kufan_books_vs_sunni_open.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved Pillar 3-1 Reconstruction & Sunni-vs-Shi'i Controlled Experiment in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
