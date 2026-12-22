import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from settings import HEIGHT, WIDTH
from src.board import Board
from src.board.pieces import King, Knight, Pawn, Rook
from src.game import Game
from src.players import AISettings, ComputerPlayer, SearchResult
from tests.helpers import empty_board


def new_game_for_board(board):
    """
    Create a minimal local-game controller around a supplied board.

    Skips the interactive menu and initializes move history, repetition counts,
    and other position state through the same controller helper used by a game.
    """
    game = Game.__new__(Game)
    game.screen = pygame.display.set_mode((WIDTH, HEIGHT))
    game.board = board
    game.turn = "w"
    game.game_mode = "pvp"
    game.computer_player = None
    game.flipped = False
    game.halfmove_clock = 0
    game.initialize_game_state()
    return game


class GameHistoryTests(unittest.TestCase):
    """Verify move history, mouse interaction, AI lifecycle, and per-player tuning."""

    def test_quiet_move_undo_redo_restores_halfmove_and_position_history(self):
        """Undo and redo a quiet move while restoring clocks and repetition keys."""
        game = new_game_for_board(Board())
        initial_key = game.get_position_key()
        game.selected_piece = game.board.board[7][6]

        game.perform_move(5, 5)
        moved_key = game.get_position_key()
        self.assertEqual(game.halfmove_clock, 1)

        game.undo_move()
        self.assertEqual(game.get_position_key(), initial_key)
        self.assertEqual(game.position_counts, {initial_key: 1})
        self.assertEqual(game.halfmove_clock, 0)

        game.advance_move()
        self.assertEqual(game.get_position_key(), moved_key)
        self.assertEqual(game.position_counts[moved_key], 1)
        self.assertEqual(game.halfmove_clock, 1)

    def test_castling_undo_redo_restores_king_rook_and_rights(self):
        """Restore king, rook, and castling flags exactly across undo and redo."""
        board = Board()
        board.board = [[None for _ in range(8)] for _ in range(8)]
        white_king = King(7, 4, "w")
        white_rook = Rook(7, 7, "w")
        black_king = King(0, 4, "b")
        board.board[7][4] = white_king
        board.board[7][7] = white_rook
        board.board[0][4] = black_king
        board.white_king = (7, 4)
        board.black_king = (0, 4)
        game = new_game_for_board(board)
        initial_key = game.get_position_key()
        game.selected_piece = white_king

        game.perform_move(7, 6)
        self.assertIs(game.board.board[7][5], white_rook)
        self.assertTrue(game.board.king_moved["w"])

        game.undo_move()
        self.assertEqual(game.get_position_key(), initial_key)
        self.assertIs(game.board.board[7][4], white_king)
        self.assertIs(game.board.board[7][7], white_rook)
        self.assertFalse(game.board.king_moved["w"])
        self.assertFalse(game.board.rook_moved["w_kingside"])

        game.advance_move()
        self.assertIs(game.board.board[7][6], white_king)
        self.assertIs(game.board.board[7][5], white_rook)
        self.assertTrue(game.board.king_moved["w"])
        self.assertTrue(game.board.rook_moved["w_kingside"])

    def test_completed_search_is_discarded_after_live_position_changes(self):
        """Reject a finished computer search whose live side-to-move is now stale."""

        class ImmediatePlayer:
            """Provide a deterministic completed result without running real search."""

            color = "w"

            def analyze(self, board):
                """Return a fixed legal-shaped result for the stale-result lifecycle test."""
                return SearchResult(((6, 4), (4, 4)), 0, 1, 1)

        game = Game.__new__(Game)
        game.ai_executor = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(game.ai_executor.shutdown, wait=True)
        game.ai_future = None
        game.ai_settings = AISettings(max_depth=1, time_limit=0.1)
        game.game_mode = "pvc"
        game.board = Board()
        game.turn = "w"
        game.computer_player = ImmediatePlayer()
        game.start_computer_search()
        game.ai_future.result(timeout=1)
        game.turn = "b"
        game.computer_move = lambda move: self.fail("stale AI move was applied")

        game.finish_computer_search()

        self.assertIsNone(game.ai_future)

    def test_mouse_clicks_select_then_move_a_piece(self):
        """Select a piece with one click and execute its legal move with another."""
        game = new_game_for_board(Board())
        piece = game.board.board[7][1]
        start = game.board.to_screen_coords(7, 1)
        destination = game.board.to_screen_coords(5, 2)

        game.handle_mouse_down(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                {"pos": (start[0] + 20, start[1] + 20), "button": 1},
            )
        )
        game.handle_mouse_up(
            pygame.event.Event(
                pygame.MOUSEBUTTONUP,
                {"pos": (start[0] + 20, start[1] + 20), "button": 1},
            )
        )
        self.assertIs(game.selected_piece, piece)
        self.assertFalse(game.dragging_piece)

        game.handle_mouse_down(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                {
                    "pos": (destination[0] + 20, destination[1] + 20),
                    "button": 1,
                },
            )
        )

        self.assertIs(game.board.board[5][2], piece)
        self.assertEqual(game.turn, "b")

    def test_computer_move_updates_the_same_history_as_a_human_move(self):
        """Record a computer response in ordinary move and repetition history."""
        game = new_game_for_board(Board())
        game.game_mode = "pvc"
        game.computer_player = type("Player", (), {"color": "b"})()
        game.ai_moved = False
        game.selected_piece = game.board.board[7][1]
        game.perform_move(5, 2)

        game.computer_move(((0, 6), (2, 5)))

        self.assertEqual(game.turn, "w")
        self.assertEqual(len(game.move_history), 2)
        self.assertIs(game.board.board[2][5], game.move_history[1]["piece"])
        self.assertTrue(game.ai_moved)
        self.assertEqual(game.position_counts[game.get_position_key()], 1)

    def test_computer_move_applies_the_selected_underpromotion(self):
        """Apply the search-selected knight promotion rather than defaulting to queen."""
        board = empty_board()
        board.board[1][0] = Pawn(1, 0, "w")
        game = new_game_for_board(board)
        game.game_mode = "pvc"
        game.computer_player = type("Player", (), {"color": "w"})()
        game.ai_moved = False

        game.computer_move(((1, 0), (0, 0)), "n")

        self.assertIsInstance(game.board.board[0][0], Knight)

    def test_right_click_marks_squares_and_dragged_arrows_left_click_clears(self):
        """Toggle square marks, draw a dragged arrow, and clear both on left click."""
        game = new_game_for_board(Board())
        first = game.board.to_screen_coords(7, 1)
        second = game.board.to_screen_coords(5, 2)
        first_pos = (first[0] + 20, first[1] + 20)
        second_pos = (second[0] + 20, second[1] + 20)

        game.handle_mouse_down(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": first_pos, "button": 3})
        )
        game.handle_mouse_up(
            pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": first_pos, "button": 3})
        )
        self.assertIn((7, 1), game.highlighted_squares)

        game.handle_mouse_down(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": first_pos, "button": 3})
        )
        game.handle_mouse_up(
            pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": second_pos, "button": 3})
        )
        self.assertIn(((7, 1), (5, 2)), game.manual_arrows)

        game.handle_mouse_down(
            pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": second_pos, "button": 1})
        )
        self.assertFalse(game.highlighted_squares)
        self.assertFalse(game.manual_arrows)

    def test_cvc_settings_are_adjusted_and_saved_per_computer(self):
        """Adjust only the selected CVC player's profile and save its color-specific file."""
        game = new_game_for_board(Board())
        game.game_mode = "cvc"
        game.cvc_settings = {"w": AISettings(), "b": AISettings()}
        game.selected_cvc_color = "w"
        game.settings_notice = ""

        with patch.object(AISettings, "save") as save_settings:
            game.adjust_ai_setting("max_depth", 1)

        self.assertEqual(game.cvc_settings["w"].max_depth, 6)
        self.assertEqual(game.cvc_settings["b"].max_depth, 5)
        self.assertEqual(
            save_settings.call_args.args[0],
            AISettings.config_path().with_name("ai_settings_white.json"),
        )

    def test_adjusted_search_limits_are_saved_and_used_by_the_next_search(self):
        """Persist tuning changes and supply the updated profile to the next search."""
        game = new_game_for_board(Board())
        game.ai_settings = AISettings()
        game.settings_notice = ""
        with patch.object(AISettings, "save") as save_settings:
            game.adjust_ai_setting("time_limit", 1)
            game.adjust_ai_setting("time_limit", 1)
            game.adjust_ai_setting("max_depth", 1)

        self.assertEqual(game.ai_settings.time_limit, 0.85)
        self.assertEqual(game.ai_settings.max_depth, 6)
        self.assertEqual(save_settings.call_count, 3)

        player = ComputerPlayer("w")
        game.game_mode = "pvc"
        game.computer_player = player
        game.ai_executor = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(game.ai_executor.shutdown, wait=True)
        game.ai_future = None
        with patch.object(
            player, "analyze", return_value=SearchResult(None, 0, 0, 0)
        ) as search:
            game.start_computer_search()
            game.ai_future.result(timeout=1)

        self.assertEqual(player.settings, game.ai_settings)
        search.assert_called_once()


if __name__ == "__main__":
    unittest.main()
