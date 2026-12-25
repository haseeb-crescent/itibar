# Su: can a line around the common link be dated by its wording and its city?

Study: I-Wen Su, "The Merits and Limits of Isnād-Cum-Matn Analysis in Dating Deep Dives" (*Comparative Islamic Studies* 16.1). Encoding: `labels/ilal/replication/dives.yaml`. The test on the corpus was fixed first, in [disputes_expectations.md](disputes_expectations.md). The look at her own eight lines was not. Data: `data/disputes_corpus.json`, `data/disputes_cases.json`. DECISIONS D280.

## In plain words

Some chains go round the common link of a hadith and reach an older authority by another way. Su dates such a line by whose wording it shares, and she notices that wording goes by region. Her examples are "the best three after the Prophet" and "the ten promised Paradise".

- **Region is real, but weak.** Across 7,535 sayings, two pupils of one teacher are more alike when they come from the same city. The gain is an eighth of what one more shared man in the chain adds. By the reading we fixed beforehand, that is too little to date a single line.
- **Her own example points the same way, on few lines.** Outside Iraq, 16 of 21 lines call the three the best or say "we preferred". In Iraq 2 of 7 do. Seven Iraqi lines illustrate the pattern and cannot prove it.
- **Shared wording alone does not show copying.** Of her eight borrowed lines, five hold a quarter or more of the wording of the man they are said to be modelled on. But for the ten promised Paradise, so do nearly a third of the other lines.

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

| Line around the common link | Modelled on, by her account | versions | share of that man's own wording it holds | other lines that hold a quarter or more | the earlier borrowing measure (D220) |
|---|---|---|---|---|---|
| al-Ḥasan b. Dīnār | Abū Muʿāwiya | 1 | 0% | 2 of 11 | no sign |
| Yūsuf b. al-Mājishūn | ʿAbd al-ʿAzīz al-Mājishūn | 1 | 40% | 0 of 11 | looks borrowed |
| Ṣāliḥ b. Mūsā al-Ṭalḥī | Hilāl b. Yasāf | 3 | 22% | 11 of 34 | no sign |
| Abū Maʿshar Najīḥ | Hilāl b. Yasāf | 1 | 17% | 11 of 34 | no sign |
| ʿUbayda b. Muʿattib | Hilāl b. Yasāf | 2 | 53% | 10 of 34 | no sign |
| al-Kalbī | ʿAbd al-Raḥmān b. Ḥumayd | 2 | 35% | 10 of 34 | no sign |
| al-Naḍr al-Khazzāz | Hilāl b. Yasāf | 13 | 52% | 10 of 34 | no sign |
| Suhayl b. Abī Ṣāliḥ | Hilāl b. Yasāf | 27 | 29% | 11 of 34 | no sign |

The last column is the borrowing measure of the first case studies ([borrowing.md](borrowing.md)). It misses about two planted dives in three, so "no sign" clears nobody. Both measures single out the same line.

- **Yūsuf b. al-Mājishūn** is the clearest case. His line holds two fifths of his cousin's own wording, and none of the other lines holds a quarter. The two chains share nobody but the Companion, so one teacher's wording does not explain it. That fits her reading, a text kept in the family. Who took it from whom is not visible, and there is one version to go by.
- **Al-Ḥasan b. Dīnār** shares only the idea of counting with Abū Muʿāwiya, and in another form of the verb. Our measure finds nothing else in common.
- **The lines on the mountain.** ʿUbayda and al-Naḍr hold about half of Hilāl's own wording, and Suhayl more than a quarter. But Hilāl has only four readings of his own: "on Ḥirāʾ", "stand firm", "the tenth" and "I testify". Some of the other lines have the mountain too, and some have the other two. Ṣāliḥ and Najīḥ do not reach a quarter.
- **Two of these can be separated a little.** Al-Naḍr's chain (from Ibn ʿAbbās) and Suhayl's (from Abū Hurayra) share no narrator at all with Hilāl's. A common teacher is not on record for them. What is left is borrowing, or a wording that was simply well known.
- **Al-Kalbī** holds a third of ʿAbd al-Raḥmān b. Ḥumayd's own wording. But the lines that hold most of it go back to other Companions, Ibn ʿUmar above all. In our data, counting Abū ʿUbayda among the ten is not ʿAbd al-Raḥmān's mark alone.

## What stays open

- For Yūsuf's line the wording favours a tie to his cousin. For al-Ḥasan b. Dīnār, Ṣāliḥ and Najīḥ we do not find the shared wording. For the other four, the wording is there but is not special to the man it is said to come from.
- Cities are taken from the narrator table, first place listed. Many men lived in several.
- The size of the regional effect is an average. In a report like the best three, where a city had its own slogan, it can be much larger. The test does not say how to recognise such reports beforehand.
- How often lines around a common link are genuine at all comes from the answer key (`reports/answer_key.md`), which is not on main yet. **Odds: pending.**
