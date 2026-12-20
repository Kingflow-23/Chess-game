import pygame

from src.game import Game

if __name__ == "__main__":
    game = Game()
    try:
        game.run(game.game_mode)
    finally:
        game.shutdown()
        pygame.quit()
