"""The Pac-Man simulation: a deterministic 60 Hz state machine with no pygame dependency.

`Game.tick(intent)` advances exactly one logic tick.  `intent` is the single
input a player has: a direction (UP/LEFT/DOWN/RIGHT) or None for "no change".
Everything is driven by integer pixel positions and a seeded RNG, so a game is
reproduced exactly by its seed and its input sequence.
"""
from __future__ import annotations

import random

from . import tables as T
from .ai import BLINKY, CLYDE, INKY, PINKY, chase_target, choose_direction, random_direction
from .maze import (CX, CY, DOOR_Y, DOWN, DX, DY, FRUIT_POS, GHOST_HOME_X, HOUSE_TARGET, HOUSE_X,
                   HOUSE_Y, LEFT, NEXT, OPEN, PAC_START, PELLET0, RIGHT, SCATTER_TARGETS,
                   TOTAL_DOTS, TUNNEL, TX, TY, UP, tile_at)

# game states
READY, PLAY, DYING, LEVEL_CLEAR, GAME_OVER = range(5)
STATE_NAMES = ("ready", "play", "dying", "level_clear", "game_over")
# ghost states
HOUSE, LEAVING, OUT, EYES, ENTERING = range(5)

FIRST_READY_TICKS = 240
READY_TICKS = 120
GHOST_EAT_PAUSE = 60
DEATH_FREEZE_TICKS = 60
DEATH_ANIM_TICKS = 90
DEATH_TICKS = DEATH_FREEZE_TICKS + DEATH_ANIM_TICKS + 30
CLEAR_FREEZE_TICKS = 60
CLEAR_FLASH_TICKS = 96
CLEAR_TICKS = CLEAR_FREEZE_TICKS + CLEAR_FLASH_TICKS
FRUIT_SCORE_TICKS = 120


_CLONE_RNG = random.Random(0)     # shared by look-ahead copies only


class Pac:
    __slots__ = ("px", "py", "dir", "intent", "tile", "acc", "pause", "moving")

    def __init__(self) -> None:
        self.px, self.py = PAC_START
        self.dir = LEFT
        self.intent = None
        self.tile = tile_at(self.px, self.py)
        self.acc = 0
        self.pause = 0          # frames to stand still after eating
        self.moving = True


class Ghost:
    __slots__ = ("id", "px", "py", "dir", "turn", "planned", "tile", "state", "frightened",
                 "reverse", "acc", "dots", "exit_right")

    def __init__(self, gid: int) -> None:
        self.id = gid
        self.dots = 0           # personal dot counter (kept across lives)
        self.reset()

    def reset(self) -> None:
        self.px = GHOST_HOME_X[self.id]
        self.py = DOOR_Y if self.id == BLINKY else HOUSE_Y
        self.state = OUT if self.id == BLINKY else HOUSE
        self.dir = LEFT if self.id == BLINKY else (DOWN if self.id == PINKY else UP)
        self.turn = self.planned = LEFT
        self.tile = tile_at(self.px, self.py)
        self.frightened = False
        self.reverse = False
        self.acc = 0
        self.exit_right = False


class Game:
    def __init__(self, seed: int = 0, start_level: int = 1, lives: int = 3, high_score: int = 0) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        # The frightened PRNG restarts from the same value on every level and
        # life (Dossier); that value is derived from the game seed.
        self._fright_seed = (seed * 2654435761 + 0x9E3779B9) & 0x7FFFFFFF
        self.prng = self._fright_seed
        self.level = start_level
        self.lives = lives
        self.score = 0
        self.high_score = high_score
        self.extra_life_given = False
        self.ticks = 0
        self.deaths = 0
        self.levels_cleared = 0
        self.events: list[str] = []
        self.pac = Pac()
        self.ghosts = [Ghost(i) for i in range(4)]
        self.global_counter_on = False
        self.global_count = 0
        self._start_level()
        self.state = READY
        self.state_timer = FIRST_READY_TICKS

    # ------------------------------------------------------------------ setup
    def _start_level(self) -> None:
        self.spec = T.level_spec(self.level)
        self.schedule = T.mode_schedule(self.level)
        self.dot_limits = T.dot_limits(self.level)
        self.release_limit = T.release_timer_limit(self.level)
        self.pellets = bytearray(PELLET0)
        self.dots_eaten = 0
        self.dots_left = TOTAL_DOTS
        for g in self.ghosts:
            g.dots = 0
        self.global_counter_on = False
        self.global_count = 0
        self.elroy_suspended = False
        self._reset_actors()

    def _reset_actors(self) -> None:
        self.pac = Pac()
        for g in self.ghosts:
            g.reset()
        b = self.ghosts[BLINKY]
        b.planned = LEFT
        self.phase = 0
        self.mode_left = self.schedule[0]
        self.scatter = True
        self.fright_left = 0
        self.ghost_combo = 0
        self.eat_pause = 0
        self.eaten_ghost = None          # ghost shown as a score during the pause
        self.release_timer = 0
        self.prng = self._fright_seed
        self.fruit_left = 0              # ticks the fruit remains
        self.fruit_score_left = 0        # ticks the fruit's score is shown
        b.planned = self._choose(b, NEXT[b.tile][LEFT], LEFT)

    def clone(self) -> "Game":
        """An independent copy for look-ahead (used by the bot, never by the game).

        The copy does not share the real random generators: its frightened PRNG
        is re-seeded and its fruit timer uses a throw-away generator, so a
        planner cannot peek at numbers a player could not know.
        """
        c = Game.__new__(Game)
        c.__dict__.update(self.__dict__)
        c.pellets = bytearray(self.pellets)
        c.events = []
        c.rng = _CLONE_RNG
        c.prng = (self.ticks * 7919 + 12345) & 0x7FFFFFFF
        p, q = self.pac, Pac.__new__(Pac)
        q.px, q.py, q.dir, q.intent, q.tile, q.acc, q.pause, q.moving = \
            p.px, p.py, p.dir, p.intent, p.tile, p.acc, p.pause, p.moving
        c.pac = q
        gs = []
        for g in self.ghosts:
            h = Ghost.__new__(Ghost)
            (h.id, h.px, h.py, h.dir, h.turn, h.planned, h.tile, h.state, h.frightened,
             h.reverse, h.acc, h.dots, h.exit_right) = (
                g.id, g.px, g.py, g.dir, g.turn, g.planned, g.tile, g.state, g.frightened,
                g.reverse, g.acc, g.dots, g.exit_right)
            gs.append(h)
        c.ghosts = gs
        if self.eaten_ghost is not None:
            c.eaten_ghost = gs[self.eaten_ghost.id]
        return c

    # --------------------------------------------------------------- queries
    @property
    def elroy(self) -> int:
        """0, 1 or 2: Blinky's current Cruise Elroy stage."""
        if self.elroy_suspended:
            return 0
        if self.dots_left <= self.spec.elroy2_dots:
            return 2
        if self.dots_left <= self.spec.elroy1_dots:
            return 1
        return 0

    @property
    def fright_flashing(self) -> bool:
        return 0 < self.fright_left <= self.spec.flashes * 2 * T.FLASH_TICKS

    @property
    def fright_white(self) -> bool:
        return self.fright_flashing and ((self.fright_left - 1) // T.FLASH_TICKS) % 2 == 1

    @property
    def over(self) -> bool:
        return self.state == GAME_OVER

    def ghost_target(self, g: Ghost) -> tuple[int, int]:
        """Target tile (col, row) for a ghost in scatter/chase or as eyes."""
        if g.state == EYES:
            return HOUSE_TARGET
        if self.scatter and not (g.id == BLINKY and self.elroy):
            return SCATTER_TARGETS[g.id]
        p, b = self.pac, self.ghosts[BLINKY]
        return chase_target(g.id, TX[p.tile], TY[p.tile], p.dir, TX[b.tile], TY[b.tile],
                            TX[g.tile], TY[g.tile])

    def ghost_rate(self, g: Ghost) -> int:
        st = g.state
        if st == OUT:
            s = self.spec
            if TUNNEL[g.tile]:
                return s.tunnel_rate
            if g.frightened:
                return s.fright_ghost_rate
            if g.id == BLINKY:
                e = self.elroy
                if e:
                    return s.elroy2_rate if e == 2 else s.elroy1_rate
            return s.ghost_rate
        if st == EYES or st == ENTERING:
            return T.EYES_RATE
        return T.HOUSE_RATE

    def pac_rate(self) -> int:
        return self.spec.fright_pac_rate if self.fright_left > 0 else self.spec.pac_rate

    # ------------------------------------------------------------------ tick
    def tick(self, intent: int | None = None) -> None:
        self.events.clear()
        st = self.state
        if st == PLAY:
            self.ticks += 1
            self._play_tick(intent)
        elif st == READY:
            self.ticks += 1
            if intent is not None:
                self.pac.intent = intent
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.state = PLAY
        elif st == DYING:
            self.ticks += 1
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.lives -= 1
                if self.lives <= 0:
                    self.state = GAME_OVER
                    self.events.append("game_over")
                else:
                    self.global_counter_on = True
                    self.global_count = 0
                    self.elroy_suspended = True
                    self._reset_actors()
                    self.state = READY
                    self.state_timer = READY_TICKS
        elif st == LEVEL_CLEAR:
            self.ticks += 1
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.level += 1
                self.levels_cleared += 1
                self._start_level()
                self.state = READY
                self.state_timer = READY_TICKS

    def _play_tick(self, intent: int | None) -> None:
        pac = self.pac
        if intent is not None:
            pac.intent = intent
        ghosts = self.ghosts

        if self.eat_pause > 0:
            # Everything freezes while the ghost score shows, except eyes heading home.
            self.eat_pause -= 1
            if self.eat_pause == 0:
                self.eaten_ghost = None
            for g in ghosts:
                if (g.state == EYES or g.state == ENTERING) and g is not self.eaten_ghost:
                    self._move_ghost(g)
            return

        # --- timers ---
        if self.fright_left > 0:
            self.fright_left -= 1
            if self.fright_left == 0:
                for g in ghosts:
                    g.frightened = False
                self.events.append("fright_end")
        else:
            self.mode_left -= 1
            if self.mode_left <= 0:
                self.phase += 1
                self.mode_left = self.schedule[self.phase]
                self.scatter = self.phase % 2 == 0
                self._signal_reversal()
        if self.fruit_left > 0:
            self.fruit_left -= 1
        if self.fruit_score_left > 0:
            self.fruit_score_left -= 1
        self._update_house()

        # --- Pac-Man ---
        if pac.pause > 0:
            pac.pause -= 1
        else:
            pac.acc += self.pac_rate()
            while pac.acc >= 16:
                pac.acc -= 16
                self._pac_step()
        if self.state != PLAY:
            return                      # level cleared

        # --- ghosts ---
        for g in ghosts:
            self._move_ghost(g)

        # --- collisions: Pac-Man and a ghost share a tile (checked once per tick,
        # which is what lets them occasionally pass through each other) ---
        pt = pac.tile
        for g in ghosts:
            if g.state == OUT and g.tile == pt:
                if g.frightened:
                    self._eat_ghost(g)
                else:
                    self.state = DYING
                    self.state_timer = DEATH_TICKS
                    self.deaths += 1
                    self.events.append("death")
                break

    # --------------------------------------------------------------- Pac-Man
    def _pac_step(self) -> None:
        """Move Pac-Man one pixel, applying the buffered turn and cornering."""
        p = self.pac
        t = p.tile
        d = p.dir
        it = p.intent
        nxt = NEXT[t]
        if it is not None and it != d and OPEN[nxt[it]]:
            d = p.dir = it
        ox, oy = p.px & 7, p.py & 7
        if d & 1:                               # left / right
            if ox == CX and not OPEN[nxt[d]]:
                p.moving = False
                return
            px = p.px + DX[d]
            if px < -16:
                px += 256
            elif px >= 240:
                px -= 256
            p.px = px
            if oy < CY:                         # cornering: slide onto the lane's centre line
                p.py += 1
            elif oy > CY:
                p.py -= 1
        else:                                   # up / down
            if oy == CY and not OPEN[nxt[d]]:
                p.moving = False
                return
            p.py += DY[d]
            if ox < CX:
                p.px += 1
            elif ox > CX:
                p.px -= 1
        p.moving = True
        nt = ((p.py >> 3) << 5) + (p.px >> 3) + 2
        if nt != t:
            p.tile = nt
            if self.pellets[nt]:
                self._eat_pellet(nt)
        if self.fruit_left > 0 and p.py == FRUIT_POS[1] and abs(p.px - FRUIT_POS[0]) <= 4:
            self.fruit_left = 0
            self.fruit_score_left = FRUIT_SCORE_TICKS
            self._add_score(self.spec.fruit_points)
            self.events.append("fruit")

    def _eat_pellet(self, tile: int) -> None:
        kind = self.pellets[tile]
        self.pellets[tile] = 0
        self.dots_eaten += 1
        self.dots_left -= 1
        pac = self.pac
        if kind == 1:
            pac.pause = 1
            self._add_score(T.DOT_POINTS)
            self.events.append("dot")
        else:
            pac.pause = 3
            self._add_score(T.ENERGIZER_POINTS)
            self.events.append("energizer")
            self._start_fright()
        # ghost-house dot counters
        self.release_timer = 0
        ghosts = self.ghosts
        if self.global_counter_on:
            self.global_count += 1
            c = self.global_count
            if c == T.GLOBAL_DOT_LIMITS[PINKY]:
                self._release(ghosts[PINKY])
            elif c == T.GLOBAL_DOT_LIMITS[INKY]:
                self._release(ghosts[INKY])
            elif c == T.GLOBAL_DOT_LIMITS[CLYDE] and ghosts[CLYDE].state == HOUSE:
                self.global_counter_on = False
                self.global_count = 0
        else:
            for g in ghosts[1:]:
                if g.state == HOUSE:
                    g.dots += 1
                    break
        if self.dots_eaten in T.FRUIT_DOTS:
            self.fruit_left = self.rng.randint(T.FRUIT_MIN_TICKS, T.FRUIT_MAX_TICKS)
            self.fruit_score_left = 0
        if self.dots_left == 0:
            self.state = LEVEL_CLEAR
            self.state_timer = CLEAR_TICKS
            self.events.append("level_clear")

    def _add_score(self, pts: int) -> None:
        self.score += pts
        if not self.extra_life_given and self.score >= T.EXTRA_LIFE_SCORE:
            self.extra_life_given = True
            self.lives += 1
            self.events.append("extra_life")
        if self.score > self.high_score:
            self.high_score = self.score

    # ---------------------------------------------------------------- ghosts
    def _signal_reversal(self) -> None:
        for g in self.ghosts:
            if g.state == OUT:
                g.reverse = True
            elif g.state == HOUSE or g.state == LEAVING:
                g.exit_right = True

    def _start_fright(self) -> None:
        self.ghost_combo = 0
        self._signal_reversal()
        if self.spec.fright_ticks > 0:
            self.fright_left = self.spec.fright_ticks
            for g in self.ghosts:
                if g.state != EYES and g.state != ENTERING:
                    g.frightened = True

    def _eat_ghost(self, g: Ghost) -> None:
        g.state = EYES
        g.frightened = False
        g.reverse = False
        pts = T.GHOST_POINTS[min(self.ghost_combo, 3)]
        self.ghost_combo += 1
        self._add_score(pts)
        self.eat_pause = GHOST_EAT_PAUSE
        self.eaten_ghost = g
        self.last_ghost_points = pts
        self.events.append("eat_ghost")

    def _release(self, g: Ghost) -> None:
        if g.state == HOUSE:
            g.state = LEAVING
            if g.id == CLYDE:
                self.elroy_suspended = False

    def _update_house(self) -> None:
        ghosts = self.ghosts
        if ghosts[BLINKY].state == HOUSE:
            ghosts[BLINKY].state = LEAVING
        preferred = None
        for g in ghosts[1:]:
            if g.state == HOUSE:
                preferred = g
                break
        self.release_timer += 1
        if self.release_timer >= self.release_limit:
            self.release_timer = 0
            if preferred is not None:
                self._release(preferred)
                return
        if preferred is not None and not self.global_counter_on \
                and preferred.dots >= self.dot_limits[preferred.id]:
            self._release(preferred)

    def _next_random(self) -> int:
        self.prng = (self.prng * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.prng >> 16) & 3

    def _choose(self, g: Ghost, tile: int, direction: int) -> int:
        """Decide which way ghost g will go at `tile` when arriving with `direction`."""
        if g.state == EYES:
            return choose_direction(tile, direction, HOUSE_TARGET[0], HOUSE_TARGET[1], False)
        if g.frightened:
            return random_direction(tile, direction, self._next_random())
        tx, ty = self.ghost_target(g)
        return choose_direction(tile, direction, tx, ty, True)

    def _move_ghost(self, g: Ghost) -> None:
        g.acc += self.ghost_rate(g)
        while g.acc >= 16:
            g.acc -= 16
            st = g.state
            if st == OUT or st == EYES:
                self._ghost_step(g)
            elif st == HOUSE:
                # pace up and down
                if g.dir == UP:
                    g.py -= 1
                    if g.py <= HOUSE_Y - 4:
                        g.dir = DOWN
                else:
                    g.py += 1
                    if g.py >= HOUSE_Y + 4:
                        g.dir = UP
            elif st == LEAVING:
                if g.px == HOUSE_X:
                    g.dir = UP
                    g.py -= 1
                    if g.py <= DOOR_Y:
                        g.py = DOOR_Y
                        g.state = OUT
                        g.tile = tile_at(g.px, g.py)
                        g.dir = g.turn = RIGHT if g.exit_right else LEFT
                        g.exit_right = False
                        g.reverse = False
                        g.planned = self._choose(g, NEXT[g.tile][g.dir], g.dir)
                        g.acc = 0
                elif g.py != HOUSE_Y:
                    g.dir = DOWN if g.py < HOUSE_Y else UP
                    g.py += 1 if g.py < HOUSE_Y else -1
                else:
                    g.dir = RIGHT if g.px < HOUSE_X else LEFT
                    g.px += 1 if g.px < HOUSE_X else -1
            else:                               # ENTERING (eyes going down into the house)
                home = GHOST_HOME_X[g.id]
                if g.py < HOUSE_Y:
                    g.dir = DOWN
                    g.py += 1
                elif g.px != home:
                    g.dir = RIGHT if g.px < home else LEFT
                    g.px += 1 if g.px < home else -1
                if g.py >= HOUSE_Y and g.px == home:
                    g.state = HOUSE
                    g.dir = UP
                    g.exit_right = False
                    g.acc = 0
                    if g.id == BLINKY:
                        g.state = LEAVING
                    break

    def _ghost_step(self, g: Ghost) -> None:
        d = g.dir
        px = g.px + DX[d]
        if px < -16:
            px += 256
        elif px >= 240:
            px -= 256
        g.px = px
        py = g.py = g.py + DY[d]
        t = ((py >> 3) << 5) + (px >> 3) + 2
        if t != g.tile:
            prev = g.tile
            g.tile = t
            if g.reverse:
                # obey a pending reversal on entering the next tile
                g.reverse = False
                g.dir = d ^ 2
                g.planned = self._choose(g, prev, g.dir)
            else:
                # look ahead: the earlier plan applies to this tile; plan the next one
                g.turn = g.planned
                g.planned = self._choose(g, NEXT[t][g.turn], g.turn)
        elif (px & 7) == CX and (py & 7) == CY:
            if not OPEN[NEXT[t][g.turn]]:
                g.turn = self._choose(g, t, d)
                g.planned = self._choose(g, NEXT[t][g.turn], g.turn)
            g.dir = g.turn
        if g.state == EYES and px == HOUSE_X and py == DOOR_Y:
            g.state = ENTERING
            g.dir = DOWN
