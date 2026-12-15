# Standard hadith numbers

Arabic files from [hadith-api at df57907be35291c91ad6a6691180e22ca9920784](https://github.com/fawazahmed0/hadith-api/tree/df57907be35291c91ad6a6691180e22ca9920784/editions) (Unlicense). Rebuild with `uv run python -m itibar.numbering` from the full hadith-kg database. The command writes `out/standard_numbers.parquet` and this report. The checked-in copy under `numbering/` keeps lookup available after `make clean`.

## In plain words

Different editions can split a single record or join several together. We matched records in seven collections to standard references and left gaps where we could not make the match. The source number stays beside each match. For Mālik’s Muwaṭṭaʾ, the two numbers give the book and hadith on Sunnah.com.

## Coverage

| Book | Records | Matched | Unmatched | Anchors | Aligned | Many to one | One to many | Edition gaps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| al-Bukhārī | 7,031 | 7,015 | 16 | 4,335 | 2,503 | 31 | 146 | 406 |
| Muslim | 5,367 | 4,971 | 396 | 2,556 | 901 | 6 | 1,508 | 732 |
| al-Tirmidhī | 3,924 | 3,809 | 115 | 1,756 | 1,825 | 118 | 110 | 114 |
| Abū Dāwūd | 4,592 | 4,588 | 4 | 3,027 | 1,020 | 9 | 532 | 12 |
| al-Nasāʾī | 5,691 | 5,601 | 90 | 4,908 | 531 | 67 | 95 | 92 |
| Ibn Mājah | 4,340 | 4,332 | 8 | 3,325 | 973 | 23 | 11 | 9 |
| al-Muwaṭṭaʾ | 1,823 | 1,760 | 63 | 1,473 | 202 | 54 | 31 | 76 |

Shape columns count source records once. Edition gaps count unused file entries, including blanks, after excluding Mālik’s book-zero separators. An unmatched record lacks a defensible citation in sequence. It may be a heading, commentary, a merged passage, or an omission in the Arabic file. The reason records the failed check, without inferring a genre.

## Reading the numbers

D249 fixes the thresholds. Unique full-record matches seed the alignment. Adjacent crossing seeds return to the interval optimizer. It scores the ordered overlap of normalized chain and text together using twice the longest common subsequence length divided by combined token count. Scores measure similarity, not probability. Controls are checked after alignment. Every accepted citation is nondecreasing within its book.

The Six Books agree with the requested endpoints and controls. These checks cannot establish the editor of the underlying transcription. Extra decimal fragments outside Muslim share the parent number. Muslim uses arabicnumber (4927–4928 give 1907a–b). Missing and backward numbers are withheld. A split source record has one row per citation. Lookup returns its first link.

Yaḥyā’s final entry is 1858 in this file but [1861 in the Arabic reference](https://sunnah.com/malik/61/1). Use Sunnah.com book/hadith throughout. Count within books across file resets ([3/22](https://sunnah.com/malik/3/22)). Treat internal empty placeholders as two local positions ([15/3](https://sunnah.com/malik/15/3), [15/19](https://sunnah.com/malik/15/19)). These reconstructed offsets are an inference. Individual links have not all been verified.

All 2,328 HadeethEnc source items lack a takhrīj field and none of the attributions contains a number. Linked counts below are distinct items joined through the committed meaning-group links. There is no independent numbered agreement rate.

Musnad Aḥmad and al-Dārimī are waiting for a source.

## al-Bukhārī

Fatḥ al-Bārī / ʿAbd al-Bāqī, final base number 7,563. 15 citations cover multiple records.

Controls passed (source → citation, score) — 1 → 1 (1.0000) · 2921 → 3138 (0.9706).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.7317 / 0.9589 / 0.9879 / 1.0000 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 125 → 127 (0.7317) · 4247 → 4588 (0.7317) · 1709 → 1831 (0.7536) · 581 → 613 (0.7619) · 1462 → 1558 (0.7706).

Unmatched — no qualifying match in order (16).

HadeethEnc — 636 linked items, zero numbered comparisons, agreement unavailable.

## Muslim

ʿAbd al-Bāqī, final base number 3,033. 3 citations cover multiple records.

Controls passed (source → citation, score) — 3537 → 1907a, 1907b (0.9934).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.7470 / 0.9667 / 0.9890 / 1.0000 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 4297 → 2323e (0.7470) · 5201 → 2918b (0.7520) · 3327 → 1772b (0.7629) · 3662 → 1977e (0.7652) · 34 → 21b (0.7657).

Unmatched — missing edition number (101), no qualifying match in order (72), number out of order (223).

HadeethEnc — 745 linked items, zero numbered comparisons, agreement unavailable.

## al-Tirmidhī

Aḥmad Shākir, final base number 3,956. 48 citations cover multiple records.

Controls passed (source → citation, score) — 1569 → 1647 (0.9767).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.7221 / 0.9512 / 0.9818 / 0.9949 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 1647 → 1728 (0.7221) · 1215 → 1298 (0.7294) · 2150 → 2220 (0.7434) · 76 → 81 (0.7477) · 2801 → 2855 (0.7609).

Unmatched — no qualifying match in order (115).

HadeethEnc — 694 linked items, zero numbered comparisons, agreement unavailable.

## Abū Dāwūd

Muḥyī al-Dīn ʿAbd al-Ḥamīd, final base number 5,274. 4 citations cover multiple records.

Controls passed (source → citation, score) — 1885 → 2201 (1.0000).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.8305 / 0.9655 / 0.9922 / 1.0000 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 1875 → 2189 (0.8305) · 3725 → 4268 (0.8320) · 4 → 4, 5 (0.8427) · 3788 → 4350 (0.8462) · 1785 → 2081 (0.8608).

Unmatched — no qualifying match in order (4).

HadeethEnc — 602 linked items, zero numbered comparisons, agreement unavailable.

## al-Nasāʾī

Abū Ghudda, final base number 5,758. 30 citations cover multiple records.

Controls passed (source → citation, score) — 74 → 75 (1.0000).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.8629 / 0.9815 / 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 3101 → 3135 (0.8629) · 1217 → 1232 (0.8780) · 5473 → 5540 (0.8807) · 3681 → 3722 (0.8936) · 3682 → 3722 (0.8936).

Unmatched — no qualifying match in order (90).

HadeethEnc — 455 linked items, zero numbered comparisons, agreement unavailable.

## Ibn Mājah

ʿAbd al-Bāqī, final base number 4,341. 11 citations cover multiple records.

Controls passed (source → citation, score) — 4225 → 4227 (1.0000).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.7727 / 0.9667 / 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 1726 → 1736 (0.7727) · 1642 → 1652 (0.8169) · 2184 → 2193 (0.8235) · 827 → 836 (0.8250) · 257 → 261 (0.8444).

Unmatched — no qualifying match in order (8).

HadeethEnc — 594 linked items, zero numbered comparisons, agreement unavailable.

## al-Muwaṭṭaʾ

Sunnah.com book/hadith, opening prayer times and closing names of the Prophet. 25 citations cover multiple records.

Controls passed (source → citation, score) — 1 → 1/1 (1.0000) · 1823 → 61/1 (1.0000).

Scores (min / p5 / p25 / median / p75 / p95 / max) — 0.7351 / 0.9714 / 1.0000 / 1.0000 / 1.0000 / 1.0000 / 1.0000.

Five lowest accepted — 770 → 20/80 (0.7351) · 801 → 20/112 (0.7674) · 617 → 17/47 (0.7692) · 1239 → 29/113 (0.7797) · 1401 → 36/29 (0.7869).

Unmatched — no qualifying match in order (63).

HadeethEnc — outside the Six Books check.
