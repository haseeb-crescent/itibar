"""The short headline of a saying: the first clause of its English opening, never one that stops at "They said".

A saying page and the lists that name it use the same headline. The whole English opening stays on the saying page,
beside the Arabic opening it translates (D265).
"""
from __future__ import annotations

import re

CLAUSE = r"[;:,—](?=\s)"
# The end of a sentence: ., ? or !, any closing quote, then a space. A period after a single letter or "bt" belongs to
# a name ("Saʿd b. al-Rabīʿ", "Umm Salama bt. Abī Umayya"); one after "ﷺ" ends a sentence.
SENTENCE = r"(?<![^\W\d_])(?![^\W\d_ﷺ]\.|bt\.)[^\W\d_]*\d*[.?!][\"”’')\]]*(?=\s)"
BOUNDARY = re.compile(rf"(?P<clause>{CLAUSE})|(?P<sentence>{SENTENCE})", re.I)
SAY = r"(?:said|says?|saying|asked|asks?|asking|replied|answered|told|informed|narrated|reported|related|exclaimed|inquired)"
LISTENER = r"(?:\s+it)?(?:\s+(?:to\s+)?(?:him|her|them|us|me|you))?"
# "They said", "she asked him", "Ḥajjāj narrated it to us": the words are still to come.
SPOKEN = re.compile(rf"\b{SAY}{LISTENER}$", re.I)
# "…amen to what his family says", "as he said": the words are already given.
REPORTED = re.compile(rf"\b(?:what|as)\s+(?:[^\s.?!\"”’']+\s+){{0,3}}{SAY}$", re.I)
# Before a colon more verbs introduce words, a few words may follow the verb ("I heard the Messenger of Allah ﷺ say",
# "He said to the people of Medina"), and "…from the Prophet ﷺ:" introduces his words.
INTRO = re.compile(rf"(?<!who )(?<!which )(?<!that )\b(?:{SAY}|recited|heard|wrote|swore|declared|announced|proclaimed|"
                   rf"mentioned|added|repeated|explained|addressed|cried out|shouted|called out)(?:\s+\S+){{0,6}}$|ﷺ$", re.I)
# "…took him by the hand and said", "…and was asked", "…—or he said", "…for women—Nāfiʿ said": the narrative
# ends before them.
JOINED = re.compile(rf"(?:(?:\s*[,;—]\s*|\s+)(?:and|then|so|or)\s+(?:(?:he|she|they|I|we)\s+)?(?:would\s+|was\s+|were\s+)?"
                    rf"|—(?:[^—;:,]{{1,40}}\s)?)(?:{SAY}|recited|added){LISTENER}…?$", re.I)


def dangles(head, mark):
    """Whether a head stops where someone's words begin, so that a reader sees "They said" and not what was said.
    The mark is the punctuation that follows the head in the full text ("…" when nothing follows)."""
    words = head.rstrip(" .…")
    if mark == ":":   # the clause before a colon introduces what follows it
        return bool(SPOKEN.search(words) or INTRO.search(re.split(r"[.?!;,:—]\s", words)[-1]))
    return bool(SPOKEN.search(words)) and not REPORTED.search(words)


def shorten(head):
    """A dangling head cut back to its last full sentence, or to the narrative before "and said"; None when that
    leaves fewer than three words."""
    ends = [m.end() for m in re.finditer(SENTENCE, head, re.I) if len(head[:m.end()].split()) >= 3]
    if ends:
        return head[:ends[-1]]
    joined = JOINED.search(head)
    if joined and len(head[:joined.start()].split()) >= 3:
        return head[:joined.start()]
    return None


def split_title(text, longest=64):
    """A long English opening as (headline, the rest): the first clause of at least three words becomes the headline,
    and nothing is dropped. A headline never ends where someone's words begin ("Religion is sincere counsel. They
    said"): it ends at the sentence or the narrative before them ("Religion is sincere counsel."), or runs on past
    them to the next clause or sentence, however long."""
    if not text:
        return text, ""
    if len(text) > longest:
        past = False   # once a headline would dangle, the end of a sentence is also a place to stop
        for match in BOUNDARY.finditer(text):
            if match["sentence"] and not past:
                continue
            head = text[:match.end() if match["sentence"] else match.start()]
            if len(head.split()) < 3:
                continue
            if len(head) > longest + 16 and not past:
                break
            if match["sentence"] or not dangles(head, match["clause"]):
                return head, rest(text, head)
            if short := shorten(head):
                return short, rest(text, short)
            past = True
    # An opening cut short in the source can itself end on "…he said…": stop at its first clause or sentence instead.
    if text.endswith("…") and dangles(text, "…"):
        for match in BOUNDARY.finditer(text):
            head = text[:match.end() if match["sentence"] else match.start()]
            if len(head.split()) >= 3 and (match["sentence"] or not dangles(head, match["clause"])):
                return head, rest(text, head)
        if short := shorten(text):
            return short, rest(text, short)
    return text, ""


def rest(text, head):
    return text[len(head):].lstrip(";:,—").strip()


def short_title(text):
    """A saying's title in a list: its headline, with "…" when the English opening goes on."""
    head, more = split_title(text)
    return head.rstrip(" .") + "…" if more else head
