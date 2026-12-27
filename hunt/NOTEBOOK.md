# Open Hunt — Lab Notebook

Chronological log of every idea, test, measurement, flop, and vault check.
Vault rule: themes with `zlib.crc32(str(group_id).encode()) % 5 == 0` are strictly locked (4,078 themes; 109,459 chains) until a pre-committed test is logged and executed once.

## Setup & Data Verification
- Worktree created off `origin/main` (`0146ffc`) on branch `open-hunt`.
- Verified exact vault split: open = 16,667 themes (467,561 chains, 339,567 dated word-bearing texts, 11,861,269 words, 180,653 vocab); vault = 4,078 themes (109,459 chains) — strictly locked via `hunt/lib/vault.py`.
- Extracted 24 unseen papyri & early booklets from `origin/lost-teachers` (`labels/lost_teachers/sheets/`) to `hunt/local/papyri/` for external validation.

## Exact Lossless Scoreboard Compressor (All 339,567 dated open texts, 11,861,269 words, causal strict book-year order, 100% round-trip decode verified)
- **Scoreboard v1** (`hunt/compressor/scoreboard.cpp`, greedy cursor + stock-sub + bigram + Fenwick unigram + causal UTF-8):
  - `lm` = 11.5374 bpw (17.11 MB), `theme_typical` = 10.5470, `shuf_chain` = 10.5100, `real_chain` = 9.1626, `real_chain_phylo` = 8.9848, `oracle_best` = 7.5472, `hybrid_chain_ghost` = 7.5282. All 7 PASS exact word-for-word decode.
  - Diagnosis of v1 bug: `compare_chains` broke on `ref_comp` without checking teacher match above compiler, causing false book-copy mismatches (67% ghost rate on book-copies).
- **Scoreboard v2** (`hunt/compressor/scoreboard_v2.cpp`, suffix-aware LCA + exact banded DP edit-script + Arabic clitic morphology + phylogenetic local lexicon):
  - `lm` = 11.2555 bpw (16.69 MB), `theme_typical` = 10.3159, `shuf_chain` = 10.2917, `real_chain` = 8.1626 (-1.00 bpw / -1.48 MB vs v1!), `real_chain_phylo` = 8.0910, `oracle_best` = 7.4597, `hybrid_chain_ghost` = 7.4172. All 7 PASS exact word-for-word decode.
  - Real chains save **2.201 bpw (3.26 MB)** over shuffled chains; multi-branch phylo saves +0.072 bpw over 1-ref.
  - Clean ghost dissection (Probe E3): 59.8% of strong v2 ghosts were length-abridgement mismatches (`cref_lrat < 0.65`); among comparable-length (`cref_lrat >= 0.75`) non-copy texts, 9.93% (10,547 / 106,210) are true equal-length ghosts (>=2.0 bpw).

## Probes & Flops (Strictly 80% Open Split)
- **Probe A (`probe_a_freeze.py`, 366,847 strictly oral pairs grouped by `(group_id, companion)` — zero wording clusters)**:
  - Confirmed the Freeze with zero model: for LCA 100–150 AH, books <=261 (5.39 hops) have `sim_u=0.470` vs books 461–650 (13.04 hops!) `sim_u=0.465`.
  - **Natural Experiment (*ʿUlūw* vs *Nuzūl*)**: holding exact `(Theme, LCA, 30y Book Era)` fixed, extra hand-overs cost `+3.60%/hop` (SE 1.07%) for LCA 100–150 and **`+8.27%/hop`** (SE 1.67%, z=5.0) for LCA 150–200, dropping to `+2.63%` (NS) for LCA 200–250.
  - **FLOP — Zipfian book-time regularization**: early vs late books (dy>=30) had 49.0%–49.9% early-rarer (pure 50/50 noise).
  - **Lead — Egypt/Syria early freeze**: Egypt had raw `sim_u=0.616` (140–170) & `0.681` (170–200) vs Medina `0.508`/`0.601`.
- **Probe B & H (`probe_b_tomography.py`, `probe_h_narrator_tomography.py` — Seismic Tomography on 337,648–346,339 strictly oral rays)**:
  - **MAJOR FIND — Exact Within-Theme FE Edge Cooling Law $\kappa(t)$**: edge-level deconvolution removes all pre-100 jumpiness AND all post-300 theme-selection artifacts! Within-theme FE `-ln(Dice)` (equal-len, n=124,228, 5,467 themes): **60–100: +13.91%**, **100–120: +11.98%**, **120–140: +10.60%**, **140–160: +8.12%**, **160–180: +5.88%**, **180–200: +3.15%**, **200–220: +1.95%**, **220–240: +0.95%**, **240–260: −0.16% (ZERO!)**, **260–300: +0.18%**, **300–360: −0.01% (ZERO!)**. Exact freeze hits at **240 AH**, NOT 200 AH!
  - Solved the "26% late-LCA floor": over half is abridgement (`LenRatio=0.80`, `Containment=0.848`); equal-len pairs at LCA 260–400 reach `Dice=0.870` (`P>=0.90 = 49%`).
  - **Egypt kill-test**: raw +0.10 gap shrinks to `+0.0183 (±0.0056)` under within-theme+25y-era FE (`+0.0141` without al-Layth), still real (+0.033 vs Mecca) but modest after era/theme controls.
  - **FLOP — Two-Phase Bimodality peak**: Variance at fixed hops (4–6, equal-len) shrinks monotonically (`0.0536 -> 0.0158`), no susceptibility peak or bimodality (`BC < 0.52`). Supports gradual/mixed transition rather than sharp bimodal split.
  - **Narrator Tomography**: Individual narrator excess drift $\hat{\kappa}_r$ has modest but highly significant split-half reliability across disjoint themes ($\rho=0.156, p=4.8\times 10^{-12}$, n=1,933); `has_ikhtilat=1` narrators show `+0.0157 (±0.0072)` higher personal drift.
- **Probe C & E/E2 (`probe_c_abba_baba.py`, `probe_e_deep_dissect.py`, `probe_e2_bleed_killtest.py` — Patterson's ABBA-BABA & *Tadlīs*/*ʿAn*)**:
  - **FLOP — Cross-book ABBA-BABA on diving chains**: `H0_random` D=-0.015 (Z=-0.64), `H1_sahihayn` D=+0.063 (Z=+0.81), `H2_causal_time` D=-0.056 (Z=-1.72), `H4_same_city` D=-0.003 (Z=-0.04). No detectable cross-book horizontal transfer around common links!
  - **FLOP — Within-narrator *Tadlīs* × *ʿAn***: `mudallis` (n=35) `an - haddathana` = `-0.049 ± 0.384` (NS); non-mudallis (n=748) = `+0.088 ± 0.108` (NS).
  - **KILLED ARTIFACT — Same-book adjacent bleed (`H3_same_book`)**: Initially exploded to `D=+0.315 (Z=+8.56)` on `dno<=2` when `kind='partial'` was included! Kill-test (`probe_e2_bleed_killtest.py`) requiring `kind='full'` + `hadith_id` disjoint + no `ref_family` collapsed `dno==1` to `D=+0.059 (Z=+1.22)` — it was shared omission patterns in partial commentary excerpts (e.g., al-Ṭaḥāwī)! Glad we killed it in 4 minutes!
- **Probe D (`probe_d_horizon.py` — EKPS 2000 Information Horizon)**:
  - Computed exact electrical-network SNR(u) across 15,465 open themes: median SNR = 0.545 (Companions), 0.641 (70–109 AH), 0.740 (110–139), 0.833 (140–174), 0.899 (175–209).
  - Cross-city Companion signal: SNR<0.40 gives 52.8% by theme (n=147 themes, noise); SNR 0.70–0.82 gives 61.3% by theme (n=795 themes). Needs same-cluster control to rule out multi-story theme confounding!
- **Probe F (`probe_f_memory.py` — Psycholinguistics of 18,000 aligned equal-len pairs & 10,601 Answer-Key parent->child pairs)**:
  - **MAJOR FIND — Glass Transition of the Lexicon**: In oral era (100–160), Quranic words (`77.0%`) and legal modals (`76.4%`) survive ~31 pts better than rare words (`freq<50`: `46.0%`); after freeze (210–350), rare words jump by **`+27.6 pts`** (`-> 73.6%`) vs `+11.3 pts` for legal modals!
  - **MAJOR FIND — Serial Position Curve Shape Flip**: Oral era (100–160) is **inverted-U** (peaking in middle D05–D06 `61.2%` vs start D01 `58.9%` — likely Companion frame vs Prophetic quote!), while Frozen era (210–350) is **monotonically decaying** (`83.6% -> 79.1%`, -4.5 pts start-to-end!).
  - **FLOP — Eyeskip (Homoeoteleuton)**: ratio `0.90x–0.98x` (no excess drop between repeated words!).
  - **FLOP — Rhyme/parallelism (`sajʿ`)**: raw survival lower in high-rhyme because high-rhyme texts were 2.2× longer (34.7w vs 15.7w); needs length-controlled test!
  - **SURPRISE on Answer Key**: 1-to-1 substitutions go `common -> rare` 55.5% vs `rare -> common` 44.5% (entropy drift into rarer/cliticized forms).
- **Probe G (`probe_g_ghost_xray.py` — Noise vs Theft Decomposition)**:
  - **SURPRISE**: Chains with Accused Liars (`n=10,559`) have **+1.27 bpw higher `oracle_bpw` (Textual Noise)** than Trusted chains (`6.30` vs `4.80`, within-theme FE `+0.984` vs `-0.285`, Z>22), NOT mainly higher ghost surplus — while Unknown (`majhūl`) chains have LOWER `oracle_bpw` (`FE=-0.391`) and HIGHEST ghost surplus (`FE+LCA=+0.044`). Needs book-era/length confounder check!
  - **Top Ghost-Carrier Books**: #1 `Taghlīq al-taʿlīq` (64.6%, commentary on Bukhārī's taʿlīqāt), **#2 `Musnad al-Rabīʿ b. Ḥabīb` (Ibāḍī, book 56: 24.2% true ghosts, +1.25 bpw!!)**.
- **Probe I (`probe_i_firewall_geo.py` — Sectarian Firewall & Geo-Topology)**:
  - **BLOCKBUSTER FIND — The Ibāḍī Firewall Breach (*Musnad al-Rabīʿ*, book 56)**: Despite claiming exclusively Basran Ibāḍī chains (`al-Rabīʿ d.170 <- Abū ʿUbayda <- Jābir b. Zayd d.93`), *Musnad al-Rabīʿ* matches **Mālik's *Muwaṭṭaʾ* (d. 179, Medina)** at mean Dice **`0.624`** (`P>=0.80 = 28.4%`, n=261) vs **`0.31–0.41`** (`P>=0.80 = 2.1%–4.3%`) for Basran al-Ṭayālisī (`0.358`), ʿAbd al-Razzāq (`0.366`), Ibn Abī Shayba (`0.386`), Bukhārī (`0.390`), and Muslim (`0.401`)!! Yaḥyā al-Laythī's Maghribī recension (book 8) alone wins 20.3% of all closest matches across 424 Sunni books (al-Warjalānī, who arranged *Musnad al-Rabīʿ* in 570 AH, lived in Algeria/Maghrib!). Counter-control *Musnad Zayd* (Zaydī, book 55) shows ZERO *Muwaṭṭaʾ* pull (`0.230`, `P>=0.80 = 0.0%`).
  - **Answer-Key Topology**: Failing citations have 1.84× more hapax edges (`<=2` corpus links: `13.0%` vs `7.1%`; even among all-trusted chains `4.86%` vs `3.25%`) and 2.0× more chronologically impossible gaps (`3.27%` vs `1.66%`).

## Deep-Dive Probes J–N, Scoreboard v3, and Pre-Registered Vault Opening #1
- **Probe J & J2 (`probe_j_ibadi_forensics.py`, `probe_j2_rabi_zeromalik.py`)**:
  - **BLOCKBUSTER FIND**: *Musnad al-Rabīʿ* (book 56, Ibāḍī) vs 3 *Muwaṭṭaʾ* recensions (`n=212` shared): Abū Muṣʿab (book 26) `0.5924`, Yaḥyā al-Laythī (book 8) `0.5677`, al-Shaybānī (book 25, Iraq) `0.4639` (Yaḥyā vs al-Shaybānī exclusive-word `D=+0.465, Z=+5.18`).
  - Patterson's ABBA–BABA on aligned sites: `(((Bukhārī/Muslim, Muwaṭṭaʾ), Musnad al-Rabīʿ), Early Non-Mālik)` gave `ABBA=100, BABA=42, D=+0.4085 ± 0.1149 (Z=+3.56)`.
  - **Chromosome Painting cliff at #750**: Core Parts I–II (`no 1–750`, peaking `no 201–600`: 71–76% overlap, `Dice=0.606–0.651`, 24–33% `≥0.80`) carry `al-Rabīʿ ← Muslim b. Ayman (Abū ʿUbayda) ← Jābir b. Zayd` (0 Mālik chains; 25% even swap the Companion!); Appendix Part III (`no 751–900`) drops to 9.6% overlap, `Dice=0.177`, **0.0% `≥0.80`**.
  - **Zero-Mālik-Chain Head-to-Head**: Mālik alone beats max over all 424 non-Mālik books combined on **45.3%** (`148/327`) of *Musnad al-Rabīʿ* texts vs **0.6%** for Basran control *al-Ṭayālisī*. 12 smoking-gun passages match *Muwaṭṭaʾ* at `≥0.85` while every non-Mālik chain in 424 books is `≤0.65`.
- **Probe K (`probe_k_glass_papyri.py`)**:
  - **Prophetic Quote vs Companion Frame** (`n=49,568` paired rays): `quoted` containment beats `frame` by `+5.2` to `+6.6` pts in 100–175 AH, shrinking to `+1.6–2.1` pts after 200 AH.
  - **External Freeze Validation on 24 Unseen Papyri & Booklets** (`830` unseen reports, `12,001` strictly oral corpus witnesses): `150–261` (`2.07` hops) `Dice=0.383, Cont=0.523` vs `461–800` (`5.81` hops, `+3.74` extra hand-overs!) `Dice=0.375, Cont=0.503` (flat!). Physical Chicago/Vienna papyri alone (`n=376`): Cont FE `−0.0032` (`2.76` hops) → `−0.0064` (`6.78` hops).
  - **Accused-Liar Confounder Kill-Test**: inside matched `(Theme × 50y Book Era × Length Bin)` cells (`n=60,812`), chain-blind `oracle_bpw` is `−0.2567 ± 0.0325` (Trusted) vs `+0.8042 ± 0.1053` (Accused Liar) — gap **`+1.0609 bpw (Z=+19.5)`**!
- **Probe L, L2, L3, L4 (`probe_l*_companion*.py`)**:
  - Fixed pooling asymmetry caught by L2 shuffled null (`36.8%` → exact `50.1%` null in L3).
  - Open-split Same-City Opponent Torture Test (`cluster_id`, cross-city, strictly node-disjoint & book-disjoint): `59.68% ± 2.84% (Z=+6.67, 644 themes)` vs shuffled `48.83%`; multi-student Successors `76.58% (Z=+4.94)`.
- **Probe M (`probe_m_learned_reteller.py`)**:
  - Learned empirical reteller (`11,639` Arabic words substitution table) confirmed modern smoothing (`World C/D`) forces rising similarity to Bukhārī (`0.74→0.92`) while still losing similarity to unseen papyri (`−0.079`), ruling out fake-freeze smoothing.
  - Calibrated *Musnad al-Rabīʿ* *Muwaṭṭaʾ* admixture fraction at **`α ≈ 50–60%`** among shared themes (vs `α = 0%` for Basran *al-Ṭayālisī*).
- **Probe N (`probe_n_redteam_all.py`)**:
  - Anti-World-D check (`n=24,213` oral pairs vs *Ṣaḥīḥayn*): flat (`0.4946` at 180–261 vs `0.4955` at 461–800).
  - Saying-weighted No-Six-Books No-Quoting FE Tomography (`n=61,272`, 4,670 themes): strictly monotonic `11.95% → 11.10% → 10.44% → 8.45% → 6.20% → 3.81% → 2.28% → 1.19% → 0.81% → −0.17%`.
  - All-168-books non-Mālik scan: *Musnad al-Rabīʿ* is **#1 outlier (`0.6087`, `28.9%` `≥0.80`)** vs corpus median `0.298` (`3.1%`).
- **Scoreboard v3 (`hunt/compressor/scoreboard_v3.cpp`, 59,188 bytes raw / 13,460 bytes gzipped source, 100% lossless verified)**:
  - Open (`339,567` texts, `11.86M` words): `lm=9.8407`, `theme_typical=8.9483`, `shuf_chain=8.3943`, `real_chain=6.4480`, **`real_chain_phylo=5.9957`** (beats `oracle_best=6.1034` by 160 KB!), `hybrid_chain_ghost=5.9781` (ghost gap shrinks to `0.0175 bpw = 0.29%`!).
- **PRE-REGISTERED VAULT OPENING #1 (`hunt/vault_verify.py`, commit `c26a507`, `4,078` locked themes, run ONCE)**:
  - **Claim 1 (Ibāḍī Firewall Breach): `SURVIVED`** — `#1` of 147 non-Mālik Vault books (`Dice=0.5987`, `P≥0.80=34.4%`, `n=93` vs median `0.3387`); Mālik wins **52.3%** (`46/88`) vs all 424 non-Mālik books combined (vs **0.0%** `0/189` for Basran *al-Ṭayālisī*); Core `0.6109` (`68.7%` overlap) vs Appendix `0.2332` (`14.3%`); Zaydī *Musnad Zayd* `0.2089`, `0.0%` `≥0.80`.
  - **Claim 2 (30–90 AH Cross-City Same-Cluster Companion Signal): `FALSIFIED`** — Same-City Opponent collapsed to **`50.35% ± 5.56% (Z=+0.12)`** across 176 Vault themes (retired from headline finds!); Pure `group_id` Macro-Region Opponent stayed positive at `57.74% ± 4.39% (Z=+3.46)` vs null `51.82%`.
  - **Claim 3 (Seismic Tomography, Lexicon Glass & Accused-Liar Surprise): 3 of 4 sub-checks `PASS`** — Vault FE Tomography (`n=80,465`): `10.98% → 8.44% → 6.26% → 3.14% → 0.91% (200–240) → 0.03% (240–360, EXACT ZERO!)`; Rare-word glass jump `+34.3` vs `+12.0` pts; Vault Scoreboard v3 (`80,582` texts, `2.77M` words, 100% PASS): `real_chain_phylo=6.2530` beats `oracle_best=6.3494`; Vault Accused-Liar chain-blind surprise gap **`+1.1293 ± 0.1351 bpw (Z=+16.38)`** (`n=11,379` trusted vs `1,937` liar). Quoted-vs-Frame shrank 47.1% (`+5.97 → +3.16 pts`), missing the 50% cutoff by 0.175 pts.
