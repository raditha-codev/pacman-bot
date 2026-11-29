# pacman-bot (branch `mode-normal`)

An arcade-faithful recreation of 1980 Namco Pac-Man in Python/pygame, plus an autonomous bot.
All graphics are drawn in code and all sounds are synthesised; no ROM data or copied assets.
Rules follow the Pac-Man Dossier (Jamey Pittman); targeting follows Chad Birch's article. The
Shaun Williams JS remake was used only as a behavioural cross-check (no code or data copied).

## Setup and run

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python main.py                 # play (Enter/Space to start)
python main.py --bot           # watch the bot play
python bench.py --games 20 --seed 1   # headless benchmark, writes bench_results.json
pytest -q                      # tests (headless)
```
Options: `main.py --seed N --scale N --mute`. Headless: `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`.

## Controls
Arrow keys or WASD move (the last pressed direction is buffered until it can be taken), Enter/Space
start, `P` pause, `B` toggle human/bot control mid-game, `M` mute, `Esc` quit.

## Architecture
| Module | Role |
|---|---|
| `pacman/tables.py` | Per-level tables from Dossier Table A.1: speeds, Elroy, fright time/flashes, scatter/chase schedule, dot limits, fruit, scores |
| `pacman/maze.py` | 28x31 layout on the 28x36-tile (224x288) screen, tunnel, no-up tiles, door, tile-centre convention |
| `pacman/actors.py` | Pixel movement: Pac-Man with cornering; ghosts with one-tile look-ahead, targeting, tie-breaks, frightened PRNG, house paths |
| `pacman/game.py` | Pure-logic state machine (attract, ready, playing, ghost-eaten freeze, dying, level clear, game over), house release logic, timers, scoring, `observe()` |
| `pacman/render.py`, `font.py` | Procedural maze outline, sprites, 5x7 bitmap font, HUD, lives, fruit-level indicator, maze flash |
| `pacman/sound.py` | Square/triangle/sine synthesis of waka, siren, fright, ghost eaten, death, fruit, extra life, start jingle (original tune) |
| `pacman/bot.py` | The bot (reads an `Observation`, returns a direction) |
| `main.py`, `bench.py` | Interactive loop (fixed 60 Hz logic ticks, rendering decoupled), headless benchmark (multiprocess) |

`Game.tick(intent)` advances exactly one 1/60 s frame; the only input is one joystick direction per
tick. Speeds use an integer accumulator (100% = 125/99 px/frame = 75.758 px/s). Randomness comes
from `random.Random(seed)` (fruit duration) and a seeded LCG for frightened ghosts that is reset each
level and life, so a game replays exactly from its seed and input sequence.

Order inside a playing frame: Pac-Man moves (eats on entering a dot tile, then pauses 1 frame for
a dot / 3 for an energizer), fruit check, ghosts move, ghost-house release, collision check (same
tile, once per frame, so the arcade "pass-through" swap can happen), then fright/mode/fruit timers.

## Bot design
The bot sees only an `Observation`: positions, directions, ghost states (frightened, eyes, in house),
pellets, fruit, the current scatter/chase mode and frames left in it, fright frames left, Elroy level
(all visible on screen or derivable with a stopwatch and the published tables). It is a pure
function of that snapshot and cannot change the game.

On every new tile (or every 6 frames) it:
1. **Predicts ghosts.** Each dangerous ghost is rolled forward tile by tile for ~3 s using the real
   public rules (targets incl. the up bugs, no-reverse, up>left>down>right tie-break, no-up tiles,
   tunnel/Elroy/fright speeds, forced reversal at the next scheduled mode switch). The result is a
   map tile -> time intervals of occupancy. Ghosts in the house make the door exit tiles unsafe.
2. **Searches Pac-Man's routes.** Depth-first over all routes (branching only at junctions, no
   reversals after the first move) up to a 150-frame horizon. A route is cut as soon as it shares a
   tile with a predicted ghost interval (+/-10 frames margin); after a route eats an energizer
   ghosts are treated as harmless.
3. **Scores routes**: dots (time-discounted), energizers (rewarded only when a ghost is within 9
   tiles or few dots remain; otherwise saved), frightened ghosts met on the route, fruit, minus
   distance from the route end to the nearest food (or to the nearest edible ghost while fright time
   remains), plus distance from the route end to the closest threat. If every route dies, it picks
   the one that dies latest.

I chose search with rule-based prediction over learning because ghost behaviour is deterministic
outside frightened mode, so a short-horizon model is accurate and cheap (8 games run in ~5 s).

### Benchmark (`python bench.py --games 20 --seed 1`, 10 min game-time cap)
| metric | value |
|---|---|
| mean score | 21,521 |
| median score | 20,970 |
| best score | 39,400 |
| mean levels cleared | 2.2 |
| deaths per level played | 1.20 |
| games reaching level 2+ | 18 / 20 |

Full per-game table: `bench_results.json`.

## Fidelity checklist
| # | Requirement | Status | Notes |
|---|---|---|---|
| 1 | Maze 28x31 on 224x288, 240 dots, 4 flashing energizers, tunnels with ghost slow-down | done | Outline drawn procedurally; single (not double) outer wall line |
| 2 | Pac-Man per-level speeds, dot pause, cornering, buffered turn | done | 1/3-frame pauses; pre-turn 3/4 px, diagonal cornering; arcade speed bit-patterns approximated by an accumulator |
| 3 | Blinky/Pinky/Inky/Clyde targeting incl. up bugs, scatter corners | done | |
| 4 | Intersection choice by distance, tie-break, no-up tiles, reversal on mode change | done | Decision made one tile ahead on tile entry, reversal applied on next tile entry |
| 5 | Scatter/chase schedule, fright time + flashing, PRNG fright, eyes return | done | Flash cycle length (14 frames) is an estimate; PRNG is arcade-style LCG but hashes instead of reading ROM |
| 6 | Ghost house: personal counters, global counter after death, no-dot timer | done | Includes the Dossier "stuck ghosts" quirk; exit right if mode changed while inside |
| 7 | Cruise Elroy 1/2 by dots left, suspended after death until Clyde leaves | done | |
| 8 | Scoring, ghost combo, fruit sequence/values at 70/170 dots for 9-10 s, extra life 10k, high score | done | High score persisted to `highscore.json` |
| 9 | Attract, READY!, death animation, lives, game over, level flash, fruit indicator, pause | done | Intermissions not implemented (optional) |
| 10 | Arrow keys / WASD | done | |

Where the sources disagree (Dossier followed):
- Clyde: Dossier chases at "eight tiles or more"; Birch says "more than eight". Distance exactly 8 chases.
- Frightened: Birch says none from level 19; Dossier Table A.1 also has none on level 17.
- Elroy after a death: Dossier resumes once Clyde starts to leave; Birch says once all ghosts have left.
- Ghosts in the house at a mode switch: Dossier says they exit to the right; Birch describes a pending reversal (same visible effect).

## Known bugs and limitations
- Eyes speed (160%) and in-house/exit speed (50%) are approximations; the Dossier gives no exact values.
- Speeds are smooth accumulators, not the arcade's per-frame bit patterns, so per-frame positions differ slightly from the ROM.
- Frightened PRNG cannot reproduce arcade paths (it would need the ROM bytes).
- Fright and death timings in frames (ghost-eaten freeze 1 s, death 2.5 s, level flash 3 s) are estimates.
- No intermissions, no "hard" DIP switch, no level-256 split screen, no 2-player mode.
- Bot: mostly dies to pincers at junctions when Inky/Pinky predictions diverge from its model (it predicts using Pac-Man's current tile as the target) and loses lives faster from level 3 on as ghosts speed up.
