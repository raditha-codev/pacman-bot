"""Autonomous Pac-Man player.

The bot is deliberately reactive rather than a pattern player: it performs a
small Dijkstra search over the maze every tick, adding predicted ghost-danger
costs to edges and assigning value to visible pellets, power pellets, fruit and
frightened ghosts. It only returns one direction intent per tick, exactly like
the keyboard interface.
"""

from __future__ import annotations

import heapq
import math

from .constants import DIRECTIONS, LEFT, TILE
from .maze import Maze


def add(tile, direction):
    return tile[0] + direction[0], tile[1] + direction[1]


class Bot:
    def __init__(self, maze: Maze | None = None):
        self.maze = maze or Maze()
        self.last_direction = LEFT

    def _ghost_distance_maps(self, ghosts):
        maps = []
        for g in ghosts:
            maps.append(self.maze.bfs_distances(g["tile"], max_distance=18))
        return maps

    def _danger_at(self, tile, danger_maps):
        danger = 0.0
        for distmap in danger_maps:
            d = distmap.get(tile, 99)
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

    def _search(self, start, danger_maps):
        # Cost is time in tiles plus a danger surcharge. Pac-Man can reverse at
        # any time, so unlike ghosts the search does not forbid reversals.
        costs = {start: 0.0}
        previous = {}
        queue = [(0.0, start)]
        while queue:
            cost, tile = heapq.heappop(queue)
            if cost != costs.get(tile):
                continue
            for d, nb in self.maze.open_neighbors(tile):
                step = 1.0 + self._danger_at(nb, danger_maps)
                # Power-pellet tiles are somewhat attractive as escape valves;
                # ordinary pellets are handled as target values below.
                nc = cost + step
                if nc < costs.get(nb, math.inf):
                    costs[nb] = nc
                    previous[nb] = (tile, d)
                    heapq.heappush(queue, (nc, nb))
        return costs, previous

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
        danger_maps = self._ghost_distance_maps(active_bad)
        costs, previous = self._search(start, danger_maps)

        values = {}
        for tile in state["pellets"]:
            values[tile] = values.get(tile, 0.0) + 9.0
        for tile in state["power_pellets"]:
            # Power pellets become much more valuable when a threat is nearby.
            closest = 99
            for distmap in danger_maps:
                closest = min(closest, distmap.get(start, 99))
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
            score = cost - value
            if score < best_score:
                best_score = score
                best_tile = tile

        direction = None
        if best_tile is not None:
            direction = self._first_direction(start, best_tile, previous)

        # Panic override: if a hunter is effectively adjacent, choose the legal
        # move that maximizes distance from the nearest active ghost, breaking
        # ties toward valuable tiles.
        nearest = 99
        for distmap in danger_maps:
            nearest = min(nearest, distmap.get(start, 99))
        if nearest <= 1:
            candidates = []
            for d, nb in self.maze.open_neighbors(start):
                gd = min((dm.get(nb, 99) for dm in danger_maps), default=99)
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
