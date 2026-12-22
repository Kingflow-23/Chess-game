import os
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from src.board import Board
from src.board.pieces import Pawn, Queen, Rook
from src.players import ComputerPlayer
from tests.helpers import empty_board


class ComputerPlayerTests(unittest.TestCase):
    """Exercise legal search, state restoration, evaluation, and analysis reporting."""

    def test_search_move_generation_includes_en_passant(self):
        """Include legal en-passant destinations in the computer's move generator."""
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
        """Restore board identity, piece coordinates, and position key after undo."""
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
        """Undo an en-passant search move by restoring the pawn on its actual square."""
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
        """Undo simulated castling without losing rook placement or castling rights."""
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

    def test_search_expands_all_promotion_choices_and_undoes_each(self):
        """Search all four promotion types and restore the pawn after each simulation."""
        board = empty_board()
        pawn = Pawn(1, 0, "w")
        board.board[1][0] = pawn
        player = ComputerPlayer("w")
        promotion = ((1, 0), (0, 0))

        moves = player._expand_promotions(board, [promotion])
        self.assertEqual(
            [move[2] for move in moves],
            ["q", "r", "b", "n"],
        )

        for _, _, choice in moves:
            move_info = player.make_move_light(board, *promotion, choice)
            self.assertEqual(board.board[0][0].piece_type, choice)
            player.undo_move_light(board, move_info)
            self.assertIs(board.board[1][0], pawn)
            self.assertIsNone(board.board[0][0])

    def test_search_chooses_rook_when_queen_promotion_stalemates(self):
        """Choose rook underpromotion when queen promotion would produce stalemate."""
        board = empty_board((4, 0), (2, 0))
        board.board[1][1] = Pawn(1, 1, "w")
        player = ComputerPlayer("w")

        result = player.analyze(board, max_depth=1, time_limit=1.0)

        self.assertEqual(result.move, ((1, 1), (0, 1)))
        self.assertEqual(result.promotion, "r")

    def test_analysis_returns_three_ranked_moves_and_a_main_line(self):
        """Return three score-ranked candidates and a legal best line without mutation."""
        board = Board()
        player = ComputerPlayer("w")
        before_key = board.position_key("w")

        result = player.analyze(
            board, max_depth=1, time_limit=1.0, include_variations=True
        )

        self.assertEqual(len(result.top_moves), 3)
        self.assertGreaterEqual(result.top_moves[0].score, result.top_moves[1].score)
        self.assertTrue(result.principal_variation)
        self.assertIn(result.move, player.get_all_moves(board, "w"))
        self.assertEqual(board.position_key("w"), before_key)

    def test_analysis_reports_each_completed_depth_to_its_progress_callback(self):
        """Publish only completed iterative-deepening results in increasing depth order."""
        board = empty_board((7, 7), (0, 0))
        progress = []
        player = ComputerPlayer("w")

        result = player.analyze(
            board,
            max_depth=2,
            time_limit=1.0,
            include_variations=True,
            on_progress=progress.append,
        )

        self.assertEqual([iteration.depth for iteration in progress], [1, 2])
        self.assertEqual(progress[-1], result)

    def test_ai_accepts_a_draw_when_losing_and_avoids_one_when_ahead(self):
        """Use a claimable 50-move draw when losing but preserve a winning position."""
        losing = empty_board((7, 4), (0, 0))
        losing.board[4][2] = Queen(4, 2, "b")
        losing_player = ComputerPlayer("w")
        losing_player.halfmove_clock = 99
        losing_result = losing_player.analyze(losing, max_depth=1, time_limit=1.0)

        winning = empty_board((7, 4), (0, 0))
        winning.board[4][2] = Queen(4, 2, "w")
        winning.board[6][0] = Pawn(6, 0, "w")
        winning_player = ComputerPlayer("w")
        winning_player.halfmove_clock = 99
        winning_result = winning_player.analyze(winning, max_depth=1, time_limit=1.0)

        self.assertEqual(losing_result.score, 0)
        self.assertEqual(winning_result.move[0], (6, 0))
        self.assertGreater(winning_result.score, 0)

    def test_search_treats_a_third_game_occurrence_as_a_draw(self):
        """Score the third occurrence of a position as a draw during recursive search."""
        board = Board()
        player = ComputerPlayer("w")
        start, end = player.get_all_moves(board, "w")[0]
        move_info = player.make_move_light(board, start, end)
        repeated_key = board.position_key("b")
        player.game_repetition_counts = {repeated_key: 2}

        score, move = player.negamax(board, 1, float("-inf"), float("inf"), "b")

        player.undo_move_light(board, move_info)
        self.assertEqual(score, 0)
        self.assertIsNone(move)

    def test_search_returns_a_legal_move_within_its_time_budget(self):
        """Return a legal move promptly and leave the caller's board unchanged."""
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
        """Expose score, completed depth, and node count while preserving position."""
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
        """Apply the rook file bonus based on pawns anywhere on its own file."""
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
        """Reward a passed pawn more as its promotion distance decreases."""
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
        """Avoid storing a fail-low alpha-beta bound as an exact transposition score."""
        board = Board()
        player = ComputerPlayer("w")
        key = board.position_key("w")

        with patch.object(player, "quiescence", return_value=0):
            player.negamax(board, 1, 1_000_000, 1_000_001, "w")

        self.assertNotIn(key, player.transposition_table)


if __name__ == "__main__":
    unittest.main()
