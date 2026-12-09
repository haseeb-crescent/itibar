"""One version per text, tied to the right chain (DECISIONS D124-D132) -> out/texts.parquet.

A hadith record (`hadiths` row) holds one or more chains and one or more closing segments. The record is read as a
sequence of narrator mentions (`hadith_rawis`, with offsets) and the gaps between them:

1. **Chains to mentions.** Each chain (`sanad_rawis`, pos 1 upward; break markers have no mention) is matched in
   order to the mentions, anchored on its lowest narrator. Mentions inside the source's matn span
   (`matn_start`..`matn_end`) are names in the text and never match. A chain whose lowest narrator is named before
   the text is a chain *of the text*; one named after it is a chain the compiler added later (Muslim's «ح وحدثنا …
   بهذا الإسناد مثله»). A later chain may not run across a gap that closes a block (a reference, a note or text).
2. **Blocks.** The chains before the text form the main block; its closing segment runs from the end of the last
   mention on its chains to the first later chain (or the end of the record). Later chains form blocks of their own,
   each ending at a gap that is not a mere connector («ح وحدثنا», «قالا حدثنا», «كلاهما عن»).
3. **Each closing segment** is parsed by segment.py into a version: its tokens and their segments, its kind, its
   reference («مثله», «نحوه», «بهذا الإسناد»), its stated differences and any wording designation.
4. **Attribution.** One chain: the text is that chain's. «واللفظ لفلان»: the chains through that mention. Otherwise
   the text is evidence for the narrator where all the block's chains meet (`meeting_rawi`) and everyone above him,
   and belongs to none of the branches below him. `alt_chains` stores the "last chain owns the text" rule (al-Bukhārī's
   habit) for 3b's sensitivity test. A note naming a narrator («وفي رواية ابن أبي عمر: من أحصاها») becomes a version of
   its own for the chains through him, of kind *_except, pointing at the main version.
5. **References** resolve to the record's own main version, else to the nearest earlier version with text in the same
   book (to the one whose chains carry the narrator named in «بمثل حديث فلان», where named), followed through other
   references (resolve()).
6. **Copies of earlier books** (the network's join class (a), out/network/chains.parquet): when a version's chain
   runs through an earlier compiler whose book has a version of the same report from the same teacher, the link and
   whether the comparison texts are identical (book_copies()).
"""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from itibar import data, grades, paths
from itibar.text import lexicon as L
from itibar.text import normalize as N
from itibar.text import segment as S

VERSION = 1
KINDS = ("full", "partial", "same_as", "similar_to", "same_except", "similar_except", "no_text")
TEXT_KINDS = ("full", "partial")


def out_path():
    return paths.OUT_DIR / "texts.parquet"


@dataclass
class Rec:
    id: int
    book_id: int
    no_inbook: int
    group_id: int | None
    type_no: int
    nass: str
    ms: int | None
    me: int | None
    mentions: list[tuple[int, int, int]]     # (rawi, start, end) in text order
    chains: list[tuple[int, tuple[int, ...]]]  # (sanad_id, rawis)
    ayas: list[tuple[int, int]]


# ---------------------------------------------------------------- gaps between mentions

_STRONG = set(N.normalize_text("حدثنا وحدثنا حدثني وحدثني أخبرنا وأخبرنا أخبرني وأخبرني أنبأنا وأنبأنا ح ثنا "
                               "وثنا وحدثناه وحدثنيه حدثناه حدثنيه وأخبرناه أخبرناه").split())
_NA = set(N.normalize_text("نا ونا أنا وأنا ثنا وثنا أخبرناه أنبأنا").split())
_LEAD = set(N.normalize_text("ح و وحدثنا حدثنا وحدثني حدثني وأخبرنا أخبرنا أخبرني وأخبرني قال وقال ثنا نا وثنا "
                             "ونا أنا وأنا أنبأنا وأنبأنا وحدثناه وحدثنيه حدثناه حدثنيه وحدثنيهما وأخبرناه وأخبرنيه "
                             "قالا وبه به وبإسناده قال وحدثناهما وحدثناها أخبرناه أخبرنيه أنبأناه وأنبأناه "
                             "أنبأنيه ثناه فحدثناه حدثناهما أخبرناهما فيما وهذا وذلك").split())


def gap_kind(text: str) -> str:
    """connector | designation | closing, for the text between two narrator mentions."""
    toks = N.cmp_tokens(N.tokens(text))
    if not toks:
        return "connector"
    s = " " + " ".join(toks) + " "
    if S.RE_SAME.search(s) or S.RE_SIMILAR.search(s) or S.RE_CUT.search(s) or S.RE_ISNAD.search(s) \
            or S.RE_EXCEPT.search(s):
        # «بإسناده» between two chains of one block is rare; a reference closes the block
        return "closing"
    if L.DESIGNATION.search(s):
        rest = [t for t in toks if t not in L.CONNECTOR_EXTRA]
        return "designation" if len(rest) <= L.CONNECTOR_SLACK + 2 else "closing"
    rest = [t for t in toks if t not in L.CONNECTOR_EXTRA]
    return "connector" if len(rest) <= L.CONNECTOR_SLACK else "closing"


def _dialogue(gap: str) -> bool:
    """A narrator's exchange inside the chain, before the source's text start («عن الزهري، قال: سألته، هل صلى
    النبي ﷺ؟ قال: أخبرني سالم»): short, no reference or speech formula of the Prophet, and ends in a strong
    transmission verb right before the next name."""
    toks = N.cmp_tokens(N.tokens(gap))
    if not toks or len(toks) > 30 or not any(w in _STRONG for w in toks[-2:]):
        return False
    s = " " + " ".join(toks) + " "
    return not (re.search(" (?:" + L.PROPHET + ") (?:" + L.SPEECH + ") ", s))


def _align(needle: list[int], ments: list[tuple[int, int, int]], idx: list[int], barrier: set[int],
           text_after: int | None = None, soft: set[int] = frozenset()) -> list[int]:
    """In-order match of needle (rawi ids, lowest first) to ments[idx...], anchored on the lowest narrator that is
    named at all; returns matched mention indices (into ments). A step may not cross a closing gap (barrier holds i
    when the gap after mention i closes a block), except the text itself (the gap after mention `text_after`), which
    a chain may cross once, at a cost: a chain whose lower narrators are written once before the text and whose
    upper ones follow it («قال: وحدثنا عبيد الله، عن سعيد … مثله») continues there. Among anchors, the most matches
    win, then the fewest crossings, then the fewest mentions skipped between matches (a teacher named in two
    chains, «حدثنا أبو بكر، حدثنا وكيع ح وحدثنا أبو بكر، حدثنا ابن نمير», anchors each chain on its own mention),
    then the earliest anchor."""
    pos: dict[int, list[int]] = {}
    for k, i in enumerate(idx):
        pos.setdefault(ments[i][0], []).append(k)
    for a, r in enumerate(needle):
        if r not in pos:
            continue
        best, best_score = [], None
        for k0 in pos[r]:
            got = [idx[k0]]
            k = k0
            crossed = skipped = 0
            for r2 in needle[a + 1:]:
                kk = k + 1
                while kk < len(idx) and ments[idx[kk]][0] != r2:
                    kk += 1
                if kk >= len(idx):
                    continue
                span = [idx[x] for x in range(k, kk)]
                if any(i in barrier for i in span if i != text_after):
                    break
                if any(i in soft for i in span[:-1]):     # a dialogue gap: the next narrator must follow it
                    break
                c = sum(1 for i in span if i == text_after)
                if crossed + c > 1:
                    break
                crossed += c
                skipped += kk - k - 1
                got.append(idx[kk])
                k = kk
            score = (len(got), -crossed, -skipped, -k0)
            if best_score is None or score > best_score:
                best, best_score = got, score
        return best
    return []


# ---------------------------------------------------------------- one record

def _trim_lead(toks: list[N.Tok]) -> list[N.Tok]:
    """Drop the next block's leading transmission words («وحدثنا», «ح») from the end of a closing segment."""
    k = len(toks)
    while k > 0 and (toks[k - 1].kind != "word" or toks[k - 1].cmp in _LEAD):
        k -= 1
    return toks[:k]


_NAME_HEADS = {"عبد", "ابو", "ام", "بن", "بنت"}
# relay words a chain's own stretch may hold besides names («عن أبيه عامر بن ربيعة يخبره عن النبي ﷺ»)
_RELAY = set(N.normalize_text("يخبره يحدثه يرفعه يرويه يسنده أبيه أمه جده عمه خاله أخيه مولاه").split())


def _head_cut(w: str, k: int, want: list[str], mt: list[str]) -> bool:
    """True when the designation's word `w` is the head of a compound name in the mention but not in the designation:
    «واللفظ لعبد» is ʿAbd b. Ḥumayd, never «عبد الله بن مسعود» (D132). The head must be followed in the mention by
    the designation's next word, or (when the designation stops there) by «بن»/«بنت» or nothing."""
    if w not in _NAME_HEADS:
        return False
    nxt = want[k + 1] if k + 1 < len(want) else None
    for j, m in enumerate(mt):
        if m != w:
            continue
        after = mt[j + 1] if j + 1 < len(mt) else None
        if nxt is not None and after == nxt:
            return False
        if nxt is None and after in (None, "بن", "بنت"):
            return False
    return True


def _resolve_designation(x: str, ments, cand: list[int], before: int, nass: str) -> list[int]:
    """Mention indices designated by «واللفظ لـX» among candidate mentions `cand` (indices into ments)."""
    x = x.strip()
    words = x.split()
    if not words:
        return []
    w0 = words[0]
    prior = [i for i in cand if ments[i][2] <= before] or cand
    if w0 in ("له", "لهما", "لهم", "لفظه") or (w0.startswith("ل") and w0[1:] in ("ه", "هما", "هم")):
        n = 2 if w0.endswith("هما") else 1
        return sorted(prior, key=lambda i: ments[i][1])[-n:]
    if w0.startswith("ل") and len(w0) > 2:
        words = [w0[1:]] + words[1:]
    if words[0] in ("حديث", "حديثه") and len(words) > 1:
        words = words[1:]
    canon = {"ابي": "ابو", "ابا": "ابو", "ابن": "بن", "لابن": "بن"}
    want = [canon.get(w, w) for w in words[:3] if w not in ("الا", "قال", "قالا")]
    best, score = [], 0
    for i in cand:
        mt = N.normalize_text(nass[ments[i][1]:ments[i][2]]).split()
        if mt and mt[0].startswith("و") and mt[0][1:] in want:      # «وعبد بن حميد»: the conjunction, not «وكيع»
            mt[0] = mt[0][1:]
        mt = [canon.get(w, w) for w in mt]
        sc = sum(1 for k, w in enumerate(want) if w in mt and not _head_cut(w, k, want, mt))
        if sc > score:
            best, score = [i], sc
        elif sc == score and sc > 0:
            best.append(i)
    if score == 0:
        return []
    if len(best) > 1:
        best = [max((i for i in best), key=lambda i: (ments[i][2] <= before, ments[i][1]))]
    return best


_HEADS = ("عبد", "ابو", "ابي", "ابا", "ابن", "ام")


def _companion_names(nass: str, ments, comp: set[int]) -> tuple[tuple[str, ...], ...]:
    """How the block's companions may be named inside the text («قال عبد الله», «قال أبو هريرة»): the first word of
    each companion mention, or the first two when the first is a name head; «أبي/أبا» also as «أبو»."""
    out = set()
    for r, st, en in ments:
        if r not in comp:
            continue
        w = N.normalize_text(nass[st:en]).split()
        if w and w[0].startswith("و") and w[0][1:] in _HEADS:
            w[0] = w[0][1:]
        if not w:
            continue
        p = tuple(w[:2]) if w[0] in _HEADS and len(w) > 1 else tuple(w[:1])
        out.add(p)
        if p[0] in ("ابو", "ابي", "ابا"):
            out.update((h,) + p[1:] for h in ("ابو", "ابي", "ابا"))
    return tuple(sorted(out))


def _meeting(chains: list[tuple[int, ...]], gaps: set[int]) -> int | None:
    """The narrator where all the chains meet: the one nearest the compiler that every chain passes through (the
    point where a tahwil joins, «… ح وحدثنا … قالا: حدثنا الليث عن أبي الزبير …»). Below him the chains part, and
    the text belongs to none of those branches; it is evidence for him and for everyone above him. When the lines
    part again above him and rejoin (Muslim 403: Abū al-Zubayr from Saʿīd b. Jubayr and from Ṭāwūs), he is still
    the meeting narrator, not the companion (D132). The compiler (pos 0) and unidentified narrators are left out."""
    seqs = [[r for r in c[1:] if r not in gaps] for c in chains]
    if not seqs or any(not q for q in seqs):
        return None
    common = set.intersection(*(set(q) for q in seqs))
    return next((int(r) for r in seqs[0] if r in common), None)


def split(rec: Rec, ctx: dict) -> list[dict]:
    """The versions of one record (references not yet resolved)."""
    nass = rec.nass or ""
    L_ = len(nass)
    ments = rec.mentions
    gaps = ctx["gaps"]
    companion = ctx["companion"]
    attribution_gaps = gaps | ctx.get("attribution_gaps", set())
    ms = rec.ms if rec.ms is not None and 0 <= rec.ms <= L_ else None
    me = rec.me if rec.me is not None and (ms or 0) <= rec.me <= L_ else L_
    if ms is None:
        ms = max((e for _, _, e in ments), default=0)
    pre = [i for i, m in enumerate(ments) if m[1] < ms]
    # a chain added after the text may sit inside the source's matn span («… قال: وحدثنا عبيد الله، عن …
    # مثله»): the first mention there after a strong transmission verb opens the later region, if a chain starts
    # at it (checked below)
    me_src = me
    for i, m in enumerate(ments):
        if ms <= m[1] < me:
            prev_end = max([ments[j][2] for j in range(i) if ments[j][2] <= m[1]] + [ms])
            lead = N.cmp_tokens(N.tokens(nass[max(prev_end, m[1] - 40):m[1]]))[-3:]
            if any(w in _STRONG for w in lead):
                me = m[1]
                break
    # «وقال عبد الله بن رجاء: حدثنا حرب»: names joined by connectors to the first later one open the region too
    first = next((i for i, m in enumerate(ments) if m[1] >= me), None)
    if first is not None:
        j = first
        while j - 1 >= 0 and ments[j - 1][1] >= ms and gap_kind(nass[ments[j - 1][2]:ments[j][1]]) == "connector":
            j -= 1
        me = min(me, ments[j][1])
    post = [i for i, m in enumerate(ments) if m[1] >= me]

    # closing gaps among later mentions (barriers for alignment) and among earlier ones
    barrier: set[int] = set()
    soft: set[int] = set()
    gkind: dict[int, str] = {}
    for seq in (pre, post):
        for a, b in zip(seq, seq[1:]):
            gap = nass[ments[a][2]:ments[b][1]]
            k = gap_kind(gap)
            if k == "closing" and seq is pre and _dialogue(gap):
                k = "dialogue"
                soft.add(a)
            gkind[a] = k
            if k == "closing":
                barrier.add(a)

    # ---- chains to mentions
    aligned: dict[int, list[int]] = {}
    where: dict[int, str] = {}
    allm = pre + post
    text_after = pre[-1] if pre and post else None
    pre_set = set(pre)
    taken: set[int] = set()
    post_set0 = set(post)
    for sid, rawis in rec.chains:
        needle = [r for p, r in enumerate(rawis) if p >= 1 and r not in gaps]
        got = _align(needle, ments, allm, barrier, text_after, soft) if allm else []
        if got and set(got) <= taken:
            # every name it matched belongs to an earlier chain (another compiler's copy of one chain, or the lower
            # part of a longer one): if the record writes these narrators out again after the text, as fully, this
            # chain is that later run («… . وحدثنا <the same narrators> بمثله»); a chain named once stays put
            used_here = set(got)
            again = _align(needle, ments, [i for i in allm if i not in used_here], barrier, text_after, soft)
            if len(again) == len(got) and all(i in post_set0 for i in again):
                got = again
        taken.update(got)
        if not got:
            aligned[sid], where[sid] = [], "unaligned"
        else:
            aligned[sid] = got
            where[sid] = "pre" if got[-1] in pre_set else "post"
            # «… فقال: أمراء الأجناد: عمرو بن العاص، وخالد بن الوليد … كل هؤلاء سمعوه من النبي ﷺ» (Ibn Khuzayma,
            # b10#649): a chain named before the text whose companion is named only inside it carries the text (D148)
            # — only when that last name is the chain's companion and no transmission word comes between
            if where[sid] == "post" and len(got) > 1 and all(i in pre_set for i in got[:-1]) \
                    and ments[got[-1]][0] == rawis[-1] and not (
                    set(N.cmp_tokens(N.tokens(nass[ments[got[-2]][2]:ments[got[-1]][1]]))) & (_STRONG | _NA)):
                where[sid] = "pre"

    # ---- blocks after the text
    post_chains = [sid for sid, _ in rec.chains if where[sid] == "post"]
    if me < me_src and not any(ments[aligned[s][0]][1] < me_src for s in post_chains):
        # no chain starts inside the matn span: the names there were the text's own
        me = me_src
        post = [i for i, m in enumerate(ments) if m[1] >= me]
        for sid, rawis in rec.chains:
            if where[sid] == "post" and ments[aligned[sid][-1]][1] < me:
                where[sid], aligned[sid] = "unaligned", []
        post_chains = [sid for sid, _ in rec.chains if where[sid] == "post"]
    blocks: list[dict] = []
    if post_chains:
        post_set = set(post)
        used = sorted({i for sid in post_chains for i in aligned[sid] if i in post_set}, key=lambda i: ments[i][1])
        cur: list[int] = []
        for k, i in enumerate(used):
            cur.append(i)
            nxt = used[k + 1] if k + 1 < len(used) else None
            gap_txt = nass[ments[i][2]:ments[nxt][1]] if nxt is not None else ""
            if nxt is None or gap_kind(gap_txt) == "closing":
                blocks.append({"ments": cur, "seg_from": ments[i][2],
                               "seg_to": ments[nxt][1] if nxt is not None else L_})
                cur = []
        for b in blocks:
            b["chains"] = [sid for sid in post_chains if aligned[sid] and aligned[sid][-1] in b["ments"]]
        blocks = [b for b in blocks if b["chains"]]
    # the main block
    main_chains = [sid for sid, _ in rec.chains if where[sid] in ("pre", "unaligned")]
    if not main_chains and rec.chains and not post_chains:
        main_chains = [sid for sid, _ in rec.chains]
    mm = sorted({i for sid in main_chains for i in aligned.get(sid, []) if i in pre_set})
    if mm:
        ts = max(ments[i][2] for i in mm)
    elif pre:
        ts = max(ments[i][2] for i in pre)
    else:
        ts = 0
    if not rec.chains:
        # no chain data: the names are mostly untagged («حدثني المثنى، قال: ثنا أبو حذيفة …»), so the source's
        # own text start is the better boundary
        ts = max(ts, ms)
    if blocks:
        first_post = min(ments[b["ments"][0]][1] for b in blocks)
        te = first_post
    else:
        te = L_
    out: list[dict] = []
    rawis_of = dict(rec.chains)
    name_words = frozenset(N.normalize_text(" ".join(nass[st:en] for _, st, en in ments)).split())

    def chain_order(sids):
        return sorted(sids, key=lambda s: (ments[aligned[s][0]][1] if aligned.get(s) else 10 ** 9, s))

    def make(k: int, sids: list[int], a: int, b: int, position: str, block_ments: list[int], designation_gap=None):
        quran = [(qa, qb) for qa, qb in rec.ayas if qa < b and qb > a]
        toks = N.tokens(nass[a:b], base=a, quran=quran)
        if position != "main" or b < L_:
            toks = _trim_lead(toks)
        chain_narr = {r for s in sids for r in rawis_of[s][1:-1] if r not in gaps}
        comp = {rawis_of[s][-1] for s in sids}
        mlist = [S.Mention(r, st, en, chain_narrator=(r in chain_narr and r not in comp), companion=r in comp)
                 for r, st, en in ments if a <= st < b]
        p = S.parse(toks, nass, rec.book_id, mlist, main=(position == "main"), names=name_words,
                    companions=_companion_names(nass, ments, comp))
        keep = [(t, lab) for t, lab in zip(toks, p.labels) if t.kind == "word" and lab in S.KEEP]
        # designation: in the block's own gaps, or after the text
        des_text, des_rawi, des_ments = p.designation, None, []
        if designation_gap is not None and des_text is None:
            des_text = designation_gap[0]
        if des_text:
            before = designation_gap[1] if designation_gap is not None and designation_gap[0] == des_text else b
            des_ments = _resolve_designation(des_text, ments, block_ments, before, nass)
            des_ments = [i for i in des_ments if ments[i][0] not in ctx.get("attribution_gaps", ())]
            if des_ments:
                des_rawi = ments[des_ments[0]][0]
        ordered = chain_order(sids)
        if len(sids) == 1:
            basis, owners, meet = "single", list(sids), None
        elif des_ments:
            owners = [s for s in ordered if set(aligned.get(s, [])) & set(des_ments)]
            basis = "designated" if owners else "meeting"
            meet = _meeting([rawis_of[s] for s in owners], attribution_gaps) if len(owners) > 1 else None
            if not owners:
                meet = _meeting([rawis_of[s] for s in sids], attribution_gaps)
        elif sids:
            owners = []
            meet = _meeting([rawis_of[s] for s in sids], attribution_gaps)
            basis = "meeting" if meet is not None else "no_common"
        else:
            basis, owners, meet = "no_chain", [], None
        if basis == "meeting" and len(sids) > 1 and meet is not None:
            owners = []
        segs = []
        for t, lab in zip(toks, p.labels):
            if segs and segs[-1][0] == lab and t.start - segs[-1][2] <= 3:
                segs[-1][2] = t.end
            else:
                segs.append([lab, t.start, t.end])
        comps = sorted({_comp_key(rawis_of[s], s, companion, ctx) for s in sids})
        # a note's narrator: the block's mention his name matches, else a mention inside the note
        for note in p.notes:
            hit = _resolve_designation("ل" + note["who_text"], ments, block_ments, b, nass) if note["who_text"] else []
            if hit:
                note["who"] = ments[hit[0]][0]
            elif note["who"] is not None and not any(note["who"] in rawis_of[s][1:] for s in sids):
                note["who"] = None
            note["chains"] = ([s for s in ordered if note["who"] in rawis_of[s][1:]] if note["who"] is not None
                              else list(ordered))
            if not note["chains"]:
                note["chains"] = list(ordered)
        return {
            "version_id": rec.id * 100 + k, "hadith_id": rec.id, "block": k, "position": position,
            "book_id": rec.book_id, "no_inbook": rec.no_inbook, "group_id": rec.group_id, "type_no": rec.type_no,
            "kind": p.kind, "seg_start": a, "seg_end": b, "raw": nass[a:b],
            "tok_cmp": [t.cmp for t, _ in keep], "tok_seg": [lab for _, lab in keep],
            "tok_start": [t.start for t, _ in keep], "tok_end": [t.end for t, _ in keep],
            "tok_ana": [t.ana for t, _ in keep], "tok_quran": [t.quran for t, _ in keep],
            "segments": json.dumps(segs, ensure_ascii=False),
            "chains": ordered, "chains_aligned": [bool(aligned.get(s)) for s in ordered],
            "attrib_basis": basis, "attrib_chains": owners, "meeting_rawi": meet,
            "alt_chains": ordered[-1:] if len(ordered) > 1 else list(ordered),
            "designation": des_text, "designated_rawi": des_rawi,
            "ref_family": p.ref if p.kind != "no_text" or position == "main" else "implicit",
            "ref_term": p.ref_term, "ref_named": p.ref_named,
            "no_text_reason": (None if p.kind != "no_text" else "remark_only" if "remark" in p.labels
                               else "chain_only" if position == "post" else "empty"),
            "notes": json.dumps(p.notes, ensure_ascii=False) if p.notes else None,
            "cut_end": p.cut_end, "cut_inner": p.cut_inner, "n_doubt": p.n_doubt, "lacuna": p.lacuna,
            "companions": comps,
            "_notes": p.notes,
        }

    # designation inside the main block's chain gaps
    des_gap = None
    for i in pre:
        if gkind.get(i) == "designation":
            m = L.DESIGNATION.search(" " + " ".join(N.cmp_tokens(N.tokens(
                nass[ments[i][2]:ments[pre[pre.index(i) + 1]][1]]))) + " ") if pre.index(i) + 1 < len(pre) else None
            if m:
                des_gap = (S.designation_text(m.group("rest")), ments[i][2])
                break
    # a text before its chain (D148): «… إلا أن يجيء من مغيبه. حدثناه الدورقي، ثنا عثمان بن عمر …» (Ibn Khuzayma),
    # «… أخبرناه أبو عبد الله الحافظ … فذكره» (al-Bayhaqī). The verb's pronoun points back at the text; when the
    # text has no chain of its own and the block after the verb has no words of its own, that block's chains are
    # the text's chains, and the block keeps no chain (it stays a version, «chain_of_text», pointing at the text).
    # «فذكره» closing the block points back at the text as well («… ولا يبعن في دين. أخبرنا أبو بكر الأصبهاني … ثنا
    # سفيان، فذكره»).
    resumed = None
    if blocks and not main_chains and rec.chains:
        tail = [t for t in N.tokens(nass[max(ts, te - 80):te]) if t.kind == "word" and t.cmp]
        verb = bool(L.RESUMPTIVE.search(" " + " ".join(t.cmp for t in tail) + " "))
        b0 = blocks[0]
        probe = make(1, b0["chains"], b0["seg_from"], b0["seg_to"], "post", b0["ments"])
        # no words of its own: nothing but the chain and names («… أن عبد الله بن عمرو قال: فذكره»), never a text
        # of its own however short («… قال: وجدت مائة دينار في عهد رسول الله، فذكر الحديث»: another report)
        own = set(probe["tok_cmp"]) - name_words - S._FORMULAISH - S._NAME_LINKS - _LEAD
        bare = probe["kind"] in ("no_text", "similar_to") or len(own - _RELAY) <= 1    # one: a name part unmarked
        if not probe["notes"] and bare and (verb or probe["cut_end"]):
            resumed = b0
    k = 0
    if resumed is not None:
        main = make(k, resumed["chains"], ts, te, "main", resumed["ments"], des_gap)
    else:
        main = make(k, main_chains, ts, te, "main", mm, des_gap)
    out.append(main)
    k += 1
    for b in blocks:
        if b is resumed:
            v = make(k, [], b["seg_from"], b["seg_to"], "post", b["ments"])
            v.update({"kind": "no_text", "no_text_reason": "chain_of_text", "ref_family": "implicit",
                      "tok_cmp": [], "tok_seg": [], "tok_start": [], "tok_end": [], "tok_ana": [], "tok_quran": []})
            v["_ref_local"] = main["version_id"]
            out.append(v)
            k += 1
            continue
        des = None
        for i in b["ments"][:-1]:
            if gkind.get(i) == "designation":
                j = post[post.index(i) + 1] if post.index(i) + 1 < len(post) else None
                if j is not None:
                    m = L.DESIGNATION.search(" " + " ".join(N.cmp_tokens(N.tokens(nass[ments[i][2]:ments[j][1]])))
                                             + " ")
                    if m:
                        des = (S.designation_text(m.group("rest")), ments[i][2])
        v = make(k, b["chains"], b["seg_from"], b["seg_to"], "post", b["ments"], des)
        v["_ref_local"] = main["version_id"] if main["kind"] in TEXT_KINDS or main.get("tok_cmp") else None
        out.append(v)
        k += 1
    for v in out:
        v.pop("_notes", None)
        v.setdefault("_ref_local", None)
    return out


def _comp_key(rawis: tuple[int, ...], sid: int, companion: dict, ctx) -> str:
    """The report key of a chain's top: the companion's rawi id, 'unnamed' for an unnamed companion (PR 6), or
    'none' for a chain that does not end in a companion."""
    info = companion.get(sid)
    if info is None:
        top = rawis[-1] if rawis else None
        return str(int(top)) if top is not None and ctx["is_comp"](top) else "none"
    ends, unnamed = info
    if unnamed:
        return "unnamed"
    return str(int(rawis[-1])) if ends else "none"


# ---------------------------------------------------------------- the corpus

def _records(con, book_ids=None):
    where = "" if book_ids is None else f"WHERE h.book_id IN ({','.join(map(str, book_ids))})"
    hs = con.sql(f"""SELECT h.id, h.book_id, h.no_inbook, h.group_id, h.type_no, h.nass, h.matn_start, h.matn_end
                     FROM hadiths h {where} ORDER BY h.book_id, h.no_inbook, h.id""").fetchall()
    ids = [h[0] for h in hs]
    con.execute("CREATE OR REPLACE TEMP TABLE _tx_ids AS SELECT unnest(?::BIGINT[]) AS id", [ids])
    ments = defaultdict(list)
    for hid, r, s, e in con.sql("""SELECT hr.hadith_id, hr.rawi_id, hr.start, hr."end" FROM hadith_rawis hr
                                   JOIN _tx_ids t ON t.id = hr.hadith_id WHERE hr.rawi_id IS NOT NULL
                                   ORDER BY hr.hadith_id, hr.start, hr.seq""").fetchall():
        ments[hid].append((int(r), int(s), int(e)))
    chains = defaultdict(list)
    for hid, sid, rawis in con.sql("""SELECT s.hadith_id, s.id, list(sr.rawi_id ORDER BY sr.pos) FROM sanads s
                                      JOIN _tx_ids t ON t.id = s.hadith_id JOIN sanad_rawis sr ON sr.sanad_id = s.id
                                      GROUP BY 1, 2 ORDER BY 1, 2""").fetchall():
        chains[hid].append((int(sid), tuple(int(x) for x in rawis)))
    ayas = defaultdict(list)
    try:
        for hid, s, e in con.sql("""SELECT a.hadith_id, a.start, a."end" FROM hadith_ayas a
                                    JOIN _tx_ids t ON t.id = a.hadith_id""").fetchall():
            ayas[hid].append((int(s), int(e)))
    except Exception:  # the fixture has no hadith_ayas table
        pass
    for h in hs:
        yield Rec(int(h[0]), int(h[1]), int(h[2]) if h[2] is not None else 0, None if h[3] is None else int(h[3]),
                  int(h[4]) if h[4] is not None else -1, h[5] or "", h[6], h[7], ments.get(h[0], []),
                  chains.get(h[0], []), ayas.get(h[0], []))


def _context(con) -> dict:
    scale = grades.load()
    gaps = {k for k, v in scale.placeholders.items() if v["role"] == "gap"}
    comp = {}
    cp = paths.chains_path()
    if cp.exists():
        t = pq.read_table(cp, columns=["sanad_id", "ends_companion", "unnamed_companion"]).to_pydict()
        comp = {int(s): (bool(e), bool(u)) for s, e, u in zip(t["sanad_id"], t["ends_companion"],
                                                               t["unnamed_companion"])}
    rk = dict(con.sql("SELECT id, rank_no FROM rawis").fetchall())
    lab = dict(con.sql("SELECT id, coalesce(rank, '') FROM rawis").fetchall())

    def is_comp(r):
        return r not in scale.placeholders and scale.is_companion(rk.get(r), lab.get(r))
    return {"gaps": gaps, "companion": comp, "is_comp_ids": {r for r in rk if is_comp(r)}}


def _work(args):
    book_ids, ctx_light = args
    con = data.views()
    ctx = dict(ctx_light)
    comp_ids = ctx["is_comp_ids"]
    ctx["is_comp"] = lambda r: r in comp_ids
    out = []
    for rec in _records(con, book_ids):
        out.extend(split(rec, ctx))
    return out


# ---------------------------------------------------------------- references (step 5)

WINDOW = 25   # records back in the same book a reference may point to (D127)


def resolve(vs: list[dict], ctx_names=None) -> dict:
    """Fill ref_target / ref_resolved / ref_how for every version with a reference, in place."""
    by_id = {v["version_id"]: v for v in vs}
    by_book = defaultdict(list)
    for v in vs:
        by_book[v["book_id"]].append(v)
    stats = defaultdict(int)
    for bid, lst in by_book.items():
        lst.sort(key=lambda v: (v["no_inbook"], v["hadith_id"], v["block"]))
        # recent records with text, newest first: (hadith_id, version)
        recent: list[dict] = []
        for v in lst:
            needs = v["kind"] in ("same_as", "similar_to", "same_except", "similar_except") or (
                v["kind"] in ("partial", "no_text") and v["ref_family"] is not None)
            v["ref_target"], v["ref_resolved"], v["ref_how"] = None, False, None
            if needs:
                tgt, how = None, None
                named = v.get("ref_named")
                if v.get("_ref_local") is not None and by_id.get(v["_ref_local"], {}).get("tok_cmp"):
                    tgt, how = v["_ref_local"], "in_record"
                if tgt is None and named and ctx_names is not None:
                    for c in recent[:WINDOW]:
                        if any(_names_match(named, ctx_names.get(s, frozenset())) for s in c["chains"]):
                            tgt, how = c["version_id"], "named"
                            break
                if tgt is None:
                    for c in recent[:WINDOW]:
                        if c["hadith_id"] != v["hadith_id"] or c["block"] < v["block"]:
                            tgt, how = c["version_id"], "previous"
                            break
                if tgt is not None:
                    v["ref_target"], v["ref_resolved"], v["ref_how"] = int(tgt), True, how
                    t = by_id[tgt]
                    v["ref_same_group"] = (t["group_id"] == v["group_id"]) if v["group_id"] is not None else None
                stats[how or "unresolved"] += 1
            if v["kind"] in TEXT_KINDS and v["tok_cmp"]:
                recent.insert(0, v)
                if len(recent) > WINDOW:
                    recent.pop()
    return dict(stats)


_NAME_CANON = {"ابي": "ابو", "ابا": "ابو", "ابن": "بن"}


def _names_match(named: str, chain_words: frozenset) -> bool:
    """«بمثل حديث مالك»: the named words (the first two of three letters or more) are words of the head of a
    narrator's name in the chain, not letters somewhere in a long lineage (D127)."""
    w = [_NAME_CANON.get(x, x) for x in named.split() if len(x) > 2][:2]
    return bool(w) and all(x in chain_words for x in w)


# ---------------------------------------------------------------- book copies (step 6)

COPY_MIN_OVERLAP = 0.3   # share of the shorter text's words a copy must hold, unless its chain matches in full
COPY_MIN_ROUTE = 0.5     # share of the route after the earlier compiler a copy's chain must share
COPY_JOINT = 1.2         # route share + word share a copy with a partial chain must reach
COPY_SAME_TEXT = 0.9     # Dice at which a text of 10 words or more is the same text, whatever the chain's parse


def _overlap(a: list[str], b: list[str]) -> float:
    from collections import Counter
    m = min(len(a), len(b))
    return sum((Counter(a) & Counter(b)).values()) / m if m else 0.0


def book_copies(vs: list[dict], chain_rawis: dict[int, tuple[int, ...]]) -> dict:
    """Link a version to the instance of an earlier book its chain runs through (D133).

    The candidates are the earlier book's versions in the same meaning group whose chain starts with the earlier
    compiler's teacher in this chain. The route after the earlier compiler is compared with each candidate's chain
    after its compiler: the share of narrators they have in common, out of the longer of the two, a break or unnamed
    placeholder in one matching any narrator of the other (a mursal instance of a connected route). A candidate is linked when its chain is the same, or when
    it shares at least half the route and route share plus the share of the shorter text's words it holds reaches
    1.2 (a strong route needs fewer words; all the words, for a text of one or two words, with four fifths of the
    route), or when the two texts are the same text (Dice 0.9 or more over
    10 words or more: a chain misparsed in one book does not hide its copy); the best is the one with the highest
    route share plus Dice. A shared teacher alone never makes a copy: a prolific teacher passes on many
    reports, and short formulas («المرء مع من احب») recur across them. Hand checks are in DECISIONS (D133).
    """
    p = paths.OUT_DIR / "network" / "chains.parquet"
    for v in vs:
        v.update({"copy_of": None, "copy_book": None, "copy_identical": None, "copy_sim": None, "copy_chain": None})
    if not p.exists():
        return {"available": False}
    placeholders = set(grades.load().placeholders)
    t = pq.read_table(p, columns=["sanad_id", "passage_pos", "passage_rawi", "passage_book"]).to_pydict()
    passage = {int(s): (int(pp), int(pr), int(pb)) for s, pp, pr, pb in
               zip(t["sanad_id"], t["passage_pos"], t["passage_rawi"], t["passage_book"]) if pb is not None}
    by_gb = defaultdict(list)
    for v in vs:
        if v["group_id"] is not None and v["tok_cmp"]:
            by_gb[(v["group_id"], v["book_id"])].append(v)

    def route(r) -> tuple[tuple[int, ...], frozenset, int]:
        r = tuple(r)
        return r, frozenset(x for x in r if x not in placeholders), sum(x in placeholders for x in r)

    def route_share(a: frozenset, pa: int, b: frozenset, pb: int) -> float:
        """Narrators in common out of the longer route; a break or unnamed placeholder matches any one narrator, but
        a partial match needs two named narrators in common (one, for a route of one) beside it."""
        if len(a & b) < min(2, len(a), len(b)):
            return 0.0
        hit = len(a & b) + min(pb, len(a - b)) + min(pa, len(b - a))
        return hit / max(len(a) + pa, len(b) + pb, 1)

    n = same = full_n = 0
    for v in vs:
        if not v["tok_cmp"] or v["group_id"] is None:
            continue
        own = v["attrib_chains"] or v["chains"]
        best = None
        for s in own:
            if s not in passage:
                continue
            pos, _rid, pbook = passage[s]
            rest, rest_set, rest_ph = route(chain_rawis.get(s, ())[pos + 1:])
            if not rest:
                continue
            for c in by_gb.get((v["group_id"], pbook), []):
                if c is v:
                    continue
                share, full = 0.0, False   # share 0: no chain of the candidate shares the route
                for x in (c["attrib_chains"] or c["chains"]):
                    r, r_set, r_ph = route(chain_rawis.get(x, ())[1:])
                    if not r or r[0] != rest[0]:
                        continue
                    full = full or r == rest
                    share = max(share, 1.0 if r == rest else route_share(rest_set, rest_ph, r_set, r_ph))
                if share == 0.0:
                    continue
                m = min(len(v["tok_cmp"]), len(c["tok_cmp"]))
                ov = _overlap(v["tok_cmp"], c["tok_cmp"])
                sim = _dice(v["tok_cmp"], c["tok_cmp"])
                text_ok = v["tok_cmp"] == c["tok_cmp"] or (ov == 1.0 and share >= 0.8) or \
                    (m >= 3 and ov >= COPY_MIN_OVERLAP and share + ov >= COPY_JOINT)
                same_text = m >= 10 and sim >= COPY_SAME_TEXT
                if not (full or same_text or (text_ok and share >= COPY_MIN_ROUTE)):
                    continue
                key = (share + sim, full, sim)
                if best is None or key > best[0]:
                    best = (key, c, pbook)
        if best is not None:
            (_score, full, sim), c, pbook = best
            v.update({"copy_of": int(c["version_id"]), "copy_book": int(pbook),
                      "copy_identical": v["tok_cmp"] == c["tok_cmp"], "copy_sim": round(float(sim), 4),
                      "copy_chain": "full" if full else "partial"})
            n += 1
            same += int(v["tok_cmp"] == c["tok_cmp"])
            full_n += int(full)
    return {"available": True, "linked": n, "identical": same, "full_chain": full_n}


def _dice(a: list[str], b: list[str]) -> float:
    from collections import Counter
    ca, cb = Counter(a), Counter(b)
    inter = sum((ca & cb).values())
    return 2 * inter / (len(a) + len(b)) if (a or b) else 1.0


# ---------------------------------------------------------------- build

SCHEMA = [
    ("version_id", pa.int64()), ("hadith_id", pa.int64()), ("block", pa.int16()), ("position", pa.string()),
    ("book_id", pa.int32()), ("no_inbook", pa.int32()), ("group_id", pa.int64()), ("type_no", pa.int8()),
    ("kind", pa.string()), ("seg_start", pa.int32()), ("seg_end", pa.int32()), ("raw", pa.string()),
    ("cmp_text", pa.string()),
    ("tok_cmp", pa.list_(pa.string())), ("tok_seg", pa.list_(pa.string())), ("tok_start", pa.list_(pa.int32())),
    ("tok_end", pa.list_(pa.int32())), ("tok_ana", pa.list_(pa.string())), ("tok_quran", pa.list_(pa.bool_())),
    ("segments", pa.string()),
    ("chains", pa.list_(pa.int64())), ("chains_aligned", pa.list_(pa.bool_())), ("attrib_basis", pa.string()),
    ("attrib_chains", pa.list_(pa.int64())), ("meeting_rawi", pa.int64()), ("alt_chains", pa.list_(pa.int64())),
    ("designation", pa.string()), ("designated_rawi", pa.int64()),
    ("ref_family", pa.string()), ("ref_term", pa.string()), ("ref_named", pa.string()), ("ref_target", pa.int64()),
    ("ref_resolved", pa.bool_()), ("ref_how", pa.string()), ("ref_same_group", pa.bool_()),
    ("notes", pa.string()), ("cut_end", pa.bool_()), ("cut_inner", pa.int16()), ("n_doubt", pa.int16()),
    ("lacuna", pa.int16()), ("no_text_reason", pa.string()), ("companions", pa.list_(pa.string())),
    ("copy_of", pa.int64()), ("copy_book", pa.int32()), ("copy_identical", pa.bool_()), ("copy_sim", pa.float32()),
    ("copy_chain", pa.string()),
    ("compiler", pa.string()),
]


def build(workers: int | None = None, book_ids=None) -> dict:
    t0 = time.time()
    con = data.views()
    ctx = _context(con)
    books = [r[0] for r in con.sql("SELECT book_id, count(*) n FROM hadiths GROUP BY 1 ORDER BY n DESC").fetchall()]
    if book_ids is not None:
        books = [b for b in books if b in set(book_ids)]
    # balance: big books alone, small ones in batches
    sizes = dict(con.sql("SELECT book_id, count(*) FROM hadiths GROUP BY 1").fetchall())
    batches, cur, acc = [], [], 0
    for b in books:
        cur.append(b)
        acc += sizes.get(b, 0)
        if acc >= 20000:
            batches.append(cur)
            cur, acc = [], 0
    if cur:
        batches.append(cur)
    light = {"gaps": ctx["gaps"], "companion": ctx["companion"], "is_comp_ids": ctx["is_comp_ids"]}
    vs: list[dict] = []
    if workers == 1 or len(batches) == 1:
        for bt in batches:
            vs.extend(_work((bt, light)))
    else:
        import os
        with ProcessPoolExecutor(max_workers=workers or min(8, os.cpu_count() or 2)) as ex:
            for part in ex.map(_work, [(bt, light) for bt in batches]):
                vs.extend(part)
    vs.sort(key=lambda v: v["version_id"])
    chain_rawis = {}
    for sid, rawis in con.sql("""SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis GROUP BY 1""").fetchall():
        chain_rawis[int(sid)] = tuple(int(x) for x in rawis)
    names = _chain_names(con)
    ref_stats = resolve(vs, names)
    copy_stats = book_copies(vs, chain_rawis)
    comp = dict(con.sql("SELECT book_id, coalesce(author_name, '') FROM book_compilers").fetchall())
    for v in vs:
        v["cmp_text"] = " ".join(v["tok_cmp"])
        v["compiler"] = comp.get(v["book_id"])
        v.setdefault("ref_same_group", None)
    write(vs)
    kinds = defaultdict(int)
    for v in vs:
        kinds[v["kind"]] += 1
    return {"versions": len(vs), "kinds": dict(kinds), "references": ref_stats, "copies": copy_stats,
            "seconds": round(time.time() - t0, 1), "version": VERSION}


def _chain_names(con) -> dict[int, frozenset]:
    """sanad id -> the words its narrators go by (for «بمثل حديث فلان»): the head of each name (its first four
    words: «عبد الله بن نمير», «مالك بن أنس», never a distant ancestor in the lineage) and the nickname."""
    names = {r: (n, k) for r, n, k in con.sql(
        "SELECT id, coalesce(name, ''), coalesce(nickname, '') FROM rawis").fetchall()}
    norm: dict[int, set] = {}
    out = {}
    for sid, rawis in con.sql("SELECT sanad_id, list(rawi_id ORDER BY pos) FROM sanad_rawis GROUP BY 1").fetchall():
        words: set = set()
        for r in rawis:
            if r not in norm:
                nm, nick = names.get(r, ("", ""))
                ws = N.normalize_text(nm).split()[:4] + N.normalize_text(nick).split()
                norm[r] = {_NAME_CANON.get(x, x) for x in ws}
            words |= norm[r]
        out[int(sid)] = frozenset(words)
    return out


def write(vs: list[dict], path=None) -> None:
    path = path or out_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = {}
    for name, typ in SCHEMA:
        cols[name] = pa.array([v.get(name) for v in vs], typ)
    pq.write_table(pa.table(cols), path, compression="zstd")


def read(columns=None):
    import pandas as pd
    return pd.read_parquet(out_path(), columns=columns)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--books":
        print(build(book_ids=[int(x) for x in sys.argv[2:]]))
    else:
        print(build())
