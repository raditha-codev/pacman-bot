"""Maze actors: Pac-Man and the four ghosts."""

from __future__ import annotations

import math
import random

from .constants import (
    DIRECTIONS,
    DOWN,
    HOUSE_DOOR_TILE,
    LEFT,
    OPPOSITE,
    RESTRICTED_UP_TILES,
    RIGHT,
    SCATTER_CORNERS,
    STOP,
    TILE,
    TUNNEL_ROW,
    UP,
)
from .maze import Maze


def add_tile(tile, direction, count=1):
    return tile[0] + direction[0] * count, tile[1] + direction[1] * count


def dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def euclidean(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class Actor:
    def __init__(self, maze: Maze, x: float, y: float, direction=STOP):
        self.maze = maze
        self.x = x
        self.y = y
        self.direction = direction

    @property
    def tile(self):
        return self.maze.tile_at_pixel(self.x, self.y)

    def set_tile_center(self, tile):
        self.x, self.y = self.maze.center(tile)

    def center_distance(self):
        cx, cy = self.maze.center(self.tile)
        return math.hypot(cx - self.x, cy - self.y)

    def wrap(self):
        self.x = self.maze.wrapped_x(self.x)


class PacMan(Actor):
    def __init__(self, maze: Maze):
        super().__init__(maze, 0, 0, LEFT)
        self.desired_direction = LEFT
        self.freeze_frames = 0
        self.corner_direction = None
        self.corner_remaining = 0.0
        self.reset()

    def reset(self):
        # The original start tile is just below the ghost house, facing left.
        self.set_tile_center((14, 23))
        self.direction = LEFT
        self.desired_direction = LEFT
        self.freeze_frames = 0
        self.corner_direction = None
        self.corner_remaining = 0.0

    def set_input(self, direction):
        if direction in DIRECTIONS:
            self.desired_direction = direction

    def _distance_to_center_ahead(self):
        cx, cy = self.maze.center(self.tile)
        if self.direction == LEFT:
            return self.x - cx
        if self.direction == RIGHT:
            return cx - self.x
        if self.direction == UP:
            return self.y - cy
        if self.direction == DOWN:
            return cy - self.y
        return 0.0

    def _snap_perpendicular(self):
        cx, cy = self.maze.center(self.tile)
        if self.direction in (LEFT, RIGHT):
            self.y = cy
        elif self.direction in (UP, DOWN):
            self.x = cx

    def can_travel(self, tile, direction):
        return self.maze.is_legal(add_tile(tile, direction))

    def try_turn(self):
        desired = self.desired_direction
        if desired == self.direction or desired not in DIRECTIONS:
            return False
        if desired == OPPOSITE[self.direction]:
            self.direction = desired
            self.corner_direction = None
            self.corner_remaining = 0.0
            return True

        tile = self.tile
        if not self.can_travel(tile, desired):
            return False

        # Arcade cornering permits turns in a window several pixels before or
        # after the turn center. This implementation uses the same input buffer
        # and a four-pixel pre/post-turn window, then aligns the perpendicular
        # centerline. It preserves the important gameplay effect of taking a
        # turn before exactly reaching the tile center.
        cx, cy = self.maze.center(tile)
        if self.direction in (LEFT, RIGHT):
            delta = cx - self.x
            along = delta if self.direction == RIGHT else -delta
            perp_ok = abs(self.y - cy) <= 0.01
        elif self.direction in (UP, DOWN):
            delta = cy - self.y
            along = delta if self.direction == DOWN else -delta
            perp_ok = abs(self.x - cx) <= 0.01
        else:
            along = 0
            perp_ok = True
        if perp_ok and -3.5 <= along <= 4.0:
            old_direction = self.direction
            self.direction = desired
            self.corner_direction = None
            self.corner_remaining = 0.0
            # A true arcade pre-turn keeps travel along the old axis while
            # adding movement along the new axis, briefly doubling speed at a
            # 45-degree angle. Only the pre-turn half can make forward
            # progress toward the new centerline; late turns simply align.
            if along >= 0 and old_direction in (LEFT, RIGHT) and desired in (UP, DOWN):
                self.corner_direction = old_direction
                self.corner_remaining = abs(cx - self.x)
            elif along >= 0 and old_direction in (UP, DOWN) and desired in (LEFT, RIGHT):
                self.corner_direction = old_direction
                self.corner_remaining = abs(cy - self.y)
            else:
                self._snap_perpendicular()
            return True
        return False

    def update(self, speed, dt):
        if self.freeze_frames > 0:
            self.freeze_frames -= 1
            return
        if self.corner_direction is None:
            self._snap_perpendicular()
        self.try_turn()
        if self.direction == STOP:
            return

        step = speed * dt
        nx = self.x + self.direction[0] * step
        ny = self.y + self.direction[1] * step
        if self.corner_direction is not None and self.corner_remaining > 0:
            corner_step = min(step, self.corner_remaining)
            nx += self.corner_direction[0] * corner_step
            ny += self.corner_direction[1] * corner_step
            self.corner_remaining -= corner_step
            if self.corner_remaining <= 1e-6:
                # The old-axis centerline has been reached; finish the turn.
                tile = self.maze.tile_at_pixel(nx, ny)
                ccx, ccy = self.maze.center(tile)
                if self.direction in (UP, DOWN):
                    nx = ccx
                else:
                    ny = ccy
                self.corner_direction = None
                self.corner_remaining = 0.0

        # Clamp at the center of a tile when the next tile is a wall. Actors in
        # the original are centerline-locked, so this is the stable wall stop.
        next_tile = add_tile(self.tile, self.direction)
        cx, cy = self.maze.center(self.tile)
        if self.maze.is_wall(next_tile):
            if self.direction == LEFT:
                nx = max(nx, cx)
            elif self.direction == RIGHT:
                nx = min(nx, cx)
            elif self.direction == UP:
                ny = max(ny, cy)
            elif self.direction == DOWN:
                ny = min(ny, cy)
        self.x, self.y = nx, ny
        self.wrap()


class Ghost(Actor):
    def __init__(self, maze: Maze, name: str):
        super().__init__(maze, 0, 0, LEFT)
        self.name = name
        self.scatter_tile = SCATTER_CORNERS[name]
        self.state = "house"
        self.dot_counter = 0
        self.house_phase = 0.0
        self.force_release = False
        self.reset()

    def reset(self):
        self.dot_counter = 0
        self.force_release = False
        self.house_phase = 0.0
        self.last_decision_tile = None
        self.exit_right = False
        if self.name == "blinky":
            self.x, self.y = 112.0, 92.0
            self.direction = LEFT
            self.state = "active"
        else:
            self.direction = UP
            self.state = "house"
            if self.name == "pinky":
                self.x, self.y = 112.0, 116.0
            elif self.name == "inky":
                self.x, self.y = 96.0, 116.0
            else:
                self.x, self.y = 128.0, 116.0

    def release(self, preferred_left=True):
        if self.state == "house":
            self.state = "leaving"
            self.exit_direction = LEFT if preferred_left and not self.exit_right else RIGHT

    def target_tile(self, game):
        pac_tile = game.pac.tile
        pac_dir = game.pac.direction
        if self.state == "eyes":
            return HOUSE_DOOR_TILE
        mode = game.ghost_mode
        if mode == "scatter" and not (self.name == "blinky" and game.elroy_level() > 0):
            return self.scatter_tile
        if self.name == "blinky":
            return pac_tile
        if self.name == "pinky":
            target = add_tile(pac_tile, pac_dir, 4)
            if pac_dir == UP:
                target = add_tile(target, LEFT, 4)  # original overflow bug
            return target
        if self.name == "inky":
            intermediate = add_tile(pac_tile, pac_dir, 2)
            if pac_dir == UP:
                intermediate = add_tile(intermediate, LEFT, 2)  # same overflow bug
            blinky = game.ghosts["blinky"].tile
            return (
                intermediate[0] + (intermediate[0] - blinky[0]),
                intermediate[1] + (intermediate[1] - blinky[1]),
            )
        if self.name == "clyde":
            if euclidean(self.tile, pac_tile) >= 8:
                return pac_tile
            return self.scatter_tile
        return pac_tile

    def choose_direction(self, game, target):
        tile = self.tile
        reverse = OPPOSITE.get(self.direction, STOP)
        choices = []
        frightened = game.ghost_mode == "frightened" and self.state == "active"
        for d in DIRECTIONS:
            if d == reverse:
                continue
            if (
                not frightened
                and d == UP
                and tile in RESTRICTED_UP_TILES
                and self.state == "active"
            ):
                continue
            nt = add_tile(tile, d)
            if self.maze.is_legal(nt):
                choices.append((d, nt))
        if not choices:
            nd = reverse
            nt = add_tile(tile, nd)
            if self.maze.is_legal(nt):
                choices.append((nd, nt))
        if not choices:
            return self.direction

        if frightened:
            # The arcade PRNG tries a pseudo-random direction first and then
            # proceeds clockwise until a legal non-reverse direction is found.
            order = [UP, RIGHT, DOWN, LEFT]
            start = game.rng.randrange(4)
            for i in range(4):
                candidate = order[(start + i) % 4]
                for d, _ in choices:
                    if d == candidate:
                        return d
            return choices[0][0]

        best = min(choices, key=lambda item: (dist2(item[1], target), DIRECTIONS.index(item[0])))
        return best[0]

    def near_center(self, tolerance):
        cx, cy = self.maze.center(self.tile)
        return math.hypot(cx - self.x, cy - self.y) <= tolerance

    def snap_center(self):
        self.x, self.y = self.maze.center(self.tile)

    def update_house(self, dt):
        # Inside the pen the ghosts bob up and down in place.
        self.house_phase += dt * 5.0
        base_y = 116.0
        self.y = base_y + math.sin(self.house_phase) * 4.0

    def update_leaving(self, speed, dt):
        step = speed * dt
        target_x = 112.0
        if abs(self.x - target_x) > 0.5:
            self.x += step if self.x < target_x else -step
            return
        self.x = target_x
        self.y -= step
        if self.y <= 92.0:
            self.y = 92.0
            self.state = "active"
            self.direction = getattr(self, "exit_direction", LEFT)
            self.last_decision_tile = None

    def update_entering(self, speed, dt):
        step = speed * dt
        target_x = 112.0
        if abs(self.x - target_x) > 0.5:
            self.x += step if self.x < target_x else -step
            return
        self.x = target_x
        self.y += step
        if self.y >= 116.0:
            self.y = 116.0
            # Once eyes reach the pen the ghost is restored and immediately
            # turns around to leave again; eaten ghosts do not wait on dot counters.
            self.state = "leaving"
            self.release()

    def update_active(self, game, speed, dt):
        remaining = speed * dt
        if self.state == "eyes" and self.tile in ((13, 11), (14, 11)) and abs(self.x - 112) < TILE:
            self.state = "entering"
            return

        # Move in centerline segments. If this tick crosses a tile center,
        # consume only the distance needed to reach it, make the arcade-style
        # direction decision there, and carry the leftover distance into the
        # newly chosen direction. This avoids tolerance-dependent missed turns
        # at fractional speeds and preserves exact total distance per tick.
        while remaining > 1e-9:
            if self.direction == STOP:
                break
            tile = self.tile
            cx, cy = self.maze.center(tile)
            dx, dy = self.direction
            distance_to_center = (cx - self.x) * dx + (cy - self.y) * dy
            if (
                tile != self.last_decision_tile
                and -1e-9 <= distance_to_center <= remaining
                and (abs(cx - self.x) > 1e-9 or abs(cy - self.y) > 1e-9)
            ):
                travel = max(0.0, distance_to_center)
                self.x += dx * travel
                self.y += dy * travel
                remaining -= travel
                self.snap_center()
                target = self.target_tile(game)
                self.direction = self.choose_direction(game, target)
                self.last_decision_tile = tile
                continue

            self.x += dx * remaining
            self.y += dy * remaining
            remaining = 0.0
        self.wrap()

    def update(self, game, speed, dt):
        if self.state == "house":
            self.update_house(dt)
        elif self.state == "leaving":
            self.update_leaving(speed, dt)
        elif self.state == "entering":
            self.update_entering(speed, dt)
        else:
            self.update_active(game, speed, dt)

    def in_tunnel(self):
        return self.tile[1] == TUNNEL_ROW and (self.tile[0] <= 5 or self.tile[0] >= 22)
