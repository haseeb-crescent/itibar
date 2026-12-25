# The answer key: later chains checked against surviving books

## In plain words

A hadith is a report about the Prophet, or about someone close to him. It comes with a **chain**: "So-and-so told me,
from So-and-so, from Mālik, from Nāfiʿ, from Ibn ʿUmar". Most of the men in these chains left no book. So when a scholar
says that a chain is sound, or that it was made up, there is usually nothing to check him against.

But a few early men did leave books that we still have. Mālik died in 179 AH, and his *Muwaṭṭaʾ* survives. Books written
centuries later still say "from Mālik, from Nāfiʿ". So we can open Mālik's book and look. If the saying is there, from
the same teacher, the later chain **checks out**. This report does that for eight such authors and
{both:citations>pooled>n|n} later chains. Then it uses the marks to ask how often each rule that scholars use is right.

**What we found.**

- **Most later chains check out: {both:citations>pooled>rate|pct}.** Some of them come through men who handed down the
  author's book, so they may only be copies. Without those men it is {both:citations>without_transmitters>rate|pct}. As a
  comparison, take chains from other pupils of the same teachers and test them against the same books. They match
  {both:citations>fellow_pupils>matched_without_transmitters>pooled|pct} of the time.
- **A report is safer when several students tell it.** This matters more than anything else we measured. With everything
  else held equal, a saying told by one student checks out {both:citations>held_fixed>all>one_student>value|abs} points less
  often than one told by three or more.
- **The critics' ratings matter too, mostly at the bottom.** Chains with a man the critics abandoned or called a liar check
  out {both:citations>by>band>abandoned>rate|pct} of the time, against {both:citations>by>band>trusted>rate|pct} for chains
  of trusted men.
- **Later books are no worse.** Books written after 360 AH do as well as those written before 261.
- **Silence proves little.** Juynboll's rule dates a saying by the man where its chains spread out, the "common
  link". Where the rule names nobody, he took the saying to be late. We hid the early books and tried it. It
  named nobody for {both:dating>180>juynboll_sources/juynboll/in_six>silent>rate|pct} of the sayings that *are* in a book of
  180 AH. With few chains the rule is always silent, for old sayings and for the rest alike. When it does name a man, he
  is almost always early enough: {both:dating>180>juynboll_sources/juynboll/in_six>right_where_named>rate|pct}.
- **Different wording proves little.** Some scholars argue that if two men's wordings differ, each must have heard the
  saying for himself. But two later versions of the *same book* often differ too. In half of the pairs at least
  {both:words>distance>same_book>q50|pct} of the words differ, and in a quarter at least
  {both:words>distance>same_book>q75|pct}.
- **An author's words can largely be recovered.** Hide his book and rebuild a saying from later versions of three or more
  students, and about {both:words>rebuilt>all>by_students>3+>median|pct} of the words match when the book is opened again.
- **Our test for borrowing rarely accuses the innocent, and misses most of the guilty.** It flags
  {both:borrowing>flagged>fellow_pupils>rate|pct1} of versions in the books of men who did not need each other, and
  {both:borrowing>flagged>real_borrowings>rate|pct} of versions that we know came through another man.

**What this cannot tell you.**

- *Not in the book* does not mean *false*. Mālik taught things he never put in the *Muwaṭṭaʾ*, and some versions of it are
  lost.
- The books run from about 135 to 241 AH. They say nothing directly about the years between the Prophet and the first books.
- The critics rated a man partly by comparing his reports with those of other students. We do something close to that. So
  when their ratings agree with our marks, it shows that their method worked on this material. It is not a second,
  independent witness.
- Nothing here says whether any hadith is authentic.

## Contents

1. [How it was done](#1-how-it-was-done)
2. [The odds, rule by rule](#2-the-odds-rule-by-rule)
3. [Do the citations check out?](#3-do-the-citations-check-out)
4. [Are the words right?](#4-are-the-words-right)
5. [How good is the dating?](#5-how-good-is-the-dating)
6. [Can we see borrowing?](#6-can-we-see-borrowing)
7. [The oldest booklet](#7-the-oldest-booklet)
8. [The predictions, scored](#8-the-predictions-scored)
9. [What others have done](#9-what-others-have-done)
10. [Limits](#10-limits)

## 1. How it was done

- **A saying** is a group of versions that share their wording. A **theme** gathers sayings that share a meaning.
- **A citation** is a chain in a later book, by another compiler, that passes through the author. It is *direct* when no
  other compiler stands between the two. Unless a table says otherwise, only direct citations are counted.
- **Checks out**: the author's surviving books have the same saying from the same teacher.
- **His transmitters** are the men known to have handed down his book, such as the twelve whose versions of the
  *Muwaṭṭaʾ* al-Jawharī used. They are listed in [the settings](../config/answer_key.yaml).
- **Two halves.** The sayings were split in two by a fixed rule. Every definition was settled on half A. Then half B was
  run once. The [predictions](answer_key_predictions.md) are scored on half B only. Other tables use both halves,
  and [the data](answer_key/odds.csv) gives each half beside them. The two halves agree closely throughout.
- **What was seen first.** A pilot had looked at all the data, and its figures were known: the rates by author, by rating
  and by number of students, how much Juynboll's rule is silent, and that later wordings are nearer the author's book than
  a fellow pupil's are. The predictions file lists them. None of them is reported as a prediction that came true.
- **Ranges** in brackets are 95% intervals. They are found by drawing the sayings again at random many times.

## 2. The odds, rule by rule

How often each rule is right, and when. The last column is the one to use on a single case. It says how many times likelier
the sign is where the claim is true than where it is not. A sign with 1.0 there tells you nothing, above 1 it speaks for
the claim, and below 1 against it.

For a citation, "true" means that it checks out. So 0.3 beside "abandoned or accused" means that such a man is about a third as
common in chains that check out as in chains that do not.

[[odds]]

The whole table, with every condition, both halves and the ranges, is [odds.csv](answer_key/odds.csv).

Three warnings go with it:

- The signs overlap. A lone report often has a weak man in it too. Do not multiply their numbers together. Section 3 gives
  each one with the others held fixed.
- "Right" for a date only means "not too late". A rule that always named the Prophet's companion would never be wrong.
- The rates are floors. When the grouping splits one saying in two, a true match counts as a failure.

## 3. Do the citations check out?

[[authors]]

The last three columns count sayings, not chains: of the sayings that this many students tell from him, the share that
his book has. *Fellow pupils* gives each teacher the weight he has among the author's own citations. Without that weighting
the figure for all eight is {both:citations>fellow_pupils>pooled>rate|pct}.

**Look at al-Ḥumaydī.** Fellow pupils match his book nearly as often as his own citations do. About four in
five of them are from one teacher, Sufyān b. ʿUyayna, whose sayings were widely known. For him the check says little. For Mālik, Ismāʿīl b.
Jaʿfar, al-Shāfiʿī and Ibn Abī Shayba it says a lot.

**Books that survive only in part** are kept apart. Their low rates measure the missing pages:

[[partial]]

### A check from outside

Üzeyir Durmuş counted by hand how many of the reports al-Bukhārī and Muslim tell from Mālik are missing from every printed
*Muwaṭṭaʾ*. His count shows how far our rates fall short:

[[hand_count]]

He used more versions of the *Muwaṭṭaʾ* than the three we hold, and he could match by eye what our grouping splits. So the
true rate for Mālik in these two books is some 4 to 8 points higher than ours.

### What predicts it

[[predictors]]

The last column compares citations that are alike in everything else in the table, and in the author. Of what these
predictors explain together, the number of students accounts for {both:citations>held_fixed>all>shares>students|pct} on its
own, the author {both:citations>held_fixed>all>shares>author|pct}, the common link
{both:citations>held_fixed>all>shares>place|pct}, the ratings {both:citations>held_fixed>all>shares>band|pct}, and the age
of the book under 1%. Together they explain only {both:citations>held_fixed>all>shares>explained_of_all|pct} of
the differences between citations. Most of what makes one fail is not in this table.

- **Students make up for a weak chain.** With an abandoned man in it, a chain checks out
  {both:citations>by_students_and_band>1|abandoned>rate|pct} of the time when no other student of the author has the saying, and
  {both:citations>by_students_and_band>3+|abandoned>rate|pct} when three or more students tell the saying. This is the
  critics' own rule of support, and here it holds.
- **Is it only that famous books have many students?** No. Counting only students who did not hand down the book, the
  gap is {both:citations>held_fixed>without_transmitters>one_student_among_the_rest>value|abs} points.
- **Chains around the common link** do worse, as Juynboll expected, by
  {both:citations>held_fixed>all>around>value|abs} points. But {both:citations>by>place>around>rate|pct} of them check
  out. They are not, as a class, inventions.

### Why citations fail

[[reasons]]

Most failures have no explanation we can see. Some must be sayings that the author taught and did not write down. Muslim
heard Ibn Abī Shayba himself, and still only {both:per_book>ibn_abi_shayba>2>checks>rate|pct} of the sayings he tells from
him check out against the books we have. For {both:per_book>ibn_abi_shayba>2>theme_held>rate|pct} the books at least have the
theme.

Chains that a critic rejected check out as often as the rest ({both:citations>failures>checks_if_rejected>rate|pct}
against {both:citations>failures>checks_if_not>rate|pct}). This is a weak test. The critic
was choosing between two versions of a chain, and the fault he found need not lie between the author and the later book.

### Mālik, and the well-worn chain

Sayings that only one student tells from Mālik are in his book {both:citations>lone_sayings>malik>all>rate|pct} of the
time. For the other seven authors it is {both:citations>lone_sayings>the_other_seven>all>rate|pct}. Why so few?

The critics had an idea. When a man's memory slips, he falls back on the famous chain: *sulūk al-jādda*, "taking the
well-worn road". For Mālik that would be Nāfiʿ from Ibn ʿUmar, Abū l-Zinād from al-Aʿraj from Abū Hurayra, and ʿAbd
Allāh b. Dīnār from Ibn ʿUmar. If so, the failures of weak men should pile up on those three routes:

[[well_worn]]

*The share of these sayings that sit on Mālik's three best-known routes.*

They do. Weak and abandoned men's failures sit there
{both:citations>well_worn>all>poor_against_trusted_fail|times} times as often as trusted men's. Where the saying is in the
book, the same comparison gives {both:citations>well_worn>poor_against_trusted_where_it_checks_out>value|num}: no
difference. Each half shows it by itself ({A:citations>well_worn>all>poor_against_trusted_fail>value|x} and
{B:citations>well_worn>all>poor_against_trusted_fail>value|x} times).

This comparison was added after half A had been seen, so it is **exploratory**. The version we had predicted could not be
scored: too few lone sayings check out to compare with.

It does not explain the whole gap. Even among weak men, about two failures in three sit on other routes. Taking out the
books that collect odd reports changes little ({both:citations>lone_sayings>malik>without_oddity_books>rate|pct}), and
trusted men's lone reports from Mālik mostly fail too ({both:citations>lone_sayings>malik>trusted_only>rate|pct} are in the
book). The likeliest rest of the answer is plain: his book was the best known of all, so anything in it was told by many.
What only one man tells is mostly something else.

## 4. Are the words right?

**Rebuilding the book.** Hide the author's book. Take the later versions of a saying told from him, give each student one
vote, and build one text. Then open the book. *Likeness* is the share of words the two texts have in common.

[[rebuilt]]

One version from one student is already close. That is partly because these are all sayings that check out. The gain from
more students shows better in another way. Where three or more tell a saying, a single version has a likeness of
{both:words>rebuilt>all>single_by_students>3+>median|num}, and the text rebuilt from all of them
{both:words>rebuilt>all>by_students>3+>median|num}.

**The reverse question.** Harald Motzki argued from differences in wording: if two versions differ enough, the two men did
not copy each other, so each heard the saying from their common source. How much is enough? Take pairs of later versions
that both came down through men who handed down one book. Whatever separates them, it is not separate hearing. Set them beside
the surviving books of two fellow pupils who both had the saying from one teacher.

[[curve]]

There is no such amount. However large the difference, it is never even twice as likely between two pupils' books as
between two versions of one book. Take one pair of each kind: the pupils' pair differs more
{both:words>told_apart>pooled>value|pct} of the time, where a coin would give 50%. Forgiving shortened texts raises this
only to {both:words>told_apart>shortening_forgiven>value|pct}. In texts of 15 words or fewer the two can hardly be told apart
({both:words>told_apart>by_length>up to 15 words>value|pct}).

So "their wordings differ" is weak evidence that two men heard a saying separately. It does not follow that they *copied*
each other, and it says nothing against arguments that rest on *which* words differ.

Even Mālik's own book differs from version to version. Between two of the surviving forms, half of the sayings differ in at
least {both:words>distance>recensions>q50|pct} of their words.

## 5. How good is the dating?

Hide every book up to 180 AH. Date each saying from the later books alone. Then open the early books. A rule is **right**
when the man it names died no later than the author of an early book that already has the saying. It is **too late** when
he died after it. This is done for {both:dating>180>juynboll_sources/juynboll/in_six>reports|n} sayings that also reached
the Six Books.

[[dating]]

- **Juynboll's rule is silent, not wrong.** On the books he used, it names nobody for
  {both:dating>180>juynboll_sources/juynboll/in_six>silent>rate|pct} of sayings that were in writing by 180. Someone who dated
  those sayings by their first appearance in his later books would be a median of
  {both:dating>180>silence_read_as_late>years_too_late_median|int} years too late.
- **The earlier link speaks more often.** Motzki lets single strands count. On the same books that names a man for
  {both:dating>180>juynboll_sources/strands/in_six>finds>rate|pct} of the sayings, and he is early enough
  {both:dating>180>juynboll_sources/strands/in_six>right_where_named>rate|pct} of the time. But about half of these men are
  companions, who cannot be too late. Below the companions it is
  {both:dating>180>juynboll_sources/strands/in_six>right_where_below_companion>rate|pct}.
- **More books help too.** With every later book instead of only his, his own rule names someone for
  {both:dating>180>all/juynboll/in_six>finds>rate|pct}.
- **Did the man he names make the saying up?** If so, no early book should have it without him. In
  {both:dating>180>juynboll_sources/juynboll/in_six>around_where_named|ci} of the cases where his rule names a man, the
  hidden book does reach the companion without him. That is a small share, and it fits his view better than the other account expected.

**What silence is worth.** We compared sayings that stand in a book of 180 AH with sayings of the Six Books that no book so
early has, at the same number of chains.

[[silence]]

Silence follows the number of chains, not the age of the saying. Below five chains his rule never speaks, whether the saying
is known to be early or not. (Being absent from the early books does not make a saying late. So this shows only that silence cannot
tell the two groups apart.) This comparison was also added on half A.

Hiding more books gives the same picture. With everything up to 241 AH hidden, his rule is silent for
{both:dating>241>juynboll_sources/juynboll/in_six>silent>rate|pct} of
{both:dating>241>juynboll_sources/juynboll/in_six>reports|n} sayings.

## 6. Can we see borrowing?

Our [case studies](cases/borrowing.md) ask whether a man took a saying from someone and hid it behind another chain. The measure
looks for telling words that he shares with that man's other students and not with anyone else. Until now it had only been
tried on forgeries we planted ourselves. Here there are real cases:

- **The innocent.** Two pupils of one teacher whose own books both survive, like Mālik and Ismāʿīl b. Jaʿfar, who both
  studied under ʿAbd Allāh b. Dīnār. Neither needed the other's book.
- **The guilty.** Later versions that came through the author. We cut him out of the chain, as a borrower would, and
  ask whether the measure notices.

[[borrowing]]

A flag is strong evidence: it is {both:borrowing>ratio>all|times} times as common among real borrowings. On the same
sayings, which is a fairer comparison, it is {both:borrowing>ratio>same_sayings|times} times. No flag means almost nothing.
Where fewer than ten other versions exist, the measure misses more than nine in ten.

On the planted forgeries a flag was only about twice as likely where there was borrowing. The innocent here are simpler
cases, two compilers one step from their teacher, so the new figure should not simply replace the old one for routes that
part higher up.

## 7. The oldest booklet

Hammām b. Munabbih's booklet is the oldest book we have here: {both:booklet>sayings|n} sayings, all from the companion Abū
Hurayra. It cannot carry much.

- **Almost everything comes through one man.** {both:booklet>share_through_transmitter>rate|pct1} of later citations of
  Hammām from Abū Hurayra go through his student Maʿmar. The booklet itself reached us through Maʿmar's student ʿAbd
  al-Razzāq. So when {both:booklet>checks>rate|pct} of the citations check out, and the wording has a likeness of
  {both:booklet>words>all>median|num}, that shows the booklet was copied faithfully from Maʿmar onward. It is no second
  witness to Hammām.
- **Outside that line there are {both:booklet>through_others>n|n} citations.** {both:booklet>through_others|ci} check out.
  That is too few to say anything.
- **It does show how much Abū Hurayra's pupils share.** For {both:booklet>other_pupils_of_abu_hurayra>3+|n} of the
  {both:booklet>sayings|n} sayings, later books name three or more other pupils of his. We cannot check those lines, since
  we hold no book by any of these men.
- **Some "Hammāms" are another man.** {both:booklet>impossible|n} chains could not have happened: the student was born too
  late. Nearly all of them have Qatāda as his teacher, and mean Hammām b. Yaḥyā, who lived later. They
  are left out.

## 8. The predictions, scored

Three accounts were written down before anything past the pilot was computed.

- **S**, the skeptical account (Joseph Schacht, Juynboll): chains grew backwards, and matches come from copying.
- **R**, real transmission: students passed on what they were taught, and failures are lost pages and slips.
- **C**, the critics' account: transmission was real and so were error and invention, and the critics' tools tell them apart.

[[scores]]

*Differences are in shares, so −0.22 is 22 points. A prediction is unclear when its line falls inside the range.*

- **S** was right that lone reports are weaker (1b) and that few pupils are flagged (4a). It was wrong about late books
  (1d), about the fellow pupils (1a), about the ratings (1c) and about rebuilt wording (2a).
- **R** was right that citations stand well above fellow pupils (1a), that late books are no worse (1d), that wording
  survives, even through one student (2a, 2b), and that the earlier link usually finds a man (3c). It was wrong that lone and
  weak reports would hold up almost as well (1b, 1c), that chains around the common link would do as well as the rest (1e),
  that different wording marks separate hearing (2c), and that hidden books would often go around Juynboll's man (3b). Its
  guess for flagged fellow pupils was too high (4a).
- **C** did best on what predicts failure: lone reports and discredited men (1b, 1c). It was wrong that a critic's rejection of
  a chain would show in the marks (1g), and that one student's wording would be worse (2b).

This is not a ranking. The accounts were our summaries, and they made different numbers of predictions. On 1a, had we set the
citations against fellow pupils of the same teachers in the same proportions, the gap would be about 30 points and
not {B:citations>above_fellow_pupils>value|abs}. That is right on the line which R and C had to pass.

## 9. What others have done

We searched before calling anything new, and read some of these only through summaries.

- **Testing the common link.** Michael Cook ("Eschatology and the Dating of Traditions", 1992) took sayings about the end of
  time that can be dated by what they predict, and found that the common link often gave another date. Andreas Görke (2003)
  answered that the man *before* the common link fits better, and that the method needs many versions. Our section 5 asks
  their question with a different key, dated books, and for many more sayings.
- **Different wording as a sign of separate hearing.** Motzki built his method on it. Ayşe Mutlu Özgür (2026) applies the
  method to single strands. We know that article only from its abstract.
- **Silence.** Motzki argued against dating by silence at length. The figures here give his argument a size.
- **Written sources.** Fuat Sezgin (1956) argued that al-Bukhārī worked from written books which his chains name.
  [Üzeyir Durmuş](https://doi.org/10.30627/cuilah.470547) (2018) checked al-Bukhārī's and Muslim's reports from Mālik
  against the printed *Muwaṭṭaʾ*s by hand. That is this report's question for one author and two books.
- **Rebuilding lost books.** Ella Landau-Tasseron ("On the Reconstruction of Lost Sources", 2004) warned that later
  quotations may be second or third hand while they look direct, and may be much altered.
- **Naming an author and using his text.** The [KITAB project](https://kitab-project.org/ibnasakir/Post-5-Ibn-'Asakir's-Citation-of-Author/)
  (2023) compared the authors named in Ibn ʿAsākir's chains with the texts he reuses, and found that the one is a poor
  guide to the other.
- **Counting variants.** [Hiroyuki Yanagihashi](https://islamiclaw.blog/2021/01/11/a-note-on-the-quantitative-analysis-of-hadith/)
  counts how the variants of legal sayings grow over time, and models how chains branch.
- **The versions of the *Muwaṭṭaʾ*.** Ahmed El Shamsy ("The Ur-*Muwaṭṭaʾ* and Its Recensions", 2021) compares the complete ones
  and finds that they agree closely word for word.

We found no earlier study that marks later chains against several surviving books at this scale, or that uses such marks to
measure how often the scholars' rules are right. A search can miss things, so take this as "we found none", not "there is none".

## 10. Limits

- **The rates are floors.** Grouping by wording misses about one true match in seven, and we do not hold every version of
  each book. The hand count above shows how much this can matter.
- **Likeness is flattered.** Versions are in one saying *because* their words are alike. A version that wandered too far is in
  another saying, and is missing from section 4. This affects both kinds of pair there.
- **The number of students is not only a sign of truth.** A saying in a famous book gets more students because the book is
  famous.
- **Fellow pupils are not strangers.** They share a teacher, and sometimes his notes. That makes them a hard comparison
  for section 3, and one reason why wording cannot separate them in section 4.
- **The eight authors are not typical.** They are the men whose books were worth keeping. What holds for students of Mālik
  need not hold for students of a man nobody copied.
- **The key takes the books at their word.** It accepts that the *Muwaṭṭaʾ* is Mālik's. Norman Calder dated it later, and
  Motzki, Yasin Dutton and others answered him. If a book was still growing after its author died, later chains could match
  it for that reason.
- **The names in the chains are the source's.** Where it confuses two men, as with the two Hammāms, so do we. For the
  eight authors, 160 chains name a student who by his dates cannot have met the author. They are counted. Without them the
  main rate is {both:citations>possible_links_only>rate|pct1} instead of {both:citations>pooled>rate|pct1}.
- **After the pilot.** Four things were added on half A, before half B was run, and are exploratory: the well-worn chain by
  rating, silence by number of chains, students counted without the transmitters, and keeping copies of the author's book in
  the borrowing test. The hand count was found after half B. [DECISIONS.md](../DECISIONS.md) D273 to D275 has the details.

## Files

- The settings: [answer_key.yaml](../config/answer_key.yaml). The predictions:
  [answer_key_predictions.md](answer_key_predictions.md).
- The data: [odds.csv](answer_key/odds.csv), one row per rule and condition, and [results.json](answer_key/results.json), every
  figure for each half and for both.
- The code: [itibar.answer_key](../src/itibar/answer_key). This page is written by its `report.py` from `page.md` and the
  stored results.
- To run it again: `make answer-key`. It needs the network one saying at a time and the text layer.
