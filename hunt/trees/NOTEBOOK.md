# Blind Trees — Lab Notebook

Chronological log of every experiment, hypothesis, method, result, kill-test, and flop on branch `blind-trees`.
Vault rule: every theme (`group_id`) with `zlib.crc32(str(group_id).encode()) % 5 == 0` (4,078 of 20,745 themes) is strictly locked until a pre-committed falsification protocol is written in `hunt/trees/VAULT_LOG.md` and executed once.

## Step Zero (Audit Corrections & Setup)
- Branched `blind-trees` from `open-hunt` (`93fb375`) in its own worktree (`/Users/hasee/.gemini/antigravity/worktrees/itibar/blind-trees`).
- Corrected `hunt/FINDS.md` and `hunt/README.md` for post-hunt audit findings (theme-clustered ±1 pt tomography error bars and open shape/zero-point; fair 10-text comparison for Scoreboard v3; vanished ghost gap; 58% matched-pair accuracy for accused narrators; 28 usable physical papyrus reports vs later booklets). Left Find 1 untouched.
- Saved prompt to `hunt/trees/PROMPT.md`, pushed `open-hunt` and `blind-trees`, and opened draft PR #50 (`blind-trees` -> `open-hunt`).
- Created vault-safe loader `hunt/trees/lib/data.py` with exact theme-clustered bootstrap (`theme_cluster_bootstrap`, `theme_equal_bootstrap`) so every CI resamples whole `group_id` themes rather than pairs/quartets.

---

## Phase 1–2: Blind Phylogenetic Trees, Juynboll Diving Kill-Test, Forger Planting, Horizon Map, Zero-Circularity & Unseen Papyri (80% Open Split)

- **Cache (`hunt/trees/lib/prep_open.py`)**: Built `open_texts_chains.parquet` (333,736 rows across 16,216 open themes; vault strictly excluded) in 2.7s.
- **Probe T1 (`probe_t1_blind_trees.py`) — Blind Neighbor-Joining Trees & Strict Node-Disjoint Quartets**:
  - Strict compiler-disjoint, book-disjoint, node-disjoint quartets (`n = 24,765`, 1,258 open themes, **theme-clustered bootstrap 95% CIs**):
    - M1 Raw Dice: `66.75% [65.48–68.04%]` | M2 IDF Unigram: `67.76% [66.53–68.99%]` | **M3 Hadith-Phylo (IDF uni+bi+stem): `68.34% [67.21–69.54%]`** (by-theme `68.25%`) vs Shuffled Null `33.58% [32.98–34.21%]`.
    - Clarity tertiles (M3): Bottom `46.15%`, Middle `68.46%`, **Top 1/3 `90.42% [89.25–91.54%]`**.
    - By LCA death year (M3): `60–80 AH: 44.70% [35.57–54.75%]` (60 th), **`80–100 AH: 50.44% [46.17–54.94%]`** (212 th), `100–125: 53.65% [50.84–56.48%]` (536 th), `125–150: 62.88% [60.71–65.28%]`, `150–175: 77.10%`, `175–200: 82.61%`, `200–250: 87.27%`.
    - **Geographic Kill-Test** (chain-joined pair from DIFFERENT cities, opponent from SAME city, `n = 9,235`, 1,148 th): **`67.84% [66.25–69.27%]`** vs shuffled `33.12%` (`60–125 AH: 51.97% [49.05–54.77%]`, `160–200 AH: 81.67%`). Regional dialect confounding is dead.
  - **Full Blind Neighbor-Joining Trees (`n >= 5` compilers, 7,557 trees across 4,389 open themes)**:
    - **Exact Bipartition Recall (`1 - nRF`): `44.05% [43.14–45.00%]`** vs leaf-permutation null `8.61%` (**5.12× lift**).
    - Full NJ quartet concordance: `65.87% [65.18–66.68%]` vs null `33.30%`; Mantel patristic-vs-hop Spearman `rho = +0.3220 [+0.3139, +0.3300]`.
    - 356 larger trees (`n >= 8`) hit `>= 95%` concordance; 656 hit `<= 45%` (to autopsy!).
  - **FLOP — Test 1C Gromov Hyperbolicity ($\delta$-plot) on Multi-Chain (`tahwil`) Witnesses**: `0.2733` vs `0.2743` single-chain (`-0.0009 [-0.0044, +0.0023]`). Explicit multi-chain compilers do NOT increase box-like reticulation.

- **Probe T2 & T2B & T2C (`probe_t2_diving_and_reticulation.py`, `probe_t2b_diving_killtest.py`, `probe_t2c_paired_killtest.py`) — BLOCKBUSTER DISCOVERY: Direct Noise-Immune Test of Juynboll's Diving-Strand (*Ghawṣ*) Hypothesis + 4-Gamete LD**:
  - **TRAP CAUGHT & SOLVED**: Naive outgroup quartets `((S1,S2)|(X,O))` suffer from **Long-Branch Attraction** (`CTRL_3RD_STUDENT_NOISY50` jumped from `34.6%` to `77.4%`, mimicking real deep bypasses at `77.8%`!).
  - **NOISE-IMMUNE INVARIANT**: Holding the exact same `(S1, S2, O)` fixed (two students of Common Link $C$ + independent Different-Companion Outgroup $O$), count exclusive ancestral words in `O \ (S1 ∪ S2)` carried by `X`:
    - `CTRL_3RD_STUDENT_CLEAN` (clean CL-level dive): `0.56` words/quartet; `+30% noise`: drops to `0.42`; `+50% noise`: drops to `0.31`; `Planted Student Dive`: drops to `0.33`. Adding noise or diving STRICTLY REDUCES this metric!
    - **REAL BYPASSING STRANDS (`n = 11,890` paired `(S1,S2,S3,D,O)` quintuples, 2,051 open themes)**: `D = 1.29` vs `S3 = 0.56` (`Diff = +0.733 [+0.635, +0.820]`, `LenNormRateDiff = +3.34 pts [+3.09, +3.60]`, `D > S3 = 75.6% [73.9–77.3%]`).
    - **NUCLEAR 5-WAY COMBINED KILL-TEST** (`len(D) <= len(S3)` [D handicapped shorter!], `book_year(D) < book_year(O)` [D written strictly before O!], `city(D) != city(O)`, `Dice(D,O) < 0.45`, rare words `IDF >= 5.5`; `n = 2,411`, 928 themes): **SURVIVED!** `D = 0.79` vs `S3 = 0.59` (`Diff = +0.199 [+0.105, +0.300]`, `LenNormRateDiff = +2.43 pts [+2.03, +2.81]`, `Rare Diff = +0.143 [+0.084, +0.199]`, `D > S3 = 62.4% [58.6–66.2%]`).
    - **Lone Single-Strand Bypasses (Juynboll's *ghawṣ*, `n = 987` under strict shorter+anti-copy control)**: `LenNormRateDiff = +2.64 pts [+1.99, +3.35]`, `D > S3 = 58.4% [54.0–63.0%]` — and in 3rd-Companion calibration (`O2`, `n = 10,086`), lone single-strand bypasses show **`60.0%`** pre-CL independence vs `53.7%` for corroborated bypasses (`81.2%` deep, `35.4%` shallow)!
  - **Part B — Four-Gamete & Linkage Disequilibrium (`out/sites.parquet`, 180,280 site pairs, 991 themes)**:
    - Short-range LD decay over 1–8 alignment cols (`r^2: 0.413 -> 0.258`, 4-gamete `12.95% -> 29.10%`), then **FLAT plateau** from 8 to 150+ cols (`29.1% -> 28.1% -> 26.3%`): phrase-level co-mutation, NOT global half-and-half recombination. Explicit multi-chain (`tahwil`) witnesses have *fewer* strong chimeras (`3.83%`) than single-chain (`5.36%`).

- **Probe T3 (`probe_t3_forgers_and_integrity.py`) — Adversarial Forger Planting Lab & Real-Corpus Integrity Resolution**:
  - **Planted Forgers on 600 Clean All-Trusted Themes**: Blind Phylogenetic Graft Energy (`GraftE`) catches silent chain-swappers (`AUC = 0.985`, **95.4% recall @ 5% FPR at `k=1`, 100.0% at `k=3`**), same-CL divers (`AUC = 0.957`, **78.1% at `k=1`, 99.0% at `k=3`** — whereas `Noise/oracle_bpw` gets `AUC = 0.190`!), and early-book thieves (`AUC = 0.973`, **99.9% at `k=3`**), while ignoring 35% bad-memory paraphrasers (`0.8%` FPR at `k=1`, caught by `Noise` `AUC = 0.804`)!
  - **Real Open Corpus (`78,268` witnesses, 5,181 themes)**: Within exact `(Theme x same LCA)` cells (`min_h1 >= 2`), narrators below LCA follow the exact monotonic order (`Matruk +0.0091`, `Accused +0.0056`, `Weak/Unk +0.0023`, `Trusted -0.0011`) — **but the magnitude (+0.006 to +0.009) is <3% of planted silent chain-swapping (+0.35–0.45)**, while `Noise_FE` (`+0.0198`) is 3× stronger (split-half narrator reliability `Noise rho = +0.2535, p = 1.2e-25`, narrator `k>=20` AUC = `0.692` vs `GraftE rho = +0.0955`). Solves the pilot mystery: our test CAN catch silent chain-swappers in 3 reports, and accused narrators on shared themes are NOT predominantly clean silent chain-swappers.

- **Probe T4 (`probe_t4_horizon_map.py`) — EKPS–Potts Information Horizon Map (15,570 Open Themes x 4 Pre-100 Models) + Companion Post-Mortem**:
  - Above EKPS `SNR >= 0.50` across Models `A(8%) / B(12%) / C(20%) / D(30%)`: `140 AH: 67.7% / 65.8% / 64.1% / 62.4%` (insensitive!); `100 AH: 49.8% / 41.6% / 30.5% / 18.8%`; `70 AH: 33.3% / 25.1% / 15.9% / 9.4%`; `30 AH: 34.8% / 24.5% / 14.4% / 7.7%`. Potts `P_ge2 >= 0.50` (words surviving on >=2 independent branches): `140 AH: 23–26%`, `100 AH: 8–16%`, `70 AH: 6–11%`, `30 AH: 9–17%`.
  - Validated on early LCAs (`60–125 AH`): behind horizon (`Potts < 0.25`) = `37.3% [27.3–47.6%]` (noise!) vs above horizon (`>= 0.55`) = `53.0–54.5% [50.4–55.3%]`.
  - Ising vs Potts physics test: rare high-alphabet words (`Potts`) beat common words (`Ising`) by `+7.09 pts` (`125–160 AH`) and `+5.80 pts` (`160–200 AH`), converging at `60–125 AH` (`+1.14 pts`) due to oral rare-word erosion.
  - **Honest Negative / Lead 2 Companion Post-Mortem**: Companion `SNR(C)` did NOT stratify single-triplet cross-city win rates (`57.1%` vs `58.2%` in `cluster_id`), and equal-length same-cluster pairs (`lrat >= 0.70`) dropped to `55.33% [48.48–62.08%]` (CI includes 50%!). Most of Probe L4's open-split signal lived in unequal-length sub-story framing.

- **Probe T5 (`probe_t5_zero_circularity.py`) — Breaking Critic Circularity (Answer Key & *ʿIlal* among All-Trusted `rank 1–4`)**:
  - *(Note: Part A initially excluded `copy_of >= 0`, raising baseline fail rate to 76% — to re-run on full Answer Key next!)* Even on that non-copy subset strictly among `All-Trusted (rank 1–4)` (`n = 1,308`, 675 themes), chain-blind `oracle_bpw` alone achieved `AUC = 0.5956 [0.5515–0.6414]`, and adding BlindTree+Text to Graph-Only boosted 5-fold GroupKFold GradBoost AUC from `0.6334` to `0.6875` (`Lift = +0.0541 [+0.0176, +0.0987]`).
  - **Part B (*ʿIlal* `ikhtilāf al-thiqāt`, 835 paired all-trusted disputes, 482 open themes)**: Pure graph topology strongly predicts critic preference among 100% all-trusted chains (`chain_count = 65.31% [61.45–69.09%]`, `67.89%` on `other_teacher`; `min_edge_mult = 60.93%`), whereas naive per-version `oracle_bpw` (`47.1%`) and `GraftE` (`53.6% [47.5–59.3%]`) did NOT separate competing trusted versions (next: test direct Teacher-A vs Teacher-B clade placement on `other_teacher`!).

- **Probe T6A & T6B (`probe_t6a_papyri_blind.py`, `probe_t6_papyri_and_supertree.py`) — External Unseen Papyri Blind Placement, Multi-Saying Species Trees, Superconducting *Ṣaḥīfa* Edges & Dark-Matter Scanner**:
  - **100% Teacher-Blind Placement of Unseen Papyri & Booklets (`n = 877` open reports, 559 themes)**:
    - All sheets: **Top-1 Teacher Hit = `46.6% [42.5–50.9%]`** vs random `18.1%` (**2.58× lift**), **Teacher Pair AUC = `69.3% [67.2–71.5%]`**, **Quartet = `56.9%`**, and **Exact Student Sub-Clade AUC (strictly inside same teacher!) = `73.9% [67.4–80.2%]`** (`n = 118`, 101 themes)!
    - **Real Physical Papyri ONLY (`n = 20` open reports, 20 themes)**: **Top-1 Teacher Hit = `50.0% [25.0–70.0%]`** vs random `16.6%` (**3.02× lift**; Chicago `oi17627` `62.5%`, `oi17628` `66.7%`, `oi17632` `100.0%`, Exact Student Sub-Clade AUC `100%` on `n = 3`!).
  - **Multi-Saying Sibling-Student Species Tree**: #1 blind sibling clade in all of early Islam (zero direct link in `narrator_links`) is **`Shuʿayb b. Abī Ḥamza (d. 162) <-> ʿUqayl b. Khālid (d. 144)` under al-Zuhrī (`n = 33` sayings, `z = -0.964, t = -5.46`)** — historically al-Zuhrī's two famous Umayyad court written-archive scribes!
  - **Superconducting *Ṣaḥīfa* Edge Detector (`100–195 AH`)**: Split-half reliability across strictly disjoint even/odd themes = **`rho = +0.3566 (p = 4.02e-15, n = 456 edges)`**! Top superconducting edges recover famous historical written recensions (`al-Zuhrī -> Shuʿayb` `t=-5.00`, `Ibn Isḥāq -> Ibrāhīm b. Saʿd` `t=-5.19`, `al-ʿAlāʾ -> Ismāʿīl b. Jaʿfar` `t=-5.59`, `Ibn Lahīʿa -> Qutayba` `t=-4.81`, `Nāfiʿ -> Juwayriya` `t=-3.97`), while noisiest edges hit `al-Zuhrī -> Ibn Isḥāq` (`t=+4.84`) and `Ḥammād b. Salama` (`t=+4.89`). *(Need hop-count kill-test next!)*
  - **Global Dark-Matter Unlinked Early-Teacher Scanner**: Out of 80 unlinked early-teacher pairs (`>=12` open themes), **#1 in the entire corpus (`t = -4.97`, `n = 41` themes) is `Jābir b. Zayd (Basra) <-> al-Aʿraj (Medina)`** — blindly rediscovering the *Musnad al-Rabīʿ* ↔ *Muwaṭṭaʾ* breach without looking for either book! Every other unlinked early-teacher pair in the Sunni corpus sits at `|t| < 2.25` (null).
