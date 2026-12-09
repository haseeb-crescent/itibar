# ʿIlal labels: the adjudication

Two model families have labelled the 7,898 cases of the critics' case files under one contract
(labels/ilal/contract.md):
- Claude: `labels/ilal/claude/`, docs/prompts/ilal_labels_claude.md;
- Codex: `labels/ilal/codex/`, docs/prompts/ilal_labels_codex.md.

A fresh Claude session, which saw neither labelling, reconciles them into the final labels
(`labels/ilal/final/`). It checks the 60 gold cases field by field and reports the agreement (docs/prompts/ilal.md,
step 2; DECISIONS D196).

Start it in a new Claude Code session, in a fresh worktree from main, once both label sets are on main. Paste
everything below the line.

---

You are adjudicating two independent label sets for the itibar repository's critics' case files. Work in the
repository root, on a new branch from main.

**What you may read.** The contract (`labels/ilal/contract.md`), the cases (`ilal/cases/`), the two label sets,
`labels/ilal/gold.json`, the notes each labelling run left on where the contract was silent (the "How the run
went" section of docs/prompts/ilal_labels_claude.md, and the Codex pull request's notes), and the files the
commands below write. Nothing about the corpus may influence a label: do
not open `out/`, `data/`, `reports/` (other than the agreement files you write), and do not search the web. A
final label, like the two before it, records what the case says, not what is true of the hadith.

**1. Agreement before adjudication.**

```bash
make ilal-agree
```

This writes `reports/ilal/agreement_claude_codex.json` (κ for the categorical fields, set agreement and mean
Jaccard for the lists). These are the brief's inter-family figures: keep them as they are.

**2. Export the cases with both labels side by side.**

```bash
uv run python -m itibar.ilal.labels adjudicate-pending
```

This writes `labels/pending/ilal/adjudicate/adj-NNNN.jsonl` and a copy of the contract. Each line holds:
- the case (`case_id`, `source_sha`, `text`, `chapter`);
- `gold` (true for the 60 gold cases);
- `claude` and `codex`: the two labels, as each labeller wrote them;
- `differ`: the paths at which they differ. Quotes are compared on the skeleton, and gloss, note and unsure are
  left out. Lists of versions and verdicts are compared position by position, so one shifted version shows as
  several paths.

**3. Write the final label of every case.** For each line, write one label in the contract's format (§3, §5) to
`labels/pending/ilal/adjudicate/out/adj-NNNN.jsonl`:
- Where the two labels agree, keep what they share, unless the case plainly contradicts both. Two families
  agreeing is not proof.
- Where they differ, read the case and decide each differing field by the contract. Take one side, or write a
  third reading when neither is right.
- Put a field in `unsure` when the case leaves it open. Record in `note` (at most forty words) what you decided
  and why when the decision was not obvious.
- Where the contract is silent (for example an answer that ends only with «والله أعلم», or a verdict whose
  preferred version the text never sets out), choose one reading, apply it to every such case, and state it in
  `reports/ilal/agreement.md`.

You may give batches to subagents. Each reads only the contract and its batch, writes its output file, and runs
the gate until it passes:

```bash
uv run python -m itibar.ilal.labels check labels/pending/ilal/adjudicate/out/adj-NNNN.jsonl
```

Read a sample of every subagent's output against the cases yourself (at least three cases a batch, more where the
two families disagreed most), and send back batches that do not follow the contract.

**4. The gold cases.** Check the 60 gold cases (`"gold": true`; the list is `labels/ilal/gold.json`) yourself, not
through a subagent. Check every field of the final label against the case, not only the fields that differed. For
each gold case, write one line to `labels/ilal/gold_review.jsonl`:

```json
{"case_id": "tk:0547", "changed": ["verdicts.0.confidence"], "note": "the hedge «أشبه» is in the words"}
```

`changed` lists the paths you corrected after the first final label (empty if none).

**5. Import the final labels.**

```bash
make ilal-import FILES="labels/pending/ilal/adjudicate/out/*.jsonl" FAMILY=final PRODUCER=adjudicated:$(date +%F):claude MODEL=<your model id>
uv run python -m itibar.ilal.labels status --family final
```

Every case must be in `final`.

**6. Agreement with the final labels, and the report.**

```bash
make ilal-agree A=claude B=final
make ilal-agree A=codex B=final
uv run python -m itibar.ilal.labels spotcheck
```

`spotcheck` writes `labels/ilal/gold_haseeb.md`: the 15 gold cases marked for Haseeb, each label in plain words,
with a line for him to mark. Then write `reports/ilal/agreement.md` with:
- the inter-family table, field by field (n, agreement, κ where it applies) from step 1;
- each family against the final labels;
- the gold review: how many gold cases changed and in which fields;
- the fields with κ under 0.6, and what in the contract or the cases makes them hard;
- the readings you chose where the contract was silent, and how many cases each covers.

Use plain, neutral words. Do not edit the Claude or Codex label sets, the contract or the cases.

**7. Commit and open a pull request.** Commit these files only, not `labels/pending/`:
- `labels/ilal/final/*.jsonl`;
- `labels/ilal/gold_review.jsonl` and `labels/ilal/gold_haseeb.md`;
- `reports/ilal/agreement_*.json` and `reports/ilal/agreement.md`.

Author the commit as `Haseeb Chaudhry <haseeb@crescentintel.com>`, with no co-author or session trailers. Title
the pull request "ʿIlal labels: the adjudication". In its description, give the agreement table and ask Haseeb to
fill in `labels/ilal/gold_haseeb.md`.

---

## Notes for the maintainer

- The main ʿilal work (names, linking, chain mapping and the tests) resumes when the adjudicated labels are on
  main.
- The gold set was fixed before any label existed (`labels/ilal/gold.json`, `python -m itibar.ilal.labels gold`):
  in each work, the 15 cases with the smallest keyed hash; the first 4, 4, 4 and 3 of them, by the same order, are
  yours to spot-check.
