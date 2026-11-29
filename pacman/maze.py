"""Maze representation and walkability queries."""
from __future__ import annotations

from .constants import MAZE_ROWS, SCREEN_W, SCREEN_H, NO_UP_TILES, TUNNEL_ROW

# Tile characters that Pac-Man can occupy.
_PELLET = "."
_ENERGIZER = "o"
_PATH = " "
_DOOR = "-"


class Maze:
    def __init__(self):
        self.rows = list(MAZE_ROWS)
        assert len(self.rows) == SCREEN_H
        assert all(len(r) == SCREEN_W for r in self.rows)
        # pellet grid: True while a pellet/energizer is still present.
        self.pellets = [[self.rows[y][x] in (_PELLET, _ENERGIZER)
                         for x in range(SCREEN_W)] for y in range(SCREEN_H)]
        self.energizers = [[self.rows[y][x] == _ENERGIZER
                            for x in range(SCREEN_W)] for y in range(SCREEN_H)]

    # -- static geometry -------------------------------------------------
    @staticmethod
    def is_wall_char(ch: str) -> bool:
        return ch in "#|_"

    def char_at(self, x: int, y: int) -> str:
        if x < 0 or x >= SCREEN_W or y < 0 or y >= SCREEN_H:
            return "_"
        return self.rows[y][x]

    def is_walkable_pacman(self, x: int, y: int) -> bool:
        """Pac-Man may enter pellet/path tiles (not walls, void or the door)."""
        return self.char_at(x, y) in (_PELLET, _ENERGIZER, _PATH)

    def is_walkable_ghost(self, x: int, y: int) -> bool:
        """Ghosts roam the same corridors as Pac-Man.  The ghost-house door
        and interior floor are only traversed by scripted house/eyes movement,
        never by free pathfinding, so they are excluded here."""
        return self.char_at(x, y) in (_PELLET, _ENERGIZER, _PATH)

    def is_in_tunnel(self, y: int) -> bool:
        return y == TUNNEL_ROW

    def wrap_x(self, x: float) -> float:
        """Wrap a pixel x coordinate across the side tunnels."""
        w = SCREEN_W * 8
        while x < 0:
            x += w
        while x >= w:
            x -= w
        return x

    def tile_of(self, px: float, py: float):
        """Tile coordinates (col, row) containing a pixel position."""
        return int(px // 8), int(py // 8)

    # -- dynamic pellets -------------------------------------------------
    def has_pellet(self, x: int, y: int) -> bool:
        return self.pellets[y][x]

    def is_energizer(self, x: int, y: int) -> bool:
        return self.energizers[y][x]

    def eat(self, x: int, y: int):
        self.pellets[y][x] = False

    def pellets_remaining(self) -> int:
        return sum(sum(row) for row in self.pellets)

    def dots_eaten_total(self, initial: int) -> int:
        return initial - self.pellets_remaining()


def neighbors4(x: int, y: int, walkable):
    """Yield (nx, ny, direction) for the four cardinal neighbours that are
    walkable according to the ``walkable(x, y)`` predicate."""
    for dx, dy, name in ((0, -1, "up"), (-1, 0, "left"), (0, 1, "down"), (1, 0, "right")):
        nx, ny = x + dx, y + dy
        if walkable(nx, ny):
            yield nx, ny, name


# Direction vectors keyed by name; order matters for tie-breaking.
DIRECTIONS = {
    "up": (0, -1),
    "left": (-1, 0),
    "down": (0, 1),
    "right": (1, 0),
}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}
# The original's distance tie-break order: up, left, down, right.
TIE_BREAK_ORDER = ["up", "left", "down", "right"]
