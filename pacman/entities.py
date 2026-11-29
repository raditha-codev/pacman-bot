"""Pac-Man and ghost entities: movement, cornering and ghost targeting."""
from __future__ import annotations

import math
import random

from .constants import (
    TILE_SIZE, SCREEN_W, SCREEN_H, NO_UP_TILES,
    SCATTER_CORNERS, PELLET_POINTS, ENERGIZER_POINTS,
)
from .maze import Maze, DIRECTIONS, OPPOSITE, TIE_BREAK_ORDER

CENTER = TILE_SIZE / 2.0          # 4.0 px: centre offset of a tile
CORNER_WINDOW = 4.0               # px either side of a tile centre for cornering


def tile_center(tx: int, ty: int):
    return tx * TILE_SIZE + CENTER, ty * TILE_SIZE + CENTER


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ---------------------------------------------------------------------------
# Pac-Man
# ---------------------------------------------------------------------------

class Pacman:
    def __init__(self, maze: Maze):
        self.maze = maze
        self.x = 0.0
        self.y = 0.0
        self.dir = "left"
        self.want = None
        self.speed = 0.0
        self.pause_ticks = 0          # frames stopped after eating a dot
        self.alive = True
        self.reset_position()

    def reset_position(self):
        # Classic start: tile (13, 26) on the corridor below the ghost house,
        # facing left (matches the reference actor start tiles).
        self.x, self.y = tile_center(13, 26)
        self.dir = "left"
        self.want = None
        self.pause_ticks = 0
        self.alive = True

    def tile(self):
        return self.maze.tile_of(self.x, self.y)

    def _open(self, tx: int, ty: int) -> bool:
        return self.maze.is_walkable_pacman(tx, ty)

    def set_direction(self, direction: str):
        """Buffer the next direction intent (one per tick interface)."""
        self.want = direction

    def _nearest_tile(self):
        tx = clamp(int(round((self.x - CENTER) / TILE_SIZE)), 0, SCREEN_W - 1)
        ty = clamp(int(round((self.y - CENTER) / TILE_SIZE)), 0, SCREEN_H - 1)
        return tx, ty

    def _try_turn(self):
        want = self.want
        if want is None or want == self.dir:
            return
        if want == OPPOSITE[self.dir]:
            self.dir = want
            self.want = None
            return
        # Perpendicular turn: rounding to the nearest tile gives the arcade's
        # ~4 px pre/post-turn cornering window.
        tx, ty = self._nearest_tile()
        dx, dy = DIRECTIONS[want]
        if not self._open(tx + dx, ty + dy):
            return
        # Do not turn while still far from this tile's centre along the axis
        # of travel (prevents turning into a corridor we are not entering).
        cx, cy = tile_center(tx, ty)
        if self.dir in ("left", "right"):
            if abs(self.y - cy) > TILE_SIZE:
                return
        else:
            if abs(self.x - cx) > TILE_SIZE:
                return
        self.dir = want
        self.want = None

    def update(self):
        if not self.alive:
            return
        if self.pause_ticks > 0:
            self.pause_ticks -= 1
            return
        self._try_turn()
        self._move()

    def _move(self):
        dx, dy = DIRECTIONS[self.dir]
        step = self.speed
        horizontal = self.dir in ("left", "right")

        if horizontal:
            nx = self.x + dx * step
            ty = self.maze.tile_of(self.x, self.y)[1]
            # tunnel wrap
            if self.maze.is_in_tunnel(ty):
                nx = self.maze.wrap_x(nx)
            lead_tx = int(nx // TILE_SIZE)
            if not self._open(lead_tx, ty):
                # clamp against the wall
                if dx > 0:
                    nx = min(nx, lead_tx * TILE_SIZE - 0.01)
                else:
                    nx = max(nx, (lead_tx + 1) * TILE_SIZE + 0.01)
                ny = self.y
            else:
                lane_y = ty * TILE_SIZE + CENTER
                ny = self.y + clamp(lane_y - self.y, -step, step)
        else:
            ny = self.y + dy * step
            tx = self.maze.tile_of(self.x, self.y)[0]
            lead_ty = int(ny // TILE_SIZE)
            if not self._open(tx, lead_ty):
                if dy > 0:
                    ny = min(ny, lead_ty * TILE_SIZE - 0.01)
                else:
                    ny = max(ny, (lead_ty + 1) * TILE_SIZE + 0.01)
                nx = self.x
            else:
                lane_x = tx * TILE_SIZE + CENTER
                nx = self.x + clamp(lane_x - self.x, -step, step)

        self.x, self.y = nx, ny

    def eat_at_center(self):
        """Consume a pellet/energizer under the tile centre.  Returns
        (points, is_energizer)."""
        tx, ty = self.tile()
        cx, cy = tile_center(tx, ty)
        if abs(self.x - cx) > 2.0 or abs(self.y - cy) > 2.0:
            return 0, False
        if not self.maze.has_pellet(tx, ty):
            return 0, False
        energizer = self.maze.is_energizer(tx, ty)
        self.maze.eat(tx, ty)
        pts = ENERGIZER_POINTS if energizer else PELLET_POINTS
        self.pause_ticks = 3 if energizer else 1
        return pts, energizer


# ---------------------------------------------------------------------------
# Ghost
# ---------------------------------------------------------------------------

class Ghost:
    def __init__(self, name: str, maze: Maze, rng: random.Random):
        assert name in ("blinky", "pinky", "inky", "clyde")
        self.name = name
        self.maze = maze
        self.rng = rng
        # state: house | leaving | normal | eyes | entering
        self.state = "house"
        # frightened flag (per ghost, driven by the global fright timer)
        self.frightened = False
        self.x = 0.0
        self.y = 0.0
        self.dir = "left"
        self.speed = 0.0
        self.dot_counter = 0
        self.dot_limit = 0
        self.reverse_pending = False
        self.eaten_chain = 0              # 0..3 -> 200/400/800/1600
        self.elroy = 0                    # Cruise Elroy level for Blinky
        self.elroy_suspended = False
        self.exit_direction = "left"
        self.leave_delay = 0              # ticks before a house ghost may leave
        self.mode_version_at_entry = 0
        self.reset_position()

    def reset_position(self):
        start = {
            "blinky": (13, 14),   # outside, just above the door
            "pinky": (13, 17),    # house interior
            "inky": (11, 17),
            "clyde": (15, 17),
        }[self.name]
        self.x, self.y = tile_center(*start)
        self.dir = "left"
        self.state = "normal" if self.name == "blinky" else "house"
        self.frightened = False
        self.dot_counter = 0
        self.reverse_pending = False
        self.eaten_chain = 0
        self.elroy = 0
        self.exit_direction = "left"
        self.leave_delay = 0

    def tile(self):
        return self.maze.tile_of(self.x, self.y)

    # -- targeting ---------------------------------------------------------
    def _pac_tile_dir(self, game):
        pm = game.pacman
        return pm.maze.tile_of(pm.x, pm.y) + (pm.dir,)

    def target_tile(self, game):
        mode = "chase" if game.mode == "chase" else "scatter"
        if self.state == "eyes":
            return (13, 14)             # corridor tile above the ghost-house door
        if self.frightened:
            return None                 # random, handled separately
        if self.name == "blinky":
            if mode == "scatter" and self.elroy == 0:
                return SCATTER_CORNERS["blinky"]
            return self._pac_tile_dir(game)[:2]
        if mode == "scatter":
            return SCATTER_CORNERS[self.name]
        ptx, pty, pdir = self._pac_tile_dir(game)
        pdx, pdy = DIRECTIONS[pdir]
        if self.name == "pinky":
            tx, ty = ptx + 4 * pdx, pty + 4 * pdy
            if pdir == "up":
                tx -= 4                # overflow bug
            return tx, ty
        if self.name == "inky":
            itx, ity = ptx + 2 * pdx, pty + 2 * pdy
            if pdir == "up":
                itx -= 2               # overflow bug
            btx, bty = game.ghosts["blinky"].tile()
            return itx + (itx - btx), ity + (ity - bty)
        # clyde
        gtx, gty = self.tile()
        if math.hypot(gtx - ptx, gty - pty) >= 8:
            return ptx, pty
        return SCATTER_CORNERS["clyde"]

    # -- direction choice ----------------------------------------------------
    def _open_dirs(self, tx, ty):
        out = []
        for name in TIE_BREAK_ORDER:
            dx, dy = DIRECTIONS[name]
            if self.maze.is_walkable_ghost(tx + dx, ty + dy):
                out.append(name)
        return out

    def _decision_tile(self):
        """Tile whose centre we are at / about to enter (for decisions)."""
        tx, ty = self.tile()
        cx, cy = tile_center(tx, ty)
        dx, dy = DIRECTIONS[self.dir]
        ahead = (self.x - cx) * dx + (self.y - cy) * dy
        if ahead >= -1e-6:
            tx2, ty2 = tx + dx, ty + dy
            if self.maze.is_walkable_ghost(tx2, ty2):
                return tx2, ty2
        return tx, ty

    def _best_dir(self, tx, ty, open_dirs, target, allow_reverse=False):
        tx_t, ty_t = target
        best, best_d2 = None, None
        for name in TIE_BREAK_ORDER:
            if name not in open_dirs:
                continue
            if not allow_reverse and name == OPPOSITE[self.dir]:
                continue
            dx, dy = DIRECTIONS[name]
            d2 = (tx + dx - tx_t) ** 2 + (ty + dy - ty_t) ** 2
            if best_d2 is None or d2 < best_d2:
                best, best_d2 = name, d2
        if best is None and open_dirs:
            best = open_dirs[0]
        return best if best is not None else self.dir

    def _choose_direction(self, game):
        tx, ty = self._decision_tile()
        open_dirs = self._open_dirs(tx, ty)
        if not open_dirs:
            return self.dir

        if self.state == "eyes":
            return self._best_dir(tx, ty, open_dirs, self.target_tile(game), allow_reverse=True)

        if self.frightened:
            # pseudo-random, clockwise from a random start; no-up ignored.
            choices = [d for d in open_dirs if d != OPPOSITE[self.dir]] or open_dirs
            start = self.rng.randrange(4)
            order = TIE_BREAK_ORDER[start:] + TIE_BREAK_ORDER[:start]
            for d in order:
                if d in choices:
                    return d
            return choices[0]

        target = self.target_tile(game)
        if self.reverse_pending:
            self.reverse_pending = False
            rev = OPPOSITE[self.dir]
            if rev in open_dirs:
                return rev
        allowed = [d for d in open_dirs if d != OPPOSITE[self.dir]] or open_dirs
        if (tx, ty) in NO_UP_TILES:
            no_up = [d for d in allowed if d != "up"]
            if no_up:
                allowed = no_up
        return self._best_dir(tx, ty, allowed, target)

    # -- state updates ------------------------------------------------------
    def release(self, exit_direction="left"):
        self.state = "leaving"
        self.exit_direction = exit_direction

    def eat(self):
        """Pac-Man ate this ghost: become eyes."""
        self.state = "eyes"
        self.frightened = False
        self.reverse_pending = False

    def update(self, game, dt_ticks=1):
        if self.state == "house":
            # revived ghosts re-emerge on their own after a short delay
            if self.leave_delay > 0:
                self.leave_delay -= dt_ticks
                if self.leave_delay <= 0:
                    self.release("left")
            return
        if self.state == "leaving":
            if self.leave_delay > 0:
                self.leave_delay -= dt_ticks
                return
            self._update_leaving()
            return
        if self.state == "entering":
            self._update_entering()
            return
        self._update_maze(game)

    def _update_leaving(self):
        # Align with the door column, rise through the door, and emerge on the
        # corridor above the house (row 14).
        door_cx = tile_center(13, 14)[0]
        emerge_y = tile_center(13, 14)[1]
        if abs(self.x - door_cx) > 1.0:
            self.x += (1 if door_cx > self.x else -1) * self.speed
            return
        if self.y > emerge_y:
            self.y -= self.speed
        else:
            self.state = "normal"
            self.dir = self.exit_direction
            self.x = door_cx
            self.y = emerge_y

    def _update_entering(self):
        seat = {"pinky": (13, 17), "inky": (11, 17), "clyde": (15, 17),
                "blinky": (13, 14)}[self.name]
        sx, sy = tile_center(*seat)
        # descend to the house floor, then sidestep to this ghost's seat
        if abs(self.y - sy) > 2:
            self.y += self.speed
        elif abs(self.x - sx) > 2:
            self.x += (1 if sx > self.x else -1) * self.speed
        else:
            # revived inside the house (Blinky revives outside)
            self.state = "house" if self.name != "blinky" else "normal"
            self.frightened = False
            self.eaten_chain = 0
            self.x, self.y = sx, sy
            self.dir = "left"
            self.leave_delay = 60 if self.name != "blinky" else 0

    def _update_maze(self, game):
        # eyes move faster and beeline; frightened slower
        speed = self.speed
        dx, dy = DIRECTIONS[self.dir]
        nx = self.x + dx * speed
        ny = self.y + dy * speed

        ty = self.maze.tile_of(nx, ny)[1]
        if self.maze.is_in_tunnel(ty):
            nx = self.maze.wrap_x(nx)

        # decide at tile centres
        self._maybe_decide(game)

        tx = self.maze.tile_of(nx, ny)[0]
        ty = self.maze.tile_of(nx, ny)[1]
        if not self.maze.is_walkable_ghost(tx, ty):
            if dx != 0:
                boundary = tx * TILE_SIZE if dx > 0 else (tx + 1) * TILE_SIZE
                nx = min(nx, boundary - 0.01) if dx > 0 else max(nx, boundary + 0.01)
                ny = self.y
            else:
                boundary = ty * TILE_SIZE if dy > 0 else (ty + 1) * TILE_SIZE
                ny = min(ny, boundary - 0.01) if dy > 0 else max(ny, boundary + 0.01)
                nx = self.x
        else:
            if dx != 0:
                lane_y = ty * TILE_SIZE + CENTER
                ny = self.y + clamp(lane_y - self.y, -speed, speed)
            else:
                lane_x = tx * TILE_SIZE + CENTER
                nx = self.x + clamp(lane_x - self.x, -speed, speed)

        if self.maze.is_in_tunnel(self.maze.tile_of(nx, ny)[1]):
            nx = self.maze.wrap_x(nx)
        self.x, self.y = nx, ny

        # eyes arriving at the house door descend into the house
        if self.state == "eyes":
            dtx, dty = self.target_tile(game)
            if self.maze.tile_of(self.x, self.y) == (dtx, dty):
                self.state = "entering"

    def _maybe_decide(self, game):
        tx, ty = self.tile()
        cx, cy = tile_center(tx, ty)
        dx, dy = DIRECTIONS[self.dir]
        ahead = (self.x - cx) * dx + (self.y - cy) * dy
        if -self.speed <= ahead <= self.speed:
            if dx != 0:
                self.x = cx
            else:
                self.y = cy
            new_dir = self._choose_direction(game)
            if new_dir:
                self.dir = new_dir
