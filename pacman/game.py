"""Fixed-tick game rules for the arcade Pac-Man recreation."""

from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass

from .constants import (
    DT,
    FPS,
    GLOBAL_DOT_LIMITS,
    GHOST_ORDER,
    HOUSE_PREFERENCE,
    LEFT,
    PERSONAL_DOT_LIMITS,
    RIGHT,
    fruit_for_level,
    level_spec,
    mode_schedule,
    speed_px,
)
from .entities import Ghost, PacMan
from .maze import Maze

READY_SECONDS = 2.0
DEATH_SECONDS = 1.6
LEVEL_CLEAR_SECONDS = 2.0
FRUIT_TILE = (14, 17)


@dataclass
class Fruit:
    name: str
    points: int
    timer: float


class Game:
    """Arcade rules, independent from pygame rendering.

    The simulation advances in fixed 1/60 second ticks. Rendering, human input
    and the autonomous player all sit outside this class.
    """

    def __init__(self, seed: int = 1, autostart: bool = False, persist_high_score: bool = True):
        self.seed = seed
        self.rng = random.Random(seed)
        self.maze = Maze()
        self.pac = PacMan(self.maze)
        self.ghosts = {name: Ghost(self.maze, name) for name in GHOST_ORDER}
        self.persist_high_score = persist_high_score
        self.high_score_path = os.path.join(os.path.expanduser("~"), ".pacman_bot_highscore")
        self.high_score = self._load_high_score() if persist_high_score else 0
        self.state = "attract"
        self.state_timer = 0.0
        self.paused = False
        self.score = 0
        self.lives = 3
        self.level = 1
        self.extra_life_awarded = False
        self.tick_count = 0
        self.deaths_by_level = {}
        self.levels_completed = 0
        self.fruit = None
        self.fruit_spawned = 0
        self.fruit_eaten = 0
        self.ghosts_eaten = 0
        self.ghost_chain = 0
        self.events = []
        if autostart:
            self.start_game()

    def _load_high_score(self):
        try:
            with open(self.high_score_path, "r", encoding="utf8") as fh:
                return int(fh.read().strip() or "0")
        except Exception:
            return 0

    def _save_high_score(self):
        if not self.persist_high_score:
            return
        try:
            with open(self.high_score_path, "w", encoding="utf8") as fh:
                fh.write(str(self.high_score))
        except Exception:
            pass

    def start_game(self):
        self.score = 0
        self.lives = 3
        self.level = 1
        self.extra_life_awarded = False
        self.deaths_by_level = {}
        self.levels_completed = 0
        self.ghosts_eaten = 0
        self.fruit_eaten = 0
        self.start_level()

    def start_level(self):
        self.maze.reset_pellets()
        self.dots_eaten = 0
        self.dots_remaining = 240
        self.fruit = None
        self.fruit_spawned = 0
        self.global_dot_counter = 0
        self.global_counter_active = False
        self.since_last_dot = 0.0
        self.ghost_chain = 0
        self.elroy_suspended = False
        for ghost in self.ghosts.values():
            ghost.reset()
        self.pac.reset()
        self.reset_mode_clock()
        self.release_initial_house_ghosts()
        self.state = "ready"
        self.state_timer = READY_SECONDS

    def reset_after_death(self):
        self.pac.reset()
        old_counters = {name: ghost.dot_counter for name, ghost in self.ghosts.items()}
        for ghost in self.ghosts.values():
            ghost.reset()
        for name, count in old_counters.items():
            self.ghosts[name].dot_counter = count
        self.elroy_suspended = True
        # Personal counters are disabled but retain their values; the global
        # counter starts over after every lost life.
        self.global_dot_counter = 0
        self.global_counter_active = True
        self.since_last_dot = 0.0
        self.ghost_chain = 0
        self.frightened_timer = 0.0
        self.reset_mode_clock()
        self.release_initial_house_ghosts(after_death=True)
        self.state = "ready"
        self.state_timer = READY_SECONDS

    def reset_mode_clock(self):
        self.schedule = mode_schedule(self.level)
        self.mode_index = 0
        self.mode_elapsed = 0.0
        self.frightened_timer = 0.0

    @property
    def spec(self):
        return level_spec(self.level)

    @property
    def base_mode(self):
        return self.schedule[self.mode_index][0]

    @property
    def ghost_mode(self):
        if self.frightened_timer > 0:
            return "frightened"
        return self.base_mode

    @property
    def playing(self):
        return self.state == "playing" and not self.paused

    def set_input(self, direction):
        self.pac.set_input(direction)

    def toggle_pause(self):
        if self.state in {"playing", "ready"}:
            self.paused = not self.paused

    def personal_limit(self, name):
        if self.level >= 3:
            return 0
        return PERSONAL_DOT_LIMITS[self.level][name]

    def release_initial_house_ghosts(self, after_death=False):
        if after_death:
            return
        for name in HOUSE_PREFERENCE:
            ghost = self.ghosts[name]
            if ghost.state == "house" and self.personal_limit(name) == 0:
                ghost.release(preferred_left=True)

    def preferred_house_ghost(self):
        for name in HOUSE_PREFERENCE:
            if self.ghosts[name].state == "house":
                return self.ghosts[name]
        return None

    def elroy_level(self):
        # After a death, Elroy is suspended while Clyde is still inside. This
        # matches the Dossier's description of the temporary restriction.
        if getattr(self, "elroy_suspended", False):
            if self.ghosts["clyde"].state == "house":
                return 0
            self.elroy_suspended = False
        if self.dots_remaining <= self.spec["elroy2_dots"]:
            return 2
        if self.dots_remaining <= self.spec["elroy1_dots"]:
            return 1
        return 0

    def add_score(self, points):
        old = self.score
        self.score += points
        if self.score > self.high_score:
            self.high_score = self.score
        if not self.extra_life_awarded and old < 10000 <= self.score:
            self.extra_life_awarded = True
            self.lives += 1
            self.events.append("extra_life")

    def _increment_dot_counters(self):
        self.since_last_dot = 0.0
        if self.global_counter_active:
            self.global_dot_counter += 1
            count = self.global_dot_counter
            for name in HOUSE_PREFERENCE:
                ghost = self.ghosts[name]
                if name == "clyde" and count == GLOBAL_DOT_LIMITS["clyde"] and ghost.state == "house":
                    # At exactly 32 Clyde's presence deactivates the global
                    # counter instead of releasing him; personal counters then
                    # resume. If Clyde has already been forced out, this check is
                    # missed permanently, reproducing the documented flaw.
                    self.global_counter_active = False
                    self.global_dot_counter = 0
                    break
                if ghost.state == "house" and count == GLOBAL_DOT_LIMITS[name]:
                    ghost.release(preferred_left=True)
            return

        preferred = self.preferred_house_ghost()
        if preferred is not None:
            preferred.dot_counter += 1
            if preferred.dot_counter >= self.personal_limit(preferred.name):
                preferred.release(preferred_left=True)

    def eat_tile_contents(self):
        tile = self.pac.tile
        ate = False
        if tile in self.maze.pellets:
            self.maze.pellets.remove(tile)
            self.dots_eaten += 1
            self.dots_remaining -= 1
            self.add_score(10)
            self.pac.freeze_frames = 1
            ate = True
        elif tile in self.maze.power_pellets:
            self.maze.power_pellets.remove(tile)
            self.dots_eaten += 1
            self.dots_remaining -= 1
            self.add_score(50)
            self.pac.freeze_frames = 3
            self.start_frightened()
            ate = True
        if ate:
            self._increment_dot_counters()
            if self.dots_eaten in (70, 170) and self.fruit is None and self.fruit_spawned < 2:
                name, points = fruit_for_level(self.level)
                self.fruit = Fruit(name, points, 9.0 + self.rng.random())
                self.fruit_spawned += 1
                self.events.append(f"fruit_{self.fruit_spawned}")

        if self.fruit is not None and tile == FRUIT_TILE:
            self.add_score(self.fruit.points)
            self.events.append(f"ate_{self.fruit.name}")
            self.fruit_eaten += 1
            self.fruit = None

    def start_frightened(self):
        # Even at zero-duration levels the power pellet causes a reversal.
        for ghost in self.ghosts.values():
            if ghost.state == "active":
                ghost.direction = (-ghost.direction[0], -ghost.direction[1])
        self.ghost_chain = 0
        duration = self.spec["fright_time"] or 0
        self.frightened_timer = float(duration)

    def update_mode_clock(self):
        if self.frightened_timer > 0:
            self.frightened_timer = max(0.0, self.frightened_timer - DT)
            return  # scatter/chase clock pauses while frightened
        self.mode_elapsed += DT
        while self.mode_index < len(self.schedule) - 1:
            mode, duration = self.schedule[self.mode_index]
            if self.mode_elapsed < duration:
                break
            self.mode_elapsed -= duration
            self.mode_index += 1
            for ghost in self.ghosts.values():
                if ghost.state == "active":
                    ghost.direction = (-ghost.direction[0], -ghost.direction[1])
                elif ghost.state == "house":
                    ghost.exit_right = True

    def update_house_timer(self):
        self.since_last_dot += DT
        limit = 4.0 if self.level < 5 else 3.0
        if self.since_last_dot >= limit:
            ghost = self.preferred_house_ghost()
            if ghost is not None:
                ghost.release(preferred_left=True)
                self.since_last_dot = 0.0

    def pac_speed(self):
        if self.ghost_mode == "frightened" and self.spec["fright_pac"] is not None:
            return speed_px(self.spec["fright_pac"])
        return speed_px(self.spec["pac"])

    def ghost_speed(self, ghost):
        if ghost.state == "eyes":
            return speed_px(150)
        if ghost.state in {"leaving", "entering", "house"}:
            return speed_px(60)
        if self.ghost_mode == "frightened" and self.spec["fright_ghost"] is not None:
            return speed_px(self.spec["fright_ghost"])
        if ghost.in_tunnel():
            return speed_px(self.spec["tunnel"])
        if ghost.name == "blinky":
            elroy = self.elroy_level()
            if elroy == 2:
                return speed_px(self.spec["elroy2"])
            if elroy == 1:
                return speed_px(self.spec["elroy1"])
        return speed_px(self.spec["ghost"])

    def check_collisions(self):
        if self.state != "playing":
            return
        pac_tile = self.pac.tile
        for ghost in self.ghosts.values():
            if ghost.state != "active" or ghost.tile != pac_tile:
                continue
            if self.ghost_mode == "frightened" and self.frightened_timer > 0:
                points = 200 << self.ghost_chain
                self.ghost_chain = min(self.ghost_chain + 1, 3)
                self.add_score(points)
                self.ghosts_eaten += 1
                ghost.state = "eyes"
                self.events.append(f"ate_{ghost.name}_{points}")
            else:
                self.state = "dying"
                self.state_timer = DEATH_SECONDS
                self.deaths_by_level[self.level] = self.deaths_by_level.get(self.level, 0) + 1
                self.events.append("death")
                break

    def update_playing(self):
        if getattr(self, "elroy_suspended", False) and self.ghosts["clyde"].state != "house":
            self.elroy_suspended = False
        self.update_mode_clock()
        self.update_house_timer()
        self.pac.update(self.pac_speed(), DT)
        self.eat_tile_contents()
        for ghost in self.ghosts.values():
            ghost.update(self, self.ghost_speed(ghost), DT)
        if self.fruit is not None:
            self.fruit.timer -= DT
            if self.fruit.timer <= 0:
                self.fruit = None
        self.check_collisions()
        if self.state == "playing" and not self.maze.pellets and not self.maze.power_pellets:
            self.state = "level_clear"
            self.state_timer = LEVEL_CLEAR_SECONDS
            self.levels_completed += 1
            self.events.append("level_clear")

    def tick(self, input_direction=None):
        """Advance exactly one fixed logic tick."""
        if input_direction is not None:
            self.set_input(input_direction)
        if self.paused:
            return
        self.tick_count += 1
        if self.state == "ready":
            self.state_timer -= DT
            if self.state_timer <= 0:
                self.state = "playing"
        elif self.state == "playing":
            self.update_playing()
        elif self.state == "dying":
            self.state_timer -= DT
            if self.state_timer <= 0:
                self.lives -= 1
                if self.lives <= 0:
                    self.state = "game_over"
                    self._save_high_score()
                else:
                    self.reset_after_death()
        elif self.state == "level_clear":
            self.state_timer -= DT
            if self.state_timer <= 0:
                self.level += 1
                self.start_level()

    def visible_state(self):
        """State a player can infer by watching the screen; used by the bot."""
        return {
            "tick": self.tick_count,
            "state": self.state,
            "level": self.level,
            "score": self.score,
            "lives": self.lives,
            "pac": (self.pac.x, self.pac.y, self.pac.direction, self.pac.tile),
            "ghosts": {
                name: {
                    "pos": (g.x, g.y),
                    "tile": g.tile,
                    "direction": g.direction,
                    "state": g.state,
                    "frightened": self.ghost_mode == "frightened" and g.state == "active",
                }
                for name, g in self.ghosts.items()
            },
            "mode": self.ghost_mode,
            "frightened_timer": self.frightened_timer,
            "pellets": set(self.maze.pellets),
            "power_pellets": set(self.maze.power_pellets),
            "fruit": None if self.fruit is None else (FRUIT_TILE, self.fruit.name, self.fruit.points, self.fruit.timer),
            "dots_remaining": self.dots_remaining if hasattr(self, "dots_remaining") else 240,
        }

    def result_summary(self, elapsed_seconds):
        return {
            "seed": self.seed,
            "score": self.score,
            "level": self.level,
            "levels_cleared": self.levels_completed,
            "lives": self.lives,
            "deaths": sum(self.deaths_by_level.values()),
            "deaths_by_level": {str(k): v for k, v in sorted(self.deaths_by_level.items())},
            "elapsed_seconds": round(elapsed_seconds, 3),
            "ticks": self.tick_count,
            "game_over": self.state == "game_over",
            "ghosts_eaten": self.ghosts_eaten,
            "fruit_eaten": self.fruit_eaten,
        }


def write_json(path, data):
    with open(path, "w", encoding="utf8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
