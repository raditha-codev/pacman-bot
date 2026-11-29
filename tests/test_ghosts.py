from pacman.maze import Maze, UP, DOWN, LEFT, RIGHT
from pacman.actors import chase_target, choose_direction, SCATTER_TARGETS, FrightRNG, ahead
from tests.helpers import playing_game, place_pac


def test_blinky_targets_pacman_tile():
    assert chase_target("blinky", (10, 20), LEFT, (1, 1), (5, 5)) == (10, 20)


def test_pinky_four_ahead_and_up_bug():
    assert chase_target("pinky", (10, 20), LEFT, None, None) == (6, 20)
    assert chase_target("pinky", (10, 20), RIGHT, None, None) == (14, 20)
    assert chase_target("pinky", (10, 20), DOWN, None, None) == (10, 24)
    assert chase_target("pinky", (10, 20), UP, None, None) == (6, 16)  # 4 up AND 4 left


def test_inky_doubles_vector_from_blinky_with_up_bug():
    # pivot 2 right of Pac-Man = (12,20); blinky at (10,18) -> target (14,22)
    assert chase_target("inky", (10, 20), RIGHT, (10, 18), None) == (14, 22)
    # facing up: pivot (8,18); blinky (10,18) -> (6,18)
    assert chase_target("inky", (10, 20), UP, (10, 18), None) == (6, 18)
    assert ahead((10, 20), UP, 2) == (8, 18)


def test_clyde_switches_at_eight_tiles():
    far = chase_target("clyde", (10, 20), LEFT, None, (10, 28))   # exactly 8 -> chase
    near = chase_target("clyde", (10, 20), LEFT, None, (10, 27))  # 7 -> scatter corner
    assert far == (10, 20)
    assert near == SCATTER_TARGETS["clyde"]


def test_scatter_corners_distinct():
    assert len(set(SCATTER_TARGETS.values())) == 4
    assert SCATTER_TARGETS == {"blinky": (25, 0), "pinky": (2, 0), "inky": (27, 35), "clyde": (0, 35)}


def test_tie_break_prefers_up_then_left_then_down():
    m = Maze()
    tile = (6, 8)  # junction: exits up, left, down, right
    target = (5, 9)  # moving left: (5,8) and (6,9) are equidistant -> left beats down
    assert choose_direction(m, tile, LEFT, target) == LEFT


def test_never_reverses_voluntarily():
    m = Maze()
    # corridor tile moving right with target behind: must keep going right
    assert choose_direction(m, (3, 8), RIGHT, (0, 8)) == RIGHT


def test_no_up_tiles_block_upward_turn_except_frightened():
    m = Maze()
    target = (12, 0)  # straight up from (12,14)
    assert choose_direction(m, (12, 14), RIGHT, target) != UP
    rng = FrightRNG(0)
    seen = {choose_direction(m, (12, 14), RIGHT, target, True, rng) for _ in range(200)}
    assert UP in seen


def test_frightened_choice_is_valid_and_deterministic():
    m = Maze()
    a, b = FrightRNG(7), FrightRNG(7)
    seq_a = [choose_direction(m, (6, 8), DOWN, (0, 0), True, a) for _ in range(50)]
    seq_b = [choose_direction(m, (6, 8), DOWN, (0, 0), True, b) for _ in range(50)]
    assert seq_a == seq_b
    assert UP not in seq_a  # never reverses
    assert set(seq_a) <= {DOWN, LEFT, RIGHT}


def test_ghosts_reverse_on_mode_change():
    g = playing_game()
    blinky = g.by_name["blinky"]
    for _ in range(200):
        g.tick()
    d = blinky.dir
    g.mode_timer = g.schedule[0] - 1
    g.tick()
    assert g.mode == "chase" and blinky.reverse_pending
    for _ in range(20):
        g.tick()
        if not blinky.reverse_pending:
            break
    assert not blinky.reverse_pending


def test_eaten_ghost_returns_home_as_eyes():
    g = playing_game()
    place_pac(g, 6, 26, LEFT)
    blinky = g.by_name["blinky"]
    for _ in range(60):
        g.tick()
    blinky.frightened = True
    g.fright_timer = 600
    g._eat_ghost(blinky)
    assert blinky.state == "eyes" and g.score >= 200
    states = set()
    for _ in range(1500):
        g.tick()
        states.add(blinky.state)
        if blinky.state == "active" and "exiting" in states:
            break
    assert {"eyes", "entering", "exiting"} <= states
    assert blinky.state in ("exiting", "active")
    assert not blinky.frightened


def test_ghosts_slow_in_tunnel():
    g = playing_game()
    b = g.by_name["blinky"]
    b.x, b.y = 2 * 8 + 3, 17 * 8 + 3
    assert g.ghost_speed(b) == 40
    b.x = 10 * 8 + 3
    assert g.ghost_speed(b) == 75


def test_collision_same_tile_kills():
    g = playing_game()
    b = g.by_name["blinky"]
    place_pac(g, b.tile[0], b.tile[1], LEFT)
    g.pac.x = b.x
    g._collisions()
    assert g.state == "dying"


def test_collision_frightened_ghost_is_eaten_and_scores_combo():
    g = playing_game()
    g.fright_timer = 300
    for gh in g.ghosts:
        gh.frightened = True
        gh.state = "active"
    pts = []
    for gh in g.ghosts:
        before = g.score
        place_pac(g, *gh.tile, LEFT)
        g.pac.x, g.pac.y = gh.x, gh.y
        g.state = "playing"
        g._collisions()
        pts.append(g.score - before)
    assert pts == [200, 400, 800, 1600]


def test_seeded_replay_is_identical():
    def run(seed):
        g = playing_game(seed)
        import random
        r = random.Random(3)
        dirs = [UP, LEFT, DOWN, RIGHT]
        for i in range(3000):
            g.tick(r.choice(dirs) if i % 25 == 0 else None)
        return g.score, g.pac.x, g.pac.y, [(x.x, x.y, x.state) for x in g.ghosts]
    assert run(5) == run(5)
