# What Crossed the Wall — Plain-English Summary

Early Muslims preserved hundreds of thousands of reports (*hadiths*) of what the Prophet Muhammad said or did, each tagged with a chain of people who passed it down. Early in Islamic history, Muslims split into distinct communities — **Sunnis**, **Imāmī (Twelver) Shīʿīs**, **Ismāʿīlī Shīʿīs**, **Zaydī Shīʿīs**, and **Ibāḍīs** — that largely stopped trusting one another's chains of transmission.

If two rival communities still preserve the *same* report in the *same* unusual words (ignoring the Qurʾān, standard prayers, and stock phrases everyone had to use), only two things can explain it: either the report was already circulating **before the wall went up**, or it **crossed the wall later** without the chains admitting it.

To map what crossed, when, and which way, we combined all **425 books** in `itibar` (`577,024` chains) with **12 public early non-Sunni books** from OpenITI (`43,174` clean reports across Imāmī, Ismāʿīlī, Zaydī, and Ibāḍī collections from 200–381 AH). We calibrated our word-matching engine on a known benchmark (Kumail Rajani's 23 reports shared between Qum's *al-Kāfī* and Qayrawān's *al-Īḍāḥ*, with **zero false positives** out of 4,803 random prayer-chapter pairs), locked half of every outside book and 20% of `itibar` away before exploring, and opened the locks once at the end.

![Map of the Five Early Islamic Communities](figures/fig0_community_firewall_map.png)

## What We Found

1. **The Sunni–Imāmī wall closed right between 148 and 183 AH — and later crossings followed opposite channels.**
   - In early Sunni books (written by 285 AH, decades *before* *al-Kāfī*), reports passing through the 5th and 6th Imams — **Muḥammad al-Bāqir (d. 118)** and **Jaʿfar al-Ṣādiq (d. 148)** — match the locked unseen half of Imāmī books **3.3× more often** (`9.1%–12.1%`) than reports from their Medinan Sunni contemporaries (*al-Zuhrī*, *Hishām b. ʿUrwa*, *Mālik*, `2.4%–2.9%`). That shows real pre-split textual overlap survived on both sides.
   - One generation later, at **Mūsā al-Kāẓim (d. 183)**, the early Sunni bridge shuts down (`0/2` early Sunni matches) — only to re-open *in reverse* a century later in late Sunni collections (`15.5%` match rate across `97` late Sunni themes, including *Ḥilyat al-Awliyāʾ* and the Fatimid-Cairo Sunni judge al-Quḍāʿī's *Musnad al-Shihāb*).
   - Inside *al-Kāfī*, our chain-blind matcher automatically rediscovered the exact known Sunni-to-Shīʿī border-crossers (*al-Sakūnī*, *Ibn al-Qaddāḥ*, *Ghiyāth b. Ibrāhīm*): on unseen locked chapters, they match Sunni books at **`22.8%`** vs **`9.4%`** for core Kufan Imāmī insiders (*Zurāra*, *Ḥarīz*, *al-Ḥalabī*, *Muḥammad b. Muslim*), even when restricted strictly to Prophetic sayings (`31.5%` vs `19.9%`).
   - **Opposite thematic permeability:** The Sunni–Imāmī wall is **3×–4.6× more open for ethics and piety (`24.1%`) than for law (`8.3%`) or theology (`5.2%`)**. The Imāmī–Ismāʿīlī (Qum–Qayrawān) wall is the exact mirror image: **more open for ritual and family law (`3.9%–4.4%`) than for ethics (`1.8%`)**, preserving the exact local order of chapters (`Z = +16.4`) from shared 2nd-century Kufan notebooks. Remarkably, even though the Ismāʿīlī jurist al-Qāḍī al-Nuʿmān lived in Mālikī Qayrawān, his *Daʿāʾim al-Islām* shows almost zero direct Mālikī *Muwaṭṭaʾ* wording (`0.24%`).

2. **The Ibāḍī *Musnad al-Rabīʿ* breach is settled: `> 10^51:1` odds against pure pre-93 AH shared stock.**
   - Scholars have disagreed on whether *Musnad al-Rabīʿ*'s heavy overlap with Mālik's *Muwaṭṭaʾ* reflects an archaic pre-split core (Brik 2021) or later borrowing/adaptation (Wilkinson 1985; Cilardo 2017).
   - Measuring real corpus cousins that actually parted at 85–100 AH gives `0.37–0.45` overlap; *Musnad al-Rabīʿ* Core (`no ≤ 750`) hits `0.68–0.69` against Medinan/Maghribī *Muwaṭṭaʾ* recensions (beating Iraqi *al-Shaybānī* at `0.51–0.53`), shares Mālik's derived word choices at `D = +0.74` on the locked vault while Basran, Kufan, and Zaydī controls swing the exact opposite way (`D = −0.44` to `−0.75`), and reproduces one of Mālik's unattributed *balāgh* reports (`no. 697`) word for word (`18` consecutive words). Its Part III appendix (`no > 750`) has no single Sunni source book.

3. **Across all 425 books in `itibar`, there is no hidden uncredited 2nd-century "Neptune" book.**
   - After removing digests and same-author works, *Muwaṭṭaʾ* ↔ *Musnad al-Rabīʿ* ranks `#1` by a mile (`Z = +54.2` open; `+38.2` vault). A minority-wording scan also caught two real pairwise Sunni conduits: Ibn Abī Zamanīn's Andalusian *Tafsīr* abridging Yaḥyā b. Sallām's Qayrawānī *Tafsīr* (`mean Dice = 0.893` vault) and Ibn Zanjawayh expanding his teacher Abū ʿUbayd's *Kitāb al-Amwāl*.
   - We validated a chain-disjoint clique detector by **hiding 4 real early books** (*Muwaṭṭaʾ*, *Ibn Abī Shayba*, *ʿAbd al-Razzāq*, *al-Ṭayālisī*) — it caught every hidden uncredited book (`5×–35×` lift). Turning it loose on the real Sunni corpus found no hidden multi-book 2nd-century *muṣannaf* (`1.14%` vault clique rate = famous short rhymed sayings and prayers).

## What Failed or Surprised Us Most
- **Caught a modern-edition trap:** OpenITI's OCR of the 200 AH Ibāḍī *al-Mudawwana al-Kubrā* contained `851` modern editor footnotes quoting *Musnad al-Rabīʿ* verbatim. Reading the Arabic caught it immediately; dropping it left `0%` footnote contamination across the remaining books.
- **Global NMF failed the book-hiding test** (canonical hubs swamped hidden books), so we killed it and built the clique detector instead.
- **A pre-registered sub-clause missed (`1.37×` vs `1.50×`)** because border-crossers (*al-Sakūnī / Ibn al-Qaddāḥ*) crossed not only from Sunnis into *al-Kāfī*, but onward into Fatimid *Daʿāʾim* as well (`10.3%`).

## Rebuilding Everything
```bash
PYTHONPATH=. /Users/hasee/dev/itibar/.venv/bin/python hunt/firewall/rebuild.py
```
(Add `--include-vault` with `HUNT_ALLOW_VAULT=1 HUNT_ALLOW_EXT_HOLDOUT=1` to re-run the logged one-shot locked verification.)
