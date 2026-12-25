# Predictions: what each account expects the answer key to show

Written on 24 December 2026, after the pilot was reproduced and before anything past it was computed. Not edited
afterwards. A change made later is added as a labelled variant, and [DECISIONS.md](../DECISIONS.md) says why. The
settings are in `config/answer_key.yaml`.

**The idea.** Some early authors are both a surviving book and a name in later chains. When a later book says "from
So-and-so, from Mālik, from Nāfiʿ", Mālik's book can be opened to see whether the saying is there from Nāfiʿ. If it is,
the citation *checks out*.

## 1. What had already been seen

The pilot read both halves of the data, so nothing in this list can be a prediction that came true. It is marked
**seen** below.

- Mālik: 11,511 direct citations, 80.1% check out; 40% to 87% by the weakest narrator between him and the later book;
  11%, 37% and 88% of sayings by one, two, and three or more students.
- The same tables for each of the eight authors, and pooled. Mālik's gap between one student and three is the widest.
- Fellow pupils of his teachers against his book: 13%.
- Later versions told from an author are nearer his book than a fellow pupil's in 68% to 86% of comparisons.
- Dating by Juynboll's rule from the Six Books, with the books up to 180 AH hidden: silent for about 87%, late for 3 to 5
  of about 1,535 reports. From **all** later books: silent for 412, early enough for 1,063, late for 64. This last line
  was seen while reproducing the pilot.

Not seen: any figure with other predictors held fixed; any figure without the men who handed down an author's book; any
split by common link or by age of the later book; why citations fail; any rebuilt wording; any pair of versions from one
book; the other dating rules; the borrowing measure on fellow pupils; Hammām's booklet.

## 2. The three accounts

- **S, the skeptical account** (Schacht, Juynboll). Chains grew backwards. Later men attached sayings to famous names,
  and what matches an old book was copied from it. The common link made the saying, and lines around him are later.
- **R, real transmission.** Students passed on what their teachers taught. Failures come from lost pages, other
  recensions and slips.
- **C, the critics' account.** Transmission was real and error and invention were real too. Ratings, support from other
  students and suspicion of lone reports tell them apart.

## 3. Scoring

- Sayings are split in two by a keyed hash of the id. Definitions are settled on half A. **Half B is run once, and only
  half B is scored.** Both halves are printed.
- A prediction is *met* when the half B figure passes the stated line and its 95% interval does not cross it, *not met*
  when the figure and its interval are on the other side, and *unclear* otherwise. Intervals resample sayings.
- "Held fixed" means a logistic model of whether a citation checks out, on: the author, the number of students, the
  weakest rating between author and book, the age of the later book, and through or around the common link. Differences are
  given in points, averaged over the citations.
- The eight authors are pooled. Partly surviving books are reported apart. Unless said otherwise, a citation is *direct*
  (it does not reach the author through another compiler's book).
- *Without the book's own transmitters* leaves out chains through the men known to have handed down that author's book.

## 4. Predictions

### Question 1. Do citations check out?

| | S | R | C |
|---|---|---|---|
| 1a. Without the book's own transmitters, against fellow pupils of the same teachers | within 15 points of them | at least 30 points above | at least 30 points above |
| 1b. One student against three or more, the rest held fixed | at least 15 points lower | less than 10 points lower | at least 15 points lower |
| 1c. Abandoned or accused against trusted, the rest held fixed | less than 5 points lower | less than 15 points lower | at least 15 points lower |
| 1d. Books after 360 AH against books up to 261, the rest held fixed | at least 15 points lower | less than 10 points lower | less than 10 points lower |
| 1e. Chains around Juynboll's common link against chains through him, the rest held fixed | at least 15 points lower | less than 5 points lower | no prediction |
| 1f. Slipping onto the well-worn chain: among Mālik's lone-student sayings, the share on his most-used routes, those that fail against those that check out | no difference | no difference | at least 1.25 times as high |
| 1g. A critic rejected the chain: citations that fail against those that check out | no difference | at least 1.25 times as often | at least twice as often |

What the pilot had shown bears on 1b and 1c before the rest is held fixed (**seen**). The rest is new.

- *Against S:* rates that stay high without the book's own transmitters, and in late books.
- *Against R:* lone or weak citations that fail far more often even with the rest held fixed.
- *Against C:* ratings that add nothing once the other predictors are held fixed; failures the critics never noticed.
- A gap in 1f could also come from books that collect oddities, such as Ibn al-Muẓaffar's *Gharāʾib Mālik*. So 1f is
  repeated without such books, and counts for C only if it holds there too.

### Question 2. Are the words right?

| | S | R | C |
|---|---|---|---|
| 2a. Wording rebuilt from three or more students, median likeness to the book | below 0.70 | at least 0.85 | at least 0.85 |
| 2b. The same from one student, where the saying checks out | no prediction | within 0.10 of 2a | at least 0.10 below 2a |
| 2c. Two versions from the same book against two books by fellow pupils of one teacher: how often the second pair differs more | below 65% | at least 75% | no prediction |

- *Against S:* a hidden book that later versions rebuild closely.
- *Against R, and against Motzki's rule:* two versions from one book that differ as much as two pupils' books do.

### Question 3. How good is the dating?

"Right" means only that the man named died no later than the author of a book that already has the saying.

| | S | R | C |
|---|---|---|---|
| 3a. Juynboll's rule on his books, silent | **seen** (about 87%) | **seen** | **seen** |
| 3b. Where his rule names a man, the hidden early book reaches the companion without him | at most 10% | at least 25% | no prediction |
| 3c. The earlier link, counting single strands, on the same books: finds a man | no prediction | in at least 70% | no prediction |
| 3d. The same: right where it finds one | no prediction | at least 95% | no prediction |

- *Against S:* silence for sayings that stand in a book of 180 AH, since he read silence as lateness (**seen**); early
  books that go around the man who should have made the saying.
- *Against R:* an earlier link that often names a man who died after the book.

### Question 4. Can we see borrowing?

Fellow pupils whose books both survive did not need each other. Later versions known to come from a book are real
borrowings, and can be given a false chain around the author to see whether the measure notices.

| | S | R | C |
|---|---|---|---|
| 4a. The measure flags a fellow pupil's book as borrowed | less than 5% | 5% to 15%, as for the corpus's independent lines (10.5%) | no prediction |
| 4b. It flags real borrowings with a false chain | no prediction | no prediction | no prediction |

*The measure itself fails* if it flags real borrowings less than twice as often as fellow pupils.

### Question 5. Hammām's booklet

No account is scored. The expectation is that it can carry little: 137 sayings, one companion, and almost every later
citation through one student, Maʿmar. The booklet itself reached us through Maʿmar's student ʿAbd al-Razzāq.

## 5. What no result here can show

- That a saying is false because the book lacks it. Mālik taught things he never put in the *Muwaṭṭaʾ*.
- Anything directly about the years before about 135 AH.
- That the critics' ratings were confirmed by an independent witness. They rated men partly by comparing their reports
  with those of other students, which is close to what is done here.
- Whether any hadith is authentic.
