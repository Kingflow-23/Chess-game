# PyKing Chess

**King of the Pygame board.** An offline chess game with a fullscreen Pygame
interface and a project-authored opponent. The rules, search, and evaluation
are handwritten; the game does **not** use `python-chess`, Stockfish, or another
chess engine.

## Features

- Player vs Player, Player vs Computer (choose a color), and Computer vs
  Computer, plus Study mode with an always-visible evaluation bar and
  continuously deepening engine analysis.
- Mouse click-to-move and drag/drop, legal-move hints, a rotatable board, and
  selectable board themes. Right-drag to draw yellow arrows, right-click to
  highlight squares, and left-click to clear annotations.
- Castling, en-passant, human-selected promotion, and AI-selected
  queen/rook/bishop/knight promotion.
- Threefold repetition and 50-move draw detection.
- Undo/redo, including complete-turn undo/redo in Player vs Computer.
- A bounded, locally running AI using handwritten negamax with alpha-beta
  pruning; no network access or external engine is required.
- A fullscreen HUD with move/capture history, plus saved in-game controls for
  search depth, time, material, positional, and pawn-structure weights. CVC
  lets you tune and save independent White and Black profiles.
- Study mode ranks three candidate moves, draws their arrows, and displays the
  principal variation. CVC shows a live evaluation bar.

## Documentation

- [Setup and troubleshooting](docs/SETUP.md) — Python/Pygame installation,
  launch instructions, controls, and tests.
- [Architecture](docs/ARCHITECTURE.md) — source ownership and move lifecycle.
- [Rules, algorithms, evaluation, and study mode](docs/ALGORITHMS.md) — a
  detailed explanation of move generation, search, scoring, saved settings,
  asynchronous analysis, and Pygame interaction.
- [Piece artwork credits](pieces/README.md).

## Demo

https://github.com/user-attachments/assets/aabda09a-a688-42b0-a93a-740904fbb03a
