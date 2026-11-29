# Handoff: Pac-Man mode/model comparison, fix phase

Previous session: https://codev.devinenterprise.com/sessions/9e3fcd54743142469d339845242b7d72

## Background
The same spec (`PROMPT.md` on `main`, commit 5822186) was given to 6 independent Devin sessions. Each built an arcade-faithful Pac-Man in Python/pygame plus a bot on its own branch of `raditha-codev/pacman-bot`. No PRs were opened. The user is blogging the comparison, so the original branches must stay unchanged.

| Build | Branch | Commit audited | Who built it | Tests | Bench mean (20 games, seed 1) | Mean levels cleared | ACUs |
|---|---|---|---|---:|---:|---:|---:|
| Ultra | `mode-ultra` | f450c6a | child session, Ultra mode | 111 | 70,869 | 7.65 | 19.9 |
| Normal | `mode-normal` | d00fe0c | child session, Normal mode | 47 | 21,521 | 2.20 | 7.0 |
| Fusion | `mode-fusion` | 52612ce | child session, Fusion mode | 92 | 7,952 | 1.55 | 11.0 |
| Neon | `neon` | 0025f9d | user-started, Neon (picker) | 26 | 10,685 | 1.00 | 4.8 |
| SWE-2.1 | `swe-2.1` | 680f54d | user-started, SWE-2.1 (picker) | 27 | 12,933 | 1.55 | 4.5 |
| SWE-2 Flash | `swe-2-flash` | 38629bc | user-started, SWE-2 Flash (picker) | 30 | 29,667* | 7.45* | 1.8 |

*SWE-2 Flash's score is inflated: its ghosts get stuck and never use the tunnel.

## Audit (done)
Six read-only Normal-mode auditors scored each branch against a 20-row rubric (see `AUDIT_PROMPT.md`) with proof for every finding. The parent spot-checked the top findings (bot hidden-state reads, Flash stuck ghosts / 200-only chain / headless default, SWE-2.1 `B`-on-title crash, Fusion death at tick 845 on every seed, Neon render-coupled logic rate).

| Build | Critical | Major | Minor | Cosmetic |
|---|---:|---:|---:|---:|
| Ultra | 1 | 0 | 3 | 2 |
| Normal | 1 | 0 | 4 | 1 |
| Fusion | 0 | 1 | 5 | 1 |
| Neon | 1 | 4 | 5 | 0 |
| SWE-2.1 | 2 | 4 | 14 | 0 |
| SWE-2 Flash | 3 | 14 | 9 | 3 |

Everything is on the `audits` branch under `audits/`: `AUDIT-MATRIX.md` (full matrix), `AUDIT_PROMPT.md` (rubric), `reports/AUDIT-<branch>.md`, `structured/so-<branch>.json`, `probes/*.zip` (probe scripts + failing tests).

Audit sessions: normal f50d3256006c4af9bb1d9d88bf103402, fusion 95ad32d83ef5439692b0a834edc86379, ultra cfd029dd78ca45b2a1be5c54a2fdff4d, swe-2.1 55efced3f8ce4d88809aed32e867a2ab, swe-2-flash 6ce37ab48d7940eeacc17268b930337f, neon 876d4aaf68e64d958f6b168601b8fcbd.

## User decisions for the fix phase
1. Each branch is fixed by the model that built it. The Devin session-create tool can only set Normal/Fusion/Ultra, so you start those 3; the user must start SWE-2.1, SWE-2 Flash and Neon from the picker using prompts you prepare (fill in the branch and SHA; attach that build's audit report + zip).
2. Fix every finding (critical through cosmetic).
3. Bots lose all access to hidden state, even if scores drop. Keep the old scores for comparison.
4. Do not start anything until the user says go.

## Plan
- Fixers work on `<branch>-fix` (e.g. `mode-ultra-fix`), created from the audited commit. No PRs, no pushes to the original branches or `main`.
- Prompt template: `audits/FIX_PROMPT.md`. Filled, ready-to-paste copies are in `audits/fix-prompts/fix-<branch>.md`. Use the Normal/Fusion/Ultra ones for the sessions you start; send the user the SWE-2.1, SWE-2 Flash and Neon files to paste (they can't edit placeholders in the paste box).
- Verify each fix branch yourself: `pytest -q`, `python bench.py --games 20 --seed 1`, and the auditor's probes; then send a before/after table (tests, bench, findings fixed/disputed, ACUs).

## Environment notes
- Python 3.11 + pygame 2.6.1 + pytest venv; run headless with `SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy`.
- Running `bench.py` rewrites `bench_results.json`; revert it on checkouts you only verify.
- User preferences: brief factual reports, no PRs unless asked, keep each build on its own branch.
