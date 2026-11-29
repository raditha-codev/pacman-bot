# Audit: `raditha-codev/pacman-bot` branch `mode-ultra`

- Commit audited: `f450c6a0dba87540e498c924309ac0a9daae09eb` (detached worktree, read-only; nothing pushed or committed)
- Environment: Python 3.11.18, pygame 2.6.1, `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`
- Repo suite: `pytest -q` -> **111 passed**. Audit tests (`tests/test_audit_failures.py` in the zip) -> **6 failed** (all 6 cases).
- Benchmark `python bench.py --games 20 --seed 1` (re-run, 2 min 10 s wall): mean 70868.5, median 70080, best 77530, mean levels cleared 7.65, deaths/level 0.0, 20/20 reach level 2. **Matches the README exactly.**

## Rubric

| # | Area | Status | Notes (measured headless unless stated) |
|---|------|--------|------|
| 1 | Maze | pass | 28x31 on 224x288, 240+4 pellets, energizers blink, tunnels wrap, ghost tunnel rate 8/9/10 px per 16 ticks (40/45/50 %), 4 no-up tiles (12,14)(15,14)(12,26)(15,26) |
| 2 | Pac-Man speeds / dot pauses | pass | Measured px/16 ticks: L1 16, fright 18, dots 14.25 (71 %); L2 18/19/15.75; L5 20/20/17.25; L21 18/18/15.75 = Dossier A.1. 1-tick dot / 3-tick energizer pause |
| 3 | Cornering, buffered turns | pass | Pre-turn 3 px from left / 4 px from right, post-turn and buffered intent all tested; but README misstates this (F-05) |
| 4 | Ghost speeds | pass | Measured L1/L2/L5/L21 normal 15/17/19/19, fright 10/11/12/12, tunnel 8/9/10/10, Elroy 16-17/18-19/20-21, eyes 32 = Dossier A.1 |
| 5 | Targeting | pass | Blinky, Pinky 4-ahead + up bug, Inky 2-ahead vector + up bug, Clyde >= 8 tiles, scatter corners (tests + code) |
| 6 | Intersection decisions | pass | One-tile look-ahead, up>left>down>right tie-break, no reversal except signalled |
| 7 | Mode schedule | pass | Measured flips L1 7/27/34/54/59/79/84 s; L2 7/27/34/54/59 s (then 1033 s); L5 5/25/30/50/55 s; timer frozen during fright (360 -> 360 over 120 fright ticks) |
| 8 | Frightened | partial | Durations, PRNG (clockwise retry, reset per level/life), no blue on L17/19+ correct; flash count wrong on short-fright levels (F-02) |
| 9 | Eaten ghosts | pass | Eyes at 32 px/16 ticks, enter house, revive, leave (Blinky: eyes t=7, enter t=146, leave t=158, out t=206); 60-tick ghost-eat freeze |
| 10 | Ghost house | pass | Order Pinky/Inky/Clyde, per-level limits, global 7/17/32 (incl. Clyde-already-out quirk), idle timer 4 s / 3 s from L5 |
| 11 | Cruise Elroy | pass | Thresholds/speeds per level, chases in scatter, suspended after death until Clyde leaves |
| 12 | Collisions | pass | Shared-tile check once per tick; pass-through possible as in arcade; death -> life lost -> READY |
| 13 | Scoring | pass | 10/50, 200-1600 chain reset per energizer, fruit table, 70/170 dots, 560-600 ticks (9.3-10 s), extra life once at 10,000, high score persisted |
| 14 | Flow / presentation | pass | Title roster, bot-driven attract demo, READY!, HUD with blinking 1UP/score/high/lives/fruit row, death anim, GAME OVER, level flash, PAUSED. Intermissions absent (optional) |
| 15 | Controls | pass | Arrows + WASD, P pause, B bot toggle |
| 16 | Engine | pass | Fixed 60 Hz accumulator, seeded replay (same seed gives same game fresh or after other games in one process), headless, no asset files tracked |
| 17 | Bot rules | **fail** | Uses the human intent interface and never mutates state, but reads hidden timers through `Game.clone()` (F-01) |
| 18 | Bot quality | partial | 0 deaths in 20x10 min, but stalls of up to 22.8 s at the end of a level (F-03) |
| 19 | Tests | partial | Fairness test only checks non-mutation; flash test checks the table, not the display (F-04) |
| 20 | Code quality | partial | Clean layout, but stale/incorrect docs and dead code (F-05, F-06) |

## Findings (by severity)

### F-01 - Bot reads hidden game state (scatter/chase timer, exact fright countdown) via full-state clone
- Row 17, **critical**
- **What is wrong:** `Bot._plan` simulates on `game.clone()` (`pacman/bot.py:86`), and `Game.clone()` (`pacman/game.py:134-162`) copies `mode_left`, `phase`, `fright_left`, ghost `dots`, `global_count`, `release_timer`, `fruit_left` and every ghost's `planned` turn. The bot therefore knows exactly when the next forced reversal happens and how many ticks of fright remain, none of which is drawn. The docstring at `game.py:135-140` claims "a planner cannot peek at numbers a player could not know"; README.md:136-137 admits the leak.
- **Expected:** PROMPT.md:56-57: the bot "may read game state the way a player watching the screen could (positions, modes, pellets, timers that are visible)".
- **Evidence:** `probe_bot.py` (120 identical-looking screens from seed 3, re-planned with a fresh `Bot`): changing only `mode_left` to 1 changes the chosen move in **10/120** screens; changing only `fright_left` to another value with the same solid-blue appearance changes it in **5/41** (`test_audit_failures.py::test_bot_decision_ignores_hidden_mode_timer` and `..._exact_fright_ticks_...` both fail, e.g. ticks 703, 1184, 2590 ...). Changing `release_timer` or ghost dot counters changed 0/120 in this sample.
- **Suggested fix:** Give the bot a clone with hidden fields replaced by player-estimable values (e.g. mode timer reset/estimated from elapsed visible time, fright remaining estimated from the blue/flash state), or plan on a reduced "visible state" model; add the audit tests to the suite.

### F-02 - Fewer flashes than the Dossier table on levels with short fright; ghosts flash from the first frame
- Row 8, **minor**
- **What is wrong:** `fright_flashing` is `0 < fright_left <= flashes * 2 * FLASH_TICKS` (`pacman/game.py:177-182`, `FLASH_TICKS = 14` at `pacman/tables.py:119`). When `flashes*28` exceeds the fright time the flash window is cut short: L5 (2 s, 5 flashes = 140 > 120 ticks) shows 4 flashes; L9/L12/L13/L15/L16/L18 (1 s, 3 flashes = 84 > 60 ticks) show 2. On all these levels ghosts flash from tick 0 (never solid blue).
- **Expected:** Dossier Table A.1 "# of Flashes": 5 on L5, 3 on L9, L12, L13, L15, L16, L18.
- **Evidence:** `probe_engine.py` section 2 output: `L5: fright 120 ticks, table flashes 5, white flashes shown 4, flashing starts at tick 0`; `L9: fright 60 ticks, table flashes 3, white flashes shown 2, flashing starts at tick 0`. `test_displayed_flash_count_matches_dossier_table[5|9|12|15]` fail (L9: `2 flashes shown`).
- **Suggested fix:** Derive the flash half-period from the level (e.g. scale it so `flashes` complete flashes fit in the fright time) or use the arcade's shorter flash period, keeping a solid-blue lead-in.

### F-03 - Bot stalls for long stretches near the last dots
- Row 18, **minor**
- **What is wrong:** Over 8 seeds x 10 min the longest no-dot stretch (outside fright/eat pauses) reached **22.8 s** (seed 6, level 5, 2 dots left) and 7.6 s (seed 2, L4, 72 dots left); level 5 on seed 6 took 86 s vs ~57-68 s typical. The README (README.md:134-135) acknowledges stalls. Benchmark itself verified: 0 deaths, 7.65 levels cleared.
- **Expected:** PROMPT bot quality: no stalls/oscillation; a bot clearing the board should not idle ~23 s with 2 dots left.
- **Evidence:** `probe_bot_quality.py` output: `seed 6: longest no-dot stretch 22.8s at (level, dots_left)=(5, 2); reversals 315 (0.56/s)`; other seeds 4.8-7.6 s.
- **Suggested fix:** When few dots remain, raise the dot pull / lower the risk penalty with time since last dot, or plan a full path to the remaining dots instead of the 240-tick avoid list (`pacman/bot.py:56-76`).

### F-04 - Tests do not check the behaviour they claim for bot fairness and flashes
- Row 19, **minor**
- **What is wrong:** `test_bot_only_reads_the_game` (`tests/test_bot_and_ui.py:20-27`) only asserts the game is not mutated, not that the bot ignores invisible state; `test_clone_is_independent_and_hides_the_random_generators` only checks RNGs. `test_frightened_durations_and_flashes` (`tests/test_timing.py:46-50`) checks the `flashes` table values, never what `fright_white` actually displays, so F-01 and F-02 pass the suite.
- **Expected:** Tests that prove rubric rows 8 and 17 (PROMPT.md:56-57; Dossier A.1 flashes).
- **Evidence:** Repo suite 111 passed while `tests/test_audit_failures.py` (6 failures) shows both defects.
- **Suggested fix:** Add the audit tests (hidden-state invariance of `Bot.choose`, displayed flash count per level) to `tests/`.

### F-05 - README fidelity notes contradict the code (cornering)
- Row 20, **cosmetic**
- **What is wrong:** README.md:103 and README.md:138 say the post-turn is not modelled and the turn window is 4 px for every direction, but the code and tests implement post-turn and 3 px/4 px by approach (`tests/test_movement.py::test_preturn_pixels_three_from_left_four_from_right`, `::test_post_turn`, both passing).
- **Expected:** Dossier "Cornering": pre-turn/post-turn of 3 or 4 px depending on approach (implemented) - docs should say so.
- **Evidence:** file:line above; those two tests pass in the 111-test run.
- **Suggested fix:** Update README row 2 to "done" and remove the cornering bullet from Known bugs.

### F-06 - Dead configuration branch in the bot
- Row 20, **cosmetic**
- **What is wrong:** `self.cut_at_budget = True` (`pacman/bot.py:25`) is never changed anywhere, so the "carry on straight" branch at `pacman/bot.py:134-135` is unreachable; `_ENERGIZERS_LEFT` (`pacman/bot.py:170`) is a function named like a constant.
- **Expected:** No dead code (rubric row 20).
- **Evidence:** `grep -n cut_at_budget pacman/*.py` -> only lines 25 and 132.
- **Suggested fix:** Delete the flag and unreachable branch; rename the helper to `_energizers_left`.

## Not findings (checked and dropped)
- Frightened PRNG is an LCG, not the arcade's ROM-address PRNG (README.md:144): behaviour rules (random first try, clockwise retry, reset per level/life) match the Dossier; exact paths cannot be proved wrong without the ROM sequence.
- Bench determinism: seed 5 gives identical results run alone or after seeds 1/2 in the same process despite the shared `_CLONE_RNG`.
- Intermissions/level-256/attract demo script: optional or presentation-only and admitted in README.

## Reproduce
```
git worktree add --detach ../pacman-ultra origin/mode-ultra && cd ../pacman-ultra
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
PYTHONPATH=.:tests python <zip>/probe_engine.py
PYTHONPATH=. python <zip>/probe_bot.py
PYTHONPATH=. python <zip>/probe_bot_quality.py 1 2 3 4 5 6 7 8
cp <zip>/tests/test_audit_failures.py tests/ && python -m pytest -q tests/test_audit_failures.py
```
