"""Tests for timing tables, ghost house counters, collisions, scoring, fruit, and determinism."""

from __future__ import annotations

from pacman.constants import (
    EXTRA_LIFE_SCORE,
    FPS,
    FRUIT_MAX_TICKS,
    FRUIT_MIN_TICKS,
    FRUIT_POS_PX,
    GHOST_EAT_SCORES,
    PELLET_SCORE,
    POWER_PELLET_SCORE,
    Direction,
    GhostMode,
    GhostName,
    HouseState,
    get_house_inactivity_ticks,
    get_level_spec,
    get_mode_schedule,
    get_personal_dot_limits,
)
from pacman.engine import GameEngine, GameState
from pacman.maze import tile_center_px


def test_level_specs_match_pacman_dossier_table_a1() -> None:
    l1 = get_level_spec(1)
    assert (l1.bonus_symbol, l1.bonus_points) == ("cherry", 100)
    assert (l1.pacman_speed, l1.ghost_speed, l1.ghost_tunnel_speed) == (0.80, 0.75, 0.40)
    assert (l1.elroy1_dots, l1.elroy1_speed, l1.elroy2_dots, l1.elroy2_speed) == (20, 0.80, 10, 0.85)
    assert (l1.fright_time, l1.fright_flashes) == (6.0, 5)

    l5 = get_level_spec(5)
    assert (l5.bonus_symbol, l5.bonus_points) == ("apple", 700)
    assert (l5.pacman_speed, l5.ghost_speed, l5.ghost_tunnel_speed) == (1.00, 0.95, 0.50)
    assert (l5.fright_time, l5.fright_flashes) == (2.0, 5)

    # Dossier Table A.1: Level 17 has 0s fright, Level 18 has 1s fright, Level 19+ has 0s fright
    assert get_level_spec(17).fright_time == 0.0
    assert get_level_spec(18).fright_time == 1.0
    assert get_level_spec(18).fright_flashes == 3
    assert get_level_spec(19).fright_time == 0.0

    # Level 21+ slows Pac-Man back to 90%
    l21 = get_level_spec(21)
    l30 = get_level_spec(30)
    assert l21 == l30
    assert l21.pacman_speed == 0.90
    assert l21.ghost_speed == 0.95


def test_scatter_chase_schedules() -> None:
    s1 = get_mode_schedule(1)
    assert [(m, t) for m, t in s1] == [
        (GhostMode.SCATTER, 7 * FPS),
        (GhostMode.CHASE, 20 * FPS),
        (GhostMode.SCATTER, 7 * FPS),
        (GhostMode.CHASE, 20 * FPS),
        (GhostMode.SCATTER, 5 * FPS),
        (GhostMode.CHASE, 20 * FPS),
        (GhostMode.SCATTER, 5 * FPS),
        (GhostMode.CHASE, None),
    ]

    s2 = get_mode_schedule(2)
    assert s2[5] == (GhostMode.CHASE, 1033 * FPS)
    assert s2[6] == (GhostMode.SCATTER, 1)

    s5 = get_mode_schedule(5)
    assert s5[0] == (GhostMode.SCATTER, 5 * FPS)
    assert s5[5] == (GhostMode.CHASE, 1037 * FPS)
    assert s5[6] == (GhostMode.SCATTER, 1)


def test_ghost_house_personal_and_global_dot_counters_and_timer() -> None:
    # Level 1 personal limits: Pinky=0, Inky=30, Clyde=60
    assert get_personal_dot_limits(1) == {GhostName.PINKY: 0, GhostName.INKY: 30, GhostName.CLYDE: 60}
    assert get_personal_dot_limits(2) == {GhostName.PINKY: 0, GhostName.INKY: 0, GhostName.CLYDE: 50}
    assert get_personal_dot_limits(3) == {GhostName.PINKY: 0, GhostName.INKY: 0, GhostName.CLYDE: 0}

    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    # Pinky starts exiting immediately on level 1
    assert eng.ghosts[GhostName.PINKY].house_state is HouseState.EXITING
    assert eng.ghosts[GhostName.INKY].house_state is HouseState.IN_HOUSE
    assert eng.ghosts[GhostName.CLYDE].house_state is HouseState.IN_HOUSE

    # Eat 29 dots -> Inky still in house; 30th dot -> Inky exits
    for _ in range(29):
        eng._on_dot_eaten_house_counters()
    assert eng.ghosts[GhostName.INKY].house_state is HouseState.IN_HOUSE
    eng._on_dot_eaten_house_counters()
    assert eng.ghosts[GhostName.INKY].house_state is HouseState.EXITING

    # 60 more dots -> Clyde exits
    for _ in range(59):
        eng._on_dot_eaten_house_counters()
    assert eng.ghosts[GhostName.CLYDE].house_state is HouseState.IN_HOUSE
    eng._on_dot_eaten_house_counters()
    assert eng.ghosts[GhostName.CLYDE].house_state is HouseState.EXITING

    # Global dot counter after life lost: 7 -> Pinky, 17 -> Inky, 32 (Clyde inside) -> deactivate
    eng.use_global_dot_counter = True
    eng.global_dot_counter = 0
    for g in (GhostName.PINKY, GhostName.INKY, GhostName.CLYDE):
        eng.ghosts[g].house_state = HouseState.IN_HOUSE
    for _ in range(7):
        eng._on_dot_eaten_house_counters()
    assert eng.ghosts[GhostName.PINKY].house_state is HouseState.EXITING
    for _ in range(10):
        eng._on_dot_eaten_house_counters()
    assert eng.ghosts[GhostName.INKY].house_state is HouseState.EXITING
    for _ in range(15):
        eng._on_dot_eaten_house_counters()
    assert eng.use_global_dot_counter is False

    # Inactivity timeout: 4s on L1-4, 3s on L5+
    assert get_house_inactivity_ticks(1) == 4 * FPS
    assert get_house_inactivity_ticks(5) == 3 * FPS


def test_collisions_scoring_and_extra_life() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)

    # Eat all 4 ghosts on a single power pellet -> 200, 400, 800, 1600
    eng._trigger_frightened()
    expected_total = 0
    for idx, name in enumerate((GhostName.BLINKY, GhostName.PINKY, GhostName.INKY, GhostName.CLYDE)):
        ghost = eng.ghosts[name]
        ghost.house_state = HouseState.OUTSIDE
        ghost.x, ghost.y = eng.pacman.x, eng.pacman.y
        assert eng._handle_ghost_collisions() is True
        expected_total += GHOST_EAT_SCORES[idx]
        assert eng.score == expected_total
        assert ghost.mode is GhostMode.EATEN
        assert eng.state is GameState.EAT_GHOST_PAUSE
        eng.state = GameState.PLAYING

    # Extra life awarded once at 10,000 points
    lives_before = eng.lives
    eng.add_score(EXTRA_LIFE_SCORE - eng.score)
    assert eng.lives == lives_before + 1
    eng.add_score(5000)
    assert eng.lives == lives_before + 1

    # Fatal collision triggers DYING
    blinky = eng.ghosts[GhostName.BLINKY]
    blinky.house_state = HouseState.OUTSIDE
    blinky.mode = GhostMode.CHASE
    blinky.x, blinky.y = eng.pacman.x, eng.pacman.y
    assert eng._handle_ghost_collisions() is True
    assert eng.state is GameState.DYING


def test_fruit_schedule_spawns_and_scoring() -> None:
    eng = GameEngine(seed=7, start_in_attract=False)
    eng.start_new_game(seed=7, skip_ready=True)

    # Eat 69 pellets -> no fruit yet
    for _ in range(69):
        eng.maze.pellets.pop()
    assert eng.fruit_active is False

    # Eat 70th pellet via engine -> cherry spawns for 9-10 seconds
    tile = next(iter(eng.maze.pellets))
    eng.pacman.x, eng.pacman.y = tile_center_px(*tile)
    eng._handle_dot_eating()
    assert eng.fruit_active is True
    assert eng.fruit_symbol == "cherry"
    assert eng.fruit_points == 100
    assert FRUIT_MIN_TICKS <= eng.fruit_ticks_left <= FRUIT_MAX_TICKS

    # Collecting fruit awards points
    score_before = eng.score
    eng.pacman.x, eng.pacman.y = FRUIT_POS_PX
    eng._handle_fruit_eating()
    assert eng.fruit_active is False
    assert eng.score == score_before + 100

    # Eat up to 169 dots, then 170th triggers second fruit
    while eng.maze.dots_eaten < 169:
        eng.maze.pellets.pop()
    tile = next(iter(eng.maze.pellets))
    eng.pacman.x, eng.pacman.y = tile_center_px(*tile)
    eng._handle_dot_eating()
    assert eng.fruit_active is True

    # Verify per-level fruit sequence
    expected_fruits = [
        (1, "cherry", 100),
        (2, "strawberry", 300),
        (3, "peach", 500),
        (4, "peach", 500),
        (5, "apple", 700),
        (6, "apple", 700),
        (7, "grapes", 1000),
        (8, "grapes", 1000),
        (9, "galaxian", 2000),
        (10, "galaxian", 2000),
        (11, "bell", 3000),
        (12, "bell", 3000),
        (13, "key", 5000),
    ]
    for lvl, sym, pts in expected_fruits:
        spec = get_level_spec(lvl)
        assert (spec.bonus_symbol, spec.bonus_points) == (sym, pts)


def test_pellet_and_power_pellet_scoring() -> None:
    eng = GameEngine(seed=1, start_in_attract=False)
    eng.start_new_game(seed=1, skip_ready=True)
    p_tile = next(iter(eng.maze.pellets))
    eng.pacman.x, eng.pacman.y = tile_center_px(*p_tile)
    eng._handle_dot_eating()
    assert eng.score == PELLET_SCORE

    pp_tile = next(iter(eng.maze.power_pellets))
    eng.pacman.x, eng.pacman.y = tile_center_px(*pp_tile)
    eng._handle_dot_eating()
    assert eng.score == PELLET_SCORE + POWER_PELLET_SCORE


def test_deterministic_seeded_replay() -> None:
    def run_sim(seed: int) -> tuple[int, tuple[float, float], list[tuple[float, float]]]:
        eng = GameEngine(seed=seed, start_in_attract=False)
        eng.start_new_game(seed=seed, skip_ready=True)
        inputs = [Direction.LEFT, Direction.UP, Direction.RIGHT, Direction.DOWN]
        for i in range(600):
            eng.step(inputs[(i // 45) % 4])
        ghost_positions = [(g.x, g.y) for g in eng.ghosts.values()]
        return eng.score, (eng.pacman.x, eng.pacman.y), ghost_positions

    assert run_sim(123) == run_sim(123)
