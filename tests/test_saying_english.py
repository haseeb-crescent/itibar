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
    assert go.payload("text", batch).startswith(tr.prompt("text") + "\n\n")
    content = json.dumps({"items": [dict(key=k, source_sha=k, en="Text")]})
    info = dict(role="assistant", providerID="opencode-go", modelID=go.SECOND, agent="translate")
    response = dict(messages=[dict(info=info, parts=[dict(type="text", text=content)])])
    assert go.parse(response, go.SECOND, batch)[0] == go.SECOND
    with pytest.raises(RuntimeError, match="mismatch"):
        go.parse(response, go.PRIMARY, batch)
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


def test_referee_cache_and_model_guard(tmp_path, monkeypatch):
    from pathlib import Path
    import subprocess

    calls = []

    def run(cmd, **kwargs):
        assert "OPENCODE_API_KEY" not in kwargs["env"]
        assert "model_reasoning_effort=low" in cmd
        calls.append(cmd)
        result = dict(choice="deepseek", en="", reason="faithful", unsure="")
        Path(cmd[cmd.index("-o") + 1]).write_text(json.dumps({"abc": result}))
        model = review.REFEREE if len(calls) == 1 else "other"
        return subprocess.CompletedProcess(cmd, 0, stderr="model: " + model)

    monkeypatch.setattr(subprocess, "run", run)
    batch = [dict(key="abc", source="نص", deepseek="text", ember="a text")]
    for _ in range(2):
        assert review.referee("text", batch, tmp_path)[0]["choice"] == "deepseek"
    assert len(calls) == 1
    with pytest.raises(RuntimeError, match="model mismatch"):
        review.referee("opening", batch, tmp_path)


def test_stale_source_never_shown(tmp_path):
    k = tr.sha("أ")
    tr.write("saying_text", {k: dict(key=k, source_sha=k, source="ب", en="Stale")}, tmp_path)
    assert tr.load(tmp_path)["saying_text"] == {}


def test_hard_fact_variants():
    from itibar.saying_agreement import numbers, names
    assert numbers("two thousand three hundred and five") == numbers("2,305")
    assert names("ʿAbd Allāh b. ʿUmar") == names("Abdullah ibn Umar")
    assert names("Zaynab bt. ʿAlī") == names("Zaynab bint Ali")
    assert names("ʿAlī b. ʿUmar") != names("ʿUmar b. ʿAlī")


def test_early_review_is_not_repeated(tmp_path, monkeypatch):
    data = {(model, key): dict(source="نص", en=model) for model in go.ROUTES for key in ("a", "b")}
    calls = []

    def fake(kind, batch, work):
        calls.extend(row["key"] for row in batch)
        return [dict(key=row["key"], choice="deepseek", en="", unsure="", reason="ok") for row in batch]

    monkeypatch.setattr(review, "referee", fake)
    rows = [dict(key="a", kind="text", flags=["numbers"]), dict(key="b", kind="text", flags=[])]
    assert set(review.judge(rows, data, tmp_path)) == {"a"}
    for r in rows:
        r["flags"].append("meaning")
    assert set(review.judge(rows, data, tmp_path)) == {"a", "b"}
    assert calls == ["a", "b"]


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
