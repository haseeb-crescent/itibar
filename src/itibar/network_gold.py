"""The network's gold cases (docs/prompts/network.md §8): `expect: {network: {...}}` in tests/gold/gold.yaml, and
tests/gold/network_routes.csv, which pins the first-written year and join class of every selected route (under the
committed book rule, and under `same_link`). Each bundle was read by hand before any corpus test was run."""

from __future__ import annotations

import csv
from collections.abc import Iterable

import numpy as np

from itibar import data, load, network as N, paths, timeline as T
from itibar.load import Chain

ROUTES = paths.ROOT / "tests" / "gold" / "network_routes.csv"
FIELDS = ["entry", "group_id", "sanad_id", "book_id", "first_written", "cls", "cls_same_link"]
CASES = ["network-innama-outside-umar", "network-talab-al-ilm", "network-man-kadhaba-by-261",
         "network-juynboll-ayyub-dive", "network-cook-la-taktubu"]


def world(corpus, con=None, **kw) -> N.World:
    """A world for single groups (nothing here needs the corpus-wide first-seen years)."""
    tl = T.Timeline.build(corpus, con)
    seen = np.zeros(len(corpus.narrators.death), dtype=np.int32)
    return N.World(corpus, T.oral_corpus(corpus, tl), tl, seen, {}, rule=N.ContinuityRule.load(), **kw)


def select(chains: Iterable[Chain], how: dict) -> list[Chain]:
    """The chains an entry pins: not_companion (ends elsewhere), through [student, teacher] (that link), or all."""
    out = list(chains)
    if how.get("not_companion") is not None:
        out = [c for c in out if c.rawis[-1] != int(how["not_companion"])]
    if how.get("through"):
        s, t = (int(x) for x in how["through"])
        out = [c for c in out if any(a == s and b == t for a, b in zip(c.rawis, c.rawis[1:]))]
    return out


def route_rows(entry: dict, chains: list[Chain], corpus, con=None) -> list[dict]:
    gid = int(entry["group_id"])
    how = entry["expect"]["network"].get("routes")
    if how is None:
        return []
    base = {"unit": "G", "group_id": gid, "companion": -1}
    cls = {}
    for rule in ("report", "same_link"):
        W = world(corpus, con, passage=rule)
        recs = N.prepare(gid, chains, W.corpus, W.tl, rule)
        cls[rule] = {r["sanad_id"]: r["cls"] for r in N.joins(base, gid, recs, W)}
        dates = {r.ch.sanad_id: r.year for r in recs}
    rows = []
    for c in select(chains, how if isinstance(how, dict) else {}):
        y = dates[c.sanad_id]
        first = "undated" if y is None else "first"           # no class: undated, or the report's first year
        rows.append({"entry": entry["id"], "group_id": gid, "sanad_id": c.sanad_id, "book_id": c.book_id,
                     "first_written": "" if y is None else y, "cls": cls["report"].get(c.sanad_id, first),
                     "cls_same_link": cls["same_link"].get(c.sanad_id, first)})
    return sorted(rows, key=lambda r: (r["first_written"] or 9999, r["sanad_id"]))


def pinned(entry_id: str) -> list[dict]:
    if not ROUTES.exists():
        return []
    with open(ROUTES, encoding="utf-8") as f:
        return [{**r, "group_id": int(r["group_id"]), "sanad_id": int(r["sanad_id"]), "book_id": int(r["book_id"]),
                 "first_written": int(r["first_written"]) if r["first_written"] else ""}
                for r in csv.DictReader(f) if r["entry"] == entry_id]


def write_routes(con=None) -> int:
    """Regenerate tests/gold/network_routes.csv (review the diff by hand)."""
    from itibar import gold
    con = con or data.views()
    corpus = load.corpus(con)
    rows = []
    for e in gold.entries():
        if "network" in (e.get("expect") or {}):
            gid = int(e["group_id"])
            rows += route_rows(e, load.chains_by_group(con, [gid]).get(gid, []), corpus, con)
    with open(ROUTES, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def facts(entry: dict, chains: list[Chain], corpus, con=None) -> dict:
    """What an entry's keys assert, computed."""
    gid = int(entry["group_id"])
    W = world(corpus, con)
    recs = N.prepare(gid, chains, W.corpus, W.tl)
    dated = [r for r in recs if r.year is not None]
    exp = entry["expect"]["network"]
    out: dict = {"earliest": min(r.year for r in dated)}

    def upto(t):
        return [r for r in dated if r.year <= t]

    if "companions_first" in exp:
        out["companions_first"] = {}
        for r in sorted((r for r in dated if r.info.connected), key=lambda r: r.year):
            out["companions_first"].setdefault(r.ch.rawis[-1], r.year)
    for trust in ("node", "attested"):
        key = "kappa_by" if trust == "node" else "attested_kappa_by"
        if key in exp:
            out[key] = {}
            for t, want in exp[key].items():
                k = N.kappas(gid, [r.ch for r in upto(int(t))], corpus, trust=trust)
                out[key][t] = {th: k[th][0] for th in want}
    for key, keep in (("links_by", lambda c: True), ("links_by_compatible",
                                                     lambda c: not N.incompatible(c, corpus, W.rule))):
        if key in exp:
            out[key] = {t: N.common_links(gid, [r.oral for r in upto(int(t)) if keep(r.ch)], W.oral)
                        for t in exp[key]}
    if "students_first" in exp:
        s = exp["students_first"]
        mid, top = int(s["of"]), int(s["above"])
        got: dict[int, int] = {}
        for r in sorted(dated, key=lambda r: r.year):
            R = r.ch.rawis
            for p in range(1, len(R) - 1):
                if R[p] == mid and R[p + 1] == top:
                    got.setdefault(R[p - 1], r.year)
        out["students_first"] = got
    if "through" in exp:
        link = tuple(int(x) for x in exp["through"]["link"])       # [student, teacher]
        ends = {int(c) for c in exp["through"]["companions"]}
        sel = [r for r in dated if r.info.connected and r.ch.rawis[-1] in ends]
        out["through"] = {"chains": len(sel),
                          "all_pass": all(link in zip(r.ch.rawis, r.ch.rawis[1:]) for r in sel)}
    return out


def check(entry: dict, con=None, corpus=None, *, scoped_chains=None) -> tuple[list[str], dict]:
    """(failures, observed) for an entry's `network` expectations."""
    con = con or data.views()
    corpus = corpus or load.corpus(con)
    gid, exp = int(entry["group_id"]), entry["expect"]["network"]
    chains = scoped_chains if scoped_chains is not None else load.chains_by_group(con, [gid]).get(gid, [])
    got, F = facts(entry, chains, corpus, con), []
    if got["earliest"] != exp.get("earliest", got["earliest"]):
        F.append(f"earliest {got['earliest']} != {exp['earliest']}")
    for key in ("companions_first", "students_first"):
        want = exp.get(key)
        if want:
            w = {int(k): int(v) for k, v in (want.get("years", want) if key == "students_first" else want).items()}
            miss = {k: (got[key].get(k), v) for k, v in w.items() if got[key].get(k) != v}
            if miss:
                F.append(f"{key} (got, expected): {miss}")
            if key == "companions_first" and set(got[key]) != set(w):
                F.append(f"{key}: companions {sorted(set(got[key]) ^ set(w))} in only one of the two")
    for key in ("kappa_by", "attested_kappa_by", "links_by", "links_by_compatible"):
        if key in exp and got[key] != exp[key]:
            F.append(f"{key}: {got[key]} != {exp[key]}")
    if "through" in exp:
        t = exp["through"]
        if got["through"] != {"chains": t["chains"], "all_pass": True}:
            F.append(f"through: {got['through']}")
    if "routes" in exp:
        rows, want = route_rows(entry, chains, corpus, con), pinned(entry["id"])
        if scoped_chains is not None:
            assigned = {c.sanad_id for c in chains}
            want = [r for r in want if r["sanad_id"] in assigned]
        if rows != want:
            a, b = {tuple(r.values()) for r in rows}, {tuple(r.values()) for r in want}
            F.append(f"routes: {len(rows)} computed, {len(want)} pinned; computed only {sorted(a - b)[:3]}, "
                     f"pinned only {sorted(b - a)[:3]}")
        got["routes"] = len(rows)
    return F, got


def narrative(report) -> list[str]:
    """The report's section 10, from the same facts the tests assert."""
    from itibar import gold
    con, q, name = report.con, report.q, report.name
    corpus = load.corpus(con)
    ent = {e["id"]: e for e in gold.entries()}
    book = report.run.books["name"]
    out: list[str] = []

    def chains(e):
        gid = int(e["group_id"])
        return load.chains_by_group(con, [gid]).get(gid, [])

    def nm(v) -> str:
        return name.get(int(str(v).lstrip("r")), str(v))

    # «إنما الأعمال بالنيات»
    e = ent[CASES[0]]
    f, rows = facts(e, chains(e), corpus, con), pinned(e["id"])
    first = f["companions_first"]
    others = {c: y for c, y in first.items() if c != 5913}
    abu_said = [r for r in rows if r["first_written"] == others[3260]]
    out += ["### «إنما الأعمال بالنيات» (group 319)", "",
            "The report is ʿUmar's. al-Khaṭṭābī: «" + q["khattabi_innama"]["quote"] + "» ("
            + q["khattabi_innama"]["page_label"] + "). Some narrated it from Abū Saʿīd, and of that he says «"
            + q["khattabi_innama_maqlub"]["quote"] + "». Abū Ḥātim called the same route «"
            + q["abu_hatim_innama"]["quote"].split("(")[0].split("؛")[0].strip() + "» (Ibn Abī Ḥātim, *al-ʿIlal*, "
            + q["abu_hatim_innama"]["page_label"] + ").", "",
            f"The report is first attested in {f['earliest']}. The other companions first appear in: "
            + "; ".join(f"{nm(c)} {y}" for c, y in sorted(others.items(), key=lambda x: x[1])) + ". "
            f"The critics disagree about who made the mistake. al-Khalīlī: «{q['khalili_innama']['quote']}» (quoted by "
            f"al-Munāwī, {q['khalili_innama']['page_label']}). al-Khaṭṭābī reports: «{q['khattabi_innama_nuh']['quote']}» "
            f"({q['khattabi_innama_nuh']['page_label']}). **The corpus cannot settle it**: all "
            f"{f['through']['chains']} unbroken chains from Abū Saʿīd pass through both, {nm(7950)} (d. 242) hearing "
            f"from {nm(5184)} (d. 206). The first is in "
            + (book.get(abu_said[0]["book_id"], "?") if abu_said else "?") + ". By the source's uncorrected date "
            "(103), Musnad al-Rabīʿ, which has Ibn ʿAbbās's route, would have been the report's earliest "
            "attestation. Its date here is the arranger's, 570.", "",
            f"κ at `thiqa_up` in the books dated by 405 is {f['kappa_by'][405]['thiqa_up']}, and by 458 it is "
            f"{f['kappa_by'][458]['thiqa_up']}. Counting whole chains (`attested`) it is "
            f"{f['attested_kappa_by'][458]['thiqa_up']}: the second line is the splice in D110. The committed rule "
            "also classes the later copies of Abū Saʿīd's route as handing on the *Muwaṭṭaʾ*, because they pass "
            "through Mālik. `same_link` does not, because the *Muwaṭṭaʾ* has this report from a different teacher. "
            "Both classes are in `network_routes.csv`.", ""]
    # «طلب العلم»
    e = ent[CASES[1]]
    f = facts(e, chains(e), corpus, con)
    out += ["### «طلب العلم فريضة على كل مسلم» (group 392)", "",
            "al-Bayhaqī: «" + q["bayhaqi_talab"]["quote"] + "» (*Shuʿab al-Īmān*, " + q["bayhaqi_talab"]["page_label"] + ").", "",
            f"It is first attested in {f['earliest']} (Anas). Ten more companions follow: "
            + "; ".join(f"{nm(c)} {y}" for c, y in sorted(f["companions_first"].items(), key=lambda x: (x[1], x[0]))
                        if y > f["earliest"]) + ". "
            f"κ for everyone in the books dated by 261, 303, 360, 405 and 458 is "
            + ", ".join(str(f["kappa_by"][t]["all"]) for t in (261, 303, 360, 405, 458)) + ". At `thiqa_up` it is "
            f"{f['kappa_by'][458]['thiqa_up']} by 458. Every one of its lines by then has a narrator below thiqa.", ""]
    # «من كذب علي متعمدا»
    e = ent[CASES[2]]
    f = facts(e, chains(e), corpus, con)
    k, a = f["kappa_by"][261], f["attested_kappa_by"][261]
    out += ["### «من كذب علي متعمدا» (group 1)", "",
            f"In the books dated by 261 alone, κ is **{k['all']}** for everyone and **{k['thiqa_up']}** at thiqa and "
            f"above ({a['thiqa_up']} counting whole chains). al-Suyūṭī's threshold for tawātur is ten.", ""]
    # Juynboll
    e = ent[CASES[3]]
    f = facts(e, chains(e), corpus, con)
    years = f["students_first"]
    hz = years[2491]
    earlier = sorted(((y, s) for s, y in years.items() if y < hz))
    out += ["### A dive Juynboll discusses: zakāt al-fiṭr (group 44)", "",
            "Juynboll reads the strand Nāfiʿ → Ayyūb → Ḥammād b. Zayd as \"probably Ḥammād ibn Zayd's work\", a dive "
            "that bypasses Mālik (*Der Islam* 70 (1993), 230–231, read here through Motzki, \"Whither Ḥadīth "
            "Studies?\", 78). Motzki answers that this is \"improbable to say the least\": three collectors with other students of Ayyūb would "
            "each have had to replace Ḥammād with their own source (78–80).", "",
            f"In the corpus, Ayyūb's transmission from Nāfiʿ first reaches writing through {nm(2491)} in {hz}. Students "
            "of his first recorded earlier: " + ", ".join(f"{nm(s)} ({y})" for y, s in earlier) + ". These dates agree with Motzki's "
            "list, and they say when each route was first written, not who first told it. In the group unit these "
            "chains are not dives by this report's definition: they pass through Nāfiʿ, who is one of the "
            "common links of the books dated by 261.", ""]
    # Cook
    e = ent[CASES[4]]
    f = facts(e, chains(e), corpus, con)
    out += ["### A tradition Cook discusses: «لا تكتبوا عني» (group 1855)", "",
            "Cook (\"The Opponents of the Writing of Tradition in Early Islam\", *Arabica* 44 (1997), §§14–17) sets "
            "out its upper chain, Abū Saʿīd – ʿAṭāʾ b. Yasār – Zayd b. Aslam. Nearly always the next man down "
            "is Hammām b. Yaḥyā. Those who date by Schacht's method, he says, can spot the common link as Hammām. "
            "Schoeler uses that method too, but treats this tradition as one of three variants of a single one, and "
            "so finds Zayd b. Aslam. Cook doubts the method and calls dating by it \"pretty speculative\" (§§16–17).", "",
            "The network gives both answers, depending on the books. In the books dated by 303, 360 and 405 the "
            "common link is "
            + ", ".join(nm(v) for v in f["links_by"][303]) + ". In those dated by 458 it is "
            + ", ".join(nm(v) for v in f["links_by"][458]) + ". The move is the work of one chain in al-Bayhaqī's "
            "*Madkhal*: ʿAffān b. Muslim (d. 220) is made to hear directly from Zayd b. Aslam (d. 136). The "
            "continuity rule marks that link as impossible, probably because a name was dropped. Without such "
            "chains it is still "
            + ", ".join(nm(v) for v in f["links_by_compatible"][458])
            + ". A single dropped name is enough to move a common link, which is why the `compatible` variant exists.", ""]
    return out


if __name__ == "__main__":
    print(write_routes(), "routes ->", ROUTES)
