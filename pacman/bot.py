"""Autonomous Pac-Man player.

The bot is deliberately reactive rather than a pattern player: it performs a
small Dijkstra search over the maze every tick, adding predicted ghost-danger
costs to edges and assigning value to visible pellets, power pellets, fruit and
frightened ghosts. It only returns one direction intent per tick, exactly like
the keyboard interface.
"""

from __future__ import annotations

import math

from .constants import DIRECTIONS, LEFT, TILE
from .maze import Maze


def add(tile, direction):
    return tile[0] + direction[0], tile[1] + direction[1]


class Bot:
    def __init__(self, maze: Maze | None = None):
        self.maze = maze or Maze()
        self.last_direction = LEFT
        # The maze is static, so all-pairs tile distances can be precomputed.
        # This keeps the per-tick planner cheap enough for headless benchmarks.
        self.legal_tiles = [
            (x, y)
            for y in range(31)
            for x in range(28)
            if self.maze.is_legal((x, y))
        ]
        self.distance_from = {tile: self.maze.bfs_distances(tile) for tile in self.legal_tiles}
        self.first_step = {tile: {} for tile in self.legal_tiles}
        for start in self.legal_tiles:
            # Breadth-first parent pass, retained as first-step lookup for every target.
            from collections import deque
            parent = {start: None}
            q = deque([start])
            while q:
                tile = q.popleft()
                for d, nb in self.maze.open_neighbors(tile):
                    if nb in parent:
                        continue
                    parent[nb] = (tile, d)
                    q.append(nb)
            for target in parent:
                if target == start:
                    continue
                cur = target
                step = parent[cur][1]
                while parent[cur][0] != start:
                    cur = parent[cur][0]
                    step = parent[cur][1]
                self.first_step[start][target] = step

    def _danger_at(self, tile, ghost_tiles):
        danger = 0.0
        for ghost_tile in ghost_tiles:
            d = self.distance_from.get(ghost_tile, {}).get(tile, 99)
            if d <= 0:
                danger += 1000.0
            elif d == 1:
                danger += 120.0
            elif d == 2:
                danger += 42.0
            elif d == 3:
                danger += 15.0
            elif d == 4:
                danger += 5.0
            elif d == 5:
                danger += 1.8
            elif d == 6:
                danger += 0.6
        return danger

    def _first_direction(self, start, target, previous):
        if target == start or target not in previous:
            return None
        cur = target
        step = previous[cur][1]
        while previous[cur][0] != start:
            cur = previous[cur][0]
            step = previous[cur][1]
        return step

    def choose(self, state) -> tuple[int, int]:
        if state["state"] not in {"playing", "ready"}:
            return self.last_direction

        start = state["pac"][3]
        active_bad = []
        frightened = []
        for g in state["ghosts"].values():
            if g["state"] != "active":
                continue
            if g["frightened"]:
                frightened.append(g)
            else:
                active_bad.append(g)
        ghost_tiles = [g["tile"] for g in active_bad]
        costs = self.distance_from.get(start, {})

        values = {}
        for tile in state["pellets"]:
            values[tile] = values.get(tile, 0.0) + 9.0
        for tile in state["power_pellets"]:
            # Power pellets become much more valuable when a threat is nearby.
            closest = 99
            for ghost_tile in ghost_tiles:
                closest = min(closest, self.distance_from.get(ghost_tile, {}).get(start, 99))
            values[tile] = values.get(tile, 0.0) + (45.0 if closest <= 6 else 22.0)
        if state["fruit"] is not None:
            tile, _name, points, timer = state["fruit"]
            values[tile] = values.get(tile, 0.0) + points / 20.0 + min(timer, 5.0)
        if frightened and state["frightened_timer"] > 1.0:
            for g in frightened:
                values[g["tile"]] = values.get(g["tile"], 0.0) + 90.0 + 8.0 * state["frightened_timer"]

        best_tile = None
        best_score = math.inf
        for tile, cost in costs.items():
            value = values.get(tile, 0.0)
            if value <= 0:
                continue
            # Closer rewards dominate, but danger remains part of the cost.
            score = cost + self._danger_at(tile, ghost_tiles) - value
            if score < best_score:
                best_score = score
                best_tile = tile

        direction = None
        if best_tile is not None:
            direction = self.first_step.get(start, {}).get(best_tile)

        # Panic override: if a hunter is effectively adjacent, choose the legal
        # move that maximizes distance from the nearest active ghost, breaking
        # ties toward valuable tiles.
        nearest = 99
        for ghost_tile in ghost_tiles:
            nearest = min(nearest, self.distance_from.get(ghost_tile, {}).get(start, 99))
        if nearest <= 1:
            candidates = []
            for d, nb in self.maze.open_neighbors(start):
                gd = min((self.distance_from.get(gt, {}).get(nb, 99) for gt in ghost_tiles), default=99)
                candidates.append((gd, values.get(nb, 0), -DIRECTIONS.index(d), d))
            if candidates:
                candidates.sort(reverse=True)
                direction = candidates[0][3]

        if direction is None:
            # Fallback: continue if possible, otherwise pick any open direction.
            if self.maze.is_legal(add(start, self.last_direction)):
                direction = self.last_direction
            else:
                choices = self.maze.open_neighbors(start)
                direction = choices[0][0] if choices else LEFT
        self.last_direction = direction
        return direction
