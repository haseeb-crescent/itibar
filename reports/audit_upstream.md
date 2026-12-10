# Source chain audit for the hadith-kg maintainer

This audit uses the pinned corpus revision
`8ae7e3d5be284a6b32a989cd41866343fc19501c`. Book and record numbers below
refer to that corpus's edition. The comparison witness is al-Mizzī's
*Tuḥfat al-ashrāf*, ed. ʿAbd al-Ṣamad Sharaf al-Dīn, second ed., 1983.
The original source rows have been preserved.

## Written chains without structured rows

Each record has an isnād in `hadiths.nass` and a concordant entry in
the *Tuḥfa*. There is no joined row in `sanads` and `sanad_rawis`
for any of these record IDs. All five lack a meaning-group ID, which
may explain why they were outside the source's chain-parsing workflow.

| hadiths.id | Corpus edition | Evidence in its text | Al-Mizzī |
| --- | --- | --- | --- |
| 16982 | Abū Dāwūd 660 | «حَدَّثَنَا مُسَدَّدٌ ، حَدَّثَنَا يَزِيدُ ، حَدَّثَنَا سَعِيدٌ ، حَدَّثَنَا قَتَادَةُ ، عَنْ الْحَسَنِ» introduces Samura's account of the two pauses. | Entry 4589 gives Musaddad via Yazīd b. Zurayʿ and Saʿīd b. Abī ʿArūba. [4/69](https://shamela.ws/book/11385/6570) |
| 4415 | Al-Bukhārī 4415 | «حَدَّثَنَا إِبْرَاهِيمُ بْنُ مُوسَى ، أَخْبَرَنَا هِشَامُ بْنُ يُوسُفَ ، أَنَّ ابْنَ جُرَيْجٍ أَخْبَرَهُمْ». The question concerns repentance for intentional killing. | Entry 5599 gives the same three transmitters leading to the heading's al-Qāsim b. Abī Bazza. [4/438](https://shamela.ws/book/11385/8092) |
| 6690 | Al-Bukhārī 6690 | «حَدَّثَنَا مُسَدَّدٌ ، حَدَّثَنَا يَحْيَى ، عَنْ سُفْيَانَ ، حَدَّثَنَا عَبْدُ اللَّهِ بْنُ دِينَارٍ». Ibn ʿUmar's pledge names ʿAbd al-Malik. | Entry 7164 records the Musaddad route and a second route via ʿAmr b. ʿAlī. [5/452](https://shamela.ws/book/11385/10310) |
| 2855 | Al-Bukhārī 2855 | «حَدَّثَنَا مُحَمَّدُ بْنُ بَشَّارٍ ، حَدَّثَنَا يَحْيَى ، عَنْ عُبَيْدِ اللَّهِ ، قَالَ : أَخْبَرَنِي نَافِعٌ». The report concerns the slave and horse of Ibn ʿUmar. | Entry 8188 gives Muḥammad b. Bashshār and refers back to its heading for the rest. [6/181](https://shamela.ws/book/11385/11557) |
| 22463 | Al-Nasāʾī 1549 | «أَخْبَرَنَا إِسْحَاقُ بْنُ مَنْصُورٍ ، قال : أَنْبَأَنَا عَبْدُ الرَّحْمَنِ ، عَنْ سُفْيَانَ». The account concerns Abū Masʿūd leading the Eid prayer. | Entry 9978 gives the same opening route and names ʿAbd al-Raḥmān b. Mahdī and al-Ashʿath b. Abī al-Shaʿthāʾ in full. [7/327](https://shamela.ws/book/11385/14235) |

```sql
SELECT h.id, h.book_id, h.no_inbook, h.group_id, count(sr.sanad_id) AS positions
FROM hadiths h
LEFT JOIN sanads s ON s.hadith_id = h.id
LEFT JOIN sanad_rawis sr ON sr.sanad_id = s.id
WHERE h.id IN (16982, 4415, 6690, 2855, 22463)
GROUP BY 1, 2, 3, 4
ORDER BY 1;
```

## Homonyms checked against biographies

- The two instances of «حميد الأعرج» in Abū Dāwūd 3090 and 1674
  support Ḥumayd b. Qays (2547). The Kufa transmitter Ḥumayd b. ʿAṭāʾ
  (2544) also bears the epithet. In the ʿAbd al-Wārith route Ibn Ḥajar
  gives b. Qays explicitly. [*Tuḥfa* 2283](https://shamela.ws/book/11385/3116),
  [*Tuḥfa* 9734](https://shamela.ws/book/11385/13801),
  [*al-Iṣāba*, entry 5479](https://data2.dawateislami.net/Data/Books/Download/ar/pdf/2021/2478-1.pdf?fn=al-isaba-fi-tamyeezis-sahaba-part-7#page=112).
- Muslim 2327 has «حميد الطويل» where the source identifies Ḥumayd b.
  Tayrawayh (2531). This is the same transmitter. Al-Nawawī explicitly
  joins the two names. [*Tuḥfa* 5373](https://shamela.ws/book/11385/7794),
  [*Tahdhīb al-asmāʾ wa-l-lughāt*, entry 134](https://ablibrary.net/book_content/b/13537/124).
- In Abū Dāwūd 1495, Muḥammad b. Salama transmits from Abū ʿAbd al-Raḥīm.
  Ibn Ḥajar identifies this teacher as Khālid b. Abī Yazīd al-Ḥarrānī
  (2622), Muḥammad's maternal uncle. [*Tuḥfa* 6749](https://shamela.ws/book/11385/9779),
  [*Tahdhīb al-tahdhīb*](https://sunna.alifta.gov.sa/BookToc/ViewServicePage?BookID=49&mainId=468082).
- In al-Tirmidhī 1566, ʿAṭāʾ b. Dīnār narrates from Abū Yazīd al-Khawlānī
  from Faḍāla. In his biographical dictionary al-Mizzī gives this exact
  chain under al-Khawlānī the elder (386), distinguishing him from the
  younger narrator with the same kunya. [*Tuḥfa* 10623](https://shamela.ws/book/11385/15301),
  [*Tahdhīb al-kamāl*, 34/406–407](https://www.islamweb.net/ar/library/content/1001/9794/).

## Repeated misidentifications corroborated outside the six-book denominator

These cases were flagged in the source's internal audit. Al-Mizzī supplies
independent evidence for the identification. The affected records below
are in supplemental collections. Each proposed replacement is available
with its original positions in [the correction receipts](../audit/mizzi_confirmed.jsonl).

| hadiths.id | Affected sanads | Source identity → intended identity | Evidence |
| --- | --- | --- | --- |
| 309968 | 320050–320055 | 8271 Yaḥyā b. Saʿīd al-Qaṭṭān → 8272 Yaḥyā b. Saʿīd al-Anṣārī | Al-Subkī's raw text has Yaḥyā from Muḥammad b. Ibrāhīm al-Taymī from ʿAlqama. Entry 10612 gives al-Anṣārī's nisba expressly on this route. The source's chronology places al-Qaṭṭān's birth after the teacher's death. [*Tuḥfa* 11/91–92](https://shamela.ws/book/11385/15281) |
| 579486 | 494475–494476 | 4796 ʿAbd Allāh b. Dīnār al-Bahrānī → 4797 ʿAbd Allāh b. Dīnār al-Qurashī | Ibn ʿAsākir's source wording has Sufyān b. ʿUyayna from Ibn Dīnār from Ibn ʿUmar on the sale of clientage. Entry 7171 is under that exact three-person heading. Ibn ʿUmar's client is the Medinan. [Heading](https://shamela.ws/book/11385/10317), [*Tuḥfa* 5/453](https://shamela.ws/book/11385/10318) |
| 109021 | 145572–145573 | 5885 ʿUmāra b. ʿUmayr → 5866 ʿUmāra b. al-Qaʿqāʿ | Two paths in al-Nasāʾī's *Kubrā* meet at Muḥammad b. Fuḍayl from ʿUmāra from Abū Zurʿa. Al-Mizzī gives Muḥammad b. Ādam's recension of this wording with Ibn Fuḍayl and the ʿUmāra b. al-Qaʿqāʿ heading. [Heading](https://shamela.ws/book/11385/21600), [*Tuḥfa* 11/442–443](https://shamela.ws/book/11385/21604) |

## Confirmed misidentifications within the six books

| Corpus record | Sanad and position | Source identity → intended identity | Evidence |
| --- | --- | --- | --- |
| Ibn Mājah 2225, record 28830 | 43272, 3 | 6337 ʿĪsā b. Maymūn al-Wāsiṭī → 40199 ʿUbays b. Maymūn | The written route from al-Mustamirr to ʿAwn has «عُبَيْسُ بْنُ مَيْمُونٍ». Al-Mizzī reads the same name in this recension. [*Tuḥfa* 4504](https://shamela.ws/book/11385/6449) |
| Al-Tirmidhī 3391, record 15789 | 26871, 3 | 531 Usāma b. Zayd b. Aslam → 530 Usāma b. Zayd al-Laythī | Al-Tirmidhī writes Usāma without his nisba between Zayd b. Ḥabbāb and Saʿīd al-Maqburī. Al-Mizzī's heading identifies al-Laythī, and his occurrence gives the same teacher and wording. [Heading](https://shamela.ws/book/11385/19047), [*Tuḥfa* 12946](https://shamela.ws/book/11385/19048) |
| Al-Tirmidhī 2609, record 15007 | 25822, 4 | 8205 Yaḥyā b. Zayd al-ʿAlawī → 33615 Yaḥyā b. Abī Ṣāliḥ | Both the record and the index read «عن الخليل بن مرة، عن يحيى بن أبي صالح». The biography confirms that he transmitted from Abū Hurayra on this report. [*Tuḥfa* 14814](https://shamela.ws/book/11385/21471), [*Tahdhīb al-kamāl*, entry 6847](https://www.islamweb.net/ar/library/content/1001/8175/) |

The structured ʿAbd al-Ḥamīd b. al-Ḥasan (4225), al-Tirmidhī 3446,
agrees with al-Mizzī's explicit correction to the written «عبد الحميد بن عمر».
The structured ʿImrān b. Abī Anas (6024), Abū Dāwūd 1105, agrees with the
identification al-Mizzī quotes from al-Tirmidhī and al-Bukhārī even though
Shuʿba's printed route calls him Anas. A difference between the written name
and the stored ID can reflect this kind of editorial disambiguation.
[*Tuḥfa* 13512](https://shamela.ws/book/11385/19762),
[*Tuḥfa* 11288](https://shamela.ws/book/11385/16463).

## Repeated candidates that need further review

The bulk comparison emits provisional link differences. Some apparent repeated
errors come from scope or naming in the comparison. For example, the 31
development flags pitting ʿAbda b. Sulaymān al-Marwazī (5287) against ʿAbda
al-Kilābī (5288) arose from a shared short name. Al-Mizzī gives ʿAbd al-Raḥmān
as a name of the Kūfan ʿAbda and has a separate biography for al-Marwazī.
These generated flags do not support swapping the IDs. The occurrence and
link comparison receipts are reproducible with the audit-external target.
[*Tahdhīb al-kamāl*, entry 3613](https://www.islamweb.net/ar/library/content/1001/4610/),
[entry 3614](https://www.islamweb.net/ar/library/content/1001/4611/).

## Classical identity review

### ʿUbayd Allāh b. ʿUmar in reports 38 and 1237

The identity audit sampled a wrong dictionary link to r54079. Ibn Abī Ḥātim
gives the lineage through Ḥafṣ and ʿĀṣim. That is r5421. Corpus row r54079
instead has a lineage through two ʿAbd Allāhs. The dictionary identifies
al-Qāsim b. Muḥammad and Nāfiʿ as teachers and names Zuhayr, al-Darāwardī
and Yaḥyā al-Qaṭṭān among the students. Those pairings identify r5421 in
seven encoded chains now assigned to r54079. Five link to al-Qāsim and
two link to Nāfiʿ. The shared short name explains the substitution.
[Al-Jarḥ wa-l-taʿdīl, 5/326](https://shamela.ws/book/2170/2415).

| Report | Records | Source sanad IDs | Scratch bundle edges | Independent lines (all) |
| --- | --- | --- | --- | --- |
| 38 | 308805, 308806 | 316144–316148 | 1,844 → 1,841 | 11 → 11 |
| 1237 | 308855 | 316308, 316309 | 454 → 452 | 6 → 6 |

The simulations give the same cut vertices and common links in each report.
The exact position and neighbor receipts are in
`out/identity/link_review_differences.jsonl`. The bundle receipts are in
`out/identity/link_review_impact.jsonl`.

### Unresolved link sample cases

The refreshed sample verifies 198 of 200 links. The link to r54079 above is
the confirmed error. Muʿādh b. Muslim (r31791) remains unconfirmed because
the four corpus occurrences have different named neighbors from the teacher
and student in Ibn Abī Ḥātim's entry. Saʿd b. Masʿūd al-Qaysī (r17738), an
unconfirmed link in the earlier sample, shares a nickname and one teacher.
The corpus main name is Saʿd b. ʿAtīq, and the students leave the identity open.
[Saʿd b. Masʿūd](https://shamela.ws/book/2170/1678),
[Muʿādh b. Muslim](https://shamela.ws/book/2170/3495).

### Apparent omissions

Of PR 19's 4,930 missing-name flags, 107 align to the same person after
the parser and alignment corrections. The remaining 4,823 are other or
open. The rerun found no name that could be verified as missing across
all stored routes for the matched record. It found no PR 19 missing-name
flag attributable to a written Tuḥfa route switch. For an example of a
switch in the corpus source, Tirmidhī record 15832 writes one route via
Sahl b. Yūsuf and, after «ح», another via Khālid b. al-Ḥārith. The revised
comparison pairs Sahl with the first route. [*Tuḥfa* 393](https://shamela.ws/book/11385/539).

Three early candidates illustrate two checks on the comparison. In Bukhārī
1869, ʿAbd Allāh b. Yūsuf is the first encoded narrator. Ādam is likewise the
first encoded narrator in Bukhārī 6762. The comparison now removes the compiler
and collection transmitter only when those IDs appear at the beginning of
the stored chain. In Bukhārī 7030, the encoded route already has Ibn Sīrīn
between Mahdī b. Maymūn and Maʿbad b. Sīrīn. A position aligned to a gap calls
for checking all of the record's encoded routes before counting an omission.
[*Tuḥfa* 6918](https://shamela.ws/book/11385/10002),
[*Tuḥfa* 9551](https://shamela.ws/book/11385/13495),
[*Tuḥfa* 4304](https://shamela.ws/book/11385/6130).

The Tuḥfa rerun found 690 different names among settled identities on mapped
routes and recalculated 358 bundles in scratch. The 180-item mapping check
found 27 wrong maps, so the generated differences still need source review before
adoption. The full receipts are in `out/identity_audit/classical_differences.jsonl`.
The scratch simulation changed the edges of 332 reports, independent-line
counts in 16, cut vertices in 12 and common links in 14.

### Target records without encoded routes

The target ledger covers 300 records. In Ibn Saʿd record 529196,
the printed Ibn ʿAwn is ʿAbd Allāh b. ʿAwn b. Arṭabān (r4997). His biography
names Ḥammād b. Zayd among his students and Muḥammad b. Sīrīn among his
teachers. The two neighboring names distinguish him from r4996, the other
ʿAbd Allāh b. ʿAwn. This identity can anchor future encoding of the route.
[*Tahdhīb*, 15/396](https://shamela.ws/book/3722/7881).

In Ibn Abī Shayba record 257455, the rebuilt decoder marked Abū al-Aḥwaṣ as
r5850 (ʿAmmār b. Ruzayq) at high confidence. Ibn Abī Shayba's teacher list gives
Salām b. Sulaym (r3457). Salām's biography gives the same kunya and names
Manṣūr b. al-Muʿtamir, the next narrator. Al-Mizzī reports that ʿAmmār died
around 159 AH, near the compiler's birth. The example is evidence of an
incorrect high-confidence supplemental link. [Compiler's teachers](https://shamela.ws/book/3722/8030),
[Salām's teachers](https://shamela.ws/book/3722/6057),
[ʿAmmār's biography](https://shamela.ws/book/3722/10838).

| Source record without an encoded route | Written span | High-confidence output | Cited reading |
| --- | --- | --- | --- |
| Ibn Abī Shayba 17005 (245222) | «عَنْ هِشَامِ بْنِ عُرْوَةَ، أَنّ أَبَاهُ» | r44305, whose catalog name is «أَبَاهُ» | Hishām's father is ʿUrwa b. al-Zubayr (r5594). The name of his father is explicit in the preceding span. [Jarḥ, 6/395](https://shamela.ws/book/2170/2899) |
| Al-Faḍl b. Dukayn, *Faḍāʾil al-ṣalāh* 191 (672527) | «أَبُو إِسْرَائِيلَ، عَنْ فُضَيْلِ بْنِ عَمْرٍو» | Yūnus b. Abī Isḥāq (r8600) | Abū Isrāʾīl al-Mulāʾī (r1016). Al-Mizzī lists Fuḍayl b. ʿAmr among his teachers and al-Faḍl b. Dukayn among his students. [Tahdhīb, 3/77](https://shamela.ws/book/3722/1092) |
| Ibn al-Mundhir, *Tafsīr* 10 (489282) | «مُحَمَّدُ بْنُ رَافِعٍ … زَيْدُ بْنُ حَبَّابٍ … رَجَاءُ بْنُ أَبِي سَلَمَةَ» | Short-name row r17417, Zayd b. Ḥubāb | Zayd b. al-Ḥubāb b. al-Rayyān (r3124), whose teacher list includes Rajāʾ. The abbreviated row is a candidate duplicate. [Tahdhīb, 10/40](https://shamela.ws/book/3722/4813) |

The review after scoring also corrected two identities in the blind ledger.
In record 638756, Ṣāliḥ b. Aḥmad b. ʿAbd Allāh's «أبي» refers to his father
al-ʿIjlī. In record 707266, Ibn Abī Isrāʾīl al-Marwazī is the Isḥāq who
narrates from Ḥammād b. Zayd. The report gives the frozen and corrected
scores. [Tahdhīb, 1/453](https://shamela.ws/book/3722/412),
[Jarḥ, 2/210](https://shamela.ws/book/2170/615),
[Target results](identity.md#d199-target-gold).
