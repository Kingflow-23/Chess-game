import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from unittest.mock import patch

import pygame

from settings import HEIGHT, WIDTH
from src.board import Board
from src.game.controller import MODE_OPTIONS, Game
from src.game.hud import (
    _analysis_line_label,
    _analysis_move_label,
    _draw_wrapped_text,
    draw_ai_settings,
    draw_game_hud,
    draw_quick_help,
)
from src.game.text import fit_font, fit_text, wrap_text
from src.players import AISettings
from src.players.computer import SearchLine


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

    def test_draw_wrapped_text_keeps_long_labels_inside_the_panel(self):
        """Draw every line of a long label without exceeding its width allocation."""
        pygame.font.init()
        font = pygame.font.SysFont("segoeui", 16)
        rendered_lines = []
        with patch(
            "src.game.hud._text",
            side_effect=lambda _screen, value, *_args, **_kwargs: rendered_lines.append(
                value
            ),
        ):
            occupied_height = _draw_wrapped_text(
                pygame.Surface((180, 120)),
                "Principal variation: Knight b1-c3 Knight b8-c6 Queen d1-h5",
                (0, 0),
                font,
                (255, 255, 255),
                140,
            )

        self.assertGreater(len(rendered_lines), 1)
        self.assertTrue(all(font.size(line)[0] <= 140 for line in rendered_lines))
        self.assertEqual(
            occupied_height, len(rendered_lines) * (font.get_linesize() + 2)
        )

    def test_single_line_font_fits_the_settings_heading(self):
        """Choose a heading font whose rendered width stays inside its allocation."""
        font = fit_font("Computer player settings", 300, 32, 16, True)

        self.assertLessEqual(font.size("Computer player settings")[0], 300)

    def test_color_choice_labels_fit_their_buttons_on_narrow_screens(self):
        """Keep all color-choice labels inside their buttons at narrow widths."""
        pygame.font.init()
        screen = pygame.Surface((400, 480))
        rendered_labels = []
        original_fit_text = fit_text

        def capture_fitted_label(value, font, max_width):
            fitted = original_fit_text(value, font, max_width)
            if value.startswith(("1  Play as", "2  Play as", "3  Random")):
                rendered_labels.append((value, fitted, font.size(fitted)[0], max_width))
            return fitted

        with (
            patch("src.game.controller.WIDTH", 400),
            patch("src.game.controller.HEIGHT", 480),
            patch("src.game.controller.fit_text", side_effect=capture_fitted_label),
            patch("pygame.display.flip"),
            patch(
                "pygame.event.get",
                return_value=[pygame.event.Event(pygame.KEYDOWN, key=pygame.K_1)],
            ),
            patch("pygame.mouse.get_pos", return_value=(0, 0)),
            patch("pygame.time.Clock"),
        ):
            Game.choose_color_menu(object(), screen)

        self.assertEqual(len(rendered_labels), 3)
        self.assertTrue(
            all(original == fitted for original, fitted, _, _ in rendered_labels)
        )
        self.assertTrue(
            all(width <= max_width for _, _, width, max_width in rendered_labels)
        )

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

    def test_compact_study_hud_shows_candidates_above_controls(self):
        """Keep all three study candidates legible and separate on short displays."""
        pygame.font.init()
        screen = pygame.Surface((640, 480))
        candidates = (
            SearchLine(((0, 1), (2, 2)), 34),
            SearchLine(((0, 6), (2, 5)), 21),
            SearchLine(((1, 4), (3, 4)), 12),
        )
        wrapped_calls = []

        def record_wrapped_text(*args):
            result = _draw_wrapped_text(*args)
            wrapped_calls.append((args[1], args[2], result))
            return result

        with (
            patch("src.game.hud.PANEL_X", 384),
            patch("src.game.hud.PANEL_WIDTH", 240),
            patch("src.game.hud.HEIGHT", 480),
            patch("src.game.hud._draw_wrapped_text", side_effect=record_wrapped_text),
        ):
            controls = draw_game_hud(
                screen,
                Board(),
                "b",
                "study",
                [],
                False,
                False,
                analysis_score=125,
                analysis_move=candidates[0].move,
                analysis_top_moves=candidates,
                analysis_line=(
                    ((0, 1), (2, 2), None),
                    ((7, 1), (5, 2), None),
                ),
            )

        candidate_calls = [
            call for call in wrapped_calls if call[0].startswith(("1.", "2.", "3."))
        ]
        self.assertEqual(len(candidate_calls), 3)
        self.assertIn("-0.34", candidate_calls[0][0])
        self.assertNotIn(
            "Line: Knight b8-c6 Knight b1-c3",
            [call[0] for call in wrapped_calls],
        )
        candidates_bottom = max(call[1][1] + call[2] for call in candidate_calls)
        self.assertLessEqual(candidates_bottom, controls["help"].top)
        self.assertTrue(
            all(screen.get_rect().contains(rect) for rect in controls.values())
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
