# Özgür: does each student keep his own wording?

Study: Ayşe Mutlu Özgür, "Using Isnād-cum-Matn Analysis to Verify the Authenticity of the Transmission Process of Single Strands" (*Comparative Islamic Studies* 16.1). Encoding: `labels/ilal/replication/p18.yaml` and `p18_chains.csv`. The corpus test was fixed first, in [disputes_expectations.md](disputes_expectations.md). Data: `data/ozgur_chains.csv`, `data/disputes_cases.json`, `data/disputes_corpus.json`. DECISIONS D281.

## In plain words

The Prophet was asked about women and children struck in a night raid. Juynboll made Ibn ʿUyayna the man behind this hadith. Özgür says it is al-Zuhrī, and that the lone chains beside Ibn ʿUyayna are genuine. Her evidence is one phrase. ʿAmr b. Dīnār's version answers "they are of their fathers", and al-Zuhrī's other students answer "they are of them".

- **Her sorting is real.** All {{ozgur.amr_fathers}} of ʿAmr's chains have "of their fathers". Of the {{ozgur.others}} others, {{ozgur.others_them}} have "of them".
- **Such clean sorting is common.** In the corpus a pupil's lines sort this cleanly in {{n.clean}} of {{n.cases}} cases. With the lines shuffled it would be about {{n.chance}}.
- **It shows that ʿAmr had a wording of his own.** It does not show that he had it from someone other than al-Zuhrī. Ibn ʿUyayna, who heard them both, says ʿAmr told it from al-Zuhrī.

## Our coverage

She counted 60 chains by hand. **{{ozgur.matched}} of the 60 are in our data**, each matched to a chain of its own. The missing one is no. 41, al-Ṭabarānī through Yaḥyā b. Durust from Ḥammād b. Zayd. Al-Ṭabarānī's text in our corpus gives Yaḥyā another teacher there, so it may be a slip in her diagram.

- That our largest saying also has 60 chains is a coincidence. Only {{ozgur.in_largest}} of hers are in it. The rest are spread over six more of our sayings. We split this one report into {{ozgur.sayings}}, which is a fault in our grouping. Two of those stand in groups (1194 and 325) that the committed boundary of this episode leaves out.
- We have {{ozgur.ours}} chains of the report. {{ozgur.not_hers}} are not in her diagram, and all but {{ozgur.not_hers_her_books}} of those are in books she did not use.
- One match is open to doubt. For no. 42, *Musnad* 16320, she has Ḥammād b. Zayd and our data has Ḥammād b. Salama. We have not checked which is right.

## What each student says

{{> answers}}

- **Ibn ʿUyayna** explains the two answers himself, in al-Ḥumaydī's book (d. 219). ʿAmr first told them the hadith from al-Zuhrī with "of their fathers". When al-Zuhrī came, Ibn ʿUyayna listened for it, and al-Zuhrī said only "of them". Two of his texts quote both answers for this reason.
- The one real exception among his texts is al-Tirmidhī's, which has "of their fathers".
- **"With their fathers"** is a third wording. Muslim b. Khālid has it in two of three texts. Usāma b. Zayd has "of them, or with the fathers" in one of two.

## What each side's rule predicts, and what the record says

- **Juynboll** makes Ibn ʿUyayna the common link. Then the other students' lines are later than his and should lean on his wording. They do have "of them", but so would any faithful student of al-Zuhrī. On all our books, {{ozgur.zuhri.all.two}} of al-Zuhrī's {{ozgur.zuhri.all.pupils}} pupils here have two students or more, so the count supports al-Zuhrī. On books finished by 241 it is {{ozgur.zuhri.y241.two}} of {{ozgur.zuhri.y241.pupils}}, Ibn ʿUyayna and ʿAmr, and the early books alone do not settle it.
- **Özgür** reads ʿAmr's line past al-Zuhrī as genuine, because his chains branch after him. The branching shows that ʿAmr told it. But his lines have the same wording whether they name al-Zuhrī or pass him by. So the wording marks ʿAmr and cannot say where he had it from. Ibn ʿUyayna's remark points to al-Zuhrī.

## How common is clean sorting?

We asked of every pupil with three lines or more, against at least three lines of his teacher's other pupils, whether some reading stands in at least 90% of his lines and at most 10% of the others'.

| | share of cases, averaged over {{n.sayings}} sayings |
|---|---|
| as transmitted | {{corpus.sort.clean.mean|pct}} |
| lines dealt out at random | {{corpus.sort.chance.mean|pct}} |

Only teachers who died by 200 are counted, as in the city test. The committed text did not say so for this test.

So her kind of evidence is found all over the corpus, and it is far beyond chance. In four cases out of five a pupil does not sort this cleanly. That is no sign against him, since he may simply have kept his teacher's words.

## What stays open

- Clean sorting shows that lines below a man belong together. A forged line that was then widely copied would sort just as cleanly. Whether the man himself was truthful is not in the wording.
- **Odds for lone chains.** The [answer key](../answer_key.md) checked later chains that cite eight authors, who died between 179 and 241 AH, against the books those authors left. A chain checks out when the book has the saying from the same teacher. Where one student alone has a saying from the author, his chains check out in {{odds.cite_students_1.rate|pct}} of cases. With two students it is {{odds.cite_students_2.rate|pct}}, and with three or more {{odds.cite_students_3plus.rate|pct}}. It depends on the author as well. Of the sayings that only one student tells from Mālik, {{odds.lone_malik_all.rate|pct}} are in his book. For the other seven authors it is {{odds.lone_the_other_seven_all.rate|pct}}.
- Al-Zuhrī died in 124, before all of these authors, so his own lone chains are untested. [Section 8 of the answer key](../answer_key.md#8-how-far-back-does-the-key-reach) now goes back to him, but it looks at reports that his students share. It does not say how often a report that only one of them tells is really his.
