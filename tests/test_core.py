import math

import pytest

from pacman.bot import Bot
from pacman.constants import (
    DOWN,
    LEFT,
    RESTRICTED_UP_TILES,
    RIGHT,
    UP,
    fruit_for_level,
    level_spec,
    mode_schedule,
)
from pacman.entities import Ghost, PacMan
from pacman.game import FRUIT_TILE, Game
from pacman.maze import MAP_ROWS, Maze


def playing_game(seed=1, level=1):
    game = Game(seed=seed, autostart=True, persist_high_score=False)
    game.level = level
    game.state = "playing"
    game.paused = False
    return game


def test_maze_shape_and_pellet_counts():
    maze = Maze()
    assert len(MAP_ROWS) == 31
    assert all(len(row) == 28 for row in MAP_ROWS)
    assert len(maze.pellets) == 240
    assert len(maze.power_pellets) == 4
    assert maze.is_legal((0, 14))
    assert maze.is_legal((27, 14))


def test_pacman_moves_on_grid_and_clamps_at_wall():
    maze = Maze()
    pac = PacMan(maze)
    pac.set_tile_center((2, 1))
    pac.direction = LEFT
    pac.desired_direction = LEFT
    start_x = pac.x
    pac.update(75.75757625 * 0.8, 1 / 60)
    assert pac.x < start_x
    for _ in range(600):
        pac.update(75.75757625 * 0.8, 1 / 60)
    # The wall west of tile (1,1) stops Pac-Man at that tile center.
    assert pac.tile == (1, 1)
    assert pac.x == pytest.approx(12.0)


def test_pacman_buffered_early_corner_turn():
    maze = Maze()
    pac = PacMan(maze)
    pac.set_tile_center((1, 5))
    pac.direction = RIGHT
    pac.desired_direction = DOWN
    # Three pixels before center is inside the arcade pre-turn window.
    pac.x -= 3
    assert pac.try_turn()
    assert pac.direction == DOWN
    assert pac.y == pytest.approx(maze.center((1, 5))[1])
    # A real pre-turn does not teleport Pac-Man horizontally to the turn center.
    assert pac.x == pytest.approx(maze.center((1, 5))[0] - 3)


def test_collision_same_tile_causes_death():
    game = playing_game()
    game.pac.set_tile_center((5, 5))
    blinky = game.ghosts["blinky"]
    blinky.state = "active"
    blinky.set_tile_center((5, 5))
    game.check_collisions()
    assert game.state == "dying"


def test_frightened_collision_scores_chain_and_makes_eyes():
    game = playing_game()
    game.frightened_timer = 4.0
    game.pac.set_tile_center((5, 5))
    for i, name in enumerate(("blinky", "pinky", "inky", "clyde")):
        ghost = game.ghosts[name]
        ghost.state = "active"
        ghost.set_tile_center((5, 5))
        before = game.score
        game.check_collisions()
        assert ghost.state == "eyes"
        assert game.score - before == 200 << i
    assert game.ghosts_eaten == 4


def chase_game():
    game = playing_game()
    game.mode_index = 1  # first chase segment
    game.frightened_timer = 0
    return game


def test_blinky_targets_pacman_tile():
    game = chase_game()
    game.pac.set_tile_center((7, 9))
    assert game.ghosts["blinky"].target_tile(game) == (7, 9)


@pytest.mark.parametrize(
    "direction,expected",
    [(LEFT, (6, 10)), (RIGHT, (14, 10)), (DOWN, (10, 14)), (UP, (6, 6))],
)
def test_pinky_target_offsets_including_up_overflow(direction, expected):
    game = chase_game()
    game.pac.set_tile_center((10, 10))
    game.pac.direction = direction
    assert game.ghosts["pinky"].target_tile(game) == expected


def test_inky_target_vector_and_up_overflow():
    game = chase_game()
    game.pac.set_tile_center((10, 10))
    game.pac.direction = RIGHT
    game.ghosts["blinky"].set_tile_center((8, 10))
    # Intermediate (12,10), doubled vector from Blinky = (16,10).
    assert game.ghosts["inky"].target_tile(game) == (16, 10)
    game.pac.direction = UP
    # Up overflow makes the intermediate (8,8), not (10,8).
    assert game.ghosts["inky"].target_tile(game) == (8, 6)


def test_clyde_targets_pacman_until_inside_eight_tiles():
    game = chase_game()
    game.pac.set_tile_center((10, 10))
    clyde = game.ghosts["clyde"]
    clyde.set_tile_center((20, 10))
    assert clyde.target_tile(game) == (10, 10)
    clyde.set_tile_center((12, 10))
    assert clyde.target_tile(game) == clyde.scatter_tile


def test_ghost_direction_choice_distance_and_tie_order():
    game = chase_game()
    ghost = game.ghosts["blinky"]
    ghost.set_tile_center((1, 5))
    ghost.direction = RIGHT
    # Target below is closer than continuing horizontally.
    chosen = ghost.choose_direction(game, (1, 8))
    assert chosen == DOWN


def test_restricted_tiles_forbid_up_in_scatter_and_chase():
    game = chase_game()
    ghost = game.ghosts["blinky"]
    tile = next(iter(RESTRICTED_UP_TILES))
    ghost.set_tile_center(tile)
    ghost.direction = LEFT
    if game.maze.is_legal((tile[0], tile[1] - 1)):
        chosen = ghost.choose_direction(game, (tile[0], tile[1] - 5))
        assert chosen != UP


def test_mode_timing_schedule_by_level():
    l1 = mode_schedule(1)
    assert [x[1] for x in l1[:4]] == [7, 20, 7, 20]
    assert l1[4] == ("scatter", 5)
    assert l1[5] == ("chase", 20)
    assert l1[6] == ("scatter", 5)
    l2 = mode_schedule(2)
    assert l2[5] == ("chase", 1033)
    assert l2[6][1] == pytest.approx(1 / 60)
    l5 = mode_schedule(5)
    assert l5[0] == ("scatter", 5)
    assert l5[5] == ("chase", 1037)


def test_level_speed_and_fright_tables():
    assert level_spec(1)["pac"] == 80
    assert level_spec(1)["ghost"] == 75
    assert level_spec(1)["fright_time"] == 6
    assert level_spec(2)["elroy1_dots"] == 30
    assert level_spec(5)["pac"] == 100
    assert level_spec(9)["flashes"] == 3
    assert level_spec(21)["pac"] == 90
    assert level_spec(25)["fright_time"] == 0


def test_personal_dot_counters_level_one():
    game = Game(seed=1, autostart=True, persist_high_score=False)
    assert game.ghosts["pinky"].state == "leaving"
    assert game.ghosts["inky"].state == "house"
    for _ in range(30):
        game._increment_dot_counters()
    assert game.ghosts["inky"].state == "leaving"
    assert game.ghosts["clyde"].state == "house"
    for _ in range(60):
        game._increment_dot_counters()
    assert game.ghosts["clyde"].state == "leaving"


def test_global_dot_counter_after_life_lost():
    game = Game(seed=1, autostart=True, persist_high_score=False)
    game.reset_after_death()
    assert game.global_counter_active
    # Put all three counter-controlled ghosts back in the house for the rule test.
    for name in ("pinky", "inky", "clyde"):
        game.ghosts[name].state = "house"
    for _ in range(7):
        game._increment_dot_counters()
    assert game.ghosts["pinky"].state == "leaving"
    for _ in range(10):
        game._increment_dot_counters()
    assert game.ghosts["inky"].state == "leaving"
    for _ in range(15):
        game._increment_dot_counters()
    assert game.ghosts["clyde"].state == "house"
    assert not game.global_counter_active


def test_scoring_pellets_power_extra_life_and_high_score():
    game = playing_game()
    game.add_score(10)
    assert game.score == 10
    game.add_score(50)
    assert game.score == 60
    game.add_score(10000)
    assert game.lives == 4
    assert game.high_score == game.score


def test_fruit_schedule_and_spawn_thresholds():
    assert fruit_for_level(1) == ("cherry", 100)
    assert fruit_for_level(2) == ("strawberry", 300)
    assert fruit_for_level(4) == ("peach", 500)
    assert fruit_for_level(5) == ("apple", 700)
    assert fruit_for_level(13) == ("key", 5000)
    game = playing_game()
    for _ in range(69):
        game.dots_eaten += 1
    # Trigger through the normal threshold check by eating a real pellet.
    tile = next(iter(game.maze.pellets))
    game.pac.set_tile_center(tile)
    game.eat_tile_contents()
    assert game.fruit is not None
    assert 9.0 <= game.fruit.timer <= 10.0


def test_fruit_eaten_scores_value():
    game = playing_game()
    game.dots_eaten = 69
    tile = next(iter(game.maze.pellets))
    game.pac.set_tile_center(tile)
    game.eat_tile_contents()
    assert game.fruit is not None
    game.pac.set_tile_center(FRUIT_TILE)
    before = game.score
    game.eat_tile_contents()
    assert game.score - before >= 100
    assert game.fruit is None


def test_elroy_thresholds():
    game = playing_game()
    game.dots_remaining = 21
    assert game.elroy_level() == 0
    game.dots_remaining = 20
    assert game.elroy_level() == 1
    game.dots_remaining = 10
    assert game.elroy_level() == 2


def test_bot_returns_a_legal_direction_intent():
    game = playing_game()
    bot = Bot(game.maze)
    direction = bot.choose(game.visible_state())
    assert direction in {UP, LEFT, DOWN, RIGHT}


def test_direction_tie_break_order_up_left_down_right():
    game = chase_game()
    ghost = game.ghosts["blinky"]
    ghost.set_tile_center((1, 1))
    ghost.direction = DOWN  # reverse (up) is excluded
    # Down and right are equidistant from this target; down precedes right.
    assert ghost.choose_direction(game, (-7, -7)) == DOWN


def test_mode_change_reverses_active_ghosts_and_fright_pauses_clock():
    game = playing_game()
    blinky = game.ghosts["blinky"]
    blinky.state = "active"
    blinky.direction = RIGHT
    game.mode_index = 0
    game.mode_elapsed = 7.0 - 1 / 60
    game.update_mode_clock()
    assert game.mode_index == 1
    assert blinky.direction == LEFT
    elapsed = game.mode_elapsed
    index = game.mode_index
    game.frightened_timer = 1.0
    game.update_mode_clock()
    assert game.mode_index == index
    assert game.mode_elapsed == pytest.approx(elapsed)


def test_tunnel_uses_reduced_ghost_speed():
    game = playing_game()
    blinky = game.ghosts["blinky"]
    blinky.state = "active"
    blinky.set_tile_center((1, 14))
    tunnel_speed = game.ghost_speed(blinky)
    blinky.set_tile_center((8, 8))
    normal_speed = game.ghost_speed(blinky)
    assert tunnel_speed < normal_speed


def test_same_seed_bot_replay_is_deterministic():
    def run():
        game = playing_game(seed=7)
        bot = Bot(game.maze)
        for _ in range(1200):
            game.tick(bot.choose(game.visible_state()))
        return (
            game.score,
            game.pac.tile,
            tuple((name, g.tile, g.state) for name, g in game.ghosts.items()),
            game.dots_remaining,
        )

    assert run() == run()
