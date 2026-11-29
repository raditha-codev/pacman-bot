"""Playable 1980 arcade Pac-Man frontend (human and autonomous bot modes)."""

from __future__ import annotations

import argparse
import sys

import pygame

from pacman.constants import (
    FPS,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    Direction,
)
from pacman.engine import GameEngine, GameState
from pacman.renderer import Renderer
from pacman.sound import SoundManager

KEY_TO_DIR: dict[int, Direction] = {
    pygame.K_UP: Direction.UP,
    pygame.K_w: Direction.UP,
    pygame.K_DOWN: Direction.DOWN,
    pygame.K_s: Direction.DOWN,
    pygame.K_LEFT: Direction.LEFT,
    pygame.K_a: Direction.LEFT,
    pygame.K_RIGHT: Direction.RIGHT,
    pygame.K_d: Direction.RIGHT,
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="1980 Arcade Pac-Man (Human or Bot)")
    parser.add_argument("--bot", action="store_true", help="Start with the autonomous bot controlling Pac-Man")
    parser.add_argument("--seed", type=int, default=1, help="RNG seed for deterministic replay (default: 1)")
    parser.add_argument("--scale", type=int, default=3, help="Integer display scale factor (default: 3)")
    parser.add_argument("--fps", type=int, default=FPS, help="Render/tick FPS cap (default: 60)")
    parser.add_argument("--no-sound", action="store_true", help="Disable synthesized sound effects")
    return parser.parse_args(argv)


def run_app(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    pygame.init()
    screen = pygame.display.set_mode(
        (LOGICAL_WIDTH * args.scale, LOGICAL_HEIGHT * args.scale),
        pygame.RESIZABLE,
    )
    pygame.display.set_caption("PAC-MAN (1980 Arcade)")

    clock = pygame.time.Clock()
    renderer = Renderer(scale=args.scale)
    sound = SoundManager(enabled=not args.no_sound)
    engine = GameEngine(seed=args.seed, start_in_attract=not args.bot)
    bot_active = bool(args.bot)

    # Lazy import so main.py works cleanly with pacman.bot
    from pacman.bot import PacManBot

    bot = PacManBot()
    if bot_active:
        engine.start_new_game(seed=args.seed, skip_ready=False)

    held_dir = Direction.NONE
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif event.key == pygame.K_p:
                    engine.toggle_pause()
                elif event.key == pygame.K_b:
                    bot_active = not bot_active
                    if bot_active and engine.state in (GameState.ATTRACT, GameState.GAME_OVER):
                        engine.start_new_game(seed=args.seed, skip_ready=False)
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if engine.state in (GameState.ATTRACT, GameState.GAME_OVER):
                        engine.start_new_game(seed=args.seed, skip_ready=False)
                elif event.key in KEY_TO_DIR:
                    held_dir = KEY_TO_DIR[event.key]

        if engine.state is GameState.PLAYING and bot_active:
            intent = bot.choose_direction(engine.get_observation())
        else:
            # Also poll currently pressed keys for responsive human control
            keys = pygame.key.get_pressed()
            intent = held_dir
            for k, d in KEY_TO_DIR.items():
                if keys[k]:
                    intent = d
                    break

        engine.step(intent)
        sound.handle_events(engine.pop_events())
        renderer.render(engine, screen, bot_active=bot_active)
        pygame.display.flip()
        clock.tick(args.fps)

    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(run_app())
