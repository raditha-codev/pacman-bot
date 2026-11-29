"""pygame rendering and synthesized audio. No ROM or media assets are used."""

from __future__ import annotations

import math
from array import array

import pygame

from .constants import (
    DOWN,
    FRUIT_BY_LEVEL,
    GHOST_COLORS,
    GHOST_ORDER,
    LEFT,
    MAZE_W,
    MAZE_Y_OFFSET,
    RIGHT,
    SCREEN_H,
    SCREEN_W,
    TILE,
    UP,
    fruit_for_level,
)
from .game import FRUIT_TILE

BLACK = (0, 0, 0)
BLUE = (24, 36, 220)
BRIGHT_BLUE = (60, 90, 255)
YELLOW = (255, 238, 0)
WHITE = (255, 255, 255)
PELLET = (255, 184, 174)
FRIGHT_BLUE = (33, 33, 255)
FRIGHT_WHITE = (245, 245, 245)
RED = (255, 0, 0)
CYAN = (0, 220, 255)
ORANGE = (255, 165, 0)
GREEN = (0, 200, 80)


def maze_pos(x, y):
    return int(round(x)), int(round(y + MAZE_Y_OFFSET))


class SoundBank:
    """Small procedural chiptune bank, generated entirely in code."""

    def __init__(self, enabled=True):
        self.enabled = False
        self.sounds = {}
        if not enabled:
            return
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=256)
            self.enabled = True
            self.sounds = {
                "pellet": self._tone(720, 0.035, "square", 0.12),
                "power": self._tone(180, 0.22, "saw", 0.18),
                "ghost": self._tone(980, 0.18, "sine", 0.2),
                "death": self._sweep(650, 90, 0.75, 0.22),
                "fruit": self._tone(1250, 0.12, "sine", 0.18),
                "extra": self._sweep(500, 1200, 0.35, 0.16),
                "start": self._sweep(180, 700, 0.55, 0.15),
            }
        except Exception:
            self.enabled = False
            self.sounds = {}

    def _tone(self, freq, seconds, shape="sine", volume=0.2):
        rate = 22050
        n = int(rate * seconds)
        buf = array("h")
        for i in range(n):
            t = i / rate
            if shape == "square":
                v = 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0
            elif shape == "saw":
                v = 2.0 * ((freq * t) % 1.0) - 1.0
            else:
                v = math.sin(2 * math.pi * freq * t)
            fade = min(1.0, 8 * (seconds - t) / seconds)
            buf.append(int(32767 * volume * v * fade))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def _sweep(self, start, end, seconds, volume=0.2):
        rate = 22050
        n = int(rate * seconds)
        buf = array("h")
        phase = 0.0
        for i in range(n):
            frac = i / max(1, n - 1)
            freq = start + (end - start) * frac
            phase += 2 * math.pi * freq / rate
            fade = 1.0 - frac * 0.75
            buf.append(int(32767 * volume * math.sin(phase) * fade))
        return pygame.mixer.Sound(buffer=buf.tobytes())

    def play(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()


class Renderer:
    def __init__(self, game, scale=2, sound=True):
        pygame.init()
        self.game = game
        self.scale = scale
        self.surface = pygame.display.set_mode((SCREEN_W * scale, SCREEN_H * scale))
        pygame.display.set_caption("Pac-Man Bot")
        self.canvas = pygame.Surface((SCREEN_W, SCREEN_H))
        self.font = pygame.font.Font(None, 16)
        self.big_font = pygame.font.Font(None, 24)
        self.sound = SoundBank(sound)
        self._last_events = 0

    def text(self, s, x, y, color=WHITE, big=False, center=False):
        img = (self.big_font if big else self.font).render(s, False, color)
        rect = img.get_rect()
        if center:
            rect.center = (x, y)
        else:
            rect.topleft = (x, y)
        self.canvas.blit(img, rect)

    def draw_maze(self):
        flash = self.game.state == "level_clear" and int(self.game.state_timer * 8) % 2 == 0
        wall = WHITE if flash else BLUE
        for y, row in enumerate(self.game.maze.rows):
            for x, ch in enumerate(row):
                if ch != "#":
                    continue
                px, py = x * TILE, y * TILE + MAZE_Y_OFFSET
                # Dark fill with blue inner strokes gives the maze a close thin-line
                # arcade feel without using any original graphic data.
                pygame.draw.rect(self.canvas, wall, (px + 1, py + 1, TILE - 2, TILE - 2), 1)
                if x > 0 and self.game.maze.rows[y][x - 1] == "#":
                    pygame.draw.line(self.canvas, wall, (px, py + TILE // 2), (px + TILE - 1, py + TILE // 2), 1)
                if y > 0 and self.game.maze.rows[y - 1][x] == "#":
                    pygame.draw.line(self.canvas, wall, (px + TILE // 2, py), (px + TILE // 2, py + TILE - 1), 1)
        # Ghost-house door.
        pygame.draw.line(self.canvas, PELLET, (104, 12 * TILE + MAZE_Y_OFFSET + 4), (119, 12 * TILE + MAZE_Y_OFFSET + 4), 2)

    def draw_pellets(self):
        for x, y in self.game.maze.pellets:
            pygame.draw.circle(self.canvas, PELLET, (x * TILE + 4, y * TILE + MAZE_Y_OFFSET + 4), 1)
        if (pygame.time.get_ticks() // 240) % 2 == 0:
            for x, y in self.game.maze.power_pellets:
                pygame.draw.circle(self.canvas, PELLET, (x * TILE + 4, y * TILE + MAZE_Y_OFFSET + 4), 4)

    def draw_fruit(self):
        fruit = self.game.fruit
        if fruit is None:
            return
        x, y = FRUIT_TILE
        cx, cy = x * TILE + 4, y * TILE + MAZE_Y_OFFSET + 4
        if fruit.name in {"cherry", "strawberry"}:
            color = RED if fruit.name == "cherry" else (255, 60, 100)
            pygame.draw.circle(self.canvas, color, (cx - 2, cy + 1), 3)
            pygame.draw.circle(self.canvas, color, (cx + 2, cy + 1), 3)
            pygame.draw.line(self.canvas, GREEN, (cx, cy), (cx + 4, cy - 5), 1)
        elif fruit.name in {"apple", "peach"}:
            pygame.draw.circle(self.canvas, RED if fruit.name == "apple" else ORANGE, (cx, cy), 4)
            pygame.draw.line(self.canvas, GREEN, (cx, cy - 3), (cx + 2, cy - 6), 1)
        elif fruit.name == "grapes":
            for dx, dy in ((-3, 0), (0, 0), (3, 0), (-1, 3), (2, 3)):
                pygame.draw.circle(self.canvas, (150, 60, 220), (cx + dx, cy + dy), 2)
        elif fruit.name == "bell":
            pygame.draw.polygon(self.canvas, YELLOW, [(cx, cy - 5), (cx - 5, cy + 4), (cx + 5, cy + 4)])
        else:
            pygame.draw.polygon(self.canvas, YELLOW, [(cx, cy - 5), (cx + 2, cy - 1), (cx + 6, cy), (cx + 2, cy + 2), (cx, cy + 6), (cx - 2, cy + 2), (cx - 6, cy), (cx - 2, cy - 1)])

    def draw_pac(self):
        pac = self.game.pac
        cx, cy = maze_pos(pac.x, pac.y)
        radius = 6
        if self.game.state == "dying":
            # Simple radial collapse animation.
            frac = max(0.0, self.game.state_timer / 1.6)
            mouth = (1.0 - frac) * math.pi
            pygame.draw.circle(self.canvas, YELLOW, (cx, cy), radius, max(1, int(frac * 2)))
            return
        angle = {
            RIGHT: 0,
            DOWN: math.pi / 2,
            LEFT: math.pi,
            UP: -math.pi / 2,
        }.get(pac.direction, math.pi)
        mouth = 0.22 + 0.28 * abs(math.sin(pygame.time.get_ticks() / 75.0))
        pygame.draw.circle(self.canvas, YELLOW, (cx, cy), radius)
        p1 = (cx, cy)
        p2 = (cx + int(math.cos(angle - mouth) * radius * 1.4), cy + int(math.sin(angle - mouth) * radius * 1.4))
        p3 = (cx + int(math.cos(angle + mouth) * radius * 1.4), cy + int(math.sin(angle + mouth) * radius * 1.4))
        pygame.draw.polygon(self.canvas, BLACK, [p1, p2, p3])

    def frightened_flash_white(self):
        spec = self.game.spec
        flashes = spec["flashes"] or 0
        if not flashes or self.game.frightened_timer <= 0:
            return False
        flash_window = flashes * 0.36
        if self.game.frightened_timer > flash_window:
            return False
        return int(self.game.frightened_timer / 0.18) % 2 == 0

    def draw_ghost(self, ghost):
        cx, cy = maze_pos(ghost.x, ghost.y)
        eyes_only = ghost.state == "eyes"
        frightened = self.game.ghost_mode == "frightened" and ghost.state == "active"
        if not eyes_only:
            if frightened:
                color = FRIGHT_WHITE if self.frightened_flash_white() else FRIGHT_BLUE
            else:
                color = GHOST_COLORS[ghost.name]
            pygame.draw.circle(self.canvas, color, (cx, cy - 1), 6)
            pygame.draw.rect(self.canvas, color, (cx - 6, cy - 1, 12, 7))
            for i in range(3):
                pygame.draw.polygon(
                    self.canvas,
                    color,
                    [(cx - 6 + i * 4, cy + 5), (cx - 4 + i * 4, cy + 8), (cx - 2 + i * 4, cy + 5)],
                )
        # Eyes always point in the current travel direction.
        dx, dy = ghost.direction
        for ex in (-3, 3):
            pygame.draw.circle(self.canvas, WHITE, (cx + ex, cy - 2), 2)
            pygame.draw.circle(self.canvas, BLUE if not frightened else RED, (cx + ex + dx, cy - 2 + dy), 1)
        if frightened and not eyes_only:
            pygame.draw.circle(self.canvas, RED if self.frightened_flash_white() else PELLET, (cx, cy + 2), 1)

    def draw_hud(self):
        self.text(f"SCORE {self.game.score:06d}", 4, 4, WHITE)
        self.text(f"HIGH {self.game.high_score:06d}", 82, 4, WHITE)
        self.text(f"LEVEL {self.game.level}", 176, 4, WHITE)
        for i in range(max(0, self.game.lives - 1)):
            x = 10 + i * 14
            pygame.draw.circle(self.canvas, YELLOW, (x, SCREEN_H - 10), 5)
        # Fruit level indicator uses the current and previous level symbols.
        x0 = SCREEN_W - 16
        shown = []
        for lvl in range(max(1, self.game.level - 4), self.game.level + 1):
            shown.append(fruit_for_level(lvl)[0])
        for i, name in enumerate(shown[-5:]):
            color = {"cherry": RED, "strawberry": RED, "peach": ORANGE, "apple": RED, "grapes": (150, 60, 220), "galaxian": CYAN, "bell": YELLOW, "key": YELLOW}.get(name, WHITE)
            pygame.draw.circle(self.canvas, color, (x0 - i * 13, SCREEN_H - 10), 4)

    def draw_overlays(self):
        if self.game.state == "attract":
            self.text("PAC-MAN", SCREEN_W // 2, 72, YELLOW, big=True, center=True)
            self.text("ARCADE FAITHFUL BOT EDITION", SCREEN_W // 2, 102, CYAN, center=True)
            self.text("PRESS ENTER TO START", SCREEN_W // 2, 154, WHITE, center=True)
            self.text("ARROWS OR WASD - B BOT - P PAUSE", SCREEN_W // 2, 174, PELLET, center=True)
        elif self.game.state == "ready":
            self.text("READY!", SCREEN_W // 2, 140, YELLOW, big=True, center=True)
        elif self.game.state == "game_over":
            self.text("GAME  OVER", SCREEN_W // 2, 140, RED, big=True, center=True)
            self.text("PRESS ENTER", SCREEN_W // 2, 166, WHITE, center=True)
        elif self.game.paused:
            self.text("PAUSED", SCREEN_W // 2, 140, WHITE, big=True, center=True)

    def play_event_sounds(self):
        events = self.game.events[self._last_events :]
        for event in events:
            if event.startswith("fruit_"):
                continue
            if event.startswith("ate_"):
                if any(name in event for name in ("blinky", "pinky", "inky", "clyde")):
                    self.sound.play("ghost")
                else:
                    self.sound.play("fruit")
            elif event == "death":
                self.sound.play("death")
            elif event == "extra_life":
                self.sound.play("extra")
        self._last_events = len(self.game.events)

    def draw(self):
        self.canvas.fill(BLACK)
        self.draw_hud()
        self.draw_maze()
        self.draw_pellets()
        self.draw_fruit()
        if self.game.state not in {"attract", "game_over"}:
            self.draw_pac()
            for name in GHOST_ORDER:
                self.draw_ghost(self.game.ghosts[name])
        self.draw_overlays()
        pygame.transform.scale(self.canvas, self.surface.get_size(), self.surface)
        pygame.display.flip()
        self.play_event_sounds()
