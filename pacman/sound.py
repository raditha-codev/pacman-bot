from array import array
from math import pi, sin

import pygame

from .game import GameEvent


_NOTES = {
    "waka": ((0.035, 335, 180), (0.035, 180, 455)),
    "energizer": ((0.08, 435, 100), (0.08, 100, 540)),
    "frightened": ((0.18, 105, 215), (0.18, 215, 105)),
    "ghost": ((0.1, 460, 970), (0.13, 970, 1530)),
    "fruit": ((0.08, 785, 1047), (0.12, 1319, 1568)),
    "death": ((0.13, 650, 460), (0.13, 680, 360), (0.25, 390, 100), (0.16, 160, 60)),
    "extra_life": ((0.09, 523, 523), (0.09, 659, 659), (0.09, 784, 784), (0.24, 1047, 1047)),
    "intro": tuple(
        (0.12 if index != 7 else 0.3, note, note)
        for index, note in enumerate((262, 330, 392, 523, 440, 392, 330, 523))
    ),
}
_EVENTS = {
    GameEvent.PELLET: "waka",
    GameEvent.ENERGIZER: "energizer",
    GameEvent.GHOST: "ghost",
    GameEvent.FRUIT: "fruit",
    GameEvent.DEATH: "death",
    GameEvent.EXTRA_LIFE: "extra_life",
}


def _synthesize(notes, frequency, channels, *, loop=False):
    samples = array("h")
    phase = 0.0
    for seconds, first, last in notes:
        count = round(seconds * frequency)
        for index in range(count):
            pitch = first + (last - first) * index / count
            phase = (phase + 2 * pi * pitch / frequency) % (2 * pi)
            envelope = min(1.0, index / (0.004 * frequency), (count - index) / (0.012 * frequency))
            amplitude = 4200 if loop else 9600
            value = int(amplitude * envelope * (sin(phase) + 0.24 * sin(3 * phase)))
            for _ in range(channels):
                samples.append(value)
    return samples.tobytes()


class SoundBank:
    def __init__(self, *, enabled=True):
        self.effects: dict[str, pygame.mixer.Sound] = {}
        self.siren = None
        self.siren_playing = False
        if not enabled:
            return
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            frequency, sample_format, channels = pygame.mixer.get_init()
            if sample_format != -16:
                return
            self.effects = {
                name: pygame.mixer.Sound(buffer=_synthesize(notes, frequency, channels, loop=name == "frightened"))
                for name, notes in _NOTES.items()
            }
            pygame.mixer.set_reserved(1)
            self.siren = pygame.mixer.Channel(0)
        except pygame.error:
            self.effects.clear()
            self.siren = None

    def play(self, name: str) -> None:
        if effect := self.effects.get(name):
            effect.play()

    def play_event(self, event: GameEvent) -> None:
        self.play(_EVENTS[event])

    def sync_frightened(self, active: bool) -> None:
        if self.siren is None or active == self.siren_playing:
            return
        if active:
            self.siren.play(self.effects["frightened"], loops=-1)
        else:
            self.siren.stop()
        self.siren_playing = active
