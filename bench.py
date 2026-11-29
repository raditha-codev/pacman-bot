import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean, median

from pacman.bot import Bot
from pacman.constants import TICK_RATE
from pacman.game import Game, GameEvent, Phase
from pacman.view import observe


TICK_CAP = 10 * 60 * TICK_RATE
DEATHS_PER_LEVEL_DEFINITION = (
    "total deaths / total levels played, counting the last level entered in each game"
)


@dataclass(frozen=True)
class GameResult:
    seed: int
    score: int
    level_reached: int
    levels_cleared: int
    deaths: int
    ticks: int
    end_reason: str


def run_game(seed: int, tick_cap: int = TICK_CAP) -> GameResult:
    game, bot = Game(seed), Bot()
    deaths = 0
    while game.ticks < tick_cap and game.phase is not Phase.GAME_OVER:
        game.step(bot.choose(observe(game)))
        deaths += GameEvent.DEATH in game.events
    return GameResult(
        seed, game.score, game.level, game.levels_cleared, deaths, game.ticks,
        "game_over" if game.phase is Phase.GAME_OVER else "tick_cap",
    )


def summarize(results: list[GameResult]) -> dict:
    scores = [row.score for row in results]
    deaths = sum(row.deaths for row in results)
    levels = sum(row.level_reached for row in results)
    return {
        "mean_score": mean(scores),
        "median_score": median(scores),
        "best_score": max(scores),
        "mean_levels_cleared": mean(row.levels_cleared for row in results),
        "total_deaths": deaths,
        "total_levels_played": levels,
        "deaths_per_level": deaths / levels,
        "deaths_per_level_definition": DEATHS_PER_LEVEL_DEFINITION,
        "games_reached_level_2_plus": sum(row.level_reached >= 2 for row in results),
    }


def run_benchmark(games: int, seed: int, jobs: int) -> list[GameResult]:
    seeds = range(seed, seed + games)
    if jobs == 1 or games == 1:
        return [run_game(game_seed) for game_seed in seeds]
    with ProcessPoolExecutor(max_workers=min(jobs, games)) as pool:
        return list(pool.map(run_game, seeds))


def print_results(results: list[GameResult], summary: dict) -> None:
    print(f"{'Seed':>6} {'Score':>8} {'Level':>6} {'Cleared':>7} {'Deaths':>6} {'Ticks':>7}  End reason")
    for row in results:
        print(
            f"{row.seed:>6} {row.score:>8} {row.level_reached:>6} {row.levels_cleared:>7} "
            f"{row.deaths:>6} {row.ticks:>7}  {row.end_reason}"
        )
    print(f"Mean score: {summary['mean_score']:,.1f}")
    print(f"Median score: {summary['median_score']:,.1f}")
    print(f"Best score: {summary['best_score']:,}")
    print(f"Mean levels cleared: {summary['mean_levels_cleared']:.2f}")
    print(
        f"Deaths per level: {summary['deaths_per_level']:.3f} "
        f"({summary['total_deaths']} / {summary['total_levels_played']}; {DEATHS_PER_LEVEL_DEFINITION})"
    )
    print(f"Games reaching level 2+: {summary['games_reached_level_2_plus']}/{len(results)}")


def _positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark the Pac-Man bot without graphics or audio.")
    parser.add_argument("--games", type=_positive_int, default=20)
    parser.add_argument("--seed", type=int, default=1, help="first seed; later games use successive seeds")
    parser.add_argument("--jobs", type=_positive_int, default=1, help="worker processes")
    parser.add_argument("--output", type=Path, default=Path("bench_results.json"), help="JSON result path")
    args = parser.parse_args()
    results = run_benchmark(args.games, args.seed, args.jobs)
    summary = summarize(results)
    print_results(results, summary)
    args.output.write_text(
        json.dumps(
            {"seed": args.seed, "tick_cap": TICK_CAP, "games": [asdict(row) for row in results], "summary": summary},
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
