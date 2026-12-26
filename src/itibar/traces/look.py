"""The second look at a saying that seems new. The grouping by wording is strict, so the same report can stand in two
groups, and half the "new" sayings of a late book may only be old ones told a little differently. Here every new saying is
searched for among the earlier books' texts by the rarer words they share."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from itibar import data
from itibar.traces import base

MARKS = re.compile(r"[\u064B-\u0652\u0640\u0670]")
WORD = re.compile(r"[\u0621-\u064A]{2,}")
KINDS = ("same companion, same words", "same companion and theme", "other companion, same words", "theme only", "nothing earlier")


def words(t: str) -> list[str]:
    t = re.sub("[إأآٱ]", "ا", MARKS.sub("", t or "")).replace("ى", "ي").replace("ة", "ه")
    return WORD.findall(t)


def texts(con, ids) -> pd.Series:
    """The words of the report itself, without its chain."""
    con.register("wanted", pd.DataFrame({"id": list(ids)}))
    d = con.execute("""SELECT s.id, substr(h.nass, h.matn_start + 1, h.matn_end - h.matn_start) AS matn FROM sanads s
                       JOIN wanted w ON w.id = s.id JOIN hadiths h ON h.id = s.hadith_id
                       WHERE h.matn_end > h.matn_start ORDER BY 1""").df()
    con.unregister("wanted")
    return d.set_index("id")["matn"]


def earlier(new: pd.DataFrame, e: pd.DataFrame, con=None, chunk: int = 100) -> pd.DataFrame:
    """For each row of `new` (sanad_id, theme, companion, year), the likest text in an earlier book, from the same companion
    and from another one: how like (0 to 1), and which chain. `e` is the whole record searched."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    con = con or data.views()
    c = base.cfg("look")
    t = texts(con, set(e["sanad_id"]) | set(new["sanad_id"]))
    old = e[e["sanad_id"].isin(t.index)].assign(text=lambda d: d["sanad_id"].map(t))
    old = old[old["text"].str.len() > 15].sort_values(["year", "sanad_id"]).drop_duplicates(["text", "companion"])
    v = TfidfVectorizer(analyzer=words, max_df=c["common"], sublinear_tf=True, dtype=np.float32)
    M = v.fit_transform(old["text"])
    Q = v.transform(new["sanad_id"].map(t).fillna(""))
    oy, oc, oi = old["year"].to_numpy(), old["companion"].to_numpy(), old["sanad_id"].to_numpy()
    rows = []
    MT = M.T.tocsr()
    for a in range(0, len(new), chunk):
        S = (Q[a:a + chunk] @ MT).tocsr()
        for j, (y, k) in enumerate(zip(new["year"].iloc[a:a + chunk], new["companion"].iloc[a:a + chunk])):
            ix, s = S.indices[S.indptr[j]:S.indptr[j + 1]], S.data[S.indptr[j]:S.indptr[j + 1]]
            ok = oy[ix] < y
            ix, s = ix[ok], s[ok]
            same, got = (oc[ix] == k) & (k != 0), []
            for m in (same, ~same):
                if m.any():
                    b = np.flatnonzero(m)[np.argmax(s[m])]
                    got += [round(float(s[b]), 3), int(oi[ix[b]])]
                else:
                    got += [0., 0]
            rows.append(got)
    return pd.DataFrame(rows, columns=["like_same", "chain_same", "like_other", "chain_other"], index=new.index)


def kind(new: pd.DataFrame, e: pd.DataFrame, con=None) -> pd.DataFrame:
    """`new` with the two likest earlier texts and what they make of it, the first that holds of KINDS."""
    c = base.cfg("look")
    d = new.join(earlier(new, e, con))
    first = {u: e.groupby(u)["year"].min() for u in ("report", "theme")}
    pair = (d["report"].map(first["report"]) < d["year"]) & (d["companion"] != 0)
    d["kind"] = np.select([d["like_same"] >= c["same"], pair, d["like_other"] >= c["other"],
                           d["theme"].map(first["theme"]) < d["year"]], KINDS[:4], KINDS[4])
    return d
