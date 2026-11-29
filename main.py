"""Entry point: run the game with a human or the bot.

    python main.py            # human control
    python main.py --bot      # bot control from the start
    python main.py --seed 7   # deterministic seed

Press B during play to toggle between human and bot control.
Arrow keys / WASD steer Pac-Man; P pauses; Q quits.
"""
from __future__ import annotations

import argparse
import os

os.environ.setdefault("SDL_VIDEODRIVER", os.environ.get("SDL_VIDEODRIVER", "dummy"))

import pygame

from pacman.game import Game, READY
from pacman.bot import Bot
from pacman.render import Renderer
from pacman.audio import Audio
from pacman.constants import FPS

_KEY_DIRS = {
    pygame.K_UP: "up", pygame.K_w: "up", pygame.K_W: "up",
    pygame.K_DOWN: "down", pygame.K_s: "down", pygame.K_S: "down",
    pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_A: "left",
    pygame.K_RIGHT: "right", pygame.K_d: "right", pygame.K_D: "right",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", action="store_true", help="let the bot play")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--scale", type=int, default=3)
    ap.add_argument("--headless", action="store_true", help="no window (still renders nothing)")
    args = ap.parse_args()

    headless = args.headless or os.environ.get("SDL_VIDEODRIVER") == "dummy"
    game = Game(seed=args.seed, level=args.level)
    bot = Bot(seed=args.seed)
    bot.attach(game)
    game.start_game()
    renderer = Renderer(scale=args.scale, headless=headless)
    audio = Audio()

    bot_control = args.bot
    clock = pygame.time.Clock() if not headless else None
    frame = 0
    acc = 0.0
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0 if clock else 1.0 / FPS
        acc += dt
        step = 1.0 / FPS
        n = 0
        while acc >= step and n < 5:
            # input
            for event in pygame.event.get() if not headless else []:
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        running = False
                    elif event.key == pygame.K_p:
                        game.paused = not game.paused
                    elif event.key == pygame.K_b:
                        bot_control = not bot_control
                    elif event.key in _KEY_DIRS and not bot_control:
                        game.set_pacman_direction(_KEY_DIRS[event.key])
            if bot_control:
                d = bot.decide()
                if d:
                    game.set_pacman_direction(d)
            game.update()
            acc -= step
            n += 1
            frame += 1
        if game.state == "gameover" and frame % 120 == 0:
            pass
        renderer.draw(game, frame)
        if headless and game.state == "gameover":
            break
    pygame.quit()


if __name__ == "__main__":
    main()
