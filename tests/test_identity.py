import gzip
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from itibar import data, identity, lists
from itibar.chains_extra import comparison
from itibar.identity_audit import MizziEvidence
from itibar.identity_fetch import EDITIONS
from itibar.identity_parse import parse
from itibar.mizzi import Name, _route, parse_entry


FIXTURE = Path(__file__).parent / "fixture" / "identity"


def dictionary_fixture(edition):
    with (FIXTURE / f"{edition.key}.jsonl").open(encoding="utf-8") as stream:
        return list(parse(edition, map(json.loads, stream)))


def test_tahdhib_numbered_names_and_editorial_footnotes():
    rows = dictionary_fixture(EDITIONS[0])
    first = next(row for row in rows if row.entry_number == 1)
    assert first.page == 204 and first.death_years == [235, 236]
    assert first.full_name == "أحمد بن إبراهيم بن خالد الموصلي"
    assert ("أبو علي", "kunya") in first.name_forms
    assert first.book_codes == ["دفق"]
    assert [direction for direction, _ in first.relationships] == ["teacher", "student"]
    assert any("أَبُو داود" in q.text for side, q in first.relationships if side == "student")
    assert 205 in first.footnote_pages
    raw = [json.loads(line) for line in (FIXTURE / "tahdhib.jsonl").read_text().splitlines()]
    assert raw[1]["footnotes"] and raw[1]["footnotes"] not in first.text
    error = next(row for row in rows if row.entry_number == 5)
    assert error.section == "errata" and error.is_reference
    assert error.full_name == "أحمد بن إبراهيم التيمي"


def test_tahdhib_kunya_nisba_nickname_and_women():
    rows = dictionary_fixture(EDITIONS[0])
    indexed = next(row for row in rows if row.full_name == "أبوالزعراء الطائي")
    assert indexed.is_reference and indexed.section == "kunya"
    assert indexed.redirects == ["يحيى بن الوليد"] and indexed.book_codes == ["د", "س", "ق"]
    nisba = next(row for row in rows if row.full_name == "الأبار")
    assert nisba.is_reference and nisba.section == "nisba" and nisba.redirects == ["أبو حفص الأبار"]
    nickname = next(row for row in rows if row.full_name == "الأبح")
    assert nickname.is_reference and nickname.section == "nickname"
    assert nickname.redirects == ["حماد بن يحيى السلمي"]
    woman = next(row for row in rows if row.entry_number == 7947)
    assert woman.section == "women_kunya" and woman.full_name == "أم أبان بنت الوازع بن زارع"
    assert woman.book_codes == ["بخ", "د"] and woman.page == 18926
    assert "مطر بن عبد الرحمن" in woman.relationships[1][1].text


def test_jarh_preserves_critical_quotes_and_lists():
    rows = dictionary_fixture(EDITIONS[1])
    margin = next(row for row in rows if row.entry_number == 18)
    assert margin.full_name == "أحمد بن برد الأنطاكي" and margin.page == 448
    volume_eight = [row for row in rows if row.entry_id.startswith("jarh:8:")]
    assert volume_eight[0].page == 3248 and volume_eight[0].entry_number == 1
    assert volume_eight[0].full_name == "محمد بن عبيد الله"
    salih = next(row for row in rows if row.entry_number == 1779)
    assert salih.full_name == "صالح بن صالح بن مسلم بن حي"
    assert salih.page == 1990 and "الجرح والتعديل" in salih.citation
    assert "الشعبي" in salih.relationships[0][1].text
    assert "سفيان الثوري" in salih.relationships[1][1].text
    assert any("ثقة ثقة" in q.text for q in salih.critics)
    assert salih.footnote_pages == [1990]


def test_dictionary_numbering_resets_and_margin_boundaries():
    with (FIXTURE / "parser_boundaries.jsonl").open(encoding="utf-8") as source:
        pages = list(map(json.loads, source))
    tahdhib, jarh = [{row.entry_id: row for row in parse(edition, (
        page for page in pages if page["book_id"] == edition.book_id
    ))} for edition in EDITIONS]
    ramadi = tahdhib["tahdhib:2:155:p538"]
    assert ramadi.death_years == [228, 230]
    assert any("سنة سبع" in s.text for s in ramadi.death_statements)
    assert tahdhib["tahdhib:18:3400:p9059"].full_name == "عبد الرحمن بن يونس بن محمد الرقي"
    assert tahdhib["tahdhib:18:3405:p9067"].full_name == "عبد الرحيم بن داود"
    assert tahdhib["tahdhib:35:8012:p18986"].full_name == "أم معبد"
    tamim = jarh["jarh:2:1754:p845"]
    assert tamim.full_name == "تميم بن أوس الداري أبو رقية الشامي"
    assert "سليم بن عامر" in tamim.relationships[0][1].text
    shumayr = jarh["jarh:7:1547:p3203"]
    assert "ابى على" in shumayr.relationships[0][1].text
    assert "الهمداني" in shumayr.relationships[0][1].text
    assert "هذه الترجمة" not in shumayr.text
    assert 3203 in shumayr.footnote_pages


def test_tuhfa_preserves_repeated_locations_and_distinguishes_mursal():
    text = "[د] حديث. د في السنة (١٧) عن القعنبي، عن أنس به و (١٨) عن محمود بن خالد، عن أنس بمعناه مختصرا"
    e = parse_entry(1, {"page_id": 1, "citation": "test"}, text, ("أنس بن مالك",), (1,))
    assert [(o.chapter, o.location, o.complete) for o in e.occurrences] == [
        ("السنة", "١٧", True), ("السنة", "١٨", True),
    ]
    assert [o.routes[0][0].written for o in e.occurrences] == ["القعنبي", "محمود بن خالد"]
    routes, complete = _route("عن عبد بن حميد، عن أبي العالية أن النبي صلى الله عليه وسلم",
                              ("أبي بن كعب",))
    assert not complete and [n.written for n in routes[0]] == ["عبد بن حميد", "أبي العالية"]


def test_tuhfa_shared_teachers_and_editorial_tails():
    routes, complete = _route("عن محمد بن أحمد وإسحاق بن إبراهيم وأبي قدامة عبيد الله بن سعيد "
                              "ومحمد بن يحيى، أربعتهم عن سفيان، عن أنس به. ك أغفله الحافظ", ("أنس",))
    assert complete and len(routes) == 4
    assert [r[0].written for r in routes] == ["محمد بن أحمد", "إسحاق بن إبراهيم", "أبي قدامة عبيد الله بن سعيد", "محمد بن يحيى"]
    assert all([n.written for n in route[1:]] == ["سفيان", "أنس"] for route in routes)


def test_tuhfa_patronymic_reaches_heading_without_absorbing_the_report_summary():
    text = "عن الزهري، عن إبراهيم بن عبد الله بن حنين، عن أبيه - بقصة النهي عن المعصفر"
    routes, complete = _route(text, ("علي بن أبي طالب", "عبد الله بن حنين"))
    assert complete and len(routes) == 1
    assert routes[0][-2] == Name("أبيه", "عبد الله بن حنين", "heading_patronymic")
    assert routes[0][-1].expanded == "علي بن أبي طالب"
    routes, complete = _route(text, ("علي بن أبي طالب",))
    assert not complete and routes[0][-1].expanded == "أبيه"


def test_named_hearing_keeps_teacher_orientation_and_negation():
    from itibar.chain_decode import name_key
    from itibar.identity_review import named_hearing

    subject = 6155
    names = {name_key("أبي إسحاق"): {subject}, name_key("المسعودي"): {4425}}
    quote = "وقال يحيى بن معين: إنما سمع ابن عيينة من أبي إسحاق بعد ما اختلط."
    assert list(named_hearing(quote, subject, names)) == [("after", "ابن عيينه")]
    assert not list(named_hearing(quote, 4425, names))
    assert not list(named_hearing("قال: ما سمع ابن عيينة من أبي إسحاق بعد ما اختلط.", subject, names))


def test_identity_tables_and_cards_use_fixture_data(tmp_path, monkeypatch):
    source, out = tmp_path / "source", tmp_path / "identity"
    source.mkdir()
    for edition in EDITIONS:
        with gzip.open(source / edition.filename(), "wb") as target:
            target.write((FIXTURE / f"{edition.key}.jsonl").read_bytes())
    connect = data.views
    monkeypatch.setattr(identity.data, "views", lambda: connect(parquet_dir=FIXTURE.parent / "parquet"))
    identity.build(source, out)
    written = {p.stem for p in out.glob("*.parquet")}
    assert written == {"entries", "names", "teachers_students", "links", "cards"}
    assert pq.read_table(out / "cards.parquet").num_rows > 0
    from itibar import identity_gold

    monkeypatch.setattr(identity_gold, "STRATA", ("fixture",))
    monkeypatch.setattr(identity_gold, "COUNT", 1)
    candidates = [{"id": 1, "stratum": "fixture", "compiler": ""}]
    transcript = [{"id": 1, "eligibility": "target",
                   "normalized_written_routes": [["أحمد بن إبراهيم بن خالد"]]}]
    packet = next(identity_gold.target_identity_packets(out, candidates, transcript))
    mentions = packet["routes"][0]
    assert mentions[0]["candidates"][0]["full_name"] == "أحمد بن إبراهيم بن خالد الموصلي"
    assert mentions[0]["candidates"][0]["citation"].endswith("/3722/204)")


def test_target_score_counts_unverified_high_calls_and_written_coverage(tmp_path, monkeypatch):
    from itibar import identity_gold

    monkeypatch.setattr(identity_gold, "STRATA", ("fixture",))
    monkeypatch.setattr(identity_gold, "COUNT", 1)
    candidate_path, labels_path = tmp_path / "candidates.jsonl", tmp_path / "labels.jsonl"
    candidate = {"id": 1, "stratum": "fixture", "sample_rank": 1}
    candidate_path.write_text(json.dumps(candidate) + "\n", encoding="utf-8")
    labels_path.write_text(json.dumps({**candidate, "eligibility": "target", "reason": "fixture",
        "routes": [[{"written": "شيخ", "status": "ungradable", "rawi_id": None, "reason": "unnamed"},
                    {"written": "أنس", "status": "settled", "rawi_id": 2, "reason": "lineage", "citation": "p. 1"}]],
    }) + "\n", encoding="utf-8")
    predictions = tmp_path / "chains.parquet"
    pq.write_table(pa.Table.from_pylist([{"hadith_id": 1, "confidence": "high", "links": [
        {"text": "شيخ", "rawi_id": 3, "confidence": "high"}, {"text": "أنس", "rawi_id": 2, "confidence": "high"},
    ]}]), predictions)

    score = identity_gold.score(candidate_path, labels_path, predictions)
    assert (score["high_correct"], score["high_predictions"], score["high_written_positions"]) == (1, 2, 2)
    assert not score["link_bar"] and score["speaker_bar"]


def test_two_classical_neighbors_resolve_a_homonym():
    # This graph isolates the direction of the two claims. Corpus IDs are
    # projected only once the biography is decided.
    evidence = object.__new__(MizziEvidence)
    evidence.forms = {("قتيبه",): {"student"}, ("سفيان",): {"thawri", "uyayna"}, ("الزهري",): {"teacher"}}
    from collections import defaultdict
    evidence.forward = defaultdict(dict, student={"uyayna": {"student_citation"}},
                                   uyayna={"teacher": {"teacher_citation"}}, thawri={"teacher": {"other"}})
    evidence.backward = defaultdict(dict, uyayna={"student": {"student_citation"}},
                                    teacher={"uyayna": {"teacher_citation"}, "thawri": {"other"}})
    evidence.metadata = {name: (name, "entry_citation") for name in ("student", "thawri", "uyayna", "teacher")}
    evidence.links = {"thawri": 1, "uyayna": 2}
    route = tuple(Name(name, name, "printed") for name in ("قتيبة", "سفيان", "الزهري"))
    resolved = evidence.resolve(route)[1]
    assert resolved["entry_id"] == "uyayna" and resolved["rawi_id"] == 2
    assert resolved["citations"] == ["entry_citation", "student_citation", "teacher_citation"]


def test_switch_and_spelling_and_per_position_recall():
    routes, complete = _route("عن قتيبة، عن أنس به، (ح) وحدثنا مالك، عن أنس به", ("أنس",))
    assert complete
    assert [[n.written for n in route] for route in routes] == [["قتيبة", "أنس"], ["مالك", "أنس"]]
    assert lists.review_normalize("نضّر الله امرءاً") == lists.review_normalize("نضر الله امرأ")
    result = comparison([{"links": [{"rawi_id": 2, "confidence": "high"}], "confidence": "high"}],
                        [(1, 2)], set())
    assert result["speaker_matched"] == 1 and result["compiler_teacher_matched"] == 0


def test_realistic_exclusion_keeps_other_group_members(tmp_path):
    import duckdb
    import pyarrow as pa
    from itibar.chains_extra import realistic_exclusion

    with duckdb.connect() as con:
        con.execute("CREATE TABLE sanads (id BIGINT, hadith_id BIGINT)")
        con.execute("INSERT INTO sanads VALUES (10, 1), (20, 2), (30, 3), (40, 4)")
        con.execute("CREATE TABLE sanad_rawis (sanad_id BIGINT, pos INT, rawi_id BIGINT)")
        con.execute("INSERT INTO sanad_rawis VALUES (10, 0, 100), (10, 1, 101), (20, 0, 100), "
                    "(20, 1, 101), (30, 0, 100), (30, 1, 103), (40, 0, 100), (40, 1, 104)")
        versions = tmp_path / "texts.parquet"
        pq.write_table(pa.table({"version_id": [1, 2, 3, 4, 5], "hadith_id": [1, 2, 3, 4, 5],
                                 "copy_of": [None, None, 1, 3, None]}), versions)
        assert realistic_exclusion(con, {1}, versions) == {1, 2, 3, 4}


def test_lineage_keeps_grandfather_alias_separate_from_collateral_kin():
    from itibar.chain_decode import name_key
    from itibar.identity_parse import first_name

    direct = "محمد بن عبد الرحمن بن المغيرة بن الحارث بن أبي ذئب"
    uncle = first_name("أبو عبد الرحمن المدني خال ابن أبي ذئب")
    short = name_key("ابن أبي ذئب")
    assert short in dict(identity.name_forms(direct))
    assert short not in dict(identity.name_forms(uncle))


def test_hearing_lists_keep_names_with_the_timing_that_governs_them():
    from itibar.identity_review import hearing_lists

    quote = ("فقد ميز الأئمة بعض من سمع منه في صحته ممن سمع منه بعد اختلاطه "
             "فممن سمع منه قديما محمد بن عبد الرحمن بن أبي ذئب قال علي، "
             "وممن سمع منه بعد الاختلاط مالك بن أنس والسفيانان انتهى")
    lists_by_side = list(hearing_lists(quote))
    assert ("before", "محمد بن عبد الرحمن بن ابي ذيب") in lists_by_side
    assert ("after", "مالك بن انس والسفيانان انتهي") in lists_by_side
    assert all("ذيب" not in names for side, names in lists_by_side if side == "after")


def test_source_route_keeps_compiler_teacher_when_header_is_absent():
    from types import SimpleNamespace
    from itibar.audit_external import source_route_offset

    books = SimpleNamespace(transmitter_rawi={1: 17}, compiler_rawi={1: 23})
    assert source_route_offset([17, 23, 31], 1, books) == 2
    assert source_route_offset([23, 31], 1, books) == 1
    assert source_route_offset([31, 47], 1, books) == 0


def test_rajab_continuation_stays_with_its_subject():
    from itibar.identity_review import rajab_sections

    pages = {
        689: {"citation": "689", "text": '"صالح مولى التوأمة"\nومنهم صالح بن نبهان مولى التوأمة اختلط بأخرة.'},
        690: {"citation": "690", "text": 'ومن سمع منه قديماً ابن أبي ذئب، قاله ابن معين.\n'
              '"أبان بن صمعة"\nومنهم أبان بن صمعة:\nذكر يحيى أنه اختلط بأخرة.\n'
              '"محمد بن الفضل السدوسي"\nومنهم محمد بن الفضل السدوسي اختلط في آخر عمره.'},
    }
    names = [("صالح بن نبهان مولى التوأمة", 689, "time"), ("أبان بن صمعة", 690, "time"),
             ("محمد بن الفضل السدوسي", 690, "time")]
    sections = {(subject, cite): text for subject, cite, text in rajab_sections(pages, names)}
    assert "ابن أبي ذئب" in sections[names[0][0], "690"]
    assert "ابن أبي ذئب" not in sections[names[1][0], "690"]
    assert "محمد بن الفضل" not in sections[names[1][0], "690"]
