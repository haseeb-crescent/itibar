# English on saying pages

The Arabic is authoritative. English helps readers follow it. No calculation
uses the translations. D258 records the change from the original paired
review to the release procedure below.

## Selection and collection

Run with the reader’s ITIBAR_OUT_DIR and ITIBAR_PARQUET_DIR. Use
`make translate-status` to count page occurrences. To inspect distinct
jobs, run `uv run python -m itibar.translate pending --sayings --out out/jobs`.
Only the nonempty D255 best-chain version is eligible. Exact Arabic hashes
reuse existing English, with same-kind readings preferred. A new source
appearing in both kinds gets a single opening job. HadeethEnc titles keep
precedence and human texts keep their attribution.

`make translate-sayings` uses an authenticated OpenCode Go CLI. It checks
the Go catalog, sends the same D102 prompt, glossary and inputs through
a tool-free translation agent, and checks each exported provider and model.
The ignored .ci-out/saying-english directory holds readings.db and the local
agent configurations. Set workers.json there to adjust parallelism between
calls. Setting a model to zero parks its queue. Creating a file named
`pause` ends collection after active calls finish. Preserve the databases
outside .ci-out before cleaning the checkout.

## Release procedure

The first pass ran DeepSeek V4.1 Flash 1214 and Muse Ember 1.1 Free.
As the Go allowance ran low, Ember finished alone. The original name and
number rules flagged many harmless differences. We retired the rules and
stopped automated judging. The import reads the completed verdicts.db
archive and cannot start a new judge.

Run `uv run python -m itibar.translate import-sayings --retry ember` with
the climb v2 E5 weights available locally. The default work directory is
.ci-out/saying-english. Use `--work` for a restored checkpoint. The command
checks the free route before requesting new work. It uses cached repairs
when available. Omitting `--retry` permits only a local import.

1. Prefer DeepSeek, fall back to Ember, then honor any saved verdict.
2. Compute E5 cosine similarity for pairs at nice 19. For long readings,
   combine normalized window vectors weighted by token count. Flag
   openings below 0.85 and texts below 0.90. For texts with Ember alone,
   flag English-to-Arabic whitespace word ratios below 0.70.
3. Divide each score by its threshold and take the lowest 500 failing
   items at most. The remaining items keep the selection from step 1.
   Request a fresh translation in groups of ten within each kind.
4. Keep every finished verdict, even when a retry passed. This restored
   59 displaced decisions. Otherwise accept a retry if it passes E5
   against either reading. For a text flagged for length, also accept
   a retry at or above 0.70 words per source word. This recovered 20
   texts whose first answers were often just “x”.
5. Keep DeepSeek’s original openings for `7bf4532f87ab87de` and
   `733bc22d11c744df`. Leave `f7b8af1fe226edfa` in Arabic.
6. A separate DeepSeek pass covered 23 full texts with residual Arabic,
   Korean or damaged characters and 33 uses of “bottleneck” (32 texts
   and one opening). Six batches of up to ten used the text prompt with
   the glossary entry for تفرد به X changed to “X alone narrated it”.
   For display, remove leading separators and capitalize the first
   letter of full texts. Keep paired quotes and parentheses intact.

To replay the amended selection locally, run
`uv run python -m itibar.translate import-sayings --reselect --work PATH`
with the archived verdicts.db in PATH. This checks the archived decisions
against the agreement file and uses the saved readings and corrections.
No translation or review calls are made.

## Receipts

The reader uses saying_opening.parquet and saying_text.parquet. Each
contains the actual producer, model, prompt hash and Arabic source hash.
The separate saying_deepseek.parquet, saying_ember.parquet and
saying_retries.parquet retain the alternative readings.
saying_corrections.parquet holds the 56 targeted translations and 18 corrections
made by hand against the Arabic (producer `session:2026-12-16:hand-correction`,
D264): each cuts words the Arabic does not have or fixes a misread phrase, and
keeps the model of the reading it corrects. agreement.parquet
holds the original similarity or word ratio, flag, retry selection, best
retry similarity, historical verdict and final model. A null final model
means English was withheld. checks.parquet retains prior decisions and
unsure.jsonl lists uncertainties and omissions. The model label refers to
the reading shown, including any previously corrected text.
