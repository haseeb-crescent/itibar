"""Probe 0: Kumail Rajani (2021) Calibration Benchmark (al-Qadi al-Nucman's al-Idah <-> al-Kulayni's al-Kafi).

Prompt requirement:
  "Start with a case where the answer is known. Rajani found 23 reports word for word in both
   al-Kafi and al-Nucman's al-Idah, from one man who died around 148 [Ubayd Allah b. Ali al-Halabi].
   If your method can't find those, it isn't ready."

Strict Holdout Discipline:
  - Tests our chain-blind, Quran-masked, non-mandatory surprisal matcher (surprisal.py) on:
      (1) al-Idah (Qayrawan, Isma'ili, d. 363) vs OPEN HALF of al-Kafi (Qum, Imami, d. 329)
      (2) Also measures the exact false-positive null on unmatched pairs inside Kitab al-Salat!
  - Checks BOTH:
      (a) Does our chain-blind detector automatically surface al-Halabi reports matching near-verbatim
          between Qayrawan and Qum WITHOUT ever reading a single narrator name?
      (b) What OTHER early 2nd-century Kufan/Qummi sources besides al-Halabi (e.g., Hammad b. Isa <- Hariz <- Zurara,
          Muhammad b. Muslim, Zayd al-Shahham, Jamil b. Darraj) cross the Qum-Qayrawan wall?!
"""
from __future__ import annotations

import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from hunt.firewall.lib.surprisal import (
    MANDATORY_STOP,
    bg_surprisal,
    build_or_load_surprisal_model,
    score_pair,
    word_surprisal,
)
from hunt.firewall.lib.vault import CACHE_DIR


def build_inverted_index(df: pd.DataFrame, model: dict, max_postings: int = 500) -> tuple[dict, dict]:
    """Build fast inverted index on rare non-Quranic bigrams AND high-surprisal words."""
    bg_idx: dict[tuple[str, str], list[int]] = defaultdict(list)
    w_idx: dict[str, list[int]] = defaultdict(list)

    for row_i, toks in enumerate(df["non_quran_tokens"]):
        seen_bg = set()
        for i in range(len(toks) - 1):
            bg = (toks[i], toks[i + 1])
            if bg not in seen_bg and bg_surprisal(bg[0], bg[1], model) >= 7.5:
                seen_bg.add(bg)
                bg_idx[bg].append(row_i)
        seen_w = set()
        for w in toks:
            if w not in seen_w and word_surprisal(w, model) >= 8.5:
                seen_w.add(w)
                w_idx[w].append(row_i)

    # Prune overly common postings inside the target book itself
    bg_idx = {k: v for k, v in bg_idx.items() if len(v) <= max_postings}
    w_idx = {k: v for k, v in w_idx.items() if len(v) <= max_postings}
    return bg_idx, w_idx


def retrieve_best_matches(
    src_df: pd.DataFrame,
    tgt_df: pd.DataFrame,
    model: dict,
    min_rare_bg_bits: float = 20.0,
    min_nonmand_bits: float = 25.0,
) -> pd.DataFrame:
    """For every report in src_df, find its highest-information match in tgt_df (chain-blind!)."""
    bg_idx, w_idx = build_inverted_index(tgt_df, model)
    tgt_toks = list(tgt_df["non_quran_tokens"])

    rows = []
    for s_i, srow in enumerate(src_df.itertuples(index=False)):
        toks = list(srow.non_quran_tokens)
        if len(toks) < 5:
            continue
        cands = Counter()
        for i in range(len(toks) - 1):
            bg = (toks[i], toks[i + 1])
            lst = bg_idx.get(bg)
            if lst:
                for t_i in lst:
                    cands[t_i] += 3
        for w in set(toks):
            lst = w_idx.get(w)
            if lst:
                for t_i in lst:
                    cands[t_i] += 1

        if not cands:
            continue

        # Score top 40 candidates by exact ordered alignment & surprisal
        best_sc = None
        best_ti = -1
        for t_i, _ in cands.most_common(40):
            sc = score_pair(toks, tgt_toks[t_i], model)
            # Composite evidence score: rare bigram bits + nonmand bits + tract bonus
            comp = sc["rare_bg_bits"] + 0.5 * sc["nonmand_bits"] + 4.0 * sc["max_tract"]
            if best_sc is None or comp > best_sc["_comp"]:
                sc["_comp"] = comp
                best_sc = sc
                best_ti = t_i

        if best_sc is None:
            continue
        if best_sc["rare_bg_bits"] >= min_rare_bg_bits or (
            best_sc["nonmand_bits"] >= min_nonmand_bits and best_sc["max_tract"] >= 4
        ):
            trow = tgt_df.iloc[best_ti]
            rows.append({
                "src_idx": int(srow.report_idx),
                "src_sec": str(srow.section_title),
                "src_isnad": str(srow.isnad_text),
                "src_matn": str(srow.matn_text),
                "src_raw": str(srow.raw_text),
                "src_n": len(toks),
                "tgt_idx": int(trow["report_idx"]),
                "tgt_sec": str(trow["section_title"]),
                "tgt_isnad": str(trow["isnad_text"]),
                "tgt_matn": str(trow["matn_text"]),
                "tgt_raw": str(trow["raw_text"]),
                "tgt_n": len(tgt_toks[best_ti]),
                **{k: v for k, v in best_sc.items() if k != "_comp"},
            })
    return pd.DataFrame(rows)


def main() -> None:
    t0 = time.time()
    model = build_or_load_surprisal_model()
    ext = pd.read_parquet(CACHE_DIR / "external_reports.parquet")

    idah = ext[ext["book_key"] == "idah"].reset_index(drop=True)
    # STRICTLY OPEN HALF of al-Kafi! (We do NOT touch Kafi's locked 50% holdout!)
    kafi_open = ext[(ext["book_key"] == "kafi") & (~ext["is_holdout"])].reset_index(drop=True)
    print(f"\nLoaded Idah={len(idah):,} reports, al-Kafi OPEN HALF={len(kafi_open):,} reports (locked holdout untouched!)")

    # 1. Null calibration: random same-topic pairs inside Kafi OPEN Kitab al-Salat
    salat_open = kafi_open[kafi_open["section_title"].str.contains("الصلاة|صلاة|الأذان|الوضوء|الركوع|السجود", na=False)]
    rng = np.random.default_rng(42)
    null_scores = []
    if len(salat_open) >= 200:
        toks_list = list(salat_open["non_quran_tokens"])
        secs_list = list(salat_open["section_id"])
        for _ in range(5000):
            i = int(rng.integers(0, len(toks_list)))
            j = int(rng.integers(0, len(toks_list)))
            if secs_list[i] == secs_list[j]:
                continue  # different chapters within Kitab al-Salat
            null_scores.append(score_pair(toks_list[i], toks_list[j], model))
    null_df = pd.DataFrame(null_scores)
    print("\n=== NULL CALIBRATION (5,000 random cross-chapter pairs inside Kitab al-Salat) ===")
    for col in ["rare_bg_bits", "nonmand_bits", "max_tract", "exact_tract", "dice", "sdice", "scont"]:
        q99 = null_df[col].quantile(0.99)
        q999 = null_df[col].quantile(0.999)
        mx = null_df[col].max()
        print(f"  {col:14s}: mean={null_df[col].mean():6.2f}  p99={q99:6.2f}  p99.9={q999:6.2f}  max={mx:6.2f}")

    # Strict zero-FP threshold derived from null:
    # rare_bg_bits >= 30 AND max_tract >= 4 AND (scont >= 0.45 OR sdice >= 0.40)
    fp_rate = (
        (null_df["rare_bg_bits"] >= 30.0)
        & (null_df["max_tract"] >= 4)
        & ((null_df["scont"] >= 0.45) | (null_df["sdice"] >= 0.40))
    ).mean()
    print(f"  -> Strict threshold FP rate on same-Kitab-al-Salat null: {fp_rate:.5f} ({int(fp_rate*len(null_df))}/{len(null_df)})")

    # 2. Run chain-blind matcher: Idah -> al-Kafi OPEN HALF
    print("\nRunning chain-blind surprisal matcher: Kitab al-Idah -> al-Kafi (OPEN HALF ONLY)...")
    matches = retrieve_best_matches(idah, kafi_open, model, min_rare_bg_bits=18.0, min_nonmand_bits=22.0)

    strong = matches[
        (matches["rare_bg_bits"] >= 30.0)
        & (matches["max_tract"] >= 4)
        & ((matches["scont"] >= 0.45) | (matches["sdice"] >= 0.40))
    ].sort_values("rare_bg_bits", ascending=False)

    print(f"\n=== IDAH -> AL-KAFI (OPEN HALF, 50% OF KAFI) RESULTS ===")
    print(f"Total Idah reports: {len(idah):,}")
    print(f"Strict non-mandatory matches found on 50% Open Kafi: {len(strong):,} (implied full-Kafi ~{2*len(strong):,})")
    print(f"Near-verbatim (scont >= 0.65 & max_tract >= 6): {((strong['scont']>=0.65) & (strong['max_tract']>=6)).sum()}")

    # Check which transmitters appear on BOTH sides (chain-blind discovery of al-Halabi + others!)
    halabi_re = re.compile(r"الحلبي|عبيد\s*الله\s*بن\s*علي")
    hammad_re = re.compile(r"حماد\s*بن\s*عيسى|حريز|زرارة")
    muslim_re = re.compile(r"محمد\s*بن\s*مسلم")
    jamil_re = re.compile(r"جميل\s*بن\s*دراج")
    shihab_re = re.compile(r"زيد\s*الشحام")

    def tag_source(row) -> str:
        s = row["src_raw"]
        t = row["tgt_raw"]
        tags = []
        if halabi_re.search(s) or halabi_re.search(t):
            both = bool(halabi_re.search(s) and halabi_re.search(t))
            tags.append("AL-HALABI(BOTH)" if both else ("AL-HALABI(IDAH)" if halabi_re.search(s) else "AL-HALABI(KAFI)"))
        if hammad_re.search(s) or hammad_re.search(t):
            tags.append("HAMMAD/HARIZ/ZURARA")
        if muslim_re.search(s) or muslim_re.search(t):
            tags.append("MUH_B_MUSLIM")
        if jamil_re.search(s) or jamil_re.search(t):
            tags.append("JAMIL")
        if shihab_re.search(s) or shihab_re.search(t):
            tags.append("ZAYD_SHAHHAM")
        return ",".join(tags) if tags else "OTHER"

    strong = strong.copy()
    strong["source_tag"] = [tag_source(r) for _, r in strong.iterrows()]
    print("\nBreakdown of chain-blind Qum <-> Qayrawan hits by attributed 2nd-c. transmitter:")
    print(strong["source_tag"].value_counts().to_string())

    # Specifically inspect al-Halabi hits!
    halabi_hits = strong[strong["source_tag"].str.contains("AL-HALABI")]
    halabi_both = strong[strong["source_tag"].str.contains(r"AL-HALABI\(BOTH\)")]
    print(f"\n>>> RAJANI CALIBRATION CHECK (on 50% OPEN Kafi alone):")
    print(f"    al-Halabi matches found (either side named): {len(halabi_hits)} (implied full Kafi: ~{2*len(halabi_hits)})")
    print(f"    al-Halabi explicitly named on BOTH sides:    {len(halabi_both)} (implied full Kafi: ~{2*len(halabi_both)})")
    print(f"    Median rare_bg_bits={halabi_hits['rare_bg_bits'].median():.1f}, median exact_tract={halabi_hits['exact_tract'].median():.1f}, median scont={halabi_hits['scont'].median():.3f}")

    print("\nTop 15 chain-blind Idah <-> Open-Kafi matches (with Arabic side-by-side):")
    for i, r in strong.head(15).iterrows():
        print(f"  [{r['source_tag']}] bits={r['rare_bg_bits']:.1f} tract={r['max_tract']}(ex={r['exact_tract']}) sdice={r['sdice']:.2f} scont={r['scont']:.2f}")
        print(f"    IDAH #{r['src_idx']}: {r['src_raw'][:160]}")
        print(f"    KAFI #{r['tgt_idx']}: {r['tgt_raw'][:160]}")

    # Also test Idah against al-Kafi's Kitab al-Salat open chapters count to see exact coverage
    strong.to_parquet(CACHE_DIR / "probe0_idah_kafi_open.parquet", index=False)
    print(f"\nCompleted Probe 0 in {time.time()-t0:.1f}s.")


if __name__ == "__main__":
    main()
