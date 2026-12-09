# Reading an ʿilal case: the label contract

This is the contract for labelling the critics' case files (docs/prompts/ilal.md, step 2; DECISIONS D187-D189).
Every labeller follows it: Claude in one pass, Codex in another, from this same text. A fresh Claude session then
compares the two and adjudicates. The fixed values live in `config/ilal.yaml` (`enums`, `verdict_words`); the
gate (`python -m itibar.ilal.labels check`) rejects any row that breaks a rule below.

## 1. What a case is

The books of ʿilal record a critic's answer to a question about one hadith. Ibn al-Ṣalāḥ defines the ʿilla as a
hidden cause that damages a hadith whose surface looks sound; it is found by gathering the routes of the hadith and
noticing where a narrator stands alone or where others contradict him, with indicators that let the critic decide.
A case almost always turns on a **pivot** (madār): a narrator whose students disagree about how he narrated the
hadith. Each way of narrating it is a **version**. The critic then says which version is right, or that both may
be, or that he cannot tell, or he says nothing.

The four works:

| work | id prefix | who asks | who answers |
|---|---|---|---|
| Ibn Abī Ḥātim, ʿIlal al-ḥadīth | `iah:` | Ibn Abī Ḥātim («سألت أبي», «سألت أبا زرعة») | his father Abū Ḥātim («أبي»), Abū Zurʿa, sometimes both, separately or together («قالا») |
| al-Tirmidhī, al-ʿIlal al-kabīr | `tk:` | al-Tirmidhī («سألت محمدا») | al-Bukhārī («محمد»), sometimes al-Dārimī («عبد الله بن عبد الرحمن») or Abū Zurʿa; sometimes al-Tirmidhī himself |
| al-Dāraquṭnī, al-ʿIlal al-wārida | `dq:` | unnamed (al-Barqānī): «وسئل عن حديث …» | al-Dāraquṭnī («فقال: يرويه فلان، واختلف عنه …») |
| al-Dāraquṭnī, al-Tatabbuʿ | `dt:` | nobody: al-Dāraquṭnī lists reports in the two Ṣaḥīḥs | al-Dāraquṭnī («قال أبو الحسن», or no formula) |

In the Tatabbuʿ the version in the Ṣaḥīḥ is one of the versions: mark it with `in_sahih: true` (§3.4).

## 2. The rules

1. **Only the case.** Read only the case text you are given. Do not use what you know about the hadith, its
   narrators, the books that record it or what other critics said. Do not look anything up. If the case does not
   say it, it is not in the label.
2. **Quote exactly.** Every field that names something (a person, a phrase of the hadith, a verdict word, a reason)
   is a quote: a span copied from the case text, as short as will identify the thing (a name as the case gives it,
   «قَبِيصةُ», not the sentence around it; without a joined «و» or «ف»: «مَنْصُورٌ» from «وَمَنْصُورٌ»). Copy the letters as they stand. The gate looks a quote up in the case:
   it forgives vowel marks, shadda, hamza seats on alef, ة/ه, ى/ي, punctuation and the editors' footnote numbers
   «(٥)» and page marks «⦗٢٣⦘», but not a different letter or word. A quote that is not in the case rejects the
   whole row.
3. **Record, do not judge.** Label what the critic says, not whether he is right. Never add a verdict the case
   does not state. Keep the speakers apart: a verdict stated by someone other than the answerer (a critic the
   answerer quotes, such as «قال البخاري …» in the Tatabbuʿ or «قال علي بن المديني …» inside al-Dāraquṭnī's answer,
   or the asker's own remark) is recorded with `by` set to that person. When you cannot tell where a quotation ends,
   give the verdict to the answerer and list the field in `unsure`. Ignore an extra chain the copyist or editor
   appends («وحدثناه فلان … مثله») unless the critic argues from it.
4. **Uncertainty is allowed.** When a field could fairly be read two ways, pick the more literal reading and list
   the field in `unsure`. When the text is garbled or cut, say so in `note`.
5. **English** only in `gloss` and `note`, briefly.

## 3. The fields

One JSON object per case, on one line. Keys not listed here are not allowed. `null` where a field does not apply,
`[]` for an empty list.

```json
{"case_id": "iah:0002", "source_sha": "…", "kind": "case",
 "asker": {"who": "ibn_abi_hatim", "quote": "وسألتُ أَبَا زُرْعَةَ"},
 "answerers": [{"who": "abu_zura", "quote": "قَالَ أَبُو زُرْعَةَ"}],
 "hadith": {"companion": "…", "opening": "…", "gloss": "…", "topic": "purity"},
 "disputes": [{"id": "d1", "pivot": "…", "pivot_basis": "implied", "within": null, "versions": [ … ]}],
 "verdicts": [ … ],
 "unsure": [], "note": null}
```

### 3.1 `kind`

- `case`: a question or remark about a hadith (its chain or its text). Most entries.
- `listing`: an entry that only records a hadith (in the Tatabbuʿ, that one of the two Ṣaḥīḥs recorded it, or
  recorded it alone), with no disagreement and no judgment in it. Fill `hadith`; `disputes` and `verdicts` are
  empty. If the entry also says a carrier was alone or contradicted, it is a `case`, not a listing.
- `rijal`: only about a narrator (his name, his reliability, whom he heard), with no hadith at issue. Fill
  `asker`, `answerers` and `note`; leave `hadith` null and the lists empty.
- `other`: not an ʿilal entry (a fragment, an editor's insertion, a chapter's preface). Explain in `note`.

### 3.2 `asker` and `answerers`

`who` is one of `abu_hatim`, `abu_zura`, `bukhari`, `tirmidhi`, `darimi`, `daraqutni`, `ibn_abi_hatim`,
`ali_ibn_al_madini`, `ahmad`, `other`, `unnamed`, `none`. `quote` is the words that show him asking or answering
(«سألت أبي», «قَالَ أَبُو زُرْعَةَ», «فقال», «قَالَ مُحَمَّدٌ»). In al-Dāraquṭnī's ʿIlal the asker is `unnamed` with
the quote «وسئل», and the answerer is `daraqutni` with the quote «فقال» (or «قال»). In the Tatabbuʿ the asker is
`none` with quote null, and the answerer is `daraqutni`, quoting «قال أبو الحسن» or «قلت» where the text has it and
null where it does not (the whole entry is his). In al-Tirmidhī's ʿIlal a «فقال» or «قال» with no subject after
«سألت محمدا» is al-Bukhārī; «قال أبو عيسى» is al-Tirmidhī himself. When both Abū Ḥātim and Abū Zurʿa answer
together («قالا»), list both, each with the quote «قالا». List every answerer whose words in the case give a
verdict or a reason, including a critic the answerer quotes («قال البخاري», «قال علي»).

### 3.3 `hadith`

- `companion`: the companion the report goes back to, quoted (the last name before the Prophet in the asked chain,
  or the companion the dispute is about). null if the case names none.
- `opening`: the first words of the hadith's text as the case quotes them («إِنَّ الصَّعِيدَ كَافِيكَ»), or the
  case's own description of it when it gives no text («فِي التيمُّم», «حديث الوضوء», «قصة الولد للفراش»). At most
  about twelve words. null if the case gives neither.
- `gloss`: what the hadith says, in at most fifteen English words.
- `topic`: one of `faith, knowledge, purity, prayer, funerals, zakat, fasting, pilgrimage, marriage, divorce, trade,
  inheritance, manumission, oaths, sacrifice, hunting, penalties, judgment, government, jihad, food, drink, dress,
  manners, medicine, dreams, virtues, supplication, quran, history, eschatology, other`. A chapter heading given
  with the case may help; the hadith itself decides.

### 3.4 `disputes` and their `versions`

A dispute is one disagreement among students of one pivot. Most cases have one. Do not invent a dispute: when the
case sets no two ways of narrating side by side (the critic only grades the hadith, or says it is known only
through one man), `disputes` is empty and the judgment is a verdict on the whole hadith, `whole` or `none` (§3.5).

Every way of narrating the hadith that the case sets beside the others belongs to the dispute, even when its chain
does not run through the pivot: a correction that gives another route altogether («إنما يرويه الزهري، عن عبد الله
بن أبي بكر …» where the pivot is Yaḥyā), or a further route the critic adds («وروى فلان، عن أبيه، عن أبي سلمة …»).
Give such a version the names the case states in `route`, from the first it names, and the form `other`. Make a
second dispute only when the case sets out a second disagreement under another narrator. A disagreement among one
carrier's students is such a dispute, nested in his version: in «رواه ابن وهب عن يونس، والليث، عن الزهري … وقال
غيره عن الليث …» the men who differ are al-Layth's students, so it is `d2` at al-Layth `within` the version al-Layth
carries, not a third version at al-Zuhrī. al-Dāraquṭnī often nests them:
«يرويه الزهري، واختلف عنه؛ فرواه معمر … وخالفه يونس … واختلف عن يونس؛ فرواه ابن وهب … ورواه الليث …». That is
two disputes: `d1` at al-Zuhrī, and `d2` at Yūnus with `"within": "d1/v2"` (inside version v2 of d1). Number the
disputes `d1, d2, …` and the versions inside each `v1, v2, …`, in the order the case gives them.

In al-Dāraquṭnī's ʿIlal an answer often ends with chains he narrates himself («حدثنا فلان، قال: حدثنا …»). They
show versions already set out in the answer: they add no version and no carrier of their own (the men in them are
al-Dāraquṭnī's teachers and their teachers). Quote from them only a version's `wording` when the answer does not
give it.

- `pivot`: the narrator whose students disagree, quoted. `pivot_basis` is `named` when the case says so («يرويه فلان
  واختلف عنه», «اختلف على فلان», «واختلف فيه عن فلان», «اختلفوا على فلان»), quoting that occurrence of the name;
  otherwise `implied`: the narrator from whom the carriers of the versions take the hadith, as the case gives the
  chains. When one version is pinned on a carrier who erred («أخطأ فيه قبيصة») and the correction is given without
  carriers, the pivot is that carrier's teacher in the asked chain. When the versions share no narrator the case
  names, `pivot` is null.
- `within`: null, or `"d1/v2"` for a dispute among the carriers of another dispute's version.
- `versions`: two or more (one is allowed when the case describes only one way and judges it, such as «هذا خطأ»
  with no correction). Each version:

```json
{"id": "v1", "carriers": ["مَعْمَر"], "route": ["سَالِمٍ", "ابْنِ عُمَرَ"], "form": ["raised", "connected"],
 "wording": null, "asked": true, "in_sahih": false}
```

  - `carriers`: the narrators the case says narrate it this way, quoted, each one separately («رواه معمر ويونس»
    gives «معمر», «يونس»). Collective words count when the case uses them as carriers: «أصحاب شعبة الباقون»,
    «جماعة», «الناس», «غيرهما»; when the case names men under a collective («خالفه جماعة، منهم فلان وفلان»), list
    the collective word and each named man. The carrier is the pivot's own student, not a later man who relays him: in
    «وتابعه محمد بن حميد، عن مهران، عن الثوري» with the pivot al-Thawrī, the carrier is «مهران». In a version that
    is the asked chain, the carrier is the pivot's student in that chain. When the case names no student of the
    pivot for a version, the carrier is the man it names nearest the pivot.
    Empty when the case states the version without naming who carries it («إنما هو: …»). List a man once, in the
    version he is said to carry; a man the case names only as agreeing with a carrier («تابعه فلان», «كقول فلان»)
    is a carrier of that version too.
  - `route`: the names above the pivot, in order going up (the pivot's teacher first, the companion last), as the
    case states them for this version. Leave out names the case does not state for this version. Empty when the
    version differs only in form («رفعه», «وقفه»).
  - `form`: one or more of
    - `raised`: it reaches the Prophet ﷺ (marfūʿ);
    - `stopped_companion`: it stops at a companion's own words (mawqūf);
    - `stopped_successor`: it stops at a successor's words (maqṭūʿ);
    - `connected`: the chain is complete (mawṣūl, muttaṣil, «أسنده», «وصله»);
    - `disconnected`: a link is missing: a successor quotes the Prophet directly (mursal, «أرسله»), or the case
      says someone did not hear from the next man (munqaṭiʿ);
    - `extra_narrator`: this version has a narrator the others lack («زاد فيه رجلا», «أدخل بينهما فلانا»);
    - `other`: any other difference: another teacher or companion named, a different name for the same man, a
      different text. Most "different man named" versions are `other` plus whatever else applies.
    Give the forms the case states or plainly shows by the chain it quotes. A version the case quotes as «عن النبي»
    is `raised`, and so is a companion telling what the Prophet did or said («أن النبي …», «كان رسول الله …»).
    A chain with no missing link the case points out is `connected` as well.
  - `wording`: a difference of wording the case states for this version, quoted («زاد ابن أعين: وأحدكم صائم»,
    «ولم يذكروا فيه: في يمينه»). null if none.
  - `asked`: true for the version the question quotes (Ibn Abī Ḥātim's and al-Tirmidhī's «عن حديث رواه …», al-Dāraquṭnī's
    «وسئل عن حديث فلان، عن فلان …»), else false. When the question quotes only what every version shares (the
    companion, a successor above the pivot, the hadith), no version is the asked one. Where no question quotes a
    chain (the Tatabbuʿ; al-Tirmidhī speaking for himself), every version is false.
  - `in_sahih`: true for the version the case says al-Bukhārī or Muslim recorded («أخرج البخاري …», «وأخرج مسلم
    حديث …»), else false. Mostly in the Tatabbuʿ.

### 3.5 `verdicts`

One object per answerer per dispute he judges. Also one for a verdict on the hadith as a whole. When one closing
sentence settles several disputes (it names the version that wins in each), record it on each dispute it settles,
with the same words; when it settles only one, record it there alone.

```json
{"by": "abu_zura", "dispute": "d1", "outcome": "prefer", "preferred": ["v2"], "rejected": ["v1"],
 "words": ["هَذَا خطأٌ", "إِنَّمَا هُوَ"], "confidence": "firm",
 "reasons": [{"class": "precision", "quote": "وقبيصة كثير الخطأ"}],
 "blamed": ["قَبِيصةُ"], "defects": ["name_error"],
 "wording": {"concerns_words": false, "kind": null, "words": []}}
```

- `by`: one of the `who` values.
- `dispute`: the dispute id, or null for a verdict or remark on the hadith as a whole (`whole` or `none`).
- `outcome`:
  - `prefer`: one or more versions are right and the others wrong. `preferred` and `rejected` list version ids.
    A correction («هذا خطأ؛ إنما هو …») is `prefer`: the correction is preferred. «الصحيح …», «المحفوظ …» or «إنما
    هو …» set aside every other version of the dispute: list them all in `rejected`. Leave `rejected` empty only when
    the critic affirms a version without setting the others aside («وهو صحيح من حديث الحكم»).
  - `both`: the critic allows that the pivot narrated it both ways («يحتمل أن يكون عنهما جميعا», «كلاهما صحيح»,
    «جميعا محفوظان»). `preferred` lists the versions he allows.
  - `unresolvable`: the versions the case sets out cannot be ranked (iḍṭirāb: «مضطرب», «اضطرب فيه», «لا يُدرى
    أيهما»). When the critic calls the hadith confused («فيه اضطراب») without setting out versions, it is a
    `whole` verdict with the defect `idtirab`.
  - `reject`: a version is judged wrong and no other is offered (`rejected` lists it, `preferred` is empty). A
    critic who says he does not know a route («لا أعرفه من حديث فلان») rejects it.
  - `whole`: a verdict on the hadith itself, not between versions («هذا حديث منكر», «حديث باطل», «هو حديث
    صحيح», «لا يصح في هذا الباب شيء»). `dispute` null; `preferred` and `rejected` empty.
  - `none`: the critic describes the disagreement, or remarks on the hadith, but says nothing about which version
    is right or what the hadith is worth. This includes an answer that only says how else the hadith is narrated
    («يروى عن فلان مرسلا») with no word of judgment («إنما», «الصحيح» …). With versions set side by side, `dispute`
    is that dispute. With none (a note that a carrier was alone or not followed, «لم يتابع عليه», «تفرد به», «لا
    أعلم أحدا رواه غيره»; or only a word on a narrator's standing, «فلان صدوق»), `dispute` is null and there is no
    dispute. Record the remark under `reasons` (class `number` for a man alone, `precision` for his standing), and
    the carrier in `blamed` only if the critic blames him.
- `words`: the verdict words, quoted: each a short phrase that carries the judgment and its hedge («والصحيح قول
  من قال: عن الزهري، عن سالم», «حديثُ شُعْبة أشبهُ», «هذا خطأ», «لا أدري», «ويشبه أن يكون قول عكرمة أولى
  بالصواب»). Empty only for `none`.
- `confidence`: `firm`, `leaning` or `declines`, from the words:
  - firm: the plain words of judgment: «الصحيح», «الصواب», «المحفوظ», «الثابت», «أصح», «أصحها», «أحسنها», «أثبت»,
    «أصوب», «القول قول فلان», «خطأ», «أخطأ», «غلط», «وهم», «باطل», «منكر», «لا يصح», «ليس بصحيح», «لا يثبت», «غير
    ثابت», «غير محفوظ», «ليس بمحفوظ», «إنما هو», «مضطرب», «فيه اضطراب», «يضطرب», «صحيحان», and the grades of a
    whole hadith: «صحيح», «حسن», «ضعيف», «لم يقو», «لا أصل له», «موضوع», «لا أعرفه»;
  - leaning: a hedge: «أشبه», «الأشبه», «أشبهها», «يشبه أن يكون», «أقرب», «أولى», «أحب إليّ», «أحسب», «أظن»,
    «أُراه», «أخاف أن يكون», «أخشى أن يكون», «كأنه», «لعل», and «يحتمل», «محتمل» (the critic allows the reading:
    «يحتمل أن يكون عنهما جميعا»);
  - declines: he will not decide: «لا أدري», «ما أدري», «لم يتبين لي». («لا أعلم أحدا رواه غيره», and «لا أعلمه»
    in answer to "did anyone else narrate it?", are not verdict words but a reason of class `number`.)
  A hedge outranks the word it hedges: «يشبه أن يكون الصحيح …» is leaning. Quote a hedge only when it hedges the
  verdict: in «هذا كله صحيح، يحتمل أن يكون روى عن ميمونة وعن سودة» the critic is firm that both are sound, and
  «يحتمل» only explains how; the words are «هذا كله صحيح». `null` only for `none`. (The gate
  re-reads the class from the quoted words with the lists in config/ilal.yaml; quote the hedge with the word.)
- `reasons`: each reason the critic gives for this verdict, quoted, with a `class`:
  - `number`: more narrators carry it («وتابعه فلان», «خالفه جماعة», «رواه الناس», «أكثر»);
  - `precision`: the carriers' accuracy or weakness («وهو ثقة», «أحفظ», «ضعيف», «كثير الخطأ», «لم يكن حافظا»);
  - `special_students`: closeness to the pivot («أصحاب الزهري», «أعرف بحديثه», «لزمه»);
  - `well_trodden`: the familiar route drew the error («سلك الجادة», «لزم الطريق», a man known for this chain);
  - `habit`: the narrator's known habit («كان يرفع», «كان يرسل», «كان يدلس», «شك فيه»);
  - `townsmen`: the people of a city know the hadith («أهل المدينة», «أهل الكوفة»);
  - `book`: a written book against memory («من كتابه», «حدث من حفظه»);
  - `content`: the text itself («هذا لا يشبه كلام النبي», the meaning);
  - `number` also covers a man standing alone («لا أعلم أحدا رواه غير فلان», «تفرد به», «لم يتابع»);
  - `other`: anything else (he did not hear from him, the dates, a narrator's admission, «فلان أدرك فلانا»).
- `blamed`: the narrators the critic blames for the error, quoted («أخطأ فيه قبيصة» → «قبيصة»). Empty if none.
- `defects`: the kinds of disagreement this verdict is about, one or more of `raf_waqf` (raised against stopped),
  `wasl_irsal` (connected against disconnected), `other_teacher` (a different teacher or companion above the
  pivot), `extra_narrator` (a narrator added or dropped), `name_error` (the same man called by a wrong name),
  `sama` (whether one man heard another; tadlīs), `ziyada` (an added phrase in the text), `idraj` (a narrator's
  words merged into the Prophet's), `idtirab`, `tashif` (a misread or misdotted word or name), `qalb` (an inversion),
  `munkar_text` (the text objectionable in itself), `other`.
- `wording`: whether this verdict concerns the words of the hadith themselves. `concerns_words` true for an
  addition, an idrāj, a munkar text, a misreading or an inversion in the text; `kind` is then one of `idraj`,
  `ziyada`, `munkar`, `tashif`, `qalb`, `other`, and `words` quotes the words at issue. Otherwise
  `{"concerns_words": false, "kind": null, "words": []}`.

### 3.6 `unsure` and `note`

`unsure`: the fields you were unsure of, as paths: `"disputes.d1.pivot"`, `"verdicts.0.outcome"`,
`"disputes.d1.v2.form"`. `note`: at most forty English words, or null.

## 4. Worked examples

**tk:0036** «سَأَلْتُ مُحَمَّدًا عَنْ حَدِيثِ مُجَاهِدٍ , عَنْ طَاوُسٍ , عَنِ ابْنِ عَبَّاسٍ مَرَّ رَسُولُ اللَّهِ
صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ عَلَى قَبْرَيْنِ، فَقَالَ: الْأَعْمَشُ يَقُولُ: عَنْ مُجَاهِدٍ , عَنْ طَاوُسٍ , عَنِ ابْنِ
عَبَّاسٍ، وَمَنْصُورٌ يَقُولُ: عَنْ مُجَاهِدٍ , عَنِ ابْنِ عَبَّاسٍ وَلَا يَذْكُرُ فِيهِ: عَنْ طَاوُسٍ , قُلْتُ: أَيُّهُمَا
أَصَحُّ؟ قَالَ: حَدِيثُ الْأَعْمَشِ.»

```json
{"case_id": "tk:0036", "source_sha": "…", "kind": "case",
 "asker": {"who": "tirmidhi", "quote": "سَأَلْتُ مُحَمَّدًا"},
 "answerers": [{"who": "bukhari", "quote": "فَقَالَ"}],
 "hadith": {"companion": "ابْنِ عَبَّاسٍ", "opening": "مَرَّ رَسُولُ اللَّهِ صَلَّى اللهُ عَلَيْهِ وَسَلَّمَ عَلَى قَبْرَيْنِ",
            "gloss": "The Prophet passed two graves whose occupants were being punished.", "topic": "purity"},
 "disputes": [{"id": "d1", "pivot": "مُجَاهِدٍ", "pivot_basis": "implied", "within": null, "versions": [
   {"id": "v1", "carriers": ["الْأَعْمَشُ"], "route": ["طَاوُسٍ", "ابْنِ عَبَّاسٍ"], "form": ["extra_narrator"],
    "wording": null, "asked": true, "in_sahih": false},
   {"id": "v2", "carriers": ["مَنْصُورٌ"], "route": ["ابْنِ عَبَّاسٍ"], "form": ["other"],
    "wording": null, "asked": false, "in_sahih": false}]}],
 "verdicts": [{"by": "bukhari", "dispute": "d1", "outcome": "prefer", "preferred": ["v1"], "rejected": ["v2"],
   "words": ["أَيُّهُمَا أَصَحُّ؟ قَالَ: حَدِيثُ الْأَعْمَشِ"], "confidence": "firm", "reasons": [], "blamed": [],
   "defects": ["extra_narrator"], "wording": {"concerns_words": false, "kind": null, "words": []}}],
 "unsure": [], "note": "The verdict word أصح is in the question; the answer names the sounder version."}
```

**dt:0004** (the Tatabbuʿ: the version in the Ṣaḥīḥ, a quoted critic, a hedged verdict with reasons): «وأخرج البخاري
حديث على بن المبارك عن يحيى عن أبي سلمة عن أبي هريرة أن النبي (صلى الله عليه وسلم) قال: "إذ قال الرجل لاخيه يا كافر
باء به أحدهما". قال البخاري: وقال عكرمة بن عمار عن يحيى عن عبد الله بن يزيد سمع أبا سلمة سمع أبا هريرة عن النبي
(صلى الله عليه وسلم) مثله. قال أبو الحسن: يحيى بن أبي كثير يدلس كثيراً ويشبه أن يكون قول عكرمة بن عمار أولى
بالصواب، لأنه زاد رجلاً وهو ثقة.»

```json
{"case_id": "dt:0004", "source_sha": "…", "kind": "case",
 "asker": {"who": "none", "quote": null},
 "answerers": [{"who": "daraqutni", "quote": "قال أبو الحسن"}],
 "hadith": {"companion": "أبي هريرة", "opening": "إذ قال الرجل لاخيه يا كافر باء به أحدهما",
            "gloss": "If a man calls his brother an unbeliever, one of the two deserves the name.", "topic": "faith"},
 "disputes": [{"id": "d1", "pivot": "يحيى", "pivot_basis": "implied", "within": null, "versions": [
   {"id": "v1", "carriers": ["على بن المبارك"], "route": ["أبي سلمة", "أبي هريرة"], "form": ["raised", "connected"],
    "wording": null, "asked": false, "in_sahih": true},
   {"id": "v2", "carriers": ["عكرمة بن عمار"], "route": ["عبد الله بن يزيد", "أبا سلمة", "أبا هريرة"],
    "form": ["raised", "connected", "extra_narrator"], "wording": null, "asked": false, "in_sahih": false}]}],
 "verdicts": [{"by": "daraqutni", "dispute": "d1", "outcome": "prefer", "preferred": ["v2"], "rejected": ["v1"],
   "words": ["ويشبه أن يكون قول عكرمة بن عمار أولى بالصواب"], "confidence": "leaning",
   "reasons": [{"class": "habit", "quote": "يحيى بن أبي كثير يدلس كثيراً"}, {"class": "precision", "quote": "لأنه زاد رجلاً وهو ثقة"}],
   "blamed": ["يحيى بن أبي كثير"], "defects": ["extra_narrator", "sama"],
   "wording": {"concerns_words": false, "kind": null, "words": []}}],
 "unsure": ["verdicts.0.blamed"],
 "note": "al-Bukhārī's own remark only adds the second chain, so he is not an answerer. The hedge «يشبه أن يكون» outranks «الصواب»."}
```

**iah:0002** (Abū Zurʿa, a leaning verdict): «وسألتُ أَبَا زُرْعَةَ عَنْ حديثٍ رواه شُعْبَةُ والأَعْمَشُ، عَنْ سَلَمةَ
بْنِ كُهَيْلٍ، عن ذَرٍّ، عن ابن عبد الرحمن بْنِ أَبْزَى، عَنْ أَبِيهِ: أنَّ رَجُلا أَتَى عُمَرَ … فذكَرَ عمَّارً عن النبيِّ
(ص) في التيمُّم. وَرَوَاهُ الثوريُّ، عَن سَلَمةَ بْن كُهَيْلٍ، عَنْ أَبِي مالك، عَنْ عبد الرحمن بْنِ أَبْزَى … ؟ قَالَ
أَبُو زُرْعَةَ: حديثُ شُعْبة أشبهُ.» (footnote numbers left out here; they stand in the case text).

Two versions under the pivot Salama b. Kuhayl: v1 (carriers Shuʿba, al-Aʿmash; route Dharr, Ibn ʿAbd al-Raḥmān
b. Abzā, his father, ʿAmmār; `raised`, `connected`, asked), v2 (carrier al-Thawrī; route Abū Mālik, ʿAbd al-Raḥmān
b. Abzā; `other`). Verdict: `prefer` v1 over v2, words «حديثُ شُعْبة أشبهُ», confidence `leaning`, defects
`other_teacher`, no reasons.

**dq:0021** (al-Dāraquṭnī's ʿIlal: a named pivot, a follower relayed by a later man, a collective carrier):
«وَسُئِلَ عَنْ حَدِيثٍ آخَرَ، مِنْ حَدِيثِ ابْنِ عَبَّاسٍ، عَنْ أَبِي بَكْرٍ؛ كَانَ الْمُسْلِمُونَ يُحِبُّونَ أَنْ يَظْهَرَ الرُّومُ عَلَى
فَارِسَ، لِأَنَّهُمْ أَهْلُ كِتَابٍ ... الْحَدِيثَ. فَقَالَ: يَرْوِيهِ سُفْيَانُ الثَّوْرِيُّ، وَاخْتُلِفَ عَنْهُ؛ فَرَوَاهُ أَبُو إِسْحَاقَ
الْفَزَارِيُّ، عَنِ الثَّوْرِيِّ، عَنْ حَبِيبِ بْنِ أَبِي عَمْرَةَ، عَنْ سَعِيدِ بْنِ جُبَيْرٍ، عَنِ ابْنِ عَبَّاسٍ. وَتَابَعَهُ مُحَمَّدُ بْنُ
حُمَيْدٍ الرَّازِيُّ، عَنْ مِهْرَانَ بْنِ أَبِي عُمَرَ، عَنِ الثَّوْرِيِّ، فَوَصَلَهُ. وَغَيْرُهُمَا يَرْوِيهِ عَنِ الثَّوْرِيِّ، عَنْ حَبِيبٍ، عَنْ
سَعِيدِ بْنِ جُبَيْرٍ، مُرْسَلًا، لَا يَذْكُرُ فِيهِ ابْنَ عَبَّاسٍ. وَالْمُرْسَلُ أشبه بالصواب.»

```json
{"case_id": "dq:0021", "source_sha": "…", "kind": "case",
 "asker": {"who": "unnamed", "quote": "وَسُئِلَ"},
 "answerers": [{"who": "daraqutni", "quote": "فَقَالَ"}],
 "hadith": {"companion": "ابْنِ عَبَّاسٍ", "opening": "كَانَ الْمُسْلِمُونَ يُحِبُّونَ أَنْ يَظْهَرَ الرُّومُ عَلَى فَارِسَ",
            "gloss": "The Muslims wanted the Byzantines to defeat Persia, as people of scripture.", "topic": "history"},
 "disputes": [{"id": "d1", "pivot": "سُفْيَانُ الثَّوْرِيُّ", "pivot_basis": "named", "within": null, "versions": [
   {"id": "v1", "carriers": ["أَبُو إِسْحَاقَ الْفَزَارِيُّ", "مِهْرَانَ بْنِ أَبِي عُمَرَ"],
    "route": ["حَبِيبِ بْنِ أَبِي عَمْرَةَ", "سَعِيدِ بْنِ جُبَيْرٍ", "ابْنِ عَبَّاسٍ"], "form": ["connected"],
    "wording": null, "asked": true, "in_sahih": false},
   {"id": "v2", "carriers": ["غَيْرُهُمَا"], "route": ["حَبِيبٍ", "سَعِيدِ بْنِ جُبَيْرٍ"], "form": ["disconnected"],
    "wording": null, "asked": false, "in_sahih": false}]}],
 "verdicts": [{"by": "daraqutni", "dispute": "d1", "outcome": "prefer", "preferred": ["v2"], "rejected": ["v1"],
   "words": ["وَالْمُرْسَلُ أشبه بالصواب"], "confidence": "leaning", "reasons": [], "blamed": [],
   "defects": ["wasl_irsal"], "wording": {"concerns_words": false, "kind": null, "words": []}}],
 "unsure": [],
 "note": "Muḥammad b. Ḥumayd only relays Mihrān, the pivot's student, so Mihrān is the carrier. The critic gives no reason beyond setting out who narrates each way."}
```

**iah:0006** (two answerers, together and apart; footnote numbers inside quotes): «وسألتُ (٣) أَبِي وَأَبَا زُرْعَةَ
عَنْ حديثٍ رَوَاهُ حمَّاد بْنُ سَلَمة (٤) ، عَنِ ابْنِ أَبِي عَتِيق، عَنْ أَبِيهِ، عَنْ أَبِي بَكْرٍ الصِّدِّيقِ ح، عن النبيِّ (ص)
قَالَ: السِّواكُ مَطْهَرَةٌ لِلْفَمِ، مَرْضَاةٌ (١) لِلرَّبِّ؟ قَالا: هَذَا خطأٌ؛ إِنَّمَا هُوَ: ابْنُ أَبِي عَتِيق (٢) ، عَنْ أَبِيهِ، عَنْ
عائِشَة. قَالَ أَبُو زرعة: أخطأ فيه حمَّاد (٣) . وَقَالَ أَبِي: الْخَطَأُ مِنْ حمَّاد، أو مِنِ (١) ابْنِ أَبِي عَتِيق.»

```json
{"case_id": "iah:0006", "source_sha": "…", "kind": "case",
 "asker": {"who": "ibn_abi_hatim", "quote": "وسألتُ أَبِي وَأَبَا زُرْعَةَ"},
 "answerers": [{"who": "abu_hatim", "quote": "قَالا"}, {"who": "abu_zura", "quote": "قَالا"}],
 "hadith": {"companion": "أَبِي بَكْرٍ الصِّدِّيقِ", "opening": "السِّواكُ مَطْهَرَةٌ لِلْفَمِ",
            "gloss": "The tooth-stick cleans the mouth and pleases the Lord.", "topic": "purity"},
 "disputes": [{"id": "d1", "pivot": "ابْنِ أَبِي عَتِيق", "pivot_basis": "implied", "within": null, "versions": [
   {"id": "v1", "carriers": ["حمَّاد بْنُ سَلَمة"], "route": ["أَبِيهِ", "أَبِي بَكْرٍ الصِّدِّيقِ"],
    "form": ["raised", "connected", "other"], "wording": null, "asked": true, "in_sahih": false},
   {"id": "v2", "carriers": [], "route": ["أَبِيهِ", "عائِشَة"], "form": ["other"],
    "wording": null, "asked": false, "in_sahih": false}]}],
 "verdicts": [
  {"by": "abu_zura", "dispute": "d1", "outcome": "prefer", "preferred": ["v2"], "rejected": ["v1"],
   "words": ["هَذَا خطأٌ", "إِنَّمَا هُوَ", "أخطأ فيه حمَّاد"], "confidence": "firm", "reasons": [],
   "blamed": ["حمَّاد"], "defects": ["other_teacher"], "wording": {"concerns_words": false, "kind": null, "words": []}},
  {"by": "abu_hatim", "dispute": "d1", "outcome": "prefer", "preferred": ["v2"], "rejected": ["v1"],
   "words": ["هَذَا خطأٌ", "إِنَّمَا هُوَ", "الْخَطَأُ مِنْ حمَّاد، أو مِنِ ابْنِ أَبِي عَتِيق"], "confidence": "firm",
   "reasons": [], "blamed": ["حمَّاد", "ابْنِ أَبِي عَتِيق"], "defects": ["other_teacher"],
   "wording": {"concerns_words": false, "kind": null, "words": []}}],
 "unsure": [], "note": "The correction names no carrier, so the pivot is the asked chain's narrator it starts from. Abū Ḥātim is unsure who erred, not whether it is an error."}
```

The footnote numbers «(٣)», «(١)» inside a quoted span may be left out, as here: the gate forgives them. The
pivot's name occurs twice; the gate takes the first occurrence, which is the same man.

**iah:0003** (a name, and a critic who moves from one verdict to another): Ibn Abī Ḥātim asks about a report
«رَوَاهُ أَبُو بكرِ بنُ أَبِي شَيْبَةَ، عَنْ أَبِي دَاوُدَ، عَنْ مُحَمَّدِ بْنِ الجَعْد، عَنْ قَتَادَةَ» from Ibn Sīrīn and Ṣāliḥ
Abū al-Khalīl, «أنَّهُمَا قَالا فِي التيمُّم: الوَجْهَ والكفَّيْنِ». Abū Zurʿa answers «هَكَذَا قَالَ! وإنما هو: حمَّاد بن
الجَعْد». Ibn Abī Ḥātim asks «فالوَهَمُ مِن ابنِ أبي شيبة؟», and Abū Zurʿa answers that Ibn Abī Shayba named the man
«حمَّاد بْن الجَعْد» in one book and «مُحَمَّد بْن الجَعْد» in another, «فَيَحْتمِلُ أن يكونَ اسمَهُ: «محمدٌ» و
«حمَّادٌ» جميعا».

There is no companion (the report stops at two successors: form `stopped_successor`). One dispute, about the name of
Abū Dāwud's teacher: pivot «أَبِي دَاوُدَ», implied; v1 asked (carrier «أَبُو بكرِ بنُ أَبِي شَيْبَةَ», route «مُحَمَّدِ
بْنِ الجَعْد», «قَتَادَةَ»; forms `stopped_successor`, `other`), v2 (no carriers; route «حمَّاد بن الجَعْد»; `other`).
Two verdicts by Abū Zurʿa on d1, in order. First: `prefer` v2 over v1, words «وإنما هو: حمَّاد بن الجَعْد», `firm`,
defect `name_error`, blamed empty (the case asks whether Ibn Abī Shayba erred and the answer does not say he did).
Second: `both`, preferred v1 and v2, words «فَيَحْتمِلُ أن يكونَ اسمَهُ: «محمدٌ» و «حمَّادٌ» جميعا», confidence
`leaning`, reason `book` «حَدَّثَنا بحديثٍ فِي "كتاب الفرائض" عَنْ أَبِي دَاوُدَ», defect `name_error`. Two verdicts
by one critic on one dispute are allowed when he moves from one to the other; record both in the order he gives them.
The follow-up question and answer about Abū Mālik's name in iah:0002 is not a verdict: leave it out, or mention it
in `note`.

## 5. Output

Write one JSON object per input case, one per line, in the input order, to the output file named in your
instructions. Copy `case_id` and `source_sha` unchanged. Do not wrap the objects in an array; do not add comments.
