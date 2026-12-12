# Independent pair reading prompt

Read `labels/climb/contract.md`. For each provided pair, inspect only the two Arabic texts. Return JSON Lines with `pair_id`, `same_text`, `inclusive`, `uncertainty`, and `rationale`, exactly one object for each pair. Do not use chain, identifiers, scores, or attribution levels as evidence. Mark uncertainty explicitly when the text does not settle the comparison. Do not use tools or outside information.

The packet is the standard output of `python -m itibar.climb.agreement`. Prepare it in a separate step. Give the reader just the contract and those rows. Do not expose the sampling frame, the other labels, or this study’s results. Read all 800 once, preserving the IDs. Save the returned JSONL separately. The analysis command `python -m itibar.climb.agreement --returned PATH` checks coverage and reports raw four-way agreement and Cohen’s κ including uncertainty, with Sonnet rows and Codex columns.
