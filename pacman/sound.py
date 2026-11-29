"""Synthesised sound effects (no samples): simple square/sine waves built at startup."""
import math
from array import array

RATE = 22050


def _tone(freqs, dur, vol=0.25, wave="square"):
    """freqs: callable t->Hz or constant. Returns signed 16-bit mono samples."""
    n = int(RATE * dur)
    out = array("h")
    phase = 0.0
    for i in range(n):
        t = i / RATE
        f = freqs(t) if callable(freqs) else freqs
        phase += f / RATE
        if wave == "square":
            v = 1.0 if (phase % 1.0) < 0.5 else -1.0
        elif wave == "tri":
            p = phase % 1.0
            v = 4 * p - 1 if p < 0.5 else 3 - 4 * p
        else:
            v = math.sin(2 * math.pi * phase)
        env = min(1.0, (n - i) / (RATE * 0.01))
        out.append(int(v * vol * env * 32767))
    return out


def _seq(notes, wave="square", vol=0.2):
    out = array("h")
    for f, d in notes:
        out.extend(_tone(f, d, vol, wave) if f else array("h", [0] * int(RATE * d)))
    return out


def build_samples():
    sweep = lambda a, b, d: (lambda t: a + (b - a) * min(1.0, t / d))
    jingle = [(494, .12), (988, .12), (740, .12), (622, .12), (988, .06), (740, .18), (0, .06),
              (523, .12), (1047, .12), (784, .12), (659, .12), (1047, .06), (784, .18), (0, .06),
              (494, .12), (988, .12), (740, .12), (622, .12), (988, .06), (740, .18),
              (622, .08), (659, .08), (698, .08), (740, .08), (784, .08), (830, .08), (880, .08), (988, .2)]
    return {
        "dot": _tone(sweep(300, 600, 0.07), 0.07, 0.18, "tri"),
        "dot2": _tone(sweep(600, 300, 0.07), 0.07, 0.18, "tri"),
        "energizer": _tone(sweep(200, 800, 0.15), 0.15, 0.2, "square"),
        "eat_ghost": _tone(sweep(200, 1600, 0.5), 0.5, 0.2, "tri"),
        "fruit": _tone(sweep(400, 1200, 0.2), 0.2, 0.2, "sine"),
        "extra_life": _seq([(1200, .08), (0, .04)] * 6, "square", 0.15),
        "death": _seq([(lambda t, k=k: 900 - 600 * t / 0.12 - 40 * k, 0.12) for k in range(10)]
                      + [(lambda t: 300 - 200 * t / 0.3, 0.3)], "tri", 0.2),
        "start": _seq(jingle, "square", 0.12),
        "siren": _tone(lambda t: 450 + 150 * math.sin(2 * math.pi * t / 0.4), 0.4, 0.06, "sine"),
        "fright": _tone(lambda t: 250 + 120 * ((t * 8) % 1.0), 0.5, 0.08, "square"),
    }


class Sound:
    def __init__(self, enabled=True):
        self.enabled = False
        self.sounds = {}
        self.toggle = False
        if not enabled:
            return
        try:
            import pygame
            pygame.mixer.init(RATE, -16, 1, 512)
            for k, v in build_samples().items():
                self.sounds[k] = pygame.mixer.Sound(buffer=v.tobytes())
            self.loop_ch = pygame.mixer.Channel(0)
            self.dot_ch = pygame.mixer.Channel(1)
            self.loop_name = None
            self.enabled = True
        except Exception:
            self.enabled = False

    def update(self, game):
        if not self.enabled:
            return
        from . import game as G
        for e in game.events:
            if e == "dot":
                self.toggle = not self.toggle
                if not self.dot_ch.get_busy():
                    self.dot_ch.play(self.sounds["dot" if self.toggle else "dot2"])
            elif e in self.sounds:
                self.sounds[e].play()
            elif e == "caught":
                self.loop_ch.stop()
        want = None
        if game.state == G.PLAYING:
            want = "fright" if game.fright_timer > 0 else "siren"
        if want != self.loop_name:
            self.loop_name = want
            if want:
                self.loop_ch.play(self.sounds[want], loops=-1)
            else:
                self.loop_ch.stop()
