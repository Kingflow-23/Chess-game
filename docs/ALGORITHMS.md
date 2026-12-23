# Rules, Search, Evaluation, and Study Mode

This guide explains the rules, search, evaluation, and analysis behavior. The
package map and move lifecycle are in [ARCHITECTURE.md](ARCHITECTURE.md);
installation and player-facing controls are in [SETUP.md](SETUP.md). The engine
is project-authored: it does not import a chess library, launch a UCI process,
or contact a service.

## Position representation

The board is an 8-row list of 8 columns. A square is `(row, column)`, with row 0
at the top of the logical board and column 0 at the left. White starts at rows
6 and 7; black starts at rows 0 and 1. White pawns move toward decreasing row
numbers, and black pawns toward increasing row numbers.

Each occupied cell contains one `Piece` instance. That instance stores its
logical row, column, color (`"w"` or `"b"`), and one-letter type (`p`, `n`, `b`,
`r`, `q`, or `k`). The board separately stores both king coordinates and four
rook-side castling flags. `last_move` stores the moved piece and its origin and
destination; en-passant legality depends on this state.

The renderer maps logical squares to pixels using `Board.to_screen_coords`.
Fullscreen offsets center the board beside the HUD. `from_screen_coords` first
removes those offsets and then applies the optional 180-degree flip. A click in
the HUD or margin consequently maps outside the 0-7 board range and is ignored
by piece input.

`Board.clone()` copies every piece and rule-relevant field. It remaps the
last-move piece to its corresponding clone where possible. A search or study
worker receives this clone, never the live matrix.

## Candidate moves and legal moves

Each concrete piece's `valid_moves` method first constructs destinations from
its movement pattern:

- **Pawn:** one empty square forward; two empty squares from its starting row;
  diagonal captures; and an en-passant candidate only when the immediately
  preceding move was the opposing pawn's two-square advance.
- **Rook:** walks four orthogonal rays, stopping at the first blocker. It may
  include that square only when the blocker is an enemy.
- **Bishop:** the same ray walk along four diagonals.
- **Queen:** combines the rook and bishop ray directions.
- **Knight:** checks its eight L-shaped offsets; intervening pieces do not
  block it.
- **King:** checks the eight neighboring squares, simulating each destination
  to ensure it is not attacked. Castling is added only after separate rights,
  rook, empty-square, and attacked-transit-square checks.

Except for king steps, candidate destinations are passed to `Piece.safe_moves`.
For each destination it temporarily:

1. Removes the moving piece from its origin.
2. Places it on the target square, retaining the target for restoration.
3. For en passant, also removes the pawn from its distinct capture square.
4. Asks `Board.is_check` whether the moving side's king is now attacked.
5. Restores every changed square and the piece's row/column.

Only candidates that leave the king safe are returned. Capturing a king is
explicitly excluded; checkmate ends the game instead.

`Board.is_check` scans outward from the king: rook/queen rays, bishop/queen
rays, knight offsets, pawn attack squares, and adjacent enemy-king squares.
Sliding scans stop at the first occupied square, whether friendly or enemy.
`Board.get_game_status` computes whether the king is checked once and scans
the side's pieces until it finds one legal move. If none exists, the position
is checkmate when checked and stalemate otherwise.

### Castling

Castling rights are state, not inferred solely from the current piece layout.
Moving a king removes both rights for its color. Moving a rook from a home
corner or capturing a rook on one removes the matching side's right. A castle
requires the original king on its home square, an unmoved king and rook, the
correct friendly rook, empty squares between them, and no check on the king's
origin or transit/destination squares. Applying the move shifts both king and
rook; undo records restore both positions and the previous flags.

### En passant

The candidate check requires the opposing pawn's immediately previous move to
have crossed two rows, the pawns to share a rank and be adjacent, and the
target square to be empty. It is not enough for the target square alone to be
empty: the captured pawn is removed during king-safety simulation, since that
can uncover a rook or queen attack along the rank. Applying and undoing the
move also remove and restore that separate pawn.

### Promotion

Each promotion destination expands into four independent search moves:
queen, rook, bishop, and knight. The choice is applied and undone as part of
the search state, so tactical underpromotions can be selected. In a human
game, the controller pauses for a mouse-selected piece. Undo remembers the
original pawn so it restores the pre-promotion position.

## Applying a move and preserving history

The controller accepts a move only when the destination appears in the
selected piece's legal destinations. Mouse play supports both:

- **Click-to-move:** click a piece, release on its square to keep it selected,
  then click a highlighted destination.
- **Drag-and-drop:** hold a selected piece and release it on a legal square.

The controller determines special-move/capture details before applying the
move, saves the old castling flags and halfmove counter, then asks
`Board.move_piece` to update the matrix and special rules. It flips the side to
move, builds the new position key, updates the repetition counts, and appends a
`MoveRecord`. The same record feeds undo/redo, captures, and the move panel.

`MoveRecord` contains the moved piece, start and end squares, captured piece,
en-passant/castling/promotion flags, prior king/rook rights, prior halfmove
clock, and resulting position key. Undo reverses those effects, restores the
previous side and counters, and puts the record on the redo stack. Redo
reapplies the recorded move and recomputes the position key. In Player vs
Computer, undo/redo is turn-oriented: it backs up or replays both player and AI
moves when the AI has already replied.

The halfmove counter resets for a pawn move or capture and otherwise
increments. At 100 half-moves, the controller declares the 50-move draw.
Position counts use the serialized key described below; three occurrences of
the same key declare repetition.

## Position keys

`Board.position_key(turn)` concatenates:

1. Every square's color/type marker or empty marker, in row-major order.
2. The side to move.
3. The castling rights that remain.
4. An en-passant target when the last move was a two-square pawn advance and
   an opposing pawn is adjacent to that pawn.

The halfmove count is intentionally separate: it affects a draw threshold but
not the immediate legal destinations. The same key is used for game repetition
and AI transpositions, so all fields that alter move availability need to be
kept in sync with board rules.

## Computer-player evaluation

Evaluation is from the configured computer player's point of view: positive
favors that player, negative favors the opponent. The user-facing study score
is converted to White's point of view before it is displayed. The score unit
is approximately one pawn per 100 points; it is an internal heuristic, not a
calibrated win probability or tournament-engine centipawn guarantee.

### Material and placement

Base material values are pawn 100, knight 320, bishop 330, rook 500, queen
900, and king 20,000. Each piece also receives a table value based on its
square. White uses the tables as written; black mirrors the row so the same
patterns apply from its perspective. The king uses a midgame table or an
endgame table, chosen by `is_endgame`.

The endgame predicate is true when both queens are gone, when only one queen
remains and its side has at most 800 points of non-pawn/non-king material, or
when total non-pawn material (including queens) is at most 1,400.

### Pawn structure and positional features

Before scoring pieces, evaluation counts all pawns by color and file and both
colors' bishops. This pre-pass matters: a rook on its home rank must see pawns
that occur later in row-major traversal.

- **Passed pawn:** no opposing pawn is ahead on its own or an adjacent file.
  The bonus is 10 points per advanced square, capped at five squares; it is
  doubled in an endgame.
- **Doubled pawns:** 20 points are subtracted for each pawn beyond the first on
  a file.
- **Isolated pawns:** a file containing a pawn receives a 15-point penalty if
  both neighboring files contain no friendly pawns. The penalty is once per
  qualifying file.
- **Bishop pair:** 40 points are added when a side has at least two bishops.
- **Rook file:** 25 points for a file with no pawns of either color; 15 for a
  semi-open file with no friendly pawn but at least one enemy pawn.

All terms are signed according to the computer player's color. The terms are
combined and rounded to an integer before being returned.

## Adjustable AI settings

`AISettings` is a frozen, validated value object. The in-game Settings panel
changes one value at a time; each change creates a new settings object and
writes versioned JSON immediately. The next AI search uses that snapshot; an
already-running search is not mutated mid-tree. In Computer vs Computer, the
White and Black tabs have independent settings stored in
`ai_settings_white.json` and `ai_settings_black.json` beside the shared
settings file.

| Setting | Default | Allowed range | What it changes |
| --- | ---: | ---: | --- |
| Maximum search depth | 5 plies | 1-8 | Upper bound on completed iterative-deepening depth. |
| Thinking time | 0.75 seconds | 0.1-10.0, in 0.05-second steps | Deadline per move/analysis. |
| Material value | 1.0x | 0.5-2.0 | Scales all base piece values. |
| Position / piece-square | 1.0x | 0.5-2.0 | Scales square tables, rook-file bonuses, and bishop-pair bonus. |
| Pawn structure | 1.0x | 0.0-2.0 | Scales passed, doubled, and isolated pawn terms. |

Search limits and evaluation weights do different jobs. A deeper or longer
search gives the same evaluation more opportunities to compare lines; a
weight changes which positions the evaluator prefers. Raising time/depth can
make the AI stronger but increase how long a result takes. The Pygame loop
remains responsive because search runs on a worker thread.

Draws score zero. Consequently, a losing side prefers a draw to a loss, while
a side with a winning score avoids a draw when it can keep the advantage. The
search receives the game's prior repetition counts and half-move clock, so it
can recognize repetition and 50-move-rule draws rather than treating those
positions as ordinary continuations.

Settings are stored outside the repository in a platform user configuration
directory:

- Windows: `%APPDATA%\\HandmadeChess\\ai_settings.json`
- macOS: `~/Library/Application Support/HandmadeChess/ai_settings.json`
- Linux/other: `$XDG_CONFIG_HOME/handmade-chess/ai_settings.json`, defaulting
  to `~/.config/handmade-chess/ai_settings.json`

Missing files use defaults. Malformed JSON, unsupported versions, unknown
fields, invalid values, and write failures are reported instead of silently
being accepted. Restore defaults by deleting this user-level JSON file while
the game is closed.

## Search algorithm

`ComputerPlayer.get_all_moves` visits each piece of the requested color,
collects its legal destinations, then orders promotions and captures before
quiet moves. Ordering improves alpha-beta cutoffs; it does not change the
position score.

### Negamax and alpha-beta

Chess is a zero-sum game: a position that is good for one side is equally bad
for the other. Negamax uses this symmetry:

```text
score(position, side) =
    max(-score(child, other_side) for each legal child)
```

Each recursive call negates both the child score and the alpha/beta window.
`alpha` is the best score already guaranteed to the current side; `beta` is
the bound beyond which the parent would already choose another line. When
`alpha >= beta`, remaining siblings cannot affect the parent decision and are
pruned.

Terminal positions return `-MATE_SCORE + depth` when the side to move is
checkmated, which prefers faster mates and delays being mated. Stalemate is
zero. `MATE_SCORE` is 100,000.

### Iterative deepening and deadlines

The search completes depth 1, then depth 2, and so on up to the configured
limit. After each full iteration it remembers that iteration's best move and
score. Recursive search checks `time.monotonic()` at the first node and then
every 32 nodes. When the deadline is exceeded, a private timeout signal
unwinds the current incomplete iteration; the last completed move remains
available. If the time budget is too short to finish depth 1, the result falls
back to the first move in the ordered legal-move list and a static evaluation.

`SearchResult` reports the chosen move, score, last completed depth, and node
count. It also retains the selected promotion piece and can include three
independently scored root moves with their principal variations. `get_best_move`
remains the move-only convenience API.
Explicit depth/time overrides are validated against the same supported bounds
as the settings panel.

### Quiescence

At nominal depth zero, a static evaluation can be misleading if the side to
move can immediately take a piece. Quiescence extends the leaf by searching
captures until the position is quieter or the extension reaches eight plies.
When the side is in check, it searches every legal evasion rather than only
captures. En passant is treated as a capture even though its destination
square is empty. The extension cap guarantees this part of search is bounded.

### Repetition and transpositions

During one search path, the engine counts occurrences of the full position
key. A third occurrence scores as a draw. Counts are added on entry and
removed on return; they are cleared after an interrupted search.

The transposition table maps a full position key to an exact score, move, and
searched depth. A cached result is reused only at the same depth and when the
current path has not already repeated that position. Nodes cut off by
alpha-beta are not stored as exact values. A result is stored only when it
finishes strictly inside the original alpha/beta window; a fail-low bound is
not treated as exact. Depth-zero quiescence values are also not cached because
a quiescence cutoff may be only a bound, not an exact score. The table is
cleared at the start of each top-level search. Repetition counts are path-based
and intentionally are not part of the table key; this lightweight table is
not a full history-aware repetition solver.

### Search make/undo

The AI does not construct a fresh board for every child. `make_move_light`
updates the search clone in place and returns a small undo record with the
captured piece, previous king/rook flags, previous last move, and special-move
details. The recursive call is wrapped in `try/finally`; `undo_move_light`
always restores the board, including when a timeout unwinds the recursion.
This keeps allocation and copying down while preserving the original state.

## Study mode

Study mode has an always-visible evaluation bar and automatically analyzes
the current position. It does not play the suggested move. When a checkmate or
draw occurs, Study mode leaves the position on screen so it can still be
analyzed or undone; ordinary match modes show the result screen and stop the
game loop.

1. The controller snapshots the current position key and side to move.
2. It creates a separate `ComputerPlayer` with the current settings.
3. The worker analyzes `Board.clone()` on the existing single-worker executor.
4. The Pygame loop continues processing mouse input and redrawing at up to
   60 frames per second.
5. When complete, the controller compares the saved key and side with the live
   board. If either changed, the result is stale and is discarded.
6. A current result is converted to White's perspective. The HUD shows a
   bounded advantage bar, numeric score, searched depth/node count, the top
   three moves, and the principal variation. The board marks each candidate
   with a distinct arrow.
   Terminal positions with no legal move still return a terminal score and
   naturally have no suggested move.
7. The worker sends a progress result after each fully completed depth. The UI
   drains those updates on its own thread; it never schedules a second search
   merely because one depth completed. The single search ends at the configured
   depth or time limit. A changed position invalidates the queued updates.

Computer vs Computer uses the same White-perspective evaluation bar, updated
from each completed move search. Its White/Black profile settings are
independent. Right-dragging draws a yellow arrow, right-clicking toggles a
yellow square highlight, and a left click clears annotations before normal
board input.

The score bar is centered at equality; it saturates visually at plus/minus
800 internal points so extreme values remain readable. The number remains
visible even when the bar is saturated. A suggested move is informational:
the players must make it themselves if they want to follow it.

## Pygame layout and controls

The app starts fullscreen. The board and panel fit the desktop dimensions;
board themes alter square colors only. The HUD shows turn/status, captures,
recent moves, and mouse-accessible controls. Its compact move list uses
coordinate notation (for example `1. e2-e4`), not SAN/PGN. See [SETUP.md](SETUP.md)
for the single player-facing controls reference. The Python source contains
function-level docstrings explaining responsibilities, inputs, outputs, state
changes, and important behavioral constraints.

## Deliberate limits

The project does not implement insufficient-material draws, the 75-move rule,
fivefold repetition, clocks, standard algebraic notation, position import/export,
network play, or tournament certification. The handwritten evaluator and
bounded search are educational and may miss tactics or strategic ideas. Study
scores are heuristic search results, not a claim of perfect play or a
Stockfish-equivalent rating.
