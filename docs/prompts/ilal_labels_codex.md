# ʿIlal labels through Codex

The critics' case files (docs/prompts/ilal.md) turn four classical books of hadith criticism into an answer key:
Ibn Abī Ḥātim's ʿIlal, al-Tirmidhī's al-ʿIlal al-kabīr, al-Dāraquṭnī's ʿIlal, and his Tatabbuʿ. The books are
fetched from Shamela and cut into 7,898 cases (`ilal/cases/`). Each case is labelled by two model families
under one contract (`labels/ilal/contract.md`, DECISIONS D187-D189). The label records:
- who asks and who answers;
- the hadith;
- the narrator whose students disagree (the pivot);
- each way of narrating it (the versions);
- the critic's verdict, its confidence class and his reasons;
- the narrators he blames;
- the kind of defect;
- whether the wording is at issue.

Claude labelled every case (`labels/ilal/claude/`; how: docs/prompts/ilal_labels_claude.md). Codex now labels the
same cases from the same contract. A fresh Claude session then adjudicates (docs/prompts/ilal_adjudicate.md).

Run this on a branch from main once the Claude labels are on main. Paste everything below the line into Codex, in
the repository root.

---

You are labelling 7,898 cases for the itibar repository. Work in the repository root.

**Independence.** Your labels are the second, independent reading. Do not open `labels/ilal/claude/`,
`labels/ilal/final/` or anything under `out/`, `data/`, `reports/` or `src/`. Do not search the web. Read only
the contract, your batch files and the gate's messages. What you know about a hadith, its narrators or what other
critics said must not enter a label: the label records what this case says.

**1. Export the cases Codex has not labelled yet:**

```bash
make ilal-pending ROLE=codex FAMILY=codex OUT=labels/pending/ilal/codex
```

This writes the batches `labels/pending/ilal/codex/ilal-0001.jsonl`, `ilal-0002.jsonl` and so on. A batch holds at
most 25 cases or 24,000 characters of case text. It also writes `labels/pending/ilal/codex/CONTRACT.md`. Each
input line looks like:

```json
{"case_id": "tk:0036", "source_sha": "…", "work": "tirmidhi_kabir", "number": 36, "chapter": "…", "text": "…"}
```

**2. Read `CONTRACT.md` in full.** It defines every field, gives the fixed values, and works through
examples. Read it again whenever a case puzzles you.

**3. Label every case, batch by batch, reading the Arabic yourself.** Do not write a script that guesses labels:
each label is a reading of one passage. Scripts are fine for checking that a line is valid JSON. For every input
file `labels/pending/ilal/codex/ilal-NNNN.jsonl`, write `labels/pending/ilal/codex/out/ilal-NNNN.jsonl`: one JSON
object per input case, one per line, in the input order, with `case_id` and `source_sha` copied unchanged (contract
§3 and §5).

**4. Check each output file with the gate, and fix what it rejects:**

```bash
make ilal-check FILES=labels/pending/ilal/codex/out/ilal-NNNN.jsonl
```

The gate rejects a row when:
- a quote is not in the case (it forgives vowel marks, hamza seats, ة/ه, ى/ي, punctuation and the editors'
  footnote numbers, but not a different letter or word);
- a value is not one of the contract's;
- a reference is broken (a verdict that prefers a version that does not exist);
- the row's shape breaks a rule of §3.

Copy a rejected quote again from the case text. Do not weaken a label to pass the gate: if a field cannot be
quoted, leave it null and say why in `note`. Run the check until it prints `rejected 0`.

**5. Import (set MODEL to the model you are):**

```bash
make ilal-import FILES="labels/pending/ilal/codex/out/*.jsonl" FAMILY=codex PRODUCER=codex:$(date +%F):pass MODEL=<your model id>
```

The import writes `labels/ilal/codex/<work>.jsonl` and prints how many rows it accepted and rejected. If rows are
rejected, fix those output lines and import again. If `ilal/cases/` changed since the export, run step 1 again
first: the import rejects a row whose `source_sha` is stale.

**6. Check coverage and agreement:**

```bash
uv run python -m itibar.ilal.labels status --family codex
make ilal-agree
```

`status` must show every case labelled. `make ilal-agree` writes `reports/ilal/agreement_claude_codex.json`. It
is the one place where both label sets meet, and it reports agreement numbers only. Report the field-by-field
agreement and κ in your reply.

**7. Commit and open a pull request.** Commit only `labels/ilal/codex/*.jsonl` and
`reports/ilal/agreement_claude_codex.json`, not `labels/pending/`. Author the commit as
`Haseeb Chaudhry <haseeb@crescentintel.com>`, with no co-author or session trailers. Title the pull request
"ʿIlal labels: the Codex pass". In its description, list the kinds of case where the contract gave no rule and
the reading you chose for each, with a few case ids; the adjudication reads these notes. Do not edit
`labels/ilal/claude/` or the contract.

---

## Notes for the maintainer

- The brief puts the Codex labels in their own pull request (commit 5 of its order). The adjudication (commit 6)
  needs both label sets on main.
- `make ilal-pending` leaves out the cases Codex has already labelled, so an interrupted run resumes where it
  stopped.
