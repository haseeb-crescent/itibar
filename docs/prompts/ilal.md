# itibar validation: the critics' case files

## The task in one sentence

Turn the classical critics' written case files (the books of ʿilal) into a structured answer key. Then test four things:

* whether their judgments track what the transmission record shows;
* whether their judgments hold on evidence written down after they died;
* whether their stated confidence matches how often they turn out right;
* whether our own tools see the defects they named.

## Context

itibar (github.com/haseeb-crescent/itibar) is an open-source, corpus-scale study of hadith transmission: an open dataset, a queryable site and a paper.

* The network: every recorded chain of a report merged into one graph.
* The text layer (3a): every recorded text tied to its chain.
* The wording tests (3b, two rounds): does the wording follow the chains?

The machinery is neutral and issues no verdicts.
The paper asks three questions:

1. Are the chains a record of real transmission? Largely answered by the network and 3b:
   * The wording follows the chains far above chance (about 51% of testable nodes at the companion, against about 5% by chance), confirmed on a held-out half.
   * About a third of checkable reports are verified back to the companion, about a century before the first surviving book.
   * Companions' versions are mostly independent.
2. Did the critics' judgments track something real? This is the least answered, and it is the paper's frame. Wael Hallaq argued that the authenticity debate is a pseudo-problem: the tradition graded its own certainty, and most hadith were only ever claimed to give probable knowledge. The question that follows is whether that grading was calibrated. 3b left only hints:
   * lines with a distrusted narrator sort less cleanly (56.4% against 46.8%), not yet separable from tree shape;
   * narrators named in the classical chapters on exact wording vary about 15% less than their peers.
   The simulator failed twice. The check against the compilers' own notes failed twice (30% against a 70% bar). Narrator-level fidelity cannot be measured reliably (bench recovery ρ 0.37 against 0.50 required). The paper needs external checks, and this bucket provides them.
3. What grew over time? That is the next bucket (successors' and companions' sayings, and Schacht's backward growth), which builds on this one.

## The hadith science, from first principles

Build the work on this understanding, and quote the classical sources for it in the report: Ibn al-Ṣalāḥ's Muqaddima, Ibn Rajab's Sharḥ ʿIlal al-Tirmidhī, and Ibn Ḥajar's al-Nukat and Nuzhat al-naẓar, each quoted from the text with a citation.

**What an ʿilla is.** In Ibn al-Ṣalāḥ's definition, an ʿilla is a hidden, subtle cause that damages a hadith whose surface looks sound. It is found by gathering every route of the hadith, and noticing where a narrator stands alone (tafarrud) or where others contradict him (mukhālafa), together with indicators (qarāʾin). The early critics' maxim, attributed to ʿAlī b. al-Madīnī, is that if the routes of a topic are not gathered, its error does not show. This is exactly what itibar's network does.

**What the disagreements are.** An ʿilal case almost always turns on a pivot narrator (the madār) whose students disagree about how he narrated a hadith. The common kinds of disagreement:

In the chain:

* rafʿ / waqf: one student raises it to the Prophet ﷺ, another stops it at the companion;
* waṣl / irsāl: one connects it through a companion, another has the successor quote the Prophet directly;
* a different teacher or companion named above the pivot;
* an extra narrator inserted (al-mazīd fī muttaṣil al-asānīd).

In the text:

* ziyāda: an added phrase;
* idrāj: a narrator's own words merged into the Prophet's speech;
* iḍṭirāb: versions of equal strength that cannot be reconciled or ranked;
* taṣḥīf: a misread or misdotted word;
* qalb: an inversion;
* a text judged munkar (objectionable) by its content.

**How the critics decided (tarjīḥ).** The classical sources name these grounds:

* number: the version most students carry;
* precision: the more accurate memorizers;
* closeness to the pivot: his special, long-attached students. Al-Ḥāzimī, and Ibn Rajab after him, rank the students of major narrators such as al-Zuhrī and Nāfiʿ into tiers.
* the well-trodden path (sulūk al-jādda): an error tends to slide toward the familiar chain, so an unusual route can be the more likely correct one. This is the chain-level form of a textual critic's "prefer the harder reading".
* the narrator's known habits: for example, a man known to raise reports to the Prophet.
* the townsmen: a narrator's own city knows his hadith best.
* a written book against memory.
* the content of the text.

The critics also allowed that a pivot may have narrated both ways. Sometimes they declined to decide.

**A live debate this can test.** Modern scholarship (notably Ḥamza al-Malībārī's comparison of the early and later critics) argues two things:

* the early critics (al-Bukhārī, Abū Zurʿa, Abū Ḥātim, al-Dāraquṭnī) judged case by case from indicators;
* later scholars applied general rules, such as "an addition by a trustworthy narrator is accepted" or "a connected version beats a disconnected one if its narrator is trustworthy".

Whether the early critics followed simple rules, and which ones, has never been measured.

**The critics graded their own confidence.** Their verdict words run from firm to tentative:

* firm: «الصحيح», «الصواب», «المحفوظ», «هذا خطأ», «وهم», «باطل»;
* leaning: «أشبه», «يشبه أن يكون», «أقرب»;
* declining to decide: «لا أدري», «لا أعلم», «يحتمل».

This is the calibration question in miniature. If their firm verdicts hold up more often than their tentative ones, they knew how much they knew.

**How this maps onto itibar:**

* the pivot (madār) ↔ the common link and the network's branches;
* a version ↔ a route signature above the pivot plus its form (raised, stopped, connected, disconnected);
* what the critic could see ↔ chains in books written before he died;
* evidence written down after he died ↔ chains first recorded in later books;
* text defects ↔ the 3a sites and readings, the narrator-insertion segments, and the 3b entry spans and mismatch flags.

## Sources

1. Ibn Abī Ḥātim, ʿIlal al-ḥadīth. The questions he put to his father Abū Ḥātim (d. 277) and to Abū Zurʿa (d. 264), who often answered separately. It runs to some 2,800 cases, arranged by legal topic.
2. al-Tirmidhī, al-ʿIlal al-kabīr. Mostly al-Tirmidhī (d. 279) asking al-Bukhārī (d. 256): «سألت محمدا».
3. al-Dāraquṭnī (d. 385), al-ʿIlal al-wārida fī al-aḥādīth al-nabawiyya. Dictated in answer to al-Barqānī's questions and arranged by companion. Its typical formula: «يرويه فلان، واختلف عنه؛ فرواه … وخالفه … والصحيح …».
4. al-Dāraquṭnī, al-Ilzāmāt wa-l-tatabbuʿ. His critique of reports in the two Ṣaḥīḥs. Here, the version the Ṣaḥīḥ chose is the other side.
5. The pilot, already parsed in the corpus (`out/verdicts.parquet`): al-Tirmidhī's «أصح» (73) and al-Nasāʾī's «خطأ» (93). Add any other comparative chain verdicts in the corpus's own comments, such as al-Dāraquṭnī's Sunan and al-Bayhaqī.
6. Ibn Rajab's and al-Ḥāzimī's tiers of students for the pivots they cover.

First, inventory:

* Check whether these works are among the corpus's 27 hadith-science books. Use the corpus copy if it is there.
* Otherwise fetch them through the Shamela public MCP server, as `itibar.lists` does, and commit the fetched text under `ilal/source/`.
* Record the edition, the Shamela book id and the page of every case.
* Count the cases in each work.

## Ground rules

1. Predictions first. Each scored test gets predictions from the three accounts, with their margins and decision rules. They are committed before any statistic that sets a verdict against corpus evidence is computed. For the critics:
   * S, the skeptic: the critics' verdicts are coherent among themselves but carry no information about transmission beyond what they could count.
   * R, real transmission recorded by careful counters: verdicts track the visible majority of good lines, and nothing beyond it.
   * C, the critics' own account: verdicts carry knowledge beyond counting, and their stated confidence is calibrated.
   Tests about scholarly claims have their own named predictions: Juynboll against Özkan (T1); the early-critics claim against the later rules (T2).
2. Split. Split the cases at random, by hadith, into a development half and a held-out half, with the seed committed first. Rules and code are tuned on the development half. The held-out half is run once, after the code is frozen. Scored results come from the held-out half.
3. Labels before evidence. Reading the cases (steps 2–3) uses only the ʿilal texts. Nothing about the corpus may influence a label.
4. Neutral words. When later evidence leans away from a verdict, write "later evidence leans the other way", never "the critic was wrong". Name the Ṣaḥīḥ's version as "the version in the Ṣaḥīḥ". Every claim quotes its source span.
5. Order of commits:
   1. fetched sources;
   2. segmentation;
   3. labelling contract;
   4. Claude labels;
   5. Codex labels (separate PR);
   6. adjudicated labels (separate session);
   7. name resolution and linking;
   8. chain-to-version mapping;
   9. predictions, plan and placebo gates;
   10. development runs, labelled exploratory;
   11. frozen code;
   12. one held-out run;
   13. results;
   14. anything after, labelled post hoc.
6. Commits are authored as Haseeb Chaudhry <haseeb@crescentintel.com>, with no Co-Authored-By or session trailers. Open a PR.

## Step 1: segment the cases

Split each work into cases deterministically, using:

* the editors' numbering;
* «وسألت أبي», «وسألت أبا زرعة», «سألت محمدا», «وسئل عن حديث».

Keep each case's full text and its page. Add tests on hand-checked boundaries for every work.

## Step 2: read every case, in both model families

Reading a case is interpretation, so it follows the two-family protocol:

* Claude labels every case in this session.
* Codex labels every case separately, from the same prompt.
* A separate, fresh Claude session compares the two and adjudicates.

Fix the labelling contract (`config/ilal.yaml`, `labels/ilal/contract.md`) before any labelling. Every field that names something quotes a span that is an exact substring of the case, and the gate rejects any label that fails this.

For each case:

* who answers and who asks;
* the hadith: companion, opening words or summary (quoted), topic;
* the pivot, if named (quoted);
* the versions: for each one,
  * its carriers (the narrators said to narrate it this way, quoted);
  * the route above the pivot (quoted names);
  * its form: raised / stopped at a companion / stopped at a successor / connected / disconnected / extra narrator / other;
  * any stated difference of wording (quoted).
* the verdict:
  * which version(s) are preferred, which rejected, both possible, unresolvable (iḍṭirāb), or no verdict;
  * the verdict words (quoted);
  * their confidence class: firm / leaning / declines. Fix the word lists in config, with quotes.
* reasons given, quoted and classed: number, precision, special students, well-trodden path, the narrator's habit, townsmen, book against memory, content, other;
* the narrator(s) blamed, quoted;
* defect type(s);
* wording criticism: whether the verdict concerns the words themselves (idrāj, an addition, a munkar text, a misreading), and which words (quoted).

Build the deterministic parts first: segmentation, verdict-word detection, and quote checking. Models fill in the structure. Measure agreement field by field, with κ where it applies.

Gold: about 60 cases spread across the works and defect types. The adjudicating session checks them against the text, and Haseeb spot-checks 15.

**Stop point 1.** After the Claude labels are committed, write:

* `prompts/ilal_labels_codex.md`: the same contract and instructions, with the input package and the output path `labels/ilal/codex/`;
* `prompts/ilal_adjudicate.md`: for the fresh Claude session that compares the two label sets, resolves every disagreement with a quoted reason, writes `labels/ilal/final/` and reports agreement.

Then stop, and tell Haseeb what to run. Resume when the adjudicated labels are on main.

## Step 3: resolve the names

Resolve every quoted narrator against the narrator table, constrained by:

* the case's companion;
* the pivot's teachers and students in the network;
* generation and death years.

Keep every unresolved name as text, with the reason. Report the resolution rate by work and by role (pivot, carrier, blamed).

## Step 4: link each case to the corpus

* Find the report (meaning group and companion) each case is about, from the companion, the pivot, the carriers and the opening words (3a's text matching).
* Give each link a confidence and the evidence for it.
* Gold: 50 hand-checked links.
* Report the link rate by work, and what failed to link and why.

## Step 5: map corpus chains onto the critic's versions

* For each linked case, assign every corpus chain that passes through the pivot to one of the critic's versions, by its route above the pivot and its form, or to "other".
* Chains carrying companions' sayings are mostly unparsed in the source. Use `out/chains_extra.parquet` from the parallel audit PR (the Codex session), merged before this step. If it is not on main yet, stop and say so.
* Count independent lines per version, not raw chains, using the network's definitions.
* Book copies (D133) never count as new lines.

## Step 6: what each critic could see, and what came after

For each case and each critic:

* horizon: chains in books whose first-written date falls before the critic's death;
* later evidence: chains first recorded in books after his death, excluding:
  * copies of earlier books;
  * records whose compiler quotes or names that critic (a later compiler may have chosen which version to record because of the verdict);
  * routes the case itself names.

Be honest about what "later" means. A critic who memorized vast numbers of routes may have known some of them. So this tests whether the written record, sampled independently of his book and after his death, lines up with his verdict. It does not test foresight. Write it that way.

## Step 7: the tests

**T1. Is the critic's pivot the network's common link?**

* For every case where al-Dāraquṭnī (or another critic) names a pivot, compare it with the report's common link and partial common links: exact; one generation off; on the single strand above or below; elsewhere.
* Juynboll treated his common link as the classical madār. Özkan (Islamic Law and Society, 2004) argued they differ in meaning and use.
* Predictions: Juynboll: they coincide in most cases. Özkan: they differ materially, and systematically. Commit the thresholds.
* Describe how they differ. For example, the pivot is where the disagreement is, which can sit below a common link.

**T2. How did they decide?**

For every case with a firm or leaning verdict between versions, measure at the critic's horizon, for each version:

* its independent lines;
* its carriers' grades (Taqrīb levels: name the circularity, since Ibn Ḥajar drew on these critics);
* its special-student status (al-Ḥāzimī's and Ibn Rajab's tiers where they exist, otherwise the share of the pivot's reports each student carries);
* whether its route is the carrier's or the pivot's most familiar route (the well-trodden path);
* whether it is from the pivot's city;
* its form.

Then report:

* how often the verdict picks the majority of good lines, the best-graded carriers, the special students, or the unfamiliar route;
* how much a simple model on these features explains, and the residual: the cases no rule explains (the indicators).

Scored (early critics against later rules): when a trustworthy narrator's version adds something (raises it, connects it, adds a narrator) and others do not:

* the later rule predicts acceptance in most cases;
* the early-critics claim predicts a materially lower acceptance rate that depends on number and special students.

Commit the thresholds.

**T3. Does the later record side with the verdicts?** This is the headline test.

* Agreement: among firm verdicts, the share of new independent lines in the later evidence that carry the preferred version, against the share expected if the later record simply continued the split at the horizon (persistence).
* Against the majority: the sharpest cases are where the critic preferred the version that was the minority at his horizon. With no insight, the later record keeps the old majority. With insight, it leans toward his choice.
* Regression to the mean is the trap here: picking cases where a version was a minority guarantees some drift toward it by chance. The baseline is a placebo:
  * the same selection with the preferred label assigned at random among the versions;
  * run on the same cases and the same evidence;
  * the excess shift is observed minus placebo.
* Calibration: agreement by stated confidence (firm, leaning, declines), and by defect type (raised/stopped, connected/disconnected, other teacher, well-trodden path).
* Predictions:
  * S: no excess over the placebo, and no gradient by confidence.
  * R: agreement where verdicts followed the majority; no excess in the against-majority cases.
  * C: a material excess in the against-majority cases, and agreement falling from firm to leaning to declines.
  Margins are set in the plan.

**T4. Do our tools see the wording defects the critics named?**

For every verdict about the words:

* (a) the named words occur in some versions and not in others;
* (b) they enter on the line the critic names (3b entry spans);
* (c) for idrāj: inside the Prophet's quoted speech on the named line and outside it elsewhere (the 3a segments);
* (d) for taṣḥīf: a spelling or dotting variant at that place.

Baseline: placebo words of the same length and frequency, in the same reports.

This is the instrument check that replaces the failed check against the compilers' notes. Commit its pass bar (hit rate, and points above placebo) with the plan.

* Predictions: C: well above placebo. S: no better than placebo.
* Also describe how often our flags fire where the critics flagged nothing in the same reports.

**T5. The critics against each other** (descriptive, plus one scored part):

* (a) Abū Ḥātim against Abū Zurʿa on the cases both answered: agreement and κ. They were contemporaries, nearly independent.
* (b) The same hadith judged in two works: for example Ibn Abī Ḥātim against al-Dāraquṭnī, or al-Bukhārī in al-Tirmidhī's ʿIlal against the others. Report agreement, and say plainly that later critics read earlier ones.
* (c) Scored: al-Dāraquṭnī's Tatabbuʿ against the version in the Ṣaḥīḥ. Run T3's procedure on evidence recorded after 385, reported as evidence on each side.
* (d) Coherence: how often each narrator is blamed in the ʿilal, set against his rating. This is coherence between two instruments of the same tradition, not proof.

**T6. Trusted against distrusted lines, in trees of the same shape** (from 3b round 2, exploratory, since both halves have already been used):

* Compare the node pass share for nodes with all-trusted branches against nodes with a distrusted branch, only within strata of the same number of branches, versions, depth and book spread.
* Report whether the 9.6-point gap survives.

**T7. The replication set: published hand studies.**

* Compile every published single-hadith isnād or isnād-cum-matn study you can find. Start from Motzki's survey "Dating Muslim Traditions" (Arabica 2005) and later surveys. Include at least:
  * Motzki on Nāfiʿ and the zakāt al-fiṭr hadith (Analysing Muslim Traditions, 2010), and on the killing of Ibn Abī l-Ḥuqayq;
  * Schoeler on the ifk and on the first revelation;
  * Görke (with Schoeler) on ʿUrwa, including al-Ḥudaybiya;
  * Joshua Little on ʿĀʾisha's marital age (Oxford DPhil, 2022);
  * Pavlovitch on kalāla;
  * Juynboll's common-link claims (Encyclopedia of Canonical Ḥadīth) where available.
* Record what is openly available. List the PDFs Haseeb must supply, and stop for those only.
* Encode each study's structural conclusions, quoted with page references: which narrator is the common link or hub; which branches it judges independent; where it locates changes of wording; its dating.
* Commit the encodings before running our tools on those hadith.
* Report agreement per kind of conclusion. Compare structure, never the verdicts on authenticity, which the scholars dispute among themselves.

## Step 8: placebos and gates

Before the held-out run, show on the development half that:

* T3's random-label placebo gives a shift that the test does not count as insight;
* T4's placebo words give the expected low hit rate;
* the version mapping (step 5) puts the chains the critic himself names into the versions he assigns them to, at a rate set in the plan.

If a gate fails, report it, as 3b did, and score only what the gates allow.

## Step 9: results

`reports/ilal.md`:

* an inventory of the sources and the labels, with agreement between the two families and the gold;
* name resolution and linking;
* T1–T7 with their predictions, scores and intervals;
* the development half, labelled exploratory;
* robustness:
  * firm verdicts only;
  * each work alone;
  * each critic alone;
  * the copy and citation exclusions on and off;
  * lines against raw chains;
  * the alternative text-attribution rule;
* figures:
  * the pivot against the common link;
  * the decision grounds;
  * the against-majority shift beside its placebo;
  * the calibration curve: stated confidence against later agreement;
  * detector hit rates by defect type;
* three to five cases shown end to end: the critic's words, the versions, our tree, the later evidence and the text. Include at least one where the later record leans with an against-majority verdict, if there is one, and one where it leans the other way.
* a plain-words section, written so a reader with no statistics follows it. It should cover what an ʿilal case is, what was tested, what was found and what it cannot show, worked through one real case.

Outputs:

* `out/ilal/`: `cases`, `versions`, `verdicts`, `names`, `links`, `version_chains`, `tests`;
* DECISIONS entries with the alternatives considered;
* a README section;
* `make ilal-fetch`, `make ilal`;
* tests on the fixture so `make ci` runs it.

## Why this matters for the paper

This bucket gives the paper's second question its most direct test, and it gives the reconstructionist frame something solid to stand on, whichever way it comes out.

* If the critics' verdicts hold up on the later record, and their firm verdicts hold up more often than their tentative ones: the classical method was a working instrument that knew its own limits. Its grades are best read as calibrated probabilities with measurable accuracy, neither infallible nor empty. That is Hallaq's argument, made empirical.
* If they don't: the paper says so, and says where. A reconstruction needs to know the limits of the classical instrument as much as its strengths.

The machinery reports. The essays argue.

## Not in this bucket

* The audit against al-Mizzī and the chains for unparsed records (the parallel Codex PR).
* Successors' and companions' sayings as a subject, and Schacht's backward growth (next bucket).
* The site.

## Done means

* The sources are fetched and segmented.
* Both families' labels are in, adjudicated, with agreement and gold reported.
* Names are resolved, cases linked, and chains mapped onto versions.
* Predictions, plan and gates are committed before the held-out run.
* The held-out run is done once.
* T1–T7 are reported with the cases and the plain-words section.
* `make ci` passes.
* The PR is open.
