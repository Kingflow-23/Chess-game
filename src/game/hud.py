"""Drawing helpers for the fullscreen board HUD and in-game settings panel."""

from functools import lru_cache

import pygame

from settings import (
    BOARD_OFFSET_X,
    BOARD_OFFSET_Y,
    BOARD_SIZE,
    GAME_TITLE,
    HEIGHT,
    PANEL_WIDTH,
    PANEL_X,
    PIECES,
    SQUARE_SIZE,
    WIDTH,
)
from src.game.history import MoveRecord
from src.game.text import fit_font, fit_text, wrap_text
from src.players.computer import SearchLine, SearchMove
from src.players.settings import AISettings

Color = tuple[int, int, int]
ButtonMap = dict[str, pygame.Rect]
SettingButtons = dict[str, tuple[pygame.Rect, pygame.Rect]]

PANEL_BG = (29, 34, 41)
PANEL_CARD = (42, 49, 58)
TEXT = (238, 241, 245)
MUTED_TEXT = (171, 181, 193)
ACCENT = (108, 174, 237)
BUTTON_BG = (57, 68, 80)


@lru_cache(maxsize=32)
def _fit_font(size: int, bold: bool = False) -> pygame.font.Font:
    """
    Retrieve a cached system font keyed by pixel size and weight.

    HUD redraws occur every frame; caching avoids repeated font construction
    while preserving separate regular and bold variants.
    """
    return pygame.font.SysFont("segoeui", size, bold=bold)


@lru_cache(maxsize=36)
def _scaled_piece(key: str, size: int) -> pygame.Surface:
    """
    Return a smoothly scaled sprite for a captured piece, reusing cached output.

    The cache key combines piece color/type and requested icon size so repeated
    capture rows do not rescale the same source surface every frame.
    """
    return pygame.transform.smoothscale(PIECES[key], (size, size))


def _text(
    screen: pygame.Surface,
    value: str,
    position: tuple[int, int],
    font: pygame.font.Font,
    color: Color = TEXT,
    max_width: int | None = None,
) -> None:
    """
    Render text at the requested position and color, optionally width-limited.

    When a maximum width is supplied, selects a fitting font and shortens the
    value if needed before blitting. Without a limit, renders the original
    string using the caller's font.
    """
    if max_width is not None:
        font = fit_font(value, max_width, font.get_height(), bold=font.get_bold())
        value = fit_text(value, font, max_width)
    screen.blit(font.render(value, True, color), position)


def _draw_button(
    screen: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    mouse_pos: tuple[int, int],
) -> None:
    """
    Paint a rounded button with a hover state and centered fitted label.

    The rectangle is also the hit target returned to the controller, so this
    helper changes only visuals and does not handle input.
    """
    fill = (76, 91, 108) if rect.collidepoint(mouse_pos) else BUTTON_BG
    pygame.draw.rect(screen, fill, rect, border_radius=8)
    pygame.draw.rect(screen, (93, 108, 124), rect, width=1, border_radius=8)
    font = fit_font(
        label,
        rect.width - 12,
        max(16, min(22, rect.height // 2)),
        bold=True,
    )
    rendered = font.render(fit_text(label, font, rect.width - 12), True, TEXT)
    screen.blit(rendered, rendered.get_rect(center=rect.center))


def _draw_wrapped_text(
    screen: pygame.Surface,
    value: str,
    position: tuple[int, int],
    font: pygame.font.Font,
    color: Color,
    max_width: int,
) -> int:
    """Draw wrapped lines and return the vertical space they occupy."""
    line_height = font.get_linesize() + 2
    lines = wrap_text(value, font, max_width)
    for index, line in enumerate(lines):
        _text(
            screen,
            line,
            (position[0], position[1] + index * line_height),
            font,
            color,
        )
    return line_height * len(lines)


def _move_label(record: MoveRecord) -> str:
    """
    Format one played move using origin/destination algebraic coordinates.

    Non-pawns receive their piece letter; captures use ``x`` and quiet moves
    use ``-``. Promotion notation is not added here because the history record
    is intended as a compact display label.
    """
    piece = record["piece"]
    start = record["start"]
    end = record["end"]
    name = "" if piece.piece_type == "p" else piece.piece_type.upper()
    origin = f"{chr(ord('a') + start[1])}{8 - start[0]}"
    destination = f"{chr(ord('a') + end[1])}{8 - end[0]}"
    separator = "x" if record["captured"] else "-"
    return f"{name}{origin}{separator}{destination}"


def _algebraic_square(position: tuple[int, int]) -> str:
    """
    Translate matrix row/column coordinates into a file/rank square label.

    The board matrix has row zero at rank eight, so rank conversion reverses
    the row index while file conversion maps columns directly from ``a``.
    """
    row, col = position
    return f"{chr(ord('a') + col)}{8 - row}"


def _analysis_move_label(
    board,
    start: tuple[int, int],
    end: tuple[int, int],
    promotion: str | None = None,
) -> str:
    """
    Format an analysis move with piece name, capture marker, and promotion.

    Reads the mover and destination from the supplied position, recognizes
    en-passant captures when the destination is empty, and raises ``ValueError``
    if the origin does not contain a piece.
    """
    piece = board.board[start[0]][start[1]]
    piece_names = {
        "p": "Pawn",
        "n": "Knight",
        "b": "Bishop",
        "r": "Rook",
        "q": "Queen",
        "k": "King",
    }
    if piece is None:
        raise ValueError(f"No piece at analysis move origin {start}")
    is_capture = board.board[end[0]][end[1]] is not None
    if not is_capture and piece.piece_type == "p" and board.last_move is not None:
        is_capture = board.is_en_passant(piece, start, end, board.last_move)
    separator = "x" if is_capture else "-"
    label = (
        f"{piece_names[piece.piece_type]} "
        f"{_algebraic_square(start)}{separator}{_algebraic_square(end)}"
    )
    if promotion:
        label += f"={piece_names[promotion]}"
    return label


def _analysis_line_label(board, line: tuple[SearchMove, ...]) -> str:
    """
    Render a principal variation as piece-named moves from its initial position.

    Replays each move on a private board clone so later labels see the correct
    pieces, captures, en-passant state, and promotion result; the live board is
    never changed.
    """
    line_board = board.clone()
    labels = []
    for start, end, promotion in line[:6]:
        labels.append(_analysis_move_label(line_board, start, end, promotion))
        piece = line_board.board[start[0]][start[1]]
        if piece is None:
            raise ValueError(f"No piece at principal-variation origin {start}")
        line_board.move_piece(
            piece,
            start,
            end,
            line_board.last_move,
            promotion_choice=promotion,
        )
    return " ".join(labels)


def draw_board_coordinates(screen: pygame.Surface, flipped: bool) -> None:
    """
    Paint algebraic file and rank labels around the board's visible perimeter.

    Labels reverse consistently with the board when the view is flipped and
    are kept outside the 8x8 squares as orientation cues.
    """
    font = _fit_font(max(14, SQUARE_SIZE // 6), bold=True)
    for screen_index in range(8):
        file_index = 7 - screen_index if flipped else screen_index
        rank_index = screen_index if flipped else 7 - screen_index
        file_label = chr(ord("a") + file_index)
        rank_label = str(rank_index + 1)
        x = BOARD_OFFSET_X + screen_index * SQUARE_SIZE
        y = BOARD_OFFSET_Y + screen_index * SQUARE_SIZE
        _text(
            screen,
            file_label,
            (
                x + SQUARE_SIZE - font.size(file_label)[0] - 4,
                BOARD_OFFSET_Y + BOARD_SIZE + 2,
            ),
            font,
            MUTED_TEXT,
        )
        _text(
            screen,
            rank_label,
            (BOARD_OFFSET_X - font.size(rank_label)[0] - 5, y + 3),
            font,
            MUTED_TEXT,
        )


def draw_game_hud(
    screen: pygame.Surface,
    board,
    turn: str,
    game_mode: str,
    move_history: list[MoveRecord],
    ai_thinking: bool,
    flipped: bool,
    analysis_score: int | None = None,
    analysis_move: tuple[tuple[int, int], tuple[int, int]] | None = None,
    analysis_depth: int = 0,
    analysis_nodes: int = 0,
    analysis_pending: bool = False,
    position_notice: str = "",
    analysis_top_moves: tuple[SearchLine, ...] = (),
    analysis_line: tuple[SearchMove, ...] = (),
) -> ButtonMap:
    """
    Render the board-side panel and return named rectangles for its controls.

    Displays mode/status, Study or CVC evaluation, candidate/main lines,
    captures, recent move history, and action buttons. The controller consumes
    the returned hitboxes to process clicks; this function handles drawing only.
    """
    screen.fill((20, 24, 30))
    draw_board_coordinates(screen, flipped)

    panel = pygame.Rect(PANEL_X, 18, PANEL_WIDTH, HEIGHT - 36)
    pygame.draw.rect(screen, PANEL_BG, panel, border_radius=16)
    pygame.draw.rect(screen, (53, 62, 73), panel, width=1, border_radius=16)
    left = panel.x + 20
    right = panel.right - 20
    width = max(1, right - left)
    title_font = _fit_font(max(22, min(34, width // 10)), bold=True)
    body_font = _fit_font(max(16, min(22, width // 14)))
    small_font = _fit_font(max(14, min(18, width // 16)))
    mouse_pos = pygame.mouse.get_pos()

    _text(screen, GAME_TITLE.upper(), (left, panel.y + 20), title_font, max_width=width)
    side = "White" if turn == "w" else "Black"
    status = position_notice or f"{side} to move"
    status_color = ACCENT
    if position_notice:
        status_color = (255, 151, 132)
    elif board.is_check(turn):
        status += "  |  CHECK"
        status_color = (255, 126, 117)
    elif ai_thinking:
        status = "Computer is thinking..."
        status_color = (244, 194, 92)
    _text(screen, status, (left, panel.y + 70), body_font, status_color, width)
    _text(
        screen,
        "Mode: "
        + {
            "pvp": "Local two-player",
            "pvc": "Player vs computer",
            "cvc": "Computer match",
            "study": "Study",
        }.get(game_mode, game_mode),
        (left, panel.y + 102),
        small_font,
        MUTED_TEXT,
        width,
    )

    buttons: ButtonMap = {}
    compact_study = game_mode == "study" and panel.height < 620
    y = panel.y + (128 if compact_study else 142)
    if game_mode == "study":
        analysis_button = pygame.Rect(left, y, width, 32 if compact_study else 40)
        analyze_label = (
            "Analyzing position..."
            if analysis_pending
            else "Analyze position" if analysis_score is None else "Analyze again"
        )
        _draw_button(screen, analysis_button, analyze_label, mouse_pos)
        buttons["analyze"] = analysis_button

        bar_y = y + (40 if compact_study else 50)
        score_text = "No evaluation yet"
        fraction = 0.5
        if analysis_score is not None:
            clamped_score = max(-800, min(800, analysis_score))
            fraction = 0.5 + clamped_score / 1600
            score_text = f"White {analysis_score / 100:+.2f}"
        _text(screen, "Evaluation", (left, bar_y), small_font, MUTED_TEXT)
        _text(
            screen,
            score_text,
            (right - small_font.size(score_text)[0], bar_y),
            small_font,
            ACCENT,
        )
        bar = pygame.Rect(
            left,
            bar_y + (18 if compact_study else 24),
            width,
            12 if compact_study else 18,
        )
        pygame.draw.rect(screen, (24, 28, 34), bar, border_radius=6)
        white_width = int(bar.width * fraction)
        if white_width:
            pygame.draw.rect(
                screen,
                (226, 230, 235),
                pygame.Rect(bar.x, bar.y, white_width, bar.height),
                border_radius=6,
            )
        if compact_study:
            if analysis_top_moves:
                details = "Best moves"
            elif analysis_score is not None and analysis_move is None:
                details = "No legal move to suggest."
            elif analysis_move is not None:
                details = "Best move"
            elif analysis_pending:
                details = "Analysis in progress"
            else:
                details = "Waiting for analysis"
            content_y = bar_y + 34
            content_y += _draw_wrapped_text(
                screen, details, (left, content_y), small_font, MUTED_TEXT, width
            )
            candidate_lines = analysis_top_moves[:3]
            if not candidate_lines and analysis_move is not None:
                start, end = analysis_move
                best_label = _analysis_move_label(board, start, end)
                content_y += _draw_wrapped_text(
                    screen,
                    f"Best: {best_label}",
                    (left, content_y),
                    small_font,
                    TEXT,
                    width,
                )
            for index, line in enumerate(candidate_lines, start=1):
                start, end = line.move
                move_label = _analysis_move_label(board, start, end, line.promotion)
                white_score = line.score if turn == "w" else -line.score
                candidate = f"{index}. {move_label}  {white_score / 100:+.2f}"
                candidate_font = fit_font(candidate, width, small_font.get_height(), 10)
                content_y += _draw_wrapped_text(
                    screen, candidate, (left, content_y), candidate_font, TEXT, width
                )
            y = content_y + 8
        elif analysis_score is not None and analysis_move is not None:
            start, end = analysis_move
            best_promotion = (
                analysis_top_moves[0].promotion
                if analysis_top_moves and analysis_top_moves[0].move == analysis_move
                else None
            )
            best_move = _analysis_move_label(board, start, end, best_promotion)
            details = (
                f"Best: {best_move}  |  depth {analysis_depth}  |  "
                f"{analysis_nodes} nodes"
            )
        elif analysis_pending:
            details = "The search runs in the background."
        elif analysis_score is not None:
            details = "No legal move to suggest."
        else:
            details = "Live analysis starts automatically."
        if not compact_study:
            content_y = bar_y + 48
            content_y += _draw_wrapped_text(
                screen, details, (left, content_y), small_font, TEXT, width
            )
            if analysis_top_moves:
                content_y += 4
                for index, line in enumerate(analysis_top_moves[:3], start=1):
                    start, end = line.move
                    move_label = _analysis_move_label(board, start, end, line.promotion)
                    white_score = line.score if turn == "w" else -line.score
                    candidate = f"{index}. {move_label}  {white_score / 100:+.2f}"
                    content_y += _draw_wrapped_text(
                        screen,
                        candidate,
                        (left, content_y),
                        small_font,
                        TEXT,
                        width,
                    )
            if analysis_line:
                content_y += 4
                content_y += _draw_wrapped_text(
                    screen,
                    "Line: " + _analysis_line_label(board, analysis_line),
                    (left, content_y),
                    small_font,
                    MUTED_TEXT,
                    width,
                )
            y = max(y + 174, content_y + 12)
    elif game_mode == "cvc":
        score_text = (
            f"White {analysis_score / 100:+.2f}"
            if analysis_score is not None
            else "Waiting for first search"
        )
        _text(screen, "Evaluation", (left, y), small_font, MUTED_TEXT)
        _text(
            screen,
            score_text,
            (right - small_font.size(score_text)[0], y),
            small_font,
            ACCENT,
        )
        bar = pygame.Rect(left, y + 24, width, 18)
        pygame.draw.rect(screen, (24, 28, 34), bar, border_radius=6)
        fraction = (
            0.5
            if analysis_score is None
            else 0.5 + max(-800, min(800, analysis_score)) / 1600
        )
        white_width = int(bar.width * fraction)
        if white_width:
            pygame.draw.rect(
                screen,
                (226, 230, 235),
                pygame.Rect(bar.x, bar.y, white_width, bar.height),
                border_radius=6,
            )
        detail = (
            f"Depth {analysis_depth}  |  {analysis_nodes} nodes"
            if analysis_score is not None
            else "Evaluation updates after each move."
        )
        _text(screen, detail, (left, y + 50), small_font, MUTED_TEXT, width)
        y += 82

    if not compact_study:
        pygame.draw.line(screen, (69, 79, 91), (left, y), (right, y), 1)
        _text(screen, "CAPTURES", (left, y + 12), body_font)
        captured_by = {"w": [], "b": []}
        for record in move_history:
            captured = record["captured"]
            if captured is not None:
                captured_by["w" if captured.color == "b" else "b"].append(captured)

        icon_size = max(18, min(28, SQUARE_SIZE // 3))
        for index, color in enumerate(("w", "b")):
            owner = "White" if color == "w" else "Black"
            row_y = y + 47 + index * 36
            _text(screen, f"{owner}:", (left, row_y + 3), small_font, MUTED_TEXT)
            icon_x = left + 66
            for captured in captured_by[color]:
                image = _scaled_piece(
                    f"{captured.color}{captured.piece_type}", icon_size
                )
                if icon_x + icon_size > right:
                    break
                screen.blit(image, (icon_x, row_y))
                icon_x += icon_size + 3
            if not captured_by[color]:
                _text(screen, "--", (icon_x, row_y + 2), small_font, MUTED_TEXT)

        history_y = y + 128
        pygame.draw.line(screen, (69, 79, 91), (left, history_y), (right, history_y), 1)
        _text(screen, "MOVE HISTORY", (left, history_y + 12), body_font)
        line_height = max(25, body_font.get_linesize())
        max_lines = max(2, (panel.bottom - (history_y + 47) - 155) // line_height)
        first_move = max(0, (len(move_history) - max_lines * 2) // 2 * 2)
        history_clip = pygame.Rect(
            left, history_y + 42, width, max(0, panel.bottom - (history_y + 162))
        )
        screen.set_clip(history_clip)
        try:
            for move_index in range(first_move, len(move_history), 2):
                white_record = move_history[move_index]
                black_record = (
                    move_history[move_index + 1]
                    if move_index + 1 < len(move_history)
                    else None
                )
                line = f"{move_index // 2 + 1:>2}. {_move_label(white_record)}"
                if black_record is not None:
                    line += f"   {_move_label(black_record)}"
                row_y = history_y + 46 + ((move_index - first_move) // 2) * line_height
                _text(screen, line, (left, row_y), small_font)
        finally:
            screen.set_clip(None)

    button_y = panel.bottom - 116
    gap = 8
    button_width = (width - gap) // 2
    button_height = 42
    labels = (
        ("help", "F1  Help"),
        ("settings", "O  Settings"),
        ("flip", "F  Flip board"),
        ("hints", "S  Move hints"),
    )
    for index, (action, label) in enumerate(labels):
        row, column = divmod(index, 2)
        rect = pygame.Rect(
            left + column * (button_width + gap),
            button_y + row * (button_height + 8),
            button_width,
            button_height,
        )
        _draw_button(screen, rect, label, mouse_pos)
        buttons[action] = rect
    return buttons


def draw_ai_settings(
    screen: pygame.Surface,
    settings: AISettings,
    selected_index: int,
    theme: str,
    notice: str,
    computer_profiles: dict[str, AISettings] | None = None,
    selected_computer_color: str = "w",
) -> tuple[SettingButtons, pygame.Rect, pygame.Rect]:
    """
    Paint an AI profile editor and return setting, theme, and close hitboxes.

    CVC mode exposes separate White/Black profile tabs. Search limits and
    heuristic weights are shown with controls whose rectangles map to the
    controller's keyboard/mouse adjustment logic.
    """
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((8, 11, 16, 205))
    screen.blit(overlay, (0, 0))

    card_width = min(680, WIDTH - 32)
    card_height = min(620, HEIGHT - 32)
    card = pygame.Rect(0, 0, card_width, card_height)
    card.center = (WIDTH // 2, HEIGHT // 2)
    pygame.draw.rect(screen, PANEL_BG, card, border_radius=18)
    pygame.draw.rect(screen, (78, 91, 105), card, width=1, border_radius=18)

    left = card.x + 32
    right = card.right - 32
    title = (
        "Computer vs Computer settings"
        if computer_profiles is not None
        else "Computer player settings"
    )
    title_font = fit_font(title, right - left - 72, 32, 16, True)
    small_font = _fit_font(16)
    close_rect = pygame.Rect(right - 42, card.y + 20, 42, 38)
    _draw_button(screen, close_rect, "X", pygame.mouse.get_pos())
    _text(screen, title, (left, card.y + 24), title_font)
    _text(
        screen,
        "Depth and time cap search; weights tune evaluation.",
        (left, card.y + 66),
        small_font,
        MUTED_TEXT,
        right - left,
    )

    setting_rows = (
        ("max_depth", "Search depth", "plies"),
        ("time_limit", "Time budget", "seconds"),
        ("material_weight", "Material", "x"),
        ("positional_weight", "Position", "x"),
        ("pawn_structure_weight", "Pawn structure", "x"),
    )
    controls: SettingButtons = {}
    row_y = card.y + 108
    if computer_profiles is not None:
        tab_y = card.y + 100
        tab_width = (right - left - 8) // 2
        for index, color in enumerate(("w", "b")):
            rect = pygame.Rect(left + index * (tab_width + 8), tab_y, tab_width, 32)
            label = "White AI" if color == "w" else "Black AI"
            _draw_button(screen, rect, label, pygame.mouse.get_pos())
            if color == selected_computer_color:
                pygame.draw.rect(screen, ACCENT, rect, width=2, border_radius=8)
            controls[f"profile_{color}"] = (rect, rect)
        row_y = card.y + 140
    footer_y = card.bottom - 26
    notice_height = 30 if notice else 8
    theme_height = 36
    row_space = footer_y - row_y - notice_height - theme_height - 24
    row_step = min(56, max(34, row_space // len(setting_rows)))
    row_height = min(40, row_step - 4)
    button_size = min(36, max(28, row_height - 2))
    control_gap = 6
    for index, (field, label, unit) in enumerate(setting_rows):
        y = row_y + index * row_step
        if index == selected_index:
            pygame.draw.rect(
                screen,
                PANEL_CARD,
                pygame.Rect(left - 10, y - 3, right - left + 20, row_step - 1),
                border_radius=9,
            )
        value = getattr(settings, field)
        if field == "time_limit":
            display_value = f"{value:.2f}"
        elif isinstance(value, float):
            display_value = f"{value:.1f}"
        else:
            display_value = str(value)
        value_text = f"{display_value} {unit}"
        plus_x = right - button_size
        minus_x = plus_x - control_gap - button_size
        value_right = minus_x - 8
        value_font = fit_font(value_text, max(32, value_right - left), 19, 12)
        value_surface = value_font.render(value_text, True, ACCENT)
        value_x = value_right - value_surface.get_width()
        label_font = fit_font(label, max(36, value_x - left - 10), 20, 12)
        _text(
            screen,
            label,
            (left, y + (row_height - label_font.get_linesize()) // 2),
            label_font,
        )
        screen.blit(
            value_surface,
            (value_x, y + (row_height - value_surface.get_height()) // 2),
        )
        button_y = y + (row_height - button_size) // 2
        minus = pygame.Rect(minus_x, button_y, button_size, button_size)
        plus = pygame.Rect(plus_x, button_y, button_size, button_size)
        _draw_button(screen, minus, "-", pygame.mouse.get_pos())
        _draw_button(screen, plus, "+", pygame.mouse.get_pos())
        controls[field] = (minus, plus)

    theme_y = row_y + len(setting_rows) * row_step + 2
    theme_rect = pygame.Rect(left, theme_y, right - left, theme_height)
    theme_label = f"Board theme: {theme.title()} - click to change"
    _draw_button(screen, theme_rect, theme_label, pygame.mouse.get_pos())

    message_y = theme_y + theme_height + 2
    if notice:
        color = (255, 151, 132) if notice.startswith("Could not save") else MUTED_TEXT
        _text(screen, notice, (left, message_y), small_font, color, right - left)
    _text(
        screen,
        "Up/Down select | Left/Right adjust | O/Esc close | Auto-saves",
        (left, footer_y),
        fit_font(
            "Up/Down select | Left/Right adjust | O/Esc close | Auto-saves",
            right - left,
            small_font.get_height(),
        ),
        MUTED_TEXT,
        right - left,
    )
    return controls, theme_rect, close_rect


def draw_quick_help(screen: pygame.Surface) -> pygame.Rect:
    """
    Draw the in-game controls overlay and return its close-button rectangle.

    The guide is a non-blocking visual layer; the controller remains responsible
    for deciding which input closes it and for restoring the underlying HUD.
    """
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((8, 11, 16, 205))
    screen.blit(overlay, (0, 0))
    card = pygame.Rect(0, 0, min(660, WIDTH - 40), min(500, HEIGHT - 40))
    card.center = (WIDTH // 2, HEIGHT // 2)
    pygame.draw.rect(screen, PANEL_BG, card, border_radius=18)
    title_font = _fit_font(max(26, min(32, card.height // 15)), bold=True)
    body_font = _fit_font(max(15, min(20, card.height // 25)))
    left, top = card.x + 32, card.y + 26
    _text(screen, "Quick guide", (left, top), title_font)
    instructions = "Click a piece, then click a highlighted destination.\nYou can also drag a piece onto its destination.\nRight-drag draws arrows; right-click marks squares; left-click clears marks.\nGreen dots are moves; red dots are captures.\nPawn promotion lets you choose a piece.\nStudy mode continuously analyzes and shows three candidate moves.\nThe score is from White's perspective; suggestions never auto-play.\n\nF       Flip the board\nS       Show or hide legal-move hints\nC / V   Undo / redo\nO       Tune and save computer-player settings (separate CVC profiles)\nF1      Open or close this guide\nEscape  Quit"
    content_width = card.width - 64
    content_top = top + 60
    content_bottom = card.bottom - 72
    font_size = body_font.get_height()
    while font_size > 14:
        lines = wrap_text(instructions, body_font, content_width)
        if len(lines) * (body_font.get_linesize() + 2) <= content_bottom - content_top:
            break
        font_size -= 1
        body_font = _fit_font(font_size)
    lines = wrap_text(instructions, body_font, content_width)
    line_height = body_font.get_linesize() + 2
    for index, line in enumerate(lines):
        if line:
            _text(
                screen,
                line,
                (left, content_top + index * line_height),
                body_font,
                max_width=content_width,
            )
    close_rect = pygame.Rect(card.right - 164, card.bottom - 58, 132, 38)
    _draw_button(screen, close_rect, "Close  (F1)", pygame.mouse.get_pos())
    return close_rect
