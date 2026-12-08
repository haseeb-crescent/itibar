"""What each token of a closing segment is (DECISIONS D126-D129).

A *closing segment* is the stretch of `hadiths.nass` after a block of chains: the main text after the chains, or
what follows a chain the compiler adds after the text («بهذا الإسناد مثله، غير أنه قال: …»). `parse` labels every
token and reads the compiler's apparatus:

  formula     the transmission formula at the start («قال: سمعت رسول الله ﷺ يقول:», «عن النبي ﷺ قال:», «أن»)
  frame       the companion's narrative («خرجنا مع رسول الله ﷺ …», «على المنبر»), and other speakers in it
  quoted      the Prophet's words: after a speech formula, after «فقال رسول الله ﷺ», or after a bare «قال» that
              answers «يا رسول الله»
  insertion   narrators' insertions: a gloss («يعني …» up to the next pause) or «قال X:» where X is a narrator of
              the block's chains below the companion
  doubt       doubt markers («أو كما قال», «أو قال», «شك فلان», «لا أدري», «أظنه قال»): evidence, kept
  cut         the compiler's cut («فذكر الحديث», «إلى أن قال»), with where it falls (end or inner)
  reference   «مثله», «نحوه», «بمعناه», «بهذا الإسناد», with the narrator it names («بمثل حديث جرير»)
  note        a stated difference («غير أنه قال: …», «وزاد: …», «ولم يذكر …», «وفي حديث سفيان: …»)
  designation «واللفظ لفلان» and its variants
  remark      the compiler's remark after the text (grades, «ورواه فلان»); the text ends where it starts
  blessing, noise, lacuna   from normalize.py

The comparison layer of a version is its frame, quoted, insertion and doubt tokens (D126): formula, apparatus and
remarks are not transmitted wording."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from itibar.text import lexicon as L
from itibar.text.normalize import Tok

KEEP = ("frame", "quoted", "insertion", "doubt")
_PAUSE = re.compile(r"[،,.:؛;؟?!]")


@dataclass
class Mention:
    rawi: int
    start: int
    end: int
    chain_narrator: bool = False      # a narrator of the block's chains below the companion
    companion: bool = False


@dataclass
class Parsed:
    labels: list[str]                       # one per token
    kind: str                               # full | partial | same_as | similar_to | same_except | similar_except | no_text
    ref: str | None = None                  # same | similar | isnad | cut (the term family), None if no reference
    ref_term: str | None = None
    ref_named: str | None = None            # «بمثل حديث جرير» -> "جرير"
    cut_end: bool = False
    cut_phrase: str | None = None
    cut_inner: int = 0
    cut_start: bool = False
    notes: list[dict] = field(default_factory=list)
    designation: str | None = None          # «واللفظ لأبي بكر» -> "لابي بكر"
    remark_at: int | None = None            # token index where the compiler's remark begins
    n_doubt: int = 0
    lacuna: int = 0


class View:
    """The word tokens of a segment as one string " w1 w2 … " with token <-> character maps."""

    def __init__(self, toks: list[Tok], nass: str):
        self.toks = toks
        self.nass = nass
        self.idx = [i for i, t in enumerate(toks) if t.kind == "word"]
        self.words = [toks[i].cmp for i in self.idx]
        self.s = " " + " ".join(self.words) + " "
        self.starts = []
        p = 1
        for w in self.words:
            self.starts.append(p)
            p += len(w) + 1
        # a pause (punctuation) after word k, read from the raw text between it and the next token
        self.pause = []
        for k, i in enumerate(self.idx):
            a = toks[i].end
            b = toks[self.idx[k + 1]].start if k + 1 < len(self.idx) else a
            self.pause.append(bool(_PAUSE.search(nass[a:b])))

    def word_at(self, c: int) -> int:
        """Index (into self.words) of the word starting at or after character c."""
        import bisect
        return bisect.bisect_left(self.starts, c)

    def span(self, m: re.Match, off: int = 0) -> tuple[int, int]:
        """Word indices [a, b) covered by a match on self.s (or on self.s[off:])."""
        a = self.word_at(m.start() + off)
        b = self.word_at(m.end() + off)
        return a, max(b, a + 1) if m.end() > m.start() + 1 else b

    def search(self, pat: re.Pattern | str, start_word: int = 0):
        off = self.starts[start_word] - 1 if start_word < len(self.starts) else len(self.s)
        r = re.compile(pat) if isinstance(pat, str) else pat
        m = r.search(self.s, off)
        return m


def _wrap(alt: str) -> re.Pattern:
    return re.compile(" (?:" + alt + ") ")


RE_SAME = _wrap(L.SAME)
RE_SIMILAR = _wrap(L.SIMILAR)
RE_ISNAD = _wrap(L.ISNAD_ONLY)
RE_CUT = _wrap(L.CUT)
RE_INNER = _wrap(L.INNER_CUT)
RE_EXCEPT = _wrap(L.EXCEPT)
RE_DOUBT = _wrap(L.DOUBT)
RE_GLOSS = _wrap(L.GLOSS)
RE_OTHER = _wrap(L.OTHER_SPEAKER)
_VERB_LED = re.compile(r"^ (?:فذكر|وذكر|ثم ذكر|وساق|فساق|فذكره|وذكره|ثم ساق|ساق|ذكر) ")
_NOTE_STRONG = _wrap(L._alt("وفي حديث|وفي روايه|وفي رواية|وفي لفظ|وفي لفظه|وفي روايته|وفي حديثه|وفي حديثهما|"
                            "وفي حديثهم|غير ان في حديث|غير ان في حديثه|غير ان في حديثهما|غير ان في حديثهم|الا ان في حديث|"
                            "الا ان في حديثه|الا ان في حديثهما|الا ان في حديثهم|يزيد وينقص|يزيد فيه وينقص|يزيد بعضهم علي بعض|"
                            "وقال في حديثه|وقال في روايته|وقال في حديثهما|وليس في حديث|وليس في حديثه|وفي رواية أخرى"))
_NOTE_WEAK = _wrap(L._alt("زاد|وزاد|وزاد فيه|زاد فيه|ولم يذكر|لم يذكر|ولم يقل|لم يقل|غير انه|غير ان|الا انه|الا ان|"
                          "وقال فيه|ونقص|واختصره|ولم يذكروا|ولم يذكرا|وزادوا"))
_BARE_CUT = set(L._n(x) for x in "الحديث|الخبر|الحديث كله|الحديث الطويل|بطوله".split("|"))
_NOT_CUT_PREV = set(L._n(x) for x in "في من هذا بهذا هذا عن".split())
_CHAIN_WORDS = {w.strip() for w in re.sub(r"[()?:]", " ", L.TRANSMISSION).split("|")} | set(
    L._n(x) for x in "قال قالت سمعت يقول تقول عن أن حدثنا أخبرنا ح يعني ابن بن أبي أبو".split())
_NAME_LINKS = set(L._n(x) for x in "بن ابن أبي أبو أبا عبد بنت أم".split())
_NOTE_LEAD = set(L._n(x) for x in "قال قالا قالوا فقال وقال فيه في حديثه حديثهما روايته".split())
_CUT_VERBS = set(L._n(x) for x in "وساق فساق ساق فذكر وذكر ذكر ثم".split())
_DOUBT_SAFE_PREV = {"لا", "بلا", "غير", "من"}
_FORMULAISH = set(N_ for N_ in (L._n(x) for x in (
    "حدثنا حدثني حدثه حدثها حدثهم أخبرنا أخبرني أخبره أخبرهم أنبأنا سمعت سمعنا سمع سمعه يحدث تحدث يخبر قال "
    "قالت قالا قالوا وقال فقال يقول تقول عن أن أنه أنها إن إنه وهو هو فيما يرفعه رفعه يبلغ به مرفوعا يرويه ح "
    "رسول الله النبي نبي يعني عنه عنها مرسلا موقوفا").split()))
# words that may follow a closing reference and still leave it «at the end» («… مثله مرسل»)
_TAIL = set(L._n(x) for x in "مرسل مرسلا موقوف موقوفا مختصر مختصرا سواء وحده بطوله".split())
_SPEECH_START = set(L._n(x) for x in "قال قالت يقول تقول سمعت سمعنا سمع عن أن أنه أنها فقال وقال يحدث".split())
# words of narrator mentions that are no narrator by themselves («علي» is also «على»)
_NOT_NAME = set(L._n(x) for x in "الله رسول النبي نبي رجل امرأة قوم ناس على علي من في عن".split())
_SAID = set(L._n(x) for x in "قال وقال".split())
_BARE_SAID = set(L._n(x) for x in "قال فقال وقال ثم يقول فيقول ويقول".split()) - {"ثم"}
# a bare «قال» is the Prophet's only when he was just asked («سئل النبي ﷺ: أي الأعمال أفضل؟ قال: …»); after a
# description («شهدت مع رسول الله ﷺ حنينا، قال: …») it is the narrator going on
_ASKED = set(L._n(x) for x in "سأل سأله سئل سألت سألنا فسأل فسألت فسئل وسئل يسأل سألوا فسألوا سأله رجل".split())
_TO_THEM = set(L._n(x) for x in "لهم لنا له لي لها".split())
_PERSON = set(L._n(x) for x in "رجل رجلا أعرابي أعرابيا امرأة امراة الرجل المرأة الأعرابي غلام جارية عمر "
                               "بكر عثمان عائشة جبريل بعضهم أحدهما أحدهم الناس القوم رجلان".split())
_OF_HIM = set(L._n(x) for x in "وفاة وفاه موت عهد زمان زمن أصحاب اصحاب بيت مسجد قبر منبر بنت ابنة زوج أزواج "
                               "مولى حديث سنة حياة حياه بعد قبل دعوة أهل آل وفد رسل إلى".split())
_TITLE_HEAD = set(L._n(x) for x in "رسول نبي محمد أبا".split())
_SAID_NOT = set(L._n(x) for x in "لم يقل|ولم يقل".split("|"))
_SAID_INSTEAD = set(L._n(x) for x in "وقال وزاد".split())
_SPEECH_BEFORE = set(L._n(x) for x in "قلت فقلت وقلت قال فقال قالت فقالت قالوا فقالوا".split())
_SAID_NOT_NEXT = set(L._n(x) for x in "ذلك هذا هذه له لي لها لهم لنا شيئا إلا في لا ما من".split())
_NOT_AFTER = set(L._n(x) for x in "ما فما مما بما لما".split())     # «ما لم يقل», «فما زاد»: ordinary wording


def _names_after(v: "View", k: int, names: frozenset, most: int = 4) -> int:
    """How many words from k form a narrator's name (name words of the record's mentions, «بن», «أبو» …), ending at
    a word of his own; 0 if they do not («زاد على ذلك»)."""
    last = 0
    for j in range(k, min(len(v.words), k + most)):
        w = v.words[j]
        if w in _NAME_LINKS or w in _NOT_NAME and w == L._n("علي"):
            continue
        if w in names and w not in _NOT_NAME and w not in _FORMULAISH:
            last = j - k + 1
            continue
        break
    return last


def _names_before(v: "View", k: int, names: frozenset, lo: int, most: int = 5) -> int | None:
    """The first word of a narrator's name that ends just before word k (None if there is none)."""
    j = k
    while j - 1 >= lo and k - j < most:
        w = v.words[j - 1]
        if w in _NAME_LINKS or (w in names and w not in _NOT_NAME and w not in _FORMULAISH):
            j -= 1
        elif w == "الله" and j - 2 >= lo and v.words[j - 2] in ("عبد", "وعبد"):     # «عبد الله بن شبيب ضعيف»
            j -= 2
        elif j - 2 >= lo and v.words[j - 2] in ("بن", "ابن") and w not in _FORMULAISH and w not in _NOT_NAME:
            j -= 1      # «موسى بن هارون»: a word after «بن» is a name even if the record does not mention it
        else:
            break
    # the name's first word may carry «و» («وذواد بن علبة ضعيف», «وأبو يوسف ثقة»); nothing before it then counts.
    # A word before «بن» is a name even if the record does not mention it
    if j - 1 >= lo and j < k and v.words[j] in ("بن", "ابن") and v.words[j - 1] not in _FORMULAISH \
            and v.words[j - 1] not in _NOT_NAME and v.words[j - 1] not in _NAME_LINKS:
        j -= 1
    elif j - 1 >= lo and k - j < most and len(v.words[j - 1]) > 2 and v.words[j - 1][0] == "و" and (
            v.words[j - 1][1:] in ("ابو", "ابي", "ابا", "ام") or (
            v.words[j - 1][1:] in names and v.words[j - 1][1:] not in _NOT_NAME and v.words[j - 1][1:] not in _FORMULAISH)):
        j -= 1
    while j < k and v.words[j] in _NAME_LINKS and v.words[j] not in ("ابو", "ابي", "ابا", "ام", "عبد"):
        j += 1
    if j == k or not any(v.words[x] not in _NAME_LINKS for x in range(j, k)):
        return None
    return j


_DASH = re.compile(r"(?:^|[\s:،,])[-ـ–—]+(?=$|[\s:،,])")
# where the text resumes after an inline difference: «ثم اتفقوا»; «وقالا» only close by
RE_RESUME = _wrap(L._alt("ثم اتفقوا فقالوا|ثم اتفقا فقالا|ثم اتفقوا|ثم اتفقا|واتفقوا|واتفقا|واتفقا في باقي الحديث|"
                         "واتفقوا في باقي الحديث|ثم اتفقا في باقي الحديث|ثم اتفقوا في باقي الحديث|واتفقا في الباقي|"
                         "واتفقوا في الباقي|وقال الباقون|وقال الآخرون|ثم رجع إلى حديث|رجع إلى حديث|ثم رجع الحديث إلى"))
RE_RESUME_NEAR = _wrap(L._alt("وقالا|وقالوا|ثم قالا|ثم قالوا"))


def _dash_before(v: "View", toks: list[Tok], nass: str, k: int) -> bool:
    """A dash between word k-1 and word k."""
    if k <= 0 or k >= len(v.idx):
        return False
    return bool(_DASH.search(nass[toks[v.idx[k - 1]].end:toks[v.idx[k]].start]))


def _resume_at(v: "View", toks: list[Tok], nass: str, a: int, end: int) -> tuple[int, int] | None:
    """(where the difference's own words stop, where the text resumes) for a stated difference that starts at word a
    inside the text: at the closing dash when a dash opened it, or after «ثم اتفقوا» or a near «وقالا»; None if it runs
    to the end (D148)."""
    if _dash_before(v, toks, nass, a):
        for j in range(a + 2, min(end, a + 30)):
            if _dash_before(v, toks, nass, j):
                stop = j
                for pat in (RE_RESUME, RE_RESUME_NEAR):
                    m = pat.search(v.s, v.starts[a + 1] - 1)
                    if m and v.word_at(m.start() + 1) < stop:
                        stop = v.word_at(m.start() + 1)
                return stop, j
    for pat, most, pause in ((RE_RESUME, 30, False), (RE_RESUME_NEAR, 12, True)):
        if a + 1 >= len(v.starts):
            break
        m = pat.search(v.s, v.starts[a + 1] - 1)
        if m is None:
            continue
        j, b = v.word_at(m.start() + 1), v.word_at(m.end() - 1)
        if j < min(end, a + most) and b < end and (not pause or v.pause[j - 1] or _dash_before(v, toks, nass, j)):
            return j, b
    return None


_SPEAKER_NOT = _FORMULAISH | set(L._n(x) for x in "إلى ثم نعم في على من لا ما إن قد لم كان وكان فكان يا".split())


def _speaker_before(v: "View", j: int, most: int = 4) -> int | None:
    """The «قال» of «قال <a scholar>:» right before word j (at most `most` words back), or None."""
    for i in range(j - 1, max(-1, j - 1 - most), -1):
        w = v.words[i]
        if w in _SAID:
            return i
        if w in _SPEAKER_NOT and w != L._n("علي") and not (w == "الله" and i > 0 and v.words[i - 1] in ("عبد", "وعبد")):
            return None
    return None


def nass_between(v: "View", toks: list[Tok], k: int) -> str:
    """The raw text between word k and word k+1 (punctuation, blessings)."""
    if k + 1 >= len(v.idx):
        return ""
    return v.nass[toks[v.idx[k]].end:toks[v.idx[k + 1]].start]


def _ms(pat, v, a_word):
    """pat.search on v.s from word a_word."""
    return pat.search(v.s, v.starts[a_word] - 1 if a_word < len(v.starts) else len(v.s))


def parse(toks: list[Tok], nass: str, book_id: int, mentions: list[Mention] = (), main: bool = True,
          names: frozenset = frozenset(), companions: tuple = ()) -> Parsed:
    """Label the tokens of one closing segment. `main`: the segment after the chains of the text, as opposed to one
    after a chain the compiler added later."""
    v = View(toks, nass)
    n = len(v.words)
    lab = ["frame"] * n
    out = Parsed(labels=[t.kind if t.kind != "word" else "frame" for t in toks], kind="no_text")
    out.lacuna = sum(1 for t in toks if t.kind == "lacuna")
    if n == 0:
        return out
    # a designation before the text («وهذا حديث ابن أبي شيبة، قال: …»): label it and parse what follows
    m = L.DESIGNATION.match(v.s)
    if m:
        d = designation_text(m.group("rest"))
        k = len(d.split()) + len(m.group(0).split()) - len(m.group("rest").split())
        cut = v.idx[k] if k < n else len(toks)
        rest = parse(toks[cut:], nass, book_id, mentions, main, names, companions)
        rest.labels = ["designation" if t.kind == "word" else t.kind for t in toks[:cut]] + rest.labels
        rest.designation = rest.designation or d
        if rest.remark_at is not None:
            rest.remark_at += k
        return rest

    # ---- 1. the compiler's remark: where the transmitted text ends
    end = n
    for pat in (L.REMARK, L.COMMENTARY, L.CHAIN_RESTART, L.SCHOLAR_QUOTED, L.compiler_self(book_id)):
        if pat is None:
            continue
        m = pat.search(v.s, 0)
        while m is not None:
            a = v.word_at(m.start() + 1)
            if a > 0 and v.words[a - 1] in _CUT_VERBS:    # «وساق هذا الحديث»: a cut, not a remark
                m = pat.search(v.s, m.start() + 1)
                continue
            if a > 0 or not main:
                end = min(end, a)
                break
            m = pat.search(v.s, m.start() + 1)
    # a narrator's grade after his name («شبابة ثقة»): the remark starts at the name (D148)
    for k in range(1, end):
        if v.words[k] in L.VERDICT:
            kk = k - 1 if v.words[k - 1] == L._n("وهو") else k
            j = _names_before(v, kk, names, 0)
            if j is not None and (j > 0 or not main) and (j == 0 or v.words[j - 1] not in L._n("رسول النبي").split()):
                end = j
                break

    # ---- 2. a wording designation after the text («واللفظ لابن نمير»)
    m = L.DESIGNATION.search(v.s)
    if m and v.word_at(m.start() + 1) < end:
        a = v.word_at(m.start() + 1)
        out.designation = designation_text(m.group("rest"))
        for k in range(a, min(n, a + 1 + len(out.designation.split()))):
            lab[k] = "designation"
        end = a

    # ---- 3. the formula at the start
    f_end, speech = 0, False
    fm = None
    for pat in (L.FORMULA_SPEECH, L.FORMULA_HEARD, L.FORMULA_FROM, L.FORMULA_SAID):
        mm = pat.match(v.s)
        if mm and (fm is None or mm.end() > fm.end()):
            fm = mm
    if fm is not None:
        f_end, speech = v.word_at(fm.end() - 1), True
    else:
        # a short frame («على المنبر», «يخطب») before a speech formula; the formula starts with a transmission word
        for k in range(1, min(6, end)):
            if v.words[k] not in _SPEECH_START:
                continue
            sub = " " + " ".join(v.words[k:]) + " "
            mm = L.FORMULA_SPEECH.match(sub) or L.FORMULA_HEARD.match(sub) or L.FORMULA_SAID.match(sub) \
                or L.FORMULA_FROM.match(sub)
            pre = " " + " ".join(v.words[:k]) + " "
            if mm and not re.search(" (?:" + L.PROPHET + ") ", pre):
                fk = v.word_at(v.starts[k] - 1 + mm.end() - 1)
                pm = L.FORMULA_PLAIN.match(pre)
                if pm:
                    for j in range(0, v.word_at(pm.end() - 1)):
                        lab[j] = "formula"
                for j in range(k, min(fk, n)):
                    lab[j] = "formula"
                f_end, speech = fk, True
                break
        if not speech:
            pm = L.FORMULA_PLAIN.match(v.s)
            if pm:
                f_end = v.word_at(pm.end() - 1)
    for j in range(f_end):
        if lab[j] == "frame":
            lab[j] = "formula"
    f_end = min(f_end, end)
    # «… من النار، وهم أبو قطن عمرو بن الهيثم وشبابة في روايتهما …»: a narrator's error named after the text (D148);
    # «وهم» opening the text, or before a name that is no narrator («وهم أبو جهل والحكم …»), is the text's «they»
    for k in range(f_end + 1, end - 1):
        if v.words[k] != L.VAHM:
            continue
        nxt = v.words[k + 1]
        if not (nxt in L.VAHM_NAME or (nxt in names and nxt not in _NOT_NAME and nxt not in _FORMULAISH)):
            continue
        after = v.words[k + 2:k + 15]
        if any(w in L.VAHM_WHERE for w in after) or any(
                a == L._n("في") and b in L.VAHM_IN for a, b in zip(after, after[1:])):
            end = k
            break
    # «قال موسى بن هارون: وهم فيه مروان», «قال أبو داود: شبابة ثقة»: the remark starts at the one who makes it
    if 0 < end < n and v.words[end] not in _SAID:
        j = _names_before(v, end, names, 0)
        i = _speaker_before(v, j) if j is not None else None     # «قال علي: الحسن بن عمارة ضعيف»
        if i is not None and (i > 0 or not main):
            end = i

    # ---- 4. references
    r_at = None
    for pat, fam in ((RE_ISNAD, "isnad"), (RE_SAME, "same"), (RE_SIMILAR, "similar")):
        m = _ms(pat, v, f_end)
        while m is not None:
            a, b = v.word_at(m.start() + 1), v.word_at(m.end() - 1)
            if a >= end:
                break
            verb = bool(_VERB_LED.match(m.group(0)))
            lead = all(w in _FORMULAISH for w in v.words[f_end:a])
            at_end = b >= end or all(w in _TAIL for w in v.words[b:end])
            named = m.group(0).split()[-1] == "حديث" and b < end      # «بنحو حديث حفص»: a named target
            if verb or lead or at_end or named or (r_at is not None and a <= r_at[1] + 1):
                if at_end and b < end:
                    end = b                 # «مثله مرسل»: the tail is the compiler's remark
                if r_at is None:
                    r_at, out.ref, out.ref_term = [a, b], fam, m.group(0).strip()
                elif a <= r_at[1] + 1:          # «بهذا الإسناد مثله»: one reference
                    r_at[1] = max(r_at[1], b)
                    if fam != "isnad":
                        out.ref = fam
                    out.ref_term = " ".join(v.words[r_at[0]:r_at[1]])
                elif a < r_at[0]:
                    r_at, out.ref, out.ref_term = [a, b], fam, m.group(0).strip()
                break
            m = pat.search(v.s, m.start() + 1)
    if r_at is not None:
        # «بمثل حديث جرير عن سهيل»: the narrator named
        if out.ref_term.split()[-1] == "حديث" and r_at[1] < end:
            stop_w = {"الي", "حتي", "غير", "الا", "في", "وزاد", "ولم", "قال", "وقال"}
            j = r_at[1]
            while j < min(end, r_at[1] + 4) and v.words[j] not in stop_w:
                j += 1
                if v.pause[j - 1]:
                    break
            if j > r_at[1]:
                out.ref_named = " ".join(v.words[r_at[1]:j])
                r_at[1] = j
        for k in range(r_at[0], r_at[1]):
            lab[k] = "reference"
        for k in range(f_end, r_at[0]):
            if v.words[k] in _FORMULAISH and all(w in _FORMULAISH for w in v.words[f_end:r_at[0]]):
                lab[k] = "formula"

    # ---- 5. notes: stated differences
    after_ref = r_at[1] if r_at is not None else None

    def find_note(lo: int) -> int | None:
        found = None
        for pat, strong in ((_NOTE_STRONG, True), (_NOTE_WEAK, False)):
            m = _ms(pat, v, lo)
            while m is not None:
                a = v.word_at(m.start() + 1)
                if a >= end or (found is not None and a >= found):
                    break
                named = any(toks[v.idx[a]].start <= mn.start <= toks[v.idx[min(n - 1, a + 4)]].end for mn in mentions)
                # «زاد يحيى بن حبيب: …», «لم يقل الصلت: …»: a narrator of the record named right after the phrase
                ph_end = v.word_at(m.end() - 1)
                if not strong and not named and (a == 0 or v.words[a - 1] not in _NOT_AFTER):
                    named = _names_after(v, ph_end, names) > 0
                if a > 0 and v.words[a - 1] in _NOT_AFTER:
                    m = pat.search(v.s, m.start() + 1)
                    continue
                # «لم يقل ذلك إلا لينتفي منه», «قلت: لم يقل ليقطعهما؟»: wording, unless a narrator is named, the note
                # goes on to what he said instead («لم يقل عبدي، وقال في آخره …»), or a pause opens it and neither a
                # speech verb before nor «ذلك», «له» … after make it a sentence of the text (D148)
                if m.group(0).strip() in _SAID_NOT and not named and not any(
                        w in _SAID_INSTEAD for w in v.words[ph_end:ph_end + 6]) and not (
                        a > 0 and v.pause[a - 1] and v.words[a - 1] not in _SPEECH_BEFORE
                        and (ph_end >= n or v.words[ph_end] not in _SAID_NOT_NEXT)):
                    m = pat.search(v.s, m.start() + 1)
                    continue
                ok = (strong and a > f_end) or (after_ref is not None and a >= after_ref) \
                    or (not strong and ((a > 0 and v.pause[a - 1]) or named) and a > f_end
                        and v.words[a] not in ("غير", "الا"))
                if ok:
                    found = a
                    break
                m = pat.search(v.s, m.start() + 1)
        return found

    note_at = find_note(f_end)
    # «فأتى - زاد ابن المقرئ: علي، وقالا: - النبي ﷺ»: a difference stated inside the text, which resumes after it
    inline = []
    while note_at is not None:
        r = _resume_at(v, toks, nass, note_at, end)
        if r is None:
            break
        inline.append((note_at, r[0], r[1]))
        for k in range(note_at, r[1]):
            if lab[k] == "frame":
                lab[k] = "note"
        note_at = find_note(r[1])
    end_text = note_at if note_at is not None else end

    # ---- 6. cuts
    for pat, kind in ((RE_INNER, "inner"), (RE_CUT, "end")):
        m = _ms(pat, v, f_end)
        while m is not None:
            a, b = v.word_at(m.start() + 1), v.word_at(m.end() - 1)
            if a >= end_text:
                break
            if r_at is not None and r_at[0] <= a < r_at[1]:
                m = pat.search(v.s, m.start() + 1)
                continue
            phrase = m.group(0).strip()
            if phrase in _BARE_CUT and a > 0 and v.words[a - 1] in _NOT_CUT_PREV:    # «أحسب هذا في الحديث»
                m = pat.search(v.s, m.start() + 1)
                continue
            verb = bool(_VERB_LED.match(m.group(0)))
            at_end = b >= end_text or (r_at is not None and a < r_at[0] <= b + 1)
            if kind == "inner":
                weak = phrase in ("وقال فيه", "وفيه", "وذكر فيه")
                if b < end_text and (not weak or out.cut_end or out.cut_inner):
                    for k in range(a, b):
                        lab[k] = "cut"
                    out.cut_inner += 1
            elif verb or at_end:
                for k in range(a, b):
                    lab[k] = "cut"
                if b >= end_text or (r_at is not None and b >= r_at[0]):
                    out.cut_end, out.cut_phrase = True, phrase
                else:
                    out.cut_inner += 1      # «فذكر الحديث وقال فيه: …»: text resumes after the cut
            m = pat.search(v.s, m.end() - 1)

    # ---- 7. frame / quoted / insertion / doubt
    for a, b, _ in inline:
        out.notes.extend(parse_notes(v, a, b, toks, mentions, names))
    if note_at is not None:
        out.notes.extend(parse_notes(v, note_at, end, toks, mentions, names))
        for k in range(note_at, end):
            if lab[k] in ("frame",):
                lab[k] = "note"
    names_at = {}
    for mn in mentions:
        for j in range(n):
            t = toks[v.idx[j]]
            if mn.start <= t.start < mn.end:
                names_at.setdefault(j, mn)
    state = "quoted" if speech else "frame"
    since: list[str] = []
    prophet_at, other_at = None, -99    # where the narrative last named the Prophet, and any other person (D177)
    k = f_end
    while k < end_text:
        if lab[k] != "frame":
            k += 1
            continue
        here = v.s[v.starts[k] - 1:]
        # «رأى رسول الله ﷺ قوما يتوضؤون … فقال: ويل للأعقاب»: a bare speech verb whose subject is the Prophet, named
        # a few words before with no other person since, opens his words, unless they address him («يا رسول الله»)
        if state == "frame" and prophet_at is not None and prophet_at - other_at > 4 and k - prophet_at <= 15 \
                and v.words[k] in _BARE_SAID and (v.words[k] not in ("قال", "وقال") or any(
                    v.words[x] in _ASKED for x in range(max(f_end, prophet_at - 3), prophet_at))):
            j = k + 1 + (1 if k + 1 < end_text and v.words[k + 1] in _TO_THEM else 0)
            nxt = v.words[j] if j < end_text else ""
            asked = any(v.words[x] in _ASKED for x in range(max(f_end, prophet_at - 3), prophet_at))
            question = any(q in nass_between(v, toks, x) for x in range(prophet_at, k) for q in ("؟", "?"))
            if j < end_text and nxt not in names and j not in names_at and nxt not in _PERSON \
                    and nxt not in _NAME_LINKS and nxt not in _TITLE_HEAD and nxt != "النبي" \
                    and not (question and not asked) \
                    and not (nxt == "يا" and j + 1 < end_text and v.words[j + 1] in _TITLE_HEAD):
                for jj in range(k, j):
                    lab[jj] = "frame"
                k, state, since = j, "quoted", []
                continue
        m = L.PROPHET_SPEECH.match(here) or L.PROPHET_HEARD.match(here) or L.TEACH_TASHAHHUD.match(here)
        if m:
            b = v.word_at(v.starts[k] - 1 + m.end() - 1)
            k, state, since = b, "quoted", []
            continue
        m = RE_OTHER.match(here)
        if m and (k == f_end or v.pause[k - 1] or v.words[k][:1] in ("ف", "و")):
            other_at = k
            k, state, since = v.word_at(v.starts[k] - 1 + m.end() - 1), "frame", []
            continue
        if state == "frame" and L.BARE_SPEECH.match(here) and L.YA_PROPHET.search(" " + " ".join(since) + " "):
            k, state, since = k + 1, "quoted", []
            continue
        # «قال عبد الله: فإذا قلت ذلك …» - the companion speaks again after the Prophet's words (D126)
        if state == "quoted" and v.words[k] in ("قال", "وقال", "فقال", "قالت", "وقالت", "فقالت") and any(
                p and v.words[k + 1:k + 1 + len(p)] == list(p) for p in companions):
            k, state, since = k + 1, "frame", []
            continue
        # «قال سفيان:» - a narrator of the chain below the companion, speaking inside the text
        if v.words[k] in ("قال", "وقال", "فقال") and names_at.get(k + 1) is not None and names_at[k + 1].chain_narrator:
            for j in range(k, end_text):
                if lab[j] == "frame":
                    lab[j] = "insertion"
            break
        m = RE_DOUBT.match(here)
        if m:
            b = v.word_at(v.starts[k] - 1 + m.end() - 1)
            phrase = m.group(0).strip()
            prev = v.words[k - 1] if k > 0 else ""
            if " " in phrase or (phrase in ("شك", "يشك", "وشك", "اشك") and prev not in _DOUBT_SAFE_PREV):
                for j in range(k, min(b, end_text)):
                    lab[j] = "doubt"
                out.n_doubt += 1
                k = b
                continue
        m = RE_GLOSS.match(here)
        if m and k > f_end:
            b = v.word_at(v.starts[k] - 1 + m.end() - 1)
            j = b
            while j < end_text and j < b + 6 and not v.pause[b - 1]:
                j += 1
                if v.pause[j - 1]:
                    break
            for jj in range(k, min(j, end_text)):
                if lab[jj] == "frame":
                    lab[jj] = "insertion"
            k = j
            continue
        lab[k] = state
        since.append(v.words[k])
        if state == "frame":
            w = v.words[k]
            head = k - (1 if w in ("الله", "القاسم") else 0)
            if (w == "النبي" or (w == "الله" and k > 0 and v.words[k - 1] in ("رسول", "نبي")) or (
                    w == "القاسم" and k > 0 and v.words[k - 1] in ("ابو", "ابا", "ابي"))) \
                    and not (head > 0 and (v.words[head - 1] in ("يا", "ايها") or v.words[head - 1] in _OF_HIM)):
                prophet_at = head       # not «أيها النبي» (addressed) nor «بعد وفاة رسول الله» (a noun of his)
            elif k in names_at or w in _PERSON or (w in names and w not in _NOT_NAME and w not in _FORMULAISH):
                other_at = k
        k += 1
    # frame tokens the loop left as frame keep "frame"; tokens after the remark
    for k in range(end, n):
        if lab[k] not in ("designation",):
            lab[k] = "remark"
    out.remark_at = end if end < n else None

    # ---- 8. kind
    own = [k for k in range(n) if lab[k] in KEEP]
    content = [k for k in own if v.words[k] not in _FORMULAISH]
    if out.ref is not None and len(content) <= 1 and (not own or r_at[0] >= max(own)):
        fam = "similar" if out.ref == "similar" else "same"
        if any(nt["type"] != "chain" for nt in out.notes):
            out.kind = f"{fam}_except"
        else:
            out.kind = "same_as" if fam == "same" else "similar_to"
        for k in own:
            lab[k] = "formula"
    elif content:
        out.kind = "partial" if (out.cut_end or out.cut_inner or out.ref is not None) else "full"
    elif out.cut_end and out.ref is None and not any(nt["type"] != "chain" for nt in out.notes):
        # «عن النبي ﷺ، فذكر الحديث» and nothing else: the compiler names the saying without its words
        out.ref, out.ref_term, out.kind = "cut", out.cut_phrase, "similar_to"
        for k in own:
            lab[k] = "formula"
    elif any(nt["type"] != "chain" for nt in out.notes):
        out.kind = "same_except"
    else:
        out.kind = "no_text"
    for k, i in enumerate(v.idx):
        out.labels[i] = lab[k]
    return out


def designation_text(rest: str) -> str:
    """The designated name: the words after «واللفظ» up to the next transmission word."""
    stop = {L._n(x) for x in "حدثنا حدثني أخبرنا أخبرني قال قالا قالوا عن ح ثنا نا أنا وحدثنا وقال".split()}
    out = []
    for w in rest.split():
        if w in stop:
            break
        out.append(w)
    return " ".join(out[:4]) or rest.split()[0]


def parse_notes(v: View, a: int, b: int, toks: list[Tok], mentions, names: frozenset = frozenset()) -> list[dict]:
    """Split a note region into stated differences: each starts at a note phrase; `who` is the narrator mention
    inside its first few words, `type` from the phrase (addition, omission, reading)."""
    starts = []
    m = RE_EXCEPT.search(v.s, v.starts[a] - 1)
    while m is not None:
        s = v.word_at(m.start() + 1)
        if s >= b:
            break
        e = v.word_at(m.end() - 1)
        starts.append((s, e, m.group(0).strip()))
        m = RE_EXCEPT.search(v.s, m.end() - 1)
    if not starts or starts[0][0] > a:
        starts.insert(0, (a, a, ""))
    notes = []
    for i, (s, e, phrase) in enumerate(starts):
        stop = starts[i + 1][0] if i + 1 < len(starts) else b
        if stop <= s:
            continue
        typ = ("differs" if "ينقص" in phrase else "addition" if "زاد" in phrase else "omission" if ("يذكر" in phrase or "ليس" in phrase or "يقل" in phrase
               or "نقص" in phrase or "اسقط" in phrase or "اختصر" in phrase or "قصر" in phrase or "قطع" in phrase)
               else "reading")
        who = None
        lo = toks[v.idx[s]].start
        hi = toks[v.idx[min(stop, s + 5) - 1]].end
        for mn in mentions:
            if lo <= mn.start <= hi:
                who = mn.rawi
                break
        words = v.words[e:stop]
        # «وفي حديث عيسى، عن الأعمش، عن شقيق، قال: سمعت حذيفة»: the note states a chain, not a text difference
        rest = [v.words[k] for k in range(e, stop)
                if v.words[k] not in _CHAIN_WORDS and v.words[k] not in names
                and not any(mn.start <= toks[v.idx[k]].start < mn.end for mn in mentions)]
        if words and not rest:
            typ = "chain"
        # the narrator the note names: the name words right after the phrase («وليس في حديث شعبة أسبغوا الوضوء»:
        # شعبة); the stated difference is what follows him, without «قال» and the like
        k = e
        in_ment = {j for j in range(e, min(stop, e + 8))
                   if any(mn.start <= toks[v.idx[j]].start < mn.end for mn in mentions)}
        while k < min(stop, e + 6) and (v.words[k] in names or v.words[k] in _NAME_LINKS or k in in_ment or (
            k > e and v.words[k][:1] == "و" and (v.words[k][1:] in names or v.words[k][1:] in _NAME_LINKS))) \
                and not (k > e and ":" in nass_between(v, toks, k - 1)):     # «زاد حيدرة، والهاشمي: …»; the colon ends him
            k += 1
        # a name never ends on a link: «زاد أبو أويس، عن الزهري» takes the word after it; «ولم يذكر أم حبيبة», an
        # omission whose link and word close the note with no pause, is the omitted words, not a narrator
        if k > e and v.words[k - 1] in _NAME_LINKS and k < stop:
            if typ == "omission" and k - e == 1 and k + 1 >= stop:
                k = e
            else:
                k += 1
        # «زاد إسحاق، وابن أبي عمر، في حديثهما»: the words before «في حديثه/حديثهما/روايته» a few words on are
        # the narrators, named or not in the record, when each after the first reads as a name or a link
        if k == e:
            for c in range(e + 1, min(stop - 1, e + 8)):
                if v.words[c] == L._n("في") and v.words[c + 1] in _WHOSE:
                    if all(_name_like(v, i, names) or (v.words[i][:1] == "و" and len(v.words[i]) > 2 and (
                            v.words[i][1:] in names or v.words[i][1:] in _NAME_LINKS)) for i in range(e + 1, c)):
                        k = c + 2
                    break
        # «لم يقل ابن عيينة، ومحمد بن مسلم، عن عمرو: بارك الله عليك»: names the record does not mention, closed by a
        # colon within a few words, before which every word looks like a name or a link
        # («لم يقل شعبة، وإسرائيل: عن أبي إسحاق: والذي نفسي بيده»: the word right after the phrase is the narrator
        # wherever he is named, and a second colon may close the chain he is quoted with)
        for hop in range(2):
            moved = False
            for c in range(k, min(stop - 1, k + 8)):
                if ":" in nass_between(v, toks, c):
                    if all((i == e and hop == 0) or v.words[i] in names or v.words[i] in _NAME_LINKS
                           or v.words[i] in _CHAIN_WORDS or v.words[i].startswith("ال")
                           or (v.words[i][:1] == "و" and (v.words[i][1:] in names or v.words[i][1:].startswith("ال")))
                           or (hop == 0 and i == e + 1 and i == c and v.words[i][:1] == "و"   # «شعبة، وإسرائيل:»
                               and len(v.words[i]) > 2 and any(p in nass_between(v, toks, e) for p in ("،", ",")))
                           or v.words[i] == L._n("ولا")
                           or v.words[i + 1] in ("بن", "ابن") or v.words[i - 1] in _NAME_LINKS
                           or v.words[i - 1] in _CHAIN_WORDS for i in range(k, c + 1)):
                        k, moved = c + 1, True
                    break
            if not moved:
                break
        # «وفي رواية الفريابي ، وإن جاء على فرسه»: after a phrase ending in a noun of construct («حديث», «رواية»,
        # «لفظ»), the words up to a comma or colon a few words on are the narrator whose version it is, named or not
        # in the record (D175)
        if k == e and phrase.split() and phrase.split()[-1] in _CONSTRUCT:
            for c in range(e, min(stop - 1, e + 4)):
                if any(p in nass_between(v, toks, c) for p in ("،", ",", ":")):
                    if all(_name_like(v, i, names) for i in range(e, c + 1)):
                        k = c + 1
                    break
        k = _skip_lead(v, k, stop)
        if typ in ("addition", "reading"):         # an omission's words may be a chain's own («لم يقل: عن عائشة»)
            k = _lead_chain(v, toks, k, stop, names)
        end = _note_end(v, toks, k, stop, names)
        while end > k + 1 and (v.words[end - 1] in _DANGLING or (
                end > k + 2 and v.words[end - 1] in _WHOSE and v.words[end - 2] == L._n("في"))):
            end -= 2 if v.words[end - 1] in _WHOSE else 1
        notes.append({"type": typ, "phrase": phrase, "who": who,
                      "who_text": " ".join(w for w in v.words[e:k] if w not in _NOTE_LEAD and w not in _IN_WHERE
                                            and w not in _WHOSE),
                      "text": " ".join(v.words[k:end]), "raw": " ".join(words)})
    return notes


# where a stated difference's own words stop (D175): a new chain, the compiler going back to his text («ثم ذكر
# نحوه»), a remark after a full stop («قال أبو عيسى», «رواه», «وكذلك قاله …»), another narrator's difference
# («وقال ابن حمدان في أثرهما»)
_CONSTRUCT = set(L._n(x) for x in "حديث رواية روايه لفظ".split())
_CHAIN_OPEN = set(L._n(x) for x in "حدثنا حدثني حدثناه أخبرنا أخبرني أخبرناه أنبأنا أنبأني ثنا نا وحدثنا وحدثني "
                  "وأخبرنا وأخبرني وأنبأنا وثنا ونا وحدثناه وأخبرناه".split())
_ANA = set(L._n(x) for x in "أنا وأنا".split())     # «أنا» abbreviates «أخبرنا» only before a name
_BACK_TO_TEXT = set(L._n(x) for x in "فذكر فذكره وذكر وذكره فساق وساق فساقه وساقه".split())
_BACK_OBJ = set(L._n(x) for x in "الحديث نحوه مثله بنحوه بمثله معناه بمعناه نحو مثل بقيته بقية تمامه".split())
_REMARK = set(L._n(x) for x in "قلت وقلت رواه ورواه أخرجه وأخرجه وكذلك كذلك وكذا كذا هكذا وهكذا وهذا هذا "
                             "ويحتمل ولفظ لفظ والحديث وفي وروي وقد قاله".split())
_DANGLING = set(L._n(x) for x in "قال وقال فقال قالت وقالت قالا ثم وربما ربما".split())
_LEAD_SAID = set(L._n(x) for x in "قال وقال فقال عن".split())
_SCHOLAR = set(L._n(x) for x in "أبو الشيخ المصنف الإمام الحافظ القاضي".split())
_WHOSE = set(L._n(x) for x in "حديثه حديثهما حديثهم روايته روايتهما روايتهم".split())


def _name_like(v: "View", i: int, names: frozenset) -> bool:
    """Word i reads as part of a narrator's name: a name word of the record, a link («بن», «أبي»), a nisba
    («الفريابي»), or a word next to «بن» or after a link."""
    w = v.words[i]
    if w in _FORMULAISH and w not in _NAME_LINKS:
        return False
    return (w in names and w not in _NOT_NAME) or w in _NAME_LINKS or (w.startswith("ال") and w.endswith("ي")) or (
        i + 1 < len(v.words) and v.words[i + 1] in ("بن", "ابن")) or (i > 0 and v.words[i - 1] in _NAME_LINKS)


def _lead_chain(v: "View", toks: list[Tok], k: int, stop: int, names: frozenset) -> int:
    """Past the chain a stated difference opens with («زاد قتيبة في روايته، قال سفيان: قال أبو النضر: عن أبي أنس،
    قال: …», «غير أن في الحديث، قال سعد في بعض: …»): «قال», «عن» or nothing, a narrator's name, at most two words
    more («في بعض», «في حديثه»), then a colon or comma; repeated."""
    if k < stop and v.words[k] == L._n("الحديث") and k > 0 and v.words[k - 1] == L._n("في"):
        k += 1
    for _ in range(6):
        j = k + (1 if k < stop and v.words[k] in _LEAD_SAID else 0)
        m = _names_after(v, j, names)
        if not m:
            m = 0
            while j + m < stop and m < 4 and _name_like(v, j + m, names):
                m += 1
        if not m or j + m >= stop:
            break
        hit = None
        for x in range(j + m - 1, min(stop - 1, j + m + 2)):
            gap = nass_between(v, toks, x)
            if ":" in gap or "،" in gap or "," in gap:
                hit = x + 1
                break
            if x >= j + m and v.words[x] not in (L._n("في"), L._n("بعض"), L._n("قال"), L._n("الحديث")) \
                    and v.words[x] not in _WHOSE:
                break
        if hit is None or (v.words[k] not in _LEAD_SAID and ":" not in nass_between(v, toks, hit - 1)):
            break
        k = _skip_lead(v, hit, stop)
    return k


_IN_WHERE = set(L._n(x) for x in "الحديث اوله أوله آخره اخره".split())


def _skip_lead(v: "View", k: int, stop: int) -> int:
    """Past «قال», «فيه», «في حديثه», «في أوله» before a stated difference; a «في» that is the difference's own
    first word stays («زاد ابن حجر: في عهد رسول الله»)."""
    while k < stop and v.words[k] in _NOTE_LEAD:
        if v.words[k] == L._n("في"):
            if k + 1 < stop and (v.words[k + 1] in _WHOSE or v.words[k + 1] in _IN_WHERE):
                k += 2
                continue
            break
        k += 1
    return k


def _note_end(v: "View", toks: list[Tok], k: int, stop: int, names: frozenset) -> int:
    """The first word after the stated difference that starts at word k (at most `stop`)."""
    for j in range(k + 1, stop):
        w = v.words[j]
        nxt = v.words[j + 1] if j + 1 < stop else ""
        gap = nass_between(v, toks, j - 1)
        if w in _CHAIN_OPEN or (w in _ANA and _names_after(v, j + 1, names) > 0):
            return j
        if w == "ثم" and nxt in (L._n("ذكر"), L._n("ساق")):
            return j
        if w in _BACK_TO_TEXT and (v.pause[j - 1] or nxt in _BACK_OBJ):
            return j
        if w in _BACK_OBJ and j == stop - 1 and v.pause[j - 1]:
            return j
        if "." in gap and (w in _REMARK or (w in names and w not in _NOT_NAME and w not in _FORMULAISH)):
            return j
        if w in (L._n("وكذلك"), L._n("كذلك"), L._n("وكذا"), L._n("هكذا")) and nxt[:3] in ("قال", "روا"):
            return j
        if w == L._n("وذلك") and v.pause[j - 1]:      # «لم يقل: عن عائشة، وذلك مرسل»: the compiler's judgment
            return j
        if w in (L._n("قال"), L._n("وقال")):
            if nxt in _SCHOLAR and v.pause[j - 1]:
                return j
            m = _names_after(v, j + 1, names)
            if not m:   # «قال صالح بن أبي الأخضر في الحديث»: a name the record does not mention, with a link in it
                while j + 1 + m < stop and m < 5 and _name_like(v, j + 1 + m, names):
                    m += 1
                if not any(v.words[x] in _NAME_LINKS for x in range(j + 1, j + 1 + m)):
                    m = 0
            if m:
                after = v.words[j + 1 + m] if j + 1 + m < stop else ""
                if after in _WHOSE or after == L._n("في") or ":" in nass_between(v, toks, j + m):
                    return j
    return stop
