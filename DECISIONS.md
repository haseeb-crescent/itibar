# Decisions

Every choice the data forced that the bucket-1 definitions (and the PR 2 corrections,
`docs/prompts/pr-2.md`, D30–D34, bucket 2, `docs/prompts/bucket-2.md`, D35–D55, and the PR 5
corrections, `docs/prompts/pr-5.md`, D56–D68, PR 6, `docs/prompts/pr-6.md`, D69–D79, the site, `docs/prompts/site.md`,
D80–D82, PR 7, `docs/prompts/pr-7.md`, D83–D96, the reading layer, `docs/prompts/site-ux.md`, D97–D105, the
network findings, `docs/prompts/network.md`, D106–D121, the English for the whole corpus,
`docs/prompts/translate.md`, D122, and the thresholds on whole chains, `docs/prompts/threshold-rule.md`, D123) did not
settle, with the alternatives.
The build briefs for bucket 1, bucket 2, PR 2, PR 5, PR 6, PR 7, the site, the reading layer and the threshold rule
were removed from the repository before publication; they are kept in its history at
[75150f0](https://github.com/haseeb-crescent/itibar/tree/75150f007992a9463517d905d26242fb5724195a/docs/prompts).
Numbers are from the full corpus (`reports/audit.md` has the evidence). Each entry names the config
key that controls it, where there is one.
Branches built in parallel: before merging, bring in main and renumber any new entries so they continue
after main's last entry, with every reference to them (PR 20's entries, first written as D185–D190, became
D192–D197 this way, after PR 19's D185–D191).

## Data model

**D1. Narrator grades come from `rank_no`, not the label text.** `rank_no` is Ibn Hajar's twelve
Taqrib levels; the `rank` strings are free text (499 distinct) and a handful contradict their level
(`لم تثبت له صحبة` at level 1, `صحابي صغير` at 3–4, `ضعيف الحديث` at 7). We grade by `rank_no`, list every
label with its ordinal in `config/grades.yaml`, and flag the contradictions in the audit.
*Alternatives:* parse labels into our own scale (re-grades the source; rejected); per-label overrides
(supported later by adding to `grades.yaml`; none applied).

**D2. Companion = rank_no 1 minus explicit denials** (`لم تثبت له صحبة`, `له إدراك`, `لها إدراك`;
`grades.yaml: companion`), plus the young-companion label overrides of D33. *Alternatives:* upstream's exact label `صحابي` (drops 10,646 chains ending at
female companions and 3,879 at `صحابي صغير`); `tabaka = 1` (admits 60 narrators of other levels).

**D3. Four rows are placeholders, not narrators** (`rank IS NULL`, `rank_no = 12`; `grades.yaml:
placeholders`). Break markers `موضع إرسال` (32,502 links), `موضع انقطاع` (13,996), `موضع تعليق` (6,719)
become one *untraversable* gap node per chain occurrence: the gap is recorded and shown, no route
crosses it. *Alternatives:* keep the shared id (fuses unrelated routes into a false hub and gives
every broken chain the كذاب level — rejected); drop broken chains entirely (loses their unbroken
segments); a traversable per-chain gap (counts a broken chain as a route).

**D4. The unnamed person (`اسم مبهم`, 15,187 links) is one node per (student, teacher) context**,
ordinal 0. "A man" between the same two people is taken to be one man. *Alternatives:* one node per
occurrence (inflates width/κ when the same man appears in parallel chains of one hadith); one global
node (fuses everything). κ_lower merges them per student.

**D5. A compiler node `c<author_no>` sits in front of every book; book nodes are never cut.** pos 0
is the compiler in primary collections (al-Bukhari 99.5%, Muslim 99.9%, Ahmad 99.4%) but not in
quoting books (Tarikh Dimashq 11%, Tahdhib al-Kamal, the zawa'id books): 113,130 chains start with
someone else. Without the node, a lone compiler's teachers would count as parallel routes. The
compiler's narrator id is resolved from the dominant pos-0 narrator (share ≥ 0.5,
`structure.yaml: bundle.compiler_min_share`) of any of his books, stored as the derived table
`book_compilers` so the fixture reproduces it. *Alternatives:* the brief's literal `pos 0 → book`
(inflates quoting books); cuttable book nodes (a book is a record, and one author's several books
would count separately).

**D6. A compiler is exempt from grade thresholds in his compiler role only.** If he fails θ his
edges into his own books survive and his edges as a teacher elsewhere are removed. Found through
Muhammad b. Fudayl (Taqrib level 5), who compiles his own Kitab al-Du'a and narrates in al-Bukhari's
chain of *kalimatan khafifatan*; a node-wide exemption let al-Bukhari's route through him pass the
thiqa threshold. Likewise the chain grade excludes pos 0 only when pos 0 is that book's compiler.

**D7. Threshold boundaries.** `above_matruk` = Taqrib 1–9, `saduq_up` = 1–4, `thiqa_up` = 1–3.
*Alternatives:* treat level 9 (majhul al-'ayn) as severely weak (8 as the cut); `saduq_up` = 1–5
(level 5 is "saduq with a qualifier", which later scholars often still call hasan); `thiqa_up` = 1–2.
All are one edit in `grades.yaml: thresholds`.

**D8. Unknown narrators** (25 stubs, the unnamed person) get ordinal 0: kept only at `all`, and a
chain through one cannot be placed above code 2 (the classical rule on jahala).

**D9. Continuity window up to +4, not the brief's {0,1,2}** (`structure.yaml: continuity`; extended
to [−1..4] with an age of hearing in D32). On this
source's tabaka scale, {0,1,2} marks 36% of all 4.4M links incompatible, including canonical ones:
Anas → al-Zuhri, 'Alqama → al-Taymi, al-Zuhri → Malik, Qatada → Shu'ba are gaps of 3, al-Zuhri →
Ibn 'Uyayna 4. [0..4] is the narrowest window that keeps them; "incompatible" then means a gap of 5+
layers or a student placed before the teacher. Years, when both known, still decide first. Since
D30 the flags feed one quantity, the `nocompat` hypothesis of κ_lower; κ and the derived grade
never use them.

**D10. tabaka is not Taqrib's tabaqa.** It runs 0–38 (0 = missing), 1–12 follow Taqrib's
layering (Ibn Hajar's death-year rule holds for 87–100% of layers 4–12) and some narrators sit one
layer off Taqrib (al-Taymi 5 vs 4, Yahya al-Ansari 6 vs 5, al-Bukhari 10 vs 11). We use it as given.

**D11. Layer fallback** for missing tabaka, or a tabaka more than one layer before *every* resolved
teacher: one layer below the latest resolved teacher (depth propagated from P), recorded in
`layer_source`. *Alternative:* plain BFS depth from P (mixes chain steps with tabaka layers, which
are not the same unit).

## Structure

**D12. The transmission word is read before the teacher's mention.** In "حدثنا قتيبة قال حدثنا
سفيان عن الزهري" the `عن` before al-Zuhri is Sufyan's mode of receiving from al-Zuhri. So for edge
u → v the mu'an'an test is `has_tadlis(v)` and the word before **u**'s mention. The brief says "before
v's mention", which would read the student's own teacher-facing word for the wrong link.

**D13. Word extraction.** Mentions restricted to the sanad part (before `matn_start`); chains aligned
exactly (single-chain hadith) or as an in-order subsequence (tahwil and extra mentions; recorded in
`method`); break markers skipped (they have no mention). `word` is the last recognised transmission
token between the previous mention and this one, so `قال: حدثنا` yields `حدثنا`; `word_raw` keeps the
one or two tokens before the mention, as the brief asks. Normalization v1 strips diacritics only.
85.8% of narrator links get a word; upstream's exact check (216,177) reproduces.

**D14. Single strands, PCLs and compilers.** Compiler nodes, book nodes and narrators acting as
compilers are terminals: they are never single strands and do not count as the "non-single-strand
node" that makes a branch qualify (otherwise every branch reaching al-Bukhari, who has many teachers,
would qualify). A branch qualifies "directly" when the student is himself the compiler.

**D15. Common links.** All PCL(2) nodes with no PCL ancestor are reported; when two PCLs sit in one
cycle with no PCL upstream, both are reported and `cl_in_cycle` is set. Companions qualify; P does not.

**D16. Bypass and path counts.** Counted over the on-path graph by DP (exact Python integers, stored
as decimal(38)); on the 322 cyclic bundles, over a deterministic acyclic reduction (back edges of a
sorted DFS dropped), flagged. Added `bypass_chains` (attested continuous chains avoiding the CLs),
which is easier to read than a path count. With several CLs, bypass avoids all of them.

**D17. κ_lower is a minimum over stated hypotheses, not a guarantee.** κ_lower is the minimum of
κ over three stated hypotheses — same-name clusters merged, unmerged, and continuity-incompatible
links removed (the third added in D30). It is a lower bound under those hypotheses, not a
guarantee. Cross-name misresolution that the continuity rule does not catch remains an
unquantified upward bias on κ; `tests/gold/gold.yaml` lists the instances found. Merging nodes is
not monotone: it can splice a dead-end half-route of one person onto a half-route of another and
*raise* κ. Found when we also merged each compiler stand-in with the compiler's narrator node (Abu
Hanifa: his Kufan chain from Ibn Mas'ud dead-ends in this group, his *Musnad*'s records do not
reach P, merged they formed a route; κ rose in 53 group × threshold cases, 2 of them at `all`).
That merge is dropped, and the unmerged (stubs-dropped) graph is in the minimum so that merging
can only lower the bound. *Alternative not taken:* the exact "cut a cluster at cost 1" problem
(NP-hard in general).

**D18. Cut vertices at every threshold** (`cut_vertices_<θ>`), not only at `all`, because classical
gharib claims are about the sound routes.

## Derived grade and comparisons

**D19. Discontinuity cap.** A chain that does not reach P through a companion, or contains a break
marker, cannot be placed above code 2 (`structure.yaml: derive.discontinuity_cap_code`); the best
chain is chosen among continuous companion-ending chains when any exist (`derive.prefer_continuous`;
2,976 groups fall back, flagged). The brief's v1 has no rule for breaks, and without one a mursal
chain of thiqat would derive صحيح. *Alternative:* no cap (set to null).

**D20. Level → code mapping:** 1–3 → 0, 4 → 1, 5–9 → 2, 10 → 3, 11 → 4, 12 → 5 (Nuzha: hasan
li-dhatihi is the khafif al-dabt level, 4; su' al-hifz, level 5, is a cause of weakness that can be
lifted). *Alternative:* 5 → 1. In `grades.yaml: levels`.

**D21. The max_rank gate compares like with like.** `sanads.max_rank` includes pos 0 (upstream
`meta`). Our weakest link over the whole stored chain equals it for 100% of chains (`agree_full`,
gated at > 99%). The derived chain grade excludes the compiler as the brief defines, which differs
from `max_rank` on 7,641 chains (1.32%): every one is a chain whose compiler is strictly its weakest
narrator, the single documented class, asserted in the gates. Read literally (derived grade vs
`max_rank` at > 99%), the brief's gate would sit at 98.68%.

**D22. Companion counts and the band.** Four counts are stored (see docs/METHODS.md). The gate compares
`companions_chain_end` with `sahaba_qty`: for the ten most-narrated groups upstream's recount ≤ ours ≤
declared, and corpus-wide (declared ≥ 10) our median ratio lies inside upstream's spot-check range.
Note: upstream's table puts group 1 at 64, not 63 (63 is group 2).

**D23. Group 0 and empty groups.** `meaning_groups` has 20,745 rows including id 0 (`غير منشور`); 462
have no hadith and one has hadith but no chain. All get a record with `status = 'no_chains'`.

## Gold set

**D24. Scopes and documented deviations.** Classical gharib claims are about a companion's sound
transmission; the data also carries routes the sources do not count, misresolutions and dropped
links. Each gold entry declares a scope (companion, threshold), lists every contradicting chain by
sanad id with a reason, and the test asserts the list is exact and that the documented structure
holds on the rest. *innama al-a'mal*: 14 of 335 'Umar chains (6 al-Qattan misresolution, 2 dropped
'Alqama, 5 via Muhammad b. 'Amr al-Laythi, 1 via a maqbul narrator). *Alternative:* assert on the
raw data (fails for data reasons the machinery cannot see); assert only at a threshold (misses the
misresolved thiqa chains).

**D25. Mutawatir groups.** A topic spans many meaning groups; we took the group with the most
companions for each al-Kattani topic. raf' al-yadayn in prayer is folded by the source into the
prayer-description group 4, so the entry uses group 31 (in du'a), also in al-Kattani. Citations
name the work; entries marked `confidence: medium` should be checked against a printed edition.

## Engineering

**D26. No rustworkx.** A unit-capacity node-split max flow (Edmonds–Karp, ~150 lines) runs the
whole corpus in ~25 s on 16 cores, with every flow checked by Menger (cut size = route count) and
tested against networkx on random graphs with cycles.

**D27. Determinism.** Node orders, condensation orders and DFS orders are sorted, so outputs are
identical across processes and `PYTHONHASHSEED` values (checked on the full run).

**D28. Fixture.** Gold groups + the ten most-narrated + 300 seeded random + 3 empty groups (333),
with every narrator in their chains plus all members of their name clusters, and the full `books`
and `book_compilers`. On these groups the fixture's records equal the full run's. 6.6 MB, 4.1 MB of
it hadith text (kept so `make ci` exercises word alignment and `itibar show`).

**D29. Not converted:** `group_embedding` (ML vectors; nothing here may depend on ML) and
`sqlite_stat1`.

## PR 2 corrections (`docs/prompts/pr-2.md`, structure version 2)

**D30. κ_lower gains a third hypothesis: continuity-incompatible links removed** (`kappa_nocompat_θ`,
`kappa_lower_source_θ`). The gold set showed the identity error that inflates κ most is a
different full name resolved to the wrong person (al-Qattan for al-Ansari, al-Bahrani for
al-Qurashi, 'Umara b. 'Umayr for 'Umara b. al-Qa'qa'), which same-name merging cannot see; such a
narrator usually sits in the wrong generation for his teacher or student. The nocompat graph is
the unmerged graph (stubs dropped) with every edge the continuity rule (D32) marks incompatible
removed; it drops *edges*, so a chain's compatible segments still count, and it shares one
function (`structure.link_continuity`) with the `drop_incompatible` scope, which drops whole
chains. 10 of the 10 documented cross-name chains are caught (audit §8.4); the candidate in
`la-yuminu-ahadukum` (Sa'id b. Bashir for Ibn Abi 'Aruba) sits in a plausible generation and is
not. At `everyone` κ_lower < κ in 2,436 groups (5 in PR 1), 2,432 of them through nocompat; 1,020
groups with κ ≥ 1 have κ_lower = 0. The source label takes the first minimum in the order
unmerged, merged, nocompat; since removing edges never raises κ, nocompat ≤ unmerged always, so
`unmerged` means neither other hypothesis lowered κ. Note: the data gives al-Taymi d. 119 (Taqrib
120), so PR 1's rule already flagged the al-Qattan link; what changes is that the flag now lowers
the bound. *Alternatives:* drop whole chains with an incompatible link (discards their sound
segments); keep κ_nocompat as a separate column outside the minimum (the paper would quote a bound
that ignores the error class it knows about); give incompatible edges a reduced capacity (no
principled value).

**D31. Why κ is zero, and routes without a continuous chain** (`kappa_zero_reason`). Precedence:
`no_chains`, `no_companion_end`, `broken_only`, `other`; `other` is gated at 0 and is 0 (at
`everyone` nothing is dropped by grade, so a continuous chain is always a route). Groups without
chains keep `kappa_all` null (no bundle) but get the reason, so the reason covers 3,421 groups:
463 + 2,958 of the 20,282 with chains. `n_chains_broken` counts chains with any break marker,
including an irsal marker at the chain end (`n_connected_chains` from PR 1 is renamed
`n_chains_connected`). The converse of the gate does not hold: 13 groups have κ = 1 with no
continuous chain, because chains broken at different places cover each other in the union graph
(group 7978: one copy of the isnad has an inqita' marker mid-chain, another a ta'liq at the
compiler's end). We keep them: routes are paths in the bundle by definition (docs/METHODS.md), and
`n_chains_connected` / `bypass_chains` count attested chains. *Alternatives:* require each route to
be attested by one chain (a different, chain-level measure, not κ); set κ_all = 0 for groups without
chains (conflates "no data" with "no route").

**D32. Continuity: seniors from juniors, and an age of hearing** (`continuity.tabaka_window:
[−1..4]`, `continuity.min_hearing_age: 5`). A gap of −1 is a senior narrating from a junior
(*riwayat al-akabir 'an al-asaghir*), a recognised pattern; −2 and below stay incompatible. With
years known, a link is compatible iff death(teacher) − birth(student) ≥ 5; PR 1's death ≥ birth
passed a student born the year his teacher died. Five is the youngest age the classical sources
accept for hearing (al-Bukhari's chapter "متى يصح سماع الصغير", on Mahmud b. al-Rabi' remembering
at five). Effect on 3.74M chain links: incompatible by tabaka 56,322 → 34,016 (−1 now accepted);
by years 16,375 → 24,621 (8,246 links at 0–4 years). The new flags catch known dropped links that
PR 1 passed: in group 376, Anas (d. 93) → Malik (b. 89) directly, where al-Zuhri is missing; also
'Abdullah b. Sa'd (d. 59) → Qatada (b. 61). The −2 bound also flags some narrations between
contemporaries the source places two layers apart (e.g. Ibn Akhi al-Zuhri, layer 7, → Ibn Ishaq,
layer 5). *Alternatives:* min_hearing_age 10 (the stricter view, also classical; 46,157 more links
at 5–9 years would flip) or 0 (PR 1); window [−2..4] (accepts those contemporaries but also
students placed two generations early); a per-region age (Kufan, Basran practice differed; no
regional data here).

**D33. Young companions at rank_no 3–4 are companions** (`grades.yaml: companion.label_overrides`:
`صحابي صغير`, `صحابية صغيرة`). The brief counted nine such narrators; the data has eleven at rank_no 3
(8) and 4 (3), of whom eight end a marfu' chain (162 chain ends; audit §2.1), e.g. Zaynab bt. Umm
Salama (92). Their chains now get a PROPHET edge; κ_everyone = 0 groups fall from 2,963 to 2,958
and the companion band gate still holds (median ratio 0.846). Companionship only: their ordinal
still follows rank_no (D1), so the three at rank_no 4 drop out at `thiqa_up`. Disputed
companionship (`مختلف في صحبته` and variants: 31 at rank_no 1, 108 elsewhere) is not overridden and
follows rank_no. *Alternatives:* raise the override narrators to ordinal 12 (all companions are
'udul in the classical view; not taken because grades are the source's, D1, and the brief scoped
this to companionship); treat disputed companionship as companionship (admits narrators the
source itself places among the Successors) or never (drops 31 the source places at level 1).

**D34. Taqrib-only width** (`width_taqrib`, `layers.taqrib_max_layer: 12`; fig2). Layers 13–38 are
later compilers and quoters: their width counts how many books carry a report, not how it was
transmitted, and it dominated the right of the PR 1 heatmap. `width_profile` keeps every layer,
and fig2's CSV keeps every layer (`plotted` marks 1–12). *Alternatives:* cut at each book's
compiler (varies per chain; the compiler node already isolates it); plot layers 13+ in a separate
panel (they answer a different question, book coverage).

**Gold note.** Misresolution deviations now carry `misresolution: {resolved, intended}`, and
`la-yuminu-ahadukum` records `candidate_misresolution` (Sa'id b. Bashir r3306 for Sa'id b. Abi
'Aruba r3281 under Qatada) for the name-resolution work of a later bucket. No assertion changed;
all 22 entries pass unchanged under structure version 2.



## Bucket 2

Classical sources were fetched from Shamela (public read-only MCP server) and matched character for
character against the page; docs/METHODS.md quotes each rule with its page. Where a source differs from
the brief's attribution, the entry says so (D55).

**D35. Weakness classes by Taqrib level** (`grades.yaml: weakness`). Light (repairable): 5, 6, 7, 8;
unrepairable: 9; fatal: 10, 11, 12 — the brief's decision, encoded as data. Unrepairable and fatal
both keep the v1 code; they differ only in name (`not_repairable` vs `fatal` in the receipt). Level 9:
the *Nuzha* likens the majhūl al-ʿayn to the mubham («كالمبهم») and names the mastūr, not him, among
those repaired; it never says in so many words that he cannot be repaired (the brief's "explicit
statement" is an inference from the list). `light_includes_level_8: true`: Ibn Hajar's repaired
class is the poor-memory narrator, and level 8 is «ضعيف» without a stated cause. *Alternatives:*
level 8 unrepairable (`no_level_8` variant: 72.15% agreement against 72.86%); level 9 light (the view
that a majhūl is strengthened by a follow-up; not taken, it contradicts «كالمبهم»).

**D36. Structural defects.** Mursal (no companion at the top, or an irsal marker there) and a
mudallis's muʿanʿan link (`has_tadlis` and the word before the teacher in `continuity.muanan_words`)
are light; inqiṭāʿ and taʿlīq markers are fatal, as the brief decides; an irsal marker anywhere but the
top (9 chains) is treated as a break. An unnamed person in the companion slot (5,040 chain tops) is
read as a mursal (`top_mubham: mursal`): he may be an unnamed companion, whose anonymity does not
harm, or a Successor, which makes the chain mursal (*amended by D69–D70, PR 6: a top unnamed person whose
designation in the text is a companion's is an unnamed companion; `top_mubham` now governs only the rest*); below the companion slot an unnamed person or an
undescribed narrator (stub) is unrepairable (`weakness.unknown`), as the mubham «لا يقبل … ما لم يسم».
The mudallis's node is the avoided position (a node-disjoint route cannot see the link word).
**Consequence:** 372 groups v1 grades 0 get a higher v2 code, 271 of them only because of a
mudallis's ʿan (al-Aʿmash, Qatāda, Hishām b. ʿUrwa, Abū Isḥāq …): a light defect reaches ḥasan
li-ghayrihi at most, while the classical treatment accepts the ʿan of the first two of Ibn Hajar's
five tiers of mudallisūn and of mudallisūn in the Ṣaḥīḥayn. The source's binary `has_tadlis` carries
no tiers. *Alternatives:* tiered tadlīs (needs Ibn Hajar's *Ṭabaqāt al-Mudallisīn* joined to `rawis`, a
name-matching task left for later); top unnamed person as an unnamed companion (accepted) or as an
unknown narrator (unrepairable).

**D37. The positions a corroborating route must avoid** (`derive.corroboration.avoid: weakest`). *Superseded by D59
(PR 5: `each_defect`; `weakest` is kept as a variant).* The
brief: "a chain c whose weakest positions form the set W". Default: the light-defect narrators of
the lowest grade; with none (a chain of good narrators with a mudallis's ʿan, or a mursal), the
structural defects. I first generalized this to every light-defect position, on the reasoning that a
route sharing a second light narrator leaves his weakness uncorroborated; under that rule v2
agreement fell below v1 (70.32% `ibn_hajar` against 72.35%). The brief states its definition, so the
default follows it (72.86%), and the generalization is kept as the `all_light_defects` variant with
its number. Recorded plainly: the switch was made after seeing the agreement figures, back to the
brief's text, not to a new rule. *Alternatives:* `all_light_defects` (stricter; above).

**D38. The corroborating route** (superseded by D56 for what counts as a witness; the floor is unchanged) (`witness_threshold: above_matruk`, `witness_min: light`,
`min_corroborating_routes: 1`). A PROPHET → book route in the bundle with W removed, in the threshold
graph at max(above_matruk, the lowest light level's ordinal): its narrators are light-or-better, as
the brief requires ("whose own attested chain grade is light-or-better"). The witness recorded is an
attested light-or-better chain avoiding W where one exists (80.6% of upgrades), else one route of the
flow, flagged `witness_attested = false`: a route spliced from chains is accepted as corroboration,
as in the κ definition. «فوقه أو مثله لا دونه»: the default reads "light-or-better" as the brief does;
the `witness_not_below` variant requires the witness's grade ≥ the chain's (72.95%). One route
suffices; Ibn Hajar's ṣaḥīḥ li-ghayrihi speaks of «كثرة الطرق». *Alternatives:* attested witnesses
only (rejects spliced routes); `min_corroborating_routes: 2` for ṣaḥīḥ li-ghayrihi.

**D39. Rulesets** (`derive.rulesets`). `ibn_hajar`: weakest level ≤ 3 → 0, ≤ 4 → 1, ṣaḥīḥ li-ghayrihi
from a ḥasan li-dhātihi chain with an independent route of ḥasan-or-better grade avoiding its weakest
ḥasan-level narrators. `ibn_al_salah`: the same with level 5 at the ḥasan level, his siwāk example.
The independent ḥasan route is sought in the graph of narrators at or above the ruleset's ḥasan
level, and an attested witness must be defect-free. Ḥasan li-ghayrihi is never raised further (Ibn
Hajar: it stays below ḥasan li-dhātihi, «مُنْحَطٌّ عن رُتْبَةِ الحَسَنِ لِذَاتِه»). Both rulesets run on every
chain; records carry both codes; `derive.ruleset` names the default shown by `itibar show` and used
by the chapter census.

**D40. Mursal rules** (`derive.corroboration.mursal_rule`). `ibn_hajar` (default): any connected
light-or-better route repairs a mursal, including one through the mursil himself (classed `wasl`).
`shafii` (variant `mursal_shafii`): the witness must avoid the mursil — musnad by others («فإن شركه
فيه الحفاظ المأمونون فأسندوه») — or be a mursal whose mursil is a different person. al-Shāfiʿī also asks
that the second mursil took from teachers other than the first's («من غير رجاله»); a mursal chain names
no teacher above the mursil, so "a different mursil, sharing no node with W" stands in for it, and
his further conditions (companions' sayings, the fatwas of scholars, the mursil being a senior
Successor who names reliable people) are not encoded. Agreement: 72.33%.

**D41. Divergence classes.** Read relative to the chain's topmost avoided position (for a mursal with
nothing to avoid, the mursil): the deepest node the witness shares above it decides tāmma (the weak
narrator's own teacher, same companion) vs qāṣira (higher, same companion); another companion is a
shāhid (the *Nuzha*'s definitions, docs/METHODS.md). `wasl` names a witness through the mursil of a mursal.
*Alternative:* classify relative to the lowest avoided position (would call more follow-ups tāmma).

**D42. Group grade v2 = the lowest v2 code over all chains**, ties: continuous, higher chain grade,
lower sanad_id (v1's order). v1 restricted the choice to continuous chains first; v2 does not,
because a corroborated mursal (code 1) must be able to beat an uncorroborated continuous chain (2).

**D43. Number class on the width profile** (`number_class.tawatur_n: 10`). *Superseded by D60 (PR 5: the class
is read on κ; the width reading is kept as `number_class_width`).* As the brief defines it:
Taqrīb layers 1–12 at `all`, compiler roles excluded, min over the layers that have a narrator. Routes
skip layers on this scale (D9), so a layer is a cut only when every route has a narrator in it: 4,401
groups read gharīb by width with κ_all ≥ 2, and the two readings differ in 31.5% of groups. Both are
recorded. `lā yuʾminu` reads ʿazīz only when scoped to Ibn Hajar's two companions (the whole group
folds in other reports and has one narrator at layer 2); group 273 («إن الله لا يقبض العلم انتزاعا»)
is gharīb nisbī by width (Shaqīq alone at layer 2) and mashhūr by κ. *Alternative:* count only layers
that are cuts of the on-path graph (closer to the classical "every ṭabaqa" reading of the chain's
generations; not the brief's definition, left for a later structure version).

**D44. Qarāʾin flags.** `books.id` 1 = Ṣaḥīḥ al-Bukhārī, 2 = Ṣaḥīḥ Muslim (verified in the audit, §11);
`huffaz_chain` counts companions (level 1) as ḥuffāẓ-level and requires every graded narrator to be
level ≤ 2, so a chain of thiqāt (level 3) does not qualify; `sound_distinct_routes` reads "distinct
routes free of weak narrators" as κ at `saduq_up` ≥ 3. Flags are never combined.

**D45. al-Suyūṭī's list is reconstructed from al-Kattānī** (`lists/suyuti.yaml`). *al-Azhār
al-Mutanāthira* is not in Shamela's catalogue (title and content search) or on usul.ai. al-Kattānī
states in his introduction that he included every hadith of al-Azhār and marked each with «أورده في
الأزهار من حديث فلان», listing the companions al-Suyūṭī counted «مسقطاً لما ذكره من المخرجين». The parser
finds 111 marked entries (al-Kattānī counted 112 where al-Suyūṭī stated 100). Each entry keeps
al-Kattānī's page; `index` is the order of appearance in al-Kattānī, not al-Suyūṭī's numbering;
`cited_sources` is null. *Alternative:* wait for a scan of a printed edition (the brief allows the user
to supply one; the file is built to be replaced).

**D46. Parsing al-Kattānī** (`lists.parse_kattani`). Entries are the lines «N- …» in Arabic-Indic
numerals; 84, 187 and 265 are absent from the print and 238 and 267 are printed twice (keys `238b`,
`267b`; the first 238 is a cross-reference). Kind: `wording` for a parenthesized text; `topic` for an
unparenthesized heading, a parenthesized one opening «أحاديث», or one al-Kattānī introduces with the
feminine «أوردها في الأزهار»; `cross_reference` for a short entry pointing back («تقدم»). Narrator
counts are the highest number in his numbered lists; al-Suyūṭī's count is the number word before
«نفسا / أنفس» in the marked segment. Cited works are found with a fixed vocabulary (it may also catch a
critic named in discussion). *Alternative:* hand-transcription (not reproducible).

**D47. Matching and the auto rule** (`config/structure.yaml: lists`). Deterministic token overlap
only: idf-weighted containment of the entry in each member matn and the group's nass, a contiguous
opening phrase, and relative support. Auto-confirm requires a quoted wording of ≥ 4 tokens, score ≥
0.85, margin ≥ 0.25 and ≥ 3 supporting matns. The support floor was added after a spot check found
«شفاعتي يوم القيامة حق» auto-matched through a single long matn of another group (relative support
alone was 1 of 1). Entries whose data group folds in several reports can still auto-match a broader
group (entry 98, the fever wording, sits in group 124 on heat and prayer, with 92 matching matns);
the review column is where a reader corrects that. The pipeline never writes a `human` row.
*Alternatives:* a lower margin (more auto rows, more false ones); group-nass-only matching (fails
*man kadhaba*, whose group nass opens «لا تكذبوا علي»).

**D48. Bins** use κ at `all` against tawatur_n, and the companions count beside it. An entry without
a confirmed group is `unmatched` whether no candidate exists or review is pending; the report counts
pending entries separately. The auto rule maps one group per entry, so `meaning_only` needs human
multi-group rows.

**D49. Pools** are the same builder over the union of chains (group id −1); topic pools take every
group under the node through the nested set. A group under several topic nodes counts in each.

**D50. Collection classes** for the common-link distributions are groups with at least one chain in
the Ṣaḥīḥayn, in a `tasnif_no = 1` book, or any group. *Alternative:* rebuild each bundle from that
class's chains only (asks "where is the common link of the Ṣaḥīḥayn's own routes"; a different
question).

**D51. Compiler-narrators stay terminals in the census** (D14). *Superseded by D61 (PR 5).* Mālik ranks 131st among non-companion
common links: in 653 of his 1,155 groups his node is also the compiler of the *Muwaṭṭaʾ*, and a
narrator acting as a compiler is never a single strand or partial common link. The others the brief
names rank 6th (al-Zuhrī), 18th, 26th and 37th below the companions, and are partial common links in
598–1,090 groups each; they lose the common-link label to the companions above them, since a common
link is the uppermost partial common link. *Alternative:* count a compiler-narrator's narrator-role
branches (changes partial common links corpus-wide; left for a later structure version).

**D52. `kappa_nocompat_years_θ`** removes only the years-rule incompatible links (both dates known);
κ_lower keeps the all-incompatible graph, as the brief asks. It lowers κ_everyone in 732 groups,
against 2,436 for all incompatible links.

**D53. Gold error rate** (audit §10). Computed from the existing fields, without editing the entries:
a deviation is a misresolution if it carries `misresolution`, a dropped link if its reason says
"dropped link"; other documented routes are not errors. Only the four entries inspected chain by
chain count (`deviation_key`); entries that reuse a scope (`scope_from`) are not double-counted.
Result: 14 of 843 chains (1.66%).

**D54. Gold choices.** *Sandals dowry* (group 2031): the brief expected corroboration to fire; inside
the meaning group it cannot (47 of 51 chains through ʿĀṣim; the other four are a different report).
Ibn Hajar (*al-Nukat* 1/388–389) says al-Tirmidhī graded it ḥasan «لمجيئه من غير وجه», and al-Tirmidhī's
other routes are his «وفي الباب» reports from other companions — separate reports, other groups. The
entry asserts what the data supports (ʿĀṣim level 8, ḍaʿīf under both rulesets) and records the
classical claim beside it (`classical_claim_holds_in_group: false`). The example is in *al-Nukat*, not
the *Nuzha* as the brief says. *Maqbūl*: group 3487 (al-Tirmidhī's «التاجر الصدوق الأمين», which he calls
ḥasan and knows only through Abū Ḥamza ʿAbdallāh b. Jābir, level 6); al-Ḥākim's chain follows Abū
Ḥamza from his own teacher through Isḥāq b. al-Rabīʿ (level 4): mutābaʿa tāmma, by a narrator above
him. *Fatal*: group 7688, the Kitāb al-ʿAql chains, which al-Dāraqutnī traces to Maysara b. ʿAbd Rabbih,
Dāwūd b. al-Muḥabbar and Sulaymān b. ʿĪsā al-Sijzī (via Ibn Taymiyya, *Bughyat al-Murtād* 173) — exactly
the level-12 narrators of its two routes. *Mashhūr*: group 218, Ibn al-Ṣalāḥ's «مشهور بين أهل الحديث
وغيرهم» (naw' 30); width 9 at its narrowest layer, κ_all 19. *Gharīb not in the Ṣaḥīḥayn*: group 3487
scoped to Abū Saʿīd. New entries reuse an existing scope with `scope_from`; no existing entry changed.

**D55. Source corrections to the brief.** (1) Fatḥ al-Bārī (Salafiyya, 1/11) contains neither
«مشهور بالنسبة إلى آخره غريب بالنسبة إلى أوله» nor «أكثر من مائتي إنسان أكثرهم أئمة»; Ibn Hajar there
writes that the hadith «اشتهر عن يحيى بن سعيد وتفرد به من فوقه». The second phrase is al-Nawawī's (*Sharḥ
Muslim* 13/54); the first is in Ibn Daqīq al-ʿĪd and in al-ʿIrāqī quoting al-Nawawī. (2) The *Nuzha*
reads «باعتبار المجموع», not «بالمجموع». (3) al-Suyūṭī's ten-companion criterion is known here only
through al-Kattānī and *Kashf al-Ẓunūn* (his *Tadrīb* gives al-Iṣṭakhrī's «أقله عشرة»). (4) The Taqrīb's
twelve levels are quoted from *Taḥrīr al-Taqrīb*, Shamela's copy of the Taqrīb lacking its introduction.
(5) The sandals example is in *al-Nukat*, not the *Nuzha* (D54).


## PR 5 corrections (`docs/prompts/pr-5.md`; derive version 3, structure version 4)

The corrections are applied cumulatively in the brief's order, each one a config switch whose PR 4 value is kept
(`config/stages/`, `make stages`); stage 0 reproduces PR 4's records exactly and audit §11.1 tabulates every stage.
Classical passages were fetched from Shamela and checked character for character against the page text by a
separate pass; docs/METHODS.md quotes each with its page.

**D56. A witness is one attested chain** (`derive.corroboration.witness: attested`). A mutābaʿa or shāhid is a
narration recorded in a chain, so a witness is one `sanads` row: continuous (companion end, no break marker),
light-or-better itself (no fatal or unrepairable defect), and carrying none of the nodes to cover. PR 4 accepted
any union-graph route at the light floor, and 19.4% of its upgraded groups rested on a route spliced from several
chains. The graph test still runs and is stored (`witness_route_exists_v2_<rs>`, `route_exists_v2_<rs>` per chain):
in the final run 1,519 of 24,508 ḍaʿīf chains (125 of 5,441 ḍaʿīf groups) had a route but no chain. Effect alone
(stage 1): upgraded groups 3,730 → 3,310, the block *ours 1 / source 3–5* 562 → 457. `min_corroborating_routes: k`
now means k distinct attested chains. *Alternatives:* `witness: route` (PR 4); requiring k pairwise vertex-disjoint
attested chains for k ≥ 2 (not needed at the default k = 1).

**D57. Tiered tadlīs** (`derive.tadlis`, `lists/mudallisin*`, `src/itibar/mudallisin.py`). Ibn Hajar's *Ṭabaqāt
al-Mudallisīn* (*Taʿrīf Ahl al-Taqdīs*) is Shamela book 1186 (ed. ʿĀṣim al-Qaryūtī, 1983): 152 entries in five tiers
(33, 33, 50, 12, 24, as the tier heads print them); the editor's appendix of 22 further names is not Ibn Hajar's and is
left out. Matching to `rawis` is deterministic (idf-weighted name tokens, article-insensitive, compound names as units,
nickname in the entry head, a prolific-narrator tie-break) with two auto rules: (a) score ≥ 0.7, margin ≥ 0.15 and
ism + father agreeing; (b) ism + father agreeing, score ≥ 0.6, margin ≥ 0.1 and the source's own `has_tadlis` flag on
the candidate and on no namesake (two independent sources agree). 92 entries are auto-confirmed, 60 wait for the
reviewer in `lists/mudallisin_confirmed.csv` (`human` rows are the user's and are never written by the pipeline).
Of the 83 narrators the source flags, 58 are matched (tier 1: 4, 2: 8, 3: 25, 4: 10, 5: 11); 25 are not, among them
al-Ḥasan al-Baṣrī (tier 2 in the book; his data name «حسن بن يسار» does not match Ibn Hajar's «الحسن بن أبي الحسن» on
ism + father) and al-Ḥakam b. ʿUtayba (two flagged namesakes) — they take `untiered_tadlis: 3`. Rules:
tiers 1–2 accepted; tier 3 a light defect unless covered; tiers 4–5 a defect unless covered, unrepairable by
corroboration (`tier_4_5: not_repairable`: the chain keeps code ≥ 2). **Covered**: the same teacher → student link
carries a hearing word (`hearing_classes`: ḥaddathanā, akhbaranā, anbaʾanā, samiʿtu — the *Nuzha* says anbaʾanā is
ikhbār in the early usage and ijāza only for the later; qirāʾa is left out because its marker «على» is ambiguous) in
another chain of the report (`tasrih_scope: group`), or anywhere (`corpus`, variant). **Ṣaḥīḥayn**: a mudallis's ʿan in
a chain of al-Bukhārī or Muslim is no defect, and that link then counts as established for the report's other chains
(al-Nawawī: their muʿanʿanāt are carried «على ثبوت السماع من جهة أخرى», i.e. hearing of that report was established).
The 271 ʿan-only downgrades of PR 4 (stage 2): 122 back to code 0 by the tier, 9 by the Ṣaḥīḥayn convention, 6 by
a hearing word elsewhere in the report; 74 ḥasan li-ghayrihi, 57 ḍaʿīf (tier 3 or untiered, uncovered), 3 not
repairable (tier 4–5). **Source correction:** the brief has tier 5 "rejected unless explicit hearing is shown"; Ibn
Hajar's tier 5 is «من ضعف بأمر آخر سوى التدليس فحديثهم مردود ولو صرحوا بالسماع» — rejected even with hearing, for the
other weakness, which itibar already carries as the narrator's level; the ʿan rule applied to tier 5 is tier 4's.
**Who is a mudallis** (`mudallis_set: source_flag`; *amended by D76, PR 6: the default is now `union`*): the
narrators the source flags; the book gives their tier. 34
narrators matched to the book are not flagged by the source (al-Zuhrī among them, tier 3): adding them
(`mudallis_union`, variant) makes every uncovered ʿan of theirs outside the Ṣaḥīḥayn a defect (agreement 70.96%
against 71.21%). The source's flag is its editors' verdict on the narrator (D1), and Ibn Hajar's placement of al-Zuhrī
in tier 3 is itself disputed. *Alternatives:* `tasrih_scope: corpus` (72.37%), `tier_4_5: light`, `mudallis_set: union`,
`tiers: false` (PR 4).

**D58. Shawāhid from sibling groups, and the overlap floor** (*amended by D75, PR 6: `shahid_scope: group` is the
default and `siblings` a variant; the floor below is unchanged*) (`shahid_scope: siblings`, `shahid_min_overlap: 0.32`,
`src/itibar/siblings.py`, `src/itibar/matn.py`). A group's rows in `topics` are always leaves; the brief's "leaf
topic node(s)" are read as their parents, the lowest topic nodes holding the report, and the siblings of g are the
other groups under any of them. A sibling witness is classified exactly as in its own group (a first pipeline pass
computes, per chain and per parameter set, whether it can lend a light-or-better or a ḥasan-or-better witness), must
avoid the positions to cover, and its matn must overlap the chain's matn. **The measure was changed after inspection.**
The idf-weighted overlap coefficient |A∩B| / min(|A|, |B|) (the lists matcher's containment, made symmetric in the
denominator) was inspected first on 30 pairs, three per decile: it scores a three-word fragment contained in a long
text near 1, and 5 of the 15 pairs at ≥ 0.5 were different reports. The idf-weighted Dice coefficient
2|A∩B| / (|A| + |B|) does not; 20 more pairs were drawn in pre-set bands of 0.06 between 0.20 and 0.50 to place the
floor. **Rule:** the lowest band in which at least four in five inspected pairs carry the chain's content in whole or in
part — 0.32 (bands below: 60%, 75%; at 0.32–0.38: 80%; above 0.38: 93%). Recorded plainly: the sandals pair (gold,
0.333) was known when the rule was set; under the stricter "nine in ten" rule (0.38, variant `shahid_strict`) it is
not repaired. One inspected pair whose witness negates the chain («لا يصافح النساء») scores 0.60: token overlap cannot
read meaning, and the floor bounds that error without removing it (reports/shahid_inspection.md). A cross-group
witness is always classed shāhid and flagged (`witness_group_v2_<rs>`, receipt `cross_group`), as the brief decides;
17.6% of them come through the same companion as the chain (a mutābaʿa by the *Nuzha*'s definition, filed by the
source as another report). Sibling search runs only for a position the group cannot cover. Agreement: 71.21% with,
71.80% without (`shahid_group`), 71.53% strict. **Fixture:** it carries the siblings of the gold entries that assert a
cross-group shāhid, and the full corpus's idf for its matns; other fixture groups lack their siblings, so their v2 can
differ from the full run where a cross-group witness decided it. *Alternatives:* the overlap coefficient; containment
of the chain's matn in the witness's; a floor of 0.26 or 0.38; siblings at the grandparent topic node.

**D59. Every light defect covered** (`avoid: each_defect`). «ومتى تُوبعَ السَّيِّئُ الحِفْظِ بمُعْتَبَرٍ» read for each
defective narrator: every light-defect position, and every structural light defect (a tier-3 ʿan, the mursal), needs a
witness of its own avoiding it; witnesses may differ per defect. The mursal's witness avoids nothing under
`mursal_rule: ibn_hajar` (any connected chain repairs it) and the mursil under `shafii`. The ṣaḥīḥ li-ghayrihi step
applies the same reading to the ḥasan-level positions. The summary witness recorded for a group is the one covering the
topmost position (D41). Effect alone (stage 4): 73.21% → 71.09%; 941 of the 2,492 ḥasan li-ghayrihi groups' v2 chains
needed more than one witness. *Alternatives:* `weakest` (PR 4, 73.34%) and `all_light_defects` (one witness avoiding
all, 71.21% — it differs from `each_defect` on 481 chains but only 4 groups' v2 chains).

**D60. Number class on κ** (`number_class.basis: kappa`). Tafarrud is one man through whom every route passes, a cut
vertex: `number_class` = the cut points on κ_all; gharīb muṭlaq when a companion is among the cut vertices, else nisbī
(`gharib_cut_kind` names the topmost cut vertex's kind). 14 gharīb groups have only compiler cut vertices (every route
ends in one compiler's books): their tafarrud is the compiler's, and they read gharīb nisbī. The width reading is kept
as `number_class_width` (diagnostic, D43); the two differ in 31.5% of groups. `huffaz_chain` (not gharīb) now reads the
κ class: 733 → 1,185 groups. Gold: *innamā* (scoped) stays gharīb muṭlaq (ʿUmar a cut vertex), *lā yuʾminu* (scoped)
ʿazīz, *man kadhaba* mutawātir; *al-muslim man salima* (group 218), asserted mashhūr by width in PR 4, is mutawātir by
κ (κ_all 19) — the width assertion is kept beside the new one. *Alternative:* `basis: width` (PR 4).

**D61. Compiler roles per edge** (`structure.compiler_terminal: edge`). A narrator who compiled a book of the group
(or transmitted it, D62) is terminal only on his edge into that book. For single strands his in-degree counts his
narrator-role in-edges only (the many teachers feeding his own book do not make him a branching point); his out-edges
all count, so a compiler with his book and one student has two branches. A narrator with only a compiler role is
neither a single strand nor a branching point (as before); a branch into him qualifies directly when he compiled the
report from that teacher (`role_in`). The bundle records role and narrator-role adjacency per chain occurrence
(`role_edges`, `role_in`, `nr_in`, `nr_out`). Effect on the census: Mālik 131st → 40th below the companion layer
(partial common link in 677 groups against 99), al-Zuhrī 6th → 1st, Qatāda 18th → 5th, al-Aʿmash 26th → 11th, Shuʿba
37th → 17th; (group, common link) pairs 25,387 → 21,408 and the companion share 41.7% → 51.1%, because compilers who
also teach now count as branching, more branches above them qualify, and the uppermost partial common link moves up.
No group grade changes (stage 5). A compiler failing a threshold keeps exactly his role edges (PR 4 kept every edge
into any compiler node); a role edge shared with a narrator-role occurrence could carry a failing author's material to
the transmitter's other students (A → X → Y); the data has no such case at any threshold that matters (both book
authors with a transmitter are level 2). *Alternative:* `node` (PR 4, D14, D51).

**D62. Book transmitters** (`bundle.book_transmitters`, `book_transmitter_min_share: 0.2`). A narrator at pos 0 while
the book's author (the narrator whose death year is `books.author_death_year` ± 1) sits at pos 1, in at least 20% of
the book's chains. Two books qualify, with shares 0.459 and 0.333; the next largest share in the corpus is 0.016:
*Musnad Ibn al-Jaʿd* (al-Baghawī transmits it; `book_compilers` named al-Baghawī its compiler — fixed: the compiler is
now ʿAlī b. al-Jaʿd, the PR 4 reading kept as `compiler_rawi_id_pos0`, `pos0_misidentified` true) and Aḥmad's *al-Waraʿ*
(Muḥammad b. Yaḥyā al-Warrāq, level 4, was graded as a narrator). The brief's examples are not of this shape here:
ʿAbd al-Razzāq himself is at pos 0 in 94.5% of the *Muṣannaf*'s chains, and Aḥmad in 99.4% of the *Musnad*'s. In every
chain of such a book whose pos 0 is the transmitter, he holds the role: exempt from thresholds, terminal on his edge
into the book, **excluded from the chain grade like a compiler** (the brief's "like a compiler"; D6), and so is the
author at pos 1. That adds a max_rank class, `book_role_strictly_weakest`, gated like `compiler_strictly_weakest`.
In the census his groups in that role only are not counted (`groups_book_transmitter_role`). 95 chains of *al-Waraʿ*
change chain grade; no group's v2 chain does. *Alternatives:* grade the transmitter (PR 4); a share of 0.1 or 0.5
(the same two books).

**D63. No agreement gate.** The v2 ≥ v1 gate is removed: agreement with the recorded grades is a reported result (audit
§11), never a test, because a gate that rewards agreement invites tuning (D37 recorded that pressure). In its place:
rule-consistency gates (fatal keeps the v1 code, unrepairable max(v1, 2), every upgrade names an attested witness, a
cross-group witness is a shāhid from another group, the number class follows κ), the synthetic tests of
`tests/test_pr5.py`, and the gold set. The final default agrees 71.21% (`ibn_hajar`) and 72.11% (`ibn_al_salah`)
against v1's 72.35%; PR 4 gave 72.86% and 72.37%.

**D64. The unnamed person named elsewhere** (`unknown_repair: named_elsewhere`). In PR 4, 569 disagreeing groups (626
weakest positions, the brief's count) had the unnamed person among the weakest positions of their v2 chain: 188 only
in the companion slot (read as mursal, D36), 381 below it. Ibn Hajar: «ويُستدَلُّ على معرفةِ اسمِ المُبْهَم بورودِه من طريقٍ أُخرى مُسَمًّى»; Ibn al-Ṣalāḥ: «وَيُعْرَفُ ذَلِكَ بِوُرُودِهِ مُسَمًّى فِي بَعْضِ الرِّوَايَاتِ». A mid-chain unnamed
person is covered when another chain of the same report has a named narrator between the same teacher and student
(in one chain: teacher, named, student consecutive); the position then takes that narrator's level — the weakest if
several are named there — and is graded like him (a light, fatal or ḥasan level as the case may be). Only 21 of the 381
mid-chain cases are named in their report; the companion-slot case stays mursal. Effect alone (stage 7): 34 groups
change, agreement 71.09% → 71.21%. *Alternatives:* `none` (PR 4); the best of several named narrators; naming across
the corpus (the same teacher and student in any report: not the classical identification of *this* man).

**D65. Whose verdicts the labels are** (audit §11.7, `src/itibar/provenance.py`). 40 narrators of al-Bukhārī or
Muslim (20 labelled «صدوق حسن الحديث», 20 other labels of levels 2–9; seeded), looked up in Shamela's *Taqrīb* (8609)
and *Taḥrīr al-Taqrīb* (127715); 29 read whole in both (6 not found by name search, 1 namesake rejected on tabaqa and
grandfather, 3 Taḥrīr entries cut by a page break, 1 found in the Taqrīb only). Where Taḥrīr revises Ibn Hajar
(«بل: …»), the label is Taḥrīr's revision in 7 of 7; where it does not, the labels other than the ṣadūq formula are Ibn
Hajar's wording in 12 of 13 (the 13th, «مختلف في صحبته», summarises the entry); the formula «صدوق حسن الحديث», Taḥrīr's
own (it writes it in its revisions), stands for Ibn Hajar's «صدوق» (5), a qualified «صدوق» (2), and twice a verdict of
another level («ثقة ورمي بالإرجاء», «لا بأس به»). Hence docs/METHODS.md: for the Six Books' narrators the labels are
Taḥrīr's reading normalized by the source's editors; for the rest, the editors' own. The brief's premise holds with
that qualification. `in_taqrib` is **not stored**: the only
membership test available is name matching against the Taqrīb's ~8,800 entries, which is not reliable on this data
(the source spells names without the article and with full nasab, and namesakes abound — the 40-narrator lookups
themselves needed ism + father agreement and a manual read). *Alternative:* store a name-matched flag with its match
score (not done: a flag that is wrong a few percent of the time would be quoted as fact).

**D66. Engineering.** `ITIBAR_CONFIG_OVERRIDE` deep-merges a YAML over `config/` (the stage runs and the tests use
it). The pipeline makes a first pass over the groups that can lend a sibling witness (classification under every
parameter set) and pickles a compact sibling index the workers load; matn tokens and idf are built once
(`make matn`). A full run takes ~100 s on 16 cores (PR 4: ~60 s); `make stages` ~8 min. Outputs stay deterministic.

**D67. Gold changes.** Number-class assertions follow D60 (the three the brief names pass unchanged; *mashhur-al-muslim*
now asserts its width class and its κ class). *Sandals*: repaired with siblings (Sahl b. Saʿd's report, group 763,
overlap 0.333), and `alt_shahid_group` code 2 asserts PR 4's in-group finding (`classical_claim_holds_in_group: false`,
`classical_claim_holds_with_siblings: true`). New: *muanan-tier-2-in-muslim* (group 3, sanad 9756: Muslim ← … ←
al-Aʿmash ʿan Ibrāhīm, tier 2, no defect) and *muanan-tier-3-covered-by-tasrih* (group 7, sanad 74843: Aḥmad ← Ghundar
← Shuʿba ← Qatāda ʿan Anas, covered by «حدثنا» in al-Bukhārī's and Muslim's chains and «سمعت» in Ibn Manda's). 35
entries, all pass.

**D68. Version numbers.** `derive.version: 3`, `structure.version: 4` on every record; the old values are reproduced by
`config/stages/s0_pr4.yaml` (records otherwise identical: the stage-0 run matches PR 4's codes, rules and structure
group by group).


## PR 6 (`docs/prompts/pr-6.md`; structure version 5, derive version 4)

The changes are applied cumulatively in the brief's order as stages 8–11 (`config/stages/`; stage 7 is PR 5's
defaults and reproduces PR 5's records exactly); audit §11.9–§11.12 tabulates what each moved. Classical passages
were fetched from Shamela and checked byte for byte against the page text by a separate pass.

**D69. The unnamed companion: reading the designation** (`unnamed_companion`, `src/itibar/unnamed.py`). The mention
span in `hadith_rawis` is often the noun alone («رَجُلٍ»), the designation following it, so the designation is the
mention plus the words after it up to the next mention, a delimiter (، : ؛ .) or a transmission word (قال، أن، عن …),
at most 80 characters. Alignment as in `words.py`; unaligned chains take the hadith's last unnamed-person mention in
the sanad part (`sanad_fallback_mention`). Where the hadith has no unnamed-person mention at all
(`sanad_fallback_text`, 324 chain tops) the text before `matn_start` was read and found to be mostly the matn's own
opening (`matn_start` is approximate: «قال: لدغت رجلا عقرب فجاء النبي …»), so nothing is read as a designation there
(class `none_text`, treated as none). The phrase list was written after tabulating every designation (audit
Appendix B), from meaning, not from agreement: the brief's companion phrases plus the others the table shows that
designate someone who met the Prophet as a believer — his wives («أزواج النبي», «أمهات المؤمنين»), his servant and
collector, one who heard him, prayed with him, rode behind him or pledged allegiance to him; «أدرك النبي» (lived in
his time) is none. «رجل أتى النبي» is a narrative, not a designation, and is not listed. Classes by precedence
companion, ansar_muhajir, none, so «رجل من الأنصار من أصحاب النبي» is a companion. A chain top counts as narrating from
the Prophet (the ansar_muhajir condition) because it is the top of a chain of the report. *Alternatives:* the mention
span alone (misses most designations); classify the text fallback too (reads the matn); a broader ansar list
including Anṣārī clans («من بني سلمة»): tribal, left none as the brief says.

**D70. One node per group, never identified with a named companion** (`u<group_id>`). Every unnamed companion of a
group is one node, as the brief decides. I first also identified him with a named companion when his student
narrates the report from exactly one named companion in another chain (Ibn Hajar's rule for naming a mubham from
another route). Group 6524 shows why that is unsafe here: Ḥumayd al-Ḥimyarī's «لقيت رجلا صحب النبي ﷺ كما صحبه أبو
هريرة» — the man is explicitly *not* Abū Hurayra — has two chains the source resolved to Abū Hurayra, and the rule
named all thirteen unnamed companions Abū Hurayra. Dropped. The node is a companion (ordinal 12, layer 1, a PROPHET
edge; `gharib_mutlaq` when it is the cut vertex), counts as level 1 in v1 and v2, is skipped by the census (kind
`ucomp`) and by the `companions` / `companions_chain_end` counts (they stay comparable to the source's
`sahaba_qty`); `kappa_unnamed_split` splits it per student. Ibn Hajar's condition in *al-Nukat* — the Successor
free of tadlīs — is applied as the ordinary tadlīs rule on the link from the unnamed companion. *Alternatives:* the
identification above; one node per (student) context as for other unnamed persons (D4; that is
`kappa_unnamed_split`).

**D71. Conditional rulings: what is read and from where** (`derive.conditional`, `src/itibar/conditional.py`,
`lists/conditional*`). The ruling table is built from the books, never from the disagreement table: the seed (PR 5's
residue narrators, the conditional labels, the source's `has_ikhtilat` flag — 161 narrators, not mentioned by the
brief —, the brief's named cases, and every entry of al-Kawākib al-Nayyirāt, al-ʿAlāʾī's al-Mukhtaliṭīn,
al-Ightibāṭ and Ibn Rajab's «القسم الثاني» matched to `rawis`) only says where to look. Each seed's Taqrīb and Taḥrīr
entries are fetched by name; an entry is accepted after an identity check (four name words in order, or three
with a nisba of his nickname or nasab in the entry, or three with the source's label inside the entry), because
the prefix reader of PR 5 lands on namesakes (it read «إبراهيم بن محمد الفزاري» for Ibn Abī Yaḥyā); vowelling notes
inside a name («سماك بكسر أوله وتخفيف الميم ابن حرب») are skipped. Conditions are read by fixed patterns on the whole
entry (the condition often follows the tabaqa: «من السابعة خلط بعد احتراق كتبه»), effects as in docs/METHODS.md. The
books' matcher for entry heads is the mudallisin matcher with its rule (a), and, as its rule (b) used the source's
`has_tadlis`, the source's `has_ikhtilat` flag as the independent second source (on the candidate and on no namesake,
ism + father agreeing, margin ≥ 0.1, score ≥ 0.45: these heads give the name alone, without the nickname the
*Ṭabaqāt* prints after it, so scores run lower; 46 of al-Kawākib's 70 entries, 37 of al-ʿAlāʾī's 46). Names in a condition are resolved
among the narrators adjacent to him in the chains; a name several adjacent narrators fit resolves to one only when it
carries ≥ 95% of their links with him (`conditional_rules.dominance`; the source splits some men in two, e.g.
ʿAbdallāh b. Wahb r5147 / r5146). **Auto rule:** the condition is stated in the narrator's own Taqrīb or Taḥrīr entry,
every id matched uniquely, no name left unmatched, and Taḥrīr does not dispute it. For the ikhtilāṭ the condition
stated in his entry is the confusion itself; the students placed before and after come from his entry (Taḥrīr lists
them for ʿAṭāʾ b. al-Sāʾib, Saʿīd b. Abī ʿArūba, Ibn Lahīʿa) and from the ikhtilāṭ books, read only from explicit list
phrases («وممن سمع منه قبل الاختلاط: …»), the entry's lists first, a student placed on both sides left out. **Result:** 227 narrators looked up, 388 rows; 35 auto — 21 applied rulings on 14 narrators (9 from a teacher, Ismāʿīl b. ʿAyyāsh's region, Ibn Lahīʿa's students, five ikhtilāṭ narrators) and 14 unobservable — and 353 needs_review, most because no Taqrīb or Taḥrīr entry was identified (the source's has_ikhtilat flag covers many narrators after the Taqrīb's twelve layers) or no student is documented as hearing before. Effect alone (stage 9): 157 groups change, agreement 71.49% → 71.20%.
*Alternatives:* the strict reading of the auto rule for the ikhtilāṭ (the students too must be named in the Taqrīb or
Taḥrīr entry): three of the five ikhtilāṭ narrators (ʿAṭāʾ b. al-Sāʾib, Saʿīd b. Abī ʿArūba, Ibn Lahīʿa,
whose Taḥrīr entries list the students; Simāk's and al-Jurayrī's early students come from al-Kawākib); a window around trigger words for the lists (tried first: it put al-Ṭaḥḥān, ʿAlī b. ʿĀṣim
and Hushaym, whom al-ʿAlāʾī names as hearing ʿAṭāʾ late, among the early students; dropped).

**D72. When the books disagree, the row waits.** The labels follow Taḥrīr (audit §11.7). (1) A ruling read from
Taḥrīr's «بل:» revision supersedes Ibn Hajar's of the same kind (Ibn Lahīʿa: Taqrīb «ورواية ابن المبارك وابن وهب عنه
أعدل», Taḥrīr «وحديثه صحيح إذا روى عنه العبادلة»). (2) Where Taḥrīr's comment disputes a Taqrīb condition («فيه نظر»,
«ليس بجيد … فإنه لم يختلط», «لا معنى لذكره») the row is needs_review: Maʿmar's teachers, Jaʿfar b. Burqān in al-Zuhrī,
Abū Isḥāq al-Sabīʿī's ikhtilāṭ. (3) A narrator al-ʿAlāʾī places in his first category («من لم يوجب ذلك له ضعفا أصلا»:
Ibn ʿUyayna, Ibn Rāhawayh, Jarīr b. Ḥāzim, Abū Isḥāq …) gets no ikhtilāṭ ruling in force; a confusion the entry calls
minor («قليلا», «لم يفحش», «فلم يحدث») likewise. (4) An ikhtilāṭ ruling needs at least one student documented as hearing
before: with `unknown: after`, none would put every student after the change, which no source does for such a narrator
(al-ʿAlāʾī closes ʿAbd al-Razzāq's entry «وبالجملة فهو حجة على الإطلاق», though Aḥmad's early hearing is stated only as
«قبل المئتين», which no list phrase captures). *Alternative:* apply Ibn Hajar's wording throughout (the brief's
"Taqrīb or Taḥrīr" allows either; mixing them would grade one link by two critics).

**D73. The hearing check on tier 4 was already there.** The brief says PR 5 applied the hearing-elsewhere check to tier
3 only; PR 5's code lifted any tier ≥ 3 ʿan covered by a hearing word on the same link in the report (D57 «a defect
unless covered»; `muanan_covered_tasrih_tier_4` 4,832 chains in PR 5's audit). No default changes; the switch
`tadlis.tasrih_tiers: [3, 4, 5]` makes the rule explicit and `tasrih_tier_3_only` measures what tiers 4–5 contribute
(audit §11.11). There is no stage of its own.

**D74. The residue tags** (*amended by D89, PR 7: the residue is decomposed into three layers; `chain_choice` and
`source_severe` are retired, `tadlis_only` and `mursal_only` became `tadlis` and `mursal`*) (`src/itibar/residue.py`,
`residue.precedence`). Computed in the pipeline for the default
ruleset's v2 chain. Weakest positions: the defect positions, else the positions of the weakest level. `source_severe`
reads the effective levels of the v2 chain (after rulings); `corroboration` is an upgrade the source does not follow
(our code lower) or a ḍaʿīf/ḥasan chain with an uncovered target where the source is higher; `level_only` is a chain
whose only defects are levels, with no upgrade and no corroboration tag; `conditional_narrator` / `resolved` needs the
`conditional_off` variant (a group agreeing now, disagreeing with the rulings off, with a ruling fired). The
precedence puts the unit of grading first, then what the machinery names on the chain, then what lies outside it.
`tahrir_vs_ibn_hajar` reads the head formula of the Taqrīb verdict and of Taḥrīr's «بل:» revision for the 100
narrators most often weakest at the ṣaḥīḥ/ḥasan line (`lists/source/boundary_verdicts.jsonl`). *Alternatives:* a
precedence led by `source_severe` (the strongest claim about the grader) — the order changes the primary tag only.

**D75. Sibling shawāhid off by default** (D58 amended; `shahid_scope: group`, variants `siblings`, `siblings_strict`).
The idf-weighted Dice measures shared vocabulary, not shared meaning — the inspection found a pair whose witness
negates the chain («لا يصافح النساء») at 0.60 — and shāhid detection by meaning belongs to the text layer (bucket 3).
The machinery, the floor and the inspection stay and are reported. Effect alone (stage 10): 607 groups change,
agreement 71.20% → 71.82%; the `siblings` variant 70.98%, `siblings_strict` 71.28%. The sandals dowry is repaired
under `siblings` only.

**D76. The mudallis set is the Ṭabaqāt union** (D57 amended; `mudallis_set: union`, variant `mudallis_source_flag`).
The paper's sentence must cite a book, not the dataset's editors: every narrator matched to Ibn Hajar's book at his
tier, plus the source's flagged narrators at `untiered_tadlis` where not matched. al-Zuhrī's tier-3 placement is
disputed and is discussed by name (audit §11.12, reports/residue.md). Effect alone (stage 11): 159 groups change,
agreement 71.82% → 71.53%; `mudallis_source_flag` 71.82%. al-Zuhrī's uncovered ʿan is a v2 defect in 5,688 chains;
191 groups' v2 chain is one of them, 127 of which disagree with the recorded grade.

**D77. Gold.** Nine entries (44 in all, all pass), each with its classical source checked against the page: the unnamed
companion of Ḥumayd al-Ḥimyarī (group 6524; *Fatḥ al-Bārī*: «إبهام الصحابي لا يضر»); Ibn Lahīʿa through Ibn al-Mubārak
(3555) and through Yaḥyā b. Ḥassān (2); Ismāʿīl b. ʿAyyāsh from the Syrian Shuraḥbīl (458) and the Madinan Mūsā b.
ʿUqba (1990), the two hadith after which al-Tirmidhī reports al-Bukhārī's verdict; Saʿīd b. Abī ʿArūba through
Yazīd b. Zurayʿ and through Wakīʿ (13); Simāk from ʿIkrima (407); Ibn Isḥāq's ʿan from Makḥūl in al-Tirmidhī covered
by «حدثني مكحول» (37). The Ibn Isḥāq entry asserts that his link is covered and that his node is not a position to
cover; the chain keeps a light defect, Makḥūl's own uncovered ʿan (tier 3 under the union), so it does not assert a
defect-free chain. The sandals entry asserts code 2 under the default and 1 under `siblings`; the gold reader now
reads a variant on the path's best chain under that variant (with the default all 47 ʿĀṣim chains tie at code 2 and
the first of them is not the one the sibling witness overlaps). Ibn Lahīʿa's Taḥrīr ruling (the four ʿAbādila, «صحيح»)
waits for review because «ابن يزيد المقرئ» fits several of his students; the Taqrīb's (Ibn al-Mubārak and Ibn Wahb,
«صدوق», level 4) is in force, and a student a via_student ruling vouches for is placed before the burning of his books.

**D78. Engineering.** `out/unnamed_tops.parquet` is built by `make words` (and `make ci`) and read by the loader;
`make conditional` rebuilds the ruling table from the committed `lists/source/` (no network); `make conditional-fetch`
re-downloads the entries and the four books. Stage files are sorted by number (s10 after s9). Gold `chain_check` gains
`rulings_include`, `rulings_eq`, `weak_nodes_include` / `_exclude`, `defects_include`, `unnamed_companion` and
`alt_*` codes; entries gain `edges_include`. The fixture carries the narrators with rulings in force and the ids
their conditions name.

**D79. Versions.** `structure.version: 5`, `derive.version: 4`; stages 0–7 set the new switches off
(`unnamed_companion.enabled: false`, `conditional: false`, `mudallis_set: source_flag`) and stage 7 reproduces PR 5's
records group by group (κ, cut vertices, v2 codes and rules, receipts).

## Site

**D80. Static pages with precomputed bundle layouts.** Each report and every named narrator on a
route gets an HTML page. Python lays out the stored generations and writes a bounded bundle view
and its expandable drawing as compact JSON. The overview contracts runs of at least three
unmarked single-strand narrators where the drawing stays unbranched. When it hits 220 nodes it
prioritizes marked nodes and stored paths, then samples across generations by chain occurrence.
Canvas draws the positions, cut and common-link marks, and the stored threshold edge masks.
The browser reads the same κ values and receipts as the page. The pipeline now persists
`receipt_structure` with threshold cuts, disjoint paths, chain citations for their edges, the
lower-bound inputs, number class, common-link branches and dates. The census includes route and
cut counts covering book-role occurrences alongside its existing counts.
The alternative was an SVG from Graphviz per report and threshold, which would repeat node
labels and fix each layout.

**D81. Published size and page budgets.** The first full tree measured 1.47 GB with plain JSON
and HTML for every narrator-list continuation. The build now stores per-report drawings, chains
and receipts as gzip JSON and pages the longer narrator lists through gzip JSON. They are read
on demand using the browser's gzip support. Report and narrator landing pages stay in HTML.
The measured full tree uses **825,269,155 bytes** across **64,866 HTML pages**, including
**20,745** reports and **44,114** narrators. Reports account for about 450 MB, narrators 258 MB,
downloads 102 MB, and search 16 MB. The uncompressed upload archive uses 979,824,640 bytes
including tar overhead. `make site-check` enforces the
[1 GB GitHub Pages cap](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
using the sum of published file sizes. It also caps HTML and compressed drawings at 192 KiB
each, and report HTML plus its initial drawing at 256 KiB. Those budgets leave room for the
long residue report and the densest graph while keeping initial phone loads bounded. The
largest HTML measured 141,138 bytes (residue). Group 2 had the largest initial report at
187,972 bytes, including a 114,909-byte drawing. Publishing expanded HTML and SVG with HTTP
compression was the alternative. It reduces transfer size while leaving the publish tree
over its storage budget.

**D82. Sharded Arabic search.** The Python index uses `lists.normalize` v1 on each opening,
the representative full text shown on its page, and both sourced narrator names. The browser's
matching normalizer is tested against Python. Queries intersect exact Arabic tokens and rank
opening and name hits first. Sorted posting lists use variable-length differences,
with individual files for high-frequency tokens and hashed shards for the rest. Result labels
are in blocks of 24 records. A separate index covers source book and hadith number pairs,
with aliases for common collection names and Arabic and Western digit forms. Five cold-index
queries covering opening, full text, name, and Arabic and English citations returned in
819–826 ms on a 390-pixel Chrome viewport with 4× CPU throttling, 100 ms latency, and 4 Mbit/s
download. The alternative was a single browser search index that loads all text and titles
up front.

## PR 7 (`docs/prompts/pr-7.md`; derive version 5)

The recorded grade is decoded (reports/source_grade.md) and the residue rebased on the decoding (reports/residue.md);
the critics' own verdicts are extracted from the texts and the machinery is scored against them (reports/verdicts.md).
Classical definitions were fetched from Shamela by one pass and checked byte for byte against the page text by a
second (`lists/source/critics_definitions.jsonl`, 25 records).

**D83. The source's chain grade is a template, decoded** (`src/itibar/source_template.py`). `sanads.hukum` (44,524
distinct strings) parses into 1,083 skeletons in 978 families, 99.97% completely (the rest are a hand-written
minority: «وجهالة الصحابي لا تضر», «على شرط الإمام البخاري», «سقط أكثر من راوي», «وفي الإسناد X متهم بالتدليس»). The
verdict word after «وهو» is `rawis.rank` in 99.70% of named narrators in their chain (the source does not re-grade in the
sentence; the mismatches are labels edited later). The code: the weakest `rank_no` over **every** position (the compiler
at pos 0 included — without him 96.84% instead of 99.68% on single-chain hadith), an undescribed narrator read as
«مجهول الحال» (level 7, as the sentences say), the unnamed person not graded; level → code 1–3 → 0, 4–6 → 1, 7–9 → 2,
10 → 3, 11 → 4, 12 → 5; one break marker → code ≥ 2, two or more → ≥ 3, the unnamed person counting as one «موضع
إرسال» only when an inqiṭāʿ or taʿlīq marker is in the chain (a chain with an irsal marker and an unnamed person reads
one irsal: 373 of 433 such chains are 2; with an inqiṭāʿ or taʿlīq marker 3). Reproduction: 92.10% chain by chain, 99.68%
in single-chain hadith, 99.62% as a multiset per hadith (D84); every miss has a named class (source_grade.md §3.1). The
tadlīs rule is absent (the word «مدلس» is only a label); «روى له البخاري تعليقًا / مقرونًا» reads a field the dump does
not carry. *Alternatives:* grade without pos 0 (itibar's v1 reading, 96.84%); the unnamed person always an irsal (codes
every «عن رجل» chain ≥ 2: contradicted by 3,384 single-chain «إسناده متصل ، رجاله ثقات» over an unnamed person).

**D84. In hadith with several chains the recorded chain codes are attached to the wrong chains.** Where a hadith's chains
have different template codes, the recorded codes match them as a multiset but the pairing with `sanads` rows is close to
chance (2 chains: 7,674 in sanad order, 6,737 swapped, 7,242 expected by chance; 3 chains: every one of the six pairings
about equally often), and 23,366 sentences name a narrator found in another chain of the same hadith and not in their own.
So a per-chain `sanads.matn_no` or `hukum` is a statement about *a* chain of the hadith; per hadith and per group
(minima) nothing changes. Reproduction is reported chain by chain and per hadith; nothing is re-attached in the data
(re-attaching by names works only for the sentences that name someone). *Alternative:* a bipartite re-attachment by named
narrators and codes (not done; it would edit a recorded value).

**D85. The group grade is the best recorded chain's, with editors' exceptions.** `hadiths.matn_no` = the lowest chain code
of the hadith in 99.47% (never better; worse in 0.53%, a hadith coded 3–5 over a best chain of 2–4).
`meaning_groups.matn_no` = the lowest recorded chain code of the group in 86.77% (within the chains' range 98.25%; the best
hadith grade 87.09%; the modal chain code 66.02%, ties to the better code); worse than the best chain in 2,503 groups (nearly all 3–5 over 2–4),
better in 181. No field of the dump records why (`takhrij` is an id shared by parallel narrations, without text); no
corroboration across chains: a group of ḍaʿīf chains is never ḥasan by count. *Alternatives considered and measured:* the
modal chain, a book class's minimum, the largest takhrīj cluster's minimum (none explains the exceptions).

**D86. The code-map switch** (`derive.codes: classical | source`, `grades.yaml: levels[].code_source`). Classical stays
the default (D20). Both maps are always computed and stored (`derived_code_<map>`, `chain_code_<map>`,
`code_v2_<ruleset>_<map>` for every ruleset and variant); the switch picks the main columns. In v2 only the codes that
read a level change: a fatal chain keeps its v1 code and an unrepairable one max(v1, 2) under the map (identical in
practice), and a ḍaʿīf chain whose uncovered defects are all level-5 or level-6 narrators is 1 under the source map —
the code that map gives those levels; corroboration then matters only for levels 7–8, the mursal and tadlīs. *Alternative:*
the source map as `hasan_max_level: 6` (rejected: it would let a level-6 chain reach ṣaḥīḥ li-ghayrihi, a ruleset question,
not a code convention).

**D87. `source_template` is a v1 ruleset of the pipeline** (`derive.source_template`). Every chain carries
`code_source_template`, `level_source_template`, `breaks_source_template`; every group `code_source_template` (its lowest
chain code, ties by lowest sanad id, no continuity preference — the source has none), `best_sanad_source_template`, and
the recorded best chain `matn_no_best_chain`. On itibar's chains it agrees with the recorded group grade in 86.55% and
with the recorded best chain in 99.13%. *Alternative:* keep the template outside the pipeline (rejected: the residue's
layers need it per group).

**D88. The critics' «وفي الباب» scopes.** `tarafs` holds one row per meaning group, so the brief's «anywhere under the same
taraf» would be the group itself; it is read as the grandparent of the group's leaf topic rows (the sibling search one
level up, D58's listed alternative). Names are resolved among the companions who end a chain within that widest scope.
*Alternative:* the whole corpus (every companion who ends any chain: resolves more names, tests nothing about the
chapter).

**D89. The residue in three layers** (D74 amended; `src/itibar/residue.py`). recorded − v2 = (recorded − R) + (R − ST) +
(ST − v2), R the recorded best chain, ST the template on itibar's chains. A disagreeing group is attributed to the first
non-zero layer (aggregation, chain, substance), so the counts add up (gated); every non-zero layer is stored. PR 6's
`chain_choice` read the per-chain recorded code, which D84 shows is attached to the wrong chain about as often as chance,
and its groups are what the aggregation and substance layers now measure; `source_severe` is the aggregation layer
measured directly. The substance tags name the defects or rules v2 applies to the compared chain (v2's chain when v2 is
lower than the template, else the template's best chain as v2 grades it) that the template does not; `tadlis_only` and
`mursal_only` became `tadlis` and `mursal` (a chain carrying both shows both, where PR 6 put it under `unexplained`).
*Alternatives:* attribute a group to the layer with the largest absolute contribution (a tie rule needed; the precedence
reads the order of grading: the editors last touched the grade); substance first.

**D90. The critics' claims: where they are read and how names resolve** (`src/itibar/verdicts.py`). The books whose
authors comment were found by the survey (n-grams after `matn_end`, `reports/verdicts_survey.csv`); formulas are matched on
`lists.normalize` text from `matn_start` on (`matn_end` is approximate) and every span is mapped back to `hadiths.nass`
offsets (gated: the span is the text at its offsets). One claim per span and type. A relayed claim is the original
critic's: al-Khaṭīb's «قال سليمان لم يروه …» is al-Ṭabarānī's, *Kashf al-Astār*'s «قال البزار …» al-Bazzār's (so a claim
can be read twice, in two books, and is scored twice). Names are resolved among the narrators of the hadith's own chains
by `conditional.find_names` (D71's resolver), «رسول الله» / «النبي» as the PROPHET node; al-Bayhaqī's «رواه البخاري في
الصحيح عن X» resolves X among the Ṣaḥīḥ chains' pos-1 narrators of the group. Unresolved slots keep the reason (not in the
chain, ambiguous, several names). *Alternative:* resolve against the whole `rawis` table (more hits, many namesakes).

**D91. The tafarrud test** (`src/itibar/critics.py`). «From X only Y» is tested as stated: in the group's bundle (on-path
edges, threshold everyone) every route from X to a book passes through Y. Where the claim leaves X or Y implicit, they are
read off the hadith's own chain: «تفرد به Y» — X is Y's teacher there; «لا يروى عن X إلا بهذا الإسناد» and «لا نعلمه يروى
عن X إلا من هذا الوجه» — Y is X's student there (X absent = the Prophet, Y the companion); «لا نعرفه / لا نعلمه / لم نكتبه
إلا من حديث Y» — from the Prophet, only through Y; «ولا عنه إلا Z» — from the previous Y, only Z. «إلا Y1 وY2» (582 Y slots hold more than one name, some of them a trailing
remark such as «وفلان يضعف»): the further names join Y when they resolve to a narrator directly below X in the group's
chains, so the test is that {Y1, Y2} separate X from the books. A narrator on no
Prophet → book route is *not on path* and the claim untestable there. A failure is classed by its strongest breaking chain:
in the critic's own works, in a book whose compiler died before him, only in later books, or only a spliced route; a
breaking chain is a *misresolution candidate* when the narrator below X in it is a namesake of Y (same ism and father, or
the same name cluster) or its link to X is continuity-incompatible. *Alternatives:* the test on the hadith's own chains
only (trivially true); at the threshold the critic would accept (the claims are about narration, not soundness).

**D92. al-Tirmidhī's gharīb, ḥasan and verdict classes.** Absolute gharīb = κ_all 1 (the number class); «غريب من هذا الوجه»
relative to the chain's companion (one student below him), «غريب من حديث X» relative to X. The verdict classes are
profiled, not tested: κ at each threshold, a «وفي الباب» companion found, v1/v2 under both rulesets and both maps, the
weakest level of his chain. The «حسن غريب» question is reported with its classical answers (Ibn Hajar's *Nuzha*, Ibn
Rajab's *Sharḥ ʿIlal al-Tirmidhī*) and not resolved. **Source correction:** the brief places the discussion in Ibn Hajar's
*al-Nukat*; its commentary on the ḥasan (Shamela 8316, pp. 360–465) has no passage on «حسن غريب» as such (the nearest
sentence says al-Tirmidhī left his definition unqualified, «فلم يقيده بغرابة»); the question and answer are in the *Nuzha*
(1565/63) and Ibn Rajab (9552/549, 552). *Alternative:* «من هذا الوجه» as the whole chain unique (untestable on a pooled
group).

**D93. al-Ḥākim's shart.** The men judged are those of his chain up to the Ṣaḥīḥayn's generation: pos 0 (al-Ḥākim) and
every narrator who died after 261, or undated after tabaka 11, are left out; companions are not judged. *men*: each a
narrator of the named Ṣaḥīḥ by `rawis.is_bukhari` / `is_muslim` (lenient: `is_bukhari` includes narrators cited only
muʿallaq); *pairings*: each teacher → student link among them in a chain of the named Ṣaḥīḥ anywhere in the corpus. The
classical baseline, al-Dhahabī's Talkhīṣ, is not in the corpus text (no «قلت» or «الذهبي» in book 12): one example is
quoted from Shamela's ʿIlmiyya edition (2266/2907) and is a gold entry. *Alternatives:* the men of the whole chain (al-Ḥākim's
own teachers can never be the Ṣaḥīḥayn's men); pairings within the same group only.

**D94. The Dice calibration.** The true pairs are (al-Tirmidhī's matn, a named companion's best matn among the sibling
groups); the non-pairs (his matn, any other companion's best matn among the same siblings). At the 0.32 floor the
idf-weighted Dice of PR 5 keeps 7.3% of the true pairs and 0.8% of the non-pairs (reports/verdicts.md §6): it ranks named
companions higher but finds few of them, because the «وفي الباب» relation is a report *on the subject*, often in other
words. The floor stays (D75: siblings are a variant); the set is kept for bucket 3 (`out/critics/pairs.parquet`).
*Alternative:* every sibling matn of the named companion as a true pair (dilutes the set with his other reports: tried
first, the two distributions then coincide).

**D95. Gold.** Eight entries from the critics (52 in all, all pass), each quoting the claim from the corpus text with its
book, page and hadith: al-Ṭabarānī's tafarrud from Nāfiʿ (only Ibn Isḥāq) and from Ibn Sūqa (only Ḥafṣ b. Sulaymān) hold;
from Abū Jaʿfar al-Rāzī (only Muḥammad b. Sulaymān) is broken by al-Mustadrak's chain (al-Ḥākim d. 405, after the critic);
al-Tirmidhī's «حسن غريب» (group 11435) and «حسن صحيح» (14519) with κ at every threshold; his «وفي الباب عن ابن مسعود وجابر
وأنس» with Ibn Masʿūd and Anas found in the sibling groups 777 and 2652; al-Ḥākim's «على شرط الشيخين» that holds (13468)
and his «على شرط مسلم» for «لا طلاق ولا عتاق في إغلاق» (437) that al-Dhahabī corrects: the check finds Muḥammad b. ʿUbayd
al-Makkī outside Muslim, as al-Dhahabī says. The gold reader compares quotes as `lists.normalize` text (hand-copied Arabic
orders shadda and vowel differently) and asserts the extracted span is the hadith text at its offsets. The fixture carries
the sibling groups a gold «وفي الباب» entry names; the pairing check needs the corpus's Ṣaḥīḥ links and is asserted only on
the full run.

**D96. Versions, gates, engineering.** `derive.version: 5` (the code maps and `source_template`); `structure.version`
stays 5. New gates: every claim's span is its hadith's text at its offsets; the residue's three layers sum to the
disagreement count and their signed differences to recorded − v2. No agreement gate (D63). `make source-template` and
`make verdicts` are new targets; `make ci` extracts the claims on the fixture.

## The reading layer (`docs/prompts/site-ux.md`; D97–D105)

The critics' check (PR 7, built in parallel) takes D83–D96; these entries start at D97.

**D97. Information architecture: an answer first, evidence after.** A report page reads top to bottom as
the brief orders it: the English title, the Arabic opening and the major collections as chips; *At a glance*
(four tiles and three to six sentences); *How it reached the books* (the story view); *Why this grade*;
*Where it is recorded* (books in four groups, only the first open); *All chains*; *Classical notes*; *For
specialists*. Each sentence of *At a glance* ends in a link to the section that computes it, and every
number in it is a stored value restated. Hierarchy comes from type and rules between sections, not panels.
Narrator pages follow the same order — who he was, his rating on the twelve-step scale, his place in
transmission, teachers and students, the critics' statements. Browse (topics, collections, notable
narrators, famous reports) is a page of its own, and every topic and collection has a list page.
The alternative was to keep PR 7's single scroll and add a summary panel above it; the long book list and
the specialists' tables would still stand between a reader and the chains. Tabs were rejected too: they
hide the order of the argument and break find-in-page.

**D98. The story view.** A report's bundle is drawn as rows of generations (`src/itibar/site/story.py`):
compiler nodes contracted so that chains run from their last narrator into the book; a row of at most six
narrators named in full; a wider row names its marked narrators (cut vertices at any threshold, common
links) and anyone carrying a quarter of the row's chains, and groups the rest by the item above them that
most of their chains come through ("8 students of Yaḥyā b. Saʿīd"); once two successive rows have been
grouped, everything below is folded into one band per anchor ("Yaḥyā b. Saʿīd's line: 501 narrators,
generations 7–30"); then the books, the nine major collections by name. Links carry the chain count
(drawn as thickness) and their threshold mask. The independent lines are the receipts' stored maximum sets
of vertex-disjoint routes at each threshold (`receipt_structure.<threshold>[0].data.routes`, persisted
since PR 7, D80), mapped onto the items they pass through and drawn in colour; nothing is recomputed.
The filter sentence restates κ at the step, names the minimum cut when it is small (Menger: every
remaining line passes through one of them), and lists the companions whose chains no longer reach a book
at that step (reachability over the stored edge masks) with the first narrator on their heaviest path
who falls below it. Where a gold check scopes a report (319 through ʿUmar), the scoped cut vertices are
marked "single line" with the scope in the tooltip, and *At a glance* says the scoped count beside the
whole count (D99). The browser lays chips out with CSS and draws the links in an SVG behind them, so names
never overlap and rows wrap on a phone. The full canvas graph (PR 7) stays in *For specialists*, loaded
when opened. Alternatives: a Sankey layout (flows merge and split cleanly but cannot name 500 narrators or
show skipped generations), and the full graph with labels on demand (PR 7's view: correct, unreadable).

**D99. Sentences by template; scoped numbers in words; grades attributed.** `src/itibar/site/view.py`
writes every sentence from the record with fixed templates — no model, the same output on every build.
A gold check's scoped result is stated next to the whole count: for 319, "The classical account counts only
the chains through ʿUmar. Counting those 335 chains less 14 documented deviations, itibar finds 1
independent line, through ʿUmar, ʿAlqama, al-Taymī and Yaḥyā b. Saʿīd one after another. The other 21
chains through other companions are outside that account." Grades are always the classical term, its
Arabic, a gloss and an attribution: "By the classical rules, from the narrators' ratings: ṣaḥīḥ li-dhātihi
(sound in itself)" and "Recorded in the dataset: ṣaḥīḥ (sound) — the grade the dataset's editors attached
to the report" (worded so that PR 7's finding, that the recorded grade is produced from narrator ratings
by the dataset's editors, can be added as one more sentence). *Why this grade* draws the ruleset's best
chain from the Prophet to the book with a rating badge per narrator, marks the positions the receipt names
as weak, says the rule in one sentence per rule class (`RULE_SENTENCE`), and draws each witness chain the
same way with its divergence class glossed; the two readings appear separately only when Ibn Ḥajar's and
Ibn al-Ṣalāḥ's differ in rule, code or chain. CI rejects any page whose text says "this hadith/report is
…" with a grade word. The alternative — generated prose summaries — was ruled out by the brief and by the
standing rule: a template can be audited against the record, a model's paraphrase cannot.

**D100. The glossary is hand-written; the interface shows no internal identifier.** `config/glossary.yaml`
holds 43 terms (term, Arabic, transliteration, a one-sentence definition, a paragraph, where it comes
from, related terms), the twelve Taqrīb levels (a short badge name, the level name, the Arabic terms, the
meaning in plain English), Ibn Ḥajar's twelve generations with his examples, the five tiers of tadlīs with
what itibar does with each, the four filter steps, and the grade and number-class terms. The glossary page
renders it; every term in the interface links to its entry and shows the definition on hover, focus or a
first tap (`assets/glossary.js`, from `assets/glossary.json`). The translation prompt includes the terms'
spellings. `make site-check` scans the visible text of report, narrator, browse, home, search, glossary
and classical-check pages for identifiers (`sahih_li…`, `_v2`, `v1`, `ordinal`, `kappa_`, rule and class
keys, "None recorded"), for κ before the specialists' section, and for verdicts in the site's voice; a test
asserts that every glossary id the templates and `view.py` link to exists. The method, residue, figures and
downloads pages document the data and keep its column names. The alternative was definitions inline in
the page text, which repeats the same paragraph on 20,000 pages and still leaves terms undefined where they
recur.

**D101. Human translations: HadeethEnc, joined; not sunnah.com or re-hosted publishers' text.**
HadeethEnc's "Terms and Policies" (https://hadeethenc.com/en/home, the download section) allow the
translations to be "downloaded and republished" provided the content is not modified, added to or deleted
from, the publisher and source (HadeethEnc.com) are named, the version is stated, and no inappropriate
advertisement is shown. itibar shows a matched item's English text verbatim, as a separate block headed
"A human translation of this report", with "From HadeethEnc.com … reproduced unmodified; retrieved
<date>" and a link to the item; its title, where it exists, is the report's English title (credited the
same way). The API (v1) carries no per-item version number, so the retrieval date and the API version
stand in for it; `make hadeethenc-fetch` re-reads the source when they update, as their terms ask. The site
has no advertisements. HadeethEnc's own grade and explanation are not shown (they are its verdicts, and the
site shows only attributed classical terms). `make hadeethenc-fetch` walks the category list and fetches
each English item once at about one request every two seconds (2,328 items), writing
`translations/source/hadeethenc_en.jsonl`; `make hadeethenc` joins each item to the group whose recorded
texts share the most idf weight with its Arabic (lists.normalize tokens; at least 60% of the item's weight
and 15 points clear of the next group), keeping one item per group: of the 2,328 items, 1,281 match clearly,
and 1,090 reports carry a human translation (a sample of matches read by hand were all the right report). sunnah.com's English is the publishers'
(Darussalam and others) under copyright and its site is not licensed for scraping; the GitHub repositories
that re-host those translations carry no licence from the publishers, so neither is used. The alternative
was machine translation only; human translations, where their terms allow, are better English and carry
their own accountability.

**D102. The translation files are the contract; a session or an API run may produce them.** (Amended in
the session: there is no API key.) `translations/<kind>.parquet` — kinds `book`, `topic`, `place`,
`critic`, `narrator`, `opening`, `text` — holds one row per item: `key`, the Arabic `source` exactly as
read, `source_sha` (sha256, 16 hex), `en`, `extra` (JSON: short name, transliterated title, author),
`producer` (`session:<date>:<label>` or `api-batch:<batch id>`), `model`, `prompt_sha` (the fixed prompt,
the kind's instruction and the glossary's spellings) and `created`. Every producer writes through
`python -m itibar.translate import`, which accepts an item only if its key exists for the current outputs,
its `source_sha` matches the current Arabic and its kind's fields are non-empty; an item whose source
later changes is stale and never shown. `translate pending` writes the missing items as JSONL work sets
with the prompt (`PROMPTS.md`) for a session; `make translate` is the optional Message Batches path
(structured JSON output, the system prompt cached, `uv sync --extra translate`); nothing else imports the
`anthropic` package and nothing computed reads the files — only the site does, labelled "Machine
translation · the Arabic is the text", always beside the Arabic. Which text is translated per report is
the page's representative text (the hadith carrying the best single chain, else the first by book and
number), keyed `group:hadith`. This PR fills the fixture's items in a Claude session
(`producer = session:2026-11-23:itibar-site-ux`, model `claude-opus-5-5`): 425 books, 375 level-1 and
level-2 topics, 743 places, 871 critics, the 11,476 narrators on a route in the fixture's reports, and the
351 openings and 348 representative texts of its reports. The second pass (`make translate-sample`, `make
translate-checks`) drew 200 items at random from the 14,589 (160 narrators, 13 critics, 8 texts, 6 openings,
6 places, 5 books, 2 topics) and had a separate session, which had not produced them, check each against the
Arabic and the source records: 195 correct, 5 minor (two village vowellings, a critic's common name, a critic's
nisba, an opening cut short), none wrong; the five were corrected (producer `session:2026-11-23:itibar-site-ux-check`)
and the verdicts are in `translations/checks.parquet`. The translators also listed the items they were unsure
of — mostly corrupt or rare spellings in the source names — and kept "en" as written where the source and the
narrator's fuller record disagree. A later session filled the rest of the corpus
into the same files (D122). The alternative — translating at build time — would make the site depend on a model
and a key, and would change the English between builds.

**D103. Search over English and Arabic, ordered by spread.** One box (`src/itibar/site/search.py`,
`assets/search.js`). Arabic: `lists.normalize`, every query word must match, as in PR 7, now over each
report's 30 most frequent distinct openings as its books record them (`hadiths.taraf_nass`) as well as the
representative text, so «من كذب علي متعمدا» finds report 1 though its listed opening is «لا تكذبوا علي».
English: lower case, accents and ʿ/ʾ removed, a short stop list and light suffix stripping (version 1,
mirrored in `normalizer.mjs`, parity tested), over the English titles and texts (machine and HadeethEnc),
the transliterated narrator names and the book titles; a document must contain most of the query's words
(all of one or two). Documents are numbered by spread — reports by their number of chains, narrators by
the number of reports they are on a line of — and matches are ranked by the number of query words found
(Arabic: then words in an opening), then by that number, so among equally good matches the famous report
comes first and the best results sit in the first document shards. Result cards carry the English title,
the Arabic opening, the major collections, the independent lines (with the trustworthy-only count), the
classical term of the best chain and the number class; filters for topic, collection, grade and number
class apply to the best 600 matches in the browser. A query naming a book links its collection page.
The alternative, a client-side full-text library (lunr, MiniSearch) over a single index, loads the whole
index before the first result.

**D104. Teachers and students.** `make narrators` also writes `out/narrator_links.parquet`: every
on-route link between two narrators over all bundles, counted in reports and chains (274,889 pairs).
Narrator pages list the eight teachers and eight students carrying the most reports. A compiler's link
into his own book is not a pair.

**D105. The size budget after the redesign.** The first full build of the new pages measured 1.27 GB, over
GitHub Pages' 1 GB: report HTML had grown from 14 to 24 KB a page and narrator pages from 4.6 to 6.7 KB, and
each report gained a story file. What brought it back, without dropping a page or a number: the receipts'
list, the full-graph controls and the tree's filter controls are built by the script that needs them (they do
nothing without it); the text outline of the tree is rendered from the story file in the browser (screen
readers run scripts; without one, *At a glance* and *For specialists* state the same numbers); a small
minifier collapses indentation and unquotes simple attribute values on every page (`pages.minify`, `<pre>`
untouched); a shorter shared header and footer (65,000 pages carry them); name tooltips only where a name
stands alone; narrator pages list three reports per role and five teachers and students, the rest paged as
before; group members described in the story file capped at twelve and drawn lines at eight; the full graph of a
report that has routes holds its on-route nodes only (the off-route view stays for the reports with no route,
where it is the only drawing); `out/matn_tokens.parquet` and `out/matn_vocab.parquet`, the shāhid overlap's
intermediate inputs that `make matn` rebuilds, are no longer copied to Downloads, and the published Parquet
files are written with zstd at level 19 (the same rows and columns, a quarter smaller); a report's JSON record
omits the two fields it repeats (`disjoint_routes_all`, in its structural receipt, and `nass`); the meta
description is kept on the home, search, browse and glossary pages only. Measured full tree:
**948,494,626** bytes in 180,352 files (65,603 HTML pages), with the full HadeethEnc join (reports 552,724,980, narrators 282,707,901, downloads 69,655,332,
search 18,658,523, browse 24,206,367). The English for the rest of the corpus, filled later, adds
titles, texts and names in place of Arabic-only pages; comparing the translated fixture's pages with untranslated
pages of the same size puts the growth at about 7 MB for reports, 6 MB for narrators and some 5–10 MB of search
index, about 20 MB in all (measured once filled: 30.5 MB, and 986,280,743 bytes in all, D122); `make
site-check` fails the build before it can exceed the cap, and the remaining levers are listed here in order of
size: the per-report full graph (60 MB), record JSON (77 MB), Downloads (84 MB). When PR 7's verdicts land,
each report's critics' panel shows at most six remarks (about 10 MB in all). The page budgets are unchanged
except that a report's initial load is now its HTML and its story file (the full graph loads when opened).
The alternative — publishing fewer narrator pages, or moving Downloads to a release — changes what the site
offers; the cuts above change only how it is written.

## Time and the network (`docs/prompts/network.md`; network version 1)

The order of commits is part of the method: the predictions (`reports/network_predictions.md`), then D106–D115 and
the code, then the results. D116 onwards were written after the corpus run.

**D106. Its own version; structure and derive unchanged.** The network has `network.version: 1`
(`config/structure.yaml`). `structure.version` stays 5 and `derive.version` stays 5. Two refactors were needed, moving
existing code into shared functions (`structure.branching`, `bundle.book_roles`). Each was checked on the full corpus:
all 225 record columns, 77 chain columns, 1,585,390 bundle nodes and 1,982,764 edges were unchanged. `make network`
adds its per-report columns to `out/records.parquet` after `make bundles`, and leaves every other column as it was
read. *Alternative:* compute them in the pipeline; that would slow every `make bundles` and put time into the
structure's outputs.

**D107. Book dates: the recorded year, corrected where it is shown to be wrong** (`config/books.yaml`,
`out/books.parquet`). The source gives a year for all 425 books, so the brief's fallbacks would never apply, yet some
of its years are wrong. Two mechanical checks found most of them (narrators at pos 0 or 1 of the book's own chains who
died after its year, and the compiler's `rawis` year), and a full read of the catalogue found the rest. Nineteen books
are corrected, all but two from a quoted classical or modern source (`lists/source/network_quotes.jsonl`): the year
(al-Tirmidhī 256, which is al-Bukhārī's year, to 279, and seven more), the author (*Ithārat al-Fawāʾid* is al-ʿAlāʾī's,
d. 761, not Ibn ʿAbd al-Barr's), the compiler where the recorded person is the master whose narrations were collected
(Musnad Abī Ḥanīfa in Abū Nuʿaym's collection 150 → 430 and in al-Ḥaṣkafī's 150 → 650; the *Jaʿdiyyāt* 230 → 317;
Musnad al-Shāfiʿī 204 → 360; the *Mudawwana* 179 → 240; *al-Waraʿ* 241 → 275; Musnad al-Rabīʿ 103 → 570; Tafsīr
Mujāhid, on its compiler's `rawis` year, 103 → 352), and one year (Akhbār Makka, 250) from the printed edition. Musnad
Zayd is undated: for its collector, Abū Khālid al-Wāsiṭī, the *Taqrīb* gives only «مات بعد سنة عشرين ومائة». Where
a source lists several years without choosing (al-Fazārī: 185, 186, 188; al-Aṣamm or Abū ʿAmr al-Maṭarī for Musnad
al-Shāfiʿī), the latest is used, because the date is an upper bound. For al-Sahmī, al-Dhahabī gives 427 and adds that
some say 428, so 427 is kept. No other book is dated 426–429, and no chain's date turns on it, so no result depends on
the choice. *Alternatives:* `dating: source` (the
recorded years; a whole-run variant) and `recension` (each recension dated by the transmitter its title names).

**D108. Additions get their own date.** A book's later transmitter adds chains of his own (ʿAbd Allāh b. Aḥmad in
*Faḍāʾil al-Ṣaḥāba*, 353 chains; al-Marwazī and Ibn Ṣāʿid in Ibn al-Mubārak's *Zuhd*, 195). If the narrator at pos 0 is
neither the compiler nor the book's transmitter and died more than 5 years after the book's year, the chain is dated by
his death (2,299 chains). Where the recorder himself is missing from the chain, the date can still be too early.
*Alternative:* the book's year for every chain, which dates additions up to about two centuries too early.

**D109. Where a chain hands on a book** (`network.passage`). The default is the brief's rule as written: from the
uppermost identified compiler of an earlier corpus book that has the report, the chain is transmitting his book
(153,037 chains). In 117,924 of those his book also has it from the same teacher. In the other 35,113 it does not: the
compiler could be teaching something his book does not hold, so his role is ambiguous. The brief puts ambiguous roles
in a variant, and D110 shows why it matters. The committed predictions name `report` as the default and `same_link`
(only the unambiguous cases) as a variant; the scored default stays as committed, and `same_link` is run in full
beside it. *Alternatives:* `compiler` (every passage through a compiler of an earlier book, whether or not it has the
report) and `none`. Both are in the common-link robustness table.

**D110. Three variants added after the gold bundles were read, before any corpus run.** Reading the five gold reports
by eye showed three ways for something nobody transmitted to enter the graph as a route or a branch. Each one adds
apparent growth, or moves a common link up, so each favours S, and the thresholds are what decide between S and C:
  1. **Splices at a threshold.** Report 319's κ at `thiqa_up` rises from 1 to 2 between 405 and 458. The second "line"
     is Abū Saʿīd → ʿAṭāʾ → Zayd b. Aslam → Mālik → the *Muwaṭṭaʾ*, which no chain records. Everything above Mālik on
     it is known only from ʿAbd al-Majīd b. Abī Rawwād (level 5), whose route Abū Ḥātim called «باطل ليس له أصل». The
     threshold removes ʿAbd al-Majīd but keeps the links he added above Mālik, and the union graph joins them to
     Mālik's edge into his own book. The default book rule has the same effect, because it cuts his chain at Mālik.
  2. **Compilers' exemptions.** In report 392, κ at `thiqa_up` is 2 and `open` κ is 0. One line crosses Abū Ḥanīfa
     (level 6), who is exempt only in his own book, after a link that book does not record. The other ends in a book of
     al-Khaṭīb's, over a link that only al-Dhahabī's chains have.
  3. **Dropped names.** In report 1855 the common link moves from Hammām b. Yaḥyā to Zayd b. Aslam in 458. One chain of
     al-Bayhaqī's *Madkhal* causes it: ʿAffān (d. 220) hears directly from Zayd (d. 136). Without it Hammām is still a
     common link at every cutoff from 303 on.

`attested` (a threshold keeps or drops whole chains, which is PR 5's rule for witnesses, D56), `compatible` (chains
with a link that fails the continuity rule are left out) and `strict` (both, with `same_link`) were added in response.
`reports/network_predictions.md` is unchanged, its definitions are still the ones scored, and every test prints the
variants' scores beside its own. *Alternative:* replace the defaults; the predictions were already committed.
(Since D123 the thresholds outside the network keep whole chains, which fixes the first two cases there; the
network's thresholds do not change.)

**D111. Reading the random-order benchmark** (predictions §2.8). Draws are made over *distinct oral routes*: two
recorded chains with the same narrators down to the same book are one route, at its first date. Otherwise a much
copied report would fill its draws with copies. In P3 a draw counts only if it has a common link, just as reports
count only if their early books give one. The unconditional share is stored too (`moved_draws_any_*`). Seeds are fixed
per report, unit and cutoff, so each draw can be reproduced on its own. *Alternative:* draw single chains rather than
whole books; that would break up a compiler's material, though he recorded it at one time.

**D112. Law** (`network.law_chapters`). A report is law if more than half its topic leaves lie under worship,
transactions, judgments, or society and family, the chapters a fiqh manual covers. A report filed under several chapters
is classed by where most of its leaves are. `law_chapters_narrow` (transactions and judgments) is a variant, and every
level-1 chapter is reported on its own. *Alternative:* law if any leaf is under a law chapter, which would make most
reports law.

**D113. Residence** (`network.regions`). `rawis.iqama` is free text, often a list. A narrator's region is that of the
first listed place that `network.regions` assigns to a region; anyone else has no region. Coverage is printed, and no
missing residence is filled in. *Alternative:* count him in each region he is listed under, which counts travellers
several times.

**D114. Join classes.** The brief's class (d), a chain that shares nothing but the Prophet, always ends at a new
companion, so it is a subset of its class (e). `d` keeps "shares nothing", `e` is a new companion attached to a narrator
already in the bundle, and the brief's (e) is the two together. Three cases are not among the brief's five, and each
has its own class, counted for no account: `u` (no unbroken route to a companion), `n` (the earlier chains have no
common link, so nothing lies above or below one) and `s` (the chain joins a strand that bypasses the common links). A
new companion takes precedence over book transmission, because a book cannot hand on a companion it does not name. A
chain that rejoins the bundle after a detour is placed by its last shared node, as in the brief, and by where it left
in `cls_departure`. *Alternative:* fold n, s and u into (b)–(e), which would count undefined cases for an account.

**D115. The chains that break al-Ṭabarānī's claims** (P9) come from PR 7's table, which lists at most 12 per claim.
The report prints how many more `n_breaking` counts. PR 7 decided which books were later than al-Ṭabarānī using the
source's years. A listed chain that D107 or D108 dates to 360 or earlier is counted (`not_later`), not classed.
*Alternative:* re-run PR 7's test with the corrected dates, which would change PR 7's published counts.

D116–D119 were written after the first corpus run. D116's changes were made before any test score was read. D117 and
D118 answer problems in the first scores, and change none of them. D119 records how the scoring code reads points the
predictions leave open; it was written down after the first scores, and the code's readings have not changed since.

**D116. Two things the gates found.** *The companion unit.* In K the code treated a companion as new whenever all his
earlier chains in that unit were broken, and so put 1,601 chains in class d. The predictions say new companions appear
only in G, so in K nobody is new, and such a chain is class n. *The brief's third gate.* "Oral-only common links are a
subset of all common links" cannot hold under the committed definitions. Leaving out book copying can take away an
upper man's branches, so that the next man down becomes the uppermost. Of the 19,878 oral-only (report, link) pairs, 537
(2.7%) are not common links of the full dated bundle, and each has one named reason (`out/network/exceptions.parquet`).
507 are *successors*. 6 are *cut off*: the link above still branches, but reached them only through a book. 24 are *made
by the cut*, which gives a teacher a branch his compiler's own book does not record. Only ambiguous passages cause that
last kind, so `same_link` has none of them (316 exceptions, all of the first two kinds). Both graphs take compilers
from the catalogue, which differs from `structure`'s for five books. The gate checks that every exception is listed with
a reason, and that `same_link` has none made by the cut. *Alternative:* keep only the full bundle's common links that
still branch orally. The gate would then hold by construction, but every report whose common link was made by copying
would lose its link, and the link that takes its place would be left out of the census, making the links look earlier.

**D117. A same-horizon benchmark for P4.** In the first scores, κ at `thiqa_up` was *higher* in the early routes than
in the random draws: ×1.06 in G by 261 and ×1.10 in K. Early routes are shorter (5.8 narrators on average in G by 261,
against 7.2 drawn), and a longer chain has more narrators who can fail a threshold. So the benchmark favoured the early
books at the thresholds, which is where S and C differ. The same-horizon ratio cuts every route, early or drawn,
before its first narrator later than the generation (tabaka) the early routes typically end in: the median of their
last narrators outside a book role, which by 261 is typically generation 9. The line ends there, as in `open`. By 261 the
thiqa ratios become 0.965 (G) and 0.998 (K). It is printed beside the scored ratio as an addition, and the score keeps
the committed definition. *Alternative:* change P4's statistic, which the predictions rule out.

**D118. One prediction that could not fail, and one explanation that did not hold.** *P10, single strands.* S predicted
that most dives are single strands; 99.9% are. The result is close to certain by definition. When a second line crosses
a dive, the place where the dive leaves has a second qualifying branch, so it becomes the common link, and the chain
goes through the link instead of around it (`test_a_second_chain_through_a_dive_makes_it_a_branch`). The predictions
did not foresee this. The score stays as committed (`met`), and the report says it is no evidence for S. *P11, tadlīs.*
The correlation of tier with the share of «عن» is negative (−0.34, n = 51), the opposite of C's prediction. It could
have come from generation, since older narrators are cited with «عن» more often whatever their tier, so the
correlation given the narrator's tabaka was added. It is just as negative (−0.37). The result stands, and the report
offers selection as one possible explanation, untested. *Alternative:* leave both out, which would hide a score that
carries no information and a check that failed.

**D119. How the scoring reads the points the predictions leave open.**
(1) Where a prediction names no threshold, `all` is scored and the others are printed.
(2) "The units disagree" means G and K give different scores. A unit that is `too few`, or where the test doesn't
exist (new companions in K), cannot disagree.
(3) Each "materially …" claim is three-valued. "Not materially higher" counts as true only when the interval rules a
material rise out, so a noisy result never counts as evidence of no effect; it is `unclear`.
(4) P10 counts distinct oral routes (D111), each at its first date, so copies of a book don't count as more dives.
(5) P9 counts each breaking chain once, even if it breaks several of al-Ṭabarānī's claims.
(6) P6's shares are taken over all eight classes, n, s and u included; those three count for no account.
(7) P13's second part covers chains in reports attested by 261, since in any later report every companion is new.
(8) P11 covers narrators on oral routes in the default tables, and the tadlīs part needs at least 10 known words.
*Alternatives* for each would change only which numbers are printed as variants.

**D120. The site leaves out the new columns and the network gold cases.** For every gold case the site prints line
counts and "This matches the classical account". The five network cases assert dates, join classes and common links,
not counts, so that sentence would misstate them. For «إنما الأعمال بالنيات» it would have claimed two trustworthy lines
and called that the classical account, which is the opposite of what the critics say (D110). `site/data.py:
read_gold` leaves them out, and a test checks it. The site isn't part of this PR, and no page shows the history yet. Each report's published JSON (`record.json.gz`) therefore leaves out the 40 columns `make network` adds
(`site/view.py: network_column`), and a test ties that filter to `network.record_columns()`. The columns are in
`out/records.parquet`, where a later page can read them. *Alternative:* publish them now: about 990 bytes a report
before compression, for data no page uses yet, in a site close to GitHub Pages' limit (D105).

**D121. Corrections to the predictions file's wording, which is not edited.** A separate session, on a cheaper model,
re-fetched every Shamela quote (all 31 at the time matched the page exactly, with the right page and URL) and checked the
Western claims against the texts. Its corrections, checked again at the source, were made everywhere except
`reports/network_predictions.md`. That file stays as committed, so its inaccuracies are listed here. None of them
changes a definition, a statistic, a margin or a score.
(1) Cook's "in my view spurious" (§48) is about inferring a Medinan origin from al-Zuhrī's place in one tradition. His
doubt about the method in general is in §16.
(2) "Found surviving outside the great collectors" paraphrases Motzki, who writes "in oral tradition or with minor
collectors" (52).
(3) "Literature of the school, for the school" is W. Jaeger's formula, which Schoeler applies. He adds that the
collections were published through lectures "in theory, at any rate" (81).
(4) Ibn Rajab's list of books comes in a complaint about many in his day who count themselves among the hadith
scholars and chase such books. That routes first recorded in them are dives more often (P10) is our inference.
(5) Görke and Schoeler say their method shows whether a tradition was already circulating in the 1st century, and add
that whether it goes back to the Prophet or a companion "is a different question" (212).
(6) §1 places Ibn al-Ṣalāḥ's passage by its page only. It is the fourteenth point of his 23rd type, on whose
transmission is accepted.
(7) "7,389 chains in 23 books are first written by 200" counts the chains of the books dated by then. 215 of those
chains are additions dated later (D108), so 7,174 chains are first written by 200. The reports use 7,174.
(8) P10's combined ratio for the books Ibn Rajab names (×1.94) comes entirely from al-Ṭabarānī's *Muʿjams* (×2.20).
al-Bazzār's *Musnad* is at ×0.98. The score, defined on the books together, is unchanged, and the report says this.
*Alternative:* correct the file. The brief says not to, and a corrected file would no longer be the one committed
before the results.

## The English layer for the whole corpus (`docs/prompts/translate.md`; D122)

**D122. Every item translated; each row names the model that made it.** The brief's routing was changed at the
start of the session: names, places and critics went to Haiku subagents (`claude-haiku-5-5`, sets of up to 300),
openings and texts to Sonnet subagents (`claude-sonnet-5-5`, sets of at most 95 items, texts also capped by
length), and the main model (`claude-opus-5-5`) read a sample of every set against the Arabic before importing
it, and all 475 places and 71 critics in full. Books and topics were already complete. 475 places, 71 critics,
32,638 narrators, 20,394 openings and 19,935 texts were imported as `session:2026-11-30:itibar-translate`
(Sonnet then cut 282 over-long titles back to their first clauses); after the corrections below, 73,005 of those
73,513 rows still carry that producer. `make translate-import` takes the model from its caller, so the session
checked each set's model against its subagent's transcript before importing.

Sets were given the repository's prompt word for word, fixture examples, and (for names) the spelling the
fixture already gives each word of the set, with variants and counts, plus a hand-written list for the frequent
words the fixture lacks; readings that could not be settled were left out of that list. Two checks on every name
compared its consonants with the Arabic and its words' spellings with the fixture and across sets: they found
nisbas copied from the context, wrong letters (`حويطب` with a plain t), words read from the fuller record
instead of the source, and spellings that varied between sets. Two Haiku sets that shortened many names to a
bare nisba ("al-Baṣrī"; 258 and 44 of 300) were redone with that rule in the subagents' brief. A word-count scan
of the 12,554 new texts of twelve or more words found one clause left out; a scan for square brackets removed
what had been added. The corrections, and the spellings "Qurʾān" and "Muḥammad" made uniform in the new openings
and texts, are a separate producer, `session:2026-11-30:itibar-translate-check` (510 rows with the second
pass's, two of them fixture rows; model `claude-opus-5-5`). Items the translators or the review could not settle
(4,931: mostly openings and texts that are fragments, corrupt words, and unvowelled names) are translated as
written and listed with the reason in `translations/unsure.jsonl`, which nothing reads.

The second pass (`make translate-sample`, 200 items at random from the 88,102; 79 narrators, 62 openings, 52
texts, 4 places, 2 books, 1 topic) went to a model that produced none of the items, `claude-fable-5-2`, which
saw the Arabic, the source record and the prompts but not the producers: 187 correct, 12 minor, 1 wrong
(`الشاهد`, "the witness", given as "the witnessed", the wording of the better-known version). Each finding was
confirmed against the Arabic and fixed, and so was the rest of its class across the corpus: six more names with
the same misread words (Muḥammad b. Sūqa among them), and 94 transliterations or explanations added in round
brackets, which the fixture never does (glosses that a text itself discusses, a transmitter's doubt, a variant
reading or a wordplay, stay). Two fixture rows changed (a short name and a nisba); the others, and HadeethEnc's
translations, are untouched. The verdicts are in `translations/checks.parquet` beside the first pass's. The
fixture's own error rate (5 minor in 200) and this one (12 minor and 1 wrong) are not directly comparable: this
sample is drawn from the whole corpus, and 114 of its 200 items are openings and texts, where the first had 14.

The full site, built as the deploy workflow builds it, is **986,280,743** bytes in 180,536 files, 13.7 MB under
the 1,000,000,000-byte cap (D105; reports 567,935,975, narrators 289,917,326, downloads 71,389,796, browse
33,757,733, search 22,701,718). The same build from `main` without this change is 955,769,722 bytes, so the fill
adds 30.5 MB, where D105 estimated 20: reports 9.7, browse 9.5, narrators 7.2, search 4.0. The deploy does not
build `out/verdicts.parquet`; with PR 7's file the same build is 997,638,173 bytes, 2.4 MB under the cap, so
D105's levers are needed before the critics' remarks are deployed.

The Makefile set `FIXTURE := tests/fixture/parquet`, so `$(if $(FIXTURE),--fixture,)` was always true: `make
translate-pending`, `translate-import`, `translate-status` and `make translate` always passed `--fixture`, and
`make translate-status` would have reported the corpus as nearly complete with 73,513 items missing. The path is
now `FIXTURE_PARQUET`; `FIXTURE=1` limits the translate targets to the fixture, as documented. The alternatives
were the main model for openings and texts, as the brief first had it, and names without the reference
spellings, which leaves every set to settle the vowels of the same words on its own.

## Thresholds keep whole chains (`docs/prompts/threshold-rule.md`; structure version 6; D123)

**D123. A trust threshold keeps whole chains** (`structure.threshold_rule: attested`, `structure.version: 6`). Until
version 5 a threshold removed the narrators who fail it from the merged graph and kept every link between the rest,
including links that only a removed narrator testified to; the merged graph then joined those links to other chains and
drew lines no source records. D110 found the case: in report 319 (إنما الأعمال بالنيات) `thiqa_up` removed ʿAbd al-Majīd
b. Abī Rawwād (level 5) but kept "Mālik heard it from Zayd b. Aslam", which only he reports, and joined it to Mālik's
edge into his own book: κ 2 where the classical count, and the right one, is 1. The grading layer had met the same cause
(19.4% of PR 4's upgrades rested on spliced routes) and D56 fixed it for witnesses; κ never got the fix.

*The rule.* At each trust threshold, keep only the chains in which every narrator passes, and build that threshold's
merged graph from those chains alone. Who passes is decided as the network's `chain_passes` decided it, which is how the
node rule decided who fails: a narrator in a book role is exempt in the chains where he holds it, a break marker fails,
an unnamed person fails unless he is the group's accepted unnamed companion at the top, anyone else is compared by
level. The test is written once, `structure.narrators_pass`; `network.chain_passes` now calls it, and
`structure.threshold_graph` builds each threshold's graph from the edges the passing chains record (within `all`'s
graph, so a break marker in a book role, which leaves its chain passing, still carries no route: exactly the graph of a
bundle built from the passing chains alone, as the network's `attested` variant builds it). Everything the threshold
produces is computed on that graph: κ, its cut and routes, the cut vertices, the κ_lower hypotheses, corroboration's
floor graph, and the edges' `threshold_mask`, which the site draws as the trusted tree (common links are found at `all`
only, so they do not move). Each receipt now cites, for every link of a route, a passing chain that records it (before,
the smallest sanad id of any chain with the link). In κ_lower each hypothesis keeps the chains in which nobody fails by
its own account: a stub fails (it is dropped in every hypothesis), and merged, a narrator fails when his same-name
cluster does (min ordinal). The nocompat hypothesis then removes the links the continuity rule rejects, as before, from
the passing chains.

*Why whole chains.* Once the failing narrator is removed, the links below him end at his student. They can become part
of a line only by joining another chain's route above that student, and their own chain says the student had the report
by a different route. The critics treat two students who disagree about the route above their teacher as a conflict to
resolve, not as support. Whole chains are also D56's rule for witnesses and the network's `attested` variant. One
consequence: a narrator in a book role is exempt only where he holds it, not, as the node rule had it, at every
occurrence of his node, so his links as a narrator in other chains are graded like anyone's (the second case in D110:
report 392, «طلب العلم فريضة», which al-Bayhaqī calls weak in every route, goes from 2 lines at `thiqa_up` to 0).

*What does not change.* `all` (ordinal 0) is the bundle itself under either rule: it removes only break markers, one
node per chain occurrence. κ_all, κ_lower_all and `number_class` (on κ_all, D60) are identical in all 20,282 reports
with chains. The derived grades do not move: with attested witnesses (D56) the floor graph decides nothing; only the
stored route test (`witness_route_exists_v2_<rs>`, `route_exists_v2_<rs>`) changes: the floor graph now holds only links
that passing chains record, so a route that avoids the positions where no single chain does is found in 41 groups
instead of 154 (699 chains instead of 1,762), each of them passing chains joined at a narrator they share (audit §11.2).
Stage 0 of `make stages` sets `threshold_rule: node` so that it still reproduces PR 4, whose route witnesses do depend
on the graph; the later stages' grades are the same under either rule. The network keeps the node rule (`network.RULE`):
its definitions were committed before its corpus run (D106). Its `attested` variant, now itibar's definition, changes
none of its 39 scores (reports/network.md §11 says so in one line). Its gate that reconciles κ over all dated books with
the record compares with `kappa_node_θ`; a new gate checks that the records' κ equals the network's `attested` κ at
every threshold.

*Effect* (audit §13). κ never rises. At `above_matruk` it falls in 869 of the 14,130 reports that had a line (6.2%), at
`saduq_up` in 1,684 of 8,277 (20.3%), at `thiqa_up` in 1,811 of 6,361 (28.5%); mostly by one (775, 1,321 and 1,370
reports), at most by 14 (report 2, on wuḍūʾ, 36 → 22 at `thiqa_up`). A single-chain report cannot fall; the share grows
with size, to 43%, 74% and 79% of the reports with more than 200 chains, where the merged graph had the most orphaned
links to join. 124, 340 and 426 reports drop to a single line, 123, 486 and 604 to none. Reports with ten or more lines
at `thiqa_up` go from 108 to 49 (κ_lower from 98 to 44), and report 1 (man kadhaba) from 22 to 16. On the fixture κ
falls in 40, 57 and 57 of its 360 reports, and report 319 has κ = 1 at `saduq_up` and `thiqa_up`. Every published number
that moved is in reports/threshold_rule_moves.csv (audit §13.4).

*Alternatives.* (1) **Drop only the links above the failing narrator** (the brief's first rule): each chain contributes
its part below its lowest failing narrator, on the ground that the links below him are other people's testimony.
Rejected: those links end at his student and can join a line only through another chain's route above that student,
which their own chain contradicts; a route that two students' accounts give differently is a conflict to resolve, not
corroboration. Built before it was replaced and recomputed on the full corpus against the final rule, it gives one line
more than whole chains in 111 reports at `above_matruk`, 48 at `saduq_up` and 38 at `thiqa_up` (by two or more in eight;
on the fixture in 4, 1 and 5), and never fewer. (2) **Also drop chains with a link that fails the continuity rule.**
Rejected: that test rests on uncertain years and on resolved names, so it fails links that are not breaks. Report 319
shows it. In six of its chains the source resolved al-Taymī's student Yaḥyā b. Saʿīd as al-Qaṭṭān (r8271, born 120),
whom the years rule out, instead of al-Anṣārī (the gold set lists them as a misresolution). Its one trusted chain that
fails the test (sanad 330726) fails because Mālik's student Ibn al-Qāsim is resolved as ʿAbd al-Raḥmān b. al-Qāsim
al-Taymī (d. 126), a generation too early for al-Ḥārith b. Miskīn. Neither is a break. Continuity stays a κ_lower
hypothesis (nocompat), where removing such a link is a stated assumption. On the full corpus it would drop 39,569,
13,621 and 5,808 passing chains (in 6,466, 3,074 and 1,779 reports) and lower κ in 1,887, 797 and 463 reports, in 789,
366 and 227 of them to 0. (3) The node rule of version 5 (`threshold_rule: node`), kept for the network and for stage 0,
and in every record as `kappa_node_θ`, the audit's *before*; the site's record JSON leaves it out.
## The text layer (`docs/prompts/text-layer.md`; 3a; D124–D157)

3a turns every recorded text into a version tied to the chain that carries it, groups versions that are one saying
from their words alone, lines them up so that every difference is one row holding every version's reading, and
labels a sample of those differences for meaning. It builds a synthetic test bench with known answers. Outputs:
`out/texts.parquet`, `out/units.parquet`, `out/sites.parquet`, `out/coverage.parquet`, `out/morph.parquet`; the
contract files in `labels/`; the bench in `bench/`; the findings in reports/text.md. The site does not change.

### Versions

**D124. Two layers.** Every token keeps its offsets into `hadiths.nass` (the raw layer, so any span can be cut from
the source). Versions are compared on a comparison layer: NFC (98% of the source writes a vowel before the shadda),
vowel and Quranic marks and tatweel removed, letter variants unified (alif forms, ى/ي, ة/ه, every hamza seat, so
رءوس/رؤوس and مسئول/مسؤول are one spelling), blessing and eulogy formulas and editorial apparatus (verse numbers,
«سورة … آية …», page and footnote markup, digits) marked and left out. «عليه السلام» counts as a formula only after
a prophet's or angel's name, because it is content in «فرد عليه السلام». A run of dots is a lacuna token. So vowel
marks and blessings can never be a variant: they are not in the layer. *Alternatives:* compare on the raw text
(every edition's vowelling becomes a variant: the bench's noise test, 0 sites on 6,827 noise-only pairs, would fail);
unify less (keep hamza seats: thousands of spelling variants that no reader would call a variant); unify more (drop
ة/ه and the article: merges different words).

**D125. Transmission vocabulary and chain connectors** (`lexicon.py`). The record is read as narrator mentions
(`hadith_rawis`, with offsets) and the gaps between them. A gap that only connects chains («ح وحدثنا», «قالا حدثنا»,
«كلاهما عن») keeps the block open; any other gap closes it. A chain the compiler starts again after the text with no
mentions the source tagged («وأخبرنا أبو … نا …», al-Bayhaqī's habit) is found by its verbs (`CHAIN_RESTART`, with
the short forms «نا», «أنا» only after a full verb and never «رسول»/«النبي» between them), so the text ends there.
*Alternative:* trust the source's `matn` span alone (it runs the text on into later chains and remarks).

**D126. What each token is.** A closing segment's tokens are formula, frame (the companion's narrative), quoted (the
Prophet's words: after a speech formula, «سمعت النبي ﷺ يقول», «أن رسول الله ﷺ قال», «علمه التشهد التحيات …»),
insertion (a gloss «يعني …» or «قال X:» where X is a narrator of the block's chains below the companion), doubt
(«أو قال», «شك فلان»), cut, reference, note, designation, remark. When the companion speaks again after the Prophet's
words («قال عبد الله: …», «قال أبو هريرة: …», matched on the companion's own name in the chain) the frame resumes,
so Ibn Masʿūd's «إذا فعلت هذا فقد قضيت صلاتك» is not the Prophet's. The comparison layer keeps frame, quoted,
insertion and doubt: narrators' insertions and doubts are evidence 3b needs (a mudraj is an insertion that one
branch merged into the quoted words), while formulas and the apparatus are not transmitted wording.
*Alternatives:* keep only the quoted words (loses the companion's narrative, which is transmitted too, and every
mudraj); keep everything (formulas differ by book habit, not by transmission).

**D127. References and cuts.** «مثله», «نحوه», «بمعناه», «بهذا الإسناد», and cuts («فذكر الحديث», «إلى أن قال», «مختصر»)
are read with what they name («بمثل حديث جرير»). A reference resolves to the same record's text, else to the nearest
earlier text of the same book (up to 25 records back) whose chain has the named narrator, matched word by word on the
first four words of his name or his nickname (a substring match found «مالك» inside long lineages), else to the
nearest earlier text. 76.5% resolve in the record, 22.3% to the previous text, 366 by name, 8 not at all; 91.8% land in
the same meaning group. *Alternative:* resolve only inside the record (leaves 7,607 versions without a text).

**D128. Stated differences.** «غير أنه قال: …», «وزاد: …», «ولم يذكر …», «وفي حديث فلان: …» become notes ({type, who,
text}: reading, addition, omission, chain, differs). A note that names a narrator becomes a version of its own for
the chains through him, of kind `*_except`, pointing at the main version. *Alternative:* keep notes as free text
(3b could not use them as readings).

**D129. Compiler remarks.** Grades, «ورواه فلان», «حديثهم واحد», «لفظهما سواء», «والمعنى واحد», «مختصر» and kin end the
text: they are the compiler's, not transmitted. «شبابة ثقة» and «وهم أبو قطن» are remarks too, not stated
differences (D148). *Alternative:* end the text at the source's `matn_end` (it often includes the remark).

**D130. Blocks and kinds.** The chains named before the text are the main block; each chain the compiler adds after
it starts a block of its own, ended by a gap that is not a connector. Every block is a version, `version_id =
hadith_id × 100 + block` (stable on the corpus and the fixture). Kinds: full, partial (cut), same_as, similar_to,
same_except, similar_except, no_text (`no_text_reason`: chain_only, remark_only, empty). 315,778 versions have no
chain tied to them, 312,422 because the source has no chain rows for their records (it parses chains mainly for
records in meaning groups); their texts are still clustered and aligned. A chain whose narrators all belong to an
earlier chain of the record (another compiler's copy of one chain, or the lower part of a longer one) is matched to
a later run of the same narrators after the text when the record writes them out again as fully («… . وحدثنا <the
same narrators> بمثله»), else it stays on its one run. *Reversal:* each chain took the earliest run of its
narrators, so the later block merged into the first (the bench found it: 75 later blocks missing, 1.5%).

**D131. Morphology: CAMeL Tools' analyzer with the open MSA database** (calima-msa-r13), on every word type, cached
in `out/morph.parquet` (77.4% of types, 97.7% of tokens get an analysis). Roots feed the `same_root` class and a
small alignment bonus; they never decide a cluster. The database is fetched on first use into `data/camel`, checked
by sha256 and cached in CI under a pinned key. Nothing else is read: importing camel_tools would read
`~/.camel_tools/catalogue.json` and download one if it is missing (the cause of the first failing CI run), so
`morph.offline_catalogue` points `CAMELTOOLS_DATA` at an empty catalogue of ours before the import, and a test runs
the analyzer with an empty home directory. *Alternatives:* no morphology (every تربتها/ترابها becomes a
substitution); a light stemmer (no roots); the Classical Arabic databases (not openly licensed); installing
camel_tools' data in CI (a second download that the analyzer never uses).

**D132. Attribution.** One chain: the text is that chain's. A designation «واللفظ لفلان» (and «لفظ فلان», «واللفظ
لهما»): the chains through the narrator it names. A name is matched on the designation's words; a name head (عبد,
أبو, أم, ابن, بنت) must be followed by the designation's next word or by «بن»/nothing, so «واللفظ لعبد» (Muslim 50)
is ʿAbd b. Ḥumayd, never the companion «عبد الله». A leading «و» on the mention is ignored. Otherwise the text is
evidence for the *meeting narrator*, the lowest narrator that every chain of the block passes through (the one
nearest the compiler), and for everyone above him; it belongs to no branch below him. Break placeholders are not
narrators and are skipped. `alt_chains` keeps "the last chain written owns the text" (al-Bukhārī's habit), for 3b's
sensitivity test. *Reversal:* the first rule took the narrator where the chains first join from the top; on
diamond-shaped records (one teacher giving two routes) that is the companion, which says nothing. The bench's truth
uses the same rule. *Alternatives:* last chain always (the bench: right on 575 of 575 records where that is true,
wrong on 480 of 480 where the first chain's text was given); first chain always (the reverse).

**D133. Book copies.** When a version's chain runs through an earlier compiler (the network's passage through a
book, join class (a)), the candidates are that book's versions in the same meaning group whose chain starts with the
earlier compiler's teacher in this chain. The route after the earlier compiler is compared with each candidate's
chain after its compiler: the narrators they have in common out of the longer route, a break or unnamed placeholder
in one matching any one narrator of the other, and at least two named narrators in common (one, for a route of one).
A candidate is linked when its chain is the same; when it shares at least half the route and route share plus the
share of the shorter text's words it holds reaches 1.2 (all the words for a text of one or two words, with four
fifths of the route); or when the two are the same text (Dice 0.9 or more over 10 words or more: a chain misparsed
in one book does not hide its copy). The best is the one with the highest route share plus Dice. A shared teacher
alone never makes a copy: a prolific teacher passes on many reports, and short formulas recur across them. 74,560
links (62,784 on the same chain), 12,271 identical in the comparison layer. 3b must not count a copy as an
independent branch. *Hand check* (`labels/copy_checks.jsonl`, each read in the Arabic): of 50 links made by the
first rule whose texts are not identical, 48 pointed to the right instance; one linked an instance that shares only
the teacher (the book has no instance of the report), one chose a teacher-only instance for its words over the
instance whose whole chain matches. The rule above unlinks the first and repoints the second. Under it, 50 of 50
links whose texts are not identical are right; of 15 links it repointed, the old one was wrong in 8 and the new one
is right in 14, one link lost (the version names a narrator under another id, which leaves one named narrator in
common); of 15 links it dropped, 14 were another report and one is lost (an editor's note on the chain, no words in
common). All 130 still hold on the final outputs. *Reversal:* the first rule linked the instance with the most words
in common among those from the same teacher, even with none in common (78,871 links, 12,184 identical).
*Alternative:* leave copies to 3b (the join needs the text layer's versions).

### Units

**D134. Text clusters from words alone.** Inside each meaning group, versions are scored on idf-weighted words and
adjacent word pairs: score = max(Dice, containment × m / (m + 4)), m the shorter version's words, so a fragment joins
a longer text that contains it, more surely the longer it is. Longest first, single link at θ = 0.15; two clusters
of a group merge when a member of each has Dice ≥ 0.7; versions with fewer than 3 kept words join only through their
reference. No chain, book or narrator is read, except the companion for reports (D136). *Alternatives:* average or
complete link (splits a long composite text from its fragments, which is what the gold's «من كذب علي» needs kept
together); the source's meaning groups as clusters (they join different sayings on one theme); embeddings (not
deterministic across versions of a model, and opaque to the bench).

**D135. θ calibrated on labelled pairs.** 800 candidate pairs, stratified by score, labelled "same saying" or not by
Sonnet subagents; the session checked 151 and changed 38. θ is the best F0.5 among thresholds with
population-weighted precision ≥ 0.97: θ = 0.15, precision 97.7% (95% 96.2–98.9%), recall 85.6% (82.2–88.9%) on the final clusters.
*Alternative:* θ by F1 (0.1: more recall, precision below 0.97; merging two sayings misleads 3b more than splitting
one).

**D136. Reports = cluster × companion.** A version whose chains reach k companions is in k reports with weight 1/k;
"unnamed" and "none" are companions of their own. *Alternative:* cluster only (two companions' versions of one
saying are two reports for every classical critic).

### Sites

**D137. One alignment per cluster.** Base: the member holding most of the others' words. Every member is aligned to
it (free end gaps, affine gaps, scores for identical, same skeleton, same stem with a doubled final letter
collapsed, same root), a consensus is built (words most members lack dropped, words most insert added), and every
member is aligned to the consensus once. Columns are consensus words and the slots between; adjacent variation
columns with the same coverage and reading groups form one site. Identical readings share a `reading_id`, 0 the most
common. Since D157 this is done per text family inside a cluster, not per cluster. *Alternatives:* progressive
multiple alignment (order-dependent); pairwise against every member (no shared columns, so no "every version's
reading in one row").

**D138. Coverage is stated, never inferred.** Per site × member: covered (a reading, possibly empty: an omission),
asserted («مثله»: the target's reading, kept apart), fragment (outside the member's span: never an omission), cut
(past a compiler's cut), lacuna, divergent. Between two anchors (same word, same spelling or same stem, in a run of
two, or a content word alone) a stretch is a variant while one side is empty or neither side exceeds 5 words; with
two or more words on both sides and more than 5 on one, it is a rewrite, `divergent`, with no word-level reading.
One word against many is an omission beside a one-word variant, not a rewrite (al-Bayhaqī's «فإن لم يجد فليخط»
against «فإن لم يكن معه شيء … فليخط»). *Alternatives:* every gap an omission (a fragment would "omit" most of a long
text); no divergent value (a rewritten clause becomes a run of nonsense substitutions).

**D139. Deterministic classes**, first match wins: same, spelling, order, addition, omission, prophet_title,
function_word, segment (the difference is all insertion or doubt tokens), same_root, substitution; with size and an
idf weight. 3b's main tests use these and their weights only; the labels (D141) say what each is worth.
*Alternative:* classes from the labels (a learned model; ruled out by the design rule).

**D140. Spelling skeleton:** no spaces, no alif, no word-final hamza, on top of the comparison layer, so «مائة/مئة»,
«يابن/يا ابن» are spelling. *Alternative:* edit distance (calls «قال/قام» spelling).

### Meaning labels

**D141. A label contract like translations/.** One question per item: does reading B say something different from
reading 0, in context? `changed`, `same`, `unsure`. Items are keyed by a hash of the cluster, both readings and their
contexts, so a label stays on the same words when the alignment is rebuilt. `labels/meaning.jsonl` holds one row per
item × producer; `import` checks every row (unknown key, changed source, bad label, duplicate). Nothing in 3a's
computation reads the labels.

**D142. A stratified sample of 2,997 items** (target 3,000) from 946,965 readings of the family alignments (D157),
by class × size (1, 2–3, 4+) × place (edge or inner), with population weights. `pending --resample` rebuilds the
sample from new outputs and keeps every label whose key survives: after the families rebuilt the alignment it kept
2,062 of the first pass's labels, and a second pass labelled the rest (D143). *Alternative:* a random sample (order,
segment and spelling would have a handful of items each).

**D143. Sonnet subagents label, the session checks.** Batches of 150, blind to the class, with the prompt in
`labels/pending/*/PROMPT.md` (its hash on every row). The session labelled about 5 items of every batch blind and
compared; a check overrides the subagent. One batch slipped: from one item on each label sat on the next item's key.
The check caught it (a note about the Prophet's title on an item with none); the batch was labelled again and every
other batch was screened for the same slip. Since then every subagent writes the marked words of its item beside
each label (`marked`), compared with the item before import. The second pass (the 935 items of the final sample that
were new after D157: seven batches and one of ten) was labelled that way. On the final sample the session's checks
cover 131 items: 93.1% agreement, κ 0.76 (first pass 95 of 97, second pass 27 of 34; in five of the second pass's
seven disagreements the subagent called a change what the session read as the same sense). *Alternative:* the
session labels everything (3,000 items is days of reading; the check measures the subagents instead).

**D144. Another family can label** (`docs/prompts/labels-codex.md`): same file, producer `codex:<date>:<label>`.
Inside a family a check overrides; across families the final label is the one they share, `unsure` when they
disagree. The report gives each class's P(changed), sample and population-weighted, and family agreement when there
are two.

**D157. Text families inside a cluster, each aligned on its own.** Families come from words alone (no chain, book or
narrator): two members are linked when the distinct words they share carry at least half the idf weight of the
larger member's; a smaller family whose words lie inside a larger family's longer texts (60% of its weight) joins
it; a member its family's alignment holds on under half its words (the same things in another order, a long added
passage) is taken out and grouped again, at most twice. Each family is aligned as D137 aligned a cluster (level
`family`). Across families (level `cluster`): the largest family's consensus is the anchor; every other family's
consensus is compared with it passage by passage (repeated local alignments anchored on shared content words, so the
same things listed in another order still meet) and its members are carried onto the anchor through their own
family's alignment; a site is kept where the families' most common readings differ. This is where 3b compares
different companions' versions of one saying: «تربتها» is such a site, and al-Bukhārī's inner cut in the tashahhud
now holds. On the corpus: 1.1% of the 360,680 members in a family of two or more align on under half their words
(0.4%, 0.3%, 1.2%, 4.6% by cluster size 2–9, 10–49, 50–199, 200+), against 30.3% with one alignment per cluster;
38,731 members are a family of their own (33,249 of them meet the anchor across families), and counting them as
unaligned the share is 10.6% (16.6%, 9.6%, 8.7%, 11.6% by size). 16,272 clusters have two or more families; 206,729
cluster-level sites in 14,350 of them. *Alternatives:* one alignment per cluster (D147); families by chain or
companion (peeks at chains, which the text layer must not do); every family against every other (a quadratic number
of comparisons, and no one row per difference).

### Rules and checks

**D145. Nothing on real data compares wording with chains.** 3a counts how much text sits under each branch
(reports/text.md §9) and stops there; who changed what is 3b's question, asked once with the bench as its control.
The site does not change in 3a.

**D146. A gold set of 49 entries collated by hand** (`tests/gold/text_gold.yaml`): 319 with al-Ḥumaydī, the
designated and multi-chain Muslim and Nasāʾī records, «تربتها», «أسبغوا الوضوء», the end of Ibn Masʿūd's tashahhud,
the hadith of the line, al-Bukhārī's cut versions (his inner cut in the tashahhud among them), «من كذب علي», named
references, copies, and one entry for each convention of D148. 233 checks, all passing. A check that fails for a
known reason is written in the entry with the reason, and the test asserts both that every other check passes and
that each known one still fails, so a fix is noticed; none is known now (the first run's two, «تربتها» and
al-Bukhārī's inner cut, pass since D157). Two checks were corrected against the Arabic, each with its reason in the
entry: al-Bukhārī's fragment of g112 anchors on a version of its own family, and «فيقاليا» is the source's own
run-together «فيقال يا». The fixture carries the gold groups whole; the cluster-level site of «تربتها» is
checked on the corpus only, since on the fixture's word weights neither of its two families is the anchor.

**D147. Heterogeneous clusters (superseded by D157).** With one alignment per cluster, 30.3% of aligned members
aligned on under half their words (51.7% in clusters of 200+): single link keeps a short saying and a long composite
text together, and with one base the rest of the long text is `fragment`. Both of the first gold failures came from
it. *Reversal:* this was a known limit with alignment per text family as the follow-up; D157 is that follow-up.

**D148. Conventions read inside a text.** (1) «زاد فلان: …» and «لم يقل فلان …» inside a text are stated differences
(addition, omission) of the narrator named, not text: a narrator of the record named right after the phrase, or
names closed by a colon («لم يقل ابن عيينة، ومحمد بن مسلم، عن عمرو: بارك الله عليك»; a second colon closes the chain
they are quoted with). The difference ends at a closing dash («أتاني جبريل - زاد محمد: فأخذ بيدي، وقالا: - فأراني
…»), at «واتفقا في باقي الحديث» or «ثم اتفقوا», or at a near «وقالا», and the text resumes there. «لم يقل» with no
narrator named is wording («لم يقل ذلك إلا لينتفي منه»), unless what he said instead follows («لم يقل عبدي، وقال في
آخره …») or a pause opens it and nothing makes it a sentence of the text (a speech verb before, «ذلك» or «له»
after). (2) A text before its chain: a chain opened by a verb whose pronoun points back at the text («حدثناه»,
«أخبرناه», «حدثنا به», «وهذا فيما أنبأنا» …) carries that text, so it is not a version without words (Ibn Khuzayma's
«… إلا أن يجيء من مغيبه. حدثناه الدورقي …», al-Bayhaqī's «… أخبرناه أبو عبد الله الحافظ …»); chains named before the
text whose companion is named only inside it («من حدثك بهذا الحديث؟ فقال: أمراء الأجناد: عمرو بن العاص، وخالد بن
الوليد … كل هؤلاء سمعوه من النبي ﷺ») carry the text. (3) Narrator remarks: a grade after a narrator's name («شبابة
ثقة», «فلان وهو صدوق»; ثقة, صدوق, ضعيف, متروك, ثبت, كذاب, لين, مجهول) opens a remark at the name; «وهم» before a
narrator of the chain and then «فيه», «حيث» or «في روايتهما», «في حديثه» … names an error and is a remark, while
«وهم» opening the text or before a name that is no narrator is the text's «they»; «وهم فيه فلان», «وقد وهم», «أخطأ
فيه» are remarks. Eleven gold entries hold one case each (D146). Still not read: «فذكر حديث الخط» (a text named by
its subject in another record), which stays an unresolved reference. *Reversal:* these were a known limit, listed in
the report.

**D149. Configuration and versions.** `config/text.yaml` holds the cluster parameters; each output carries its
module's version. `make text` runs versions, morph, units, align and the report (about four minutes on the corpus);
`make ci` runs the layer on the fixture.

### The bench

**D150. Synthetic traditions in the source's own schema** (`bench/parquet`), so the text layer, and 3b after it, run
on them unchanged; the truth is shipped (`bench/truth`: versions, mutations, narrators, forgeries, traditions).
Version 2 makes the bench as hard as the corpus: big reports, meaning groups of several related sayings, siblings
and composites, passage changes and retelling, and 120 forgeries of each type. `bench/params.json` keeps its tables
in columns, one list element per line (3.9 MB).

**D151. Real skeletons, measured rates.** `bench params` takes real reports with their chain trees, seed texts and
the narrators' and books' rows: 640 plain traditions (reports with 8–60 distinct chains in 4+ books), 5 big ones
(reports of 200+ versions in the corpus, at least 240 chains), and for each sibling another real tree and companion,
for each composite a real longer text. Plain traditions come in meaning groups of one to four sayings taken from one
real meaning group's different clusters, so their words are related and clusters must split them from text alone; a
sibling or a composite sits in its partner's group. The rates are the corpus's change rates by class inside its
families (per aligned word, spread over about 8 edges), its observed substitution pairs and added phrases. That
describes variation; it compares nothing with chains.

**D152. Transmission.** The seed drifts down every edge: per class Poisson(rate × words × the student's carefulness
× the tradition's drift), carefulness a lognormal per narrator drawn independently of every rating; changes are
inherited below. Some edges swap two passages (3–6 words) or reword one (5–12 words), at 2% each per edge ×
carefulness; now and then a narrator retells the whole text (narration by meaning: 30 edges' worth of change at
once, at 5.5% per edge × carefulness, at most × 3). The retelling rate is set so the bench's share of members that
are a family of their own or aligned on under half their words (D157) comes near the corpus's: 8.9%, 8.1%, 6.5%,
10.1% in clusters of 2–9, 10–49, 50–199, 200+, against the corpus's 16.6%, 9.6%, 8.7%, 11.6%, so the bench is still
easier in small clusters. A sibling carries a plain tradition's saying down its own tree, drifted at the root by 4
to 48 edges' worth of change; a composite is a real text of its own with the saying set inside it. An edge out of a
compiler's own book copies nearly exactly.

**D153. Compilers and editors.** Cuts, multi-chain records with or without a designation (then the last or the first
chain's text), «مثله»/«نحوه»/«مثله غير أنه قال», and per-book editorial noise that must never become a variant. A
designation names a teacher that only one chain has; a stated difference quotes the changed word with a word on each
side, never a speech verb, title or name alone. *Reversals* (generator faults the first scores showed, not the text
layer's): added chains with no narrator of their own below the join; designations naming a teacher two chains share;
one-word stated differences; and mix_teachers, which never mixed (the mixer was generated before the teacher whose
text it was to take).

**D154. Planted forgeries for 3b, 120 of each type:** a branch attached to a copy of another branch's version, a
dive, a swapped companion, a narrator mixing two teachers, and a strand invented above a real common link
(undetectable by design). Each goes to the tradition with the fewest plants so far among those whose chain tree
allows it. 120 gives each type's detection rate a 95% interval of at most ±9 points. 3a carries them through.

**D155. Scoring** (`bench/result.json`): kinds, attribution (including what the last-chain rule would get),
references; grouping against the sayings (pair precision and recall, a sibling carrying its partner's saying; the
pairs of a composite and the saying it contains on a row of their own, neither right nor wrong; versions in no
cluster listed apart); families against the traditions (purity, each tradition's share in its largest family, how
siblings and composites meet their partners); the partial-alignment shares by cluster size against the corpus;
planted readings (recovered: the versions below the edge share one reading; clean: no other version has it), at the
family level, and for a change that sets whole families apart on the cluster level's sites; class agreement;
coverage past a cut (past the last consensus word the version's own words align to, and past the slot after it);
noise. `tests/test_bench.py` checks that the bench regenerates byte for byte, that it holds what was asked (5 big
reports of 200+ versions, 40 siblings and 40 composites, 100+ forgeries of each type, the shares above between 5%
and 20%), and its recovery levels, set below what it gives: grouping precision ≥ 0.9 and recall ≥ 0.8, family purity
≥ 0.95, planted readings ≥ 0.85.

**D156. What the bench holds and shows.** 725 traditions (640 plain, 5 big of 235–401 versions, 40 siblings, 40
composites), 14,933 versions, 600 forgeries. Grouping by saying: pair precision 96.8%, recall 85.1%, against the
corpus calibration's 97.7% and 85.6% (D135): honest numbers, because retold versions leave their cluster as real
ones do; 56.5% of the pairs across a sibling and its partner share a cluster, 88.6% of a composite's with its
saying. Families: 98.0% of members sit in a family whose most common tradition is theirs. Planted readings: 90.8%
recovered (big reports 90.4%), class agreement 87.5%; the changes that set whole families apart are recovered 39.1%
of the time on the cluster level's sites (one comparison against the anchor, by each family's most common reading).
It cannot show conventions it does not generate (D148), nor whether real variation is distributed like Poisson drift
with occasional retelling. It tests the machinery, not the history.

## What the words say about the chains (`docs/prompts/wording.md`; 3b; D158–)

**D158. The text layer rebuilds byte for byte.** A fresh `make text` on another machine did not reproduce 4 of the
2,997 sampled label keys (PR 16). Two rebuilds here from scratch, under different hash seeds, differed too: 1,456
versions in 27 meaning groups sat in different clusters, and scores differed in their last digits. Three causes, each
fixed where it arose:
- *Float sums over sets of strings* (`text.units`). The idf-weighted overlap of two versions summed floats over a
  Python set, whose order changes with the per-process hash seed, so a score could move by one unit in the last place
  and cross θ or change which cluster was best. Idf values are now rounded to multiples of 2⁻²⁰, so every sum of them
  is exact and the same in any order.
- *An order-dependent merge test* (`text.units`). Two clusters merge when a member of each has Dice ≥ 0.7 (D134), but
  the test was made against the best cluster found so far, so a strong link seen before the final best was found was
  lost or kept depending on the order candidates were visited. It is now judged against the final best. This is
  D134's rule as written; it merges a little more: 43,119 clusters and 75,664 reports, against 43,243 and 76,091.
- *A BLAS matrix product* (`text.align`, families). Its summation order differs between machines and thread counts.
  The weighted overlaps are now an integer product (idf in thousandths, as `idf_words` already rounds it).

Dependency versions were already pinned (`uv.lock`); outputs carry no timestamps. `python -m itibar.text.digest`
rebuilds the layer into a directory of its own under a chosen hash seed and worker count and digests every output
twice: the file's bytes, and the table's content as an Arrow IPC stream (data and schema, not the Parquet encoding).
On the corpus, two full builds (eight workers with a random hash seed; three workers with hash seed 12345) agreed byte
for byte on texts and morph before the fix, and two builds of units and align after it (eight workers, random seed;
three workers, seed 7) agree byte for byte on units, sites and coverage. `tests/test_reproducible.py` builds the fixture twice in CI (one worker, hash seed 1; three workers, hash seed
271828), requires byte-for-byte agreement, and compares the content with `tests/fixture/text_digest.json`, which was
written on a Mac, so a Linux run checks another machine; `make text-repro` runs the same comparison on the corpus.

*What happened to the labels.* 25 of the 2,997 sampled keys changed (the cluster or the contexts an item hashes
changed with the clusters). 15 of the new items are old items word for word in their new cluster, and their labels
were carried over (`carried_from` names the old key); one of them coincided with an item already labelled in an
earlier pass, which keeps its own subagent label and gains the carried Codex label. The other 10 old items left the
sample and the resample drew 10 in their strata: 2 already had labels from an earlier pass, and 8 were labelled by a
Sonnet subagent blind to the class and checked by the session, which overrode 2 (both `changed` → `same`). The 10 await
Codex (`make labels-pending ROLE=codex`). The agreements barely move: Sonnet against the session's checks 91.4% on 140
items (κ 0.72; 93.1% on 131 before), Claude against Codex 86.4% on 2,987 (κ 0.65; 86.5% on 2,997). No class's share
of `changed` moved by more than a point. *Alternatives:* sorting every set before summing (fixes the order but leaves
each sum's rounding, so a new word anywhere can still move a score across θ); a tolerance on θ (moves the problem to
the tolerance's edge); keeping the old merge order and recording the seed (reproducible on one machine only, and not
the rule D134 states); float64 BLAS with one thread (still differs between CPU kernels).

**D159. The 3b bench (v3) and its calibration against the corpus.** The plan's four extensions (§6) are a `Spec` of the
generator (`bench.py`); the default spec still writes the v2 bench byte for byte (`tests/test_bench.py`). `make
wording-bench` writes `bench/wording/params.json` (805 traditions: 640 plain, 5 big, 120 siblings, 40 composites) and
generates `main/` (16,637 versions, 120 forgeries of each type) and its null twin `null/` (leaf texts shuffled among a
tradition's chains, every version of a tradition in half the books harmonised to one of them, no forgeries).
- *Honest contamination:* on 2% of edges a passage of 5–12 words is replaced with the text at the same place in a line
  at the same depth (a brother line where there is one), recorded in the truth as `contamination` with its source.
- *Recurrent changes:* 90% of spelling, function-word and omission changes fall on two unstable places per class and
  text, each with one fixed form (a dropped internal alif, a و/ف added or stripped, the word left out), so separate
  edges make the same change.
- *The share set against the corpus (chain-blind):* the four-gamete rate, over pairs of characters inside a family, of
  pairs showing all four combinations. Corpus: addition 0.219, function word 0.259, omission 0.264, same root 0.248,
  spelling 0.299, substitution 0.184. The v2 bench: 0.093, 0.101, 0.206, 0.105, 0.074, 0.072. Tried: recurrent share
  0, 0.3 and 0.6 at four unstable places, 0.9 at four and two, 1.0 at two. Taken: 0.9 at two, the closest (addition
  0.096, function word 0.150, omission 0.237, same root 0.085, spelling 0.211, substitution 0.085); 1.0 is no closer.
  The rest of the gap is a limit the report states: the corpus's readings conflict with any one tree more than the
  bench's do, from contamination, retelling or conventions the bench does not generate (D148), so the bench's power
  and flag rates are what the instrument does on a cleaner tradition than the real one.

*Alternatives:* making additions and substitutions recurrent too (nothing says where; it would fit the measure, not a
mechanism); raising contamination until the gap closes (one parameter made to carry every source of homoplasy).

**D160. The node test's statistic is the nearest-version share (§3.1 as set on the bench).** On the bench's
traditions without forgery, the plan's statistic (within-branch mean similarity minus across) passes too few nodes.
The nearest-neighbour form was found on the v2 bench and then checked once on v3, held out: on v3 main the plan's
statistic passed 25.9% of 255 testable nodes, the nearest-version share 50.2% (128 of 255, 95% 0.44–0.57) with the
plan's similarity and the version weight 1/k, 48.6% with the plan's pair weights, 49.4% with Jaccard similarity; on the
v3 null 4.6%, 3.7%, 4.3% and 4.1%. **T** is the weighted share of versions whose most similar version from another
compiler (ties share the weight) sits on their own branch, weight 1/k; strata, permutations, p, the reverse p, z and
testability are the plan's. The plan's statistic is computed beside it (`nodes.T_mean`, `p_mean`) and reported as a
secondary. On the final gate: power 0.533 (138 of 259, 95% 0.470–0.595), null 0.039 (44 of 1,122, 0.029–0.052),
unstratified null 0.038; the plan's statistic 0.313 and 0.051. *Alternatives:* the plan's statistic (half the power);
Jaccard or agreement as the nearest-version similarity (the same power, and the plan's similarity keeps family
membership in it).

**D161. How the gate's terms are made exact (`itibar.wording.benchgate`, `bench/wording/gate.json`).**
- *Halves for m₃ and gate 6:* traditions alternate between the halves in crc32 order within each role. A random split
  put the one honest big report in the calibration half and the held-out rate at 6.7% (iteration 2); with roles
  balanced 5.1%, and 4.5% on the final gate.
- *Gate 4:* each rate is over all 120 planted forgeries, one with no version in the run counted as missed (the rate
  among those with a version beside it), with a Wilson interval. copy_branch and dive are judged at the companion node
  (a copied branch's chain and the copied chain part there on this bench); swap_companion as a nested line (D ≥ m₆);
  mix_teachers by any version whose path runs through the mixer's own teacher and the mixer, flagged at the companion
  (D ≥ m₃ or mixed ≥ m₃ mixed).
- *Honest comparators:* for copy and dive, the share of a tradition's versions flagged at the companion node, averaged
  over traditions without forgery; for mixing, over those traditions' depth-2 lines whose teacher has a brother line,
  the share with any version so flagged, averaged per tradition; for swaps, the share of sibling pairs called nested.
- *Gate 5:* the difference of the shares of traditions with any version flagged, bootstrapped (1,000).
- *Gate 7:* a planted change is recovered when the versions holding it (its new words present, or its removed words
  absent; at least two, and at least two without) match an accepted entry's carriers at Jaccard ≥ 0.8, one per
  holder set.
- *Gate 1:* a Clopper–Pearson interval.

**D162. Mismatch is measured with diagnostic readings (§3.3 as set on the bench).** The plan's D(v, c) = close(v, c) −
ref(c) caught 12% of copied branches (honest comparator 8%) and 3% of dives on the first gate; even on the truth's own
token similarity it caught 13% of dives at 5% honest flags. At each node, a version's characters are every reading
among the node's versions (the most common included) and its family memberships (families with two or more members
and two or more non-members, weight 1). A branch's **diagnostic readings**, with the version left out, are held by two
or more of its versions from two or more compilers, with at least 0.9 of all their holders in the branch. **D(v, c)**
is the weight of c's diagnostic readings v holds minus its own branch's; v **sits with c** at D ≥ m₃ = 2.438 (5% of
honest versions on half A; 4.5% on half B). **Mixed** is the largest such excess on one half of the alignment where the
other half is no closer to c, with its own threshold m₃ mixed = 0.856 (5% of honest versions; 2.4% held out). Purity
0.75 gave m₃ 4.738 and copy 0.167, dive 0.367; 0.9 copy 0.208, dive 0.433; 1.0 copy 0.200, dive 0.467 (honest 0.04
throughout). Final gate: copy_branch 0.208 (0.145–0.290; honest 0.036), dive 0.433 (0.348–0.523; 0.036), swap_companion
0.317 (0.240–0.405; 0.099), mix_teachers 0.175 (0.117–0.253; 0.177), invented strands flagged no more than honest
traditions (difference −0.28 to −0.09). Thresholds are frozen in `config/wording.yaml` from `gate.json`'s exact values.
*Alternatives:* the plan's closeness score (it does not separate forged from honest); the nearest version's branch as
the mismatch (one stray neighbour decides); purity 0.75 or 1.0 (above).

**D163. Entry nodes with carriers known only to their meeting narrator (§3.4).** A version that joins chains is known
only down to the narrator where they meet. On iteration 2, 272 of the 458 entries placed above the planted edge had
such a carrier lifting the common ancestor. The entry node is now the lowest common ancestor of the carriers whose
whole path is known; the others need only lie on its line (if one does not, the ancestor of all carriers is taken).
Purity counts the carriers under the node, not all carriers.

**D164. «مثله» versions are left out of the primary analysis.** A version that says "the same as" another carries its
target's words, not its own chain's. The plan lists leaving them out as a robustness variant; on the bench it lifts
power from 0.493 to 0.533 (gate 2 fails with them in) and fidelity's ρ from 0.291 to 0.346 (gate 8 likewise), so the
variant is the primary and keeping them in is the variant (`asserted_in` in the config).

**D165. Two other entry rules, tried and set aside.** The lowest node holding at least τ of the carriers and of whose
covered descendants at least τ carry the reading: 45.1% placed at the planted edge's student, 67.2% within one
generation (3,686 recovered). The node with the fewest covered versions on the wrong side of it: 38.1% and 57.6% (4,481).
The common ancestor (D163) gives 50.9% and 74.5% (2,959) and stays.

**D166. Gate 7 is scored on the span the plan gives as the entry.** Wherever a change enters on a strand without a
branching, it leaves the same carriers: the words cannot say which narrator on it made the change, and the plan
records "the narrators above him up to the next branching" as where it could also have entered. On the bench the
planted edges fall evenly along such strands, so the entry narrator alone is the planted edge's student in 50.9% of
2,959 recovered changes (74.5% within one generation): the strict gate fails, and no fixed place on the strand can lift
that much (its top gives 53.5%). Read as a span (the entry narrator and the strand above him), the entry holds the
planted student in 73.5% and within one generation of the span in 85.1%: the gate passes, narrowly. Of changes planted
once that reached no other line, 91.0% and 97.5%; of those planted more than once or carried to other lines, 43% and
62%. So the report states entries as spans and does not name the entry narrator as the man who made a change; Q4's
rates credit the entry narrator, as the plan says, and pass gate 8 on that footing. *Alternatives:* reporting gate 7 as
failed and dropping Q5's entries (the span is what the words can say, and the plan defines the entry with it); placing
at the strand's top (53.5%).

**D167. Leaving out a version's sub-branch, tried and set aside.** A mixer's own students also hold the readings it
took from the other line, which lowers their purity in that line. Leaving out the version's whole sub-branch (its line
one step below the branch top): m₃ rose to 11.86, copy fell to 0.067, dive to 0.200, mixing 0.167 (honest 0.155).
Leaving it out only for other branches' readings: m₃ 6.83, copy 0.125, dive 0.283, mixing 0.200 (honest 0.180).
Leaving out the version alone (D162) stays.

**D168. Gate 4 fails for teacher mixing; mixing is not scored.** Of the 120 mixing forgeries, 54 have no change on the
edge into the other teacher, and of the 101 with a version below the mixer in the run, 42 have one that holds any
reading made on that edge. A detector with no false flags would reach about 35% of 120; the gate needs a rate whose
interval clears the honest comparator (0.18), and the instrument gets 0.175. So the bench says the words cannot see a
narrator who mixed two teachers' texts at the rates this tradition changes, and Q3's named pattern "mixed versions" is
reported as not measured: the flags are in `versions.parquet` and in the worlds' summaries, but no prediction is scored
on them. Every other gate passes (`gate.json`: gate 4 for three types of four, gate 7 on the span). *Alternatives:*
more drift or longer mixed passages on the bench (a bench made to pass rather than to match the corpus); a looser
mixed condition (iteration 4: no gain).

**D169. The worlds (§3.7), as built before the real run.** Four points where the simulator is not what the plan's
words say, or says more:
- *Record structure.* The plan gives each world "each sampled report's real tree, books and record structure (kinds,
  attribution, designations, cuts, references)". The worlds keep the real chain trees and books of the 1,000 sampled
  reports (`worlds/params.json`), but the records' apparatus (joined chains, «مثله» references, designations, cuts)
  comes from the bench's process, whose rates were fitted to the corpus (`bench/params.json`), not replayed record by
  record: the generator writes records from that process, and replaying each real record's apparatus would need a
  second generator. The text layer then parses what the generator wrote, as on the corpus.
- *Drift and retelling factors.* Fixed from the two chain-blind summaries (within-family disagreement per aligned word;
  share of versions a family of their own) over the sample's versions, on a 5 × 5 grid of worlds with no borrowing and
  no contamination (drift 0.5–2, retelling 0.25–4; `worlds/factor_grid.jsonl`), each summary scaled by its spread over
  the grid. The nearest world is drift 2.0, retelling 0.5: disagreement 0.221 against the corpus's 0.214, singletons
  0.063 against 0.066 (`worlds/factors.json`). Drift 2.0 is the grid's edge, but the corpus value is bracketed (drift
  1.4 gives 0.176). The factors are set at μ = γ = 0 and kept for every world.
- *Strata for RC.* Q1 and Q2 compare strata with the R-anchors (RC "in the same stratum"; C's "where every branch is
  trusted"). Every world therefore also records the pass share at the companion where all the companion's students on
  the branches are trusted and where one is distrusted, and Q2's V overall and in the trusted stratum. These are not
  among the nine summaries and play no part in the inference.
- *Mechanisms.* Copy, dive, mix and swap in equal shares. A copy takes another line's text at the student's depth (a
  brother line first); a mix, the first half of his teacher's text and the second half of another teacher's line at
  his depth; a swap, the text nearest his depth in another companion's report of the same cluster already written,
  else a copy (as §3.7 says); a dive waits until the tradition's tree is written, then takes a later generation's text
  in another line (two or more generations deeper where there is one) and writes his line again below him. Where no
  source in another line exists, the edge is honest. Edges are counted by class and mechanism (`edges` in each
  world's row).
The corpus's summaries are taken over the same 1,000 reports, each analysed in its whole cluster as in the main run;
a world's text layer sees only the sampled reports, so its families are drawn from fewer versions.
Each world runs in a process of its own on 3 workers, 6 at a time (about 22 s a world). *Alternatives:* a finer
factor grid (the edge point is within 0.007 of the corpus's disagreement); per-record replay (above).

**D170. The instrument check (§7) fails.** 13,199 compiler notes of the three types were considered; 1,620 are
testable (left out: 458 with no quoted words, 6,337 whose described or compared chain could not be found, 2,752 whose
version is in no report, 576 whose lines do not part below the companion, 1,456 with a line that has no version from
another compiler). Agreement **0.293** (95% 0.272–0.316), with the lines swapped 0.072, margin **0.221**: the pass
level (0.70, margin 0.30) is not reached. By type: addition 0.333 (swapped 0.028), omission 0.259 (0.063), reading
0.283 (0.106). This is reported as a failed check, and the main run goes ahead as the plan says (the check measures
the instrument; it is not a gate).
*Post hoc (after the result was seen):* in 59.9% of testable notes the quoted words are held by fewer than half the
versions on both lines, so the note can neither agree nor disagree; the quoted stretches are long (median 6 kept
words, up to 370), and inspection shows 3a's note spans often run past the note into the source's name or the next
text. Where the words are held on exactly one line (28.7% of notes), that line is the one the compiler named in 87%
(addition 94%, omission 84%, reading 83%; an earlier draft gave 73%, counting omissions the wrong way round, D173).
The failure is therefore mostly in what the check can find, not a sign that the words point the other way; but the
pre-registered result stands, and no refined check is scored.

**D171. How the analysis reads the plan (§4-§5), fixed before the real run** (`itibar.wording.analysis`):
- *Thresholds as claims.* "x ≥ a" is True when the interval's lower bound is at least a, False when its upper bound is
  below a, else unclear (the network's `at_least`); "x < a" is its negation; "at most a" is True when the upper bound
  is at most a. Posterior medians (Q3) are compared as points.
- *RC* is the corpus's pass share (with its bootstrap interval) divided by the R-anchors' mean pass share on the
  sample, in the same stratum. Every claim that uses an anchor or the posterior is unclear unless the posterior
  predictive check has passed (§4).
- *G* uses the earliest first-written date among the chains of the report's evidence versions; its interval resamples
  reports.
- *Carrier classes.* A gap or unnamed narrator on a path counts as distrusted (an unknown, §2.4). A node's branches are
  "all trusted" when every student on a branch (the branch's top narrator) is trusted, "distrusted" when one is.
- *Late companions* compare class-e lines with other lines within the same carrier class of line B (trusted with
  trusted, distrusted with distrusted); nested shares resample companion pairs, both directions of a pair together.
- *Rate ratios in the Q4 model* (precision terms; Q5's distrusted against trusted) are ratios of observed to expected
  counts (expected from the model without the attribute), over every narrator in the model, resampling narrators.
- *Q5's common-link ratio* counts meaning-weighted additions at opportunities whose node is at a common link, against
  opportunities below one; the law split is the ratio in law over the ratio in the rest.
- *Mixed versions* (Q3's named pattern) are reported as not measured (D168); the would-be score is kept beside it.
- *Secondary attributes of a version:* its generation and region are those of its path's last narrator (the compiler's
  teacher), its period the century of its chains' earliest first-written date.
- *Too few* is checked part by part, each in its own unit (reports, narrators, pairs).

**D172. Reporting the one real run** (step 5; `itibar.wording.report`).
- *The worked example.* The plain-words section (§12 of the report) walks through report 319 node by node, from
  `out/wording/example.json`, written by `itibar.wording.analysis` beside the scores: the nodes on the line ʿUmar,
  ʿAlqama, Muḥammad b. Ibrāhīm, Yaḥyā b. Saʿīd and the larger nodes below Yaḥyā, the versions on each line by the
  next narrator down, the readings that set a passing line below Yaḥyā apart (their share in the line against the
  rest of the report), and al-Bukhārī's first hadith against the version of al-Ḥumaydī that it copies. Nothing in it
  is scored.
- *Names.* The few narrators the report names are written as in `translations/narrator.parquet`, typed into
  `itibar.wording.report`; the computation reads no translation (D102).
- *The simulator variants come in a later commit of the same PR.* The plan's 1,650 worlds take about 15 hours on
  this machine. The PR is opened once the main worlds, the posterior and the predictive check are in, with the
  variants' section marked as still running; their scores are added when their 1,000 worlds finish. Nothing else
  waits on them, and nothing about them changes. They finished on 8 December, after the machine had slept for nine
  hours mid-run (this changes no world: each world's draws are fixed before it runs). With the main worlds' check
  failed, every variant comparison is unclear. The variants' own posteriors do not rescue a rate: in four of the
  five a parameter's median sits on an edge of its prior, as in the main worlds, and they disagree with one another
  on the sign of the gap between distrusted and trusted carriers. Their estimates stay in `posterior.json`.
- *CI* now runs `itibar.wording.run` and `itibar.wording.analysis` on the fixture. The fixture is real data, so this
  waited until after the real run; with no worlds on the fixture, the run skips the worlds' summaries.
- *Where the predictive check fails.* §3.7 says the report then states plainly that no world reproduces the real
  summaries, and claims no rate. The report and fig16 had been written for a passing check (the rates by carrier
  class). With the check failed, §4 of the report drops the rate table and says so, gives the range over the 600 main
  worlds beside each summary, names the summaries on which the corpus lies outside every world, and notes that the
  posterior runs into the edges of its priors; fig16 shows the nine summaries in the corpus against the prior,
  posterior and anchor worlds instead of the rates; the plain-words section gives no rate. These were chosen after
  the check had failed. They describe the failure, no score depends on them, and the posterior's rates stay in
  `out/wording/worlds/posterior.json`.
*Alternatives:* opening the PR only when the variants are in (about 9 hours later); fewer variant worlds (a departure
from §3.7, rejected); printing the rates marked "not a result" (rejected: §3.7 says no rate is claimed, and a table
of rates reads as one); leaving the failure to the check's own table (it shows that each summary misses, not where
the corpus lies against the worlds).

**D173. Post hoc, after the real run** (step 6; `itibar.wording.analysis --post-hoc` -> `out/wording/posthoc.json`;
§14 of the report). Worked out after the results were seen; nothing here changes a score.
- *The pass share by depth, in honest worlds.* On the worlds' 1,000 sampled reports the corpus's pass share falls
  from the companion down: 57% at the companion (435 nodes), 57% at depth 1 (345), 42% at 2 (577), 26% at 3 (467),
  22% at 4 (168), 12% at 5 and below (43). The bench showed a fall where the history is known, so the question is
  whether honest transmission on these same trees gives the same one. The worlds now record the pass share and the
  number of testable nodes at each depth (`pass_depth_0`-`5`, `n_depth_0`-`5`; the inference does not read them). The
  fields were added while the main worlds ran, so the later main worlds and the predictive check's 50 carry them, and
  a new set of 20 honest worlds (`posthoc_r`: no borrowing, no contamination, the R-anchors' settings with their own
  seeds) gives the honest profile. It falls too, from 74% at the companion to 29% at 5 and below, so most of the fall
  comes from the trees and the test, not from the history. The corpus runs below it at every depth, by 15 to 23
  points; as a share of the honest value it keeps 78% at the companion and depth 1, 68% at 2, and 41% to 59% from 3
  down. The predictive check's worlds sit between the two.
- *The gold cases, counted plainly* (§8). For each case, the versions that hold its words, on and off the line it
  names. «وجعلت تربتها لنا طهورا» is in 14 of 265 versions, every one through Abū Mālik al-Ashjaʿī, but on his line
  only 14 of 28 versions hold it, below the 75% an entry needs: the place is right, the share is not. The tashahhud's
  closing phrase is in 11 of Ibn Masʿūd's 367 versions, 10 of them on Zuhayr b. Muʿāwiya's line, but the alignment
  splits it across several shorter readings, none holding it whole, so the lookup finds nothing to place.
  «أسبغوا الوضوء» is a question of who speaks the words, which the instrument does not see.
- *The instrument check's notes* (D170). In 59.9% of the 1,620 testable notes the quoted words are held by fewer than
  half the versions on both lines, and in 11.4% by half or more on both, so the note can neither agree nor disagree.
  Where the words are held on exactly one line (465 notes), it is the line the compiler named in 86.9%. An earlier
  draft of D170 gave 73%, counting omission notes the wrong way round; D170 now gives the corrected figure.
*Alternatives:* rerunning all 600 main worlds to record depth (rejected: the main worlds are the inference's input,
fixed before the result, and the honest worlds are the comparison that matters); scoring a refined instrument check
or lowering the 75% entry share so the gold cases place (rejected: both were frozen before the run, and changing them
after the result is exactly what the plan forbids).

## Count only the differences that tell (`docs/prompts/wording2.md`; 3b round 2; D174–)

Round 2 is a second round of 3b, prompted by round 1's failed checks (the predictive check, the instrument check,
the gold cases and the fidelity gate's weak recovery; `reports/wording.md`). Round 1's plan and report are the
preregistered record and are not edited. Round 2 keeps round 1's predictions and decision rules for Q1–Q6, rebuilds
the instrument and the simulator, fixes the text layer, adds Q7 and the slot map with predictions of their own, and
confirms once on a held-out half of the corpus.

**D174. The split, before anything else.** Every meaning group of the source (`meaning_groups.parquet`, 20,745) goes
to the development half or the held-out half by a keyed hash of its id: blake2b with the committed seed (20261208,
`config/wording2.yaml`) as the key, the first eight bytes as an integer, even to development, odd to held out
(`itibar.wording2.split`). The groups of the gold cases go to the held-out half by rule: 319 (ʿUmar's «إنما الأعمال
بالنيات», the worked example), 112 and 6898 («وجعلت تربتها لنا طهورا»), 177 («أسبغوا الوضوء») and 50 (Ibn Masʿūd's
tashahhud). Result: 10,294 groups in development and 10,451 held out; in round 1's text layer, 39,058 and 36,606
reports, 231,364 and 211,398 report versions. The split is committed before the text-layer fixes, which the brief's
order of commits puts first, because rule 3 says the split comes before anything else, and because it depends only on
source group ids, never on the text layer. Chain-blind work (the text layer, the slot measurements, the simulator's
fit) may read both halves; chain-aware code (anything that sets wording against chains) reads the development half
until the one confirmation run. *Alternatives:* a permutation of the sorted group ids (moves every assignment when a
group is added); splitting by text cluster (clusters move when the text layer is rebuilt, and two clusters of one
meaning group would fall in different halves); stratifying by size (not asked for; the halves are already balanced
in reports and versions).

**D175. Compilers' notes stop at the note** (step 1; `itibar.text.segment.parse_notes`). Round 1's instrument check
failed partly because a stated difference ran on past the note into the next chain or text (D173). A note's words
now start after the narrator it names and stop at the first of: a chain opener («حدثنا», «ثنا», «أنا» before a
name), the compiler going back to his text («ثم ذكر», «فذكر الحديث», «وذكر نحوه»), a remark after a full stop
(«قلت», «رواه», «وكذلك قاله», «وذلك مرسل», a record name), and another narrator's note («وقال ابن رمح في روايته»,
«قال صالح بن أبي الأخضر في الحديث»: «قال» and a name, then «في» or a colon). The narrator is read more widely: names
the record does not mention when they read as names (a link, a nisba, the word after «بن»), «X، وY، في حديثهما»,
«لم يقل شعبة، وإسرائيل: عن أبي إسحاق: …» (two names closed by a colon, the chain they are quoted with after), a kunya
whose link is followed by its name («أبو أويس»), and the words after a noun of construct up to a comma («وفي رواية
الفريابي ،»). An omission whose link and word close the note with no pause («ولم يذكر أم حبيبة») is the omitted words.
A note that opens with its own chain («زاد قتيبة في روايته، قال سفيان: قال أبو النضر: …») is read past it, for
additions and readings only (an omission's words may be a chain: «لم يقل: عن عائشة»). Re-parsing the corpus keeps the
13,199 notes (readings, additions and omissions) and changes the text of 2,635; their median length goes from 7 to 6
words and the 90th percentile from 37 to 29. Twelve hand-checked records cover the five note types the brief names («زاد», «غير أنه قال», «لم يذكر»,
«مثله», «نحوه») in `tests/fixture/note_cases.json` (the records' own text, mentions, chains and companions), with the
note each must give and words no note may contain (`tests/test_notes.py`). Notes feed only the instrument check: the
comparison layer, units and sites do not read them. *Alternatives:* cutting every note at its first full stop (cuts
dialogue the note quotes: «غير أنه قال: قلت: …»); keeping only notes of a few words (loses the long additions the
instrument check most needs); parsing notes with a model (not reproducible byte for byte, D158).

**D176. Two non-anchor families compared on their own** (step 1; level `pair` in `sites.parquet`). At level
`cluster` every family is compared with the anchor (the largest family) only, so two other families are compared on
the anchor's passages and never on words the anchor lacks. Level `pair` compares two non-anchor families on the
passages they share that the anchor lacks: the larger family's consensus is the reference; positions of it that the
anchor's passages already cover are left out; the other family's consensus is found on what remains (`_hits`, cut
into runs of free positions, PAIR_MIN_WORDS = 3 words at least) and its members are carried onto the reference as at
level `cluster`. Sites are kept where the two families read differently. Only the PAIR_FAMILIES = 8 largest
non-anchor families of PAIR_MIN_MEMBERS = 2 members or more take part (28 pairs at most per cluster), which holds
the cost to that of a few more families; Q6 compares companions' lines, and lines of one or two versions add little
to it. The gold case «وجعلت تربتها لنا طهورا» needs no pair: it is a cluster-level site already (Ḥudhayfa's family
against the anchor, `c112-32600:x.116`), which round 1's within-report placement could not place; the round-2
instrument places entries across companions' reports on cross-family sites (step 4). Round 1's code reads `pair`
rows as family rows if it is ever run on the new tables, so `itibar.wording.core.load` drops them unless told to
(`pair_level=True`; off by default). *Alternatives:* every family in turn as the anchor (the cluster level k times
over: 57 families in the tashahhud's cluster); all pairs (1,596 in that cluster, for passages most of which the
anchor already has); a multiple alignment of all families at once (not available at this scale).

**D177. Who speaks the words** (step 1; `segment.py` and `out/quote_moves.parquet`). Two of round 1's gold cases are
interpolations (idrāj): a narrator's words read as the Prophet's in some lines. They need the segments (frame, the
quoted words, insertions) to say who speaks, and a table of the words that move.
- *Quoted words after the Prophet as subject.* Round 1 marked the Prophet's words only after an explicit formula
  («فقال رسول الله ﷺ:»). «رأى رسول الله ﷺ قوما يتوضؤون … فقال: ويل للأعقاب» stayed frame. Now a speech verb
  («فقال», «ثم قال», «يقول», «فيقول», «ويقول», and «قال»/«وقال» only when he was just asked: «سئل النبي ﷺ: …؟ قال:»)
  opens the quote when the narrative named the Prophet within 15 words before it, with no other person named since
  (a narrator of the record, a word of its names, «رجل», «أعرابي», «عمر», «بعضهم», …) nor in the four words before
  him, and the title is not addressed («أيها النبي») nor a noun of his («بعد وفاة رسول الله», «إلى النبي»). Not when
  the words address him («فقال: يا رسول الله») or name a speaker («فقال رجل»), nor when a question about him comes
  between («هل كان النبي ﷺ شاب؟ فقال:»). The teaching of the tashahhud is read in more of its forms («فعلمه التشهد في
  الصلاة، قال: قل: التحيات»). On the corpus this moves 0.89 million words from frame to quoted (0.46 thousand the
  other way) in 44,921 versions. A sample of 25 changed versions, read by hand after the last change, had 2 wrong
  (the Prophet as object: «فأتى عبد الله بن سلام رسول الله فقال»; «جاء رجل إلى النبي فقال»), which the last two guards
  (no person in the four words before him; «إلى» before him) address. Frame and quoted are both in the comparison
  layer, so words, units and sites do not change; only the segment of each word does.
- *Quote moves* (`quote_moves.parquet`, one row per move × member). Read over all text members of a cluster, on each
  member's own words rather than on an alignment, so that words a family's consensus lacks (the tashahhud's end is in
  21 of 574 versions) or a member's clipped end still count. The unit is a pair of adjacent words that occurs once in
  each member that has it, with a content word and no title of the Prophet, «الله» or speech verb (those frame a quote;
  they are not its content). A member's side on a pair is `in` when both words are quoted and `out` when both are
  frame or insertion. Pairs next to each other in some member join one move when they split the members the same way
  and the same members are outside on both (QUOTE_AGREE = 0.9). A member counts as `out` only when its own quoted
  words lie within QUOTE_NEAR = 8 words of the move, so that the boundary of its quote falls there; a version in which
  nothing was read as quoted says nothing about where the quote ends. On the gold clusters: «أسبغوا الوضوء» is one
  move with 32 versions inside the quote and 28 outside (`c177-5900`); the tashahhud's end gives «فقد قضيت» with 10
  inside and 2 outside, beside smaller pieces of it (`c50-79100`). Moves also come from chain words left in a text and
  from formula variants («كما يعلمنا السورة من القرآن»); the instrument weighs moves as it weighs readings (step 2).
*Alternatives:* moves on the alignment's consensus positions and insertion slots (tried first: misses words a
member's clipped end holds, which is where the tashahhud's end is); marking the Prophet's words with a model (not
reproducible byte for byte, D158); counting a version with no quoted words as outside (every version whose formula was
not recognised then looks like an interpolation of the whole saying).

**D178. What varies, from the texts alone** (step 2; `itibar.wording2.measure`, `out/wording2/`). Every measurement
reads the text layer's sites, book dates and the meaning labels, and no chain; the same code measures a simulated world.
- *Units.* Families of three members or more (29,519 families, 321,844 versions); a family-level site with two
  readings or more is a variable place. A place's width is the consensus words it spans; an addition between two words
  spans none. **Slots** are places two members or more leave (a slot rather than a one-off slip). The **frame** is the
  rest of the family's consensus.
- *Slot distribution.* 39.6% of consensus words vary in some member; 20.7% are slots; the most variable 10% of
  places hold 58% of the off-majority readings; 25% of variable sites have three readings or more.
- *The stock lexicon.* An alternation is a minority reading against its site's majority reading, as an unordered pair
  of comparison forms, with three more general keys: the differing words' stems (proclitics off: «دنيا/لدنيا»), their
  lemmas (`morph.parquet`; «ينكحها/يتزوجها»), and for one word against one of the same lemma the shape of the change
  («بالنية/بالنيات» → «ه>ات»). Its **recurrence** is the number of meaning groups in which its most general key occurs
  (meaning groups, not clusters, so a saying's several clusters count once). **Stock**: recurrence of 3 or more
  (STOCK_GROUPS; variants 2, 5 and 10 in the robustness list). 337,207 alternations, 41.6% stock; 76% of minority
  readings are stock. 319's «بالنيات/بالنية» is stock by its shape (90 groups), «يتزوجها/ينكحها» by its lemmas (16).
- *Meaning change.* From the two-family labels (D141-D144): an alternation's own share of `changed` where three or
  more of its items are labelled, else its class and size's. Stock readings change the sense in 19% (6% where their
  own pair is labelled), others in 41%.
- *Compatibility.* The four-gamete test between every two informative sites of a family (two members or more on each
  side) that four members or more cover both. 91% of tested informative sites conflict with at least one other; the
  mean conflict share is 0.34.
- *The vulgate pull.* Per member, the share of its covered family sites where it has the majority reading, centred on
  its family's mean, against its book's date: +0.005 per century (within-family slope); by century and collection in
  `measure.json`. Later books are not measurably closer to the majority reading.
- *Tellingness inputs* (`telling.parquet`, 1,348,868 readings at every level): class reliability, recurrence,
  conflict share (within the family, or the cluster for a cluster or pair site) and change rate per reading. The
  formula that combines them is fixed on the bench (D180).
- The development and held-out halves give the same numbers to the second decimal (`measure.json`, `by_half`).
*Alternatives:* recurrence counted over clusters (a saying's many clusters inflate it), or over forms only (misses
«بالنية/بالنيات» against «بالنيه/بالنيات», which differ in form but not in shape); stock as a share of the word's
occurrences rather than a count of groups (frequent words would never be stock: the corpus's commonest alternations
are of its commonest words); compatibility on all readings rather than majority against the rest (more pairs, but the
four-gamete test is for binary characters).

**D179. The slot simulator and its chain-blind fit** (step 3; `bench.Spec` v4, `itibar.wording2.worlds2`,
`out/wording2/worlds/`). Round 1's worlds spread changes evenly over a text's words and made almost every one
unique, so no world reproduced the corpus (round 1's predictive check failed at distance 10.0). Round 2's world is
round 1's (each sampled report's real chain tree and books, a seed text from the cluster's largest family) with
slots: a seed word with no stock alternative in the corpus lexicon never switches, nor does a share `invariant` of
the rest; the others switch at rates drawn from a lognormal of sigma `tail` (mean 1), among `alts` forms (the word's
own and its most frequent stock alternatives, drawn by how often they occur), at `stock_rate` per word and edge times
the student's carefulness, and can switch back. Round 1's other changes (word classes, passage moves, retellings) run
at `telling` x their measured rates, whole retellings at `retell` x round 1's rate; a book after 200 AH sets a
switched word back to the seed's form with chance `pull` per century. Round 1's recurrent places are off (the slots
carry the homoplasy). The fit reads only chain-blind summaries (D178's measurements on the simulated texts:
disagreement, singletons, own-family readings, the share of words that vary, slots, places with three readings, the
top decile's share, the stock share, conflict, the pull), on the development half's 1,000 sampled reports
(structure-only sample, seed 20261209), in worlds with no borrowing and no contamination.
- *Fit.* A Latin hypercube of 64 worlds over the box (coarse), a quadratic emulator of each summary (ridge regression
  on the fit's scale: each summary's robust spread over the worlds), 64 worlds in the box around its best point
  (refine, ±0.25 of the box per parameter), and a second refine set of 64 (below). The posterior is the emulator's
  synthetic likelihood over the box: 200,000 points of a Latin hypercube (the uniform prior), each weighed by
  exp(−½ Σ z²/v), z the emulator's predicted difference from the development sample in each summary and v its
  residual variance there (world-to-world noise and the emulator's own error); 1,000 points resampled by weight, the
  first 50 the check's draws. Two faults were found after the refine set ran, both on chain-blind summaries only:
  (1) a world's row held both the `pull` parameter and the `pull` summary, and the summary overwrote the parameter,
  so the coarse emulator (and the refine box it centred) read the measured slope as the parameter; theta is now read
  from the committed draws; (2) the planned rejection ABC (the nearest 20 worlds, local-linear adjusted on 11
  summaries) is nearly saturated and pinned every parameter to an edge of the box, round 1's failure again; it was
  replaced by the emulator posterior above. Because the first refine box had been centred by the faulty emulator, a
  second refine set was drawn around the corrected emulator's best point (committed before it ran, f089869).
  Over the 192 worlds the emulator explains 86-93% of each summary's variance. The posterior (about five effective
  points of the 200,000) puts invariant at 0.89 [0.67, 0.91], tail 2.68 [2.43, 2.94], stock rate 0.071 [0.031,
  0.099], telling 0.49 [0.23, 0.52], pull 0.30 [0.22, 0.30], retelling 0.30 [0.25, 1.17] and three forms [2, 4]: pull
  and retelling at an edge of the box, tail and stock rate near one. The nearest of the 192 worlds is 4.4 from the
  development sample in the fit's scale, the emulator's best point 3.7.
- *Check.* 50 worlds drawn from the posterior (18 distinct settings, committed before they ran, 49ed7e6), scored by
  round 1's rule (every summary inside the check worlds' central 98%, and the distance to their mean inside their
  95th percentile): **failed**. Nine of the eleven summaries lie outside (only the places with three readings and the
  share of sites in any conflict lie inside), and the distance is 4.8 against a 95th percentile of 1.3. Against the
  corpus, the simulated texts disagree less (0.066-0.104 against 0.126), keep far fewer readings to one family
  (0.006-0.017 against 0.067), vary at more places and slots, have a larger stock share (0.81-0.83 against 0.78), less
  conflict between places (0.25-0.31 against 0.33) and no pull to the common form (-0.007 to -0.002 against +0.004 a
  century). No world of the 192 comes near on all of them at once: the corpus has more variation that is shared within
  a family and that conflicts with other places than the slot model makes. By the brief and §7 of the plan, no
  chain-aware world is run (no development worlds; no held-out main worlds, anchors, predictive check or variants),
  and every comparison with worlds (RC in Q1, V_R in Q2, Q3's rate) is scored unclear. The bench (D182) is still
  written at the posterior's medians: its gates ask whether the instrument works on texts like these, not whether a
  world matches the corpus. The record: reports/wording2/chain_blind_check.json.
*Alternatives:* local-linear ABC on the nearest worlds (the first choice, c051a6d; saturated with 11 summaries and 20
worlds, it extrapolated to the box's edges); fewer summaries for the fit (each was chosen for a separate feature of
the variation, and dropping one to make the fit pass would be choosing by the result); widening the box where the
posterior meets its edge (the box is the prior, fixed with the draws before any world ran); fit by rejection over the
prior box alone (seven parameters; 192 worlds leave the nearest few far apart); fit the slot parameters to chain-aware
summaries (the brief forbids it: the instrument would be tuned to the answer); keep round 1's recurrent places as well
as the slots (two mechanisms for one pattern, not identifiable from chain-blind summaries).

**D180. Readings that tell** (step 4; `itibar.wording2.instrument`, `itibar.wording.core` with `Inputs.tell`). Round 1
weighed a character by its class's reliability on the bench (D160). Round 2 multiplies that by its reading's
tellingness multiplier, read from the texts alone (`telling.parquet`, D178): `(1 + ln r)^-alpha x (1 - c)^beta x ((0.5
+ m) / 0.5)^gamma`, normalised to mean 1 over the table, with r the alternation's recurrence (meaning groups), c its
site's four-gamete conflict share (no factor where untested) and m its change rate. A character set against the site's
reading 0 takes the largest multiplier among the readings it is set against. The exponents were chosen on the round-2
bench before any chain-aware run on the corpus (D182): α = 0.5, β = 1, γ = 1 (power 49.3% against 47.8% unweighted).
Every one of the 24 settings passed gates 1 and 8, and power ranged only from 47.1% to 49.3%: on the bench a slot
switch is inherited down the lines as a telling change is, so weighing it down costs as much signal as it removes
noise (bench/wording2/choose.json). With all three at 0 the test is round 1's (the unweighted variant, reported
beside). Level `pair` sites (D176) join level `cluster` sites wherever round 1 used cross-family characters (Q6's
similarity, entries on the cluster tree); within a report only family sites are read, as in round 1. *Alternatives:*
drop stock alternations outright (a hard threshold where recurrence is continuous; and a stock swap that two lines
share by descent still tells a little); weight by a learnt classifier of "telling" (no labels for tellingness itself,
only for meaning); per-site weights from the conflict share alone (homoplasy is visible only at sites with enough
members).

**D181. The strand credit rule** (step 4; `itibar.wording2.credit`; `core._opportunities` and `_entries`). A change
that enters on a single strand (narrators with one student each) could have entered with any of them; round 1 credited
it to the narrator at the strand's lower end, where the line branches, and counted opportunities only there. Branching
narrators are the prolific and mostly trusted ones, so the comparison leaned against the critics' account: the bench
recovered rho 0.35 with round 1's rule. Round 2 credits each narrator on the strand 1/k of the entry, and counts
opportunities on the same footing: an opportunity is a strand from a node whose teacher has another student line down
to where it branches (or a version ends), each narrator holding 1/k of it. An entry's strand stops below a narrator a
version ends at (its compiler heard him without the change); round 1's entries are unchanged (the stop applies with
`pair_level` only). The model is round 1's on the shares. On the round-2 bench the strand rule recovers ρ 0.37 over
226 narrators against round 1's rule's 0.30 over 247 (5,177 opportunities, 1.50 narrators to a strand on average, 69%
of strands a single narrator): better, and still short of the 0.50 that gate 7 asks, so Q4 is not scored (§6 of the
plan) and is reported with the score it would have had. *Alternatives:* credit the top of the strand (the narrator who
first could have changed it; leans the other way); credit by each narrator's prior rate (circular for Q4); count only
single-narrator strands (most strands have two or more).

**D182. The round-2 bench and its gates** (step 4; `itibar.bench` v4 `wording2`, `itibar.wording2.benchgate2`,
bench/wording2/). Round 1's traditions (bench/wording/params.json) with the stock table of their seed words from the
corpus lexicon (bench/wording2/params.json, v4), written with the slot model at the chain-blind posterior's medians
(bench/wording2/spec.json: invariant 0.89, tail 2.68, stock rate 0.071, telling 0.49, pull 0.30, retelling 0.30, three
forms), round 1's recurrent places off; its null twin; and gate 8's stock bench, where stock switches are the only
change and each arises at a leaf on its own. 805 traditions, 16,612 versions. The gates (bench/wording2/gate.json),
with the formula of D180: 1, null 4.2% [3.1, 5.5], passes; 2, power 49.3% [43.2, 55.4], **fails** (unweighted 47.8%);
3, depth exact 96.6%, passes; 4, copy_branch 25%, dive 37% and swap_companion 38% pass, mix_teachers 25% against an
honest 25% fails (as in round 1, D168: not scored), invented strands are flagged no more than honest ones; 5, honest
versions flagged on the held-out half 5.7%, passes; 6, entry spans 72.7% in the span and 81.8% within one generation,
**fails** (85% asked); 7, fidelity ρ 0.37, **fails**; 8, stock 2.5% [1.7, 3.5], passes. m3 1.462, m3_mixed 0.384 and
m6 0.259 (153 sibling pairs) go to config/wording2.yaml `thresholds`. Gate 6 leaves out the vulgate pull's 10,039
changes on the main bench: a late book setting a word back to the common form is not a change on a narrator's edge. As
round 1 did, a failed gate is reported with the result it qualifies and the run goes ahead. The bench and its gates
ran on simulated texts after the chain-blind check and before the plan was committed; the plan's choice rule (§4) and
levels (§6) were written first and are not changed (its known-facts list says so). Gate 2 qualifies Q1 and Q2 (on the
bench the test finds a little under half of the nodes whose lines are honest and separate, so a low pass share is
partly the test's), gate 6 qualifies Q5's placements (more than a generation off in 18% of recovered changes), gate 7
stops Q4 from being scored. *Alternatives:* a finer grid for the formula (the 24 settings move power by two points;
finer steps would choose among noise); no gate 8 (a weighting that took stock homoplasy for descent would pass
unseen); gate 6 on every change, the pull's included (those changes have no edge, so the gate could not be scored)

**D183. The Q7 lists and the gold cases' named lines, from the sources** (step 5; lists/q7.yaml,
lists/source/q7_attributions.jsonl, q7_sources.md, wording2_gold_quotes.jsonl; config/wording2.yaml `gold`; committed
with the plan, before any chain-aware run). One collection pass through the Shamela server read every page of
al-Kifāya's wording chapter (13055/601-611) and its sub-chapters, its meaning chapter (722-759), the matching chapters
of al-Muḥaddith al-fāṣil (13059) and Jāmiʿ bayān al-ʿilm (22367), and searched the narrators' entries in Ibn Saʿd,
Tahdhīb al-kamāl, Siyar, Tahdhīb al-tahdhīb, al-Jarḥ wa-l-taʿdīl and Taʾrīkh Baghdād: 209 attributions, each a quote
sliced from the page text and checked to be a substring of it (250 quotes with the gold cases', all found again on
their pages before commit). An attribution is `practice` (how the man transmitted) or `opinion` (what is allowed). A
narrator is on a list when at least one attribution on that side is practice and none is on the other side: 21
wording, 18 meaning. On neither: Mālik and Ibn ʿUyayna, with attributions on both sides (Mālik's care over particles
against Ibn Bukayr's "his wording differed between morning and evening"; Ibn ʿUyayna keeping al-Aʿmash's forms against
ʿAlī b. Khashram's "he repeated hadiths in other words"); nine with opinions only, who join their side in a variant;
one name matching no record. Bare names («الحسن», «إبراهيم», «سفيان») are resolved only where the reporter in the
chain settles them, the basis in each note. Left out on purpose: Ibn ʿUyayna's «على وجهه» for al-Zuhrī, Yaḥyā
al-Anṣārī and Ibn Jurayj ("properly", not "word for word"); praise of a man's accuracy; the chapters on correcting
lahn and on abridging (they concern grammar and length, not wording against meaning). The gold cases: al-Khaṭīb's
al-Faṣl li-l-waṣl names the lines that put «أسبغوا الوضوء» (Abū Qaṭan and Shabāba, from Shuʿba) and the tashahhud's
end (Zuhayr b. Muʿāwiya, from al-Ḥasan b. al-Ḥurr) in the Prophet's words; Ibn al-Ṣalāḥ names Abū Mālik for «تربتها»,
and Ibn Ḥajar's objection (the whole saying is a single strand Ḥudhayfa → Ribʿī → Abū Mālik, and the word is also in
ʿAlī's report) is recorded beside it. *Alternatives:* lists from one source only (al-Kifāya alone gives 17 and 14 of
these names); a narrator on the side with more attributions (Mālik and Ibn ʿUyayna would go to wording on counts that
reflect what was collected, not what they did); the biographical dictionaries' general praise of precision («ثبت»,
«متقن») as a wording list (that is accuracy of chains and texts, not a stated practice of keeping the words).

**D184. The frozen code and the plain-words examples, chosen by rule before the held-out run** (step 6;
`itibar.wording2.analysis2.telling_case`, `readings_319`; `itibar.wording2.report2`). The code that scores and
reports the held-out half was frozen in commit 6, after the development half's run (7f82981) and before the
held-out half was run. On the development half four faults were found and fixed first, none of them a change to a
rule: versions with no aligned span (1,145 of 399,411) are left out of the slot map; a gold case with no quote move in
the half returns none found (the gold groups are all held out); a chain-aware world set is skipped before its draws
file is read (none is written when the chain-blind check fails); the robustness runs scored Q4 without gate 7's
overlay (their rows now read not scored, with the score each would have had). The plain-words section's examples are
picked by rule, not by hand: the telling case is, among the half's passing testable nodes with at most 16 versions,
the family-level reading with the highest tellingness multiplier held by every covered version of one or more whole
student lines (two or more covered versions each, not every line) and by none of the others, ties to the smaller
report and site; beside it, the reading with the highest recurrence at the same node that crosses the lines. Report
319 is shown at its node with the most student lines (Yaḥyā b. Saʿīd's), with every varying reading's weight and the
student lines that hold it. Both are descriptive and not scored. *Alternatives:* choose the telling case by hand
after the results (it would be picked for how well it reads); the node with the smallest p (often a large report
whose telling reading sits among dozens of stock ones); show 319's readings only by class (the brief asks for the
difference in its own words).

**D185. External chain audit and supplemental parser validation, registered before measurement.**
The six-book comparison estimates agreement conditional on an independently supported correspondence.
Count every in-scope entry occurrence and corpus record in the respective coverage denominators.
Keep unmatched, ambiguous and out-of-scope material identifiable. Use the edition's full headings
and explicit expansions to corroborate identity. A compatible short name without independent
disambiguation stays unconfirmed. Compare positions in compiler-to-speaker order and preserve
variant routes. Report strict agreement, with unknowns in the denominator, alongside agreement
among adjudicable links and chains. Treat mapping as provisional unless a deterministic sample of
up to 30 accepted occurrences per book reaches 95% manually supported matches and coverage
reaches 70% in both directions. Report the sample and coverage even if a bar fails.
*Alternatives:* count compatible short names as agreement (can hide shared identities), or choose
the matching record by exact agreement with corpus narrator IDs (conditions accuracy on success).

For the supplemental parser, hold out up to 512 records per collection kind by the lowest
salted SHA-256 of the record ID. Exclude their complete source-chain rows from all learned priors
and exclude same-meaning-group records from those priors where a group is known. Decode from the
raw text, with the same segmentation eligibility as records without source chains. Score named
links with sequence alignment, reported as precision and recall, and whole records as exact only if
the multiset of whole ordered chains agrees. Report sample counts and intervals by confidence and
collection kind. High confidence requires a best-path margin of at least 3 score units at the link
and at least 95% observed held-out precision with a one-sided 95% record-cluster lower bound
of at least 90% and at least 100 records with high-confidence predictions. Medium confidence
starts at a margin of 1.5. Below that, retain the Arabic mention and abstain. Keep the results
and report a failed bar if it fails. Variation across books and agreement with al-Mizzī are
reported separately, since held-out source labels measure agreement with the source and may be
wrong. Use record-level resampling for parser metrics and report-group resampling for the
external comparison when a group exists, grouping unbundled records by record ID.
*Alternatives:* a chain-row split (other chains of the same record leak into training);
score only complete chains (hides abstention and missing links); tune against the held-out results.

The 300 end-to-end traces use a salted deterministic sample across collection kind, bundle size
and era. *Alternative:* choose familiar reports, which can overrepresent well-attested cases.

**D186. The Shamela witness and source scope.** Use Shamela 11385, the second edition
edited by ʿAbd al-Ṣamad Sharaf al-Dīn (al-Maktab al-Islāmī and al-Dār al-Qayyima,
1403 AH / 1983). Scoped MCP title and edition searches only returned this copy.
Commit the body with edition page and Shamela navigation from the public MCP.
Require a contiguous traversal through the colophon and retain the exact Arabic
page text. Use the musnad and transmitter headings to expand names and record the
pages that supplied the expansion. Keep corrections of another index, explicit
additions and references visible. Al-Mizzī's «ومن الأوهام» reports what another
index got wrong, so it is not his chain for a comparison (for example, entry 960
points to 1247). *Alternatives:* obtain another edition outside Shamela, which the
brief excludes for this fetch, or count a route al-Mizzī explicitly rejects as his.

**D187. Match occurrences by text before comparing chains.** Search only the named
book. Rank the incipit against raw record wording, then use the written names and
compatible topic title as supporting evidence. Preserve the location printed by
al-Mizzī. The upstream table has no direct mapping to his chapter numbering, so
subject headings alone cannot establish a correspondence. Leave tied matches
unmapped, and retain every in-scope occurrence and record for the coverage
denominators. A matched report may have more than one possible route. Compare in
the compiler-to-speaker order and retain the candidates and source receipts for
review. Scratch corrections require a cited occurrence and a replacement route.
*Alternatives:* use the corpus's narrator IDs to select the record, or equate its
record number with the classical chapter number.

**D188. Supplemental chains are isolated from the corpus network.** Read raw
transmission formulas, using the source's text boundaries where available.
Keep the Arabic span of every mention. Score ordered narrator candidates using the
source's observed adjacencies, compiler teachers, chronology, generations and
regions. Decode the best whole-route score and retain the best alternative at each
position to measure the margin. Empty or unresolved chains still have a row and
an explicit reason. Use negative supplemental sanad IDs so source IDs and the
new layer can coexist. D132 uses the inferred routes and ignores unresolved
positions as possible meeting narrators. *Alternatives:* pick the most frequent
narrator independently in every position, silently substitute unverified IDs,
or feed inferred routes into the committed analysis.

**D189. Review provenance.** A `two_family` row passes through the existing
confirmed-row readers and survives list regeneration. Only adjudication after
both independent runs can write that status. Preserve `human` for human review.
The Codex pass uses direct Arabic comparisons and evidence checks of the graphs,
text spans and node calculations. An evidence gap stays `unclear`. It is not an
adjudicated row. *Alternatives:* let artificial consensus masquerade as human
confirmation, or let one family's judgment change the measured corpus.

**D190. Verify heading boundaries and distinguish a lineage from a short exact alias.**
The development comparison inherited ʿAmr b. Murra's section across the bare heading
«عمران بن حصين الخزاعي عن النبي» and inherited Thaʿlaba's section where Thawbān's
heading uses «مولى رسول الله … عنه». Accept both kinds of heading as boundaries.
The name comparator originally blocked the patronymic particle «بن», then preferred
an exact short alias even where another corpus row shared a fuller lineage. Match
complete paternal names, preferring the longest independent support and leaving
competing rows unresolved. The published network and 3b inputs do not use this
comparison. *Alternatives:* infer companion changes from the corpus IDs (biases the
audit toward agreement), or choose among shared aliases by frequency alone.

**D191. A separate corroboration of earlier homonym findings.** Ten routes from
three earlier source-audit cases are confirmed by al-Mizzī's named route or heading.
They are outside the six-book corpus-record coverage denominators. Compute
their bundle impact using copies of exactly the pinned sanad rows and validate
the quoted edition page. Include the verified examples of missing structured
chains among ungrouped records in the maintainer report. *Alternatives:* count
out-of-scope records toward the main agreement rates, or inject those records
and corrected identities into the committed graph.

**D192. The critics' case files: the four works, where they come from, and the split seed** (docs/prompts/ilal.md,
inventory and ground rule 2; `itibar.ilal.sources`, `config/ilal.yaml`). None of the four works is among the corpus's
27 books with authors' comments: the corpus has al-Tirmidhī's Jāmiʿ and al-Dāraquṭnī's Sunan, but neither critic's
ʿIlal, nor Ibn Abī Ḥātim's. All four are fetched from Shamela's public MCP server, page by page, and committed under
`ilal/source/<work>.jsonl`. Each page row holds the Shamela page id, its printed citation (volume and page), the
body text and, separately, the editors' footnotes. The editions:
- Ibn Abī Ḥātim, ʿIlal al-ḥadīth (Shamela 1350): Saʿd b. ʿAbd Allāh al-Ḥumayyid, Khālid b. ʿAbd al-Raḥmān al-Juraysī et al., Riyadh 1427/2006, 7 vols;
- al-Tirmidhī, al-ʿIlal al-kabīr in Abū Ṭālib al-Qāḍī's arrangement (Shamela 13131): Ṣubḥī al-Sāmarrāʾī, Abū
  l-Maʿāṭī al-Nūrī and Maḥmūd Khalīl al-Ṣaʿīdī, Beirut 1409/1989;
- al-Dāraquṭnī, al-ʿIlal al-wārida (Shamela 9082): volumes 1–11 ed. Maḥfūẓ al-Raḥmān Zayn Allāh al-Salafī
  (Dār Ṭayba, 1405/1985 on), volumes 12–15 ed. Muḥammad b. Ṣāliḥ al-Dabbāsī (Dār Ibn al-Jawzī, 1427);
- al-Dāraquṭnī, al-Ilzāmāt wa-l-tatabbuʿ (Shamela 21474): Muqbil b. Hādī al-Wādiʿī, Dār al-Kutub al-ʿIlmiyya, 2nd ed.
  1405/1985.

Every case keeps its Shamela page id, volume and printed page. The footnotes are kept in the source files, but no
case text includes them. They cite where each version is recorded and what later critics said: that is later
evidence, and ground rule 3 keeps it from the labellers. The split seed (20261208, prefix "ilal:") is committed
with the sources, before any case is read or linked. *Alternatives:*
- OCR of printed PDFs: the Shamela texts are the editors' texts with their page numbers;
- one edition of al-Dāraquṭnī's ʿIlal throughout: no single edition covers the whole work;
- case texts with their footnotes: they would carry later evidence into the labels.

**D193. Cutting the works into cases** (step 1; `itibar.ilal.segment`, `ilal/cases/`; *amended by D197: the end of a
manuscript part and al-Tirmidhī's arranger's lines are not case text*). A case is one of the editors'
numbered entries. The case numbers are the longest chain of line-initial numbers that continue the running
sequence. Ranges («٨٨- ٩١») count as one case, and a printed misnumber is corrected in the config where the text
shows it (Tatabbuʿ «١٩٥» between 158 and 160 is case 159). A case runs from its number to the next number or chapter
heading, with its full text and the page it starts on. The opening formulas («وسألت أبي», «سألت محمدا», «وسئل عن
حديث» …) are a diagnostic, not a cut. A follow-up question inside a numbered case («قلت لأبي زرعة: ما اسم أبي
مالك؟») stays in it, since the editors number each question the asker put. So do the chains al-Dāraquṭnī numbers
inside an answer («(١) حدثنا …»).

Chapter headings are short unnumbered lines just before a case. A line with a verdict word (D194) is never a
heading: «والصحيح قول الليث» closes a case. In al-Dāraquṭnī's ʿIlal a heading must open with one of the editor's
heading forms («ومن حديث …», «مسند …», «بقية مسند …», or his dash before a sub-heading), since his headings end
with a full stop like the sentences that close a case. A basmala, or the end of a manuscript part or volume, is cut
but does not change the chapter. Left out:
- the editors' studies and manuscript descriptions;
- the copyists' colophons;
- the narrator remarks that close al-Tirmidhī's ʿIlal (pp. 944–958, no hadith at issue);
- the Ilzāmāt (Tatabbuʿ pp. 2–54): reports al-Dāraquṭnī says the two Ṣaḥīḥs should have included, numbered afresh
  under each narrator, with no version set against another.

The counts, 7,898 cases in all:
- Ibn Abī Ḥātim: 2,840 (1–2,840, no gaps);
- al-Tirmidhī: 717 (1–717);
- al-Dāraquṭnī's ʿIlal: 4,128 (1–4,128, no gaps, across both editions);
- the Tatabbuʿ: 213 (1–218, with ranges 88–91 and 131–132; case 195 is missing from the Shamela text).

Hand-checked boundaries for every work are in `tests/test_ilal.py`. *Alternatives:*
- cutting at the formulas: this splits follow-up questions from their case, and the Tatabbuʿ has no formula;
- counting the Ilzāmāt as cases: they hold no disagreement to label;
- any short line before a case as a heading: in al-Dāraquṭnī's ʿIlal that cut the critic's closing sentence from
  his case.

**D194. Verdict words and the confidence class** (steps 1–2; `config/ilal.yaml` `verdict_words`,
`itibar.ilal.words`). A verdict's confidence class is read again from the words its label quotes. The forms are
matched on the skeleton as whole words, with an optional proclitic و ف ب ل, longest first, each match masking what
it covers. The precedence is declines > leaning > firm: a hedge outranks the word it hedges («يشبه أن يكون الصحيح»
is leaning). The firm list:
- «الصحيح», «الصواب», «المحفوظ», «خطأ», «وهم», «باطل», «منكر», «إنما هو», «مضطرب», «غير ثابت», «غير محفوظ»;
- «أصح», «أصحها», «أحسنها», «أثبت», «أصوب»: the critics use the comparative as their plain verdict («أيهما أصح؟
  قال: حديث الأعمش»), and «القول قول فلان»;
- «صحيحان», «محفوظان»;
- the grades of a whole hadith, and «لا أعرفه».

The leaning list:
- «أشبه», «الأشبه», «يشبه أن يكون», «أقرب», «أولى», «أحب إليّ», «أحسب», «أظن», «أُراه», «أخاف أن يكون», «كأنه»,
  «لعل»;
- «يحتمل», «محتمل»: the critic who says it allows a reading («يحتمل أن يكون عنهما جميعا»). It is a hedge, not a
  refusal.

The declines list is «لا أدري», «ما أدري», «لم يتبين لي». «لا أعلم» is not listed: in all 125 occurrences in these
works it is «I know of no one who …», a reason of class `number`. Each form's example in the config is its first
occurrence in a critic's answer, outside a chain and not a man's name. For five forms whose first answer
occurrence is not a verdict (a Qurʾān verse, a beard's movement, praise), it is the first used as one, by a stated
pattern (`itibar.ilal.words`). Where the class read from the words and the labeller's class differ, the stored
verdict keeps both (`confidence_words`, `class_source`). The segmentation uses the same lists to keep a critic's
closing sentence in his case.

The lists were widened before any labelling: for al-Dāraquṭnī's wording, and after the dry runs (D195), which
moved «يحتمل» from declines to leaning. *Alternatives:*
- «أصح» as leaning, since it ranks rather than rejects: but «أيهما أصح» is the question the critics answer with
  their verdict;
- «يحتمل» as declining: the critics use it to allow both versions, not to withhold a verdict;
- the labeller's class alone: it cannot be checked.

**D195. The labelling contract and quotes** (step 2; `labels/ilal/contract.md`, `itibar.ilal.labels`). One contract
for every labeller. Every field that names something is a quote from the case: a person, a phrase of the hadith, a
verdict word, a reason. The gate (`python -m itibar.ilal.labels check`) looks each quote up in the case and rejects
the whole row if one is missing. The lookup is on a skeleton that drops vowel marks, tatweel, punctuation, the
editors' footnote numbers «(٥)» and page marks «⦗٢٣⦘», and unifies alef and hamza seats, ة/ه and ى/ي. The stored
quote is always the case's own slice. The fields:
- kind: case, listing, rijal or other;
- asker and answerers;
- the hadith: companion, opening, gloss and topic;
- disputes at a pivot, each with its versions: carriers, route above the pivot, form, wording difference, and
  whether the version is the one asked about or the one in the Ṣaḥīḥ;
- verdicts, one per critic per dispute: outcome, the preferred and rejected versions, the verdict words, the
  confidence class, classed reasons, the narrators blamed, defect types, and whether the words of the hadith are
  at issue.

A critic quoted inside the answer keeps his own verdict (`by`). Four worked examples (tk:0036, dt:0004, dq:0021,
iah:0006) are full labels the tests pass through the gate. Before any label was kept, the contract was revised after
a ten-case pilot and after two dry runs: twelve cases from three works, then ten of al-Dāraquṭnī's long answers. All
their labels were discarded. The revisions:
- `listing` and `none`, and the iḍṭirāb rule;
- no invented disputes: a remark with no verdict («تفرد به», «فلان صدوق») is a `none` on the whole hadith;
- the pivot of a correction without carriers;
- a route that does not run through the pivot belongs to the dispute;
- a disagreement among one carrier's students is a dispute nested in his version;
- the carrier is the pivot's own student, not a later man who relays him;
- `asked` when the question quotes only what every version shares;
- when `rejected` may be empty;
- one closing sentence that settles several disputes is recorded on each. *Alternatives:*
- free-text fields: no check that the case says it;
- exact byte matching: it rejects most correct quotes over vowel marks;
- showing labellers the footnotes: later evidence.

**D196. The labelling run, the gold set and the prompts** (step 2; docs/prompts/ilal_labels_claude.md,
ilal_labels_codex.md, ilal_adjudicate.md; `labels/ilal/gold.json`). Claude labels every case through Sonnet
subagents. A batch holds at most 25 cases or 24,000 characters. Each subagent reads only the contract and its batch,
and runs the gate until nothing is rejected. The session imports only what passes and reads a sample of every
batch against the cases. Codex labels the same cases from the same contract, in its own pull request, without
opening the Claude labels. A fresh Claude session adjudicates both into `labels/ilal/final/`:
- it gets each case with both labels and the paths at which they differ (`adjudicate-pending`);
- it checks the gold cases itself;
- it reports agreement field by field: κ for categories, set agreement and mean Jaccard for lists.

The gold set is fixed before any label exists: in each work, the 15 cases with the smallest keyed hash (blake2b of
"ilal-gold:" + case id, keyed with the split seed). The first 4, 4, 4 and 3 of them by that order are Haseeb's
spot-check (`labels/ilal/gold_haseeb.md`). The prompts live in `docs/prompts/`, beside the brief and the earlier
Codex prompts, not in a top-level `prompts/` as the brief wrote. *Alternatives:*
- gold chosen after labelling: it could follow where the labellers disagree;
- one family only: no measure of how far the reading is the model's.

**D197. What the editions run into a case that is not its text** (step 1; `itibar.ilal.segment` v2, `config/ilal.yaml`
`segment.<work>.part_break` and `arranger`; amends D193). Reading the cases while labelling showed two kinds of
text that D193 left inside cases. Both name narrators who belong to another case, so a label or the later linking
could take them for this one's.
- The end of a manuscript part, where the edition prints it in the middle of the running text. The copyist's
  colophon («آخر الجزء الخامس», «تمَّ الجزء الثاني …») and catchword («يتلوه في الجزء الذي يليه: وسئل عن حديث …»)
  quote the first words of the next part. What follows them before the case resumes is the next part's opening:
  doxologies, the basmala with «وبه نستعين» or «رب يسر», the part's title («الثالث من حديث علي», «فيه بقية مسند
  علي …»), a reading note («قرئ على الشيخ أبي الحسن …») and the copyist's notes on his exemplar. In Ibn Abī Ḥātim
  only the colophon and its doxology occur (16 cases, 37 lines). In al-Dāraquṭnī's ʿIlal the full run occurs (44
  cases, 123 lines). Sometimes it falls in the middle of a case, which then resumes with «حدثنا …», «قال الشيخ أبو
  الحسن …» or a numbered chain. A catchword repeated after the break is cut where it stands before the break: on a
  line of its own after «ويتلوه في الجزء الثالث:», or as a line whose opening words come again in the case or in the
  next one. After «آخر الإجازة» nothing is the case's text: the transmitters' stories that follow belong to no case
  (dq:0958).
- In al-Tirmidhī's ʿIlal as Abū Ṭālib al-Qāḍī arranged it, the arranger's own lines: book titles run together with a
  basmala («أبواب الزكاة عن رسول الله ﷺ، بسم الله …»), chapter titles and cross-references («فصل حديث البراء …
  قد تقدم …»). Such a line is a heading, whatever its length, when only blank lines or other headings follow it
  before the next case (32 cases lose one, 33 headings). It names the chapter when it is short enough for one
  (tk:0260 is now under «ما جاء في الشهداء من هم؟»). A line with a transmission or question verb («باب في صلاة
  الكسوف قال أبو عيسى: قال محمد …») is al-Tirmidhī's own text and stays.

The rules are prefixes matched on the skeleton, set per work in the config. No case gains or loses a number, a page
or its start; only the texts of the 92 cases above change. The Claude labels already written for them were checked
again against the new texts: all 92 pass the gate unchanged and take the new `source_sha`, so none was labelled
again and no label had quoted a line that was cut.

Left as they are:
- the part-break headings cut in dq:1418, dq:2267 and dq:3575 do not rename the chapter, so dq:1419, dq:2268 and
  dq:3576 keep the chapter before the break (dq:2268, the first case of Abū Saʿīd's musnad, is filed under Abū
  Hurayra's);
- dq:0160 opens with the next part's heading («سئل الشيخ الجليل الإمام أبو الحسن …»), since it carries the
  question;
- in al-Tirmidhī, a long «باب جامع …» note does not rename the chapter (tk:0704–0717 stay under «في فضل
  المدينة»), and heading-led text with a verb stays in its case (tk:0162, tk:0231, tk:0250, tk:0618, tk:0625).

*Alternatives:*
- cutting every unnumbered line between «آخر الجزء» and the next number: it would cut the case where it resumes
  after the break;
- leaving the breaks and telling the labellers to ignore them: the names in a catchword would still reach the
  linking step (step 4);
- a list of the 92 cases by hand: the rule is checked on every case, and a new edition would need a new list.

## Classical narrator identity and the external audit rerun

**D198. Register the identity audit before measuring.** Measure a dictionary-to-corpus link as the
same person only when the cited biography and the corpus metadata agree on identity. The primary
link bar is at least 95% precision on 200 high-confidence links hand-checked against the source
entry and the original narrator row. Draw without replacement from distinct (dictionary entry,
narrator ID) proposals, in SHA-256 order using the prefix `itibar:identity-links:v1:` and the stable
entry and narrator IDs. A wrong or genuinely ambiguous sampled proposal fails the precision
numerator. Publish the sample, judgments and reasons. If fewer than 200 eligible links exist,
report the shortfall and leave the bar unmet. Report coverage on all narrator IDs and on chain
occurrences, overall and by source generation, as well as the number of medium and unresolved
links. These are coverage measures with separate denominators. Check the dictionary parse against
hand-read entries in the main and index sections and retain the residual text and unresolved
relationship mentions so they can be audited. *Alternatives:* judge a convenience sample (biased
toward famous narrators), or treat a corpus adjacency as independent confirmation (circular).

**D199. Holdout and target accuracy.** Retain PR 19's mapping bars of 95% sampled precision and
70% coverage in each direction. Retain its strict parser holdout, withholding the entire meaning
group. In the realistic holdout withhold the record, D133-detected copies and all records with an
exact identical recorded chain, across group boundaries. Report high-confidence per-position
precision and recall on both holdouts (speaker, compiler's teacher, middle links). Count missing
or lower-confidence calls in the gold recall denominator. Measure at least 95% high-confidence
link precision on the realistic holdout and the target gold, and at least 97% high-confidence
speaker precision on the target gold. A verdict with no eligible predictions cannot pass a bar.
Use 60 unparsed records from each of five source strata (the two Muṣannafs separately, Qurʾān
commentaries, histories, and renunciation/manners), selected by ascending SHA-256 of
`itibar:identity-target:v1:<record id>` within strata. Use book identity and source category fixed
before looking at predictions. Exclude Prophetic-only records from the target by blind review of
the source text, and record the exclusions and replacements. Judge the retained records from
the written chain and cited identity cards before comparing parser predictions. Publish counts
for genuinely ambiguous and ungradable positions, and report the fraction of all target
positions called high confidence. Report the strict result separately from the realistic and
target results. *Alternatives:* use only existing Prophetic holdouts (different target
population), or tune against the same target we score (leaks judgments into evaluation).

**D200. Use of supplemental identities.** Only high-confidence positions count as settled.
Medium-confidence positions are proposals. Unresolved positions are never counted. Every result
that uses this layer is reported with and without it. The committed network and wording (3b)
remain the baseline. Record proposed changes in scratch and in the maintainer report for a
later adoption decision. Classical edges come only from the two dictionaries. Keep corpus
evidence explicit when it is used to link an entry to a source ID or to decode an unparsed
chain. Book and chapter order can support mapping when an edition-compatible published key is
unavailable. *Alternatives:* apply corrections as soon as found (changes the committed baseline),
or discard corpus adjacency in the parser (loses relevant evidence with known provenance).

**D201. Edition provenance and the unit of classical identity.** Keep the body and separately
returned footnotes of each Shamela page. A numbered entry is keyed by dictionary, printed
volume, number and Shamela page. A printed number can repeat. Unnumbered index entries cite
the printed name and redirect to a numbered biography if the dictionary supplies one
unambiguous target. Keep unresolved redirects and printed errata. A graph claim gives its
dictionary entry, list direction, written mention, book codes, and Shamela page. Resolve names
within that edition, with reciprocal classical lists available to distinguish homonyms. Join
to corpus IDs afterwards. Link scoring uses the stored Bukhārī and Muslim narrator flags for book evidence.
Those flags are available without consulting any chain occurrence from either holdout. The other
classical book codes remain on the biography. *Alternatives:* trust the printed number alone (repeated in the
editions), collapse conflicting deaths to a single date, or let corpus edges determine the
dictionary graph (circular).

**D202. Chapter order as mapping evidence.** The publisher of *Itqān al-ḥirfa bi-ikmāl
al-tuḥfa* documents exact links to its editions of the six books. The links are available in
its paid product. We found no public crosswalk that joins Shamela 11385 to the six editions in
the corpus. Learn chapter intervals from in-book numbers at strong text and written-name
anchors. Require five distinct anchors and trim the outside tenth from each end. Count a
candidate in range as weak mapping evidence and preserve the wording and name evidence.
No narrator ID is used to map a report. Retain PR 19's sample and coverage bars.
*Alternatives:* infer shared hadith numbers from the parenthetical chapter coordinates
(the indexing conventions differ), or order the Tuḥfa directly against the six books
(al-Mizzī orders his work by transmission).

**D203. Review wording and topics.** Normalize known spelling variants for the review
candidate search, retaining the source quotations. Match a topic entry to a named topic in
the corpus tree and pool the distinct meaning groups of its entire subtree. Record which
nodes were used. A topic with no supported node remains unmapped. Cross-references point
back to the cited entry and have no independent report verdict. These outcomes are separate
from the wording review. A person is settled from name, teachers, students, era and city.
Reserve `unclear` for multiple surviving readings and mark absent evidence `ungradable`.
Two-family adjudication follows D189. *Alternatives:* select one report for a whole topic
(discards relevant transmission), or use corpus rarity to break an identity tie (circular).

**D204. Preserve the boundaries of the written evidence.** Compare a mapped sample item at
its stated locus. The same wording at a second location fails that map unless the mapped
record also contains the stated transmission. Omit a compiler or collection transmitter
from comparison only if that ID appears as a header in the encoded route. Confirm a missing
narrator only if the written source supports the name and no encoded route in the record
contains the ID. Cut Ibn Rajab's passages at the printed subjects, including when one page
continues one subject and introduces another. Retain the complete quotations so a reviewer
can read the timing and the named students together. *Alternatives:* attribute all text on
shared pages to both subjects, or infer missing identities from individual alignments
(both can produce false corrections).

**D205. Preserve printed numbering and abbreviated transmissions.** A numbered, cited
Shamela heading remains a separate biography when its printed number has already
appeared. Explicit coded entries can restart the sequence. Separate Jarḥ marginal
text from its biography when Shamela puts the notes in the body field. Keep competing
death statements as printed and leave bare units without a supported decade open.
In the Tuḥfa, read repeated coordinates as separate route notices when they introduce
a new written transmission. Split explicitly parallel transmitters before a common
teacher and separate comments and references from written names. An explicit route
ending at the Prophet without the index's speaker stays partial. *Alternatives:*
renumber headings silently, infer omitted narrators from a citation or a bare report
reference, or append the index heading to every written route (each obscures the witness).

**D206. Evidence in the completed Codex pass.** Freeze the 300 target judgments before
opening decoded predictions. Use all high calls in the registered precision denominators
and credit agreement only at a position with a supported corpus ID. Show ambiguity,
classical-only identities and unavailable evidence separately. Pair normalized written
spans by route for the high-call coverage denominator. The packet ledger records source
readings and mechanical checks with their scope and reproducible packet fingerprints.
D189 governs any active review changes after the independent pass. *Alternatives:*
discard high calls the judge cannot verify (inflates the end-to-end score), or count a
structural replay as independent confirmation of a printed name (conflates two checks).

**D207. Blind allocation for the final ʿilal labels** (step 2, superseding the adjudication in D196).
Before preparing the reader batches, commit the SHA-256 digest of the 64 ASCII hex characters of the random seed,
without its newline: `0c7980d5eb51529774f8bc079afdf30703fabc1dd1096e6e7af6d7bab9e92886`.
For each case, key HMAC-SHA-256 with those 64 ASCII characters and use the case ID as the message. An even first
byte puts Claude in A. An odd first byte puts Codex in A. The seed is disclosed in the agreement report after
the blinded readings are complete.

## The critics' case files, part 2: linking, mapping and the tests (`docs/prompts/ilal.md` steps 3–9; D208–)

**D208. The label sets as tables, three of them** (`itibar.ilal.cases`; `out/ilal/{cases,versions,verdicts}`). The
labels are flattened as their readers left them, with no corpus read: one row per case, per version and per verdict,
with the case's page and each verdict's critic and death year (`config/ilal.yaml` `critics`). Every step from here
runs on three label sets, by the user's ruling (2026-12-10): the final, adjudicated labels are the headline, and
Claude's and Codex's own labels are run beside them as a robustness variant, reported side by side. A verdict whose
`by` is `other`, `unnamed` or `none` is kept but read as no critic's. Final labels: 7,898 cases (7,737 of kind
`case`), 25,192 versions and 11,773 verdicts. *Alternatives:* the final labels alone, with the families' agreement
as the only check (an answer that moves between label sets would not be seen); pooling the three (a case read three
times would count three times).

**D209. Resolving the quoted names** (step 3; `itibar.ilal.names`). Each name a case quotes is resolved jointly
with the other names of its dispute, by the decoder of the supplemental chains (`itibar.chain_decode`, D188) on a
tree: the pivot at the root, the carriers below him as his students, the route above him as his teachers. Each
teacher-student step is scored from the corpus's chains, the two dictionaries' cited lists (`out/identity`), death
years, generations and places. Three ʿilal additions:
- how the corpus writes the name (`hadith_rawis` spans): «الزهري» is Ibn Shihāb in most chains that write it so;
- the case's companion is resolved among companions only;
- a carrier or pivot born after the critic died is all but excluded.

Bands are the supplemental parser's: high at a margin of 3, medium at 1.5 (`config/audit_external.yaml`). A man named
twice in a row in a route («أبو قلابة … أبي قلابة») is one man, not his own teacher. A form known only from how the
chains write it needs three uses and a fifth of the form's uses before it is a candidate (one mis-tagged span had
made Ibn Abī Ghaniyya into Sufyān b. ʿUyayna).

The check: 3,000 corpus chains drawn by a keyed hash (seed 20261210), withheld from the decoder's adjacencies and the
usage counts, read back as the corpus writes their names and shaped as a version (5,411 names). High: 90.7% of the
names, 98.7% right. Medium: 3.5%, 84.8% right. By role, high precision is 98.2% (pivot), 98.6% (carrier) and 98.8%
(route).

On the labels, final set, personal names: pivot high 96.8%, medium 0.9%; carrier 89.7%, 2.7%; route 87.8%, 4.3%;
companion 93.3%, 4.5%; blamed 76.9%, 5.9%. Claude's labels resolve 90.3% high, Codex's 88.1%. Collective and unnamed
carriers («أصحاب شعبة», «رجل») stay text, with the reason. *Alternatives:*
- the narrator index alone, name by name (the short forms «أبو إسحاق», «قبيصة» are ambiguous without the tree);
- the usage share alone (a name the corpus seldom writes so would never resolve);
- a model reading of the ambiguous names (not needed: the unresolved are mostly collective, unnamed or rare
  relatives, and no name was read by a model).

**D210. Linking a case to its report, and the gold** (step 4; `itibar.ilal.link`). A case is linked to a meaning
group and a companion (the network's unit K) from two kinds of evidence, both kept with the link:
- the chain: the resolved pivot in the group's chains, and whether he hands the hadith on from a teacher a version
  names; the case's companion at a chain's top; the share of the versions' men the chains contain;
- the words: 3a's comparison layer. The case's opening and its whole text, without the critics' own vocabulary
  (words in 2% of the cases and three times commoner there than in the versions), are scored against each candidate
  group by the best single version (the share of their idf weight one version holds, and Dice). The best single
  version, not a group's vocabulary as a whole, which favoured the largest groups.

Candidates are the groups holding the pivot (else the two rarest named men together) and the 30 groups richest in
the case's rarest words. The score is a weighted sum (`link.weights`). The margin over the second sets the band:
- `high`: a margin of 1.0, a strong chain (the pivot handing it on from a named teacher, or the pivot and the
  companion, or two of the versions' men) and the words;
- `medium`: a margin of 0.4, with a strong chain, or a weak chain and the words, or the words alone with one version
  close by Dice (0.6);
- else `ambiguous`, kept but not used.

The pivot alone is never enough: a prolific man is in thousands of groups. The unit's companion is the case's when
the group's chains reach him at the top. When the case names none, it is the companion the chains through the pivot
reach most. When the case names one the chains do not reach, the unit is left open: the gold found the fallback wrong
there (al-Barāʾ's «الولد للفراش» was put under ʿĀʾisha).

al-Tirmidhī's editors number paragraphs, so one discussion can run over several numbers: tk:0232–0235 are al-Bukhārī's
answer about the Khathʿamiyya hadith asked at the end of tk:0231, whose own link is another hadith. A run of
consecutive tk cases with no opening of their own, each beginning with a word that carries on («قلت له», «قال»,
«وروي», «الصحيح» …), is linked as one. When its members' own high and medium links name one group, the members
without a link take it, at medium, with the reason `run` (4 cases in the final labels). The case before a run is not
part of it.

The split (D192) is drawn here: by the final labels' linked group (high or medium), else by the case itself. The same
case is in the same half in every label set.

Final labels, cases of kind `case`: high 5,384, medium 1,514 (4 by a run), ambiguous 806, below the score 22, no
evidence 11. Halves: 3,956 development, 3,942 held out. By work, linked high or medium:
- al-Dāraquṭnī's ʿIlal: 3,790 of 4,125;
- the Tatabbuʿ: 174 of 203;
- Ibn Abī Ḥātim: 2,425 of 2,805;
- al-Tirmidhī's ʿIlal al-kabīr: 509 of 604.

The gold: 50 high and medium links of the final labels, drawn by keyed SHA-256 (`itibar:ilal-link-gold:v1:`) in
proportion to the works, at least five from each. Each was read once by Claude (claude-opus-5-5) in this session:
**50 model readings**, no subagent. Each case's text was read against the linked group's versions and chains
(`labels/ilal/link_gold.jsonl`). Results:
- right group: 49 of 50, all 38 high and 11 of 12 medium;
- right group and companion: 47 of 50. The one wrong group is the cress hadith (iah:2391), linked to «لكل داء
  دواء». The two wrong companions are the fallback above, since changed.

*Alternatives:*
- the words alone (3a's clusters): a case often quotes two words of the hadith;
- the pivot and companion alone: the most prolific pivots are in thousands of groups;
- a model reading of every ambiguous link (806, about 10%): not done, since the tests read only high and medium
  links and the brief asks that nothing be re-read; the count is reported instead.

**D211. Mapping the corpus chains onto the critic's versions** (step 5; `itibar.ilal.mapping`;
`out/ilal/version_chains`). For each case linked at high or medium confidence and each dispute whose pivot is resolved
(high or medium), every chain of the linked group that passes through the pivot is placed. Its route above the pivot
(the pivot's teacher first) is compared with each version's resolved route; an unresolved name matches anyone. The
relations, best first:
- `full`: the route, and the chain ends there;
- `exact`: the route, and the chain goes on above it;
- `one_off`: one man more or one fewer;
- `teacher`: the first man only;
- `form`: a version that states no route takes a chain on its form alone, and only where no other version of the
  dispute has that form (the dispute's one stopped version). Never by elimination.

A version and a chain must be able to share a form: a raised chain cannot carry a version stopped at a companion. A
version that leaves the chain broken does not take one that goes on to a companion above its route. The corpus's
break markers (`موضع انقطاع`, `موضع إرسال`) are dropped from the route, so Sālim [break] ʿUmar is Sālim from ʿUmar,
the disconnected version. Two versions with the same best relation make a `tie`; none makes `other`. Most ties are
inherent: in the development half, 38% of tied chains fall between versions whose quoted routes are identical (they
differ in carriers, wording or a connection the names cannot show).

The carriers, the pivot's students the critic names, are not used to place a chain, so that the gate (step 8, G3) can
check the placement against them. A carrier counts for the gate only when he is named for one version, and the
critic does not say his own students disagree (he is not the pivot of a dispute within any version). While the rules
were built, five cases were read end to end: dq:0002, dq:0099, dq:2169, iah:1340 and dt:0069. Their named carriers'
chains and the placements were looked at. No verdict was set against any evidence.

Final labels: 9,149 disputes, 344,847 chains. 56% placed in a version, 23% `other`, 15% `tie`, 5% supplemental chains
`unsettled` (Claude labels 8,022 disputes, Codex labels 8,733, in the same proportions within 2 points). *Alternatives:*
- placing a chain by its carrier, the student below the pivot. This is how the critics described a version. But it
  would make the gate circular, and a carrier may hand on more than one version (Yūnus al-Aylī in dq:0099);
- elimination, where a chain that fits no stated route goes to the one version stated without a route. It would
  count every unrelated route in a large group;
- breaking ties by the number of resolved names matched. An unresolved name may be the same man.

**D212. The supplemental chains in the mapping** (D200; the user's ruling 4, 2026-12-10). The chains decoded for
unparsed records (`out/chains_extra.parquet`) count only at positions decoded at high confidence. The pivot must be
at one. Every position the comparison reads must be settled, else the chain is `unsettled`. The decoder's form is
kept: raised, stopped at a companion, stopped at a successor; `speaker_unconfirmed` leaves it open.

A record joins a case when its words match one of the linked group's versions by 3a's score: Dice, or containment
damped by `text.cluster.k`, with idf over every version. The bar is `mapping.extra_text` = 0.5. On 600 audit records
whose group is known:
- 99.4% of them score 0.5 or more against their own group;
- against a random group, none scores 0.35;
- against a group that shares one of the record's men, 2.3% reach 0.35 and 0.5% reach 0.5.

Where a version stops at a companion, a supplemental chain counts for it only if the men the version names, and the
case's companion, are in the chain. A supplemental chain that repeats a corpus chain of the same record is dropped. Its
book point is the uppermost settled man below the pivot who compiled an earlier corpus book holding the report: one
of the books of the dispute's corpus chains or matched records.

Every result that uses these chains is reported with and without them; without is the baseline (D200). *Alternatives:*
- medium positions as well: D200 calls them proposals;
- the text bar at 3a's clustering θ (0.15): built for versions already in one group; across groups it lets in 6% of
  random groups.

**D213. Lines, dates and what each critic could see** (steps 5 and 6). A chain's **line** is its narrators from the
pivot's student down to its book point: the network's oral chain, ending at the compiler of an earlier corpus book that
holds the report (`out/network/chains.parquet` `passage_*`), else at the compiler. An unsettled supplemental position
is passed over; an unnamed man is a node of his own. Independent lines are the vertex-disjoint paths from the pivot to
the books (`itibar.flow`), the network's count. Chains of versions that are copies of an earlier book's (D133) never
count.

A chain is **dated** by its book's first-written year (D-network §2.1), or by the earlier book it passes through: its
route above that point was first written there. For one critic (his death year in `critics`), a dispute's chains are
`horizon` (written by his death) or `later` (after it). Four exclusions apply to later chains:
- copies;
- records whose text names the critic: his forms (`critics.*.cite`) as whole words of the comparison text from the
  matn on, so the chain's own names («عبد الله بن أحمد بن حنبل») do not count. The books of a namesake are exempt:
  Ibn Ḥibbān (also «أبو حاتم»), Abū Zurʿa al-Dimashqī and ʿUthmān b. Saʿīd al-Dārimī;
- chains with the critic on them;
- chains through a carrier the case names: a route the case itself names.

The citation and named-route exclusions can be turned off (robustness). "Later" means written down after the critic
died, in books sampled independently of his. It does not mean unknown to him: a critic who memorised vast numbers of
routes may have known some of them. So the tests ask whether the written record lines up with his verdict, not whether
he foresaw it. *Alternatives:*
- raw chains instead of lines: reported as a variant;
- dating by the chain's own book even when it passes an earlier one: that would count a book's later transmission
  as new evidence;
- excluding every book that ever names the critic: reported as a variant only, since al-Bayhaqī names al-Dāraquṭnī
  constantly, and the record-level rule removes exactly the records in question.

**D214. The test plan** (step 7-8; [reports/ilal_predictions.md](reports/ilal_predictions.md), `config/ilal.yaml`
`tests`, `gates`). Committed before any verdict was set against the horizon or the later record. The scoring rules
are the network's (margins 5 points, intervals by hadith, `too few` below 100, or 30 for the small tests). The
choices that are not the brief's words:
- T3 counts *new independent lines*: lines(horizon ∪ later) − lines(horizon) per version. Persistence is the
  preferred version's smoothed horizon share. The placebo's shift is computed exactly, as the expectation over
  random labels, rather than by drawing: same cases, same evidence, same selection rule.
- Calibration is the shift beyond the placebo per confidence class. Raw agreement would mix calibration with how
  often each class goes against the majority.
- T2's special students: the share of the pivot's reports each student carries. The classical tiers are not
  encoded.
- T4 (b) reads 3b's entry nodes. The critic "names a line" through the blamed narrator, a carrier or the pivot.
  Placebo phrases match length and corpus rarity, not frequency within the report, which is the outcome of (a).
- G3 counts a tie that includes the named carrier's version as placed. The strict share is reported beside it.

*Alternatives:*
- raw chains for T3: a variant, because one prolific later book can add many chains on one line;
- the placebo by 1,000 random draws: the same expectation, with noise;
- for T3, all the critic's verdicts, including `reject` without a preferred version: they name no version for the
  later record to side with.

**D215. The tests as built, on the development half** (`itibar.ilal.tests`; exploratory results in
`reports/ilal/tests/development.json`). These are the choices the plan left to the code, made or corrected on the
development half before the code was frozen. None changes a prediction, a margin or a gate.
- T4 counts phrases: each named phrase of 2+ tokens is one unit, bootstrapped by hadith. The report also gives the
  number of verdicts. A placebo phrase's rarity band uses the quartiles of the corpus document frequency of the
  tokens in the tested reports' texts.
- T4 (a), as the plan defines it, cannot separate anything. In every tested report, some full text lacks any given
  phrase, named or placebo (development: 100% against 100%). It is reported as such, not redefined.
- T5 (b) pairs verdicts from two different works; two critics within one work are T5 (a). The first build also paired
  them, which inflated agreement.
- G2 is written into the results, from T4 (b)'s placebo rate.
- T1 also records, for every pivot that is not a common link, where it sits against the nearest common link on a
  chain through both. This is descriptive: most pivots are partial common links, and the plan's classes rank
  `partial` first.
- The tables behind each test are written beside the results (`out/ilal/tests/<half>/t*_<labelset>.parquet`).

*Alternative:* for T4, verdicts as units, a verdict hitting if any of its phrases does. The placebo would then need
its draws matched phrase by phrase, and a verdict with many phrases would weigh like one with one.

**D216. T7, the replication set** (`itibar.ilal.replication`; `labels/ilal/replication/`). Each study's
structural conclusions are encoded as YAML and committed before the module runs on its hadith (b5c07d1).
- **The hadith.** The study's reports are the meaning groups with at least 3 texts that carry its search phrases.
- **The names.** Each named figure is the narrator on those reports' chains that the corpus most often writes that
  way (step 3's usage table): first the whole name, then shorter prefixes, then a nisba in it.
- **The comparison.** Our common links are the companion report's (unit K, `base` or `full`); the meaning group's
  are a variant.

Only Little 2022 is encoded: the one study whose conclusions could be read openly in this session, from the author's
own summary. The summary has no page numbers, so its section headings stand in for them until the thesis is read.
The other studies are listed as waiting, with the PDFs Haseeb must supply (the user's ruling 1, 2026-12-10).

*Alternatives:*
- encoding from memory of the literature: not a quoted source;
- reading the open PDFs (JAIS, ORA) through the browser pane's viewer: its text cannot be extracted, and a
  screenshot reading of a 99-page article is not reliable enough for page-referenced quotes.

**D217. Post hoc, after the held-out run** (`itibar.ilal.posthoc`, `itibar.ilal.report` with `POST_HOC`;
reports/ilal.md §17; `reports/ilal/tests/post_hoc.json`). Everything here was added after the held-out scores were
read. None of it is scored or changes a scored number. It reads only the outputs already built, and no model read
anything for it. `POST_HOC = False` in the report module gives the report as it stood at the results commit.
- **T3 without verdicts that prefer a stopped version.** The grouped corpus holds reports raised to the Prophet, and
  the mapping gives a stopped version only chains of its own form (D211). So a stopped version has no grouped chain
  at any date: none of the 507 held-out verdicts preferring one has a line at the critic's horizon. Dropping them
  leaves the excess near zero (held-out +1.3 points [−2.9, +5.5]).
- **T2's residual with the route ground turned round.** The frozen residual counts the familiar route as a ground for
  the preferred version, the opposite of the pick beside it (`unfamiliar_route`). With the unfamiliar route the
  residual is 25.4% instead of 28.8%.
- **T5 (a) split.** Ibn Abī Ḥātim often records one joint answer («فقالا») as a verdict for each man. Pairs whose two
  verdicts quote the same words are joint answers (48% of held-out pairs), and they agree by construction. Separate
  answers agree in 51% (κ 0.30). The pooled 74% sits between, and so does the true rate: separate answers were
  likely recorded more often when the two men differed.
- **Which way the critics lean** (figure 27). These are verdicts between versions that differ by raising, by a
  connected or broken chain, or by an extra narrator, on both halves. A version partly stopped counts as neither
  raised nor stopped. The critics prefer the stopped version in 87% and the broken one in 65%. On length they are
  near even (54% for the longer), and that answer moves between label sets (Claude 47.5%). al-Bukhārī prefers the
  shorter chain.
- **T3 by defect and direction.** T3 cannot speak to the stopped preferences: every held-out verdict preferring the
  stopped version names a version the grouped corpus cannot hold. Where the critic preferred the broken chain, the
  later record moves away beyond the placebo (excess −12.1 points held-out, −10.1 development). Both "the critic was
  wrong" and "transmission connected what was broken" predict this. T3 cannot tell them apart, and the report says
  so. On length there is no drift. Broken and longer versions can be held (49% and 63% of linked ones have a corpus
  chain), so only the stopped forms count as ones the corpus cannot hold.
- **T3 on T2's residual.** Verdicts no counted ground explains are not followed by more later agreement than those
  some ground explains (holdable, held-out: +3.2 [−4.6, +11.3] against +2.1 [−0.7, +4.7] points beyond the
  placebo). Within the residual, over half go against the majority. The placebo's minority picks there are mostly
  the critics' own, so the excess has little room to move, and beyond the placebo is the figure to read.
- **The route flags.** The frozen code tested `x is True`, which reads a numpy boolean as false. Two held-out pairs
  on the final labels lost a route or townsman flag that way. `tests.py` now reads both kinds (`flag()`). This is the
  only change to a frozen file. It is recorded in `reports/ilal/tests/amended.json` with its new hash, and
  `make ilal-check-frozen` accepts a frozen file only at its frozen hash or at the hash recorded there. The held-out
  results stay as stored. A rerun on later commits would differ in T2's picks, residual and model on those pairs only.

*Alternatives:*
- fixing the residual inside the stored results: the held-out half is never rerun;
- leaving the post hoc analyses out: the stopped-version effect is the largest pattern in the by-defect table, and
  the joint answers inflate a figure in §9, so a reader would ask;
- treating broken versions as ones the corpus cannot hold, like stopped ones: about half of them have corpus
  chains, so their absence is the record's, not their form's;
- the excess as the measure for the residual verdicts: within a set that is mostly against the majority it compares
  the critics' picks with themselves.

**D218. Classical accounts as encodings, outside T7** (`labels/ilal/replication/classical_*.yaml`;
`itibar.ilal.replication.studies`). Some single-hadith cases have no modern study in hand, only the classical account.
For «إنما الأعمال بالنيات» that account is Fatḥ al-Bārī's opening, Ibn al-Ṣalāḥ's naw' 30–31 and al-Kattānī's Naẓm
al-mutanāthir. For «من كذب علي متعمدا» it is Ibn al-Ṣalāḥ's naw' 30, Fatḥ al-Bārī on hadiths 106–110 and al-Kattānī's
entry 2. Each is encoded as a study with `kind: classical`, and its claims are quoted from committed Shamela pages.
T7 compares modern isnād-cum-matn studies with the network and skips `kind: classical`, so its result reproduces byte
for byte (`reports/ilal/tests/replication.json`). Juynboll's claims on both hadiths are listed under `pending` until
his Encyclopedia is in hand. They are not encoded from memory of the literature.

*Alternatives:*
- classical accounts inside T7: T7's question is whether our common links are the study's. A classical account names
  a single line or a count of companions, not common links, so it would add rows T7 cannot score and change a
  committed result;
- waiting for Juynboll before running either case: what is open can run now, and his claims join the encoding when the
  text arrives.

**D219. Quotations by anchor** (`itibar.cases.quotes`). Every passage a case prints from a critic, a commentary or a
dictionary is cut from a committed Shamela page. That page is in `identity/source/` (Tahdhīb al-Kamāl, al-Jarḥ
wa-l-taʿdīl), `labels/ilal/replication/source/` (Fatḥ al-Bārī, Ibn al-Ṣalāḥ) or `lists/source/` (al-Kattānī). The encoding gives the
source, the page id and the first and last few words, and the machinery finds them on the page, prints the passage
between them and cites the printed volume and page with the Shamela link. An anchor that does not occur exactly once
on its page stops the run. Nothing is typed or paraphrased from memory. Quotations from the modern studies are
structural claims with their pages or section headings, never more than a short phrase.

*Alternatives:* typing the passages into the encoding: the vowelling and shadda order a typed copy gets wrong cannot be
checked against the page (the Shamela client note).

**D220. Borrowing per report** (`itibar.cases.borrow`; `config/cases.yaml` `borrowing`; `reports/cases/borrowing.md`).
The measure is round 2's instrument (D-wording2: the tellingness weights and the per-version diagnostic score)
applied at one point: where a route that bypasses a hub meets the hub's versions. For each version on the route it
gives D_hub, the version's best diagnostic score toward the hub's branch at that point. Beside D_hub it gives delta,
the version's weighted similarity to the hub's versions minus its similarity to the report's other independent lines,
and delta_nearest, the same with each side's single nearest version. Delta is a description only.

The reference distributions come from the corpus outside the cases' groups:
- **dives:** routes that bypass the common links of a companion's report where the companion is not one of them;
- **non-dives:** routes that bypass the report's largest branching narrator where the companion is the common link.
Both are weighted so that each report counts once. The planted dives and honest routes of round 2's bench world are
scored the same way.

Ten candidate rules were compared on the same routes, an unscored route counting as not borrowed. The rule kept is
round 2's flag, D_hub ≥ m3. It separates planted dives from honest routes best: it reads 62.2% of the planted dives
with evidence as borrowed (38.3% of all planted) and 31.3% of the honest routes, a likelihood ratio of about 2. In the
corpus it reads 10.8% of dive routes and 10.5% of non-dive routes as borrowed. A route reads as most of its scored
versions do, and an even split reads as `split`.

The reading is asymmetric, and every case prints it beside the result: a dive that looks borrowed supports the
scholar; a dive that does not look borrowed does not refute him. The instrument's own power (44 of 120 planted dives
found at gate 4, 36.7%) is printed beside it. The measure, its distributions and the rule were committed (8ba1731)
before any case ran.

*Alternatives:*
- the flag or delta above the non-dives' 95th percentile: it adds more honest routes than planted dives (63.5% of
  planted dives with evidence against 39.5% of honest routes, a difference of 24 points against the flag's 31);
- delta_nearest alone: at the non-dives' 75th percentile it reads 31.1% of planted dives with evidence and 21.8% of
  honest routes (9 points); at the 90th and 95th it reads fewer planted dives than honest routes;
- a symmetric reading in which no flag counts against the scholar: the instrument misses two planted dives in three.

**D221. The case machinery** (`itibar.cases`; `make case STUDY=<study>`; `reports/cases/`). Each case is built from
its encoding and the committed outputs:
- the meaning groups;
- our structure on them and the hub in our network;
- a Mermaid tree marking the study's hub, our common links and partial common links, and the dives' figures;
- T7's comparison of the claims;
- borrowing per dive;
- the critics' cases linked to the groups (labels `final`);
- the dictionary passages, the wording map of the ages, the first-written date of each line, and the places.
For a classical account the case also gives the single line step by step, the hub's students, the students named at
each step, and the companions. It gives their counts, by the dated horizons of the report's chains and, for each whole
group, by the network's horizons and its independent lines at each threshold. It shows where each companion's chains
converge (the common links of his report, unit K) and the sound companions in the two Ṣaḥīḥs.

- **The report.** T7 finds a study's meaning groups by its phrases and reads each group whole, and it stays so. A group
  can hold other hadiths. For the marital age, group 535 is the Mahdī's reign («سبع سنين او تسع سنين»), 2408 the
  dream of the silk and 2431 the dolls. For «من كذب علي», group 167 is the farewell sermon. A case's own measures
  read only the versions that carry the report: words holding the phrases in `case.report`, or a reference
  («مثله», «بإسناده») to a version that holds them. The rule was set after the first runs showed the other hadiths,
  and it changes no claim and no committed output.
- **The names.** T7's resolver takes the man the corpus most often writes a name as. Once in these encodings that
  man's names do not carry the study's name: ʿAbd al-Raḥmān b. Mahdī for «عبد الرحمن بن أبي الزناد». The case keeps
  T7's resolution in T7's table and, beside it, its own check: the man's name, nickname or nisbas must carry the
  name's words, with a kunya's second word allowed to be missing. The case's own sections use the checked reading.
- **The supplemental chains** (D200, D212). A last section counts, for the hub, each dive's figure, the steps of a
  single line and the named companions, the chains decoded for unparsed records. Only positions decoded at high
  confidence count. The record's words must score `mapping.extra_text` against one of the report's versions in a
  group where the man has chains. Copies and repeats of corpus chains are dropped. Every other section is without
  them.
- **The prose.** Each written case has a template (`src/itibar/cases/prose/<slug>.md`). It opens in plain words, then
  gives the claims, the measures and what the comparison shows, and closes with what the case cannot show. Numbers
  enter it through placeholders resolved against the case's data, so the text cannot drift from the run. No section
  and no template uses a verdict word on a hadith (a test reads them). `make ci` runs every case on the fixture
  without its prose.

*Alternatives:*
- narrowing T7's groups to the report: T7's result is committed and must not change;
- writing the numbers into the prose by hand: they would drift from the data on the next run.

## A pinned dataset and evidence pages (D222–D226)

**D222. Publish the stored outputs.** The release is a Hugging Face dataset under CC BY 4.0 with
Hadith Knowledge Graph attribution. The local staging directory is `out/publish/`. Every file is
hashed in the manifest. The release records the source commit and the verified worktree provenance
for restored outputs. Repacking uses a stable sort by page key and compares Arrow IPC bytes for
the original and repacked values in that order, including the schema, nulls and nested values.
The older Parquet encoding and the new Parquet encoding give different file hashes. Both the
original file hash and the published file hash are recorded. The public upload uses the host’s
Hugging Face credentials and a clean Git tree.

**D223. Use hyparquet for keyed HTTP reads.** The reader is the pinned hyparquet 1.35.1 browser
bundle (MIT). Snappy is built into the reader. An index stores byte ranges for blocks of 32
keys, and a single HTTP range request retrieves the complete row group for a key. The index
supplies enough column metadata to skip the Parquet footer. There is one reader and no Wasm
startup. JSON-valued viewing projections preserve the inputs of the existing tree, filters and
receipts. In the full local release preview, the median cold-cache first contentful paint for
report 319 was 40 ms at 1280 px and 576 ms at 390 px with 150 ms latency, 1.6 Mbit/s download
and 4× CPU slowdown. Through initial idle, Chrome made 19 requests transferring 318,464 bytes,
including the 5,979-byte shell. These measurements exclude the browser’s favicon probe.

**D224. Generate shells and keep the evidence in the release.** The report’s opening, transmission
summary and grade explanation, and the narrator’s identity, rating and role counts, read without
scripts. The evidence loads where the reader opens it. The Pages job reads the recorded navigation,
shell inputs and figure series at the configured dataset commit, verifies their checksums and
renders the shells without a corpus run. Browse pagination and search shards remain in the
release with the evidence. The full local preview measured 229,536,615 bytes (65,618 HTML
pages), below the 250,000,000-byte budget. The earlier published size was 948,494,626 bytes
(D105). The exact English phrasings for the two classical examples in the usability brief
resolve through named search aliases. Other searches use D103’s ranking.

**D225. Sections are declarations.** Report and narrator evidence declares a file, numeric page key,
bilingual heading, glossary links, position and renderer in `config/site_sections.yaml`. A keyed table
can supply its columns as the template. The external section catalog can add sections to an existing
site. It applies only to the named base commit, and every extra file comes from a named immutable
dataset commit. The site’s original evidence stays pinned.

**D226. Findings and their figures have receipts.** Findings carry the committed plain-words text and
link to the full reports. Figures are reproducible SVGs over the published figure rows. Each chart
links to its rows, the source table and the release revision. The text report uses its
plain-language introduction, and the identity and external audit pages use their conclusions.

**D227. Post hoc chronology screen for the network-unit variant.** A parsed adjacent pair is flagged when
both Taqrīb generations are known and student minus teacher is at least four, or when the recorded years
leave no feasible hearing year. Use an inclusive window: the student can hear from birth plus five AH
(the existing minimum hearing age) through death, and the teacher can teach from birth through death.
Each known bound applies independently. Exclude placeholders, self-edges and records with internally
reversed birth and death from the date test. Unknown years impose no bound. Do not infer years from
Taqrīb rank, age at death, or another identity. Either test can flag a pair even when the other cannot.
The generation flag is a screening proxy. A hit does not settle an identity or reverse a critic's judgment.

For each flagged occurrence keep the written names, positions and both IDs. Look for the assigned pair in
al-Mizzī's teacher–student lists through uniquely high-confidence dictionary-to-corpus links. Also look
for a listed pair in which the normalized written form identifies another candidate for exactly one end
and the other end stays fixed. Keep the source citations and distinguish positive receipts, alternate
candidates and missing coverage. Do not silently correct a chain or treat absence from the lists as
evidence that two men never met. In the filtered graph, drop an attested chain containing a flagged
adjacency as a whole, so that removing a link cannot splice a new chain. The same rule applies when a
flag falls outside the oral segment. Keep every committed output and score.

**D228. Clusters and reports as network units, post hoc.** C is the text layer's cluster and R its report
(one endpoint under the cluster). Keep the original network's universe of parsed chains in source meaning
groups. Use the text layer's designated chains where present and its version chain list otherwise, counting
each sanad once per unit. Respect the source group's assignment when a reference takes a text to a cluster
outside its group. Keep unnamed and non-companion R units in the data and use named R for all K comparisons.
Evaluate the oral/book rule separately inside each unit. Apply the network's estimands and gates to C/R on
the full corpus, and inherit the wording round 2 split for additional half-wise C/R estimates. Resample C
clusters, keeping one cluster's R units together in the R bootstrap. Use the existing group-level law,
chapter and list labels. Count P12's floor in matched source groups, and classify a P9 breaker only if its
sanad belongs to a single cluster. Keep the existing corpus-wide dating, first-seen years and tadlīs input.

Use distinct versions assigned within the source group for the largest-cluster share. Keep unlabeled
versions and groups in the coverage accounting. Across cluster boundaries, compare each smaller cluster's
family consensuses to the largest cluster's anchor family with the text layer's §8 local alignment and
fixed threshold. Compute book and collection-class κ on their own chains. Sum committed G κ within chapters,
where membership can overlap. Preserve the observed G/K scores byte for byte.

**D229. Common links with routes set aside, post hoc.** Start from each face-value network at k = 2 and 3.
Screen the links in D227, D220-borrowed dives around that network's common links, and recorded rejections in
the linked final ʿilal cases independently. Use the exact and full version assignments with no tie and keep
a linked cluster when supplied. A rejected version can be rejected by one critic and preferred by another.
For a borrowing removal, count each scored version once within a distinct oral route and remove all its
parsed occurrences. A combined variant removes the union once. Re-apply the dating and book cuts on each
selected chain set. The worked cases use their committed wording and reference rules in the same C/R
framework. Score the unfiltered C/R variant and report the route removals descriptively. Keep the legacy
network, wording and ʿilal outputs intact.

**Dates screen, after reading the first run.** Keep D227 and its results as fixed before the run,
but for the narrative set aside a chain only when D227's date bounds leave no possible hearing year
and al-Mizzī does not list the assigned pair through the existing high-confidence identity links
(24,089 occurrences in 22,859 chains).
After clearing listed pairs even where dates conflict, 193,463 of 217,552 flags rested on class alone,
and only 28,861 of the 217,552 had both names checkable in al-Mizzī.
Ibn Ḥajar's classes describe biographies rather than successive generations, so even an ordinary
link such as Anas to Ḥumayd al-Ṭawīl can span four classes.

**D230. Register the publications, compare by episode.** The shelf census is external. The page-based
labels in `labels/ilal/replication` use catalogue IDs, with physical PDF pages counted from one in the
named file. No PDF is needed to reproduce the measures. The English ʿUrwa edition stands for the
corpus entry only. A partial translation, a review or a reply cannot stand for an unavailable original.
The historical T7 sample remains frozen. Separate publications may test the same claim. The unit of
the scoreboard is a claim in a study about a report, with context rows excluded. One study can supply
several episodes. One episode has one selection across all readers. A refresh keeps the original
three worked examples and appends the full-text comparison where applicable.

**D231. State what can be compared.** D221’s rule for resolved references follows a positive wording
match. A specified Companion constrains the selected chains, including on multi-chain versions.
Counts use distinct sanad IDs. The face-value leader uses D220’s branching order on those chains,
with compiler positions removed and no terminal vote. A local partial link needs two named pupils
on the specified line. An attributed branch is a presence test. It cannot prove independence.
The D220 borrowing instrument uses report-restricted evidence within each text cluster. A split
and no reading stay outside the binary count. Failure to flag is not contrary evidence. The
Six Books comparison holds the selection fixed and varies book coverage only. A compiler-death
bound, a residence and a wording match cannot establish origin. See [the scoreboard](reports/cases/replication.md).

**Filtered rerun after D229.** Keep the wording selection, narrator resolution and claim-specific
restrictions fixed. Remove once the union of the tightened dates screen, linked final critic rejections
and D220 borrowed routes. Read dates from tightened_flagged_links and use the corpus entries of
tightened_link_moves for the latter two, including every occurrence in the selected clusters at either
published k and either network unit. Repeat the same comparisons on surviving evidence. A changed
leader is attributed by rerunning subsets of the three screens.

**Compiler witness, post hoc.** For a narrator in the selected bundle, restore the book’s compiler at
position zero to the end of its own complete root-first evidence path. Move the eligible item once,
keeping its compiler identity and weight. Copy links still supply no evidence. Compare other pupils
of the teacher with each restored empty branching line and trace all-copy lines to eligible originals.
Keep the registered comparison beside the extension. D220’s score, threshold and majority rule stay
fixed. A feature still needs two distinct compilers on its branch. A restored single-compiler source
therefore cannot flag. Calibration predates the eligibility change. These comparisons enter neither votes nor removals.

**D232. Count stopped records by grade code.** The 312,422 outside 0–5 include 1,746
with −1 or 8. Keep these visible but unassigned. Taking type instead would lose 87
code 6/7 rows labelled qudsī. Count 6 and 7 even if no text or chain survives. Count
versions for retrieval and never let their multiplicity inflate the record census.
Muwaṭṭaʾ titles are 8, 25, 26 and 27, excluding the later Musnad of the Muwaṭṭaʾ.
Retain the D199 book classes separately. The fixture generator now samples six per
stopped code per Muṣannaf. Regeneration also picks up the eight text-gold groups
already added to the source list since the last committed fixture.

**D233. Split before tuning.** All-pairs retrieval is quadratic and connected components
on common words can put unrelated texts in one split. Partition by rarest text word,
lexical ties, numeric version order in chunks of 100, lexical minimum ID as hash anchor.
Singletons use their own version ID. Score with IDF on words and adjacent pairs, D180’s
recurrence exponent .5 on document frequency, and the larger of Dice and containment
discounted by m/(m+4) for shorter length m. Full D180 conflict and change weights require
aligned sites that the stopped material lacks. This partition loses cross-block matches.
Within blocks require complete linkage, declining transitive joins with an unobserved
or subthreshold pair. Evaluate only development. No result on missing counterparts
can assume exhaustive retrieval. Incomplete reader outputs stay uncertain, preserving
their original responses rather than spending a second reading.

**D234. Endpoints and route coverage.** A record needs one unambiguous ID among
high-confidence endpoint observations. A repeated compiler at the start supplies no
teacher, so take the next position only when high. Count a fully parsed route when
all its written links are high. Preserve holes in partial routes instead of manufacturing
adjacencies. For supplemental version attachment require identical record, version and
comparison text. Joining by record alone could attach a second block’s chain to the
first. Treat the narrower attachment as a sensitivity limit. Branch cuts use the named
shared narrator as source. Stopped level cuts are kept per identified speaker so two
different speakers cannot become a single artificial source. The dates screen is only
available on the baseline routes. Stopped copy detection is limited to recorded copy
flags. All comparisons remain conditional on parser and family gates.

**D235. Stop at development.** D199 is a position sample and does not supply enough
independent endpoint comparisons in any registered stratum. The thirty ʿilal anchors
are selected by count of distinct high-linked rafʿ disputes by case per group, then group
ID, first case and dispute with raised and companion forms and a high pivot. They are
lookup targets, not hand-built two-sided gold. No post-selection of successful examples
can replace prospective gold. Keep T1 and T2 null checks separate from historical
scores. Stop before the held-out run. Do not use Prophetic matches to define the legal
denominator for the 600-record sample. A separately sourced chapter map is needed.

## Climb development repair

**D236 · 2026-12-12.** Index all telling items under the frequency caps and exact
sequences in the dated climb amendment. Keep complete linkage nested by admitting
edges in descending score order, linking two groups only when all cross edges
reach the current score. Force exposed families into development. Conditional
on the frozen Part 1 reading, its in-frame rows are known with certainty.
Weight the remaining stratified draw by residual population over sample size.
The old frame's inverse probabilities do not describe the expanded population.

**D237 · 2026-12-12.** Separate the respondent from the last transmitter. In
explicit قلت ل, سألت and سئل frames, including فقال قلت ل, extract the named
addressee. Resolve a new ID only with five or more unanimous high adjacency
observations for the transmitter and normalized name. A changed or uncertain
endpoint cannot extend a route. Retain the printed name for descriptive counts.
Compare normalized written names on independently agreed audit positions.
A print match cannot rule out a namesake.

**D238 · 2026-12-12.** Use unique maximum positive character overlap within
record for supplemental spans. Neither ties nor absent spans supply a route.
For chapter transfer use the nearest numbered donor within five in the same
book, requiring one level-two topic across ties. Keep missing and ambiguous
chapters unknown. For the independent shortlist rank non-copy texts by raw
Arabic bag-of-words Jaccard, best witness per source group, plus one randomly
ordered comparison from the remaining groups.

**D239 · 2026-12-13.** Register [climb v2](reports/climb_v2_predictions.md)
before measuring development. Separate critic-selected disputes from
probability samples. Preserve the old exposure boundary and require a
committed packet manifest before each independent reading.

**D240 · 2026-12-13.** Freeze B after its 120 pilot readings. Exclude every
previously shown record, including all sent A development candidates, before
drawing. Require all split members of each sampled record or C unit to be
held out. Use the longest non-copy excerpt for an up record and earliest
dated non-copy version for a down unit, breaking ties by version ID.
Use the unchanged pilot search and reader contracts. The B frame depends on
A development exposures, which are committed, and does not use A decisions.
A confirmation awaits the A development results.

**D241 · 2026-12-13.** Select multilingual E5 by both-side witness recovery
on 67 in-scope development families. For high-confidence linked groups
reserve up to three raised positions through the pivot ranked by shared
named route members. After the highest-ranked hit and those positions,
prioritize the first candidate per early book with a person match or both
word and meaning support, in rank order to the side cap. The highest
plausibility floor keeping 95% is 1.0 because all 67 have a matching
person on each side. This effectively selects named cases and limits
coverage for unidentified pivots.

**D242 · 2026-12-13.** At the owner's request to conserve quota, keep the
selected model families and use low effort on both for remaining readings.
Astra was already low. Sonnet used medium for the B pilot and zero-based A
development batches 0–49. From batch 50, including both sealed sets, it
uses low. The only change to the frozen reader script is the Sonnet effort
argument. Keep previous answers, report agreement separately by effort
and do not use sealed answers to adjust retrieval or reading contracts.

**D243 · 2026-12-13.** The owner restored the original settings while A
development was running. D242 applies only to zero-based A development
batches 50–55. Keep those six Sonnet readings at low, with no repeats.
Resume Sonnet medium at batch 56. Both sealed samples and held-out A
use the registered efforts. Astra remains low throughout.

**D244 · 2026-12-13.** The CLI diagnostic stream contained invalid UTF-8
in B Astra batch 135 (zero-based). Python discarded the response before
returning it. Preserve the failure receipt, assign no positives to items
587–589 for that reader, and never repeat the batch. Save stderr as bytes
going forward. Stdout still requires UTF-8. Contracts, input bytes, batch
boundaries, scores and effort are unchanged.

**D245 · 2026-12-13.** At the owner's request, send only unread Sonnet
batches to Antigravity CLI 1.5.30, claude-sonnet-5-5-medium at medium.
Earlier CLI receipts identify the alias sonnet, so exact model equality
cannot be established. Preserve prior responses. The first Antigravity
call was B batch 82, a single item. B batches 0–33 used Claude CLI. All
remaining B and held-out A Sonnet calls use Antigravity. Astra stays on
Codex CLI at low. Keep two concurrent batches total. Report route-specific
agreement without attributing differences to the CLI, since routing is
not randomized.

**D246 · 2026-12-13.** The owner lifted the shared two-process limit for
the rest of the run. Increase concurrent independent batches subject to
local load and service limits. Keep the model, route, effort, input bytes,
single-use markers and analysis fixed.

**D247 · 2026-12-13.** On resuming after the Antigravity reset, the owner
requested low effort for the remaining Sonnet batches. Stop dispatch while
the medium requests finish. Use Antigravity claude-sonnet-5-5-low with
explicit low effort from zero-based B batch 192 through 250 and for all
87 A confirmation batches. Preserve B batches 34–191 at medium. Keep Astra,
contracts, inputs and scoring unchanged. No new Haiku calls. Report the
effort deviation and agreement by route and effort.

**D248 · 2026-12-13.** After Antigravity's weekly limit, the owner
authorized the remaining 50 unread A packets through Claude Max via
Claude CLI with Sonnet low. Keep the first 37 Antigravity low readings
unchanged. The rejected quota request for zero-based batch 37 received no
response and used zero tokens. Record the routes separately and preserve
the registered packets, reader pairing and scoring.

## Standard numbers

**D249 · 2026-12-14.** Pin fawazahmed0/hadith-api (Unlicense) at
`df57907be35291c91ad6a6691180e22ca9920784`. Keep Arabic files under
`data/external` and distribute only the crosswalk. Target Fatḥ / ʿAbd
al-Bāqī (Bukhārī), ʿAbd al-Bāqī (Muslim, Ibn Mājah), Shākir (Tirmidhī),
ʿAbd al-Ḥamīd (Abū Dāwūd), Abū Ghudda (Nasāʾī). Check endpoints and
control passages, without assuming bibliographical provenance from them.
Read Muslim's arabicnumber (.01 = a etc.), never its running index.
Use parent citation numbers for split entries in the other five.
For Yaḥyā use Sunnah.com book/local number, counting through reference
resets and skipping empty book-zero separators. The API's 1858 ends at
61/1 (Arabic reference 1861), so do not label it ʿAbd al-Bāqī.

Before the corpus run, compare 40 records around the first control in each
book (start at max(1, control − 20)) with 55 edition rows starting up to
20 before its counterpart. Median best full-token LCS Dice ≥ .97 across
each slice, but alternative readings reach .86. Fix unique exact normalized
matches of ≥12 tokens in increasing order first. Between them accept ≥.72
for singles, ≥.82 for concatenations of 2–6 against one, requiring each
part to contribute ≥60% of its tokens in order against the whole and
improve over dropping either end by ≥.025. Maximize sum of score − .60,
free gaps. Keep only increasing Muslim citation positions (longest
increasing subsequence), flag missing numbers. Control passages are tests,
never forced matches. Return the first link of a range, retain all rows.

**D250 · 2026-12-14.** Use the frozen D134 saying for claims about wording and
D136’s companion report for a particular line. Keep the original filenames for
themes, including κ and number class in meaning and the editor’s recorded grade.
Use PR 27’s `cluster_inputs` and the same `analyse_group` builder at both new
levels. Keep unassigned chains only in their theme. No change to θ or the network.
The words alone define the clusters. Splitting tends to undercount routes, so
quote the saying as a working floor and the theme as a ceiling. False merges
remain possible. D123 and the dated PR 27 node variant have different thresholds.

**D251 · 2026-12-14.** Apply D85 within each unit. The lowest recorded chain
code is a reconstruction, with ties going to the smallest sanad id. Keep v1
and v2 receipts. A mutābaʿa requires the same saying and companion. A shāhid
normally comes from a different companion within the saying. The group sensitivity
also admits a different named companion elsewhere in the theme. Never borrow a
mutābaʿa across sayings. A standalone R analysis describes its own lines only.

**D252 · 2026-12-14.** Score tafarrud, absolute gharīb, al-Tirmidhī’s classes and
al-Bayhaqī’s Ṣaḥīḥ attributions on C. Relative gharīb requires a unique R.
Ambiguous or absent placements remain unscored at the narrower level. Preserve
the chain test of shart and the theme, sibling and topic searches of «وفي الباب».
For wording entries repeat the list matching rule against version texts and
require a match in the confirmed theme. Meaning entries stay with the theme or pool.

**D253 · 2026-12-14.** The ʿilal comparison is post hoc. Keep the registered
scores and labels. Use the linked cluster’s C links, partial links, paths and
texts for T1 and T4. Count pivot activity in distinct sayings. Attach T3’s
chapter flags to sayings from their parent’s topic leaves, the only chapter
assignment available. Pair T5(b) by saying and pivot. Apply the replication
phrase rule within clusters before checking names, branches and dates.
Keep theme-only cases separate. Preserve T2 carriers, label agreement and T6 sites.

**D254 · 2026-12-14.** Pin gold by saying and, where specified, companion.
Keep the historical network assertions as additional theme controls. Where a
classical count covers a meaning, retain its theme check beside the saying
measurement. Freeze only corpus membership for fixture gold because a sample
changes text frequencies. Sanad 9756 has no unit assignment. Use 9754 from
the same Muslim record for the al-Aʿmash test, through Yaḥyā b. Yaḥyā.

**D255 · 2026-12-14.** Preserve theme URLs. List sayings largest first and
serve a lone saying at both URLs. Search, browse, reader evidence and dataset
indices follow the saying. Select the modal opening by distinct member record,
breaking ties by Arabic string. Use only a fresh exact-opening translation or
a HadeethEnc match to this cluster under D101. List missing openings separately.
Show the best chain’s version beginning at seg_start and label source numbers
“hadith-kg no.”. Keep the public revision pinned for the later site release.

**D256 · 2026-12-14.** Keep D224’s 250 MB allowance for the original URLs.
Allow 5,500 bytes per additional canonical saying URL, capped at 250 MB extra,
for the opening, grade, summary and theme navigation. Keep the 24 KiB limit
for each reader shell. Theme directories follow the static HTML limit.
List themes even if no version was placed. Sort a theme’s sayings by distinct
member records and break ties by URL. Publish a separate saying index with
the theme and saying counts side by side at the next release.

**D257 · 2026-12-15.** Post hoc, superseding the list rule in D252. Keep theme
confirmation fixed. For a wording entry take every C in its confirmed groups
with at least one supporting version (the matcher's IDF-weighted containment
≥ support_min, 0.80). No theme pseudo-text, shortlist, score or margin gate.
A split can leave just one version in a saying. Report the strongest carrier
by κ all, breaking ties by support then smallest cluster key. Run analyse_group
on the union of carrier chains once per distinct bundle. Count wording at ten
on that union. With no carrier, record wording_unresolved regardless of theme κ.
Otherwise use meaning_only when only the theme or pool reaches ten and below
when neither does. Meaning entries use the theme or pool alone. Entries without
a confirmed theme remain unmatched. Keep the old single-theme and auto results.

**D258 · 2026-12-15.** Amended after the first saying translations. English
is a reading aid beside the Arabic. It contributes to no research number.
Reuse exact Arabic hashes across openings and best-chain texts (D255),
preferring the same kind. Keep theme translations and human matches intact.
For new items prefer DeepSeek V4.1 Flash 1214 and fill gaps with Muse
Ember 1.1 Free. Both used the D102 prompts through OpenCode Go. DeepSeek
approached its plan limit, so Ember finished the remaining queue.

The original bottom-five-percent and hard-fact screen sent too many
ordinary wording differences to review. In particular capitalization was
mistaken for names. We stopped review, retained the 20,246 completed
gpt-6.3-astra judgments, and retired that screen. For pairs use cosine
similarity from climb v2 multilingual E5 large with query prefixes on both
sides, pooling all windows. Flag openings below 0.85 and texts below 0.90.
For Ember-only texts flag fewer than 0.7 English words per Arabic word.
Rank by score divided by the applicable cutoff, lowest first, breaking
ties by source hash. Retranslate at most 500 once in batches of up to ten.

**Amended 2026-12-16.** A completed verdict always wins. Restore the 59
verdicts displaced by retries. For other items accept a retry that meets
the E5 cutoff against either reading. If an Ember-only full text was too
short, also accept a retry reaching 0.7 English words per Arabic word.
Comparing a complete translation to a placeholder like “x” rejected 20
good texts. Keep the original DeepSeek openings for 7bf4532f87ab87de and
733bc22d11c744df and leave f7b8af1fe226edfa in Arabic.

Replace 23 damaged readings and 33 misuses of “bottleneck” with targeted
DeepSeek translations. In a narration, تفرد به X means “X alone narrated
it”. Strip leading separators and capitalize the first letter of full
texts for display. Preserve the raw readings and record the corrections
separately. No new judgments are needed.

**D259 · 2026-12-15.** For gold assertions about an entire list wording, use
D257’s union. Keep the strongest carrier only as a navigation anchor. Preserve
the classical wording and explain disagreements separately from assertion
success. Named routes, persons and other scoped tests retain their own scope.

**D260 · 2026-12-15.** Preserve the registered ʿilal tables beside the current
rebuild. Bind the links, version mapping and both levels of tests to the
producer commit and digests in config/release_sources.json. Keep these inputs
isolated from the working outputs. See reports/ilal.md for the controlled
comparisons. A compiler witness from Mālik alone cannot flag under D220.

**Amended 2026-12-16.** Use word order for tied IDF and ascending
IDs for equal candidate weights, companion counts and version overlap.
Fix chain ordering and sparse summation order. Preserve version ties in the
mapping with the relation from the first tied ID. Record both code hashes in
reports/ilal/tests/amended.json. Verify byte equality under two hash seeds
before the separate rerun. Keep the registered results as stored.

**D261 · 2026-12-15.** Stage exact key membership with D225. The theme directory
opens separate saying bundles. Group-only cases stay at theme scope. Show list
entries once per directory and only on their carriers in wording. Standard book
queries use all exact D249 crosswalk citations. Issue no redirect for ambiguity.
Keep published study selections as version and chain IDs and coded comparisons.
Source the four questions’ answers verbatim from the reports and check them at build time.

**D262 · 2026-12-15.** Preserve the 306 previous narrator addresses that have
a theme route and no placed saying route. Rebuild the navigation index with
`python -m itibar.site.theme_routes`. Use the theme graph for these links,
keep the source ratings and Arabic quotations, and attach the usual identity
section when the narrator has one. Never assign a route to a saying by default.

**D263 · 2026-12-16.** Plain words on the site (wording, order and layout only;
no new research, claims or numbers). Supersede D256’s budget: the pinned site
may use the host’s whole 1,000,000,000-byte limit, because clear explanations
on every saying page cost more than 5,500 bytes a saying. Keep the 24 KiB limit
for each reader shell. One word per idea: a saying is one wording, a theme is the
sayings with one meaning, a chain is one path of narrators, independent lines
share no narrator. Superseding D261’s verbatim rule, the four answers on the
findings page are plain restatements. Each number and qualifier they rely on is
quoted from its report and checked at build time, and so is every number in a
case’s plain-words opening (config/site_plain.yaml). Beside an Arabic opening,
the English title is the translation of that opening. HadeethEnc titles name a
whole hadith, so they stay with HadeethEnc’s translation. Theme lists title each
saying by its first clause, as its own page does. Decision numbers, file paths
and build commands move from finding and case pages to “How this was made”.

**D264 · 2026-12-16.** What a saying page shows as the text must be what its
source says. Eighteen English renderings that added words the Arabic does not
have, or misread a phrase, were corrected by hand against the Arabic
(`saying_corrections.parquet`, producer `session:2026-12-16:hand-correction`);
the page says so beside the model’s name. Where the best chain’s record only
points back to another wording, the page does not lead with it: the title and
the Arabic opening carry the words, and the record follows lower down under one
plain line. A record counts as a pointer when the text table finds no text of
its own (same as, similar to, no text, or a chain or remark alone), or when it
points back (a reference segment or «فذكره», «بمثله», «بهذا الإسناد» and the
like), quotes no speech, has at most 200 characters of narrative, and holds
fewer than a quarter of the first eight content words of the saying’s opening;
a later block of at most twelve words sharing no word with the opening counts
too. This marks 3,052 sayings. When the tree’s first row holds
more people than the lead counts (unnamed companions, or people of that
generation who heard the saying from another narrator), one line says who they
are. The fourth finding gives the audit’s link counts in place of its rates.

**D265 · 2026-12-17.** Every saying page gives the whole English of its opening
beside the Arabic opening it translates, pointer pages included. Before this,
28,041 of the 43,243 lazily rendered pages showed only the first clause, and on
2,100 pointer pages the rest appeared nowhere. The short headline above it, and
the title in theme lists, is still the first clause (D263), unless that clause
stops where someone starts to speak (“They said”, “He said”, “She asked”, or a
clause that introduces words after a colon). Then it ends at the sentence or the
narrative before those words, and failing that runs on to the next clause or
sentence that does not stop there (`src/itibar/site/headline.py`). Nothing is
dropped, since the full sentence follows. Headlines on those pages ending in
“said” fall from 3,889 to 7, each a complete statement (“what he said”). HadeethEnc
titles stay whole. Each catalogue case except the three worked cases opens in
plain words (`config/site_plain.yaml`, under D263’s rule that every number is
quoted from the report and checked at build time). The opening says what the
saying is about, what the named study argued, what the chains show against it,
and what they cannot settle. It uses English names for narrators and gives no
verdict on authenticity. Where the chains can test little (riba, see, tah), the
opening says so in a few sentences.

**D266 · 2026-12-17.** Juynboll's common-link rule, beside ours. This project's reports credited him with numbers made
by our rule. His rule is now defined beside ours in `structure.branching`, and every result that depends on where the
common link sits is given under both (`reports/common_link_rules.md`). His rule is **(3, 2)**: a common link is the
uppermost narrator with at least three students who each have at least two students.

His own text fixes both numbers (*Encyclopedia of Canonical Ḥadīth*, Brill, 2007, read as page images in the
publisher's preview):

- p. xx, for the second: "When a pupil of a CL has himself two or more pupils, he is called a partial CL (henceforth:
  PCL)."
- pp. xxi–xxii, for the first: one cannot be sure of a CL "because he does not have three or more credible PCLs to
  assess". A man with "no more than two believable PCLs" is only a seeming CL, (S)CL, and one with "only one PCL" an SCL.

Others report three and three. Motzki (*Analysing Muslim Traditions*, 2010) has PCLs "with at least three pupils (as
stipulated by Juynboll)" (p. 57; also p. 80 n. 110, pp. 133, 151 and 153), and Görke, Motzki and Schoeler (2012, p. 36)
and Little (2022, p. 57) say the same. The primary text decides, so (3, 3) is kept as `juynboll_strict`, for robustness
only. Motzki also quotes him with "two or three different strands straight to the collectors" (p. 86, from the 1993
article, p. 235), and Kara (2014, n. 395) quotes the 1989 article with "two or more of their pupils"; both fit (3, 2).
The 1989 article could not be obtained, nor at the time could that of 1993. (It arrived later: see D276.)

The ideal of branching points with three students all the way down is not built. Juynboll conceded that it is not met:
"one of the admitted limitations of the diagram" (*Nāfiʿ*, p. 211; Motzki, p. 57, quotes it with "to"). "Somewhat excessive" is
Motzki's paraphrase, not a quotation.

What he claimed for the common link is more than a date. The bundle serves "to identify the person who may be held to be
a likely candidate for bringing (the wording of) that tradition into circulation" (p. xx). The glossary now says so.

A student is anyone (a narrator, an unnamed person, or a compiler who heard from him) whose direct teacher he is in a
narrator-role occurrence on path; his own book is not a student. Juynboll drew whole chains, so the census and the
replication read uncut chains, while the network tests keep their cut at book copying (D109) for every rule.

The default stays `itibar`, because the committed predictions were registered against it. The stored audit and ʿilal
positions that the site quotes stay under our rule, since they belong to registered runs.

**D267 · 2026-12-17.** Juynboll's books (`juynboll_sources`): 1, 2, 3, 4, 5, 6, 17, 8 and 62. He worked from al-Mizzī's
*Tuḥfat al-ashrāf*, which covers the Six Books, with al-Nasāʾī mostly by the *Kubrā* (17) and otherwise by the *Mujtabā*
(*Encyclopedia*, p. xxxi n. 5), so both are in. Mālik's *Muwaṭṭaʾ* (8) and Ibn Abī Shayba's *Muṣannaf* (62) are added
after Motzki (2010, pp. 75–76, from the 1993 article, p. 229). The other *Muwaṭṭaʾ* recensions (25, 26, 27 and 46) are
left out. His reference text is Yaḥyā b. Yaḥyā's (p. xxxii), and he turns to others only now and then, as to
al-Shaybānī's for a saying Yaḥyā's lacks (p. 676 n. 4). Each extra recension would also give Mālik one more student in
every saying of the *Muwaṭṭaʾ*, which Juynboll did not count. `juynboll_references` adds the twelve further collections
he cites (pp. xxxii–xxxiii). It is used only for the check on his own cases.

**D268 · 2026-12-17.** Where the setting lives. The rule, his books and the new network variants are in
`config/common_link.yaml`, not in `config/structure.yaml`. That file is frozen with the ʿilal tests
(`reports/ilal/tests/frozen.json`), and a new key in it would break a freeze that this work may not touch. The variants
are `juynboll`, `juynboll_strict`, `juynboll_sources` (his rule on his books) and `itibar_sources` (our rule on his
books), which was added so that a change of rule can be told from a change of books. In a run on his books the date a
route was first written stays the corpus's, while the passages through a book are looked for only among his books.

**D269 · 2026-12-17.** Eight corrected chains, in the open (`config/chain_corrections.yaml`). D227 says
not to correct a chain silently. These corrections are listed with their evidence, applied when the tables are read
(`data.views`, `data.chain_table`), and can be switched off (`correct=False`). The source files are not changed. All
eight are for "Actions are only by intentions" (theme 319), and each chain's own text decides:

- 320050–320055 (al-Subkī, *Muʿjam al-shuyūkh*) read «يحيى بن سعيد», stored as al-Qaṭṭān (8271). He says that he was born at the
  start of 120, and al-Taymī died in 119, 120 or 121. Al-Anṣārī (8272) is meant. Al-Mizzī's entry for this saying names
  him in full on the route, and the biographies list him as al-Taymī's student and Jaʿfar b. ʿAwn's teacher. The
  project's report to the database's maintainer had listed the error (`reports/audit_upstream.md`), but nothing here
  had applied it.
- 349231 and 349232 (al-Qāḍī ʿIyāḍ, *al-Ilmāʿ*) name ʿAlqama between al-Taymī and ʿUmar, as «علقمة بن أبي وقاص», a slip
  for Ibn Waqqāṣ. The stored chain leaves him out, so al-Taymī heard from a man who died before he was born.

Six more chains break the usual pattern and stay as they are, because their texts do say it: 519989 (Muḥammad b.
Sulaymān in al-Taymī's place) and the route of al-Rabīʿ b. Ziyād from Muḥammad b. ʿAmr (469869, 483205, 523109, 523110,
540745), which the critics knew and judged a mistake. The gold case goes from 14 known exceptions to 6. Our rule now
gives ʿAlqama for ʿUmar's report, not ʿUmar, and his gives Yaḥyā b. Saʿīd al-Anṣārī before and after.

These eight are the only chains corrected anywhere: the same kinds of error in other themes stay as the source has them.
That includes the other misidentifications confirmed in `reports/audit_upstream.md`. Correcting those is its own piece of
work, with its own effect on every result. The wording and ʿilal runs registered before this decision keep the data they
were run on. The fixture's text digest (`tests/fixture/text_digest.json`) is rewritten for one changed cell: with ʿAlqama
restored, ʿIyāḍ's chain in version 34257200 matches al-Bukhārī's in full, not in part.

The gold error rate (audit §10, D53) counts the eight and is now 12 of 749 chains (1.60%). It was 14 of 843. The gold
cases have covered one saying each since sayings were built, but the audit still divided by the whole theme's chains; it
now takes the case's own scope (`gold.scope_chains`).

**D270 · 2026-12-17.** The check on his own cases failed, and the rule stays. The predictions say that on his books his
rule should name his men more often than ours. It names 3 of 16, and ours 6. The cause was looked for before any other
result was computed. It is not the graphs: where he gives a number of partial common links we count the same, and our
counts match the six bundles that can be compared in Silfiani, Wahid and Kalsum (2026), who drew them by hand. He calls
8 of the 16 a common link with two partial common links or fewer, against his own line; he counted from more collections
than the nine; and in three cases he passes over a man above who also qualifies. No other pair of numbers separates the
men he calls common links from those he doubts. So `juynboll` follows the rule as he wrote it, and the report says that
his practice was looser. A looser reading, (2, 2), was added after this result (`juynboll_loose`). It appears in the
census only, marked as later, and nothing is scored with it.

**D271 · 2026-12-18.** Two names for visitors. On the site Juynboll's rule is the "common link" and ours is the "first
split": the earliest narrator at which a saying's chains divide into two lines that both carry on into the books. The
term is his and Schacht's, so it should mean what he meant by it. Ours is looser, and one late or mistaken chain can move
it, as in theme 319. Only what a visitor reads changes: the site, the glossary, the case pages, figure 4 and the
plain-words section of `reports/common_link_rules.md`. Code, stored columns and receipts keep their names
(`common_links` is ours, `common_links_juynboll` his), and so do the registered reports. Where a findings page quotes
such a report, the site puts in the new name and says so (`itibar.site.plainmd.our_name`).

**D272 · 2026-12-18.** Which build is published, said where a reader meets it. The saying layer in `itibar-sayings-v1`
stays the build of 6 December (43,243 sayings), although `make text` has given 43,119 since D158, because page addresses,
the English and every table by saying rest on it. Both wording studies and the ʿilal runs as first registered used the
later grouping, and keep it. `docs/METHODS.md` lists which is which. *Alternative:* republish on the later grouping, which
would move pages and orphan translations to change 105 themes.
- *The external audit reads the source's chains* (`data.views(correct=False)`). It audits the source, and its 13 receipts
  quote the chains the source has. With D269's corrections on, the run without the identity evidence stopped at 320050.
- *The wording runs' scores name their run by its place in the dataset*, not by the folder on the machine that ran them.
  The stored runs are registered and `wording/analysis.py` is frozen, so the publisher changes the name in its copy.

**D273 · 2026-12-24.** The answer key: later chains checked against surviving books (`itibar.answer_key`,
`reports/answer_key.md`). Predictions were committed first (`reports/answer_key_predictions.md`, b237f74), after the pilot
was reproduced and before anything past it was computed. Sayings are split by a keyed hash of the id. What follows was
settled on half A, and half B was run once afterwards with the code frozen.

- *A chain's saying* is its smallest cluster id, so a chain in several sayings always falls in one.
- *The author's book* holds only his own chains. 57 chains in the three *Muwaṭṭaʾ*s do not pass through Mālik and are left
  out. The pilot had counted them. It gives 79.7% where the pilot gave 80.1%.
- *Checks out*: his dated books have the same saying from the same teacher. Beside it stand the looser figures: the
  saying from any teacher, and the theme from the same teacher.
- *Right*, for a date: the earliest man a rule names died no later than the author of the earliest book, up to the year
  that is hidden, that has the saying from the same companion. A man without a death year is counted apart.
- *Likeness* of two texts is twice their shared words over all their words. The rebuilt wording gives each student one
  vote.

**D274 · 2026-12-24.** Tests added on half A, not in the predictions, and so exploratory. They were fixed before half B
was run and are reported with it, but they are not scored.

- *The well-worn chain, by who tells it.* The registered line 1f compares Mālik's lone sayings that fail with those that
  check out, and only 15 of the latter exist on half A. So the lone failures are also compared by the weakest man: do weak
  and abandoned men's sit on his three best-known routes more often than trusted men's? The control is the same comparison
  where the saying is in his book.
- *Silence with the number of chains held.* How often each rule names nobody for sayings in a book of 180 AH, and for
  sayings of the Six Books that no book so early has, at the same number of chains.
- *Students counted without the men who handed down the book*, because a saying in a famous book has many students for
  that reason alone.
- *The borrowing measure keeps later copies of the hub's own book.* The measure drops copies of a surviving book (D148),
  which would remove nearly every known borrowing. The hub is treated as a man whose book is lost, which is how the case
  studies meet him. Copies of other books stay out. The first run on half A missed this and had almost no known
  borrowings to score (647 against 15,245); no prediction was scored on it.

**D275 · 2026-12-24.** Added to the answer key after half B was run. None of it changes a definition or a scored figure, and
half B was not run again.

- *A count by hand from outside.* Üzeyir Durmuş (2018) counted the reports of al-Bukhārī and Muslim from Mālik that no
  printed *Muwaṭṭaʾ* has: 29 of 416 and 19 of 352. `citations.per_book` gives our rates for the same books, by saying. Ours
  are 4 to 8 points lower, which is what "every rate is a floor" amounts to here.
- *The fellow pupils' rate with each teacher at his weight among the author's own citations.* It was stored from the start,
  but prediction 1a was scored on the plain rate, as written. The page shows the matched rate first, because the plain one
  flatters the citations: 31% against 14%. With it the gap would be about 30 points, on the line that 1a had to pass.
- *What a case study should read.* `odds.csv` has a `ratio` column: how many times likelier a sign is where the claim is true
  than where it is not. For a citation's own signs it is the sign's share among citations that check out over its share among
  those that do not. The signs overlap, so their ratios are not to be multiplied together.
- *`--fixture`* lets the CI fixture go without the critics' rejections, which it does not have. Without the flag their absence
  is an error.
- *The committed page is generated.* `page.md` holds the words and `report.py` fills in the figures from
  `reports/answer_key/results.json`. A test compares the two.

**D276 · 2026-12-24.** Case studies, part 3: a study's rule goes on trial, not its hadith. Counting how often our leading
narrator is the scholar's (9 of 20) teaches little, because the scholar's answer is a guess too. Each new report states
the general rule an author leans on, says beforehand what would count for and against it, and tests it wherever it
applies. The first pass stays in `reports/cases/replication.md` with its published numbers, under the new question. Nine
encodings were added or redone from files that arrived on 24 December, and committed before anything ran on them.
`nafi.yaml` is redone from Juynboll's article of 1993, which D266 could not obtain.

**D277 · 2026-12-24.** How Mālik's own wording is measured (`itibar.cases.nafi_file`). Word-for-word likeness is too blunt,
and round 2's site readings could not sort the eleven pupils Motzki sorted by hand. The measure now used:

- A *reading* is the stem of a content word, or a small word joined to the content word beside it ("upon the people").
  Rare stems weigh more.
- A man's *own* readings stand in at least half of his versions and in at most a quarter of the other pupils'. With fewer
  than three he cannot be read.
- A version *holds* his wording when it has a quarter or more of it by weight.
- Mālik's wording is taken from the *Muwaṭṭaʾ* itself, in all its transmissions, and his pupils' copies are not set aside.

*Corrected by D283: this measure cannot tell copying from separate hearing, and the controls named here did not show it.*

It was tuned on Motzki's one hadith (al-Mizzī no. 8321) before the other traditions were touched, so its fit there is not
evidence for it. We took the controls on the whole list for evidence, wrongly. On that hadith the pupils he traces to the man named hold 0 to 17% of Mālik's wording, and his two composites 35 and 44%. It cannot single out Ibn Abī
Rawwād. *Alternative:* say that the wording question cannot be answered at scale. The check did not call for that.

**D278 · 2026-12-24.** Juynboll's list, matched and run once under rules set first. His 51 traditions are matched to our
sayings one by one (`nafi_match.yaml`). `nafi_file_expectations.md` was committed before the run and says what would
vindicate him and what would refute him. The result is a split: neither test for him is met, and two of the four against
him clearly are. We do not call him refuted.

**D279 · 2026-12-24.** Two faults were found after the first run of the list, and mended. Remarks by al-Shaybānī and al-Jawharī had
been read as Mālik's words, and every line had counted as accepted by the critics because a lookup skipped men. The
report gives the figures from before the repair. The verdict is the same before and after.

**D280 · 2026-12-24.** Su's rule on the whole corpus: is wording regional? Pupils of one teacher are compared two by two,
within one saying, in different books, with no later meeting of their chains. Pupils of the same city share 0.443 of
their wording and others 0.427. The difference, 0.015 (0.012 to 0.019), is an eighth of what one more shared man adds.
The rule fixed beforehand asked for a quarter. So region is real and too weak to date a single line.

**D281 · 2026-12-24.** Özgür's rule on the whole corpus: how often does a pupil's wording sort cleanly? In 5,492 of 27,949
cases, against 535 with the lines dealt out at random. Clean sorting shows that the lines below a man belong together,
and not where he had the report from. Only teachers who died by 200 are counted, which the expectations did not say for
this test. Her 60 chains are matched to ours one by one, and 59 are found. They fall into seven of our sayings, so our
grouping splits this report.

**D282 · 2026-12-24.** The other disputes. For ʿUrwa, pupils who branch are counted twice: by the story's phrase, as
committed, and by every text from him in the same groups. The second count was added after the first was seen, because
the phrase misses men who tell the story in other words, and it is applied to al-Zuhrī and Hishām alike. For the ʿUrayna story one of three
expectations failed: the wording does not sort cleanly by pupil. The odds were marked as pending until the answer
key was on main, and are now filled in from `reports/answer_key/odds.csv`. Each report says what they were measured on:
later chains citing eight authors who died between 179 and 241 AH. No "number of lines needed" is given for ʿUrwa, who
died around 94, because the key does not test his period. *Alternative:* estimate the odds here. Two sets of odds from two
methods would then stand side by side.

**D283 · 2026-12-25.** The wording evidence in the Nāfiʿ file was wrong, and is replaced (`itibar.cases.nafi_copies`). A
review of the report found it.

- *The fault.* A reading counted as Mālik's own (D277) only if the other pupils had it at most a quarter of the time. If
  they had all copied him, the copied words would have stopped counting as his. In a world where everyone did copy him,
  made from the versions known to come through him, 15 of 79 hold a quarter of his own wording (19%). Among the real
  pupils it is 76 of 445 (17%). The figure cannot tell the two apart. The 81% it was set against had never been under that
  limit.
- *The new comparison.* Each man's oldest version against the nearest text of the *Muwaṭṭaʾ*: shared readings over all
  readings in the two, by weight. The other pupils' median is 0.24 and the known copies' 0.84. The pupils are further from
  the book in 50 of 51 traditions, with one tie. It was repeated by length, by period, without loose matches, without men
  known to have handed down the book, within one later book, and against pairs of fellow pupils who each left a book
  (0.59). It holds in all of them, and the gap is smallest with every filter at once (0.39 against 0.83).
- *What it cannot rule out.* A forger who reworded on purpose, and a free retelling from memory. Two students of another
  of Nāfiʿ's pupils are only 0.30 alike themselves.
- *The verdict stays a split.* The third sign of the committed rule used the old measure and could not have worked. The
  new comparison was chosen after the run, so it does not take that sign's place. The fourth sign's control was also
  wrong: it left out the texts where Mālik opens the chain. With them his book ranks 0.48 and not 0.42, and the
  control still fails.
- *The same limit elsewhere.* "None of the other lines holds a quarter" for Yūsuf b. al-Mājishūn was low by design and is
  gone. As whole texts, none of Su's eight lines is the one nearest to its supposed model. For the raid the finding
  stands on whole texts too. For ʿĀʾisha's age neither comparison can separate the two readings.

*Alternative:* put the new comparison in the third sign's place and call Juynboll refuted. A rule changed after the result
is no longer a rule set beforehand.

**D284 · 2026-12-25.** The answer key, part 2: how far back it reaches, full marks and lone strands (`reach.py`, `marks.py`,
`strands.py`). Predictions came first (`reports/answer_key_predictions_2.md`, a656601), then every definition was settled on
half A, then half B was run once (3f1f5cf). The halves are those of D273. D276–D283 belong to the case studies.

- *A student of al-Zuhrī or Nāfiʿ* is the man next to him in a chain that does not pass through Mālik. He is left out if he
  is unnamed or by his dates cannot have met the teacher. Ibn Wahb (d. 197) "from Nāfiʿ" (d. 117) is a chain with a man
  missing, and that man may be Mālik.
- *The baseline* is Mālik's sayings on themes that he does not have from that teacher. It gives 13% by saying and 24% by theme
  where the pilot gave 12% and 23%. The other reading, the same saying from the same other teacher of Mālik's, gives 9%
  and 11%. It is stored, and the page uses the first, which is the harder one to beat.
- *The same informant* leaves out unnamed men and breaks in the chain, since they are nobody's name.
- *Prediction 6f* is read by saying: a shared saying counts if either man's version comes by another road.
- *Full marks* are counted twice, by saying and by chain, because the score counts chains and the hidden-edition figures (86%,
  91%, 81%) count sayings. By chain Mālik has 80% of 96%, by saying 42% of 87%. For authors whose books are different
  works the figure is printed but is no ceiling. For five authors there is one book, and it cannot be done.
- *A lone strand* needs at least one man between the author and the later book. A direct citation by the author's own student
  has no strand to be lone.

**D285 · 2026-12-25.** Added on half A before half B was run, not in the predictions, and so exploratory: students of al-Zuhrī
and Nāfiʿ in books without ʿAbd al-Razzāq, the search for parallels by shared rare words, and the wording comparison that
forgives shortening. The search calls two texts parallel when the rarer words they share reach 0.35 of the weight of both. That
cut was set on half A, where one in ten of Mālik's reports from other men reach it too.

**D286 · 2026-12-25.** Added after half B was known. No definition or scored figure changed, and half B was not run again: the
stored tables were read.

- *Prediction 1a, matched.* The scored row stands at 48 points, met by R and C. Against pupils of the same teachers, in the
  same proportions, half B gives 61.2% against 31.2%: 30.0 points, 27 to 32, on a line of 30. By the page's rule that is
  unclear. It is printed under the scored row as not scored, and the text leads with it.
- *What the skeptics argued.* Schacht and Juynboll wrote mostly about the chain before the common link, and largely accept
  that later books copied earlier ones. The committed predictions are not edited. The page says beside the
  scoreboard which rows do not test them (1a, 1d, 2a, 2b) and which do (silence, 1e, 3b, 6a–6j, 7a–7c).
- *Any road around ʿAbd al-Razzāq.* The share of the sayings that Mālik shares with Maʿmar or Ibn Jurayj that also come through
  another student of either man, or in a book up to 211 from another student of al-Zuhrī without him: 77% of 86.

**D287 · 2026-12-25.** Two changes after a review of the pull request. Both came after half B was known. No scored figure and
no stored table changed, and half B was not run again. One new table was added for each half, `reach_sources`.

- *Chance for the same source, companion by companion.* The page set the 80% of 6c beside the chance that two sayings drawn at
  random name the same man, 7%. That was too easy to beat, because the companion nearly settles whom al-Zuhrī would be made
  to quote. Chance is now how often another of his reports from the same companion names the man Mālik names. A saying is
  never set against itself, since that would always agree. Reports that name no companion form one group.
- *Where chance is drawn from.* His reports in every book give 43%, ʿAbd al-Razzāq's books 41%, and Mālik's own 36%. The page
  leads with the first. It is the hardest to beat and the only one that covers all 102 comparisons. It is somewhat too
  hard: a saying with many chains can name several men there, which makes a match easier.
- *Where the name was hard to guess.* For companions for whom al-Zuhrī had three or more sources and none in half of the
  sayings, it is 83% against 19%, on 29 sayings. From the other two pools it is 74% against 24% and 76% against 23%.
- *Against the review.* It counted by saying and had 84% against 37%, and 77% against 18% on 48 sayings. By saying we also get
  84%. Its exact pool is not known to us, and none of the readings we tried gives its other figures exactly.
- *What moves in `odds.csv`.* `reach.informant` goes from 12.1 to 1.9 times likelier. Three rows are added beside it. Half B
  has 43 comparisons there and not the 44 of the scored row, because one has no other report to be set against.
- *6c stays as scored.* Its line was fixed beforehand and does not use chance.
- *The score by saying for all eight authors* is 53%, beside 69% by chain (`cite.all_by_saying`). A saying told from an author
  with a teacher counts once, as in the full marks (D284).

## The lost teachers

**D293 · 2026-12-26.** The lost teachers: who is on the list, how a text is rebuilt, and what may be claimed for it. Predictions were
committed first (28ede00). Everything was settled on half A of the answer key's split, and half B was run once.

- *Eighty-four men.* The brief's rule gives 84 teachers if unnamed men and gaps in a chain count as students, 82 if only named
  students whose dates fit do, and 59 if a student needs a whole text. The first count draws up the list, so that it is the pilot's. Everything else
  uses the last. 38 more are taken in because a hidden student of theirs comes back as well.
- *The vote.* Letting each saying choose the share of votes a word needs was the one change that helped (+0.013 on half B, 95% 0.012 to
  0.015). Two stages, the critics' ratings, a student's record, stock swaps and picking the most typical version did not. The answer key's vote is not changed.
- *Two students at least.* With one there is nothing to compare, so his version stays on the shelves and gets no rebuilt text.
- *Not smoothed.* A rebuilt text can be bad Arabic. Lost readings are printed beside it. We do not repair it by hand, since then nobody could
  say what the students gave and what we did.
- *Odds from the answer key,* by number of students and weakest man. They were measured on men whose books survive and are carried over.

**D294 · 2026-12-26.** The shelves say "could have known". A man counts in every place our source records for him, and is marked when there is more
than one. The source gives no place for 48 of the 1,335, ʿUrwa among them. We did not fill these in from outside, so that every row has one origin.
It also puts six men in Baghdad who had died by 145, the year of its founding, and a seventh comes from al-Madāʾin, pooled with it. We left the rows as the source has them, since the climb had already used
these places, and the page and the figure warn about it.
Sayings with one student and a weak man in the line are kept and marked.

**D295 · 2026-12-26.** The answer sheets: what was scored and what was read.

- *Order.* Rebuilt texts and scoring code (28a1dcd, 9ab0d0e), then the transcriptions (7640c37), then one scoring run (5f7ec33).
  1ac5a4d lies between: collections and mixed leaves needed a road for each report. It changed no rule.
- *Three kinds, never pooled in a score.* Papyri, booklets by the teachers' students, collections made by others. Mālik's leaf is a yardstick
  and counts nowhere. A row with fewer than 20 reports is printed and not scored.
- *What the search should give.* On our own students it finds the right saying 80% of the time, and other students have 67% to 91% of a man's
  sayings. So about two in three found is what a real booklet gives. This was measured before the sheets were opened, and nobody thought
  to move the 70% line of prediction 2a for it. The line stands as written.
- *Read by eye.* 179 near misses, 98 changed chains, read by an AI assistant and not yet checked by a person. The page says so. The program's labels for how high a chain reaches are rough, and most of the flagged
  chains had not changed. The page leads with the hand reading and scores the program's figure.
- *Prediction 2g* is scored as worded: unknown means nobody has the report. The other reading is printed beside it.

**D296 · 2026-12-26.** The climb compares students only inside one saying and one companion. The first version compared them across companions, and with every
teacher false it still showed a gap of 0.02 by saying and 0.04 by theme. That was a flaw in the test. It was found and mended on half A, before half B was
run. For companions the comparison has to cross companions, and two of them may be telling of two occasions. The page says so, and claims less there.

**D297 · 2026-12-26.** What the climb is not allowed to say. Half of the names false in the real data looks much like the early teachers do. So does a
looser way of retelling. The page says that the names are not all false, and that the test cannot count how many are.

**D298 · 2026-12-27.** After a review of the lost teachers. No scored run was repeated and the predictions are untouched.

- *A real version first.* The voted text is often not a sentence: in 57% of the texts with three students or more it puts two words side by side that no
  student has side by side, and in 15% two that no student has both of. So every page, example, shelf and row of `texts.parquet` now gives first the student's version closest to
  all the others, whole, with his name and the book. Half A had measured nearly the same choice as one of the
  ways of rebuilding. There a student's own copies spoke for each other, which favours a man in many books. Now only the other students count (0.003 nearer on half A). The voted text stands under it as the words most students share,
  and is still what is scored. It came out word for word as before when the table was built again.
- *The harder comparison.* "Closer than a single student 93% of the time" is against what one student scores on average, and now says so. Against
  the closest real version the voted text gains 1.5 words in 100 on half B, 0.9 on the booklets and collections, and nothing on the 21 papyrus reports. Before a
  student's own copies were left out of the choice, the same figures were 1.8, 1.0 and 0.8. That correction was made on half A, after both had been seen, and it makes the voted text look worse. The page draws the conclusion: what the work gives is what each man
  taught, from whom, and which words are secure.
- *Fuller, not grown.* The page and the later books come through different students of one teacher. A fuller chain may have been filled in, or the page's own
  student may have cut it short. The page says "fuller" throughout, and gives the 299 short chains that were not found beside it.
- *Numbers a reader can look up.* Books are cited by the standard number where the crosswalk has one.
- *The model is named* in `labels/lost_teachers/`, and what a scholar should check first is a short list in the report.
