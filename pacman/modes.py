from .constants import LevelRules, Mode


class ModeController:
    def __init__(self, rules: LevelRules):
        self.rules = rules
        self.index = 0
        self.remaining = rules.mode_schedule[0][1]
        self.frightened_remaining = 0

    @property
    def base_mode(self) -> Mode:
        return self.rules.mode_schedule[self.index][0]

    @property
    def mode(self) -> Mode:
        return Mode.FRIGHTENED if self.frightened_remaining else self.base_mode

    @property
    def flash_white(self) -> bool:
        flashes = self.rules.frightened_flashes
        if not flashes or not self.frightened_remaining:
            return False
        half_cycle = min(14, self.rules.frightened_ticks // (2 * flashes))
        remaining = self.frightened_remaining - 1
        return remaining < 2 * half_cycle * flashes and (remaining // half_cycle) % 2 == 1

    def frighten(self) -> None:
        self.frightened_remaining = self.rules.frightened_ticks

    def advance(self) -> bool:
        """Consume one live tick; return whether scatter/chase changed."""
        if self.frightened_remaining:
            self.frightened_remaining -= 1
            return False
        if self.remaining is None:
            return False
        self.remaining -= 1
        if self.remaining:
            return False
        self.index += 1
        self.remaining = self.rules.mode_schedule[self.index][1]
        return True
