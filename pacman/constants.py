"""Arcade-accurate constants and lookup tables from The Pac-Man Dossier."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

# Logical arcade display dimensions (28 x 36 tiles at 8x8 px per tile)
TILE_SIZE: int = 8
GRID_COLS: int = 28
GRID_ROWS: int = 36
MAZE_TOP_ROW: int = 3
MAZE_ROWS: int = 31
LOGICAL_WIDTH: int = GRID_COLS * TILE_SIZE   # 224
LOGICAL_HEIGHT: int = GRID_ROWS * TILE_SIZE  # 288

# Fixed logic tick rate
FPS: int = 60

# Base 100% arcade speed from The Pac-Man Dossier Table A.1
BASE_SPEED_PX_PER_SEC: float = 75.75757625
BASE_SPEED_PX_PER_TICK: float = BASE_SPEED_PX_PER_SEC / FPS

# Eaten ghost eyes return speed (~200% base speed)
EYES_SPEED_RATIO: float = 2.0
# Ghost house bounce / exit / enter speed (~50% base speed)
HOUSE_SPEED_RATIO: float = 0.5

# Scoring
PELLET_SCORE: int = 10
POWER_PELLET_SCORE: int = 50
GHOST_EAT_SCORES: tuple[int, ...] = (200, 400, 800, 1600)
EXTRA_LIFE_SCORE: int = 10_000
STARTING_LIVES: int = 3

# Pellet eating frame pauses (1/60s ticks)
PELLET_PAUSE_TICKS: int = 1
POWER_PELLET_PAUSE_TICKS: int = 3

# Fruit spawn dot counts and lifetime bounds (9-10 seconds)
FRUIT_DOT_TRIGGERS: tuple[int, int] = (70, 170)
FRUIT_MIN_TICKS: int = 9 * FPS
FRUIT_MAX_TICKS: int = 10 * FPS
FRUIT_POS_PX: tuple[float, float] = (14.0 * TILE_SIZE, 20.5 * TILE_SIZE)  # (112, 164)

# Spawn positions in logical pixel coordinates (center of actor)
PACMAN_START_PX: tuple[float, float] = (14.0 * TILE_SIZE, 26.5 * TILE_SIZE)  # (112, 212)
BLINKY_START_PX: tuple[float, float] = (14.0 * TILE_SIZE, 14.5 * TILE_SIZE)  # (112, 116)
PINKY_START_PX: tuple[float, float] = (14.0 * TILE_SIZE, 17.5 * TILE_SIZE)   # (112, 140)
INKY_START_PX: tuple[float, float] = (12.0 * TILE_SIZE, 17.5 * TILE_SIZE)    # (96, 140)
CLYDE_START_PX: tuple[float, float] = (16.0 * TILE_SIZE, 17.5 * TILE_SIZE)   # (128, 140)

# Ghost house pixel geometry
HOUSE_CENTER_X: float = 14.0 * TILE_SIZE     # 112.0
HOUSE_EXIT_Y: float = 14.5 * TILE_SIZE       # 116.0 (just outside the pink door)
HOUSE_CENTER_Y: float = 17.5 * TILE_SIZE     # 140.0
HOUSE_BOUNCE_MIN_Y: float = 17.0 * TILE_SIZE  # 136.0
HOUSE_BOUNCE_MAX_Y: float = 18.0 * TILE_SIZE  # 144.0

# Tile targeted by eaten ghost eyes to reach the ghost house door
EYES_DOOR_TARGET_TILE: tuple[int, int] = (13, 14)

# 4 tiles where ghosts may not turn UP in scatter or chase mode (screen coords)
RESTRICTED_UP_TILES: frozenset[tuple[int, int]] = frozenset({
    (12, 14),
    (15, 14),
    (12, 26),
    (15, 26),
})

# Side tunnel row and slowdown column ranges (screen coords)
TUNNEL_ROW: int = 17
TUNNEL_SLOW_COLS: frozenset[int] = frozenset(list(range(0, 6)) + list(range(22, 28)))


class Direction(Enum):
    """Cardinal movement directions with (dx, dy) unit vectors."""

    UP = (0, -1)
    LEFT = (-1, 0)
    DOWN = (0, 1)
    RIGHT = (1, 0)
    NONE = (0, 0)

    @property
    def dx(self) -> int:
        return self.value[0]

    @property
    def dy(self) -> int:
        return self.value[1]

    def opposite(self) -> Direction:
        return _OPPOSITE[self]

    def is_perpendicular(self, other: Direction) -> bool:
        if self is Direction.NONE or other is Direction.NONE:
            return False
        return (self.dx == 0) != (other.dx == 0)


_OPPOSITE: dict[Direction, Direction] = {
    Direction.UP: Direction.DOWN,
    Direction.DOWN: Direction.UP,
    Direction.LEFT: Direction.RIGHT,
    Direction.RIGHT: Direction.LEFT,
    Direction.NONE: Direction.NONE,
}

# Tie-breaking priority order for ghost intersection decisions (Dossier Ch. 3)
GHOST_TIE_BREAK_ORDER: tuple[Direction, ...] = (
    Direction.UP,
    Direction.LEFT,
    Direction.DOWN,
    Direction.RIGHT,
)

# Clockwise direction order used by frightened PRNG fallback (Dossier Ch. 2)
CLOCKWISE_DIRS: tuple[Direction, ...] = (
    Direction.UP,
    Direction.RIGHT,
    Direction.DOWN,
    Direction.LEFT,
)


class GhostName(Enum):
    BLINKY = "blinky"
    PINKY = "pinky"
    INKY = "inky"
    CLYDE = "clyde"


class GhostMode(Enum):
    SCATTER = "scatter"
    CHASE = "chase"
    FRIGHTENED = "frightened"
    EATEN = "eaten"


class HouseState(Enum):
    OUTSIDE = "outside"
    IN_HOUSE = "in_house"
    EXITING = "exiting"
    ENTERING = "entering"


# Fixed scatter target tiles in screen tile coordinates (col, row)
SCATTER_TARGETS: dict[GhostName, tuple[int, int]] = {
    GhostName.BLINKY: (25, 0),
    GhostName.PINKY: (2, 0),
    GhostName.INKY: (27, 35),
    GhostName.CLYDE: (0, 35),
}

# Ghost house release priority order (Blinky starts outside)
HOUSE_RELEASE_PRIORITY: tuple[GhostName, ...] = (
    GhostName.PINKY,
    GhostName.INKY,
    GhostName.CLYDE,
)

# Global dot counter thresholds after losing a life
GLOBAL_DOT_LIMITS: dict[GhostName, int] = {
    GhostName.PINKY: 7,
    GhostName.INKY: 17,
    GhostName.CLYDE: 32,
}


def get_personal_dot_limits(level: int) -> dict[GhostName, int]:
    """Return personal ghost-house dot limits for a given 1-based level."""
    if level == 1:
        return {GhostName.PINKY: 0, GhostName.INKY: 30, GhostName.CLYDE: 60}
    if level == 2:
        return {GhostName.PINKY: 0, GhostName.INKY: 0, GhostName.CLYDE: 50}
    return {GhostName.PINKY: 0, GhostName.INKY: 0, GhostName.CLYDE: 0}


def get_house_inactivity_ticks(level: int) -> int:
    """Return dot-inactivity timeout in ticks (4s for L1-4, 3s for L5+)."""
    return (4 if level <= 4 else 3) * FPS


@dataclass(frozen=True)
class LevelSpec:
    """Arcade level specification matching The Pac-Man Dossier Table A.1."""

    level: int
    bonus_symbol: str
    bonus_points: int
    pacman_speed: float
    ghost_speed: float
    ghost_tunnel_speed: float
    elroy1_dots: int
    elroy1_speed: float
    elroy2_dots: int
    elroy2_speed: float
    fright_pacman_speed: float
    fright_ghost_speed: float
    fright_time: float       # seconds (0.0 means ghosts only reverse, never turn blue)
    fright_flashes: int


# Exact Table A.1 from The Pac-Man Dossier (levels 1..21; level 21 applies to 21+)
LEVEL_SPECS: tuple[LevelSpec, ...] = (
    LevelSpec(1,  "cherry",     100,  0.80, 0.75, 0.40,  20, 0.80, 10, 0.85, 0.90, 0.50, 6.0, 5),
    LevelSpec(2,  "strawberry", 300,  0.90, 0.85, 0.45,  30, 0.90, 15, 0.95, 0.95, 0.55, 5.0, 5),
    LevelSpec(3,  "peach",      500,  0.90, 0.85, 0.45,  40, 0.90, 20, 0.95, 0.95, 0.55, 4.0, 5),
    LevelSpec(4,  "peach",      500,  0.90, 0.85, 0.45,  40, 0.90, 20, 0.95, 0.95, 0.55, 3.0, 5),
    LevelSpec(5,  "apple",      700,  1.00, 0.95, 0.50,  40, 1.00, 20, 1.05, 1.00, 0.60, 2.0, 5),
    LevelSpec(6,  "apple",      700,  1.00, 0.95, 0.50,  50, 1.00, 25, 1.05, 1.00, 0.60, 5.0, 5),
    LevelSpec(7,  "grapes",     1000, 1.00, 0.95, 0.50,  50, 1.00, 25, 1.05, 1.00, 0.60, 2.0, 5),
    LevelSpec(8,  "grapes",     1000, 1.00, 0.95, 0.50,  50, 1.00, 25, 1.05, 1.00, 0.60, 2.0, 5),
    LevelSpec(9,  "galaxian",   2000, 1.00, 0.95, 0.50,  60, 1.00, 30, 1.05, 1.00, 0.60, 1.0, 3),
    LevelSpec(10, "galaxian",   2000, 1.00, 0.95, 0.50,  60, 1.00, 30, 1.05, 1.00, 0.60, 5.0, 5),
    LevelSpec(11, "bell",       3000, 1.00, 0.95, 0.50,  60, 1.00, 30, 1.05, 1.00, 0.60, 2.0, 5),
    LevelSpec(12, "bell",       3000, 1.00, 0.95, 0.50,  80, 1.00, 40, 1.05, 1.00, 0.60, 1.0, 3),
    LevelSpec(13, "key",        5000, 1.00, 0.95, 0.50,  80, 1.00, 40, 1.05, 1.00, 0.60, 1.0, 3),
    LevelSpec(14, "key",        5000, 1.00, 0.95, 0.50,  80, 1.00, 40, 1.05, 1.00, 0.60, 3.0, 5),
    LevelSpec(15, "key",        5000, 1.00, 0.95, 0.50, 100, 1.00, 50, 1.05, 1.00, 0.60, 1.0, 3),
    LevelSpec(16, "key",        5000, 1.00, 0.95, 0.50, 100, 1.00, 50, 1.05, 1.00, 0.60, 1.0, 3),
    LevelSpec(17, "key",        5000, 1.00, 0.95, 0.50, 100, 1.00, 50, 1.05, 1.00, 0.60, 0.0, 0),
    LevelSpec(18, "key",        5000, 1.00, 0.95, 0.50, 100, 1.00, 50, 1.05, 1.00, 0.60, 1.0, 3),
    LevelSpec(19, "key",        5000, 1.00, 0.95, 0.50, 120, 1.00, 60, 1.05, 1.00, 0.60, 0.0, 0),
    LevelSpec(20, "key",        5000, 1.00, 0.95, 0.50, 120, 1.00, 60, 1.05, 1.00, 0.60, 0.0, 0),
    LevelSpec(21, "key",        5000, 0.90, 0.95, 0.50, 120, 1.00, 60, 1.05, 0.90, 0.60, 0.0, 0),
)


def get_level_spec(level: int) -> LevelSpec:
    """Return the LevelSpec for any 1-based level (levels >= 21 share level 21)."""
    idx = max(1, min(level, len(LEVEL_SPECS))) - 1
    return LEVEL_SPECS[idx]


def get_mode_schedule(level: int) -> list[tuple[GhostMode, int | None]]:
    """Return scatter/chase wave schedule as (mode, duration_in_ticks | None)."""
    if level == 1:
        return [
            (GhostMode.SCATTER, 7 * FPS),
            (GhostMode.CHASE, 20 * FPS),
            (GhostMode.SCATTER, 7 * FPS),
            (GhostMode.CHASE, 20 * FPS),
            (GhostMode.SCATTER, 5 * FPS),
            (GhostMode.CHASE, 20 * FPS),
            (GhostMode.SCATTER, 5 * FPS),
            (GhostMode.CHASE, None),
        ]
    if 2 <= level <= 4:
        return [
            (GhostMode.SCATTER, 7 * FPS),
            (GhostMode.CHASE, 20 * FPS),
            (GhostMode.SCATTER, 7 * FPS),
            (GhostMode.CHASE, 20 * FPS),
            (GhostMode.SCATTER, 5 * FPS),
            (GhostMode.CHASE, 1033 * FPS),
            (GhostMode.SCATTER, 1),  # 1/60s reversal pulse
            (GhostMode.CHASE, None),
        ]
    return [
        (GhostMode.SCATTER, 5 * FPS),
        (GhostMode.CHASE, 20 * FPS),
        (GhostMode.SCATTER, 5 * FPS),
        (GhostMode.CHASE, 20 * FPS),
        (GhostMode.SCATTER, 5 * FPS),
        (GhostMode.CHASE, 1037 * FPS),
        (GhostMode.SCATTER, 1),  # 1/60s reversal pulse
        (GhostMode.CHASE, None),
    ]


# Arcade RGB palette
COLOR_BLACK = (0, 0, 0)
COLOR_WALL = (33, 33, 222)
COLOR_WALL_FLASH = (255, 255, 255)
COLOR_DOOR = (255, 184, 255)
COLOR_PELLET = (255, 184, 151)
COLOR_PACMAN = (255, 255, 0)
COLOR_WHITE = (255, 255, 255)
COLOR_READY = (255, 255, 0)
COLOR_GAME_OVER = (255, 0, 0)
COLOR_SCORE_POPUP = (0, 255, 255)
COLOR_FRIGHT_BLUE = (33, 33, 255)
COLOR_FRIGHT_WHITE = (255, 255, 255)
COLOR_FRIGHT_FACE_BLUE = (255, 184, 151)
COLOR_FRIGHT_FACE_WHITE = (255, 0, 0)

GHOST_COLORS: dict[GhostName, tuple[int, int, int]] = {
    GhostName.BLINKY: (255, 0, 0),
    GhostName.PINKY: (255, 184, 255),
    GhostName.INKY: (0, 255, 255),
    GhostName.CLYDE: (255, 184, 82),
}
