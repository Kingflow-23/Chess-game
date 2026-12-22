import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from unittest.mock import patch

import pygame

from settings import HEIGHT, WIDTH
from src.board import Board
from src.game.controller import MODE_OPTIONS
from src.game.hud import (
    _analysis_line_label,
    _analysis_move_label,
    draw_ai_settings,
    draw_game_hud,
    draw_quick_help,
)
from src.game.text import fit_font, fit_text, wrap_text
from src.players import AISettings


class TextLayoutTests(unittest.TestCase):
    """Check responsive text layout, modal hitboxes, and analysis labels."""

    def test_study_mode_appears_before_computer_vs_computer_in_menu(self):
        """Keep Study mode earlier in the visible launcher order than CVC."""
        labels = [option[1] for option in MODE_OPTIONS]

        self.assertLess(
            labels.index("Study mode"), labels.index("Computer vs Computer")
        )

    def test_wrapped_lines_stay_within_the_available_width(self):
        """Wrap multiword text into lines whose rendered widths fit the panel."""
        font = pygame.font.SysFont("segoeui", 22)
        lines = wrap_text(
            "A long sentence should wrap before it can spill out of its panel.",
            font,
            180,
        )

        self.assertGreater(len(lines), 1)
        self.assertTrue(all(font.size(line)[0] <= 180 for line in lines))

    def test_single_line_font_fits_the_settings_heading(self):
        """Choose a heading font whose rendered width stays inside its allocation."""
        font = fit_font("Computer player settings", 300, 32, 16, True)

        self.assertLessEqual(font.size("Computer player settings")[0], 300)

    def test_long_one_line_label_is_shortened_to_its_box(self):
        """Shorten an overlong one-line label while keeping its ellipsis in bounds."""
        font = pygame.font.SysFont("segoeui", 16)
        fitted = fit_text("A setting error with a very long file path", font, 160)

        self.assertLessEqual(font.size(fitted)[0], 160)
        self.assertTrue(fitted.endswith("..."))

    def test_settings_and_quick_help_draw_inside_the_screen(self):
        """Keep all settings, theme, close, and quick-help hitboxes on screen."""
        pygame.font.init()
        screen = pygame.Surface((WIDTH, HEIGHT))
        controls, theme_rect, close_rect = draw_ai_settings(
            screen,
            AISettings(),
            selected_index=0,
            theme="classic",
            notice="Could not save settings: " + "a" * 100,
        )
        help_close = draw_quick_help(screen)
        bounds = screen.get_rect()

        rects = [rect for pair in controls.values() for rect in pair] + [
            theme_rect,
            close_rect,
            help_close,
        ]
        self.assertTrue(all(bounds.contains(rect) for rect in rects))

    def test_settings_modal_controls_fit_smaller_desktop_sizes(self):
        """Fit both standard and per-color settings controls at smaller resolutions."""
        for width, height in ((800, 600), (640, 480)):
            with self.subTest(size=(width, height)):
                screen = pygame.Surface((width, height))
                with patch("src.game.hud.WIDTH", width), patch(
                    "src.game.hud.HEIGHT", height
                ):
                    controls, theme_rect, close_rect = draw_ai_settings(
                        screen, AISettings(), 0, "classic", ""
                    )
                    profiles = {
                        "w": AISettings(),
                        "b": AISettings(max_depth=3),
                    }
                    profile_controls, profile_theme, profile_close = draw_ai_settings(
                        screen,
                        profiles["w"],
                        0,
                        "classic",
                        "",
                        profiles,
                        "w",
                    )

                bounds = screen.get_rect()
                rects = [rect for pair in controls.values() for rect in pair] + [
                    theme_rect,
                    close_rect,
                ]
                self.assertTrue(all(bounds.contains(rect) for rect in rects))
                profile_rects = [
                    rect for pair in profile_controls.values() for rect in pair
                ] + [profile_theme, profile_close]
                self.assertTrue(all(bounds.contains(rect) for rect in profile_rects))

    def test_cvc_profile_controls_and_evaluation_fit_the_hud(self):
        """Expose separate White/Black profile tabs and render the CVC evaluation."""
        screen = pygame.Surface((WIDTH, HEIGHT))
        profiles = {"w": AISettings(), "b": AISettings(max_depth=3)}
        controls, _, _ = draw_ai_settings(
            screen, profiles["w"], 0, "classic", "", profiles, "w"
        )
        self.assertIn("profile_w", controls)
        self.assertIn("profile_b", controls)

        draw_game_hud(
            screen,
            Board(),
            "w",
            "cvc",
            [],
            True,
            False,
            analysis_score=125,
            analysis_depth=4,
            analysis_nodes=800,
            analysis_pending=True,
        )

    def test_analysis_move_labels_name_the_piece_and_principal_line_pieces(self):
        """Include full piece names in the candidate move and each principal-line step."""
        board = Board()
        self.assertEqual(
            _analysis_move_label(board, (7, 1), (5, 2)),
            "Knight b1-c3",
        )
        self.assertEqual(
            _analysis_line_label(
                board,
                (
                    ((7, 1), (5, 2), None),
                    ((0, 1), (2, 2), None),
                ),
            ),
            "Knight b1-c3 Knight b8-c6",
        )


if __name__ == "__main__":
    unittest.main()
