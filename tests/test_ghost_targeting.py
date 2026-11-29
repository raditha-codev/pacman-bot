"""Tests for ghost targeting (including up-overflow bugs), movement rules, and Cruise Elroy."""

from __future__ import annotations

import random

from pacman.constants import (
    EYES_DOOR_TARGET_TILE,
    RESTRICTED_UP_TILES,
    SCATTER_TARGETS,
    Direction,
    GhostMode,
    GhostName,
    HouseState,
)
from pacman.engine import GameEngine
from pacman.entities import Ghost, compute_ghost_target
from pacman.maze import Maze, tile_center_px


def test_scatter_targets() -> None:
    pac_tile = (14, 26)
    for name, expected in SCATTER_TARGETS.items():
        target = compute_ghost_target(
            name=name,
            mode=GhostMode.SCATTER,
            pac_tile=pac_tile,
            pac_dir=Direction.LEFT,
            blinky_tile=(10, 10),
            self_tile=(10, 10),
            elroy_active=False,
        )
        assert target == expected


def test_blinky_chase_and_elroy_scatter_override() -> None:
    pac_tile = (10, 20)
    assert compute_ghost_target(
        GhostName.BLINKY, GhostMode.CHASE, pac_tile, Direction.RIGHT, (5, 5), (5, 5)
    ) == pac_tile

    # When Cruise Elroy is active, Blinky targets Pac-Man even during Scatter mode
    assert compute_ghost_target(
        GhostName.BLINKY, GhostMode.SCATTER, pac_tile, Direction.RIGHT, (5, 5), (5, 5), elroy_active=True
    ) == pac_tile


def test_pinky_chase_including_up_overflow_bug() -> None:
    pac = (14, 20)
    assert compute_ghost_target(GhostName.PINKY, GhostMode.CHASE, pac, Direction.RIGHT, (0, 0), (0, 0)) == (18, 20)
    assert compute_ghost_target(GhostName.PINKY, GhostMode.CHASE, pac, Direction.LEFT, (0, 0), (0, 0)) == (10, 20)
    assert compute_ghost_target(GhostName.PINKY, GhostMode.CHASE, pac, Direction.DOWN, (0, 0), (0, 0)) == (14, 24)
    # Arcade overflow bug: UP targets 4 up AND 4 left
    assert compute_ghost_target(GhostName.PINKY, GhostMode.CHASE, pac, Direction.UP, (0, 0), (0, 0)) == (10, 16)


def test_inky_chase_including_up_overflow_bug() -> None:
    pac = (14, 20)
    blinky = (12, 18)

    # Facing RIGHT: pivot = (16, 20), doubled vector from (12, 18) -> (20, 22)
    assert compute_ghost_target(
        GhostName.INKY, GhostMode.CHASE, pac, Direction.RIGHT, blinky, (1, 1)
    ) == (20, 22)

    # Facing UP (overflow bug): pivot = (12, 18), doubled vector from (10, 19) -> (14, 17)
    assert compute_ghost_target(
        GhostName.INKY, GhostMode.CHASE, pac, Direction.UP, (10, 19), (1, 1)
    ) == (14, 17)


def test_clyde_chase_threshold_at_8_tiles() -> None:
    pac = (14, 20)
    # Distance = 8 tiles exactly -> targets Pac-Man
    assert compute_ghost_target(
        GhostName.CLYDE, GhostMode.CHASE, pac, Direction.LEFT, (0, 0), (6, 20)
    ) == pac
    # Distance = 7 tiles (< 8) -> heads to scatter corner
    assert compute_ghost_target(
        GhostName.CLYDE, GhostMode.CHASE, pac, Direction.LEFT, (0, 0), (7, 20)
    ) == SCATTER_TARGETS[GhostName.CLYDE]


def test_eaten_ghost_targets_house_door() -> None:
    assert compute_ghost_target(
        GhostName.PINKY, GhostMode.EATEN, (1, 1), Direction.LEFT, (2, 2), (3, 3)
    ) == EYES_DOOR_TARGET_TILE


def test_ghost_tie_breaking_up_left_down_right() -> None:
    maze = Maze()
    ghost = Ghost(GhostName.BLINKY)
    ghost.mode = GhostMode.CHASE
    rng = random.Random(1)

    # At 4-way intersection (6, 8) approaching from RIGHT (moving LEFT):
    # Legal exits are UP (6, 7), LEFT (5, 8), DOWN (6, 9).
    # Target (6, 8) is equidistant (dist^2 = 1) from all three -> must pick UP.
    chosen = ghost.choose_direction_at_tile((6, 8), Direction.LEFT, maze, (6, 8), rng)
    assert chosen is Direction.UP

    # Approaching (6, 8) moving DOWN: legal exits are LEFT (5, 8), DOWN (6, 9), RIGHT (7, 8).
    # Target (6, 8) is equidistant from all three -> must pick LEFT over DOWN and RIGHT.
    chosen = ghost.choose_direction_at_tile((6, 8), Direction.DOWN, maze, (6, 8), rng)
    assert chosen is Direction.LEFT

    # Approaching (6, 8) moving RIGHT: legal exits are UP (6, 7), DOWN (6, 9), RIGHT (7, 8).
    # Target (7, 9) has dist^2 = 1 from DOWN (6, 9) and RIGHT (7, 8) -> must pick DOWN over RIGHT.
    chosen = ghost.choose_direction_at_tile((6, 8), Direction.RIGHT, maze, (7, 9), rng)
    assert chosen is Direction.DOWN


def test_restricted_up_tiles_blocked_in_scatter_chase_allowed_in_frightened() -> None:
    maze = Maze()
    ghost = Ghost(GhostName.BLINKY)
    rng = random.Random(1)

    for tile in RESTRICTED_UP_TILES:
        # Target directly above the restricted tile
        target = (tile[0], tile[1] - 5)
        ghost.mode = GhostMode.CHASE
        d_chase = ghost.choose_direction_at_tile(tile, Direction.LEFT, maze, target, rng)
        assert d_chase is not Direction.UP

        ghost.mode = GhostMode.SCATTER
        d_scatter = ghost.choose_direction_at_tile(tile, Direction.RIGHT, maze, target, rng)
        assert d_scatter is not Direction.UP

    # In frightened mode, UP is allowed at restricted tiles
    ghost.mode = GhostMode.FRIGHTENED
    tile = (12, 14)
    seen_up = False
    for seed in range(50):
        d = ghost.choose_direction_at_tile(tile, Direction.LEFT, maze, (0, 0), random.Random(seed))
        if d is Direction.UP:
            seen_up = True
            break
    assert seen_up


def test_mode_change_reverses_ghosts_but_fright_exit_does_not() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    blinky = eng.ghosts[GhostName.BLINKY]
    blinky.x, blinky.y = tile_center_px(10, 14)
    blinky.direction = Direction.LEFT

    # Force scatter -> chase transition
    eng.wave_ticks_left = 1
    eng._update_mode_timers()
    assert eng.global_mode is GhostMode.CHASE
    assert blinky.pending_reverse is True

    # Trigger frightened: schedules reversal
    blinky.pending_reverse = False
    eng._trigger_frightened()
    assert blinky.mode is GhostMode.FRIGHTENED
    assert blinky.pending_reverse is True

    # Exiting frightened does NOT schedule reversal
    blinky.pending_reverse = False
    eng.fright_ticks_left = 1
    eng._update_mode_timers()
    assert blinky.mode is GhostMode.CHASE
    assert blinky.pending_reverse is False


def test_cruise_elroy_thresholds_and_post_death_suspension() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    assert eng.elroy_level == 0

    # Remove dots down to 20 remaining -> Elroy 1 on level 1
    while eng.maze.dots_remaining > 20:
        eng.maze.pellets.pop()
    assert eng.elroy_level == 1
    assert eng._ghost_speed_ratio(eng.ghosts[GhostName.BLINKY]) == 0.80

    # Down to 10 remaining -> Elroy 2 on level 1
    while eng.maze.dots_remaining > 10:
        eng.maze.pellets.pop()
    assert eng.elroy_level == 2
    assert eng._ghost_speed_ratio(eng.ghosts[GhostName.BLINKY]) == 0.85

    # After losing a life, Elroy is suspended until Clyde exits the ghost house
    eng.elroy_suspended = True
    assert eng.elroy_level == 0
    eng.ghosts[GhostName.CLYDE].house_state = HouseState.EXITING
    eng._update_ghosts()
    assert eng.elroy_suspended is False
    assert eng.elroy_level == 2
