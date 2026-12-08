# Round 2 plan: count only the differences that tell (3b, round 2)

Written and committed before any code that sets wording against chains has run on the held-out half, and before any
chain-aware run of round 2 on either half. Not edited afterwards; a change once data is seen is added as a post hoc
variant, both are reported, and DECISIONS says why. The brief is
[docs/prompts/wording2.md](../docs/prompts/wording2.md). Round 1's plan
([reports/wording_predictions.md](wording_predictions.md)) and results ([reports/wording.md](wording.md)) stand and
are not edited; this is a second round, prompted by round 1's failed checks, and the paper reports both.

**What was known when this was written.**
- Round 1's results, all of them (it ran on the whole corpus): what held and what failed (the brief, "What round 1
  found").
- The text layer's fixes (D175-D177) and their chain-blind effects.
- Round 2's chain-blind measurements (step 2, D178; `out/wording2/measure.json`) on both halves: these read texts,
  book dates and meaning labels, never chains. So the slot map's chain-blind items (§10) were seen before their
  predictions were written, and are marked as such.
- The slot simulator's chain-blind fit and its predictive check on the development half (step 3, D179; §7).
- The round-2 bench and its gates (§6), on simulated texts only: the formula chosen by §4's rule (α 0.5, β 1, γ 1)
  and gates 2, 6 and 7 failing (D180-D182). §4 and §6 were written before the bench ran and are not changed here.
- The split's structure-only count on the development half: 4,389 reports with a testable node (decided from chains
  and books alone; no wording statistic).
Nothing in round 2 has compared wording with chains on either half.

## 1. The split (D174)

Every meaning group of the source goes to the development half or the held-out half by a keyed hash of its id with
seed 20261208 (config/wording2.yaml), committed first (e6dbc85). The groups of the four gold sayings and of report
319 (319, 112, 6898, 177, 50) are held out by rule. Development: chain-aware work allowed while the instrument is
built and tuned, results exploratory. Held-out: touched by chain-aware code once, in the confirmation run (step 7).
Scored results come from the held-out half. Final per-report outputs for the site are computed on all data after the
confirmation run, with the frozen code.

## 2. What does not change

Q1-Q6 are round 1's: the same definitions (round 1's plan §2-§3, with §3's statistic now weighted, §4 here), the
same predictions and decision rules (§5 there), the same scoring rules (§4 there: margins, intervals, `too few`
floors, RC against the R-anchor worlds, comparisons with worlds `unclear` when the predictive check fails). They are
applied to the held-out half. Robustness variants are round 1's list (§9 there) plus §12 here.

## 3. What changes, and why

| round 1 failure | round 2 change |
|---|---|
| no world reproduced the corpus: the simulator spread changes evenly and made each unique | the slot simulator (§7): heavy-tailed rates, invariant places, stock alternatives that recur and switch back, a vulgate pull; fitted to chain-blind summaries only, with its own predictive check before any chain-aware use |
| every difference counted the same | readings weighted by tellingness (§4), measured from the texts alone |
| instrument check failed (29%): note spans ran into the next text | notes stop at the note (D175), re-parsed; the check rerun on the held-out half (§11) |
| gold: «تربتها» across companions; idrāj needs segments | pair level (D176), quote moves (D177), corrected gold with named lines (§8) |
| fidelity ρ −0.07 on an instrument that recovers ρ 0.35 on the bench; credit to the branching narrator | strand credit rule (§5); Q4 scored only if the bench recovers ρ ≥ 0.5 (gate 7) |

## 4. The instrument: readings that tell

The node test is round 1's (§3.1 there, as set on the bench, D160: the nearest-version statistic, permutations within
compilers, the same evidence rules and testable rule). What changes is the weight of a character. Round 1 weighed a
character by its class's reliability on the bench. Round 2 multiplies that by its reading's **tellingness**, measured
from the texts alone (D178, `out/wording2/telling.parquet`):

    tellingness multiplier = (1 + ln r) ^ −α · (1 − c) ^ β · ((0.5 + m) / 0.5) ^ γ,   normalised to mean 1

- r, **recurrence**: the number of meaning groups in which the reading's alternation against its site's reading 0
  occurs (form, stems, lemmas or shape, the most general key the corpus lexicon has; 1 if none). A stock alternation
  arises independently in unrelated sayings and so weighs little.
- c, **conflict**: the share of the other informative sites of its family (for a cluster or pair site, of its cluster)
  with which its site fails the four-gamete test. Homoplastic sites conflict with many others. No factor where the site
  was not tested.
- m, **meaning change**: the share of its alternation's labelled items whose sense changes (its own pair where three
  or more are labelled, else its class and size).

α, β and γ are fixed on the round-2 bench (§6) before any chain-aware run on the corpus: over the grid α ∈ {0, 0.5,
1, 2}, β ∈ {0, 1, 2}, γ ∈ {0, 1}, the setting with the highest power (gate 2) among those that pass gate 1 (null)
and gate 8 (stock alternations alone), ties to the smaller exponents. The development half then shows (exploratory)
how the weighted test behaves on real texts; the formula may be changed there only for a failure of the test's own
mechanics (no testable nodes left, a weight that is undefined), recorded in DECISIONS, never for a pass rate. It is
frozen in config/wording2.yaml with the code (commit 6). Round 1's unweighted statistic (α = β = γ = 0) is reported
beside it as a variant.

Cross-family evidence: level `pair` sites (D176) join level `cluster` sites wherever round 1 used cross-family
characters (Q6's similarity, entries on the cluster tree). Q1-Q3's within-report tests read family-level sites only,
as in round 1.

## 5. The credit rule (Q4, Q5, Q7)

A change that enters on a single strand could have entered with any narrator on it: its carriers are the same. Round
1 credited it to the narrator at the strand's lower end, where the line branches; such narrators are prolific and
mostly trusted. Round 2 credits it to every narrator on the strand in equal shares (`itibar.wording2.credit`), and
counts opportunities on the same footing: an opportunity is a strand (from a node whose teacher has another student
line, down through narrators with one student each, to where it branches), and each of its k narrators holds 1/k of
it. An entry counts where its strand is an opportunity. The model is round 1's (§3.5 there) on these shares. Round 1's
rule is reported beside it.

## 6. The bench and its gates

The round-2 bench is 3b's (bench/wording/params.json: the same traditions, 120 siblings, the five forgeries, honest
contamination at 2% per edge) written with the slot model at the chain-blind fit's values (§7;
bench/wording2/spec.json), round 1's recurrent places off (the slots carry the homoplasy now). Its null twin is built
as round 1's. Gate 8's **stock bench** has stock switches as the only change, each line's slots switching on their
own at its leaf (polygenesis), with no inheritance, no telling change, no retelling and no contamination. m3, m3_mixed
and m6 are set again on this bench as round 1 set them.

Gate levels (round 1's levels unless stated):
1. *False positives:* on the null bench, the pass share of testable nodes at most 0.055, its 95% interval's lower bound
   at most 0.05 (stratified; unstratified reported).
2. *Power:* on traditions without a forgery, the pass share of testable nodes at least 0.50.
3. *Depth:* mean difference against the true testable depth within ±0.25 generations, exact at least 70%.
4. *Forgery detection:* copy_branch, dive, swap_companion and mix_teachers each detected at a rate whose 95% interval
   is at most ±9 points and whose lower bound is above the honest comparator; invented strands no more often flagged
   than traditions without forgery (round 1's gate 5), and mixing reported as round 1 did.
5. *Honest flag rate:* on the held-out half of the bench's traditions, honest versions flagged at most 6%.
6. *Entry spans:* of planted changes recovered as accepted entries, the planted edge's student is in the entry's span
   (the entry narrator and the strand above him) in at least 70%, and within one generation of it in at least 85%.
7. *Fidelity:* Spearman's ρ between the strand-credited shrunken rate and the true carefulness, over narrators with
   at least 5 opportunities (in shares), at least 100 narrators: **Q4 is scored only if ρ ≥ 0.50.** Otherwise Q4 is
   reported as `not scored (gate 7)`, with its numbers.
8. *Stock alternations alone produce no concordance:* on the stock bench, the pass share of testable nodes at most
   0.055 and its 95% interval's lower bound at most 0.05.

A gate that fails is reported as round 1 reported its gates, with the result it qualifies; the run goes ahead.

## 7. Worlds

**The slot simulator** (bench v4 in a world Spec; `itibar.wording2.worlds2`; D179). A world is round 1's (§3.7
there: each sampled report's real tree, books and record structure, a chain-blind seed text, borrowing μ by the
student's class, honest contamination γ) with slots: a seed word with no stock alternative never switches, nor does a
share `invariant` of the others; the rest switch at rates drawn from a lognormal of sigma `tail` (scaled to mean 1),
among `alts` forms (its own and stock alternatives from the corpus lexicon, by how often they occur), at
`stock_rate` per switching word and edge times the student's carefulness, and can switch back. Round 1's word
classes, passage moves and retellings run at `telling` × their measured rates; whole retellings at `retell` × round
1's rate. A book written after 200 AH sets a switched word back to the seed's form with chance `pull` per century.
Round 1's recurrent places are off; drift is 1 (`telling` takes its place).

**Chain-blind fit and check (done before this plan).** The seven slot parameters were fitted to the development
sample's eleven chain-blind summaries over 192 worlds (64 coarse, 64 refine, and 64 in a second refine box after a
fault in the first fit was found and fixed; D179), with the emulator's posterior. Posterior medians: invariant 0.89,
tail 2.68, stock rate 0.071, telling 0.49, pull 0.30 (the box's edge), retelling 0.30, three forms. **The check
failed:** of 50 worlds drawn from the posterior, nine of the eleven summaries lie outside their central 98%, and the
distance is 4.8 against a 95th percentile of 1.3 (reports/wording2/chain_blind_check.json). So, by the brief, **no
chain-aware world is run in round 2**: the development worlds, the held-out main worlds, the anchors, the predictive
check and the variants below are not run; Q3's worlds estimate is not made; and every comparison that needs worlds
(RC in Q1, V_R in Q2, Q3's rate) is scored `unclear`, as round 1's rule scores it when its predictive check fails.
The rest of this section records what would have run had the check passed.

**Development half (step 5, exploratory): 100 worlds** on the development sample (1,000 reports, seed 20261209),
θ = (μ_T, μ_D, γ) from round 1's priors and the slot parameters from the chain-blind posterior; the round-1 summaries
(§3.7 there, with the weighted instrument) on the development half against them, to see whether the fit holds once
chains are involved. Not scored.

**Held-out half (step 7): the confirmation run.**
- *Sample:* 1,000 reports drawn with seed 20261210 from the held-out reports with a testable node (structure only),
  drawn in the confirmation run.
- *Main:* 600 worlds, θ from round 1's priors (μ_T, μ_D ~ U(0, 0.6), γ ~ U(0, 0.2)), slot parameters drawn from the
  chain-blind posterior; rejection ABC keeping the nearest 15% with local-linear adjustment, on round 1's nine
  summaries computed with the weighted instrument; round 1's estimand.
- *Anchors:* 40 R-worlds (μ = γ = 0) and 40 heavy-borrowing worlds (μ_T = μ_D = 0.6), as round 1's definitions of
  Q1 and Q2 need them (RC and V_R). (Beyond the brief's count of 650; needed by the definitions it keeps.)
- *Predictive check:* 50 worlds from posterior draws; round 1's rule (every summary inside the central 98%, the
  distance inside the 95th percentile). The chain-blind summaries of the held-out sample are checked against the same
  worlds by the same rule.
- *Q3's worlds estimate is used only if both predictive checks pass:* the chain-blind one (step 3) and this one.
  Otherwise no rate is claimed and every comparison with worlds is `unclear` (round 1's rule).
- *Variants,* only if the held-out predictive check passes, 100 worlds each: telling × 0.7 and × 1.4; retelling × 0.5
  and × 2; γ ~ U(0, 0.4). They show whether the answer moves, not its value.
- Every set's draws are committed before it runs (reports/wording2/draws/); a world's seed is a function of its name.
  Long jobs run under `caffeinate -i`.

## 8. Gold cases (corrected; scored in the report on the held-out half)

Round 1's four gold cases all failed, and round 1 showed why (its §10): two are interpolations, which need to know
who speaks the words, and one is an addition across companions, which the within-report placement cannot see. The
expectations are corrected here and named by line, from the classical accounts, each quoted from the page in
`lists/source/wording2_gold_quotes.jsonl` (41 quotes, D183). They are fixed in config/wording2.yaml (`gold`) and
scored on the held-out half (`itibar.wording2.analysis2.gold`), where all four sayings were put by rule (§1).

1. **«وجعلت تربتها لنا طهورا» (groups 112 and 6898)** enters with Abū Mālik al-Ashjaʿī's line (Saʿd b. Ṭāriq).
   Ibn al-Ṣalāḥ (Muqaddima, Shamela 22870/84) and al-ʿIrāqī after him say Abū Mālik is alone with the addition and
   that the other reports read «وجعلت لنا الأرض مسجدا وطهورا». Ibn Ḥajar (al-Nukat, 8316/674-675) objects that Abū
   Mālik is alone with the whole saying from Ribʿī, as Ribʿī is from Ḥudhayfa, and that the word is also in ʿAlī's
   report. Both readings put the entry on the single strand Ḥudhayfa → Ribʿī → Abū Mālik, which is what the strand
   rule credits (§5). *Met* when an accepted entry of a reading that holds «تربتها», at a cross-family level (cluster
   or pair), has Abū Mālik in its span (the entry narrator and the strand above him).
2. **«أسبغوا الوضوء» (group 177)** is Abū Hurayra's words. al-Khaṭīb (al-Faṣl li-l-waṣl, 10842/148-150) names Abū
   Qaṭan ʿAmr b. al-Haytham and Shabāba b. Sawwār, from Shuʿba, as the two who put it in the Prophet's words, and
   thirteen others from Shuʿba (Ādam b. Abī Iyās, al-Ṭayālisī, Ghundar, Wakīʿ, …) who keep it apart; al-Suyūṭī's
   Tadrīb (9329/295-296) and al-ʿIrāqī (1779/265) repeat it. *Met* when, among the members of the saying's quote
   moves (D177) whose chain passes through Abū Hurayra, most of those through Abū Qaṭan or Shabāba have the words
   inside the Prophet's words, and most of the others outside.
3. **The end of Ibn Masʿūd's tashahhud (group 50)**, «إذا قلت هذا … فقد قضيت صلاتك», is Ibn Masʿūd's words. Ibn
   al-Ṣalāḥ (22870/93) says Zuhayr b. Muʿāwiya (Abū Khaythama), from al-Ḥasan b. al-Ḥurr, put it in the Prophet's
   words; Shabāba from Zuhayr and Ibn Thawbān from al-Ḥasan keep it apart; Ḥusayn al-Juʿfī and Ibn ʿAjlān leave it
   out. al-Khaṭīb (10842/93-94) names eight of Zuhayr's students who have it inside. al-Dāraquṭnī (Sunan,
   9771/1277-1278) puts it on some of Zuhayr's students rather than on Zuhayr. *Met* when, among the members whose
   chain passes through Ibn Masʿūd and which have the words with a side, most of those through Zuhayr have them
   inside, and most of the others outside (or none of the others has them with a side). The words are the corpus's
   own forms of the passage (22 forms, read from the group's texts), so a move counts wherever its words lie inside
   one of them.
4. **Report 319** is reported node by node and not scored: a short saying whose variable places are stock
   alternations («بالنيات/بالنية» is stock by its shape in 90 meaning groups; «يتزوجها/ينكحها» by its lemmas in 16).

The quote moves in these groups were read before this plan, on the texts alone (which words move, how many members
on each side), to fix the cases' words; which lines the members belong to was not looked at.

## 9. Q7 (new): do the narrators known for exact wording vary less?

**Lists** (lists/q7.yaml, committed with this plan; D183), built from 209 attributions, each quoted from the page (`lists/source/q7_attributions.jsonl`; the pages read and what was left out and why in
`lists/source/q7_sources.md`). The sources: al-Khaṭīb's al-Kifāya (Shamela 13055: the wording chapter at p. 601 and
its twelve sub-chapters, the meaning chapter at p. 722, every page of both read), al-Rāmahurmuzī's al-Muḥaddith
al-fāṣil (13059), Ibn ʿAbd al-Barr's Jāmiʿ bayān al-ʿilm (22367), and the narrators' entries in Ibn Saʿd, Tahdhīb
al-kamāl, Siyar, Tahdhīb al-tahdhīb and Taʾrīkh Baghdād. An attribution is `practice` (how he transmitted: "he
used to narrate by the meaning", "he kept the lahn as he heard it") or `opinion` (what is allowed). **Rule:** a
narrator is on a list when at least one attribution on that side is his practice and none puts him on the other
side. *Wording (21):* Ibn ʿUmar, Zayd b. Arqam, Abū Umāma al-Bāhilī; Ibn Sīrīn, al-Qāsim b. Muḥammad, Rajāʾ b.
Ḥaywa, Abū Maʿmar ʿAbd Allāh b. Sakhbara, Nāfiʿ, ʿAbd al-Malik b. ʿUmayr, Ṭāwūs, Abū al-Ḍuḥā; Ibrāhīm b. Maysara,
Ibn Ṭāwūs, ʿAbd al-Karīm al-Jazarī, Ismāʿīl b. ʿUlayya, ʿAbd al-Wārith, Yazīd b. Zurayʿ, Wuhayb, al-Dhuhlī, Ziyād
b. Khaythama, Yazīd b. Ibrāhīm al-Tustarī. *Meaning (18):* Wāthila b. al-Asqaʿ, Abū Saʿīd al-Khudrī, Ibn Masʿūd,
Abū al-Dardāʾ, Anas, Ibn ʿAbbās; al-Ḥasan al-Baṣrī, al-Shaʿbī, al-Nakhaʿī, ʿAmr b. Dīnār, ʿAmr b. Murra; Ibn Abī
Najīḥ, Jaʿfar al-Ṣādiq, Sufyān al-Thawrī, Ḥammād b. Zayd, Sulaymān b. Ḥarb, Hushaym, Wakīʿ. *On neither:* Mālik and
Ibn ʿUyayna (attributions on both sides); nine with opinions only (ʿUmar, ʿAbd Allāh b. ʿAmr, Aḥmad on the wording
side; ʿĀʾisha, ʿAbd Allāh b. ʿUbayd b. ʿUmayr, Mujāhid, Yaḥyā al-Qaṭṭān, Abū Zurʿa, al-Qarqasānī on the meaning side),
who join their side in a robustness variant; one name that matches no narrator record («يزيد بن أبي عمر», al-Kifāya
p. 662). The six men of Ibn ʿAwn's statement named in the brief are all here.

**Measure** (on the held-out half, after the confirmation run; the strand credit rule, §5): per listed narrator with
at least 5 opportunities (in shares), (a) new variation per opportunity: the count of accepted entries credited to
him, every entry weighing 1; (b) the same for entries whose alternation is stock (variation at slots) and for the
others (telling); (c) the meaning-changing share: the mean meaning weight of the entries credited to him. His **peers**
are the narrators on neither list with at least 5 opportunities in the same ṭabaqa and, where his region (`iqama`) is
known, the same region (if that leaves none, the same ṭabaqa alone); his comparator is their mean; the model (§5) adjusts for descendants and book share
(material). For each list: R = Σ his rate ÷ Σ his peers' mean rate over the list's narrators, and Δm = the mean of
(his meaning-changing share − his peers'); 95% bootstrap intervals over the list's narrators (seed 20261207, 1,000
resamples). Wording men are also set directly against meaning men (ratio of their R).

**Predictions** (scored on (a) and (c); (b) reported):
- **C:** for the wording men, R is materially below 1 (at most 0.90 at the point, interval below 1), and Δm is
  materially below 0 (at most −5 points, interval below 0).
- **S:** no relation: for both lists, R shows no material difference from 1 (interval inside 0.90–1.10).
- **R:** none.
- Fewer than 5 listed narrators with 5 opportunities on a side: `too few`. Small lists make `unclear` the likely
  outcome; it is reported as such.

## 10. The slot map (descriptive; predictions)

Transmission by meaning predicts a stable frame, with variation concentrated in stock slots that mostly keep the
meaning. Items 1, 2 and 4 are chain-blind and were measured before this plan (D178), on both halves; they are stated
with their values and are not predictions. Item 3 needs chains and is a prediction.
1. *What share of variation is stock?* 76% of minority readings (both halves 76%). Seen.
2. *How often do stock alternations change the meaning, against telling changes?* Stock readings 19% (6% where their
   own pair is labelled), others 41%. Seen.
3. *How stable is the frame across independent lines?* At the testable companion nodes of the held-out half, take
   two branches with two versions or more each in one family. A family position is **frame for the pair** where every
   version of each branch has the same reading there (every position outside the family's sites, and the sites where
   both branches are uniform), and a **slot** where some branch's versions differ. Frame agreement: the share of frame
   positions where the two branches have the same reading; slot agreement: the share of slot positions where their
   majority readings are the same. Pooled over pairs, weighted by positions. **Prediction (transmission by meaning):**
   frame agreement at least 0.95, and slot agreement at least 0.10 below it. Reported by carrier class too.
4. *How strong is the vulgate pull?* +0.005 per century within families (both halves). Seen.

## 11. The instrument check against the compilers' notes

Round 1's check (§7 there) with the re-parsed notes (D175), on the held-out half: pass if agreement on at least 70% of
testable notes and at least 30 points above the agreement with the two lines swapped. By type and collection. The
development half's result is reported as exploratory.

## 12. Robustness (round 1's list, plus)

Every primary prediction is scored again under each variant, on the held-out half in the confirmation run, and a
score that changes is named beside the primary one (round 1's §9 rule). Round 1's list, with the round-2 instrument:
the last chain owning the text, uniform class weights, the null unstratified, copies kept, «مثله» versions in, single
chains only, the testable rule at 20 and at 200 arrangements, the text layer rebuilt at θ 0.10 and with families
linked at 0.4 and 0.6 (each with its own tellingness table), trusted from level 4, and the strict verified depth.
Added:
- weighted against unweighted (α = β = γ = 0);
- the stock threshold: STOCK_GROUPS 2, 5 and 10 against 3 (the recurrence factor is continuous; this moves Q7's (b)
  and the slot map's chain-blind shares, items 1 and 2);
- the credit rule: round 1's against the strand rule (Q4, Q5, Q7);
- the tellingness factors one at a time (α only, β only, γ only);
- Q7 with the opinion-only narrators on their side (24 wording, 24 meaning).

## 13. Order

The commits follow the brief: (1) text-layer fixes; (2) chain-blind measurements and the slot simulator with its
chain-blind fit check; (3) this plan with the Q7 lists; (4) the instrument and the bench gates; (5) development runs,
labelled exploratory; (6) the frozen code; (7) the one held-out run; (8) results; (9) anything after, labelled post hoc.
