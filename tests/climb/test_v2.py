import numpy as np
from itibar.climb.measure_v2 import twins, capture, order, prevalence
from itibar.climb.carriers_v2 import interval


def test_no_cross_candidate_agreement():
    packet = dict(
        control=3,
        candidates=[dict(v=i, methods=["words", "people"]) for i in (1, 2, 3)],
    )
    a = dict(matches={"1": "text", "2": "ruling", "3": "text"})
    b = dict(matches={"1": "ruling", "2": "text", "3": "text"})
    row = twins(packet, a, b)
    assert (row["joint"], row["either"], row["control"]) == ("no", "text", "text")
    assert capture([row])["found"] == 0
    hit = twins(packet, a, a)
    assert capture([hit])["estimates"]["words+people"] == 1
    assert prevalence([(90, [row]), (10, [hit])])["rates"] == [0.1, 0, 0.9, 1, 1]


def test_shared_versions_and_missing_dates():
    dates = {
        1: (1, 200, True),
        2: (1, 200, False),
        3: (2, 180, False),
        4: (3, None, True),
    }
    x = order([{1, 2}, {1, 3}, {1, 3}, {3, 4}], dates)
    assert (x[:, 0] == 0).all()
    assert x[0, 1] == 20
    assert np.array_equal(x[:, 1], x[:, 2], equal_nan=True)
    assert np.isnan(x[:, 3]).all()
    assert 400 < np.isnan(x[:, 1]).sum() < 600


def test_clustered_interval():
    assert interval([dict(case="a", G=x) for x in (0, 1, None)]) == (2, 0.5, [0.5, 0.5])
