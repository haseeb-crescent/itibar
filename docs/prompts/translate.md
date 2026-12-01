# itibar — the English layer, filled for the whole corpus

Paste as the first message of a fresh Claude session opened at the root of `itibar` on `main` (PR 9, the site's reading layer, is merged). Save this file as `docs/prompts/translate.md` in the PR. Read `README.md` ("The site"), `DECISIONS.md` D100–D102, `config/glossary.yaml` and `translations/PROMPTS.md` before translating anything.

## What itibar is

itibar computes how every hadith reached the books: all 577,024 chains of narrators in a 715k-narration Arabic corpus (hadith-kg) are merged into one graph per report and measured — independent lines, bottlenecks, where a report spreads, the classical grade from the narrators' ratings — with a receipt for every number. The outputs are a dataset, a paper, and a static site (https://haseeb-crescent.github.io/itibar/) that tells an English-speaking reader, in plain words, how a report reached the books and why its classical grade is what it is.

The source is entirely Arabic. PR 9 added an English layer: hand-written glossary and interface copy; HadeethEnc's human translations for 1,090 reports, shown unmodified with credit; and machine translations of names, book titles, places, critics, report openings and representative texts — so far only for the test fixture's 351 reports. Everywhere else the site shows Arabic and "English translation not yet available". This session fills the rest.

## The task

Translate every missing item in the corpus into the existing `translations/` files, through the existing import path, to the same standard as the fixture's items.

## Definition of done

* `make translate-status` reports no missing and no stale items of any kind (`book`, `topic`, `place`, `critic`, `narrator`, `opening`, `text`) for the full corpus.
* Every item enters through `make translate-pending` → translate the JSONL work sets → `make translate-import FILES=… PRODUCER=session:<date>:itibar-translate MODEL=<your model id>`, so each row carries its producer, model, prompt hash and source hash (D102). Nothing is written to the Parquet files any other way.
* The prompts in `translations/PROMPTS.md` and the glossary's spellings are followed exactly: IJMES/EI3 transliteration for names (ʿ, ʾ, macrons) with the common short name in `extra`; standard English titles for books where one exists; plain, faithful English for openings and texts that keeps the Prophet's words recognisable and adds nothing (no commentary, no honorific expansions beyond what the Arabic says, no harmonising with other versions). Where a source spelling is corrupt or rare, translate what is written and list the item as unsure, as the fixture's translators did.
* Report openings and texts: you (the main model) translate them. Narrator names, places, critics, book titles and topics may go to subagents on a cheaper model, in work sets of a few hundred, and you read a sample of each subagent's set before importing it.

  **Amended at the start of the session (Haseeb):** names, places, critics, topics and book titles go to Haiku subagents in sets of a few hundred; openings and texts go to Sonnet subagents in sets of however many are needed, under 100. The main model reads a sample of every set before importing it. The second-pass check uses a model that did not produce the items.
* Work in chunks and import each chunk as soon as it is done, so the job survives a usage limit or a full context: a new session continues from `make translate-pending`, which lists only what is still missing.
* The second pass: `make translate-sample` (200 items at random from the full corpus), checked against the Arabic by a separate subagent that did not produce them, recorded with `make translate-checks`; fix what it finds; state the counts (correct / minor / wrong) in the PR.
* `make ci` and `make site-check` green; the full site still within the Pages budget (D105) — report the measured size.
* Open a PR against `main`; commits authored as the repository owner (`Haseeb Chaudhry <haseeb@crescentintel.com>`), no agent attribution trailers of any kind.

## What's on the shelf

`src/itibar/translate.py` (pending / import / status / sample / record-checks), `translations/PROMPTS.md`, `config/glossary.yaml`, the existing `translations/*.parquet` (the fixture's 14,589 items as style examples), `translations/checks.parquet` (the first second-pass result: 195 correct, 5 minor, 0 wrong).

## Out of scope

Changing the site, the prompts' rules, the glossary, or anything computed. HadeethEnc items stay as they are; machine translations never replace them.
