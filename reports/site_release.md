# Saying reader · local release checks

## Phase 2 · 16 December 2026

Rebased on PR #33 (`df5828f`). D258 covers the English selection. D259–D262
cover the site and release changes. The public dataset pin remains unchanged.
The following measurements come from the local package at `37319af`. Upload,
tagging, the pin PR, live checks and screenshot replacement await the merges.

* The README’s 39,409 missing openings described the earlier queue. The
  README, downloads page and card now give 43,242 of 43,243 saying openings
  and all 42,998 eligible best-chain texts. These are page occurrences,
  including reuse. One opening remains in Arabic at `/reports/376/18190400/`.
  Human titles take precedence on 1,438 pages. The new readings name DeepSeek,
  Ember or GPT-6.3 Astra. Earlier reused readings retain their original labels.
  Machine translations are a reading aid. No research number uses them.
* The README now distinguishes tests of measurements from agreement with
  classical labels. K10 is a documented disagreement. The gold inventory below
  still applies.
* The [reproduction note](ilal.md#reproduction-note) gives both SHA-256
  digests, the mapping changes and T4(b). The deterministic build uses
  `$ITIBAR_OUT_DIR/site-release-v2/ilal/`. The [source records](../config/release_sources.json)
  cover all 68 files. The original frozen hashes and registered scores remain
  intact. D260 records the two amendments to the code.
* The staged dataset contains 2,372 manifest entries (11,771,278,848 bytes).
  All committed translation data files matched their source bytes, including
  Ember’s readings and the agreement file.

The page counts by kind below are unchanged. The preview has 108,970 HTML
pages, including 100,715 reader shells. It uses 440,871,328 of 487,836,500
bytes under D256. The largest shell is 7,950 bytes, below 24 KiB. From
staged inputs the Pages build took 44.27 seconds and `make site-check`
58.59 seconds. This excludes remote transfer, installation and deployment.

Chrome checked 66 pages at each width without errors, including every case
and finding. The seven collections, Arabic aliases, absent-number result,
Little’s reciprocal links, the ʿilal chain link and Jābir’s al-Jiʿrāna text
passed local checks. The opening labels were counted across all saying pages
and a full text was opened under each new title model. Cold first contentful
paint used the five-run method described below.

| Page | 1280 px | 390 px |
|---|---:|---:|
| D223 baseline, report 319 | 40 ms | 576 ms |
| Theme 319 | 40 ms | 484 ms |
| Saying 29/292100 | 40 ms | 464 ms |

## Phase 1 · before English

This was a local release rehearsal from the 15 December main snapshot
`e1f57c0`. The public pin is still `49c1920cea9d0751310dab228bb24a677d50ee3d`.
The proposed Hugging Face tag is `itibar-sayings-v1`. No upload or tagging
took place. The English rehearsal follows PR 33. The screenshots await deployment.

## What changed in the copy

| Location | Earlier reading | Correction |
|---|---|---|
| Home | The headline and examples described a report without specifying its unit. | The opening gives sayings by wording and themes by meaning, including the two populations with chains. The intentions walk points at the particular saying and describes the recorded evidence. |
| Search and collection cards | A book and source number identified a record. | The seven editions use exact crosswalk hits, including suffixes and book/hadith. Retain hadith-kg numbers beside standard links and alone where unmapped. Name the Muwaṭṭaʾ system. |
| Reader | A group grade could be read as the grade of one saying. | The saying comparison uses the lowest recorded chain code. Mark theme totals and unplaced chains separately. Label list bundles and single-saying measurements. |
| Narrator and browse | Route totals were called reports regardless of scope. | Label the saying counts. Preserve previous theme-only narrator addresses with explicit scope. |
| Method and README provenance | The edition alignment, wording floor and theme ceiling were absent from the method. | Give both levels, the effect of splitting and merging, the D257 union, the Unlicense credit and the exact hadith-api commit. |
| Glossary | A report number meant one group and its text was the record opening. The recorded grade always meant an editorial grade. | Distinguish theme, saying and Companion report, the two URL numbers, the modal opening, the selected version and the two grade comparisons. |
| README introduction | No machine learning anywhere. | Distinguish graph rules from recorded model readings and climb retrieval. |
| README reader and English | Every reader had an English title, all remarks came from the original verdict table, and the translation queue described current work. | Name the saying verdicts, conditional English coverage and D255 snapshot. Name the new evidence sections. Keep the previous screenshots labelled until deployment. |
| Data page and card | Missing edition credit, model names and new study families. | Explain the two units, new material, source commit, citation and licences. Name each translation model from the packaged files and credit HadeethEnc. |
| Network | The original theme and Companion comparisons stood alone. | Restate the dated ratios, joins, gains and dives by meaning and wording from the network-unit tables. Retain the original scorecard. |
| Text and both wording studies | No real wording comparison and an undifferentiated “report 319”. | Separate the text inventory from the two wording tests. Identify ʿUmar’s saying inside theme 319. A node, version or Companion pair remains its own denominator. |
| ʿIlal | The corpus held only raised reports. The rebuild left every prediction unchanged. | Scope the omission to the relevant test, link the climb, give the two T1 comparisons, distinguish the T4(b) score change and T7 wording change from relinking. |
| Critics, lists, numbering and levels | Readers lacked plain explanations of the new comparisons. | Pair theme and saying claim denominators, compare listed entries by meaning and D257 wording, identify secondary attribution, preserve edition gaps and state the working bounds. |
| Hand studies | Readable post hoc Mālik rows said `no_sign`. | In the alms, vision, seven and journey cases, 29 readable comparisons say “cannot flag”. D220 needs two compilers. Preserve unreadable comparisons and the registered columns. |
| Gold | A split fragment appeared to confirm a label of fame. | Report the whole supported wording, its navigation anchor and the disagreement separately from the assertions. |

## Gold and provenance

All 57 gold cases passed. The ten changed scopes below are full wording bundles.
The last two columns give independent lines with everyone counted. The theme
comparison is separate in [the gold report](gold.md).

| Entries | Al-Kattānī | Earlier fragment | D257 bundle |
|---|---:|---:|---:|
| man-kadhaba, man-kadhaba-number-class, kattani-man-kadhaba, network-man-kadhaba-by-261 | 2 | 53 | 59 |
| man-bana-masjidan | 55 | 20 | 20 |
| al-mar-maa-man-ahabba | 246 | 11 | 15 |
| bada-al-islam-gharib | 20 | 14 | 14 |
| mashhur-al-muslim | 10 | 5 | 18 |
| network-innama-outside-umar | 1 | 4 | 4 |
| network-talab-al-ilm | 6 | 10 | 10 |

For K10, the four sayings have 18 lines in wording against 19 in meaning.
Ibn al-Ṣalāḥ’s *mashhūr* describes fame. The count class differs.
For K2 by 261 AH the dated checks now give 16 lines with everyone and eight
with trustworthy narrators, with 16 and seven under the attested check.

The downloaded manifest at the old pin matched the previous staged manifest.
The [reproduction note](ilal.md#reproduction-note) and [cell differences](ilal/rebuild.json)
separate 614 prior-to-working and 615 prior-to-fresh changed link rows, the mapping
changes and the independent shift in T4(b). These checks used the first isolated files in
`$ITIBAR_OUT_DIR/site-release/ilal/`. The working files are intact.

## Local rehearsal before PR 33

Used `nice -n 19 make publish-prepare PUBLISH_DIR=…` and the resulting
`--published-dir` preview, leaving the prior staged release in place. The
package at `7e62cc9` contains 2,364 manifest entries (11,564,914,204 bytes).
The subsequent route check found and restored 306 theme-only narrator URLs.
The preview uses the checked-in route index. The next package also carries
that index as `site/theme_routes.jsonl`. There are no new model readings
or translations. The release pin and the README screenshots await deployment.

| HTML pages | Count |
|---|---:|
| Canonical sayings | 43,243 |
| Theme directories | 7,387 |
| Single-saying theme aliases | 13,358 |
| Narrators | 44,114 |
| Browse | 778 |
| Cases, including the index and method pages | 37 |
| Findings, including the landing page | 15 |
| Downloads | 30 |
| Home, search, glossary, method, gold, residue, figures and evidence | 8 |

All 65,669 HTML URLs in the build from the previous release resolve in the
preview. There are 100,715 reader shells. The largest is 7,950 bytes at
`/reports/5530/184100/`, below 24 KiB. The D256 allowance is 487,836,500
bytes. The preview uses 444,355,739 bytes.

### Cold first contentful paint

Medians of five fresh Chrome 159 contexts per page over local HTTP with
compression and byte ranges, cache disabled. The 390 px run uses 150 ms
latency, 1.6 Mbit/s down and 4× CPU slowdown. The 1280 px run is unthrottled.
The new 319 URL is a directory, so it does different work from D223’s reader.

| Page | 1280 px | 390 px |
|---|---:|---:|
| D223 baseline, report 319 | 40 ms | 576 ms |
| Theme 319 | 36 ms | 476 ms |
| Saying 29/292100 | 32 ms | 440 ms |

Chrome checked 66 pages at each width, including every case and finding.
The checks covered al-Jiʿrāna in the full text, mapping a disputed version to a
chain, Little’s case in both directions, the K10 bundle, the next collection
page and all seven standard citation systems. Arabic book aliases and Eastern
Arabic digits resolve through the same index. An absent number stays unmatched.
Long filenames, method formulas and case diagrams now fit or scroll inside
the page. The three tree diagrams render offline through Graphviz.

`make ci` passed 509 tests with one fixture-only skip. The full-corpus saying
suite passed all three tests, including the skipped one. The 57 full gold tests,
94 focused regression tests, `make site-fixture` and the old-release preview
check passed.

The CI-style build of 108,970 HTML pages from staged inputs took 47.51 seconds
and `make site-check` passed in 69.48 seconds, 1 minute 57 seconds together.
This excludes remote download, installation and deployment. Retain the
10-minute step and 15-minute job limits. Recheck on Pages after the pin.
