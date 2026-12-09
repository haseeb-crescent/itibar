# ʿIlal labels: the Claude pass

This is the record of how the Claude family labelled the critics' case files (docs/prompts/ilal.md, step 2;
DECISIONS D196). The session exported the cases in batches, gave each batch to a Sonnet subagent with the prompt
below, imported what passed the gate, and read a sample of every batch. The Codex pass
(docs/prompts/ilal_labels_codex.md) uses the same contract and the same export; it does not see these labels.

The export:

```bash
make ilal-pending ROLE=claude OUT=labels/pending/ilal/claude
```

This writes `labels/pending/ilal/claude/ilal-NNNN.jsonl` (at most 25 cases or 24,000 characters of case text a
batch) and `labels/pending/ilal/claude/CONTRACT.md` (a copy of labels/ilal/contract.md).

The import (after every batch passes the gate):

```bash
make ilal-import FILES="labels/pending/ilal/claude/out/*.jsonl" FAMILY=claude PRODUCER=claude:<date>:A MODEL=claude-sonnet-5-5
```

---

The 359 batches were given to 150 subagents, each taking up to four consecutive batches of at most 50,000
characters of case text in all. The prompt each subagent received, with its batch numbers filled in:

> You are labelling batches of cases from the classical books of hadith criticism (ʿilal) for the itibar
> repository, working in the repository root.
>
> Read only `labels/pending/ilal/claude/CONTRACT.md` (the rules: read all of it first) and your batches:
> `labels/pending/ilal/claude/ilal-NNNN.jsonl`, … (one case per line). Do not open any other file of the
> repository and do not search the web. A label must come from the case text alone; what you know about the
> hadith, its narrators or other critics must not enter it.
>
> Read every case yourself, in Arabic, and write its label by hand. Do not write a program that guesses labels.
> You may use a short script only to check that your lines are valid JSON.
>
> Do the batches one at a time, in order. For each batch, write one JSON object per input case, one per line, in
> the input order, to `labels/pending/ilal/claude/out/ilal-NNNN.jsonl` (same number; contract §3 and §5). Copy
> `case_id` and `source_sha` unchanged. Then run:
>
>     uv run python -m itibar.ilal.labels check labels/pending/ilal/claude/out/ilal-NNNN.jsonl
>
> It prints every rejected row and why (most often a quote that is not in the case: copy it again, letter by
> letter, from the text). Fix those rows and run the check again until it prints `rejected 0`, then go to the
> next batch. Do not weaken a label to get it past the gate (for example by deleting a verdict); if a field
> cannot be quoted, leave it null and say why in `note`.
>
> Reply with: for each batch, the number of cases and the accepted count; then at most five lines on cases you
> found hard (case id and why).

From the 60th subagent on (batches 0169 onwards), the prompt also said where to keep helper files. Some subagents
used small scripts to copy `case_id` and `source_sha` or to dump hand-written labels as JSON, and two overwrote each
other's:

> If you write any helper file, keep it in a new folder of your own, named after your first batch, under the
> session's scratchpad.

## How the run went

- **Coverage.** All 7,898 cases have a Claude label: 2,840 Ibn Abī Ḥātim, 717 al-Tirmidhī, 4,128 al-Dāraquṭnī's
  ʿIlal and 213 Tatabbuʿ. Every row was imported through the gate; none was rejected at import (the subagents ran
  the gate themselves until it printed `rejected 0`). Producer `claude:2026-12-09:A`, model `claude-sonnet-5-5`.
- **Jobs.** 150 subagent jobs, up to 17 at a time. A network drop killed six running jobs (batches 0213–0214,
  0219–0220, 0223–0224, 0227–0230, 0233–0234). Batch 0213 had finished; the others were started again from the batches
  they had not finished, with the same prompt.
- **The session's reading.** For every batch the session read one case, drawn at random, with its label: the case's
  closing lines against the label's disputes and verdicts. No sampled label contradicted its case. Where a subagent
  reported a hard case that looked like a fault of the text rather than of the label, the session read the case
  itself. Reading the cases during the run is how the part breaks and the arranger's lines that D197 cuts were
  found.
- **Re-keyed labels (D197).** After the run, the segmentation fix changed the texts of 92 cases. Their labels were
  checked again against the new texts; all 92 passed the gate unchanged and took the new `source_sha`. No label was
  rewritten.
- **Helper scripts.** Many subagents typed their labels as Python literals and used a small serialiser that copied
  `case_id` and `source_sha` and filled default fields. The session saw no script that chose a label's content. Two
  subagents tried to read the gate's source; the sandbox refused and they did not try again.

What adjudication should know:
- **Partial coverage on long answers.** On al-Dāraquṭnī's longest answers (dq:0017, dq:1988, dq:3412, dq:4026,
  dq:4060 and others, up to 50,000 characters), the labellers recorded the main disputes and every verdict they
  found, and left some nested side-disputes out. The `note` of each such row says what was left out.
- **«والله أعلم» alone.** The contract does not say how to record an answer that ends only with «والله أعلم» or
  «والله أعلم بالصواب». Some labellers recorded `none`, others `unresolvable` with `declines`.
- **A verdict whose preferred version the text lost.** The gate refuses `prefer` with no preferred version. Where the
  edition breaks off or never sets the version out (dq:3856, dq:3987), the labellers recorded `none` and put the
  lean in `note` and `unsure`.
- **Cut-off cases.** Cases whose text stops before any answer were recorded as kind `other` (dq:3433, dq:3896).
- **Verdict words outside the lists.** The labellers met verdict words the contract does not list («غير مدفوع»,
  «فليس يمكن الحكم به», «ولم يصنع شيئا», «وفي رفعه نظر», «إن شاء الله الصواب»). They chose the nearest class and
  listed the field in `unsure`. The audit (`python -m itibar.ilal.labels audit --family claude`) finds 68 verdicts
  whose class differs from the class of their words.
- **`unsure`.** 4,442 of the 7,898 labels list at least one field in `unsure`; 5,633 have a `note`.
