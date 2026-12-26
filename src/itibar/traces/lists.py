"""The exceptions as data: every unknown early man with a late name, and every saying new to the record after 303 on a trusted
chain, each with what a second look found."""

from __future__ import annotations

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base, look, together
from itibar.traces.sayings import Record

AFTER = 303


def _opening(t: str, n: int = 14) -> str:
    w = look.MARKS.sub("", t or "").split()
    return " ".join(w[:n]) + (" …" if len(w) > n else "")


def late_men(men: pd.DataFrame, r: Record, con) -> pd.DataFrame:
    """`men` is both halves' exceptions together."""
    x = men[men["late"]]
    names = dict(con.execute("SELECT book_id, name FROM (SELECT id AS book_id, name FROM books)").fetchall())
    d = together.standing(x, r)
    g = d.groupby("man")
    b = pd.DataFrame({"sayings": g.size(), "first_book_year": g["his_year"].min(),
                      "books": g["book"].agg(lambda s: "؛ ".join(names[i] for i in sorted(set(s))[:5]))})
    x = x.merge(b, left_on="man", right_index=True, how="left")
    keep = {"man": "narrator_id", "full_name": "name", "name": "known_as", "level": "level", "generation": "generation",
            "place": "place_year", "times": "times_likelier_about_200", "student": "student_id", "student_name": "student",
            "student_level": "student_level", "teacher": "teacher_id", "teacher_name": "teacher", "chains": "chains",
            "sayings": "sayings", "first_book_year": "first_book_year", "books": "books", "half": "half"}
    x = x.rename(columns=keep)[list(keep.values())]
    x["place_year"], x["times_likelier_about_200"] = x["place_year"].round(0).astype(int), x["times_likelier_about_200"].round(1)
    x["sayings"] = x["sayings"].fillna(0).astype(int)
    x["first_book_year"] = x["first_book_year"].astype("Int64")
    return x.sort_values(["times_likelier_about_200", "narrator_id"], ascending=[False, True]).reset_index(drop=True)


def new_sayings(r: Record, con, whole: Record | None = None) -> pd.DataFrame:
    """The first trusted chain of every saying whose first book is later than 303, with the likest earlier text. `whole` is
    the record searched, which may be wider than the one the new sayings are taken from."""
    e = r.e
    first = e.groupby("saying")["year"].min()
    x = e[(e["year"] > AFTER) & (e["saying"].map(first) == e["year"]) & (e["band"] == "trusted")]
    x = x.sort_values(["saying", "sanad_id"]).drop_duplicates("saying")
    k = look.kind(x, (whole or r).e, con)
    con.register("ids", pd.DataFrame({"id": pd.unique(k[["sanad_id", "chain_same", "chain_other"]].to_numpy().ravel())}))
    h = dict(con.execute("SELECT s.id, s.hadith_id FROM sanads s JOIN ids USING (id)").fetchall())
    con.unregister("ids")
    t, books = look.texts(con, k["sanad_id"]), dict(con.execute("SELECT id, name FROM books").fetchall())
    who = dict(con.execute("SELECT id, nickname FROM rawis").fetchall())
    n = e.groupby("saying")["compiler"].nunique()
    near = [(a, b) if a >= c else (c, d) for a, b, c, d in
            zip(k["like_same"], k["chain_same"], k["like_other"], k["chain_other"])]
    d = pd.DataFrame({"saying": k["saying"], "hadith_id": k["sanad_id"].map(h), "chain_id": k["sanad_id"], "book": k["book"].map(books),
                      "year": k["year"].round().astype(int), "companion": k["companion"].map(who), "theme": k["theme"],
                      "compilers_later": k["saying"].map(n) - 1, "second_look": k["kind"],
                      "likeness": [round(a, 2) for a, _ in near],
                      "likest_earlier_hadith": pd.array([h.get(b) for _, b in near], dtype="Int64"),
                      "opening": k["sanad_id"].map(t).map(_opening)})
    return d.sort_values(["year", "book", "hadith_id", "saying"]).reset_index(drop=True)


def new_themes(r: Record, con) -> pd.DataFrame:
    """The second look at al-Bayhaqī's question: themes whose first book is later than 458, leaving out the books that
    gather what lost early books held."""
    from itibar.traces import sayings
    e, at = r.e, sayings.cfg()["bayhaqi"]
    lost = sayings.lost_books(con)
    first = e.groupby("theme")["year"].min()
    x = e[(e["year"] > at) & (e["theme"].map(first) == e["year"]) & ~e["book"].isin(lost)]
    return look.kind(x.sort_values("sanad_id").drop_duplicates("theme"), e, con).rename(columns={"kind": "second_look"})


def late_by_band(r: Record, con) -> dict:
    """After al-Bayhaqī, by kind of chain: how many of a later compiler's themes are new to the record."""
    from itibar.traces import sayings
    e, at = r.e, sayings.cfg()["bayhaqi"]
    first = e.groupby("theme")["year"].min()
    x = e[(e["year"] > at) & ~e["book"].isin(sayings.lost_books(con))].drop_duplicates(["band", "compiler", "theme"])
    new = x["theme"].map(first) == x["year"]
    return {b: {"entries": int((x["band"] == b).sum()), "new": int(new[x["band"] == b].sum()),
                "rate": round(float(new[x["band"] == b].mean()), 4)} for b in sayings.BANDS}


def who(men: pd.DataFrame, con) -> dict:
    """What sets the unknown men with late names apart from the other unknown early men."""
    from itibar.traces import people
    p = people.table(con)
    own, father, grand = (p[c].to_dict() for c in ("own", "father", "grandfather"))
    kin = [any(a and a == b for a, b in ((father.get(m), own.get(t)), (grand.get(m), own.get(t)), (father.get(s), own.get(m))))
           for m, t, s in zip(men["man"], men["teacher"], men["student"])]
    d = pd.DataFrame({"late": men["late"].to_numpy(), "syria": men["man"].map(p["region"]).eq("syria").to_numpy(),
                      "family_chain": kin, "tribe_known": men["man"].map(p["tribe"].notna()).to_numpy()})
    rng, out = np.random.default_rng(1), {"late": int(d["late"].sum()), "other": int((~d["late"]).sum())}
    for c in ("syria", "family_chain", "tribe_known"):
        a, b = d.loc[d["late"], c].to_numpy(float), d.loc[~d["late"], c].to_numpy(float)
        v = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(2000)]
        out[c] = {"late": round(float(a.mean()), 4), "other": round(float(b.mean()), 4),
                  "points": base.interval(a.mean() - b.mean(), v)}
    return out


def summary(d: pd.DataFrame) -> dict:
    n = d["second_look"].value_counts()
    return {"new": len(d), **{k: int(n.get(k, 0)) for k in look.KINDS},
            "really_new": round(float(1 - n.reindex(look.KINDS[:2]).fillna(0).sum() / max(len(d), 1)), 4)}


def out(name: str, d: pd.DataFrame) -> None:
    (base.out_dir("lists")).mkdir(exist_ok=True)
    d.to_csv(base.out_dir("lists") / f"{name}.csv", index=False)
