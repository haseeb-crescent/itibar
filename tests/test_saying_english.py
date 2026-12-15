import json

import pyarrow.parquet as pq
import pytest

from itibar import opencode_go as go, saying_review as review, translate as tr
from itibar.saying_agreement import hard_flags, readings, screen
from itibar.saying_english import lookup, select
from itibar.site.sayings import SayingCorpus


def test_deduplicate_and_reuse():
    existing = {"source_sha": tr.sha("أ"), "en": "A"}
    index = lookup({"text": {"1": existing}})
    todo, summary = select({"opening": [("أ", {}), ("ب", {}), ("ب", {})],
                            "text": [("ب", {}), ("ج", {})]}, index)
    assert list(todo["opening"]) == [tr.sha("ب")]
    assert list(todo["text"]) == [tr.sha("ج")]
    assert summary["saying_opening"]["reused"] == 2
    assert summary["saying_text"]["missing"] == 2


def test_same_prompt_and_strict_model():
    k = tr.sha("نص")
    batch = [(k, ("نص", {}))]
    _, a = go.payload(go.PRIMARY, "text", batch)
    _, b = go.payload(go.SECOND, "text", batch)
    assert a["messages"][0]["content"] == b["instructions"] == tr.prompt("text")
    assert a["messages"][1]["content"] == b["input"]
    with pytest.raises(RuntimeError, match="mismatch"):
        go.parse({"model": "other"}, go.PRIMARY, batch)
    content = json.dumps({"items": [dict(key=k, source_sha=k, en="Text")]})
    response = dict(model=go.SECOND, output=[dict(type="message", content=[dict(type="output_text", text=content)])])
    assert go.parse(response, go.SECOND, batch)[0] == go.SECOND
    with pytest.raises(ValueError):
        go.parse(response, go.SECOND, [(k, ("آخر", {}))])


def test_flags():
    assert hard_flags("Abū Hurayra b. Mālik said twenty-three", "Abu Hurairah ibn Malik said 23") == []
    assert hard_flags("ʿAlī said three", "ʿUmar said four") == ["names", "numbers"]
    assert hard_flags("he didn't go", "he went") == ["negation"]
    assert hard_flags("he went to the market", "he went") == ["length"]
    rows = screen([(kind, str(i), "one", "two") for kind in ("opening", "text") for i in range(21)],
                  list(range(21)) * 2)
    assert sum("meaning" in r["flags"] for r in rows) == 4
    assert all("numbers" in r["flags"] for r in rows)


def test_resumable_import(tmp_path, monkeypatch):
    keys = [tr.sha(s) for s in "أبجد"]
    todo = {"text": {tr.sha(s): (s, {}) for s in "أبجد"}}
    calls = []

    def fake(model, kind, batch, stop):
        calls.append(model)
        return model, [dict(source_sha=k, en=model) for k, _ in batch]

    monkeypatch.setenv("OPENCODE_API_KEY", "test")
    monkeypatch.setattr(go, "catalog", lambda: None)
    monkeypatch.setattr(go, "request", fake)
    for _ in range(2):
        go.collect(todo, tmp_path)
    assert sorted(calls) == sorted(go.ROUTES)
    data = readings(todo, tmp_path)
    rows = screen([("text", k, "one", "two" if i < 3 else "one") for i, k in enumerate(keys)], [.1, .2, .3, .9])
    decisions = {k: dict(choice=c, reason="test", en="Corrected" if c == "fixed" else "",
                         unsure="check" if c == "fixed" else "")
                 for k, c in zip(keys, ("deepseek", "ember", "fixed"))}
    review.store(rows, data, decisions, tmp_path)
    assert len(pq.read_table(tmp_path / "checks.parquet")) == 3
    assert len(pq.read_table(tmp_path / "agreement.parquet")) == 4
    assert len(pq.read_table(tmp_path / "saying_ember.parquet")) == 4
    assert json.loads((tmp_path / "unsure.jsonl").read_text())["key"] == keys[2]
    corpus = object.__new__(SayingCorpus)
    corpus.readings = lookup(tr.load(tmp_path))
    assert [corpus.en("text", "", s)["model"] for s in "أبجد"] == [
        go.PRIMARY, go.SECOND, review.REFEREE, go.PRIMARY]
    assert corpus.en("text", "", "آخر") is None
