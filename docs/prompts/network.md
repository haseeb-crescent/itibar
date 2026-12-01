# itibar — network findings: does the transmission network itself show signs of later invention?

Paste as the first message of a fresh Claude session opened at the root of `itibar` on `main`. Save this file as `docs/prompts/network.md` in the PR. Read `README.md`, `DECISIONS.md`, `reports/audit.md`, `reports/common_links.md`, `reports/verdicts.md` and the briefs in `docs/prompts/` before writing code; they define every term used below. `make data` downloads the pinned source; `make all` rebuilds every output.

## What itibar is

Every hadith comes with an isnad, the chain of named people who passed it down to the book that records it. Overlay every chain of one report across all books and you get a graph from the Prophet to the books: the isnad bundle. itibar builds that graph for every one of 20,745 reports (577,024 chains, 425 books; hadith-kg, CC-BY) and computes on it what the hadith sciences have always computed by hand:

* how many independent lines a report has (κ, a minimum vertex cut, at four narrator-grade thresholds);
* who every line passes through (cut vertices);
* where it first spreads to several students who carry it on (common links);
* the classical number class;
* the grade the critics' narrator ratings imply, with and without corroboration.

Every number comes with a receipt. PR 7 (merged as #8) decoded the dataset's own grades and tested 38,569 of the classical critics' claims against the graph. The outputs are a dataset, a paper, and a site (https://haseeb-crescent.github.io/itibar/). The standing rule: the machinery computes and reports; it never issues a verdict of its own.

## The paper this serves

The paper asks one question: are the isnads a record of real transmission, and how far back can that transmission be verified? That is the central dispute of Western hadith studies:

* Schacht: legal traditions were put into circulation in the 2nd century and their chains projected back.
* Juynboll: a report's common link is its likely originator; the single strands above him, and the "dives" that bypass him, are later inventions.
* Cook: isnads "spread" over time, so later sources show more routes and the common link is an artefact.
* Motzki, Schoeler and Görke: where the wording of a report follows its chains, the transmission is real and can be dated, often to the late 1st century.

It has always been argued from hand-picked cases. itibar can test it on every report, three independent ways:

1. Where reports begin to spread. The common links.
2. Whether routes multiplied as later books were written. Cook's prediction.
3. Whether the wording follows the branches. Bucket 3, not this PR.

What we have so far, at face value: 72% of the common links of reports in al-Bukhārī and Muslim died before 100 AH, against 58% across all books; most of them are companions. But those dates come from the chains themselves, so on their own they cannot answer a skeptic who says the early branches were added later.

**The frame.** The skeptics run two claims together.

* The phenomenon: later books carry routes earlier books lack; some chains were invented after the fact.
* The inference: therefore the isnad system cannot be trusted, and nothing can be verified before the 2nd century.

The phenomenon is not in dispute. The classical critics recorded it themselves, in whole books of fabricated reports and weak narrators (Ibn al-Jawzī's al-Mawḍūʿāt, Ibn ʿAdī's al-Kāmil); their grading exists because fabrication happened. The question is the inference: did the critics' filter catch the invention, so that what they trusted shows no sign of it?

Wael Hallaq ("The Authenticity of Prophetic Ḥadîth: A Pseudo-Problem", Studia Islamica 89, 1999) argued that the authenticity debate misreads the tradition. It never claimed certainty for most hadith. It graded its own knowledge: certainty for the rare mutawātir, probability for the āḥād, rejection for what it caught. itibar can test that grading on the whole corpus: is the tradition's calibration sound?

This PR builds the tests; it does not argue the conclusion. The paper argues it from what the tests show. The machinery and the report stay neutral, and every account is scored the same way.

This PR makes test 1 defensible and runs test 2. Its centre is the one thing the graph has never used: time. Every chain first appears in writing in a book whose compiler died in a known year. That date is the latest moment the route can have been invented. It turns the graph into a history of when each route enters the record.

## The task

Give every chain the date it was first written down, separate oral transmission from the copying of books, and use those two things to test, on the whole corpus, the structural predictions of three accounts of hadith transmission: the skeptical, the traditional, and the classical critics' own. The predictions are committed before the results are computed.

### Write the predictions first

Before running any test on the full corpus, commit `reports/network_predictions.md`: for each test below, what each account predicts and what result would count against it. The commit must precede the results commit; git history is the record. Do not edit it afterwards. If a test needs redefining once you see the data, add the new definition as a variant, report both, and say why in DECISIONS.

The three accounts, stated as predictions the graph can check:

* S (routes added later):
   * independent lines per report grow as later books are added;
   * the growth comes mostly from routes that join the report's bundle above its common link, or share nothing with the earlier bundle;
   * those routes run disproportionately through weak, unknown or late-appearing narrators;
   * common links move earlier when later books are included;
   * routes that bypass a common link ("dives") are late and weak;
   * legal reports have later common links than others (Schacht).
* R (real transmission, progressively recorded):
   * later books mostly add students lower down existing branches, or transmit earlier books;
   * new routes resemble early ones in reliability at the same generation;
   * common links are already in place in the earliest books that hold the report;
   * dives look like ordinary routes.
* C (the classical critics' account: invention happened, and the filter caught it):
   * late routes exist and grow in later books;
   * the late routes concentrate among narrators the critics rated weak, abandoned or unknown;
   * counting trustworthy narrators only, independent lines and common links stay stable as later books are added;
   * dives are mostly weak;
   * the multiplicity behind the classical mutawātir lists comes largely from routes the critics distrusted.

The critics said openly that late collections are full of odd routes (gharāʾib). After the canonical books were written, they treated isnads mainly as a way of keeping the transmission of those books alive. Ibn al-Ṣalāḥ says so in the Muqaddima (the types on the conditions of transmission), and al-Bayhaqī says so before him: find both passages, verify them against the Shamela page text, and quote them as C's source.

S and C agree that late routes appear. They differ on who carries them and on whether the trusted core moves. That is why every test is reported at all four thresholds, and why the trustworthy-only results decide between them.

The predictions file scores every test against S, R and C, and states what result would count against each.

## Definition of done

1. **Dating.**
   * A book catalogue, `out/books.parquet`, with one row per book:
      * the compiler, his death year (`books.author_death_year`, else the compiler's `rawis` record, else a dated source you cite) and how it was dated;
      * the book's genre (`tasnif`), its number of reports and chains.
   * Every chain gets `first_written` = its book's compiler's death year, and every report its earliest attestation.
   * Report coverage by period: how many reports and chains are first attested by 200, 261, 303, 360, 405, 458 AH and in all books, and which surviving early books carry the early period.
   * Undated books are listed and left out of time analyses, never guessed.
2. **Oral transmission and the copying of books.** A chain that passes through the compiler of a book in the corpus, for a report that compiler's own book contains, is from that point on transmitting his book, not adding an oral route.
   * Classify every such passage, together with PR 5's book transmitters and per-edge compiler roles.
   * Recompute the common-link census on oral transmission only.
   * Show the boundary: by death decade, the share of common links that are compilers of corpus books (al-Ṭabarānī, d. 360, is today the 4th-ranked common link below the companions).
   * Quote the classical statements that mark this transition, and Schoeler's argument on the oral and the written for the Western side.
   * Any narrator whose role in a report is ambiguous goes in a variant, not a default.
3. **The unit.**
   * Every measure is computed for the meaning group and for the companion report: the chains of a group that end at one companion. That is the unit at which "more routes for the same report" means what Cook means.
   * New companions appearing for a report over time is a separate measure (S predicts attribution to more companions in later books).
4. **Where reports begin to spread, made defensible.** Common-link death years (oral only), each with its counts:
   * by collection class;
   * by chapter, law against the rest. This is the direct test of Schacht's claim about legal traditions;
   * by the common link's residence (`rawis.iqama`), per generation. Schacht also located the origin of legal traditions in Iraq. Record coverage, since residence is missing for some narrators.

   Robustness for every headline number:
   * k = 2 and k = 3;
   * the four thresholds;
   * κ_lower, with same-name narrators merged;
   * with and without the unnamed companion;
   * reports with at least 3, 5 and 10 chains.

   Stability: the common link computed on the books dated up to each cutoff, against all books. Does it move earlier as later books are added?
5. **The growth test (Cook).**
   * κ per report at each threshold as a function of the cutoff year; growth curves for the corpus, by collection class and by chapter.
   * For every chain first written after the earliest attestation of its report, classify where it joins the bundle of the earlier chains, by the last node it shares with them:
      * (a) it transmits an earlier book;
      * (b) it joins at or below the earlier common link (a new student lower down an existing branch);
      * (c) it joins above the earlier common link (a new branch from an early figure);
      * (d) it shares nothing but the Prophet (a new route);
      * (e) it ends at a companion not yet attested for the report.
   * For each class:
      * its count by period;
      * the reliability of its new segment (weakest Taqrīb level), against early chains' segments at the same generations;
      * the share of its new segment's narrators who appear in no book dated before it, for any report;
      * its transmission words.
   * Which classes the growth in κ comes from, at each threshold.
   * The classical cross-check: al-Ṭabarānī's tafarrud claims broken only by later books (`out/verdicts.parquet`, PR 7). Classify each breaking route the same way. A 4th-century critic said "only Y"; these are the routes that appeared afterwards.
6. **Dives (Juynboll).**
   * Routes that bypass a report's common link and reach his teacher or above (`in_bypass` and the bypass definitions in the README), against routes through the common link:
      * reliability;
      * first-written date;
      * whether they are single strands;
      * the books that carry them.
7. **The critics' filter against the network.** This tells the reader whether the thiqa threshold is a principled filter or an arbitrary one.
   * Ratings against corroboration. For each narrator, relate his Taqrīb level to:
      * how many reports and students he has;
      * his solitude rate: how often he is the only student carrying a report from his teacher, a cut vertex.
   * Tadlīs tiers against behaviour. Ibn Ḥajar's five tiers against each mudallis's measured share of «عن» among his known transmission words (`narrators.muanan_share`).
   * Report correlations with their uncertainty, and say plainly that the critics saw much the same network, so this shows coherence, not independence.
8. **Gold.** Each case gets its source, with every route's date and class asserted:
   * «إنما الأعمال بالنيات»: the routes not through ʿUmar, when they first appear and through whom. The critics held them to be mistakes.
   * «طلب العلم فريضة على كل مسلم»: many weak routes. When did they appear?
   * «من كذب علي متعمدا»: its κ in the books dated by 261.
   * One dive that Juynboll discusses, and one tradition that Cook discusses, if the reports are in the corpus. Find them in their published work.
9. **The results, written up.** `reports/network.md`, written as a results section:
   * for each test: the question, the three accounts' predictions (quoted from the committed predictions file), the result with its counts, the robustness table, and what the result does and does not show;
   * a closing table: test, S predicted, R predicted, C predicted, observed;
   * a short closing section in plain words: which account the results fit and where each fails. If none fits a test, say so. If the results support no account, the report says that too.

Plus:

* figures fig8 onwards (κ growth curves by threshold; join classes by period; common-link death years, oral only, by collection class and chapter; dives against routes through the common link; ratings against solitude);
* per-report columns in `out/records.parquet` (earliest attestation, κ at each cutoff, counts of each join class), so the site can show each report's history later.

No sentence in the report says a hadith is or isn't authentic.

## Gates and housekeeping

* Gates as before: `other = 0`, max_rank, Menger, PR 6 and 7 invariants. New gates:
   * every chain has a `first_written` or an undated reason;
   * the join classes partition the later chains;
   * oral-only common links are a subset of all common links.
* `structure.version` and `derive.version` bump only if their outputs change; state which. DECISIONS D106 onwards, each with the alternative.
* README: a "Time and the network" section (first written dates, oral against book, the join classes), with the classical and Western sources quoted and verified. A subagent on a cheaper model checks the quotes against the page text, as in PRs 4–7.
* Regenerate audit, census, chapter census, figures, fixture (add the gold groups) and README numbers. CI green; the site still builds within its budget.
* Open a PR against `main`; commits authored as the repository owner (`Haseeb Chaudhry <haseeb@crescentintel.com>`), no agent attribution trailers of any kind (no Co-Authored-By, no session links).

## What's on the shelf

* `bundle.py`: node ids P/r/m/g/c/b; compiler nodes `c<author_no>`, book sinks; book transmitters.
* `structure.py`:
   * thresholds, flow, cut vertices, PCL/CL with per-edge compiler roles;
   * `in_bypass` and the bypass definitions;
   * continuity: tabaka window, hearing age.
* `flow.py`: Menger, disjoint routes.
* `narrators.py`: the census; `narrator_links.parquet`.
* `out/verdicts.parquet`: al-Ṭabarānī's breaking routes, already classed by own works / earlier / later books.
* `chapters.py`: the topic tree.
* `config/structure.yaml`.
* `books.author_death_year`, `books.tasnif`; `rawis.death_year`, `tabaka`, `iqama`, `death_place`, `rank_no`; `lists/mudallisin.yaml` (tiers).

## Decisions already made

* The predictions of S, R and C are committed before the results; nothing is tuned to them.
* Time is the compiler's death year of the first book that records a chain: an upper bound on when the route existed, never a date of origin.
* Copying an earlier book is not a new route.
* Every test at four thresholds, at both units, with robustness.
* The machinery reports what the network shows; the paper argues what it means.

## Out of scope

The wording of reports: variants, alignment, the finer wording-level unit, and narrators' measured precision belong to bucket 3. Also out: the site (store the per-report columns only), and the review rows.

## How to work

1. Build the dating and the oral/book split first, and look at the book catalogue before trusting any curve: which early books survive decides what "early" can mean.
2. Commit the predictions.
3. Run each test on the gold reports and read their bundles by eye before running it on the corpus.

Where the data presents a case these definitions do not settle, choose, record it in DECISIONS with the alternative, and keep going. Surface what we did not think to ask: a pattern in where routes join, a period where growth jumps, a region or a book that behaves differently. That is a goal of this PR.
