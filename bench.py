"""Headless benchmark: python bench.py --games 20 --seed 1"""
import argparse
import json
import os
import statistics
import time
from multiprocessing import Pool

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from pacman.game import Game, GAME_OVER, ATTRACT  # noqa: E402
from pacman.bot import Bot  # noqa: E402

CAP_FRAMES = 10 * 60 * 60  # 10 minutes of game time at 60 Hz


def play(seed, cap=CAP_FRAMES):
    game = Game(seed=seed)
    game.start_game()
    bot = Bot()
    t = time.time()
    while game.frame < cap and game.state not in (GAME_OVER, ATTRACT):
        game.tick(bot.decide(game.observe()))
    return {"seed": seed, "score": game.score, "level": game.level,
            "levels_cleared": game.levels_cleared, "deaths": game.deaths,
            "lives_left": game.lives if game.state != GAME_OVER else 0,
            "frames": game.frame, "game_over": game.state in (GAME_OVER, ATTRACT),
            "wall_seconds": round(time.time() - t, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", default="bench_results.json")
    args = ap.parse_args()
    seeds = list(range(args.seed, args.seed + args.games))
    with Pool(max(1, min(args.jobs, len(seeds)))) as pool:
        results = pool.map(play, seeds)
    print(f"{'seed':>5} {'score':>7} {'level':>5} {'cleared':>7} {'deaths':>6} {'time':>6}  end")
    for r in results:
        end = "game over" if r["game_over"] else "time cap"
        print(f"{r['seed']:>5} {r['score']:>7} {r['level']:>5} {r['levels_cleared']:>7} "
              f"{r['deaths']:>6} {r['frames'] / 60:>5.0f}s  {end}")
    scores = [r["score"] for r in results]
    cleared = sum(r["levels_cleared"] for r in results)
    deaths = sum(r["deaths"] for r in results)
    summary = {
        "games": len(results), "seed_start": args.seed,
        "mean_score": round(statistics.mean(scores), 1),
        "median_score": statistics.median(scores),
        "best_score": max(scores),
        "mean_levels_cleared": round(cleared / len(results), 2),
        "deaths_per_level": round(deaths / max(1, sum(r["levels_cleared"] + 1 for r in results)), 3),
        "games_reaching_level_2": sum(1 for r in results if r["level"] >= 2),
    }
    print()
    for k, v in summary.items():
        print(f"{k:>24}: {v}")
    with open(args.out, "w") as f:
        json.dump({"summary": summary, "games": results}, f, indent=2)


if __name__ == "__main__":
    main()
