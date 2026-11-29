import random
from dataclasses import dataclass
from enum import Enum

from .actors import PacMan, PixelClock
from .constants import Direction, Mode, TICK_RATE, level_rules
from .ghosts import Ghost, GhostKind, GhostStatus, choose_direction
from .house import DOOR_ENTRANCE, GhostHouse, initial_ghosts, move_inside
from .maze import ARCADE_MAZE, Maze, Pixel, Tile, pixel_tile
from .modes import ModeController


GHOST_FREEZE_TICKS = TICK_RATE
DEATH_TICKS = 90
_EYES_TARGET = pixel_tile(DOOR_ENTRANCE)


class Dot(Enum):
    PELLET = 1
    ENERGIZER = 3


class Phase(Enum):
    PLAYING = "playing"
    DYING = "dying"
    GAME_OVER = "game_over"


@dataclass(frozen=True)
class GhostAward:
    position: Pixel
    points: int


class Game:
    def __init__(self, seed: int = 0, *, level: int = 1, maze: Maze = ARCADE_MAZE):
        self.rng = random.Random(seed)
        self.level = level
        self.rules = level_rules(level)
        self.maze = maze
        self.pellets = set(maze.pellets)
        self.energizers = set(maze.energizers)
        self.house = GhostHouse(self.rules)
        self.ticks = 0
        self.lives = 3
        self.score = 0
        self.elroy_suspended = False
        self._reset_positions()

    @property
    def dots_remaining(self) -> int:
        return len(self.pellets) + len(self.energizers)

    @property
    def mode(self) -> Mode:
        return self.mode_controller.mode

    @property
    def elroy_stage(self) -> int:
        if self.elroy_suspended:
            return 0
        stage1, stage2 = self.rules.elroy_dots
        remaining = self.dots_remaining
        return 2 if remaining <= stage2 else 1 if remaining <= stage1 else 0

    def _reset_positions(self) -> None:
        self.pacman = PacMan()
        self._pacman_clock = PixelClock()
        self.ghosts = initial_ghosts()
        self.mode_controller = ModeController(self.rules)
        self.phase = Phase.PLAYING
        self.phase_ticks = 0
        self.freeze_ticks = 0
        self.ghost_award: GhostAward | None = None
        self.ghost_chain = 0

    def step(self, intent: Direction | None = None) -> Dot | None:
        """Advance one logic tick and report a dot eaten on this tick, if any."""
        self.ticks += 1
        if self.phase is Phase.GAME_OVER:
            return None
        if self.phase is Phase.DYING:
            self.phase_ticks -= 1
            if not self.phase_ticks:
                self.lives -= 1
                if self.lives:
                    self.house.after_death()
                    self.elroy_suspended = True
                    self._reset_positions()
                else:
                    self.phase = Phase.GAME_OVER
            return None
        if self.freeze_ticks:
            self.pacman.queue_intent(intent)
            self.freeze_ticks -= 1
            if not self.freeze_ticks:
                self.ghost_award = None
            return None

        self._advance_modes()
        speed = self.rules.speeds.pacman
        if self.mode is Mode.FRIGHTENED:
            speed = self.rules.speeds.pacman_frightened or speed
        dot = self._step_pacman(intent, speed)
        if dot is Dot.ENERGIZER:
            self._energize()
        self.house.advance(self.ghosts, dot_eaten=dot is not None)
        if self.ghosts[GhostKind.CLYDE].status is not GhostStatus.HOUSE:
            self.elroy_suspended = False

        elroy = self.elroy_stage
        for ghost in self.ghosts.values():
            self._step_ghost(ghost, elroy)
        self._check_collisions()
        return dot

    def _advance_modes(self) -> None:
        was_frightened = self.mode is Mode.FRIGHTENED
        if self.mode_controller.advance():
            for ghost in self.ghosts.values():
                ghost.signal_reversal()
        if was_frightened and self.mode is not Mode.FRIGHTENED:
            for ghost in self.ghosts.values():
                ghost.frightened = False

    def _energize(self) -> None:
        self.ghost_chain = 0
        self.mode_controller.frighten()
        for ghost in self.ghosts.values():
            ghost.signal_reversal()
            if ghost.status not in (GhostStatus.EYES, GhostStatus.ENTERING):
                ghost.frightened = self.mode is Mode.FRIGHTENED

    def _step_ghost(self, ghost: Ghost, elroy: int) -> None:
        def choose(tile: Tile, heading: Direction) -> Direction | None:
            if ghost.status is GhostStatus.EYES:
                return choose_direction(self.maze, tile, heading, _EYES_TARGET, restrict_up=False)
            if ghost.frightened:
                return choose_direction(self.maze, tile, heading, tile, rng=self.rng)
            target = ghost.target(
                self.pacman, self.ghosts[GhostKind.BLINKY], self.mode_controller.base_mode, elroy
            )
            return choose_direction(self.maze, tile, heading, target)

        for _ in range(ghost.clock.advance(ghost.speed(self.rules, elroy))):
            if ghost.status is GhostStatus.EYES and ghost.position == DOOR_ENTRANCE:
                ghost.status = GhostStatus.ENTERING
                ghost.turn_at_center = ghost.next_direction = None
            if ghost.status in (GhostStatus.EYES, GhostStatus.ROAMING):
                if not ghost.move_roaming(self.maze, choose):
                    break
            else:
                move_inside(ghost)

    def _check_collisions(self) -> None:
        for ghost in self.ghosts.values():
            if ghost.status is not GhostStatus.ROAMING or ghost.tile != self.pacman.tile:
                continue
            if ghost.frightened:
                points = 200 << self.ghost_chain
                self.ghost_chain += 1
                self.score += points
                self.ghost_award = GhostAward(ghost.position, points)
                self.freeze_ticks = GHOST_FREEZE_TICKS
                ghost.status = GhostStatus.EYES
                ghost.frightened = False
                ghost.reverse_pending = False
                ghost.turn_at_center = ghost.next_direction = None
            else:
                self.phase = Phase.DYING
                self.phase_ticks = DEATH_TICKS
            return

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
