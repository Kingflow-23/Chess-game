"""Rendering helpers for non-board screens."""

import pygame

from settings import GAME_TITLE
from src.game.text import fit_font, wrap_text


def draw_help_screen(screen: pygame.Surface, width: int, height: int) -> None:
    """
    Render a standalone controls page sized to the current display dimensions.

    Wraps the complete controls and mode guidance into the available vertical
    space, reducing font size as needed, then flips the display. Input handling
    remains with the application loop.
    """
    screen.fill((20, 24, 30))
    title_text = f"{GAME_TITLE} - How to Play"
    title_font = fit_font(
        title_text, width - 48, max(32, min(52, height // 12)), 20, True
    )
    font_size = max(16, min(24, height // 30))

    instructions = [
        "Click a piece, then click a highlighted destination, or drag and drop it.",
        "Green dots are legal moves; red dots are captures.",
        "Right-drag draws a yellow arrow; right-click highlights a square; left-click clears marks.",
        "F flips the board. S shows or hides legal-move hints.",
        "C undoes; V redoes. In Player vs Computer, undo/redo covers your turn.",
        "Z resigns. Enter restarts after a result. Backspace returns to the menu.",
        "O opens AI tuning. F1 opens a quick guide during a game.",
        "Study mode continuously analyzes positions and shows three candidate moves.",
        "Computer vs Computer shows an evaluation bar; O settings tune each AI separately.",
        "The evaluation bar is from White's point of view; the suggested move is a hint.",
        "Analysis never makes a move automatically.",
        "",
        "Press any key or click to return to the menu.",
    ]
    title = title_font.render(title_text, True, (255, 255, 255))
    title_rect = title.get_rect(center=(width // 2, height // 8))
    screen.blit(title, title_rect)
    available_width = width - 64
    content_top = title_rect.bottom + 24
    content_bottom = height - 32
    while True:
        font = pygame.font.SysFont("segoeui", font_size)
        lines = wrap_text("\n".join(instructions), font, available_width)
        line_height = font.get_linesize() + 4
        if len(lines) * line_height <= content_bottom - content_top or font_size <= 14:
            break
        font_size -= 1
    for index, line in enumerate(lines):
        if line:
            rendered = font.render(line, True, (255, 255, 255))
            screen.blit(rendered, (32, content_top + index * line_height))

    pygame.display.flip()


def draw_endgame_screen(
    screen: pygame.Surface,
    message: str,
    losing_color: str,
    width: int,
    height: int,
) -> dict[str, pygame.Rect]:
    """
    Draw a dimmed endgame card and provide hitboxes for menu and replay actions.

    Draw and decisive results receive different wording; the supplied losing
    side determines the winner for decisive outcomes. Returned rectangles let
    the controller route clicks without embedding game logic in rendering.
    """
    draw_messages = {
        "Draw": "It's a draw!",
        "Draw by repetition": "It's a draw by repetition!",
        "Draw by 50-move rule": "It's a draw by 50-move rule!",
    }
    if message in draw_messages:
        result = draw_messages[message]
    else:
        winner = "White" if losing_color == "b" else "Black"
        result = f"{message}: {winner} wins"

    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((8, 11, 16, 185))
    screen.blit(overlay, (0, 0))
    card = pygame.Rect(0, 0, min(720, width - 40), min(340, height - 40))
    card.center = (width // 2, height // 2)
    pygame.draw.rect(screen, (29, 34, 41), card, border_radius=18)
    pygame.draw.rect(screen, (90, 110, 130), card, width=1, border_radius=18)

    title_font = fit_font(
        result, card.width - 40, max(30, min(52, height // 14)), 18, True
    )
    rendered = title_font.render(result, True, (245, 248, 251))
    screen.blit(rendered, rendered.get_rect(center=(card.centerx, card.y + 92)))

    button_width = min(245, (card.width - 72) // 2)
    button_height = max(50, min(66, height // 12))
    buttons = {
        "menu": pygame.Rect(
            card.centerx - button_width - 12,
            card.bottom - button_height - 42,
            button_width,
            button_height,
        ),
        "replay": pygame.Rect(
            card.centerx + 12,
            card.bottom - button_height - 42,
            button_width,
            button_height,
        ),
    }
    labels = {"menu": "Menu  (Backspace)", "replay": "Replay  (Enter)"}
    for action, rect in buttons.items():
        hovered = rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(
            screen,
            (72, 94, 115) if hovered else (53, 65, 77),
            rect,
            border_radius=9,
        )
        pygame.draw.rect(screen, (95, 116, 137), rect, width=1, border_radius=9)
        button_font = fit_font(
            labels[action], rect.width - 20, max(18, min(26, height // 26)), 14, True
        )
        text = button_font.render(labels[action], True, (245, 248, 251))
        screen.blit(text, text.get_rect(center=rect.center))
    pygame.display.flip()
    return buttons
