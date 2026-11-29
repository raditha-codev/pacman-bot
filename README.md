# pacman-bot

An arcade-faithful Pac-Man recreation in Python/pygame, plus an autonomous bot that plays it. All maze art and audio are generated in code; no ROM graphics, ROM sounds, or other copyrighted assets are used.

Behavioral references used:

- Jamey Pittman's [Pac-Man Dossier](https://pacman.holenet.info/) — primary source for speed tables, scatter/chase timing, the ghost house, Elroy, fruit, and cornering.
- Chad Birch's [Understanding Pac-Man Ghost Behavior](https://web.archive.org/web/20191223204100/http://gameinternals.com/understanding-pac-man-ghost-behavior) — cross-check for ghost targeting and modes.
- Shaun Williams' GPL-3.0 JavaScript remake — consulted only as a high-level behavioral cross-check. No code or data files were copied.

The two text references are consistent on the mechanics implemented here. Where implementation precision differs from the Dossier (notably the arcade's memory-value PRNG and exact sub-tile decision timing), the difference is listed as a limitation rather than silently treated as exact.

## Setup

Requires Python 3.11+.

```bash
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

Or with `uv`:

```bash
uv venv --python 3.11 .venv
. .venv/bin/activate
uv pip install -r requirements.txt
```

## Run

Human play:

```bash
python main.py
```

Watch the bot:

```bash
python main.py --bot
```

Headless benchmark:

```bash
SDL_VIDEODRIVER=dummy python bench.py --games 20 --seed 1
```

Tests:

```bash
SDL_VIDEODRIVER=dummy pytest -q
```

`bench.py` runs seeds `seed ... seed+games-1`, caps each game at ten minutes of game time, prints per-game and summary statistics, and writes `bench_results.json`.

## Controls

- Arrow keys or WASD: direction intent
- `B`: toggle bot control mid-game
- `P`: pause
- Enter: start/restart
- Escape or window close: quit

## Architecture

- `pacman/constants.py` — arcade constants, tie-break direction order, difficulty tables, mode schedules, fruit sequence, dot-counter limits.
- `pacman/maze.py` — original 28x31 tile maze, pellet sets, legal-tile adjacency, tunnel wrapping, BFS helpers.
- `pacman/entities.py` — continuous pixel-position actors, Pac-Man input buffering and cornering, ghost targeting and direction selection, house/exit/eyes motion.
- `pacman/game.py` — fixed 60 Hz rules simulation: modes, timers, scoring, lives, fruit, dot counters, Elroy, collisions, level flow. Rendering and input are deliberately outside this core.
- `pacman/bot.py` — autonomous player. It consumes the visible-state snapshot and returns one direction intent, the same interface used by keyboard input.
- `pacman/render.py` — procedural pygame drawing and procedurally synthesized sound effects.
- `main.py` — human/bot event loop with fixed-timestep simulation separated from rendering.
- `bench.py` — deterministic headless benchmark runner.
- `tests/` — headless unit tests for movement, collisions, targeting, timing, counters, scoring and fruit.

The simulation uses a fixed 1/60 second logic tick. Game randomness comes from one seeded `random.Random` instance, so a benchmark game is reproducible from its seed.

## Bot design

The bot is a reactive planner rather than a replayed human pattern:

1. Precompute all-pairs shortest tile distances and static neighbor lists for the maze.
2. Every tick, inspect only visible state: actor tiles/directions, ghost mode and frightened timer, remaining pellets/power pellets, fruit, score/lives/state.
3. Run a small Dijkstra search whose edge costs include time-adjusted interception risk: a tile is dangerous when a hunter ghost could reach it by the time Pac-Man does.
4. Assign value to pellets, power pellets (especially when threats are close), fruit, and frightened ghosts.
5. Pick the best value-versus-risk target tile and emit the first direction on the risk-aware path.
6. If a ghost is within two tiles, use a panic override that picks the neighboring corridor maximizing ghost distance.

This is intentionally simple, fast, and deterministic. It handles the bot constraint cleanly because it never mutates game state and only emits direction intents. Its weakness is that interception risk is still approximate rather than a full forward simulation of ghost decisions, so it can be cornered when two ghosts approach from different sides.

## Fidelity checklist

| Requirement | Status | Notes |
|---|---|---|
| 1. Original maze, 240 pellets, 4 power pellets, tunnel | Done | 28x31 tile layout on a 224x288 logical screen; integer-scaled rendering; tunnel wrap and ghost tunnel slowdown. |
| 2. Pac-Man movement | Partial | Per-level speeds, one/three-frame dot pauses, input buffering, and pre-turn cornering are implemented. Cornering models the diagonal speed advantage but is not cycle-identical to the arcade. |
| 3. Ghost targeting | Done | Blinky, Pinky, Inky and Clyde chase/scatter targets implemented, including both upward-overflow bugs and Clyde's eight-tile rule. |
| 4. Ghost movement rules | Done | Intersection choice by Euclidean distance-to-target, up/left/down/right tie order, four no-up tiles, and reversal on mode changes. Decision sampling is pixel-based rather than arcade-cycle-identical. |
| 5. Mode timing and frightened mode | Done | Per-level scatter/chase schedule, paused mode clock during fright, per-level fright time/flashes, pseudo-random frightened turns. The PRNG is seeded and deterministic but not the arcade memory-address PRNG. |
| 6. Ghost house | Partial | Personal counters, global counter (including the 32-dot deactivation flaw), forced-release timer, eyes return, and immediate re-emergence are implemented. In-house bobbing/exit motion is simplified. |
| 7. Cruise Elroy | Done | Both dot thresholds and speed steps, including suspension after a death until Clyde leaves the house. |
| 8. Scoring | Done | Pellet/power values, 200/400/800/1600 ghost chain, fruit values and 70/170-dot triggers, 9-10 second fruit lifetime, 10,000-point extra life, persistent high score. |
| 9. Game flow | Partial | Attract screen, READY, death pause/animation, life counter, game over, level-clear flash, next-level difficulty, fruit-level indicator and pause. Animations are simplified; intermissions are omitted (optional). |
| 10. Controls | Done | Arrow keys/WASD, persistent direction intent, bot toggle and pause. |

## Known bugs and limitations

- Rendering is evocative rather than pixel-perfect: maze walls, fonts, fruit and death animation are procedural approximations.
- The frightened ghost PRNG is deterministic but not the original hardware memory-scan PRNG.
- Ghost direction decisions are evaluated when actors reach tile centers in this implementation; exact arcade update ordering and sub-tile timing are approximated.
- The ghost-house exit animation is simplified, although its mode-change-dependent left/right exit direction is implemented.
- Post-turn cornering is approximated by centerline alignment; pre-turn cornering models the diagonal movement advantage.
- Sounds are synthesized chiptune-like cues, not reproductions of the arcade audio timing or waveforms.
- The split-screen level 256 behavior is out of scope.
- The bot occasionally backtracks into danger because ghost prediction is distance-based rather than a forward simulation of ghost decisions.

## If there were more time

- Match arcade update ordering and tile-center decision boundaries more closely with a deterministic replay harness.
- Implement the exact frightened PRNG sequence if a rights-clean behavioral specification can be established.
- Improve the bot with a short-horizon joint simulation of ghost movement, corridor escape constraints, and power-pellet timing.
- Add attract-mode demo behavior, accurate intermissions, and closer procedural maze line rendering.
- Record input replays and add regression tests comparing full tick-by-tick game traces.
