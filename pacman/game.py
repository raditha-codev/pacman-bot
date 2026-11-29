import random
from enum import Enum

from .actors import PacMan, PixelClock
from .constants import Direction, level_rules
from .maze import ARCADE_MAZE, Maze


class Dot(Enum):
    PELLET = 1
    ENERGIZER = 3


class Game:
    def __init__(self, seed: int = 0, *, level: int = 1, maze: Maze = ARCADE_MAZE):
        self.rng = random.Random(seed)
        self.level = level
        self.rules = level_rules(level)
        self.maze = maze
        self.pacman = PacMan()
        self.pellets = set(maze.pellets)
        self.energizers = set(maze.energizers)
        self._pacman_clock = PixelClock()
        self.ticks = 0

    @property
    def dots_remaining(self) -> int:
        return len(self.pellets) + len(self.energizers)

    def step(self, intent: Direction | None = None) -> Dot | None:
        """Advance one logic tick and report a dot eaten on this tick, if any."""
        self.ticks += 1
        return self._step_pacman(intent, self.rules.speeds.pacman)

    def _step_pacman(self, intent: Direction | None, speed_percent: int) -> Dot | None:
        self.pacman.queue_intent(intent)
        if self.pacman.pause_ticks:
            self.pacman.pause_ticks -= 1
            return None

        for _ in range(self._pacman_clock.advance(speed_percent)):
            if not self.pacman.move_pixel(self.maze):
                break
            dot = self._consume_dot()
            if dot is not None:
                self.pacman.pause_ticks = dot.value
                return dot
        return None

    def _consume_dot(self) -> Dot | None:
        tile = self.pacman.tile
        if tile in self.pellets:
            self.pellets.remove(tile)
            return Dot.PELLET
        if tile in self.energizers:
            self.energizers.remove(tile)
            return Dot.ENERGIZER
        return None
