"""Tests for maze geometry, Pac-Man tile movement, cornering, buffering, and tunnel wrap."""

from __future__ import annotations

from pacman.constants import (
    LOGICAL_WIDTH,
    PELLET_PAUSE_TICKS,
    POWER_PELLET_PAUSE_TICKS,
    TUNNEL_ROW,
    Direction,
)
from pacman.engine import GameEngine
from pacman.entities import PacMan
from pacman.maze import Maze, tile_center_px


def test_maze_dot_counts_and_dimensions() -> None:
    maze = Maze()
    assert len(maze.pellets) == 240
    assert len(maze.power_pellets) == 4
    assert maze.total_dots == 244
    assert maze.dots_remaining == 244
    assert maze.dots_eaten == 0
    # Ghost house door and interior are not walkable by Pac-Man
    assert not maze.is_walkable_for_pacman(13, 15)
    assert not maze.is_walkable_for_pacman(13, 17)
    # Side tunnel is walkable and marked as tunnel slowdown zone for ghosts
    assert maze.is_walkable_for_pacman(0, TUNNEL_ROW)
    assert maze.is_walkable_for_pacman(27, TUNNEL_ROW)
    assert maze.is_tunnel_tile(0, TUNNEL_ROW)
    assert maze.is_tunnel_tile(5, TUNNEL_ROW)
    assert not maze.is_tunnel_tile(6, TUNNEL_ROW)
    assert maze.is_tunnel_tile(22, TUNNEL_ROW)
    assert maze.is_tunnel_tile(27, TUNNEL_ROW)


def test_pacman_pre_turn_cornering_is_faster_than_late_turn() -> None:
    maze = Maze()

    # Approach intersection (6, 26) moving LEFT from (8, 26).
    # Pre-turn: queue UP early before reaching the center of (6, 26).
    pac_early = PacMan()
    pac_early.x, pac_early.y = tile_center_px(8, 26)
    pac_early.direction = Direction.LEFT
    pac_early.set_input(Direction.UP)

    # Late turn: wait until Pac-Man is at exact center of (6, 26), then queue UP.
    pac_late = PacMan()
    pac_late.x, pac_late.y = tile_center_px(8, 26)
    pac_late.direction = Direction.LEFT

    cx6, _ = tile_center_px(6, 26)
    for _ in range(30):
        pac_early.update(maze, 1.0)
        if pac_late.x <= cx6 and pac_late.queued_dir is Direction.NONE:
            pac_late.set_input(Direction.UP)
        pac_late.update(maze, 1.0)

    # Both turned UP along col 6, but pre-turn Pac-Man traveled further north (smaller y)
    assert pac_early.direction is Direction.UP
    assert pac_late.direction is Direction.UP
    assert pac_early.x == cx6
    assert pac_late.x == cx6
    assert pac_early.y < pac_late.y


def test_pacman_post_turn_cornering_snaps_to_centerline() -> None:
    maze = Maze()
    pac = PacMan()
    cx6, cy26 = tile_center_px(6, 26)
    # 2 pixels past center of (6, 26) while moving LEFT
    pac.x = cx6 - 2.0
    pac.y = cy26
    pac.direction = Direction.LEFT
    pac.set_input(Direction.UP)

    for _ in range(10):
        pac.update(maze, 1.0)

    assert pac.direction is Direction.UP
    assert pac.x == cx6
    assert pac.y < cy26


def test_pacman_turn_buffering_and_immediate_reversal() -> None:
    maze = Maze()
    pac = PacMan()
    # Mid-corridor at (9, 26): UP is blocked by wall, so buffering UP keeps moving LEFT until (6, 26)
    pac.x, pac.y = tile_center_px(9, 26)
    pac.direction = Direction.LEFT
    pac.set_input(Direction.UP)

    pac.update(maze, 1.0)
    assert pac.direction is Direction.LEFT
    assert pac.queued_dir is Direction.UP

    # Reversal to RIGHT happens immediately
    pac.set_input(Direction.RIGHT)
    pac.update(maze, 1.0)
    assert pac.direction is Direction.RIGHT


def test_pacman_tunnel_wrap_around() -> None:
    maze = Maze()
    pac = PacMan()
    _, cy = tile_center_px(0, TUNNEL_ROW)
    pac.x = 1.0
    pac.y = cy
    pac.direction = Direction.LEFT

    for _ in range(5):
        pac.update(maze, 1.0)

    assert pac.x > LOGICAL_WIDTH - 16.0
    assert pac.tile[1] == TUNNEL_ROW


def test_pacman_dot_eat_pauses() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)

    # Move Pac-Man onto a regular pellet tile (12, 26)
    eng.pacman.x, eng.pacman.y = tile_center_px(12, 26)
    eng.pacman.direction = Direction.LEFT
    eng._handle_dot_eating()
    assert eng.pacman.eat_pause_ticks == PELLET_PAUSE_TICKS

    # During pause tick, Pac-Man does not move
    pos_before = (eng.pacman.x, eng.pacman.y)
    eng.pacman.update(eng.maze, 1.0)
    assert (eng.pacman.x, eng.pacman.y) == pos_before
    assert eng.pacman.eat_pause_ticks == 0

    # Power pellet causes 3-tick pause
    eng.pacman.x, eng.pacman.y = tile_center_px(1, 26)
    eng._handle_dot_eating()
    assert eng.pacman.eat_pause_ticks == POWER_PELLET_PAUSE_TICKS
