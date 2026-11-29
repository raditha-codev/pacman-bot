# Task: build an arcade-faithful Pac-Man in Python/pygame plus an autonomous bot

Repo: `raditha-codev/pacman-bot`. Work ONLY on branch `{BRANCH}` (create it from `main`) and push all work there.
- Do NOT open a pull request, push to `main`, or read or touch any other branch in this repo.
- Commit and push in small increments as you go, so progress is saved even if you're interrupted.

## Goal
Recreate the 1980 Namco arcade Pac-Man as faithfully as you can, then build a bot that plays it.
Read these references before coding and use them as the source of truth for the original's behaviour:
- The Pac-Man Dossier (Jamey Pittman), the primary reference for speeds, timing tables, the ghost house, Elroy, fruit and cornering: https://pacman.holenet.info/
  (mirror: https://www.gamedeveloper.com/design/the-pac-man-dossier)
- Understanding Pac-Man Ghost Behavior (Chad Birch), covering targeting and scatter/chase/frightened modes: https://web.archive.org/web/20191223204100/http://gameinternals.com/understanding-pac-man-ghost-behavior
  (the live gameinternals.com domain is no longer the original site; use the archive link)
- Shaun Williams' accurate JS remake, a behavioural cross-check only: https://github.com/masonicGIT/pacman
  It is GPL-3.0: do not copy its code or data files; write your own implementation.
Where the sources disagree, follow the Dossier and note the discrepancy in the README.

## Stack and constraints
- Python 3.11+ and pygame 2.x. List dependencies in `requirements.txt`.
- Fixed 60 Hz logic tick, separate from rendering. Use a seeded RNG so a game can be replayed exactly from its seed.
- The game must run headless (`SDL_VIDEODRIVER=dummy`) for the benchmark and the tests.
- Draw all sprites in code and synthesize all sounds. Do not copy any ROM graphics, ROM sounds or other copyrighted assets.

## Game requirements (match the original)
1. **Maze:** The original 28x31-tile layout on a 224x288 logical screen (scaled up, integer scaling).
   It has 240 pellets, 4 flashing power pellets and wrap-around side tunnels where ghosts slow down.
2. **Pac-Man movement:** Original per-level speeds, the pause when eating a pellet, cornering (taking a turn early), and buffering of the next queued turn.
3. **Ghost targeting (scatter and chase):**
   - Blinky targets Pac-Man's tile.
   - Pinky targets 4 tiles ahead of Pac-Man, including the overflow bug when Pac-Man faces up.
   - Inky targets the doubled vector from Blinky to 2 tiles ahead of Pac-Man, including the same "up" bug.
   - Clyde chases when he is more than 8 tiles away and otherwise heads to his scatter corner.
   - Each ghost has its own scatter corner.
4. **Ghost movement rules:**
   - Ghosts choose their direction at each tile intersection by distance to their target. Ties break in the order up, left, down, right.
   - Ghosts cannot turn up on the 4 restricted tiles.
   - Ghosts reverse direction when the mode changes.
5. **Mode timing:** Per-level scatter/chase schedule and per-level frightened duration, including the frightened flashing at the end.
   - Frightened ghosts choose directions with a pseudo-random generator.
   - Eaten ghosts return to the house as eyes.
6. **Ghost house:** Ghosts leave according to their personal dot counters, the global dot counter after a life is lost, and the timer that forces a ghost out if Pac-Man stops eating.
7. **Cruise Elroy:** Blinky's two speed-ups, triggered by how many dots remain on each level.
8. **Scoring:**
   - Pellets score 10 and power pellets 50.
   - Ghosts score 200, 400, 800 and 1600 for successive ghosts eaten on one power pellet.
   - The bonus fruit follows the original per-level sequence and values. It appears after 70 and 170 dots and stays for about 9-10 seconds.
   - An extra life is awarded at 10,000 points. Keep a high score.
9. **Flow:**
   - Attract/title screen, then the "READY!" screen.
   - Death animation and life counter; game over.
   - Level-clear maze flash, then the next level with that level's difficulty table. Show the fruit-level indicator.
   - Pause key. Intermissions are optional.
10. **Controls:** Arrow keys or WASD.

## Bot requirements
- The bot controls Pac-Man only through the same input interface a human player uses (one direction intent per tick).
  It may read game state the way a player watching the screen could (positions, modes, pellets, timers that are visible), but it must not change game state.
- `python main.py --bot` watches the bot play. A key (e.g. `B`) switches between human and bot control mid-game.
- `python bench.py --games 20 --seed 1` runs headless games with seeds 1..20 and a cap of 10 minutes of game time per game.
  It prints a per-game table and summary statistics: mean/median/best score, mean levels cleared, deaths per level and games that reached level 2+.
  It also writes the results to `bench_results.json`.
- Choose whatever algorithm you think plays best, e.g. search or planning with ghost-danger prediction, or chasing ghosts while they're frightened. Explain your choice in the README.

## Quality
- pytest tests for: tile/grid movement and cornering; collisions; each ghost's targeting, including the "up" bugs; the timing tables (speeds, scatter/chase, frightened); dot counters; scoring; and the fruit schedule.
- Tests must pass headless with `pytest -q`.
- `README.md` must cover: setup and run commands, controls, the architecture, the bot design, a fidelity checklist (each requirement above marked done, partial or missing), and known bugs.

## Final report
When finished, provide structured output with:
- branch, final commit SHA
- commands to run the game, the bot, the benchmark and the tests
- test results (passed/failed counts)
- the benchmark summary for `--games 20 --seed 1`
- the fidelity checklist (requirement → done, partial or missing)
- known bugs and limitations
- anything you would do with more time
