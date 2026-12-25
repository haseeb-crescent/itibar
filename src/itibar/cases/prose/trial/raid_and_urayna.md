# Two more narratives: the raid of Hudhayl, and the men of ʿUrayna

Studies: Nicolet Boekhoff-van der Voort, "The Raid of the Hudhayl", and Sean W. Anthony, "Crime and Punishment in Early Medina", both in H. Motzki, *Analysing Muslim Traditions* (2010), 305–383 and 385–465. Encodings: `labels/ilal/replication/raid.yaml` and `crime.yaml`. What each side expects was fixed first, in [disputes_expectations.md](disputes_expectations.md). Data: `data/disputes_cases.json`. DECISIONS D282.

## In plain words

- **The raid.** Al-Zuhrī and Ibn Isḥāq tell the same story, about Muslims ambushed at al-Rajīʿ, with different numbers, different scenes and almost no wording in common. That speaks against one having copied the other, as Boekhoff-van der Voort says. The older source behind them is an inference from this. It is not itself visible in our data.
- **ʿUrayna.** Both sides grant that this story may go back to Anas b. Mālik, so our measures should be at their best here. Two of the three expectations we fixed beforehand hold: Anas has several pupils who branch, and their lines are in old books. The third fails: the wording does not sort cleanly by pupil. A report that both sides accept can fail that test.

## The raid of Hudhayl

**What the rule predicts.** If both men drew on something older, they share the outline and differ in the wording.

{{> raid}}

- **Different.** Al-Zuhrī sends ten scouts and Ibn Isḥāq six men. The borrowed razor, the grapes in Mecca and the verses at Khubayb's death are in most of al-Zuhrī's versions and in none of Ibn Isḥāq's here.
- **Shared.** The names, the place, and the bees that guard ʿĀṣim's body.
- **Wording.** Compared as whole texts, on a scale from 0 to 1, a long version of al-Zuhrī's and one of Ibn Isḥāq's are typically {{raid.alike.between|f2}} alike. Two of al-Zuhrī's are {{raid.alike.zuhri|f2}} alike, and two of Ibn Isḥāq's {{raid.alike.ibn_ishaq|f2}}. The prayer both are said to share word for word is only on al-Zuhrī's side in our versions.
- **Each man's own wording** gives the same answer. None of Ibn Isḥāq's {{raid.ishaq_holds_zuhri.versions}} long versions holds a quarter of al-Zuhrī's. Of al-Zuhrī's {{raid.zuhri_holds_ishaq.versions}}, {{raid.zuhri_holds_ishaq.hold}} holds that much of Ibn Isḥāq's, and it is a text that Ibn Saʿd gives for both men at once. The fault we found in this measure ([the Nāfiʿ file](nafi_file.md#what-was-wrong-with-our-first-reading)) does not decide this, because the man under test is left out when the other's own wording is defined.
- **Lines.** {{raid.zuhri.all.two}} pupils of al-Zuhrī have two students or more, and {{raid.ibn_ishaq.all.two}} of Ibn Isḥāq's.

**What stays open.** Whether the older source was a person, a text or a story in common circulation. Boekhoff-van der Voort dates it to the turn of the first century or shortly before. The books in our corpus begin too late to test the date. Ibn Hishām's edition of Ibn Isḥāq is not in our corpus. A detail missing from the table above is missing from the versions we have, and he may still have told it.

## The men of ʿUrayna

**What the rule predicts.** Anthony traces the story to Anas (d. c. 93) through three pupils who each spread it. Juynboll named it as one of two that might go back to Anas's lifetime (1993, p. 224 n. 26). If a genuine report of the first century looks special in our measures, it should show here.

{{urayna.versions}} versions through Anas, {{urayna.chains}} chains, {{urayna.pupils}} pupils. For Nāfiʿ, Mālik is counted among the pupils here:

{{> urayna}}

- On the nine books Anas has more branching pupils than Nāfiʿ has in {{urayna.nafi_two_fewer.nine}} of the 51 traditions. On all books the lead shrinks to {{urayna.nafi_two_fewer.all}} of 51.
- Under the strict reading, {{urayna.spread.nine.strict}} of his pupils pass on the nine books. Two or more is what Juynboll asked for.
- Lines through {{urayna.by_211}} of his pupils, by accepted narrators, are in books finished by 211.
- The wording does **not** sort cleanly by pupil. None of the five pupils with enough lines passes the test of the [night-raid report](ozgur_night_raid.md), which asks for a reading in 90% of a man's lines.

Anthony's own marks explain why. We looked at them after the test had failed:

{{> marks}}

The marks do follow the men he gives them to. But many versions are short and leave them out, so no mark reaches 90%.

**What stays open.** One story is one story. It shows that a well-spread report need not sort cleanly, and that on the count of branching pupils the Nāfiʿ traditions are not far behind it. It cannot show that the story is true, or where the 51 come from.

**Odds.** The [answer key](../answer_key.md) checked later chains that cite eight authors, who died between 179 and 241 AH, against the books those authors left. A chain checks out when the book has the saying from the same teacher. Where three or more students have a saying from the author, the chains check out in {{odds.cite_students_3plus.rate|pct}} of cases, against {{odds.cite_students_1.rate|pct}} with one student. The ʿUrayna story has the first shape. But Anas died around 93, roughly a century before those authors, and left no book to check against. So for him the odds are untested.
