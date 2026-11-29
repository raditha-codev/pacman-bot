# pacman-bot (`mode-ultra`)

An arcade-faithful Pac-Man (Namco, 1980) in Python/pygame, plus an autonomous bot that plays it.
All graphics are drawn in code and all sounds are synthesized; no ROM data is used.
The task statement is in `PROMPT.md`.

## Setup and commands

Python 3.11+ and pygame 2.x.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

python main.py                         # play
python main.py --bot                   # watch the bot play
python bench.py --games 20 --seed 1    # headless benchmark, writes bench_results.json
pytest -q                              # tests (headless)
```

Useful `main.py` options: `--seed N` (replay a game exactly), `--level N`, `--scale N`,
`--speed N` (logic ticks per frame), `--mute`, `--no-title`, `--frames N`, `--screenshot FILE`.
Everything runs headless with `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`; `bench.py` and the
tests set these themselves.

## Controls

| Key | Action |
|---|---|
| Arrow keys / WASD | Move |
| Enter / Space | Start from the title screen |
| B | Switch between human and bot control (also mid-game) |
| P | Pause |
| M | Mute |
| + / - | Speed up / slow down |
| Esc / Q | Back to title / quit |

## Architecture

| File | Role |
|---|---|
| `pacman/maze.py` | 28x31 maze layout, pellets, tunnel and restricted tiles, neighbour tables, BFS distances |
| `pacman/tables.py` | Per-level Dossier tables: speeds, frightened time and flashes, scatter/chase schedule, Elroy, house dot limits, fruit |
| `pacman/ai.py` | Pure ghost targeting and direction-choice functions |
| `pacman/game.py` | The simulation: `Game(seed).tick(intent)`; no pygame import |
| `pacman/render.py` | Code-drawn maze, sprites, font and HUD on a 224x288 surface, integer-scaled |
| `pacman/sound.py` | Synthesized sound effects driven by the simulation's event list |
| `pacman/bot.py` | The bot |
| `main.py` | Window, input, title screen/demo, fixed-step loop |
| `bench.py` | Headless benchmark |
| `tests/` | pytest suite |

The simulation advances only through `Game.tick(intent)`, exactly 60 times per second of game
time, where `intent` is `UP`, `LEFT`, `DOWN`, `RIGHT` or `None`. Keyboard and bot both produce
this one value. Rendering reads the game and never changes it. All randomness comes from the
seed, so the same seed and the same intents replay the same game.

Speeds are integers: 100% is 1.25 px per tick, stored as 20 one-pixel steps per 16 ticks, so
every percentage in the Dossier table is exact (`rate = percent / 5`) and there is no float drift.

## Bot design

The bot plans by forward simulation instead of using a hand-built danger map.

1. Every few ticks, or when Pac-Man enters a new tile, it copies the game (`Game.clone()`).
2. It tries each route through the next intersections, up to 110 ticks ahead and 160 route
   segments per decision, stepping the copy with the real ghost rules. Scatter/chase ghosts are
   deterministic, so their predicted paths are exact for the route tried.
3. A route scores the points it collects (pellets, fruit, frightened ghosts). Dying costs a
   very large penalty. At the end of the route it loses 150 per tile for each dangerous ghost
   closer than 4 tiles, and 0.5 per tile of maze distance to the nearest remaining pellet.
4. Eating an energizer costs 300, so the bot saves energizers until ghosts are close enough to
   be eaten, then the ghost points pay it back.
5. If no pellet is eaten for 4 seconds, nearby pellets are ignored for 10 seconds so the bot
   goes to another part of the maze instead of circling.

I chose search because ghost behaviour in this game is exact and cheap to simulate; a route
that the simulation shows to be safe is safe, which heuristics based on distance cannot say.
The cost is CPU: about 4.5 ms of planning per game tick on average.

The bot never writes to the game. The copy uses its own frightened-ghost random generator, so
the bot cannot predict frightened turns. The copy does include the ghost-house counters and the
mode timer, which a player can only estimate by counting; see Known bugs.

### Benchmark (`python bench.py --games 20 --seed 1`)

| Metric | Value |
|---|---|
| Mean score | 70868.5 |
| Median score | 70080 |
| Best score | 77530 |
| Mean levels cleared | 7.65 |
| Deaths per level | 0.0 |
| Games reaching level 2+ | 20 / 20 |

All 20 games ended at the 10-minute cap, not by game over. Per-game rows are in `bench_results.json`.

## Fidelity checklist

| # | Requirement | Status | Notes |
|---|---|---|---|
| 1 | Maze: 28x31 on 224x288, integer scaling, 240 pellets, 4 flashing energizers, tunnels with ghost slowdown | done | Wall art is drawn from the tile map, so outlines are close to but not pixel-identical with the original |
| 2 | Pac-Man movement: per-level speeds, pellet pause, cornering, buffered turn | partial | Speeds, 1-frame pellet and 3-frame energizer pauses and buffering are done. Cornering starts up to 4 px before the tile centre (pre-turn); the original's 3 px post-turn is not modelled |
| 3 | Ghost targeting: Blinky, Pinky and Inky with the "up" bug, Clyde's 8-tile rule, scatter corners | done | |
| 4 | Ghost movement: choice by distance, up/left/down/right ties, 4 no-up tiles, reversal on mode change | done | Ghosts decide on entering a tile for the next tile, as in the original |
| 5 | Mode timing: scatter/chase schedule, frightened duration and flashing, pseudo-random frightened turns, eyes return home | partial | Tables are per level. The frightened generator is a seeded LCG, not the original's ROM-address reads |
| 6 | Ghost house: personal dot counters, global counter after a death, idle timer | done | Includes the 4 s / 3 s timer limits and the global counter's 7/17/32 thresholds |
| 7 | Cruise Elroy: two speed-ups by dots left | done | Suspended after a death until Clyde leaves the house |
| 8 | Scoring: 10/50, 200-1600 chain, fruit sequence/values at 70 and 170 dots for 9-10 s, extra life at 10,000, high score | done | High score is saved in `highscore.json` |
| 9 | Flow: title/attract, READY!, death animation, lives, game over, level-clear flash, per-level difficulty, fruit indicator, pause | partial | Attract shows the character/points screen and a bot-played demo, not the original scripted demo. Intermissions (optional) are missing. No level-256 kill screen |
| 10 | Controls: arrows or WASD | done | |
| - | Bot through the human input interface, `--bot`, B toggle | done | |
| - | `bench.py` table, summary and `bench_results.json` | done | |
| - | pytest suite for the listed areas, headless | done | 111 tests |
| - | Sprites drawn in code, sounds synthesized | done | Sounds are simple approximations |

## Source discrepancies

- **Frame rate.** The arcade runs at 60.61 Hz; the task asks for 60 Hz. Durations given in
  seconds in the Dossier are converted at 60 ticks per second.
- **Scatter/chase vs frightened.** Birch describes the mode cycle generally; the Dossier's
  per-level table (levels 1, 2-4, 5+) is used, with the timer paused while ghosts are frightened.
- **Inky/Pinky "up" bug.** Birch and the Dossier agree; the remake makes it optional. It is
  always on here.
- **Fruit duration.** The Dossier gives a variable 9 to 10 seconds; the remake uses a fixed
  time. Here it is random between 560 and 600 ticks from the game seed.
- **Frightened random numbers.** The Dossier says the generator is reseeded with the same value
  each level and life. That reset is kept, but the generator itself is a plain LCG, so the
  original's memorised patterns do not transfer.
- **Speed above level 21.** The Dossier table is used; levels past 21 repeat the level-21 row.

## Known bugs and limitations

- The bot stalls: it can spend many seconds near the last pellets when every route to them
  looks dangerous. It did not die in the benchmark, but it clears fewer than 8 levels in 10 minutes.
- The bot's look-ahead copies the whole game state, including the ghost-house dot counters and
  the scatter/chase timer. These are not drawn on screen; a player could only infer them.
- Cornering models the pre-turn only, and Pac-Man's turn window is 4 px for every direction.
- Collision is by shared tile, checked once per tick, so the original pass-through bug can
  happen, but not on exactly the same frames as the arcade.
- No intermissions, no level-256 split screen, no two-player mode, no coin/credit handling.
- The attract demo is the bot playing, not the original fixed demo.
- Sounds are synthesized approximations and the siren does not rise in pitch as dots run out.
- Frightened ghost paths differ from the arcade because the random generator differs.
