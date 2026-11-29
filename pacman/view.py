from dataclasses import dataclass

from .constants import Direction, Mode
from .game import Game, Phase
from .ghosts import GhostKind, GhostStatus
from .maze import FRUIT_POSITION, Pixel, Tile, pixel_tile


@dataclass(frozen=True, slots=True)
class GhostView:
    kind: GhostKind
    position: Pixel
    direction: Direction
    status: GhostStatus
    frightened: bool
    flashing: bool

    @property
    def tile(self) -> Tile:
        return pixel_tile(self.position)


@dataclass(frozen=True, slots=True)
class GameView:
    pacman_position: Pixel
    pacman_direction: Direction
    ghosts: tuple[GhostView, ...]
    pellets: frozenset[Tile]
    energizers: frozenset[Tile]
    fruit: Pixel | None
    level: int
    phase: Phase
    mode: Mode
    frightened_ticks: int
    ghost_pause: bool


def observe(game: Game) -> GameView:
    flash_white = game.mode_controller.flash_white
    return GameView(
        game.pacman.position,
        game.pacman.direction,
        tuple(
            GhostView(
                ghost.kind, ghost.position, ghost.direction, ghost.status,
                ghost.frightened, ghost.frightened and flash_white,
            )
            for ghost in game.ghosts.values()
        ),
        frozenset(game.pellets),
        frozenset(game.energizers),
        FRUIT_POSITION if game.fruit_ticks else None,
        game.level,
        game.phase,
        game.mode,
        game.mode_controller.frightened_remaining,
        bool(game.freeze_ticks),
    )
