# PyKing Chess

**King of the Pygame board.** An offline chess game with a fullscreen Pygame
interface and a project-authored opponent. The rules, search, and evaluation
are handwritten; the game does **not** use `python-chess`, Stockfish, or another
chess engine.

## Features

- Player vs Player, Player vs Computer (choose a color), and Computer vs
  Computer, plus Study mode with an always-visible evaluation bar and
  on-demand engine analysis.
- Mouse click-to-move and drag/drop, legal-move hints, a rotatable board, and
  selectable board themes.
- Castling, en-passant, promotion, check, checkmate, and stalemate.
- Threefold repetition and 50-move draw detection.
- Undo/redo, including complete-turn undo/redo in Player vs Computer.
- A bounded, locally running AI using handwritten negamax with alpha-beta
  pruning; no network access or external engine is required.
- A fullscreen HUD with move/capture history, plus saved in-game controls for
  search depth, time, material, positional, and pawn-structure weights.

## Documentation

- [Setup and troubleshooting](docs/SETUP.md) — Python/Pygame installation,
  launch instructions, controls, and tests.
- [Architecture](docs/ARCHITECTURE.md) — source ownership and move lifecycle.
- [Rules, algorithms, evaluation, and study mode](docs/ALGORITHMS.md) — a
  detailed explanation of move generation, search, scoring, saved settings,
  asynchronous analysis, and Pygame interaction.
- [Piece artwork credits](pieces/README.md).

## Demo

**Demo video/GIF:** _Add the uploaded demo link here._