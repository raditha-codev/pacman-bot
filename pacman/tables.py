"""Per-level difficulty tables, transcribed from the Pac-Man Dossier (Table A.1 and chapter 2)."""

FPS = 60

# 100% speed = 75.75757625 px/s = 1.2626 px/frame = 125/99 px/frame.
SPEED_NUM = 125
SPEED_DEN = 99 * 100  # speeds below are percentages


def _lvl(level):
    return max(1, level)


# (symbol, points) per level; level 13+ is the key.
FRUIT = [
    ("cherry", 100), ("strawberry", 300), ("peach", 500), ("peach", 500),
    ("apple", 700), ("apple", 700), ("grapes", 1000), ("grapes", 1000),
    ("galaxian", 2000), ("galaxian", 2000), ("bell", 3000), ("bell", 3000),
]
KEY = ("key", 5000)


def fruit_for_level(level):
    level = _lvl(level)
    return FRUIT[level - 1] if level <= len(FRUIT) else KEY


FRUIT_DOTS = (70, 170)          # dots eaten that trigger each fruit
FRUIT_MIN_FRAMES = 9 * FPS      # fruit stays between 9 and 10 seconds
FRUIT_MAX_FRAMES = 10 * FPS


def pacman_speed(level):
    """(normal %, frightened %) for Pac-Man."""
    level = _lvl(level)
    if level == 1:
        return 80, 90
    if level <= 4:
        return 90, 95
    if level <= 20:
        return 100, 100
    return 90, 90  # 21+: no fright time, fright speed unused


def ghost_speed(level):
    """(normal %, frightened %, tunnel %) for the ghosts."""
    level = _lvl(level)
    if level == 1:
        return 75, 50, 40
    if level <= 4:
        return 85, 55, 45
    return 95, 60, 50


# Elroy: (dots left for Elroy 1, Elroy 1 speed %, dots left for Elroy 2, Elroy 2 speed %)
_ELROY_DOTS = {1: 20, 2: 30, 3: 40, 4: 40, 5: 40, 6: 50, 7: 50, 8: 50, 9: 60, 10: 60,
               11: 60, 12: 80, 13: 80, 14: 80, 15: 100, 16: 100, 17: 100, 18: 100}


def elroy(level):
    level = _lvl(level)
    dots = _ELROY_DOTS.get(level, 120)
    if level == 1:
        s1, s2 = 80, 85
    elif level <= 4:
        s1, s2 = 90, 95
    else:
        s1, s2 = 100, 105
    return dots, s1, dots // 2, s2


# Frightened time (seconds) and number of flashes per level; 0 = ghosts only reverse.
_FRIGHT = {1: (6, 5), 2: (5, 5), 3: (4, 5), 4: (3, 5), 5: (2, 5), 6: (5, 5), 7: (2, 5),
           8: (2, 5), 9: (1, 3), 10: (5, 5), 11: (2, 5), 12: (1, 3), 13: (1, 3),
           14: (3, 5), 15: (1, 3), 16: (1, 3), 17: (0, 0), 18: (1, 3)}

FLASH_FRAMES = 14  # one white/blue flash cycle (7 + 7 frames)


def fright(level):
    """(frightened frames, number of flashes)."""
    secs, flashes = _FRIGHT.get(_lvl(level), (0, 0))
    return secs * FPS, flashes


# Scatter/chase schedule, in frames. None = indefinite.
def mode_schedule(level):
    level = _lvl(level)
    if level == 1:
        secs = [7, 20, 7, 20, 5, 20, 5]
        frames = [s * FPS for s in secs]
    elif level <= 4:
        frames = [7 * FPS, 20 * FPS, 7 * FPS, 20 * FPS, 5 * FPS, 1033 * FPS, 1]
    else:
        frames = [5 * FPS, 20 * FPS, 5 * FPS, 20 * FPS, 5 * FPS, 1037 * FPS, 1]
    return frames + [None]  # even index = scatter, odd = chase


# Ghost house personal dot limits (Pinky, Inky, Clyde).
def dot_limits(level):
    level = _lvl(level)
    if level == 1:
        return {"pinky": 0, "inky": 30, "clyde": 60}
    if level == 2:
        return {"pinky": 0, "inky": 0, "clyde": 50}
    return {"pinky": 0, "inky": 0, "clyde": 0}


GLOBAL_DOT_RELEASE = {"pinky": 7, "inky": 17, "clyde": 32}


def house_timer_limit(level):
    """Frames without eating a dot before the preferred ghost is forced out."""
    return 4 * FPS if _lvl(level) < 5 else 3 * FPS


# Scoring
DOT_POINTS = 10
ENERGIZER_POINTS = 50
GHOST_POINTS = (200, 400, 800, 1600)
EXTRA_LIFE_SCORE = 10000
START_LIVES = 3

# Pauses
DOT_PAUSE = 1
ENERGIZER_PAUSE = 3
