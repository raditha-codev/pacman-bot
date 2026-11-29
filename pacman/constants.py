"""Core game data: the arcade maze and the per-level specification tables.

All logic coordinates are in *screen tiles*: the logical screen is 224x288 px,
i.e. 28x36 tiles of 8 px.  The maze occupies screen rows 3..33 (31 rows); rows
0-2 hold the score and rows 34-35 the lives / fruit-level indicator.

Legend used by MAZE_ROWS:
    '#'  wall
    '|'  wall
    '_'  dead space (void inside walls / outside the maze)
    '.'  pellet
    'o'  energizer (power pellet)
    ' '  walkable corridor without a pellet
    '-'  ghost-house door (ghosts and eyes only)
"""

TILE_SIZE = 8
SCREEN_W = 28          # tiles
SCREEN_H = 36          # tiles
SCREEN_PX_W = SCREEN_W * TILE_SIZE    # 224
SCREEN_PX_H = SCREEN_H * TILE_SIZE    # 288
MAZE_TOP = 3           # first maze row on screen
FPS = 60

# 100% speed, in pixels per second (Pac-Man Dossier, Table A.1 header).
FULL_SPEED_PX_PER_SEC = 75.75757625
PX_PER_FRAME_FULL = FULL_SPEED_PX_PER_SEC / FPS

MAZE_ROWS = [
    "____________________________",
    "____________________________",
    "____________________________",
    "||||||||||||||||||||||||||||",
    "|............||............|",
    "|.||||.|||||.||.|||||.||||.|",
    "|o||||.|||||.||.|||||.||||o|",
    "|.||||.|||||.||.|||||.||||.|",
    "|..........................|",
    "|.||||.||.||||||||.||.||||.|",
    "|.||||.||.||||||||.||.||||.|",
    "|......||....||....||......|",
    "||||||.||||| || |||||.||||||",
    "_____|.||||| || |||||.|_____",
    "_____|.||          ||.|_____",
    "_____|.|| |||--||| ||.|_____",
    "||||||.|| |______| ||.||||||",
    "      .   |______|   .      ",
    "||||||.|| |______| ||.||||||",
    "_____|.|| |||||||| ||.|_____",
    "_____|.||          ||.|_____",
    "_____|.|| |||||||| ||.|_____",
    "||||||.|| |||||||| ||.||||||",
    "|............||............|",
    "|.||||.|||||.||.|||||.||||.|",
    "|.||||.|||||.||.|||||.||||.|",
    "|o..||.......  .......||..o|",
    "|||.||.||.||||||||.||.||.|||",
    "|||.||.||.||||||||.||.||.|||",
    "|......||....||....||......|",
    "|.||||||||||.||.||||||||||.|",
    "|.||||||||||.||.||||||||||.|",
    "|..........................|",
    "||||||||||||||||||||||||||||",
    "____________________________",
    "____________________________",
]

# The four tiles where ghosts may not turn upward (Pac-Man Dossier,
# "Areas To Exploit").  (x, y) in screen-tile coordinates.
NO_UP_TILES = {(12, 14), (15, 14), (12, 26), (15, 26)}

# The side tunnel: the only row walkable out to the screen edges.
TUNNEL_ROW = 17
TUNNEL_LEFT_COL = 0
TUNNEL_RIGHT_COL = SCREEN_W - 1

# Ghost-house door tiles (screen coords).  Ghosts exit upward through here.
DOOR_TILES = [(13, 15), (14, 15)]
HOUSE_INTERIOR = {(x, y) for y in (16, 17, 18) for x in range(11, 17)}

# Scatter corners (screen-tile targets, may sit off the maze like the
# original's fixed corner targets).
SCATTER_CORNERS = {
    "blinky": (25, 0),
    "pinky": (2, 0),
    "inky": (27, 34),
    "clyde": (0, 34),
}

# Ghost names in release order.
GHOST_NAMES = ["blinky", "pinky", "inky", "clyde"]
GHOST_COLORS = {
    "blinky": (255, 0, 0),
    "pinky": (255, 182, 218),
    "inky": (4, 218, 247),
    "clyde": (255, 163, 72),
}

# ---------------------------------------------------------------------------
# Per-level tables (Pac-Man Dossier, Table A.1).
# Speeds are fractions of FULL_SPEED_PX_PER_SEC.
# ---------------------------------------------------------------------------

# level -> dict.  Missing fields fall back to the "21+" column where sensible.
_LEVELS = {
    1:  dict(bonus="cherry",    bonus_pts=100,  pac=0.80, ghost=0.75, tunnel=0.40,
              elroy1_dots=20, elroy1=0.80, elroy2_dots=10, elroy2=0.85,
              fright_pac=0.90, fright_ghost=0.50, fright_time=6, flashes=5,
              inky_dots=30, clyde_dots=60, house_timer=4.0),
    2:  dict(bonus="strawberry",bonus_pts=300,  pac=0.90, ghost=0.85, tunnel=0.45,
              elroy1_dots=30, elroy1=0.90, elroy2_dots=15, elroy2=0.95,
              fright_pac=0.95, fright_ghost=0.55, fright_time=5, flashes=5,
              inky_dots=0, clyde_dots=50, house_timer=4.0),
    3:  dict(bonus="peach",     bonus_pts=500,  pac=0.90, ghost=0.85, tunnel=0.45,
              elroy1_dots=40, elroy1=0.90, elroy2_dots=20, elroy2=0.95,
              fright_pac=0.95, fright_ghost=0.55, fright_time=4, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=4.0),
    4:  dict(bonus="peach",     bonus_pts=500,  pac=0.90, ghost=0.85, tunnel=0.45,
              elroy1_dots=40, elroy1=0.90, elroy2_dots=20, elroy2=0.95,
              fright_pac=0.95, fright_ghost=0.55, fright_time=3, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=4.0),
    5:  dict(bonus="apple",     bonus_pts=700,  pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=40, elroy1=1.00, elroy2_dots=20, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=2, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    6:  dict(bonus="apple",     bonus_pts=700,  pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=50, elroy1=1.00, elroy2_dots=25, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=5, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    7:  dict(bonus="grapes",    bonus_pts=1000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=50, elroy1=1.00, elroy2_dots=25, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=2, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    8:  dict(bonus="grapes",    bonus_pts=1000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=50, elroy1=1.00, elroy2_dots=25, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=2, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    9:  dict(bonus="galaxian",  bonus_pts=2000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=60, elroy1=1.00, elroy2_dots=30, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=1, flashes=3,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    10: dict(bonus="galaxian",  bonus_pts=2000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=60, elroy1=1.00, elroy2_dots=30, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=5, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    11: dict(bonus="bell",      bonus_pts=3000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=60, elroy1=1.00, elroy2_dots=30, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=2, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    12: dict(bonus="bell",      bonus_pts=3000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=80, elroy1=1.00, elroy2_dots=40, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=1, flashes=3,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    13: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=80, elroy1=1.00, elroy2_dots=40, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=1, flashes=3,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    14: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=80, elroy1=1.00, elroy2_dots=40, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=3, flashes=5,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    15: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=100, elroy1=1.00, elroy2_dots=50, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=1, flashes=3,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    16: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=100, elroy1=1.00, elroy2_dots=50, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=1, flashes=3,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    17: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=100, elroy1=1.00, elroy2_dots=50, elroy2=1.05,
              fright_pac=None, fright_ghost=None, fright_time=0, flashes=0,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    18: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=100, elroy1=1.00, elroy2_dots=50, elroy2=1.05,
              fright_pac=1.00, fright_ghost=0.60, fright_time=1, flashes=3,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    19: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=120, elroy1=1.00, elroy2_dots=60, elroy2=1.05,
              fright_pac=None, fright_ghost=None, fright_time=0, flashes=0,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
    20: dict(bonus="key",       bonus_pts=5000, pac=1.00, ghost=0.95, tunnel=0.50,
              elroy1_dots=120, elroy1=1.00, elroy2_dots=60, elroy2=1.05,
              fright_pac=None, fright_ghost=None, fright_time=0, flashes=0,
              inky_dots=0, clyde_dots=0, house_timer=3.0),
}

# Level 21 and beyond.
_LEVEL_21_PLUS = dict(bonus="key", bonus_pts=5000, pac=0.90, ghost=0.95, tunnel=0.50,
                      elroy1_dots=120, elroy1=1.00, elroy2_dots=60, elroy2=1.05,
                      fright_pac=None, fright_ghost=None, fright_time=0, flashes=0,
                      inky_dots=0, clyde_dots=0, house_timer=3.0)


def level_spec(level: int) -> dict:
    """Return the specification for a 1-based level (21+ uses the last table)."""
    if level <= 20:
        return _LEVELS[level]
    return _LEVEL_21_PLUS


def pac_speed(level: int) -> float:
    return level_spec(level)["pac"] * PX_PER_FRAME_FULL


def ghost_speed(level: int) -> float:
    return level_spec(level)["ghost"] * PX_PER_FRAME_FULL


def tunnel_speed(level: int) -> float:
    return level_spec(level)["tunnel"] * PX_PER_FRAME_FULL


def fright_ghost_speed(level: int) -> float:
    spec = level_spec(level)
    if spec["fright_ghost"] is None:
        return spec["ghost"] * PX_PER_FRAME_FULL
    return spec["fright_ghost"] * PX_PER_FRAME_FULL


def fright_pac_speed(level: int) -> float:
    """Pac-Man speed while ghosts are frightened (speeds up on early levels)."""
    spec = level_spec(level)
    if spec["fright_pac"] is None:
        return spec["pac"] * PX_PER_FRAME_FULL
    return spec["fright_pac"] * PX_PER_FRAME_FULL


def scatter_chase_schedule(level: int):
    """Return the scatter/chase schedule as a list of (mode, seconds).

    The final chase period is open-ended (``None`` duration).
    """
    if level == 1:
        s12, s4, c3 = 7.0, 5.0, 20.0
    elif level <= 4:
        s12, s4, c3 = 7.0, 1.0 / FPS, 1033.0
    else:
        s12, s4, c3 = 5.0, 1.0 / FPS, 1037.0
    return [
        ("scatter", s12),
        ("chase", 20.0),
        ("scatter", s12),
        ("chase", 20.0),
        ("scatter", 5.0),
        ("chase", c3),
        ("scatter", s4),
        ("chase", None),      # indefinite
    ]


# Fruit sequence by level (Pac-Man Dossier, Table A.1).
FRUIT_TABLE = [
    (1, "cherry", 100), (2, "strawberry", 300), (3, "orange", 500),
    (4, "orange", 500), (5, "apple", 700), (6, "apple", 700),
    (7, "melon", 1000), (8, "melon", 1000), (9, "galboss", 2000),
    (10, "galboss", 2000), (11, "bell", 3000), (12, "bell", 3000),
]
FRUIT_13_PLUS = ("key", 5000)


def fruit_for_level(level: int):
    for max_level, name, points in FRUIT_TABLE:
        if level <= max_level:
            return name, points
    return FRUIT_13_PLUS


# Ghost-point values for successive ghosts eaten on one energizer.
GHOST_EAT_POINTS = [200, 400, 800, 1600]

PELLET_POINTS = 10
ENERGIZER_POINTS = 50
EXTRA_LIFE_AT = 10000
FRUIT_DOT_THRESHOLDS = [70, 170]
FRUIT_LIFETIME_TICKS = int(9.5 * FPS)   # ~9-10 seconds on screen
