"""The two layers of a text (DECISIONS D124).

The raw layer is `hadiths.nass` itself: every token keeps its [start, end) offsets into it, so any span the layer
reports can be cut out of the source. The comparison layer is what versions are compared on:

  1. Unicode NFC (98% of the source puts a vowel before the shadda; NFC fixes the order), then
  2. vowel marks, Quranic annotation marks and tatweel are removed, because modern editors added them;
  3. letter variants are unified: أ إ آ ٱ -> ا, ى -> ي, ة -> ه, and every hamza seat ؤ ئ ء -> ء (so رءوس and رؤوس,
     مسئول and مسؤول, يقرءون and يقرؤون are one spelling), ک -> ك, ی -> ي, the ligature ﷲ -> الله, and مائة -> مئة;
  4. blessing formulas are marked and left out: ﷺ, صلى الله عليه (وآله) وسلم and its variants, عليه الصلاة والسلام,
     رضي الله عنه/عنها/عنهما/عنهم, عليه السلام after a prophet's or angel's name or after النبي, and the divine
     eulogies after the name of God (عز وجل, تعالى, تبارك وتعالى, سبحانه وتعالى, جل وعلا, جل ثناؤه, جل ذكره);
  5. editorial apparatus is marked as noise and left out: verse numbers «{ 88 }», the editors' «سورة البقرة آية 196»
     after a Quranic quotation, footnote and page markup («L8621», «@ 6: 21 @», «##»), digits and Latin letters;
  6. punctuation separates tokens and is dropped.

A run of three or more dots (or «…») is a lacuna marker in the edition: it becomes a token of kind `lacuna`, which
the comparison layer drops but the alignment reads as "not covered" (D138). Vowel marks and blessing formulas can
therefore never be a variant: they are not in the comparison layer at all.

`ana` is the form given to the morphological analyzer: NFC, marks stripped, letters *not* unified (the analyzer
needs ة, ى and the hamza seat).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

VERSION = 1

# vowels, shadda, sukun, superscript alef, Quranic small marks, extended-A marks, tatweel
_MARKS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۭ࣓-ࣿـ]")
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "ء", "ئ": "ء",
                          "ک": "ك", "ی": "ي", "ي": "ي"})
_SEP = r"\s،,:؛.؟!?\"“”‘’'(){}\[\]«»/\\\-–—_+=@#&^%*;~|<>0-9٠-٩A-Za-z…"
_TOKEN = re.compile(f"[^{_SEP}]+")
_DIGIT = re.compile(r"[0-9٠-٩]")
_ARABIC = re.compile("[ء-يٱکیﷲﷺﷻ]")
BLESSING_CHARS = {"ﷺ", "ﷻ", "﵀", "﵁", "﵂", "﵃", "﵄", "﵅", "﵆", "﵇",
                  "﵍", "﵎", "﵏"}
_MIA = re.compile(r"^([وفبل]?)ماء(ه|تين|تان|تي|تا|ءه)$")


def _dia(word: str) -> str:
    """A regex matching `word` with optional vowel marks after each letter (for editorial phrases in raw text)."""
    return "".join(re.escape(c) + "[ً-ٰٟ]*" for c in word)


_NOISE = re.compile("|".join([
    r"\{\s*[0-9٠-٩]+\s*\}",                                             # verse number «{ 88 }»
    _dia("سورة") + r"\s+(?:[^\s\d{}،,:.]+\s+){1,2}" + _dia("آية") + r"\s*[0-9٠-٩]+(?:\s*[-–]\s*[0-9٠-٩]+)?",
    r"L[0-9]+",                                                          # footnote markup
    r"@[^@\n]{0,16}@",                                                   # page markup «@ 6: 21 @»
    r"#+",
    r"\(\s*[0-9٠-٩]+\s*\)",
]))
_LACUNA = re.compile(r"(?:\.\s*){3,}|…+")


def strip_marks(s: str) -> str:
    return _MARKS.sub("", unicodedata.normalize("NFC", s))


def unify(s: str) -> str:
    """Letter unification on a mark-free string (step 3)."""
    s = s.replace("ﷲ", "الله").translate(_LETTERS)
    m = _MIA.match(s)
    if m:
        s = m.group(1) + "مء" + m.group(2)
    return s


def cmp_form(s: str) -> str:
    """The comparison form of one raw token (steps 1-3)."""
    return unify(strip_marks(s))


def normalize_text(s: str) -> str:
    """The comparison layer of a whole string, without blessing or noise removal (for search patterns)."""
    return " ".join(cmp_form(t) for t in _TOKEN.findall(s or "") if _ARABIC.search(t))


@dataclass(slots=True)
class Tok:
    start: int          # offsets into the string given to tokens() plus `base` (into hadiths.nass)
    end: int
    raw: str
    cmp: str            # comparison form; "" for blessing, noise and lacuna tokens
    ana: str            # analyzer form (marks stripped, letters not unified)
    kind: str           # word | blessing | noise | lacuna
    quran: bool = False


# ---------------------------------------------------------------- blessing formulas (step 4)

def _seqs(*phrases: str) -> list[tuple[str, ...]]:
    return [tuple(normalize_text(p).split()) for p in phrases]


PROPHET_BLESSINGS = _seqs(
    "صلى الله عليه وسلم", "صلى الله عليه وآله وسلم", "صلى الله عليه وعلى آله وسلم", "صلى الله عليه وآله",
    "صلى الله عليه وعلى آله وصحبه وسلم", "صلى الله عليه وآله وصحبه وسلم", "صلى الله عليه وسلم تسليما",
    "صلى الله تعالى عليه وسلم", "صلى الله عليه وسلم وآله", "صلى الله عليه وسلم وعلى آله",
    "صلوات الله عليه", "صلوات الله وسلامه عليه", "صلوات الله عليه وسلامه", "عليه الصلاة والسلام",
    "عليه أفضل الصلاة والسلام", "عليه الصلاة والسلام والتحية", "صلى الله عليه وسلم وشرف وكرم",
    "صليالله عليه وسلم", "صلي الله عليه وسلم", "صلى الله عليهوسلم", "صلى الله عليه و سلم",
    "صلى الله عليه وآله و سلم", "صلى الله عليه وعلى آله و سلم", "صلى اللهعليه وسلم", "صلىالله عليه وسلم",
)
COMPANION_BLESSINGS = _seqs(
    "رضي الله عنه", "رضي الله عنها", "رضي الله عنهما", "رضي الله عنهم", "رضي الله عنهن", "رضي الله تعالى عنه",
    "رضي الله تعالى عنها", "رضي الله تعالى عنهما", "رضي الله تعالى عنهم", "رضى الله عنه", "رضوان الله عليه",
    "رضوان الله عليهم", "رضوان الله عليها", "رضوان الله تعالى عليه", "رضوان الله عليهما",
    "كرم الله وجهه",
)
# «عليه السلام» is content in «فرد عليه السلام»; it is a formula only after these names (D124)
SALAM = _seqs("عليه السلام", "عليها السلام", "عليهما السلام", "عليهم السلام", "عليه الصلاة والسلام")
SALAM_AFTER = set(normalize_text(
    "النبي نبي الله رسول الله رسوله محمد آدم نوح إبراهيم إسماعيل إسحاق يعقوب يوسف موسى هارون داود سليمان عيسى "
    "يحيى زكريا إلياس إدريس يونس أيوب شعيب صالح هود لوط الخضر جبريل جبرائيل جبرئيل ميكائيل ميكال إسرافيل عزرائيل "
    "مريم علي فاطمة الحسن الحسين ذو القرنين لقمان الأنبياء الملائكة المرسلين").split())
DIVINE_EULOGIES = _seqs(
    "عز وجل", "تعالى", "تبارك وتعالى", "سبحانه وتعالى", "سبحانه", "جل وعلا", "جل ثناؤه", "جل ذكره", "عز ذكره",
    "جل جلاله", "تقدست أسماؤه", "جل وعز", "عز وعلا", "تعالى ذكره", "تبارك اسمه", "جل اسمه",
)
GOD = set(normalize_text("الله ربه ربي ربك ربنا ربكم ربهم ربها اللهم والله بالله لله فالله تالله").split())


def _match_at(cmps: list[str], i: int, seqs: list[tuple[str, ...]]) -> int:
    """Length of the longest phrase in `seqs` that starts at cmps[i] (0 if none)."""
    best = 0
    for s in seqs:
        n = len(s)
        if n > best and tuple(cmps[i:i + n]) == s:
            best = n
    return best


def mark_blessings(toks: list[Tok]) -> None:
    """Mark blessing formulas among the word tokens (kind -> 'blessing', cmp -> ''). A formula inside a Quranic
    quotation is kept (رضي الله عنهم ورضوا عنه is the Quran's wording)."""
    words = [k for k, t in enumerate(toks) if t.kind == "word"]
    cmps = [toks[k].cmp for k in words]
    i = 0
    while i < len(words):
        t = toks[words[i]]
        n = 0
        if not t.quran:
            n = _match_at(cmps, i, PROPHET_BLESSINGS) or _match_at(cmps, i, COMPANION_BLESSINGS)
            if not n and i > 0 and cmps[i - 1] in SALAM_AFTER:
                n = _match_at(cmps, i, SALAM)
            if not n and i > 0 and (cmps[i - 1] in GOD or toks[words[i - 1]].kind == "blessing" and i > 1
                                    and cmps[i - 2] in GOD):
                n = _match_at(cmps, i, DIVINE_EULOGIES)
                # «تعالى» alone after God is a eulogy; «تعالوا» or «تعال» are not matched by the phrase list
        if n:
            for j in range(i, i + n):
                tk = toks[words[j]]
                tk.kind, tk.cmp = "blessing", ""
            i += n
        else:
            i += 1


# ---------------------------------------------------------------- tokens

def tokens(text: str, base: int = 0, quran: list[tuple[int, int]] | tuple = ()) -> list[Tok]:
    """Raw tokens of `text` with offsets `base + i` into the source string. `quran`: [start, end) spans (in the
    same offsets as the result) of Quranic quotations (hadith_ayas)."""
    text = text or ""
    noise = [(m.start(), m.end()) for m in _NOISE.finditer(text)]
    out: list[Tok] = []
    for m in _LACUNA.finditer(text):
        out.append(Tok(base + m.start(), base + m.end(), m.group(0), "", "", "lacuna"))
    ni = 0
    for m in _TOKEN.finditer(text):
        a, b = m.start(), m.end()
        raw = m.group(0)
        while ni < len(noise) and noise[ni][1] <= a:
            ni += 1
        in_noise = ni < len(noise) and noise[ni][0] < b and a < noise[ni][1]
        if in_noise:
            out.append(Tok(base + a, base + b, raw, "", "", "noise"))
            continue
        if any(c in BLESSING_CHARS for c in raw):
            # ﷺ may be glued to a word («النبيﷺ»): split it off
            parts = re.split("([ﷺﷻ﵀-﵏])", raw)
            off = a
            for p in parts:
                if not p:
                    continue
                if p in BLESSING_CHARS:
                    out.append(Tok(base + off, base + off + len(p), p, "", "", "blessing"))
                elif _ARABIC.search(p):
                    ana = strip_marks(p)
                    out.append(Tok(base + off, base + off + len(p), p, unify(ana), ana, "word"))
                off += len(p)
            continue
        if not _ARABIC.search(raw):
            continue
        ana = strip_marks(raw)
        c = unify(ana)
        if not c:
            continue
        out.append(Tok(base + a, base + b, raw, c, ana, "word"))
    out.sort(key=lambda t: (t.start, t.end))
    if quran:
        for t in out:
            t.quran = any(qa <= t.start and t.end <= qb for qa, qb in quran)
    mark_blessings(out)
    return out


def cmp_tokens(toks: list[Tok]) -> list[str]:
    return [t.cmp for t in toks if t.kind == "word" and t.cmp]


# ---------------------------------------------------------------- function words and clitics (used by classify)

FUNCTION_WORDS = set(normalize_text(
    "و ف ثم أو أم بل لكن لكنه ولكن إن أن إنما أنما إنه أنه إنها أنها إنهم أنهم كأن كأنما لعل ليت قد لقد "
    "من في على إلى عن مع منذ مذ حتى عند لدى لدن بين دون فوق تحت قبل بعد ب ل ك "
    "ما لا لم لن ليس إلا غير سوى هل أ يا أيا أي أيها أيتها "
    "هو هي هم هن هما أنا نحن أنت أنتم أنتن إياه إياها إياهم إياي إياك إياكم "
    "هذا هذه هذان هاتان هؤلاء ذلك ذلكم ذاك تلك أولئك هنا هناك ثم الذي التي الذين اللذان اللتان اللاتي اللائي "
    "كل بعض إذ إذا إذن إن لو لولا لوما كي لكي كيف متى أين أنى حيث كما كذلك هكذا أيضا "
    "له لها لهم لهن لك لكم لي لنا به بها بهم بك بكم بي بنا منه منها منهم منك منكم مني منا فيه فيها فيهم فيك "
    "فيكم في عليه عليها عليهم عليك عليكم علي علينا إليه إليها إليهم إليك إليكم إلي إلينا عنه عنها عنهم عنك عنكم "
    "عني عنا معه معها معهم معك معكم معي معنا قال قالت فقال فقالت يقول تقول").split())

PROCLITICS = tuple(sorted(normalize_text("وال فال بال كال لل وبال فبال وللل ولل فلل ال و ف ب ل ك س وب فب ول فل "
                                         "وك فك وس فس").split(), key=len, reverse=True))


def stem(tok: str) -> tuple[str, str]:
    """(proclitic, rest) for a comparison token: the longest listed proclitic that leaves at least two letters."""
    for p in PROCLITICS:
        if tok.startswith(p) and len(tok) - len(p) >= 2:
            return p, tok[len(p):]
    return "", tok


def skeleton(s: str) -> str:
    """The spelling skeleton (D140): no spaces, no alif, no word-final hamza (the comparison layer already has
    ya for alif maqsura and one hamza letter). Two readings whose skeletons are equal differ only in spelling:
    «مائة/مئة», «يابن/يا ابن», «شيء/شي», «فأهللنا/فهللنا». A hamza inside a word stays, so «الخلائق/الخلق» is
    not spelling."""
    return re.sub("[ا ]", "", re.sub("ء(?= |$)", "", s))
