# Fidelity and quality audit: `swe-2.1`

Repo `raditha-codev/pacman-bot`, branch `swe-2.1`, commit `680f54d8187030dbec53b50d143b8f493bc8e770`. Read-only audit, Python 3.11.18, pygame 2.6.1, headless (SDL dummy drivers).

Existing suite: `pytest -q` gives 27 passed. Benchmark output in F-16. The audit's failing tests are in `probes/tests_audit/test_audit_failures.py`: 13 tests, all fail on this commit.

Probe outputs: `probes/probe_all_output.txt` (P1-P14) and `probes/probe_bot_output.txt` (B1-B3). Dossier references are to https://pacman.holenet.info/.

## Rubric

| # | Row | Status | Notes |
|---|---|---|---|
| 1 | Maze | pass | 28x31 map, 240 dots, 4 energizers, tunnel row 14, 4 no-up tiles (12,11),(15,11),(12,23),(15,23) all verified; energizer blink is wall-clock driven (see F-14). |
| 2 | Pac-Man speeds and dot pauses | pass | P1: measured px/tick equals Table A.1 for L1/L2/L5/L21 normal and fright; 1 frozen frame per dot, 3 per energizer. |
| 3 | Cornering and buffered input | partial | Buffered input and 1-frame-per-pixel lateness are correct, but the turn windows are not direction-dependent and post-turns snap instead of moving diagonally. |
| 4 | Ghost speeds | partial | Normal, tunnel, Elroy and fright speeds match Table A.1; a frightened ghost in the tunnel keeps fright speed instead of the tunnel speed. |
| 5 | Targeting | partial | Blinky, Pinky and Inky (with up bugs) and Clyde's 8-tile rule are correct; scatter targets sit inside the maze instead of in dead space. |
| 6 | Intersection decisions | partial | Distance plus up>left>down>right tie-break and the no-reverse rule are correct; decisions are made at the tile centre with no look-ahead, and forced reversals apply instantly mid-tile. |
| 7 | Mode schedule | pass | P6: L1, L2 and L5 transitions match the Dossier (7/20/7/20/5/20/5, 1033 s and 1037 s variants); clock pauses during fright; reversals happen on change. |
| 8 | Frightened | partial | Durations and flash counts per level and no fright on L17/L19+ are correct. The PRNG is never reset, flash half-cycles are 11 frames instead of 14, and revived ghosts are frightened again. |
| 9 | Eaten ghosts | fail | Eyes return and revive, but there is no ghost-eaten freeze, and a revived ghost turns blue again and can be eaten a second time on the same energizer. |
| 10 | Ghost house | partial | Release order, personal limits, global 7/17/32 counter and the 4 s/3 s timer are correct (P10). Revived ghosts skip the dot-counter logic. |
| 11 | Cruise Elroy | pass | P11: thresholds and speeds are correct, he chases during scatter, and Elroy is suspended after a death while Clyde is in the house. |
| 12 | Collisions | pass | Tile-based check after all moves, so pass-through is possible as in the arcade; death leads to life loss and game over. |
| 13 | Scoring | pass | 10/50 points, 200-1600 chain, fruit table, fruit at 70/170 dots for 9-10 s, one extra life at 10,000 and high score are correct (the re-eat bonus is under row 9). |
| 14 | Flow and presentation | partial | READY!, game over, level-clear flash and pause exist. The attract screen is text only; there are no score popups, the death animation has no mouth, and the fruit counter shows 5 symbols instead of 7. |
| 15 | Controls | partial | Arrows/WASD, P and B work in game, but pressing B on the title screen crashes the program. |
| 16 | Engine | pass | Fixed 60 Hz accumulator, seeded RNG, identical traces across PYTHONHASHSEED values (B3), runs headless, all art and sound generated in code. |
| 17 | Bot rules | fail | One intent per tick, and it never mutates state (P14 assert). It reads the hidden exact fright and fruit timers, and its decisions change with them. |
| 18 | Bot quality | partial | Benchmark runs and prints every spec field (README gives no numbers to compare). The bot is weak: mean 1.55 levels cleared, every game over by 270 s, no game past level 4. |
| 19 | Tests | partial | 27 tests pass, but several are weak or mislabelled and many rubric rows have no coverage. |
| 20 | Code quality | partial | Clear module split, but there is a crash path, 7 unused imports, unused helpers, hard-coded pixel numbers and a getter with side effects. |

## Findings (by severity)

### F-01 [critical] (row 17): Bot reads the hidden frightened timer and uses it as a decision threshold

- **Location:** `pacman/bot.py:114`
- **Evidence / expected:** pacman/bot.py:114-116 uses state['frightened_timer'] (exact seconds, exposed at pacman/game.py:416). On screen a player only sees blue or flashing. probe_bot.py B1: during the flash window, timer=1.05 and timer=0.95 look identical but give different directions on 474/1243 (seed 1), 429/756 (seed 2) and 333/807 (seed 3) ticks.
- **Suggested fix:** Drop frightened_timer from visible_state; let the bot use only blue vs flashing (and the level's known fright length counted from when it saw the energizer eaten).

### F-02 [critical] (row 17): Bot reads the hidden fruit timer

- **Location:** `pacman/bot.py:113`
- **Evidence / expected:** pacman/bot.py:113 adds min(timer, 5) using the fruit's remaining time (pacman/game.py:419). This is not shown on screen. probe_all.py P14: fruit timer 9.9 vs 0.2 changes the decision on 34/1699 fruit-visible ticks.
- **Suggested fix:** Remove the fruit timer from visible_state; the bot may track elapsed time since it saw the fruit appear.

### F-03 [major] (row 9): Revived ghost is frightened again and can be re-eaten on the same energizer

- **Location:** `pacman/game.py:155`
- **Evidence / expected:** Fright is one global flag (game.py:155-158, used at game.py:334 and entities.py:270), so any 'active' ghost counts as frightened. P9: Blinky's eyes revived after 70 ticks with 4.83 s of fright left, came out blue at fright speed, and Pac-Man ate him again for +400. The Dossier says an eaten ghost is resurrected and exits 'to chase Pac-Man once again'. Failing test: test_r9_revived_ghost_is_not_frightened_again.
- **Suggested fix:** Track fright per ghost: set it on the ghosts present when the energizer is eaten, and clear it when a ghost is eaten or revived.

### F-04 [major] (row 9): No game freeze or score display when a ghost is eaten

- **Location:** `pacman/game.py:334`
- **Evidence / expected:** check_collisions (game.py:334-340) adds points and play continues. P9b: on the next tick Pac-Man moved 1.136 px and every ghost moved. The arcade freezes play for about 1 s while the score is shown (masonicGIT energizer.js:9-10, pointsDuration = 1). Failing test: test_r9_game_freezes_after_eating_ghost.
- **Suggested fix:** Add an 'eat_ghost' freeze state of about 60 ticks that hides Pac-Man and the eaten ghost and draws the 200/400/800/1600 value (eyes keep moving).

### F-05 [major] (row 15): Pressing B on the title screen crashes the game

- **Location:** `pacman/game.py:156`
- **Evidence / expected:** Game(autostart=False) never runs reset_mode_clock, so frightened_timer and schedule do not exist. main.py:214-221 then calls bot.choose(game.visible_state()) and game.py:156 raises AttributeError: 'Game' object has no attribute 'frightened_timer' (P13). Failing test: test_r20_visible_state_before_start_does_not_crash.
- **Suggested fix:** Set schedule, mode_index and frightened_timer in __init__ (call reset_mode_clock), or skip bot.choose outside play states.

### F-16 [major] (row 18): Bot is weak: average 1.55 levels cleared, never past level 4

- **Location:** `pacman/bot.py:44`
- **Evidence / expected:** `python bench.py --games 20 --seed 1` reproduced: mean 12932.5, median 12490, best 20570, mean levels cleared 1.55, deaths per level {1:30, 2:27, 3:11, 4:4}, reached level 2+ 19/20. Every game was over before the 10-minute cap (longest 269.6 s). probe_bot.py B2 (seeds 1-10): 36 deaths (Pinky 14, Blinky 12, Inky 6, Clyde 4), 48.9 reversals per minute. Its danger model is distance/6 with no simulation of ghost moves (bot.py:44-61). The panic override only triggers within 2 tiles (bot.py:140).
- **Suggested fix:** Predict ghost moves a few ticks ahead using the visible targeting rules, and avoid dead-end corridors when a ghost is chasing.

### F-07 [minor] (row 3): Post-turn snaps to the centreline instead of moving diagonally

- **Location:** `pacman/entities.py:149`
- **Evidence / expected:** Late turns call _snap_perpendicular (entities.py:149-150). P2: a turn 3 px past centre jumps 3.434 px sideways in one tick. The Dossier says a pre-turn or post-turn moves 'one pixel in his new direction for every pixel traveled in his old direction'. Failing test: test_r3_post_turn_does_not_teleport.
- **Suggested fix:** Use the same corner_direction path for post-turns, moving back toward the centre at 1 px per px.

### F-08 [minor] (row 3): Turn windows are the same in every direction

- **Location:** `pacman/entities.py:134`
- **Evidence / expected:** entities.py:134 accepts -3.5 <= along <= 4.0 for every direction. P2: pre-turns are accepted 4 px early and post-turns up to 3 px late from both the left and the right. The Dossier says entering from the left gives 3 pre-turn and 4 post-turn pixels, and from the right 4 pre and 3 post (same for top and bottom). Failing test: test_r3_pre_turn_window_from_left_is_three_pixels.
- **Suggested fix:** Make the window depend on the approach direction (3/4 or 4/3 pixels) using the integer pixel position inside the tile.

### F-06 [minor] (row 4): Frightened ghosts ignore the tunnel slowdown

- **Location:** `pacman/game.py:315`
- **Evidence / expected:** ghost_speed checks fright before the tunnel (game.py:315-318). P3, L1: a frightened ghost in the tunnel moves 0.6313 px/tick instead of 0.5051 (40%). The Dossier says the tunnel slowdown 'is always enforced'; masonicGIT Ghost.js:150 also checks the tunnel first. Failing test: test_r4_frightened_ghost_slows_in_tunnel.
- **Suggested fix:** Check in_tunnel() before the frightened speed (eyes and house states stay exempt).

### F-11 [minor] (row 5): Scatter targets are inside the maze, not in dead space

- **Location:** `pacman/constants.py:33`
- **Evidence / expected:** SCATTER_CORNERS = (25,0),(2,0),(27,30),(0,30) (constants.py:33-38). The Dossier says the targets are 'in dead space above or below the actual maze', i.e. (25,-3),(2,-3),(27,32),(0,32) in maze coordinates. P4: this changes 3 (Blinky), 3 (Pinky), 5 (Inky) and 5 (Clyde) intersection decisions, e.g. Blinky at (21,1) heading left picks down instead of left.
- **Suggested fix:** Use (25,-3),(2,-3),(27,32),(0,32).

### F-09 [minor] (row 6): Ghosts have no one-tile look-ahead

- **Location:** `pacman/entities.py:367`
- **Evidence / expected:** update_active calls choose_direction for the current tile when the ghost reaches its centre (entities.py:367-379). P5 log: Blinky decides at (108,92), the centre of tile (13,11). The Dossier says that when a ghost enters a new tile it decides then what to do at the next tile. This changes when targets are sampled, which affects head-fakes and patterns.
- **Suggested fix:** On entering a tile, compute and store the direction for the next tile, then apply it at that tile's centre.

### F-10 [minor] (row 6): Forced reversals apply instantly mid-tile

- **Location:** `pacman/game.py:290`
- **Evidence / expected:** game.py:290-292 and 273-274 flip ghost.direction straight away. P5: at the mode change Blinky reverses at y=138.27, in the middle of a tile. The Dossier says ghosts may continue 'for a fraction of a second' until they enter the next tile. Failing test: test_r6_reversal_waits_for_next_tile.
- **Suggested fix:** Set a per-ghost reverse_pending flag and apply it on the next tile entry.

### F-12 [minor] (row 8): Frightened PRNG is never reset and is shared with the fruit timer

- **Location:** `pacman/game.py:48`
- **Evidence / expected:** A single random.Random(seed) is created once (game.py:48) and also drives the fruit duration (game.py:260). P8: the RNG state is not reset after a death or at level start. The Dossier says the PRNG 'gets reset with the same initial seed value at the start of each new level and whenever a life is lost'. Failing test: test_r8_prng_reset_on_life_lost_and_level_start.
- **Suggested fix:** Use a separate fright PRNG reseeded in start_level and reset_after_death, and keep a separate RNG for the fruit timer.

### F-13 [minor] (row 8): Fright flash timing is too fast

- **Location:** `pacman/render.py:199`
- **Evidence / expected:** render.py:199-202 uses 0.36 s per flash and 0.18 s per colour. P7: each white phase lasts 10-11 frames. masonicGIT energizer.js:30-31 quotes Pittman: 'The ghosts change colors every 14 game cycles'.
- **Suggested fix:** Base flashing on game ticks with 14 frames per colour (28 per flash).

### F-15 [minor] (row 10): Revived ghosts bypass the house dot-counter logic

- **Location:** `pacman/entities.py:346`
- **Evidence / expected:** update_entering sets state 'leaving' straight away (entities.py:346-347). In the Dossier's global-counter exploit, eaten ghosts 'will still be using the global dot counter to determine when to leave' and stay stuck once it passes 7/17/32. Here they always leave at once.
- **Suggested fix:** Return revived ghosts to 'house' and let the normal release logic run (Blinky leaves immediately).

### F-14 [minor] (row 14): Presentation gaps: attract screen, score popups, death animation, fruit counter

- **Location:** `pacman/render.py:239`
- **Evidence / expected:** Attract is static text only (render.py:246-250). Ghost and fruit points are never drawn. The death animation is a shrinking outline and the computed `mouth` is unused (render.py:175-180). The fruit counter shows 5 symbols (render.py:239-241), but the Dossier says 'the last six rounds completed, plus the current round' (7). Energizer blink uses pygame.time.get_ticks() (render.py:145), not the game tick. Failing test: test_r14_fruit_counter_shows_seven_symbols.
- **Suggested fix:** Show 7 fruit symbols, draw score popups, animate the death with the mouth, drive the blink from tick_count, and add a ghost roster/demo to attract.

### F-17 [minor] (row 19): Tests are weak or mislabelled

- **Location:** `tests/test_core.py:151`
- **Evidence / expected:** test_restricted_tiles_forbid_up_in_scatter_and_chase picks next(iter(set)) and is wrapped in an `if`, so it may assert nothing. test_ghost_direction_choice_distance_and_tie_order has no tie. test_fruit_eaten_scores_value asserts >=100, not ==100. test_pacman_buffered_early_corner_turn only calls try_turn() and never measures the cornering gain. test_level_speed_and_fright_tables spot-checks 8 table cells. Most tests set internals directly instead of running ticks.
- **Suggested fix:** Parametrise over all 4 no-up tiles, add real tie cases for every direction, assert exact values, and drive behaviour through Game.tick.

### F-18 [minor] (row 19): No test coverage for several rubric rows

- **Location:** `tests/test_core.py`
- **Evidence / expected:** No tests for: dot-eating pauses, ghost speeds in motion (fright, tunnel, eyes), Elroy chasing in scatter or suspension after death, no-dot release timer, fright duration and flash counts, PRNG, ghost-eaten freeze and revive, fruit expiry, pause, level clear, bot information limits. My probes (P3, P7, P9) found defects in exactly these areas.
- **Suggested fix:** Add tick-driven tests per rubric row, starting with the failing tests in probes/tests_audit.

### F-19 [minor] (row 20): Dead code and unused imports

- **Location:** `pacman/maze.py:138`
- **Evidence / expected:** ruff F401 reports 7 unused imports: bench.py:5 json, entities.py:6 random, game.py:15 LEFT, game.py:17 RIGHT, render.py:15 MAZE_W, tests/test_core.py:1 math, :16 Ghost. Never called: Maze.first_step_toward (maze.py:151), Maze.closest_tile (maze.py:138), Maze.is_intersection (maze.py:87), Actor.center_distance and Ghost.near_center (entities.py:51, 307). The `mouth` variable at render.py:178 is unused.
- **Suggested fix:** Remove them, or use them where they were intended.

### F-20 [minor] (row 20): Magic numbers, defensive getattr and a getter with side effects

- **Location:** `pacman/game.py:190`
- **Evidence / expected:** House pixel positions are hard-coded (112.0/92.0/116.0 at entities.py:218-229, 317-342), as are eye and house speeds (150 and 60 at game.py:312-314) and 1.6 in render.py:177 (duplicates DEATH_SECONDS). getattr(self, 'elroy_suspended') appears at game.py:193 and game.py:349. elroy_level(), a query, clears elroy_suspended (game.py:196). exit_direction is first set outside __init__ (entities.py:234).
- **Suggested fix:** Move these values into named constants, set all attributes in __init__, and make elroy_level side-effect free.

## Verified as matching the original (no finding)

Pac-Man speed table and dot pauses (P1); ghost normal, tunnel and Elroy speeds (P3); targeting including both up bugs; mode schedules for L1, L2-4 and L5+ with fright pause (P6); fright durations and flash counts, with no blue time on L17 and L19+ (P7); house release timer (4 s, 3 s from L5) and release order (P10); global counter at 7/17/32; Elroy thresholds, chasing in scatter and suspension after death (P11); scoring tables; deterministic replay across PYTHONHASHSEED values (B3); bot never mutates game state (P14).
