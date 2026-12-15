# Rom Cleanup Workbench
# Copyright (C) 2026 M. Kärcher
#
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with this program.
# If not, see <https://www.gnu.org/licenses/>.

"""Draws the program's icon (Merkliste 117): the round badge made simple, its rings and colors around one game
cartridge with a star, so that it can still be told at 16 pixels. The badge itself is too fine for that.

    python installer/make_icon.py

writes icon.ico (Windows: 16 to 256 pixels) and icon.png (256 pixels: Linux, the window) next to the program.
Needs Pillow. Run it again only after changing the drawing; both files lie in the repository."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

BROWN, DARK = "#3A1A10", "#14110E"
ORANGE, YELLOW, CREAM = "#DD5A22", "#F2A733", "#FBF3E2"
SHELL, EDGE, SLOT = "#B9B4B8", "#4A4348", "#8A848A"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def star(draw, x: float, y: float, size: float, color: str) -> None:
    """A four-pointed sparkle, as in the badge."""
    points = []
    for step in range(8):
        length = size if step % 2 == 0 else size * 0.3
        angle = math.pi / 4 * step
        points.append((x + length * math.sin(angle), y - length * math.cos(angle)))
    draw.polygon(points, fill=color)


def icon(size: int) -> Image.Image:
    """Drawn eight times as large and made smaller, so that the edges are smooth. Up to 24 pixels with one ring
    and a bigger cartridge."""
    small = size <= 24
    scale = size * 8
    image = Image.new("RGBA", (scale, scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    def at(*values):
        return tuple(value * scale for value in values)

    def ring(margin: float, color: str) -> None:
        draw.ellipse(at(margin, margin, 1 - margin, 1 - margin), fill=color)

    ring(0.0, BROWN)
    if small:
        ring(0.05, YELLOW)
        ring(0.14, DARK)
        left, top, right, bottom = 0.24, 0.21, 0.76, 0.79
    else:
        ring(0.045, ORANGE)
        ring(0.095, YELLOW)
        ring(0.145, BROWN)
        ring(0.175, DARK)
        left, top, right, bottom = 0.29, 0.25, 0.71, 0.75
    width, height, line = right - left, bottom - top, 0.018
    # the cartridge: its shell, the narrower foot with the contacts, the label
    draw.rounded_rectangle(at(left + width * 0.14, bottom - height * 0.2, right - width * 0.14, bottom),
                           radius=0.02 * scale, fill=SLOT, outline=EDGE, width=round(line * scale))
    draw.rounded_rectangle(at(left, top, right, bottom - height * 0.1), radius=0.04 * scale, fill=SHELL,
                           outline=EDGE, width=round(line * scale))
    inner = (left + width * 0.16, top + height * 0.13, right - width * 0.16, bottom - height * 0.24)
    draw.rectangle(at(*inner), fill=CREAM)
    stripe = (inner[3] - inner[1]) / 5
    draw.rectangle(at(inner[0], inner[3] - 2 * stripe, inner[2], inner[3] - stripe), fill=YELLOW)
    draw.rectangle(at(inner[0], inner[3] - stripe, inner[2], inner[3]), fill=ORANGE)
    if not small:
        star(draw, scale * 0.5, (inner[1] + 1.5 * stripe) * scale, 1.35 * stripe * scale, ORANGE)
        star(draw, scale * 0.755, scale * 0.335, 0.062 * scale, YELLOW)
        star(draw, scale * 0.25, scale * 0.655, 0.045 * scale, YELLOW)
    return image.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent.parent
    images = [icon(size) for size in SIZES]
    images[-1].save(folder / "icon.png", optimize=True)
    images[-1].save(folder / "icon.ico", sizes=[(size, size) for size in SIZES], append_images=images[:-1])
