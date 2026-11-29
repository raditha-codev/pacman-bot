"""Fixed-60Hz headless arcade Pac-Man game engine and read-only bot observation."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum

from pacman.constants import (
    EXTRA_LIFE_SCORE,
    EYES_SPEED_RATIO,
    FPS,
    FRUIT_DOT_TRIGGERS,
    FRUIT_MAX_TICKS,
    FRUIT_MIN_TICKS,
    FRUIT_POS_PX,
    GHOST_EAT_SCORES,
    GLOBAL_DOT_LIMITS,
    HOUSE_RELEASE_PRIORITY,
    HOUSE_SPEED_RATIO,
    PELLET_PAUSE_TICKS,
    PELLET_SCORE,
    POWER_PELLET_PAUSE_TICKS,
    POWER_PELLET_SCORE,
    STARTING_LIVES,
    Direction,
    GhostMode,
    GhostName,
    HouseState,
    LevelSpec,
    get_house_inactivity_ticks,
    get_level_spec,
    get_mode_schedule,
    get_personal_dot_limits,
)
from pacman.entities import Ghost, PacMan
from pacman.maze import Maze


class GameState(Enum):
    ATTRACT = "attract"
    READY = "ready"
    PLAYING = "playing"
    EAT_GHOST_PAUSE = "eat_ghost_pause"
    DYING = "dying"
    LEVEL_CLEAR = "level_clear"
    GAME_OVER = "game_over"
    PAUSED = "paused"


@dataclass(frozen=True)
class ScorePopup:
    x: float
    y: float
    text: str
    ticks_left: int


@dataclass(frozen=True)
class GhostObservation:
    name: GhostName
    x: float
    y: float
    tile: tuple[int, int]
    direction: Direction
    mode: GhostMode
    house_state: HouseState
    frightened: bool


@dataclass(frozen=True)
class GameObservation:
    """Read-only snapshot of visible game state provided to the autonomous bot."""

    state: GameState
    tick: int
    level: int
    score: int
    lives: int
    pacman_x: float
    pacman_y: float
    pacman_tile: tuple[int, int]
    pacman_dir: Direction
    pellets: frozenset[tuple[int, int]]
    power_pellets: frozenset[tuple[int, int]]
    ghosts: tuple[GhostObservation, ...]
    fright_ticks_left: int
    fright_flashing: bool
    fruit_active: bool
    fruit_pos: tuple[float, float]
    fruit_points: int
    fruit_ticks_left: int
    dots_remaining: int


# State transition durations in 60 Hz ticks
READY_TICKS_FIRST: int = 2 * FPS
READY_TICKS_SHORT: int = int(1.5 * FPS)
EAT_GHOST_PAUSE_TICKS: int = 45
DYING_TICKS: int = 90
LEVEL_CLEAR_TICKS: int = 2 * FPS
FRIGHT_FLASH_HALF_TICKS: int = 14


class GameEngine:
    """Deterministic 60 Hz Pac-Man simulation decoupled from rendering and audio."""

    def __init__(self, seed: int = 1, start_in_attract: bool = True) -> None:
        self.seed: int = seed
        self.rng: random.Random = random.Random(seed)
        self.fright_rng: random.Random = random.Random(seed)

        self.maze: Maze = Maze()
        self.pacman: PacMan = PacMan()
        self.ghosts: dict[GhostName, Ghost] = {
            name: Ghost(name) for name in (
                GhostName.BLINKY,
                GhostName.PINKY,
                GhostName.INKY,
                GhostName.CLYDE,
            )
        }

        self.state: GameState = GameState.ATTRACT if start_in_attract else GameState.READY
        self._paused_from: GameState = GameState.PLAYING
        self.state_timer: int = READY_TICKS_FIRST if not start_in_attract else 0

        self.tick: int = 0
        self.play_ticks: int = 0
        self.level: int = 1
        self.score: int = 0
        self.high_score: int = 0
        self.lives: int = STARTING_LIVES
        self.extra_life_awarded: bool = False
        self.levels_cleared: int = 0
        self.deaths_per_level: dict[int, int] = {}

        # Mode wave schedule
        self.mode_schedule: list[tuple[GhostMode, int | None]] = get_mode_schedule(1)
        self.wave_index: int = 0
        self.wave_ticks_left: int | None = self.mode_schedule[0][1]
        self.global_mode: GhostMode = self.mode_schedule[0][0]

        # Frightened state
        self.fright_ticks_left: int = 0
        self.fright_ghosts_eaten: int = 0

        # Ghost house counters
        self.use_global_dot_counter: bool = False
        self.global_dot_counter: int = 0
        self.personal_dot_counters: dict[GhostName, int] = {
            GhostName.PINKY: 0,
            GhostName.INKY: 0,
            GhostName.CLYDE: 0,
        }
        self.dot_inactivity_ticks: int = 0

        # Cruise Elroy suspension after losing a life until Clyde exits
        self.elroy_suspended: bool = False

        # Bonus fruit state
        self.fruit_active: bool = False
        self.fruit_ticks_left: int = 0
        self.fruit_symbol: str = "cherry"
        self.fruit_points: int = 100
        self._fruits_spawned_this_level: int = 0
        self.fruit_history: list[str] = ["cherry"]

        # Visual popups and audio event queue (consumed by frontend)
        self.popups: list[ScorePopup] = []
        self.events: list[str] = []

        if not start_in_attract:
            self._setup_level(1, reset_maze=True)

    @property
    def level_spec(self) -> LevelSpec:
        return get_level_spec(self.level)

    @property
    def elroy_level(self) -> int:
        if self.elroy_suspended:
            return 0
        spec = self.level_spec
        rem = self.maze.dots_remaining
        if rem <= spec.elroy2_dots:
            return 2
        if rem <= spec.elroy1_dots:
            return 1
        return 0

    @property
    def is_fright_flashing_white(self) -> bool:
        if self.fright_ticks_left <= 0:
            return False
        flashes = self.level_spec.fright_flashes
        if flashes <= 0:
            return False
        flash_window = flashes * 2 * FRIGHT_FLASH_HALF_TICKS
        if self.fright_ticks_left > flash_window:
            return False
        return ((self.fright_ticks_left - 1) // FRIGHT_FLASH_HALF_TICKS) % 2 == 0

    def start_new_game(self, seed: int | None = None, skip_ready: bool = False) -> None:
        """Start a fresh game from level 1."""
        if seed is not None:
            self.seed = seed
        self.rng = random.Random(self.seed)
        self.fright_rng = random.Random(self.seed)

        self.tick = 0
        self.play_ticks = 0
        self.level = 1
        self.score = 0
        self.lives = STARTING_LIVES
        self.extra_life_awarded = False
        self.levels_cleared = 0
        self.deaths_per_level = {}
        self.fruit_history = []
        self.popups.clear()
        self.events.clear()

        self._setup_level(1, reset_maze=True)
        if skip_ready:
            self.state = GameState.PLAYING
            self.state_timer = 0
        else:
            self.state = GameState.READY
            self.state_timer = READY_TICKS_FIRST
            self.events.append("game_start")

    def toggle_pause(self) -> None:
        if self.state is GameState.PAUSED:
            self.state = self._paused_from
        elif self.state in (GameState.PLAYING, GameState.READY, GameState.EAT_GHOST_PAUSE):
            self._paused_from = self.state
            self.state = GameState.PAUSED

    def _setup_level(self, level: int, reset_maze: bool = True) -> None:
        self.level = level
        if reset_maze:
            self.maze.reset_pellets()
            self._fruits_spawned_this_level = 0
            self.use_global_dot_counter = False
            self.global_dot_counter = 0
            self.personal_dot_counters = {
                GhostName.PINKY: 0,
                GhostName.INKY: 0,
                GhostName.CLYDE: 0,
            }
            self.elroy_suspended = False
            sym = self.level_spec.bonus_symbol
            if not self.fruit_history or self.fruit_history[-1] != sym or len(self.fruit_history) < level:
                self.fruit_history.append(sym)
                if len(self.fruit_history) > 7:
                    self.fruit_history = self.fruit_history[-7:]

        self.fruit_active = False
        self.fruit_ticks_left = 0
        self.fruit_symbol = self.level_spec.bonus_symbol
        self.fruit_points = self.level_spec.bonus_points
        self._reset_actors_and_timers()

    def _reset_actors_and_timers(self) -> None:
        self.pacman.reset()
        for ghost in self.ghosts.values():
            ghost.reset()

        self.fright_rng = random.Random(self.seed)
        self.mode_schedule = get_mode_schedule(self.level)
        self.wave_index = 0
        self.global_mode, self.wave_ticks_left = self.mode_schedule[0]
        self.fright_ticks_left = 0
        self.fright_ghosts_eaten = 0
        self.dot_inactivity_ticks = 0
        self.popups.clear()

        for ghost in self.ghosts.values():
            ghost.mode = self.global_mode

        self._check_house_releases()

    def add_score(self, points: int) -> None:
        self.score += points
        if self.score > self.high_score:
            self.high_score = self.score
        if not self.extra_life_awarded and self.score >= EXTRA_LIFE_SCORE:
            self.extra_life_awarded = True
            self.lives += 1
            self.events.append("extra_life")

    def pop_events(self) -> list[str]:
        out = list(self.events)
        self.events.clear()
        return out

    def get_observation(self) -> GameObservation:
        ghost_obs = tuple(
            GhostObservation(
                name=g.name,
                x=g.x,
                y=g.y,
                tile=g.tile,
                direction=g.direction,
                mode=g.mode,
                house_state=g.house_state,
                frightened=g.frightened,
            )
            for g in (
                self.ghosts[GhostName.BLINKY],
                self.ghosts[GhostName.PINKY],
                self.ghosts[GhostName.INKY],
                self.ghosts[GhostName.CLYDE],
            )
        )
        return GameObservation(
            state=self.state,
            tick=self.tick,
            level=self.level,
            score=self.score,
            lives=self.lives,
            pacman_x=self.pacman.x,
            pacman_y=self.pacman.y,
            pacman_tile=self.pacman.tile,
            pacman_dir=self.pacman.direction,
            pellets=frozenset(self.maze.pellets),
            power_pellets=frozenset(self.maze.power_pellets),
            ghosts=ghost_obs,
            fright_ticks_left=self.fright_ticks_left,
            fright_flashing=self.is_fright_flashing_white,
            fruit_active=self.fruit_active,
            fruit_pos=FRUIT_POS_PX,
            fruit_points=self.fruit_points,
            fruit_ticks_left=self.fruit_ticks_left,
            dots_remaining=self.maze.dots_remaining,
        )

    def step(self, input_dir: Direction = Direction.NONE) -> None:
        """Advance the entire simulation by exactly one 60 Hz logic tick."""
        self.tick += 1

        if self.state is GameState.PAUSED:
            return
        if self.state in (GameState.ATTRACT, GameState.GAME_OVER):
            return

        # Decay score popups
        if self.popups:
            self.popups = [
                ScorePopup(p.x, p.y, p.text, p.ticks_left - 1)
                for p in self.popups
                if p.ticks_left > 1
            ]

        if self.state is GameState.READY:
            if input_dir is not Direction.NONE:
                self.pacman.set_input(input_dir)
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.state = GameState.PLAYING
            return

        if self.state is GameState.EAT_GHOST_PAUSE:
            if input_dir is not Direction.NONE:
                self.pacman.set_input(input_dir)
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.state = GameState.PLAYING
            return

        if self.state is GameState.DYING:
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.lives -= 1
                if self.lives <= 0:
                    self.state = GameState.GAME_OVER
                else:
                    self.use_global_dot_counter = True
                    self.global_dot_counter = 0
                    self.elroy_suspended = True
                    self.fruit_active = False
                    self.fruit_ticks_left = 0
                    self._reset_actors_and_timers()
                    self.state = GameState.READY
                    self.state_timer = READY_TICKS_SHORT
            return

        if self.state is GameState.LEVEL_CLEAR:
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.levels_cleared += 1
                self._setup_level(self.level + 1, reset_maze=True)
                self.state = GameState.READY
                self.state_timer = READY_TICKS_SHORT
            return

        # Active PLAYING state
        self.play_ticks += 1
        if input_dir is not Direction.NONE:
            self.pacman.set_input(input_dir)

        self._update_mode_timers()
        self._update_fruit_timer()

        # Move Pac-Man
        pac_speed = (
            self.level_spec.fright_pacman_speed
            if self.fright_ticks_left > 0
            else self.level_spec.pacman_speed
        )
        self.pacman.update(self.maze, pac_speed)

        # Check dot consumption
        self._handle_dot_eating()
        if self.state is not GameState.PLAYING:
            return

        # Check fruit consumption
        self._handle_fruit_eating()

        # Check ghost collisions after Pac-Man moves
        if self._handle_ghost_collisions():
            return

        # Update ghost house inactivity timer
        self.dot_inactivity_ticks += 1
        if self.dot_inactivity_ticks >= get_house_inactivity_ticks(self.level):
            self.dot_inactivity_ticks = 0
            self._force_release_next_ghost()

        # Move ghosts
        self._update_ghosts()

        # Check ghost collisions after ghosts move
        self._handle_ghost_collisions()

    def _update_mode_timers(self) -> None:
        if self.fright_ticks_left > 0:
            self.fright_ticks_left -= 1
            if self.fright_ticks_left == 0:
                for ghost in self.ghosts.values():
                    if ghost.mode is GhostMode.FRIGHTENED:
                        ghost.mode = self.global_mode
                        ghost.frightened = False
            return

        if self.wave_ticks_left is None:
            return

        self.wave_ticks_left -= 1
        if self.wave_ticks_left <= 0:
            if self.wave_index + 1 < len(self.mode_schedule):
                self.wave_index += 1
                self.global_mode, self.wave_ticks_left = self.mode_schedule[self.wave_index]
                for ghost in self.ghosts.values():
                    if ghost.mode is not GhostMode.EATEN:
                        ghost.trigger_reversal()
                        if ghost.mode is not GhostMode.FRIGHTENED:
                            ghost.mode = self.global_mode

    def _update_fruit_timer(self) -> None:
        if self.fruit_active:
            self.fruit_ticks_left -= 1
            if self.fruit_ticks_left <= 0:
                self.fruit_active = False
                self.fruit_ticks_left = 0

    def _handle_dot_eating(self) -> None:
        col, row = self.pacman.tile
        eaten = self.maze.eat_dot(col, row)
        if eaten is None:
            return

        self.dot_inactivity_ticks = 0

        if eaten == "pellet":
            self.add_score(PELLET_SCORE)
            self.pacman.eat_pause_ticks = PELLET_PAUSE_TICKS
            self.events.append("eat_pellet")
        else:
            self.add_score(POWER_PELLET_SCORE)
            self.pacman.eat_pause_ticks = POWER_PELLET_PAUSE_TICKS
            self.events.append("eat_power")
            self._trigger_frightened()

        self._on_dot_eaten_house_counters()

        # Check fruit triggers (70 and 170 dots eaten)
        dots_eaten = self.maze.dots_eaten
        if (
            self._fruits_spawned_this_level < len(FRUIT_DOT_TRIGGERS)
            and dots_eaten >= FRUIT_DOT_TRIGGERS[self._fruits_spawned_this_level]
        ):
            self._fruits_spawned_this_level += 1
            self.fruit_active = True
            self.fruit_ticks_left = self.rng.randint(FRUIT_MIN_TICKS, FRUIT_MAX_TICKS)
            self.fruit_symbol = self.level_spec.bonus_symbol
            self.fruit_points = self.level_spec.bonus_points

        # Check level clear
        if self.maze.dots_remaining == 0:
            self.state = GameState.LEVEL_CLEAR
            self.state_timer = LEVEL_CLEAR_TICKS
            self.fruit_active = False
            self.events.append("level_clear")

    def _trigger_frightened(self) -> None:
        self.fright_ghosts_eaten = 0
        fright_secs = self.level_spec.fright_time

        for ghost in self.ghosts.values():
            if ghost.mode is not GhostMode.EATEN:
                ghost.trigger_reversal()

        if fright_secs > 0.0:
            self.fright_ticks_left = int(round(fright_secs * FPS))
            for ghost in self.ghosts.values():
                if ghost.mode is not GhostMode.EATEN:
                    ghost.mode = GhostMode.FRIGHTENED
                    ghost.frightened = True

    def _on_dot_eaten_house_counters(self) -> None:
        if self.use_global_dot_counter:
            self.global_dot_counter += 1
            if self.global_dot_counter == GLOBAL_DOT_LIMITS[GhostName.PINKY]:
                if self.ghosts[GhostName.PINKY].house_state is HouseState.IN_HOUSE:
                    self.ghosts[GhostName.PINKY].start_exit_house()
            elif self.global_dot_counter == GLOBAL_DOT_LIMITS[GhostName.INKY]:
                if self.ghosts[GhostName.INKY].house_state is HouseState.IN_HOUSE:
                    self.ghosts[GhostName.INKY].start_exit_house()
            elif self.global_dot_counter == GLOBAL_DOT_LIMITS[GhostName.CLYDE]:
                if self.ghosts[GhostName.CLYDE].house_state is HouseState.IN_HOUSE:
                    self.use_global_dot_counter = False
                    self.global_dot_counter = 0
                    self._check_house_releases()
            return

        # Personal dot counter: increment only the highest-priority ghost in the house
        for name in HOUSE_RELEASE_PRIORITY:
            if self.ghosts[name].house_state is HouseState.IN_HOUSE:
                self.personal_dot_counters[name] += 1
                break
        self._check_house_releases()

    def _check_house_releases(self) -> None:
        if self.use_global_dot_counter:
            return
        limits = get_personal_dot_limits(self.level)
        for name in HOUSE_RELEASE_PRIORITY:
            ghost = self.ghosts[name]
            if ghost.house_state is HouseState.IN_HOUSE:
                if self.personal_dot_counters[name] >= limits[name]:
                    ghost.start_exit_house()
                else:
                    break

    def _force_release_next_ghost(self) -> None:
        for name in HOUSE_RELEASE_PRIORITY:
            ghost = self.ghosts[name]
            if ghost.house_state is HouseState.IN_HOUSE:
                ghost.start_exit_house()
                return

    def _handle_fruit_eating(self) -> None:
        if not self.fruit_active:
            return
        dx = abs(self.pacman.x - FRUIT_POS_PX[0])
        dy = abs(self.pacman.y - FRUIT_POS_PX[1])
        if dx <= 6.0 and dy <= 6.0:
            self.fruit_active = False
            self.fruit_ticks_left = 0
            self.add_score(self.fruit_points)
            self.popups.append(
                ScorePopup(FRUIT_POS_PX[0], FRUIT_POS_PX[1], str(self.fruit_points), 90)
            )
            self.events.append("eat_fruit")

    def _ghost_speed_ratio(self, ghost: Ghost) -> float:
        spec = self.level_spec
        if ghost.mode is GhostMode.EATEN:
            return EYES_SPEED_RATIO
        if ghost.house_state is not HouseState.OUTSIDE:
            return HOUSE_SPEED_RATIO
        col, row = ghost.tile
        if self.maze.is_tunnel_tile(col, row):
            return spec.ghost_tunnel_speed
        if ghost.mode is GhostMode.FRIGHTENED:
            return spec.fright_ghost_speed
        if ghost.name is GhostName.BLINKY:
            elroy = self.elroy_level
            if elroy == 2:
                return spec.elroy2_speed
            if elroy == 1:
                return spec.elroy1_speed
        return spec.ghost_speed

    def _update_ghosts(self) -> None:
        pac_tile = self.pacman.tile
        pac_dir = self.pacman.direction
        blinky_tile = self.ghosts[GhostName.BLINKY].tile
        elroy_active = self.elroy_level > 0

        for ghost in (
            self.ghosts[GhostName.BLINKY],
            self.ghosts[GhostName.PINKY],
            self.ghosts[GhostName.INKY],
            self.ghosts[GhostName.CLYDE],
        ):
            speed = self._ghost_speed_ratio(ghost)
            revived = ghost.update(
                maze=self.maze,
                speed_ratio=speed,
                global_wave_mode=self.global_mode,
                pac_tile=pac_tile,
                pac_dir=pac_dir,
                blinky_tile=blinky_tile,
                rng=self.fright_rng,
                elroy_active=elroy_active if ghost.name is GhostName.BLINKY else False,
            )
            if revived and not self.use_global_dot_counter:
                self._check_house_releases()

        # Lift post-death Elroy suspension as soon as Clyde leaves the house
        if self.elroy_suspended and self.ghosts[GhostName.CLYDE].house_state is not HouseState.IN_HOUSE:
            self.elroy_suspended = False

    def _handle_ghost_collisions(self) -> bool:
        """Check Pac-Man vs ghosts. Returns True if a state transition occurred."""
        pac_tile = self.pacman.tile
        for ghost in self.ghosts.values():
            if ghost.house_state is not HouseState.OUTSIDE:
                continue
            if ghost.mode is GhostMode.EATEN:
                continue
            if ghost.tile != pac_tile:
                continue

            if ghost.mode is GhostMode.FRIGHTENED:
                pts = GHOST_EAT_SCORES[min(self.fright_ghosts_eaten, len(GHOST_EAT_SCORES) - 1)]
                self.fright_ghosts_eaten += 1
                self.add_score(pts)
                ghost.mode = GhostMode.EATEN
                ghost.frightened = False
                ghost.pending_reverse = False
                self.popups.append(ScorePopup(ghost.x, ghost.y, str(pts), EAT_GHOST_PAUSE_TICKS))
                self.state = GameState.EAT_GHOST_PAUSE
                self.state_timer = EAT_GHOST_PAUSE_TICKS
                self.events.append("eat_ghost")
                return True

            # Fatal collision
            self.deaths_per_level[self.level] = self.deaths_per_level.get(self.level, 0) + 1
            self.state = GameState.DYING
            self.state_timer = DYING_TICKS
            self.events.append("death")
            return True

        return False
