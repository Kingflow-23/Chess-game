from pathlib import Path

import pygame

# Initialize Pygame
pygame.init()

# --- Get the desktop dimensions for the fullscreen game layout ---
info = pygame.display.Info()
SCREEN_WIDTH = info.current_w or 1280
SCREEN_HEIGHT = info.current_h or 720

# The board and side panel share the screen; the board remains square.
WIDTH, HEIGHT = SCREEN_WIDTH, SCREEN_HEIGHT
GAME_TITLE = "PyKing Chess"
GAME_TAGLINE = "King of the Pygame board"
ROWS, COLS = 8, 8
PANEL_WIDTH = max(240, int(SCREEN_WIDTH * 0.25))
PANEL_GAP = 24
BOARD_AVAILABLE_WIDTH = SCREEN_WIDTH - PANEL_WIDTH - PANEL_GAP - 32
BOARD_SIZE = min(int(SCREEN_HEIGHT * 0.88), BOARD_AVAILABLE_WIDTH)
SQUARE_SIZE = max(32, BOARD_SIZE // COLS)
BOARD_SIZE = SQUARE_SIZE * COLS
BOARD_OFFSET_X = max(
    16,
    (SCREEN_WIDTH - BOARD_SIZE - PANEL_GAP - PANEL_WIDTH) // 2,
)
BOARD_OFFSET_Y = (SCREEN_HEIGHT - BOARD_SIZE) // 2
PANEL_X = BOARD_OFFSET_X + BOARD_SIZE + PANEL_GAP

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
CLEAR_BLUE = (135, 206, 235)
CLEAR_GREEN = (144, 238, 144)
BOARD_THEMES = {
    "classic": ((240, 217, 181), (181, 136, 99)),
    "forest": ((232, 237, 213), (119, 149, 86)),
    "slate": ((220, 220, 220), (95, 110, 125)),
}

ASSET_ROOT = Path(__file__).resolve().parent

# Load and scale pieces once; use paths relative to this file, not the shell location.
PIECES = {
    "wp": pygame.image.load(str(ASSET_ROOT / "pieces" / "white_pawn.png")),
    "bp": pygame.image.load(str(ASSET_ROOT / "pieces" / "black_pawn.png")),
    "wr": pygame.image.load(str(ASSET_ROOT / "pieces" / "white_rook.png")),
    "br": pygame.image.load(str(ASSET_ROOT / "pieces" / "black_rook.png")),
    "wn": pygame.image.load(str(ASSET_ROOT / "pieces" / "white_knight.png")),
    "bn": pygame.image.load(str(ASSET_ROOT / "pieces" / "black_knight.png")),
    "wb": pygame.image.load(str(ASSET_ROOT / "pieces" / "white_bishop.png")),
    "bb": pygame.image.load(str(ASSET_ROOT / "pieces" / "black_bishop.png")),
    "wq": pygame.image.load(str(ASSET_ROOT / "pieces" / "white_queen.png")),
    "bq": pygame.image.load(str(ASSET_ROOT / "pieces" / "black_queen.png")),
    "wk": pygame.image.load(str(ASSET_ROOT / "pieces" / "white_king.png")),
    "bk": pygame.image.load(str(ASSET_ROOT / "pieces" / "black_king.png")),
}

TITLE_BG = pygame.image.load(str(ASSET_ROOT / "background" / "title.jpg"))

scale_factor = 0.8

piece_size = int(SQUARE_SIZE * scale_factor)

for key, image in PIECES.items():
    PIECES[key] = pygame.transform.scale(image, (piece_size, piece_size))
