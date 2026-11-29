from collections import deque
from functools import cache, lru_cache
from typing import NamedTuple

from .bot_preview import collision_risk, turn_pivot
from .constants import BASE_SPEED, TICK_RATE, TILE_SIZE, Direction, Mode, level_rules
from .game import Phase
from .ghosts import GhostKind, GhostStatus
from .maze import ARCADE_MAZE, RESTRICTED_TILES, Tile, in_tunnel, neighbor, pixel_tile, tile_center
from .modes import ModeController
from .view import GameView


_LINKS = {
    tile: tuple((neighbor(tile, heading), heading) for heading in Direction if ARCADE_MAZE.can_move(tile, heading))
    for tile in ARCADE_MAZE.floor
}
_HORIZON = 9
_BEAM_WIDTH = 18
_IMMINENT_COLLISION_RISK = 115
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


@lru_cache(maxsize=4096)
def _ghost_distances(
    start: Tile, initial_heading: Direction, reverse_after: int | None = None, restrict_up: bool = True,
) -> dict[Tile, int]:
    distances = {start: 0}
    queue = deque([(start, initial_heading, 0)])
    seen = {(start, initial_heading, 0)}
    while queue:
        current, heading, distance = queue.popleft()
        if distance == _HORIZON + 3:
            continue
        for tile, turn in _LINKS[current]:
            if distance == reverse_after:
                if turn is not heading.opposite:
                    continue
            elif turn is heading.opposite or (restrict_up and turn is Direction.UP and current in RESTRICTED_TILES):
                continue
            state = tile, turn, 0 if reverse_after is None or distance >= reverse_after else distance + 1
            if state in seen:
                continue
            seen.add(state)
            distances.setdefault(tile, distance + 1)
            queue.append((tile, turn, distance + 1))
    return distances


@cache
def _next_junction(tile: Tile, heading: Direction) -> tuple[Tile, int]:
    distance = 0
    while len(_LINKS[tile]) == 2:
        tile, heading = next((t, d) for t, d in _LINKS[tile] if d is not heading.opposite)
        distance += 1
    return tile, distance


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
        self._schedule: ModeController | None = None
        self._previous: GameView | None = None

    def _observe_schedule(self, view: GameView) -> None:
        previous, self._previous = self._previous, view
        if view.phase is not Phase.PLAYING:
            self._schedule = None
            return
        if previous and previous.phase is Phase.READY:
            self._schedule = ModeController(level_rules(view.level))
        elif self._schedule and previous and not previous.ghost_pause:
            self._schedule.advance()
        if self._schedule:
            self._schedule.frightened_remaining = view.frightened_ticks
            if self._schedule.mode is not view.mode:
                self._schedule = None

    def choose(self, view: GameView) -> Direction | None:
        self._observe_schedule(view)
        if view.phase is not Phase.PLAYING:
            self._anchor = None
            self._recent.clear()
            self._stale = 0
            return None
        if view.ghost_pause:
            return None
        pivot = turn_pivot(view.pacman_position, view.pacman_direction)
        if pivot is None or pivot not in _LINKS or pivot == self._anchor:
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
        mode = self._schedule.base_mode if self._schedule else (
            Mode.CHASE if view.mode is Mode.FRIGHTENED else view.mode
        )
        remaining = self._schedule.remaining if self._schedule else None
        switch_in = None if remaining is None else remaining + view.frightened_ticks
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
            ratio = speed / pac_speed
            reversal = None if switch_in is None else max(1, round(switch_in * ratio / ticks_per_tile + progress))
            distances = _ghost_distances(ghost.tile, ghost.direction, None, not ghost.frightened)
            if reversal is not None and reversal <= _HORIZON:
                reversing = _ghost_distances(ghost.tile, ghost.direction, reversal, not ghost.frightened)
                distances = distances | {tile: min(distances.get(tile, 30), steps) for tile, steps in reversing.items()}
            threats.append(_Threat(
                distances, progress, ratio,
                max(0.0, view.frightened_ticks / ticks_per_tile - (2.0 if ghost.flashing else 0.0))
                if ghost.frightened else 0,
            ))

        def ghost_eta(threat, tile):
            return (threat.distances.get(tile, 30) - threat.progress) / threat.ratio

        def evaluate(path, tile, heading, depth):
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
                    reward += 4 if closest - arrival > 4.5 or arrival < safe_until else 14
                    if rules.frightened_ticks:
                        safe_until = arrival + rules.frightened_ticks / ticks_per_tile
                if tile == fruit:
                    reward += 12
                reward += chase
            else:
                reward -= 3
            if arrival >= safe_until:
                gap = closest - arrival
                reward -= min(120, max(0.0, 3.2 - gap) ** 2 * (8.5 if depth <= 3 else 3.7))
                if depth == 1 and gap <= 2:
                    exit_tile, extra = _next_junction(tile, heading)
                    exit_arrival = arrival + extra
                    if extra and exit_arrival >= safe_until:
                        escape_margin = min(
                            (max(threat.edible_until, ghost_eta(threat, exit_tile)) - exit_arrival
                             for threat in threats), default=30,
                        )
                        reward -= min(3, max(0.0, -escape_margin) ** 2)
            return path.score + reward / (1 + depth * 0.13), safe_until

        paths = [
            _Path(-4.5 if heading is view.pacman_direction.opposite else 0.0, (start,), heading, heading, 0)
            for _, heading in _LINKS[start]
        ]
        intents = tuple(heading for _, heading in _LINKS[start])
        for depth in range(1, _HORIZON + 1):
            children = []
            for path in paths:
                for tile, heading in _LINKS[path.tiles[-1]]:
                    if depth == 1:
                        if heading is not path.intent:
                            continue
                    elif heading is path.heading.opposite:
                        continue
                    score, safe_until = evaluate(path, tile, heading, depth)
                    children.append(_Path(score, (*path.tiles, tile), heading, path.intent, safe_until))
            if not children:
                break
            paths = [
                path for intent in intents
                for path in sorted(
                    (child for child in children if child.intent is intent),
                    key=lambda child: child.score, reverse=True,
                )[:_BEAM_WIDTH // 2]
            ]

        if not paths:
            return None

        food_weight = 1.1 if len(dots) > 30 else 2.6
        food_weight += min(self._stale, 25) * 0.15

        def rank(path):
            distance = next(
                (dist for tile, dist in _distances(path.tiles[-1]).items() if tile in dots and tile not in path.tiles), 0
            )
            return path.score - food_weight * distance

        previews_per_intent = 4 if self._stale >= 4 else 2
        finalists = [
            path for intent in intents
            for path in sorted(
                (path for path in paths if path.intent is intent), key=rank, reverse=True
            )[:previews_per_intent]
        ]
        distance_from_pacman = _distances(pixel_tile(view.pacman_position))

        def final_score(path):
            risk = collision_risk(
                view, path.tiles, rules, distance_from_pacman, mode=mode, switch_in=switch_in,
            )
            return risk < _IMMINENT_COLLISION_RISK, rank(path) - 0.35 * risk

        return max(finalists, key=final_score).intent
