"""Validated, persistent settings for the handwritten computer player."""

import json
import math
import os
import platform
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import ClassVar


@dataclass(frozen=True)
class AISettings:
    """Search limits and evaluation weights used by :class:`ComputerPlayer`.

    The search fields control the maximum work for one move. Evaluation weights
    scale groups of project-authored heuristics; they do not change chess rules.

    Values explanation:
        max_depth: Maximum depth of the search tree. Higher values increase computation time.
        time_limit: Maximum time (in seconds) allowed for the AI to make a move.
        material_weight: Weight for material balance in the evaluation function.
        positional_weight: Weight for positional factors in the evaluation function.
        pawn_structure_weight: Weight for pawn structure in the evaluation function.
    """

    max_depth: int = 5
    time_limit: float = 0.75
    material_weight: float = 1.0
    positional_weight: float = 1.0
    pawn_structure_weight: float = 1.0

    RANGES: ClassVar[dict[str, tuple[float, float]]] = {
        "max_depth": (1, 8),
        "time_limit": (0.1, 10.0),
        "material_weight": (0.5, 2.0),
        "positional_weight": (0.5, 2.0),
        "pawn_structure_weight": (0.0, 2.0),
    }
    STEPS: ClassVar[dict[str, float]] = {
        "max_depth": 1,
        "time_limit": 0.05,
        "material_weight": 0.1,
        "positional_weight": 0.1,
        "pawn_structure_weight": 0.1,
    }

    def __post_init__(self) -> None:
        """
        Validate all configured search limits and heuristic multipliers.

        Depth must be an integer (not a boolean); numeric values must be finite
        and within their setting-specific ranges. Invalid profiles fail early
        so persisted values cannot silently weaken or break a search.
        """
        if isinstance(self.max_depth, bool) or not isinstance(self.max_depth, int):
            raise TypeError("max_depth must be an integer")
        self._validate_range("max_depth", self.max_depth)

        for field in (
            "time_limit",
            "material_weight",
            "positional_weight",
            "pawn_structure_weight",
        ):
            self._validate_range(field, getattr(self, field))

    @classmethod
    def _validate_range(cls, name: str, value: float) -> None:
        """
        Enforce the declared numeric type and inclusive bounds for one setting.

        Raises ``ValueError`` for booleans, non-numbers, NaN/infinity, and values
        outside ``RANGES``; callers use this for both construction and tuning.
        """
        lower, upper = cls.RANGES[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number")
        if not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError(f"{name} must be between {lower} and {upper}")

    @classmethod
    def config_path(cls) -> Path:
        """
        Locate the per-user AI settings file without writing to the repository.

        Uses AppData on Windows, Application Support on macOS, and XDG config
        home (or ``~/.config``) on other platforms.
        """
        operating_system = platform.system()
        if operating_system == "Windows":
            base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
            return base / "HandmadeChess" / "ai_settings.json"
        if operating_system == "Darwin":
            return (
                Path.home()
                / "Library"
                / "Application Support"
                / "HandmadeChess"
                / "ai_settings.json"
            )
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        return base / "handmade-chess" / "ai_settings.json"

    @classmethod
    def load(cls, path: Path | None = None) -> "AISettings":
        """
        Read and validate a versioned JSON profile, defaulting only if absent.

        Malformed JSON, unsupported versions, unknown keys, and invalid values
        raise an explanatory ``ValueError`` rather than hiding configuration
        errors. ``path`` permits isolated profiles and tests.
        """
        config_file = path or cls.config_path()
        try:
            data = json.loads(config_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return cls()
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid AI settings JSON in {config_file}: {error}"
            ) from error

        if (
            not isinstance(data, dict)
            or isinstance(data.get("version"), bool)
            or data.get("version") != 1
        ):
            raise ValueError(f"Unsupported AI settings format in {config_file}")

        allowed = {field.name for field in fields(cls)}
        unknown = set(data) - allowed - {"version"}
        if unknown:
            raise ValueError(
                f"Unknown AI settings in {config_file}: {', '.join(sorted(unknown))}"
            )

        values = {name: data[name] for name in allowed if name in data}
        try:
            return cls(**values)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"Invalid AI settings in {config_file}: {error}"
            ) from error

    def save(self, path: Path | None = None) -> None:
        """
        Persist this validated profile as stable, human-readable versioned JSON.

        Creates missing parent directories and appends a newline. A supplied
        path supports per-color CVC profiles and temporary test locations.
        """
        config_file = path or self.config_path()
        config_file.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, **asdict(self)}
        config_file.write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
