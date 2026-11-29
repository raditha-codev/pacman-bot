# Audit: `raditha-codev/pacman-bot` branch `neon`

- **Commit audited:** `0025f9d85505a9a5512e11bcb89d410c5b8205a2` (read-only, detached worktree, nothing committed or pushed)
- **Environment:** Python 3.11.18, pygame 2.6.1, `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`
- **Repo suite:** `pytest` gives 26 passed. **Audit suite** (`failing_tests/test_audit_neon.py`) gives 9 failed (output in `failing_tests/pytest_output.txt`).
- **Benchmark** `python bench.py --games 20 --seed 1` (rerun headless): the results are identical to the checked-in `bench_results.json`. Mean score 10685, median 10375, best 21760, mean levels cleared 1.00, 14/20 (70%) reached level 2+, deaths per level {1: 36, 2: 27, 3: 5, 4: 3}. All 20 games ended in game over; none reached the 10-minute cap.
- **Sources:** the Pac-Man Dossier (cited by section). Chad Birch's article was used as a cross-check for targeting. Shaun Williams' remake was not needed for any finding.

## Rubric

| # | Row | Status | Findings |
|---|-----|--------|----------|
| 1 | Maze, dots, energizers, tunnels, tunnel slowdown, no-up tiles | pass | none. 28x31 on 224x288, 240+4 dots, flashing energizers, tunnel 0.40/0.50 measured, four no-up tiles |
| 2 | Pac-Man speeds, dot pauses | pass | none. Measured 0.80/0.90 (L1), 0.90/0.95 (L2), 1.00/1.00 (L5), 0.90 (L21); pauses of 1 and 3 frames measured |
| 3 | Cornering, buffered input | partial | F-05 |
| 4 | Ghost speeds | pass | none. Measured normal, fright and tunnel speeds match Table A.1; eyes 2.0x, in-house 0.5x |
| 5 | Targeting | pass | none. Pinky/Inky up-bug, Clyde 8-tile rule and scatter corners match; repo tests confirm |
| 6 | Intersection decisions | partial | F-03 |
| 7 | Mode schedule, reversals, fright pause | partial | F-06. Schedules for L1, L2-4 and L5+ were measured and match; the timer is paused during fright (measured 13.0 s) |
| 8 | Frightened durations, flashes, PRNG, no-fright levels | pass | none. L1-21 durations and flash counts were measured and match; PRNG tries directions clockwise and is reseeded each level and life |
| 9 | Eaten ghosts | pass | none. Measured eyes, then entering, then exiting, then outside; the eat freeze applies |
| 10 | Ghost house | pass | none. Release order, personal limits and the global 7/17/32 counter (including the Dossier's "stuck" quirk) match; inactivity release measured at 4 s and 8 s on L1 |
| 11 | Cruise Elroy | pass | none. Thresholds and speeds per level, chasing during scatter, and suspension until Clyde leaves all match |
| 12 | Collisions | partial | F-07 |
| 13 | Scoring, fruit, extra life, high score | pass | none |
| 14 | Flow and presentation | pass | none. Intermissions are omitted, which the spec allows |
| 15 | Controls | pass | none. Arrows/WASD, P, B and Enter work |
| 16 | Engine: 60 Hz, determinism, headless, assets | fail | F-02 |
| 17 | Bot rules | fail | F-01, F-08 |
| 18 | Bot quality and benchmark | partial | F-04. The benchmark result was verified |
| 19 | Tests | partial | F-09 |
| 20 | Code quality | partial | F-10 |

## Findings (by severity)

### F-01: Bot reads hidden timers (fright remaining, fruit lifetime) [row 17, critical]
- **What is wrong:** `PacManBot.choose_direction` uses `obs.fright_ticks_left` to decide whether a ghost is edible (> 75 ticks) and how far to chase it (`(fright_ticks_left-60)//7` tiles). It also uses it in its memo key and safety rules. It uses `obs.fruit_ticks_left` (an RNG-drawn 9-10 s lifetime) to bound its fruit chase. A player watching the screen sees neither value; they only see blue or flashing ghosts and whether the fruit is present.
- **Expected:** PROMPT.md says the bot "may read game state the way a player watching the screen could". The Dossier ("Frightening Behavior") says ghosts "flash white briefly as a warning", so the only visible cue is the flash. The fruit stays "between nine and ten seconds" for an exact time that is not shown.
- **Evidence:**
  - `pacman/bot.py:145,157,200,238,263,267` use `fright_ticks_left`; `pacman/bot.py:251` uses `fruit_ticks_left`.
  - Failing tests `test_F_bot_decision_independent_of_hidden_fright_timer` and `test_F_bot_decision_independent_of_hidden_fruit_timer`: changing only the hidden timer in an otherwise identical observation changes the bot's direction.
  - `probes/probe_bot_hidden_info.py` measures how often this happens across a whole game. The run was stopped before it finished, and the script prints its counts only at the end, so no partial counts were recorded. The two failing tests are the proof.
- **Suggested fix:** Give the bot only what the screen shows: whether ghosts are blue, whether they are flashing, and whether fruit is present. Have it estimate time left from when the energizer was eaten, using the level's published duration.

### F-02: Logic rate is tied to render rate; `--fps` changes game speed [row 16, major]
- **What is wrong:** `main.py` calls `engine.step()` once per rendered frame and throttles the loop with `clock.tick(args.fps)` (`main.py:96,100`; the flag is defined at `main.py:37`). There is no fixed-timestep accumulator, so any render slowdown or a non-60 `--fps` value changes how fast the game runs.
- **Expected:** PROMPT.md requires a fixed 60 Hz logic tick. The Dossier's timings are given in 1/60 s frames.
- **Evidence:** `probes/probe_fps_coupling.py` (headless `main.run_app`) measured 29.7 logic ticks/s at `--fps 30`, 60.8 at `--fps 60` and 120.8 at `--fps 120`. Failing test: `test_F_main_loop_logic_rate_is_60hz_regardless_of_render_fps`.
- **Suggested fix:** Collect wall-clock time in an accumulator and run `engine.step()` once for every 1/60 s collected. Render independently, and either drop `--fps` or make it render-only.

### F-03: Ghosts decide at the intersection, not one tile ahead [row 6, major]
- **What is wrong:** `Ghost._step_outside` computes the target and picks a direction at the centre of the current tile, using that tile's exits (`pacman/entities.py:430-451`). Ghosts therefore sample Pac-Man's position about one tile later than the arcade does. When the target moves, they take different turns. The README (line 95) admits this.
- **Expected:** Dossier, "Looking Ahead": "Whenever a ghost enters a new tile, it looks ahead to the next tile along its current direction of travel and decides which way it will go when it gets there."
- **Evidence:** Failing test `test_F_ghost_decides_next_tile_direction_one_tile_ahead`. Blinky enters tile (7,8) heading for the junction at (6,8) while Pac-Man is above it, so the arcade locks in UP. Pac-Man then moves below. The implementation turns DOWN at (6,8).
- **Suggested fix:** Store a `next_dir`. On entering each tile, compute the target and choose the exit for the *next* tile. Apply `next_dir` at the next tile's centre.

### F-04: Bot stalls for long periods near the end of levels [row 18, major]
- **What is wrong:** In the benchmark seeds the bot often goes 20-60 s of play without eating a dot, mostly with 2-13 dots left. It reverses many times over a few tiles. Mean levels cleared is only 1.0, and 36 of 71 deaths happen on level 1.
- **Evidence:** `probes/probe_bot_stall.py` (`probes/out_bot_stall.txt`) measures the longest no-dot stretch while PLAYING:
  - seed 17, L1: 58.7 s with 13 dots left, 187 reversals, mostly on tiles (21,8)-(21,10);
  - seed 2, L1: 52.9 s with 3 dots left, 115 reversals;
  - seeds 3 and 8, L2: about 40 s;
  - seed 7, L4: 39.6 s;
  - seeds 15 and 18 sat on tile (22,29) for over 270 ticks.

  `probes/probe_bot_deaths.py`: all 71 deaths are to chase-mode ghosts, 38.3 reversals per 1000 playing ticks, and the longest gap including death/ready time is 69.2 s.
- **Suggested fix:** Add a progress term that grows the longer no dot is eaten, plus a commitment or hysteresis on the chosen target dot to stop oscillation. Add a benchmark regression check for maximum no-dot time.

### F-05: Cornering pre-turn/post-turn windows are mirrored [row 3, minor]
- **What is wrong:** The tile centre is pixel offset 4 (`pacman/maze.py:66-68`), and turns are accepted anywhere in the current tile (`pacman/entities.py:140-147`). The result is 4 pre-turn and 3 post-turn pixels when approaching from the left or top, and 3/4 when approaching from the right or bottom. This is the opposite of the arcade.
- **Expected:** Dossier, "Cornering": "When entering from the left, there are three pre-turn pixels ... and four post-turn pixels ... entering ... from the right yields four pre-turn pixels and three post-turn ones. Entering from the top as opposed to the bottom exhibits the same property."
- **Evidence:** `probes/probe_cornering.py` measured from left 4/3 (Dossier 3/4), from right 3/4 (4/3), from top 4/3 (3/4), from bottom 3/4 (4/3). Four parametrised failing tests: `test_F_cornering_pre_post_turn_pixel_counts_match_dossier`.
- **Suggested fix:** Use the arcade centre pixel (offset 3 along the axis, so that pre/post become 3/4 from left/top and 4/3 from right/bottom), or limit the turn window accordingly.

### F-06: Forced reversal applied at the next tile centre, not on tile entry [row 7, minor]
- **What is wrong:** `pending_reverse` is only checked when the ghost is exactly at a tile centre (`pacman/entities.py:430-436`). A ghost that receives the signal just before a tile boundary therefore crosses into the new tile and keeps going about 4 px before turning.
- **Expected:** Dossier, "Reversals": "Once the ghost enters a new tile, it will obey the reversal signal and turn around."
- **Evidence:** `probes/probe_measure2.py`: at the L1 7 s scatter-to-chase change, Pinky entered a new tile after 1 px but turned only after 4 px. Failing test: `test_F_ghost_reversal_obeyed_on_entering_next_tile`.
- **Suggested fix:** Apply the pending reversal when the ghost's tile changes, not only at the tile centre.

### F-07: Arcade pass-through collision quirk absent [row 12, minor]
- **What is wrong:** Collision is checked by tile equality both after Pac-Man moves and after the ghosts move (`pacman/engine.py:422,435,635`). Pac-Man and a ghost that swap tiles in the same frame therefore always collide, and the arcade's occasional pass-through never happens. The README (line 96) admits this.
- **Expected:** Dossier, "What Tile Am I In?": "Pac-Man's center point moves upwards into Blinky's tile in the same 1/60th of a second that Blinky's center point moves downwards into Pac-Man's tile, resulting in them moving past each other without colliding." The rubric asks for this "pass-through behaviour".
- **Evidence:** `pacman/engine.py:422` and `pacman/engine.py:435` call `_handle_ghost_collisions()` twice per tick; the README (line 96) confirms the quirk cannot occur.
- **Suggested fix:** Check tile collision once per frame, after all actors have moved, as the arcade does.

### F-08: Observation API exposes state a player cannot see [row 17, major]
- **What is wrong:** `GameObservation` gives the bot each ghost's `mode` (SCATTER vs CHASE look the same on screen), `house_state` (EXITING vs IN_HOUSE), the exact `fright_ticks_left` and `fruit_ticks_left`, and the float `pacman_x/y` (`pacman/engine.py:60-103,297-335`). The bot sorts ghosts using `mode` and `house_state` (`pacman/bot.py:143,154-167`).
- **Expected:** PROMPT.md: "reads only what a player can see". In this game's own renderer, scatter and chase are drawn the same: `_draw_ghost` only branches on EATEN and FRIGHTENED (`pacman/renderer.py:305-327`). House EXITING and IN_HOUSE are also drawn the same.
- **Evidence:** File:line as above. `probes/probe_bot_hidden_info.py` measures the same for the "ghost scatter<->chase" row. That run was also stopped before it printed counts, so this finding rests on the file:line evidence above.
- **Suggested fix:** Build the observation from rendered facts only: ghost position and direction, colour state (normal, blue, flashing, eyes), fruit present, dots, score and lives.

### F-09: Tests do not check the behaviour they claim, and leave rows uncovered [row 19, minor]
- **What is wrong:**
  - The inactivity-timer part of `test_ghost_house_personal_and_global_dot_counters_and_timer` only asserts constants (`tests/test_timing_and_rules.py:119-120`).
  - `test_level_specs_match_pacman_dossier_table_a1` checks the table, not the measured speeds or durations.
  - The cornering test (`tests/test_movement_and_cornering.py:37-66`) checks only that an early turn beats a late one, not the 3/4 pixel windows, so F-05 passes unnoticed.
  - `tests/test_bot_and_bench.py` has no benchmark test and no hidden-information test, so F-01 and F-08 pass unnoticed.
  - The determinism test runs only 600 ticks without the bot.
  - No test covers the 60 Hz main loop, look-ahead, reversal timing, fright PRNG paths, eyes return, flash timing, Elroy speed, or bot stalls.
- **Evidence:** The 9 audit tests fail while all 26 repo tests pass; file:line as above.
- **Suggested fix:** Add behavioural engine-level tests (per-tick measurement as in `probes/`), the tests in `failing_tests/`, and a short benchmark smoke test with assertions on stalls and determinism.

### F-10: Dead state and magic numbers [row 20, minor]
- **What is wrong:**
  - `Ghost.frightened` duplicates `mode is FRIGHTENED` and must be kept in sync by hand (`pacman/entities.py:220,230,401`; `pacman/engine.py:444,520,643`).
  - `Ghost.last_target` (`pacman/entities.py:223,440,448`), `GameEngine.play_ticks` (`pacman/engine.py:129`) and `Maze._grid` (`pacman/maze.py:80,88`) are written but never read by the game (vulture).
  - ruff PLR2004 reports 37 magic-value comparisons, e.g. the bot thresholds 70/75/60//7/8/7/11/15 at `pacman/bot.py:145,157,202,218,238,251,263,267`.
- **Evidence:** `ruff check --select PLR2004` (37 hits) and `vulture --min-confidence 60` output; file:line as above.
- **Suggested fix:** Drop `Ghost.frightened` in favour of `mode`, remove unused attributes, and name the bot thresholds as constants derived from the level tables.

## Reproduce
```
cd <neon checkout>; python -m venv .venv && .venv/bin/pip install pygame pytest
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy NEON_REPO=$PWD
.venv/bin/python audit/probes/probe_cornering.py          # likewise the other probe_*.py
.venv/bin/python -m pytest -q audit/failing_tests/test_audit_neon.py
```
