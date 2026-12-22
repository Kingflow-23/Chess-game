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
    """Create a minimal Study controller with an isolated, low-cost search worker."""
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
    """Check asynchronous Study analysis, stale-result rejection, and terminal review."""

    def test_analysis_is_asynchronous_and_returns_a_white_perspective_score(self):
        """Complete background analysis and expose its score from White's perspective."""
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
        """Discard completed analysis when the side to move changed during the search."""
        game = new_study_game()
        self.addCleanup(game.ai_executor.shutdown, wait=True)

        game.start_position_analysis()
        game.analysis_future.result(timeout=2)
        game.turn = "b"
        game.finish_position_analysis()

        self.assertIsNone(game.analysis_white_score)
        self.assertIsNone(game.analysis_best_move)

    def test_analysis_runs_to_configured_depth_without_restarting_same_position(self):
        """Finish one iterative search at configured depth without scheduling a restart."""
        game = new_study_game()
        self.addCleanup(game.ai_executor.shutdown, wait=True)
        game.board = empty_board((7, 7), (0, 0))
        game.ai_settings = AISettings(max_depth=2, time_limit=1.0)
        game.initialize_game_state()

        game.start_position_analysis()
        completed_search = game.analysis_future
        completed_search.result(timeout=3)
        game.finish_position_analysis()

        self.assertEqual(game.analysis_depth, 2)
        self.assertIsNone(game.analysis_future)
        self.assertEqual(game.analysis_position, game.board.position_key(game.turn))

    def test_search_iterations_are_published_to_study_state(self):
        """Publish intermediate completed-depth updates while the search is running."""
        game = new_study_game()
        self.addCleanup(game.ai_executor.shutdown, wait=True)
        game.board = empty_board((7, 7), (0, 0))
        game.ai_settings = AISettings(max_depth=2, time_limit=1.0)
        game.initialize_game_state()

        game.start_position_analysis()
        game.analysis_future.result(timeout=3)
        game.publish_analysis_progress()

        self.assertGreaterEqual(game.analysis_depth, 1)
        self.assertIsNotNone(game.analysis_white_score)
        game.finish_position_analysis()

    def test_checkmate_remains_open_for_study_and_analysis(self):
        """Keep a terminal checkmate position reviewable and return its terminal score."""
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
