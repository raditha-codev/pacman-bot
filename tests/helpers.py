"""Scenario helpers for the tests: build a game and put actors on exact tiles."""
from pacman import game as G
from pacman.maze import CX, CY, NEXT, idx, tile_at


def playing(seed=0, level=1, **kw):
    """A game that is past the READY screen."""
    g = G.Game(seed=seed, start_level=level, **kw)
    g.state = G.PLAY
    return g


def place_pac(g, col, row, direction, intent=None):
    p = g.pac
    p.px, p.py = col * 8 + CX, row * 8 + CY
    p.tile = tile_at(p.px, p.py)
    p.dir = direction
    p.intent = intent
    p.acc = 0
    p.pause = 0
    return p


def place_ghost(g, gid, col, row, direction, frightened=False):
    gh = g.ghosts[gid]
    gh.px, gh.py = col * 8 + CX, row * 8 + CY
    gh.tile = tile_at(gh.px, gh.py)
    gh.state = G.OUT
    gh.dir = gh.turn = direction
    gh.frightened = frightened
    gh.reverse = False
    gh.acc = 0
    gh.planned = g._choose(gh, NEXT[gh.tile][direction], direction)
    return gh


def park_ghosts(g, *keep):
    """Keep every ghost not listed in `keep` locked in the house, out of the way."""
    for gh in g.ghosts:
        if gh.id not in keep:
            gh.state = G.HOUSE
            gh.px, gh.py = 111, 140
            gh.tile = tile_at(gh.px, gh.py)
            gh.dots = -10 ** 6
    g.release_limit = 10 ** 9
    g._update_house = lambda: None      # nobody is let out


def clear_pellets(g, keep=()):
    keep = {idx(c, r) for c, r in keep}
    for i in range(len(g.pellets)):
        if g.pellets[i] and i not in keep:
            g.pellets[i] = 0


def run(g, n, intent=None):
    for _ in range(n):
        g.tick(intent)
