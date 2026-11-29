"""Autonomous Pac-Man player.

The bot only *reads* the game and returns one direction intent per tick - the
same interface the keyboard uses.  It plans by forward simulation: it takes a
private copy of what is on screen, tries every route through the next few
intersections with the real ghost rules, and keeps the route with the best
outcome (see README for the reasoning).
"""
from __future__ import annotations

from . import game as G
from .maze import EXITS, NEXT, OPEN, distances_from

DEATH = 100000.0


class Bot:
    def __init__(self, horizon: int = 110, max_nodes: int = 160, replan_ticks: int = 6) -> None:
        self.horizon = horizon            # ticks of look-ahead
        self.max_nodes = max_nodes        # route segments simulated per decision
        self.replan_ticks = replan_ticks
        self.near_penalty = 150.0         # per tile a ghost is closer than 4 at the horizon
        self.dot_pull = 0.5               # per tile of distance to the nearest dot
        self.energizer_cost = 300.0
        self.cut_at_budget = True
        self.stall_ticks = 240            # no dot for this long => look elsewhere
        self.avoid_ticks = 600
        self.avoid_radius = 12
        self._intent = None
        self._last_tile = -1
        self._last_tick = -10 ** 9
        self._nodes = 0
        self._budget = 0
        self._last_dots = -1              # dots eaten when progress was last seen
        self._progress_tick = 0
        self._avoid: dict[int, int] = {}  # dot tile -> tick until which it is skipped

    # ------------------------------------------------------------------ API
    def choose(self, game: G.Game):
        """Direction intent for this tick (UP/LEFT/DOWN/RIGHT or None)."""
        if game.state != G.PLAY:
            self._last_tile = -1
            return self._intent if game.state == G.READY else None
        if game.eat_pause > 0:
            return self._intent
        pac = game.pac
        if (pac.tile == self._last_tile and pac.moving
                and game.ticks - self._last_tick < self.replan_ticks):
            return self._intent
        self._last_tile = pac.tile
        self._last_tick = game.ticks
        self._track_progress(game)
        self._intent = self._plan(game)
        return self._intent

    def _track_progress(self, game: G.Game) -> None:
        """If no dot has been eaten for a while, stop aiming at the closest dot.

        A dot that ghosts keep guarding would otherwise hold Pac-Man nearby
        forever; skipping it for a few seconds sends him to another part of
        the maze, which also drags the ghosts away from it.
        """
        now = game.ticks
        if game.dots_eaten != self._last_dots or game.fright_left > 0:
            self._last_dots = game.dots_eaten
            self._progress_tick = now
        elif now - self._progress_tick > self.stall_ticks:
            self._progress_tick = now
            src = game.pac.tile
            dist = distances_from(src)
            for t, v in enumerate(game.pellets):
                if v and dist[t] <= self.avoid_radius:
                    self._avoid[t] = now + self.avoid_ticks
        if self._avoid:
            self._avoid = {t: u for t, u in self._avoid.items() if u > now and game.pellets[t]}

    # ------------------------------------------------------------- planning
    def _plan(self, game: G.Game):
        pac = game.pac
        best, best_v = None, -1e18
        self._nodes = 0
        options = EXITS[pac.tile]
        share = max(1, self.max_nodes // max(1, len(options)))
        for d in options:
            self._budget = self._nodes + share
            v = self._explore(game.clone(), d, self.horizon)
            if d == pac.dir:
                v += 1.0                       # hysteresis: do not dither
            elif d == pac.dir ^ 2:
                v -= 1.0
            if v > best_v:
                best, best_v = d, v
        return best

    def _explore(self, sim: G.Game, intent: int, t_left: int) -> float:
        """Hold `intent` to the next intersection, then recurse over the exits."""
        self._nodes += 1
        pac = sim.pac
        horizon = self.horizon
        value = 0.0
        tick = sim.tick
        while t_left > 0:
            tile = pac.tile
            score = sim.score
            tick(intent)
            if sim.eat_pause == 0:
                t_left -= 1
            gained = sim.score - score
            if gained:
                if gained == 50 and sim.dots_left > _ENERGIZERS_LEFT(sim):
                    gained -= self.energizer_cost
                value += gained * (0.7 + 0.3 * t_left / horizon)
            st = sim.state
            if st != G.PLAY:
                if st == G.DYING:
                    return value - DEATH * (0.5 + 0.5 * t_left / horizon)
                return value + 2000.0           # level cleared
            nt = pac.tile
            if nt != tile:
                ex = EXITS[nt]
                if len(ex) >= 3:
                    break
                if OPEN[NEXT[nt][pac.dir]]:
                    intent = pac.dir
                else:
                    intent = ex[0] if ex[1] == pac.dir ^ 2 else ex[1]
        if t_left <= 0:
            return value + self._leaf(sim)
        back = pac.dir ^ 2
        ex = [d for d in EXITS[pac.tile] if d != back]
        if self._nodes + len(ex) > self._budget:
            if self.cut_at_budget:
                return value + self._leaf(sim)
            # out of budget: just carry on straight (or any way) to the horizon
            ex = [pac.dir] if pac.dir in ex else ex[:1]
        best = -1e18
        last = len(ex) - 1
        for i, d in enumerate(ex):
            v = self._explore(sim if i == last else sim.clone(), d, t_left)
            if v > best:
                best = v
        return value + best

    def _leaf(self, sim: G.Game) -> float:
        pac = sim.pac
        dist = distances_from(pac.tile)
        v = 0.0
        if sim.fright_left > 0:
            # chase the nearest edible ghost that can still be reached in time
            pts = G.T.GHOST_POINTS[min(sim.ghost_combo, 3)]
            reach = sim.fright_left / 8.0
            best = 0.0
            for g in sim.ghosts:
                if g.frightened and g.state == G.OUT:
                    d = dist[g.tile]
                    if d < reach:
                        b = pts * (1.0 - d / 40.0)
                        if b > best:
                            best = b
            v += best
        else:
            for g in sim.ghosts:
                if g.state == G.OUT:
                    d = dist[g.tile]
                    if d <= 3:
                        v -= self.near_penalty * (4 - d)
        return v - self.dot_pull * _nearest_dot(sim, pac.tile, self._avoid)


def _ENERGIZERS_LEFT(sim: G.Game) -> int:
    return sim.pellets.count(2)


def _nearest_dot(sim: G.Game, src: int, avoid) -> int:
    """Walking distance in tiles to the closest dot (energizers only when no dots remain)."""
    pellets = sim.pellets
    want = 1 if sim.dots_left > pellets.count(2) else 2
    if pellets[src] == want and src not in avoid:
        return 0
    seen = {src}
    frontier = [src]
    n = 0
    while frontier:
        n += 1
        nxt = []
        for t in frontier:
            for d in EXITS[t]:
                u = NEXT[t][d]
                if u not in seen:
                    if pellets[u] == want and u not in avoid:
                        return n
                    seen.add(u)
                    nxt.append(u)
        frontier = nxt
    return _nearest_dot(sim, src, ()) if avoid else 0
