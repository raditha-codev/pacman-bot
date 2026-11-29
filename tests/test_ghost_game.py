import pytest

from pacman.constants import SPEED_DENOMINATOR, Direction as D, Mode, level_rules
from pacman.game import DEATH_TICKS, GHOST_FREEZE_TICKS, RESPAWN_READY_TICKS, Dot, Phase
from pacman.ghosts import GhostKind as Kind, GhostStatus as Status
from pacman.house import DOOR_ENTRANCE, GhostHouse, initial_ghosts
from pacman.maze import PACMAN_START, tile_center
from tests.helpers import playing_game


def test_preferred_ghost_alone_counts_personal_dots():
    house = GhostHouse(level_rules(1))
    ghosts = initial_ghosts()
    house.advance(ghosts, dot_eaten=False)
    assert ghosts[Kind.PINKY].status is Status.EXITING
    for _ in range(29):
        house.advance(ghosts, dot_eaten=True)
    assert house.personal_dots == {Kind.PINKY: 0, Kind.INKY: 29, Kind.CLYDE: 0}
    assert ghosts[Kind.INKY].status is Status.HOUSE
    house.advance(ghosts, dot_eaten=True)
    assert ghosts[Kind.INKY].status is Status.EXITING
    for _ in range(59):
        house.advance(ghosts, dot_eaten=True)
    assert ghosts[Kind.CLYDE].status is Status.HOUSE
    house.advance(ghosts, dot_eaten=True)
    assert ghosts[Kind.CLYDE].status is Status.EXITING


def test_global_house_thresholds_preserve_personal_progress_after_death():
    house = GhostHouse(level_rules(1))
    house.personal_dots[Kind.CLYDE] = 59
    house.after_death()
    ghosts = initial_ghosts()
    expected_waiting = {6: 3, 7: 2, 16: 2, 17: 1, 31: 1, 32: 1}
    for dot in range(1, 33):
        house.advance(ghosts, dot_eaten=True)
        if dot in expected_waiting:
            assert sum(ghost.status is Status.HOUSE for ghost in ghosts.values()) == expected_waiting[dot]
    assert house.global_dots is None
    assert house.personal_dots[Kind.CLYDE] == 59
    house.advance(ghosts, dot_eaten=True)
    assert ghosts[Kind.CLYDE].status is Status.EXITING


def test_clyde_outside_at_32_leaves_global_counter_enabled():
    house = GhostHouse(level_rules(1))
    house.after_death()
    ghosts = initial_ghosts()
    ghosts[Kind.CLYDE].status = Status.ROAMING
    for _ in range(33):
        house.advance(ghosts, dot_eaten=True)
    assert house.global_dots == 33


@pytest.mark.parametrize(("level", "timeout"), [(1, 240), (5, 180)])
def test_no_dot_timer_resets_on_food_and_forces_only_preferred_ghost(level, timeout):
    house = GhostHouse(level_rules(level))
    house.after_death()
    ghosts = initial_ghosts()
    for _ in range(timeout - 1):
        house.advance(ghosts, dot_eaten=False)
    assert ghosts[Kind.PINKY].status is Status.HOUSE
    house.advance(ghosts, dot_eaten=True)
    for _ in range(timeout - 1):
        house.advance(ghosts, dot_eaten=False)
    assert ghosts[Kind.PINKY].status is Status.HOUSE
    house.advance(ghosts, dot_eaten=False)
    assert ghosts[Kind.PINKY].status is Status.EXITING
    assert ghosts[Kind.INKY].status is Status.HOUSE
    assert house.ticks_without_dot == 0


def test_game_mode_reversal_and_frightened_expiry():
    game = playing_game()
    blinky = game.ghosts[Kind.BLINKY]
    game.mode_controller.remaining = 1
    game.step()
    assert game.mode is Mode.CHASE
    assert blinky.reverse_pending
    assert game.ghosts[Kind.CLYDE].exit_right

    game._energize()
    assert game.mode is Mode.FRIGHTENED
    assert blinky.frightened
    game.mode_controller.frightened_remaining = 1
    blinky.reverse_pending = False
    game.step()
    assert game.mode is Mode.CHASE
    assert not blinky.frightened
    assert not blinky.reverse_pending


@pytest.mark.parametrize(("level", "mode", "blue"), [(1, Mode.FRIGHTENED, True), (17, Mode.SCATTER, False)])
def test_energizer_resets_chain_and_signals_reversal_even_without_blue(level, mode, blue):
    game = playing_game(level=level)
    game.pacman.position = (16, 52)
    game.ghost_chain = 3
    assert game.step() is Dot.ENERGIZER
    assert game.mode is mode
    assert game.ghost_chain == 0
    blinky = game.ghosts[Kind.BLINKY]
    assert blinky.frightened is blue
    if blue:
        assert blinky.reverse_pending
    else:
        assert not blinky.reverse_pending
        assert blinky.direction is D.RIGHT


def test_frightened_turns_are_deterministic_for_equal_game_seeds():
    games = [playing_game(seed=125), playing_game(seed=125)]
    original_rng_state = games[0].rng.getstate()
    for game in games:
        game.pacman.position = (16, 52)
        for _ in range(150):
            game.step()
    assert games[0].ghosts == games[1].ghosts
    assert games[0].rng.getstate() == games[1].rng.getstate() != original_rng_state


def test_elroy_thresholds_and_release_after_life_loss():
    game = playing_game()
    game.energizers.clear()
    game.pellets = set(sorted(game.pellets)[:21])
    assert game.elroy_stage == 0
    game.pellets.pop()
    assert game.elroy_stage == 1
    for _ in range(10):
        game.pellets.pop()
    assert game.elroy_stage == 2
    game.ghosts[Kind.BLINKY].position = game.pacman.position
    game._check_collisions()
    for _ in range(DEATH_TICKS):
        game.step()
    assert game.elroy_stage == 0
    for _ in range(RESPAWN_READY_TICKS):
        game.step()
    game.house.ticks_without_dot = game.rules.house_timeout_ticks - 1
    game.ghosts[Kind.PINKY].status = game.ghosts[Kind.INKY].status = Status.ROAMING
    game.step()
    assert game.ghosts[Kind.CLYDE].status is Status.EXITING
    assert game.elroy_stage == 2


def test_shared_tile_collision_starts_death_then_resets_positions_not_dots():
    game = playing_game()
    game.pacman.position = (12, 36)
    game.ghosts[Kind.BLINKY].position = (15, 36)
    game.pellets.remove((1, 4))
    game.house.personal_dots[Kind.INKY] = 16
    game.step()
    assert game.phase is Phase.DYING
    assert game.phase_ticks == DEATH_TICKS
    assert game.lives == 3
    for _ in range(DEATH_TICKS):
        game.step()
    assert game.lives == 2
    assert game.phase is Phase.READY
    for _ in range(RESPAWN_READY_TICKS):
        game.step()
    assert game.phase is Phase.PLAYING
    assert game.pacman.position == PACMAN_START
    assert game.ghosts[Kind.BLINKY].position == DOOR_ENTRANCE
    assert game.dots_remaining == 243
    assert game.house.global_dots == 0
    assert game.house.personal_dots[Kind.INKY] == 16
    assert game.mode_controller.remaining == 420


def test_last_life_enters_game_over():
    game = playing_game()
    game.lives = 1
    game.ghosts[Kind.BLINKY].position = game.pacman.position
    game._check_collisions()
    for _ in range(DEATH_TICKS):
        game.step()
    assert game.lives == 0
    assert game.phase is Phase.GAME_OVER
    assert game.step(D.RIGHT) is None


def test_tile_swap_is_not_a_collision_and_eyes_are_harmless():
    game = playing_game()
    game.pacman.position = (47, 68)
    game.pacman.direction = D.RIGHT
    blinky = game.ghosts[Kind.BLINKY]
    blinky.position = (48, 68)
    blinky.clock.remainder = SPEED_DENOMINATOR - 1
    game.step()
    assert game.pacman.tile == (6, 8)
    assert blinky.tile == (5, 8)
    assert game.phase is Phase.PLAYING
    blinky.status = Status.EYES
    blinky.position = game.pacman.position
    game._check_collisions()
    assert game.phase is Phase.PLAYING


def test_eating_frightened_ghosts_scores_chain_and_freezes_action():
    game = playing_game()
    game._energize()
    for kind, points in zip(Kind, (200, 400, 800, 1600)):
        ghost = game.ghosts[kind]
        ghost.status = Status.ROAMING
        ghost.position = game.pacman.position
        game._check_collisions()
        assert ghost.status is Status.EYES
        assert game.ghost_award.points == points
        assert game.freeze_ticks == GHOST_FREEZE_TICKS
        remaining = game.mode_controller.frightened_remaining
        for _ in range(GHOST_FREEZE_TICKS):
            game.step()
        assert game.ghost_award is None
        assert ghost.position == game.pacman.position == PACMAN_START
        assert game.mode_controller.frightened_remaining == remaining
    assert game.score == 3000


@pytest.mark.parametrize(
    ("kind", "start", "heading", "revived"),
    [
        (Kind.BLINKY, (1, 6), D.DOWN, Status.EXITING),
        (Kind.INKY, (26, 26), D.UP, Status.HOUSE),
    ],
)
def test_eyes_find_door_revive_and_exit(kind, start, heading, revived):
    game = playing_game()
    ghost = game.ghosts[kind]
    ghost.position = tile_center(start)
    ghost.status = Status.EYES
    ghost.direction = heading
    for _ in range(1500):
        game._step_ghost(ghost, 0)
        if ghost.status is revived:
            break
    assert ghost.status is revived
    assert not ghost.frightened
    ghost.signal_reversal()
    ghost.status = Status.EXITING
    for _ in range(120):
        game._step_ghost(ghost, 0)
        if ghost.status is Status.ROAMING:
            break
    assert ghost.status is Status.ROAMING
    assert ghost.direction is D.RIGHT
    assert ghost.position == DOOR_ENTRANCE
