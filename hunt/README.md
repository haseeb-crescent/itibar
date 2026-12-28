# The Longest Game of Telephone: What We Found

Imagine a game of telephone played across three continents for 500 years, where every player wrote down both the message they heard and the exact chain of people who passed it to them. The `itibar` dataset holds **748,848 versions** of Islamic prophetic reports (*hadith*) across **425 books** and **49,844 people**.

To avoid fooling ourselves, we locked away **20% of the data** (4,078 themes; 109,459 chains) in a cryptographic vault before reading a single row, built an **exact, word-for-word lossless compressor** (`hunt/compressor/scoreboard_v3.cpp`) that reconstructs all **14.6 million words** bit-for-bit in chronological book order, ran physics- and genetics-inspired probes on the open 80%, and opened the vault **once** on pre-registered claims.

## What Survived

1. **A breached sectarian firewall inside an Ibāḍī classic (*Musnad al-Rabīʿ*):**
   Sunnis, Shīʿīs, and Ibāḍīs split early and stopped trusting each other's chains. Yet when we scanned all 425 books for hidden similarity to Mālik's Medinan *Muwaṭṭaʾ* (d. 179 AH) *excluding* every chain that names Mālik, one book stood miles above every other book in Islamic history: the foundational Ibāḍī collection *Musnad al-Rabīʿ* (book 56), whose chains claim an exclusively Basran Ibāḍī line (`al-Rabīʿ ← Abū ʿUbayda ← Jābir b. Zayd`). On the untouched locked vault, it ranked **#1 out of 147 books** (`0.599` average word overlap vs `0.339` median); Mālik's single book beat the best of *all 424 non-Mālik Sunni books combined* **52.3%** of the time (vs **0.0%** for an actual Basran contemporary, *al-Ṭayālisī*). Crucially, the *Muwaṭṭaʾ* DNA sits inside **Core Parts I–II (`#1–#750`)** — dropping off a cliff at `#751` — while the Zaydī counter-control (*Musnad Zayd*) shows `0.0%` near-verbatim *Muwaṭṭaʾ* overlap.

2. **The textual freeze and lexicon glass transition, externally checked on 28 usable papyrus reports & early booklets:**
   Inverting 418,113 strictly oral paths edge-by-edge shows a real transition from high early oral word loss (~8–12% per hand-over) to near-zero loss in the 3rd century AH. *(Post-hunt audit note: the naive ±0.14% pair-level error bars ignored shared texts across pairs; resampling whole themes gives uncertainties around ±1 percentage point, and an alternative calculation found loss roughly flat at 8–10% up to 160 AH, then 4.8% in 160–180, 1.9% in 180–200, and 0.4% in 200–220 — so both "linear for 140 years" and "exact zero at 240 AH" remain open.)* Comparing against external early witnesses (`28` usable reports on real physical papyri plus early booklets known from later manuscripts; `12,001` strictly oral witnesses) ruled out modern printed-edition smoothing: 500 AH books (5.8 hops away) match those early witnesses just as closely (`0.375`) as 260 AH books (2.1 hops away, `0.383`). Across this freeze, rare words suffered the worst oral erosion and jumped **+28 to +34 percentage points**, while Quranic verses and legal commands were already semi-frozen.

3. **Multi-branch chain compression eliminates the ghost gap — and separates accused narrators as a group:**
   Our verified lossless compressor shrank 11.86M open words from `9.84` bits/word (no chains) and `8.39` (1 shuffled chain) down to **`6.00` bits/word** using 10 chain relatives. *(Post-hunt audit note: the earlier "chains beat the oracle" headline was not a fair race because the chain model read ten earlier texts while the oracle read one, and ten shuffled texts were not run in Scoreboard v3. In a rough check in bits/word: one text by chain `6.67`, best single text `5.62`, ten random texts from the same theme and companion `5.58`, ten by chain `4.91`. Chains genuinely help, though most of the win over the single-text oracle came from reading ten texts — and once you have ten relatives by chain, also seeing the single best text in the corpus saves almost nothing: `4.91 → 4.90`, or `5.996 → 5.978` in Scoreboard v3.)* Without reading a single narrator's name, the chain-blind surprise score assigns **`+1.13` extra bits/word (`Z = +16.4` on the locked vault)** on average to texts carried by critic-accused narrators compared to trusted texts of the exact same theme, era, and length — a clear **group** signal, though noisy one text at a time (in a matched pair of one accused and one trusted text, the odder one is the accused narrator's **58%** of the time, vs 50% by coin flip).

## What Failed (And Why That Matters)

- **The 30–90 AH same-cluster Companion signal failed the vault:** On the open split, two strictly disjoint cross-city Successors of the same Companion beat a same-city opponent from a different Companion `59.7%` of the time (`Z = +6.67`). On the locked vault (176 themes), it collapsed to **`50.35% ± 5.56%`** (though broader theme-level distinctiveness remained `57.7%`, `Z = +3.46`). Locking the vault saved us from publishing a false breakthrough.
- **Same-book adjacent bleed (`Z = +8.56`) died in 4 minutes:** Restricting to full texts (dropping partial commentary excerpts that share omissions) collapsed `D = +0.315` to `D = +0.059` (noise).
- **Also flopped:** Cross-book ABBA–BABA diving contamination (`D ≈ 0`), within-narrator *tadlīs* × *ʿan* drift gap, two-phase variance bimodality, scribal homoeoteleuton eyeskip (`0.90–0.98×`), and book-time rare-to-common lexical regularization.

## What Surprised Us Most

Two reversals of intuition: (1) as a group, accused fabricators didn't mostly steal existing texts verbatim onto fake chains — they left **higher-entropy outlier texts** detectable without reading a single narrator's name (though only 58% accurate one matched pair at a time); and (2) once a compressor reads ten chain relatives, **the "ghost gap" to the single best text in the corpus vanishes** (`4.91 → 4.90` in the rough check; `5.996 → 5.978` bits/word in Scoreboard v3).

## Rebuild Everything in One Command

From the worktree root (`/Users/hasee/.gemini/antigravity/worktrees/itibar/open-hunt`):

```bash
PYTHONPATH=. ~/dev/itibar/.venv/bin/python hunt/rebuild.py
```

Add `--include-vault` with `HUNT_ALLOW_VAULT=1` to also re-run the pre-registered vault verification.
