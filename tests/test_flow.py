import random

from helpers import clear_pellets, park_ghosts, place_ghost, place_pac, playing, run
from pacman import game as G
from pacman.ai import BLINKY
from pacman.maze import LEFT, RIGHT, idx


def signature(g):
    return (g.ticks, g.score, g.level, g.lives, g.pac.px, g.pac.py, bytes(g.pellets),
            tuple((gh.px, gh.py, gh.dir, gh.state) for gh in g.ghosts))


def play_random(seed, input_seed, n):
    g = G.Game(seed=seed)
    r = random.Random(input_seed)
    for i in range(n):
        g.tick(r.randrange(4) if i % 7 == 0 else None)
    return signature(g)


def test_same_seed_and_inputs_replay_exactly():
    assert play_random(11, 99, 4000) == play_random(11, 99, 4000)


def test_ready_screen_then_play():
    g = G.Game()
    assert g.state == G.READY
    run(g, G.FIRST_READY_TICKS - 1)
    assert g.state == G.READY and (g.pac.px, g.pac.py) == (111, 212)
    run(g, 1)
    assert g.state == G.PLAY


def test_death_costs_a_life_and_restarts_with_ready():
    g = playing()
    place_pac(g, 1, 8, LEFT)
    place_ghost(g, BLINKY, 2, 8, LEFT)
    eaten_before = g.dots_eaten
    while g.state == G.PLAY:
        g.tick()
    assert g.state == G.DYING
    run(g, G.DEATH_TICKS)
    assert g.state == G.READY and g.lives == 2 and g.state_timer == G.READY_TICKS
    assert (g.pac.px, g.pac.py) == (111, 212) and g.dots_eaten >= eaten_before   # dots stay eaten


def test_game_over_after_the_last_life():
    g = playing(lives=1)
    place_pac(g, 1, 8, LEFT)
    place_ghost(g, BLINKY, 2, 8, LEFT)
    run(g, 12 + G.DEATH_TICKS)
    assert g.over and g.lives == 0
    t = g.ticks
    run(g, 10)
    assert g.ticks == t                 # nothing advances after game over


def test_clearing_the_maze_advances_to_the_next_levels_table():
    g = playing()
    park_ghosts(g)
    clear_pellets(g, keep=[(10, 4)])
    g.dots_left, g.dots_eaten = 1, 243
    place_pac(g, 12, 4, LEFT)
    run(g, 30)
    assert g.state == G.LEVEL_CLEAR
    run(g, G.CLEAR_TICKS)
    assert g.state == G.READY and g.level == 2 and g.levels_cleared == 1
    assert g.dots_left == 244 and g.spec.fruit == "strawberry" and g.spec.pac_rate == 18
    assert g.lives == 3 and g.score == 10
