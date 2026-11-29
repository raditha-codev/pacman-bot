from dataclasses import FrozenInstanceError, replace

import pytest

from bench import GameResult, run_game, summarize
from pacman import bot as bot_module
from pacman.bot import Bot, _distances, _ghost_distances, _next_junction
from pacman.bot_preview import collision_risk
from pacman.constants import Direction, Mode, level_rules
from pacman.game import Game, Phase
from pacman.ghosts import GhostKind, GhostStatus
from pacman.house import DOOR_ENTRANCE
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


def test_schedule_inference_pauses_for_fright_and_score_freeze_and_resets_on_ready():
    bot = Bot()
    ready = observe(Game())
    playing = replace(ready, phase=Phase.PLAYING)
    bot._observe_schedule(playing)
    assert bot._schedule is None
    bot._observe_schedule(ready)
    bot._observe_schedule(playing)
    duration = level_rules(1).mode_schedule[0][1]
    assert bot._schedule.remaining == duration

    frightened = replace(playing, mode=Mode.FRIGHTENED, frightened_ticks=2, ghost_pause=True)
    bot._observe_schedule(frightened)
    bot._observe_schedule(frightened)
    bot._observe_schedule(replace(frightened, ghost_pause=False))
    bot._observe_schedule(replace(frightened, ghost_pause=False, frightened_ticks=1))
    bot._observe_schedule(playing)
    assert bot._schedule.remaining == duration - 1
    for _ in range(duration - 2):
        bot._observe_schedule(playing)
    assert bot._schedule.remaining == 1
    bot._observe_schedule(replace(playing, mode=Mode.CHASE))
    assert bot._schedule.base_mode is Mode.CHASE
    bot._observe_schedule(ready)
    assert bot._schedule is None


def test_worst_case_reachability_explores_intersection_turns_and_forced_reversal():
    tile = (7, 8)
    normal = _ghost_distances(tile, Direction.RIGHT)
    assert normal[(9, 9)] == normal[(10, 8)] == 3
    assert normal.get((6, 8), 99) > 3
    reversed_once = _ghost_distances(tile, Direction.RIGHT, 1)
    assert reversed_once[(6, 8)] == 3
    assert _next_junction(tile, Direction.RIGHT) == ((9, 8), 2)
    assert _next_junction((9, 8), Direction.RIGHT) == ((9, 8), 0)


def test_preview_predicts_a_scheduled_reversal_into_pacman():
    ready = observe(Game())
    blinky = replace(ready.ghosts[0], position=tile_center((3, 8)), direction=Direction.RIGHT)
    view = replace(
        ready, pacman_position=tile_center((2, 8)), pacman_direction=Direction.RIGHT, ghosts=(blinky,),
    )
    route = tuple((x, 8) for x in range(2, 11))
    args = view, route, level_rules(1), _distances((2, 8))
    assert collision_risk(*args) == 0
    assert collision_risk(*args, switch_in=1) > 0


def test_preview_only_counts_a_house_ghost_after_it_exits():
    ready = observe(Game())
    blinky, pinky, *_ = ready.ghosts
    x, y = DOOR_ENTRANCE
    blinky = replace(blinky, status=GhostStatus.HOUSE)
    pinky = replace(pinky, position=(x, y + 4))
    view = replace(
        ready, pacman_position=tile_center((11, 14)), pacman_direction=Direction.RIGHT,
        mode=Mode.CHASE, ghosts=(blinky, pinky),
    )
    args = tuple((i, 14) for i in range(11, 19)), level_rules(1), _distances((11, 14))
    assert collision_risk(view, *args) == 0
    departing = replace(view, ghosts=(blinky, replace(pinky, status=GhostStatus.EXITING)))
    assert collision_risk(departing, *args) > 0


def test_planner_avoids_an_imminent_collision_when_another_intent_is_safer(monkeypatch):
    start = (6, 8)
    view = replace(
        observe(Game()), pacman_position=tile_center(start), pacman_direction=Direction.RIGHT,
        phase=Phase.PLAYING,
    )
    monkeypatch.setattr(bot_module, "collision_risk", lambda *args, **kwargs: 0)
    preferred = Bot().choose(view)
    assert preferred is not None
    dx, dy = preferred.value
    preferred_next = (start[0] + dx, start[1] + dy)

    def preview(_view, route, *_args, **_kwargs):
        return 115 if route[1] == preferred_next else 0

    monkeypatch.setattr(bot_module, "collision_risk", preview)
    assert Bot().choose(view) not in (preferred, None)
    monkeypatch.setattr(bot_module, "collision_risk", lambda *args, **kwargs: 115)
    assert Bot().choose(view) is preferred
