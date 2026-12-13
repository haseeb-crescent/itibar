"""Apply the existing ʿilal T3 machinery only to version-anchored families."""

import pandas as pd

from itibar.ilal import tests as original


def restrict(data, critics, routes):
    """Intersect the original mapper with family witnesses, preserving its exclusions."""
    keys = ["case_id", "dispute", "sanad_id"]
    firm = critics[["case_id", "dispute", "family"]].drop_duplicates()
    if firm.duplicated(["case_id", "dispute"]).any():
        raise ValueError("ambiguous family for dispute")
    complete = routes.path.map(
        lambda x: x is not None and len(x) > 1 and all(pd.notna(i) for i in x)
    )
    # A settled last link is insufficient when it names a different speaker.
    complete &= (routes.lvl == "P") | (
        routes.speaker.notna() & routes.speaker.eq(routes.path.str[-1])
    )
    eligible = firm.merge(
        routes.loc[complete, ["family", "sanad_id"]].drop_duplicates(), on="family"
    )
    data.vc = data.vc.merge(eligible[keys].drop_duplicates(), on=keys, how="inner")
    data.idx = dict(data.vc.groupby(["case_id", "dispute"]).indices)
    data._counts.clear()
    return data


def tables(directory, corpus):
    critics = pd.read_parquet(directory / "critics.parquet")
    routes = pd.read_parquet(directory / "routes.parquet")
    # The old labels' two halves are partitions of the same reference dataset.
    # The membership filter above is always the climb development split.
    for half in (original.DEV, original.HELD):
        data = original.Data("final", half, corpus, set(critics.case_id))
        restrict(data, critics, routes)
        if not data.idx:
            continue
        for confidences in (("firm", "leaning"), ("firm",)):
            v = original.between(data, confidences)
            v = v[
                v.defects.map(
                    lambda ds: bool(
                        set(ds if ds is not None else []) & {"raf_waqf", "wasl_irsal"}
                    )
                )
            ]
            if v.empty:
                continue
            for extra, raw in ((False, False), (True, False), (True, True)):
                table = original.t3_table(data, v, original.Opt(extra=extra, raw=raw))
                if not table.empty:
                    yield table.assign(
                        reference_half=half,
                        firm_only=len(confidences) == 1,
                        supplements=extra,
                        raw_chains=raw,
                    )
