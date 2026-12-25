# Su: can a line around the common link be dated by its wording and its city?

Study: I-Wen Su, "The Merits and Limits of Isnād-Cum-Matn Analysis in Dating Deep Dives" (*Comparative Islamic Studies* 16.1). Encoding: `labels/ilal/replication/dives.yaml`. The test on the corpus was fixed first, in [disputes_expectations.md](disputes_expectations.md). The look at her own eight lines was not. Data: `data/disputes_corpus.json`, `data/disputes_cases.json`. DECISIONS D280.

## In plain words

Some chains go round the common link of a hadith and reach an older authority by another way. Su dates such a line by whose wording it shares, and she notices that wording goes by region. Her examples are "the best three after the Prophet" and "the ten promised Paradise".

- **Region is real, but weak.** Across 7,535 sayings, two pupils of one teacher are more alike when they come from the same city. The gain is an eighth of what one more shared man in the chain adds. By the reading we fixed beforehand, that is too little to date a single line.
- **Her own example points the same way, on few lines.** Outside Iraq, 16 of 21 lines call the three the best or say "we preferred". In Iraq 2 of 7 do. Seven Iraqi lines illustrate the pattern and cannot prove it.
- **Shared wording alone does not show copying.** Of her eight borrowed lines, five hold a quarter or more of the wording that is special to the man they are said to be modelled on. But none of the eight is the line most like his. For each of them, at least one other line is closer.

## What each side's rule predicts

- **Su.** A borrowed line carries the wording of the man it was modelled on, and of his city.
- **The objection.** Two pupils of one teacher share his wording too, and neither copied the other. Likeness counts for her only where it goes beyond what the chains explain.

## The city, across the corpus

We took one teacher and one saying at a time and compared his pupils two by two. All pairs have the same teacher, stand in different books, and never meet again lower down.

| pairs of pupils of one teacher | share of wording in common |
|---|---|
| from the same city | 0.4427 |
| from different cities | 0.4273 |
| **difference** | **0.0154** (0.0121 to 0.0188) |
| difference when the cities are dealt out at random | 0.0 |
| what one more shared man in the chain adds | 0.1231 |

The first two rows are worth noticing by themselves. Two pupils of the same teacher have on average more than two fifths of their wording in common, whatever their cities. That is the level a line must rise above before its likeness says anything about copying.

## Her eight borrowed lines

| Line around the common link | Modelled on, by her account | versions | share of that man's own wording it holds | likeness to his nearest version | its place among the other lines | the earlier borrowing measure (D220) |
|---|---|---|---|---|---|---|
| al-Ḥasan b. Dīnār | Abū Muʿāwiya | 1 | 0% | 0.20 | 5 of 12 | no sign |
| Yūsuf b. al-Mājishūn | ʿAbd al-ʿAzīz al-Mājishūn | 1 | 40% | 0.40 | 2 of 12 | looks borrowed |
| Ṣāliḥ b. Mūsā al-Ṭalḥī | Hilāl b. Yasāf | 3 | 22% | 0.28 | 27 of 35 | no sign |
| Abū Maʿshar Najīḥ | Hilāl b. Yasāf | 1 | 17% | 0.28 | 25 of 35 | no sign |
| ʿUbayda b. Muʿattib | Hilāl b. Yasāf | 2 | 53% | 0.57 | 6 of 35 | no sign |
| al-Kalbī | ʿAbd al-Raḥmān b. Ḥumayd | 2 | 35% | 0.51 | 4 of 35 | no sign |
| al-Naḍr al-Khazzāz | Hilāl b. Yasāf | 13 | 52% | 0.60 | 5 of 35 | no sign |
| Suhayl b. Abī Ṣāliḥ | Hilāl b. Yasāf | 27 | 29% | 0.33 | 19 of 35 | no sign |

The fourth column counts only wording that few other lines have. The next two compare whole texts, on a scale from 0 (nothing in common) to 1 (the same text), and give the line's place when all lines are ranked by that. The last column is the borrowing measure of the first case studies ([borrowing.md](borrowing.md)). It misses about two planted dives in three, so "no sign" clears nobody.

- **Yūsuf b. al-Mājishūn** is still the clearest case, though less clear than we first wrote. His line has a pair of phrases, "we made nobody equal to him" and "we ranked nobody above another". Of the lines here only his cousin's has both. The two chains share nobody but the Companion, so one teacher's wording does not explain it. That fits her reading, a text kept in the family. But taken as a whole his text is not the one most like his cousin's. Suhayl's is slightly closer. Who took it from whom is not visible, and there is one version to go by.
- **What we corrected.** This report first said that none of the other lines holds a quarter of the cousin's own wording. That is no evidence. Wording counts as a man's own only when few others have it, so the others hold little of it by design. [The Nāfiʿ file](nafi_file.md#what-was-wrong-with-our-first-reading) explains the fault. Yūsuf's own two fifths are not touched by it, because the line under test is left out when we decide what is special to the other man.
- **Al-Ḥasan b. Dīnār** shares only the idea of counting with Abū Muʿāwiya, and in another form of the verb. Our measure finds nothing else in common.
- **The lines on the mountain.** Al-Naḍr and ʿUbayda hold about half of Hilāl's own wording, and Suhayl more than a quarter. As whole texts they stand fifth, sixth and nineteenth of 35. And Hilāl has only four readings of his own: "on Ḥirāʾ", "stand firm", "the tenth" and "I testify". Some of the other lines have the mountain too, and some have the other two. Ṣāliḥ and Najīḥ do not reach a quarter.
- **Two of these can be separated a little.** Al-Naḍr's chain (from Ibn ʿAbbās) and Suhayl's (from Abū Hurayra) share no narrator at all with Hilāl's. A common teacher is not on record for them. What is left is borrowing, or a wording that was simply well known.
- **Al-Kalbī** holds a third of ʿAbd al-Raḥmān b. Ḥumayd's own wording. But the lines that hold most of it go back to other Companions, Ibn ʿUmar above all. In our data, counting Abū ʿUbayda among the ten is not ʿAbd al-Raḥmān's mark alone.

## What stays open

- For Yūsuf's line one pair of phrases favours a tie to his cousin, and the text as a whole does not settle it. For al-Ḥasan b. Dīnār, Ṣāliḥ and Najīḥ we do not find the shared wording. For the other four, the wording is there but is not special to the man it is said to come from.
- Cities are taken from the narrator table, first place listed. Many men lived in several.
- The size of the regional effect is an average. In a report like the best three, where a city had its own slogan, it can be much larger. The test does not say how to recognise such reports beforehand.
- **Odds.** The [answer key](../answer_key.md) checked later chains that cite eight authors, who died between 179 and 241 AH, against the books those authors left. A chain checks out when the book has the saying from the same teacher. A chain that goes around Juynboll's common link checks out in 61% of cases, and one that goes through it in 80%. So there, most lines around the link are borne out, though fewer than those through it. Su's lines part from the others at the Companions, long before these authors, and the key does not test that period.
- **What a sign of borrowing is worth.** The same key ran the measure in the last column on versions that are known to come through another man. It flagged 14% of them, and 0.6% of the books of fellow pupils. So the flag on Yūsuf's line counts for something, and "no sign" on the other seven for almost nothing. The key warns that these cases are simpler than lines that part higher up, as Su's do.
