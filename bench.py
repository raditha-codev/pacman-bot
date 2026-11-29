"""Headless benchmark harness for evaluating the autonomous Pac-Man bot."""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from typing import Any

# Ensure headless SDL operation before any pygame import
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from pacman.bot import PacManBot
from pacman.constants import FPS
from pacman.engine import GameEngine, GameState

MAX_GAME_SECONDS = 10 * 60  # 10 minutes of simulated game time
MAX_GAME_TICKS = MAX_GAME_SECONDS * FPS  # 36,000 ticks


def run_single_game(seed: int, max_ticks: int = MAX_GAME_TICKS) -> dict[str, Any]:
    """Run one headless game to completion or `max_ticks` cap."""
    engine = GameEngine(seed=seed, start_in_attract=False)
    engine.start_new_game(seed=seed, skip_ready=True)
    bot = PacManBot()

    end_reason = "time_cap"
    while engine.tick < max_ticks:
        if engine.state is GameState.GAME_OVER:
            end_reason = "game_over"
            break
        if engine.state is GameState.PLAYING:
            intent = bot.choose_direction(engine.get_observation())
        else:
            intent = engine.pacman.direction
        engine.step(intent)

    total_deaths = sum(engine.deaths_per_level.values())
    return {
        "seed": seed,
        "score": engine.score,
        "level_reached": engine.level,
        "levels_cleared": engine.levels_cleared,
        "deaths": total_deaths,
        "deaths_per_level": {str(k): v for k, v in sorted(engine.deaths_per_level.items())},
        "game_ticks": engine.tick,
        "game_seconds": round(engine.tick / FPS, 2),
        "end_reason": end_reason,
    }


def run_benchmark(
    games: int = 20,
    seed: int = 1,
    max_ticks: int = MAX_GAME_TICKS,
    output_path: str = "bench_results.json",
) -> dict[str, Any]:
    """Run `games` headless games for seeds `seed..seed+games-1`, print table & save JSON."""
    t0 = time.perf_counter()
    per_game: list[dict[str, Any]] = []

    print(
        f"{'Seed':>5} | {'Score':>7} | {'Level':>5} | {'Cleared':>7} | {'Deaths':>6} | {'Time(s)':>7} | {'End':<10}"
    )
    print("-" * 66)

    for i in range(games):
        s = seed + i
        res = run_single_game(seed=s, max_ticks=max_ticks)
        per_game.append(res)
        print(
            f"{res['seed']:>5} | {res['score']:>7} | {res['level_reached']:>5} | "
            f"{res['levels_cleared']:>7} | {res['deaths']:>6} | {res['game_seconds']:>7.1f} | "
            f"{res['end_reason']:<10}",
            flush=True,
        )

    scores = [g["score"] for g in per_game]
    cleared = [g["levels_cleared"] for g in per_game]
    reached_l2 = sum(1 for g in per_game if g["level_reached"] >= 2)

    deaths_by_level: dict[int, int] = {}
    for g in per_game:
        for lvl_str, count in g["deaths_per_level"].items():
            lvl = int(lvl_str)
            deaths_by_level[lvl] = deaths_by_level.get(lvl, 0) + count

    summary = {
        "games": games,
        "start_seed": seed,
        "max_game_seconds": max_ticks / FPS,
        "mean_score": round(statistics.mean(scores), 2) if scores else 0.0,
        "median_score": round(statistics.median(scores), 2) if scores else 0.0,
        "best_score": max(scores) if scores else 0,
        "mean_levels_cleared": round(statistics.mean(cleared), 2) if cleared else 0.0,
        "deaths_per_level": {str(k): v for k, v in sorted(deaths_by_level.items())},
        "mean_deaths_per_level": {
            str(k): round(v / games, 2) for k, v in sorted(deaths_by_level.items())
        },
        "games_reaching_level_2_plus": reached_l2,
        "pct_reaching_level_2_plus": round(100.0 * reached_l2 / games, 1) if games else 0.0,
        "wall_seconds": round(time.perf_counter() - t0, 2),
    }

    print("\nSummary")
    print("-" * 66)
    print(f"Games:                {summary['games']} (seeds {seed}..{seed + games - 1})")
    print(f"Mean score:           {summary['mean_score']:.1f}")
    print(f"Median score:         {summary['median_score']:.1f}")
    print(f"Best score:           {summary['best_score']}")
    print(f"Mean levels cleared:  {summary['mean_levels_cleared']:.2f}")
    print(
        f"Reached level 2+:     {summary['games_reaching_level_2_plus']}/{games} "
        f"({summary['pct_reaching_level_2_plus']:.1f}%)"
    )
    print(f"Deaths per level:     {summary['deaths_per_level']}")
    print(f"Wall time:            {summary['wall_seconds']:.2f}s")

    payload = {"summary": summary, "games": per_game}
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"\nSaved results to {output_path}")
    return payload


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Headless Pac-Man bot benchmark")
    parser.add_argument("--games", type=int, default=20, help="Number of games to run (default: 20)")
    parser.add_argument("--seed", type=int, default=1, help="Starting RNG seed (default: 1)")
    parser.add_argument(
        "--output", type=str, default="bench_results.json", help="Output JSON path (default: bench_results.json)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    run_benchmark(games=args.games, seed=args.seed, output_path=args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
