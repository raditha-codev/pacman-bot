from helpers import clear_pellets, park_ghosts, place_pac, playing, run
from pacman import game as G
from pacman.maze import CX, CY, DOWN, LEFT, RIGHT, UP, idx


def quiet(level=1):
    g = playing(level=level)
    park_ghosts(g)
    clear_pellets(g)
    return g


def test_start_positions():
    g = G.Game()
    assert (g.pac.px, g.pac.py) == (111, 212) and g.pac.dir == LEFT
    assert [(gh.px, gh.py) for gh in g.ghosts] == [(111, 116), (111, 140), (95, 140), (127, 140)]
    assert [gh.state for gh in g.ghosts] == [G.OUT, G.HOUSE, G.HOUSE, G.HOUSE]


def test_level1_speed_is_one_pixel_per_tick():
    g = quiet()
    place_pac(g, 12, 26, LEFT)
    x0 = g.pac.px
    run(g, 16)
    assert x0 - g.pac.px == 16          # 80% = 16 px per 16 ticks


def test_full_speed_is_20_pixels_per_16_ticks():
    g = quiet(level=5)
    place_pac(g, 12, 26, LEFT)
    x0 = g.pac.px
    run(g, 16)
    assert x0 - g.pac.px == 20


def test_stops_at_wall_on_tile_centre():
    g = quiet()
    place_pac(g, 3, 4, LEFT)
    run(g, 60)
    assert (g.pac.px, g.pac.py) == (1 * 8 + CX, 4 * 8 + CY)
    assert not g.pac.moving


def test_one_frame_pause_per_dot():
    g = playing()
    park_ghosts(g)
    place_pac(g, 12, 4, LEFT)           # top corridor, dots all the way
    x0 = g.pac.px
    run(g, 90)
    # 8 px of travel + 1 frame pause per dot => 9 ticks per tile (~71% in the Dossier)
    assert x0 - g.pac.px == 80
    assert g.dots_eaten == 10


def test_three_frame_pause_for_energizer():
    g = playing()
    park_ghosts(g)
    clear_pellets(g, keep=[(1, 6)])
    place_pac(g, 1, 7, UP)
    run(g, 5)                           # 5 px up: crosses into row 6 and eats
    assert g.dots_eaten == 1
    y = g.pac.py
    run(g, 3)
    assert g.pac.py == y                # frozen for three frames
    run(g, 1)
    assert g.pac.py == y - 1


def test_buffered_turn_is_taken_at_the_next_opening():
    g = quiet()
    place_pac(g, 8, 8, LEFT, intent=None)
    g.tick(DOWN)                        # no opening down here: the intent is remembered
    assert g.pac.dir == LEFT
    run(g, 40)
    assert g.pac.dir == DOWN            # took the first opening (column 6)
    assert g.pac.px == 6 * 8 + CX


def test_blocked_intent_does_not_stop_pacman():
    g = quiet()
    place_pac(g, 9, 4, LEFT, intent=UP)  # wall above the whole top corridor
    x0 = g.pac.px
    run(g, 8)
    assert g.pac.dir == LEFT and x0 - g.pac.px == 8


def test_preturn_cuts_the_corner_diagonally():
    g = quiet()
    # Moving right along row 8 towards the intersection at column 6; turn up.
    place_pac(g, 5, 8, RIGHT, intent=UP)
    run(g, 5)                           # 5 px: first pixel of tile 6 (offset 0)
    assert g.pac.px == 6 * 8 and g.pac.dir == RIGHT
    g.tick()                            # earliest pre-turn pixel: turn already taken
    assert g.pac.dir == UP
    assert (g.pac.px, g.pac.py) == (6 * 8 + 1, 8 * 8 + CY - 1)   # moved diagonally
    run(g, 2)
    assert (g.pac.px, g.pac.py) == (6 * 8 + CX, 8 * 8 + CY - 3)  # on the new centre line
    g.tick()
    assert (g.pac.px, g.pac.py) == (6 * 8 + CX, 8 * 8 + CY - 4)  # now straight up


def test_preturn_pixels_three_from_left_four_from_right():
    for direction, start_col, expected in ((RIGHT, 5, 3), (LEFT, 7, 4)):
        g = quiet()
        place_pac(g, start_col, 8, direction, intent=UP)
        while g.pac.dir != UP:
            g.tick()
        # after the turn Pac-Man has already moved one diagonal step
        assert abs(g.pac.px - (6 * 8 + CX)) == expected - 1


def test_cornering_is_faster_than_turning_on_the_centre():
    def ticks_to_reach(pre_turn):
        g = quiet()
        place_pac(g, 4, 8, RIGHT)
        n = 0
        while g.pac.tile != idx(6, 6):
            if pre_turn or g.pac.px >= 6 * 8 + CX:
                g.tick(UP)
            else:
                g.tick()
            n += 1
        return n
    assert ticks_to_reach(True) == ticks_to_reach(False) - 3


def test_post_turn():
    g = quiet()
    place_pac(g, 6, 8, RIGHT)
    run(g, 2)                           # two pixels past the centre
    g.tick(UP)
    assert g.pac.dir == UP
    assert (g.pac.px, g.pac.py) == (6 * 8 + CX + 1, 8 * 8 + CY - 1)


def test_reverse_is_immediate():
    g = quiet()
    place_pac(g, 9, 8, LEFT)
    run(g, 2)
    x = g.pac.px
    g.tick(RIGHT)
    assert g.pac.dir == RIGHT and g.pac.px == x + 1


def test_pacman_wraps_through_the_tunnel():
    g = quiet()
    place_pac(g, 1, 17, LEFT)
    run(g, 60)
    assert g.pac.dir == LEFT and 20 * 8 < g.pac.px < 28 * 8


def test_pacman_cannot_enter_the_ghost_house():
    g = quiet()
    place_pac(g, 13, 14, LEFT, intent=DOWN)
    run(g, 12)
    assert g.pac.py == 14 * 8 + CY and g.pac.dir == LEFT
