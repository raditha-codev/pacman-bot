"""All drawing.  Every sprite, the maze and the font are generated in code."""
from __future__ import annotations

import math

import pygame

from . import game as G
from . import tables as T
from .ai import BLINKY, CLYDE, INKY, PINKY
from .maze import (COLS, DOWN, DX, DY, FRUIT_POS, LAYOUT, LEFT, MAZE_TOP, RIGHT, ROWS, TX, TY,
                   UP, char_at)

W, H = COLS * 8, ROWS * 8          # 224 x 288

BLACK = (0, 0, 0)
WHITE = (222, 222, 255)
YELLOW = (255, 255, 0)
WALL = (33, 33, 255)
DOT = (255, 184, 174)
RED = (255, 0, 0)
PINK = (255, 184, 255)
CYAN = (0, 255, 255)
ORANGE = (255, 184, 81)
FRIGHT = (33, 33, 255)
GREEN = (0, 200, 0)
BROWN = (200, 120, 60)
GHOST_COLORS = (RED, PINK, CYAN, ORANGE)
GHOST_NAMES = (("SHADOW", "BLINKY"), ("SPEEDY", "PINKY"), ("BASHFUL", "INKY"), ("POKEY", "CLYDE"))

# 5x7 bitmap font, one hex byte per row (bit 4 = leftmost pixel)
_FONT = {
    "A": "0E11111F111111", "B": "1E11111E11111E", "C": "0E11101010110E", "D": "1E11111111111E",
    "E": "1F10101E10101F", "F": "1F10101E101010", "G": "0E11101711110F", "H": "1111111F111111",
    "I": "0E04040404040E", "J": "0702020202120C", "K": "11121418141211", "L": "1010101010101F",
    "M": "111B1515111111", "N": "11191513111111", "O": "0E11111111110E", "P": "1E11111E101010",
    "Q": "0E11111115120D", "R": "1E11111E141211", "S": "0F10100E01011E", "T": "1F040404040404",
    "U": "1111111111110E", "V": "11111111110A04", "W": "1111111515 1B11".replace(" ", ""),
    "X": "11110A040A1111", "Y": "11110A04040404", "Z": "1F01020408101F",
    "0": "0E11131519110E", "1": "040C040404040E", "2": "0E11010204081F", "3": "1F02040201110E",
    "4": "02060A121F0202", "5": "1F101E0101110E", "6": "0608101E11110E", "7": "1F010204080808",
    "8": "0E11110E11110E", "9": "0E11110F01020C", "!": "04040404040004", "-": "0000001F000000",
    ".": "00000000000C0C", "/": "01010204081010", '"': "0A0A0A00000000", "'": "04040800000000",
    "+": "0004041F040400", ":": "000C0C000C0C00",
}


def _is_wall(col: int, row: int) -> bool:
    if row < MAZE_TOP or row >= MAZE_TOP + len(LAYOUT):
        return False
    return char_at(col, row) in "#_"


def _maze_surface(color) -> pygame.Surface:
    """Outline the walls: shrink the wall area by 3 px (rounded) and trace its edge."""
    surf = pygame.Surface((W, H))
    surf.fill(BLACK)
    wall = [[_is_wall(c, r) for c in range(-1, COLS + 1)] for r in range(ROWS)]

    def solid(x: int, y: int) -> bool:
        if y < 0 or y >= H:
            return False
        return wall[y >> 3][(x >> 3) + 1] if -8 <= x < W + 8 else True

    brush = [(dx, dy) for dx in range(-3, 4) for dy in range(-3, 4) if dx * dx + dy * dy <= 11]
    inner = [bytearray(W + 2) for _ in range(H + 2)]
    for y in range(MAZE_TOP * 8, (MAZE_TOP + len(LAYOUT)) * 8):
        for x in range(-1, W + 1):
            if solid(x, y) and all(solid(x + dx, y + dy) for dx, dy in brush):
                inner[y + 1][x + 1] = 1
    for y in range(H):
        row = inner[y + 1]
        for x in range(W):
            if row[x + 1] and not (row[x] and row[x + 2] and inner[y][x + 1] and inner[y + 2][x + 1]):
                surf.set_at((x, y), color)
    pygame.draw.rect(surf, PINK, (13 * 8, 15 * 8 + 5, 16, 2))      # ghost-house door
    return surf


class Renderer:
    def __init__(self) -> None:
        self.surface = pygame.Surface((W, H))
        self.maze = _maze_surface(WALL)
        self.maze_white = _maze_surface(WHITE)
        self._glyphs: dict[tuple, pygame.Surface] = {}
        self.frame = 0

    # ------------------------------------------------------------------ text
    def _glyph(self, ch: str, color) -> pygame.Surface | None:
        key = (ch, color)
        g = self._glyphs.get(key)
        if g is None:
            rows = _FONT.get(ch)
            if rows is None:
                return None
            g = pygame.Surface((8, 8), pygame.SRCALPHA)
            for y in range(7):
                bits = int(rows[2 * y:2 * y + 2], 16)
                for x in range(5):
                    if bits & (16 >> x):
                        g.set_at((x + 1, y + 1), color)
            self._glyphs[key] = g
        return g

    def text(self, s: str, col: float, row: float, color=WHITE) -> None:
        x, y = int(col * 8), int(row * 8)
        for ch in s:
            g = self._glyph(ch, color)
            if g is not None:
                self.surface.blit(g, (x, y))
            x += 8

    def text_center(self, s: str, row: float, color=WHITE) -> None:
        self.text(s, (COLS - len(s)) / 2, row, color)

    # --------------------------------------------------------------- sprites
    def pacman(self, x: int, y: int, direction: int, mouth: float) -> None:
        """mouth: 0 closed .. 1 wide open; >1 is the death animation (up to 2 = gone)."""
        s = self.surface
        if mouth >= 2:
            return
        pygame.draw.circle(s, YELLOW, (x, y), 6)
        if mouth <= 0:
            return
        half = math.radians(55 * mouth if mouth <= 1 else 55 + 125 * (mouth - 1))
        base = (math.pi / 2, math.pi, -math.pi / 2, 0.0)[direction]     # up, left, down, right
        pts = [(x, y)]
        steps = 8
        for i in range(steps + 1):
            a = base - half + 2 * half * i / steps
            pts.append((x + 10 * math.cos(a), y - 10 * math.sin(a)))
        pygame.draw.polygon(s, BLACK, pts)

    def ghost(self, x: int, y: int, color, direction: int, frame: int, face: str = "eyes") -> None:
        s = self.surface
        if color is not None:
            pygame.draw.circle(s, color, (x, y - 1), 7, draw_top_left=True, draw_top_right=True)
            pygame.draw.rect(s, color, (x - 7, y - 1, 15, 6))
            if frame:
                for fx in (-7, -2, 3):
                    pygame.draw.polygon(s, color, [(fx + x, y + 5), (fx + x + 4, y + 5), (fx + x + 2, y + 7)])
                    pygame.draw.rect(s, color, (fx + x, y + 4, 5, 2))
            else:
                for fx in (-7, -4, 1, 6):
                    w = 2 if fx in (-7, 6) else 4
                    pygame.draw.rect(s, color, (fx + x, y + 4, w, 4))
        if face == "eyes":
            ox, oy = DX[direction] * 1, DY[direction] * 1
            for ex in (-3, 3):
                pygame.draw.ellipse(s, WHITE, (x + ex - 2 + ox, y - 5 + oy, 4, 5))
                pygame.draw.rect(s, WALL, (x + ex - 1 + ox * 2, y - 3 + oy * 2, 2, 2))
        else:
            c = RED if face == "white" else DOT
            for ex in (-3, 2):
                pygame.draw.rect(s, c, (x + ex, y - 3, 2, 2))
            pygame.draw.lines(s, c, False, [(x - 5, y + 3), (x - 3, y + 1), (x - 1, y + 3), (x + 1, y + 1),
                                            (x + 3, y + 3), (x + 5, y + 1)])

    def fruit(self, name: str, x: int, y: int) -> None:
        s = self.surface
        if name == "cherries":
            pygame.draw.line(s, BROWN, (x - 3, y + 1), (x + 4, y - 6))
            pygame.draw.line(s, BROWN, (x + 3, y + 2), (x + 4, y - 6))
            pygame.draw.circle(s, RED, (x - 3, y + 2), 3)
            pygame.draw.circle(s, RED, (x + 3, y + 4), 3)
            s.set_at((x - 4, y + 1), WHITE)
            s.set_at((x + 2, y + 3), WHITE)
        elif name == "strawberry":
            pygame.draw.polygon(s, RED, [(x - 5, y - 3), (x + 5, y - 3), (x + 4, y + 2), (x, y + 6), (x - 4, y + 2)])
            pygame.draw.rect(s, GREEN, (x - 3, y - 5, 7, 2))
            pygame.draw.line(s, GREEN, (x, y - 6), (x, y - 5))
            for dx, dy in ((-2, -1), (2, 0), (0, 2), (-3, 1), (3, -2), (1, 4)):
                s.set_at((x + dx, y + dy), WHITE)
        elif name == "peach":
            pygame.draw.circle(s, ORANGE, (x, y + 1), 5)
            pygame.draw.line(s, BROWN, (x, y - 4), (x + 1, y - 6))
            pygame.draw.ellipse(s, GREEN, (x + 1, y - 7, 5, 3))
        elif name == "apple":
            pygame.draw.circle(s, RED, (x - 2, y + 1), 4)
            pygame.draw.circle(s, RED, (x + 2, y + 1), 4)
            pygame.draw.line(s, BROWN, (x, y - 3), (x + 1, y - 6))
            s.set_at((x + 3, y - 1), WHITE)
        elif name == "grapes":
            for dx, dy in ((-3, -2), (0, -2), (3, -2), (-2, 1), (1, 1), (0, 4)):
                pygame.draw.circle(s, (120, 220, 60), (x + dx, y + dy), 2)
            pygame.draw.line(s, BROWN, (x, y - 4), (x + 2, y - 7))
        elif name == "galaxian":
            pygame.draw.polygon(s, YELLOW, [(x, y - 6), (x + 3, y - 1), (x + 6, y - 3), (x + 4, y + 4), (x, y + 2),
                                            (x - 4, y + 4), (x - 6, y - 3), (x - 3, y - 1)])
            pygame.draw.polygon(s, RED, [(x, y - 6), (x + 2, y - 2), (x - 2, y - 2)])
            pygame.draw.rect(s, WALL, (x - 1, y, 3, 3))
        elif name == "bell":
            pygame.draw.polygon(s, YELLOW, [(x - 2, y - 6), (x + 2, y - 6), (x + 4, y - 2), (x + 5, y + 3),
                                            (x - 5, y + 3), (x - 4, y - 2)])
            pygame.draw.rect(s, WHITE, (x - 5, y + 3, 11, 2))
            pygame.draw.rect(s, CYAN, (x - 1, y + 5, 3, 2))
        else:                                                             # key
            pygame.draw.rect(s, CYAN, (x - 3, y - 6, 7, 5), border_radius=1)
            pygame.draw.rect(s, BLACK, (x - 1, y - 5, 3, 1))
            pygame.draw.rect(s, WHITE, (x - 1, y - 1, 2, 8))
            pygame.draw.rect(s, WHITE, (x + 1, y + 2, 2, 1))
            pygame.draw.rect(s, WHITE, (x + 1, y + 5, 2, 1))

    # ------------------------------------------------------------------ HUD
    def hud(self, score: int, high: int, lives: int, level: int, label: str = "") -> None:
        if self.frame % 32 < 16:
            self.text("1UP", 3, 0)
        self.text("HIGH SCORE", 9, 0)
        self.text(f"{score:6d}" if score else "    00", 1, 1)
        if high:
            self.text(f"{high:6d}", 11, 1)
        if label:
            self.text(label, COLS - len(label) - 1, 1, CYAN)
        for i in range(min(lives, 5)):
            self.pacman(2 * 8 + 8 + i * 16, 35 * 8, LEFT, 0.6)
        for i, name in enumerate(reversed(T.fruit_history(level)) if level else ()):
            self.fruit(name, W - 3 * 8 - i * 16, 35 * 8)

    # ----------------------------------------------------------------- game
    def draw_game(self, g: G.Game, label: str = "", overlay: str = "") -> pygame.Surface:
        self.frame += 1
        s = self.surface
        st = g.state
        flashing = st == G.LEVEL_CLEAR and g.state_timer <= G.CLEAR_FLASH_TICKS
        white = flashing and (g.state_timer // 12) % 2 == 1
        s.blit(self.maze_white if white else self.maze, (0, 0))

        if not flashing:
            pellets = g.pellets
            blink = st != G.PLAY or (g.ticks // 10) % 2 == 0
            for t, v in enumerate(pellets):
                if v == 1:
                    s.fill(DOT, (TX[t] * 8 + 3, TY[t] * 8 + 3, 2, 2))
                elif v == 2 and blink:
                    pygame.draw.circle(s, DOT, (TX[t] * 8 + 4, TY[t] * 8 + 4), 4)

        self.hud(g.score, g.high_score, g.lives - (0 if st == G.READY and g.ticks < 120 else 1),
                 g.level, label)

        if g.fruit_left > 0:
            self.fruit(g.spec.fruit, FRUIT_POS[0] + 1, FRUIT_POS[1])
        elif g.fruit_score_left > 0:
            self._points(g.spec.fruit_points, FRUIT_POS[0] + 1, FRUIT_POS[1], PINK)

        if st == G.READY:
            self.text("READY!", 11, 20, YELLOW)
            if g.ticks < 120:
                self.text("PLAYER ONE", 9, 14, CYAN)
        elif st == G.GAME_OVER:
            self.text("GAME  OVER", 9, 20, RED)

        pac = g.pac
        show_ghosts = st in (G.READY, G.PLAY) or (st == G.DYING and g.state_timer > G.DEATH_TICKS - G.DEATH_FREEZE_TICKS) \
            or (st == G.LEVEL_CLEAR and not flashing)
        if st == G.READY and g.ticks < 120:
            show_ghosts = False
        if show_ghosts:
            feet = (g.ticks // 8) % 2
            for gh in g.ghosts:
                if gh is g.eaten_ghost:
                    continue
                x, y = gh.px + 1, gh.py
                if gh.state in (G.EYES, G.ENTERING):
                    self.ghost(x, y, None, gh.dir, feet)
                elif gh.frightened:
                    w = g.fright_white
                    self.ghost(x, y, WHITE if w else FRIGHT, gh.dir, feet, "white" if w else "blue")
                else:
                    self.ghost(x, y, GHOST_COLORS[gh.id], gh.dir, feet)

        x, y = pac.px + 1, pac.py
        if st == G.DYING:
            elapsed = G.DEATH_TICKS - g.state_timer - G.DEATH_FREEZE_TICKS
            if elapsed < 0:
                self.pacman(x, y, pac.dir, 0.5)
            else:
                self.pacman(x, y, UP, 1 + elapsed / G.DEATH_ANIM_TICKS)
        elif st == G.GAME_OVER or (st == G.READY and g.ticks < 120):
            pass
        elif g.eaten_ghost is not None:
            self._points(g.last_ghost_points, x, y, CYAN)
        elif st == G.READY or st == G.LEVEL_CLEAR:
            self.pacman(x, y, pac.dir, 0)
        else:
            phase = ((pac.px + pac.py) >> 1) & 3
            self.pacman(x, y, pac.dir, (0.0, 0.5, 1.0, 0.5)[phase])

        if overlay:
            pygame.draw.rect(s, BLACK, (0, 16 * 8 + 4, W, 16))
            self.text_center(overlay, 16.75, YELLOW)
        return s

    def _points(self, pts: int, x: int, y: int, color) -> None:
        txt = str(pts)
        self.text(txt, (x - 4 * len(txt)) / 8, (y - 4) / 8, color)

    # ---------------------------------------------------------------- title
    def draw_title(self, tick: int, high: int, bot: bool = False) -> pygame.Surface:
        self.frame += 1
        s = self.surface
        s.fill(BLACK)
        self.hud(0, high, 0, 0)
        self.text_center("PAC-MAN", 4, YELLOW)
        self.text('CHARACTER / NICKNAME', 6, 7)
        for i in range(4):
            start = 40 + i * 70
            if tick < start:
                break
            y = 9.5 + i * 2.5
            self.ghost(4 * 8 + 4, int(y * 8) + 4, GHOST_COLORS[i], RIGHT, (tick // 8) % 2)
            if tick >= start + 25:
                self.text("-" + GHOST_NAMES[i][0], 6, y, GHOST_COLORS[i])
            if tick >= start + 45:
                self.text('"' + GHOST_NAMES[i][1] + '"', 17, y, GHOST_COLORS[i])
        if tick >= 330:
            s.fill(DOT, (10 * 8 + 3, 21 * 8 + 3, 2, 2))
            self.text("10 PTS", 12, 21)
            if (tick // 10) % 2 == 0:
                pygame.draw.circle(s, DOT, (10 * 8 + 4, 23 * 8 + 4), 4)
            self.text("50 PTS", 12, 23)
        if tick >= 380:
            # a little chase along the bottom
            lap = (tick - 380) % 520
            if lap < 260:
                px = W + 20 - lap
                self.pacman(px, 27 * 8, LEFT, (0.0, 0.5, 1.0, 0.5)[(tick // 4) % 4])
                for i in range(4):
                    self.ghost(px + 30 + i * 17, 27 * 8, GHOST_COLORS[i], LEFT, (tick // 8) % 2)
            else:
                px = -100 + (lap - 260)
                self.pacman(px + 90, 27 * 8, RIGHT, (0.0, 0.5, 1.0, 0.5)[(tick // 4) % 4])
                for i in range(4):
                    self.ghost(px + i * 17, 27 * 8, FRIGHT, RIGHT, (tick // 8) % 2, "blue")
        if (tick // 30) % 2 == 0:
            self.text_center("PRESS ENTER TO START", 30, ORANGE)
        self.text_center("B: BOT PLAYS   P: PAUSE", 32, CYAN)
        self.text_center("ARROWS / WASD TO MOVE", 33.5, PINK)
        return s
