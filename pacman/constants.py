from dataclasses import dataclass
from enum import Enum
from fractions import Fraction


TICK_RATE = 60
TILE_SIZE = 8
SCREEN_WIDTH, SCREEN_HEIGHT = 224, 288
BASE_SPEED = Fraction("75.75757625")  # pixels per second at 100%
_PIXELS_PER_TICK_PER_PERCENT = BASE_SPEED / (TICK_RATE * 100)
SPEED_NUMERATOR = _PIXELS_PER_TICK_PER_PERCENT.numerator
SPEED_DENOMINATOR = _PIXELS_PER_TICK_PER_PERCENT.denominator


class Direction(Enum):
    UP = (0, -1)
    LEFT = (-1, 0)
    DOWN = (0, 1)
    RIGHT = (1, 0)

    @property
    def opposite(self):
        dx, dy = self.value
        return Direction((-dx, -dy))


class Mode(Enum):
    SCATTER = "scatter"
    CHASE = "chase"
    FRIGHTENED = "frightened"


@dataclass(frozen=True)
class Speeds:
    pacman: int
    pacman_frightened: int | None
    ghost: int
    ghost_frightened: int | None
    ghost_tunnel: int
    elroy1: int
    elroy2: int


@dataclass(frozen=True)
class Fruit:
    name: str
    points: int


@dataclass(frozen=True)
class LevelRules:
    speeds: Speeds
    elroy_dots: tuple[int, int]
    frightened_ticks: int
    frightened_flashes: int
    mode_schedule: tuple[tuple[Mode, int | None], ...]
    personal_dot_limits: tuple[int, int, int]  # Pinky, Inky, Clyde
    house_timeout_ticks: int
    fruit: Fruit


EYES_SPEED = 200
HOUSE_GLOBAL_LIMITS = (7, 17, 32)
FRUIT_DOT_COUNTS = (70, 170)
FRUIT_MIN_TICKS, FRUIT_MAX_TICKS = 9 * TICK_RATE, 10 * TICK_RATE

_ELROY_THRESHOLDS = (
    (1, 20), (2, 30), (5, 40), (8, 50), (11, 60), (14, 80), (18, 100),
)
_FRIGHTENED = (
    (6, 5), (5, 5), (4, 5), (3, 5), (2, 5), (5, 5), (2, 5), (2, 5),
    (1, 3), (5, 5), (2, 5), (1, 3), (1, 3), (3, 5), (1, 3), (1, 3),
    (0, 0), (1, 3),
)
_FRUITS = (
    (1, Fruit("cherry", 100)),
    (2, Fruit("strawberry", 300)),
    (4, Fruit("peach", 500)),
    (6, Fruit("apple", 700)),
    (8, Fruit("melon", 1000)),
    (10, Fruit("galaxian", 2000)),
    (12, Fruit("bell", 3000)),
)
_KEY = Fruit("key", 5000)


def level_rules(level: int) -> LevelRules:
    if level < 1:
        raise ValueError("level must be positive")

    seconds, flashes = _FRIGHTENED[level - 1] if level <= len(_FRIGHTENED) else (0, 0)
    if level == 1:
        speeds = Speeds(80, 90, 75, 50, 40, 80, 85)
    elif level <= 4:
        speeds = Speeds(90, 95, 85, 55, 45, 90, 95)
    else:
        speeds = Speeds(
            100 if level <= 20 else 90,
            100 if seconds else None,
            95,
            60 if seconds else None,
            50,
            100,
            105,
        )

    opening_scatter = (7 if level <= 4 else 5) * TICK_RATE
    if level == 1:
        third_chase, final_scatter = 20 * TICK_RATE, 5 * TICK_RATE
    else:
        third_chase = (1033 if level <= 4 else 1037) * TICK_RATE
        final_scatter = 1
    schedule = (
        (Mode.SCATTER, opening_scatter),
        (Mode.CHASE, 20 * TICK_RATE),
        (Mode.SCATTER, opening_scatter),
        (Mode.CHASE, 20 * TICK_RATE),
        (Mode.SCATTER, 5 * TICK_RATE),
        (Mode.CHASE, third_chase),
        (Mode.SCATTER, final_scatter),
        (Mode.CHASE, None),
    )

    elroy = next((dots for last, dots in _ELROY_THRESHOLDS if level <= last), 120)
    return LevelRules(
        speeds=speeds,
        elroy_dots=(elroy, elroy // 2),
        frightened_ticks=seconds * TICK_RATE,
        frightened_flashes=flashes,
        mode_schedule=schedule,
        personal_dot_limits=(0, 30, 60) if level == 1 else (0, 0, 50 if level == 2 else 0),
        house_timeout_ticks=(4 if level <= 4 else 3) * TICK_RATE,
        fruit=next((fruit for last, fruit in _FRUITS if level <= last), _KEY),
    )
