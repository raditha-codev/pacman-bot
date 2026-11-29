from pacman import tables
from pacman.maze import LEFT, RIGHT, FRUIT_TILE
from tests.helpers import playing_game, place_pac


def eat_n(g, n):
    for _ in range(n):
        t = next(iter(g.maze.dots))
        g._eat(t)
        g._update_house()


def test_personal_dot_counters_level1():
    g = playing_game()
    g._update_house()
    pinky, inky, clyde = (g.by_name[n] for n in ("pinky", "inky", "clyde"))
    assert pinky.state == "exiting"          # limit 0
    eat_n(g, 29)
    assert inky.state == "house" and inky.dot_counter == 29
    eat_n(g, 1)
    assert inky.state == "exiting"
    assert clyde.dot_counter == 0
    eat_n(g, 59)
    assert clyde.state == "house"
    eat_n(g, 1)
    assert clyde.state == "exiting"


def test_dot_limits_by_level():
    assert tables.dot_limits(1) == {"pinky": 0, "inky": 30, "clyde": 60}
    assert tables.dot_limits(2) == {"pinky": 0, "inky": 0, "clyde": 50}
    assert tables.dot_limits(3) == {"pinky": 0, "inky": 0, "clyde": 0}


def test_global_counter_after_death():
    g = playing_game()
    g.global_active, g.global_counter = True, 0
    for gh in g.ghosts[1:]:
        gh.reset()
    g.no_dot_timer = -10 ** 6
    eat_n(g, 6)
    assert g.by_name["pinky"].state == "house"
    eat_n(g, 1)
    assert g.by_name["pinky"].state == "exiting"
    eat_n(g, 10)
    assert g.by_name["inky"].state == "exiting"
    eat_n(g, 15)
    assert not g.global_active and g.global_counter == 0  # Clyde was inside at 32
    assert g.by_name["clyde"].state == "house"


def test_house_timer_forces_ghost_out():
    g = playing_game()
    g._update_house()  # pinky leaves
    inky = g.by_name["inky"]
    for _ in range(tables.house_timer_limit(1) - 2):
        g._update_house()
    assert inky.state == "house"
    g._update_house()
    assert inky.state == "exiting"
    assert tables.house_timer_limit(5) == 180


def test_point_values():
    g = playing_game()
    t = next(iter(g.maze.dots))
    g._eat(t)
    assert g.score == 10
    e = next(iter(g.maze.energizers))
    g._eat(e)
    assert g.score == 60
    assert tables.GHOST_POINTS == (200, 400, 800, 1600)


def test_extra_life_at_10000_once():
    g = playing_game()
    lives = g.lives
    g._add_score(9990)
    assert g.lives == lives
    g._add_score(10)
    assert g.lives == lives + 1
    g._add_score(10000)
    assert g.lives == lives + 1
    assert g.high_score == 20000


def test_fruit_sequence():
    seq = [tables.fruit_for_level(i) for i in range(1, 15)]
    assert seq[:13] == [("cherry", 100), ("strawberry", 300), ("peach", 500), ("peach", 500),
                        ("apple", 700), ("apple", 700), ("grapes", 1000), ("grapes", 1000),
                        ("galaxian", 2000), ("galaxian", 2000), ("bell", 3000), ("bell", 3000),
                        ("key", 5000)]
    assert tables.fruit_for_level(99) == ("key", 5000)


def test_fruit_appears_at_70_and_170_dots_for_9_to_10_seconds():
    g = playing_game()
    eat_n(g, 69)
    assert g.fruit is None
    eat_n(g, 1)
    assert g.fruit and g.fruit["symbol"] == "cherry"
    assert 540 <= g.fruit["timer"] <= 600
    g.fruit = None
    eat_n(g, 99)
    assert g.fruit is None
    eat_n(g, 1)
    assert g.fruit is not None


def test_eating_fruit_scores():
    g = playing_game()
    for gh in g.ghosts:
        gh.state, gh.x, gh.y = "house", gh.home_x, 139
    g.global_active, g.global_counter, g.no_dot_timer = True, 999, -10 ** 6
    eat_n(g, 70)
    s = g.score
    place_pac(g, FRUIT_TILE[0] + 1, FRUIT_TILE[1], LEFT)
    for _ in range(20):
        g.tick()
    assert g.score == s + 100 and g.fruit is None


def test_level_clear_advances_level():
    g = playing_game()
    g.maze.dots = set()
    g.maze.energizers = {(1, 6)}
    g._eat((1, 6))
    assert g.state == "level_clear"
    for _ in range(400):
        g.tick()
    assert g.level == 2 and g.maze.dots_left() >= 230


def test_death_and_game_over():
    g = playing_game()
    lives = g.lives
    b = g.by_name["blinky"]
    g.pac.x, g.pac.y = b.x, b.y
    g._collisions()
    for _ in range(200):
        g.tick()
    assert g.lives == lives - 1 and g.global_active and g.elroy_suspended
    g.lives = 1
    g.state = "playing"
    b = g.by_name["blinky"]
    g.pac.x, g.pac.y = b.x, b.y
    g._collisions()
    for _ in range(200):
        g.tick()
    assert g.state == "game_over"


def test_bot_does_not_mutate_game():
    from pacman.bot import Bot
    g = playing_game()
    bot = Bot()
    for _ in range(300):
        obs = g.observe()
        before = (g.pac.x, g.pac.y, g.score, tuple((x.x, x.y) for x in g.ghosts))
        bot.decide(obs)
        assert before == (g.pac.x, g.pac.y, g.score, tuple((x.x, x.y) for x in g.ghosts))
        g.tick(bot.decide(obs))
