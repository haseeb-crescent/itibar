# Method

itibar gathers every recorded chain of narrators for each hadith, joins them into one picture, and measures how the
saying reached the books. It applies the classical rules step by step, shows its working and gives no verdict of
its own. The [full definitions](METHODS.md) and the [record of every decision](../DECISIONS.md) are on GitHub.

## Where the data comes from

The chains, narrators, books and ratings come from the
[Hadith Knowledge Graph](https://huggingface.co/datasets/emadjumaah/hadith-kg), an open database under the CC BY 4.0
licence: 715,790 narrations with 577,024 recorded chains through 49,844 narrators. It was built from a 2017 copy of an
Arabic hadith project that it does not name. So who each name refers to, the grouping by meaning, the ratings and the
recorded grades are that project's work, and their origin cannot be traced. itibar checks them where it can, against
[al-Mizzī's index of the six main books](../reports/audit_external.md) and the printed narrator dictionaries.

## Chains, sayings and themes

A chain is one path of narrators from the Prophet to a book. For each saying, itibar draws all its chains as one tree,
with each narrator appearing once.

A saying is one wording: versions close enough to be the same text, grouped by a fixed rule that looks only at the
words. A theme is a group of sayings with one meaning, as the source database groups them: 43,243 sayings in 20,745
themes. Counting by saying can split a hadith and hide lines; counting by theme can join different texts. So the
saying's count is a floor and the theme's a ceiling, and the site shows both.

## Independent lines

Two lines are independent when they share no narrator. itibar counts the most chains that can be picked with no
narrator in common. By Menger's theorem this equals the fewest narrators whose removal would cut every chain, so a
count of one means a single narrator carries them all.

The count is repeated without the narrators the critics abandoned, for truthful narrators and above, and for
trustworthy narrators only. A narrator who fails a level removes his whole chain.

## Whose ratings, and how the grade is worked out

Each narrator has a level on Ibn Ḥajar's twelve-step scale, from companion (1) to liar (12). A check of 40
against the printed books found that for narrators of the six main collections these levels follow *Taḥrīr Taqrīb
al-Tahdhīb*, Maʿrūf and al-Arnaʾūṭ's revision of Ibn Ḥajar; for everyone else
they are the source's editors' own verdicts. Narrators who hid gaps in their chains are ruled on from Ibn Ḥajar's
*Ṭabaqāt al-Mudallisīn*.

The grade follows the classical rules. A chain is as strong as its weakest narrator, and a missing link caps it. A
light weakness can be made up by another chain that avoids the weak point; a severe one cannot. Where the scholars
read a rule in two ways, both are computed. Every step is on the saying page, beside the source's own grade, and
[the residue](../reports/residue.md) sorts every difference by cause.

## How the claims were tested

- **Known cases.** Every build checks itibar against [cases the classical works describe](../reports/gold.md), with
  each difference explained.
- **Predictions first.** Each study of transmission committed its predictions, and how they would be scored, before
  the test ran.
- **Half the data held back.** For the second wording study and the critics' case files, the method was built on one
  half of the data and run once on the other, and only that run is scored. For the critics' case files, a fix to the
  inputs meant running the held-back half again. No prediction changed except one, which moved from not met to unclear,
  and the report gives both results and says the cause is unknown. The climb study also sealed a sample.
- **Failures reported.** Failed tests stay in the reports. The simulated histories meant to measure how
  far the record falls short of honest transmission did not reproduce the real texts, so no rate is claimed.

## How AI was used

Language models did five research jobs. Every label names the model that wrote it.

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
- **The forgery tests.** Claude Opus 5.6 read 80 sayings that looked new, to see whether an earlier book had them, and
  listed the men two dictionaries call invented. Claude Haiku 5.5 copied the names of Sayf's supposed inventions from a
  web page, and Claude Opus 5.6 tidied them.

No person graded these labels, and a planned hand check of the case files was not done.

No independent-line count and no grade uses a model; both follow fixed rules. Sayings are grouped from their words
alone; the rule's one cut-off was chosen by testing it on 800 pairs of versions that Claude Sonnet 5.5 labelled.
The source database does not say how its themes were formed.

AI coding assistants (Claude Code and Codex) wrote most of the code, working from my briefs, which remain in the
repository history. The ideas behind itibar, including its questions, its methods and the design of each study, are my
own. Every number comes from that code and can be rebuilt from the source, the saved labels and the
[published grouping into sayings](METHODS.md#rebuilding-the-saying-layer).

## What itibar cannot tell you

- **Whether a hadith is authentic.** It reports the chains and what the classical rules give.
- **What the record does not show.** A chain borrowed or made up without a trace looks like any other. A book's
  date is only the latest a line can have been written down, not when it began.
- **More than its source allows.** Mistakes in the source's names, groupings and ratings carry into every count. Of
  113,947 narrator links compared with al-Mizzī, 21,217 were confirmed and 476 looked wrong; the rest are unsettled.
- **Anything from the English.** The translations are a reading aid; the Arabic is the text.

## How to check a number or reuse the data

- On a saying page, **For specialists** gives each count's steps and the chains to download.
- The [dataset on Hugging Face](https://huggingface.co/datasets/HacCH/itibar) lists every file with its row count and
  checksum, and the [code](https://github.com/haseeb-crescent/itibar) shows how each was built.
- The data are under CC BY 4.0, crediting the Hadith Knowledge Graph, and the code under MIT. To cite itibar, use the
  [citation file](../CITATION.cff) with the dataset revision.
