# Independent review of Itibar

Read each packet listed in `out/review/manifest.jsonl` after `make review-packets`. Treat the Arabic, the
candidate matches, and computed results as evidence to inspect. Work from the
packets and their cited sources. Preserve each packet ID. Submit a JSON Lines
file with exactly one object per packet in manifest order. Quote the original
Arabic when it settles a reading or identity. Quote an exact numeric or
structural field when checking a calculation. Each quote needs an evidence
location such as a packet field, source page, record ID, chain ID or node ID.
Identify narrators from the written name together with their teachers, students,
era and city. Prefer a cited classical relationship over name frequency. Read
each identity card and compare the relevant neighbors in their correct direction.
Quote the evidence that distinguishes the chosen person from the alternatives.
Use `unclear` for an identity only when at least two plausible candidates survive
the evidence. Name each surviving candidate and the evidence that would separate
them. Use `ungradable` when a necessary biography, passage or written name is
missing. An ambiguous short form can be settled by its chain context.

## Classical list, mudallis and conditional rule packets

Read the proposed match and competing candidates. A list entry may point to one
report, several genuinely relevant reports, or no corresponding report. The
source's wording, narrative and named companions take priority over a text
similarity rank. A mudallis match needs a biographically supported identity
and the tier the entry gives. A conditional ruling needs the original passage,
the narrator, the exact condition, the direction of the effect and any required
teacher or student IDs. An entry saying a narrator changed late supplies no
student's hearing date by itself.

One line per packet, using the actual fields from its CSV as `proposed`:

```json
{"kind":"list","item_id":"kattani-3","verdict":"correct|incorrect|unclear|ungradable","proposed":{"group_ids":[]},"evidence":[{"location":"classical_evidence.wording","quote":"…"}],"reason":"…"}
{"kind":"mudallis","item_id":"1","verdict":"correct|incorrect|unclear|ungradable","proposed":{"rawi_id":null,"tier":1},"evidence":[{"location":"classical_evidence","quote":"…"}],"reason":"…"}
{"kind":"conditional","item_id":"14:ikhtilat_after:1","verdict":"correct|incorrect|unclear|ungradable","proposed":{"rawi_id":14,"kind":"ikhtilat_after","condition_ids":[],"region":null,"effect":"defect:light","observable":true},"evidence":[{"location":"classical_evidence.quote","quote":"…"}],"reason":"…"}
```

Use an empty proposed group list or null narrator only when there is evidence
for absence. Use `proposed: null` if the answer is unclear. If the current
candidate is incorrect but a correction is supported, give that correction.
Topic and cross-reference entries are listed in `out/topic_outcomes.jsonl` and
are outside the wording review. Judge the orthography-normalized wording against
the original source quotations. In conditional packets, quote the actual
before/after or place/teacher criterion and verify the resolved students against
the cards. Preserve disagreement between classical witnesses.

## End-to-end reports

Judge each step independently and include a quote, its location and the reason
for the judgment. The sample is stratified by collection kind, size and era.
The raw and text-attribution steps concern the representative record in the
packet. Bundle and network checks apply to the whole group.

1. `raw_record` — Check the edition/record identity, fields and Arabic text.
2. `chains` — Read the written transmission formulas, switches and narrator spans against the source routes.
3. `narrators` — Check each written name with adjacent teachers and students and the identity card. Record explicit anonymity and genuine homonyms.
4. `bundle` — Verify ordered route membership, compiler roles and edge provenance in the merged graph.
5. `network_measures` — Verify κ, cut vertices and common link from the graph and its receipts. Apply the path and compiler rules in DECISIONS.md.
6. `text_attribution` — Check the text spans and the D132 designation, single-chain or meeting-narrator rule. Check that the evidence is carried only as far down the chains as the rule allows.
7. `node_verdict` — Check the 3b node computation and its status from the available evidence. For statistical declarations use the relevant half's test and adjustment, with the committed definitions in the 3b report. Replay the cited node when its input is included. Record an absent or untestable computation as `ungradable`.

```json
{"kind":"trace","item_id":"319","steps":{"raw_record":{"verdict":"correct|incorrect|unclear|ungradable","location":"raw_record.nass","quote":"…","reason":"…"},"chains":{"verdict":"…","location":"…","quote":"…","reason":"…"},"narrators":{"verdict":"…","location":"…","quote":"…","reason":"…"},"bundle":{"verdict":"…","location":"…","quote":"…","reason":"…"},"network_measures":{"verdict":"…","location":"…","quote":"…","reason":"…"},"text_attribution":{"verdict":"…","location":"…","quote":"…","reason":"…"},"node_verdict":{"verdict":"…","location":"…","quote":"…","reason":"…"}}}
```

Read the packets before looking at another family's judgments. Save this
pass as `out/review/judgments_claude.jsonl`. Leave the confirmation lists
and committed result files untouched during the independent pass.
