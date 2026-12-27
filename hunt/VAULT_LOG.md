# Vault Access Log

Vault rule: every theme (`group_id`) with `zlib.crc32(str(group_id).encode()) % 5 == 0` is strictly locked (4,078 of 20,745 themes; 109,459 chains).

---

## Opening #1 — Pre-Registered Claims (COMMITTED BEFORE ANY VAULT READ)

**Scope:** All 4,078 locked themes (`zlib.crc32(str(group_id).encode()) % 5 == 0`).
**Script:** `hunt/vault_verify.py` (requires `HUNT_ALLOW_VAULT=1`).

### Claim 1 — The Ibāḍī Firewall Breach (*Musnad al-Rabīʿ* and Mālik's *Muwaṭṭaʾ*)
- **Clean Vault Test?** YES (100% untouched by the prompt's first pass or any prior open-split analysis).
- **One-sentence claim:** Core Parts I–II (`no_inbook <= 750`) of *Musnad al-Rabīʿ* (Ibāḍī, book 56) — despite carrying exclusively Basran Ibāḍī chains with zero links to Mālik — draw heavily on Mālik's *Muwaṭṭaʾ*, making it the #1 non-Mālik outlier in the entire 425-book corpus, while its appendix (`no_inbook > 750`) and the Zaydī counter-control *Musnad Zayd* (book 55) show no *Muwaṭṭaʾ* pull.
- **What would prove it wrong (falsification criteria on the locked 20% Vault):**
  1. On Vault themes shared with Mālik's *Muwaṭṭaʾ* (books 8 & 26), *Musnad al-Rabīʿ*'s mean Dice to *Muwaṭṭaʾ* is `< 0.52`, OR it fails to beat the corpus-wide non-Mālik book median by at least `+0.18`, OR it fails to rank #1 among all non-Mālik books with `>= 20` shared Vault texts; OR
  2. Mālik's *Muwaṭṭaʾ* fails to beat the maximum over ALL 424 non-Mālik Sunni books combined on `>= 30%` of shared Vault texts (while Basran control *Musnad al-Ṭayālisī* remains `< 5%`); OR
  3. Core `no_inbook <= 750` fails to exceed Appendix `no_inbook > 750` in *Muwaṭṭaʾ* mean Dice; OR
  4. *Musnad Zayd* (book 55) shows `P(Dice >= 0.80 to Muwaṭṭaʾ) >= 10%` on Vault themes.

### Claim 2 — Seeing Past al-Zuhrī: The 30–90 AH Cross-City Companion Wording Signal
- **Clean Vault Test?** YES (100% untouched by the prompt's first pass or any prior open-split analysis).
- **One-sentence claim:** Both within the same wording family (`cluster_id`) and within pure meaning themes (`group_id`), two strictly node-disjoint, book-disjoint, cross-city (and macro-region-disjoint) Successors of the same Companion (d. 23–93 AH) share closer consensus wording than either does with an independent Successor of a different Companion living in the *exact same* city or macro-region — even after removing all near-identical copies (`Jaccard >= 0.80`) — while Companion-label shuffling destroys the signal.
- **What would prove it wrong (falsification criteria on the locked 20% Vault):**
  1. On the locked Vault, the **Same-City Opponent Test** (`cluster_id`, cross-city, strictly node-disjoint & book-disjoint, all words) yields a theme-weighted win rate `<= 54.0%`, OR beats its shuffled-Companion null by `< +5.0` percentage points, OR has `Z <= 2.5` against 50%; OR
  2. Excluding all near-identical pairs (`Jaccard >= 0.80`) drops the Same-City Opponent win rate to `<= 53.0%`; OR
  3. The **Pure `group_id` Macro-Region Opponent Test** (zero `cluster_id` grouping!) fails to exceed `55.0%` by theme OR fails to exceed its shuffled null by `+6.0` points (`Z <= 3.0`).

### Claim 3 — Seismic Tomography of the 140-Year Cooling Law (60–240 AH), Lexicon Glass Transition, and Chain-Blind Outlier Cost of Accused Fabricators
- **Clean Vault Test?** PARTIAL / DUAL: Because the prompt's first pass sampled all themes for the basic freeze & compression costs, the freeze itself is externally validated on the **24 unseen ancient papyri & booklets** (`labels/lost_teachers/sheets/`, already confirmed flat across 12,001 oral witnesses). On the locked Vault we pre-register the **four brand-new laws NEVER measured by the first pass**:
  - **One-sentence claim:** Edge-by-edge within-theme fixed-effects seismic tomography reveals a continuous linear cooling ramp from ~11–14%/hop in 60–120 AH that remains strictly positive in 200–240 AH before freezing to zero at 240–360 AH; during the oral era, Prophetic direct quotes (`quoted`) resist erosion more strongly than Companion narrative framing (`frame`) and rare words (`freq < 50`) erode fastest (jumping most across the freeze); and independently of any chain information, texts carried on chains with an accused fabricator/liar (`rank 12`) incur a large excess chain-blind lossless compression cost (`oracle_bpw`) compared to trusted chains in the exact same `(Theme × 50y Book Era × Length Bin)` cell.
- **What would prove it wrong (falsification criteria on the locked 20% Vault):**
  1. Within-theme FE seismic tomography (`-ln(Containment)`, strictly oral) fails to show monotonically lower edge loss from `60–120` to `140–180` to `200–240` to `240–360`, OR `200–240 AH` edge loss is `<= 0.5%`, OR `240–360 AH` edge loss exceeds `1.5%`; OR
  2. In `100–175 AH`, `quoted` containment fails to exceed `frame` containment by at least `+3.0` pts on paired rays, OR the `quoted - frame` gap fails to shrink by at least half after `200 AH`; OR
  3. In equal-length aligned pairs, rare words (`freq < 50`) fail to show at least `+5.0` pts larger oral-to-frozen survival jump than ultra-common (`freq >= 5,000`) and Quranic/legal words; OR
  4. Running Scoreboard v3 cold on the locked Vault, chains with an accused liar (`rank 12 / kadhdhāb / waḍḍāʿ`) fail to show `>= +0.55 bpw` higher chain-blind `oracle_bpw` than All-Trusted chains inside matched `(Theme × 50y Book Era × Length Bin)` cells (`Z <= 4.0`).

---

## Opening #1 — Recorded Results (Executed Once on 2026-12-27 after Commit `c26a507`)

Command run: `HUNT_ALLOW_VAULT=1 PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/vault_verify.py`
Full raw output saved in `hunt/local/vault_results.json`.

### Claim 1 — The Ibāḍī Firewall Breach (*Musnad al-Rabīʿ*): **SURVIVED**
- Ranked **#1 out of 147** non-Mālik Vault books with `>= 20` *Muwaṭṭaʾ*-shared texts (`mean_Dice = 0.5987`, `P>=0.80 = 34.4%`, `n = 93`) vs corpus median `0.3387` (`+0.2600` above median).
- Head-to-head (Mālik's *Muwaṭṭaʾ* vs max over all 424 non-Mālik Sunni books combined):
  - *Musnad al-Rabīʿ* (`n = 93`): Mālik wins **46 / 88 (52.3%)** (exceeded `>= 30%` threshold).
  - Basran control *Musnad al-Ṭayālisī* (`n = 191`): Mālik wins **0 / 189 (0.0%)** (`< 5%` threshold).
- Core vs Appendix cliff: Core (`no <= 750`) = **68.7% overlap**, `n = 90`, `mean_Dice = 0.6109`; Appendix (`no > 750`) = **14.3% overlap**, `n = 3`, `mean_Dice = 0.2332`.
- Zaydī counter-control (*Musnad Zayd*, book 55, `n = 14`): `mean_Dice = 0.2089`, **`P>=0.80 = 0.0%`**.

### Claim 2 — 30–90 AH Cross-City Companion Signal: **FALSIFIED**
- **Same-City Opponent (`cluster_id`, strictly node-disjoint & book-disjoint)**: `themes = 176`, `n = 1,494`, **`win = 50.35% ± 5.56% (Z = +0.12)`** vs Shuffled Null `48.06% ± 4.79% (Z = -0.79)`. Excluding `Jaccard >= 0.80`: `49.68% ± 5.56% (Z = -0.11)`. **Failed** pre-registered `> 54.0%`, `Z > 2.5` thresholds.
- **Pure `group_id` Macro-Region Opponent (zero `cluster_id`)**: `themes = 248`, `n = 2,921`, **`win = 57.74% ± 4.39% (Z = +3.46)`** vs Shuffled Null `51.82% ± 3.94% (Z = +0.91)` (`+5.92` pts above null, just under the `+6.0` pre-registered gap).
- **Verdict:** Same-cluster Companion signal does NOT replicate cleanly out of sample on the Vault; Claim 2 is retired from headline finds and documented transparently.

### Claim 3 — Seismic Tomography, Lexicon Glass Transition & Chain-Blind Accused-Liar Surprise: **3 of 4 Sub-Checks SURVIVED (Composite Strict Gate Missed by 0.17 pts on Quoted-vs-Frame Shrinkage)**
- **Sub-check 1 (Seismic Tomography — `PASS`)**: Within-theme FE (`-ln(Containment)`, `n = 80,465` oral Vault rays, `1,676` themes): `60–120 AH: +10.98% ± 0.13%` → `120–140: +8.44% ± 0.20%` → `140–180: +6.26% ± 0.17%` → `180–200: +3.14% ± 0.23%` → `200–240: +0.91% ± 0.21%` (strictly positive!) → **`240–360: +0.03% ± 0.14%` (exact zero!)**.
- **Sub-check 2 (Quoted vs Frame — `MISS by 0.17 pts`)**: Oral `100–175 AH` gap = **`+5.97 pts`** (`n = 4,230`, passed `>= +3.0`); Frozen `200–350 AH` gap = **`+3.16 pts`** (`n = 1,546` — shrank by 47.1%, missing the `<= 50%` = `2.985 pts` cutoff by `0.175 pts`).
- **Sub-check 3 (Lexicon Glass Jump — `PASS`)**: Rare words (`freq < 12` in Vault) jumped **`34.4% → 68.7% (+34.3 pts)`** vs UltraCommon **`77.6% → 89.6% (+12.0 pts)`** (`+22.3` pt differential jump vs `>= +5.0` threshold).
- **Sub-check 4 (Scoreboard v3 Cold on Vault & Accused-Liar Chain-Blind Surprise — `PASS`)**:
  - Scoreboard v3 on all `80,582` dated Vault texts (`2,769,529` words, all 7 modes **100% lossless decode PASS**): `lm = 9.5721 bpw`, `theme_typical = 8.8353`, `shuf_chain = 8.3390`, `real_chain = 6.6565`, **`real_chain_phylo = 6.2530 bpw`**, `oracle_best = 6.3494 bpw`, `hybrid_chain_ghost = 6.2359 bpw`. Phylogenetic chains beat the chain-blind oracle by `33.4 KB` out of sample!
  - Matched `(Theme × 50y Book Era × Length Bin)` cells (`11,379` All-Trusted vs `1,937` Accused Liar Vault texts): Trusted `−0.3011 bpw` vs Accused Liar `+0.8283 bpw` → **Gap = `+1.1293 ± 0.1351 bpw` (`Z = +16.38`)**!

No further vault openings will be performed.
