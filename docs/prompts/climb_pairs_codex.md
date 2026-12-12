# Independent pair reading prompt

Read `labels/climb/contract.md`. For each provided pair, inspect only the two Arabic texts. Return JSON Lines with `pair_id`, `same_text`, `inclusive`, `uncertainty`, and `rationale`, exactly one object for each pair. Do not use chain, identifiers, scores, or attribution levels as evidence. Mark uncertainty explicitly when the text does not settle the comparison. Do not use tools or outside information.
