"""Game state machine and rules. Pure logic: no pygame imports, runs headless at a fixed 60 Hz."""
import random
from dataclasses import dataclass, field

from . import tables
from .maze import (Maze, PACMAN_START, FRUIT_TILE, EYES_TARGET, TILE, opposite, wrap_tile)
from .actors import (PacMan, Ghost, FrightRNG, chase_target, choose_direction,
                     HOUSE, EXITING, ACTIVE, EYES, ENTERING)

ATTRACT, READY, PLAYING, GHOST_EATEN, DYING, LEVEL_CLEAR, GAME_OVER = (
    "attract", "ready", "playing", "ghost_eaten", "dying", "level_clear", "game_over")

READY_FIRST_FRAMES = 4 * 60
READY_FRAMES = 2 * 60
GHOST_EATEN_FRAMES = 60
DEATH_FREEZE_FRAMES = 60
DEATH_ANIM_FRAMES = 90
LEVEL_CLEAR_FRAMES = 60 + 4 * 30
GAME_OVER_FRAMES = 3 * 60
POPUP_FRAMES = 2 * 60
EYES_SPEED = 160   # % ; eyes move at ~2 px/frame
HOUSE_SPEED = 50   # % ; bobbing / leaving the house


@dataclass(frozen=True)
class GhostView:
    name: str
    x: int
    y: int
    tile: tuple
    dir: tuple
    state: str
    frightened: bool
    reverse_pending: bool


@dataclass(frozen=True)
class Observation:
    """Read-only snapshot of what a player can see (or know from the published tables)."""
    state: str
    level: int
    score: int
    lives: int
    frame: int
    pac_x: int
    pac_y: int
    pac_tile: tuple
    pac_dir: tuple
    ghosts: tuple
    dots: frozenset
    energizers: frozenset
    mode: str
    mode_frames_left: object
    fright_frames_left: int
    fruit: object
    elroy: int
    pac_pause: int = 0
    extra: dict = field(default_factory=dict)


class Game:
    def __init__(self, seed=0):
        self.seed = seed
        self.rng = random.Random(seed)
        self.maze = Maze()
        self.fright_rng = FrightRNG(seed)
        self.high_score = 0
        self.state = ATTRACT
        self.state_timer = 0
        self.paused = False
        self.events = []
        self.frame = 0
        self.score = 0
        self.lives = 0
        self.level = 1
        self.pac = PacMan(*PACMAN_START)
        self.ghosts = [Ghost(n) for n in ("blinky", "pinky", "inky", "clyde")]
        self.by_name = {g.name: g for g in self.ghosts}
        self.fruit = None
        self.popups = []
        self.levels_cleared = 0
        self.deaths = 0
        self.extra_life_given = False
        self._setup_level()

    # ------------------------------------------------------------------ setup
    def start_game(self):
        self.rng = random.Random(self.seed)
        self.score = 0
        self.lives = tables.START_LIVES
        self.level = 1
        self.extra_life_given = False
        self.frame = 0
        self.levels_cleared = 0
        self.deaths = 0
        self._setup_level()
        self.state = READY
        self.state_timer = READY_FIRST_FRAMES
        self.events.append("start")

    def _setup_level(self):
        self.maze.reset()
        self.dots_eaten = 0
        self.global_active = False
        self.global_counter = 0
        self.elroy_suspended = False
        for g in self.ghosts:
            g.dot_counter = 0
        self._reset_round()

    def _reset_round(self):
        want = self.pac.want if hasattr(self, "pac") else None
        self.pac = PacMan(*PACMAN_START)
        self.pac.want = want
        for g in self.ghosts:
            g.reset()
        self.mode_index = 0
        self.mode_timer = 0
        self.fright_timer = 0
        self.ghost_combo = 0
        self.no_dot_timer = 0
        self.fruit = None
        self.popups = []
        self.eaten_ghost = None
        self.fright_rng.reset()
        self.schedule = tables.mode_schedule(self.level)
        for g in self.ghosts:
            if g.state == ACTIVE:
                g.target = self.ghost_target(g)
                g.begin_maze(self)

    # ------------------------------------------------------------------ queries
    @property
    def mode(self):
        return "scatter" if self.mode_index % 2 == 0 else "chase"

    def elroy_level(self):
        if self.elroy_suspended:
            return 0
        d1, _, d2, _ = tables.elroy(self.level)
        left = self.maze.dots_left()
        if left <= d2:
            return 2
        if left <= d1:
            return 1
        return 0

    def ghost_target(self, g):
        if g.state in (EYES, ENTERING):
            return EYES_TARGET
        pac_tile = wrap_tile(*self.pac.tile)
        if self.mode == "scatter":
            if g.name == "blinky" and self.elroy_level() > 0:
                return pac_tile
            return g.scatter_target
        return chase_target(g.name, pac_tile, self.pac.dir, self.by_name["blinky"].tile, g.tile)

    def ghost_speed(self, g):
        if g.state in (EYES, ENTERING):
            return EYES_SPEED
        if g.state in (HOUSE, EXITING):
            return HOUSE_SPEED
        normal, fright, tunnel = tables.ghost_speed(self.level)
        if g.in_tunnel():
            return tunnel
        if g.frightened:
            return fright
        if g.name == "blinky":
            e = self.elroy_level()
            if e:
                _, s1, _, s2 = tables.elroy(self.level)
                return s1 if e == 1 else s2
        return normal

    def pac_speed(self):
        normal, fright = tables.pacman_speed(self.level)
        return fright if self.fright_timer > 0 else normal

    def flashing(self):
        _, flashes = tables.fright(self.level)
        return 0 < self.fright_timer <= flashes * tables.FLASH_FRAMES

    def mode_frames_left(self):
        period = self.schedule[self.mode_index]
        return None if period is None else period - self.mode_timer

    # ------------------------------------------------------------------ tick
    def tick(self, intent=None):
        """Advance one 1/60 s frame. `intent` is the joystick direction (or None)."""
        self.events = []
        if self.paused:
            return
        if intent is not None:
            self.pac.want = intent
        if self.state == ATTRACT:
            self.state_timer += 1
            return
        self.frame += 1
        if self.state == READY:
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.state = PLAYING
        elif self.state == PLAYING:
            self._tick_playing()
        elif self.state == GHOST_EATEN:
            for g in self.ghosts:
                if g.state in (EYES, ENTERING) and g is not self.eaten_ghost:
                    for _ in range(g.speed.steps(self.ghost_speed(g))):
                        g.step(self)
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.eaten_ghost = None
                self.state = PLAYING
        elif self.state == DYING:
            self.state_timer -= 1
            if self.state_timer == DEATH_ANIM_FRAMES:
                self.events.append("death")
            if self.state_timer <= 0:
                self.lives -= 1
                if self.lives <= 0:
                    self.state = GAME_OVER
                    self.state_timer = GAME_OVER_FRAMES
                    self.events.append("game_over")
                else:
                    self.global_active = True
                    self.global_counter = 0
                    self.elroy_suspended = True
                    self._reset_round()
                    self.state = READY
                    self.state_timer = READY_FRAMES
        elif self.state == LEVEL_CLEAR:
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.level += 1
                self.levels_cleared += 1
                self._setup_level()
                self.state = READY
                self.state_timer = READY_FRAMES
        elif self.state == GAME_OVER:
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.state = ATTRACT
                self.state_timer = 0
        self.popups = [(x, y, t, n - 1) for (x, y, t, n) in self.popups if n > 1]

    def _tick_playing(self):
        pac = self.pac
        if pac.pause > 0:
            pac.pause -= 1
        else:
            for _ in range(pac.speed.steps(self.pac_speed())):
                pac.step(self.maze)
                if self._eat(wrap_tile(*pac.tile)):
                    break
            if self.state != PLAYING:
                return
        if self.fruit and wrap_tile(*pac.tile) == FRUIT_TILE:
            pts = self.fruit["points"]
            self._add_score(pts)
            self.popups.append((self.fruit["x"], self.fruit["y"], str(pts), POPUP_FRAMES))
            self.fruit = None
            self.events.append("fruit")
        for g in self.ghosts:
            for _ in range(g.speed.steps(self.ghost_speed(g))):
                g.step(self)
        self._update_house()
        if self._collisions():
            return
        self._update_timers()

    def _eat(self, tile):
        m = self.maze
        if tile in m.dots:
            m.dots.discard(tile)
            self._add_score(tables.DOT_POINTS)
            self.pac.pause = tables.DOT_PAUSE
            self.events.append("dot")
        elif tile in m.energizers:
            m.energizers.discard(tile)
            self._add_score(tables.ENERGIZER_POINTS)
            self.pac.pause = tables.ENERGIZER_PAUSE
            self.events.append("energizer")
            self._energize()
        else:
            return False
        self.dots_eaten += 1
        self.no_dot_timer = 0
        if self.global_active:
            self.global_counter += 1
        else:
            pref = self._preferred_in_house()
            if pref is not None:
                pref.dot_counter += 1
        if self.dots_eaten in tables.FRUIT_DOTS:
            sym, pts = tables.fruit_for_level(self.level)
            x, y = FRUIT_TILE[0] * TILE + 7, FRUIT_TILE[1] * TILE + 3
            self.fruit = {"symbol": sym, "points": pts, "x": x, "y": y,
                          "timer": self.rng.randint(tables.FRUIT_MIN_FRAMES, tables.FRUIT_MAX_FRAMES)}
        if m.dots_left() == 0:
            self.state = LEVEL_CLEAR
            self.state_timer = LEVEL_CLEAR_FRAMES
            self.events.append("level_clear")
        return True

    def _energize(self):
        frames, _ = tables.fright(self.level)
        self.ghost_combo = 0
        for g in self.ghosts:
            if g.state in (EYES, ENTERING):
                continue
            if not g.frightened:
                if g.state == ACTIVE:
                    g.reverse_pending = True
                else:
                    g.exit_right = True
            if frames > 0:
                g.frightened = True
        if frames > 0:
            self.fright_timer = frames

    def _add_score(self, n):
        self.score += n
        if not self.extra_life_given and self.score >= tables.EXTRA_LIFE_SCORE:
            self.extra_life_given = True
            self.lives += 1
            self.events.append("extra_life")
        self.high_score = max(self.high_score, self.score)

    # ------------------------------------------------------------------ ghost house
    def _preferred_in_house(self):
        for name in ("pinky", "inky", "clyde"):
            g = self.by_name[name]
            if g.state == HOUSE:
                return g
        return None

    def _release(self, g):
        g.state = EXITING
        if g.name == "clyde":
            self.elroy_suspended = False

    def _update_house(self):
        self.no_dot_timer += 1
        blinky = self.by_name["blinky"]
        if blinky.state == HOUSE:
            self._release(blinky)
        if self.global_active:
            for name, n in tables.GLOBAL_DOT_RELEASE.items():
                g = self.by_name[name]
                if g.state == HOUSE and self.global_counter == n:
                    if name == "clyde":
                        self.global_active = False
                        self.global_counter = 0
                    else:
                        self._release(g)
        else:
            pref = self._preferred_in_house()
            if pref is not None and pref.dot_counter >= tables.dot_limits(self.level)[pref.name]:
                self._release(pref)
        if self.no_dot_timer >= tables.house_timer_limit(self.level):
            self.no_dot_timer = 0
            pref = self._preferred_in_house()
            if pref is not None:
                self._release(pref)

    def on_ghost_revived(self, g):
        self.events.append("revived")

    # ------------------------------------------------------------------ collisions / timers
    def _collisions(self):
        pt = wrap_tile(*self.pac.tile)
        for g in self.ghosts:
            if g.state == ACTIVE and wrap_tile(*g.tile) == pt:
                if g.frightened:
                    self._eat_ghost(g)
                else:
                    self.state = DYING
                    self.state_timer = DEATH_FREEZE_FRAMES + DEATH_ANIM_FRAMES
                    self.fruit = None
                    self.deaths += 1
                    self.events.append("caught")
                return True
        return False

    def _eat_ghost(self, g):
        self.ghost_combo = min(self.ghost_combo + 1, 4)
        pts = tables.GHOST_POINTS[self.ghost_combo - 1]
        self._add_score(pts)
        g.state = EYES
        g.frightened = False
        g.reverse_pending = False
        d = g.turn if g.turn is not None else g.dir
        nxt = wrap_tile(g.tile[0] + d[0], g.tile[1] + d[1])
        g.plan = choose_direction(self.maze, nxt, d, EYES_TARGET)
        self.eaten_ghost = g
        self.popups.append((g.x, g.y, str(pts), GHOST_EATEN_FRAMES))
        self.state = GHOST_EATEN
        self.state_timer = GHOST_EATEN_FRAMES
        self.events.append("eat_ghost")

    def _signal_reverse(self):
        for g in self.ghosts:
            if g.frightened or g.state in (EYES, ENTERING):
                continue
            if g.state == ACTIVE:
                g.reverse_pending = True
            else:
                g.exit_right = True

    def _update_timers(self):
        if self.fright_timer > 0:
            self.fright_timer -= 1
            if self.fright_timer == 0:
                for g in self.ghosts:
                    g.frightened = False
        else:
            period = self.schedule[self.mode_index]
            if period is not None:
                self.mode_timer += 1
                if self.mode_timer >= period:
                    self.mode_index += 1
                    self.mode_timer = 0
                    self._signal_reverse()
        if self.fruit:
            self.fruit["timer"] -= 1
            if self.fruit["timer"] <= 0:
                self.fruit = None

    # ------------------------------------------------------------------ observation
    def observe(self):
        return Observation(
            state=self.state, level=self.level, score=self.score, lives=self.lives,
            frame=self.frame, pac_x=self.pac.x, pac_y=self.pac.y,
            pac_tile=wrap_tile(*self.pac.tile), pac_dir=self.pac.dir,
            ghosts=tuple(GhostView(g.name, g.x, g.y, wrap_tile(*g.tile), g.dir, g.state,
                                   g.frightened, g.reverse_pending) for g in self.ghosts),
            dots=frozenset(self.maze.dots), energizers=frozenset(self.maze.energizers),
            mode=self.mode, mode_frames_left=self.mode_frames_left(),
            fright_frames_left=self.fright_timer,
            fruit=FRUIT_TILE if self.fruit else None,
            elroy=self.elroy_level(), pac_pause=self.pac.pause)
