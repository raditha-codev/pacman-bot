"""The original 28x31 maze, placed on the 28x36-tile (224x288 px) arcade screen."""

TILE = 8
COLS, ROWS = 28, 36
SCREEN_W, SCREEN_H = COLS * TILE, ROWS * TILE
MAZE_TOP = 3  # three HUD rows above the maze

# '#' wall, '.' dot, 'o' energizer, '-' ghost-house door, ' ' empty legal/dead space.
LAYOUT = [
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
    "######.##### ## #####.######",
    "######.##          ##.######",
    "######.## ###--### ##.######",
    "######.## #      # ##.######",
    "      .   #      #   .      ",
    "######.## #      # ##.######",
    "######.## ######## ##.######",
    "######.##          ##.######",
    "######.## ######## ##.######",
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
]

UP, LEFT, DOWN, RIGHT = (0, -1), (-1, 0), (0, 1), (1, 0)
DIRS = (UP, LEFT, DOWN, RIGHT)           # ghost tie-break order
CLOCKWISE = (UP, RIGHT, DOWN, LEFT)      # frightened fallback order
DIR_NAMES = {UP: "up", LEFT: "left", DOWN: "down", RIGHT: "right"}


def opposite(d):
    return (-d[0], -d[1])


TUNNEL_ROW = 14 + MAZE_TOP
# Tunnel slow zones (screen tiles) for ghosts.
TUNNEL_X = set(range(-2, 6)) | set(range(22, 30))
# Ghosts may not turn up from these tiles in scatter/chase.
NO_UP_TILES = {(12, 14), (15, 14), (12, 26), (15, 26)}
DOOR_TILES = {(13, 15), (14, 15)}
EYES_TARGET = (13, 14)
FRUIT_TILE = (13, 20)

# Pixel coordinates of actor centre points. Tile centre is offset (3, 3) inside each tile.
CENTER = 3


def tile_center(tx, ty):
    return tx * TILE + CENTER, ty * TILE + CENTER


HOUSE_DOOR_X = 13 * TILE + 7       # 111: between tiles 13 and 14
HOUSE_EXIT_Y = 14 * TILE + CENTER  # 115: row just above the door
HOUSE_MID_Y = 17 * TILE + 3        # 139: ghosts bob around here
PACMAN_START = (HOUSE_DOOR_X, 26 * TILE + CENTER)


class Maze:
    def __init__(self):
        self.walls = set()
        self.dots = set()
        self.energizers = set()
        for r, row in enumerate(LAYOUT):
            assert len(row) == 28, (r, len(row))
            for c, ch in enumerate(row):
                pos = (c, r + MAZE_TOP)
                if ch in "#-":
                    self.walls.add(pos)
                elif ch == ".":
                    self.dots.add(pos)
                elif ch == "o":
                    self.energizers.add(pos)
        self.initial_dots = frozenset(self.dots)
        self.initial_energizers = frozenset(self.energizers)
        self.total = len(self.dots) + len(self.energizers)

    def reset(self):
        self.dots = set(self.initial_dots)
        self.energizers = set(self.initial_energizers)

    def dots_left(self):
        return len(self.dots) + len(self.energizers)

    def is_wall(self, tx, ty):
        if ty == TUNNEL_ROW and (tx < 0 or tx >= COLS):
            return False
        if tx < 0 or tx >= COLS or ty < MAZE_TOP or ty >= MAZE_TOP + len(LAYOUT):
            return True
        return (tx, ty) in self.walls

    def open(self, tx, ty):
        return not self.is_wall(tx, ty)

    def exits(self, tile):
        return [d for d in DIRS if self.open(tile[0] + d[0], tile[1] + d[1])]


def wrap_tile(tx, ty):
    """Normalise a tunnel tile to the -1..28 band."""
    if tx < -1:
        tx += 30
    elif tx > 28:
        tx -= 30
    return tx, ty
