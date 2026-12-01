# Predictions: what each account expects the network to show

Written and committed before any test below was run on the corpus, and not edited afterwards. The results commit comes
later in git history. If a definition has to change once the data is seen, the new one is added as a variant in
`reports/network.md`, both are reported, and DECISIONS says why. Margins and scoring rules are in §3, so the scoring
is mechanical.

**What was already known when this was written.**
- The brief's own numbers: 72% of the common links of reports in al-Bukhārī and Muslim died before 100 AH, against 58%
  across all books. They come from the existing census (`reports/common_links.md`: 51.0% of common-link pairs are
  companions, median death year 88 AH). So *where* common links sit (test 4.1) is **reported and not scored**.
- PR 7's tafarrud counts (`reports/verdicts.md`): 824 of al-Ṭabarānī's claims are broken only by later books.
- `records.parquet` as it stands: κ at four thresholds over all books. No time, and no split between oral and book.
- The book catalogue (§2.1): 7,389 chains in 23 books are first written by 200 AH. The oral/book split: 153,037 of
  577,020 chains hand on an earlier corpus book, counted to check the rule. No common link, κ, class, dive or rating has
  been computed on dated or oral-only chains.

## 1. The three accounts and their sources

**S, routes added later.** Schacht dated the first considerable body of Prophetic legal traditions to about the middle
of the 2nd century (*Origins*, 4, as Cook quotes him, *Arabica* 44 (1997), §17). He held that isnāds grow backwards and
spread (*Origins*, 166, as Anthony quotes him in Motzki et al., *Analysing Muslim Traditions*, 2010). Juynboll reads the
common link as the originator and the strands that "dive" around him as later inventions (*Der Islam* 70 (1993),
207–244, read here only through Motzki, "Whither Ḥadīth Studies?", in *Analysing Muslim Traditions*, 47–124). Cook: an
inference from a common link is "in my view spurious", because it ignores the spread of isnāds (*Arabica* 1997, §48).

**R, real transmission, progressively recorded.** Motzki reads common links as "the first great collectors and
professional teachers of knowledge" ("Whither", 51). A strand that dives below the common link may be one that later
compilers went looking for and found surviving outside the great collections (52). **On this reading a late dive date
is expected too, so a late date cannot separate R from S (§4, P10).** Schoeler: the hadith collections of the 9th
century are still "literature of the school, for the school", published through lectures rather than as books proper
(*The Genesis of Literature in Islam*, 2009, 78–81). Görke and Schoeler establish that a tradition was circulating in
about the 1st century where its texts corroborate its chains (*Der Islam* 82 (2005), 211–212). That test belongs to
bucket 3.

**C, the classical critics: invention happened, and the filter caught it.** In their own words (Shamela; pages and full
text in `lists/source/network_quotes.jsonl`):

- al-Bayhaqī (d. 458), *Manāqib al-Shāfiʿī* 2/321 ([22797/912](https://shamela.ws/book/22797/912)), saying that what was
  sound, or between sound and unsound, had already been gathered in the critics' collections:
  «فمن جاء اليوم بحديث لا يوجد عند جميعهم، لم يقبل منه، ومن جاء بحديث هو معروف عندهم، فالذي يرويه اليوم لا ينفرد بروايته، والحجة قائمة بحديثه برواية غيره»,
  and that the purpose of hearing it now is «أن يصير الحديث مُسَلْسَلاً بحدّثنا أو بأخبرنا».
- Ibn al-Ṣalāḥ (d. 643), *Muqaddima*, p. 120 ([22870/117](https://shamela.ws/book/22870/117)): in these later times the
  conditions on narrators are no longer observed, «مِنْ كَوْنِ الْمَقْصُودِ آلَ آخِرًا إِلَى الْمُحَافَظَةِ عَلَى خِصِّيصَةِ هَذِهِ الْأُمَّةِ فِي الْأَسَانِيدِ»;
  he then quotes al-Bayhaqī (p. 121).
- Aḥmad b. Ḥanbal (d. 241), in al-Bayhaqī's *Madkhal* 1/334 ([39268/424](https://shamela.ws/book/39268/424)):
  «لا تكتبوا هذه الأحاديث الغرائب، فإنها مناكير، وعامتها عن الضعفاء».
- Ibn Rajab (d. 795), *Sharḥ ʿIlal al-Tirmidhī* 2/624 ([9552/566](https://shamela.ws/book/9552/566)), names the books:
  «وبمثل مسند البزار، ومعاجم الطبراني، وأفراد الدارقطني، وهي مجمع الغرائب والمناكير». So C predicts **which books**
  carry the weak late routes (P10).
- al-Dhahabī (d. 748), *Mīzān* 1/4 ([1692/4](https://shamela.ws/book/1692/4)):
  «فالحد الفاصل بين المتقدم والمتأخر هو رأس سنة ثلثمائة».

Hallaq (*Studia Islamica* 89 (1999), 75–90, read here only in Hüseyin Hansu's Turkish translation) asks whether the
tradition's own grading was sound. C's predictions put that question to the network.

S and C both expect late routes. They differ on **who carries them** and on **whether the trusted core moves**, so the
`thiqa_up` results decide between them. Where S and C predict the same thing, the test cannot separate them, and the
report says so.

## 2. Definitions fixed here

**2.1 Dates.** `first_written` is the death year of the compiler of the book that records the chain
(`config/books.yaml`, else `books.author_death_year`, else his `rawis` record). For an addition (pos 0 is neither the
compiler nor the transmitter, and died more than 5 years after the book's year) it is that man's death year. It is
the latest moment the route can have come into being, **never a date of origin**. Undated chains are left out.
Cutoffs: 200, 261, 303, 360, 405, 458 AH and all dated books. `dating: source` (the source's uncorrected years) and
`recension` are variants.

**2.2 Oral and book.** A chain through the identified compiler of an earlier-dated corpus book, for a report that book
contains, transmits the book from him down (`passage: report`). The **oral chain** is the part above him, ending in his
book. Variants: `same_link` (his book has the report from the same teacher; the rest of the cases are ambiguous, so
this is the strict reading), `compiler` (any passage through such a compiler) and `none`.

**2.3 Units.** G = the meaning group. K = the companion report, meaning the group's chains that end at one named
companion. κ in K counts routes from the companion (he is the source, not a cut). Every test is run at both units and
at all four thresholds (`all`, `above_matruk`, `saduq_up`, `thiqa_up`). The scored cell is G unless stated. **If G and K
disagree, the score is `mixed`.** New companions can only appear in G.

**2.4 Common links** are computed on oral chains, k = 2, with README's definition. At a threshold they are computed on
that threshold's graph. Variants: k = 3 (Juynboll counts a link as genuine only where three strands fan out; Motzki,
"Whither", 80 n. 110), same-name narrators merged, the unnamed companion left out, reports with ≥ 3, 5 and 10 chains,
and the oral-split variants of 2.2.

**2.5 Join classes.** For each dated chain X first written after its unit's earliest attestation, the *earlier bundle*
is every chain of the unit first written before X. N is its set of nodes on a Prophet → book route at `all`, and CL_e
its common links (2.4). X's *oral segment* runs from its companion down to its book point, or, without one, to its last
narrator outside a book role. Precedence, first match wins:

| class | condition |
|---|---|
| **u** | X has no unbroken route to a companion (a break marker, or it does not end in a companion) |
| **e** | X's companion does not narrate directly from the Prophet in the earlier bundle, and some narrator on X's oral segment is in N (a known line attached to another companion) |
| **d** | the same, with no shared narrator (nothing shared but the Prophet) |
| **a** | X has a book point: it transmits an earlier book |
| **n** | CL_e is empty (nothing has branched yet) |
| **b** | the join node J, the last node of X's oral segment that is in N, is a common link in CL_e or below one |
| **c** | J is above a common link in CL_e and not at or below any |
| **s** | J is neither (on a strand that bypasses the common links) |

The brief's class (d) is a subset of its class (e): a chain that shares nothing but the Prophet must also end at a new
companion. So `d` keeps the brief's "shares nothing", and `e` keeps the new companions attached to a known line. Their
sum is the brief's (e). `n` and `s` are the cases the brief's five classes leave undefined. Both are reported, and
neither counts for or against any account. X's **new narrators** are the narrators on its oral segment who are not in N.
Variant `departure`: J is the last node of the prefix X shares with the earlier bundle, counted from the Prophet, so a
detour that rejoins below the common link is placed where it leaves.

**2.6 Trust.** A chain's *weakest level* is the weakest Taqrīb level among the narrators in question: companions are
excluded, and an undescribed or unnamed narrator counts as unknown. **Distrusted** = level 8–12 or unknown (weak,
unknown, abandoned, accused of lying, liar). **Trusted** = levels 1–3.

**2.7 Late-appearing.** A new narrator is late-appearing if he is first named, for any report in any dated book, no
earlier than X. Later chains necessarily contain later men, so the test counts only new narrators who **had died by the
report's earliest attestation** and so could have been named in it. The uncontrolled share is reported beside it.

**2.8 The random-order benchmark.** Adding chains to a bundle **can never lower κ**, and can only leave a common link
where it is or move it **up** (a partial common link keeps its branches). So "κ grows" and "common links move earlier"
are true whenever later books add anything, and **they are evidence for no account**. They carry information only
against a benchmark: what the report's early chains would look like if recording order carried no information. Take each
report with at least 10 distinct oral routes (connected and dated; identical routes counted once, at their first date)
that has some but not all of them by the cutoff. Draw as many routes as the early set holds, whole books at a time in
random order, cutting the last book to size, 20 times (seed 20261130), and average. Statistic at t = 261 and t = 360:
the early value against the draws' mean. κ can also never exceed the number of compilers, so few early books means
few lines, whatever was transmitted. The **`open`** variant (compilers cannot be cut) separates more books from more
lines, and is always reported.

## 3. Scoring

Intervals are 95% percentile bootstraps over reports (1,000 resamples, seed 20261130; over narrators in P11).

- **Margins:** shares 5 percentage points; ratios 0.10; correlations (Spearman's ρ) 0.10; years 25.
- **Materially higher / lower:** the point is at least the margin in that direction, and the interval excludes zero
  (for a ratio, excludes 1).
- **No material difference:** the whole interval lies inside ± the margin (for a ratio, inside 0.90–1.10).
- **Majority:** the interval's lower bound is above 50%; **minority:** its upper bound is below 50%.
- Anything else is **unclear**. Fewer than 100 reports (or 30 narrators) is **too few**.

Each account's prediction is scored `met`, `not met`, `unclear`, `too few`, `mixed` (2.3), or `none` where it makes no
prediction. A prediction with several parts is `met` only if every part is, and `not met` if any part is. Where the
t = 261 and t = 360 results differ, both are printed, and the score is `met` only if it holds at both.

## 4. The predictions

**P1 — Law and the rest (test 4.2, Schacht).** Statistic: share of oral-only common links with a known death year who
died in or after 100 AH, in law reports minus the rest. Law = more than half of the report's topic leaves lie under
worship, transactions, judgments, or society and family. The narrow reading (transactions and judgments) is a variant.
- **S:** materially higher for law. **Against S:** no material difference, or lower.
- **R:** no material difference. **Against R:** materially higher for law.
- **C:** none. The critics' own words give no expectation here.

**P2 — Iraq (test 4.3).** Among oral-only common links below the companions with a known residence, the share living in
Iraq for law reports minus the rest, standardised to the same mix of generations (tabaka 2–3, 4–6, 7–9, 10+). Coverage
is always printed. **Source caution:** the claim that legal traditions began in Iraq comes from the brief. The one
sentence found in *Origins* (about p. 76, read through machine-extracted text, not checked by eye) is about the concept
of the Prophet's sunna, not legal traditions. This is therefore scored as the brief's prediction, not as a verified
statement by Schacht.
- **S:** materially higher for law. **Against S:** no material difference, or lower.
- **R:** no material difference. **Against R:** materially higher for law. **C:** none.

**P3 — Stability of common links (test 4.4).** Share of reports whose oral-only common links in the books dated by t
differ from those in all books, **minus the same share for the random draws** (2.8), for reports with a common link by t.
- **S:** materially higher than the draws at all four thresholds. **Against S:** not materially higher at `thiqa_up`.
- **R:** no material difference, or lower than the draws, at every threshold (already in place). **Against R:**
  materially higher at any threshold.
- **C:** materially higher at `all`, and no material difference, or lower, at `thiqa_up`. **Against C:** materially
  higher at `thiqa_up`, or not materially higher at `all`.

**P4 — Growth in independent lines (test 5, Cook).** Ratio of mean κ in the early routes to mean κ in the random draws,
per threshold.
- **S:** materially below 1 at all four thresholds (fewer early lines than recording order alone would give).
  **Against S:** not materially below 1 at `thiqa_up`.
- **R:** not materially below 1 at any threshold. **Against R:** materially below 1 at any threshold.
- **C:** materially below 1 at `all`, and not materially below 1 at `thiqa_up`. **Against C:** materially below 1 at
  `thiqa_up`, or not materially below 1 at `all`.

**P5 — Where later routes join (test 5).** Over later chains in classes a–e (leaving out u, n and s):
- **S:** c + d + e are a majority of the new oral routes (b + c + d + e). **Against S:** a minority.
- **R:** a + b are a majority of classes a–e. **Against R:** a minority.
- **C:** the share of c + d + e among new oral routes rises over time: materially higher in books dated after 458 than
  in books dated by 303, leaving out the quoting books in `config/books.yaml`. **Against C:** no material difference, or
  a fall.

**P6 — Which classes the growth comes from (test 5).** For each threshold, over reports attested in more than one year:
the rise in κ from the earliest attestation to all books. A class's share is the rise when only its chains are added
to the earliest ones, as a share of the total over the classes (these shares are not additive, so the leave-one-out
loss is printed beside them). Also, G_θ = 1 − (mean κ at the earliest attestation ÷ mean κ in all books).
- **S:** c + d + e give a majority of the gain at all four thresholds, and G_thiqa_up ÷ G_all ≥ 0.80 (the trusted core
  grows much like the whole). **Against S:** a minority at `thiqa_up`, or G_thiqa_up ÷ G_all < 0.80.
- **R:** b gives a majority of the gain at all four thresholds. **Against R:** a minority at any threshold.
- **C:** c + d + e give a majority of the gain at `all`, and G_thiqa_up ÷ G_all ≤ 0.50. **Against C:** a minority at
  `all`, or G_thiqa_up ÷ G_all > 0.50.

**P7 — Who carries the new routes (test 5).** Distrusted share of the new narrators' weakest level for later chains in c,
d and e together, minus the same report's earliest chains over the same range of generations (tabaka; chains with no
overlap are left out and counted).
- **S:** materially higher. **C:** materially higher. **Against S and against C:** no material difference, or lower.
  **This test cannot separate S from C.**
- **R:** no material difference. **Against R:** materially higher.

**P8 — Late-appearing narrators (test 5).** The controlled share of 2.7 for new narrators in c, d and e, minus the same
share for b.
- **S:** materially higher. **Against S:** no material difference, or lower.
- **R:** no material difference. **Against R:** materially higher.
- **C:** materially higher, **and** a majority of the late-appearing narrators in c, d and e are distrusted. **Against
  C:** either part fails. Late-appearing men whom the critics trusted would be what their filter missed.

**P9 — After al-Ṭabarānī said "only Y" (test 5, cross-check).** Over the chains that break al-Ṭabarānī's claims where
every breaking chain is in a later book, classed by 2.5 against the bundle of chains dated by 360:
- **S:** c + d + e are a majority of classes a–e. **Against S:** a minority.
- **R:** a + b are a majority of classes a–e. **Against R:** a minority.
- **C:** a majority of the breaking chains have a distrusted new narrator. **Against C:** a minority. (A chain with no
  new narrator cannot have one, and counts against C.)

**P10 — Dives (test 6, Juynboll).** In reports with an oral-only common link, a connected oral chain is *through* (it
contains a common link), a **dive** (it contains none, but contains a narrator above one: the common link's teacher or
higher) or *independent* (neither). Compared within the same first-written period (by 200, 201–261, 262–303, 304–360,
361–405, 406–458, later), weighted to the dives' periods:
- **Reliability**, the distrusted share of the chain's narrators below the companion, dives minus through. **S** and
  **C:** materially higher, and for C also a majority of dives distrusted. **Against S or C:** otherwise. **R:** no
  material difference. **Against R:** materially higher. This part cannot separate S from C, except for C's majority.
- **Single strands**: the share of dives whose narrators below the node they share with the common link's line are all
  single strands. **S:** a majority. **Against S:** a minority. **R** and **C:** none.
- **Date**: dives' median first-written year minus that of through chains. **S:** materially later. **Against S:** no
  material difference, or earlier. **R:** none: Motzki expects found strands to be late as well (§1). **C:** none.
- **Books**: how much likelier a chain in al-Bazzār's *Musnad* or one of al-Ṭabarānī's *Muʿjams* is to be a dive than a
  chain in the other books dated 280–405 (al-Dāraquṭnī's *Afrād* is not in the corpus). **C** (Ibn Rajab names these
  books): a ratio materially above 1. **Against C:** otherwise. **S** and **R:** none.
Each part is scored separately.

**P11 — Is the filter principled? (test 7).** Over narrators below the companions graded 2–12 who are on a route in at
least 5 reports: Spearman's ρ of the Taqrīb level (higher is weaker) with (i) the number of reports, (ii) the number of
students, and (iii) the solitude rate (the share of his teacher links, report by report, where he is his teacher's only
student on a route), all three also partialled on the log number of reports for (ii) and (iii), and the rate at which he
is a cut vertex. And ρ of Ibn Ḥajar's tadlīs tier with a mudallis's share of «عن» among his known transmission words.
- **C:** the partial ρ with students is materially negative, the partial ρ with solitude is materially positive, and the
  tadlīs ρ is materially positive. **Against C:** any of the three is not.
- **S:** the filter is arbitrary with respect to the network, so all three show no material correlation. **Against S:**
  any of them is material.
- **R:** none.
- **Whatever the result, it shows coherence, not independence:** the critics graded men by looking at much the same
  routes.

**P12 — The mutawātir lists (test 5).** Over the reports matched to al-Kattānī's or al-Suyūṭī's lists
(`lists/confirmed.csv`, auto and human): the share of κ lost when only narrators down to ṣadūq are kept,
1 − Σκ_saduq_up ÷ Σκ_all (`thiqa_up` is printed beside it), and Σκ in the books dated by 261 ÷ Σκ in all books. This is
not compared with random draws: the claim is about the full multiplicity and who carries it.
- **C:** a majority of the multiplicity is lost at `saduq_up`. **Against C:** a minority.
- **S:** Σκ by 261 is a minority of Σκ in all books, at every threshold (the multiplicity arrived after the canonical
  collections). Because κ can only grow, this is weak evidence, and the compiler-free (`open`) version is the scored
  one. **Against S:** a majority at `thiqa_up`.
- **R:** Σκ by 261 is a majority of Σκ in all books at every threshold (`open`). **Against R:** a minority at any.

**P13 — New companions (test 3).** Ratio of mean companions in the early routes to the random draws' mean (2.8).
- **S:** materially below 1. **Against S:** not materially below 1.
- **R:** not materially below 1. **Against R:** materially below 1.
- **C:** materially below 1, **and** a majority of the chains that first attach a companion after 261 carry a distrusted
  narrator. **Against C:** either part fails.

**Reported, not scored.** Test 4.1, where common links sit (known beforehand, above). Coverage by period. The boundary
between oral and book: the compiler share of common links by death decade, beside al-Dhahabī's year 300 and Schoeler's
description of the 9th century as school literature. Transmission words by class: no sourced prediction says which way
they should differ. The κ growth curves, because growth is guaranteed (2.8). The gold cases, which assert facts about
single reports and score no account.

## 5. What these tests cannot show

A date here is an upper bound on when a route was first **written**, so nothing here can show that a route is *older*
than its first book, and no result can show that a route is genuine or invented. "Early" means "in the few books that
survive from that time" (7,389 chains by 200 AH), so a gap there may only mean that a book was lost. Ratings were made
by critics who saw these same routes. κ counts independent lines, not truthful ones. Where a report is recorded in too
few books or years, the benchmark cannot run, and the report counts how many that leaves out. The wording of reports,
which is the independent check, belongs to bucket 3.
