#!/usr/bin/env python3
"""Run the arcade Pac-Man recreation."""

import argparse
import os

import pygame

from pacman.bot import Bot
from pacman.constants import DOWN, FPS, LEFT, RIGHT, UP
from pacman.game import Game
from pacman.render import Renderer

KEY_DIRECTIONS = {
    pygame.K_UP: UP,
    pygame.K_w: UP,
    pygame.K_LEFT: LEFT,
    pygame.K_a: LEFT,
    pygame.K_DOWN: DOWN,
    pygame.K_s: DOWN,
    pygame.K_RIGHT: RIGHT,
    pygame.K_d: RIGHT,
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bot", action="store_true", help="watch the autonomous bot play")
    parser.add_argument("--seed", type=int, default=1, help="deterministic game seed")
    parser.add_argument("--scale", type=int, default=2, help="integer window scale")
    parser.add_argument("--mute", action="store_true", help="disable synthesized audio")
    args = parser.parse_args()

    game = Game(seed=args.seed, autostart=args.bot)
    renderer = Renderer(game, scale=max(1, args.scale), sound=not args.mute)
    bot = Bot(game.maze)
    bot_enabled = args.bot
    clock = pygame.time.Clock()
    accumulator = 0.0
    running = True

    if args.bot:
        renderer.sound.play("start")

    while running:
        frame_seconds = min(0.1, clock.tick(FPS) / 1000.0)
        accumulator += frame_seconds
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in KEY_DIRECTIONS and not bot_enabled:
                    game.set_input(KEY_DIRECTIONS[event.key])
                elif event.key == pygame.K_RETURN and game.state in {"attract", "game_over"}:
                    game.start_game()
                    renderer.sound.play("start")
                elif event.key == pygame.K_b:
                    bot_enabled = not bot_enabled
                elif event.key == pygame.K_p:
                    game.toggle_pause()

        while accumulator >= 1.0 / FPS:
            accumulator -= 1.0 / FPS
            direction = bot.choose(game.visible_state()) if bot_enabled else None
            game.tick(direction)

        renderer.draw()

    pygame.quit()


if __name__ == "__main__":
    main()
