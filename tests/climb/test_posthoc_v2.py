"""Post hoc checks on B retrieval rank and sampling weights."""

import random

from itibar.climb.posthoc_v2 import recover, shares


def test_reverse_presentation_shuffle_in_both_directions():
    rng = random.Random(20261213)
    dates = {i: (i, 200, i < 30) for i in range(60)}
    keys, expected = [], []
    for start in (0, 30, 0, 30):
        ranked = list(reversed(range(start, start + 15)))
        up = start == 0
        while True:
            control = rng.choice(list(dates))
            if dates[control][2] == up and control not in ranked:
                break
        expected.append({v: i for i, v in enumerate(ranked, 1)})
        candidates = [{"v": v} for v in ranked + [control]]
        rng.shuffle(candidates)
        keys.append({"up": up, "candidates": candidates, "control": control})
    assert list(recover(keys, dates)) == expected


def test_source_levels_keep_mixed_units_and_design_weights():
    assert shares([("C", 2), ("S", 1), ("both", 1)]) == {
        "n": 3,
        "C": 0.5,
        "S": 0.25,
        "both": 0.25,
    }
