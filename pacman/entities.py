"""Pac-Man and Ghost entities with arcade-faithful movement and targeting."""

from __future__ import annotations

import random

from pacman.constants import (
    BASE_SPEED_PX_PER_TICK,
    BLINKY_START_PX,
    CLOCKWISE_DIRS,
    CLYDE_START_PX,
    EYES_DOOR_TARGET_TILE,
    GHOST_TIE_BREAK_ORDER,
    HOUSE_BOUNCE_MAX_Y,
    HOUSE_BOUNCE_MIN_Y,
    HOUSE_CENTER_X,
    HOUSE_CENTER_Y,
    HOUSE_EXIT_Y,
    INKY_START_PX,
    LOGICAL_WIDTH,
    PACMAN_START_PX,
    PINKY_START_PX,
    SCATTER_TARGETS,
    TUNNEL_ROW,
    Direction,
    GhostMode,
    GhostName,
    HouseState,
)
from pacman.maze import Maze, px_to_tile, tile_center_px, wrap_col


def compute_ghost_target(
    name: GhostName,
    mode: GhostMode,
    pac_tile: tuple[int, int],
    pac_dir: Direction,
    blinky_tile: tuple[int, int],
    self_tile: tuple[int, int],
    elroy_active: bool = False,
) -> tuple[int, int]:
    """Compute a ghost's target tile in screen coordinates per The Pac-Man Dossier."""
    if mode is GhostMode.EATEN:
        return EYES_DOOR_TARGET_TILE

    if mode is GhostMode.SCATTER:
        if name is GhostName.BLINKY and elroy_active:
            return pac_tile
        return SCATTER_TARGETS[name]

    # Chase mode
    px, py = pac_tile
    if name is GhostName.BLINKY:
        return (px, py)

    if name is GhostName.PINKY:
        if pac_dir is Direction.UP:
            # Original arcade Z80 overflow bug: 4 up AND 4 left
            return (px - 4, py - 4)
        return (px + 4 * pac_dir.dx, py + 4 * pac_dir.dy)

    if name is GhostName.INKY:
        if pac_dir is Direction.UP:
            # Same overflow bug: 2 up AND 2 left
            pivot_x, pivot_y = px - 2, py - 2
        else:
            pivot_x = px + 2 * pac_dir.dx
            pivot_y = py + 2 * pac_dir.dy
        bx, by = blinky_tile
        return (2 * pivot_x - bx, 2 * pivot_y - by)

    if name is GhostName.CLYDE:
        dx = self_tile[0] - px
        dy = self_tile[1] - py
        # Euclidean distance >= 8 tiles -> chase Pac-Man; < 8 tiles -> scatter corner
        if dx * dx + dy * dy >= 64:
            return (px, py)
        return SCATTER_TARGETS[GhostName.CLYDE]

    return SCATTER_TARGETS[name]


class PacMan:
    """Pac-Man actor with arcade cornering, turn buffering, and dot-eat pauses."""

    def __init__(self) -> None:
        self.x: float = PACMAN_START_PX[0]
        self.y: float = PACMAN_START_PX[1]
        self.direction: Direction = Direction.LEFT
        self.queued_dir: Direction = Direction.NONE
        self.eat_pause_ticks: int = 0
        self.move_accum: float = 0.0
        self.moving: bool = False
        self.anim_tick: int = 0

    def reset(self) -> None:
        self.x, self.y = PACMAN_START_PX
        self.direction = Direction.LEFT
        self.queued_dir = Direction.NONE
        self.eat_pause_ticks = 0
        self.move_accum = 0.0
        self.moving = False
        self.anim_tick = 0

    @property
    def tile(self) -> tuple[int, int]:
        col, row = px_to_tile(self.x, self.y)
        return (wrap_col(col), row)

    def set_input(self, direction: Direction) -> None:
        if direction is not Direction.NONE:
            self.queued_dir = direction

    def update(self, maze: Maze, speed_ratio: float) -> None:
        """Advance Pac-Man by one 60 Hz logic tick."""
        if self.eat_pause_ticks > 0:
            self.eat_pause_ticks -= 1
            return

        self.move_accum += speed_ratio * BASE_SPEED_PX_PER_TICK
        moved = False

        while self.move_accum >= 1.0:
            self.move_accum -= 1.0
            if self._step_pixel(maze):
                moved = True

        self.moving = moved
        if moved:
            self.anim_tick += 1

    def _step_pixel(self, maze: Maze) -> bool:
        """Move Pac-Man by 1 pixel with arcade pre-turn / post-turn cornering."""
        col, row = px_to_tile(self.x, self.y)
        col = wrap_col(col)
        cx, cy = tile_center_px(col, row)

        # Evaluate queued direction for reversal or cornering turn
        if self.queued_dir is not Direction.NONE and self.queued_dir is not self.direction:
            if self.queued_dir is self.direction.opposite():
                self.direction = self.queued_dir
            elif self.queued_dir.is_perpendicular(self.direction):
                nc = col + self.queued_dir.dx
                nr = row + self.queued_dir.dy
                if maze.is_walkable_for_pacman(nc, nr):
                    self.direction = self.queued_dir

        if self.direction is Direction.NONE:
            return False

        old_x, old_y = self.x, self.y

        if self.direction in (Direction.LEFT, Direction.RIGHT):
            # Cornering diagonal alignment toward corridor vertical centerline
            if self.y < cy:
                self.y = min(cy, self.y + 1.0)
            elif self.y > cy:
                self.y = max(cy, self.y - 1.0)

            ahead_walkable = maze.is_walkable_for_pacman(col + self.direction.dx, row)
            if ahead_walkable:
                self.x += self.direction.dx
            else:
                # Advance up to tile center, never past it into a wall
                if self.direction is Direction.RIGHT and self.x < cx:
                    self.x = min(cx, self.x + 1.0)
                elif self.direction is Direction.LEFT and self.x > cx:
                    self.x = max(cx, self.x - 1.0)
        else:
            # Cornering diagonal alignment toward corridor horizontal centerline
            if self.x < cx:
                self.x = min(cx, self.x + 1.0)
            elif self.x > cx:
                self.x = max(cx, self.x - 1.0)

            ahead_walkable = maze.is_walkable_for_pacman(col, row + self.direction.dy)
            if ahead_walkable:
                self.y += self.direction.dy
            else:
                if self.direction is Direction.DOWN and self.y < cy:
                    self.y = min(cy, self.y + 1.0)
                elif self.direction is Direction.UP and self.y > cy:
                    self.y = max(cy, self.y - 1.0)

        # Horizontal tunnel wrap-around
        if self.x < 0.0:
            self.x += LOGICAL_WIDTH
        elif self.x >= LOGICAL_WIDTH:
            self.x -= LOGICAL_WIDTH

        return (self.x != old_x) or (self.y != old_y)


_GHOST_START_POS: dict[GhostName, tuple[float, float]] = {
    GhostName.BLINKY: BLINKY_START_PX,
    GhostName.PINKY: PINKY_START_PX,
    GhostName.INKY: INKY_START_PX,
    GhostName.CLYDE: CLYDE_START_PX,
}

_GHOST_HOME_X: dict[GhostName, float] = {
    GhostName.BLINKY: HOUSE_CENTER_X,
    GhostName.PINKY: HOUSE_CENTER_X,
    GhostName.INKY: INKY_START_PX[0],
    GhostName.CLYDE: CLYDE_START_PX[0],
}


class Ghost:
    """Arcade ghost actor implementing scatter, chase, frightened, eaten, and house states."""

    def __init__(self, name: GhostName) -> None:
        self.name: GhostName = name
        self.x: float = 0.0
        self.y: float = 0.0
        self.direction: Direction = Direction.LEFT
        self.mode: GhostMode = GhostMode.SCATTER
        self.house_state: HouseState = HouseState.OUTSIDE
        self.pending_reverse: bool = False
        self.frightened: bool = False
        self.move_accum: float = 0.0
        self.anim_tick: int = 0
        self.last_target: tuple[int, int] = SCATTER_TARGETS[name]
        self.reset()

    def reset(self) -> None:
        self.x, self.y = _GHOST_START_POS[self.name]
        self.mode = GhostMode.SCATTER
        self.pending_reverse = False
        self.frightened = False
        self.move_accum = 0.0
        self.anim_tick = 0
        self.last_target = SCATTER_TARGETS[self.name]
        if self.name is GhostName.BLINKY:
            self.house_state = HouseState.OUTSIDE
            self.direction = Direction.LEFT
        else:
            self.house_state = HouseState.IN_HOUSE
            self.direction = Direction.DOWN if self.name is GhostName.PINKY else Direction.UP

    @property
    def tile(self) -> tuple[int, int]:
        col, row = px_to_tile(self.x, self.y)
        return (wrap_col(col), row)

    @property
    def home_x(self) -> float:
        return _GHOST_HOME_X[self.name]

    def trigger_reversal(self) -> None:
        """Schedule a forced direction reversal (applied at next tile center or house exit)."""
        if self.mode is not GhostMode.EATEN:
            self.pending_reverse = True

    def start_exit_house(self) -> None:
        if self.house_state is HouseState.IN_HOUSE:
            self.house_state = HouseState.EXITING

    def choose_direction_at_tile(
        self,
        tile: tuple[int, int],
        current_dir: Direction,
        maze: Maze,
        target: tuple[int, int],
        rng: random.Random,
    ) -> Direction:
        """Choose the exit direction at `tile` using exact arcade rules."""
        tcol, trow = tile
        reverse_dir = current_dir.opposite()
        candidates: list[Direction] = []

        for d in GHOST_TIE_BREAK_ORDER:
            if d is reverse_dir:
                continue
            if (
                self.mode in (GhostMode.SCATTER, GhostMode.CHASE)
                and d is Direction.UP
                and maze.is_restricted_up(tcol, trow)
            ):
                continue
            nc = tcol + d.dx
            nr = trow + d.dy
            if maze.is_walkable_for_ghost(nc, nr, allow_door=False):
                candidates.append(d)

        if not candidates:
            # Dead-end fallback (should not occur in the standard Pac-Man maze)
            if maze.is_walkable_for_ghost(tcol + reverse_dir.dx, trow + reverse_dir.dy):
                return reverse_dir
            return current_dir

        if self.mode is GhostMode.FRIGHTENED:
            start_idx = rng.randrange(4)
            for offset in range(4):
                cand = CLOCKWISE_DIRS[(start_idx + offset) % 4]
                if cand in candidates:
                    return cand
            return candidates[0]

        tx, ty = target
        best_dir = candidates[0]
        best_dist_sq: int | None = None
        for d in candidates:  # Already in UP, LEFT, DOWN, RIGHT tie-break order
            nx = tcol + d.dx
            ny = trow + d.dy
            dist_sq = (nx - tx) * (nx - tx) + (ny - ty) * (ny - ty)
            if best_dist_sq is None or dist_sq < best_dist_sq:
                best_dist_sq = dist_sq
                best_dir = d
        return best_dir

    def update(
        self,
        maze: Maze,
        speed_ratio: float,
        global_wave_mode: GhostMode,
        pac_tile: tuple[int, int],
        pac_dir: Direction,
        blinky_tile: tuple[int, int],
        rng: random.Random,
        elroy_active: bool = False,
    ) -> bool:
        """Advance ghost by one 60 Hz tick. Returns True if ghost finished reviving in house."""
        self.anim_tick += 1
        self.move_accum += speed_ratio * BASE_SPEED_PX_PER_TICK
        revived = False

        while self.move_accum >= 1.0:
            self.move_accum -= 1.0
            if self.house_state is HouseState.IN_HOUSE:
                self._step_in_house()
            elif self.house_state is HouseState.EXITING:
                self._step_exiting(global_wave_mode)
            elif self.house_state is HouseState.ENTERING:
                if self._step_entering(global_wave_mode):
                    revived = True
            else:
                self._step_outside(
                    maze=maze,
                    pac_tile=pac_tile,
                    pac_dir=pac_dir,
                    blinky_tile=blinky_tile,
                    rng=rng,
                    elroy_active=elroy_active,
                )

        return revived

    def _step_in_house(self) -> None:
        if self.direction is Direction.UP:
            self.y -= 1.0
            if self.y <= HOUSE_BOUNCE_MIN_Y:
                self.y = HOUSE_BOUNCE_MIN_Y
                self.direction = Direction.DOWN
        else:
            self.y += 1.0
            if self.y >= HOUSE_BOUNCE_MAX_Y:
                self.y = HOUSE_BOUNCE_MAX_Y
                self.direction = Direction.UP

    def _step_exiting(self, global_wave_mode: GhostMode) -> None:
        if self.x < HOUSE_CENTER_X:
            self.x = min(HOUSE_CENTER_X, self.x + 1.0)
            self.direction = Direction.RIGHT
        elif self.x > HOUSE_CENTER_X:
            self.x = max(HOUSE_CENTER_X, self.x - 1.0)
            self.direction = Direction.LEFT
        elif self.y > HOUSE_EXIT_Y:
            self.y = max(HOUSE_EXIT_Y, self.y - 1.0)
            self.direction = Direction.UP

        if self.x == HOUSE_CENTER_X and self.y == HOUSE_EXIT_Y:
            self.house_state = HouseState.OUTSIDE
            # Ghosts normally exit LEFT; if a mode change occurred while inside, exit RIGHT
            if self.pending_reverse:
                self.direction = Direction.RIGHT
                self.pending_reverse = False
            else:
                self.direction = Direction.LEFT
            if self.mode is not GhostMode.FRIGHTENED:
                self.mode = global_wave_mode

    def _step_entering(self, global_wave_mode: GhostMode) -> bool:
        if self.y < HOUSE_CENTER_Y:
            self.y = min(HOUSE_CENTER_Y, self.y + 1.0)
            self.direction = Direction.DOWN
            return False

        target_x = self.home_x
        if self.x < target_x:
            self.x = min(target_x, self.x + 1.0)
            self.direction = Direction.RIGHT
            return False
        if self.x > target_x:
            self.x = max(target_x, self.x - 1.0)
            self.direction = Direction.LEFT
            return False

        # Reached home spot inside the ghost house: revive
        self.mode = global_wave_mode
        self.frightened = False
        self.pending_reverse = False
        if self.name is GhostName.BLINKY:
            self.house_state = HouseState.EXITING
            self.direction = Direction.UP
        else:
            self.house_state = HouseState.IN_HOUSE
            self.direction = Direction.UP
        return True

    def _step_outside(
        self,
        maze: Maze,
        pac_tile: tuple[int, int],
        pac_dir: Direction,
        blinky_tile: tuple[int, int],
        rng: random.Random,
        elroy_active: bool,
    ) -> None:
        # Eaten eyes enter the ghost house as soon as they pass over the door center
        if self.mode is GhostMode.EATEN and self.x == HOUSE_CENTER_X and self.y == HOUSE_EXIT_Y:
            self.house_state = HouseState.ENTERING
            self.direction = Direction.DOWN
            return

        col, row = px_to_tile(self.x, self.y)
        col = wrap_col(col)
        cx, cy = tile_center_px(col, row)

        if self.x == cx and self.y == cy:
            if self.pending_reverse and self.mode is not GhostMode.EATEN:
                rev = self.direction.opposite()
                self.pending_reverse = False
                if maze.is_walkable_for_ghost(col + rev.dx, row + rev.dy, allow_door=False):
                    self.direction = rev
                else:
                    target = compute_ghost_target(
                        self.name, self.mode, pac_tile, pac_dir, blinky_tile, (col, row), elroy_active
                    )
                    self.last_target = target
                    self.direction = self.choose_direction_at_tile(
                        (col, row), self.direction, maze, target, rng
                    )
            else:
                target = compute_ghost_target(
                    self.name, self.mode, pac_tile, pac_dir, blinky_tile, (col, row), elroy_active
                )
                self.last_target = target
                self.direction = self.choose_direction_at_tile(
                    (col, row), self.direction, maze, target, rng
                )

        self.x += self.direction.dx
        self.y += self.direction.dy

        if self.x < 0.0:
            self.x += LOGICAL_WIDTH
        elif self.x >= LOGICAL_WIDTH:
            self.x -= LOGICAL_WIDTH
