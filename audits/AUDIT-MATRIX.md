# Pac-Man audit matrix (6 Normal-mode auditors, read-only)

## Rubric status

| # | Row | Ultra | Normal | Fusion | Neon | SWE-2.1 | SWE-2 Flash |
|---|---|---|---|---|---|---|---|
| 1 | Maze | pass | pass | pass | pass | pass | partial |
| 2 | Pac-Man speeds and dot pauses | pass | partial | partial | pass | pass | pass |
| 3 | Cornering and buffered input | pass | pass | pass | partial | partial | partial |
| 4 | Ghost speeds | pass | pass | pass | pass | partial | partial |
| 5 | Targeting | pass | pass | pass | pass | partial | pass |
| 6 | Intersection decisions | pass | pass | pass | partial | partial | **FAIL** |
| 7 | Mode schedule | pass | pass | pass | partial | pass | pass |
| 8 | Frightened | partial | partial | partial | pass | partial | **FAIL** |
| 9 | Eaten ghosts | pass | pass | pass | pass | **FAIL** | partial |
| 10 | Ghost house | pass | pass | pass | pass | partial | partial |
| 11 | Cruise Elroy | pass | pass | pass | pass | pass | pass |
| 12 | Collisions | pass | pass | pass | partial | pass | pass |
| 13 | Scoring, fruit, extra life | pass | pass | pass | pass | pass | **FAIL** |
| 14 | Flow and presentation | pass | pass | pass | pass | partial | **FAIL** |
| 15 | Controls | pass | pass | pass | pass | partial | **FAIL** |
| 16 | Engine | pass | pass | pass | **FAIL** | pass | pass |
| 17 | Bot rules | **FAIL** | **FAIL** | partial | **FAIL** | **FAIL** | pass |
| 18 | Bot quality | partial | partial | partial | partial | partial | partial |
| 19 | Tests | partial | partial | partial | partial | partial | **FAIL** |
| 20 | Code quality | partial | pass | partial | partial | partial | partial |

## Finding counts

| Build | Commit | Critical | Major | Minor | Cosmetic |
|---|---|---:|---:|---:|---:|
| Ultra | `f450c6a` | 1 | 0 | 3 | 2 |
| Normal | `d00fe0c` | 1 | 0 | 4 | 1 |
| Fusion | `52612ce` | 0 | 1 | 5 | 1 |
| Neon | `0025f9d` | 1 | 4 | 5 | 0 |
| SWE-2.1 | `680f54d` | 2 | 4 | 14 | 0 |
| SWE-2 Flash | `38629bc` | 3 | 14 | 9 | 3 |

## Ultra (`mode-ultra`)

| ID | Row | Severity | Finding | Location | Suggested fix |
|---|---:|---|---|---|---|
| F-01 | 17 | critical | Bot reads hidden scatter/chase timer and exact fright countdown via full-state clone | pacman/game.py:134-162; pacman/bot.py:86 | Plan on a clone whose hidden fields are replaced by player-estimable values, or on a visible-state model; add the invariance tests. |
| F-02 | 8 | minor | Fewer fright flashes than Dossier Table A.1 on short-fright levels; ghosts flash from the first frame | pacman/game.py:177-182; pacman/tables.py:119 | Scale the flash period so the table's flash count fits inside the fright time, keeping a solid-blue lead-in. |
| F-03 | 18 | minor | Bot stalls up to 22.8 s near the last dots | pacman/bot.py:56-76 | Increase dot pull with time since last dot or path explicitly to the remaining dots when few are left. |
| F-04 | 19 | minor | Tests do not check bot fairness or displayed flash counts | tests/test_bot_and_ui.py:20-27; tests/test_timing.py:46-50 | Add hidden-state invariance and displayed-flash tests to the suite. |
| F-05 | 20 | cosmetic | README says post-turn is not modelled, contradicting code and passing tests | README.md:103; README.md:138 | Mark cornering done and remove the Known-bugs bullet. |
| F-06 | 20 | cosmetic | Dead cut_at_budget branch in bot; constant-style function name | pacman/bot.py:25,132-135,170 | Remove the flag and dead branch; rename to _energizers_left. |

## Normal (`mode-normal`)

| ID | Row | Severity | Finding | Location | Suggested fix |
|---|---:|---|---|---|---|
| F-01 | 17 | critical | Bot reads hidden state: mode_frames_left, fright_frames_left, reverse_pending, elroy | pacman/game.py:436-441; pacman/bot.py:81,94,97,114,168,182 | Remove the hidden fields from Observation, or have the bot derive them from visible cues; add a test on the allowed field set. |
| F-02 | 8 | minor | Frightened PRNG seeded from the game seed, so fright paths differ between games | pacman/actors.py:169; pacman/game.py:66 | Seed FrightRNG with a fixed constant that does not depend on the game seed. |
| F-03 | 2 | minor | Pac-Man 2-2.5% too slow while eating dots (remaining steps discarded on dot frames) | pacman/game.py:253-254 | Do not break out of the step loop after _eat; apply only the 1/3-frame pause. |
| F-04 | 18 | minor | Bot stalls near end of level, oscillates, and dies often on level 1 | pacman/bot.py:172 (6-frame replan cooldown); pacman/bot.py:90-160 (prediction) | Add a stall timeout or end-game pellet seeking, hysteresis against reversals, and full chase-target simulation for Pinky and Inky. |
| F-05 | 19 | minor | Tests miss dot-eating speed, the bot information rule, PRNG reproducibility, pass-through and post-death Elroy | tests/test_maze_movement.py:89; tests/test_house_scoring_fruit.py:153; tests/test_ghosts.py:59 | Add the audit tests and tests for pass-through and Elroy suspension after a death. |
| F-06 | 20 | cosmetic | Dead or tautological code and magic numbers | pacman/bot.py:106,116; pacman/render.py:269 | Delete the dead branches and variable, and use maze constants. |

## Fusion (`mode-fusion`)

| ID | Row | Severity | Finding | Location | Suggested fix |
|---|---:|---|---|---|---|
| F01 | 17 | major | Bot reads hidden exact frightened countdown via GameView.frightened_ticks | pacman/view.py:34,56; pacman/bot.py:106,132,141,167; pacman/bot_preview.py:30-31 | Remove frightened_ticks from GameView; have the bot infer remaining fright from observed energizer events and the level table. |
| F02 | 8 | minor | Frightened PRNG not reseeded at level start or after a life is lost (Dossier: reset each level/life) | pacman/game.py:56,93,101,193 | Use a dedicated fright RNG reseeded in _reset_positions; draw fruit lifetimes from a separate RNG. |
| F03 | 2 | minor | Dot-eating discards leftover pixels, so speed is below Table A.1 (~87% at L5) | pacman/game.py:266-273 | Keep the remaining granted pixels after consuming a dot so only the 1/3 pause frames are lost. |
| F04 | 18 | minor | Deterministic avoidable first-life death at tick 845 in all 20 benchmark games | pacman/bot.py (planner); bench.py:60-65 | Penalise entering dead-end pockets a chaser can seal; note or vary that seeds share identical openings. |
| F05 | 18 | minor | Long late-game stalls/oscillation without eating (up to 5841 ticks) | pacman/bot.py (late-dot planning); README.md:112 | Add a progress/escape-route term for the last dots and penalise short repeated cycles. |
| F06 | 19 | minor | Tests miss PRNG reset, hidden-timer exclusion, effective dot speed, bot stall/death regressions | tests/test_ghost_game.py:110-118; tests/test_bot.py:42; tests/test_movement.py:125 | Add the audit tests or equivalents to tests/. |
| F07 | 20 | cosmetic | Unnamed in-house speed literal 50 | pacman/ghosts.py:83 | Move it to constants.py as HOUSE_SPEED. |

## Neon (`neon`)

| ID | Row | Severity | Finding | Location | Suggested fix |
|---|---:|---|---|---|---|
| F-01 | 17 | critical | Bot reads hidden fright and fruit timers | pacman/bot.py:145,157,200,238,251,263,267 | Feed bot only visible cues (blue/flashing, fruit present); estimate remaining time from level table. |
| F-02 | 16 | major | Logic rate tied to render rate; --fps changes game speed | main.py:37,96,100 | Fixed-timestep accumulator stepping engine at 1/60 s; render independently. |
| F-03 | 6 | major | Ghosts decide at intersection, not one tile ahead | pacman/entities.py:430-451 | Compute next_dir on tile entry for the next tile; apply at next tile centre. |
| F-04 | 18 | major | Bot stalls/oscillates for 20-60 s near level end | pacman/bot.py:207-298 | Add time-since-last-dot progress pressure and target hysteresis; regression-check max no-dot time. |
| F-08 | 17 | major | Observation API exposes non-visible state (scatter/chase mode, house state, exact timers) | pacman/engine.py:60-103,297-335 | Build observation from rendered facts only. |
| F-05 | 3 | minor | Cornering pre/post-turn pixel windows mirrored | pacman/maze.py:66-68; pacman/entities.py:140-147 | Use arcade centre pixel offset or restrict turn window to match 3/4 and 4/3. |
| F-06 | 7 | minor | Forced reversal applied at tile centre, not on tile entry | pacman/entities.py:430-436 | Apply pending reversal when ghost tile changes. |
| F-07 | 12 | minor | Arcade pass-through collision quirk absent | pacman/engine.py:422,435,635 | Single tile-collision check per frame after all actors move. |
| F-09 | 19 | minor | Tests check constants, miss behaviours; rows uncovered | tests/test_timing_and_rules.py:119-120; tests/test_movement_and_cornering.py:37-66; tests/test_bot_and_bench.py | Add per-tick behavioural tests (see probes/, failing_tests/) and a bench smoke test. |
| F-10 | 20 | minor | Dead/duplicated state and magic numbers | pacman/entities.py:220,223; pacman/engine.py:129; pacman/maze.py:80; pacman/bot.py:145-267 | Remove duplicated/unused state; name bot thresholds as constants. |

## SWE-2.1 (`swe-2.1`)

| ID | Row | Severity | Finding | Location | Suggested fix |
|---|---:|---|---|---|---|
| F-01 | 17 | critical | Bot reads the hidden frightened timer and uses it as a decision threshold | pacman/bot.py:114 | Drop frightened_timer from visible_state; let the bot use only blue vs flashing (and the level's known fright length counted from when it saw the energizer eaten). |
| F-02 | 17 | critical | Bot reads the hidden fruit timer | pacman/bot.py:113 | Remove the fruit timer from visible_state; the bot may track elapsed time since it saw the fruit appear. |
| F-03 | 9 | major | Revived ghost is frightened again and can be re-eaten on the same energizer | pacman/game.py:155 | Track fright per ghost: set it on the ghosts present when the energizer is eaten, and clear it when a ghost is eaten or revived. |
| F-04 | 9 | major | No game freeze or score display when a ghost is eaten | pacman/game.py:334 | Add an 'eat_ghost' freeze state of about 60 ticks that hides Pac-Man and the eaten ghost and draws the 200/400/800/1600 value (eyes keep moving). |
| F-05 | 15 | major | Pressing B on the title screen crashes the game | pacman/game.py:156 | Set schedule, mode_index and frightened_timer in __init__ (call reset_mode_clock), or skip bot.choose outside play states. |
| F-16 | 18 | major | Bot is weak: average 1.55 levels cleared, never past level 4 | pacman/bot.py:44 | Predict ghost moves a few ticks ahead using the visible targeting rules, and avoid dead-end corridors when a ghost is chasing. |
| F-07 | 3 | minor | Post-turn snaps to the centreline instead of moving diagonally | pacman/entities.py:149 | Use the same corner_direction path for post-turns, moving back toward the centre at 1 px per px. |
| F-08 | 3 | minor | Turn windows are the same in every direction | pacman/entities.py:134 | Make the window depend on the approach direction (3/4 or 4/3 pixels) using the integer pixel position inside the tile. |
| F-06 | 4 | minor | Frightened ghosts ignore the tunnel slowdown | pacman/game.py:315 | Check in_tunnel() before the frightened speed (eyes and house states stay exempt). |
| F-11 | 5 | minor | Scatter targets are inside the maze, not in dead space | pacman/constants.py:33 | Use (25,-3),(2,-3),(27,32),(0,32). |
| F-09 | 6 | minor | Ghosts have no one-tile look-ahead | pacman/entities.py:367 | On entering a tile, compute and store the direction for the next tile, then apply it at that tile's centre. |
| F-10 | 6 | minor | Forced reversals apply instantly mid-tile | pacman/game.py:290 | Set a per-ghost reverse_pending flag and apply it on the next tile entry. |
| F-12 | 8 | minor | Frightened PRNG is never reset and is shared with the fruit timer | pacman/game.py:48 | Use a separate fright PRNG reseeded in start_level and reset_after_death, and keep a separate RNG for the fruit timer. |
| F-13 | 8 | minor | Fright flash timing is too fast | pacman/render.py:199 | Base flashing on game ticks with 14 frames per colour (28 per flash). |
| F-15 | 10 | minor | Revived ghosts bypass the house dot-counter logic | pacman/entities.py:346 | Return revived ghosts to 'house' and let the normal release logic run (Blinky leaves immediately). |
| F-14 | 14 | minor | Presentation gaps: attract screen, score popups, death animation, fruit counter | pacman/render.py:239 | Show 7 fruit symbols, draw score popups, animate the death with the mouth, drive the blink from tick_count, and add a ghost roster/demo to attract. |
| F-17 | 19 | minor | Tests are weak or mislabelled | tests/test_core.py:151 | Parametrise over all 4 no-up tiles, add real tie cases for every direction, assert exact values, and drive behaviour through Game.tick. |
| F-18 | 19 | minor | No test coverage for several rubric rows | tests/test_core.py | Add tick-driven tests per rubric row, starting with the failing tests in probes/tests_audit. |
| F-19 | 20 | minor | Dead code and unused imports | pacman/maze.py:138 | Remove them, or use them where they were intended. |
| F-20 | 20 | minor | Magic numbers, defensive getattr and a getter with side effects | pacman/game.py:190 | Move these values into named constants, set all attributes in __init__, and make elroy_level side-effect free. |

## SWE-2 Flash (`swe-2-flash`)

| ID | Row | Severity | Finding | Location | Suggested fix |
|---|---:|---|---|---|---|
| F01 | 6 | critical | Ghosts get stuck at corners because look-ahead decisions are applied on the current tile | pacman/entities.py:249-259; pacman/entities.py:416 | Store the chosen direction as `next_dir` when the ghost enters a tile, and apply it only when the ghost crosses that tile's centre. Then compute the next decision for the tile after that. |
| F02 | 6 | critical | Ghosts cannot use the side tunnel | pacman/entities.py:241-247 | Wrap x (`maze.wrap_x` on tile x) in `_open_dirs` and `_decision_tile` when on `TUNNEL_ROW`. |
| F18 | 15 | critical | `python main.py` never opens a window, so a human cannot play | main.py:15; main.py:42; main.py:62 | Set the dummy driver only when `--headless` is passed. |
| F04 | 13 | major | Ghost-eat chain never escalates | pacman/entities.py:175; pacman/game.py:395-399 | Keep one `ghost_chain` counter on `Game`, reset it in `_trigger_fright`, and use it in `_eat_ghost`. |
| F05 | 8 | major | No reversal when fright starts, and a stale reversal fires after fright ends | pacman/game.py:300-310; pacman/entities.py:284-292; pacman/entities.py:296-300 | Handle `reverse_pending` before the frightened branch. |
| F06 | 8 | major | Ghosts in or leaving the house are not frightened by an energizer | pacman/game.py:307 | Apply `frightened` to the `house`, `leaving` and `normal` states, leaving only eyes and entering ghosts out. |
| F07 | 1 | major | Tunnel slowdown applies along the whole of row 17 | pacman/maze.py:44-45; pacman/game.py:182 | Make `is_in_tunnel(x, y)` check row 17 and `x <= 5 or x >= 22`. |
| F08 | 4 | major | Fright and Elroy speeds override the tunnel slowdown | pacman/game.py:174-182 | Check the tunnel first (after eyes), then fright, then Elroy. |
| F09 | 9 | major | No freeze after eating a ghost | pacman/game.py:395-399 | Add a freeze-timer state (about 60 ticks) that skips the actor updates and shows the points. |
| F10 | 10 | major | Energizers do not advance the house dot counters | pacman/game.py:279-281 | Run the counter, fruit and Elroy logic for both pellet types, and only add the fright trigger for energizers. |
| F11 | 10 | major | No-dot timer is disabled while the global counter is active, after a death | pacman/game.py:346-358 | Evaluate the timer regardless of `global_counter_active`. |
| F12 | 8 | major | Fright PRNG is not reset after losing a life | pacman/game.py:118-146; pacman/game.py:66 | Reseed the shared RNG in `new_life_positions`. |
| F19 | 13 | major | High score is never updated | pacman/game.py:50 | Update `high_score = max(high_score, score)` whenever the score changes, and carry it into new games. |
| F14 | 14 | major | Attract/title screen is unreachable | pacman/game.py:54; pacman/game.py:83 | Do not set `READY` in the constructor path. Enter READY from `start_game`. |
| F15 | 14 | major | HUD has no lives or fruit-level indicator, and the high score is at the bottom | pacman/render.py:195-199 | Draw the 1UP and HIGH SCORE labels on top, life icons for `lives-1`, and up to 7 recent fruit icons at the bottom. |
| F26 | 18 | major | Benchmark numbers are inflated by the broken ghosts | bench_results.json; probes/probe_idle.out | Fix F01 and F02 and rerun `bench.py` before judging the bot. Add a stall/oscillation metric to the benchmark output. |
| F27 | 19 | major | Tests assert constants and miss behaviour | tests/test_pacman.py:295 | Replace the constant assertions with tick-driven scenarios like those in `test_audit_failing.py`. |
| F13 | 8 | minor | Frightened direction search is not clockwise | pacman/entities.py:290; pacman/maze.py:95 | Use a separate clockwise list for the frightened rotation. |
| F28 | 8 | minor | Per-level flash counts are ignored | pacman/render.py:152 | Start flashing at `flashes * 28` ticks before fright ends and toggle every 14 ticks. |
| F16 | 14 | minor | No death animation and no level-clear maze flash | pacman/render.py:122-124; pacman/render.py:84-104 | Draw a timed death animation from `state_timer`. Alternate the wall colour during `CLEAR`. |
| F17 | 14 | minor | Synthesized audio is never played | main.py:48 | Emit game events (dot, energizer, ghost eaten, death) and play them through `Audio`. |
| F20 | 13 | minor | Fruit does not spawn if the 70th or 170th object is an energizer | pacman/game.py:279-281; pacman/game.py:284-286 | Same as F10. |
| F21 | 13 | minor | Fruit stays on screen after Pac-Man dies | pacman/game.py:402-411, 118-146 | Set `self.fruit = None` on death. |
| F23 | 14 | minor | Pac-Man and Blinky start at x=108 instead of x=112 | pacman/entities.py:41-48, 183-196 | Start at `x = 14 * TILE_SIZE`. |
| F24 | 3 | minor | Pac-Man stops 4 px short of the tile centre at walls | pacman/entities.py:100-137 | Clamp to the centre of the current tile when the next tile is blocked. |
| F25 | 3 | minor | Pre-turn window depends on tile column parity | pacman/entities.py:60-62 | Use `floor(x / TILE_SIZE)` and an explicit pixel-distance window instead of `round()`. |
| F22 | 13 | cosmetic | Fruit is drawn at x=116, not 112 | pacman/game.py:29 | Use pixel position (112, 164). |
| F29 | 20 | cosmetic | Two disagreeing fruit tables, and `galboss` has no colour | pacman/constants.py:114-145; pacman/constants.py:259-264; pacman/render.py:29 | Delete one table and use the Dossier names everywhere. |
| F30 | 20 | cosmetic | Dead code and unused imports | pacman/maze.py:4; pacman/render.py:11; main.py:19 | Remove the unused symbols and move the timings into constants. |
