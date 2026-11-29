# Audit: `raditha-codev/pacman-bot` branch `swe-2-flash`

- Commit audited: `38629bc57d88ea88bf9c8cdfaf4c97c8afb0fe10`. This was a read-only audit. The audited tree has no modifications.
- Environment: Python 3.11 and pygame 2.6.1, run headless (`SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`).
- Branch tests: `pytest -q` gives **30 passed**. Audit tests (`tests/test_audit_failing.py` in the zip) give **24 failed, 2 passed**. The 2 passes are the baseline parametrize cases.
- Benchmark: `python bench.py --games 20 --seed 1` gives mean 29,667, median 30,870, best 33,870, worst 20,550. Mean levels cleared is 7.45, deaths per level is 0.213, and 20 of 20 games reached L2 (wall time 69 s). The output is reproduced in `bench_results.json`.
- Probes are in `probes/*.py` and each has a matching `*.out`. Screenshots are in `screens/`. To run them: `cd <checkout> && REPO=$PWD SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python <probe>`.

## Rubric

| # | Row | Status | Findings |
|---|-----|--------|----------|
| 1 | Maze | partial | F07, F02 |
| 2 | Pac-Man speeds, dot pauses | pass | Measured 0.80/1.00/0.90 of full speed on L1/L5/L21, and 7 dots gave 7 stall frames (`probe_speeds.out`). The tables match the Dossier. |
| 3 | Cornering, queued input | partial | F24, F25 |
| 4 | Ghost speeds | partial | F08 |
| 5 | Targeting | pass | Blinky, Pinky and Inky (including the up bug), Clyde and the corners match the Birch article and the Dossier (entities.py:209-238). |
| 6 | Intersection decisions | fail | F01, F02 |
| 7 | Mode schedule | pass | L1, L2-4 and L5+ tables match (constants.py:229-249). The timer pauses during fright (game.py:242-256). The fright-reversal defects are filed under row 8. |
| 8 | Frightened | fail | F05, F06, F12, F13, F28 |
| 9 | Eaten ghosts | partial | F09. Eyes reach the house and revive: 21 of 21, 15 of 16 and 30 of 31 in `probe_ghost_stuck.out`. |
| 10 | Ghost house | partial | F10, F11 |
| 11 | Cruise Elroy | pass | Thresholds and speeds L1-21+ match the Dossier. Elroy chases in scatter and is suspended after death until Clyde leaves (game.py:135, 338). The tunnel-speed defect is F08. |
| 12 | Collisions | pass | Tile-equality check, so pass-through is reproduced as in the arcade. Death and life loss work. |
| 13 | Scoring | fail | F04, F19, F20, F21, F22 |
| 14 | Flow and presentation | fail | F14, F15, F16, F17, F23 |
| 15 | Controls | fail | F18 |
| 16 | Engine | pass | Fixed 60 Hz tick. The same seed gives an identical per-tick hash (`probe_determinism.out`). Runs headless. Sprites are drawn in code. |
| 17 | Bot rules | pass | The bot reads only visible state (tiles, pellets, ghost blue/normal, level) and returns one direction per tick through `set_pacman_direction`. It mutates nothing. |
| 18 | Bot quality and benchmark | partial | F26 |
| 19 | Tests | fail | F27 |
| 20 | Code quality | partial | F29, F30 |

## Findings (ordered by severity)

### F01: Ghosts get stuck at corners because look-ahead decisions are applied on the current tile (row 6, critical)
- **What is wrong.** `_choose_direction` evaluates exits of the *next* tile (`_decision_tile`, entities.py:249-259). `_maybe_decide` (entities.py:416ff) then applies the chosen direction while the ghost is still on the current tile. At corners such as (17,14) and (10,14) beside the house, the ghost turns into a wall, gets snapped back, and alternates right/down forever. Combined with F02, an idle Pac-Man is never caught.
- **Expected.** The Dossier ("Maze Logic 101") and Birch say a ghost decides one tile ahead and applies that direction when it reaches the centre of the new tile. Ghosts never stall.
- **Evidence.**
  - `probe_stuck_micro.out`: Blinky reaches (17,14) at tick 12, then from tick 16 to tick 399 alternates x 140.0/140.95 with dir right/down and never leaves the tile.
  - `probe_ghost_stuck.out` (3 bot games of 3 minutes each): each ghost spends 10-30% of play ticks stuck for 2 s or more on one tile (seed 1: blinky 1787 of 9901 ticks; about 50 episodes per game).
  - `probe_idle.out`: Pac-Man given no input survives 300 s with 0 deaths on seeds 1-3.
  - Failing tests: `test_ghost_does_not_jitter_at_corner_next_to_house` and `test_idle_pacman_is_caught_within_60_seconds`.
- **Fix.** Store the chosen direction as `next_dir` when the ghost enters a tile, and apply it only when the ghost crosses that tile's centre. Then compute the next decision for the tile after that.

### F02: Ghosts cannot use the side tunnel (rows 6 and 1, critical)
- **What is wrong.** `_open_dirs` (entities.py:241-247) calls `is_walkable_ghost(tx+dx, ty)` without wrapping. At tile 27 or 0 of row 17, the only "open" exit is backwards, so the ghost is forced to reverse inside the tunnel.
- **Expected.** The Dossier says the tunnel connects both sides for all actors, and ghosts slow down while traversing it.
- **Evidence.**
  - `probe_tunnel_ghost.out`: Blinky (chase, Pac-Man at (3,17)) heads right, reverses at x=211 (tile 26), then stalls at (19,17) because of F01. `wrapped through tunnel: False`.
  - `probe_ghost_trace.out`: `ghost_tunnel_wraps: 0` across 5 bot games of 600 s each.
  - Failing test: `test_ghost_wraps_through_side_tunnel`.
- **Fix.** Wrap x (`maze.wrap_x` on tile x) in `_open_dirs` and `_decision_tile` when on `TUNNEL_ROW`.

### F18: `python main.py` never opens a window, so a human cannot play (row 15, critical)
- **What is wrong.** main.py:15 does `os.environ.setdefault("SDL_VIDEODRIVER", ... "dummy")`. main.py:42 then sets `headless` whenever the driver is `dummy`. As a result, every launch is headless and keyboard events are never polled (main.py:62).
- **Expected.** PROMPT.md:21 says headless mode is for the benchmark and tests. The normal run must show the game and accept arrows/WASD, P and B.
- **Evidence.**
  - `probe_main_headless.out`: with `SDL_VIDEODRIVER` unset and `DISPLAY=:0`, it prints `Renderer(headless=True); SDL_VIDEODRIVER='dummy'`.
  - Failing test: `test_main_opens_a_window_by_default`.
- **Fix.** Set the dummy driver only when `--headless` is passed.

### F04: Ghost-eat chain never escalates (row 13, major)
- **What is wrong.** `eaten_chain` is stored per ghost (entities.py:175) and indexed in `_eat_ghost` (game.py:395-399). Each ghost's first eat therefore always scores 200.
- **Expected.** The Dossier (scoring table) gives 200/400/800/1600 for consecutive ghosts on one energizer.
- **Evidence.**
  - `probe_rules.out` P1 observed `[200, 200, 200, 200]`.
  - `probe_ghost_trace.out` shows only 200/400/600 increments in full games.
  - Failing test: `test_ghost_chain_200_400_800_1600`.
- **Fix.** Keep one `ghost_chain` counter on `Game`, reset it in `_trigger_fright`, and use it in `_eat_ghost`.

### F05: No reversal when fright starts, and a stale reversal fires after fright ends (row 8, major)
- **What is wrong.** `_trigger_fright` sets `reverse_pending` (game.py:300-310). The frightened branch of `_choose_direction` (entities.py:284-292) returns before `reverse_pending` is consumed (entities.py:296-300). The flag therefore survives the whole fright and makes the ghost reverse when fright ends.
- **Expected.** The Dossier ("Frightened" and "Scatter, Chase, Repeat") says ghosts reverse when entering frightened mode and do not reverse when it ends.
- **Evidence.**
  - `probe_rules.out` P3: `reversed? False`. `reverse_pending` was True during fright and still True after fright ended.
  - Failing tests: `test_ghosts_reverse_when_fright_starts` and `test_no_reversal_pending_after_fright_ends`.
- **Fix.** Handle `reverse_pending` before the frightened branch.

### F06: Ghosts in or leaving the house are not frightened by an energizer (row 8, major)
- **What is wrong.** game.py:307 sets `frightened` only for `state == "normal"`.
- **Expected.** The Dossier says all non-eyes ghosts, including those in the house, turn blue and stay blue when they come out.
- **Evidence.**
  - `probe_rules.out` P4: `pinky ('leaving', False), inky ('house', False), clyde ('house', False)`.
  - Failing test: `test_house_ghosts_frightened_by_energizer`.
- **Fix.** Apply `frightened` to the `house`, `leaving` and `normal` states, leaving only eyes and entering ghosts out.

### F07: Tunnel slowdown applies along the whole of row 17 (row 1, major)
- **What is wrong.** `is_in_tunnel(y)` returns `y == 17` (maze.py:44-45), and game.py:182 uses it. Ghosts are therefore slowed in the open corridor between the side walls (columns 6-21).
- **Expected.** The Dossier says the slowdown applies only inside the tunnel (row 17, columns 0-5 and 22-27).
- **Evidence.**
  - `probe_rules.out` P5: the ghost at (8,17) and at (19,17) has speed 0.5051, which is the tunnel speed. Normal speed is 0.9470.
  - Failing test: `test_tunnel_slowdown_only_inside_tunnel`.
- **Fix.** Make `is_in_tunnel(x, y)` check row 17 and `x <= 5 or x >= 22`.

### F08: Fright and Elroy speeds override the tunnel slowdown (row 4, major)
- **What is wrong.** In `_update_speeds` (game.py:174-182), the fright and Elroy branches win over the tunnel branch.
- **Expected.** The Dossier speed table says tunnel speed applies to every ghost in the tunnel, including frightened ghosts and Elroy.
- **Evidence.**
  - `probe_rules.out` P5: the frightened ghost in the tunnel moves at 0.6313 (tunnel 0.5051). Elroy-2 in the tunnel moves at 1.0732.
  - Failing test: `test_frightened_ghost_slowed_in_tunnel`.
- **Fix.** Check the tunnel first (after eyes), then fright, then Elroy.

### F09: No freeze after eating a ghost (row 9, major)
- **What is wrong.** `_eat_ghost` (game.py:395-399) only adds points. Play continues on the next tick.
- **Expected.** The Dossier says the game pauses for about 1 s while the score is shown (eyes and other actors frozen).
- **Evidence.**
  - `probe_rules.out` P2: Pac-Man dx on the next tick was -1.01.
  - Failing test: `test_score_freeze_after_eating_ghost`.
- **Fix.** Add a freeze-timer state (about 60 ticks) that skips the actor updates and shows the points.

### F10: Energizers do not advance the house dot counters (row 10, major)
- **What is wrong.** `_after_dot` returns early for energizers (game.py:279-281), before the personal and global counters are updated.
- **Expected.** The Dossier ("Home Sweet Home") says each dot or energizer eaten increments the counter.
- **Evidence.**
  - `probe_rules.out` P6: Inky's counter stayed at 0 and the global counter stayed at 0.
  - Failing test: `test_energizer_counts_for_house_dot_counter`.
- **Fix.** Run the counter, fruit and Elroy logic for both pellet types, and only add the fright trigger for energizers.

### F11: No-dot timer is disabled while the global counter is active, after a death (row 10, major)
- **What is wrong.** The timer only runs in the `else` branch of `_tick_house` (game.py:346-358).
- **Expected.** The Dossier says the 4 s timer (3 s from L5) is always active and releases the next ghost if Pac-Man stops eating.
- **Evidence.**
  - `probe_rules.out` P7: 10 s after a death with no dots eaten, all three ghosts were still in the house. A fresh level forced Inky out at tick 240.
  - Failing test: `test_no_dot_timer_forces_ghost_out_after_death`.
- **Fix.** Evaluate the timer regardless of `global_counter_active`.

### F12: Fright PRNG is not reset after losing a life (row 8, major)
- **What is wrong.** `new_life_positions` (game.py:118-146) does not reseed `_rng`. Only `_build_level` does (game.py:66).
- **Expected.** The Dossier ("Frightened") says the PRNG is reset at each level start and after each life is lost, which makes patterns possible.
- **Evidence.**
  - `probe_rules.out` P8 observed `False`.
  - Failing test: `test_fright_rng_reset_after_life_lost`.
- **Fix.** Reseed the shared RNG in `new_life_positions`.

### F19: High score is never updated (row 13, major)
- **What is wrong.** `high_score` is only set in the constructor (game.py:50).
- **Expected.** The Dossier says the HUD high score tracks the best score.
- **Evidence.**
  - `probe_rules.out` P16: at game over the score was 5000 and `high_score` was 0.
  - Failing test: `test_high_score_tracks_score`.
- **Fix.** Update `high_score = max(high_score, score)` whenever the score changes, and carry it into new games.

### F14: Attract/title screen is unreachable (row 14, major)
- **What is wrong.** game.py:54 sets `ATTRACT`, but `_build_level` overwrites it with `READY` (game.py:83) inside the constructor.
- **Expected.** PROMPT.md:49 says the game shows the attract/title screen, then READY!.
- **Evidence.**
  - `probe_rules.out` P13: `Game()` starts in state `ready`.
  - Failing test: `test_new_game_starts_in_attract_mode`.
- **Fix.** Do not set `READY` in the constructor path. Enter READY from `start_game`.

### F15: HUD has no lives or fruit-level indicator, and the high score is at the bottom (row 14, major)
- **What is wrong.** `_draw_hud` (render.py:195-199) draws only the score and `HI` text.
- **Expected.** PROMPT.md and the arcade layout: score and high score on top, remaining lives at bottom-left, and fruit level indicator at bottom-right.
- **Evidence.** `screens/02_playing.png` shows no lives or fruit icons, and there is no lives drawing anywhere in render.py.
- **Fix.** Draw the 1UP and HIGH SCORE labels on top, life icons for `lives-1`, and up to 7 recent fruit icons at the bottom.

### F26: Benchmark numbers are inflated by the broken ghosts (row 18, major)
- **What is wrong.** All 20 games hit the 600 s cap around L8-9 with about 0.2 deaths per level. This difficulty comes from F01 and F02: ghosts spend 10-30% of the time stuck and never use the tunnel, and an idle Pac-Man is never caught.
- **Expected.** The arcade difficulty from the Dossier. The benchmark should measure the bot, not inert ghosts.
- **Evidence.**
  - `bench_results.json` summary as listed above.
  - `probe_idle.out` and `probe_ghost_stuck.out`.
- **Fix.** Fix F01 and F02 and rerun `bench.py` before judging the bot. Add a stall/oscillation metric to the benchmark output.

### F27: Tests assert constants and miss behaviour (row 19, major)
- **What is wrong.** Several tests check constants or do arithmetic themselves instead of exercising the game:
  - `test_ghost_eat_chain_points` (tests/test_pacman.py:295) asserts the constant list.
  - `test_pellet_scoring` (:288) adds 10 itself.
  - `test_fright_times` and `test_speeds` (:236-250) assert table values.
  There are no tests for ghost movement over time, the tunnel for ghosts, reversals, house timers, freeze, high score, fruit lifecycle, attract or the HUD.
- **Expected.** Tests should exercise the rubric behaviours through the game loop.
- **Evidence.** The branch suite passes 30/30 while the audit suite fails 24 behavioural checks (`tests/pytest_output.txt`).
- **Fix.** Replace the constant assertions with tick-driven scenarios like those in `test_audit_failing.py`.

### F13: Frightened direction search is not clockwise (row 8, minor)
- **What is wrong.** The rotation uses `TIE_BREAK_ORDER = up, left, down, right` (entities.py:290, maze.py:95).
- **Expected.** The Dossier ("Frightened") says to try the random direction first, then proceed clockwise: up, right, down, left.
- **Evidence.**
  - `probe_rules.out` P9.
  - Failing test: `test_frightened_search_order_is_clockwise`.
- **Fix.** Use a separate clockwise list for the frightened rotation.

### F28: Per-level flash counts are ignored (row 8, minor)
- **What is wrong.** `flashes` in `_LEVELS` is never read (grep finds it only in constants.py). The renderer flashes whenever `fright_timer < 120` with an 8-frame cadence (render.py:152).
- **Expected.** The Dossier (Table A.1) gives 5 or 3 flashes depending on level, with each flash lasting 14 frames per colour (about 28 frames per flash). The flash start should come from the per-level flash count.
- **Evidence.** File and line as above, plus `grep -n flashes pacman/*.py`.
- **Fix.** Start flashing at `flashes * 28` ticks before fright ends and toggle every 14 ticks.

### F16: No death animation and no level-clear maze flash (row 14, minor)
- **What is wrong.** `_draw_pacman` returns when `not pm.alive` (render.py:122-124), so Pac-Man simply vanishes during `DYING`. The maze surface is static during `CLEAR` (render.py:84-104).
- **Expected.** PROMPT.md:49-52 and the arcade: the death shrink animation, and the maze flashing white/blue at level clear.
- **Evidence.** `screens/04_dying.png`, `screens/05_clear_0.png` and `screens/05_clear_30.png` (identical blue maze).
- **Fix.** Draw a timed death animation from `state_timer`. Alternate the wall colour during `CLEAR`.

### F17: Synthesized audio is never played (row 14, minor)
- **What is wrong.** main.py:48 creates `audio`, but it is never used (pyflakes reports `local variable 'audio' is assigned to but never used`). No game event triggers a sound.
- **Expected.** PROMPT.md:22 says to synthesize all sounds (siren, waka, fright, eat ghost, death).
- **Evidence.** `probes/pyflakes.out`.
- **Fix.** Emit game events (dot, energizer, ghost eaten, death) and play them through `Audio`.

### F20: Fruit does not spawn if the 70th or 170th object is an energizer (row 13, minor)
- **What is wrong.** This is the early return at game.py:279-281, before the threshold check at game.py:284-286.
- **Expected.** The Dossier says fruit appears after 70 and 170 dots eaten, and energizers count.
- **Evidence.**
  - `probe_rules.out` P15: `fruit spawned: False`.
  - Failing test: `test_fruit_spawns_when_70th_object_is_energizer`.
- **Fix.** Same as F10.

### F21: Fruit stays on screen after Pac-Man dies (row 13, minor)
- **What is wrong.** `_kill_pacman` and `new_life_positions` (game.py:402-411, 118-146) do not clear `self.fruit`.
- **Expected.** The arcade removes the bonus fruit when a life is lost.
- **Evidence.**
  - `probe_rules.out` P14: `fruit after death: True`.
  - Failing test: `test_fruit_removed_on_death`.
- **Fix.** Set `self.fruit = None` on death.

### F23: Pac-Man and Blinky start at x=108 instead of x=112 (row 14, minor)
- **What is wrong.** Both use `tile_center(13, …)` (entities.py:41-48, 183-196).
- **Expected.** The Dossier says actors start centred between columns 13 and 14 (pixel x=112).
- **Evidence.**
  - `probe_rules.out` P17.
  - Failing test: `test_actors_start_between_columns_13_and_14`.
- **Fix.** Start at `x = 14 * TILE_SIZE`.

### F24: Pac-Man stops 4 px short of the tile centre at walls (row 3, minor)
- **What is wrong.** `_move` clamps to the tile boundary (entities.py:100-137).
- **Expected.** The Dossier ("Cornering") says Pac-Man stops at the centre of the last open tile.
- **Evidence.**
  - `probe_rules.out` P11: stop x 8.01, tile centre 12.0.
  - Failing test: `test_pacman_stops_at_tile_centre_against_wall`.
- **Fix.** Clamp to the centre of the current tile when the next tile is blocked.

### F25: Pre-turn window depends on tile column parity (row 3, minor)
- **What is wrong.** `_nearest_tile` uses Python `round()` (entities.py:60-62), which rounds half to even. The cornering window is 4 px at columns 6 and 18 but 3 px at columns 9 and 21.
- **Expected.** The Dossier ("Cornering") says the window is the same at every intersection, determined by the 8x8 tile grid.
- **Evidence.**
  - `probe_rules.out` P12.
  - Failing tests: `test_preturn_window_same_at_every_intersection[9]` and `[21]`.
- **Fix.** Use `floor(x / TILE_SIZE)` and an explicit pixel-distance window instead of `round()`.

### F22: Fruit is drawn at x=116, not 112 (row 13, cosmetic)
- **What is wrong.** game.py:29 sets `FRUIT_POS = (14, 20)` as a tile centre.
- **Expected.** The Dossier says the fruit is centred below the house at x=112.
- **Evidence.**
  - `probe_rules.out` P14: `('cherry', 116, 164)`.
  - Failing test: `test_fruit_centered_below_house`.
- **Fix.** Use pixel position (112, 164).

### F29: Two disagreeing fruit tables, and `galboss` has no colour (row 20, cosmetic)
- **What is wrong.** The two tables disagree, and the renderer has no colour for one name:
  - `_LEVELS[*]["bonus"]` uses peach/grapes/galaxian (constants.py:114-145).
  - `FRUIT_TABLE` uses orange/melon/galboss (constants.py:259-264), and that is the table the game uses.
  - `FRUIT_COLORS` (render.py:29) lacks `galboss`, so the L9-10 fruit is drawn white.
- **Expected.** A single source of truth. Dossier Table A.1 uses Peach, Grapes and Galaxian.
- **Evidence.** `probe_rules.out` P14 (names and missing colour).
- **Fix.** Delete one table and use the Dossier names everywhere.

### F30: Dead code and unused imports (row 20, cosmetic)
- **What is wrong.** pyflakes reports unused imports and an unused variable:
  - `NO_UP_TILES` in maze.py:4
  - `Maze` in render.py:11
  - `READY` and unused `audio` in main.py:19 and 48
  - three unused imports in the tests
  There are also magic numbers: leave delay 60 at entities.py:371, flash 120 at render.py:152, and eyes speed ×1.6 at game.py:27.
- **Expected.** Clean, named constants.
- **Evidence.** `probes/pyflakes.out`.
- **Fix.** Remove the unused symbols and move the timings into constants.
