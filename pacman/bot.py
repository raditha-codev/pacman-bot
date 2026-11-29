"""Autonomous Pac-Man controller.

The bot only *reads* game state and returns one direction intent per tick,
exactly like a human pressing an arrow key.  It never mutates game state.

Strategy
--------
* At each tile centre (the only place Pac-Man can turn) the bot picks the
  open neighbour that minimises a BFS "distance to nearest pellet" field,
  plus a penalty for live ghosts and a bonus for frightened ones.
* Between centres it holds its committed heading, which avoids the
  boundary oscillation that a naive per-tile replanner suffers from.
* When a frightened ghost is close and no live ghost is near, the bot
  pathfinds to it instead of to pellets, eating it for the chain bonus.
"""
from __future__ import annotations

from collections import deque

from .maze import DIRECTIONS, OPPOSITE, TUNNEL_ROW
from .constants import SCREEN_W, SCREEN_H

_DIRS = ("up", "left", "down", "right")
_INF = 10 ** 6
_DECIDE_DIST = 2.6          # px from tile centre that counts as a decision point
_FIELD_TTL = 12             # ticks between distance-field recomputes


class Bot:
    def __init__(self, seed: int = 0):
        self.seed = seed
        self._game = None
        self._committed = None
        self._field = None          # {(x,y): dist to nearest source}
        self._field_key = None      # pellets_eaten / chase target it was built for
        self._field_age = 0

    def attach(self, game):
        self._game = game
        self._committed = None
        self._field = None
        self._field_key = None
        self._field_age = 0

    # -- helpers ---------------------------------------------------------------
    def _walkable(self, x, y):
        return self._game.maze.is_walkable_pacman(x, y)

    def _neighbours(self, x, y):
        """Walkable 4-neighbours, including the side-tunnel wrap on row 17."""
        for name in _DIRS:
            dx, dy = DIRECTIONS[name]
            nx, ny = x + dx, y + dy
            if name == "left" and x == 0 and y == TUNNEL_ROW:
                nx = SCREEN_W - 1
            elif name == "right" and x == SCREEN_W - 1 and y == TUNNEL_ROW:
                nx = 0
            if self._walkable(nx, ny):
                yield nx, ny, name

    def _all_food_tiles(self):
        m = self._game.maze
        return [(x, y) for y in range(SCREEN_H) for x in range(SCREEN_W)
                if m.has_pellet(x, y)]

    # -- distance field ---------------------------------------------------------
    def _build_field(self, sources):
        dist = {}
        q = deque()
        for s in sources:
            if s not in dist:
                dist[s] = 0
                q.append(s)
        while q:
            x, y = q.popleft()
            d = dist[(x, y)]
            for nx, ny, _ in self._neighbours(x, y):
                if (nx, ny) not in dist:
                    dist[(nx, ny)] = d + 1
                    q.append((nx, ny))
        return dist

    def _ghost_info(self):
        """Return (live_threats, frightened_targets) as lists of tiles."""
        g = self._game
        threats, targets = [], []
        for gh in g.ghosts.values():
            if gh.state != "normal":
                continue
            t = gh.tile()
            if gh.frightened and g.fright_timer > 0:
                targets.append(t)
            else:
                threats.append(t)
        return threats, targets

    def _chase_target(self, ptx, pty):
        """Pick a frightened ghost to chase, or None."""
        _, targets = self._ghost_info()
        if not targets:
            return None
        _, threats = self._ghost_info()
        # don't chase if a live ghost is close to Pac-Man
        for gx, gy in threats:
            if abs(gx - ptx) + abs(gy - pty) <= 4:
                return None
        # nearest frightened ghost
        return min(targets, key=lambda t: abs(t[0] - ptx) + abs(t[1] - pty))

    def _field_for(self, key, sources):
        if self._field is None or self._field_key != key or self._field_age >= _FIELD_TTL:
            self._field = self._build_field(sources)
            self._field_key = key
            self._field_age = 0
        self._field_age += 1
        return self._field

    # -- decision ---------------------------------------------------------------
    def decide(self):
        g = self._game
        if g is None or g.state != "playing":
            self._committed = None
            self._field = None
            return None

        p = g.pacman
        tx, ty = p.tile()
        cx, cy = p.x - (tx * 8 + 4), p.y - (ty * 8 + 4)
        near_center = (cx * cx + cy * cy) ** 0.5 <= _DECIDE_DIST

        # Hold heading between decision points.
        if self._committed and not near_center:
            return self._committed

        threats, targets = self._ghost_info()
        chase = self._chase_target(tx, ty)

        # Build / refresh the distance field.
        if chase is not None:
            key = ("ghost", chase, g.pellets_eaten())
            field = self._field_for(key, [chase])
        else:
            key = ("food", g.pellets_eaten(), g.level)
            food = self._all_food_tiles()
            if not food:
                self._committed = p.dir
                return p.dir
            field = self._field_for(key, food)

        # Candidate moves at this decision point.
        best_dir, best_cost = None, None
        cur_dir = p.dir
        for nx, ny, name in self._neighbours(tx, ty):
            # Strongly avoid reversing unless it is clearly best.
            cost = field.get((nx, ny), _INF)
            if cost >= _INF:
                continue
            # ghost penalties / bonuses.  These are deliberately small (a few
            # tiles of detour) so pellet-seeking dominates unless a ghost is
            # genuinely close; large penalties made the bot refuse food and
            # oscillate.
            for gx, gy in threats:
                gd = abs(gx - nx) + abs(gy - ny)
                if gd <= 1:
                    cost += 1000
                elif gd == 2:
                    cost += 25
                elif gd == 3:
                    cost += 4
            for gx, gy in targets:
                gd = abs(gx - nx) + abs(gy - ny)
                if gd <= 2:
                    cost -= 20
            # tie-breaks: prefer continuing straight, then not reversing
            if name == cur_dir:
                cost -= 0.5
            elif name == OPPOSITE.get(cur_dir):
                cost += 0.5
            if best_cost is None or cost < best_cost:
                best_cost, best_dir = cost, name

        if best_dir is None:
            # no walkable progress; keep current heading (may be reversing out)
            self._committed = cur_dir
            return cur_dir

        self._committed = best_dir
        return best_dir
