# Vault & External Holdout Opening Log (Pre-Registered)

## Lock Rules (Committed Before Any Holdout/Vault Access)
1. **`itibar` 20% Vault:** `zlib.crc32(str(group_id).encode("utf-8")) % 5 == 0` (`4,078` themes, `109,459` chains). Strictly locked during Probes 0–8.
2. **External Books 50% Chapter-Level Holdout:** `zlib.crc32(f"{book_key}::{section_id}".encode("utf-8")) % 2 == 0` (`19,269` clean locked reports across 11 footnote-free external books; Kraken OCR `mudawwana_ghanim_kubra` excluded due to modern editor footnotes). Strictly locked during Probes 0–8.

---

## Pre-Registered Opening #1 (Committed Prior to Execution)

### Claim 1 — Find 1 Settled: Formal Odds & Directionality of *Musnad al-Rabīʿ* Core vs *Muwaṭṭaʾ* (Locked 20% `itibar` Vault)
- **Claim:** On the locked 20% `itibar` vault, *Musnad al-Rabīʿ* Core (`no_inbook <= 750`) matches Medinan/Maghribī *Muwaṭṭaʾ* (Yaḥyā book 8 + Abū Muṣʿab book 26) far more closely than empirical ~85–100 AH split cousins (`H0_max`), shows strong positive outgroup-polarized derived-word ABBA–BABA $D$ (opposite to negative Basran/Kufan controls), and favors Medinan/Maghribī recensions over Iraqi *al-Shaybānī* (book 25).
- **Falsification Criterion:** FAILS if on the locked 20% vault: (a) `mean_Dice(al-Rabīʿ Core, Muwaṭṭaʾ Best)` fails to beat `H0_max(85–100 AH split)` by `>= +0.10` OR admixed `log10(LR)` vs H0 is `< +5.0`, OR (b) outgroup ABBA–BABA `D <= +0.25` (or fails to exceed Basran *al-Ṭayālisī* control by `>= +0.50`), OR (c) recension polarity (Yaḥyā+Abū Muṣʿab vs al-Shaybānī) `D <= +0.15`.

### Claim 2 — Two-Wall Double Dissociation, Opposite Permeability Gradients, and *Daʿāʾim* Three-Way DNA + Synteny (Locked 50% External Holdouts)
- **Sub-claim 2A (Super-Spreader Epidemiology on Locked 50% *al-Kāfī*):** On the strictly unseen 50% locked chapters of *al-Kāfī* (`7,440` reports), border-crossing transmitters (*al-Sakūnī / al-Nawfalī / Ibn al-Qaddāḥ / Ghiyāth b. Ibrāhīm / Jaʿfar b. Muḥammad al-Ashʿarī*) carry `>= 1.5x` the Sunni-matching rate of Core Kufan Imāmīs (*Zurāra / Ḥarīz / al-Ḥalabī / Muḥammad b. Muslim / Abū Baṣīr / Ṣafwān / ʿAlī b. Asbāṭ / Isḥāq b. ʿAmmār*) — AND remain higher inside strictly Prophetic-attributed reports — while Core Kufan Imāmīs match locked 50% Ismāʿīlī *Daʿāʾim* at `>= 1.5x` the rate of `Other_Imami`.
  - **Falsification Criterion:** FAILS if raw ratio `< 1.5x`, OR Prophetic-only Border-Crosser rate `<=` Prophetic-only Core Kufan rate, OR Core Kufan vs `Other_Imami` Ismāʿīlī ratio `< 1.5x`.
- **Sub-claim 2B (Opposite Island-Biogeography Gradients on Locked 50% *al-Kāfī* & *Daʿāʾim*, length-matched `12..60` words):** On strictly unseen 50% locked chapters:
  - Sunni ↔ *al-Kāfī* rate is strictly higher in `Usul: Iman, Du'a & Ethics` than in `Furu': Family, Wills & Penal Law` and `Usul: Theology & Imamate`;
  - Ismāʿīlī *Daʿāʾim* ↔ *al-Kāfī* rate shows the **exact inverse**: strictly higher in `Furu': Ritual + Family/Penal Law` than in `Usul: Iman, Du'a & Ethics` and `Usul: Theology & Imamate`.
  - **Falsification Criterion:** FAILS if either direction reverses on the locked 50% holdout.
- **Sub-claim 2C (*Daʿāʾim al-Islām* Three-Way DNA, Near-Zero Mālikī Pull & Book-Order Synteny on Locked 50% Holdouts):** On the strictly unseen 50% locked chapters of *Daʿāʾim* (`2,460` reports), *Daʿāʾim* matches Imāmī (`>= 5.0%`), Zaydī, and general Sunni stock while showing `< 2.0%` direct Mālikī (*Muwaṭṭaʾ*/*Mudawwana*) pull, AND preserves micro-sequence book-order synteny (`Z >= +3.0` above topic-block permutation null) against locked *al-Kāfī*.
  - **Falsification Criterion:** FAILS if Mālikī pull `>= 2.0%`, OR Imāmī match rate `< 5.0%`, OR *Daʿāʾim* ↔ *al-Kāfī* synteny `Z < +3.0`.

### Claim 3 — Pre-148 AH Ahl al-Bayt Textual Bridge & Post-148 Wall Closure (Locked 50% Imāmī Holdout & Double-Unseen Locked 20% `itibar` Vault)
- **Claim:** Evaluating strictly Sunni (ex-books 55 & 56), length-matched (`8..60` words), early (`<= 285 AH`) chains against the **strictly unseen 50% locked Imāmī holdout** (*al-Kāfī* + *al-Faqīh* + *al-Maḥāsin* locked chapters), chains passing through **Jaʿfar al-Ṣādiq (d. 148)** + **Muḥammad al-Bāqir (d. 118)** match Imāmī books at `>= 2.0x` the combined rate of same-era Medinan Sunni controls (**al-Zuhrī d. 124 [7272]**, **Hishām b. ʿUrwa d. 145 [8055]**, **Mālik d. 179 [6659]**) — AND also check the strictly double-unseen subset (locked 20% `itibar` vault × locked 50% Imāmī holdout)! Meanwhile, **Mūsā al-Kāẓim (d. 183)** remains near-absent in early Sunni books (`<= 285 AH`) and jumps in late Sunni books (`> 285 AH`).
- **Falsification Criterion:** FAILS if combined Early Sunni Jaʿfar+al-Bāqir hit rate on the locked 50% Imāmī holdout is `< 2.0x` the combined Medinan control rate.

### Claim 4 — 425×425 Digest-Filtered Conduit Map & Validated Neptune Lost-Book Null (Locked 20% `itibar` Vault)
- **Claim:** On the locked 20% `itibar` vault (`4,078` themes): (a) after removing digests and same-author pairs, *Muwaṭṭaʾ* ↔ *Musnad al-Rabīʿ* remains `#1` in exclusive chain-disjoint conduits (`Z >= +10.0`), while *Tafsīr Ibn Abī Zamanīn* ↔ *Tafsīr Yaḥyā b. Sallām* replicates `mean_Dice >= 0.75`; and (b) the hiding-validated Chain-Disjoint Verbatim Clique detector yields `< 3.0%` unexplained primary-book clique rate (`clique >= 3`, `len >= 12`), confirming no hidden uncredited 2nd-century *muṣannaf*.
- **Falsification Criterion:** FAILS if any non-*al-Rabīʿ* distinct-author primary pair beats *Muwaṭṭaʾ* ↔ *Musnad al-Rabīʿ*, OR if *Tafsīr Ibn Abī Zamanīn* ↔ *Yaḥyā b. Sallām* drops below `0.75`, OR if unexplained primary-book clique rate exceeds `3.0%`.

---

## Execution Results (Single Run — Executed After Pre-Registration Commit `bee6ac6`)

Command: `HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1 python hunt/firewall/vault_verify.py` (elapsed `77.6s`; saved to `hunt/local/firewall_cache/vault_results.json`).

| Claim | Locked Split Tested | Pre-Registered Outcome | Key Locked Out-of-Sample Numbers |
|---|---|---|---|
| **Claim 1** (*Musnad al-Rabīʿ* Core vs *Muwaṭṭaʾ*) | Locked 20% `itibar` Vault (`4,078` themes) | **SURVIVED** | `al-Rabīʿ Core <-> Muwaṭṭaʾ` (`n=71`): `Dice=0.680 [0.625, 0.732]`, `P>=0.80=42.3%`, `ExTract=9.7` vs `H0_max` (`n=120`): `0.374 [0.336, 0.411]`, `ExTract=4.0`; `al-Shaybānī` (`n=46`): `0.508`; `alpha=0.67`, `log10(LR)=+30.8`; ABBA–BABA `al-Rabīʿ D=+0.7370 [+0.567, +0.869] (Z=+9.55)` vs Basran *al-Ṭayālisī* `D=-0.7468 (Z=-8.70)`; Recension `D=+0.6934 (Z=+9.40)`. |
| **Claim 2A** (*al-Kāfī* Super-Spreaders & Double Dissociation) | Locked 50% *al-Kāfī* (`7,440` reports) & Locked 50% *Daʿāʾim* (`2,460`) | **PARTIAL / FALSIFIED (3rd sub-clause)** | **Border-Crosser Sunni surge SURVIVED:** `Border (n=311)` = **`22.83% [18.41, 27.83]`** vs `Core Kufan (n=2,004)` = **`9.43% [8.09, 10.85]`** (`2.42x`); Prophetic-only: **`31.52%` vs `19.93%`**. **Sub-clause 3 missed `1.50x` cutoff:** on locked *Daʿāʾim* alone, `Core Kufan = 3.74% [2.85, 4.71]` vs `Other Imami = 2.73% [2.21, 3.24]` (`1.37x` — positive, below `1.50x`; `Border` also crossed into *Daʿāʾim* at `10.29%`!). Logged honestly; strict "double dissociation" softened to asymmetric border-crosser enrichment. |
| **Claim 2B** (Opposite Permeability Gradients in *al-Kāfī*) | Locked 50% *al-Kāfī* (length `12..60`) & Locked 50% *Daʿāʾim* | **SURVIVED** | **Sunni ↔ Locked *al-Kāfī*:** `Iman/Ethics (n=717) = 24.13% [20.45, 27.86]` > `Ritual (n=1,004) = 12.95%` > `Family/Penal Law (n=1,271) = 8.34% [6.73, 10.19]` > `Theology/Imamate (n=458) = 5.24% [2.95, 7.91]`. **Ismāʿīlī *Daʿāʾim* ↔ Locked *al-Kāfī* (exact inverse):** `Law/Late Furu' = 3.86%–4.38%` > `Iman/Ethics = 1.81% [0.58, 3.47]` & `Theology = 2.18%`. |
| **Claim 2C** (*Daʿāʾim* Three-Way DNA, Zero Mālikī & Synteny) | Locked 50% *Daʿāʾim* (`2,460`) × Locked *al-Kāfī*/*al-Faqīh*/*Amālī* | **SURVIVED** | `Imami = 288 (11.71%)`, `Sunni = 382 (15.53%)`, `Zaydi = 75 (3.05%)`, `Maliki = 6 (0.24%)`. Locked *Daʿāʾim* ↔ Locked *al-Kāfī* Synteny (`n=217, adj=94`): **`47.9%` vs topic-block null `7.2%` (`Z = +16.4`)**. |
| **Claim 3** (Pre-148 AH Ahl al-Bayt Bridge & Post-148 Wall Closure) | Locked 50% Imāmī Holdout & Double-Unseen 20% Vault × 50% Imāmī | **SURVIVED** | Early Sunni (`<=285 AH`, ex-55/56, len `8..60`): **Jaʿfar al-Ṣādiq `17/140 (12.14%)`**, **al-Bāqir `23/220 (10.45%)`**, Combined `21/230 (9.13%)` vs Medinan Controls (`al-Zuhrī 2.90%`, `Hishām 2.36%`, `Mālik 2.89%` → `2.80%`) = **`3.26x` lift**! Double-unseen Vault × Imāmī: `4/50 (8.00%)` vs `9/364 (2.47%)` (`3.24x`). **Mūsā al-Kāẓim:** Early `0/2` → Late `15/97 (15.46%)`. |
| **Claim 4** (425×425 Conduits & Neptune Clique Null) | Locked 20% `itibar` Vault (`4,078` themes) | **SURVIVED** | `#1` *Muwaṭṭaʾ Abū Muṣʿab* ↔ *Musnad al-Rabīʿ* (`excl=19, Z=+38.2`), `#2` *Yaḥyā* ↔ *al-Rabīʿ* (`excl=16, Z=+31.1`); *Tafsīr Ibn Abī Zamanīn* ↔ *Yaḥyā b. Sallām* (`n=5`): `mean_Dice = 0.893`; Neptune clique `>= 3` rate = `22/1,925 (1.14%)`. |

---

## Pre-Registered Opening #2 — Phase 2 Deep Expansion (Committed Prior to Execution)

**Brand-New 100% Unseen Locked Holdouts Added for Phase 2:**
Six newly acquired / cleaned OpenITI texts (`tahdhib` `5,768` locked, `istibsar` `2,733` locked, `sharh_akhbar` `2,117` locked, `khisal` `672` locked, `amali_saduq` `623` locked, `mudawwana_kubra_clean` `3,115` locked = **`15,028` genuinely unseen locked reports**) using the identical deterministic 50% chapter-level holdout hash `crc32(f"{book_key}::{section_id}") % 2 == 0`. All model parameters (CTMC `lambda(t)`, surprisal tables, Contrastive Paraphrase MLP weights) are frozen strictly from the open splits. (Note: `itibar` 20% vault evaluations in Claims 5, 6, 8A are transparently labeled as Phase 2 re-uses of the `itibar` vault split; Claims 7, 8B, 9A, 9B test on genuinely unseen Phase 2 locked external chapters.)

*(Honest note: Pillar 4's cross-sectarian syntactic isotope model is NOT pre-registered because our own OpenITI Ibāḍī null control `mudawwana_kubra_clean` scored `0.628` / `AUC = 0.756`, exposing genre [casuistic legal Q&A vs. historical narrative] rather than sectarian dialect as the true driver — logged transparently in `FINDS.md` & `NOTEBOOK.md`.)*

### Claim 5 — Bayesian Felsenstein CTMC Radiocarbon Clock & Exact Two-Pass HGT (`Hadith-ClonalFrame`)
- **Claim:** (5A) Our open-calibrated piecewise CTMC cooling hazard `lambda(t)` predicts true LCA death years on `itibar` vault pairs purely from binary stem alleles at Spearman $\rho \ge +0.40$ with strictly monotonic era means (`[50-100) < [100-140) < [140-180) < [180-220)`). (5B) Exact two-pass Felsenstein tree belief-propagation HGT on *Musnad al-Rabīʿ* Core (`no <= 750`) vs *Muwaṭṭaʾ* beats vertical descent with total Bayes Factor $\sum \Delta \log L \ge +200$ (`>= 45%` themes at $\Delta \log L \ge 2.0$, median radiocarbon split year $\hat{t}_{\text{pair}} \ge 150$ AH), while Basran *al-Ṭayālisī* stays `<= 15%` and planted `k=2` oral-eroded smugglers achieve `AUC >= 0.90`.
- **Falsification Criterion:** FAILS if either 5A or 5B misses any threshold above.

### Claim 6 — Soft Neptune (Pre-160 AH Oral-Erosion Hiding Benchmark + Unmodified Sunni Corpus Null)
- **Claim:** (6A) Continuous Felsenstein Orbital Neptune (`D1`) recovers hidden *Muwaṭṭaʾ* AND *ʿAbd al-Razzāq* even after **$k = 3$ hops of pre-160 AH oral erosion** (`stemDice ~ 0.48`) at `dAUC >= +0.20` and `AUC >= 0.68`. (6B) On unmodified primary Sunni themes, `< 5.0%` reach `D1 CTMC BF >= 3.0`, with zero recurring uncredited primary book pair (`obs >= 5` and `Z >= +5.0`).
- **Falsification Criterion:** FAILS if `D1` fails either hidden book at `k=3` OR if unmodified Sunni themes exceed `5.0%` / show a recurring uncredited book pair.

### Claim 7 — Early Written Stabilization of 2nd-Century Kufan Shīʿī *Uṣūl* & Blind Out-of-Canon LOBO Ancestral Sequence Reconstruction (**100% Unseen Locked Phase 2 Holdouts!**)
- **Claim:** (7A) On strictly **lower-chain-disjoint** cross-book Imāmī pairs (`0` shared skeletonized narrator tokens below LCA, `0` direct *al-Kulaynī*/*al-Ṣadūq* citations) across the locked 50% unseen holdouts (*Tahdhīb*, *al-Kāfī*, *al-Faqīh*, *al-Maḥāsin*), `140–195 AH` Kufan *uṣūl* preserve `Dice >= 0.765` and `ExTract >= 10.0` (exceeding matched contemporaneous Sunni `140–195 AH` `0.742`). (7B) Progressive-MSA Ancestral Sequence Reconstruction built strictly from locked Imāmī branches (*al-Kāfī* + *al-Faqīh* + *al-Tahdhīb*) beats the mean individual Imāmī book at predicting unseen Fatimid Qayrawān (*al-Īḍāḥ* + locked *Daʿāʾim*) on both mean Dice and mean Edit Similarity (`> 50%` win rate).
- **Falsification Criterion:** FAILS if 7A or 7B fails its thresholds (PARTIAL if one survives and one fails).

### Claim 8 — Contrastive Hadith-Paraphrase Smuggling Retriever (**Frozen Open Model -> Unseen Locked Holdouts!**)
- **Claim:** (8A) On strictly zero-bigram vault paraphrases (`exact_tract <= 2, rare_bg_bits < 15`), our frozen pure-NumPy InfoNCE Contrastive Hadith-MLP beats both Phase 1 Verbatim (`0.0%`) and Unsupervised Root-SVD on Retrieval `R@10` (`R@10 >= 15%`, Pairwise `AUC >= 0.84`). (8B) Across the **100% unseen locked 50% external holdouts**, the frozen model recovers `>= 50` high-specificity invisible paraphrase-only cross-wall crossings (`exact_tract <= 2, rare_bg_bits < 15, word_dice < 0.35, cos >= 0.75, >= 4 shared rare roots`).
- **Falsification Criterion:** FAILS if either 8A or 8B misses any threshold above.

### Claim 9 — Structural Stratification of *Kitāb Sulaym b. Qays* & 4th–5th Century Buyid–Fatimid Reverse-Smuggling Corridor (**Unseen Locked Holdouts!**)
- **Claim:** (9A) On the locked 50% holdout of *Kitāb Sulaym*, Quintile 5 (`80–100%` of book) carries `>= 2.0x` the combined Sunni + Imāmī match rate of Quintile 3 (`40–60%`) (`p < 0.05` Fisher exact). (9B) On locked unseen Imāmī (`kafi` + `mahasin` + `khisal` + `amali_saduq`) → Late Sunni (`> 285 AH`, zero early Sunni `<= 285 AH`) reverse crossings, the 4 pre-registered Buyid–Fatimid late Sunni books (*Ḥilyat al-Awliyāʾ*, *Shuʿab al-Īmān*, *Musnad al-Shihāb*, *al-Tadwīn fī Akhbār Qazwīn*) are enriched `>= 2.0x` (`Z >= +2.5`) over random late-Sunni-only themes.
- **Falsification Criterion:** FAILS if 9A or 9B misses its thresholds (PARTIAL if one survives and one fails).

---

## Execution Results — Opening #2 (Single Run — Executed After Pre-Registration Commit `2e65703`)

Command: `HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1 python hunt/firewall/vault_verify_p2.py` (elapsed `36.8s`; `38,301` locked external reports including `15,028` brand-new unseen Phase 2 locked reports; saved to `hunt/local/firewall_cache/vault_results_p2.json`).

| Claim | Locked Split Tested | Pre-Registered Outcome | Key Locked Out-of-Sample Numbers |
|---|---|---|---|
| **Claim 5** (Bayesian CTMC Radiocarbon Clock & Two-Pass Felsenstein HGT) | `itibar` 20% Vault (frozen open CTMC rates) | **SURVIVED** | **5A Clock (`n=1,988`):** `rho = +0.4497 (p = 1.43e-99)`, strictly monotonic era means (`50–100: 97.7 AH -> 100–140: 115.8 -> 140–180: 159.0 -> 180–220: 194.6`). **5B HGT (`n=70`):** *al-Rabīʿ* Core `sum(dLL) = +666.7`, `55.7%` at `dLL>=2`, median split year **`166.0 AH`** vs Basran *al-Ṭayālisī* (`n=17`): **`0.0%`** at `dLL>=2`; planted `k=2` oral smuggler **`AUC = 0.9983`**. |
| **Claim 6** (Soft Neptune Pre-160 Oral Benchmark & Null) | `itibar` 20% Vault (`649` primary Sunni themes) | **SURVIVED** | **6A `k=3` Oral Erosion (`stemDice ~ 0.48`):** Hidden *Muwaṭṭaʾ* **`AUC = 0.813 (dAUC = +0.494)`**; Hidden *ʿAbd al-Razzāq* **`AUC = 0.698 (dAUC = +0.318)`**. **6B Real Unmodified Vault:** `BF >= 3.0 = 16/649 (2.47%)`, **`0`** recurring uncredited book pairs (`obs >= 5, Z >= 5`). |
| **Claim 7** (Early Written Kufan Shīʿī *Uṣūl* & Blind LOBO ASR) | **100% Unseen Locked Phase 2 Holdouts** (*Tahdhīb* `5,768`, *Istibṣār* `2,733` + locked *al-Kāfī*, *al-Faqīh*, *Daʿāʾim*) | **SURVIVED** | **7A Strictly Lower-Chain-Disjoint Shīʿī (`0` shared lower tokens, `0` direct quotes):** `140–195 AH (n=51)` **`Dice = 0.7973, ExTract = 11.5`** (vs Sunni matched `0.742`); `140–160 AH (n=15)` **`Dice = 0.7860`** (vs Sunni `0.711`). **7B Blind Out-of-Canon LOBO ASR (`n=74` locked clusters predicting Qayrawān):** `Recon Dice = 0.5589` vs `MeanIndiv = 0.5284` (**wins `62.2%`**); `Recon Edit = 0.3243` vs `0.3118` (**wins `62.2%`**). |
| **Claim 8** (Contrastive Zero-Bigram Paraphrase Smuggling) | Frozen Open MLP -> Vault Zero-Bigram + **100% Unseen Locked 50% External Holdouts** | **SURVIVED** | **8A Vault Zero-Bigram (`n=1,500` pairs):** `AUC = 0.8635`, `R@10 MLP = 18.4%` > `SVD 15.4%` > `Verbatim 0.0%`. **8B Unseen Locked External Holdouts:** **`104`** high-specificity zero-bigram crossings (`Tahdhib 32, Kafi 27, Da'a'im 19, Kubra Clean 12, Amali Ahmad 11, Sharh al-Akhbar 3`). |
| **Claim 9** (*Kitāb Sulaym* Strata & Buyid–Fatimid Reverse Corridor) | **100% Unseen Locked 50% External Holdouts** | **SURVIVED** | **9A Locked *Kitāb Sulaym* (`n=707`):** Q3 (`40–60%`) **`6.1%`** vs Q5 (`80–100%`) **`12.6%`** (**`2.08x`, Fisher `p = 0.0290`**). **9B Locked Reverse Corridor (`n=115` themes vs `7,962` ctrl):** Pre-registered 4 Buyid–Fatimid books (*Ḥilya*, *Shuʿab*, *Shihāb*, *Qazwīn*) hit **`51/115 (44.3%)`** vs **`17.2%`** null (**`2.58x`, `Z = +7.71`**). |

---

## Pre-Registered Opening #3 — Phase 3 Superhuman Expansion (Committed Prior to Execution)

All Phase 3 models — native C++ `admixture_atlas` CTMC rates, fine-tuned 109M-parameter Classical Arabic Transformer `CAMeLBERT-CA-Hadith-Contrastive` (trained strictly on 28,000 open-split `itibar` pairs), and the Chain-Only Orphan Logistic Classifier (trained strictly on open *al-Kāfī* chains with zero matn words) — are **100% frozen on open splits** prior to this single locked run (`vault_verify_p3.py`). (Transparency note: as with Opening #2, `itibar` 20% vault evaluations in Claims 10B, 11, 12A are Phase 3 re-uses of the `itibar` vault split using brand-new frozen Phase 3 models; Claims 10A, 12B, 13A, 13B test on locked 50% external chapters never seen during Phase 3 training or tuning.)

### Claim 10 — The Kufa 148 AH Controlled Natural Experiment (*al-Ḥalabī* d. 148 vs. *al-Aʿmash* d. 148, Same City & Death Year, Orthology-Matched)
- **Claim:** On strictly lower-chain-disjoint locked 50% holdout pairs (`0` shared lower narrator skeleton tokens, `0` direct *al-Kulaynī*/*al-Ṣadūq* citations), Kufan Shīʿī written *uṣūl* (*al-Ḥalabī* d. ~148 + *Muḥammad b. Muslim* d. ~150) preserve both higher lexical overlap (`Dice >= 0.74`, exceeding orthology-matched Kufan Sunni *al-Aʿmash* d. 148 on the vault by `> +0.03`) AND higher word-order rigidity (`OrderRatio = EditSim/Dice >= 0.83`, exceeding *al-Aʿmash* by `> +0.03`), matching written-book *Mālik* (d. 179) three decades earlier.
- **Falsification Criterion:** FAILS if locked Kufan *uṣūl* fail any of `Dice >= 0.74`, `Dice > al-A'mash + 0.03`, `OrderRatio >= 0.83`, or `OrderRatio > al-A'mash + 0.03`.

### Claim 11 — Full-Corpus Native C++ Admixture Atlas (`admixture_atlas.cpp`) Replication on 20% `itibar` Vault
- **Claim:** Running our native C++ full-corpus exact Felsenstein-81 HGT + molecular-clock + orbital-Neptune engine across all `>= 3`-book vault themes simultaneously replicates all four blind corpus-wide discoveries: (11A) *Musnad al-Rabīʿ* (`book 56`) ranks `#1` among primary books at `HGT >= 5.0` (`>= 45%`, exceeding `#1` primary Sunni book by `>= +15 pts`); (11B) molecular-clock polarity cleanly separates pre-registered 4th-c. *fawāʾid*/*ʿawālī* books (`{107, 102, 420, 97, 94, 74, 105}`, mean clock anomaly `>= +20 yrs`) from pre-registered paraphrase/abridgement books (`{277, 141, 170, 179, 317, 211, 25}`, mean anomaly `<= -15 yrs`); (11C) critic-flagged Sunni narrators (`rank 7–12`) show higher mean HGT `dLL` and `HGT>=5%` rate than trusted narrators (`rank 1–4`); and (11D) all-corpus orbital Neptune `BF >= 5.0` remains `< 3.0%`.
- **Falsification Criterion:** FAILS if 11A, 11B, or 11D fails (PARTIAL if 11C alone fails while 11A/11B/11D pass).

### Claim 12 — Fine-Tuned Classical Arabic Transformer (`CAMeLBERT-CA-Hadith-Contrastive`) Zero/1-Rare-Word Conceptual Smuggling
- **Claim:** (12A) On unseen vault paraphrases, frozen open-trained `CAMeLBERT-CA-Hadith-Contrastive` beats zero-shot `CAMeLBERT-CA` by `>= +25 pts` on Zero-Bigram `R@10` (`AUC >= 0.90`) AND by `>= +15 pts` on ULTRA-HARD Zero/1-Rare-Word paraphrases (`exact_tract <= 1`, `<= 1` shared rare word). (12B) Across locked 50% unseen external holdouts, it uncovers `>= 100` high-confidence ULTRA-HARD Zero/1-Rare-Word conceptual cross-wall crossings (`cos >= 0.74, exact_tract <= 1, <= 1 shared rare word, Dice < 0.30`).
- **Falsification Criterion:** FAILS if either 12A or 12B misses its thresholds.

### Claim 13 — Customs Relabelling Operator & Closed-Loop Chain-Only Orphan Border-Crosser Detector (ZERO Matn Words!)
- **Claim:** (13A) On locked 50% unseen Imāmī holdouts matching Sunni texts, non-Alid Sunni Companion names (Abū Hurayra, Ibn ʿAbbās, Anas, Ibn ʿUmar, Ibn Masʿūd) survive `< 5.0%` of the time whereas `ʿAlī b. Abī Ṭālib` survives `>= 50.0%` (`Fisher p < 1e-10`). (13B) Our open-trained **Chain-Only Orphan Detector (ZERO matn words!)** achieves `AUC >= 0.65` predicting verbatim Sunni matches on locked 50% *al-Kāfī* — AND on **strictly zero-verbatim-match** locked *al-Kāfī* reports, the Top-10% chain-predicted orphans hit `CAMeLBERT-CA` conceptual Sunni twins at `>= 1.50×` (`Fisher p < 1e-3`) the rate of Bottom-50% internal chains (closed-loop validation across two 100% disjoint modalities!).
- **Falsification Criterion:** FAILS if both 13A and 13B fail (PARTIAL if one survives and one fails).

---

## Execution Results — Opening #3 (Single Run — Executed After Pre-Registration Commit `deb762e`)

Command: `HF_HUB_OFFLINE=1 HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1 hunt/local/.ml_venv/bin/python hunt/firewall/vault_verify_p3.py` (elapsed `44.0s` on Apple M5 Max MPS GPU; exact logged numbers stored in `hunt/local/firewall_cache/vault_results_p3.json`).

| Claim | Locked Split Tested | Pre-Registered Outcome | Key Locked Out-of-Sample Numbers |
|---|---|---|---|
| **Claim 10** (Kufa 148 AH Controlled Natural Experiment: *al-Ḥalabī* vs *al-Aʿmash*) | Locked 50% Imāmī Holdouts vs 20% `itibar` Vault | **SURVIVED** | **Locked Strictly Disjoint Kufan *Uṣūl* (*al-Ḥalabī* 148 + *M. b. Muslim* 150, `n=25`):** **`Dice = 0.7898, Edit = 0.7157, OrderRatio = 0.906`**. **Vault Matched Kufan Sunni *al-Aʿmash* (148, `n=411`):** **`Dice = 0.6677, Edit = 0.5055, OrderRatio = 0.757`** (`+12.2 Dice, +21.0 Edit, +0.149 OrderRatio` gap!). **Vault Matched *Mālik* (179, `n=788`):** `0.7938 / 0.6873 / 0.866`. |
| **Claim 11** (Full-Corpus Native C++ Admixture Atlas) | 20% `itibar` Vault (`2,130` themes, `29,998` witnesses) | **SURVIVED** | **11A:** *al-Rabīʿ* `HGT>=5` **`61.6%`** vs `#1` Primary Sunni `25.0%`. **11B:** Molecular-Clock Polarity: 4th-c. *Fawāʾid* **`+44.2 yrs`** vs Paraphrase/Abridgements **`-42.0 yrs`** (**`86.2-yr` gap!**). **11C:** Narrator HGT: Trusted (`1–4`) `dLL=1.006 (6.59%)` vs Critic-Flagged (`7–12`) **`dLL=1.346 (9.19%, +39%)`**. **11D:** All-Corpus Neptune `BF>=5.0` = **`1.24% (21/1,699)`**. |
| **Claim 12** (Fine-Tuned `CAMeLBERT-CA` Zero/1-Rare-Word Conceptual Smuggling) | Frozen Open Model -> 20% Vault + Locked 50% External Holdouts | **SURVIVED** | **12A Vault Zero-Bigram (`n=500`):** ZeroShot `R@10=18.8% (AUC 0.692)` -> FineTuned **`70.2% (AUC 0.954)`** (`+51.4 pts`). **Vault ZERO/1-RARE (`n=500`):** ZeroShot `8.4% (AUC 0.624)` -> FineTuned **`54.6% (AUC 0.903)`** (`+46.2 pts / 6.5×`). **12B Locked 50% Holdouts:** **`539`** ULTRA-HARD zero/1-rare-word conceptual crossings (`Tahdhib 120, Kafi 112, Istibsar 92, Kubra Clean 54, Amali Ahmad 53, Faqih 34`). |
| **Claim 13** (Customs Relabelling & Closed-Loop Chain-Only Orphan Detector) | Locked 50% External Holdouts (`n=6,037` locked *al-Kāfī*) | **PARTIAL** (`13B SURVIVED`, `13A` missed `<5%` cutoff) | **13A Companion Survival:** `ʿAlī` = **`70/70 (100.0%)`** vs Non-Alid 5 Companions = **`10/111 (9.0%)`** (**`11.1×`, Fisher `p = 9.56e-40`** — overwhelmingly real, missed pre-registered `<5%` strict cutoff because *al-Khiṣāl*/*Amālī al-Ṣadūq* include historical reports naming Ibn ʿAbbās/Anas; logged honestly as `PARTIAL`). **13B Chain-Only Orphan Detector (ZERO Matn Words!) SURVIVED overwhelmingly:** Locked *al-Kāfī* **`AUC = 0.7286`**; **Closed-Loop Validation (`5,902` strictly zero-verbatim reports):** Top-10% Chain Orphans -> `CAMeLBERT` Conceptual Sunni Hit = **`18.44% (109/591)`** vs Bot-50% **`5.79%`** = **`3.18×` LIFT (`Fisher p = 8.06e-21`)**! Locked *al-Kāfī* Conceptual-Only/Verbatim ratio: `Furūʿ` Law **`5.18×–7.77×`** vs `Ethics` `1.40×` (`Theology` lowest total `5.18%`). |
