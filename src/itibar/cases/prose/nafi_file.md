# The Nāfiʿ file: did Mālik stand behind these traditions?

Encoding: `labels/ilal/replication/nafi.yaml`, `nafi_list.yaml` and `nafi_match.yaml`. What each side expects was committed first, in [nafi_file_expectations.md](nafi_file_expectations.md). Made by `python -m itibar.cases.nafi_file run`; the counts are in `data/nafi_file.json`, `data/nafi_entries.csv` and `data/nafi_pupils.csv`. DECISIONS D273 to D276.

## In plain words

Nāfiʿ was the freedman of Ibn ʿUmar, and many of the best-known hadiths run through him. Mālik b. Anas took them from him and put them in the *Muwaṭṭaʾ*. In 1993 G.H.A. Juynboll argued that they do not go back to Nāfiʿ at all. Mālik put them into circulation, he said, and the lines through Nāfiʿ's other pupils were made up later. He closed with a list of 51 traditions where he held this to be so.

Harald Motzki answered him on one of them, the alms at the end of Ramadan, and said that one case could not settle the rest. This report takes the whole list.

- **Juynboll said what would prove him wrong:** two or more other pupils of Nāfiʿ with several pupils of their own. He had never found it. On the nine books he used, we find it in **{{counts.nine_chains.two.met}} of 51**. On all our books it is {{counts.all_chains.two.met}}.
- **The rule that rejects the others also rejects Mālik.** If a pupil counts only when his own pupils branch too, two others pass in {{counts.nine_chains.strict.met}} of 51 on those books, and Mālik passes in {{counts.nine_chains.strict.malik}}.
- **The other lines are old.** In {{first.reliable_211}} of 51, a line through another pupil, by narrators the critics accept, is already in a book finished by 211 AH.
- **The words are mostly not Mālik's.** Of {{words.scored}} cases where a pupil's wording could be compared, {{words.not_held}} do not carry the wording that is Mālik's own.
- **By the rule we set beforehand the result is still a split.** Juynboll is not vindicated on any count. But we had asked for four things before calling him refuted, and only two are clearly met. The section "The verdict by the rule set beforehand" says which.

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

The measure was built on the alms of Ramadan, where Motzki had sorted eleven pupils by hand, and it sorts them as he did ([details](nafi_file_expectations.md)). It asks how much of the wording that is Mālik's own, taken from the *Muwaṭṭaʾ* itself, turns up in another pupil's versions.

{{words.readable}} of the 51 can be read. In the rest Mālik has too little wording of his own to compare.

| whose versions | hold a quarter or more of Mālik's own wording |
|---|---|
| known to come through Mālik, in later books | {{words.line_held}} of {{words.line_scored}} ({{words.line_share|pct}}) |
| **Nāfiʿ's other pupils** | **{{words.held}} of {{words.scored}} ({{words.share|pct}})** |
| never through Nāfiʿ | {{words.away_held}} of {{words.away_scored}} ({{words.away_share|pct}}) |

The other pupils are far from Mālik's own followers. They are somewhat closer to him than versions that never touch Nāfiʿ, which both accounts expect. At least half of them hold Mālik's wording in only {{words.half}} traditions, all with very little wording to go on. In {{words.none}} none does.

**The same question with another man in Mālik's place:**

{{> men}}

The others hold Mālik's own wording less often than they hold ʿUbayd Allāh's or Ayyūb's.

**An example.** The Prophet prayed inside the Kaʿba, and Ibn ʿUmar asked Bilāl where. The *Muwaṭṭaʾ* counts the columns: one on his right, two on his left, three behind him. Thirteen other pupils of Nāfiʿ say instead that he prayed "between two columns". None of the 43 versions through Mālik says that. If all thirteen had worked from Mālik's text, they would have had to make the same change separately.

**Who does come close to Mālik.** Al-Layth holds Mālik's own wording in {{layth.holds}} of the {{layth.readable}} traditions where he can be read, more than any other well-attested pupil. This is where Juynboll's account fits best. It would also look like this if al-Layth and Mālik both kept Nāfiʿ's words closely. We cannot tell the two apart.

## The verdict by the rule set beforehand

**Vindicated?** No.

- His condition would have had to be met in five traditions or fewer. It is met in {{counts.nine_chains.two.met}}.
- Failing that, half of the pupils would have had to hold Mālik's wording in more than half of the readable traditions. That happens in {{words.half}} of {{words.readable}}.

**Refuted?** Not on all four points we had asked for.

| what we asked for | result | met? |
|---|---|---|
| his condition is met in more than half, on his nine books | {{counts.nine_chains.two.met}} of 51 | yes |
| in more than half, another pupil's line by accepted narrators is in a book by 211 | {{first.reliable_211}} of 51 | yes |
| the others hold Mālik's own wording no more often than each other's | all cases together: {{words.share|pct}} against {{words.others_share|pct}}. Tradition by tradition: a difference of {{words.difference.mean}} ({{words.difference.low}} to {{words.difference.high}}) | unclear |
| Mālik's version is no nearer the middle than an ordinary pupil's (average rank 0.5) | {{words.rank.mean}} ({{words.rank.low}} to {{words.rank.high}}) | no |

- **On the third point,** we had not said how to add up the traditions, and the two ways differ. The first gives most weight to long traditions with many pupils.
- **On the fourth,** Mālik does stand nearer the middle than an ordinary pupil. So do al-Layth and Juwayriya, by at least as much. The control also failed: Mālik's surviving book, which really is the source of his own pupils' versions, ranks {{words.book_rank.mean}} among them. A measure that does not recognise a known source cannot be used for or against Mālik. We learned that only from the run, so the verdict stands as a split.

## What we can and cannot say

- As a general account of this list, "only Mālik branches, and the rest are late" does not describe the record. It is wrong on Juynboll's own books in more than half of the traditions.
- The other pupils' versions are, for the most part, not Mālik's text under another name.
- In {{words.held}} of {{words.scored}} cases a pupil does carry Mālik's own wording. Copying and faithful hearing from the same teacher look alike there.
- In {{words.unread}} of the 51 the wording cannot be read at all.
- Nothing here reaches behind Nāfiʿ. That several pupils had a tradition from him independently would make it his. Whether Ibn ʿUmar said it is a different question.
- A forger who changed the wording on purpose would pass as a separate hearing.

## The 51 traditions

"Others" are Nāfiʿ's pupils besides Mālik.

{{> list}}

Three more that he adds from other Companions, not counted above:

{{> extra}}

## How it was done, and what changed on the way

- **The match.** Every entry was found by wording and checked against his page numbers. His pages and our numbering of the *Muwaṭṭaʾ* rise together throughout. No. 8364 is not in the *Muwaṭṭaʾ* of Yaḥyā, as he notes himself; its wording is taken from two other recensions.
- **A pilot had been run** on a stand-in for the list, so questions 1 to 3 were not blind. It gave 27 of 49 for the first count.
- **Two repairs came after the first run**, which used the code of commit `b25fcce`. Remarks by al-Shaybānī and al-Jawharī had been read as part of Mālik's wording. Before the repair the figures were 78 of 460 pupils holding his wording, and a rank of 0.35 (0.28 to 0.43). And the test for accepted narrators had skipped men it could not look up, which gave 42 traditions instead of {{first.reliable_211}} on the second point. Neither repair changes an answer.
- **The Kaʿba example** was picked after the run, because it is easy to see. Our data names a fourteenth pupil there, ʿUbayd Allāh b. Mūsā. He died in 213 and cannot have heard Nāfiʿ, so the name is probably a slip for ʿUbayd Allāh b. ʿUmar, and we left him out.
- **Versions left out.** Where Nāfiʿ's other pupils have the tradition in a clearly different form that our data keeps apart, that form is not counted. This favours Juynboll. The cases are listed in `nafi_match.yaml` under `left_out`.
