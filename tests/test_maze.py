from pacman import maze as M


def test_dimensions_and_pellets():
    assert (M.COLS, M.ROWS) == (28, 36)
    assert len(M.LAYOUT) == 31 and all(len(r) == 28 for r in M.LAYOUT)
    assert sum(1 for v in M.PELLET0 if v == 1) == 240
    assert sum(1 for v in M.PELLET0 if v == 2) == 4
    assert M.TOTAL_DOTS == 244


def test_energizers_in_the_four_corners():
    assert {(M.col_of(i), M.row_of(i)) for i, v in enumerate(M.PELLET0) if v == 2} == \
        {(1, 6), (26, 6), (1, 26), (26, 26)}


def test_maze_is_mirror_symmetric_and_connected():
    assert all(r == r[::-1] for r in M.LAYOUT)
    d = M.bfs_distances(M.idx(13, 26))
    assert all(d[i] < 0xFFFF for i in M.OPEN_TILES)


def test_no_dead_ends():
    assert all(len(M.EXITS[i]) >= 2 for i in M.OPEN_TILES)


def test_tunnel_wraps_and_slows_ghosts():
    left_edge, right_edge = M.idx(-2, 17), M.idx(29, 17)
    assert M.NEXT[left_edge][M.LEFT] == right_edge
    assert M.NEXT[right_edge][M.RIGHT] == left_edge
    assert M.TUNNEL[M.idx(0, 17)] and M.TUNNEL[M.idx(5, 17)] and M.TUNNEL[M.idx(22, 17)]
    assert not M.TUNNEL[M.idx(6, 17)] and not M.TUNNEL[M.idx(21, 17)]


def test_house_and_door_are_closed_to_pacman():
    for c, r in ((13, 15), (14, 15), (13, 17), (11, 17), (16, 17)):
        assert not M.OPEN[M.idx(c, r)]


def test_four_restricted_tiles():
    assert {(M.col_of(i), M.row_of(i)) for i, v in enumerate(M.NO_UP) if v} == \
        {(12, 14), (15, 14), (12, 26), (15, 26)}
    for i, v in enumerate(M.NO_UP):
        if v:
            assert M.UP in M.EXITS[i]      # the restriction matters: up is physically open
