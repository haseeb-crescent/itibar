"""Verdict-word detection (steps 1-2, deterministic; DECISIONS D194).

The word lists and their classes are in config/ilal.yaml `verdict_words`. `find` returns every occurrence of a listed
form in a text (on the skeleton, whole words, with an optional proclitic و ف ب ل, longest forms first, each match
masking what it covers). `classify` reads a verdict's confidence class from the words its label quotes, with the
precedence declines > leaning > firm. `examples` picks, for each form, its first occurrence in the segmented cases
(works in a fixed order) as the config's example quote.
"""

from __future__ import annotations

import re
import sys
from functools import lru_cache

from itibar.ilal import segment
from itibar.ilal.text import _MARK, nfc, skeleton


@lru_cache(maxsize=1)
def _forms() -> tuple[tuple[str, str, re.Pattern], ...]:
    vw = segment.config()["verdict_words"]
    out = []
    for cls in ("firm", "leaning", "declines"):
        for w in vw[cls]:
            f = w["form"]
            out.append((f, cls, re.compile(r"(?:^| )(?:[وفبل])?(" + re.escape(f) + r")(?= |$)")))
    out.sort(key=lambda t: -len(t[0]))
    return tuple(out)


@lru_cache(maxsize=1)
def precedence() -> tuple[str, ...]:
    return tuple(segment.config()["verdict_words"]["precedence"])


def find(text: str) -> list[dict]:
    """Every listed form in `text`: {form, class, start, end, quote} with offsets into `text`."""
    t = nfc(text)
    sk, idx = skeleton(t)
    taken = [False] * len(sk)
    hits = []
    for form, cls, pat in _forms():
        for m in pat.finditer(sk):
            a, b = m.start(1), m.end(1)
            if any(taken[a:b]):
                continue
            for k in range(a, b):
                taken[k] = True
            start, end = idx[a], idx[b - 1] + 1
            while end < len(t) and _MARK.match(t[end]):
                end += 1
            hits.append({"form": form, "class": cls, "start": start, "end": end, "quote": t[start:end]})
    hits.sort(key=lambda h: h["start"])
    return hits


def classify(words: list[str]) -> tuple[str | None, list[str]]:
    """The class read from a verdict's quoted words, and the forms found; (None, []) when no listed form is in them."""
    found = [h for w in words for h in find(w)]
    if not found:
        return None, []
    classes = {h["class"] for h in found}
    for cls in precedence():
        if cls in classes:
            return cls, [h["form"] for h in found]
    return None, []


_ANSWER = re.compile(r"(^| )(فقال|قال ابي|قال ابو زرعه|قالا|قال محمد|قال ابو عيسي|قال ابو الحسن|قال البخاري)( |$)")


def _answer_start(text: str) -> int:
    """Where the critic's answer begins in a case (the first answer formula), or 0 when there is none."""
    sk, idx = skeleton(nfc(text))
    m = _ANSWER.search(sk)
    return idx[m.start(2)] if m else 0


# Forms whose first answer occurrence is not a verdict («إن أولى الناس بإبراهيم» is a verse, «باضطراب لحيته» a beard
# moving, «كأنه شيطان» praise, «إدراك حسن» a man's good sense): their example is the first occurrence whose next words (or, for «اضطراب», the word
# before) match these.
_EXAMPLE_NEXT = {"اولي": r"(بالصواب|بالحق)", "احسبه": r"(وهم|خطا|اخطا|مرسل|موقوف|اراد|غلط|من)",
                 "كانه": r"(اشبه|اصح|وهم|خطا|اراد|مرسل)"}
_EXAMPLE_PREV = {"اضطراب": r"(فيه|حديثه)", "حسن": r"(حديث|اسناد|اسناده|صحيح)"}


def examples() -> dict[str, dict]:
    """For each form, its first occurrence in the cases (works in sources.WORKS order) that stands in the critic's
    answer (after the first answer formula, «فقال», «قال أبي» …) and not in a chain (no «عن» within the next two
    words, no «بن» next: «رواه حسن الحلواني، عن …» and «حديث حسن بن صالح» are names, not grades); for the forms in _EXAMPLE_NEXT and _EXAMPLE_PREV, the
    first such occurrence used as a verdict."""
    out: dict[str, dict] = {}
    for c in segment.read_cases():
        t = nfc(c["text"])
        a0 = _answer_start(t)
        for h in find(t):
            f = h["form"]
            if f in out or h["start"] < a0:
                continue
            nxt = skeleton(t[h["end"]:h["end"] + 40])[0].split()[:2]
            if "عن" in nxt or nxt[:1] in (["بن"], ["ابن"], ["بنت"]):   # in a chain, or a man's name («حسن بن صالح»)
                continue
            if f in _EXAMPLE_NEXT and not re.fullmatch(_EXAMPLE_NEXT[f], (nxt or [""])[0]):
                continue
            prv = skeleton(t[max(0, h["start"] - 25):h["start"]])[0].split()[-1:]
            if f in _EXAMPLE_PREV and not re.fullmatch(_EXAMPLE_PREV[f], (prv or [""])[0]):
                continue
            # the quote shown is the hit with a little context, cut at word boundaries
            a = t.rfind(" ", 0, max(0, h["start"] - 25)) + 1
            b = t.find(" ", min(len(t), h["end"] + 25))
            b = len(t) if b < 0 else b
            out[f] = {"case": c["case_id"], "quote": t[a:b].replace("\n", " ").strip(), "word": h["quote"]}
    return out


def fill_config(path=None) -> int:
    """Write each form's example into config/ilal.yaml (the one-line `- {form: …}` entries), replacing any earlier
    example. Returns how many forms got one."""
    import json
    path = path or segment.CONFIG
    ex = examples()
    lines = path.read_text(encoding="utf-8").split("\n")
    n = 0
    for k, ln in enumerate(lines):
        m = re.match(r'^(\s*- \{form: "([^"]+)", gloss: (".*?"))(, example: .*)?\}$', ln)
        if not m:
            continue
        e = ex.get(m.group(2))
        tail = ""
        if e:
            tail = f', example: {{case: "{e["case"]}", quote: {json.dumps(e["quote"], ensure_ascii=False)}}}'
            n += 1
        lines[k] = m.group(1) + tail + "}"
    path.write_text("\n".join(lines), encoding="utf-8")
    return n


def counts() -> dict[str, dict[str, int]]:
    """Occurrences of each form per work (a census of the raw word, not of verdicts)."""
    out: dict[str, dict[str, int]] = {}
    for c in segment.read_cases():
        for h in find(c["text"]):
            out.setdefault(h["form"], {}).setdefault(c["work"], 0)
            out[h["form"]][c["work"]] += 1
    return out


def main(argv: list[str] | None = None) -> None:
    import json
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "examples":
        print(json.dumps(examples(), ensure_ascii=False, indent=1))
    elif argv and argv[0] == "fill":
        print(f"{fill_config()} forms have an example in config/ilal.yaml")
    elif argv and argv[0] == "counts":
        print(json.dumps(counts(), ensure_ascii=False, indent=1))
    else:
        print("usage: python -m itibar.ilal.words examples|fill|counts", file=sys.stderr)


if __name__ == "__main__":
    main()
