"""Compiler-to-speaker isnād extraction and whole-route candidate decoding."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, replace
from functools import lru_cache
import math
import re

import numpy as np

from itibar import grades, words
from itibar.text import normalize as N

MAX_NAME_WORDS = 18
# «نا» and «أنا» are editorial transmission abbreviations only before a name.
FORMULAS = {N.cmp_form(word): cls for word, cls in words.WORD_CLASSES.items()
            if cls not in {"kitaba", "qiraa"}}
FORMULAS.update({"فحدثني": "haddathana", "انه": "anna", "انها": "anna",
                 "فاخبرني": "akhbarana", "يحدث": "qala", "قالتا": "qala"})
STRONG = frozenset(word for word, cls in FORMULAS.items()
                   if cls in {"haddathana", "akhbarana", "anbaana", "samitu"})
PLURAL = {"قالا", "قالوا", "قالتا", "كلاهما", "كلاهم", "ثلاثتهم", "جميعهم", "جميعا"}
UNNAMED = {"رجل", "رجلا", "امراه", "شيخ", "بعض", "من", "احد", "مبهم", "رجلان"}
PRONOUNS = {"ابي", "ابيه", "ابوهم", "امه", "اخيه", "ابنه", "عمه", "جده"}
PROPHET = (("رسول", "الله"), ("النبي",), ("نبي", "الله"))
COORD = re.compile(r"[,،]")

def name_key(text: str) -> tuple[str, ...]:
    value = N.normalize_text(text)
    value = re.sub(r"\b(عبد(?=\S)|(?:ابو|ابي|ابا)(?=ال\S))", r"\1 ", value)
    value = re.sub(r"(?<=[ء-ي]{2})(بنت?)(?=\s)", r" \1", value)
    canon = {"ابا": "ابو", "ابي": "ابو", "ابن": "بن"}
    return tuple(canon.get(word, word) for word in value.split())


def name_tokens(tokens: list[N.Tok]) -> tuple[str, ...]:
    return name_key(" ".join(token.cmp for token in tokens))


def region_tokens(value: str | None) -> frozenset[str]:
    return frozenset(N.normalize_text(part) for part in re.split("[،,;/]", value or "") if part.strip())


@dataclass(frozen=True, slots=True)
class Person:
    birth: int
    death: int
    tabaka: int
    places: frozenset[str]
    father: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Mention:
    text: str
    start: int
    end: int
    key: tuple[str, ...]
    formula: str
    kind: str = "name"


@dataclass(frozen=True, slots=True)
class Route:
    mentions: tuple[Mention, ...]
    terminal: str | None
    branch_evidence: str | None = None


class NarratorIndex:
    def __init__(self, con, classical=None):
        self.classical = classical
        self.person: dict[int, Person] = {0: Person(-1, -1, 0, frozenset(), ())}
        self.companions: set[int] = set()
        self.project_names: dict[int, tuple[str, str]] = {}
        self.names: dict[tuple[str, ...], dict[int, float]] = defaultdict(dict)
        scale = grades.load()
        for rid, name, nickname, nasab, iqama, death_place, birth, death, tabaka, rank_no, rank in con.sql(
            """SELECT id, name, nickname, nasab, iqama, death_place, birth_year, death_year,
                      tabaka, rank_no, rank FROM rawis ORDER BY id"""
        ).fetchall():
            if rid in scale.placeholders:
                continue
            full = name_key(name)
            alias = name_key(nickname)
            father = self._father(full)
            self.person[rid] = Person(birth or -1, death or -1, tabaka or 0,
                                      region_tokens(iqama) | region_tokens(death_place), father)
            self.project_names[rid] = (name or "", nickname or "")
            if scale.is_companion(rank_no, rank or ""):
                self.companions.add(rid)
            for key in {full, alias} - {()}:
                self._add(key, rid, 6.0 if len(key) >= 2 else 3.0)
                name_head = 2 if key[0] in {"عبد", "ابو", "ام", "بن", "بنت"} and len(key) >= 2 else 1
                for end in range(name_head, len(key)):
                    prefix = key[:end]
                    if prefix[-1] not in {"بن", "بنت", "ابو", "ام", "عبد"}:
                        self._add(prefix, rid, 3.0 if end <= name_head else 5.0)
                for start, token in enumerate(key[:-1]):
                    if token in {"ابو", "ام"}:
                        self._add(key[start:start + 2], rid, 4.0)
            if father:
                self._add(("بن", *father), rid, 3.5)
            for nisba in sorted(region_tokens(nasab)):
                key = name_key(nisba)
                self._add(key, rid, 3.0)
                for root in (full, alias):
                    if root and key:
                        n = 2 if root[0] in {"عبد", "ابو", "ام", "بن", "بنت"} else 1
                        self._add((*root[:n], *key), rid, 5.0)
        if classical:
            for key, rid in classical.names:
                if rid in self.person:
                    self._add(key, rid, 5.0 if len(key) >= 3 else 3.0)
            for rid, cards in classical.cards.items():
                if rid not in self.person:
                    continue
                high = [card for card in cards if card["confidence"] == "high"]
                places = frozenset(p for card in high for p in card["locations"])
                deaths = {year for card in high for year in card["death_years"]}
                person = self.person[rid]
                death = next(iter(deaths)) if len(deaths) == 1 and person.death < 0 else person.death
                self.person[rid] = replace(person, death=death, places=person.places | places)
                if any(card["classical_generation"] == "companion" for card in high):
                    self.companions.add(rid)
        self.candidates = lru_cache(40_000)(self._candidates)

    @staticmethod
    def _father(key: tuple[str, ...]) -> tuple[str, ...]:
        if "بن" not in key[1:]:
            return ()
        start = key.index("بن", 1) + 1
        if start >= len(key):
            return ()
        end = start + (2 if key[start] in {"عبد", "ابو", "ام"} else 1)
        return key[start:end]

    def _add(self, key: tuple[str, ...], rid: int, score: float) -> None:
        if key and len(key) <= MAX_NAME_WORDS:
            scores = self.names[key]
            scores[rid] = max(scores.get(rid, 0.0), score)

    def _candidates(self, key: tuple[str, ...]) -> tuple[tuple[int, float], ...]:
        scores = self.names.get(key)
        return tuple(sorted(scores.items())) if scores else ()


def _names_at(tokens: list[N.Tok], text: str, formula: str,
              index: NarratorIndex, strong: bool) -> tuple[Mention, ...]:
    """Read one name or a delimited conjunction of parallel names."""
    if not tokens:
        return ()
    whole = name_tokens(tokens[:MAX_NAME_WORDS])
    if not whole or any(whole[:len(title)] == title for title in PROPHET):
        return ()
    given_kunya = (tokens[0].cmp in {"ابي", "ابو", "ابا"} and len(tokens) > 1
                   and whole[:2] in index.names
                   and not re.search(r"[،,:;.!؟]", text[tokens[0].end:tokens[1].start]))
    if ((tokens[0].cmp in UNNAMED | PRONOUNS and not given_kunya) or
            whole[:2] in {("عمن", "حدثه"), ("عمن", "اخبره")}):
        end = 1
        for length in range(2, min(10, len(tokens)) + 1):
            gap = text[tokens[length - 2].end:tokens[length - 1].start]
            person = tokens[length - 1].cmp
            if re.search(r"[،,:;.!؟]", gap) or person in FORMULAS:
                break
            end = length
        a, b = tokens[0].start, tokens[end - 1].end
        kind = "relative" if tokens[0].cmp in PRONOUNS else "unnamed"
        return (Mention(text[a:b], a, b, name_tokens(tokens[:end]), formula, kind),)

    result: list[Mention] = []
    offset = 0
    while offset < len(tokens):
        stop = min(offset + MAX_NAME_WORDS, len(tokens))
        for i in range(offset + 1, stop):
            previous = tokens[i - 1]
            current = tokens[i]
            gap = text[previous.end:current.start]
            if COORD.search(gap) or re.search(r"[:;.!؟]", gap) or current.cmp in {
                "يعني", "يعنى", "هو", "وهو", "واللفظ", "بلفظه", "جميعا", "نحوه", "مثله",
                "يكني", "يكنى", "بهذا", "يكن", "قراءه", "رضي", "زعم", "يحكي",
            }:
                stop = i
                break
        token = tokens[offset]
        drop_waw = offset > 0 and token.cmp.startswith("و")
        start = token.start + (1 if drop_waw else 0)
        key: tuple[str, ...] = ()
        end = stop
        for i in range(stop, offset, -1):
            probe = name_tokens(tokens[offset:i])
            if drop_waw and probe and probe[0].startswith("و"):
                probe = (probe[0][1:], *probe[1:])
            if probe in index.names:
                key, end = probe, i
                break
        if not key:
            if not strong or offset > 0:
                break
            key = name_tokens(tokens[offset:stop])
        if not key:
            break
        # Glosses expand a name; preserve the original mention's complete span.
        if end < len(tokens) and tokens[end].cmp in {"يعني", "هو", "وهو"}:
            for i in range(min(len(tokens), end + MAX_NAME_WORDS), end + 1, -1):
                gloss = name_tokens(tokens[end + 1:i])
                glued = (*key, *gloss) if gloss[:1] in {("بن",), ("بنت",)} else gloss
                if glued in index.names:
                    key, end = glued, i
                    break
        finish = tokens[end - 1].end
        result.append(Mention(text[start:finish], start, finish, key, formula))
        if (end >= len(tokens) or not tokens[end].cmp.startswith("و") or
                not COORD.search(text[finish:tokens[end].start])):
            break
        offset = end
    return tuple(result)


def extract(text: str, start: int, end: int, index: NarratorIndex) -> list[Route]:
    tokens = [t for t in N.tokens(text[start:end], base=start) if t.kind == "word" and t.cmp]
    markers = [i for i, token in enumerate(tokens)
               if token.cmp in FORMULAS or token.cmp in PLURAL or token.cmp == "عمن"]
    if not markers or markers[0] > 6:
        return []
    pending: list[tuple[Mention, ...]] = []
    paths: list[tuple[Mention, ...]] = [()]
    terminal = None
    shared = False
    branch_evidence = None
    for ix, i in enumerate(markers):
        word = tokens[i].cmp
        j = markers[ix + 1] if ix + 1 < len(markers) else len(tokens)
        chunk = tokens[i + 1:j]
        if word in PLURAL:
            shared = bool(pending)
            continue
        if word == "ح" or word == "حوحدثنا":
            pending.extend(p for p in paths if p)
            paths = [()]
            branch_evidence = "tahwil"
            if word == "ح":
                continue
        cls = FORMULAS.get(word, "an")
        key = name_tokens(chunk[:3])
        if any(key[:len(title)] == title for title in PROPHET):
            terminal = "prophet"
            break
        if word == "عمن":
            token = tokens[i]
            end = chunk[-1].end if chunk else token.end
            found = (Mention(text[token.start:end], token.start, end, (), word, "unnamed"),)
        else:
            if not chunk:
                continue
            if cls == "qala" and re.search(r":", text[tokens[i].end:chunk[0].start]):
                if ix + 1 < len(markers) and markers[ix + 1] == i + 1:
                    continue
                if any(paths):
                    break
            found = _names_at(chunk, text, word, index, cls in {
                "haddathana", "akhbarana", "anbaana", "samitu", "an",
            })
        if not found:
            if any(paths) and cls in {"qala", "anna", "an"}:
                break
            continue
        if any(paths) and cls in {"haddathana", "akhbarana", "anbaana", "samitu"}:
            gap = text[paths[0][-1].end:tokens[i].start]
            if word.startswith("و") and re.search(r"[.؛;]", gap) and not shared:
                pending.extend(paths)
                paths = [()]
                branch_evidence = "restart"
        if shared:
            paths = pending + paths
            pending = []
            shared = False
        if len(paths) * len(found) + len(pending) > 512:
            # Preserve what was read so far and expose the unsupported branching.
            return [Route(p, None, "branch_limit") for p in dict.fromkeys(pending + paths) if p]
        paths = [(*route, mention) for route in paths for mention in found]
    return [Route(p, terminal if p in paths else None, branch_evidence)
            for p in dict.fromkeys(pending + paths) if p]


@dataclass(frozen=True, slots=True)
class Decoded:
    mention: Mention
    narrator: int | None
    margin: float | None
    confidence: str
    candidates: int


class Decoder:
    def __init__(self, index: NarratorIndex, con, excluded: set[int], confidence: dict):
        self.index = index
        self.confidence = confidence
        con.execute("CREATE OR REPLACE TEMP TABLE extra_excluded AS SELECT unnest(?::BIGINT[]) id",
                    [sorted(excluded)])
        # Compiler teachers and adjacent pairs come from exactly the same training rows.
        con.execute("""CREATE OR REPLACE TEMP VIEW extra_training AS
            SELECT s.id, h.book_id, list(sr.rawi_id ORDER BY sr.pos) rawis
            FROM sanads s JOIN hadiths h ON h.id = s.hadith_id
            JOIN sanad_rawis sr ON sr.sanad_id = s.id
            WHERE NOT EXISTS (SELECT 1 FROM extra_excluded x WHERE x.id = h.id)
            GROUP BY s.id, h.book_id""")
        self.corpus_links = {(s, t): min(6.0, 2.3 + math.log1p(n)) for s, t, n in con.sql("""
            SELECT rawis[i] student, rawis[i+1] teacher, count(*) n
            FROM extra_training, UNNEST(range(1, len(rawis))) p(i) GROUP BY 1, 2
        """).fetchall() if s in index.person and t in index.person}
        self.links = self.corpus_links.copy()
        if index.classical:
            for pair in index.classical.edges:
                if all(rid in index.person for rid in pair):
                    self.links[pair] = self.links.get(pair, 0.0) + 2.0
        compilers = dict(con.sql("SELECT book_id, compiler_rawi_id FROM book_compilers").fetchall())
        transmitters = dict(con.sql("SELECT book_id, transmitter_rawi_id FROM book_compilers").fetchall())
        self.teachers = {(b, rid): min(5.5, 2.0 + math.log1p(n)) for b, rid, n in con.sql("""
            SELECT t.book_id, CASE WHEN rawis[1] = b.transmitter_rawi_id
                                      AND rawis[2] = b.compiler_rawi_id THEN rawis[3]
                                   WHEN rawis[1] = b.compiler_rawi_id THEN rawis[2] ELSE rawis[1] END rid,
                   count(*) n
            FROM extra_training t JOIN book_compilers b USING (book_id) GROUP BY 1, 2
        """).fetchall() if rid in index.person}
        self.compilers = compilers
        self.transmitters = transmitters
        self.compiler_deaths = dict(con.sql("SELECT id, author_death_year FROM books").fetchall())
        self.transition = lru_cache(90_000)(self._transition)
        self.given_key = {rid: name_key(value[0]) for rid, value in index.project_names.items()}
        self.teachers_of = defaultdict(dict)
        self.students_of = defaultdict(dict)
        for (student, teacher), score in self.links.items():
            self.teachers_of[student][teacher] = score
            self.students_of[teacher][student] = score
        max_id = max(index.person) + 1
        self.birth = np.full(max_id, -1, dtype=np.int32)
        self.death = np.full(max_id, -1, dtype=np.int32)
        self.tabaka = np.zeros(max_id, dtype=np.int32)
        self.places = np.zeros(max_id, dtype=np.uint64)
        frequency = defaultdict(int)
        for person in index.person.values():
            for place in person.places:
                frequency[place] += 1
        place_bits = {place: np.uint64(1 << i) for i, place in
                      enumerate(sorted(frequency, key=lambda p: (-frequency[p], p))[:64])}
        for rid, person in index.person.items():
            self.birth[rid], self.death[rid], self.tabaka[rid] = person.birth, person.death, person.tabaka
            self.places[rid] = sum(int(place_bits.get(place, 0)) for place in person.places)

    def _transition(self, student: int, teacher: int) -> float:
        if not student or not teacher:
            return 0.0
        if student == teacher:
            return -8.0
        s, t = self.index.person[student], self.index.person[teacher]
        score = self.links.get((student, teacher), 0.0)
        if s.birth > 0 and t.death > 0 and s.birth + 4 > t.death:
            score -= 7.0
        if s.death > 0 and t.birth > 0 and t.birth >= s.death:
            score -= 7.0
        if s.tabaka > 0 and t.tabaka > 0:
            if t.tabaka - s.tabaka > 1:
                score -= min(5.0, 1.4 * (t.tabaka - s.tabaka))
            if s.tabaka - t.tabaka >= 5:
                score -= 1.5
        if self.places[student] & self.places[teacher]:
            score += 0.65
        return score

    def _entry(self, book: int, narrator: int) -> float:
        if not narrator:
            return 0.0
        person = self.index.person[narrator]
        compiler = self.compilers.get(book)
        if narrator in {compiler, self.transmitters.get(book)}:
            return 3.0
        score = self.teachers.get((book, narrator), 0.0)
        if compiler is not None and compiler in self.index.person:
            return max(score, self._transition(compiler, narrator))
        death = self.compiler_deaths.get(book)
        return score - (6.0 if death and person.birth >= death else 0.0)

    def _options(self, mention: Mention, previous: list[tuple[int, float]]) -> list[tuple[int, float]]:
        if mention.kind == "relative" and mention.key[0] in {"ابو", "ابيه"}:
            named = {}
            for student, _ in previous:
                father = self.index.person[student].father
                if not father:
                    continue
                # The written «his father» supplies a relationship as well
                # as a name. Exclude candidates supported only by the latter.
                for teacher in self.teachers_of.get(student, {}):
                    if self.given_key[teacher][:len(father)] == father:
                        named[teacher] = 2.0
                lineage = self.given_key[student]
                index = lineage.index("بن", 1)
                for teacher, score in self.index.candidates(lineage[index + 1:]):
                    if len(lineage[index + 1:]) > len(father):
                        named[teacher] = max(named.get(teacher, 0.0), score - 2.0)
        else:
            named = dict(self.index.candidates(mention.key)) if mention.kind == "name" else {}
        # Abstention is an explicit path state, so impossible contexts can reject even a unique name.
        return [(0, -0.5), *sorted(named.items())]

    def _matrix(self, previous: list[int], current: list[int]) -> np.ndarray:
        if len(previous) * len(current) < 300:
            return np.array([[self.transition(s, t) for t in current] for s in previous])
        a, b = np.array(previous), np.array(current)
        born, died = self.birth[a, None], self.death[b][None, :]
        matrix = -7.0 * ((born > 0) & (died > 0) & (born + 4 > died))
        born, died = self.birth[b][None, :], self.death[a, None]
        matrix -= 7.0 * ((born > 0) & (died > 0) & (born >= died))
        t, s = self.tabaka[b][None, :], self.tabaka[a, None]
        delta = t - s
        matrix -= ((t > 0) & (s > 0)) * np.where(
            delta > 1, np.minimum(5.0, 1.4 * delta), np.where(delta <= -5, 1.5, 0.0))
        matrix += 0.65 * ((self.places[a, None] & self.places[b][None, :]) != 0)
        positions = {rid: j for j, rid in enumerate(current)}
        for i, rid in enumerate(previous):
            known = self.teachers_of.get(rid, {})
            for teacher in positions.keys() & known.keys():
                matrix[i, positions[teacher]] += known[teacher]
            if rid in positions:
                matrix[i, positions[rid]] = -8.0
        matrix[a == 0, :] = 0
        matrix[:, b == 0] = 0
        return matrix

    def _sparse_step(self, prev, cur, context, reverse):
        """Maximize over every candidate, bounding unobserved transitions."""
        fixed, target = (cur, prev) if reverse else (prev, cur)
        target_ids = np.asarray(target)
        fixed_indices = {rid: i for i, rid in enumerate(fixed)}
        order = np.argsort(-context, kind="stable")
        best, result = np.zeros(len(target), dtype=np.int64), np.full(len(target), -np.inf)
        neighbors = self.teachers_of if reverse else self.students_of
        partial = []
        for j, rid in enumerate(target):
            adjacent = neighbors.get(rid, {})
            for src in adjacent.keys() & fixed_indices.keys():
                i = fixed_indices[src]
                v = context[i] + (self.transition(rid, src) if reverse else self.transition(src, rid))
                if v > result[j] or (v == result[j] and i < best[j]):
                    best[j], result[j] = i, v
            if result[j] <= context[order[0]] + (0.65 if self.places[rid] else 0.0):
                partial.append(j)
        active = np.asarray(partial, dtype=np.int64)
        fixed_places = self.places[np.asarray(fixed)[order]]
        suffix_places = np.bitwise_or.accumulate(fixed_places[::-1])[::-1]
        for offset in range(0, len(order), 32):
            allowance = (self.places[target_ids[active]] & suffix_places[offset]) != 0
            upper = context[order[offset]] + 0.65 * allowance
            active = active[result[active] <= upper]
            if not len(active):
                break
            ix = order[offset:offset + 32]
            fixed_batch = [fixed[i] for i in ix]
            target_batch = [target[j] for j in active]
            matrix = self._matrix(target_batch, fixed_batch).T if reverse else self._matrix(
                fixed_batch, target_batch)
            matrix += context[ix, None]
            # Select a stable original index among equal-scoring predecessors.
            vals = matrix.max(axis=0)
            indices = np.where(matrix == vals[None, :], ix[:, None], len(fixed)).min(axis=0)
            update = (vals > result[active]) | ((vals == result[active]) & (indices < best[active]))
            take = active[update]
            result[take], best[take] = vals[update], indices[update]
        return result, best

    def _relative_step(self, prev, cur, context, reverse):
        # Score the ordinary transitions first, then the transitions whose
        # relationship matches «his father». Both passes cover all candidates.
        penalty = np.array([-6.0 if rid else 0.0 for rid in cur])
        if reverse:
            adjusted = context + penalty
            result, best = self._step(prev, cur, False, adjusted, reverse=True)
        else:
            adjusted = context
            result, best = self._step(prev, cur, False, adjusted)
            result += penalty
        students = defaultdict(list)
        for i, rid in enumerate(prev):
            father = self.index.person[rid].father
            if father:
                students[father].append(i)
        teachers = defaultdict(list)
        for j, rid in enumerate(cur):
            if rid:
                key = self.given_key[rid]
                for n in range(1, min(2, len(key)) + 1):
                    if key[:n] in students:
                        teachers[key[:n]].append(j)
        for father, cols in teachers.items():
            rows = students[father]
            other = cols if reverse else rows
            same, ancestor = self._step([prev[i] for i in rows], [cur[j] for j in cols],
                                        False, adjusted[other], reverse=reverse)
            target = np.array(rows if reverse else cols)
            source = np.array(other)[ancestor]
            values = same + (8.0 if reverse else 2.0)
            update = (values > result[target]) | ((values == result[target]) & (source < best[target]))
            result[target[update]] = values[update]
            best[target[update]] = source[update]
        return result, best

    def _step(self, prev, cur, relative, context, *, reverse=False):
        """Compute all max-marginals while retaining every name candidate."""
        if relative:
            return self._relative_step(prev, cur, context, reverse)
        if len(prev) * len(cur) >= 3600:
            return self._sparse_step(prev, cur, context, reverse)
        matrix = self._matrix(prev, cur)
        matrix += context[None, :] if reverse else context[:, None]
        axis = 1 if reverse else 0
        return matrix.max(axis=axis), matrix.argmax(axis=axis)

    def decode(self, book: int, route: Route) -> list[Decoded]:
        layers = []
        for mention in route.mentions:
            layers.append(self._options(mention, layers[-1] if layers else []))
        ids = [[rid for rid, _ in layer] for layer in layers]
        emits = [np.array([score for _, score in layer]) for layer in layers]
        forward = [emits[0] + np.array([self._entry(book, rid) for rid in ids[0]])]
        parents = []
        relative = [m.kind == "relative" for m in route.mentions]
        for k, (prev, cur) in enumerate(zip(ids, ids[1:]), 1):
            scores, best = self._step(prev, cur, relative[k], forward[-1])
            parents.append(best)
            forward.append(emits[k] + scores)
        terminal = np.zeros(len(ids[-1]))
        if route.terminal == "prophet":
            terminal += np.array([1.0 if rid in self.index.companions else 0.0 for rid in ids[-1]])
        path = [int(np.argmax(forward[-1] + terminal))]
        for parent in reversed(parents):
            path.append(int(parent[path[-1]]))
        path.reverse()
        backward = [terminal]
        for k in range(len(ids) - 2, -1, -1):
            marginal, _ = self._step(ids[k], ids[k + 1], relative[k + 1],
                                     emits[k + 1] + backward[-1], reverse=True)
            backward.append(marginal)
        backward.reverse()
        decoded = []
        for k, (mention, j) in enumerate(zip(route.mentions, path)):
            rid = ids[k][j]
            margin = None
            if len(ids[k]) > 1:
                marginal = forward[k] + backward[k]
                winning = marginal[j]
                marginal[j] = -np.inf
                margin = round(float(winning - marginal.max()), 6)
            if not rid or margin is None or margin < self.confidence["unresolved_margin_min"]:
                rid, band = None, "unresolved"
            else:
                band = "high" if margin >= self.confidence["high_margin_min"] else "medium"
            decoded.append(Decoded(mention, rid, margin, band, len(ids[k]) - 1))
        return decoded
