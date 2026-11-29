"""pygame renderer: every sprite and the maze are drawn procedurally at 224x288, then scaled."""
import math

import pygame

from . import tables
from .font import draw_text, draw_text_tile
from .maze import (TILE, COLS, ROWS, SCREEN_W, SCREEN_H, MAZE_TOP, LAYOUT, DOOR_TILES,
                   UP, LEFT, DOWN, RIGHT)
from .actors import HOUSE, EXITING, ACTIVE, EYES, ENTERING
from . import game as G

BLACK = (0, 0, 0)
WALL_BLUE = (33, 33, 222)
WHITE = (255, 255, 255)
DOT = (255, 184, 151)
YELLOW = (255, 255, 0)
DOOR = (255, 184, 222)
RED = (255, 0, 0)
GHOST_COLORS = {"blinky": (255, 0, 0), "pinky": (255, 184, 222),
                "inky": (0, 255, 255), "clyde": (255, 184, 82)}
FRIGHT_BLUE = (33, 33, 255)
FRIGHT_FACE = (255, 184, 151)
CYAN = (0, 255, 255)


def build_maze_surface(color):
    """Outline the walls with a line ~3 px inside each wall, rounded by Euclidean distance."""
    surf = pygame.Surface((SCREEN_W, SCREEN_H))
    surf.fill(BLACK)
    rows = len(LAYOUT)

    def is_path(tx, ty):
        r = ty - MAZE_TOP
        if r < 0 or r >= rows:
            return False
        if tx < 0 or tx >= COLS:
            return LAYOUT[r][0 if tx < 0 else COLS - 1] != "#"
        return LAYOUT[r][tx] not in "#-"

    for ty in range(MAZE_TOP, MAZE_TOP + rows):
        for tx in range(COLS):
            if is_path(tx, ty) or LAYOUT[ty - MAZE_TOP][tx] == "-":
                continue
            neigh = [(nx, ny) for nx in (tx - 1, tx, tx + 1) for ny in (ty - 1, ty, ty + 1)
                     if is_path(nx, ny)]
            if not neigh:
                continue
            for py in range(ty * TILE, ty * TILE + TILE):
                for px in range(tx * TILE, tx * TILE + TILE):
                    best = 99.0
                    for nx, ny in neigh:
                        x0, y0 = nx * TILE - 0.5, ny * TILE - 0.5
                        ddx = max(x0 - px, 0, px - (x0 + TILE))
                        ddy = max(y0 - py, 0, py - (y0 + TILE))
                        best = min(best, math.hypot(ddx, ddy))
                    if 3.0 <= best < 4.1:
                        surf.set_at((px, py), color)
    for tx, ty in DOOR_TILES:
        surf.fill(DOOR, (tx * TILE, ty * TILE + 5, TILE, 2))
    return surf


def draw_pacman(surf, x, y, d, mouth, color=YELLOW):
    """mouth: 0 (closed) .. 1 (wide)."""
    pygame.draw.circle(surf, color, (x, y), 7)
    if mouth <= 0:
        return
    ang = {RIGHT: 0, LEFT: math.pi, UP: -math.pi / 2, DOWN: math.pi / 2}.get(d, 0)
    half = mouth * math.radians(50)
    pts = [(x, y)]
    for k in range(7):
        a = ang - half + 2 * half * k / 6
        pts.append((x + 9 * math.cos(a), y + 9 * math.sin(a)))
    pygame.draw.polygon(surf, BLACK, pts)


def draw_pacman_death(surf, x, y, t):
    """t: 0..1 progress of the death animation (mouth opens until he vanishes)."""
    if t >= 0.95:
        return
    half = math.pi * min(1.0, t * 1.1)
    if half >= math.pi:
        return
    pts = [(x, y + 1)]
    steps = 24
    for k in range(steps + 1):
        a = -math.pi / 2 + half + (2 * math.pi - 2 * half) * k / steps
        pts.append((x + 7 * math.cos(a), y + 7 * math.sin(a)))
    pygame.draw.polygon(surf, YELLOW, pts)


def draw_ghost_body(surf, x, y, color, anim):
    pygame.draw.circle(surf, color, (x, y - 1), 7)
    surf.fill(color, (x - 7, y - 1, 15, 7))
    # skirt with two alternating foot patterns
    base = y + 6
    if anim:
        feet = [(-7, 0), (-5, 2), (-3, 0), (-1, 2), (1, 2), (3, 0), (5, 2), (7, 0)]
    else:
        feet = [(-7, 2), (-6, 0), (-4, 2), (-2, 0), (0, 2), (2, 0), (4, 2), (6, 0), (7, 2)]
    pts = [(x - 7, base)] + [(x + fx, base + fy) for fx, fy in feet] + [(x + 7, base)]
    pygame.draw.polygon(surf, color, pts)


def draw_ghost_eyes(surf, x, y, d):
    dx, dy = d if d else (0, 0)
    for ex in (x - 3, x + 3):
        surf.fill(WHITE, (ex - 2 + dx, y - 4 + dy, 4, 5))
        surf.fill((33, 33, 255), (ex - 1 + 2 * dx, y - 3 + 2 * dy, 2, 2))


def draw_ghost(surf, x, y, name, d, anim, frightened=False, flash_white=False):
    if frightened:
        body = WHITE if flash_white else FRIGHT_BLUE
        face = RED if flash_white else FRIGHT_FACE
        draw_ghost_body(surf, x, y, body, anim)
        surf.fill(face, (x - 3, y - 3, 2, 2))
        surf.fill(face, (x + 2, y - 3, 2, 2))
        for i in range(6):
            surf.fill(face, (x - 5 + 2 * i, y + 2 + (i % 2), 2, 1))
        return
    draw_ghost_body(surf, x, y, GHOST_COLORS[name], anim)
    draw_ghost_eyes(surf, x, y, d)


def draw_fruit(surf, sym, x, y):
    if sym == "cherry":
        pygame.draw.line(surf, (222, 151, 81), (x - 3, y + 1), (x + 3, y - 6))
        pygame.draw.line(surf, (222, 151, 81), (x + 3, y + 2), (x + 3, y - 6))
        pygame.draw.circle(surf, RED, (x - 3, y + 3), 3)
        pygame.draw.circle(surf, RED, (x + 3, y + 4), 3)
        surf.fill(WHITE, (x - 4, y + 2, 1, 1))
    elif sym == "strawberry":
        pygame.draw.polygon(surf, RED, [(x - 6, y - 3), (x + 6, y - 3), (x, y + 7)])
        pygame.draw.circle(surf, RED, (x - 3, y - 3), 3)
        pygame.draw.circle(surf, RED, (x + 3, y - 3), 3)
        surf.fill((0, 222, 0), (x - 3, y - 7, 7, 2))
        for px, py in ((-3, -2), (1, -1), (-1, 2), (3, 1), (0, 4)):
            surf.fill(WHITE, (x + px, y + py, 1, 1))
    elif sym == "peach":
        pygame.draw.circle(surf, (255, 184, 82), (x, y + 1), 6)
        surf.fill((0, 222, 0), (x - 1, y - 7, 4, 2))
    elif sym == "apple":
        pygame.draw.circle(surf, RED, (x, y + 1), 6)
        pygame.draw.line(surf, (222, 151, 81), (x, y - 5), (x + 2, y - 7))
        surf.fill(WHITE, (x - 3, y - 1, 1, 2))
    elif sym == "grapes":
        for gx, gy in ((-3, -2), (0, -2), (3, -2), (-2, 1), (2, 1), (0, 4)):
            pygame.draw.circle(surf, (0, 222, 0), (x + gx, y + gy), 2)
        pygame.draw.line(surf, (222, 151, 81), (x, y - 4), (x, y - 7))
    elif sym == "galaxian":
        pygame.draw.polygon(surf, YELLOW, [(x - 6, y - 3), (x + 6, y - 3), (x, y + 6)])
        surf.fill(RED, (x - 1, y - 7, 3, 4))
        surf.fill((33, 33, 255), (x - 6, y - 5, 2, 5))
        surf.fill((33, 33, 255), (x + 5, y - 5, 2, 5))
    elif sym == "bell":
        pygame.draw.polygon(surf, YELLOW, [(x - 2, y - 6), (x + 2, y - 6), (x + 6, y + 4), (x - 6, y + 4)])
        pygame.draw.circle(surf, YELLOW, (x, y - 4), 3)
        surf.fill(CYAN, (x - 1, y + 4, 3, 2))
    else:  # key
        pygame.draw.circle(surf, CYAN, (x, y - 4), 3)
        surf.fill(BLACK, (x - 1, y - 5, 3, 2))
        surf.fill(WHITE, (x, y - 1, 1, 8))
        surf.fill(WHITE, (x + 1, y + 3, 2, 1))
        surf.fill(WHITE, (x + 1, y + 5, 2, 1))


class Renderer:
    def __init__(self, scale=2):
        self.scale = scale
        self.surface = pygame.Surface((SCREEN_W, SCREEN_H))
        self.maze_blue = build_maze_surface(WALL_BLUE)
        self.maze_white = build_maze_surface(WHITE)
        self.anim = 0

    def draw(self, game, bot_active=False):
        self.anim += 1
        s = self.surface
        s.fill(BLACK)
        if game.state == G.ATTRACT:
            self._attract(game)
            self._hud(game)
            return s
        st = game.state
        if st == G.LEVEL_CLEAR and game.state_timer < G.LEVEL_CLEAR_FRAMES - 60:
            white = (game.state_timer // 15) % 2 == 1
            s.blit(self.maze_white if white else self.maze_blue, (0, 0))
        else:
            s.blit(self.maze_blue, (0, 0))
        if st != G.LEVEL_CLEAR:
            for (tx, ty) in game.maze.dots:
                s.fill(DOT, (tx * TILE + 3, ty * TILE + 3, 2, 2))
            blink = st != G.PLAYING or (self.anim // 10) % 2 == 0
            if blink:
                for (tx, ty) in game.maze.energizers:
                    pygame.draw.circle(s, DOT, (tx * TILE + 4, ty * TILE + 4), 4)
        if game.fruit:
            draw_fruit(s, game.fruit["symbol"], game.fruit["x"], game.fruit["y"])
        show_ghosts = st in (G.PLAYING, G.GHOST_EATEN) or (
            st == G.READY and game.state_timer < 999) or (
            st == G.DYING and game.state_timer > G.DEATH_ANIM_FRAMES) or (
            st == G.LEVEL_CLEAR and game.state_timer > G.LEVEL_CLEAR_FRAMES - 60)
        if st == G.READY and game.state_timer > G.READY_FIRST_FRAMES - 120 and game.frame < G.READY_FIRST_FRAMES:
            show_ghosts = False
            draw_text_tile(s, "PLAYER ONE", 9, 14, CYAN)
        if show_ghosts:
            self._ghosts(game)
        self._pacman(game)
        for (x, y, text, _) in game.popups:
            color = CYAN if st == G.GHOST_EATEN else DOOR
            w = len(text) * 4
            for i, ch in enumerate(text):
                draw_text(s, ch, x - w + i * 4 - 2, y - 3, color)
        if st == G.READY:
            draw_text_tile(s, "READY!", 11, 20, YELLOW)
        if st == G.GAME_OVER:
            draw_text_tile(s, "GAME  OVER", 9, 20, RED)
        self._hud(game)
        if game.paused:
            draw_text_tile(s, "PAUSED", 11, 20, WHITE)
        if bot_active:
            draw_text_tile(s, "BOT", 23, 1, CYAN)
        return s

    def _ghosts(self, game):
        s = self.surface
        anim = (self.anim // 8) % 2
        flashing = game.flashing()
        flash_white = flashing and (game.fright_timer % tables.FLASH_FRAMES) < tables.FLASH_FRAMES // 2
        for g in reversed(game.ghosts):
            if game.state == G.GHOST_EATEN and g is game.eaten_ghost:
                continue
            if g.state in (EYES, ENTERING):
                draw_ghost_eyes(s, g.x, g.y, g.dir)
            else:
                draw_ghost(s, g.x, g.y, g.name, g.dir, anim, g.frightened, flash_white)

    def _pacman(self, game):
        s, p = self.surface, game.pac
        st = game.state
        if st == G.GHOST_EATEN:
            return
        if st == G.DYING:
            if game.state_timer <= G.DEATH_ANIM_FRAMES:
                draw_pacman_death(s, p.x, p.y, 1 - game.state_timer / G.DEATH_ANIM_FRAMES)
            else:
                draw_pacman(s, p.x, p.y, p.dir, 0.4)
            return
        if st == G.READY and game.frame < G.READY_FIRST_FRAMES and game.state_timer > G.READY_FIRST_FRAMES - 120:
            return
        if st in (G.READY, G.LEVEL_CLEAR):
            draw_pacman(s, p.x, p.y, p.dir, 0)
            return
        phase = ((p.x + p.y) // 2) % 4
        mouth = (0.0, 0.5, 1.0, 0.5)[phase] if p.moving else 0.5
        draw_pacman(s, p.x, p.y, p.dir, mouth)

    def _hud(self, game):
        s = self.surface
        if (self.anim // 16) % 2 == 0 or game.state == G.ATTRACT:
            draw_text_tile(s, "1UP", 3, 0, WHITE)
        draw_text_tile(s, "HIGH SCORE", 9, 0, WHITE)
        sc = str(game.score) if game.score else "00"
        draw_text_tile(s, sc.rjust(6), 1, 1, WHITE)
        hs = str(game.high_score) if game.high_score else ""
        draw_text_tile(s, hs.rjust(6), 11, 1, WHITE)
        if game.state != G.ATTRACT:
            reserve = game.lives - 1 if game.state not in (G.READY,) or game.frame >= G.READY_FIRST_FRAMES else game.lives - 1
            for i in range(max(0, min(reserve, 5))):
                draw_pacman(s, 2 * TILE * (i + 1) + 8, 34 * TILE + 8, LEFT, 0.6)
            first = max(1, game.level - 6)
            for i, lvl in enumerate(range(game.level, first - 1, -1)):
                sym, _ = tables.fruit_for_level(lvl)
                draw_fruit(s, sym, 24 * TILE + 8 - i * 2 * TILE, 34 * TILE + 8)

    def _attract(self, game):
        s = self.surface
        t = game.state_timer
        draw_text_tile(s, "CHARACTER / NICKNAME", 7, 5, WHITE)
        rows = [("blinky", "-SHADOW", '"BLINKY"'), ("pinky", "-SPEEDY", '"PINKY"'),
                ("inky", "-BASHFUL", '"INKY"'), ("clyde", "-POKEY", '"CLYDE"')]
        for i, (name, ch, nick) in enumerate(rows):
            if t < 30 + i * 60:
                break
            y = 7 + i * 3
            draw_ghost(s, 5 * TILE, y * TILE + 4, name, RIGHT, 0)
            if t > 50 + i * 60:
                draw_text_tile(s, ch, 7, y, GHOST_COLORS[name])
            if t > 70 + i * 60:
                draw_text_tile(s, nick, 18, y, GHOST_COLORS[name])
        if t > 280:
            s.fill(DOT, (10 * TILE + 3, 24 * TILE + 3, 2, 2))
            draw_text_tile(s, "10 PTS", 12, 24, WHITE)
            pygame.draw.circle(s, DOT, (10 * TILE + 4, 26 * TILE + 4), 4)
            draw_text_tile(s, "50 PTS", 12, 26, WHITE)
        if t > 320 and (t // 30) % 2 == 0:
            draw_text_tile(s, "PRESS ENTER TO START", 4, 30, YELLOW)
        draw_text_tile(s, "ARROWS/WASD  B: BOT", 5, 32, DOOR)

    def present(self, window):
        w, h = window.get_size()
        scaled = pygame.transform.scale(self.surface, (SCREEN_W * self.scale, SCREEN_H * self.scale))
        window.fill(BLACK)
        window.blit(scaled, ((w - scaled.get_width()) // 2, (h - scaled.get_height()) // 2))
