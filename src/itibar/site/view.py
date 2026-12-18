"""What a report page says, generated from the stored record by fixed templates (no model, no judgement).

Every sentence here restates a stored number or flag in words and links to the section that computes
it. Grades are classical terms with their attribution; nothing is phrased as the site's verdict.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from functools import lru_cache

from markupsafe import Markup, escape

from itibar.site import story as storylib
from itibar.site import vocab

THRESHOLDS = ("all", "above_matruk", "saduq_up", "thiqa_up")
MAJOR = storylib.MAJOR
SHORT_BOOK = {1: "al-Bukhārī", 2: "Muslim", 3: "al-Tirmidhī", 4: "Abū Dāwūd", 5: "al-Nasāʾī", 6: "Ibn Mājah",
              7: "al-Dārimī", 8: "Mālik", 9: "Aḥmad"}
BOOK_GROUPS = (
    ("sahihayn", "The Ṣaḥīḥayn", "sahihayn", lambda b: b["id"] in (1, 2)),
    ("six", "The other Six Books", "six-books", lambda b: b["id"] in (3, 4, 5, 6)),
    ("early", "Musnads, Sunan, Muwaṭṭaʾs and other Ṣaḥīḥs", None,
     lambda b: b["tasnif_no"] in (1, 2, 3, 4) and b["id"] not in (1, 2, 3, 4, 5, 6)),
    ("later", "Later collections and other works", None, lambda b: True),
)
DIVERGENCE = {
    "mutabaa_tamma": ("mutābaʿa tāmma", "a complete following: it reaches the weak narrator's own teacher"),
    "mutabaa_qasira": ("mutābaʿa qāṣira", "a partial following: it joins the chain higher up, through the same companion"),
    "shahid": ("shāhid", "a witness: the same meaning through another companion"),
    "wasl": ("waṣl", "it supplies the link the mursal chain leaves out"),
}


ROOT = "@root/"   # replaced by the page's relative root when the page (or its JSON) is written


def term(glossary_id, text):
    """A glossary-linked term: the interface's only way to show a term of art (tooltip from the glossary)."""
    return Markup('<a class=term href="@root/glossary/#{id}">{text}</a>').format(id=glossary_id, text=text)


def join(names):
    names = [n for n in names if n]
    if len(names) <= 1:
        return Markup("").join(names)
    return Markup(", ").join(names[:-1]) + Markup(" and ") + names[-1]


class Names:
    """Display names for one report: English where a current translation exists, Arabic beside or instead."""

    def __init__(self, corpus, route_narrators):
        self.corpus = corpus
        self.routes = route_narrators

    def person(self, node):
        """{en, short, ar, rid, page} for a node id (r<id>, u<group>, m…)."""
        if node.startswith("r"):
            rid = int(node[1:])
            en, short, ar = self.corpus.person(rid)
            return {"en": en, "short": short, "ar": ar, "rid": rid, "page": rid in self.routes}
        if node.startswith("u"):
            return {"en": "an unnamed companion", "short": "an unnamed companion", "ar": "رجل من أصحاب النبي ﷺ",
                    "rid": None, "page": False}
        if node.startswith("m"):
            return {"en": "an unnamed narrator", "short": "an unnamed narrator", "ar": "اسم مبهم", "rid": None, "page": False}
        if node.startswith("b"):
            en, title, ar, _ = self.corpus.book(int(node[1:]))
            return {"en": title or en, "short": title or en, "ar": ar, "rid": None, "page": False}
        if node == "P":
            return {"en": "the Prophet", "short": "the Prophet", "ar": "النبي ﷺ", "rid": None, "page": False}
        return {"en": None, "short": None, "ar": self.corpus.node(node), "rid": None, "page": False}

    def short(self, node):
        p = self.person(node)
        return p["short"] or p["en"] or p["ar"]

    def html(self, node, *, full=False, link=True, arabic=False):
        """A name in running English text; Arabic when untranslated. arabic=True adds the Arabic as a tooltip
        (chain strips); the side panel and the narrator page give it in full."""
        p = self.person(node)
        text = (p["en"] if full else p["short"]) or p["en"]
        if text and arabic:
            inner = Markup('<span title="{ar}">{text}</span>').format(ar=p["ar"], text=text)
        elif text:
            inner = Markup(text)
        else:
            inner = Markup('<bdi lang=ar dir=rtl>{ar}</bdi>').format(ar=p["ar"])
        if link and p["page"]:
            return Markup('<a href="@root/narrators/{rid}/">{inner}</a>').format(rid=p["rid"], inner=inner)
        return inner

    def died(self, node):
        if not node.startswith("r"):
            return None
        person = self.corpus.people.get(int(node[1:]), {})
        return vocab.died(person.get("death_year"), person.get("death_year_raw"))


def book_view(corpus, book_id, numbers=None):
    en, title, ar, author = corpus.book(book_id)
    return {"id": book_id, "en": en, "title": title or (SHORT_BOOK.get(book_id)), "ar": ar, "author": author,
            "short": SHORT_BOOK.get(book_id) or title or en, "numbers": numbers or []}


_HARAKAT = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_POINTER = re.compile(r"(?:^| )(?:ف?ذكره|ف?ذكر (?:ال)?حديث|ف?ذكر (?:مثل|نحو|معنا)\w*|ب?مثله|ب?نحوه|بمعناه|بهذا|باسناده|"
                      r"مثل (?:ذلك|حديث)|نحو (?:ذلك|حديث))(?= |$)")
_EXCEPT = re.compile(r"(?:^| )(?:غير انه|الا انه|غير ان)(?= |$)")
_COMMON = None


def _words(text):
    text = _HARAKAT.sub("", text or "")
    text = re.sub("[أإآٱ]", "ا", text).replace("ة", "ه").replace("ى", "ي").replace("ؤ", "ء").replace("ئ", "ء")
    return [w for w in re.split(r"[^\u0621-\u064A]+", text) if w]


def _stem(word):
    """A word without the attached و, ف, ب, ل and the article, so «فكبر» and «كبر» compare equal."""
    word = re.sub(r"^(?:[وف](?=..))?(?:[بل](?=...))?(?:ال(?=..))?", "", word)
    return word


def pointer_only(representative, opening):
    """Whether the best chain's record gives no words of this saying, so the page must not show it as the saying.

    "refers": the text table marks a record with no text (a chain alone, a remark alone) or one that is only
    «بمثله», «نحوه» and the like; or the record points back («فذكره», «بهذا الإسناد», a reference the text table
    found), quotes no speech, its narrative runs to at most 200 characters, and it holds fewer than a quarter of
    the first eight content words of the saying's own opening. "differs": the same, stating a difference
    («غير أنه قال»). "part": a later block of its record, of at most twelve words, sharing no word with the opening.
    """
    global _COMMON
    kind = representative.get("text_kind")
    if kind is None:
        return None
    if kind in ("same_as", "similar_to", "no_text") or representative.get("no_text_reason"):
        return "refers"
    if _COMMON is None:
        _COMMON = set(_words("قال قالت عن في من على إلى أن أو ما لا و يا رسول الله صلى عليه وسلم النبي ثم هو هي كان قد لم"))
    segments = json.loads(representative.get("text_segments") or "[]")
    labels = {s[0] for s in segments}
    words = _words(representative.get("content") or "")
    joined = " ".join(words)
    want = [_stem(w) for w in _words(opening) if w not in _COMMON][:8]
    have = {_stem(w) for w in words}
    shared = sum(w in have for w in want) / len(want) if want else 1.0
    if "quoted" in labels or shared >= .25:
        return None
    if "reference" in labels or _POINTER.search(joined):
        if sum(end - start for label, start, end in segments if label == "frame") > 200:
            return None    # a long narrative around the pointer can carry the saying in other words
        return "differs" if kind.endswith("_except") or _EXCEPT.search(joined) else "refers"
    if representative.get("text_position") == "post" and shared == 0 and len(words) <= 12:
        return "part"
    return None


def header(corpus, row, references):
    books = defaultdict(list)
    for ref in references:
        if ref["no_inbook"] is not None:
            books[ref["book_id"]].append(ref["no_inbook"])
    for book_id in {ref["book_id"] for ref in references}:
        books.setdefault(book_id, [])
    chips = [book_view(corpus, b, sorted(books[b], key=_number)) for b in MAJOR if b in books]
    return {"chips": chips, "more": len(books) - len(chips), "n_books": len(books)}


def _number(value):
    text = str(value)
    digits = "".join(c for c in text if c.isdigit())
    return (int(digits) if digits else 0, text)


def book_groups(corpus, references):
    books = defaultdict(list)
    for ref in references:
        books[ref["book_id"]].append(ref)
    groups, seen = [], set()
    for key, label, glossary_id, test in BOOK_GROUPS:
        members = []
        for book_id in sorted(books, key=lambda b: (MAJOR.index(b) if b in MAJOR else 99, b)):
            source = corpus.books[book_id]
            if book_id in seen or not test(source):
                continue
            seen.add(book_id)
            refs = sorted(books[book_id], key=lambda r: _number(r["no_inbook"]))
            book = book_view(corpus, book_id, [r["no_inbook"] for r in refs if r["no_inbook"] is not None])
            book["references"] = [(r["no_inbook"], r.get("standard")) for r in refs]
            members.append(book)
        if members:
            groups.append({"key": key, "label": label, "term": glossary_id, "books": members,
                           "numbers": sum(len(m["numbers"]) for m in members)})
    return groups


# ---------------------------------------------------------------- at a glance

def _plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def glance(record, names, story, cases, steps, why=None):
    """Two or three plain sentences on how the saying reached the books ("shell_sentences", shown first),
    then the details ("more"): where it spreads, its classical count and its grade. Each restates a stored value."""
    s, more, tiles = [], [], []
    top = []
    if story:
        first_row = [k for k, n in story["nodes"].items() if n["kind"] in ("narrator", "ucomp", "mubham")
                     and any(t == "P" for _, t in story["teachers"][k])]
        top = sorted(first_row, key=lambda k: (-story["weight"][k], k))
    n_comp = record.get("companions") or 0
    chains, books = record.get("n_chains") or 0, record.get("n_books") or 0
    if record["status"] != "ok":
        sentence = Markup("The books record no chain of narrators for this saying, so there is no path to trace.")
        return {"sentences": [sentence], "shell_sentences": [sentence], "more": [], "tiles": []}
    chain_words = Markup("{n} {chains}").format(n=f"{chains:,}", chains=term("chain", "chain" if chains == 1 else "chains"))
    in_books = Markup(" in {b}").format(b=_plural(books, "book")) if books else Markup("")
    if n_comp and top:
        named = [names.html(k) for k in top[:4]]
        if len(top) > 4:
            lead = Markup("It reached the books from {n} {companions}, most often {names}, along {chains}{books}.").format(
                n=n_comp, companions=term("companion", "companions of the Prophet"), names=join(named[:3]),
                chains=chain_words, books=in_books)
        elif len(top) == 1:
            lead = Markup("It reached the books from one {companion}, {name}, along {chains}{books}.").format(
                companion=term("companion", "companion of the Prophet"), name=named[0], chains=chain_words, books=in_books)
        else:
            lead = Markup("It reached the books from {n} {companions} ({names}) along {chains}{books}.").format(
                n=len(top), companions=term("companion", "companions of the Prophet"), names=join(named),
                chains=chain_words, books=in_books)
        s.append(lead)
    elif record.get("kappa_zero_reason"):
        s.append(Markup("{chains} are recorded, but none reaches the Prophet through a named {companion} without a gap: {why}.").format(
            chains=_cap(chain_words), companion=term("companion", "companion"), why=ZERO_REASONS.get(record["kappa_zero_reason"], "")))

    k_all, k_thiqa = record.get("kappa_all") or 0, record.get("kappa_thiqa_up") or 0
    if k_all:
        lines = term("independent-lines", "independent lines" if k_all != 1 else "independent line")
        if k_all == 1:
            head = Markup("All of them run along a single line: there is no second path that avoids its narrators")
        else:
            head = Markup("Together they make {k} {lines}: separate paths that share no narrator").format(k=k_all, lines=lines)
        trusted = term("reliability-filter", "narrators the critics rated trustworthy")
        if k_thiqa == k_all:
            tail = Markup(", and {that} {stays} when only {trusted} are counted").format(
                that="that line" if k_all == 1 else f"all {k_all}", stays="stays" if k_all == 1 else "stay", trusted=trusted)
        elif k_thiqa == 0:
            tail = Markup(", and none is left when only {trusted} are counted").format(trusted=trusted)
        else:
            tail = Markup(", and {n} {stays} when only {trusted} are counted").format(
                n=k_thiqa, stays="stays" if k_thiqa == 1 else "stay", trusted=trusted)
        s.append(_linked(head + tail + Markup("."), "tree"))

    scoped = None
    for case in cases:
        scoped = scoped_sentence(case, record, names)
        if scoped:
            s.append(_linked(scoped, "classical"))
            break

    cuts = list(record.get("cut_vertices") or [])
    cut_thiqa = list(record.get("cut_vertices_thiqa_up") or [])
    if k_all == 1 and cuts:
        people = [c for c in cuts if not c.startswith("b")]
        sentence = _linked(Markup("Every chain passes through {names}: {bottleneck}.").format(
            names=join([_dated(names, story, c) for c in people]),
            bottleneck=term("bottleneck", "the narrow point" if len(people) == 1 else "the narrow points")), "specialists")
        (more if scoped else s).append(sentence)
    elif k_all > 1 and k_thiqa == 1 and cut_thiqa:
        more.append(_linked(Markup("Counting only trustworthy narrators, every remaining chain passes through {names}.").format(
            names=join([names.html(c) for c in cut_thiqa])), "tree"))
    elif k_all > 1:
        more.append(Markup("No single narrator carries every line."))

    shell_sentences = list(s)
    split = split_sentence(record, names, steps)
    if split:
        more.append(_linked(split, "specialists"))
        more.append(_linked(common_link_sentence(record, names), "specialists"))

    nc = vocab.number_class(record.get("number_class"))
    if nc:
        more.append(_linked(Markup("By the number of its independent lines, the classical {nc} calls it {term} "
                                   "<bdi lang=ar dir=rtl>{ar}</bdi> <span class=gloss>({gloss})</span>.").format(
            term=term(nc["glossary"], nc["term"]), ar=nc["arabic"], gloss=nc["gloss"],
            nc=term("number-class", "count of lines")), "specialists"))

    grade = grade_sentence(record)
    if grade:
        more.append(_linked(grade, "grade"))
    weak = weak_sentence(why)
    if weak:
        more.append(_linked(weak, "grade"))
    s.extend(more)

    tiles = [
        {"n": n_comp, "label": "companions" if n_comp != 1 else "companion", "term": "companion", "href": "#tree"},
        {"n": k_all, "label": "independent lines, everyone counted" if k_all != 1 else "independent line, everyone counted",
         "term": "independent-lines", "href": "#tree"},
        {"n": k_thiqa, "label": "with trustworthy narrators only", "term": "reliability-filter", "href": "#tree"},
        {"n": chains, "label": f"chains in {_plural(books, 'book')}", "term": "chain", "href": "#chains"},
    ]
    return {"sentences": s, "shell_sentences": shell_sentences, "more": more, "tiles": tiles}


ZERO_REASONS = {
    "no_chains": "it has no chains",
    "no_companion_end": "every chain stops at a Successor, an unnamed person or an undescribed narrator",
    "broken_only": "every chain that reaches a companion carries a marked break",
    "other": "the chains that reach a companion do not join into an unbroken path",
}


def _linked(sentence, anchor):
    return Markup('{s} <a class=see href=#{a} title="How this is computed">↓</a>').format(s=sentence, a=anchor)


def _dated(names, story, node):
    year = names.died(node)
    return names.html(node) + (Markup(' <span class=quiet>({y})</span>').format(y=year) if year else Markup(""))


def common_link_sentence(record, names):
    """The common link is Juynboll's (DECISIONS D266, D271): three students who each have two."""
    his = list(record.get("common_links_juynboll") or [])
    head = term("common-link", "common link")
    rule = "three students who each passed it to at least two more"
    if not his:
        return Markup("It has no {cl}: no narrator here has {rule}.").format(cl=head, rule=rule)
    if set(his) == set(record.get("common_links") or []):
        said = "That narrator is also its {cl}, with {rule}." if len(his) == 1 else "They are also its {cl}s, each with {rule}."
        return Markup(said).format(cl=head, rule=rule)
    died = dict(zip(his, zip(record.get("cl_juynboll_death_year") or [], record.get("cl_juynboll_death_year_raw") or [])))

    def who(n):
        when = vocab.died(*died.get(n, (None, None)))
        return names.html(n) + (Markup(" ({d})").format(d=when) if when else Markup(""))
    if len(his) == 1:
        return Markup("Its {cl} is {who}, the first narrator with {rule}.").format(cl=head, who=who(his[0]), rule=rule)
    if len(his) <= 3:
        return Markup("Its {cl}s are {who}, the first narrators with {rule}.").format(
            cl=head, who=join([who(n) for n in his]), rule=rule)
    return Markup("It has {n} {cl}s, the first narrators with {rule}, among them {who}.").format(
        n=len(his), cl=head, rule=rule, who=join([who(n) for n in his[:3]]))


def split_sentence(record, names, steps):
    """The first split is our own common link (DECISIONS D271), and the stored columns keep its first name."""
    links = list(record.get("common_links") or [])
    if not links:
        return None
    branches = {}
    for step in (steps or {}).get("structure", []):
        if step.get("check") == "Common links":
            branches = step["data"].get("qualifying_branches", {})
    years = dict(zip(record.get("common_links") or [], record.get("cl_death_year") or []))
    raws = dict(zip(record.get("common_links") or [], record.get("cl_death_year_raw") or []))
    head = term("first-split", "first split")
    if len(links) == 1:
        node = links[0]
        died = vocab.died(years.get(node), raws.get(node))
        n = len(branches.get(node, []))
        return Markup("Its chains {cl} at {who}{died}{students}.").format(
            who=names.html(node), died=Markup(" ({d})").format(d=died) if died else Markup(""), cl=head,
            students=Markup(": {n} carry it on from him").format(n=_plural(n, "student")) if n else Markup(""))
    if len(links) <= 3:
        return Markup("Its chains {cl} at {n} narrators: {who}.").format(
            n=len(links), cl=head, who=join([names.html(n) for n in links]))
    ordered = sorted(links, key=lambda n: -len(branches.get(n, [])))
    return Markup("Its chains {cl} at {n} different narrators, among them {who}.").format(
        n=len(links), cl=head, who=join([names.html(n) for n in ordered[:3]]))


def scoped_sentence(case, record, names):
    """The gold check's scoped result, in words, beside the unscoped numbers (DECISIONS D99)."""
    scope = case.get("scope") or {}
    expect = case.get("expect") or {}
    scoped = case.get("scoped") or {}
    companion = scope.get("companion")
    if not companion or not scoped.get("κ all"):
        return None
    kept = scoped.get("scope chains (kept)", "")
    total, _, kept_n = kept.partition(" (")
    kept_n = kept_n.rstrip(")") or total
    cut = (expect.get("cut_vertices_eq") or {}).get("all") or []
    who = names.html(f"r{companion}")
    deviations = int(total) - int(kept_n) if total.isdigit() and kept_n.isdigit() else 0
    other = (record.get("n_chains") or 0) - (int(total) if total.isdigit() else 0)
    k = scoped["κ all"]
    n = f"{int(total):,}" if total.isdigit() else total
    sentence = Markup("The classical scholars count only the chains through {who}, {n} here.").format(who=who, n=n)
    # The documented deviations are itibar's exceptions (a misread name, a dropped link, a route against the
    # documented single line), not chains the scholars set aside; the classical section lists each with its reason.
    apart = Markup("Apart from {d} with a documented reason (listed below), ").format(
        d="one" if deviations == 1 else deviations) if deviations else Markup("")
    people = [c for c in cut if not c.startswith(("b", "r" + str(companion)))]
    if k == "1" and people:
        sentence += Markup(" {apart}{every} through {names} one after another: a single line, which they call {g}").format(
            apart=apart, every="every one passes" if deviations else "Every one passes",
            names=join([names.html(c) for c in people]), g=term("gharib", "gharīb"))
    else:
        sentence += Markup(" {apart}{on} itibar finds {k} {lines}").format(
            apart=apart, on="on them" if deviations else "On them", k=k,
            lines=term("independent-lines", "independent line" if k == "1" else "independent lines"))
        if k == "1":
            sentence += Markup(", which they call {g}").format(g=term("gharib", "gharīb"))
    sentence += Markup(".")
    if other > 0:
        sentence += Markup(" The count above also includes the other {n} through other companions.").format(n=_plural(other, "chain"))
    return sentence


def grade_terms(rule, code):
    """(classical term, Arabic, gloss, glossary id) for a v2 rule and code."""
    entry = vocab.grade_rule(rule) if rule in ("sahih_li_dhatihi", "sahih_li_ghayrihi", "hasan_li_dhatihi",
                                               "hasan_li_ghayrihi", "daif") else None
    if entry is None or (rule == "daif" and code is not None and code > 2):
        entry = vocab.grade_code(code if code is not None else 2)
    return entry["term"], entry["arabic"], entry["gloss"], {"sahih": "sahih", "hasan": "hasan"}.get(entry["family"], "daif")


def grade_html(rule, code):
    name, arabic, gloss, gid = grade_terms(rule, code)
    return Markup('{t} <bdi lang=ar dir=rtl>{a}</bdi> <span class=gloss>({g})</span>').format(
        t=term(gid, name), a=arabic, g=gloss)


def recorded_html(code, label):
    entry = vocab.grade_code(code) if code is not None else None
    if entry is None:
        return Markup('<span class=quiet>none recorded</span>')
    return Markup('{t} <bdi lang=ar dir=rtl>{a}</bdi> <span class=gloss>({g})</span>').format(
        t=entry["term"], a=label or entry["arabic"], g=entry["gloss"])


def weak_sentence(why):
    """The weak point of the best chain, and whether a second chain covers it (from the grade receipt)."""
    if not why:
        return None
    reading = why["readings"][0]
    rule = reading["rule"]
    weak = [n for n in reading["weak"] if n]
    if rule in ("sahih_li_dhatihi", "hasan_li_dhatihi") or not weak and rule not in ("daif", "not_repairable", "fatal"):
        return None
    who = join([reading["names"].html(n) for n in sorted(weak)]) if weak else Markup("a break in the chain")
    if rule in ("hasan_li_ghayrihi", "sahih_li_ghayrihi"):
        return Markup("Its weak point is {who}; a second chain that avoids {them} raises it.").format(
            who=who, them="him" if len(weak) == 1 else "them")
    if rule == "daif":
        return Markup("Its weak point is {who}, and no other chain of this saying avoids {them}.").format(
            who=who, them="him" if len(weak) == 1 else "them")
    return Markup("Its weak point is {who}, a weakness the rules do not let another chain repair.").format(who=who)


def grade_sentence(record):
    rule, code = record.get("rule_v2_ibn_hajar"), record.get("code_v2_ibn_hajar")
    if rule is None:
        return None
    other = record.get("rule_v2_ibn_al_salah"), record.get("code_v2_ibn_al_salah")
    best = Markup("Applying the {rules} to the narrators' ratings, its best chain is {grade}").format(
        rules=term("classical-rules", "classical rules"), grade=grade_html(rule, code))
    if other != (rule, code) and other[0] is not None:
        best += Markup(" on Ibn Ḥajar's reading and {g} on Ibn al-Ṣalāḥ's").format(g=grade_html(*other))
    recorded = record.get("matn_no_group")
    if record.get("cluster_key"):
        best += Markup(". For comparison, the best grade the source dataset records for any of its chains is {g}.").format(
            g=recorded_html(recorded, record.get("recorded_label")))
    else:
        best += Markup(". For comparison, {recorded} gives {g}.").format(
            recorded=term("recorded-grade", "the source dataset's own grade"), g=recorded_html(recorded, record.get("recorded_label")))
    return best


# ---------------------------------------------------------------- why this grade

DEFECT_WORDS = {
    "mursal": 'the chain stops at a Successor and names no companion (<a class="term" href="@root/glossary/#mursal" data-term="mursal">mursal</a>)',
    "break_inqita": 'the dataset marks a <a class="term" href="@root/glossary/#break" data-term="break">break</a> inside the chain (inqiṭāʿ)',
    "break_taliq": 'the compiler leaves out the start of the chain (<a class="term" href="@root/glossary/#break" data-term="break">taʿlīq</a>)',
    "break_irsal_not_at_top": "a link is missing inside the chain",
    "unnamed_narrator": "an unnamed narrator (“a man”) stands in the chain",
    "undescribed_narrator": "a narrator stands in the chain whom the dataset does not describe",
    "no_graded_narrator": "no narrator in the chain carries a rating",
}
RULE_SENTENCE = {
    "sahih_li_dhatihi": "Every narrator is a companion or rated trustworthy or better, and the chain is unbroken, so the classical rules make this chain {grade}.",
    "hasan_li_dhatihi": "The chain is unbroken, but {weak} rated truthful rather than trustworthy, and no other chain of good grade avoids {them}; so the rules make it {grade}.",
    "sahih_li_ghayrihi": "{weak_cap} rated truthful rather than trustworthy, which on its own would make the chain ḥasan; a second chain of good grade that avoids {them} raises it to {grade}.",
    "hasan_li_ghayrihi": "The chain has {a_weakness} — {defects} — and {covered}, so the rules raise it to {grade}.",
    "daif": "The chain has {a_weakness} — {defects} — and {uncovered}, so the rules leave it {grade}.",
    "not_repairable": "{defects_cap}: a weakness the rules do not let another chain repair, so the chain is {grade}.",
    "fatal": "{defects_cap}: the rules never raise such a chain, so it is {grade}.",
}


def defect_words(defect, node, names, people):
    if defect.startswith("level_"):
        level = vocab.level(int(defect.split("_")[1].split("+")[0]))
        who = names.html(node) if node else Markup("a narrator")
        label = (people.get(int(node[1:]), {}).get("rank") if node and node.startswith("r") else None) or level["arabic"]
        text = Markup("{who} is rated {name} <bdi lang=ar dir=rtl>{ar}</bdi>").format(
            who=who, name=level["name"].lower(), ar=label)
        if "+conditional" in defect:
            text += Markup(" on this link, by a {c}").format(c=term("conditional-rating", "conditional rating"))
        return text
    if defect == "conditional":
        return Markup("{who}'s {c} applies on this link").format(
            who=names.html(node) if node else "a narrator", c=term("conditional-rating", "conditional rating"))
    if defect.startswith("mudallis_muanan_tier_"):
        tier = defect.rsplit("_", 1)[1]
        return Markup("{who}, a narrator of {tadlis} (tier {t}), says “from” without stating that he heard it").format(
            who=names.html(node) if node else Markup("a narrator"), tadlis=term("tadlis", "tadlīs"), t=tier)
    words = DEFECT_WORDS.get(defect)
    if words:
        return Markup(words)
    return Markup(escape(defect.replace("_", " ")))


def pair_defects(defects, nodes, corpus):
    """The receipt lists a chain's defects and the positions to cover separately; pair each weak narrator
    with the defect his own record explains (his level, his tier of tadlīs, a conditional ruling), and keep
    the defects of the chain itself (mursal, a break, an unnamed or undescribed narrator) without a name."""
    remaining = list(defects)
    pairs = []
    for node in nodes:
        person = corpus.people.get(int(node[1:]), {}) if node and node.startswith("r") else {}
        level = person.get("rank_no")
        tier = corpus.tiers.get(int(node[1:])) if node and node.startswith("r") else None
        found = None
        for d in remaining:
            if d.startswith("level_") and level and int(d.split("_")[1].split("+")[0]) == level:
                found = d
            elif d.startswith("mudallis_muanan_tier_") and (person.get("has_tadlis") or tier) and (
                    tier is None or str(tier) == d.rsplit("_", 1)[1]):
                found = d
            elif d == "conditional":
                found = d
            if found:
                break
        if found:
            remaining.remove(found)
        pairs.append((found or (f"level_{level}" if level else "undescribed_narrator"), node))
    pairs.extend((d, None) for d in remaining if not d.startswith(("level_", "mudallis_", "conditional")))
    return pairs


def chain_people(chain, people, names, scale):
    """A chain from the Prophet to the book: each person with the rating badge the grade reads."""
    order = list(reversed(chain["people"] or []))
    book_role = set(chain.get("book_role_positions") or [])
    n = len(chain["people"] or [])
    out = []
    for i, entry in enumerate(order):
        pos = n - 1 - i
        rid = entry["rawi"]
        node = f"r{rid}"
        if chain.get("unnamed_companion") and i == 0:
            out.append({"node": f"u{chain['group_id']}", "html": names.html(f"u{chain['group_id']}"), "level": vocab.level(1),
                        "label": None, "role": "companion", "word": None})
            continue
        if rid in scale.placeholders:
            kind = scale.placeholders[rid]["kind"]
            out.append({"node": node, "html": Markup({"irsal": "[companion missing]", "inqita": "[break]",
                                                      "taliq": "[start omitted]", "mubham": "an unnamed narrator"}.get(kind, "[gap]")),
                        "level": None, "label": None, "role": "gap", "word": entry.get("word")})
            continue
        p = people.get(rid, {})
        out.append({"node": node, "html": names.html(node), "level": vocab.level(p.get("rank_no")),
                    "label": p.get("rank"), "role": "book" if pos in book_role else "narrator",
                    "word": entry.get("word")})
    return out


def why_grade(record, chains_by_id, steps, names, corpus):
    """The best chain under each ruleset, its rule in one sentence, the weak point and any second chain."""
    if record["status"] != "ok" or record.get("rule_v2_ibn_hajar") is None:
        return None
    readings = []
    for key, label in (("ibn_hajar", "Ibn Ḥajar"), ("ibn_al_salah", "Ibn al-Ṣalāḥ")):
        rule, code = record[f"rule_v2_{key}"], record[f"code_v2_{key}"]
        sid = record[f"best_sanad_v2_{key}"]
        chain = chains_by_id.get(sid)
        receipt = steps.get(key, [])
        cover = next((s["data"] for s in receipt if s["check"] == "positions to cover"), {})
        blocking = next((s["data"] for s in receipt if s["check"] == "defect"), None)
        witness_step = next((s["data"] for s in receipt if s["check"] == "witnesses"), {})
        weak_nodes = cover.get("nodes", [])
        defect_nodes = pair_defects(cover.get("defects", []), weak_nodes, corpus)
        if blocking:
            defect_nodes = [(blocking["reason"], blocking.get("node"))]
        phrases = [defect_words(d, n, names, corpus.people) for d, n in defect_nodes]
        grade = grade_html(rule, code)
        weak = join([names.html(n) for n in weak_nodes]) if weak_nodes else Markup("a narrator")
        verb = Markup(" is") if len(weak_nodes) <= 1 else Markup(" are")
        template = RULE_SENTENCE.get(rule, "The rules give {grade}.")
        sentence = Markup(template).format(
            grade=grade, weak=weak + verb, weak_cap=weak + verb, them="him" if len(weak_nodes) <= 1 else "them",
            it="it" if len(phrases) <= 1 else "each",
            a_weakness="a light weakness" if len(phrases) <= 1 else "light weaknesses",
            covered="another chain of this saying avoids it" if len(phrases) <= 1 else "other chains of this saying avoid each of them",
            uncovered="no other chain of this saying avoids it" if len(phrases) <= 1 else "no set of other chains of this saying avoids them all",
            defects=join(phrases) if phrases else Markup("a light weakness"),
            defects_cap=_cap(join(phrases)) if phrases else Markup("A weakness"))
        witnesses = []
        for w in witness_step.get("witnesses", []) if rule in ("hasan_li_ghayrihi", "sahih_li_ghayrihi") else []:
            wid = w.get("witness_sanad")
            name, gloss = DIVERGENCE.get(w.get("divergence"), (w.get("divergence"), ""))
            witnesses.append({"sanad": wid, "group": w.get("group") if w.get("cross_group") else None,
                              "covers": join([names.html(n) for n in w.get("nodes", [])]),
                              "kind": name, "gloss": gloss, "joins": names.html(w["joins_at"]) if w.get("joins_at") else None,
                              "chain": chain_view(chains_by_id.get(wid), corpus, names) if wid in chains_by_id else None})
        uncovered = witness_step.get("uncovered") if rule in ("daif", "hasan_li_dhatihi") else None
        readings.append({"key": key, "label": label, "rule": rule, "code": code, "grade": grade, "sentence": sentence,
                         "names": names,
                         "sanad": sid, "chain": chain_view(chain, corpus, names) if chain else None,
                         "weak": set(weak_nodes) | ({blocking.get("node")} if blocking and blocking.get("node") else set()),
                         "witnesses": witnesses, "uncovered": uncovered})
    same = (readings[0]["rule"], readings[0]["code"], readings[0]["sanad"]) == (readings[1]["rule"], readings[1]["code"], readings[1]["sanad"])
    return {"readings": readings[:1] if same else readings, "differ": not same,
            "recorded": recorded_html(record.get("matn_no_group"), record.get("recorded_label")),
            "n_chains": record.get("n_chains")}


def _cap(text):
    s = str(text)
    if s and s[0].islower():
        return Markup(s[0].upper() + s[1:])
    return text


def chain_view(chain, corpus, names):
    if not chain:
        return None
    en, title, ar, _ = corpus.book(chain["book_id"])
    return {"sanad": chain["sanad_id"], "book": title or SHORT_BOOK.get(chain["book_id"]) or en or ar, "book_ar": ar,
            "number": chain.get("no_inbook"), "standard": chain.get("standard"),
            "people": chain_people(chain, corpus.people, names, corpus.scale)}


# ---------------------------------------------------------------- the story view as page data

def story_payload(story, names, corpus, record, steps, cases=()):
    """Compact JSON for the browser, and the same content as an outline for the page (and screen readers)."""
    if story is None:
        return None, None
    people_info = {}

    def describe(node):
        if node in people_info:
            return people_info[node]
        n = story["nodes"].get(node)
        p = names.person(node)
        entry = {"en": p["en"], "ar": p["ar"]}
        if p["short"] and p["short"] != p["en"]:
            entry["short"] = p["short"]
        if p["page"]:
            entry["rid"] = p["rid"]
        if n is not None and n["kind"] == "book":
            entry["book"] = int(node[1:])
            entry["chains"] = story["weight"].get(node, 0)
        elif node.startswith("r"):
            person = corpus.people.get(int(node[1:]), {})
            level = vocab.level(person.get("rank_no"))
            entry["level"] = level["n"] if level else 0
            if person.get("rank"):
                entry["label"] = person["rank"]
            year, raw = person.get("death_year"), person.get("death_year_raw")
            if raw and str(raw).strip() not in ("", str(year)):
                entry["dr"] = str(raw)
            elif year and year > 0:
                entry["d"] = year
            places = [corpus.place(x) or x for x in corpus.places(int(node[1:]))][:3]
            if places:
                entry["places"] = places
            if person.get("tabaka"):
                entry["gen"] = person["tabaka"]
        elif node.startswith("u"):
            entry.update({"level": 1})
        if n is not None and n["kind"] != "book":
            entry["chains"] = story["weight"].get(node, 0)
            entry["students"] = sum(1 for _, s in story["students"][node] if story["nodes"][s]["kind"] != "book")
            entry["alive"] = story["alive"].get(node, 0)
            if node in story["marked"]:
                roles = []
                if node in (record.get("common_links") or []):
                    roles.append("cl")
                if node in (record.get("common_links_juynboll") or []):
                    roles.append("clj")
                for i, th in enumerate(THRESHOLDS):
                    key = "cut_vertices" if th == "all" else f"cut_vertices_{th}"
                    if node in (record.get(key) or []):
                        roles.append(f"cut{i}")
                entry["roles"] = roles
        if node in scoped:
            entry.setdefault("roles", []).append("scut")
            entry["scope"] = scoped[node]
        people_info[node] = entry
        return entry

    scoped = {}
    for case in cases:   # the classical account's single line (a gold check's scoped cut vertices)
        companion = (case.get("scope") or {}).get("companion")
        for node in ((case.get("expect") or {}).get("cut_vertices_eq") or {}).get("all") or []:
            if companion and node in story["nodes"]:
                scoped[node] = names.short(f"r{companion}")
    item_ids = {}
    items_out = []
    for row in story["rows"]:
        for item_id in row["items"]:
            item_ids[item_id] = len(item_ids)
    for item_id in item_ids:
        item = story["items"][item_id]
        members = item["members"]
        entry = {"k": item["kind"], "n": item["count"], "c": item["chains"], "a": item["alive"]}
        if item["kind"] in ("person", "book"):
            entry["p"] = members[0]
            describe(members[0])
        elif item["kind"] in ("group", "band", "books"):
            entry["m"] = members[:storylib.MEMBERS]
            for m in entry["m"]:
                describe(m)
            entry["label"] = group_label(item, story, names, row_gen(story, item_id))
        items_out.append(entry)
    lines = {}
    texts = {}
    for th in THRESHOLDS:
        routes = story["lines"].get(th, [])
        lines[th] = [[item_ids[i] for i in line["items"] if i in item_ids] for line in routes[:storylib.MAX_LINES]]
        texts[th] = {"k": record.get(f"kappa_{th}") or 0, "total": len(routes),
                     "nodes": [[n for n in line["nodes"] if not n.startswith("b")][:12]
                               + [n for n in line["nodes"] if n.startswith("b")][-1:]
                               for line in routes[:storylib.MAX_LINES]],
                     "text": str(threshold_sentence(th, record, story, names, steps, corpus.people))}
        for line in routes[:storylib.MAX_LINES]:
            for n in line["nodes"]:
                describe(n)
    rows = [{"g": r["gen"], "label": vocab.generation_label(r["gen"]) if not r.get("band") else "Their students, and theirs",
             "band": bool(r.get("band")), "i": [item_ids[i] for i in r["items"]]} for r in story["rows"]]
    links = [[item_ids[a], item_ids[b], w, m] for (a, b), (w, m) in story["links"].items() if a in item_ids and b in item_ids]
    payload = {"rows": rows, "items": items_out, "links": links, "lines": lines, "th": texts, "people": people_info}
    story["people_info"] = people_info
    outline = [{"label": row["label"], "entries": [_outline_item(items_out[i], people_info) for i in row["i"]]} for row in rows]
    return payload, outline


def row_gen(story, item_id):
    for row in story["rows"]:
        if item_id in row["items"]:
            return row["gen"]
    return None


def first_row_note(story, record):
    """One line when the tree's first row holds more people than the companions the lead sentence gives.

    The lead (`glance`) names up to four people who report the saying from the Prophet himself, or counts the
    record's named `companions` when there are more; the first row also holds unnamed people of that generation and
    people who heard it from another narrator."""
    n_comp = record.get("companions") or 0
    if not story or not n_comp:
        return None
    nodes, teachers = story["nodes"], story["teachers"]
    kinds = ("narrator", "ucomp", "mubham")
    top = [k for k, n in nodes.items() if n["kind"] in kinds and any(t == "P" for _, t in teachers.get(k, ()))]
    if not top:
        return None
    row = [k for k, n in nodes.items() if n["kind"] in kinds and n.get("layer") == 1]
    lead = [k for k in top if nodes[k]["kind"] == "narrator"] if len(top) > 4 else top
    if len(top) > 4 and len(lead) != n_comp or not set(lead) <= set(row) or len(row) <= len(lead):
        return None
    rest = [k for k in row if k not in lead]
    if len(lead) == 1:
        parts = ["the companion named above"]
    else:
        parts = [f"the {len(lead):,} companions {'counted' if len(top) > 4 else 'named'} above"]
    unnamed = [k for k in rest if nodes[k]["kind"] == "ucomp"]
    unknown = [k for k in rest if nodes[k]["kind"] == "mubham"]
    via = [k for k in rest if nodes[k]["kind"] == "narrator"]
    if unnamed:
        parts.append(f"{len(unnamed):,} unnamed {'companion' if len(unnamed) == 1 else 'companions'}")
    if unknown:
        parts.append(f"{len(unknown):,} unnamed {'narrator' if len(unknown) == 1 else 'narrators'}")
    if via:
        same = all(nodes.get(t, {}).get("layer") == 1 for k in via for _, t in teachers.get(k, ()))
        parts.append(f"{len(via):,} who heard it from {'another companion' if same else 'another narrator'} "
                     "rather than from the Prophet")
    listed = ", ".join(parts[:-1]) + (" and " if len(parts) == 2 else ", and ") + parts[-1]
    return f"The tree’s first row holds {len(row):,} people: {listed}."


def group_label(item, story, names, gen):
    n = item["count"]
    anchor = item.get("anchor")
    if item["kind"] == "books":
        return f"{n:,} more books"
    if gen == 1:
        return f"{n:,} more companions"
    if anchor in (None, "P") or story["items"].get(anchor, {}).get("kind") != "person":
        if item["kind"] == "band":
            g = item["gens"]
            return f"Other lines: {n:,} narrators, generations {g[0]}–{g[1]}" if g[0] != g[1] else f"Other lines: {n:,} narrators"
        return f"{n:,} more narrators"
    who = names.short(anchor)
    if item["kind"] == "band":
        g = item["gens"]
        span = f", generations {g[0]}–{g[1]}" if g[0] != g[1] else ""
        return f"{who}’s line: {n:,} {'narrator' if n == 1 else 'narrators'}{span}"
    if item.get("direct"):
        return f"{n:,} students of {who}"
    return f"{n:,} narrators in {who}’s line"


def _outline_item(item, people):
    if item["k"] in ("person", "book"):
        p = people.get(item["p"], {})
        return {"en": p.get("short") or p.get("en"), "ar": p.get("ar"), "rid": p.get("rid"), "chains": item["c"]}
    if item["k"] == "prophet":
        return {"en": "The Prophet", "ar": "النبي ﷺ", "chains": item["c"]}
    return {"en": item["label"], "ar": None, "chains": item["c"]}


def threshold_sentence(th, record, story, names, steps, people):
    """What changes at a filter step, in words: the count, the narrators every line then passes through,
    and the companions whose chains no longer reach the books."""
    k = record.get(f"kappa_{th}") or 0
    k_all = record.get("kappa_all") or 0
    phrase = vocab.threshold(th)["phrase"]
    if th == "all":
        if k == 0:
            return Markup("No unbroken line from a companion reaches the books.")
        return Markup("With everyone counted, {k} {lines} share no narrator.").format(
            k=k, lines="independent line" if k == 1 else "independent lines")
    head = Markup("{phrase}, {k} {lines} {verb}").format(
        phrase=_cap(Markup(phrase)), k=k, lines="independent line" if k == 1 else "independent lines",
        verb="remains" if k == 1 else "remain")
    if k == 0:
        head = Markup("{phrase}, no line reaches the books").format(phrase=_cap(Markup(phrase)))
    cut = ((steps or {}).get(th, [{}])[0].get("data", {}).get("cut")) or []
    people_cut = [c for c in cut if c.startswith(("r", "u"))]
    if 0 < k <= 4 and people_cut and k < k_all:
        head += Markup(": every remaining line passes through {names}").format(
            names=join([names.html(c) for c in people_cut]) if k == 1 else Markup(" or ").join([names.html(c) for c in people_cut]))
    head += Markup(".")
    bit = THRESHOLDS.index(th)
    lost = []
    if story:
        for comp, n in story["nodes"].items():
            if n["kind"] not in ("narrator", "ucomp") or not any(t == "P" for _, t in story["teachers"][comp]):
                continue
            if (story["alive"].get(comp, 0) >> 0) & 1 and not reaches(story, comp, bit):
                lost.append(comp)
    if lost:
        lost.sort(key=lambda c: -story["weight"][c])
        example, every = failing_example(story, lost, th, people)
        tail = Markup(" The chains of {names} no longer reach the books").format(names=join([names.html(c) for c in lost[:4]])
                                                                                + (Markup(f" and {len(lost) - 4} more") if len(lost) > 4 else ""))
        if example:
            node, level = example
            what = ("each of them has a narrator rated below this step" if every else
                    "each of them is broken or has a narrator rated below this step")
            tail += Markup(": {what}, such as {who} ({lvl})").format(
                what=what, who=names.html(node),
                lvl="unnamed" if node.startswith("m") else level["name"].lower() if level else "unrated")
        head += tail + Markup(".")
    return head


def reaches(story, start, bit):
    """Whether any route from this node to a book survives at the threshold (edge masks)."""
    seen, stack = {start}, [start]
    out = defaultdict(list)
    for (u, v), (chains, mask) in story["edges"].items():
        if mask >> bit & 1:
            out[u].append(v)
    while stack:
        node = stack.pop()
        if story["nodes"][node]["kind"] == "book":
            return True
        for v in out[node]:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return False


@lru_cache(maxsize=1)
def _scale():
    from itibar import grades
    return grades.load()


def in_book_role(story, down, node, sid):
    """Whether `node` holds a book role in chain `sid`: a compiler or book transmitter at the foot of the chain, or a
    compiler just above his book's transmitter. Book roles are exempt from thresholds."""
    def below(n):
        return next((v for v, chains in down[n] if sid in chains), None)

    def at_foot(n):
        b = below(n)
        return b is not None and story["nodes"][b]["kind"] == "book"

    row = story["nodes"][node]
    if not row.get("compiler_role"):
        return False
    if at_foot(node):
        return True
    nxt = below(node)
    return nxt is not None and bool(story["nodes"][nxt].get("book_transmitter_role")) and at_foot(nxt)


def failing_example(story, companions, th, people):
    """The narrator who fails threshold `th` in the most chains from these companions (in each chain the one nearest
    the companion; book roles are exempt), with his level, and whether every such chain has
    one (the rest are broken). A chain counts at a trust threshold only if all its narrators pass it (D123), so this
    names someone who does fail, not a trusted narrator whose chains fail elsewhere. ((node, level) | None, bool)"""
    scale = _scale()
    need = scale.thresholds[th]
    down = defaultdict(list)
    for (u, v), (chains, _) in story["edges"].items():
        down[u].append((v, chains))
    count, weight, total = defaultdict(int), story["weight"], 0
    for comp in companions:
        for sid in sorted(story["edges"].get(("P", comp), [set(), 0])[0]):
            total += 1
            node, seen = comp, set()
            while node not in seen:
                seen.add(node)
                nxt = next((v for v, chains in down[node] if sid in chains), None)
                if nxt is None or story["nodes"][nxt]["kind"] == "book":
                    break
                kind = story["nodes"][nxt]["kind"]
                rid = int(nxt[1:]) if kind == "narrator" else None
                fails = kind == "mubham" or (kind == "narrator" and scale.ordinal(
                    (people.get(rid) or {}).get("rank_no"), False, rid) < need)
                if fails and not in_book_role(story, down, nxt, sid):
                    count[nxt] += 1
                    break
                node = nxt
    if not count:
        return None, False
    node = min(count, key=lambda n: (-count[n], -weight[n], n))
    level = vocab.level((people.get(int(node[1:])) or {}).get("rank_no")) if node.startswith("r") else None
    return (node, level), sum(count.values()) == total


LINK_COLUMNS = (("common_links", "cl_death_year", "cl_death_year_raw"),
                ("common_links_juynboll", "cl_juynboll_death_year", "cl_juynboll_death_year_raw"))


def common_links(record, names):
    """The common links by our rule and by Juynboll's (D266), each with the death date."""
    return [[{"html": names.html(n), "died": vocab.died(y, r)} for n, y, r in zip(*(record.get(c) or [] for c in columns))]
            for columns in LINK_COLUMNS]


def specialist(record, steps, names, cases):
    rows = []
    for th in THRESHOLDS:
        cut_key = "cut_vertices" if th == "all" else f"cut_vertices_{th}"
        rows.append({"key": th, "label": vocab.threshold(th)["label"], "levels": vocab.threshold(th)["levels"],
                     "k": record.get(f"kappa_{th}"), "lower": record.get(f"kappa_lower_{th}"),
                     "cut": [names.html(c) for c in (record.get(cut_key) or [])]})
    nc = vocab.number_class(record.get("number_class"))
    links, his = common_links(record, names)
    cut_years = zip(record.get("cut_vertices") or [], record.get("cut_death_year") or [], record.get("cut_death_year_raw") or [])
    cuts = [{"html": names.html(n), "died": vocab.died(y, r)} for n, y, r in cut_years]
    scoped = []
    for case in cases:
        companion = (case.get("scope") or {}).get("companion")
        if companion and case.get("scoped", {}).get("κ all"):
            total, _, kept = case["scoped"].get("scope chains (kept)", "").partition(" (")
            scoped.append({"who": names.html(f"r{companion}"), "total": total, "kept": kept.rstrip(")") or total,
                           "k": case["scoped"]["κ all"], "k_thiqa": case["scoped"].get("κ thiqa+")})
            break
    return {"rows": rows, "number_class": nc, "common": links, "common_juynboll": his, "cuts": cuts, "scoped": scoped,
            "zero": ZERO_REASONS.get(record.get("kappa_zero_reason"))}


def _plain(value):
    from decimal import Decimal
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "tolist"):
        return _plain(value.tolist())
    if isinstance(value, float) and value != value:
        return None
    return value


RECORD_SKIP = ("disjoint_routes_all", "nass")   # the routes are in receipt_structure; the opening is kept


def network_column(key):
    """A per-report column added by `make network` (docs/prompts/network.md). No page shows these yet, so they stay
    out of each report's JSON, which keeps the published tree its size; records.parquet has them."""
    return (key.startswith(("n_join_", "earliest_")) or key in ("network_version", "n_dated_chains")
            or (key.startswith("kappa_") and ("_by_" in key or key.endswith("_dated"))))


def rule_column(key):
    """κ at a trust threshold under structure version 5's node rule (`kappa_node_θ`, D123). A diagnostic for the
    audit; records.parquet has it."""
    return key.startswith("kappa_node_")


def record_json(record):
    """The stored record, with its receipts parsed, for download (records.parquet has every column)."""
    out = {}
    for key, value in record.items():
        if "theme" in record and key in ("parent", "matn_no_group", "theme"):
            continue
        if "theme" in record and key == "group_id":
            value = record["theme"]
        if key in RECORD_SKIP or network_column(key) or rule_column(key):
            continue
        if key in ("receipt", "receipt_v2", "receipt_structure") and isinstance(value, str):
            value = json.loads(value)
        out[key] = _plain(value)
    return out
