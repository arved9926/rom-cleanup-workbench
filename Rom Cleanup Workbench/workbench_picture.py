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

"""What a picture shows: a box, a scene of the game, a logo ... (project list, P9).

A small neural network looks at a picture shrunk to 48 x 48 points and says how probable each kind is. The scraper
uses it if the user wants it to: a box art that is none is then a gap, and ScreenScraper is asked for the right one.
Nothing is deleted or moved because of it.

The network was trained outside the program; picture_net.bin holds only its weights, a byte each. Pillow shrinks the
picture, everything else is plain Python: two layers that look at small squares, two that join what they found.
"""

from __future__ import annotations

import json
import math
import sqlite3
import struct
from array import array
from functools import lru_cache
from importlib.util import find_spec
from operator import mul
from pathlib import Path

NET_FILE = Path(__file__).parent / "picture_net.bin"
KINDS = ("cover", "box", "screenshot", "logo", "cartridge", "mix")
# Media category of the scraper -> the kinds that are right there. Not "image": a list shows what the user likes.
RIGHT = {"boxart": ("cover", "box"), "wheel": ("logo",)}
DOUBT = 0.3  # less probable than this: the picture is fetched anew
_SIZE = 48
_EVEN = 8  # a picture whose colours differ by less shows nothing

_dot = getattr(math, "sumprod", None) or (lambda left, right: sum(map(mul, left, right)))  # sumprod: Python 3.12


@lru_cache(maxsize=1)
def _net() -> tuple[str, dict]:
    """(the version of the weights, layer -> [(weights, bias) per output])."""
    data = NET_FILE.read_bytes()
    length, = struct.unpack("<I", data[:4])
    head = json.loads(data[4:4 + length])
    place, layers = 4 + length, {}
    for name, outputs, inputs in head["layers"]:
        scales = array("f", data[place:place + 4 * outputs])
        biases = array("f", data[place + 4 * outputs:place + 8 * outputs])
        place += 8 * outputs
        rows = []
        for scale, bias in zip(scales, biases):
            rows.append(([value * scale for value in array("b", data[place:place + inputs])], bias))
            place += inputs
        layers[name] = rows
    return head["version"], layers


def there() -> bool:
    """Whether this program has the network: a release may come without it, and then nothing offers to look."""
    return NET_FILE.is_file()


def can_look() -> bool:
    """Pillow is in all packages; who starts the program from its source may not have it."""
    return find_spec("PIL") is not None


def _read(path: Path):
    """(the points on middle grey, how opaque each is, width / height)."""
    from PIL import Image

    with Image.open(path) as picture:
        shape = picture.width / picture.height
        if picture.format == "JPEG":
            picture.draft("RGB", (4 * _SIZE, 4 * _SIZE))
        small = picture.convert("RGBA").resize((_SIZE, _SIZE), Image.BILINEAR, reducing_gap=2.0)
    return small.tobytes(), shape


def _squares(points: list, width: int, channels: int, size: int, step: int, edge: int) -> list[list]:
    """The squares of size x size points every step points, row by row, with an edge of zeros around the whole."""
    empty = [0.0] * ((width + 2 * edge) * channels)
    side = [0.0] * (edge * channels)
    row = width * channels
    rows = [empty] * edge + [side + points[start:start + row] + side for start in range(0, len(points), row)] + [
        empty] * edge
    squares = []
    for top in range(0, len(rows) - size + 1, step):
        for left in range(0, width + 2 * edge - size + 1, step):
            square = []
            for line in rows[top:top + size]:
                square += line[left * channels:(left + size) * channels]
            squares.append(square)
    return squares


def _layer(rows: list, vector: list) -> list:
    return [value if (value := _dot(weights, vector) + bias) > 0 else 0.0 for weights, bias in rows]


def probabilities(path: Path) -> dict[str, float] | None:
    """How probable each kind is, together 1; all 0 for a picture of one colour. None: it cannot be read."""
    try:
        data, shape = _read(path)
    except Exception:  # noqa: BLE001 - Pillow raises many kinds of errors for damaged pictures
        return None
    points = []
    for start in range(0, len(data), 4):
        red, green, blue, opaque = data[start:start + 4]
        if opaque == 255:
            points += (red / 255, green / 255, blue / 255, 1.0)
        else:
            part = opaque / 255
            grey = 0.5 * (1 - part)
            points += (red / 255 * part + grey, green / 255 * part + grey, blue / 255 * part + grey, part)
    if all(max(points[channel::4]) - min(points[channel::4]) < _EVEN / 255 for channel in range(4)):
        return dict.fromkeys(KINDS, 0.0)
    _version, layers = _net()
    first = [value for square in _squares(points, _SIZE, 4, 8, 4, 2) for value in _layer(layers["first"], square)]
    second = [value for square in _squares(first, 12, len(layers["first"]), 3, 2, 1)
              for value in _layer(layers["second"], square)]
    joined = _layer(layers["joined"], second + [math.log(shape), sum(points[3::4]) / _SIZE ** 2])
    last = [_dot(weights, joined) + bias for weights, bias in layers["last"]]
    highest = max(last)
    parts = [math.exp(value - highest) for value in last]
    return {kind: part / sum(parts) for kind, part in zip(KINDS, parts)}


def is_right(found: dict[str, float] | None, category: str) -> bool:
    """Whether a picture can stay as this category; one that cannot be judged stays."""
    return found is None or sum(found[kind] for kind in RIGHT[category]) >= DOUBT


class Judge:
    """Looks at pictures and remembers in the database what it saw: a file is looked at again only once it or the
    network has changed."""

    def __init__(self, database: sqlite3.Connection):
        self._db = database
        self._version = _net()[0]
        self._seen: dict[Path, dict | None] = {}
        with database:
            database.execute("CREATE TABLE IF NOT EXISTS picture_kinds (path TEXT PRIMARY KEY, stamp TEXT NOT NULL, "
                             "found TEXT)")

    def look(self, paths, progress=None) -> dict[Path, dict | None]:
        """path -> its probabilities, None for one that is not there or cannot be read. progress(number, count):
        for the pictures not seen before."""
        from concurrent.futures import ThreadPoolExecutor

        seen, new, paths = self._seen, {}, list(dict.fromkeys(paths))
        for path in paths:
            if path in seen:
                continue
            try:
                status = path.stat()
            except OSError:
                seen[path] = None
                continue
            stamp = f"{self._version} {status.st_size} {status.st_mtime_ns}"
            row = self._db.execute("SELECT stamp, found FROM picture_kinds WHERE path = ?", (str(path),)).fetchone()
            if row is not None and row[0] == stamp:
                seen[path] = json.loads(row[1]) if row[1] else None
            else:
                new[path] = stamp
        rows = []
        pool = ThreadPoolExecutor(4)  # only for reading: a network drive answers several requests at once
        try:
            for number, (path, found) in enumerate(zip(new, pool.map(probabilities, new)), 1):
                seen[path] = found
                rows.append((str(path), new[path], json.dumps(found) if found else None))
                if progress:
                    progress(number, len(new))
        finally:  # also when stopped: what was seen is kept
            pool.shutdown(cancel_futures=True)
            with self._db:
                self._db.executemany("INSERT OR REPLACE INTO picture_kinds VALUES (?, ?, ?)", rows)
        return {path: seen[path] for path in paths}
