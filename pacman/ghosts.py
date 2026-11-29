from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from random import Random
from typing import Callable

from .actors import PacMan, PixelClock
from .constants import Direction, EYES_SPEED, LevelRules, Mode, SCREEN_WIDTH, TILE_SIZE
from .maze import Maze, Pixel, RESTRICTED_TILES, Tile, in_tunnel, neighbor, pixel_tile, tile_center


class GhostKind(Enum):
    BLINKY = "blinky"
    PINKY = "pinky"
    INKY = "inky"
    CLYDE = "clyde"


class GhostStatus(Enum):
    HOUSE = "house"
    EXITING = "exiting"
    ROAMING = "roaming"
    EYES = "eyes"
    ENTERING = "entering"


SCATTER_TARGETS = {
    GhostKind.BLINKY: (25, 0),
    GhostKind.PINKY: (2, 0),
    GhostKind.INKY: (27, 35),
    GhostKind.CLYDE: (0, 35),
}
_CLOCKWISE = (Direction.UP, Direction.RIGHT, Direction.DOWN, Direction.LEFT)


def distance_squared(a: Tile, b: Tile) -> int:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def _ahead(pacman: PacMan, tiles: int) -> Tile:
    x, y = pacman.tile
    dx, dy = pacman.direction.value
    if pacman.direction is Direction.UP:
        dx = -1
    return x + dx * tiles, y + dy * tiles


@dataclass
class Ghost:
    kind: GhostKind
    position: Pixel
    direction: Direction
    status: GhostStatus = GhostStatus.ROAMING
    frightened: bool = False
    turn_at_center: Direction | None = None
    next_direction: Direction | None = None
    reverse_pending: bool = False
    exit_right: bool = False
    clock: PixelClock = field(default_factory=PixelClock)

    @property
    def tile(self) -> Tile:
        return pixel_tile(self.position)

    def target(self, pacman: PacMan, blinky: Ghost, mode: Mode, elroy_stage: int = 0) -> Tile:
        if mode is Mode.SCATTER and not (self.kind is GhostKind.BLINKY and elroy_stage):
            return SCATTER_TARGETS[self.kind]
        if self.kind is GhostKind.PINKY:
            return _ahead(pacman, 4)
        if self.kind is GhostKind.INKY:
            x, y = _ahead(pacman, 2)
            bx, by = blinky.tile
            return 2 * x - bx, 2 * y - by
        if self.kind is GhostKind.CLYDE and distance_squared(self.tile, pacman.tile) < 64:
            return SCATTER_TARGETS[self.kind]
        return pacman.tile

    def speed(self, rules: LevelRules, elroy_stage: int = 0) -> int:
        if self.status in (GhostStatus.EYES, GhostStatus.ENTERING):
            return EYES_SPEED
        if self.status is not GhostStatus.ROAMING:
            return 50
        if in_tunnel(self.tile):
            return rules.speeds.ghost_tunnel
        if self.frightened and rules.speeds.ghost_frightened is not None:
            return rules.speeds.ghost_frightened
        if self.kind is GhostKind.BLINKY and elroy_stage:
            return rules.speeds.elroy2 if elroy_stage == 2 else rules.speeds.elroy1
        return rules.speeds.ghost

    def signal_reversal(self) -> None:
        if self.status is GhostStatus.ROAMING:
            self.reverse_pending = True
        elif self.status in (GhostStatus.HOUSE, GhostStatus.EXITING):
            self.exit_right = True

    def move_roaming(
        self, maze: Maze, choose: Callable[[Tile, Direction], Direction | None]
    ) -> bool:
        old_tile = self.tile
        if self.position == tile_center(old_tile):
            if self.turn_at_center is not None:
                self.direction, self.turn_at_center = self.turn_at_center, None
            if not maze.can_move(old_tile, self.direction):
                turn = choose(old_tile, self.direction)
                if turn is None:
                    return False
                self.direction = turn

        dx, dy = self.direction.value
        x, y = self.position
        self.position = (x + dx) % SCREEN_WIDTH, y + dy
        if self.tile != old_tile:
            if self.reverse_pending:
                self.reverse_pending = False
                self.direction = self.direction.opposite
                self.turn_at_center = None
            else:
                self.turn_at_center = self.next_direction
            heading = self.turn_at_center or self.direction
            upcoming = neighbor(self.tile, heading)
            self.next_direction = choose(upcoming, heading) if maze.walkable(upcoming) else None
        return True


def choose_direction(
    maze: Maze,
    intersection: Tile,
    heading: Direction,
    target: Tile,
    *,
    restrict_up: bool = True,
    rng: Random | None = None,
) -> Direction | None:
    exits = [
        direction for direction in Direction
        if direction is not heading.opposite and maze.can_move(intersection, direction)
        and not (restrict_up and rng is None and direction is Direction.UP and intersection in RESTRICTED_TILES)
    ]
    if not exits:
        return None
    if len(exits) == 1:
        return exits[0]
    if rng is not None:
        start = rng.randrange(len(_CLOCKWISE))
        return next(
            direction for offset in range(len(_CLOCKWISE))
            if (direction := _CLOCKWISE[(start + offset) % len(_CLOCKWISE)]) in exits
        )
    return min(exits, key=lambda direction: distance_squared(neighbor(intersection, direction), target))
