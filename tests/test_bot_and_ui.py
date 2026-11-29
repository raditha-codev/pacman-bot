import subprocess
import sys

import pygame

import bench
from helpers import playing
from pacman import game as G
from pacman.bot import Bot
from pacman.render import H, W, Renderer


def snapshot(g):
    return (g.ticks, g.score, g.lives, g.state, g.state_timer, g.fright_left, g.mode_left, g.phase,
            g.prng, g.rng.getstate(), bytes(g.pellets), g.dots_eaten, g.global_count,
            tuple(getattr(g.pac, a) for a in g.pac.__slots__),
            tuple(tuple(getattr(gh, a) for a in gh.__slots__) for gh in g.ghosts))


def test_bot_only_reads_the_game():
    g, bot = G.Game(seed=3), Bot()
    for _ in range(600):
        before = snapshot(g)
        intent = bot.choose(g)
        assert snapshot(g) == before
        assert intent in (None, 0, 1, 2, 3)
        g.tick(intent)


def test_clone_is_independent_and_hides_the_random_generators():
    g = playing(seed=4)
    before = snapshot(g)
    c = g.clone()
    assert c.rng is not g.rng and c.prng != g.prng
    for _ in range(500):
        c.tick(1)
    assert snapshot(g) == before


def test_bot_games_replay_exactly_from_the_seed():
    a = bench.play(7, max_ticks=1500)
    b = bench.play(7, max_ticks=1500)
    a.pop("wall_seconds"), b.pop("wall_seconds")
    assert a == b and a["score"] > 0


def test_bot_survives_and_scores_early_on():
    r = bench.play(1, max_ticks=40 * 60)
    assert r["deaths"] == 0 and r["score"] >= 1000


def test_benchmark_stops_at_the_time_cap():
    r = bench.play(2, max_ticks=600)
    assert r["ended"] == "time cap" and r["game_seconds"] == 10.0


def test_summary_statistics():
    rows = [dict(score=100, level_reached=1, levels_cleared=0, deaths=3),
            dict(score=300, level_reached=3, levels_cleared=2, deaths=1),
            dict(score=800, level_reached=2, levels_cleared=1, deaths=2)]
    s = bench.summarize(rows)
    assert s == {"games": 3, "mean_score": 400.0, "median_score": 300, "best_score": 800,
                 "mean_levels_cleared": 1.0, "deaths_per_level": 1.0, "games_reaching_level_2": 2}


def test_renderer_draws_every_state_headless():
    pygame.display.init()
    pygame.display.set_mode((W, H))
    r = Renderer()
    assert r.draw_title(500, 1234).get_size() == (224, 288)
    g = G.Game(seed=1)
    for state in (G.READY, G.PLAY, G.DYING, G.LEVEL_CLEAR, G.GAME_OVER):
        g.state = state
        g.state_timer = 50
        g.fruit_left = 100
        g.fright_left = 30
        g.ghosts[1].frightened = True
        g.ghosts[2].state = G.EYES
        frame = r.draw_game(g, "BOT", "PAUSED")
        assert frame.get_size() == (224, 288)
    wall = sum(1 for x in range(W) for y in range(H) if r.maze.get_at((x, y))[:3] == (33, 33, 255))
    assert wall > 2000
    pygame.quit()


def test_main_runs_headless_with_the_bot():
    out = subprocess.run([sys.executable, "main.py", "--bot", "--seed", "1", "--frames", "400", "--mute"],
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
