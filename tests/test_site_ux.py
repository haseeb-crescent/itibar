"""The reading layer (site-ux brief): story tree, sentences, translations contract, glossary, search words."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from itibar import narrators, paths, pipeline, translate
from itibar.hadeethenc import match, strip_intro
from itibar.site import story as storylib
from itibar.site import validate, view, vocab
from itibar.site.search import english_tokens
from tests.synthetic import chain, make_corpus

THRESHOLDS = ["all", "above_matruk", "saduq_up", "thiqa_up"]


def bundle():
    """One companion, a single line of two, then a teacher with eight students who each compile a book."""
    people = {1: {"rank_no": 1, "tabaka": 1}, 2: {"rank_no": 3, "tabaka": 2}, 3: {"rank_no": 2, "tabaka": 4}}
    books, chains = {}, []
    for n in range(8):
        student, compiler = 10 + n, 30 + n
        people[student] = {"rank_no": 3 if n < 6 else 8, "tabaka": 6}
        people[compiler] = {"rank_no": 3, "tabaka": 9}
        books[100 + n] = {"author_no": 200 + n, "compiler_rawi": compiler}
        chains.append(chain(100 + n, compiler, student, 3, 2, 1))
    source = make_corpus(people, books)
    result = pipeline.analyse_group(7, chains, source, {"matn_no": 0})
    record = result["record"]
    steps = json.loads(record["receipt_structure"])
    edges = [{**e, "sanad_ids": list(e["sanad_ids"])} for e in result["edges"]]
    return record, result["nodes"], edges, steps


def test_story_names_the_single_line_and_groups_the_fan():
    record, nodes, edges, steps = bundle()
    story = storylib.build(record, nodes, edges, steps, THRESHOLDS)
    rows = story["rows"]
    assert rows[0]["items"] == ["P"] and rows[-1]["gen"] == "books"
    named = [row["items"] for row in rows[1:4]]
    assert named == [["r1"], ["r2"], ["r3"]]
    groups = [item for item in story["items"].values() if item["kind"] in ("group", "band")]
    fan = next(item for item in groups if set(item["members"]) >= {f"r{10 + n}" for n in range(8)})
    assert fan["anchor"] == "r3" and fan["count"] >= 8
    # Every chain runs through r1, r2, r3: one independent line, drawn through those items.
    assert record["kappa_all"] == 1
    line = story["lines"]["all"][0]["items"]
    assert line[:4] == ["P", "r1", "r2", "r3"]
    # Two students are rated weak: with trustworthy narrators only, the fan keeps six.
    assert fan["alive"][THRESHOLDS.index("thiqa_up")] == 6 + (fan["count"] - 8)
    # Compilers are contracted: links run from the last narrator into the books.
    assert all(not a.startswith("c") and not b.startswith("c") for a, b in story["links"])


def test_story_payload_and_sentences_restate_the_record():
    record, nodes, edges, steps = bundle()
    story = storylib.build(record, nodes, edges, steps, THRESHOLDS)
    corpus = FakeCorpus()
    names = view.Names(corpus, {1, 2, 3})
    payload, outline = view.story_payload(story, names, corpus, record, steps)
    assert outline[0]["label"] == "The Prophet" and outline[1]["label"] == "Companions"
    assert {"rows", "items", "links", "lines", "th", "people"} <= payload.keys()
    assert validate.story_problems("story", payload) == []
    glance = view.glance(record, names, story, [], steps)
    text = " ".join(str(s) for s in glance["sentences"])
    assert "Every chain passes through" in text and "bottleneck" in text
    assert [t["n"] for t in glance["tiles"]] == [record["companions"], 1, record["kappa_thiqa_up"], 8]
    assert "This hadith is" not in text and "κ" not in text
    sentence = str(view.threshold_sentence("thiqa_up", record, story, names, steps, corpus.people))
    assert sentence.startswith("With trustworthy narrators only, 1 independent line remains")


def test_the_lines_sentence_counts_one_line_in_the_singular():
    record, nodes, edges, steps = bundle()
    story = storylib.build(record, nodes, edges, steps, THRESHOLDS)
    names = view.Names(FakeCorpus(), {1, 2, 3})

    def lines_sentence(k_all, k_thiqa):
        glance = view.glance({**record, "kappa_all": k_all, "kappa_thiqa_up": k_thiqa}, names, story, [], steps)
        return next(str(s) for s in glance["sentences"] if "when only" in str(s))

    one = lines_sentence(1, 1)
    assert "a single line" in one and "and that line stays when only" in one and "all 1" not in one
    assert "make 3 " in lines_sentence(3, 3) and "and all 3 stay when only" in lines_sentence(3, 3)
    assert "and 2 stay when only" in lines_sentence(3, 2)
    assert "and none is left when only" in lines_sentence(3, 0)


class FakeCorpus:
    def __init__(self):
        self.people = {rid: {"id": rid, "nickname": f"راو {rid}", "name": f"راو {rid}", "rank_no": 3, "tabaka": 4,
                             "death_year": 100 + rid, "death_year_raw": None, "rank": "ثقة"} for rid in range(1, 40)}
        self.english = {"narrator": {}}

    def person(self, rid):
        return (f"Narrator {rid}", f"N{rid}", f"راو {rid}") if rid < 5 else (None, None, f"راو {rid}")

    def book(self, book_id):
        return (None, None, f"كتاب {book_id}", None)

    def place(self, place):
        return None

    def places(self, rid):
        return []

    def node(self, node):
        return node


def test_translation_contract_validates_against_the_source(tmp_path):
    sources = {"1": "إنما الأعمال بالنيات", "2": "لا تكذبوا علي"}
    results = [
        {"key": "1", "source_sha": translate.sha(sources["1"]), "en": "Actions are only by intentions"},
        {"key": "2", "source_sha": translate.sha("an older text"), "en": "Stale"},
        {"key": "3", "source_sha": "x", "en": "Unknown"},
    ]
    summary = translate.merge("opening", results, sources, "session:2026-11-23:test", "claude-opus-5-5", "abc", root=tmp_path)
    assert summary["accepted"] == 1 and {k for k, _ in summary["rejected"]} == {"2", "3"}
    rows = translate.read("opening", tmp_path)
    assert rows["1"]["producer"] == "session:2026-11-23:test" and rows["1"]["source"] == sources["1"]
    loaded = translate.load(tmp_path)["opening"]["1"]
    assert translate.fresh(loaded, sources["1"])["en"] == "Actions are only by intentions"
    assert translate.fresh(loaded, "a changed source") is None
    # A narrator needs both fields; the extra field is stored and returned.
    bad = translate.merge("narrator", [{"key": "9", "source_sha": translate.sha("راو"), "en": "Rāwī"}],
                          {"9": "راو"}, "api-batch:msgbatch_1", "claude-opus-5-5", "abc", root=tmp_path)
    assert bad["accepted"] == 0
    translate.merge("narrator", [{"key": "9", "source_sha": translate.sha("راو"), "en": "Rāwī", "short": "al-Rāwī"}],
                    {"9": "راو"}, "api-batch:msgbatch_1", "claude-opus-5-5", "abc", root=tmp_path)
    assert translate.load(tmp_path)["narrator"]["9"]["short"] == "al-Rāwī"


def test_prompt_includes_the_glossary_and_hashes_stably():
    text = translate.prompt("narrator")
    assert "independent lines" in text and "IJMES" in text and '"short"' in text
    assert translate.prompt_sha("narrator") == translate.prompt_sha("narrator") != translate.prompt_sha("text")


def test_glossary_covers_every_term_the_interface_links():
    terms = vocab.terms()
    used = set()
    for path in list((paths.ROOT / "src/itibar/site").rglob("*.html")) + list((paths.ROOT / "src/itibar/site").glob("*.py")):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r"""\bt\(['"]([a-z-]+)['"]""", text))
        used |= set(re.findall(r"""\bterm\(['"]([a-z-]+)['"]""", text))
        used |= set(re.findall(r"glossary/#([a-z-]+)", text))
    used.discard("")
    assert used and used <= terms.keys(), used - terms.keys()
    for term in terms.values():
        assert set(term.get("see", [])) <= terms.keys()
        assert term["short"] and term["source"]
    g = vocab.glossary()
    assert sorted(g["levels"]) == list(range(1, 13)) and all(v["badge"] and v["meaning"] for v in g["levels"].values())
    assert sorted(g["generations"]) == list(range(1, 13)) and sorted(g["tadlis_tiers"]) == [1, 2, 3, 4, 5]
    assert set(g["thresholds"]) == set(THRESHOLDS)


def test_dates_in_both_calendars():
    assert vocab.ce(124) == "741–742 CE"
    assert vocab.died(143) == "d. 143 AH (760–761 CE)"
    assert vocab.died(130, "130 - 121") == "d. 130 - 121 AH (as recorded)"
    assert vocab.died(None) is None


def test_english_words_are_normalized_and_stemmed():
    assert english_tokens("Actions are judged by intentions") == ["action", "judg", "intention"]
    assert english_tokens("Whoever lies about me deliberately") == ["whoever", "lie", "deliberately"]
    assert english_tokens("al-Zuhrī, ʿUmar") == ["al", "zuhri", "umar"]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is required for browser normalization parity")
def test_javascript_english_tokens_match_python():
    texts = ["Actions are judged by intentions", "Whoever lies about me deliberately", "al-Zuhrī ʿUmar b. al-Khaṭṭāb",
             "The Prophet's companions said: 'yes'", "studies classes passing used", "", "Ṣaḥīḥ al-Bukhārī 1"]
    source = (paths.ROOT / "site/assets/normalizer.mjs").as_uri()
    script = f"""import {{ englishTokens }} from {json.dumps(source)};
    import {{ readFileSync }} from "node:fs";
    process.stdout.write(JSON.stringify(JSON.parse(readFileSync(0, "utf8")).map(englishTokens)));"""
    run = subprocess.run(["node", "--input-type=module", "-e", script], input=json.dumps(texts),
                         check=True, capture_output=True, text=True)
    assert json.loads(run.stdout) == [english_tokens(t) for t in texts]


def test_teachers_and_students_count_reports_and_chains():
    d = duckdb.connect()
    d.register("e", pd.DataFrame([
        {"group_id": 1, "u": "r1", "v": "r2", "on_path": True, "sanad_ids": [1, 2]},
        {"group_id": 2, "u": "r1", "v": "r2", "on_path": True, "sanad_ids": [3]},
        {"group_id": 2, "u": "r1", "v": "r3", "on_path": False, "sanad_ids": [4]},
        {"group_id": 2, "u": "r3", "v": "c9", "on_path": True, "sanad_ids": [5]},
    ]))
    rows = narrators.links(d).to_dict("records")
    assert rows == [{"teacher": 1, "student": 2, "reports": 2, "chains": 3}]


def test_hadeethenc_items_join_only_on_a_clear_match():
    hadiths = {1: {"انما", "الاعمال", "بالنيات"}, 2: {"لا", "تكذبوا", "علي"}, 3: {"انما", "الاعمال", "بالخواتيم"}}
    idf = {"انما": 0.5, "الاعمال": 1.0, "بالنيات": 3.0, "لا": 0.1, "تكذبوا": 3.0, "علي": 0.3, "بالخواتيم": 3.0}
    groups = {1: 319, 2: 1, 3: 999}
    items = [{"id": "5", "hadeeth_ar": "عن عمر: إنما الأعمال بالنيات", "hadeeth_intro_ar": "عن عمر:"},
             {"id": "6", "hadeeth_ar": "إنما الأعمال", "hadeeth_intro_ar": ""}]
    found = match(items, hadiths, idf, groups)
    assert found["5"][0] == 319 and "6" not in found   # 6 fits 319 and 999 equally: no clear match
    assert strip_intro("عن عمر: نص", "عن عمر:") == " نص"


def test_checks_flag_internal_identifiers_and_verdicts():
    parser = validate.PageLinks()
    parser.feed('<p>rule sahih_li_dhatihi</p><code>kappa_all</code><p>This hadith is weak.</p>'
                '<p id="x">κ 4</p><section id="specialists"><p>κ 4</p></section>')
    problems = validate.page_text_problems("reports/1/index.html", parser)
    assert any("sahih_li" in p for p in problems) and any("verdict" in p for p in problems)
    assert any("κ outside" in p for p in problems)
    assert not any("kappa_all" in p for p in problems)   # code is the specialists' notation
    # The English of a source's opening is the source speaking ("…this hadith is fabricated in matn and isnad"), and
    # what follows it is the site again.
    parser = validate.PageLinks()
    parser.feed('<p class="opening-en" data-source>I saw marzanjūsh; this hadith is fabricated in matn and isnad</p>'
                '<p>This hadith is weak.</p>')
    assert [p for p in validate.page_text_problems("reports/1/index.html", parser) if "verdict" in p] == [
        "reports/1/index.html: verdict in the site's own words: 'This hadith is weak'"]


def test_weak_narrators_are_paired_with_their_own_defects():
    from types import SimpleNamespace
    corpus = SimpleNamespace(people={1: {"rank_no": 8, "has_tadlis": 0}, 2: {"rank_no": 6, "has_tadlis": 0},
                                     3: {"rank_no": 3, "has_tadlis": 1}},
                             tiers={3: 3})
    # The receipt lists defects and positions separately and in different orders.
    pairs = view.pair_defects(["mursal", "level_6", "mudallis_muanan_tier_3", "level_8"], ["r1", "r3", "r2"], corpus)
    assert pairs == [("level_8", "r1"), ("mudallis_muanan_tier_3", "r3"), ("level_6", "r2"), ("mursal", None)]


def test_a_lost_line_names_the_narrator_who_fails_not_a_trusted_one():
    """D123: a chain counts at a trust threshold only when everyone in it passes, so a trusted narrator can drop out
    with the chain of a weak one. The sentence names the weak one: r3 (level 8), not r2 (level 3) above him, nor the
    compiler r4 (level 10) in his book role."""
    from collections import defaultdict
    people = {1: {"rank_no": 1}, 2: {"rank_no": 3}, 3: {"rank_no": 8}, 4: {"rank_no": 10}}
    nodes = {"P": {"kind": "prophet"}, "r1": {"kind": "narrator"}, "r2": {"kind": "narrator"},
             "r3": {"kind": "narrator"}, "r4": {"kind": "narrator", "compiler_role": True}, "b1": {"kind": "book"}}
    edges = {("P", "r1"): [{10}, 1], ("r1", "r2"): [{10}, 1], ("r2", "r3"): [{10}, 1], ("r3", "r4"): [{10}, 1],
             ("r4", "b1"): [{10}, 1]}
    story = {"nodes": nodes, "edges": edges, "weight": defaultdict(int)}
    (node, level), every = view.failing_example(story, ["r1"], "thiqa_up", people)
    assert node == "r3" and every
    people[3] = {"rank_no": 3}                                  # now only the compiler fails, in his role: no example
    assert view.failing_example(story, ["r1"], "thiqa_up", people) == (None, False)


def test_a_record_that_only_points_back_is_not_shown_as_the_saying():
    opening = "إن دماءكم وأموالكم وأعراضكم عليكم حرام كحرمة يومكم هذا"
    def rep(text, kind="partial", segments=(), position="main"):
        return {"content": text, "text_kind": kind, "text_segments": json.dumps(list(segments)), "text_position": position}
    assert view.pointer_only(rep("بمثله", "same_as"), opening) == "refers"
    assert view.pointer_only(rep("، قَالَ : خَطَبَنَا رَسُولُ اللَّهِ ﷺ يَوْمَ النَّحْرِ ، فَذَكَرَ مَعْنَاهُ"), opening) == "refers"
    assert view.pointer_only(rep("فَذَكَرَ مِثْلَهُ ، غَيْرَ أَنَّهُ قَالَ : يَوْمَ عَرَفَةَ"), opening) == "differs"
    # The saying's own words, even behind a «فذكره», are the saying.
    assert view.pointer_only(rep("فذكره وقال فإن دماءكم وأموالكم وأعراضكم عليكم حرام"), opening) is None
    assert view.pointer_only(rep("قال : إِنَّ دِمَاءَكُمْ وَأَمْوَالَكُمْ حَرَامٌ", "full", [["quoted", 8, 30]]), opening) is None
    # A long story around the pointer can tell the saying in other words.
    assert view.pointer_only(rep("فذكره " + "و" * 10, segments=[["frame", 0, 240]]), opening) is None
    # A few words from later in the record that share nothing with the saying.
    assert view.pointer_only(rep("ولم يذكر سفيان", "full", position="post"), opening) == "part"
    assert view.pointer_only(rep("ولم يذكر سفيان", "full"), opening) is None
    assert view.pointer_only({"content": "بمثله"}, opening) is None


def test_the_first_row_line_explains_people_the_lead_does_not_count():
    def story(people, n_comp):
        nodes = {"P": {"kind": "prophet", "layer": 0}}
        teachers = {}
        for node, kind, layer, teacher in people:
            nodes[node] = {"kind": kind, "layer": layer}
            teachers[node] = [(1, teacher)]
        return {"nodes": nodes, "teachers": teachers}, {"companions": n_comp}
    direct = [(f"r{n}", "narrator", 1, "P") for n in range(6)]
    s, record = story(direct + [("u1", "ucomp", 1, "P"), ("r9", "narrator", 1, "r0")], 6)
    assert view.first_row_note(s, record) == ("The tree’s first row holds 8 people: the 6 companions counted above, "
                                              "1 unnamed companion, and 1 who heard it from another companion "
                                              "rather than from the Prophet.")
    s, record = story(direct[:2] + [("r9", "narrator", 1, "r20"), ("r20", "narrator", 2, "r0")], 2)
    assert view.first_row_note(s, record) == ("The tree’s first row holds 3 people: the 2 companions named above and "
                                              "1 who heard it from another narrator rather than from the Prophet.")
    s, record = story(direct[:1] + [("r9", "narrator", 1, "r0")], 1)
    assert view.first_row_note(s, record).startswith("The tree’s first row holds 2 people: the companion named above and 1")
    s, record = story(direct, 6)
    assert view.first_row_note(s, record) is None
    assert view.first_row_note(None, record) is None


def test_a_headline_never_stops_where_someone_starts_to_speak():
    from itibar.site.headline import short_title, split_title
    counsel = ("Religion is sincere counsel. They said: To whom, O Messenger of Allah? He said: To Allah, His Book, "
               "His Messenger, the leaders of the Muslims and their common folk")
    heads = {
        counsel: "Religion is sincere counsel.",                                   # 397/711600: the sentence before
        "For the traveler, three days and their nights, and for the resident, a day and a night": "For the traveler",
        "He took al-Ḥasan and al-Ḥusayn by the hand and said: Whoever loves me and these two, their father and mother, "
        "will be with me in my rank…": "He took al-Ḥasan and al-Ḥusayn by the hand",  # the narrative before "and said"
        "The Messenger of Allah ﷺ said: Whoever believes in Allah and the Last Day, let him speak good or keep silent":
            "The Messenger of Allah ﷺ said: Whoever believes in Allah and the Last Day",  # on to the next clause
        "I came to Ubayy b. Kaʿb and said: O Abū al-Mundhir, which verse of the Book of Allah is greatest? He said: "
        "Allah and His Messenger know best": "I came to Ubayy b. Kaʿb",            # "b." is part of a name
        "If we left this door for women—Nāfiʿ said: Ibn ʿUmar did not enter through it until he died":
            "If we left this door for women",
        # "called" here is the call to prayer, and "what … says" gives the words: neither leaves anything hanging.
        "When the prayer is called, there is no prayer except the obligatory one": "When the prayer is called",
        "The angels attend the dying and say Amen to what his family says, for the gaze follows the spirit when it "
        "leaves": "The angels attend the dying and say Amen to what his family says",
        # An opening the source itself cuts off at "Thābit said…".
        "Nothing in the world was dearer to me than the palm of the Messenger of Allah ﷺ. Thābit said…":
            "Nothing in the world was dearer to me than the palm of the Messenger of Allah ﷺ.",
        "Listen to what your master says": "Listen to what your master says",
    }
    for text, expected in heads.items():
        head, rest = split_title(text)
        assert head == expected, text
        # Nothing is dropped: the headline and the rest are the whole opening.
        assert text.startswith(head) and (rest == "" if head == text else text.endswith(rest))
    assert short_title(counsel) == "Religion is sincere counsel…"
    assert short_title("Listen to what your master says") == "Listen to what your master says"
    assert split_title(None) == (None, "")


def test_a_saying_page_gives_the_whole_english_opening_beside_the_arabic(tmp_path):
    from itibar.site.headline import split_title
    from itibar.site.pages import Pages
    english = ("Religion is sincere counsel. They said: To whom, O Messenger of Allah? He said: To Allah, His Book, "
               "His Messenger, the leaders of the Muslims and their common folk")
    arabic = "الدين النصيحة قالوا لمن يا رسول الله قال لله ولكتابه ولرسوله ولأئمة المسلمين وعامتهم"
    head, rest = split_title(english)

    def page(**context):
        folder = Pages(tmp_path).page("reports/397/711600", "report.html", head, lazy=True, declared=[],
                                      report={"group_id": "397/711600", "status": "ok", "n_chains": 3,
                                              "cluster_key": 5, "theme": 397},
                                      opening=arabic, title_source="machine", pointer="refers", has_text=True,
                                      glance={"sentences": [], "shell_sentences": []}, **context)
        return (folder / "index.html").read_text()

    html = page(title_en=english, title_head=head, title_rest=rest)
    assert "<h1 class=title-en>Religion is sincere counsel.</h1>" in html
    pair = html[html.index("<div class=opening-pair>"):html.index("</div>", html.index("<div class=opening-pair>"))]
    assert english in pair and arabic in pair
    # A headline that is the whole opening is not repeated.
    html = page(title_en="Religion is sincere counsel", title_head="Religion is sincere counsel", title_rest="")
    assert "opening-pair" not in html and html.count("Religion is sincere counsel") == 2   # <title> and <h1>
