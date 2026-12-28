# Firewall Map — Lab Notebook

Chronological log of every idea, experiment, calibration test, flop, kill-test, and holdout/vault opening.

## Vault & External Holdout Rules (Pre-Committed Before Reading External Texts)
1. **`itibar` Vault (20% locked):** Themes with `zlib.crc32(str(group_id).encode()) % 5 == 0` (4,078 themes; 109,459 chains) remain strictly shut until a pre-committed claim and falsification criterion are logged in `hunt/firewall/VAULT_LOG.md` and run once.
2. **External Books Holdout (50% locked):** Every downloaded external book (except *Kitāb al-Īḍāḥ*'s tiny surviving *Ṣalāt* fragment, used strictly as the positive-control calibration benchmark for Rajani 2021) is split deterministically into an **Open Half** and a **Locked Half** by **structural section / chapter (`bāb` or `kitāb-bāb` header)**:
   - Rule: `zlib.crc32(f"{book_key}::{section_id}".encode("utf-8")) % 2 == 0` → **LOCKED HOLDOUT**; `== 1` → **OPEN EXPLORATION**.
   - Splitting by section/chapter (rather than individual report index) prevents adjacent variants of the same hadith inside a single legal chapter from leaking across the train/test boundary.
   - All exploratory probes operate strictly on the Open Half (`section_hash % 2 == 1`) AND open `itibar` themes (`group_hash % 5 != 0`). The Locked Half is opened **once** at the end after pre-committing claims and falsification rules.

## Setup Log
- Worktree created at `/Users/hasee/.gemini/antigravity/worktrees/itibar/firewall-map` on branch `firewall-map` off `open-hunt` (`93fb375`).
- Read `hunt/PROMPT.md`, `hunt/FINDS.md`, `hunt/NOTEBOOK.md`, `hunt/NEXT.md`, `hunt/lib/vault.py`, `hunt/lib/data.py`, and key probes from `open-hunt`.
- Verified Python 3.12 venv (`/Users/hasee/dev/itibar/.venv/bin/python`) with `duckdb`, `pyarrow`, `numpy`, `pandas`, `scipy`, `sklearn`, `matplotlib`, `networkx`.
- All downloaded external texts go in `hunt/local/external/` (git-ignored), with full provenance and licence recorded in `hunt/firewall/SOURCES.md`.

## Probe 0: Rajani (2021) Calibration Benchmark (`probe_0_rajani_calibration.py`)
- Built open-split theme-level surprisal model (`surprisal_model_open.pkl`: 15,992 open themes, 103,070 words, 138,797 df>=2 bigrams) + Tanzil Quran n-gram mask (78,233 tokens, 71,223 4-grams, 48,806 3-grams).
- **Null calibration** on 4,803 random cross-chapter pairs inside *al-Kāfī*'s *Kitāb al-Ṣalāt*: threshold `rare_bg_bits >= 30 & max_tract >= 4 & (scont >= 0.45 | sdice >= 0.40)` achieved **0 / 4,803 false positives (`FP = 0.00000`)**.
- **PASS — Rajani 2021 calibration** (*al-Īḍāḥ* [Qayrawān, 936 reports] → *al-Kāfī* 50% OPEN HALF ONLY [7,281 reports]):
  - Found **114** strict non-mandatory hits on 50% Open *al-Kāfī* (~228 implied full *al-Kāfī*), including **13** *al-Ḥalabī* matches on the 50% Open Half alone (~26 implied full *al-Kāfī*, matching Rajani's 23; median `rare_bg_bits = 60.3`, `exact_tract = 7.0`, `scont = 0.717`).
  - Also automatically surfaced 46 hits via *Ḥammād b. ʿĪsā ← Ḥarīz ← Zurāra* (`bits = 448.8, tract = 19`), 32 via *Muḥammad b. Muslim* (`bits = 228.7, tract = 22`), *ʿAmr b. Abī Naṣr* (`sdice = 1.00`), and *al-Sakūnī* (`IDAH #442 <-> KAFI #10042`).

## Probe 2: Settling Find 1 (*Musnad al-Rabīʿ* vs *Muwaṭṭaʾ*) & Part III (`probe_2_settle_find1.py`)
- **Abū ʿUbayda audit:** Confirmed `itibar` `rawis` mis-enters `rawi_id = 31544` as `مسلم بن أيمن` (562 chains in book 56) instead of **Muslim b. Abī Karīma** (d. ~145 AH).
- **Empirical H0 vs H1 with Whole-Theme Block Bootstrap 95% CIs (`n = 573` real ~85–100 AH split themes vs `n = 422` intra-*Muwaṭṭaʾ* themes vs `n = 265` *al-Rabīʿ* Core shared themes):**
  - Real 85–100 AH split cousins (avg): `Dice = 0.354 [0.340, 0.368]`, `P(>=0.80) = 1.0% [0.3, 1.9]`, `ExTract = 3.9 [3.7, 4.1]`.
  - Real 85–100 AH split cousins (max per theme — maximal charity to H0): `Dice = 0.448 [0.432, 0.465]`, `P(>=0.80) = 6.8% [4.7, 9.1]`, `ExTract = 4.7 [4.5, 5.0]`.
  - Intra-*Muwaṭṭaʾ* Yaḥyā ↔ Abū Muṣʿab: `Dice = 0.918 [0.903, 0.933]`, `P(>=0.80) = 89.6%`, `ExTract = 23.9`.
  - Intra-*Muwaṭṭaʾ* Yaḥyā ↔ al-Shaybānī: `Dice = 0.664 [0.636, 0.690]`, `P(>=0.80) = 33.8%`, `ExTract = 11.1`.
  - *Musnad al-Rabīʿ* Core ↔ *Muwaṭṭaʾ* Best (Yaḥyā/Abū Muṣʿab): **`Dice = 0.689 [0.661, 0.717]`**, **`P(>=0.80) = 35.8% [30.2, 41.9]`**, **`ExTract = 10.1 [9.4, 11.1]`** (closer to *Muwaṭṭaʾ* Yaḥyā/Abū Muṣʿab than to al-Shaybānī's `0.533 [0.497, 0.562]`).
- **Formal Empirical Likelihood Ratio (whole-theme bootstrapped, `n = 265` themes):** Pure H0 ($\alpha=0$) `LL = -786.33`, Pure H1 ($\alpha=1$) `LL = -852.25`, **Admixed H_mix (MLE $\alpha = 0.47$, 95% CI `[0.39, 0.55]`)** `LL = -627.06` → **$\log_{10}(\text{LR}) = +69.2$** (95% theme-boot CI **`[51.8, 90.6]`**, odds $> 10^{51}:1$ against pure pre-93 AH split!).
- **Directionality Smoking Guns:**
  - Outgroup-polarized ABBA–BABA (1,000 theme bootstraps, 189 themes): `ABBA = 1,626, BABA = 228`, **`D = +0.7540 [+0.6885, +0.8109], Z = +24.26`**.
  - Recension polarity (Medinan/Maghribī Yaḥyā+Abū Muṣʿab vs early Iraqi al-Shaybānī d. 189, 127 themes): `751 vs 206`, **`D = +0.5695 [+0.4204, +0.6953], Z = +8.23`**.
  - **Mālik's chainless *balāgh* smoking gun:** `no = 697` (`gid = 2953`, thirsty man & dog at well) matches Mālik's unattributed *balāgh* at `Dice = 0.816, ExTract = 18` vs best non-Mālik chain `0.238`.
- **Part III (`no > 750`, `n = 71` open):** No single hidden Sunni source book! Top wins are 1 each across 12 scattered Sunni books; chains carry genuine Ibāḍī authorities (`Aflaḥ b. ʿAbd al-Wahhāb`, `Abū Ghānim`, `Ḥammād b. Isḥāq`).
- **CAUGHT MODERN-EDITION FOOTNOTE TRAP:** `mudawwana_ghanim_kubra` (OpenITI Kraken OCR) contains 851 modern editor footnotes (`6.84%`) explicitly quoting *Musnad al-Rabīʿ* (`لفظ الحديث في مسند الربيع`) and *Sunan Abī Dāwūd*. Excluded from all clean analyses! All 11 other external books audited at `0.00%–0.11%` footnotes (clean Shamela *al-Mudawwana al-Ṣughrā* of Abū Ghānim d. 200 has `0.00%` footnotes and only `3` *al-Rabīʿ* / `1` *Muwaṭṭaʾ* hits!).

## Probes 1, 5a, 5b: Five-Community Cross-Sectarian Firewall Map (Open Halves & Open 80% Split)
- **External ↔ External (`ext_x_ext_matches_open.parquet`, 9,234 strict hits across Open Halves):**
  - **Imāmī ↔ Ismāʿīlī (`1,428` hits):** *Daʿāʾim* ↔ *al-Kāfī* (`215/228`), *Daʿāʾim* ↔ *al-Faqīh* (`156/84`), *al-Īḍāḥ* ↔ *al-Faqīh* (`167`), *al-Īḍāḥ* ↔ *al-Kāfī* (`114`). On the *al-Kāfī*/*al-Faqīh* side of *Daʿāʾim* hits: Zurāra/Ḥarīz/Ḥammād (`12.4%`), Muḥammad b. Muslim (`9.2%`), al-Ḥalabī (`7.0%`), AND al-Sakūnī (`7.0%`!).
  - **Zaydī (*Amālī Aḥmad b. ʿĪsā* d. 247) ↔ Imāmī (`627` hits) & ↔ Ismāʿīlī (`441` hits):** Shared three-way pre-split written documents like *Waṣiyyat ʿAlī / Fāṭima* (`bits = 854–1,526`, `exact_tract = 17–27` across Zaydī 247 AH, Imāmī 329/381 AH, and Ismāʿīlī 363 AH!).
- **External ↔ 425-book `itibar` (`2,012` clean strict hits across 12 footnote-free external books):**
  - Cross-wall hit rates: Zaydī *Amālī Aḥmad* **`17.45%`** (`488/2,796`), Ismāʿīlī *Daʿāʾim* **`10.43%`** (`261/2,503`), Ibāḍī *Ibn Baraka* **`10.39%`**, Zaydī *al-Aḥkām* **`8.91%`**, Imāmī *al-Faqīh* **`8.13%`**, *al-Maḥāsin* **`8.01%`**, *al-Kāfī* **`7.50%`** (`546/7,281`), Ibāḍī *Abū Ghānim Ṣughrā* **`7.55%`**, Imāmī theology *Baṣāʾir al-darajāt* drops to **`1.98%`** (`56/2,833`)!
  - **MAJOR DISCOVERY — Unsupervised Super-Spreader Epidemiology in *al-Kāfī* & *al-Maḥāsin*:** Completely chain-blind matching independently surfaces the exact historically documented Sunni-to-Shīʿī border-crossers at `#1–#8` in *al-Kāfī*: **Jaʿfar b. Muḥammad al-Ashʿarī** (`33.3%`, `4.4×`, `Z=+6.4`), **ʿAbd Allāh b. Maymūn al-Qaddāḥ** (`25.0%`, `3.3×`, `Z=+4.4`), **Ghiyāth b. Ibrāhīm** (`27.6%`, `3.7×`, `Z=+4.1`), **al-Sakūnī** (`14.4%`, `1.9×`, `Z=+3.8`), and **al-Nawfalī** (`14.4%`, `Z=+3.8`) — replicating independently in 274 AH *al-Maḥāsin* (`Ibn al-Qaddāḥ 28.6% Z=+4.0`, `al-Nawfalī 23.7% Z=+3.6`, `al-Sakūnī 21.9% Z=+2.9`)! Meanwhile, core Imāmī Kufan insiders (`Ṣafwān 2.2%`, `ʿAlī b. Asbāṭ 2.3%`, `Isḥāq b. ʿAmmār 3.5%`, `Ḥarīz 4.4%`, `Abū Baṣīr 4.9%`) are strongly sealed off from Sunnis while dominating Qum ↔ Qayrawān!
  - **MAJOR DISCOVERY — Chain-Blind Sunni-Side Narrator Enrichment:** On Sunni chains matching Imāmī books (`n=323` high-conf sanads), the TOP 5 enriched narrators out of 49,844 people are literally **Mūsā al-Kāẓim (`39.4×`)**, **al-Ḥusayn (`15.8×`)**, **Jaʿfar al-Ṣādiq (`14.8×`)**, **ʿAlī Zayn al-ʿĀbidīn (`11.6×`)**, and **Muḥammad al-Bāqir (`10.8×`)**, followed by **al-Quḍāʿī (`6.5×`, Fatimid Cairo Shāfiʿī judge!)** and **Ibn Abī al-Dunyā (`6.4×`)**! Needs strict book-55/56 removal & directionality test (pre-split vs Shīʿī → late Sunni!).
  - **MAJOR DISCOVERY — Opposite Island-Biogeography Gradients in *al-Kāfī*:** Sunni ↔ *al-Kāfī* peaks in *Imān & Adab / Ethics* (`14.82%`) and drops in *Family/Penal Law* (`5.75%`) & *Imamate Theology* (`4.25%`); Ismāʿīlī *Daʿāʾim* ↔ *al-Kāfī* does the exact inverse (peaks in *Family/Penal Law* `4.42%` & *Ritual* `3.15%`, drops in *Imān/Adab* `1.60%` & *Theology* `1.46%`).

## Probes 3, 4, 4b, 4c: 425×425 Conduit Matrix & Neptune Lost-Book Discovery
- **Probe 3 (`conduit_425_pairs_open.parquet`, 296 primary books, strictly chain-disjoint below Companion, family-aware exclusivity):**
  - `#1` and `#2` across all 425 books remain *Muwaṭṭaʾ Abū Muṣʿab* ↔ *Musnad al-Rabīʿ* (`excl=52, exp=0.9, Z=+54.2`) and *Muwaṭṭaʾ Yaḥyā* ↔ *Musnad al-Rabīʿ* (`excl=50, Z=+52.3`).
  - Once digests, same-author books, and *Musnad al-Rabīʿ* are removed, NO other primary pair in the Sunni corpus comes close (`#1` remaining by count is *Ṣaḥīḥ Ibn Ḥibbān* ↔ *Musnad al-Shāmiyyīn* at `excl=9, Z=+5.7`, driven partly by *Ṣaḥīfat Hammām* / Abū Hurayra traditions).
- **Probes 4 & 4b (NMF on chain-disjoint rare bigrams & within-theme minority alleles):**
  - Unsupervised NMF automatically rediscovered *Muwaṭṭaʾ* ↔ *Musnad al-Rabīʿ* (factor carrying `ان يفوتني` from no. 10!), plus known book pairs (*Tafsīr Ibn Abī Zamanīn* ↔ *Tafsīr Yaḥyā b. Sallām* `Z=244, lift=57×`; *Amwāl Abū ʿUbayd* ↔ *Amwāl Ibn Zanjawayh* `Z=320, lift=45×`).
  - **FLOP / KILLED:** Global book-space NMF failed the mandatory Delta-AUC hiding-book validation (`Delta-AUC = +0.047` Mālik, `+0.010` ʿAbd al-Razzāq, `-0.016` Ibn Abī Shayba, `-0.002` al-Ṭayālisī) because canonical hub books dominate global NMF.
- **Probe 4c (Chain-Disjoint Verbatim Clique Neptune Detector — PASSED HIDING VALIDATION!):**
  - **Hiding-book validation PASSES on all 4 surviving early books:** Mālik `AUC 0.634 → 0.832 (dAUC +0.199, P(clq>=3) 53.4% vs 1.5%, 35× lift)`, Ibn Abī Shayba `0.571 → 0.745 (+0.174, 9× lift)`, ʿAbd al-Razzāq `0.570 → 0.692 (+0.122, 5× lift)`, al-Ṭayālisī `0.549 → 0.650 (+0.101, 7× lift)`.
  - **Real Corpus Result (Important Negative Find):** Only `67 / 7,554` (`0.89%`) open themes (`len>=12`) have a chain-disjoint verbatim clique `>=3` primary books (`11` involve *Musnad al-Rabīʿ*; the `56` Sunni cliques are short rhymed aphorisms / liturgical prayers memorized verbatim, NOT a hidden uncredited 2nd-century *muṣannaf*!).
