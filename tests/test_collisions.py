from helpers import clear_pellets, park_ghosts, place_ghost, place_pac, playing, run
from pacman import game as G
from pacman.ai import BLINKY, PINKY
from pacman.maze import DOWN, LEFT, RIGHT, UP


def test_sharing_a_tile_kills_pacman():
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g)
    place_pac(g, 1, 8, LEFT)             # standing against the wall
    place_ghost(g, BLINKY, 4, 8, LEFT)
    run(g, 30)
    assert g.state == G.DYING and g.deaths == 1


def test_adjacent_tiles_do_not_collide():
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g)
    p = place_pac(g, 8, 8, LEFT)
    gh = place_ghost(g, BLINKY, 9, 8, LEFT)
    g.tick()
    assert g.state == G.PLAY and p.tile != gh.tile


def test_frightened_ghost_is_eaten_and_game_pauses():
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g)
    p = place_pac(g, 8, 8, RIGHT)
    gh = place_ghost(g, BLINKY, 10, 8, LEFT, frightened=True)
    g.fright_left = 600
    run(g, 10)
    assert gh.state == G.EYES and g.score == 200 and g.state == G.PLAY
    assert g.eat_pause > 0
    x, f = p.px, g.fright_left
    run(g, 20)
    assert p.px == x and g.fright_left == f           # frozen during the score display


def test_eyes_are_harmless():
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g)
    place_pac(g, 8, 8, RIGHT)
    gh = place_ghost(g, BLINKY, 8, 8, RIGHT)
    gh.state = G.EYES
    run(g, 5)
    assert g.state == G.PLAY


def test_pass_through_bug_when_tiles_swap_in_one_tick():
    # Pac-Man and a ghost that swap tiles in the same tick never share a tile.
    g = playing()
    park_ghosts(g, BLINKY)
    clear_pellets(g)
    p = place_pac(g, 8, 8, RIGHT)
    gh = place_ghost(g, BLINKY, 9, 8, LEFT)
    p.px = 8 * 8 + 7          # last pixel of tile 8
    gh.px = 9 * 8             # first pixel of tile 9
    gh.acc = 15               # guarantees the ghost steps this tick
    g.tick()
    assert p.tile == gh.tile + 1 and g.state == G.PLAY
    run(g, 10)
    assert g.state == G.PLAY and p.px > gh.px


def test_ghosts_in_the_house_do_not_collide():
    g = playing()
    place_pac(g, 13, 14, LEFT)
    g.ghosts[BLINKY].state = G.HOUSE
    assert all(gh.tile != g.pac.tile for gh in g.ghosts[1:])
