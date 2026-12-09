# ʿIlal labels: the Claude pass

This is the record of how the Claude family labelled the critics' case files (docs/prompts/ilal.md, step 2;
DECISIONS D189). The session exported the cases in batches, gave each batch to a Sonnet subagent with the prompt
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

The prompt each subagent received, with NNNN filled in:

> You are labelling one batch of cases from the classical books of hadith criticism (ʿilal) for the itibar
> repository, working in the repository root.
>
> Read only two files: `labels/pending/ilal/claude/CONTRACT.md` (the rules: read all of it first) and
> `labels/pending/ilal/claude/ilal-NNNN.jsonl` (your batch, one case per line). Do not open any other file of the
> repository and do not search the web. A label must come from the case text alone; what you know about the
> hadith, its narrators or other critics must not enter it.
>
> Read every case yourself, in Arabic, and write its label by hand. Do not write a program that guesses labels.
> You may use a short script only to check that your lines are valid JSON.
>
> Write one JSON object per input case, one per line, in the input order, to
> `labels/pending/ilal/claude/out/ilal-NNNN.jsonl` (contract §3 and §5). Copy `case_id` and `source_sha`
> unchanged.
>
> Then run:
>
>     uv run python -m itibar.ilal.labels check labels/pending/ilal/claude/out/ilal-NNNN.jsonl
>
> It prints every rejected row and why (most often a quote that is not in the case: copy it again, letter by
> letter, from the text). Fix those rows and run the check again until it prints `rejected 0`. Do not weaken a
> label to get it past the gate (for example by deleting a verdict); if a field cannot be quoted, leave it null
> and say why in `note`.
>
> Reply with: the number of cases, the accepted count, and at most five lines on cases you found hard (case id
> and why).
