# Shoemaker against Görke, Schoeler and Motzki: how many lines reach ʿUrwa?

Study: Stephen J. Shoemaker, "In Search of ʿUrwa's Sīra" (*Der Islam* 85, 2011). Encoding: `labels/ilal/replication/shoe.yaml`. The count was fixed first, in [disputes_expectations.md](disputes_expectations.md). Data: `data/disputes_cases.json`. DECISIONS D282.

## In plain words

Görke and Schoeler hold that an outline of the Prophet's life can be traced to ʿUrwa b. al-Zubayr (d. c. 94), because two of his pupils tell it separately: al-Zuhrī and his own son Hishām. Shoemaker answers that the lines are too few. Only a dense network, with several pupils who each have several of their own, can carry that weight.

His complaint is about a number, so here is the count. We count pupils who have two students or more.

- **Al-Zuhrī is well attested in four of the five episodes when all books are counted.** He has {{urwa.iqra.wide.zuhri.all.two}} to {{urwa.ifk.wide.zuhri.all.two}} such pupils on the wider of our two counts, and {{urwa.hijra.phrase.zuhri.all.two}} to {{urwa.ifk.phrase.zuhri.all.two}} on the narrower. Shoemaker grants him three of the four, and calls the emigration very tentative.
- **Hishām is the thin side, as Shoemaker says.** The most he has is {{urwa.ifk.wide.hisham.all.two}} such pupils, for the slander against ʿĀʾisha, and {{urwa.hijra.wide.hisham.all.two}} for the emigration. For the other three episodes he has none.
- **So ʿUrwa has two branching pupils in two episodes only,** the slander and the emigration. For the killing of Abū Rāfiʿ our data has no line through either man to ʿUrwa.
- **The early books hold much less.** In books finished by 241, Hishām never has more than one.

Whether this is *too* thin we cannot say. No test we have reaches back to ʿUrwa's time. For authors a century later, more students do mean better odds, but there is no number at which a line becomes safe (see the end).

## What each side's rule predicts

- **Görke, Schoeler and Motzki.** If two pupils of ʿUrwa tell a story separately, what they share is older than both. Two separate lines are enough.
- **Shoemaker.** A single line on either side proves nothing, because it can be made up. What counts is pupils who branch.

## The count

Each cell gives the pupils with two students or more, out of all the pupils on this report. Each episode is counted twice. The story's own phrase, fixed beforehand, misses men who tell it in other words. Every text from ʿUrwa in the same groups takes in some that belong to other stories. The first count is likely too low and the second too high.

{{> urwa}}

Those who have two or more, on all books and the wider count:

{{> urwa_men}}

## Reading it

- **The slander** is the best case for ʿUrwa. Both sides exist, and {{urwa.ifk.wide.hisham.all.pupils}} pupils of Hishām carry it. Shoemaker himself calls it the most successful of the five.
- **The emigration** has both sides too. By its own phrase, al-Zuhrī's side in the nine books is two pupils with one line each. That is what Shoemaker found: ʿUqayl and Maʿmar, each a single strand.
- **Ḥudaybiya** is well attested from al-Zuhrī. Shoemaker counts two men there, Maʿmar and Ibn Isḥāq. We find both, and others beside them. Hishām's side has {{urwa.hud.wide.hisham.all.pupils}} single lines.
- **The first revelation** reaches ʿUrwa through al-Zuhrī. The one way around him that Shoemaker gives weight to is a short report from Hishām in Ibn Saʿd. We have that text (version 52069800), but our grouping files it apart, so it is not in the table. It would add one line.
- **Abū Rāfiʿ** does not come from ʿUrwa in our data. Al-Zuhrī tells it in {{urwa.murder.zuhri_any.all.chains}} chains from others, and Abū Isḥāq in {{urwa.murder.abu_ishaq.all.chains}}, with {{urwa.murder.abu_ishaq.all.two}} pupil who has two students.

## What stays open

- **No number of lines is given, on purpose.** The [answer key](../answer_key.md) checked later chains that cite eight authors, who died between 179 and 241 AH, against the books those authors left. A chain checks out when the book has the saying from the same teacher. Chains check out in {{odds.cite_students_1.rate|pct}} of cases where one student has the saying from the author, in {{odds.cite_students_2.rate|pct}} with two, and in {{odds.cite_students_3plus.rate|pct}} with three or more. That is a slope and not a threshold, and two students do little better than one. It depends on the author as well. Of the sayings that only one student tells from Mālik, {{odds.lone_malik_all.rate|pct}} are in his book, against {{odds.lone_the_other_seven_all.rate|pct}} for the other seven.
- **ʿUrwa's own period is untested.** He died around 94, roughly a century before those authors. The figures above must not be read back onto him.
- **The key now goes back as far as al-Zuhrī (d. 124).** [Its section 8](../answer_key.md#8-how-far-back-does-the-key-reach) finds that {{odds.reach_zuhri_either_saying.rate|pct}} of the sayings Mālik has from him are also told from him by Maʿmar or Ibn Jurayj, against {{odds.reach_zuhri_either_saying.against|pct}} for sayings Mālik has from other men. That comes closer to ʿUrwa and still does not reach him. Whether al-Zuhrī really had a story from ʿUrwa is not tested there.
- Counting lines does not weigh wording. Görke and Schoeler also argue from what the versions say. A thin network with clearly different wording is another kind of evidence, and this count does not see it.
- **The second count was added after the first was seen.** The phrase found almost nothing for Hishām, and it missed Ibn Isḥāq at Ḥudaybiya. Both men are now counted both ways.
- The count reads chains as written, including those that stop before a Companion, because much of the biography is told that way.
