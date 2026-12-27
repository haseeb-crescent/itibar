# Predictions: two traces a forger could not see

Written on 26 December 2026. Not edited afterwards. A change made later is added as a labelled variant, and
[DECISIONS.md](../DECISIONS.md) says why. The report is [invisible_traces.md](invisible_traces.md).

**The idea.** A forger can only fake what he can see. Two things could not be seen in the 2nd or 3rd century: how common each
name had been in the time he was writing about, and how fast "new" sayings ought to run out.

## 1. The halves

- **Names.** Every narrator goes to the seen or the untouched half by the parity of a hash of his number
  (blake2b of `names:{id}`, 8 bytes; even is seen). Definitions are settled on the seen half. How common each name was is also
  learned there, from known men only. The untouched half is run once: its unknown men are the test and its known men the check.
- **Sayings.** The two halves of the answer key (seed 20261224). Definitions are settled on half A. Half B is run once.

## 2. What had already been seen

Only on the seen halves.

**From the pilot**, as the brief for this work gives it. Names date known men to within about a generation. 5% of known men of
generations 2 to 7 are called Muḥammad or Aḥmad, 7% of unknown men and 26% of known men of generations 9 to 11. For sayings:
the forecast and the count for three kinds of chain at six dates, set against 150 shuffles.

**Today, before this page was written:**

- Where the source's generation comes from. It follows from a man's place in the chain, and the name adds almost nothing.
- How well names tell two generations apart, one man at a time, with the father's and grandfather's names added.
- The share of unknown men whose names fit a later time better, beside known men of the same time and place. It was higher for
  unknown men by 7 to 15 points in every period, for an inventor's pool of men who died about 150, 165, 200 or 240. It was
  about the same whether the student was trusted, weak or rejected. So **N2 and N4 below are not blind guesses.** They are
  written from what the seen half showed, and the untouched half can still contradict them.
- Some of the power figures: with 455 men placed in generation 3, a fifth of them invented by men who died about 165 would be
  noticed about 19 times in 20.
- The forecast and the count again. The pilot's figures were found, and with them a fault: the source gives chains with a
  missing or unnamed man the level of a liar, so 21,605 of the 49,602 chains in the pilot's "abandoned or accused" group
  only have a gap. They are a group of their own here.
- For sayings that one compiler alone had by a given year: how often a later book has them by another road. For
  the years 211 to 360 it was about the same for trusted, weak and rejected chains. **L1 is written knowing this.**

**Not seen:** either untouched half; anything on men the critics called invented; any planted invention among the sayings;
ratings by early critics only; any split by subject, by book or by compiler; the men behind the late lean; al-Bayhaqī's claim;
whether the two tests flag the same men; any of the further traces.

## 3. The three accounts

- **S, the skeptic.** Most chains were lengthened or made up between about 120 and 200 AH, and unknown men filled the gaps
  (Joseph Schacht; G.H.A. Juynboll, who took odd clusters of names in the dictionaries as a sign of invented men). At its
  strongest: the inventor works about 120 to 150, close to the men he writes about, and has a good ear for old names. He
  works steadily, so that the early books already hold his work.
- **R, real transmission.** Unknown men are real men who left little trace. Sayings were many but not endless, and later books
  mostly find what earlier ones had.
- **C, the critics' own account.** Invention happened, and mostly in chains that they marked. Those chains should show it and
  the trusted ones should not.

## 4. Scoring

A prediction is *met* when the figure passes its line and its 95% interval does not cross it, *not met* when both are on the
other side, and *unclear* otherwise. "Points" are percentage points. Where a line compares with shuffles, dates were dealt out
again among compilers of similar size.

## 5. Test 1: the names

A man's *place* is the year his place in one chain calls for, worked out from the dates of his teacher and his student there.
Known men are treated in just the same way, as if that one chain were all we knew. They are weighted to the same regions and
years as the unknown men.

**The check that comes first.** N0. Groups of known men in the untouched half, by place (60–90, 90–115, 115–140, 140–165, 165–190,
190–220), are dated by names alone to within 20 years, in at least five groups of six. If not, the test is void and the
report says so first.

| | S | R | C |
|---|---|---|---|
| N1. Placed 60 to 115: share whose names come from men who died about 150, above known men | at least 30 points | at most 15 | at most 15 |
| N2. Placed 90 to 165: share whose names come from men who died about 200, above known men | at least 30 points | at most 15 | at most 15 |
| N3. The same as N2, by the father's name alone | at least 30 points | at most 15 | at most 15 |
| N4. N2 for men whose student is rejected, less those whose student is trusted | within 10 points | within 10 points | at least 10 points |
| N5. Of the exceptions (unknown early men with late names), the share that hang on the ten busiest later narrators | at least a third | below a fifth | at least a third |

**What decides it.** N1 for the inventor of 150 and N2 for the inventor of 200. The report must also say what share of invented
men each could have caught, from real later men planted among the known ones.

**Men called invented.** N6 is not split into halves, because there are too few. Dictionaries name men who "never existed", and
forgers who made up their teachers. If names give inventions away, these men's names fit the inventor's time better than the
time claimed for them: S and C expect more than half of them to, beyond what known men show. If they do not, a match between
names and time is no evidence against invention, and the report says so beside every result of this test. The companions that
al-ʿAskarī says Sayf b. ʿUmar invented are read separately, as a claim to be tested.

## 6. Test 2: the new sayings

| | S | R | C |
|---|---|---|---|
| G1. Trusted chains, books after 211, 241, 261 and 303: the count falls below 97.5% of shuffles | at two dates or more | at none | at none |
| G2. Chains with a weak or unknown man, after 241, 261, 303, 360 and 405: below 95% of shuffles | at three dates or more | at one or none | at three dates or more |
| G3. Men rated only by critics who had died before the window, without remarks about unknown reports: already-known share on chains of praised men less that on chains with a faulted man, after 261 and 303 | within 5 points | within 5 points | at least 10 points |
| G4. Trusted chains, 60 years after 303: already known | below 75% | at least 85% | at least 85% |

**The steady printer.** For a saying that one compiler alone had by a given year, does a later book find it by a road that
shares nobody with the first, except the companion?

| | S | R | C |
|---|---|---|---|
| L1. Found again by another road, weak and rejected chains against trusted chains (a ratio, after 261) | at most 0.5 | at least 0.75 | at most 0.5 |
| L2. Single men whose lone sayings are found again far less often than those of men like them: share of lone sayings on such men above chance | at least 20% | below 10% | at least 20% |

**al-Bayhaqī.** B1. In books after 458, the share of themes already in an earlier book, on any chain. He is right if it is at
least 95%, and wrong if it is below 90%.

**The late lean.** B2. If the lean after 360 on trusted chains disappears when the three compilers who add the most are left out,
it is theirs and not general. No account is scored on it.

## 7. Together

| | S | R | C |
|---|---|---|---|
| T1. Unknown early men with late names, against other unknown early men: their sayings first appear in a book after 261, points more | at least 10 | within 5 | at least 10 |

## 8. What no result here can show

- That any one narrator existed, or that any hadith is authentic.
- That a report is true because its chain was not invented.
- Anything about an inventor who worked early, steadily and with a good ear for names, unless the planted inventions show that
  he would have been caught.
