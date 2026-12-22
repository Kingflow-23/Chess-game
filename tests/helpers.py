"""Shared board fixtures for focused core tests."""

from src.board import Board
from src.board.pieces import King


def empty_board(white_king=(7, 4), black_king=(0, 4)):
    """
    Create a minimal legal-test fixture with kings and fresh castling rights.

    All other squares are empty, en-passant history is cleared, and king
    coordinates agree with their piece objects. Optional coordinates support
    focused king-safety and terminal-position scenarios.
    """
    board = Board()
    board.board = [[None for _ in range(8)] for _ in range(8)]
    board.white_king = white_king
    board.black_king = black_king
    board.board[white_king[0]][white_king[1]] = King(*white_king, "w")
    board.board[black_king[0]][black_king[1]] = King(*black_king, "b")
    board.king_moved = {"w": False, "b": False}
    board.rook_moved = {
        "w_kingside": False,
        "w_queenside": False,
        "b_kingside": False,
        "b_queenside": False,
    }
    board.last_move = None
    return board
