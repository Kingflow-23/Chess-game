# Architecture

PyKing Chess keeps chess rules, player strategy, and Pygame interaction in
separate packages. The implementation is local and project-authored; it does
not use an external chess library or engine.

## Code ownership

| Location | Owns |
| --- | --- |
| `settings.py` | Shared screen dimensions, board geometry, title, palettes, and loaded artwork. |
| `src/board/` | Position state, piece movement, legal-move checks, special rules, and board rendering. |
| `src/players/` | The computer player's search/evaluation and validated saved settings. |
| `src/game/controller.py` | The live match, input, game modes, move flow, history, and worker lifecycle. |
| `src/game/history.py` | The typed record shared by move application, undo/redo, and the HUD. |
| `src/game/hud.py`, `src/game/screens.py`, `src/game/text.py` | HUD/modal drawing, full help/result screens, and shared text layout. |
| `tests/` | Focused rule, search, settings, history, and UI regressions. |

`Game` coordinates the application. `Board` owns the current position, and
`ComputerPlayer` searches a clone rather than touching the live board. Drawing
and input stay on Pygame's main thread; bounded AI work uses one background
worker.

## Move lifecycle

1. A human input or completed computer search supplies a candidate move.
2. The controller checks that the destination is legal for the selected piece.
3. One shared move-application path updates the board, counters, repetition
   history, last-move display data, and typed undo record.
4. The board and controller update check/result state; ordinary matches show a
   result screen while Study mode leaves the position reviewable.
5. The next frame redraws the board and HUD from the current state.

Undo and redo reverse or replay that same move record. In Player vs Computer,
the controller groups a player's move and the AI reply into one turn-oriented
undo step.

## Boundaries and extension points

- Add a movement rule in the appropriate board/piece method and cover both its
  legal and illegal cases with a board-rule test.
- Put strategic changes in the computer player; keep tuning inputs and
  persistence in `AISettings`.
- Keep live UI state and mode-specific behavior in `Game`, not in a piece or
  search class.
- Add visible text through the shared layout helpers so it stays within its
  panel at different screen sizes.

The algorithms, position invariants, search limits, and deliberate rule
limitations are documented in [ALGORITHMS.md](ALGORITHMS.md). Installation,
controls, and test commands are in [SETUP.md](SETUP.md).
