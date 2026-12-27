"""Do the names of unknown men belong to the time their place in the chain calls for?

Known men are the yardstick twice over. Those of the seen half teach how common each name was. And known men are put through
the same test as the unknown ones, as if one chain were all we had, because the method has leanings of its own: only the
difference between the two is read. Intervals draw one chain per man and resample the men."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base, names, people

EARLY, MIDDLE, OPEN = (60, 115), (90, 165), (60, 165)


class Sample:
    """The men of one half with their names judged year by year, and the chains their places come from."""

    def __init__(self, half: str, con=None):
        con = con or data.views()
        con.execute(f"SET threads={base.THREADS}")
        p = people.table(con)
        self.people, self.half = p, half
        self.chains = people.places(people.neighbours(con, p), p)
        usable = ~p["woman"] & (p["own"].notna() | p["father"].notna())
        teach = p[usable & p["seen"] & p["kind"].eq("known") & p["year"].notna()]
        mine = p[usable & (p["seen"] == (half == "seen")) & p["kind"].isin(["known", "unknown"])]
        k, u = mine[mine["kind"] == "known"], mine[mine["kind"] == "unknown"]
        self.pools, self.teach = names.Pools(teach), teach
        self.men = pd.concat([k, u])
        self.fields = {"all": None, "own": ("own",), "father": ("father",), "grandfather": ("grandfather",)}
        self.L = {}
        for f, only in self.fields.items():
            self.L[f] = self.judge(k, u, fields=only)
        self.L["common"] = self.judge(k, u, rare=False)
        self.row = pd.Series(np.arange(len(self.men)), index=self.men.index)
        self.known = (self.men["kind"] == "known").to_numpy()
        t = self.chains[self.chains["man"].isin(self.men.index)].copy()
        t["row"] = t["man"].map(self.row)
        s = p["rank_no"].where(p["kind"].ne("none"), 0)
        t["student_level"] = t["student"].map(s)
        t["tribe"] = t["man"].map(p["tribe"].notna())
        t["region_code"] = pd.factorize(t["region"], sort=True)[0]
        self.t = t.reset_index(drop=True)

    def judge(self, k, u, **a) -> np.ndarray:
        """Known men of the seen half are never judged by a pool that holds them."""
        if self.half == "seen":
            own = k[k["year"].notna()]
            K = np.zeros((len(k), len(names.grid())))
            K[k["year"].notna().to_numpy()] = names.cross_fitted(own, **a)
        else:
            K = self.pools.loglik(k, **a)
        return np.concatenate([K, self.pools.loglik(u, **a)])

    def one_chain_each(self, rng) -> pd.DataFrame:
        i = rng.permutation(len(self.t))
        r = self.t["row"].to_numpy()[i]
        _, first = np.unique(r, return_index=True)
        x = self.t.iloc[i[first]]
        return x.assign(known=self.known[x["row"].to_numpy()])


def weigh(k: pd.DataFrame, u: pd.DataFrame, by_region: bool = True) -> np.ndarray:
    """Weights that give the known men the unknown men's spread over regions and places. Known men in a cell with no
    unknown men count for nothing."""
    step = base.cfg("names")["weigh_by"]["years"]

    def cell(d):
        y = (d["place"].to_numpy() // step).astype(np.int64)
        return y + 1000 * d["region_code"].to_numpy() if by_region else y
    a, b = cell(k), cell(u)
    m = max(a.max(), b.max()) + 1
    have = np.bincount(a, minlength=m) / len(a)
    with np.errstate(divide="ignore", invalid="ignore"):
        w = np.where(have > 0, np.bincount(b, minlength=m) / len(b) / have, 0)[a]
    return w * len(w) / w.sum() if w.sum() else w


TESTS = {  # name: (places, inventor's year or None for the shift, field)
    "early_150": (EARLY, 150, "all"), "middle_200": (MIDDLE, 200, "all"), "middle_200_father": (MIDDLE, 200, "father"),
    "middle_200_own": (MIDDLE, 200, "own"), "middle_200_grandfather": (MIDDLE, 200, "grandfather"),
    "middle_200_common": (MIDDLE, 200, "common"), "early_200": (EARLY, 200, "all"), "middle_240": (MIDDLE, 240, "all"),
    "shift": (OPEN, None, "all"), "shift_father": (OPEN, None, "father")}
SUBSETS = {
    "student_trusted": lambda x: x["student_level"].between(1, 4),
    "student_weak": lambda x: x["student_level"].between(5, 9),
    "student_rejected": lambda x: x["student_level"] >= 10,
    "with_tribe": lambda x: x["tribe"], "without_tribe": lambda x: ~x["tribe"],
}


def measure(S: Sample, x: pd.DataFrame, lo, hi, year, field, by_region=True) -> tuple[float, float]:
    """(known, unknown) for one draw of chains and men."""
    x = x[(x["place"] > lo) & (x["place"] <= hi)]
    k, u = x[x["known"]], x[~x["known"]]
    if len(k) < 20 or len(u) < 20:
        return np.nan, np.nan
    out = []
    for d, w in ((k, weigh(k, u, by_region)), (u, np.ones(len(u)))):
        L, y = S.L[field][d["row"].to_numpy()], d["place"].to_numpy()
        out.append(names.shift(L, y, w) if year is None else names.share(names.ratio(L, y, year), w))
    return tuple(out)


def resampled(S: Sample, rng, drop=None) -> pd.DataFrame:
    x = S.one_chain_each(rng)
    if drop is not None:
        x = x[~x["man"].isin(drop)]
    k, u = np.flatnonzero(x["known"]), np.flatnonzero(~x["known"])
    return x.iloc[np.concatenate([rng.choice(k, len(k)), rng.choice(u, len(u))])]


def summary(v: np.ndarray) -> dict:
    v = v[~np.isnan(v).any(axis=1)]
    if not len(v):
        return {"known": None, "unknown": None, "excess": base.interval(None, [])}
    return {"known": round(float(v[:, 0].mean()), 4), "unknown": round(float(v[:, 1].mean()), 4),
            "excess": base.interval(float((v[:, 1] - v[:, 0]).mean()), v[:, 1] - v[:, 0])}


def compare(S: Sample, draws: int, seed: int = 1, drop=None) -> dict:
    """Every test on the same draws, whole and by the student's standing."""
    rng = np.random.default_rng(seed)
    got = {k: [] for k in TESTS}
    sub = {k: [] for k in SUBSETS}
    other = {k: [] for k in ("no_region", "short_gap", "long_gap")}
    size = []
    for _ in range(draws):
        x = resampled(S, rng, drop)
        size.append([((x["place"] > a) & (x["place"] <= b) & (x["known"] == z)).sum() for a, b in (EARLY, MIDDLE)
                     for z in (True, False)])
        for k, (r, year, f) in TESTS.items():
            got[k].append(measure(S, x, *r, year, f))
        for k, f in SUBSETS.items():
            keep = f(x) if k.endswith("tribe") else x["known"] | f(x)
            sub[k].append(measure(S, x[keep], *MIDDLE, 200, "all"))
        gap = x["below"] - x["above"]
        other["no_region"].append(measure(S, x, *MIDDLE, 200, "all", by_region=False))
        other["short_gap"].append(measure(S, x[gap <= 75], *MIDDLE, 200, "all"))
        other["long_gap"].append(measure(S, x[gap > 75], *MIDDLE, 200, "all"))
    n = np.mean(size, 0).round().astype(int).tolist()
    r = {"men": {"early": {"known": n[0], "unknown": n[1]}, "middle": {"known": n[2], "unknown": n[3]}}}
    r |= {k: summary(np.array(v)) for k, v in {**got, **sub, **other}.items()}
    d = np.array(sub["student_rejected"]) - np.array(sub["student_trusted"])
    r["rejected_less_trusted"] = base.interval(float(np.nanmean(d[:, 1] - d[:, 0])), d[:, 1] - d[:, 0])
    return r


def dating(S: Sample, draws: int, seed: int = 3) -> list[dict]:
    """Groups of men dated by names alone, by place: the check on known men, and the unknown men beside them."""
    out = []
    v = {}
    for _ in range(draws):
        x = resampled(S, np.random.default_rng([seed, _]))
        for lo, hi in base.cfg("names")["place_groups"]:
            for z in (True, False):
                d = x[(x["known"] == z) & (x["place"] > lo) & (x["place"] <= hi)]
                if len(d) >= 20:
                    row = d["row"].to_numpy()
                    ma = d["man"].map(S.men["own"]).dropna().isin(["محمد", "أحمد"]).mean()
                    v.setdefault((lo, hi, z), []).append((d["place"].mean(), names.shift(S.L["all"][row], d["place"].to_numpy()),
                                                          ma, len(d)))
    for (lo, hi, z), a in v.items():
        a = np.array(a)
        out.append({"from": lo, "to": hi, "kind": "known" if z else "unknown", "men": int(a[:, 3].mean().round()),
                    "place": round(float(a[:, 0].mean()), 1), "shift": base.interval(float(a[:, 1].mean()), a[:, 1], 1),
                    "muhammad_ahmad": base.interval(float(a[:, 2].mean()), a[:, 2])})
    return out


def power(S: Sample, tries: int = 200, seed: int = 5) -> list[dict]:
    """What share of invented men would have been noticed. Known men stand in for the honest ones. Known men who really
    died within 12 years of the inventor's year stand in for the invented ones, and are given the unknown men's places."""
    rng = np.random.default_rng(seed)
    x = S.one_chain_each(rng)
    year = S.men["year"].to_numpy(float)
    out = []
    for lo, hi in ((60, 90), (60, 115), (90, 165), (115, 165)):
        d = x[(x["place"] > lo) & (x["place"] <= hi)]
        k, u = d[d["known"]], d[~d["known"]]
        w = weigh(k, u)
        w = w / w.sum()
        for h in (135, 150, 165, 200, 240):
            if h - hi < 20:
                continue
            fake = np.flatnonzero(S.known & (np.abs(year - h) <= 12))
            K = names.ratio(S.L["all"][k["row"].to_numpy()], k["place"].to_numpy(), h)

            def excess(m):
                a = rng.choice(K, len(k), p=w)
                b = rng.choice(K, len(u) - m, p=w)
                if m:
                    f = rng.choice(fake, m)
                    b = np.concatenate([b, names.ratio(S.L["all"][f], rng.choice(u["place"].to_numpy(), m), h)])
                return names.share(b) - names.share(a)
            null = np.quantile([excess(0) for _ in range(tries)], .975)
            curve = []
            for s in (.05, .1, .15, .2, .25, .3, .4, .5, .6, .8, 1):
                p = float(np.mean([excess(int(round(s * len(u)))) > null for _ in range(tries // 2)]))
                curve.append((s, round(p, 2)))
                if p >= .995:
                    break
            out.append({"from": lo, "to": hi, "unknown_men": len(u), "inventor_year": h, "line": round(float(null), 3),
                        "caught": curve, "nine_in_ten": next((s for s, p in curve if p >= .9), None)})
    return out


def same_man_twice(S: Sample) -> dict:
    """Unknown men who may be another entry of the source written again: same name and same father, with a student and a
    teacher in common and generations next to each other. Dropped in a check, never in the main count."""
    p, t = S.people, S.chains
    st = t.groupby("man").agg(students=("student", set), teachers=("teacher", set))
    named = p[p["own"].notna() & p["father"].notna() & p.index.isin(st.index)]
    groups = named.groupby(["own", "father"]).groups
    gen, own, father = (p[c].to_dict() for c in ("tabaka", "own", "father"))
    students, teachers = st["students"].to_dict(), st["teachers"].to_dict()
    named, twice = set(named.index), {}
    for m in S.men.index[~S.known]:
        if m not in named:
            continue
        for o in groups[(own[m], father[m])]:
            if o != m and abs(gen[m] - gen[o]) <= 1 and students[m] & students[o] and teachers[m] & teachers[o]:
                twice[int(m)] = int(o)
                break
    return twice


def exceptions(S: Sample) -> pd.DataFrame:
    """Every unknown man placed at 60 to 165 with a name from later: his names at least four times likelier among men who
    died about 200 than among men of his place. His place is the middle one of all his chains."""
    c = base.cfg("names")["late"]
    t = S.t[~S.known[S.t["row"].to_numpy()]]
    g = t.groupby("man").agg(place=("place", "median"), row=("row", "first"), chains=("chains", "sum"),
                             student=("student", "first"), teacher=("teacher", "first"), students=("student", "nunique"),
                             sanad_id=("sanad_id", "min")).reset_index()
    g = g[(g["place"] > OPEN[0]) & (g["place"] <= OPEN[1])]
    L = S.L["all"][g["row"].to_numpy()]
    g["times"] = names.ratio(L, g["place"].to_numpy(), c["year"])
    g["late"] = g["times"] >= c["times"]
    p = S.people
    for a, b in (("man", ""), ("student", "student_"), ("teacher", "teacher_")):
        g[b + "name"] = g[a].map(p["nickname"])
    g["full_name"], g["level"] = g["man"].map(p["name"]), g["man"].map(p["rank_no"])
    g["generation"], g["student_level"] = g["man"].map(p["tabaka"]), g["student"].map(p["rank_no"])
    return g.drop(columns="row").sort_values(["times", "man"], ascending=[False, True]).reset_index(drop=True)


def recorded_generation(S: Sample) -> dict:
    """Where the source's generation comes from. Among unknown men with one teacher and one student: how often it is the
    one midway between theirs, and what the name adds once those two are held fixed."""
    p = S.people
    t = S.chains.assign(tt=S.chains["teacher"].map(p["tabaka"]), ts=S.chains["student"].map(p["tabaka"]))
    out = {}
    L = {m: S.L["all"][r] for m, r in S.row.items()}
    for kind in ("unknown", "known"):
        m = S.men[(S.men["kind"] == kind) & S.men["tabaka"].between(1, 12)]
        x = t[t["man"].isin(m.index) & (t["tt"] > 0) & (t["ts"] > 0)]
        one = x.groupby("man").filter(lambda g: g["student"].nunique() == 1 and g["teacher"].nunique() == 1)
        one = one.drop_duplicates("man")
        if len(one) < 30:
            continue
        g = one["man"].map(p["tabaka"]).to_numpy(float)
        mid = np.floor((one["tt"] + one["ts"]) / 2).to_numpy()
        # the year his names alone point to, on the scale of the pools
        P = np.array([L[i] for i in one["man"]])
        P = np.exp(P - P.max(1, keepdims=True))
        by_name = P @ names.grid() / P.sum(1)
        cell = pd.Series(list(zip(one["tt"], one["ts"])))
        a = pd.DataFrame({"g": g, "n": by_name})
        y, z = (a[c] - a.groupby(cell)[c].transform("mean") for c in ("g", "n"))
        b = float((y * z).sum() / (z * z).sum())
        se = float(np.sqrt(((y - b * z) ** 2 * z ** 2).sum()) / (z * z).sum())
        out[kind] = {"men": len(one), "midway": round(float((mid == g).mean()), 4),
                     "within_one": round(float((np.abs(mid - g) <= 1).mean()), 4),
                     "generations_per_century_of_name": round(100 * b, 3),
                     "low": round(100 * (b - 1.96 * se), 3), "high": round(100 * (b + 1.96 * se), 3)}
    return out


def gathers(e: pd.DataFrame, by: str = "student", top: int = 10, draws: int = 1000) -> dict:
    """Do the exceptions gather? The share that hangs on the ten who have the most of them, beside the same share for as
    many unknown early men drawn at random. The interval keeps the ten as they are and draws the men again."""
    late, d = e[e["late"]], e[by].to_numpy()
    if len(late) < top:
        return {"men": len(e), "late": len(late), "on_top": base.interval(None, []), "by_chance": None}
    rng = np.random.default_rng(1)
    ten = late[by].value_counts().index[:top]
    on = late[by].isin(ten).to_numpy()
    chance = [pd.Series(d[rng.choice(len(d), len(late), replace=False)]).value_counts().iloc[:top].sum() / len(late)
              for _ in range(draws)]
    return {"men": len(e), "late": len(late), "ten": [int(x) if by != "region" else x for x in ten],
            "on_top": base.interval(float(on.mean()), [on[rng.integers(0, len(on), len(on))].mean() for _ in range(draws)]),
            "by_chance": base.interval(float(np.mean(chance)), chance),
            "more_than_chance": round(float(np.mean(np.array(chance) < on.mean())), 4)}


def auc(a: np.ndarray, b: np.ndarray) -> float:
    r = pd.Series(np.r_[a, b]).rank().to_numpy()
    return float((r[:len(a)].sum() - len(a) * (len(a) + 1) / 2) / len(a) / len(b))


def resolution(S: Sample, sizes=(25, 50, 100, 200, 400), draws: int = 100) -> dict:
    """How finely names date anything, on known men of the seen half judged by pools that do not hold them. One man at a
    time: of two men of two generations, how often the names pick the later one. In groups: how far off the date of a
    group of this many men falls, 19 times in 20. And what the kunya, the tribe and a foreign name would add."""
    c = base.cfg("names")
    m = S.teach[S.teach["tabaka"].between(1, 12)]
    F = names.FIELDS
    sets = {"own": F[:1], "father": F[1:2], "own_father": F[:2], "all_three": F, "with_kunya": (*F, "kunya"),
            "with_tribe": (*F, "tribe"), "with_foreign": (*F, "foreign_name")}
    m = m.assign(foreign_name=np.where(m["foreign"], "foreign", "other"))
    gen, r = m["tabaka"].to_numpy(), {"men": len(m)}
    for k, f in sets.items():
        L = names.cross_fitted(m, of=f)
        r[k] = {}
        for a, b in c["pairs"]:
            s = names.at(L, c["generation_year"][b]) - names.at(L, c["generation_year"][a])
            r[k][f"{a}-{b}"] = round(auc(s[gen == b], s[gen == a]), 3)
        if k == "all_three":
            keep = L
    r["has"] = {k: {z: round(float(S.men[(S.men["kind"] == z) & S.men["tabaka"].between(1, 7)][f].notna().mean()), 4)
                    for z in ("known", "unknown")} for k, f in (("kunya", "kunya"), ("tribe", "tribe"))}
    r["has"]["foreign"] = {z: round(float(S.men[(S.men["kind"] == z) & S.men["tabaka"].between(1, 7)]["foreign"].mean()), 4)
                           for z in ("known", "unknown")}
    rng, y, r["groups"] = np.random.default_rng(4), m["year"].to_numpy(float), []
    for lo, hi in c["place_groups"]:
        i = np.flatnonzero((y > lo) & (y <= hi))
        for n in sizes:
            v = np.array([names.shift(keep[j], y[j]) for j in (rng.choice(i, n) for _ in range(draws))])
            r["groups"].append({"from": lo, "to": hi, "men": n, "off": round(float(np.quantile(np.abs(v), .95)), 1),
                                "lean": round(float(v.mean()), 1)})
    return r


def through_forgers(S: Sample, draws: int, seed: int = 7) -> dict:
    """Unknown men met only through students the source calls liars or suspects of lying (levels 11 and 12). If the student
    made his teacher up, the name comes from the student's own time. Beside them, unknown men met only through trusted ones."""
    t = S.t[~S.known[S.t["row"].to_numpy()]]
    lv = t.groupby("man")["student_level"].agg(["min", "max"])
    sets = {"liars": lv.index[lv["min"] >= 11], "trusted": lv.index[lv["max"].between(1, 4) & lv["min"].ge(1)]}
    rng, out = np.random.default_rng(seed), {}
    known = S.t[S.known[S.t["row"].to_numpy()]]
    for k, ids in sets.items():
        v = []
        for _ in range(draws):
            x = t[t["man"].isin(ids)].sample(frac=1, random_state=int(rng.integers(1 << 31))).drop_duplicates("man")
            x = x.sample(frac=1, replace=True, random_state=int(rng.integers(1 << 31)))
            y = known.sample(frac=1, random_state=int(rng.integers(1 << 31))).drop_duplicates("man")
            y = y.sample(frac=1, replace=True, random_state=int(rng.integers(1 << 31)))
            got = []
            for d, w in ((y, weigh(y, x, by_region=False)), (x, np.ones(len(x)))):
                L = S.L["all"][d["row"].to_numpy()]
                R = np.exp(np.clip(names.at(L, d["below"]) - names.at(L, d["place"]), -names.CAP, names.CAP))
                got.append(names.share(R, w))
            v.append(got)
        out[k] = {"men": len(ids), **summary(np.array(v))}
    return out


def run(S: Sample, draws: int | None = None) -> dict:
    half = S.half
    draws = draws or base.cfg("names")["draws"]
    e = exceptions(S)
    base.save(half, "late_names", e)
    twice = same_man_twice(S)
    # the slow parts side by side, in two processes
    with ProcessPoolExecutor(2) as x:
        f = {"tests": x.submit(compare, S, draws), "power": x.submit(power, S), "resolution": x.submit(resolution, S),
             "dating": x.submit(dating, S, draws // 4), "through_forgers": x.submit(through_forgers, S, draws // 4),
             "again": x.submit(compare, S, draws // 4, 1, set(twice))}
        r = {k: v.result() for k, v in f.items()}
    again = r.pop("again")
    r = {"half": half, "draws": draws, "place_line": people.place_line(S.chains, S.people),
         "recorded_generation": recorded_generation(S), **r,
         "without_doubles": {"men_dropped": len(twice), "early_150": again["early_150"], "middle_200": again["middle_200"]},
         "gathers": {k: gathers(e, k) for k in ("student", "teacher")}}
    base.write(half, "names", r)
    return r
