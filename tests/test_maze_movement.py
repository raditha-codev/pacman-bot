from pacman.maze import Maze, UP, DOWN, LEFT, RIGHT, NO_UP_TILES, TUNNEL_ROW
from pacman.actors import PacMan, wrap_x
from tests.helpers import playing_game, place_pac


def test_maze_dimensions_and_pellets():
    m = Maze()
    assert len(m.dots) == 240 and len(m.energizers) == 4
    assert m.energizers == {(1, 6), (26, 6), (1, 26), (26, 26)}
    assert all(m.open(*t) for t in NO_UP_TILES)


def test_tunnel_is_open_off_screen_and_wraps():
    m = Maze()
    assert m.open(-1, TUNNEL_ROW) and m.open(28, TUNNEL_ROW)
    assert not m.open(-1, TUNNEL_ROW + 1)
    assert wrap_x(-9) == 231 and wrap_x(232) == -8


def test_pacman_stops_at_wall_centre():
    m = Maze()
    p = PacMan(1 * 8 + 3, 4 * 8 + 3)  # tile (1,4), wall to the left
    p.dir = LEFT
    for _ in range(10):
        p.step(m)
    assert p.x == 1 * 8 + 3 and p.tile == (1, 4)


def test_pacman_reverses_instantly():
    m = Maze()
    p = PacMan(5 * 8 + 3, 4 * 8 + 3)
    p.dir = LEFT
    p.want = RIGHT
    p.step(m)
    assert p.dir == RIGHT and p.x == 5 * 8 + 4


def test_cornering_pre_turn_moves_diagonally():
    m = Maze()
    # tile (6,8) is a junction with an opening upward to (6,7); approach from the left
    p = PacMan(6 * 8 + 0, 8 * 8 + 3)
    p.dir = RIGHT
    p.want = UP
    p.step(m)
    assert p.dir == UP
    assert (p.x, p.y) == (6 * 8 + 1, 8 * 8 + 2)  # one pixel up AND one toward the centre line
    p.step(m)
    p.step(m)
    assert p.x == 6 * 8 + 3  # aligned on the new centre line
    p.step(m)
    assert p.x == 6 * 8 + 3 and p.y == 8 * 8 - 1


def test_cornering_gains_distance_over_late_turn():
    m = Maze()
    early = PacMan(6 * 8 + 0, 8 * 8 + 3)
    early.dir, early.want = RIGHT, UP
    late = PacMan(6 * 8 + 0, 8 * 8 + 3)
    late.dir = RIGHT
    for i in range(6):
        if late.x == 6 * 8 + 3:
            late.want = UP
        early.step(m)
        late.step(m)
    assert early.y < late.y


def test_buffered_turn_is_taken_at_next_opening():
    m = Maze()
    p = PacMan(2 * 8 + 3, 8 * 8 + 3)  # screen row 8 corridor, moving right
    p.dir = RIGHT
    p.want = DOWN  # (2,9) is wall; next opening down is (6,9)
    for _ in range(40):
        p.step(m)
        if p.dir == DOWN:
            break
    assert p.dir == DOWN and p.tile[0] == 6


def test_cannot_turn_into_wall():
    m = Maze()
    p = PacMan(3 * 8 + 3, 8 * 8 + 3)
    p.dir = RIGHT
    p.want = UP  # (3,7) is wall
    p.step(m)
    assert p.dir == RIGHT


def test_eating_dot_pauses_pacman():
    g = playing_game()
    from tests.helpers import freeze_ghosts
    freeze_ghosts(g)
    place_pac(g, 5, 29, LEFT, ox=0)  # (4,29) has a dot
    score = g.score
    while g.score == score:
        g.tick()
    assert g.pac.pause == 1
    x = g.pac.x
    g.tick()
    assert g.pac.x == x
