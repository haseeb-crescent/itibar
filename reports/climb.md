# Did the sayings climb?

**Second development run · 12 December 2026 · held-out half sealed.** The
expanded search found 60.35% of the length-different comparisons inside 3a
clusters. The [registered minimum](climb_predictions.md) was 90%. Even before
thresholding, at most 22 of 30 independently documented disputes could be
recovered. The family gate requires 27. A missing match remains difficult to
interpret. We cannot estimate how often a saying acquired a higher attribution.

## Where pairs disappeared

We indexed all telling words present in at most 120 versions, all adjacent
telling bigrams present in at most 300, and exact word sequences. Two reports
can now meet through a shared phrase even when their rarest words differ.
A longer report can still lose every key shared with a short one when their
common phrases occur frequently.

There were 300,041,684 distinct candidate edges among 730,207 usable versions.
The complete-linkage tree through .05 defines the candidate families. We
assigned whole families by the minimum version ID and forced reader-exposed
families into development. No anchor straddles the halves, and no exposed
record with an eligible version appears outside development. Development
contains 410,607 versions across 56,160 candidate families and 93,167,712
edges with both endpoints in that half.

Among unique development pairs in one 3a cluster with longer telling length
at least 1.5 times the shorter, [2,205,434 of 3,654,111](../labels/climb/repair/retrieval.jsonl)
shared a retrieval key. Among [gold witnesses](../labels/climb/repair/gold_edges.jsonl),
packets 8, 30, 46, 54, 68, 69, 75 and 87 lacked even one retrieved pair.
These losses precede any choice of θ.

All 800 earlier pairs enter reader agreement. Of them, 689 were in the expanded
frame. Their scores reproduce to within 5 × 10⁻¹⁶. Conditional on this known set,
each enters once with unit weight. The other 111 fall outside the new support.
The 400 new pairs cover all 30 level-by-score strata, weighted by residual
population divided by draw size. The two readers saw no scores or strata.


### Calibration and total recall

The [four-way reading](../labels/climb/repair/pairs_agreement.json) agreed on
1,030/1,200 (85.8%, κ .768). **No same-text θ met 97% weighted precision.**
The maximum was 91.96% at .80. The [grid](../labels/climb/repair/calibration.json)
excludes 59 uncertain Sonnet rows in the 1,089 in-frame comparisons. Text or
ruling met its separate target at .55, with 91.68% precision (fixed-threshold
95% interval 86.81–95.64%) and 11.94% conditional recall (8.00–18.13%).
Counting uncertainty as misses gives 91.08% and 11.07%. That broader label
cannot form a textual family.

With no qualifying threshold, the following are **diagnostics at the original
two cuts**. Each column retains the initial denominator. One pair suffices
within a gold family. Each shortlist row counts candidate pairs, excluding
random controls. The union charges the matcher for any same-text hit identified
by either reader.

| Sample | Cut | Retrieved | Above or at cut | Together after clustering | Total recall |
|---|---:|---:|---:|---:|---:|
| Gold families | .75 | 22/30 | 1/30 | 1/30 | 3.3% |
| Gold families | .80 | 22/30 | 1/30 | 1/30 | 3.3% |
| Shortlist, either | .75 | 94/102 | 10/102 | 7/102 | 6.9% |
| Shortlist, either | .80 | 94/102 | 8/102 | 7/102 | 6.9% |
| Shortlist, both | .75 | 46/48 | 10/48 | 7/48 | 14.6% |
| Shortlist, both | .80 | 46/48 | 8/48 | 7/48 | 14.6% |

At the lowest grid point .05, 13/30 gold families co-clustered. The
[full loss grid](../labels/climb/repair/loss_grid.jsonl) shows that changing
the cut alone could never meet the family requirement. At .75 the score
discarded 21 of 22 reachable gold families. The remaining family, packet 108,
lacked a complete route on both sides.

**Pivot recovery separately.** Given the independent routes directly, the
nearest shared noncompiler equalled the named pivot in 10/15 complete cases
(66.7%, below 70%). The other 15 families lacked complete evidence on at least
one side. Requiring both co-clustering and the exact pivot gives 0/15. The
direct route check measures what the route procedure can do when handed the
right witnesses.

**Both negative controls passed at both cuts.** The within-book pseudo-observation
minus the mean of 999 further shuffles was +0.035 percentage points at
[.75](../labels/climb/repair/gates_0.75.json) and −0.092 at
[.80](../labels/climb/repair/gates_0.80.json). In 771 and 593 exchangeable
families respectively, shuffled sharing was 13.49% and 15.35%, against means
of 13.90% and 14.40%. Neither met the concentration programme. These are
shuffled data only.


### What the independent readers saw

Both processes received only the contract and the current packet in a fresh directory.
Sonnet ran at medium effort and Codex used gpt-6.3-astra at low reasoning. The ʿilal
Codex reader used gpt-6.2-sol. We retained the 800 earlier Sonnet judgments, including
their nine conservative exceptions. No second pass or author adjudication was used.
The [batch receipts](../labels/climb/repair/) keep each new model, effort, input IDs
and unedited response together. Missing, malformed and duplicate decisions cannot
supply positive evidence.

The [gold panel](../labels/climb/repair/gold.jsonl) was committed at **8385211**.
We started with the 30 named targets. Five supplied jointly accepted witnesses
on both sides. We continued through linked disputes in source-group order, searching
the Arabic independently with keywords and named carriers, routes and pivots.
Both readers had to identify the same raised ID and the same supplemental stopped
ID. The thirtieth qualifying group was packet 113. In the first 117 packets the
two readers agreed on accepting or declining both sides in 113 (κ .916) and on
900 of 936 individual witnesses (κ .888). This is a selected panel of identifiable
disputes. Its recovery need not represent the corpus. Across all 219 packets,
including the pilot and reserve searches, agreement was 197/219 on two-sided
acceptance (κ .790) and 1,707/1,854 on witnesses (κ .826). Seventy-five had
a shared pair. The extra 45 never entered the gate.

Two Schacht examples had a pair of accepted witnesses, conversion patronage (p. 161)
and Friday bathing (p. 145). The other five did not. Motzki pp. 184–85 correspond
to this edition’s nos. 12898–99 (versions 22233800, 22233900) and 10487–88
(21992700, 21992800). Both readers accepted both pairs. They concern a change
within Prophetic attribution and cannot fill a stopped slot. These pilot checks
supply no replication percentage.

### Was the endpoint written there?

We sampled by development record ID before comparing the parsers. The two readers
agreed on 246/280 speaker strings (κ .875) and 243/280 teacher strings (κ .864)
after Arabic normalization, including joint unknowns. Only agreed, nonempty names
with an observed high parser endpoint enter the table. Each cell gives contradictions
over comparisons. Name differences count conservatively as contradictions. Matching
a written name cannot by itself distinguish namesakes.

| Stratum | Speaker before | Speaker after | Compiler’s teacher |
|---|---:|---:|---:|
| ʿAbd al-Razzāq | 7/17 | 4/14 | **1/38** |
| Ibn Abī Shayba | 4/13 | 3/13 | **1/24** |
| Muwaṭṭaʾ titles | 4/14 | 4/14 | 11/19 |
| Commentaries | 4/25 | 4/25 | 1/18 |
| Renunciation and manners | 4/13 | 3/12 | **1/21** |
| Histories | 5/15 | 4/14 | 2/9 |
| Other | 5/19 | 5/19 | 2/10 |

Only bold positions clear both requirements. The [audit](../labels/climb/repair/audit_scores.jsonl)
moves from 33/116 to 27/111 speaker contradictions. Some apparent improvement
comes from abstention. Counting printed respondents even without an ID gives
33/122. No stratum clears the speaker gate.

For the same 7,598 Part 1 stopped versions, unique largest positive span overlap
within record finds a nonempty chain list for **7,588 (99.9%)**, up from 3,797
(50.0%). It retains all 3,797 earlier links. Ten remain without a list. Finding
a chain neither settles its positions nor certifies its speaker.

### ʿAṭāʾ’s answers through Ibn Jurayj

The question in 209441 addresses ʿAṭāʾ. The new rule keeps the answer separate
from Ibn Jurayj’s last parsed position. Across development records we found 8,828
candidate frames. Only 840 had at least five unanimous high-confidence adjacency
observations for the name in context. For bare ʿAṭāʾ following Ibn Jurayj, the
counts split 59, nine and six among three IDs. We therefore retain the written
name and withhold the identity join.

In ʿAbd al-Razzāq, 154 non-copy development answers have Ibn Jurayj as the
settled teacher and previous endpoint, a named ʿAṭāʾ addressee and a following
answer marker. [Explicit cues](../labels/climb/repair/ata.jsonl) in the answer
give these overlapping record shares.

| Reference | Answer records | Share | Motzki p. 140 |
|---|---:|---:|---:|
| Companions | 8 | 5.2% | 15% |
| Qurʾān | 7 | 4.5% | 10% |
| Prophet | 2 | 1.3% | 5% |
| Anonymous | 9 | 5.8% | 3% |
| Contemporaries | 8 | 5.2% | 1.5% |

These are surface counts in a selected dialogue subset. A named person can be
mentioned without being cited. The short cue lists miss implicit citations and
unmarked scripture. A record can mention several authorities and still have only
one attribution code. Motzki counts references across dicta and answers. Neither
the source codes nor these cues reconstruct his denominator.

### Chapter transfer and the independent shortlist

A donor within five numbers in the same book had to supply a unique level-two
chapter across all nearest ties. Of 155,224 development stopped records, 33,565
had an assignment, 15,788 broad law and 2,478 narrow law. The 121,659 unknowns
remain separate. In the two Muṣannafs, 1,755/7,320 and 3,310/14,439 received a
chapter. The readers agreed on the broad fit for 126/150 (κ .689) and on the
level-two fit for 134/150 (κ .796). **Only 57/150 received two yeses at level
two.** In 74 both readers said no. Broad fit drew 73 joint yeses and 50 joint
noes. Nearby material often has a different subject.

We sampled 600 of 3,941 eligible records. For each, three distinct groups ranked
by raw word-set overlap were mixed with a random remaining group in the same
chapter. The readers agreed on 2,177/2,400 comparisons (κ .582). Among the
top three, 43 records had a joint same-text hit and 58 had a joint ruling-only
hit. Three had both. The additional 55/600 (9.2 points) compare with 1/600
for the random comparison. The shortlist has three chances against one. This
describes the [sample](../labels/climb/repair/shortlist.jsonl) under noisy
chapter assignment. It cannot supply a legal-corpus prevalence.

## What the gates allow

| Test | Status after the second run |
|---|---|
| T1 · order | Shuffled control only. Retrieval and family recovery fail. |
| T2 · common transmitter | Shuffled control only. No speaker stratum clears the audit. |
| T3 · critic comparisons | No joint route and date comparison. The [ʿilal study](ilal.md) stands separately. |
| T4 · counterparts | Sample and recall diagnostics only. The registered correction and prevalence bounds need an eligible observed rate. No such rate was computed. |
| T5 · change around 204 | Depends on T1. |
| T6 · connected later | No cleared text comparison. The two Motzki episodes are located above. |
| T7 · profiles | Descriptive dialogue counts only. Three teacher endpoints clear the audit. Chapter assignment remains unreliable. |
| T8 · geography | Suppressed with the speaker comparisons. |
| T9 · new readings | Family gate fails. No cross-level opportunity denominator. |
| T10 · replication | Pilot locations only. No complete preregistered catalogue for a replication contrast. |

**In plain words.** We can now attach nearly every previously matched stopped
version to a chain. That solves a problem that arises after two texts meet.
Many independently identified versions never meet at all. Even when they do,
a chain can end with the person asking a question. Those losses prevent this
experiment from separating backward growth, parallel reporting and ordinary
error. The [five earlier traces](climb/traces.md) remain illustrations.

### What we did not think to ask

Can two readers agree because a proposed chapter is plainly wrong? In this
sample they jointly declined more level-two assignments than they endorsed.
Reader agreement alone would hide that result.

---

## Part 1 archive

The following development report, its original cutoffs, missing readings and
links describe the first run. The second run above supersedes its gate status.

**Development report · no held-out score.** The source credits 310,676 records to companions or successors. In the development half, 3,343 candidate families cross an attribution boundary after removing copies. A stricter cutoff leaves 2,865. The instrument misses too many known comparisons to estimate how often sayings moved, identify who moved them, or measure how often critics noticed. The counts below describe the surviving records and the limits of matching them.

## 1. What the books contain

![Figure 1. Level proportions and record totals in six early collections](climb/levels.png)

Each bar is one edition in the source. The number at right counts records. The two Muṣannafs contain 43,659 stopped records out of 56,017. The three Mālik recensions differ even at the same assigned year. The source codes 318 successor records in Yaḥyā’s recension and zero in each of the other two. Treating those zeroes as a change over time would be a mistake.

The unit here is a source record, before any text split, parser requirement or copy removal. Of 715,790 records, 403,368 have a Prophetic or qudsī grade code (0–5), 118,721 a companion code (6), and 191,955 a successor code (7). The two stopped codes make up 43.4%. Subtracting the 0–5 records alone leaves 312,422 because that remainder includes 1,311 coded −1 and 435 coded 8. There are also 87 records with type 0 and code 6 or 7. We retain the grade code and expose the discrepancy.

[All 425 books](climb/books.csv) include the 197 over 500 records. The shares use all records in each book, including other codes. [Genres](climb/genres.csv), [centuries](climb/centuries.csv) and [source codes](climb/codes.csv) give the same breakdown. Stopped counts in centuries II through IX AH are 7,684, 97,322, 90,994, 44,690, 60,841, 2,061, 2,414 and 4,240. Another 430 have no assigned year. Book dates are the compiler-death bounds in [the timeline](../config/books.yaml).

The [hundred most frequently identified speakers per stopped code](climb/speakers.csv) are ranked by record count. Ibn ʿAbbās leads the companion table with 8,637 and Mujāhid the successor table with 9,887. Residence reproduces the corpus field. Each book column divides its count by that speaker’s total at that level across all books. The six columns follow the figure in order, with IDs 8, 25, 26, 27, 61 and 62. These are attributions the parser could settle. Without the supplemental chains the record counts and level shares are unchanged and the stopped speakers and routes are unobserved.

## 2. What would distinguish the accounts?

Schacht writes that “the isnāds show a tendency to grow backwards” ([*Origins*, p. 5](https://almuslih.org/wp-content/uploads/Library/Schacht%2C%20J%20-%20The%20Origins%20of%20Muhammadan%20Jurisprudence.pdf#page=16)). His mosque example on p. 162 moves between a report of disapproval and named authorities. A doctrine can travel without preserving distinctive wording. We therefore separate the wording question from the ruling question.

Motzki reports that “each source has a completely individual face” ([*Origins*, p. 60](https://almuslih.org/wp-content/uploads/Library/Motzki%2C%20H%20-%20The%20Origins%20of%20Islamic%20Jurisprudence.pdf#page=79)). His comparison of two pupils of ʿAmr b. Dīnār on pp. 184–85 allows an extra name in a chain while distinguishing that from a new attribution of the text. His source profiles and his examples of differences within one collection require different denominators.

Al-Khaṭīb explicitly allows memory to vary from one occasion to another, «لِأَنَّهُ قَدْ يَنْسَى فَيُرْسِلُهُ ثُمَّ يَذْكُرُ بَعْدَهُ فَيُسْنِدُهُ» ([*al-Kifāya*, discussion of لا نكاح إلا بولي](https://www.arabic-keyboard.info/books/ar/read-book/الكفاية-في-علم-الرواية-للخطيب-البغدادي)). Ibn al-Ṣalāḥ records several competing practices, then states his preference «فالحكمُ على الأصحِّ في كل ذلك لما زاده الثقةُ من الوصل والرفع» ([*Muqaddima*, discussion of competing connected and incomplete versions](https://www.arabic-keyboard.info/books/ar/read-book/مقدمة-ابن-الصلاح-ومحاسن-الاصطلاح)). This is a juristic rule one can compare with the case files.

Ibn Rajab describes the qualification «إذا لم يخالفه من هو أحفظ عنه» in his discussion of a trustworthy transmitter’s addition ([*Sharḥ ʿIlal al-Tirmidhī*, discussion of زيادة الثقة](https://arabic-keyboard.info/books/ar/read-book/شرح-علل-الترمذي)). Ibn Ḥajar records a distinction between raising and connecting, including the formulation «وليس الرفع زيادة في المتن» in a view he reports ([*al-Nukat*, p. 286](https://ablibrary.net/book_content/b/5007/272?lang=ar)). We keep these disputes separate. The corpus lacks an independent per-version label for constructive raising on matters beyond opinion. The source’s explicit attribution is all we count. We cannot isolate the constructive category reliably.

[Hallaq, *Studia Islamica* 89 (1999), pp. 75–90](https://almuslih.org/wp-content/uploads/Library/Hallaq%2C%20W%20-%20The%20authenticity.pdf) distinguishes the probability sufficient for legal reasoning from certainty. [Iqbal, *Reconstruction*, lecture VI, pp. 135–37](https://www.iqbalcyberlibrary.net/files/007/757.pdf) separates legal traditions and asks how local practice bears on their interpretation. These distinctions motivate the law comparison and the separation of a recorded attribution, a critic’s preference and a historical inference.

## 3. What can be read from a chain?

| Stratum | Stopped | Speaker | Compiler’s teacher | Complete parsed route |
|---|---:|---:|---:|---:|
| ʿAbd al-Razzāq | 14,568 | 53.8% | 85.4% | 49.3% |
| Ibn Abī Shayba | 29,091 | 50.7% | 54.2% | 25.4% |
| Muwaṭṭaʾ titles | 2,166 | 60.3% | 43.2% | 31.6% |
| Commentaries | 56,912 | 63.2% | 67.3% | 39.2% |
| Renunciation and manners | 27,018 | 46.5% | 56.3% | 23.6% |
| Histories, sensitivity only | 88,429 | 46.1% | 31.0% | 14.2% |
| Other | 92,492 | 50.2% | 51.0% | 22.4% |

[Counts](climb/strata.csv) are 159,600 settled speakers, 157,207 teachers and 77,215 records with at least one fully high-confidence parsed route. A complete parse can still omit a name from the written report. An unresolved interior link stays blank. Conflicting high endpoint IDs leave the record’s endpoint unknown.

The [development endpoint audit](climb/audit.csv) uses the existing D199 judgments, requiring a single settled reference ID across written routes. It tests whether the last parsed name agrees with the last written name and whether the compiler’s teacher agrees. A terminal name alone cannot establish who speaks in a quotation. In ʿAbd al-Razzāq, speakers disagreed in 1/6 comparisons and teachers in 0/16. For Ibn Abī Shayba the counts were 3/14 and 0/17. The corresponding counts were 0/11 and 0/11 in commentaries, 2/8 and 1/5 in renunciation and manners, and 0/7 and 0/3 in histories. D199 supplied no separate Muwaṭṭaʾ sample. **No stratum reached 20 comparable cases for either position.** The earlier all-position percentages cannot establish endpoint accuracy.

## 4. Development calibration and gates

The [registered protocol](climb_predictions.md) preceded retrieval. Among 748,848 versions, 730,207 had usable text and an eligible code. A rarest-word partition, capped at 100 versions per block, produced 4,598,242 pairs. Each version belongs to one block. This gives an auditable split, but different rarest words can separate near-identical texts. The score uses 3a word and bigram IDF and transfers the D180 recurrence exponent to those features. Conflict and semantic-change weights require aligned readings, which are absent across levels. This is a partial transfer of D180.

Sonnet read [800 development pairs](../labels/climb/README.md) in 30 score-by-level strata spanning 589 blocks. There were 71 uncertain readings, including nine malformed or inconsistent responses handled conservatively without another reading. The [Codex prompt](../docs/prompts/climb_pairs_codex.md) has not run. Agreement is unknown.

| Pair target | θ | Weighted precision (95%) | Conditional recall (95%) | Precision counting uncertain predictions as misses |
|---|---:|---:|---:|---:|
| Same text | .75 | 98.3% (96.6–99.5) | 23.7% (18.8–29.4) | 92.0% |
| Text or ruling | .45 | 91.2% (87.6–94.1) | 50.0% (42.8–56.7) | 86.5% |

[Full grid](../labels/climb/calibration.json). Sampling probabilities weight each resolved pair. Intervals resample blocks 999 times with θ fixed. Both point estimates meet their registered precision cutoffs. The recall denominator contains only retrieved candidates. Losses before retrieval and further losses during complete-linkage clustering are outside these intervals. The inclusive threshold does not by itself establish a common ruling.

**The family gate did not pass.** Thirty [critic targets](../labels/climb/critic_targets.csv) were frozen from frequent linked disputes before calibration. These supply a Prophetic version and the critic’s named pivot. They lack independently hand-anchored stopped version IDs and cannot replace the required thirty manual families. Of the eleven version anchors in development, only two occurred in a P/C candidate family. Neither shared ID equalled the recorded pivot. [Lookup results](climb/targets.csv) leave the other nineteen unassessed. A discrepancy can reflect the scope of the dispute, a missed witness or a different definition of a pivot. No inference is drawn from it about a critic.

**Negative controls.** We treated one within-book shuffle as data and compared it to 999 more. At .75 the shuffled higher-later share was 33.98% against 33.68% (central 95% of draws 33.16–34.18%). The excess was +0.30 points. At .80 the excess was +0.39 points. In 252 exchangeable families at .75, moving complete stopped bundles among matching size and level cells gave 19.8% sharing against 17.1% on average. The top twenty covered 72.0% of those shared cases against 77.0% on average. Neither control triggered the programme criterion. These are simulated readings only. [θ .75](climb/controls-0.75.json) · [θ .80](climb/controls-0.80.json).

## 5. What can be scored?

All development work is exploratory. The protocol withholds historical comparisons after a failed family gate. There is no held-out estimate, no test of which account wins and no conversion of a frequency into a probability for a particular report.

| Test | Registered distinction | Evidence available |
|---|---|---|
| T1 · first appearance | S ≥10 points above the book shuffle, R within five, C restricted by grade | Null control passed. Observed order, random-order benchmark and chapter contrasts unscored. |
| T2 · shared narrator | S concentrated majority, R minority, C diffuse | Chain control passed. Endpoint audit failed. No ranking of men. |
| T3 · critics | C expects pivot and branch agreement, with no later excess beyond persistence | 176 cases link by a high-confidence version anchor to 116 development families across all defects. This is linkage inventory only. The [existing T3](ilal.md) remains the baseline. No estimate of coverage or missed raisings. |
| T4 · counterparts | S above half of legal successor content by 300, R below a third | Recall and missing independent chapters make an absence estimate untenable. |
| T5 · after 204 | S within-genre law jump, R selection | The three Mālik recensions in Figure 1 illustrate the selection problem. No within-genre estimate. |
| T6 · connected later | S later and weaker, C both orders | The [§17.5 result](ilal.md) of −12.1 and −10.1 points for the broken preference is still unresolved. Later survival alone cannot date a change. |
| T7 · source profiles | R larger between-teacher differences within cities | Descriptive inventory below. No chapter permutation or inference about individual transmitters. |
| T8 · region | S excess local concentration, R mixed routes | The speaker and route requirements fail. |
| T9 · readings | Coincidence of the last major wording and level changes | The existing aligned sites cover grouped material. Cross-level sites and opportunity counts are missing. |
| T10 · replication | Order, person and region separately | Ten pilot episodes have page locators. No complete inventory or scored replication rate. |

### Which disputes can receive a stopped line?

Among 83 distinct family–case–dispute combinations tagged rafʿ/waqf at .75, 76 have some aligned stopped route and 26 have a complete route to a settled speaker. Just **12** have at least one such route assigned to a particular version by the existing mapper after copy exclusion, even before critic-specific horizon exclusions. Without supplemental chains there are zero stopped routes. This [availability check](climb/disputes.csv) explains why the comparison cannot supply a rate of missed raisings. Restriction to the existing mapper can itself lose witnesses. A family link does not identify which disputed route a critic meant.

The shared output directory lacked ʿilal test tables. Rebuilding from main required the old study’s reproduction target for its missing reference half. All twelve frozen-file checks passed under the documented D217 amendment. The pre-existing T3 headline reproduced in both halves and all three label sets. Other results did **not** reproduce exactly. In the final reference half, T3’s supplemental variant includes 1,006 cases against 1,007 in the committed result, and T4(b)’s hit rate is 14.0% against 15.9%. The Claude T1 base count also differs by one. These discrepancies go beyond the documented T2 change. Their cause is undetermined. The [committed ʿilal tables](ilal/tests/) remain the baseline.

### The denominator for law and the same-ruling sample

The topic tree attaches to meaning groups. Stopped records have no group key. Inheriting a chapter from a Prophetic match would exclude the unmatched records whose frequency T4 asks for. We did not draw the 600 or send records to either reader. The [chapter intake and prompt](../docs/prompts/climb_ruling_codex.md) require independent assignments. The lexical shortlist would still need a recall check. The inclusive calibration row is not a substitute for the sub-study.

### Source profiles

The [development inventory](climb/profiles_with.csv) lists six teachers with at least 500 eligible development records, including 2,523 for Maʿmar and 2,203 for Ibn Jurayj. [Without supplements](climb/profiles_without.csv) only two clear that threshold. These are parser diagnostics. An endpoint equal to the teacher is a proxy for own speech. The columns count explicit irsāl markers and distinct adjacent teachers, and the subset of edges with high-confidence dictionary projections. Thresholding the development count omits men who would qualify only in the full corpus.

Motzki’s [p. 140](https://almuslih.org/wp-content/uploads/Library/Motzki%2C%20H%20-%20The%20Origins%20of%20Islamic%20Jurisprudence.pdf#page=159) counts references in ʿAṭāʾ’s dicta and answers through Ibn Jurayj, giving companions 15%, Qurʾān 10%, Prophetic reports 5%, anonymous traditions 3% and contemporaries 1.5%. The [observed adjacent-ID subset](climb/ata.csv) has just 57 records, 49 Prophetic, six companion and two successor. The parser can end at Ibn Jurayj before a question addressed to ʿAṭāʾ. Reference counting and attribution coding are different operations. Treating this selected subset as a replication would badly misstate the evidence.

### Boundaries and missing comparisons

At .75, restricting the stopped witnesses to the planned book list leaves 1,272 candidate families, 671 with a Prophetic witness. Across all books the respective counts are 3,343 and 2,024. Keeping flagged copies for diagnosis would give 3,425 families. With ʿAbd al-Razzāq alone on the stopped side, 45 of 193 stopped versions have a fully identified aligned route. With Ibn Abī Shayba alone, 106 of 775 do. The [coverage table](climb/coverage.csv) gives both thresholds and each early book. With supplemental chains removed the wording counts stay the same and there are no identified stopped routes.

Changing θ from .75 to .80 removes 478 of the 3,343 multi-level candidate counts on net. Only 3,797 of 7,598 stopped versions in the .75 inventory have a nonempty matched chain list under exact text alignment. The main and supplemental segmenters often put a question or introductory sentence on different sides of the text boundary. The ledger preserves missing routes, flags for the Prophetic dates screen and copy status. The development cut table uses `network.kappas` on just the member routes. It separates stopped speakers, levels and pivot branches. The pair table also carries simpler complete-path counts from the ʿilal flow routine. Neither table establishes independence where borrowing cannot be detected. The requested split by reliable book strata, dates-screen variants, copies-on historical contrast, firm-only analysis, raw-chain comparison, chapter figures and per-book contrasts remain unscored. The thirty-family requirement cannot be repaired retrospectively by picking examples that survived this run.

## 6. In plain words

Ibn Abī Shayba’s record 228909 says that a mudd of water suffices for ablution and a ṣāʿ up to five mudds for bathing. Muslim’s record 7526 describes the Prophet ﷺ doing this. The books give bounds of 235 and 261 AH. Both routes include Wakīʿ and Misʿar. The next names differ in the data, and both reach Anas. Someone reading these two entries can see the higher attribution in the later book. They cannot say that Wakīʿ changed it. The earlier compiler might have selected a shorter report, and a related discussion linked by the corpus concerns a route to ʿĀʾisha.

[Five complete development traces](climb/traces.md) give the Arabic, book years, route IDs and blanks. In the duties-to-children example, the shared position matches al-Dāraquṭnī’s pivot and he writes «والموقوف أصح» ([ʿIlal 12/411](https://shamela.ws/book/9082/4715)). Here the Prophetic witness comes first, 273 against 281. In the prayer example the two attributions already coexist at 179. In the gloss on cold, separate recorded routes converge on two elementary words. That is compatible with independent statements but cannot establish independence. The Friday bathing example corresponds to [Schacht p. 145](https://almuslih.org/wp-content/uploads/Library/Schacht%2C%20J%20-%20The%20Origins%20of%20Muhammadan%20Jurisprudence.pdf#page=156). Its successor speaker is unresolved, so it cannot test the claim about Ibrāhīm. These examples are illustrations selected after retrieval.

## What we did not think to ask

**Can a change in where a text starts look like a change of authority?** In ʿAbd al-Razzāq record 209441 the main text begins inside the question. The supplemental text starts earlier and includes «قلت لعطاء». The last parsed transmitter and the recipient of a question can be different people. A high-confidence identification of the former cannot settle who supplied the answer. This is especially consequential for a study that treats a jurist’s answers as a denominator.
