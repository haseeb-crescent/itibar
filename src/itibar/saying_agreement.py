"""Pre-registered semantic and factual disagreement screen (D258)."""
import json
import math
import os
import re
import subprocess
import unicodedata
from collections import Counter

from itibar import paths, translate as tr
from itibar.opencode_go import PRIMARY, SECOND, connect

SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
NUMBERS = {word: i for i, word in enumerate(SMALL)}
NUMBERS.update({word: 10 * i for i, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)})
OTHER = dict(zip("first second third fourth fifth sixth seventh eighth ninth tenth".split(), range(1, 11)))
OTHER.update(once=1, twice=2, thrice=3, half=.5, quarter=.25)
NEGATIVE = re.compile(r"\b(?:not|no|none|nobody|nothing|nowhere|never|neither|nor|without|cannot)\b|n['’]t\b", re.I)
COMMON = set("""A An And As At After Before By But Do Did For From Have Has He His Here How I If In Indeed It
Its Let My No Not O On Once One Our People Say She So Some That The Then There They Their This Those To
We Were What When Where Which Who Whoever Why With You Your Narrated Reported Said Asked While During
May Be Is Are Can Shall Will Such All Any Each Upon Verily Whether Had Was Messenger Prophet Lord Peace
God Allah Him Me Us""".split())


def numbers(text):
    tokens = re.findall(r"\d+(?:\.\d+)?(?:st|nd|rd|th)?|[a-z]+|[.,;]", re.sub(r"(?<=\d),(?=\d{3}\b)", "", text.lower()))
    values = []
    n, total = None, 0
    for i, word in enumerate(tokens + ["."]):
        if word in NUMBERS:
            value = NUMBERS[word]
            if n is not None and not (n >= 100 or n >= 20 and n % 10 == 0 and value < 10):
                values.append(total + n)
                n, total = None, 0
            n = (n or 0) + value
        elif word == "hundred":
            n = (n or 1) * 100
        elif word in ("thousand", "million"):
            total += (n or 1) * (1000 if word == "thousand" else 1000000)
            n = None
        elif word == "and" and (total or (n or 0) >= 100) and i + 1 < len(tokens) and tokens[i + 1] in NUMBERS:
            continue
        else:
            if total or n is not None:
                values.append(total + (n or 0))
                n, total = None, 0
            if word in OTHER:
                values.append(OTHER[word])
            elif word[0].isdigit():
                values.append(float(re.sub("(st|nd|rd|th)$", "", word)))
    return Counter(values)


def names(text):
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    plain = re.sub(r"\b(?:b\.|bin\b|ibn\b)", "Ibn", plain)
    plain = re.sub(r"[’']s\b", "", plain)
    plain = re.sub(r"[ʿʾ‘’']", "", plain)
    plain = re.sub(r"\b(?:bt\.|bint\b)", "Bint", plain)
    plain = re.sub(r"\bAbd\s+Allah\b", "Abdullah", plain)
    plain = re.sub(r"\bAl-", "al-", plain)
    result = []
    for word in re.findall(r"\b[A-Z][a-zA-Z]+\b", plain):
        if word in COMMON or word.lower() in NUMBERS or word.lower() in OTHER:
            continue
        word = word.lower().replace("ai", "ay").replace("ou", "u").replace("ee", "i").replace("oo", "u")
        result.append(re.sub("ah$", "a", re.sub(r"([aeiou])\1", r"\1", word)))
    return result


def hard_flags(a, b):
    flags = []
    if names(a) != names(b):
        flags.append("names")
    if numbers(a) != numbers(b):
        flags.append("numbers")
    if bool(NEGATIVE.search(a)) != bool(NEGATIVE.search(b)):
        flags.append("negation")
    lengths = [len(x.split()) for x in (a, b)]
    if min(lengths) * 3 < max(lengths) * 2:
        flags.append("length")
    return flags


def screen(pairs, scores):
    rows = []
    for (kind, digest, a, b), score in zip(pairs, scores, strict=True):
        if not math.isfinite(score):
            raise ValueError(digest)
        rows.append(dict(kind=kind, key=digest, source_sha=digest, similarity=score, flags=hard_flags(a, b)))
    for kind in ("opening", "text"):
        ranked = sorted((r for r in rows if r["kind"] == kind), key=lambda r: (r["similarity"], r["key"]))
        for row in ranked[:math.ceil(len(ranked) / 20)]:
            row["flags"].append("meaning")
    return rows


def readings(todo, work, partial=False):
    db = connect(work)
    result = {}
    try:
        for kind, entries in todo.items():
            prompt = tr.prompt_sha(kind)
            for model in (PRIMARY, SECOND):
                rows = db.execute("SELECT digest,en,created,model FROM readings WHERE model=? AND kind=? AND prompt=?",
                                  (model, kind, prompt))
                for digest, en, created, served in rows:
                    if digest in entries:
                        result[model, digest] = dict(key=digest, source_sha=digest, en=en, created=created,
                            source=entries[digest][0], producer="cli:opencode-go", model=served, prompt_sha=prompt)
    finally:
        db.close()
    if not partial and len(result) != 2 * sum(map(len, todo.values())):
        raise ValueError("Both complete Go readings are required before comparison")
    return result


def compare(todo, data, work):
    pairs = [(kind, key, data[PRIMARY, key]["en"], data[SECOND, key]["en"])
             for kind, entries in todo.items() for key in sorted(entries)]
    content = json.dumps([p[2:] for p in pairs])
    source = work / "pairs.json"
    target = work / (tr.sha(content) + ".scores")
    if not target.exists():
        source.write_text(content)
        temp = target.with_suffix(".tmp")
        subprocess.run(["nice", "-n", "19", "uv", "run", "--no-project", "--python", "3.12",
                        "--with", "transformers==5.14.1", "--with", "torch==2.14.1",
                        "python", "-m", "itibar.saying_e5", str(source.resolve()), str(temp.resolve())],
                       check=True, cwd=paths.ROOT, env={**{k: v for k, v in os.environ.items() if k != "OPENCODE_API_KEY"},
                                                     "PYTHONPATH": str(paths.ROOT / "src"),
                                                     "ITIBAR_OUT_DIR": str(paths.OUT_DIR)})
        temp.replace(target)
    return screen(pairs, json.loads(target.read_text()))
