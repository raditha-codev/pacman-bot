"""The 28x31 maze on the 28x36 tile screen, plus precomputed lookup tables.

Tiles are addressed by a single integer index so the simulation never has to
build tuples in its hot loops:

    index = (row << 5) + (col + 2)

The grid is 32 columns wide: the 28 visible columns plus two off-screen
columns on each side that the side tunnel runs through.
"""
from __future__ import annotations

from array import array

COLS, ROWS = 28, 36          # visible tiles (224x288 pixels)
MAZE_TOP = 3                 # first maze row on the screen
GRID_W = 32                  # 28 visible columns + 2 hidden tunnel columns per side
GRID_N = GRID_W * ROWS

UP, LEFT, DOWN, RIGHT = 0, 1, 2, 3   # also the ghosts' tie-break order
DX = (0, -1, 0, 1)
DY = (-1, 0, 1, 0)
DIR_NAMES = ("up", "left", "down", "right")

# '#' wall  '.' dot  'o' energizer  ' ' empty corridor  '-' ghost door
# 'H' ghost house interior  '_' enclosed dead space
LAYOUT = (
    "############################",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o####.#####.##.#####.####o#",
    "#.####.#####.##.#####.####.#",
    "#..........................#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#......##....##....##......#",
    "######.##### ## #####.######",
    "_____#.##### ## #####.#_____",
    "_____#.##          ##.#_____",
    "_____#.## ###--### ##.#_____",
    "######.## #HHHHHH# ##.######",
    "      .   #HHHHHH#   .      ",
    "######.## #HHHHHH# ##.######",
    "_____#.## ######## ##.#_____",
    "_____#.##          ##.#_____",
    "_____#.## ######## ##.#_____",
    "######.## ######## ##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#o..##.......  .......##..o#",
    "###.##.##.########.##.##.###",
    "###.##.##.########.##.##.###",
    "#......##....##....##......#",
    "#.##########.##.##########.#",
    "#.##########.##.##########.#",
    "#..........................#",
    "############################",
)
assert len(LAYOUT) == 31 and all(len(r) == COLS for r in LAYOUT)

TUNNEL_ROW = 17


def idx(col: int, row: int) -> int:
    return (row << 5) + col + 2


def col_of(i: int) -> int:
    return (i & 31) - 2


def row_of(i: int) -> int:
    return i >> 5


def tile_at(px: int, py: int) -> int:
    """Tile index holding pixel (px, py); px may be -16..239 in the tunnel."""
    return ((py >> 3) << 5) + (px >> 3) + 2


def char_at(col: int, row: int) -> str:
    r = row - MAZE_TOP
    if 0 <= r < 31 and 0 <= col < COLS:
        return LAYOUT[r][col]
    if row == TUNNEL_ROW and -2 <= col < COLS + 2:
        return " "
    return "#"


# --- lookup tables ---------------------------------------------------------
OPEN = bytearray(GRID_N)        # walkable by Pac-Man and by ghosts outside the house
PELLET0 = bytearray(GRID_N)     # 1 = dot, 2 = energizer (initial layout)
TUNNEL = bytearray(GRID_N)      # ghosts slow down here
NO_UP = bytearray(GRID_N)       # ghosts may not turn up here in scatter/chase
TX = array("h", [0] * GRID_N)   # column of every index
TY = array("h", [0] * GRID_N)   # row of every index

for _r in range(ROWS):
    for _c in range(-2, COLS + 2):
        _i = idx(_c, _r)
        TX[_i], TY[_i] = _c, _r
        _ch = char_at(_c, _r)
        if _ch in " .o":
            OPEN[_i] = 1
        if _ch == ".":
            PELLET0[_i] = 1
        elif _ch == "o":
            PELLET0[_i] = 2
        if _r == TUNNEL_ROW and (_c <= 5 or _c >= 22):
            TUNNEL[_i] = 1

for _c, _r in ((12, 14), (15, 14), (12, 26), (15, 26)):
    NO_UP[idx(_c, _r)] = 1


def _neighbor(i: int, d: int) -> int:
    c, r = col_of(i) + DX[d], row_of(i) + DY[d]
    if c < -2:
        c = COLS + 1
    elif c > COLS + 1:
        c = -2
    if r < 0 or r >= ROWS:
        return i
    return idx(c, r)


# NEXT[i][d] -> neighbouring index (wraps through the tunnel)
NEXT = tuple(tuple(_neighbor(i, d) for d in range(4)) for i in range(GRID_N))
# EXITS[i] -> open directions out of tile i, in up/left/down/right order
EXITS = tuple(tuple(d for d in range(4) if OPEN[NEXT[i][d]]) for i in range(GRID_N))

OPEN_TILES = tuple(i for i in range(GRID_N) if OPEN[i])
TOTAL_DOTS = sum(1 for v in PELLET0 if v)
INTERSECTIONS = frozenset(i for i in OPEN_TILES if len(EXITS[i]) >= 3)

# --- fixed positions (pixels are actor centre points) -----------------------
# The centre of a tile is its pixel (3, 4): this asymmetry is what gives
# Pac-Man 3 pre-turn pixels from the left but 4 from the right (Dossier).
CX, CY = 3, 4
HOUSE_X = 111                 # between columns 13 and 14
DOOR_Y = 14 * 8 + CY          # 116: row above the door, where ghosts start/exit
HOUSE_Y = 17 * 8 + CY         # 140: middle row of the house
PAC_START = (HOUSE_X, 26 * 8 + CY)
FRUIT_POS = (HOUSE_X, 20 * 8 + CY)
HOUSE_TARGET = (13, 14)       # eyes head for the tile above the door's left half
SCATTER_TARGETS = ((25, 0), (2, 0), (27, 35), (0, 35))  # Blinky Pinky Inky Clyde
GHOST_HOME_X = (HOUSE_X, HOUSE_X, HOUSE_X - 16, HOUSE_X + 16)
DOOR_TILES = (idx(13, 15), idx(14, 15))


def bfs_distances(src: int) -> array:
    """Shortest path length in tiles from src to every open tile (0xFFFF = unreachable)."""
    dist = array("H", [0xFFFF] * GRID_N)
    dist[src] = 0
    frontier = [src]
    while frontier:
        nxt = []
        for t in frontier:
            dn = dist[t] + 1
            for d in EXITS[t]:
                n = NEXT[t][d]
                if dist[n] == 0xFFFF:
                    dist[n] = dn
                    nxt.append(n)
        frontier = nxt
    return dist


_DIST_CACHE: dict[int, array] = {}


def distances_from(src: int) -> array:
    d = _DIST_CACHE.get(src)
    if d is None:
        d = _DIST_CACHE[src] = bfs_distances(src)
    return d
