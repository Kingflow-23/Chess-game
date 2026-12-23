import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from src.board import Board
from src.board.pieces import (
    Bishop,
    King,
    Knight,
    Pawn,
    Queen,
    Rook,
)  # import all piece classes used
from src.players.settings import AISettings

Square = tuple[int, int]
Move = tuple[Square, Square]
SearchMove = tuple[Square, Square, str | None]


@dataclass(frozen=True)
class SearchLine:
    """One ranked root candidate and the search's best continuation after it.

    ``score`` is measured from the analyzing computer's perspective.
    ``promotion`` distinguishes underpromotion choices that share the same
    origin/destination, and ``principal_variation`` holds the line reconstructed
    from completed transposition-table entries.
    """

    move: Move
    score: int
    promotion: str | None = None
    principal_variation: tuple[SearchMove, ...] = ()


@dataclass(frozen=True)
class SearchResult:
    """Snapshot of the strongest fully completed iterative-deepening search.

    Scores are from the analyzing side's perspective. ``move`` and
    ``promotion`` are absent when no legal move exists; ``top_moves`` and the
    principal variation are populated when variation analysis was requested.
    Depth and node count describe completed work rather than an interrupted
    partial iteration.
    """

    move: Move | None
    score: int
    depth: int
    nodes: int
    promotion: str | None = None
    top_moves: tuple[SearchLine, ...] = ()
    principal_variation: tuple[SearchMove, ...] = ()


class _SearchTimeout(Exception):
    """Internal control-flow signal raised when the configured search expires.

    Iterative deepening catches this signal and returns its last completed
    result, preventing a partially searched iteration from replacing a valid
    move.
    """


class ComputerPlayer:
    """
    Computer chess player using Negamax (Negamax = Minimax in zero-sum symmetric form)
    with alpha-beta pruning, quiescence search, iterative deepening, transposition table,
    PST-based evaluation and light-weight make/undo for the search.

    Search is capped by both a maximum depth and a time budget; all chess rules and
    positional evaluation in this class are implemented directly in this project.
    """

    # scoring constants
    MATE_SCORE = 100000
    MAX_QUIESCENCE_DEPTH = 8
    PROMOTION_TYPES = ("q", "r", "b", "n")

    # --- Class-level PSTs to avoid rebuilding each evaluation ---
    piece_values: ClassVar[dict[str, int]] = {
        "p": 100,
        "n": 320,
        "b": 330,
        "r": 500,
        "q": 900,
        "k": 20000,
    }

    # Piece-square tables
    pawn_table: ClassVar[list[list[int]]] = [
        [0, 0, 0, 0, 0, 0, 0, 0],
        [50, 50, 50, 50, 50, 50, 50, 50],
        [10, 10, 20, 30, 30, 20, 10, 10],
        [5, 5, 10, 25, 25, 10, 5, 5],
        [0, 0, 0, 20, 20, 0, 0, 0],
        [5, -5, -10, 0, 0, -10, -5, 5],
        [5, 10, 10, -20, -20, 10, 10, 5],
        [0, 0, 0, 0, 0, 0, 0, 0],
    ]

    knight_table: ClassVar[list[list[int]]] = [
        [-50, -40, -30, -30, -30, -30, -40, -50],
        [-40, -20, 0, 0, 0, 0, -20, -40],
        [-30, 0, 10, 15, 15, 10, 0, -30],
        [-30, 5, 15, 20, 20, 15, 5, -30],
        [-30, 0, 15, 20, 20, 15, 0, -30],
        [-30, 5, 10, 15, 15, 10, 5, -30],
        [-40, -20, 0, 5, 5, 0, -20, -40],
        [-50, -40, -30, -30, -30, -30, -40, -50],
    ]

    bishop_table: ClassVar[list[list[int]]] = [
        [-20, -10, -10, -10, -10, -10, -10, -20],
        [-10, 5, 0, 0, 0, 0, 5, -10],
        [-10, 10, 10, 10, 10, 10, 10, -10],
        [-10, 0, 10, 10, 10, 10, 0, -10],
        [-10, 5, 5, 10, 10, 5, 5, -10],
        [-10, 0, 5, 10, 10, 5, 0, -10],
        [-10, 0, 0, 0, 0, 0, 0, -10],
        [-20, -10, -10, -10, -10, -10, -10, -20],
    ]

    rook_table: ClassVar[list[list[int]]] = [
        [0, 0, 0, 5, 5, 0, 0, 0],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [-5, 0, 0, 0, 0, 0, 0, -5],
        [5, 10, 10, 10, 10, 10, 10, 5],
        [0, 0, 0, 0, 0, 0, 0, 0],
    ]

    queen_table: ClassVar[list[list[int]]] = [
        [-20, -10, -10, -5, -5, -10, -10, -20],
        [-10, 0, 5, 0, 0, 0, 0, -10],
        [-10, 5, 5, 5, 5, 5, 0, -10],
        [0, 0, 5, 5, 5, 5, 0, -5],
        [-5, 0, 5, 5, 5, 5, 0, -5],
        [-10, 0, 5, 5, 5, 5, 0, -10],
        [-10, 0, 0, 0, 0, 0, 0, -10],
        [-20, -10, -10, -5, -5, -10, -10, -20],
    ]

    king_midgame_table: ClassVar[list[list[int]]] = [
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-30, -40, -40, -50, -50, -40, -40, -30],
        [-20, -30, -30, -40, -40, -30, -30, -20],
        [-10, -20, -20, -20, -20, -20, -20, -10],
        [20, 20, 0, 0, 0, 0, 20, 20],
        [20, 30, 10, 0, 0, 10, 30, 20],
    ]

    king_endgame_table: ClassVar[list[list[int]]] = [
        [-50, -40, -30, -20, -20, -30, -40, -50],
        [-40, -20, -10, 0, 0, -10, -20, -40],
        [-30, -10, 20, 30, 30, 20, -10, -30],
        [-20, 0, 30, 40, 40, 30, 0, -20],
        [-20, 0, 30, 40, 40, 30, 0, -20],
        [-30, -10, 20, 30, 30, 20, -10, -30],
        [-40, -20, -10, 0, 0, -10, -20, -40],
        [-50, -40, -30, -20, -20, -30, -40, -50],
    ]

    def __init__(self, color: str, settings: AISettings | None = None) -> None:
        """
        Initializes the computer player with the given color and creates an empty transposition table.

        Args:
            color (str): The player's color ("w" for white, "b" for black).
        """

        self.color = color
        self.opponent_color = "w" if color == "b" else "b"
        self.settings = settings or AISettings()
        self.transposition_table = {}  # Stores evaluated board states

        # --- Position repetition tracking ---
        self.position_counts = {}  # key: position key, value: occurrence count
        self.game_repetition_counts = {}
        self.halfmove_clock = 0
        self._halfmove_clock = 0
        self._deadline = 0.0
        self._nodes = 0

    def _check_search_deadline(self) -> None:
        """
        Count visited nodes and periodically enforce the active time deadline.

        Checking only the first node and then every 32 nodes reduces clock-call
        overhead in deep recursion while bounding timeout overshoot.
        """
        self._nodes += 1
        should_check_time = self._nodes == 1 or self._nodes % 32 == 0
        if should_check_time and time.monotonic() >= self._deadline:
            raise _SearchTimeout

    def get_position_key(self, board: Board, turn: str) -> str:
        """
        Delegate position serialization to the board's complete move-state key.

        The side to move and move-relevant rights are included so search-table
        reuse and repetition counting do not conflate distinct positions.
        """
        return board.position_key(turn)

    # --- Lightweight move/undo for AI search ---
    def make_move_light(
        self,
        board: Board,
        start: tuple[int, int],
        end: tuple[int, int],
        promotion_choice: str | None = None,
    ) -> dict:
        """
        Performs a lightweight move for AI search, including castling, promotion, and en passant.
        Returns info needed to undo the move.

        Args:
            board (Board): Board to operate on.
            start (Tuple[int,int]): Starting position (row, col).
            end (Tuple[int,int]): Ending position (row, col).

        Returns:
            dict: Information needed to undo the move.
        """
        piece = board.board[start[0]][start[1]]
        captured = board.board[end[0]][end[1]]
        move_info = {
            "piece": piece,
            "start": start,
            "end": end,
            "captured": captured,
            "king_pos": None,
            "castling": None,
            "en_passant": False,
            "promotion": None,
            "king_moved": board.king_moved.copy(),
            "rook_moved": board.rook_moved.copy(),
            "last_move": board.last_move,
        }
        if piece is None:
            raise ValueError(f"No piece at move start square {start}")

        move_info["halfmove_clock"] = self._halfmove_clock
        self._halfmove_clock = (
            0
            if isinstance(piece, Pawn) or captured is not None
            else self._halfmove_clock + 1
        )

        if isinstance(captured, Rook):
            board.mark_rook_moved(captured.color, (captured.row, captured.col))

        if isinstance(piece, Rook):
            board.mark_rook_moved(piece.color, start)

        # --- Handle castling ---
        if isinstance(piece, King) and abs(start[1] - end[1]) == 2:
            move_info["castling"] = "kingside" if end[1] > start[1] else "queenside"
            rook_start_col = 7 if end[1] > start[1] else 0
            rook_end_col = start[1] + 1 if end[1] > start[1] else start[1] - 1
            rook = board.board[start[0]][rook_start_col]
            if not isinstance(rook, Rook) or rook.color != piece.color:
                raise ValueError("Castling move requires a friendly rook")
            board.board[start[0]][rook_end_col] = rook
            board.board[start[0]][rook_start_col] = None
            rook.col = rook_end_col
            board.rook_moved[f"{piece.color}_{move_info['castling']}"] = True

        # --- Handle en passant ---
        elif (
            isinstance(piece, Pawn)
            and captured is None
            and start[1] != end[1]
            and board.last_move
            and board.is_en_passant(piece, start, end, board.last_move)
        ):
            move_info["en_passant"] = True
            captured_piece = board.board[start[0]][end[1]]  # pawn being captured
            move_info["captured"] = captured_piece
            board.board[start[0]][end[1]] = None

        # --- Move piece ---
        board.board[end[0]][end[1]] = piece
        board.board[start[0]][start[1]] = None
        piece.row, piece.col = end
        board.last_move = (move_info["piece"], start, end)

        # --- Handle promotion ---
        if isinstance(piece, Pawn) and (end[0] == 0 or end[0] == 7):
            promotion_choice = "q" if promotion_choice is None else promotion_choice
            promotion_classes = {
                "q": Queen,
                "r": Rook,
                "b": Bishop,
                "n": Knight,
            }
            if promotion_choice not in promotion_classes:
                raise ValueError("promotion_choice must be q, r, b, or n")
            move_info["promotion"] = piece
            move_info["promotion_choice"] = promotion_choice
            board.board[end[0]][end[1]] = promotion_classes[promotion_choice](
                end[0], end[1], piece.color
            )
            piece = board.board[end[0]][end[1]]

        # --- Update king position ---
        if isinstance(piece, King):
            move_info["king_pos"] = (
                board.white_king if piece.color == "w" else board.black_king
            )
            if piece.color == "w":
                board.white_king = end
            else:
                board.black_king = end
            board.king_moved[piece.color] = True

        return move_info

    def undo_move_light(self, board: Board, move_info: dict):
        """
        Undoes a move made by `make_move_light`, including castling, promotion, and en passant.

        Args:
            board (Board): Board to operate on.
            move_info (dict): Move info returned by `make_move_light`.
        """
        piece = move_info["piece"]
        start, end = move_info["start"], move_info["end"]
        captured = move_info["captured"]

        # --- Undo promotion ---
        if move_info["promotion"]:
            board.board[end[0]][end[1]] = move_info["promotion"]
            piece = move_info["promotion"]

        # --- Undo castling ---
        if move_info["castling"]:
            rook_end_col = (
                start[1] + 1 if move_info["castling"] == "kingside" else start[1] - 1
            )
            rook_start_col = 7 if move_info["castling"] == "kingside" else 0
            rook = board.board[start[0]][rook_end_col]
            board.board[start[0]][rook_end_col] = None
            board.board[start[0]][rook_start_col] = rook
            rook.col = rook_start_col

        # --- Undo en passant ---
        if move_info["en_passant"]:
            board.board[start[0]][end[1]] = captured
            board.board[end[0]][end[1]] = None
            board.board[start[0]][start[1]] = piece
            piece.row, piece.col = start
            board.king_moved = move_info["king_moved"]
            board.rook_moved = move_info["rook_moved"]
            board.last_move = move_info["last_move"]
            self._halfmove_clock = move_info["halfmove_clock"]
            return

        # --- Normal undo ---
        board.board[start[0]][start[1]] = piece
        board.board[end[0]][end[1]] = captured
        piece.row, piece.col = start

        # --- Restore king position ---
        if isinstance(piece, King):
            if piece.color == "w":
                board.white_king = move_info["king_pos"]
            else:
                board.black_king = move_info["king_pos"]

        board.king_moved = move_info["king_moved"]
        board.rook_moved = move_info["rook_moved"]
        board.last_move = move_info["last_move"]
        self._halfmove_clock = move_info["halfmove_clock"]

    # --- Evaluation functions ---
    def is_endgame(self, board: Board) -> bool:
        """
        Determines whether the current position should be considered an endgame.

        Args:
            board (Board): Current board.

        Returns:
            bool: True if endgame, False otherwise.
        """
        queens = {"w": 0, "b": 0}
        non_pawn_material = {"w": 0, "b": 0}

        for row in board.board:
            for piece in row:
                if not piece:
                    continue

                if piece.piece_type == "q":
                    queens[piece.color] += 1

                elif piece.piece_type not in ("p", "k"):
                    non_pawn_material[piece.color] += self.piece_values[
                        piece.piece_type
                    ]

        if queens["w"] == 0 and queens["b"] == 0:
            return True

        if (
            queens["w"] == 1 and queens["b"] == 0 and non_pawn_material["w"] <= 800
        ) or (queens["b"] == 1 and queens["w"] == 0 and non_pawn_material["b"] <= 800):
            return True

        total_non_pawn = (
            non_pawn_material["w"]
            + non_pawn_material["b"]
            + queens["w"] * 900
            + queens["b"] * 900
        )

        return total_non_pawn <= 1400

    # --- Evaluate board ---
    def evaluate_board(self, board: Board) -> int:
        """
        Evaluates the board using:
        - Material
        - Piece-square tables (PSTs)
        - King safety (opening vs endgame)
        - Pawn structure
        - Bishop pair bonus
        - Rook open/semi-open file bonus

        Returns:
            int: A positive score favors AI, negative favors opponent.
        """
        endgame = self.is_endgame(board)

        # Piece-square tables
        pst = {
            "p": self.pawn_table,
            "n": self.knight_table,
            "b": self.bishop_table,
            "r": self.rook_table,
            "q": self.queen_table,
            "k": self.king_endgame_table if endgame else self.king_midgame_table,
        }

        score = 0
        pawn_columns = {"w": [0] * 8, "b": [0] * 8}
        bishop_count = {"w": 0, "b": 0}

        for row in board.board:
            for piece in row:
                if piece is None:
                    continue
                if piece.piece_type == "p":
                    pawn_columns[piece.color][piece.col] += 1
                elif piece.piece_type == "b":
                    bishop_count[piece.color] += 1

        for row in range(8):
            for col in range(8):
                piece = board.board[row][col]
                if not piece:
                    continue

                base_value = (
                    self.piece_values[piece.piece_type] * self.settings.material_weight
                )
                pst_bonus = (
                    pst[piece.piece_type][row][col]
                    if piece.color == "w"
                    else pst[piece.piece_type][7 - row][col]
                ) * self.settings.positional_weight

                if piece.color == self.color:
                    score += base_value + pst_bonus
                else:
                    score -= base_value + pst_bonus

                # --- Pawn tracking for structure and passed pawns ---
                if piece.piece_type == "p":
                    # Passed pawn check (early exit once blocked)
                    direction = -1 if piece.color == "w" else 1
                    passed = True
                    for adj_col in [col - 1, col, col + 1]:
                        if 0 <= adj_col < 8:
                            r = row + direction
                            while 0 <= r < 8:
                                enemy = board.board[r][adj_col]
                                if (
                                    enemy
                                    and enemy.piece_type == "p"
                                    and enemy.color != piece.color
                                ):
                                    passed = False
                                    break  # blocked
                                r += direction
                        if not passed:
                            break
                    if passed:
                        advanced_squares = 6 - row if piece.color == "w" else row - 1
                        bonus = (
                            10
                            * max(0, min(5, advanced_squares))
                            * self.settings.pawn_structure_weight
                        )
                        if endgame:
                            bonus *= 2
                        score += bonus if piece.color == self.color else -bonus

                    # Isolated/doubled pawns will be calculated later

                elif piece.piece_type == "r":
                    # --- Inline rook file bonuses ---
                    has_white_pawn = pawn_columns["w"][col] > 0
                    has_black_pawn = pawn_columns["b"][col] > 0
                    bonus = 0
                    if piece.color == "w":
                        if not has_white_pawn and not has_black_pawn:
                            bonus = 25 * self.settings.positional_weight
                        elif not has_white_pawn:
                            bonus = 15 * self.settings.positional_weight
                    else:
                        if not has_black_pawn and not has_white_pawn:
                            bonus = 25 * self.settings.positional_weight
                        elif not has_black_pawn:
                            bonus = 15 * self.settings.positional_weight
                    score += bonus if piece.color == self.color else -bonus

        # --- Pawn structure penalties ---
        for color in ["w", "b"]:
            penalty = 0
            for col in range(8):
                if pawn_columns[color][col] > 1:
                    penalty += (
                        20
                        * (pawn_columns[color][col] - 1)
                        * self.settings.pawn_structure_weight
                    )
                if (
                    pawn_columns[color][col] > 0
                    and (col == 0 or pawn_columns[color][col - 1] == 0)
                    and (col == 7 or pawn_columns[color][col + 1] == 0)
                ):
                    penalty += 15 * self.settings.pawn_structure_weight
            score += -penalty if color == self.color else penalty

        # --- Bishop pair bonus ---
        for color in ["w", "b"]:
            if bishop_count[color] >= 2:
                bonus = 40 * self.settings.positional_weight
                score += bonus if color == self.color else -bonus

        return round(score)

    def quiescence(
        self, board: Board, alpha: float, beta: float, color: str, depth: int = 0
    ) -> int:
        """
        Extend leaf evaluation through forcing captures and check evasions.

        Outside check, stand-pat evaluation provides the alpha-beta baseline and
        only captures/promotions are explored. While checked, every legal
        evasion is searched. The depth cap and draw counters bound the
        extension and preserve terminal scoring.
        """
        self._check_search_deadline()
        if self._halfmove_clock >= 100:
            return 0
        in_check = board.is_check(color)
        if depth >= self.MAX_QUIESCENCE_DEPTH:
            if not self.get_all_moves(board, color):
                return -self.MATE_SCORE + depth if in_check else 0
            score = self.evaluate_board(board)
            return score if color == self.color else -score

        if not in_check:
            stand_pat = self.evaluate_board(board)
            if color != self.color:
                stand_pat = -stand_pat
            if stand_pat >= beta:
                return int(beta)
            alpha = max(alpha, stand_pat)

        moves = self.get_all_moves(board, color)
        if not moves:
            return -self.MATE_SCORE + depth if in_check else 0

        for start, end, promotion in self._expand_promotions(board, moves):
            target = board.board[end[0]][end[1]]
            if not in_check and target is None and promotion is None:
                moving_piece = board.board[start[0]][start[1]]
                is_en_passant = (
                    isinstance(moving_piece, Pawn)
                    and board.last_move is not None
                    and board.is_en_passant(moving_piece, start, end, board.last_move)
                )
                if not is_en_passant:
                    continue
            move_info = self.make_move_light(board, start, end, promotion)
            try:
                score = -self.quiescence(
                    board, -beta, -alpha, "b" if color == "w" else "w", depth + 1
                )
            finally:
                self.undo_move_light(board, move_info)

            if score >= beta:
                return int(beta)
            alpha = max(alpha, score)

        return int(alpha)

    def negamax(
        self,
        board: Board,
        depth: int,
        alpha: float,
        beta: float,
        color: str,
    ) -> tuple[int, SearchMove | None]:
        """Return the best score and move, with scores from ``color``'s view.

        A third occurrence on the current search path is treated as a draw.
        Transposition entries include the full move-relevant position key and
        depth; alpha-beta cutoffs are not cached as exact scores.
        """
        # --- Generate position key ---
        pos_key = self.get_position_key(board, color)
        path_count = self.position_counts.get(pos_key, 0) + 1
        self.position_counts[pos_key] = path_count
        repeat_count = path_count + self.game_repetition_counts.get(pos_key, 0)
        table_key = self._transposition_key(board, color)

        # --- Handle repetition explicitly ---
        if repeat_count >= 3 or self._halfmove_clock >= 100:
            self.position_counts[pos_key] -= 1
            return 0, None

        # Repetition rights and the active side are part of the key; only exact
        # entries from non-repeating paths can be safely reused.
        cached = self.transposition_table.get(table_key)
        if repeat_count == 1 and cached and cached[0] == depth:
            self.position_counts[pos_key] -= 1
            return cached[1], cached[2]

        # --- Depth 0: quiescence search ---
        if depth == 0:
            score = self.quiescence(board, alpha, beta, color)
            self.position_counts[pos_key] -= 1
            return score, None

        # --- Generate moves ---
        moves = self._expand_promotions(board, self.get_all_moves(board, color))
        if not moves:
            if board.is_check(color):
                score = -self.MATE_SCORE + depth
            else:
                score = 0
            self.position_counts[pos_key] -= 1
            if repeat_count == 1:
                self.transposition_table[table_key] = (depth, score, None)
            return score, None

        best_move = None
        max_eval = float("-inf")
        cutoff = False
        original_alpha = alpha

        for move in moves:
            move_info = self.make_move_light(board, move[0], move[1], move[2])
            try:
                eval_score, _ = self.negamax(
                    board,
                    depth - 1,
                    -beta,
                    -alpha,
                    "b" if color == "w" else "w",
                )
                eval_score = -eval_score
            finally:
                self.undo_move_light(board, move_info)

            if eval_score > max_eval:
                max_eval = eval_score
                best_move = move

            alpha = max(alpha, eval_score)
            if alpha >= beta:
                cutoff = True
                break

        # Alpha-beta cutoffs are bounds, so cache only fully searched values.
        if (
            not cutoff
            and repeat_count == 1
            and max_eval > original_alpha
            and max_eval < beta
        ):
            self.transposition_table[table_key] = (depth, int(max_eval), best_move)

        # Decrement repetition count after recursion
        self.position_counts[pos_key] -= 1

        return int(max_eval), best_move

    def _transposition_key(self, board: Board, color: str) -> str:
        """
        Combine the position key with the capped halfmove draw counter.

        Identical piece placements can have different terminal outcomes when
        their 50-move-rule counters differ, so that state must not share an
        exact cached search result.
        """
        return (
            f"{self.get_position_key(board, color)}"
            f"_hm{min(self._halfmove_clock, 100)}"
        )

    def get_all_moves(self, board: Board, color: str) -> list[Move]:
        """
        Generates all legal moves for a given color.

        Args:
            board (Board): Current board.
            color (str): Color to move.

        Returns:
            List[Tuple[start, end]]: List of legal moves.
        """
        moves = []
        for row in range(8):
            for col in range(8):
                piece = board.board[row][col]
                if piece and piece.color == color:
                    for dest in piece.valid_moves(board, board.last_move):
                        moves.append(((row, col), dest))

        # Sort moves: promotions > captures > others
        def score_move(move):
            """
            Order promising captures and promotions before quiet moves.

            This is a move-ordering heuristic only; it does not affect the legal
            move set or the final score of a completed search.
            """
            start, end = move
            target = board.board[end[0]][end[1]]
            score = 0
            if target:
                score += (
                    10 * self.piece_values[target.piece_type]
                    - self.piece_values[board.board[start[0]][start[1]].piece_type]
                )
            # Bonus for pawn promotion (if applicable)
            piece = board.board[start[0]][start[1]]
            if piece.piece_type == "p" and (end[0] == 0 or end[0] == 7):
                score += 900
            return score

        moves.sort(key=score_move, reverse=True)
        return moves

    def _expand_promotions(self, board: Board, moves: list[Move]) -> list[SearchMove]:
        """
        Represent each pawn promotion as a separate legal search choice.

        For a pawn reaching either back rank, emits queen, rook, bishop, and
        knight alternatives; all non-promotion moves retain a ``None`` choice.
        """
        expanded = []
        for start, end in moves:
            piece = board.board[start[0]][start[1]]
            if isinstance(piece, Pawn) and end[0] in (0, 7):
                expanded.extend(
                    (start, end, promotion) for promotion in self.PROMOTION_TYPES
                )
            else:
                expanded.append((start, end, None))
        return expanded

    def _principal_variation(
        self, board: Board, first_move: SearchMove, depth: int, color: str
    ) -> tuple[SearchMove, ...]:
        """
        Reconstruct a best line by following exact cached moves on a board clone.

        Stops when a depth entry or next move is unavailable. Search bookkeeping
        such as the halfmove clock is restored even if replaying a line fails.
        """
        variation = [first_move]
        position = board.clone()
        saved_halfmove_clock = self._halfmove_clock
        try:
            self.make_move_light(position, first_move[0], first_move[1], first_move[2])
            side = "b" if color == "w" else "w"
            for _ in range(max(0, depth - 1)):
                entry = self.transposition_table.get(
                    self._transposition_key(position, side)
                )
                if entry is None or entry[2] is None:
                    break
                move = entry[2]
                variation.append(move)
                self.make_move_light(position, move[0], move[1], move[2])
                side = "b" if side == "w" else "w"
        finally:
            self._halfmove_clock = saved_halfmove_clock
        return tuple(variation)

    def _search_root_variations(self, board: Board, depth: int) -> list[SearchLine]:
        """
        Search each root candidate with a full window and sort by its score.

        A full window avoids interpreting fail-high/fail-low bounds as exact
        rankings. Each root move is undone in a ``finally`` block, and its
        principal variation is attached to the resulting candidate.
        """
        moves = self._expand_promotions(board, self.get_all_moves(board, self.color))
        lines = []
        opponent = "b" if self.color == "w" else "w"
        for move in moves:
            self._check_search_deadline()
            move_info = self.make_move_light(board, move[0], move[1], move[2])
            try:
                score, _ = self.negamax(
                    board,
                    depth - 1,
                    float("-inf"),
                    float("inf"),
                    opponent,
                )
            finally:
                self.undo_move_light(board, move_info)
            lines.append(
                SearchLine(
                    move=(move[0], move[1]),
                    score=-score,
                    promotion=move[2],
                    principal_variation=self._principal_variation(
                        board, move, depth, self.color
                    ),
                )
            )
        lines.sort(key=lambda line: line.score, reverse=True)
        return lines

    def get_best_move(
        self,
        board: Board,
        max_depth: int | None = None,
        time_limit: float | None = None,
    ) -> tuple[tuple[int, int], tuple[int, int]] | None:
        """
        Return only the best origin/destination for callers using the legacy API.

        Uses the richer analysis pipeline internally, but omits score,
        promotion choice, and search metadata from the historical return shape.
        """
        return self.analyze(board, max_depth, time_limit).move

    def analyze(
        self,
        board: Board,
        max_depth: int | None = None,
        time_limit: float | None = None,
        include_variations: bool = False,
        on_progress: Callable[[SearchResult], None] | None = None,
    ) -> SearchResult:
        """
        Search a position and report the move, score, completed depth, and nodes.

        Args:
            board (Board): Current board state.
            max_depth (Optional[int]): Maximum ply depth; defaults to settings.
            time_limit (Optional[float]): Search budget in seconds; defaults to settings.
            include_variations (bool): Rank root moves and retain their principal lines.
            on_progress (Callable): Optional callback invoked after each complete depth.

        Returns:
                SearchResult: Score is from this player's view; no legal move returns
                    a terminal score and no suggested move.
        """
        max_depth = self.settings.max_depth if max_depth is None else max_depth
        time_limit = self.settings.time_limit if time_limit is None else time_limit
        if isinstance(max_depth, bool) or not isinstance(max_depth, int):
            raise TypeError("max_depth must be an integer")
        depth_limits = AISettings.RANGES["max_depth"]
        if not depth_limits[0] <= max_depth <= depth_limits[1]:
            raise ValueError("max_depth must be between 1 and 8")
        time_limits = AISettings.RANGES["time_limit"]
        if (
            isinstance(time_limit, bool)
            or not isinstance(time_limit, (int, float))
            or not math.isfinite(time_limit)
            or not time_limits[0] <= time_limit <= time_limits[1]
        ):
            raise ValueError("time_limit must be between 0.1 and 10.0 seconds")

        legal_moves = self.get_all_moves(board, self.color)
        if not legal_moves:
            score = -self.MATE_SCORE if board.is_check(self.color) else 0
            result = SearchResult(None, score, 0, 0)
            if on_progress is not None:
                on_progress(result)
            return result

        best_move: SearchMove = self._expand_promotions(board, legal_moves)[0]
        best_score = self.evaluate_board(board)
        completed_depth = 0
        top_moves: tuple[SearchLine, ...] = ()
        principal_variation: tuple[SearchMove, ...] = ()
        self.transposition_table.clear()
        self.position_counts.clear()
        self._halfmove_clock = self.halfmove_clock
        self._nodes = 0
        self._deadline = time.monotonic() + time_limit

        try:
            for depth in range(1, max_depth + 1):
                score = best_score
                if include_variations:
                    lines = self._search_root_variations(board, depth)
                    if lines:
                        top_moves = tuple(lines[:3])
                        principal_variation = top_moves[0].principal_variation
                        best_move = (
                            top_moves[0].move[0],
                            top_moves[0].move[1],
                            top_moves[0].promotion,
                        )
                        best_score = top_moves[0].score
                        completed_depth = depth
                else:
                    score, move = self.negamax(
                        board, depth, float("-inf"), float("inf"), self.color
                    )
                    if move is not None:
                        best_move = move
                        best_score = score
                        completed_depth = depth
                        principal_variation = self._principal_variation(
                            board, move, depth, self.color
                        )
                    score = best_score
                if on_progress is not None:
                    on_progress(
                        SearchResult(
                            (best_move[0], best_move[1]),
                            best_score,
                            completed_depth,
                            self._nodes,
                            promotion=best_move[2],
                            top_moves=top_moves,
                            principal_variation=principal_variation,
                        )
                    )
                if score >= self.MATE_SCORE - max_depth:
                    break
        except _SearchTimeout:
            pass
        finally:
            self.position_counts.clear()

        return SearchResult(
            (best_move[0], best_move[1]),
            best_score,
            completed_depth,
            self._nodes,
            promotion=best_move[2],
            top_moves=top_moves,
            principal_variation=principal_variation,
        )
