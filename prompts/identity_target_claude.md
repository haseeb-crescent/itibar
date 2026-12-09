# Independently judge the target chains

Run `make identity` and `make identity-target`. Read
`out/identity/target_candidates.jsonl` in the order given. For each of the five
strata, stop when you have admitted 60 records. Read the Arabic before checking
any parser predictions or Codex judgments. Exclude a purely Prophetic report
as `prophetic_only` and record the written formula and reason. Admit any other
eligible record as `target`, including a bare saying with no written chain.
Keep all exclusions before the 60th admitted record.

Transcribe the written chain or chains in compiler-to-speaker order. Record
written switches and shared suffixes. Distinguish the speaker from a named
person in the report's text. In addition to the written form, compare the
candidate's lineage, teacher and student lists, era, and city. Use
`out/identity/entries.parquet`, `names.parquet`, `teachers_students.parquet`,
`links.parquet` and `cards.parquet`. Verify the original cited page when a
parsed identity card leaves doubt. State separately where an identity is clear
in a dictionary but no corpus ID can be justified. A person can be settled
even when an abbreviated written name has several possible expansions.

Use these statuses for positions.

- `settled` means one identity and a supported corpus narrator ID.
- `classical_only` means one classical identity and no supported corpus ID.
- `ambiguous` means two or more candidates remain after contextual review.
- `ungradable` means the written person or evidence is missing.

Write one JSON Lines row per considered record to
`out/identity/target_claude.jsonl`. Record the exact original name span, the
citation and reason for each position, and the competing entry IDs where
applicable. An empty `routes` array for a bare saying needs a reason.

```json
{"id":1234,"eligibility":"target","reason":"…","routes":[[{"written":"…","rawi_id":null,"entry_id":"…","status":"ambiguous","candidates":["…","…"],"citation":"…","reason":"…"}]]}
```

Use a null `rawi_id` for statuses other than `settled`. Retain the speaker as the
last position of each route and put a written break in the record's reason.
