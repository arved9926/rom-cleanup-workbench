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

"""One picture that says more, for devices that show a single picture per game and nothing else (Merkliste 323): the
screenshot, and below it a line with the stars, the number of players and the year.

A clean screenshot loses at its top and bottom together as much as the line needs, so that the device shows it larger;
a picture that is put together already (with box and logo) stays whole. No text but numbers: it fits every language.

The picture's file time holds a check number of all it is made from. So the next export sees in the listing of the
folder whether it is still right, without opening it and without a list of its own.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import ClassVar

WIDTH, HEIGHT = 640, 480  # the picture with its line is never larger
SIZE = 300 * 1024  # bytes such a picture takes, about: known only once it is drawn
_LINE, _TEXT = 60, 50  # the height of the line, and of its characters
_NARROW = 420  # a narrower picture gets edges, so that the line has room
_BACK, _LIGHT, _GOLD, _DARK = "#12141c", "#e8eaf0", "#ffc83d", "#4a4d58"
_FINE = 3  # the line is drawn so many times larger, for smooth edges
_DRAWING = 1  # another number: all pictures are made again
_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
# The screens of the old consoles and arcade machines: a picture of just that size without transparent parts is a
# screenshot as it was taken.
SCREENS = {(160, 102), (160, 144), (160, 152), (224, 144), (240, 160), (256, 192), (256, 224), (256, 232), (256, 239),
           (256, 240), (288, 224), (304, 224), (320, 200), (320, 224), (320, 240), (384, 224),
           (224, 256), (224, 288), (224, 320), (240, 320)}
_FIRST_TIME, _TIMES = 978307200, 2 ** 27  # 2001; four seconds apart (FAT keeps two) they end in 2018


@dataclass(frozen=True)
class Composed:
    """What one picture is made of besides its source."""

    clean: bool | None  # a screenshot; None: its size and its transparent parts decide
    stars: float  # 0 to 5; 0: none are shown
    players: str
    year: str
    time: int  # the file time that says all of this
    SIZE: ClassVar[int] = SIZE

    def is_at(self, status) -> bool:
        """Whether the file with this os.stat_result is this very picture."""
        return abs(status.st_mtime - self.time) <= 2


def can_compose() -> bool:
    """Whether pictures can be drawn here (Pillow with its fonts, and the program's own font)."""
    from workbench_font import FOLDER

    try:
        from PIL import ImageDraw, ImageFont  # noqa: F401
        from PIL import _imagingft  # noqa: F401
    except ImportError:
        return False
    return (FOLDER / "ShareTechMono-Regular.ttf").is_file()


def is_composed(status) -> bool:
    """Whether a file's time is one of this module's: no other export writes such old pictures."""
    return _FIRST_TIME - 2 <= status.st_mtime <= _FIRST_TIME + 4 * _TIMES + 2


def picture(media: dict, otherwise) -> tuple[str | None, bool | None]:
    """(path, whether it is a clean screenshot): the screenshot, else the picture, else what otherwise(media) takes."""
    for category, clean in (("screenshot", True), ("image", None)):
        for path in media.get(category, []):
            if PurePosixPath(path).suffix.casefold() in _SUFFIXES:
                return path, clean
    return otherwise(media), False


def composed(item: dict, source: Path, status, clean: bool | None) -> Composed:
    """The picture of a game (its gamelist entry) from source, whose os.stat_result is status. What the entry does
    not say, or says in no form a line of numbers can show, is left out."""
    try:
        rating = float(str(item.get("rating") or 0).replace(",", "."))
    except ValueError:
        rating = 0.0
    stars = round(max(0.0, min(1.0, rating)) * 5, 1) if rating == rating else 0.0
    players = re.fullmatch(r"(\d{1,2})(?:\s*-\s*(\d{1,2}))?(\+?)", str(item.get("players") or "").strip())
    players = "" if players is None or not int(players[2] or players[1]) else (
        players[1] + (f"-{players[2]}" if players[2] else "") + players[3])
    year = re.search(r"(?:19|20)\d\d", str(item.get("release_date") or ""))
    year = year[0] if year else ""
    stamp = (source.name, status.st_size, int(status.st_mtime)) if status is not None else (source.name,)
    number = int.from_bytes(hashlib.sha256(repr((_DRAWING, *stamp, clean, stars, players, year)).encode()).digest()[:8],
                            "big")
    return Composed(clean, stars, players, year, _FIRST_TIME + 4 * (number % _TIMES))


def compose(source: Path, parts: Composed):
    """The finished picture (PIL.Image)."""
    from PIL import Image

    with Image.open(source) as opened:
        size = opened.size
        whole = opened.convert("RGBA")
    visible = whole.getchannel("A")
    clean = parts.clean if parts.clean is not None else size in SCREENS and visible.getextrema()[0] == 255
    box = visible.point(lambda value: 255 if value > 40 else 0).getbbox()
    if box is not None:
        whole = whole.crop(box)
    line = _LINE if parts.stars or parts.players or parts.year else 0
    if clean and line:  # with its line it gets the shape it had without
        cut = round(whole.height * line / min(HEIGHT, whole.height * WIDTH / whole.width) / 2)
        if 0 < cut < whole.height // 4:
            whole = whole.crop((0, cut, whole.width, whole.height - cut))
    scale = min(WIDTH / whole.width, (HEIGHT - line) / whole.height)
    whole = whole.resize((max(1, round(whole.width * scale)), max(1, round(whole.height * scale))), Image.LANCZOS)
    width = max(whole.width, _NARROW if line else 0)
    result = Image.new("RGB", (width, whole.height + line), _BACK)
    result.paste(whole, ((width - whole.width) // 2, 0), whole)
    if line:
        result.paste(_line(parts, width), (0, whole.height))
    return result


def _line(parts: Composed, width: int):
    """Stars, players and year, close together in the middle."""
    from PIL import Image, ImageDraw, ImageFont
    from workbench_font import FOLDER

    room, height = width * _FINE, _LINE * _FINE
    line = Image.new("RGB", (room, height), _BACK)
    draw = ImageDraw.Draw(line)
    size = _TEXT * _FINE
    while True:
        font = ImageFont.truetype(str(FOLDER / "ShareTechMono-Regular.ttf"), size)
        widths = ([4.0 * size] if parts.stars else []) + (
            [0.95 * size + draw.textlength(parts.players, font=font)] if parts.players else []) + (
            [draw.textlength(parts.year, font=font)] if parts.year else [])
        needed = sum(widths) + 0.5 * size * (len(widths) - 1)
        if needed <= room - 10 * _FINE or size <= 14 * _FINE:
            break
        size -= _FINE
    left, middle = (room - needed) / 2, height / 2
    if parts.stars:
        for number in range(5):
            _star(line, left + size * (0.4 + 0.8 * number), middle, size * 0.4, max(0.0, min(1.0, parts.stars - number)))
        left += 4.5 * size
    if parts.players:
        unit, centre = size / 30, left + 0.4 * size
        draw.ellipse((centre - 6 * unit, middle - 12 * unit, centre + 6 * unit, middle), fill=_LIGHT)
        draw.pieslice((centre - 11 * unit, middle, centre + 11 * unit, middle + 24 * unit), 180, 360, fill=_LIGHT)
        draw.text((left + 0.95 * size, middle), parts.players, font=font, fill=_LIGHT, anchor="lm")
        left += 1.45 * size + draw.textlength(parts.players, font=font)
    if parts.year:
        draw.text((left, middle), parts.year, font=font, fill=_LIGHT, anchor="lm")
    return line.resize((width, _LINE), Image.LANCZOS)


def _star(line, x: float, y: float, radius: float, full: float) -> None:
    """A star, golden from its left edge as far as it is full."""
    from math import cos, pi, sin

    from PIL import Image, ImageDraw

    points = [(x + radius * (1 if number % 2 == 0 else 0.42) * sin(number * pi / 5),
               y - radius * (1 if number % 2 == 0 else 0.42) * cos(number * pi / 5)) for number in range(10)]
    mask = Image.new("1", line.size)
    ImageDraw.Draw(mask).polygon(points, fill=1)
    line.paste(_DARK, (0, 0, *line.size), mask)
    edge = round(x - radius + 2 * radius * full)
    if full > 0:
        ImageDraw.Draw(mask).rectangle((edge, 0, *line.size), fill=0)
        line.paste(_GOLD, (0, 0, *line.size), mask)


def write(source: Path, part: Path, parts: Composed) -> None:
    """Draws the picture into the file part and gives it its time. A PNG that cannot be read here goes along as it is:
    the device may show it all the same."""
    try:
        drawn = compose(source, parts)
    except Exception as error:  # Pillow raises many kinds for damaged pictures; one with a number is the drive's
        if getattr(error, "errno", None) is not None or source.suffix.casefold() != ".png":
            raise
        shutil.copyfile(source, part)
    else:
        drawn.save(part, "PNG")
    with suppress(OSError):  # a drive that takes no times: the picture is made again with every export
        os.utime(part, (parts.time, parts.time))
