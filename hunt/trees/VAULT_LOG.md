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
