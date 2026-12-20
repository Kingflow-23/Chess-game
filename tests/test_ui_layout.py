import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
from unittest.mock import patch

from settings import HEIGHT, WIDTH
from src.game.hud import draw_ai_settings, draw_quick_help
from src.game.text import fit_font, fit_text, wrap_text
from src.players import AISettings


class TextLayoutTests(unittest.TestCase):
    def test_wrapped_lines_stay_within_the_available_width(self):
        font = pygame.font.SysFont("segoeui", 22)
        lines = wrap_text(
            "A long sentence should wrap before it can spill out of its panel.",
            font,
            180,
        )

        self.assertGreater(len(lines), 1)
        self.assertTrue(all(font.size(line)[0] <= 180 for line in lines))

    def test_single_line_font_fits_the_settings_heading(self):
        font = fit_font("Computer player settings", 300, 32, 16, True)

        self.assertLessEqual(font.size("Computer player settings")[0], 300)

    def test_long_one_line_label_is_shortened_to_its_box(self):
        font = pygame.font.SysFont("segoeui", 16)
        fitted = fit_text("A setting error with a very long file path", font, 160)

        self.assertLessEqual(font.size(fitted)[0], 160)
        self.assertTrue(fitted.endswith("..."))

    def test_settings_and_quick_help_draw_inside_the_screen(self):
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

        rects = [
            rect
            for pair in controls.values()
            for rect in pair
        ] + [theme_rect, close_rect, help_close]
        self.assertTrue(all(bounds.contains(rect) for rect in rects))

    def test_settings_modal_controls_fit_smaller_desktop_sizes(self):
        for width, height in ((800, 600), (640, 480)):
            with self.subTest(size=(width, height)):
                screen = pygame.Surface((width, height))
                with patch("src.game.hud.WIDTH", width), patch(
                    "src.game.hud.HEIGHT", height
                ):
                    controls, theme_rect, close_rect = draw_ai_settings(
                        screen, AISettings(), 0, "classic", ""
                    )

                bounds = screen.get_rect()
                rects = [
                    rect
                    for pair in controls.values()
                    for rect in pair
                ] + [theme_rect, close_rect]
                self.assertTrue(all(bounds.contains(rect) for rect in rects))


if __name__ == "__main__":
    unittest.main()
