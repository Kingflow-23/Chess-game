"""Small text-layout helpers shared by Pygame screens and panels."""

from typing import List

import pygame


def fit_font(
    text: str,
    max_width: int,
    max_size: int,
    min_size: int = 12,
    bold: bool = False,
) -> pygame.font.Font:
    """Choose the largest system font size that keeps one line inside a width."""
    for size in range(max_size, min_size - 1, -1):
        font = pygame.font.SysFont("segoeui", size, bold=bold)
        if font.size(text)[0] <= max_width:
            return font
    return pygame.font.SysFont("segoeui", min_size, bold=bold)


def fit_text(text: str, font: pygame.font.Font, max_width: int) -> str:
    """Keep a one-line label within its box, shortening it only if necessary."""
    if font.size(text)[0] <= max_width:
        return text

    suffix = "..."
    trimmed = text.rstrip()
    while trimmed and font.size(trimmed + suffix)[0] > max_width:
        boundary = trimmed.rfind(" ")
        trimmed = trimmed[:boundary] if boundary > 0 else trimmed[:-1]
    if not trimmed:
        return ""
    return trimmed + suffix


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> List[str]:
    """Wrap words to a pixel width, preserving intentional blank lines."""
    max_width = max(1, max_width)
    lines: List[str] = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph:
            lines.append("")
            continue

        line = ""
        for word in paragraph.split():
            if font.size(word)[0] > max_width:
                if line:
                    lines.append(line)
                    line = ""
                part = ""
                for character in word:
                    if part and font.size(part + character)[0] > max_width:
                        lines.append(part)
                        part = character
                    else:
                        part += character
                word = part
            candidate = f"{line} {word}".strip()
            if line and font.size(candidate)[0] > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
    return lines
