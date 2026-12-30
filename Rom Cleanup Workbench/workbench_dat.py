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

"""Lists of known games, DAT files (P1 in docs/projekte.md): reading No-Intro's lists and checking files with them.

Without an interface. The program brings no list along and fetches none; the user downloads No-Intro's pack and
chooses the file. A list is read piece by piece, never as a whole, and one that is cut off or broken leaves the one
before it as it is.

A check only says what the lists know about a file's content; it changes no decision about what stays. The
collection is only read. What was read once is kept, and a further check reads new and changed files only.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
import zipfile
import zlib
from array import array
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


class DatEmpty(DatError):
    """A complete list without a single entry: No-Intro's pack holds some for formats nothing is known of yet."""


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
        lines = [tr("dat.import_stopped")] if self.stopped else []
        lines += [tr("dat.imported_one" if len(self.taken) == 1 else "dat.imported", taken=len(self.taken),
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
            raise DatEmpty(tr("dat.empty", name=name))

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
    -- The checksums of the collection's own files. member: the file in a ZIP file, '' for a plain one; form: as_is,
    -- bare (without what a copier or emulator put in front) or big_endian; size and mtime_ns: of the file on the
    -- disk, others there make the row worthless; sha1 and sha256 are NULL where only the ZIP file's directory was read.
    CREATE TABLE IF NOT EXISTS dat_sums (
        folder TEXT NOT NULL,
        rom TEXT NOT NULL,
        member TEXT NOT NULL,
        form TEXT NOT NULL,
        size INTEGER NOT NULL,
        mtime_ns INTEGER NOT NULL,
        form_size INTEGER NOT NULL,
        crc TEXT NOT NULL,
        sha1 TEXT,
        sha256 TEXT,
        PRIMARY KEY (folder, rom, member, form)
    ) WITHOUT ROWID;
    -- What the lists say about a file (RESULTS); detail: JSON, see Verdict.
    CREATE TABLE IF NOT EXISTS dat_results (
        folder TEXT NOT NULL,
        rom TEXT NOT NULL,
        size INTEGER NOT NULL,
        mtime_ns INTEGER NOT NULL,
        result TEXT NOT NULL,
        detail TEXT,
        PRIMARY KEY (folder, rom)
    ) WITHOUT ROWID;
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
                 datetime.now().isoformat(timespec="microseconds"))).lastrowid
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

    # The check ---------------------------------------------------------------------------------------

    def lists_of(self, system: str) -> list[DatHeader]:
        return [header for _list_id, header in self.lists() if header.system == system]

    def _state(self, system: str) -> str:
        """The lists of a system and when each came in: results hold only while this stays the same."""
        return "\n".join(f"{name}\t{version}\t{imported}" for name, version, imported in self._db.execute(
            "SELECT name, version, imported FROM dat_lists WHERE system = ? ORDER BY name", (system,)))

    def entries(self, crc: str, size: int) -> list[tuple]:
        """(name, list, system, status, sha1, sha256) of the entries with this checksum and size."""
        return self._db.execute(
            "SELECT g.name, l.name, l.system, r.status, r.sha1, r.sha256 FROM dat_roms r "
            "JOIN dat_games g ON g.id = r.game_id JOIN dat_lists l ON l.id = g.list_id "
            "WHERE r.crc = ? AND r.size = ?", (crc, size)).fetchall()

    def titles(self, system: str, key: str) -> list[tuple[str, int]]:
        """(name, size) of the files in the system's lists whose title is the same."""
        return self._db.execute(self._TITLES, (system, key)).fetchall()

    # CROSS JOIN keeps this order: SQLite otherwise went through every game of every list for each file.
    _TITLES = ("SELECT g.name, r.size FROM dat_lists l CROSS JOIN dat_games g ON g.list_id = l.id "
               "JOIN dat_roms r ON r.game_id = g.id WHERE l.system = ? AND g.title_key = ?")

    def files(self, folder: str) -> list[tuple]:
        """(name, size, time, error of the ZIP file) of a folder's files at the last scan."""
        return self._db.execute(
            "SELECT f.name, f.size, f.mtime_ns, f.zip_error_kind FROM files f JOIN platforms p ON p.id = f.platform_id "
            "WHERE p.folder = ? AND f.size IS NOT NULL AND f.mtime_ns IS NOT NULL", (folder,)).fetchall()

    def results(self, folder: str, system: str | None) -> dict[str, Verdict]:
        """The results that still hold: for the lists and the files as they are now."""
        if system is None or not (state := self._state(system)):
            return {}
        row = self._db.execute("SELECT stamp FROM stamps WHERE name = ?", (_state_key(folder),)).fetchone()
        if row is None or row[0] != state:
            return {}
        return {rom: Verdict.of(result, detail) for rom, result, detail in self._db.execute(
            "SELECT r.rom, r.result, r.detail FROM platforms p JOIN files f ON f.platform_id = p.id "
            "JOIN dat_results r ON r.folder = p.folder AND r.rom = f.name AND r.size = f.size "
            "AND r.mtime_ns = f.mtime_ns WHERE p.folder = ?", (folder,))}

    def known_sums(self, folder: str) -> dict[str, dict[str, list[Sum]]]:
        """file -> file in the ZIP file ('' for a plain one) -> its checksums, for the files as they are now."""
        found: dict[str, dict[str, list[Sum]]] = {}
        for rom, member, *values in self._db.execute(
                "SELECT s.rom, s.member, s.form, s.form_size, s.crc, s.sha1, s.sha256 FROM platforms p "
                "JOIN files f ON f.platform_id = p.id JOIN dat_sums s ON s.folder = p.folder AND s.rom = f.name "
                "AND s.size = f.size AND s.mtime_ns = f.mtime_ns WHERE p.folder = ? ORDER BY s.form = 'as_is' DESC",
                (folder,)):
            found.setdefault(rom, {}).setdefault(member, []).append(Sum(*values))
        return found

    def forget_check(self, folder: str) -> None:
        """For a check from the start: one that is stopped then goes on where it was."""
        with self._db:
            self._db.execute("DELETE FROM dat_sums WHERE folder = ?", (folder,))
            self._db.execute("DELETE FROM dat_results WHERE folder = ?", (folder,))

    def begin(self, folder: str, system: str) -> None:
        """Before a folder is checked: results of other lists and those of files that are gone are dropped."""
        state = self._state(system)
        with self._db:
            row = self._db.execute("SELECT stamp FROM stamps WHERE name = ?", (_state_key(folder),)).fetchone()
            if row is None or row[0] != state:
                self._db.execute("DELETE FROM dat_results WHERE folder = ?", (folder,))
                self._db.execute("INSERT OR REPLACE INTO stamps (name, stamp) VALUES (?, ?)",
                                 (_state_key(folder), state))
            for table in ("dat_results", "dat_sums"):
                self._db.execute(f"DELETE FROM {table} WHERE folder = ? AND rom NOT IN (SELECT f.name FROM files f "
                                 "JOIN platforms p ON p.id = f.platform_id WHERE p.folder = ?)", (folder, folder))

    def _has_scraper_tables(self) -> bool:
        return self._db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' "
                                "AND name IN ('scraper_checksums', 'scraper_files')").fetchone()[0] == 2

    def scraper_sum(self, task: "Task") -> Sum | None:
        """The checksums of a plain file ScreenScraper was asked about, so that it need not be read again."""
        if not self._has_scraper_tables():
            return None
        row = self._db.execute(
            "SELECT c.size, c.crc, c.sha1, c.sha256 FROM scraper_checksums c WHERE c.sha256 IN ("
            "SELECT sha256 FROM scraper_files WHERE folder = ? AND rom = ? AND size = ? AND mtime_ns = ? "
            "UNION SELECT f.sha256 FROM files f JOIN platforms p ON p.id = f.platform_id "
            "WHERE p.folder = ? AND f.name = ? AND f.size = ? AND f.mtime_ns = ?)",
            (task.folder, task.rom, task.size, task.mtime_ns) * 2).fetchone()
        return Sum(AS_IS, *row) if row and row[0] == task.size else None

    def save_check(self, sums: list[tuple], results: list[tuple], shared: list[tuple]) -> None:
        """shared: what ScreenScraper can use, kept only where its tables are there already."""
        with self._db:
            self._db.executemany("INSERT OR REPLACE INTO dat_sums (folder, rom, member, form, size, mtime_ns, "
                                 "form_size, crc, sha1, sha256) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", sums)
            self._db.executemany("INSERT OR REPLACE INTO dat_results (folder, rom, size, mtime_ns, result, detail) "
                                 "VALUES (?, ?, ?, ?, ?, ?)", results)
            if shared and self._has_scraper_tables():
                self._db.executemany("INSERT OR IGNORE INTO scraper_checksums (sha256, crc, md5, sha1, size) "
                                     "VALUES (?, ?, ?, ?, ?)", [row[:5] for row in shared])
                self._db.executemany("INSERT OR REPLACE INTO scraper_files (sha256, size, folder, rom, mtime_ns) "
                                     "VALUES (?, ?, ?, ?, ?)", [(row[0], *row[4:]) for row in shared])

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
            except DatEmpty:  # nothing to take over and nothing to tell; an earlier list of the name stays
                if single:
                    raise
            except DatError as error:
                if single:
                    raise
                outcome.broken.append(str(error))
            done += 1
            if progress is not None:
                progress(done, total, name)
    return outcome


# Forms and checksums ---------------------------------------------------------------------------------

AS_IS, BARE, BIG_ENDIAN = "as_is", "bare", "big_endian"
_HEAD = 512  # bytes; enough to tell every form
# Copiers put 512 bytes in front of the games of these systems: a size of so many KB and 512 bytes.
_COPIER_SYSTEMS = frozenset({"snes", "satellaview", "sufami", "pcengine", "supergrafx", "mastersystem", "gamegear",
                             "sg1000"})
_SWAPPED = {b"\x37\x80\x40\x12": 2, b"\x40\x12\x37\x80": 4}  # how a Nintendo 64 file begins -> bytes turned round


@dataclass(frozen=True)
class Form:
    """One way to read a file's content: skip so many bytes in front, or turn round every group of so many."""

    name: str
    skip: int = 0
    turn: int = 0


@dataclass(frozen=True)
class Sum:
    """The checksums of one form of a file; sha1 and sha256 None: not read, known from a ZIP file's directory only."""

    form: str
    size: int
    crc: str
    sha1: str | None = None
    sha256: str | None = None


def forms(head: bytes, size: int, system: str) -> list[Form]:
    """The forms a file's content may have in a list, from its beginning and size; its suffix does not count."""
    found = [Form(AS_IS)]
    if head.startswith((b"NES\x1a", b"FDS\x1a")):
        found.append(Form(BARE, skip=16))
    elif head[1:10] == b"ATARI7800":
        found.append(Form(BARE, skip=128))
    elif head.startswith(b"LYNX"):
        found.append(Form(BARE, skip=64))
    elif system in _COPIER_SYSTEMS and size > _HEAD and size % 1024 == _HEAD:
        found.append(Form(BARE, skip=_HEAD))
    elif system == "n64" and head[:4] in _SWAPPED:
        found.append(Form(BIG_ENDIAN, turn=_SWAPPED[head[:4]]))
    return found


class _Sums:
    """Takes a file's content in blocks and gives the checksums of one form."""

    def __init__(self, form: Form, md5: bool = False):
        self.form, self.size, self.crc = form, 0, 0
        self._skip, self._rest = form.skip, b""
        self.sha1, self.sha256 = hashlib.sha1(usedforsecurity=False), hashlib.sha256()
        self.md5 = hashlib.md5(usedforsecurity=False) if md5 else None

    def add(self, block: bytes) -> None:
        if self._skip:
            cut = min(self._skip, len(block))
            self._skip -= cut
            block = block[cut:]
        if self.form.turn:
            block = self._rest + block
            whole = len(block) - len(block) % 4
            block, self._rest = block[:whole], block[whole:]
            words = array("H" if self.form.turn == 2 else "I", block)
            words.byteswap()
            block = words.tobytes()
        self._take(block)

    def _take(self, block: bytes) -> None:
        self.size += len(block)
        self.crc = zlib.crc32(block, self.crc)
        for digest in (self.sha1, self.sha256, self.md5):
            if digest is not None:
                digest.update(block)

    def result(self) -> Sum:
        self._take(self._rest)
        self._rest = b""
        return Sum(self.form.name, self.size, f"{self.crc:08x}", self.sha1.hexdigest(), self.sha256.hexdigest())


assert array("H").itemsize == 2 and array("I").itemsize == 4


def read_sums(handle: BinaryIO, size: int, system: str, step=None) -> tuple[list[Sum], str]:
    """The checksums of every form of a content, read once, and the md5 of it as it is. step(bytes) after each block;
    it may raise."""
    block = handle.read(_CHUNK_SIZE)
    takers = [_Sums(form, md5=form.name == AS_IS) for form in forms(block[:_HEAD], size, system)]
    while block:
        for taker in takers:
            taker.add(block)
        if step is not None:
            step(len(block))
        block = handle.read(_CHUNK_SIZE)
    return [taker.result() for taker in takers], takers[0].md5.hexdigest()


def zip_sums(path: Path) -> list[tuple[str, int, str]]:
    """Name, size and CRC32 of each file in a ZIP file, from its directory: nothing is unpacked."""
    with zipfile.ZipFile(path) as archive:
        return [(info.filename, info.file_size, f"{info.CRC:08x}") for info in archive.infolist() if not info.is_dir()]


# What the lists say ----------------------------------------------------------------------------------

GOOD, RENAMED, KNOWN_NAME, UNKNOWN, BAD, UNCHECKED = RESULTS = (
    "good", "renamed", "known_name", "unknown", "bad", "unchecked")
OPEN = "open"  # not checked yet; never kept in the database
# Why a file could not be checked.
ARCHIVE, UNREADABLE, TRIMMED, FORMAT = REASONS = ("archive", "unreadable", "trimmed", "format")
_ARCHIVES = frozenset({".7z", ".rar", ".gz", ".lzh", ".lha", ".xz", ".bz2", ".tar"})
# Forms of their own whose content the lists do not hold, and files that only name others.
_OTHER_FORMATS = frozenset({".smd", ".unf", ".unif", ".dsk", ".cas", ".tap", ".chd", ".cue", ".m3u", ".ccd",
                            ".sub", ".gdi"})
_BAD_NAME_RE = re.compile(r"\[b\d*\]", re.IGNORECASE)


@dataclass(frozen=True)
class Verdict:
    """The result for one file. name: of the entry in the list; part: (how many are in the list, of how many) for a
    ZIP file with several games."""

    result: str
    name: str | None = None
    list_name: str | None = None
    form: str | None = None
    reason: str | None = None
    part: tuple[int, int] | None = None

    def detail(self) -> str | None:
        values = {"name": self.name, "list": self.list_name, "form": self.form, "reason": self.reason,
                  "part": self.part}
        values = {key: value for key, value in values.items() if value is not None}
        return json.dumps(values, ensure_ascii=False) if values else None

    @classmethod
    def of(cls, result: str, detail: str | None) -> "Verdict":
        values = json.loads(detail) if detail else {}
        part = values.get("part")
        return cls(result, values.get("name"), values.get("list"), values.get("form"), values.get("reason"),
                   tuple(part) if part else None)


def _same_name(first: str, second: str) -> bool:
    return unicodedata.normalize("NFC", first).casefold() == unicodedata.normalize("NFC", second).casefold()


def _stem(name: str) -> str:
    name = PurePosixPath(name).name
    suffix = PurePosixPath(name).suffix
    # "Dr. Mario (USA)" in a ZIP file without a suffix: what follows the point is no suffix
    return name[:-len(suffix)] if suffix and " " not in suffix else name


def hit_of(store: "DatStore", system: str, sums: list[Sum], stem: str) -> Verdict | None:
    """The entry with this content: of the system's lists by CRC32 and size, of any other list only where SHA-1 or
    SHA-256 says the same. A good entry comes before a faulty one, then the own system's, then the one of the same
    name."""
    best = None
    for found in sums:
        for name, list_name, of_system, status, sha1, sha256 in store.entries(found.crc, found.size):
            pairs = [(own, theirs) for own, theirs in ((found.sha1, sha1), (found.sha256, sha256)) if own and theirs]
            if any(own != theirs for own, theirs in pairs) or (of_system != system and not pairs):
                continue
            bad = status == "baddump" or bool(_BAD_NAME_RE.search(name))
            same = _same_name(name, stem)
            rank = (bad, of_system != system, not same)
            if best is None or rank < best[0]:
                best = rank, Verdict(BAD if bad else GOOD if same else RENAMED, name, list_name, found.form)
    return best[1] if best else None


def match(store: "DatStore", system: str, sums: list[Sum], file_name: str) -> Verdict:
    """What the lists say about a content, without reading any file. file_name: the file's own or the ZIP file's."""
    hit = hit_of(store, system, sums, _stem(file_name))
    if hit is not None:
        return hit
    if PurePosixPath(file_name).suffix.casefold() in _OTHER_FORMATS:
        return Verdict(UNCHECKED, reason=FORMAT)
    known = store.titles(system, title_key(_stem(file_name)))
    if not known:
        return Verdict(UNKNOWN)
    if system == "gba" and all(found.size < max(size for _name, size in known) for found in sums):
        return Verdict(UNCHECKED, reason=TRIMMED)
    return Verdict(KNOWN_NAME)


_WEAKEST = (BAD, UNKNOWN, KNOWN_NAME, UNCHECKED)


def together(verdicts: list[Verdict]) -> Verdict:
    """One result for a ZIP file with several games: in the list only if all of them are."""
    if len(verdicts) == 1:
        return verdicts[0]
    hits = [verdict for verdict in verdicts if verdict.result in (GOOD, RENAMED)]
    if len(hits) == len(verdicts):
        return Verdict(GOOD if all(verdict.result == GOOD for verdict in hits) else RENAMED, hits[0].name,
                       hits[0].list_name, hits[0].form, part=(len(hits), len(verdicts)))
    worst = min((verdict for verdict in verdicts if verdict not in hits),
                key=lambda verdict: _WEAKEST.index(verdict.result))
    return replace(worst, part=(len(hits), len(verdicts)))


# Which list a folder is checked with -----------------------------------------------------------------

# Folders for hacks and other editions hold games of the same system; the platform catalog keeps them apart.
_VARIANTS = {"nesh": "nes", "snesh": "snes", "snes-hacks": "snes", "snesmsu1": "snes", "gbh": "gb", "gbch": "gbc",
             "gbah": "gba", "sgb": "gb", "genh": "megadrive", "megadrive-japan": "megadrive",
             "megadrivemsu": "megadrive", "msumd": "megadrive", "markiii": "mastersystem", "gamegearh": "gamegear"}


def _systems(collection) -> dict[str, str]:
    """Every scanned folder with games of a known system -> that system: as assigned by hand, else by its name; a
    collection subfolder without a system of its own takes that of its platform."""
    from workbench_db import families, family_for, split_key
    from workbench_distribute import split_distributed
    from workbench_platforms import system_of

    # asked for every folder of the overview: worked out once, until something is written, here or elsewhere
    state = collection._db.total_changes, collection._db.execute("PRAGMA data_version").fetchone()[0]
    kept = getattr(collection, "_dat_systems", None)
    if kept is not None and kept[0] == state:
        return kept[1]
    rows = collection._db.execute("SELECT folder, system, merge_into FROM platforms "
                                  "WHERE last_scan IS NOT NULL AND no_games = 0").fetchall()
    assigned = {folder: system for folder, system, _target in rows}
    targets = {folder: target for folder, _system, target in rows}
    family = families(folder for folder in assigned if "/" not in split_key(folder)[1])

    def by_name(folder: str) -> str | None:
        distributed = split_distributed(split_key(folder)[1])
        if distributed is not None:
            return system_of(distributed[1])
        names = split_key(folder)[1].split("/")
        kin = family_for(family, folder)
        return next((system for name in reversed(names) if (system := system_of(name, kin))), None)

    systems = {}
    for folder in assigned:
        target = targets[folder]
        system = assigned[folder] or by_name(folder) or (target and (assigned.get(target) or by_name(target)))
        if system:
            systems[folder] = _VARIANTS.get(system, system)
    collection._dat_systems = state, systems
    return systems


def _state_key(folder: str) -> str:
    return "dat_state|" + folder


@dataclass
class PlatformCounts:
    """A platform on the page: its lists and how many of its files have which result."""

    folder: str
    folders: list[str] = field(default_factory=list)  # it and those that go into it
    lists: list[str] = field(default_factory=list)  # their names
    version: str | None = None  # the newest one's day as "20261220"
    results: dict[str, int] = field(default_factory=dict)
    open: int = 0  # not checked yet

    name: str = ""  # as the page shows it: the platform alone, its collection only where two would be alike

    @property
    def verified(self) -> int:
        return self.results.get(GOOD, 0) + self.results.get(RENAMED, 0)

    @property
    def not_listed(self) -> int:
        return self.results.get(UNKNOWN, 0) + self.results.get(BAD, 0)


def verified_games(collection, folders: list[str]) -> tuple[int, int] | None:
    """(games of which a file that stays is verified, all games of which a file stays) of a platform, for the
    collection's page; None if nothing of it was checked. folders: it first, then those that go into it."""
    if not has_lists(collection):
        return None
    store, systems = DatStore(collection), _systems(collection)
    results = {folder: found for folder in folders if (found := store.results(folder, systems.get(folder)))}
    text = collection.games_found(folders[0]) if results else None
    if text is None:
        return None
    places, games, *_form = json.loads(text)
    stay = [files[:kept] for _title, files, kept, *_facts in games if kept]
    good = sum(any((verdict := results.get(places[place], {}).get(name)) is not None
                   and verdict.result in (GOOD, RENAMED) for place, name in files) for files in stay)
    return (good, len(stay)) if stay else None


# The page, for the window and the terminal --------------------------------------------------------------

ADDRESS = "https://datomatic.no-intro.org"
FILES = (".zip", ".dat", ".xml")
# The list's long name last: a narrow terminal cuts off nothing else.
COLUMNS = ("version", "verified", "known_name", "not_listed", "unchecked", "open", "list")
NUMBERS = COLUMNS[1:-1]


def cells(row: PlatformCounts, count) -> list[str]:
    """A platform's cells below COLUMNS; count: how a number is written."""
    if not row.lists:
        return [*[""] * (len(COLUMNS) - 1), tr("dat.no_list")]
    day = f"{row.version[:4]}-{row.version[4:6]}-{row.version[6:]}" if row.version else ""
    numbers = (row.verified, row.results.get(KNOWN_NAME, 0), row.not_listed, row.results.get(UNCHECKED, 0), row.open)
    return [day, *map(count, numbers), ", ".join(row.lists)]


def first_folder() -> Path:
    """Where the choice of the file begins: where a browser puts what it downloads."""
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.home()


def open_address() -> bool:
    """No-Intro's page in the user's browser; False where there is none (Docker, a terminal over SSH)."""
    import os
    import webbrowser

    from workbench_menu import system_environment

    packed = os.environ.pop("LD_LIBRARY_PATH", None)  # of the AppImage: the browser must not load its libraries
    try:
        if packed is not None and (own := system_environment().get("LD_LIBRARY_PATH")):
            os.environ["LD_LIBRARY_PATH"] = own
        return webbrowser.open(ADDRESS)
    except (webbrowser.Error, OSError):
        return False
    finally:
        if packed is not None:
            os.environ["LD_LIBRARY_PATH"] = packed


def import_work(root: Path, path: Path, stop, older: bool = False):
    """work(report) for the background: reads the file's lists."""
    def work(report) -> ImportOutcome:
        return import_lists(root, path, lambda done, total, name: report(
            tr("dat.importing", done=done, total=total, name=name), done, total), stop, older)
    return work


def check_work(plan: CheckPlan, stop, load_config):
    """work(report) for the background: checks the plan's files, then looks at what that changes in the choice."""
    def work(report) -> CheckOutcome:
        from workbench_db import plain_name
        from workbench_golden import megabytes

        outcome = run_check(plan, lambda folder, done, total, left: report(
            tr("dat.checking", platform=plain_name(folder), done=megabytes(done), total=megabytes(total)) + left,
            done, total), stop)
        if not outcome.stopped and is_rule_on(plan.root):
            found = preview_work(plan.root, load_config, stop, {task.folder for task in plan.tasks})(report)
            outcome.preview_stopped = stop is not None and stop.is_set()
            outcome.preview = [] if outcome.preview_stopped else found  # half of it would look like all of it
        return outcome
    return work


def remove_lists(root: Path, names=None) -> None:
    """Takes these lists out again, or all of them (None), with the results they gave."""
    from workbench_db import Collection

    with Collection(root) as collection:
        store = DatStore(collection)
        for list_id, header in store.lists():
            if names is None or header.name in names:
                store.remove(list_id)


def _counts(name: str, size: int | None) -> bool:
    """Whether a file of a platform folder is checked at all: no texts, saves and helper files."""
    from workbench_db import is_document
    from workbench_gamelist import is_launcher, is_no_game_file, is_side_file

    return not (size is None or is_document(name) or is_side_file(name) or is_no_game_file(name, size)
                or is_launcher(name))


def results_of(collection, folder: str) -> dict[str, Verdict]:
    """file -> what the lists said, for the files as they were at the last scan. Results of lists that were replaced
    or removed since do not count any more."""
    if not has_lists(collection):
        return {}
    system = _systems(collection).get(folder)
    return DatStore(collection).results(folder, system) if system else {}


def checked_of(collection, folder: str) -> dict[str, Verdict]:
    """file -> its result, or OPEN where it was not checked yet; empty where no list belongs to the folder."""
    system = _systems(collection).get(folder)
    store = DatStore(collection)
    if system is None or not store.lists_of(system):
        return {}
    results = store.results(folder, system)
    return {name: results.get(name) or Verdict(OPEN) for name, (size, _mtime) in collection.file_stamps(folder).items()
            if _counts(name, size)}


@dataclass
class GoldenResults:
    """What the lists say about the files of the golden copy, by the files of the collection they were copied from."""

    results: dict[str, Verdict] = field(default_factory=dict)  # path in the golden copy -> result
    sources: dict[str, tuple[str, str]] = field(default_factory=dict)  # the same path -> (folder, file)
    listed: set[str] = field(default_factory=set)  # folders of the golden copy a list belongs to

    def is_out(self, paths) -> bool:
        """Whether a game of these files is not verified. Without a list, and where RCW cannot tell, it is not out."""
        return any(self.results[path].result in (BAD, UNKNOWN, KNOWN_NAME) for path in paths if path in self.results)

    def waiting(self, paths) -> list[tuple[str, str]]:
        """Those of the files that are not checked yet, as (folder, file) of the collection."""
        return [self.sources[path] for path in paths if path in self.results and self.results[path].result == OPEN]


def golden_results(collection, files: dict) -> GoldenResults:
    """files: Collection.golden_files(). A file of an included collection is kept with its whole path there."""
    from workbench_golden import GAMELIST, SourceRoms

    found = GoldenResults()
    if not has_lists(collection):
        return found
    roms = SourceRoms(collection.root)
    checked: dict[str, dict[str, Verdict]] = {}
    for path, (folder, source, _size, _mtime) in files.items():
        if source == GAMELIST or not folder:
            continue
        if folder not in checked:
            checked[folder] = checked_of(collection, folder)
        if not checked[folder]:
            continue
        found.listed.add(path.split("/", 1)[0])
        rom = roms.rom(folder, source)
        if rom in checked[folder]:
            found.results[path], found.sources[path] = checked[folder][rom], (folder, rom)
    return found


# The rule: a verified file is preferred ---------------------------------------------------------------
#
# Region and version come first; the lists decide only where the files of a game fit equally well (and a file known as
# faulty stays only where there is no other). k and x and the favorites count after it.

_RULE = "dat_rule"
_LISTED = {GOOD: "good", RENAMED: "good", BAD: "bad", OPEN: "open"}


def rule_on(collection) -> bool:
    """Whether verified files are preferred: from the first list on, until switched off for this repository."""
    return collection.stamp(_RULE) != "off"


def set_rule(root: Path, on: bool) -> None:
    from workbench_db import Collection

    with Collection(root) as collection:
        collection.set_stamp(_RULE, "on" if on else "off")


def is_rule_on(root: Path) -> bool:
    from workbench_db import Collection

    with Collection(root) as collection:
        return rule_on(collection)


def listed_as(verdict: Verdict) -> str:
    """The result as the rules use it (rom_cleanup_workbench.Entry.listed)."""
    return _LISTED.get(verdict.result, "other")


@dataclass
class RuleChange:
    """A game of which another file stays because of the lists. The files as (folder, name)."""

    title: str
    goes: list[Path]
    stays: list[Path]


def changes_between(without: list, results: list) -> list[RuleChange]:
    """Compares the decision without the lists with the one they had a say in."""
    from rom_cleanup_workbench import save_file_stem
    from workbench_db import file_key

    before = {file_key(entry.path) for result in without for entry in result.keep}
    changes = []
    for result in results:
        goes = [entry.path for entry in result.marked if file_key(entry.path) in before]
        comes = [entry.path for entry in result.keep if file_key(entry.path) not in before]
        if goes or comes:
            stays = comes or [entry.path for entry in result.keep if save_file_stem(entry.path) is None]
            changes.append(RuleChange(result.title, goes, stays))
    return changes


def _effect_key(folder: str) -> str:
    return "dat_effect|" + folder


def effect_of(collection, folder: str) -> str:
    """A short mark of what the lists changed in a platform; "" where they changed nothing."""
    return collection.stamp(_effect_key(folder)) or ""


def save_effect(collection, folders: list[str], changes: list[RuleChange]) -> None:
    """Kept with the platform that receives. Without the paths before the folder: another drive letter is no change."""
    from workbench_db import folder_path

    bases = [(folder, folder_path(collection.root, folder)) for folder in folders]

    def short(path: Path) -> str:
        return next((f"{folder}/{path.relative_to(base).as_posix()}" for folder, base in bases
                     if path.is_relative_to(base)), path.name)

    lines = sorted(f"{sign}{short(path)}" for change in changes
                   for sign, paths in (("-", change.goes), ("+", change.stays)) for path in paths)
    effect = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest() if lines else ""
    for folder in folders:
        own = effect if folder == folders[0] else ""
        if effect_of(collection, folder) != own:
            collection.set_stamp(_effect_key(folder), own)


def rule_lines(collection, folder: str) -> list[str]:
    """What the decision of a folder depends on: its files with a result, while the rule is on."""
    if not has_lists(collection) or not rule_on(collection):
        return []
    return [f"{name}\t{listed_as(verdict)}" for name, verdict in sorted(results_of(collection, folder).items())]


@dataclass
class PlatformChanges:
    folder: str
    changes: list[RuleChange]


def preview(root: Path, config, progress=None, stop=None, only=None) -> list[PlatformChanges]:
    """What the rule changes in every platform, on or off, without changing anything. progress(folder, done, total).
    only: just the platforms these folders belong to."""
    from workbench_db import Collection, folder_path, rule_changes

    found = []
    with Collection(root) as collection:
        if not has_lists(collection):
            return []
        folders = [folder for (folder,) in collection._db.execute(
            "SELECT folder FROM platforms WHERE last_scan IS NOT NULL AND no_games = 0 ORDER BY folder")]
        folders = [folder for folder in folders if (target := collection.merge_target(folder)) is None
                   or not folder_path(root, target).is_dir()]
        if only is not None:
            folders = [folder for folder in folders if not only.isdisjoint(collection.members(folder))]
        for done, folder in enumerate(folders):
            if stop is not None and stop.is_set():
                break
            if progress is not None:
                progress(folder, done, len(folders))
            changes = rule_changes(collection, root, folder, config)
            if changes:
                found.append(PlatformChanges(folder, changes))
    return found


def preview_work(root: Path, load_config, stop, only=None):
    """work(report) for the background: the preview. load_config: gives the settings the rules go by."""
    def work(report) -> list[PlatformChanges]:
        from workbench_db import plain_name

        return preview(root, load_config(), lambda folder, done, total: report(
            tr("dat.preview_reading", platform=plain_name(folder)), done, total), stop, only)
    return work


def preview_rows(found: list[PlatformChanges]) -> list[tuple[str, str, str, str]]:
    """(platform, game, what goes, what stays) for the page in the window and the terminal."""
    from workbench_db import plain_name

    def names(paths: list[Path]) -> str:
        return ", ".join(path.name for path in paths)

    return [(plain_name(item.folder), change.title, names(change.goes), names(change.stays))
            for item in found for change in item.changes]


def preview_text(found: list[PlatformChanges], on: bool) -> str:
    """The lines above the preview."""
    from rom_cleanup_workbench import save_file_stem

    count = sum(len(item.changes) for item in found)
    lines = [tr("dat.preview_on" if on else "dat.preview_off", count=count)] if count else [tr("dat.preview_none")]
    saves = sum(1 for item in found for change in item.changes for path in change.goes
                if save_file_stem(path) is not None)
    if saves:
        lines.append(tr("dat.preview_saves", count=saves))
    return "\n".join(lines)


def is_verified(entry) -> bool:
    """Whether a file gets the check mark: only what the lists hold. The others get no sign, for not being in a list
    is no fault."""
    return entry.checked is not None and entry.checked.result in (GOOD, RENAMED)


def verdict_text(verdict: Verdict) -> str:
    """The result in words, for the game view."""
    if verdict.result == UNCHECKED:
        text = tr("dat.result.unchecked", reason=tr(f"dat.reason.{verdict.reason}"))
    elif verdict.result in (RENAMED, BAD):
        text = tr(f"dat.result.{verdict.result}", name=verdict.name)
    else:
        text = tr(f"dat.result.{verdict.result}")
    if verdict.part is not None:
        text += " (" + tr("dat.result.part", done=verdict.part[0], total=verdict.part[1]) + ")"
    return text


def platform_counts(root: Path) -> list[PlatformCounts]:
    """The scanned platforms for the page, those with a list first; folders that go into another one counted with it."""
    from workbench_db import Collection, plain_name, shown_key

    found: dict[str, PlatformCounts] = {}
    with Collection(root) as collection:
        store = DatStore(collection) if has_lists(collection) else None
        systems = _systems(collection)
        scanned = [folder for (folder,) in collection._db.execute(
            "SELECT folder FROM platforms WHERE last_scan IS NOT NULL AND no_games = 0 ORDER BY folder")]
        for folder in scanned:
            files = [name for name, (size, _mtime) in collection.file_stamps(folder).items() if _counts(name, size)]
            if not files:
                continue
            target = collection.merge_target(folder) or folder
            row = found.setdefault(target, PlatformCounts(target))
            row.folders.append(folder)
            system = systems.get(folder)
            lists = store.lists_of(system) if store and system else []
            if not lists:
                continue
            for header in lists:
                if header.name not in row.lists:
                    row.lists.append(header.name)
                day = _version_key(header.version)
                if day is not None:
                    row.version = max(row.version or "", "%04d%02d%02d" % day[:3])
            results = store.results(folder, system)
            for name in files:
                if name in results:
                    row.results[results[name].result] = row.results.get(results[name].result, 0) + 1
                else:
                    row.open += 1
    names = [plain_name(folder).casefold() for folder in found]
    for row in found.values():
        name = plain_name(row.folder)
        row.name = name if names.count(name.casefold()) == 1 else shown_key(row.folder)
    return sorted(found.values(), key=lambda row: (not row.lists, plain_name(row.folder).casefold(), row.folder))


# The check -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Task:
    folder: str
    system: str
    rom: str
    size: int
    mtime_ns: int
    zip_error: str | None = None


@dataclass
class CheckPlan:
    """What a check has to do. bytes: read at most; ZIP files are mostly known by their directory."""

    root: Path
    tasks: list[Task] = field(default_factory=list)
    bytes: int = 0
    reads: dict[tuple[str, str], int] = field(default_factory=dict)  # (folder, file) -> bytes, of those not known
    unreachable: list[str] = field(default_factory=list)  # folders not there now (a network drive that is off)
    again: bool = False  # read the files themselves, also where ScreenScraper read them before

    def message(self) -> str:
        from workbench_golden import megabytes

        lines = [tr("dat.nothing_to_check")]
        if self.tasks:
            lines = [tr("dat.question_one" if len(self.tasks) == 1 else "dat.question",
                        files=f"{len(self.tasks):,}".replace(",", " "), size=megabytes(self.bytes))]
        if self.unreachable:
            lines.append(tr("dat.unreachable", names=", ".join(self.unreachable)))
        return "\n".join(lines)

    def only(self, folders) -> "CheckPlan":
        """The part of these folders; what is read of it counts anew where the run begins."""
        return self._part([task for task in self.tasks if task.folder in folders])

    def _part(self, tasks: list[Task]) -> "CheckPlan":
        return CheckPlan(self.root, tasks, sum(self.reads.get((task.folder, task.rom), 0) for task in tasks),
                         self.reads, again=self.again)


def check_question(plan: CheckPlan, row: PlatformCounts | None, before: str = "") -> tuple[str, list]:
    """(what is asked, the choices) before a check: "all", "one" (the chosen platform's open files) or "again" (the
    chosen platform from the start, once nothing of it is open). No choices: there is nothing to do."""
    lines, buttons = [before], []
    if plan.tasks:
        buttons.append(("dat.check_start", "all"))
    if row is not None and row.lists:
        one = plan.only(row.folders)
        name = row.name
        if one.tasks and len(one.tasks) < len(plan.tasks):
            buttons.append((tr("dat.check_only", platform=name), "one"))
        elif row.results and not row.open and not one.tasks:
            buttons.append((tr("dat.check_again", platform=name), "again"))
            if plan.tasks:
                lines.append(tr("dat.platform_done", platform=name))
    lines.append(plan.message())
    if buttons:
        buttons.append(("settings.cancel", None))
    return "\n\n".join(filter(None, lines)), buttons


def chosen_plan(plan: CheckPlan, row: PlatformCounts | None, answer: str) -> CheckPlan:
    """What an answer to check_question checks."""
    if answer == "again":
        return check_plan(plan.root, row.folders, again=True)
    return plan.only(row.folders) if answer == "one" else plan


@dataclass
class CheckOutcome:
    results: dict[str, int] = field(default_factory=dict)
    changed: int = 0  # files that are no longer as the last scan saw them
    few: list[str] = field(default_factory=list)  # platforms almost nothing of which is in the list
    stopped: bool = False
    preview: list = field(default_factory=list)  # PlatformChanges of what was checked, while the rule is on
    preview_stopped: bool = False  # everything is checked, only the look at the choice was stopped

    def message(self) -> str:
        count = self.results.get
        lines = [tr("dat.stopped")] if self.stopped else []
        lines.append(tr("dat.checked", good=count(GOOD, 0) + count(RENAMED, 0), known=count(KNOWN_NAME, 0),
                        unknown=count(UNKNOWN, 0), unchecked=count(UNCHECKED, 0)))
        if count(BAD, 0):
            lines.append(tr("dat.checked_bad", count=count(BAD, 0)))
        if self.changed:
            lines.append(tr("dat.changed_since", count=self.changed))
        lines += [tr("dat.few_matches", platform=folder) for folder in self.few]
        if self.preview_stopped:
            lines.append(tr("dat.preview_stopped", button=tr("dat.preview")))
        if self.preview:
            lines.append(tr("dat.preview_after_check", count=sum(len(item.changes) for item in self.preview)))
        return "\n".join(lines)


def check_plan(root: Path, folders=None, again: bool = False) -> CheckPlan:
    """The files without a result, from the last scan: nothing is read. folders: only these; again: all files anew,
    also those whose checksums are known; their results are forgotten at once."""
    from workbench_db import Collection, folder_path, shown_key

    plan = CheckPlan(Path(root), again=again)
    with Collection(root) as collection:
        if not has_lists(collection):
            return plan
        store = DatStore(collection)
        for folder, system in sorted(_systems(collection).items(), key=lambda item: item[0].casefold()):
            if folders is not None and folder not in folders or not store.lists_of(system):
                continue
            results = {} if again else store.results(folder, system)
            tasks = [Task(folder, system, name, size, mtime, error) for name, size, mtime, error in store.files(folder)
                     if name not in results and _counts(name, size)]
            if not tasks:
                continue
            if not folder_path(plan.root, folder).is_dir():
                plan.unreachable.append(shown_key(folder))
                continue
            if again:
                store.forget_check(folder)
            known = store.known_sums(folder)
            plan.tasks += sorted(tasks, key=lambda task: task.rom.casefold())
            plan.reads |= {(folder, task.rom): task.size for task in tasks
                           if not _is_read(known.get(task.rom)) and not _no_reading(task)}
    plan.bytes = sum(plan.reads.values())
    return plan


def device_plan(root: Path, selection) -> CheckPlan:
    """The check of the files that a device with "only verified games" gets and that have no result yet."""
    files = {file for waiting in selection.not_checked.values() for file in waiting}
    plan = check_plan(root, {folder for folder, _rom in files})
    return plan._part([task for task in plan.tasks if (task.folder, task.rom) in files])


def device_question(plan: CheckPlan, selection) -> str:
    """Before the export: games of the device are not checked yet."""
    count = len(selection.not_checked)
    return (tr("export.check_question_one" if count == 1 else "export.check_question",
               count=f"{count:,}".replace(",", " ")) + "\n\n" + plan.message())


DEVICE_CHOICES = (("export.check_first", "check"), ("export.unchecked", "go"), ("settings.cancel", None))


def _is_read(sums: dict[str, list[Sum]] | None) -> bool:
    """Whether a file was read as a whole, so that no form of it is missing."""
    return bool(sums) and all(any(found.form == AS_IS and found.sha1 for found in forms) for forms in sums.values())


def _no_reading(task: Task) -> bool:
    return bool(task.zip_error) or PurePosixPath(task.rom).suffix.casefold() in _ARCHIVES


def run_check(plan: CheckPlan, progress=None, stop=None) -> CheckOutcome:
    """Looks the plan's files up in the lists. progress(folder, done, total, left) in bytes, left: the time still
    needed, or ""; stop: an event, asked after each block read. What is done by then stays."""
    from workbench_db import Collection

    with Collection(plan.root) as collection:
        run = _Check(plan, collection, progress, stop)
        try:
            run.work()
        except _Stop:
            run.outcome.stopped = True
        finally:
            run.flush()
        run.look_for_few()
    return run.outcome


class _Check:
    SAVE_AFTER, SAVE_SECONDS = 200, 2.0
    SHOW_SECONDS = 0.1

    def __init__(self, plan: CheckPlan, collection, progress, stop):
        from workbench_golden import TimeLeft

        self.plan, self.collection, self.progress, self.stop = plan, collection, progress, stop
        self.store = DatStore(collection)
        self.outcome = CheckOutcome()
        self.left = TimeLeft(plan.bytes)
        self.done = 0
        self.sums: list[tuple] = []
        self.results: list[tuple] = []
        self.shared: list[tuple] = []  # checksums ScreenScraper can use too
        self.saved = self.shown = time.monotonic()

    def work(self) -> None:
        folder, known = None, {}
        for task in self.plan.tasks:
            if task.folder != folder:
                self.flush()
                folder = task.folder
                self.store.begin(folder, task.system)
                known = self.store.known_sums(folder)
                self.show(folder, always=True)
            self.step(folder, 0)
            before = self.done
            verdict = self.check(task, known.get(task.rom) or {})
            if verdict is None:
                self.outcome.changed += 1
            else:
                self.outcome.results[verdict.result] = self.outcome.results.get(verdict.result, 0) + 1
                self.results.append((task.folder, task.rom, task.size, task.mtime_ns, verdict.result, verdict.detail()))
            if not (_is_read(known.get(task.rom)) or _no_reading(task)):
                self.step(folder, task.size - (self.done - before))  # what the ZIP file's directory saved
            if len(self.results) >= self.SAVE_AFTER or time.monotonic() - self.saved >= self.SAVE_SECONDS:
                self.flush()

    def step(self, folder: str, size: int) -> None:
        if self.stop is not None and self.stop.is_set():
            raise _Stop
        self.done += size
        self.left.add(size)
        self.show(folder)

    def show(self, folder: str, always: bool = False) -> None:
        if self.progress is not None and (always or time.monotonic() - self.shown >= self.SHOW_SECONDS):
            self.shown = time.monotonic()
            self.progress(folder, self.done, self.plan.bytes, self.left.text())

    def flush(self) -> None:
        self.store.save_check(self.sums, self.results, self.shared)
        self.sums, self.results, self.shared = [], [], []
        self.saved = time.monotonic()

    def check(self, task: Task, known: dict[str, list[Sum]]) -> Verdict | None:
        """The result for a file; None if it is not the one the scan saw."""
        from workbench_db import folder_path

        if PurePosixPath(task.rom).suffix.casefold() in _ARCHIVES or task.zip_error == "zip_encrypted":
            return Verdict(UNCHECKED, reason=ARCHIVE)
        if task.zip_error:
            return Verdict(UNCHECKED, reason=UNREADABLE)
        path = Path(folder_path(self.plan.root, task.folder)) / task.rom
        try:
            stat = path.stat()
            # two seconds: the listing the scan took a time from may be coarser than the file's own
            if stat.st_size != task.size or abs(stat.st_mtime_ns - task.mtime_ns) > 2_000_000_000:
                return None
            if path.suffix.casefold() == ".zip":
                return self.check_zip(task, path, known)
            if not self.plan.again and not _is_read(known) and (kept := self.store.scraper_sum(task)):
                known = {"": [kept]}  # ScreenScraper read it before; only the file as it is
                hit = hit_of(self.store, task.system, known[""], _stem(task.rom))
                if hit is not None:
                    self.keep(task, "", known[""])
                    return hit
                known = {}
            if not _is_read(known):
                with open(path, "rb") as handle:
                    known = {"": self.read(task, "", handle, task.size)}
            return match(self.store, task.system, known[""], task.rom)
        except (*_ZIP_DEFECT_ERRORS, *_ZIP_READ_ERRORS):
            return Verdict(UNCHECKED, reason=UNREADABLE)

    def check_zip(self, task: Task, path: Path, known: dict[str, list[Sum]]) -> Verdict:
        members = [item for item in zip_sums(path) if _counts(item[0], item[1])]
        if not members:
            return Verdict(UNKNOWN)
        verdicts = []
        with zipfile.ZipFile(path) as archive:
            for name, size, crc in members:
                title = task.rom if len(members) == 1 else name
                if PurePosixPath(name).suffix.casefold() in _ARCHIVES:
                    verdicts.append(Verdict(UNCHECKED, reason=ARCHIVE))
                    continue
                sums = known.get(name) or [Sum(AS_IS, size, crc)]
                hit = hit_of(self.store, task.system, sums, _stem(title))
                if hit is None and not _is_read({name: sums}):
                    with archive.open(name) as handle:
                        others = len(forms(handle.read(_HEAD), size, task.system)) > 1
                    # the content as it is stands in no list of the system: read on only where that can help
                    if others or self.store.entries(crc, size):
                        with archive.open(name) as handle:
                            sums = self.read(task, name, handle, size)
                if name not in known and not _is_read({name: sums}):
                    self.keep(task, name, sums)
                verdict = hit or match(self.store, task.system, sums, title)
                if verdict.result in (UNKNOWN, KNOWN_NAME) and PurePosixPath(name).suffix.casefold() in _OTHER_FORMATS:
                    verdict = Verdict(UNCHECKED, reason=FORMAT)
                verdicts.append(verdict)
        return together(verdicts)

    def read(self, task: Task, member: str, handle: BinaryIO, size: int) -> list[Sum]:
        plain = not member
        left = task.size  # a ZIP file counts with its own size, however much comes out of it

        def step(count: int) -> None:
            nonlocal left
            count = min(count, left) if plain else 0
            left -= count
            self.step(task.folder, count)

        sums, md5 = read_sums(handle, size, task.system, step)
        self.keep(task, member, sums)
        if plain:
            own = sums[0]
            self.shared.append((own.sha256, own.crc, md5, own.sha1, own.size, task.folder, task.rom, task.mtime_ns))
        return sums

    def keep(self, task: Task, member: str, sums: list[Sum]) -> None:
        self.sums += [(task.folder, task.rom, member, found.form, task.size, task.mtime_ns, found.size, found.crc,
                       found.sha1, found.sha256) for found in sums]

    def look_for_few(self) -> None:
        """Platforms with many files of which almost none is in the list: it may be the wrong list."""
        from workbench_db import shown_key

        systems = _systems(self.collection)
        for folder in dict.fromkeys(task.folder for task in self.plan.tasks):
            results = [verdict.result for verdict in self.store.results(folder, systems.get(folder)).values()]
            judged = [result for result in results if result != UNCHECKED]
            if len(judged) >= 50 and sum(result in (GOOD, RENAMED, BAD) for result in judged) * 20 < len(judged):
                self.outcome.few.append(shown_key(folder))
