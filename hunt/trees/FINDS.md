# Finds — Throw the Chains Away

Three quantitative finds from throwing the chains (*isnāds*) away and reconstructing phylogenetic trees, species matrices, and ancestral-word invariants purely from the Arabic texts of the `itibar` corpus (577,020 chains, 49,844 people, 425 books).

All exploratory work, distance metrics, kill-tests, and supervised models were built strictly on the **80% open split** (`16,216` word-bearing open themes; `333,736` rows) and tested **once** out-of-sample on the **locked 20% vault** (`zlib.crc32(str(group_id).encode()) % 5 == 0`; `3,980` word-bearing vault themes; `79,252` rows) after pre-registering falsification gates in [VAULT_LOG.md](VAULT_LOG.md) (commit `e7938b9`). All three pre-registered claims **SURVIVED** the locked vault.

Every confidence interval below is computed by **whole-theme (`group_id`) cluster bootstrap** (`B = 1,000` resamples), never assuming pairs or quartets inside the same saying are independent. We explicitly distinguish counted observations from model outputs. Nothing here calls any hadith authentic, weak, or fabricated, and we never rate Companions; we measure how texts and chains move.

![Front-Page Tanglegram: Words Tree vs Chains Tree](figures/fig0_frontpage_words_vs_names.png)

---

## Find 1: Strands Bypassing Common Links (Including Lone Single-Strand "Dives") Carry Exclusive Pre-Common-Link Ancestral Wording — 2.3× More Than a Third Student of the Common Link

> **One sentence an expert would argue with:** Holding two direct students `(S1, S2)` of a Common Link `C` and an independent different-Companion outgroup `O` identically fixed, chains that bypass `C` — including uncorroborated single strands (*ghawṣ* / "dives") — carry **2.3× more** exclusive ancestral words from `O \ (S1 ∪ S2)` than an actual third student `S3` of `C`, surviving simultaneous length-handicapping, causal date ordering, cross-city separation, anti-copying filters, 2-outgroup consensus (`O1 ∩ O2`), and the locked 20% vault — refuting universal Common-Link diving from al-Zuhrī (d. 124 AH) onward.

![Find 1: Pre-Common-Link Ancestral Word Retention](figures/fig1_diving_ancestral_retention.png)

### The Trap We Caught First (Why Naive Quartets Fail)
A naive outgroup quartet test `((S1, S2) | (D, O))` looks decisive at first glance (`71.1%` outside CL for real bypasses vs `17.9%` for a planted student-level dive), **but our red-team killed it in `probe_t2b_diving_killtest.py`**: taking an actual 3rd student `S3` of the Common Link and corrupting 50% of its words (simulating a heavily paraphrased Common-Link dive) triggers **Long-Branch Attraction** and fakes **`77.4%`** outside-CL quartet placement — virtually indistinguishable from real deep bypasses (`77.8%`).

### The Noise-Immune Invariant (Counted on 80% Open Split, Confirmed on Locked 20% Vault)
Holding the exact same `(S1, S2, O)` fixed (two direct students of Common Link `C`, plus a book- and compiler-disjoint outgroup `O` from a *different* Companion in the same `group_id`), count exclusive content words (`IDF >= 2.5`) in `O \ (S1 ∪ S2)` carried by test witness `X` (`probe_t2b_diving_killtest.py`, `probe_t2c_paired_killtest.py`, `probe_t7_diving_anatomy_and_sahifa_killtest.py`):

1. **Calibration controls on the exact same Common Links (`n = 26,326` quartets, `2,080` open themes):**
   - **Clean CL-level dive** (actual 3rd student `S3` of `C`, `n = 3,995`): **`0.56`** exclusive `O \ (S1 ∪ S2)` words/quartet.
   - **Noisy CL-level dive (`S3 + 30%` word corruption)**: drops to **`0.42`** words/quartet.
   - **Extreme paraphrased CL-dive (`S3 + 50%` corruption)**: drops to **`0.31`** words/quartet.
   - **Planted student-level dive (2nd book of `S1`, `n = 2,310`)**: drops to **`0.33`** words/quartet.
   - **Real shallow bypass** (meets `C`'s direct teacher 1 hop above `C`, `n = 6,835`): jumps **2.05×** to **`1.14`** words/quartet.
   - **Real deep bypass** (meets `C` only at the Companion, `n = 5,196`): jumps **2.86×** to **`1.60`** words/quartet.
   - *Key property:* Adding noise, paraphrasing, or diving **strictly lowers** this metric; it cannot be faked by Long-Branch Attraction.
2. **Paired `(S1, S2, S3, D, O)` Kill-Tests (`n = 11,890` paired open quintuples, `2,051` themes; theme-clustered 95% CIs):**

   | Kill-Test Subset (exact same `(S1, S2, O)` for `D` and `S3`) | Open `n` (themes) | Length-Norm Rate Diff `D − S3` | Decisive Win `D > S3` | **Locked 20% Vault** (`n`, themes) |
   |---|---:|---:|---:|---|
   | **All paired quintuples** | 11,890 (2,051) | **+3.34 pts** `[+3.09, +3.60]` | **75.6%** `[73.9–77.3%]` | **+3.16 pts** `[+2.62,+3.69]` \| **72.9%** (`2,751`, 523 th) |
   | **Length-disadvantaged (`len(D) <= len(S3)`)** | 6,313 (1,690) | **+3.43 pts** `[+3.12, +3.75]` | **64.7%** `[62.3–67.2%]` | — |
   | **Anti-copy-from-O (`Dice(D,O) < 0.35`)** | 8,965 (1,711) | **+1.98 pts** `[+1.78, +2.21]` | **72.6%** `[70.6–74.4%]` | — |
   | **Causal book date (`book_year(D) < book_year(O)`)** | 7,923 (1,755) | **+3.34 pts** `[+3.04, +3.64]` | **76.2%** `[74.3–78.1%]` | — |
   | **5-Way Nuclear Combined** (`len(D)<=len(S3)`, `d_by<o_by`, `diff_city`, `Dice<0.45`) | 2,411 (928) | **+2.43 pts** `[+2.03, +2.81]` | **62.4%** `[58.6–66.2%]` | **+2.27 pts** `[+1.43,+3.15]` \| **64.2%** (`461`, 216 th) |
   | **Lone Single-Strand ("Dive" / *ghawṣ*)** (`len(D)<=len(S3)`, `Dice<0.50`) | 987 (660) | **+2.64 pts** `[+1.99, +3.35]` | **58.4%** `[54.0–63.0%]` | **+2.07 pts** `[+1.04,+3.18]` \| **59.5%** (`235`, 161 th) |
   | **2-Outgroup Consensus `O1 ∩ O2`** (`lrat>=0.85`, `maxDice<0.45`) | 2,263 (705) | **+0.85 pts** | **74.4%** `[69.8–78.8%]` | **+0.60 pts** `[+0.03,+1.14]` \| **71.0%** (`245`, 130 th) |

   - On the 5-way nuclear test, restricting strictly to **ultra-rare words (`IDF >= 5.5`)** still yields `+0.143 [+0.084, +0.199]` excess rare ancestral words per quartet.
   - **Mixture calibration against a 3rd independent Companion `O2` (`n = 10,086`, modeled ratio `(rate(D)-rate(S3))/(rate(O2)-rate(S3))`):** `rate(S3) = 2.06%`, `rate(D) = 5.37%`, `rate(O2) = 8.10%` → **54.8%** overall (**81.2%** for deep Companion-level bypasses, **35.4%** for 1-hop shallow bypasses, and **60.0%** for lone single-strand bypasses vs **53.7%** for corroborated bypasses).
3. **Matched-Length Era Staircase (`0.85 <= lrat <= 1.15`, `Dice(D, O) < 0.50`) & Individual Great Common-Link Audit (`probe_t7_diving_anatomy_and_sahifa_killtest.py`, counted):**
   - `CL 70–115 AH` (`n = 129`, 87 th): `46.6% [30.9–62.3%]` (null — zero pre-CL stem!).
   - `CL 115–135 AH` (`n = 454`, 268 th): **`63.0% [55.2–70.2%]`** (`+1.14 pts [+0.48, +1.83]`).
   - `CL 135–155 AH` (`n = 684`, 374 th): **`65.2% [58.3–71.9%]`** → `155–175 AH`: **`72.5%`** → `175–200 AH`: **`76.5%`** → `200–240 AH`: **`82.0% [77.6–86.3%]`**.
   - **Individual Common Links (`Dice(D, O) < 0.50`):** 14 of the top 15 most-bypassed Common Links show strictly positive pre-CL ancestral retention — including **al-Zuhrī (d. 124: `64.6% [55.4–73.6%]`, `+2.12 pts`, 139 th)**, **Hishām b. ʿUrwa (d. 145: `66.1%`)**, **al-Aʿmash (d. 148: `69.0%`)**, **Shuʿba (d. 160: `71.9%`, 271 th)**, **Sufyān al-Thawrī (d. 161: `70.6%`)**, **Ḥammād b. Salama (d. 167: `74.6%`)**, **al-Layth (d. 175: `86.7%`)**, **Ibn ʿUyayna (d. 198: `80.6%`, 260 th)**, **Wakīʿ (d. 196: `85.6%`)**, and **Qutayba (d. 240: `90.7%`)**. Only **Nāfiʿ (d. 116: `51.4% [37.0–67.3%]`, 65 th)** sits at 50%, matching his 1-hop-below-Companion position.

### How We Tried to Kill It & Prior Scholarship
- **Kill-tests passed:** Defeated Long-Branch Attraction (`NOISY30`/`NOISY50` controls), text-length confounding (`len(D) <= len(S3)`), copying directly from `O` (`Dice < 0.35`, `book_year(D) < book_year(O)`, `diff_city`, and 2-outgroup consensus `O1 ∩ O2`), and stock-word homoplasy (`IDF >= 5.5`). All four pre-registered criteria **SURVIVED** on the locked 20% Vault (`VAULT_LOG.md`).
- **Prior scholarship:** G. H. A. Juynboll (*Encyclopedia of Canonical Ḥadīth*, 2007) treated single strands bypassing Common Links as late "dives" (*ghawṣ*) invented from the CL; Harald Motzki (*isnād-cum-matn* analysis) and Hiroyuki Yanagihashi (*Reconstructing the Variant Generation Process of Hadith*, 2023) argued qualitatively and on targeted case studies that many bypassing strands preserve genuinely independent earlier transmission. Our noise-immune `O \ (S1 ∪ S2)` invariant scales this test to 14,641 paired quintuples across 2,574 open+vault themes and shows that lone single strands carry the same pre-CL ancestral wording as corroborated branches.

### Strongest Replies
- **Traditional scholar's strongest reply:** This provides a rigorous, chain-blind mathematical vindication of *mutābaʿāt* and *shawāhid* (independent corroborating lines): bypassing strands — even single-strand *gharīb* lines — preserve pre-Common-Link wording shared with independent Companion lines that the Common Link's own circle lost or altered, confirming that great teachers from al-Zuhrī (d. 124) onward were collectors and transmitters of older reports, not their inventors.
- **Skeptic's strongest reply:** First, showing that `D` did not copy from `C` does not prove `D`'s specific chain above `C` is historically exact — `D` could have copied from a *third* unrecorded contemporary of `C` (or from an alternative regional redaction circulating around 110–150 AH) rather than from the named Companion. Second, even `~55%` pre-CL independence leaves room for a real minority of shallow 1-hop bypasses (`SharpDive = 7.4%` vs `1.7%` outgroup control in Probe T2A) to be actual dives, and before `115 AH` (such as Nāfiʿ, `51.4%`) pre-CL retention is indistinguishable from noise.

---

## Find 2: Blind Phylogenetic Trees Recover Claimed Chains at 5.1× Chance — Even Across Cities, Down to 80–100 AH, and on Unseen Ancient Papyri & Early Booklets — Framed by a Sensitivity-Mapped EKPS–Potts Horizon

> **One sentence an expert would argue with:** Throwing away every narrator's name, unrooted Neighbor-Joining trees built purely from wording recover **44.1%** of non-trivial claimed chain splits across 9,389 open+vault trees (**5.1×** leaf-permutation chance), survive a strict cross-city geographic kill-test down to 60–125 AH (`52.0%` vs `33.3%`), and place unseen 2nd/3rd-century papyri and early booklets onto the right teacher (**2.3–3.0×** chance) and exact student sub-clade (**73.9%** open; **85.9%** vault) — while exact EKPS–Potts horizon mapping shows that below 100 AH, reconstructibility hinges sharply on the uncertain pre-100 AH loss rate (`19%` to `50%` of sayings).

![Find 2: Blind Trees, Unseen Papyri Placement & EKPS Horizon](figures/fig2_blind_trees_and_papyri.png)

### The Evidence (Counted on Open Split & Locked Vault; Horizon Modeled)
1. **Full Blind Neighbor-Joining Trees (`n >= 5` independent compilers, zero `cluster_id` grouping, `probe_t1_blind_trees.py` & `vault_verify.py`, counted):**
   - **Open split (`7,557` trees across `4,389` themes):** Exact non-trivial bipartition recall (`1 - nRF`) = **`44.05% [43.14–45.00%]`** vs leaf-permutation null `8.61%` (**5.12× lift**); full-NJ quartet concordance = **`65.87% [65.18–66.68%]`** (null `33.30%`); Mantel patristic-vs-hop Spearman $\rho = \mathbf{+0.3220\ [+0.3139,\ +0.3300]}$.
   - **Locked 20% Vault (`1,832` trees across `1,082` themes):** Exact bipartition recall = **`44.05% [41.98–45.86%]`** vs null `8.69%` (**5.07× lift**); Mantel $\rho = \mathbf{+0.3444\ [+0.3277,\ +0.3613]}$.
2. **Strict Node-Disjoint Quartets & Cross-City Geographic Kill-Test (`probe_t1_blind_trees.py`, counted):**
   - M3 Hadith-Phylo (IDF unigrams + IDF bigrams + clitic-stripped Arabic stems) beats plain Dice (`68.34% [67.21–69.54%]` vs `66.75%`, `n = 24,765`, `1,258` open themes; shuffled null `33.58%`; top clarity third **`90.42% [89.25–91.54%]`**; M3 also beat aligned-site Hamming `64.75%` vs `61.64%` in Probe T9).
   - **By LCA teacher death year (open, theme-clustered 95% CIs):** `60–80 AH: 44.70% [35.57–54.75%]` (60 th) → **`80–100 AH: 50.44% [46.17–54.94%]`** (212 th) → `100–125: 53.65%` → `125–150: 62.88%` → `150–175: 77.10%` → `175–200: 82.61%` → `200–250: 87.27%`.
   - **Cross-City Geographic Kill-Test** (chain-joined pair from *different* cities, unjoined opponent from the *same* city): **`67.84% [66.25–69.27%]`** open (`n = 9,235`, 1,148 th; **`51.97% [49.05–54.77%]`** at `60–125 AH`, 546 th) and **`65.05% [62.04–68.24%]`** on the locked Vault (`n = 2,163`, 265 th).
3. **External Out-of-Corpus Test — 100% Teacher-Blind Placement of Unseen Physical Papyri & Early Booklets (`probe_t6a_papyri_blind.py` & `vault_verify.py`, counted):**
   - Matching each unseen text to its saying (`group_id`) purely by rare-word overlap (zero teacher info used during lookup!) and placing it blindly among independent corpus witnesses:
     - **Open split (`n = 877` reports, 559 themes):** Top-1 Teacher Hit = **`46.6% [42.5–50.9%]`** vs exact chance `18.1%` (**2.58× lift**), Balanced Teacher Pair AUC = **`69.3% [67.2–71.5%]`** (chance `50%`), Blind Quartet = **`56.9%`** (chance `33.3%`), and **Exact Student Sub-Clade AUC** (strictly inside the same teacher's clade!) = **`73.9% [67.4–80.2%]`** (`n = 118`, 101 th).
     - **Locked 20% Vault (`n = 189` reports, 132 themes):** Top-1 Teacher Hit = **`56.6% [48.1–66.0%]`** vs chance `24.9%` (**2.27× lift**), Teacher Pair AUC = **`72.2% [68.4–75.8%]`**, **Exact Student Sub-Clade AUC = `85.9% [78.6–93.5%]`** (`n = 26`, 24 th).
     - **Real physical papyri alone** (Chicago/Vienna 2nd–3rd c. AH papyri): `20` matched open reports (`Top-1 = 50.0%` vs `16.6%` chance = **3.02× lift**; Chicago `oi17627` `62.5%`, `oi17628` `66.7%`, `oi17632` `100.0%`, `StudentAUC = 100%` on `n = 3`) + `5` matched vault reports (`40.0%` vs `30.0%` chance) = **`12/25 = 48.0%`** combined vs `19.3%` weighted chance (**2.49× lift**).
4. **The EKPS–Potts Shannon Information Horizon Map & Theme-Clustered Cooling Curve (`probe_t4_horizon_map.py`, `probe_t9`, modeled):**
   - **Resolving Step Zero's audit** (`B = 500` whole-theme bootstrap across `33,370` equal-length oral rays, `3,449` open themes): word loss genuinely drops `-7.04% [-9.29, -4.97]` from `60–100 AH` (`+16.52% ± 1.03%`) to `140–160 AH` (`+9.44% ± 0.52%`), then `160–180: +7.29%`, `180–200: +3.71%`, `200–220: +0.88% [-0.07, +1.88%]`, hitting statistical zero by **`220–240 AH` (`+0.08% [-0.98, +0.95%]`)**.
   - **Sensitivity of the Information Horizon across 15,570 open sayings** (`% above EKPS SNR >= 0.50` / `% above Potts P_ge2 >= 0.50` across four pre-100 AH loss rates `8% / 12% / 20% / 30%`):
     - `≤ 140 AH`: **`67.7% / 65.8% / 64.1% / 62.4%`** (Potts `26.1% / 24.9% / 23.6% / 23.0%` — nearly insensitive!).
     - `≤ 100 AH`: **`49.8% / 41.6% / 30.5% / 18.8%`** (Potts `15.9% / 14.7% / 12.2% / 8.2%`).
     - `≤ 70 AH`: **`33.3% / 25.1% / 15.9% / 9.4%`** (Potts `11.4% / 10.4% / 8.0% / 5.7%`).
     - `≤ 30 AH` (multi-Companion virtual root): **`34.8% / 24.5% / 14.4% / 7.7%`** (Potts `17.0% / 13.9% / 10.8% / 8.5%`).
   - **Empirical checks of the horizon & honest limits:** On early LCAs (`60–125 AH`), sayings behind the Potts horizon (`P_ge2 < 0.25`) fall to **`37.3% [27.3–47.6%]`** (chance) vs **`53.0–54.5%`** above (`P_ge2 >= 0.55`). Rare high-alphabet words (`Potts`) beat common words (`Ising`) by `+7.1 pts` (`125–160 AH`) and `+5.8 pts` (`160–200 AH`), converging at `60–125 AH` (`+1.1 pts`) because rare words eroded fastest orally. **Honest negative (Lead 2 post-mortem):** Companion EKPS `SNR(C)` did *not* stratify single-triplet cross-city Companion win rates (`57.1%` vs `58.2%`), and equal-length same-cluster pairs (`lrat >= 0.70`) already cross 50% on the open split (`55.3% [48.5–62.1%]`), explaining why the first hunt's Probe L4 collapsed in the vault.

### Strongest Replies
- **Traditional scholar's strongest reply:** Throwing every name away and still recovering 44% of exact chain splits across 9,389 trees (5.1× chance), beating cross-city geography back to 60–125 AH, and placing physical 2nd-century papyri onto the exact claimed teacher and student sub-clade confirms that the *isnād* network tracks real genealogical transmission lineages rather than post-hoc regional inventions.
- **Skeptic's strongest reply:** First, a match between words and chains proves only that texts diverged below the first shared narrator (almost always a 2nd-century teacher); it says nothing about what happened *above* that node. Second, `56%` of chain splits are still missed by blind NJ trees, and the EKPS horizon map shows that under plausible 20–30% pre-100 AH oral loss, **70–92%** of sayings sit mathematically behind an information horizon before 70 AH — where words can neither verify nor refute early chains.

---

## Find 3: Multi-Saying Species Trees Uncover Early Written *Ṣaḥīfa* Archives (Reconstructing al-Zuhrī's Umayyad Court Scribes Blindfolded), While Adversarial Forger-Planting Draws the Sharp Limits of Text-Only Chain Forensics

> **One sentence an expert would argue with:** Pooling dozens of independent sayings into multi-saying species trees uncovers hop-controlled, non-compiler 2nd-century written *ṣaḥīfa* edges that replicate out-of-sample on the locked vault (`rho = +0.215, p = 3.8×10⁻⁴`) — blindly reconstructing al-Zuhrī's Umayyad court archive (`Shuʿayb`, `ʿUqayl`, `Yūnus`, `Ṣāliḥ b. Kaysān`) — whereas planting 5 forger archetypes proves that blind phylogenetic graft energy catches silent chain-swappers at **99–100% recall in 3–5 reports**, yet real critic-accused narrators show **<3%** of a planted swapper's graft signal, and among strictly all-trusted (`rank 1–4`) narrators, graph topology — not text surprise — carries the zero-circularity Answer-Key (`AUC = 0.746` Vault) and *ʿilal* (`67.1%` Vault) signal.

![Find 3: Al-Zuhri Blind Species Tree & Forger-Planting Limits](figures/fig3_sahifa_zuhri_and_forgers.png)

### The Evidence (Counted on Open Split & Locked Vault; Forger Power Curves Modeled by Planting)
1. **Hop-Controlled Superconducting *Ṣaḥīfa* Edges & al-Zuhrī's 10×10 Blind Species Tree (`probe_t6`, `probe_t7`, `vault_verify.py`):**
   - Strictly excluding all book compilers and regressing out downstream hop count, downstream seismic loss, and text length, non-compiler `(Teacher → Student)` fidelity (`100–195 AH`) has split-half reliability **`rho = +0.3572 (p = 5.42×10⁻⁸, n = 219 edges)`** across disjoint even/odd open themes, and replicates cold out-of-sample on the **locked 20% Vault at `rho = +0.2151 (p = 3.80×10⁻⁴, n = 269 edges)`**.
   - **Top hop-controlled non-compiler superconducting edges (`n >= 18` open themes):** `#1 al-Zuhrī → Shuʿayb b. Abī Ḥamza (n=124, t=−5.09)` (Umayyad court scribe), `#2 Ibn Isḥāq → Ibrāhīm b. Saʿd (n=62, t=−5.08)` (written *Sīra*), `#3 al-Zuhrī → ʿUqayl b. Khālid (n=98, t=−4.01)` (extant on Chicago Papyrus OI 17627!), `#4 Nāfiʿ → Juwayriya b. Asmāʾ (n=28, t=−3.86)` (written *ṣaḥīfa*), `#7 Qatāda → Hishām al-Dastuwāʾī (n=83, t=−3.57)`, `#8 Abū al-Zinād → Shuʿayb (n=61, t=−3.38)`, `#10 Nāfiʿ → al-Layth (n=43, t=−3.16)`. Highest-drift edges hit `al-Zuhrī → Ibn Isḥāq (t=+4.73)` and `Hishām b. ʿUrwa → Ḥammād b. Salama (t=+4.58)`.
   - **Al-Zuhrī's (d. 124 AH) 10×10 blind multi-saying NJ tree** cleanly recovers his exact Umayyad court written-archive clade **`(((Yūnus al-Aylī [d.159], ʿUqayl al-Aylī [d.144]), Shuʿayb [d.162]), Ṣāliḥ b. Kaysān [d.145])`** separated from `Mālik`, `Ibn ʿUyayna`, `Maʿmar`, and `Ibrāhīm b. Saʿd` — with `Shuʿayb ↔ ʿUqayl` (`n = 33` open sayings, `t = −5.46`) as the #1 unlinked sibling-student clade in early Islam (replicated on Vault themes: `n = 11`, `mean_z = −0.379`).
   - **Global Dark-Matter Unlinked-Teacher Scan (`probe_t6`, 80 unlinked early-teacher pairs with `>= 12` open themes):** #1 in the entire corpus is **`Jābir b. Zayd (Basra) ↔ al-Aʿraj (Medina)` (`n = 41`, `t = −4.97`)** — independently rediscovering the *Musnad al-Rabīʿ* ↔ *Muwaṭṭaʾ* breach blindfolded! Every other unlinked early-teacher pair sits at `|t| < 2.25` (null).
2. **Adversarial Forger-Planting Lab Resolves the Accused-Narrator Mystery (`probe_t3_forgers_and_integrity.py`):**
   - Planting 5 realistic forger archetypes into `600` clean all-trusted themes (`6,647` honest baseline reports):
     - **Random Chain-Swapper:** `1-rep GraftE AUC = 0.985`, Recall@5%FPR = **`95.4%` (`k=1`), `100.0%` (`k=3`)** (while `Noise` gets `AUC = 0.169`).
     - **Early-Book Thief:** `GraftE AUC = 0.973`, Recall@5%FPR = **`88.2%` (`k=1`), `99.9%` (`k=3`)** (`Noise AUC = 0.109`).
     - **Same-CL Diver:** `GraftE AUC = 0.957`, Recall@5%FPR = **`78.1%` (`k=1`), `99.0%` (`k=3`), `100.0%` (`k=5`)** (`Noise AUC = 0.190`).
     - **Chimeric 50/50 Blender:** `GraftE AUC = 0.843`, Recall@5%FPR = **`93.8%` (`k=5`), `99.9%` (`k=10`)**.
     - **Bad-Memory 35% Paraphraser (TRUE chain):** `GraftE` false alarm = **`0.8%` (`k=1`), `2.1%` (`k=5`)**, cleanly caught by `Noise` (`AUC = 0.804`).
   - **Aiming this 99%-power detector at the real open corpus (`78,268` witnesses, `5,181` themes):** Inside exact `(Theme × same LCA)` cells (`min_h1 >= 2`), narrators strictly below LCA follow the expected order (`Matrūk +0.0091`, `Accused 11–12 +0.0056`, `Weak/Unk +0.0023`, `Trusted −0.0011`), **but `+0.006` to `+0.009` is <3% of a planted silent swapper (`+0.35–0.45`)**, whereas `Noise_FE` (`+0.0198`) is 3× larger (split-half narrator reliability `Noise rho = +0.2535, p = 1.2×10⁻²⁵`, narrator `k>=20` AUC = `0.692`). On shared themes, critic-accused narrators were overwhelmingly noisy/embellishing rather than clean silent chain-swappers.
3. **Zero-Circularity Boundary Strictly Among 100% All-Trusted (`rank 1–4`) Narrators (`probe_t5`, `probe_t8`, `probe_t10`, `vault_verify.py`):**
   - **Surviving-Book Answer Key (Author A's surviving book strictly HIDDEN from all text features to prevent leakage!; non-book-transmitter All-Trusted `rank 1–4` chains):**
     - **Open (`n = 3,274`, 1,086 themes, 5-fold GroupKFold by theme):** Graph-Only GradBoost (`n_studs`, `log_min_mult`, `hapax_cnt`, `imp_gap`) achieves **`AUC = 0.7117 [0.6802–0.7433]`**; Author-Blind Text Noise FE alone is modest (`0.5348 [0.5100–0.5594]`) and adds **zero lift** over Graph-Only (`Lift = −0.0195` GB, `−0.0010` LR).
     - **Locked 20% Vault (`n = 820`, 274 themes):** Open-trained Graph-Only GradBoost achieves **`AUC = 0.7455 [0.6909–0.7991]`**.
   - **Classical *ʿIlal* Disputes (`ikhtilāf al-thiqāt`, BOTH competing chains 100% All-Trusted `rank 1–4`):**
     - Corpus chain count picks the critic-preferred version **`65.31% [61.45–69.09%]`** open (`n = 640` decisive, 381 th; `67.89%` on `other_teacher`) and **`67.12% [58.95–74.24%]`** on the locked Vault (`n = 146`, 92 th).
     - Direct blind Teacher-A vs Teacher-B clade placement (`probe_t8`, `n = 724` open `other_teacher` tests) picks the critic-preferred teacher **`58.70% [51.90–65.97%]`** overall (`65.05%` from preferred witnesses, `51.99%` from rejected witnesses).

### Strongest Replies
- **Traditional scholar's strongest reply:** Blind multi-saying phylogenetics independently corroborates two pillars of classical *ʿilm al-rijāl*: (1) early written *kutub* and *ṣuḥuf* existed well before 160 AH and leave a measurable verbatim signature (`Shuʿayb`, `ʿUqayl`, `Juwayriya`, `Hishām al-Dastuwāʾī`) matching classical rankings of al-Zuhrī's and Qatāda's students; and (2) among trustworthy narrators, classical *ʿilal* critics were systematically tracking real structural corroboration (`67%` out-of-sample), not arbitrary subjectivity.
- **Skeptic's strongest reply:** First, the absence of a large silent-chain-swapping signal among critic-accused narrators (`<3%` of a planted swapper) cuts both ways: either accused narrators mostly fabricated *lone* reports outside shared themes (which a shared-theme graft test never sees), or skillful silent chain-swappers **evaded classical critics too** and are sitting inside the `rank 1–4` pool! Second, the fact that text surprise adds zero lift over graph corroboration on the leakage-free Answer Key among `rank 1–4` chains shows that once a saying is written down, wording alone cannot catch a clean misattribution between two trustworthy teachers.
