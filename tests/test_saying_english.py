import json

import pyarrow.parquet as pq
import pytest

from itibar import opencode_go as go, saying_import as ship, translate as tr
from itibar.saying_agreement import display, rank, readings, screen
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
    assert go.payload("text", batch).startswith(tr.prompt("text") + "\n\n")
    content = json.dumps({"items": [dict(key=k, source_sha=k, en="Text")]})
    info = dict(role="assistant", providerID="opencode-go", modelID=go.SECOND, agent="translate")
    response = dict(messages=[dict(info=info, parts=[dict(type="text", text=content)])])
    assert go.parse(response, go.SECOND, batch)[0] == go.SECOND
    with pytest.raises(RuntimeError, match="mismatch"):
        go.parse(response, go.PRIMARY, batch)
    with pytest.raises(ValueError):
        go.parse(response, go.SECOND, [(k, ("آخر", {}))])


def test_resumable_import(tmp_path, monkeypatch):
    keys = [tr.sha(s) for s in "أبجد"]
    todo = {"text": {tr.sha(s): (s, {}) for s in "أبجد"}}
    calls = []

    def fake(model, kind, batch, stop, cwd):
        config = json.loads((cwd / "opencode.json").read_text())
        assert config["agent"]["translate"]["permission"] == {"*": "deny"}
        calls.append(model)
        return model, [dict(source_sha=k, en=model) for k, _ in batch]

    monkeypatch.setattr(go, "catalog", lambda: None)
    monkeypatch.setattr(go, "request", fake)
    for _ in range(2):
        go.collect(todo, tmp_path)
    assert sorted(calls) == sorted(go.ROUTES)
    data = readings(todo, tmp_path)
    del data[go.PRIMARY, keys[-1]]
    monkeypatch.setattr("itibar.saying_agreement.similarities", lambda pairs, work: [.96] * len(pairs))
    rows = screen(todo, data, tmp_path)
    decisions = {k: dict(choice=c, reason="test", en="Corrected" if c == "fixed" else "",
                         unsure="check" if c == "fixed" else "", digest="abc")
                 for k, c in zip(keys, ("deepseek", "ember", "fixed"))}
    selected = ship.choose(rows, data, decisions, {}, tmp_path)
    ship.store(rows, data, decisions, {}, selected, tmp_path)
    assert len(pq.read_table(tmp_path / "checks.parquet")) == 3
    assert len(pq.read_table(tmp_path / "agreement.parquet")) == 4
    assert len(pq.read_table(tmp_path / "saying_ember.parquet")) == 4
    assert json.loads((tmp_path / "unsure.jsonl").read_text())["key"] == keys[2]
    corpus = object.__new__(SayingCorpus)
    corpus.readings = lookup(tr.load(tmp_path))
    assert [corpus.en("text", "", s)["model"] for s in "أبجد"] == [
        go.PRIMARY, go.SECOND, ship.HISTORICAL_MODEL, go.SECOND]
    assert corpus.en("text", "", "آخر") is None


def test_screen_boundaries_and_limit():
    rows = [dict(key=str(i), kind="text", similarity=i/1000, retry=False) for i in range(501)]
    rows += [dict(key="a", kind="opening", similarity=.85, retry=False),
             dict(key="b", kind="text", similarity=None, word_ratio=.7, retry=False),
             dict(key="c", kind="text", similarity=.90, retry=False)]
    rank(rows)
    assert sum(r["retry"] for r in rows) == 500
    assert rows[500]["flag"] == "similarity" and not rows[500]["retry"]
    assert all("flag" not in r for r in rows[-3:])
    assert display(r"\u02bfAl\u012b") == "ʿAlī"


def test_repair_once_and_test_against_either_reading(tmp_path, monkeypatch):
    todo = {"opening": {}, "text": {tr.sha(str(i)): (str(i), {}) for i in range(10)}}
    data = {(model, k): dict(source_sha=k, source=s, en="old", model=model)
            for k, (s, _) in todo["text"].items() for model in go.ROUTES}
    last = tr.sha("two words")
    todo["text"][last] = ("two words", {})
    data[go.SECOND, last] = dict(source_sha=last, source="two words", en="short", model=go.SECOND)
    monkeypatch.setattr("itibar.saying_agreement.similarities", lambda pairs, work: [.8] * len(pairs))
    rows = screen(todo, data, tmp_path)
    assert rows[-1]["flag"] == "word_ratio"
    calls = []

    def fake(model, kind, batch, stop, cwd):
        calls.append(len(batch))
        return model, [dict(key=k, source_sha=k, en="replacement") for k, _ in batch]

    monkeypatch.setattr(go, "request", fake)
    monkeypatch.setattr(go, "catalog", lambda: None)
    monkeypatch.setattr(go, "require_free_ember", lambda: None)
    for _ in range(2):
        retries = ship.repair(rows, todo, tmp_path, "ember")
    assert sorted(calls) == [1, 10]
    monkeypatch.setattr(ship, "similarities", lambda pairs, work: [.7, .9] * 10 + [.89])
    selected = ship.choose(rows, data, {}, retries, tmp_path)
    assert len(selected) == 10 and last not in selected
    assert {r["en"] for r in selected.values()} == {"Replacement"}


def test_stale_source_never_shown(tmp_path):
    k = tr.sha("أ")
    tr.write("saying_text", {k: dict(key=k, source_sha=k, source="ب", en="Stale")}, tmp_path)
    assert tr.load(tmp_path)["saying_text"] == {}


def test_provider_retry_checks_all_attempts():
    k = tr.sha("نص")
    batch = [(k, ("نص", {}))]
    info = dict(role="assistant", providerID="opencode-go", modelID=go.PRIMARY, agent="translate")
    first = dict(info=dict(info, finish="unknown"), parts=[dict(type="reasoning")])
    result = json.dumps({"items": [dict(key=k, source_sha=k, en="Text")]})
    last = dict(info=dict(info, finish="stop"), parts=[dict(type="text", text=result)])
    session = dict(messages=[first, last])
    assert go.parse(session, go.PRIMARY, batch)[0] == go.PRIMARY
    first["info"]["modelID"] = go.SECOND
    with pytest.raises(RuntimeError, match="mismatch"):
        go.parse(session, go.PRIMARY, batch)


def test_short_reading_recovery_and_verdict_priority(tmp_path, monkeypatch):
    source = " ".join(["نص"] * 10)
    key = tr.sha(source)
    row = dict(key=key, kind="text", word_ratio=.1, retry=True)
    first = dict(source=source, source_sha=key, model=go.SECOND, en="x")
    retry = dict(first, en=", : he alone narrated it in this form")
    data = {(go.SECOND, key): first}
    monkeypatch.setattr(ship, "similarities", lambda pairs, work: [.2] * len(pairs))
    assert ship.choose([row], data, {}, {key: retry}, tmp_path)[key]["en"] == "He alone narrated it in this form"
    assert retry["en"].startswith(", :")
    data[go.PRIMARY, key] = dict(first, model=go.PRIMARY)
    d = dict(choice="fixed", en="“the earlier correction”", digest="abc")
    row["word_ratio"] = None
    monkeypatch.setattr(ship, "similarities", lambda pairs, work: [.98] * len(pairs))
    selected = ship.choose([row], data, {key: d}, {key: retry}, tmp_path)
    assert selected[key]["en"] == "“The earlier correction”"
    assert row["model"] == ship.HISTORICAL_MODEL
