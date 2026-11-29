"""Procedural 16-bit PCM audio synthesizer for Pac-Man (zero external audio assets)."""

from __future__ import annotations

import array
import math

import pygame

SAMPLE_RATE = 22050


def _synth_sweep(
    duration: float,
    f_start: float,
    f_end: float,
    volume: float = 0.25,
    waveform: str = "square",
) -> bytes:
    """Synthesize a mono 16-bit signed PCM frequency sweep."""
    n_samples = max(1, int(SAMPLE_RATE * duration))
    buf = array.array("h")
    phase = 0.0
    two_pi = 2.0 * math.pi
    for i in range(n_samples):
        t = i / n_samples
        freq = f_start + (f_end - f_start) * t
        phase += two_pi * freq / SAMPLE_RATE
        env = min(1.0, (1.0 - t) * 4.0) * min(1.0, t * 40.0 + 0.1)
        if waveform == "square":
            val = 1.0 if math.sin(phase) >= 0.0 else -1.0
        elif waveform == "triangle":
            val = (2.0 / math.pi) * math.asin(math.sin(phase))
        else:
            val = math.sin(phase)
        buf.append(int(max(-32767, min(32767, val * volume * env * 32767))))
    return buf.tobytes()


def _synth_notes(notes: list[tuple[float, float]], volume: float = 0.22) -> bytes:
    """Synthesize a sequence of (freq_hz, duration_sec) square-wave notes."""
    chunks: list[bytes] = []
    for freq, dur in notes:
        if freq <= 0:
            chunks.append(b"\x00\x00" * max(1, int(SAMPLE_RATE * dur)))
        else:
            chunks.append(_synth_sweep(dur, freq, freq, volume=volume, waveform="square"))
    return b"".join(chunks)


class SoundManager:
    """Plays procedurally synthesized arcade sound effects; silent in headless mode."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled: bool = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._waka_toggle: bool = False

        if not enabled:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self._build_sounds()
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def _make(self, pcm: bytes) -> pygame.mixer.Sound:
        return pygame.mixer.Sound(buffer=pcm)

    def _build_sounds(self) -> None:
        self._sounds["waka1"] = self._make(_synth_sweep(0.075, 220, 440, 0.20, "triangle"))
        self._sounds["waka2"] = self._make(_synth_sweep(0.075, 440, 220, 0.20, "triangle"))
        self._sounds["eat_power"] = self._make(_synth_sweep(0.18, 300, 780, 0.25, "square"))
        self._sounds["eat_ghost"] = self._make(_synth_sweep(0.28, 350, 1400, 0.25, "square"))
        self._sounds["eat_fruit"] = self._make(
            _synth_notes([(523.25, 0.06), (659.25, 0.06), (783.99, 0.09)], 0.22)
        )
        self._sounds["death"] = self._make(
            _synth_sweep(0.35, 620, 310, 0.22, "triangle")
            + _synth_sweep(0.35, 380, 160, 0.22, "triangle")
            + _synth_sweep(0.25, 200, 90, 0.22, "triangle")
        )
        self._sounds["extra_life"] = self._make(
            _synth_notes(
                [(659.25, 0.07), (783.99, 0.07), (1046.5, 0.07), (1318.5, 0.14)], 0.22
            )
        )
        self._sounds["game_start"] = self._make(
            _synth_notes(
                [
                    (493.88, 0.10), (987.77, 0.10), (739.99, 0.10), (622.25, 0.10),
                    (987.77, 0.08), (739.99, 0.14), (622.25, 0.16),
                    (523.25, 0.10), (1046.5, 0.10), (783.99, 0.10), (659.25, 0.10),
                    (1046.5, 0.08), (783.99, 0.14), (659.25, 0.16),
                ],
                0.18,
            )
        )
        self._sounds["level_clear"] = self._make(
            _synth_notes(
                [(523.25, 0.08), (659.25, 0.08), (783.99, 0.08), (1046.5, 0.18)], 0.22
            )
        )

    def handle_events(self, events: list[str]) -> None:
        if not self.enabled:
            return
        for ev in events:
            if ev == "eat_pellet":
                key = "waka1" if self._waka_toggle else "waka2"
                self._waka_toggle = not self._waka_toggle
                snd = self._sounds.get(key)
                if snd:
                    snd.play()
            else:
                snd = self._sounds.get(ev)
                if snd:
                    snd.play()
