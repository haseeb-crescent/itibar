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

## Execution Results (Filled Immediately After Single Run)
*Pending pre-registration commit.*
