# Task: fix all audit findings in one Pac-Man implementation

Repo: `raditha-codev/pacman-bot`. Create branch `mode-normal-fix` from `origin/mode-normal` (commit `d00fe0c1e4efeae86f3e2c51e6528b7725c960ef`) and push all work there.
- Do NOT open a PR, push to `main` or `mode-normal`, or touch any other branch (you may read the `audits` branch). Commit and push in small increments.
- Your audit is on the `audits` branch: `audits/reports/AUDIT-mode-normal.md` lists every finding (id, rubric row, severity, evidence, file:line, suggested fix), `audits/structured/so-mode-normal.json` has the same findings as JSON, and `audits/probes/` has the zip with the auditor's probe scripts and failing tests (read them with `git show origin/audits:<path>` or a separate worktree; do not merge that branch).
- `PROMPT.md` on the branch is the original spec; the Pac-Man Dossier (https://pacman.holenet.info/) wins where they disagree.

## What to do
1. Copy the auditor's failing tests into `tests/` (adapt imports if needed) and confirm they fail.
2. Fix EVERY finding, critical through cosmetic. If a finding is wrong, don't fix it: explain why in the README with evidence.
3. Bot fairness (mandatory): the bot may only use what a player can see on screen. Remove its access to hidden state: exact frightened/mode/fruit timers, scatter/chase countdowns, ghost-house counters, reversal flags, Elroy flags, RNG state, and full-state clones of the game. It may use visible cues (ghost blue vs flashing, fruit present, level number and the published per-level tables, positions, directions). Add a test that fails if the bot's input contains hidden fields or if changing hidden-only state changes its decision. Expect the score to drop; that is acceptable.
4. Keep `python main.py`, `python main.py --bot`, the `B` toggle, and `python bench.py --games 20 --seed 1` working; update `bench_results.json`.
5. `pytest -q` must pass headless (`SDL_VIDEODRIVER=dummy`), including all the auditor's tests.
6. Update the README fidelity checklist and known bugs.

## Final report (structured)
branch, final SHA, test counts (before/after), benchmark summary (before/after), per-finding status (fixed / disputed with reason), new known issues.
