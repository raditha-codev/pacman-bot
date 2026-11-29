# Audit: `raditha-codev/pacman-bot` branch `mode-fusion`

- Commit audited: `52612ce2ebe06a31b98cf297a702617502142371` (detached local worktree; nothing pushed or committed)
- Environment: Python 3.11.18, pygame 2.x, `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`
- Repo suite: `pytest` gives 92 passed. The audit tests (`failing_tests/test_audit_mode_fusion.py`) give 6 failed.
- Benchmark `python bench.py --games 20 --seed 1` (61 s): mean 7,952, median 6,935, best 21,200, 1.55 levels cleared, 1.235 deaths/level (63/51), 18/20 games reached level 2. The new `bench_results.json` is byte-identical in content to the committed file, so the README result reproduces.
- Primary reference: Pac-Man Dossier (https://pacman.holenet.info/), cited below by section name and Table A.1.

## Rubric

| # | Row | Status | Notes / evidence |
|---|-----|--------|------------------|
| 1 | Maze | pass | The maze is 28x31 on a 224x288 screen, with 240 pellets and 4 energizers (repo tests). Energizers blink every 8 ticks (`render.py:229`). The 4 no-up tiles match the Dossier and are ignored while frightened, as the Dossier specifies (`ghosts.py:139`). Measured ghost tunnel speed: L1 39.6%, L5 47.5% (`probe_ghost_speeds2.out`). |
| 2 | Pac-Man speeds / dot pauses | partial | Speeds with no dots measured exactly (L1 80.0%, L5 99.6%). Dot-eating speed is too low (F03). |
| 3 | Cornering / buffered input | pass | Pre-turn and post-turn windows plus the buffered intent are implemented (`actors.py`) and covered by repo tests. No deviation found. |
| 4 | Ghost speeds | pass | Measured: normal L1 75.0%; fright L1 48.8% / L5 59.4%; tunnel 39.6% / 47.5%; eyes 200%; in-house 50%; Elroy L1 79.9/84.5%, L5 99.7/104.9%. All within accumulator noise of Table A.1. |
| 5 | Targeting | pass | `ghosts.py:66-77` covers Blinky, Pinky (4 ahead + up bug), Inky (2 ahead + up bug, Blinky vector), Clyde (>= 8 tiles chases) and the 4 scatter corners, matching the Dossier and Birch. |
| 6 | Intersection decisions | pass | One-tile lookahead (`ghosts.py:121-123`), distance tie-break in enum order U, L, D, R, and reversal only on pending signals. |
| 7 | Mode schedule | pass | Measured switch times. L1: 7/27/34/54/59/79/84 s. L2: 7/27/34/54/59/1092 s, then 1/60 s. L5: 5/25/30/50/55/1092 s. Reversal flags set at each switch; the timer is paused during fright. |
| 8 | Frightened | partial | Measured durations and flash counts for L1-L21 all match Table A.2. Fright ends at L17 and L19+. Clockwise retry matches the Dossier. The PRNG is never reset (F02). |
| 9 | Eaten ghosts | pass | Eyes return at 200% speed, enter, and revive (repo tests). The game freezes for 60 ticks after a ghost is eaten (`game.py:144-149`). |
| 10 | Ghost house | pass | Measured L1 with no dots: Pinky 0 s, Inky 4 s, Clyde 8 s. At L5 all ghosts leave immediately (limit 0). The global counter at 7/17/32 follows the Dossier, including the stuck-in-house trick. |
| 11 | Cruise Elroy | pass | Thresholds and speeds were measured. Blinky chases during scatter (`ghosts.py:67`). Elroy is suspended after a death until Clyde leaves (`game.py:168-170`). |
| 12 | Collisions | pass | Shared-tile check (`game.py:240-243`). Pass-through was observed 7 times in 10 bot games (`probe_passthrough`), as the Dossier describes. Death costs a life. |
| 13 | Scoring | pass | 10/50 points; ghost chain 200<<n, reset per energizer; per-level fruit table; fruit at 70/170 dots. Fruit lifetime measured 9.10-10.00 s. One extra life at 10,000; high score kept. |
| 14 | Flow / presentation | pass | Title, READY!, HUD (score, high score, lives, 7-fruit history), death animation, GAME OVER, 4-flash level clear, pause. Intermissions are absent but optional. |
| 15 | Controls | pass | Arrows/WASD, P, B and Esc (`main.py:16-21`, `main.py:60-77`). |
| 16 | Engine | pass | 60 Hz accumulator (`main.py:84-94`). Seeded `Game(seed)` replay is deterministic (re-run benchmark is identical). Runs headless. No asset files in the tree. |
| 17 | Bot rules | partial | Uses one intent per tick through `Game.step`, and reads a frozen view with no mutation. However, it reads a hidden exact fright countdown (F01). |
| 18 | Bot quality | partial | The benchmark reproduces, but there is a deterministic opening death in 20/20 games (F04) and long dot stalls (F05). |
| 19 | Tests | partial | 92 tests pass but miss the deviations above (F06). |
| 20 | Code quality | partial | Clean module split. One unnamed speed literal (F07). No crash found in 20 benchmark games or the probes. |

## Findings (ordered by severity)

### F01 (row 17, major): bot reads a hidden exact frightened countdown
- **What is wrong:** `GameView.frightened_ticks` (`pacman/view.py:34`, filled from `game.mode_controller.frightened_remaining` at `view.py:56`) gives the bot the exact remaining fright ticks. The bot uses it for planning in `bot.py:106`, `132`, `141` and `167`, and in `bot_preview.py:30-31`. A player only sees blue or flashing ghosts.
- **Expected:** PROMPT.md:56-57 says the bot reads only "timers that are visible", and the audit rubric says "no hidden counters/timers". Severity is major, not critical, because the value could be rebuilt from visible events (the energizer-eaten tick plus Table A.2) the way the bot already rebuilds the mode schedule.
- **Evidence:** `probe_bot_hidden_timer.py`: of 15,843 sampled frightened decisions, 161 change when only `frightened_ticks` is altered. Example: seed 1, tick 1351, LEFT becomes UP. `test_F01_view_exposes_no_hidden_frightened_countdown` fails.
- **Fix:** Remove `frightened_ticks` from `GameView`. Have the bot track fright time itself from the observed energizer-eaten event, the level table and the observed ghost-eaten freezes.

### F02 (row 8, minor): frightened PRNG is never reset per level or per life
- **What is wrong:** `Game.rng = random.Random(seed)` is created once (`game.py:56`). `_start_level` (`game.py:93`) and `_reset_positions` (`game.py:101`) never reseed it. The same RNG also draws fruit lifetimes (`game.py:193`), so fright paths depend on all earlier history.
- **Expected:** Dossier, "Frightened mode": "The PRNG gets reset with the same initial seed value at the start of each new level and whenever a life is lost. This results in frightened ghosts always choosing the same paths." (README "Reference discrepancies" acknowledges this.)
- **Evidence:** `probe_prng_reset.out`: after the deaths at ticks 935 and 5060 and the level 2 start at tick 6507, the RNG is never back at its initial state. `test_F02_*` (2 tests) fail.
- **Fix:** Keep a separate fright RNG and reseed it from a fixed seed in `_reset_positions`. Draw fruit lifetimes from a different RNG.

### F03 (row 2, minor): dot-eating speed is lower than one lost frame per dot
- **What is wrong:** In `_step_pacman` (`game.py:266-273`), the function returns as soon as a dot is consumed. Any further pixels the clock granted on that tick are thrown away, on top of the 1- or 3-tick pause.
- **Expected:** Dossier Table A.1, "normal dots": ~71% (L1), ~87% (L5-20), ~79% (L21+). Exactly 1 frame lost per dot gives 71.0%, 86.4% and 78.8%.
- **Evidence:** `probe_dot_pause.out` measured L1 70.2%, L5 84.0%, L21 77.1% while eating a row of dots. `test_F03_dot_eating_speed_level5_matches_one_lost_frame_per_dot` fails (84.0 < 86.0).
- **Fix:** After a dot, keep the leftover granted pixels (do not consume them from the clock) so only the pause frames are lost.

### F04 (row 18, minor): deterministic avoidable first-life death in every benchmark game
- **What is wrong:** The seed only affects fright choices and fruit lifetime, so the first 846 ticks are identical for every seed. In all 20 benchmark games the bot loses its first life at tick 845 on level 1 with 161 dots left. It goes into the bottom-right pocket (26,31)/(26,32), with Inky following along row 32 and Blinky coming down column 26, then reverses into Inky. This one trap accounts for 20 of the 63 benchmark deaths. The benchmark therefore samples one opening, not 20.
- **Expected:** The spec asks for a bot that plays well with documented failure modes. The death is avoidable: the bot entered the dead end with Inky 5 tiles behind on the same row.
- **Evidence:** `probe_bot_failures.out` (all 20 seeds: `tick 845 L1 killer=inky dots_left=161`). `probe_bot_trace.out` shows identical traces for seeds 1, 7 and 20 plus the tick-by-tick pincer. `test_F04_bot_does_not_die_in_identical_opening_trap` fails ([845, 845, 845]).
- **Fix:** Make the planner penalise dead-end pockets when the exit can be reached by a chaser before Pac-Man leaves. Consider making the benchmark vary something beyond the seed (or report that openings are identical).

### F05 (row 18, minor): long late-game stalls without eating
- **What is wrong:** During late-dot cleanup the bot stays near ghosts without making progress. The longest live stretch without a dot per game, for seeds 1-20, is 505-5,841 ticks (up to 97 s). Seed 19 spends 1,894 ticks with 4 dots left, about 1,000 of them on tiles (23,29), (24,28) and (24,29), and dies 3 times with 4 dots left. 36 of 63 deaths happen in chase mode with 24 or fewer dots left. (README:112 admits hesitation.)
- **Expected:** The bot should clear the last dots or move away instead of oscillating.
- **Evidence:** `probe_bot_failures.out` and `probe_bot_trace.out`. `test_F05_bot_does_not_stall_twenty_seconds_without_eating` fails (seed 1: 2,724 ticks).
- **Fix:** Add a progress term or escape-route search for the last few dots, and break repeated short cycles (for example by penalising tiles revisited within N ticks).

### F06 (row 19, minor): tests miss the deviations above
- **What is wrong:** No repo test covers PRNG reseeding. `tests/test_ghost_game.py:110-118` only checks that equal seeds give equal states. The bot-view test checks only `not hasattr(view, "rng")` (`tests/test_bot.py:42`), not hidden timers. Dot pauses are checked as a `pause_ticks` value (`tests/test_movement.py:125`), not as effective speed against Table A.1. Nothing guards against benchmark-wide repeated deaths or stalls.
- **Evidence:** The 92 repo tests pass, while the 6 audit tests in `failing_tests/` fail on the same commit (`failing_tests/pytest_output.txt`).
- **Fix:** Add the audit tests (or equivalents) to `tests/`.

### F07 (row 20, cosmetic): unnamed in-house speed literal
- **What is wrong:** `ghosts.py:83` returns a bare `50` for in-house/exiting speed, while every other speed lives in `constants.py` (for example `EYES_SPEED`).
- **Evidence:** `pacman/ghosts.py:83` `return 50`.
- **Fix:** Move it to `constants.py` as `HOUSE_SPEED`.

## Checked and not reported (matches the Dossier)
Speed, fright, Elroy, schedule, house-limit and fruit tables; clockwise frightened retry; frightened ghosts ignoring red zones; the global counter's 32-dot and Clyde semantics; scatter/chase timer reset on death; pass-through by tile swap.

## Attachments
`audit-mode-fusion-probes.zip` contains `probes/*.py` with `.out` outputs and `failing_tests/test_audit_mode_fusion.py` with `pytest_output.txt`. Run them from the repo root of the audited commit with both SDL variables set to `dummy`.
