# Audit: `raditha-codev/pacman-bot` branch `mode-normal`

Audited commit: `d00fe0c1e4efeae86f3e2c51e6528b7725c960ef` (read-only detached worktree; nothing was modified, committed or pushed).
Environment: Python 3.11.18, pygame 2.6.1, `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`.
Primary reference: The Pac-Man Dossier (Table A.1 and the chapters on movement, ghosts and the house). Probes are in `audit-mode-normal-probes.zip`. Each one sets `PACMAN_ROOT` to the checkout and defaults to `~/repos/pacman-normal`.

Baseline: the repo's own `pytest -q` gives **47 passed**. `python bench.py --games 20 --seed 1` reproduces the README exactly: mean 21,521, median 20,970, best 39,400, mean levels cleared 2.2, deaths/level 1.203, and 18/20 games reached level 2+. Every game record matches; only `wall_seconds` differs. The audit tests in `failing_tests/test_audit_mode_normal.py` give **5 failed, 1 passed**.

## Rubric

| # | Area | Status | Notes / findings |
|---|------|--------|------------------|
| 1 | Maze | pass | 28x31 maze in a 28x36-tile (224x288) screen, 240 dots, 4 energizers that blink, wrapping tunnel, ghost tunnel slowdown measured at 40/45/50 %, 4 no-up tiles (repo tests, plus p_speeds) |
| 2 | Pac-Man speeds and dot pauses | partial | Normal and fright speeds match within 0.5 %. The 1/3-frame pauses are correct, but the measured speed while eating dots is too low: **F-03** |
| 3 | Cornering and buffered turns | pass | p_corner: 3 pre/4 post pixels approaching from the left and 4 pre/3 post from the right, as in the Dossier. The queued turn is taken at the first opening. |
| 4 | Ghost speeds | pass | Measured normal, fright, tunnel and Elroy speeds at levels 1, 2, 5 and 21 are within 0.6 % of Table A.1. Eyes (160 %) and in-house (50 %) speeds are not given by the Dossier, so they are unscored. |
| 5 | Targeting | pass | Pinky 4 ahead and Inky 2 ahead both have the up bug, Inky doubles the vector from Blinky, Clyde uses the 8-tile Euclidean rule, and the scatter corners are correct (code plus repo tests) |
| 6 | Intersection decisions | pass | One-tile look-ahead, tie-break order up > left > down > right, no voluntary reversal |
| 7 | Mode schedule | pass | p_reversal: L1 switches at frames 420/1756/2208/3551/3867 (7/20/7/20/5 s after READY). Each ghost reverses when it enters its next tile. The mode timer is frozen during fright. |
| 8 | Frightened | partial | Durations and flash counts match Table A.1 in game (L1 360, L2 300, L5 120, L9 60 frames; L17 and L19 have no fright but still reverse; L18 lasts 60). Clockwise fallback is correct. The PRNG seed depends on the game seed: **F-02** |
| 9 | Eaten ghosts | pass | Eyes go home, re-enter and revive. A 60-frame freeze runs while other eyes keep moving (repo test, code at game.py:205-213) |
| 10 | Ghost house | pass | Release order, personal limits per level, global 7/17/32 counter after death, and the 4 s / 3 s no-dot timer (repo tests, code at game.py:342-364) |
| 11 | Cruise Elroy | pass | Thresholds and speeds measured. Elroy chases during scatter and is suspended after a death until Clyde is released (game.py:137-139, 227, 337-340) |
| 12 | Collisions | pass | Tile-based check after all movement. p_collide counted 3 tile-swap pass-throughs and 0 other escapes in 10 bot games, which is the arcade behaviour. Death costs one life. |
| 13 | Scoring, fruit, extra life | pass | Points 10/50, chain 200-1600, fruit table, fruit at 70/170 dots for 540-600 frames (measured 593), one extra life at 10,000, high score |
| 14 | Flow and presentation | pass | Attract, READY!, HUD, death, game over, level flash and pause all exist (headless screenshot `shot_bot_1200.png`). Intermissions are optional and missing. |
| 15 | Controls | pass | Arrows/WASD, P to pause, B to toggle the bot, Enter/Space to start (main.py) |
| 16 | Engine | pass | Fixed 60 Hz logic tick, seeded replay is identical (bench rerun matches byte-for-byte apart from wall time), runs headless, all art and sound are procedural |
| 17 | Bot rules | **fail** | One intent per tick and no mutation are fine. The bot reads hidden counters, timers and flags: **F-01** |
| 18 | Bot quality | partial | Benchmark verified. Stalls, oscillation and many level-1 deaths: **F-04** |
| 19 | Tests | partial | Tests miss the dot-eating speed, the bot information rule and PRNG reproducibility: **F-05** |
| 20 | Code quality | partial | Dead or tautological code in the bot and renderer: **F-06** |

## Findings (by severity)

### F-01: Bot reads hidden game state (scatter/chase countdown, exact fright frames, pending-reversal flags, Elroy flag)
- **Row:** 17. **Severity:** critical (the bot cheats).
- **Problem:** `Game.observe()` exposes values a player cannot see on screen, and `Bot` uses them to predict ghosts:
  - `mode_frames_left` (game.py:438), read at bot.py:97 to predict the next forced reversal.
  - `fright_frames_left` (game.py:439), read at bot.py:94, 168 and 182 as an exact frame count; on screen there is only blue/flashing.
  - `GhostView.reverse_pending` (game.py:436), read at bot.py:114, is an internal flag with no visual cue.
  - `elroy` (game.py:441), read at bot.py:81, is an internal state.
  The Observation docstring (game.py:39) says it holds "what a player can see (or know from the published tables)", but these are live internal counters, not tables.
- **Expected:** PROMPT.md "Bot requirements" allows the bot to read only game state "a player watching the screen could (positions, modes, pellets, timers that are visible)". The rubric excludes "hidden counters/timers ... or future state".
- **Evidence:**
  - `probes/p_bot_hidden.py` logs these Observation fields as read: `dots, elroy, energizers, fright_frames_left, fruit, ghosts, level, mode, mode_frames_left, pac_dir, pac_tile, pac_x, pac_y, state`.
  - It logs these GhostView fields as read: `dir, frightened, name, reverse_pending, state, tile, x, y`.
  - `failing_tests/test_audit_mode_normal.py::test_bot_reads_only_on_screen_information` FAILS.
  - Ablation over seeds 1-8 with `reverse_pending` and `mode_frames_left` masked gives mean 21,058 against a baseline of 20,308. The leak is a rules violation even though it does not raise the score.
- **Suggested fix:** Remove the hidden fields from `Observation`, or derive them inside the bot from what it can see: elapsed play time against the published schedule, ghost flashing, and observed speed. Then add a test that asserts the allowed field set.

### F-02: Frightened PRNG depends on the game seed, so fright paths differ between games
- **Row:** 8. **Severity:** minor.
- **Problem:** `FrightRNG.direction()` XORs `seed << 13` into the hash (actors.py:169), and `Game` builds it with the game seed (game.py:66). The sequence is reset every level and life, but it differs from one game seed to the next.
- **Expected:** Dossier, "Frightened Mode": "The PRNG gets reset with the same initial seed value at the start of each new level and whenever a life is lost. This results in frightened ghosts always choosing the same paths when executing patterns."
- **Evidence:** `probes/p_fright_prng.py` shows the first direction is LEFT for seeds 0 and 2 and RIGHT for seeds 1 and 3. `test_fright_prng_identical_across_games` FAILS.
- **Suggested fix:** Seed `FrightRNG` with a fixed constant that does not depend on the game seed. The game RNG can still drive fruit timing.

### F-03: Pac-Man is 2-2.5 % too slow while eating dots at speeds of 90 % and above
- **Row:** 2. **Severity:** minor.
- **Problem:** After a dot is eaten, the step loop in `_tick_playing` `break`s (game.py:253-254). The remaining pixel steps the accumulator granted for that frame are thrown away, on top of the 1-frame pause.
- **Expected:** Dossier Table A.1 "Pac-Man dots" speeds are 71 % (L1), 79 % (L2-4), 87 % (L5-20) and 79 % (L21+); fright-dots are 79/83/87 %. The only extra cost of a dot should be the 1-frame stop.
- **Evidence:**
  - `probes/p_speeds.py`, along a full row of dots, measures 70.4 at L1, 76.7 at L2, 84.7 at L5 and 76.7 at L21.
  - Fright-dots measure 76.7 at L1, 81.4 at L2 and 84.7 at L5.
  - `probes/p_dotstep.py` counts 272 pixel steps discarded in 400 ticks at L5.
  - `test_pacman_speed_while_eating_dots_matches_dossier[2-79]`, `[5-87]` and `[21-79]` FAIL.
- **Suggested fix:** Keep the remaining steps of that frame (do not `break`, or carry them in the accumulator) and apply only the `DOT_PAUSE` / `ENERGIZER_PAUSE` frames.

### F-04: Bot stalls near the end of a level, oscillates, and loses many lives on level 1
- **Row:** 18. **Severity:** minor.
- **Problem:** `probes/p_bot_quality.py` (seeds 1-20) shows three failure modes:
  - Deaths by level: L1 25, L2 20, L3 19, L4 10, L5 2, L6 1. That is 77 deaths in total, a third of them on level 1, where ghosts are slowest (75 % against Pac-Man's 80 %). 73 of the 77 happen in chase mode.
  - Seed 1 goes 3,339 frames (56 s) without scoring. `probes/p_bot_stall.py` shows this is on level 2 with 2 pellets left, (3,28) and (16,26), while Pac-Man loops over 139 tiles around the house.
  - Pac-Man reverses up to 143 times per 1000 playing frames (seed 8), against a median of about 60.
  The planner re-plans at most every 6 frames per tile (bot.py:172) and only searches a 150-frame horizon. README "Known bugs" admits that Inky/Pinky predictions diverge.
- **Expected:** PROMPT.md asks for a bot that "plays best" with ghost-danger prediction. Rubric row 18 lists stalls, oscillation and avoidable deaths as failure modes.
- **Evidence:** Outputs of `p_bot_quality.py` and `p_bot_stall.py` are quoted in the zip README. The benchmark figures match the README.
- **Suggested fix:**
  - Add an end-of-level pellet-seeking term with a progress/stall timeout, and hysteresis against reversing.
  - Simulate Pinky and Inky with the same `chase_target` logic, using the current Pac-Man direction at every step of the horizon.

### F-05: Tests do not cover several rubric behaviours they appear to cover
- **Row:** 19. **Severity:** minor.
- **Problem:**
  - `test_eating_dot_pauses_pacman` (tests/test_maze_movement.py:89) checks only the pause counter, not the speed over dots, so F-03 passes.
  - `test_bot_does_not_mutate_game` (tests/test_house_scoring_fruit.py:153) checks mutation but not which information the bot reads, so F-01 passes.
  - `test_frightened_choice_is_valid_and_deterministic` (tests/test_ghosts.py:59) checks determinism for one seed only, so F-02 passes.
  - No test covers the tile-swap pass-through or Elroy suspension after a death.
- **Expected:** Rubric 19 and the PROMPT.md "Quality" section.
- **Evidence:** All 47 repo tests pass, while the 5 audit tests in `failing_tests/` fail.
- **Suggested fix:** Add the audit tests (or equivalents) to `tests/`, plus pass-through and post-death Elroy tests.

### F-06: Dead or tautological code
- **Row:** 20. **Severity:** cosmetic.
- **Problem:**
  - bot.py:106 has `(LEFT if True else RIGHT)`.
  - bot.py:116 assigns `entered = True if g.state != "exiting" else False` and never uses it.
  - render.py:269 has a conditional whose two branches are both `game.lives - 1`.
  - bot.py:106 also hard-codes an exiting ghost's start state `(13, 14)` and 30.0 frames as magic numbers.
- **Expected:** Clean code (rubric 20).
- **Evidence:** File:line as quoted above (`grep -n` output in the zip README).
- **Suggested fix:** Delete the dead branches and variable, and take the exit tile and timing from `maze.py` constants.

## Checked and not reported (no provable deviation)
- Reversal timing (on the next tile entry), no reversal when fright ends, and energizer reversal on levels without fright.
- Global counter deactivating at 32 only when Clyde is inside the house.
- Fruit lifetime, extra life only once, and the fruit-sequence HUD.
- Eyes and house speeds (approximations admitted in the README; not in the Dossier tables).
