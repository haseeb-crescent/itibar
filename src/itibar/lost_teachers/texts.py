"""The rebuilt text of one saying as one man taught it: the words, who carries each, what every student agrees on, and
what lost the vote."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache

from itibar.answer_key.words import Version, likeness
from itibar.lost_teachers import vote
from itibar.lost_teachers.base import Lines, cfg


@lru_cache(maxsize=None)
def settings() -> tuple[tuple[float, ...], float]:
    s = cfg()["rebuild"]
    return tuple(float(x) for x in s["keep"]), float(s["backed"])


@dataclass
class Rebuilt:
    words: tuple[str, ...]
    keep: float
    versions: list[int]
    student_of: list[int]
    weight: list[float]
    columns: list[vote.Column]
    fit: float                          # mean likeness of the versions in hand to the text, by their say

    @property
    def students(self) -> list[int]:
        return sorted(set(self.student_of))


def says(lines: Lines, man: int, by: dict[int, list[int]]) -> tuple[list[int], list[int], list[float]]:
    """The versions, the student of each, and its say. A student's say is shared among his versions, and grows with the
    number of men he told the saying to in his turn."""
    power, vids, who, weight = settings()[1], [], [], []
    for p, vs in sorted(by.items()):
        own = {b[1] if len(b) > 1 else 0 for b in (lines.below(man, v) for v in vs)}
        for v in vs:
            vids.append(v)
            who.append(p)
            weight.append(len(own) ** power / len(vs))
    return vids, who, weight


def rebuild(lines: Lines, man: int, by: dict[int, list[int]]) -> Rebuilt:
    V = lines.V
    vids, who, weight = says(lines, man, by)
    texts = [V[v].words for v in vids]
    cols = vote.lay_out(texts, weight)
    keep, words = vote.best(cols, weight, texts, settings()[0])
    fit = sum(z * likeness(words, t) for z, t in zip(weight, texts)) / sum(weight)
    return Rebuilt(words, keep, vids, who, weight, cols, fit)


def one_text(V: dict[int, Version], vids: list[int]) -> tuple[str, ...]:
    """What stands for a student who has several versions: the one most like his others."""
    ts = [V[v].words for v in vids]
    return ts[vote.middle(ts, [1.0] * len(ts))]


def detail(r: Rebuilt, shown: dict[int, tuple[str, ...]], V: dict[int, Version], swaps) -> dict:
    """For the page and the data: each word as it is usually spelled, its carriers, what lost beside it, and the passages
    that only some students have. `agreed`: every student has the word, or a stock swap of it."""
    s = cfg()["rebuild"]["passage"]
    men = r.students
    spelled = {k: _spelling(V[v].words, shown[v]) for k, v in enumerate(r.versions)}
    words, carriers, agreed, lost, passages = [], [], [], [], []
    run: list[str] = []
    have: set[int] = set()

    def who(ks):
        return sorted({men.index(r.student_of[k]) for k in ks})

    def close():
        if len(run) >= int(s["words"]) and len(have) >= int(s["students"]):
            passages.append({"after": len(words), "text": " ".join(run), "students": sorted(have)})
        run.clear()
        have.clear()
    for c, x, _ in vote.decide(r.columns, r.weight, r.keep):
        if x is None:
            y, ks = max(c.words.items(), key=lambda z: (sum(r.weight[k] for k in z[1]), z[0]))
            now = set(who(ks))
            if run and len(have & now) < int(s["students"]):
                close()
            have_next = have & now if run else now
            run.append(_shown(spelled, ks, y))
            have.clear()
            have.update(have_next)
            continue
        close()
        ks = c.words[x]
        near = [k for y in swaps.get(x, ()) for k in c.words.get(y, ())]
        words.append(_shown(spelled, ks, x))
        carriers.append(who(ks))
        agreed.append(len(who(ks + near)) == len(men))
        lost.append([{"text": _shown(spelled, zs, y), "students": who(zs)} for y, zs in sorted(c.words.items()) if y != x])
    close()
    return {"students": men, "words": words, "carriers": carriers, "agreed": agreed, "lost": lost, "passages": passages}


def _spelling(words, shown) -> dict[str, str]:
    return dict(zip(words, shown))


def _shown(spelled, ks, x) -> str:
    n = Counter(spelled[k].get(x, x) for k in ks)
    return max(n.items(), key=lambda z: (z[1], z[0]))[0]


def spellings(w, vids) -> dict[int, tuple[str, ...]]:
    """The words of these versions in ordinary spelling, in step with `answer_key.words.versions`."""
    from itibar import paths
    from itibar.answer_key.words import BODY
    out, vids = {}, sorted(set(vids))
    for i in range(0, len(vids), 20000):
        ids = ",".join(map(str, vids[i:i + 20000]))
        for v, tok, ana, seg in w.con.execute(f"SELECT version_id, tok_cmp, tok_ana, tok_seg FROM read_parquet(?) "
                                              f"WHERE version_id IN ({ids})", [str(paths.OUT_DIR / "texts.parquet")]).fetchall():
            out[int(v)] = tuple(a or t for t, a, s in zip(tok, ana, seg) if s in BODY and t)
    return out


def sources(told, q: str, by: dict[int, list[int]]) -> dict[int, frozenset[int]]:
    """Student -> the men he says the teacher had it from."""
    out = defaultdict(set)
    for p, vs in by.items():
        for v in vs:
            out[p] |= told.names[v]
    return {p: frozenset(x) for p, x in out.items()}
