# itibar: definitions, methods and results

This is the full technical record behind the [README](../README.md) and the site's [method page](method.md): every
definition the code computes, with its classical source, the outputs, the checks and the result tables. Codes such as
D123 refer to the dated entries in [DECISIONS.md](../DECISIONS.md), which give the reason for each choice; section
names such as "PR 5" or "bucket 2" mark the stage of the work in which a definition was added.

## How AI was used

Language models did four research jobs. Every label names the model that wrote it.

- **English translations.** Most saying translations are by DeepSeek V4.1 Flash and Muse Ember 1.1. For 20,246 items
  an early check flagged, GPT-6.3 Astra chose one or wrote its own. Names, places, critics and the English first made
  for themes are by Claude Haiku 5.5 and Claude Sonnet 5.5, with Claude Opus 5.5 checking samples. Multilingual E5
  large, a text-similarity model, flagged readings to redo. Eighteen texts were corrected by hand. Human translations
  from HadeethEnc.com are shown wherever they exist.
- **The critics' case files.** Claude Sonnet 5.5 and GPT-6.2 Sol each labelled all 7,898 cases in four classical books
  of hidden defects (ʿilal): who narrated what, which version the critic preferred, and how sure he was. They
  agreed on the critic's first verdict 93.4% of the time; where they differed, GPT-6.2 Sol settled the case without
  knowing which model wrote which label.
- **The meaning labels.** Claude Sonnet 5.5 labelled whether 2,997 differences between versions change the meaning,
  Claude Opus 5.5 checked 140, and GPT-6.2 Sol labelled them again; the two agreed on 86.4%. The labels help weight
  differences in the second wording study.
- **The climb study.** Claude Sonnet 5.5 and GPT-6.3 Astra each judged whether two texts were the same report and who
  the speaker and teacher were, on candidates found by a word search and multilingual E5 large.

No person graded these labels, and a planned hand check of the case files was not done.

No independent-line count and no grade uses a model; both follow fixed rules. Sayings are grouped from their words
alone; the rule's one cut-off was chosen by testing it on 800 pairs of versions that Claude Sonnet 5.5 labelled.
The source database does not say how its themes were formed.

AI coding assistants (Claude Code and Codex) wrote most of the code, working from my briefs, which remain in the
repository history. The ideas behind itibar, including its questions, its methods and the design of each study, are my
own. Every number comes from that code and can be rebuilt from the source, the saved labels and the
[published grouping into sayings](METHODS.md#rebuilding-the-saying-layer).

## Results in brief

### Checked against the classical scholars

The textbook example, used as such by Ibn al-Salah, is *"Actions are only by intentions"*
(إنما الأعمال بالنيات). Ibn Hajar records that, through 'Umar, it passed through exactly one person
per generation for four generations, 'Umar → 'Alqama → Muhammad b. Ibrahim al-Taymi → Yahya b. Sa'id al-Ansari
(d. 143 AH), and only then spread to many students. On its chains through 'Umar, itibar finds
those same four narrators as the bottleneck on every route (κ = 1), with at least 25 students
below Yahya. The 6 chains in the data that break the pattern are each listed with the reason.

The gold set holds 22 structural cases like this from the classical literature: narrow reports that
classical works trace through specific narrators, and *mutawatir* reports carried by ten or more
companions; 22 more test the corroborated grade, the number class, the classical lists, the rules
on tadlīs, the unnamed companion and narrators whose standing depends on the link; 8 more are the critics' own claims
quoted from the texts (al-Ṭabarānī's tafarrud, al-Tirmidhī's ḥasan gharīb, ḥasan ṣaḥīḥ and «وفي الباب», al-Ḥākim's
«على شرط» and al-Dhahabī's correction of it); 5 more check the network over time, two of them against a dispute in
Western scholarship. The suite checks the recorded measurements, down to the exact narrators in narrow cases.
[Al-Kattānī entry 10 (K10)](../reports/gold.md) is a documented disagreement with the label.
Ibn al-Ṣalāḥ’s *mashhūr* describes fame. The count class differs, with 18 independent lines
in the full wording bundle and 19 in meaning.

### What it finds

**In wording**, 28,456 of 43,066 sayings with chains (66.1%) pass through a single person (κ = 1).
214 have ten or more independent routes, including 10 with only trustworthy narrators.
**In meaning**, the corresponding counts are 11,224 of 20,282 themes (55.3%), 511 and 49.

D134 builds clusters from words alone. A split can leave routes out, so use the saying as a
working floor for a particular wording and its theme as a ceiling. These are practical bounds
within the recorded material. A mistaken merge can still mix texts. The denominators differ
because a theme can contain many sayings. [Full counts](#results-at-a-glance-full-corpus).

Corroboration, the classical number class and the corpus checks of the mutawātir lists and the common
links are in; PR 5 made the corroborated grade follow the classical rules more exactly (attested
witnesses, Ibn Hajar's tiers of tadlīs, shawāhid filed as other reports, every weak narrator
covered); PR 6 reads an unnamed companion («a man of the Prophet's companions») as a companion, applies
narrators' standing on the link where the books make it conditional (a teacher, a student, the time of
hearing), and decomposes the remaining disagreement with the recorded grades by cause
([reports/residue.md](../reports/residue.md)). PR 7 decodes the recorded grades — a template read off the narrator table,
chain by chain, with the group taking its best chain ([reports/source_grade.md](../reports/source_grade.md)) — and tests the
machinery against the classical critics' own claims in the texts: al-Ṭabarānī's «no one narrated it from X but Y», al-Bazzār's
«we know it only by this route», al-Tirmidhī's ḥasan, gharīb and «وفي الباب» lists, al-Ḥākim's «on the condition of the two
Shaykhs» ([reports/verdicts.md](../reports/verdicts.md)). The network PR dates every chain by the book that first wrote it
down, separates oral transmission from the copying of books, and tests what three accounts of hadith transmission
predict about the network ([reports/network.md](../reports/network.md)). The predictions were committed first
([reports/network_predictions.md](../reports/network_predictions.md)). The text layer aligns every report's versions
([reports/text.md](../reports/text.md)), and 3b sets their wording against the chains, again with the predictions
committed first ([reports/wording.md](../reports/wording.md)); its second round counts only the differences that tell
and is confirmed once on a held-out half ([reports/wording_round2.md](../reports/wording_round2.md)). **Next:** the
site's wording view per report and pages for the corpus findings, and the move of heavy data to a Hugging Face
dataset. The
end products are an open dataset, a paper, and a queryable site.

## Technical summary

Corpus-scale isnad-bundle analysis. For every saying, companion report and theme in a 715,790-hadith corpus,
itibar overlays every chain into one graph from the Prophet to the books — the *isnad bundle* —
and computes its structure (width by generation, vertex connectivity at narrator-grade
thresholds, cut vertices, single strands, partial and common links, continuity), a mechanically
derived grade with a receipt — the best single chain (v1) and the classical ladder with
corroboration under two rulesets (v2) — the classical number class, Ibn Hajar's indicators
(qarāʾin), and corpus-wide checks of the classical mutawātir lists, the common links and the
chapters of the law. The name is the classical term for this operation: gathering all the chains
of a report to see what corroborates what.

**Design rule.** The machinery computes structure and derives grades mechanically from the
classical narrator verdicts, with a receipt for every number. It never issues a verdict of its
own, uses no ML, and its own outputs never use verdict words. Source labels (صحيح, ضعيف …) are
quoted in Arabic as the source's. Where the tradition has two readings, both are implemented as
selectable rulesets and both are reported. Knowledge yield (certainty vs probability) is not
computed: the qarāʾin are reported as flags and the conclusion is left to the reader.

The build briefs are [docs/prompts/bucket-1.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/bucket-1.md), its corrections in
[docs/prompts/pr-2.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/pr-2.md), [docs/prompts/bucket-2.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/bucket-2.md), its
corrections in [docs/prompts/pr-5.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/pr-5.md), [docs/prompts/pr-6.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/pr-6.md) (the
unnamed companion, conditional narrators, the residue) and [docs/prompts/pr-7.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/pr-7.md) (the recorded
grade decoded, the critics' own verdicts); the network brief is [docs/prompts/network.md](prompts/network.md); the text layer's (3a) is [docs/prompts/text-layer.md](prompts/text-layer.md); records carry `structure_version` (now 5) and
`derive_version` (now 5), both in `config/structure.yaml`. Every choice the data or the sources forced that the briefs did not settle
is in [DECISIONS.md](../DECISIONS.md); the source audit is [reports/audit.md](../reports/audit.md);
gold-set results are [reports/gold.md](../reports/gold.md); the disagreement with the recorded grades, tagged by
mechanical cause in three layers, is [reports/residue.md](../reports/residue.md); what the recorded grade is, decoded, is
[reports/source_grade.md](../reports/source_grade.md); the critics' claims and the scores against them are
[reports/verdicts.md](../reports/verdicts.md); the bucket-2 reports are
[reports/lists.md](../reports/lists.md), [reports/common_links.md](../reports/common_links.md),
[reports/chapters.md](../reports/chapters.md) and [reports/pools/](../reports/pools/); the reading behind the
shāhid overlap floor is [reports/shahid_inspection.md](../reports/shahid_inspection.md).

## The site

Browse [itibar on GitHub Pages](https://haseeb-crescent.github.io/itibar/). It is written for a reader who knows
no hadith terminology and wants to know, within a minute, how a report reached the books — with every number
and receipt one click further down for anyone checking the work ([docs/prompts/site-ux.md](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/site-ux.md),
DECISIONS D97–D105, D122).

* **Search** in English or Arabic: a few words of the hadith, a narrator's name, a book, or a book and number
  ("Bukhari 3138", "Muslim 1907a", "Abu Dawud 2201", "Malik 61/1"). Results carry the English title, the Arabic opening, the major collections, the independent
  lines and the classical term of the best chain; filter by topic, collection, grade and number class.
  **Browse** by topic, collection, notable narrator, or the famous reports.
* **A saying page** opens with the Arabic text and an English title where available, with the
  collections that record it; *At a glance* — sentences generated from the record (how many companions, how
  many independent lines with everyone and with trustworthy narrators only, the bottleneck, where it spreads,
  the rule-based grade of its best chain beside the lowest recorded chain code in that saying), each linked to the section that
  computes it; *How it reached the books* — the transmission tree as generations, named where few and grouped
  where many, with the independent lines drawn in colour and a filter in words (Everyone · Excluding abandoned
  narrators · Truthful and above · Trustworthy only) that says what changes; *Why this grade* — the best chain
  with each narrator's rating, the rule in one sentence, the weak point and the second chain that covers it;
  the books, every chain, the classical notes (with the critics' own remarks on the report, quoted from the
  corpus text, from `out/sayings/verdicts.parquet`), and *For specialists*: κ and κ_lower at each step, the cut
  vertices, common links, number class and dates, every receipt, the full graph and the record as JSON.
* **A narrator page** says who he was (English and Arabic names, generation, dates in AH and CE, where he lived),
  his rating on Ibn Ḥajar's twelve-step scale with its meaning, tadlīs and conditional rulings, his place in
  transmission, his main teachers and students, and what the critics said about him.
* **The glossary** defines every term the site uses, in plain English with the Arabic and its source; every
  term on a page shows its definition on hover or tap.
* **English.** Machine translations are a reading aid beside the Arabic. No research number uses them.
  English covers 43,242 of 43,243 saying openings and all 42,998 nonempty full texts selected
  from the best chains. One opening remains in Arabic. These are page counts including exact reuse.
  The new readings carry the model name (DeepSeek V4.1 Flash 1214, Muse Ember 1.1 Free or GPT-6.3 Astra).
  Human titles from HadeethEnc take precedence where available. See the [selection and checks](../translations/SAYINGS.md).
* **Links.** `/reports/<gid>/` lists sayings by distinct member count, their companions, κ in meaning and unplaced chains.
  A lone saying also appears there. `/reports/<gid>/<anchor>/` identifies `c<gid>-<anchor>`.
  “Read the full text” uses the version carrying the best single chain, starting at the companion’s narrative.
  Standard references link to Sunnah.com beside the hadith-kg number. Only exact crosswalk
  hits enter standard-number search.

The [Hugging Face dataset](https://huggingface.co/datasets/HacCH/itibar) is the source for the site’s
evidence. GitHub Pages builds from `config/site.yaml`’s dataset commit. Report and narrator pages
answer in HTML. The browser loads the tree, chains, receipts, wording, classical identity,
al-Mizzī audit, disputes, list entries, studies and dated networks as needed. The Dataset page shows file checksums and row counts, and Findings
links the committed plain-words passages and regenerated figures to their rows.

```bash
uv sync --frozen
make site site-check
uv run python -m http.server 8000 --directory site/dist
```

Run `make ci` and `make site-fixture` to use the committed fixture. To publish on the Mac with the
existing outputs, export `ITIBAR_OUT_DIR` and `ITIBAR_PARQUET_DIR` for the source checkout. From a
clean worktree, run `make publish` with an active Hugging Face login. `make publish-prepare` stages
the same files in `$ITIBAR_OUT_DIR/publish/` for inspection. The first publication prints the
immutable Hugging Face commit to put in `config/site.yaml`. Subsequent publications upload files
whose checksums changed, and the site advances when its pin changes. `.env.example` describes the
optional `HF_TOKEN` environment variable.

For a new evidence section, add its declaration to `config/site_sections.yaml`. A table template
declares its display columns as `{field, title, arabic}` entries. Publish the new data, then run
`make publish-sections SECTION_REVISION=<new dataset SHA>` to let the already deployed reader
show additional sections against that immutable release. See the [reading-layer brief](https://github.com/haseeb-crescent/itibar/blob/75150f007992a9463517d905d26242fb5724195a/docs/prompts/site-ux.md)
and [DECISIONS](../DECISIONS.md#site).

## Rebuilding the saying layer

The saying layer in `itibar-sayings-v1` is the build of 6 December 2026, with 43,243 sayings. `make text` at this commit
gives 43,119. A fix of 7 December (D158) merges 124 of the published sayings into 108 others, in 105 of the 20,745 themes.
Nothing else moves.

The published build is kept because other things rest on it:

- the address of every saying's page, and the links between pages;
- the English for each saying, and the tables by saying under `sayings/`;
- [the network one saying at a time](../reports/network_units.md) and the counts by saying in
  [the common-link comparison](../reports/common_link_rules.md);
- the ʿilal links as rebuilt on 16 December, and the ʿilal comparisons by saying.

Two sets of results use the later grouping instead: both wording studies, and the ʿilal links and tests as first
registered. In those 105 themes a saying's wording results can cover more versions than its page does.
[reports/text.md](../reports/text.md) also counts the later grouping.

To work from the published build, take `texts`, `units`, `sites` and `coverage` from the dataset instead of running
`make text`.

After `make bundles text`, run `make sayings saying-english verdicts lists gold`.
Use `out/sayings/index.parquet` for one row per saying, with page URLs and paired counts.
The English step matches the committed HadeethEnc data locally. Run `make translate-status` to count
coverage with the saved machine translations and exact reuse (D258). With PR 27 and the existing
ʿilal and wording outputs present, `make saying-ilal` regenerates the post hoc comparisons.
None of these targets runs the full network. `make ci` exercises the pipeline on a sample.
Its text frequencies differ from the corpus, so `make gold-membership` freezes only gold chain
assignments from the full run. CI recomputes every assertion and separately compares the sample
builder’s assignments with its own network units.

## Reproduce from scratch

Requires [uv](https://docs.astral.sh/uv/) (Python 3.12 is fetched by uv) and Graphviz (`dot`) for rendering.

```bash
make data      # download hadith-kg.db (pinned revision, sha256-checked) -> data/; Parquet + DuckDB -> data/parquet/
make audit     # reports/audit.md; regenerates the label listing in config/grades.yaml
make bundles   # out/words.parquet, out/matn_*.parquet, out/bundles/, out/records.parquet, out/chains.parquet (~2 min)
make stages    # out/stages/: the PR 5 and PR 6 changes applied cumulatively, for audit §11.1 (~15 min)
make narrators # out/narrators.parquet, out/narrator_links.parquet, reports/common_links.md, figures/fig4_cl_death_years.*
make lists     # lists/*.yaml from lists/source/, lists/candidates.csv, lists/confirmed.csv, reports/lists.md, fig3
make mudallisin  # lists/mudallisin.yaml, lists/mudallisin_candidates.csv, lists/mudallisin_confirmed.csv
make conditional # lists/conditional.yaml, lists/conditional_candidates.csv, lists/conditional_confirmed.csv (PR 6)
make chapters  # reports/chapters.md, figures/fig5_chapter_census.*
make pools     # reports/pools/mahdi.*, reports/pools/dajjal.* (the two topic-subtree case studies)
make source-template  # out/source_template.parquet, reports/source_grade.md, reports/source_templates.csv (PR 7)
make verdicts  # out/verdicts.parquet, out/critics/, reports/verdicts.md, reports/verdicts_survey.csv, fig7 (PR 7)
make residue   # reports/residue.md, figures/fig6_residue.* (PR 6, three layers since PR 7)
make network   # out/books.parquet, out/network/, the network columns of out/records.parquet (~7 min; needs the above)
make network-variants  # out/network/variants/: every variant in config/structure.yaml (~40 min)
make network-report    # the predictions scored; reports/network.md, figures/fig8–fig13
make cases-borrow      # the borrowing measure, its corpus and bench distributions: reports/cases/borrowing.* (D220)
make case STUDY=little_2022   # one worked case: reports/cases/<slug>.md and data/<slug>.json (D221); `make cases`: all
make gold      # reports/gold.md + gold tests
make test      # unit tests, gold set, corpus gates
make figures   # figures/fig1_kappa.*, figures/fig2_width_by_tabaka.* (+ CSV of every plotted number)
uv run itibar show 319     # a record as a readable card (Arabic text, names, numbers, receipts v1 and v2)
uv run itibar render 319   # figures/bundles/group_319.svg
uv run itibar pool --topic 28661          # pooled bundle: --groups g1 g2 …, --topic <topics.id>, --entry kattani:2
```

`make ci` runs the whole pipeline and test suite on the committed fixture
(`tests/fixture/parquet`, 364 groups with the topic nodes above them and the full corpus's matn idf, 7.5 MB; regenerate with
`make fixture`) — what GitHub Actions runs, with no download. `make lists-fetch` re-downloads the
al-Kattānī text from Shamela's public read-only MCP server (`https://mcp.shamela.ws`); its output,
`lists/source/kattani_7016.jsonl`, is committed so `make lists` needs no network; likewise `make
mudallisin-fetch` (Ibn Hajar's *Ṭabaqāt al-Mudallisīn*, `lists/source/mudallisin_1186.jsonl`) and `make
provenance-fetch` (the Taqrīb sample, `lists/source/taqrib_sample.jsonl`). `make book-compilers` recomputes the
derived `book_compilers` table after a config change. `make shahid-inspection` regenerates
`reports/shahid_inspection.md` from the committed labels. On the fixture's groups the records are identical to the full run, except where a v2 grade rests on a
witness from a sibling group the fixture does not carry — since PR 6 only the `siblings` variants, on 12 of its 347 groups with chains (it carries the siblings of the gold entries that
assert one, and the full corpus's idf for its matns; DECISIONS D58).
Output values are identical across processes and hash seeds. The row order of a few tables, and the order of the chain
ids listed in a cell, can differ between runs.

The source database is read-only input: opened `mode=ro&immutable=1`, never modified, never
committed. Revision and digest are pinned in `config/source.yaml`.

## Data and provenance

### Reading the two levels and the references

Read a theme as a count in meaning and a saying as a count in wording. The saying is
a working floor and the theme a ceiling. A split can hide routes and a mistaken merge
can mix texts. For a list wording, D257 counts the union of chains in supporting
sayings. The recorded grade belongs to the theme. For the saying we reconstruct
a comparison from the lowest recorded chain code.

Edition numbers come from [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api/tree/df57907be35291c91ad6a6691180e22ca9920784)
(Unlicense, pinned at `df57907be35291c91ad6a6691180e22ca9920784`). Only the crosswalk
is distributed. It preserves all parts of a range and displays the first citation.
The Muwaṭṭaʾ uses Sunnah.com book/hadith numbering. Unmatched records retain their
hadith-kg numbers. See [coverage and controls](../reports/numbering.md).

Input: [emadjumaah/hadith-kg](https://huggingface.co/datasets/emadjumaah/hadith-kg), file
`hadith-kg.db` (CC-BY-4.0), built by [emadjumaah/hadith](https://github.com/emadjumaah/hadith)
(`build_hkg.py`, `clean_hkg.py`, `finalize_hkg.py`, `DATA_REPORT.md`). **Known limitation:** the
upstream build reads a 2017 MongoDB dump of an Arabic hadith project it does not name, plus a
meaning-groups CSV; narrator resolution, meaning grouping, the narrator grades and the recorded
hadith grades are that project's, not ours.
That project is most likely Jawāmiʿ al-Kalim, the hadith database Islamweb publishes for Qatar's Ministry of
Endowments: Mairaj Syed's [Hadith Network Project](https://mairajsyed.faculty.ucdavis.edu/?p=130) works from it, and
its count of 49,845 transmitters matches the corpus's 49,844 to one. Neither side has confirmed this yet.

**Whose verdicts the narrator labels are** (PR 5, audit §11.7). A sample of 40 narrators of
al-Bukhārī or Muslim, checked against Shamela's *Taqrīb al-Tahdhīb* and *Taḥrīr Taqrīb al-Tahdhīb*
(Bashshār ʿAwwād Maʿrūf and Shuʿayb al-Arnaʾūṭ, 1997, which reprints each Taqrīb entry and adds its own
verdict after «بل:»), 29 of them read whole in both: where Taḥrīr revises Ibn Hajar the label is
Taḥrīr's revision (7 of 7; e.g. Muḥammad b. ʿAmr b. ʿAlqama, Taqrīb «محمد ابن عمرو ابن علقمة ابن وقاص الليثي المدني صدوق له أوهام», p. 499,
[8609/425](https://shamela.ws/book/8609/425), Taḥrīr «بل: صدوقٌ حسن الحديث، كما قال الذهبيُّ», 3/299,
[127715/1173](https://shamela.ws/book/127715/1173)); where it does not, labels other than the ṣadūq
level reproduce Ibn Hajar's wording (12 of 13); and the level-4 label «صدوق حسن الحديث» (5,649
narrators) is Taḥrīr's formula, written also where Taḥrīr kept Ibn Hajar's plain «صدوق» (5) or a
qualified «صدوق» (2), and twice for a verdict of another level («ثقة ورمي بالإرجاء», «لا بأس به»).
So for the Six Books' narrators the labels are **Taḥrīr al-Taqrīb's reading, normalized by the source's
editors** (not Ibn Hajar's Taqrīb as such); for the rest — the source grades 49,844 narrators, the
Taqrīb some 8,800 — they are **the source's own editors' verdicts**. No reliable per-narrator Taqrīb
membership test exists here (name matching only), so `in_taqrib` is not stored (D65). itibar redistributes only its derived outputs
(`out/`, `figures/`, `reports/`), under CC-BY-4.0 with attribution to hadith-kg
([DATA_LICENSE.md](../DATA_LICENSE.md)). Code is MIT.

Tables converted (`data/parquet/`): meta, books, rawis, alems, aqwal, meaning_groups, tarafs,
hadiths, hadith_rawis, hadith_ayas, sanads, sanad_rawis, topics; plus the derived
`book_compilers`. Not converted: `group_embedding` (ML vectors) and `sqlite_stat1`.
`data/parquet/hkg.duckdb` holds a view per table for ad-hoc SQL.

## Definitions

All parameters live in `config/` (`grades.yaml`, `structure.yaml`, `source.yaml`).

### Narrator grade ordinal — `config/grades.yaml`
`rawis.rank_no` is Ibn Hajar's twelve-level scale from *Taqrib al-Tahdhib* (verified in the
audit): 1 companions, 2 `ثقة ثقة`/`حافظ`, 3 `ثقة`, 4 `صدوق`, 5 `صدوق يهم`…, 6 `مقبول`, 7 `مجهول الحال`,
8 `ضعيف`, 9 `مجهول`, 10 `متروك`, 11 `متهم بالكذب`, 12 `كذاب`/`وضاع`. Higher is weaker.

    ordinal(narrator) = 13 − rank_no        (1 ≤ rank_no ≤ 12; companions = 12 at the top)
    ordinal = 0                              (stubs, rank_no 0; the unnamed-person placeholder)

Break markers are not narrators and have no ordinal. Every observed label (499) is listed with
its count and ordinal under `labels:`. Each level also carries a **code** on the source's own
grade scale (0 صحيح, 1 حسن, 2 ضعيف, 3 شديد الضعف, 4 متهم بالوضع, 5 موضوع): levels 1–3 → 0, 4 → 1,
5–9 → 2, 10 → 3, 11 → 4, 12 → 5; unknown → 2 (the classical map, `derive.codes: classical`). The source's own template
codes levels 4–6 alike as 1 (`code_source`, `derive.codes: source`; PR 7, *Definitions added in PR 7*); every code is
stored under both maps.

**Companion** = rank_no 1, minus the labels that deny companionship (`لم تثبت له صحبة`, `له إدراك`, `لها إدراك`),
plus any narrator carrying a label in `companion.label_overrides` (`صحابي صغير`, `صحابية صغيرة`) whatever
its rank_no — 11 young companions the source puts at rank_no 3–4. Companionship only: their ordinal
still follows rank_no. Disputed companionship (`مختلف في صحبته`) follows rank_no (DECISIONS D33).

### Bundle B(g) — `itibar.bundle`
For meaning group *g*, every chain (`sanads`) of every hadith with `hadiths.group_id = g`.

| node | meaning |
|---|---|
| `P` | PROPHET, virtual source |
| `r<id>` | a narrator (`rawis.id`) |
| `m<student>\|<teacher>` | an unnamed person (`اسم مبهم`, id 1131): one node per (student, teacher) context |
| `g<sanad>.<pos>` | a break marker (`موضع إرسال` irsal, `موضع انقطاع` inqita', `موضع تعليق` ta'liq): one per chain occurrence, **never traversable** |
| `c<author_no>` | the book's compiler (`books.author_no`) |
| `b<book_id>` | a book record (sink, never cut) |

Edges run teacher → student: `sanad_rawis` pos+1 → pos; pos 0 → compiler → book; and P → the
last narrator only when it is a companion. Chains not ending in a companion are kept and flagged
**mursal**; they get no P edge. **Book roles** (per chain): the book's compiler at pos 0 — or its
**book transmitter** at pos 0 and, after him, the compiler at pos 1 (D62) — is exempt from grade
thresholds on his edges into the book and excluded from the chain grade; his other occurrences are
ordinary narrator occurrences. Self-loops (same narrator at adjacent positions) are dropped and
counted. Each edge stores its `(sanad_id, book_id)` occurrences and, per occurrence, the
transmission word (below). Output: `out/bundles/{nodes,edges}/bucket=<group_id // 1000>/`.

### Layers
`layer(v) = rawis.tabaka` when usable. Fallback (recorded per node in `layer_source`): when tabaka
is missing (0), or when it puts the narrator more than one layer *before every one* of his
resolved teachers (`max_backward = 1`), `layer(v) = 1 + max(layer of resolved teachers)` — depth
propagated from P at layer 0 in topological order. `tabaka` runs 0–38 (the audit shows 1–12 follow
Taqrib's layering and 13–38 extend it, about 25 years per layer).

### On path, width profile
A node is **on path** if it lies on at least one P → book route (reachable from P and co-reachable
to a book, at threshold *everyone*).

    width(L) = |{ narrators v on path : layer(v) = L }|

`width_profile` keeps every layer; `width_taqrib` keeps layers 1–12 only (`layers.taqrib_max_layer`).
Layers 13–38 are later compilers and quoters: their width counts how many books carry a report,
not how it was transmitted (DECISIONS D34).

### κ (kappa) and thresholds
Node-split max flow from P to a super-sink T joined to every book; every narrator, unnamed person
and compiler node has capacity 1; P, books and T are never cut. By Menger's theorem

    κ = min |C| over node sets C separating P from T = max number of internally vertex-disjoint P→T routes

Stored: κ, one minimum cut (`cut_set_*`) and one maximum set of disjoint routes
(`disjoint_routes_all`); the routine asserts |cut| = number of routes. `kappa_θ` is κ on the graph
of threshold θ:

| column | θ (ordinal) | keeps Taqrib levels |
|---|---|---|
| `kappa_all` | 0 | everyone, including undescribed and unnamed narrators |
| `kappa_above_matruk` | 4 | 1–9 (drops matruk, muttaham, kadhdhab/wadda') |
| `kappa_saduq_up` | 9 | 1–4 |
| `kappa_thiqa_up` | 10 | 1–3 |

**A trust threshold keeps whole chains** (structure version 6, `structure.threshold_rule: attested`,
D123). The graph of θ is the merged graph of the chains in which every narrator passes θ, and of no
other chain. Who passes: a narrator in a book role is exempt in the chains where he holds it (his
other occurrences are graded like anyone's); a break marker fails; an unnamed person fails unless he
is the group's accepted unnamed companion at the top (level 1); anyone else passes when his ordinal
is at least θ (`structure.narrators_pass`, the same test as the network's `attested` variant). A
link that fails the continuity rule does not drop its chain: that test rests on uncertain years and
resolved names, and stays a κ_lower hypothesis. Everything θ produces is computed on this graph: κ,
its cut and routes, the cut vertices (`cut_vertices_<θ>`), κ_lower's hypotheses, corroboration's
floor graph, each edge's `threshold_mask` (the drawn trusted tree), and the chain each receipt cites
for a link (one that passes θ). `all` is the bundle itself: it removes only break markers, which are
one node per chain occurrence; common links are found at `all` only, so they do not move.

A narrator who fails takes his whole chain with him. The links above him reach us only through him;
the links below him end at his student, and could join a line only through another chain's route
above that student, while their own chain says the student had the report by a different route. The
critics treat two students who disagree about the route above their teacher as a conflict to
resolve, not as support. Until version 5 a threshold removed the failing narrators from the merged
graph and kept every link between the rest, including links only a removed narrator reported; the
merged graph joined them to other chains and drew lines no source records. In «إنما الأعمال
بالنيات» (group 319) that made two trusted lines at `thiqa_up`, the second through Zayd b. Aslam →
Mālik, which only ʿAbd al-Majīd b. Abī Rawwād (level 5) reports; whole chains give one, through
ʿUmar. Records keep version 5's count as `kappa_node_θ` (audit §13).

### κ_lower
κ_lower is the minimum of κ over three stated hypotheses — same-name clusters merged, unmerged,
and continuity-incompatible links removed. It is a lower bound under those hypotheses, not a
guarantee. Cross-name misresolution that the continuity rule does not catch remains an
unquantified upward bias on κ; `tests/gold/gold.yaml` lists the instances found.

    κ_unmerged_θ = κ_θ on the bundle with stubs dropped
    κ_merged_θ   = κ_θ with stubs dropped, each same-name cluster (same name + nickname, the 421
                   clusters) merged into one node of min ordinal, unnamed persons merged per student
    κ_nocompat_θ = κ_θ with stubs dropped and every edge the continuity rule marks incompatible removed
    κ_lower_θ    = min(κ_unmerged_θ, κ_merged_θ, κ_nocompat_θ)

At a trust threshold each hypothesis keeps the chains in which nobody fails by its own account (a
stub fails; when merged, a narrator fails when his cluster does). The nocompat graph then removes the
rejected links themselves; a rejected link never drops its chain (D123).

`kappa_nocompat_θ` is stored as its own column; `kappa_lower_source_θ` ∈ {unmerged, merged,
nocompat} names the first hypothesis attaining the minimum in that order. Removing edges never
raises κ, so `nocompat` there means removing incompatible links lowered κ below both other graphs.
Merging is not monotone — it can splice a dead-end half-route of one person onto a half-route of
another — which is why the unmerged graph is in the minimum; `kappa_lower_splice` names thresholds
where merging raised κ (none in the current data). At *everyone*, κ_lower < κ in 2,447 groups
(nocompat in 2,443 of them, merging in 1); 1,022 groups with κ ≥ 1 have κ_lower = 0.

### κ = 0 and `kappa_zero_reason`
κ = 0 means **no unbroken companion-ending route in this data**, not no support. Every group with
κ_everyone = 0 (or no chains) gets one reason, by precedence:

| `kappa_zero_reason` | meaning | groups |
|---|---|---|
| `no_chains` | the group has no chains | 463 |
| `no_companion_end` | no chain ends in a companion (irsal marker, unnamed person not designated a companion, non-companion, stub) | 2,448 |
| `broken_only` | companion-ending chains exist, every one containing a break marker | 426 |
| `other` | a continuous chain exists yet no P → book route survived (gated at 0) | 0 |

Per group: `n_chains_companion_end`, `n_chains_broken` (any break marker), `n_chains_connected`
(companion end, no break marker). A route can exist without a continuous chain when chains broken
at different places cover each other (13 groups; DECISIONS D31). The audit (§9) lists the books
behind each reason and cross-tabulates reasons against the source's recorded group grade.

### Cut vertices
Narrator (or compiler) nodes on **every** P → book route: the dominators of T in the on-path graph,
ordered from P down (`cut_vertices`, and `cut_vertices_<θ>` per threshold). Non-empty iff κ = 1.

### Single strand
A narrator on path with a narrator-role occurrence, exactly one on-path in-neighbour through his
narrator-role occurrences, and exactly one on-path out-neighbour (his edge into his own book counts as
one). A narrator present only as compiler or book transmitter is neither a single strand nor a
branching point.

### Partial common link (k), common link
Compiler roles are per edge (structure version 4, D61). A branch of *v* (an on-path out-neighbour *w*)
*qualifies* if *w* is a compiler or book node, or *w* compiled (or transmitted) the report from *v* in
that occurrence (`role_in`), or the sub-bundle reachable from *w* contains a narrator with a narrator
role that is not a single strand.

    PCL_k = { v : #qualifying branches(v) ≥ k }          (k = 2, 3)
    CL    = { v ∈ PCL_2 : no other PCL_2 node can reach v }   (all reported; cl_in_cycle flags ties in a cycle)

So Mālik with the *Muwaṭṭaʾ* and one student who carries the report into another book has two
qualifying branches. Structure version 3 made a compiler's whole node terminal (D14, D51).

This is the project's own rule. It is not Juynboll's, and neither is `PCL_3`.

The site calls this one the **first split** and Juynboll's the **common link** (D271). This file, the reports and the
stored columns keep the names they had: `common_links` is ours, `common_links_juynboll` his.

**Juynboll's rule** (`config/common_link.yaml`, D266) asks for more. It is defined beside ours in
`structure.branching`:

    students(v)  = everyone (a narrator, an unnamed person, or a compiler who heard from v) whose direct teacher
                   is v in a narrator-role occurrence on path. v's edge into his own book is not a student
    point_p(v)   = v has at least p students
    CL_(m,p)     = { v with at least m students who are point_p : no other such narrator can reach v }

- `juynboll` = (3, 2). This is his: his *Encyclopedia of Canonical Ḥadīth* (2007) calls a pupil with "two or more
  pupils" a partial common link (p. xx) and asks for three of them (pp. xxi–xxii).
- `juynboll_strict` = (3, 3), the rule as Motzki and others report it, kept as robustness.
- A thin strand (one student, one pupil, one book) counts for ours and not for his. His common link always has
  two qualifying branches, so he is always one of our `PCL_2`: the same man as ours, or someone below him.
- `common_link_rule: itibar` stays the default, because every committed prediction was registered against it. The
  records carry his links beside ours (`common_links_juynboll`), and the site shows both.
- His books (`juynboll_sources`, D267) are the Six Books with al-Nasāʾī's *Kubrā*, Mālik's *Muwaṭṭaʾ* in Yaḥyā
  b. Yaḥyā's recension, and Ibn Abī Shayba's *Muṣannaf*.

`python -m itibar.network --variant juynboll` (or `juynboll_strict`, `juynboll_sources`, `itibar_sources`) runs the
whole network under another rule or on his books, and `network_units --variant` does the same for single sayings. In
a run on his books, the date a route was first written stays the corpus's. Every result that depends on where the
common link sits is set side by side in [reports/common_link_rules.md](../reports/common_link_rules.md)
(`make common-link-rules`). Its predictions were committed first
([common_link_rules_predictions.md](../reports/common_link_rules_predictions.md)).

### Corrected chains
`config/chain_corrections.yaml` lists chains whose stored narrators contradict their own text, each with its
evidence (D269). `data.views()` and `data.chain_table()` apply them when the tables are read, so the source files are
never changed and `correct=False` gives the source as it is. The held-out runs registered before D269 keep the data
they were run on.

### Bypass paths
Number of P → book paths in the on-path graph that avoid every common link (DP over a topological
order; on the 322 cyclic bundles over a deterministic acyclic reduction, flagged
`paths_on_acyclic_reduction`; saturating). Zero iff the common links form a cut. `bypass_chains`
counts attested continuous chains avoiding them; `paths_total` is the unrestricted count.

### Terminus
`death_year` of each common link and each cut vertex, with `death_year_raw` beside it (ranges such
as `130 - 121` are kept raw, never parsed by us).

### Continuity (per edge u teacher → v student) — `structure.link_continuity`
    years    when death(u) and birth(v) are both known:
             compatible iff death(u) − birth(v) ≥ min_hearing_age (5), else incompatible
    tabaka   otherwise, when both tabakas are known:
             compatible iff tabaka(v) − tabaka(u) ∈ {−1, 0, 1, 2, 3, 4}, else incompatible
    unknown  otherwise
The basis is stored beside the verdict (`continuity_basis` per edge; `n_edges_incompatible_years`,
`n_edges_incompatible_tabaka` per group). −1 is a senior narrating from a junior (*riwayat al-akabir
'an al-asaghir*). The keys are `config/structure.yaml: continuity.min_hearing_age, tabaka_window`;
the brief's {0,1,2} window is reported in the audit (it flags 36% of all links, including canonical
ones — DECISIONS D9, D32). Of 3.74M chain links, 1.6% are incompatible (0.9% by tabaka, 0.7% by
years). One function serves bundle edges, the nocompat graph and the `drop_incompatible` scope.
Continuity enters only κ_nocompat (hence κ_lower), never κ itself or the derived grade.

### Transmission words and mu'an'an by a mudallis — `itibar.words`
For a chain whose narrators can be matched to the hadith's inline mentions (`hadith_rawis`, sanad
part only; *exact* for single-chain hadith, *in-order subsequence* otherwise), the word before
each narrator's mention is recorded: `word_raw` (the one or two tokens before the mention, as
written) and `word` (the last recognised transmission token in the text between the previous
mention and this one, diacritics stripped — normalization v1). The word before the **teacher's**
mention is how the student received from him, so for edge u → v:

    muanan_mudallis = has_tadlis(v) = 1 and word(before u's mention) ∈ {عن, أن, قال}

per occurrence; per edge `yes` if any occurrence qualifies, `unknown_word` if *v* is a mudallis and
no occurrence has a word. 85.8% of narrator links get a word.

### Derived grade v1 — `itibar.derive`
    chain ordinal  = min ordinal over the chain's narrators, excluding the positions in a book role (the
                     compiler at pos 0; or the book transmitter at pos 0 and the compiler at pos 1)
    chain code     = code(chain ordinal); if the chain does not reach P through a companion or contains a
                     break marker, code = max(code, 2)                       (structure.yaml: derive.discontinuity_cap_code)
    best chain     = max chain ordinal among continuous companion-ending chains (all chains if none; flagged)
    group grade    = best chain's ordinal, Taqrib level and code
v1 ignores corroboration; derived grade v2 (below) applies it and keeps every v1 column. `receipt` is an
ordered JSON list of `{check, rule, data, result}` steps. `widest_path_ordinal` (the best threshold
with any route, which may join two passing chains at a narrator they share, D123) is stored beside the attested
best chain.

### Comparisons (never overwriting a recorded value)
Per chain (`out/chains.parquet`): `agree_full` = our weakest link over the whole stored chain equals
`sanads.max_rank` (which includes pos 0); `agree_derived` = the same excluding the book-role positions, with
`disagreement_class` (`compiler_strictly_weakest`, `book_role_strictly_weakest`). Per group: `agree_derived_vs_group` (vs `meaning_groups.matn_no`),
`agree_derived_vs_hadith_mode` (vs the modal `hadiths.matn_no`).

### Companions
`companions` = companions narrating directly from P on an unbroken route to a book;
`companions_chain_end` = distinct companions ending any chain (comparable to the source's
`sahaba_qty`, stored beside it); `companions_upstream_def` = upstream audit's rule (label exactly
`صحابي`); `companions_on_path` = every companion on a route, including one narrating from another.

## Definitions added in bucket 2

Every rule below is quoted from the classical text it encodes, with the Shamela page, so the
README can be checked against the books (the excerpts were fetched from Shamela and matched
character for character against the page text; editors' footnote numbers are dropped). Where a
source differs from the brief's attribution, the difference is stated and recorded in DECISIONS.

### Narrator levels (Taqrīb al-Tahdhīb) — `config/grades.yaml`
`rawis.rank_no` is Ibn Hajar's twelve levels (the labels on them are Taḥrīr al-Taqrīb's reading for the
Six Books' narrators and the source's editors' for the rest: *Data and provenance*). His introduction, as reproduced in *Taḥrīr Taqrīb
al-Tahdhīb* 1/52 ([127715/52](https://shamela.ws/book/127715/52); Shamela's copy of the *Taqrīb*
itself, book 8609, begins after the introduction):

> الخامسة: من قَصُرَ عن الرابعة قليلا، وإليه الإشارة: بصَدُوق سيء الحفظ، أو صدوق يَهِم، أو له أوهام، أو يُخطِئ، أو تَغيَّر بأخَرةٍ …
> السادسة: مَن ليس له من الحديث إلا القليل، ولم يثْبُت فيه ما يُترك حديثه من أجله، وإليه الإشارة بلفظ: مقبول، حيث يتابع، وإلا فَليِّنُ الحديث.
> السابعة: مَن رَوَى عنه أكثرُ من واحد ولم يُوثّقْ، وإليه الإشارة بلفظ: مستور، أو مجهول الحال.

**What the reports call *distrusted*.** In the study reports, a *distrusted* narrator is one at levels 8–12 (weak, unknown, abandoned, accused of lying, liar) or with no level at all. That puts three different things together: men the critics judged weak or liars, men they did not know (level 9, *majhūl*, which is not a judgement that a man was weak), and men the source leaves ungraded. Ungraded men are likelier in late books, which the gradings cover less well. The public report calls the group *weak or unknown*. The prediction files keep the word as it was committed, and the paper counts the three separately.

### Weakness classes — `config/grades.yaml: weakness`

| class | members | why |
|---|---|---|
| light (repairable) | levels 5, 6, 7, 8; mursal; a tier-3 (or untiered) mudallis's uncovered muʿanʿan link | Nuzhat al-Naẓar's corroboration sentence (below) |
| unrepairable | level 9 (majhūl al-ʿayn); undescribed narrators, and unnamed persons below the companion slot not named elsewhere in the report; a tier-4/5 mudallis's uncovered muʿanʿan link (code ≥ 2) | Ibn Hajar: majhūl al-ʿayn is «كالمبهم», and «لا يُقْبَلُ حَديثُ المُبْهَم ما لم يُسَمَّ»; *Ṭabaqāt al-Mudallisīn* (PR 5, below) |
| fatal | levels 10, 11, 12; inqiṭāʿ and taʿlīq markers (an irsal marker anywhere but the top) | Ibn al-Ṣalāḥ: not every weakness is removed by other routes |

`light_includes_level_8: true` (switch: level 8 → unrepairable). Levels 1 to the ruleset's
`hasan_max_level` are not defects. *Nuzhat al-Naẓar* (ed. ʿItr, p. 105,
[1565/101](https://shamela.ws/book/1565/101)):

> ومتى تُوبعَ السَّيِّئُ الحِفْظِ بمُعْتَبَرٍ، كأَنْ يكونَ فوقَه أو مِثلَه لا دُونَه، وكذا المُخْتَلِطُ الذي لم يتميَّزْ والمستورُ والإسناد المُرسَلُ وكذا المُدَلَّس إذا لم يُعْرَفْ المحذوفُ منه: صار حديثُهم حَسَنًا لا لِذَاتِهِ، بَلْ وَصْفُه بذلك باعتبار المجموع من المَتابعِ والمتابَعِ

(the edition reads «باعتبار المجموع», not «بالمجموع» as the brief quotes). On the unknowns
(p. 101–102, [1565/97](https://shamela.ws/book/1565/97), [1565/98](https://shamela.ws/book/1565/98)):

> فإنْ سُمِّيَ الراوي وانفردَ راوٍ واحدٌ بالرِّواية عنه فهو مجهولُ العَيْن كالمُبْهَم … أو إِنْ روى عنه اثنانِ فصاعدًا ولم يُوَثَّقْ فهو مجهولُ الحال، وهو المَستُور … بَلْ يُقالُ: هي موقوفةٌ إلى اسْتِبانَةِ حَاله

The *Nuzha* does not say in so many words that the majhūl al-ʿayn is not repaired; it names the
mastūr, not him, among those repaired, and likens him to the mubham. Ibn al-Ṣalāḥ, *Muqaddima*
(ed. ʿItr, p. 34, [22870/31](https://shamela.ws/book/22870/31)):

> لَيْسَ كُلُّ ضَعْفٍ فِي الْحَدِيثِ يَزُولُ بِمَجِيئِهِ مِنْ وُجُوهٍ، بَلْ ذَلِكَ يَتَفَاوَتُ: فَمِنْهُ ضَعْفٌ يُزِيلُهُ ذَلِكَ بِأَنْ يَكُونَ ضَعْفُهُ نَاشِئًا مِنْ ضَعْفِ حِفْظِ رَاوِيهِ … وَكَذَلِكَ إِذَا كَانَ ضَعْفُهُ مِنْ حَيْثُ الْإِرْسَالُ زَالَ بِنَحْوِ ذَلِكَ … وَمِنْ ذَلِكَ ضَعْفٌ لَا يَزُولُ بِنَحْوِ ذَلِكَ

### Derived grade v2 (corroboration) — `itibar.corroborate`, `config/structure.yaml: derive`
Per chain c (derive version 3; each rule below is defined with its classical source in *Definitions
added in PR 5*):

    targets(c)      avoid: each_defect — one per light-defect position (a narrator of a light level, a
                    tier-3 mudallis's uncovered ʿan, an undescribed narrator when unknown = light) and one
                    for the mursal defect (mursal_rule ibn_hajar: nothing to avoid, any continuous witness
                    repairs it; shafii: the mursil); weakest | all_light_defects: one target, PR 4's set W
    witness(T)      an attested chain (one sanads row) other than c: continuous, light-or-better (no fatal
                    or unrepairable defect), carrying no node of T; from c's meaning group, else
                    (shahid_scope siblings) from a sibling group with matn overlap ≥ shahid_min_overlap
    corroborated(c) = every target has a witness
    witness_route_exists = the light floor's graph has a PROPHET -> book route avoiding each target (PR 4's
                    test, kept for the record; since D123 that graph holds only the floor's passing chains)

    rule                                                          code
    a fatal defect                                                v1 code, never upgraded   fatal
    an unrepairable defect                                        max(v1 code, 2)           not_repairable
    light defects, every one covered                              1                         hasan_li_ghayrihi
    light defects, one uncovered                                  2                         daif
    no defect, weakest level <= sahih_max_level (3)               0                         sahih_li_dhatihi
    no defect, weakest level <= hasan_max_level                   1                         hasan_li_dhatihi
      + a ḥasan-or-better witness (defect-free, continuous) avoiding
        each of the chain's ḥasan-level narrators                  0                         sahih_li_ghayrihi

    rulesets        ibn_hajar: hasan_max_level 4;  ibn_al_salah: hasan_max_level 5
    group v2 code   = the lowest v2 code over all chains; ties: continuous, higher chain grade, lower sanad_id

**Divergence class** of a witness, read off the deepest node it shares with c above the position it
covers (the group's summary witness is the one covering the topmost position; a witness from another
group is always a shāhid): c's own teacher there and the same companion → `mutabaa_tamma`; the same
companion higher up → `mutabaa_qasira`; another companion → `shahid`; for a mursal chain, a witness
through the mursil himself → `wasl`, else `shahid`. *Nuzha* (pp. 73–75,
[1565/70](https://shamela.ws/book/1565/70), [1565/71](https://shamela.ws/book/1565/71)):

> إنْ حَصَلَتْ للراوي نَفْسِه فهي التامَّةُ. وإنْ حَصَلَتْ لِشَيْخِهِ فَمَنْ فَوْقَه فهي القَاصِرَة … وإنْ وُجِدَ مَتْنٌ يُرْوَى مِن حديثِ صحابيٍّ آخَرَ يُشْبِهُه في اللفظ والمعنى أو في المعنى فقط فهو الشاهِد

On ṣaḥīḥ li-ghayrihi (p. 66, [1565/62](https://shamela.ws/book/1565/62)):
«وبكثرة طُرُقِه يُصَحَّح … ومِنْ ثَمَّ تُطْلَقُ الصِّحَّةُ على الإسناد الذي يكون حسنًا لذاته لو تفرَّدَ إذا تعدَّد».
Ibn al-Ṣalāḥ's siwāk example, the reason for the `ibn_al_salah` ruleset (p. 35,
[22870/32](https://shamela.ws/book/22870/32)):

> فَمُحَمَّدُ بْنُ عَمْرِو بْنِ عَلْقَمَةَ مِنَ الْمَشْهُورِينَ بِالصِّدْقِ وَالصِّيَانَةِ، لَكِنَّهُ لَمْ يَكُنْ مِنْ أَهْلِ الْإِتْقَانِ … فَحَدِيثُهُ مِنْ هَذِهِ الْجِهَةِ حَسَنٌ

He continues that, being narrated by other routes as well, the chain «صح … والتحق بدرجة الصحيح».
Al-Shāfiʿī's conditions on the mursal, the `shafii` switch (*al-Risāla* §§1265–1268, p. 462,
[8180/547](https://shamela.ws/book/8180/547)):

> فإن شَرِكَه فيه الحفاظ المأمونون فأسندوه الى رسول الله بمثل معنى ما روى كانت هذه دلالةً على صحة مَن قبل عنه وحفظه … ويعتبر عليه بأن ينظر هل يوافقه مرسِل غيره ممن قُبل العلم عنه من غير رجاله الذين قُبل عنهم

Records carry `code_v2_<ruleset>`, `rule_v2_`, `best_sanad_v2_`, `witness_sanad_v2_`,
`witness_attested_v2_`, `divergence_v2_`, `witness_route_exists_v2_`, `witness_cross_group_v2_`,
`witness_group_v2_`, `n_witnesses_v2_`, `agree_v2_<ruleset>_vs_group`, and `receipt_v2` (the rule that
fired, the positions to cover, every witness with its divergence and, for a cross-group one, the
sibling group and the overlap, per ruleset); `v2_differs_from_v1`, `v2_by_corroboration`. Sensitivity
runs on `ibn_hajar` with one switch changed are stored as `code_v2_alt_<name>` (`derive.variants`:
`weakest`, `all_light_defects`, `shahid_group`, `shahid_strict`, `tasrih_corpus`, `mudallis_union`,
`unknown_none`, `mursal_shafii`, `no_level_8`, `witness_not_below`). Chains carry the per-chain
verdicts, positions to cover, defect reasons and `notes_v2_` (why a would-be defect is not one: a
tier-1/2 or Ṣaḥīḥayn ʿan, a link heard elsewhere, an unnamed person named elsewhere). Nothing is
tuned to the recorded grades; agreement is reported in the audit (§11), **never gated** (D63).

### Number class — `config/structure.yaml: number_class`

    number_class       = the cut points on kappa_all: 1 gharib, 2 aziz, 3 .. N-1 mashhur, >= N mutawatir_count;
                         N = tawatur_n = 10; gharib_mutlaq when a companion is among the cut vertices (the
                         tafarrud is at the root, where the companion is), else gharib_nisbi
    gharib_cut_kind    = companion | narrator | compiler: the topmost cut vertex of a gharib group
    number_class_width = the width reading (diagnostic): width_number(L) = on-path narrators with a narrator
                         role at layer L, Taqrib layers 1..12; min_width = min over the layers that have any;
                         gharib_mutlaq when layer 1 has width 1

Tafarrud is one man through whom every route passes — a cut vertex — so the class is read on κ
(structure version 4, D60); the width reading treats every Taqrīb layer as a cut although routes
skip layers (D43) and is kept beside it. *Nuzha* (pp. 42–57, [1565/38](https://shamela.ws/book/1565/38) ff.): on the mutawātir,
«فلا معنى لتعيين العدد على الصحيح. ومِنْهم مَنْ عَيَّنه في الأربعة، وقيل في الخمسة، وقيل في السبعة، وقيل
في العشرة، وقيل في الاثني عشر، وقيل في الأربعين، وقيل في السبعين»; the mashhūr «ما لَهُ طرقٌ محصورةٌ
بأكثرَ من اثنين»; «العَزِيز: وهو ألّا يروِيَه أقلُّ من اثنين عن اثنين», with his example «لا يؤمنُ
أحدُكم حتى أكونَ أحبَّ إليه من والده وولده» (p. 50, [1565/46](https://shamela.ws/book/1565/46)); the
gharīb «ما يتفَرَّدُ بروايته شخصٌ واحدٌ في أيِّ موضِعٍ وَقَعَ التفرُّدُ به من السَّنَد», muṭlaq when the
tafarrud is at the root, «وهو طَرَفُهُ الذي فيه الصحابي», nisbī when in the middle. N = 10 is al-Suyūṭī's
criterion; his own statement is known here only through others: al-Kattānī quotes al-Azhār as «أن
كل حديث رواه عشرة من الصحابة فهو متواتر عندنا معشر أهل الحديث» (*Naẓm*, p. 16,
[7016/15](https://shamela.ws/book/7016/15)), and *Kashf al-Ẓunūn* describes his larger book as
«ما رَواهُ من الصَّحابةِ عَشَرةٌ فصاعدًا» (5/306, [259/3091](https://shamela.ws/book/259/3091));
al-Suyūṭī's *Tadrīb* gives only al-Iṣṭakhrī's «أَقَلُّهُ عَشَرَةٌ» (2/627). The other values
(4, 5, 12, 40, 70) are in `tawatur_n_alternatives` and in the audit's sensitivity table.

### Qarāʾin — flags only
`in_sahihayn` (a chain in al-Bukhārī or Muslim, `books.id` 1, 2), `in_sahih_class` (a chain in a
`tasnif_no = 1` book), `sound_distinct_routes` (κ_saduq_up ≥ 3), `huffaz_chain` (a continuous chain
whose every graded narrator is level ≤ 2, and `number_class` — on κ since PR 5 — not gharīb). *Nuzha* (pp. 52–55,
[1565/48](https://shamela.ws/book/1565/48)–[51](https://shamela.ws/book/1565/51)):

> وقد يَقَعُ فيها أيْ في أخبارِ الآحادِ … ما يفيد العِلْمَ النظريَّ بالقرائنِ على المُختار … منها: ما أخرجه الشيخانِ في صحيحيهما ممّا لم يبلغِ التواتُرَ … ومنها: المشهورُ إذا كانت له طرقٌ متباينةٌ سالمةٌ من ضَعْفِ الرُّواةِ والعِلَلِ … ومنها: المُسَلْسَلُ بالأئمةِ الحُفَّاظِ المتقنين، حيث لا يكونُ غريبًا

**Knowledge yield is not computed.** The schools disagree, and itibar reports the indicators only:
Ibn Ḥazm, «أن خبر الواحد العدل عن مثله إلى رسول الله صلى الله عليه وسلم يوجب العلم والعمل معا وبهذا
نقول» (*al-Iḥkām* 1/119, [10432/117](https://shamela.ws/book/10432/117)); Ibn Hajar, inferential
knowledge with the qarāʾin, as above; al-Nawawī against Ibn al-Ṣalāḥ, «أحاديث الصحيحين التي ليست
بمتواترة انما تفيد الظن» (*Sharḥ Muslim* 1/20, [1711/20](https://shamela.ws/book/1711/20)).

### The classical lists — `itibar.lists`, `lists/`
- **al-Kattānī**, *Naẓm al-Mutanāthir min al-Ḥadīth al-Mutawātir*, Shamela book 7016 (the Fez print
  of 1328 AH), fetched page by page into `lists/source/` and parsed into `lists/kattani.yaml`:
  308 entries (numbers 1–310 as printed; 84, 187, 265 absent; 238 and 267 printed twice, the second
  keyed `238b`, `267b`), 231 quoted wordings, 75 topics, 2 cross-references; per entry the page,
  URL, his numbered narrators, the names, and the works he cites (a fixed vocabulary).
- **al-Suyūṭī**, *al-Azhār al-Mutanāthira*: not in Shamela's catalogue or on usul.ai. al-Kattānī states
  he included every hadith of al-Azhār, marked «أورده في الأزهار من حديث فلان», with the companions
  al-Suyūṭī counted and without al-Suyūṭī's citations. `lists/suyuti.yaml` is reconstructed from those
  markers (111 entries; al-Kattānī counted 112) and says SECONDARY on every line of its header; a
  scan of a printed edition can replace it.
- **Matching** (`lists.NORMALIZE_VERSION` 1: diacritics, tatweel, alif/yā'/tā' marbūṭa and hamza
  carriers normalized): for each entry and each meaning group, containment = max over the member
  matns (`hadiths.nass[matn_start:matn_end]`) and the group's `nass` of the idf-weighted share of
  the entry's tokens present; opening = the entry's first 4 tokens occur contiguously; support =
  member matns with containment ≥ 0.8, relative to the largest among the candidates.
  score = 0.5·containment + 0.2·opening + 0.3·support. `lists/candidates.csv` keeps the top 5.
  **Auto-confirmed** only for a quoted wording of ≥ 4 tokens with score ≥ 0.85, margin ≥ 0.25 over
  the second candidate and ≥ 3 supporting matns; everything else is `needs_review`.
  `lists/confirmed.csv` is the mapping the report reads; `human` rows are the reviewer's and are kept
  untouched by `make lists`.
- **Wording bundles** (D257, post hoc). Within the confirmed themes, each saying with at least one
  version at ≥ 0.8 IDF-weighted containment carries the entry. No margin between siblings is required.
  We report the strongest single saying by κ and rebuild the union of all carrier chains.
- **Bins** at κ ≥ 10 (`all`). The bundle reaches ten in `wording`. In `meaning_only` the resolved
  bundle falls short and the theme or pool reaches ten. In `below` both fall short. A confirmed
  theme with no carrying saying gives `wording_unresolved`, whatever its κ. Meaning entries use
  only the theme or pool. Entries without a confirmed theme remain `unmatched`.

### Pooled bundles — `itibar.pool`, `itibar pool`
The bundle builder over the union of the chains of several groups (a list, a topic subtree via the
nested set, or a list entry's confirmed groups), with κ at every threshold, the width profile, the
number class and the companions. **A pool mixes distinct reports, so pooled κ measures tawātur in
meaning at the granularity of the pool, not of a wording.**

### Common-link census — `itibar.narrators`
`out/narrators.parquet`, per narrator: groups on path; as cut vertex at `all` and at `thiqa_up`;
as common link; as partial common link (k = 2); on a route that bypasses the group's common links
(`in_bypass` on the bundle nodes); in a compiler role; as a book transmitter only
(`groups_book_transmitter_role`; those groups are left out of his other counts); and, for a mudallis,
the share of his incoming links with a recovered word that are muʿanʿan. Compiler roles are per edge
(D61). Distributions of the common links' death
years and tabaka by collection class (groups with a chain in the Ṣaḥīḥayn / in a `tasnif_no = 1`
book / all) and the sanity check on al-Zuhrī, Qatāda, al-Aʿmash, Shuʿba and Mālik are in
`reports/common_links.md`. The same counts by Juynboll's rule stand beside ours (`groups_common_link_juynboll`, and a
second panel in fig4). On themes, 10,940 of our 21,447 common links are companions (51.0%), and 1,249 of his 6,419
(19.5%); the census by rule and set of books is in [common_link_rules.md](../reports/common_link_rules.md).

### Chapter census — `itibar.chapters`
For every level-1 (13) and level-2 (362) node of `topics`: the distinct groups under it; the share
with κ_all = 1 and with κ_thiqa_up ≤ 1; median κ_all; shares by number class; the share whose v2
grade differs from v1.

### κ with only the years-incompatible links removed
`kappa_nocompat_years_θ`: as `kappa_nocompat_θ` but removing only links the years rule marks
incompatible (both dates known). κ_lower still uses the all-incompatible graph; both are reported.

## Definitions added in PR 5

Each correction is a switch in `config/structure.yaml` whose PR 4 value is kept; `make stages` reruns the
pipeline with them switched on one at a time, cumulatively, and audit §11 tabulates what each moved.
The passages below were fetched from Shamela and matched byte for byte against the page text (edition
separators «(٠)» and footnote numbers dropped).

### 1. A witness is one attested chain — `derive.corroboration.witness: attested`
A mutābaʿa or shāhid is a narration recorded in a chain (*Nuzha* p. 75,
[1565/71](https://shamela.ws/book/1565/71): «وإنْ وُجِدَ مَتْنٌ يُرْوَى مِن حديثِ صحابيٍّ آخَرَ يُشْبِهُه في اللفظ والمعنى أو في المعنى فقط فهو الشاهِد»). A witness is therefore one `sanads` row,
continuous and light-or-better, carrying none of the positions it covers; a route spliced from
several chains in the union graph, accepted in PR 4, is not. Whether the graph had such a route is
still stored (`witness_route_exists`), so the paper can say how often it had a route but no chain
(D56).

### 2. Tadlīs in tiers — `derive.tadlis`, `lists/mudallisin*`
Ibn Hajar's *Ṭabaqāt al-Mudallisīn* (*Taʿrīf Ahl al-Taqdīs bi-Marātib al-Mawṣūfīn bi-l-Tadlīs*),
Shamela book 1186 (ed. al-Qaryūtī), is digitized into `lists/mudallisin.yaml` (number, tier, name as
printed, his note, page): «فجمله ما في كتابي هذا مائة واثنان وخمسون نفسا» (p. 15, [1186/11](https://shamela.ws/book/1186/11)). His five tiers
(pp. 13–14, [1186/9](https://shamela.ws/book/1186/9), [1186/10](https://shamela.ws/book/1186/10)):

> الاولى من لم يوصف بذلك الا نادرا كيحيى بن سعيد الانصاري … الثانية من احتمل الائمة تدليسه وأخرجوا له في الصحيح لامامته وقلة تدليسه في جنب ما روى كالثوري أو كان لا يدلس الا عن ثقة كإبن عيينة … الثالثة من أكثر من التدليس فلم يحتج الائمة من أحاديثهم الا بما صرحوا فيه بالسماع ومنهم من رد حديثهم مطلقا ومنهم من قبلهم كأبي الزبير المكي … الرابعة من اتفق على أنه لا يحتج بشئ من حديثهم الا بما صرحوا فيه بالسماع لكثرة تدليسهم على الضعفاء والمجاهيل كبقية بن الوليد … الخامسة من ضعف بأمر آخر سوى التدليس فحديثهم مردود ولو صرحوا بالسماع الا أن يوثق من كان ضعفه يسيرا كابن لهيعة

His ruling on the mudallis (*Nuzha* p. 85, [1565/81](https://shamela.ws/book/1565/81)): «وحكم مَنْ ثَبَتَ عنه التدليسُ إذا كان عَدْلًا ألَّا يُقْبَلَ منه إلا ما صَرَّحَ فيه بالتحديث على الأصح.»; a
contemporary's ʿan counts as hearing, «وعَنْعَنَةُ المُعاصِرِ مَحمُولَةٌ على السَّماعِ» (p. 125, [1565/121](https://shamela.ws/book/1565/121)),
«إِلَّا من المُدَلِّس فإنها ليسَتْ محمولةً على السَّماعِ. وقيل: يُشتَرَطُ في حَمْلِ عَنْعَنَةِ المُعاصِرِ على السَّماعِ ثُبوتُ لِقَائِهما أي الشيخِ والراوي عنه ولو مرَّةً واحدةً» (p. 126, [1565/122](https://shamela.ws/book/1565/122)).

    mudallis        a narrator the source flags (rawis.has_tadlis; mudallis_set: union adds every narrator
                    matched to the book); tier = his tier in the book, untiered_tadlis (3) when not matched
    his ʿan         the word before his teacher's mention in continuity.muanan_words (عن, أن, قال)
    tier 1–2        no defect
    in a Ṣaḥīḥ      a chain of al-Bukhārī or Muslim: no defect, whatever the tier
    covered         the same teacher -> student link carries a hearing word (حدثنا, أخبرنا, أنبأنا, سمعت and
                    their forms: words.py classes haddathana, akhbarana, anbaana, samitu) in another chain of
                    the report (tasrih_scope: group), or stands in a chain of the Ṣaḥīḥayn there; anywhere in
                    the corpus with tasrih_scope: corpus (variant, «ثبت سماعه منه»)
    tier 3          a light defect unless covered
    tier 4–5        a defect unless covered, not lifted by corroboration (tier_4_5: not_repairable)

The Ṣaḥīḥayn convention, al-Nawawī, *Sharḥ Muslim* 1/33 ([1711/33](https://shamela.ws/book/1711/33)):
«واعلم أن ما كان فى الصحيحين عند المدلسين بعن ونحوها فمحمول على ثبوت السماع من جهة أخرى وقد جاء كثير منه فى الصحيح بالطريقتين جميعا فيذكر رواية المدلس بعن ثم يذكرها بالسماع», and on al-Aʿmash in Muslim (1/175, [1711/175](https://shamela.ws/book/1711/175)): «وَالْمُدَلِّسُ إِذَا قَالَ عَنْ لَا يُحْتَجُّ بِهِ إلا أن يَثْبُتَ سَمَاعُهُ مِنْ جِهَةٍ أُخْرَى وَقَدْ قَدَّمْنَا فِي الْفُصُولِ وَفِي شَرْحِ الْمُقَدِّمَةِ أَنَّ مَا كَانَ فِي الصَّحِيحَيْنِ عَنِ الْمُدَلِّسِينَ بِعَنْ فَمَحْمُولٌ عَلَى ثُبُوتِ سَمَاعِهِمْ مِنْ جِهَةٍ أُخْرَى». The
hearing words, the same page 1/33: «وما بينه فيه كسمعت وحدثنا وأخبرنا وشبهها فهو صحيح مقبول يحتج به»; anbaʾanā is ikhbār in the early usage (*Nuzha* p. 125):
«والإنباءُ مِنْ حَيْثُ اللُّغةُ واصطلاحُ المُتقدِّمين بمعنى الإخبارِ، إلَّا في عُرْفِ المُتأخِّرين فهو للإِجَازة». Tier 5 is rejected «ولو صرحوا بالسماع» for a weakness other than tadlīs, which itibar carries
as the narrator's level; its ʿan is treated as tier 4's (D57). The book is joined to `rawis` by
deterministic name matching (idf-weighted name tokens, article-insensitive, ism and father as units,
the nickname in the entry's head, a prolific-narrator tie-break): **auto** when ism and father agree and
either the score ≥ 0.7 with a margin ≥ 0.15, or the source's own `has_tadlis` flag marks the candidate
and no namesake, with score ≥ 0.6 and margin ≥ 0.1; everything else is `needs_review` in
`lists/mudallisin_confirmed.csv`, whose `human` rows are the reviewer's and are kept untouched.

### 3. Shawāhid from sibling groups — `shahid_scope: siblings`, `shahid_min_overlap: 0.32`
A shāhid is another companion's report of the same meaning (§1's sentence). The source files many as
separate meaning groups under one topic: the siblings of g are the other groups whose leaf rows in
`topics` share a parent with g's. When no witness in g covers a position, an attested chain of a
sibling group may, if it is light-or-better in its own group's classification, avoids the position, and
its matn (lists.normalize tokens) overlaps the chain's matn:

    overlap(A, B) = 2 · Σ idf(t), t ∈ A ∩ B  /  (Σ idf(t), t ∈ A  +  Σ idf(t), t ∈ B)     (idf over the corpus's matns)

The floor is the lowest band in which at least four in five of 50 inspected candidate pairs carry the
chain's content in whole or in part ([reports/shahid_inspection.md](../reports/shahid_inspection.md),
D58). A cross-group witness is always a shāhid and is flagged with its group.

### 4. Every light defect covered — `avoid: each_defect`
«ومتى تُوبعَ السَّيِّئُ الحِفْظِ بمُعْتَبَرٍ» (above) is read for each defective narrator: every
light-defect position, and every structural light defect, needs a witness of its own; witnesses may
differ. `weakest` (PR 4) and `all_light_defects` (one witness avoiding all) are variants (D59). The
agreement gate is gone: agreement with the source's grades is reported, never tested (D63).

### 5. Book transmitters and compiler roles — `bundle.book_transmitters`, `structure.compiler_terminal: edge`
A narrator at pos 0 while the book's author (death year = `books.author_death_year` ± 1) sits at pos 1,
in ≥ 20% of the book's chains, is the book's **transmitter**; `book_compilers` names the author as
compiler (`compiler_rawi_id`; PR 4's reading kept as `compiler_rawi_id_pos0`). Two books qualify (audit
§11.6). Compiler terminal-ness is per edge (*Single strand*, *Partial common link* above; D61).

### 6. Number class on κ — `number_class.basis: kappa`
See *Number class* above (D60).

### 7. Whose verdicts the labels are
See *Data and provenance* and audit §11.7 (D65).

### 8. The unnamed person named elsewhere — `unknown_repair: named_elsewhere`
Ibn Hajar (*Nuzha* p. 101, [1565/97](https://shamela.ws/book/1565/97)): «ويُستدَلُّ على معرفةِ اسمِ المُبْهَم بورودِه من طريقٍ أُخرى مُسَمًّى.»; Ibn al-Ṣalāḥ
(*Muqaddima*, naw' 59, p. 375, [22870/372](https://shamela.ws/book/22870/372)): «وَيُعْرَفُ ذَلِكَ بِوُرُودِهِ مُسَمًّى فِي بَعْضِ الرِّوَايَاتِ». An unnamed
person below the companion slot is covered when another chain of the same report has a named narrator
between the same teacher and student; the position then takes that narrator's level (the weakest if
several) and is graded like him (D64).

## Definitions added in PR 6

Every change is a switch in `config/structure.yaml` whose PR 5 value is kept; `make stages` adds stages 8–11
(`config/stages/`), applied cumulatively in the brief's order, and audit §11.9–§11.12 tabulates what each moved. The
passages below were fetched from Shamela and checked byte for byte against the page text by a separate pass
(footnote numbers dropped).

### 1. The unnamed companion — `unnamed_companion` (structure version 5), `src/itibar/unnamed.py`
A chain whose top narrator is the unnamed person (`rawis` 1131, «اسم مبهم») was read as mursal (D36). The
tradition distinguishes a Successor's *ʿan rajul min aṣḥāb al-nabī* ("from a man of the Prophet's companions") from
a bare *ʿan rajul* ("from a man"). Ibn al-Ṣalāḥ, at the end of
the mursal (*Muqaddima* naw' 9, p. 56, [22870/53](https://shamela.ws/book/22870/53)):

> لِأَنَّ ذَلِكَ فِي حُكْمِ الْمَوْصُولِ الْمُسْنَدِ، لِأَنَّ رِوَايَتَهُمْ عَنِ الصَّحَابَةِ، وَالْجَهَالَةَ بِالصَّحَابِيِّ غَيْرُ قَادِحَةٍ، لِأَنَّ الصَّحَابَةَ كُلَّهُمْ عُدُولٌ

al-Khaṭīb, *al-Kifāya* (p. 415, [13055/1487](https://shamela.ws/book/13055/1487)–[1489](https://shamela.ws/book/13055/1489)), under
«بَابٌ فِي قَوْلِ التَّابِعِيِّ: حَدَّثَنِي رَجُلٌ مِنْ أَصْحَابِ النَّبِيِّ صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ، هَلْ يَكُونُ ذَلِكَ حُجَّةً؟», reports Aḥmad's answer
«نَعَمْ» and Ibn ʿAmmār's «نَعَمْ , وَإِنْ لَمْ يُسَمِّهِ , فَإِنَّ جَمِيعَ أَصْحَابِ النَّبِيِّ صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ كُلُّهُمْ حَجَّةٌ». Ibn Hajar,
on Ḥumayd al-Ḥimyarī's «لَقِيتُ رَجُلًا صَحِبَ النَّبِيَّ ﷺ» (*Fatḥ al-Bārī* 1/300, [1673/786](https://shamela.ws/book/1673/786)):

> رِجَالُهُ ثِقَاتٌ، وَلَمْ أَقِفْ لِمَنْ أَعَلَّهُ عَلَى حُجَّةٍ قَوِيَّةٍ، وَدَعْوَى الْبَيْهَقِيُّ أَنَّهُ فِي مَعْنَى الْمُرْسَلِ مَرْدُودَةٌ؛ لِأَنَّ إِبْهَامَ الصَّحَابِيِّ لَا يَضُرُّ، وَقَدْ صَرَّحَ التَّابِعِيُّ بِأَنَّهُ لَقِيَهُ

and, in *al-Nukat* (2/562–563, [8316/536](https://shamela.ws/book/8316/536)–[537](https://shamela.ws/book/8316/537)), the condition: a
Successor's «عن رجل» not described as a companion «فلا يكون ذلك متصلا لاحتمال أن يكون تابعيا آخر، بل هو مرسل على
بابه»; described as one, his ʿan is hearing provided he is free of tadlīs: «قلت: سلامته من التدليس كافية في ذلك».
(The brief expected a companion exception beside the *Nuzha*'s «ولا يُقْبَلُ حَديثُ المُبْهَم ما لم يُسَمَّ»
(p. 101, [1565/97](https://shamela.ws/book/1565/97)); there is none: that sentence is unqualified. In *al-Nukat* Ibn Hajar
does not reject al-Bayhaqī's reading as the brief has it; the rejection is in *Fatḥ al-Bārī*.) Who counts as a
companion is Ibn Hajar's definition (*Nuzha* p. 111, [1565/107](https://shamela.ws/book/1565/107)): «وهو مَنْ لَقِيَ النبيَّ -صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ- مُؤمِنًا به وماتَ على الإسلامِ».

    designation   the mention text (hadith_rawis offsets; the chain aligned to the sanad-part mentions as in
                  words.py) plus the words after it up to the next mention, a delimiter or a transmission
                  word, at most 80 characters; unaligned: the hadith's last unnamed-person mention in the
                  sanad part (sanad_fallback_mention), or nothing (sanad_fallback_text: class none_text)
    class         the first of companion, ansar_muhajir, none whose phrase (unnamed_companion.phrases,
                  whole words, lists.normalize) occurs; none matched: unclassified (read as none)
    companion     «أصحاب النبي», «أصحاب رسول الله», «أصحاب محمد», «من الصحابة», «صحب النبي», «رأى النبي»,
                  «سمع النبي», «صلى مع النبي», «من أهل بدر», «أزواج النبي», «أمهات المؤمنين», «خادم النبي»,
                  «مصدق النبي», «من المبايعات», «رديف النبي» … (the Prophet's community; «أدرك النبي» is none)
    ansar_muhajir «من الأنصار», «من المهاجرين», «الأنصاري»: read as companion (ansar_muhajir: companion;
                  variant ansar_muhajir_mursal)
    unnamed companion  a PROPHET edge, Taqrīb level 1 (v1 and v2), no defect in v2 except the tadlīs rule on
                  the Successor's ʿan from him (al-Nukat); every unnamed companion of a group is one node
                  u<group_id>, never identified with a named companion (D70); kappa_unnamed_split = κ_all
                  with that node split per student; the census skips it; it is reported as a cut vertex
                  where it is one, and it is a companion for the number class

Records carry `kappa_unnamed_split`, `unnamed_companion_node`, `n_unnamed_companion_chains`,
`unnamed_top_classes`; chains `top_unnamed`, `unnamed_companion`; `out/unnamed_tops.parquet` keeps each chain top's
mention, designation, method, class and phrase. Variant `unnamed_top_mursal` reads every unnamed companion as PR 5 did.

### 2. Conditional narrators — `derive.conditional`, `lists/conditional*`, `src/itibar/conditional.py`
A narrator's standing can be conditional on the link: weak from one teacher, sound from the people of his own
land, sound through some students, sound before his memory failed. The rulings are read from the books, one row
per (narrator, kind, condition ids, effect, book, page, quoted sentence) in `lists/conditional_confirmed.csv`;
`lists/conditional.yaml` holds those in force (auto and the reviewer's human rows).

    seed          PR 5's residue table, every conditional label («إلا في», «روايته عن», «اختلط», «تغير», «بأخرة»,
                  «أهل بلده» …), the source's has_ikhtilat flag, the brief's named cases, and every entry of
                  al-Kawākib al-Nayyirāt (Shamela 309), al-ʿAlāʾī's al-Mukhtaliṭīn (25846), Sibṭ Ibn
                  al-ʿAjamī's al-Ightibāṭ (130) and Ibn Rajab's «القسم الثاني» (9552) matched to rawis
    entries       each seed's Taqrīb (8609) and Taḥrīr (127715) entry, accepted after an identity check
                  (four name words in order, or three with a nisba or the label in the entry)
    from_shaykh   «إلا في روايته عن X», «روايته عن X خاصة مضطربة», «في حديثه عن X ضعف», «ثقة في غير X»,
                  «تكلموا في روايته عن X» -> defect:light from X;  «أثبت الناس في X» -> accepted
    region        «صدوق في روايته عن أهل بلده» -> the verdict's level from teachers of his region (nisba in
                  rawis.nasab or residence in rawis.iqama against conditional_rules.regions)
    via_student   «ورواية X وY عنه أعدل» (Taqrīb) -> the verdict's level; «وحديثه صحيح إذا روى عنه» (Taḥrīr) -> 3
    ikhtilat      stated in his own entry («اختلط», «خلط», «تغير»), not as minor («قليلا», «لم يفحش», «فلم
                  يحدث» …), not disputed by Taḥrīr, not in al-ʿAlāʾī's first category, and at least one
                  student documented as hearing before; students placed by explicit list phrases («وممن سمع
                  منه قبل الاختلاط: …») in his entry, then in the ikhtilāṭ books (the entry wins; a student
                  on both sides is left out); before -> the level of Taḥrīr's «بل:» verdict, else of the
                  Taqrīb's without the qualifier; after -> defect:light; unknown: after; a link in a chain of
                  the Ṣaḥīḥayn, or the same student -> narrator link standing in one in the report, is before
    unobservable  from his book vs memory, the place of hearing, after his books burned, material put to
                  him: recorded with observable: false, applied nowhere
    names         teachers and students resolved among the narrators actually adjacent to him in the
                  chains (sanad_rawis): ism + father, «ابن» + father, kunya, a nisba, a lone ism; a name
                  several fit resolves by the nisba after it, or to the one with ≥ 95% of their links
                  (conditional_rules.dominance)
    auto          stated in the narrator's own Taqrīb or Taḥrīr entry, every id matched uniquely, nothing
                  unmatched, not disputed by Taḥrīr; else needs_review. Human rows are the reviewer's.

Applied in `corroborate.py` on the link, before the chain grade: the position's effective level is the ruling's
where its condition holds (the narrator's otherwise); defect:light adds a light defect there; the receipt names
the ruling, its source sentence and the ids that satisfied it. The chain grade stays weakest-link. **κ thresholds
are node-level and are not changed by link rulings**, and v1 (the narrators' levels as recorded) is not either.

Ibn al-Ṣalāḥ on the mukhtaliṭūn (*Muqaddima* naw' 62, p. 392, [22870/389](https://shamela.ws/book/22870/389)):

> وَالْحُكْمُ فِيهِمْ أَنَّهُ يُقْبَلُ حَدِيثُ مَنْ أُخِذَ عَنْهُمْ قَبْلَ الِاخْتِلَاطِ، وَلَا يُقْبَلُ حَدِيثُ مَنْ أُخِذَ عَنْهُ بَعْدَ الِاخْتِلَاطِ، أَوْ أُشْكِلَ أَمْرُهُ فَلَمْ يُدْرَ هَلْ أُخِذَ عَنْهُ قَبْلَ الِاخْتِلَاطِ أَوْ بَعْدَهُ

and on the Ṣaḥīḥayn (p. 397–398, [22870/394](https://shamela.ws/book/22870/394)–[395](https://shamela.ws/book/22870/395)):
«وَاعْلَمْ أَنَّ مَنْ كَانَ مِنْ هَذَا الْقَبِيلِ مُحْتَجًّا بِرِوَايَتِهِ فِي الصَّحِيحَيْنِ أَوْ أَحَدِهِمَا فَإِنَّا نَعْرِفُ عَلَى الْجُمْلَةِ أَنَّ ذَلِكَ مِمَّا تَمَيَّزَ، وَكَانَ مَأْخُوذًا عَنْهُ قَبْلَ الِاخْتِلَاطِ».
The defect is light: the *Nuzha*'s corroboration sentence (above) names «المُخْتَلِطُ الذي لم يتميَّزْ» with the
poor-memory narrator; its ruling (p. 104–105, [1565/100](https://shamela.ws/book/1565/100)–[101](https://shamela.ws/book/1565/101)):
«والحُكْمُ فيه أنَّ ما حَدَّثَ به قَبْلَ الاختلاطِ إذا تَمَيَّزَ قُبِلَ، وإذا لم يَتميزْ تُوُقِّفَ فيه، وكذا من اشْتَبَهَ الأمرُ فيه، وإنما يُعرَفُ ذلك باعتبارِ الآخِذينَ عنه».
al-ʿAlāʾī's three categories (*al-Mukhtaliṭīn* p. 3, [25846/1](https://shamela.ws/book/25846/1)): «أحدها: من لم يوجب ذلك
له ضعفا أصلا ولم يحط من مرتبته … والثاني: من كان متكلما فيه قبل الاختلاط … والثالث: من كان محتجا به ثم اختلط …
فيتوقف الاحتجاج به على التمييز». The Taqrīb sentences the brief names (each in `lists/conditional_confirmed.csv`
with its page): Ismāʿīl b. ʿAyyāsh «صدوق في روايته عن أهل بلده مخلط في غيرهم» (p. 109,
[8609/35](https://shamela.ws/book/8609/35)); Simāk «صدوق وروايته عن عكرمة خاصة مضطربة وقد تغير بأخرة» (p. 255,
[8609/181](https://shamela.ws/book/8609/181)); Ibn Lahīʿa «صدوق من السابعة خلط بعد احتراق كتبه ورواية ابن المبارك وابن وهب عنه أعدل من غيرهما»
(p. 319, [8609/245](https://shamela.ws/book/8609/245)), which Taḥrīr revises to «ضعيفٌ يُعتَبر به، وحديثه صحيح إذا روى
عنه العبادلة: ابن المبارك، وابن وهب، وابن يزيد المقرئ، وابن مسلمة القعنبي» (2/258,
[127715/686](https://shamela.ws/book/127715/686)).

### The hearing check on tier 4 — `tadlis.tasrih_tiers: [3, 4, 5]`
Tier 4 is accepted «بما صرحوا فيه بالسماع» (*Ṭabaqāt al-Mudallisīn*, above). PR 5's code already lifted a tier-4
(and tier-5) ʿan covered by a hearing word on the same link elsewhere in the report; the switch makes it explicit
and the variant `tasrih_tier_3_only` measures it (D73).

### 3. The residue — `src/itibar/residue.py`, `reports/residue.md`, `figures/fig6_residue.*`
(Rebased in PR 7 on the decoded recorded grade, in three layers: *Definitions added in PR 7*, §4.)
Every group whose v2 grade (`ibn_hajar`) differs from `meaning_groups.matn_no` is tagged by mechanical cause; the
tags (`residue_tags`, not exclusive), the primary tag (`residue_primary`, by `residue.precedence`), the direction
(`stricter`: our code higher; `lenient`: lower), the weakest narrators, the conditional status and the witness's
divergence are stored per group. The definitions are in the module and the report, which states what the chain
cannot see and issues no verdict on which grade is right.

### 4. Two defaults
- **Sibling shawāhid are a variant** (`shahid_scope: group`; `siblings`, `siblings_strict` the variants; D58
  amended, D75): the idf-weighted Dice measures shared vocabulary, not shared meaning (an inspected pair whose
  witness negates the chain scores 0.60), and shāhid detection by meaning is the text layer's work.
- **The mudallis set is the Ṭabaqāt union** (`mudallis_set: union`; `mudallis_source_flag` the variant; D57
  amended, D76): every narrator matched to Ibn Hajar's book at his tier, plus the source's flagged narrators at
  `untiered_tadlis` where not matched, so the sentence cites a book.

## Definitions added in PR 7

Every change is a switch or a new column; the PR 6 values are kept (`derive.codes: classical`). The classical passages
below were fetched from Shamela and checked byte for byte against the page text by a separate pass
(`lists/source/critics_definitions.jsonl`, with the edition, page and URL of each; the page's line breaks are rendered as
spaces).

### 1. What the recorded grade is — `src/itibar/source_template.py`, [reports/source_grade.md](../reports/source_grade.md)
The source's grade of a chain (`sanads.matn_no`, with its sentence `sanads.hukum`) is a template filled from the
narrator table. Its sentences («إسناده متصل ، رجاله ثقات», «إسناده حسن رجاله ثقات عدا X وهو L», «إسناد ضعيف فيه X وهو L»,
«إسناد ضعيف لأن به موضع إرسال …») name the weakest narrators with their `rawis.rank` label as the verdict word (99.70%), and
the code is the weakest level over every position — the compiler at pos 0 included — on a map that codes Ibn Hajar's
levels 4–6 alike as ḥasan; break markers raise it. The template reproduces the recorded chain code for 99.68% of the
chains of single-chain hadith and for 99.62% of all chains read per hadith; chain by chain only 92.10%, because in hadith
with several chains the recorded codes sit on the wrong chains about as often as chance. The hadith grade is its best
chain's (99.47%) and the group grade its best chain's (86.77%), with 2,503 groups placed below every chain they have and
181 above, by the editors, for reasons no field of the dump records. So the recorded grade does not corroborate across
chains: the agreement of v1 and v2 with it measures, first, the code map and the editors' exceptions.

    template level   max rawis.rank_no over every position; an undescribed narrator (rank_no 0) reads «مجهول الحال»
                     (level 7); the unnamed person is not graded
    template code    grades.yaml code_source: 1-3 -> 0, 4-6 -> 1, 7-9 -> 2, 10 -> 3, 11 -> 4, 12 -> 5
    breaks           n = inqita' + ta'liq markers + 1 if (an irsal marker, or an unnamed person with an inqita' or
                     ta'liq marker in the chain); n = 1 -> code >= 2; n >= 2 -> code >= 3
    group            the lowest chain code of the group (no corroboration; the editors' exceptions aside)

`out/source_template.parquet` keeps, per chain, the parsed sentence (opening, the narrators named and the verdict word for
each, the breaks, the «رجاله رجال الشيخين / البخاري / مسلم» clause and its exceptions), the template code and, where it
differs from the record, the residual class. Every skeleton (names → {N}, verdict words → {L}) is in
`reports/source_templates.csv` with its code distribution.

### 2. The code maps — `derive.codes: classical | source`, `grades.yaml: levels[].code_source`
`classical` (the default, D20) codes levels 5–9 as 2; `source` codes levels 4–6 as 1, as the source's template does.
Every code is stored under both maps (`derived_code_<map>`, `chain_code_<map>`, `code_v2_<ruleset>_<map>` for every
ruleset and variant); the switch picks the main columns. In v2 only the codes that read a level change: a ḍaʿīf chain
whose uncovered defects are all level-5 or level-6 narrators is 1 under the source map (D86). Every agreement table of
audit §11 is printed under both maps.

### 3. `source_template` — the template as a v1 ruleset, `derive.source_template`
Chains carry `code_source_template`, `level_source_template`, `breaks_source_template`; records `code_source_template`
(the lowest chain code, ties by lowest sanad id), `best_sanad_source_template`, and the recorded best chain
`matn_no_best_chain` / `best_sanad_recorded` (D87).

### 4. The residue in three layers — `src/itibar/residue.py`, [reports/residue.md](../reports/residue.md)
With R the recorded best chain code and ST the template code on itibar's chains:

    recorded − v2  =  (recorded − R)   aggregation: what the editors did beyond the template
                   +  (R − ST)         chain: what differs in reading the narrator table
                   +  (ST − v2)        substance: what the classical ladder changes

A disagreeing group is attributed to the first non-zero layer, so the three counts add up to the disagreement (gated);
`residue_layers`, `residue_d_<layer>` keep every layer. Tags within the layers: `group_below_best_chain`,
`group_above_best_chain`; `template_vs_record`; `code_map`, `book_role`, `break_rule`, `conditional_narrator`,
`unnamed_top`, `unnamed_mid`, `undescribed`, `tadlis`, `mursal`, `corroboration`, `boundary_0_1`, `level_only`. PR 6's
`chain_choice` and `source_severe` are retired (D89).

### 5. The critics' verdicts — `src/itibar/verdicts.py`, `src/itibar/critics.py`, [reports/verdicts.md](../reports/verdicts.md)
The texts of 27 books whose authors comment (al-Tirmidhī; al-Ṭabarānī's three Muʿjams and others, and al-Khaṭīb relaying
him; al-Bazzār and *Kashf al-Astār* relaying him; al-Dāraquṭnī; al-Bayhaqī; Abū Nuʿaym; al-Khaṭīb; al-Ḥākim; Abū Dāwūd;
al-Nasāʾī; Ibn Khuzayma; Ibn Ḥibbān) are surveyed (n-grams after `matn_end`, `reports/verdicts_survey.csv`) and parsed
into 31 formula families: one row per claim in `out/verdicts.parquet` with the quoted span (a substring of
`hadiths.nass` at its offsets, gated), the claim type, its slots and the names resolved among the narrators of the
hadith's own chain(s) (D71's resolver; unresolved slots keep the reason). Each claim type is scored as stated, relative
claims as relative (D91–D94); a failed claim is reported with what breaks it, never as the critic being wrong.
`out/verdicts.parquet` also carries `quote`, `citation` and `result` (one line on what the scoring found, filled by
`make verdicts`). The site's *Classical notes* quote each report's remarks with their citation and an English
summary of the claim; `result` travels with the file in the site's Downloads.

**Tafarrud** («لم يرو هذا الحديث عن X إلا Y», «تفرد به Y», «لا نعلم رواه عن X إلا Y»): every route from X to a book passes
through Y in the group's bundle. Ibn al-Ṣalāḥ's division of the afrād (ص ٨٨, [22870/85](https://shamela.ws/book/22870/85)):

> الْأَفْرَادُ مُنْقَسِمَةٌ إِلَى مَا هُوَ فَرْدٌ مُطْلَقًا، وَإِلَى مَا هُوَ فَرْدٌ بِالنِّسْبَةِ إِلَى جِهَةٍ خَاصَّةٍ. أَمَّا الْأَوَّلُ: فَهُوَ مَا يَنْفَرِدُ بِهِ وَاحِدٌ عَنْ كُلِّ أَحَدٍ، وَقَدْ سَبَقَتْ أَقْسَامُهُ وَأَحْكَامُهُ قَرِيبًا. وَأَمَّا الثَّانِي: وَهُوَ مَا هُوَ فَرْدٌ بِالنِّسْبَةِ، فَمِثْلَمَا يَنْفَرِدُ بِهِ ثِقَةٌ عَنْ كُلِّ ثِقَةٍ، وَحُكْمُهُ قَرِيبٌ مِنْ حُكْمِ الْقِسْمِ الْأَوَّلِ.

with the relative form spelled out (ص ٨٩, [22870/86](https://shamela.ws/book/22870/86)): «" هَذَا حَدِيثٌ تَفَرَّدَ بِهِ أَهْلُ مَكَّةَ، أَوْ: تَفَرَّدَ بِهِ أَهْلُ الشَّامِ، أَوْ: أَهْلُ الْكُوفَةِ، أَوْ: أَهْلُ خُرَاسَانَ، عَنْ غَيْرِهِمْ. أَوْ: لَمْ يَرْوِهِ عَنْ فُلَانٍ غَيْرُ فُلَانٍ، وَإِنْ كَانَ مَرْوِيًّا مِنْ وُجُوهٍ عَنْ غَيْرِ فُلَانٍ، أَوْ: تَفَرَّدَ بِهِ الْبَصْرِيُّونَ عَنِ الْمَدَنِيِّينَ، أَوْ: الْخُرَاسَانِيُّونَ عَنِ الْمَكِّيِّينَ "، وَمَا أَشْبَهَ ذَلِكَ، وَلَسْنَا نُطَوِّلُ بِأَمْثِلَةِ ذَلِكَ فَإِنَّهُ مَفْهُومٌ دُونَهَا.»; and the chain of
exclusivities the claims state link by link (ص ٨٤, [22870/81](https://shamela.ws/book/22870/81)):

> فَإِنْ لَمْ يُرْوَ أَيْضًا بِمَعْنَاهُ حَدِيثٌ آخَرُ فَقَدْ تَحَقَّقَ فِيهِ التَّفَرُّدُ الْمُطْلَقُ حِينَئِذٍ، وَيَنْقَسِمُ عِنْدَ ذَلِكَ إِلَى مَرْدُودٍ مُنْكَرٍ وَغَيْرِ مَرْدُودٍ، كَمَا سَبَقَ. وَإِذَا قَالُوا فِي مِثْلِ هَذَا: " تَفَرَّدَ بِهِ أَبُو هُرَيْرَةَ، وَتَفَرَّدَ بِهِ عَنْ أَبِي هُرَيْرَةَ ابْنُ سِيرِينَ، وَتَفَرَّدَ بِهِ عَنِ ابْنِ سِيرِينَ أَيُّوبُ، وَتَفَرَّدَ بِهِ عَنْ أَيُّوبَ حَمَّادُ بْنُ سَلَمَةَ "، كَانَ فِي ذَلِكَ إِشْعَارٌ بِانْتِفَاءِ وُجُوهِ الْمُتَابَعَاتِ فِيهِ.

Ibn Hajar on the relative fard (*Nuzha*, ص ٥٧, [1565/53](https://shamela.ws/book/1565/53)): «سُمِّيَ بذلك لكونِ التفرُّدِ فيه حَصَلَ بالنسبة إلى شخصٍ مُعيَّنٍ، وإنْ كان الحديثُ في نَفْسه مشهورًا، ويَقِلُّ إطلاقُ الفردِيَّةِ عليه، لأنَّ الغريبَ والفَرْدَ مترادِفانِ لغةً واصطلاحًا، إلّا أنَّ أهلَ الاصطلاح غايروا بينهما من حيثُ كَثْرَةُ الاستعمالِ وقِلَّتُه، فالفردُ أكثرُ ما يُطلِقونه على الفرد المُطْلَقِ، والغريبُ أكثرُ ما يُطلِقونه على الفرد النِّسْبِيّ، وهذا من حيثُ إطلاقُ الاسمِ عليهما، وأمّا مِن حيثُ استعمالُهم الفعلَ المشتقَّ فلا يُفَرِّقُونَ، فيقولون في المُطْلَقِ والنِّسبِيّ: تفرَّدَ به فلانٌ، أو أغربَ به فلانٌ.»

**Gharīb** (al-Tirmidhī's «غريب», «لا نعرفه إلا من هذا الوجه»): absolute against the κ number class; «من هذا الوجه» relative to
the chain's companion, «من حديث X» to X. His own explanation (*al-ʿIlal* at the end of the Jāmiʿ, ص ٢٥١,
[642/75](https://shamela.ws/book/642/75)): «وَمَا ذَكَرْنَا فِي هَذَا الْكِتَابِ حَدِيثٌ غَرِيبٌ فَإِنَّ أَهْلَ الْحَدِيثِ يَسْتَغْرِبُونَ الْحَدِيثَ لِمَعَانٍ: رُبَّ حَدِيثٍ يَكُونُ غَرِيبًا لَا يُرْوَى إِلَّا مِنْ وَجْهٍ وَاحِدٍ،» … «وَرُبَّ حَدِيثٍ يُرْوَى مِنْ أَوْجُهٍ كَثِيرَةٍ، وَإِنَّمَا يُسْتَغْرَبُ لِحَالِ الْإِسْنَادِ.» Ibn al-Ṣalāḥ
(ص ٢٧١, [22870/268](https://shamela.ws/book/22870/268)):

> وَيَنْقَسِمُ الْغَرِيبُ أَيْضًا مِنْ وَجْهٍ آخَرَ: فَمِنْهُ مَا هُوَ (غَرِيبٌ مَتْنًا وَإِسْنَادًا) وَهُوَ الْحَدِيثُ الَّذِي تَفَرَّدَ بِرِوَايَةِ مَتْنِهِ رَاوٍ وَاحِدٌ. وَمِنْهُ مَا هُوَ (غَرِيبٌ إِسْنَادًا لَا مَتْنًا) كَالْحَدِيثِ الَّذِي مَتْنُهُ مَعْرُوفٌ مَرْوِيٌّ عَنْ جَمَاعَةٍ مِنَ الصَّحَابَةِ، إِذَا تَفَرَّدَ بَعْضُهُمْ بِرِوَايَتِهِ عَنْ صَحَابِيٍّ آخَرَ كَانَ غَرِيبًا مِنْ ذَلِكَ الْوَجْهِ مَعَ أَنَّ مَتْنَهُ غَيْرُ غَرِيبٍ. وَمِنْ ذَلِكَ غَرَائِبُ الشُّيُوخِ فِي أَسَانِيدِ الْمُتُونِ الصَّحِيحَةِ، وَهَذَا الَّذِي يَقُولُ فِيهِ التِّرْمِذِيُّ: " غَرِيبٌ مِنْ هَذَا الْوَجْهِ ".

**Ḥasan** (al-Tirmidhī's verdict classes, profiled against κ, the «وفي الباب» routes, v1/v2 and the levels). His definition
(ص ٢٥١, [642/74](https://shamela.ws/book/642/74)):

> وَمَا ذَكَرْنَا فِي هَذَا الْكِتَابِ حَدِيثٌ حَسَنٌ فَإِنَّمَا أَرَدْنَا بِهِ حُسْنَ إِسْنَادِهِ عِنْدَنَا. كُلُّ حَدِيثٍ يُرْوَى لَا يَكُونُ فِي إِسْنَادِهِ مَنْ يُتَّهَمُ بِالْكَذِبِ، وَلَا يَكُونُ الْحَدِيثُ شَاذًّا، وَيُرْوَى مِنْ غَيْرِ وَجْهٍ نَحْوَ ذَلِكَ- فَهُوَ عِنْدَنَا حَدِيثٌ حَسَنٌ.

«حسن صحيح»: Ibn al-Ṣalāḥ (ص ٣٩, [22870/36](https://shamela.ws/book/22870/36)): «الثَّامِنُ: فِي قَوْلِ التِّرْمِذِيِّ وَغَيْرِهِ: " هَذَا حَدِيثٌ حَسَنٌ صَحِيحٌ " إِشْكَالٌ، لِأَنَّ الْحَسَنَ قَاصِرٌ عَنِ الصَّحِيحِ، كَمَا سَبَقَ إِيضَاحُهُ، فَفِي الْجَمْعِ بَيْنَهُمَا فِي حَدِيثٍ وَاحِدٍ جَمْعٌ بَيْنَ نَفْيِ ذَلِكَ الْقُصُورِ وَإِثْبَاتِهِ. وَجَوَابُهُ: أَنَّ ذَلِكَ رَاجِعٌ إِلَى الْإِسْنَادِ، فَإِذَا رُوِيَ الْحَدِيثُ الْوَاحِدُ بِإِسْنَادَيْنِ: أَحَدُهُمَا إِسْنَادٌ حَسَنٌ، وَالْآخَرُ إِسْنَادٌ صَحِيحٌ اسْتَقَامَ أَنْ يُقَالَ فِيهِ: إِنَّهُ حَدِيثٌ حَسَنٌ صَحِيحٌ، أَيْ إِنَّهُ حَسَنٌ بِالنِّسْبَةِ إِلَى إِسْنَادٍ، صَحِيحٍ بِالنِّسْبَةِ إِلَى إِسْنَادٍ آخَرَ.»; Ibn Hajar (*Nuzha*,
ص ٦٦–ص ٦٧, [1565/62](https://shamela.ws/book/1565/62), [1565/63](https://shamela.ws/book/1565/63)): «فإن جُمِعا أيْ الصحيحُ والحَسَنُ في وصفٍ واحدٍ كقَوْل الترمذي وغيرِه "حديثٌ حَسَنٌ صحيح" فَلِلترَدُّدِ الحاصِلِ من المجتهد في الناقِل، هل اجتمعَتْ فيه شروطُ الصحة أو قَصرَ عنها، وهذا حيثُ يحصلُ منه التفرُّدُ بتلك الرواية.» «وإلا إذا لم يحصلِ التفردُ فإطلاقُ الوصفين معًا على الحديث يكونُ باعتبار إسنادَين أحدُهما صحيحٌ والآخرُ حَسَن، وعلى هذا فما قيل فيه: حَسَنٌ صحيح فَوْقَ ما قيل فيه صحيحٌ فقط إذا كان فردًا، لأنّ كثرةَ الطُّرقِ تُقَوِّي.»

«حسن غريب», reported and not resolved: Ibn Hajar (*Nuzha*, ص ٦٧, [1565/63](https://shamela.ws/book/1565/63)): «فإنْ قيلَ: قد صَرَّحَ الترمذيُّ بأنَّ شَرْطَ الحَسَنِ أنْ يُرْوَى من غير وَجْهٍ. فكيفَ يقولُ في بعض الأحاديثِ: "حَسَنٌ غريبٌ لا نَعْرِفُه إلّا من هذا الوجه"؟ .. فالجوابُ: أنّ الترمذيَّ لمْ يُعَرِّفِ الحَسَنَ مطلقًا، وإنما عَرَّف نوعًا خاصًّا منه وقع في كتابه، وهو ما يقول فيه: "حَسَنٌ" من غير صفةٍ أخرى»; Ibn Rajab
(*Sharḥ ʿIlal al-Tirmidhī* ٢/ ٦٠٧, [9552/549](https://shamela.ws/book/9552/549)): «وعلى هذا فلا يشكل قوله: "حديث حسن غريب"، ولا قوله: صحيح حسن غريب لا نعرفه إلا من هذا الوجه، لأن مراده أن هذا اللفظ لا يعرف إلا من هذا الوجه، لكن لمعناه شواهد من غير هذا الوجه، وإن كانت شواهد بغير لفظه.» (The brief places the discussion in
*al-Nukat*; its commentary on the ḥasan has no passage on «حسن غريب» as such, only «ولهذا أطلق الحسن لما عرف به فلم يقيده بغرابة ولا غيرها ونسبه إلى نفسه ومن يرى رأيه فقال: "عندنا كل حديث" إلى آخر كلامه الذي ساقه شيخنا» (١/ ٣٩٩,
[8316/374](https://shamela.ws/book/8316/374)); D92.)

**«وفي الباب عن …»**: each companion named, looked for in the same group, a sibling group and under the grandparent topic
node; the Dice of the true pairs against non-pairs is the calibration set for bucket 3. What al-Tirmidhī means by it,
al-ʿIrāqī (*al-Taqyīd wa-l-Īḍāḥ*, ص ١٠٢, [7581/102](https://shamela.ws/book/7581/102), in the footnote field of that edition):

> وهكذا يفعل الترمذي في الجامع حيث يقول وفي الباب عن فلان وفلان فانه لا يريد ذلك الحديث المعين وإنما يريد أحاديث أخر يصح أن تكتب في ذلك الباب وان كان حديثا آخر غير الذى يرويه في أول الباب وهو عمل صحيح إلا أن كثيرا من الناس يفهمون من ذلك أن من سمى من الصحابة يروون ذلك الحديث بعينه الذى رواه في أول الباب بعينه وليس إلامر على ما فهموه بل قد يكون كذلك وقد يكون حديثا آخر يصح إيراده في ذلك الباب

**al-Ḥākim's «على شرط الشيخين / مسلم / البخاري»**: the men of his chain up to the Ṣaḥīḥayn's generation are narrators of the
named Ṣaḥīḥ and their links pairings it uses. His own statement (*al-Mustadrak*, ١/ ٢٠٨, [1424/201](https://shamela.ws/book/1424/201)): «وأنا أستعينُ الله على إخراج أحاديثَ رواتُها ثقاتٌ قد احتجَّ بمثلها الشيخان ﵄ أو أحدهما، وهذا شرط الصحيح عند كافَّة فقهاء أهل الإسلام: أنَّ الزيادة في الأسانيد والمتون من الثِّقات مقبولة»;
Ibn al-Ṣalāḥ (ص ٢٢, [22870/19](https://shamela.ws/book/22870/19)): «وَهُوَ وَاسِعُ الْخَطْوِ فِي شَرْطِ الصَّحِيحِ، مُتَسَاهِلٌ فِي الْقَضَاءِ بِهِ. فَالْأَوْلَى أَنْ نَتَوَسَّطَ فِي أَمْرِهِ فَنَقُولَ: مَا حَكَمَ بِصِحَّتِهِ، وَلَمْ نَجِدْ ذَلِكَ فِيهِ لِغَيْرِهِ مِنَ الْأَئِمَّةِ، إِنْ لَمْ يَكُنْ مِنْ قَبِيلِ الصَّحِيحِ فَهُوَ مِنْ قَبِيلِ الْحَسَنِ، يُحْتَجُّ بِهِ وَيُعْمَلُ بِهِ، إِلَّا أَنْ تَظْهَرَ فِيهِ عِلَّةٌ تُوجِبُ ضَعْفَهُ.» The classical baseline is
al-Dhahabī's correction, not in the corpus text; one example (*Talkhīṣ*, no. 2802, ٢/ ٢١٦, [2266/2907](https://shamela.ws/book/2266/2907)):
«من تلخيص الذهبي]٢٨٠٢ - على شرط مسلم كذا قال يعني الحاكم قلت ومحمد بن عبيد لم يحتج به مسلم وقال أبو حاتم ضعيف».

**Grade words** (ṣaḥīḥ, ḥasan, «صحيح الإسناد», «إسناد صحيح», «مرسل», «منكر», «ليس بالقوي», «إن صح الخبر» …), critic by critic,
against v1 and v2 under both rulesets and both code maps. **al-Bayhaqī's attributions** «رواه البخاري / مسلم في الصحيح عن X»
(a family the survey found): a chain of that Ṣaḥīḥ in the same group through X.

## Time and the network

Definitions added for [docs/prompts/network.md](prompts/network.md) (`network.version` 1; `structure` and
`derive` are unchanged, D106). The results are in [reports/network.md](../reports/network.md), and the predictions,
committed before any test was run, in [reports/network_predictions.md](../reports/network_predictions.md). Three accounts
are tested the same way: routes added later (**S**), real transmission progressively recorded (**R**), and the
classical critics' own, that invention happened and their ratings caught it (**C**). The classical passages below were
fetched from Shamela and cut from the page text (`lists/source/network_quotes.jsonl`). A separate pass checks them.

### 1. First written dates — `config/books.yaml`, `src/itibar/timeline.py`, `out/books.parquet`

    year(book)         a cited entry in config/books.yaml, else books.author_death_year, else the compiler's
                       rawis.death_year, else undated (with the reason, and left out of every analysis over time)
    first_written(ch)  year(book), or for an addition (pos 0 is neither the compiler nor the book's transmitter, and
                       died more than addition_min_gap = 5 years after year(book)) that man's death year
    earliest(report)   the first first_written of its chains

A compiler's death year is the **latest** moment a route in his book can have come into being, never a date of origin.
The source gives a year for every book, but 19 are corrected: al-Tirmidhī's *Jāmiʿ* is given al-Bukhārī's year,
256, instead of 279; Musnad Abī Ḥanīfa in Abū Nuʿaym's collection (d. 430) is given Abū Ḥanīfa's, 150; Musnad Zayd is
undated (D107). Of the musnads named after Abū Ḥanīfa, al-Kattānī says «كلها تنسب إليه لكونها من حديثه وإن لم تكن من تأليفه»
(*al-Risāla al-Mustaṭrafa*, ص ١٦, [7636/17](https://shamela.ws/book/7636/17)), and of Musnad al-Shāfiʿī
«وليس هو من تصنيفه أيضا» (ص ١٧, [7636/18](https://shamela.ws/book/7636/18)).

### 2. Oral transmission and the copying of books — `network.passage`

    passage(ch)    the uppermost narrator on the chain who compiled an earlier-dated corpus book holding this report
                   (report: the default; same_link: that book also has it from the same teacher;
                    compiler: any such compiler, whether or not his book has the report; none)
    oral chain     the part above him, ending in his book
    role           ambiguous where his book has the report only from other teachers: same_link leaves those out

al-Bayhaqī (d. 458) on why late chains were still heard (*Manāqib al-Shāfiʿī* ٢/ ٣٢١,
[22797/912](https://shamela.ws/book/22797/912)):

> الأحاديث التي قد صحَّت أو وقعت (١) بين الصحة والسقم - وقد دُوِّنت وكتبت في الجوامع التي جمعها أئمة أهل اعلم بالحديث، ولا يجوز أن يذهب شيء منها على جميعهم، وإن جاز أن تذهب على بعضهم؛ لضمان صاحب الشريعة حِفْظَها، فمن جاء اليوم بحديث لا يوجد عند جميعهم، لم يقبل منه، ومن جاء بحديث هو معروف عندهم، فالذي يرويه اليوم لا ينفرد بروايته، والحجة قائمة بحديثه برواية غيره

and on the purpose (the same page): «والقصد من روايته والسماع منه أن يصير الحديث مُسَلْسَلاً بحدّثنا أو بأخبرنا. وتبقى هذه الكرامة التي اختصت (٢) بها هذه الأمة إلى يوم القيامة». Ibn al-Ṣalāḥ, who quotes him
(*Muqaddima* ص ١٢١, [22870/118](https://shamela.ws/book/22870/118)), says the same of his own time (the fourteenth point of the 23rd type,
on whose transmission is accepted, ص ١٢٠, [22870/117](https://shamela.ws/book/22870/117)):

> أَعْرَضَ النَّاسُ فِي هَذِهِ الْأَعْصَارِ الْمُتَأَخِّرَةِ عَنِ اعْتِبَارِ مَجْمُوعِ مَا بَيَّنَّا مِنَ الشُّرُوطِ فِي رُوَاةِ الْحَدِيثِ وَمَشَايِخِهِ، فَلَمْ يَتَقَيَّدُوا بِهَا فِي رِوَايَاتِهِمْ، لِتَعَذُّرِ الْوَفَاءِ بِذَلِكَ عَلَى نَحْوِ مَا تَقَدَّمَ، وَكَانَ عَلَيْهِ مَنْ تَقَدَّمَ.
وَوَجْهُ ذَلِكَ مَا قَدَّمْنَا فِي أَوَّلِ كِتَابِنَا هَذَا مِنْ كَوْنِ الْمَقْصُودِ آلَ آخِرًا إِلَى الْمُحَافَظَةِ عَلَى خِصِّيصَةِ هَذِهِ الْأُمَّةِ فِي الْأَسَانِيدِ، وَالْمُحَاذَرَةِ مِنَ انْقِطَاعِ سِلْسِلَتِهَا

In criticising narrators, al-Dhahabī puts the line between early and late at 300 AH: «فالحد الفاصل بين المتقدم والمتأخر هو رأس سنة ثلثمائة» (*Mīzān al-Iʿtidāl*
١/ ٤, [1692/4](https://shamela.ws/book/1692/4)). Aḥmad on odd routes: «لا تكتبوا هذه الأحاديث الغرائب، فإنها مناكير، وعامتها عن الضعفاء» (al-Bayhaqī,
*al-Madkhal* ١/ ٣٣٤, [39268/424](https://shamela.ws/book/39268/424)). Ibn Rajab says, of many in his day who count
themselves among the hadith scholars, that they chase books like these (*Sharḥ ʿIlal al-Tirmidhī* ٢/ ٦٢٤, [9552/566](https://shamela.ws/book/9552/566)): «لا يعتني بالأصول الصحاح كالكتب الستة ونحوها، ويعتني بالأجزاء الغريبة، وبمثل مسند البزار، ومعاجم الطبراني، وأفراد الدارقطني، وهي مجمع الغرائب والمناكير».

C's prediction that routes first recorded in them are dives more often (P10) is our inference from this, not his claim.

On the Western side, Schoeler distinguishes private notes for teaching (*hypomnēmata*) from books proper
(*syngrammata*; *The Genesis of Literature in Islam*, 2009, 21). Borrowing W. Jaeger's formula, he describes the hadith
collections of the 9th century as "literature of the school, for the school", published "in theory, at any rate"
through lectures, and says one cannot yet speak of actual books (81). On his account the boundary is later and more gradual than the rule here,
which treats every compilation as a book from its compiler on.

### 3. Units, common links and κ over time

Every measure is computed for the meaning group (**G**) and for the **companion report** (**K**): the group's chains
that end at one named companion, with κ counted from him. Oral-only common links are the README's common links on
oral chains (2.7% of them are not common links of the full bundle; each has a named reason, D116).
`kappa_<θ>_by_<year>` in `out/records.parquet` is κ over the books dated by that year, on the full bundle. Over all
dated books it equals the stored κ wherever no chain is undated (gated). **Adding chains never lowers κ, and can
leave a common link where it is or move it up, but never down.** Growth is therefore guaranteed and is evidence for
no account, so each report's early routes are compared with random draws of as many of its own routes, whole books at
a time (predictions §2.8). `open` κ ends a line at whoever recorded it, so the number of compilers does not cap it.

### 4. Where a later chain joins — `network.joins`

For a chain first written after its report's earliest attestation, against the chains first written before it, where
J is the last node it shares with them (D114, first match wins):

| class | the later chain … |
|---|---|
| u | has no unbroken route to a companion |
| e, d | ends at a companion new to the report, sharing some narrator (e) or nothing but the Prophet (d) |
| a | hands on an earlier book |
| n | joins before anything had branched (the earlier chains have no common link) |
| b, c, s | joins at or below a common link (b), above one (c), or on a strand beside them all (s) |

The brief's class (d) is part of its class (e). Here e and d together are its (e), and n, s and u are the cases its
five classes leave undefined. No account is credited with those.

### 5. What a reading of the bundles showed (D110, D116–D118)

- **A threshold can make a route nobody transmitted.** Dropping a narrator at a threshold keeps the links only he
  reported, and the union graph can join them to a compiler's edge into his own book. In «إنما الأعمال بالنيات» the
  route the critics rejected comes back this way, as a second line of trustworthy narrators in the books dated by 458.
  The `attested` variant applies a threshold to whole chains. Since structure version 6 that is itibar's own rule
  for every threshold outside the network (D123); the network keeps the rule its predictions committed, and its
  `attested` variant changes none of its 39 scores.
- **A dropped name can move a common link.** One impossible link (a student hearing from a man who died before he was
  old enough to) is enough. The `compatible` variant leaves out chains with such a link.
- **Longer chains fail thresholds more often.** In P4 this made the early books' trusted core look larger than it was,
  so a same-horizon version is printed beside the scored one.
- **Some scores carry no information.** Nearly every dive is a single strand by definition (D118).

The variants are in `config/structure.yaml: network.variants`. `strict` combines `same_link`, `attested` and
`compatible`.

## The text layer

`make text` (about five minutes on the corpus; [docs/prompts/text-layer.md](prompts/text-layer.md), DECISIONS
D124–D158) turns every recorded text into a *version* tied to the chain that carries it, groups versions that are one
saying from their words alone, and lines them up so that every difference is one row holding every version's reading.
The findings are in [reports/text.md](../reports/text.md).

- **Versions** (`out/texts.parquet`, one row per block of a record: `version_id` = hadith id × 100 + block). Each
  token keeps its offsets into the source and a label: frame, the Prophet's quoted words, a narrator's insertion or
  doubt, formula, cut, reference, stated difference, designation, remark. The comparison layer drops vowel marks,
  blessings, editorial apparatus and letter variants, so none of them can ever be a variant. Kinds: full, partial
  (cut by the compiler), «مثله»/«نحوه» with or without stated differences, no text. «زاد فلان: …» and «لم يقل فلان …»
  inside a text are stated differences, a text written before its chain is tied to it, and «شبابة ثقة», «وهم أبو قطن»
  are remarks (D148). Attribution: one chain; the chain «واللفظ لفلان» names; or the meeting narrator, the lowest
  narrator every chain passes through (`alt_chains` keeps "the last chain owns the text"). References resolve to the
  text they point to; copies of earlier books are linked by route and words (50 of 50 hand-checked links right).
- **Units** (`out/units.parquet`): text clusters inside each meaning group, from words alone (θ calibrated on 800
  labelled pairs: precision 97.7%, recall 85.6%), and reports = cluster × companion.
- **Sites** (`out/sites.parquet`, `out/coverage.parquet`): each cluster is split into text families from words
  alone, and each family is aligned on its own (`level = family`); the families are then compared with the largest
  one's consensus, passage by passage (`level = cluster`), which is where different companions' versions of one
  saying meet. Per site × version: its coverage (covered, asserted, fragment, divergent, cut, lacuna: a fragment is
  never an omission) and its reading; identical readings share an id; each reading has a deterministic class
  (spelling, order, addition, omission, prophet_title, function_word, segment, same_root, substitution). 1.1% of the
  members of a family of two or more align on under half their words (30.3% with one alignment per cluster).
- **Meaning labels** (`labels/`): does a reading change what the text says? 2,997 stratified items labelled by Sonnet
  subagents and checked by the session (91.4% agreement on 140 items) and by Codex (86.4% agreement with Claude on
  2,987, κ 0.65); the contract takes other producers
  ([docs/prompts/labels-codex.md](prompts/labels-codex.md): `make labels-pending ROLE=codex`, then
  `make labels-import`), and `make text` then reports the agreement between the two families.
- **Reproducible**: since D158 the layer rebuilds byte for byte under any hash seed and worker count, and its content is
  the same on another machine. The published layer is the build before that fix
  ([which build is published](#rebuilding-the-saying-layer)). `make text-repro` builds it twice and compares every output;
  `tests/test_reproducible.py` does the same for the fixture in CI and checks it against a digest committed from
  another machine (`tests/fixture/text_digest.json`).
- **Gold and bench**: 49 hand-collated entries (`tests/gold/text_gold.yaml`, 233 of 233 checks pass) and a synthetic
  bench in the source's own schema with its truth shipped (`make bench`; `bench/result.json`): 725 traditions with
  big reports of 200+ versions, meaning groups of several related sayings, siblings and composites, and 120 planted
  forgeries of each of five types for 3b. On it, grouping by saying scores precision 96.8% and recall 85.1%.

3b sets the wording against the chains; the site does not change.

## What the words say about the chains (3b)

[docs/prompts/wording.md](prompts/wording.md); the predictions and analysis plan,
[reports/wording_predictions.md](../reports/wording_predictions.md), were committed (f5628a1) before any code that sets
wording against chains ran on the corpus; DECISIONS D158–D173; findings in [reports/wording.md](../reports/wording.md).
Six questions, each scored against the skeptic's account (S), real transmission progressively recorded (R) and the
classical critics' (C):

- **The node test (Q1).** At a narrator with two or more student lines, are the versions from different books nearer
  to versions on their own line than chance gives (999 permutations within books)? Testable where the material can
  reach p = 0.02. **Depth (Q2):** a report's highest testable node, and the highest declared one with no reversed
  node below it. **Mismatch (Q3):** a version whose readings sit with another line's own diagnostic readings, at the
  bench's 5% threshold for honest versions. **Fidelity (Q4):** changes entering at each narrator per opportunity, in
  a Poisson model with empirical-Bayes shrinkage, against the Taqrīb levels. **Entries (Q5):** where each shared
  reading entered (a span: the words cannot say which man on a single strand made a change, D166). **Companions
  (Q6):** is one companion's line nested in another's?
- **The bench gate** (`make wording-bench`, `bench/wording/gate.json`): every test on a simulated corpus with known
  history before the real run; all gates pass except teacher mixing, which is therefore not scored (D168).
- **Simulated worlds** (`make wording-worlds`, D169): texts written down 1,000 of the corpus's own chain trees with
  known borrowing rates, analysed exactly as the corpus, and matched to its summaries (rejection ABC with regression
  adjustment, a posterior predictive check, five simulator variants). This is the headline estimate for Q3.
- **The instrument check** (`make wording-notes`, D170): the compilers' own notes on how lines differ, against what
  the other books' versions on those lines say.
- `make wording` runs the real analysis and its robustness variants, the inference and the scores
  (`out/wording/{nodes,reports,versions,entries,narrators,opps,pairs,lines}.parquet`, `scores.json`,
  `robustness.json`, `worlds/`); `make wording-report` writes the report and figures 14–17.

Neutral words throughout: "the wording of this version sits with another branch", never "forged"; "the words confirm
separate transmission back to X", never "authentic".

**What it finds** (the one real run, 7 December 2026; every score in [reports/wording.md](../reports/wording.md)). The
words follow the chains far more often than chance: of 16,702 testable nodes in 8,446 reports, 53% pass at the
companion and 37% below the common link, against 5% if wording and chains were unrelated; in 37% of the reports
testable at the companion the words confirm separate transmission back to him. How far this falls short of honest
transmission is not measured: no simulated world reproduces the corpus (the predictive check fails; its versions sort
by line less well than in honest worlds but sit with another line no more often), so no borrowing rate is claimed.
5.2% of versions sit with another branch, against 4.5% for honest versions on the bench. The critics' levels do not
line up with how often a narrator's line changes the text (Spearman ρ −0.07). Additions that change the meaning enter
at common links about half as often as below them. In 16% of companion pairs one line's wording sits inside
another's. The instrument check against the compilers' own notes fails (agreement 0.29; 0.70 was needed); a look
taken after the result finds the notes' words are rarely held by one line alone, and where they are, it is the line
the compiler named in 87% (D170, post hoc). Of the scored predictions, S has 1 met and 3 not met, R 2 and 3, C none
and 5; the rest are unclear.

## What the words say about the chains, round 2: only the differences that tell (3b)

[docs/prompts/wording2.md](prompts/wording2.md); the plan, with round 1's predictions unchanged and the new
items' predictions, [reports/wording2_predictions.md](../reports/wording2_predictions.md), was committed (ee0ea2e) before
any chain-aware run of round 2; DECISIONS D174–D184; findings in [reports/wording_round2.md](../reports/wording_round2.md).
Round 1 ([reports/wording.md](../reports/wording.md)) is not edited.

- **The split** (`make wording2-measure`, D174): the meaning groups were split in two by a committed seed before
  anything else, the gold groups and report 319 in the held-out half. The instrument was built on the development
  half and the bench, frozen (8a513cc), and run **once** on the held-out half (`make wording2`). Scores come from the
  held-out half; the development half's are exploratory (`reports/wording2/development.json`).
- **Readings that tell** (D178, D180). From the texts and the books' dates alone, never the chains: how often an
  alternation recurs across meaning groups (stock: «قال»/«فقال», «النبي»/«رسول الله»), how often its place
  conflicts with the rest of the text's history (four-gamete test), and how often it changes the meaning. Each
  reading's weight is (1 + ln r)^−α (1 − c)^β ((0.5 + m)/0.5)^γ times round 1's class weight; α = 0.5, β = 1, γ = 1
  were chosen on the bench. The stock lexicon, slots and compatibility tables are in `out/wording2/`.
- **The slot simulator** (`make wording2-worlds`, D179): words switch among a few stock forms, can switch back, and
  late books pull them to the common form. Fitted to chain-blind summaries only; its chain-blind check **failed**
  (9 of 11 summaries outside, distance 4.8 against 1.3), so no chain-aware world was run and every comparison with
  worlds is unclear.
- **The strand credit rule** (D181): a change entering on a single strand is credited to every narrator on it in
  equal shares.
- **The round-2 bench** (`make wording2-bench`, D182): gates 1, 3, 5 and 8 (stock alternations alone are not taken for
  descent) pass; 2 (power 49%), 6 (entry spans) and 7 (fidelity ρ 0.37) fail, so Q4 is not scored.
- **Q7** (D183): narrators the sources say kept the exact wording (21) or transmitted by the meaning (18), from
  al-Kifāya, al-Muḥaddith al-fāṣil, Jāmiʿ bayān al-ʿilm and the biographical dictionaries, every quote checked
  against its page; set against their peers' rates of new variation.
- `make wording2-dev` runs the development half; `make wording2` the confirmation run on the held-out half, its
  robustness runs and the all-data run for the site (`out/wording2/{nodes,reports,versions,entries,narrators,opps,
  pairs,lines}.parquet`); `make wording2-report` writes the report and figures 18–21.

**What it finds** (the one held-out run, 8 December 2026; every score in
[reports/wording_round2.md](../reports/wording_round2.md)). Weighing the differences by how much they tell barely moves
the node test: on the held-out half 51.4% of testable nodes pass at the companion and 36.0% below the common link
(unweighted 51.6% and 36.3%; round 1 on all data 52.7% and 36.6%), so the stock swaps were not what made nodes pass
or fail. The weights matter for the versions that sit with another line: 7.8% unweighted, 5.5% weighted, against 5.7%
for honest versions on the bench. Both Q7 lists vary less than their peers (R 0.84 for the men said to keep the exact
words, 0.85 for those said to transmit by the meaning) and do not differ from each other, so neither the critics' nor
the skeptic's prediction is met. Across independent lines the frame of a saying agrees in 96% of positions and the
slots in 77%, as transmission by meaning predicts (met; 94.9% on the development half). «أسبغوا الوضوء» falls on the
line al-Khaṭīb named; «تربتها» and the tashahhud's end do not. In report 319 the readings that vary below Yaḥyā b.
Saʿīd are stock swaps spread across his student lines, and his node does not pass (p = 0.97). The instrument check
against the compilers' notes fails again (agreement 0.30). Of the scored predictions, S has none met and 4 not met,
R 2 and 3, C none and 4; the rest are unclear, too few or not scored.

## The critics' case files

[docs/prompts/ilal.md](prompts/ilal.md); DECISIONS D192–D216; the plan and predictions,
[reports/ilal_predictions.md](../reports/ilal_predictions.md), were committed (c723f87) before the held-out run; findings in
[reports/ilal.md](../reports/ilal.md). The classical books of ʿilal record critics answering questions about single
hadiths: which narrator erred, which version is right, how sure they are. This work turns them into an answer key and
tests them against the transmission record.

- **The sources** (`make ilal-fetch`, D192). None of the four works is in the corpus. They are fetched from
  Shamela and committed page by page under `ilal/source/`, with each page's printed volume and page:
  - Ibn Abī Ḥātim's ʿIlal al-ḥadīth, ed. al-Ḥumayyid and al-Juraysī;
  - al-Tirmidhī's al-ʿIlal al-kabīr, ed. al-Sāmarrāʾī et al.;
  - al-Dāraquṭnī's al-ʿIlal al-wārida, ed. al-Salafī, vols 1–11, and al-Dabbāsī, vols 12–15;
  - al-Dāraquṭnī's al-Tatabbuʿ, ed. al-Wādiʿī.

  The editors' footnotes are kept apart: they cite later evidence, and no label may see it.
- **The cases** (`make ilal`, D193): 7,898 cases cut at the editors' numbers, in `ilal/cases/<work>.jsonl`, each
  with its full text, page and chapter:
  - Ibn Abī Ḥātim: 2,840;
  - al-Tirmidhī: 717;
  - al-Dāraquṭnī's ʿIlal: 4,128;
  - the Tatabbuʿ: 213.

  The Ilzāmāt are counted but are not cases: they set no version against another. What the editions print inside
  the running text but is not a case's text is cut (D197): the end of a manuscript part (the copyist's colophon and
  catchword, and the next part's basmala and title) and, in al-Tirmidhī, the arranger's book and chapter titles.
- **The labels** (D194–D196). One contract ([labels/ilal/contract.md](../labels/ilal/contract.md)) for two model
  families. A label records:
  - who asks and who answers;
  - the hadith;
  - the narrator whose students disagree;
  - each version, with its carriers, route and form;
  - each verdict: outcome, the verdict words and their confidence class (firm, leaning, declines), reasons,
    narrators blamed, defect types, and whether the words of the hadith are at issue.

  Every naming field is a quote the gate finds in the case. Claude and Codex each labelled every case
  (`labels/ilal/claude/`, `labels/ilal/codex/`), and blinded readers adjudicated the differences into
  `labels/ilal/final/` ([reports/ilal/agreement.md](../reports/ilal/agreement.md)). Every test runs on all three sets;
  the final labels are the headline.
- **The names** (D209): every quoted narrator resolved against the narrator table, jointly within a dispute, with
  the confidence and the reason when unresolved (`out/ilal/names.parquet`). Pivots 97.6% high or medium.
- **The links** (D210): each case linked to a meaning group and companion (`out/ilal/links.parquet`); 89% of cases
  at high or medium confidence, checked against 50 links read once (49 right). The halves are fixed by a seed
  before any test: 3,956 development cases, 3,942 held-out.
- **The mapping** (D211–D213): every chain of a linked report through the pivot placed in a version, a tie or
  `other` (`out/ilal/version_chains.parquet`). Lines are vertex-disjoint lines; each chain is dated, and the critic's
  horizon is his death year. Later chains that copy a book, cite the critic, carry him, or pass through a route the
  case names are left out. Supplemental chains count only at settled positions.
- **The tests** (D214–D215): T1 pivot against the common link; T2 decision grounds and the early critics against the
  later rules; T3 whether the later record sides with the verdicts, beyond persistence and a random-label placebo;
  T4 the wording detectors against the defects named; T5 the critics against each other and the version in the
  Ṣaḥīḥ; T6 3b's trusted-line gap in strata of the same shape; T7 one published isnād-cum-matn study
  (`labels/ilal/replication/`; the rest wait for their PDFs). The code was frozen (`reports/ilal/tests/frozen.json`)
  and run **once** on the held-out half (ba83b44); scores come from that run.
- `make ilal` builds everything from the cases to the report on the development half and writes `reports/ilal.md`
  with figures 22–27; it reads the committed held-out results and never reruns them. Section 17 of the report and
  figure 27 are post hoc (D217): joint and separate answers in T5 (a), which way the critics lean, T3 by defect and
  direction, and T3 on T2's residual. `make ilal-check-frozen` checks the frozen files (one fix since the freeze,
  recorded in `reports/ilal/tests/amended.json`); `make ilal-held-out` reruns the held-out half for reproduction
  only and compares it with the committed result.

## Case studies: single hadith

[reports/cases/README.md](../reports/cases/README.md); DECISIONS D218–D221. Each case takes one hadith that a published
study, or the classical account, has read closely, and sets the study's conclusions beside every layer of itibar:
- the network's structure, with a tree marking the study's hub and ours;
- borrowing per dive;
- the critics' cases and the dictionary passages;
- the wording, the first-written dates and the places;
- the supplemental chains, with and without (D200).

A case states what each method concludes and why they part. It gives no verdict on any hadith.

- **Encode first.** The study's claims go into `labels/ilal/replication/<study>.yaml` and are committed before the
  case runs. Classical accounts are encoded the same way with `kind: classical`, which T7 skips (D218). Passages are
  cut from committed Shamela pages by anchor, never typed (D219).
- **Borrowing per report** (`make cases-borrow`, D220,
  [reports/cases/borrowing.md](../reports/cases/borrowing.md)). Round 2's instrument is applied where a route that
  bypasses a hub meets the hub's versions. The measure, its corpus distributions for dives and non-dives, and its
  reading rule were committed before any case. The reading is asymmetric: a dive that looks borrowed supports the
  scholar; one that does not look borrowed does not refute him. On the bench the instrument finds about a third of
  the planted dives.
- **The cases** (`make case STUDY=<study>`, D221).
  - [ʿĀʾisha's marital age](../reports/cases/aisha_marital_age.md): Little 2022, from his summary.
  - [«إنما الأعمال بالنيات»](../reports/cases/innama_al_amal.md) and [«من كذب علي متعمدا»](../reports/cases/man_kadhaba.md):
    the classical accounts.
  - Juynboll's own studies: his *Encyclopedia* on "Actions are only by intentions", read in the publisher's preview,
    and his 1993 article on Nāfiʿ. His 1989 article on sayings about women still waits for its text.
  - A case's own measures read only the versions that carry the report, because T7's meaning groups also hold other
    hadiths.
  - The studies still waiting for their PDFs are listed in the cases README.
- **The rules on trial** (D276–D283). A study's general rule is stated, its test is committed, and it is run wherever it
  applies. [The Nāfiʿ file](../reports/cases/nafi_file.md) (`make case-nafi`) takes Juynboll's list of 51 traditions.
  Whether the other pupils copied Mālik is asked by likeness to the *Muwaṭṭaʾ*, beside versions known to come from him
  (`itibar.cases.nafi_copies`, D283). The odds in these reports come from the answer key, below.
  `make case-disputes` tests Su's and Özgür's rules on the corpus and makes the reports on
  [the best three and the ten](../reports/cases/su_dives.md), [the night raid](../reports/cases/ozgur_night_raid.md),
  [ʿUrwa's stories](../reports/cases/shoemaker_urwa.md) and
  [the raid of Hudhayl and the men of ʿUrayna](../reports/cases/raid_and_urayna.md).

## The answer key: later chains against surviving books

`src/itibar/answer_key/`, `config/answer_key.yaml`, [reports/answer_key.md](../reports/answer_key.md), D273–D275, D287. Predictions:
[reports/answer_key_predictions.md](../reports/answer_key_predictions.md), committed before anything past the pilot.

- **Unit.** A chain's saying is its smallest C cluster id in `out/network_units/chains.parquet`. Sayings are split into halves A
  and B by a keyed blake2b hash of the id. Definitions were settled on A; B was run once with the code frozen (9555088).
- **Citation.** A chain in another compiler's book, dated after the author's earliest, that passes through him with a teacher
  above. *Direct*: nobody between him and the later compiler has a dated book of his own. *Without transmitters*: no man listed
  under `transmitters` in the config stands below him.
- **Checks out** (`checks`): his dated books hold the saying, in a chain of his own, from the same teacher. Looser figures:
  `saying_held` (any teacher), `theme_checks` (same theme, same teacher).
- **Baseline.** Later chains that miss the author and pass through a man who died within 25 years of him and heard from one of
  his teachers, tested against the author's book. The matched rate weights each teacher by his share of the author's own citations.
- **Held fixed.** A logistic model on categories (author, students, weakest man, place of the common link, age of the later
  book). An effect is the average change in points when every citation is moved from one level to another. Intervals resample sayings.
- **Common link for a citation** is computed with the author's own books left out.
- **Wording.** Likeness is Dice on the words of `tok_cmp` (frame and quoted segments, at least four words). A rebuilt text is a
  vote over versions, one vote per student. *Same book*: two later versions that both came down through the author's transmitters.
  *Separate*: the surviving books of two fellow pupils from one teacher.
- **Dating.** Books up to 180, 211 or 241 AH are hidden. Each rule runs on the later books (Juynboll's set, or all). The earliest
  man it names is *right* if he died no later than the author of the earliest hidden book with that saying from that companion.
- **Borrowing.** The D220 measure, with copies of the hub's own book kept (D274). Known borrowings are versions that came through
  the hub, with the hub cut out of the chain. The innocent are fellow pupils' own books.
- **Scoring.** `score.py`: met, not met or unclear, on half B only.
- **For the case studies:** `reports/answer_key/odds.csv`, one row per rule and condition. `rate` is how often `meaning` holds,
  `against` the same in the comparison named, `ratio` how many times likelier the sign is where the claim is true.

### Part 2: how far back it reaches

`reach.py`, `marks.py` and `strands.py`, the `reach:` block of the config, D284–D287. Predictions:
[reports/answer_key_predictions_2.md](../reports/answer_key_predictions_2.md). The same halves; half B was run once with the code
frozen (3f1f5cf).

- **A student** stands next to al-Zuhrī or Nāfiʿ in a chain. Chains through Mālik are left out, and so are unnamed men and
  students who by their dates cannot have met the teacher.
- **Shared** (`reach.parallels`): a saying, or theme, that Mālik's dated books have from the teacher and another student has from
  him too. Maʿmar and Ibn Jurayj are read in ʿAbd al-Razzāq's books (61, 132, 247, and Maʿmar's *Jāmiʿ*, 63, inside 61). `any_pupil` and `two_pupils` use every
  book up to 211 AH. `other_early` and `other_books` drop ʿAbd al-Razzāq's books and every chain that names him.
- **Baseline.** Mālik's sayings on themes he does not have from that teacher: how often do the same students have those from him?
- **Informant.** Where a saying is shared, does the student name one of the men Mālik names before al-Zuhrī? Chance is how
  often another of al-Zuhrī's sayings from the same companion, in any book, names one of them (`reach.by_companion`, D287).
- **Words.** Pairs of whole texts of one saying, from one companion, set beside part 1's two versions of one book and its fellow
  pupils' books. Each saying weighs one.
- **ʿAbd al-Razzāq.** `elsewhere`: the saying also reaches us from the same man through somebody else. `leaning`: whose text of
  that man is nearer to Mālik's. `readings`: the D220 borrowing measure with Mālik as the hub.
- **Motzki's count.** Yaḥyā's edition (book 8), by our groups (`by_report`) and, for reports about companions and later men, which
  the groups do not cover, by shared rare words (`by_word`: at least 0.35 of the weight, each word weighed by its rarity).
- **Full marks** (`marks.py`). Hide one of an author's dated books and look for its sayings, from the same teacher, in the rest.
  `full` counts each saying once and goes with `score_by_saying`. `as_cited` weighs each by its citations and goes with `score`.
- **Lone strand** (`strands.py`). A line from an author to a later book in which every man between has one student for that saying,
  in the books counted: Juynboll's set, or every later book. Lines with nobody between are left out.
- **Rates of 0 or 1** get the exact one-sided 97.5% bound for that many sayings, since resampling gives them no range.

`make answer-key` takes about 9 minutes with two workers. `make ci-answer-key` runs it on the fixture.

## The lost teachers: rebuilding what early men taught

`src/itibar/lost_teachers/`, `config/lost_teachers.yaml`, [reports/lost_teachers.md](../reports/lost_teachers.md), D293–D298. Predictions:
[reports/lost_teachers_predictions.md](../reports/lost_teachers_predictions.md), committed before anything past the pilot. The halves are the
answer key's. Definitions were settled on A, and B was run once. The answer sheets were scored once.

- **Teachers.** No book of their own in the data, rated 4 or better, died 90 to 215 AH, generation 2 to 10, and at least 100 sayings
  with three students or more: 84. Another 38 with at least 30 such sayings are taken in, if a hidden student of theirs is recovered
  as well as for the middle one of the 84 from the same period.
- **A student** is a named man next to the teacher in a chain, whose dates let them have met, with a whole text of the saying. His own
  text is a vote over what came down from him (`base.Told`, `texts.one_text`).
- **The vote** (`vote.py`). Versions are laid out in columns, word by word. A student's say grows with the square root of the number of his
  own students for that saying. A word stays when its share passes a line, and each saying takes the line (0.25 to 0.5) that brings the
  text nearest to the versions in hand. A run of three words that lost, but that two students have, is kept beside the text.
- **The closest real version** (`closest.py`, D298). The version most like those of the other students, by the same likeness, each of them having one
  vote. In the table of ways, "the version most like the rest" also let a student's own copies speak for each other. Leaving them out came 0.003 nearer on
  half A. It is printed first, from the words that open the text (*qāla rasūl Allāh*) to its last word,
  as the source has it. The end of the chain and the compiler's remarks are left out. Bold: every student has the word at that place, or a stock swap of it. *Much longer* or
  *shorter*: 1.5 times the median of the other students, and at least five words.
- **`texts.parquet`.** `closest_text`, `closest_marks` (where the bold runs stand in it), `closest_student`, `closest_with` (others named beside him),
  `closest_book`, `closest_no` (our source's number), `closest_hadith` (gives the standard number, `numbering.py`), `closest_words`, `others_words`,
  `closest_length`; then `voted_text`, the words most students share. `seams`: neighbours in it that no version has side by side.
  `seams_apart`: neighbours that no version has both of.
- **Hidden student** (`trial.py`). Every version that passes through him is taken out, and the text rebuilt from the rest is set against
  his. Likeness is Dice with repeats on normalised words. Each teacher and saying weighs one, and intervals resample sayings.
- **The harder comparison** (`closest.hidden`, `closest.on_sheets`). The closest real version of the students who are left, set against the same hidden students
  and the same found reports as the voted text. Added after the review. It reads the runs already made, scores nothing and changes no scored figure.
- **Printed range** (`trial.Expected`). The 10th and 90th percentiles of that likeness on half A, for the teacher's period, the number of
  students, and how well the text fits the versions in hand. Cells under 60 hidden students take the next wider one.
- **Same source** (`names.py`). Two students of a teacher, one saying: do they name the same man behind him? Chance is how often another
  of his sayings from the same companion names one of those men (D287).
- **Odds that he taught it.** The answer key's rate (`reports/answer_key/odds.csv`) for that number of students and that weakest man.
- **Shelves** (`shelves.py`). One row for each teacher and saying, for every man who fits the rule. Places are the recorded ones, pooled in the config.
  A man with several counts in each and is marked. *One weak line*: one student, and somebody in the best of the lines rated worse than 4 or unknown.
- **Answer sheets** (`sheets.py`, `labels/lost_teachers/sheets/`). Transcribed by hand from the editions. Every version that passes
  through the sheet's own road below the teacher is hidden. A report is found when the rarer words it shares with a version of the
  teacher's reach half of the weight of both; a torn one, when 0.7 of its own words' weight is found. `rehearse` tries the
  search on our own students. Near misses (0.35 up) and all changed chains were read by eye: `read_by_eye.csv`, `grown.csv`.
  A reading by eye never enters a scored figure. An AI assistant made the transcriptions, matched the names in the chains and did these
  readings. No person has checked them.
- **The climb** (`climb.py`). *Text*: one student's version of a saying from one teacher and one companion, rebuilt from at least two of his
  own students. *Same*: two students of one teacher. *Other*: students of two teachers, neither of whom stands in the other's chain.
  Compared only inside one saying and one companion; a saying has one vote. *Nearer* is the share of sayings where the same-teacher
  pairs are more alike on average, a tie counting half. *Gap* is the mean difference. *Matched* (`climb.evened`): the gap with length,
  difference in length, links to the books and number of students held fixed, by a regression inside each saying and companion.
- **Checks on the climb.** No student in common; nobody in common further down; different cities; neither passes on from the other; the D220
  borrowing measure is silent; the same by theme. False teachers: a share of students dealt to teachers not their own, 40 times.
  Copies: one student's text put in the place of the other's, with the wear of an ordinary retelling.

- **Fuller chains.** `grown.csv` says what a later book has and the page does not. It does not say that the chain grew, since the page and the
  later books come through different students of the same teacher, and the page's own student may have cut it short.

`make lost-teachers` takes about half an hour with three workers. `make ci-lost-teachers` runs the steps on the fixture, with a few
teachers. To ask what a place had by a year: `python -m itibar.lost_teachers shelf Kufa 150 --legal`.

## Outputs

| file | content |
|---|---|
| `out/sayings/records.parquet` | one row per saying (C) or companion report (R), keyed by `unit_id`, with structure and grade receipts. `recorded_grade` is the lowest recorded chain code in that unit (D85). |
| `out/sayings/{chains,nodes,edges}.parquet` | join on `unit_id`. `cluster_id` connects C and R, `group_id` identifies the theme. |
| `out/sayings/unplaced.parquet` | chains with no C assignment, by theme (absent means zero) |
| `out/records.parquet` | one row per meaning group (20,745; `status = no_chains` for the 463 without chains); `kappa_node_θ` keeps each trust threshold's count under the node rule of structure version 5 (D123; not in the site's record JSON) |
| `out/chains.parquet` | one row per chain: flags, chain grade, weakest link, max_rank comparison, v2 verdicts per ruleset |
| `out/bundles/nodes`, `out/bundles/edges` | the bundle graphs, Hive-partitioned by `bucket` (nodes carry `in_bypass`) |
| `out/words.parquet` | transmission word per aligned (sanad, teacher pos) |
| `out/unnamed_tops.parquet` | every chain top that is the unnamed person: mention, designation, method, class, phrase (PR 6 §1) |
| `out/narrators.parquet` | the narrator census (one row per narrator on any bundle) |
| `out/narrator_links.parquet` | teacher → student pairs over every bundle's on-route links, counted in reports and chains (the site's teachers and students) |
| `translations/<kind>.parquet` | the English layer for the site — books, topics, places, critics, narrators, report openings and texts — one row per item with its Arabic source, source hash, producer, model and prompt hash (D102); `translations/checks.parquet` the second-pass check; `translations/hadeethenc.parquet` and `translations/source/hadeethenc_en.jsonl` HadeethEnc's human translations and their join (D101). The saying readings, alternatives, corrections and `agreement.parquet` document D258. No research number uses them |
| `out/texts.parquet` | one row per version (block of a record): raw text and offsets, comparison tokens and their segment labels, kind, chains and attribution (`attrib_basis`, `attrib_chains`, `meeting_rawi`, `designated_rawi`, `alt_chains`), references, stated differences, cuts, companions, book copies (D124–D133) |
| `out/morph.parquet` | CAMeL Tools analyses (roots, lemmas, POS) per word type of the comparison layer (D131) |
| `out/units.parquet` | one row per version × companion: text cluster, report, how it joined (text or reference), weight (D134–D136) |
| `out/sites.parquet`, `out/coverage.parquet` | one row per site × version, at the family and the cluster level: coverage, reading id, reading, class, size, weight; one row per aligned version: family, base, span, aligned share, cuts (D137–D140, D157) |
| `labels/meaning.jsonl`, `labels/meaning.items.jsonl`, `labels/cluster_pairs.jsonl`, `labels/copy_checks.jsonl` | the meaning labels (one row per item × producer), the stratified sample, the labelled pairs that calibrate θ, the hand-checked book-copy links (D133, D135, D141–D144) |
| `bench/params.json`, `bench/parquet/`, `bench/truth/`, `bench/result.json` | the synthetic bench: its parameters, its traditions in the source schema, the truth (versions, mutations, narrators, forgeries, traditions), and the score (D150–D156) |
| `reports/text.md` | the text layer's findings: versions, attribution, references, coverage by collection, clusters and calibration, sites and classes, branch counts, gold, bench, labels, limits |
| `config/glossary.yaml` | the site's glossary, written by hand: terms, the twelve Taqrīb levels, the twelve generations, the tiers of tadlīs (D100) |
| `out/source_template.parquet` | one row per chain: the recorded sentence parsed (family, slots), the template code, the residual class where it differs from the record (PR 7 §1) |
| `out/verdicts.parquet` | one row per critic's claim: book, hadith, quoted span and offsets, claim type, formula family, slots, names resolved (PR 7 §4) |
| `out/critics/` | the claims scored: `tafarrud`, `gharib`, `words`, `shart`, `attribution`, `wafi`, `pairs` (the «وفي الباب» Dice calibration set) (PR 7 §5) |
| `out/books.parquet` | one row per book: its compiler, the year and how it was dated (cited, recorded, `rawis`, undated), the narrator identified as the compiler, genre, reports and chains (`config/books.yaml`, D107) |
| `out/network/` | the network over time, per meaning group and companion report: `chains` (first written, passages), `joins` (join classes), `units` (κ by cutoff), `links` and `steps` (oral-only common links, by variant and by cutoff), `exceptions`, `draws` (the random-order benchmark), `gains`, `routes` (dives), `solitude`, `tabarani`; `stats` and `scores`; `variants/<name>/` the same for each variant |
| `out/records.parquet` (after `make network`) | adds `earliest_attestation`, `earliest_book_id`, `n_dated_chains`, κ at each threshold by each cutoff and over all dated books, and `n_join_<class>` (40 columns, `network_version`) |
| `config/books.yaml`, `lists/source/network_quotes.jsonl` | the book dates and compilers corrected from sources; every quotation with its page text and URL |
| `out/matn_tokens.parquet`, `out/matn_vocab.parquet` | normalized matn tokens and idf for the shāhid overlap |
| `out/stages/<stage>/` | records and chains of each cumulative PR 5 and PR 6 stage (`make stages`) |
| `lists/conditional.yaml`, `lists/conditional_candidates.csv`, `lists/conditional_confirmed.csv` | conditional narrator rulings in force; every proposal with its match evidence; the rows used (`auto` / `needs_review` / `human`) (PR 6 §2) |
| `lists/source/conditional_taqrib.jsonl`, `kawakib_309.jsonl`, `alai_25846.jsonl`, `ightibat_130.jsonl`, `ibn_rajab_9552.jsonl`, `boundary_verdicts.jsonl` | the Taqrīb and Taḥrīr entries of the seed narrators, the three ikhtilāṭ books, Ibn Rajab's section, and the verdicts read for the ṣaḥīḥ/ḥasan line |
| `lists/mudallisin.yaml`, `lists/mudallisin_candidates.csv`, `lists/mudallisin_confirmed.csv` | Ibn Hajar's *Ṭabaqāt al-Mudallisīn* digitized; top-5 narrator candidates per entry; the tier mapping used (`auto` / `human`) |
| `lists/shahid_inspection.yaml`, `reports/shahid_inspection.md` | the 50 cross-group witness candidates read to set the overlap floor, with labels |
| `lists/source/taqrib_sample.jsonl` | the 40-narrator sample against the Taqrīb and Taḥrīr al-Taqrīb (audit §11.7) |
| `lists/kattani.yaml`, `lists/suyuti.yaml` | the classical lists, digitized (al-Suyūṭī secondary, via al-Kattānī) |
| `lists/candidates.csv`, `lists/confirmed.csv` | top-5 group candidates per entry; the mapping used (`auto` / `human`) |
| `reports/audit.md`, `reports/gold.md` | source audit (incl. §10 gold error rate, §11 v2 and every PR 5 correction's before/after, §12 number class and qarāʾin, §13 the thresholds on whole chains before and after); gold-set results |
| `reports/threshold_rule_moves.csv` | every published number the whole-chain rule moved, under structure version 5 and after it (D123; audit §13.4) |
| `reports/lists.md`, `reports/common_links.md`, `reports/chapters.md`, `reports/pools/` | bucket-2 reports |
| `reports/residue.md` | the disagreement with the recorded grades in three layers (aggregation, chain, substance), tagged by mechanical cause, with a seeded sample of receipts (PR 6 §3, PR 7 §3) |
| `reports/source_grade.md`, `reports/source_templates.csv` | the recorded grade decoded: template families, what the template reads, its reproduction and every residual class, the hadith and group rules (PR 7 §1–2) |
| `reports/verdicts.md`, `reports/verdicts_survey.csv` | the critics' claims: the survey, samples, resolution, and the machinery scored against each claim type (PR 7 §4–5) |
| `reports/network_predictions.md` | what each account predicts, with margins and scoring rules, committed before any test was run and not edited |
| `reports/network.md` | the network results: every test with its predictions, result, robustness and limits; every score under every variant; a closing table and a plain-language conclusion |
| `out/wording2/` | 3b round 2 (D174–D184): `split`, the chain-blind measurements (`lexicon`, `slots`, `compatibility`, `telling`, `vulgate`, `measure.json`), the worlds of the chain-blind fit (`worlds/`), the development and held-out runs (`run_development/`, `run_held_out/`, each with its unweighted twin, `variants/`, `notes/`, `scores.json`, `robustness.json`), and round 1's tables on all data for the site (`nodes`, `reports`, `versions`, `entries`, `narrators`, `opps`, `pairs`, `lines`) |
| `reports/wording2_predictions.md`, `reports/wording_round2.md`, `reports/wording2/` | round 2's plan (committed before any chain-aware run), its results, and the committed draws, chain-blind check and development and held-out summaries |
| `bench/wording2/` | the round-2 bench: its parameters and spec, the gates and the tellingness grid |
| `lists/q7.yaml`, `lists/source/q7_attributions.jsonl`, `q7_sources.md` | Q7's two lists from the sources, every attribution with its quote and page |
| `tests/gold/network_routes.csv` | the first-written year and join class of every route pinned by the network gold cases |
| `lists/source/critics_definitions.jsonl` | the classical definitions the claims are scored against, from Shamela with page and URL, checked byte for byte |
| `out/answer_key/{A,B,both}/` | the answer key by half and combined: `citations`, `fellow_pupils`, `failures`, `rebuilt`, the wording pairs, `dating`, `borrowing`, `marks`, `strands`, `reach_*` (Parquet), and each question's results (JSON) |
| `reports/answer_key.md`, `reports/answer_key/odds.csv`, `results.json` | the report; one row per rule and condition, with how often it is right; every figure behind the page (D273–D275, D284–D287) |
| `out/lost_teachers/{A,B,both}/` | the lost teachers by half and together: `hidden`, `names`, `ways`, the climb's pairs, `sheets`, `splits` (Parquet), and their results (JSON) |
| `reports/lost_teachers.md`, `reports/lost_teachers/` | the report; `teachers/` has a page for each man, `answer_sheets.md` every papyrus report beside the closest real version and the voted text; `data/texts.parquet` both for every saying, `data/shelves.parquet` what was taught where, `data/sheets.csv` one row for each report scored, `data/results.json` every figure behind the page (D293–D298) |
| `labels/lost_teachers/` | the answer sheets as transcribed, with pages; the ones not used and why; the near matches and changed chains read by eye |
| `figures/` | fig1 (κ by threshold), fig2 (width by Taqrib layer 1–12), fig3 (list bins), fig4 (common-link death years), fig5 (chapter census), fig6 (the residue by layer, primary tag and direction), fig7 (the critics: tafarrud holds/fails per critic by the breaking route's book date; al-Tirmidhī's verdict classes by κ), fig8 (κ growth by threshold), fig9 (join classes by period), fig10 (oral-only common links: death years by class, law against the rest, and the book boundary), fig11 (dives against through routes, and by book), fig12 (ratings against solitude, tadlīs tiers against «عن»), fig13 (early books against random recording order), fig14–17 (3b: the node test, depth, worlds, fidelity), fig18–21 (3b round 2: the chain-blind check, the node test in both rounds, Q7, the slot map), each with a CSV |

## Gates and gold set

- **Gold set** (`tests/gold/gold.yaml`, 57 entries): 15 mutawatir topics from al-Kattani's *Nazm
  al-Mutanathir* (κ_everyone > 1 and ≥ 10 companions asserted; κ at every threshold recorded), and
  7 gharib / 'aziz / mashhur / mutaba'at cases from Ibn al-Salah, Ibn Hajar, Muslim and al-Tirmidhi,
  asserted down to the exact cut vertices (e.g. *innama al-a'mal* through 'Umar: cut vertices
  'Umar → 'Alqama → al-Taymi → Yahya b. Sa'id al-Ansari (d. 143), κ = 1, ≥ 25 students below Yahya).
  Every chain in the data that contradicts a documented structure is listed by sanad id with its
  reason; the test asserts that list is exact. Bucket 2 adds 11: the siwāk chain through Muḥammad b.
  ʿAmr (level 5; ḥasan li-ghayrihi under `ibn_hajar`, ṣaḥīḥ li-ghayrihi under `ibn_al_salah`, as in
  Ibn al-Ṣalāḥ); the sandals dowry through ʿĀṣim b. ʿUbaydallāh (level 8; no witness inside the group,
  D54, but repaired by a shāhid from a sibling group — Sahl b. Saʿd's report, the one al-Tirmidhī names
  in his «وفي الباب» — D58); a
  maqbūl (level 6) chain followed from its own teacher (mutābaʿa tāmma, code 1); the Kitāb al-ʿAql
  chains (two routes, all through level 12: never upgraded); number class for *innamā* (gharīb
  muṭlaq), *lā yuʾminu* ('azīz), *man kadhaba* (mutawātir by count) and *al-muslim man salima*
  (mashhūr by width, mutawātir by κ since PR 5); qarāʾin; al-Kattānī's entry 2 auto-matched to group 1.
  PR 5 adds 2: al-Aʿmash's ʿan in Muslim (tier 2, no defect) and Qatāda's ʿan from Anas in the *Musnad*
  covered by «حدثنا» in the Ṣaḥīḥayn's chains of the same report (tier 3). PR 6 adds 9: Ḥumayd al-Ḥimyarī's
  «لقيت رجلا صحب النبي ﷺ» (an unnamed companion: a PROPHET edge to u6524, no defect at the top; Ibn Hajar in
  *Fatḥ al-Bārī*); Ibn Lahīʿa through Ibn Wahb (the `via_student` level) and through another student (his own
  level, light); Ismāʿīl b. ʿAyyāsh from the Syrian Shuraḥbīl b. Muslim (the `region_of_shaykh` level) and from
  the Madinan Mūsā b. ʿUqba (level 5, light), as al-Tirmidhī reports al-Bukhārī; Saʿīd b. Abī ʿArūba through
  Yazīd b. Zurayʿ (heard before) and through Wakīʿ (after); Simāk from ʿIkrima (the light defect); Ibn Isḥāq's
  ʿan from Makḥūl in al-Tirmidhī, covered by «حدثني مكحول» in the report's other chains (tier 4; al-Bayhaqī:
  «ذكر فيه سماع محمد بن إسحاق من مكحول»). The sandals entry asserts its repair under `siblings` and its
  in-group result under the default. PR 7 adds 8 from the critics' own claims, each quoted from the corpus text with its
  book, page and hadith: al-Ṭabarānī's «لم يرو هذا الحديث عن نافع إلا محمد بن إسحاق» and «… عن محمد بن سوقة إلا حفص بن
  سليمان» hold (the named narrator a cut vertex of the routes through his teacher); «… عن أبي جعفر الرازي إلا محمد بن
  سليمان بن أبي داود» is broken by a chain of al-Mustadrak (al-Ḥākim d. 405, after the critic's 360), asserted; al-Tirmidhī's
  «حسن غريب» (κ 1, 1, 0, 0) and «حسن صحيح» (κ 1 at every threshold); his «وفي الباب عن ابن مسعود وجابر وأنس» with Ibn
  Masʿūd and Anas found in the sibling groups 777 and 2652; al-Ḥākim's «على شرط الشيخين» that holds, and his «على شرط مسلم»
  for «لا طلاق ولا عتاق في إغلاق» that al-Dhahabī corrects: the check finds Muḥammad b. ʿUbayd outside Muslim, as he says.
  The network adds 5, each read by hand before any corpus test, with the date and join class of the 279 selected
  routes pinned in `tests/gold/network_routes.csv`: the routes of «إنما الأعمال بالنيات» outside ʿUmar (Abū Saʿīd's, which
  Abū Ḥātim called «باطل ليس له أصل», first written in 430 and always through Nūḥ b. Ḥabīb from ʿAbd al-Majīd, the two men the critics blame); «طلب العلم فريضة» (first
  written in 275, ten more companions by 650); «من كذب علي متعمدا» in the books dated by 261 (κ 17, thiqa and above 10);
  Juynboll's dive in zakāt al-fiṭr (Ayyūb's other students are in earlier books, which Motzki says makes it improbable); and Cook's
  «لا تكتبوا عني» (Hammām b. Yaḥyā is the common link in the books dated by 303, 360 and 405, and Zayd b. Aslam by 458,
  through one chain with a dropped name).
- **max_rank gate**: weakest link = `sanads.max_rank` for 100% of chains (577,020/577,020); with the
  book-role positions excluded as the derived grade does, every difference is a chain whose excluded
  compiler (or book transmitter and the compiler after him) is strictly its weakest narrator — the only
  two classes, asserted.
- **Companion band**: for the ten most-narrated groups, upstream's recount ≤ ours ≤ declared
  `sahaba_qty`; corpus-wide (declared ≥ 10) our median ratio to declared is 0.846, inside upstream's
  0.795–0.966; ours exceeds declared in 0.7% of groups.
- **κ = 0 explained**: every group with κ_everyone = 0 has a `kappa_zero_reason`, and `other`
  (a continuous chain but no route) occurs 0 times.
- **The network over time**: every chain has a first-written year or an undated reason; every corrected book date
  cites a source; each later chain has exactly one join class, and new companions appear only in the group unit; every
  oral-only common link is a common link of the full bundle or has one of three named reasons, and unambiguous
  passages never create one the full bundle doesn't have (D116: the brief's subset gate cannot hold as written); κ
  never falls as books are added, and over all dated books it equals the stored κ under the network's rule
  (`kappa_node_θ`, D123) wherever no chain is undated; every committed prediction gets a mechanical score.
- **Thresholds on whole chains** (D123, `tests/test_structure.py`, `tests/test_network.py`): a weak narrator who is
  the only witness to a link between two trusted narrators takes that link and his whole chain with him (the test
  fails under the node rule); the links below him join no other chain's line; a compiler is exempt only where he
  holds his role; a rejected link drops only itself in the nocompat hypothesis. In the records κ never exceeds
  `kappa_node_θ`, and at every threshold it equals the network's `attested` κ (on every fixture report and a fixed
  sample of the corpus).
- **No agreement gate** (removed in PR 5, D63): agreement with the recorded grades is reported in the
  audit, never tested. In its place, rule consistency: fatal chains keep their v1 code, unrepairable
  ones max(v1, 2); every upgrade names an attested witness chain and a divergence class; a cross-group
  witness is a shāhid from another group; the number class follows κ — plus the synthetic tests of
  every PR 5 rule (`tests/test_pr5.py`) and every PR 6 rule (`tests/test_pr6.py`); the unnamed companion ends his
  chain at a companion and splitting his node never lowers κ; every disagreeing group has a direction and its
  primary tag among its tags; the residue's three layers sum to the disagreement count and their signed differences to
  recorded − v2 (PR 7); every critic's claim quotes its hadith text at its offsets (PR 7).
- Also asserted: one record per group; κ_lower = min of the three hypotheses, ≤ κ_nocompat ≤ κ,
  κ_nocompat ≤ κ_nocompat_years ≤ κ, and nested thresholds; cut vertices iff κ = 1; bypass = 0 iff the
  common link is a cut vertex; number class and qarāʾin follow their definitions; recorded values
  untouched; no verdict words (receipts v1 and v2 included).

## Results at a glance (full corpus)

The original group files and historical studies below measure themes. The new structural
records use the same builder at all three levels. The 577,020 grouped chains include 563,600
placed in a saying and 13,420 retained only at theme level. The 76,091 companion reports
include 74,026 with assigned chains.

| Measure | In meaning (theme) | In wording (saying) |
|---|---:|---:|
| Units / with chains | 20,745 / 20,282 | 43,243 / 43,066 |
| κ = 0 among units with chains | 2,874 | 6,853 |
| κ = 1 | 11,224 | 28,456 |
| κ = 2–4 | 4,510 | 6,425 |
| κ = 5–9 | 1,163 | 1,118 |
| κ ≥ 10, everyone | 511 | 214 |
| κ ≥ 10, above matrūk | 361 | 128 |
| κ ≥ 10, ṣadūq and above | 99 | 26 |
| κ ≥ 10, thiqa and above | 49 | 10 |
| κ_lower ≥ 10, everyone / thiqa | 457 / 44 | 187 / 8 |
| κ_lower below κ / years alone lower κ | 2,447 / 734 | 3,882 / 1,230 |
| Gharīb muṭlaq / nisbī | 10,449 / 775 | 26,891 / 1,565 |
| ʿAzīz / mashhūr | 2,691 / 2,982 | 4,150 / 3,393 |
| In Ṣaḥīḥayn / sound routes / ḥuffāẓ / all three | 2,690 / 1,333 / 1,195 / 618 | 4,532 / 1,174 / 1,365 / 501 |
| Upgrades | 2,312 | 3,383 |
| Shāhid / complete mutābaʿa / partial / waṣl | 1,343 / 569 / 297 / 103 | 1,761 / 912 / 530 / 180 |
| v1 agreement, classical / source map | 72.67% / 83.87% | 80.13% / 91.75% |
| v2 Ibn Ḥajar agreement | 71.53% / 76.55% | 78.85% / 85.55% |
| v2 Ibn al-Ṣalāḥ agreement | 72.75% / 75.73% | 81.07% / 84.93% |
| Source template agreement | 86.55% | 97.02% |
| Tafarrud holds, testable | 61.2% | 68.4% |
| Absolute / relative gharīb holds | 24.4% / 29.1% | 38.3% / 38.4% (relative by companion) |
| Ṣaḥīḥ teacher identified | 54.2% | 50.7% |
| Al-Kattānī / al-Suyūṭī reaching ten | 71 / 46 | 61 / 42 by wording bundle (previous auto rule 33 / 22) |

The list row combines split sayings that carry the same wording (D257). With the strongest
carrier alone, 54 / 38 reach ten. The former auto rule left 26 / 20 entries in `meaning_only`
without a resolved saying. With the bundle rule, `meaning_only` falls from 38 / 24 to 10 / 4.
All confirmed wordings resolve. The 21 / 12 below ten and 216 / 53 unmatched counts are unchanged.

The 214 sayings belong to 191 themes. PR 27 used dated chains and node filtering.
Of the original 511 and 49 themes, 187 and 16 respectively contain a qualifying PR 27
cluster. The table counts individual sayings on all assigned chains under D123.
Grade agreement compares with the source’s editorial theme code on the left and the
within-unit D85 minimum on the right. The change therefore includes a change of comparator.
Only another companion in the same saying supplies a default shāhid. A mutābaʿa stays in
the companion’s report. Allowing a shāhid from the parent theme changes 9,433 saying grades
(`code_v2_alt_group`). See [verdicts](../reports/verdicts.md), [lists](../reports/lists.md)
and [ʿilal](../reports/ilal.md#saying-level-comparison-post-hoc) for paired results.

### Historical theme results

![κ across 20,282 meaning groups by narrator-grade threshold, and the share of groups by κ](../figures/fig1_kappa.png)

20,282 groups with chains. κ_everyone: 0 in 14.2% (no unbroken companion-ending route in this
data: 2,448 groups with no companion-ending chain, 426 where every such chain is broken), 1 in
55.3%, 2–4 in 22.2%, 5–9 in 5.7%, ≥ 10 in 2.5% (511 groups); at thiqa and above, ≥ 10 in 49 groups.
κ_lower_everyone ≥ 10 in 457 groups (44 at thiqa and above); κ_lower < κ in 2,447 groups, almost all
through removed incompatible links; removing only the years-incompatible links lowers κ in 734. The
unnamed companion (PR 6): 1,915 chain tops in 501 groups read as an unnamed companion; 82 groups that had
no companion-ending chain now have κ_all ≥ 1; splitting the merged node per student would raise κ_all in 17
groups (`kappa_unnamed_split`).

**What the recorded grade is** (PR 7, [reports/source_grade.md](../reports/source_grade.md)). The source's chain grade is a
template: the weakest level over every position on a map that codes levels 4–6 alike as ḥasan, breaks raising it. It
reproduces 99.68% of the recorded codes in single-chain hadith and 99.62% of all chains read per hadith; chain by chain
92.10%, because in multi-chain hadith the recorded codes are attached to the wrong chains about as often as chance. The
hadith grade is its best chain's (99.47%), the group grade its best chain's (86.77%) except where the editors placed it
below every chain (2,503 groups) or above (181).

**Derived grade** (after the PR 5, PR 6 and PR 7 changes; audit §11). Agreement with the recorded group grade is
reported, never gated, under both code maps (classical / source): v1 72.67% / 83.87%; v2 `ibn_hajar` 71.53% / 76.55%,
v2 `ibn_al_salah` 72.75% / 75.73%; the source's template on itibar's chains (`source_template`) 86.55%, the recorded best
chain itself 86.77%. So most of the distance from v1's 72.7% to full agreement is the code map (levels 5–6: 11.2 points)
and the editors' exceptions (13.2 points), not substance. PR 5's corrections, applied in order (stage table, audit
§11.1): attested witnesses only 72.86% → 73.41% (the block *ours 1 / source 3–5* 562 → 457 groups); tiered tadlīs with
the hearing check and the Ṣaḥīḥayn convention → 74.15%; shawāhid from sibling groups → 73.21%; every light defect
covered → 71.09%; the unnamed person named elsewhere → 71.21%. PR 6's, in order: the unnamed companion → 71.49% (72
groups change); conditional narrator rulings → 71.20% (157 groups; 35 rulings in force on 25 narrators, 353 rows await
the reviewer); sibling shawāhid made a variant → 71.82% (607 groups); the mudallis set the Ṭabaqāt union → 71.53% (159
groups). The class corroboration addresses (v1 code 2, recorded حسن) holds 1,733 groups (v1: 2,556). 2,312 groups are
upgraded; their summary witness is a shāhid in 1,343, a mutābaʿa tāmma in 569, qāṣira in 297, waṣl in 103.

**The residue** (PR 7, [reports/residue.md](../reports/residue.md), fig6). 5,774 of the 20,282 groups (28.5%) disagree with
the recorded grade, in three layers that add up: **aggregation** 2,612 (the recorded group grade is not its best recorded
chain's — the editors), **chain** 88 (the best recorded chain is not the template's on itibar's chains), **substance**
3,074 (the template against the classical ladder). In the substance layer the classical code map's 2 for an uncovered
level-5–6 narrator is the whole difference in 1,043 groups; the rest is the ladder: tadlīs 616 (primary), the unnamed
person 506, corroboration 310 (on 2,061 as a tag), conditional rulings 221, the compiler at pos 0 160, the mursal 123, the
two-break rule 68. PR 6's `chain_choice` (44.8%) and `source_severe` are retired: the first read per-chain recorded codes
that sit on the wrong chains, and both were the editors' layer.

**The critics' verdicts** (PR 7, [reports/verdicts.md](../reports/verdicts.md), fig7). 38,569 claims in 27 books, every span a
substring of its hadith text. Tafarrud, tested as relative claims on the bundle: al-Ṭabarānī's hold in 65.3% of 10,114
testable (the named narrator a cut vertex of the routes through his teacher), al-Bazzār's 52.1%, Abū Nuʿaym's 50.8%; of
al-Ṭabarānī's 3,514 failures 1,110 are broken by a chain in his own works, 1,556 by a book compiled before he died, 824 only
by later books; in 239 failures (4.4%) every breaking chain is a misresolution candidate. al-Tirmidhī's «غريب» is gharīb by
κ in 24.4% (the meaning group pools later books and other companions); his «وفي الباب» companions are found in the same
group for 57.9% of names, with the sibling groups 71.0%, under the grandparent topic 79.2%, and PR 5's Dice floor keeps
7.3% of those true pairs against 0.8% of non-pairs. al-Ḥākim's «على شرط الشيخين»: every man of his chain a narrator of
both in 24.8% (of «على شرط مسلم» 44.8%), the pairings as well in 14.1%. al-Bayhaqī's «رواه البخاري / مسلم في الصحيح عن X»:
the Ṣaḥīḥ's chain through X is in the same group for 54.2%.

**Number class** (on κ_all since PR 5): gharīb muṭlaq 51.5%, gharīb nisbī 3.8%, ʿazīz 13.3%, mashhūr
14.7%, mutawātir by count (≥ 10) 511 groups (2.5%); no route 14.2%. The width reading (diagnostic) has
gharīb 77.0% and 95 groups at ≥ 10; the two readings differ in 31.5% of groups, mostly gharīb by width
with κ ≥ 2 (a lone narrator in a layer the other routes skip). **Qarāʾin**: in the Ṣaḥīḥayn 2,690;
≥ 3 distinct ṣadūq+ routes 1,333; a ḥuffāẓ chain (not gharīb by κ) 1,195; all three 618.

**Lists.** al-Kattānī: 308 entries; 92 auto-matched, of which 71 reach κ_all ≥ 10 in a single group
and 21 do not; 216 await review (75 are topics). al-Suyūṭī (111, via al-Kattānī): 58 auto-matched, 46
reach it. *man kadhaba* (group 1): κ_all 63 (an unnamed companion added), κ_thiqa+ 16, 66 named companions.

**Common links** (compiler roles per edge since PR 5). 21,447 (group, common link) pairs; 51.0% sit at
the companion level. Median death year 88 AH (73 in Ṣaḥīḥayn groups); 30.3% died 100–199 AH (23.4% in
Ṣaḥīḥayn groups). PR 4's second cluster of common links dying 200–300 AH (19% of Ṣaḥīḥayn pairs, 4.5%
now) was an artefact of compilers being terminal nodes: their teachers became the uppermost partial
common link. Below the companions al-Zuhrī now ranks 1st (PR 4: 6th), Qatāda 5th (18th), al-Aʿmash
11th (26th), Shuʿba 17th (37th) and Mālik 41st (131st; his *Muwaṭṭaʾ* is one qualifying branch, D61).

**Chapters.** Across the 13 top-level chapters, 43% (المعاملات) to 57% (الفضائل والمناقب) of groups have
κ_all = 1, and 76% to 92% have at most one thiqa route. **Pools**: the Dajjāl subtree (39 groups) has
κ_all 34 (thiqa+ 16) and 42 named companions; the Mahdī subtree (18 groups) κ_all 11 (thiqa+ 1), 14
companions, mashhūr by width and mutawātir by κ.

**The network over time** ([reports/network.md](../reports/network.md); predictions committed first in
[reports/network_predictions.md](../reports/network_predictions.md)). *Dates*: 576,763 of 577,020 chains have a first-written
year. The early record is thin: 7,174 chains (1.2%) in 23 books by 200 AH, and half the reports (10,260) are attested by
261. 19 books' dates or compilers are corrected from sources (Musnad Zayd is left undated). On the source's own years,
506 more reports would count as attested by 200, all because of four books. *Books and oral chains*: 153,037 chains
(26.5%) hand on an earlier corpus book; in 117,924 of them, that book has the report from the same teacher.
al-Ṭabarānī falls from 4th among the common links below the companions to 628th once book copying is left out. The
share of later chains that hand on an earlier book rises from 18% (361–405 AH) to 41% (406–458), and is still 35%
without al-Bayhaqī's books. Part of that rise is automatic.

The predictions were scored mechanically, and **no account fits every test**. *Routes added later* (S) met 2 of its 15
scored predictions, and one of those, that dives are single strands, is nearly certain by definition. *Real
transmission, progressively recorded* (R) met 4 of 12. *The critics' own account* (C) met 2 of 12. P12 (the lists) could
not be scored: 89 reports are matched, and the floor is 100.

- **Law** (Schacht): law reports' common links are no later than the rest's (+0.2 points dying in or after 100 AH
  [−1.6, 2.1]), and are less often Iraqi (−4.7 points [−6.8, −2.6]).
- **Where later chains join**: 91% of those in classes a–e hand on an earlier book or add a student at or below a common
  link. Routes that join above one or bring a new companion are 13% of the new oral routes, and that share falls in
  later books. Left out one class at a time, though, new companions account for 85% of the κ lost. A
  meaning group can hold several companions' reports, so the companion unit is measured too.
- **Early books against recording order** (P4): by 261 the early books hold 13% fewer lines than random draws of the same
  size, counting everyone (×0.87), and about 5% fewer in companion reports. Among trustworthy narrators there is no
  material shortfall, in either unit, at either date, or in any variant. The scored ratio (×1.06 in groups) is above
  1 because early chains are shorter, so a same-generation ratio (×0.97) is printed beside it. Common links move
  a little more than in the draws, below the 5-point margin in groups but above it in companion reports at the two
  loosest thresholds by 261; among trustworthy narrators the excess is small.
- **Who carries the new routes**: they run through distrusted narrators more than the report's earliest chains in the
  same generations (+4.9 points in groups, right at the margin; +8.9 in companion reports). Dives are much weaker than
  routes through a common link (+28.8 points), and 58% of them have a distrusted narrator, but they are no later. The
  collections Ibn Rajab calls «مجمع الغرائب والمناكير» together have 1.94 times the dive rate of other books of the same
  period. All of that comes from al-Ṭabarānī's *Muʿjams* (×2.20); al-Bazzār's *Musnad* is at ×0.98. Men who
  could have been named earlier but appear late are barely commoner in the new high-joining routes (+0.8 points),
  and 88% of those late-appearing men are *not* rated weak or unknown.
- **The filter**: weaker narrators have fewer reports and students, and at the same number of reports are more often
  their teacher's only student (partial ρ +0.12). At the same number of reports, the link with the number of students
  is −0.07, too weak to count. Among 51 mudallisūn, the tadlīs tiers run the opposite way to the prediction (ρ −0.34).
  This shows coherence, not independence: the critics graded men by looking at much the same routes.
- **Robustness**: 2 of the 39 scores change under any of the six variants.

**Gold error rate.** In the four gold entries inspected chain by chain, 12 of 749 in-scope chains
(1.60%) carry a documented misresolution or dropped link (audit §10).

## Layout

    config/          grades.yaml, structure.yaml, books.yaml, source.yaml; stages/ (the cumulative PR 5 and PR 6 stages)
    src/itibar/      data, audit, audit_pr5, audit_pr6, grades, load, words, unnamed, matn, bundle, flow, structure,
                     derive, corroborate, conditional, residue, residue_report, siblings, pipeline, stages, scope,
                     gold, fixture, figures, cli, pool, lists, mudallisin, provenance, narrators, chapters,
                     source_template, verdicts, critics, critics_report, timeline, network, network_stats,
                     network_report, network_figures, network_gold
    lists/           kattani.yaml, suyuti.yaml, candidates.csv, confirmed.csv, mudallisin*.{yaml,csv},
                     conditional*.{yaml,csv}, shahid_inspection.yaml; source/ (fetched text)
    tests/           unit (flow vs networkx, synthetic bundles, bucket 2, PR 5, PR 6, PR 7), gold, gates; fixture/ (committed sample)
    reports/         audit.md, gold.md, lists.md, common_links.md, chapters.md, residue.md, source_grade.md, verdicts.md,
                     shahid_inspection.md, network_predictions.md, network.md, pools/
    figures/         fig1 – fig13

### External chain audit and supplemental chains

The [external audit](../reports/audit_external.md) compares the six books with
al-Mizzī's *Tuḥfat al-ashrāf* and reports how much of each witness could be
matched. The [maintainer report](../reports/audit_upstream.md) gives the evidence
for any confirmed source differences. See D185–D189 for the accuracy bars,
denominators and review rules.

- `make mizzi-fetch` retrieves the cited edition via Shamela's public MCP into
  `audit/source/`. A completed local witness is validated and reused.
- PR 19's archived run wrote the occurrence map, comparisons and scratch bundle
  recomputations under `out/audit_external/`. The current targets are described
  in the classical identity section below.
- `make chains-extra` validates against both holdouts, then writes
  `out/chains_extra.parquet` and `out/versions_extra.parquet`. Run `make data`
  and `make text` first in a new checkout. Supplemental sanad IDs are negative.
  The chain file includes ordered `rawis` with nulls at unresolved positions and
  `links` with raw offsets, confidence and Arabic. A zero-length row records a
  record for which no chain could be recovered. The version file uses D132.
  The network and 3b read the original files.
- `make review-packets` prepares one packet per queued item or sampled report.
  It reads the baseline bundle, text and 3b outputs. Run the two prompts in
  [the review instructions](../prompts/review_claude.md) after
  the Codex pass. The adjudicated status is `two_family`.

### Classical narrator identities

The identity layer uses al-Mizzī's *Tahdhīb al-kamāl* and Ibn Abī Ḥātim's
*al-Jarḥ wa-l-taʿdīl*. `make identity-fetch` retrieves the text and footnotes
via Shamela's public MCP. The pinned witnesses and edition details live under
[`identity/source/`](../identity/source/). `make identity` writes the biographies,
name forms, cited teacher–student claims, corpus link proposals and identity cards
as Parquet under `out/identity/`. The graph is read from the classical dictionaries
before linking to corpus IDs.

Only **high-confidence** positions count as settled. **Medium-confidence**
positions are proposals. **Unresolved** positions are never counted. Report every
result that uses the layer with and without it. The committed network and wording
analysis (3b) are the baseline. See [D200](../DECISIONS.md) for adoption of corrections.

- `make audit-external` compares the *Tuḥfa* with the corpus and computes the
  effects of the proposed identity changes in `out/identity_audit/`. It reads the
  chains as the source has them, without D269's corrections, because it audits the source.
- `make chains-extra` builds supplemental chains and versions after running both
  holdouts with and without the classical evidence. The files carry confidence
  for each position. `speaker_unconfirmed` marks a missing identification or
  continuity judgment. `disconnected` requires a written break.
- `make identity-target` writes the prediction-blind target sample frame. When
  the identity tables are available, it also writes cited candidate biographies
  and neighbor evidence for the Codex transcription. An independent review
  starts from the candidate frame and reads the original source.
- `make identity-target-score` scores the sealed D199 judgments against the
  rebuilt `chains_extra.parquet` and the same decoder without classical
  evidence. See the report for the high-confidence link and speaker bars,
  the fraction of positions called high, and the ungradable positions.
- `make review-packets` writes the review packets and their topic outcomes under
  `out/`. The [Codex verdicts](../identity/judgments/review_codex.jsonl) cite the
  packets and give the scope of each check. The independent reading and
  adjudication prompts are under
  [`prompts/`](../prompts/).

See [the identity report](../reports/identity.md) and
[the maintainer audit](../reports/audit_upstream.md).

### Did the sayings climb?

The [development report](../reports/climb.md) counts companion and successor records, tests
the scope of the parser and reports a blind 800-pair calibration. Read the
[prospective gates](../reports/climb_predictions.md) before using the candidates. The family
and endpoint checks did not license historical scores. There is no held-out run.

With the source Parquet, text, network, network-units, identity (including D199 candidates),
supplemental chains and ʿilal products available, `make climb` recreates the census,
development retrieval and controls. It checks the regenerated sample against the
[committed reading](../labels/climb/README.md) before scoring and makes no model calls.
`make ci` exercises the census on the extended fixture. The [output guide](../reports/climb/README.md)
describes joins, coverage and missing values.
