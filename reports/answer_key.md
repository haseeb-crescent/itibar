# The answer key: later chains checked against surviving books

## In plain words

A hadith is a report about the Prophet, or about someone close to him. It comes with a **chain**: "So-and-so told me,
from So-and-so, from Mālik, from Nāfiʿ, from Ibn ʿUmar". Most of the men in these chains left no book. So when a scholar
says that a chain is sound, or that it was made up, there is usually nothing to check him against.

But a few early men did leave books that we still have. Mālik died in 179 AH, and his *Muwaṭṭaʾ* survives. Books written
centuries later still say "from Mālik, from Nāfiʿ". So we can open Mālik's book and look. If the saying is there, from
the same teacher, the later chain **checks out**. This report does that for eight such authors and
49,623 later chains. Then it uses the marks to ask how often each rule that scholars use is right.

**What we found.**

- **Most later chains check out: 69%.** Some of them come through men who handed down the
  author's book, so they may only be copies. Without those men it is 62%. As a
  comparison, take chains from other pupils of the same teachers and test them against the same books. They match
  31% of the time.
- **A report is safer when several students tell it.** This matters more than anything else we measured. With everything
  else held equal, a saying told by one student checks out 21 points less
  often than one told by three or more.
- **The critics' ratings matter too, mostly at the bottom.** Chains with a man the critics abandoned or called a liar check
  out 38% of the time, against 75% for chains
  of trusted men.
- **Later books are no worse.** Books written after 360 AH do as well as those written before 261.
- **Silence proves little.** Juynboll's rule dates a saying by the man where its chains spread out, the "common
  link". Where the rule names nobody, he took the saying to be late. We hid the early books and tried it. It
  named nobody for 86% of the sayings that *are* in a book of
  180 AH. With few chains the rule is always silent, for old sayings and for the rest alike. When it does name a man, he
  is almost always early enough: 98%.
- **Different wording proves little.** Some scholars argue that if two men's wordings differ, each must have heard the
  saying for himself. But two later versions of the *same book* often differ too. In half of the pairs at least
  14% of the words differ, and in a quarter at least
  32%.
- **An author's words can largely be recovered.** Hide his book and rebuild a saying from later versions of three or more
  students, and about 90% of the words match when the book is opened again.
- **Our test for borrowing rarely accuses the innocent, and misses most of the guilty.** It flags
  0.6% of versions in the books of men who did not need each other, and
  14% of versions that we know came through another man.

**What this cannot tell you.**

- *Not in the book* does not mean *false*. Mālik taught things he never put in the *Muwaṭṭaʾ*, and some versions of it are
  lost.
- The books run from about 135 to 241 AH. They say nothing directly about the years between the Prophet and the first books.
- The critics rated a man partly by comparing his reports with those of other students. We do something close to that. So
  when their ratings agree with our marks, it shows that their method worked on this material. It is not a second,
  independent witness.
- Nothing here says whether any hadith is authentic.

## Contents

1. [How it was done](#1-how-it-was-done)
2. [The odds, rule by rule](#2-the-odds-rule-by-rule)
3. [Do the citations check out?](#3-do-the-citations-check-out)
4. [Are the words right?](#4-are-the-words-right)
5. [How good is the dating?](#5-how-good-is-the-dating)
6. [Can we see borrowing?](#6-can-we-see-borrowing)
7. [The oldest booklet](#7-the-oldest-booklet)
8. [The predictions, scored](#8-the-predictions-scored)
9. [What others have done](#9-what-others-have-done)
10. [Limits](#10-limits)

## 1. How it was done

- **A saying** is a group of versions that share their wording. A **theme** gathers sayings that share a meaning.
- **A citation** is a chain in a later book, by another compiler, that passes through the author. It is *direct* when no
  other compiler stands between the two. Unless a table says otherwise, only direct citations are counted.
- **Checks out**: the author's surviving books have the same saying from the same teacher.
- **His transmitters** are the men known to have handed down his book, such as the twelve whose versions of the
  *Muwaṭṭaʾ* al-Jawharī used. They are listed in [the settings](../config/answer_key.yaml).
- **Two halves.** The sayings were split in two by a fixed rule. Every definition was settled on half A. Then half B was
  run once. The [predictions](answer_key_predictions.md) are scored on half B only. Other tables use both halves,
  and [the data](answer_key/odds.csv) gives each half beside them. The two halves agree closely throughout.
- **What was seen first.** A pilot had looked at all the data, and its figures were known: the rates by author, by rating
  and by number of students, how much Juynboll's rule is silent, and that later wordings are nearer the author's book than
  a fellow pupil's are. The predictions file lists them. None of them is reported as a prediction that came true.
- **Ranges** in brackets are 95% intervals. They are found by drawing the sayings again at random many times.

## 2. The odds, rule by rule

How often each rule is right, and when. The last column is the one to use on a single case. It says how many times likelier
the sign is where the claim is true than where it is not. A sign with 1.0 there tells you nothing, above 1 it speaks for
the claim, and below 1 against it.

For a citation, "true" means that it checks out. So 0.3 beside "abandoned or accused" means that such a man is about a third as
common in chains that check out as in chains that do not.

| rule | condition | what is counted | how often | compared with | times likelier |
| --- | --- | --- | ---: | ---: | ---: |
| A later chain can be trusted when it names an earlier author | all | the author's book has the saying from the same teacher | 69% (67–70) | 31%: chains of fellow pupils of the same teachers | 2.2 |
|  | not through a man who handed down the book | the author's book has the saying from the same teacher | 62% (60–63) | 31%: chains of fellow pupils of the same teachers | 2.0 |
| A chain is as good as its weakest man | weakest man between: trusted | the author's book has the saying from the same teacher | 75% (74–76) |  | 1.4 |
|  | weakest man between: weak or unknown | the author's book has the saying from the same teacher | 61% (59–64) |  | 0.72 |
|  | weakest man between: abandoned or accused | the author's book has the saying from the same teacher | 38% (31–45) |  | 0.27 |
| A saying told by several students is safer than a lone report | 1 student of the author has it | the author's book has the saying from the same teacher | 60% (58–61) |  | 0.68 |
|  | 3+ students of the author have it | the author's book has the saying from the same teacher | 77% (76–79) |  | 1.6 |
| Several students make up for a weak chain | 1 student; weakest man between: abandoned or accused | the author's book has the saying from the same teacher | 4% (2–7) |  | 0.02 |
|  | 3+ students; weakest man between: abandoned or accused | the author's book has the saying from the same teacher | 70% (61–78) |  | 1.1 |
| A report that only one student tells from an author is his | Mālik; by saying | the author's book has the saying from the same teacher | 10% (8–13) |  |  |
|  | Mālik; only trusted men between; by saying | the author's book has the saying from the same teacher | 14% (9–19) |  |  |
|  | the other seven authors; by saying | the author's book has the saying from the same teacher | 51% (50–53) |  |  |
|  | the other seven authors; only trusted men between; by saying | the author's book has the saying from the same teacher | 56% (54–58) |  |  |
| A chain that goes around the common link was made up later | through Juynboll's common link | the author's book has the saying from the same teacher | 80% (79–81) |  | 1.8 |
|  | around Juynboll's common link | the author's book has the saying from the same teacher | 61% (57–65) |  | 0.71 |
| Chains in later books are less to be trusted | later book, to 261 AH | the author's book has the saying from the same teacher | 68% (66–70) |  | 0.97 |
|  | later book, after 360 AH | the author's book has the saying from the same teacher | 69% (67–70) |  | 1.0 |
| A chain a critic rejected is not from the man it names | a critic rejected this chain | the author's book has the saying from the same teacher | 71% (66–75) |  | 1.1 |
|  | no critic is known to have | the author's book has the saying from the same teacher | 69% (67–70) |  | 0.99 |
| A slip falls onto the well-worn chain | Mālik; one student; weakest man between: trusted | a saying that is not in his book sits on one of his three best-known routes | 11% (6–17) | 24%: the same men's sayings that are in his book | 0.47 |
|  | Mālik; one student; weakest man between: weak or unknown | a saying that is not in his book sits on one of his three best-known routes | 41% (33–49) | 24%: the same men's sayings that are in his book | 1.7 |
|  | Mālik; one student; weakest man between: abandoned or accused | a saying that is not in his book sits on one of his three best-known routes | 33% (24–42) | 17%: the same men's sayings that are in his book | 2.0 |
| The author's wording can be rebuilt from later versions | 1 student | the rebuilt text shares at least 85% of its words with the book | 65% (64–66) | 29%: rebuilt from fellow pupils' versions | 2.2 |
|  | 3+ students | the rebuilt text shares at least 85% of its words with the book | 68% (66–70) | 32%: rebuilt from fellow pupils' versions | 2.1 |
| The wording differs, so they heard it separately | at least 20% of the words differ | two fellow pupils' own books differ this much | 60% | 39%: two versions from the same book differ this much | 1.5 |
|  | at least 50% of the words differ | two fellow pupils' own books differ this much | 19% | 14%: two versions from the same book differ this much | 1.3 |
| Juynboll's common link | from his books | names nobody for a saying already in a book of 180 AH | 86% (84–87) |  |  |
|  | from his books; where it names a man | he died no later than the author of a book that has the saying | 98% (95–100) |  |  |
|  | from every later book | names nobody for a saying already in a book of 180 AH | 27% (25–29) |  |  |
|  | from every later book; where it names a man | he died no later than the author of a book that has the saying | 94% (92–95) |  |  |
| Juynboll's stricter common link | from his books | names nobody for a saying already in a book of 180 AH | 97% (96–98) |  |  |
|  | from his books; where it names a man | he died no later than the author of a book that has the saying | 100% (100–100) |  |  |
| Our first split | from every later book; where it names a man below the companion | he died no later than the author of a book that has the saying | 88% (85–92) |  |  |
| The earlier link, single strands counted (Motzki) | from his books | names nobody for a saying already in a book of 180 AH | 13% (11–15) |  |  |
|  | from his books; where it names a man | he died no later than the author of a book that has the saying | 95% (94–96) |  |  |
|  | from his books; where it names a man below the companion | he died no later than the author of a book that has the saying | 90% (88–93) |  |  |
| Where the rule names nobody, the saying is late | Juynboll's common link, from his books | names nobody for a saying in no book up to 180 AH | 98% (98–98) | 86%: names nobody for a saying already in a book of 180 AH | 1.1 |
|  | Juynboll's common link, from his books; 10-19 chains | names nobody for a saying in no book up to 180 AH | 84% (82–87) | 78%: names nobody for a saying already in a book of 180 AH | 1.1 |
|  | the earlier link, single strands counted (Motzki), from his books | names nobody for a saying in no book up to 180 AH | 44% (43–45) | 13%: names nobody for a saying already in a book of 180 AH | 3.4 |
|  | the earlier link, single strands counted (Motzki), from his books; 3-4 chains | names nobody for a saying in no book up to 180 AH | 6% (5–6) | 3%: names nobody for a saying already in a book of 180 AH | 1.6 |
| A version that reads like another man's was taken from him | all | the measure flags a version that did come through him | 14% (13–16) | 1%: it flags a fellow pupil's own book | 22.9 |
|  | 10+ versions told from the man | the measure flags a version that did come through him | 28% (26–31) | 1%: it flags a fellow pupil's own book | 34.9 |

The whole table, with every condition, both halves and the ranges, is [odds.csv](answer_key/odds.csv).

Three warnings go with it:

- The signs overlap. A lone report often has a weak man in it too. Do not multiply their numbers together. Section 3 gives
  each one with the others held fixed.
- "Right" for a date only means "not too late". A rule that always named the Prophet's companion would never be wrong.
- The rates are floors. When the grouping splits one saying in two, a true match counts as a failure.

## 3. Do the citations check out?

| author (death, AH) | citations | check out | theme and teacher | without his transmitters | fellow pupils of the same teachers | sayings with 1 student | 2 | 3 or more |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mālik (179) | 11,506 | 80% | 84% | 70% | 23% | 10% | 37% | 88% |
| Ismāʿīl b. Jaʿfar (180) | 1,826 | 82% | 84% | 79% | 39% | 34% | 68% | 92% |
| al-Shāfiʿī (204) | 7,028 | 86% | 90% | 84% | 27% | 69% | 88% | 100% |
| al-Ṭayālisī (204) | 5,785 | 70% | 74% | 58% | 34% | 54% | 78% | 84% |
| ʿAbd al-Razzāq (211) | 9,925 | 54% | 59% | 53% | 39% | 37% | 52% | 60% |
| al-Ḥumaydī (219) | 2,035 | 69% | 73% | 67% | 63% | 56% | 81% | 86% |
| Ibn Abī Shayba (235) | 9,225 | 57% | 60% | 56% | 21% | 48% | 65% | 80% |
| Aḥmad b. Ḥanbal (241) | 2,293 | 62% | 69% | 59% | 46% | 61% | 76% | 83% |
| **all eight** | 49,623 | 69% (67–70) | 73% | 62% (60–63) | 31% |  |  |  |

The last three columns count sayings, not chains: of the sayings that this many students tell from him, the share that
his book has. *Fellow pupils* gives each teacher the weight he has among the author's own citations. Without that weighting
the figure for all eight is 14%.

**Look at al-Ḥumaydī.** Fellow pupils match his book nearly as often as his own citations do. About four in
five of them are from one teacher, Sufyān b. ʿUyayna, whose sayings were widely known. For him the check says little. For Mālik, Ismāʿīl b.
Jaʿfar, al-Shāfiʿī and Ibn Abī Shayba it says a lot.

**Books that survive only in part** are kept apart. Their low rates measure the missing pages:

| author (death, AH) | citations | check out | theme and teacher |
| --- | ---: | ---: | ---: |
| Ibn Wahb (197) | 11,927 | 14% (11–16) | 16% |
| Maʿmar (154) | 3,878 | 12% (10–14) | 13% |
| Isḥāq b. Rāhawayh (238) | 5,129 | 17% (15–19) | 19% |
| Saʿīd b. Manṣūr (227) | 1,239 | 24% (20–28) | 25% |
| Ibn al-Mubārak (180) | 4,156 | 25% (22–29) | 26% |

### A check from outside

Üzeyir Durmuş counted by hand how many of the reports al-Bukhārī and Muslim tell from Mālik are missing from every printed
*Muwaṭṭaʾ*. His count shows how far our rates fall short:

| sayings told from Mālik in | in a printed *Muwaṭṭaʾ*, counted by hand | check out here | saying from any teacher | theme |
| --- | ---: | ---: | ---: | ---: |
| al-Bukhārī | 387 of 416: 93% | 85% | 86% | 90% |
| Muslim | 333 of 352: 95% | 91% | 93% | 96% |

He used more versions of the *Muwaṭṭaʾ* than the three we hold, and he could match by eye what our grouping splits. So the
true rate for Mālik in these two books is some 4 to 8 points higher than ours.

### What predicts it

|  | citations | check out | points, the rest held fixed |
| --- | ---: | ---: | ---: |
| **Students of the author:** 3 or more | 24,511 | 77% (76–79) | the rest are set against this |
| 2 | 8,194 | 64% (62–66) | −12 (−15 to −10) |
| 1 | 14,999 | 60% (58–61) | −21 (−24 to −19) |
| **Weakest man between:** trusted | 20,423 | 75% (74–76) | the rest are set against this |
| ṣadūq | 6,866 | 71% (69–73) | +6 (+4 to +8) |
| weak or unknown | 7,205 | 61% (59–64) | −11 (−13 to −9) |
| abandoned or accused | 775 | 38% (31–45) | −31 (−35 to −26) |
| **Later book:** up to 261 AH | 8,961 | 68% (66–70) | the rest are set against this |
| 262–360 | 19,736 | 69% (68–70) | +4 (+2 to +6) |
| after 360 | 20,926 | 69% (67–70) | +5 (+3 to +7) |
| **Juynboll's common link:** through him | 28,403 | 80% (79–81) | the rest are set against this |
| around him | 2,726 | 61% (57–65) | −13 (−17 to −9) |

The last column compares citations that are alike in everything else in the table, and in the author. Of what these
predictors explain together, the number of students accounts for 36% on its
own, the author 29%, the common link
14%, the ratings 8%, and the age
of the book under 1%. Together they explain only 20% of
the differences between citations. Most of what makes one fail is not in this table.

- **Students make up for a weak chain.** With an abandoned man in it, a chain checks out
  4% of the time when no other student of the author has the saying, and
  70% when three or more students tell the saying. This is the
  critics' own rule of support, and here it holds.
- **Is it only that famous books have many students?** No. Counting only students who did not hand down the book, the
  gap is 25 points.
- **Chains around the common link** do worse, as Juynboll expected, by
  13 points. But 61% of them check
  out. They are not, as a class, inventions.

### Why citations fail

| the first that holds | all eight | Mālik |
| --- | ---: | ---: |
| his book has the saying, but from another teacher | 21.8% | 15.7% |
| his book has the theme from that teacher, in another saying | 10.8% | 19.8% |
| al-Jawharī's collection from twelve other recensions has it | 1.3% | 7.8% |
| a critic rejected the chain | 3.5% | 3.0% |
| it is in a list of odd reports | 0.2% | 1.1% |
| nothing here explains it | 61.6% | 52.7% |

Most failures have no explanation we can see. Some must be sayings that the author taught and did not write down. Muslim
heard Ibn Abī Shayba himself, and still only 58% of the sayings he tells from
him check out against the books we have. For 82% the books at least have the
theme.

Chains that a critic rejected check out as often as the rest (71%
against 69%). This is a weak test. The critic
was choosing between two versions of a chain, and the fault he found need not lie between the author and the later book.

### Mālik, and the well-worn chain

Sayings that only one student tells from Mālik are in his book 10% of the
time. For the other seven authors it is 51%. Why so few?

The critics had an idea. When a man's memory slips, he falls back on the famous chain: *sulūk al-jādda*, "taking the
well-worn road". For Mālik that would be Nāfiʿ from Ibn ʿUmar, Abū l-Zinād from al-Aʿraj from Abū Hurayra, and ʿAbd
Allāh b. Dīnār from Ibn ʿUmar. If so, the failures of weak men should pile up on those three routes:

| weakest man between | told by one student, not in his book | in his book |
| --- | ---: | ---: |
| trusted | 12% (7–18) | 24% (20–28) |
| ṣadūq | 19% (7–33) | 21% (17–26) |
| weak or unknown | 38% (30–45) | 24% (20–27) |
| abandoned or accused | 34% (25–42) | 17% (10–24) |

*The share of these sayings that sit on Mālik's three best-known routes.*

They do. Weak and abandoned men's failures sit there
3.0 (2.0 to 5.6) times as often as trusted men's. Where the saying is in the
book, the same comparison gives 0.95: no
difference. Each half shows it by itself (2.9 and
3.2 times).

This comparison was added after half A had been seen, so it is **exploratory**. The version we had predicted could not be
scored: too few lone sayings check out to compare with.

It does not explain the whole gap. Even among weak men, about two failures in three sit on other routes. Taking out the
books that collect odd reports changes little (11%), and
trusted men's lone reports from Mālik mostly fail too (14% are in the
book). The likeliest rest of the answer is plain: his book was the best known of all, so anything in it was told by many.
What only one man tells is mostly something else.

## 4. Are the words right?

**Rebuilding the book.** Hide the author's book. Take the later versions of a saying told from him, give each student one
vote, and build one text. Then open the book. *Likeness* is the share of words the two texts have in common.

| students | sayings | likeness to the book | without his transmitters | rebuilt from fellow pupils instead |
| --- | ---: | ---: | ---: | ---: |
| 1 | 4,650 | 0.89 (0.89–0.90) | 0.86 | 0.73 |
| 2 | 1,826 | 0.89 (0.88–0.89) | 0.86 | 0.75 |
| 3 or 4 | 938 | 0.90 (0.89–0.91) | 0.89 | 0.76 |
| 5 to 9 | 579 | 0.91 (0.90–0.92) | 0.87 | 0.74 |
| 10 or more | 185 | 0.93 (0.92–0.95) | 0.89 | 0.73 |

One version from one student is already close. That is partly because these are all sayings that check out. The gain from
more students shows better in another way. Where three or more tell a saying, a single version has a likeness of
0.82, and the text rebuilt from all of them
0.90.

**The reverse question.** Harald Motzki argued from differences in wording: if two versions differ enough, the two men did
not copy each other, so each heard the saying from their common source. How much is enough? Take pairs of later versions
that both came down through men who handed down one book. Whatever separates them, it is not separate hearing. Set them beside
the surviving books of two fellow pupils who both had the saying from one teacher.

| at least this much of the wording differs | two versions of one book | two fellow pupils' own books | times likelier |
| --- | ---: | ---: | ---: |
| 5% | 77% | 88% | 1.1 |
| 10% | 62% | 79% | 1.3 |
| 20% | 39% | 60% | 1.5 |
| 30% | 27% | 41% | 1.5 |
| 40% | 19% | 28% | 1.5 |
| 50% | 14% | 19% | 1.3 |
| 60% | 10% | 12% | 1.2 |
| 70% | 6% | 7% | 1.1 |
| 80% | 3% | 3% | 1.0 |

There is no such amount. However large the difference, it is never even twice as likely between two pupils' books as
between two versions of one book. Take one pair of each kind: the pupils' pair differs more
62% of the time, where a coin would give 50%. Forgiving shortened texts raises this
only to 67%. In texts of 15 words or fewer the two can hardly be told apart
(53%).

So "their wordings differ" is weak evidence that two men heard a saying separately. It does not follow that they *copied*
each other, and it says nothing against arguments that rest on *which* words differ.

Even Mālik's own book differs from version to version. Between two of the surviving forms, half of the sayings differ in at
least 10% of their words.

## 5. How good is the dating?

Hide every book up to 180 AH. Date each saying from the later books alone. Then open the early books. A rule is **right**
when the man it names died no later than the author of an early book that already has the saying. It is **too late** when
he died after it. This is done for 1,539 sayings that also reached
the Six Books.

| rule | books | names nobody | right | too late | right where it names a man | of those, a companion | right below the companion |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Juynboll's common link | his books | 86% (84–87) | 13% | 0.3% | 98% (95–100) | 16% | 97% |
| Juynboll's stricter common link | his books | 97% (96–98) | 3% | 0.0% | 100% (100–100) | 14% | 100% |
| Our first split | his books | 34% (32–37) | 56% | 6.2% | 90% (88–92) | 53% | 78% |
| The earlier link, single strands counted (Motzki) | his books | 13% (11–15) | 78% | 3.9% | 95% (94–96) | 49% | 90% |
| Juynboll's common link | every later book | 27% (25–29) | 66% | 4.4% | 94% (92–95) | 21% | 92% |
| Juynboll's stricter common link | every later book | 57% (55–60) | 40% | 1.4% | 97% (95–98) | 14% | 96% |
| Our first split | every later book | 2% (1–3) | 88% | 2.5% | 97% (96–98) | 75% | 88% |
| The earlier link, single strands counted (Motzki) | every later book | <1% (0–0) | 91% | 1.3% | 99% (98–99) | 78% | 93% |

- **Juynboll's rule is silent, not wrong.** On the books he used, it names nobody for
  86% of sayings that were in writing by 180. Someone who dated
  those sayings by their first appearance in his later books would be a median of
  81 years too late.
- **The earlier link speaks more often.** Motzki lets single strands count. On the same books that names a man for
  87% of the sayings, and he is early enough
  95% of the time. But about half of these men are
  companions, who cannot be too late. Below the companions it is
  90%.
- **More books help too.** With every later book instead of only his, his own rule names someone for
  73%.
- **Did the man he names make the saying up?** If so, no early book should have it without him. In
  9% (5–13) of the cases where his rule names a man, the
  hidden book does reach the companion without him. That is a small share, and it fits his view better than the other account expected.

**What silence is worth.** We compared sayings that stand in a book of 180 AH with sayings of the Six Books that no book so
early has, at the same number of chains.

| chains in his books | sayings from early books | Juynboll silent: in an early book | in none | the earlier link silent: in an early book | in none |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 165 | 100% | 100% | 100% | 100% |
| 2 | 148 | 100% | 100% | 17% | 25% |
| 3 to 4 | 234 | 100% | 100% | 3% | 6% |
| 5 to 9 | 393 | 100% | 99% | 0% | 1% |
| 10 to 19 | 373 | 78% | 84% | 0% | <1% |
| 20 or more | 226 | 40% | 51% | 0% | 0% |

Silence follows the number of chains, not the age of the saying. Below five chains his rule never speaks, whether the saying
is known to be early or not. (Being absent from the early books does not make a saying late. So this shows only that silence cannot
tell the two groups apart.) This comparison was also added on half A.

Hiding more books gives the same picture. With everything up to 241 AH hidden, his rule is silent for
95% of
8,677 sayings.

## 6. Can we see borrowing?

Our [case studies](cases/borrowing.md) ask whether a man took a saying from someone and hid it behind another chain. The measure
looks for telling words that he shares with that man's other students and not with anyone else. Until now it had only been
tried on forgeries we planted ourselves. Here there are real cases:

- **The innocent.** Two pupils of one teacher whose own books both survive, like Mālik and Ismāʿīl b. Jaʿfar, who both
  studied under ʿAbd Allāh b. Dīnār. Neither needed the other's book.
- **The guilty.** Later versions that came through the author. We cut him out of the chain, as a borrower would, and
  ask whether the measure notices.

| other versions told from the man | did come through him: flagged | fellow pupil's own book: flagged |
| --- | ---: | ---: |
| 1 or 2 | 0.9% (0.6–1.2) | 0.3% (0.1–0.6) |
| 3 to 9 | 5.4% (4.7–6.2) | 0.8% (0.5–1.1) |
| 10 or more | 28.3% (25.8–30.8) | 0.8% (0.4–1.3) |
| **all** | 14.4% (13.0–15.9) | 0.6% (0.4–0.8) |

A flag is strong evidence: it is 23.0 (17.4 to 32.4) times as common among real borrowings. On the same
sayings, which is a fairer comparison, it is 4.8 (3.2 to 7.6) times. No flag means almost nothing.
Where fewer than ten other versions exist, the measure misses more than nine in ten.

On the planted forgeries a flag was only about twice as likely where there was borrowing. The innocent here are simpler
cases, two compilers one step from their teacher, so the new figure should not simply replace the old one for routes that
part higher up.

## 7. The oldest booklet

Hammām b. Munabbih's booklet is the oldest book we have here: 137 sayings, all from the companion Abū
Hurayra. It cannot carry much.

- **Almost everything comes through one man.** 98.3% of later citations of
  Hammām from Abū Hurayra go through his student Maʿmar. The booklet itself reached us through Maʿmar's student ʿAbd
  al-Razzāq. So when 88% of the citations check out, and the wording has a likeness of
  0.94, that shows the booklet was copied faithfully from Maʿmar onward. It is no second
  witness to Hammām.
- **Outside that line there are 23 citations.** 35% (10–61) check out.
  That is too few to say anything.
- **It does show how much Abū Hurayra's pupils share.** For 97 of the
  137 sayings, later books name three or more other pupils of his. We cannot check those lines, since
  we hold no book by any of these men.
- **Some "Hammāms" are another man.** 40 chains could not have happened: the student was born too
  late. Nearly all of them have Qatāda as his teacher, and mean Hammām b. Yaḥyā, who lived later. They
  are left out.

## 8. The predictions, scored

Three accounts were written down before anything past the pilot was computed.

- **S**, the skeptical account (Joseph Schacht, Juynboll): chains grew backwards, and matches come from copying.
- **R**, real transmission: students passed on what they were taught, and failures are lost pages and slips.
- **C**, the critics' account: transmission was real and so were error and invention, and the critics' tools tell them apart.

|  | what | half B, scored | half A | S | R | C |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1a | points above fellow pupils, without the book's own transmitters | 0.48 (0.46 to 0.49) | 0.48 | not met | met | met |
| 1b | one student against three or more, the rest held fixed | -0.22 (-0.25 to -0.19) | -0.21 | met | not met | met |
| 1c | abandoned or accused against trusted, the rest held fixed | -0.32 (-0.39 to -0.23) | -0.31 | not met | not met | met |
| 1d | books after 360 against books up to 261, the rest held fixed | 0.06 (0.03 to 0.09) | 0.04 | not met | met | met |
| 1e | around Juynboll's common link against through him, the rest held fixed | -0.12 (-0.18 to -0.08) | -0.14 | unclear | not met |  |
| 1f | lone sayings on Mālik's best-known routes: failing over checking | 0.94 (0.47 to 3.64) | 1.79 | unclear | unclear | unclear |
| 1g | a critic rejected the chain: failing over checking | 0.80 (0.57 to 1.11) | 1.04 | unclear | not met | not met |
| 2a | wording rebuilt from three or more students, median likeness | 0.90 (0.90 to 0.91) | 0.90 | not met | met | met |
| 2b | the same from one student, less 2a | -0.01 (-0.02 to 0.00) | -0.01 |  | met | not met |
| 2c | two pupils' books differ more than two versions from one book | 0.64 (0.61 to 0.66) | 0.61 | unclear | not met |  |
| 3b | where his rule names a man, the hidden book goes around him | 0.10 (0.04 to 0.16) | 0.08 | unclear | not met |  |
| 3c | the earlier link, single strands counted, finds a man | 0.87 (0.85 to 0.90) | 0.87 |  | met |  |
| 3d | the same: right where it finds one | 0.96 (0.94 to 0.97) | 0.95 |  | unclear |  |
| 4a | the measure flags a fellow pupil's book as borrowed | 0.01 (0.00 to 0.01) | 0.01 | met | not met |  |
| 4 | the measure works: real borrowings flagged over fellow pupils flagged | 25.30 (16.96 to 45.34) | 20.93 | measure: met |  |  |

*Differences are in shares, so −0.22 is 22 points. A prediction is unclear when its line falls inside the range.*

- **S** was right that lone reports are weaker (1b) and that few pupils are flagged (4a). It was wrong about late books
  (1d), about the fellow pupils (1a), about the ratings (1c) and about rebuilt wording (2a).
- **R** was right that citations stand well above fellow pupils (1a), that late books are no worse (1d), that wording
  survives, even through one student (2a, 2b), and that the earlier link usually finds a man (3c). It was wrong that lone and
  weak reports would hold up almost as well (1b, 1c), that chains around the common link would do as well as the rest (1e),
  that different wording marks separate hearing (2c), and that hidden books would often go around Juynboll's man (3b). Its
  guess for flagged fellow pupils was too high (4a).
- **C** did best on what predicts failure: lone reports and discredited men (1b, 1c). It was wrong that a critic's rejection of
  a chain would show in the marks (1g), and that one student's wording would be worse (2b).

This is not a ranking. The accounts were our summaries, and they made different numbers of predictions. On 1a, had we set the
citations against fellow pupils of the same teachers in the same proportions, the gap would be about 30 points and
not 48. That is right on the line which R and C had to pass.

## 9. What others have done

We searched before calling anything new, and read some of these only through summaries.

- **Testing the common link.** Michael Cook ("Eschatology and the Dating of Traditions", 1992) took sayings about the end of
  time that can be dated by what they predict, and found that the common link often gave another date. Andreas Görke (2003)
  answered that the man *before* the common link fits better, and that the method needs many versions. Our section 5 asks
  their question with a different key, dated books, and for many more sayings.
- **Different wording as a sign of separate hearing.** Motzki built his method on it. Ayşe Mutlu Özgür (2026) applies the
  method to single strands. We know that article only from its abstract.
- **Silence.** Motzki argued against dating by silence at length. The figures here give his argument a size.
- **Written sources.** Fuat Sezgin (1956) argued that al-Bukhārī worked from written books which his chains name.
  [Üzeyir Durmuş](https://doi.org/10.30627/cuilah.470547) (2018) checked al-Bukhārī's and Muslim's reports from Mālik
  against the printed *Muwaṭṭaʾ*s by hand. That is this report's question for one author and two books.
- **Rebuilding lost books.** Ella Landau-Tasseron ("On the Reconstruction of Lost Sources", 2004) warned that later
  quotations may be second or third hand while they look direct, and may be much altered.
- **Naming an author and using his text.** The [KITAB project](https://kitab-project.org/ibnasakir/Post-5-Ibn-'Asakir's-Citation-of-Author/)
  (2023) compared the authors named in Ibn ʿAsākir's chains with the texts he reuses, and found that the one is a poor
  guide to the other.
- **Counting variants.** [Hiroyuki Yanagihashi](https://islamiclaw.blog/2021/01/11/a-note-on-the-quantitative-analysis-of-hadith/)
  counts how the variants of legal sayings grow over time, and models how chains branch.
- **The versions of the *Muwaṭṭaʾ*.** Ahmed El Shamsy ("The Ur-*Muwaṭṭaʾ* and Its Recensions", 2021) compares the complete ones
  and finds that they agree closely word for word.

We found no earlier study that marks later chains against several surviving books at this scale, or that uses such marks to
measure how often the scholars' rules are right. A search can miss things, so take this as "we found none", not "there is none".

## 10. Limits

- **The rates are floors.** Grouping by wording misses about one true match in seven, and we do not hold every version of
  each book. The hand count above shows how much this can matter.
- **Likeness is flattered.** Versions are in one saying *because* their words are alike. A version that wandered too far is in
  another saying, and is missing from section 4. This affects both kinds of pair there.
- **The number of students is not only a sign of truth.** A saying in a famous book gets more students because the book is
  famous.
- **Fellow pupils are not strangers.** They share a teacher, and sometimes his notes. That makes them a hard comparison
  for section 3, and one reason why wording cannot separate them in section 4.
- **The eight authors are not typical.** They are the men whose books were worth keeping. What holds for students of Mālik
  need not hold for students of a man nobody copied.
- **The key takes the books at their word.** It accepts that the *Muwaṭṭaʾ* is Mālik's. Norman Calder dated it later, and
  Motzki, Yasin Dutton and others answered him. If a book was still growing after its author died, later chains could match
  it for that reason.
- **The names in the chains are the source's.** Where it confuses two men, as with the two Hammāms, so do we. For the
  eight authors, 160 chains name a student who by his dates cannot have met the author. They are counted. Without them the
  main rate is 68.8% instead of 68.7%.
- **After the pilot.** Four things were added on half A, before half B was run, and are exploratory: the well-worn chain by
  rating, silence by number of chains, students counted without the transmitters, and keeping copies of the author's book in
  the borrowing test. The hand count was found after half B. [DECISIONS.md](../DECISIONS.md) D273 to D275 has the details.

## Files

- The settings: [answer_key.yaml](../config/answer_key.yaml). The predictions:
  [answer_key_predictions.md](answer_key_predictions.md).
- The data: [odds.csv](answer_key/odds.csv), one row per rule and condition, and [results.json](answer_key/results.json), every
  figure for each half and for both.
- The code: [itibar.answer_key](../src/itibar/answer_key). This page is written by its `report.py` from `page.md` and the
  stored results.
- To run it again: `make answer-key`. It needs the network one saying at a time and the text layer.
