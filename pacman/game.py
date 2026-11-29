"""Game orchestration: state machine, scoring, modes, ghost house, fruit."""
from __future__ import annotations

import random

from .constants import (
    FPS, PX_PER_FRAME_FULL,
    level_spec, pac_speed, ghost_speed, tunnel_speed, fright_ghost_speed,
    fright_pac_speed, scatter_chase_schedule, fruit_for_level,
    GHOST_EAT_POINTS, EXTRA_LIFE_AT, FRUIT_DOT_THRESHOLDS,
    FRUIT_LIFETIME_TICKS,
)
from .maze import Maze
from .entities import Pacman, Ghost

# Game-flow states.
ATTRACT = "attract"
READY = "ready"
PLAYING = "playing"
DYING = "dying"
CLEAR = "clear"
GAME_OVER = "gameover"

READY_TICKS = int(2.0 * FPS)        # "READY!" pause
DYING_TICKS = int(2.0 * FPS)        # death animation
CLEAR_TICKS = int(2.5 * FPS)        # maze flash
EYES_SPEED = PX_PER_FRAME_FULL * 1.6
HOUSE_GHOSTS = ("pinky", "inky", "clyde")   # release preference order
FRUIT_POS = (14, 20)                        # tile below the ghost house


class Fruit:
    __slots__ = ("name", "points", "x", "y", "timer")

    def __init__(self, name, points, tx, ty, timer):
        self.name = name
        self.points = points
        self.x = tx * 8 + 4
        self.y = ty * 8 + 4
        self.timer = timer


class Game:
    def __init__(self, seed: int = 1, level: int = 1, lives: int = 3,
                 high_score: int = 0):
        self.seed = seed
        self.level = level
        self.lives = lives
        self.score = 0
        self.high_score = max(high_score, 0)
        self.extra_life_given = False
        self.deaths = 0
        self.paused = False
        self.state = ATTRACT
        self.state_timer = 0
        self._rng = random.Random(seed)
        self._build_level()

    # ------------------------------------------------------------------ build
    def _build_level(self):
        """(Re)create maze, actors and timers for the current level."""
        self._spec = level_spec(self.level)
        self.maze = Maze()
        self.initial_pellets = self.maze.pellets_remaining()
        self.pacman = Pacman(self.maze)
        self._rng = random.Random(self.seed)
        self.ghosts = {n: Ghost(n, self.maze, self._rng) for n in
                       ("blinky", "pinky", "inky", "clyde")}
        self._schedule = scatter_chase_schedule(self.level)
        self.mode_index = 0
        self.mode = self._schedule[0][0]
        self.mode_timer = self._duration_ticks(self._schedule[0][1])
        self.mode_version = 0
        self.fright_timer = 0
        self.fruit = None
        self.fruit_threshold_index = 0
        self.dots_eaten = 0
        self.house_timer = 0
        self.global_dot_counter = 0
        self.global_counter_active = False
        self._configure_ghosts(fresh_level=True)
        self._update_speeds()
        self.state = READY
        self.state_timer = READY_TICKS

    def _duration_ticks(self, seconds):
        if seconds is None:
            return 10**9
        return max(1, int(seconds * FPS))

    def _configure_ghosts(self, fresh_level: bool):
        spec = self._spec
        blinky = self.ghosts["blinky"]
        blinky.reset_position()
        blinky.state = "normal"
        blinky.dir = "left"
        blinky.elroy_suspended = False if fresh_level else True
        blinky.mode_version_at_entry = self.mode_version
        for name in HOUSE_GHOSTS:
            g = self.ghosts[name]
            g.reset_position()
            g.state = "house"
            g.dot_limit = {"pinky": 0, "inky": spec["inky_dots"],
                           "clyde": spec["clyde_dots"]}[name]
            g.dot_counter = 0
            g.leave_delay = 0
            g.mode_version_at_entry = self.mode_version
            g.elroy_suspended = False
        # release every ghost whose dot limit is already met, in preference
        # order, with a small stagger so they file out of the house.
        stagger = 0
        for name in HOUSE_GHOSTS:
            g = self.ghosts[name]
            if g.dot_counter >= g.dot_limit:
                self._release_ghost(name, delay=stagger)
                stagger += 20

    def new_life_positions(self):
        """Reset actor positions after losing a life (dots stay eaten)."""
        self.pacman.reset_position()
        self.global_dot_counter = 0
        self.global_counter_active = True
        self.house_timer = 0
        self.fright_timer = 0
        self.mode_index = 0
        self.mode = self._schedule[0][0]
        self.mode_timer = self._duration_ticks(self._schedule[0][1])
        self.mode_version = 0
        for g in self.ghosts.values():
            g.reset_position()
            g.frightened = False
            g.eaten_chain = 0
        blinky = self.ghosts["blinky"]
        blinky.state = "normal"
        blinky.elroy_suspended = True      # Elroy suspended until Clyde exits
        spec = self._spec
        for name in HOUSE_GHOSTS:
            g = self.ghosts[name]
            g.state = "house"
            g.dot_limit = {"pinky": 0, "inky": spec["inky_dots"],
                           "clyde": spec["clyde_dots"]}[name]
            g.dot_counter = 0
            g.leave_delay = 0
            g.mode_version_at_entry = self.mode_version
        self._update_speeds()
        self.state = READY
        self.state_timer = READY_TICKS

    # ------------------------------------------------------------------ input
    def set_pacman_direction(self, direction: str):
        self.pacman.set_direction(direction)

    def start_game(self):
        """Leave the attract screen into the first READY!."""
        if self.state == ATTRACT:
            self.state = READY
            self.state_timer = READY_TICKS
            self._build_level()

    # ------------------------------------------------------------------ speeds
    def _update_speeds(self):
        level = self.level
        any_frightened = self.fright_timer > 0 and any(
            g.frightened for g in self.ghosts.values())
        self.pacman.speed = fright_pac_speed(level) if any_frightened else pac_speed(level)
        dots_left = self.maze.pellets_remaining()
        blinky_elroy = 0
        if not self.ghosts["blinky"].elroy_suspended:
            blinky_elroy = self._elroy_level(dots_left)
        for g in self.ghosts.values():
            if g.state == "eyes":
                g.speed = EYES_SPEED
            elif g.state in ("house", "leaving", "entering"):
                g.speed = ghost_speed(level) * 0.5
            elif g.frightened and self.fright_timer > 0:
                g.speed = fright_ghost_speed(level)
            elif g.name == "blinky" and blinky_elroy > 0:
                g.speed = self._elroy_speed(blinky_elroy)
                g.elroy = blinky_elroy
            else:
                tx, ty = g.tile()
                g.speed = tunnel_speed(level) if self.maze.is_in_tunnel(ty) else ghost_speed(level)
                if g.name == "blinky":
                    g.elroy = 0

    def _elroy_level(self, dots_left: int) -> int:
        spec = self._spec
        if dots_left <= spec["elroy2_dots"]:
            return 2
        if dots_left <= spec["elroy1_dots"]:
            return 1
        return 0

    def _elroy_speed(self, elroy: int) -> float:
        spec = self._spec
        frac = spec["elroy2"] if elroy == 2 else spec["elroy1"]
        return frac * PX_PER_FRAME_FULL

    # ------------------------------------------------------------------ tick
    def update(self):
        if self.paused:
            return
        if self.state == ATTRACT:
            return
        self.state_timer -= 1
        if self.state == READY:
            if self.state_timer <= 0:
                self.state = PLAYING
            return
        if self.state == DYING:
            if self.state_timer <= 0:
                if self.lives > 0:
                    self.new_life_positions()
                else:
                    self.state = GAME_OVER
                    self.state_timer = 10**9
            return
        if self.state == CLEAR:
            if self.state_timer <= 0:
                self.level += 1
                self._build_level()
            return
        if self.state == GAME_OVER:
            return
        self._tick_playing()

    def _tick_playing(self):
        self._tick_mode()
        self._tick_fright()
        self._tick_house()
        self._tick_pacman()
        for g in self.ghosts.values():
            g.update(self)
        self._tick_fruit()
        self._check_collisions()
        if self.maze.pellets_remaining() == 0:
            self.state = CLEAR
            self.state_timer = CLEAR_TICKS
        self._update_speeds()

    # -- scatter/chase mode timing ------------------------------------------
    def _tick_mode(self):
        if self.fright_timer > 0:
            return                       # clock paused while frightened
        dur = self._schedule[self.mode_index][1]
        if dur is None:
            return
        self.mode_timer -= 1
        if self.mode_timer <= 0:
            self.mode_index = min(self.mode_index + 1, len(self._schedule) - 1)
            self.mode = self._schedule[self.mode_index][0]
            self.mode_timer = self._duration_ticks(self._schedule[self.mode_index][1])
            self.mode_version += 1
            for g in self.ghosts.values():
                if g.state == "normal":
                    g.reverse_pending = True

    def _tick_fright(self):
        if self.fright_timer > 0:
            self.fright_timer -= 1
            if self.fright_timer <= 0:
                for g in self.ghosts.values():
                    g.frightened = False

    # -- Pac-Man --------------------------------------------------------------
    def _tick_pacman(self):
        self.pacman.update()
        pts, energizer = self.pacman.eat_at_center()
        if pts:
            self.score += pts
            self.dots_eaten += 1
            self.house_timer = 0
            self._after_dot(energizer)
        else:
            self.house_timer += 1
        self._check_extra_life()

    def _after_dot(self, energizer: bool):
        if energizer:
            self._trigger_fright()
            return
        while (self.fruit_threshold_index < len(FRUIT_DOT_THRESHOLDS)
               and self.dots_eaten >= FRUIT_DOT_THRESHOLDS[self.fruit_threshold_index]):
            if self.fruit is None:
                name, points = fruit_for_level(self.level)
                self.fruit = Fruit(name, points, *FRUIT_POS, FRUIT_LIFETIME_TICKS)
            self.fruit_threshold_index += 1
        if self.global_counter_active:
            # after a life is lost a single global counter replaces the
            # ghosts' personal dot counters
            self.global_dot_counter += 1
            return
        active = self._active_house_ghost()
        if active is not None:
            active.dot_counter += 1
            if active.dot_limit > 0 and active.dot_counter >= active.dot_limit:
                self._release_ghost(active.name)

    def _trigger_fright(self):
        if self._spec["fright_time"] <= 0:
            for g in self.ghosts.values():
                if g.state == "normal":
                    g.reverse_pending = True
            return
        self.fright_timer = self._duration_ticks(self._spec["fright_time"])
        for g in self.ghosts.values():
            if g.state == "normal":
                g.frightened = True
                g.reverse_pending = True
                g.eaten_chain = 0

    def _check_extra_life(self):
        if not self.extra_life_given and self.score >= EXTRA_LIFE_AT:
            self.extra_life_given = True
            self.lives += 1

    # -- ghost house -------------------------------------------------------------
    def _active_house_ghost(self):
        for name in HOUSE_GHOSTS:
            g = self.ghosts[name]
            if g.state == "house":
                return g
        return None

    def _release_ghost(self, name, delay=0):
        g = self.ghosts[name]
        if g.state != "house":
            return
        exit_dir = "left"
        if getattr(g, "mode_version_at_entry", self.mode_version) != self.mode_version:
            exit_dir = "right"
        g.release(exit_dir)
        g.leave_delay = delay

    def _tick_house(self):
        # Elroy suspension lifts once Clyde starts leaving the house.
        blinky = self.ghosts["blinky"]
        if blinky.elroy_suspended and self.ghosts["clyde"].state in ("leaving", "normal"):
            blinky.elroy_suspended = False

        house_present = any(self.ghosts[n].state == "house" for n in HOUSE_GHOSTS)
        if not house_present:
            return

        timer_limit = self._duration_ticks(self._spec["house_timer"])
        if self.global_counter_active:
            gc = self.global_dot_counter
            if gc == 7 and self.ghosts["pinky"].state == "house":
                self._release_ghost("pinky")
            if gc == 17 and self.ghosts["inky"].state == "house":
                self._release_ghost("inky")
            if gc >= 32:
                if self.ghosts["clyde"].state == "house":
                    self._release_ghost("clyde")
                    self.global_counter_active = False
                    self.global_dot_counter = 0
                # if Clyde is already out the counter keeps running (Dossier)
        else:
            # force a ghost out if Pac-Man stops eating dots
            if self.house_timer >= timer_limit:
                active = self._active_house_ghost()
                if active is not None:
                    self._release_ghost(active.name)
                self.house_timer = 0

    # -- fruit ---------------------------------------------------------------------
    def _tick_fruit(self):
        if self.fruit is not None:
            self.fruit.timer -= 1
            if self.fruit.timer <= 0:
                self.fruit = None

    def _check_fruit_eaten(self):
        if self.fruit is None:
            return
        if abs(self.pacman.x - self.fruit.x) < 8 and abs(self.pacman.y - self.fruit.y) < 8:
            self.score += self.fruit.points
            self.fruit = None
            self._check_extra_life()

    # -- collisions ------------------------------------------------------------------
    def _check_collisions(self):
        ptx, pty = self.pacman.tile()
        for g in self.ghosts.values():
            if g.state != "normal":
                continue
            if (ptx, pty) == g.tile():
                if g.frightened and self.fright_timer > 0:
                    self._eat_ghost(g)
                else:
                    self._kill_pacman()
                    return
        self._check_fruit_eaten()

    def _eat_ghost(self, g):
        idx = min(g.eaten_chain, len(GHOST_EAT_POINTS) - 1)
        self.score += GHOST_EAT_POINTS[idx]
        g.eaten_chain += 1
        g.eat()
        self._check_extra_life()

    def _kill_pacman(self):
        self.state = DYING
        self.state_timer = DYING_TICKS
        self.lives -= 1
        self.deaths += 1
        self.pacman.alive = False
        self.fright_timer = 0
        for g in self.ghosts.values():
            g.frightened = False

    # -- helpers -------------------------------------------------------------------------
    def pellets_eaten(self):
        return self.initial_pellets - self.maze.pellets_remaining()

    def level_cleared(self):
        return self.maze.pellets_remaining() == 0
