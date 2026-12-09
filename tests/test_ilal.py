"""The critics' case files (docs/prompts/ilal.md; DECISIONS D185-): sources, split, segmentation, verdict words.

These tests read only the committed ʿilal files (ilal/source, ilal/cases, labels/ilal, config/ilal.yaml), so
`make ci` runs them without the corpus.
"""
import pytest

from itibar.ilal import segment, sources, split, words
from itibar.ilal.text import Snapper, nfc, skel


# ---------------------------------------------------------------- the split (D185)

def test_split_is_fixed_by_seed_and_key():
    a = [split.half_of(split.key_for("x", g)) for g in range(300)]
    assert a == [split.half_of(split.key_for("x", g)) for g in range(300)]
    assert 110 < sum(x == split.DEV for x in a) < 190
    assert a != [split.half_of(split.key_for("x", g), seed=1) for g in range(300)]
    assert split.key_for("dq:0001", None) == "cdq:0001" and split.key_for("dq:0001", 12) == "g12"


# ---------------------------------------------------------------- the sources (D185)

def test_sources_are_complete_page_runs():
    for w, meta in sources.WORKS.items():
        pages = sources.read_pages(w)
        ids = [p["page_id"] for p in pages]
        assert ids == list(range(1, len(ids) + 1)), w
        assert pages[-1]["next_page_id"] is None, w
        assert all(f"shamela.ws/book/{meta['book_id']}/" in (p["citation"] or "") for p in pages), w


# ---------------------------------------------------------------- quotes and the skeleton (D186, D188)

def test_snap_forgives_marks_punctuation_and_editorial_numbers_only():
    t = nfc("قَالَ أَبُو زُرْعَةَ: هَذَا خطأٌ، أَخْطَأَ فِيهِ قَبِيصةُ (٨) ؛ عَنْ خَالِدٍ الحَذَّاء (٦) ، عَنْ أَبِي قِلابة ⦗٢٣⦘ وَالصَّحِيحُ")
    s = Snapper(t)
    got = s.snap("هذا خطأ، أخطأ فيه قبيصة")
    assert got and got[0] == "هَذَا خطأٌ، أَخْطَأَ فِيهِ قَبِيصةُ" and got[0] in t
    assert s.snap("عن خالد الحذاء عن أبي قلابة")[0] in t          # across a footnote number
    assert s.snap("قلابة والصحيح")[0] in t                        # across a page mark
    assert s.snap("ابو زرعه")[2] == "skeleton"                     # hamza seat and ta marbuta
    assert s.snap("هَذَا")[2] == "exact"
    assert s.snap("أخطأ فيه حماد") is None                         # a different name never matches
    assert s.snap("علي") is None


def test_skeleton_keeps_letters():
    assert skel("عَنِ الزُّهْرِيِّ، عَنْ سَالِمٍ") == "عن الزهري عن سالم"
    assert skel("أُسَامَةَ") == "اسامه"


# ---------------------------------------------------------------- segmentation (D186)

def test_segmentation_reproduces_the_committed_cases():
    cfg = segment.config()
    for w in sources.WORKS:
        cases, _ = segment.segment_work(w, cfg)
        committed = segment.read_cases(w)
        assert [(c.case_id, c.sha) for c in cases] == [(c["case_id"], c["sha"]) for c in committed], w


EXPECTED_CASES = {"ibn_abi_hatim": 2840, "tirmidhi_kabir": 717, "daraqutni_ilal": 4128, "daraqutni_tatabbu": 213}


@pytest.mark.parametrize("work,n", sorted(EXPECTED_CASES.items()))
def test_case_counts(work, n):
    assert len(segment.read_cases(work)) == n


# Hand-checked boundaries (read against the Shamela pages): case id, its Shamela page, the skeleton of its first
# words, the skeleton of its last words.
BOUNDARIES = [
    ("iah:0001", 375, "١ اخبرنا ابو محمد عبد الرحمن بن ابي حاتم", "عن عمرو ابن بجدان عن ابي ذر عن النبي ص"),
    ("iah:0003", 379, "٣ وسالت ابا زرعه عن حديث رواه ابو بكر بن ابي شيبه", "ان يكون اسمه محمد و حماد جميعا"),
    ("iah:0456", 1007, "٤٥٦", "٤٥٦"),                     # the number alone: the editors mark a gap in the manuscript
    ("iah:1500", 2335, "١٥٠٠ وسالت ابي عن حديث رواه محمد بن ادم", "وهذا حديث لا اصل له بهذا الاسناد"),
    ("iah:2172", 3205, "٢١٧٢ وسالت ابي عن حديث رواه احمد بن عيسي", "انما يرويه ضمام مبتر"),
    ("iah:2840", 4010, "٢٨٤٠ وسالت ابي عن حديث حدثنا به احمد بن الفضل", "عن حميد الطويل عن انس عن النبي ص"),
    ("dq:0001", 138, "١ سءل الشيخ ابو الحسن علي بن عمر بن احمد بن مهدي", "وكان سرا وكرهت ان افشي السر"),
    ("dq:0021", 202, "٢١ وسءل عن حديث اخر من حديث ابن عباس عن ابي بكر", "والمرسل اشبه بالصواب"),
    ("dq:0686", 1313, "٦٨٦ وسءل عن حديث الاسود وعلقمه عن عبد الله", "اثنان من هءلاء الثلاثه"),   # with «(١) حدثنا …»
    ("dq:2893", 4773, "٢٨٩٣ وسءل الشيخ ابو الحسن علي بن عمر", "قيل له فهذا ارطاه ابو حاتم ابن من قال لا يعرف"),  # vol. 13
    ("dq:4128", 6684, "٤١٢٨ وسءل عن حديث القاسم بن محمد", "بن ابي سلمه بن عبد الرحمن اصح"),   # before the colophon
    ("tk:0001", 1, "١ قال ابو عيسي الترمذي سالت ابا عبد الله", "ولم يذكر عن الصنابح"),
    ("tk:0036", 52, "٣٦ سالت محمدا عن حديث مجاهد عن طاوس", "قلت ايهما اصح قال حديث الاعمش"),
    ("tk:0037", 52, "٣٧ قلت له فحديث ابي عوانه عن الاعمش", "وهذا غير ذاك الحديث"),
    ("tk:0717", 943, "٧١٧ حدثنا محمد بن بشار حدثنا حبان بن هلال", "واسم ابي خزيمه يوسف"),
    ("dt:0001", 58, "١ اخرج البخاري ومسلم حديث عبد الاعلي", "وقد اخرجا جميعا حديث حميد ايضا"),
    ("dt:0031", 92, "٣١ واخرج مسلم حديث عبد المطلب بن ربيعه", "عن محمد بن عبد الله بن الحارث"),
    ("dt:0088", 158, "٨٨ ٩١ واخرج البخاري احاديث الحسن عن ابي بكره", "والحسن لا يوري الا عن الاحنف عن ابي بكره"),
    ("dt:0159", 239, "١٩٥ واخرج ايضا عن ابي بكر وقتيبه", "مثل ما للمنصت السامع"),
    ("dt:0218", 302, "٢١٨ وقال علي بن المديني ثنا يحيي بن سعيد", "منهم بهز بن اسد وعثمان وغيرهما"),
]


@pytest.mark.parametrize("cid,page,first,last", BOUNDARIES)
def test_hand_checked_boundaries(cid, page, first, last):
    c = {x["case_id"]: x for x in segment.read_cases()}[cid]
    s = skel(c["text"])
    assert c["page_id"] == page
    assert s.startswith(first), s[:80]
    assert s.endswith(last), s[-80:]


def test_ranges_and_renumbering_are_recorded():
    cs = {c["case_id"]: c for c in segment.read_cases("daraqutni_tatabbu")}
    assert cs["dt:0088"]["number_end"] == 91 and cs["dt:0131"]["number_end"] == 132
    assert cs["dt:0159"]["number"] == 159                      # printed «١٩٥» between 158 and 160
    assert "dt:0195" not in cs                                  # not in the Shamela text


def test_headings_are_not_case_text():
    cs = {c["case_id"]: c for c in segment.read_cases("tirmidhi_kabir")}
    assert cs["tk:0036"]["chapter"] == "التَّشْدِيدُ فِي الْبَوْلِ"
    assert "التَّشْدِيدُ فِي الْبَوْلِ" not in cs["tk:0035"]["text"]
    iah = {c["case_id"]: c for c in segment.read_cases("ibn_abi_hatim")}
    assert iah["iah:2172"]["chapter"] == "عِلَلُ أَخْبَارٍ رُوِيَتْ فِي الآدَابِ والطِّبِّ"
    assert iah["iah:2840"]["chapter"] == "بَابٌ فِي النُّذُورِ"        # its footnote number «(١)» left out
    assert "بَابٌ فِي النُّذُورِ" not in iah["iah:2839"]["text"]
    assert "كتاب العلل" not in skel(iah["iah:2840"]["text"])                # the colophon is cut
    # a basmala opening a manuscript part is not a chapter
    assert iah["iah:0172"]["chapter"] == iah["iah:0171"]["chapter"] == "ومِنَ الطَّهَارة أَيضًا"
    dq = {c["case_id"]: c for c in segment.read_cases("daraqutni_ilal")}
    # the editor's dashed sub-heading, without its dash, names the chapter and is not case text
    assert dq["dq:0011"]["chapter"] == "سَلْمَانُ الْفَارِسِيُّ، عَنْ أَبِي بَكْرٍ رَضِيَ اللَّهُ عَنْهُمَا"
    assert "سلمان الفارسي عن ابي بكر رضي الله عنهما" not in skel(dq["dq:0010"]["text"])
    # a case's short closing sentence stays in the case
    assert skel(dq["dq:0204"]["text"]).endswith("وهو رجل واحد اختلفا في نسبه والحديث ثابت عن عمر")
    # the end of a volume is cut and does not name a chapter
    assert dq["dq:2893"]["chapter"] == dq["dq:2892"]["chapter"]
    assert "المجلد" not in skel(dq["dq:2892"]["text"])[-40:]


# ---------------------------------------------------------------- verdict words (D187)

@pytest.mark.parametrize("phrase,cls", [
    ("والصحيح قول من قال عن الزهري", "firm"),
    ("أيهما أصح؟ قال: حديث الأعمش", "firm"),
    ("حديث شعبة أشبه", "leaning"),
    ("ويشبه أن يكون قول عكرمة أولى بالصواب", "leaning"),      # the hedge outranks «الصواب»
    ("هذا لا يشبه حديث فلان", "firm"),                          # «لا يشبه» masks «يشبه»
    ("لا أدري", "declines"),
    ("فيحتمل أن يكون عنهما جميعا", "leaning"),                  # a hedge that allows both (D187)
    ("لا أدري أيهما الصحيح", "declines"),                         # declining outranks «الصحيح»
    ("يضطرب فيه", "firm"),
    ("أُراه وهم فيه", "leaning"),
    ("حدثنا فلان عن فلان", None),
])
def test_verdict_word_classes(phrase, cls):
    assert words.classify([phrase])[0] == cls


def test_config_word_examples_are_in_their_cases():
    cfg = segment.config()["verdict_words"]
    cases = {c["case_id"]: c for c in segment.read_cases()}
    n = 0
    for cls in ("firm", "leaning", "declines"):
        for w in cfg[cls]:
            ex = w.get("example")
            if not ex:
                continue
            n += 1
            assert ex["quote"] in cases[ex["case"]]["text"].replace("\n", " "), w["form"]
            assert w["form"] in skel(ex["quote"]), w["form"]
    assert n >= 20
