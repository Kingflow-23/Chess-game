"""Small text-layout helpers shared by Pygame screens and panels."""

import pygame


def fit_font(
    text: str,
    max_width: int,
    max_size: int,
    min_size: int = 12,
    bold: bool = False,
) -> pygame.font.Font:
    """
    Select the largest available system-font size that fits a single line.

    Checks sizes from ``max_size`` down to ``min_size`` using rendered pixel
    width and returns the minimum-size font if even that size is too wide.
    """
    for size in range(max_size, min_size - 1, -1):
        font = pygame.font.SysFont("segoeui", size, bold=bold)
        if font.size(text)[0] <= max_width:
            return font
    return pygame.font.SysFont("segoeui", min_size, bold=bold)


def fit_text(text: str, font: pygame.font.Font, max_width: int) -> str:
    """
    Preserve a label when it fits, otherwise shorten it with an ellipsis.

    Trims at word boundaries where possible and then at character boundaries
    for long unbroken strings. Returns an empty string if no prefix fits.
    """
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


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """
    Break paragraphs into rendered lines no wider than ``max_width``.

    Explicit blank lines remain blank; oversized individual words are split
    into character chunks so the screen layout remains bounded even for long
    identifiers or unspaced text.
    """
    max_width = max(1, max_width)
    lines: list[str] = []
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
