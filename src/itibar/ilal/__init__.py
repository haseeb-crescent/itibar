"""The critics' case files (the books of ʿilal) as an answer key (DECISIONS D185 onwards).

Modules, in the order of the brief (docs/prompts/ilal.md):
- `sources`: the four works, their Shamela ids and editions, and the fetcher (`make ilal-fetch`);
- `split`: the development and held-out halves, by a keyed hash with the committed seed;
- `text`: the skeleton on which quotes are found, and the snapping of a quote to the case's own slice;
- `segment`: the deterministic split of each work into cases, with each case's page;
- `words`: the verdict words and their confidence classes, read from config/ilal.yaml;
- `labels`: the label contract's gate, pending exports, imports, the gold set, adjudication and agreement.
"""
