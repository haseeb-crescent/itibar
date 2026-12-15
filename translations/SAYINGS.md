# English readings for sayings (D258)

Run from a checkout pointed at the same parquet and output directories as
the reader. The Go commands do not modify the research outputs.

1. Run `make translate-status` for page counts. To inspect the distinct
   jobs run `uv run python -m itibar.translate pending --sayings --out out/jobs`.
   The opening queue is checked against current pages. Texts come directly
   from the reader’s best-chain representatives. Missing selections and
   empty Arabic have no full text to translate. A new source shared across
   pages gets one job. Reuse counts include repeat occurrences.
2. With the OpenCode CLI signed into Go, run `make translate-sayings`.
   This checks both releases with `opencode models opencode-go`. The local
   translation agent denies all tools. Every `opencode run --format json`
   session is checked against `opencode export` for provider and model.
   Both models use the same prompt, glossary and source rows. Allow up
   to 12 DeepSeek and six Ember turns at a time. Group at most 50 openings or
   20 texts per turn, splitting long batches at 12,000 Arabic characters.
   The optional local workers.json in the work directory maps the two model
   IDs to active turn limits. Changes take effect between calls.
   Completed batches survive interruption in the ignored work directory
   `.ci-out/saying-english`. A served model mismatch or access request
   stops collection. Resolve it before resuming.
3. During collection, `uv run python -m itibar.translate review-sayings --early`
   may adjudicate hard flags among completed pairs. Verdicts are cached by
   both readings, the Arabic source, the referee model and the instructions.
   Run `make review-sayings` with Codex signed in and the climb v2 E5
   model available locally. This requires a complete pair for every job.
   It runs E5 at nice 19 in a separate torch environment and caches
   referee batches by input hash. Name matching is a transliteration and
   capitalization heuristic. The flag union replaces the sample pass.
4. Run `make translate-status` again. Check the reader with a new local
   preview before release. No command above publishes the site or dataset.

The reader uses `saying_opening.parquet` and `saying_text.parquet`, keyed
by exact Arabic source hash. Existing theme files remain independent.
The two raw readings are `saying_deepseek.parquet` and
`saying_ember.parquet`. In `agreement.parquet` a null verdict means
unflagged. Other verdicts are deepseek, ember or fixed. In the existing
checks schema the problem field starts with that choice, and fixed
indicates a change to the primary reading. Unresolved concerns go to
`unsure.jsonl`. HadeethEnc credit and matching remain separate.
