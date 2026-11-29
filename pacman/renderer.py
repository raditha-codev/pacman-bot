"""Procedural pygame renderer on a 224x288 logical surface with integer scaling."""

from __future__ import annotations

import math

import pygame

from pacman.constants import (
    COLOR_BLACK,
    COLOR_DOOR,
    COLOR_FRIGHT_BLUE,
    COLOR_FRIGHT_FACE_BLUE,
    COLOR_FRIGHT_FACE_WHITE,
    COLOR_FRIGHT_WHITE,
    COLOR_GAME_OVER,
    COLOR_PACMAN,
    COLOR_PELLET,
    COLOR_READY,
    COLOR_SCORE_POPUP,
    COLOR_WALL,
    COLOR_WALL_FLASH,
    COLOR_WHITE,
    FRUIT_POS_PX,
    GHOST_COLORS,
    GRID_COLS,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    MAZE_ROWS,
    MAZE_TOP_ROW,
    TILE_SIZE,
    Direction,
    GhostMode,
    GhostName,
)
from pacman.engine import DYING_TICKS, GameEngine, GameState
from pacman.entities import Ghost


class Renderer:
    """Draws the entire 1980 arcade Pac-Man screen procedurally onto 224x288."""

    def __init__(self, scale: int = 3) -> None:
        self.scale: int = max(1, int(scale))
        self.logical: pygame.Surface = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT))
        self._font_sm: pygame.font.Font | None = None
        self._font_md: pygame.font.Font | None = None
        self._maze_normal: pygame.Surface | None = None
        self._maze_flash: pygame.Surface | None = None

    def _ensure_fonts(self) -> None:
        if self._font_sm is None:
            pygame.font.init()
            self._font_sm = pygame.font.SysFont("monospace", 8, bold=True)
            self._font_md = pygame.font.SysFont("monospace", 11, bold=True)

    def _build_maze_surface(self, engine: GameEngine, wall_color: tuple[int, int, int]) -> pygame.Surface:
        surf = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT))
        surf.fill(COLOR_BLACK)
        maze = engine.maze

        for maze_r in range(MAZE_ROWS):
            row = maze_r + MAZE_TOP_ROW
            for col in range(GRID_COLS):
                ch = maze.raw_char(col, row)
                x0 = col * TILE_SIZE
                y0 = row * TILE_SIZE
                if ch == "#":
                    # Draw clean connected neon-blue border edges facing non-wall tiles
                    up_w = maze.is_wall(col, row - 1)
                    dn_w = maze.is_wall(col, row + 1)
                    lt_w = maze.is_wall(col - 1, row)
                    rt_w = maze.is_wall(col + 1, row)

                    # Subtle dark interior fill so walls feel solid
                    pygame.draw.rect(surf, (10, 10, 48), (x0, y0, TILE_SIZE, TILE_SIZE))

                    if not up_w:
                        pygame.draw.line(surf, wall_color, (x0, y0 + 1), (x0 + TILE_SIZE - 1, y0 + 1), 2)
                    if not dn_w:
                        pygame.draw.line(surf, wall_color, (x0, y0 + TILE_SIZE - 2), (x0 + TILE_SIZE - 1, y0 + TILE_SIZE - 2), 2)
                    if not lt_w:
                        pygame.draw.line(surf, wall_color, (x0 + 1, y0), (x0 + 1, y0 + TILE_SIZE - 1), 2)
                    if not rt_w:
                        pygame.draw.line(surf, wall_color, (x0 + TILE_SIZE - 2, y0), (x0 + TILE_SIZE - 2, y0 + TILE_SIZE - 1), 2)

                    # Inner corner dots for crisp rounded corners
                    if up_w and lt_w and not maze.is_wall(col - 1, row - 1):
                        pygame.draw.rect(surf, wall_color, (x0, y0, 2, 2))
                    if up_w and rt_w and not maze.is_wall(col + 1, row - 1):
                        pygame.draw.rect(surf, wall_color, (x0 + TILE_SIZE - 2, y0, 2, 2))
                    if dn_w and lt_w and not maze.is_wall(col - 1, row + 1):
                        pygame.draw.rect(surf, wall_color, (x0, y0 + TILE_SIZE - 2, 2, 2))
                    if dn_w and rt_w and not maze.is_wall(col + 1, row + 1):
                        pygame.draw.rect(surf, wall_color, (x0 + TILE_SIZE - 2, y0 + TILE_SIZE - 2, 2, 2))
                elif ch == "-":
                    pygame.draw.rect(surf, COLOR_DOOR, (x0, y0 + 3, TILE_SIZE, 2))

        return surf

    def render(self, engine: GameEngine, target_surface: pygame.Surface, bot_active: bool = False) -> None:
        """Render the current engine state onto `target_surface` with integer scaling."""
        self._ensure_fonts()
        if self._maze_normal is None:
            self._maze_normal = self._build_maze_surface(engine, COLOR_WALL)
            self._maze_flash = self._build_maze_surface(engine, COLOR_WALL_FLASH)

        if engine.state is GameState.ATTRACT:
            self._draw_attract(engine, bot_active)
        else:
            self._draw_game(engine, bot_active)

        # Integer-scale logical 224x288 surface to display surface
        tw, th = target_surface.get_size()
        int_scale = max(1, min(tw // LOGICAL_WIDTH, th // LOGICAL_HEIGHT))
        scaled_w = LOGICAL_WIDTH * int_scale
        scaled_h = LOGICAL_HEIGHT * int_scale
        scaled = pygame.transform.scale(self.logical, (scaled_w, scaled_h))
        target_surface.fill(COLOR_BLACK)
        target_surface.blit(scaled, ((tw - scaled_w) // 2, (th - scaled_h) // 2))

    def _draw_text(
        self,
        text: str,
        x: int,
        y: int,
        color: tuple[int, int, int] = COLOR_WHITE,
        center: bool = False,
        medium: bool = False,
    ) -> None:
        font = self._font_md if medium else self._font_sm
        assert font is not None
        surf = font.render(text, False, color)
        if center:
            x -= surf.get_width() // 2
        self.logical.blit(surf, (x, y))

    def _draw_hud(self, engine: GameEngine, bot_active: bool) -> None:
        # Top HUD (rows 0..2)
        if (engine.tick // 16) % 2 == 0 or engine.state is GameState.ATTRACT:
            self._draw_text("1UP", 24, 1, COLOR_WHITE)
        self._draw_text("HIGH SCORE", LOGICAL_WIDTH // 2, 1, COLOR_WHITE, center=True)
        self._draw_text(f"{engine.score:6d}", 12, 10, COLOR_WHITE)
        self._draw_text(f"{engine.high_score:6d}", LOGICAL_WIDTH // 2, 10, COLOR_WHITE, center=True)
        if bot_active:
            self._draw_text("BOT", LOGICAL_WIDTH - 28, 1, (0, 255, 160))
        self._draw_text(f"L{engine.level}", LOGICAL_WIDTH - 24, 10, (180, 180, 255))

        # Bottom HUD (rows 34..35): remaining lives (left) & fruit history (right)
        display_lives = max(0, engine.lives - 1)
        for i in range(min(display_lives, 5)):
            lx = 18 + i * 16
            ly = 279
            self._draw_pacman_icon(lx, ly, 5, Direction.LEFT, 0.28)

        for idx, sym in enumerate(engine.fruit_history[-7:]):
            fx = LOGICAL_WIDTH - 18 - idx * 16
            fy = 279
            self._draw_fruit_sprite(sym, fx, fy)

    def _draw_attract(self, engine: GameEngine, bot_active: bool) -> None:
        self.logical.fill(COLOR_BLACK)
        self._draw_hud(engine, bot_active)

        self._draw_text("PAC-MAN", LOGICAL_WIDTH // 2, 34, COLOR_PACMAN, center=True, medium=True)
        self._draw_text("CHARACTER / NICKNAME", LOGICAL_WIDTH // 2, 56, COLOR_WHITE, center=True)

        cast = [
            (GhostName.BLINKY, "-SHADOW", '"BLINKY"'),
            (GhostName.PINKY, "-SPEEDY", '"PINKY"'),
            (GhostName.INKY, "-BASHFUL", '"INKY"'),
            (GhostName.CLYDE, "-POKEY", '"CLYDE"'),
        ]
        for i, (gname, char_desc, nick) in enumerate(cast):
            gy = 78 + i * 22
            col = GHOST_COLORS[gname]
            self._draw_ghost_body(38, gy, col, Direction.RIGHT, (engine.tick // 8) % 2)
            self._draw_text(char_desc, 56, gy - 4, col)
            self._draw_text(nick, 134, gy - 4, col)

        # Scoring legend
        pygame.draw.rect(self.logical, COLOR_PELLET, (74, 178, 2, 2))
        self._draw_text("10 PTS", 92, 175, COLOR_WHITE)
        if (engine.tick // 12) % 2 == 0:
            pygame.draw.circle(self.logical, COLOR_PELLET, (75, 194), 3)
        self._draw_text("50 PTS", 92, 190, COLOR_WHITE)

        self._draw_text("PRESS ENTER OR SPACE", LOGICAL_WIDTH // 2, 222, COLOR_READY, center=True)
        self._draw_text("ARROWS/WASD  P:PAUSE", LOGICAL_WIDTH // 2, 238, (180, 180, 180), center=True)
        self._draw_text("B: TOGGLE AUTONOMOUS BOT", LOGICAL_WIDTH // 2, 250, (0, 255, 160), center=True)

    def _draw_game(self, engine: GameEngine, bot_active: bool) -> None:
        # Maze background (flashes white during LEVEL_CLEAR)
        if engine.state is GameState.LEVEL_CLEAR and (engine.state_timer // 10) % 2 == 0:
            assert self._maze_flash is not None
            self.logical.blit(self._maze_flash, (0, 0))
        else:
            assert self._maze_normal is not None
            self.logical.blit(self._maze_normal, (0, 0))

        self._draw_hud(engine, bot_active)

        # Pellets
        for col, row in engine.maze.pellets:
            px = col * TILE_SIZE + 3
            py = row * TILE_SIZE + 3
            pygame.draw.rect(self.logical, COLOR_PELLET, (px, py, 2, 2))

        # Flashing power pellets
        show_power = (engine.tick // 10) % 2 == 0 or engine.state is GameState.READY
        if show_power:
            for col, row in engine.maze.power_pellets:
                cx = col * TILE_SIZE + 4
                cy = row * TILE_SIZE + 4
                pygame.draw.circle(self.logical, COLOR_PELLET, (cx, cy), 3)

        # Bonus fruit
        if engine.fruit_active:
            self._draw_fruit_sprite(
                engine.fruit_symbol, int(FRUIT_POS_PX[0]), int(FRUIT_POS_PX[1])
            )

        # Ghosts (hidden during late death animation & level clear)
        if engine.state not in (GameState.LEVEL_CLEAR, GameState.GAME_OVER) and not (
            engine.state is GameState.DYING and engine.state_timer < DYING_TICKS - 15
        ):
            for ghost in engine.ghosts.values():
                self._draw_ghost(ghost, engine)

        # Pac-Man
        if engine.state is GameState.DYING:
            progress = 1.0 - (engine.state_timer / max(1, DYING_TICKS))
            self._draw_pacman_dying(int(engine.pacman.x), int(engine.pacman.y), progress)
        elif engine.state is not GameState.GAME_OVER:
            phase = (engine.pacman.anim_tick // 3) % 4
            mouth_open = (0.04, 0.22, 0.36, 0.22)[phase] if engine.pacman.moving else 0.20
            self._draw_pacman_icon(
                int(engine.pacman.x), int(engine.pacman.y), 6, engine.pacman.direction, mouth_open
            )

        # Score popups
        for popup in engine.popups:
            self._draw_text(
                popup.text, int(popup.x), int(popup.y) - 4, COLOR_SCORE_POPUP, center=True
            )

        # Center status banners
        if engine.state is GameState.READY:
            self._draw_text("READY!", LOGICAL_WIDTH // 2, 160, COLOR_READY, center=True)
        elif engine.state is GameState.GAME_OVER:
            self._draw_text("GAME  OVER", LOGICAL_WIDTH // 2, 160, COLOR_GAME_OVER, center=True)
            self._draw_text("ENTER TO RESTART", LOGICAL_WIDTH // 2, 174, COLOR_WHITE, center=True)
        elif engine.state is GameState.PAUSED:
            self._draw_text("PAUSED", LOGICAL_WIDTH // 2, 160, COLOR_READY, center=True)

    def _draw_pacman_icon(
        self, cx: int, cy: int, radius: int, direction: Direction, mouth_frac: float
    ) -> None:
        pygame.draw.circle(self.logical, COLOR_PACMAN, (cx, cy), radius)
        if mouth_frac <= 0.05:
            return
        base_angle = {
            Direction.RIGHT: 0.0,
            Direction.DOWN: math.pi / 2.0,
            Direction.LEFT: math.pi,
            Direction.UP: -math.pi / 2.0,
            Direction.NONE: math.pi,
        }[direction]
        half_ang = mouth_frac * math.pi
        p1 = (cx, cy)
        p2 = (
            cx + int(round((radius + 2) * math.cos(base_angle - half_ang))),
            cy + int(round((radius + 2) * math.sin(base_angle - half_ang))),
        )
        p3 = (
            cx + int(round((radius + 2) * math.cos(base_angle + half_ang))),
            cy + int(round((radius + 2) * math.sin(base_angle + half_ang))),
        )
        pygame.draw.polygon(self.logical, COLOR_BLACK, [p1, p2, p3])

    def _draw_pacman_dying(self, cx: int, cy: int, progress: float) -> None:
        if progress >= 0.92:
            # Final pop burst
            for ang in range(0, 360, 45):
                rad = math.radians(ang)
                px = cx + int(round(5 * math.cos(rad)))
                py = cy + int(round(5 * math.sin(rad)))
                pygame.draw.line(self.logical, COLOR_PACMAN, (cx, cy), (px, py), 1)
            return
        radius = 6
        pygame.draw.circle(self.logical, COLOR_PACMAN, (cx, cy), radius)
        half_ang = min(math.pi, progress * math.pi * 1.1)
        pts = [(cx, cy)]
        steps = 8
        for i in range(steps + 1):
            a = -math.pi / 2.0 - half_ang + (2.0 * half_ang * i / steps)
            pts.append(
                (
                    cx + int(round((radius + 2) * math.cos(a))),
                    cy + int(round((radius + 2) * math.sin(a))),
                )
            )
        pygame.draw.polygon(self.logical, COLOR_BLACK, pts)

    def _draw_ghost(self, ghost: Ghost, engine: GameEngine) -> None:
        cx, cy = int(ghost.x), int(ghost.y)
        frame = (ghost.anim_tick // 8) % 2

        if ghost.mode is GhostMode.EATEN:
            self._draw_ghost_eyes(cx, cy, ghost.direction)
            return

        if ghost.mode is GhostMode.FRIGHTENED:
            flashing_white = engine.is_fright_flashing_white
            body_color = COLOR_FRIGHT_WHITE if flashing_white else COLOR_FRIGHT_BLUE
            face_color = COLOR_FRIGHT_FACE_WHITE if flashing_white else COLOR_FRIGHT_FACE_BLUE
            self._draw_ghost_silhouette(cx, cy, body_color, frame)
            # Frightened square eyes and wavy mouth
            pygame.draw.rect(self.logical, face_color, (cx - 3, cy - 2, 2, 2))
            pygame.draw.rect(self.logical, face_color, (cx + 1, cy - 2, 2, 2))
            for i in range(-4, 5, 2):
                my = cy + 2 + (1 if (i // 2) % 2 == 0 else 0)
                pygame.draw.rect(self.logical, face_color, (cx + i, my, 2, 1))
            return

        self._draw_ghost_body(cx, cy, GHOST_COLORS[ghost.name], ghost.direction, frame)

    def _draw_ghost_silhouette(
        self, cx: int, cy: int, color: tuple[int, int, int], frame: int
    ) -> None:
        # Rounded head + torso
        pygame.draw.circle(self.logical, color, (cx, cy - 1), 6)
        pygame.draw.rect(self.logical, color, (cx - 6, cy - 1, 13, 6))
        # Animated 3-tooth wavy skirt
        shift = 1 if frame == 0 else 0
        for sx in range(-5 + shift, 6, 4):
            pygame.draw.rect(self.logical, color, (cx + sx, cy + 5, 2, 2))

    def _draw_ghost_eyes(self, cx: int, cy: int, direction: Direction) -> None:
        ox = direction.dx
        oy = direction.dy
        for ex in (cx - 3, cx + 2):
            pygame.draw.rect(self.logical, COLOR_WHITE, (ex, cy - 3, 3, 4))
            pygame.draw.rect(self.logical, (0, 0, 220), (ex + 1 + ox, cy - 2 + oy, 2, 2))

    def _draw_ghost_body(
        self,
        cx: int,
        cy: int,
        color: tuple[int, int, int],
        direction: Direction,
        frame: int,
    ) -> None:
        self._draw_ghost_silhouette(cx, cy, color, frame)
        self._draw_ghost_eyes(cx, cy, direction)

    def _draw_fruit_sprite(self, symbol: str, cx: int, cy: int) -> None:
        if symbol == "cherry":
            pygame.draw.circle(self.logical, (255, 0, 0), (cx - 2, cy + 2), 3)
            pygame.draw.circle(self.logical, (255, 0, 0), (cx + 2, cy + 3), 3)
            pygame.draw.line(self.logical, (180, 120, 60), (cx - 2, cy - 1), (cx + 2, cy - 4), 1)
            pygame.draw.line(self.logical, (180, 120, 60), (cx + 2, cy), (cx + 2, cy - 4), 1)
        elif symbol == "strawberry":
            pygame.draw.circle(self.logical, (255, 30, 60), (cx, cy + 1), 4)
            pygame.draw.rect(self.logical, (0, 220, 80), (cx - 3, cy - 4, 6, 2))
            pygame.draw.rect(self.logical, COLOR_WHITE, (cx - 2, cy, 1, 1))
            pygame.draw.rect(self.logical, COLOR_WHITE, (cx + 1, cy + 2, 1, 1))
        elif symbol == "peach":
            pygame.draw.circle(self.logical, (255, 180, 60), (cx, cy + 1), 4)
            pygame.draw.rect(self.logical, (0, 200, 70), (cx, cy - 4, 3, 2))
        elif symbol == "apple":
            pygame.draw.circle(self.logical, (230, 20, 20), (cx, cy + 1), 4)
            pygame.draw.line(self.logical, (140, 90, 40), (cx, cy - 3), (cx + 1, cy - 5), 1)
            pygame.draw.rect(self.logical, (0, 200, 70), (cx + 1, cy - 5, 2, 2))
        elif symbol == "grapes":
            for gx, gy in [(-2, -1), (2, -1), (0, 1), (-2, 2), (2, 2), (0, 4)]:
                pygame.draw.circle(self.logical, (160, 80, 255), (cx + gx, cy + gy), 2)
            pygame.draw.rect(self.logical, (0, 200, 80), (cx - 1, cy - 4, 3, 2))
        elif symbol == "galaxian":
            pygame.draw.polygon(
                self.logical, (255, 255, 0), [(cx, cy - 4), (cx - 5, cy + 3), (cx + 5, cy + 3)]
            )
            pygame.draw.rect(self.logical, (255, 0, 0), (cx - 1, cy - 2, 3, 4))
            pygame.draw.rect(self.logical, (0, 120, 255), (cx - 4, cy + 1, 2, 3))
            pygame.draw.rect(self.logical, (0, 120, 255), (cx + 3, cy + 1, 2, 3))
        elif symbol == "bell":
            pygame.draw.circle(self.logical, (255, 230, 0), (cx, cy - 1), 4)
            pygame.draw.rect(self.logical, (255, 230, 0), (cx - 4, cy - 1, 9, 4))
            pygame.draw.rect(self.logical, (0, 220, 255), (cx - 3, cy + 3, 7, 2))
        else:  # key
            pygame.draw.circle(self.logical, (0, 220, 255), (cx, cy - 3), 3)
            pygame.draw.rect(self.logical, COLOR_WHITE, (cx - 1, cy, 2, 5))
            pygame.draw.rect(self.logical, COLOR_WHITE, (cx + 1, cy + 2, 2, 1))
            pygame.draw.rect(self.logical, COLOR_WHITE, (cx + 1, cy + 4, 2, 1))
