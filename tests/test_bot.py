from dataclasses import FrozenInstanceError

import pytest

from bench import GameResult, run_game, summarize
from pacman.bot import Bot, _distances
from pacman.bot_preview import collision_risk
from pacman.constants import Direction, level_rules
from pacman.game import Game
from pacman.ghosts import GhostKind
from pacman.maze import tile_center
from pacman.view import observe


def _snapshot(game):
    return {
        **vars(game),
        "pellets": frozenset(game.pellets),
        "energizers": frozenset(game.energizers),
        "events": tuple(game.events),
        "rng": game.rng.getstate(),
        "house": vars(game.house),
        "mode_controller": vars(game.mode_controller),
    }


def test_observation_is_an_immutable_snapshot():
    game = Game()
    view = observe(game)
    with pytest.raises(FrozenInstanceError):
        view.pacman_direction = Direction.UP
    with pytest.raises(FrozenInstanceError):
        view.ghosts[0].position = (0, 0)
    with pytest.raises(AttributeError):
        view.pellets.clear()
    game.pellets.clear()
    game.ghosts[GhostKind.BLINKY].position = (0, 0)
    assert len(view.pellets) == 240
    assert view.ghosts[0].position != (0, 0)
    assert not hasattr(view, "rng")


def test_bot_only_controls_game_through_recorded_intents():
    bot, played, replayed = Bot(), Game(seed=83), Game(seed=83)
    intents = []
    for _ in range(800):
        intent = bot.choose(observe(played))
        assert intent is None or isinstance(intent, Direction)
        intents.append(intent)
        played.step(intent)
    assert any(intent is not None for intent in intents)
    assert played.score > 0
    for intent in intents:
        replayed.step(intent)
    assert _snapshot(played) == _snapshot(replayed)


def test_benchmark_tick_cap_and_summary_units():
    assert run_game(81, tick_cap=50) == GameResult(81, 0, 1, 0, 0, 50, "tick_cap")
    summary = summarize([
        GameResult(81, 100, 1, 0, 3, 2900, "game_over"),
        GameResult(82, 3100, 2, 1, 2, 36000, "tick_cap"),
    ])
    assert summary["mean_score"] == summary["median_score"] == 1600
    assert summary["best_score"] == 3100
    assert summary["mean_levels_cleared"] == 0.5
    assert summary["deaths_per_level"] == 5 / 3
    assert summary["games_reached_level_2_plus"] == 1


def test_visible_state_preview_detects_head_on_collision_and_safe_turn():
    game = Game()
    game.pacman.position = tile_center((6, 8))
    game.pacman.direction = Direction.RIGHT
    blinky = game.ghosts[GhostKind.BLINKY]
    blinky.position = tile_center((8, 8))
    blinky.direction = Direction.LEFT
    view = observe(game)
    distances = _distances(game.pacman.tile)
    forward = ((6, 8), (7, 8), (8, 8), (9, 8), (10, 8), (11, 8))
    up = ((6, 8), (6, 7), (6, 6), (6, 5), (6, 4), (5, 4))
    assert collision_risk(view, forward, level_rules(1), distances) > 0
    assert collision_risk(view, up, level_rules(1), distances) == 0
