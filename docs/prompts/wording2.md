# itibar 3b, round 2: count only the differences that tell

## Context

itibar (github.com/haseeb-crescent/itibar) is an open-source, corpus-scale study of hadith transmission. It merges
every recorded chain of a report into a network, ties every recorded text to its chain (the text layer, 3a), and tests
whether the wording follows the chains (3b). The machinery is neutral and issues no verdicts. It is published as a
dataset, a site and a paper.

The paper asks: are the chains a record of real transmission, and how far back can that be verified? Its frame is
Hallaq's: the tradition graded its own confidence, so the question is whether that grading was calibrated.

## What round 1 found (PR 17, `reports/wording.md`, D158–D173)

It was preregistered and run once.

What held:

* Wording follows the chains far above chance: 53% of testable nodes pass at the companion and 37% below the common
  link, against about 5% if wording and chains were unrelated. This held under every robustness variant.
* Where the material allows a check, the words confirm separate transmission back to the companion in 37% of
  reports, with a median of 101 years before the first book.
* Mismatch levels are close to the honest bench (5.2% against 4.5%).
* Companions' versions are mostly independent (16% nested).

What failed:

1. No simulated world reproduced the corpus. The predictive check failed (distance 10.0 against a cutoff of 2.1),
   and all five simulator variants failed as well. The corpus sorts by line less well than honest worlds, yet sits
   with another line no more often than they do.
2. The instrument check against the compilers' notes failed: 29% agreement against 70%. Post hoc, the main cause is a
   3a parsing bug: note spans run past the note into the next text. Where the words can be seen on exactly one line,
   it is the named line in 87% of cases.
3. All four gold cases failed.
   * 319: the shortness of the saying and its recurring variants.
   * «تربتها»: an addition across companions, which the within-report placement cannot see.
   * «أسبغوا الوضوء» and the end of Ibn Masʿūd's tashahhud: interpolations, which need the narrator-insertion
     segment compared with the quoted words.
4. Fidelity against the ratings came out ρ −0.07, on an instrument that recovers true carefulness at only ρ 0.35 on
   the bench. Changes entering on a single strand are credited to the narrator at its lower end, where the line
   branches. Branching narrators are prolific and mostly trusted, which biases the comparison against the critics'
   account.

## The diagnosis

Every difference counted the same, but they are not the same.

Real retellings vary at a few positions, choosing among a small stock of interchangeable forms: «بالنية/بالنيات»,
«ينكحها/يتزوجها», «لدنيا/إلى دنيا». Different narrators in different lines make the same choice independently. These
stock alternations blur the lines without pointing to any particular line, which is exactly the round-1 misfit.

The simulator lacked them. It spread changes evenly and made every change unique, so its lines were too easy to tell
apart. Turning its existing knobs (drift, retelling, contamination) did not help, which points to a missing
ingredient rather than a wrong setting.

### Three traditions say the same thing

* Stemmatics. Only differences that are unlikely to arise independently prove common descent. Paul Maas's
  Leitfehler (indicative errors) are errors that several copyists would not easily make independently (polygenesis)
  and that a later copyist would not easily correct. Modern stemmatics (e.g. Trovato) restricts the evidence for
  grouping to significant errors that arise once.
* Phylogenetics. Rate heterogeneity across sites is pervasive. Ignoring it biases inference, and weighting against
  homoplasy improves it (Farris, Goloboff's implied weighting, Le Quesne's compatibility).
* The hadith critics. Differences of wording that keep the meaning were accepted under transmission by meaning.
  Iḍṭirāb is a defect only when the versions are equal in strength and cannot be reconciled or ranked (Ibn Ḥajar).
  What the ʿilal critics weighed were telling differences: an added clause, a different teacher, a swapped companion,
  a misreading.

Round 2 builds the instrument those three traditions describe.

## The task

1. Keep round 1's predictions unchanged.
2. Rebuild the instrument and the simulator so that only differences that tell count as evidence of descent, with
   tellingness measured from the texts alone.
3. Fix the round-1 failures.
4. Add one new classical test.
5. Confirm everything once on a half of the corpus held out from all development.

## Ground rules

1. Round 1 stands. PR 17 is the preregistered record and is not edited. Round 2 is declared in its own documents as
   a second round prompted by round 1's failed checks, and the paper reports both.
2. The predictions do not move. Round 2 scores S, R and C with round 1's predictions and decision rules for Q1–Q6,
   unchanged. Only the instrument, the simulator and the fixes change. New items (Q7 and the slot map) get their own
   predictions, committed before any chain-aware run.
3. Split before anything else.
   * Split the corpus at random by meaning group into a development half and a held-out half, with a seed committed
     first. The sayings of the four gold cases and of report 319 go to the held-out half by rule, so no development
     work can tune to them.
   * Chain-aware work on the development half is allowed while building and tuning. The held-out half is never
     touched by chain-aware code until the single confirmation run.
   * Scored results come from the held-out half. Development-half results are reported as exploratory.
   * Final per-report outputs for the site are computed on all data, after confirmation.
4. Tellingness is measured without the chains: from the texts alone and from book dates, never by asking whether a
   difference fits the chains.
5. Order of commits:
   1. fixes to the text layer;
   2. chain-blind measurements and the new simulator, with its chain-blind fit check;
   3. the round-2 predictions and plan, including the split;
   4. the instrument and the bench gates;
   5. development runs, labelled exploratory;
   6. the frozen code;
   7. the one held-out run;
   8. results;
   9. anything after, labelled post hoc.
6. Neutral words. Commits are authored as Haseeb Chaudhry <haseeb@crescentintel.com>, with no Co-Authored-By or
   session trailers. Open a PR.
7. Compute. Round 1 ran 1,650 worlds (600 main, 50 for the predictive check, 5 × 200 variants) in about 15 hours. It
   ran the variants even after the main check had failed, and those were most of the time. Round 2's world budget,
   fixed in the plan:
   * Chain-blind fit (step 3): simulated texts and text-only summaries only, with no node tests. These worlds are
     cheap; use as many as the fit needs, coarse grid first, refining only near the fit.
   * If the chain-blind check fails, no chain-aware worlds are run at all.
   * Development half: 100 worlds, to see whether the fit holds once chains are involved.
   * Held-out half: 600 main worlds plus 50 for the predictive check, as in round 1. The estimate keeps the nearest
     15%, and fewer worlds would leave intervals too wide to score the predictions.
   * Variants: only if the held-out predictive check passes, at 100 worlds each. They show whether the answer moves,
     not its exact value.

   This runs on the Mac, where round 1 ran and its data already is. Start every long job under `caffeinate -i` so the
   Mac cannot sleep mid-run (round 1 lost nine hours to sleep). Run in parallel and cache every step that does not
   change between worlds. Commit each world's draws before it runs, so a run can be split or resumed without
   changing any world.

## Step 1: fix the text layer

* Compiler notes. Note spans must stop at the note. They must not run into the source's name or the next text.
  Re-parse all 13,199 notes. Add tests on hand-checked notes of each type: «زاد», «غير أنه قال», «لم يذكر», «مثله»,
  «نحوه».
* The cross-family limit. 3a compares each family only with the anchor family. Add comparison between any two
  families in a cluster where Q6 and the gold cases need it.
* Narrator insertions. Make the 3a segments (frame, quoted words, insertion) usable for interpolation: the same words
  inside the quote in some versions and outside it in others.
* Rebuild byte for byte (D158) and keep the determinism test.

## Step 2: measure what varies, from the texts alone

These measurements are the core of round 2 and a result in their own right: a corpus map of how the wording of hadith
varies.

**Positions and slots.** Within each family, for every aligned position, measure:

* how often it varies;
* how many alternatives occur;
* whether it is part of the frame (stable across the family) or a slot (varies).

Report the distribution: what share of positions are slots, and what share of all variation sits in the most variable
positions.

**The stock lexicon.** Collect every alternation, i.e. the set of readings found at one position. Count in how many
unrelated clusters the same alternation recurs. An alternation that recurs across many unrelated sayings is a stock
alternation: free variation, likely to arise independently. Publish the lexicon with its recurrence counts and
meaning-change rates, from the two-family labels where available.

**Compatibility.** Within each family, test every pair of variable positions for compatibility: could both have
arisen once each on a single tree? This is the four-gamete test, and it uses only the texts. Positions that conflict
with many others are likely homoplastic; positions compatible with most others are likely inherited.

**Drift toward the best-known form.** Using book dates only, measure whether later books' versions sit closer to
their family's majority reading than earlier books' versions do. That would be harmonization, a vulgate pull. Report
it by century and collection.

**Tellingness weight.** Each informative reading gets a weight from:

* its class reliability (the bench, as in round 1);
* how often its alternation recurs elsewhere (stock alternations weigh little);
* its compatibility within the family;
* whether it is meaning-changing.

Fix the formula on the bench and the development half, then freeze it. Telling readings are the Leitfehler of this
tradition: added and dropped clauses, rare substitutions, changes of order, misreadings.

## Step 3: a simulator that has slots

Rebuild the world simulator so that:

* each saying's positions vary at rates drawn from a heavy-tailed distribution, with invariant positions;
* variable positions switch among a small set of alternatives drawn from the stock lexicon, and can switch back;
* rare, telling changes happen at measured rates;
* a vulgate pull acts on later books, at the measured strength;
* honest contamination and the five forgery mechanisms remain.

Fit it to chain-blind summaries only: overall disagreement, singletons, the slot distribution, alternation
recurrence, the compatibility spectrum, and the vulgate pull.

**Gate: chain-blind predictive check.** Simulated texts must reproduce every chain-blind summary inside its
predictive range before any chain-aware use of the worlds. If no setting passes, stop and report what the simulator
still lacks. The corpus–worlds comparisons are then not used in round 2 either.

Regenerate the bench with the same slot model.

## Step 4: the instrument and the gates

**The node test.** It is the same as round 1's (permutation within books, same evidence rules, same testable rule),
with readings weighted by tellingness. Keep the round-1 unweighted statistic as a reported variant.

**The credit rule.** A change that enters on a single strand is credited to every narrator on the strand in equal
shares, or by a model that treats the strand as exposure. It is never credited wholly to the branching narrator.
Opportunities are counted on the same footing.

**Gates on the new bench**, at levels fixed in the plan:

1. false positives on honest traditions with slots, at or below nominal, with stock alternations present;
2. power;
3. depth recovery;
4. detection of each forgery type, with mixing reported honestly as before;
5. the honest flag rate;
6. entry spans;
7. fidelity recovery: score Q4 only if the bench correlation between measured and true carefulness reaches the level
   set in the plan (at least 0.5);
8. a new gate: stock alternations alone produce no concordance (polygenesis is not mistaken for descent).

**Instrument check against the compilers' notes.** Re-run after the parsing fix: same pass rule (70% agreement, 30
points above swapped lines), scored on the held-out half.

## Step 5: what is scored

Q1–Q6 use round 1's definitions, predictions and decision rules, on the held-out half, with the telling-weighted
instrument and the slot simulator. The worlds estimate for Q3 is used only if both predictive checks pass: chain-blind
in step 3, and the round-1 summaries on the held-out half.

**Gold cases**, with the expectations corrected and named in the plan:

* «وجعلت تربتها لنا طهورا» enters with Abū Mālik al-Ashjaʿī's line, compared across the companions' reports of the
  saying.
* «أسبغوا الوضوء» is Abū Hurayra's words outside the quote in some lines and inside the Prophet's ﷺ words in others;
  the line where it moves inside is named.
* The end of Ibn Masʿūd's tashahhud moves inside the quote in Zuhayr b. Muʿāwiya's line.
* Report 319 is reported node by node, but not scored. Round 1 showed why: a short saying whose variable places are
  stock alternations.

**Q7 (new): do the narrators known for exact wording vary less?**

The classical sources name men who insisted on reporting the exact words and men who reported by meaning. Among the
successors, Ibn Sīrīn, al-Qāsim b. Muḥammad and Rajāʾ b. Ḥaywa are cited for wording. Al-Ḥasan al-Baṣrī, al-Shaʿbī
and Ibrāhīm al-Nakhaʿī are cited for meaning.

* Build both lists from al-Khaṭīb al-Baghdādī's al-Kifāya, on narrating by wording and by meaning, and from the
  standard biographical works. Quote each attribution with its source.
* Commit the lists before any chain-aware run.
* Measure, per narrator, how much new variation enters at him, in total and at slots, against matched peers by
  generation, region and material.

Predictions:

* C: the wording men introduce materially less variation, and their changes are less often meaning-changing.
* S: no relation, because the biographical reports are later constructions.
* R: no prediction.

This tests the critics' knowledge of how men transmitted, independently of the jarḥ ratings.

**The slot map** (descriptive, with predictions committed first):

* What share of variation is stock?
* How often do stock alternations change the meaning, compared with telling changes?
* How stable is the frame across independent lines?
* How strong is the vulgate pull?

Transmission by meaning predicts a stable frame, with variation concentrated in stock slots that mostly keep the
meaning.

## Step 6: results

`reports/wording_round2.md`:

* the round-2 scores beside round 1's, prediction by prediction;
* the held-out confirmation and the development-half results, labelled;
* the slot map and the stock lexicon;
* Q7;
* the corrected gold cases;
* the instrument check;
* robustness, round 1's list plus unweighted against weighted, and stock threshold variants;
* figures;
* a plain-words section that explains, with report 319 and one telling case, the difference between a stock swap and
  a telling change, and why only the second shows who learned from whom.

Outputs:

* `out/wording2/`: the same tables as round 1, plus `slots.parquet`, `lexicon.parquet` and `compatibility.parquet`;
* updated per-report outputs for the site, on all data, after confirmation;
* DECISIONS entries with alternatives;
* a README section;
* `make wording2`, `make wording2-bench`, `make wording2-worlds`.

## Not in round 2

* The site and the move of heavy data to a Hugging Face dataset (the next PR).
* Ibn Abī Ḥātim's ʿIlal and al-Tirmidhī's «وفي الباب» lists (validation).
* Judging content against the Quran or reason (the essays).

## Done means

* The text-layer fixes are in and the rebuild is reproducible.
* The chain-blind measurements and the slot simulator are fitted, and the simulator's chain-blind check passes, or
  its failure is reported and the worlds are not used.
* The round-2 plan is committed before any held-out run.
* The bench gates are passed, or their failures are reported as round 1 did.
* The held-out run is done once, Q1–Q7, the slot map, gold and the instrument check are reported beside round 1, and
  the plain-words section is written.
* `make ci` passes.
* The PR is open.
