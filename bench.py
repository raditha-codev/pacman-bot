#!/usr/bin/env python3
"""Headless deterministic bot benchmark."""

import argparse
import json
import statistics

from pacman.bot import Bot
from pacman.constants import FPS
from pacman.game import Game, write_json


def run_game(seed, cap_seconds=600):
    game = Game(seed=seed, autostart=True, persist_high_score=False)
    bot = Bot(game.maze)
    cap_ticks = int(cap_seconds * FPS)
    while game.state != "game_over" and game.tick_count < cap_ticks:
        game.tick(bot.choose(game.visible_state()))
    return game.result_summary(game.tick_count / FPS)


def summarize(results):
    scores = [r["score"] for r in results]
    levels = [r["levels_cleared"] for r in results]
    deaths_by_level = {}
    for r in results:
        for level, count in r["deaths_by_level"].items():
            deaths_by_level[level] = deaths_by_level.get(level, 0) + count
    return {
        "games": len(results),
        "mean_score": statistics.mean(scores) if scores else 0,
        "median_score": statistics.median(scores) if scores else 0,
        "best_score": max(scores) if scores else 0,
        "mean_levels_cleared": statistics.mean(levels) if levels else 0,
        "deaths_per_level": dict(sorted(deaths_by_level.items(), key=lambda kv: int(kv[0]))),
        "reached_level_2_plus": sum(1 for r in results if r["level"] >= 2 or r["levels_cleared"] >= 1),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--cap-minutes", type=float, default=10.0)
    parser.add_argument("--output", default="bench_results.json")
    args = parser.parse_args()

    cap_seconds = args.cap_minutes * 60
    results = []
    print(f"{'seed':>4} {'score':>8} {'level':>5} {'cleared':>7} {'deaths':>6} {'time':>8} {'state':>9}")
    for seed in range(args.seed, args.seed + args.games):
        result = run_game(seed, cap_seconds)
        results.append(result)
        state = "over" if result["game_over"] else "capped"
        print(
            f"{seed:>4} {result['score']:>8} {result['level']:>5} "
            f"{result['levels_cleared']:>7} {result['deaths']:>6} "
            f"{result['elapsed_seconds']:>7.1f}s {state:>9}"
        )
    summary = summarize(results)
    print("\nSummary")
    print(f"  mean score:            {summary['mean_score']:.1f}")
    print(f"  median score:          {summary['median_score']:.1f}")
    print(f"  best score:            {summary['best_score']}")
    print(f"  mean levels cleared:   {summary['mean_levels_cleared']:.2f}")
    print(f"  deaths per level:      {summary['deaths_per_level']}")
    print(f"  reached level 2+:      {summary['reached_level_2_plus']}/{len(results)}")
    payload = {"summary": summary, "games": results}
    write_json(args.output, payload)
    print(f"\nWrote {args.output}")


if __name__ == "__main__":
    main()
