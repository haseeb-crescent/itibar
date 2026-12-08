# Predictions and analysis plan: what the words say about the chains (3b)

Written and committed before any code that sets wording against chains has run on the corpus, and not edited
afterwards. The results commit comes later in git history (`reports/wording.md`). If a definition here has to change
once the data is seen, the new one is added as a post hoc variant, both are reported, and DECISIONS says why. The
brief is [docs/prompts/wording.md](../docs/prompts/wording.md).

**What was known when this was written.** Nothing on real data has compared wording with chains. Known were 3a's
chain-blind numbers (`reports/text.md`), the bench and its scores, the meaning labels, the network's results
(`reports/network.md`), and one chain-blind count made for this plan, which reads chains and cluster membership (words
alone) but compares no wording:

- Under the material rules of §2, 115,759 (report, narrator) nodes in 30,674 reports have two or more student branches
  carrying independent versions. 53,134 have a within-branch pair from different compilers.
- 17,018 nodes in 8,491 reports are testable under the rule of §3.1 (3,620 of them at the companion). 4,078 reports
  have two or more. By position against the network's common link: 11,569 below, 5,266 at, 130 above, 53 in reports
  without one. Testable depth (0 = the companion): 3,620 / 1,237 / 1,785 / 1,247 / 477 / 125 at 0 / 1 / 2 / 3 / 4 / 5+.
- Nodes "above the common link" are rare because the network's common link is the companion in about half of the
  reports (`reports/common_links.md`). **So the question at companion-level branching is asked of the companion node
  itself, whatever the common link is**, and "above the common link" is reported, not scored.

## 1. The three accounts

- **S, the skeptic.** Schacht: isnāds grow backwards and spread; the first considerable body of legal traditions dates
  from the middle of the 2nd century. Juynboll: the common link originated the text; strands that dive around him and
  spreading routes are later. Two readings below the common link: **S-J** (Juynboll) accepts real transmission below
  the common link; **S-C** (Cook's stronger form) expects the spread of isnāds to blur even that.
- **R, real transmission, progressively recorded** (Motzki, Schoeler, Görke): chains record real transmission, written
  down over time, with ordinary error.
- **C, the classical critics:** transmission is real; a fringe of weak and lying narrators produced borrowed and
  invented routes and changed texts; the critics' ratings identify that fringe. Their method is the comparison of a
  teacher's students' versions (iʿtibār, Muslim's *Tamyīz*, the ʿilal books).

## 2. Material and definitions fixed here

**2.1 Reports and versions.** A report is a text cluster × named companion (`out/units.parquet`); reports of
companion `none` or `unnamed` are left out and counted. A version is evidence where it has words of its own or
asserted ones:
- `full` and `partial` versions: their own text (a partial version has readings only where it is covered).
- `same_as` and `same_except` versions carry their target's readings as the sites give them (`coverage =
  asserted`), flagged as the compiler's assertion. Primary: included in node tests, never flagged as a mismatch
  themselves (their words are not their own). Variant: left out.
- `similar_to`, `similar_except` and `no_text` versions carry nothing.
- A book copy (`copy_of` set) is its original, not new evidence: left out (variant: kept as a version of its own).
- Attribution: a single chain, or the designated one; a `meeting` version is evidence only at the nodes above its
  meeting narrator (its branch there is the next narrator on the shared stretch); `no_common` and `no_chain` versions
  are not evidence. Variant: "the last chain owns the text" (`alt_chains`) at every node.

**2.2 Paths and nodes.** A version's path runs from the companion down its chain to the last narrator before the
compiler (the compiler is dropped where he sits at position 0). A gap or an unnamed narrator (ids 30000–30002, 1131)
is unique to its chain, so no two chains meet at one. A **node** is a report and a path prefix from the companion: a
narrator in one line. A narrator who heard a report from two teachers is two nodes. At each node on its path, a
version's **branch** is the next narrator on its path, or its compiler at the path's last narrator. The **compiler** is
the book's compiler (`texts.compiler`, else the book). Two versions with one compiler are never a pair in any
statistic. A version's weight at a node is (1/k for a version reaching k companions) ÷ (its compiler's number of
versions at the node), so no compiler counts for more than one version at a node, whichever branches it uses.

**2.3 Textual evidence.**
- *Family*: 3a's text family inside the cluster (`coverage.parquet`), from words alone.
- *Characters*: at a family-level site, any reading other than that family's most common one in the report, held by
  two or more versions from two or more compilers and absent (another reading, covered) from two or more versions
  from two or more compilers. `cut`, `fragment`, `divergent` and `lacuna` are missing data. A character has its
  reading's class and the class weight *w(class)*: the class's inheritance reliability measured on the bench (the
  share of planted changes of that class that stay clean, §6). Variant: all weights 1.
- *Pair similarity* s(u, v): 0 if u and v are in different families; otherwise 0.5 + 0.5·A, where A is the weighted
  share of agreement on the characters both cover (A = 0.5 when they share none). Family first, readings second: a
  pair in one family always scores above a pair across families.
- *Across families* (Q6 only): characters on the cluster-level sites (`level = cluster`), defined in the same way
  among a cluster's versions; a pair in different families then scores 0.25·A on them. This is weak evidence (3a
  recovers 39% of changes that set families apart, and compares every family with the anchor only).

**2.4 Narrator attributes.** Generation: the source's ṭabaqa (1 = companions); depth: position on the path (0 = the
companion). Date: `death_year`. Rating: Taqrīb level 1–12; **trusted** 1–3, **middle** 4–7, **distrusted** 8–12 or
undescribed (the network's definitions; variant: trusted 1–4). A version's **carrier class** is the class of the
weakest narrator on its path below the companion (an unknown counts as distrusted). Honesty terms (in `rank`): كذاب،
وضاع، متروك، متهم. Precision terms: يهم، أوهام، سيء/سيئ الحفظ، اختلط, or `has_ikhtilat`. Region: `iqama` (D113).
Topic: law against the rest (the network's P1 definition). Period: the century of the version's chain's first-written
date (`network/chains.parquet`). Collection: the book.

**2.5 Position against the common link.** The network's common links of the companion's report (unit K, variant
base): a node is *at* one if its narrator is one, *below* if one lies above it on its path, *above* if one lies below it
on a path through it, *off* if its report has none on its paths.

## 3. The tests

**3.1 The node test (Q1).** At a node with two or more branches:
- T = (weighted mean s over within-branch pairs) − (weighted mean s over across-branch pairs), pairs from different
  compilers, pair weight the product of the two versions' weights.
- Null: branch labels permuted within strata, keeping each stratum's branch sizes. A compiler with two or more versions
  at the node is a stratum of its own (same-book harmonisation cannot pass as concordance); the versions of compilers
  with one version at the node form one stratum. Variant: no strata.
- p = (1 + #{T* ≥ T}) / 1,000 over 999 permutations (one-sided); z = (T − mean T*) / sd T*; the reverse p is
  (1 + #{T* ≤ T}) / 1,000.
- **Testable:** at least one within-branch and one across-branch pair, and at least 50 distinct arrangements under
  the stratified permutation (so p can reach 0.02). Variant: 20 and 200.
- A node **passes** at p ≤ 0.05. Where nodes are declared one by one (Q2, every named node), a node is **declared** at
  Benjamini–Hochberg q ≤ 0.05 over all testable nodes of the run.

**3.2 Depth (Q2).** Per report: **testable depth** is the depth of its highest testable node; a report with none
(a single strand, or too little material) has no testable depth and is never counted as a failure. **Verified depth**
is the depth of its highest declared node none of whose testable descendants is reversed (reverse p ≤ 0.05). Variant
(strict): every testable descendant is declared. Both are given in generations (ṭabaqa) and as the narrator's death
year, with the report's first-written date (earliest first-written chain).

**3.3 Mismatch (Q3).** At each node where a version v (with words of its own) has a claimed branch b and another
branch c has versions from other compilers:
- close(v, c): weighted mean s(v, u) over c's versions from other compilers; ref(c): weighted mean s between c's
  versions and the node's other versions outside c and v; D(v, c) = close(v, c) − ref(c).
- v **sits with c** if D(v, c) ≥ m₃ and, where b has other versions from other compilers, close(v, c) > close(v, b).
  m₃ is set on the bench so that 5% of honest versions (bench truth) are flagged at some node, calibrated on half the
  bench traditions and checked on the other half.
- A version is a **mismatch** if it sits with another branch at any node of its path; the mismatch is placed at the
  lowest such node, and the narrator where it enters is the claimed branch's narrator there (the highest point it can
  enter; the carrier responsible is on the strand from him down).
- **Mixed:** the same test on the characters in each half of the family's alignment (by column), with v sitting with c
  on one half and closer to its own branch on the other.
- **Dives** are the network's `routes.kind = dive` chains; **late companions** are reports whose chains all join in
  the network's class e (`joins.cls`).

**3.4 Entries and the core (Q5).** The cluster tree joins its companions' reports under one root. For every character
of a family (now over the whole cluster), its **carriers** are the versions with the reading and its **non-carriers**
the covered versions without it. The **entry node** is the lowest common ancestor of the carriers' paths, accepted if
(i) at least τ = 0.75 of the entry node's covered descendants carry it, and (ii) non-carriers exist outside it (an
outgroup: its teacher's other students, or at the top other companions). Of a site's readings, the one with the
lowest accepted entry is taken as the derived one (polarity by outgroup); a reading whose carriers' ancestor is the
root is above the companions (shared across lines: not placed). The **entry narrator** is the entry node's narrator;
the narrators above him up to the next branching are recorded as where it could also have entered. Meaning weight:
the reading's label where it was labelled (`changed` 1, `unsure` 0.5, `same` 0), else its class's population rate of
`changed` (`reports/text.md` §11). An addition entering inside the Prophet's words whose words appear in another
version of the cluster inside a narrator's insertion (3a's segments) is flagged **idrāj**. The **core** of a report is,
at each of its variant sites, the reading most of the verified node's branches agree on; what enters below the
verified node is accretion.

**3.5 Fidelity (Q4).** An **opportunity** of narrator X is a node of X whose subtree has two or more evidence versions
from two or more compilers and whose teacher has another student line with a covered version (a sibling to compare
against): there, a change entering at X would be seen. Its words: the length of the family consensus both sides cover.
X's count is the meaning-weighted sum of the entries whose entry narrator is X. Model: Poisson regression of the count
on log(opportunities) as offset, with generation band (ṭabaqa 1, 2–4, 5–7, 8–10, 11+), log(descendant versions) and
the share of X's opportunities below the network's book-passage point (oral against book). Narrator effects are shrunk
by a gamma–Poisson empirical Bayes step on the model's expected counts. Narrators with fewer than 5 opportunities
are not ranked.

**3.6 Companions (Q6).** For a cluster with two or more named-companion reports, line B is **nested** in line A if B's
versions, scored with the Q6 similarity (§2.3), sit with one of A's companion-level branches (or with A's versions
where A is a single line) at D ≥ m₆, with m₆ set on the bench so that at most 10% of bench siblings (independent
formulations) are called nested. The number of **independent companion lines** of a saying is the number of
connected components of the nesting graph among its companion reports. Reported for every hadith on
`lists/suyuti.yaml` and `lists/kattani.yaml` (through `lists/confirmed.csv`).

**3.7 Worlds (step 4).** The headline estimator for Q3.
- **Sample:** 1,000 reports drawn with seed 20261207 from the reports with at least one testable node; the same sample
  for the real summaries and for every world.
- **A world:** each sampled report's real tree, books and record structure (kinds, attribution, designations, cuts,
  references), with a chain-blind seed text (the base version of its cluster's largest family). Texts drift down the
  real tree at the bench's measured class rates, passage moves and retellings, scaled by one drift factor and one
  retelling factor fixed before step 4 from chain-blind summaries (within-family disagreement per aligned word; share
  of members a family of their own). On each edge, the wording comes from elsewhere with probability μ_T, μ_M or μ_D
  by the student's class (μ_M = (μ_T + μ_D)/2), by the bench's mechanisms in equal shares (a copy of a sibling
  branch's text, a dive's later text from another line, a mix of two teachers, a swap of companion where the cluster
  has another companion in the sample, else a copy); invented strands change no wording and are not simulated. Honest
  contamination replaces one passage (a quarter to a third of the text) with a sibling line's, with probability γ per
  edge. The text layer and every test then run exactly as on real data.
- **Priors:** μ_T, μ_D ~ U(0, 0.6), γ ~ U(0, 0.2), independent; 600 worlds. **Anchors:** 40 R-worlds (all zero) and
  40 heavy-borrowing worlds (μ_T = μ_D = 0.6, γ = 0).
- **Summaries:** pass share and mean z at companion-level and at below-common-link testable nodes; flagged share of
  versions by carrier class (trusted, middle, distrusted); mismatch share at companion level; mixed share.
- **Inference:** rejection ABC keeping the nearest 15% of worlds (summaries scaled by their median absolute deviation
  across worlds), then local-linear regression adjustment (Beaumont et al. 2002) with Epanechnikov weights.
  Estimand: the mismatch rate per edge, 1 − (1 − μ)(1 − γ), for trusted and for distrusted carriers, with 95% credible
  intervals; overall over the sample's edges.
- **Posterior predictive check:** 50 worlds from posterior draws. The check passes if every summary's real value lies
  inside the central 98% of its predictive distribution and the real distance lies inside the predictive distances'
  95th percentile. If it fails, the report says plainly that no world reproduces the real summaries, and no rate is
  claimed.
- **Simulator variants**, each with 200 worlds and the same inference: drift × 0.7 and × 1.4; retelling × 0.5 and × 2;
  γ ~ U(0, 0.4). A rate that holds under only one of them is reported as not a result.

## 4. Scoring

Intervals are 95% percentile bootstraps over reports (1,000 resamples, seed 20261207; over narrators in Q4; over
companion pairs in Q6), except the worlds' credible intervals.
- **Margins:** shares 5 percentage points; ratios 0.10; Spearman's ρ 0.10; years 25.
- **Materially higher / lower:** the point is at least the margin in that direction and the interval excludes zero
  (for a ratio, excludes 1). **No material difference:** the whole interval lies inside ± the margin (ratio
  0.90–1.10). **Majority / minority:** the interval's lower bound above / upper bound below 50%.
- Anything else is **unclear**. Fewer than 100 reports (30 narrators, 100 pairs) is **too few**.
- Each prediction is scored `met`, `not met`, `unclear`, `too few` or `none`. A prediction with several parts is `met`
  only if every part is, and `not met` if any part is.
- **RC** (relative concordance) of a stratum: its real pass share ÷ the R-anchor worlds' mean pass share in the same
  stratum. Where the posterior predictive check fails, every comparison with worlds is scored `unclear`.

## 5. The predictions

**Q1. Is there a transmission signal?** Primary: the pass share of testable nodes (§3.1), below the common link and at
the companion; at the companion also split by the branches' carriers (all branches' top narrators trusted, against
at least one distrusted). Secondary: mean z, the BH-declared share, both by generation and by depth.
- *Below the common link.* **S-J, R, C:** the pass share is materially above 5% and RC ≥ 0.80. **S-C:** RC < 0.50.
- *At the companion.* **S:** the pass share is at most the heavy-borrowing anchors' 97.5th percentile, and RC < 0.50.
  **R:** RC ≥ 0.80, and no material difference between trusted and distrusted carriers. **C:** RC ≥ 0.80 where every
  branch is trusted, and the pass share is materially lower where a branch is distrusted.
- *Above the common link:* reported, not scored.

**Q2. How far back does it reach?** Primary: V = among reports testable at the companion, the share whose verified depth
is the companion, against the R-anchors' share (V ÷ V_R); and G = the median gap in years between a verified report's
first-written date and its verified narrator's death year. Secondary: verified and testable depth in generations and
years; verified depth against the network's common links (does the verified node reach the common link, and above
it?); the dates against Juynboll's dating (share of verified narrators dead before 100 AH).
- **S:** V ÷ V_R ≤ 0.50, and G below 100 years.
- **R:** V ÷ V_R ≥ 0.80, and G at least 100 years.
- **C:** in reports whose companion-level branches are all trusted, V ÷ V_R ≥ 0.80 and G at least 100 years.

**Q3. How many branches carry another branch's wording?** Primary: the worlds' estimate of the mismatch rate per edge
for trusted and for distrusted carriers (§3.7). Secondary: the flagged share of versions (§3.3) overall and by carrier
class, Taqrīb level, honesty terms, generation, period, region, topic and collection, with the bench's honest flag
rate beside it.
- **S:** the overall rate's posterior median is at least 20% and the trusted rate's at least 15%.
- **R:** the overall rate's upper credible bound is at most 10%, and trusted and distrusted rates differ by less than 5
  points (whole interval of the difference inside ±5).
- **C:** the trusted rate's upper credible bound is at most 10%; the distrusted rate is materially higher (difference
  ≥ 5 points, interval excluding 0) and at least twice the trusted (posterior median of the ratio).

Named patterns (direct flagged shares, bootstrap):
- **Dives** (flagged share of versions on dive chains minus on through chains): **S:** materially higher, among
  trusted and distrusted carriers alike. **R:** no material difference. **C:** materially higher among distrusted
  carriers; no material difference among trusted.
- **Late companions** (nested share, §3.6, of class-e lines minus other lines): **S:** materially higher. **R:** no
  material difference. **C:** materially higher where the class-e line is distrusted; no material difference where
  trusted.
- **Mixed versions** (share of versions flagged mixed, distrusted minus trusted carriers): **C:** materially higher.
  **S, R:** none.

**Q4. Do the critics' ratings track measured fidelity?** Primary: Spearman's ρ between Taqrīb level (1–12) and the
shrunken change rate per opportunity (§3.5), over narrators with at least 5 opportunities. Secondary: the calibration
curve (mean shrunken rate by level); the rate per word; the precision terms' rate ratio (in the model, against
narrators without them); the honesty terms against Q3 (flagged share of versions whose chain holds a narrator with an
honesty term, minus the rest). Agreement shows that the critics' method was systematic and reproducible at scale; it
is not independent proof of honesty, because they rated men partly by comparing these versions.
- **S:** no material relation (ρ's interval inside ±0.10); precision terms no material difference; honesty terms no
  material difference.
- **R:** none.
- **C:** ρ ≥ 0.10 with its interval excluding 0, and the mean rate rising across trusted, middle and distrusted (each
  step a ratio of at least 1.10 at its point); precision terms materially higher (rate ratio); honesty terms
  materially higher (flagged share).

**Q5. Where does meaning-changing material enter?** Primary: the rate ratio, per opportunity, of meaning-weighted
additions entering at common-link narrators against narrators below the common link; the same ratio in law against
the rest; and the rate ratio of distrusted against trusted narrators in the Q4 model. Secondary: entries by generation,
death year, rating, class and topic; idrāj; the core against what enters below it.
- **S:** common-link ratio materially above 1, and materially higher in law than in the rest.
- **R:** common-link ratio with no material difference from 1.
- **C:** common-link ratio materially below 1 (material enters later), and distrusted ratio materially above 1.

**Q6. Are different companions' versions independent?** Primary: the nested share of companion lines (directed pairs:
is B nested in A), by B's carrier class (trusted: at least one chain of B's report wholly trusted below the companion;
distrusted: every chain holds a distrusted narrator). Secondary: independent companion lines per saying; the
classical lists' hadith.
- **S:** nested is the majority over all pairs.
- **R:** nested is the minority, and trusted and distrusted lines show no material difference.
- **C:** nested is the minority for trusted lines and materially higher for distrusted lines.

## 6. The bench gate (step 3)

Every test must pass on the bench before the real run. Bench changes are recorded in DECISIONS with each iteration.

**Extensions.** (1) A **null bench**: the same generator with each tradition's leaf texts shuffled among its chains,
and in half the books every version of a tradition harmonised to one of them, so wording carries no branch
information and same-book harmonisation is present. (2) **Honest contamination**: an edge replaces one passage with a
sibling line's text (rate 2% per edge), recorded in the truth as a non-forgery source of mismatch. (3) **Recurrent
changes**: spelling, function-word and short-omission changes fall on a small set of unstable places per text, so
independent edges can make the same change; their share is set so that the bench's four-gamete incompatibility rate
by class (pairs of characters inside a family showing all four combinations, a chain-blind measure of homoplasy) comes
near the corpus's. (4) Siblings raised from 40 to 120, for Q6's calibration.

**Gate levels:**
1. *False positives:* on the null bench, the pass share of testable nodes is at most 0.055, and the 95% interval's
   lower bound at most 0.05 (stratified null; the unstratified null is reported).
2. *Power:* on bench traditions without a forgery, the pass share of testable nodes is at least 0.50.
3. *Depth:* estimated against true testable depth (the same rule on the truth's chains, attribution and traditions):
   mean difference within ±0.25 generations, and exact agreement at least 70%.
4. *Forgery detection*, each of 120: copy_branch (its version sits with another branch at the node where its chain and
   the copied chain part), dive (its version sits with another branch at the companion), swap_companion (its line is
   nested, §3.6), mix_teachers (a version below the mixer is flagged, mixed or sitting with another branch). Each rate
   with a 95% interval of at most ±9 points, and its lower bound above the honest per-tradition flag rate.
5. *Invented strands:* the share of invented-strand traditions with any version flagged is no more than the share of
   traditions without forgery with any version flagged (difference's interval reaching 0 or below).
6. *Honest flag rate:* on the held-out half, honest versions are flagged at most 6% (calibrated to 5% on the other
   half).
7. *Entry points:* of planted changes recovered as characters and accepted, the entry narrator is the planted edge's
   student in at least 70%, and within one generation in at least 85%.
8. *Fidelity:* Spearman's ρ between the shrunken rate and the true carefulness, over narrators with at least 5
   opportunities, at least 0.30 (at least 100 narrators).

## 7. The instrument check (after this commit, before the main run)

3a parsed 13,822 compiler notes (5,844 «غير أنه قال», 4,966 «زاد», 2,389 «لم يذكر», plus 623 on chains or general
difference). For each `reading`, `addition` and `omission` note with quoted words: the **described line** is the note's
chains' student below the narrator where they part from the text they are compared with; the **other line** is that
text's. Over the report's versions from other compilers on each line, the share whose comparison text contains the
quoted words (at least two thirds of their kept words, in order). A note **agrees** if, for an addition or a reading,
the described line's share is at least 0.5 and above the other line's, and for an omission the reverse. Testable: both
lines have a version from another compiler. **Pass:** agreement on at least 70% of testable notes, and at least 30
points above the agreement with the two lines swapped. By type and by collection as secondary.

## 8. Gold expectations (scored in the report)

- **319** (ʿUmar, «إنما الأعمال بالنيات»): concordance below Yaḥyā b. Saʿīd (his node passes); testable depth
  Yaḥyā; nothing verified above him.
- «وجعلت تربتها لنا طهورا» enters with Abū Mālik al-Ashjaʿī.
- «أسبغوا الوضوء» enters as the Prophet's words below Abū Hurayra.
- The end of Ibn Masʿūd's tashahhud («إذا فعلت هذا أو قضيت فقد قضيت صلاتك», his own words in other lines) enters with
  Zuhayr b. Muʿāwiya's line.

## 9. Robustness variants

Each reruns the primary statistics of Q1–Q6 (and the worlds for the simulator variants):
- attribution: "the last chain owns the text";
- clustering θ = 0.10 against 0.15 (a text layer rebuilt at 0.10);
- family threshold: families linked at 0.4 and at 0.6 of the larger member's word weight, against 0.5 (D157), each a
  rebuilt alignment;
- class weights uniform against the bench's;
- the null without strata;
- book copies kept; "same as" versions left out; single-chain versions only;
- trusted from level 4 (`saduq_up`) against level 3 (`thiqa_up`);
- testable at 20 and at 200 arrangements; the strict verified depth;
- the simulator's drift, retelling and contamination settings (§3.7).

A result that changes its score under a variant is reported as such beside it.

## 10. What this cannot show

Agreement between wording and chains shows that versions descend along the branches their chains claim; it cannot
show who first said the words. Above the highest branching, a single strand is untestable by construction, so a
verified depth is a lower bound on how far the words confirm separate transmission, never an upper bound on how old
they are. The ratings were made by critics who compared these versions, so Q4 measures whether their method was
systematic. The worlds estimate is only as good as the simulator; the posterior predictive check and the variants are
the guard. Mismatch is a neutral name: borrowing, an honest narrator conflating two teachers and plain error all
produce it, and the wording alone cannot tell them apart.
