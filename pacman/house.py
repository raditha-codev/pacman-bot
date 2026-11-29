from .constants import Direction, HOUSE_GLOBAL_LIMITS, LevelRules
from .ghosts import Ghost, GhostKind, GhostStatus
from .maze import Pixel, tile_center


RELEASE_ORDER = (GhostKind.PINKY, GhostKind.INKY, GhostKind.CLYDE)
DOOR_ENTRANCE = (112, tile_center((13, 14))[1])
_HOUSE_X, _HOUSE_Y = 112, tile_center((13, 17))[1]
_HOME_X = {GhostKind.BLINKY: 112, GhostKind.PINKY: 112, GhostKind.INKY: 96, GhostKind.CLYDE: 128}


def initial_ghosts() -> dict[GhostKind, Ghost]:
    return {
        GhostKind.BLINKY: Ghost(GhostKind.BLINKY, DOOR_ENTRANCE, Direction.LEFT),
        **{
            kind: Ghost(kind, (_HOME_X[kind], _HOUSE_Y), heading, GhostStatus.HOUSE)
            for kind, heading in zip(RELEASE_ORDER, (Direction.UP, Direction.DOWN, Direction.UP))
        },
    }


class GhostHouse:
    def __init__(self, rules: LevelRules):
        self.rules = rules
        self.personal_dots = dict.fromkeys(RELEASE_ORDER, 0)
        self.global_dots: int | None = None
        self.ticks_without_dot = 0

    def after_death(self) -> None:
        self.global_dots = 0
        self.ticks_without_dot = 0

    def advance(self, ghosts: dict[GhostKind, Ghost], *, dot_eaten: bool) -> None:
        preferred = next(
            (kind for kind in RELEASE_ORDER if ghosts[kind].status is GhostStatus.HOUSE), None
        )
        if dot_eaten:
            self.ticks_without_dot = 0
            if self.global_dots is None:
                if preferred is not None:
                    self.personal_dots[preferred] += 1
            else:
                self.global_dots += 1
                for kind, limit in zip(RELEASE_ORDER, HOUSE_GLOBAL_LIMITS):
                    if self.global_dots != limit or ghosts[kind].status is not GhostStatus.HOUSE:
                        continue
                    if kind is GhostKind.CLYDE:
                        self.global_dots = None
                    else:
                        ghosts[kind].status = GhostStatus.EXITING
                        return
        else:
            self.ticks_without_dot += 1

        if preferred is None:
            return
        if self.global_dots is None:
            limit = self.rules.personal_dot_limits[RELEASE_ORDER.index(preferred)]
            if self.personal_dots[preferred] >= limit:
                ghosts[preferred].status = GhostStatus.EXITING
                return
        if self.ticks_without_dot >= self.rules.house_timeout_ticks:
            ghosts[preferred].status = GhostStatus.EXITING
            self.ticks_without_dot = 0


def _one_step_toward(value: int, target: int) -> int:
    return (target > value) - (target < value)


def move_inside(ghost: Ghost) -> None:
    x, y = ghost.position
    target: Pixel
    if ghost.status is GhostStatus.HOUSE:
        if y <= _HOUSE_Y - 4:
            ghost.direction = Direction.DOWN
        elif y >= _HOUSE_Y + 4:
            ghost.direction = Direction.UP
        ghost.position = (x, y + ghost.direction.value[1])
        return
    if ghost.status is GhostStatus.EXITING:
        if x == _HOUSE_X:
            target = DOOR_ENTRANCE
        elif y != _HOUSE_Y:
            target = (x, _HOUSE_Y)
        else:
            target = (_HOUSE_X, y)
    elif ghost.status is GhostStatus.ENTERING:
        target = (x, _HOUSE_Y) if y != _HOUSE_Y else (_HOME_X[ghost.kind], y)
    else:
        return

    dx, dy = _one_step_toward(x, target[0]), _one_step_toward(y, target[1])
    if dx or dy:
        ghost.direction = Direction((dx, dy))
        ghost.position = (x + dx, y + dy)

    if ghost.status is GhostStatus.EXITING and ghost.position == DOOR_ENTRANCE:
        ghost.status = GhostStatus.ROAMING
        ghost.direction = Direction.RIGHT if ghost.exit_right else Direction.LEFT
        ghost.exit_right = False
    elif ghost.status is GhostStatus.ENTERING and ghost.position == (_HOME_X[ghost.kind], _HOUSE_Y):
        ghost.status = GhostStatus.EXITING if ghost.kind is GhostKind.BLINKY else GhostStatus.HOUSE
        ghost.direction = Direction.UP
