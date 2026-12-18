import json
from pathlib import Path

import numpy as np

from itibar import audit_external, conditional, config, lists, mudallisin, paths
from itibar.audit_external import Identities
from itibar.chain_decode import Decoder, NarratorIndex, extract, name_key
from itibar.chains_extra import comparison, holdout
from itibar.mizzi import Name, entries
from itibar.mizzi_fetch import validate_page


def test_mizzi_hand_checked_headings_and_books():
    witness = Path(__file__).parent / "fixture" / "audit" / "mizzi_pages.jsonl"
    parsed = {entry.number: entry for entry in entries(witness)}
    # Abyad b. Hammal, Abu Dawud, kitab al-kharaj 36. Two teachers converge.
    first = parsed[1]
    occurrence = first.occurrences[0]
    assert first.page == 6 and first.heading_pages == (5,)
    assert first.heading[0].startswith("أبيض بن حمال")
    assert (occurrence.code, occurrence.chapter, occurrence.location) == ("د", "الخراج", "٣٦")
    assert [route[0].written for route in occurrence.routes] == [
        "قتيبة بن سعيد", "محمد بن المتوكل العسقلاني",
    ]
    # Ubayy through Abu Ayyub, al-Bukhari, kitab al-tahara 108.
    bukhari = parsed[12].occurrences[0]
    assert bukhari.complete and bukhari.code == "خ" and bukhari.location == "١٠٨"
    assert bukhari.routes[0][-2].expanded.startswith("خالد بن زيد أبو أيوب")
    # Al-Tufayl b. Ubayy is a narrator here. The companion's alternative kunya
    # Abu al-Tufayl does not make the two names interchangeable.
    route = parsed[32].occurrences[0].routes[0]
    assert route[-2].expanded.startswith("الطفيل بن أبي بن كعب")
    assert route[-1].expanded.startswith("أبي بن كعب")
    # Anas through Ishaq and al-Awza'i, Muslim, kitab al-fitan 24:1.
    anas = parsed[180]
    assert anas.heading_pages == (258, 265, 274)
    witness = anas.occurrences[0]
    assert witness.complete and (witness.code, witness.chapter, witness.location) == ("م", "الفتن", "٢٤: ١")
    assert [n.expanded.split()[0] for n in witness.routes[0]] == ["منصور", "يحيى", "عبد", "إسحاق", "أنس"]


def test_mizzi_rejected_route_stays_out_of_primary_comparison():
    witness = Path(__file__).parent / "fixture" / "audit" / "mizzi_pages.jsonl"
    rejected = next(entry for entry in entries(witness) if entry.number == 960)
    assert rejected.opening.startswith("ومن الأوهام")
    assert all(occ.scope == "reported_error" and not occ.complete for occ in rejected.occurrences)
    assert 1247 in rejected.references


def test_the_audit_reads_the_chains_as_the_source_has_them(tmp_path, monkeypatch):
    # D269 corrects 320050-320055. The receipts for them quote the source's chains and stop the audit on any other.
    receipts = [row for line in (paths.ROOT / "audit" / "mizzi_confirmed.jsonl").read_text(encoding="utf-8").splitlines()
                if (row := json.loads(line))["sanad_id"] in range(320050, 320056)]
    assert len(receipts) == 6
    path, pages = tmp_path / "receipts.jsonl", tmp_path / "pages.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in receipts), encoding="utf-8")
    pages.write_text("".join(json.dumps({"page_id": page, "text": " ".join(r["quote"] for r in receipts if r["page"] == page)})
                             + "\n" for page in {r["page"] for r in receipts}), encoding="utf-8")
    impact = audit_external.impact
    monkeypatch.setattr(paths, "PARQUET_DIR", paths.FIXTURE_DIR / "parquet")
    monkeypatch.setattr(audit_external, "impact",
                        lambda con, comparisons, source: impact(con, comparisons, path=path, source=pages))
    audit_external.run(source=paths.FIXTURE_DIR / "audit" / "mizzi_pages.jsonl", out=tmp_path / "out")
    changes = [json.loads(line) for line in (tmp_path / "out" / "impact.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(c["group_id"], c["corrected_sanads"]) for c in changes] == [(319, list(range(320050, 320056)))]


def test_mcp_page_traversal_rejects_missing_navigation():
    import pytest
    validate_page({"page_id": 1, "previous_page_id": None, "next_page_id": 2}, 1)
    with pytest.raises(ValueError, match="navigation"):
        validate_page({"page_id": 1, "previous_page_id": None, "next_page_id": 3, "citation": ""}, 1)


def test_switch_and_kunya_on_fixture_narrators(con):
    index = NarratorIndex(con)
    text = "حدثنا قتيبة بن سعيد، ح وحدثنا محمد بن بشار، قالا حدثنا شعبة، عن أبي هريرة، قال: الخبر"
    read = extract(text, 0, len(text), index)
    assert len(read) == 2
    assert read[0].mentions[0].text == "قتيبة بن سعيد"
    assert read[1].mentions[0].text == "محمد بن بشار"
    assert read[0].mentions[1:] == read[1].mentions[1:]
    top = read[0].mentions[-1]
    assert (top.text, top.kind) == ("أبي هريرة", "name")
    assert text[top.start:top.end] == top.text


def test_exact_sparse_decoder_on_fixture(con):
    cfg = config.load("audit_external")
    index = NarratorIndex(con)
    sample, excluded, _ = holdout(con, cfg["holdout"])
    assert sample and sample <= excluded
    decoder = Decoder(index, con, excluded, cfg["confidence"])
    assert not con.sql("""
        SELECT s.id FROM extra_training t JOIN sanads s USING (id)
        JOIN extra_excluded x ON x.id=s.hadith_id LIMIT 1
    """).fetchall()
    a = [0, *[rid for rid, _ in index.candidates(name_key("عبد الله"))[:86]]]
    b = [0, *[rid for rid, _ in index.candidates(name_key("محمد"))[:92]]]
    assert len(a) * len(b) >= 3600
    rng = np.random.default_rng(42)
    for reverse in (True, False):
        expected_scores = rng.integers(0, 10, size=len(b if reverse else a)).astype(float)
        got, predecessor = decoder._step(a, b, False, expected_scores, reverse=reverse)
        matrix = decoder._matrix(a, b)
        if reverse:
            matrix += expected_scores[None, :]
            assert np.allclose(got, matrix.max(axis=1))
            assert np.array_equal(predecessor, matrix.argmax(axis=1))
        else:
            matrix += expected_scores[:, None]
            assert np.allclose(got, matrix.max(axis=0))
            assert np.array_equal(predecessor, matrix.argmax(axis=0))


def test_validation_penalizes_abstentions_and_duplicate_predictions():
    rows = [
        {"links": [{"rawi_id": 3, "confidence": "high"}, {"rawi_id": None, "confidence": "unresolved"}],
         "confidence": "unresolved"},
        {"links": [{"rawi_id": 3, "confidence": "high"}], "confidence": "high"},
    ]
    score = comparison(rows, [(3, 4)], set())
    assert (score["high_named"], score["high_matched"], score["expected"], score["exact"]) == (2, 1, 2, False)


def test_two_family_rows_enter_readers_without_becoming_human(tmp_path, monkeypatch):
    monkeypatch.setattr(lists, "LISTS_DIR", tmp_path)
    (tmp_path / "confirmed.csv").write_text(
        "list,entry,group_id,status,confirmed_by\nkattani,1,319,two_family,two_family\n"
        "kattani,2,320,needs_review,\n")
    tier_path = tmp_path / "mudallisin_confirmed.csv"
    tier_path.write_text("rawi_id,tier,status,confirmed_by\n42,2,two_family,two_family\n43,1,needs_review,\n")
    rules = tmp_path / "conditional_confirmed.csv"
    rules.write_text("rule_id,rawi_id,kind,effect,status\n42:a,42,from_shaykh,level:2,two_family\n")
    assert lists.confirmed() == {("kattani", "1"): [319]}
    assert mudallisin.confirmed_tiers(tier_path) == {42: 2}
    assert conditional.load_rulings(rules)[42][0].status == "two_family"


def test_full_external_name_keeps_patronymic_and_short_form_stays_ambiguous(con):
    identities = Identities(con)
    assert identities.lookup(Name("أنس بن مالك", "أنس بن مالك بن النضر بن ضمضم بن زيد بن حرام", "heading")) == 720
    assert identities.lookup(Name("حميد الأعرج", "حميد الأعرج", "printed")) is None


def test_mizzi_changes_companion_without_standard_musnad_formula():
    witness = Path(__file__).parent / "fixture" / "audit" / "mizzi_pages.jsonl"
    parsed = {entry.number: entry for entry in entries(witness)}
    assert parsed[2081].heading[0].startswith("ثوبان مولى رسول الله")
    assert parsed[2081].heading[-1].startswith("راشد بن سعد")
    assert parsed[10793].heading[0].startswith("عمران بن حصين")
    assert parsed[10793].heading[-1].startswith("حميد الطويل")
