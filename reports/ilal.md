# The critics' case files: do the verdicts track the record?

The books of ʿilal are the early hadith critics' casebooks. This bucket reads four of them as an answer key: al-Dāraquṭnī's ʿIlal and Tatabbuʿ, Ibn Abī Ḥātim's ʿIlal (his father Abū Ḥātim and Abū Zurʿa), and al-Tirmidhī's al-ʿIlal al-kabīr (largely al-Bukhārī). Part 1 segmented and labelled them in two model families and adjudicated the labels. This part resolves the names, links each case to its report, maps the corpus chains onto the critic's versions, and runs the tests. The plan, predictions and gates were committed first ([reports/ilal_predictions.md](ilal_predictions.md)); the brief is [docs/prompts/ilal.md](../docs/prompts/ilal.md). Scores come from the held-out half, run once with frozen code ([reports/ilal/tests/frozen.json](ilal/tests/frozen.json)). The final labels are the headline; the Claude and Codex labels are run beside them. When later evidence leans away from a verdict, it is said so, and never that the critic was wrong.

## Scorecard (held-out half)

| test | account | prediction | n (final) | final | Claude | Codex | moves |
|---|---|---|---:|---|---|---|---|
| T1 | Juynboll | the pivot is the common link in a majority of cases | 2,778 | not met | not met | not met | no |
| T1 | Özkan | the pivot is the common link in a minority, and below it in a majority of the cases near one | 377 | met | met | met | no |
| T1 | Juynboll (variant) | a common link or a partial one in a majority of cases | 2,778 | met | met | met | no |
| T2 | later rules | acceptance is a majority | 958 | not met | not met | not met | no |
| T2 | early critics | acceptance is a minority, and materially higher with at least as many lines and with the special student | 958 | unclear | unclear | unclear | no |
| T3 | S | no material excess against the majority, and no material firm-leaning difference | 280 | unclear | unclear | unclear | no |
| T3 | R | no material excess against the majority, and agreement a majority where the verdict followed the majority | 280 | met | met | met | no |
| T3 | C | a materially positive excess against the majority, and firm materially above leaning | 280 | not met | not met | not met | no |
| T4 | C | (a) and (b) materially above the placebo, and (b) meets the pass bar | 107 | not met | not met | not met | no |
| T4 | S | (b) no material difference from the placebo | 107 | not met | unclear | not met | **yes** |
| T5(c) | S | no material excess | 8 | too few | too few | too few | no |
| T5(c) | R | no material excess | 8 | too few | too few | too few | no |
| T5(c) | C | a materially positive excess | 8 | too few | too few | too few | no |
| T6 (exploratory) | R | no material difference within strata (exploratory) | 2,737 | not met | – | – | – |
| T6 (exploratory) | C | distrusted materially lower within strata (exploratory) | 2,737 | met | – | – | – |

The accounts (the plan's §1): **S**, the skeptic: the verdicts are coherent among themselves but carry no information about transmission beyond what the critics could count. **R**: careful counters whose verdicts track the visible majority of good lines, and nothing beyond it. **C**, the critics' own account: the verdicts carry knowledge beyond counting, and the critics' stated confidence is calibrated. T6 reads 3b's nodes and the narrator grades, not the ʿilal labels, so it has one score.

## In plain words

An ʿilal book is a critic's casebook. A student asks about a report that reached him in two forms, and the critic says which form is the sound one and, often, why. Here is one, from Ibn Abī Ḥātim's book (case 2071). Five men transmitted a report from Ḥumayd, from Anas, about the Prophet visiting a sick man. Ibn Abī Ḥātim asked his father, Abū Ḥātim, and Abū Zurʿa about it. Both answered: «the sound version is from Ḥumayd, from Thābit, from Anas». So Ḥumayd heard it from Thābit, and those who dropped Thābit fell short, because Ḥumayd often left his source out.

We asked three questions of about 8,000 such cases.
1. **Where is the disagreement?** The critic's pivot, the man whose students disagree (here, Ḥumayd), is almost never the point where the whole family of chains first branches, the network's common link. It is usually lower down: a famous transmitter whose students split. Juynboll thought the pivot and his common link came very close. By his own, stricter rule they are the same man more often, but still in a minority.
2. **What did they weigh?** Mostly, the critics chose the version carried by better-graded students, by the student closest to the teacher, and by more independent lines. These are things they could count. But in more than a quarter of choices, none of those favoured the version they picked.
3. **Does the later record side with them?** Look at the books written after a critic died: do their new, independent lines carry the version he preferred? Abū Ḥātim's choice was the minority when he died: two lines for the Thābit version, three for the other. Afterwards, five of six new lines carried his version. Across all such against-the-crowd verdicts, though, this is no more than what happens when the 'preferred' version is picked by coin toss. The later record mostly continued whatever split existed at the critic's death. It agrees with him where he went with the majority, and not beyond.

*Added after the scored run (§17).* **Which way did they lean?** When two versions differed only in whether the report was raised to the Prophet or stopped at a companion, the critics chose the stopped one 87% of the time. When one chain was connected and the other broken, they chose the broken one 65% of the time. They suspected the fuller, neater version, because a careless transmitter tends to tidy a report up. Take al-Tirmidhī's case 81. Wuhayb transmitted a report with an unnamed man in the chain; Mālik and others had it without him. al-Bukhārī leaned toward Wuhayb's longer chain. When he died, one independent line carried it against seven. All sixteen lines written later carry the shorter chain. So the later record moved away from him. But that is what we would see if he was wrong, and also what we would see if he was right and later transmitters dropped the unnamed man as they went. The later record cannot tell those apart.

Splitting T3 by direction shows where this matters. Where a critic preferred a broken chain over a connected one, later lines moved away from his choice by more than chance would (14 points). That is the tidying both readings expect. Where he preferred a longer chain, as al-Bukhārī did here, there is no pattern across cases (within a point of chance), so case 81 is one case, not a trend. This test omits stopped versions. The climb study looks for them separately.

In the held-out cases the pivot was the common link in 7.8% of the original tests (using a companion bundle where possible) and 8.3% by wording. The share at a partial common link fell from 74.5% to 53.3%. Another version of the dispute can fall in a different saying in the same theme.

What this cannot show. A critic who memorised vast numbers of routes may have known chains that were only written down later, so this is not a test of foresight. The later books are a sample of what survived, and this test leaves out versions stopped at a companion. And a match between the critics and Ibn Ḥajar's grades is the tradition agreeing with itself. What the tests do show is that the critics were careful, consistent counters who knew where disagreements sat. Whether their firm verdicts fared better than their hesitant ones, the data are too thin to say.

## 1. Sources and labels

| work | cases | other entries | verdicts | firm | prefer a version |
|---|---:|---:|---:|---:|---:|
| al-Dāraquṭnī, al-ʿIlal | 4,125 | 3 | 7,354 | 63.8% | 62.5% |
| al-Dāraquṭnī, al-Tatabbuʿ | 203 | 10 | 241 | 39.0% | 29.5% |
| Ibn Abī Ḥātim, ʿIlal | 2,805 | 35 | 3,436 | 76.5% | 59.6% |
| al-Tirmidhī, al-ʿIlal al-kabīr | 604 | 113 | 742 | 53.8% | 27.5% |

The two model families read every case independently (part 1, D192-D207). Their agreement before adjudication, on the fields the tests use ([reports/ilal/agreement.md](ilal/agreement.md) has all of them):

| field | cases | agree | κ |
|---|---:|---:|---:|
| outcome of the first verdict on d1 | 6,135 | 93.4% | 0.82 |
| confidence class | 6,135 | 94.9% | 0.88 |
| preferred version (both prefer) | 4,635 | 89.2% | – |
| pivot of d1 (skeleton) | 6,500 | 82.7% | – |
| concerns the words | 6,135 | 98.3% | 0.74 |

The hand-checked gold for the labels (`labels/ilal/gold_haseeb.md`) is deferred: it was not waited for. Its absence means the label sets are compared with each other, not with a hand reading. That is why every test is run on all three.

## 2. Names and links

**Names** (step 3, D209). Every quoted narrator is resolved against the narrator table, jointly within a dispute, constrained by the case's companion, the pivot's teachers and students, generation and death years. Unresolved names are kept as text with the reason. Final labels, by role:

| role | names | high | high or medium |
|---|---:|---:|---:|
| pivot | 9,880 | 96.7% | 97.6% |
| carrier | 36,791 | 85.0% | 87.5% |
| route | 55,785 | 84.6% | 89.1% |
| companion | 7,589 | 91.3% | 96.2% |
| blamed | 2,182 | 76.6% | 82.5% |

By work:

| work | names | high or medium |
|---|---:|---:|
| al-Dāraquṭnī, al-ʿIlal | 86,812 | 90.1% |
| al-Dāraquṭnī, al-Tatabbuʿ | 2,479 | 85.9% |
| Ibn Abī Ḥātim, ʿIlal | 20,085 | 88.0% |
| al-Tirmidhī, al-ʿIlal al-kabīr | 2,851 | 90.8% |

**Links** (step 4, D210). Each case is linked to a meaning group and companion from its companion, pivot, carriers and opening words. Final labels, cases of kind `case`:

| work | cases | high | high or medium |
|---|---:|---:|---:|
| al-Dāraquṭnī, al-ʿIlal | 4,125 | 82.8% | 91.9% |
| al-Dāraquṭnī, al-Tatabbuʿ | 203 | 69.0% | 85.7% |
| Ibn Abī Ḥātim, ʿIlal | 2,805 | 56.6% | 86.5% |
| al-Tirmidhī, al-ʿIlal al-kabīr | 604 | 40.1% | 84.3% |

Not linked (ambiguous 806, below_score 22, no_evidence 11). `ambiguous` means two reports score within the margin; those cases are kept and not used.

**Gold.** 50 links drawn by a keyed hash were read once by Claude in this session: the group is right in 49 of 50, group and companion in 47 of 50, and every `high` link was right (`labels/ilal/link_gold.jsonl`).

## 3. The chains under each version

Every chain of a linked report that passes through the pivot is placed in the version whose route it follows, in a tie, or in `other` (step 5, D211). Supplemental chains count only at positions decoded at high confidence, and only with words that match the report (D212). Lines are the network's vertex-disjoint lines from the pivot's student to the book point. Book copies never count. Each chain is dated, and four exclusions decide what each critic could see (D213).

| labels | disputes with chains | chains | in a version | tied | other | unsettled | supplemental |
|---|---:|---:|---:|---:|---:|---:|---:|
| final | 8,526 | 344,847 | 55.9% | 15.4% | 23.2% | 5.5% | 52,295 |
| claude | 7,554 | 311,965 | 58.2% | 13.1% | 23.4% | 5.3% | 46,503 |
| codex | 7,988 | 326,273 | 56.3% | 15.9% | 22.4% | 5.5% | 48,866 |

**Gate G3.** Chains through a carrier the critic names for one version, placed in his version (alone or in a tie), development half:

| labels | placed in his version | his version alone | chains | disputes | bar 70% |
|---|---:|---:|---:|---:|---|
| final | 83.9% | 62.1% | 55,208 | 3,054 | pass |
| claude | 82.9% | 65.7% | 54,396 | 2,878 | pass |
| codex | 84.1% | 62.2% | 51,820 | 2,873 | pass |

## 4. Gates

Shown on the development half before the held-out run (step 8; the plan's §9):

| labels | G1: random-label runs counted as insight (bar ≤ 10%) | G2: placebo (b) hit rate (bar ≤ 20%) | G3: named chains placed (bar ≥ 70%) | result |
|---|---:|---:|---:|---|
| final | 0 of 200 (0.0%) | 9.6% | 83.9% | all pass |
| claude | 0 of 200 (0.0%) | 4.0% | 82.9% | all pass |
| codex | 0 of 200 (0.0%) | 9.8% | 84.1% | all pass |

Every gate passes on every label set, so every test the plan scores is scored.

## 5. T1: is the critic's pivot the network's common link?

**Unit.** 2,778 top-level disputes with a resolved pivot, in reports that have a common link (359 more have none). Common links are the companion report's (unit K) on oral chains, the network's `base` variant.

| the pivot is | final | Claude | Codex |
|---|---:|---:|---:|
| exact | 7.8% [6.6, 9.0] | 6.9% [5.8, 8.1] | 7.5% [6.4, 8.8] |
| partial | 74.5% [72.4, 76.5] | 75.3% [73.4, 77.1] | 74.1% [72.1, 76.1] |
| one off student | 2.8% [2.2, 3.5] | 2.5% [1.9, 3.1] | 2.9% [2.3, 3.6] |
| one off teacher | 1.6% [1.1, 2.1] | 1.4% [1.0, 1.9] | 1.5% [1.0, 2.0] |
| above | 1.3% [0.9, 1.8] | 1.1% [0.7, 1.6] | 1.2% [0.9, 1.7] |
| below | 7.9% [6.8, 9.1] | 8.3% [7.2, 9.5] | 7.9% [6.8, 9.0] |
| elsewhere | 4.1% [3.3, 5.0] | 4.4% [3.5, 5.3] | 4.9% [3.9, 5.8] |

- **Juynboll** (the common link is the classical madār): the pivot is the common link in 7.8% [6.6, 9.0] of disputes: a minority, so **not met**. Counting partial common links as well, 82.3% [80.6, 83.9] (the variant is met).
- **The common link here is this project's, not his** (added later, D266). His own rule is stricter. On the development half the pivot is his common link in 20.9% of disputes, against 8.0% for ours: more often, and still a minority ([common_link_rules.md](common_link_rules.md), result 6).
- **Özkan** (they differ, systematically): the pivot is rarely the common link, and where it sits on a chain near one, it is below it (or its student) in 78.8% [74.3, 83.0]: **met**.
- With the whole bundle's common links (`full`): the common link 8.1%, a partial one 73.8%.

**How they differ.** The critic's pivot is almost always a branching point (a partial common link, 74.5%), and almost never the topmost one. Of the 2,070 partial-link pivots, 64.0% sit below the nearest common link and 27.7% are its students; 2.1% sit above it. The madār is where the versions part, and that is usually a man some generations after the common link: a disagreement among a well-known transmitter's students, about a report that had already branched above him. The network's common link is where the whole bundle first branches. The critics' pivot is where the dispute is.

![T1](../figures/fig22_ilal_pivot_cl.png)

## 6. T2: how did they decide?

**Unit.** 2,506 verdicts between versions (3,311 preferred-against-rejected pairs), each version measured at the critic's horizon. The share of pairs, among those that differ on the ground, in which the verdict picks the version the ground favours:

| the verdict picks | final | Claude | Codex |
|---|---:|---:|---:|
| more lines | 59.8% [57.0, 62.4] | 60.8% [58.2, 63.4] | 59.0% [56.3, 61.6] |
| better grade | 77.1% [74.5, 79.6] | 78.7% [76.2, 81.1] | 78.6% [75.8, 81.3] |
| special student | 74.4% [72.4, 76.4] | 74.0% [71.9, 76.1] | 76.3% [74.2, 78.3] |
| unfamiliar route | 68.8% [63.1, 74.4] | 70.2% [65.4, 75.4] | 69.5% [63.5, 74.9] |
| townsman | 68.1% [63.9, 72.5] | 67.2% [62.9, 71.1] | 69.4% [65.4, 73.8] |

Grades are Ibn Ḥajar's Taqrīb levels. He drew on these critics, so the grade column is partly the critics agreeing with themselves. The special student is the student who carries the largest share of the pivot's reports; al-Ḥāzimī's and Ibn Rajab's tiers are not encoded in the repository.

A logistic model on the paired differences predicts the verdict in 75.7% of held-out folds (50% by chance; folds by hadith). In 28.8% [26.8, 30.9] of pairs no counted ground favours the preferred version: these are the cases no rule here explains. Something else decided them: the critics' other indicators (qarāʾin), or grounds the labels and the corpus do not record. The frozen code counts the *familiar* route as a ground in the residual, the opposite of the pick above; §17 gives the residual with the unfamiliar route, post hoc.

![T2](../figures/fig23_ilal_grounds.png)

**Scored: the early critics against the later rules.** 958 disputes in which a trustworthy narrator's version adds (raises 257, connects 395, adds a narrator 306) and the other does not.
- The adding version is accepted in 37.4% [33.8, 40.5]: a minority. The later rule (ziyādat al-thiqa maqbūla) predicted a majority: **not met**.
- The early critics' account predicted a minority that depends on number and on special students. Acceptance with at least as many lines minus with fewer: -2.5 [-10.1, +5.1] points. With the special student minus without: +9.2 [+2.2, +15.3] points. The special student matters; number is unclear, so the prediction as a whole is **unclear**.

## 7. T3: does the later record side with the verdicts?

**Unit.** Verdicts between versions with at least one new later line: 901 on the held-out half (final labels), 280 of them against the majority at the critic's horizon. Shares are of new independent lines in books written after the critic died, excluding copies, records that name him, chains with him on them, and routes the case itself names.

| labels | verdicts | against the majority | shift (points) | placebo shift | excess | agreement where he followed the majority |
|---|---:|---:|---:|---:|---:|---:|
| final | 901 | 280 | -5.2 [-9.1, -1.0] | -4.6 [-6.5, -2.5] | -0.6 [-3.7, +2.7] | 86.0% [82.7, 89.0] |
| claude | 925 | 274 | -4.8 [-8.6, -0.8] | -4.2 [-6.1, -2.2] | -0.6 [-4.0, +2.8] | 85.6% [82.3, 88.5] |
| codex | 892 | 285 | -4.2 [-8.0, -0.2] | -3.6 [-5.4, -1.5] | -0.6 [-3.8, +2.4] | 84.9% [81.3, 88.0] |

- **Against the majority**, the later record's shift toward the preferred version beyond persistence is -5.2 [-9.1, -1.0] points. The random-label placebo, on the same cases and evidence, gives -4.6 [-6.5, -2.5]. The excess is -0.6 [-3.7, +2.7] points: no material excess. Where a critic preferred the version that was the minority when he died, the later written record does not lean toward his choice any more than toward a version picked at random.
- **Where he followed the majority**, the later record agrees: 86.0% [82.7, 89.0] of new lines carry his version. Over all verdicts, agreement 56.5% [52.1, 60.7] against persistence 57.4% [54.3, 60.5].
- **Scores** (final labels): S unclear (no excess, but the calibration difference is not inside the margin), R **met**, C **not met**. The same on all three label sets.

![T3](../figures/fig24_ilal_against_majority.png)

**Calibration.** Agreement beyond the placebo, by stated confidence (points). Declining verdicts almost never name a preferred version, so `declines` has no row:

| confidence | final | Claude | Codex |
|---|---:|---:|---:|
| firm | +0.2 [-2.4, +2.7] (n 770) | +1.2 [-1.4, +3.8] (n 783) | -0.3 [-2.8, +2.1] (n 752) |
| leaning | -3.2 [-8.9, +1.8] (n 131) | -3.1 [-8.4, +2.3] (n 142) | -1.7 [-6.7, +3.4] (n 140) |
| firm − leaning | +3.4 [-2.1, +8.9] | +4.2 [-1.7, +9.8] | +1.4 [-4.3, +6.9] |

Firm verdicts are followed by slightly more later agreement than leaning ones (+3.4 [-2.1, +8.9] points), but the interval spans zero and is too wide to rule out a material difference either way. That is why S scores unclear: there are only 131 leaning verdicts with later evidence.

![calibration](../figures/fig25_ilal_calibration.png)

**By defect type** (final labels; described, not scored; types with at least 20 verdicts):

| defect | verdicts | beyond the placebo | against the majority | excess |
|---|---:|---:|---:|---:|
| raf waqf | 121 | -18.1 [-23.2, -13.8] | 73 | -0.2 [-1.5, +0.6] |
| wasl irsal | 213 | -8.1 [-14.5, -1.6] | 80 | -4.9 [-12.5, +2.2] |
| other teacher | 543 | +3.8 [+0.9, +7.1] | 131 | +4.4 [-1.2, +10.4] |
| extra narrator | 300 | +0.7 [-3.3, +4.6] | 87 | -2.3 [-8.4, +4.9] |

Raised against stopped (`raf_waqf`) stands apart: -18.1 [-23.2, -13.8] points beyond the placebo. That is the corpus, not the critics. The grouped reports are raised to the Prophet, and the mapping gives a stopped version only chains of its own form (D211), so a version stopped at a companion draws on the supplemental chains alone: none of the 507 held-out verdicts preferring a stopped version has a line at the critic's horizon. The excess, which compares like with like, is near zero there. §17 drops these verdicts.

**By chapter** (the user's ruling 3; law against the rest, by the report's level-1 chapter):

| chapters | verdicts | beyond the placebo | excess against the majority |
|---|---:|---:|---:|
| law chapters | 448 | +0.5 [-3.4, +4.1] | +1.0 [-3.5, +6.3] |
| the rest (against law chapters) | 453 | -1.0 [-4.2, +2.1] | -2.1 [-6.0, +2.2] |
| narrow law chapters | 50 | +0.7 [-6.0, +9.0] | +2.4 [-4.4, +13.5] |
| the rest (against narrow law chapters) | 851 | -0.3 [-2.8, +2.1] | -0.8 [-4.1, +2.8] |

Law and the rest look alike: neither shows an excess.

## 8. T4: do our tools see the wording defects the critics named?

**Unit.** 276 named phrases of two or more words in 179 verdicts about the words; 111 phrases (92 verdicts) occur in a text of the linked report. Each phrase has 10 placebo phrases of the same length and rarity from the same report's texts.

| labels | check | phrases | hit | placebo | above placebo (points) |
|---|---|---:|---:|---:|---:|
| final | (a) in some full texts, not others | 109 | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | +0.0 [+0.0, +0.0] |
| final | (b) enters on a named line | 107 | 15.9% [7.6, 25.2] | 7.0% [4.1, 10.5] | +8.9 [+0.5, +18.7] |
| final | (c) quoted in one text, frame in another | 109 | 37.6% [27.0, 49.6] | 16.9% [12.3, 21.9] | +20.7 [+11.3, +31.6] |
| claude | (a) in some full texts, not others | 51 | 98.0% [93.8, 100.0] | 98.0% [93.8, 100.0] | +0.0 [+0.0, +0.0] |
| claude | (b) enters on a named line | 47 | 6.4% [0.0, 14.9] | 5.5% [2.6, 8.7] | +0.9 [-5.6, +9.1] |
| claude | (c) quoted in one text, frame in another | 51 | 29.4% [16.7, 42.0] | 19.6% [13.2, 26.7] | +9.8 [-1.5, +20.4] |
| codex | (a) in some full texts, not others | 110 | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] | +0.0 [+0.0, +0.0] |
| codex | (b) enters on a named line | 108 | 17.6% [9.9, 25.0] | 6.0% [3.0, 9.7] | +11.6 [+4.0, +18.8] |
| codex | (c) quoted in one text, frame in another | 110 | 40.0% [29.2, 51.5] | 15.5% [11.5, 19.8] | +24.5 [+13.5, +36.5] |

- **(a)** cannot separate anything: in every tested report some full text lacks any given phrase, named or not. It is reported as the plan defined it (D215).
- **(b)**, the instrument check: the named words enter at a man the critic names in 15.9% [7.6, 25.2] of phrases, against 7.0% [4.1, 10.5] for placebo phrases: +8.9 [+0.5, +18.7] points above. That is above the placebo, but below the committed pass bar (30%, and 10 points above): the pass bar is **not met**. So C's prediction is **not met**, and S's (no difference) is **not met** either. The detectors see the critics' wording defects more often than chance, but too rarely to serve as the check that replaces the compilers' notes. On the Claude labels, with half as many phrases, (b) is no better than the placebo, and S's score is unclear: this answer moves between label sets.
- **(c) and (d)** are described, not scored. Over all found phrases, (c) is 37.6% [27.0, 49.6] against 16.9% [12.3, 21.9] for the placebo. Restricted to the idrāj verdicts it was built for, there are only 9 phrases: 33.3% against 10.0%. Taṣḥīf (d): 5 phrases are named in taṣḥīf verdicts, 1 could be tested, and 0 has a second named form or a same-skeleton variant in the report.
- **The alternative text attribution** (`alt_chains`, D132) could not be run: (b) reads 3b's entry nodes, which 3b computed under D132 only. Rerunning 3b under the other rule is outside this bucket.

![T4](../figures/fig26_ilal_detectors.png)

By the defect named (figure 26; described, phrases counted once per kind): (b) does best on the defects it was built to see, idrāj 44% against 8% (n 9) and raised or stopped 42% against 11% (n 12), both small samples. It is near the placebo for additions, ziyāda 9% against 8% (n 33), and between the two for the rest, other 15% against 8% (n 68).

## 9. T5: the critics against each other

| labels | (a) Abū Ḥātim and Abū Zurʿa | (b) the same report in two works | (d) blamed against Taqrīb level |
|---|---:|---:|---|
| final | 74.4%, κ 0.49 (n 133) | 72.7% (n 139) | ρ 0.08 [0.04, 0.11] (3,576 narrators) |
| claude | 75.2%, κ 0.44 (n 129) | 74.6% (n 130) | ρ 0.09 [0.05, 0.13] (3,374 narrators) |
| codex | 71.4%, κ 0.45 (n 133) | 74.8% (n 131) | ρ 0.05 [0.01, 0.08] (3,551 narrators) |

- **(a)** Abū Ḥātim and Abū Zurʿa, contemporaries who answered the same questions, agree on the outcome and preferred version in about three disputes of four, with moderate κ. About half the pairs are one joint answer recorded for each man; §17 splits them.
- **(b)** Where two works judge the same report and pivot, they agree about three times in four. The pairs with most cases: al-Dāraquṭnī (ʿIlal) and Abū Ḥātim: 78.1% (n 73); al-Dāraquṭnī (ʿIlal) and Abū Zurʿa: 68.4% (n 38); al-Dāraquṭnī (ʿIlal) and al-Bukhārī: 81.8% (n 11); al-Dāraquṭnī (ʿIlal) and al-Dāraquṭnī (Tatabbuʿ): 40.0% (n 5); Abū Ḥātim and al-Bukhārī: 100.0% (n 3). Later critics read earlier ones (al-Dāraquṭnī knew Ibn Abī Ḥātim's book), so this is not independent agreement.
- **(c), scored:** al-Dāraquṭnī's Tatabbuʿ against the version in the Ṣaḥīḥ. Only 8 of its verdicts have any new line written after 385, so every account's prediction is **too few**. On the evidence there is, the versions he preferred gained 8 new lines and the versions in the Ṣaḥīḥ 6.
- **(d)** The more often a narrator is blamed in the ʿilal, the weaker his Taqrīb level, but only slightly: two instruments of one tradition, which cohere weakly.

## 10. T6: trusted against distrusted lines in trees of the same shape

3b round 2 found that companion nodes whose branches are all trusted pass the wording test more often than nodes with a distrusted branch: 56.4% [52.2, 60.6] against 46.8% [43.2, 50.2] on its held-out half (-9.6 [-15.1, -4.0] points, reproduced here). Compared only within strata of the same number of branches, versions, testable depth and compilers:

|  | nodes | unstratified | within strata |
|---|---:|---:|---:|
| both halves | 2,737 | -9.9 [-13.7, -6.3] | -12.5 [-17.6, -8.0] |
| 3b's held-out half | 1,319 | -9.6 [-15.3, -4.3] | -10.2 [-18.7, -3.2] |

**The gap survives the shape controls** (exploratory: both halves were already used by 3b). C's prediction is met and R's is not, as exploratory scores. A distrusted line sorts less cleanly than a trusted one in trees of the same shape.

## 11. T7: the replication set

**little_2022** (Little 2022, ʿĀʾisha's marital age; encoded from the author's open summary before this run, `labels/ilal/replication/little_2022.yaml`). Our reports: group 333 (66 texts), group 2431 (7 texts), group 535 (5 texts), group 2408 (4 texts), group 4563 (3 texts), group 10312 (3 texts); 571 chains.

| kind of conclusion | the study | our network | agree |
|---|---|---|---|
| hub | Hishām b. ʿUrwa (super common link) | ʿĀʾisha is the common link; Hishām is a partial common link | 0 of 1 |
| other common links | Isrāʾīl, al-Aʿmash, Ismāʿīl b. Abī Khālid, Muḥammad b. ʿAmr, Abū ʿAwāna, ʿAbthar | common or partial common links | 4 of 6 |
| partial common links | Wuhayb, Jarīr, Ḥammād b. Zayd, al-Thawrī, Ibn Abī al-Zinād, Abū Muʿāwiya | partial common links | 5 of 6 |
| not a common source | Sharīk, Abū Isḥāq, al-Zuhrī, Abū Salama, Jābir b. Zayd, ʿUrwa, al-Aswad, ʿĀʾisha | not common links | 7 of 8 |
| independent branches | none before the common links | independent lines from ʿĀʾisha, by report: 5, 4, 1, 1, 1, 5 | in 3 of 6 reports |
| where the wording changed | Hishām's “six or seven … nine”, specified downstream | 15 3b entries on the number readings; 16.7% of them at the men the study names | weakly |
| dating | not before the common links (d. 144-162), in Iraq | first written 154 AH; Hishām d. 145 | yes |

The disagreement is one of method, and it is the instructive one. Our common link takes every chain at face value, so ʿĀʾisha, with several students, is where the bundle first branches. Little's isnād-cum-matn analysis compares the texts as well, and finds the routes that bypass Hishām to be borrowed from his version (the “not a common source” row), so his hub is Hishām. Below the hub the two largely agree on who branched and who did not. Page references to the thesis are pending; the other studies wait for their PDFs ([labels/ilal/replication/README.md](../labels/ilal/replication/README.md)).

**Erratum (post hoc).** T7 read each matched meaning group whole, including versions of other sayings, and
matched «عبد الرحمن بن أبي الزناد» to ʿAbd al-Raḥmān b. Mahdī. The [worked cases](cases/) read only the
versions that carry each report, including resolved references to those versions, and check the written
name against the proposed narrator. The T7 numbers above are the committed ones.

## 12. Robustness

T3 on the held-out half, final labels (each work and critic with at least 20 verdicts):

| variant | verdicts | excess against the majority | beyond the placebo, all |
|---|---:|---:|---:|
| headline | 901 | -0.6 [-3.7, +2.7] | -0.3 [-2.8, +2.1] |
| firm verdicts only | 770 | -0.6 [-4.0, +3.2] | +0.2 [-2.4, +2.7] |
| with the supplemental chains | 1,007 | -1.2 [-4.3, +1.8] | -1.0 [-3.4, +1.1] |
| citation and named-route exclusions off | 1,202 | -4.5 [-7.3, -1.4] | -5.7 [-8.0, -3.5] |
| raw chains, not lines | 1,123 | -1.5 [-4.6, +1.5] | -1.1 [-3.5, +0.9] |
| without the five cases read while mapping | 901 | -0.6 [-3.7, +2.7] | -0.3 [-2.8, +2.1] |
| Abū Ḥātim | 276 | +0.8 [-3.8, +6.0] | -0.5 [-4.3, +3.1] |
| Abū Zurʿa | 138 | +3.0 [-4.8, +11.2] | +1.5 [-4.4, +6.5] |
| al-Bukhārī | 37 | -3.8 [-13.0, +8.5] | -6.4 [-18.5, +4.4] |
| al-Dāraquṭnī | 437 | -3.1 [-6.5, +0.6] | -0.1 [-2.8, +2.5] |
| al-Dāraquṭnī, al-ʿIlal | 431 | -2.9 [-6.5, +1.0] | -0.1 [-2.9, +2.6] |
| Ibn Abī Ḥātim, ʿIlal | 417 | +1.8 [-2.9, +6.6] | +0.2 [-3.4, +3.3] |
| al-Tirmidhī, al-ʿIlal al-kabīr | 45 | -3.4 [-12.5, +6.4] | -5.1 [-15.9, +4.3] |

No variant gives a material positive excess. Turning the exclusions off (counting later chains through the routes the case itself names, which include the routes the critic rejected, and records that cite him) tilts the later record slightly away from his against-majority picks (the interval excludes zero, the point is inside the margin).

- **Only T2 and T3 read the supplemental chains** (T1 uses the network's links; T5 (c) and T6 do not count lines from them), and both are shown with and without them.
- **T2 scored part.** Acceptance does not depend on the chains. Its dependence on number (at least as many lines minus fewer) is -2.5 [-10.1, +5.1] points in the headline, -1.3 [-8.6, +6.3] with the supplemental chains and -4.8 [-12.5, +3.3] on raw chains; on special students +9.2 [+2.2, +15.3], +9.2 [+2.2, +15.3] and +9.2 [+2.2, +15.3].
- **Without the five cases read while mapping** the numbers are identical: none of the five has a held-out verdict with a new later line.
- **The alternative text attribution** (`alt_chains`) could not be run (§8).
- **T1** with the whole bundle's common links: exact 8.1% [7.0, 9.3], partial 73.8% [72.0, 75.7].
- **The three label sets** are side by side in every table above. Only T4's S score moves (Claude's labels name half as many phrases).

**What does not change across variants or label sets:** the pivot is rarely the common link; verdicts prefer the better-graded and special student; acceptance of a trustworthy narrator's addition is a minority; and no against-majority excess.

## 13. The development half

Exploratory: the code was built and checked here, and nothing is scored from it ([reports/ilal/tests/development.json](ilal/tests/development.json)).

| labels | T3 verdicts | T3 excess | T1 pivot = common link | T2 acceptance | T4 (b) hit |
|---|---:|---:|---:|---:|---:|
| final | 958 | -2.0 [-5.2, +1.5] | 7.9% [6.8, 9.1] | 39.1% [35.6, 42.4] | 18.1% [5.4, 32.6] |
| claude | 923 | -2.1 [-5.3, +1.8] | 6.9% [5.9, 7.9] | 31.3% [27.7, 35.3] | 3.3% [0.0, 8.8] |
| codex | 907 | -1.7 [-4.8, +1.5] | 7.5% [6.5, 8.6] | 36.1% [32.4, 39.7] | 17.5% [5.4, 32.0] |

The two halves agree on every direction.

## 14. Cases end to end

### The later record leans with an against-majority verdict

**iah:2071**, Ibn Abī Ḥātim, ʿIlal; linked to meaning group 1890 (high); held-out half.

> ٢٠٧١ - وسألتُ أَبِي وَأَبَا زُرْعَةَ عَنْ حديثٍ رَوَاهُ يَزِيدُ بْنُ زُرَيْع (١) ، وخالدٌ الوَاسِطي (٢) ، وزهيرُ بنُ مُعاوية (٣) ، ويحيى بنُ أيُّوب (٤) ، وأبو بكر بنُ عيَّاش (٥) ؛ فقالوا كلُّهم: عَنْ حُمَيد، عَنْ أَنَسٍ؛ قَالَ: عَادَ النبيُّ (ص) رَجُلا قَدْ جُهِدَ حَتَّى صَارَ مِثْلَ الفَرْخ مِنْ شِدَّةِ المَرَضِ، فَقَالَ: هَلْ كُنْتَ تَدْعُو اللهَ بِشَيْءٍ؟ ، قَالَ: نَعَمْ، كنتُ أَقُولُ: اللَّهُمَّ مَا كنتَ مُعاقِبي بِهِ فِي الآخرةِ فعجِّلْهُ لِي فِي الدُّنْيَا ... ، الحديثَ؟
فَقَالا: الصَّحيح: عَنْ حُمَيد، عَنْ ثَابِتٍ (٦) ، عَن أَنَس.
قلتُ: مَن روى هكذا؟
فَقَالا: خالدُ بنُ الْحَارِث (٧) ، والأنصاريُّ (٨) ، وغيرهما (٩) .
قلتُ: فهؤلاءِ (١) أخطؤوا؟
قَالا: لا، ولكن قصَّروا، وكان - حُمَيدًا (٢ …

**The verdict** (Abū Ḥātim, firm): prefers v2 over v1, in the words «الصَّحيح: عَنْ حُمَيد، عَنْ ثَابِتٍ (٦) ، عَن أَنَس»; defects named: extra_narrator, wasl_irsal.

| version | carriers | route above the pivot | form | by Abū Ḥātim's death | written later |
|---|---|---|---|---:|---:|
| v1 | يَزِيدُ بْنُ زُرَيْع، خالدٌ الوَاسِطي، زهيرُ بنُ مُعاوية، يحيى بنُ أيُّوب، أبو بكر بنُ عيَّاش | أَنَسٍ | raised, disconnected | 4 chains, 3 lines (3 books) | 3 chains, 1 new line (3 books) |
| v2 | خالدُ بنُ الْحَارِث، الأنصاري، غيرهما | ثَابِتٍ ← أَنَسٍ | raised, connected, extra_narrator | 3 chains, 2 lines (2 books) | 8 chains, 5 new lines (8 books) |

The earliest corpus text on a chain of v2, in a book written by 246 AH: «أَنَّالنَّبِيَّ ﷺ عَادَ رَجُلًا مِنَ الْمُسْلِمِينَ قَدْ خَفُتَ ، وَصَارَ مِثْلَ الْفَرْخِ ، فَقَالَ رَسُولُ ﷺ : هَلْ كُنْتَ تَدْعُو اللَّهَ بِشَيْءٍ ؟ ، قَالَ : نَعَمْ ، كُنْتُ أَقُولُ : اللَّهُمَّ مَا كُنْتَ مُعَاقِبِي فِي الآخِرَةِ فَعَجِّلْهُ لِي فِي الدُّ …»

At Abū Ḥātim's death the version through Thābit had 2 of 5 independent lines. Of the 6 new lines written after him, 5 carry it. Abū Zurʿa gave the same verdict, and the counts at his death are the same.

### Later evidence leans the other way

**tk:0081**, al-Tirmidhī, al-ʿIlal al-kabīr; linked to meaning group 1169 (high); held-out half.

> ٨١ - سَأَلْتُ مُحَمَّدًا عَنْ حَدِيثِ هِشَامِ بْنِ عُرْوَةَ , عَنْ أَبِيهِ , عَنْ عَبْدِ اللَّهِ بْنِ الْأَرْقَمَ , عَنِ النَّبِيِّ صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ: «إِذَا أُقِيمَتِ الصَّلَاةُ وَوَجَدَ أَحَدُكُمُ الْخَلَاءَ فَلْيَبْدَأْ بِالْخَلَاءِ» فَقَالَ: رَوَاهُ وُهَيْبٌ , عَنْ هِشَامٍ , عَنْ أَبِيهِ , عَنْ رَجُلٍ , عَنْ عَبْدِ اللَّهِ بْنِ الْأَرْقَمَ , وَكَانَ هَذَا أَشْبَهَ عِنْدِي. قَالَ أَبُو عِيسَى: رَوَاهُ مَالِكٌ وَغَيْرُ وَاحِدٍ مِنَ الثِّقَاتِ عَنْ هِشَامٍ , عَنْ أَبِيهِ , عَنِ ابْنِ الْأَرْقَمَ , لَمْ يَذْكُرُوا فِيهِ عَنْ رَجُلٍ

**The verdict** (al-Bukhārī, leaning): prefers v2 over v1, in the words «كَانَ هَذَا أَشْبَهَ عِنْدِي»; defects named: extra_narrator.

| version | carriers | route above the pivot | form | by al-Bukhārī's death | written later |
|---|---|---|---|---:|---:|
| v1 | مَالِكٌ، غَيْرُ وَاحِدٍ مِنَ الثِّقَاتِ | أَبِيهِ ← عَبْدِ اللَّهِ بْنِ الْأَرْقَمَ | raised, connected | 12 chains, 7 lines (9 books) | 49 chains, 16 new lines (22 books) |
| v2 | وُهَيْبٌ | أَبِيهِ ← رَجُلٍ ← عَبْدِ اللَّهِ بْنِ الْأَرْقَمَ | connected, extra_narrator, raised | 3 chains, 1 line (1 book) | 0 chains, 0 new lines (0 books) |

The earliest corpus text on a chain of v2, in a book written by 256 AH: «قَالَ النَّبِيُّ ﷺ : لِيَبْدَأْ بِالْخَلاءِ قَبْلَ الصَّلاةِ ، حَدَّثَنَا مُحَمَّدٌ ، قَالَ : حَدَّثَنَا إِبْرَاهِيمُ بْنُ الْمُنْذِرِ ، قَالَ : حَدَّثَنَا …»

al-Bukhārī leaned toward Wuhayb's version, with an unnamed man between ʿUrwa and Ibn al-Arqam; at his death it had 1 line against 7. All 16 new lines written later carry the version without the man: later evidence leans the other way. It shows which version spread in writing; whether that was because it was the original, or because the shorter chain was the easier one to pass on, this test cannot say.

### A verdict with the majority, and the record agrees

**tk:0221**, al-Tirmidhī, al-ʿIlal al-kabīr; linked to meaning group 18 (high); held-out half.

> ٢٢١ - حَدَّثَنَا يَحْيَى بْنُ أَكْثَمٍ , حَدَّثَنَا يَحْيَى بْنُ آدَمَ , حَدَّثَنَا زُهَيْرُ بْنُ مُعَاوِيَةَ , عَنْ حُمَيْدٍ الطَّوِيلِ , عَنْ ثَابِتٍ , عَنْ أَنَسِ بْنِ مَالِكٍ , قَالَ: لَبَّى رَسُولُ اللَّهِ صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ بِالْعُمْرَةِ وَالْحَجِّ مَعًا فَقَالَ: «لَبَّيْكَ بِعُمْرَةٍ وَحَجَّةٍ» ⦗١٣٠⦘. سَأَلْتُ مُحَمَّدًا عَنْ هَذَا الْحَدِيثِ , فَقَالَ: هَذَا خَطَأٌ , أَصْحَابُ حُمَيْدٍ يَقُولُونَ: عَنْ حُمَيْدٍ سَمِعَ أَنَسًا قَالَ مُحَمَّدٌ: حَدَّثَنَا عَمْرُو بْنُ خَالِدٍ قَالَ: حَدَّثَنَا زُهَيْرٌ قَالَ: قَدِمْتُ الْبَصْرَةَ فَرَأَيْتُ حُمَيْدًا وَعِنْدَهُ أَبُو بَكْرِ بْنُ عَيَّاشٍ وَجَعَلَ حُمَيْدٌ يَقُولُ: قَالَ أَنَسٌ , قَالَ أَنَسٌ , فَلَمَّا فَرَغَ قُلْتُ لَهُ:  …

**The verdict** (al-Bukhārī, firm): prefers v2 over v1, in the words «هَذَا خَطَأٌ»; defects named: extra_narrator, sama.

| version | carriers | route above the pivot | form | by al-Bukhārī's death | written later |
|---|---|---|---|---:|---:|
| v1 | زُهَيْرُ بْنُ مُعَاوِيَةَ | ثَابِتٍ ← أَنَسِ بْنِ مَالِكٍ | raised, connected, extra_narrator | 0 chains, 0 lines (0 books) | 0 chains, 0 new lines (0 books) |
| v2 | أَصْحَابُ حُمَيْدٍ | أَنَسًا | raised, connected | 15 chains, 5 lines (6 books) | 67 chains, 17 new lines (36 books) |

The earliest corpus text on a chain of v2, in a book written by 219 AH: «يَقُولُ : سَمِعْتُ رَسُولَ اللَّهِ ﷺ وَأنَا رِدْفُ أَبِي طَلْحَةَ ، يَقُولُ : لَبَّيْكَ بِحِجَّةٍ وَعُمْرَةٍ مَعًا , حَدَّثَنَا …»

al-Bukhārī called the version with Thābit an error. Every line at his horizon and all 17 later new lines carry Ḥumayd from Anas directly. Compare iah:2071, where the version with Thābit was preferred: the critics judged Ḥumayd's habit of dropping Thābit case by case, not by a rule.

### A wording defect the detectors see (idrāj)

**dq:2416**, al-Dāraquṭnī, al-ʿIlal; linked to meaning group 53 (high); held-out half.

> ٢٤١٦- وسئل عن حديث حميد، عن أنس، قال النبي صلى الله عليه وسلم: أرأيت إن منع الله الثمرة، فبم يستحل أحدكم مال أخيه.
فقال: يرويه مالك، عن حميد، عن أنس، وأسند الحديث كله إِلَى النَّبِيِّ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ.
وَرَوَاهُ الدراوردي، من رواية محمد بن عباد، عنه، عن حميد، عن أنس.
وأسند آخر الحديث كما أسنده مالك.
وخالفه إبراهيم بن حمزة، ويحيى بن سليمان بن نضلة، فجعلا آخر الحديث من كلام أنس.
وكذلك رواه إسماعيل بن جعفر، وبشر بن المفضل، وأبو خالد الأحمر، ومعتمر بن سليمان، ... ، وعبيدة بن حميد، وسفيان بن حبيب، ويحيى بن أيوب، ومروان بن معاوية، ويزيد بن هارون، جعلوا آخر الحديث من قول أنس، وهو الصواب.

**The verdict** (al-Dāraquṭnī, firm): prefers v2 over v1, in the words «جعلوا آخر الحديث من قول أنس، وهو الصواب»; defects named: idraj, raf_waqf.

| version | carriers | route above the pivot | form | by al-Dāraquṭnī's death | written later |
|---|---|---|---|---:|---:|
| v1 | مالك، الدراوردي | أنس | raised, connected | 54 chains, 16 lines (30 books) | 13 chains, 2 new lines (5 books) |
| v2 | إسماعيل بن جعفر، بشر بن المفضل، أبو خالد الأحمر، معتمر بن سليمان، عبيدة بن حميد، سفيان بن حبيب، يحيى بن أيوب، مروان بن معاوية، يزيد بن هارون | أنس | raised, stopped_companion, connected | 0 chains, 0 lines (0 books) | 0 chains, 0 new lines (0 books) |

The earliest corpus text on a chain of v1, in a book written by 179 AH: «رَضِيَ اللَّهُ عَنْهُ ، أَنَّ رَسُولَ اللَّهِ ﷺ نَهَى عَنْ بَيْعِ الثِّمَارِ حَتَّى تُزْهِيَ ، قَالَ حَتَّى تَحْمَارَّ …»

al-Dāraquṭnī says the last sentence is Anas's own words, which Mālik and al-Darāwardī carried as the Prophet's. Detector (b) finds it: in the report's tree the phrase enters on a line through a man the case names. Detector (c) does not: no corpus text puts the sentence outside the quoted speech. The case also shows T3's limit. The version he preferred ends as Anas's words, a stopped form, and the mapping gives a stopped version only chains of its own form, which here are none, so it has no line at any date.


## 15. What these tests cannot show

- "Later" means written down after the critic died, in books sampled independently of his. It does not mean unknown to him. T3 asks whether the written record lines up with his verdict, not whether he foresaw it.
- The grouped corpus records reports raised to the Prophet. Versions stopped at a companion live in the supplemental chains, at settled positions only (D200), so raised-against-stopped disputes are seen through a narrow window.
- Grades, the special-student fallback and the blame counts come from one tradition. Agreement among them is coherence, not independent proof.
- The label sets were not checked against a hand reading (the gold is deferred). Three sets agreeing is agreement between readers, not with the text.
- T7 rests on one encoded study, from its author's summary.

## 16. Model readings and reproducibility

Steps 3-9 are code. One step needed a model to read Arabic: the 50-link gold (step 4), read once by Claude (claude-opus-5-5) in this session, 50 readings, recorded in `labels/ilal/link_gold.jsonl`. No subagent was used, and nothing was re-read. T7's encoding was read from an English summary, not from Arabic.

    make ilal          # names, links, mapping, the development tests, the replication set, this report

Outputs: `out/ilal/` (`cases`, `versions`, `verdicts`, `names`, `links`, `version_chains`, `tests/`); DECISIONS D208-D217.

## 17. Post hoc

Everything in this section was added after the held-out run, and none of it is scored. It uses the outputs already built (`python -m itibar.ilal.posthoc` writes [reports/ilal/tests/post_hoc.json](ilal/tests/post_hoc.json)), changes no scored result, and needed no model readings.

### 17.1 T3 without the verdicts that prefer a stopped version

T3 without the verdicts whose preferred version is stopped at a companion or successor, because the grouped corpus cannot carry such a version (final labels):

| half | verdicts | against the majority | excess | beyond the placebo, all |
|---|---:|---:|---:|---:|
| held-out | 791 | 206 | +1.3 [-2.9, +5.5] | +2.3 [-0.3, +4.7] |
| development | 858 | 231 | -0.6 [-4.5, +3.7] | +2.6 [-0.3, +5.4] |

The excess stays near zero, and neither interval excludes zero. The conclusion does not change.

### 17.2 T2's residual with the route ground turned round

**T2's residual, post hoc.** The frozen code's residual counts the familiar route as a ground for the preferred version; the pick it sits beside counts the unfamiliar one. Held-out half, final labels:

| the route ground in the residual | pairs no ground explains |
|---|---:|
| the familiar route (frozen, §6) | 28.8% [26.8, 30.9] |
| the unfamiliar route | 25.4% [23.4, 27.5] |
| left out | 29.2% [27.2, 31.3] |

The direction moves the residual by 3.3 points; about a quarter of choices stay unexplained either way. The frozen row is the stored one: in 2 pairs the frozen code read a route or townsman flag held as a numpy boolean as unflagged (it tested `x is True`), which the stored table no longer shows. `tests.py` now reads both kinds (D217); the held-out results stay as stored.

### 17.3 T5 (a): joint and separate answers

Ibn Abī Ḥātim often asked his father and Abū Zurʿa together and recorded one answer for both («فقالا»), which the labels record as a verdict for each man. Pairs whose two verdicts quote the same words are joint answers; the rest are separate:

| labels | half | pairs | joint | pooled (§9) | joint answers | separate answers |
|---|---|---:|---:|---:|---:|---:|
| final | held-out | 133 | 48.1% | 74.4% [66.9, 81.5], κ 0.49 | 100.0% [100.0, 100.0], κ 1.00 | 50.7% [39.4, 62.3], κ 0.30 |
| final | both halves | 263 | 52.9% | 77.2% [72.2, 82.3], κ 0.56 | 99.3% [97.7, 100.0], κ 0.97 | 52.4% [43.7, 60.9], κ 0.32 |
| claude | held-out | 129 | 50.4% | 75.2% [67.8, 82.6], κ 0.44 | 100.0% [100.0, 100.0], κ 1.00 | 50.0% [38.2, 61.5], κ 0.24 |
| claude | both halves | 256 | 53.9% | 77.7% [72.2, 82.8], κ 0.54 | 99.3% [97.7, 100.0], κ 0.97 | 52.5% [43.9, 61.3], κ 0.28 |
| codex | held-out | 133 | 48.1% | 71.4% [62.6, 79.1], κ 0.45 | 100.0% [100.0, 100.0], κ 1.00 | 44.9% [32.8, 56.9], κ 0.25 |
| codex | both halves | 262 | 55.0% | 75.6% [70.7, 80.9], κ 0.53 | 99.3% [97.8, 100.0], κ 0.98 | 46.6% [37.2, 54.8], κ 0.27 |

The pooled figure counts joint answers as agreement by construction: one answer recorded twice cannot disagree with itself. Separate answers were likely recorded more often when the two men differed, since a disagreement is worth writing down twice and an agreement is not. So the separate rate, 50.7% on the held-out half, understates how often they agreed, and the pooled 74.4% overstates it. The true rate lies between.

### 17.4 Which way the critics lean

Between two versions that differ by raising, by a connected or broken chain, or by an extra narrator, how often the critic preferred the stopped, the broken or the longer one. A verdict counts on a dimension when its preferred and rejected versions differ on it (a version partly stopped counts as neither raised nor stopped), so one verdict can count on more than one. Both halves; intervals by hadith:

| labels | verdicts | raised against stopped: prefers the stopped | connected against broken: prefers the broken | shorter against longer: prefers the longer |
|---|---:|---:|---:|---:|
| final | 6,606 | 87.4% [85.1, 89.7] (n 1,089) | 65.3% [62.4, 68.3] (n 1,656) | 53.9% [51.3, 56.5] (n 1,888) |
| claude | 6,083 | 86.1% [84.0, 88.7] (n 989) | 73.3% [70.5, 76.2] (n 1,260) | 47.5% [44.2, 50.8] (n 1,156) |
| codex | 6,436 | 90.2% [88.2, 92.3] (n 1,023) | 69.6% [66.6, 72.5] (n 1,397) | 55.0% [52.1, 58.2] (n 1,635) |

The critics prefer the stopped version 87% of the time and the broken one 65%. Between a shorter and a longer chain they are close to even (54% for the longer), and that answer moves between label sets: on the Claude labels the shorter is preferred slightly more often (47.5%). This fits the critics' own doctrine: a careless transmitter raises what was stopped and connects what was broken (he takes the well-trodden path), so the fuller form is the one to suspect.

![direction](../figures/fig27_ilal_direction.png)

By critic (at least 20 verdicts on some dimension), work, stated confidence, chapter and half, final labels; cells with fewer than 10 verdicts are left out:

| by |  | prefers the stopped | prefers the broken | prefers the longer |
|---|---|---:|---:|---:|
| critic | Abū Ḥātim | 89.4% (n 180) | 78.3% (n 346) | 56.9% (n 385) |
| critic | Abū Zurʿa | 84.3% (n 70) | 73.0% (n 111) | 52.4% (n 168) |
| critic | al-Bukhārī | 90.0% (n 20) | 85.7% (n 28) | 38.9% (n 54) |
| critic | al-Dāraquṭnī | 87.4% (n 803) | 60.0% (n 1,147) | 54.0% (n 1,242) |
| work | al-Dāraquṭnī, al-ʿIlal | 87.4% (n 800) | 60.1% (n 1,139) | 53.7% (n 1,235) |
| work | al-Dāraquṭnī, al-Tatabbuʿ | – | 57.1% (n 14) | 70.6% (n 17) |
| work | Ibn Abī Ḥātim, ʿIlal | 87.5% (n 256) | 76.9% (n 467) | 55.2% (n 574) |
| work | al-Tirmidhī, al-ʿIlal al-kabīr | 84.0% (n 25) | 83.3% (n 36) | 40.3% (n 62) |
| confidence | firm | 88.4% (n 929) | 63.6% (n 1,362) | 52.0% (n 1,580) |
| confidence | leaning | 81.9% (n 160) | 73.1% (n 294) | 63.6% (n 308) |
| chapter | law chapters | 89.2% (n 527) | 65.7% (n 792) | 52.9% (n 906) |
| chapter | other chapters | 82.8% (n 448) | 65.5% (n 719) | 55.7% (n 831) |
| chapter | case not linked (no chapter) | 97.4% (n 114) | 62.1% (n 145) | 49.7% (n 151) |
| half | development half | 85.2% (n 533) | 66.8% (n 837) | 53.5% (n 974) |
| half | held-out half | 89.6% (n 556) | 63.7% (n 819) | 54.3% (n 914) |

al-Bukhārī is the exception on length: he preferred the longer chain in 39% of 54 verdicts. Leaning verdicts go further toward the broken and the longer version than firm ones (73% against 64%, and 64% against 52%). Law and the other chapters are alike, except that law verdicts prefer the stopped version somewhat more often (89% against 83%).

### 17.5 T3 by defect and direction

The verdicts naming each defect, split by whether the critic preferred the unimproved form (stopped, broken, longer) or the improved one (raised, connected, shorter); `all` includes the few where the versions do not differ that way. *Holdable* leaves out the preferred versions the grouped corpus cannot hold. Verdicts with at least one new later line, final labels. Held-out half:

| defect | the critic preferred | verdicts | beyond the placebo | against the majority | excess | holdable: verdicts | holdable: beyond the placebo |
|---|---|---:|---:|---:|---:|---:|---:|
| raf waqf | all | 121 | -18.1 [-23.2, -13.8] | 73 | -0.2 [-1.5, +0.6] | 14 | +10.6 [+0.4, +18.2] |
| raf waqf | the stopped | 104 | -23.0 [-28.6, -18.3] | 68 | +0.2 [-0.0, +0.4] | 0 | – |
| raf waqf | the raised | 13 | +10.7 [+0.2, +18.7] | 2 | +5.4 [-3.5, +10.6] | 13 | +10.7 [+0.2, +18.7] |
| wasl irsal | all | 213 | -8.1 [-14.5, -1.6] | 80 | -4.9 [-12.5, +2.2] | 208 | -8.1 [-14.6, -1.6] |
| wasl irsal | the broken | 153 | -13.8 [-21.3, -6.7] | 55 | -12.1 [-20.0, -4.2] | 153 | -13.8 [-21.3, -6.7] |
| wasl irsal | the connected | 57 | +5.1 [-5.9, +14.7] | 24 | +7.7 [-7.6, +19.0] | 52 | +5.8 [-5.7, +15.7] |
| extra narrator | all | 300 | +0.7 [-3.3, +4.6] | 87 | -2.3 [-8.4, +4.9] | 289 | +1.4 [-2.6, +5.3] |
| extra narrator | the longer | 146 | +0.4 [-4.8, +5.9] | 44 | +0.0 [-8.1, +9.6] | 141 | +1.4 [-4.0, +6.9] |
| extra narrator | the shorter | 121 | +2.4 [-5.7, +9.1] | 35 | -4.6 [-15.1, +8.2] | 116 | +2.7 [-5.5, +9.4] |

Development half:

| defect | the critic preferred | verdicts | beyond the placebo | against the majority | excess | holdable: verdicts | holdable: beyond the placebo |
|---|---|---:|---:|---:|---:|---:|---:|
| raf waqf | all | 125 | -9.3 [-15.0, -4.1] | 72 | -1.5 [-3.8, +0.3] | 31 | +11.7 [+4.9, +17.7] |
| raf waqf | the stopped | 94 | -19.9 [-23.8, -16.7] | 70 | -0.9 [-2.7, +0.2] | 0 | – |
| raf waqf | the raised | 28 | +13.9 [+7.8, +19.8] | 2 | -10.9 [-15.6, -6.4] | 28 | +13.9 [+7.8, +19.8] |
| wasl irsal | all | 222 | -8.1 [-13.8, -2.2] | 93 | -7.9 [-14.4, -1.3] | 220 | -8.1 [-13.8, -2.2] |
| wasl irsal | the broken | 165 | -11.7 [-18.3, -4.7] | 74 | -10.1 [-17.9, -2.3] | 164 | -11.6 [-18.3, -4.6] |
| wasl irsal | the connected | 49 | +6.1 [-4.6, +17.4] | 15 | -3.4 [-17.1, +10.1] | 48 | +6.4 [-4.5, +17.8] |
| extra narrator | all | 341 | +1.7 [-3.6, +7.3] | 107 | +1.2 [-5.0, +7.7] | 330 | +2.2 [-3.3, +7.7] |
| extra narrator | the longer | 148 | -2.4 [-10.5, +7.5] | 56 | -1.6 [-10.4, +6.7] | 141 | -2.0 [-10.4, +8.3] |
| extra narrator | the shorter | 146 | +8.5 [+1.9, +14.3] | 38 | +7.2 [-1.5, +16.5] | 144 | +8.7 [+2.0, +14.5] |

Preferred versions with no line at the critic's horizon, all verdicts naming the defect. A stopped version never has a grouped chain: D211 gives it only chains of its own form, and grouped reports are raised. Broken and longer versions can be held (49% and 63% of the linked ones have a corpus chain), so when they have none, the record lacks them; their form does not exclude them:

| half | defect | verdicts | no line at the horizon | stopped: the corpus cannot hold it | other forms with no chain at any date |
|---|---|---:|---:|---:|---:|
| held-out | raf waqf | 424 | 393 | 377 | 12 |
| held-out | wasl irsal | 618 | 305 | 36 | 235 |
| held-out | extra narrator | 793 | 331 | 94 | 194 |
| development | raf waqf | 422 | 367 | 352 | 14 |
| development | wasl irsal | 632 | 291 | 23 | 218 |
| development | extra narrator | 882 | 385 | 87 | 217 |

**What T3 can and cannot distinguish here.** T3 asks whether the lines written after a critic carry the version he preferred more often than chance would. It cannot say why. When the rejected version is the one transmission would favour (raised, connected, shorter), a later record that moves away from the critic fits two readings. Either he was wrong, or he was right and later transmitters raised, connected and shortened as they passed reports on, which is the change the critics themselves expected of careless men. The placebo does not separate these: it picks versions at random, so on average it carries none of the drift toward the improved form, and a critic who prefers the unimproved form falls below it under either reading. Three things follow:
- **Raised against stopped:** T3 is silent. Every held-out verdict preferring the stopped version has a version the grouped corpus cannot hold, so none is left once those are set aside (0 holdable). The −18 points of §7 measure the corpus, not the critics.
- **Connected against broken:** where the critic preferred the broken version, the later record moves away from it beyond the placebo, and beyond it against the majority too (excess -12.1 [-20.0, -4.2] points held-out, -10.1 [-17.9, -2.3] development). This is the drift both readings predict; T3 cannot say whether the critics or the later record had it right.
- **Shorter against longer:** no drift either way (longer preferred: beyond the placebo +0.4 [-4.8, +5.9]; shorter: +2.4 [-5.7, +9.1]). Here the later record neither punishes nor rewards the critics' choice.

### 17.6 T3 on T2's residual

The verdicts whose preferred version no counted ground favours (T2's residual: not more lines, a better grade, the special student, the townsman or the unfamiliar route, flags read as booleans), against those some ground explains. Verdicts with at least one new later line; *holdable* leaves out preferred versions the grouped corpus cannot hold, which no ground can favour because they have no lines:

| labels, half | the preferred version has | verdicts | against the majority | beyond the placebo | excess | holdable: verdicts | holdable: beyond the placebo |
|---|---|---:|---:|---:|---:|---:|---:|
| final, held-out | no counted ground | 202 | 52% | -3.3 [-8.9, +3.1] | +0.5 [-0.4, +1.3] | 154 | +3.2 [-4.6, +11.3] |
| final, held-out | some ground | 699 | 25% | +0.6 [-2.0, +3.0] | -2.3 [-6.3, +2.4] | 637 | +2.1 [-0.7, +4.7] |
| final, development | no counted ground | 174 | 57% | -0.4 [-5.8, +5.4] | -0.1 [-0.8, +0.6] | 129 | +5.7 [-0.8, +13.2] |
| final, development | some ground | 784 | 26% | +1.2 [-1.7, +4.0] | -2.4 [-6.7, +2.3] | 729 | +2.1 [-1.0, +5.1] |
| Claude, held-out | no counted ground | 172 | 53% | -1.1 [-7.3, +5.1] | +0.2 [-1.3, +1.5] | 139 | +4.1 [-3.3, +11.4] |
| Claude, held-out | some ground | 753 | 24% | +0.9 [-1.7, +3.4] | -3.0 [-7.0, +0.7] | 687 | +2.7 [+0.1, +5.2] |
| Codex, held-out | no counted ground | 197 | 54% | -2.3 [-8.3, +3.6] | +0.3 [-0.9, +1.5] | 151 | +4.1 [-3.0, +11.6] |
| Codex, held-out | some ground | 695 | 26% | +0.0 [-2.7, +2.7] | -2.5 [-6.7, +2.0] | 629 | +1.6 [-1.1, +4.3] |

This is the closest the data come to asking whether the critics knew something beyond counting. If they did, the verdicts our counts cannot explain should be followed by more later agreement than chance. They are not, or not measurably: beyond the placebo +3.2 [-4.6, +11.3] points against +2.1 [-0.7, +4.7] for the explained verdicts (holdable, final, held-out). The intervals overlap, and the residual one includes zero. With the frozen residual's definition the holdable residual verdicts are +1.0 [-6.3, +8.7]. The excess column has little room to move here: more than half the residual verdicts go against the majority, so within them the placebo's minority picks are mostly the critics' own. Beyond the placebo is the informative figure.

## Reproduction note

### Deterministic release build · 16 December 2026

Two independent runs of the linker and mapper at
`b5c8996050700fd74bc255a64d31a6e5437ee072` used the same source files with
`PYTHONHASHSEED=1` and `271828`. Both Parquet files passed a byte comparison
(`cmp`). The SHA-256 values were identical across runs.

| File | Rows | SHA-256 |
|---|---:|---|
| links.parquet | 23,694 | `8981f6f9bcb890fdaf1dc803deb12b98d675b962982c249c2a3598247bb2e6b5` |
| version_chains.parquet | 984,630 | `e137c8ae04d7d7fe80ceea5093134140c2d42f05306447239703c4910a374c66` |

Equal inverse document frequencies now sort by word. Equal candidate weights,
companion counts and version overlaps sort by ID. The mapper sums word
weights in a fixed order. It preserves ties between disputed versions and
uses the lowest tied version ID for the accompanying relation.

All 23,694 keys (label set and case ID) survive. Compared with the published
links, 651 rows differ (218 final, 223 Claude, 210 Codex). There are 447
cluster changes, 193 candidate-count changes and 15 companion changes, with
overlap. Compared with the working copy, 195 rows differ. Compared with
the 15 December preview, 199 differ (186 candidate counts and 13 companions).
No selected version, theme, confidence, link score or split changed.

Joining the mappings on label set, case, dispute, source and chain ID found
2,169 additional rows against 15 December and no dropped rows. All additions
are supplemental chains at exactly 0.5, the inclusive text threshold.

We reran T1–T6 once on the verified pair. Across all three label sets,
no prediction score changed in either half from 15 December. Some T2 and T3
estimates moved. Against the registered
tables, only S in final held-out T4(b) moves, from *not met* to *unclear*.
The rerun recovers 15 of 107 phrases (14.0%, 95% interval 6.1–23.9%),
against 6.8% for the placebo. The registered result was 17 of 107 (15.9%).
**The cause of the drop from 15.9% to 14.0% remains unknown.** The previous
links and mapping also gave 14.0% on the current inputs. In the separate
post hoc test by wording, the result is 10 of 80 (12.5%).

The [source record](../config/release_sources.json) covers both files and
the test outputs. The [cell comparisons](ilal/rebuild.json) ending in
`_to_deterministic` compare the registered and 15 December results with this
build. The earlier comparisons below describe the 15 December build.

### Earlier site release check · 15 December 2026

The [committed tables](ilal/tests/) preserve the registered results. The release keeps them
under `ilal/registered/` and carries the 16 December rerun under `ilal/tests/`. The
[changed cells](ilal/rebuild.json) give before and after values by JSON path for T1–T6,
excluding elapsed times. The original comparisons end at the 15 December run. The original
predictions above have not been rescored in place.

| File | Producer evidence | SHA-256 prefix | Rows |
|---|---|---|---:|
| Previous links | Release manifest for checkout `77b3a06`, producer `2ca482257232a87f6f731a6920a5ad8080bc8f68` | 59012cadfa8e | 23,694 |
| Working links | Climb rebuild on 12 December, tree at write time `bfe65a360f4ae9a57ef06a9082e3d6fb1064a6f6` | 1f54b8786bfd | 23,694 |
| Release candidate | Isolated rebuild on `e1f57c053228b8cff5ad11a19505a326c20f51f8` | 753e06c47c8f | 23,694 |

The working links and mapping were written at 17:12:35 and 17:17:03 EST. The climb
reflog brackets both writes between bfe65a3 at 17:11:35 and f971e29 at 17:19:22.
There is no launch SHA attached to those working files. The linker and mapper are
unchanged across these revisions (introduced at 36b13bc and 856fcc9 respectively).
The manifest identifies the earlier producer directly. The working-tree attribution is
an inference from the timestamps. The new build has its own full digests in
[release_sources.json](../config/release_sources.json).

We joined on label set and case ID. There were no added or dropped keys. Column
counts overlap.

| Comparison | Changed rows | Final / Claude / Codex | Cluster | Evidence | Companion |
|---|---:|---|---:|---:|---:|
| Previous → working | 614 | 204 / 208 / 202 | 447 | 158 | 13 |
| Previous → fresh | 615 | 203 / 206 / 206 | 447 | 159 | 13 |
| Working → fresh | 165 | 57 / 56 / 52 | 0 | 155 | 10 |

All 447 new cluster assignments agree with the version-to-cluster table. The selected
version, theme, score, confidence and split are unchanged. The evidence changes
against the fresh file affect only the candidate count. The linker takes a bounded
set of rare words and uses the first tied companion in an unordered chain query.
Those choices are sensitive to iteration order. The three hashes identify actual
runs, without assuming a later rerun will be byte-identical.

We also rebuilt `version_chains.parquet` (983,085 previous, 982,727 working,
982,461 fresh). On the same current inputs we ran both halves and all three label
sets with (1) previous links and mapping, (2) previous links and fresh mapping
and (3) fresh links and mapping. Changing links alone moved T1 and T2. In held-out
T1 only Claude moved, from 2,854 to 2,855 base disputes. With both replacements,
the final held-out T2 unfamiliar-route denominator went from 429 to 427 and the
model’s cross-validated accuracy from 0.75898 to 0.75868. The mapping also moved
T3’s supplemental estimates. Its final held-out denominator is 1,007 in both
the old-pair and fresh runs, against 1,006 in the working run. No T1–T6 prediction
changed score between these controlled runs.

**The fresh run differs from the registered tables.** In all three controlled runs,
final held-out T4(b) recovers 14.0% of the 107 phrases against the registered
15.9%. The score for S changes from *not met* to *unclear*. This occurs even
with the previous pair. The changed links cannot explain it. No other registered
T1–T6 score changed. T7 uses separate network and wording inputs. In Little’s
wording comparison the rerun counts 13 entries and 20.0% at the named narrators,
against 15 and 16.7% registered. The hub comparisons are unchanged.

## Saying-level comparison (post hoc)

The registered columns below come from the committed tables. T1 originally used a companion bundle where possible. Here every placed case uses the linked version’s C unit, with k = 2 oral links and partial links from PR 27. T2 counts distinct sayings for each pivot, student and teacher. The carrier labels and sample are unchanged. T3 attaches chapter flags by saying. The source assigns topic leaves only to themes, so each saying inherits its parent’s leaves. T4 searches only that cluster’s versions and reading sites. T5(b) pairs the same saying and pivot. Unplaced cases remain in the registered analysis and are counted separately. The reproduction note above also applies to this comparison.

The cells give percentages with 95% intervals where available. Differences are in percentage points. The original split keys, label sets, margins and sample floors stand.

In held-out T1 (final labels, base), exact barely moves (7.8% → 8.3%). Partial falls (74.5% → 53.3%) and elsewhere rises (4.1% → 17.1%). A saying’s smaller bundle has fewer partial links, and the critic’s other version can fall in another saying of the same theme. The pivot occurs on a chain of such a saying in 373 of 499 elsewhere disputes (349 of 458 distinct cases). The T1 conclusions hold at both levels.

### Held Out

| Labels | Placed cases | Theme only |
|---|---:|---:|
| final | 3437 | 5 |
| claude | 3418 | 6 |
| codex | 3448 | 5 |

| Prediction | Registered | Saying | Conclusion |
|---|---|---|---|
| T1 Juynboll | not met | not met | The conclusion holds. |
| T1 Özkan | met | met | The conclusion holds. |
| T1 Juynboll (variant) | met | met | The conclusion holds. |
| T2 later rules | not met | not met | The conclusion holds. |
| T2 early critics | unclear | unclear | The conclusion holds. |
| T3 S | unclear | unclear | The conclusion holds. |
| T3 R | met | met | The conclusion holds. |
| T3 C | not met | not met | The conclusion holds. |
| T4 C | not met | not met | The conclusion holds. |
| T4 S | not met | unclear | The score changes to unclear. |
| T5c S | too few | too few | The conclusion holds. |
| T5c R | too few | too few | The conclusion holds. |
| T5c C | too few | too few | The conclusion holds. |

| Final labels | Registered | Saying |
|---|---:|---:|
| T1 base, no common link | 359 | 211 |
| T1 base, exact | 7.8% [6.6%, 9.0%] (n=2778) | 8.3% [7.1%, 9.6%] (n=2922) |
| T1 base, partial | 74.5% [72.4%, 76.5%] (n=2778) | 53.3% [50.8%, 55.6%] (n=2922) |
| T1 base, one off student | 2.8% [2.2%, 3.5%] (n=2778) | 4.6% [3.8%, 5.5%] (n=2922) |
| T1 base, one off teacher | 1.6% [1.1%, 2.1%] (n=2778) | 2.3% [1.7%, 2.9%] (n=2922) |
| T1 base, above | 1.3% [0.9%, 1.8%] (n=2778) | 1.9% [1.4%, 2.5%] (n=2922) |
| T1 base, below | 7.9% [6.8%, 9.1%] (n=2778) | 12.6% [11.2%, 14.0%] (n=2922) |
| T1 base, elsewhere | 4.1% [3.3%, 5.0%] (n=2778) | 17.1% [15.0%, 19.4%] (n=2922) |
| T1 base, exact or partial | 82.3% [80.6%, 83.9%] (n=2778) | 61.6% [59.2%, 63.8%] (n=2922) |
| T1 base, below among near | 78.8% [74.3%, 83.0%] (n=377) | 80.4% [76.9%, 83.6%] (n=624) |
| T1 base, daraqutni ilal exact / partial | 6.7% / 76.8% (n=1861) | 7.5% / 55.5% (n=1956) |
| T1 base, daraqutni tatabbu exact / partial | 12.6% / 80.5% (n=87) | 5.7% / 59.1% (n=88) |
| T1 base, ibn abi hatim exact / partial | 9.0% / 68.5% (n=720) | 9.8% / 47.0% (n=766) |
| T1 base, tirmidhi kabir exact / partial | 14.5% / 70.0% (n=110) | 15.2% / 52.7% (n=112) |
| T1 full, no common link | 289 | 171 |
| T1 full, exact | 8.1% [7.0%, 9.3%] (n=2848) | 8.7% [7.5%, 9.9%] (n=2962) |
| T1 full, partial | 73.8% [72.0%, 75.7%] (n=2848) | 52.5% [50.3%, 54.8%] (n=2962) |
| T1 full, one off student | 2.8% [2.3%, 3.5%] (n=2848) | 4.9% [4.1%, 5.8%] (n=2962) |
| T1 full, one off teacher | 1.7% [1.2%, 2.2%] (n=2848) | 2.5% [1.9%, 3.2%] (n=2962) |
| T1 full, above | 1.4% [1.0%, 1.9%] (n=2848) | 2.2% [1.7%, 2.8%] (n=2962) |
| T1 full, below | 7.9% [6.9%, 9.1%] (n=2848) | 12.7% [11.3%, 14.0%] (n=2962) |
| T1 full, elsewhere | 4.1% [3.4%, 5.0%] (n=2848) | 16.4% [14.4%, 18.6%] (n=2962) |
| T1 full, exact or partial | 82.0% [80.4%, 83.6%] (n=2848) | 61.2% [58.9%, 63.5%] (n=2962) |
| T1 full, below among near | 77.5% [73.0%, 81.7%] (n=396) | 78.7% [74.9%, 82.2%] (n=662) |
| T1 full, daraqutni ilal exact / partial | 6.8% / 76.5% (n=1896) | 7.8% / 54.9% (n=1977) |
| T1 full, daraqutni tatabbu exact / partial | 13.6% / 79.5% (n=88) | 6.7% / 57.8% (n=90) |
| T1 full, ibn abi hatim exact / partial | 9.9% / 67.2% (n=751) | 10.0% / 46.2% (n=780) |
| T1 full, tirmidhi kabir exact / partial | 15.0% / 69.0% (n=113) | 15.7% / 51.3% (n=115) |
| T2 more lines | 59.8% [57.0%, 62.4%] (n=2057) | 59.8% [57.0%, 62.4%] (n=2057) |
| T2 better grade | 77.1% [74.5%, 79.6%] (n=1536) | 77.1% [74.5%, 79.6%] (n=1536) |
| T2 special student | 74.4% [72.4%, 76.4%] (n=2285) | 74.8% [72.7%, 76.8%] (n=2296) |
| T2 unfamiliar route | 68.8% [63.1%, 74.4%] (n=382) | 66.0% [60.2%, 71.6%] (n=424) |
| T2 townsman | 68.1% [63.9%, 72.5%] (n=671) | 68.1% [63.9%, 72.5%] (n=671) |
| T2 special student difference | 9.2% [2.2%, 15.3%] (n=479) | 8.9% [1.9%, 15.1%] (n=478) |
| T2 cross-validation accuracy | 75.7% | 75.5% |
| T2 residual | 28.8% [26.8%, 30.9%] (n=3311) | 28.4% [26.4%, 30.5%] (n=3311) |
| T2 extra special student difference | 9.2% [2.2%, 15.3%] (n=479) | 8.9% [1.9%, 15.1%] (n=478) |
| T2 raw chains special student difference | 9.2% [2.2%, 15.3%] (n=479) | 8.9% [1.9%, 15.1%] (n=478) |
| T2 coefficient, lines | 0.6503 | 0.6717 |
| T2 coefficient, grade | 0.2319 | 0.2355 |
| T2 coefficient, special | 3.4468 | 3.6556 |
| T2 coefficient, trodden | -0.7579 | -0.6976 |
| T2 coefficient, city | -0.0715 | -0.0708 |
| T2 coefficient, raised | -0.2917 | -0.2960 |
| T2 coefficient, stopped companion | 2.0620 | 2.0522 |
| T2 coefficient, stopped successor | 1.6356 | 1.6346 |
| T2 coefficient, connected | -0.3669 | -0.3779 |
| T2 coefficient, disconnected | 0.5524 | 0.5595 |
| T2 coefficient, extra narrator | 0.8024 | 0.7966 |
| T3 n | 901 | 899 |
| T3 shift against | -5.2% [-9.1%, -1.0%] (n=280) | -5.2% [-9.1%, -1.0%] (n=279) |
| T3 placebo against | -4.6% [-6.5%, -2.5%] (n=901) | -4.6% [-6.5%, -2.5%] (n=899) |
| T3 excess | -0.6% [-3.7%, 2.7%] (n=280) | -0.6% [-3.8%, 2.6%] (n=279) |
| T3 beyond placebo | -0.3% [-2.8%, 2.1%] (n=901) | -0.3% [-2.8%, 2.3%] (n=899) |
| T3 agree majority | 86.0% [82.7%, 89.0%] (n=421) | 86.0% [82.5%, 88.8%] (n=420) |
| T3 firm minus leaning | 3.4% [-2.1%, 8.9%] (n=131) | 3.4% [-2.5%, 9.3%] (n=131) |
| T3 calibration / firm, excess | -0.6% [-4.0%, 3.2%] (n=228) | -0.6% [-4.3%, 3.2%] (n=227) |
| T3 calibration / firm, beyond placebo | 0.2% [-2.4%, 2.7%] (n=770) | 0.2% [-2.5%, 2.8%] (n=768) |
| T3 calibration / leaning, excess | -1.3% [-6.7%, 4.0%] (n=52) | -1.3% [-6.5%, 4.9%] (n=52) |
| T3 calibration / leaning, beyond placebo | -3.2% [-8.9%, 1.8%] (n=131) | -3.2% [-8.4%, 2.1%] (n=131) |
| T3 by defect / raf waqf, excess | -0.2% [-1.5%, 0.6%] (n=73) | -0.2% [-1.5%, 0.6%] (n=72) |
| T3 by defect / raf waqf, beyond placebo | -18.1% [-23.2%, -13.8%] (n=121) | -18.1% [-23.0%, -13.6%] (n=120) |
| T3 by defect / wasl irsal, excess | -4.9% [-12.5%, 2.2%] (n=80) | -4.9% [-12.7%, 2.0%] (n=80) |
| T3 by defect / wasl irsal, beyond placebo | -8.1% [-14.5%, -1.6%] (n=213) | -8.1% [-14.3%, -1.6%] (n=213) |
| T3 by defect / other teacher, excess | 4.4% [-1.2%, 10.4%] (n=131) | 4.4% [-1.3%, 10.2%] (n=131) |
| T3 by defect / other teacher, beyond placebo | 3.8% [0.9%, 7.1%] (n=543) | 3.7% [0.4%, 7.1%] (n=542) |
| T3 by defect / extra narrator, excess | -2.3% [-8.4%, 4.9%] (n=87) | -2.3% [-8.5%, 4.4%] (n=87) |
| T3 by defect / extra narrator, beyond placebo | 0.7% [-3.3%, 4.6%] (n=300) | 0.7% [-3.0%, 4.5%] (n=300) |
| T3 by defect / well trodden, excess | 0.0% [0.0%, 0.0%] (n=4) | 0.0% [0.0%, 0.0%] (n=4) |
| T3 by defect / well trodden, beyond placebo | -5.2% [-25.0%, 25.0%] (n=4) | -5.2% [-25.0%, 25.0%] (n=4) |
| T3 variants / firm only, excess | -0.6% [-4.0%, 3.2%] (n=228) | -0.6% [-4.3%, 3.2%] (n=227) |
| T3 variants / firm only, beyond placebo | 0.2% [-2.4%, 2.7%] (n=770) | 0.2% [-2.5%, 2.8%] (n=768) |
| T3 variants / work:daraqutni ilal, excess | -2.9% [-6.5%, 1.0%] (n=149) | -3.0% [-6.7%, 0.9%] (n=149) |
| T3 variants / work:daraqutni ilal, beyond placebo | -0.1% [-2.9%, 2.6%] (n=431) | -0.2% [-3.1%, 2.5%] (n=430) |
| T3 variants / work:daraqutni tatabbu, excess | -8.0% [-37.5%, 6.0%] (n=3) | -8.0% [-37.5%, 6.0%] (n=3) |
| T3 variants / work:daraqutni tatabbu, beyond placebo | 11.2% [-16.0%, 40.6%] (n=8) | 11.2% [-15.6%, 38.8%] (n=8) |
| T3 variants / work:ibn abi hatim, excess | 1.8% [-2.9%, 6.6%] (n=115) | 1.8% [-3.2%, 6.9%] (n=114) |
| T3 variants / work:ibn abi hatim, beyond placebo | 0.2% [-3.4%, 3.3%] (n=417) | 0.2% [-3.2%, 3.8%] (n=416) |
| T3 variants / work:tirmidhi kabir, excess | -3.4% [-12.5%, 6.4%] (n=13) | -3.4% [-11.7%, 6.4%] (n=13) |
| T3 variants / work:tirmidhi kabir, beyond placebo | -5.1% [-15.9%, 4.3%] (n=45) | -5.1% [-16.2%, 5.3%] (n=45) |
| T3 variants / critic:abu hatim, excess | 0.8% [-3.8%, 6.0%] (n=80) | 0.8% [-3.9%, 5.8%] (n=80) |
| T3 variants / critic:abu hatim, beyond placebo | -0.5% [-4.3%, 3.1%] (n=276) | -0.5% [-4.2%, 3.3%] (n=276) |
| T3 variants / critic:abu zura, excess | 3.0% [-4.8%, 11.2%] (n=35) | 3.2% [-4.2%, 12.2%] (n=34) |
| T3 variants / critic:abu zura, beyond placebo | 1.5% [-4.4%, 6.5%] (n=138) | 1.6% [-4.4%, 7.5%] (n=137) |
| T3 variants / critic:ahmad, excess | – | – |
| T3 variants / critic:ahmad, beyond placebo | 50.0% [50.0%, 50.0%] (n=1) | 50.0% [50.0%, 50.0%] (n=1) |
| T3 variants / critic:ali ibn al madini, excess | 0.0% [0.0%, 0.0%] (n=1) | 0.0% [0.0%, 0.0%] (n=1) |
| T3 variants / critic:ali ibn al madini, beyond placebo | -25.0% [-25.0%, -25.0%] (n=1) | -25.0% [-25.0%, -25.0%] (n=1) |
| T3 variants / critic:bukhari, excess | -3.8% [-13.0%, 8.5%] (n=10) | -3.8% [-12.8%, 8.3%] (n=10) |
| T3 variants / critic:bukhari, beyond placebo | -6.4% [-18.5%, 4.4%] (n=37) | -6.4% [-18.3%, 5.4%] (n=37) |
| T3 variants / critic:daraqutni, excess | -3.1% [-6.5%, 0.6%] (n=151) | -3.1% [-6.7%, 0.8%] (n=151) |
| T3 variants / critic:daraqutni, beyond placebo | -0.1% [-2.8%, 2.5%] (n=437) | -0.2% [-3.1%, 2.4%] (n=436) |
| T3 variants / critic:ibn abi hatim, excess | – | – |
| T3 variants / critic:ibn abi hatim, beyond placebo | 2.1% [-50.0%, 21.4%] (n=4) | 2.1% [-50.0%, 21.4%] (n=4) |
| T3 variants / critic:tirmidhi, excess | -3.2% [-27.9%, 12.1%] (n=3) | -3.2% [-26.4%, 11.6%] (n=3) |
| T3 variants / critic:tirmidhi, beyond placebo | -1.2% [-25.0%, 16.1%] (n=7) | -1.2% [-25.0%, 18.7%] (n=7) |
| T3 variants / without five, excess | -0.6% [-3.7%, 2.7%] (n=280) | -0.6% [-3.8%, 2.6%] (n=279) |
| T3 variants / without five, beyond placebo | -0.3% [-2.8%, 2.1%] (n=901) | -0.3% [-2.8%, 2.3%] (n=899) |
| T3 variants / extra, excess | -1.2% [-4.3%, 1.8%] (n=323) | -1.2% [-4.2%, 1.9%] (n=319) |
| T3 variants / extra, beyond placebo | -1.0% [-3.4%, 1.1%] (n=1007) | -1.0% [-3.3%, 1.3%] (n=1002) |
| T3 variants / exclusions off, excess | -4.5% [-7.3%, -1.4%] (n=359) | -4.5% [-7.5%, -1.5%] (n=358) |
| T3 variants / exclusions off, beyond placebo | -5.7% [-8.0%, -3.5%] (n=1202) | -5.7% [-8.1%, -3.5%] (n=1199) |
| T3 variants / raw chains, excess | -1.5% [-4.6%, 1.5%] (n=388) | -1.4% [-4.6%, 1.5%] (n=387) |
| T3 variants / raw chains, beyond placebo | -1.1% [-3.5%, 0.9%] (n=1123) | -1.1% [-3.4%, 0.8%] (n=1121) |
| T3 chapter law / law, excess | 1.0% [-3.5%, 6.3%] (n=143) | 0.9% [-4.0%, 6.3%] (n=143) |
| T3 chapter law / law, beyond placebo | 0.5% [-3.4%, 4.1%] (n=448) | 0.4% [-3.5%, 4.2%] (n=447) |
| T3 chapter law / rest, excess | -2.1% [-6.0%, 2.2%] (n=137) | -2.0% [-6.2%, 2.3%] (n=136) |
| T3 chapter law / rest, beyond placebo | -1.0% [-4.2%, 2.1%] (n=453) | -0.9% [-4.2%, 2.4%] (n=452) |
| T3 chapter law narrow / law, excess | 2.4% [-4.4%, 13.5%] (n=18) | 2.4% [-4.9%, 10.8%] (n=18) |
| T3 chapter law narrow / law, beyond placebo | 0.7% [-6.0%, 9.0%] (n=50) | 0.7% [-6.0%, 8.6%] (n=50) |
| T3 chapter law narrow / rest, excess | -0.8% [-4.1%, 2.8%] (n=262) | -0.8% [-4.3%, 2.7%] (n=261) |
| T3 chapter law narrow / rest, beyond placebo | -0.3% [-2.8%, 2.1%] (n=851) | -0.3% [-2.9%, 2.3%] (n=849) |
| T4 phrases found | 111/276 | 92/275 |
| T4 verdicts found | 92/179 | 78/178 |
| T4(a) hit | 100.0% [100.0%, 100.0%] (n=109) | 98.9% [96.2%, 100.0%] (n=88) |
| T4(a) placebo | 100.0% [100.0%, 100.0%] (n=109) | 98.1% [95.2%, 100.0%] (n=88) |
| T4(a) above placebo | 0.0% [0.0%, 0.0%] (n=109) | 0.8% [-0.7%, 3.2%] (n=88) |
| T4(b) hit | 15.9% [7.6%, 25.2%] (n=107) | 12.5% [2.8%, 24.7%] (n=80) |
| T4(b) placebo | 7.0% [4.1%, 10.5%] (n=107) | 10.1% [3.9%, 17.4%] (n=80) |
| T4(b) above placebo | 8.9% [0.5%, 18.7%] (n=107) | 2.4% [-6.0%, 12.0%] (n=80) |
| T4(c) hit | 37.6% [27.0%, 49.6%] (n=109) | 32.6% [22.5%, 44.7%] (n=89) |
| T4(c) placebo | 16.9% [12.3%, 21.9%] (n=109) | 13.8% [8.7%, 20.2%] (n=89) |
| T4(c) above placebo | 20.7% [11.3%, 31.6%] (n=109) | 18.8% [9.4%, 29.9%] (n=89) |
| T4(d) hit | 0.0% | 0.0% |
| T4 pass bar | not met | not met |
| T5(b) all | 72.7% (n=139) | 73.6% (n=106) |
| T5(b) daraqutni ilal/daraqutni vs daraqutni tatabbu/daraqutni | 40.0% (n=5) | 25.0% (n=4) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu hatim | 78.1% (n=73) | 78.9% (n=57) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu zura | 68.4% (n=38) | 67.9% (n=28) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/bukhari | 81.8% (n=11) | 77.8% (n=9) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/tirmidhi | 0.0% (n=1) | – |
| T5(b) daraqutni tatabbu/daraqutni vs ibn abi hatim/abu hatim | 0.0% (n=1) | – |
| T5(b) daraqutni tatabbu/daraqutni vs ibn abi hatim/abu zura | 0.0% (n=2) | 0.0% (n=1) |
| T5(b) daraqutni tatabbu/daraqutni vs tirmidhi kabir/tirmidhi | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/bukhari | 100.0% (n=3) | 100.0% (n=2) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/tirmidhi | 100.0% (n=2) | 100.0% (n=2) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/bukhari | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/tirmidhi | 100.0% (n=1) | 100.0% (n=1) |
| T5(c) n | 8 | 8 |
| T5(c) excess | -8.0% [-37.5%, 6.0%] (n=3) | -8.0% [-37.5%, 6.0%] (n=3) |
| T5(c) beyond placebo | 11.2% [-15.3%, 36.8%] (n=8) | 11.2% [-15.3%, 36.8%] (n=8) |
| T5(c) agree majority | 75.0% [50.0%, 100.0%] (n=3) | 75.0% [50.0%, 100.0%] (n=3) |

<details><summary>Claude labels</summary>


| Claude labels | Registered | Saying |
|---|---:|---:|
| T1 base, no common link | 351 | 210 |
| T1 base, exact | 6.9% [5.8%, 8.1%] (n=2854) | 7.5% [6.4%, 8.6%] (n=2991) |
| T1 base, partial | 75.3% [73.4%, 77.1%] (n=2854) | 53.9% [51.8%, 56.2%] (n=2991) |
| T1 base, one off student | 2.5% [1.9%, 3.1%] (n=2854) | 4.4% [3.6%, 5.3%] (n=2991) |
| T1 base, one off teacher | 1.4% [1.0%, 1.9%] (n=2854) | 2.3% [1.7%, 2.8%] (n=2991) |
| T1 base, above | 1.1% [0.7%, 1.6%] (n=2854) | 1.7% [1.3%, 2.3%] (n=2991) |
| T1 base, below | 8.3% [7.2%, 9.5%] (n=2854) | 13.3% [12.1%, 14.8%] (n=2991) |
| T1 base, elsewhere | 4.4% [3.5%, 5.3%] (n=2854) | 16.9% [14.8%, 19.1%] (n=2991) |
| T1 base, exact or partial | 82.2% [80.5%, 83.8%] (n=2854) | 61.4% [59.2%, 63.6%] (n=2991) |
| T1 base, below among near | 80.9% [76.5%, 85.0%] (n=382) | 81.5% [78.0%, 84.7%] (n=649) |
| T1 base, daraqutni ilal exact / partial | 6.0% / 76.6% (n=1990) | 6.9% / 55.1% (n=2088) |
| T1 base, daraqutni tatabbu exact / partial | 11.5% / 79.3% (n=87) | 4.7% / 59.3% (n=86) |
| T1 base, ibn abi hatim exact / partial | 8.3% / 71.4% (n=675) | 8.8% / 49.6% (n=716) |
| T1 base, tirmidhi kabir exact / partial | 10.8% / 72.5% (n=102) | 11.9% / 56.4% (n=101) |
| T1 full, no common link | 281 | 169 |
| T1 full, exact | 7.2% [6.2%, 8.3%] (n=2924) | 7.8% [6.7%, 9.0%] (n=3032) |
| T1 full, partial | 74.7% [72.8%, 76.4%] (n=2924) | 53.2% [50.9%, 55.4%] (n=3032) |
| T1 full, one off student | 2.5% [2.0%, 3.2%] (n=2924) | 4.6% [3.8%, 5.4%] (n=3032) |
| T1 full, one off teacher | 1.5% [1.1%, 2.1%] (n=2924) | 2.4% [1.9%, 3.1%] (n=3032) |
| T1 full, above | 1.3% [0.9%, 1.8%] (n=2924) | 2.2% [1.6%, 2.7%] (n=3032) |
| T1 full, below | 8.4% [7.4%, 9.5%] (n=2924) | 13.3% [12.0%, 14.6%] (n=3032) |
| T1 full, elsewhere | 4.4% [3.6%, 5.1%] (n=2924) | 16.5% [14.4%, 18.7%] (n=3032) |
| T1 full, exact or partial | 81.9% [80.3%, 83.3%] (n=2924) | 61.0% [58.7%, 63.2%] (n=3032) |
| T1 full, below among near | 79.4% [75.3%, 83.6%] (n=402) | 79.5% [76.2%, 82.7%] (n=683) |
| T1 full, daraqutni ilal exact / partial | 6.2% / 76.2% (n=2029) | 7.3% / 54.5% (n=2109) |
| T1 full, daraqutni tatabbu exact / partial | 12.6% / 78.2% (n=87) | 5.7% / 58.6% (n=87) |
| T1 full, ibn abi hatim exact / partial | 8.9% / 70.3% (n=704) | 8.7% / 48.5% (n=732) |
| T1 full, tirmidhi kabir exact / partial | 11.5% / 71.2% (n=104) | 12.5% / 54.8% (n=104) |
| T2 more lines | 60.8% [58.2%, 63.4%] (n=2093) | 60.8% [58.2%, 63.4%] (n=2093) |
| T2 better grade | 78.7% [76.2%, 81.1%] (n=1668) | 78.7% [76.2%, 81.1%] (n=1668) |
| T2 special student | 74.0% [71.9%, 76.1%] (n=2363) | 74.6% [72.5%, 76.7%] (n=2374) |
| T2 unfamiliar route | 70.2% [65.4%, 75.4%] (n=410) | 68.4% [63.4%, 73.5%] (n=450) |
| T2 townsman | 67.2% [62.9%, 71.1%] (n=702) | 67.2% [62.9%, 71.1%] (n=702) |
| T2 special student difference | 7.8% [1.4%, 14.5%] (n=365) | 8.4% [1.9%, 15.0%] (n=365) |
| T2 cross-validation accuracy | 77.2% | 76.5% |
| T2 residual | 25.0% [23.0%, 27.0%] (n=3258) | 24.7% [22.7%, 26.6%] (n=3258) |
| T2 extra special student difference | 7.8% [1.4%, 14.5%] (n=365) | 8.4% [1.9%, 15.0%] (n=365) |
| T2 raw chains special student difference | 7.8% [1.4%, 14.5%] (n=365) | 8.4% [1.9%, 15.0%] (n=365) |
| T2 coefficient, lines | 0.7467 | 0.7662 |
| T2 coefficient, grade | 0.2938 | 0.2950 |
| T2 coefficient, special | 3.0093 | 3.2542 |
| T2 coefficient, trodden | -0.8074 | -0.7506 |
| T2 coefficient, city | 0.0196 | 0.0206 |
| T2 coefficient, raised | -0.3503 | -0.3330 |
| T2 coefficient, stopped companion | 1.9776 | 1.9665 |
| T2 coefficient, stopped successor | 0.9787 | 0.9804 |
| T2 coefficient, connected | 0.0092 | -0.0152 |
| T2 coefficient, disconnected | 1.1766 | 1.1823 |
| T2 coefficient, extra narrator | 0.4068 | 0.4053 |
| T3 n | 925 | 924 |
| T3 shift against | -4.8% [-8.6%, -0.8%] (n=274) | -4.8% [-8.7%, -0.3%] (n=273) |
| T3 placebo against | -4.2% [-6.1%, -2.2%] (n=925) | -4.2% [-6.0%, -2.2%] (n=924) |
| T3 excess | -0.6% [-4.0%, 2.8%] (n=274) | -0.6% [-4.0%, 3.1%] (n=273) |
| T3 beyond placebo | 0.5% [-1.9%, 2.8%] (n=925) | 0.6% [-1.8%, 3.0%] (n=924) |
| T3 agree majority | 85.6% [82.3%, 88.5%] (n=443) | 85.6% [82.5%, 88.5%] (n=443) |
| T3 firm minus leaning | 4.2% [-1.7%, 9.8%] (n=142) | 4.3% [-1.4%, 10.1%] (n=142) |
| T3 calibration / firm, excess | -0.6% [-4.3%, 3.2%] (n=221) | -0.6% [-4.3%, 3.5%] (n=220) |
| T3 calibration / firm, beyond placebo | 1.2% [-1.4%, 3.8%] (n=783) | 1.2% [-1.2%, 3.7%] (n=782) |
| T3 calibration / leaning, excess | -1.8% [-7.8%, 5.3%] (n=53) | -1.8% [-8.5%, 5.6%] (n=53) |
| T3 calibration / leaning, beyond placebo | -3.1% [-8.4%, 2.3%] (n=142) | -3.1% [-8.6%, 2.4%] (n=142) |
| T3 by defect / raf waqf, excess | -0.7% [-2.5%, 0.4%] (n=67) | -0.7% [-2.5%, 0.5%] (n=66) |
| T3 by defect / raf waqf, beyond placebo | -16.3% [-20.9%, -12.3%] (n=116) | -16.3% [-20.9%, -12.3%] (n=115) |
| T3 by defect / wasl irsal, excess | -9.2% [-15.8%, -2.6%] (n=74) | -9.2% [-16.1%, -2.4%] (n=74) |
| T3 by defect / wasl irsal, beyond placebo | -9.4% [-15.5%, -3.3%] (n=178) | -9.4% [-15.6%, -2.9%] (n=178) |
| T3 by defect / other teacher, excess | 4.0% [-2.2%, 10.1%] (n=134) | 4.0% [-2.1%, 10.8%] (n=134) |
| T3 by defect / other teacher, beyond placebo | 4.1% [1.1%, 7.1%] (n=572) | 4.1% [1.2%, 7.3%] (n=572) |
| T3 by defect / extra narrator, excess | -1.5% [-7.0%, 4.4%] (n=63) | -1.5% [-6.5%, 4.5%] (n=63) |
| T3 by defect / extra narrator, beyond placebo | 2.6% [-1.7%, 7.0%] (n=207) | 2.6% [-1.9%, 6.7%] (n=207) |
| T3 by defect / well trodden, excess | 3.0% [-3.1%, 22.5%] (n=3) | 3.0% [-3.1%, 22.5%] (n=3) |
| T3 by defect / well trodden, beyond placebo | 2.1% [-16.7%, 20.8%] (n=4) | 2.1% [-16.7%, 25.0%] (n=4) |
| T3 variants / firm only, excess | -0.6% [-4.3%, 3.2%] (n=221) | -0.6% [-4.3%, 3.5%] (n=220) |
| T3 variants / firm only, beyond placebo | 1.2% [-1.4%, 3.8%] (n=783) | 1.2% [-1.2%, 3.7%] (n=782) |
| T3 variants / work:daraqutni ilal, excess | -2.2% [-5.9%, 1.8%] (n=145) | -2.2% [-6.1%, 2.2%] (n=145) |
| T3 variants / work:daraqutni ilal, beyond placebo | 0.6% [-2.1%, 3.2%] (n=455) | 0.6% [-2.4%, 3.4%] (n=455) |
| T3 variants / work:daraqutni tatabbu, excess | -8.7% [-32.9%, 10.3%] (n=4) | -8.7% [-32.4%, 9.2%] (n=4) |
| T3 variants / work:daraqutni tatabbu, beyond placebo | -0.6% [-15.2%, 15.1%] (n=11) | -0.6% [-15.2%, 13.8%] (n=11) |
| T3 variants / work:ibn abi hatim, excess | 0.9% [-4.2%, 6.3%] (n=109) | 0.9% [-4.2%, 6.4%] (n=108) |
| T3 variants / work:ibn abi hatim, beyond placebo | 1.0% [-2.4%, 4.3%] (n=413) | 1.0% [-2.5%, 4.4%] (n=412) |
| T3 variants / work:tirmidhi kabir, excess | -0.6% [-9.3%, 9.6%] (n=16) | -0.6% [-9.2%, 7.8%] (n=16) |
| T3 variants / work:tirmidhi kabir, beyond placebo | -2.5% [-11.6%, 7.2%] (n=46) | -2.5% [-12.0%, 7.2%] (n=46) |
| T3 variants / critic:abu hatim, excess | -0.2% [-5.7%, 5.2%] (n=76) | -0.2% [-5.3%, 5.3%] (n=76) |
| T3 variants / critic:abu hatim, beyond placebo | -0.2% [-3.8%, 3.5%] (n=275) | -0.2% [-4.0%, 3.5%] (n=275) |
| T3 variants / critic:abu zura, excess | 2.6% [-5.2%, 12.0%] (n=33) | 2.8% [-5.0%, 12.0%] (n=32) |
| T3 variants / critic:abu zura, beyond placebo | 3.2% [-1.9%, 8.4%] (n=138) | 3.3% [-1.8%, 8.8%] (n=137) |
| T3 variants / critic:ahmad, excess | – | – |
| T3 variants / critic:ahmad, beyond placebo | 11.1% [7.1%, 25.0%] (n=2) | 11.1% [7.1%, 25.0%] (n=2) |
| T3 variants / critic:ali ibn al madini, excess | 0.0% [0.0%, 0.0%] (n=2) | 0.0% [0.0%, 0.0%] (n=2) |
| T3 variants / critic:ali ibn al madini, beyond placebo | -25.0% [-25.0%, -25.0%] (n=2) | -25.0% [-25.0%, -25.0%] (n=2) |
| T3 variants / critic:bukhari, excess | -0.3% [-7.9%, 9.6%] (n=12) | -0.3% [-7.4%, 8.3%] (n=12) |
| T3 variants / critic:bukhari, beyond placebo | -4.2% [-14.2%, 6.8%] (n=36) | -4.2% [-14.5%, 6.8%] (n=36) |
| T3 variants / critic:daraqutni, excess | -2.4% [-6.2%, 1.6%] (n=148) | -2.4% [-6.2%, 1.8%] (n=148) |
| T3 variants / critic:daraqutni, beyond placebo | 0.5% [-2.3%, 3.1%] (n=463) | 0.5% [-2.6%, 3.2%] (n=463) |
| T3 variants / critic:ibn abi hatim, excess | – | – |
| T3 variants / critic:ibn abi hatim, beyond placebo | 21.4% [21.4%, 21.4%] (n=1) | 21.4% [21.4%, 21.4%] (n=1) |
| T3 variants / critic:tirmidhi, excess | -3.3% [-30.0%, 22.5%] (n=3) | -3.3% [-31.2%, 21.7%] (n=3) |
| T3 variants / critic:tirmidhi, beyond placebo | 2.4% [-20.5%, 22.1%] (n=8) | 2.4% [-20.8%, 20.6%] (n=8) |
| T3 variants / without five, excess | -0.6% [-4.0%, 2.8%] (n=274) | -0.6% [-4.0%, 3.1%] (n=273) |
| T3 variants / without five, beyond placebo | 0.5% [-1.9%, 2.8%] (n=925) | 0.6% [-1.8%, 3.0%] (n=924) |
| T3 variants / extra, excess | -1.0% [-4.2%, 2.0%] (n=308) | -1.0% [-4.1%, 2.3%] (n=306) |
| T3 variants / extra, beyond placebo | -0.3% [-2.6%, 1.9%] (n=1036) | -0.2% [-2.4%, 1.9%] (n=1034) |
| T3 variants / exclusions off, excess | -4.8% [-8.2%, -1.6%] (n=350) | -4.8% [-8.2%, -1.4%] (n=349) |
| T3 variants / exclusions off, beyond placebo | -5.4% [-7.8%, -3.2%] (n=1212) | -5.4% [-7.7%, -3.2%] (n=1211) |
| T3 variants / raw chains, excess | -0.8% [-4.1%, 2.5%] (n=390) | -0.8% [-4.0%, 2.5%] (n=389) |
| T3 variants / raw chains, beyond placebo | -0.6% [-3.3%, 1.5%] (n=1157) | -0.6% [-3.1%, 1.6%] (n=1156) |
| T3 chapter law / law, excess | 2.1% [-2.4%, 7.2%] (n=140) | 2.1% [-2.7%, 7.3%] (n=140) |
| T3 chapter law / law, beyond placebo | 2.0% [-1.5%, 5.4%] (n=462) | 2.0% [-1.7%, 5.5%] (n=462) |
| T3 chapter law / rest, excess | -3.4% [-8.0%, 1.1%] (n=134) | -3.4% [-7.8%, 1.5%] (n=133) |
| T3 chapter law / rest, beyond placebo | -0.8% [-4.0%, 2.4%] (n=463) | -0.7% [-4.0%, 2.2%] (n=462) |
| T3 chapter law narrow / law, excess | 1.8% [-7.9%, 12.6%] (n=18) | 1.8% [-7.6%, 10.1%] (n=18) |
| T3 chapter law narrow / law, beyond placebo | 2.5% [-5.9%, 11.8%] (n=51) | 2.5% [-5.8%, 11.6%] (n=51) |
| T3 chapter law narrow / rest, excess | -0.7% [-4.3%, 3.1%] (n=256) | -0.6% [-4.3%, 3.3%] (n=255) |
| T3 chapter law narrow / rest, beyond placebo | 0.4% [-2.1%, 2.8%] (n=874) | 0.5% [-2.0%, 2.9%] (n=873) |
| T4 phrases found | 53/136 | 44/135 |
| T4 verdicts found | 50/131 | 41/130 |
| T4(a) hit | 98.0% [93.8%, 100.0%] (n=51) | 92.9% [83.3%, 100.0%] (n=42) |
| T4(a) placebo | 98.0% [93.8%, 100.0%] (n=51) | 94.5% [87.1%, 100.0%] (n=42) |
| T4(a) above placebo | 0.0% [0.0%, 0.0%] (n=51) | -1.7% [-5.4%, 0.0%] (n=42) |
| T4(b) hit | 6.4% [0.0%, 14.9%] (n=47) | 2.9% [0.0%, 10.0%] (n=34) |
| T4(b) placebo | 5.5% [2.6%, 8.7%] (n=47) | 8.2% [2.4%, 15.3%] (n=34) |
| T4(b) above placebo | 0.9% [-5.6%, 9.1%] (n=47) | -5.3% [-10.3%, -1.4%] (n=34) |
| T4(c) hit | 29.4% [16.7%, 42.0%] (n=51) | 19.0% [7.7%, 30.8%] (n=42) |
| T4(c) placebo | 19.6% [13.2%, 26.7%] (n=51) | 13.8% [8.2%, 20.7%] (n=42) |
| T4(c) above placebo | 9.8% [-1.5%, 20.4%] (n=51) | 5.2% [-5.0%, 15.4%] (n=42) |
| T4(d) hit | 0.0% | 0.0% |
| T4 pass bar | not met | not met |
| T5(b) all | 74.6% (n=130) | 74.0% (n=96) |
| T5(b) daraqutni ilal/daraqutni vs daraqutni tatabbu/daraqutni | 40.0% (n=5) | 33.3% (n=3) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu hatim | 79.7% (n=64) | 77.1% (n=48) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu zura | 74.4% (n=39) | 74.1% (n=27) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/bukhari | 87.5% (n=8) | 87.5% (n=8) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/tirmidhi | 100.0% (n=1) | – |
| T5(b) daraqutni tatabbu/daraqutni vs ibn abi hatim/abu hatim | 0.0% (n=1) | – |
| T5(b) daraqutni tatabbu/daraqutni vs ibn abi hatim/abu zura | 0.0% (n=2) | 0.0% (n=1) |
| T5(b) daraqutni tatabbu/daraqutni vs tirmidhi kabir/bukhari | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) daraqutni tatabbu/daraqutni vs tirmidhi kabir/tirmidhi | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/bukhari | 100.0% (n=3) | 100.0% (n=2) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/tirmidhi | 66.7% (n=3) | 66.7% (n=3) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/bukhari | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/tirmidhi | 100.0% (n=1) | 100.0% (n=1) |
| T5(c) n | 11 | 11 |
| T5(c) excess | -8.7% [-36.1%, 9.0%] (n=4) | -8.7% [-36.1%, 9.0%] (n=4) |
| T5(c) beyond placebo | -0.6% [-14.1%, 13.7%] (n=11) | -0.6% [-14.1%, 13.7%] (n=11) |
| T5(c) agree majority | 71.4% [50.0%, 100.0%] (n=5) | 71.4% [50.0%, 100.0%] (n=5) |

</details>

<details><summary>Codex labels</summary>


| Codex labels | Registered | Saying |
|---|---:|---:|
| T1 base, no common link | 352 | 200 |
| T1 base, exact | 7.5% [6.4%, 8.8%] (n=2736) | 7.8% [6.7%, 9.0%] (n=2884) |
| T1 base, partial | 74.1% [72.1%, 76.1%] (n=2736) | 52.4% [50.0%, 54.8%] (n=2884) |
| T1 base, one off student | 2.9% [2.3%, 3.6%] (n=2736) | 5.0% [4.1%, 5.8%] (n=2884) |
| T1 base, one off teacher | 1.5% [1.0%, 2.0%] (n=2736) | 2.4% [1.8%, 3.1%] (n=2884) |
| T1 base, above | 1.2% [0.9%, 1.7%] (n=2736) | 1.8% [1.3%, 2.4%] (n=2884) |
| T1 base, below | 7.9% [6.8%, 9.0%] (n=2736) | 12.4% [11.1%, 13.7%] (n=2884) |
| T1 base, elsewhere | 4.9% [3.9%, 5.8%] (n=2736) | 18.2% [16.0%, 20.6%] (n=2884) |
| T1 base, exact or partial | 81.6% [80.1%, 83.2%] (n=2736) | 60.2% [58.0%, 62.6%] (n=2884) |
| T1 base, below among near | 79.9% [75.2%, 84.0%] (n=369) | 80.4% [76.9%, 83.5%] (n=623) |
| T1 base, daraqutni ilal exact / partial | 6.2% / 76.0% (n=1811) | 7.0% / 54.0% (n=1910) |
| T1 base, daraqutni tatabbu exact / partial | 14.0% / 81.4% (n=86) | 5.7% / 60.9% (n=87) |
| T1 base, ibn abi hatim exact / partial | 9.0% / 68.9% (n=731) | 8.9% / 47.4% (n=776) |
| T1 base, tirmidhi kabir exact / partial | 14.8% / 70.4% (n=108) | 15.3% / 54.1% (n=111) |
| T1 full, no common link | 284 | 161 |
| T1 full, exact | 7.8% [6.7%, 9.0%] (n=2804) | 8.1% [7.0%, 9.4%] (n=2923) |
| T1 full, partial | 73.2% [71.3%, 75.0%] (n=2804) | 51.7% [49.6%, 53.9%] (n=2923) |
| T1 full, one off student | 3.0% [2.4%, 3.7%] (n=2804) | 5.2% [4.3%, 6.1%] (n=2923) |
| T1 full, one off teacher | 1.6% [1.1%, 2.1%] (n=2804) | 2.6% [1.9%, 3.4%] (n=2923) |
| T1 full, above | 1.5% [1.1%, 2.1%] (n=2804) | 2.1% [1.6%, 2.7%] (n=2923) |
| T1 full, below | 7.9% [6.9%, 9.0%] (n=2804) | 12.5% [11.3%, 13.8%] (n=2923) |
| T1 full, elsewhere | 5.0% [4.1%, 6.0%] (n=2804) | 17.7% [15.6%, 19.9%] (n=2923) |
| T1 full, exact or partial | 81.0% [79.2%, 82.6%] (n=2804) | 59.9% [57.6%, 62.0%] (n=2923) |
| T1 full, below among near | 77.8% [72.9%, 82.0%] (n=392) | 79.1% [75.3%, 82.3%] (n=656) |
| T1 full, daraqutni ilal exact / partial | 6.2% / 75.5% (n=1845) | 7.3% / 53.4% (n=1929) |
| T1 full, daraqutni tatabbu exact / partial | 12.6% / 82.8% (n=87) | 6.7% / 59.6% (n=89) |
| T1 full, ibn abi hatim exact / partial | 10.0% / 67.1% (n=761) | 9.2% / 46.5% (n=791) |
| T1 full, tirmidhi kabir exact / partial | 15.3% / 68.5% (n=111) | 15.8% / 52.6% (n=114) |
| T2 more lines | 59.0% [56.3%, 61.6%] (n=1998) | 59.0% [56.3%, 61.6%] (n=1998) |
| T2 better grade | 78.6% [75.8%, 81.3%] (n=1464) | 78.6% [75.8%, 81.3%] (n=1464) |
| T2 special student | 76.3% [74.2%, 78.3%] (n=2127) | 76.9% [74.8%, 78.8%] (n=2130) |
| T2 unfamiliar route | 69.5% [63.5%, 74.9%] (n=370) | 67.2% [61.0%, 72.4%] (n=418) |
| T2 townsman | 69.4% [65.4%, 73.8%] (n=605) | 69.4% [65.4%, 73.8%] (n=605) |
| T2 special student difference | 15.9% [9.9%, 22.2%] (n=423) | 14.9% [9.0%, 21.2%] (n=418) |
| T2 cross-validation accuracy | 76.5% | 76.6% |
| T2 residual | 28.4% [26.6%, 30.5%] (n=3200) | 27.9% [26.2%, 30.0%] (n=3200) |
| T2 extra special student difference | 15.9% [9.9%, 22.2%] (n=423) | 14.9% [9.0%, 21.2%] (n=418) |
| T2 raw chains special student difference | 15.9% [9.9%, 22.2%] (n=423) | 14.9% [9.0%, 21.2%] (n=418) |
| T2 coefficient, lines | 0.6032 | 0.6222 |
| T2 coefficient, grade | 0.2675 | 0.2729 |
| T2 coefficient, special | 3.9335 | 4.1349 |
| T2 coefficient, trodden | -0.7734 | -0.7405 |
| T2 coefficient, city | -0.0605 | -0.0566 |
| T2 coefficient, raised | -0.0490 | -0.0522 |
| T2 coefficient, stopped companion | 2.2996 | 2.3050 |
| T2 coefficient, stopped successor | 1.6545 | 1.6752 |
| T2 coefficient, connected | -0.0409 | -0.0401 |
| T2 coefficient, disconnected | 0.9692 | 0.9802 |
| T2 coefficient, extra narrator | 0.7778 | 0.7784 |
| T3 n | 892 | 891 |
| T3 shift against | -4.2% [-8.0%, -0.2%] (n=285) | -4.1% [-8.0%, 0.3%] (n=284) |
| T3 placebo against | -3.6% [-5.4%, -1.5%] (n=892) | -3.5% [-5.5%, -1.5%] (n=891) |
| T3 excess | -0.6% [-3.8%, 2.4%] (n=285) | -0.6% [-3.6%, 2.8%] (n=284) |
| T3 beyond placebo | -0.5% [-2.8%, 1.8%] (n=892) | -0.5% [-2.7%, 1.8%] (n=891) |
| T3 agree majority | 84.9% [81.3%, 88.0%] (n=403) | 84.9% [81.4%, 87.8%] (n=403) |
| T3 firm minus leaning | 1.4% [-4.3%, 6.9%] (n=140) | 1.4% [-4.2%, 7.0%] (n=140) |
| T3 calibration / firm, excess | -0.9% [-4.6%, 2.7%] (n=227) | -0.9% [-4.4%, 3.1%] (n=226) |
| T3 calibration / firm, beyond placebo | -0.3% [-2.8%, 2.1%] (n=752) | -0.3% [-2.9%, 2.2%] (n=751) |
| T3 calibration / leaning, excess | -0.3% [-5.7%, 5.4%] (n=58) | -0.3% [-4.9%, 5.6%] (n=58) |
| T3 calibration / leaning, beyond placebo | -1.7% [-6.7%, 3.4%] (n=140) | -1.7% [-6.5%, 3.6%] (n=140) |
| T3 by defect / raf waqf, excess | -0.2% [-1.7%, 0.8%] (n=74) | -0.1% [-1.6%, 0.7%] (n=73) |
| T3 by defect / raf waqf, beyond placebo | -18.2% [-22.9%, -13.5%] (n=123) | -18.2% [-23.4%, -14.0%] (n=122) |
| T3 by defect / wasl irsal, excess | -5.4% [-13.6%, 1.5%] (n=79) | -5.4% [-13.3%, 1.9%] (n=79) |
| T3 by defect / wasl irsal, beyond placebo | -5.9% [-12.1%, 0.2%] (n=198) | -5.9% [-12.5%, -0.1%] (n=198) |
| T3 by defect / other teacher, excess | 4.4% [-1.4%, 10.5%] (n=136) | 4.4% [-1.4%, 10.5%] (n=136) |
| T3 by defect / other teacher, beyond placebo | 3.1% [-0.0%, 6.2%] (n=527) | 3.1% [0.0%, 6.4%] (n=527) |
| T3 by defect / extra narrator, excess | -0.9% [-7.3%, 5.8%] (n=84) | -0.9% [-7.7%, 6.3%] (n=84) |
| T3 by defect / extra narrator, beyond placebo | 1.3% [-3.1%, 5.4%] (n=286) | 1.3% [-2.8%, 5.6%] (n=286) |
| T3 by defect / well trodden, excess | 0.0% [0.0%, 0.0%] (n=3) | 0.0% [0.0%, 0.0%] (n=3) |
| T3 by defect / well trodden, beyond placebo | -1.2% [-25.0%, 33.3%] (n=3) | -1.2% [-25.0%, 33.3%] (n=3) |
| T3 variants / firm only, excess | -0.9% [-4.6%, 2.7%] (n=227) | -0.9% [-4.4%, 3.1%] (n=226) |
| T3 variants / firm only, beyond placebo | -0.3% [-2.8%, 2.1%] (n=752) | -0.3% [-2.9%, 2.2%] (n=751) |
| T3 variants / work:daraqutni ilal, excess | -3.1% [-7.0%, 0.7%] (n=145) | -3.1% [-7.1%, 0.8%] (n=145) |
| T3 variants / work:daraqutni ilal, beyond placebo | -0.2% [-2.9%, 2.4%] (n=416) | -0.2% [-3.2%, 2.7%] (n=416) |
| T3 variants / work:daraqutni tatabbu, excess | -16.4% [-49.6%, 4.8%] (n=2) | -16.4% [-49.9%, 5.6%] (n=2) |
| T3 variants / work:daraqutni tatabbu, beyond placebo | 8.4% [-18.9%, 36.9%] (n=8) | 8.4% [-20.6%, 37.8%] (n=8) |
| T3 variants / work:ibn abi hatim, excess | 1.5% [-3.2%, 6.0%] (n=125) | 1.6% [-2.8%, 6.1%] (n=124) |
| T3 variants / work:ibn abi hatim, beyond placebo | -0.1% [-3.3%, 3.2%] (n=422) | -0.1% [-3.4%, 3.0%] (n=421) |
| T3 variants / work:tirmidhi kabir, excess | -3.0% [-11.3%, 7.9%] (n=13) | -3.0% [-10.4%, 7.1%] (n=13) |
| T3 variants / work:tirmidhi kabir, beyond placebo | -5.4% [-15.9%, 5.1%] (n=46) | -5.4% [-15.1%, 4.6%] (n=46) |
| T3 variants / critic:abu hatim, excess | 0.4% [-3.8%, 5.1%] (n=90) | 0.4% [-4.0%, 5.2%] (n=90) |
| T3 variants / critic:abu hatim, beyond placebo | -1.6% [-5.3%, 2.2%] (n=283) | -1.6% [-5.2%, 2.0%] (n=283) |
| T3 variants / critic:abu zura, excess | 4.0% [-3.6%, 13.0%] (n=35) | 4.2% [-2.7%, 12.5%] (n=34) |
| T3 variants / critic:abu zura, beyond placebo | 3.1% [-2.3%, 8.2%] (n=138) | 3.2% [-2.0%, 8.2%] (n=137) |
| T3 variants / critic:ahmad, excess | – | – |
| T3 variants / critic:ahmad, beyond placebo | 50.0% [50.0%, 50.0%] (n=1) | 50.0% [50.0%, 50.0%] (n=1) |
| T3 variants / critic:ali ibn al madini, excess | 0.0% [0.0%, 0.0%] (n=1) | 0.0% [0.0%, 0.0%] (n=1) |
| T3 variants / critic:ali ibn al madini, beyond placebo | -25.0% [-25.0%, -25.0%] (n=1) | -25.0% [-25.0%, -25.0%] (n=1) |
| T3 variants / critic:bukhari, excess | -4.5% [-13.2%, 9.1%] (n=9) | -4.5% [-12.0%, 9.6%] (n=9) |
| T3 variants / critic:bukhari, beyond placebo | -7.2% [-19.0%, 4.1%] (n=38) | -7.2% [-18.1%, 3.8%] (n=38) |
| T3 variants / critic:daraqutni, excess | -3.4% [-7.2%, 0.5%] (n=147) | -3.4% [-7.3%, 0.3%] (n=147) |
| T3 variants / critic:daraqutni, beyond placebo | -0.3% [-2.9%, 2.4%] (n=423) | -0.3% [-3.3%, 2.7%] (n=423) |
| T3 variants / critic:ibn abi hatim, excess | – | – |
| T3 variants / critic:ibn abi hatim, beyond placebo | -10.8% [-70.0%, 18.8%] (n=2) | -10.8% [-70.0%, 18.8%] (n=2) |
| T3 variants / critic:tirmidhi, excess | 1.4% [-25.0%, 45.5%] (n=3) | 1.4% [-25.0%, 45.3%] (n=3) |
| T3 variants / critic:tirmidhi, beyond placebo | 2.8% [-26.0%, 26.2%] (n=6) | 2.8% [-25.0%, 25.6%] (n=6) |
| T3 variants / without five, excess | -0.6% [-3.8%, 2.4%] (n=285) | -0.6% [-3.6%, 2.8%] (n=284) |
| T3 variants / without five, beyond placebo | -0.5% [-2.8%, 1.8%] (n=892) | -0.5% [-2.7%, 1.8%] (n=891) |
| T3 variants / extra, excess | -1.9% [-4.9%, 0.7%] (n=331) | -1.8% [-4.6%, 1.3%] (n=330) |
| T3 variants / extra, beyond placebo | -1.3% [-3.5%, 0.9%] (n=998) | -1.2% [-3.5%, 0.9%] (n=997) |
| T3 variants / exclusions off, excess | -4.9% [-7.9%, -2.1%] (n=353) | -4.9% [-7.8%, -1.9%] (n=352) |
| T3 variants / exclusions off, beyond placebo | -6.0% [-8.3%, -3.8%] (n=1161) | -6.0% [-8.3%, -3.9%] (n=1159) |
| T3 variants / raw chains, excess | -1.1% [-4.4%, 2.3%] (n=399) | -1.1% [-4.3%, 2.5%] (n=398) |
| T3 variants / raw chains, beyond placebo | -1.5% [-4.1%, 0.9%] (n=1109) | -1.5% [-4.2%, 1.0%] (n=1108) |
| T3 chapter law / law, excess | 1.5% [-3.4%, 6.6%] (n=145) | 1.5% [-3.0%, 6.7%] (n=145) |
| T3 chapter law / law, beyond placebo | 0.6% [-3.0%, 4.3%] (n=452) | 0.6% [-2.8%, 4.2%] (n=452) |
| T3 chapter law / rest, excess | -2.7% [-6.7%, 1.5%] (n=140) | -2.6% [-6.5%, 1.3%] (n=139) |
| T3 chapter law / rest, beyond placebo | -1.6% [-4.6%, 1.5%] (n=440) | -1.6% [-4.7%, 1.5%] (n=439) |
| T3 chapter law narrow / law, excess | -1.0% [-13.8%, 8.2%] (n=18) | -1.0% [-14.4%, 8.2%] (n=18) |
| T3 chapter law narrow / law, beyond placebo | 1.3% [-7.2%, 10.7%] (n=50) | 1.3% [-6.4%, 10.3%] (n=50) |
| T3 chapter law narrow / rest, excess | -0.5% [-3.9%, 2.6%] (n=267) | -0.5% [-3.7%, 2.9%] (n=266) |
| T3 chapter law narrow / rest, beyond placebo | -0.6% [-3.0%, 1.8%] (n=842) | -0.6% [-2.9%, 1.8%] (n=841) |
| T4 phrases found | 112/267 | 92/266 |
| T4 verdicts found | 95/182 | 80/181 |
| T4(a) hit | 100.0% [100.0%, 100.0%] (n=110) | 100.0% [100.0%, 100.0%] (n=89) |
| T4(a) placebo | 100.0% [100.0%, 100.0%] (n=110) | 100.0% [100.0%, 100.0%] (n=89) |
| T4(a) above placebo | 0.0% [0.0%, 0.0%] (n=110) | 0.0% [0.0%, 0.0%] (n=89) |
| T4(b) hit | 17.6% [9.9%, 25.0%] (n=108) | 16.7% [7.6%, 26.3%] (n=84) |
| T4(b) placebo | 6.0% [3.0%, 9.7%] (n=108) | 9.0% [5.2%, 13.2%] (n=84) |
| T4(b) above placebo | 11.6% [4.0%, 18.8%] (n=108) | 7.6% [-1.2%, 17.4%] (n=84) |
| T4(c) hit | 40.0% [29.2%, 51.5%] (n=110) | 39.3% [27.7%, 51.6%] (n=89) |
| T4(c) placebo | 15.5% [11.5%, 19.8%] (n=110) | 15.7% [11.1%, 21.7%] (n=89) |
| T4(c) above placebo | 24.5% [13.5%, 36.5%] (n=110) | 23.6% [12.2%, 35.2%] (n=89) |
| T4(d) hit | – | – |
| T4 pass bar | not met | not met |
| T5(b) all | 74.8% (n=131) | 76.0% (n=96) |
| T5(b) daraqutni ilal/daraqutni vs daraqutni tatabbu/daraqutni | 40.0% (n=5) | 25.0% (n=4) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu hatim | 83.1% (n=65) | 85.1% (n=47) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu zura | 64.9% (n=37) | 65.4% (n=26) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/bukhari | 80.0% (n=10) | 75.0% (n=8) |
| T5(b) daraqutni tatabbu/daraqutni vs ibn abi hatim/abu hatim | 66.7% (n=3) | 100.0% (n=2) |
| T5(b) daraqutni tatabbu/daraqutni vs ibn abi hatim/abu zura | 33.3% (n=3) | 50.0% (n=2) |
| T5(b) daraqutni tatabbu/daraqutni vs tirmidhi kabir/tirmidhi | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/bukhari | 100.0% (n=3) | 100.0% (n=2) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/tirmidhi | 100.0% (n=2) | 100.0% (n=2) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/bukhari | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/tirmidhi | 100.0% (n=1) | 100.0% (n=1) |
| T5(c) n | 8 | 8 |
| T5(c) excess | -16.4% [-53.0%, 4.5%] (n=2) | -16.4% [-53.0%, 4.5%] (n=2) |
| T5(c) beyond placebo | 8.4% [-17.9%, 34.4%] (n=8) | 8.4% [-17.9%, 34.4%] (n=8) |
| T5(c) agree majority | 66.7% [50.0%, 100.0%] (n=4) | 66.7% [50.0%, 100.0%] (n=4) |

</details>

### Development

| Labels | Placed cases | Theme only |
|---|---:|---:|
| final | 3454 | 2 |
| claude | 3429 | 2 |
| codex | 3428 | 2 |

| Prediction | Registered | Saying | Conclusion |
|---|---|---|---|
| T1 Juynboll | not met | not met | The conclusion holds. |
| T1 Özkan | met | met | The conclusion holds. |
| T1 Juynboll (variant) | met | met | The conclusion holds. |
| T2 later rules | not met | not met | The conclusion holds. |
| T2 early critics | unclear | unclear | The conclusion holds. |
| T3 S | unclear | unclear | The conclusion holds. |
| T3 R | unclear | unclear | The conclusion holds. |
| T3 C | not met | not met | The conclusion holds. |
| T4 C | not met | not met | The conclusion holds. |
| T4 S | unclear | unclear | The conclusion holds. |
| T5c S | too few | too few | The conclusion holds. |
| T5c R | too few | too few | The conclusion holds. |
| T5c C | too few | too few | The conclusion holds. |

| Final labels | Registered | Saying |
|---|---:|---:|
| T1 base, no common link | 329 | 215 |
| T1 base, exact | 7.9% [6.8%, 9.1%] (n=2837) | 7.4% [6.3%, 8.6%] (n=2949) |
| T1 base, partial | 72.2% [70.0%, 74.2%] (n=2837) | 53.9% [51.4%, 56.1%] (n=2949) |
| T1 base, one off student | 3.2% [2.5%, 3.9%] (n=2837) | 4.9% [4.0%, 5.7%] (n=2949) |
| T1 base, one off teacher | 1.8% [1.3%, 2.3%] (n=2837) | 2.6% [2.1%, 3.3%] (n=2949) |
| T1 base, above | 1.6% [1.2%, 2.2%] (n=2837) | 2.6% [2.0%, 3.3%] (n=2949) |
| T1 base, below | 7.7% [6.7%, 8.7%] (n=2837) | 12.1% [10.8%, 13.5%] (n=2949) |
| T1 base, elsewhere | 5.7% [4.8%, 6.6%] (n=2837) | 16.4% [14.7%, 18.6%] (n=2949) |
| T1 base, exact or partial | 80.0% [78.4%, 81.8%] (n=2837) | 61.3% [58.8%, 63.5%] (n=2949) |
| T1 base, below among near | 76.3% [71.7%, 80.5%] (n=405) | 76.3% [72.7%, 79.9%] (n=657) |
| T1 base, daraqutni ilal exact / partial | 6.0% / 75.1% (n=1843) | 6.3% / 56.8% (n=1913) |
| T1 base, daraqutni tatabbu exact / partial | 14.3% / 71.4% (n=70) | 11.9% / 59.7% (n=67) |
| T1 base, ibn abi hatim exact / partial | 10.4% / 66.6% (n=796) | 8.0% / 48.2% (n=836) |
| T1 base, tirmidhi kabir exact / partial | 14.8% / 64.8% (n=128) | 16.5% / 45.1% (n=133) |
| T1 full, no common link | 275 | 177 |
| T1 full, exact | 8.0% [6.8%, 9.1%] (n=2891) | 7.7% [6.7%, 8.9%] (n=2987) |
| T1 full, partial | 71.6% [69.5%, 73.8%] (n=2891) | 53.2% [50.9%, 55.6%] (n=2987) |
| T1 full, one off student | 3.4% [2.7%, 4.1%] (n=2891) | 5.1% [4.3%, 6.0%] (n=2987) |
| T1 full, one off teacher | 2.0% [1.5%, 2.6%] (n=2891) | 2.9% [2.3%, 3.6%] (n=2987) |
| T1 full, above | 1.9% [1.4%, 2.5%] (n=2891) | 2.6% [1.9%, 3.3%] (n=2987) |
| T1 full, below | 7.6% [6.6%, 8.7%] (n=2891) | 12.4% [11.0%, 13.9%] (n=2987) |
| T1 full, elsewhere | 5.4% [4.6%, 6.3%] (n=2891) | 16.1% [14.0%, 18.0%] (n=2987) |
| T1 full, exact or partial | 79.6% [77.8%, 81.3%] (n=2891) | 60.9% [58.7%, 63.3%] (n=2987) |
| T1 full, below among near | 73.6% [69.1%, 78.0%] (n=432) | 76.2% [72.0%, 79.7%] (n=688) |
| T1 full, daraqutni ilal exact / partial | 6.1% / 74.6% (n=1874) | 6.6% / 56.1% (n=1937) |
| T1 full, daraqutni tatabbu exact / partial | 12.9% / 72.9% (n=70) | 11.9% / 59.7% (n=67) |
| T1 full, ibn abi hatim exact / partial | 10.8% / 65.7% (n=817) | 8.7% / 47.4% (n=848) |
| T1 full, tirmidhi kabir exact / partial | 14.6% / 65.4% (n=130) | 16.3% / 44.4% (n=135) |
| T2 more lines | 61.9% [59.1%, 64.7%] (n=2302) | 61.9% [59.1%, 64.7%] (n=2302) |
| T2 better grade | 81.0% [78.4%, 83.4%] (n=1732) | 81.0% [78.4%, 83.4%] (n=1732) |
| T2 special student | 73.6% [71.3%, 75.8%] (n=2529) | 73.7% [71.4%, 75.8%] (n=2521) |
| T2 unfamiliar route | 70.8% [65.9%, 76.1%] (n=463) | 68.5% [63.0%, 74.3%] (n=485) |
| T2 townsman | 66.6% [62.1%, 71.0%] (n=697) | 66.6% [62.1%, 71.0%] (n=697) |
| T2 special student difference | 12.1% [5.8%, 18.5%] (n=471) | 12.7% [6.2%, 19.4%] (n=472) |
| T2 cross-validation accuracy | 77.1% | 77.3% |
| T2 residual | 26.6% [25.0%, 28.5%] (n=3588) | 26.9% [25.2%, 28.7%] (n=3588) |
| T2 extra special student difference | 12.1% [5.8%, 18.5%] (n=471) | 12.7% [6.2%, 19.4%] (n=472) |
| T2 raw chains special student difference | 12.1% [5.8%, 18.5%] (n=471) | 12.7% [6.2%, 19.4%] (n=472) |
| T2 coefficient, lines | 0.7006 | 0.7267 |
| T2 coefficient, grade | 0.3305 | 0.3337 |
| T2 coefficient, special | 3.3231 | 3.4859 |
| T2 coefficient, trodden | -0.9177 | -0.9150 |
| T2 coefficient, city | -0.0264 | -0.0224 |
| T2 coefficient, raised | -0.5228 | -0.5277 |
| T2 coefficient, stopped companion | 1.3505 | 1.3254 |
| T2 coefficient, stopped successor | 1.9225 | 1.9397 |
| T2 coefficient, connected | -0.1560 | -0.1639 |
| T2 coefficient, disconnected | 0.9594 | 0.9922 |
| T2 coefficient, extra narrator | 0.8445 | 0.8401 |
| T3 n | 958 | 957 |
| T3 shift against | -5.0% [-8.4%, -1.2%] (n=306) | -5.0% [-8.5%, -1.4%] (n=305) |
| T3 placebo against | -3.1% [-5.6%, -0.4%] (n=958) | -3.1% [-5.4%, -0.3%] (n=957) |
| T3 excess | -2.0% [-5.2%, 1.5%] (n=306) | -1.9% [-5.5%, 1.5%] (n=305) |
| T3 beyond placebo | 0.9% [-1.7%, 3.6%] (n=958) | 0.9% [-1.8%, 3.5%] (n=957) |
| T3 agree majority | 83.7% [79.0%, 87.8%] (n=475) | 83.7% [79.0%, 87.5%] (n=475) |
| T3 firm minus leaning | 3.5% [-4.3%, 11.2%] (n=118) | 3.6% [-3.3%, 11.6%] (n=118) |
| T3 calibration / firm, excess | -1.3% [-4.8%, 2.5%] (n=255) | -1.3% [-5.1%, 2.4%] (n=254) |
| T3 calibration / firm, beyond placebo | 1.3% [-1.5%, 4.2%] (n=840) | 1.3% [-1.7%, 4.1%] (n=839) |
| T3 calibration / leaning, excess | -5.9% [-13.9%, 0.8%] (n=51) | -5.9% [-13.8%, -0.2%] (n=51) |
| T3 calibration / leaning, beyond placebo | -2.3% [-10.0%, 4.9%] (n=118) | -2.3% [-9.6%, 4.5%] (n=118) |
| T3 by defect / raf waqf, excess | -1.5% [-3.8%, 0.3%] (n=72) | -1.5% [-3.8%, 0.3%] (n=71) |
| T3 by defect / raf waqf, beyond placebo | -9.3% [-15.0%, -4.1%] (n=125) | -9.2% [-14.7%, -4.2%] (n=124) |
| T3 by defect / wasl irsal, excess | -7.9% [-14.4%, -1.3%] (n=93) | -7.9% [-14.6%, -1.3%] (n=93) |
| T3 by defect / wasl irsal, beyond placebo | -8.1% [-13.8%, -2.2%] (n=222) | -8.1% [-14.5%, -2.2%] (n=222) |
| T3 by defect / other teacher, excess | -2.4% [-7.3%, 3.1%] (n=154) | -2.4% [-7.2%, 2.8%] (n=154) |
| T3 by defect / other teacher, beyond placebo | 3.7% [0.4%, 7.0%] (n=593) | 3.7% [0.3%, 7.0%] (n=593) |
| T3 by defect / extra narrator, excess | 1.2% [-5.0%, 7.7%] (n=107) | 1.2% [-5.3%, 7.3%] (n=107) |
| T3 by defect / extra narrator, beyond placebo | 1.7% [-3.6%, 7.3%] (n=341) | 1.7% [-3.7%, 6.9%] (n=341) |
| T3 by defect / well trodden, excess | – | – |
| T3 by defect / well trodden, beyond placebo | 37.5% [37.5%, 37.5%] (n=1) | 37.5% [37.5%, 37.5%] (n=1) |
| T3 variants / firm only, excess | -1.3% [-4.8%, 2.5%] (n=255) | -1.3% [-5.1%, 2.4%] (n=254) |
| T3 variants / firm only, beyond placebo | 1.3% [-1.5%, 4.2%] (n=840) | 1.3% [-1.7%, 4.1%] (n=839) |
| T3 variants / work:daraqutni ilal, excess | -0.1% [-3.7%, 3.3%] (n=164) | -0.1% [-3.6%, 3.3%] (n=163) |
| T3 variants / work:daraqutni ilal, beyond placebo | 2.4% [-0.4%, 5.2%] (n=484) | 2.4% [-0.5%, 5.1%] (n=483) |
| T3 variants / work:daraqutni tatabbu, excess | 10.8% [-1.2%, 27.9%] (n=3) | 10.8% [-1.2%, 29.0%] (n=3) |
| T3 variants / work:daraqutni tatabbu, beyond placebo | 37.2% [-7.1%, 67.4%] (n=5) | 37.2% [-7.6%, 67.4%] (n=5) |
| T3 variants / work:ibn abi hatim, excess | -3.9% [-9.4%, 1.7%] (n=127) | -3.9% [-9.3%, 1.2%] (n=127) |
| T3 variants / work:ibn abi hatim, beyond placebo | -0.1% [-3.9%, 3.6%] (n=426) | -0.1% [-4.0%, 3.6%] (n=426) |
| T3 variants / work:tirmidhi kabir, excess | 0.4% [-5.8%, 10.5%] (n=12) | 0.4% [-5.6%, 9.4%] (n=12) |
| T3 variants / work:tirmidhi kabir, beyond placebo | 0.4% [-8.4%, 8.5%] (n=43) | 0.4% [-8.0%, 8.7%] (n=43) |
| T3 variants / critic:abu hatim, excess | -4.3% [-9.2%, 0.8%] (n=92) | -4.3% [-9.5%, 0.7%] (n=92) |
| T3 variants / critic:abu hatim, beyond placebo | -1.1% [-5.1%, 3.1%] (n=281) | -1.1% [-5.1%, 3.0%] (n=281) |
| T3 variants / critic:abu zura, excess | -2.8% [-13.4%, 8.9%] (n=33) | -2.8% [-13.6%, 7.0%] (n=33) |
| T3 variants / critic:abu zura, beyond placebo | 1.2% [-4.5%, 6.7%] (n=138) | 1.2% [-5.2%, 6.5%] (n=138) |
| T3 variants / critic:ahmad, excess | – | – |
| T3 variants / critic:ahmad, beyond placebo | 37.5% [25.0%, 50.0%] (n=2) | 37.5% [25.0%, 50.0%] (n=2) |
| T3 variants / critic:ali ibn al madini, excess | -3.1% [-14.3%, 0.5%] (n=2) | -3.1% [-14.3%, 0.5%] (n=2) |
| T3 variants / critic:ali ibn al madini, beyond placebo | 24.8% [-11.1%, 75.0%] (n=2) | 24.8% [-11.1%, 75.0%] (n=2) |
| T3 variants / critic:bukhari, excess | -0.2% [-9.2%, 11.4%] (n=9) | -0.2% [-9.6%, 11.5%] (n=9) |
| T3 variants / critic:bukhari, beyond placebo | -1.0% [-12.6%, 9.1%] (n=34) | -1.0% [-12.8%, 9.1%] (n=34) |
| T3 variants / critic:daraqutni, excess | -0.2% [-3.7%, 3.1%] (n=166) | -0.1% [-3.6%, 3.3%] (n=165) |
| T3 variants / critic:daraqutni, beyond placebo | 2.3% [-0.6%, 5.1%] (n=486) | 2.3% [-0.6%, 5.0%] (n=485) |
| T3 variants / critic:ibn abi hatim, excess | 68.6% [42.5%, 79.7%] (n=2) | 68.6% [44.4%, 79.4%] (n=2) |
| T3 variants / critic:ibn abi hatim, beyond placebo | 6.0% [-0.7%, 24.9%] (n=8) | 6.0% [-0.5%, 24.9%] (n=8) |
| T3 variants / critic:tirmidhi, excess | 7.5% [0.5%, 15.3%] (n=2) | 7.5% [0.5%, 16.6%] (n=2) |
| T3 variants / critic:tirmidhi, beyond placebo | 6.9% [-3.9%, 24.2%] (n=7) | 6.9% [-2.9%, 24.6%] (n=7) |
| T3 variants / without five, excess | -2.0% [-5.2%, 1.4%] (n=305) | -2.0% [-5.6%, 1.4%] (n=304) |
| T3 variants / without five, beyond placebo | 0.8% [-1.7%, 3.5%] (n=956) | 0.9% [-1.8%, 3.4%] (n=955) |
| T3 variants / extra, excess | -1.8% [-4.9%, 1.4%] (n=353) | -1.9% [-5.1%, 1.3%] (n=353) |
| T3 variants / extra, beyond placebo | 0.2% [-2.2%, 2.6%] (n=1083) | 0.2% [-2.4%, 2.5%] (n=1081) |
| T3 variants / exclusions off, excess | -4.5% [-7.4%, -1.4%] (n=395) | -4.5% [-7.7%, -1.5%] (n=394) |
| T3 variants / exclusions off, beyond placebo | -4.6% [-6.7%, -2.3%] (n=1311) | -4.6% [-7.0%, -2.4%] (n=1310) |
| T3 variants / raw chains, excess | -0.8% [-3.4%, 2.1%] (n=407) | -0.8% [-3.5%, 2.0%] (n=406) |
| T3 variants / raw chains, beyond placebo | -0.3% [-2.2%, 1.7%] (n=1192) | -0.3% [-2.3%, 1.6%] (n=1191) |
| T3 chapter law / law, excess | -0.8% [-5.3%, 3.7%] (n=170) | -0.8% [-5.4%, 3.6%] (n=169) |
| T3 chapter law / law, beyond placebo | 0.5% [-3.1%, 4.2%] (n=478) | 0.5% [-3.0%, 3.8%] (n=477) |
| T3 chapter law / rest, excess | -3.9% [-8.5%, 0.6%] (n=136) | -3.9% [-8.3%, 0.6%] (n=136) |
| T3 chapter law / rest, beyond placebo | 1.4% [-2.5%, 5.2%] (n=480) | 1.4% [-2.6%, 5.0%] (n=480) |
| T3 chapter law narrow / law, excess | -10.2% [-22.7%, 0.3%] (n=21) | -10.2% [-21.4%, 0.6%] (n=21) |
| T3 chapter law narrow / law, beyond placebo | -9.1% [-16.8%, -0.4%] (n=69) | -9.1% [-16.9%, -0.1%] (n=69) |
| T3 chapter law narrow / rest, excess | -1.3% [-4.7%, 2.2%] (n=285) | -1.2% [-4.9%, 2.1%] (n=284) |
| T3 chapter law narrow / rest, beyond placebo | 1.9% [-0.8%, 4.5%] (n=889) | 1.9% [-1.0%, 4.5%] (n=888) |
| T4 phrases found | 119/313 | 106/313 |
| T4 verdicts found | 93/197 | 85/197 |
| T4(a) hit | 100.0% [100.0%, 100.0%] (n=119) | 96.2% [90.2%, 100.0%] (n=105) |
| T4(a) placebo | 100.0% [100.0%, 100.0%] (n=119) | 99.0% [96.7%, 100.0%] (n=105) |
| T4(a) above placebo | 0.0% [0.0%, 0.0%] (n=119) | -2.9% [-8.2%, 0.0%] (n=105) |
| T4(b) hit | 18.1% [5.4%, 32.6%] (n=116) | 21.3% [5.2%, 38.3%] (n=94) |
| T4(b) placebo | 9.6% [4.3%, 15.8%] (n=116) | 12.3% [6.6%, 17.3%] (n=94) |
| T4(b) above placebo | 8.5% [-0.9%, 18.3%] (n=116) | 8.9% [-3.9%, 22.2%] (n=94) |
| T4(c) hit | 41.2% [26.2%, 55.8%] (n=119) | 36.8% [21.1%, 52.5%] (n=106) |
| T4(c) placebo | 18.7% [14.0%, 23.4%] (n=119) | 14.0% [9.0%, 19.3%] (n=106) |
| T4(c) above placebo | 22.4% [8.9%, 36.7%] (n=119) | 22.8% [6.9%, 38.4%] (n=106) |
| T4(d) hit | 75.0% | 75.0% |
| T4 pass bar | unclear | unclear |
| T5(b) all | 87.5% (n=152) | 87.9% (n=132) |
| T5(b) daraqutni ilal/daraqutni vs daraqutni tatabbu/daraqutni | 75.0% (n=4) | 66.7% (n=3) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu hatim | 87.3% (n=71) | 90.0% (n=60) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu zura | 93.8% (n=48) | 92.9% (n=42) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/ibn abi hatim | 80.0% (n=5) | 75.0% (n=4) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/abu zura | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/ali ibn al madini | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/bukhari | 85.7% (n=7) | 85.7% (n=7) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/tirmidhi | 80.0% (n=5) | 80.0% (n=5) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/abu zura | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/ali ibn al madini | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/bukhari | 85.7% (n=7) | 85.7% (n=7) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/tirmidhi | 100.0% (n=1) | – |
| T5(c) n | 5 | 5 |
| T5(c) excess | 10.8% [-0.9%, 25.8%] (n=3) | 10.8% [-0.9%, 25.8%] (n=3) |
| T5(c) beyond placebo | 37.2% [-6.3%, 66.8%] (n=5) | 37.2% [-6.3%, 66.8%] (n=5) |
| T5(c) agree majority | 100.0% [100.0%, 100.0%] (n=2) | 100.0% [100.0%, 100.0%] (n=2) |

<details><summary>Claude labels</summary>


| Claude labels | Registered | Saying |
|---|---:|---:|
| T1 base, no common link | 313 | 218 |
| T1 base, exact | 6.9% [5.9%, 7.9%] (n=2952) | 6.3% [5.3%, 7.4%] (n=3045) |
| T1 base, partial | 73.1% [71.2%, 75.0%] (n=2952) | 54.4% [51.8%, 56.8%] (n=3045) |
| T1 base, one off student | 3.3% [2.6%, 3.9%] (n=2952) | 4.8% [3.9%, 5.7%] (n=3045) |
| T1 base, one off teacher | 1.6% [1.2%, 2.1%] (n=2952) | 2.3% [1.8%, 2.9%] (n=3045) |
| T1 base, above | 1.5% [1.0%, 2.0%] (n=2952) | 2.5% [1.8%, 3.2%] (n=3045) |
| T1 base, below | 8.2% [7.2%, 9.4%] (n=2952) | 12.8% [11.4%, 14.0%] (n=3045) |
| T1 base, elsewhere | 5.4% [4.5%, 6.3%] (n=2952) | 17.0% [15.0%, 19.0%] (n=3045) |
| T1 base, exact or partial | 80.0% [78.3%, 81.7%] (n=2952) | 60.7% [58.2%, 63.2%] (n=3045) |
| T1 base, below among near | 78.8% [74.6%, 82.8%] (n=430) | 78.7% [75.1%, 81.9%] (n=680) |
| T1 base, daraqutni ilal exact / partial | 5.2% / 75.6% (n=1995) | 5.2% / 56.7% (n=2054) |
| T1 base, daraqutni tatabbu exact / partial | 14.5% / 73.9% (n=69) | 9.1% / 63.6% (n=66) |
| T1 base, ibn abi hatim exact / partial | 9.7% / 66.8% (n=763) | 7.9% / 48.0% (n=800) |
| T1 base, tirmidhi kabir exact / partial | 12.0% / 71.2% (n=125) | 12.8% / 52.0% (n=125) |
| T1 full, no common link | 258 | 184 |
| T1 full, exact | 7.0% [5.9%, 8.0%] (n=3007) | 6.7% [5.8%, 7.8%] (n=3079) |
| T1 full, partial | 72.6% [70.6%, 74.5%] (n=3007) | 53.7% [51.2%, 56.1%] (n=3079) |
| T1 full, one off student | 3.5% [2.8%, 4.2%] (n=3007) | 5.0% [4.3%, 5.9%] (n=3079) |
| T1 full, one off teacher | 1.8% [1.3%, 2.3%] (n=3007) | 2.6% [2.0%, 3.3%] (n=3079) |
| T1 full, above | 1.9% [1.4%, 2.5%] (n=3007) | 2.4% [1.8%, 3.1%] (n=3079) |
| T1 full, below | 8.2% [7.2%, 9.3%] (n=3007) | 13.2% [11.9%, 14.5%] (n=3079) |
| T1 full, elsewhere | 5.1% [4.3%, 6.0%] (n=3007) | 16.5% [14.4%, 18.4%] (n=3079) |
| T1 full, exact or partial | 79.5% [77.7%, 81.2%] (n=3007) | 60.4% [58.1%, 62.6%] (n=3079) |
| T1 full, below among near | 76.1% [71.5%, 80.4%] (n=461) | 78.6% [74.9%, 81.6%] (n=711) |
| T1 full, daraqutni ilal exact / partial | 5.3% / 75.1% (n=2028) | 5.6% / 56.0% (n=2079) |
| T1 full, daraqutni tatabbu exact / partial | 13.0% / 75.4% (n=69) | 9.1% / 63.6% (n=66) |
| T1 full, ibn abi hatim exact / partial | 9.6% / 66.4% (n=783) | 8.3% / 47.4% (n=808) |
| T1 full, tirmidhi kabir exact / partial | 14.2% / 69.3% (n=127) | 14.3% / 51.6% (n=126) |
| T2 more lines | 63.2% [60.5%, 66.0%] (n=2239) | 63.2% [60.5%, 66.0%] (n=2239) |
| T2 better grade | 81.5% [79.2%, 83.8%] (n=1728) | 81.5% [79.2%, 83.8%] (n=1728) |
| T2 special student | 73.8% [71.5%, 76.2%] (n=2447) | 73.8% [71.6%, 76.2%] (n=2441) |
| T2 unfamiliar route | 73.8% [68.7%, 78.7%] (n=473) | 71.0% [65.6%, 76.5%] (n=503) |
| T2 townsman | 66.5% [61.9%, 70.7%] (n=674) | 66.5% [61.9%, 70.7%] (n=674) |
| T2 special student difference | 9.8% [2.5%, 16.9%] (n=373) | 10.2% [2.8%, 17.0%] (n=372) |
| T2 cross-validation accuracy | 78.4% | 78.5% |
| T2 residual | 24.3% [22.3%, 26.3%] (n=3378) | 24.4% [22.3%, 26.3%] (n=3378) |
| T2 extra special student difference | 9.8% [2.5%, 16.9%] (n=373) | 10.2% [2.8%, 17.0%] (n=372) |
| T2 raw chains special student difference | 9.8% [2.5%, 16.9%] (n=373) | 10.2% [2.8%, 17.0%] (n=372) |
| T2 coefficient, lines | 0.7286 | 0.7571 |
| T2 coefficient, grade | 0.3656 | 0.3693 |
| T2 coefficient, special | 3.0146 | 3.2365 |
| T2 coefficient, trodden | -1.0135 | -1.0114 |
| T2 coefficient, city | -0.0294 | -0.0222 |
| T2 coefficient, raised | -0.6963 | -0.6672 |
| T2 coefficient, stopped companion | 1.1315 | 1.1324 |
| T2 coefficient, stopped successor | 1.4904 | 1.4946 |
| T2 coefficient, connected | 0.2023 | 0.1830 |
| T2 coefficient, disconnected | 1.2926 | 1.3366 |
| T2 coefficient, extra narrator | 0.2227 | 0.2238 |
| T3 n | 923 | 922 |
| T3 shift against | -6.0% [-9.2%, -2.3%] (n=294) | -6.0% [-9.4%, -2.5%] (n=293) |
| T3 placebo against | -4.0% [-6.3%, -1.1%] (n=923) | -4.0% [-6.4%, -1.2%] (n=922) |
| T3 excess | -2.1% [-5.3%, 1.8%] (n=294) | -2.1% [-5.3%, 1.5%] (n=293) |
| T3 beyond placebo | 1.1% [-1.6%, 3.9%] (n=923) | 1.1% [-1.5%, 3.8%] (n=922) |
| T3 agree majority | 84.0% [79.1%, 87.9%] (n=467) | 84.0% [79.2%, 88.1%] (n=467) |
| T3 firm minus leaning | 0.0% [-7.3%, 7.3%] (n=107) | 0.0% [-7.3%, 7.2%] (n=107) |
| T3 calibration / firm, excess | -1.7% [-5.5%, 2.4%] (n=247) | -1.7% [-5.1%, 2.2%] (n=246) |
| T3 calibration / firm, beyond placebo | 1.1% [-1.7%, 4.0%] (n=816) | 1.1% [-1.7%, 3.8%] (n=815) |
| T3 calibration / leaning, excess | -2.9% [-8.5%, 3.0%] (n=47) | -2.9% [-9.4%, 3.0%] (n=47) |
| T3 calibration / leaning, beyond placebo | 1.1% [-5.8%, 7.9%] (n=107) | 1.1% [-5.8%, 8.0%] (n=107) |
| T3 by defect / raf waqf, excess | -0.9% [-2.7%, 0.7%] (n=74) | -0.9% [-2.7%, 0.7%] (n=73) |
| T3 by defect / raf waqf, beyond placebo | -7.7% [-13.4%, -2.8%] (n=123) | -7.7% [-12.9%, -2.8%] (n=122) |
| T3 by defect / wasl irsal, excess | -6.2% [-13.1%, 0.3%] (n=86) | -6.2% [-13.2%, 0.5%] (n=86) |
| T3 by defect / wasl irsal, beyond placebo | -8.1% [-14.3%, -2.2%] (n=193) | -8.1% [-14.1%, -2.4%] (n=193) |
| T3 by defect / other teacher, excess | -3.0% [-7.7%, 2.9%] (n=143) | -3.0% [-7.8%, 2.2%] (n=143) |
| T3 by defect / other teacher, beyond placebo | 3.0% [-0.2%, 6.5%] (n=569) | 3.0% [-0.2%, 6.3%] (n=569) |
| T3 by defect / extra narrator, excess | 0.7% [-5.7%, 8.5%] (n=69) | 0.7% [-5.6%, 8.3%] (n=69) |
| T3 by defect / extra narrator, beyond placebo | 2.7% [-3.2%, 9.1%] (n=217) | 2.7% [-3.7%, 9.0%] (n=217) |
| T3 by defect / well trodden, excess | – | – |
| T3 by defect / well trodden, beyond placebo | 37.5% [37.5%, 37.5%] (n=1) | 37.5% [37.5%, 37.5%] (n=1) |
| T3 variants / firm only, excess | -1.7% [-5.5%, 2.4%] (n=247) | -1.7% [-5.1%, 2.2%] (n=246) |
| T3 variants / firm only, beyond placebo | 1.1% [-1.7%, 4.0%] (n=816) | 1.1% [-1.7%, 3.8%] (n=815) |
| T3 variants / work:daraqutni ilal, excess | 1.4% [-2.5%, 5.8%] (n=154) | 1.5% [-2.6%, 6.0%] (n=153) |
| T3 variants / work:daraqutni ilal, beyond placebo | 2.9% [-0.1%, 5.8%] (n=453) | 2.9% [-0.3%, 5.9%] (n=452) |
| T3 variants / work:daraqutni tatabbu, excess | -4.7% [-18.5%, 12.1%] (n=2) | -4.7% [-18.2%, 12.2%] (n=2) |
| T3 variants / work:daraqutni tatabbu, beyond placebo | -2.2% [-15.4%, 20.5%] (n=6) | -2.2% [-15.1%, 22.2%] (n=6) |
| T3 variants / work:ibn abi hatim, excess | -4.3% [-9.3%, 1.0%] (n=124) | -4.3% [-9.3%, 1.1%] (n=124) |
| T3 variants / work:ibn abi hatim, beyond placebo | 0.0% [-3.9%, 4.2%] (n=422) | 0.0% [-4.0%, 4.0%] (n=422) |
| T3 variants / work:tirmidhi kabir, excess | -0.6% [-7.9%, 11.0%] (n=14) | -0.6% [-7.1%, 10.5%] (n=14) |
| T3 variants / work:tirmidhi kabir, beyond placebo | 2.4% [-6.3%, 11.5%] (n=42) | 2.4% [-6.0%, 11.1%] (n=42) |
| T3 variants / critic:abu hatim, excess | -3.3% [-8.1%, 1.4%] (n=93) | -3.3% [-8.1%, 1.4%] (n=93) |
| T3 variants / critic:abu hatim, beyond placebo | -0.4% [-4.6%, 4.0%] (n=286) | -0.4% [-4.7%, 3.7%] (n=286) |
| T3 variants / critic:abu zura, excess | -7.2% [-16.9%, 3.5%] (n=28) | -7.2% [-16.7%, 2.5%] (n=28) |
| T3 variants / critic:abu zura, beyond placebo | 0.2% [-5.6%, 6.2%] (n=130) | 0.2% [-5.7%, 6.4%] (n=130) |
| T3 variants / critic:ahmad, excess | – | – |
| T3 variants / critic:ahmad, beyond placebo | 37.5% [25.0%, 50.0%] (n=2) | 37.5% [25.0%, 50.0%] (n=2) |
| T3 variants / critic:ali ibn al madini, excess | -14.3% [-14.3%, -14.3%] (n=1) | -14.3% [-14.3%, -14.3%] (n=1) |
| T3 variants / critic:ali ibn al madini, beyond placebo | -11.1% [-11.1%, -11.1%] (n=1) | -11.1% [-11.1%, -11.1%] (n=1) |
| T3 variants / critic:bukhari, excess | 3.0% [-12.0%, 18.4%] (n=9) | 3.0% [-11.3%, 19.9%] (n=9) |
| T3 variants / critic:bukhari, beyond placebo | 3.2% [-10.1%, 14.2%] (n=31) | 3.2% [-9.5%, 12.9%] (n=31) |
| T3 variants / critic:daraqutni, excess | 1.3% [-2.5%, 5.6%] (n=156) | 1.4% [-2.6%, 5.8%] (n=155) |
| T3 variants / critic:daraqutni, beyond placebo | 2.7% [-0.2%, 5.6%] (n=457) | 2.7% [-0.4%, 5.7%] (n=456) |
| T3 variants / critic:ibn abi hatim, excess | 49.6% [-0.2%, 75.3%] (n=3) | 49.6% [-0.9%, 75.5%] (n=3) |
| T3 variants / critic:ibn abi hatim, beyond placebo | 12.4% [3.3%, 49.4%] (n=7) | 12.4% [3.4%, 47.4%] (n=7) |
| T3 variants / critic:tirmidhi, excess | -1.2% [-6.5%, 12.4%] (n=4) | -1.2% [-6.7%, 11.2%] (n=4) |
| T3 variants / critic:tirmidhi, beyond placebo | -0.3% [-9.9%, 26.4%] (n=9) | -0.3% [-10.8%, 21.5%] (n=9) |
| T3 variants / without five, excess | -2.2% [-5.5%, 1.7%] (n=293) | -2.1% [-5.3%, 1.4%] (n=292) |
| T3 variants / without five, beyond placebo | 1.0% [-1.7%, 3.8%] (n=920) | 1.0% [-1.6%, 3.7%] (n=919) |
| T3 variants / extra, excess | -2.6% [-5.6%, 0.8%] (n=337) | -2.7% [-5.6%, 0.6%] (n=337) |
| T3 variants / extra, beyond placebo | 0.2% [-2.2%, 2.8%] (n=1039) | 0.2% [-2.3%, 2.8%] (n=1037) |
| T3 variants / exclusions off, excess | -4.3% [-7.3%, -1.4%] (n=380) | -4.3% [-7.2%, -1.5%] (n=379) |
| T3 variants / exclusions off, beyond placebo | -4.0% [-6.3%, -1.7%] (n=1280) | -4.0% [-6.4%, -1.7%] (n=1279) |
| T3 variants / raw chains, excess | -0.8% [-3.7%, 2.2%] (n=395) | -0.8% [-3.8%, 2.2%] (n=394) |
| T3 variants / raw chains, beyond placebo | -0.1% [-2.3%, 2.0%] (n=1169) | -0.1% [-2.3%, 2.0%] (n=1168) |
| T3 chapter law / law, excess | -1.2% [-5.8%, 4.3%] (n=149) | -1.2% [-5.9%, 4.0%] (n=148) |
| T3 chapter law / law, beyond placebo | 1.0% [-2.8%, 4.7%] (n=453) | 1.0% [-2.4%, 4.6%] (n=452) |
| T3 chapter law / rest, excess | -3.1% [-7.9%, 1.2%] (n=145) | -3.1% [-7.7%, 1.4%] (n=145) |
| T3 chapter law / rest, beyond placebo | 1.2% [-3.0%, 5.1%] (n=470) | 1.2% [-2.8%, 5.2%] (n=470) |
| T3 chapter law narrow / law, excess | -8.3% [-21.5%, 5.3%] (n=19) | -8.3% [-22.1%, 4.0%] (n=19) |
| T3 chapter law narrow / law, beyond placebo | -10.6% [-19.9%, -0.8%] (n=63) | -10.6% [-20.1%, -1.6%] (n=63) |
| T3 chapter law narrow / rest, excess | -1.4% [-4.7%, 2.3%] (n=275) | -1.4% [-4.5%, 2.1%] (n=274) |
| T3 chapter law narrow / rest, beyond placebo | 2.2% [-0.6%, 5.1%] (n=860) | 2.2% [-0.5%, 4.9%] (n=859) |
| T4 phrases found | 62/136 | 54/136 |
| T4 verdicts found | 62/135 | 54/135 |
| T4(a) hit | 100.0% [100.0%, 100.0%] (n=62) | 96.2% [89.8%, 100.0%] (n=53) |
| T4(a) placebo | 100.0% [100.0%, 100.0%] (n=62) | 98.9% [96.2%, 100.0%] (n=53) |
| T4(a) above placebo | 0.0% [0.0%, 0.0%] (n=62) | -2.6% [-7.5%, 0.0%] (n=53) |
| T4(b) hit | 3.3% [0.0%, 8.8%] (n=60) | 4.3% [0.0%, 11.4%] (n=47) |
| T4(b) placebo | 4.0% [1.9%, 6.7%] (n=60) | 4.7% [2.2%, 8.1%] (n=47) |
| T4(b) above placebo | -0.7% [-4.5%, 4.3%] (n=60) | -0.4% [-5.3%, 5.8%] (n=47) |
| T4(c) hit | 32.3% [18.8%, 46.6%] (n=62) | 29.6% [14.8%, 44.8%] (n=54) |
| T4(c) placebo | 18.9% [12.5%, 24.7%] (n=62) | 13.9% [7.9%, 20.3%] (n=54) |
| T4(c) above placebo | 13.4% [1.4%, 25.8%] (n=62) | 15.7% [0.8%, 30.9%] (n=54) |
| T4(d) hit | – | – |
| T4 pass bar | not met | not met |
| T5(b) all | 79.5% (n=176) | 81.9% (n=144) |
| T5(b) daraqutni ilal/daraqutni vs daraqutni tatabbu/daraqutni | 75.0% (n=4) | 66.7% (n=3) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu hatim | 77.4% (n=84) | 81.4% (n=70) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu zura | 89.8% (n=49) | 94.4% (n=36) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/ibn abi hatim | 100.0% (n=5) | 100.0% (n=4) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/abu zura | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/ali ibn al madini | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/bukhari | 66.7% (n=9) | 66.7% (n=9) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/tirmidhi | 66.7% (n=6) | 60.0% (n=5) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/abu zura | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/ali ibn al madini | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/bukhari | 87.5% (n=8) | 87.5% (n=8) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/tirmidhi | 50.0% (n=4) | 50.0% (n=2) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/bukhari | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) ibn abi hatim/abu zura vs tirmidhi kabir/tirmidhi | 50.0% (n=2) | 50.0% (n=2) |
| T5(c) n | 6 | 6 |
| T5(c) excess | -4.7% [-17.8%, 13.0%] (n=2) | -4.7% [-17.8%, 13.0%] (n=2) |
| T5(c) beyond placebo | -2.2% [-15.1%, 19.8%] (n=6) | -2.2% [-15.1%, 19.8%] (n=6) |
| T5(c) agree majority | 66.7% [33.3%, 100.0%] (n=4) | 66.7% [33.3%, 100.0%] (n=4) |

</details>

<details><summary>Codex labels</summary>


| Codex labels | Registered | Saying |
|---|---:|---:|
| T1 base, no common link | 325 | 207 |
| T1 base, exact | 7.5% [6.5%, 8.6%] (n=2786) | 6.9% [5.8%, 8.0%] (n=2902) |
| T1 base, partial | 71.9% [69.8%, 74.0%] (n=2786) | 53.4% [51.1%, 55.9%] (n=2902) |
| T1 base, one off student | 3.2% [2.5%, 3.9%] (n=2786) | 4.8% [4.0%, 5.7%] (n=2902) |
| T1 base, one off teacher | 1.8% [1.3%, 2.4%] (n=2786) | 2.9% [2.2%, 3.5%] (n=2902) |
| T1 base, above | 1.7% [1.2%, 2.2%] (n=2786) | 2.5% [1.8%, 3.2%] (n=2902) |
| T1 base, below | 7.8% [6.7%, 8.9%] (n=2786) | 12.2% [10.9%, 13.6%] (n=2902) |
| T1 base, elsewhere | 6.2% [5.3%, 7.2%] (n=2786) | 17.3% [15.5%, 19.4%] (n=2902) |
| T1 base, exact or partial | 79.4% [77.6%, 81.2%] (n=2786) | 60.3% [58.0%, 62.6%] (n=2902) |
| T1 base, below among near | 75.8% [70.9%, 80.4%] (n=401) | 76.1% [72.6%, 79.9%] (n=649) |
| T1 base, daraqutni ilal exact / partial | 5.7% / 74.8% (n=1790) | 5.7% / 56.0% (n=1863) |
| T1 base, daraqutni tatabbu exact / partial | 12.9% / 72.9% (n=70) | 10.4% / 61.2% (n=67) |
| T1 base, ibn abi hatim exact / partial | 10.2% / 66.2% (n=797) | 7.9% / 48.2% (n=838) |
| T1 base, tirmidhi kabir exact / partial | 13.2% / 66.7% (n=129) | 14.9% / 46.3% (n=134) |
| T1 full, no common link | 270 | 167 |
| T1 full, exact | 7.8% [6.8%, 9.0%] (n=2841) | 7.3% [6.2%, 8.4%] (n=2942) |
| T1 full, partial | 71.4% [69.4%, 73.3%] (n=2841) | 52.6% [50.3%, 54.8%] (n=2942) |
| T1 full, one off student | 3.3% [2.6%, 4.0%] (n=2841) | 5.0% [4.2%, 5.9%] (n=2942) |
| T1 full, one off teacher | 2.1% [1.5%, 2.6%] (n=2841) | 3.1% [2.5%, 3.9%] (n=2942) |
| T1 full, above | 1.9% [1.3%, 2.4%] (n=2841) | 2.5% [1.9%, 3.3%] (n=2942) |
| T1 full, below | 7.7% [6.6%, 8.8%] (n=2841) | 12.5% [11.1%, 14.0%] (n=2942) |
| T1 full, elsewhere | 5.9% [5.0%, 6.7%] (n=2841) | 16.9% [15.0%, 18.9%] (n=2942) |
| T1 full, exact or partial | 79.2% [77.5%, 80.9%] (n=2841) | 60.0% [57.6%, 62.1%] (n=2942) |
| T1 full, below among near | 73.6% [69.3%, 78.1%] (n=424) | 75.7% [71.6%, 79.0%] (n=682) |
| T1 full, daraqutni ilal exact / partial | 5.9% / 74.3% (n=1821) | 6.1% / 55.2% (n=1888) |
| T1 full, daraqutni tatabbu exact / partial | 11.4% / 74.3% (n=70) | 10.4% / 61.2% (n=67) |
| T1 full, ibn abi hatim exact / partial | 10.9% / 65.4% (n=820) | 8.7% / 47.4% (n=851) |
| T1 full, tirmidhi kabir exact / partial | 12.3% / 67.7% (n=130) | 14.7% / 45.6% (n=136) |
| T2 more lines | 60.4% [57.6%, 63.4%] (n=2169) | 60.4% [57.6%, 63.4%] (n=2169) |
| T2 better grade | 81.9% [79.5%, 83.9%] (n=1596) | 81.9% [79.5%, 83.9%] (n=1596) |
| T2 special student | 74.3% [72.1%, 76.4%] (n=2285) | 74.4% [72.3%, 76.4%] (n=2274) |
| T2 unfamiliar route | 70.5% [65.3%, 75.8%] (n=434) | 68.3% [62.2%, 75.1%] (n=454) |
| T2 townsman | 68.2% [63.7%, 72.7%] (n=619) | 68.2% [63.7%, 72.7%] (n=619) |
| T2 special student difference | 8.8% [1.5%, 15.9%] (n=430) | 9.3% [1.9%, 16.5%] (n=427) |
| T2 cross-validation accuracy | 77.9% | 77.9% |
| T2 residual | 27.5% [25.7%, 29.3%] (n=3399) | 27.8% [26.0%, 29.6%] (n=3399) |
| T2 extra special student difference | 8.8% [1.5%, 15.9%] (n=430) | 9.3% [1.9%, 16.5%] (n=427) |
| T2 raw chains special student difference | 8.8% [1.5%, 15.9%] (n=430) | 9.3% [1.9%, 16.5%] (n=427) |
| T2 coefficient, lines | 0.6660 | 0.6973 |
| T2 coefficient, grade | 0.3491 | 0.3529 |
| T2 coefficient, special | 3.5377 | 3.7434 |
| T2 coefficient, trodden | -0.8599 | -0.9271 |
| T2 coefficient, city | 0.0247 | 0.0282 |
| T2 coefficient, raised | -0.3868 | -0.3679 |
| T2 coefficient, stopped companion | 1.5865 | 1.5793 |
| T2 coefficient, stopped successor | 2.9059 | 2.9615 |
| T2 coefficient, connected | -0.0104 | -0.0304 |
| T2 coefficient, disconnected | 1.2128 | 1.2334 |
| T2 coefficient, extra narrator | 0.8088 | 0.8100 |
| T3 n | 907 | 906 |
| T3 shift against | -5.2% [-8.6%, -1.5%] (n=298) | -5.2% [-8.8%, -1.7%] (n=297) |
| T3 placebo against | -3.6% [-5.9%, -1.0%] (n=907) | -3.6% [-5.9%, -1.0%] (n=906) |
| T3 excess | -1.7% [-4.8%, 1.5%] (n=298) | -1.7% [-4.8%, 1.5%] (n=297) |
| T3 beyond placebo | 1.4% [-1.1%, 4.1%] (n=907) | 1.4% [-1.3%, 3.9%] (n=906) |
| T3 agree majority | 84.3% [79.5%, 88.4%] (n=436) | 84.3% [79.3%, 88.1%] (n=436) |
| T3 firm minus leaning | 6.3% [-0.8%, 14.0%] (n=106) | 6.3% [-1.1%, 13.6%] (n=106) |
| T3 calibration / firm, excess | -0.6% [-4.1%, 2.8%] (n=255) | -0.6% [-4.1%, 2.7%] (n=254) |
| T3 calibration / firm, beyond placebo | 2.0% [-0.7%, 4.9%] (n=801) | 2.0% [-0.7%, 4.6%] (n=800) |
| T3 calibration / leaning, excess | -9.5% [-16.4%, -3.3%] (n=43) | -9.5% [-16.5%, -2.5%] (n=43) |
| T3 calibration / leaning, beyond placebo | -4.3% [-11.7%, 2.7%] (n=106) | -4.3% [-11.4%, 3.1%] (n=106) |
| T3 by defect / raf waqf, excess | -0.7% [-2.7%, 1.0%] (n=68) | -0.7% [-2.7%, 1.1%] (n=67) |
| T3 by defect / raf waqf, beyond placebo | -9.6% [-16.0%, -4.2%] (n=110) | -9.5% [-15.3%, -4.3%] (n=109) |
| T3 by defect / wasl irsal, excess | -8.5% [-14.3%, -1.7%] (n=86) | -8.5% [-14.8%, -2.3%] (n=86) |
| T3 by defect / wasl irsal, beyond placebo | -8.6% [-14.4%, -2.3%] (n=203) | -8.6% [-14.4%, -2.5%] (n=203) |
| T3 by defect / other teacher, excess | -2.3% [-6.7%, 2.9%] (n=138) | -2.3% [-6.8%, 3.1%] (n=138) |
| T3 by defect / other teacher, beyond placebo | 4.2% [1.2%, 7.5%] (n=529) | 4.2% [1.2%, 7.6%] (n=529) |
| T3 by defect / extra narrator, excess | -0.1% [-6.5%, 6.0%] (n=102) | -0.1% [-5.5%, 5.4%] (n=102) |
| T3 by defect / extra narrator, beyond placebo | 1.7% [-3.5%, 6.7%] (n=319) | 1.7% [-3.2%, 6.6%] (n=319) |
| T3 by defect / well trodden, excess | – | – |
| T3 by defect / well trodden, beyond placebo | 37.5% [37.5%, 37.5%] (n=1) | 37.5% [37.5%, 37.5%] (n=1) |
| T3 variants / firm only, excess | -0.6% [-4.1%, 2.8%] (n=255) | -0.6% [-4.1%, 2.7%] (n=254) |
| T3 variants / firm only, beyond placebo | 2.0% [-0.7%, 4.9%] (n=801) | 2.0% [-0.7%, 4.6%] (n=800) |
| T3 variants / work:daraqutni ilal, excess | -0.7% [-4.0%, 2.7%] (n=159) | -0.7% [-3.9%, 2.9%] (n=158) |
| T3 variants / work:daraqutni ilal, beyond placebo | 2.4% [-0.3%, 5.2%] (n=443) | 2.4% [-0.2%, 5.0%] (n=442) |
| T3 variants / work:daraqutni tatabbu, excess | 12.2% [0.0%, 28.3%] (n=3) | 12.2% [0.0%, 31.9%] (n=3) |
| T3 variants / work:daraqutni tatabbu, beyond placebo | 38.6% [-7.6%, 68.2%] (n=5) | 38.6% [-7.3%, 67.8%] (n=5) |
| T3 variants / work:ibn abi hatim, excess | -3.2% [-8.0%, 1.9%] (n=125) | -3.2% [-8.0%, 1.8%] (n=125) |
| T3 variants / work:ibn abi hatim, beyond placebo | 0.4% [-3.2%, 4.3%] (n=419) | 0.4% [-3.4%, 4.1%] (n=419) |
| T3 variants / work:tirmidhi kabir, excess | 1.5% [-4.5%, 11.4%] (n=11) | 1.5% [-4.2%, 11.9%] (n=11) |
| T3 variants / work:tirmidhi kabir, beyond placebo | 3.5% [-4.4%, 11.3%] (n=40) | 3.5% [-4.4%, 12.0%] (n=40) |
| T3 variants / critic:abu hatim, excess | -3.3% [-7.5%, 1.3%] (n=92) | -3.3% [-7.5%, 1.3%] (n=92) |
| T3 variants / critic:abu hatim, beyond placebo | 0.3% [-3.9%, 4.4%] (n=289) | 0.3% [-3.8%, 4.6%] (n=289) |
| T3 variants / critic:abu zura, excess | -1.8% [-11.2%, 9.6%] (n=31) | -1.8% [-12.7%, 8.9%] (n=31) |
| T3 variants / critic:abu zura, beyond placebo | 0.0% [-5.9%, 6.0%] (n=122) | 0.0% [-6.1%, 5.5%] (n=122) |
| T3 variants / critic:ahmad, excess | – | – |
| T3 variants / critic:ahmad, beyond placebo | 37.5% [25.0%, 50.0%] (n=2) | 37.5% [25.0%, 50.0%] (n=2) |
| T3 variants / critic:ali ibn al madini, excess | -3.1% [-14.3%, 0.5%] (n=2) | -3.1% [-14.3%, 0.5%] (n=2) |
| T3 variants / critic:ali ibn al madini, beyond placebo | 24.8% [-11.1%, 75.0%] (n=2) | 24.8% [-11.1%, 75.0%] (n=2) |
| T3 variants / critic:bukhari, excess | 1.6% [-7.1%, 15.5%] (n=8) | 1.6% [-7.2%, 15.8%] (n=8) |
| T3 variants / critic:bukhari, beyond placebo | 3.0% [-8.2%, 12.7%] (n=31) | 3.0% [-8.6%, 13.3%] (n=31) |
| T3 variants / critic:daraqutni, excess | -0.7% [-4.0%, 2.6%] (n=161) | -0.7% [-3.9%, 2.9%] (n=160) |
| T3 variants / critic:daraqutni, beyond placebo | 2.3% [-0.4%, 5.0%] (n=445) | 2.3% [-0.3%, 4.9%] (n=444) |
| T3 variants / critic:ibn abi hatim, excess | 69.4% [49.3%, 79.6%] (n=2) | 69.4% [50.5%, 79.3%] (n=2) |
| T3 variants / critic:ibn abi hatim, beyond placebo | 10.2% [4.0%, 30.6%] (n=9) | 10.2% [4.1%, 30.9%] (n=9) |
| T3 variants / critic:tirmidhi, excess | 7.5% [0.5%, 16.8%] (n=2) | 7.5% [0.0%, 16.6%] (n=2) |
| T3 variants / critic:tirmidhi, beyond placebo | 6.9% [-2.6%, 24.6%] (n=7) | 6.9% [-3.9%, 25.4%] (n=7) |
| T3 variants / without five, excess | -1.8% [-4.9%, 1.5%] (n=297) | -1.8% [-4.9%, 1.3%] (n=296) |
| T3 variants / without five, beyond placebo | 1.4% [-1.1%, 4.1%] (n=905) | 1.4% [-1.3%, 3.8%] (n=904) |
| T3 variants / extra, excess | -2.4% [-5.3%, 0.6%] (n=346) | -2.4% [-5.5%, 0.8%] (n=345) |
| T3 variants / extra, beyond placebo | -0.2% [-2.7%, 2.3%] (n=1027) | -0.2% [-3.0%, 2.5%] (n=1025) |
| T3 variants / exclusions off, excess | -3.9% [-6.8%, -0.9%] (n=387) | -3.9% [-6.7%, -0.7%] (n=386) |
| T3 variants / exclusions off, beyond placebo | -4.2% [-6.5%, -1.9%] (n=1245) | -4.2% [-6.7%, -1.9%] (n=1244) |
| T3 variants / raw chains, excess | -0.2% [-2.9%, 3.1%] (n=397) | -0.2% [-3.0%, 3.1%] (n=396) |
| T3 variants / raw chains, beyond placebo | 0.2% [-1.8%, 2.3%] (n=1139) | 0.2% [-1.9%, 2.4%] (n=1138) |
| T3 chapter law / law, excess | -1.1% [-5.4%, 3.9%] (n=165) | -1.1% [-5.4%, 3.4%] (n=164) |
| T3 chapter law / law, beyond placebo | 1.2% [-2.4%, 5.2%] (n=445) | 1.2% [-2.6%, 4.7%] (n=444) |
| T3 chapter law / rest, excess | -2.7% [-7.2%, 1.4%] (n=133) | -2.7% [-6.5%, 1.3%] (n=133) |
| T3 chapter law / rest, beyond placebo | 1.6% [-1.8%, 5.1%] (n=462) | 1.6% [-2.0%, 4.9%] (n=462) |
| T3 chapter law narrow / law, excess | -14.1% [-30.5%, -0.3%] (n=13) | -14.1% [-30.0%, 0.2%] (n=13) |
| T3 chapter law narrow / law, beyond placebo | -9.8% [-18.1%, 0.4%] (n=58) | -9.8% [-18.6%, 0.2%] (n=58) |
| T3 chapter law narrow / rest, excess | -0.8% [-3.9%, 2.3%] (n=285) | -0.8% [-3.7%, 2.3%] (n=284) |
| T3 chapter law narrow / rest, beyond placebo | 2.4% [-0.2%, 5.1%] (n=849) | 2.4% [-0.2%, 5.0%] (n=848) |
| T4 phrases found | 130/310 | 114/310 |
| T4 verdicts found | 102/198 | 92/198 |
| T4(a) hit | 100.0% [100.0%, 100.0%] (n=129) | 96.5% [91.7%, 100.0%] (n=113) |
| T4(a) placebo | 100.0% [100.0%, 100.0%] (n=129) | 100.0% [100.0%, 100.0%] (n=113) |
| T4(a) above placebo | 0.0% [0.0%, 0.0%] (n=129) | -3.5% [-8.3%, 0.0%] (n=113) |
| T4(b) hit | 17.5% [5.4%, 32.0%] (n=126) | 21.0% [5.4%, 37.8%] (n=100) |
| T4(b) placebo | 9.8% [5.0%, 15.1%] (n=126) | 10.6% [5.0%, 16.4%] (n=100) |
| T4(b) above placebo | 7.6% [-1.8%, 17.9%] (n=126) | 10.4% [-2.5%, 22.1%] (n=100) |
| T4(c) hit | 44.2% [30.8%, 57.0%] (n=129) | 40.7% [24.7%, 57.1%] (n=113) |
| T4(c) placebo | 18.8% [13.9%, 23.5%] (n=129) | 14.2% [9.9%, 19.4%] (n=113) |
| T4(c) above placebo | 25.3% [12.9%, 38.4%] (n=129) | 26.5% [9.7%, 42.5%] (n=113) |
| T4(d) hit | 75.0% | 75.0% |
| T4 pass bar | unclear | unclear |
| T5(b) all | 84.4% (n=128) | 87.4% (n=103) |
| T5(b) daraqutni ilal/daraqutni vs daraqutni tatabbu/daraqutni | 75.0% (n=4) | 66.7% (n=3) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu hatim | 86.4% (n=59) | 93.3% (n=45) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/abu zura | 87.2% (n=39) | 90.3% (n=31) |
| T5(b) daraqutni ilal/daraqutni vs ibn abi hatim/ibn abi hatim | 75.0% (n=4) | 66.7% (n=3) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/abu zura | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/ali ibn al madini | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/bukhari | 85.7% (n=7) | 85.7% (n=7) |
| T5(b) daraqutni ilal/daraqutni vs tirmidhi kabir/tirmidhi | 66.7% (n=3) | 66.7% (n=3) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/abu zura | 100.0% (n=1) | 100.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/ali ibn al madini | 0.0% (n=1) | 0.0% (n=1) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/bukhari | 85.7% (n=7) | 85.7% (n=7) |
| T5(b) ibn abi hatim/abu hatim vs tirmidhi kabir/tirmidhi | 100.0% (n=1) | – |
| T5(c) n | 5 | 5 |
| T5(c) excess | 12.2% [0.0%, 26.9%] (n=3) | 12.2% [0.0%, 26.9%] (n=3) |
| T5(c) beyond placebo | 38.6% [-7.3%, 68.8%] (n=5) | 38.6% [-7.3%, 68.8%] (n=5) |
| T5(c) agree majority | 100.0% [100.0%, 100.0%] (n=2) | 100.0% [100.0%, 100.0%] (n=2) |

</details>

### T7 replication

The same phrase and minimum-text rules select C units before resolving names. Each κ is computed separately. Named-link matches span the selected units as in the registered test.

| Little (2022) | Registered | Saying |
|---|---|---|
| Chains | 571 | 446 |
| hub | 0/1 | 0/1 |
| cl | 4/6 | 4/6 |
| pcl | 5/6 | 4/6 |
| not_cl | 7/8 | 7/8 |
| Hub is partial | True | True |
| Wording entries | 15 | 13 |
| At named lines | 16.7% | 20.0% |
| Common-link deaths (AH) | [57] | [57, 63, 81, 150, 174] |
| Independent branches | 333 = 5, 535 = 4, 4563 = 1, 10312 = 1, 2431 = 1, 2408 = 5 | c333-363000 = 1, c2431-569200 = 1, c10312-8045100 = 1, c4563-6137100 = 1, c535-2006000 = 4, c2408-363100 = 3 |
| First written (AH) | 333 = 197, 535 = 154, 4563 = 238, 10312 = 287, 2431 = 154, 2408 = 230 | c333-363000 = 197, c2431-569200 = 154, c10312-8045100 = 287, c4563-6137100 = 238, c535-2006000 = 154, c2408-363100 = 230 |

The hub still fails the common-link test. The partial-link comparison and dates depend on which chains carry the wording. T5(b) still shows majority agreement across works.

Rebuild with `make saying-ilal` after the existing network, text, wording and ʿilal inputs are present.
