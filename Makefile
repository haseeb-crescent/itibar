# itibar — buckets 1 and 2, PR 5, PR 6, PR 7, the network over time. Every target is reproducible from an empty checkout
# (`make lists-fetch` re-downloads the classical list text from Shamela; its output is committed).
# Paths can be redirected with ITIBAR_DATA_DIR / ITIBAR_PARQUET_DIR / ITIBAR_OUT_DIR
# (see src/itibar/paths.py); `make ci` uses that to run on the committed fixture.

UV      ?= uv
PY      := $(UV) run python
PYTEST  := $(UV) run pytest
FIXTURE_PARQUET := tests/fixture/parquet
CI_OUT  ?= .ci-out


.PHONY: text text-report text-repro bench bench-params labels-pending labels-import labels-report
.PHONY: translate translate-pending translate-import translate-status translate-sample translate-checks hadeethenc hadeethenc-fetch
.PHONY: all setup data book-compilers audit words matn bundles stages narrators lists lists-fetch mudallisin mudallisin-fetch provenance-fetch conditional conditional-fetch residue residue-fetch source-template verdicts shahid-inspection chapters pools network network-units network-variants common-link-rules network-report network-gold gold gates test figures fixture ci ci-pipeline ci-base ci-wording ci-network-units ci-test ci-test-main ci-test-rebuild ci-test-late site site-check site-fixture render-gold clean
.PHONY: wording wording-bench wording-bench-params wording-notes wording-worlds wording-report
.PHONY: ilal ilal-fetch ilal-pending ilal-check ilal-import ilal-agree ilal-check-frozen ilal-held-out
.PHONY: wording2 wording2-measure wording2-bench wording2-worlds wording2-dev wording2-report
.PHONY: cases-borrow case cases case-nafi case-disputes

all: data conditional bundles text sayings saying-english stages source-template verdicts audit narrators lists chapters pools residue network network-variants network-report gold figures

setup:
	$(UV) sync

## make data: download hadith-kg.db (pinned revision, sha256-verified) and convert to Parquet/DuckDB
data: setup
	$(PY) -m itibar.data

## make book-compilers: recompute the derived book_compilers table (book transmitters) without reconverting
book-compilers:
	$(PY) -c "from itibar import load; load.write_book_compilers()"

## make audit: re-verify upstream facts, write reports/audit.md (regenerates config/grades.yaml labels)
audit:
	$(PY) -m itibar.audit

words:
	$(PY) -m itibar.words
	$(PY) -m itibar.unnamed

## make matn: normalized matn tokens and idf for the shahid overlap -> out/matn_tokens.parquet, out/matn_vocab.parquet
matn:
	$(PY) -m itibar.matn

## make bundles: B(g) for every meaning group -> out/bundles/, out/records.parquet, out/chains.parquet
bundles: words matn
	$(PY) -m itibar.pipeline

## make stages: the PR 5 corrections applied cumulatively (config/stages/) -> out/stages/ (audit section 11.1)
stages:
	$(PY) -m itibar.stages

## make narrators: narrator census (out/narrators.parquet) + reports/common_links.md + fig4
narrators:
	$(PY) -m itibar.narrators

## make lists: parse lists/source -> lists/*.yaml, match to groups, bin -> reports/lists.md + fig3
lists:
	$(PY) -m itibar.lists all

lists-fetch:
	$(PY) -m itibar.lists fetch

## make mudallisin: parse Tabaqat al-Mudallisin and match it to rawis -> lists/mudallisin*.{yaml,csv}
mudallisin:
	$(PY) -m itibar.mudallisin all

mudallisin-fetch:
	$(PY) -m itibar.mudallisin fetch

## make provenance-fetch: the 40-narrator sample against the Taqrib and Tahrir (Shamela) -> lists/source/taqrib_sample.jsonl
provenance-fetch:
	$(PY) -m itibar.provenance fetch

## make conditional: conditional narrator rulings from lists/source/ -> lists/conditional*.{yaml,csv} (PR 6 §2)
conditional:
	$(PY) -m itibar.conditional build

## make conditional-fetch: re-download the Taqrib/Tahrir entries of the seed and the ikhtilat books (Shamela)
conditional-fetch:
	$(PY) -m itibar.conditional fetch-kawakib
	$(PY) -m itibar.conditional fetch-books
	$(PY) -m itibar.conditional fetch-taqrib
	$(PY) -m itibar.conditional refresh-tahrir

## make residue: reports/residue.md + figures/fig6_residue.* from out/records.parquet (PR 6 §3)
residue:
	$(PY) -m itibar.residue report

## make residue-fetch: Taqrib/Tahrir verdicts of the narrators most often weakest at the sahih/hasan line
residue-fetch:
	$(PY) -m itibar.residue fetch

## make source-template: the source's grade decoded (sanads.hukum templates, reproduction, the group rule)
##   -> out/source_template.parquet, reports/source_grade.md, reports/source_templates.csv (PR 7 §1-2)
source-template:
	$(PY) -m itibar.source_template all

## make verdicts: the critics' own verdicts extracted and scored -> out/verdicts.parquet, out/critics/,
##   reports/verdicts.md, reports/verdicts_survey.csv, figures/fig7_critics.* (PR 7 §4-5)
verdicts:
	$(PY) -m itibar.verdicts survey
	$(PY) -m itibar.verdicts extract
	$(PY) -m itibar.critics all

## make shahid-inspection: reports/shahid_inspection.md from lists/shahid_inspection.yaml
shahid-inspection:
	$(PY) -m itibar.siblings inspect

## make chapters: chapter census over the topic tree -> reports/chapters.md + fig5
chapters:
	$(PY) -m itibar.chapters

## make pools: the two pooled-bundle case studies (topic subtrees) -> reports/pools/
pools:
	$(UV) run itibar pool --topic 28754 --save reports/pools/mahdi
	$(UV) run itibar pool --topic 28661 --save reports/pools/dajjal

## make network: book dates, the oral/book split and the network over time -> out/books.parquet, out/network/,
##   and the per-report columns in out/records.parquet (~7 min). Needs bundles, narrators, lists and verdicts.
network:
	$(PY) -m itibar.network

## make network-units: post hoc cluster/report network, writing only to ITIBAR_OUT_DIR/network_units.
##   Takes the existing pipeline outputs as inputs. Set NETWORK_UNITS_WORKERS to limit parallel work.
NETWORK_UNITS_WORKERS ?= 8
network-units:
	$(PY) -m itibar.network_units --workers $(NETWORK_UNITS_WORKERS)
	$(PY) -m itibar.network_unit_report

## make network-variants: the same for every variant in config/structure.yaml -> out/network/variants/ (~40 min)
network-variants:
	$(PY) -m itibar.network --variant all

## make common-link-rules: ours and Juynboll's common-link rule side by side (D266) -> out/common_link_rules/,
##   reports/common_link_rules/ and reports/common_link_rules.md (~40 min). Needs the network, wording and ilal outputs.
common-link-rules:
	$(PY) -m itibar.network --variant common_link
	$(PY) -m itibar.network_units --variant juynboll --workers $(NETWORK_UNITS_WORKERS)
	$(PY) -m itibar.network_units --variant juynboll_sources --workers $(NETWORK_UNITS_WORKERS)
	$(PY) -m itibar.common_link_rules all
	$(PY) -m itibar.common_link_report tables
	$(PY) -m itibar.common_link_report

## make answer-key: later chains checked against surviving books (D273) -> out/answer_key/, reports/answer_key/ and
##   reports/answer_key.md (~9 min). Reads books, chains, network_units, texts, units and the wording inputs; writes none
##   of them. ITIBAR_ANSWER_KEY_DIR sends its own output elsewhere. Half B: once for each part, 2026-12-24 and 25.
.PHONY: answer-key ci-answer-key
ANSWER_KEY_WORKERS ?= 2
answer-key:
	$(PY) -m itibar.answer_key run --half A --workers $(ANSWER_KEY_WORKERS)
	$(PY) -m itibar.answer_key run --half B --workers $(ANSWER_KEY_WORKERS)
	$(PY) -m itibar.answer_key combine
	$(PY) -m itibar.answer_key report

## make lost-teachers: the lost teachers rebuilt, the shelves, the answer sheets and the climb (D293) -> out/lost_teachers/,
##   reports/lost_teachers/ and reports/lost_teachers.md. Reads books, chains, network_units, texts and units; writes none of them.
##   ITIBAR_LOST_TEACHERS_DIR sends its own output elsewhere. Half B and the answer sheets: run once, 2026-12-26. `harder` reads those
##   runs and scores nothing (D298).
.PHONY: lost-teachers ci-lost-teachers
LOST_TEACHERS_WORKERS ?= 3
lost-teachers:
	$(PY) -m itibar.lost_teachers trial --half A --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers trial --half B --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers build --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers rehearse
	$(PY) -m itibar.lost_teachers sheets
	$(PY) -m itibar.lost_teachers climb --half A --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers climb --half B --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers harder --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers further --workers $(LOST_TEACHERS_WORKERS)
	$(PY) -m itibar.lost_teachers pages
	$(PY) -m itibar.lost_teachers report

## make network-report: score the predictions -> out/network/{stats,scores}.parquet, reports/network.md, fig8-fig13
network-report:
	$(PY) -m itibar.network_stats
	$(PY) -m itibar.network_report

## make network-gold: rewrite tests/gold/network_routes.csv from the gold entries (review the diff by hand)
network-gold:
	$(PY) -m itibar.network_gold

## make gold: gold-set report (reports/gold.md) + gold tests
gold:
	$(PY) -m itibar.gold > /dev/null
	$(PYTEST) -q -m gold tests/test_gold.py

gates:
	$(PYTEST) -q -m gate tests/test_gates.py

test:
	$(PYTEST) -q -n auto

figures:
	$(PY) -m itibar.figures

## make fixture: sampled, committable Parquet subset for CI (gold + top-10 + 300 random groups)
fixture:
	$(PY) -m itibar.fixture

## make ci: the whole pipeline and test suite on the fixture (no 1.6 GB download). GitHub runs the same parts as
## separate jobs (.github/workflows/ci.yml): ci-base, then ci-wording and ci-network-units, and the tests in three
## groups. Every test file is in exactly one group: ci-test-main takes whatever the other two do not name.
CI_ENV     = ITIBAR_PARQUET_DIR=$(CURDIR)/$(FIXTURE_PARQUET) ITIBAR_OUT_DIR=$(CURDIR)/$(CI_OUT)
CI_WORKERS ?= $(shell getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
CI_TESTS_REBUILD := tests/test_reproducible.py
CI_TESTS_LATE    := tests/test_network_units.py tests/test_catalogue.py tests/test_sayings.py tests/test_answer_key.py \
                    tests/test_lost_teachers.py

ci:
	$(MAKE) ci-pipeline
	$(MAKE) ci-test

ci-pipeline:
	$(MAKE) ci-base
	@# neither part reads what the other writes: each gives the serial run's results with the other's output absent
	$(MAKE) ci-network-units & n=$$!; $(MAKE) ci-wording; w=$$?; wait $$n && exit $$w
	$(MAKE) ci-answer-key
	$(MAKE) ci-lost-teachers

ci-base:
	$(CI_ENV) $(PY) -m itibar.words
	$(CI_ENV) $(PY) -m itibar.unnamed
	$(CI_ENV) $(PY) -m itibar.matn
	$(CI_ENV) $(PY) -m itibar.pipeline
	$(CI_ENV) $(PY) -m itibar.verdicts extract
	$(CI_ENV) $(PY) -m itibar.critics score
	$(CI_ENV) $(PY) -m itibar.network --workers $(CI_WORKERS)
	$(CI_ENV) $(PY) -m itibar.text.versions
	$(CI_ENV) $(PY) -m itibar.chains_extra --serial
	$(CI_ENV) $(PY) -m itibar.climb --fixture
	@# morph and units each read only texts.parquet, and write files the other does not read
	$(CI_ENV) $(PY) -m itibar.text.morph & m=$$!; $(CI_ENV) $(PY) -m itibar.text.units; u=$$?; wait $$m && exit $$u
	$(CI_ENV) $(PY) -m itibar.text.align
	@# network_units weighs wordings with wording2/telling.parquet, and falls back without a word if it is missing
	$(CI_ENV) $(PY) -m itibar.wording2.split
	$(CI_ENV) $(PY) -m itibar.wording2.measure

ci-wording:
	$(CI_ENV) $(PY) -m itibar.sayings
	$(CI_ENV) $(PY) -m itibar.wording.run
	$(CI_ENV) $(PY) -m itibar.wording.analysis
	$(CI_ENV) $(PY) -m itibar.wording2.run2 --half development
	$(CI_ENV) $(PY) -m itibar.wording2.analysis2 --half development
	$(CI_ENV) $(PY) -m itibar.ilal.names usage
	$(CI_ENV) $(PY) -m itibar.cases all --skeleton --out $(CURDIR)/$(CI_OUT)/cases

ci-network-units:
	$(CI_ENV) $(PY) -m itibar.network_units --fixture --workers $(CI_WORKERS)

# the two halves do not read each other; --fixture goes without the critics' list, which the fixture has not got
ci-answer-key:
	$(CI_ENV) $(PY) -m itibar.answer_key run --half A --workers 1 --fixture & a=$$!; \
	$(CI_ENV) $(PY) -m itibar.answer_key run --half B --workers 1 --fixture; b=$$?; wait $$a && exit $$b
	$(CI_ENV) $(PY) -m itibar.answer_key combine

ci-lost-teachers:
	$(CI_ENV) $(PY) -m itibar.lost_teachers fixture

ci-test:
	$(CI_ENV) $(PYTEST) -q -n auto

ci-test-main:
	$(CI_ENV) $(PYTEST) -q -n auto $(addprefix --ignore=,$(CI_TESTS_REBUILD) $(CI_TESTS_LATE))

ci-test-rebuild:
	$(CI_ENV) $(PYTEST) -q $(CI_TESTS_REBUILD)

ci-test-late:
	$(CI_ENV) $(PYTEST) -q -n auto $(CI_TESTS_LATE)

## The text layer (3a, DECISIONS D124-D158): versions tied to chains, text clusters and reports, the sites where
## versions differ, their classes, and the meaning labels -> out/texts.parquet, out/units.parquet, out/sites.parquet,
## reports/text.md (~4 min on the corpus; morph needs data/camel, fetched on first use)
text:
	$(PY) -m itibar.text.versions
	$(PY) -m itibar.text.morph
	$(PY) -m itibar.text.units
	$(PY) -m itibar.text.align
	$(PY) -m itibar.text.report

text-report:
	$(PY) -m itibar.text.report

## make text-repro: build the text layer twice from the current outputs' inputs (out/repro/a: one worker, hash seed 1;
##   out/repro/b: every core, hash seed 271828) and compare every output byte for byte (D158; ~15 min on the corpus)
text-repro:
	$(PY) -m itibar.text.digest twice out/repro

## make bench: the synthetic test bench from the committed bench/params.json -> bench/parquet (source schema),
##   bench/truth, the text layer on it (bench/out, not committed) and bench/result.json
bench:
	$(PY) -m itibar.bench all

## make bench-params: re-derive bench/params.json from the corpus outputs (change rates and pairs; needs make text)
bench-params:
	$(PY) -m itibar.bench params

## What the words say about the chains (3b; reports/wording_predictions.md, DECISIONS D158-)
## make wording-bench: the 3b bench (v3, D159) from bench/wording/params.json -> bench/wording/main and null (not
##   committed; they regenerate), then the bench gate -> bench/wording/gate.json (~2 min)
wording-bench:
	$(PY) -m itibar.bench wording
	$(PY) -m itibar.wording.benchgate

## make wording-bench-params: re-derive bench/wording/params.json from the corpus outputs (120 siblings)
wording-bench-params:
	$(PY) -m itibar.bench wording-params

## make wording-notes: the instrument check on the compilers' notes (§7, D170) -> out/wording/notes.{parquet,json}
wording-notes:
	$(PY) -m itibar.wording.notes

## make wording-worlds: the simulated worlds (§3.7, D169) -> out/wording/worlds/: the 1,000 sampled reports (from
##   chains and books only), their trees, the drift and retelling factors, the anchors, the 600 main worlds and the
##   simulator variants (~11 h on 18 cores; a stopped run resumes). The predictive check's worlds need the corpus's
##   summaries, so they run in `make wording`.
wording-worlds:
	$(PY) -m itibar.wording.worlds sample
	$(PY) -m itibar.wording.worlds params
	$(PY) -m itibar.wording.worlds factors
	$(PY) -m itibar.wording.worlds run --set anchors
	$(PY) -m itibar.wording.worlds run --set main
	$(PY) -m itibar.wording.worlds run --set variants

## make wording: the real run and its variants (§2-§3, §9) -> out/wording/{nodes,reports,versions,entries,narrators,
##   ...}.parquet; the posterior, the predictive check's worlds, the posterior again; the scores and robustness;
##   then the post hoc work (D173): 20 honest worlds that record the pass share by depth, and posthoc.json
wording:
	$(PY) -m itibar.wording.run --variants
	$(PY) -m itibar.wording.worlds infer
	$(PY) -m itibar.wording.worlds run --set ppc
	$(PY) -m itibar.wording.worlds infer
	$(PY) -m itibar.wording.analysis
	$(PY) -m itibar.wording.analysis --robustness
	$(PY) -m itibar.wording.worlds run --set posthoc_r
	$(PY) -m itibar.wording.analysis --post-hoc

## make wording-report: reports/wording.md and figures/fig14-fig17
wording-report:
	$(PY) -m itibar.wording.report

## 3b round 2: count only the differences that tell (reports/wording2_predictions.md, DECISIONS D174-). Long jobs
## run under caffeinate where it exists, so a Mac does not sleep mid-run.
CAFF := $(shell command -v caffeinate >/dev/null 2>&1 && echo caffeinate -i)
## make wording2-measure: the split and the chain-blind measurements (D174, D178) -> out/wording2/ (split, measure.json,
##   lexicon, compatibility, telling, vulgate); texts, book dates and meaning labels only
wording2-measure:
	$(PY) -m itibar.wording2.split
	$(PY) -m itibar.wording2.measure

## make wording2-worlds: the slot simulator's chain-blind fit and check on the development half (D179), from the
##   committed draws in reports/wording2/draws/ -> out/wording2/worlds/ (~2.5 h on 18 cores)
wording2-worlds:
	$(PY) -m itibar.wording2.worlds2 sample
	$(PY) -m itibar.wording2.worlds2 params
	$(PY) -m itibar.wording2.worlds2 real
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set coarse --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 fit --stage coarse
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set refine --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 fit
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set refine2 --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 fit
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set check --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 check

## make wording2-bench: the round-2 bench (v4 at the fit's values, its null twin, gate 8's stock bench) and its gates
##   (D182) -> bench/wording2/{params.json, spec.json, gate.json, choose.json}; `benchgate2 --choose` set the
##   tellingness formula once (config/wording2.yaml `telling`), and the gates set m3, m3_mixed and m6 (`thresholds`)
wording2-bench:
	$(PY) -m itibar.bench wording2-params
	$(CAFF) $(PY) -m itibar.bench wording2
	$(CAFF) $(PY) -m itibar.wording2.benchgate2

## make wording2-dev: the development half (step 5, exploratory): the round-2 instrument, 100 chain-aware worlds (only
##   if the chain-blind check passed; draws committed in reports/wording2/draws/dev.json), scores and the notes check,
##   the unweighted variant and the robustness runs
wording2-dev:
	$(CAFF) $(PY) -m itibar.wording2.run2 --half development
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set dev --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 infer --half development
	$(PY) -m itibar.wording2.analysis2 --half development
	$(PY) -m itibar.wording2.analysis2 --half development --notes
	$(CAFF) $(PY) -m itibar.wording2.run2 --half development --variant unweighted
	$(PY) -m itibar.wording2.analysis2 --half development --variant unweighted
	$(CAFF) $(PY) -m itibar.wording2.run2 --half development --robustness
	$(PY) -m itibar.wording2.analysis2 --half development --robustness

## make wording2: the confirmation run on the held-out half (step 7; once), then all data for the site. The anchors'
##   and main worlds' draws are committed before it; the predictive check's draws come from the main posterior and
##   are committed before they run; the simulator variants run only if that check passes (§7 of the plan). The
##   chain-blind check of step 3 failed (D179), so every chain-aware world step prints that it is skipped
wording2:
	$(PY) -m itibar.wording2.worlds2 sample --half held_out --confirm
	$(PY) -m itibar.wording2.worlds2 params --half held_out --confirm
	$(PY) -m itibar.wording2.worlds2 real --half held_out --confirm
	$(CAFF) $(PY) -m itibar.wording2.run2 --half held_out --confirm
	$(CAFF) $(PY) -m itibar.wording2.run2 --half held_out --confirm --variant unweighted
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set anchors --confirm --parallel 6 --workers 3
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set main --confirm --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 infer --half held_out --confirm
	$(PY) -m itibar.wording2.worlds2 draws --set ppc
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set ppc --confirm --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 infer --half held_out --confirm
	$(CAFF) $(PY) -m itibar.wording2.worlds2 run --set variants --confirm --parallel 6 --workers 3
	$(PY) -m itibar.wording2.worlds2 infer --half held_out --confirm
	$(CAFF) $(PY) -m itibar.wording2.run2 --half held_out --confirm --robustness
	$(PY) -m itibar.wording2.analysis2 --half held_out --confirm
	$(PY) -m itibar.wording2.analysis2 --half held_out --confirm --variant unweighted
	$(PY) -m itibar.wording2.analysis2 --half held_out --confirm --notes
	$(PY) -m itibar.wording2.analysis2 --half held_out --confirm --robustness
	$(CAFF) $(PY) -m itibar.wording2.run2 --half all --confirm

## make wording2-report: reports/wording_round2.md and out/wording2/ tables
wording2-report:
	$(PY) -m itibar.wording2.report2

## The meaning labels (DECISIONS D141-D144): labels/meaning.jsonl is the contract; any producer writes it through
## `import`, which checks every row against the current outputs.
## make labels-pending ROLE=codex OUT=dir [RESAMPLE=1]: the sample items that role has not labelled, in batches
labels-pending:
	$(PY) -m itibar.text.labels pending --out $(or $(OUT),labels/pending) $(if $(ROLE),--role $(ROLE),) $(if $(RESAMPLE),--resample,)

## make labels-import FILES="dir/*.jsonl" PRODUCER=family:YYYY-MM-DD:pass [MODEL=...]
labels-import:
	$(PY) -m itibar.text.labels import $(FILES) --producer $(PRODUCER) $(if $(MODEL),--model $(MODEL),)

labels-report:
	$(PY) -m itibar.text.labels report

## The critics' case files (docs/prompts/ilal.md; DECISIONS D192-). The four ʿilal works are fetched from Shamela
## (committed under ilal/source/), cut into cases (ilal/cases/), and read by two model families under one contract
## (labels/ilal/contract.md). make ilal-fetch re-downloads the sources (about two hours, one request at a time).
ilal-fetch:
	$(PY) -m itibar.ilal.sources

## make ilal: segment the cases, read the three label sets into tables, resolve the names, link each case to its
## report, map the corpus chains onto the versions, run the tests on the development half, run the replication set,
## the post hoc analyses (D217) and write reports/ilal.md with figures 22-27 (D208-D217; about an hour). It reads the
## committed results of the development and held-out runs (reports/ilal/tests/) and never reruns the held-out half;
## the development rerun goes to out/ilal/tests/development/ (since D217 it differs from the committed one in T2 on
## the pairs whose flags were numpy booleans).
ilal:
	$(PY) -m itibar.ilal.segment
	$(PY) -m itibar.ilal.cases
	$(PY) -m itibar.ilal.names usage
	$(PY) -m itibar.ilal.names
	$(PY) -m itibar.ilal.link
	$(PY) -m itibar.ilal.mapping
	$(PY) -m itibar.ilal.tests --half development
	$(PY) -m itibar.ilal.replication
	cp out/ilal/tests/replication.json reports/ilal/tests/replication.json
	$(PY) -m itibar.ilal.posthoc
	$(PY) -m itibar.ilal.report

## make ilal-check-frozen: the files the held-out run used, against the hashes committed before it (frozen.json) or a
## change recorded after it with its decision (amended.json)
ilal-check-frozen:
	$(PY) -m itibar.ilal.posthoc check-frozen

## make ilal-held-out: the held-out half, for reproduction only. It was run once, at commit ba83b44, and is scored
## from that run. Reproduce it at ba83b44: on later commits the D217 flag fix changes T2 on two pairs, so the
## comparison below reports a difference there and nowhere else. A rerun replaces nothing.
ilal-held-out: ilal-check-frozen
	$(PY) -m itibar.ilal.tests --half held_out
	cmp out/ilal/tests/held_out/results.json reports/ilal/tests/held_out.json

## make ilal-pending ROLE=codex FAMILY=codex OUT=labels/pending/ilal/codex [BATCH=25]: the cases that family has not
## labelled, in batches, with the contract beside them
ilal-pending:
	$(PY) -m itibar.ilal.labels pending --role $(ROLE) --family $(or $(FAMILY),$(ROLE)) --out $(or $(OUT),labels/pending/ilal/$(ROLE)) $(if $(BATCH),--batch $(BATCH),)

## make ilal-check FILES="dir/*.jsonl": the gate, read only
ilal-check:
	$(PY) -m itibar.ilal.labels check $(FILES)

## make ilal-import FILES="dir/*.jsonl" FAMILY=codex PRODUCER=codex:YYYY-MM-DD:pass [MODEL=...]
ilal-import:
	$(PY) -m itibar.ilal.labels import $(FILES) --family $(FAMILY) --producer $(PRODUCER) $(if $(MODEL),--model $(MODEL),)

## make ilal-agree [A=claude B=codex]: field-by-field agreement between two label sets
ilal-agree:
	$(PY) -m itibar.ilal.labels agree --a $(or $(A),claude) --b $(or $(B),codex) --out reports/ilal/agreement_$(or $(A),claude)_$(or $(B),codex).json

## The English layer (DECISIONS D102). translations/<kind>.parquet is the contract; any producer writes it
## through `import`, which checks every item against the current Arabic source.
## make translate-pending OUT=dir [FIXTURE=1]: the missing or stale items as JSONL work sets for a session
translate-pending:
	$(PY) -m itibar.translate pending --out $(or $(OUT),translations/pending) $(if $(FIXTURE),--fixture,)

## make translate-import FILES="dir/*.jsonl" PRODUCER=session:YYYY-MM-DD:label [MODEL=...]
translate-import:
	$(PY) -m itibar.translate import $(FILES) --producer $(PRODUCER) $(if $(MODEL),--model $(MODEL),) $(if $(FIXTURE),--fixture,)

translate-status:
	$(PY) -m itibar.translate status $(if $(FIXTURE),--fixture,)

## make translate: the optional Message Batches path (needs `uv sync --extra translate` and API credentials)
translate:
	$(UV) run --extra translate python -m itibar.translate api $(if $(FIXTURE),--fixture,)

.PHONY: translate-sayings
translate-sayings:
	$(PY) -m itibar.translate api --backend go

## make translate-sample / translate-checks: the second pass on 200 random items (translations/checks.parquet)
translate-sample:
	$(PY) -m itibar.translate sample --n 200 --out $(or $(OUT),translations/check-sample.jsonl)

translate-checks:
	$(PY) -m itibar.translate record-checks $(FILE) --checker $(CHECKER)

## make hadeethenc-fetch: HadeethEnc's English items (API v1) -> translations/source/hadeethenc_en.jsonl (slow, polite)
hadeethenc-fetch:
	$(PY) -m itibar.hadeethenc fetch

## make hadeethenc: join them to the groups -> translations/hadeethenc.parquet (no network)
hadeethenc:
	$(PY) -m itibar.hadeethenc build

## make publish: package existing outputs and upload changed files to the public dataset
.PHONY: publish publish-prepare publish-sections
publish:
	$(PY) -m itibar.site.publish
publish-prepare:
	$(PY) -m itibar.site.publish --prepare $(if $(PUBLISH_DIR),--dest "$(PUBLISH_DIR)",)
publish-sections:
	$(PY) -m itibar.site.publish --sections-from "$(SECTION_REVISION)"

## make site: build the static reader at config/site.yaml's pinned dataset revision
site:
	$(PY) -m itibar.site

site-check:
	$(PY) -m itibar.site --check

## make site-fixture: use the Parquet outputs from make ci
site-fixture:
	ITIBAR_PARQUET_DIR=$(CURDIR)/$(FIXTURE_PARQUET) ITIBAR_OUT_DIR=$(abspath $(CI_OUT)) $(PY) -c 'from itibar.narrators import build; build()'
	ITIBAR_PARQUET_DIR=$(CURDIR)/$(FIXTURE_PARQUET) ITIBAR_OUT_DIR=$(abspath $(CI_OUT)) $(PY) -m itibar.site.publish --fixture
	$(PY) -m itibar.site --published-dir $(CI_OUT)/publish --dest $(CI_OUT)/site
	$(PY) -m itibar.site --check --dest $(CI_OUT)/site

render-gold:
	for g in 319 276 397 2852 1581; do $(UV) run itibar render $$g; done

clean:
	rm -rf out $(CI_OUT) .pytest_cache bench/out

.PHONY: mizzi-fetch
## make mizzi-fetch: download the cited Shamela edition via its public MCP server
mizzi-fetch:
	$(PY) -m itibar.mizzi_fetch

IDENTITY_OUT := $(if $(ITIBAR_OUT_DIR),$(ITIBAR_OUT_DIR),out)
IDENTITY_DIR := $(IDENTITY_OUT)/identity
.PHONY: identity identity-fetch identity-target identity-target-score chains-extra audit-external review-packets

## make identity-fetch: fetch both classical dictionaries through Shamela's public MCP
identity-fetch:
	$(PY) -m itibar.identity_fetch

## make identity: rebuild the independent graph and corpus link proposals from the pinned text
identity:
	$(PY) -m itibar.identity

## make identity-target: write the prediction-blind, stratified D199 candidate frame
identity-target:
	$(PY) -m itibar.identity_gold
	if test -f "$(IDENTITY_DIR)/cards.parquet"; then $(PY) -m itibar.identity_gold packets; fi

## make identity-target-score: score the frozen D199 judgments against both decoder conditions
identity-target-score: identity-target
	$(PY) -m itibar.identity_gold score
	$(PY) -m itibar.identity_gold score --baseline --output $(IDENTITY_DIR)/target_score_baseline.json

## make chains-extra: score both holdouts with and without the classical evidence and rebuild supplemental outputs
chains-extra: identity
	$(PY) -m itibar.chains_extra validate --baseline
	$(PY) -m itibar.chains_extra validate --baseline --realistic
	$(PY) -m itibar.chains_extra validate
	$(PY) -m itibar.chains_extra validate --realistic
	$(PY) -m itibar.chains_extra

## make audit-external: compare the Tuḥfa and test identity changes in scratch output
audit-external: identity
	$(PY) -m itibar.audit_external --identity $(IDENTITY_DIR) --output $(IDENTITY_OUT)/identity_audit --previous identity/pr19_positions.jsonl.gz
	$(PY) -m itibar.identity_report

## make review-packets: build the classical evidence packets and the topic ledger
review-packets: identity
	$(PY) -m itibar.review_packets --identity $(IDENTITY_DIR) --output $(IDENTITY_OUT)/review

## Worked cases: one hadith, a study or classical account against every layer (reports/cases/; DECISIONS D218-).
## make cases-borrow: the borrowing measure's corpus distribution, its rates on the round-2 bench (the bench world from
##   `python -m itibar.bench wording2`, bench/wording2/main/) and its reading rule (D220)
##   -> out/cases/borrowing_*.parquet, reports/cases/borrowing.{json,md} (~2 min)
cases-borrow:
	$(PY) -m itibar.cases.borrow all

## make case STUDY=<study>: one worked case from its encoding (labels/ilal/replication/<study>.yaml) -> reports/cases/
##   <slug>.md and reports/cases/data/<slug>.json (D221; needs the corpus outputs: make all, network, text, wording2,
##   ilal); the prose of a written case is src/itibar/cases/prose/<slug>.md
case:
	$(PY) -m itibar.cases $(STUDY)

## make case-nafi: Juynboll's list of 51 traditions from Nāfiʿ -> reports/cases/nafi_file.md and data/nafi_* (D276-D279, D283)
case-nafi:
	$(PY) -m itibar.cases.nafi_file run

## make case-disputes: two rules on the whole corpus, then the dispute reports -> reports/cases/ (D280-D283)
case-disputes:
	$(PY) -m itibar.cases.disputes corpus
	$(PY) -m itibar.cases.disputes cases

## make cases: every encoded case
cases:
	$(PY) -m itibar.cases all

.PHONY: climb
climb:
	$(PY) -m itibar.climb.build

.PHONY: climb-repair
climb-repair:
	$(PY) -m itibar.climb.reproduce

.PHONY: sayings saying-english saying-ilal gold-membership
# Requires bundles and text. Does not recompute the corpus network.
sayings:
	$(PY) -m itibar.sayings

saying-english:
	$(PY) -c 'from itibar import hadeethenc as h; h.build(output=h.paths.OUT_DIR/"sayings/hadeethenc.parquet", sayings=True)'

saying-ilal:
	$(PY) -m itibar.ilal.sayings

gold-membership:
	$(PY) -c 'from itibar.gold import freeze_membership; freeze_membership()'
