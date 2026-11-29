import argparse
from pathlib import Path

import pygame

from pacman.bot import Bot
from pacman.constants import SCREEN_HEIGHT, SCREEN_WIDTH, TICK_RATE, Direction, Mode
from pacman.game import Game, Phase
from pacman.render import Renderer
from pacman.sound import SoundBank
from pacman.view import observe


HIGH_SCORE_PATH = Path.home() / ".pacman_fusion_highscore"
_STEP_SECONDS = 1 / TICK_RATE
_DIRECTION_KEYS = {
    pygame.K_UP: Direction.UP, pygame.K_w: Direction.UP,
    pygame.K_LEFT: Direction.LEFT, pygame.K_a: Direction.LEFT,
    pygame.K_DOWN: Direction.DOWN, pygame.K_s: Direction.DOWN,
    pygame.K_RIGHT: Direction.RIGHT, pygame.K_d: Direction.RIGHT,
}


def _load_high_score(path: Path) -> int:
    try:
        return max(0, int(path.read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        return 0


def _save_high_score(path: Path, score: int) -> None:
    try:
        path.write_text(f"{score}\n", encoding="utf-8")
    except OSError:
        pass


def run(*, seed: int, scale: int, bot_enabled: bool) -> None:
    pygame.display.init()
    window = pygame.display.set_mode((SCREEN_WIDTH * scale, SCREEN_HEIGHT * scale))
    pygame.display.set_caption("Pac-Man")
    surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    renderer = Renderer()
    sounds = SoundBank()
    bot = Bot()
    clock = pygame.time.Clock()
    saved_score = high_score = _load_high_score(HIGH_SCORE_PATH)
    game = Game(seed, high_score=high_score) if bot_enabled else None
    if game is not None:
        sounds.play("intro")

    accumulator = title_elapsed = 0.0
    paused = False
    pending_intent = None
    running = True
    try:
        while running:
            elapsed = min(clock.tick(120) / 1000, 0.25)
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    running = False
                if event.type != pygame.KEYDOWN:
                    continue
                if event.key == pygame.K_RETURN and (game is None or game.phase is Phase.GAME_OVER):
                    game = Game(seed, high_score=high_score)
                    paused = False
                    pending_intent = None
                    accumulator = 0.0
                    sounds.play("intro")
                elif event.key == pygame.K_p and game is not None and game.phase is not Phase.GAME_OVER:
                    paused = not paused
                    accumulator = 0.0
                elif event.key == pygame.K_b:
                    bot_enabled = not bot_enabled
                    pending_intent = None
                elif event.key in _DIRECTION_KEYS and not bot_enabled and not paused:
                    pending_intent = _DIRECTION_KEYS[event.key]
            if not running:
                break

            if game is None:
                title_elapsed += elapsed
                renderer.title(surface, high_score, bot=bot_enabled, tick=int(title_elapsed * TICK_RATE))
            else:
                if not paused and game.phase is not Phase.GAME_OVER:
                    accumulator += elapsed
                    while accumulator >= _STEP_SECONDS:
                        intent = bot.choose(observe(game)) if bot_enabled else pending_intent
                        pending_intent = None
                        game.step(intent)
                        for game_event in game.events:
                            sounds.play_event(game_event)
                        accumulator -= _STEP_SECONDS
                        if game.phase is Phase.GAME_OVER:
                            break
                    high_score = game.high_score
                sounds.sync_frightened(
                    not paused and game.phase is Phase.PLAYING and game.mode is Mode.FRIGHTENED
                )
                renderer.draw(surface, game, paused=paused, bot=bot_enabled)
            pygame.transform.scale(surface, window.get_size(), window)
            pygame.display.flip()
    finally:
        if high_score > saved_score:
            _save_high_score(HIGH_SCORE_PATH, high_score)
        pygame.quit()


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("scale must be a positive integer")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Play Pac-Man.")
    parser.add_argument("--seed", type=int, default=0, help="game RNG seed")
    parser.add_argument("--scale", type=_positive_int, default=3, help="integer window scale (default: 3)")
    parser.add_argument("--bot", action="store_true", help="start under bot control")
    args = parser.parse_args()
    run(seed=args.seed, scale=args.scale, bot_enabled=args.bot)


if __name__ == "__main__":
    main()
