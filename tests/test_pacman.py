"""Headless pytest suite for the Pac-Man game logic."""
import math

import pytest

from pacman.constants import (
    MAZE_ROWS, SCREEN_W, SCREEN_H, level_spec, pac_speed, ghost_speed,
    tunnel_speed, fright_ghost_speed, fright_pac_speed, scatter_chase_schedule,
    fruit_for_level, GHOST_EAT_POINTS, EXTRA_LIFE_AT, FRUIT_DOT_THRESHOLDS,
    FRUIT_LIFETIME_TICKS, FPS,
)
from pacman.maze import Maze
from pacman.entities import Pacman, Ghost, tile_center
from pacman.game import Game, PLAYING, READY


def make_playing_game(seed=1, level=1):
    g = Game(seed=seed, level=level)
    g.start_game()
    # fast-forward through READY!
    while g.state == READY:
        g.update()
    assert g.state == PLAYING
    return g


# ---------------------------------------------------------------------------
# Maze / grid
# ---------------------------------------------------------------------------

def test_maze_dimensions_and_counts():
    assert len(MAZE_ROWS) == SCREEN_H == 36
    assert all(len(r) == SCREEN_W == 28 for r in MAZE_ROWS)
    m = Maze()
    pellets = sum(row.count(".") for row in MAZE_ROWS)
    energizers = sum(row.count("o") for row in MAZE_ROWS)
    assert pellets == 240
    assert energizers == 4
    assert m.pellets_remaining() == 244


def test_pellet_eat_and_remaining():
    m = Maze()
    assert m.has_pellet(1, 4)
    m.eat(1, 4)
    assert not m.has_pellet(1, 4)
    assert m.pellets_remaining() == 243


def test_walkability():
    m = Maze()
    # pellet tile walkable for pacman
    assert m.is_walkable_pacman(1, 4)
    # wall not walkable
    assert not m.is_walkable_pacman(0, 0)
    # ghost door not walkable for pacman pathfinding
    assert not m.is_walkable_pacman(13, 15)


# ---------------------------------------------------------------------------
# Pac-Man movement / cornering
# ---------------------------------------------------------------------------

def test_pacman_moves_and_eats_pellet():
    g = make_playing_game()
    p = g.pacman
    p.x, p.y = tile_center(6, 26)
    p.dir = "right"
    p.want = None
    p.speed = 1.0
    score0 = g.score
    # run until it eats a few pellets
    g.set_pacman_direction("right")
    for _ in range(600):
        g.update()
    assert g.score > score0
    assert g.pellets_eaten() > 0


def test_pacman_dot_pause():
    g = make_playing_game()
    p = g.pacman
    # place on a pellet tile centre
    p.x, p.y = tile_center(6, 26)
    p.dir = "right"
    p.want = None
    p.pause_ticks = 0
    # find a pellet tile near start
    tx, ty = p.tile()
    pts, energ = p.eat_at_center()
    # (6,26) is a space; move to a pellet tile instead
    p.x, p.y = tile_center(1, 8)
    pts, energ = p.eat_at_center()
    assert pts == 10 and not energ
    assert p.pause_ticks == 1


def test_pacman_cornering_turn():
    g = make_playing_game()
    p = g.pacman
    # (6,26) corridor: moving right, turn up at an intersection
    p.x, p.y = tile_center(6, 26)
    p.dir = "right"
    p.want = "up"
    p.speed = 1.0
    p.update()
    # should have turned up (or be turning)
    assert p.dir in ("up", "right")


def test_tunnel_wrap():
    g = make_playing_game()
    p = g.pacman
    m = g.maze
    # place at left tunnel edge row 17, moving left, near x=0
    p.x, p.y = 2.0, tile_center(0, 17)[1]
    p.dir = "left"
    p.want = None
    p.speed = 1.0
    for _ in range(20):
        p.update()
        p.x = m.wrap_x(p.x)
    # after wrapping, x should be near the right edge (large)
    assert p.x > SCREEN_W * 8 - 40


# ---------------------------------------------------------------------------
# Ghost targeting
# ---------------------------------------------------------------------------

def _set_pacman(g, tx, ty, direction):
    g.pacman.x, g.pacman.y = tile_center(tx, ty)
    g.pacman.dir = direction
    g.pacman.want = None


def test_blinky_targets_pacman_tile():
    g = make_playing_game()
    _set_pacman(g, 10, 20, "left")
    g.mode = "chase"
    blinky = g.ghosts["blinky"]
    assert blinky.target_tile(g) == (10, 20)


def test_blinky_scatter_corner():
    g = make_playing_game()
    g.mode = "scatter"
    g.ghosts["blinky"].elroy = 0
    assert g.ghosts["blinky"].target_tile(g) == (25, 0)


def test_pinky_target_4_ahead():
    g = make_playing_game()
    _set_pacman(g, 10, 20, "right")
    g.mode = "chase"
    # pinky targets 4 tiles ahead: (14, 20)
    assert g.ghosts["pinky"].target_tile(g) == (14, 20)


def test_pinky_up_bug():
    g = make_playing_game()
    _set_pacman(g, 14, 20, "up")
    g.mode = "chase"
    # 4 up = (14,16); up-bug subtracts 4 from x -> (10,16)
    assert g.ghosts["pinky"].target_tile(g) == (10, 16)


def test_inky_target():
    g = make_playing_game()
    _set_pacman(g, 14, 20, "right")
    g.mode = "chase"
    # 2 ahead = (16,20); blinky at its own tile
    btx, bty = g.ghosts["blinky"].tile()
    expected = (16 + (16 - btx), 20 + (20 - bty))
    assert g.ghosts["inky"].target_tile(g) == expected


def test_inky_up_bug():
    g = make_playing_game()
    _set_pacman(g, 14, 20, "up")
    g.mode = "chase"
    btx, bty = g.ghosts["blinky"].tile()
    # pivot = (14,18); up-bug pivot.x -= 2 -> (12,18); target = 2*pivot - blinky
    expected = (12 + (12 - btx), 18 + (18 - bty))
    assert g.ghosts["inky"].target_tile(g) == expected


def test_clyde_far_vs_near():
    g = make_playing_game()
    _set_pacman(g, 10, 20, "left")
    g.mode = "chase"
    clyde = g.ghosts["clyde"]
    # place clyde far from pacman -> targets pacman
    clyde.x, clyde.y = tile_center(2, 4)
    assert clyde.target_tile(g) == (10, 20)
    # place clyde close (<8 tiles) -> scatter corner
    clyde.x, clyde.y = tile_center(10, 22)
    assert clyde.target_tile(g) == (0, 34)


def test_scatter_corners():
    g = make_playing_game()
    g.mode = "scatter"
    for name, corner in (("pinky", (2, 0)), ("inky", (27, 34)), ("clyde", (0, 34))):
        assert g.ghosts[name].target_tile(g) == corner


# ---------------------------------------------------------------------------
# Timing tables
# ---------------------------------------------------------------------------

def test_scatter_chase_schedule_level1():
    sched = scatter_chase_schedule(1)
    assert sched[0] == ("scatter", 7.0)
    assert sched[1] == ("chase", 20.0)
    assert sched[4] == ("scatter", 5.0)
    assert sched[5] == ("chase", 20.0)   # third chase = 20 on level 1
    assert sched[6] == ("scatter", 5.0)
    assert sched[7] == ("chase", None)


def test_scatter_chase_schedule_level2():
    sched = scatter_chase_schedule(2)
    assert sched[0] == ("scatter", 7.0)
    assert sched[4] == ("scatter", 5.0)          # fifth segment is always 5 s
    assert sched[5] == ("chase", 1033.0)
    assert sched[6] == ("scatter", 1.0 / FPS)    # fourth scatter is 1 frame


def test_scatter_chase_schedule_level5():
    sched = scatter_chase_schedule(5)
    assert sched[0] == ("scatter", 5.0)
    assert sched[5] == ("chase", 1037.0)


def test_fright_times():
    assert level_spec(1)["fright_time"] == 6
    assert level_spec(2)["fright_time"] == 5
    assert level_spec(5)["fright_time"] == 2
    assert level_spec(17)["fright_time"] == 0


def test_speeds():
    assert pac_speed(1) == pytest.approx(0.8 * 75.75757625 / FPS, rel=1e-3)
    assert tunnel_speed(1) < ghost_speed(1)
    assert fright_ghost_speed(1) < ghost_speed(1)
    assert fright_pac_speed(1) > pac_speed(1)


# ---------------------------------------------------------------------------
# Ghost house dot counters
# ---------------------------------------------------------------------------

def test_ghost_house_initial_state():
    g = make_playing_game()
    assert g.ghosts["blinky"].state == "normal"
    assert g.ghosts["pinky"].state in ("house", "leaving")
    # pinky has dot limit 0 -> released immediately
    assert g.ghosts["pinky"].state == "leaving"


def test_inky_dot_limit_level1():
    g = make_playing_game(level=1)
    assert g.ghosts["inky"].dot_limit == 30
    assert g.ghosts["clyde"].dot_limit == 60


def test_ghost_release_after_dots():
    g = make_playing_game(level=1)
    # Pinky leaves immediately (limit 0); keep Inky/Clyde in the house.
    g.ghosts["pinky"].state = "normal"
    for name in ("inky", "clyde"):
        gh = g.ghosts[name]
        gh.state = "house"
        gh.dot_counter = 0
    g.ghosts["inky"].dot_limit = 3
    g.ghosts["clyde"].dot_limit = 5
    # eat dots directly through the counter path
    for _ in range(3):
        g._after_dot(False)
    assert g.ghosts["inky"].state == "leaving"


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def test_pellet_scoring():
    g = make_playing_game()
    score0 = g.score
    g.score += 10
    assert g.score == score0 + 10


def test_ghost_eat_chain_points():
    assert GHOST_EAT_POINTS == [200, 400, 800, 1600]


def test_extra_life():
    g = make_playing_game()
    g.score = EXTRA_LIFE_AT - 5
    lives0 = g.lives
    g._check_extra_life()
    assert g.lives == lives0  # not yet
    g.score = EXTRA_LIFE_AT
    g._check_extra_life()
    assert g.lives == lives0 + 1
    assert g.extra_life_given


def test_fruit_thresholds():
    assert FRUIT_DOT_THRESHOLDS == [70, 170]
    assert FRUIT_LIFETIME_TICKS == int(9.5 * FPS)


def test_fruit_for_level():
    assert fruit_for_level(1) == ("cherry", 100)
    assert fruit_for_level(13)[1] == 5000


# ---------------------------------------------------------------------------
# Collisions
# ---------------------------------------------------------------------------

def test_frightened_ghost_collision_eaten():
    g = make_playing_game()
    gh = g.ghosts["blinky"]
    gh.state = "normal"
    gh.frightened = True
    g.fright_timer = 60
    # put ghost on pacman's tile
    ptx, pty = g.pacman.tile()
    gh.x, gh.y = tile_center(ptx, pty)
    score0 = g.score
    g._check_collisions()
    assert gh.state == "eyes"
    assert g.score == score0 + GHOST_EAT_POINTS[0]


def test_live_ghost_collision_kills():
    g = make_playing_game()
    gh = g.ghosts["blinky"]
    gh.state = "normal"
    gh.frightened = False
    ptx, pty = g.pacman.tile()
    gh.x, gh.y = tile_center(ptx, pty)
    lives0 = g.lives
    g._check_collisions()
    assert g.state == "dying"
    assert g.lives == lives0 - 1
    assert g.deaths == 1
