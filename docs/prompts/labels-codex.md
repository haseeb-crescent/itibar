# Meaning labels through Codex

The text layer (3a) aligns every version of a narration and finds the sites where the versions read differently.
Every site gets a deterministic class (spelling, function word, same root, addition, omission, substitution …).
A meaning label says whether the difference changes what the text says. The label contract
(`src/itibar/text/labels.py`, DECISIONS D141–D144) works like `translations/`:
- a pending export;
- a labels file with a `producer` on every row;
- an import that checks every row against the current outputs.

Claude subagents (Sonnet) labelled the stratified sample of about 3,000 sites, and the session checked a sample
of every batch. Codex labels the same sample. `reports/text.md` then gives the agreement between the two
families and how well each class predicts "meaning changed". Where the families disagree, the final label is
`unsure`.

Before you start, run `make text` (or have `out/sites.parquet` and `out/texts.parquet` from the same commit) in
a checkout of the branch. Then paste everything below the line into Codex, in the repository root.

---

You are labelling about 3,000 items for the itibar repository. Work in the repository root.

**1. Export the items Codex has not labelled yet:**

```bash
make labels-pending ROLE=codex OUT=labels/pending/codex
```

This writes `labels/pending/codex/meaning-0001.jsonl`, `meaning-0002.jsonl` and so on (150 items each), and
`labels/pending/codex/PROMPT.md`. Each input line looks like:

```json
{"key": "m3f…", "source_sha": "…", "source": "A: … ⟦reading A⟧ …\nB: … ⟦reading B⟧ …"}
```

**2. Label every item, batch by batch, reading the Arabic yourself.** Do not write a script that guesses the
labels: each label is a language judgment about one passage. The rules are in `PROMPT.md`, and they are:

> You compare two readings of the same passage of a hadith text. Each item shows reading A and reading B, each
> inside its own version's words, with the passage that differs marked ⟦…⟧. ⟦—⟧ means that version has nothing
> at that place. Question: in this context, does B say something different from A?
>
> - `changed`: B changes what the text says. That means a different or extra fact, person, place, time, number,
>   object, action, speaker or addressee; a different order of events or a different command; a negation;
>   a change of scope (all/some, always/once); or words that add information A does not give or leave out
>   information A gives.
> - `same`: B says the same thing in other words. That covers spelling or letter variants, vowelling,
>   synonyms with the same sense, and a word order that does not change who did what. It also covers particles
>   or conjunctions that do not change the sense (و/ف/ثم between clauses, إن/أن, قال/فقال), "the Prophet" for
>   "the Messenger of Allah" and other titles of the same person, blessings and honorifics, and a narrator's
>   "he said" or "I think he said".
> - `unsure`: the context is not enough to decide, or the text is garbled.
>
> Judge only the marked passage, against the other version's marked passage, in its sentence. Do not judge
> which reading is better or older. Do not use outside knowledge of the hadith. A small difference that changes
> the sense is `changed` (يوم for ليلة, لا added, ثلاثا for سبعا). A large difference that keeps the sense is
> `same`.

For every input file `labels/pending/codex/meaning-NNNN.jsonl`, write `labels/pending/codex/out/meaning-NNNN.jsonl`
with one line per input item, in the input order. Copy `key` and `source_sha` unchanged:

```json
{"key": "m3f…", "source_sha": "…", "label": "same", "note": "synonym, same sense"}
```

`label` is `same`, `changed` or `unsure`. `note` is at most 12 English words giving your reason.

**3. Import (set MODEL to the model you are):**

```bash
make labels-import FILES="labels/pending/codex/out/*.jsonl" PRODUCER=codex:$(date +%F):codex MODEL=<your model id>
```

The import prints how many rows it accepted and rejected, with examples. It rejects a row in any of these cases:
- the key is not a current item;
- `source_sha` differs;
- the label is not one of the three;
- the key appears twice;
- the key was already imported for this producer.

If rows are rejected, fix those output lines and import only them again. If `out/` was rebuilt since the
export, run step 1 again first.

**4. Check and report:**

```bash
uv run python -m itibar.text.labels report
```

The `family_agreement` entry `claude vs codex` must cover every item. Report the agreement, kappa and the
confusion table. Do not edit `labels/meaning.jsonl` by hand. Commit only `labels/meaning.jsonl`, not
`labels/pending/`.

---

## Notes for the maintainer

- `make text` rewrites `reports/text.md` with the new agreement figures. The final label of every item Codex
  labelled is the label both families share, or `unsure`.
- The sample is `labels/meaning.items.jsonl`. `make labels-pending RESAMPLE=1` rebuilds it from the current
  outputs. Keys are hashes of the cluster, both readings and both contexts, so an item whose words did not
  change keeps its key and its labels.
