"""Typed shape for a played move saved by the game controller."""

from typing import TypedDict

from src.board.pieces import Piece

Position = tuple[int, int]


class MoveRecord(TypedDict):
    """Snapshot of move effects needed by history, rendering, and rule restoration.

    In addition to start/end and captured-piece information, the record keeps
    special-move flags, castling rights, the halfmove counter, and the resulting
    position key so undo/redo can restore the full game state.
    """

    piece: Piece
    start: Position
    end: Position
    captured: Piece | None
    en_passant: bool
    castling: bool | str | None
    king_moved: dict[str, bool]
    rook_moved: dict[str, bool]
    promotion: bool
    halfmove_clock: int
    pos_key: str
