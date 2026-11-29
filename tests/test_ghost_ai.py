from helpers import clear_pellets, park_ghosts, place_ghost, place_pac, playing, run
from pacman import game as G
from pacman.ai import (BLINKY, CLYDE, INKY, PINKY, ahead, chase_target, choose_direction,
                       random_direction)
from pacman.maze import DOWN, LEFT, RIGHT, SCATTER_TARGETS, UP, idx


def chase(g):
    g.scatter = False
    g.mode_left = 10 ** 9
    return g


# ---- targeting ------------------------------------------------------------
def test_blinky_targets_pacmans_tile():
    assert chase_target(BLINKY, 10, 20, LEFT, 0, 0, 5, 5) == (10, 20)


def test_pinky_targets_four_ahead():
    assert chase_target(PINKY, 10, 20, LEFT, 0, 0, 0, 0) == (6, 20)
    assert chase_target(PINKY, 10, 20, RIGHT, 0, 0, 0, 0) == (14, 20)
    assert chase_target(PINKY, 10, 20, DOWN, 0, 0, 0, 0) == (10, 24)


def test_pinky_up_bug_adds_four_left():
    assert chase_target(PINKY, 10, 20, UP, 0, 0, 0, 0) == (6, 16)


def test_inky_doubles_the_vector_from_blinky():
    # two ahead of Pac-Man (facing right) is (12, 20); Blinky at (9, 18)
    assert chase_target(INKY, 10, 20, RIGHT, 9, 18, 0, 0) == (15, 22)
    assert chase_target(INKY, 10, 20, DOWN, 12, 20, 0, 0) == (8, 24)


def test_inky_up_bug():
    assert ahead(10, 20, UP, 2) == (8, 18)
    assert chase_target(INKY, 10, 20, UP, 8, 18, 0, 0) == (8, 18)
    assert chase_target(INKY, 10, 20, UP, 10, 20, 0, 0) == (6, 16)


def test_clyde_chases_when_far_and_retreats_when_near():
    assert chase_target(CLYDE, 10, 20, LEFT, 0, 0, 19, 20) == (10, 20)      # 9 tiles away
    assert chase_target(CLYDE, 10, 20, LEFT, 0, 0, 18, 20) == (10, 20)      # exactly 8 (Dossier: >= 8)
    assert chase_target(CLYDE, 10, 20, LEFT, 0, 0, 17, 20) == SCATTER_TARGETS[CLYDE]
    assert chase_target(CLYDE, 10, 20, LEFT, 0, 0, 15, 25) == SCATTER_TARGETS[CLYDE]  # sqrt(50) < 8


def test_scatter_corners():
    assert SCATTER_TARGETS == ((25, 0), (2, 0), (27, 35), (0, 35))
    g = playing()
    assert g.scatter
    for gh in g.ghosts:
        gh.state = G.OUT
        assert g.ghost_target(gh) == SCATTER_TARGETS[gh.id]


def test_game_targets_in_chase_use_live_positions():
    g = chase(playing())
    place_pac(g, 6, 23, UP)
    place_ghost(g, BLINKY, 9, 23, LEFT)
    inky, pinky = g.ghosts[INKY], g.ghosts[PINKY]
    inky.state = pinky.state = G.OUT
    assert g.ghost_target(g.ghosts[BLINKY]) == (6, 23)
    assert g.ghost_target(pinky) == (2, 19)
    assert g.ghost_target(inky) == (2 * 4 - 9, 2 * 21 - 23)


def test_eyes_target_the_house_entrance():
    g = playing()
    gh = place_ghost(g, PINKY, 6, 23, UP)
    gh.state = G.EYES
    assert g.ghost_target(gh) == (13, 14)


# ---- direction choice -----------------------------------------------------
def test_shortest_straight_line_distance_wins():
    t = idx(6, 8)                                   # 4-way intersection
    assert choose_direction(t, UP, 20, 8) == RIGHT
    assert choose_direction(t, UP, 6, 0) == UP
    assert choose_direction(t, RIGHT, 6, 30) == DOWN


def test_never_reverses():
    t = idx(6, 8)
    assert choose_direction(t, RIGHT, 0, 8) != LEFT      # target is straight behind
    assert choose_direction(idx(3, 4), RIGHT, 0, 4) == RIGHT   # corridor: only way is on


def test_ties_break_up_left_down_right():
    t = idx(6, 8)
    assert choose_direction(t, DOWN, 5, 9) == LEFT       # left and down tie; arriving down => up is the reverse
    assert choose_direction(t, RIGHT, 7, 7) == UP        # up and right tie
    assert choose_direction(t, UP, 6, 8) == UP           # up, left and right tie
    assert choose_direction(t, LEFT, 7, 9) == DOWN       # down and right tie (arriving left => right is the reverse)... 


def test_cannot_turn_up_on_restricted_tiles():
    for c, r in ((12, 14), (15, 14), (12, 26), (15, 26)):
        t = idx(c, r)
        assert choose_direction(t, LEFT, c, 0) == LEFT
        assert choose_direction(t, RIGHT, c, 0) == RIGHT
        assert choose_direction(t, LEFT, c, 0, restrict_up=False) == UP


def test_frightened_choice_is_random_then_clockwise():
    t = idx(6, 8)
    assert random_direction(t, UP, UP) == UP
    assert random_direction(t, UP, DOWN) == LEFT         # down is the reverse -> clockwise -> left
    corridor = idx(3, 4)                                  # only left/right open
    assert random_direction(corridor, RIGHT, UP) == RIGHT
    assert random_direction(corridor, RIGHT, LEFT) == RIGHT
    assert random_direction(idx(12, 14), LEFT, UP) == UP  # restriction ignored when frightened


def test_frightened_prng_is_seeded_and_resets_each_life():
    a, b = playing(seed=5), playing(seed=5)
    assert [a._next_random() for _ in range(50)] == [b._next_random() for _ in range(50)]
    first = playing(seed=5)._next_random()
    a._reset_actors()
    assert a._next_random() == first
    assert len({playing(seed=s)._next_random() for s in range(40)}) > 1


# ---- movement -------------------------------------------------------------
def test_ghost_follows_lookahead_decisions_to_target():
    g = chase(playing())
    park_ghosts(g, BLINKY)
    place_pac(g, 1, 8, UP)
    g.pac.intent = None
    gh = place_ghost(g, BLINKY, 12, 8, LEFT)
    g.spec = g.spec.__class__(**{**g.spec.__dict__, "pac_rate": 0})   # hold Pac-Man still
    seen = set()
    for _ in range(200):
        g.tick()
        seen.add(gh.tile)
        if g.state != G.PLAY:
            break
    assert g.state == G.DYING and idx(6, 8) in seen and gh.py == 8 * 8 + 4


def test_ghost_speed_level1_and_tunnel():
    g = playing()
    park_ghosts(g, BLINKY)
    place_pac(g, 26, 32, LEFT)
    gh = place_ghost(g, BLINKY, 20, 8, LEFT)
    x0 = gh.px
    run(g, 16)
    assert x0 - gh.px == 15                     # 75%
    gh = place_ghost(g, BLINKY, 4, 17, LEFT)
    x0 = gh.px
    run(g, 16)
    assert x0 - gh.px == 8                      # 40% in the tunnel


def test_ghost_wraps_through_tunnel():
    g = playing()
    park_ghosts(g, BLINKY)
    place_pac(g, 26, 32, LEFT)
    gh = place_ghost(g, BLINKY, 0, 17, LEFT)
    run(g, 100)
    assert gh.px > 200 and gh.dir == LEFT


def test_reversal_on_mode_change_happens_on_entering_next_tile():
    g = playing()
    park_ghosts(g, BLINKY)
    place_pac(g, 26, 32, LEFT)
    gh = place_ghost(g, BLINKY, 20, 8, LEFT)
    g.mode_left = 1
    g.tick()
    assert not g.scatter and gh.reverse and gh.dir == LEFT    # not yet
    start_tile = gh.tile
    while gh.tile == start_tile:
        g.tick()
    assert gh.dir == RIGHT and not gh.reverse
    run(g, 12)
    assert gh.dir == RIGHT and gh.px > 20 * 8


def test_no_reversal_when_fright_ends():
    g = playing()
    park_ghosts(g, BLINKY)
    place_pac(g, 26, 32, LEFT)
    gh = place_ghost(g, BLINKY, 20, 8, LEFT, frightened=True)
    g.fright_left = 2
    run(g, 3)
    assert not gh.frightened and not gh.reverse


def test_energizer_frightens_and_reverses():
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g, keep=[(1, 6), (1, 8)])
    place_pac(g, 1, 7, UP)
    gh = place_ghost(g, BLINKY, 20, 8, LEFT)
    gh.px += 4                           # far side of its tile, so the reversal is still pending
    while not gh.frightened:
        g.tick()
    assert g.fright_left > 0 and gh.reverse and gh.dir == LEFT
    while gh.reverse:
        g.tick()
    assert gh.dir == RIGHT


def test_eaten_ghost_returns_as_eyes_and_revives():
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g, keep=[(26, 32)])
    place_pac(g, 9, 14, RIGHT)
    gh = place_ghost(g, BLINKY, 11, 14, LEFT, frightened=True)
    g.fright_left = 600
    run(g, 10)
    assert gh.state == G.EYES and g.score == 200
    states = set()
    for _ in range(400):
        g.tick(LEFT)
        states.add(gh.state)
        if gh.state == G.OUT:
            break
    assert {G.ENTERING, G.LEAVING} <= states and gh.state == G.OUT
    assert not gh.frightened and (gh.px, gh.py) == (111, 116)


def test_elroy_thresholds_speed_and_scatter_target():
    g = playing()
    b = g.ghosts[BLINKY]
    g.dots_left = 21
    assert g.elroy == 0 and g.ghost_rate(b) == 15
    g.dots_left = 20
    assert g.elroy == 1 and g.ghost_rate(b) == 16          # 80%
    place_pac(g, 6, 23, LEFT)
    assert g.scatter and g.ghost_target(b) == (6, 23)      # keeps chasing in scatter
    g.dots_left = 10
    assert g.elroy == 2 and g.ghost_rate(b) == 17          # 85%
    g.elroy_suspended = True                               # after a death, until Clyde leaves
    assert g.elroy == 0 and g.ghost_target(b) == SCATTER_TARGETS[BLINKY]
    g._release(g.ghosts[CLYDE])
    assert g.elroy == 2
