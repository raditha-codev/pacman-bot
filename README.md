# pacman-bot

A recreation of Namco's 1980 Pac-Man in Python and pygame, with an autonomous player. This is the `mode-fusion` branch of the comparison repo; see [the shared task](PROMPT.md).

## Setup

Use Python 3.11 or newer. [`requirements.txt`](requirements.txt) lists pygame 2.x and pytest.

```sh
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

Without uv, use `python3 -m venv .venv` (with Python 3.11+) and `python -m pip install -r requirements.txt` after activation.

## Run

```sh
python main.py                              # Title screen; press Enter to play
python main.py --bot                        # Start a game under bot control
python main.py --bot --seed 7 --scale 2       # RNG seed and integer window scale
python bench.py --games 20 --seed 1           # Seeds 1–20; writes bench_results.json
python bench.py --games 20 --seed 101 --jobs 4 --output holdout-101.json
python bench.py --games 20 --seed 301 --jobs 4 --output holdout-301.json
pytest -q
```

The default game seed is 0 and the default window scale is 3× (672×864). The desktop app stores the high score in `~/.pacman_fusion_highscore`. The benchmark and tests do not write that file.

The benchmark does not import pygame or need a display. To run the tests or the app without a display or audio device, set `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`. With the dummy video driver, the app does not open a visible window.

```sh
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy pytest -q
```

## Controls

| Key | Action |
|---|---|
| Enter | Start from the title screen or restart after game over |
| Arrow keys / WASD | Steer Pac-Man under human control |
| B | Switch between human and bot control, including mid-game |
| P | Pause or resume |
| Esc | Quit |

## Architecture

- `pacman/constants.py` and `pacman/maze.py` define the level tables, maze, doors, dots, and tunnel geometry.
- `pacman/actors.py`, `pacman/ghosts.py`, `pacman/modes.py`, and `pacman/house.py` implement movement, targeting, mode timers, and house release. `pacman/game.py` coordinates them in `Game.step(intent)` and owns the phase machine, scoring, collisions, and seeded RNG.
- `main.py` uses a fixed 60 Hz logic accumulator independent of rendering. `pacman/render.py` draws the 224×288 frame in code, and `pacman/sound.py` synthesizes audio. If the mixer is unavailable, the game runs silently.
- `pacman/view.py` builds immutable observations for `pacman/bot.py` and `pacman/bot_preview.py`. `bench.py` drives that same bot and game loop without the desktop frontend. The same seed and tick-by-tick intents replay the same simulation; the seed alone does not reproduce a human player's input.

## Bot design

At tile decision points, the bot uses a nine-tile beam search and keeps candidates for each first direction, so a tempting line of pellets cannot crowd out all escape routes. It uses earliest arrivals over legal ghost branches, including possible scheduled reversals, to score danger. It rewards food, fruit and reachable frightened ghosts, values energizers more when threatened, and penalizes entering a corridor whose forward exit a ghost can reach first. It penalizes revisits and long maze distances to the next dot, which helps it find the last few dots.

A 40-tick pixel preview reranks the strongest routes in each direction, widening from two to four per direction when the bot stalls. It updates ghost targets as the hypothetical Pac-Man moves, accounts for departing house ghosts, and uses the observed READY transition, fright, and score freezes to estimate scatter/chase timing. A route predicted to collide in the first seven preview ticks loses to an option without an imminent collision. The beam gives broader coverage of possible ghost turns; the short preview checks the timing of specific routes.

The bot gets frozen snapshots of visible state and returns one direction intent (or `None`) through the same input used by a human. Its preview creates independent actors. It does not read the game's RNG, internal mode timer, or queued ghost turns, and it never copies or mutates a live game. A test replays the bot's recorded intents and compares the resulting state.

The initial beam cleared level 1 in 9/20 games on seeds 1–20 (1.938 deaths per level). A fixed ghost-target forecast performed worse; updating targets as Pac-Man moved along the candidate route helped. Before the final safety rule, the lighter pixel preview reached level 2 in 15/20 games at 1.370 deaths per level. A twelve-tile search reached 1.250 on seeds 1–20 but regressed to 1.771 on the first holdout. Stronger turnback penalties and more aggressive late-dot pursuit also failed to generalize. The final imminent-collision rule improved deaths per level on both holdouts as well as on seeds 1–20.

### Final benchmark

Each game stops at game over or 36,000 logic ticks (10 minutes of game time). **Deaths per level** is total deaths divided by total levels played, including the last level entered even if unfinished. The benchmark prints per-game and aggregate results; the official run is in [`bench_results.json`](bench_results.json).

| Seeds | Mean score | Median | Best | Mean levels cleared | Deaths per level | Reached level 2+ |
|---|---:|---:|---:|---:|---:|---:|
| 1–20 | 7,952.0 | 6,935.0 | 21,200 | 1.55 | 1.235 (63 / 51) | 18/20 |
| 101–120 (holdout) | 7,510.5 | 7,090.0 | 14,860 | 1.40 | 1.312 (63 / 48) | 16/20 |
| 301–320 (holdout) | 7,295.0 | 6,760.0 | 12,370 | 1.30 | 1.348 (62 / 46) | 18/20 |

## Fidelity checklist

| Requirement | Status | Note |
|---|---|---|
| 1. Maze | Done | Original 28×31 layout, 240 pellets, four flashing energizers, wrap tunnels with ghost slowdown, and integer scaling of 224×288. |
| 2. Pac-Man movement | Done | Per-level speeds, pellet and energizer pauses, buffered turns, early and late cornering, and immediate reversals. |
| 3. Ghost targeting | Done | Four chase formulas and four scatter corners, including both up bugs and the Dossier's inclusive Clyde threshold. |
| 4. Ghost movement | Done | Turns are chosen one tile ahead; distance ties use up/left/down/right, four tiles restrict upward turns in scatter/chase, and forced reversals occur on the next tile boundary. |
| 5. Mode timing | Partial | Per-level scatter/chase and frightened tables, flashing, and eyes returning are implemented; flash cadence and frightened RNG are not ROM-exact. |
| 6. Ghost house | Partial | Personal and post-death global dot counters and the no-dot timer are implemented; movement inside and through the door is approximated. |
| 7. Cruise Elroy | Done | Both dot thresholds and speed-ups are implemented, including chase targeting during scatter and suspension after death until Clyde leaves. |
| 8. Scoring | Done | 10/50-point dots, the 200–1600 ghost chain, per-level fruit spawned at 70/170 dots for 9–10 seconds, one extra life at 10,000, and persistent high score. |
| 9. Flow | Partial | Title, READY, death animation, spare lives, game over, level-clear flash, new difficulty tables, fruit history, and pause work; optional intermissions are skipped. |
| 10. Controls | Done | Arrow keys and WASD steer Pac-Man; Enter, P, B, and Esc handle the game and bot. |
| Collision fidelity | Done | Once-per-tick shared-tile collisions allow arcade tile-swap pass-through. |
| Presentation and assets | Partial | Graphics are drawn in code and audio is synthesized without ROM assets; sprite animation and sound are approximations. |
| Bot: visible state and intent-only input | Done | Frozen observations, no access to hidden RNG, and a recorded-intent replay test. |
| Bot: watch and toggle | Done | `python main.py --bot` starts play immediately; B toggles control mid-game. |
| Bot: headless benchmark | Done | The default 20-game command caps each game at 36,000 ticks, prints per-game results and aggregates, and writes JSON. |
| Bot: algorithm and evaluation | Done | Beam search, danger prediction, experiments, and both holdouts are described above. |
| Quality: logic coverage | Done | Tests cover movement/cornering, collisions, targeting and both up bugs, timing tables, dot counters, scoring, and fruit. |
| Quality: headless tests and docs | Done | `pytest -q` covers logic, a dummy-driver rendering smoke test, mixer fallback, and bot behavior; setup, controls, and limitations are documented here. |

## Reference discrepancies

The [Pac-Man Dossier](https://pacman.holenet.info/) ([mirror](https://www.gamedeveloper.com/design/the-pac-man-dossier)) is the primary behavioral reference. [Chad Birch's archived ghost-behavior article](https://web.archive.org/web/20191223204100/http://gameinternals.com/understanding-pac-man-ghost-behavior) and [Shaun Williams's remake](https://github.com/masonicGIT/pacman) were cross-checks; no remake code or data was copied.

- **Clyde's threshold:** The prompt says “more than eight tiles.” The Dossier and Birch show that Clyde chases at **eight tiles or more**.
- **Fruit duration:** The Dossier gives a variable 9–10 seconds; 9.33 seconds is an example, not a minimum. The game draws the lifetime from its seeded RNG.
- **Frightened turns:** After a blocked or reversing choice, retries proceed clockwise. Up/left/down/right is the deterministic distance tie order, not the frightened retry order.
- **Collisions:** Williams's remake checks collisions twice as often to avoid pass-through. This branch follows the Dossier's once-per-tick shared-tile check and allows tile swaps.
- **Frightened RNG:** The arcade routine reads ROM bytes and resets on a life or level start. This branch uses Python's seeded game RNG instead, so arcade frightened paths need not match.
- **The 32nd global dot:** The game switches back to personal counters only if Clyde is still waiting in the house; he then follows his personal limit rather than being released unconditionally.
- **Revived ghosts:** If Clyde left before dot 32, the global counter can pass all three release thresholds. Revived Pinky, Inky, and Clyde can then stay inside until the no-dot timer fires; Blinky leaves immediately. This is the Dossier's “stuck in house” trick, not a release bug.

## Known bugs and limitations

- House trajectories, flash cadence, sprite animation, and synthesized sound are approximations; games do not replay arcade inputs frame-for-frame.
- The bot can still hesitate or reverse repeatedly in crowded corridors, especially during late-dot cleanup.
- The preview estimates movement clocks and queued turns, and only models one upcoming scheduled reversal. Predictions are less reliable without continuous observations, such as when taking over mid-life.
- Intermissions are not implemented. Shared-tile pass-through is intentional, not a collision bug.

## Future work

- Compare house paths, flash cadence, and movement against arcade frame captures, then add regression fixtures for verified differences.
- Improve late-dot planning with escape routes that reach the next junction, and validate it against new holdout seeds and death traces.
- Add optional intermissions and refine the code-drawn animation and synthesized audio without using ROM assets.
