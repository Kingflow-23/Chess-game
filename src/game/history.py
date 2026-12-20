"""Typed shape for a played move saved by the game controller."""

from typing import Optional, Tuple, TypedDict, Union

from src.board.pieces import Piece

Position = Tuple[int, int]


class MoveRecord(TypedDict):
    """Information required to undo, redo, and display one completed move."""

    piece: Piece
    start: Position
    end: Position
    captured: Optional[Piece]
    en_passant: bool
    castling: Union[bool, str, None]
    king_moved: dict[str, bool]
    rook_moved: dict[str, bool]
    promotion: bool
    halfmove_clock: int
    pos_key: str
