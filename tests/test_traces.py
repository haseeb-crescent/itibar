"""The two traces (reports/invisible_traces.md): how a name is taken apart, whether names from a later time are found, the
forecast and the count, what counts as another road, the critics' words, and that the page says what the results say."""

import csv
import re

import numpy as np
import pandas as pd
import pytest

from itibar import paths
from itibar.traces import base, critics, lone, look, names, people, report, sayings, score


def test_halves_are_fixed_and_near_even():
    assert [base.seen(i) for i in range(1, 9)] == [base.seen(i) for i in range(1, 9)]
    assert .47 < np.mean([base.seen(i) for i in range(4000)]) < .53


def test_a_line_of_descent_is_taken_apart():
    assert people.parts("عبد الله بن الحارث بن أبي ربيعة")[:2] == ["عبد الله", "حارث"]
    assert people.parts("عبد الله بن الحارث بن أبي ربيعة")[2] is None      # a kunya is no name
    assert people.parts("")[0] is None
    towns = re.compile("كوف|مدني")
    assert people.tribe("الكوفي، النخعي", towns) == "النخعي" and people.tribe("الكوفي", towns) is None
    r = {"kufa": re.compile("كوف"), "medina": re.compile("مدني|المدين")}
    assert people.region("المدينة، الكوفة", "الكوفي", r) == "medina" and people.region(None, "الكوفي", r) == "kufa"


def men(n: int, year: float, rng, spread: float = 0) -> pd.DataFrame:
    """Men whose names drift: the later the year, the likelier «new», and forty steady names beside it."""
    y = year + rng.uniform(-spread, spread, n)
    new = rng.random(n) < np.clip((y - 50) / 250, 0, 1)
    own = np.where(new, "new", np.char.add("old", rng.integers(0, 40, n).astype(str)))
    return pd.DataFrame({"own": own, "father": own[rng.permutation(n)], "grandfather": None, "year": y})


def test_names_from_a_later_time_are_found_in_a_mixture():
    rng = np.random.default_rng(0)
    known = pd.concat([men(4000, 170, rng, 120)], ignore_index=True)
    pools = names.Pools(known, ["own"])
    for true in (0, .3, 1):
        group = pd.concat([men(int(4000 * (1 - true)), 90, rng), men(int(4000 * true), 220, rng)], ignore_index=True)
        L = pools.loglik(group)
        assert abs(names.share(names.ratio(L, np.full(len(group), 90.), 220)) - true) < .12
    L = pools.loglik(men(4000, 90, rng))
    assert abs(names.shift(L, np.full(4000, 90.))) <= 15


def test_known_men_are_not_judged_by_their_own_names():
    known = men(400, 150, np.random.default_rng(1), 100)
    known.loc[:39, "own"] = "one_family"                                    # forty men of one year
    known.loc[:39, "year"] = 100.
    own, crossed = names.Pools(known, ["own"]).loglik(known), names.cross_fitted(known, 8, ["own"])
    i = int(np.argmin(np.abs(names.grid() - 100)))
    assert own.shape == crossed.shape and crossed[:40, i].mean() < own[:40, i].mean()


def test_the_forecast_by_hand():
    assert float(sayings.forecast(10, 4, 3)) == pytest.approx(1 - .4 * 36 / 42)
    assert float(sayings.forecast(10, 0, 3)) == 1


def test_a_chain_goes_by_its_weakest_man_and_a_gap_is_no_liar():
    level = {1: 1, 2: 3, 3: 5, 4: 7, 5: 11}
    gap = min(base.BREAKS)
    assert [sayings.band_of(m, level) for m in ((2, 1), (3, 1), (4, 1), (5, 1), (99, 1), (gap, 1), (5, gap, 1), ())] == \
        ["trusted", "accepted", "weak", "rejected", "weak", "broken", "rejected", "broken"]


def stock(burst: float = 0, seed: int = 0) -> pd.DataFrame:
    """Sixty compilers drawing on one stock of sayings; from 261 to 320 a share of each book is made up."""
    rng, rows = np.random.default_rng(seed), []
    for c in range(60):
        y = 180 + 4 * c
        n = 120
        made = int(n * burst) if 261 < y <= 321 else 0
        rows += [(c, f"s{q}", y) for q in np.unique((3000 * rng.random(n - made) ** 2).astype(int))]
        rows += [(c, f"made{c}-{i}", y) for i in range(made)]
    return pd.DataFrame(rows, columns=["compiler", "saying", "year"]).assign(band="trusted")


def test_a_burst_of_new_sayings_is_noticed_and_a_steady_stock_is_not():
    calm, wave = (sayings.by_band(stock(b), ["trusted"], shuffles=60, after=[261])["trusted"][0] for b in (0, .3))
    assert .02 < calm["below"] < .975 and wave["below"] >= .975
    assert wave["count"] < wave["forecast"] and wave["next"] >= calm["next"]


def test_a_steady_inventor_is_never_noticed(monkeypatch):
    c = sayings.cfg()
    monkeypatch.setattr(sayings, "cfg", lambda: {**c, "plant": {"shares": [.3, .6], "rising_from": 150, "worlds": 12}})
    r = {x["how"]: x["least"] for x in sayings.planted(stock(), "trusted", after=[261])}
    assert r["steady"] is None and r["burst"] is not None


def record() -> sayings.Record:
    """Two lone sayings of compiler 100 by 200. Compiler 200 has the first by a road of his own, and the second through the
    same man 2; only the companion 1 is shared."""
    e = pd.DataFrame({"sanad_id": [1, 2, 3, 4], "saying": ["a", "b", "a", "b"], "theme": [1, 2, 1, 2],
                      "compiler": [100, 100, 200, 200], "year": [200., 200., 260., 260.], "band": ["trusted"] * 4})
    return sayings.Record(None, e, {1: (2, 1), 2: (2, 1), 3: (3, 1), 4: (4, 2, 1)}, {1: 1, 2: 2, 3: 2, 4: 2})


def test_another_road_shares_nobody_but_the_companion():
    d = lone.table(record(), 211).set_index("saying")
    assert d["again"].tolist() == [True, True] and d["found"].to_dict() == {"a": True, "b": False}
    assert d.loc["a", "men"] == (2,)


def test_a_compiler_who_already_wrote_is_not_a_new_witness():
    r = record()
    r.e.loc[2, "compiler"] = 100
    assert not lone.table(r, 211).set_index("saying").loc["a", "found"]


@pytest.mark.parametrize("words, says", [
    ("ثقة", "praise"), ("ليس بثقة", "fault"), ("ليس بقوي", "fault"), ("ليس بالقوي", "fault"), ("منكر الحديث", "odd"), ("لا يتابع عليه", "odd"),
    ("مجهول", "unknown"), ("متكلم", "other"), ("متروك الحديث", "fault"), ("صدوق", "praise"), ("حدث عنه علي بن صالح", "other")])
def test_what_a_critic_says(words, says):
    assert critics.verdict(words, critics.rules()) == says


def test_men_are_rated_only_by_critics_who_had_died():
    q = pd.DataFrame({"man": [1, 1, 1, 2], "died": [200., 230., 300., 230.], "says": ["praise", "praise", "fault", "odd"]})
    assert critics.ratings(q, 241) == {1: "praised"}
    assert critics.ratings(q, 241, drop_odd=False) == {1: "praised", 2: "faulted"}


def test_the_second_look_knows_an_old_report_in_new_clothes(monkeypatch):
    t = pd.Series({1: "من غشنا فليس منا والمكر والخداع في النار", 2: "لا تبيعوا الذهب بالذهب إلا مثلا بمثل",
                   3: "من غشنا فليس منا والمكر والخديعة في النار", 4: "صوموا لرؤيته وأفطروا لرؤيته فإن غم عليكم فأكملوا",
                   5: "كلمة أخرى تماما لا تشبه شيئا مما سبق ذكره"})
    monkeypatch.setattr(look, "texts", lambda con, ids: t[t.index.isin(list(ids))])
    monkeypatch.setattr(base, "cfg", lambda part: {"common": 1.0, "same": .5, "other": .6})
    e = pd.DataFrame({"sanad_id": [1, 2, 3, 4, 5], "theme": [1, 2, 3, 2, 9], "companion": [7, 7, 7, 7, 7],
                      "year": [200, 200, 320, 320, 320]}).assign(report=lambda d: d["theme"].astype(str) + "-7")
    d = look.kind(e[e["year"] == 320].reset_index(drop=True), e, con=object())
    assert d["kind"].tolist() == [look.KINDS[0], look.KINDS[1], look.KINDS[4]]


# --- the fixture corpus, and the committed page ---

def test_the_record_and_the_lists_run_on_the_fixture():
    f = paths.OUT_DIR / "network_units" / "chains.parquet"
    if not f.exists():
        pytest.skip("needs network_units")
    whole, a, b = (sayings.record(h) for h in (None, "A", "B"))
    assert len(whole.e) == len(a.e) + len(b.e) and not set(a.e["saying"]) & set(b.e["saying"])
    assert set(whole.e["band"]) <= set(sayings.BANDS) and whole.e["sanad_id"].is_unique
    # the compiler does not stand among his own chain's men; the source names him twice in a few chains
    assert np.mean([whole.men[s][:1] == (c,) for s, c in zip(whole.e["sanad_id"], whole.e["compiler"])]) < .001
    x = sayings.by_band(whole.e, ["trusted", "weak"], shuffles=20)
    assert all(0 <= r["count"] <= 1 and 0 <= r["forecast"] <= 1 for v in x.values() for r in v)


def test_the_page_says_what_the_results_say():
    report.main(check=True)


def test_the_lists_are_as_long_as_the_page_says():
    r = report.stored()["lists"]["lists"]
    for f, n in (("late_names.csv", r["late_men"]), ("new_sayings.csv", r["new"]["new"])):
        with open(report.DATA / f, encoding="utf-8") as h:
            assert sum(1 for _ in csv.DictReader(h)) == n
    assert r["A"]["new"] + r["B"]["new"] == r["new"]["new"]
    assert sum(r["new"][k] for k in look.KINDS) == r["new"]["new"]


def test_the_scoreboard_is_the_predictions_and_nothing_else():
    r = report.stored()
    rows = score.score(r["untouched"]["names"], r["seen"]["invented"], r["B"]["sayings"], r["untouched"]["together"])
    page = (paths.REPORTS_DIR / "invisible_traces_predictions.md").read_text(encoding="utf-8")
    assert all(re.search(rf"\b{x['id']}\b", page) for x in rows) and len({x["id"] for x in rows}) == len(rows) == 16
    assert set(re.findall(r"\b([NGLBT]\d)(?:\. | is not split)", page)) == {x["id"] for x in rows}


def test_men_called_invented_have_a_page_and_a_year():
    with open(paths.ROOT / "labels" / "traces" / "invented_men.csv", encoding="utf-8") as h:
        rows = list(csv.DictReader(h))
    assert {x["set"] for x in rows} == {"invented", "slip", "long_lived"}
    assert all(re.fullmatch(r"\d+/\d+", x["page"]) and x["words"] for x in rows)


def test_the_made_up_and_the_long_lived_are_counted_apart():
    r = report.stored()["seen"]["invented"]
    few, tested = r["few"], r["tested"]
    for s in ("invented", "long_lived"):
        x = [m for m in tested if m["set"] == s]
        assert (len(x), sum(m["times"] > 1 for m in x)) == (few[s]["men"], few[s]["later"])
    assert all(few["invented"][k] + few["long_lived"][k] == few["both"][k] for k in ("men", "later"))
    assert few["invented"]["excess"]["high"] < .5                           # N6 would not be met on them alone


def test_every_label_names_its_model_and_the_page_names_none():
    for f in ("invented_men.csv", "sayf_men.csv", "new_sayings_read.csv"):
        with open(paths.ROOT / "labels" / "traces" / f, encoding="utf-8") as h:
            assert all(x["model"].startswith("claude-") for x in csv.DictReader(h)), f
    assert not re.search(r"claude|opus|haiku|sonnet|gpt", report.OUT.read_text(encoding="utf-8"), re.I)
