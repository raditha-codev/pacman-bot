"""Arcade constants and per-level difficulty tables.

The reference speed unit is the original 100% speed documented in the
Pac-Man Dossier: 75.75757625 pixels/second.
"""

TILE = 8
MAZE_W = 28
MAZE_H = 31
SCREEN_W = 224
SCREEN_H = 288
MAZE_Y_OFFSET = 24
FPS = 60
DT = 1.0 / FPS
BASE_SPEED = 75.75757625

UP = (0, -1)
LEFT = (-1, 0)
DOWN = (0, 1)
RIGHT = (1, 0)
STOP = (0, 0)
DIRECTIONS = (UP, LEFT, DOWN, RIGHT)  # original tie-break order
OPPOSITE = {UP: DOWN, DOWN: UP, LEFT: RIGHT, RIGHT: LEFT, STOP: STOP}
DIR_NAMES = {UP: "up", LEFT: "left", DOWN: "down", RIGHT: "right", STOP: "stop"}
NAME_DIRS = {v: k for k, v in DIR_NAMES.items()}

# Tiles where ghosts may not choose up while in scatter/chase.
RESTRICTED_UP_TILES = {(12, 11), (15, 11), (12, 23), (15, 23)}
TUNNEL_ROW = 14
HOUSE_DOOR_TILE = (13, 11)
HOUSE_CENTER = (13.5, 14)

SCATTER_CORNERS = {
    "blinky": (25, 0),
    "pinky": (2, 0),
    "inky": (27, 30),
    "clyde": (0, 30),
}

GHOST_COLORS = {
    "blinky": (255, 0, 0),
    "pinky": (255, 184, 255),
    "inky": (0, 255, 255),
    "clyde": (255, 184, 82),
}
GHOST_ORDER = ("blinky", "pinky", "inky", "clyde")
HOUSE_PREFERENCE = ("pinky", "inky", "clyde")

FRUIT_BY_LEVEL = [
    (1, "cherry", 100),
    (2, "strawberry", 300),
    (3, "peach", 500),
    (5, "apple", 700),
    (7, "grapes", 1000),
    (9, "galaxian", 2000),
    (11, "bell", 3000),
    (13, "key", 5000),
]

# Per-level data from Table A.1 of the Pac-Man Dossier. Speeds are percentages
# of 75.75757625 px/s. Fright time/flashes of None mean no blue time.
LEVELS = {
    1:  dict(pac=80, pac_dots=71, ghost=75, tunnel=40, elroy1_dots=20, elroy1=80, elroy2_dots=10, elroy2=85, fright_pac=90, fright_pac_dots=79, fright_ghost=50, fright_time=6, flashes=5),
    2:  dict(pac=90, pac_dots=79, ghost=85, tunnel=45, elroy1_dots=30, elroy1=90, elroy2_dots=15, elroy2=95, fright_pac=95, fright_pac_dots=83, fright_ghost=55, fright_time=5, flashes=5),
    3:  dict(pac=90, pac_dots=79, ghost=85, tunnel=45, elroy1_dots=40, elroy1=90, elroy2_dots=20, elroy2=95, fright_pac=95, fright_pac_dots=83, fright_ghost=55, fright_time=4, flashes=5),
    4:  dict(pac=90, pac_dots=79, ghost=85, tunnel=45, elroy1_dots=40, elroy1=90, elroy2_dots=20, elroy2=95, fright_pac=95, fright_pac_dots=83, fright_ghost=55, fright_time=3, flashes=5),
    5:  dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=40, elroy1=100, elroy2_dots=20, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=2, flashes=5),
    6:  dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=50, elroy1=100, elroy2_dots=25, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=5, flashes=5),
    7:  dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=50, elroy1=100, elroy2_dots=25, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=2, flashes=5),
    8:  dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=50, elroy1=100, elroy2_dots=25, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=2, flashes=5),
    9:  dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=60, elroy1=100, elroy2_dots=30, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=1, flashes=3),
    10: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=60, elroy1=100, elroy2_dots=30, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=5, flashes=5),
    11: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=60, elroy1=100, elroy2_dots=30, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=2, flashes=5),
    12: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=80, elroy1=100, elroy2_dots=40, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=1, flashes=3),
    13: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=80, elroy1=100, elroy2_dots=40, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=1, flashes=3),
    14: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=80, elroy1=100, elroy2_dots=40, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=3, flashes=5),
    15: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=100, elroy1=100, elroy2_dots=50, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=1, flashes=3),
    16: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=100, elroy1=100, elroy2_dots=50, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=1, flashes=3),
    17: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=100, elroy1=100, elroy2_dots=50, elroy2=105, fright_pac=None, fright_pac_dots=None, fright_ghost=None, fright_time=0, flashes=0),
    18: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=100, elroy1=100, elroy2_dots=50, elroy2=105, fright_pac=100, fright_pac_dots=87, fright_ghost=60, fright_time=1, flashes=3),
    19: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=120, elroy1=100, elroy2_dots=60, elroy2=105, fright_pac=None, fright_pac_dots=None, fright_ghost=None, fright_time=0, flashes=0),
    20: dict(pac=100, pac_dots=87, ghost=95, tunnel=50, elroy1_dots=120, elroy1=100, elroy2_dots=60, elroy2=105, fright_pac=None, fright_pac_dots=None, fright_ghost=None, fright_time=0, flashes=0),
}
LEVELS[21] = dict(pac=90, pac_dots=79, ghost=95, tunnel=50, elroy1_dots=120, elroy1=100, elroy2_dots=60, elroy2=105, fright_pac=None, fright_pac_dots=None, fright_ghost=None, fright_time=0, flashes=0)

PERSONAL_DOT_LIMITS = {
    1: {"pinky": 0, "inky": 30, "clyde": 60},
    2: {"pinky": 0, "inky": 0, "clyde": 50},
}
GLOBAL_DOT_LIMITS = {"pinky": 7, "inky": 17, "clyde": 32}

FRUIT_POINTS = {name: points for _, name, points in FRUIT_BY_LEVEL}


def level_spec(level: int) -> dict:
    return LEVELS[min(level, 21)]


def fruit_for_level(level: int) -> tuple[str, int]:
    chosen = FRUIT_BY_LEVEL[0][1:]
    for start, name, points in FRUIT_BY_LEVEL:
        if level >= start:
            chosen = (name, points)
    return chosen


def mode_schedule(level: int) -> list[tuple[str, float]]:
    """Return the scatter/chase schedule in seconds."""
    first_scatter = 7 if level <= 4 else 5
    third_chase = 20 if level == 1 else (1033 if level <= 4 else 1037)
    fourth_scatter = 5 if level == 1 else 1 / 60
    return [
        ("scatter", first_scatter),
        ("chase", 20),
        ("scatter", first_scatter),
        ("chase", 20),
        ("scatter", 5),
        ("chase", third_chase),
        ("scatter", fourth_scatter),
        ("chase", float("inf")),
    ]


def speed_px(percent: float | int | None) -> float:
    if percent is None:
        percent = 100
    return BASE_SPEED * percent / 100.0
