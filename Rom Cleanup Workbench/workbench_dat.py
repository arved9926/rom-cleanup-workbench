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

"""Lists of known games, DAT files (P1 in docs/projekte.md): reading No-Intro's lists and keeping them.

Without an interface, and nothing in the program calls it yet: checking the collection against the lists and the
page for it come in later steps. The program brings no list along and fetches none; the user downloads No-Intro's
pack and chooses the file.

A list is read piece by piece, never as a whole, and one that is cut off or broken leaves the one before it as it is.
"""
from __future__ import annotations

import json
import re
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import BinaryIO
from xml.parsers import expat

from rom_cleanup_workbench import _CHUNK_SIZE, _ZIP_DEFECT_ERRORS, _ZIP_READ_ERRORS, game_key, parse_tag_groups
from translations import tr

NO_INTRO = "no-intro"
STANDARD = "standard"
PARENT_CLONE = "parent_clone"

MAX_LIST = 256 * 1024 * 1024  # bytes, unpacked; far above the largest list of the pack
MAX_PACK = 2 * 1024 * 1024 * 1024  # bytes, all lists of a ZIP file unpacked
MAX_FILES = 2000  # in a ZIP file
LIST_SUFFIXES = (".dat", ".xml")
_BATCH = 2000  # games written at once

# No-Intro's number of a system -> the standard name of the platform and the list's name. Cartridges only: Nintendo DS
# and 3DS, discs and arcade follow later, home computers have too many forms (disks, tapes) for a plain comparison.
# From https://wiki.no-intro.org/index.php?title=Systems, read 2026-12-30. That page says itself that it may be
# behind the database, so a name that is known counts more than a number (system_of_list).
LIST_SYSTEMS = {
    45: ("nes", "Nintendo - Nintendo Entertainment System"),
    31: ("fds", "Nintendo - Family Computer Disk System"),
    49: ("snes", "Nintendo - Super Nintendo Entertainment System"),
    77: ("satellaview", "Nintendo - Satellaview"),
    78: ("sufami", "Nintendo - Sufami Turbo"),
    24: ("n64", "Nintendo - Nintendo 64"),
    46: ("gb", "Nintendo - Game Boy"),
    47: ("gbc", "Nintendo - Game Boy Color"),
    23: ("gba", "Nintendo - Game Boy Advance"),
    15: ("virtualboy", "Nintendo - Virtual Boy"),
    14: ("pokemini", "Nintendo - Pokemon Mini"),
    26: ("mastersystem", "Sega - Master System - Mark III"),
    32: ("megadrive", "Sega - Mega Drive - Genesis"),
    17: ("sega32x", "Sega - 32X"),
    25: ("gamegear", "Sega - Game Gear"),
    19: ("sg1000", "Sega - SG-1000"),
    18: ("pico", "Sega - PICO"),
    12: ("pcengine", "NEC - PC Engine - TurboGrafx 16"),
    13: ("supergrafx", "NEC - PC Engine SuperGrafx"),
    35: ("ngp", "SNK - Neo Geo Pocket"),
    36: ("ngpc", "SNK - Neo Geo Pocket Color"),
    50: ("wswan", "Bandai - WonderSwan"),
    51: ("wswanc", "Bandai - WonderSwan Color"),
    88: ("atari2600", "Atari - 2600"),
    1: ("atari5200", "Atari - 5200"),
    74: ("atari7800", "Atari - 7800"),
    30: ("lynx", "Atari - Lynx"),
    2: ("jaguar", "Atari - Jaguar"),
    3: ("colecovision", "Coleco - ColecoVision"),
    105: ("intellivision", "Mattel - Intellivision"),
    9: ("odyssey2", "Magnavox - Odyssey 2"),
    16: ("videopacplus", "Philips - Videopac+"),
    7: ("vectrex", "GCE - Vectrex"),
    6: ("channelf", "Fairchild - Channel F"),
    22: ("supervision", "Watara - Supervision"),
    240: ("megaduck", "Welback - Mega Duck"),
    10: ("msx1", "Microsoft - MSX"),
    11: ("msx2", "Microsoft - MSX2"),
}
# What a list's name says about the form of the files, not about the system. Only these: "(Tapes)" or "(Digital)"
# is another list with other files.
_FORM_RE = re.compile(r"\s*\((?:Headered|Headerless|BigEndian|ByteSwapped|LittleEndian|Parent-Clone|FDS|QD|A78|BIN|LNX|"
                      r"LYX|BLL|J64|ROM|ABS|COF|\d{8}-\d{6})\)", re.IGNORECASE)
_PARENT_CLONE_RE = re.compile(r"\(Parent-Clone\)", re.IGNORECASE)
_VERSION_RE = re.compile(r"(\d{4})-?(\d{2})-?(\d{2})(?:[-_ T]?(\d{2}):?(\d{2}):?(\d{2}))?$")


class DatError(Exception):
    """A list that cannot be taken over; the text is for the user, already in the program's language."""


class _Stop(Exception):
    """The user stopped the import."""


@dataclass(frozen=True)
class DatRom:
    """A file of an entry; the checksums in lower case."""

    name: str
    size: int
    crc: str
    sha1: str | None = None
    sha256: str | None = None
    status: str | None = None  # verified, baddump
    merge: str | None = None


@dataclass
class DatGame:
    """An entry of a list. number and clone_of as they stand there: a clone names its parent by number or by name."""

    name: str
    number: str | None = None
    clone_of: str | None = None
    category: str | None = None
    releases: list[str] = field(default_factory=list)  # regions
    roms: list[DatRom] = field(default_factory=list)


@dataclass(frozen=True)
class DatHeader:
    number: int | None
    name: str
    version: str
    kind: str
    publisher: str | None  # None: not from No-Intro
    system: str | None  # None: no platform the program checks


@dataclass
class ImportOutcome:
    """What an import did. taken holds the names, newer how many of them replaced an earlier version; older the lists
    left alone because a newer one is there, with the version kept; broken the lists that could not be read."""

    taken: list[str] = field(default_factory=list)
    newer: int = 0
    older: list[tuple[str, str]] = field(default_factory=list)
    other: int = 0
    broken: list[str] = field(default_factory=list)
    stopped: bool = False

    def message(self) -> str:
        lines = [tr("dat.imported_one" if len(self.taken) == 1 else "dat.imported", taken=len(self.taken),
                    newer=self.newer, other=self.other)]
        if self.older:
            lines.append(tr("dat.older_left_one" if len(self.older) == 1 else "dat.older_left",
                            count=len(self.older)))
        return "\n".join(lines + self.broken)


# Reading ---------------------------------------------------------------------------------------------


class _Limited:
    """A file that ends with an error where it grows too large (a ZIP file's directory may say less than comes out)
    or cannot be read."""

    def __init__(self, handle: BinaryIO, name: str, limit: int):
        self._handle, self._name, self._left = handle, name, limit

    def read(self, size: int) -> bytes:
        try:
            chunk = self._handle.read(size)
        except (*_ZIP_DEFECT_ERRORS, *_ZIP_READ_ERRORS) as error:
            raise DatError(tr("dat.unreadable", name=self._name, error=error)) from error
        self._left -= len(chunk)
        if self._left < 0:
            raise DatError(tr("dat.too_large", name=self._name))
        return chunk


def open_dats(path: Path) -> Iterator[tuple[str, BinaryIO]]:
    """The lists in a file: itself, or every .dat and .xml of a ZIP file. Nothing is unpacked to the disk; each
    handle is good until the next one."""
    path = Path(path)
    try:
        if path.suffix.casefold() != ".zip":
            with open(path, "rb") as handle:
                yield path.name, _Limited(handle, path.name, MAX_LIST)
            return
        with zipfile.ZipFile(path) as archive:
            members = [info for info in archive.infolist()
                       if not info.is_dir() and info.filename.casefold().endswith(LIST_SUFFIXES)]
            if len(members) > MAX_FILES or sum(info.file_size for info in members) > MAX_PACK:
                raise DatError(tr("dat.too_large", name=path.name))
            for info in members:
                with archive.open(info) as handle:
                    name = PurePosixPath(info.filename.replace("\\", "/")).name
                    yield name, _Limited(handle, name, MAX_LIST)
    except (*_ZIP_DEFECT_ERRORS, *_ZIP_READ_ERRORS) as error:
        raise DatError(tr("dat.unreadable", name=path.name, error=error)) from error


def _count_of(path: Path) -> int:
    """How many lists a file holds, for the progress; 1 where it cannot be told."""
    if path.suffix.casefold() != ".zip":
        return 1
    try:
        with zipfile.ZipFile(path) as archive:
            return sum(1 for name in archive.namelist() if name.casefold().endswith(LIST_SUFFIXES))
    except (*_ZIP_DEFECT_ERRORS, *_ZIP_READ_ERRORS):
        return 1


def _checksum(text: str | None, length: int) -> str | None:
    text = (text or "").strip().casefold()
    return text if len(text) == length and not text.strip("0123456789abcdef") else None


class _Reader:
    """Takes the XML apart; finished entries wait in games."""

    def __init__(self, name: str):
        self.name = name
        self.header: dict[str, str] = {}
        self.header_done = False
        self.games: list[DatGame] = []
        self.entries = 0  # every entry, also those left out
        self._game: DatGame | None = None
        self._path: list[str] = []
        self._text: list[str] = []
        self.parser = expat.ParserCreate()
        self.parser.buffer_text = True
        self.parser.StartElementHandler = self._start
        self.parser.EndElementHandler = self._end
        self.parser.CharacterDataHandler = self._text.append
        self.parser.EntityDeclHandler = self._entity

    def _entity(self, *_args) -> None:
        # entities of its own can blow a small file up without end; no list needs them
        raise DatError(tr("dat.not_a_dat", name=self.name))

    def _start(self, tag: str, values: dict[str, str]) -> None:
        self._text.clear()
        if not self._path and tag != "datafile":
            raise DatError(tr("dat.not_a_dat", name=self.name))
        self._path.append(tag)
        if len(self._path) == 2 and tag in ("game", "machine"):
            if not self.header_done:
                raise DatError(tr("dat.not_a_dat", name=self.name))
            self.entries += 1
            self._game = DatGame(values.get("name", "").strip(), values.get("id") or None,
                                 values.get("cloneofid") or values.get("cloneof") or None)
        elif self._game is not None and len(self._path) == 3:
            if tag == "archive":  # the export of No-Intro's database is built differently
                raise DatError(tr("dat.database_export", name=self.name))
            if tag == "rom":
                self._rom(values)
            elif tag == "release" and (region := values.get("region", "").strip()):
                if region not in self._game.releases:
                    self._game.releases.append(region)

    def _rom(self, values: dict[str, str]) -> None:
        size, crc = values.get("size", "").strip(), _checksum(values.get("crc"), 8)
        if crc is None or not (size.isascii() and size.isdigit()) or len(size) > 18:
            return  # not dumped yet, or known by name only: nothing to compare with
        self._game.roms.append(DatRom(
            values.get("name", "").strip(), int(size), crc, _checksum(values.get("sha1"), 40),
            _checksum(values.get("sha256"), 64), (values.get("status") or "").casefold() or None,
            values.get("merge") or None))

    def _end(self, tag: str) -> None:
        text = "".join(self._text).strip()
        self._text.clear()
        if len(self._path) == 3 and self._path[1] == "header":
            self.header.setdefault(tag, text)
        elif len(self._path) == 2 and tag == "header":
            self.header_done = True
        elif self._game is not None and len(self._path) == 3 and tag == "category":
            self._game.category = self._game.category or text or None
        elif self._game is not None and len(self._path) == 2:
            if self._game.name and self._game.roms:
                self.games.append(self._game)
            self._game = None
        self._path.pop()


def read_dat(handle: BinaryIO, name: str) -> tuple[DatHeader, Iterator[DatGame]]:
    """The header of a list and its entries, which are read only while they are asked for: whoever needs just the
    header reads no further. Entries without size or checksum are left out, unknown fields ignored. DatError where it
    is no list, also in the middle of the entries."""
    reader = _Reader(name)

    def feed() -> bool:
        """Reads on; False at the end of a complete file."""
        chunk = handle.read(_CHUNK_SIZE)
        try:
            reader.parser.Parse(chunk, not chunk)
        except expat.ExpatError as error:
            raise DatError(tr("dat.broken" if reader.header_done else "dat.not_a_dat", name=name)) from error
        return bool(chunk)

    def entries() -> Iterator[DatGame]:
        more = True
        while more:
            more = feed()
            yield from reader.games
            reader.games.clear()
        if not reader.entries:
            raise DatError(tr("dat.broken", name=name))

    first = handle.read(_CHUNK_SIZE)
    if re.match(rb"(?:\xef\xbb\xbf)?\s*(?:clrmamepro|emulator|game)\s*\(", first, re.IGNORECASE):
        raise DatError(tr("dat.text_format", name=name))
    try:
        reader.parser.Parse(first, False)
    except expat.ExpatError as error:
        raise DatError(tr("dat.broken" if reader.header_done else "dat.not_a_dat", name=name)) from error
    while not reader.header_done:
        if not feed():
            raise DatError(tr("dat.not_a_dat", name=name))
    return _header(reader.header, name), entries()


def _header(values: dict[str, str], file_name: str) -> DatHeader:
    number = values.get("id", "")
    number = int(number) if number.isascii() and number.isdigit() and len(number) < 10 else None
    name = values.get("name", "")
    kind = PARENT_CLONE if _PARENT_CLONE_RE.search(name) or _PARENT_CLONE_RE.search(file_name) else STANDARD
    if kind == PARENT_CLONE and not _PARENT_CLONE_RE.search(name):
        name += " (Parent-Clone)"  # beside the standard list of the same name, not in its place
    source = " ".join(values.get(key, "") for key in ("homepage", "url", "author", "tos")).casefold()
    publisher = NO_INTRO if "no-intro" in source or "nointro" in source else None
    header = DatHeader(number, name, values.get("version", "") or values.get("date", ""), kind, publisher, None)
    return replace(header, system=system_of_list(header))


def _name_key(name: str) -> str:
    """A list's name without what differs between its editions: "Atari - Atari 7800 (BIN)" = "Atari - 7800"."""
    maker, dash, rest = _FORM_RE.sub("", name).strip().casefold().partition(" - ")
    if rest.startswith(maker + " "):  # the pack repeats some makers: "Atari - Atari 2600"
        rest = rest[len(maker) + 1:]
    return maker + dash + re.sub(r"[\s-]+", " ", rest)


_NAMES = {_name_key(name): system for system, name in LIST_SYSTEMS.values()}


def system_of_list(header: DatHeader) -> str | None:
    """The platform a list belongs to, by its standard name; None for lists of others and platforms not checked."""
    if header.publisher != NO_INTRO:
        return None
    by_name = _NAMES.get(_name_key(header.name))
    if by_name is not None or header.number not in LIST_SYSTEMS:
        return by_name
    return LIST_SYSTEMS[header.number][0]


# Keeping ---------------------------------------------------------------------------------------------


def has_lists(collection) -> bool:
    """Whether any list is there; creates nothing."""
    if not collection._db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'dat_lists'").fetchone():
        return False
    return collection._db.execute("SELECT 1 FROM dat_lists LIMIT 1").fetchone() is not None


def _version_key(version: str) -> tuple | None:
    """A version as a date to compare ("20261220-123456"); None for any other text."""
    match = _VERSION_RE.match(version.strip())
    return tuple(int(part or 0) for part in match.groups()) if match else None


def is_older(version: str, than: str) -> bool:
    """Only where both are dates: other versions cannot be compared, and what the user chose counts."""
    own, other = _version_key(version), _version_key(than)
    return own is not None and other is not None and own < other


class DatStore:
    """The lists, in the database of the game repository.

    The tables are created here and not with the others, as in workbench_screenscraper.AnswerStore: an older program
    opens the database as before, and without an import there are none.
    """

    _SCHEMA = """
    -- system: the standard name of the platform (workbench_platforms); kind: standard or parent_clone
    CREATE TABLE IF NOT EXISTS dat_lists (
        id INTEGER PRIMARY KEY,
        publisher TEXT NOT NULL,
        number INTEGER,
        name TEXT NOT NULL,
        version TEXT NOT NULL,
        kind TEXT NOT NULL,
        system TEXT NOT NULL,
        imported TEXT NOT NULL,
        UNIQUE (publisher, name)
    );
    -- title_key: game_key of the name without brackets; clone_of: the parent's number or name; releases: JSON
    CREATE TABLE IF NOT EXISTS dat_games (
        id INTEGER PRIMARY KEY,
        list_id INTEGER NOT NULL REFERENCES dat_lists(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        title_key TEXT NOT NULL,
        number TEXT,
        clone_of TEXT,
        category TEXT,
        releases TEXT
    );
    CREATE TABLE IF NOT EXISTS dat_roms (
        game_id INTEGER NOT NULL REFERENCES dat_games(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        size INTEGER,
        crc TEXT,
        sha1 TEXT,
        sha256 TEXT,
        status TEXT,
        "merge" TEXT
    );
    CREATE INDEX IF NOT EXISTS dat_roms_crc ON dat_roms (crc, size);
    CREATE INDEX IF NOT EXISTS dat_roms_game ON dat_roms (game_id);
    CREATE INDEX IF NOT EXISTS dat_games_title ON dat_games (list_id, title_key);
    """

    def __init__(self, collection):
        self._db = collection._db
        with self._db:
            self._db.executescript(self._SCHEMA)

    def lists(self) -> list[tuple[int, DatHeader]]:
        """Every list with its id, by platform and name."""
        return [(row[0], DatHeader(*row[1:])) for row in self._db.execute(
            "SELECT id, number, name, version, kind, publisher, system FROM dat_lists ORDER BY system, name")]

    def version_of(self, header: DatHeader) -> str | None:
        """The version of the list of this name; None if there is none yet."""
        row = self._db.execute("SELECT version FROM dat_lists WHERE publisher = ? AND name = ?",
                               (header.publisher, header.name)).fetchone()
        return row[0] if row else None

    def remove(self, list_id: int) -> None:
        with self._db:
            self._db.execute("DELETE FROM dat_lists WHERE id = ?", (list_id,))

    def save(self, header: DatHeader, games: Iterator[DatGame], stop=None) -> int:
        """Puts a list in the place of the one of the same name; returns the number of its entries. All or nothing:
        an error or a stop in between leaves the earlier one."""
        with self._db:
            self._db.execute("DELETE FROM dat_lists WHERE publisher = ? AND name = ?", (header.publisher, header.name))
            list_id = self._db.execute(
                "INSERT INTO dat_lists (publisher, number, name, version, kind, system, imported) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (header.publisher, header.number, header.name, header.version, header.kind, header.system,
                 datetime.now().isoformat(timespec="seconds"))).lastrowid
            game_id = self._db.execute("SELECT COALESCE(MAX(id), 0) FROM dat_games").fetchone()[0]
            count, batch = 0, []
            for game in games:
                batch.append(game)
                count += 1
                if len(batch) == _BATCH:
                    self._write(list_id, game_id, batch)
                    game_id += len(batch)
                    batch = []
                    if stop is not None and stop.is_set():
                        raise _Stop
            self._write(list_id, game_id, batch)
            return count

    def _write(self, list_id: int, last_id: int, games: list[DatGame]) -> None:
        numbered = list(enumerate(games, last_id + 1))
        self._db.executemany(
            "INSERT INTO dat_games (id, list_id, name, title_key, number, clone_of, category, releases) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ((game_id, list_id, game.name, title_key(game.name), game.number, game.clone_of, game.category,
              json.dumps(game.releases, ensure_ascii=False) if game.releases else None) for game_id, game in numbered))
        self._db.executemany(
            'INSERT INTO dat_roms (game_id, name, size, crc, sha1, sha256, status, "merge") '
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ((game_id, rom.name, rom.size, rom.crc, rom.sha1, rom.sha256, rom.status, rom.merge)
             for game_id, game in numbered for rom in game.roms))


def title_key(name: str) -> str:
    """The name of an entry as the collection's games are compared. Entries have no suffix, so one is added:
    otherwise the end of "Vol.2" would be taken for it."""
    return game_key(parse_tag_groups(name + ".rom")[0])


def import_lists(root: Path, path: Path, progress=None, stop=None, older: bool = False) -> ImportOutcome:
    """Reads the lists of a file, or of No-Intro's pack as a ZIP file, into the database.

    Lists of other platforms are counted only. A list older than the one there is left alone and named, unless older
    is True. A broken list in a pack does not hold up the others; a single file that is none raises DatError.
    progress(done, total, name) after each list; stop: an event, what is done by then stays.
    """
    from workbench_db import Collection

    path, outcome = Path(path), ImportOutcome()
    total, done = _count_of(path), 0
    if not total:
        raise DatError(tr("dat.not_a_dat", name=path.name))
    single = path.suffix.casefold() != ".zip"
    with Collection(root) as collection:
        store = None  # its tables only once there is a list to take over
        for name, handle in open_dats(path):
            if stop is not None and stop.is_set():
                outcome.stopped = True
                break
            try:
                header, games = read_dat(handle, name)
                if header.system is None:
                    outcome.other += 1
                else:
                    store = store or DatStore(collection)
                    known = store.version_of(header)
                    if known is not None and not older and is_older(header.version, known):
                        outcome.older.append((header.name, known))
                    else:
                        store.save(header, games, stop)
                        outcome.taken.append(header.name)
                        outcome.newer += known is not None and is_older(known, header.version)
            except _Stop:
                outcome.stopped = True
                break
            except DatError as error:
                if single:
                    raise
                outcome.broken.append(str(error))
            done += 1
            if progress is not None:
                progress(done, total, name)
    return outcome
