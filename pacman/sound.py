"""Sound effects synthesized at start-up from simple oscillators (no sample files)."""
from __future__ import annotations

import math
from array import array

RATE = 22050


def _synth(duration: float, freq, volume: float = 0.35, wave: str = "square") -> bytes:
    """Render a mono 16-bit clip; `freq` maps time (0..1 of the clip) to Hz (0 = silence)."""
    n = int(duration * RATE)
    out = array("h", bytes(2 * n))
    phase = 0.0
    fade = max(1, int(0.004 * RATE))
    for i in range(n):
        f = freq(i / n)
        phase += f / RATE
        frac = phase % 1.0
        if f <= 0:
            s = 0.0
        elif wave == "square":
            s = 1.0 if frac < 0.5 else -1.0
        elif wave == "triangle":
            s = 4.0 * abs(frac - 0.5) - 1.0
        else:
            s = math.sin(2 * math.pi * frac)
        env = min(1.0, i / fade, (n - 1 - i) / fade)
        out[i] = int(32767 * volume * env * s)
    return out.tobytes()


def _steps(notes):
    """Frequency function that plays the given notes one after another."""
    return lambda t: notes[min(len(notes) - 1, int(t * len(notes)))]


def _clips() -> dict[str, bytes]:
    return {
        "waka_a": _synth(0.07, lambda t: 300 + 500 * t, 0.25, "triangle"),
        "waka_b": _synth(0.07, lambda t: 800 - 500 * t, 0.25, "triangle"),
        "energizer": _synth(0.25, lambda t: 200 + 400 * ((t * 4) % 1.0), 0.25),
        "eat_ghost": _synth(0.45, lambda t: 250 + 1400 * t * t, 0.3),
        "fruit": _synth(0.35, lambda t: 500 + 700 * abs(math.sin(t * math.pi * 2)), 0.3, "triangle"),
        "extra_life": _synth(0.9, _steps([880, 0, 880, 0, 880, 0, 1175, 0, 1175, 0]), 0.25),
        "death": _synth(1.4, lambda t: (900 - 750 * t) * (1 + 0.12 * math.sin(t * 60)), 0.3, "triangle"),
        "start": _synth(1.6, _steps([262, 330, 392, 523, 392, 330, 294, 370, 440, 587, 440, 370,
                                     330, 415, 494, 659]), 0.22),
        "siren": _synth(0.5, lambda t: 420 + 160 * math.sin(t * 2 * math.pi), 0.07, "sine"),
        "fright": _synth(0.25, lambda t: 180 + 260 * ((t * 2) % 1.0), 0.09),
    }


class Sound:
    """Plays the clips for game events; silently does nothing if audio is unavailable."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = False
        self.muted = False
        self._waka = 0
        self._loop_name = None
        if not enabled:
            return
        try:
            import pygame
            pygame.mixer.init(RATE, -16, 1, 512)
            self.sounds = {k: pygame.mixer.Sound(buffer=v) for k, v in _clips().items()}
            self.loop_channel = pygame.mixer.Channel(0)
            self.enabled = True
        except Exception:
            self.enabled = False

    def play(self, name: str) -> None:
        if self.enabled and not self.muted:
            self.sounds[name].play()

    def loop(self, name: str | None) -> None:
        """Keep a background loop running (None stops it)."""
        if not self.enabled:
            return
        if self.muted:
            name = None
        if name == self._loop_name:
            return
        self._loop_name = name
        if name is None:
            self.loop_channel.stop()
        else:
            self.loop_channel.play(self.sounds[name], loops=-1)

    def toggle_mute(self) -> None:
        self.muted = not self.muted
        if self.muted:
            self.loop(None)

    def handle(self, events: list[str]) -> None:
        for e in events:
            if e == "dot":
                self._waka ^= 1
                self.play("waka_a" if self._waka else "waka_b")
            elif e in ("energizer", "eat_ghost", "fruit", "extra_life", "death"):
                if e == "death":
                    self.loop(None)
                self.play(e)
