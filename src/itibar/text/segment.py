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
_NOTE_WEAK = _wrap(L._alt("زاد|وزاد|وزاد فيه|زاد فيه|ولم يذكر|لم يذكر|ولم يقل|غير انه|غير ان|الا انه|الا ان|"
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
    for pat in (L.REMARK, L.COMMENTARY, L.CHAIN_RESTART, L.compiler_self(book_id)):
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
    note_at = None
    after_ref = r_at[1] if r_at is not None else None
    for pat, strong in ((_NOTE_STRONG, True), (_NOTE_WEAK, False)):
        m = _ms(pat, v, f_end)
        while m is not None:
            a = v.word_at(m.start() + 1)
            if a >= end or (note_at is not None and a >= note_at):
                break
            named = any(toks[v.idx[a]].start <= mn.start <= toks[v.idx[min(n - 1, a + 4)]].end for mn in mentions)
            ok = (strong and a > f_end) or (after_ref is not None and a >= after_ref) \
                or (not strong and ((a > 0 and v.pause[a - 1]) or named) and a > f_end
                    and v.words[a] not in ("غير", "الا"))
            if ok:
                note_at = a
                break
            m = pat.search(v.s, m.start() + 1)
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
    if note_at is not None:
        out.notes = parse_notes(v, note_at, end, toks, mentions, names)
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
    k = f_end
    while k < end_text:
        if lab[k] != "frame":
            k += 1
            continue
        here = v.s[v.starts[k] - 1:]
        m = L.PROPHET_SPEECH.match(here) or L.PROPHET_HEARD.match(here) or L.TEACH_TASHAHHUD.match(here)
        if m:
            b = v.word_at(v.starts[k] - 1 + m.end() - 1)
            k, state, since = b, "quoted", []
            continue
        m = RE_OTHER.match(here)
        if m and (k == f_end or v.pause[k - 1] or v.words[k][:1] in ("ف", "و")):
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
        while k < min(stop, e + 6) and (v.words[k] in names or v.words[k] in _NAME_LINKS):
            k += 1
        while k < stop and v.words[k] in _NOTE_LEAD:
            k += 1
        notes.append({"type": typ, "phrase": phrase, "who": who,
                      "who_text": " ".join(w for w in v.words[e:k] if w not in _NOTE_LEAD),
                      "text": " ".join(v.words[k:stop]), "raw": " ".join(words)})
    return notes
