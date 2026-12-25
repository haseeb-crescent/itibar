# T7: the replication set

Published single-hadith isnād and isnād-cum-matn studies, their structural conclusions encoded before our tools
were run on the hadith (docs/prompts/ilal.md, step 7). Only the structure is compared: the common link or hub, the
branches judged independent, where the wording changed, and the dating. Verdicts on authenticity are never compared.

The [case index and waiting list](../../../reports/cases/README.md) track full-text access.
`little_2022.yaml` preserves the historical summary-based T7 comparison. The full-text pass uses
`little.yaml` and `idlibi.yaml`. Under D230–D231 `kind: catalogue` keeps T7 frozen and extends
the study, citation and hadith fields with corpus, depth, bundle, dives, texts and a list of cases.
Each case has an episode slug, groups, sample hadith IDs, comparison-text regexes, a match rationale
and page-specific claims. All studies sharing a slug must use the same groups and filters.
Pages start at one in the PDF file, with an episode file overriding the study file for chapter downloads.
Claims are paraphrases. Arabic patterns are search keys. No source documents are distributed.

Record a hub or partial link by name. A branch can specify its immediate teacher in `via`. A borrowed
route needs its proposed `source`. Optional `require` and `exclude` restrict a claim to a recension.
A wording marker is a regex, dates use AH intervals, and places use a city or region. Context rows
preserve qualifications and cited arguments without scoring them.
A study read without a PDF (`enc`) sets `file: null` and says in `access` how it was read. Its pages are the
printed ones, with `page_label` where the book uses roman numerals or the claim comes from a second work. `grade` keeps
the author's own term (CL, (S)CL, SCL, PCL, SPCL, SS). The page check skips it.
`juynboll_grades.yaml` (`kind: grades`) is not a study of one report. It lists the grades Juynboll gives other key
figures in his Encyclopedia, and only the comparison of common-link rules reads it.
`nafi_list.yaml` (`kind: list`) is the appendix of his 1993 article, one entry per tradition, and only the Nāfiʿ file
(`reports/cases/nafi_file.md`) reads it. In a claim, `blames` names the men a scholar makes responsible for a line,
`traced` gives his verdict on a pupil's version (`named`, `secondary` or `wrong`), and `region` the city he ties a wording
to. None of these is scored in the catalogue. Review the new pages and commit
before running `make case STUDY=<id>`. With the private shelf mounted, run
`uv run python -m itibar.cases.pages ~/Documents/itibar-pdfs <id>` to check its page locators,
or omit the ID to check every study. This extracts each cited physical page in memory and checks
any explicit `quote` field literally after folding whitespace. A searchable page does not verify
the interpretation. Read the paraphrases against the cited context before scoring.

## Classical accounts, for the worked cases

The worked cases (`itibar.cases`, `reports/cases/`, DECISIONS D218-) set a single-hadith study, or the classical account
of a hadith, against every layer of itibar. A classical account is encoded here like a study, with `kind: classical`:
`itibar.cases` reads it and T7 does not, so T7's committed result stays as it is. Its claims are quoted from committed
Shamela pages (`source/`, and `lists/source/` for al-Kattānī), matched word by word by `itibar.cases.quotes`; none is
typed.

| encoding | hadith | sources | status |
|---|---|---|---|
| `classical_innama.yaml` | «إنما الأعمال بالنيات» | Ibn Ḥajar, *Fatḥ al-Bārī* 1/11; Ibn al-Ṣalāḥ pp. 268-271; al-Kattānī pp. 25-27 | **encoded**; Juynboll's claims are in `enc.yaml` |
| `classical_man_kadhaba.yaml` | «من كذب علي متعمدا» | Ibn al-Ṣalāḥ pp. 268-269; *Fatḥ al-Bārī* 1/202-204; al-Kattānī pp. 28-30 | **encoded**; Juynboll's claims in *Muslim Tradition* are in `lie.yaml`; his *Encyclopedia* entries are not encoded |

`source/fath_1673.jsonl` and `source/salah_22870.jsonl` are the Shamela pages the encodings quote, fetched once through
the public read-only endpoint (https://mcp.shamela.ws), one JSON line per page (book, page id, printed citation, text,
footnotes).

The climb pilot in `climb/` uses the same catalogue cases and physical PDF pages.
The subdirectory isolates these from the frozen T7 and PR 28 discovery glob.
`levels` lists coexisting forms, `order` is earliest first, and `tier: ruling` cannot
supply a text match. Printed locators accompany physical locators. Search patterns
and source numbers are leads until anchored to specific corpus versions. Run
`python -m itibar.climb.pages ~/Documents/itibar-pdfs work` with the cited editions
named s.pdf and mo.pdf under work. For the scanned Schacht pages provide s.ocr
with each page preceded by PAGE and its physical number. The check accepts a
capital I read by OCR for the digit 1. No PDF or OCR is distributed.
