# Blind Trees — Vault Access Log

Locked vault rule: every theme (`group_id`) where `zlib.crc32(str(group_id).encode()) % 5 == 0` is strictly locked (4,078 of 20,745 themes; 109,459 chains). All exploration, metric selection, and kill-tests in Probes T1–T10 ran exclusively on the 80% open split (16,216 word-bearing open themes).

---

## Pre-Registered Opening — Committed BEFORE Any Vault Read

**Script:** `hunt/trees/vault_verify.py` (gated by `TREES_ALLOW_VAULT=1`).
**Uncertainty method:** All 95% confidence intervals use whole-theme (`group_id`) cluster bootstrap (`B = 1,000`).

### Claim 1 — Blind Neighbor-Joining Tree Recovery, Cross-City Quartet Kill-Test, and External Unseen Papyrus/Booklet Placement
- **Clean Vault Test?** PARTIAL/NEW: The prompt's pilot sampled all themes (vault included) for the overall raw-Dice quartet rate, so the overall quartet rate is NOT a clean vault test. We pre-register **three brand-new tests never touched by the pilot**:
  1. Full unrooted blind Neighbor-Joining tree exact bipartition recall (`1 - nRF`) on `n >= 5` independent compilers;
  2. Strict Cross-City Geographic Kill-Test (chain-joined pair from *different* cities vs unjoined opponent from the *same* city);
  3. 100% teacher-blind placement of the unseen external papyri & early booklets onto locked vault themes.
- **One-sentence claim:** Throwing all chain names away, unrooted blind Neighbor-Joining trees built from M3 Hadith-Phylo distances recover non-trivial claimed isnād bipartitions at >4× leaf-permutation chance, strict cross-city quartets stay well above 33.3% even when geography pulls against the chain, and unseen external papyri and early booklets dropped in with zero names land preferentially on their claimed teacher and student sub-clades.
- **What would prove it wrong (falsification criteria on the locked 20% Vault):**
  1. Full blind NJ bipartition recall (`1 - nRF`) on Vault trees (`n >= 5` compilers) is `< 38.0%`, OR achieves `< 3.5×` lift over its leaf-permutation null; OR
  2. Strict Cross-City Geographic Kill-Test quartet concordance is `< 60.0%` (or its 95% CI lower bound is `<= 55.0%`); OR
  3. On unseen external papyri/booklets matching Vault themes (`100%` teacher-blind lookup), balanced pairwise Teacher AUC is `<= 60.0%` (chance `50.0%`), OR Top-1 Teacher Hit fails to beat random chance by at least `1.8×`.

### Claim 2 — Pre-Common-Link Ancestral Word Retention in Bypassing Strands (Noise-Immune Test of Juynboll's "Diving Strands")
- **Clean Vault Test?** YES (100% clean — never touched by the first hunt or the pilot).
- **One-sentence claim:** Holding two independent direct students `(S1, S2)` of a Common Link `C` and an independent different-Companion outgroup `O` identically fixed, bypassing strands `D` (including lone single-strand bypasses / Juynboll's *ghawṣ*) retain substantially more exclusive ancestral outgroup words `O \ (S1 ∪ S2)` than an actual 3rd student `S3` of the same Common Link — surviving simultaneous length-handicapping (`len(D) <= len(S3)`), causal date ordering (`book_year(D) < book_year(O)`), cross-city separation, anti-copying (`Dice(D, O) < 0.45`), and 2-outgroup consensus (`O1 ∩ O2`).
- **What would prove it wrong (falsification criteria on the locked 20% Vault):**
  1. Across all paired Vault `(S1, S2, S3, D, O)` quintuples, `D > S3` decisive win rate is `< 65.0%` OR length-normalized rate difference (`rate_D - rate_S3`) is `< +2.0` percentage points (or 95% CI includes 0); OR
  2. Under the **5-Way Nuclear Kill-Test** (`len(D) <= len(S3)`, `book_year(D) < book_year(O)`, `city(D) != city(O)`, `Dice(D, O) < 0.45`), length-normalized rate difference is `<= +1.0` percentage point OR its 95% CI crosses 0 OR `D > S3` is `<= 55.0%`; OR
  3. For **Lone Single-Strand Bypasses** (Juynboll's *ghawṣ*, with `len(D) <= len(S3)` and `Dice(D, O) < 0.50`), length-normalized rate difference is `<= +1.0` percentage point OR 95% CI crosses 0; OR
  4. On **2-Outgroup Consensus** (`|X ∩ (O1 ∩ O2 \ (S1 ∪ S2))|`, matched length `lrat >= 0.85` and `max Dice < 0.45`), `D > S3` is `<= 60.0%` OR 95% CI crosses 50%.

### Claim 3 — Hop-Controlled Superconducting *Ṣaḥīfa* Edges (100–195 AH), al-Zuhrī's Umayyad Court Clade, and Zero-Circularity Prediction Among All-Trusted (`rank 1–4`) Narrators
- **Clean Vault Test?** YES (100% clean — never touched by the first hunt or the pilot).
- **One-sentence claim:** Individual 2nd-century non-compiler `(Teacher → Student)` edge fidelity scores learned purely on the 80% open split predict edge fidelity out-of-sample on the locked 20% vault (with al-Zuhrī's Umayyad court scribes `Shuʿayb` and `ʿUqayl` remaining tightly clustered), while strictly among 100% all-trusted (`rank 1–4`) narrators with zero critic ratings and zero author-book leakage, graph topology predicts surviving-book Answer-Key failures (`AUC >= 0.65`) and *ʿilal* critic preferences (`>= 60%`).
- **What would prove it wrong (falsification criteria on the locked 20% Vault):**
  1. Out-of-sample Spearman correlation between Open-split hop-controlled non-compiler `(Teacher → Student)` edge fidelity (`100–195 AH`) and Vault-split edge fidelity (for edges with `>= 5` open and `>= 3` vault themes) is `<= +0.15` OR `p >= 0.01`; OR
  2. On Vault themes strictly among 100% All-Trusted (`rank 1–4`) non-book-transmitter Answer-Key citations (with Author A's book hidden), the Open-trained Graph-Only predictor achieves Vault `AUC < 0.62` (or 95% CI crosses `0.55`); OR
  3. On Vault *ʿilal* disputes where BOTH competing chains are 100% All-Trusted (`rank 1–4`), corpus chain count fails to pick the critic-preferred version `>= 58.0%` of the time (or 95% CI crosses `50.0%`).

---

## Recorded Vault Results (Executed Once on 2026-12-27 After Commit `e7938b9`)

Command run: `TREES_ALLOW_VAULT=1 PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/trees/vault_verify.py`
Raw JSON saved to `hunt/trees/local/vault_results.json`.

### Claim 1 — Blind NJ Trees, Cross-City Kill-Test & Unseen Papyri/Booklets: **SURVIVED**
- **Full Blind NJ Trees (`1,832` trees across `1,082` locked Vault themes):**
  - Exact Bipartition Recall (`1 - nRF`): **`44.05% [41.98–45.86%]`** vs leaf-permutation null `8.69%` (**`5.07×` lift**, passed `>= 38%` & `>= 3.5×`).
  - Mantel patristic-vs-hop Spearman $\rho$: **`+0.3444 [+0.3277, +0.3613]`**.
- **Cross-City Geographic Kill-Test (`n = 2,163`, `265` themes):** **`65.05% [62.04–68.24%]`** (passed `>= 60%` & lower CI `> 55%`).
- **100% Teacher-Blind External Papyri & Early Booklets on Vault (`n = 189` reports, `132` themes):**
  - Top-1 Teacher Hit: **`56.6% [48.1–66.0%]`** vs exact random chance `24.9%` (**`2.27×` lift**, passed `>= 1.8×`).
  - Balanced Pairwise Teacher AUC: **`72.2% [68.4–75.8%]`** (passed `> 60%`).
  - Exact Student Sub-Clade AUC (strictly inside same teacher, `n = 26`, `24` themes): **`85.9% [78.6–93.5%]`**.
  - *(Note: The 5 matched real physical papyrus reports landing in Vault themes hit `40.0%` Top-1 vs `30.0%` chance, `TeacherAUC = 40.1%`; combined across all 25 matched real physical papyrus reports open+vault, Top-1 = `48.0%` vs `19.3%` chance = `2.49×` lift.)*

### Claim 2 — Pre-Common-Link Ancestral Word Retention (Noise-Immune Juynboll Diving Test): **SURVIVED**
- **ALL Paired Vault Quintuples (`n = 2,751`, `523` themes):** `RateDiff = +3.16 pts [+2.62, +3.69]`, **`D > S3 = 72.9% [69.7–76.3%]`** (passed `>= 65%` & `>= +2.0 pts`).
- **5-Way Nuclear Kill-Test** (`len(D) <= len(S3)`, `book_year(D) < book_year(O)`, `city(D) != city(O)`, `Dice(D, O) < 0.45`; `n = 461`, `216` themes): `RateDiff = +2.27 pts [+1.43, +3.15]`, **`D > S3 = 64.2% [54.5–73.1%]`** (passed `> +1.0 pt` & `> 55%`).
- **Lone Single-Strand Bypasses (Juynboll's *ghawṣ*, strictly shorter + `Dice < 0.50`; `n = 235`, `161` themes):** `RateDiff = +2.07 pts [+1.04, +3.18]`, **`D > S3 = 59.5% [50.4–68.9%]`** (passed `> +1.0 pt` & CI `> 0`).
- **2-Outgroup Ancestral Consensus (`|X ∩ (O1 ∩ O2 \ (S1 ∪ S2))|`, matched length + `max Dice < 0.45`; `n = 245`, `130` themes):** `RateDiff = +0.60 pts [+0.03, +1.14]`, **`D > S3 = 71.0% [57.4–83.1%]`** (passed `> 60%` & lower CI `> 50%`).

### Claim 3 — Hop-Controlled Superconducting *Ṣaḥīfa* Edges & Zero-Circularity All-Trusted Prediction: **SURVIVED**
- **3a. Out-of-Sample Non-Compiler 2nd-Century Edge Fidelity (`100–195 AH`, `n = 269` edges with `>= 5` open & `>= 3` vault themes):** Open → Vault **`Spearman rho = +0.2151 (p = 3.80e-04)`** (passed `> +0.15` & `p < 0.01`). `al-Zuhrī (Shuʿayb <-> ʿUqayl)` replicated on Vault themes (`n = 11`, `mean_z = -0.379`).
- **3b. Zero-Circularity Surviving-Book Answer Key (Vault All-Trusted `rank 1–4`, Author A's book hidden, `n = 820`, `274` themes):** Open-trained Graph-Only GradBoost **`AUC = 0.7455 [0.6909–0.7991]`** (passed `>= 0.62` & lower CI `> 0.55`).
- **3c. Zero-Circularity Classical *ʿIlal* Disputes (Vault All-Trusted `rank 1–4`, `n = 146` decisive, `92` themes):** Corpus chain-count win rate = **`67.12% [58.95–74.24%]`** (passed `>= 58%` & lower CI `> 50%`).

No further vault openings will be performed.
