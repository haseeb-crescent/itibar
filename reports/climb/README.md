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
* `development/0.75/` and `development/0.80/` contain separate partitions. Family IDs
  are minimum numeric member IDs within a partition. Join thresholds by version.
  `members` includes singletons. `multi` retains families spanning levels after copy
  exclusion and keeps the copy flag for tracing. `families` has one row per family
  and level, first book and route bounds, cluster IDs and observed speakers.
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
