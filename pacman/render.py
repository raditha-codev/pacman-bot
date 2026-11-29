from math import cos, pi, radians, sin

import pygame

from .constants import SCREEN_HEIGHT, SCREEN_WIDTH, TILE_SIZE, Direction, level_rules
from .game import DEATH_TICKS, Game, Phase
from .ghosts import GhostKind, GhostStatus
from .maze import ARCADE_MAZE, FRUIT_POSITION, Maze, Pixel, tile_center


BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
YELLOW = (255, 240, 0)
BLUE = (38, 63, 244)
DOT_COLOR = (255, 190, 166)
PINK = (255, 170, 213)
CYAN = (68, 244, 255)
GHOST_COLORS = {
    GhostKind.BLINKY: (255, 32, 32),
    GhostKind.PINKY: PINK,
    GhostKind.INKY: CYAN,
    GhostKind.CLYDE: (255, 166, 58),
}
_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!-/.:"
_GLYPHS = (
    "0e11111f111111 1e11111e11111e 0f10101010100f 1e11111111111e "
    "1f10101e10101f 1f10101e101010 0e11101711110f 1111111f111111 "
    "0e04040404040e 0702020202120c 11121418141211 1010101010101f "
    "111b1515111111 11191513111111 0e11111111110e 1e11111e101010 "
    "0e11111115120d 1e11111e141211 0f10100e01011e 1f040404040404 "
    "1111111111110e 11111111110a04 11111115151b11 11110a040a1111 "
    "11110a04040404 1f01020408101f "
    "0e11131519110e 040c040404040e 0e11010204081f 1e01010e01011e "
    "02060a121f0202 1f10101e01011e 0e10101e11110e 1f010204080808 "
    "0e11110e11110e 0e11110f01010e "
    "04040404040004 0000001f000000 01010204081010 00000000000004 00000400000400"
).split()
_FONT = {char: bytes.fromhex(bitmap) for char, bitmap in zip(_CHARACTERS, _GLYPHS)}


def _text(surface, content, x, y, color=WHITE, *, scale=1, center=False):
    if center:
        x -= (6 * len(content) - 1) * scale // 2
    for char in content:
        for row, bits in enumerate(_FONT.get(char, ())):
            for column in range(5):
                if bits & (16 >> column):
                    surface.fill(color, (x + column * scale, y + row * scale, scale, scale))
        x += 6 * scale


def _wall_layer(maze: Maze, color) -> pygame.Surface:
    layer = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    filled = {
        (x * TILE_SIZE + dx, y * TILE_SIZE + dy)
        for x, y in maze.walls
        for dx in range(TILE_SIZE)
        for dy in range(TILE_SIZE)
    }

    def surrounded(x, y, pixels):
        return ((x - 1, y) in pixels or x == 0) and ((x + 1, y) in pixels or x == SCREEN_WIDTH - 1) and (
            (x, y - 1) in pixels and (x, y + 1) in pixels
        )

    inset = {pixel for pixel in filled if surrounded(*pixel, filled)}
    for pixel in inset:
        if not surrounded(*pixel, inset):
            layer.set_at(pixel, color)
    for tile in maze.door:
        x, y = tile_center(tile)
        layer.fill(PINK, (x - 4, y - 1, 8, 2))
    return layer


def _pacman(surface, position, heading, mouth):
    x, y = position
    angle = {
        Direction.RIGHT: 0, Direction.DOWN: pi / 2,
        Direction.LEFT: pi, Direction.UP: -pi / 2,
    }[heading]
    if not mouth:
        pygame.draw.circle(surface, YELLOW, position, 7)
        return
    gap = radians(mouth)
    points = [position]
    for index in range(25):
        theta = angle + gap + (2 * pi - 2 * gap) * index / 24
        points.append((x + round(7 * cos(theta)), y + round(7 * sin(theta))))
    pygame.draw.polygon(surface, YELLOW, points)


def _death(surface, position, elapsed):
    if elapsed < 64:
        _pacman(surface, position, Direction.UP, min(175, max(0, 4 * (elapsed - 16))))
    elif elapsed < 82:
        x, y = position
        distance = 4 + (elapsed - 64) // 3
        for index in range(8):
            angle = index * pi / 4
            start = (x + round(distance * cos(angle)), y + round(distance * sin(angle)))
            end = (x + round((distance + 3) * cos(angle)), y + round((distance + 3) * sin(angle)))
            pygame.draw.line(surface, YELLOW, start, end)


def _ghost(surface, position, heading, kind, *, feet=0, eyes_only=False, frightened=False, flash=False):
    x, y = position
    dx, dy = heading.value
    if not eyes_only:
        color = (WHITE if flash else (32, 48, 220)) if frightened else GHOST_COLORS[kind]
        pygame.draw.circle(surface, color, (x, y - 1), 7)
        pygame.draw.polygon(surface, color, [
            (x - 7, y - 1), (x + 6, y - 1), (x + 6, y + 7),
            (x + 3, y + 5 + feet), (x + 1, y + 7), (x - 2, y + 5 + feet),
            (x - 4, y + 7), (x - 6, y + 5 + feet), (x - 7, y + 7),
        ])
    if frightened and not eyes_only:
        face = (230, 30, 42) if flash else DOT_COLOR
        surface.fill(face, (x - 4, y - 2, 2, 2))
        surface.fill(face, (x + 2, y - 2, 2, 2))
        pygame.draw.lines(surface, face, False, [(x + i, y + 2 + (i % 2)) for i in range(-4, 5)])
    else:
        for eye in (-4, 2):
            pygame.draw.ellipse(surface, WHITE, (x + eye + dx, y - 4 + dy, 4, 6))
            surface.fill((39, 45, 200), (x + eye + 1 + 2 * dx, y - 2 + 2 * dy, 2, 2))


def _fruit(surface, position, name):
    x, y = position
    red = (248, 41, 48)
    green = (93, 232, 60)

    def circle(color, dx, dy, radius):
        pygame.draw.circle(surface, color, (x + dx, y + dy), radius)

    def line(color, a, b):
        pygame.draw.line(surface, color, (x + a[0], y + a[1]), (x + b[0], y + b[1]))

    def polygon(color, points):
        pygame.draw.polygon(surface, color, [(x + dx, y + dy) for dx, dy in points])

    if name == "cherry":
        line(green, (-4, 2), (0, -5))
        line(green, (0, -5), (3, 1))
        circle(red, -4, 3, 3)
        circle(red, 3, 2, 3)
        circle(WHITE, -5, 2, 1)
        circle(WHITE, 2, 1, 1)
    elif name == "strawberry":
        polygon(red, [(-6, -3), (6, -3), (5, 1), (0, 6), (-5, 1)])
        line(green, (-4, -4), (4, -4))
        line(green, (0, -4), (1, -6))
        for dx, dy in [(-3, -1), (0, 1), (3, -1), (0, 4)]:
            circle(WHITE, dx, dy, 1)
    elif name in ("peach", "apple"):
        color = (255, 175, 73) if name == "peach" else red
        circle(color, -2, 1, 4)
        circle(color, 2, 1, 4)
        circle(color, 0, 3, 4)
        line(green, (0, -2), (2, -5))
        circle(WHITE, -3, -1, 1)
    elif name == "melon":
        line(green, (0, -4), (2, -6))
        for dx, dy in [(-3, -2), (2, -2), (-4, 1), (0, 1), (3, 1), (-2, 4), (1, 4)]:
            circle(green, dx, dy, 2)
            circle((181, 252, 107), dx - 1, dy - 1, 1)
    elif name == "galaxian":
        polygon(YELLOW, [(0, -6), (2, -1), (7, 3), (5, 5), (0, 2), (-5, 5), (-7, 3), (-2, -1)])
        line(CYAN, (0, -3), (0, 5))
        circle(red, 0, -2, 1)
    elif name == "bell":
        polygon(YELLOW, [(-2, -5), (2, -5), (4, -2), (4, 2), (6, 4), (-6, 4), (-4, 2), (-4, -2)])
        line(WHITE, (-2, -3), (-2, 2))
        circle(CYAN, 0, 5, 1)
    elif name == "key":
        pygame.draw.circle(surface, CYAN, (x, y - 3), 3, 1)
        line(WHITE, (0, 0), (0, 6))
        line(CYAN, (1, 5), (3, 5))
        line(CYAN, (1, 3), (2, 3))


def _wrapped_positions(position: Pixel):
    x, y = position
    yield position
    if x < 7:
        yield x + SCREEN_WIDTH, y
    elif x >= SCREEN_WIDTH - 7:
        yield x - SCREEN_WIDTH, y


class Renderer:
    def __init__(self, maze: Maze = ARCADE_MAZE):
        self.blue_walls = _wall_layer(maze, BLUE)
        self.white_walls = _wall_layer(maze, WHITE)

    @staticmethod
    def _hud(surface, score, high_score, bot):
        _text(surface, "1UP", 34, 1, center=True)
        _text(surface, "HIGH SCORE", 112, 1, center=True)
        _text(surface, f"{score:>6}", 16, 11)
        _text(surface, f"{high_score:>6}", 94, 11)
        if bot:
            _text(surface, "BOT", 199, 3, CYAN)

    def title(self, surface: pygame.Surface, high_score: int = 0, *, bot: bool = False, tick: int = 0):
        surface.fill(BLACK)
        self._hud(surface, 0, high_score, bot)
        _text(surface, "PAC-MAN", 112, 38, YELLOW, scale=3, center=True)
        _text(surface, "CHARACTER / NICKNAME", 112, 78, center=True)
        for index, (kind, name) in enumerate(zip(GhostKind, ("SHADOW", "SPEEDY", "BASHFUL", "POKEY"))):
            y = 105 + index * 23
            _ghost(surface, (38, y), Direction.RIGHT, kind, feet=(tick // 8) % 2)
            _text(surface, name, 56, y - 4, GHOST_COLORS[kind])
            _text(surface, kind.value.upper(), 129, y - 4, GHOST_COLORS[kind])
        _pacman(surface, (86, 206), Direction.RIGHT, (8, 22, 42, 22)[tick // 4 % 4])
        for x in (103, 115, 127):
            surface.fill(DOT_COLOR, (x, 205, 2, 2))
        pygame.draw.circle(surface, DOT_COLOR, (141, 206), 3)
        _text(surface, "PRESS ENTER", 112, 229, YELLOW, center=True)
        _text(surface, "ARROWS / WASD", 112, 254, center=True)
        _text(surface, "P PAUSE  B BOT", 112, 267, (160, 160, 176), center=True)

    def draw(self, surface: pygame.Surface, game: Game, *, paused: bool = False, bot: bool = False):
        surface.blit(self.white_walls if game.maze_flash_white else self.blue_walls, (0, 0))
        self._hud(surface, game.score, game.high_score, bot)
        for pellet in game.pellets:
            x, y = tile_center(pellet)
            surface.fill(DOT_COLOR, (x - 1, y - 1, 2, 2))
        if game.ticks // 8 % 2 == 0:
            for dot in game.energizers:
                pygame.draw.circle(surface, DOT_COLOR, tile_center(dot), 3)
        if game.fruit_ticks:
            _fruit(surface, FRUIT_POSITION, game.rules.fruit.name)
        if game.fruit_award is not None:
            x, y = game.fruit_award.position
            _text(surface, str(game.fruit_award.points), x, y - 3, PINK, center=True)

        if game.phase in (Phase.READY, Phase.PLAYING):
            for ghost in game.ghosts.values():
                if game.ghost_award is not None and ghost.status is GhostStatus.EYES and ghost.position == game.ghost_award.position:
                    continue
                for position in _wrapped_positions(ghost.position):
                    _ghost(
                        surface, position, ghost.direction, ghost.kind, feet=game.ticks // 8 % 2,
                        eyes_only=ghost.status in (GhostStatus.EYES, GhostStatus.ENTERING),
                        frightened=ghost.frightened, flash=game.mode_controller.flash_white,
                    )
        if game.phase is Phase.DYING:
            _death(surface, game.pacman.position, DEATH_TICKS - game.phase_ticks)
        elif game.phase is not Phase.GAME_OVER and game.ghost_award is None:
            mouth = (0, 22, 42, 22)[game.ticks // 3 % 4] if game.phase is Phase.PLAYING else 0
            for position in _wrapped_positions(game.pacman.position):
                _pacman(surface, position, game.pacman.direction, mouth)
        if game.ghost_award is not None:
            x, y = game.ghost_award.position
            _text(surface, str(game.ghost_award.points), x, y - 3, CYAN, center=True)

        if paused or game.phase in (Phase.READY, Phase.GAME_OVER):
            label = "PAUSED" if paused else "READY!" if game.phase is Phase.READY else "GAME OVER"
            color = WHITE if paused else YELLOW if game.phase is Phase.READY else (255, 64, 58)
            if paused:
                surface.fill(BLACK, (91, 159, 42, 11))
            _text(surface, label, 112, 161, color, center=True)
        for index in range(max(0, min(5, game.lives - 1))):
            _pacman(surface, (16 + 16 * index, 279), Direction.LEFT, 34)
        for index, level in enumerate(range(game.level, max(0, game.level - 7), -1)):
            _fruit(surface, (210 - 16 * index, 279), level_rules(level).fruit.name)
