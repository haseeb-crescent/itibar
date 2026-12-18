# itibar

**How every hadith reached the books, chain by chain.**

[Site](https://haseeb-crescent.github.io/itibar/) · [Method](https://haseeb-crescent.github.io/itibar/method/) ·
[Findings](https://haseeb-crescent.github.io/itibar/findings/) · [Dataset](https://huggingface.co/datasets/HacCH/itibar) ·
[Full definitions](docs/METHODS.md)

A hadith is a report of something the Prophet Muhammad said or did. Each one comes with its *isnad*: the chain of
people who passed it on, from the Prophet's companions to the scholars who wrote it into the hadith collections. The
classical critics judged a report partly by gathering all of its chains side by side, a step they called *iʿtibār*,
to see whether it reached the books through many independent lines or hung on a single person. They did this by
hand, one report at a time.

itibar does it for the whole corpus: 715,790 narrations with 577,024 recorded chains through 49,844 narrators,
grouped into 43,243 sayings within 20,745 themes. For each saying it merges the chains into one tree and measures:

- **Independent lines:** how many lines of transmission share no narrator at all, counted exactly, then counted again
  keeping only the narrators the critics rated more highly.
- **Bottlenecks:** the narrators that every line passes through.
- **Where it spreads:** the narrators at which a saying first fans out to many students.
- **A grade with its working:** what the classical rules give from the narrators' ratings, with every step written out.

itibar gives no verdict of its own on whether a hadith is authentic. The [method page](docs/method.md)
explains how it works, how it was tested and what it cannot show.

## What it found

- **Most sayings hang on one person.** 28,456 of the 43,066 sayings with chains (66.1%) pass through a single
  narrator. 214 have ten or more independent lines, and 10 of them still have ten with trustworthy narrators only. Counted
  by theme, the figures are 11,224 of 20,282 (55.3%), 511 and 49.
- **It matches the classical accounts it was checked against.** Ibn Ḥajar records that "Actions are only by
  intentions" passed through one person in each of four generations, from ʿUmar to Yaḥyā b. Saʿīd al-Anṣārī. On its
  chains through ʿUmar, itibar finds the same four narrators on every line; the 6 chains that break the pattern are
  each listed with the reason. A [set of such cases](reports/gold.md) is checked on every build.
- **The words often follow the chains.** Where chains branch at a companion, the wordings down each branch share
  differences of their own at 51.4% of the branch points that could be tested, against the 5% that unrelated wording
  and chains would give. This was measured on half the data, held back until the method was fixed.
- **The early books already hold most lines.** By 261 AH, when the compiler of Ṣaḥīḥ Muslim died, the books hold 98%
  of the trustworthy independent lines expected if each chain were equally likely to be recorded in any of a
  saying's books.
- **The critics usually preferred the companion's version.** Choosing between a form of a hadith that ends at the
  Prophet and one that stops at a companion, they chose the one that stops 87% of the time. This was found after the
  scored run.
- **Some chains gained the Prophet's name late, but the sayings did not.** In 146 held-back cases where a saying was
  found both as the Prophet's and as a companion's, the chain naming the Prophet appeared later 11.5 percentage points
  more often than chance would give. Counting every chain of the same saying, the gap was −0.5 points: the saying was
  already told as the Prophet's elsewhere. This reading was written after the results were known.
- **The grades differ from the source's in 28.5% of themes** (5,774 of 20,282), and
  [each difference is traced to its cause](reports/residue.md).
- **Some tests failed, and the reports say so.** The simulated histories meant to measure how far the record falls
  short of honest transmission did not reproduce the real texts, so no rate is claimed. No single account of how the
  chains arose fits every test.

The [Findings page](https://haseeb-crescent.github.io/itibar/findings/) links each figure to its report.

## The site

| A saying at a glance | The tree, trustworthy narrators only | The method page |
|---|---|---|
| ![A saying page](docs/site/saying-glance.png) | ![Its tree of narrators](docs/site/saying-tree.png) | ![The method page](docs/site/method.png) |

The [site](https://haseeb-crescent.github.io/itibar/) is written for readers who have never studied hadith. Search in
English or Arabic by a few words, a narrator, a book or a reference such as "Bukhari 3138". Each saying page shows the
Arabic with an English translation, the tree of narrators, the independent lines, the grade the classical rules give
with every step, and what the classical scholars said. Narrator pages give each person's rating and place in
transmission.

The English is a reading aid beside the Arabic, and no count or grade uses it. See
[how AI was used](docs/METHODS.md#how-ai-was-used).

## The data

The [dataset on Hugging Face](https://huggingface.co/datasets/HacCH/itibar) holds every output, from the chains and
merged trees to the studies' tables, each with its row count and checksum. Start with `sayings/index.parquet`.
[docs/METHODS.md](docs/METHODS.md) defines every measure and lists every output.

The source is the [Hadith Knowledge Graph](https://huggingface.co/datasets/emadjumaah/hadith-kg) by emadjumaah
(CC BY 4.0), built from a 2017 copy of an Arabic hadith project that it does not name. That project is most likely
Jawāmiʿ al-Kalim, the hadith database Islamweb publishes for Qatar's Ministry of Endowments: Mairaj Syed's
[Hadith Network Project](https://mairajsyed.faculty.ucdavis.edu/?p=130) works from it, and its count of 49,845
transmitters matches the corpus's 49,844 to one. Neither side has confirmed this yet. Who each name refers to, the
grouping by meaning, the narrators' ratings and the recorded grades come from that project.
Standard references come from
[fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api) (Unlicense).

## Reproduce it

You need [uv](https://docs.astral.sh/uv/) and Graphviz.

```bash
make all    # download the pinned source database (checksum-verified) and build the outputs, reports and figures
make test   # unit tests, the gold set and the corpus checks
make ci     # the whole pipeline and every test on a small committed sample, with no download
```

A rerun gives the same numbers, except where
[sayings group differently](docs/METHODS.md#rebuilding-the-saying-layer). The studies have their own targets, and
[docs/METHODS.md](docs/METHODS.md#reproduce-from-scratch) lists each step.
[DECISIONS.md](DECISIONS.md) records every choice, with its date and reason.

## Cite it

> Chaudhry, Haseeb (2026). *Itibar, Hadith Transmission* (version `itibar-sayings-v1`, built from commit
> [`9fc80fd`](https://github.com/haseeb-crescent/itibar/tree/9fc80fd2a1f2dd2d5858c24aab5685c58d5e4968)) [Dataset].
> Hugging Face. <https://doi.org/10.57967/hf/12565>

Add the file or report used; see [CITATION.cff](CITATION.cff).

## Licence

The code is under the [MIT licence](LICENSE). The data are under [CC BY 4.0](DATA_LICENSE.md), crediting the Hadith
Knowledge Graph. Human translations from HadeethEnc.com keep their own attribution and terms.
