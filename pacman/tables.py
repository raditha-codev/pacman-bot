"""Per-level tables from the Pac-Man Dossier (Appendix A.1 and chapter 2).

Speeds are stored as "pixel steps per 16 ticks".  100% speed in the arcade is
75.76 px/s at 60.6 Hz = 1.25 px per frame = 20 steps per 16 frames, so every
percentage in the Dossier table becomes an exact integer: rate = percent / 5.
"""
from __future__ import annotations

from dataclasses import dataclass

FPS = 60


def rate(percent: int) -> int:
    return percent // 5


@dataclass(frozen=True)
class LevelSpec:
    level: int
    fruit: str
    fruit_points: int
    pac_rate: int
    ghost_rate: int
    tunnel_rate: int
    elroy1_dots: int
    elroy1_rate: int
    elroy2_dots: int
    elroy2_rate: int
    fright_pac_rate: int
    fright_ghost_rate: int
    fright_ticks: int
    flashes: int


# (fruit, points, elroy1 dots left, elroy2 dots left, fright seconds, flashes)
_ROWS = (
    ("cherries", 100, 20, 10, 6, 5),
    ("strawberry", 300, 30, 15, 5, 5),
    ("peach", 500, 40, 20, 4, 5),
    ("peach", 500, 40, 20, 3, 5),
    ("apple", 700, 40, 20, 2, 5),
    ("apple", 700, 50, 25, 5, 5),
    ("grapes", 1000, 50, 25, 2, 5),
    ("grapes", 1000, 50, 25, 2, 5),
    ("galaxian", 2000, 60, 30, 1, 3),
    ("galaxian", 2000, 60, 30, 5, 5),
    ("bell", 3000, 60, 30, 2, 5),
    ("bell", 3000, 80, 40, 1, 3),
    ("key", 5000, 80, 40, 1, 3),
    ("key", 5000, 80, 40, 3, 5),
    ("key", 5000, 100, 50, 1, 3),
    ("key", 5000, 100, 50, 1, 3),
    ("key", 5000, 100, 50, 0, 0),
    ("key", 5000, 100, 50, 1, 3),
    ("key", 5000, 120, 60, 0, 0),
    ("key", 5000, 120, 60, 0, 0),
    ("key", 5000, 120, 60, 0, 0),   # 21+
)

# percentages: (pac, ghost, tunnel, elroy1, elroy2, fright pac, fright ghost)
_SPEED_L1 = (80, 75, 40, 80, 85, 90, 50)
_SPEED_L2_4 = (90, 85, 45, 90, 95, 95, 55)
_SPEED_L5_20 = (100, 95, 50, 100, 105, 100, 60)
_SPEED_L21 = (90, 95, 50, 100, 105, 90, 60)


def level_spec(level: int) -> LevelSpec:
    fruit, points, e1, e2, fright_s, flashes = _ROWS[min(level, 21) - 1]
    if level == 1:
        s = _SPEED_L1
    elif level <= 4:
        s = _SPEED_L2_4
    elif level <= 20:
        s = _SPEED_L5_20
    else:
        s = _SPEED_L21
    return LevelSpec(level, fruit, points, rate(s[0]), rate(s[1]), rate(s[2]), e1, rate(s[3]),
                     e2, rate(s[4]), rate(s[5]), rate(s[6]), fright_s * FPS, flashes)


INF = 10 ** 9


def mode_schedule(level: int) -> tuple[int, ...]:
    """Durations in ticks of scatter, chase, scatter, chase, ... (last chase is endless)."""
    if level == 1:
        secs = (7, 20, 7, 20, 5, 20, 5)
    elif level <= 4:
        secs = (7, 20, 7, 20, 5, 1033, 1 / 60)
    else:
        secs = (5, 20, 5, 20, 5, 1037, 1 / 60)
    return tuple(round(s * FPS) for s in secs) + (INF,)


def dot_limits(level: int) -> tuple[int, int, int, int]:
    """Personal dot-counter limits for Blinky, Pinky, Inky, Clyde."""
    if level == 1:
        return (0, 0, 30, 60)
    if level == 2:
        return (0, 0, 0, 50)
    return (0, 0, 0, 0)


GLOBAL_DOT_LIMITS = (0, 7, 17, 32)   # after a life is lost


def release_timer_limit(level: int) -> int:
    return (4 if level < 5 else 3) * FPS


FRUIT_DOTS = (70, 170)
FRUIT_MIN_TICKS = 560        # 9.33 s
FRUIT_MAX_TICKS = 600        # 10 s
GHOST_POINTS = (200, 400, 800, 1600)
DOT_POINTS = 10
ENERGIZER_POINTS = 50
EXTRA_LIFE_SCORE = 10000
FLASH_TICKS = 14             # one white or blue half of a flash

EYES_RATE = 32               # 2 px per tick
HOUSE_RATE = 8               # 0.5 px per tick while pacing, leaving


def fruit_history(level: int) -> list[str]:
    """Fruit symbols shown in the level indicator (up to the last 7 levels)."""
    return [level_spec(l).fruit for l in range(max(1, level - 6), level + 1)]
