# Reading the development files

The CSV inventories and the five traces are committed. Rebuild the larger tables under
`ITIBAR_OUT_DIR/climb` with `make climb`. These are research candidates. The gates in
[the report](../climb.md) apply to any use.

* `records.parquet` has one row per source ID. `code` is matn_no. All book, century and
  genre shares use all records as denominator. Speaker shares run across books within
  code and speaker. See [the early book IDs](../climb.md#1-what-the-books-contain).
* `pairs/candidates.parquet` contains both split assignments for reproducible blocking.
  Only the development sample goes to the reader. The inclusive threshold is never
  used to merge a textual family.
* `pairs/calibration.json` scores each threshold on the development sample. The dataset
  has the copy rebuilt on 18 December 2026. It differs from the original,
  [labels/climb/calibration.json](../../labels/climb/calibration.json), only in the two
  entries at .60, because of a rounding fix made on 12 December. The selected
  thresholds are the same.
* `development/0.75/` and `development/0.80/` contain separate partitions. Family IDs
  are minimum numeric member IDs within a partition. Join thresholds by version.
  `members` includes singletons. `multi` retains families spanning levels after copy
  exclusion and keeps the copy flag for tracing. `families` has one row per family
  and level, first book and route bounds, cluster IDs and observed speakers.
  These tables were rebuilt on 18 December 2026 with the eight chains corrected in
  D269. Only rows that use six of those chains changed, and no selected threshold, gate,
  control or result did. [The report](../climb.md) gives the same numbers as at
  [4ab188b](https://github.com/haseeb-crescent/itibar/blob/4ab188b/reports/climb.md).
* `routes` preserves version and chain IDs. Nulls are unresolved. Only complete
  paths with a named endpoint enter stopped cuts. `positions` gives recorded residence
  and rank. `ledger` gives the cross-level pair and shared ID with habits and grade.
  Its simple flow counts are diagnostic. Use `cuts` for network κ, with null pivot for
  level cuts and a named pivot for branch cuts. P uses only the member sanads. The
  speaker column is null on P. `carriers` lists the student adjacent to each pivot.
  Screened κ is absent without a baseline dates screen or surviving route.
* `chapters` and `law` come from the Prophetic witnesses. No P witness means no
  inherited topic. `critics` uses a high link on the exact Prophetic version. It
  preserves disputes, preferred and rejected version labels, and the critic’s words.
  `tests/controls-*.json` holds only negative controls.
* `profiles_with.csv` and `profiles_without.csv` use development records and the
  500-record floor in each condition. P, C and S are counts, sent counts explicit
  irsāl markers, self_attributed counts endpoint matches, and supported counts
  distinct teacher IDs linked by both high dictionary projections.
* `coverage.csv` restricts lower witnesses by book and stratum. Prophetic witnesses
  may come from any book. The copies-on rows are sensitivity counts only.
  `disputes.csv` counts linked family–case–dispute combinations with aligned,
  complete and assigned routes before horizon exclusions. These counts cannot
  measure critic agreement or the fraction of raisings discussed.

## Second development run

The original paths above remain the Part 1 archive. With its shared inputs present,
run `make climb-repair` from this worktree with the same two ITIBAR directory
variables. This requires a C++17 compiler. It rebuilds the chapter, audit and
source packets, verifies the frozen reader results and gold panel, and reproduces
the second development gate. It never invokes a reader. The separate once-only
batch launcher refuses to repeat any batch with a marker or a receipt.

* `out/climb/repair/chapters.parquet` stores the nearest donor, distance and
  nullable assignment. `alignment.parquet` maps main versions to supplemental
  spans. `dialogues.parquet` uses the record split for audit and profile.
  `family_dialogues.parquet` applies the same rule on family development IDs.
* `items.bin`, `edges.bin` and `merges.bin` are native intermediate files.
  The latter two contain pairs of 32-bit row offsets into `docs.parquet` followed
  by the double-precision score. Only the label-free text pass crosses the split.
  `split.parquet` fixes the anchor of every usable version before tuning.
  `development.parquet` keeps edges with both endpoints in development.
  The decimal subdirectories contain the two development ledgers. Their `routes` were
  also rebuilt on 18 December 2026, with the same six chains changed and no result.
* [Receipts](../../labels/climb/repair/) use packet IDs for audit, chapter,
  shortlist and source judgments, and version pairs for calibration.
  The raw JSONL files ending in three digits wrap a batch response with its
  ordered IDs, requested model, reasoning effort and process status.
  `source_keys` identifies the disputes and page examples. `gold` is the
  frozen panel. `gold_reserve` never enters the gate. In the panel, `extra`
  identifies the accepted supplemental versions and `stopped` gives the
  corresponding main versions, retaining mapping failures as nulls.
  `ruling_keys` identifies the hidden control and candidate order.
  `sample` records the conditional inclusion probabilities. The earlier
  Sonnet rows retain their original metadata, with no effort inferred.
* `gold_edges` records retrieval before calibration. In the resulting
  `gates_*` files, gold counts families with at least one qualifying pair.
  Shortlist counts compare individual pairs, with separate union and
  intersection of the two readers’ same-text calls. An absent hit stays in
  the denominator through all three stages. Controls are simulated draws.
* `loss_grid.jsonl` gives [retrieved, at or above cut, co-clustered] counts
  for each sample. `exact` isolates pivot identification given the gold routes.
  `end_to_end_exact` also requires recovery by the text stage. No text cut
  qualified, so .75 and .80 reproduce the original diagnostic settings only.
