import sys
import random
import math
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from typing import List, Tuple, Optional, Any

import pygame

from settings import (
    BLACK,
    BOARD_THEMES,
    CLEAR_BLUE,
    COLS,
    GAME_TAGLINE,
    GAME_TITLE,
    HEIGHT,
    PIECES,
    ROWS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SQUARE_SIZE,
    TITLE_BG,
    WIDTH,
)
from src.board import Board
from src.board.pieces import Bishop, King, Knight, Pawn, Piece, Queen, Rook
from src.game.history import MoveRecord
from src.game.hud import draw_ai_settings, draw_game_hud, draw_quick_help
from src.game.screens import draw_endgame_screen, draw_help_screen
from src.game.text import fit_font, fit_text
from src.players import AISettings, ComputerPlayer


class Game:
    def __init__(self):
        """
        Initializes the game, sets up the display, and creates the board.
        Also sets the initial game state, including which player's turn it is.
        """
        self.screen = pygame.display.set_mode(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.FULLSCREEN
        )
        pygame.display.set_caption(GAME_TITLE)
        self.board = Board()
        self.ai_settings = AISettings.load()
        self.active_panel = None
        self.settings_controls = {}
        self.settings_theme_rect = None
        self.settings_close_rect = None
        self.help_close_rect = None
        self.hud_controls = {}
        self.settings_notice = ""
        self.selected_setting_index = 0
        self.selected_piece = None
        self.turn = "w"  # White starts
        self.flipped = False
        self.running = True
        self.return_to_menu = False
        self.restart_requested = False
        self.computer_player = None
        if not hasattr(self, "ai_executor"):
            self.ai_executor = ThreadPoolExecutor(max_workers=1)
        previous_search = getattr(self, "ai_future", None)
        if previous_search and previous_search.cancel():
            previous_search = None
        self.ai_future: Optional[Future] = previous_search
        self.ai_search_position: Optional[str] = None
        self.ai_search_color: Optional[str] = None
        self.analysis_future: Optional[Future] = None
        self.analysis_position: Optional[str] = None
        self.analysis_turn: Optional[str] = None
        self.analysis_white_score: Optional[int] = None
        self.analysis_best_move = None
        self.analysis_depth = 0
        self.analysis_nodes = 0
        self.study_notice = ""

        self.position_history = []
        self.position_counts = {}
        self.halfmove_clock = 0

        self.setup_phase()  # Call setup_phase to select game mode

    def setup_phase(self):
        """
        Display fullscreen, mouse-first mode cards with matching number shortcuts.
        """
        background = pygame.transform.scale(TITLE_BG, (WIDTH, HEIGHT))
        title_font = pygame.font.SysFont(
            "segoeui", max(32, min(76, HEIGHT // 9)), bold=True
        )
        hint_font = pygame.font.SysFont(
            "segoeui", max(14, min(22, HEIGHT // 32))
        )
        tagline_font = pygame.font.SysFont(
            "segoeui", max(14, min(22, HEIGHT // 32)), italic=True
        )
        options = (
            ("1", "Player vs Player", "Two people, one board"),
            ("2", "Player vs Computer", "Play against the handmade AI"),
            ("3", "Computer vs Computer", "Watch two local AI players"),
            ("4", "Help and controls", "Learn the mouse controls and rules"),
            ("5", "Study mode", "Play freely and analyze positions on demand"),
        )
        button_width = min(620, WIDTH - 48)
        gap = max(6, min(13, HEIGHT // 60))

        title = title_font.render(GAME_TITLE, True, (255, 255, 255))
        title_rect = title.get_rect(center=(WIDTH // 2, max(48, HEIGHT // 7)))
        subtitle = hint_font.render(
            "Choose a mode - no external chess engine required",
            True,
            (218, 225, 233),
        )
        subtitle_rect = subtitle.get_rect(
            center=(WIDTH // 2, title_rect.bottom + 16 + subtitle.get_height() // 2)
        )
        tagline = tagline_font.render(GAME_TAGLINE, True, (197, 207, 218))
        tagline_rect = tagline.get_rect(
            center=(WIDTH // 2, subtitle_rect.bottom + 12 + tagline.get_height() // 2)
        )
        footer = hint_font.render("F1 Help    Esc Quit", True, (220, 225, 233))
        footer_rect = footer.get_rect(
            center=(WIDTH // 2, HEIGHT - max(24, HEIGHT // 28))
        )

        first_y = max(
            tagline_rect.bottom + 20,
            (HEIGHT - (len(options) * 64 + (len(options) - 1) * gap)) // 2 + 55,
        )
        available_height = max(0, footer_rect.top - 16 - first_y)
        button_height = min(
            68,
            max(32, HEIGHT // 12),
            max(30, (available_height - (len(options) - 1) * gap) // len(options)),
        )
        total_height = len(options) * button_height + (len(options) - 1) * gap
        first_y = min(first_y, max(tagline_rect.bottom + 8, footer_rect.top - 16 - total_height))
        buttons = []
        button_text = []
        for index, option in enumerate(options):
            rect = pygame.Rect(
                (WIDTH - button_width) // 2,
                first_y + index * (button_height + gap),
                button_width,
                button_height,
            )
            buttons.append((rect, option))
            label = f"{option[0]}. {option[1]}"
            label_font = fit_font(
                label,
                rect.width - 36,
                max(14, min(24, button_height // 3)),
                12,
                True,
            )
            description_font = fit_font(
                option[2],
                rect.width - 48,
                max(12, min(18, button_height // 4)),
                11,
            )
            button_text.append(
                (
                    label_font.render(
                        fit_text(label, label_font, rect.width - 36),
                        True,
                        (255, 255, 255),
                    ),
                    description_font.render(
                        fit_text(option[2], description_font, rect.width - 48),
                        True,
                        (197, 207, 218),
                    ),
                )
            )

        running = True
        clock = pygame.time.Clock()
        while running:
            self.screen.blit(background, (0, 0))
            self.screen.blit(title, title_rect)
            self.screen.blit(subtitle, subtitle_rect)
            self.screen.blit(tagline, tagline_rect)
            for index, (rect, _) in enumerate(buttons):
                label_surface, desc_surface = button_text[index]
                hovered = rect.collidepoint(pygame.mouse.get_pos())
                fill = (61, 82, 101) if hovered else (37, 48, 60)
                pygame.draw.rect(self.screen, fill, rect, border_radius=12)
                pygame.draw.rect(
                    self.screen,
                    (125, 165, 203) if hovered else (82, 100, 118),
                    rect,
                    width=2 if hovered else 1,
                    border_radius=12,
                )
                self.screen.blit(
                    label_surface,
                    (rect.x + 18, rect.y + 4),
                )
                self.screen.blit(
                    desc_surface,
                    (rect.x + 24, rect.bottom - desc_surface.get_height() - 4),
                )
            self.screen.blit(footer, footer_rect)
            pygame.display.flip()
            clock.tick(60)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        raise SystemExit
                    if event.key == pygame.K_F1:
                        self.game_mode = "help"
                        running = False
                    elif pygame.K_1 <= event.key <= pygame.K_5:
                        self.game_mode = ("pvp", "pvc", "cvc", "help", "study")[
                            event.key - pygame.K_1
                        ]
                        running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for rect, option in buttons:
                        if rect.collidepoint(event.pos):
                            self.game_mode = {
                                "Player vs Player": "pvp",
                                "Player vs Computer": "pvc",
                                "Computer vs Computer": "cvc",
                                "Help and controls": "help",
                                "Study mode": "study",
                            }[option[1]]
                            running = False

    def choose_color_menu(self, screen) -> Tuple[str, str]:
        """
        Displays an in-game menu for the player to choose their color or choose a random option.

        Args:
            screen (pygame.Surface): The game display surface.

        Returns:
            Tuple[str, str]: A tuple containing (player_color, computer_color)
                            where each is either "w" or "b".
        """
        background = pygame.transform.scale(TITLE_BG, (WIDTH, HEIGHT))

        font = pygame.font.SysFont(
            "segoeui", max(24, min(44, HEIGHT // 16)), bold=True
        )
        title_font = pygame.font.SysFont(
            "segoeui", max(36, min(58, HEIGHT // 13)), bold=True
        )
        hint_font = pygame.font.SysFont("segoeui", 18)
        button_width = min(320, (WIDTH - 72) // 2)
        button_height = max(64, min(92, HEIGHT // 8))
        center_x = WIDTH // 2
        top_y = HEIGHT // 2 - button_height
        white_button = pygame.Rect(
            center_x - button_width - 12, top_y, button_width, button_height
        )
        black_button = pygame.Rect(
            center_x + 12, top_y, button_width, button_height
        )
        random_button = pygame.Rect(
            center_x - button_width // 2,
            top_y + button_height + 24,
            button_width,
            button_height,
        )

        running = True
        player_color = None

        clock = pygame.time.Clock()
        while running:
            screen.blit(background, (0, 0))
            title_surface = title_font.render(
                "Choose your color", True, (255, 255, 255)
            )
            screen.blit(title_surface, title_surface.get_rect(center=(center_x, top_y - 58)))
            mouse_pos = pygame.mouse.get_pos()

            for rect, label in (
                (white_button, "1  Play as White"),
                (black_button, "2  Play as Black"),
                (random_button, "3  Random color"),
            ):
                hovered = rect.collidepoint(mouse_pos)
                pygame.draw.rect(
                    screen,
                    (72, 94, 115) if hovered else (235, 239, 243),
                    rect,
                    border_radius=12,
                )
                pygame.draw.rect(
                    screen,
                    (133, 178, 215) if hovered else (104, 119, 135),
                    rect,
                    width=2,
                    border_radius=12,
                )
                text = font.render(
                    label, True, (255, 255, 255) if hovered else (37, 45, 54)
                )
                screen.blit(text, text.get_rect(center=rect.center))
            hint = hint_font.render(
                "Backspace returns to the mode menu", True, (230, 235, 240)
            )
            screen.blit(hint, hint.get_rect(center=(center_x, random_button.bottom + 35)))

            pygame.display.flip()
            clock.tick(60)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    exit()

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        raise SystemExit

                    elif event.key == pygame.K_BACKSPACE:
                        self.return_to_menu = True
                        return "w", "b"
                    elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                        player_color = {
                            pygame.K_1: "w",
                            pygame.K_2: "b",
                            pygame.K_3: random.choice(["w", "b"]),
                        }[event.key]
                        running = False

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if white_button.collidepoint(pos):
                        player_color = "w"
                        running = False
                    elif black_button.collidepoint(pos):
                        player_color = "b"
                        running = False
                    elif random_button.collidepoint(pos):
                        player_color = random.choice(["w", "b"])
                        running = False

        # Computer gets the opposite color.
        computer_color = "w" if player_color == "b" else "b"
        return player_color, computer_color

    def display_help(self):
        """
        Displays a help screen with instructions for the user on how to play the game.
        The screen provides key controls and rules, and waits for user input to return to the main menu.
        """
        draw_help_screen(self.screen, WIDTH, HEIGHT)

        # Wait for the user to press any key to return to the main menu
        waiting = True
        clock = pygame.time.Clock()
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    waiting = False  # Exit help screen when a key is pressed
                    if event.key == pygame.K_ESCAPE:
                        pygame.quit()
                        raise SystemExit
                    self.return_to_menu = True
                    self.running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.return_to_menu = True
                    self.running = False
            clock.tick(30)

    def undo_move(self):
        """
        Undoes the most recent move made during the game.
        Restores the board to the state before the last move and reverts any captured pieces.
        Also switches the turn back to the other player.
        """
        self.clear_analysis_result()
        self.study_notice = ""
        if self.move_history:
            last_move = self.move_history.pop()

            # Undo the move
            piece = last_move["piece"]
            start_row, start_col = last_move["start"]
            end_row, end_col = last_move["end"]
            captured_piece = last_move["captured"]
            was_en_passant = last_move.get(
                "en_passant", False
            )  # Check if en passant happened
            was_castling = last_move.get("castling", None)  # Check if castling happened
            was_promotion = last_move.get("promotion", False)
            king_moved = last_move.get("king_moved", None)
            rook_moved = last_move.get("rook_moved", None)
            saved_halfmove = last_move.get("halfmove_clock", 0)
            pos_key = last_move.get("pos_key")

            # Remove position from history
            if pos_key in self.position_counts:
                self.position_counts[pos_key] -= 1
                if self.position_counts[pos_key] == 0:
                    del self.position_counts[pos_key]

            if self.position_history:
                self.position_history.pop()

            if was_castling == "kingside":
                self.board.board[start_row][start_col] = piece  # Restore the king
                self.board.board[end_row][6] = None  # Clear the castled king's position

                if self.board.board[start_row][5]:  # Ensure there's a rook to move
                    self.board.board[start_row][7] = self.board.board[start_row][
                        5
                    ]  # Move the rook back
                    self.board.board[start_row][5] = None  # Clear its previous position
                    self.board.board[start_row][
                        7
                    ].col = 7  # Restore rook's original column

                    self.board.king_moved[piece.color] = False
                    self.board.rook_moved[f"{piece.color}_kingside"] = False

            elif was_castling == "queenside":
                self.board.board[start_row][start_col] = piece  # Restore the king
                self.board.board[end_row][2] = None  # Clear the castled king's position

                if self.board.board[start_row][3]:  # Ensure there's a rook to move
                    self.board.board[start_row][0] = self.board.board[start_row][
                        3
                    ]  # Move the rook back
                    self.board.board[start_row][3] = None  # Clear its previous position
                    self.board.board[start_row][
                        0
                    ].col = 0  # Restore rook's original column

                    self.board.king_moved[piece.color] = False
                    self.board.rook_moved[f"{piece.color}_queenside"] = False

            else:
                # Place the piece back to its start position
                self.board.board[start_row][start_col] = piece
                self.board.board[end_row][end_col] = None  # Clear the end position

                if was_en_passant and captured_piece:
                    # If en passant, restore the captured pawn at its original square
                    captured_row = end_row + 1 if piece.color == "w" else end_row - 1
                    self.board.board[captured_row][
                        end_col
                    ] = captured_piece  # Restore the pawn

                else:
                    # Normal capture: restore the captured piece in its original position
                    if captured_piece:
                        self.board.board[end_row][end_col] = captured_piece

            if was_promotion:
                # Restore the pawn instead of the promoted piece
                self.board.board[start_row][start_col] = Pawn(
                    start_row, start_col, piece.color
                )

            # Update the piece's row and col
            piece.row = start_row
            piece.col = start_col

            # Update the king and rook moved flags
            if isinstance(piece, King) and king_moved:
                if piece.color == "w":
                    self.board.white_king = (start_row, start_col)
                else:
                    self.board.black_king = (start_row, start_col)

            # Restore the king and rook moved flags
            if king_moved:
                self.board.king_moved = king_moved
            if rook_moved:
                self.board.rook_moved = rook_moved

            # Restore halfmove clock
            self.halfmove_clock = saved_halfmove

            # Switch the turn back
            self.turn = "b" if self.turn == "w" else "w"

            # Add this move to the future moves stack
            self.future_moves.append(last_move)

            previous_move = self.get_last_move()
            self.board.last_move = previous_move if previous_move[0] else None
            if self.board.last_move:
                (
                    self.last_move_piece,
                    self.last_move_start,
                    self.last_move_end,
                ) = self.board.last_move
            else:
                self.last_move_piece = None
                self.last_move_start = (-1, -1)
                self.last_move_end = (-1, -1)

    def undo_turn(self):
        """
        Undo in PVC.
        - If AI has already moved, undo both (AI + player).
        - If AI hasn't moved yet, undo only the player's move.
        """
        if not self.move_history:
            return

        if self.ai_moved:
            # Undo AI's move first
            self.undo_move()
            # Undo player's move
            if self.move_history:
                self.undo_move()
            self.redo_turn_moves = 2
            # Reset AI moved flag
            self.ai_moved = False
        else:
            # Only player's move to undo
            self.undo_move()
            self.redo_turn_moves = 1

    def advance_move(self):
        """ "
        Redoes a previously undone move by applying it to the board.
        Handles the restoration of captured pieces, en passant, and castling if necessary.
        Switches the turn back to the correct player after advancing the move.
        """
        self.clear_analysis_result()
        self.study_notice = ""
        if self.future_moves:
            next_move = self.future_moves.pop()

            # Apply the move (advance it)
            piece = next_move["piece"]
            start_row, start_col = next_move["start"]
            end_row, end_col = next_move["end"]
            captured_piece = next_move["captured"]
            was_en_passant = next_move.get("en_passant", False)
            was_castling = next_move.get("castling", None)
            was_promotion = next_move.get("promotion", False)
            saved_halfmove = next_move.get("halfmove_clock", 0)

            # Move the piece to its new position
            self.board.board[end_row][end_col] = piece
            self.board.board[start_row][start_col] = None  # Clear the old position

            if was_en_passant:
                # Remove the captured pawn (which was not on end_row, but one row behind)
                captured_row = end_row + 1 if piece.color == "w" else end_row - 1
                self.board.board[captured_row][
                    end_col
                ] = None  # Remove en passant captured pawn

            # Handle castling
            elif was_castling:
                if was_castling == "kingside":
                    self.board.board[end_row][6] = piece  # Move the king
                    self.board.board[start_row][
                        start_col
                    ] = None  # Clear old king position

                    self.board.board[end_row][5] = self.board.board[end_row][
                        7
                    ]  # Move the rook
                    self.board.board[end_row][7] = None  # Clear old rook position
                    self.board.board[end_row][5].col = 5

                elif was_castling == "queenside":
                    self.board.board[end_row][2] = piece  # Move the king
                    self.board.board[start_row][
                        start_col
                    ] = None  # Clear old king position

                    self.board.board[end_row][3] = self.board.board[end_row][
                        0
                    ]  # Move the rook
                    self.board.board[end_row][0] = None  # Clear old rook position
                    self.board.board[end_row][3].col = 3

            # Handle promotion
            if was_promotion:
                self.board.board[end_row][end_col] = self.ask_promotion_choice(
                    piece, (end_row, end_col)
                )

            # Update the piece's row and col
            piece.row = end_row
            piece.col = end_col

            # Reapply counters and castling rights for the redone move.
            if isinstance(piece, Pawn) or captured_piece is not None:
                self.halfmove_clock = 0
            else:
                self.halfmove_clock = saved_halfmove + 1

            if isinstance(piece, King):
                self.board.king_moved[piece.color] = True
                if piece.color == "w":
                    self.board.white_king = (end_row, end_col)
                else:
                    self.board.black_king = (end_row, end_col)
                if was_castling:
                    self.board.rook_moved[f"{piece.color}_{was_castling}"] = True

            if isinstance(piece, Rook):
                self.board.mark_rook_moved(piece.color, (start_row, start_col))
            if isinstance(captured_piece, Rook):
                self.board.mark_rook_moved(captured_piece.color, (end_row, end_col))

            # Switch the turn
            self.turn = "b" if self.turn == "w" else "w"

            # Add this move back to the move history
            self.move_history.append(next_move)

            # Recompute current position key
            self.board.last_move = (piece, (start_row, start_col), (end_row, end_col))
            self.last_move_piece = piece
            self.last_move_start = (start_row, start_col)
            self.last_move_end = (end_row, end_col)
            current_key = self.get_position_key()
            self.position_history.append(current_key)
            self.position_counts[current_key] = (
                self.position_counts.get(current_key, 0) + 1
            )

    def redo_turn(self):
        """
        Redo in PVC.
        - If AI had already moved before the undo, redo both (player + AI).
        - If AI hadn't moved yet, redo only the player's move.
        """
        if not self.future_moves:
            return

        moves_to_redo = self.redo_turn_moves or 1
        for _ in range(moves_to_redo):
            if self.future_moves:
                self.advance_move()
        self.ai_moved = moves_to_redo == 2
        self.redo_turn_moves = 0

    def ask_promotion_choice(self, pawn: Pawn, end_move: Tuple[int, int]) -> Piece:
        """
        Opens a promotion menu next to the game window, showing promotion choices without covering the board.
        Highlights a piece only when hovered.
        """
        choices = ["q", "r", "b", "n"]  # Possible promotions
        piece_classes = {"q": Queen, "r": Rook, "b": Bishop, "n": Knight}

        # Get piece images
        piece_images = {choice: PIECES[f"{pawn.color}{choice}"] for choice in choices}

        menu_y = HEIGHT // 2 - (SQUARE_SIZE // 2)  # Centered vertically
        menu_x = (WIDTH // 2) - (2 * SQUARE_SIZE)  # Centered horizontally

        # Create button rects
        button_rects = []
        for i, choice in enumerate(choices):
            rect = pygame.Rect(
                menu_x + i * SQUARE_SIZE, menu_y, SQUARE_SIZE, SQUARE_SIZE
            )
            button_rects.append((rect, choice))

        clock = pygame.time.Clock()
        while True:

            mouse_pos = pygame.mouse.get_pos()

            for rect, choice in button_rects:
                if rect.collidepoint(mouse_pos):
                    pygame.draw.rect(
                        self.screen, CLEAR_BLUE, rect, border_radius=10
                    )  # Highlight only when hovered

                else:
                    pygame.draw.rect(
                        self.screen, BLACK, rect, border_radius=10
                    )  # Default color

                self.screen.blit(piece_images[choice], (rect.x, rect.y))  # Draw pieces

            pygame.display.flip()
            clock.tick(60)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    raise SystemExit
                if event.type == pygame.MOUSEBUTTONDOWN:
                    for rect, choice in button_rects:
                        if rect.collidepoint(event.pos):
                            return piece_classes[choice](
                                end_move[0], end_move[1], pawn.color
                            )

    def initialize_game_state(self) -> None:
        """
        Initializes game state variables to their default values.

        This includes clearing move and future move histories, resetting UI flags,
        and setting initial last move values.
        """
        self.move_history: List[MoveRecord] = []
        self.future_moves: List[MoveRecord] = []
        self.selected_piece = None
        self.show_valid_moves: bool = True
        self.active_panel = None
        self.settings_controls = {}
        self.settings_theme_rect = None
        self.settings_close_rect = None
        self.help_close_rect = None
        self.settings_notice = ""
        self.selected_setting_index = 0
        self.hud_controls = {}
        if not hasattr(self, "analysis_future"):
            self.analysis_future = None
        self.dragging_piece: bool = False
        self.offset_x: int = 0
        self.offset_y: int = 0
        self.last_move_piece = None
        self.last_move_start: Tuple[int, int] = (-1, -1)
        self.last_move_end: Tuple[int, int] = (-1, -1)
        self.was_there_enemy: bool = False
        self.ai_moved: bool = False
        self.redo_turn_moves = 0
        initial_position = self.get_position_key()
        self.position_history = [initial_position]
        self.position_counts = {initial_position: 1}
        self.analysis_white_score = None
        self.analysis_best_move = None
        self.analysis_depth = 0
        self.analysis_nodes = 0
        self.study_notice = ""

    def draw_board_and_pieces(self) -> None:
        """
        Renders the board and all pieces onto the screen.

        First, it draws the board, then highlights valid moves if a piece is selected.
        If a piece is being dragged, it draws the piece at the current mouse position.
        Finally, it highlights the last move made.
        """
        self.hud_controls = draw_game_hud(
            self.screen,
            self.board,
            self.turn,
            self.game_mode,
            self.move_history,
            bool(self.ai_future and not self.ai_future.done()),
            self.flipped,
            self.analysis_white_score,
            self.analysis_best_move,
            self.analysis_depth,
            self.analysis_nodes,
            bool(self.analysis_future and not self.analysis_future.done()),
            self.study_notice,
        )
        self.board.draw(self.screen, self.flipped)
        if self.game_mode == "study" and self.analysis_best_move:
            self.draw_analysis_suggestion()

        if self.selected_piece:
            if self.show_valid_moves:
                self.board.highlight_valid_moves(
                    self.screen,
                    self.selected_piece,
                    (self.last_move_piece, self.last_move_start, self.last_move_end),
                    flipped=self.flipped,
                )

            if self.dragging_piece:
                temp_row, temp_col = self.selected_piece.row, self.selected_piece.col

                # Convert to flipped screen coords
                screen_x, screen_y = self.board.to_screen_coords(
                    temp_row, temp_col, self.flipped
                )

                # ✅ Use flipped row/col for correct square color
                square_color = self.board.get_square_color(
                    temp_row, temp_col, self.flipped
                )

                pygame.draw.rect(
                    self.screen,
                    square_color,
                    (screen_x, screen_y, SQUARE_SIZE, SQUARE_SIZE),
                )

                mouse_x, mouse_y = pygame.mouse.get_pos()
                self.screen.blit(
                    self.selected_piece.image,
                    (mouse_x - self.offset_x, mouse_y - self.offset_y),
                )

        self.board.highlight_last_move(
            self.screen,
            (self.last_move_start, self.last_move_end),
            self.was_there_enemy,
            flipped=self.flipped,
        )
        if self.active_panel == "settings":
            (
                self.settings_controls,
                self.settings_theme_rect,
                self.settings_close_rect,
            ) = draw_ai_settings(
                self.screen,
                self.ai_settings,
                self.selected_setting_index,
                self.board.theme,
                self.settings_notice,
            )
        elif self.active_panel == "help":
            self.help_close_rect = draw_quick_help(self.screen)

    def draw_analysis_suggestion(self) -> None:
        """Mark the source and destination of the study engine's suggested move."""
        start, end = self.analysis_best_move
        start_x, start_y = self.board.to_screen_coords(*start, self.flipped)
        end_x, end_y = self.board.to_screen_coords(*end, self.flipped)
        color = (54, 158, 238)
        thickness = max(3, SQUARE_SIZE // 24)
        for x, y in ((start_x, start_y), (end_x, end_y)):
            pygame.draw.rect(
                self.screen,
                color,
                pygame.Rect(x + 2, y + 2, SQUARE_SIZE - 4, SQUARE_SIZE - 4),
                width=thickness,
                border_radius=8,
            )

        origin = (start_x + SQUARE_SIZE // 2, start_y + SQUARE_SIZE // 2)
        destination = (end_x + SQUARE_SIZE // 2, end_y + SQUARE_SIZE // 2)
        pygame.draw.line(self.screen, color, origin, destination, thickness)
        angle = math.atan2(
            destination[1] - origin[1], destination[0] - origin[0]
        )
        head_length = max(12, SQUARE_SIZE // 4)
        head_width = max(8, SQUARE_SIZE // 6)
        base_x = destination[0] - head_length * math.cos(angle)
        base_y = destination[1] - head_length * math.sin(angle)
        points = (
            destination,
            (
                int(base_x + head_width * math.sin(angle)),
                int(base_y - head_width * math.cos(angle)),
            ),
            (
                int(base_x - head_width * math.sin(angle)),
                int(base_y + head_width * math.cos(angle)),
            ),
        )
        pygame.draw.polygon(self.screen, color, points)

    def handle_events(self) -> None:
        """
        Processes all user input events (mouse, keyboard, and quit events).

        Delegates mouse down, motion, up, and keypress events to their respective handlers.
        """
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                self.handle_mouse_down(event)

            elif event.type == pygame.MOUSEMOTION:
                self.handle_mouse_motion()

            elif event.type == pygame.MOUSEBUTTONUP:
                self.handle_mouse_up(event)

            elif event.type == pygame.KEYDOWN:
                self.handle_key_press(event)

    def handle_mouse_down(self, event: pygame.event.Event) -> None:
        """
        Handles mouse button press events.

        Determines the board square where the click occurred and, if a piece of the current
        turn's color is present, starts dragging that piece.

        Args:
            event (pygame.event.Event): The mouse button down event.
        """
        if event.button != 1:
            return

        if self.active_panel == "settings":
            if self.settings_close_rect and self.settings_close_rect.collidepoint(
                event.pos
            ):
                self.active_panel = None
                return
            for field, rects in self.settings_controls.items():
                if rects[0].collidepoint(event.pos):
                    self.adjust_ai_setting(field, -1)
                    return
                if rects[1].collidepoint(event.pos):
                    self.adjust_ai_setting(field, 1)
                    return
            if self.settings_theme_rect and self.settings_theme_rect.collidepoint(
                event.pos
            ):
                self.cycle_board_theme()
            return

        if self.active_panel == "help":
            if self.help_close_rect and self.help_close_rect.collidepoint(event.pos):
                self.active_panel = None
            return

        for action, rect in self.hud_controls.items():
            if rect.collidepoint(event.pos):
                self.activate_hud_action(action)
                return

        # If it's AI's turn, ignore board clicks.
        if (
            self.game_mode == "pvc"
            and self.computer_player
            and self.turn == self.computer_player.color
        ):
            return
        if self.game_mode == "cvc":  # In CVC no human input at all
            return

        x, y = event.pos
        row, col = self.board.from_screen_coords(x, y, self.flipped)
        if not (0 <= row < ROWS and 0 <= col < COLS):
            return

        piece = self.board.board[row][col]

        if self.selected_piece:
            valid_moves = self.selected_piece.valid_moves(
                self.board,
                (self.last_move_piece, self.last_move_start, self.last_move_end),
            )
            if (row, col) in valid_moves:
                self.perform_move(row, col)
                self.selected_piece = None
                self.dragging_piece = False
                return

        if piece and piece.color == self.turn:
            self.selected_piece = piece
            self.dragging_piece = True

            # ✅ Use to_screen_coords so offsets are correct when flipped
            square_x, square_y = self.board.to_screen_coords(row, col, self.flipped)
            self.offset_x = x - square_x
            self.offset_y = y - square_y

    def handle_mouse_motion(self) -> None:
        """Handles mouse movement while dragging a piece."""
        if self.dragging_piece and self.selected_piece:
            mouse_x, mouse_y = pygame.mouse.get_pos()
            self.screen.blit(
                self.selected_piece.image,
                (mouse_x - self.offset_x, mouse_y - self.offset_y),
            )

    def handle_mouse_up(self, event: pygame.event.Event) -> None:
        """
        Handles mouse button release events (dropping a piece).

        If the drop location is a valid move for the selected piece, the move is performed;
        otherwise, the piece is returned to its original square.

        Args:
            event (pygame.event.Event): The mouse button up event.
        """
        if event.button != 1:
            return
        if not self.dragging_piece:
            return

        x, y = event.pos
        row, col = self.board.from_screen_coords(x, y, self.flipped)
        if not (0 <= row < ROWS and 0 <= col < COLS):
            self.dragging_piece = False
            self.selected_piece = None
            return

        if self.selected_piece:
            origin = (self.selected_piece.row, self.selected_piece.col)
            if (row, col) == origin:
                self.dragging_piece = False
                return
            if (row, col) in self.selected_piece.valid_moves(
                self.board,
                (self.last_move_piece, self.last_move_start, self.last_move_end),
            ):
                self.perform_move(row, col)

        self.dragging_piece = False
        self.selected_piece = None

    def get_last_move(self) -> Tuple[Optional[Any], Tuple[int, int], Tuple[int, int]]:
        """
        Retrieves details of the most recent move from the move history.

        Returns:
            A tuple containing:
                - The piece that made the last move (or None if no moves have been made),
                - The starting position (row, col) of the last move,
                - The ending position (row, col) of the last move.
        """
        if len(self.move_history) > 0:
            last_move = self.move_history[-1]
            return last_move["piece"], last_move["start"], last_move["end"]
        return None, (0, 0), (0, 0)

    def get_captured_piece(
        self,
        piece: Any,
        row: int,
        col: int,
        prev_piece: Any,
        prev_start: Tuple[int, int],
        prev_end: Tuple[int, int],
    ) -> Optional[Any]:
        """
        Determines if a capture occurred during a move.

        This method checks:
          1. Normal capture: If the destination square (row, col) is occupied.
          2. En passant: If the move qualifies as an en passant capture.

        Args:
            piece: The piece being moved.
            row (int): The destination row.
            col (int): The destination column.
            prev_piece: The piece involved in the previous move.
            prev_start (Tuple[int, int]): The starting position of the previous move.
            prev_end (Tuple[int, int]): The ending position of the previous move.

        Returns:
            The captured piece if one was captured; otherwise, None.
        """
        if self.board.board[row][col]:
            return self.board.board[row][col]

        if self.board.is_en_passant(
            piece,
            (piece.row, piece.col),
            (row, col),
            (prev_piece, prev_start, prev_end),
        ):
            return self.board.board[prev_end[0]][prev_end[1]]
        return None

    def get_position_key(self) -> str:
        """
        Generate a key that uniquely identifies the current position for repetition checks.
        Includes: piece placement, turn, castling rights, and en passant (if valid).
        """
        return self.board.position_key(self.turn)

    def clear_analysis_result(self) -> None:
        """Discard any displayed evaluation after the live position changes."""
        self.analysis_white_score = None
        self.analysis_best_move = None
        self.analysis_depth = 0
        self.analysis_nodes = 0

    def check_game_status(self) -> None:
        """
        Checks for game-ending conditions (checkmate or stalemate).

        If either condition is met, the board is redrawn, the game loop is terminated,
        and the endgame message is displayed.
        """
        status = self.board.get_game_status(self.turn)
        message = None
        if status == "checkmate":
            message = "Checkmate"
        elif status == "stalemate":
            message = "Draw"
        elif self.check_threefold_repetition():
            message = "Draw by repetition"
        elif self.fifty_move_rule():
            message = "Draw by 50-move rule"

        if message:
            if self.game_mode == "study":
                if message == "Checkmate":
                    winner = "White" if self.turn == "b" else "Black"
                    self.study_notice = f"Checkmate - {winner} wins"
                else:
                    self.study_notice = message
                return

            self.board.draw(self.screen, self.flipped)
            self.running = False
            self.endgame(message, self.turn)
            return

        self.study_notice = "Check" if status == "check" else ""

    def adjust_ai_setting(self, field: str, direction: int) -> None:
        """Adjust one validated setting and immediately persist the new values."""
        lower, upper = AISettings.RANGES[field]
        step = AISettings.STEPS[field]
        value = getattr(self.ai_settings, field) + direction * step
        value = max(lower, min(upper, value))
        if field == "max_depth":
            value = int(value)
        else:
            value = round(value, 2 if field == "time_limit" else 1)
        if value == getattr(self.ai_settings, field):
            return

        self.ai_settings = replace(self.ai_settings, **{field: value})
        try:
            self.ai_settings.save()
        except OSError as error:
            self.settings_notice = f"Could not save settings: {error}"
        else:
            self.settings_notice = "Settings saved to your user configuration."

    def cycle_board_theme(self) -> None:
        """Select the next bundled board palette."""
        themes = tuple(BOARD_THEMES)
        current_index = themes.index(self.board.theme)
        self.board.theme = themes[(current_index + 1) % len(themes)]

    def activate_hud_action(self, action: str) -> None:
        """Handle the board-side buttons using the same behavior as hotkeys."""
        if action == "help":
            self.active_panel = "help"
        elif action == "settings":
            self.active_panel = "settings"
            self.selected_setting_index = 0
        elif action == "flip":
            self.flipped = not self.flipped
        elif action == "hints":
            self.show_valid_moves = not self.show_valid_moves
        elif action == "analyze" and self.game_mode == "study":
            self.start_position_analysis()

    def handle_key_press(self, event: pygame.event.Event) -> None:
        """
        Processes keypress events and executes corresponding game actions.

        Supported keys:
          - Escape: Exit the game.
          - Backspace: Go back to the game menu.
          - Return: Restart the game.
          - Z: Surrender.
          - S: Toggle showing valid moves.
          - C: Undo the last move.
          - V: Redo the previously undone move.

        Args:
            event (pygame.event.Event): The keypress event.
        """
        if self.active_panel == "settings":
            if event.key in (pygame.K_ESCAPE, pygame.K_o):
                self.active_panel = None
            elif event.key == pygame.K_UP:
                self.selected_setting_index = max(0, self.selected_setting_index - 1)
            elif event.key == pygame.K_DOWN:
                self.selected_setting_index = min(4, self.selected_setting_index + 1)
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                field = (
                    "max_depth",
                    "time_limit",
                    "material_weight",
                    "positional_weight",
                    "pawn_structure_weight",
                )[self.selected_setting_index]
                self.adjust_ai_setting(
                    field, -1 if event.key == pygame.K_LEFT else 1
                )
            elif event.key == pygame.K_t:
                self.cycle_board_theme()
            return

        if self.active_panel == "help":
            if event.key in (pygame.K_ESCAPE, pygame.K_F1, pygame.K_RETURN):
                self.active_panel = None
            return

        if event.key == pygame.K_ESCAPE:
            # Quit the whole game
            pygame.quit()
            sys.exit()

        elif event.key == pygame.K_o:
            self.active_panel = "settings"
            self.selected_setting_index = 0

        elif event.key == pygame.K_F1:
            self.active_panel = "help"

        elif event.key == pygame.K_f:
            self.flipped = not self.flipped

        elif event.key == pygame.K_BACKSPACE:
            self.return_to_menu = True
            self.running = False

        elif event.key == pygame.K_RETURN:
            self.restart_requested = True
            self.running = False

        elif event.key == pygame.K_z:
            message = f'{"White" if self.turn == "w" else "Black"} Surrender!'
            self.running = False
            self.endgame(message, self.turn)

        elif event.key == pygame.K_s:
            self.show_valid_moves = not self.show_valid_moves

        elif event.key == pygame.K_c:
            if self.game_mode == "pvc":
                self.undo_turn()
            else:
                self.undo_move()

        elif event.key == pygame.K_v:
            if self.game_mode == "pvc":
                self.redo_turn()
            else:
                self.advance_move()

    def perform_move(self, row: int, col: int) -> None:
        """Apply the selected human move through the shared move-history path."""
        piece = self.selected_piece
        if piece is None:
            raise RuntimeError("Cannot apply a human move without a selected piece")
        self._apply_move(
            piece,
            (piece.row, piece.col),
            (row, col),
            interactive_promotion=True,
        )

    def _apply_move(
        self,
        piece: Piece,
        start: Tuple[int, int],
        end: Tuple[int, int],
        interactive_promotion: bool,
    ) -> None:
        """Apply one legal move and update shared history, counters, and status."""
        previous_move = self.get_last_move()
        last_move = (previous_move[0], previous_move[1], previous_move[2])
        if end not in piece.valid_moves(self.board, last_move):
            raise RuntimeError(f"Attempted illegal move: {start} to {end}")

        self.future_moves.clear()
        self.redo_turn_moves = 0
        self.clear_analysis_result()
        self.study_notice = ""

        was_en_passant = self.board.is_en_passant(piece, start, end, last_move)
        captured_piece = self.get_captured_piece(
            piece, end[0], end[1], *previous_move
        )
        self.was_there_enemy = captured_piece is not None
        castling_move = isinstance(piece, King) and self.board.is_castle(
            piece, start, end
        )
        promotion_move = isinstance(piece, Pawn) and end[0] in (0, 7)
        king_moved = self.board.king_moved.copy()
        rook_moved = self.board.rook_moved.copy()
        saved_halfmove = self.halfmove_clock

        if isinstance(piece, Pawn) or captured_piece is not None:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1

        self.board.move_piece(
            piece,
            start,
            end,
            last_move,
            self if interactive_promotion else None,
        )
        self.turn = "b" if self.turn == "w" else "w"

        position_key = self.get_position_key()
        self.position_history.append(position_key)
        self.position_counts[position_key] = (
            self.position_counts.get(position_key, 0) + 1
        )
        self.move_history.append(
            {
                "piece": piece,
                "start": start,
                "end": end,
                "captured": captured_piece,
                "en_passant": was_en_passant,
                "castling": castling_move,
                "king_moved": king_moved,
                "rook_moved": rook_moved,
                "promotion": promotion_move,
                "halfmove_clock": saved_halfmove,
                "pos_key": position_key,
            }
        )

        self.last_move_piece = piece
        self.last_move_start = start
        self.last_move_end = end

        if self.game_mode == "cvc":
            self.computer_player = (
                self.computer_white if self.turn == "w" else self.computer_black
            )
        elif self.game_mode == "pvc" and self.computer_player:
            self.ai_moved = not interactive_promotion

        self.check_game_status()

    def start_computer_search(self) -> None:
        """Search a private board copy so the Pygame event loop can keep running."""
        if self.ai_future or not self.computer_player:
            return
        if self.turn != self.computer_player.color:
            return

        self.computer_player.settings = self.ai_settings
        search_board = self.board.clone()
        self.ai_search_position = self.board.position_key(self.turn)
        self.ai_search_color = self.computer_player.color
        self.ai_future = self.ai_executor.submit(
            self.computer_player.get_best_move, search_board
        )

    def start_position_analysis(self) -> None:
        """Analyze a cloned study position without blocking Pygame input or drawing."""
        if self.game_mode != "study" or (
            self.analysis_future and not self.analysis_future.done()
        ):
            return
        if self.analysis_future:
            self.finish_position_analysis()

        self.analysis_white_score = None
        self.analysis_best_move = None
        self.analysis_depth = 0
        self.analysis_nodes = 0
        self.analysis_turn = self.turn
        self.analysis_position = self.board.position_key(self.turn)
        analyzer = ComputerPlayer(self.turn, self.ai_settings)
        self.analysis_future = self.ai_executor.submit(
            analyzer.analyze, self.board.clone()
        )

    def finish_position_analysis(self) -> None:
        """Publish a study result only if its analyzed position is still current."""
        if not self.analysis_future or not self.analysis_future.done():
            return

        future = self.analysis_future
        self.analysis_future = None
        result = future.result()
        if (
            self.turn != self.analysis_turn
            or self.board.position_key(self.turn) != self.analysis_position
        ):
            return

        self.analysis_white_score = (
            result.score if self.analysis_turn == "w" else -result.score
        )
        self.analysis_best_move = result.move
        self.analysis_depth = result.depth
        self.analysis_nodes = result.nodes

    def finish_computer_search(self) -> None:
        """Apply a completed search only if the live game still matches its snapshot."""
        if not self.ai_future or not self.ai_future.done():
            return

        future = self.ai_future
        self.ai_future = None
        move = future.result()
        if (
            self.turn != self.ai_search_color
            or self.board.position_key(self.turn) != self.ai_search_position
        ):
            return
        if move is None:
            self.check_game_status()
            if self.running:
                raise RuntimeError("AI found no move in a position with legal moves")
            return
        self.computer_move(move)

    def shutdown(self) -> None:
        """Stop background search work during application shutdown."""
        future = self.ai_future
        analysis_future = self.analysis_future
        cancelled = future.cancel() if future else False
        analysis_cancelled = analysis_future.cancel() if analysis_future else False
        self.ai_executor.shutdown(wait=True, cancel_futures=True)
        if future and not cancelled:
            future.result()
        if analysis_future and not analysis_cancelled:
            analysis_future.result()

    def computer_move(
        self,
        move: Optional[Tuple[Tuple[int, int], Tuple[int, int]]] = None,
    ) -> None:
        """Validate and apply the computer's move through the shared move path."""
        player = self.computer_player
        if not player or self.turn != player.color:
            return
        if self.game_mode == "pvc" and self.ai_moved:
            return

        if move is None:
            move = player.get_best_move(self.board)
        if move is None:
            return

        start, end = move
        piece = self.board.board[start[0]][start[1]]
        if piece is None:
            raise RuntimeError("AI returned a move from an empty square")
        self._apply_move(piece, start, end, interactive_promotion=False)

    def reset_match(self) -> None:
        """Create a fresh position and discard any result from a previous search."""
        if self.ai_future and self.ai_future.cancel():
            self.ai_future = None
        if self.analysis_future and self.analysis_future.cancel():
            self.analysis_future = None
        self.ai_search_position = None
        self.ai_search_color = None
        self.analysis_position = None
        self.analysis_turn = None
        theme = self.board.theme
        self.board = Board()
        self.board.theme = theme
        self.turn = "w"
        self.selected_piece = None
        self.computer_player = None
        self.flipped = False
        self.halfmove_clock = 0
        self.position_history = []
        self.position_counts = {}
        self.initialize_game_state()

    def run(self, mode: str) -> None:
        """
        Runs the main game loop.

        This function manages:
        - The game setup and initial mode selection.
        - The continuous rendering of the board.
        - Handling user inputs and AI moves.
        - Running AI vs AI when in 'cvc' mode.

        Args:
            mode (str): The game mode ('help', 'pvp', 'pvc', or 'cvc').
        """

        while True:
            self.game_mode = mode
            self.running = True
            self.return_to_menu = False
            self.restart_requested = False
            self.computer_player = None
            self.flipped = False

            if self.game_mode == "pvc":
                player_color, computer_color = self.choose_color_menu(self.screen)
                if self.return_to_menu:
                    self.reset_match()
                    self.setup_phase()
                    mode = self.game_mode
                    continue
                self.player_color = player_color
                self.computer_player = ComputerPlayer(computer_color, self.ai_settings)
                self.flipped = player_color == "b"

            elif mode == "cvc":
                self.computer_white = ComputerPlayer("w", self.ai_settings)
                self.computer_black = ComputerPlayer("b", self.ai_settings)
                self.computer_player = self.computer_white

            self.initialize_game_state()
            clock = pygame.time.Clock()
            next_computer_move = pygame.time.get_ticks() + 500

            while self.running:
                if self.game_mode == "help":
                    self.display_help()
                    continue

                if self.analysis_future and self.analysis_future.done():
                    self.finish_position_analysis()

                self.draw_board_and_pieces()

                if self.ai_future and self.ai_future.done():
                    self.finish_computer_search()
                    next_computer_move = pygame.time.get_ticks() + 500

                if self.game_mode == "pvc":
                    if (
                        self.computer_player
                        and self.turn == self.computer_player.color
                        and not self.ai_moved
                        and self.ai_future is None
                    ):
                        self.start_computer_search()

                elif self.game_mode == "cvc":
                    if (
                        pygame.time.get_ticks() >= next_computer_move
                        and self.ai_future is None
                    ):
                        self.start_computer_search()

                self.handle_events()
                pygame.display.flip()
                clock.tick(60)

            if self.restart_requested:
                self.reset_match()
                mode = self.game_mode
                continue
            if self.return_to_menu:
                self.reset_match()
                self.setup_phase()
                mode = self.game_mode
                continue
            break

    def check_threefold_repetition(self) -> bool:
        """
        Checks if the current position (with castling and en passant rights)
        has appeared at least 3 times.
        """
        current_key = self.get_position_key()
        return self.position_counts.get(current_key, 0) >= 3

    def fifty_move_rule(self) -> bool:
        """
        Returns True if 50-move rule applies (no pawn move or capture in last 50 moves).
        """
        return self.halfmove_clock >= 100  # 100 half-moves = 50 moves

    def endgame(self, message: str, color: str) -> None:
        """
        Displays the endgame screen with a message and instructions for exit or replay.

        Args:
            message (str): The outcome message ("Draw", "Checkmate", or "Surrender").
            color (str): The color of the player who lost ("w" for white, "b" for black).
        """
        buttons = draw_endgame_screen(self.screen, message, color, WIDTH, HEIGHT)
        waiting = True
        clock = pygame.time.Clock()
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    raise SystemExit
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_BACKSPACE:
                        self.return_to_menu = True
                        waiting = False
                    elif event.key == pygame.K_RETURN:
                        self.restart_requested = True
                        waiting = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if buttons["menu"].collidepoint(event.pos):
                        self.return_to_menu = True
                        waiting = False
                    elif buttons["replay"].collidepoint(event.pos):
                        self.restart_requested = True
                        waiting = False
            clock.tick(30)
