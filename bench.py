"""Headless benchmark: run the bot through many seeded games.

    python bench.py --games 20 --seed 1

Each game is capped at 10 minutes of game time (600 s * 60 ticks).  Prints a
per-game table plus summary statistics and writes bench_results.json.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time

from pacman.game import Game, GAME_OVER
from pacman.bot import Bot
from pacman.constants import FPS

MAX_TICKS = 10 * 60 * FPS          # 10 minutes of game time


def run_game(seed: int, max_ticks: int = MAX_TICKS):
    game = Game(seed=seed)
    bot = Bot(seed=seed)
    bot.attach(game)
    game.start_game()
    ticks = 0
    while game.state != GAME_OVER and ticks < max_ticks:
        d = bot.decide()
        if d:
            game.set_pacman_direction(d)
        game.update()
        ticks += 1
    levels_cleared = max(0, game.level - 1)
    return {
        "seed": seed,
        "score": game.score,
        "level": game.level,
        "levels_cleared": levels_cleared,
        "deaths": game.deaths,
        "lives": game.lives,
        "pellets_eaten": game.pellets_eaten(),
        "high_score": game.high_score,
        "ticks": ticks,
        "reached_level2": game.level >= 2,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max-seconds", type=float, default=600.0,
                    help="per-game cap in game-seconds")
    ap.add_argument("--out", default="bench_results.json")
    args = ap.parse_args()

    max_ticks = int(args.max_seconds * FPS)
    results = []
    t0 = time.time()
    for i in range(args.games):
        seed = args.seed + i
        r = run_game(seed, max_ticks)
        results.append(r)
        print(f"game {i+1:2d} seed {seed:3d}  score {r['score']:6d}  "
              f"level {r['level']:2d}  cleared {r['levels_cleared']}  "
              f"deaths {r['deaths']}  pellets {r['pellets_eaten']:3d}  "
              f"ticks {r['ticks']}")

    scores = [r["score"] for r in results]
    levels = [r["level"] for r in results]
    cleared = [r["levels_cleared"] for r in results]
    deaths = [r["deaths"] for r in results]
    levels_played = sum(levels) or 1
    total_deaths = sum(deaths)
    reached2 = sum(1 for r in results if r["reached_level2"])

    summary = {
        "games": args.games,
        "seed_start": args.seed,
        "max_seconds_per_game": args.max_seconds,
        "mean_score": statistics.mean(scores),
        "median_score": statistics.median(scores),
        "best_score": max(scores),
        "worst_score": min(scores),
        "mean_levels_cleared": statistics.mean(cleared),
        "mean_level_reached": statistics.mean(levels),
        "deaths_per_level": total_deaths / levels_played,
        "games_reached_level2": reached2,
        "games_reached_level2_pct": 100.0 * reached2 / args.games,
        "wall_seconds": round(time.time() - t0, 3),
    }

    print("\n=== SUMMARY ===")
    for k, v in summary.items():
        if isinstance(v, float):
            print(f"  {k:28s} {v:.3f}")
        else:
            print(f"  {k:28s} {v}")

    with open(args.out, "w") as f:
        json.dump({"summary": summary, "games": results}, f, indent=2)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
