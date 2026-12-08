"""3b round 2 (docs/prompts/wording2.md; DECISIONS D174-)."""
from itibar.wording2 import split


def test_split_is_fixed_by_seed_and_group():
    c = split.cfg()
    forced = frozenset(int(g) for g in c["split_forced_held_out"])
    a = [split.half_of(g, c["split_seed"], forced) for g in range(200)]
    b = [split.half_of(g, c["split_seed"], forced) for g in range(200)]
    assert a == b
    assert 70 < sum(x == split.DEV for x in a) < 130          # about half
    other = [split.half_of(g, c["split_seed"] + 1, forced) for g in range(200)]
    assert other != a                                          # the seed decides


def test_gold_groups_are_held_out():
    c = split.cfg()
    forced = frozenset(int(g) for g in c["split_forced_held_out"])
    assert {319, 112, 6898, 177, 50} <= forced
    for g in forced:
        assert split.half_of(g, c["split_seed"], forced) == split.HELD
    df = split.assignment([1, 2, 3, 319, 50])
    assert set(df.loc[df["forced"], "group_id"]) == {319, 50}
