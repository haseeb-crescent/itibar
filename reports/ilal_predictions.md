# Predictions: what each account expects the critics' case files to show

Written and committed before any statistic that sets a critic's verdict against corpus evidence was computed, on
either half. Not edited afterwards: a change made once data is seen is added as a post hoc variant, both versions are
reported, and DECISIONS says why. The brief is [docs/prompts/ilal.md](../docs/prompts/ilal.md), steps 7 and 8. The
settings below are in `config/ilal.yaml` (`tests`, `gates`).

**What was known when this was written.**
- The labels of both model families and the adjudicated set: their counts and agreement (part 1; DECISIONS D192-D207).
  Labels describe the critics' texts only.
- Name resolution (D209) and linking (D210): their rates, and a 50-link gold.
- The mapping (D211-D213): the share of chains placed in a version, tied, `other` or unsettled, by label set.
- While the mapping rules were built, five cases were read end to end: their chains, carriers and placements. These
  were dq:0002, dq:0099, dq:2169, iah:1340 and dt:0069. dq:0002 is in the held-out half; the other four are in the
  development half. For them, the gate count G3 was seen: 259 of 293 chains through a named carrier were placed in
  his version (88%).
- No verdict was compared with the horizon or the later record, in those cases or any other. Every test is also
  reported without the five cases (§10).

## 1. The three accounts

- **S, the skeptic.** The critics' verdicts are coherent among themselves, but they carry no information about
  transmission beyond what the critics could count.
- **R, real transmission recorded by careful counters.** Verdicts track the visible majority of good lines, and
  nothing beyond it.
- **C, the critics' own account.** Verdicts carry knowledge beyond counting, and the critics' stated confidence is
  calibrated.

Two tests are about named scholarly claims and have their own predictions:
- T1: Juynboll against Özkan.
- T2: the early-critics claim against the later rules.

## 2. Definitions fixed here

**2.1 Halves.** The development and held-out halves are drawn by hadith (D192, D210): seed 20261208, prefix "ilal:",
key = the final labels' linked group. Scored results come from the held-out half, run once with frozen code. The
development half is reported as exploratory.

**2.2 Label sets.** The final, adjudicated labels are the headline. Every test is run on the Claude, Codex and final
labels side by side. Each set uses its own names, links and mapping. The halves are the same in every set. Where a
score differs between sets, the report says so plainly.

**2.3 Verdicts tested.** Verdicts by a named critic (`critics` in the config) with confidence firm or leaning. The unit
is one critic's verdict on one dispute. al-Dāraquṭnī's two works, Ibn Abī Ḥātim's father and Abū Zurʿa, and
al-Bukhārī and al-Tirmidhī in al-Tirmidhī's ʿIlal are each one critic, dated by his own death. A verdict *between
versions* is an outcome `prefer` with one preferred version and at least one rejected version, all mapped
(D211). The **compared versions** are the preferred and the rejected ones.

**2.4 Lines.** A version's lines are counted from the chains placed in it (`version` = that version). Ties, `other`,
unsettled chains and book copies (D133) are not counted. Its **horizon lines** h(v) are the vertex-disjoint lines
(`mapping.lines`) of its chains written by the critic's death. Its **new later lines** are
Δ(v) = lines(horizon ∪ later) − lines(horizon). Later chains exclude copies, records that name the critic, chains
with the critic on them, and chains through a carrier the case names (D213). A dispute enters T3 when
Δ(compared) = Σ Δ(v) ≥ 1.

**2.5 Supplemental chains** (D200, D212). They are left out of the baseline; every result that can use them is also
reported with them.

**2.6 Intervals.** 95% percentile bootstraps over hadith (`split_key`), 1,000 resamples, seed 20261208. A dispute's
weight is its Δ(compared) where a statistic pools lines; otherwise each dispute counts once.

## 3. Scoring

These rules are the network's (reports/network_predictions.md §3).
- **Margins.** Shares and differences of shares: 5 percentage points. Spearman's ρ: 0.10.
- **Materially higher / lower.** The point estimate is at least the margin in that direction, and the interval
  excludes zero.
- **No material difference.** The whole interval lies inside ± the margin.
- **Majority / minority.** The interval's lower bound is above 50%, or its upper bound is below 50%.
- Anything else is **unclear**.
- **Too few.** Fewer than 100 disputes or cases. For T4, T5(c) and each calibration class, fewer than 30.

Each prediction is scored `met`, `not met`, `unclear`, `too few`, or `none` where an account makes none. A prediction
with several parts is met only if every part is met, and not met if any part is not met.

## 4. T1: is the critic's pivot the network's common link?

**Unit.** The top-level disputes (those not inside another) of linked cases with a resolved pivot. Each is compared
with the network's common links of its report:
- the companion report (unit K) when the link names a companion, else the meaning group (unit G);
- the `base` variant (oral chains, all narrators);
- `full` (the whole bundle) as a variant.

**Classes, first match wins.**

| class | the pivot is |
|---|---|
| exact | a common link |
| partial | a partial common link (k = 2, the record's `pcl_k2`), not a common link |
| one off | the teacher or student of a common link on some chain through both |
| above | on a chain through a common link, more than one step nearer the companion |
| below | on a chain through a common link, more than one step nearer the books |
| elsewhere | on no chain through a common link |

Reports without a common link are counted apart.

**Predictions.**
- **Juynboll** (the common link is the classical madār): `exact` is a majority. A variant counts `exact` or `partial`
  together.
- **Özkan** (they differ in meaning and use, systematically): `exact` is a minority, and among the pivots `one off`,
  `above` or `below` a common link, `below` and the `one off` students together are a majority. That is, the pivot
  sits where the disagreement is, which is below the common link.

The report describes how they differ, case by case.

## 5. T2: how did they decide?

**Unit.** Verdicts between versions (2.3), with both versions' horizon chains mapped.

**Features of each compared version, at the critic's horizon.**
- **Lines:** h(v).
- **Grade:** the best Taqrīb level among its carriers (resolved, high or medium), else among the pivot's students on
  its horizon chains. Ibn Ḥajar drew on these critics, so this feature is circular and is named so.
- **Special student:** the largest share of the pivot's corpus reports (meaning groups) carried by one of its
  carriers. Al-Ḥāzimī's and Ibn Rajab's tiers are not encoded in the repository, so the brief's fallback is used.
- **Well-trodden:** its route's first man is the pivot's most frequent teacher across the corpus.
- **City:** a carrier shares the pivot's first-listed residence (`iqama`).
- **Form:** the version's form (raised, stopped, connected, disconnected, extra narrator).

**Descriptive** (no score):
- how often the verdict picks the version with more horizon lines, the best-graded carrier, the special student,
  the unfamiliar route, or the pivot's townsman, each where the versions differ on that feature;
- a logistic model on the paired differences (preferred minus rejected, in random order), reported as its 5-fold
  cross-validated accuracy against 50%, folds by hadith;
- the residual: verdicts no feature favours, which are the critics' indicators (qarāʾin).

**Scored: the early critics against the later rules.**

*The set.* Disputes in which one compared version *adds* and the other does not:
- it raises the report (raised against stopped at a companion or successor);
- it connects it (connected against disconnected);
- or it adds a narrator (`extra_narrator`).

Every resolved carrier of the adding version must be trustworthy (Taqrīb level 1-3), and at least one must be
resolved. The adding version is **accepted** when it is preferred or the outcome is `both`, and **rejected** when it
is rejected. Both confidence levels count.

*The predictions.*
- **Later rules** (ziyādat al-thiqa maqbūla): acceptance is a majority.
- **Early critics:** acceptance is a minority. It also depends on number and special students. Acceptance is
  materially higher where the adding version had at least as many horizon lines as the other than where it had
  fewer. It is also materially higher where the adding version's carrier is the special student (the larger share)
  than where he is not.

## 6. T3: does the later record side with the verdicts? (headline)

**Quantities, pooled over a set D of verdicts between versions.**
- **Agreement:** A(D) = Σ Δ(preferred) / Σ Δ(compared). This is the share of new later lines that carry the
  preferred version.
- **Persistence:** E(D) = Σ Δ(compared) · s / Σ Δ(compared). Here s = (h(preferred) + ½) / (h(compared) + 1) is the
  preferred version's smoothed share at the horizon. It is what the later record would show if it simply continued
  the split at the horizon.
- **Shift:** A − E.
- **Against the majority:** D_am = the verdicts whose preferred version had fewer horizon lines than the other
  compared versions together, h(preferred) < h(compared) − h(preferred).
- **Placebo:** the same verdicts with the preferred label drawn at random among the compared versions, with the same
  selection rule (a random label is "against the majority" when its version was the minority), the same cases and
  the same evidence. Its shift is computed exactly, as the expectation over the random labels.
- **Excess:** the shift on D_am minus the placebo's shift. It is bootstrapped by hadith together with the placebo.
- **Calibration:** for each confidence class, the shift minus the placebo's shift over all of the class's verdicts
  (no selection). Declining verdicts almost never name a preferred version (24 verdicts in the final labels), so
  `declines` is described and not scored. The gradient is scored as firm against leaning.

**Predictions.**

| account | against the majority | calibration | where the verdict followed the majority |
|---|---|---|---|
| S | no material excess | no material difference, firm against leaning | none |
| R | no material excess | none | A is a majority |
| C | materially positive excess | firm materially above leaning | none |

**Described with intervals, not scored.**
- **By defect type:** raised/stopped (`raf_waqf`), connected/disconnected (`wasl_irsal`), other teacher, extra
  narrator, and the `well_trodden` reason.
- **By chapter:** law against the rest (`structure.law_chapters` on the report's level-1 chapter;
  `law_chapters_narrow` as a variant). This covers the calibration and the excess.
- **Overall agreement:** A against E over all firm verdicts.

## 7. T4: do our tools see the wording defects the critics named?

**Unit.** Verdicts with `concerns_words` whose named words give at least one phrase of 2 or more tokens (comparison
spelling) that occurs in a text of the linked group.

**Placebo phrases.** 10 per named phrase. Each has the same number of tokens and is drawn from the same group's
texts. Its rarest token falls in the same corpus document-frequency quartile as the named phrase's rarest token.

**Checks.**
- **(a)** The phrase occurs in some of the group's full texts (3a `kind` full) and not in others.
- **(b)** It enters on a line the critic names. For some 3b site whose reading lies inside the phrase in a text that
  holds it, the reading's entry node is one of:
  - the verdict's blamed narrator;
  - a carrier the case names;
  - the dispute's pivot.
  Text attribution follows D132; the `alt_chains` rule is a variant.
- **(c) Idrāj:** the phrase is inside the Prophet's quoted speech in one text and outside it, in the frame, in
  another (3a segments).
- **(d) Taṣḥīf:** a second form the critic names, or a form with the same letter skeleton, occurs in the group's
  texts or chains.

**Pass bar.** (b)'s hit rate is at least 30%, and at least 10 points above the placebo's, with the difference's
interval excluding zero.

**Predictions.**
- **C:** (a) and (b) are each materially above the placebo, and (b) meets the pass bar.
- **S:** (b) shows no material difference from the placebo.
- **R:** none.

(c) and (d) are too rare to score (43 and 10 verdicts in the final labels) and are described. The report also
describes how often our flags fire where the critics flagged nothing: the 3b entry sites per report in linked reports
without a wording verdict.

## 8. T5, T6 and T7

**T5. The critics against each other.**
- **(a)** Abū Ḥātim against Abū Zurʿa on the disputes both answered in Ibn Abī Ḥātim's ʿIlal: agreement on the
  preferred version, and Cohen's κ.
- **(b)** The same report and pivot judged in two works (for example Ibn Abī Ḥātim against al-Dāraquṭnī, or
  al-Bukhārī in al-Tirmidhī's ʿIlal against the others). They agree when the chains placed in one work's preferred
  version fall mostly (more than half) in the other's preferred version. Later critics read earlier ones, and the
  report says so.
- **(c) Scored:** al-Dāraquṭnī's Tatabbuʿ against the version in the Ṣaḥīḥ. This is T3's shift and placebo over all
  the Tatabbuʿ's verdicts between versions, on evidence written after 385. It is reported as evidence on each side.
  - S and R: no material excess.
  - C: materially positive excess.
- **(d)** Coherence: per narrator, the number of verdicts that blame him against his Taqrīb level (Spearman's ρ).
  This is two instruments of one tradition agreeing, not proof.

(a), (b) and (d) are descriptive.

**T6. Trusted against distrusted lines, in trees of the same shape** (3b round 2; both halves already used, so
exploratory).
- **Data:** 3b round 2's testable companion nodes. Each report is classed by 3b's `top_class`, trusted against
  distrusted.
- **Strata:**
  - branches: 2, 3, 4-5, 6+;
  - versions: 2-3, 4-7, 8-15, 16+;
  - testable depth: 0, 1, 2, 3+;
  - compilers: 1-2, 3-5, 6-10, 11+.
- **Statistic:** the pass-share difference, distrusted minus trusted, within strata. It is weighted to the distrusted
  nodes' strata and bootstrapped over reports. The unstratified 9.6 points are reproduced first.
- **Predictions:**
  - R: no material difference;
  - C: distrusted materially lower;
  - S: none.

  The scores are labelled exploratory.

**T7. The replication set.** Published single-hadith isnād and isnād-cum-matn studies. Each study's structural
conclusions are encoded with page references before our tools are run on those hadith:
- the common link or hub;
- which branches it judges independent;
- where the wording changed;
- its dating.

Agreement is reported per kind of conclusion, and only on structure, never on verdicts about authenticity. Studies
not openly available are listed as waiting, with the PDFs Haseeb must supply. No predictions.

## 9. Placebos and gates (step 8; on the development half, before the held-out run)

- **G1, T3's placebo.**
  - Run: 200 runs on the development half, each with the preferred label drawn at random among the compared versions,
    and the against-majority excess (§6) computed with a 200-resample bootstrap.
  - "Counted as insight" means the excess is materially positive.
  - Passes if at most 10% of runs are counted as insight.
- **G2, T4's placebo phrases.** Their (b) hit rate on the development half is at most 20%.
- **G3, the mapping.**
  - Measure: among chains through a carrier the critic names for one version (D211's gate set) that are placed (a
    version or a tie), the share placed in his version, alone or in a tie that includes it.
  - Bar: at least 70%, on at least 100 chains in 30 disputes.
  - Also reported: the strict share (his version alone), by work.

**If a gate fails, it is reported, as 3b did, and only what the gates allow is scored.**
- G1 fails: T3's against-majority excess and T5(c) are described, not scored.
- G2 fails: T4 is described, not scored.
- G3 fails: T2's scored part, T3 and T5(c) are described, not scored.

## 10. Robustness (every scored test, held-out half)

- firm verdicts only;
- each work alone;
- each critic alone;
- the citation and named-route exclusions off (copies always excluded);
- raw chains instead of lines;
- the `alt_chains` attribution (T4);
- the three label sets;
- law against the rest, and the narrow law set (T3);
- with the supplemental chains;
- without the five cases read while the mapping was built (see "What was known");
- T1 with the `full` common links and with `partial` counted as `exact`.

A variant is reported beside the headline and never replaces it.

## 11. What these tests cannot show

"Later" means written down after the critic died, in books sampled independently of his. It does not mean unknown to
him: a critic who memorised vast numbers of routes may have known some of them. So T3 asks whether the written record
lines up with his verdict, not whether he foresaw it. When later evidence leans away from a verdict, the report says
"later evidence leans the other way". The Ṣaḥīḥ's version is called "the version in the Ṣaḥīḥ". Grades (T2, T5(d))
come from a tradition that drew on these critics. Agreement between them is coherence, not independent proof.
