#!/usr/bin/env python3
"""Headless benchmark: the bot plays N seeded games and the results are tabulated."""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from pacman import tables as T
from pacman.bot import Bot
from pacman.game import Game

MAX_GAME_SECONDS = 600


def play(seed: int, max_ticks: int = MAX_GAME_SECONDS * T.FPS) -> dict:
    game, bot = Game(seed=seed), Bot()
    start = time.perf_counter()
    while not game.over and game.ticks < max_ticks:
        game.tick(bot.choose(game))
    return {
        "seed": seed,
        "score": game.score,
        "level_reached": game.level,
        "levels_cleared": game.levels_cleared,
        "deaths": game.deaths,
        "lives_left": game.lives,
        "game_seconds": round(game.ticks / T.FPS, 1),
        "ended": "game over" if game.over else "time cap",
        "wall_seconds": round(time.perf_counter() - start, 1),
    }


def summarize(rows: list[dict]) -> dict:
    scores = [r["score"] for r in rows]
    levels_played = sum(r["level_reached"] for r in rows)
    return {
        "games": len(rows),
        "mean_score": round(statistics.mean(scores), 1),
        "median_score": statistics.median(scores),
        "best_score": max(scores),
        "mean_levels_cleared": round(statistics.mean(r["levels_cleared"] for r in rows), 2),
        "deaths_per_level": round(sum(r["deaths"] for r in rows) / levels_played, 3),
        "games_reaching_level_2": sum(r["level_reached"] >= 2 for r in rows),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1, help="first seed; games use seed..seed+games-1")
    ap.add_argument("--jobs", type=int, default=0, help="worker processes (0 = all cores)")
    ap.add_argument("--max-seconds", type=int, default=MAX_GAME_SECONDS,
                    help="cap on game time per game")
    ap.add_argument("--out", default="bench_results.json")
    args = ap.parse_args()

    seeds = list(range(args.seed, args.seed + args.games))
    jobs = args.jobs or os.cpu_count() or 1
    if jobs > 1 and len(seeds) > 1:
        from functools import partial
        from multiprocessing import Pool
        with Pool(min(jobs, len(seeds))) as pool:
            rows = pool.map(partial(play, max_ticks=args.max_seconds * T.FPS), seeds, chunksize=1)
    else:
        rows = [play(s, args.max_seconds * T.FPS) for s in seeds]

    print(f"{'seed':>4} {'score':>8} {'level':>5} {'cleared':>7} {'deaths':>6} {'lives':>5} "
          f"{'time(s)':>8}  ended")
    for r in rows:
        print(f"{r['seed']:>4} {r['score']:>8} {r['level_reached']:>5} {r['levels_cleared']:>7} "
              f"{r['deaths']:>6} {r['lives_left']:>5} {r['game_seconds']:>8}  {r['ended']}")
    s = summarize(rows)
    print()
    print(f"games                : {s['games']} (seeds {seeds[0]}..{seeds[-1]}, "
          f"cap {args.max_seconds} s of game time)")
    print(f"mean score           : {s['mean_score']}")
    print(f"median score         : {s['median_score']}")
    print(f"best score           : {s['best_score']}")
    print(f"mean levels cleared  : {s['mean_levels_cleared']}")
    print(f"deaths per level     : {s['deaths_per_level']}")
    print(f"games reaching lvl 2+: {s['games_reaching_level_2']}/{s['games']}")
    with open(args.out, "w") as f:
        json.dump({"args": {"games": args.games, "seed": args.seed,
                            "max_seconds": args.max_seconds},
                   "summary": s, "games": rows}, f, indent=2)
        f.write("\n")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
