from dataclasses import dataclass

from .constants import Direction, SCREEN_WIDTH, SPEED_DENOMINATOR, SPEED_NUMERATOR, TILE_SIZE
from .maze import Maze, PACMAN_START, Pixel, Tile, TUNNEL_ROW, pixel_tile


@dataclass
class PixelClock:
    remainder: int = 0

    def advance(self, speed_percent: int) -> int:
        pixels, self.remainder = divmod(
            self.remainder + speed_percent * SPEED_NUMERATOR, SPEED_DENOMINATOR
        )
        return pixels


@dataclass
class PacMan:
    position: Pixel = PACMAN_START
    direction: Direction = Direction.LEFT
    intent: Direction | None = None
    pause_ticks: int = 0
    _corner_target: int | None = None

    @property
    def tile(self) -> Tile:
        return pixel_tile(self.position)

    def queue_intent(self, intent: Direction | None) -> None:
        if intent is not None:
            self.intent = intent
        if self.intent is not None and self.intent in (self.direction, self.direction.opposite):
            self.direction = self.intent
            self.intent = None

    def move_pixel(self, maze: Maze) -> bool:
        if self._corner_target is None:
            self._try_turn(maze)

        x, y = self.position
        dx, dy = self.direction.value
        if self._corner_target is not None:
            if dx:
                y += 1 if y < self._corner_target else -1
                if y == self._corner_target:
                    self._corner_target = None
            else:
                x += 1 if x < self._corner_target else -1
                if x == self._corner_target:
                    self._corner_target = None
        else:
            coordinate = x if dx else y
            if coordinate % TILE_SIZE == TILE_SIZE // 2:
                if not maze.can_move(self.tile, self.direction):
                    return False

        x, y = x + dx, y + dy
        if y // TILE_SIZE == TUNNEL_ROW:
            x %= SCREEN_WIDTH
        self.position = x, y
        return True

    def _try_turn(self, maze: Maze) -> None:
        if self.intent is None:
            return

        x, y = self.position
        horizontal = bool(self.direction.value[0])
        coordinate = x if horizontal else y
        # Each turn spans center - 3 through center + 4, including both endpoints.
        index = (coordinate - 1) // TILE_SIZE
        tile_x, tile_y = self.tile
        turn_tile = (index, tile_y) if horizontal else (tile_x, index)
        if not maze.walkable(turn_tile) or not maze.can_move(turn_tile, self.intent):
            return
        self.direction = self.intent
        self.intent = None
        center = index * TILE_SIZE + TILE_SIZE // 2
        if coordinate != center:
            self._corner_target = center
