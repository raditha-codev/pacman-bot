#!/usr/bin/env python3
"""Pac-Man: play it yourself or watch the bot.

    python main.py            # title screen, then play with the arrow keys / WASD
    python main.py --bot      # watch the bot play
"""
from __future__ import annotations

import argparse
import json
import os
import time

import pygame

from pacman import game as G
from pacman import tables as T
from pacman.bot import Bot
from pacman.maze import DOWN, LEFT, RIGHT, UP
from pacman.render import H, W, Renderer
from pacman.sound import Sound

KEYS = {
    pygame.K_UP: UP, pygame.K_w: UP,
    pygame.K_LEFT: LEFT, pygame.K_a: LEFT,
    pygame.K_DOWN: DOWN, pygame.K_s: DOWN,
    pygame.K_RIGHT: RIGHT, pygame.K_d: RIGHT,
}
HIGH_SCORE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "highscore.json")
TICK = 1.0 / T.FPS
TITLE_DEMO_AFTER = 20 * T.FPS       # ticks on the title screen before the demo starts
DEMO_TICKS = 45 * T.FPS


def load_high_score() -> int:
    try:
        with open(HIGH_SCORE_FILE) as f:
            return int(json.load(f)["high_score"])
    except Exception:
        return 0


def save_high_score(score: int) -> None:
    try:
        with open(HIGH_SCORE_FILE, "w") as f:
            json.dump({"high_score": score}, f)
    except OSError:
        pass


class App:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        pygame.display.init()
        headless = os.environ.get("SDL_VIDEODRIVER") == "dummy"
        scale = args.scale
        if not scale:
            info = pygame.display.Info()
            scale = 3 if headless or info.current_h <= 0 else max(1, min(6, (info.current_h - 80) // H))
        self.scale = scale
        self.screen = pygame.display.set_mode((W * scale, H * scale))
        pygame.display.set_caption("Pac-Man")
        self.renderer = Renderer()
        self.sound = Sound(enabled=not args.mute)
        self.high_score = load_high_score()
        self.bot = Bot()
        self.bot_on = args.bot
        self.speed = args.speed
        self.paused = False
        self.intent = None              # the human's pending key press
        self.seed = args.seed if args.seed is not None else int(time.time())
        self.game: G.Game | None = None
        self.demo = False
        self.title_tick = 0
        self.over_tick = 0
        if args.bot or args.no_title:
            self.start_game()

    # ---------------------------------------------------------------- flow
    def start_game(self, demo: bool = False) -> None:
        self.game = G.Game(seed=self.seed, start_level=self.args.level, high_score=self.high_score)
        self.seed += 1
        self.demo = demo
        self.paused = False
        self.intent = None
        self.over_tick = 0
        self.bot = Bot()
        if demo:
            self.game.state_timer = G.READY_TICKS
        else:
            self.sound.play("start")

    def to_title(self) -> None:
        self._keep_high_score()
        self.game = None
        self.demo = False
        self.title_tick = 0
        self.sound.loop(None)

    def _keep_high_score(self) -> None:
        g = self.game
        if g is not None and not self.demo and g.high_score > self.high_score:
            self.high_score = g.high_score
            save_high_score(self.high_score)

    # --------------------------------------------------------------- input
    def on_key(self, key: int) -> bool:
        if key == pygame.K_ESCAPE or key == pygame.K_q:
            if self.game is None or key == pygame.K_q:
                return False
            self.to_title()
        elif key == pygame.K_m:
            self.sound.toggle_mute()
        elif self.game is None or self.demo:
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.bot_on = False
                self.start_game()
            elif key == pygame.K_b:
                self.bot_on = True
                self.start_game()
            elif self.demo:
                self.to_title()
        elif key == pygame.K_p:
            self.paused = not self.paused
            if self.paused:
                self.sound.loop(None)
        elif key == pygame.K_b:
            self.bot_on = not self.bot_on
            self.intent = None
        elif key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            self.speed = min(16, self.speed * 2)
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.speed = max(1, self.speed // 2)
        elif key in KEYS:
            self.intent = KEYS[key]
        elif key in (pygame.K_RETURN, pygame.K_SPACE) and self.game.over:
            self.to_title()
        return True

    # --------------------------------------------------------------- logic
    def step(self) -> None:
        """One 60 Hz logic tick."""
        g = self.game
        if g is None:
            self.title_tick += 1
            if self.title_tick >= TITLE_DEMO_AFTER:
                self.start_game(demo=True)
            return
        if self.paused:
            return
        if g.over:
            self.over_tick += 1
            if self.over_tick == 1:
                self._keep_high_score()
            if self.over_tick > (3 if self.demo else 5) * T.FPS and not self.args.bot:
                self.to_title()
            elif self.over_tick > 5 * T.FPS:
                self.start_game()               # --bot: keep playing new games
            return
        if self.demo or self.bot_on:
            intent = self.bot.choose(g)         # the bot presses the same "keys"
        else:
            intent, self.intent = self.intent, None
        g.tick(intent)
        if not self.demo:
            self.sound.handle(g.events)
            if g.state == G.PLAY and g.eat_pause == 0:
                self.sound.loop("fright" if g.fright_left > 0 else "siren")
            else:
                self.sound.loop(None)
        elif g.ticks > DEMO_TICKS:
            self.to_title()

    # -------------------------------------------------------------- render
    def draw(self) -> None:
        g = self.game
        if g is None:
            frame = self.renderer.draw_title(self.title_tick, self.high_score)
        else:
            label = "DEMO" if self.demo else ("BOT" if self.bot_on else "")
            if self.speed > 1 and label:
                label += f" X{self.speed}"
            overlay = "PAUSED" if self.paused else ""
            frame = self.renderer.draw_game(g, label, overlay)
            if self.demo and (self.renderer.frame // 30) % 2 == 0:
                self.renderer.text_center("PRESS ENTER TO START", 20, (255, 184, 81))
        if self.scale == 1:
            self.screen.blit(frame, (0, 0))
        else:
            pygame.transform.scale(frame, self.screen.get_size(), self.screen)
        pygame.display.flip()

    def run(self) -> None:
        clock = pygame.time.Clock()
        acc = 0.0
        frames = 0
        running = True
        fixed = self.args.frames > 0            # deterministic stepping for scripted runs
        while running:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.KEYDOWN:
                    running = self.on_key(ev.key) and running
            dt = TICK if fixed else min(0.1, clock.tick(T.FPS) / 1000.0)
            acc += dt * self.speed
            while acc >= TICK - 1e-9:
                acc -= TICK
                self.step()
            self.draw()
            frames += 1
            if fixed and frames >= self.args.frames:
                running = False
        self._keep_high_score()
        if self.args.screenshot:
            pygame.image.save(self.screen, self.args.screenshot)
        pygame.quit()


def main() -> None:
    ap = argparse.ArgumentParser(description="Arcade-faithful Pac-Man with an autonomous bot")
    ap.add_argument("--bot", action="store_true", help="watch the bot play (B toggles in game)")
    ap.add_argument("--seed", type=int, default=None, help="RNG seed (default: clock)")
    ap.add_argument("--level", type=int, default=1, help="starting level")
    ap.add_argument("--scale", type=int, default=0, help="integer window scale (default: fit screen)")
    ap.add_argument("--speed", type=int, default=1, help="logic ticks per frame multiplier")
    ap.add_argument("--mute", action="store_true", help="no sound")
    ap.add_argument("--no-title", action="store_true", help="skip the title screen")
    ap.add_argument("--frames", type=int, default=0, help="quit after this many frames (for scripts)")
    ap.add_argument("--screenshot", default="", help="save the last frame to this file on exit")
    App(ap.parse_args()).run()


if __name__ == "__main__":
    main()
