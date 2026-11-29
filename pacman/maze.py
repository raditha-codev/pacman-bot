from collections import deque

from .constants import Direction, SCREEN_WIDTH, TILE_SIZE


Tile = tuple[int, int]
Pixel = tuple[int, int]
MAZE_TOP = 3
TUNNEL_ROW = 17
PACMAN_START = (14 * TILE_SIZE, 26 * TILE_SIZE + TILE_SIZE // 2)
FRUIT_POSITION = (14 * TILE_SIZE, 20 * TILE_SIZE + TILE_SIZE // 2)
RESTRICTED_TILES = frozenset({(12, 14), (15, 14), (12, 26), (15, 26)})

MAZE_ROWS = (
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
    "     #.##### ## #####.#     ",
    "     #.##          ##.#     ",
    "     #.## ###--### ##.#     ",
    "######.## #      # ##.######",
    "      .   #      #   .      ",
    "######.## #      # ##.######",
    "     #.## ######## ##.#     ",
    "     #.##          ##.#     ",
    "     #.## ######## ##.#     ",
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
MAZE_WIDTH = SCREEN_WIDTH // TILE_SIZE
MAZE_HEIGHT = len(MAZE_ROWS)


def tile_center(tile: Tile) -> Pixel:
    x, y = tile
    return x * TILE_SIZE + TILE_SIZE // 2, y * TILE_SIZE + TILE_SIZE // 2


def pixel_tile(position: Pixel) -> Tile:
    x, y = position
    return x // TILE_SIZE, y // TILE_SIZE


def neighbor(tile: Tile, direction: Direction) -> Tile:
    x, y = tile
    dx, dy = direction.value
    nx, ny = x + dx, y + dy
    if y == ny == TUNNEL_ROW:
        nx %= MAZE_WIDTH
    return nx, ny


def in_tunnel(tile: Tile) -> bool:
    x, y = tile
    return y == TUNNEL_ROW and (x <= 5 or x >= 22)


class Maze:
    def __init__(self, rows: tuple[str, ...] = MAZE_ROWS):
        if len(rows) != MAZE_HEIGHT or any(len(row) != MAZE_WIDTH for row in rows):
            raise ValueError("maze must be 28 columns by 31 rows")
        if any(set(row) - set("#.o- ") for row in rows):
            raise ValueError("unknown maze tile")

        self.rows = tuple(rows)
        tiles = {
            (x, y): char
            for y, row in enumerate(rows, start=MAZE_TOP)
            for x, char in enumerate(row)
        }
        self.walls = frozenset(tile for tile, char in tiles.items() if char == "#")
        self.pellets = frozenset(tile for tile, char in tiles.items() if char == ".")
        self.energizers = frozenset(tile for tile, char in tiles.items() if char == "o")
        self.door = frozenset(tile for tile, char in tiles.items() if char == "-")
        self.house = frozenset(
            (x, y) for y in range(16, 19) for x in range(11, 17) if tiles[x, y] == " "
        )
        corridors = tiles.keys() - self.walls - self.door - self.house
        start = pixel_tile(PACMAN_START)
        if start not in corridors:
            raise ValueError("Pac-Man needs a walkable start tile")

        floor = {start}
        queue = deque([start])
        while queue:
            tile = queue.popleft()
            for direction in Direction:
                adjacent = neighbor(tile, direction)
                if adjacent in corridors and adjacent not in floor:
                    floor.add(adjacent)
                    queue.append(adjacent)
        if not (self.pellets | self.energizers) <= floor:
            raise ValueError("maze contains unreachable dots")
        self.floor = frozenset(floor)
        self.ghost_floor = self.floor | self.house | self.door

    def walkable(self, tile: Tile, *, allow_house: bool = False) -> bool:
        return tile in (self.ghost_floor if allow_house else self.floor)

    def can_move(self, tile: Tile, direction: Direction, *, allow_house: bool = False) -> bool:
        return self.walkable(neighbor(tile, direction), allow_house=allow_house)


ARCADE_MAZE = Maze()
