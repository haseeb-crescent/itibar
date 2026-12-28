# Finds

Three quantitative finds from the `itibar` corpus (577,020 chains, 49,844 narrators, 425 books), developed strictly on the 80% open split (16,667 themes; 467,561 chains; 339,567 dated word-bearing texts; 11,861,269 words) and tested out-of-sample on the locked 20% vault (4,078 themes; 109,459 chains; 80,582 dated word-bearing texts; 2,769,529 words) and external early witnesses (`origin/lost-teachers`: 28 usable reports on real physical papyri, plus early booklets known from later manuscripts).

Every number below is counted directly from scripts in `hunt/` unless explicitly marked as coming from a regression or simulation model. Nothing here judges whether any hadith is authentic, weak, or fabricated; we measure how texts and chains moved.

> **One headline claim did *not* survive the locked vault:** Our open-split cross-city Companion-layer wording signal (`59.68% ± 2.84%`, `Z = +6.67` on 644 open themes under a strict node-disjoint, book-disjoint, same-city-opponent test inside `cluster_id`) collapsed to **`50.35% ± 5.56%` (`Z = +0.12`)** across 176 locked vault themes (though pure theme-level `group_id` macro-region distinctiveness remained positive at `57.74% ± 4.39%`, `Z = +3.46`). It is therefore **excluded** from our headline finds and logged honestly in [VAULT_LOG.md](VAULT_LOG.md) and [NOTEBOOK.md](NOTEBOOK.md).

---

## Find 1: Core Parts I–II of the Ibāḍī *Musnad al-Rabīʿ* Carry Mālik's *Muwaṭṭaʾ* Behind Basran Chains

> **One sentence an expert would argue with:** Despite carrying exclusively Basran Ibāḍī chains (`al-Rabīʿ ← Abū ʿUbayda ← Jābir b. Zayd`, zero links to Mālik), Core Parts I–II (`no_inbook ≤ 750`) of *Musnad al-Rabīʿ* (book 56) draw heavily (~50–60% of shared themes) on Mālik's Medinan *Muwaṭṭaʾ* — making it the #1 non-Mālik outlier in the entire 425-book corpus — whereas its Part III appendix (`no_inbook > 750`) and the Zaydī counter-control *Musnad Zayd* (book 55) show no *Muwaṭṭaʾ* pull.

![Find 1: Ibadi Firewall Breach](figures/fig1_ibadi_firewall.png)

### The Evidence (Counted on 80% Open Split, Confirmed on Locked 20% Vault)

1. **Corpus-wide 425-book outlier scan (`probe_n_redteam_all.py`, zero Mālik on chain):** Across all **168 books** in the open split with `≥ 50` strictly non-Mālik texts sharing themes with Mālik's *Muwaṭṭaʾ* (books 8 & 26), the corpus median word-overlap (Dice) to *Muwaṭṭaʾ* is **`0.298`** (`P(≥0.80) = 3.1%`). *Musnad al-Rabīʿ* (book 56, `n = 356` open texts, zero Mālik chains) ranks **`#1` out of 168 books** at **`mean Dice = 0.6087`**, **`P(≥0.80) = 28.9%`**, **`P(≥0.90) = 10.4%`** — beating even the #2 book (`Ibn Manda, al-Tawḥīd`: `0.448`), Mālik's own Medinan contemporary (`Ismāʿīl b. Jaʿfar`: `0.444`), and the Mālikī legal compendium *al-Mudawwana* (`0.405`) by `+0.16` to `+0.20` Dice points.
2. **Zero-Mālik-chain head-to-head (`probe_j2_rabi_zeromalik.py`):** Comparing *Musnad al-Rabīʿ* (`n = 354` open texts present in *Muwaṭṭaʾ* and non-Mālik books) against **one author (Mālik's *Muwaṭṭaʾ*)** vs the **maximum over all ~400,000 non-Mālik chains across 424 Sunni books combined**:
   - *Musnad al-Rabīʿ*: *Muwaṭṭaʾ* mean Dice **`0.6080`** (`P(≥0.80) = 28.8%`) vs non-Mālik Basran contemporary *al-Ṭayālisī* (d. 204) **`0.3550`** (`2.4%`), non-Mālik *al-Bukhārī* **`0.3920`** (`3.6%`), non-Mālik *Ibn Abī Shayba* **`0.4005`** (`4.3%`), non-Mālik *Muslim* **`0.4217`** (`5.6%`). Mālik alone beats the best of all 424 non-Mālik books combined on **`148 / 327` (`45.3%`)** of decisive themes.
   - **Fair Basran control (*Musnad al-Ṭayālisī*, book 29, d. 204, `n = 514`):** Mālik's *Muwaṭṭaʾ* beats the best non-Mālik book on only **`0.6%`** of themes (`mean = 0.3189` vs `0.8298`). *Musnad al-Rabīʿ* favors Mālik **75× more often** than an actual Basran contemporary.
   - **Fair cross-sectarian control (*Musnad Zayd*, Zaydī, book 55, `n = 53` open):** mean Dice to *Muwaṭṭaʾ* = **`0.230`**, **`P(≥0.80) = 0.0%`**.
3. **Patterson's ABBA–BABA $D$-statistic on aligned variant sites (`probe_j_ibadi_forensics.py`):** Testing whether *Musnad al-Rabīʿ* shares Mālik's *derived* wording innovations (cancelling stock homoplasy):
   - `(((Bukhārī/Muslim, Muwaṭṭaʾ Yaḥyā), Musnad al-Rabīʿ), Early Non-Mālik)`: `67` themes, `ABBA = 100`, `BABA = 42`, **`D = +0.4085 ± 0.1149` (`Z = +3.56`)**.
   - `(((Basra/Early Non-Mālik, Muwaṭṭaʾ Yaḥyā), Musnad al-Rabīʿ), Aḥmad/Bukhārī)`: `57` themes, `ABBA = 84`, `BABA = 46`, **`D = +0.2923 ± 0.1371` (`Z = +2.13`)**.
   - **Recension check (`n = 212` open texts in all 3 *Muwaṭṭaʾ* recensions):** *Musnad al-Rabīʿ* matches the Medinan/Maghribī recensions — **Abū Muṣʿab (book 26: `0.5924`)** and **Yaḥyā al-Laythī (book 8: `0.5677`)** — far more closely than **al-Shaybānī's Iraqi recension (book 25: `0.4639`)** (exclusive-word fingerprint Yaḥyā vs al-Shaybānī: `715` vs `261`, `D = +0.465 ± 0.090`, `Z = +5.18`). Between Yaḥyā and Abū Muṣʿab, both tie (`D = −0.034`, `Z = −0.16`).
4. **The #750 Cliff — Core Parts I–II vs Part III Appendix (`probe_j_ibadi_forensics.py`):** Contrary to the usual assumption that only the later appendices (Parts III–IV) absorbed outside material, the *Muwaṭṭaʾ* DNA sits squarely inside **Core Parts I–II (`no_inbook 1–750`)** — peaking at `no 201–600` (`70.9%–76.4%` *Muwaṭṭaʾ* theme overlap, `Dice = 0.606–0.651`, `24.1%–32.7%` matching at `≥ 0.80`, all carrying `al-Rabīʿ ← Abū ʿUbayda [Muslim b. Ayman] ← Jābir b. Zayd`), and then **collapsing at `no 751–900`** (`9.6%` overlap, `Dice = 0.177`, **`0.0%` matching at `≥ 0.80`**). Furthermore, in **`22 / 88` (`25.0%`)** of near-verbatim (`Dice ≥ 0.80`) *Muwaṭṭaʾ* matches, *Musnad al-Rabīʿ* attaches a **different Companion** (e.g., Abū Saʿīd al-Khudrī instead of Mālik's Ibn ʿUmar on `no=6` [`Dice=0.966`] and `no=393` [`Dice=0.981`]).
5. **Smoking-gun exclusive passages (`probe_j2_rabi_zeromalik.py`):** 12 open-split passages (`≥ 12` words) match Mālik's *Muwaṭṭaʾ* at `Dice ≥ 0.85` while *every* non-Mālik chain in 424 Sunni books scores `≤ 0.65` (e.g., `no=52` `Dice(Muwaṭṭaʾ) = 0.880` vs best non-Mālik `0.346`; `no=10` `0.893` vs `0.384`; `no=428` `0.924` vs `0.454`; `no=56` `0.888` vs `0.455`).
6. **Learned-reteller admixture calibration (modeled, `probe_m_learned_reteller.py`):** Simulating an honest Basran branch splitting at Jābir b. Zayd (d. 93) with *Muwaṭṭaʾ* borrowing fraction `α ∈ [0, 1]` across 246 themes reproduces the Basran *al-Ṭayālisī* control at `α = 0%` (`mean = 0.304`, Malik wins `0.0%`) and matches observed *Musnad al-Rabīʿ* at **`α ≈ 50–60%`** among *Muwaṭṭaʾ*-shared themes.

### How We Tried to Kill It & What the Locked Vault Said
- **Kill-tests passed:** Stripped all Mālik chains from all 424 Sunni books; controlled against Basran *al-Ṭayālisī* (`0.6%` open, `0.0%` Vault) and Zaydī *Musnad Zayd* (`0.0%` `≥ 0.80` open & Vault); tested ABBA–BABA to cancel stock homoplasy; verified order correlation (`adj ≤ 3 → close ≤ 10` is `32–46%` vs `18–21%` for *Ibn Abī Shayba* and *al-Bukhārī*); checked lossless Scoreboard v2 where *Musnad al-Rabīʿ* surfaced unprompted as **#2 highest true-ghost book in the entire 425-book corpus** (`24.2%`, `+1.25 bpw`).
- **Locked 20% Vault (`vault_verify.py`, 100% clean out-of-sample test — `SURVIVED`):**
  - Ranked **`#1` out of 147** non-Mālik Vault books (`n = 93` unseen texts): **`mean Dice = 0.5987`**, **`P(≥0.80) = 34.4%`** (vs corpus median `0.3387`).
  - Head-to-head vs ALL 424 non-Mālik Sunni books combined: Mālik won **`46 / 88` (`52.3%`)** on *Musnad al-Rabīʿ* vs **`0 / 189` (`0.0%`)** on Basran *al-Ṭayālisī*.
  - Core (`no ≤ 750`): `68.7%` overlap (`n = 90`), `Dice = 0.6109`; Appendix (`no > 750`): `14.3%` overlap (`n = 3`), `Dice = 0.2332`.
  - Zaydī *Musnad Zayd* Vault control (`n = 14`): `Dice = 0.2089`, **`P(≥0.80) = 0.0%`**.
- **Prior scholarship:** J. C. Wilkinson (*"Ibāḍī Ḥadīth: an Essay on Normalization"*, 1985) argued qualitatively that *Musnad al-Rabīʿ* underwent late "normalization" under Abū Yaʿqūb al-Warjalānī (d. 570 AH, Algeria). What was not known quantitatively is the exact single-book textual fingerprint: Core Parts I–II (not Part III) carry a ~50–60% Medinan/Maghribī *Muwaṭṭaʾ* textual layer at `Z = +3.56` on derived variants, ranking #1 across 425 books.

### Strongest Replies
- **Traditional Ibāḍī scholar's strongest reply:** Abū Yaʿqūb al-Warjalānī (d. 570 AH) explicitly rearranged an older *Musnad* of al-Rabīʿ into *fiqh* chapters modeled on the *Muwaṭṭaʾ* in North Africa, where Mālik's *Muwaṭṭaʾ* was the standard legal text; al-Warjalānī (or later Maghribī/modern copyists) may have harmonized the *matn* wording of genuine older Ibāḍī reports toward the familiar *Muwaṭṭaʾ* text without inventing the underlying Ibāḍī legal traditions — and 40%+ of Core Parts I–II and ~90% of Part III do not match the *Muwaṭṭaʾ* at all.
- **Skeptic's strongest reply:** Harmonizing wording does not explain why *Musnad al-Rabīʿ* reproduces unique *Muwaṭṭaʾ* narrative frames word-for-word (`no=52`, `no=10`, `no=428`, `no=56`) that exist nowhere else in Basran or Iraqi literature — and places them onto the identical standardized `al-Rabīʿ ← Abū ʿUbayda ← Jābir` chain even while changing the Companion 25% of the time; this looks like wholesale textual borrowing across the sectarian firewall followed by retrofitting an Ibāḍī *isnād*, confirming Wilkinson's thesis on Core Parts I–II itself.

---

## Find 2: The Textual Freeze and Lexicon Glass Transition, Externally Checked on 28 Usable Papyrus Reports & Early Booklets

> **Post-hunt audit correction:** The freeze itself is real, but **a straight-line cooling curve and an exact 240 AH zero point are not proven**. The `±0.10%–0.23%` error bars in the table below treat 418,113 pairs as independent observations, whereas each text participates in many pairs; resampling whole themes gives uncertainties of roughly **±1 percentage point**. A separate calculation found edge loss roughly flat at **8–10% per hand-over** for teachers who died up to 160 AH, then **4.8% (160–180)**, **1.9% (180–200)**, and **0.4% (200–220)**. Thus both "linear for 140 years" and "strictly positive until 240 AH" remain open. In addition, the 24 external sheets in `origin/lost-teachers` contain **28 usable reports on real physical papyri**; the remaining sheets are early booklets known from later manuscripts.

> **One sentence an expert would argue with:** Word loss per human hand-over fell from ~8–14% in the early oral period to near zero in the 3rd century AH — a freeze externally checked on 28 usable reports from real ancient papyri plus early booklets — and was accompanied by a differential "glass transition" in which rare words jumped +28 to +34 percentage points while Quranic and legal words were already semi-frozen.

![Find 2: Seismic Tomography and Unseen Papyri](figures/fig2_seismic_freeze.png)

### The Evidence

1. **Within-Theme Fixed-Effects Seismic Tomography (modeled linear inversion, `probe_h_narrator_tomography.py`, `probe_n_redteam_all.py`, `vault_verify.py`):** Treating each strictly oral cross-book pair `(A, B)` (zero `copy_of`, zero corpus compilers on chain, grouped strictly by `(group_id, companion)` — zero wording clusters!) as a seismic ray traversing edges $e_1, \dots, e_H$ stamped with each edge teacher's death year $t_e$, and demeaning by `group_id` to eliminate theme selection *(note: naive pair-level SEs below assume independent pairs and severely understate true theme-clustered uncertainty of ~±1 percentage point)*:

   | Edge teacher died (AH) | Open FE Equal-len `−ln(Dice)` (`n=124,228`, 5,467 themes) | Open FE All `−ln(Cont.)` (`n=337,648`, 6,817 themes) | Saying-Weighted, No Six Books, No Quoting (`n=61,272`) | **Locked Vault FE `−ln(Cont.)`** (`n=80,465`, 1,676 themes) |
   |---|---:|---:|---:|---:|
   | **60–100** | **+13.91%** *(naive ±0.18%)* | **+10.62%** *(naive ±0.10%)* | **+11.95%** | **+10.98%** *(60–120)* |
   | **100–120** | **+11.98%** *(naive ±0.19%)* | **+11.24%** *(naive ±0.11%)* | **+11.10%** | ↑ |
   | **120–140** | **+10.60%** *(naive ±0.16%)* | **+9.55%** *(naive ±0.10%)* | **+10.44%** | **+8.44%** |
   | **140–160** | **+8.12%** *(naive ±0.15%)* | **+7.55%** *(naive ±0.10%)* | **+8.45%** | **+6.26%** *(140–180)* |
   | **160–180** | **+5.88%** *(naive ±0.16%)* | **+5.18%** *(naive ±0.11%)* | **+6.20%** | ↑ |
   | **180–200** | **+3.15%** *(naive ±0.17%)* | **+3.28%** *(naive ±0.12%)* | **+3.81%** | **+3.14%** |
   | **200–220** | **+1.95%** *(naive ±0.18%)* | **+2.01%** *(naive ±0.13%)* | **+2.28%** | **+0.91%** *(200–240)* |
   | **220–240** | **+0.95%** *(naive ±0.18%)* | **+1.02%** *(naive ±0.13%)* | **+1.19%** | ↑ |
   | **240–260** | **−0.16%** *(naive ±0.19%)* | **+0.09%** *(naive ±0.13%)* | **+0.81%** | **+0.03%** *(240–360)* |
   | **260–300** | **+0.18%** *(naive ±0.17%)* | **+0.39%** *(naive ±0.12%)* | **+0.81%** | ↑ |
   | **300–360** | **−0.01%** *(naive ±0.18%)* | **+0.43%** *(naive ±0.12%)* | **−0.17%** | ↑ |

   - The broad transition from high oral loss (~8–12%/hop before 160 AH) to near-zero loss in the 3rd century AH is robust across specifications, but with true theme-clustered error bars of ~±1 point — and an alternative estimator giving a flat 8–10% plateau up to 160 AH, then 4.8% (160–180), 1.9% (180–200), and 0.4% (200–220) — neither linearity over 140 years nor a sharp 240 AH zero point is established.
   - **Natural experiment (*ʿulūw* vs *nuzūl*, `probe_a_freeze.py`):** Holding exact `(Theme, LCA teacher, 30-year book era)` identically fixed — so start node and calendar book date cannot confound — each extra human hand-over costs **`+3.60%/hop`** (`SE = 1.07%`, `n = 4,056`) for LCA 100–150 and **`+8.27%/hop`** (`SE = 1.67%`, `Z = 5.0`, `n = 2,279`) for LCA 150–200, falling to statistical zero (`+2.63% ± 3.29%`) for LCA 200–250.
   - **Solving the "26% late-LCA floor" (`probe_b_tomography.py`):** Even at LCA 260–400 AH, raw Dice is only `0.738`, but length ratio is `0.797` and Containment is `0.848`; restricting to equal-length pairs (`lrat ≥ 0.85`, `n = 2,880`) raises Dice to **`0.870`** (`49.0%` at `≥ 0.90`). Over half the late disagreement is abridgement/excerpting, not word corruption.
2. **External validation on 28 usable physical papyrus reports & early booklets (`probe_k_glass_papyri.py`, counted):** Matching **830 unseen reports** from `labels/lost_teachers/sheets/` (of which **28 usable reports** come from real physical Chicago/Vienna papyri and the rest from early booklets known through later manuscripts) to **12,001 strictly oral corpus witnesses** of the exact same teacher across five centuries:
   - Books `150–261` (`n = 3,374`, `mean = 2.07` hops below teacher): `Dice = 0.383`, `Cont = 0.523` (`FE = +0.0076`).
   - Books `262–310` (`n = 2,486`, `3.09` hops): `Dice = 0.362`, `Cont = 0.499` (`FE = +0.0053`).
   - Books `311–370` (`n = 2,793`, `3.61` hops): `Dice = 0.359`, `Cont = 0.493` (`FE = −0.0031`).
   - Books `371–460` (`n = 1,819`, `5.08` hops): `Dice = 0.376`, `Cont = 0.515` (`FE = −0.0056`).
   - Books `461–800` (`n = 1,354`, `5.81` hops — **+3.74 extra hand-overs!**): `Dice = 0.375`, `Cont = 0.503` (`FE = −0.0121`, ~0.3%/hop).
   - **Real physical papyri alone** (Chicago/Vienna papyri, **28 usable reports**, `n = 376` oral corpus witnesses): Containment FE goes from `−0.0032` (`2.76` hops) to `−0.0064` (`6.78` hops — flat across +4.0 extra hops).
3. **Lexicon Glass Transition & Serial Position Flip (`probe_f_memory.py`, `probe_k_glass_papyri.py`, counted):**
   - Across `18,000` aligned equal-length oral vs frozen pairs (`514,134` tokens): in the oral era (100–160 AH), **Quranic words (`77.0%`, `n=2,731`)** and **legal modals (`76.4%`, `n=3,132`)** survive ~31 points better than **rare words (`freq < 50`: `46.0%`, `n=24,996`)**. Across the freeze (210–350 AH), rare words jump by **`+27.6 pts`** (open) and **`+34.3 pts`** (locked Vault: `34.4% → 68.7%`) vs `+11.3–13.4 pts` for legal/Quranic words (`+12.0 pts` for ultra-common words in Vault).
   - Inside the exact same `49,568` paired hadiths, **Prophetic direct quotes (`quoted`)** survive `+5.2` to `+6.6` pts higher than **Companion framing (`frame`)** in 100–175 AH (Vault: `+5.97 pts`, `n = 4,230`), shrinking after 200 AH to `+1.6–2.1` pts open / `+3.16 pts` Vault (note: Vault shrinkage was 47.1%, narrowly missing our pre-registered `50%` cutoff by `0.175 pts`).
   - This explains a sharp **serial position curve flip**: in 100–160 AH, word survival is **inverted-U** (`D01 = 58.9%` frame → `D05–D06 = 61.2%` prophetic core → `D10 = 59.8%`); in 210–350 AH, it flips to a **monotonic 4.5-point linear start-to-end decay** (`D01 = 83.6% → D10 = 79.1%`, scribal tail-abridgement).
   - **No sharp bimodal split (`probe_h_narrator_tomography.py`):** Variance at fixed hop count (`4–6`, equal length) falls monotonically (`0.0536 → 0.0158`, Sarle `BC < 0.52`), and regional city differences largely shrink under `(Theme × 25y Era)` fixed effects (Egypt retains a real but modest `+0.0183 ± 0.0056` lead over the corpus mean, `+0.033` over Mecca, even without al-Layth b. Saʿd).

### How We Tried to Kill It & What the Vault / External Texts Said
- **Modern-edition smoothing kill-test (`probe_m_learned_reteller.py` & `probe_n_redteam_all.py`):** In our learned-reteller simulator (`World C/D`), faking a freeze by smoothing late printed books toward al-Bukhārī forces `Dice(late book, Bukhārī)` to *rise* sharply (`0.74 → 0.82–0.92`) while similarity to an unseen 200 AH papyrus still *falls* (`−0.079`). In the real corpus, `Dice(late oral book, Ṣaḥīḥayn)` (`n = 24,213`) stays flat (`0.4946` at 180–261 vs `0.4955` at 461–800; FE `−0.010`), AND similarity to the 28 physical papyrus reports and early booklets stays flat (`0.383 → 0.375`). Both predictions of modern smoothing fail.
- **Vault & external checks:** Both the freeze from early oral loss to near-zero 3rd-century loss and the rare-word glass jump (`+34.3` vs `+12.0` pts) replicated on the locked Vault (`80,465` rays); the freeze itself was verified externally on the 28 usable physical papyrus reports and early booklets.
- **Prior scholarship:** Schoeler (*The Genesis of Literature in Islam*, 2009), Sezgin (*GAS*, 1967), and Motzki (*Die Anfänge der islamischen Jurisprudenz*, 1991) established qualitatively that 1st–2nd century transmission relied on oral/aural notebooks (*hypomnēmata*) before codifying into fixed books (*syngrammata*) in the 3rd century AH; Yanagihashi (2023) studied variant generation quantitatively on targeted corpora. Our edge-level inversion quantifies the magnitude of the freeze across 418,113 oral paths, though the exact shape of the cooling curve (plateau-then-drop vs linear ramp) and exact zero year remain uncertain to ~±1 percentage point per era slice.

### Strongest Replies
- **Traditional scholar's strongest reply:** The transition from high early oral variation to verbatim preservation in the 3rd century AH matches classical *ʿulūm al-ḥadīth* history directly: early generations permitted *riwāya bi-l-maʿnā* (transmission by meaning) while preserving core Prophetic dicta and legal/Quranic anchors; by the era of Aḥmad, al-Bukhārī, and Muslim, written *uṣūl* and rigorous collation locked wording verbatim, and later oral chains still preserved exact texts because students read from verified notebooks (*samāʿ* / *qirāʾa*).
- **Skeptic's strongest reply:** Near-zero word loss after the early 3rd century AH on "strictly oral" chains proves that most later chains claiming oral transmission were in reality copying *unrecorded* written books — just not the 425 books that happen to survive in our dataset (remembering al-Bayhaqī's and Ibn al-Ṣalāḥ's own admission that late *isnāds* were maintained for *baraka* after texts were already fixed in writing). And before 160 AH, 8–12%/hop erosion means multiple generations of oral drift destroyed most fine-grained verbatim fidelity anyway.

---

## Find 3: Multi-Branch Chain Compression Eliminates the Ghost Gap and Separates Accused Narrators as a Group

> **Post-hunt audit corrections:**
> 1. **"The chains beat the oracle" was not a fair race:** `real_chain_phylo` read **10** earlier texts while `oracle_best` read **1**, and Scoreboard v3 never ran 10 shuffled texts. In a rough follow-up check (bits/word): one text by chain = **`6.67`**, best single text = **`5.62`**, ten random texts from the same theme and companion = **`5.58`**, ten by chain = **`4.91`**. Chains genuinely help (`5.58 → 4.91`), but most of the apparent victory over the single-text oracle came from reading ten texts rather than one.
> 2. **The ghosts are gone:** Once a model reads ten relatives by chain, also being shown the single best text in the whole corpus saves almost nothing (**`4.91 → 4.90`** in the rough check; **`5.996 → 5.978`** in Scoreboard v3).
> 3. **Accused narrators stand out as a group, not one text at a time:** The `+1.06` / `+1.13 bpw` group-mean surprise gap is statistically massive across thousands of texts, but per-text separation is modest — pick one accused narrator's text and one trusted narrator's text from the same theme, period, and length, and the odder one belongs to the accused narrator **`58%`** of the time (vs `50%` by coin flip).

> **One sentence an expert would argue with:** In an exact, word-for-word lossless chronological compressor (`5.996` bits/word open; `6.253` locked Vault), conditioning on ten chain relatives eliminates the "ghost gap" to the single best text in the corpus (`5.996` vs `5.978` bpw) — and without reading a single narrator's name, its chain-blind surprise score (`oracle_bpw`) separates critic-accused fabricators (`rank 12`) from trusted narrators as a group by `+1.06 bpw` (open) and `+1.13 bpw` (locked Vault) inside matched theme, period, and length cells (58% pairwise accuracy on individual matched pairs).

![Find 3: Lossless Scoreboard and Chain-Blind Outlier Law](figures/fig3_scoreboard_and_liars.png)

### The Evidence

1. **The Exact Lossless Scoreboard (`hunt/compressor/scoreboard_v3.cpp`, 100% round-trip decode verified word-for-word on 14,630,798 tokens; decoder source size = `59,188 bytes` raw / `13,460 bytes` gzipped = `0.009` bits/word open, `0.007` bits/word total):**
   All modes run through the exact same causal C++20 arithmetic coder processing books in strict corrected date order (`ref.year < cur.year`), bootstrapping the entire Arabic vocabulary causally via an order-1 UTF-8 byte model:

   | Mode (same exact codec & verifier) | Open v1 bpw | Open v2 bpw | **Open v3 bpw** (`11.86M` words) | **Open v3 bytes** | **Locked Vault v3 bpw** (`2.77M` words) | Decode verified |
   |---|---:|---:|---:|---:|---:|---|
   | `lm` (no ref, causal LM + UTF-8) | 11.5374 | 11.2555 | **9.8407** | 14,590,335 | **9.5721** | **PASS** |
   | `theme_typical` (typical earlier in theme) | 10.5470 | 10.3159 | **8.9483** | 13,267,301 | **8.8353** | **PASS** |
   | `shuf_chain` (1-ref shuffled within theme) | 10.5100 | 10.2917 | **8.3943** | 12,445,912 | **8.3390** | **PASS** |
   | `real_chain` (1-ref Seismic + causal len) | 9.1626 | 8.1626 | **6.4480** | 9,560,203 | **6.6565** | **PASS** |
   | **`real_chain_phylo` (10-ref Phylo Bigram)** | 8.9848 | 8.0910 | **5.9957** | **8,889,495** | **6.2530** | **PASS** |
   | `oracle_best` (1-ref chain-blind best + ptr) | 7.5472 | 7.4597 | **6.1034** | 9,049,224 | **6.3494** | **PASS** |
   | `hybrid_chain_ghost` (10-ref + 1-bit ghost gate) | 7.5282 | 7.4172 | **5.9781** | 8,863,541 | **6.2359** | **PASS** |

   - **Two corrected takeaways from the scoreboard:**
     1. **Chains help, but 10-ref vs 1-ref was not a fair race:** On a 1-vs-1 footing, `real_chain` saves `1.946 bpw` over `shuf_chain` (`6.448` vs `8.394`) while still trailing `oracle_best` (`6.103`). In the post-hunt fair 10-text check (rough bpw): 1 text by chain = **`6.67`**, best single text = **`5.62`**, 10 random texts from the same theme and companion = **`5.58`**, 10 by chain = **`4.91`**. Most of the jump past the single-text oracle came from using ten earlier texts instead of one, with real chains adding a genuine further gain (`5.58 → 4.91`).
     2. **The ghosts are gone:** Once the model conditions on ten chain relatives, also being shown the single best text in the whole corpus saves almost nothing — **`4.91 → 4.90`** in the rough check, and **`5.996 → 5.978 bpw`** (`0.0175 bpw`, `25.9 KB` = `0.29%` of total bitstream) in Scoreboard v3.
2. **Group-Level Noise-vs-Theft Decomposition (`probe_g_ghost_xray.py`, `probe_k_glass_papyri.py`, `vault_verify.py`):** Decomposing every non-copy comparable-length version (`cref_lrat ≥ 0.75`, `n ≥ 10` words) into **Textual Outlier Surprise (`oracle_bpw` — completely chain-blind!)** vs **Chain-Text Mismatch (`ghost_bpw = chain_bpw − oracle_bpw`)** inside exact matched `(Theme × 50y Book Era × Text Length Bin)` cells (`n = 60,812` open):

   | Worst narrator diagnostic on chain | Open `n` | Chain-blind `oracle_bpw` FE (±95% CI) | Chain-mismatch `ghost_bpw` FE (±95% CI) | **Locked Vault `oracle_bpw` FE** |
   |---|---:|---:|---:|---:|
   | **All Trusted (`rank 1–4`)** | 30,801 | **`−0.2567 ± 0.0325`** | `−0.0230 ± 0.0114` | **`−0.3011`** (`n = 11,379`) |
   | **Bad Memory (`ikhtilāṭ`)** | 18,263 | `−0.0369 ± 0.0436` | `−0.0083 ± 0.0150` | — |
   | **Unknown (`rank 6–7`)** | 8,737 | `−0.0295 ± 0.0573` | `+0.0195 ± 0.0223` | — |
   | **Abandoned (`matrūk`, rank 11)** | 3,529 | **`+0.4447 ± 0.1006`** | `+0.0599 ± 0.0367` | — |
   | **Accused Liar (`rank 12 / waḍḍāʿ`)** | 4,862 | **`+0.8042 ± 0.1053`** | `+0.0546 ± 0.0299` | **`+0.8283`** (`n = 1,937`) |

   - **Accused Liar − All Trusted gap (completely chain-blind!):** **`+1.0609 bpw` (`Z = +19.5`)** on the open split and **`+1.1293 ± 0.1351 bpw` (`Z = +16.38`)** on the locked 20% Vault as a **group mean** — but individual texts overlap heavily: pick one accused narrator's text and one trusted narrator's text from the same theme, period, and length, and the odder one belongs to the accused narrator **`58%`** of the time (vs `50%` by chance).
   - **Why this flipped our prediction:** We expected accused fabricators to show *low* `oracle_bpw` and *high* `ghost_bpw` (stealing existing texts verbatim and swapping chains). Instead, the chain-blind surprise `oracle_bpw` is **20× larger** (`+1.06–1.13 bpw`) than the ghost mismatch (`+0.08 bpw`) — and on the Answer Key (`probe_g_ghost_xray.py`), `oracle_bpw` (`AUC = 0.587`) actually outperforms `ghost_bpw` (`AUC = 0.488`) at predicting failing citations. As a group, accused fabricators tend to carry higher-entropy textual outliers (embellishments, composite interpolations, and *manākīr*) rather than clean verbatim copies on swapped chains — though the effect is far too noisy to classify individual reports one at a time.

### How We Tried to Kill It & What the Vault Said
- **Kill-tests passed (and limits exposed):** Matched simultaneously on exact `(group_id × 50y book_year bin × text length bin)` so neither theme difficulty, later book date, nor text length can confound; excluded `copy_of` and length-mismatched references (`cref_lrat < 0.75`); separated gap-only chains (`rank` artifact in source) from accused narrators (`rawis.rank_no == 12` / Arabic liar keywords); verified 100% lossless round-trip decoding on all 14.63M tokens across both open and vault streams. Post-hunt audit exposed that (a) 10-ref vs 1-ref was not a fair race against `oracle_best`, and (b) the `+1.13 bpw` group gap corresponds to `58%` single-pair discrimination.
- **Locked 20% Vault (`vault_verify.py` — `PASS`):** Scoreboard v3 replicated the vanished ghost gap (`real_chain_phylo = 6.2530` vs `hybrid_chain_ghost = 6.2359 bpw`) cold on 80,582 Vault texts, and the chain-blind accused-liar group surprise gap came out at **`+1.1293 ± 0.1351 bpw` (`Z = +16.38`)** across `11,379` trusted and `1,937` accused-liar texts.

### Strongest Replies
- **Traditional scholar's strongest reply:** This independently corroborates the empirical basis of classical *rijāl* criticism (*muqārana / iʿtibār*): early critics like Yaḥyā b. Maʿīn, Aḥmad, and al-Bukhārī flagged narrators as *matrūk* or *kaḏḏāb* in part because their corpus of reports carried anomalous *manākīr* and *ziyādāt* — and a completely chain-blind compressor recovers that exact 4-tier ladder (`Trusted < Weak/Unknown < Abandoned < Accused Liar`) at the group level (`Z = +16.4` out of sample).
- **Skeptic's strongest reply:** First, the causality is circular unless dated independently: critics rated a narrator `rank 12` *because* his texts sounded odd or late, so finding that `rank 12` texts compress slightly worse (58% on individual matched pairs) confirms critic consistency rather than authenticity of `rank 1–4` chains. Second, a *skillful* forger who copies an existing text cleanly (leaving low `oracle_bpw`) would evade both the classical critics and this metric — which is why catching silent chain-swappers requires blind phylogenetic tree reconstruction rather than per-text compression entropy.
