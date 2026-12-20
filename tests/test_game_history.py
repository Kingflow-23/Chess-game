import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from settings import HEIGHT, WIDTH
from src.board import Board
from src.board.pieces import King, Rook
from src.game import Game
from src.players import AISettings, ComputerPlayer


def new_game_for_board(board):
    """Build only the controller state needed to test moves without opening menus."""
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
    def test_quiet_move_undo_redo_restores_halfmove_and_position_history(self):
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
        class ImmediatePlayer:
            color = "w"

            def get_best_move(self, board):
                return ((6, 4), (4, 4))

        game = Game.__new__(Game)
        game.ai_executor = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(game.ai_executor.shutdown, wait=True)
        game.ai_future = None
        game.ai_settings = AISettings(max_depth=1, time_limit=0.1)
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

    def test_adjusted_search_limits_are_saved_and_used_by_the_next_search(self):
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
        with patch.object(player, "get_best_move", return_value=None) as search:
            game.start_computer_search()
            game.ai_future.result(timeout=1)

        self.assertEqual(player.settings, game.ai_settings)
        search.assert_called_once()


if __name__ == "__main__":
    unittest.main()
