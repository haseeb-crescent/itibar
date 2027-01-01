# What Crossed the Wall — Plain-English Summary

Early Muslims preserved hundreds of thousands of reports (*hadiths*) of what the Prophet Muhammad said or did, each tagged with a chain of people who passed it down. Early in Islamic history, Muslims split into distinct communities — **Sunnis**, **Imāmī (Twelver) Shīʿīs**, **Ismāʿīlī Shīʿīs**, **Zaydī Shīʿīs**, and **Ibāḍīs** — that largely stopped trusting one another's chains of transmission.

If two rival communities still preserve the *same* report in the *same* unusual words (ignoring the Qurʾān, standard prayers, and stock phrases everyone had to use), only two things can explain it: either the report was already circulating **before the wall went up**, or it **crossed the wall later** without the chains admitting it.

To map what crossed, when, and which way, we combined all **425 books** in `itibar` (`577,024` chains) with **17 public early non-Sunni books** from OpenITI (over `74,000` clean parsed reports across Imāmī, Ismāʿīlī, Zaydī, and Ibāḍī collections from 200–460 AH, including *al-Kāfī*, *al-Faqīh*, *Tahdhīb al-aḥkām*, *al-Istibṣār*, *Daʿāʾim al-Islām*, *Sharḥ al-Akhbār*, *Amālī Aḥmad*, and *Kitāb Sulaym*). We calibrated on a known benchmark (Kumail Rajani's 23 reports shared between Qum's *al-Kāfī* and Qayrawān's *al-Īḍāḥ*, with **zero false positives** out of 4,803 random prayer-chapter pairs), locked half of every outside book and 20% of `itibar` away, and verified **three rounds** of pre-registered claims (**`11` `SURVIVED`, `2` `PARTIAL`, `0` `FALSIFIED`**).

![Map of the Five Early Islamic Communities](figures/fig0_community_firewall_map.png)

## What We Found

1. **The Sunni–Imāmī wall closed right between 148 and 183 AH — and later crossings followed opposite channels and a Buyid–Fatimid reverse corridor.**
   - In early Sunni books (written by 285 AH), reports passing through **Muḥammad al-Bāqir (d. 118)** and **Jaʿfar al-Ṣādiq (d. 148)** match the locked unseen half of Imāmī books **3.3× more often** (`9.1%–12.1%`) than their Medinan Sunni contemporaries (*al-Zuhrī*, *Hishām b. ʿUrwa*, *Mālik*, `2.4%–2.9%`), and our text-only molecular clock dates those matches right to **~141 AH**.
   - One generation later, at **Mūsā al-Kāẓim (d. 183)**, the early Sunni bridge shuts down (`0/2` early Sunni) — then re-opens *in reverse* a century later along a **Buyid–Khurāsān–Fatimid corridor** (*al-Tadwīn fī Akhbār Qazwīn*, *Ḥilyat al-Awliyāʾ*, *Musnad al-Shihāb* of Fatimid Cairo, *Shuʿab al-Īmān* of Nishapur: **`44.3%` vs. `17.2%` null = `2.58×, Z = +7.71`** on locked unseen holdouts!).
   - Inside *al-Kāfī*, our chain-blind matcher automatically rediscovered known Sunni-to-Shīʿī border-crossers (*al-Sakūnī*, *Ibn al-Qaddāḥ*, *Ghiyāth*: **`22.8%`** vs **`9.4%`** for core Kufan Imāmīs on locked chapters), while Sunni crossings peak in **ethics/piety (`24.1%`)** and Ismāʿīlī *Daʿāʾim* crossings peak in the **exact opposite topics — ritual and family law (`3.9%–4.4%`, chapter-order synteny `Z = +16.4`, near-zero Mālikī pull `0.24%`)**.
   - **Invisible Paraphrase-Only Smuggling:** Training a custom contrastive neural retriever (`InfoNCE` MLP) on low-overlap Arabic hadith paraphrases lifted zero-bigram retrieval from `0.0%` to `18.4%–20.0%` (`R@10`) and uncovered **`104` locked unseen crossings with ZERO shared verbatim bigrams** (`exact_tract ≤ 2`) that exact-word matchers are 100% blind to.
   - ***Kitāb Sulaym b. Qays* Strata:** Painting the book sequentially exposed a sharp structural seam — a unique polemical desert in the middle (`Q3: 6.1%` locked) versus a multi-community surge in the final fifth (`Q5: 12.6%` locked = **`2.08×, p = 0.029`**).

2. **Published Reconstructed 148–150 AH Kufan Legal Books & The Kufa 148 AH Controlled Natural Experiment.**
   - We published browsable algorithmically reconstructed critical editions of [**`Kitāb al-Ḥalabī` (148 AH, 181 clusters)**](editions/kitab_al_halabi_148ah.md) and [**`Kitāb Zurāra/Ḥarīz` (150 AH, 275 clusters)**](editions/kitab_zurara_hariz_150ah.md) across Qum, Baghdad, and Fatimid Qayrawān.
   - Controlling for **same city (Kufa)** and **exact death year (148 AH)**, strictly chain-disjoint witnesses of *al-Ḥalabī* lock into the written-book word-order regime of *Mālik's Muwaṭṭaʾ* (`OrderRatio = 0.884` open / **`0.906` locked**, `66.5%` unanimous core) **31 years before Mālik died**, whereas his next-door Kufan Sunni contemporary *al-Aʿmash* (d. 148) stays in oral-transmission territory (`0.776` open / **`0.757` vault**, `29.7%` unanimous core) — and *Zurāra*'s oral lessons (`0.759`) act as a clean internal Shīʿī control!

3. **Full-Corpus Native C++ Admixture Atlas (`1.84s`), Fine-Tuned `CAMeLBERT-CA` Zero-Root Smuggling, & Closed-Loop Chain-Only Orphan Discovery.**
   - Our compiled C++ engine (`cpp/admixture_atlas.cpp`) scored all 425 books in `1.84s`, blindly separating 4th-century *fawāʾid* (`+44.2 yrs` too fresh) from paraphrase/abridgements (`−42.0 yrs` too old — an **`86.2-year` gap** on the vault) and showing strictly monotonic HGT across classical *rijāl* tiers (`+39%` for critic-flagged narrators).
   - Fine-tuning a 109M-parameter Classical Arabic Transformer (`CAMeLBERT-CA`) on Apple MPS lifted zero-bigram retrieval from `16.4%` to **`72.6%` (`70.2%` vault)** and ultra-hard **zero/1-rare-word** retrieval **6.5×** (`8.4% → 54.6%` vault), uncovering **`539` locked zero/1-rare-word conceptual crossings** (even literal `0`-shared-word legal rules!) and revealing that **substantive law (`Furūʿ`) crossed the Sunni–Imāmī wall primarily as conceptual paraphrase (`5×–8×` verbatim)** whereas ethics crossed verbatim and theology stayed sealed.
   - Inverting the **Customs Relabelling Operator** showed `0/436` open (`9.0%` locked) non-Alid Companion survival into Imāmī books vs. `73.5%` open (`100.0%` locked) for `ʿAlī`, and `95/95 (100%)` *rafʿ* elevation back into late Sunni books — and a **Chain-Only Orphan Detector (ZERO matn words!)** predicted `CAMeLBERT`'s unseen conceptual Sunni twins inside zero-verbatim locked *al-Kāfī* reports at **`3.18×` lift (`p = 8.06 × 10⁻²¹`)**!
   - Neutral **5-Community Network Physics** quantified massive structural divergence (`Sunni N_eff = 826` / `55%` top-5 hub survival vs. *al-Kāfī* `151` / `24%` vs. *Musnad al-Rabīʿ* `5.0` / `0.9%`) alongside a **`19`-theme Universal 5-Community Pre-Split Core** attested verbatim in every single community (`135–179 AH`).

4. **The Ibāḍī *Musnad al-Rabīʿ* breach (`> 10^51:1`, `166–173 AH`) & No Hidden Uncredited 2nd-Century Sunni *Muṣannaf*.**
   - *Musnad al-Rabīʿ* Core (`no ≤ 750`) hits `0.68–0.69` against Medinan/Maghribī *Muwaṭṭaʾ* recensions (`D = +0.74` vault vs. Basran *al-Ṭayālisī* `−0.75`), reproduces Mālik's chainless *balāgh* (`no. 697`, 18 consecutive words), ranks `#1` across all 425 books in our C++ Admixture Atlas (`61.6%` vault HGT), and carbon-dates to **`166–173 AH`** (vs. Basran *al-Ṭayālisī* `0.0%` / `81 AH`). Meanwhile, across all 295 primary Sunni books, both Verbatim Cliques and **Soft Neptune (`k=3` oral erosion, `AUC = 0.70–0.82`)** find **zero** recurring uncredited 2nd-century *muṣannaf* (`1.24%` all-corpus Neptune on vault).

## What Failed or Was Caught Honestly
- **Caught a modern-edition trap:** OpenITI's OCR of 200 AH Ibāḍī *al-Mudawwana al-Kubrā* contained modern editor footnotes quoting *Musnad al-Rabīʿ*; stripping `17,183` footnote lines cleanly revealed that al-Rabīʿ's full hadith chain occurs literally *once* (`1/5,612`) inside the later-added *Kitāb al-Ṣalāt*.
- **Caught a genre confounder in syntactic isotopes:** Even after stripping content words, spelling, and framing, a cross-book Imāmī-vs-Sunni syntactic classifier scored `0.756 AUC` on our 200 AH **Ibāḍī** null control — proving it detected *Genre* (legal Q&A vs. historical narrative), not sectarian dialect!
- **Global NMF failed book-hiding validation** and was killed; **Claim 2A's 3rd sub-clause missed (`1.37× < 1.50×`)** because border-crossers crossed into *Daʿāʾim* too (`10.3%`).

## Rebuilding Everything
```bash
PYTHONPATH=. /Users/hasee/dev/itibar/.venv/bin/python hunt/firewall/rebuild.py
```
(Add `--include-vault` with `HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1` to re-run the logged one-shot locked verifications; add `--figures-only` to regenerate all 10 figures.)
