# Did the sayings climb?

## In plain words

*Post hoc interpretation of the registered results*

**A route can acquire a Prophetic attribution late while the saying already
circulates with it elsewhere.** In the 146 held-out disputes where both
forms were found, the Prophetic form appeared later than the stopped form
**11.5 percentage points more often** than expected after shuffling
attributions within books. Including other routes for the same Prophetic
saying brought that difference to **−0.5 points**, close to zero.

**Companions’ statements had Prophetic counterparts much more often than
Successors’ statements.** Where both readers agreed on the speaker’s level,
they found the same core text in **39.8%** of Companion records and **4.8%**
of Successor records. Including different sayings expressing the same ruling
raised those shares to **53.7%** and **11.4%**.

In 205 disputes with comparable carriers, Ibn Ḥajar ranked the carrier of
the rejected form lower **39.9 percentage points** more often than the reverse.
Because Ibn Ḥajar’s grades summarize the same critics’ judgments, A3
shows agreement between their case verdicts and their judgments of people
without independently confirming either ([ʿIlal T6](ilal.md#10-t6-trusted-against-distrusted-lines-in-trees-of-the-same-shape)
uses wording as an independent check).

**The fair samples cannot tell us which form generally came first.**
Starting with a stopped statement and searching upward gave the opposite
answer to starting with a Prophetic saying and searching downward.

| How often the Prophetic form appeared later, relative to the shuffle | Up from a stopped record | Down from a Prophetic saying |
|---|---:|---:|
| All dated twins | −15.5 points | +11.0 points |
| Legal subset | −14.6 points | +15.0 points |

The dates tell us which surviving book records a form first. A shared
text or ruling cannot establish who borrowed from whom.

## Registered comparisons

[Registration](climb_v2_predictions.md) · [Case allocation](../labels/climb/v2/cases.jsonl) · [Supporting tables](climb/v2-tables.md)

**Mixed evidence.** No account met its joint A1–A4 and B1–B2 conditions.
All differences below are percentage points relative to the registered
controls. The two order estimates always give route first and saying second.

| Account | Registered predictions | Held-out findings |
|---|---|---|
| S · backward growth | Raised later ≥10 above shuffle in every verdict group, concentrated second-century common links, grade contrast within ±5. Earlier stopped twin for ≥25% of legal Prophetic units, legal up gap ≥10 and legal order excess ≥10 both ways. | Overall +11.5 and −0.5. Concentration and k=2 met the margin, k=3 fell short. Grade contrast +39.9. Earlier twins 26.7%, legal gap +28.7. Legal order excess +15.0 down and −14.6 up. |
| R · parallel statements | Order within ±5, majority within 30 years, grade and concentration contrasts within ±5. Twin rates ≤⅓ in each domain. | Saying order near zero overall. Only 35/146 routes and 45/146 sayings within 30 years. Carrier and pivot contrasts exceeded the bands. Legal twin rates 43.5% up and 41.0% down. |
| C · transmission error | Rejected raised excess ≥10, preferred within ±5, gap ≥10. Grade contrast ≥10 and pivot excesses ≤5. Earlier legal twins ≤10%, little order outside linked rejections. | Rejection gaps +10.8 and +29.5, with only 11 preferred families. Only route met both individual order margins. Grade contrast met the margin. Pivot concentration, earlier legal twins and order outside linked cases exceeded the bands. |

## Reader selection

Each candidate made 18 fresh calls, ten for 300 pairs, six for 30 gold
packets and two for 60 audit records. Neither qualified. We therefore started with
Sonnet (medium) and gpt-6.3-astra (low). The gate requires 90% agreement on
consensus, 85% recall in each positive set and no κ loss above 0.05 on
any task against either reference.

| Candidate | Consensus | Same text | Gold witnesses | Decision |
|---|---:|---:|---:|---|
| Haiku | 536/594 (90.2%) | 122/130 (93.8%) | 86/105 (81.9%) | Fails witness recall and gold κ |
| gpt-6-luna | 511/594 (86.0%) | 117/130 (90.0%) | 77/105 (73.3%) | Fails consensus, witness recall, gold and audit κ |

Cells give raw agreement and Cohen’s κ. The audit counts two name fields
per record. Gold counts individual candidate IDs on their supplied sides.
Haiku returned invalid answers covering 19 gold decisions. These count
as misses. No batch was repeated.

| Slice | Sonnet–Astra | Haiku–Sonnet | Haiku–Astra | Luna–Sonnet | Luna–Astra |
|---|---:|---:|---:|---:|---:|
| Pairs, 300 | 85.0% / .744 | 83.7% / .719 | 88.3% / .796 | 83.0% / .714 | 85.0% / .744 |
| Gold, 240 | 98.8% / .975 | 83.8% / .694 | 84.2% / .703 | 88.3% / .756 | 87.1% / .732 |
| Names, 120 | 85.0% / .847 | 95.8% / .958 | 83.3% / .830 | 68.3% / .678 | 61.7% / .610 |

The gold slice was selected for positive joint findings. Across the full
[219 reused packets](../labels/climb/repair/gold_agreement.json), the
original readers agreed on 197 family decisions (90.0%, κ .790) and
1,707 of 1,854 witness decisions (92.1%, κ .826). Of 75 packets with
intersecting IDs on both sides, 67 belong to the target population.
[Qualification counts](../labels/climb/v2/qualification.json) and
[packet digests](../labels/climb/v2/bakeoff.jsonl) preserve the comparison.

### Reader routes and effort

On 13 December 2026 we moved only the remaining Sonnet calls from Claude
CLI to Antigravity CLI 1.5.30. Claude CLI recorded the alias `sonnet`.
Antigravity offered `claude-sonnet-5-5-medium` and `claude-sonnet-5-5-low`. We cannot verify that the
earlier alias resolved to precisely that version. Astra stayed on Codex
CLI at low effort throughout. Each process received its contract and blind
packet in an empty directory. The Antigravity reader used sandboxed print
mode. Its first call was a single unread item, batch 82. We kept that answer.

The [previous readings](../labels/climb/v2/reused-receipts.jsonl), B pilot,
A development and first 34 B confirmation batches used Claude CLI. In development, Sonnet
used medium except for six A batches, numbered 50–55 from zero.
Witness agreement in those six was 835/860 (97.1%, κ .814), compared with
13,700/14,120 (97.0%, κ .873) at medium. We used Antigravity at medium
for B batches 34–191. After a quota reset on 13 December, the owner requested
low effort from batch 192 onward. This changes the registered effort for
the final 59 B batches and held-out A. Antigravity served held-out A
batches 0–36. On 13 December, after its weekly quota ran out, the owner
authorized Claude Max via Claude CLI at low for unread batches 37–86.
Two [unserved attempts](../labels/climb/v2/unserved.jsonl) yielded no
reading. No completed batch changed routes. B was ordered
by stratum, so comparing routes also compares different mixes of books and
directions. These comparisons cannot isolate a model effect.

We counted a missing or invalid match as no positive evidence. One pilot
Sonnet item was missing. An Astra diagnostic decoding error lost the answers
for three sealed B-up items (587–589). They remain in the denominator.
We did not ask either reader to resolve a disagreement.

Each reader had 468 study calls (103 A development, 87 A held out,
27 B pilot and 251 B sealed), plus 18 calls per family for qualification.
Sonnet used Claude CLI for 214 study batches and Antigravity for 254,
excluding the two unserved attempts. Reused readings incurred no calls.
On the 629 held-out disputes sent, agreement was 572/629 on families
(90.9%, κ .776) and 12,247/12,580 on witnesses (97.4%, κ .891).
Witness agreement was 97.4% (κ .890) via Antigravity and 97.3% (κ .892)
via Claude CLI.

Across 17,600 sealed B candidate decisions, readers agreed on 16,762
(95.2%, κ .760). Claude CLI agreement was 95.0% (κ .716) over 2,608
decisions. Antigravity agreement was 95.3% (κ .767) over 14,992. Its
medium and low subsets gave κ .775 and .738 respectively. See the
[route and effort tables](climb/v2-tables.md) for the other fields.

### Search and the development check

We indexed 655,652 non-copy versions from the 730,207-version split. BM25
searched one query at a time. Name postings used identified members of the
chains. For A we added high-confidence ʿilal links and ranked witnesses
from the linked group through the pivot by overlap with named transmitters.
We combined reciprocal ranks from words, people and meaning, retaining
which lists contained each returned version. We reserved up to three
linked raised positions after the top hit, then gave priority to supported
early-book hits in rank order within the five and fifteen caps. When more
books qualified than there were slots, a date could still be missed.

Both local encoders processed normalized Arabic in batches of 32, truncated
at 128 tokens. We cached the vectors. The [first pass](../labels/climb/v2/initial-retrieval.json)
returned both sides for 33 of 67 previously located in-scope development
families with either model. Reserving linked positions brought multilingual
E5 large to 54/67 and BGE-M3 to 53/67. We chose E5, revision
`3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3`.
[Both model revisions and counts](../labels/climb/v2/retrieval.json)
are recorded. The same cases informed tuning, so this comparison is
optimistic about new cases.

All 67 had a named person match on each side. The registered highest
admissible cosine floor was therefore 1.0. In practice this made names
decisive for sending a case. Keeping a case for reading and retrieving the
right witnesses are distinct events. The former reached 67/67 while the
latter reached 54/67.

## Study A

The 1,726 verdict entries mentioning rafʿ and waqf reduce to 1,663 distinct
case and dispute keys in 1,256 cases. Thirteen keys have a case but no named
dispute. They remain in the denominator. Cases already seen in part 2 belong
to development. A missing witness counts against the find rate.

| Work | Development | Held out |
|---|---:|---:|
| al-Dāraquṭnī, ʿIlal | 793 | 483 |
| al-Dāraquṭnī, Tatabbuʿ | 15 | 25 |
| Ibn Abī Ḥātim | 158 | 133 |
| al-Tirmidhī | 25 | 31 |
| Total | 991 | 672 |

### A1 and A2 · Which form appeared first?

The readers had to agree on at least one version ID on each side.
They found **146/672 (21.7%)** held out and 237/991 (23.9%) in development,
or 383/1,663 combined. The search skipped 43 and 50 respectively.
Of the 526 held-out misses, 483 went to readers. Find rates ranged from
20.7% to 32.0% across works and 19.3% to 22.1% across verdict groups.
They were 19.4% in broad legal chapters versus 30.1% elsewhere.
The [selection tables](climb/v2-tables.md#study-a-held-out) show every
critic, work, direction and law group, including the small cells.

Route uses joint witnesses for the disputed transmission. Saying adds the
raised witnesses’ 3a text clusters, keeping the stopped side fixed. We
exclude copies. We shuffled raised and stopped labels within books 999
times, keeping shared versions together. Excess is the observed percentage
raised later minus the mean shuffled percentage. The 95% intervals resample
critic cases 1,999 times with the control mean fixed.

| Raised form | Later / tied / earlier | Shuffle later | Excess in points (95% interval) |
|---|---:|---:|---:|
| Route, all | 97 / 9 / 40 | 54.9% | +11.5 (+3.6 to +19.4) |
| Rejected | 67 / 4 / 22 | 57.3% | +14.7 (+4.9 to +23.7) |
| Preferred | 8 / 1 / 2 | 68.8% | +3.9 (−23.3 to +31.2) |
| Unresolved | 22 / 4 / 16 | 46.0% | +6.4 (−9.4 to +21.5) |
| Saying, all | 57 / 14 / 75 | 39.5% | −0.5 (−8.0 to +8.1) |
| Rejected | 42 / 9 / 42 | 39.7% | +5.4 (−4.7 to +15.8) |
| Preferred | 1 / 2 / 8 | 33.2% | −24.1 (−33.2 to −5.9) |
| Unresolved | 14 / 3 / 25 | 40.7% | −7.4 (−21.7 to +8.0) |

Rejected minus preferred excess was +10.8 points (−16.6 to +42.0) on
the route and +29.5 (+6.1 to +45.8) for the saying. The latter gap
owes much to early appearances in the small preferred group. Development
gave overall excesses of +9.7 and −7.5, with rejection gaps of +34.7
and +4.8. The size of the verdict contrast varied between samples.

### A3 · Who carried the rejected form?

**Post hoc interpretation.** Because Ibn Ḥajar’s grades summarize the same critics’ judgments, A3
shows agreement between their case verdicts and their judgments of people
without independently confirming either ([ʿIlal T6](ilal.md#10-t6-trusted-against-distrusted-lines-in-trees-of-the-same-shape)
uses wording as an independent check).

Restrict identities to high confidence and use positive Ibn Ḥajar rank
numbers. Remove a person named on both sides of the same dispute. A tie adds
zero. Intervals resample whole critic cases 1,999 times. A direction is
unresolved if the verdicts do not pick out one direction for the raised
form. A critic can still distinguish individual routes in that group.

The [held-out comparison](../labels/climb/v2/carriers-held.jsonl) covers
205/672 disputes, including disputes without a jointly located family.
Each dispute gets one vote averaging all pairs. The rejected carrier
ranked lower **39.9 points** more often than the reverse (30.5 to 49.2).
Development gave +30.6 (23.4 to 37.9) across 340/991.

| Raised form | All | Comparable | Lower minus higher, points (95% interval) |
|---|---:|---:|---:|
| Held out, rejected | 420 | 168 | +42.4 (32.0 to 52.6) |
| Held out, preferred | 57 | 16 | −0.6 (−37.0 to 32.3) |
| Held out, unresolved | 195 | 21 | +51.2 (26.8 to 73.1) |
| Development, rejected | 543 | 259 | +37.6 (29.1 to 46.4) |
| Development, preferred | 104 | 33 | +9.3 (−14.2 to 31.4) |
| Development, unresolved | 344 | 48 | +7.5 (−10.1 to 23.5) |

These are comparisons of rejected and preferred carriers in each row.
The restriction leaves 467 held-out and 651 development disputes without a comparison. Identification
and grading may be easier for the better documented transmitters.

### A4 · Where the accounts diverged

Of 144 identified pivots, the largest generation groups were 5 (34)
and 3 (33). Of 127 with dates, 109 died in 101–200 AH. The top 20
held 48.6% of positions against 28.4% when drawing another person from
the same raised chains. The pivot was a common link in the raised C unit
in 19.4% against 5.6% at k=2, and 11.1% against 4.1% at k=3. Both
exceed their shuffle ranges. Most pivots still fell outside either
common-link definition. Selection for disagreement may itself make a
frequently observed transmitter more likely to appear here.

### A5 and A6 · Law and the 204 AH split

Broad legal chapters gave route excess +12.1 versus +9.9 elsewhere,
and saying excess −3.1 versus +5.7. Narrow law gave +24.8 versus +9.4
and +4.8 versus −1.3. Only 20 families met the narrow definition.
Requiring consistent reader confirmation of the broad classification
left 63 legal and 39 other families. Their respective excesses were
+18.3 and +7.9 on routes, +0.4 and +4.3 on sayings. The contrast
depends on the definition. The preferred group is too small to settle
the within-verdict prediction.

Only four routes had a raised date through 204 AH. None was later than
its stopped form (−14.9 points), against 97/142 afterward (+12.6).
For sayings the figures were 2/51 (−17.9) and 55/95 (+8.8).
Grouping on the raised date itself limits how late it can be in the
early group. This comparison cannot establish a historical break.

### A7 · Page-located episodes

The [Schacht](../labels/ilal/replication/climb/schacht.yaml) and
[Motzki](../labels/ilal/replication/climb/motzki.yaml) catalogues distinguish
an order claim from the presence of two forms. Below are the joint readings
of packets 121–129. A failed search leaves a claim open.

| Episode | Printed page | What the two earlier readers located |
|---|---:|---|
| Conversion patronage | Schacht 161 | Both levels. The raised witness appears eight years earlier in this packet. The catalogue claim concerns the two attributions. |
| Penalties in mosques | 162 | No shared witness on either side. The sequence remains open. |
| Prayer at a grave | 165 | Neither side jointly located. |
| Inheritance by a killer | 166 | Neither side jointly located. |
| Written alms schedule | 167 | Stopped 3494300 alone. No paired date. |
| Friday bathing | 145 | Stopped first by six years in the packet, in the predicted direction. |
| Exchange rate for compensation | 145 | Stopped 14549601 alone. No paired date. |
| ʿAmr and Abū Jaʿfar | Motzki 184 | 22233800 and 22233900. Both are Prophetic attributions with a difference in the chain. |
| ʿAmr and Abū Salama | 184–185 | 21992700 and 21992800. The extra companion belongs to a comparison within one compilation. |

### Five worked families

The numbers below are version IDs grouped by surviving book date in AH,
limited to jointly accepted IDs. They describe the
search result before expansion to a wider text cluster. The next two after the held-out example come from the [gold file](../labels/climb/repair/gold.jsonl).
The two page examples are outside the critic denominator.

1. **Tashahhud, dq:0841 d1, held out.** Al-Bazzār (292, 16372900)
   gives a correction during prayer. Al-Ṭabarānī preserves both the
   Prophet teaching the formula (360, 28851100) and Ibn Masʿūd giving
   instructions (360, 28851300). The raised route comes first by 68
   years. Its wider text cluster reaches 179 AH.

2. **Afternoon prayer, dq:2582.** The accounts of how far someone could
   travel after prayer occur in two Muwaṭṭaʾ recensions (179, 3436200
   and 14739100). Aḥmad names the Prophet (241, 4915700). Further
   stopped readings appear in al-Bukhārī (256, 52000), Abū ʿAwāna
   (316, 8339400) and al-Bayhaqī (458, 14183300).
3. **Illness and expiation, dq:1451.** Maʿmar gives the stopped remark
   within a longer account (154, 26638100). Al-Ḥākim gives the short
   Prophetic statement (405, 7490300). Ibn ʿAsākir preserves a stopped
   statement again (571, 63891300). The earlier form continued to circulate.
4. **Conversion patronage.** Saʿīd b. Manṣūr gives the Prophetic rule
   (227, 11042300 and 11042400). Ibn Abī Shayba records stopped cases
   (235, 25523800, 25910700 and 25911200). Al-Dāraquṭnī (385, 11798900)
   and al-Bayhaqī (458, 14014400) give further raised accounts.
5. **Friday bathing.** Ibn Abī Shayba records the preference for bathing
   alongside the sufficiency of ablution (235, 23310300). Raised versions
   follow in Aḥmad (241, 5589700 and 5590000), Abū Dāwūd (275, 1662200),
   al-Tirmidhī (279, 1285500) and al-Nasāʾī (303, 2227900).

A separate tashahhud packet shows why intersection matters. In packet 4 one reader
selected 79100 and 79400 with 32059700 and 15840500. The other accepted
neither route. This packet contributes no family. It was never reread.

## Study B

### B1 · How often did readers find a twin?

For every base record or C unit, two readers independently compared 15
candidates and one hidden control. A twin requires agreement on the same
candidate and the same positive category. A text match takes precedence
over a separate ruling match within the same search. "Neither" includes
unresolved searches. The last column accepts a positive from either reader.

| Starting point | Sample | Same core text | Same ruling only | Neither | Either kind, 95% interval | Either reader |
|---|---:|---:|---:|---:|---:|---:|
| Stopped records | 600 | 16.2% | 8.7% | 75.2% | 24.8% (19.7–30.1) | 35.9% |
| Prophetic C units | 500 | 24.5% | 12.8% | 62.7% | 37.3% (33.2–41.8) | 51.7% |

These are weighted shares of the eligible sealed populations. The
[draw](../labels/climb/v2/sealed.jsonl) excluded earlier reader exposures
and mixed splits. Upwards, we drew 200 each from 6,214 records in
ʿAbd al-Razzāq, 12,199 in Ibn Abī Shayba and 121,013 elsewhere. Uniform
record sampling in the third stratum gives each book a chance proportional
to its size. Downwards, we drew 300 of 8,299 legal units and 200 of 6,296
others. Each observation represents its stratum size divided by the number
sampled. Intervals resample within strata 1,999 times. The [pilot](../labels/climb/v2/pilot.jsonl)
contributes no observations to these estimates.

| Group | Sample | Text | Ruling only | Any twin |
|---|---:|---:|---:|---:|
| ʿAbd al-Razzāq | 200 | 13.0% | 17.0% | 30.0% |
| Ibn Abī Shayba | 200 | 14.5% | 16.0% | 30.5% |
| Other books | 200 | 16.5% | 7.5% | 24.0% |
| Companion speaker | 189 | 39.8% | 13.9% | 53.7% |
| Successor speaker | 290 | 4.8% | 6.6% | 11.4% |
| Level unresolved | 121 | 7.7% | 6.4% | 14.1% |
| Stopped legal statement | 372 | 21.2% | 22.3% | 43.5% |
| Stopped non-legal statement | 189 | 13.8% | 1.0% | 14.8% |
| Law unresolved | 39 | 15.2% | 14.3% | 29.6% |
| Prophetic legal chapter | 300 | 23.0% | 18.0% | 41.0% |
| Other Prophetic chapter | 200 | 26.5% | 6.0% | 32.5% |

The legal contrast changes with the question. In B-up the inclusive gap
is 28.7 points, but the text-only gap is 7.4. In B-down legal chapters
have *fewer* text matches and more ruling-only matches. A ruling match
cannot by itself show a saying changed speakers. The [companion breakdown](climb/v2-tables.md)
keeps multi-companion units together and shows the small denominators.

#### Post hoc · Whose stopped statement did B-down find?

The 188 Prophetic units with a joint match yielded 623 accepted pairs.
Each pair carries the sampled unit’s population weight (8,299/300 in
legal chapters and 6,296/200 elsewhere). Each row divides by the total
weight of its accepted pairs. The source codes the stopped version as
Companion (C) or Successor (S). B-up above uses the readers’ judgments
instead. A ruling-only pair can occur alongside a separate text match.

| Chapter | Joint match | Pairs | Companion | Successor |
|---|---|---:|---:|---:|
| All | Either | 623 | 73.7% | 26.3% |
| All | Same text | 364 | 74.6% | 25.4% |
| All | Same ruling only | 259 | 72.3% | 27.7% |
| Legal | Either | 415 | 77.6% | 22.4% |
| Legal | Same text | 191 | 80.6% | 19.4% |
| Legal | Same ruling only | 224 | 75.0% | 25.0% |
| Other | Either | 208 | 66.8% | 33.2% |
| Other | Same text | 173 | 68.8% | 31.2% |
| Other | Same ruling only | 35 | 57.1% | 42.9% |

Counting each sampled unit once instead, B1 gives text priority over
ruling. Within that category, 57.7% of matched units had only Companion
witnesses, 23.2% only Successor witnesses and 19.0% both, after weighting.
The [post hoc breakdown](../labels/climb/v2/b-posthoc.json) gives both
denominators by chapter and match type.

### B2 · Which form appears earlier?

Of 300 legal units, 123 had a stopped counterpart. **80 of 300 (26.7%,
95% interval 22.0–31.7%)** had one in an earlier surviving book. The
Prophetic witness came first for 38, four tied and one pair lacked a
date. Among the 122 dated legal twins the raised form came later in 65.6%,
against 50.6% under the book shuffle. That is +15.0 points (6.9 to 23.3).

| Starting point | Dated twins | Weighted raised later | Book shuffle | Excess in points (95% interval) |
|---|---:|---:|---:|---:|
| Stopped record | 168 | 30.1% | 45.6% | −15.5 (−25.3 to −4.7) |
| Stopped legal statement | 120 | 36.3% | 50.9% | −14.6 (−27.4 to +0.5) |
| Prophetic C unit | 187 | 61.1% | 50.1% | +11.0 (+4.1 to +17.8) |
| Other Prophetic chapter | 65 | 53.8% | 49.3% | +4.5 (−8.4 to +16.4) |

Starting with a stopped record fixes one stopped date and allows multiple
raised hits. Starting with a Prophetic unit uses the earliest date in that
cluster and allows multiple stopped hits. The two samples also give different
weights to frequently transmitted sayings. The other-books stratum accounts
for 87% of the eligible up records. Only 11 of its 48 dated twins had the
raised form later. These differences make the two clocks sensitive to the
starting population and search design.

Only three B-up twins and no B-down units met the high-confidence test for
an explicitly linked raised rejection. That leaves too few to estimate a
separate rejection effect. Outside those three, B-up excess was −15.9
points. B-down remained +11.0.

#### Post hoc · One version on each side

We kept the version presented for each sampled item and the single
highest-ranked jointly accepted twin across both match types. We reversed
the blind presentation shuffle using its seed and verified the hidden
control in all 1,100 packets. We used retrieval rank before presentation,
without choosing by date. We compared only those two non-copy versions’
book dates, expanding neither side. One B-down pair lacked a date.
We kept B2’s design weights, legal subsets, 999 within-book shuffles and
1,999 stratified bootstrap resamples.

| Starting point | Dated pairs | Prophetic later | Shuffle | Difference in points (95% interval) |
|---|---:|---:|---:|---:|
| Up, all | 168 | 41.7% | 48.2% | −6.5 (−17.4 to +5.0) |
| Down, all | 187 | 38.9% | 54.6% | −15.7 (−22.3 to −9.0) |
| Up, legal | 120 | 46.8% | 50.6% | −3.8 (−17.7 to +12.3) |
| Down, legal | 122 | 41.0% | 57.4% | −16.4 (−24.7 to −8.2) |

**The directions now agree in sign.** The Prophetic form appeared later
less often than expected in all four comparisons. Both upward intervals
include zero. The downward sample already starts with the earliest eligible
Prophetic version of a cluster. Limiting it to one stopped match removes
the chance to take the earliest of several stopped dates. The two samples
still start from different populations. The change of sign in B-down shows
why the chronology depends on the comparison rule.

[Post hoc pair ledger](../labels/climb/v2/b-posthoc-pairs.jsonl) ·
[Post hoc calculation](../src/itibar/climb/posthoc_v2.py)

### B3 · What could the search have missed?

No hidden random control received a joint positive label in 1,100
searches. A random control is easier to dismiss than a close alternative.
The [overlap counts](climb/v2-tables.md) record all seven combinations
of meaning, words and people. We counted positive queries once per method,
applied the Chapman estimate to each pair within each stratum, bounded
estimates by the observed union and stratum size, then weighted the lower
and upper estimates. A pair with zero overlap cannot estimate the missing
share.

| Search | Found | Pairwise capture estimates |
|---|---:|---:|
| Up | 24.8% | 24.9–25.4% |
| Down | 37.3% | 37.7–38.6% |

These narrow spans are sensitivity estimates. They assume independent
captures and equally detectable cases within each stratum. All three
methods share a capped list, and prominent transmitters and distinctive
words may make the same cases easy to retrieve. Cases that all three miss
cannot appear in their overlaps. The ranges do not bound that error.

In [held-out A](../labels/climb/v2/b-recall-held.jsonl), B-up recovered a
raised witness in the top 15 from at least one stopped witness in **121/146
families (82.9%)**, short of the registered 85%. It succeeded for 315/404
individual stopped witnesses. This checks known disputes, whose wording
and transmission may differ from the fair sample.

The up search recovered a raised witness in 180 of 237 previously located
development families (76.0%, below the 85% target). It succeeded for
409 of 561 searchable stopped witnesses. An additional 18 lacked a
unique searchable alignment. [Witness-level checks](../labels/climb/v2/b-recall-dev.jsonl)

### B4 · Whose statement was it?

The readers agreed on the written speaker in 517 of 600 records (κ .859)
and on level in 536 (κ .819). They supplied the same usable speaker in
505. Common normalized strings included ʿAṭāʾ and Ibn ʿUmar (32 each),
Ibrāhīm (30), Ibn ʿAbbās (29) and al-Ḥasan (19). These are unweighted
counts of names. A name need not resolve to one individual.
The parser matched the joint reading in 170 of 245 comparable records
(69.4%, κ .688). [Speaker counts and parser comparison](../labels/climb/v2/b-sealed-analysis.json)

In ʿAbd al-Razzāq, 26 sampled answers named ʿAṭāʾ with Ibn Jurayj as
teacher. Motzki’s p. 140 comparison needs a defined set of answers and
the authorities each answer cites. The reader contract supplied names,
level and law, without classifying citations within answers or resolving
namesakes. Those 26 cannot supply that denominator.

## Where the earlier tests went

| Earlier test | Destination |
|---|---|
| T1 · order | A1, A2, A5, B2 |
| T2 · shared narrator | A4 |
| T3 · critics | A2–A4 and B2 |
| T4 · counterparts | B1 and B3 |
| T5 · after 204 | A6 |
| T6 · connected later | [ʿIlal §17.5](ilal.md#175-t3-by-defect-and-direction), broken preference −12.1 and −10.1 points. No new test. |
| T7 · source profiles | B4, subject to comparable denominators |
| T8 · region | No population test. Named examples only in A7. |
| T9 · wording changes | Dropped |
| T10 · replication | A7 |

## Limits

A twin is a reading of a shared core or rule. It cannot establish common
origin or the direction of borrowing. First written means earliest surviving
book in the available set. Loss, selection and uneven coverage can all
change that date. The critics’ cases cannot show a raising that left no
trace of a stopped form. B-down can count sayings without a located
counterpart, but cannot distinguish complete loss from an independent
Prophetic statement.

## What we did not think to ask

How often does the earliest stopped witness survive in a narrative while
the raised one survives as a short rule? The illness example suggests a
way to measure the role of excerpts. The present reading contract allows
both wrappers but does not classify which one was shortened.

## Development history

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

**Rebuilt on 18 December 2026.** The development tables in the dataset were rebuilt with the eight chains corrected in
D269. Only rows that use six of those chains changed. No selected cutoff, gate, control or result did, so the numbers
below are the same as [at 4ab188b](https://github.com/haseeb-crescent/itibar/blob/4ab188b/reports/climb.md).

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

[Full grid](../labels/climb/calibration.json). In the dataset’s copy, `climb/pairs/calibration.json`, rebuilt on 18 December 2026, only the two entries at θ = .60 differ, because of a rounding fix made on 12 December. The selected cutoffs are the same. Sampling probabilities weight each resolved pair. Intervals resample blocks 999 times with θ fixed. Both point estimates meet their registered precision cutoffs. The recall denominator contains only retrieved candidates. Losses before retrieval and further losses during complete-linkage clustering are outside these intervals. The inclusive threshold does not by itself establish a common ruling.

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
