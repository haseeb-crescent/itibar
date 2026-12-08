"""Compilers' notes on hand-checked records (D175): the stated difference stops at the note and never runs into the
next source's name or text. The records are the corpus's own, with their mentions, chains and companions, so the
parse is the one `make text` runs; `expect` was read off each record by hand."""
import json
from pathlib import Path

import pytest

from itibar.text import versions as V

CASES = json.loads((Path(__file__).parent / "fixture" / "note_cases.json").read_text())


def _notes(c: dict) -> list[tuple[str, str]]:
    comp = set(c["companions"])
    ctx = {"gaps": set(c["gaps"]), "is_comp": lambda r: r in comp,
           "companion": {int(k): tuple(v) for k, v in c["sanads"].items() if v is not None}}
    rec = V.Rec(id=c["id"], book_id=c["book_id"], no_inbook=c["id"], group_id=1, type_no=1, nass=c["nass"],
                ms=c["ms"], me=c["me"], mentions=[tuple(m) for m in c["mentions"]],
                chains=[(sid, tuple(r)) for sid, r in c["chains"]], ayas=[])
    out = []
    for v in V.split(rec, ctx):
        out += [(n["type"], n["text"]) for n in json.loads(v["notes"] or "[]")]
    return out


def test_every_note_type_is_covered():
    kinds = " ".join(c["case"] for c in CASES)
    for phrase in ("زاد", "غير أنه قال", "لم يذكر", "مثله", "نحوه"):
        assert phrase in kinds, phrase


@pytest.mark.parametrize("c", CASES, ids=[str(c["id"]) for c in CASES])
def test_note_spans_stop_at_the_note(c):
    got = _notes(c)
    for typ, text in c["expect"]:
        assert (typ, text) in got, (c["case"], got)
    for w in c["never"]:
        assert not any(w in t.split() for _, t in got), (c["case"], got)
