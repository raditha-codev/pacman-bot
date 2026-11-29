from helpers import clear_pellets, place_pac, playing, run
from pacman import game as G
from pacman import tables as T
from pacman.ai import BLINKY, CLYDE, INKY, PINKY
from pacman.maze import LEFT, idx


def states(g):
    return [gh.state for gh in g.ghosts]


def eat(g, n=1):
    """Feed n dots to the counters without moving Pac-Man."""
    for _ in range(n):
        t = next(i for i, v in enumerate(g.pellets) if v == 1)
        g._eat_pellet(t)
        g.pac.pause = 0


def idle(g, n=1):
    for _ in range(n):
        g._update_house()


def test_dot_limit_tables():
    assert T.dot_limits(1) == (0, 0, 30, 60)
    assert T.dot_limits(2) == (0, 0, 0, 50)
    assert T.dot_limits(3) == (0, 0, 0, 0)
    assert T.release_timer_limit(1) == 240 and T.release_timer_limit(4) == 240
    assert T.release_timer_limit(5) == 180


def test_pinky_leaves_immediately_on_level_1():
    g = playing()
    idle(g)
    assert states(g) == [G.OUT, G.LEAVING, G.HOUSE, G.HOUSE]


def test_inky_leaves_after_30_dots_and_clyde_after_60_more():
    g = playing()
    idle(g)
    eat(g, 29); idle(g)
    assert g.ghosts[INKY].state == G.HOUSE and g.ghosts[INKY].dots == 29
    eat(g); idle(g)
    assert g.ghosts[INKY].state == G.LEAVING
    assert g.ghosts[CLYDE].dots == 0            # Clyde's counter only starts now
    eat(g, 59); idle(g)
    assert g.ghosts[CLYDE].state == G.HOUSE
    eat(g); idle(g)
    assert g.ghosts[CLYDE].state == G.LEAVING


def test_level_2_and_3_limits():
    g = playing(level=2)
    idle(g, 2)
    assert states(g) == [G.OUT, G.LEAVING, G.LEAVING, G.HOUSE]
    eat(g, 50); idle(g)
    assert g.ghosts[CLYDE].state == G.LEAVING
    g = playing(level=3)
    idle(g, 3)
    assert states(g) == [G.OUT, G.LEAVING, G.LEAVING, G.LEAVING]


def test_ghost_leaves_through_the_door_and_turns_left():
    g = playing()
    clear_pellets(g, keep=[(26, 32)])
    place_pac(g, 1, 4, LEFT)
    p = g.ghosts[PINKY]
    run(g, 80)
    assert p.state == G.OUT and p.py == 116 and p.dir == LEFT and p.px < 111


def test_ghost_exits_right_if_mode_changed_while_inside():
    g = playing()
    clear_pellets(g, keep=[(26, 32)])
    place_pac(g, 1, 4, LEFT)
    g.mode_left = 2
    p = g.ghosts[PINKY]
    run(g, 80)
    assert p.state == G.OUT and p.dir == G.RIGHT and p.px > 111


def test_timer_forces_ghosts_out_when_pacman_stops_eating():
    g = playing()
    idle(g)                                    # Pinky
    idle(g, 238)
    assert g.ghosts[INKY].state == G.HOUSE
    idle(g)                                    # 4 seconds since the last dot
    assert g.ghosts[INKY].state == G.LEAVING and g.ghosts[CLYDE].state == G.HOUSE
    idle(g, 240)
    assert g.ghosts[CLYDE].state == G.LEAVING


def test_eating_a_dot_resets_the_timer():
    g = playing()
    idle(g, 200)
    eat(g)
    idle(g, 200)
    assert g.ghosts[INKY].state == G.HOUSE


def test_global_counter_after_a_life_is_lost():
    g = playing()
    idle(g)
    eat(g, 5)
    g.state, g.state_timer = G.DYING, 1
    g.tick()                                   # life lost -> actors reset
    assert g.global_counter_on and g.global_count == 0 and g.lives == 2
    assert g.ghosts[INKY].dots == 5            # personal counters kept, not reset
    idle(g, 5)
    assert states(g) == [G.OUT, G.HOUSE, G.HOUSE, G.HOUSE]   # Pinky waits now too
    eat(g, 6); idle(g)
    assert g.ghosts[PINKY].state == G.HOUSE
    eat(g)
    assert g.ghosts[PINKY].state == G.LEAVING  # 7
    eat(g, 9)
    assert g.ghosts[INKY].state == G.HOUSE
    eat(g)
    assert g.ghosts[INKY].state == G.LEAVING   # 17
    assert g.ghosts[INKY].dots == 5            # personal counter untouched meanwhile
    eat(g, 14); idle(g)
    assert g.global_counter_on and g.ghosts[CLYDE].state == G.HOUSE
    eat(g)                                     # 32 with Clyde inside: back to personal counters
    assert not g.global_counter_on and g.global_count == 0
    idle(g)
    assert g.ghosts[CLYDE].state == G.HOUSE    # his own limit (60) still applies
    eat(g, 60); idle(g)
    assert g.ghosts[CLYDE].state == G.LEAVING


def test_global_counter_keeps_running_if_clyde_already_left():
    g = playing()
    g.global_counter_on = True
    g.ghosts[CLYDE].state = G.OUT
    eat(g, 40)
    assert g.global_counter_on and g.global_count == 40


def test_counters_reset_on_a_new_level():
    g = playing()
    idle(g)
    eat(g, 10)
    g.level = 2
    g._start_level()
    assert [gh.dots for gh in g.ghosts] == [0, 0, 0, 0] and not g.global_counter_on
