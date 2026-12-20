import os
import unittest
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from src.board import Board
from src.board.pieces import Queen
from src.game import Game
from src.players import AISettings
from tests.helpers import empty_board


def new_study_game():
    game = Game.__new__(Game)
    game.board = Board()
    game.turn = "w"
    game.game_mode = "study"
    game.ai_settings = AISettings(max_depth=1, time_limit=0.2)
    game.ai_executor = ThreadPoolExecutor(max_workers=1)
    game.analysis_future = None
    game.initialize_game_state()
    return game


class StudyModeTests(unittest.TestCase):
    def test_analysis_is_asynchronous_and_returns_a_white_perspective_score(self):
        game = new_study_game()
        self.addCleanup(game.ai_executor.shutdown, wait=True)

        game.start_position_analysis()
        game.analysis_future.result(timeout=2)
        game.finish_position_analysis()

        self.assertIsNotNone(game.analysis_best_move)
        self.assertIsInstance(game.analysis_white_score, int)
        self.assertGreater(game.analysis_nodes, 0)
        self.assertEqual(game.board.position_key("w"), game.analysis_position)

    def test_analysis_of_a_stale_turn_is_discarded(self):
        game = new_study_game()
        self.addCleanup(game.ai_executor.shutdown, wait=True)

        game.start_position_analysis()
        game.analysis_future.result(timeout=2)
        game.turn = "b"
        game.finish_position_analysis()

        self.assertIsNone(game.analysis_white_score)
        self.assertIsNone(game.analysis_best_move)

    def test_checkmate_remains_open_for_study_and_analysis(self):
        game = new_study_game()
        self.addCleanup(game.ai_executor.shutdown, wait=True)
        game.board = empty_board((7, 7), (5, 5))
        game.board.board[6][6] = Queen(6, 6, "b")
        game.running = True
        game.initialize_game_state()

        game.check_game_status()

        self.assertTrue(game.running)
        self.assertEqual(game.study_notice, "Checkmate - Black wins")
        game.start_position_analysis()
        game.analysis_future.result(timeout=2)
        game.finish_position_analysis()
        self.assertIsNone(game.analysis_best_move)
        self.assertIsNotNone(game.analysis_white_score)


if __name__ == "__main__":
    unittest.main()
