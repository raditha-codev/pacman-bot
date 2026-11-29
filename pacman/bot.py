"""Autonomous Pac-Man bot using read-only GameObservation and multi-horizon danger planning."""

from __future__ import annotations

from collections import deque

from pacman.constants import (
    GHOST_TIE_BREAK_ORDER,
    TUNNEL_ROW,
    Direction,
    GhostMode,
    HouseState,
)
from pacman.engine import GameObservation, GhostObservation
from pacman.maze import Maze, wrap_col

FRUIT_TILES: tuple[tuple[int, int], ...] = ((13, 20), (14, 20))


class PacManBot:
    """Autonomous player that reads only GameObservation and emits one Direction per tick."""

    def __init__(self) -> None:
        self._maze = Maze()
        self._neighbors: dict[tuple[int, int], list[tuple[Direction, tuple[int, int]]]] = {}
        self._dist: dict[tuple[int, int], dict[tuple[int, int], int]] = {}
        self._junctions: set[tuple[int, int]] = set()
        self._build_graph()
        self._last_decision: Direction = Direction.LEFT
        self._last_cache_key: tuple | None = None

    def _build_graph(self) -> None:
        walkable = self._maze.walkable_tiles()
        for col, row in walkable:
            adj: list[tuple[Direction, tuple[int, int]]] = []
            for d in GHOST_TIE_BREAK_ORDER:
                nc = col + d.dx
                nr = row + d.dy
                if nr == TUNNEL_ROW:
                    nc = wrap_col(nc)
                if self._maze.is_walkable_for_pacman(nc, nr):
                    adj.append((d, (nc, nr)))
            self._neighbors[(col, row)] = adj
            if len(adj) >= 3:
                self._junctions.add((col, row))

        # All-pairs shortest path via BFS from each of the 300 walkable tiles
        for src in walkable:
            dmap: dict[tuple[int, int], int] = {src: 0}
            q: deque[tuple[int, int]] = deque([src])
            while q:
                u = q.popleft()
                du = dmap[u] + 1
                for _, v in self._neighbors[u]:
                    if v not in dmap:
                        dmap[v] = du
                        q.append(v)
            self._dist[src] = dmap

    def reset(self) -> None:
        self._last_decision = Direction.LEFT
        self._last_cache_key = None

    def _ghost_directional_bfs(
        self, start: tuple[int, int], start_dir: Direction, max_depth: int = 16
    ) -> dict[tuple[int, int], int]:
        """Compute minimum steps for a ghost to reach tiles without reversing on step 1."""
        if start not in self._neighbors:
            return {}
        dmap: dict[tuple[int, int], int] = {start: 0}
        q: deque[tuple[tuple[int, int], Direction, int]] = deque()
        rev = start_dir.opposite()

        # First step: ghost cannot reverse direction
        for d, nxt in self._neighbors[start]:
            if d is rev:
                continue
            dmap[nxt] = 1
            q.append((nxt, d, 1))

        while q:
            u, cur_d, depth = q.popleft()
            if depth >= max_depth:
                continue
            u_rev = cur_d.opposite()
            nd = depth + 1
            for d, v in self._neighbors[u]:
                if d is u_rev:
                    continue
                if v not in dmap:
                    dmap[v] = nd
                    q.append((v, d, nd))
        return dmap

    def _safe_reachability(
        self,
        start: tuple[int, int],
        danger_maps: list[dict[tuple[int, int], int]],
        max_depth: int = 12,
        margin: int = 1,
    ) -> tuple[int, int, set[tuple[int, int]], dict[tuple[int, int], int]]:
        """BFS from `start` (at Pac-Man step 1) over tiles safe from all dangerous ghosts."""
        # Check if start tile itself is immediately lethal
        for gmap in danger_maps:
            if gmap.get(start, 999) <= 1 + margin:
                return 0, 0, set(), {}

        visited: dict[tuple[int, int], int] = {start: 1}
        junction_count = 1 if start in self._junctions else 0
        q: deque[tuple[int, int]] = deque([start])

        while q:
            u = q.popleft()
            du = visited[u]
            if du >= max_depth:
                continue
            nd = du + 1
            for _, v in self._neighbors[u]:
                if v in visited:
                    continue
                safe = True
                for gmap in danger_maps:
                    g_arr = gmap.get(v, 999)
                    if g_arr <= nd + margin:
                        safe = False
                        break
                if safe:
                    visited[v] = nd
                    if v in self._junctions:
                        junction_count += 1
                    q.append(v)

        return len(visited), junction_count, set(visited.keys()), visited

    def choose_direction(self, obs: GameObservation) -> Direction:
        """Select the best single-tick direction intent from the visible observation."""
        pac_tile = obs.pacman_tile
        if pac_tile not in self._neighbors:
            return obs.pacman_dir if obs.pacman_dir is not Direction.NONE else Direction.LEFT

        # Cache per discrete tile/ghost state so 20-game benchmarks run very fast
        ghost_sig = tuple(
            (g.tile, g.direction, g.mode, g.house_state) for g in obs.ghosts
        )
        fright_bucket = 0 if obs.fright_ticks_left == 0 else (1 if obs.fright_ticks_left <= 70 else 2)
        cache_key = (pac_tile, obs.pacman_dir, ghost_sig, fright_bucket, obs.fruit_active, obs.dots_remaining)
        if cache_key == self._last_cache_key:
            return self._last_decision

        dangerous: list[GhostObservation] = []
        edible: list[GhostObservation] = []

        for g in obs.ghosts:
            if g.house_state is HouseState.OUTSIDE:
                if g.mode is GhostMode.EATEN:
                    continue
                if g.mode is GhostMode.FRIGHTENED and obs.fright_ticks_left > 75:
                    edible.append(g)
                else:
                    dangerous.append(g)
            elif g.house_state is HouseState.EXITING and g.mode is not GhostMode.FRIGHTENED:
                dangerous.append(g)

        # Build directional arrival-time maps for all dangerous ghosts
        danger_maps: list[dict[tuple[int, int], int]] = []
        for g in dangerous:
            if g.house_state is HouseState.EXITING:
                # Exiting ghost emerges at (13, 14) / (14, 14)
                danger_maps.append(self._ghost_directional_bfs((13, 14), Direction.LEFT, max_depth=8))
            else:
                danger_maps.append(self._ghost_directional_bfs(g.tile, g.direction, max_depth=16))

        min_danger_here = min((gm.get(pac_tile, 999) for gm in danger_maps), default=999)

        # Evaluate each legal move from pac_tile
        candidates = self._neighbors[pac_tile]
        if not candidates:
            return obs.pacman_dir

        best_dir = candidates[0][0]
        best_score = -1e18

        all_dots = obs.pellets | obs.power_pellets
        pellets = obs.pellets
        power_pellets = obs.power_pellets

        for d, nxt in candidates:
            score = 0.0

            # 1. Immediate ghost collision / proximity check
            min_g_dist = min((gm.get(nxt, 999) for gm in danger_maps), default=999)
            # Also check undirected distance to avoid head-on swap collisions
            min_undir = min(
                (self._dist[nxt].get(g.tile, 999) for g in dangerous if g.tile in self._dist[nxt]),
                default=999,
            )
            eff_dist = min(min_g_dist, min_undir)
            is_lifesaver_pp = (
                nxt in power_pellets
                and obs.fright_ticks_left == 0
                and eff_dist >= 2
                and min_danger_here <= 7
            )

            if is_lifesaver_pp:
                # Stepping onto a power pellet while ghosts are pressing flips them immediately
                score += 4_500.0
            elif eff_dist <= 1:
                score -= 100_000.0
            elif eff_dist == 2:
                score -= 25_000.0
            elif eff_dist == 3:
                score -= 4_500.0
            elif eff_dist == 4:
                score -= 1_100.0
            elif eff_dist == 5:
                score -= 260.0
            elif eff_dist <= 7:
                score -= 50.0 / (eff_dist - 3)

            # 2. Multi-step safe escape corridor & junction check (prevents getting pinched!)
            safety_margin = 2 if obs.dots_remaining <= 20 else 1
            safe_count, safe_junc, safe_tiles, safe_dists = self._safe_reachability(
                nxt, danger_maps, max_depth=12, margin=safety_margin
            )
            if not is_lifesaver_pp:
                if safe_count == 0:
                    score -= 55_000.0
                elif safe_junc == 0:
                    score -= 18_000.0 - safe_count * 400.0
                elif safe_junc == 1 and safe_count < 10:
                    score -= 3_000.0 - safe_count * 200.0
                else:
                    score += min(safe_count, 40) * 4.0 + min(safe_junc, 6) * 45.0

            # 3. Hunt frightened ghosts when safely reachable before fright expires
            if edible and safe_count >= 4:
                max_chase_tiles = max(2, (obs.fright_ticks_left - 60) // 7)
                best_edible_dist = 999
                for eg in edible:
                    if eg.tile in self._dist[nxt]:
                        ed = self._dist[nxt][eg.tile]
                        if ed < best_edible_dist:
                            best_edible_dist = ed
                if best_edible_dist <= max_chase_tiles:
                    score += 1_800.0 - best_edible_dist * 90.0

            # 4. Collect bonus fruit when active and safely reachable
            if obs.fruit_active and safe_count >= 6:
                f_dist = min(self._dist[nxt].get(ft, 999) for ft in FRUIT_TILES)
                max_fruit_tiles = max(2, obs.fruit_ticks_left // 8)
                if f_dist <= max_fruit_tiles and f_dist <= 16:
                    # Only chase fruit if no dangerous ghost is right on top of it
                    fruit_danger = min(
                        (gm.get(FRUIT_TILES[0], 999) for gm in danger_maps), default=999
                    )
                    if fruit_danger > f_dist + 2:
                        score += 650.0 - f_dist * 30.0

            # 5. Tactical power pellet usage
            if power_pellets:
                pp_dist = min(self._dist[nxt].get(pp, 999) for pp in power_pellets)
                if min_danger_here <= 7 and obs.fright_ticks_left == 0:
                    # Ghosts are pressing: prioritize reaching a power pellet!
                    if pp_dist <= 8:
                        score += 1_200.0 - pp_dist * 100.0
                elif len(pellets) > 15 and obs.fright_ticks_left == 0 and min_danger_here > 11:
                    # Save power pellets for when ghosts are closer (unless almost done)
                    if nxt in power_pellets:
                        score -= 180.0

            # 6. Nearest safe pellet progress
            if all_dots:
                # Prefer pellets reachable along safe paths; fall back to global shortest distance
                safe_dot_dist = 999
                for t in safe_tiles:
                    if t in all_dots:
                        td = safe_dists[t]
                        if td < safe_dot_dist:
                            safe_dot_dist = td
                if safe_dot_dist < 999:
                    score += 360.0 - safe_dot_dist * 22.0
                else:
                    # Nearest dot globally
                    dmap_nxt = self._dist[nxt]
                    nearest_any = min(dmap_nxt[dot] for dot in all_dots)
                    score += 220.0 - nearest_any * 12.0

                if nxt in pellets:
                    score += 95.0
                elif nxt in power_pellets and (min_danger_here <= 9 or len(pellets) <= 15):
                    score += 160.0

            # 7. Anti-oscillation / cornering continuity bias
            if d is obs.pacman_dir:
                score += 18.0
            elif d is obs.pacman_dir.opposite() and min_danger_here > 5:
                score -= 28.0

            if score > best_score:
                best_score = score
                best_dir = d

        self._last_cache_key = cache_key
        self._last_decision = best_dir
        return best_dir
