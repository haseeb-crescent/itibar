# Did the sayings climb? Registration of 13 December 2026

This commit precedes v2 measurement, including development. Use seed 20261213
throughout unless reproducing an earlier split or control. These are operational
predictions for the study, not numerical claims attributed to authors.

## Contrasts

All differences are percentage points. E is the fraction raised later minus
its mean in 999 within-book permutations of P versus stopped labels on
dated non-copy versions (part 1 seed, one label per version shared across
cases, fixed memberships, omit draws without both levels). Use earliest
surviving book dates, equal dates tied, undated sides missing. Count a dispute
once. Measure both the pivot route and the saying (augment only P with its
3a cluster). Fix verdict, law and period groups before shuffling. D is E for
rejected P minus preferred P. G is the within-dispute probability the rejected
carrier grades lower than the preferred carrier minus the reverse probability,
averaging all high-confidence cross-side pairs within dispute, ties zero.
K and H are excess common-link membership and top-20 pivot share over
999 draws of a different identified node uniformly from the same raised
chains per dispute, recomputing ranks. Use k=2 and 3 separately. Report
generation and the share dated 101–200 AH by death, excluding unknowns.

| Measure | S | R | C |
|---|---|---|---|
| A1 and A2 | E ≥10 overall and each verdict including unresolved | each absolute E ≤5, >50% same book or within 30 AH | D ≥10, rejected E ≥10 and preferred absolute E ≤5 |
| A3 | absolute G ≤5 | absolute G ≤5 | G ≥10 |
| A4 | K and H ≥10 and >50% second century | absolute K and H ≤5 | K and H ≤5 |
| A5 broad and narrow | law E minus other E ≥5 | absolute gap ≤5 | absolute gap ≤5 within verdict |
| A6 first P through 204 versus later | later E ≥10 and ≥5 above early | absolute E ≤5 each | D ≥10 each |
| A7 page claims | ≥2/3 of testable Schacht order claims match | ≥2/3 of testable Motzki order claims match | ≥2/3 of testable rejected branches have positive G |
| B1 up | legal minus other inclusive rate ≥10 | each ≤1/3 | each ≤1/3 |
| B1 down | ≥25% of all legal units have an earlier inclusive stopped twin | inclusive ≤1/3 in each domain | earlier inclusive ≤10% of legal units |
| B2 both directions | legal E ≥10 | absolute E ≤5 and >50% within 30 AH or same book | absolute E ≤5 outside explicit linked raised rejections, rejected E ≥10 |

B3 and B4 diagnose measurement for all accounts. Target ≥85% A family
recall at 15, ≤1% joint positive controls and speaker κ ≥0.8 between readers.
No directional theory test on parser errors, named individuals, subgroups
without specified margins, or search overlap. Revisit ʿAṭāʾ only with
comparable sampled teacher, speaker and attribution denominators.

Use 95% percentile intervals from 1,999 resamples by critic case or sampled
unit within stratum, holding shuffle means fixed. Show central 95% null ranges
separately. Use inverse inclusion weights (population over sample size),
ratio estimates within domains. Empty contrasts are unmeasured. Call an
account favoured only when its A1–A4 and B1–B2 predictions jointly meet
their margins at both applicable levels and no rival does. Require intervals
inside margins for clear support. Overlap, disagreement or missing primary
tests leave mixed or inconclusive evidence. A5–A7 are secondary.

## Search, sampling and readings

Use the committed ʿilal split with whole exposed cases moved to development.
Reuse all 219 old readings unchanged. Require intersecting IDs on each side.
Never infer law confirmation from silence. Compare local BGE-M3 and
multilingual-E5-large on development gold retrieval, maximizing both-side
recall within 5 P and 15 stopped, then witness recall, then BGE. Freeze
retrieval and the highest meaning floor retaining ≥95% of development
families before confirmation. Use the part 2 development split for 80 up
and 40 down pilot draws. Before sealed sampling exclude prior exposures and
mixed-split C units. Draw without replacement 200 per up stratum (two
Muṣannafs separately and uniform remaining records), 300 legal and 200
other C units down. Archive ordered packet manifests with content hashes
before reading. No scores, control flags or other readings in packets.

B assigns each unit the strongest shared candidate label (text, ruling only,
none), excluding the hidden random control. Repeat with either reader.
Report seven nonempty retrieval histories per accepted copy family within
query. For each pair of methods use Chapman's (a+1)(b+1)/(overlap+1)−1
on distinct positive queries, bounded below by the three-way union and
above by stratum size, then aggregate with design weights. Report the span
across pairs alongside found rates, flag zero overlap as unidentified.
Independent captures and homogeneous detectability within strata are
assumptions. Shared wording and ranking caps can violate both. This range
is a sensitivity analysis, not a confidence interval.

## Reader qualification

Hash-rank IDs with the seed, proportionally allocate 300 of the original
1,200 pair positions by stratum using largest remainders, take all 30
gold packets and 60 audit records. Repeated positions share one reading.
Test Haiku and gpt-6-luna independently against Sonnet medium and
gpt-6.3-astra low. Use pair three-way labels, gold candidate inclusion
by side and audit normalized speaker and teacher names. Require ≥90%
pooled item agreement on strong consensus, ≥85% recall separately on
consensus same-text pairs and gold witnesses, and nominal Cohen κ against
each reader ≥ baseline κ minus .05 on each task's common slice. Missing
or invalid answers cannot match or supply positives. Undefined gates do
not pass. Use qualifying cheaper reader per family, otherwise its original
strong reader. Fresh isolated processes, at most two concurrent batches per
family. Resume only unserved quota failures. Never adjudicate or reread.
