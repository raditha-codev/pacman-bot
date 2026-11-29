from .actors import PacMan, PixelClock
from .constants import SPEED_DENOMINATOR, TILE_SIZE, Direction, LevelRules, Mode
from .ghosts import Ghost, GhostKind, GhostStatus, choose_direction
from .house import DOOR_ENTRANCE, move_inside
from .maze import ARCADE_MAZE, Pixel, Tile, neighbor, pixel_tile, tile_center
from .view import GameView


_LOOKAHEAD_TICKS = 40


def turn_pivot(position: Pixel, heading: Direction) -> Tile | None:
    x, y = position
    if heading.value[0]:
        return ((x - 1) // TILE_SIZE, y // TILE_SIZE) if y % TILE_SIZE == TILE_SIZE // 2 else None
    return (x // TILE_SIZE, (y - 1) // TILE_SIZE) if x % TILE_SIZE == TILE_SIZE // 2 else None


def collision_risk(
    view: GameView, route: tuple[Tile, ...], rules: LevelRules, distances: dict[Tile, int],
    *, mode: Mode | None = None, switch_in: int | None = None,
) -> float:
    """Estimate collision risk by moving independent actors from visible poses."""
    pacman = PacMan(view.pacman_position, view.pacman_direction)
    pac_clock = PixelClock(SPEED_DENOMINATOR // 2)
    red = next(ghost for ghost in view.ghosts if ghost.kind is GhostKind.BLINKY)
    blinky = Ghost(red.kind, red.position, red.direction)
    if mode is None:
        mode = Mode.CHASE if view.mode is Mode.FRIGHTENED else view.mode
    mode_ticks = None if switch_in is None else switch_in - view.frightened_ticks
    fright = view.frightened_ticks
    dots = len(view.pellets) + len(view.energizers)
    first, second = rules.elroy_dots
    elroy = 2 if dots <= second else 1 if dots <= first else 0
    ghosts = []
    for visible in view.ghosts:
        if visible.status is GhostStatus.ROAMING:
            distance = distances.get(visible.tile, 99)
        elif visible.status is GhostStatus.EXITING:
            distance = distances.get(pixel_tile(DOOR_ENTRANCE), 99)
        else:
            continue
        if distance > 13:
            continue
        if visible.frightened and fright >= _LOOKAHEAD_TICKS:
            continue
        ghost = Ghost(visible.kind, visible.position, visible.direction, visible.status, visible.frightened)
        if visible.kind is GhostKind.BLINKY:
            blinky = ghost
        ghosts.append(ghost)
    if not ghosts:
        return 0

    def choose(ghost: Ghost, tile: Tile, heading: Direction) -> Direction | None:
        return choose_direction(
            ARCADE_MAZE, tile, heading, ghost.target(pacman, blinky, mode, elroy),
            restrict_up=not ghost.frightened,
        )

    for ghost in ghosts:
        if ghost.status is not GhostStatus.ROAMING:
            continue
        tile = ghost.tile
        x, y = ghost.position
        cx, cy = tile_center(tile)
        dx, dy = ghost.direction.value
        if (x - cx) * dx + (y - cy) * dy <= 0:
            ghost.turn_at_center = choose(ghost, tile, ghost.direction)
        heading = ghost.turn_at_center or ghost.direction
        upcoming = neighbor(tile, heading)
        if ARCADE_MAZE.walkable(upcoming):
            ghost.next_direction = choose(ghost, upcoming, heading)

    cursor = 0
    eaten: set[Tile] = set()
    for tick in range(_LOOKAHEAD_TICKS):
        if fright:
            fright -= 1
            if not fright:
                for ghost in ghosts:
                    ghost.frightened = False
        elif mode_ticks is not None:
            mode_ticks -= 1
            if not mode_ticks:
                mode = Mode.CHASE if mode is Mode.SCATTER else Mode.SCATTER
                mode_ticks = None
                for ghost in ghosts:
                    ghost.signal_reversal()
        if cursor + 1 < len(route) and turn_pivot(pacman.position, pacman.direction) == route[cursor]:
            heading = next(heading for heading in Direction if neighbor(route[cursor], heading) == route[cursor + 1])
            pacman.queue_intent(heading)
            cursor += 1
        if pacman.pause_ticks:
            pacman.pause_ticks -= 1
        else:
            speed = (rules.speeds.pacman_frightened if fright else None) or rules.speeds.pacman
            for _ in range(pac_clock.advance(speed)):
                if not pacman.move_pixel(ARCADE_MAZE):
                    break
                tile = pacman.tile
                if tile in eaten:
                    continue
                if tile in view.energizers:
                    eaten.add(tile)
                    pacman.pause_ticks = 3
                    fright = rules.frightened_ticks
                    for ghost in ghosts:
                        ghost.frightened = bool(fright)
                        ghost.signal_reversal()
                    break
                if tile in view.pellets:
                    eaten.add(tile)
                    pacman.pause_ticks = 1
                    break
        for ghost in ghosts:
            for _ in range(ghost.clock.advance(ghost.speed(rules, elroy))):
                if ghost.status is GhostStatus.EXITING:
                    move_inside(ghost)
                elif not ghost.move_roaming(ARCADE_MAZE, lambda tile, heading: choose(ghost, tile, heading)):
                    break
            if ghost.status is GhostStatus.ROAMING and not ghost.frightened and ghost.tile == pacman.tile:
                return 12 + 150 * (1 - tick / _LOOKAHEAD_TICKS) ** 2
    return 0
