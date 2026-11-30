"""Text layout helpers for lesson pages."""

from __future__ import annotations

from whiteboard.common.drawing import text_size


def wrap_text(text: str, max_width: int, scale: float, thickness: int = 2) -> list[str]:
    """Cut ``text`` into lines that are at most ``max_width`` pixels wide.

    Each ``"\\n"`` starts a new paragraph (an empty paragraph gives an empty line). Words are
    never split: a word wider than ``max_width`` simply gets its own, too wide, line.
    """
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = words[0]
        for word in words[1:]:
            candidate = f"{line} {word}"
            if text_size(candidate, scale, thickness)[0] <= max_width:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines
