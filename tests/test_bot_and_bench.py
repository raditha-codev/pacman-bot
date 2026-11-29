"""Tests for the autonomous bot interface, safety behavior, and headless benchmark."""

from __future__ import annotations

from pacman.bot import PacManBot
from pacman.constants import Direction, GhostMode, GhostName, HouseState
from pacman.engine import GameEngine
from pacman.maze import tile_center_px


def test_bot_returns_valid_direction_without_mutating_engine() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    bot = PacManBot()

    obs = eng.get_observation()
    score_before = eng.score
    dots_before = eng.maze.dots_remaining
    pac_pos_before = (eng.pacman.x, eng.pacman.y)

    d = bot.choose_direction(obs)
    assert isinstance(d, Direction)
    assert d is not Direction.NONE
    assert eng.score == score_before
    assert eng.maze.dots_remaining == dots_before
    assert (eng.pacman.x, eng.pacman.y) == pac_pos_before


def test_bot_avoids_adjacent_dangerous_ghost() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    bot = PacManBot()

    # Place Pac-Man at (12, 26) and Blinky directly to his left at (11, 26) moving RIGHT
    eng.pacman.x, eng.pacman.y = tile_center_px(12, 26)
    eng.pacman.direction = Direction.LEFT
    blinky = eng.ghosts[GhostName.BLINKY]
    blinky.house_state = HouseState.OUTSIDE
    blinky.mode = GhostMode.CHASE
    blinky.x, blinky.y = tile_center_px(11, 26)
    blinky.direction = Direction.RIGHT

    d = bot.choose_direction(eng.get_observation())
    assert d is not Direction.LEFT


def test_bot_chases_nearby_frightened_ghost() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    bot = PacManBot()

    eng.pacman.x, eng.pacman.y = tile_center_px(12, 26)
    eng.pacman.direction = Direction.LEFT
    eng._trigger_frightened()

    # Put Blinky 2 tiles to the right at (14, 26) while frightened
    blinky = eng.ghosts[GhostName.BLINKY]
    blinky.house_state = HouseState.OUTSIDE
    blinky.mode = GhostMode.FRIGHTENED
    blinky.frightened = True
    blinky.x, blinky.y = tile_center_px(14, 26)
    blinky.direction = Direction.RIGHT

    d = bot.choose_direction(eng.get_observation())
    assert d is Direction.RIGHT
