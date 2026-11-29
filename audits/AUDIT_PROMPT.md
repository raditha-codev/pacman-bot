# Task: read-only fidelity and quality audit of one Pac-Man implementation

Repo: `raditha-codev/pacman-bot`. Audit ONLY branch `{BRANCH}`.
- This is READ-ONLY: do not push, commit to the repo, open a PR, create branches, or read any other branch. Work in a local clone; any probe scripts or tests you write stay local and are attached to your report.
- The branch is a Python/pygame recreation of 1980 arcade Pac-Man plus an autonomous bot, built from `PROMPT.md` on the branch (read it first: it is the spec).

## Goal
Find every shortcoming of this implementation against the original arcade game and the spec, with proof, so a later agent can fix them. Do not fix anything.

## Sources of truth
- The Pac-Man Dossier (primary): https://pacman.holenet.info/ (mirror: https://www.gamedeveloper.com/design/the-pac-man-dossier)
- Ghost behaviour (Chad Birch): https://web.archive.org/web/20191223204100/http://gameinternals.com/understanding-pac-man-ghost-behavior
- Shaun Williams' remake, behavioural cross-check only: https://github.com/masonicGIT/pacman (GPL-3.0; don't copy code)
Where they disagree, the Dossier wins.

## Rubric (score every row)
For each row give status (`pass`, `partial`, `fail`, `missing`) and, for anything not `pass`, one or more findings.
1. Maze: 28x31 layout on 224x288, 240 dots, 4 energizers (flashing), tunnels, ghost tunnel slowdown, 4 no-up tiles.
2. Pac-Man speeds per level (normal and fright), dot-eating pauses (1 frame dot / 3 frames energizer).
3. Cornering (pre-turn and post-turn) and buffered/queued turn input.
4. Ghost speeds per level: normal, fright, tunnel, eyes, in-house.
5. Targeting: Blinky, Pinky (4 ahead + up bug), Inky (Blinky vector, 2 ahead + up bug), Clyde (8-tile rule), scatter corners.
6. Intersection decisions: one tile look-ahead, distance tie-break up>left>down>right, no reversing except forced reversals.
7. Mode schedule per level (scatter/chase times for L1, L2-4, L5+), reversal on mode changes, timer paused during fright.
8. Frightened: per-level durations and flash counts, PRNG direction choice, level where fright no longer happens.
9. Eaten ghosts: eyes return to house, re-enter and revive, ghost-eaten score freeze.
10. Ghost house: release order, personal dot limits per level, global counter after death (7/17/32), no-dot timer (4 s / 3 s from L5).
11. Cruise Elroy: both dot thresholds per level and speeds, chases during scatter, suspended after death until Clyde leaves.
12. Collisions: tile-based Pac-Man/ghost collision, pass-through behaviour, death and life loss.
13. Scoring: 10/50, 200/400/800/1600 chain per energizer, fruit sequence and values per level, fruit at 70/170 dots for 9-10 s, extra life at 10,000, high score.
14. Flow and presentation: attract/title, READY!, HUD (score, high score, lives, fruit indicator), death animation, game over, level-clear flash, pause, intermissions (optional).
15. Controls: arrows/WASD, pause, bot toggle.
16. Engine: fixed 60 Hz tick, seeded deterministic replay, headless, no copied assets.
17. Bot rules: uses only the human input interface (one intent per tick), reads only what a player can see on screen (no hidden counters/timers, RNG, or future state), does not mutate game state.
18. Bot quality: behaviour and failure modes (e.g. stalls, oscillation, avoidable deaths). Verify the benchmark output of `python bench.py --games 20 --seed 1`.
19. Tests: do the tests actually check the behaviour they claim to? Missing coverage for rubric rows.
20. Code quality: structure, dead code, magic numbers, bugs and crash risks.

## Evidence rules
- Every finding needs proof: a failing pytest, a headless replay/probe script with its output, or exact file:line plus the Dossier value it contradicts. Drop anything you cannot prove.
- Actually run the game headless (`SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`) to measure behaviour (e.g. log ghost tiles, speeds, timers per tick); don't rely on reading code alone.
- Severity: `critical` (breaks the game or makes it trivially easy/hard, or the bot cheats), `major` (clearly wrong vs the original), `minor` (small deviation), `cosmetic`.

## Deliverable
1. Attach `AUDIT-{BRANCH}.md`: the rubric table, then the findings ordered by severity. Each finding: id, rubric row, severity, what is wrong, expected (with Dossier reference), evidence, suggested fix in one or two sentences.
2. Attach a zip of any probe scripts and failing tests you wrote.
3. Provide structured output: branch, commit SHA audited, the rubric statuses, and the findings list (id, row, severity, title, evidence summary, file:line).
Do not open a PR or push anything.
