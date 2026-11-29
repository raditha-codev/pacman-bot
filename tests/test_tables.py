from pacman import tables
from pacman.game import Game, PLAYING
from tests.helpers import playing_game, freeze_ghosts, place_pac
from pacman.maze import LEFT


def test_speed_tables():
    assert tables.pacman_speed(1) == (80, 90)
    assert tables.pacman_speed(3) == (90, 95)
    assert tables.pacman_speed(10) == (100, 100)
    assert tables.pacman_speed(21)[0] == 90
    assert tables.ghost_speed(1) == (75, 50, 40)
    assert tables.ghost_speed(4) == (85, 55, 45)
    assert tables.ghost_speed(5) == (95, 60, 50)


def test_speed_accumulator_matches_percentages():
    from pacman.actors import SpeedAccumulator
    acc = SpeedAccumulator()
    px = sum(acc.steps(100) for _ in range(99 * 60))
    assert px == 125 * 60  # 100% = 75.7576 px/s
    acc = SpeedAccumulator()
    assert sum(acc.steps(80) for _ in range(6000)) == int(6000 * 0.8 * 125 / 99)


def test_elroy_table():
    assert tables.elroy(1) == (20, 80, 10, 85)
    assert tables.elroy(2) == (30, 90, 15, 95)
    assert tables.elroy(5) == (40, 100, 20, 105)
    assert tables.elroy(19) == (120, 100, 60, 105)


def test_scatter_chase_schedule():
    s1, s2, s5 = tables.mode_schedule(1), tables.mode_schedule(2), tables.mode_schedule(5)
    assert s1 == [420, 1200, 420, 1200, 300, 1200, 300, None]
    assert s2 == [420, 1200, 420, 1200, 300, 1033 * 60, 1, None]
    assert s5 == [300, 1200, 300, 1200, 300, 1037 * 60, 1, None]


def test_fright_table():
    assert tables.fright(1) == (360, 5)
    assert tables.fright(9) == (60, 3)
    assert tables.fright(17) == (0, 0)
    assert tables.fright(19) == (0, 0)


def test_mode_timer_paused_while_frightened():
    g = playing_game()
    freeze_ghosts(g)
    g.fright_timer = 100
    g.mode_timer = 50
    for _ in range(10):
        g.tick()
    assert g.mode_timer == 50 and g.fright_timer == 90


def test_frightened_flashing_at_end():
    g = playing_game()
    g.fright_timer = 360
    assert not g.flashing()
    g.fright_timer = 5 * tables.FLASH_FRAMES
    assert g.flashing()


def test_energizer_frightens_and_reverses():
    g = playing_game()
    for _ in range(100):
        g.tick()
    g._energize()
    b = g.by_name["blinky"]
    assert b.frightened and b.reverse_pending and g.fright_timer == 360
    assert g.pac_speed() == 90 and g.ghost_speed(b) == 50


def test_level_17_energizer_only_reverses():
    g = playing_game(level=17)
    for _ in range(100):
        g.tick()
    g._energize()
    b = g.by_name["blinky"]
    assert not b.frightened and b.reverse_pending and g.fright_timer == 0


def test_elroy_triggers_and_speed():
    g = playing_game()
    b = g.by_name["blinky"]
    g.maze.dots = set(list(g.maze.dots)[:20])
    g.maze.energizers = set()
    assert g.elroy_level() == 1 and g.ghost_speed(b) == 80
    g.maze.dots = set(list(g.maze.dots)[:10])
    assert g.elroy_level() == 2 and g.ghost_speed(b) == 85
    g.elroy_suspended = True
    assert g.elroy_level() == 0 and g.ghost_speed(b) == 75


def test_elroy_scatter_targets_pacman():
    g = playing_game()
    b = g.by_name["blinky"]
    assert g.mode == "scatter" and g.ghost_target(b) == (25, 0)
    g.maze.dots = set(list(g.maze.dots)[:5])
    g.maze.energizers = set()
    assert g.ghost_target(b) == g.pac.tile
