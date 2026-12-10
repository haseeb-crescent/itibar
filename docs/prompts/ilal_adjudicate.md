# itibar: the final ʿilal labels

## The task in one sentence

Every one of the 7,898 cases in the critics' case files has been read twice, once by each model family. Produce the single reading per case that the tests will use: copy it where the two readings agree on what matters, and read the Arabic to settle it where they don't.

## Why this exists

itibar (github.com/haseeb-crescent/itibar) is an open-source study of how the hadith were transmitted. One part of its paper asks whether the classical hadith critics knew what they were doing: whether their confident verdicts held up more often than their tentative ones, judged on evidence written down after they died. To test that, the critics' own case files, the books of ʿilal by Ibn Abī Ḥātim, al-Tirmidhī and al-Dāraquṭnī, were cut into 7,898 cases and turned into structured labels under one contract (`labels/ilal/contract.md`). A label records, for one case, which hadith is at issue, the competing versions of its chain, which version the critic preferred, how sure he was, and whom he blamed.

Claude and Codex each labelled every case without seeing the other's work. They agree 93–98% on the fields the tests depend on (`reports/ilal/agreement_claude_codex.json`). The tests need one label per case, so the two sets have to become one. That is this task. The labels record what the case says; nothing about the corpus or about what is actually true of a hadith may influence them.

## What is on the shelf

- The cases: `ilal/cases/`. The contract: `labels/ilal/contract.md`.
- The two label sets: `labels/ilal/claude/`, `labels/ilal/codex/`.
- `uv run python -m itibar.ilal.labels adjudicate-pending --batch 60`: writes batches to `labels/pending/ilal/adjudicate/`, one line per case with the case text, both labels, and the list of fields where they differ. Cases already in `final` are left out.
- `uv run python -m itibar.ilal.labels check <files>`: the gate. Every quoted name or phrase in a label must be found in its case. A file passes when it prints `rejected 0`.
- `make ilal-import FILES="…" FAMILY=final PRODUCER=adjudicated:YYYY-MM-DD:codex MODEL=<model>`: imports final labels. `uv run python -m itibar.ilal.labels status --family final` shows coverage.
- `make ilal-agree A=claude B=final` and `A=codex B=final`: field-by-field agreement, written to `reports/ilal/`.
- `uv run python -m itibar.ilal.labels spotcheck`: writes `labels/ilal/gold_haseeb.md`, the 15 cases Haseeb reads himself.

Work on a new branch from main. Do not open `out/`, `data/` or the web. Do not edit the cases, the contract or the two existing label sets.

## The rule for every case

**Where the two labels agree on what matters, the final label is that reading, made in code, with nobody reading the case.** "What matters" is:

- the case kind;
- how many disputes and how many verdicts there are;
- the first verdict's outcome, its preferred versions, its confidence class, and whether it concerns the words;
- for every version, its raised / stopped and connected / disconnected tags;
- the pivot narrator of the first dispute (the same man, however spelled).

On these copied cases the other fields are merged mechanically:

- a list of quoted items (`carriers`, `route`, `words`, `reasons`, `blamed`, `defects`, `unsure`) is the union of what both labels hold, each item still passing the gate;
- a form tag one label fills and the other leaves blank, with no contradiction, is kept; `other` is dropped from a version wherever a specific form is tagged;
- any other field takes label A's value (A and B are defined below).

**Where they disagree on something that matters, a reader settles the case from the Arabic.** For each case, a committed random seed decides which label is called A and which B; the readers see the case text, label A, label B and the list of differing fields, and are never told which family wrote which. Codex wrote one of the two sets, and the blinding is what keeps the referee from favouring its own. For each differing field the reader takes A, takes B, or writes a third reading when neither fits the contract. Unchanged fields stay as they are. Readers are gpt-6.2-sol at medium reasoning, one batch of at least 60 cases each; each reader runs the gate on its own output until it passes. Use as many readers in parallel as you like.

## Three readings where the contract is silent

Both labelling runs hit the same gaps. These readings apply everywhere, in the copied cases and the read ones alike, and go into the agreement report:

1. **A version's form is what the quoted chain shows.** Tag `raised`, `stopped_companion`, `stopped_successor`, `connected` or `disconnected` whenever the chain as the case quotes it makes the form plain, even if the critic never says the word. `other` only when no listed form fits.
2. **An unnamed pivot is the last narrator all the versions share**, reading up from the carriers. A dispute nested inside another gets its own `id` with `within` set; it is never folded into the parent.
3. **«والله أعلم» on its own is not a verdict.** When it is all the critic says, the outcome is `none`. When it follows a judgment, the judgment stands with the confidence its own words give it. `declines` is only for «لا أدري» and the words the contract lists with it.

Any further gap you meet: choose one reading, apply it to every such case, and list it in the report.

## What done means

- `labels/ilal/final/` holds all 7,898 cases, every row passing the gate; `status --family final` shows nothing missing.
- `reports/ilal/agreement.md`, in plain words: the Claude–Codex table from the committed JSON; each family against the final labels; how many cases were copied and how many read; among the read cases, how often the readers took A, took B or wrote a third reading, and, with the seed unsealed, how often that was the Claude label and how often the Codex one (this is the bias check: a strong lean toward the Codex label would show here); the readings chosen where the contract was silent and how many cases each touched.
- `labels/ilal/gold_haseeb.md` written.
- Nothing else is checked. No re-reading of copied cases, no second pass, no review prompts.

Commit `labels/ilal/final/`, `labels/ilal/gold_haseeb.md`, `reports/ilal/agreement.md` and the agreement JSONs; not `labels/pending/`. Replace `docs/prompts/ilal_adjudicate.md` with this brief. Number any DECISIONS entries after the last on main. Author commits as Haseeb Chaudhry <haseeb@crescentintel.com>, with no co-author or session trailers. Open the PR titled "ʿIlal labels: the final labels".
