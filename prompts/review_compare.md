# Adjudicate the two Itibar review passes

Use a fresh session after both independent passes are complete. Read the
packet manifest and the two JSON Lines files
`audit/review/judgments_codex.jsonl` and `audit/review/judgments_claude.jsonl`.
Verify that each pass has exactly one row for every manifest item and all
seven step keys on every trace. If a row is missing or malformed, log it as
pending. Preserve the independent answers verbatim.

Check both the verdict and the proposed mapping or rule. For a disagreement
read the cited evidence and the packet. Check that each quote is attested and
that the evidence actually distinguishes the competing answers. Do the same
when the families agree but the evidence is insufficient. Keep unresolved
items with Haseeb. A tie, a shared guess and two unclear verdicts do not
authorize a row. Record each trace step independently.

Save `audit/review/adjudication.jsonl`. Each adjudication contains
`kind`, `item_id`, `step` (null on list items), `codex_verdict`,
`claude_verdict`, `final_verdict`, `status`, `proposed`, `quote`,
`evidence_location`, and `reason`. Use `two_family` only for a decision
supported on the evidence after both passes are available. Use
`needs_review` on everything pending and retain the open question for Haseeb.

Apply supported list mappings, mudallis tiers and conditional rulings to
their respective confirmation CSVs. Set both `status` and `confirmed_by`
to `two_family` and link the decision in `note`. For multiple supported
groups, write one row per group ID using the same list and entry. Preserve
human confirmations. Use a blank group or narrator ID only when adjudication
documents evidence of absence. A rejected or unresolved conditional
proposal stays out of the active rules. Keep trace adjudications in the
adjudication file.

Before applying the changes, record the active counts and the mutawātir list
bins with the committed corpus and configuration. Repeat after applying the
supported rows. If narrator rule changes affect derived grades, use
isolated scratch output directories and compare before and after on the same
inputs. Report the denominators, pending counts and changed groups. Leave
the committed network and 3b results untouched. Do not revise either
independent pass. Do not publish or send anything externally.
