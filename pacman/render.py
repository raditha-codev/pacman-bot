"""Code-drawn renderer.  All sprites are drawn procedurally; no ROM assets."""
from __future__ import annotations

import math

import pygame

from .constants import (
    SCREEN_W, SCREEN_H, SCREEN_PX_W, SCREEN_PX_H, MAZE_ROWS,
)
from .maze import Maze

# Palette
BLACK = (0, 0, 0)
WALL_BLUE = (40, 40, 220)
WALL_DARK = (20, 20, 140)
PELLET = (255, 255, 255)
PACMAN = (255, 255, 0)
GHOST_COLORS = {
    "blinky": (255, 40, 40),
    "pinky": (255, 180, 220),
    "inky": (40, 220, 255),
    "clyde": (255, 170, 40),
}
FRIGHT = (40, 40, 220)
FRIGHT_FLASH = (255, 255, 255)
EYES = (255, 255, 255)
PUPIL = (40, 40, 220)
FRUIT_COLORS = {
    "cherry": (220, 30, 30), "strawberry": (255, 80, 100),
    "orange": (255, 160, 30), "peach": (255, 190, 130),
    "apple": (220, 30, 30), "melon": (60, 200, 80),
    "galaxian": (200, 80, 255), "bell": (255, 220, 60),
    "key": (220, 220, 220),
}


def _font(size):
    return pygame.font.Font(None, size)


class Renderer:
    def __init__(self, scale: int = 3, headless: bool = False):
        self.scale = scale
        self.headless = headless
        self.w = SCREEN_PX_W * scale
        self.h = SCREEN_PX_H * scale
        if not headless:
            pygame.init()
            self.screen = pygame.display.set_mode((self.w, self.h))
            pygame.display.set_caption("Pac-Man")
            self.maze_surface = pygame.Surface((SCREEN_PX_W, SCREEN_PX_H))
            self._build_maze()
            self.font_big = _font(24 * scale // 3)
            self.font_small = _font(12)
        else:
            self.screen = None
            self.maze_surface = None
            self.font_big = self.font_small = None
        self.clock = pygame.time.Clock() if not headless else None

    # -- static maze ---------------------------------------------------------
    def _build_maze(self):
        """Draw the maze as blue wall outlines on black, like the arcade."""
        s = self.maze_surface
        s.fill(BLACK)
        path_chars = ".o -"
        t = 2  # wall stroke thickness in px
        for y, row in enumerate(MAZE_ROWS):
            for x, ch in enumerate(row):
                if ch not in "#|_":
                    continue
                px, py = x * 8, y * 8
                # blue stroke on each edge that faces a walkable corridor
                if y > 0 and MAZE_ROWS[y - 1][x] in path_chars:
                    pygame.draw.rect(s, WALL_BLUE, (px, py, 8, t))
                if y < SCREEN_H - 1 and MAZE_ROWS[y + 1][x] in path_chars:
                    pygame.draw.rect(s, WALL_BLUE, (px, py + 8 - t, 8, t))
                if x > 0 and MAZE_ROWS[y][x - 1] in path_chars:
                    pygame.draw.rect(s, WALL_BLUE, (px, py, t, 8))
                if x < SCREEN_W - 1 and MAZE_ROWS[y][x + 1] in path_chars:
                    pygame.draw.rect(s, WALL_BLUE, (px + 8 - t, py, t, 8))
        # Ghost-house door
        pygame.draw.rect(s, (255, 255, 255), (13 * 8, 15 * 8, 16, 8))

    def draw(self, game, frame: int):
        if self.headless:
            return
        surf = self.maze_surface.copy()
        # pellets
        m = game.maze
        blink = (frame // 20) % 2 == 0
        for y in range(SCREEN_H):
            for x in range(SCREEN_W):
                if not m.pellets[y][x]:
                    continue
                if m.energizers[y][x]:
                    if blink:
                        pygame.draw.circle(surf, PELLET, (x * 8 + 4, y * 8 + 4), 3)
                else:
                    pygame.draw.circle(surf, PELLET, (x * 8 + 4, y * 8 + 4), 1)
        # fruit
        if game.fruit is not None:
            self._draw_fruit(surf, game.fruit, frame)
        # actors
        self._draw_pacman(surf, game.pacman, frame)
        for g in game.ghosts.values():
            self._draw_ghost(surf, g, game, frame)
        # scale to window
        scaled = pygame.transform.scale(surf, (self.w, self.h))
        self.screen.blit(scaled, (0, 0))
        self._draw_hud(scaled, game)
        if game.state == "ready":
            self._text(scaled, "READY!", self.w // 2, self.h // 2, self.font_big, PELLET)
        elif game.state == "gameover":
            self._text(scaled, "GAME  OVER", self.w // 2, self.h // 2, self.font_big, PELLET)
        elif game.paused:
            self._text(scaled, "PAUSED", self.w // 2, self.h // 2, self.font_big, PELLET)
        pygame.display.flip()

    # -- sprites ----------------------------------------------------------------
    def _draw_pacman(self, surf, pm, frame):
        if not pm.alive:
            return
        x, y = pm.x, pm.y
        r = 7
        # mouth animation
        mouth = 0.25 + 0.2 * abs(math.sin(frame * 0.15))
        # angle for direction (0 = right, going counter-clockwise visually)
        ang = {"right": 0, "up": -math.pi / 2, "left": math.pi, "down": math.pi / 2}[pm.dir]
        a1 = ang + mouth
        a2 = ang + 2 * math.pi - mouth
        pygame.draw.circle(surf, PACMAN, (x, y), r)
        # cut the mouth with background colour
        pygame.draw.polygon(surf, BLACK, [
            (x, y),
            (x + r * math.cos(a1), y - r * math.sin(a1)),
            (x + r * math.cos(a2), y - r * math.sin(a2)),
        ])

    def _draw_ghost(self, surf, g, game, frame):
        if g.state == "house" and g.leave_delay > 0 and False:
            return
        x, y = g.x, g.y
        if g.state == "eyes" or g.state == "entering":
            self._draw_eyes(surf, x, y, g.dir)
            return
        r = 7
        color = GHOST_COLORS[g.name]
        if g.frightened and game.fright_timer > 0:
            # flash white in the last moments
            flash = game.fright_timer < 120 and (frame // 8) % 2 == 0
            color = FRIGHT_FLASH if flash else FRIGHT
        # body
        pygame.draw.circle(surf, color, (x, y - 1), r)
        pygame.draw.rect(surf, color, (x - r, y - 1, 2 * r, r))
        # skirt (wavy bottom)
        pts = []
        for i in range(5):
            bx = x - r + i * (2 * r / 4)
            by = y + r - (3 if i % 2 == 0 else 0)
            pts.append((bx, by))
        pygame.draw.polygon(surf, color, pts)
        if g.frightened and game.fright_timer > 0 and color != FRIGHT_FLASH:
            # frightened face
            pygame.draw.circle(surf, (255, 255, 255), (x - 2, y - 2), 1)
            pygame.draw.circle(surf, (255, 255, 255), (x + 2, y - 2), 1)
            pygame.draw.arc(surf, (255, 255, 255), (x - 4, y, 8, 5), math.pi, 2 * math.pi)
        else:
            self._draw_eyes(surf, x, y, g.dir)

    def _draw_eyes(self, surf, x, y, dir):
        dx, dy = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}[dir]
        for ex in (-3, 3):
            pygame.draw.circle(surf, EYES, (x + ex, y - 2), 3)
            pygame.draw.circle(surf, PUPIL, (x + ex + dx * 1.5, y - 2 + dy * 1.5), 2)

    def _draw_fruit(self, surf, fruit, frame):
        color = FRUIT_COLORS.get(fruit.name, (255, 255, 255))
        x, y = fruit.x, fruit.y
        if fruit.name in ("cherry", "strawberry"):
            pygame.draw.circle(surf, color, (x - 2, y), 3)
            pygame.draw.circle(surf, color, (x + 2, y - 1), 3)
        elif fruit.name in ("orange", "peach", "apple"):
            pygame.draw.circle(surf, color, (x, y), 4)
        else:
            pygame.draw.rect(surf, color, (x - 4, y - 4, 8, 8))

    # -- HUD ---------------------------------------------------------------------
    def _text(self, surf, text, x, y, font, color):
        img = font.render(text, True, color)
        rect = img.get_rect(center=(x, y))
        surf.blit(img, rect)

    def _draw_hud(self, surf, game):
        # score
        self._text(surf, f"{game.score:6d}", surf.get_width() // 2, 8, self.font_small, PELLET)
        self._text(surf, f"HI {game.high_score:6d}", surf.get_width() // 2,
                   surf.get_height() - 8, self.font_small, PELLET)
