from dataclasses import FrozenInstanceError

import pytest

from bench import GameResult, run_game, summarize
from pacman.bot import Bot
from pacman.constants import Direction
from pacman.game import Game
from pacman.ghosts import GhostKind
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
