# pacman-bot

An arcade-faithful Pac-Man in Python/pygame, plus an autonomous bot that plays it.

The same task (`PROMPT.md`) is built independently by several Devin sessions, each running a different mode or model and working on its own branch, so the results can be compared:

| Branch | Mode / model |
|---|---|
| `mode-normal` | Normal |
| `mode-fusion` | Fusion |
| `mode-ultra` | Ultra |
| `swe-2.1` | SWE-2.1 |
| `swe-2-flash` | SWE-2 Flash |
| `neon` | Neon |

`main` holds only this README and the shared prompt.

---

## This branch: `swe-2-flash`

### Setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt   # pygame>=2.5,<3, pytest>=7.4
```

### Run

```bash
.venv/bin/python main.py                 # human control (arrows / WASD)
.venv/bin/python main.py --bot           # the bot plays from the start
.venv/bin/python main.py --seed 7        # deterministic seed
```

During play: **B** toggles human/bot control, **P** pauses, **Q** / **Esc** quits.

The game runs headless with `SDL_VIDEODRIVER=dummy` (used by tests and the benchmark).

### Benchmark

```bash
.venv/bin/python bench.py --games 20 --seed 1
```

Runs 20 seeded headless games (seeds 1..20), each capped at 10 minutes of game
time, and prints a per-game table plus summary statistics (mean/median/best
score, mean levels cleared, deaths per level, games reaching level 2+).  Results
are written to `bench_results.json`.

### Tests

```bash
.venv/bin/python -m pytest -q
```

Covers maze/grid movement and cornering, collisions, every ghost's targeting
(including the Pinky/Inky "up" bugs and Clyde's 8-tile rule), the timing tables
(speeds, scatter/chase schedule, frightened durations), ghost-house dot
counters, scoring and the fruit schedule.

## Architecture

```
pacman/
  constants.py   28x31 maze data, per-level speed/timing tables, scoring consts
  maze.py        walkability, pellets/energizers, tunnel wrap, tile neighbours
  entities.py    Pac-Man + Ghost movement/state machines and targeting
  game.py        Game orchestration: modes, collisions, scoring, lives, levels
  bot.py         the autonomous controller (reads state, emits one direction/tick)
  render.py      code-drawn sprites + HUD (no ROM assets)
  audio.py       procedurally synthesised sound effects (no ROM audio)
main.py          pygame loop, input, human/bot toggle
bench.py         headless benchmark driver
tests/           pytest suite
```

Logical screen is 28x36 tiles of 8 px (224x288), the maze occupying rows 3-33
with HUD above/below.  All sprites are drawn in code and all sounds synthesised;
no ROM graphics, sounds or other copyrighted assets are used.  A fixed 60 Hz
logic tick is decoupled from rendering, and a seeded RNG makes a game exactly
replayable from its seed.

## Bot algorithm

The bot plays through the same interface a human uses: one direction intent per
tick, chosen only from information a player could see (entity tiles, mode,
fright timer, remaining pellets).  It never mutates game state.

1. **Decision points only.**  Pac-Man can only turn near a tile centre, so the
   bot holds a committed heading between centres and re-decides at each centre.
   (A naive per-tile replanner reverses every tick on a tile boundary and never
   eats — this was the first bug found.)
2. **Distance field.**  A multi-source BFS over walkable tiles gives the exact
   shortest-path distance from every tile to the nearest remaining pellet (or
   energizer).  The bot steps to the neighbour with the lowest distance, which
   provably reaches food without local minima.
3. **Ghost handling.**  Small penalties (a few tiles of detour) are added for
   stepping next to a live ghost, and frightened ghosts are chased when no live
   ghost is close.  Penalties are deliberately small so pellet-seeking dominates;
   large penalties made the bot refuse food and oscillate.

This is a greedy survival/economy bot, not a full expectimax search.  It clears
levels and eats ghosts but is not optimal; see *Known limitations*.

## Fidelity checklist

| Requirement | Status |
|---|---|
| 28x31 maze, 240 pellets + 4 energizers, side tunnels | Done |
| Integer-scaled 224x288 logical screen | Done |
| Fixed 60 Hz logic tick, seeded deterministic RNG | Done |
| Headless (`SDL_VIDEODRIVER=dummy`) for tests/benchmark | Done |
| Code-drawn sprites, synthesised sounds | Done |
| Scatter/chase schedule + Cruise Elroy | Done |
| Frightened mode timing/flashing, chain scoring | Done |
| Ghost targeting incl. Pinky/Inky up-bugs, Clyde 8-tile | Done |
| Intersection distance tie-break up/left/down/right | Done |
| No-up restricted tiles, reverse on mode change | Done |
| Ghost-house dot counters, global counter, house timer | Done |
| Eyes return, fruit schedule, extra life, high score | Done |
| Attract/title, READY!, death animation, level clear, pause | Done (partial polish) |
| Per-level speeds, dot pause, cornering, buffered turn | Done |
| Bot via same input interface, `--bot`, B toggle | Done |
| `bench.py --games 20 --seed 1` + `bench_results.json` | Done |
| pytest coverage of movement/collisions/targeting/timing/counters/scoring/fruit | Done |

## Known bugs / limitations

* The bot is greedy and dies more than a human would; it is not an optimal
  player.  It occasionally oscillates for a few ticks around ghosts before
  recovering.
* Ghost-house release uses the documented dot-counter/global-counter/timer rules
  but the exact per-level "Cruise Elroy" thresholds and some frightened-flash
  timings are approximations of the tables rather than cycle-exact.
- Fruit spawn/despawn and level-clear flash are functional but visually simple.
- Audio is short synthesised blips, not a faithful WSG recreation.
- No attract-mode demo gameplay (title/READY screens are text-only).

## What I'd do with more time

* Replace the greedy bot with an expectimax / MCTS search over a short horizon
  using the ghost AI models, which would play far better.
* Cycle-exact verification of every level table against the Pac-Man Dossier.
* Richer synthesised audio (the classic wakka/ghost/energizer loops) and
  polished sprite animation.
