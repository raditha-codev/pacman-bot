"""The original maze layout and tile helpers."""

from collections import deque

from .constants import DOWN, LEFT, MAZE_H, MAZE_W, RIGHT, TILE, UP

# 28x31 tiles. '#' is wall, '.' pellet, 'o' power pellet, '-' ghost-house door.
# Spaces outside the left/right tunnel are dead space; spaces inside the maze are legal.
MAP_ROWS = [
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
]

assert len(MAP_ROWS) == MAZE_H
assert all(len(row) == MAZE_W for row in MAP_ROWS)
assert sum(row.count(".") for row in MAP_ROWS) == 240
assert sum(row.count("o") for row in MAP_ROWS) == 4


class Maze:
    def __init__(self):
        self.rows = MAP_ROWS
        self.initial_pellets = {
            (x, y)
            for y, row in enumerate(self.rows)
            for x, ch in enumerate(row)
            if ch == "."
        }
        self.initial_power_pellets = {
            (x, y)
            for y, row in enumerate(self.rows)
            for x, ch in enumerate(row)
            if ch == "o"
        }
        self.reset_pellets()

    def reset_pellets(self):
        self.pellets = set(self.initial_pellets)
        self.power_pellets = set(self.initial_power_pellets)

    def char(self, tile):
        x, y = tile
        if 0 <= x < MAZE_W and 0 <= y < MAZE_H:
            return self.rows[y][x]
        return "#"

    def is_wall(self, tile):
        x, y = tile
        if y == 14 and (x < 0 or x >= MAZE_W):
            return False
        if not (0 <= x < MAZE_W and 0 <= y < MAZE_H):
            return True
        return self.rows[y][x] in "#-"

    def is_legal(self, tile):
        return not self.is_wall(tile)

    def is_intersection(self, tile):
        return len(self.open_neighbors(tile)) >= 3

    def open_neighbors(self, tile, include_reverse=True, current_dir=None):
        x, y = tile
        out = []
        for d in (UP, LEFT, DOWN, RIGHT):
            if not include_reverse and current_dir is not None:
                if d == (-current_dir[0], -current_dir[1]):
                    continue
            nt = (x + d[0], y + d[1])
            # The side tunnel is a wrap-around edge, not an infinite legal row.
            if nt[1] == 14:
                nt = (nt[0] % MAZE_W, nt[1])
            if self.is_legal(nt):
                out.append((d, nt))
        return out

    def neighbors(self, tile):
        return [nt for _, nt in self.open_neighbors(tile)]

    def tile_at_pixel(self, x, y):
        return int(x // TILE), int(y // TILE)

    def center(self, tile):
        x, y = tile
        return x * TILE + TILE / 2, y * TILE + TILE / 2

    def wrapped_x(self, x):
        width = MAZE_W * TILE
        while x < 0:
            x += width
        while x >= width:
            x -= width
        return x

    def bfs_distances(self, start, max_distance=None):
        """Tile-grid distances from start, using legal maze adjacency."""
        dist = {start: 0}
        q = deque([start])
        while q:
            tile = q.popleft()
            nd = dist[tile] + 1
            if max_distance is not None and nd > max_distance:
                continue
            for nb in self.neighbors(tile):
                if nb not in dist:
                    dist[nb] = nd
                    q.append(nb)
        return dist

    def closest_tile(self, start, targets, max_distance=80):
        if not targets:
            return None, None
        dist = self.bfs_distances(start, max_distance=max_distance)
        best = None
        best_d = None
        for target in targets:
            d = dist.get(target)
            if d is not None and (best_d is None or d < best_d):
                best = target
                best_d = d
        return best, best_d

    def first_step_toward(self, start, target):
        """Return direction of a shortest tile path from start to target."""
        if start == target:
            return None
        prev = {start: None}
        q = deque([start])
        while q:
            tile = q.popleft()
            for d, nb in self.open_neighbors(tile):
                if nb in prev:
                    continue
                prev[nb] = (tile, d)
                if nb == target:
                    step = d
                    cur = nb
                    while prev[cur] and prev[cur][0] != start:
                        cur = prev[cur][0]
                        step = prev[cur][1]
                    return step
                q.append(nb)
        return None
