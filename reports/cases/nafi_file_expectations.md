# The Nāfiʿ file: what each side expects

Committed before any count or wording measure was run on Juynboll's list of 51 traditions. The results are in [nafi_file.md](nafi_file.md).

**What was already known.** This is not a blind test on questions 1 to 3. A pilot of 24 December counted 49 traditions that Mālik has from Nāfiʿ, as a stand-in for the list. On the nine books it found two or more other pupils with two students each in 27 of 49. Under the strict reading Mālik passed in 3 and some other pupil in 13. Another pupil stood in a book finished by 211 AH in 34. Question 4, on the wording, had not been tried on any tradition but the alms of Ramadan.

## The two accounts

**Juynboll (1993), in his strongest form.** Mālik put these traditions into circulation under Nāfiʿ's name. Later men wanted the same tradition without owing it to Mālik, so they gave it a line of their own through another pupil of Nāfiʿ. So:

1. Few or none of the other pupils have several pupils of their own. He looked through 1,088 items and found no tradition with "two or more".
2. Where lines through other pupils do multiply, that proves nothing by itself. The men who invented one line could invent several, and later books hold more of them.
3. The other lines should therefore be late: absent from books finished near Mālik's time, or present only through men the critics rejected, or only through the men he blames.
4. The words should give it away. Whoever makes a line for a known text starts from the text. The other pupils' versions should carry the wording that is Mālik's own, and Mālik's version should look like the source of the rest.

**Motzki (2010), and those who take Nāfiʿ as the real source.** Mālik is one pupil among several. So:

1. Several other pupils have several pupils of their own.
2. A rule applied to everyone alike does not single Mālik out.
3. The other lines are already in the oldest books, through men nobody blames.
4. Each pupil has his own wording. The others hold Mālik's own words no more often than they hold each other's, and Mālik's version is no nearer the middle than anyone else's.

## What is counted

The match of his entries to our data is in `labels/ilal/replication/nafi_match.yaml`. The main table is the 51 traditions. His three extra ones are shown and not counted.

**Question 1.** The number of Nāfiʿ's pupils besides Mālik who have two students or more, on his nine books, on books finished by 241, by 261, and on all books. His condition is met when it is two or more.

**Question 2.** The same count under three readings, each applied to Mālik and to everyone else.

| reading | a pupil of Nāfiʿ counts when |
|---|---|
| two | he has two students |
| strict | he has two students who each have two of their own |
| known elsewhere | he has two students who have two of their own, here or in at least three of our other reports. This is the allowance Juynboll gives Mālik's pupils on p. 236 |

**Question 3.** For each other pupil: the oldest book with his line, whether that line runs through narrators the critics accept, and whether someone other than the men Juynboll blames carries it. Blamed are Ḥammād b. Zayd for Ayyūb, Qutayba for al-Layth, and for ʿUbayd Allāh all six he names anywhere: Abū Dāwūd, Musaddad, Ibn Abī Shayba, al-Nasāʾī, Ibn Rāhwayh and Yaḥyā al-Qaṭṭān.

**Question 4.** Mālik's wording is the text of the *Muwaṭṭaʾ* itself. A reading is a word, or a small word joined to the word beside it, so "upon the people" is one reading. A reading is *Mālik's own* when at least half of the *Muwaṭṭaʾ* texts hold it and the other pupils hold it at most a quarter of the time. Rare words weigh more than common ones. Each pupil counts once.

- *Held*: a pupil holds Mālik's own wording when his versions carry a quarter or more of it. A tradition where Mālik has fewer than three readings of his own cannot be read this way.
- *Missing*: the share of the wording common to two or more other pupils that a man lacks. If all were modelled on one man, he lacks the least. We rank Mālik among the pupils, from 0 (lacks least) to 1.

**Where the cut of a quarter comes from.** Motzki sorted eleven pupils of Nāfiʿ by hand on the alms of Ramadan. We tuned the measure on that tradition until it was usable, so its fit there is not evidence. The seven other pupils he traces to the man named hold 0 to 17% of Mālik's own wording. The two he calls later composites hold 35% and 44%. Al-Ḍaḥḥāk's short version holds none and his long one, which Motzki doubts, 12 to 39%. The cut sits in the gap. Of 50 versions known to come through Mālik in later books, 48 pass it. Of 96 versions that do not come through Nāfiʿ, 8 do. Round 2's own readings had failed on this check, because they compare only versions that already line up closely. The measure cannot pick out Ibn Abī Rawwād, whose text Motzki traces to Abū Saʿīd's hadith: his is the version that leans most towards Abū Saʿīd's, but only by a thin margin. So nothing here will say that a pupil's text came from another Companion.

**Controls.** The same questions are asked with every other pupil in Mālik's place. Versions through Mālik in later books show what descent from him looks like. Versions that never touch Nāfiʿ show what chance and a shared subject produce. Mālik's surviving book, ranked among the versions of his own pupils, shows what a true source looks like on the second measure.

## What would decide it

**Juynboll is vindicated** if, on his nine books, his condition is met in five of the 51 or fewer. Failing that, he is vindicated on the words if both of these hold:

- in more than half of the traditions that can be read, at least half of the other pupils hold Mālik's own wording;
- Mālik's average rank on *missing* lies nearer to the rank of his book among his own pupils than to 0.5.

**Juynboll is refuted on this list** if all of these hold:

- his condition is met in more than half of the 51 on his nine books;
- in more than half, a line through another pupil, with narrators the critics accept, is already in a book finished by 211;
- the other pupils hold Mālik's own wording no more often than they hold each other's;
- the 95% interval of Mālik's average rank includes 0.5 or lies above it.

**Anything else is a split result**, and will be reported as one: which traditions look like his account, which do not, and which cannot be read.

## What this cannot show

- If every pupil repeats Mālik word for word, nothing is left that is Mālik's own. A faithful common source and wholesale copying then look the same, and the tradition is marked as unreadable.
- A forger who changed the wording on purpose would pass as a separate hearing.
- That the other pupils' versions are not modelled on Mālik's does not show that Nāfiʿ said it, and still less that Ibn ʿUmar or the Prophet did.
