from random import Random

import pytest

from pacman.constants import FRUIT_MAX_TICKS, FRUIT_MIN_TICKS, Direction, level_rules
from pacman.game import FRUIT_AWARD_TICKS, LEVEL_CLEAR_TICKS, READY_TICKS, Dot, Game, GameEvent, Phase
from pacman.ghosts import GhostKind
from pacman.maze import FRUIT_POSITION, PACMAN_START
from tests.helpers import playing_game


def test_ready_freezes_world_and_buffers_input():
    game = Game()
    for _ in range(READY_TICKS - 1):
        assert game.phase is Phase.READY
        assert game.step(Direction.RIGHT) is None
        assert game.pacman.position == PACMAN_START
    game.step()
    assert game.phase is Phase.PLAYING
    assert game.mode_controller.remaining == 420
    game.step()
    assert game.pacman.position == (PACMAN_START[0] + 1, PACMAN_START[1])


@pytest.mark.parametrize(
    ("position", "dot", "event", "points"),
    [
        ((104, 212), Dot.PELLET, GameEvent.PELLET, 10),
        ((16, 52), Dot.ENERGIZER, GameEvent.ENERGIZER, 50),
    ],
)
def test_dot_scoring(position, dot, event, points):
    game = playing_game(high_score=30)
    game.pacman.position = position
    assert game.step() is dot
    assert game.events == [event]
    assert game.score == points
    assert game.high_score == max(30, points)


def test_fruit_spawns_at_two_exact_dot_counts_and_times_out():
    game = playing_game(seed=73)
    rng = Random(73)
    for count in (69, 70, 169, 170, 171):
        game.pellets = set(sorted(game.maze.pellets)[:240 - count])
        game._update_fruit(Dot.PELLET)
        if count not in (70, 170):
            assert game.fruit_ticks == 0
            continue
        lifetime = rng.randint(FRUIT_MIN_TICKS, FRUIT_MAX_TICKS)
        assert FRUIT_MIN_TICKS <= game.fruit_ticks == lifetime <= FRUIT_MAX_TICKS
        for _ in range(lifetime - 1):
            game._update_fruit(None)
        assert game.fruit_ticks == 1
        game._update_fruit(None)
        assert game.fruit_ticks == 0
        assert game.score == 0


@pytest.mark.parametrize(("level", "points"), [(1, 100), (2, 300), (3, 500), (6, 700), (7, 1000), (9, 2000), (12, 3000), (13, 5000)])
def test_fruit_shared_tile_scores_and_displays_popup(level, points):
    game = playing_game(level=level)
    game.fruit_ticks = FRUIT_MIN_TICKS
    x, y = FRUIT_POSITION
    game.pacman.position = (x - 1, y)
    game.pacman.pause_ticks = 1
    game.step()
    assert game.score == 0
    game.step(Direction.RIGHT)
    assert game.pacman.position == FRUIT_POSITION
    assert game.score == points
    assert game.events == [GameEvent.FRUIT]
    assert game.fruit_ticks == 0
    assert game.fruit_award.points == points
    assert game.fruit_award_ticks == FRUIT_AWARD_TICKS
    for _ in range(FRUIT_AWARD_TICKS):
        game._update_fruit(None)
    assert game.fruit_award is None


def test_extra_life_only_once_when_crossing_threshold():
    game = playing_game()
    game.score = 9990
    game.pacman.position = (16, 52)
    game.step()
    assert game.events == [GameEvent.ENERGIZER, GameEvent.EXTRA_LIFE]
    assert game.score == game.high_score == 10040
    assert game.lives == 4
    game._award_points(10000, GameEvent.FRUIT)
    assert game.lives == 4
    assert game.events.count(GameEvent.EXTRA_LIFE) == 1


def test_last_dot_starts_four_flashes_then_next_level_resets_rules_and_house():
    game = playing_game()
    game.pellets = {(12, 26)}
    game.energizers.clear()
    game.house.personal_dots[GhostKind.CLYDE] = 23
    game.elroy_suspended = True
    game.pacman.position = (104, 212)
    assert game.step() is Dot.PELLET
    assert game.phase is Phase.LEVEL_CLEAR
    assert game.levels_cleared == 1
    state = False
    flashes = 0
    for _ in range(LEVEL_CLEAR_TICKS):
        white = game.maze_flash_white
        flashes += white and not state
        state = white
        game.step()
    assert flashes == 4
    assert game.phase is Phase.READY
    assert game.level == 2
    assert game.rules == level_rules(2)
    assert game.dots_remaining == 244
    assert game.elroy_stage == 0 and not game.elroy_suspended
    assert not any(game.house.personal_dots.values())
    assert game.house.global_dots is None
    assert game.score == game.high_score == 10
