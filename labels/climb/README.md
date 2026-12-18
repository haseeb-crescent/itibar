# Development pair reading

`development_pairs.jsonl` contains the exact 800 development pairs and their sampling probabilities; `sonnet.jsonl` contains the single blind Sonnet reading. `calibration.json` reports inverse-inclusion-weighted results over this candidate frame, excludes unsure labels in the main estimates, and provides conservative unsure-as-miss bounds. Its 999 block-bootstrap intervals hold the selected threshold fixed and do not capture threshold-selection uncertainty. Candidate generation misses are outside these estimates. The dataset has the copy rebuilt on 18 December 2026, `climb/pairs/calibration.json`, which differs only in the two entries at .60, because of a rounding fix made on 12 December; the selected thresholds are the same. An independent reader and agreement are outstanding.

Sonnet was called with `claude -p --model sonnet --tools '' --strict-mcp-config`, in batches of 20. Raw exception outputs are preserved in `sonnet_exception_008.txt` and `sonnet_exception_024.txt`. Eight records in batch 8 omitted uncertainty and were conservatively marked unsure. One record in batch 24 gave same_text=true and inclusive=false; it was conservatively marked unsure and inclusive normalized to true. These nine were not reread. In total 71 records are unsure. The 800 samples span 589 blocks.

## Part 2

The description above is the Part 1 archive. See [the guide](../../reports/climb/README.md#second-development-run)
for the independent readings, sample keys, agreement tables and new development
gates in [repair](repair/). Part 1 Sonnet judgments were reused exactly once.
