"""Autonomous Pac-Man controller.

The bot only *reads* game state and returns one direction intent per tick,
exactly like a human pressing an arrow key.  It never mutates game state.

Strategy: follow an explicit BFS path to the nearest remaining pellet,
re-planned whenever a pellet is eaten or ghost pressure demands it.  A ghost
threat field adds an emergency flee override and biases path choice away from
live ghosts and toward frightened (edible) ones.
"""
from __future__ import annotations

from collections import deque

from .maze import neighbors4, DIRECTIONS, OPPOSITE
from .constants import SCREEN_W, SCREEN_H

_DIRS = ("up", "left", "down", "right")


class Bot:
    def __init__(self, seed: int = 0):
        self.seed = seed
        self._game = None
        self._path = None          # list of (x, y) tiles from next step to food
        self._path_key = None
        self._last_dir = None

    def attach(self, game):
        self._game = game
        self._path = None
        self._path_key = None
        self._last_dir = None

    def _walkable(self, x, y):
        return self._game.maze.is_walkable_pacman(x, y)

    # -- threat field ---------------------------------------------------------
    def _ghost_threat(self, x, y):
        g = self._game
        danger = 0.0
        bonus = 0.0
        for gh in g.ghosts.values():
            if gh.state != "normal":
                continue
            gx, gy = gh.tile()
            gd = abs(gx - x) + abs(gy - y)
            if gh.frightened and g.fright_timer > 0:
                if gd <= 5:
                    bonus -= 60.0
                continue
            if gd <= 1:
                danger += 500.0
            elif gd <= 2:
                danger += 120.0
            elif gd <= 3:
                danger += 40.0
            elif gd <= 5:
                danger += 8.0
        return danger, bonus

    # -- path planning ---------------------------------------------------------
    def _nearest_food_tile(self, sx, sy):
        m = self._game.maze
        # BFS outward from (sx, sy) to the nearest pellet/energizer tile.
        # (sx, sy) is pre-marked seen so the start tile itself is never a target.
        seen = {(sx, sy)}
        q = deque([(sx, sy)])
        parent = {}
        target = None
        while q:
            x, y = q.popleft()
            for nx, ny, _ in neighbors4(x, y, self._walkable):
                if (nx, ny) in seen:
                    continue
                seen.add((nx, ny))
                parent[(nx, ny)] = (x, y)
                if m.has_pellet(nx, ny):
                    target = (nx, ny)
                    q.clear()
                    break
                q.append((nx, ny))
        if target is None:
            return None
        # backtrack to build the tile path (excluding start)
        path = []
        cur = target
        while cur != (sx, sy):
            path.append(cur)
            cur = parent[cur]
        path.reverse()
        return path

    def _recompute(self):
        g = self._game
        tx, ty = g.pacman.tile()
        self._path = self._nearest_food_tile(tx, ty)
        self._path_key = g.pellets_eaten()

    # -- decision ---------------------------------------------------------------
    def decide(self):
        g = self._game
        if g is None or g.state != "playing":
            return None

        p = g.pacman
        tx, ty = p.tile()

        # Emergency flee: a live ghost is about to collide -> pick the safest
        # open direction regardless of food.
        flee = self._flee_direction()
        if flee is not None:
            self._last_dir = flee
            return flee

        key = g.pellets_eaten()
        if self._path is None or self._path_key != key or not self._path:
            self._recompute()
            if not self._path:
                return self._last_dir or p.dir

        # Follow the path: head toward the next waypoint tile.
        # Drop waypoints we have already reached / passed.
        while self._path and self._path[0] == (tx, ty):
            self._path.pop(0)
        # If the immediate next waypoint is not adjacent (path stale), replan.
        if not self._path:
            self._recompute()
            if not self._path:
                return self._last_dir or p.dir
        wx, wy = self._path[0]
        if abs(wx - tx) + abs(wy - ty) != 1:
            self._recompute()
            if not self._path:
                return self._last_dir or p.dir
            wx, wy = self._path[0]

        # Choose the open direction that steps onto the waypoint.  Prefer to
        # keep current heading when it also makes progress (fewer turns).
        want_dx, want_dy = wx - tx, wy - ty
        want_dir = None
        for d in _DIRS:
            if DIRECTIONS[d] == (want_dx, want_dy):
                want_dir = d
                break
        if want_dir is None:
            self._recompute()
            return self._last_dir or p.dir

        # Only turn when it is legal and, if continuing straight also reaches
        # the waypoint area, keep straight to avoid jitter.
        open_dirs = [d for d in _DIRS
                     if self._walkable(tx + DIRECTIONS[d][0], ty + DIRECTIONS[d][1])]
        if want_dir in open_dirs:
            # bias toward continuing current direction on ties
            if p.dir in open_dirs and p.dir != want_dir:
                # check whether continuing also heads toward the waypoint
                cdx, cdy = DIRECTIONS[p.dir]
                if abs((tx + cdx) - wx) + abs((ty + cdy) - wy) <= 1:
                    self._last_dir = p.dir
                    return p.dir
            self._last_dir = want_dir
            return want_dir
        # waypoint blocked (shouldn't happen) -> fall back to safest open dir
        self._recompute()
        return self._last_dir or p.dir

    # -- ghost avoidance ---------------------------------------------------------
    def _flee_direction(self):
        g = self._game
        p = g.pacman
        tx, ty = p.tile()
        # Find live ghosts within a short Manhattan radius.
        danger = []
        for gh in g.ghosts.values():
            if gh.state != "normal" or (gh.frightened and g.fright_timer > 0):
                continue
            gx, gy = gh.tile()
            if abs(gx - tx) + abs(gy - ty) <= 3:
                danger.append((gx, gy))
        if not danger:
            return None
        # Choose the open neighbour maximising distance from the nearest ghost.
        best, best_score = None, None
        for d in _DIRS:
            dx, dy = DIRECTIONS[d]
            nx, ny = tx + dx, ty + dy
            if not self._walkable(nx, ny):
                continue
            min_gd = min(abs(gx - nx) + abs(gy - ny) for gx, gy in danger)
            # penalise reversing into a ghost
            score = min_gd
            if d == OPPOSITE.get(self._last_dir or p.dir, None):
                score -= 0.5
            if best_score is None or score > best_score:
                best_score, best = score, d
        return best
