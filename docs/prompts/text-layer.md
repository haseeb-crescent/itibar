# itibar 3a: the text layer

## Context
itibar (github.com/haseeb-crescent/itibar) is an open-source, corpus-scale study of hadith transmission. It merges every recorded chain of a report into a network and measures that network: independent lines, common links, and grades derived from the classical rules with receipts. The machinery issues no verdicts. It is published as a dataset, a site and a paper.
The paper asks one question: are the chains a record of real transmission, and how far back can that be verified?
The network findings (PR 13; `reports/network.md`) answered with timing. Some late growth exists, but it is small and sits among narrators the critics distrusted, and the trusted core does not grow. That argument has one weak point. The critics rated men partly by looking at the same chains, so ratings are not independent evidence.
The texts are the independent witness. When a saying really passes from a teacher to several students, each line's wording drifts in its own way, and every change is inherited by everyone below the narrator who made it. So the wording should carry the shape of the chains. A version whose chain was attached after the fact carries the wording of the family it was copied from. That is the classical critics' own method: iʿtibār (gathering routes to find mutābiʿ and shāhid), comparing versions (Muslim's Tamyīz), and the ʿilal literature's weighing of disagreement among a teacher's students. Western isnād-cum-matn analysis asks the same question one hadith at a time, by hand. Nobody has done it for a whole corpus.
Bucket 3 does it in two PRs. This PR (3a) builds the text layer and produces no findings. The next PR (3b) commits its predictions first, then runs the tests: whether wording follows the chains, how far back each report's text can be traced, borrowing, where additions enter, narrator precision against the critics' ratings, and the critics' claims retested. 3a must give 3b everything it needs, measured well enough that 3b's results can be trusted.

## The task
Turn every recorded text in the corpus into a clean version tied to the right chain. Group versions that are the same saying. Line them up so every difference between versions is one row holding every version's reading. Label each difference. Build a synthetic test bench with known answers, so the next PR's methods can be checked before they touch real data.

## Rules that hold throughout
No peeking. On real data, compute nothing that compares wording with chain structure: no within-branch versus across-branch similarity, no wording trees set against chain trees, and no exploratory version of either. 3b's predictions must be written before anyone has seen those numbers. Coverage counts are fine, for example how many reports have full texts on two or more branches below some narrator.
Units are built from text alone. Grouping versions into the same saying must not use chain information, apart from the companion, and only where this brief says so. Otherwise 3b's tests would be circular.
Do a lot, and surface what this brief misses. The sources carry conventions and noise this brief does not name. Find them, handle them, and record each in DECISIONS.

## What to build

### 1. A version for every text, tied to the right chain
The source gives each hadith's full text (`nass`), the start and end of the saying (`matn_start`, `matn_end`), and every narrator mention with its character offsets (`hadith_rawis`).

- What counts as the text. The text runs from the end of the chain to the end of what was transmitted.
  - It includes the companion's narrative frame ("we went out with the Messenger of God ﷺ…"). The source's `matn_start` often leaves the frame in the chain part, but it is transmitted wording and it varies.
  - It excludes names and transmission terms, and the compiler's remarks after the text (grades, "and X also narrated it").
  - Chains that a compiler adds after the text (taʿlīq, "and Abū Muʿāwiya said: …") carry no wording of their own.
  - Mark segments inside the text: the frame, the quoted words, narrators' insertions (يعني, "X said:", doubt markers such as أو كما قال and شك), and compiler notes. Doubt markers are evidence, not noise.
- Which chain a text belongs to. About half the chain instances in the fixture belong to hadith with several chains and one text (taḥwīl, ح), so this decision carries a lot of weight.
  - One chain: the text is that chain's.
  - "The wording is X's" (واللفظ لفلان): the text belongs to the chains through X.
  - No designation: the text is evidence only for the narrator where all of that hadith's chains meet, and for everyone above him. It does not belong to any one of the branches below him.
  - Record the "last chain owns the text" rule, al-Bukhārī's known habit, as a stored alternative attribution so 3b can test sensitivity.
- Kinds of version.
  - full;
  - partial (the compiler cut it, whether marked by وذكر الحديث / فذكر الحديث بطوله / إلى أن قال or found by comparison);
  - "same as" (مثله, بمثل حديث): the compiler asserts identical wording, so it inherits the target's text but is flagged as the compiler's assertion;
  - "similar to" (نحوه, بمعناه): no wording evidence;
  - "same/similar, except…" (غير أنه قال, وزاد, إلا أنه): parse the stated difference and store it as partial evidence tied to that chain. These are compilers' own notes on how students' versions differed, so treat them as primary data;
  - no text.
Resolve each "same as" or "similar to" to its target, usually the preceding hadith in the same book. Report what fraction resolve.
- Copies of earlier books. When a version's chain runs through an earlier compiler whose book has a version of the same text, record that link and whether the texts are identical. This is the network's join class (a).
- Two layers of text. Keep the raw text. The comparison layer:
  - strips vowel marks, because modern editors added them;
  - unifies letter variants (أ إ آ ا, ة ه, ى ي, hamza seats);
  - removes blessing formulas (ﷺ, صلى الله عليه وسلم, رضي الله عنه…), punctuation and tatweel.
Vowel marks and blessing formulas must never count as variants.
- Roots and lemmas. Choose an open, pinned morphological analyzer; CAMeL Tools is the default candidate. It must run reproducibly in CI on the fixture. Report its coverage on classical text.


### 2. Units

- Text clusters: versions of the same saying, built from text alone within each meaning group. A meaning group can hold several different sayings, and one companion can tell several. Calibrate the "same saying" threshold on a labelled sample of pairs and report precision and recall.
- Reports: a text cluster × companion. This is the unit 3b tests. Handle chains with two companions (عن أبي هريرة وأبي سعيد) and the unnamed companion explicitly.
- Store stable ids for clusters and reports, and the link to the source's meaning group.


### 3. Lining up

- Within each text cluster, align every version into one table of sites. A site is one place where versions differ: a word swapped, words added or dropped, or a change of order.
- Identical readings at a site must be recognised as the same reading. 3b traces inheritance through shared readings, so this is the property that matters most.
- Record coverage for every version at every site: covered, not covered because the compiler cut it, or not covered because it is a fragment. A version that simply does not reach a passage must never read as an omission.
- Big clusters run to hundreds of versions. The method must be deterministic and fast enough for the full corpus.


### 4. Labels for every difference

- Deterministic classes for every site:
  - spelling (left after normalisation);
  - same root, different form (نية/نيات, verb forms);
  - function word;
  - substitution with a different root;
  - added or dropped words (size, and whether at the edge or inside);
  - change of order;
  - the segment the site falls in (frame, quoted words, insertion).
3b's main tests run on these classes and weights alone. They must not depend on model judgments.
- Meaning labels. Some substitutions and additions keep the meaning (transmission by meaning, which the classical scholars allowed) and some change it. That is a language judgment.
  - Build a label contract like `translations/` (D106/D122): an export of pending sites, a labels file with a `producer` field per item, and an import with checks.
  - Label a stratified calibration sample of about 3,000 sites with Claude subagents (Sonnet), then check a sample of every batch yourself.
  - Write `docs/prompts/labels-codex.md`, a paste-ready prompt for Haseeb to run the same sample through Codex. When both families' labels are imported, `reports/text.md` reports their agreement and how well each deterministic class predicts "meaning changed". Disagreements are marked unsure.
  - 3b labels the specific sites its tests need through the same contract.


### 5. A gold set collated by hand
Collate about 40 reports by hand, reading the Arabic, and make the text layer reproduce them: attribution, kinds, segments, clusters, sites, coverage and classes. Include:

- report 319 (إنما الأعمال بالنيات), including al-Ḥumaydī's version, where Ibn Ḥajar discusses the missing first half of the hijra clause;
- the textbook cases where they are in the data:
  - an addition by a trusted narrator: وجعلت تربتها لنا طهورا;
  - narrators' words merged into the Prophet's: أسبغوا الوضوء, and the ending of Ibn Masʿūd's tashahhud;
  - unresolvable disorder: the hadith of the line (الخط);
- several multi-chain hadith from Muslim with and without واللفظ ل;
- "same as… except…" notes;
- al-Bukhārī's cut versions;
- a large cluster such as من كذب علي.

These cases are 3b's ground truth for where additions enter. 3a's job is to make sure each one appears correctly in the text layer.

### 6. The test bench
Generate synthetic traditions with known answers, in the same parquet schema as the source, so every later stage runs on them unchanged.

- Shapes: real chain trees taken from real reports, including the book layers.
- Transmission: a seed text drifts edge by edge. Change rates by class come from real data: the differences between versions in the same text cluster. That is a description of variation, not a comparison with chains, so it does not break the no-peeking rule. Substitutions draw on substitution pairs actually observed in the corpus. Narrators get varying carefulness, recorded as truth and not tied to the critics' ratings.
- Compiler and editor effects: near-identical book copying, cuts, "same as" and "similar to" references, multi-chain texts with and without a designated wording, compiler notes, and editorial noise (vowel marks, blessing formulas, spelling).
- Planted forgeries, labelled:
  - a branch whose chain was attached to a version copied from another branch;
  - a dive that copies a later version;
  - a swapped companion;
  - a narrator who mixes two teachers' versions;
  - a single strand invented above a real common link.
The last one is undetectable by design. It is there to prove the methods do not claim to detect it.
- Two jobs:
   1. Run the text layer on the bench now and report how well it recovers attribution, kinds, clusters, shared readings, coverage and classes.
   2. Ship the bench with its truth files for 3b, whose tests must pass it before they run on real data.


## Outputs

- `out/texts.parquet`: one row per version, with the raw and comparison text, segments, kind, attribution (chains, or the meeting narrator), the alternative attribution, any reference target, the book-copy link, book and compiler.
- `out/units.parquet`: clusters, reports, and links to meaning groups.
- `out/sites.parquet`: one row per site × version, with the reading, coverage and class.
- `labels/` with its contract, and `bench/` with the generator and truth.
- `make text`, `make bench`, `make labels-pending`, `make labels-import PRODUCER=…`.
- `reports/text.md`, with:
  - coverage by book and collection: versions by kind, attribution outcomes, references resolved, copies of earlier books;
  - how many reports have full texts on two or more branches below some narrator, by the narrator's generation;
  - the morphological analyzer's coverage;
  - cluster calibration;
  - the result on the gold set;
  - the result on the bench;
  - label agreement once the Codex labels are in.
- DECISIONS entries with the alternatives for every choice above, and a README section explaining the text layer to a reader.
- The site does not change in 3a.


## Done means

- Everything above runs on the full corpus and on the fixture.
- The gold set and the bench pass at levels you report and justify.
- `make ci` passes, with tests for attribution, references, normalisation, coverage, shared readings, and a bench round trip.
- Nothing on real data compares wording with chains.
- Open a PR. Commits are authored as Haseeb Chaudhry haseeb@crescentintel.com, with no Co-Authored-By or session trailers.
