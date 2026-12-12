# Climb pair labels

Each record contains two Arabic source texts and anonymous identifiers. Judge the text alone, without external sources or the chain. `same_text` is true when the two passages express the same identifiable report, including closely matching variants and a clearly identifiable excerpt. `inclusive` is true for `same_text` or a clearly shared substantive legal ruling, even if the wording or report differs. A shared topic alone is not a shared ruling. Mere common subject, formula, or generic wording does not suffice. If evidence is insufficient, set both booleans false and `uncertainty` to true; this is not an assertion that they are different. Always set `inclusive` true if `same_text` is true.

Return one JSON object per input pair with exactly `pair_id`, `same_text` (boolean), `inclusive` (boolean), `uncertainty` (boolean), and a short `rationale`. Return each pair exactly once. Do not use identifiers, scores, levels, transmission chains, or outside knowledge as evidence.
Read your batch of the 1,200 pairs once. Return only JSON Lines, without fences. Keep reasons under ten words.
