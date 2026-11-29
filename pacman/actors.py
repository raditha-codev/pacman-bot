"""Pac-Man and ghost actors: pixel-level movement on the tile grid."""
from .maze import (TILE, CENTER, UP, LEFT, DOWN, RIGHT, DIRS, CLOCKWISE, opposite,
                   NO_UP_TILES, TUNNEL_ROW, TUNNEL_X, EYES_TARGET, HOUSE_DOOR_X,
                   HOUSE_EXIT_Y, HOUSE_MID_Y, wrap_tile)
from . import tables

WRAP_MIN, WRAP_SPAN = -8, 240  # x range for the side tunnel: tiles -1..28


def wrap_x(x):
    if x < WRAP_MIN:
        return x + WRAP_SPAN
    if x >= WRAP_MIN + WRAP_SPAN:
        return x - WRAP_SPAN
    return x


class SpeedAccumulator:
    """Integer accumulator turning a speed percentage into whole pixel steps per frame."""

    def __init__(self):
        self.acc = 0

    def steps(self, pct):
        self.acc += pct * tables.SPEED_NUM
        n = self.acc // tables.SPEED_DEN
        self.acc -= n * tables.SPEED_DEN
        return n


class Actor:
    def __init__(self, x, y, d):
        self.x, self.y, self.dir = x, y, d
        self.speed = SpeedAccumulator()

    @property
    def tile(self):
        return (self.x // TILE, self.y // TILE)

    def offset(self):
        """Pixel offset of the centre point from its tile centre."""
        return self.x % TILE - CENTER, self.y % TILE - CENTER

    def at_center(self):
        return self.x % TILE == CENTER and self.y % TILE == CENTER


class PacMan(Actor):
    def __init__(self, x, y):
        super().__init__(x, y, LEFT)
        self.want = None      # buffered joystick intent
        self.moving = True
        self.pause = 0        # frames left to stand still after eating

    def step(self, maze):
        """Advance one pixel. Returns True if Pac-Man moved."""
        tx, ty = self.tile
        ox, oy = self.offset()
        want = self.want
        if want is not None and want != self.dir:
            if want == opposite(self.dir):
                self.dir = want
            elif maze.open(tx + want[0], ty + want[1]):
                self.dir = want  # pre-turn / post-turn: cornering
        dx, dy = self.dir
        moved = False
        # main axis
        along = ox if dx else oy
        sign = dx if dx else dy
        blocked = not maze.open(tx + dx, ty + dy) and along * sign >= 0
        if not blocked:
            self.x += dx
            self.y += dy
            moved = True
        # perpendicular axis: drift toward the centre line (diagonal cornering)
        perp = oy if dx else ox
        if perp:
            step = -1 if perp > 0 else 1
            if dx:
                self.y += step
            else:
                self.x += step
            moved = True
        self.x = wrap_x(self.x)
        self.moving = moved
        return moved


# Ghost states
HOUSE, EXITING, ACTIVE, EYES, ENTERING = "house", "exiting", "active", "eyes", "entering"

SCATTER_TARGETS = {"blinky": (25, 0), "pinky": (2, 0), "inky": (27, 35), "clyde": (0, 35)}
HOME_X = {"blinky": HOUSE_DOOR_X, "pinky": HOUSE_DOOR_X,
          "inky": HOUSE_DOOR_X - 16, "clyde": HOUSE_DOOR_X + 16}


def dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def ahead(tile, d, n):
    """Tile n steps ahead in direction d, reproducing the arcade 'up' overflow bug."""
    x, y = tile[0] + d[0] * n, tile[1] + d[1] * n
    if d == UP:
        x -= n
    return (x, y)


def chase_target(name, pac_tile, pac_dir, blinky_tile, ghost_tile):
    if name == "blinky":
        return pac_tile
    if name == "pinky":
        return ahead(pac_tile, pac_dir, 4)
    if name == "inky":
        px, py = ahead(pac_tile, pac_dir, 2)
        return (2 * px - blinky_tile[0], 2 * py - blinky_tile[1])
    # clyde: chase when 8 or more tiles away (Dossier), otherwise his scatter corner
    if dist2(ghost_tile, pac_tile) >= 64:
        return pac_tile
    return SCATTER_TARGETS["clyde"]


def choose_direction(maze, tile, dir_in, target, frightened=False, rng=None, no_up_rule=True):
    """Direction a ghost takes when it reaches `tile`, having entered it moving `dir_in`."""
    back = opposite(dir_in)
    options = []
    for d in DIRS:
        if d == back:
            continue
        nt = wrap_tile(tile[0] + d[0], tile[1] + d[1])
        if not maze.open(*nt):
            continue
        if d == UP and no_up_rule and not frightened and tile in NO_UP_TILES:
            continue
        options.append((d, nt))
    if not options:
        return back
    if frightened and rng is not None:
        start = CLOCKWISE.index(rng.direction())
        valid = {d for d, _ in options}
        for i in range(4):
            d = CLOCKWISE[(start + i) % 4]
            if d in valid:
                return d
    best = None
    for d, nt in options:  # DIRS order gives the up > left > down > right tie-break
        dd = dist2(nt, target)
        if best is None or dd < best[0]:
            best = (dd, d)
    return best[1]


class FrightRNG:
    """Arcade-style PRNG for frightened ghosts: an LCG over 13 bits, reset every level/life.

    The arcade indexes ROM bytes with this value; we cannot copy the ROM, so the low bits of
    a fixed integer hash of (seed, state) pick the first direction to try instead.
    """

    def __init__(self, seed=0):
        self.seed = seed & 0xFFFF
        self.reset()

    def reset(self):
        self.state = 0

    def direction(self):
        self.state = (self.state * 5 + 1) & 0x1FFF
        h = (self.state ^ (self.seed << 13)) * 2654435761 & 0xFFFFFFFF
        return CLOCKWISE[(h >> 16) & 3]


class Ghost(Actor):
    def __init__(self, name):
        super().__init__(0, 0, LEFT)
        self.name = name
        self.scatter_target = SCATTER_TARGETS[name]
        self.home_x = HOME_X[name]
        self.dot_counter = 0
        self.reset()

    def reset(self):
        """Position at the start of a level or after a life is lost."""
        if self.name == "blinky":
            self.x, self.y, self.state, self.dir = HOUSE_DOOR_X, HOUSE_EXIT_Y, ACTIVE, LEFT
        else:
            self.x, self.y, self.state = self.home_x, HOUSE_MID_Y, HOUSE
            self.dir = DOWN if self.name == "pinky" else UP
        self.frightened = False
        self.reverse_pending = False
        self.exit_right = False
        self.turn = None
        self.plan = None
        self.speed = SpeedAccumulator()
        self.target = self.scatter_target
        if self.state == ACTIVE:
            self.begin_maze(None)

    @property
    def in_house(self):
        return self.state in (HOUSE, EXITING)

    def begin_maze(self, game):
        """Called when the ghost is on the exit tile, above the door, ready to move left/right."""
        self.state = ACTIVE
        self.dir = RIGHT if self.exit_right else LEFT
        self.exit_right = False
        self.turn = self.dir
        if game is not None:
            self.target = game.ghost_target(self)
            nxt = wrap_tile(self.tile[0] + self.dir[0], self.tile[1] + self.dir[1])
            self.plan = choose_direction(game.maze, nxt, self.dir, self.target,
                                         self.frightened, game.fright_rng)
        else:
            self.plan = LEFT

    def on_enter_tile(self, game):
        tile = self.tile
        if self.state == EYES and tile in (EYES_TARGET, (EYES_TARGET[0] + 1, EYES_TARGET[1])):
            self.state = ENTERING
            return
        self.target = game.ghost_target(self)
        fr = self.frightened and self.state == ACTIVE
        if self.reverse_pending and self.state == ACTIVE:
            self.reverse_pending = False
            self.dir = opposite(self.dir)
            self.turn = None
            nxt = wrap_tile(tile[0] + self.dir[0], tile[1] + self.dir[1])
            self.plan = choose_direction(game.maze, nxt, self.dir, self.target, fr, game.fright_rng)
            return
        self.turn = self.plan if self.plan is not None else self.dir
        nxt = wrap_tile(tile[0] + self.turn[0], tile[1] + self.turn[1])
        self.plan = choose_direction(game.maze, nxt, self.turn, self.target, fr, game.fright_rng)

    def step(self, game):
        """Advance one pixel according to the current state."""
        if self.state in (ACTIVE, EYES):
            old = self.tile
            self.x = wrap_x(self.x + self.dir[0])
            self.y += self.dir[1]
            if self.tile != old:
                self.on_enter_tile(game)
            if self.state in (ACTIVE, EYES) and self.turn is not None and self.at_center():
                self.dir = self.turn
                self.turn = None
        elif self.state == HOUSE:
            # bob up and down
            if self.y <= HOUSE_MID_Y - 4:
                self.dir = DOWN
            elif self.y >= HOUSE_MID_Y + 4:
                self.dir = UP
            if self.dir not in (UP, DOWN):
                self.dir = UP
            self.y += self.dir[1]
        elif self.state == EXITING:
            if self.x != HOUSE_DOOR_X:
                if self.y != HOUSE_MID_Y:
                    self.dir = DOWN if self.y < HOUSE_MID_Y else UP
                    self.y += self.dir[1]
                else:
                    self.dir = RIGHT if self.x < HOUSE_DOOR_X else LEFT
                    self.x += self.dir[0]
            elif self.y > HOUSE_EXIT_Y:
                self.dir = UP
                self.y -= 1
            else:
                self.begin_maze(game)
        elif self.state == ENTERING:
            if self.y == HOUSE_EXIT_Y and self.x != HOUSE_DOOR_X:
                self.dir = RIGHT if self.x < HOUSE_DOOR_X else LEFT
                self.x += self.dir[0]
            elif self.y < HOUSE_MID_Y:
                self.dir = DOWN
                self.y += 1
            elif self.x != self.home_x:
                self.dir = RIGHT if self.x < self.home_x else LEFT
                self.x += self.dir[0]
            else:
                self.state = HOUSE
                self.frightened = False
                self.dir = UP
                game.on_ghost_revived(self)

    def in_tunnel(self):
        tx, ty = self.tile
        return ty == TUNNEL_ROW and tx in TUNNEL_X
