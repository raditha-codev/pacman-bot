"""Autonomous Pac-Man player.

The bot only reads an `Observation` (what a player can see plus the published rule tables) and
returns one joystick direction per tick. It never touches the game object.

Algorithm: at every new tile it predicts each dangerous ghost's tile-by-tile route for the next
few seconds using the ghosts' public targeting rules (scatter/chase targets, no-reverse rule,
tie-breaks, forced reversals at scheduled mode switches), then runs a depth-first search over
Pac-Man's own routes through the maze. Routes that overlap a predicted ghost tile in time (with a
safety margin) are pruned; surviving routes are scored by pellets eaten, frightened ghosts caught,
fruit, distance to the remaining food, and how far the end of the route is from danger.
"""
from collections import deque

from . import tables
from .maze import Maze, DIRS, UP, LEFT, DOWN, RIGHT, opposite, wrap_tile, TUNNEL_ROW, TUNNEL_X, TILE
from .actors import chase_target, choose_direction, SCATTER_TARGETS

PX = tables.SPEED_NUM / tables.SPEED_DEN  # px per frame per 1 % of speed
HOUSE_EXIT_TILES = ((13, 14), (14, 14))


class _World:
    """Static maze graph shared by all bot instances."""

    def __init__(self):
        self.maze = Maze()
        self.tiles = [(x, y) for y in range(36) for x in range(-1, 29)
                      if self.maze.open(x, y) and (0 <= x < 28 or y == TUNNEL_ROW)
                      and (x, y) not in self._house()]
        self.tset = set(self.tiles)
        self.nbr = {}
        for t in self.tiles:
            self.nbr[t] = [(d, wrap_tile(t[0] + d[0], t[1] + d[1])) for d in DIRS
                           if wrap_tile(t[0] + d[0], t[1] + d[1]) in self.tset]
        self.dist = {t: self.bfs([t]) for t in self.tiles}

    @staticmethod
    def _house():
        return {(x, y) for x in range(11, 17) for y in range(16, 19)}

    def bfs(self, sources):
        d = {s: 0 for s in sources if s in self.tset}
        q = deque(d)
        while q:
            t = q.popleft()
            for _, n in self.nbr[t]:
                if n not in d:
                    d[n] = d[t] + 1
                    q.append(n)
        return d


_WORLD = None


def world():
    global _WORLD
    if _WORLD is None:
        _WORLD = _World()
    return _WORLD


class Bot:
    def __init__(self, horizon=150, margin=10):
        self.w = world()
        self.horizon = horizon
        self.margin = margin
        self.intent = None
        self.last_tile = None
        self.last_key = None
        self.cooldown = 0

    # ---------------------------------------------------------------- speeds
    def _ghost_frames_per_tile(self, obs, g, tile, frightened):
        normal, fright, tunnel = tables.ghost_speed(obs.level)
        if tile[1] == TUNNEL_ROW and tile[0] in TUNNEL_X:
            pct = tunnel
        elif frightened:
            pct = fright
        elif g.name == "blinky" and obs.elroy:
            _, s1, _, s2 = tables.elroy(obs.level)
            pct = s1 if obs.elroy == 1 else s2
        else:
            pct = normal
        return TILE / (pct * PX)

    # ---------------------------------------------------------------- prediction
    def _predict(self, obs):
        """Return {tile: [(t0, t1, ghost_index)]} for dangerous ghosts and edible ghost tracks."""
        w = self.w
        danger, edible = {}, {}
        horizon = self.horizon + 40
        fl = obs.fright_frames_left
        pac_tile, pac_dir = obs.pac_tile, obs.pac_dir
        blinky = next(g for g in obs.ghosts if g.name == "blinky")
        mode_left = obs.mode_frames_left
        for gi, g in enumerate(obs.ghosts):
            if g.state in ("eyes", "entering"):
                continue
            if g.state == "house":
                for t in HOUSE_EXIT_TILES:
                    danger.setdefault(t, []).append((60, 10 ** 6, gi))
                continue
            if g.state == "exiting":
                tile, d, t = (13, 14), (LEFT if True else RIGHT), 30.0
            else:
                tile, d = g.tile, g.dir
                if tile not in w.tset:
                    continue
                off = (g.x % TILE, g.y % TILE)[0 if d[0] else 1]
                frac = (TILE - off) if (d[0] + d[1]) > 0 else (off + 1)
                t = -(TILE - frac) * self._ghost_frames_per_tile(obs, g, tile, g.frightened) / TILE
            rev = g.reverse_pending
            frightened = g.frightened
            entered = True if g.state != "exiting" else False
            # current tile: decide the exit direction
            past_center = (g.state == "active" and
                           ((g.x % TILE - 3) * d[0] + (g.y % TILE - 3) * d[1]) > 0)
            steps = 0
            mode = obs.mode
            switched = False
            while t < horizon and steps < 40:
                steps += 1
                fpt = self._ghost_frames_per_tile(obs, g, tile, frightened)
                t1 = t + fpt
                if frightened and fl > t1 + 6:
                    edible.setdefault(tile, []).append((t, t1, gi))
                else:
                    danger.setdefault(tile, []).append((t, t1, gi))
                if frightened and t1 >= fl:
                    frightened = False
                if not switched and mode_left is not None and not frightened and t1 >= mode_left and fl == 0:
                    switched = True
                    rev = True
                    mode = "chase" if mode == "scatter" else "scatter"
                if rev and not (frightened and g.frightened is False):
                    rev = False
                    d = opposite(d)
                    nxt = wrap_tile(tile[0] + d[0], tile[1] + d[1])
                else:
                    if past_center:
                        nd = d
                        past_center = False
                    else:
                        if mode == "scatter" and not (g.name == "blinky" and obs.elroy):
                            target = SCATTER_TARGETS[g.name]
                        else:
                            target = chase_target(g.name, pac_tile, pac_dir, blinky.tile, tile)
                        nd = choose_direction(w.maze, tile, d, target, frightened=False) if not frightened else d
                        if frightened and wrap_tile(tile[0] + d[0], tile[1] + d[1]) not in w.tset:
                            opts = [x for x, n in w.nbr.get(tile, []) if x != opposite(d)]
                            nd = opts[0] if opts else opposite(d)
                    d = nd
                    nxt = wrap_tile(tile[0] + d[0], tile[1] + d[1])
                if nxt not in w.tset:
                    break
                tile = nxt
                t = t1
        return danger, edible

    # ---------------------------------------------------------------- search
    def decide(self, obs):
        if obs.state != "playing":
            self.last_tile = None
            return self.intent
        tile = obs.pac_tile
        key = (tile, obs.fright_frames_left > 0, tuple((g.state, g.frightened) for g in obs.ghosts))
        self.cooldown -= 1
        if tile == self.last_tile and key == self.last_key and self.cooldown > 0:
            return self.intent
        self.last_tile, self.last_key, self.cooldown = tile, key, 6
        if tile not in self.w.tset:
            return self.intent
        self.intent = self._plan(obs)
        return self.intent

    def _plan(self, obs):
        w = self.w
        danger, edible = self._predict(obs)
        normal, fright = tables.pacman_speed(obs.level)
        fl = obs.fright_frames_left
        food = set(obs.dots) | set(obs.energizers)
        food_dist = w.bfs(list(food)) if food else {}
        edible_now = [g.tile for g in obs.ghosts if g.frightened and g.state == "active"
                      and g.tile in w.tset]
        threats = [g for g in obs.ghosts if g.state == "active" and not g.frightened and g.tile in w.tset]
        ghosts_near = any(w.dist[obs.pac_tile].get(g.tile, 99) < 9 for g in threats)
        margin = self.margin
        horizon = self.horizon
        best = [None, -1e18]
        start = obs.pac_tile
        cur_dir = obs.pac_dir
        # time until Pac-Man leaves the current tile
        off = (obs.pac_x % TILE, obs.pac_y % TILE)[0 if cur_dir[0] else 1]
        pct0 = fright if fl > 0 else normal

        def fpt(t):
            return TILE / ((fright if fl > t else normal) * PX)

        def collide(tile, t0, t1):
            for a, b, _ in danger.get(tile, ()):
                if a - margin < t1 and t0 < b + margin:
                    return True
            return False

        def dfs(tile, d, t, score, eaten, ate_power, depth, first, visited, caught):
            # leave `tile` heading d; enter next tile
            nt = wrap_tile(tile[0] + d[0], tile[1] + d[1])
            t0 = t
            dur = fpt(t)
            pause = 0
            if nt in food and nt not in eaten:
                pause = tables.ENERGIZER_PAUSE if nt in obs.energizers else tables.DOT_PAUSE
            t1 = t0 + dur + pause
            powered = ate_power is not None and t0 > ate_power and tables.fright(obs.level)[0] > 0
            if not powered and collide(nt, t0, t1):
                val = -100000 + t0 * 10 + score * 0.01
                if val > best[1]:
                    best[:] = [first, val]
                return
            disc = 0.995 ** t0
            s = score
            new_eaten = eaten
            if nt in food and nt not in eaten:
                new_eaten = eaten | {nt}
                if nt in obs.energizers:
                    if ghosts_near or len(food) < 30:
                        s += 300 * disc
                    else:
                        s -= 400
                    if ate_power is None:
                        ate_power = t1
                else:
                    s += 10 * disc
            for a, b, gi in edible.get(nt, ()):
                if gi not in caught and a - 4 < t1 and t0 < b + 4:
                    s += 400 * disc
                    caught = caught | {gi}
            if obs.fruit and nt == obs.fruit:
                s += 300 * disc
            if nt in visited:
                s -= 3
            if t1 >= horizon or depth > 40:
                # leaf evaluation
                fd = food_dist.get(nt, 0) if not (food - new_eaten) == set() else 0
                s -= 4 * fd
                if edible_now and fl > t1 + 30:
                    gd = min(w.dist[nt].get(e, 99) for e in edible_now)
                    s -= 15 * gd
                if threats and not powered:
                    md = min(w.dist[nt].get(g.tile, 99) for g in threats)
                    s += 6 * min(md, 10)
                if s > best[1]:
                    best[:] = [first, s]
                return
            opts = [x for x, n in w.nbr[nt] if x != opposite(d)]
            if not opts:
                opts = [opposite(d)]
            v2 = visited | {nt}
            for nd in opts:
                dfs(nt, nd, t1, s, new_eaten, ate_power, depth + 1, first, v2, caught)

        t_first = (TILE - off if (cur_dir[0] + cur_dir[1]) > 0 else off + 1) / (pct0 * PX)
        for d, _ in w.nbr[start]:
            t = t_first if d == cur_dir else (TILE - (TILE - off if (cur_dir[0] + cur_dir[1]) > 0 else off + 1)) / (pct0 * PX)
            if d not in (cur_dir, opposite(cur_dir)):
                t = 3 / (pct0 * PX)
            # Pac-Man is still in `start` until t: check it is not lethal
            if collide(start, 0, t):
                continue
            dfs(start, d, t, 0.0, frozenset(), None, 0, d, frozenset([start]), frozenset())
        if best[0] is None:
            return obs.pac_dir
        return best[0]
