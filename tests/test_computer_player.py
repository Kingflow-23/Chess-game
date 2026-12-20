import os
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from src.board import Board
from src.board.pieces import Pawn, Rook
from src.players import ComputerPlayer
from tests.helpers import empty_board


class ComputerPlayerTests(unittest.TestCase):
    def test_search_move_generation_includes_en_passant(self):
        board = empty_board()
        white_pawn = Pawn(3, 4, "w")
        black_pawn = Pawn(3, 5, "b")
        board.board[3][4] = white_pawn
        board.board[3][5] = black_pawn
        board.last_move = (black_pawn, (1, 5), (3, 5))

        self.assertIn(
            ((3, 4), (2, 5)),
            ComputerPlayer("w").get_all_moves(board, "w"),
        )

    def test_search_make_and_undo_restores_complete_position_state(self):
        board = Board()
        player = ComputerPlayer("w")
        before_key = board.position_key("w")
        pawn = board.board[6][4]

        move_info = player.make_move_light(board, (6, 4), (4, 4))
        player.undo_move_light(board, move_info)

        self.assertEqual(board.position_key("w"), before_key)
        self.assertIs(board.board[6][4], pawn)
        self.assertEqual((pawn.row, pawn.col), (6, 4))
        self.assertIsNone(board.last_move)

    def test_search_en_passant_make_and_undo_restores_the_captured_pawn(self):
        board = empty_board()
        white_pawn = Pawn(3, 4, "w")
        black_pawn = Pawn(3, 5, "b")
        board.board[3][4] = white_pawn
        board.board[3][5] = black_pawn
        board.last_move = (black_pawn, (1, 5), (3, 5))
        before_key = board.position_key("w")
        player = ComputerPlayer("w")

        move_info = player.make_move_light(board, (3, 4), (2, 5))
        player.undo_move_light(board, move_info)

        self.assertEqual(board.position_key("w"), before_key)
        self.assertIs(board.board[3][4], white_pawn)
        self.assertIs(board.board[3][5], black_pawn)

    def test_search_castling_make_and_undo_restores_rights_and_rook(self):
        board = empty_board()
        white_king = board.board[7][4]
        white_rook = Rook(7, 7, "w")
        board.board[7][7] = white_rook
        before_key = board.position_key("w")
        player = ComputerPlayer("w")

        move_info = player.make_move_light(board, (7, 4), (7, 6))
        player.undo_move_light(board, move_info)

        self.assertEqual(board.position_key("w"), before_key)
        self.assertIs(board.board[7][4], white_king)
        self.assertIs(board.board[7][7], white_rook)
        self.assertFalse(board.king_moved["w"])
        self.assertFalse(board.rook_moved["w_kingside"])

    def test_search_returns_a_legal_move_within_its_time_budget(self):
        board = Board()
        player = ComputerPlayer("w")
        before_key = board.position_key("w")
        started = time.monotonic()

        move = player.get_best_move(board, max_depth=5, time_limit=0.1)

        elapsed = time.monotonic() - started
        self.assertIn(move, player.get_all_moves(board, "w"))
        self.assertEqual(board.position_key("w"), before_key)
        self.assertLess(elapsed, 1.0)

    def test_analysis_returns_score_depth_and_nodes_without_changing_the_board(self):
        board = Board()
        player = ComputerPlayer("w")
        before_key = board.position_key("w")

        result = player.analyze(board, max_depth=1, time_limit=0.5)

        self.assertIn(result.move, player.get_all_moves(board, "w"))
        self.assertIsInstance(result.score, int)
        self.assertEqual(result.depth, 1)
        self.assertGreater(result.nodes, 0)
        self.assertEqual(board.position_key("w"), before_key)

    def test_rook_file_bonus_uses_pawns_anywhere_on_the_file(self):
        open_file = empty_board((7, 0), (0, 7))
        semi_open_file = empty_board((7, 0), (0, 7))
        open_file.board[4][3] = Rook(4, 3, "w")
        semi_open_file.board[4][3] = Rook(4, 3, "w")
        open_file.board[5][4] = Pawn(5, 4, "b")
        semi_open_file.board[5][3] = Pawn(5, 3, "b")
        player = ComputerPlayer("w")

        open_score = player.evaluate_board(open_file)
        semi_open_score = player.evaluate_board(semi_open_file)

        self.assertEqual(open_score - semi_open_score, 10)

    def test_passed_pawn_bonus_increases_as_the_pawn_advances(self):
        early = empty_board((7, 0), (0, 7))
        advanced = empty_board((7, 0), (0, 7))
        early.board[5][3] = Pawn(5, 3, "w")
        advanced.board[2][3] = Pawn(2, 3, "w")
        player = ComputerPlayer("w")

        self.assertGreater(
            player.evaluate_board(advanced),
            player.evaluate_board(early),
        )

    def test_fail_low_search_result_is_not_cached_as_an_exact_score(self):
        board = Board()
        player = ComputerPlayer("w")
        key = board.position_key("w")

        with patch.object(player, "quiescence", return_value=0):
            player.negamax(board, 1, 1_000_000, 1_000_001, "w")

        self.assertNotIn(key, player.transposition_table)


if __name__ == "__main__":
    unittest.main()
