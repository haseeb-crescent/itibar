# itibar 3b: what the words say about the chains

## Context
itibar (github.com/haseeb-crescent/itibar) is an open-source, corpus-scale study of hadith transmission. It merges every recorded chain of a report into a network, measures that network, and derives the classical grades with receipts. The machinery is neutral and issues no verdicts. It is published as a dataset, a site and a paper.

The paper asks one question: are the chains a record of real transmission, and how far back can that be verified? Its frame is Wael Hallaq's argument that "authenticity" is a pseudo-problem. The tradition never claimed certainty for most hadith; it graded its own confidence. The live question is whether that grading was calibrated: whether the critics' judgments track something real and measurable.

Where we are:

- Timing (PR 13, `reports/network.md`). Some routes appear later than chance predicts. The effect is small, it sits among narrators the critics distrusted, and the trusted core does not grow. That argues against the strong skeptic and fits the critics' own account. Its weak point is that the critics rated men partly by looking at these same chains.
- The text layer (3a, PR 15, `reports/text.md`, D124–D157).
  - Every recorded text is a version tied to the chain that carries it, or to the narrator where several chains meet.
  - Versions of one saying are grouped by their words alone into clusters. A cluster × companion is a report.
  - Each cluster is split into text families, again by words alone. Each family is lined up word by word into sites, and every version gets a reading or a stated reason it has none.
  - Every difference has a deterministic class.
  - A synthetic bench (`bench/`) holds 725 traditions on real chain trees, with 120 planted forgeries of each of five types and known answers.
- Meaning labels (PR 16). Claude and Codex independently labelled 2,997 differences. They agree on 86.5% (κ 0.65). The share of each class that changes the meaning is stable across both families: substitution 38%, omission 36%, addition 29%, same root 14%, spelling 7%, function word 4%, order 2%, title 0%.

**The idea behind 3b.** When a saying really passes from a teacher to several students, each student's line drifts in its own way, and every change is inherited by everyone below the narrator who made it. So the wording families should match the chain's branches. A branch whose chain was attached later carries the wording of the family it was copied from. That is isnād-cum-matn analysis (ICMA). It is also the classical critics' own method: iʿtibār, Muslim's Tamyīz, the ʿilal books' weighing of disagreement among a teacher's students. Until now it has only ever been done by hand, one hadith at a time. 3b does it for the whole corpus, with predictions committed first and a synthetic bench as the control.

## The task
Measure, across the corpus, whether the wording of the hadith follows their chains. Then answer six questions:

1. Is there a transmission signal?
2. How far back does it reach?
3. How many branches carry another branch's wording?
4. Do the critics' ratings track measured fidelity?
5. Where does meaning-changing material enter?
6. Are different companions' versions independent?

For each question, commit the predictions of three accounts first, pass the bench, and then run on the real corpus once.

## The six questions
Each question has a plain statement, why it matters, and what the three accounts expect:

- **S, the skeptic** (Schacht, Juynboll, Cook): chains are largely later constructions; the common link originated the text; dives and spreading routes are fabricated.
- **R, real transmission**: chains record real transmission, written down over time, with ordinary error.
- **C, the classical critics**: transmission is real; a fringe of weak and lying narrators produced borrowed and invented routes and changed texts; the critics' ratings identify that fringe.

Make every prediction precise, with numbers, thresholds and decision rules, in the predictions commit.

### Q1. Is there a transmission signal?
**Question.** At narrators whose students form separate branches carrying full texts, do versions from the same branch resemble each other more than versions from different branches, beyond what chance and same-book effects explain?

**Why it matters.** This is the existence test. Below the common link even Juynboll accepted real transmission, so failure there means the method is broken.

**Predictions.**
- Below the common link: S (Juynboll) yes; S (Cook's stronger form) weak; R yes; C yes.
- At companion-level branching: S no, no better than a world with heavy borrowing; R yes; C yes where the branches are carried by trusted narrators, weaker where a branch is carried by a distrusted one.

### Q2. How far back does it reach?
**Question.** For each report, what is the earliest narrator at which the wording still splits along his students' branches (the verified depth), and what is the highest point the material would allow us to test (the testable depth)? Express both in generations and as a date: the verified narrator's death year is the latest date by which the wording existed in transmission.

**Why it matters.** This answers "how far back" with a number for every report.
- Compare it with Juynboll's dating (common links mostly in the second century).
- Compare it with the network's first-written dates (the gap between "existed in transmission by" and "first written down by").
- Compare it with the network's common links. itibar's census puts 51% of common links at companions; Q2 tests that with the words.

**Predictions.**
- Verified depth: S rarely reaches above the common-link generation of the second century; R often reaches the companion or senior successors where testable; C is like R for trusted material.
- Gap between verified date and first-written date: S small; R and C large.

### Q3. How many branches carry another branch's wording?
**Question.** What share of branches have wording that sits with another branch rather than their own? Call it the wording–chain mismatch rate. That neutral name is deliberate: a mismatch can come from borrowing, from a narrator honestly conflating two teachers, or from error, and the paper discusses causes separately.

Estimate it overall and by:
- the carrier's rating (Taqrīb level, and specific terms in `rank`: كذاب، وضاع، متروك, and so on);
- generation;
- period;
- region (`iqama`);
- topic (law against the rest, as in the network report's P1);
- collection.

Within it, test three named patterns:
- dives (network report): do they copy a later branch's wording?
- late-appearing companions (network join class e): is their wording nested in an earlier companion's family?
- mixed versions (readings from two branches).

**Why it matters.** This is the integrity number, and the most direct test between S and C.

**Predictions.**
- Overall rate: S high, and not concentrated by rating; R low and roughly uniform; C low among trusted carriers and high among distrusted ones, with the ratio between the two well above 1.
- Dives: S borrowed; R own wording; C borrowed when the carrier is distrusted.
- Late companions: S nested; R independent; C nested mostly with distrusted carriers.

### Q4. Do the critics' ratings track measured fidelity?
**Question.** For narrators with enough observed transmissions, how often do meaning-changing changes enter at them, per transmission and per word? Does that rate follow:
- their Taqrīb level;
- the precision terms (يهم، له أوهام، سيء الحفظ، اختلط, and `has_ikhtilat`);
- the honesty terms, against the Q3 mismatch rate?

**Why it matters.** This is Hallaq's calibration, measured directly. The critics formed their ratings partly by comparing versions, so agreement shows their method was systematic and reproducible at scale. It is not independent proof of honesty. Say this plainly.

**Predictions.**
- Ratings against measured fidelity: S no relation, because the ratings are arbitrary or partisan; R no prediction; C monotone.
- Precision terms: C predicts elevated error rates under them.
- Honesty terms: C predicts elevated mismatch rates under them.

### Q5. Where does meaning-changing material enter?
**Question.** For every addition, omission and substitution that a whole subtree shares, find the narrator where it enters: the lowest narrator above all its carriers whose other students lack it. Record that narrator's generation, date and rating, the topic, and whether it is likely meaning-changing (class weights, and the labels where they exist).

Then compare the reconstructed text at each report's verified depth (its core) with what is added below it. Additions that enter as the Prophet's ﷺ words but appear elsewhere as a narrator's insertion (3a's segments) are interpolations (idrāj).

**Why it matters.** This is the core-versus-accretion question that the reconstructionist argument rests on, in measured form. The machinery reports where material enters. The essays argue about what follows.

**Predictions.** S: additions concentrate at the common-link generation of the second century, especially in law. C: they enter later and through weaker narrators. R: they are scattered across generations in proportion to transmissions.

### Q6. Are different companions' versions of one saying independent?
**Question.** In clusters where two or more companions each have a report, is each companion's wording an independent formulation of the same meaning, like the bench's siblings, or is one nested inside another's family, like a copied branch or a swapped companion?

Count the textually independent companion lines per saying. Report the count for every hadith on the classical lists of widely transmitted hadith (`lists/suyuti.yaml`, `lists/kattani.yaml`).

**Why it matters.** This is multiple attestation in the classical sense: tawātur by meaning against copying.

**Predictions.** S: mostly nested. R: independent. C: independent when both lines are trusted, nested when a line is distrusted.

## Ground rules
1. Order of commits, which is part of the method:
   1. reproducible rebuild;
   2. predictions and analysis plan;
   3. code, run on the bench until it passes, with every iteration recorded;
   4. one run on the real corpus;
   5. results;
   6. anything after, labelled post hoc and shown alongside the committed analysis.

   The bench may be iterated freely. Real data may not be looked at before step 4.
2. No peeking. Until step 4, compute nothing on real data that sets wording against chains, not even exploratory checks or a "quick look". Chain-blind descriptions of the texts are fine: drift rates, distance distributions, family sizes.
3. One primary analysis per question, named in the plan. Secondary analyses and every robustness variant are also named in the plan.
4. Neutral words everywhere. "The wording of this version sits with another branch", not "forged". "The words confirm separate transmission back to X", not "authentic".
5. Commits are authored as Haseeb Chaudhry <haseeb@crescentintel.com>, with no Co-Authored-By or session trailers. Open a PR; it will be merged with a merge commit, so the commit order survives.

## Step 0: a reproducible rebuild
A fresh `make text` on another machine did not reproduce 4 of the 2,997 sampled keys (PR 16). Before anything else:
- Rebuild the text layer twice from scratch and compare the outputs byte for byte.
- Find and fix every source of nondeterminism: ordering, parallelism, hashing, floating point, dependency versions.
- Add a CI test that builds the fixture twice and compares hashes.
- If any sampled keys change as a result, re-export and record what happened to their labels.

## Step 1: predictions and the analysis plan
Write `reports/wording_predictions.md`. For each question:
- S, R and C's predictions as numbers or inequalities;
- the primary statistic and its decision rule;
- the secondary analyses;
- the robustness variants (below);
- the bench pass criteria (step 3).

Commit it alone, before any code that touches real data.

## Step 2: the evidence and the tests
The session designs the statistics, within these requirements.

**Independent material**
- A version is evidence for the chain it is tied to.
  - A version tied to a meeting narrator is evidence only at that narrator and above.
  - 3a's alternative attribution ("the last chain owns the text") is a robustness variant.
- A book copy of an earlier book's version is that earlier version, not new evidence.
- A "same as" version carries its target's readings, flagged as the compiler's assertion. "Similar to" versions carry no readings.
- Count at most one version per branch per book, or weight so a branch can't win by having many versions in one book.
- Versions reaching more than one companion keep 3a's weight of 1/k.

**Three kinds of textual evidence**
1. Family membership. Coarse, from words alone, and robust to retellings.
2. Shared readings inside a family. Fine-grained. Use only readings shared by two or more versions and absent from two or more others (the informative ones). Weight each class by its inheritance reliability, measured on the bench: how often a planted change of that class stays clean, i.e. held only by the versions below the edge it was planted on. Omissions are weak; additions and substitutions are strong; spelling and function words are near zero, because editors and copyists produce them independently.
3. Readings across families. Weak evidence: 3a recovers only 39% of changes that set whole families apart, and compares every family with the anchor family only. Use it only where Q6 needs it, and say so.

**The node test (Q1)**
- At every narrator with two or more student branches carrying independent material, compare within-branch and across-branch agreement on families and weighted shared readings.
- The null distribution shuffles branch labels among that narrator's versions, keeping branch sizes and permuting within books, so same-book harmonisation cannot pass as concordance.
- Pool across nodes by generation and by the position relative to the network's common link (below it, at it, above it).
- Control the false discovery rate wherever nodes are declared one by one.

**Verified and testable depth (Q2)**
- Testable depth: the highest node with enough material, with "enough" fixed in the plan.
- Verified depth: the highest node that passes, with every node it rests on below it consistent.
- A single strand has no testable node and says so; it is never counted as a failure.

**Mismatch, dives, late companions, mixing (Q3)**
- Assign each version to the branch whose wording it sits closest to, using families first and readings second, with a margin calibrated on the bench to a fixed false-positive rate.
- A mismatch is a version that sits with a different branch than its chain claims.
- Locate the narrator where the mismatch enters: the lowest node of its chain below which its wording no longer matches its siblings.

**Entry points and the core (Q5)**
- For every informative reading shared by a whole subtree, the entry narrator is the lowest common ancestor of its carriers among whose students it is absent.
- The core of a report is the consensus at its verified node.

**Fidelity (Q4)**
- Count changes entering at each narrator, weighted by the meaning rates.
- Divide by his opportunities: transmissions with two or more descendants in different books and a sibling to compare against.
- Control for generation, number of descendants, and oral versus book transmission (the network's join classes).
- Shrink small samples rather than ranking raw rates.

**Cross-companion independence (Q6)**
Compare each companion family with the others using the cluster-level sites and family membership. Calibrate on the bench's siblings (independent formulations) against its copy and swap forgeries.

**A check on the instrument from the compilers themselves.** 3a parsed about 13,000 compiler notes of the kind "the same, except that he said…", "and he added…", "he did not mention…", each tied to a chain. After the predictions commit, and before the main real-data run, measure how often the text layer's readings agree with what the compilers said differed. Fix the pass level in the plan. Agreement means the instrument sees what the classical compilers saw.

## Step 3: the bench gate
Before any real run, every test must pass on the bench at levels fixed in the plan:
- False positives: Q1's false-positive rate on traditions without forgeries is at or below its nominal level.
- Power: Q1's power where concordance is real.
- Depth: the estimator recovers the bench's true testable depth without bias.
- Forgery detection: each forgery type's detection rate has a 95% interval of at most ±9 points (120 of each).
- Undetectable by design: invented single strands are "detected" no more often than the false-positive rate.
- Entry points and fidelity: they recover the bench's planted entry points and the narrators' true carefulness.

Extend the bench where a test needs a case it lacks, for example honest contamination (a narrator who heard from two teachers) as a non-forgery source of mismatch. Record every change.

## Step 4: simulated worlds on the real trees
This is the headline estimator for Q3, and the comparison every other result is read against.

**What it means.** The real corpus fixes the chain trees, books, attributions and compilers' habits. What is unknown is how the texts relate to those trees. So for each world:
- Take the real trees of the testable reports and a seed text per report (its root family's consensus, which is chain-blind).
- Simulate the texts down the real trees at the measured drift and retelling rates.
- Forge a share π of branches, by the bench's five mechanisms.
  - Use one π for distrusted carriers and one for trusted ones, so worlds where borrowing concentrates among the weak (C) can be told apart from worlds where it is everywhere (S).
  - Include honest contamination as a separate rate.
- Run the text layer and every test exactly as on real data.

**How to estimate.**
- Span π from 0 to at least 60%.
- Compare each world's corpus-level summaries with the real corpus's, by simulation-based inference: rejection ABC or a regression-adjusted variant.
- Report the estimated mismatch rate with an interval, for trusted and distrusted carriers.

**Checks.**
- Run posterior predictive checks. If no world reproduces the real summaries, say so plainly: the simulator is then missing something, and the paper must not claim a rate.
- Repeat the inference under the simulator variants in the robustness list. A result that holds under only one of them is not a result.

**Compute.** Use a fixed random sample of testable reports if the full set is too slow. Use the same sample for real data and for every world, and size it in the plan.

## Step 5: the real run and the results
Run everything once on the real corpus. Write `reports/wording.md`:
- each question's primary result against S, R and C, scored as committed;
- the secondary analyses;
- the robustness table;
- the worlds estimate;
- the instrument checks;
- a section in plain words, explaining every number to a reader who has never heard of ICMA. Report 319 is the worked example: concordance below Yaḥyā b. Saʿīd, with al-Ḥumaydī's version from Sufyān carrying the plural and the shortened hijra clause, and a single strand above Yaḥyā that cannot be tested.

Figures for the paper:
- concordance by generation and by position relative to the common link, against the worlds;
- the distribution of verified depth in generations and years, against the network's first-written dates;
- the mismatch estimate by carrier rating;
- the calibration curve of fidelity against rating;
- where meaning-changing material enters, by generation and topic;
- textually independent companion lines for the classical lists' hadith.

Gold expectations (named in the plan, scored in the report):
- 319: concordance below Yaḥyā, testable depth Yaḥyā, nothing claimed above him.
- «وجعلت تربتها لنا طهورا» enters with Abū Mālik al-Ashjaʿī.
- «أسبغوا الوضوء» enters as the Prophet's words below Abū Hurayra.
- The end of Ibn Masʿūd's tashahhud enters with Zuhayr b. Muʿāwiya's line.

Robustness variants (named in the plan):
- the attribution rule;
- clustering threshold θ = 0.10 against 0.15;
- the family threshold;
- class weights from the bench against uniform weights;
- the null with and without book stratification;
- with and without book copies;
- with and without "same as" versions;
- single-chain versions only;
- where "trusted" begins: `saduq_up` against `thiqa_up`;
- the simulator's drift, retelling and contamination settings.

## Outputs
- Data:
  - `out/wording/nodes.parquet`: every tested node;
  - `out/wording/reports.parquet`: per report, testable and verified depth, dates, families, mismatches and core;
  - `out/wording/entries.parquet`: entry points;
  - `out/wording/narrators.parquet`: fidelity and mismatch, with exposure;
  - `out/wording/worlds/`: world parameters and summaries.

  Design the per-report outputs so the next PR can show them on the site without recomputing anything.
- `make wording`, `make wording-bench`, `make wording-worlds`.
- `reports/wording_predictions.md`, `reports/wording.md`, figures, DECISIONS entries with alternatives, and a README section.

## Not in 3b
- The site. The wording view per report, corpus findings pages, and moving bulky data off GitHub Pages to a Hugging Face dataset are the next PR, built on these outputs.
- Checks against outside classical books. Ibn Abī Ḥātim's ʿIlal verdicts and al-Tirmidhī's "wa-fī al-bāb" lists go to the validation bucket.
- Judging a text's content against the Quran or reason. That is interpretation, and it belongs in the essays.

## Done means
- The rebuild is reproducible.
- The predictions are committed first.
- The bench gate is passed, with every iteration recorded.
- The real run is done once.
- All six questions are answered against S, R and C, with the worlds estimate, robustness and instrument checks, and the plain-words section.
- `make ci` passes.
- The PR is open.
