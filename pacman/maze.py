"""Original 1980 arcade Pac-Man 28x31 maze layout and tile queries."""

from __future__ import annotations

from pacman.constants import (
    GRID_COLS,
    MAZE_ROWS,
    MAZE_TOP_ROW,
    RESTRICTED_UP_TILES,
    TILE_SIZE,
    TUNNEL_ROW,
    TUNNEL_SLOW_COLS,
)

# Original 28x31 arcade Pac-Man maze (placed at screen rows 3..33).
# Legend:
#   '#' = wall
#   '.' = regular pellet (240 total)
#   'o' = power pellet / energizer (4 total)
#   '-' = ghost house door
#   '=' = ghost house interior
#   ' ' = empty walkable corridor (or exterior side tunnel void)
RAW_MAZE_LAYOUT: tuple[str, ...] = (
    "############################",  # maze 0  (screen 3)
    "#............##............#",  # maze 1  (screen 4)
    "#.####.#####.##.#####.####.#",  # maze 2  (screen 5)
    "#o####.#####.##.#####.####o#",  # maze 3  (screen 6)
    "#.####.#####.##.#####.####.#",  # maze 4  (screen 7)
    "#..........................#",  # maze 5  (screen 8)
    "#.####.##.########.##.####.#",  # maze 6  (screen 9)
    "#.####.##.########.##.####.#",  # maze 7  (screen 10)
    "#......##....##....##......#",  # maze 8  (screen 11)
    "######.##### ## #####.######",  # maze 9  (screen 12)
    "     #.##### ## #####.#     ",  # maze 10 (screen 13)
    "     #.##          ##.#     ",  # maze 11 (screen 14)
    "     #.## ###--### ##.#     ",  # maze 12 (screen 15)
    "######.## #======# ##.######",  # maze 13 (screen 16)
    "      .   #======#   .      ",  # maze 14 (screen 17) - side tunnel
    "######.## #======# ##.######",  # maze 15 (screen 18)
    "     #.## ######## ##.#     ",  # maze 16 (screen 19)
    "     #.##          ##.#     ",  # maze 17 (screen 20)
    "     #.## ######## ##.#     ",  # maze 18 (screen 21)
    "######.## ######## ##.######",  # maze 19 (screen 22)
    "#............##............#",  # maze 20 (screen 23)
    "#.####.#####.##.#####.####.#",  # maze 21 (screen 24)
    "#.####.#####.##.#####.####.#",  # maze 22 (screen 25)
    "#o..##.......  .......##..o#",  # maze 23 (screen 26)
    "###.##.##.########.##.##.###",  # maze 24 (screen 27)
    "###.##.##.########.##.##.###",  # maze 25 (screen 28)
    "#......##....##....##......#",  # maze 26 (screen 29)
    "#.##########.##.##########.#",  # maze 27 (screen 30)
    "#.##########.##.##########.#",  # maze 28 (screen 31)
    "#..........................#",  # maze 29 (screen 32)
    "############################",  # maze 30 (screen 33)
)

assert len(RAW_MAZE_LAYOUT) == MAZE_ROWS
assert all(len(row) == GRID_COLS for row in RAW_MAZE_LAYOUT)


def px_to_tile(x: float, y: float) -> tuple[int, int]:
    """Convert pixel center coordinates to screen tile (col, row)."""
    return int(x // TILE_SIZE), int(y // TILE_SIZE)


def tile_center_px(col: int, row: int) -> tuple[float, float]:
    """Return pixel center of screen tile (col, row)."""
    return col * TILE_SIZE + TILE_SIZE / 2.0, row * TILE_SIZE + TILE_SIZE / 2.0


def wrap_col(col: int) -> int:
    """Wrap horizontal tile column around the 28-column tunnel."""
    return col % GRID_COLS


class Maze:
    """Holds static maze geometry and mutable pellet/power-pellet state."""

    def __init__(self) -> None:
        self._grid: list[list[str]] = []
        self.pellets: set[tuple[int, int]] = set()
        self.power_pellets: set[tuple[int, int]] = set()
        self.total_dots: int = 0
        self.reset_pellets()

    def reset_pellets(self) -> None:
        """Restore all 240 pellets and 4 power pellets."""
        self._grid = [list(row) for row in RAW_MAZE_LAYOUT]
        self.pellets.clear()
        self.power_pellets.clear()
        for maze_r, row_str in enumerate(RAW_MAZE_LAYOUT):
            screen_r = maze_r + MAZE_TOP_ROW
            for col, ch in enumerate(row_str):
                if ch == ".":
                    self.pellets.add((col, screen_r))
                elif ch == "o":
                    self.power_pellets.add((col, screen_r))
        self.total_dots = len(self.pellets) + len(self.power_pellets)

    @property
    def dots_remaining(self) -> int:
        return len(self.pellets) + len(self.power_pellets)

    @property
    def dots_eaten(self) -> int:
        return self.total_dots - self.dots_remaining

    def raw_char(self, col: int, row: int) -> str:
        """Return the static layout character at screen tile (col, row)."""
        maze_r = row - MAZE_TOP_ROW
        if maze_r < 0 or maze_r >= MAZE_ROWS:
            return "#"
        if row == TUNNEL_ROW and (col < 0 or col >= GRID_COLS):
            return " "
        if col < 0 or col >= GRID_COLS:
            return "#"
        return RAW_MAZE_LAYOUT[maze_r][col]

    def is_wall(self, col: int, row: int) -> bool:
        return self.raw_char(col, row) == "#"

    def is_door(self, col: int, row: int) -> bool:
        return self.raw_char(col, row) == "-"

    def is_house_interior(self, col: int, row: int) -> bool:
        return self.raw_char(col, row) == "="

    def is_tunnel_tile(self, col: int, row: int) -> bool:
        """Return True if a ghost on (col, row) suffers the tunnel slowdown."""
        if row != TUNNEL_ROW:
            return False
        return col < 0 or col >= GRID_COLS or col in TUNNEL_SLOW_COLS

    def is_restricted_up(self, col: int, row: int) -> bool:
        """Return True if ghosts cannot turn UP from (col, row) in scatter/chase."""
        return (col, row) in RESTRICTED_UP_TILES

    def is_walkable_for_pacman(self, col: int, row: int) -> bool:
        """Return True if Pac-Man can enter screen tile (col, row)."""
        if row == TUNNEL_ROW and (col < 0 or col >= GRID_COLS):
            return True
        maze_r = row - MAZE_TOP_ROW
        if maze_r < 0 or maze_r >= MAZE_ROWS or col < 0 or col >= GRID_COLS:
            return False
        ch = RAW_MAZE_LAYOUT[maze_r][col]
        if ch in ("#", "-", "="):
            return False
        # Exclude exterior void beside the ghost-house boxes (not row 17 tunnel)
        if row != TUNNEL_ROW and ch == " " and (col < 5 or col > 22):
            return False
        return True

    def is_walkable_for_ghost(self, col: int, row: int, allow_door: bool = False) -> bool:
        """Return True if a ghost can enter screen tile (col, row)."""
        if allow_door and (self.is_door(col, row) or self.is_house_interior(col, row)):
            return True
        return self.is_walkable_for_pacman(col, row)

    def eat_dot(self, col: int, row: int) -> str | None:
        """Consume a pellet or power pellet at (col, row). Returns 'pellet', 'power', or None."""
        tile = (col, row)
        if tile in self.pellets:
            self.pellets.remove(tile)
            return "pellet"
        if tile in self.power_pellets:
            self.power_pellets.remove(tile)
            return "power"
        return None

    def walkable_tiles(self) -> list[tuple[int, int]]:
        """Return all screen tiles walkable by Pac-Man inside 0..27 x 3..33."""
        tiles: list[tuple[int, int]] = []
        for maze_r in range(MAZE_ROWS):
            row = maze_r + MAZE_TOP_ROW
            for col in range(GRID_COLS):
                if self.is_walkable_for_pacman(col, row):
                    tiles.append((col, row))
        return tiles
