from random import Random

import pytest

from pacman.actors import PacMan
from pacman.constants import Direction as D, Mode, level_rules
from pacman.ghosts import Ghost, GhostKind as Kind, GhostStatus as Status, choose_direction
from pacman.maze import ARCADE_MAZE, tile_center
from pacman.modes import ModeController


def ghost(kind, tile, heading=D.LEFT):
    return Ghost(kind, tile_center(tile), heading)


@pytest.mark.parametrize(
    ("kind", "heading", "target"),
    [
        (Kind.BLINKY, D.LEFT, (10, 12)),
        (Kind.PINKY, D.RIGHT, (14, 12)),
        (Kind.PINKY, D.UP, (6, 8)),
        (Kind.INKY, D.DOWN, (16, 26)),
        (Kind.INKY, D.UP, (12, 18)),
    ],
)
def test_chase_targets(kind, heading, target):
    pacman = PacMan(tile_center((10, 12)), heading)
    blinky = ghost(Kind.BLINKY, (4, 2))
    assert ghost(kind, (4, 5)).target(pacman, blinky, Mode.CHASE) == target


def test_clyde_threshold_and_each_scatter_target():
    pacman = PacMan(tile_center((10, 12)))
    blinky = ghost(Kind.BLINKY, (4, 2))
    clyde = ghost(Kind.CLYDE, (2, 12))
    assert clyde.target(pacman, blinky, Mode.CHASE) == (10, 12)
    clyde.position = tile_center((3, 12))
    assert clyde.target(pacman, blinky, Mode.CHASE) == (0, 35)
    assert [ghost(kind, (2, 2)).target(pacman, blinky, Mode.SCATTER) for kind in Kind] == [
        (25, 0), (2, 0), (27, 35), (0, 35)
    ]
    assert blinky.target(pacman, blinky, Mode.SCATTER, elroy_stage=1) == (10, 12)


def test_direction_ties_exclude_reverse():
    assert choose_direction(ARCADE_MAZE, (6, 8), D.RIGHT, (6, 8)) is D.UP
    assert choose_direction(ARCADE_MAZE, (6, 8), D.DOWN, (6, 8)) is D.LEFT
    assert choose_direction(ARCADE_MAZE, (1, 8), D.DOWN, (1, 8)) is D.DOWN
    assert choose_direction(ARCADE_MAZE, (6, 8), D.RIGHT, (4, 8)) is D.UP


def test_restricted_up_and_clockwise_frightened_retry():
    intersection = (12, 14)
    assert choose_direction(ARCADE_MAZE, intersection, D.RIGHT, (12, 12)) is D.RIGHT
    assert choose_direction(ARCADE_MAZE, intersection, D.RIGHT, (12, 12), restrict_up=False) is D.UP
    # Seed 5 starts at down, then tries left (reverse) and up.
    assert choose_direction(ARCADE_MAZE, intersection, D.RIGHT, (12, 12), rng=Random(5)) is D.UP


def test_frightened_uses_no_random_choice_in_a_corridor():
    rng = Random(5)
    state = rng.getstate()
    assert choose_direction(ARCADE_MAZE, (1, 7), D.DOWN, (1, 7), rng=rng) is D.DOWN
    assert rng.getstate() == state


def test_roaming_plan_is_made_one_tile_ahead_and_kept_until_center():
    blinky = Ghost(Kind.BLINKY, (39, 68), D.RIGHT)
    target = (6, 4)
    decisions = []

    def choose(tile, direction):
        decisions.append(tile)
        return choose_direction(ARCADE_MAZE, tile, direction, target)

    blinky.move_roaming(ARCADE_MAZE, choose)
    assert decisions == [(6, 8)]
    assert blinky.next_direction is D.UP
    target = (25, 30)
    for _ in range(12):
        blinky.move_roaming(ARCADE_MAZE, choose)
    assert blinky.position == (52, 68)
    assert blinky.direction is D.RIGHT
    assert decisions == [(6, 8), (6, 7)]
    blinky.move_roaming(ARCADE_MAZE, choose)
    assert blinky.position == (52, 67)
    assert blinky.direction is D.UP


def test_forced_reversal_waits_for_next_tile_and_eyes_do_not_reverse():
    blinky = Ghost(Kind.BLINKY, (46, 68), D.RIGHT)

    def choose(tile, heading):
        return choose_direction(ARCADE_MAZE, tile, heading, (12, 8))

    blinky.signal_reversal()
    blinky.move_roaming(ARCADE_MAZE, choose)
    assert blinky.direction is D.RIGHT
    assert blinky.reverse_pending
    blinky.move_roaming(ARCADE_MAZE, choose)
    assert blinky.direction is D.LEFT
    assert not blinky.reverse_pending
    blinky.move_roaming(ARCADE_MAZE, choose)
    assert blinky.position == (47, 68)
    blinky.status = Status.EYES
    blinky.signal_reversal()
    assert not blinky.reverse_pending


def test_speed_precedence():
    rules = level_rules(2)
    blinky = ghost(Kind.BLINKY, (5, 17))
    assert blinky.speed(rules, elroy_stage=2) == 45
    blinky.frightened = True
    assert blinky.speed(rules, elroy_stage=2) == 45
    blinky.position = tile_center((6, 17))
    assert blinky.speed(rules, elroy_stage=2) == 55
    blinky.frightened = False
    assert blinky.speed(rules) == 85
    assert blinky.speed(rules, elroy_stage=1) == 90
    assert blinky.speed(rules, elroy_stage=2) == 95
    blinky.status = Status.EYES
    assert blinky.speed(rules) == 200


def test_mode_controller_advances_through_one_tick_scatter_to_final_chase():
    controller = ModeController(level_rules(2))
    for mode, ticks in controller.rules.mode_schedule:
        assert controller.mode is mode
        if ticks is None:
            assert not controller.advance()
        else:
            assert not any(controller.advance() for _ in range(ticks - 1))
            assert controller.advance()


@pytest.mark.parametrize("level", (1, 9, 17))
def test_frightened_pauses_schedule_and_flashes_correct_number_of_times(level):
    controller = ModeController(level_rules(level))
    controller.advance()
    remaining = controller.remaining
    controller.frighten()
    previous = False
    flashes = 0
    for _ in range(controller.rules.frightened_ticks):
        assert controller.mode is Mode.FRIGHTENED
        white = controller.flash_white
        flashes += white and not previous
        previous = white
        assert not controller.advance()
    assert flashes == controller.rules.frightened_flashes
    assert controller.mode is Mode.SCATTER
    assert not controller.flash_white
    assert controller.remaining == remaining
    assert not controller.advance()
    assert controller.remaining == remaining - 1
