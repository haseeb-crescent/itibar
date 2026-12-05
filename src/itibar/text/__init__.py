"""The text layer (bucket 3a, docs/prompts/text-layer.md): every recorded text as a clean version tied to the right
chain, grouped into sayings, lined up into sites, and labelled.

Modules, in pipeline order:

  normalize   the two layers of a text: raw tokens with offsets into `hadiths.nass`, and the comparison form
  segment     what each token of a text is: formula, frame, quoted words, insertion, doubt, compiler note
  versions    one row per version: its text, kind, attribution, reference target and book-copy link
  morph       roots and lemmas from CAMeL Tools' open MSA database (pinned, sha256-checked)
  units       text clusters (same saying, from text alone) and reports (cluster x companion)
  align       one table of sites per cluster: readings, shared-reading ids and coverage per version
  classify    the deterministic class of every difference
  labels      the meaning-label contract (labels/), any producer
  report      reports/text.md

Nothing here compares wording with chain structure (the brief's no-peeking rule): chains enter only to say
which chain a text belongs to, and the companion enters only to split clusters into reports."""
