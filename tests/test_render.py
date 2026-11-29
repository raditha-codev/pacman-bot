import pygame

from pacman.constants import SCREEN_HEIGHT, SCREEN_WIDTH, Direction
from pacman.game import READY_TICKS, Game, GameEvent
from pacman.render import BLACK, BLUE, YELLOW, Renderer
from pacman.sound import SoundBank


def test_render_title_and_game_frames_headless(monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.display.init()
    try:
        window = pygame.display.set_mode((SCREEN_WIDTH * 3, SCREEN_HEIGHT * 3))
        renderer = Renderer()
        frame = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        renderer.title(frame)
        assert any(tuple(frame.get_at((x, 40)))[:3] == YELLOW for x in range(224))
        game = Game()
        for _ in range(READY_TICKS + 5):
            phase = game.phase
            game.step(Direction.LEFT)
            if game.phase is not phase or game.ticks in (1, 125):
                renderer.draw(frame, game)
                pygame.transform.scale(frame, window.get_size(), window)
                pygame.display.flip()
        assert tuple(frame.get_at((20, 25)))[:3] == BLUE
        assert tuple(frame.get_at((20, 27)))[:3] == BLACK
        game.pacman.position = (16, 52)
        game.step()
        renderer.draw(frame, game, paused=True, bot=True)
        assert any(ghost.frightened for ghost in game.ghosts.values())
    finally:
        pygame.display.quit()


def test_sound_bank_is_silent_when_mixer_is_unavailable(monkeypatch):
    def unavailable(**kwargs):
        raise pygame.error("mixer unavailable")

    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    monkeypatch.setattr(pygame.mixer, "init", unavailable)
    sound = SoundBank()
    assert not sound.effects
    sound.play("intro")
    sound.play_event(GameEvent.PELLET)
    sound.sync_frightened(True)
