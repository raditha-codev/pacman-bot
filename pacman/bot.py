from collections import deque
from functools import cache
from typing import NamedTuple

from .constants import BASE_SPEED, TICK_RATE, TILE_SIZE, Direction, level_rules
from .game import Phase
from .ghosts import GhostKind, GhostStatus
from .maze import ARCADE_MAZE, RESTRICTED_TILES, Tile, in_tunnel, neighbor, pixel_tile, tile_center
from .view import GameView


_LINKS = {
    tile: tuple((neighbor(tile, heading), heading) for heading in Direction if ARCADE_MAZE.can_move(tile, heading))
    for tile in ARCADE_MAZE.floor
}
_HORIZON = 9
_BEAM_WIDTH = 18
_BASE_PER_TICK = float(BASE_SPEED / TICK_RATE)


@cache
def _distances(start: Tile) -> dict[Tile, int]:
    distances = {start: 0}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        for tile, _ in _LINKS[current]:
            if tile not in distances:
                distances[tile] = distances[current] + 1
                queue.append(tile)
    return distances


@cache
def _ghost_distances(start: Tile, initial_heading: Direction) -> dict[Tile, int]:
    distances = {start: 0}
    queue = deque([(start, initial_heading, 0)])
    seen = {(start, initial_heading)}
    while queue:
        current, heading, distance = queue.popleft()
        if distance == _HORIZON + 3:
            continue
        for tile, turn in _LINKS[current]:
            if turn is heading.opposite or (turn is Direction.UP and current in RESTRICTED_TILES):
                continue
            state = tile, turn
            if state in seen:
                continue
            seen.add(state)
            distances.setdefault(tile, distance + 1)
            queue.append((tile, turn, distance + 1))
    return distances


class _Threat(NamedTuple):
    distances: dict[Tile, int]
    progress: float
    ratio: float
    edible_until: float


class _Path(NamedTuple):
    score: float
    tiles: tuple[Tile, ...]
    heading: Direction
    intent: Direction
    safe_until: float


class Bot:
    def __init__(self):
        self._anchor: Tile | None = None
        self._recent: deque[Tile] = deque(maxlen=20)
        self._last_dots = 0
        self._stale = 0

    def choose(self, view: GameView) -> Direction | None:
        if view.phase is not Phase.PLAYING:
            self._anchor = None
            self._recent.clear()
            self._stale = 0
            return None
        if view.ghost_pause:
            return None
        x, y = view.pacman_position
        heading = view.pacman_direction
        horizontal = bool(heading.value[0])
        if (y if horizontal else x) % TILE_SIZE != TILE_SIZE // 2:
            return None
        pivot = ((x - 1) // TILE_SIZE, y // TILE_SIZE) if horizontal else (
            x // TILE_SIZE, (y - 1) // TILE_SIZE
        )
        if pivot not in _LINKS or pivot == self._anchor:
            return None
        self._anchor = pivot
        self._recent.append(pivot)
        dots = len(view.pellets) + len(view.energizers)
        self._stale = self._stale + 1 if dots == self._last_dots else 0
        self._last_dots = dots
        return self._plan(view, pivot)

    def _plan(self, view: GameView, start: Tile) -> Direction | None:
        rules = level_rules(view.level)
        pac_speed = rules.speeds.pacman
        if view.frightened_ticks and rules.speeds.pacman_frightened is not None:
            pac_speed = rules.speeds.pacman_frightened
        ticks_per_tile = TILE_SIZE / (_BASE_PER_TICK * pac_speed / 100)
        dots = view.pellets | view.energizers
        fruit = pixel_tile(view.fruit) if view.fruit is not None else None
        threats = []
        for ghost in view.ghosts:
            if ghost.status is not GhostStatus.ROAMING or ghost.tile not in _LINKS:
                continue
            speed = rules.speeds.ghost
            if ghost.kind is GhostKind.BLINKY:
                first, second = rules.elroy_dots
                if len(dots) <= second:
                    speed = rules.speeds.elroy2
                elif len(dots) <= first:
                    speed = rules.speeds.elroy1
            if in_tunnel(ghost.tile):
                speed = (speed + rules.speeds.ghost_tunnel) / 2
            dx, dy = ghost.direction.value
            cx, cy = tile_center(ghost.tile)
            gx, gy = ghost.position
            progress = ((gx - cx) * dx + (gy - cy) * dy) / TILE_SIZE
            threats.append(_Threat(
                _ghost_distances(ghost.tile, ghost.direction), progress, speed / pac_speed,
                view.frightened_ticks / ticks_per_tile if ghost.frightened else 0,
            ))

        def evaluate(path, tile, depth):
            arrival = depth - 0.4
            fresh = tile not in path.tiles
            safe_until = path.safe_until
            reward = -1.15 * self._recent.count(tile)
            closest = 30.0
            chase = 0.0
            for threat in threats:
                distance = threat.distances.get(tile, 30) - threat.progress
                eta = distance / threat.ratio
                if arrival + 0.9 < threat.edible_until:
                    chase = max(chase, max(0.0, 2.0 - abs(distance - arrival * 0.55)) * 2.8)
                elif eta < closest:
                    closest = eta

            if fresh:
                if tile in view.pellets:
                    reward += 6.5
                elif tile in view.energizers:
                    reward += 4 if closest - arrival > 4.5 else 14
                    if rules.frightened_ticks:
                        safe_until = arrival + rules.frightened_ticks / ticks_per_tile
                if tile == fruit:
                    reward += 12
                reward += chase
            else:
                reward -= 3
            if arrival >= safe_until:
                gap = closest - arrival
                reward -= min(120, max(0.0, 2.35 - gap) ** 2 * (6.5 if depth <= 2 else 2.2))
            return path.score + reward / (1 + depth * 0.13), safe_until

        paths = [
            _Path(-4.5 if heading is view.pacman_direction.opposite else 0.0, (start,), heading, heading, 0)
            for _, heading in _LINKS[start]
        ]
        for depth in range(1, _HORIZON + 1):
            children = []
            for path in paths:
                for tile, heading in _LINKS[path.tiles[-1]]:
                    if depth == 1:
                        if heading is not path.intent:
                            continue
                    elif heading is path.heading.opposite:
                        continue
                    score, safe_until = evaluate(path, tile, depth)
                    children.append(_Path(score, (*path.tiles, tile), heading, path.intent, safe_until))
            if not children:
                break
            paths = sorted(children, key=lambda path: path.score, reverse=True)[:_BEAM_WIDTH]

        if not paths:
            return None

        food_weight = 1.1 if len(dots) > 30 else 2.6
        food_weight += min(self._stale, 25) * 0.15

        def rank(path):
            distance = next(
                (dist for tile, dist in _distances(path.tiles[-1]).items() if tile in dots and tile not in path.tiles), 0
            )
            return path.score - food_weight * distance

        return max(paths, key=rank).intent
