# The Longest Game of Telephone: What We Found

Imagine a game of telephone played across three continents for 500 years, where every player wrote down both the message they heard and the exact chain of people who passed it to them. The `itibar` dataset holds **748,848 versions** of Islamic prophetic reports (*hadith*) across **425 books** and **49,844 people**.

To avoid fooling ourselves, we locked away **20% of the data** (4,078 themes; 109,459 chains) in a cryptographic vault before reading a single row, built an **exact, word-for-word lossless compressor** (`hunt/compressor/scoreboard_v3.cpp`) that reconstructs all **14.6 million words** bit-for-bit in chronological book order, ran physics- and genetics-inspired probes on the open 80%, and opened the vault **once** on pre-registered claims.

## What Survived

1. **A breached sectarian firewall inside an Ibāḍī classic (*Musnad al-Rabīʿ*):**
   Sunnis, Shīʿīs, and Ibāḍīs split early and stopped trusting each other's chains. Yet when we scanned all 425 books for hidden similarity to Mālik's Medinan *Muwaṭṭaʾ* (d. 179 AH) *excluding* every chain that names Mālik, one book stood miles above every other book in Islamic history: the foundational Ibāḍī collection *Musnad al-Rabīʿ* (book 56), whose chains claim an exclusively Basran Ibāḍī line (`al-Rabīʿ ← Abū ʿUbayda ← Jābir b. Zayd`). On the untouched locked vault, it ranked **#1 out of 147 books** (`0.599` average word overlap vs `0.339` median); Mālik's single book beat the best of *all 424 non-Mālik Sunni books combined* **52.3%** of the time (vs **0.0%** for an actual Basran contemporary, *al-Ṭayālisī*). Crucially, the *Muwaṭṭaʾ* DNA sits inside **Core Parts I–II (`#1–#750`)** — dropping off a cliff at `#751` — while the Zaydī counter-control (*Musnad Zayd*) shows `0.0%` near-verbatim *Muwaṭṭaʾ* overlap.

2. **The 140-year linear cooling curve of human memory (60–240 AH), confirmed on untouched ancient papyri:**
   Using **seismic tomography** — inverting 418,113 strictly oral paths edge-by-edge — we measured the exact word loss of each human hand-over decade by decade. Rather than jumping around early and stopping at 200 AH, word loss fell on a remarkably clean linear ramp from **~11–14% per hand-over (60–120 AH)**, remained strictly positive through **200–240 AH (`+1–2%/hop`)**, and hit **exact zero at 240–360 AH** (`+0.03% ± 0.14%` on the locked vault). Comparing against **24 unseen ancient papyri and early booklets** (`12,001` strictly oral witnesses) ruled out modern printed-edition smoothing: 500 AH books (5.8 hops away) match untouched ~200 AH papyri just as closely (`0.375`) as 260 AH books (2.1 hops away, `0.383`). Across this freeze, rare words suffered the worst oral erosion and jumped **+28 to +34 percentage points**, while Quranic verses and legal commands were already semi-frozen.

3. **Lossless phylogenetic compression beats the oracle — and spots accused fabricators blindfolded:**
   Our verified lossless compressor shrank 11.86M open words from `9.84` bits/word (no chains) and `8.39` (shuffled chains) down to **`6.00` bits/word** using real multi-branch chains — actually **beating** a chain-blind single-best oracle (`6.10` bits/word) on both open and locked-vault splits. And without ever looking at a single name on a chain, the compressor's chain-blind surprise score assigns **`+1.13` extra bits/word (`Z = +16.4` on the locked vault)** to texts carried by narrators whom early critics accused of lying or fabricating, compared to trusted texts of the *exact same theme, era, and length*.

## What Failed (And Why That Matters)

- **The 30–90 AH same-cluster Companion signal failed the vault:** On the open split, two strictly disjoint cross-city Successors of the same Companion beat a same-city opponent from a different Companion `59.7%` of the time (`Z = +6.67`). On the locked vault (176 themes), it collapsed to **`50.35% ± 5.56%`** (though broader theme-level distinctiveness remained `57.7%`, `Z = +3.46`). Locking the vault saved us from publishing a false breakthrough.
- **Same-book adjacent bleed (`Z = +8.56`) died in 4 minutes:** Restricting to full texts (dropping partial commentary excerpts that share omissions) collapsed `D = +0.315` to `D = +0.059` (noise).
- **Also flopped:** Cross-book ABBA–BABA diving contamination (`D ≈ 0`), within-narrator *tadlīs* × *ʿan* drift gap, two-phase variance bimodality, scribal homoeoteleuton eyeskip (`0.90–0.98×`), and book-time rare-to-common lexical regularization.

## What Surprised Us Most

Two reversals of intuition: (1) accused fabricators didn't mostly steal existing texts verbatim onto fake chains — they left **high-entropy outlier texts** detectable without reading a single narrator's name; and (2) once chains are weighted by seismic tomography and causal text length, **99.7% of the "ghost gap" between real chains and the oracle vanishes** (`5.996` vs `5.978` bits/word).

## Rebuild Everything in One Command

From the worktree root (`/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt`):

```bash
PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/rebuild.py
```

Add `--include-vault` with `HUNT_ALLOW_VAULT=1` to also re-run the pre-registered vault verification.
