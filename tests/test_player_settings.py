import json
import tempfile
import unittest
from pathlib import Path

from src.players import AISettings


class AISettingsTests(unittest.TestCase):
    """Verify profile serialization, default handling, and invalid-value rejection."""

    def test_settings_round_trip_through_json(self):
        """Persist every tuning field and recover the same validated profile."""
        settings = AISettings(
            max_depth=7,
            time_limit=1.2,
            material_weight=1.4,
            positional_weight=0.8,
            pawn_structure_weight=1.6,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "ai_settings.json"
            settings.save(path)

            self.assertEqual(AISettings.load(path), settings)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["version"], 1)

    def test_missing_settings_file_uses_defaults(self):
        """Use built-in defaults when the requested profile file is absent."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"

            self.assertEqual(AISettings.load(path), AISettings())

    def test_invalid_settings_are_reported_instead_of_silently_ignored(self):
        """Report out-of-range persisted settings rather than masking the error."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text(
                json.dumps({"version": 1, "max_depth": 100}),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "Invalid AI settings"):
                AISettings.load(path)

    def test_invalid_tuning_values_are_rejected(self):
        """Reject search depths and time budgets outside their supported ranges."""
        with self.assertRaises(ValueError):
            AISettings(max_depth=9)
        with self.assertRaises(ValueError):
            AISettings(time_limit=0)
        with self.assertRaises(ValueError):
            AISettings(time_limit=10.1)

    def test_time_budget_accepts_the_new_ten_second_limit(self):
        """Allow the configured time budget to reach ten seconds."""
        self.assertEqual(AISettings(time_limit=10.0).time_limit, 10.0)


if __name__ == "__main__":
    unittest.main()
