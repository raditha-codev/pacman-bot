import pytest

from helpers import clear_pellets, park_ghosts, place_pac, playing, run
from pacman import tables as T
from pacman.ai import BLINKY
from pacman.maze import LEFT, UP


def pct(r):
    return r * 5


@pytest.mark.parametrize("level,pac,ghost,tunnel,fpac,fghost", [
    (1, 80, 75, 40, 90, 50),
    (2, 90, 85, 45, 95, 55),
    (4, 90, 85, 45, 95, 55),
    (5, 100, 95, 50, 100, 60),
    (20, 100, 95, 50, 100, 60),
    (21, 90, 95, 50, 90, 60),
    (40, 90, 95, 50, 90, 60),
])
def test_speed_table(level, pac, ghost, tunnel, fpac, fghost):
    s = T.level_spec(level)
    assert (pct(s.pac_rate), pct(s.ghost_rate), pct(s.tunnel_rate)) == (pac, ghost, tunnel)
    assert (pct(s.fright_pac_rate), pct(s.fright_ghost_rate)) == (fpac, fghost)


@pytest.mark.parametrize("level,e1,s1,e2,s2", [
    (1, 20, 80, 10, 85), (2, 30, 90, 15, 95), (3, 40, 90, 20, 95), (5, 40, 100, 20, 105),
    (6, 50, 100, 25, 105), (9, 60, 100, 30, 105), (12, 80, 100, 40, 105),
    (15, 100, 100, 50, 105), (19, 120, 100, 60, 105), (30, 120, 100, 60, 105),
])
def test_elroy_table(level, e1, s1, e2, s2):
    s = T.level_spec(level)
    assert (s.elroy1_dots, pct(s.elroy1_rate), s.elroy2_dots, pct(s.elroy2_rate)) == (e1, s1, e2, s2)


def test_scatter_chase_schedule():
    assert T.mode_schedule(1) == (420, 1200, 420, 1200, 300, 1200, 300, T.INF)
    assert T.mode_schedule(2) == (420, 1200, 420, 1200, 300, 1033 * 60, 1, T.INF)
    assert T.mode_schedule(4) == T.mode_schedule(2)
    assert T.mode_schedule(5) == (300, 1200, 300, 1200, 300, 1037 * 60, 1, T.INF)
    assert T.mode_schedule(99) == T.mode_schedule(5)


def test_frightened_durations_and_flashes():
    secs = [T.level_spec(l).fright_ticks // 60 for l in range(1, 22)]
    assert secs == [6, 5, 4, 3, 2, 5, 2, 2, 1, 5, 2, 1, 1, 3, 1, 1, 0, 1, 0, 0, 0]
    flashes = [T.level_spec(l).flashes for l in range(1, 19)]
    assert flashes == [5, 5, 5, 5, 5, 5, 5, 5, 3, 5, 5, 3, 3, 5, 3, 3, 0, 3]


def test_game_follows_the_schedule_and_resets_on_death():
    g = playing()
    park_ghosts(g)
    clear_pellets(g, keep=[(26, 32)])
    place_pac(g, 1, 4, LEFT)
    seen = []
    for t in range(1, 1700):
        was = g.scatter
        g.tick()
        if g.scatter != was:
            seen.append((t, g.scatter))
    assert seen == [(420, False), (1620, True)]
    g._reset_actors()
    assert g.scatter and g.phase == 0 and g.mode_left == 420


def test_mode_timer_pauses_while_frightened():
    g = playing()
    park_ghosts(g)
    clear_pellets(g, keep=[(1, 6), (26, 32)])
    place_pac(g, 1, 7, UP)
    run(g, 10)
    assert g.fright_left > 0
    left = g.mode_left
    run(g, 100)
    assert g.mode_left == left
    run(g, 360)
    assert g.fright_left == 0 and g.mode_left < left


def test_fright_lasts_six_seconds_on_level_1_and_flashes_at_the_end():
    g = playing()
    park_ghosts(g)
    clear_pellets(g, keep=[(1, 6), (26, 32)])
    place_pac(g, 1, 7, UP)
    while g.fright_left == 0:
        g.tick()
    assert g.fright_left == 360
    assert not g.fright_flashing
    n = flash_ticks = 0
    whites = []
    while g.fright_left > 0:
        flash_ticks += g.fright_flashing
        whites.append(g.fright_white)
        g.tick()
        n += 1
    assert n == 360
    assert flash_ticks == 5 * 2 * T.FLASH_TICKS
    assert sum(1 for a, b in zip(whites, whites[1:]) if b and not a) == 5     # five white flashes


def test_pacman_speeds_up_while_ghosts_are_frightened():
    g = playing()
    assert g.pac_rate() == 16
    g.fright_left = 10
    assert g.pac_rate() == 18


def test_no_fright_on_level_19_but_ghosts_still_reverse():
    g = playing(level=19)
    park_ghosts(g, BLINKY)
    clear_pellets(g, keep=[(1, 6), (26, 32)])
    place_pac(g, 1, 7, UP)
    b = g.ghosts[BLINKY]
    while g.dots_eaten == 0:
        g.tick()
    assert g.fright_left == 0 and not b.frightened and b.reverse


def test_fixed_tick_is_60hz():
    assert T.FPS == 60
