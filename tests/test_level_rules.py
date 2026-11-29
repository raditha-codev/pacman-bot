import pytest

from pacman.constants import FRUIT_DOT_COUNTS, FRUIT_MAX_TICKS, FRUIT_MIN_TICKS, Mode, Speeds, level_rules


@pytest.mark.parametrize(
    ("level", "speeds"),
    [
        (1, (80, 90, 75, 50, 40, 80, 85)),
        (2, (90, 95, 85, 55, 45, 90, 95)),
        (4, (90, 95, 85, 55, 45, 90, 95)),
        (5, (100, 100, 95, 60, 50, 100, 105)),
        (17, (100, None, 95, None, 50, 100, 105)),
        (18, (100, 100, 95, 60, 50, 100, 105)),
        (20, (100, None, 95, None, 50, 100, 105)),
        (21, (90, None, 95, None, 50, 100, 105)),
    ],
)
def test_speed_table(level, speeds):
    assert level_rules(level).speeds == Speeds(*speeds)


@pytest.mark.parametrize(
    ("level", "ticks"),
    [
        (1, (420, 1200, 420, 1200, 300, 1200, 300, None)),
        (2, (420, 1200, 420, 1200, 300, 61980, 1, None)),
        (5, (300, 1200, 300, 1200, 300, 62220, 1, None)),
    ],
)
def test_mode_schedule(level, ticks):
    schedule = level_rules(level).mode_schedule
    assert schedule == tuple(zip((Mode.SCATTER, Mode.CHASE) * 4, ticks))


def test_frightened_schedule_and_elroy_thresholds():
    rules = [level_rules(level) for level in range(1, 23)]
    assert [rule.frightened_ticks for rule in rules] == [
        360, 300, 240, 180, 120, 300, 120, 120, 60, 300, 120,
        60, 60, 180, 60, 60, 0, 60, 0, 0, 0, 0,
    ]
    assert [rule.frightened_flashes for rule in rules] == [
        5, 5, 5, 5, 5, 5, 5, 5, 3, 5, 5, 3, 3, 5, 3, 3, 0, 3, 0, 0, 0, 0,
    ]
    thresholds = [20, 30] + [40] * 3 + [50] * 3 + [60] * 3 + [80] * 3 + [100] * 4 + [120] * 4
    assert [rule.elroy_dots for rule in rules] == [(dots, dots // 2) for dots in thresholds]


def test_house_and_fruit_tables():
    rules = [level_rules(level) for level in range(1, 15)]
    assert [r.personal_dot_limits for r in rules[:4]] == [(0, 30, 60), (0, 0, 50), (0, 0, 0), (0, 0, 0)]
    assert [r.house_timeout_ticks for r in rules] == [240] * 4 + [180] * 10
    assert [(r.fruit.name, r.fruit.points) for r in rules] == [
        ("cherry", 100), ("strawberry", 300), ("peach", 500), ("peach", 500),
        ("apple", 700), ("apple", 700), ("melon", 1000), ("melon", 1000),
        ("galaxian", 2000), ("galaxian", 2000), ("bell", 3000), ("bell", 3000),
        ("key", 5000), ("key", 5000),
    ]
    assert FRUIT_DOT_COUNTS == (70, 170)
    assert (FRUIT_MIN_TICKS, FRUIT_MAX_TICKS) == (540, 600)


def test_invalid_level():
    with pytest.raises(ValueError, match="positive"):
        level_rules(0)
