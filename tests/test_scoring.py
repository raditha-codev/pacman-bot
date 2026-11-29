from helpers import clear_pellets, park_ghosts, place_ghost, place_pac, playing, run
from pacman import game as G
from pacman import tables as T
from pacman.ai import BLINKY, CLYDE, INKY, PINKY
from pacman.maze import LEFT, RIGHT, UP, idx


def test_dot_and_energizer_points():
    g = playing()
    g._eat_pellet(idx(1, 4))
    assert g.score == 10
    g._eat_pellet(idx(1, 6))
    assert g.score == 60 and g.dots_eaten == 2 and g.dots_left == 242


def test_full_maze_is_worth_2600():
    assert 240 * T.DOT_POINTS + 4 * T.ENERGIZER_POINTS == 2600


def test_ghost_chain_200_400_800_1600():
    g = playing()
    clear_pellets(g, keep=[(26, 32)])
    place_pac(g, 1, 8, LEFT)             # standing against the wall
    for gid in (BLINKY, PINKY, INKY, CLYDE):
        place_ghost(g, gid, 1, 8, LEFT, frightened=True)
    g.fright_left = 10 ** 6
    g.release_limit = 10 ** 9
    gains, last = [], 0
    for _ in range(600):
        g.tick()
        if g.score != last:
            gains.append(g.score - last)
            last = g.score
    assert gains == [200, 400, 800, 1600]


def test_chain_resets_with_each_energizer():
    g = playing()
    g.ghost_combo = 3
    g._start_fright()
    assert g.ghost_combo == 0


def test_extra_life_at_10000_only_once():
    g = playing()
    g._add_score(9990)
    assert g.lives == 3
    g._add_score(10)
    assert g.lives == 4
    g._add_score(10000)
    assert g.lives == 4


def test_high_score_tracks_the_best_score():
    g = playing(high_score=500)
    g._add_score(300)
    assert g.high_score == 500
    g._add_score(300)
    assert g.high_score == 600


def test_fruit_sequence_and_values():
    expected = [("cherries", 100), ("strawberry", 300), ("peach", 500), ("peach", 500),
                ("apple", 700), ("apple", 700), ("grapes", 1000), ("grapes", 1000),
                ("galaxian", 2000), ("galaxian", 2000), ("bell", 3000), ("bell", 3000),
                ("key", 5000), ("key", 5000)]
    got = [(T.level_spec(l).fruit, T.level_spec(l).fruit_points) for l in range(1, 15)]
    assert got == expected
    assert T.level_spec(50).fruit == "key" and T.level_spec(50).fruit_points == 5000


def test_fruit_appears_after_70_and_170_dots_for_9_to_10_seconds():
    for seed in range(8):
        g = playing(seed=seed)
        appeared = []
        tiles = [i for i, v in enumerate(g.pellets) if v == 1]
        for n, t in enumerate(tiles[:200], start=1):
            g.fruit_left = 0
            g._eat_pellet(t)
            if g.fruit_left:
                appeared.append(n)
                assert 560 <= g.fruit_left <= 600
        assert appeared == [70, 170]


def test_fruit_expires_and_can_be_eaten():
    g = playing(seed=3)
    park_ghosts(g)
    clear_pellets(g, keep=[(26, 32)])
    g.fruit_left = 570
    place_pac(g, 1, 4, LEFT)
    run(g, 569)
    assert g.fruit_left == 1
    run(g, 1)
    assert g.fruit_left == 0 and g.score == 0
    g.fruit_left = 570
    place_pac(g, 16, 20, LEFT)
    run(g, 30)
    assert g.fruit_left == 0 and g.score == 100 and g.fruit_score_left > 0


def test_fruit_duration_depends_on_the_seed():
    def duration(seed):
        g = playing(seed=seed)
        g.dots_eaten = 69
        g._eat_pellet(idx(1, 4))
        return g.fruit_left
    assert len({duration(s) for s in range(30)}) > 5
    assert duration(7) == duration(7)


def test_level_indicator_shows_up_to_seven_fruits():
    assert T.fruit_history(1) == ["cherries"]
    assert T.fruit_history(3) == ["cherries", "strawberry", "peach"]
    assert len(T.fruit_history(12)) == 7 and T.fruit_history(12)[-1] == "bell"
