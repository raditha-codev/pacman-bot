"""Procedurally synthesised sound effects.  No ROM audio is used."""
from __future__ import annotations

import math
import struct


def _pcm(freq, dur, vol=0.3, shape="square", sweep=0.0):
    """Return 16-bit mono PCM bytes for a short tone."""
    n = int(44100 * dur)
    out = bytearray()
    for i in range(n):
        t = i / 44100.0
        f = freq + sweep * t
        if shape == "square":
            v = 1.0 if math.sin(2 * math.pi * f * t) >= 0 else -1.0
        else:
            v = math.sin(2 * math.pi * f * t)
        env = min(1.0, i / (0.005 * 44100), (n - i) / (0.01 * 44100))
        sample = int(max(-1.0, min(1.0, v * env * vol)) * 32767)
        out += struct.pack("<h", sample)
    return bytes(out)


class Audio:
    def __init__(self):
        self.enabled = False
        self._sounds = {}
        try:
            import pygame
            pygame.mixer.init(44100, -16, 1, 512)
            self._build()
            self.enabled = True
        except Exception:
            self.enabled = False

    def _build(self):
        import pygame
        # wakka: alternating short blips
        self._sounds["wakka1"] = pygame.mixer.Sound(buffer=_pcm(480, 0.06, 0.25, "square"))
        self._sounds["wakka2"] = pygame.mixer.Sound(buffer=_pcm(620, 0.06, 0.25, "square"))
        self._sounds["energizer"] = pygame.mixer.Sound(buffer=_pcm(180, 0.5, 0.3, "sine", sweep=600))
        self._sounds["ghost"] = pygame.mixer.Sound(buffer=_pcm(220, 0.3, 0.3, "sine", sweep=1200))
        self._sounds["death"] = pygame.mixer.Sound(buffer=_pcm(500, 1.2, 0.3, "sine", sweep=-450))
        self._sounds["fruit"] = pygame.mixer.Sound(buffer=_pcm(880, 0.12, 0.25, "sine"))
        self._sounds["extra"] = pygame.mixer.Sound(buffer=_pcm(660, 0.4, 0.25, "sine", sweep=400))
        self._wakka_toggle = False

    def wakka(self):
        if not self.enabled:
            return
        self._wakka_toggle = not self._wakka_toggle
        self._sounds["wakka1" if self._wakka_toggle else "wakka2"].play()

    def play(self, name):
        if self.enabled and name in self._sounds:
            self._sounds[name].play()
