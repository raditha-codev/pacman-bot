"""Play Pac-Man (human or bot). Usage: python main.py [--bot] [--seed N] [--scale N] [--mute]"""
import argparse
import json
import os

import pygame

from pacman.game import Game, ATTRACT, GAME_OVER
from pacman.maze import SCREEN_W, SCREEN_H, UP, DOWN, LEFT, RIGHT
from pacman.render import Renderer
from pacman.sound import Sound
from pacman.bot import Bot

KEYS = {pygame.K_UP: UP, pygame.K_w: UP, pygame.K_DOWN: DOWN, pygame.K_s: DOWN,
        pygame.K_LEFT: LEFT, pygame.K_a: LEFT, pygame.K_RIGHT: RIGHT, pygame.K_d: RIGHT}
HS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.json")
TICK_MS = 1000.0 / 60.0


def load_high():
    try:
        with open(HS_FILE) as f:
            return int(json.load(f).get("high_score", 0))
    except Exception:
        return 0


def save_high(v):
    try:
        with open(HS_FILE, "w") as f:
            json.dump({"high_score": v}, f)
    except OSError:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bot", action="store_true", help="let the bot play")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--scale", type=int, default=0, help="integer scale (default: fit screen)")
    ap.add_argument("--mute", action="store_true")
    ap.add_argument("--frames", type=int, default=0, help="quit after N logic ticks (testing)")
    ap.add_argument("--screenshot", default="", help="save a screenshot on exit")
    args = ap.parse_args()

    pygame.init()
    scale = args.scale
    if scale <= 0:
        info = pygame.display.Info()
        h = info.current_h or 864
        scale = max(1, min(4, (h - 80) // SCREEN_H))
    window = pygame.display.set_mode((SCREEN_W * scale, SCREEN_H * scale))
    pygame.display.set_caption("Pac-Man")
    renderer = Renderer(scale)
    sound = Sound(enabled=not args.mute and os.environ.get("SDL_AUDIODRIVER") != "dummy")
    game = Game(seed=args.seed)
    game.high_score = load_high()
    bot = Bot()
    bot_on = args.bot
    clock = pygame.time.Clock()
    acc = 0.0
    ticks = 0
    intent = None
    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key in KEYS:
                    intent = KEYS[ev.key]
                elif ev.key == pygame.K_p and game.state != ATTRACT:
                    game.paused = not game.paused
                elif ev.key == pygame.K_b:
                    bot_on = not bot_on
                    bot = Bot()
                elif ev.key == pygame.K_m:
                    sound.enabled = False
                    pygame.mixer.stop()
                elif ev.key in (pygame.K_RETURN, pygame.K_SPACE) and game.state in (ATTRACT, GAME_OVER):
                    game.start_game()
        if game.state == ATTRACT and bot_on and game.state_timer > 120:
            game.start_game()
        acc += clock.tick(60) if not args.frames else TICK_MS
        steps = 0
        while acc >= TICK_MS and steps < 5:
            acc -= TICK_MS
            steps += 1
            if bot_on and not game.paused:
                intent = bot.decide(game.observe())
            game.tick(intent)
            sound.update(game)
            ticks += 1
        renderer.draw(game, bot_on)
        renderer.present(window)
        pygame.display.flip()
        if args.frames and ticks >= args.frames:
            running = False
    save_high(game.high_score)
    if args.screenshot:
        pygame.image.save(renderer.surface, args.screenshot)
    pygame.quit()


if __name__ == "__main__":
    main()
