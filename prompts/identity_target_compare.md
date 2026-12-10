# Compare the independent target-gold readings

Use a fresh session after the independent Codex and Claude files are available
at `identity/judgments/target_codex.jsonl` and `out/identity/target_claude.jsonl`.
Read D199 and the sample frame in `out/identity/target_candidates.jsonl`.
Reconcile eligibility in sample rank order within each stratum. Keep an
exclusion ledger and fill each stratum to 60 admitted records without seeing
the parser predictions. Preserve both independent readings.

Compare the written chain boundaries, route switches, position spans and
speaker before judging narrator identity. Read both proposed identities
against the original Arabic and the cited biographies. Require the right
teacher and student orientation. Use date and city when available. Confirm
a short name if the surrounding evidence leaves one identity. Record the
evidence for each surviving candidate in a genuinely ambiguous position.
Record missing evidence and classical people without a corpus link explicitly.
A shared guess does not qualify as a settled identity.

Write the adjudicated file as `out/identity/target_adjudicated.jsonl` using the
independent pass format, with a reason for each changed reading. Report
eligibility agreement, route and position agreement, speaker agreement,
adjudication counts, ungradable positions and prediction coverage. Only after
adjudication, score the existing predictions and the baseline. Report
high-confidence link precision and speaker precision against the registered
95% and 97% bars, with per-position precision and recall for both conditions.
Leave the corpus narrator table and committed analyses unchanged.
