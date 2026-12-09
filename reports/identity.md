# Classical narrator identity

The two witnesses, edition metadata and page IDs are in [identity/source](../identity/source/). The corpus and its committed network and 3b results are the baseline.

## Dictionary coverage and linking

Dictionary coverage awaits the full build.

Hand-checked segmentation and page fixtures cover Tahdhīb names, kunyas, nisbas, nicknames, women's kunyas and errata, and Jarḥ transmission lists and critical quotations. These are regression checks. The coverage denominators include linked and unlinked corpus narrators, with the explicit placeholder IDs excluded.

## The Tuḥfa check

Shamela 11385 is the witness used in PR 19. The publisher of *Itqān al-ḥirfa bi-ikmāl al-tuḥfa* documents links to its editions of the six books. Shamela catalogue searches for the *Kashshāf* and Tuḥfa coordinates found no public edition-compatible key. The mapping here uses the observed in-book chapter order ranges as weak supporting evidence. [The publisher’s concordance description](https://arabia-it.com/portfolio-items/itqan-al-hirfa/).

The revised Tuḥfa comparison awaits the full identity layer.

## Supplemental chain decoder

PR 19 measured 88.1% high-confidence precision in the strict holdout. The realistic holdout excludes the focal records, their D133 copy families and records carrying identical source chains. Recall counts all eligible gold positions.

| Run | Training records withheld | Position | High precision | High recall |
| --- | --- | --- | --- | --- |
| Strict, baseline | 289,198 | All | 38,082 / 43,208 (88.1%) | 38,082 / 77,422 (49.2%) |
| Strict, baseline |  | compiler teacher | 4,404 / 6,183 (71.2%) | 4,404 / 11,819 (37.3%) |
| Strict, baseline |  | middle | 26,518 / 30,640 (86.5%) | 26,518 / 54,701 (48.5%) |
| Strict, baseline |  | speaker | 4,797 / 6,563 (73.1%) | 4,797 / 10,910 (44.0%) |
| Realistic, baseline | 29,949 | All | 39,101 / 44,610 (87.7%) | 39,101 / 77,422 (50.5%) |
| Realistic, baseline |  | compiler teacher | 4,356 / 6,239 (69.8%) | 4,356 / 11,819 (36.9%) |
| Realistic, baseline |  | middle | 27,118 / 31,538 (86.0%) | 27,118 / 54,701 (49.6%) |
| Realistic, baseline |  | speaker | 5,160 / 7,006 (73.7%) | 5,160 / 10,910 (47.3%) |

The D199 blind frame is reproducible with `make identity-target`. The 300-record target and its 95% link and 97% speaker bars remain unmeasured.

## Review packets

PR 19 marked narrator identity unclear on 300 of 300 traces, 264 of 269 list items and 353 of 353 conditional rulings. The revised wording, narrator and hearing packets use the written source and cited biographies. The Claude prompts are in `prompts/`.

The new Codex packet judgments are pending.

## What the results support

PR 19's 97.8% same-person agreement applies to positions where its mapped witnesses both identified a person. Coverage, mapping quality, and the much larger unresolved set limit what that rate says about the corpus as a whole. The present audit uses classical relationship evidence to extend the portion that can be compared. Decoder holdouts measure recovery of already-encoded routes. The target gold is needed to measure identity accuracy on companion and successor sayings without encoded routes.

Use the usage rule in D200 for every result that depends on supplemental identities.
