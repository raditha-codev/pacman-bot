"""Ghost targeting and direction choice: pure functions shared by the game and the bot."""
from __future__ import annotations

from .maze import DX, DY, EXITS, NEXT, NO_UP, SCATTER_TARGETS, TX, TY, UP

BLINKY, PINKY, INKY, CLYDE = 0, 1, 2, 3
GHOST_NAMES = ("blinky", "pinky", "inky", "clyde")


def ahead(col: int, row: int, direction: int, n: int) -> tuple[int, int]:
    """The tile n ahead of Pac-Man, with the arcade overflow bug: facing up
    also shifts the result n tiles to the left."""
    if direction == UP:
        return col - n, row - n
    return col + DX[direction] * n, row + DY[direction] * n


def chase_target(ghost: int, pac_col: int, pac_row: int, pac_dir: int,
                 blinky_col: int, blinky_row: int, ghost_col: int, ghost_row: int) -> tuple[int, int]:
    if ghost == BLINKY:
        return pac_col, pac_row
    if ghost == PINKY:
        return ahead(pac_col, pac_row, pac_dir, 4)
    if ghost == INKY:
        ax, ay = ahead(pac_col, pac_row, pac_dir, 2)
        return 2 * ax - blinky_col, 2 * ay - blinky_row
    # Clyde: Pac-Man when 8 or more tiles away (Euclidean), otherwise his corner.
    dx, dy = ghost_col - pac_col, ghost_row - pac_row
    if dx * dx + dy * dy >= 64:
        return pac_col, pac_row
    return SCATTER_TARGETS[CLYDE]


def choose_direction(tile: int, direction: int, tx: int, ty: int, restrict_up: bool = True) -> int:
    """Direction a ghost takes at `tile`, arriving with `direction`.

    Never the reverse; the exit whose next tile is closest (straight line) to
    the target wins, ties broken up, left, down, right.
    """
    back = direction ^ 2
    best, best_d = -1, 1 << 30
    no_up = restrict_up and NO_UP[tile]
    nxt = NEXT[tile]
    for d in EXITS[tile]:          # already in up, left, down, right order
        if d == back or (no_up and d == UP):
            continue
        n = nxt[d]
        ex, ey = TX[n] - tx, TY[n] - ty
        dist = ex * ex + ey * ey
        if dist < best_d:
            best, best_d = d, dist
    return back if best < 0 else best


def random_direction(tile: int, direction: int, rnd: int) -> int:
    """Frightened choice: try the random direction, then rotate clockwise
    until one is neither a wall nor a reversal."""
    back = direction ^ 2
    exits = EXITS[tile]
    d = rnd & 3
    for _ in range(4):
        if d != back and d in exits:
            return d
        d = (d + 3) & 3            # up -> right -> down -> left
    return back
