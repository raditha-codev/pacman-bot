# Arcade Pac-Man (1980 Namco) & Autonomous Bot

An arcade-faithful Python/pygame recreation of the 1980 Namco Pac-Man based on [The Pac-Man Dossier](https://pacman.holenet.info/) and [Understanding Pac-Man Ghost Behavior](https://web.archive.org/web/20191223204100/http://gameinternals.com/understanding-pac-man-ghost-behavior), paired with an autonomous bot and headless benchmark harness.

## Setup

Requires Python 3.11+ and pygame 2.x.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run Commands

- **Play (human):**
  ```bash
  python main.py
  ```
- **Watch the autonomous bot play:**
  ```bash
  python main.py --bot
  ```
  Optional flags: `--seed N`, `--scale N`, `--fps N`, `--no-sound`.
- **Run headless benchmark (20 games, seeds 1..20, 10-minute game-time cap):**
  ```bash
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python bench.py --games 20 --seed 1
  ```
- **Run headless test suite:**
  ```bash
  SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy pytest -q
  ```

## Controls

| Key | Action |
|---|---|
| Arrow keys / WASD | Move Pac-Man (supports turn buffering & cornering) |
| `Enter` / `Space` | Start game from attract screen / restart after game over |
| `B` | Toggle between human and autonomous bot control mid-game |
| `P` | Pause / resume |
| `Esc` / `Q` | Quit |

## Architecture

The simulation is strictly decoupled from rendering, audio, and bot control:

- `pacman/constants.py` — Logical 224x288 (28x36 tile) geometry, 60 Hz base speed (`75.75757625 px/s`), full Table A.1 level specifications (levels 1–21+), scatter/chase wave schedules, ghost house dot limits, and fruit tables.
- `pacman/maze.py` — Original 28x31 arcade maze (240 regular pellets + 4 power pellets), wrap-around side tunnel slowdown zones, ghost house/door tiles, and the 4 restricted no-up tiles.
- `pacman/entities.py` — `PacMan` (sub-pixel accumulator, 1-pixel stepping, pre-turn and post-turn diagonal cornering, turn buffering, 1-tick / 3-tick dot-eat pauses) and `Ghost` (exact Blinky/Pinky/Inky/Clyde targeting including the UP-direction overflow bugs, `UP > LEFT > DOWN > RIGHT` tie-breaking, forced mode-change reversals, frightened clockwise PRNG fallback, and eaten eyes returning to the house).
- `pacman/engine.py` — Deterministic fixed-60 Hz `GameEngine` state machine (`ATTRACT`, `READY`, `PLAYING`, `EAT_GHOST_PAUSE`, `DYING`, `LEVEL_CLEAR`, `GAME_OVER`, `PAUSED`), seeded RNGs, personal/global ghost house dot counters + inactivity timer, Cruise Elroy + post-death suspension until Clyde exits, bonus fruit spawning, collisions, scoring, extra life at 10,000 pts, and the read-only `GameObservation` snapshot.
- `pacman/renderer.py` — Procedural pygame drawing on a 224x288 surface with integer scaling (connected neon walls, flashing power pellets, animated chomp & death collapse, animated ghosts/eyes/frightened flashing, procedural fruit sprites, HUD, attract screen).
- `pacman/sound.py` — Procedural 16-bit PCM synthesizer (`math` + `array` + `pygame.mixer.Sound`) for waka-waka, power pellet, eat ghost, eat fruit, death, start jingle, extra life, and level clear. Gracefully silent in headless environments.
- `pacman/bot.py` — Autonomous `PacManBot` consuming only `GameObservation` and outputting a single `Direction` intent per tick.
- `main.py` — Interactive pygame runner.
- `bench.py` — Headless benchmark runner producing console tables, summary statistics, and `bench_results.json`.

## Bot Design

`PacManBot` uses a **multi-horizon corridor safety and danger-weighted shortest-path planner**:

1. **Static Maze Graph & All-Pairs Shortest Paths (APSP):** Precomputes the 300-tile walkable graph (including tunnel wrap-around edges), all-pairs shortest distances, and junction tiles (degree >= 3) once at startup.
2. **Directional Ghost Arrival Fields:** For every dangerous ghost (outside in scatter/chase, exiting the house, or frightened with <= 75 ticks left), runs a directional BFS that forbids reversing on step 1—matching arcade ghost movement so ghosts heading away are not falsely treated as immediate threats.
3. **Safe Escape Corridor & Junction Reachability:** For each candidate first step, runs a bounded BFS (depth 12) over tiles where Pac-Man arrives strictly before every dangerous ghost (with an extra safety margin when Cruise Elroy thresholds are reached). Counting both reachable safe tiles and safe junctions prevents Pac-Man from walking into corridors where two ghosts can pinch both exits.
4. **Tactical Goal Prioritization:**
   - **Lifesaver power pellets:** Stepping onto an adjacent power pellet when ghosts are pressing (>= 2 tiles away) is prioritized to immediately flip ghosts frightened.
   - **Frightened ghost hunting:** Actively intercepts the nearest edible ghost whenever safely reachable before frightened mode expires (200/400/800/1600 combos).
   - **Bonus fruit collection:** Detours for active fruit when safely reachable before despawn.
   - **Pellet clearing & continuity:** Targets the nearest safely reachable pellet with a small continuity bonus to avoid oscillation and maximize cornering speed.

## Reference Discrepancies

Where sources disagreed, **The Pac-Man Dossier** was followed:

- **Level 17–18 Frightened Duration:** Chad Birch's *Understanding Pac-Man Ghost Behavior* states frightened mode is eliminated from level 19 onwards, omitting Level 17. Per Dossier Table A.1, Level 17 has 0 seconds of frightened mode (reversal only), Level 18 returns to 1 second (3 flashes), and Levels 19+ have 0 seconds (reversal only). This implementation follows Dossier Table A.1.

## Fidelity Checklist

| # | Requirement | Status | Notes |
|---|---|---|---|
| 1 | Maze: 28x31 on 224x288 logical screen, integer scaling, 240 pellets, 4 flashing power pellets, wrap-around tunnels with ghost slowdown | **done** | Exact 28x31 layout, 240 + 4 dots, tunnel slowdown on row 17 cols 0–5 & 22–27 |
| 2 | Pac-Man movement: per-level speeds, pellet eat pause, cornering, turn buffering | **done** | 1-tick pellet / 3-tick power-pellet pause, diagonal pre/post-turn cornering, buffered turns |
| 3 | Ghost targeting: Blinky, Pinky (+ UP bug), Inky (+ UP bug), Clyde (>8 tile threshold), scatter corners | **done** | All 4 personalities, UP overflow bugs, and exact off-board scatter corners |
| 4 | Ghost movement rules: intersection distance, `UP > LEFT > DOWN > RIGHT` tie-break, 4 restricted no-up tiles, mode-change reversals | **done** | No-up restriction lifted during frightened mode; no reversal on fright exit |
| 5 | Mode timing: per-level scatter/chase schedule, frightened duration & flashing, PRNG frightened turns, eyes return to house | **done** | Exact Table A.1 fright durations/flashes, clockwise PRNG fallback, eyes revive in house |
| 6 | Ghost house: personal dot counters, post-death global dot counter (7/17/32), dot-inactivity timer (4s / 3s) | **done** | Includes the global-counter deactivation rule when Clyde is inside at 32 |
| 7 | Cruise Elroy: Blinky's two speed-ups, scatter-mode chase override, post-death suspension until Clyde exits | **done** | Exact per-level dot thresholds and speeds from Table A.1 |
| 8 | Scoring: 10/50 pellets, 200/400/800/1600 ghost combo, fruit sequence/values at 70 & 170 dots (~9–10s), extra life at 10,000, high score | **done** | Seeded 9–10s fruit duration; high score tracked across restarts |
| 9 | Flow: attract screen, READY!, death animation, life counter, game over, level-clear maze flash, fruit-level indicator, pause | **done** | Intermissions omitted (optional per spec) |
| 10 | Controls: Arrow keys or WASD, `--bot` mode, mid-game `B` toggle | **done** | Responsive key polling + event handling |

## Known Bugs and Limitations

- **Ghost decision timing:** Ghosts evaluate their intersection turn at the center of the intersection tile rather than one tile in advance as in the original ROM. For static targets (scatter, eyes) the resulting path is identical; for moving targets (Pac-Man) the target is sampled one tile later than on original hardware.
- **Pass-through bug:** Because collision is checked on tile occupancy after Pac-Man's update and again after the ghosts' update, the rare arcade single-frame ghost pass-through glitch does not occur.
- **High score persistence:** High score persists across games within a session, not to disk.
- **Intermissions:** Arcade cutscenes between levels 2, 5, and 9 are not implemented (marked optional).
- **Audio in headless mode:** Sound synthesis automatically disables when `SDL_AUDIODRIVER=dummy` or no audio device is present.
