"""Page-based comparisons. A study selects episodes; each episode always includes all its readers."""

import itertools
import json
import re
from collections import Counter, defaultdict
from functools import cached_property

import pandas as pd
import yaml

from itibar import data, paths
from itibar.cases import borrow as B
from itibar.cases import case as K
from itibar.ilal import replication as R
from itibar.text.normalize import normalize_text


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
        con.execute("SET threads=4")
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
        self.paths = {}
        con.register("catalogue_chains", self.chains)
        for sid, ids, drop in con.sql("""
            select s.sanad_id, list(s.rawi_id order by pos), c.compiler_at_pos0
            from sanad_rawis s join catalogue_chains c using (sanad_id) group by all
        """).fetchall():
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


def hub(paths_by_id):
    """D220 ranking with one vote per chain and no terminal compilers."""
    items = [B.Item("", p[1], s, p, "", 1, 0, False) for s, p in paths_by_id.items() if len(p) > 1]
    return B.branching_hub(items, list(range(len(items))))


def narrow(path, r, teacher=None):
    return r in path if teacher is None else (teacher, r) in itertools.pairwise(path)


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

    def borrowing(self, target, source, teacher=None):
        rows = []
        for cl in self.clusters:
            idx = [i for i, p in enumerate(cl.paths) if narrow(p, target, teacher) and source not in p]
            rows.extend(cl.score(idx, frozenset([source])))
        reads = [B.read_version(x["D_hub"], B.m3()) for x in rows]
        count = len(reads) - reads.count("no_reading")
        return B.read_route(reads), f"{reads.count('looks_borrowed')} flags / {count} readable"

    def measure(self, a):
        kind = a["type"]
        texts = self.texts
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
                reading, detail = self.borrowing(r, source)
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
        results, notes, groups = [], [], []
        for d, c in self.studies:
            for a in c["claims"]:
                state, detail = self.measure(a)
                subject = " → ".join(x for x in (a.get("via"), a.get("name")) if x)
                results.append(
                    [
                        d["study"],
                        a["page"],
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
            tests = [
                [self.label_for(v), n, *self.borrowing(v, 6659, teacher=7863)]
                for v, n in sorted(self.students(7863).items(), key=lambda item: (-item[1], item[0]))
                if v != 6659
            ]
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
                + K.table(["Pupil of Nāfiʿ", "Chains", "Reading", "Versions"], tests)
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
        K.table(["Study", "PDF p.", "Claim type", "Scholar’s account", "Comparison", "Measure"], r["claims"]),
        r["extra"],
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


EXISTING = {"age": "aisha_marital_age", "lie": "man_kadhaba"}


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
    for slug, studies in selected.items():
        row = Episode(inputs, studies).analyze()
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
        totals.append(
            [
                label,
                sum(counts.values()),
                f"{counts[yes]}/{n}" if n else "No equivalent test",
                sum(counts.values()) - n,
                "Unavailable",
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
