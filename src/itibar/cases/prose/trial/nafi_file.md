# The Nāfiʿ file: did Mālik stand behind these traditions?

Encoding: `labels/ilal/replication/nafi.yaml`, `nafi_list.yaml` and `nafi_match.yaml`. What each side expects was committed first, in [nafi_file_expectations.md](nafi_file_expectations.md). Made by `python -m itibar.cases.nafi_file run`; the counts are in `data/nafi_file.json`, `data/nafi_entries.csv` and `data/nafi_pupils.csv`, and those of the wording check in `data/nafi_copies.json` and `data/nafi_likeness.csv`. DECISIONS D276 to D279 and D283.

## In plain words

Nāfiʿ was the freedman of Ibn ʿUmar, and many of the best-known hadiths run through him. Mālik b. Anas took them from him and put them in the *Muwaṭṭaʾ*. In 1993 G.H.A. Juynboll argued that they do not go back to Nāfiʿ at all. Mālik put them into circulation, he said, and the lines through Nāfiʿ's other pupils were made up later. He closed with a list of 51 traditions where he held this to be so.

Harald Motzki answered him on one of them, the alms at the end of Ramadan, and said that one case could not settle the rest. This report takes the whole list.

- **Juynboll said what would prove him wrong:** two or more other pupils of Nāfiʿ with several pupils of their own. He had never found it. On the nine books he used, we find it in **{{counts.nine_chains.two.met}} of 51**. On all our books it is {{counts.all_chains.two.met}}.
- **The rule that rejects the others also rejects Mālik.** If a pupil counts only when his own pupils branch too, two others pass in {{counts.nine_chains.strict.met}} of 51 on those books, and Mālik passes in {{counts.nine_chains.strict.malik}}.
- **The other lines are old.** In {{first.reliable_211}} of 51, a line through another pupil, by narrators the critics accept, is already in a book finished by 211 AH.
- **Most of the other versions are not copies of Mālik's text.** We set each man's oldest version beside the *Muwaṭṭaʾ*, on a scale from 0 (nothing in common) to 1 (the same text). Versions known to come from Mālik typically reach {{all.copies.median|f2}}. Those of Nāfiʿ's other pupils typically reach {{all.pupils.median|f2}}.
- **That has a limit.** It speaks against copying his text. It cannot rule out that someone retold his version freely from memory, or reworded it on purpose.
- **By the rule we set beforehand the result is still a split.** Juynboll's own condition goes against him, and the older books do too. The two tests of wording in that rule turned out unable to show copying at all, so they count for nobody. The section "The verdict by the rule set beforehand" says why.

The comparison of wording was made after the run, because a review showed that our first one could not carry what we rested on it. Section 4 says what was wrong.

None of this shows that a hadith is authentic. A line that is older than the man blamed for it was not invented by him, and that is all it shows.

## His argument at its strongest

1. A teacher as famous as Nāfiʿ should have many pupils who each passed the tradition on to several others. In the bundles Juynboll drew, only Mālik does. The other pupils hang on single threads (1993, pp. 226–228).
2. A single thread that skips the well-attested teacher is what a later author would make if he wanted the tradition without owing it to Mālik.
3. More threads would then prove little. The men who made one could make several, and later books hold more of them. (He does not say this himself. It is the answer his view allows to the counts below.)
4. The traditions deal with legal questions that are older than Mālik. Juynboll grants this. Only the wording, he says, is Mālik's (pp. 238–239).

The third point matters most here. It means that counting pupils cannot settle the matter alone, however the count turns out. If later men invented the other lines, the words should give them away.

## What Motzki had already shown

These objections are his (*Analysing Muslim Traditions*, 2010, ch. 2). We test how far they reach beyond his one case.

- Older collections already hold the lines Juynboll blames on later men. ʿAbd al-Razzāq alone has the alms tradition from six pupils of Nāfiʿ (p. 88).
- Juynboll gives Mālik's pupils an allowance he refuses the others (p. 80 n. 109, pp. 86–88).
- He counts links from chains alone, without checking that a text came with them (pp. 86–87).
- Each pupil's version has wording of its own (pp. 98–119).
- One hadith cannot show whether Juynboll is right about most of Nāfiʿ's traditions (p. 122).

## 1. Is his own condition met?

In how many of the 51 traditions a pupil of Nāfiʿ counts, by reading and by set of books:

{{> counts}}

- On books finished by 241, two other pupils have two students each in {{counts.y241_chains.two.met}} traditions. Mālik himself has two students there in only {{counts.y241_chains.two.malik}}.
- Motzki's objection about missing texts cuts both ways. If only chains that come with their own text are counted, the condition is met on the nine books in {{counts.nine_texts.two.met}} of 51 instead of {{counts.nine_chains.two.met}}. That is fewer than half. On all books it is {{counts.all_texts.two.met}}.

## 2. Does it survive even-handed treatment?

On p. 236 Juynboll draws some of Mālik's pupils as solid although their lines here are single, because they are solid in other traditions. He does not say this of the pupils of ʿUbayd Allāh, Ayyūb or al-Layth. So we applied each reading to everyone.

- **Two students.** Mālik passes in all 51 on his nine books, and he is the best-attested pupil under every loose reading. In {{only_malik_nine}} of the 51 he passes there and fewer than two others do, so Juynboll's picture holds for those as long as we stay with his books.
- **Strict.** This is the reading that keeps nearly all the others out. It keeps Mālik out as well.
- **Known elsewhere.** With his allowance given to all, two other pupils pass in {{counts.nine_chains.elsewhere.met}} of 51 on his nine books, the same as without it.

## 3. Who had it first?

- Some pupil other than Mālik is already in a book finished by 211 in {{first.any_211}} of 51 traditions, and through accepted narrators in {{first.reliable_211}}. In {{first.two_reliable_211}} there are two or more such pupils. By 241 it is {{first.reliable_241}}.
- **Ayyūb.** Juynboll suspects Ḥammād b. Zayd. Ayyūb's line appears in {{first.ayyub.traditions}} traditions. Someone else carries it in {{first.ayyub.other_carrier}}, and in {{first.ayyub.other_211}} that is already so in a book finished by 211.
- **Al-Layth.** He suspects Qutayba. The line appears in {{first.layth.traditions}}. Someone else carries it in {{first.layth.other_carrier}}.
- **ʿUbayd Allāh.** He names six men in different traditions. Leaving out all six at once, someone else still carries the line in {{first.ubayd_allah.other_carrier}} of {{first.ubayd_allah.traditions}}, and in {{first.ubayd_allah.other_211}} already by 211.

His answer would be that these older carriers invented their lines too. The chains cannot rule that out. What they do rule out is that the men he names were the first.

## 4. Whose words are they?

If the other lines were made from Mālik's, the wording should give that away. So we ask how like Mālik's text they are. Each man's oldest version is set beside the nearest text of the *Muwaṭṭaʾ*, in any of its transmissions. Rare words count for more, and how a text names the Prophet is left out. The scale runs from 0, nothing in common, to 1, the same text.

To know what copying looks like, we need versions that do come from Mālik. Later books hold many, told from his students.

| | Nāfiʿ's other pupils | known to come from Mālik |
|---|---|---|
| versions, one for each man and tradition | {{all.pupils.n}} | {{all.copies.n}} |
| typical likeness to Mālik's book (the middle version) | **{{all.pupils.median|f2}}** | **{{all.copies.median|f2}}** |
| versions with a likeness of 0.5 or more | {{all.pupils.share|pct}} | {{all.copies.share|pct}} |

The typical other pupil is further from the book than the typical copy in {{all.further}} of 51 traditions. In the last one they are equal. This comparison could have gone the other way: had the others copied his text, about four in five of their versions would be at 0.5 or more.

**We tried to break it.** Short texts, late books or a tradition matched too loosely could each make the gap by themselves. So it was repeated without them. Every check we ran is here:

{{> checks}}

- The gap stays in every row. It is smallest in the last one, where every filter is applied at once: {{check.checks.8.pupils.median|f2}} against {{check.checks.8.copies.median|f2}}. Part of the first figure was therefore length and loose matching. Most of the gap was not.
- A version that was only shortened would look unlike the book here. If a shorter text counts as the same when the longer one holds all of it, the pupils stand at {{check.inside.pupils.median|f2}} and the copies at {{check.inside.copies.median|f2}}. Here the pupils are further from the book in {{check.inside.further}} of {{check.inside.traditions}} traditions and equal in the rest.
- In {{check.same_book.n}} cases one later book has the tradition both from Mālik and from another pupil of Nāfiʿ. There the figures are {{check.same_book.pupils|f2}} and {{check.same_book.copies|f2}}.

**A second yardstick: two men who did not need each other.** The [answer key](../answer_key.md) has pairs of fellow pupils who each left a book of his own. Two such books, on one saying from one teacher, are typically {{check.fellows.all.median|f2}} alike. Where one of them is Mālik's it is {{check.fellows.malik.median|f2}}. For Nāfiʿ's other pupils, on the versions our data puts in the same saying as the *Muwaṭṭaʾ*, it is {{check.same_saying.median|f2}}. So they are further from Mālik's text than copies are, and further than two separate books from one teacher usually are.

**On Motzki's own hadith,** the two of his eleven pupils whose versions he thinks were put together later come out nearest to Mālik: ʿUmar b. Nāfiʿ and ʿAbd Allāh al-ʿUmarī, {{check.eleven.6013|f2}} each. The rest stand between {{check.eleven.1490|f2}} and {{check.eleven.7756|f2}}. How words are read and weighed was settled on this hadith, so this is only a weak confirmation.

### What it cannot rule out

- **Free retelling.** Two students of one of Nāfiʿ's other pupils are typically only {{check.lines.others.alike|f2}} alike themselves. For ʿUbayd Allāh it is {{ubayd_allah.lines.alike|f2}}, no nearer than his students are to Mālik's book. So lines that name the same man can differ this much. If someone passed on Mālik's version loosely, from memory, his text would look like this too. Against that stands one figure: in books finished by 241, versions from Mālik through men not known to have handed down his book still reach {{check.early_free.median|f2}}.
- **Motzki's side is touched as well.** He argues that each pupil has a wording of his own. For al-Layth it shows: his students are {{layth.lines.alike|f2}} alike, and {{layth.lines.to_book|f2}} like Mālik's book. For ʿUbayd Allāh and Ayyūb it does not. The lines under their names are no more like each other than like Mālik's.
- **A famous book.** Later writers could correct a version from Mālik by the *Muwaṭṭaʾ*. That may make the known copies look closer than copies of a man without a book.
- **One version by itself.** In the answer key, a difference of half the words is only {{odds.words_differ_0_5.ratio}} times as common between two fellow pupils' books as between two versions of one book. The comparison speaks for the list as a whole, and not for a single line.
- A forger who reworded on purpose would pass every version of this test.

### The best-attested pupils

{{> men}}

**Who comes closest to Mālik.** Of these men it is al-Layth, though most of his versions are still far from the book. This is where Juynboll's account fits best. It would also look like this if al-Layth and Mālik both kept Nāfiʿ's words closely. We cannot tell the two apart.

**An example.** The Prophet prayed inside the Kaʿba, and Ibn ʿUmar asked Bilāl where. The *Muwaṭṭaʾ* counts the columns: one on his right, two on his left, three behind him. Thirteen other pupils of Nāfiʿ say instead that he prayed "between two columns". None of the 43 versions through Mālik says that. If all thirteen had worked from Mālik's text, they would have had to make the same change separately.

### What was wrong with our first reading

This report first rested on another figure. We had asked how much of the wording that is Mālik's *own* the others hold, and only {{words.held}} of {{words.scored}} held a quarter of it. We read that as a sign that they had not copied him.

It was no sign of that. A reading counted as Mālik's own only if the others had it at most a quarter of the time. If they had all copied him, the words they copied would no longer have counted as his. The figure is low by design. To see how low, we ran the same measure on a world where everyone did copy him: the versions known to come from Mālik, with each of his students standing in as a pupil of Nāfiʿ.

| | the real pupils | everyone copied Mālik |
|---|---|---|
| hold a quarter or more of "Mālik's own wording" | {{words.held}} of {{words.scored}} ({{words.share|pct}}) | {{copied.held}} of {{copied.scored}} ({{copied.share|pct}}) |
| traditions where he has enough wording of his own to be read | {{words.readable}} of 51 | {{copied.readable}} of 51 |

The first row is about the same in both worlds, so it cannot tell them apart. The second row can. Where all copied him, little is left that is his alone. In the real record he has wording of his own in {{words.readable}} traditions, which points the same way as the likeness above.

Beside the figure we had also set {{words.line_share|pct}} for versions known to come through Mālik. That was no fair comparison, because the limit was never applied to them.

## The verdict by the rule set beforehand

**Vindicated?** Not by either test, but only the first could have shown it.

- His condition would have had to be met in five traditions or fewer. It is met in {{counts.nine_chains.two.met}}.
- Failing that, half of the pupils would have had to hold Mālik's own wording in more than half of the readable traditions. That happens in {{words.half}} of {{words.readable}}. This test could not have helped him. Where everyone did copy Mālik, it happens in {{copied.half}} of {{copied.readable}}.

**Refuted?** Not on all four points we had asked for.

| what we asked for | result | met? |
|---|---|---|
| his condition is met in more than half, on his nine books | {{counts.nine_chains.two.met}} of 51 | yes |
| in more than half, another pupil's line by accepted narrators is in a book by 211 | {{first.reliable_211}} of 51 | yes |
| the others hold Mālik's own wording no more often than each other's | all cases together: {{words.share|pct}} against {{words.others_share|pct}}. Tradition by tradition: a difference of {{words.difference.mean}} ({{words.difference.low}} to {{words.difference.high}}) | unclear, and the test could not have shown it |
| Mālik's version is no nearer the middle than an ordinary pupil's (average rank 0.5) | {{words.rank.mean}} ({{words.rank.low}} to {{words.rank.high}}) | no, and the test could not have shown it |

- **The third point could not have worked.** It uses the measure described above. Where everyone did copy Mālik it can be read in only {{copied.readable}} traditions, and all cases together give {{copied.share|pct}} against {{copied.others_share|pct}}, much like the real figures.
- **The fourth could not either.** In that same world Mālik's book really is the source, and it ranks {{words.book_rank.mean}} ({{words.book_rank.low}} to {{words.book_rank.high}}), like anyone else. A measure that does not recognise a known source cannot be used for or against him.
- **The verdict stays a split.** The new comparison was chosen after the run. It cannot change a rule that was fixed before it, so we do not put it in the place of the third point and call him refuted.

## What we can and cannot say

- As a general account of this list, "only Mālik branches, and the rest are late" does not describe the record. It is wrong on Juynboll's own books in more than half of the traditions.
- The other pupils' versions are, for the most part, not copies of Mālik's text under another name.
- {{all.pupils.half}} of the {{all.pupils.n}} versions are at least half like his book. Copying and faithful hearing from the same teacher look alike there.
- Whether someone retold Mālik's version freely under another man's name, the wording cannot say.
- **Odds.** The [answer key](../answer_key.md) checked later chains that cite eight authors, who died between 179 and 241 AH, against the books those authors left. A chain checks out when the book has the saying from the same teacher. {{odds.cite_all.rate|pct}} of those chains do. Where one student alone tells a saying from him it is {{odds.cite_students_1.rate|pct}}. Nāfiʿ (d. 117) is earlier than these authors, so those rates do not cover the lines from his own pupils.
- **Nāfiʿ's own pupils.** [Section 8 of the answer key](../answer_key.md#8-how-far-back-does-the-key-reach) now says something about them. Of all the sayings Mālik has from Nāfiʿ, {{odds.reach_nafi_any_pupil_saying.rate|pct}} are also told from Nāfiʿ by another student in a book finished by 211. For the sayings Mālik has on other themes, from other men, it is {{odds.reach_nafi_any_pupil_saying.against|pct}}. Take the first figure as rough, because the two halves of the data gave {{odds.reach_nafi_any_pupil_saying.half_a|pct}} and {{odds.reach_nafi_any_pupil_saying.half_b|pct}}. It does not change the verdict here. It shows who else had the sayings by then, as section 3 does for this list, and not whether they had them from Nāfiʿ himself.
- Nothing here reaches behind Nāfiʿ. That several pupils had a tradition from him independently would make it his. Whether Ibn ʿUmar said it is a different question.

## The 51 traditions

"Others" are Nāfiʿ's pupils besides Mālik.

{{> list}}

Three more that he adds from other Companions, not counted above:

{{> extra}}

## How it was done, and what changed on the way

- **The match.** Every entry was found by wording and checked against his page numbers. His pages and our numbering of the *Muwaṭṭaʾ* rise together throughout. No. 8364 is not in the *Muwaṭṭaʾ* of Yaḥyā, as he notes himself; its wording is taken from two other recensions.
- **A pilot had been run** on a stand-in for the list, so questions 1 to 3 were not blind. It gave 27 of 49 for the first count.
- **Two repairs came after the first run**, which used the code of commit `b25fcce`. Remarks by al-Shaybānī and al-Jawharī had been read as part of Mālik's wording. Before the repair the old wording measure gave 78 of 460, and the rank was 0.35 (0.28 to 0.43). And the test for accepted narrators had skipped men it could not look up, which gave 42 traditions instead of {{first.reliable_211}} on the second point. Neither repair changes an answer.
- **The wording comparison was replaced after a review** of this report. The review showed the fault in the first one and proposed the new one. Our own code gives its figures for the first measure exactly. For the new one it gives 0.84 for the known copies where the review had 0.82, and 20% where it had 19%. We tried other ways of picking a man's oldest version and of counting students, and did not find the cause. The figures here are ours. The checks in the table were chosen after the main figure was seen.
- **A control was wrong as well.** The rank of Mālik's book among versions known to come from him was first given as 0.42. That run had missed most of the book's texts, wherever the chain begins with Mālik himself. With the whole book it is {{words.book_rank.mean}}. The control fails either way.
- **The Kaʿba example** was picked after the run, because it is easy to see. Our data names a fourteenth pupil there, ʿUbayd Allāh b. Mūsā. He died in 213 and cannot have heard Nāfiʿ, so the name is probably a slip for ʿUbayd Allāh b. ʿUmar, and we left him out.
- **Versions left out.** Where Nāfiʿ's other pupils have the tradition in a clearly different form that our data keeps apart, that form is not counted. This favours Juynboll. The cases are listed in `nafi_match.yaml` under `left_out`.
