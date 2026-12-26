# Predictions: the lost teachers

Written on 26 December 2026, before anything below that is not marked **seen** was computed. Not edited afterwards. A
change made later is added as a labelled variant, and [DECISIONS.md](../DECISIONS.md) says why.

**The idea.** Most early hadith teachers left no book. Their students passed on what they taught. Compare the students, and
most of the changes each one made cancel out. That gives a rebuilt text. It can be checked where a page or a booklet of the
teacher survives outside our data (an *answer sheet*). And the same can be tried one step higher: if a teacher's two students
are each rebuilt from their own students, do the two agree more than two men who never shared that teacher?

## 1. What had already been seen

None of this can be a prediction that came true. All of it used half A of the sayings only, except the plain counts, which
are over the whole data.

- *Counts.* 1,335 teachers fit the rule (rated 4 or better, died 90 to 215 AH, generation 2 to 10, no book of their own in our
  data). 84 of them have at least 100 sayings told by three or more students. 1,686 cases have a teacher before al-Zuhrī
  with two students who have three or more students each: 1,211 for teachers after the companions, 475 for companions.
- *Rebuilding, with the answer key's vote.* One student hidden, the text rebuilt from the others. Median likeness to him: 0.83
  for authors whose books survive, 0.81 for teachers without a book who died 171 to 215, 0.70 for 131 to 170, 0.57 by 130,
  and 0.63 for al-Zuhrī. One other student: 0.75, 0.73, 0.62, 0.51, 0.56. The rebuilt text beat a single student in about
  79% of cases.
- *The climb.* Two students of one teacher, against two men who have the same saying from the same companion through
  different teachers: 0.59 against 0.50. Where one saying has both, the shared teacher's pair is nearer in 61% of 85 sayings,
  and in 67% of 231 when two students each are enough. For companions 55% of 40.
- *The Chicago al-Zuhrī papyrus* (OI 17627), from a summary of Akgün's article: the subjects of its reports, that the first
  agrees word for word with al-Bukhārī's version through Ibn Bukayr, and that he counts three of eleven broken chains as
  completed in later books. Also known in general terms: Abbott held that most of what is in her papyri has parallels in the
  later collections. No answer sheet has been opened.
- *From the answer key.* Al-Zuhrī's students Mālik, Maʿmar and Ibn Jurayj name the same source behind him 80% of the time. Two
  different reports from one companion do so 43% of the time.

Not seen: any other way of rebuilding; anything on half B; whether the students of any other teacher name the same source;
which students keep a text and which blur it; the climb by city, by theme, matched on length or with planted false links; and
every answer sheet.

## 2. The three accounts

- **S, the skeptical account** (Schacht, Juynboll), as its best defender would put it. A common link such as al-Zuhrī, or a man
  just after him, gave a report its shape, and what comes after him was copied fairly faithfully. So a good rebuilt text of a
  man who died in 160 is no surprise to S, and nothing in Part 1 counts against it unless marked. S makes its claims about two
  other things. Chains *grew*: a report that stopped at a later man was traced back to a companion, and then to the Prophet.
  And above the common link the names are supports added afterwards. A page from about 200 AH should therefore show many
  reports that later books do not know, or whose chains later books improved. And above al-Zuhrī, two "students" of one early
  teacher should be no nearer to each other than two men with other teachers, except where one took it from the other.
- **R, real transmission** (Motzki, Schoeler, Azami). The teacher taught it, each student wrote or remembered it for himself.
  Pages lost in time explain what is missing. Broken chains were left broken for the most part.
- **C, the critics' own account.** Transmission was real, and so were error and invention. Careful men keep a text and weak men
  blur it. Raising a chain was a known fault, and the critics recorded both forms.

## 3. Scoring

- Sayings are split in two as in the answer key (`config/answer_key.yaml`, seed 20261224). Definitions are settled on half A.
  **Half B is run once, and only half B is scored.** The rebuilt texts and the scoring code are committed before any answer
  sheet is opened, and the sheets are scored once, by that code. A slip in the reading of a sheet can be put right
  afterwards, and is then listed.
- A prediction is *met* when the figure passes its line and its 95% interval does not cross it, *not met* when both are on the
  other side, and *unclear* otherwise. Intervals resample sayings, or the reports of the sheets.
- A row about the sheets is scored only where that kind of sheet gives at least 20 reports. Below that the figure is printed
  and called too small. The three kinds (papyri, booklets, collections made by others) are never pooled.
- *Likeness* is twice the shared words over all the words of the two texts, repeats counted.
- Parts 1c, 2c and 2d test the method and belong to no account.

## 4. Predictions

### Part 1. The rebuilt text

| | S | R | C | the method |
|---|---|---|---|---|
| 1a. The new way of rebuilding against the answer key's vote: median gain in likeness to the hidden student | – | – | – | holds at 0.01 or more |
| 1b. For teachers who died by 130, the rebuilt text is nearer the hidden student than one other student is on average | – | – | – | holds in at least 70% of sayings |
| 1c. The 80% range printed beside each text covers the hidden student's version | – | – | – | holds between 75% and 85% |
| 1d. Two students of one teacher name the same source behind him: points above the chance given the companion | within 10 | at least 25 above | at least 25 above | – |
| 1e. Likeness to the text rebuilt from the others: students rated trusted (levels 1 to 3), less students rated weak (5 and below) | within 0.03 | within 0.05 | at least 0.05 | – |

### Part 2. The answer sheets

The road each sheet came by is hidden first: its transmitters after the teacher, and everyone in our books who draws on them.

| | S | R | C | the method |
|---|---|---|---|---|
| 2a. Reports of the sheet that later books have from that teacher by another road | below 50% | at least 70% | no prediction | – |
| 2b. Likeness to the sheet: the teacher rebuilt, less the same saying rebuilt from his fellow pupils | within 0.03 | at least 0.08 | at least 0.08 | – |
| 2c. The teacher rebuilt, less one student's version on average | – | – | – | holds at 0.03 or more |
| 2d. The sheet's version falls in the printed 80% range | – | – | – | holds in at least 65% |
| 2e. Where the sheet's chain is broken or stops at a companion or a later man: the later books have *only* a better chain | at least 50% | at most 25% | at most 25% | – |
| 2f. The sheet and the later students name the same source behind the teacher: points above the chance given the companion | within 15 | at least 30 above | at least 30 above | – |
| 2g. Papyri alone: a report is unknown to later books, or known only with a better chain | at least 50% | at most 30% | no prediction | – |

- *Better* means nearer to the Prophet or without the gap: the break filled, or a companion's or later man's words given as the
  Prophet's. Every case is shown.
- *Against S:* reports that stay broken in books written a century or two later, when it would have been easy to mend them.
- *Against R:* pages full of reports that nobody else has from that teacher, or of chains that only later became whole.

### Part 3. The climb

For teachers who died before 124. Each student is rebuilt from two or more students of his own. *Same* is two students of one
teacher. *Other* is two men with different teachers, who have the same saying from the same companion. One vote per saying.

| | S | R | C |
|---|---|---|---|
| 3a. After the companions: same nearer than other, share of sayings | at most 55% | at least 60% | at least 60% |
| 3b. The gap in likeness, same less other | at most 0.03 | at least 0.06 | at least 0.06 |
| 3c. As 3a, only students from different cities, where neither passes on reports from the other and the borrowing measure is silent | at most 55% | at least 60% | at least 60% |
| 3d. As 3b, matched on length, links down to the books, and number of students | at most 0.02 | at least 0.04 | at least 0.04 |
| 3e. As 3a, by theme and not by saying | at most 54% | at least 58% | at least 58% |
| 3f. The companions themselves: same companion nearer than different companions, share of sayings | at most 55% | at least 60% | at least 60% |

- *The test itself* fails if it still finds a gap after every shared teacher is swapped for a false one: more than 55% of
  sayings, or more than 0.02.
- S expects 3a and 3b to come from one student taking the report from another. So 3c decides between the two: if the gap goes
  when students who could have copied each other are left out, S is right about it.
- No account is scored on how many of the links are false. Looser retelling in the early years and false links both lower the
  gap, and this test cannot tell one from the other.
- 3a, 3b and 3f follow the pilot (**seen**), so a result there confirms it on new sayings and is no surprise. 3c, 3d and 3e are new.

## 5. What no result here can show

- That a teacher's report is true, or that any hadith is authentic.
- Where a teacher had it from, except where the climb reaches.
- His exact words, where his students heard him and wrote it their own way.
- Anything from one papyrus alone.
- That two students who agree did not both take it from a third man whom nobody names.
