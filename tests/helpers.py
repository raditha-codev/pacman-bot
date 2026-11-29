from pacman.game import Game, PLAYING


def playing_game(seed=0, level=1):
    g = Game(seed=seed)
    g.start_game()
    if level != 1:
        g.level = level
        g._setup_level()
    g.state = PLAYING
    return g


def place_pac(g, tx, ty, d, ox=3, oy=3):
    g.pac.x, g.pac.y, g.pac.dir = tx * 8 + ox, ty * 8 + oy, d
    g.pac.want = None


def freeze_ghosts(g):
    """Park every ghost in its house slot so it cannot interfere."""
    for gh in g.ghosts:
        gh.state = "house"
        gh.x, gh.y = gh.home_x, 139
    g.global_active = True
    g.global_counter = 1000  # never equals a release value
    g.no_dot_timer = -10 ** 9
