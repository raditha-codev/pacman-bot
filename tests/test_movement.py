import pytest

from pacman.actors import PacMan, PixelClock
from pacman.constants import BASE_SPEED, Direction, TICK_RATE
from pacman.game import Dot
from pacman.maze import ARCADE_MAZE, MAZE_ROWS, RESTRICTED_TILES, Maze, in_tunnel, tile_center
from tests.helpers import playing_game


def test_arcade_maze():
    maze = ARCADE_MAZE
    assert {len(row) for row in maze.rows} == {28}
    assert len(maze.rows) == 31
    assert len(maze.pellets) == 240
    assert maze.energizers == {(1, 6), (26, 6), (1, 26), (26, 26)}
    assert maze.door == {(13, 15), (14, 15)}
    assert RESTRICTED_TILES == {(12, 14), (15, 14), (12, 26), (15, 26)}
    assert RESTRICTED_TILES <= maze.floor
    assert not maze.walkable((13, 15))
    assert not maze.walkable((13, 17))
    assert not maze.walkable((0, 16))
    assert not maze.walkable((0, 14))
    assert maze.walkable((13, 15), allow_house=True)
    assert maze.walkable((13, 17), allow_house=True)
    assert [x for x in range(28) if in_tunnel((x, 17))] == [
        0, 1, 2, 3, 4, 5, 22, 23, 24, 25, 26, 27
    ]
    assert not in_tunnel((0, 16))


@pytest.mark.parametrize(
    "rows",
    [
        (),
        ("x" + MAZE_ROWS[0][1:], *MAZE_ROWS[1:]),
        (MAZE_ROWS[0][:13] + "." + MAZE_ROWS[0][14:], *MAZE_ROWS[1:]),
    ],
)
def test_invalid_maze(rows):
    with pytest.raises(ValueError):
        Maze(rows)


def test_straight_movement_stops_at_wall_and_reverses():
    game = playing_game()
    game.pellets.clear()
    game.pacman.position = tile_center((2, 4))
    for _ in range(12):
        assert game.step() is None
    assert game.pacman.tile == (1, 4)
    assert game.pacman.position == tile_center((1, 4))
    game.step(Direction.RIGHT)
    assert game.pacman.position == (13, 36)
    assert game.pacman.direction is Direction.RIGHT


@pytest.mark.parametrize(
    ("start", "direction", "expected"),
    [
        ((0, 140), Direction.LEFT, (223, 140)),
        ((223, 140), Direction.RIGHT, (0, 140)),
    ],
)
def test_tunnel_wrap(start, direction, expected):
    game = playing_game()
    game.pacman.position = start
    game.step(direction)
    assert game.pacman.position == expected


def test_buffered_pre_turn_is_faster_than_turning_at_center():
    early = PacMan(position=(47, 68), direction=Direction.RIGHT)
    at_center = PacMan(position=(47, 68), direction=Direction.RIGHT)
    early.queue_intent(Direction.UP)
    for _ in range(5):
        early.move_pixel(ARCADE_MAZE)
        at_center.move_pixel(ARCADE_MAZE)
    assert early.position == (52, 65)
    assert early.direction is Direction.UP
    assert early.intent is None
    assert at_center.position == (52, 68)
    at_center.queue_intent(Direction.UP)
    early.move_pixel(ARCADE_MAZE)
    at_center.move_pixel(ARCADE_MAZE)
    assert early.position == (52, 64)
    assert at_center.position == (52, 67)


@pytest.mark.parametrize(
    ("x", "direction", "after_first", "steps"),
    [
        (56, Direction.RIGHT, (55, 67), 4),
        (49, Direction.LEFT, (50, 67), 3),
    ],
)
def test_post_turn_window(x, direction, after_first, steps):
    pacman = PacMan(position=(x, 68), direction=direction)
    pacman.queue_intent(Direction.UP)
    pacman.move_pixel(ARCADE_MAZE)
    assert pacman.position == after_first
    for _ in range(steps):
        pacman.move_pixel(ARCADE_MAZE)
    assert pacman.position == (52, 68 - steps - 1)


def test_latest_intent_replaces_a_buffered_turn():
    pacman = PacMan(position=(47, 68), direction=Direction.RIGHT)
    pacman.queue_intent(Direction.UP)
    pacman.move_pixel(ARCADE_MAZE)
    assert pacman.intent is Direction.UP
    pacman.queue_intent(Direction.DOWN)
    for _ in range(4):
        pacman.move_pixel(ARCADE_MAZE)
    assert pacman.direction is Direction.DOWN
    assert pacman.position == (52, 71)


@pytest.mark.parametrize(
    ("dot", "pause", "start"),
    [
        (Dot.PELLET, 1, (104, 212)),
        (Dot.ENERGIZER, 3, (16, 52)),
    ],
)
def test_dot_pauses_keep_buffering_input(dot, pause, start):
    game = playing_game()
    game.pacman.position = start
    assert game.step() is dot
    assert game.dots_remaining == 243
    position = game.pacman.position
    for _ in range(pause):
        assert game.step(Direction.UP) is None
        assert game.pacman.position == position
    assert game.pacman.intent is Direction.UP
    game.step()
    assert game.pacman.position != position


@pytest.mark.parametrize("speed", [40, 75, 80, 90, 95, 100, 105, 200])
def test_pixel_clock_has_exact_fractional_average(speed):
    clock = PixelClock()
    ticks = 36000
    assert sum(clock.advance(speed) for _ in range(ticks)) == int(
        BASE_SPEED * ticks * speed / (TICK_RATE * 100)
    )
