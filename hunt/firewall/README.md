# What Crossed the Wall — Plain-English Summary

Early Muslims preserved hundreds of thousands of reports (*hadiths*) of what the Prophet Muhammad said or did, each tagged with a chain of people who passed it down. Early in Islamic history, Muslims split into distinct communities — **Sunnis**, **Imāmī (Twelver) Shīʿīs**, **Ismāʿīlī Shīʿīs**, **Zaydī Shīʿīs**, and **Ibāḍīs** — that largely stopped trusting one another's chains of transmission.

If two rival communities still preserve the *same* report in the *same* unusual words (ignoring the Qurʾān, standard prayers, and stock phrases everyone had to use), only two things can explain it: either the report was already circulating **before the wall went up**, or it **crossed the wall later** without the chains admitting it.

To map what crossed, when, and which way, we combined all **425 books** in `itibar` (`577,024` chains) with **17 public early non-Sunni books** from OpenITI (over `74,000` clean parsed reports across Imāmī, Ismāʿīlī, Zaydī, and Ibāḍī collections from 200–460 AH, including *al-Kāfī*, *al-Faqīh*, *Tahdhīb al-aḥkām*, *al-Istibṣār*, *Daʿāʾim al-Islām*, *Sharḥ al-Akhbār*, *Amālī Aḥmad*, and *Kitāb Sulaym*). We calibrated on a known benchmark (Kumail Rajani's 23 reports shared between Qum's *al-Kāfī* and Qayrawān's *al-Īḍāḥ*, with **zero false positives** out of 4,803 random prayer-chapter pairs), locked half of every outside book and 20% of `itibar` away, and verified two rounds of pre-registered claims (`8` of `9` full `SURVIVED`, `1` `PARTIAL`).

![Map of the Five Early Islamic Communities](figures/fig0_community_firewall_map.png)

## What We Found

1. **The Sunni–Imāmī wall closed right between 148 and 183 AH — and later crossings followed opposite channels and a Buyid–Fatimid reverse corridor.**
   - In early Sunni books (written by 285 AH), reports passing through **Muḥammad al-Bāqir (d. 118)** and **Jaʿfar al-Ṣādiq (d. 148)** match the locked unseen half of Imāmī books **3.3× more often** (`9.1%–12.1%`) than their Medinan Sunni contemporaries (*al-Zuhrī*, *Hishām b. ʿUrwa*, *Mālik*, `2.4%–2.9%`), and our text-only molecular clock dates those matches right to **~141 AH**.
   - One generation later, at **Mūsā al-Kāẓim (d. 183)**, the early Sunni bridge shuts down (`0/2` early Sunni) — then re-opens *in reverse* a century later along a **Buyid–Khurāsān–Fatimid corridor** (*al-Tadwīn fī Akhbār Qazwīn*, *Ḥilyat al-Awliyāʾ*, *Musnad al-Shihāb* of Fatimid Cairo, *Shuʿab al-Īmān* of Nishapur: **`44.3%` vs. `17.2%` null = `2.58×, Z = +7.71`** on locked unseen holdouts!).
   - Inside *al-Kāfī*, our chain-blind matcher automatically rediscovered known Sunni-to-Shīʿī border-crossers (*al-Sakūnī*, *Ibn al-Qaddāḥ*, *Ghiyāth*: **`22.8%`** vs **`9.4%`** for core Kufan Imāmīs on locked chapters), while Sunni crossings peak in **ethics/piety (`24.1%`)** and Ismāʿīlī *Daʿāʾim* crossings peak in the **exact opposite topics — ritual and family law (`3.9%–4.4%`, chapter-order synteny `Z = +16.4`, near-zero Mālikī pull `0.24%`)**.
   - **Invisible Paraphrase-Only Smuggling:** Training a custom contrastive neural retriever (`InfoNCE` MLP) on low-overlap Arabic hadith paraphrases lifted zero-bigram retrieval from `0.0%` to `18.4%–20.0%` (`R@10`) and uncovered **`104` locked unseen crossings with ZERO shared verbatim bigrams** (`exact_tract ≤ 2`) that exact-word matchers are 100% blind to.
   - ***Kitāb Sulaym b. Qays* Strata:** Painting the book sequentially exposed a sharp structural seam — a unique polemical desert in the middle (`Q3: 6.1%` locked) versus a multi-community surge in the final fifth (`Q5: 12.6%` locked = **`2.08×, p = 0.029`**).

2. **First-Ever Shīʿī Freezing Curve & Blind Reconstruction of Lost 2nd-Century Kufan Notebooks (*Uṣūl*).**
   - Even after eliminating direct quotes and requiring **zero shared narrators below the 148–160 AH compiler**, cross-book Imāmī pairs (*al-Kāfī*, *al-Faqīh*, *Tahdhīb*) preserve **`0.786–0.797`** word overlap at `140–195 AH` on unseen locked holdouts — **+5.5 to +7.5 points higher** than contemporaneous Sunni branching (`0.711–0.742`), consistent with early written Kufan *uṣūl*.
   - Reconstructing the lost 2nd-century Kufan ancestor via Multiple Sequence Alignment strictly from Qum and Baghdad — 100% blind to Fatimid Qayrawān — beats the average individual Imāmī book at predicting unseen Qayrawān texts in **`62.2%–77.3%`** of clusters.

3. **The Ibāḍī *Musnad al-Rabīʿ* breach is settled by both ABBA–BABA (`> 10^51:1`) and a Bayesian CTMC Radiocarbon Clock (`166–173 AH`).**
   - Real corpus cousins that parted at 85–100 AH score `0.37–0.45`; *Musnad al-Rabīʿ* Core (`no ≤ 750`) hits `0.68–0.69` against Medinan/Maghribī *Muwaṭṭaʾ* recensions (`D = +0.74` vault vs. Basran *al-Ṭayālisī* `−0.75`), reproduces Mālik's chainless *balāgh* (`no. 697`, 18 consecutive words), and scores `sum(dLL) = +2,486` open / `+667` vault on exact two-pass Felsenstein HGT (clocking at **`166–173 AH`** vs. Basran *al-Ṭayālisī* `0.0%` vault HGT / `81 AH`). Its Part III appendix (`no > 750`) has no single Sunni source book.

4. **Across all 425 Sunni books, even "Soft Neptune" (3 hops of pre-160 AH oral erosion) finds NO hidden uncredited 2nd-century *muṣannaf*.**
   - After removing digests, *Muwaṭṭaʾ* ↔ *Musnad al-Rabīʿ* stands alone (`Z = +54.2` open / `+38.2` vault).
   - Both our Phase 1 verbatim clique detector and our Phase 2 **Continuous Felsenstein Orbital Soft-Neptune detector** — which still catches hidden early books even after **3 hops of pre-160 AH oral erosion (`AUC = 0.70–0.82`)** — find **zero** recurring uncredited multi-book cluster in the real unmodified Sunni corpus (`1.4%` open / `2.5%` vault).

## What Failed or Was Caught Honestly
- **Caught a modern-edition trap:** OpenITI's OCR of 200 AH Ibāḍī *al-Mudawwana al-Kubrā* contained modern editor footnotes quoting *Musnad al-Rabīʿ*; stripping `17,183` footnote lines cleanly revealed that al-Rabīʿ's full hadith chain occurs literally *once* (`1/5,612`) inside the later-added *Kitāb al-Ṣalāt*.
- **Caught a genre confounder in syntactic isotopes:** Even after stripping content words, spelling, and framing, a cross-book Imāmī-vs-Sunni syntactic classifier scored `0.756 AUC` on our 200 AH **Ibāḍī** null control — proving it detected *Genre* (legal Q&A vs. historical narrative), not sectarian dialect!
- **Global NMF failed book-hiding validation** and was killed; **Claim 2A's 3rd sub-clause missed (`1.37× < 1.50×`)** because border-crossers crossed into *Daʿāʾim* too (`10.3%`).

## Rebuilding Everything
```bash
PYTHONPATH=. /Users/hasee/dev/itibar/.venv/bin/python hunt/firewall/rebuild.py
```
(Add `--include-vault` with `HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1` to re-run both logged one-shot locked verifications; add `--figures-only` to regenerate all 7 figures.)
