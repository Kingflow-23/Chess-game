import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from settings import BOARD_OFFSET_X, BOARD_OFFSET_Y, PANEL_X, SQUARE_SIZE
from src.board import Board
from src.board.pieces import Pawn, Rook
from tests.helpers import empty_board


class BoardRuleTests(unittest.TestCase):
    """Verify board move legality, special rules, and display-coordinate helpers."""

    def test_initial_position_has_twenty_legal_moves(self):
        """Check the standard setup exposes twenty White moves and remains active."""
        board = Board()

        legal_moves = [
            destination
            for row in board.board
            for piece in row
            if piece and piece.color == "w"
            for destination in piece.valid_moves(board, board.last_move)
        ]

        self.assertEqual(len(legal_moves), 20)
        self.assertEqual(board.get_game_status("w"), "active")

    def test_en_passant_is_a_legal_capture(self):
        """Allow en passant only after an adjacent opposing pawn's double step."""
        board = empty_board()
        white_pawn = Pawn(3, 4, "w")
        black_pawn = Pawn(3, 5, "b")
        board.board[3][4] = white_pawn
        board.board[3][5] = black_pawn
        board.last_move = (black_pawn, (1, 5), (3, 5))

        self.assertIn((2, 5), white_pawn.valid_moves(board, board.last_move))

    def test_en_passant_cannot_expose_the_king_to_a_rook(self):
        """Reject en passant when removing both pawns opens a rook attack on the king."""
        board = empty_board(white_king=(3, 0))
        white_pawn = Pawn(3, 4, "w")
        black_pawn = Pawn(3, 5, "b")
        board.board[3][4] = white_pawn
        board.board[3][5] = black_pawn
        board.board[3][7] = Rook(3, 7, "b")
        board.last_move = (black_pawn, (1, 5), (3, 5))

        self.assertNotIn((2, 5), white_pawn.valid_moves(board, board.last_move))

    def test_castling_requires_a_friendly_rook(self):
        """Deny castling when the home corner contains an opponent's rook."""
        board = empty_board()
        board.board[7][7] = Rook(7, 7, "b")

        self.assertFalse(board.can_castle("w")["kingside"])

    def test_pawn_check_uses_the_attacking_pawn_direction(self):
        """Do not report pawns behind a king as attackers."""
        board = empty_board(white_king=(4, 4), black_king=(0, 4))
        board.board[5][3] = Pawn(5, 3, "b")
        board.board[3][3] = Pawn(3, 3, "b")

        self.assertTrue(board.is_check("w"))

        board.board[3][3] = None
        board.board[5][3] = Pawn(5, 3, "b")
        self.assertFalse(board.is_check("w"))

    def test_capturing_a_home_rook_removes_its_castling_right(self):
        """Revoke both affected castling rights when a home rook is captured."""
        board = empty_board()
        white_rook = Rook(7, 0, "w")
        black_rook = Rook(0, 7, "b")
        board.board[7][0] = white_rook
        board.board[0][7] = black_rook

        board.move_piece(white_rook, (7, 0), (0, 7))

        self.assertTrue(board.rook_moved["b_kingside"])
        self.assertTrue(board.rook_moved["w_queenside"])

    def test_clone_keeps_the_en_passant_pawn_on_the_cloned_board(self):
        """Ensure cloned last-move references target the clone and preserve en passant."""
        board = empty_board()
        white_pawn = Pawn(3, 4, "w")
        black_pawn = Pawn(3, 5, "b")
        board.board[3][4] = white_pawn
        board.board[3][5] = black_pawn
        board.last_move = (black_pawn, (1, 5), (3, 5))

        clone = board.clone()

        self.assertIs(clone.last_move[0], clone.board[3][5])
        self.assertIn(
            (2, 5),
            clone.board[3][4].valid_moves(clone, clone.last_move),
        )

    def test_fullscreen_board_coordinates_round_trip_in_both_orientations(self):
        """Round-trip every square through display coordinates for both rotations."""
        board = Board()
        for flipped in (False, True):
            for row in range(8):
                for col in range(8):
                    x, y = board.to_screen_coords(row, col, flipped)
                    self.assertEqual(
                        board.from_screen_coords(
                            x + SQUARE_SIZE // 2,
                            y + SQUARE_SIZE // 2,
                            flipped,
                        ),
                        (row, col),
                    )

        panel_square = board.from_screen_coords(
            PANEL_X + 1, BOARD_OFFSET_Y + SQUARE_SIZE // 2, False
        )
        self.assertFalse(0 <= panel_square[0] < 8 and 0 <= panel_square[1] < 8)
        self.assertGreaterEqual(BOARD_OFFSET_X, 0)

    def test_missing_last_move_does_not_draw_yellow_outside_the_board(self):
        """Ignore invalid historical coordinates rather than painting outside the board."""
        board = Board()
        screen = pygame.Surface((1280, 900))
        screen.fill((17, 23, 31))
        before = pygame.image.tostring(screen, "RGB")

        board.highlight_last_move(
            screen,
            ((-1, -1), (-1, -1)),
            was_there_enemy=False,
        )

        self.assertEqual(pygame.image.tostring(screen, "RGB"), before)

    def test_valid_last_move_is_still_highlighted(self):
        """Confirm a valid move's origin square receives the last-move highlight."""
        board = Board()
        screen = pygame.Surface((1280, 900))
        start = (6, 4)
        end = (4, 4)
        board.highlight_last_move(screen, (start, end), was_there_enemy=False)

        x, y = board.to_screen_coords(*start)
        self.assertEqual(screen.get_at((x, y))[:3], (255, 255, 0))


if __name__ == "__main__":
    unittest.main()
