"""The odds table: for each rule scholars use on single hadith, how often it is right, and under what conditions.

One row per rule and condition. `rate` is how often `meaning` holds; `against` is how often it holds in the comparison
that `against_meaning` names. `ratio` is what a single case needs: how many times likelier the sign is where the claim is
true than where it is not. For the rows with a comparison it is rate over against. For a citation's own signs it is the
sign's share among citations that check out over its share among those that do not. Both halves are printed beside the
whole."""

from __future__ import annotations

import csv
from pathlib import Path

from itibar.answer_key import reach

FIELDS = ["id", "question", "rule", "condition", "meaning", "n", "sayings", "rate", "low", "high", "half_a", "half_b",
          "against", "against_low", "against_high", "against_meaning", "ratio"]
BANDS = {"trusted": "weakest man between: trusted", "saduq": "weakest man between: ṣadūq",
         "weak": "weakest man between: weak or unknown", "abandoned": "weakest man between: abandoned or accused"}
RULES = {"juynboll": "Juynboll's common link", "juynboll_strict": "Juynboll's stricter common link",
         "itibar": "our first split", "strands": "the earlier link, single strands counted (Motzki)"}
BOOKS = {"juynboll_sources": "from his books", "all": "from every later book"}


def rows(r: dict[str, dict]) -> list[dict]:
    """`r`: {"A"|"B"|"both": {"citations": ..., "words": ..., ...}}."""
    out = []

    def add(pid, question, rule, condition, meaning, f, g=None, against_meaning="", sign=False):
        x, y = f(r["both"]), g(r["both"]) if g else None
        if x is None or not x.get("n"):
            return
        ratio = round(x["rate"] / y["rate"], 2) if y and y.get("rate") else None
        if sign and 0 < x["rate"] < 1:
            p = r["both"]["citations"]["pooled"]["rate"]
            ratio = round(x["rate"] / (1 - x["rate"]) * (1 - p) / p, 2)
        out.append({"id": pid, "question": question, "rule": rule, "condition": condition, "meaning": meaning,
                    "n": x["n"], "sayings": x.get("sayings"), "rate": x["rate"], "low": x["low"], "high": x["high"],
                    "half_a": f(r["A"]).get("rate"), "half_b": f(r["B"]).get("rate"),
                    "against": y and y.get("rate"), "against_low": y and y.get("low"), "against_high": y and y.get("high"),
                    "against_meaning": against_meaning if y else "", "ratio": ratio})
    ok, fp = "the author's book has the saying from the same teacher", "chains of fellow pupils of the same teachers"

    def pupils(x, which="matched"):
        return {"rate": x["citations"]["fellow_pupils"][which]["pooled"], "low": None, "high": None}
    cite = "a later chain can be trusted when it names an earlier author"
    add("cite.all", 1, cite, "all", ok, lambda x: x["citations"]["pooled"], pupils, fp)
    add("cite.all_by_saying", 1, cite, "all; each saying counted once, not each chain", ok,
        lambda x: x["citations"]["pooled_by_saying"])
    add("cite.theme", 1, cite, "same theme and teacher is enough", "the book has the theme from the same teacher",
        lambda x: x["citations"]["theme_same_teacher"])
    add("cite.no_transmitters", 1, cite, "not through a man who handed down the book", ok,
        lambda x: x["citations"]["without_transmitters"], lambda x: pupils(x, "matched_without_transmitters"), fp)
    for k, v in BANDS.items():
        add(f"cite.band.{k}", 1, "a chain is as good as its weakest man", v, ok,
            lambda x, k=k: x["citations"]["by"]["band"][k], sign=True)
    for k in ("1", "2", "3+"):
        add(f"cite.students.{k}", 1, "a saying told by several students is safer than a lone report",
            f"{k} student{'s' if k != '1' else ''} of the author {'have' if k != '1' else 'has'} it", ok,
            lambda x, k=k: x["citations"]["by"]["students"][k], sign=True)
        for b, v in BANDS.items():
            add(f"cite.students.{k}.{b}", 1, "several students make up for a weak chain",
                f"{k} student{'s' if k != '1' else ''}; {v}", ok,
                lambda x, k=k, b=b: x["citations"]["by_students_and_band"][f"{k}|{b}"], sign=True)
    for k in ("through", "around"):
        add(f"cite.common_link.{k}", 1, "a chain that goes around the common link was made up later",
            f"{k} Juynboll's common link", ok, lambda x, k=k: x["citations"]["by"]["place"][k], sign=True)
        add(f"cite.first_split.{k}", 1, "a chain that goes around the common link was made up later",
            f"{k} our first split", ok, lambda x, k=k: x["citations"]["by"]["place_first_split"][k], sign=True)
    for k in ("to 261", "262-360", "after 360"):
        add(f"cite.age.{k.replace(' ', '_')}", 1, "chains in later books are less to be trusted", f"later book, {k} AH", ok,
            lambda x, k=k: x["citations"]["by"]["age"][k], sign=True)
    for k, v in (("checks_if_rejected", "a critic rejected this chain"), ("checks_if_not", "no critic is known to have")):
        add(f"cite.critic.{k}", 1, "a chain a critic rejected is not from the man it names", v, ok,
            lambda x, k=k: x["citations"]["failures"][k], sign=True)
    alone = "a report that only one student tells from an author is his"
    for who, name in (("malik", "Mālik"), ("the_other_seven", "the other seven authors")):
        for k, v in (("all", ""), ("trusted_only", "; only trusted men between"),
                     ("weak_or_abandoned", "; a weak or abandoned man between")):
            add(f"lone.{who}.{k}", 1, alone, name + v + "; by saying", "the author's book has the saying from the same teacher",
                lambda x, who=who, k=k: x["citations"]["lone_sayings"][who][k])
    famous = lambda x: x["citations"]["well_worn"]["without_oddity_books"]["top_by_band_fail"]  # noqa: E731
    checked = lambda x: x["citations"]["well_worn"]["where_it_checks_out"]  # noqa: E731
    for k in ("trusted", "weak", "abandoned"):
        add(f"well_worn.{k}", 1, "a slip falls onto the well-worn chain", f"Mālik; one student; {BANDS[k]}",
            "a saying that is not in his book sits on one of his three best-known routes",
            lambda x, k=k: famous(x)[k], lambda x, k=k: checked(x)[k], "the same men's sayings that are in his book")
    for k in ("1", "2", "3+"):
        add(f"words.rebuilt.{k}", 2, "the author's wording can be rebuilt from later versions",
            f"{k} student{'s' if k != '1' else ''}", "the rebuilt text shares at least 85% of its words with the book",
            lambda x, k=k: x["words"]["rebuilt"]["all"]["near"][k],
            lambda x, k=k: x["words"]["rebuilt"]["fellow_pupils"]["near"][k], "rebuilt from fellow pupils' versions")
    for i, c in enumerate(r["both"]["words"]["curve"]):
        if c["difference"] in (0.1, 0.2, 0.3, 0.4, 0.5, 0.7):
            pick = lambda x, i=i, k="separate": {**x["words"]["curve"][i], "rate": x["words"]["curve"][i][k],  # noqa: E731
                                                 "n": 1, "low": None, "high": None}
            add(f"words.differ.{c['difference']}", 2, "the wording differs, so they heard it separately",
                f"at least {round(c['difference'] * 100)}% of the words differ",
                "two fellow pupils' own books differ this much", pick, lambda x, i=i, p=pick: p(x, i, "same_book"),
                "two versions from the same book differ this much")
            out[-1]["n"] = r["both"]["words"]["distance"]["separate_books"]["pairs"]
            out[-1]["sayings"] = r["both"]["words"]["distance"]["separate_books"]["sayings"]
    for books in BOOKS:
        for rule, name in RULES.items():
            key = f"{books}/{rule}/in_six"
            d = lambda x, key=key: x["dating"]["180"][key]  # noqa: E731
            base = f"dating.{rule}.{books}"
            add(f"{base}.silent", 3, name, BOOKS[books], "names nobody for a saying already in a book of 180 AH",
                lambda x, d=d: d(x)["silent"])
            add(f"{base}.right", 3, name, BOOKS[books] + "; where it names a man",
                "he died no later than the author of a book that has the saying", lambda x, d=d: d(x)["right_where_named"])
            add(f"{base}.right_below", 3, name, BOOKS[books] + "; where it names a man below the companion",
                "he died no later than the author of a book that has the saying",
                lambda x, d=d: d(x)["right_where_below_companion"])
            for size in r["both"]["dating"]["180"][key]["by_chains"]:
                add(f"{base}.silent.{size}", 3, name, f"{BOOKS[books]}; {size} chain{'s' if size != '1' else ''}",
                    "names nobody for a saying already in a book of 180 AH",
                    lambda x, d=d, size=size: d(x)["by_chains"].get(size, {}).get("silent", {}))
    for rule, name in RULES.items():
        s = lambda x, rule=rule: x["dating"]["silence_as_evidence"][rule]  # noqa: E731
        add(f"silence.{rule}", 3, "where the rule names nobody, the saying is late", f"{name}, from his books",
            "names nobody for a saying in no book up to 180 AH", lambda x, s=s: s(x)["in_none"],
            lambda x, s=s: s(x)["in_an_early_book"], "names nobody for a saying already in a book of 180 AH")
        for size in ("3-4", "5-9", "10-19", "20+"):
            add(f"silence.{rule}.{size}", 3, "where the rule names nobody, the saying is late",
                f"{name}, from his books; {size} chains", "names nobody for a saying in no book up to 180 AH",
                lambda x, s=s, size=size: s(x)["by_chains"][size]["in_none"],
                lambda x, s=s, size=size: s(x)["by_chains"][size]["in_an_early_book"],
                "names nobody for a saying already in a book of 180 AH")
    add("borrow.flag", 4, "a version that reads like another man's was taken from him", "all",
        "the measure flags a version that did come through him", lambda x: x["borrowing"]["flagged"]["real_borrowings"],
        lambda x: x["borrowing"]["flagged"]["fellow_pupils"], "it flags a fellow pupil's own book")
    for k in ("1-2", "3-9", "10+"):
        add(f"borrow.flag.{k}", 4, "a version that reads like another man's was taken from him",
            f"{k} versions told from the man", "the measure flags a version that did come through him",
            lambda x, k=k: x["borrowing"]["by_hub_versions"][k]["real_borrowings"],
            lambda x, k=k: x["borrowing"]["by_hub_versions"][k]["fellow_pupils"], "it flags a fellow pupil's own book")
    _part_2(r, add)
    return out


WHERE = {"either": "Maʿmar or Ibn Jurayj, in ʿAbd al-Razzāq's books", "mamar": "Maʿmar, in ʿAbd al-Razzāq's books",
         "ibn_jurayj": "Ibn Jurayj, in ʿAbd al-Razzāq's books", "both": "both Maʿmar and Ibn Jurayj, in ʿAbd al-Razzāq's books",
         "any_pupil": "any other student, in a book up to 211 AH", "two_pupils": "two or more others, in books up to 211 AH",
         "other_early": "any other student, in a book up to 211 AH, without ʿAbd al-Razzāq",
         "other_books": "Maʿmar or Ibn Jurayj, in a book of any age, without ʿAbd al-Razzāq"}
TAUGHT = {"zuhri": "al-Zuhrī", "nafi": "Nāfiʿ"}


def _part_2(r: dict, add) -> None:
    """How far back the key reaches, full marks and lone strands (D284)."""
    v = lambda x: {**x, "rate": x["value"], "n": x.get("n", x.get("n_far"))}  # noqa: E731
    base = "the same for Mālik's reports on themes he does not have from him"
    for t, name in TAUGHT.items():
        for scope in reach.SCOPES[t]:
            for level in ("saying", "theme"):
                x = lambda r, t=t, scope=scope, level=level: r["reach"][t][scope][level]  # noqa: E731
                add(f"reach.{t}.{scope}.{level}", 6, f"what Mālik tells from {name}, his other students have from him too",
                    WHERE[scope], f"a {level} Mālik has from {name} is there from him",
                    lambda r, x=x: x(r)["his"], lambda r, x=x: x(r)["baseline"], base)
    # two men who each made it up would often agree too, since the companion nearly settles the name (D287)
    another = "another of al-Zuhrī's reports from the same companion, in "
    two, several = "Maʿmar and Ibn Jurayj, with Mālik", "only companions for whom al-Zuhrī had three or more, none in half"
    for pid, c, pool, k, where in (("", two, "any_book", "all", "any book"),
                                   (".several_sources", f"{two}; {several}", "any_book", "open", "any book"),
                                   (".chance_from_malik", two, "malik", "all", "Mālik's book"),
                                   (".chance_from_abd_al_razzaq", two, "collector", "all", "ʿAbd al-Razzāq's books")):
        x = lambda r, pool=pool, k=k: r["reach"]["informant"]["by_companion"][pool][k]  # noqa: E731
        add(f"reach.informant{pid}", 6, "students who share a report name the same source for it", c,
            "they name the same man before al-Zuhrī", lambda r, x=x: x(r)["same"], lambda r, x=x: x(r)["chance"],
            another + where)
    alone = "ʿAbd al-Razzāq wrote the parallels himself"
    add("reach.elsewhere.saying", 6, alone, "sayings Mālik shares with Maʿmar or Ibn Jurayj",
        "the saying also reaches us from one of the two through somebody else", lambda r: r["reach"]["elsewhere"]["by_saying"])
    add("reach.elsewhere.any_road", 6, alone, "sayings Mālik shares with Maʿmar or Ibn Jurayj",
        "the same, or another student of al-Zuhrī has it in a book up to 211 AH without ʿAbd al-Razzāq",
        lambda r: r["reach"]["elsewhere"]["any_road_around_him"])
    for k, c in (("any_book", "in any book"), ("two_others", "through two or more others"), ("trusted_men", "by trusted men only")):
        add(f"reach.elsewhere.{k}", 6, alone, f"each saying and man; {c}",
            "a saying Mālik shares also reaches us from that man through somebody else",
            lambda r, k=k: r["reach"]["elsewhere"][k]["shared"], lambda r, k=k: r["reach"]["elsewhere"][k]["malik_lacks"],
            "the same for what ʿAbd al-Razzāq has from him and Mālik lacks")
    add("reach.leaning", 6, alone, "where the man's text also comes through others",
        "ʿAbd al-Razzāq's text is nearer to Mālik's than theirs is", lambda r: v(r["reach"]["leaning"]["collector_is_nearer"]))
    pupils = lambda r: r["borrowing"]["flagged"]["fellow_pupils"]  # noqa: E731
    for k, c in (("collector", "Maʿmar's and Ibn Jurayj's versions in ʿAbd al-Razzāq's books"),
                 ("nafi_early_books", "versions of Nāfiʿ's other students in books up to 211 AH")):
        add(f"reach.reads_like_malik.{k}", 6, "a version that reads like another man's was taken from him", c,
            "the measure flags the version as taken from Mālik", lambda r, k=k: r["reach"]["reads_like_malik"][k], pupils,
            "it flags a fellow pupil's own book")
    for k, c in (("with_malik", "al-Zuhrī's sayings, Mālik against Maʿmar and Ibn Jurayj"),
                 ("nafi", "Nāfiʿ's sayings, Mālik against his other students")):
        add(f"reach.words.{k}", 6, "the wording differs, so they heard it separately", c,
            "their two versions differ more than two versions of one book do", lambda r, k=k: v(r["reach"]["words"]["against_one_book"][k]))
    for k, c in (("by_theme", "by theme"), ("by_saying", "by saying")):
        add(f"reach.motzki.{k}", 6, "Motzki's count for al-Zuhrī (85%)", f"reports about the Prophet in Yaḥyā's edition, {c}",
            "a report from al-Zuhrī has a parallel from Maʿmar or Ibn Jurayj", lambda r, k=k: r["reach"]["motzki"][k])
    for k, c in (("prophet", "reports about the Prophet"), ("others", "reports about companions and later men")):
        add(f"reach.motzki.by_word.{k}", 6, "Motzki's count for al-Zuhrī (85%)", f"{c} in Yaḥyā's edition, by shared words",
            "a report from al-Zuhrī has a parallel from Maʿmar or Ibn Jurayj",
            lambda r, k=k: r["reach"]["motzki"]["by_word"][f"{k}_his"],
            lambda r, k=k: r["reach"]["motzki"]["by_word"][f"{k}_baseline"], "Mālik's reports from other men")
    for a, x in r["both"]["marks"].items():
        if x["full"]:
            rule = "what a perfect record would score"
            add(f"marks.{a}", 1, rule, f"{a}; each of his {x['books']} books hidden in turn",
                "a saying of the hidden book is in the rest, from the same teacher", lambda r, a=a: r["marks"][a]["full"])
            add(f"marks.{a}.as_cited", 1, rule, f"{a}; each saying weighed by how often later books cite it",
                "a saying of the hidden book is in the rest, from the same teacher", lambda r, a=a: r["marks"][a]["as_cited"])
            add(f"marks.{a}.score_by_saying", 1, rule, f"{a}; his score with each saying counted once",
                "the author's book has the saying from the same teacher", lambda r, a=a: r["marks"][a]["score_by_saying"])
            for b in x["by_book"]:
                add(f"marks.{a}.book_{b}", 1, rule, f"{a}; book {b} hidden",
                    "a saying of the hidden book is in the rest, from the same teacher",
                    lambda r, a=a, b=b: r["marks"][a]["by_book"][b])
    for books, c in (("juynboll_sources", "in the books Juynboll used"), ("all", "in every later book")):
        x = lambda r, books=books: r["strands"][books]  # noqa: E731
        # as for a citation's other signs, a ratio above 1 speaks for the line and one below 1 against it
        lone = "a lone strand, where every man has one student"
        add(f"strands.{books}.lone", 7, lone, f"lines {c}", "the line is a lone strand, where the author's "
            "book has the saying", lambda r, x=x: x(r)["in_the_book"], lambda r, x=x: x(r)["not_in_the_book"],
            "the same, where his book lacks the saying")
        add(f"strands.{books}.checks_if_lone", 7, lone, f"lone strands {c}", "the author's book has the saying from the same "
            "teacher", lambda r, x=x: x(r)["checks_if_lone"], lambda r, x=x: x(r)["checks_if_not"], "lines that are not lone")
        add(f"strands.{books}.nothing_but_lone", 7, lone, f"sayings known to be in the author's book, {c}",
            "every line of the saying is a lone strand", lambda r, x=x: x(r)["nothing_but_lone"])
    add("strands.crossed", 7, "a lone strand, where every man has one student", "lone in the books Juynboll used, and known to carry a "
        "saying of the author's book", "it is no longer lone once every later book is opened",
        lambda r: r["strands"]["crossed_when_every_book_is_opened"])


def write(rs: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        c = csv.DictWriter(f, FIELDS, lineterminator="\n")
        c.writeheader()
        c.writerows(rs)
