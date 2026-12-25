"""Page-based comparisons. A study selects episodes; each episode always includes all its readers."""

import itertools
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import replace
from functools import cached_property

import pandas as pd
import yaml

from itibar import common_link_rules as rules
from itibar import data, load, paths
from itibar.cases import borrow as B
from itibar.cases import case as K
from itibar.ilal import replication as R
from itibar.text.normalize import normalize_text


THREADS = int(os.environ.get("ITIBAR_CASES_THREADS", 4))


def episodes():
    cases = defaultdict(list)
    for f in sorted(R.DIR.glob("*.yaml")):
        d = yaml.safe_load(f.read_text())
        if d.get("kind") == "catalogue":
            for c in d["cases"]:
                cases[c["slug"]].append((d, c))
    return cases


class Inputs:
    def __init__(self, groups):
        self.con = con = data.views()
        con.execute(f"SET threads={THREADS}")
        condition = "group_id in (" + ",".join(map(str, sorted(groups))) + ")"

        def read(file, columns, where=condition):
            return con.sql(
                f"SELECT {columns} FROM read_parquet(?) WHERE {where}",
                params=[str(paths.OUT_DIR / (file + ".parquet"))],
            ).df()

        self.texts = read(
            "texts", "version_id, hadith_id, group_id, chains, cmp_text, ref_target, ref_resolved, kind, copy_of"
        )
        self.units = read("units", "group_id, version_id, cluster_id")
        self.chains = read("network/chains", "group_id, sanad_id, book_id, first_written, compiler_at_pos0")
        self.books = dict(con.sql("select id,name from books").fetchall())
        self.raw = {
            r.id: r
            for r in con.sql("select id,name,nickname,nasab,birth_year,death_year,iqama from rawis")
            .df()
            .fillna({"nasab": "", "name": "", "nickname": "", "iqama": ""})
            .itertuples()
        }
        self.names = {
            r: normalize_text(x.name or "") + " | " + normalize_text(x.nickname or "") for r, x in self.raw.items()
        }
        # D229 publishes all occurrences of each rejected or borrowed route, including
        # duplicates absent from borrowing_evidence. Retain its cluster assignment.
        self.dates = set(read("network_units/tightened_flagged_links", "sanad_id").sanad_id)
        self.removals = defaultdict(lambda: defaultdict(set))
        moves = read(
            "network_units/tightened_link_moves",
            "cluster_id, removal, removed_sanads",
            condition + " and scope='corpus' and removal in ('borrowed','critic') and n_removed>0",
        )
        for row in moves.itertuples():
            self.removals[row.cluster_id][row.removal].update(row.removed_sanads)
        self.compilers = {}
        self.paths = {}
        con.register("catalogue_chains", self.chains)
        for sid, ids, drop in con.sql("""
            select s.sanad_id, list(s.rawi_id order by pos), c.compiler_at_pos0
            from sanad_rawis s join catalogue_chains c using (sanad_id) group by all
        """).fetchall():
            if drop and ids[0] is not None:
                self.compilers[sid] = ids[0]
            ids = [v for v in ids if v is not None][int(bool(drop)) :]
            if ids:
                self.paths[sid] = (
                    0,
                    *(
                        v if v not in K.core.GAP_IDS else -(sid * 1000 + k + 1)
                        for k, v in enumerate(reversed(ids))
                    ),
                )
        self.critics = read(
            "ilal/links", "group_id, case_id, version_id, confidence", condition + " and labelset='final'"
        )
        self.entries = read("ilal/cases", "case_id, work, citation, text", "labelset='final'").set_index("case_id")
        self.dictionary = defaultdict(list)
        for r in (
            read("identity/links", "rawi_id, citation", "confidence='high'").sort_values("citation").itertuples()
        ):
            self.dictionary[r.rawi_id].append(r.citation)
        self.forms = read("ilal/versions", "case_id, version, carriers, form", "labelset='final'")
        self.disputes = read("ilal/verdicts", "case_id, preferred, rejected", "labelset='final'")

    @cached_property
    def instrument(self):
        return B.load()

    @cached_property
    def corpus(self):
        return load.corpus()


def hub(paths_by_id):
    """D220 ranking with one vote per chain and no terminal compilers."""
    items = [B.Item("", p[1], s, p, "", 1, 0, False) for s, p in paths_by_id.items() if len(p) > 1]
    return B.branching_hub(items, list(range(len(items))))


def narrow(path, r, teacher=None):
    return r in path if teacher is None else (teacher, r) in itertools.pairwise(path)


def screened(paths_by_id, screens):
    removed = set().union(*screens.values())
    return {s: p for s, p in paths_by_id.items() if s not in removed}


def compiler_items(items, own):
    """Move the eligible book item in place. Never admit a copy or duplicate a witness."""
    for item in items:
        compiler = own.get((item.vid, item.path))
        if compiler and compiler not in item.path and item.full:
            yield replace(item, path=(*item.path, compiler))
        else:
            yield item


def power():
    summary = K.borrowing_summary()
    ip, b = summary["instrument_power"], summary["bench"]
    return (
        f"Round 2 detected {ip['detected']}/{ip['planted']} planted dives. At m3 = {B.m3():.3f}, "
        f"[D220](borrowing.md) flagged {b['looks_borrowed_of_planted']:.1%} of planted dives "
        f"({b['looks_borrowed_of_with_evidence']:.1%} with evidence) and "
        f"{b['honest_looks_borrowed']:.1%} of honest bypasses. "
        "That calibration predates this eligibility change. A flag gives weak support for borrowing. "
        "A negative reading cannot establish independence."
    )


class Episode(K.Case):
    def __init__(self, inputs, studies):
        self.inputs = inputs
        self.studies = studies
        self.st, self.case = studies[0]
        self.slug = self.case["slug"]
        self.gs = set(self.case["groups"])
        for _, c in studies:
            if (
                self.gs != set(c["groups"])
                or self.case["patterns"] != c["patterns"]
                or self.case.get("companion") != c.get("companion")
            ):
                raise ValueError(f"Different boundaries in {self.slug}")
        self.texts_all = inputs.texts[inputs.texts.group_id.isin(self.gs)]
        self.report_vids = K.report_versions(self.texts_all, self.case, self.st)
        self.texts = self.texts_all[self.texts_all.version_id.isin(self.report_vids)]
        self.unrestricted = self.paths_for(self.texts)
        if self.case.get("companion"):
            kept = {s for s, p in self.unrestricted.items() if p[1] == self.case["companion"]}
            self.texts = self.texts[self.texts.chains.map(lambda ids: bool(kept.intersection(ids)))].copy()
            self.texts["chains"] = self.texts.chains.map(lambda ids: [s for s in ids if s in kept])
            self.report_vids = set(self.texts.version_id)
        self.path = self.paths_for(self.texts)
        self.on = {v for p in self.path.values() for v in p if v > 0}
        self.ctx = {"names": inputs.names}
        for field, attr in (("name", "full"), ("nickname", "nick"), ("nasab", "nasab")):
            setattr(self, attr, {v: getattr(inputs.raw[v], field) or "" for v in self.on if v in inputs.raw})
        ch = inputs.chains[inputs.chains.sanad_id.isin(self.path)]
        self.first = {r.sanad_id: int(r.first_written) for r in ch.itertuples() if pd.notna(r.first_written)}
        self.book = dict(zip(ch.sanad_id, ch.book_id))
        self.top = hub(self.path)
        self.people = set()
        self.comparisons_log = []
        self.screens = {"dates": inputs.dates.intersection(self.path), "critic": set(), "borrowed": set()}
        by_version = dict(zip(self.texts.version_id, self.texts.chains))
        for u in inputs.units[inputs.units.version_id.isin(self.report_vids)].itertuples():
            for screen, removed in inputs.removals[u.cluster_id].items():
                self.screens[screen].update(removed.intersection(by_version[u.version_id], self.path))
        self.kept = screened(self.path, self.screens)
        self.filtered_texts = self.texts.copy()
        self.filtered_texts["chains"] = self.texts.chains.map(lambda ids: [s for s in ids if s in self.kept])
        self.filtered_texts = self.filtered_texts[self.filtered_texts.chains.map(bool)]

    def filter_note(self):
        top = hub(self.kept)
        counts = ", ".join(f"{name} {len(ids)}" for name, ids in self.screens.items())
        note = (
            f"Filtering removes {len(self.path) - len(self.kept)} distinct chains ({counts}, overlaps counted once). "
            f"The remaining {len(self.kept)} give **{self.label_for(top)}**."
        )
        if top != self.top:
            for n in range(1, 4):
                causes = [
                    " + ".join(names)
                    for names in itertools.combinations(self.screens, n)
                    if hub(screened(self.path, {k: self.screens[k] for k in names})) == top
                ]
                if causes:
                    cause = (
                        " or ".join(causes)
                        .replace("critic", "critic rejections")
                        .replace("dates", "date conflicts")
                        .replace("borrowed", "borrowed routes")
                    )
                    note += f" Removing {cause} alone moves the lead from {self.label_for(self.top)} to {self.label_for(top)}."
                    break
        return note

    def link_note(self):
        """The common link of the selected chains, which is Juynboll's, and their first split, ours (D266, D271)."""
        chains = {c.sanad_id: c for g in sorted(self.gs) for c in load.chains_by_group(self.inputs.con, [g]).get(g, [])
                  if c.sanad_id in self.path}
        links = rules.links_of([chains[s] for s in sorted(chains)], self.inputs.corpus, min(self.gs))

        def found(rule, name):
            who = [f"**{self.label_for(v)}**" if isinstance(v, int) else "an unnamed companion" for v in links[rule]["links"]]
            if not who:
                return f"have no {name}"
            if len(who) == 1:
                return f"have one {name}, {who[0]}"
            return f"have {len(who)} {name}s" + (f", among them {', '.join(who[:3])}" if len(who) > 3 else f": {', '.join(who)}")
        return (f"By Juynboll’s rule, which asks for three students who each have two of their own, these chains "
                f"{found('juynboll', 'common link')}. By this project’s looser measure they {found('itibar', 'first split')} "
                "([both rules](../common_link_rules.md)).")

    def paths_for(self, texts):
        return {int(s): self.inputs.paths[s] for chains in texts.chains for s in chains if s in self.inputs.paths}

    def resolve_one(self, name):
        ids = self.ids(name) if name else []
        if len(ids) == 1:
            self.people.add(ids[0])
            return ids[0]
        return None

    @cached_property
    def clusters(self):
        _ = self.inputs.instrument
        u = self.inputs.units
        return [
            B.Cluster(
                cid,
                [
                    i
                    for i in B.items_of(cid)
                    if i.vid in self.report_vids
                    and (not self.case.get("companion") or i.companion == self.case["companion"])
                ],
            )
            for cid in sorted(set(u[u.version_id.isin(self.report_vids)].cluster_id.dropna()))
        ]

    @cached_property
    def retained_clusters(self):
        def retained(i):
            ev = K.core.evidence(i.vid, str(i.companion), i.wk, Counter())
            return ev and any(s in self.kept for s in ev.sids)

        return [B.Cluster(c.cid, [i for i in c.items if retained(i)]) for c in self.clusters]

    def borrowing(self, target, source, teacher=None, clusters=None):
        rows = []
        for cl in self.clusters if clusters is None else clusters:
            idx = [i for i, p in enumerate(cl.paths) if narrow(p, target, teacher) and source not in p]
            rows.extend(cl.score(idx, frozenset([source])))
        reads = [B.read_version(x["D_hub"], B.m3()) for x in rows]
        count = len(reads) - reads.count("no_reading")
        return B.read_route(reads), f"{reads.count('looks_borrowed')} flags / {count} readable"

    def measure(self, a, filtered=False):
        kind = a["type"]
        texts = self.filtered_texts if filtered else self.texts
        for key in ("require", "exclude"):
            if key in a:
                texts = texts[texts.cmp_text.fillna("").str.contains(a[key]) == (key == "require")]
        paths_here = self.paths_for(texts)
        if kind in ("hub", "partial", "independent", "branch", "borrowed"):
            r = self.resolve_one(a.get("name"))
            via = self.resolve_one(a.get("via"))
            if not r or (a.get("via") and not via):
                return "open", "No unique route match"
            matched = {s: p for s, p in paths_here.items() if narrow(p, r, via)}
            kids = {
                p[p.index(r) + 1] for p in matched.values() if p.index(r) + 1 < len(p) and p[p.index(r) + 1] > 0
            }
            evidence = f"r{r} · chains {len(matched)} · pupils {len(kids)}"
            if not paths_here:
                return "open", "No matching recension"
            if kind == "borrowed":
                source = self.resolve_one(a["source"])
                if not source:
                    return "open", "Source unresolved"
                reading, detail = self.borrowing(
                    r, source, clusters=self.retained_clusters if filtered else self.clusters
                )
                return reading, evidence + " · " + detail
            if kind == "hub":
                if any(p[1] == r for p in matched.values()):
                    return "open", evidence + " · Companion position"
                winner = hub(paths_here)
                if winner is None:
                    return "open", evidence + " · no branching hub"
                agree = winner == r
            elif kind == "partial":
                agree = len(kids) >= 2
            else:
                return ("present" if matched else "absent"), evidence
            return ("agree" if agree else "different"), evidence
        if kind == "wording" and a.get("pattern"):
            words = texts.cmp_text.fillna("")
            words = words[words != ""]
            n = sum(bool(re.search(a["pattern"], w)) for w in words)
            return "observed" if n else "unseen", f"{n}/{len(words)} texts contain the marker"
        if kind == "date" and a.get("ah") and self.first:
            return "bound", f"Earliest book bound {min(self.first.values())} AH vs {a['ah'][0]}–{a['ah'][1]} AH"
        if kind == "place" and self.top:
            return "residence", self.inputs.raw[self.top].iqama or "Unknown"
        return "open", "No equivalent test"

    def critic_rows(self):
        x = self.inputs
        holds = K.report_matcher(self.case, self.st)
        rows = []
        for r in x.critics[x.critics.group_id.isin(self.gs)].itertuples():
            entry = x.entries.loc[r.case_id]
            if r.version_id not in self.report_vids and not holds(normalize_text(entry.text)):
                continue
            v = x.disputes[x.disputes.case_id == r.case_id]
            pairs = [
                "، ".join(z.preferred) + " over " + "، ".join(z.rejected)
                for z in v.itertuples()
                if z.preferred is not None and z.rejected is not None and len(z.preferred) and len(z.rejected)
            ]
            forms = x.forms[x.forms.case_id == r.case_id]
            variants = [
                z.version
                + " "
                + "، ".join(z.carriers if z.carriers is not None else [])
                + " "
                + ", ".join(z.form if z.form is not None else [])
                for z in forms.itertuples()
            ]
            rows.append(
                [
                    r.case_id,
                    entry.work,
                    entry.citation,
                    r.confidence,
                    " / ".join(pairs) or "See entry",
                    " · ".join(variants),
                ]
            )
        return rows

    def biographies(self):
        rows = []
        for r in sorted(self.people | ({self.top} if self.top else set())):
            bio = self.inputs.raw[r]
            links = self.inputs.dictionary.get(r, [])
            rows.append(
                [
                    f"r{r}",
                    bio.nickname or bio.name,
                    bio.iqama,
                    year(bio.death_year),
                    " · ".join(links) or "No high-confidence link",
                ]
            )
        return rows

    def analyze(self):
        results, notes, groups, filtered = [], [], [], []
        for d, c in self.studies:
            for a in c["claims"]:
                state, detail = self.measure(a)
                filtered.append(
                    self.measure(a, filtered=True) if a["type"] not in {"date", "place", "context"} else ("—", "")
                )
                subject = " → ".join(x for x in (a.get("via"), a.get("name")) if x)
                results.append(
                    [
                        d["study"],
                        a.get("page_label", a["page"]),
                        a["type"],
                        (subject + " · " if subject else "") + a["claim"],
                        state,
                        detail,
                    ]
                )
            notes.append((d["study"], c["match"]))
        for g in sorted(self.gs):
            sub = self.texts[self.texts.group_id == g]
            chosen = self.paths_for(sub)
            groups.append(
                [
                    g,
                    int((self.texts_all.group_id == g).sum()),
                    len(sub),
                    len(chosen),
                    self.label_for(hub(chosen)),
                    self.case["examples"].get(g),
                    "yes" if self.case["examples"].get(g) in set(sub.hadith_id) else "excluded",
                ]
            )
        counts = Counter(v for p in self.path.values() for v in set(p[2:]) if v > 0)
        first = min(self.first, key=lambda s: (self.first[s], s)) if self.first else None
        branches = []
        if self.top:
            for v, n in sorted(self.students(self.top).items(), key=lambda t: (-t[1], t[0]))[:15]:
                chains = {s: p for s, p in self.path.items() if narrow(p, v, self.top)}
                pupils = {
                    p[p.index(v) + 1] for p in chains.values() if p.index(v) + 1 < len(p) and p[p.index(v) + 1] > 0
                }
                dates = [self.first[s] for s in chains if s in self.first]
                branches.append(
                    [self.label_for(v), n, len(pupils), min(dates, default=None), self.inputs.raw[v].iqama]
                )
        impossible = sorted(
            {
                (t, s)
                for p in self.path.values()
                for t, s in itertools.pairwise(p)
                if min(t, s) > 0
                and pd.notna(self.inputs.raw[t].death_year)
                and pd.notna(self.inputs.raw[s].birth_year)
                and self.inputs.raw[t].death_year < self.inputs.raw[s].birth_year
            }
        )
        six = {s: p for s, p in self.path.items() if self.book.get(s) in range(1, 7)}
        return {
            "six": len(six),
            "six_top": self.label_for(hub(six)),
            "slug": self.slug,
            "title": self.case["title"],
            "groups": groups,
            "claims": results,
            "filtered": filtered,
            "link_note": self.link_note(),
            "filter_note": self.filter_note(),
            "filtered_top": self.label_for(hub(self.kept)),
            "extension": self.extension(),
            "witness_rows": self.comparisons_log,
            "notes": notes,
            "scope": (
                f"Of {len(self.unrestricted)} chains selected by wording, keep only those starting "
                f"at {self.label_for(self.case['companion'])}."
                if self.case.get("companion")
                else ""
            ),
            "people": self.biographies(),
            "branches": branches,
            "critics": self.critic_rows(),
            "chains": len(self.path),
            "versions": len(self.texts),
            "total": len(self.texts_all),
            "top": self.label_for(self.top),
            "through": counts[self.top],
            "raw_top": self.label_for(hub(self.paths_for(self.texts_all))),
            "impossible": impossible,
            "first": self.first.get(first),
            "book": self.inputs.books.get(self.book.get(first)),
            "studies": sorted({d["study"] for d, c in self.studies}),
            "extra": self.diagnostics(),
        }

    def label_for(self, r):
        if not r:
            return "No branching hub"
        person = self.inputs.raw[r]
        return f"{person.nickname or person.name} (r{r})"

    @cached_property
    def witnessed(self):
        own = {}
        for t in self.texts.itertuples():
            if pd.notna(t.copy_of):
                continue
            for sid in t.chains:
                compiler = self.inputs.compilers.get(sid)
                if compiler in self.on and sid in self.path:
                    own[t.version_id, self.path[sid]] = compiler
        return [B.Cluster(c.cid, list(compiler_items(c.items, own))) for c in self.clusters]

    def comparisons(self, teacher, source):
        rows = [
            [
                self.label_for(v),
                n,
                *self.borrowing(v, source, teacher),
                *self.borrowing(v, source, teacher, self.witnessed),
            ]
            for v, n in sorted(self.students(teacher).items(), key=lambda t: (-t[1], t[0]))
            if v != source
        ]
        for line in rows:
            if source == 6659 and line[-2] == "no_sign":
                line[-2] = "cannot flag"  # D220 needs two compilers. Both recensions are Mālik’s.
            self.comparisons_log.append([self.slug, self.label_for(teacher), self.label_for(source), *line])
        return rows

    def extension(self):
        """Audit every empty local branching node as well as the report leader."""
        seen = {r for c in self.clusters for p in c.paths for r in p}
        empty = {r for r in self.on - seen if r == self.top or len(self.students(r)) >= 2}
        restored = defaultdict(set)
        for old, new in zip(self.clusters, self.witnessed, strict=True):
            for i, j in zip(old.items, new.items, strict=True):
                if i.path != j.path:
                    restored[i.path[-1], j.path[-1]].add(i.vid)
        unavailable = []
        sources = set(empty)
        for r in sorted(empty):
            direct = [
                t
                for t in self.texts.itertuples()
                if t.kind in ("full", "partial") and any(r in self.path.get(s, ()) for s in t.chains)
            ]
            if direct and all(pd.notna(t.copy_of) for t in direct):
                originals = {int(t.copy_of) for t in direct}
                sources.update(src for (_, src), vids in restored.items() if originals & vids)
                if not any(src == r for _, src in restored):
                    unavailable.append(f"r{r} ({len(direct)})")
        rows = []
        for (teacher, source), vids in sorted(restored.items()):
            if (
                source not in sources
                or source in seen
                or teacher <= 0
                or (self.slug == "fitr" and (teacher, source) == (7863, 6659))
            ):
                continue
            for line in self.comparisons(teacher, source):
                rows.append([f"r{teacher} → r{source}", ", ".join(map(str, sorted(vids))), *line])
        parts = []
        if self.slug == "stone":
            parts.append(
                "ʿAbd al-Razzāq’s own tafsīr version 43211500 points to Hammām’s Ṣaḥīfa (31040900). "
                "The witness enters at Hammām (r8095). Assigning it again to ʿAbd al-Razzāq (r4533) "
                "would count a copy. His line still gives no_reading (0 flags / 0 readable) under both rules."
            )
        if unavailable:
            parts.append(
                "Every full or partial version on these branching lines is a copy, with no eligible "
                "book witness at that node. Both readings remain no_reading (0 flags / 0 readable). "
                "Counts in parentheses give versions. " + ", ".join(unavailable) + "."
            )
        if rows:
            parts.extend(
                [
                    "Each row compares another pupil of the same teacher with a restored compiler line. "
                    "The first column gives teacher → compiler. A source represented by only one compiler cannot meet D220’s two-compiler requirement for a positive flag. "
                    + power(),
                    K.table(
                        [
                            "Source",
                            "Book versions",
                            "Other pupil",
                            "Chains",
                            "D220",
                            "Versions",
                            "Post hoc",
                            "Versions",
                        ],
                        rows,
                    ),
                ]
            )
        return "\n\n".join(["### Compiler witnesses · post hoc", *parts]) if parts else ""

    def diagnostics(self):
        def subset(pattern):
            sub = self.texts[self.texts.cmp_text.fillna("").str.contains(pattern)]
            return self.paths_for(sub)

        if self.slug == "fitr":
            rows = []
            for label, pat in [("Obligation verb", "فرض"), ("Command verb", "امر"), ("All selected", "")]:
                p = subset(pat) if pat else self.path
                rows.append(
                    [
                        label,
                        len(p),
                        *[sum(narrow(q, v, 7863) for q in p.values()) for v in [6659, 5421, 746, 6641]],
                    ]
                )
            malik = self.texts[
                self.texts.chains.map(lambda ids: any(narrow(self.path.get(s, ()), 6659, 7863) for s in ids))
            ]
            full = malik[malik.kind.isin(["full", "partial"])]
            surviving = sum(6659 in p for cl in self.clusters for p in cl.paths)
            tests = self.comparisons(7863, 6659)
            return (
                K.table(["Form", "Chains", "Mālik", "ʿUbayd Allāh", "Ayyūb", "al-Layth"], rows)
                + "\n\n### Do the other pupil lines resemble Mālik’s?\n\n"
                + "D220 compares each available non-Mālik pupil line with Mālik and alternative branches. "
                + "Only the Ibn ʿUmar material enters. This exploratory test is outside the scholar-claim totals. "
                + "A flag measures resemblance. A negative or missing reading leaves independence open.\n\n"
                + f"Of {len(full)} full or partial versions on the direct Mālik line, "
                + f"{full.copy_of.notna().sum()} have a copy link. The instrument retains {surviving} paths "
                + "containing Mālik after its eligibility checks. Version 3497000 has Mālik in the compiler position."
                + "\n\n"
                + "The post hoc column puts the two Muwaṭṭaʾ recensions (3497000 and 14783100) at Mālik’s node. "
                + "The copies supply no extra witnesses. **A positive flag is impossible here.** Both recensions "
                + "have the same compiler. D220 requires a diagnostic feature to occur under two distinct "
                + "compilers on the source branch. A finite score here means the comparison ran. "
                + "It cannot show that a pupil did or did not borrow from Mālik. "
                + power()
                + "\n\n"
                + K.table(["Pupil of Nāfiʿ", "Chains", "D220", "Versions", "Post hoc", "Versions"], tests)
                + "\n\nMālik’s 84 chains all use فرض and none use أمر. Ten of al-Layth’s 13 use أمر. "
                + "That verb contrast distinguishes the lines. Separately, D220 with the compiler witnesses "
                + "flags none of six readable al-Layth versions or of 89 readable pupil versions overall. "
                + "Sixteen lines cannot flag and four remain unreadable. Neither observation proves independent transmission."
                + "\n\n**What came later.** [The Nāfiʿ file](nafi_file.md) asks the same question with a measure that "
                + "takes the *Muwaṭṭaʾ* itself as Mālik’s wording. It was tuned on this report, where Motzki had "
                + "sorted eleven pupils by hand, and then run on all 51 traditions of Juynboll’s list."
            )
        if self.slug == "trip":
            return K.table(
                ["Companion position", "Chains"],
                [
                    [self.label_for(v), n]
                    for v, n in Counter(p[1] for p in self.path.values() if p[1] > 0).most_common(10)
                ],
            )
        if self.slug == "age":
            return K.table(
                ["Marker", "Chains", "Through Hishām"],
                [
                    [w, len(p), sum(8055 in q for q in p.values())]
                    for w, pat in [("Six", "بنت ست"), ("Seven", "بنت سبع"), ("Dolls", "البنات|اللعب|لعبي")]
                    for p in [subset(pat)]
                ],
            )
        if self.slug == "adul":
            rows = []
            for v in [7272, 7225, 4740, 1898, 4396]:
                samples = [
                    (len(t.cmp_text.split()), min(self.first[s] for s in t.chains if s in self.first))
                    for t in self.texts.itertuples()
                    if t.cmp_text and any(s in self.first and v in self.path[s] for s in t.chains)
                ]
                if len(samples) > 1:
                    med = pd.Series([n for n, y in samples]).median()
                    early = [
                        min((y for n, y in samples if (n <= med) == short), default=None)
                        for short in [True, False]
                    ]
                    rows.append([self.label_for(v), len(samples), med, *early])
            return (
                "Split each carrier’s dated texts at its median word count. A book bound cannot establish priority.\n\n"
                + K.table(["Carrier", "Texts", "Median", "Shorter half AH", "Longer half AH"], rows)
            )
        if self.slug == "syria":
            return (
                "The raw chains for 16317 and 57242 name Yazīd b. Abī Ḥabīb on the same segment "
                "(r8366, r4392, r3131). Only 16317 has the compilation preface. The database calls r8366 "
                "Yazīd b. Suwayd and displays another nickname. The graph preserves a shared segment despite that conflict."
            )
        if self.slug == "fly":
            return "Hadith 30109 names ʿUtba b. Muslim. The name field for r5462 agrees, although the display nickname differs."
        if self.slug == "five":
            return (
                "The source index classifies every record in group 516 as raised. It offers no separate stopped sample for Ay’s contrast.\n\n"
                + K.table(
                    ["Chain endpoint", "Chains"],
                    [[self.label_for(r), n] for r, n in Counter(p[1] for p in self.path.values()).most_common(10)],
                )
            )
        if self.slug in ("iqra", "ifk", "hijra", "hud"):
            return K.table(
                ["Selected route", "Chains"],
                [
                    [name, sum(narrow(p, v, 5594) for p in self.path.values())]
                    for name, v in [("ʿUrwa → al-Zuhrī", 7272), ("ʿUrwa → Hishām", 8055)]
                ],
            )
        if self.slug == "murder":
            return (
                "The Kufan Abū Isḥāq and Medinan al-Zuhrī bundles are distinct. Sīra-only material may be missing.\n\n"
                + K.table(
                    ["Carrier", "Chains", "Direct pupils", "First book AH"],
                    [
                        [
                            self.label_for(v),
                            len(ss),
                            len(self.students(v)),
                            min((self.first[s] for s in ss if s in self.first), default=None),
                        ]
                        for v in (6155, 7272)
                        for ss in [self.chains_through({v})]
                    ],
                )
            )
        return ""


def year(y):
    return int(y) if pd.notna(y) else None


def depth(d):
    return "Bundle and dives" if d["bundle"] and d["dives"] else "Bundle" if d["bundle"] else "Focused comparison"


def render(row, studies):
    r = row
    lines = [
        f"## Catalogue comparison · {r['title']}",
        "",
        (
            f"Of {r['total']} candidate versions, {r['versions']} carry the selected report. "
            f"Their {r['chains']} distinct chains give **{r['top']}** as the leading branching narrator "
            f"({r['through']} chains). The unfiltered pool gives {r['raw_top']}."
        ),
        r["scope"],
        r["link_note"],
        r["filter_note"],
        (
            (
                f"Within the Six Books, {r['six']} chains give {r['six_top']}. "
                if r["six"] != 1
                else "One chain in the Six Books gives no branching hub. "
            )
            + "The wider search adds "
            f"{r['chains'] - r['six']} chains from other books."
        ),
        f"Earliest book bound **{r['first']} AH** · {r['book']}."
        if r["first"]
        else "No dated book in the selection.",
        K.table(["Group", "Candidates", "Kept", "Chains", "Leading branch", "Example", "Kept?"], r["groups"]),
        "### Claims side by side",
        K.table(
            ["Study", "Page", "Claim type", "Scholar’s account", "Comparison", "Measure", "Filtered"],
            [
                a + [f"{state} {detail}".strip()]
                for a, (state, detail) in zip(r["claims"], r["filtered"], strict=True)
            ],
        ),
        r["extra"],
        r["extension"],
        "### Branches and places",
        "Direct pupils of the leading narrator, up to fifteen by chain count. Locations are recorded residences.",
        K.table(["Pupil", "Chains", "Next pupils", "First book AH", "Places"], r["branches"]),
        "### People and critical discussions",
        K.table(["ID", "Display name", "Residence", "Death AH", "Dictionary entries"], r["people"]),
        f"On {len(r['impossible'])} selected links the recorded teacher death precedes the pupil’s birth. "
        + ", ".join(f"r{t} → r{s}" for t, s in r["impossible"]),
        K.table(["Case", "Work", "Citation", "Link", "Recorded preference", "Local versions"], r["critics"])
        if r["critics"]
        else "No linked final ʿilal entry matched a retained version or the report wording.",
        "### Sources and scope",
    ]
    for d in {d["study"]: d for d, c in studies}.values():
        i = d["study"]
        lines.extend(
            [
                f"**{i}** · {d['citation']}",
                d["corpus"],
                f"**{depth(d)}.** {d['depth']}",
                *[s for j, s in r["notes"] if j == i],
            ]
        )
        if d.get("chain_count"):
            lines.append(
                f"Raw difference of {r['chains'] - d['chain_count']:+} chains against the paper’s "
                f"{d['chain_count']} paths. Overlap is unaligned, so the number of additional routes is unknown."
            )
    lines.append("[Scoring rules and cross-case results](replication.md)")
    return "\n\n".join(x.rstrip() for x in lines if x) + "\n"


EXISTING = {"age": "aisha_marital_age", "lie": "man_kadhaba", "intentions": "innama_al_amal"}


def episode_index(slug, title, case, claims):
    """Publish exact selections and coded comparisons without reproducing the study text."""
    return dict(slug=slug, title=title, groups=sorted(case.gs),
                version_ids=sorted(map(int, case.report_vids)), chain_ids=sorted(map(int, case.path)), claims=claims)


def run(study, dest):
    all_cases = episodes()
    selected = {
        k: v for k, v in all_cases.items() if study == "catalogue" or any(d["study"] == study for d, c in v)
    }
    inputs = Inputs({g for v in selected.values() for d, c in v for g in c["groups"]})
    dest.mkdir(exist_ok=True, parents=True)
    cache = paths.ROOT / "out" / "cases"
    cache.mkdir(exist_ok=True, parents=True)
    rows = []
    catalogue = []
    for slug, studies in selected.items():
        episode = Episode(inputs, studies)
        row = episode.analyze()
        claims = [dict(study=a[0], page=a[1], kind=a[2], outcome=a[4], filtered=b[0])
                  for a, b in zip(row["claims"], row["filtered"], strict=True)]
        catalogue.append(episode_index(EXISTING.get(slug, slug), row["title"], episode, claims))
        rows.append(row)
        (cache / f"{slug}.json").write_text(json.dumps(row, ensure_ascii=False, default=str))
        page = dest / (EXISTING.get(slug, slug) + ".md")
        text = render(row, studies)
        if slug in EXISTING:
            base = page if page.exists() else K.REPORTS / page.name
            text = base.read_text().split("\n## Catalogue comparison")[0].rstrip() + "\n\n" + text
        else:
            text = text.replace("## Catalogue comparison · ", "# ", 1)
        page.write_text(text)
        print(slug, row["chains"], row["top"], flush=True)
    if study == "catalogue":
        data_dir = dest / "data"
        data_dir.mkdir(exist_ok=True)
        pd.DataFrame(
            [line for row in rows for line in row["witness_rows"]],
            columns=[
                "case",
                "teacher",
                "compiler",
                "other pupil",
                "chains",
                "D220",
                "registered versions",
                "post hoc",
                "post hoc versions",
            ],
        ).to_csv(data_dir / "compiler_witnesses.csv", index=False)
        catalogue.sort(key=lambda item: {v: k for k, v in EXISTING.items()}.get(item["slug"], item["slug"]))
        for page in ("aisha_marital_age", "man_kadhaba", "innama_al_amal"):
            case = K.Case(json.loads((K.REPORTS / "data" / (page + ".json")).read_text())["study"])
            catalogue.append(episode_index(page, case.st["case"]["title"], case, []))
        (data_dir / "catalogue.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in catalogue))
        studies_by_id = {d["study"]: d for entries in selected.values() for d, _ in entries}
        (dest / "replication.md").write_text(scoreboard(rows, studies_by_id))


def score_tables(rows, studies):
    """One vote per encoded claim. Keep descriptive observations out of agreement denominators."""
    claims = [a for row in rows for a in row["claims"]]
    totals = []
    for kind, label, yes, no in [
        ("hub", "Leading hub", "agree", "different"),
        ("partial", "Partial hub", "agree", "different"),
        ("branch", "Named branch present", "present", "absent"),
        ("independent", "Claimed independent route present", "present", "absent"),
        ("borrowed", "Borrowing flag", "looks_borrowed", "no_sign"),
        ("wording", "Wording marker found", "observed", "unseen"),
        ("date", "Origin date", None, None),
        ("place", "Origin place", None, None),
    ]:
        counts = Counter(a[4] for a in claims if a[2] == kind)
        n = counts[yes] + counts[no]
        after = Counter(
            f[0] for row in rows for a, f in zip(row["claims"], row["filtered"], strict=True) if a[2] == kind
        )
        scored = after[yes] + after[no]
        totals.append(
            [
                label,
                sum(counts.values()),
                f"{counts[yes]}/{n}" if n else "No equivalent test",
                sum(counts.values()) - n,
                f"{after[yes]}/{scored}" if scored else "No equivalent test",
            ]
        )
    levels = []
    for group in ("Bundle and dives", "Bundle", "Focused comparison"):
        names = sorted(i for i, d in studies.items() if depth(d) == group)
        scores = []
        for kind in ("hub", "partial"):
            counts = Counter(a[4] for a in claims if a[0] in names and a[2] == kind)
            n = counts["agree"] + counts["different"]
            scores.append(f"{counts['agree']}/{n}" if n else "—")
        levels.append([group, len(names), *scores, ", ".join(names)])
    index = []
    for row in sorted(rows, key=lambda x: min(g[0] for g in x["groups"])):
        slug = row["slug"]
        link = f"[{row['title']}]({EXISTING.get(slug, slug)}.md)"
        index.append(
            [
                ", ".join(str(g[0]) for g in row["groups"]),
                link,
                ", ".join(row["studies"]),
                row["chains"],
                row["top"],
                row["chains"] - row["six"],
                "—"
                if row["six_top"] == "No branching hub"
                else "Same"
                if row["six_top"] == row["top"]
                else "Changed",
            ]
        )
    return (
        K.table(["Measure", "Claims", "Face value", "Unscored", "Filtered"], totals),
        K.table(["Scope", "Studies", "Hub", "Partial", "Study IDs"], levels),
        K.table(
            ["Groups", "Report", "Study IDs", "Chains", "Leading narrator", "Outside six", "Hub vs six"], index
        ),
    )


def scoreboard(rows, studies):
    totals, levels, index = score_tables(rows, studies)
    text = (K.PROSE.parent / "replication.md.in").read_text()
    comparable = [r for r in rows if r["six_top"] != "No branching hub"]
    changed = sum(r["top"] != r["six_top"] for r in comparable)
    text = text.replace(
        "{{six}}",
        f"Expanding beyond the Six Books changes the leader in {changed} of "
        f"{len(comparable)} cases with a six-book hub. In {len(rows) - len(comparable)} more, "
        "the smaller sample has no branching hub.",
    )
    return text.replace("{{totals}}", totals).replace("{{levels}}", levels).replace("{{index}}", index)
