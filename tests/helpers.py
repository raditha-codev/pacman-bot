from pacman.game import Game, Phase


def playing_game(*args, **kwargs):
    game = Game(*args, **kwargs)
    while game.phase is Phase.READY:
        game.step()
    return game
