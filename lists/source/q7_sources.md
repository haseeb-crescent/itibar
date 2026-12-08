# Q7 sources: wording vs meaning attributions

*Written by the collection pass for Q7 and the gold cases (3b round 2, DECISIONS D183). The working folder it names (`q7/`: page cache, search outputs, builders) was scratch and is not in the repository; the quotes are in `lists/source/q7_attributions.jsonl` and `lists/source/wording2_gold_quotes.jsonl`, each checked to be a substring of its fetched page, and the lists built from them in `lists/q7.yaml`.*

All Arabic below is sliced from the fetched page text, not typed. This includes titles and the short fragments inside notes. Page ids are Shamela page ids (`https://shamela.ws/book/{book_id}/{page_id}`). Printed pages come from the citation Shamela returns.

## Method

- Shamela MCP is called through `itibar.lists._rpc` (shamela_find, shamela_find_scoped, shamela_open_many). Calls are throttled to 1.2 s and cached to disk (`q7/cache/`). The builders are `q7/work/attr.py` (attributions.json), `q7/work/gold.py` (gold_quotes.json) and `q7/work/src.py` (this file); fetched pages are in `q7/pages_*.jsonl`.
- Quotes: diacritics are stripped only to locate the start and end of a sentence. The quote is then sliced from the original page string and checked to be a substring of it. Every quote is at most 200 diacritic-free characters. Long isnads are cut, but the person who makes the statement is kept.
- `kind`: **practice** means a report of how the narrator actually transmitted (e.g. "he used to narrate by meaning", "he reproduced the lahn", "or as the Messenger said"). **opinion** means a statement of what is allowed or preferred.
- `generation` comes from `tabaka` in `data/parquet/rawis.parquet`: tabaka 1 is a companion, 2-5 a successor, 6 and above later. Ibn Ḥajar's 6th ṭabaqa, contemporaries of the minor successors who did not meet a companion, therefore counts as "later" (e.g. Ibrāhīm b. Maysara, Ibn Ṭāwūs, Jaʿfar al-Ṣādiq, ʿAbd al-Karīm al-Jazarī). The unidentified "Yazīd b. Abī ʿUmar" is set to "later" by hand.
- `conflict` is true for every entry of a narrator who appears on both sides.
- Rawi ids: a bare name ("al-Ḥasan", "Ibrāhīm", "Sufyān", "Abū Umāma", "Yaḥyā b. Saʿīd", "Abū Zurʿa") is resolved only when the reporter in the chain or a parallel version settles it. The basis is stated in each entry's `note`. One name could not be matched and is left null with candidates (see Unsettled).
- Biographical works: for each work, a narrator gets the statement from his own entry. When his own entry has none, he gets the first entry in that work that names him in the same statement, mostly Ibn ʿAwn's list of six. al-Kifāya, al-Muḥaddith al-fāṣil and Jāmiʿ bayān are chapters of reports, so every report there is its own entry.

## Books read

| book_id | title (from Shamela citation) | pages fetched / used |
|---|---|---|
| 13055 | الكفاية في علم الرواية للخطيب البغدادي | 595-775 read in full (181 pages): the wording chapter 601-611, its sub-chapters 612-715, the argument chapter 716-721, the meaning chapter 722-759, and the next chapter heading 760 |
| 13059 | المحدث الفاصل ت عجاج | 740-830 read in full; the meaning chapter 765-781, the wording chapter 782-789, word order 790-800, lahn 743-755, caution 818-829; plus 469, 474, 534 from searches |
| 22367 | جامع بيان العلم وفضله | 360-400 read in full; chapter 371-396 |
| 146 | الطبقات الكبرى | pages used: 2115 (٥/ ٣٣٠), 2926 (٧/ ١٨٦), 3397 (٨/ ٤١), 3580 (٨/ ٢٢٤), 4053 (٩/ ١٥٩), 4087 (٩/ ١٩٣), 4351 (٩/ ٤٥٧)  |
| 3722 | تهذيب الكمال في أسماء الرجال | pages used: 1385 (٣/ ٣٧٠), 2786 (٦/ ١٢١), 4396 (٩/ ١٥٥), 5712 (١١/ ٣٩١), 12320 (٢٣/ ٤٣٢), 13443 (٢٥/ ٣٤٩)  |
| 10906 | سير أعلام النبلاء | pages used: 1920 (١/ ٤٩٤), 3287 (٤/ ١٣٤), 3712 (٤/ ٥٥٩), 3736 (٤/ ٥٨٣), 3761 (٤/ ٦٠٨), 3828 (٥/ ٥٦), 4074 (٥/ ٣٠٢), 4373 (٦/ ١٢٣), 4920 (٧/ ٢٥٦), 5350 (٨/ ٢٢٤), 5847 (٩/ ١٨١), 6583 (١٠/ ٣٣٤)  |
| 3310 | تهذيب التهذيب | pages used: 780 (٢/ ٢٦٥), 1635 (٤/ ١٨٠), 3610 (٨/ ٣٣٤), 3960 (٩/ ٢١٥), 4844 (١١/ ٦١), 4914 (١١/ ١٣١), 5096 (١١/ ٣١٣)  |
| 2170 | الجرح والتعديل - ابن أبي حاتم | pages used: - no attribution used; see Unsettled (2170/70, 2170/435) |
| 736 | تاريخ بغداد | pages used: 5472 (١٠/ ٤٨)  |

Biographical works were searched with `shamela_find_scoped` over the eight books (3722, 10906, 3310, 146, 2170, 736, 13059, 22367). The searches used the phrases of the al-Kifāya reports and generic phrases: "on its letters", "by the meanings", "by meaning", "as he heard it", "conveys the wording", "the meaning is one", "or as he said". Each hit page was fetched and grepped. The output is in `q7/g1.txt` to `q7/g8.txt`. g8 covers the remaining al-Kifāya reports (Zayd b. Arqam, ʿUmar, ʿAbd Allāh b. ʿUbayd b. ʿUmayr, al-Dhuhlī, Ziyād b. Khaythama, Aḥmad, ʿĀʾisha, Abū Zurʿa, Mālik, Ibn ʿUyayna).

## al-Kifāya (13055): the two chapters

- **Wording chapter**: page **601** (ص ١٧١): "بَابُ مَا جَاءَ فِي رِوَايَةِ الْحَدِيثِ عَلَى اللَّفْظِ , وَمَنْ رَأَى ذَلِكَ وَاجِبًا". It covers pages 601-611. Al-Khaṭīb's introduction to the views is on 599-600.
- **Meaning chapter**: page **722** (ص ٢٠٣): "بَابُ ذِكْرِ مَنْ كَانَ يَذْهَبُ إِلَى إِجَازَةِ الرِّوَايَةِ عَلَى الْمَعْنَى مِنَ السَّلَفِ , وَسِيَاقِ بَعْضِ أَخْبَارِهِمْ فِي ذَلِكَ". It covers pages 722-759. The next chapter starts at 760: "بَابُ مَا جَاءَ فِي إِرْسَالِ الرَّاوِي لِلْحَدِيثِ وَإِذَا سُئِلَ بَعْدَ ذَلِكَ عَنْ إِسْنَادِهِ ...".

Sub-chapters of the wording topic between the two chapters (page id, printed page, title):

- 612 (ص ١٧٣): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ لَمْ يُجِزْ إِبْدَالَ كَلِمَةٍ بِكَلِمَةٍ"
- 619 (ص ١٧٥): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ لَمْ يُجِزْ تَقْدِيمَ كَلِمَةٍ عَلَى كَلِمَةٍ"
- 627 (ص ١٧٧): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ لَمْ يُجِزْ زِيَادَةَ حَرْفٍ وَاحِدٍ وَلَا حَذْفَهُ , وَإِنْ كَانَ لَا يُغَيِّرُ الْمَعْنَى"
- 631 (ص ١٧٨): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ لَمْ يُجِزْ إِبْدَالَ حَرْفٍ بِحَرْفٍ , وَإِنْ كَانَتْ صُورَتُهُمَا وَاحِدَةً"
- 636 (ص ١٧٩): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ لَمْ يُجِزْ تَقْدِيمَ حَرْفٍ عَلَى حَرْفٍ"
- 639 (ص ١٨٠): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ كَانَ لَا يَرَى تَخْفِيفَ حَرْفٍ ثَقِيلٍ وَلَا تَثْقِيلَ حَرْفٍ خَفِيفٍ , وَإِنْ كَانَ الْمَعْنَى فِيهِمَا وَاحِدًا"
- 642 (ص ١٨١): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ كَانَ لَا يَرَى رَفْعَ حَرْفٍ مَنْصُوبٍ , وَلَا نَصْبَ حَرْفٍ مَرْفُوعٍ أَوْ مَجْرُورٍ , وَإِنْ كَانَ مَعْنَاهُمَا سَوَاءً"
- 646 (ص ١٨٢): "بَابٌ فِي اتِّبَاعِ الْمُحَدِّثِ عَلَى لَفْظِهِ وَإِنْ خَالَفَ , اللُّغَةَ الْفَصِيحَةَ"
- 656 (ص ١٨٥): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ كَانَ لَا يَرَى تَغْيِيرَ اللَّحْنِ فِي الْحَدِيثِ"
- 670 (ص ١٨٨): "بَابُ ذِكْرِ الْحِكَايَةِ عَمَّنْ قَالَ: يَجِبُ أَدَاءُ حَدِيثِ رَسُولِ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَّ عَلَى لَفْظِهِ , وَيَجُوزُ رِوَايَةُ غَيْرِهِ عَلَى الْمَعْنَى"
- 675 (ص ١٨٩): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ أَجَازَ النُّقْصَانَ مِنَ الْحَدِيثِ وَلَمْ يُجِزِ الزِّيَادَةَ فِيهِ"
- 693 (ص ١٩٤): "بَابُ ذِكْرِ الرِّوَايَةِ عَمَّنْ قَالَ: يَجِبُ تَأْدِيَةُ الْحَدِيثِ عَلَى الصَّوَابِ , وَإِنْ كَانَ الْمُحَدِّثُ قَدْ لَحَنَ فِيهِ , وَتَرَكَ مُوجِبَ الْإِعْرَابِ"
- 716 (ص ١٩٨): "بَابُ ذِكْرِ الْحُجَّةِ فِي إِجَازَةِ رِوَايَةِ الْحَدِيثِ عَلَى الْمَعْنَى"
- 688 has no heading of its own; it covers splitting one matn ("تَقْطِيعِ") within chapter 675.

### Wording chapter, page by page (601-611)

- 601: chapter heading
- 602: ʿAbd Allāh b. ʿUmar (wording, practice)
- 603: ʿAbd Allāh b. ʿUmar (wording, practice)
- 604: Zayd b. Arqam (wording, practice)
- 605: not counted: an unnamed companion ("قِيلَ لِرَجُلٍ مِنْ أَصْحَابِ رَسُولِ اللَّهِ") avoids narrating for fear of adding or omitting
- 606: Abū Umāma al-Bāhilī (Ṣudayy b. ʿAjlān) (wording, practice)
- 607: Abū Umāma al-Bāhilī (Ṣudayy b. ʿAjlān) (wording, practice)
- 608: not counted: a prophetic hadith (Abū Umāma, from the Prophet) on narrating as heard; not a statement about the companion's own practice
- 609: ʿUmar b. al-Khaṭṭāb (wording, opinion)
- 610: not counted: the prophetic hadith "نَضَّرَ اللَّهُ امْرَأً" (Ibn Masʿūd)
- 611: not counted: a variant of the same prophetic hadith, plus al-Khaṭīb's transition to the meaning chapter

### Meaning chapter, page by page (722-759)

- 722: chapter heading
- 723: Wāthila b. al-Asqaʿ (meaning, practice)
- 724: Wāthila b. al-Asqaʿ (meaning, practice)
- 725: Abū Saʿīd al-Khudrī (meaning, practice)
- 726: ʿĀʾisha (meaning, opinion)
- 727: ʿAbd Allāh b. Masʿūd (meaning, practice)
- 728: Abū al-Dardāʾ ʿUwaymir (meaning, practice)
- 729: Abū al-Dardāʾ ʿUwaymir (meaning, practice)
- 730: Anas b. Mālik (meaning, practice)
- 731: not counted: Ibn Sīrīn's observation "كُنْتُ أَسْمَعُ الْحَدِيثَ مِنْ عَشَرَةٍ الْمَعْنَى وَاحِدٌ وَاللَّفْظُ مُخْتَلِفٌ". It describes his teachers, not his own practice, and he is otherwise on the wording side. The same observation is in MF 13059/771, Ibn Saʿd 146/4087 and JB 22367/381.
- 732: Ibrāhīm b. Maysara (wording, practice); ʿAmr b. Dīnār al-Makkī (meaning, practice)
- 733: Ibrāhīm al-Nakhaʿī (meaning, practice); Muḥammad b. Sīrīn (wording, practice); Rajāʾ b. Ḥaywa (wording, practice); al-Qāsim b. Muḥammad b. Abī Bakr (wording, practice); al-Ḥasan al-Baṣrī (meaning, practice); ʿĀmir al-Shaʿbī (meaning, practice)
- 734: Ibrāhīm al-Nakhaʿī (meaning, practice); Muḥammad b. Sīrīn (wording, opinion); al-Ḥasan al-Baṣrī (meaning, practice); ʿĀmir al-Shaʿbī (meaning, practice)
- 735: Ibrāhīm b. Maysara (wording, practice); ʿAbd Allāh b. Abī Najīḥ (meaning, practice); ʿAbd Allāh b. Ṭāwūs (wording, practice); ʿAmr b. Dīnār al-Makkī (meaning, practice)
- 736: al-Ḥasan al-Baṣrī (meaning, practice)
- 737: al-Ḥasan al-Baṣrī (meaning, opinion); al-Ḥasan al-Baṣrī (meaning, practice)
- 738: al-Ḥasan al-Baṣrī (meaning, opinion)
- 739: al-Ḥasan al-Baṣrī (meaning, opinion)
- 740: al-Ḥasan al-Baṣrī (meaning, opinion)
- 741: al-Ḥasan al-Baṣrī (meaning, opinion)
- 742: al-Ḥasan al-Baṣrī (meaning, opinion)
- 743: al-Ḥasan al-Baṣrī (meaning, opinion)
- 744: al-Ḥasan al-Baṣrī (meaning, opinion)
- 745: al-Ḥasan al-Baṣrī (meaning, opinion)
- 746: ʿAmr b. Murra al-Murādī (meaning, practice)
- 747: Jaʿfar b. Muḥammad al-Ṣādiq (meaning, practice)
- 748: Sufyān al-Thawrī (meaning, practice)
- 749: Sufyān al-Thawrī (meaning, practice)
- 750: Mujāhid b. Jabr (meaning, opinion); Sufyān al-Thawrī (meaning, practice)
- 751: Sufyān al-Thawrī (meaning, practice)
- 752: Sufyān al-Thawrī (meaning, practice)
- 753: Mālik b. Anas (meaning, practice)
- 754: Sufyān b. ʿUyayna (meaning, practice)
- 755: Ismāʿīl b. ʿUlayya (wording, practice); Wuhayb b. Khālid (wording, practice); Yazīd b. Zurayʿ (wording, practice); ʿAbd al-Wārith b. Saʿīd (wording, practice); Ḥammād b. Zayd (meaning, practice)
- 756: Yaḥyā b. Saʿīd al-Qaṭṭān (meaning, opinion)
- 757: Yaḥyā b. Saʿīd al-Qaṭṭān (meaning, opinion)
- 758: Muḥammad b. Muṣʿab al-Qarqasānī (meaning, opinion)
- 759: Abū Zurʿa al-Rāzī (ʿUbayd Allāh b. ʿAbd al-Karīm) (meaning, opinion)

### Sub-chapters 612-721: what was taken and what was left

Taken: only explicit statements about a named narrator's wording or meaning practice or opinion. These are pages 613, 614, 621, 622, 629, 632, 633, 634, 638, 657-663, 671-674, 679, 692, 694 and 695 (see attributions.json). Left out:
- Hadith examples where the variant is shown but nobody's practice is described: 615-618, 620, 623-626 (ʿĀṣim's "I do not know which he began with"), 628, 635, 637 (Abū Zurʿa b. ʿAmr: Abū Hurayra could have said the other word), 640 ("Ḥammād" heard a word from two men, one light and one doubled; which Ḥammād is not resolved), 641 (Abū ʿUbayd unsure of a doubling), 643-645, 647-655 (dialect forms kept from the source).
- 630: al-Aʿmash on unnamed earlier people who would not add a single letter ("كَانَ هَذَا الْعِلْمُ عِنْدَ أَقْوَامٍ كَانَ أَحَدُهُمْ لَأَنْ يَخِرَّ مِنَ السَّمَاءِ أَحَبُّ إِلَيْهِ مِنْ أَنْ يَزِيدَ فِيهِ وَاوًا أَوْ أَلِفًا أَوْ دَالًا"). No named narrator.
- 664-669: whether lahn is tolerated. 664 al-Nasāʾī names Ismāʿīl b. Abī Khālid, Sufyān and Mālik as people who made lahn. 666 Aḥmad, asked about lahn in hadith: "no harm"; 667 he changed gross lahn and left light lahn, saying "so the shaykh said". 669 ʿAbdān. These are about lahn, not about wording vs meaning.
- 675-687: abridgement. 676 Mujāhid ("انْقُصْ مِنَ الْحَدِيثِ وَلَا تَزِدْ فِيهِ"), 680-681 al-Khalīl b. Aḥmad, 682 Mālik on abridging prophetic hadith, 683 Abū ʿĀṣim, 686 al-Thawrī abridged for those who had the full text. Only 679 (ʿAbd al-Malik b. ʿUmayr, "not a letter") is taken, because it is about wording.
- 688-691: splitting a matn (Nuʿaym b. Ḥammād's dream, Aḥmad's practice of extracting what he needed). Only 692 (Aḥmad, "narrate as heard and do not change it") is taken.
- 693-715: the duty to correct lahn. Al-Aʿmash, Abū Jaʿfar, al-Shaʿbī, al-Awzāʿī, Ḥammād b. Salama, Hammām, Ibn al-Mubārak, al-Naḍr, Abū ʿUbayd, Ibn Maʿīn, Aḥmad b. Ṣāliḥ, Aḥmad, al-Zaʿfarānī and Ibn ʿUyayna (713). Correcting a grammatical error is not paraphrase, so these are not listed.
- 716-721: al-Khaṭīb's argument for meaning, and prophetic reports with unnamed questioners (718-720).

## al-Muḥaddith al-fāṣil (13059)

- 765 (ص ٥٣٣): "مَنْ قَالَ بِإِصَابَةِ الْمَعْنَى وَلَمْ يَعْتَدَّ بِاللَّفْظِ"
- 782 (ص ٥٣٨): "بَابُ مَنْ قَالَ بِاتِّبَاعِ اللَّفْظِ"
- 790 (ص ٥٤١): "الْقَوْلُ فِي التَّقْدِيمِ وَالتَّأْخِيرِ"
- 743 (ص ٥٢٤): "الْقَوْلُ فِي تَقْوِيمِ اللَّحْنِ بِإِصْلَاحِ الْخَطَأِ"
- 818 (ص ٥٤٩): "بَابُ مَنْ كَانَ يَتَهَيَّبُ الرِّوَايَةَ وَيَتَوَقَّاهَا وَيُكْثِرُ التَّشَكُّكَ"

Used: 762, 766-770, 772, 773, 775, 777-779, 781, 783, 786, 787, 789, 791-793, 796-798, 800, 821, 822. Left out:
- 763-764: al-Rāmahurmuzī's argument over the hadith "فَأَدَّاهَا كَمَا سَمِعَهَا". It names no narrator's practice.
- 771: Ibn Sīrīn's observation (as al-Kifāya 731).
- 774: Ibn ʿAwn's praise of the three (no wording claim).
- 776: Yazīd b. Hārūn corrects the mustamlī from "صَلَاةُ الْغَدَاةِ" to "صَلَاةُ الْفَجْرِ". This could be read as insisting on his own wording, but it is not explicit. Unsettled; not listed.
- 780: a matn example.
- 784: Bashīr b. Nahīk reads his notes back to Abū Hurayra for confirmation. This is checking, not a wording claim.
- 785: al-Shāfiʿī's criterion for an acceptable transmitter (see Unsettled).
- 788: a poem.
- 794: Abū Naḍra on an unnamed group of five or six who varied the order ("إِنْ كَانَ الْخَمْسَةُ، أَوِ السِّتَّةُ").
- 795: Wāthila's rebuke in a shorter form (no attribution line).
- 799: Ibn al-Mubārak: Sufyān taught us to abridge.
- 743-755: the lahn-correction chapter (al-Shaʿbī, al-Awzāʿī, Hammām, Ḥammād b. Salama, Aḥmad, al-Zaʿfarānī). Not about wording vs meaning.

## Jāmiʿ bayān al-ʿilm (22367)

- 371 (١/ ٣٣٩): "بَابُ الْأَمْرِ بِإِصْلَاحِ اللَّحْنِ وَالْخَطَأِ فِي الْحَدِيثِ وَتَتَبُّعِ أَلْفَاظِهِ وَمَعَانِيهِ". It covers pages 371-396; the next chapter is at 397.
- Used: 377-380, 383, 387-390, 392-395. Left out: 372-376 and 391 (correcting lahn: al-Shaʿbī, al-Awzāʿī, Abū Jaʿfar, al-Qāsim, ʿAṭāʾ; at 375 al-Shaʿbī, Abū Jaʿfar, al-Qāsim and ʿAṭāʾ all say "لَا بَلْ أَعْرِبْهُ"), 381-382 (Ibn Sīrīn's observation), 384-386 (384 Abū al-Walīd on correcting the dotting of letters; 385 recovering a forgotten hadith from a companion; 386 Ibn Maʿīn allowing a man to give his hadith in correct Arabic), and 396 (al-Darāwardī's lahn, then Ibn ʿAbd al-Barr's closing verdict for al-Ḥasan, al-Shaʿbī and ʿAṭāʾ on this point).

## Biographical works: coverage of the al-Kifāya names and the six brief names

- **The six brief names.** Ibn ʿAwn's statement is found in Ibn Saʿd (al-Qāsim 146/2926, Rajāʾ 146/4351, Ibn Sīrīn 146/4087, al-Ḥasan 146/4053), Tahdhīb al-kamāl (al-Qāsim 3722/12320, Rajāʾ 3722/4396, Ibn Sīrīn 3722/13443-13444, al-Ḥasan 3722/2786), Siyar (Rajāʾ 10906/3712, Ibn Sīrīn 10906/3761 and 3764, al-Ḥasan 10906/3736, al-Qāsim 10906/3828) and Tahdhīb al-tahdhīb (al-Qāsim 3310/3610, Ibn Sīrīn 3310/3960, al-Ḥasan 3310/780).
- **al-Shaʿbī and al-Nakhaʿī** appear in biographical works only inside Ibn ʿAwn's lists, in other men's entries (TK 3722/2786, 3722/4396, 3722/12320; Siyar 10906/3712, 3764, 3828; TT 3310/780). Their own entries in TK, Siyar, TT and Ibn Saʿd returned no hit for these phrases. Tahdhīb al-tahdhīb quotes only the wording half of the list in al-Qāsim's entry, so it gives no TT entry for al-Nakhaʿī.
- **Other al-Kifāya names found in biographical works.** ʿAmr b. Dīnār (IS 146/3397; Siyar 10906/4074, 4373), Ibrāhīm b. Maysara (Siyar 10906/4373), Abū Maʿmar (IS 146/3580; Siyar 10906/3287), Anas (IS 146/2115 and 3914; TK 3722/1385), Ibn Masʿūd (Siyar 10906/1920), the four ḥuffāẓ (Siyar 10906/5350), Yaḥyā al-Qaṭṭān (Siyar 10906/5847), al-Thawrī (Siyar 10906/4920).
- **Searched with no biographical hit** (the phrase occurs only in al-Kifāya, al-Muḥaddith al-fāṣil or Jāmiʿ bayān): Ibn ʿUmar, Zayd b. Arqam, Abū Umāma, ʿUmar, ʿAbd Allāh b. ʿUbayd b. ʿUmayr, Mālik, Ibn ʿUyayna, al-Dhuhlī, Ziyād b. Khaythama, Nāfiʿ, ʿAbd al-Malik b. ʿUmayr, Aḥmad, Wāthila, Abū Saʿīd, ʿĀʾisha, Abū al-Dardāʾ, Ibn Abī Najīḥ, Ibn Ṭāwūs, ʿAmr b. Murra, Jaʿfar, Mujāhid, Ḥammād b. Zayd, Muḥammad b. Muṣʿab, Abū Zurʿa, Ṭāwūs, ʿAbd al-Karīm al-Jazarī.
- **New names from the biographical works, described the same way:** Sulaymān b. Ḥarb (meaning: TB 736/5472, al-Khaṭīb's own remark, then TK 3722/5712, TT 3310/1635, Siyar 10906/6583), Hushaym (meaning: TT 3310/4844, al-Ḥarbī), Wakīʿ (meaning, hedged: TT 3310/4914, Muḥammad b. Naṣr al-Marwazī) and Yazīd b. Ibrāhīm al-Tustarī (wording practice: TT 3310/5096). From al-Muḥaddith al-fāṣil and Jāmiʿ bayān: Ibn ʿAbbās (MF 781), ʿAbd Allāh b. ʿAmr (MF 783), Ṭāwūs (MF 786), ʿAbd al-Karīm al-Jazarī (MF 800), Abū al-Ḍuḥā (JB 393).
- al-Jarḥ wa-l-taʿdīl (2170) gave only the Ibn ʿUyayna "ʿalā wajhihi" line and al-Shāfiʿī's criterion (both under Unsettled).

## Conflicts

- **Sufyān b. ʿUyayna** (rawi 3443): wording 13055/629, 13055/638; meaning 13055/754
- **Mālik b. Anas** (rawi 6659): wording 13055/632, 13055/633, 13055/671, 13055/672, 13055/673, 13055/674, 22367/392; meaning 13055/753
- For Mālik, the wording side is his stated opinion for prophetic hadith (671-674, JB 392) and his care over particles (632-633). The meaning side is Ibn Bukayr's report that his wording varied between morning and evening (753). For Ibn ʿUyayna, the wording side is him keeping his teachers' exact forms (629, 638). The meaning side is ʿAlī b. Khashram's report that he repeated hadiths in other words (754).
- Not flagged: Ibn Sīrīn. His observation that he heard one meaning in ten wordings (731) is not his own practice. He is otherwise consistently on the wording side.

## Unsettled / not listed

- **"يَزِيدُ بْنُ أَبِي عُمَرَ"** (al-Kifāya 662, from ʿAffān and Abū al-Walīd). No rawi of this name. Candidate: Yazīd b. Ibrāhīm al-Tustarī (8387). The same Abū al-Walīd report is in his Tahdhīb al-tahdhīb entry, 3310/5095-5096: "كان يحدث عن الحسن فيغرب" / "ويحدثنا عن ابن سيرين فيلحن". Left null.
- **Ibn ʿUyayna on the Ḥijāzīs.** "كَانَ محدثو الحجاز: ابْن شهاب، ويحيى بْن سَعِيد، وابْن جُرَيْج، يجيئون بالحديث على وجهه" names al-Zuhrī (7272), Yaḥyā b. Saʿīd al-Anṣārī (8272) and Ibn Jurayj (5223). It is in TK 3722/16904, JT 2170/70, TB 736/9038 and TT 3310/5006. "ʿAlā wajhihi" means "properly / as it is", not explicitly verbatim, so it is not listed.
- **Qatāda**: "أجدر أن يؤدي الحديث كما سمعه" (Bakr al-Muzanī; TK 3722/12395, TT 3310/3629, MF 13059/469). This praises his memory rather than describing a wording practice. Not listed.
- **al-Shāfiʿī's criterion**: "وَيَكُونُ مِمَّنْ يُؤَدِّي الْحَدِيثَ بِحُرُوفِهِ كَمَا سَمِعَهُ، لَا يُحَدِّثُ بِهِ عَلَى الْمَعْنَى" (MF 785; also JT 2170/435, TK 3722/123, MF 474). It is a condition for an acceptable transmitter who is not expert in what alters meaning, not a description of a narrator. Not listed.
- **al-Aʿmash, al-Shaʿbī, Abū Jaʿfar, al-Qāsim, ʿAṭāʾ, al-Awzāʿī, Ibn al-Mubārak and others on correcting lahn** (al-Kifāya 693-715, MF 743-755, JB 372-376/391) are not listed: correcting grammar is not paraphrase. Note that al-Qāsim and al-Shaʿbī are both reported as saying "correct it" (JB 375).
- **Andalusian jurist, Siyar 10906/9200 (14/495)**: "يَنْقُلُ بِالمَعْنَى". A 4th-century figure, outside "early narrators". Not looked up or listed.
- **Wāṣil b. ʿAṭāʾ**, Siyar 10906/4237: about Qurʾān recitation by meaning, not hadith. Not listed.
- **Abū Naḍra's unnamed group** (MF 794), the unnamed companion (al-Kifāya 605) and al-Aʿmash's unnamed earlier people (al-Kifāya 630) have no named narrator.
- **Yazīd b. Hārūn** (MF 776): see above.
- **Abū Maʿmar**: Jāmiʿ bayān 393 calls him "عَبْدُ اللَّهِ بْنُ صَخْرٍ الْأَزْدِيُّ". The rawi table and the chain (al-Aʿmash ← ʿUmāra ← Abū Maʿmar) give ʿAbd Allāh b. Sakhbara (4824).
- Abū Umāma (3929, al-Bāhilī), Yaḥyā b. Saʿīd (8271, al-Qaṭṭān), Abū Zurʿa (5401, al-Rāzī), "Ibrāhīm" (902, al-Nakhaʿī), "Sufyān" (3443 Ibn ʿUyayna for al-Ḥumaydī's and Abū Maʿmar al-Hudhalī's reports, 3436 al-Thawrī for al-Firyābī's and Zayd b. al-Ḥubāb's) and ʿAmr b. Murra (6197, not the companion 6196) are resolved from the chain. The basis is in each entry's note.

## Counts

- Entries: 209. Wording 95 (practice 79, opinion 16); meaning 114 (practice 83, opinion 31).
- By book: 13055: 92, 13059: 44, 22367: 29, 10906: 18, 3310: 9, 146: 8, 3722: 8, 736: 1
