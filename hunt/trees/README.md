# Throw the Chains Away: Rebuilding Hadith Family Trees From Words Alone

Every Islamic prophetic report (*hadith*) comes with two parts: the **words** of the saying, and a **chain of names** claiming who heard it from whom across centuries. For over a hundred years, historians have argued over whether those chains record real transmission or were stitched onto sayings later.

Here is the cleanest possible test: **throw the names away**. Look *only* at the words across 425 books and 20,745 sayings, and let standard biological tree-building algorithms reconstruct which versions must have descended from which — the way geneticists trace a virus's family tree from its DNA. Then turn the names back on and see whether the two trees match.

![Front-Page Tanglegram: Words Tree vs Chains Tree](figures/fig0_frontpage_words_vs_names.png)

To keep ourselves honest, we locked away **20% of the sayings** (`4,078` themes) in a cryptographic vault before running a single probe, computed every error bar by resampling **whole sayings** (never treating overlapping pairs as independent), planted synthetic forgers to measure what our tools can actually see, and opened the vault **once** on three pre-registered claims. **All three survived.**

## What Survived the Vault

1. **Chains that bypass a famous teacher ("diving strands") carry older ancestral words — 2.3× more than that teacher's own students:**
   A famous skeptical theory (G. H. A. Juynboll) holds that when a saying branches out from one major 2nd-century teacher (a "Common Link") and a few lone chains claim to bypass him and go straight back to an earlier Companion, those bypassing strands are late fakes ("dives") copied from the Common Link. We first caught a subtle trap — naive quartet tests get fooled by noisy paraphrasing (Long-Branch Attraction) — and then built a **noise-immune test**: hold two students `(S1, S2)` of the Common Link and an unrelated Companion's version `O` fixed, and count how many words in `O` that *both* `S1` and `S2` lost still appear in the bypassing chain `D` vs a third student `S3` of the Common Link. Adding noise or faking a dive strictly *lowers* this count (`0.56 → 0.42 → 0.31`). Real bypassing chains jump **2.3× higher** (`1.29` words; `D` beats `S3` **75.6%** open, **72.9%** locked vault), surviving a 5-way nuclear test (forcing `D` to be *shorter* than `S3`, written *earlier* than `O`, in a *different city*, with `<45%` overlap: **64.2%** vault), a 2-outgroup consensus test (**71.0%** vault), and holding equally for **lone single strands** — all the way back to **al-Zuhrī (d. 124 AH, 65%)**.

2. **Blind word-trees match the name-trees at 5.1× chance — across cities, back to 80–100 AH, and on real ancient papyri:**
   Rebuilding **9,389 full Neighbor-Joining trees** purely from words recovers **44.1%** of the claimed chain splits on both open and locked-vault splits (vs **8.7%** by chance — **5.1× lift**). Even when the chain joins two books from *different* cities while an unjoined book comes from the *same* city, words still agree with the chain **67.8%** open / **65.1%** vault (**52.0%** back to 60–125 AH vs 33.3% chance). Dropping **1,066 unseen texts** from 2nd/3rd-century papyri and early booklets into the corpus with **zero names** lands on the claimed teacher as #1 **2.3–3.0×** above chance (including **12/25 = 48.0%** on physical Chicago/Vienna papyri vs 19.3% chance) and picks the exact **student sub-clade** inside that teacher **73.9%** open / **85.9%** vault. Combining our theme-clustered cooling curve with tree topology maps the **Shannon–EKPS information horizon**: nearly two-thirds of sayings remain reconstructible back to 140 AH, whereas below 100 AH reconstructibility swings sharply (`19%` to `50%`) with the uncertain early oral loss rate.

3. **Pooling dozens of sayings uncovers early written notebooks — while planting forgers exposes what words alone cannot catch:**
   One saying is short, so we pooled hundreds of sayings per teacher (like biologists building one species tree from thousands of genes). After removing all book compilers and controlling for hop count, individual 2nd-century `(Teacher → Student)` fidelity replicates out-of-sample on the locked vault (`rho = +0.215, p = 3.8×10⁻⁴`) and blindly reconstructs **al-Zuhrī's Umayyad court written archive** (`Shuʿayb`, `ʿUqayl`, `Yūnus`, `Ṣāliḥ b. Kaysān`) separated cleanly from `Mālik`, `Ibn ʿUyayna`, and `Maʿmar`. Meanwhile, planting 5 kinds of forgers proved our phylogenetic graft detector catches silent chain-swappers with **99–100% recall in 3–5 reports** — yet real critic-accused narrators show **<3%** of a planted swapper's graft signal (they were mostly noisy embellishers, not clean silent chain-swappers). Strictly among 100% trusted narrators (zero critic circularity, zero surviving-book leakage), **graph corroboration** predicts Answer-Key failures (`AUC = 0.746` vault) and classical *ʿilal* rulings (`67.1%` vault), while wording adds no extra Answer-Key lift.

## What Died & What Surprised Us Most
- **What died:** (1) Multi-chain (*taḥwīl*) witnesses do **not** break tree-likeness or stitch halves of two versions together (`3.8%` chimeras vs `5.4%` single-chain); (2) aligned variant sites (`sites.parquet`) show short-range 1–8 word phrase linkage, not chromosome-scale recombination; (3) Tajima's molecular clock failed to detect gaps or *tadlīs* due to outgroup saturation; (4) tree-weighted ancestral reconstruction did not beat flat majority vote on unseen papyri; (5) our first full Answer-Key run leaked the surviving author's own book into `oracle_bpw` — catching and removing that leak killed the apparent `+0.08` text lift; and (6) equal-length same-cluster Companion triplets cross 50% even on the open split (`55.3% [48.5–62.1%]`), explaining why the first hunt's Companion claim died in the vault.
- **Biggest surprise:** Two back-to-back reversals — first discovering that naive diving quartets are easily faked by Long-Branch Attraction, then discovering that the noise-immune fix (`O \ (S1 ∪ S2)`) shows lone single-strand bypasses carry genuine pre-Common-Link ancestral wording all the way back to al-Zuhrī (d. 124 AH).

## Rebuild Everything in One Command
From the worktree root (`/Users/hasee/.gemini/antigravity/worktrees/itibar/blind-trees`):

```bash
PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/trees/rebuild.py
```

Pass `--include-vault` with `TREES_ALLOW_VAULT=1` to also re-run the pre-registered locked-vault check (`hunt/trees/vault_verify.py`).
