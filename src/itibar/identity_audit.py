"""Evaluate the Tuḥfa against dictionary identities fixed before corpus comparison."""

from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
import re

import pyarrow.parquet as pq

from itibar import bundle, load, paths, structure
from itibar.chain_decode import name_key
from itibar.mizzi import Name, _SWITCH


class MizziEvidence:
    def __init__(self, root=paths.OUT_DIR / "identity"):
        self.forms = defaultdict(set)
        self.links = {}
        self.forward = defaultdict(dict)
        self.backward = defaultdict(dict)
        self.metadata = {}
        for row in pq.read_table(root / "entries.parquet", columns=[
            "entry_id", "dictionary", "full_name", "citation",
        ], filters=[("dictionary", "=", "tahdhib")]).to_pylist():
            self.metadata[row["entry_id"]] = (row["full_name"], row["citation"])
        for row in pq.read_table(root / "names.parquet", columns=["entry_id", "key"]).to_pylist():
            if row["entry_id"] in self.metadata:
                self.forms[tuple(row["key"].split())].add(row["entry_id"])
        for row in pq.read_table(root / "teachers_students.parquet", columns=[
            "student", "teacher", "citation",
        ], filters=[("dictionary", "=", "tahdhib")]).to_pylist():
            s, t = row["student"], row["teacher"]
            if s and t:
                self.forward[s].setdefault(t, set()).add(row["citation"])
                self.backward[t].setdefault(s, set()).add(row["citation"])
        for row in pq.read_table(root / "links.parquet", columns=[
            "entry_id", "rawi_id",
        ], filters=[("dictionary", "=", "tahdhib"), ("confidence", "=", "high")]).to_pylist():
            self.links[row["entry_id"]] = row["rawi_id"]

    @lru_cache(maxsize=60000)
    def resolve(self, route):
        pools = [set(self.forms.get(name_key(name.expanded), ())) for name in route]
        original_counts = [len(pool) for pool in pools]
        for _ in route:
            changed = False
            for i, options in enumerate(pools):
                if len(options) <= 1:
                    continue
                # Both written neighbors constrain a short form in the middle.
                # At either end the one written neighbor supplies the constraint.
                neighbors = []
                if i:
                    neighbors.append((self.backward, pools[i - 1]))
                if i + 1 < len(pools):
                    neighbors.append((self.forward, pools[i + 1]))
                supported = {eid for eid in options if neighbors and all(
                    table[eid].keys() & candidates for table, candidates in neighbors
                )}
                if supported and supported != options:
                    pools[i] = supported
                    changed = True
            if not changed:
                break
        out = []
        for i, options in enumerate(pools):
            mode = "no_dictionary_form" if not options else "multiple_candidates_or_missing_context"
            receipt = {"reason": mode, "candidates": sorted(options), "name_candidates": original_counts[i]}
            if len(options) == 1:
                eid = next(iter(options))
                name, cite = self.metadata[eid]
                citations = {cite}
                has_relationship = False
                for neighbor, table in ((i - 1, self.backward), (i + 1, self.forward)):
                    if 0 <= neighbor < len(pools):
                        for other in pools[neighbor] & table[eid].keys():
                            has_relationship = True
                            citations.update(table[eid][other])
                rid = self.links.get(eid)
                reason = "relationship_context" if original_counts[i] > 1 else "unique_name_form"
                if len(name_key(route[i].expanded)) == 1 and not has_relationship:
                    receipt["reason"] = "short_name_without_relationship"
                else:
                    receipt.update(entry_id=eid, full_name=name, citations=sorted(citations),
                                   rawi_id=rid, reason=reason if rid else "no_high_corpus_link")
            out.append(receipt)
        return tuple(out)

    def close(self, occurrence, heading):
        if occurrence.complete or not occurrence.routes or not heading:
            return occurrence
        if not re.search(r"\b(?:به|بهذا|نحوه|مثله|بإسناده)\b", occurrence.raw):
            return occurrence
        headed = tuple(Name(n, n, "heading") for n in reversed(heading))
        header_ids = [r.get("entry_id") for r in self.resolve(headed)]
        closed = []
        all_closed = True
        for route in occurrence.routes:
            if route[-1].expanded == heading[0]:
                closed.append(route)
                continue
            terminal = self.resolve(route)[-1].get("entry_id")
            if terminal and header_ids.count(terminal) == 1:
                offset = header_ids.index(terminal)
                closed.append((*route, *headed[offset + 1:]))
            else:
                closed.append(route)
                all_closed = False
        return replace(occurrence, routes=tuple(dict.fromkeys(closed)), complete=all_closed)


def position(i, length):
    if i is None:
        return "corpus_only"
    if i == length - 1:
        return "speaker"
    return "compiler_teacher" if i == 0 else "middle"


def missing_classification(route, link):
    if _SWITCH.search(route["raw_occurrence"]) and not route["complete"]:
        return "route_switch"
    if not route["complete"] or not link["mizzi_name"] or not name_key(link["mizzi_name"]["expanded"]):
        return "parsing_artifact"
    if link.get("confirmed_absence"):
        return "narrator_missing_from_corpus"
    return "other"


def classify_previous(previous, comparisons):
    """Track written positions from PR 19 where their route can still be identified."""
    sightings = defaultdict(list)
    for route in comparisons:
        for link in route["link_rows"]:
            if link["mizzi_name"]:
                key = (route["entry"], route["page"], route["book_id"], route["hadith_id"],
                       link["mizzi_pos"], name_key(link["mizzi_name"]["written"]))
                sightings[key].append((route, link))
    for route in previous:
        for link in route["link_rows"]:
            kind = link["category"]
            if kind not in {"missing_in_corpus", "compatible_unconfirmed"}:
                continue
            name = link["mizzi_name"]
            key = (route["entry"], route["page"], route["book_id"], route["hadith_id"], link["mizzi_pos"],
                   name_key(name["written"]) if name else ())
            matches = sightings.get(key, ())
            outcomes = {candidate["category"] for _, candidate in matches}
            if kind == "missing_in_corpus":
                if _SWITCH.search(route["raw_occurrence"]):
                    outcome = "route_switch"
                elif any(x.get("confirmed_absence") for _, x in matches):
                    outcome = "narrator_missing_from_corpus"
                elif matches and all(x["category"] == "same_person" for _, x in matches):
                    outcome = "parsing_artifact"
                else:
                    outcome = "other"
            else:
                outcome = next(iter(outcomes)) if len(outcomes) == 1 else (
                    "multiple_alignment_outcomes" if outcomes else "route_or_mapping_changed")
                if outcome == "compatible_unconfirmed":
                    reasons = {x.get("classical", {}).get("reason", "source_or_route_unconfirmed") for _, x in matches}
                    outcome = " / ".join(sorted(reasons))
            yield {"entry": route["entry"], "page": route["page"], "book_id": route["book_id"],
                   "citation": route["citation"], "hadith_id": route["hadith_id"],
                   "name": name["written"] if name else None, "previous": kind, "outcome": outcome,
                   "raw_occurrence": route["raw_occurrence"]}


def agreement(comparisons):
    results = defaultdict(Counter)
    for route in comparisons:
        for link in route["link_rows"]:
            role = link["role"]
            category = link["category"]
            for key in ("all", f"book:{route['book_id']}", f"role:{role}", f"book:{route['book_id']}:role:{role}"):
                results[key][category] += 1
    return dict(sorted(results.items()))


def scratch_impact(con, comparisons):
    revisions = defaultdict(lambda: defaultdict(lambda: defaultdict(set)))
    for route in comparisons:
        gid, sid = route["group_id"], route["sanad_id"]
        if gid is None or not sid:
            continue
        for link in route["link_rows"]:
            if link["category"] == "different_person":
                revisions[gid][sid][link["corpus_pos"]].add(link["mizzi_id"])
    grouped = load.chains_by_group(con, sorted(revisions)) if revisions else {}
    corpus = load.corpus(con)
    for gid, sanads in sorted(revisions.items()):
        original = grouped[gid]
        revised = []
        conflicts = []
        for chain in original:
            rawis = list(chain.rawis)
            for pos, choices in sorted(sanads.get(chain.sanad_id, {}).items()):
                if len(choices) > 1:
                    conflicts.append({"sanad_id": chain.sanad_id, "position": pos, "candidates": sorted(choices)})
                else:
                    rawis[pos] = next(iter(choices))
            after = tuple(rawis)
            words = {pos: wording for pos, wording in chain.words.items()
                     if after[max(0, pos - 1):pos + 1] == chain.rawis[max(0, pos - 1):pos + 1]}
            revised.append(replace(chain, rawis=after, words=words,
                                   top_unnamed=chain.top_unnamed if after[-1:] == chain.rawis[-1:] else None))
        row = {"group_id": gid, "sanads": len(sanads), "conflicts": conflicts}
        for label, chains in (("before", original), ("after", revised)):
            b = bundle.build(gid, chains, corpus)
            analysis = structure.analyse(b, corpus)
            row[label] = {"edges": sorted(b.edges), "kappa": analysis.kappa, "cut_vertices": analysis.cut_vertices,
                          "common_links": analysis.common_links}
        yield row
