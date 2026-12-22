# Setup and Use

## Requirements

- Python 3.10 or newer
- Pygame 2.6.1 (installed from `requirements.txt`)
- A graphical desktop for playing; a display is not needed to run the core tests

The project has no chess-engine dependency and does not connect to a server.

## Install

Run these commands from the repository root in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell prevents environment activation, call the virtual environment's
interpreter directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The game loads images using paths rooted at `settings.py`, so it is safe to
launch the script while the shell is in another directory:

```powershell
python C:\path\to\Chess-game\main.py
```

## Launch and choose a mode

```powershell
python main.py
```

Choose a fullscreen menu card by clicking it or pressing its number:

1. **Player vs Player** — take turns on the same computer.
2. **Player vs Computer** — select white, black, or a random color.
3. **Study mode** — inspect positions with live evaluation and candidate lines.
4. **Computer vs Computer** — watch the two local AI players.
5. **Help and controls** — learn the mouse controls and rules.

White moves first. Click a piece and then a legal destination, or drag and
release it on that square. With legal-move hints enabled, quiet moves are
green, captures are red, and castling is blue. The fullscreen side panel shows
whose turn it is, check status, captured pieces, and recent moves. Use its
buttons to open help/settings, flip the board, and toggle hints; Study mode
also analyzes positions continuously and displays up to three candidate moves
and the main line. Computer vs Computer shows an evaluation bar; open Settings
to tune White and Black independently. Search depth can be adjusted in-game
from Settings. Three board color themes are available there. Human players
choose their promotion piece; the AI searches queen, rook, bishop, and knight
promotions.

Right-drag on the board to draw a yellow arrow, right-click a square to
highlight it, and left-click to clear all annotations.

### Study mode

Study mode starts one background iterative-deepening search per position. It
reports each completed depth as it arrives, up to the configured depth and
time limits, with a White-perspective evaluation, the top three candidate
moves, node count, and principal variation. The board draws an arrow for each
candidate; analysis never plays a move. If a move changes the board before a
search finishes, stale updates are discarded. This is the project's own
bounded engine, not Stockfish.

## Controls

| Input | Action |
| --- | --- |
| Click a piece, then click a destination | Select and move |
| Drag and release | Move a selected piece |
| Right-drag | Draw a yellow arrow |
| Right-click a square | Toggle a yellow square highlight |
| Left-click | Clear all board annotations, then perform the normal click action |
| Side-panel buttons | Help, settings, flip, hints, and (in Study) analysis |
| `F` | Flip board |
| `S` | Toggle legal-move hints |
| `O` | Open/close AI settings |
| `F1` | Open/close quick help during a game |
| `C` | Undo; in Player vs Computer, undo the current turn |
| `V` | Redo; in Player vs Computer, redo the undone turn |
| `Z` | Resign |
| `Enter` | Restart or continue from the end screen |
| `Backspace` | Return to the game-mode menu |
| `Escape` | Quit |

Keyboard shortcuts supplement the mouse; keyboard-only board movement is not
required. Settings can also be adjusted entirely with the mouse.

## AI tuning and saved preferences

Open **Settings** from the game panel or press `O` to adjust search depth,
time, and evaluation weights. In Computer vs Computer, click the White AI or
Black AI tab to tune each computer independently. Changes save automatically
and apply to the next search; they do not restart a search already in progress.
For exact ranges, defaults, and configuration-file locations, see the
[AI settings reference](ALGORITHMS.md#adjustable-ai-settings).

Preferences are stored outside the repository. Invalid settings or save
failures are reported. The reference explains how to restore defaults.

## Run the regression tests

```powershell
python -m unittest discover -s tests -v
```

For CI or a machine without a display/audio device, select SDL's dummy drivers
before importing Pygame:

```powershell
$env:SDL_VIDEODRIVER = "dummy"
$env:SDL_AUDIODRIVER = "dummy"
python -m unittest discover -s tests -v
```

The test files are split by responsibility: `test_board_rules.py` verifies
handwritten board rules and fullscreen coordinate mapping;
`test_computer_player.py` checks AI move generation, evaluation, and search
state; `test_game_history.py` covers mouse input and undo/redo;
`test_player_settings.py` covers configuration validation and persistence; and
`test_study_mode.py` covers background analysis and stale-result rejection.

## Troubleshooting

- **`No module named pygame`:** activate `.venv` and run
  `python -m pip install -r requirements.txt` using that same interpreter.
- **Asset/image not found:** use the project copy of `main.py` and ensure the
  `pieces/` and `background/` folders have not been moved independently.
- **No window in a test environment:** gameplay requires a desktop display.
  Headless environments can run tests using the SDL dummy-driver commands
  above; they cannot interact with the graphical game.
- **AI feels slow:** Reduce depth or time in Settings. Search runs on a worker
  against a board clone so input and drawing remain responsive; it is still
  bounded and project-authored.
- **Settings fail to load or save:** read the displayed error and inspect the
  configuration location in the [AI settings reference](ALGORITHMS.md#adjustable-ai-settings).
  The file is outside the repository; deleting it restores defaults on the
  next launch.
- **Fullscreen layout is too large:** the board and side panel are sized from
  the desktop resolution. The app expects a normal desktop display; dummy SDL
  drivers are for tests and cannot provide interactive gameplay.
